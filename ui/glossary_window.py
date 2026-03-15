from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QListWidget, QPushButton, QLineEdit, QTextEdit,
    QMainWindow, QLabel, QMessageBox, QInputDialog, QListWidgetItem, QCheckBox
)
from PySide6.QtGui import QColor
from PySide6.QtCore import Qt

from theme_manager import get_theme, connect_theme_changed
from config import SCREEN_HEIGHT, SCREEN_WIDTH
from resource_handler import load_glossary, save_glossary, load_glossary_tags, load_location_names, load_character_names, load_event_names
from styling import apply_input_border, set_standard_stylesheet

class GlossaryWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Manage Glossary")
        self.setMinimumSize(SCREEN_WIDTH // 4, SCREEN_HEIGHT // 2)

        self.theme = get_theme()
        self.glossary = load_glossary() or {}
        self.alias_map = self.build_alias_map()

        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        self.main_layout = QHBoxLayout(self.central_widget)

        self.build_left_panel()
        self.build_middle_panel()
        self.build_right_panel()
        self.populate_list()
        self.apply_theme()

        self.set_buttons_enabled(False)

        connect_theme_changed(self.on_theme_changed)


    def build_left_panel(self):
        left_layout = QVBoxLayout()

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search glossary...")
        self.search_input.textChanged.connect(self.populate_list)
        apply_input_border(self.search_input)

        self.tags = self.compile_tags()
        self.checkboxes = {}

        for t in self.tags:
            checkbox = QCheckBox(f"Include [{t}]")
            checkbox.setChecked(True)
            checkbox.stateChanged.connect(self.populate_list)
            set_standard_stylesheet(checkbox)
            self.checkboxes[t] = checkbox

        self.list_widget = QListWidget()
        self.list_widget.itemClicked.connect(self.display_entry)
        apply_input_border(self.list_widget)

        self.new_entry_button = QPushButton("New Entry")
        self.new_entry_button.clicked.connect(self.add_new_entry)
        left_layout.addWidget(self.new_entry_button)

        for widget in [self.search_input, self.list_widget] + list(self.checkboxes.values()):
            left_layout.addWidget(widget)

        left_container = QWidget()
        left_container.setLayout(left_layout)
        set_standard_stylesheet(left_container, "side_panel")
        self.main_layout.addWidget(left_container, 1)


    def build_middle_panel(self):
        middle_layout = QVBoxLayout()

        self.title_input = QLineEdit("Select an entry")
        self.title_input.setPlaceholderText("Entry name")
        apply_input_border(self.title_input)

        self.description_edit = QTextEdit()
        apply_input_border(self.description_edit)

        self.tags_input = QLineEdit("Tags...")
        self.tags_input.setPlaceholderText("Tags...")
        apply_input_border(self.tags_input)

        self.save_button = QPushButton("Save")
        self.save_button.clicked.connect(self.save_entry)
        self.delete_button = QPushButton("Delete")
        self.delete_button.clicked.connect(self.delete_entry)

        for widget in [self.title_input, self.description_edit, self.tags_input, self.save_button, self.delete_button]:
            middle_layout.addWidget(widget)

        middle_container = QWidget()
        middle_container.setLayout(middle_layout)
        set_standard_stylesheet(middle_container, "canvas")
        self.main_layout.addWidget(middle_container, 3)


    def build_right_panel(self):
        right_layout = QVBoxLayout()

        alias_label = QLabel("Aliases:")
        self.alias_list_widget = QListWidget()
        self.alias_list_widget.setSelectionMode(QListWidget.SingleSelection)
        apply_input_border(self.alias_list_widget)

        self.add_alias_button = QPushButton("Add Alias")
        self.add_alias_button.clicked.connect(self.add_alias)

        self.delete_alias_button = QPushButton("Delete Selected Alias")
        self.delete_alias_button.clicked.connect(self.delete_selected_alias)

        right_layout.addWidget(alias_label)
        right_layout.addWidget(self.alias_list_widget)
        right_layout.addWidget(self.add_alias_button)
        right_layout.addWidget(self.delete_alias_button)

        right_container = QWidget()
        right_container.setLayout(right_layout)
        right_container.setMaximumWidth(SCREEN_WIDTH * 0.1)
        set_standard_stylesheet(right_container, "side_panel")
        self.main_layout.addWidget(right_container)


    def set_buttons_enabled(self, enabled: bool):
        self.save_button.setEnabled(enabled)
        self.delete_button.setEnabled(enabled)
        self.add_alias_button.setEnabled(enabled)


    def add_new_entry(self):
        term, ok = QInputDialog.getText(self, "New Glossary Entry", "Term:")
        if ok and term:
            term = term.strip()
            if term in self.glossary:
                QMessageBox.warning(self, "Exists", f"Entry '{term}' already exists.")
                return
            self.glossary[term] = {"description": "", "aliases": [], "tags": ["Glossary"]}
            self.alias_map = self.build_alias_map()
            self.populate_list()
            # Select the new term in the list
            matching_items = self.list_widget.findItems(term, Qt.MatchExactly)
            if matching_items:
                self.list_widget.setCurrentItem(matching_items[0])
                self.display_entry(matching_items[0])


    def apply_theme(self):
        p = self.palette()
        p.setColor(self.backgroundRole(), QColor(self.theme["BG"]))
        self.setPalette(p)
        for btn in [self.save_button, self.delete_button, self.add_alias_button, self.new_entry_button, self.delete_alias_button]:
            set_standard_stylesheet(btn)


    def on_theme_changed(self, _):
        self.theme = get_theme()
        self.apply_theme()


    def build_alias_map(self):
        mapping = {}
        for term, data in self.glossary.items():
            mapping[term] = term
            for alias in data.get("aliases", []):
                mapping[alias] = term
        return mapping
    

    def compile_tags(self):
        tags = ["Location", "Character", "Event", "Glossary"]
        tags += load_glossary_tags()
        return list(set(tags))


    def populate_list(self):
        self.list_widget.clear()
        search = self.search_input.text().lower()
        locations = load_location_names() if self.checkboxes["Location"].isChecked() else []
        characters = load_character_names() if self.checkboxes["Character"].isChecked() else []
        events = load_event_names() if self.checkboxes["Event"].isChecked() else []
        glossary = []

        for g,d in self.glossary.items():
            for t in ["Glossary"] + d["tags"]:
                if self.checkboxes[t].isChecked():
                    glossary.append(g)
                    glossary += [a for a in d["aliases"]]
                    break
            
        all_terms = glossary + locations + characters + events
        for item in sorted(all_terms, key=str.lower):
            if search in item.lower():
                self.list_widget.addItem(item)


    def display_entry(self, item):
        alias = item.text() if isinstance(item, QListWidgetItem) else item
        base_term = self.alias_map.get(alias, alias)
        entry = self.glossary.get(base_term)
        if not entry:
            self.set_buttons_enabled(False)
            return

        self.current_term = base_term
        self.title_input.setText(base_term)
        self.tags_input.setText(", ".join(entry.get("tags", [])))
        self.description_edit.setPlainText(entry.get("description", ""))

        self.alias_list_widget.clear()
        for alias in entry.get("aliases", []):
            self.alias_list_widget.addItem(alias)

        self.set_buttons_enabled(True)


    def save_entry(self):
        if not hasattr(self, "current_term"):
            return

        new_term = self.title_input.text().strip()
        if not new_term:
            QMessageBox.warning(self, "Error", "Term name cannot be empty.")
            return

        if new_term != self.current_term:
            # Rename key in glossary
            if new_term in self.glossary:
                QMessageBox.warning(self, "Error", f"An entry for '{new_term}' already exists.")
                return
            self.glossary[new_term] = self.glossary.pop(self.current_term)
            self.current_term = new_term

        self.glossary[self.current_term]["description"] = self.description_edit.toPlainText()
        self.glossary[self.current_term]["tags"] = [t.strip() for t in self.tags_input.text().split(", ")]
        save_glossary(self.glossary)
        self.alias_map = self.build_alias_map()
        self.populate_list()


    def delete_selected_alias(self):
        selected_items = self.alias_list_widget.selectedItems()
        if not selected_items or not hasattr(self, "current_term"):
            return

        alias = selected_items[0].text()
        self.glossary[self.current_term]["aliases"].remove(alias)
        self.alias_map = self.build_alias_map()
        save_glossary(self.glossary)
        self.populate_list()
        self.display_entry(QListWidgetItem(self.current_term))


    def delete_entry(self):
        if not hasattr(self, "current_term"):
            return
        
        self.glossary.pop(self.current_term, None)
        self.alias_map = self.build_alias_map()
        save_glossary(self.glossary)
        self.populate_list()
        self.title_label.setText("Select an entry")
        self.description_edit.clear()
        self.alias_list_widget.clear()
        self.set_buttons_enabled(False)
        del self.current_term


    def add_alias(self):
        if not hasattr(self, "current_term"):
            return
        alias, ok = QInputDialog.getText(self, "Add Synonym / Related Term", "Synonym / Related Term:")
        if ok and alias:
            alias = alias.strip()
            if alias in self.glossary or alias in self.alias_map:
                QMessageBox.warning(self, "Exists", f"Alias '{alias}' already exists.")
                return
            entry = self.glossary[self.current_term]
            entry.setdefault("aliases", []).append(alias)
            self.alias_map[alias] = self.current_term
            self.populate_list()
            save_glossary(self.glossary)

            # Update alias list widget immediately
            self.alias_list_widget.addItem(alias)