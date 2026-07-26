from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QListWidget, QPushButton, QMainWindow,
    QLineEdit, QTextEdit, QCheckBox, QComboBox, QFormLayout, QStackedWidget,
    QInputDialog, QLabel, QListWidgetItem,
)
from PySide6.QtGui import QColor
from PySide6.QtCore import Qt

from core.theme_manager import get_theme, connect_theme_changed
from core.config import SCREEN_HEIGHT, SCREEN_WIDTH, BASE_PROJ
from core.odt_parser import extract_chapters_from_odt
from core.resource_handler import (
    load_note, load_notes, save_note, delete_note, get_odt_path,
)
from core.styling import apply_input_border, set_standard_stylesheet, style_window_base
from core.localization import lit


class NotesManagerWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(lit("manage_title", "notes"))
        self.setMinimumSize(int(SCREEN_WIDTH // 2.5), int(SCREEN_HEIGHT // 2.5))

        self.theme = get_theme()
        self.setup_parts = {}

        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        self.main_layout = QHBoxLayout(self.central_widget)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(0)

        self.build_left_panel()
        self.build_right_panel()

        self.load_notes()
        self.apply_theme()
        connect_theme_changed(self.on_theme_changed)

    def build_left_panel(self):
        left_panel = QVBoxLayout()
        left_panel.setContentsMargins(12, 12, 12, 12)
        left_panel.setSpacing(8)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(lit("search_placeholder", "notes"))
        self.search_input.textChanged.connect(self.load_notes)

        self.type_filter = QComboBox()
        self.type_filter.addItems([lit("all_types", "notes"), "Note", "Setup", "ToDo"])
        self.type_filter.currentTextChanged.connect(self.load_notes)

        self.include_archived_checkbox = QCheckBox(lit("include_archived", "notes"))
        self.include_archived_checkbox.setChecked(False)
        self.include_archived_checkbox.stateChanged.connect(self.load_notes)

        odt_path = get_odt_path()
        try:
            chapter_titles = [c["title"] for c in extract_chapters_from_odt(odt_path)]
        except Exception:
            chapter_titles = []

        self.chapter_filter = QComboBox()
        self.chapter_filter.addItems([lit("all_chapters", "notes")] + chapter_titles)
        self.chapter_filter.currentTextChanged.connect(self.load_notes)

        self.note_list_widget = QListWidget()
        self.note_list_widget.itemClicked.connect(self.handle_note_clicked)

        self.add_note_button = QPushButton(lit("new_note", "notes"))
        self.add_note_button.clicked.connect(self.add_note)

        self.add_todo_button = QPushButton(lit("new_todo", "notes"))
        self.add_todo_button.clicked.connect(self.add_todo)

        self.close_button = QPushButton(lit("close"))
        self.close_button.clicked.connect(self.close)

        for widget in [self.search_input, self.type_filter, self.chapter_filter]:
            apply_input_border(widget)
        apply_input_border(self.note_list_widget)
        set_standard_stylesheet(self.include_archived_checkbox)

        for widget in [
            self.search_input, self.type_filter, self.chapter_filter,
            self.include_archived_checkbox, self.note_list_widget,
            self.add_note_button, self.add_todo_button, self.close_button,
        ]:
            left_panel.addWidget(widget)

        left_container = QWidget()
        left_container.setLayout(left_panel)
        set_standard_stylesheet(left_container, "side_panel")
        left_container.setFixedWidth(280)
        self.main_layout.addWidget(left_container)

    def build_right_panel(self):
        self.form_area = QStackedWidget()
        self.right_panel = QVBoxLayout()
        self.right_panel.setContentsMargins(16, 16, 16, 16)
        self.right_panel.setSpacing(8)
        self.right_panel.addWidget(self.form_area)

        btn_row = QHBoxLayout()
        self.save_button = QPushButton(lit("save"))
        self.save_button.clicked.connect(self.save_note)
        self.delete_button = QPushButton(lit("delete"))
        self.delete_button.clicked.connect(self.delete_note)
        btn_row.addWidget(self.save_button)
        btn_row.addWidget(self.delete_button)
        self.right_panel.addLayout(btn_row)

        right_container = QWidget()
        right_container.setLayout(self.right_panel)
        set_standard_stylesheet(right_container, "canvas")
        self.main_layout.addWidget(right_container, 1)

    def handle_note_clicked(self, item):
        self.current_note = item.data(Qt.UserRole) or item.text()
        note_data = load_note(self.current_note)
        if note_data:
            self.display_note_editor(note_data)

    def display_note_editor(self, note):
        self.form_area.hide()
        self.form_area = QStackedWidget()
        form_layout = QFormLayout()
        form_layout.setSpacing(8)

        self.note_type = note.get("type")

        self.name_input = QLineEdit(note.get("name", ""))
        self.name_input.setCursorPosition(0)
        self.chapter_input = QLineEdit(note.get("chapter", ""))
        self.chapter_input.setCursorPosition(0)
        self.sentence_input = QLineEdit(note.get("sentence", ""))
        self.sentence_input.setCursorPosition(0)

        if self.note_type != "todo":
            self.description_input = QLineEdit(note.get("description", ""))
            self.description_input.setCursorPosition(0)
        else:
            self.description_input = QTextEdit(note.get("description", ""))

        self.chapter_input.setReadOnly(True)
        self.sentence_input.setReadOnly(True)

        for w in [self.name_input, self.chapter_input, self.sentence_input, self.description_input]:
            apply_input_border(w)

        self.archived_checkbox = QCheckBox(lit("archived", "notes"))
        self.archived_checkbox.setChecked(note.get("archived", False))
        set_standard_stylesheet(self.archived_checkbox)

        form_layout.addRow(lit("form_title", "notes"), self.name_input)
        form_layout.addRow(lit("form_chapter", "notes"), self.chapter_input)
        form_layout.addRow(lit("form_sentence", "notes"), self.sentence_input)
        form_layout.addRow(lit("form_description", "notes"), self.description_input)
        form_layout.addRow(self.archived_checkbox)

        if self.note_type == "note":
            self.note_text = QTextEdit(note.get("note", ""))
            apply_input_border(self.note_text)
            form_layout.addRow(lit("form_note", "notes"), self.note_text)

        elif self.note_type == "setup":
            self.setup_parts = {}
            for state in ["reinforced", "resolved"]:
                self.setup_parts[state] = {
                    "chapter": QLineEdit(note.get(state, {}).get("chapter", "")),
                    "sentence": QLineEdit(note.get(state, {}).get("sentence", "")),
                    "desc": QLineEdit(note.get(state, {}).get("description", "")),
                }
                for key in ["chapter", "sentence"]:
                    self.setup_parts[state][key].setReadOnly(True)
                    self.setup_parts[state][key].setCursorPosition(0)
                self.setup_parts[state]["desc"].setCursorPosition(0)
                for w in self.setup_parts[state].values():
                    apply_input_border(w)
                state_lbl = lit(state, "notes")
                form_layout.addRow(f"{state_lbl} {lit('form_chapter', 'notes')}", self.setup_parts[state]["chapter"])
                form_layout.addRow(f"{state_lbl} {lit('form_sentence', 'notes')}", self.setup_parts[state]["sentence"])
                form_layout.addRow(f"{state_lbl} {lit('form_description', 'notes')}", self.setup_parts[state]["desc"])

        elif self.note_type == "todo":
            self.todo_done = QCheckBox(lit("done", "notes"))
            self.todo_done.setChecked(note.get("done", False))
            set_standard_stylesheet(self.todo_done)
            form_layout.addRow(self.todo_done)

        if self.sentence_input.text() == "-":
            lbl_key = "assign_chapter" if self.chapter_input.text() == "-" else "change_chapter"
            self.add_chapter_button = QPushButton(lit(lbl_key, "notes"))
            self.add_chapter_button.clicked.connect(self.choose_chapter)
            set_standard_stylesheet(self.add_chapter_button)
            form_layout.addWidget(self.add_chapter_button)

        container = QWidget()
        container.setLayout(form_layout)
        set_standard_stylesheet(container, "canvas")
        self.form_area.addWidget(container)
        self.right_panel.insertWidget(0, self.form_area)
        self.form_area.show()

    def choose_chapter(self):
        chapters = [self.chapter_filter.itemText(i) for i in range(1, self.chapter_filter.count())]
        item, ok = QInputDialog.getItem(self, "Assign Chapter", "Select a Chapter:", chapters, editable=False)
        if ok:
            self.chapter_input.setText(item)

    def save_note(self):
        if not hasattr(self, "current_note"):
            return

        new_data = {
            "type": self.note_type,
            "name": self.name_input.text(),
            "chapter": self.chapter_input.text(),
            "sentence": self.sentence_input.text(),
            "archived": self.archived_checkbox.isChecked(),
            "description": (
                self.description_input.text()
                if isinstance(self.description_input, QLineEdit)
                else self.description_input.toPlainText()
            ),
        }

        if self.note_type == "note":
            new_data["note"] = self.note_text.toPlainText()
        elif self.note_type == "setup":
            for state in ["reinforced", "resolved"]:
                new_data[state] = {
                    "chapter": self.setup_parts[state]["chapter"].text(),
                    "sentence": self.setup_parts[state]["sentence"].text(),
                    "description": self.setup_parts[state]["desc"].text(),
                }
        elif self.note_type == "todo":
            new_data["done"] = self.todo_done.isChecked()

        save_note(self.current_note or self.name_input.text(), new_data)
        self.load_notes()

    def add_note(self):
        note = {"type": "note", "chapter": "-", "sentence": "-"}
        self.current_note = None
        self.display_note_editor(note)

    def add_todo(self):
        note = {"type": "todo", "chapter": "-", "sentence": "-"}
        self.current_note = None
        self.display_note_editor(note)

    def delete_note(self):
        try:
            delete_note(self.current_note)
            self.load_notes()
            self.form_area.hide()
        except Exception:
            pass

    def load_notes(self):
        self.note_list_widget.clear()
        search_text = self.search_input.text().lower()
        type_filter = self.type_filter.currentText()
        chapter_filter = self.chapter_filter.currentText()
        include_archived = self.include_archived_checkbox.isChecked()

        type_key = type_filter.lower() if self.type_filter.currentIndex() != 0 else None
        notes = load_notes(type=type_key)
        for file, data in notes:
            name = data.get("name", "")
            if not include_archived and data.get("archived", False):
                continue
            display = name or file.replace(".json", "")
            name_match = search_text in display.lower() or search_text in file
            chapter_match = self.chapter_filter.currentIndex() == 0 or data.get("chapter") == chapter_filter
            if name_match and chapter_match:
                item = QListWidgetItem(display)
                item.setData(Qt.UserRole, file.replace(".json", ""))
                item.setForeground(QColor(get_theme()['TEXT_COLOR']))
                self.note_list_widget.addItem(item)

    def apply_theme(self):
        style_window_base(self)
        for btn in [self.close_button, self.save_button, self.delete_button,
                    self.add_note_button, self.add_todo_button]:
            set_standard_stylesheet(btn)

    def on_theme_changed(self, _):
        self.theme = get_theme()
        self.apply_theme()
