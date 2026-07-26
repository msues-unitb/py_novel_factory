from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QListWidget, QPushButton,
    QLabel, QLineEdit, QTextEdit, QComboBox, QSplitter, QInputDialog,
    QMessageBox, QDialog, QDialogButtonBox, QFormLayout, QListWidgetItem,
    QFrame, QCheckBox, QScrollArea,
)
from PySide6.QtCore import Qt

from core.theme_manager import get_theme, connect_theme_changed
from core.config import SCREEN_WIDTH, SCREEN_HEIGHT, BASE_PROJ
from core.resource_handler import (
    load_subplots, load_subplot, save_subplot, delete_subplot,
    load_chapters, get_odt_path,
)
from core.odt_parser import extract_chapters_from_odt
from core.styling import set_standard_stylesheet, apply_input_border, style_window_base
from core.localization import lit
from ui.glossary_window import TagChip


STATUSES = ["Active", "Resolved", "Abandoned", "On Hold"]
STATUS_COLORS = {
    "Active": "#d4edda",
    "Resolved": "#cce5ff",
    "Abandoned": "#f8d7da",
    "On Hold": "#fff3cd",
}


class SubplotWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(lit("title", "subplot"))
        self.setMinimumSize(int(SCREEN_WIDTH * 0.65), int(SCREEN_HEIGHT * 0.65))

        self.current_subplot = None

        # Load chapter list for beat assignment
        odt_path = get_odt_path(BASE_PROJ)
        try:
            self.all_chapters = extract_chapters_from_odt(odt_path)
        except Exception:
            self.all_chapters = []

        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        main_layout = QHBoxLayout(self.central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        self.build_left_panel(main_layout)
        self.build_right_panel(main_layout)

        self.load_subplot_list()
        self.apply_theme()
        connect_theme_changed(self.on_theme_changed)

    # -----------------------------------------------------------------------
    # Left panel: subplot list
    # -----------------------------------------------------------------------

    def build_left_panel(self, parent_layout):
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        header = QLabel(lit("title", "subplot"))
        set_standard_stylesheet(header, "section_label")
        layout.addWidget(header)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(lit("filter_placeholder", "subplot"))
        apply_input_border(self.search_input)
        self.search_input.textChanged.connect(self.load_subplot_list)
        layout.addWidget(self.search_input)

        self.status_filter = QComboBox()
        self.status_filter.addItem(lit("all_statuses", "subplot"))
        self.status_filter.addItems(STATUSES)
        set_standard_stylesheet(self.status_filter, "combobox")
        self.status_filter.currentTextChanged.connect(self.load_subplot_list)
        layout.addWidget(self.status_filter)

        self.subplot_list = QListWidget()
        set_standard_stylesheet(self.subplot_list)
        self.subplot_list.itemClicked.connect(self.handle_subplot_clicked)
        layout.addWidget(self.subplot_list, 1)

        self.add_btn = QPushButton(lit("new_subplot", "subplot"))
        set_standard_stylesheet(self.add_btn, "accent_button")
        self.add_btn.clicked.connect(self.add_subplot)
        layout.addWidget(self.add_btn)

        self.delete_btn = QPushButton(lit("delete_subplot", "subplot"))
        set_standard_stylesheet(self.delete_btn)
        self.delete_btn.clicked.connect(self.delete_current_subplot)
        self.delete_btn.setEnabled(False)
        layout.addWidget(self.delete_btn)

        set_standard_stylesheet(panel, "side_panel")
        panel.setFixedWidth(260)
        parent_layout.addWidget(panel)

    # -----------------------------------------------------------------------
    # Right panel: subplot detail editor
    # -----------------------------------------------------------------------

    def build_right_panel(self, parent_layout):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)

        self.detail_widget = QWidget()
        self.detail_layout = QVBoxLayout(self.detail_widget)
        self.detail_layout.setContentsMargins(20, 20, 20, 20)
        self.detail_layout.setSpacing(12)

        # Placeholder when nothing selected
        self.placeholder_lbl = QLabel(lit("placeholder", "subplot"))
        self.placeholder_lbl.setAlignment(Qt.AlignCenter)
        set_standard_stylesheet(self.placeholder_lbl)
        self.detail_layout.addWidget(self.placeholder_lbl)

        self.detail_form = QWidget()
        self.detail_form.setVisible(False)
        form_layout = QVBoxLayout(self.detail_form)
        form_layout.setSpacing(10)

        # --- Name ---
        name_lbl = QLabel(lit("name", "subplot"))
        set_standard_stylesheet(name_lbl, "section_label")
        form_layout.addWidget(name_lbl)
        self.name_input = QLineEdit()
        apply_input_border(self.name_input)
        form_layout.addWidget(self.name_input)

        # --- Status ---
        status_lbl = QLabel(lit("status", "subplot"))
        set_standard_stylesheet(status_lbl, "section_label")
        form_layout.addWidget(status_lbl)
        self.status_combo = QComboBox()
        self.status_combo.addItems(STATUSES)
        set_standard_stylesheet(self.status_combo, "combobox")
        form_layout.addWidget(self.status_combo)

        # --- Tags (chip system) ---
        tags_lbl = QLabel(lit("tags", "subplot"))
        set_standard_stylesheet(tags_lbl, "section_label")
        form_layout.addWidget(tags_lbl)

        self.tags_chips_widget = QWidget()
        self.tags_chips_layout = QHBoxLayout(self.tags_chips_widget)
        self.tags_chips_layout.setContentsMargins(0, 0, 0, 0)
        self.tags_chips_layout.setSpacing(4)
        self.tags_chips_layout.addStretch()
        form_layout.addWidget(self.tags_chips_widget)

        tag_add_row = QHBoxLayout()
        self.new_tag_input = QLineEdit()
        self.new_tag_input.setPlaceholderText(lit("new_tag_placeholder", "subplot"))
        self.new_tag_input.setFixedWidth(160)
        apply_input_border(self.new_tag_input)
        self.new_tag_input.returnPressed.connect(self._add_tag_from_input)
        _tag_add_btn = QPushButton(lit("add_tag", "subplot"))
        set_standard_stylesheet(_tag_add_btn)
        _tag_add_btn.clicked.connect(self._add_tag_from_input)
        tag_add_row.addWidget(self.new_tag_input)
        tag_add_row.addWidget(_tag_add_btn)
        tag_add_row.addStretch()
        form_layout.addLayout(tag_add_row)

        # --- Description ---
        desc_lbl = QLabel(lit("description", "subplot"))
        set_standard_stylesheet(desc_lbl, "section_label")
        form_layout.addWidget(desc_lbl)
        self.description_edit = QTextEdit()
        self.description_edit.setPlaceholderText(lit("description_placeholder", "subplot"))
        set_standard_stylesheet(self.description_edit, "text_edit")
        self.description_edit.setFixedHeight(100)
        form_layout.addWidget(self.description_edit)

        # --- Span: Acts ---
        acts_lbl = QLabel(lit("acts_involved", "subplot"))
        set_standard_stylesheet(acts_lbl, "section_label")
        form_layout.addWidget(acts_lbl)
        acts_row = QHBoxLayout()
        self.acts_list = QListWidget()
        self.acts_list.setSelectionMode(QListWidget.MultiSelection)
        set_standard_stylesheet(self.acts_list)
        self.acts_list.setFixedHeight(80)
        acts_row.addWidget(self.acts_list)
        form_layout.addLayout(acts_row)

        # Populate acts
        seen_acts = []
        for ch in self.all_chapters:
            act = ch.get("act", "")
            if act and act not in seen_acts:
                seen_acts.append(act)
        for act in seen_acts:
            self.acts_list.addItem(act)

        # --- Span: Chapters ---
        chaps_lbl = QLabel(lit("chapters_involved", "subplot"))
        set_standard_stylesheet(chaps_lbl, "section_label")
        form_layout.addWidget(chaps_lbl)
        self.chapters_list = QListWidget()
        self.chapters_list.setSelectionMode(QListWidget.MultiSelection)
        set_standard_stylesheet(self.chapters_list)
        self.chapters_list.setFixedHeight(120)
        for ch in self.all_chapters:
            self.chapters_list.addItem(ch["title"])
        form_layout.addWidget(self.chapters_list)

        # --- Beats ---
        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        set_standard_stylesheet(sep)
        form_layout.addWidget(sep)

        beats_hdr = QHBoxLayout()
        beats_lbl = QLabel(lit("beats", "subplot"))
        set_standard_stylesheet(beats_lbl, "section_label")
        beats_hdr.addWidget(beats_lbl)
        beats_hdr.addStretch()
        self.add_beat_btn = QPushButton(lit("add_beat", "subplot"))
        set_standard_stylesheet(self.add_beat_btn)
        self.add_beat_btn.clicked.connect(self.add_beat)
        beats_hdr.addWidget(self.add_beat_btn)
        form_layout.addLayout(beats_hdr)

        self.beats_container = QVBoxLayout()
        self.beats_widget = QWidget()
        self.beats_widget.setLayout(self.beats_container)
        form_layout.addWidget(self.beats_widget)

        # --- Save ---
        sep2 = QFrame()
        sep2.setFrameShape(QFrame.HLine)
        set_standard_stylesheet(sep2)
        form_layout.addWidget(sep2)

        self.save_btn = QPushButton(lit("save", "subplot"))
        set_standard_stylesheet(self.save_btn, "accent_button")
        self.save_btn.clicked.connect(self.save_subplot)
        form_layout.addWidget(self.save_btn)

        self.detail_layout.addWidget(self.detail_form)
        self.detail_layout.addStretch()

        scroll.setWidget(self.detail_widget)
        set_standard_stylesheet(scroll, "canvas")
        parent_layout.addWidget(scroll, 1)

    # -----------------------------------------------------------------------
    # Beat management
    # -----------------------------------------------------------------------

    def _clear_beats_ui(self):
        while self.beats_container.count():
            item = self.beats_container.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def _add_beat_row(self, beat_data=None):
        beat_data = beat_data or {}
        row_widget = QWidget()
        row_layout = QHBoxLayout(row_widget)
        row_layout.setContentsMargins(0, 0, 0, 0)
        row_layout.setSpacing(6)

        # Chapter selector
        chapter_combo = QComboBox()
        chapter_combo.addItem(lit("chapter_placeholder", "subplot"))
        for ch in self.all_chapters:
            chapter_combo.addItem(ch["title"])
        set_standard_stylesheet(chapter_combo, "combobox")
        chapter_combo.setFixedWidth(200)
        if beat_data.get("chapter"):
            idx = chapter_combo.findText(beat_data["chapter"])
            if idx >= 0:
                chapter_combo.setCurrentIndex(idx)

        note_edit = QLineEdit()
        note_edit.setPlaceholderText(lit("beat_placeholder", "subplot"))
        apply_input_border(note_edit)
        note_edit.setText(beat_data.get("note", ""))

        remove_btn = QPushButton("✕")
        remove_btn.setFixedWidth(28)
        remove_btn.setFixedHeight(28)
        set_standard_stylesheet(remove_btn)
        remove_btn.clicked.connect(lambda: self._remove_beat_row(row_widget))

        row_layout.addWidget(chapter_combo)
        row_layout.addWidget(note_edit, 1)
        row_layout.addWidget(remove_btn)

        self.beats_container.addWidget(row_widget)

    def _remove_beat_row(self, widget):
        self.beats_container.removeWidget(widget)
        widget.deleteLater()

    def add_beat(self):
        self._add_beat_row()

    def _collect_beats(self):
        beats = []
        for i in range(self.beats_container.count()):
            w = self.beats_container.itemAt(i).widget()
            if not w:
                continue
            layout = w.layout()
            chapter_combo = layout.itemAt(0).widget()
            note_edit = layout.itemAt(1).widget()
            chapter = chapter_combo.currentText() if chapter_combo.currentIndex() > 0 else ""
            note = note_edit.text().strip()
            if chapter or note:
                beats.append({"chapter": chapter, "note": note})
        return beats

    # -----------------------------------------------------------------------
    # Data operations
    # -----------------------------------------------------------------------

    def load_subplot_list(self):
        self.subplot_list.clear()
        subplots = load_subplots()
        search = self.search_input.text().lower()
        status_f = self.status_filter.currentText()

        for name, data in sorted(subplots.items()):
            if search and search not in name.lower():
                continue
            status = data.get("status", "Active")
            if status_f != "All Statuses" and status != status_f:
                continue
            item = QListWidgetItem(name)
            color = STATUS_COLORS.get(status, "#ffffff")
            item.setBackground(QColor(color))
            item.setForeground(QColor("#1a1a1a"))  # dark text on light status bg
            self.subplot_list.addItem(item)

    def handle_subplot_clicked(self, item):
        self.current_subplot = item.text()
        self.load_subplot_detail(self.current_subplot)
        self.delete_btn.setEnabled(True)

    def load_subplot_detail(self, name):
        data = load_subplot(name) or {}
        self.placeholder_lbl.setVisible(False)
        self.detail_form.setVisible(True)

        self.name_input.setText(name)
        idx = self.status_combo.findText(data.get("status", "Active"))
        self.status_combo.setCurrentIndex(max(idx, 0))
        self._rebuild_tags(data.get("tags", []))
        self.description_edit.setPlainText(data.get("description", ""))

        # Select acts
        involved_acts = set(data.get("acts", []))
        for i in range(self.acts_list.count()):
            item = self.acts_list.item(i)
            item.setSelected(item.text() in involved_acts)

        # Select chapters
        involved_chapters = set(data.get("chapters", []))
        for i in range(self.chapters_list.count()):
            item = self.chapters_list.item(i)
            item.setSelected(item.text() in involved_chapters)

        # Load beats
        self._clear_beats_ui()
        for beat in data.get("beats", []):
            self._add_beat_row(beat)

    def add_subplot(self):
        name, ok = QInputDialog.getText(self, lit("new_subplot", "subplot"), lit("name", "subplot") + ":")
        if not ok or not name.strip():
            return
        name = name.strip()
        if load_subplot(name) is not None:
            QMessageBox.warning(self, "Exists", f"A subplot named '{name}' already exists.")
            return
        save_subplot(name, {
            "status": "Active",
            "description": "",
            "tags": [],
            "acts": [],
            "chapters": [],
            "beats": [],
        })
        self.load_subplot_list()
        # Select it
        items = self.subplot_list.findItems(name, Qt.MatchExactly)
        if items:
            self.subplot_list.setCurrentItem(items[0])
            self.handle_subplot_clicked(items[0])

    def delete_current_subplot(self):
        if not self.current_subplot:
            return
        reply = QMessageBox.question(self, "Delete Subplot",
                                     f"Delete '{self.current_subplot}'?",
                                     QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.Yes:
            delete_subplot(self.current_subplot)
            self.current_subplot = None
            self.detail_form.setVisible(False)
            self.placeholder_lbl.setVisible(True)
            self.delete_btn.setEnabled(False)
            self.load_subplot_list()

    def save_subplot(self):
        name = self.name_input.text().strip()
        if not name:
            QMessageBox.warning(self, "No Name", "Subplot must have a name.")
            return

        tags = self._current_tags()
        acts = [self.acts_list.item(i).text()
                for i in range(self.acts_list.count())
                if self.acts_list.item(i).isSelected()]
        chapters = [self.chapters_list.item(i).text()
                    for i in range(self.chapters_list.count())
                    if self.chapters_list.item(i).isSelected()]
        beats = self._collect_beats()

        data = {
            "status": self.status_combo.currentText(),
            "description": self.description_edit.toPlainText(),
            "tags": tags,
            "acts": acts,
            "chapters": chapters,
            "beats": beats,
        }

        # Handle rename
        if self.current_subplot and name != self.current_subplot:
            delete_subplot(self.current_subplot)

        save_subplot(name, data)
        self.current_subplot = name
        self.load_subplot_list()
        items = self.subplot_list.findItems(name, Qt.MatchExactly)
        if items:
            self.subplot_list.setCurrentItem(items[0])

    # -----------------------------------------------------------------------
    # Tag chip helpers (mirrors GlossaryWindow)
    # -----------------------------------------------------------------------

    def _current_tags(self):
        tags = []
        for i in range(self.tags_chips_layout.count()):
            w = self.tags_chips_layout.itemAt(i).widget()
            if isinstance(w, TagChip):
                tags.append(w.tag)
        return tags

    def _rebuild_tags(self, tags):
        while self.tags_chips_layout.count():
            item = self.tags_chips_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for tag in tags:
            chip = TagChip(tag, self._remove_tag)
            self.tags_chips_layout.addWidget(chip)
        self.tags_chips_layout.addStretch()

    def _remove_tag(self, tag):
        self._rebuild_tags([t for t in self._current_tags() if t != tag])

    def _add_tag_from_input(self):
        tag = self.new_tag_input.text().strip()
        if not tag:
            return
        current = self._current_tags()
        if tag not in current:
            current.append(tag)
            self._rebuild_tags(current)
        self.new_tag_input.clear()

    # -----------------------------------------------------------------------
    # Theme
    # -----------------------------------------------------------------------

    def apply_theme(self):
        style_window_base(self)
        set_standard_stylesheet(self.subplot_list)
        set_standard_stylesheet(self.acts_list)
        set_standard_stylesheet(self.chapters_list)
        # Re-color status items — use dark text so it's readable on light status backgrounds
        for i in range(self.subplot_list.count()):
            item = self.subplot_list.item(i)
            item.setForeground(QColor("#1a1a1a"))

    def on_theme_changed(self, _):
        self.apply_theme()


# Allow QColor to be used in this file
from PySide6.QtGui import QColor
