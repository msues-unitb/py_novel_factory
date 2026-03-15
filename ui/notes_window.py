from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QListWidget, QPushButton, QMainWindow, QLineEdit, QTextEdit, QCheckBox, QComboBox, QFormLayout, QStackedWidget, QInputDialog
)
from PySide6.QtGui import QColor

from theme_manager import get_theme, connect_theme_changed
from config import SCREEN_HEIGHT, SCREEN_WIDTH, CHAPTER_ODT_PATH, BASE_PROJ
from odt_parser import extract_chapters_from_odt
from resource_handler import load_note, load_notes, save_note, delete_note
from styling import apply_input_border, set_standard_stylesheet

CHAPTER_ODT_PATH = CHAPTER_ODT_PATH[BASE_PROJ]

class NotesManagerWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Manage Notes")
        self.setMinimumSize(SCREEN_WIDTH // 2.5, SCREEN_HEIGHT // 2.5)

        self.theme = get_theme()
        self.setup_parts = {}

        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        self.main_layout = QHBoxLayout(self.central_widget)

        self.build_left_panel()
        self.build_right_panel()

        self.load_notes()
        self.apply_theme()
        connect_theme_changed(self.on_theme_changed)


    def build_left_panel(self):
        left_panel = QVBoxLayout()

        self.search_input = QLineEdit()
        self.search_input.setCursorPosition(0)
        self.search_input.setPlaceholderText("Search by name or title...")
        self.search_input.textChanged.connect(self.load_notes)

        self.type_filter = QComboBox()
        self.type_filter.addItems(["All Types", "Note", "Setup", "ToDo"])
        self.type_filter.currentTextChanged.connect(self.load_notes)

        self.include_archived_checkbox = QCheckBox("Include Archived")
        self.include_archived_checkbox.setChecked(False)
        self.include_archived_checkbox.stateChanged.connect(self.load_notes)
        set_standard_stylesheet(self.include_archived_checkbox)

        self.chapter_filter = QComboBox()
        self.chapter_filter.addItems(["All Chapters"] + [c["title"] for c in extract_chapters_from_odt(CHAPTER_ODT_PATH)])
        self.chapter_filter.currentTextChanged.connect(self.load_notes)

        self.note_list_widget = QListWidget()
        self.note_list_widget.itemClicked.connect(self.handle_note_clicked)

        self.add_note_button = QPushButton("New Note")
        self.add_note_button.clicked.connect(self.add_note)

        self.add_todo_button = QPushButton("New ToDo")
        self.add_todo_button.clicked.connect(self.add_todo)

        self.close_button = QPushButton("Close")
        self.close_button.clicked.connect(self.go_back_to_landing)

        for widget in [self.search_input, self.type_filter, self.chapter_filter, self.note_list_widget]:
            apply_input_border(widget)

        for widget in [self.search_input, self.type_filter, self.chapter_filter, self.include_archived_checkbox, self.note_list_widget, self.add_note_button, self.add_todo_button, self.close_button]:
            left_panel.addWidget(widget)

        left_container = QWidget()
        left_container.setLayout(left_panel)
        set_standard_stylesheet(left_container, "side_panel")
        self.main_layout.addWidget(left_container, 1)


    def build_right_panel(self):
        self.form_area = QStackedWidget()
        self.right_panel = QVBoxLayout()
        self.right_panel.addWidget(self.form_area)

        self.save_button = QPushButton("Save")
        self.save_button.clicked.connect(self.save_note)
        self.delete_button = QPushButton("Delete")
        self.delete_button.clicked.connect(self.delete_note)

        self.right_panel.addWidget(self.save_button)
        self.right_panel.addWidget(self.delete_button)

        right_container = QWidget()
        right_container.setLayout(self.right_panel)
        set_standard_stylesheet(right_container, "canvas")
        self.main_layout.addWidget(right_container, 3)


    def handle_note_clicked(self, item):
        self.current_note = item.text()
        note_data = load_note(self.current_note)
        if note_data:
            self.display_note_editor(note_data)


    def display_note_editor(self, note):
        self.form_area.hide()
        self.form_area = QStackedWidget()
        form_layout = QFormLayout()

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

        # Make chapter and sentence inputs read-only
        self.chapter_input.setReadOnly(True)
        self.sentence_input.setReadOnly(True)

        for input_widget in [self.name_input, self.chapter_input, self.sentence_input, self.description_input]:
            apply_input_border(input_widget)

        self.archived_checkbox = QCheckBox("Archived")
        self.archived_checkbox.setChecked(note.get("archived", False))
        set_standard_stylesheet(self.archived_checkbox)

        form_layout.addRow("Title", self.name_input)
        form_layout.addRow("Chapter", self.chapter_input)
        form_layout.addRow("Sentence", self.sentence_input)
        form_layout.addRow("Description", self.description_input)
        form_layout.addRow(self.archived_checkbox)

        if self.note_type == "note":
            self.note_text = QTextEdit(note.get("note", ""))
            apply_input_border(self.note_text)
            form_layout.addRow("Note", self.note_text)

        elif self.note_type == "setup":
            self.setup_parts = {}

            # Reinforcement part
            self.setup_parts["reinforced"] = {
                "chapter": QLineEdit(note.get("reinforced", {}).get("chapter", "")),
                "sentence": QLineEdit(note.get("reinforced", {}).get("sentence", "")),
                "desc": QLineEdit(note.get("reinforced", {}).get("description", ""))
            }
            self.setup_parts["reinforced"]["chapter"].setCursorPosition(0)
            self.setup_parts["reinforced"]["sentence"].setCursorPosition(0)
            self.setup_parts["reinforced"]["desc"].setCursorPosition(0)

            # Fulfilled part
            self.setup_parts["resolved"] = {
                "chapter": QLineEdit(note.get("resolved", {}).get("chapter", "")),
                "sentence": QLineEdit(note.get("resolved", {}).get("sentence", "")),
                "desc": QLineEdit(note.get("resolved", {}).get("description", ""))
            }
            self.setup_parts["resolved"]["chapter"].setCursorPosition(0)
            self.setup_parts["resolved"]["sentence"].setCursorPosition(0)
            self.setup_parts["resolved"]["desc"].setCursorPosition(0)

            for state in ["reinforced", "resolved"]:
                parts = self.setup_parts[state]
                # Make chapter and sentence read-only
                parts["chapter"].setReadOnly(True)
                parts["sentence"].setReadOnly(True)
                for w in parts.values():
                    apply_input_border(w)
                form_layout.addRow(f"{state.title()} Chapter", parts["chapter"])
                form_layout.addRow(f"{state.title()} Sentence", parts["sentence"])
                form_layout.addRow(f"{state.title()} Description", parts["desc"])

        elif self.note_type == "todo":
            self.todo_done = QCheckBox("Done")
            self.todo_done.setChecked(note.get("done", False))
            set_standard_stylesheet(self.todo_done)
            form_layout.addRow(self.todo_done)

        if self.sentence_input.text() == "-":
            self.add_chapter_button = QPushButton("Assign Chapter" if self.chapter_input.text() == "-" else "Change Chapter")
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
        item, ok = QInputDialog.getItem(self, "Assign Chapter", "Select a Chapter to assign", chapters, editable=False)
        if not ok:
            return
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
            "description": self.description_input.text() if isinstance(self.description_input, QLineEdit) else self.description_input.toPlainText(),
        }

        if self.note_type == "note":
            new_data["note"] = self.note_text.toPlainText()
        elif self.note_type == "setup":
            for state in ["reinforced", "resolved"]:
                new_data[state] = {
                    "chapter": self.setup_parts[state]["chapter"].text(),
                    "sentence": self.setup_parts[state]["sentence"].text(),
                    "description": self.setup_parts[state]["desc"].text()
                }
        elif self.note_type == "todo":
            new_data["done"] = self.todo_done.isChecked()

        save_note(self.current_note or self.name_input.text(), new_data)

        self.load_notes()


    def add_note(self):
        note = {}
        note["type"] = "note"
        note["chapter"] = "-"
        note["sentence"] = "-"
        self.current_note = None
        self.display_note_editor(note)

    
    def add_todo(self):
        note = {}
        note["type"] = "todo"
        note["chapter"] = "-"
        note["sentence"] = "-"
        self.current_note = None
        self.display_note_editor(note)


    def delete_note(self):
        try:
            delete_note(self.current_note)
            self.load_notes()
            self.form_area.hide()
        except:
            pass


    def load_notes(self):
        self.note_list_widget.clear()
        search_text = self.search_input.text().lower()
        type_filter = self.type_filter.currentText()
        chapter_filter = self.chapter_filter.currentText()
        include_archived = self.include_archived_checkbox.isChecked()

        type_filter = type_filter.lower() if type_filter != "All Types" and type_filter is not None else None
        notes = load_notes(type=type_filter)
        for file, data in notes:
            name = data.get("name", "")
            is_archived = data.get("archived", False)

            if not include_archived and is_archived:
                continue
            if ( (search_text in name.lower()) or search_text in file) \
                and (chapter_filter == "All Chapters" or data.get("chapter") == chapter_filter):
                self.note_list_widget.addItem(file.replace(".json", ""))
                

    def go_back_to_landing(self):
        self.close()


    def apply_theme(self):
        theme = self.theme
        self.setAutoFillBackground(True)
        p = self.palette()
        p.setColor(self.backgroundRole(), QColor(theme["BG"]))
        self.setPalette(p)

        for btn in [self.close_button, self.save_button, self.delete_button, self.add_note_button, self.add_todo_button]:
            set_standard_stylesheet(btn)
            

    def on_theme_changed(self, new_theme_name):
        self.theme = get_theme()
        self.apply_theme()
