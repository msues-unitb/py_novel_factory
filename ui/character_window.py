import os
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QListWidget, QLabel, QTextEdit, QVBoxLayout,
    QHBoxLayout, QPushButton, QLineEdit, QListWidgetItem
)
from PySide6.QtGui import QPixmap

from theme_manager import get_theme
from config import SCREEN_WIDTH, SCREEN_HEIGHT
from odt_parser import extract_chapters_from_odt, extract_full_text, word_count
from ui.notes_window import NotesManagerWindow
from date_format import is_valid_date_string
from resource_handler import load_character_names, load_character_changes, load_character, load_headshot
from styling import set_standard_stylesheet

class CharacterEditorWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Character Editor")
        self.setMinimumSize(SCREEN_WIDTH, SCREEN_HEIGHT)

        self.current_character = None
        self.current_timeline_entry = None

        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        self.main_layout = QHBoxLayout(self.central_widget)

        self.setup_character_selector()
        self.setup_editor_panel()

        self.main_layout.addWidget(self.selector_panel)
        self.main_layout.addWidget(self.editor_panel)

        self.selector_panel.setFixedWidth(250)
        self.editor_panel.setVisible(False)

        self.load_character_list()


    def setup_character_selector(self):
        self.selector_panel = QWidget()
        layout = QVBoxLayout(self.selector_panel)

        self.character_list = QListWidget()
        set_standard_stylesheet(self.character_list)  # Apply styling
        self.character_list.itemClicked.connect(self.handle_character_selection)

        label = QLabel("Select Character")
        set_standard_stylesheet(label, "map_editor")  # QLabel styling is minimal, reuse

        layout.addWidget(label)
        layout.addWidget(self.character_list)
        set_standard_stylesheet(self.selector_panel, "side_panel")  # Style the panel


    def setup_editor_panel(self):
        self.editor_panel = QWidget()
        layout = QHBoxLayout(self.editor_panel)

        # Timeline list (20%)
        self.timeline_list = QListWidget()
        set_standard_stylesheet(self.timeline_list)
        self.timeline_list.setFixedWidth(180)
        self.timeline_list.itemClicked.connect(self.load_timeline_entry)

        # Character display (80%)
        self.details_panel = QWidget()
        detail_layout = QVBoxLayout(self.details_panel)

        # Headshot and description
        top_row = QHBoxLayout()

        self.headshot_label = QLabel()
        self.headshot_label.setFixedSize(100, 100)
        self.headshot_label.setScaledContents(True)
        set_standard_stylesheet(self.headshot_label, "map_editor")

        self.description_edit = QTextEdit()
        set_standard_stylesheet(self.description_edit, "text_edit")
        self.description_edit.setPlaceholderText("Character description")

        top_row.addWidget(self.headshot_label)
        top_row.addWidget(self.description_edit)
        detail_layout.addLayout(top_row)

        # Create fields with styling
        self.timestamp_input = QLineEdit()
        set_standard_stylesheet(self.timestamp_input, "line_edit")

        self.evolution_name_input = QLineEdit()
        set_standard_stylesheet(self.evolution_name_input, "line_edit")

        self.appearance_input = QTextEdit()
        set_standard_stylesheet(self.appearance_input, "text_edit")

        self.destination_input = QLineEdit()
        set_standard_stylesheet(self.destination_input, "line_edit")

        self.motivation_input = QTextEdit()
        set_standard_stylesheet(self.motivation_input, "text_edit")

        self.company_input = QTextEdit()
        set_standard_stylesheet(self.company_input, "text_edit")

        self.location_input = QLineEdit()
        set_standard_stylesheet(self.location_input, "line_edit")

        self.inventory_input = QTextEdit()
        set_standard_stylesheet(self.inventory_input, "text_edit")

        self.status_input = QTextEdit()
        set_standard_stylesheet(self.status_input, "text_edit")

        inputs = [
            ("Timestamp", self.timestamp_input),
            ("Evolution Name", self.evolution_name_input),
            ("Appearance", self.appearance_input),
            ("Destination", self.destination_input),
            ("Motivation", self.motivation_input),
            ("Company", self.company_input),
            ("Location", self.location_input),
            ("Inventory", self.inventory_input),
            ("Status", self.status_input)
        ]

        for label_text, widget in inputs:
            label = QLabel(label_text)
            set_standard_stylesheet(label, "map_editor")
            detail_layout.addWidget(label)
            detail_layout.addWidget(widget)

        self.save_button = QPushButton("Save Changes")
        set_standard_stylesheet(self.save_button, "colored_button")
        self.save_button.clicked.connect(self.save_changes)
        detail_layout.addWidget(self.save_button)

        self.details_panel.setLayout(detail_layout)
        layout.addWidget(self.timeline_list)
        layout.addWidget(self.details_panel)
        set_standard_stylesheet(self.details_panel, "detail_group")


    def load_character_list(self):
        self.character_list.clear()
        character_names = load_character_names()
        for name in character_names:
            self.character_list.addItem(QListWidgetItem(name))


    def handle_character_selection(self, item):
        name = item.text()
        base_data = load_character(name)
        evolution_data = load_character_changes(name)
        self.current_character = {
            'base': base_data,
            'evolution': evolution_data
        }
        self.load_character()


    def load_character(self):
        self.editor_panel.setVisible(True)
        char = self.current_character

        # Load headshot and description
        if os.path.exists(char['base'].get('headshot', '')):
            self.headshot_label.setPixmap(load_headshot(char['base']['headshot']))
        else:
            self.headshot_label.clear()

        self.description_edit.setText(char['base'].get('description', ''))

        # Load timeline
        self.timeline_list.clear()
        for entry in char['evolution']:
            ts = entry.get('timestamp', 'Unknown')
            name = entry.get('name', 'Unnamed')
            self.timeline_list.addItem(f"{ts} - {name}")


    def load_timeline_entry(self, item):
        index = self.timeline_list.row(item)
        self.current_timeline_entry = self.current_character['evolution'][index]
        entry = self.current_timeline_entry
        self.timestamp_input.setText(entry.get("timestamp", ""))
        self.evolution_name_input.setText(entry.get("name", ""))
        self.appearance_input.setPlainText("\n".join(entry.get("appearance", [])))
        self.destination_input.setText(entry.get("destination", ""))
        self.motivation_input.setPlainText(entry.get("motivation", ""))
        self.company_input.setPlainText("\n".join(entry.get("company", [])))
        self.location_input.setText(entry.get("location", ""))
        self.inventory_input.setPlainText(entry.get("inventory", ""))
        self.status_input.setPlainText("\n".join(entry.get("status", [])))


    def save_changes(self):
        if not self.current_character:
            return

        self.current_character['base']['description'] = self.description_edit.toPlainText()

        if self.current_timeline_entry is not None:
            self.current_timeline_entry.update({
                "timestamp": self.timestamp_input.text(),
                "name": self.evolution_name_input.text(),
                "appearance": self.appearance_input.toPlainText().splitlines(),
                "destination": self.destination_input.text(),
                "motivation": self.motivation_input.toPlainText(),
                "company": self.company_input.toPlainText().splitlines(),
                "location": self.location_input.text(),
                "inventory": self.inventory_input.toPlainText(),
                "status": self.status_input.toPlainText().splitlines()
            })

        print("Changes saved.")