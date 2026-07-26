import os
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QListWidget, QLabel, QTextEdit, QVBoxLayout,
    QHBoxLayout, QPushButton, QLineEdit, QListWidgetItem, QMessageBox,
    QInputDialog, QScrollArea, QSplitter, QFormLayout, QComboBox,
)
from PySide6.QtGui import QPixmap, QColor
from PySide6.QtCore import Qt

from core.theme_manager import get_theme, connect_theme_changed
from core.config import SCREEN_WIDTH, SCREEN_HEIGHT
from core.resource_handler import (
    load_characters, load_character_names, load_character_changes, load_character,
    load_headshot, save_character, save_character_evolution,
    add_character, delete_character,
)
from core.styling import set_standard_stylesheet, style_window_base
from core.localization import lit


class CharacterEditorWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(lit("title", "character"))
        self.setMinimumSize(int(SCREEN_WIDTH * 0.7), int(SCREEN_HEIGHT * 0.7))

        self.current_character = None
        self.current_timeline_entry = None
        self.current_timeline_index = None

        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        self.main_layout = QHBoxLayout(self.central_widget)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(0)

        self.setup_character_selector()
        self.setup_editor_panel()

        self.main_layout.addWidget(self.selector_panel)
        self.main_layout.addWidget(self.editor_panel, 1)

        self.selector_panel.setFixedWidth(220)
        self.editor_panel.setVisible(False)

        self.load_character_list()
        self.apply_theme()
        connect_theme_changed(self.on_theme_changed)

    # -----------------------------------------------------------------------
    # Selector panel
    # -----------------------------------------------------------------------

    def setup_character_selector(self):
        self.selector_panel = QWidget()
        layout = QVBoxLayout(self.selector_panel)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        lbl = QLabel(lit("title", "character"))
        set_standard_stylesheet(lbl, "section_label")
        layout.addWidget(lbl)

        self.character_list = QListWidget()
        set_standard_stylesheet(self.character_list)
        self.character_list.itemClicked.connect(self.handle_character_selection)
        layout.addWidget(self.character_list)

        self.add_char_btn = QPushButton(lit("new_character", "character"))
        set_standard_stylesheet(self.add_char_btn, "accent_button")
        self.add_char_btn.clicked.connect(self.add_new_character)
        layout.addWidget(self.add_char_btn)

        self.delete_char_btn = QPushButton(lit("delete_character", "character"))
        set_standard_stylesheet(self.delete_char_btn)
        self.delete_char_btn.clicked.connect(self.delete_current_character)
        self.delete_char_btn.setEnabled(False)
        layout.addWidget(self.delete_char_btn)

        set_standard_stylesheet(self.selector_panel, "side_panel")

    # -----------------------------------------------------------------------
    # Editor panel
    # -----------------------------------------------------------------------

    def setup_editor_panel(self):
        self.editor_panel = QSplitter(Qt.Horizontal)

        # --- Timeline list ---
        timeline_container = QWidget()
        tl_layout = QVBoxLayout(timeline_container)
        tl_layout.setContentsMargins(8, 8, 8, 8)
        tl_layout.setSpacing(6)

        tl_label = QLabel(lit("evolution", "character"))
        set_standard_stylesheet(tl_label, "section_label")
        tl_layout.addWidget(tl_label)

        self.timeline_list = QListWidget()
        set_standard_stylesheet(self.timeline_list)
        self.timeline_list.itemClicked.connect(self.load_timeline_entry)
        tl_layout.addWidget(self.timeline_list)

        self.add_entry_btn = QPushButton(lit("add_entry", "character"))
        set_standard_stylesheet(self.add_entry_btn)
        self.add_entry_btn.clicked.connect(self.add_timeline_entry)
        tl_layout.addWidget(self.add_entry_btn)

        self.delete_entry_btn = QPushButton(lit("delete_entry", "character"))
        set_standard_stylesheet(self.delete_entry_btn)
        self.delete_entry_btn.clicked.connect(self.delete_timeline_entry)
        self.delete_entry_btn.setEnabled(False)
        tl_layout.addWidget(self.delete_entry_btn)

        set_standard_stylesheet(timeline_container, "side_panel")
        timeline_container.setMinimumWidth(180)
        timeline_container.setMaximumWidth(240)
        self.editor_panel.addWidget(timeline_container)

        # --- Detail panel ---
        detail_scroll = QScrollArea()
        detail_scroll.setWidgetResizable(True)
        self.details_panel = QWidget()
        detail_layout = QVBoxLayout(self.details_panel)
        detail_layout.setContentsMargins(16, 16, 16, 16)
        detail_layout.setSpacing(10)

        # Headshot + base description
        top_row = QHBoxLayout()
        self.headshot_label = QLabel()
        self.headshot_label.setFixedSize(110, 110)
        self.headshot_label.setScaledContents(True)
        self.headshot_label.setStyleSheet("border: 1px solid #aaa; background: #eee;")
        top_row.addWidget(self.headshot_label)

        desc_col = QVBoxLayout()
        base_lbl = QLabel(lit("base_description", "character"))
        set_standard_stylesheet(base_lbl, "section_label")
        desc_col.addWidget(base_lbl)
        self.description_edit = QTextEdit()
        self.description_edit.setPlaceholderText(lit("base_description_placeholder", "character"))
        set_standard_stylesheet(self.description_edit, "text_edit")
        desc_col.addWidget(self.description_edit)
        top_row.addLayout(desc_col, 1)
        detail_layout.addLayout(top_row)

        # Timeline entry fields
        entry_lbl = QLabel(lit("timeline_entry", "character"))
        set_standard_stylesheet(entry_lbl, "section_label")
        detail_layout.addWidget(entry_lbl)

        form = QFormLayout()
        form.setSpacing(8)

        self.timestamp_input = QLineEdit()
        self.timestamp_input.setPlaceholderText("yyy-s-dd[.t]")
        set_standard_stylesheet(self.timestamp_input, "line_edit")

        self.evolution_name_input = QLineEdit()
        self.evolution_name_input.setPlaceholderText(lit("entry_name_placeholder", "character"))
        set_standard_stylesheet(self.evolution_name_input, "line_edit")

        self.appearance_input = QTextEdit()
        self.appearance_input.setPlaceholderText(lit("appearance_placeholder", "character"))
        set_standard_stylesheet(self.appearance_input, "text_edit")
        self.appearance_input.setFixedHeight(80)

        self.destination_input = QLineEdit()
        set_standard_stylesheet(self.destination_input, "line_edit")

        self.motivation_input = QTextEdit()
        set_standard_stylesheet(self.motivation_input, "text_edit")
        self.motivation_input.setFixedHeight(70)

        # Company: list of other characters + add/remove controls
        company_container = QWidget()
        company_layout = QHBoxLayout(company_container)
        company_layout.setContentsMargins(0, 0, 0, 0)
        company_layout.setSpacing(4)
        self.company_list = QListWidget()
        self.company_list.setFixedHeight(70)
        set_standard_stylesheet(self.company_list)
        company_layout.addWidget(self.company_list, 1)
        company_btns = QVBoxLayout()
        company_add_btn = QPushButton("+")
        company_add_btn.setFixedWidth(28)
        company_add_btn.setFixedHeight(28)
        set_standard_stylesheet(company_add_btn)
        company_add_btn.clicked.connect(self._add_company_member)
        company_remove_btn = QPushButton("−")
        company_remove_btn.setFixedWidth(28)
        company_remove_btn.setFixedHeight(28)
        set_standard_stylesheet(company_remove_btn)
        company_remove_btn.clicked.connect(self._remove_company_member)
        company_btns.addWidget(company_add_btn)
        company_btns.addWidget(company_remove_btn)
        company_btns.addStretch()
        company_layout.addLayout(company_btns)
        self.company_input = company_container  # kept as alias for form row

        self.location_input = QLineEdit()
        set_standard_stylesheet(self.location_input, "line_edit")

        self.inventory_input = QTextEdit()
        self.inventory_input.setPlaceholderText(lit("inventory_placeholder", "character"))
        set_standard_stylesheet(self.inventory_input, "text_edit")
        self.inventory_input.setFixedHeight(70)

        self.status_input = QTextEdit()
        self.status_input.setPlaceholderText(lit("status_placeholder", "character"))
        set_standard_stylesheet(self.status_input, "text_edit")
        self.status_input.setFixedHeight(70)

        for label, widget in [
            (lit("timestamp", "character"), self.timestamp_input),
            (lit("entry_name", "character"), self.evolution_name_input),
            (lit("appearance", "character"), self.appearance_input),
            (lit("destination", "character"), self.destination_input),
            (lit("motivation", "character"), self.motivation_input),
            (lit("company", "character"), self.company_input),
            (lit("location", "character"), self.location_input),
            (lit("inventory", "character"), self.inventory_input),
            (lit("status", "character"), self.status_input),
        ]:
            lbl = QLabel(label)
            set_standard_stylesheet(lbl, "section_label")
            form.addRow(lbl, widget)

        detail_layout.addLayout(form)

        self.save_button = QPushButton(lit("save_changes", "character"))
        set_standard_stylesheet(self.save_button, "accent_button")
        self.save_button.clicked.connect(self.save_changes)
        detail_layout.addWidget(self.save_button)
        detail_layout.addStretch()

        detail_scroll.setWidget(self.details_panel)
        set_standard_stylesheet(detail_scroll, "canvas")
        self.editor_panel.addWidget(detail_scroll)
        self.editor_panel.setSizes([200, 800])

    # -----------------------------------------------------------------------
    # Data operations
    # -----------------------------------------------------------------------

    def load_character_list(self):
        fg = QColor(get_theme()['TEXT_COLOR'])
        self.character_list.clear()
        for c in load_characters():
            short = c.get("name", "")
            full = c.get("full_name", "")
            display = f"{short} ({full})" if full and full != short else short
            item = QListWidgetItem(display)
            item.setData(Qt.UserRole, short)
            item.setForeground(fg)
            self.character_list.addItem(item)

    def add_new_character(self):
        name, ok = QInputDialog.getText(self, lit("new_char_dialog", "character"), lit("short_name_label", "character"))
        if not ok or not name.strip():
            return
        name = name.strip()
        if name in load_character_names():
            QMessageBox.warning(self, lit("delete_character", "character"), f"A character named '{name}' already exists.")
            return
        full_name, ok2 = QInputDialog.getText(self, lit("full_name_dialog", "character"), lit("full_name_label", "character"))
        if not ok2:
            return
        char_data = {
            "name": name,
            "full_name": full_name.strip() or name,
            "description": "",
            "headshot": "",
        }
        add_character(char_data)
        # Create empty evolution file
        save_character_evolution(name, [])
        self.load_character_list()
        # Select the new character
        for i in range(self.character_list.count()):
            item = self.character_list.item(i)
            if item.data(Qt.UserRole) == name:
                self.character_list.setCurrentItem(item)
                self.handle_character_selection(item)
                break

    def delete_current_character(self):
        if not self.current_character:
            return
        name = self.current_character["base"].get("name", "")
        reply = QMessageBox.question(self, lit("delete_character", "character"),
                                     lit("delete_char_msg", "character").format(name=name),
                                     QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.Yes:
            delete_character(name)
            self.current_character = None
            self.editor_panel.setVisible(False)
            self.delete_char_btn.setEnabled(False)
            self.load_character_list()

    def handle_character_selection(self, item):
        name = item.data(Qt.UserRole) or item.text().split(" (")[0]
        base_data = load_character(name)
        evolution_data = load_character_changes(name) or []
        self.current_character = {"base": base_data or {}, "evolution": evolution_data}
        self.load_character()
        self.delete_char_btn.setEnabled(True)

    def load_character(self):
        self.editor_panel.setVisible(True)
        char = self.current_character

        headshot_file = char["base"].get("headshot", "")
        if headshot_file and os.path.exists(headshot_file):
            self.headshot_label.setPixmap(load_headshot(headshot_file))
        else:
            self.headshot_label.clear()
            self.headshot_label.setText(lit("no_image", "character"))
            self.headshot_label.setAlignment(Qt.AlignCenter)

        self.description_edit.setText(char["base"].get("description", ""))

        fg = QColor(get_theme()['TEXT_COLOR'])
        self.timeline_list.clear()
        for entry in char["evolution"]:
            ts = entry.get("timestamp", "?")
            name = entry.get("name", lit("unnamed", "character"))
            tl_item = QListWidgetItem(f"{ts} — {name}")
            tl_item.setForeground(fg)
            self.timeline_list.addItem(tl_item)

        self.current_timeline_entry = None
        self.current_timeline_index = None
        self.delete_entry_btn.setEnabled(False)
        self._clear_entry_fields()

    def add_timeline_entry(self):
        if not self.current_character:
            return
        new_entry = {
            "timestamp": "",
            "name": lit("new_entry_name", "character"),
            "appearance": [],
            "destination": "",
            "motivation": "",
            "company": [],
            "location": "",
            "inventory": "",
            "status": [],
        }
        self.current_character["evolution"].append(new_entry)
        idx = len(self.current_character["evolution"]) - 1
        ne = QListWidgetItem(f" — New Entry")
        ne.setForeground(QColor(get_theme()['TEXT_COLOR']))
        self.timeline_list.addItem(ne)
        self.timeline_list.setCurrentRow(idx)
        self.load_timeline_entry(self.timeline_list.item(idx))

    def delete_timeline_entry(self):
        if self.current_timeline_index is None:
            return
        reply = QMessageBox.question(self, lit("delete_entry", "character"), lit("delete_entry_msg", "character"),
                                     QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.Yes:
            self.current_character["evolution"].pop(self.current_timeline_index)
            self.current_timeline_entry = None
            self.current_timeline_index = None
            char_name = self.current_character["base"].get("name", "")
            save_character(self.current_character["base"])
            save_character_evolution(char_name, self.current_character["evolution"])
            self.load_character()

    def load_timeline_entry(self, item):
        index = self.timeline_list.row(item)
        self.current_timeline_index = index
        self.current_timeline_entry = self.current_character["evolution"][index]
        entry = self.current_timeline_entry
        self.timestamp_input.setText(entry.get("timestamp", ""))
        self.evolution_name_input.setText(entry.get("name", ""))
        self.appearance_input.setPlainText("\n".join(entry.get("appearance", [])))
        self.destination_input.setText(entry.get("destination", ""))
        self.motivation_input.setPlainText(entry.get("motivation", ""))
        fg = QColor(get_theme()['TEXT_COLOR'])
        self.company_list.clear()
        for member in entry.get("company", []):
            ci = QListWidgetItem(member)
            ci.setForeground(fg)
            self.company_list.addItem(ci)
        self.location_input.setText(entry.get("location", ""))
        self.inventory_input.setPlainText(entry.get("inventory", ""))
        self.status_input.setPlainText("\n".join(entry.get("status", [])))
        self.delete_entry_btn.setEnabled(True)

    def _clear_entry_fields(self):
        for widget in [self.timestamp_input, self.evolution_name_input,
                       self.destination_input, self.location_input]:
            widget.clear()
        for widget in [self.appearance_input, self.motivation_input,
                       self.inventory_input, self.status_input]:
            widget.clear()
        self.company_list.clear()

    def save_changes(self):
        if not self.current_character:
            return

        # Save base data
        base = self.current_character["base"]
        base["description"] = self.description_edit.toPlainText()
        save_character(base)

        # Save current timeline entry
        if self.current_timeline_entry is not None and self.current_timeline_index is not None:
            updated = {
                "timestamp": self.timestamp_input.text(),
                "name": self.evolution_name_input.text(),
                "appearance": [l for l in self.appearance_input.toPlainText().splitlines() if l.strip()],
                "destination": self.destination_input.text(),
                "motivation": self.motivation_input.toPlainText(),
                "company": [self.company_list.item(i).text() for i in range(self.company_list.count())],
                "location": self.location_input.text(),
                "inventory": self.inventory_input.toPlainText(),
                "status": [l for l in self.status_input.toPlainText().splitlines() if l.strip()],
            }
            self.current_character["evolution"][self.current_timeline_index] = updated
            self.current_timeline_entry = updated
            # Refresh timeline list label
            ts = updated["timestamp"] or "?"
            name = updated["name"] or lit("unnamed", "character")
            self.timeline_list.item(self.current_timeline_index).setText(f"{ts} — {name}")

        char_name = self.current_character["base"].get("name", "")
        save_character_evolution(char_name, self.current_character["evolution"])

    def _add_company_member(self):
        current = [self.company_list.item(i).text() for i in range(self.company_list.count())]
        available = [n for n in load_character_names() if n not in current]
        if not available:
            QMessageBox.information(self, "No characters", "No other characters available.")
            return
        name, ok = QInputDialog.getItem(self, lit("add_to_company", "character"), lit("choose_character", "character"), available, 0, False)
        if ok and name:
            ci = QListWidgetItem(name)
            ci.setForeground(QColor(get_theme()['TEXT_COLOR']))
            self.company_list.addItem(ci)

    def _remove_company_member(self):
        row = self.company_list.currentRow()
        if row >= 0:
            self.company_list.takeItem(row)

    def apply_theme(self):
        style_window_base(self)
        # Re-apply list styles so palette colours are refreshed
        set_standard_stylesheet(self.character_list)
        set_standard_stylesheet(self.timeline_list)
        set_standard_stylesheet(self.company_list)

    def on_theme_changed(self, _):
        self.apply_theme()
