from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QListWidget, QPushButton, QLineEdit,
    QTextEdit, QMainWindow, QLabel, QMessageBox, QInputDialog,
    QListWidgetItem, QCheckBox, QFrame, QScrollArea, QSplitter, QDialog,
    QDialogButtonBox, QFormLayout,
)
from PySide6.QtGui import QColor
from PySide6.QtCore import Qt

from core.theme_manager import get_theme, connect_theme_changed
from core.config import SCREEN_HEIGHT, SCREEN_WIDTH, BASE_PROJ
from core.resource_handler import (
    load_glossary, save_glossary, load_glossary_tags,
    load_location_names, load_character_names, load_event_names,
    find_glossary_mentions, get_odt_path,
)
from core.styling import apply_input_border, set_standard_stylesheet, style_window_base
from core.localization import lit


class TagChip(QPushButton):
    """A small removable tag chip button."""
    def __init__(self, tag, on_remove, parent=None):
        super().__init__(tag + "  ✕", parent)
        self.tag = tag
        self.setCheckable(False)
        self.setFixedHeight(24)
        self.clicked.connect(lambda: on_remove(tag))
        self._apply_style()

    def _apply_style(self):
        theme = get_theme()
        self.setStyleSheet(f"""
            QPushButton {{
                background-color: {theme['BUTTON_BG']};
                color: {theme['TEXT_COLOR']};
                border: 1px solid {theme['BORDER']};
                border-radius: 12px;
                padding: 2px 10px;
                font-size: 11px;
            }}
            QPushButton:hover {{
                background-color: {theme['BUTTON_BG_HOVER']};
            }}
        """)


class TagFilterPanel(QWidget):
    """Checkbox-based tag filter panel in the left column."""
    def __init__(self, tags, on_change, parent=None):
        super().__init__(parent)
        self.checkboxes = {}
        self.on_change = on_change
        self.layout_ = QVBoxLayout(self)
        self.layout_.setContentsMargins(0, 0, 0, 0)
        self.layout_.setSpacing(4)
        self.set_tags(tags)

    def set_tags(self, tags):
        # Clear existing
        while self.layout_.count():
            item = self.layout_.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.checkboxes = {}
        for tag in sorted(tags):
            cb = QCheckBox(tag)
            cb.setChecked(True)
            set_standard_stylesheet(cb)
            cb.stateChanged.connect(self.on_change)
            self.checkboxes[tag] = cb
            self.layout_.addWidget(cb)

    def get_active_tags(self):
        return [tag for tag, cb in self.checkboxes.items() if cb.isChecked()]

    def all_tags(self):
        return list(self.checkboxes.keys())


class GlossaryWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(lit("title", "glossary"))
        self.setMinimumSize(int(SCREEN_WIDTH * 0.55), int(SCREEN_HEIGHT * 0.55))

        self.glossary = load_glossary() or {}
        self.alias_map = self.build_alias_map()
        self.current_term = None
        self.odt_path = get_odt_path(BASE_PROJ)

        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        main_layout = QHBoxLayout(self.central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        self.build_left_panel(main_layout)
        self.build_middle_panel(main_layout)
        self.build_right_panel(main_layout)

        # All panels built — now safe to call
        self.set_entry_buttons_enabled(False)
        self.populate_list()
        self.apply_theme()
        connect_theme_changed(self.on_theme_changed)

    # -----------------------------------------------------------------------
    # Panels
    # -----------------------------------------------------------------------

    def build_left_panel(self, parent_layout):
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        header = QLabel(lit("title", "glossary"))
        set_standard_stylesheet(header, "section_label")
        layout.addWidget(header)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(lit("search"))
        self.search_input.textChanged.connect(self.populate_list)
        apply_input_border(self.search_input)
        layout.addWidget(self.search_input)

        self.new_entry_button = QPushButton(lit("new_entry", "glossary"))
        set_standard_stylesheet(self.new_entry_button, "accent_button")
        self.new_entry_button.clicked.connect(self.add_new_entry)
        layout.addWidget(self.new_entry_button)

        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        set_standard_stylesheet(sep)
        layout.addWidget(sep)

        filter_lbl = QLabel(lit("show_types", "glossary"))
        set_standard_stylesheet(filter_lbl, "section_label")
        layout.addWidget(filter_lbl)

        # Fixed type checkboxes
        self.type_checks = {}
        for type_name in ["Glossary", "Character", "Location", "Event"]:
            cb = QCheckBox(type_name)
            cb.setChecked(True)
            set_standard_stylesheet(cb)
            cb.stateChanged.connect(self.populate_list)
            self.type_checks[type_name] = cb
            layout.addWidget(cb)

        sep2 = QFrame()
        sep2.setFrameShape(QFrame.HLine)
        set_standard_stylesheet(sep2)
        layout.addWidget(sep2)

        tag_lbl = QLabel(lit("filter_by_tag", "glossary"))
        set_standard_stylesheet(tag_lbl, "section_label")
        layout.addWidget(tag_lbl)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        all_tags = self._collect_all_glossary_tags()
        self.tag_filter_panel = TagFilterPanel(all_tags, self.populate_list)
        scroll.setWidget(self.tag_filter_panel)
        layout.addWidget(scroll, 1)

        self.list_widget = QListWidget()
        self.list_widget.itemClicked.connect(lambda item: self.display_entry(item.text()))
        apply_input_border(self.list_widget)
        layout.addWidget(self.list_widget, 2)

        set_standard_stylesheet(panel, "side_panel")
        panel.setFixedWidth(280)
        parent_layout.addWidget(panel)

    def build_middle_panel(self, parent_layout):
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        header = QLabel(lit("entry", "glossary"))
        set_standard_stylesheet(header, "section_label")
        layout.addWidget(header)

        self.title_input = QLineEdit()
        self.title_input.setPlaceholderText(lit("term_placeholder", "glossary"))
        apply_input_border(self.title_input)
        layout.addWidget(self.title_input)

        desc_lbl = QLabel(lit("description", "glossary"))
        set_standard_stylesheet(desc_lbl, "section_label")
        layout.addWidget(desc_lbl)
        self.description_edit = QTextEdit()
        self.description_edit.setPlaceholderText(lit("description_placeholder", "glossary"))
        apply_input_border(self.description_edit)
        layout.addWidget(self.description_edit, 2)

        tags_lbl = QLabel(lit("tags", "glossary"))
        set_standard_stylesheet(tags_lbl, "section_label")
        layout.addWidget(tags_lbl)

        # Tag chips area
        self.tags_chips_widget = QWidget()
        self.tags_chips_layout = QHBoxLayout(self.tags_chips_widget)
        self.tags_chips_layout.setContentsMargins(0, 0, 0, 0)
        self.tags_chips_layout.setSpacing(4)
        self.tags_chips_layout.addStretch()
        layout.addWidget(self.tags_chips_widget)

        # Add tag row
        add_tag_row = QHBoxLayout()
        self.new_tag_input = QLineEdit()
        self.new_tag_input.setPlaceholderText(lit("new_tag_placeholder", "glossary"))
        self.new_tag_input.setFixedWidth(140)
        apply_input_border(self.new_tag_input)
        self.new_tag_input.returnPressed.connect(self.add_tag_from_input)
        add_tag_btn = QPushButton(lit("add_tag", "glossary"))
        set_standard_stylesheet(add_tag_btn)
        add_tag_btn.clicked.connect(self.add_tag_from_input)
        add_tag_row.addWidget(self.new_tag_input)
        add_tag_row.addWidget(add_tag_btn)
        add_tag_row.addStretch()
        layout.addLayout(add_tag_row)

        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        set_standard_stylesheet(sep)
        layout.addWidget(sep)

        btn_row = QHBoxLayout()
        self.save_button = QPushButton(lit("save_entry", "glossary"))
        set_standard_stylesheet(self.save_button, "accent_button")
        self.save_button.clicked.connect(self.save_entry)
        self.delete_button = QPushButton(lit("delete_entry", "glossary"))
        set_standard_stylesheet(self.delete_button)
        self.delete_button.clicked.connect(self.delete_entry)
        btn_row.addWidget(self.save_button)
        btn_row.addWidget(self.delete_button)
        layout.addLayout(btn_row)

        set_standard_stylesheet(panel, "canvas")
        parent_layout.addWidget(panel, 2)

    def build_right_panel(self, parent_layout):
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        alias_lbl = QLabel(lit("aliases", "glossary"))
        set_standard_stylesheet(alias_lbl, "section_label")
        layout.addWidget(alias_lbl)

        self.alias_list_widget = QListWidget()
        set_standard_stylesheet(self.alias_list_widget)
        layout.addWidget(self.alias_list_widget, 1)

        self.add_alias_button = QPushButton(lit("add_alias", "glossary"))
        set_standard_stylesheet(self.add_alias_button)
        self.add_alias_button.clicked.connect(self.add_alias)
        layout.addWidget(self.add_alias_button)

        self.delete_alias_button = QPushButton(lit("delete_alias", "glossary"))
        set_standard_stylesheet(self.delete_alias_button)
        self.delete_alias_button.clicked.connect(self.delete_selected_alias)
        layout.addWidget(self.delete_alias_button)

        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        set_standard_stylesheet(sep)
        layout.addWidget(sep)

        mentions_lbl = QLabel(lit("mentions_in_text", "glossary"))
        set_standard_stylesheet(mentions_lbl, "section_label")
        layout.addWidget(mentions_lbl)

        self.find_mentions_btn = QPushButton(lit("find_mentions", "glossary"))
        set_standard_stylesheet(self.find_mentions_btn)
        self.find_mentions_btn.clicked.connect(self.find_mentions)
        layout.addWidget(self.find_mentions_btn)

        self.mentions_list = QListWidget()
        set_standard_stylesheet(self.mentions_list)
        self.mentions_list.setToolTip("Chapters and sentences where this term appears")
        layout.addWidget(self.mentions_list, 2)

        set_standard_stylesheet(panel, "side_panel")
        panel.setMinimumWidth(240)
        panel.setMaximumWidth(320)
        parent_layout.addWidget(panel)

    # -----------------------------------------------------------------------
    # Tag management
    # -----------------------------------------------------------------------

    def _collect_all_glossary_tags(self):
        tags = set()
        for entry in self.glossary.values():
            for t in entry.get("tags", []):
                tags.add(t)
        return sorted(tags)

    def _current_tags(self):
        tags = []
        for i in range(self.tags_chips_layout.count()):
            w = self.tags_chips_layout.itemAt(i).widget()
            if isinstance(w, TagChip):
                tags.append(w.tag)
        return tags

    def _rebuild_chips(self, tags):
        while self.tags_chips_layout.count():
            item = self.tags_chips_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for tag in tags:
            chip = TagChip(tag, self._remove_tag)
            self.tags_chips_layout.addWidget(chip)
        self.tags_chips_layout.addStretch()

    def _remove_tag(self, tag):
        current = self._current_tags()
        current = [t for t in current if t != tag]
        self._rebuild_chips(current)

    def add_tag_from_input(self):
        tag = self.new_tag_input.text().strip()
        if not tag:
            return
        current = self._current_tags()
        if tag not in current:
            current.append(tag)
            self._rebuild_chips(current)
            # Refresh tag filter panel
            all_tags = self._collect_all_glossary_tags()
            all_tags_set = set(all_tags) | set(current)
            self.tag_filter_panel.set_tags(sorted(all_tags_set))
        self.new_tag_input.clear()

    # -----------------------------------------------------------------------
    # List population
    # -----------------------------------------------------------------------

    def populate_list(self):
        self.list_widget.clear()
        search = self.search_input.text().lower()

        show_glossary = self.type_checks["Glossary"].isChecked()
        show_chars = self.type_checks["Character"].isChecked()
        show_locs = self.type_checks["Location"].isChecked()
        show_events = self.type_checks["Event"].isChecked()

        active_tags = self.tag_filter_panel.get_active_tags()

        all_items = []

        if show_glossary:
            for term, entry in self.glossary.items():
                entry_tags = entry.get("tags", [])
                # Show if no tag filter active OR entry has at least one active tag
                if not active_tags or any(t in active_tags for t in entry_tags) or not entry_tags:
                    all_items.append(term)
                    all_items += entry.get("aliases", [])

        if show_chars:
            all_items += load_character_names()
        if show_locs:
            all_items += load_location_names()
        if show_events:
            all_items += load_event_names()

        seen = set()
        for item in sorted(all_items, key=str.lower):
            if item in seen:
                continue
            seen.add(item)
            if not search or search in item.lower():
                self.list_widget.addItem(item)

    # -----------------------------------------------------------------------
    # Display / edit entry
    # -----------------------------------------------------------------------

    def display_entry(self, term_or_alias):
        base_term = self.alias_map.get(term_or_alias, term_or_alias)
        entry = self.glossary.get(base_term)
        if not entry:
            # Character/location/event — read-only, but still allow Find Mentions
            self.set_entry_buttons_enabled(False)
            self.title_input.setText(term_or_alias)
            self.description_edit.clear()
            self._rebuild_chips([])
            self.alias_list_widget.clear()
            self.mentions_list.clear()
            self.current_term = term_or_alias  # keep so find_mentions works
            return

        self.current_term = base_term
        self.title_input.setText(base_term)
        self._rebuild_chips(entry.get("tags", []))
        self.description_edit.setPlainText(entry.get("description", ""))

        self.alias_list_widget.clear()
        for alias in entry.get("aliases", []):
            self.alias_list_widget.addItem(alias)

        self.set_entry_buttons_enabled(True)
        self.mentions_list.clear()

    def set_entry_buttons_enabled(self, enabled):
        self.save_button.setEnabled(enabled)
        self.delete_button.setEnabled(enabled)
        self.add_alias_button.setEnabled(enabled)

    def save_entry(self):
        if not self.current_term:
            return

        new_term = self.title_input.text().strip()
        if not new_term:
            QMessageBox.warning(self, lit("save_entry", "glossary"), lit("term_placeholder", "glossary") + " cannot be empty.")
            return

        if new_term != self.current_term and new_term in self.glossary:
            QMessageBox.warning(self, lit("save_entry", "glossary"), f"'{new_term}' already exists.")
            return

        if new_term != self.current_term:
            self.glossary[new_term] = self.glossary.pop(self.current_term)
            self.current_term = new_term

        self.glossary[self.current_term]["description"] = self.description_edit.toPlainText()
        self.glossary[self.current_term]["tags"] = self._current_tags()

        save_glossary(self.glossary)
        self.alias_map = self.build_alias_map()

        # Refresh tag filters with possibly new tags
        all_tags = self._collect_all_glossary_tags()
        existing_tags = self.tag_filter_panel.all_tags()
        for t in all_tags:
            if t not in existing_tags:
                pass  # Could add dynamically but keep it simple for now
        self.tag_filter_panel.set_tags(all_tags)
        self.populate_list()

    def delete_entry(self):
        if not self.current_term:
            return
        reply = QMessageBox.question(self, lit("delete_entry", "glossary"),
                                     f"Delete '{self.current_term}'?",
                                     QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.Yes:
            self.glossary.pop(self.current_term, None)
            self.alias_map = self.build_alias_map()
            save_glossary(self.glossary)
            self.current_term = None
            self.title_input.clear()
            self.description_edit.clear()
            self._rebuild_chips([])
            self.alias_list_widget.clear()
            self.set_entry_buttons_enabled(False)
            self.populate_list()

    def add_new_entry(self):
        term, ok = QInputDialog.getText(self, lit("new_entry_dialog", "glossary"), lit("term_label", "glossary"))
        if not ok or not term:
            return
        term = term.strip()
        if term in self.glossary:
            QMessageBox.warning(self, lit("new_entry_dialog", "glossary"), f"'{term}' already exists.")
            return
        self.glossary[term] = {"description": "", "aliases": [], "tags": []}
        self.alias_map = self.build_alias_map()
        self.populate_list()
        items = self.list_widget.findItems(term, Qt.MatchExactly)
        if items:
            self.list_widget.setCurrentItem(items[0])
            self.display_entry(term)

    # -----------------------------------------------------------------------
    # Aliases
    # -----------------------------------------------------------------------

    def add_alias(self):
        if not self.current_term:
            return
        alias, ok = QInputDialog.getText(self, lit("add_alias_dialog", "glossary"), lit("alias_label", "glossary"))
        if not ok or not alias:
            return
        alias = alias.strip()
        if alias in self.glossary or alias in self.alias_map:
            QMessageBox.warning(self, lit("add_alias_dialog", "glossary"), f"'{alias}' already exists.")
            return
        self.glossary[self.current_term].setdefault("aliases", []).append(alias)
        self.alias_map[alias] = self.current_term
        self.alias_list_widget.addItem(alias)
        self.populate_list()
        save_glossary(self.glossary)

    def delete_selected_alias(self):
        selected = self.alias_list_widget.selectedItems()
        if not selected or not self.current_term:
            return
        alias = selected[0].text()
        self.glossary[self.current_term]["aliases"].remove(alias)
        self.alias_map = self.build_alias_map()
        save_glossary(self.glossary)
        self.populate_list()
        self.display_entry(self.current_term)

    # -----------------------------------------------------------------------
    # Mentions
    # -----------------------------------------------------------------------

    def find_mentions(self):
        if not self.current_term:
            return

        self.find_mentions_btn.setText(lit("searching", "glossary"))
        self.find_mentions_btn.setEnabled(False)

        # Refresh ODT path in case it was set after this window was opened
        from core.resource_handler import get_odt_path, load_character
        from core.config import BASE_PROJ
        odt_path = get_odt_path(BASE_PROJ)

        # Collect all search terms (term + aliases + character full_name if applicable)
        entry = self.glossary.get(self.current_term, {})
        search_terms = [self.current_term] + entry.get("aliases", [])
        # If this is a character name, also search by full_name
        char = load_character(self.current_term)
        if char:
            full = char.get("full_name", "")
            if full and full != self.current_term and full not in search_terms:
                search_terms.append(full)

        all_mentions = []
        for term in search_terms:
            mentions = find_glossary_mentions(term, odt_path)
            for m in mentions:
                key = (m["chapter"], m["sentence"])
                if key not in {(x["chapter"], x["sentence"]) for x in all_mentions}:
                    m["matched_term"] = term
                    all_mentions.append(m)

        self.mentions_list.clear()
        if not all_mentions:
            self.mentions_list.addItem(lit("no_mentions", "glossary"))
        else:
            for m in all_mentions:
                chapter = m["chapter"]
                sentence = m["sentence"]
                # Truncate sentence for display
                display = sentence[:80] + ("…" if len(sentence) > 80 else "")
                item = QListWidgetItem(f"{chapter}:\n  {display}")
                item.setData(Qt.UserRole, m)
                item.setToolTip(sentence)
                item.setForeground(QColor(get_theme()['TEXT_COLOR']))
                self.mentions_list.addItem(item)

        self.find_mentions_btn.setText(lit("find_mentions", "glossary"))
        self.find_mentions_btn.setEnabled(True)

    # -----------------------------------------------------------------------
    # Helpers
    # -----------------------------------------------------------------------

    def build_alias_map(self):
        mapping = {}
        for term, data in self.glossary.items():
            mapping[term] = term
            for alias in data.get("aliases", []):
                mapping[alias] = term
        return mapping

    def apply_theme(self):
        style_window_base(self)
        for btn in [self.save_button, self.delete_button, self.add_alias_button,
                    self.new_entry_button, self.delete_alias_button,
                    self.find_mentions_btn]:
            set_standard_stylesheet(btn)
        set_standard_stylesheet(self.list_widget)
        set_standard_stylesheet(self.alias_list_widget)
        set_standard_stylesheet(self.mentions_list)

    def on_theme_changed(self, _):
        self.apply_theme()
