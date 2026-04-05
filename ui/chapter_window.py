from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QListWidget, QTextEdit, QLabel,
    QPushButton, QLineEdit, QSplitter, QDialogButtonBox,
    QTreeWidget, QTreeWidgetItem, QDialog, QMessageBox, QMainWindow
)
from PySide6.QtGui import QTextCursor, QTextCharFormat, QColor, QFont
from PySide6.QtCore import Qt, QEvent, QTimer

from theme_manager import get_theme
from config import SCREEN_WIDTH, SCREEN_HEIGHT, CHAPTER_ODT_PATH, BASE_PROJ
from odt_parser import extract_chapters_from_odt, extract_full_text, word_count
from ui.notes_window import NotesManagerWindow
from date_format import is_valid_date_string
from resource_handler import map_exists, load_notes, load_note, save_note, load_chapters, save_chapter, note_exists, load_timeline, update_timeline
from styling import set_standard_stylesheet
from localization import loc, lit
from spell_check import check_spelling
CHAPTER_ODT_PATH = CHAPTER_ODT_PATH[BASE_PROJ]

loc_name = "chapter"

def highlight_sentence(cursor, color):
    fmt = QTextCharFormat()
    fmt.setBackground(QColor(color))
    cursor.mergeCharFormat(fmt)

class NewNoteDialog(QDialog):
    def __init__(self, note_type, parent=None):
        super().__init__(parent)
        self.note_type = note_type
        self.setWindowTitle(loc(f"Create new {note_type.capitalize()}"))
        self.setModal(True)

        layout = QVBoxLayout(self)

        layout.addWidget(QLabel(lit("enter_name", loc_name)))
        self.name_input = QLineEdit()
        layout.addWidget(self.name_input)

        buttons = QHBoxLayout()
        self.ok_button = QPushButton("OK")
        self.cancel_button = QPushButton(lit("cancel"))
        buttons.addWidget(self.ok_button)
        buttons.addWidget(self.cancel_button)
        layout.addLayout(buttons)

        self.ok_button.clicked.connect(self.accept)
        self.cancel_button.clicked.connect(self.reject)

    def get_name(self):
        return self.name_input.text().strip()
    
class ChapterEditorWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(lit("chapter_editor", loc_name))
        self.setMinimumSize(SCREEN_WIDTH // 1.2, SCREEN_HEIGHT // 1.2)
        self.theme = get_theme()

        self.chapter_data = extract_chapters_from_odt(CHAPTER_ODT_PATH)
        self.current_act = None
        self.current_chapter = None
        self.current_sentence = None

        self.remaining_spellcheck_chars = 18000

        self.init_ui()
        self.apply_theme()

    def eventFilter(self, obj, event):
        if obj == self.chapter_text.viewport() and event.type() == QEvent.Type.MouseButtonRelease:
            self.handle_text_click(event)
            return True
        return super().eventFilter(obj, event)

    def init_ui(self):
        splitter = QSplitter(Qt.Horizontal)
        self.setCentralWidget(splitter)

        # Left: Chapter list
        self.chapter_tree = QTreeWidget()
        self.chapter_tree.setHeaderHidden(True)
        self.chapter_tree.itemClicked.connect(self.load_chapter)
        set_standard_stylesheet(self.chapter_tree)
        splitter.addWidget(self.chapter_tree)

        # Middle: Chapter Text
        self.chapter_text = QTextEdit()
        self.chapter_text.setReadOnly(True)
        self.chapter_text.viewport().installEventFilter(self)
        set_standard_stylesheet(self.chapter_text)
        splitter.addWidget(self.chapter_text)

        # Right panel
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)

        # Sentence-specific tools (initially hidden)
        self.date_field = QLineEdit()
        self.date_field.setPlaceholderText("Date: yyy-s-dd[.t]")
        set_standard_stylesheet(self.date_field)
        self.date_field.setVisible(False)

        self.date_save_button = QPushButton("Save")
        self.date_save_button.setVisible(False)
        self.date_save_button.clicked.connect(self.save_date)
        self.date_label = QLabel(lit("Date for Sentence:"))
        self.date_label.setVisible(False)
        self.date_layout = QHBoxLayout()
        self.date_layout.addWidget(self.date_label)
        self.date_layout.addWidget(self.date_field)
        self.date_layout.addWidget(self.date_save_button)

        self.note_buttons = QWidget()
        note_layout = QHBoxLayout(self.note_buttons)
        self.note_buttons.setVisible(False)

        self.add_note = QPushButton("Add Note")
        self.add_todo = QPushButton("Add ToDo")
        self.add_setup = QPushButton("Add Setup")
        self.reinforce_setup = QPushButton("Reinforce Setup")
        self.resolve_setup = QPushButton("Resolve Setup")
        self.attach_location = QPushButton("Attach Location")
        # TODO MSUE self.attach_event = QPushButton("Attach Event")

        note_layout.addWidget(self.add_note)
        note_layout.addWidget(self.add_setup)
        note_layout.addWidget(self.reinforce_setup)
        note_layout.addWidget(self.resolve_setup)
        note_layout.addWidget(self.attach_location)
        note_layout.addWidget(self.add_todo)

        self.add_note.clicked.connect(lambda: self.create_note("note"))
        self.add_todo.clicked.connect(lambda: self.create_note("todo"))
        self.add_setup.clicked.connect(self.create_setup_note)
        self.reinforce_setup.clicked.connect(lambda: self.open_setup_modifier("reinforced"))
        self.resolve_setup.clicked.connect(lambda: self.open_setup_modifier("resolved"))
        self.attach_location.clicked.connect(self.attach_location_func)

        self.related_notes_container = QWidget()
        self.related_notes_layout = QVBoxLayout(self.related_notes_container)
        self.related_notes_label = QLabel("Notes Linked:")
        self.related_notes_layout.addWidget(self.related_notes_label)
        self.related_notes_container.setVisible(False)

        self.chapter_summary = QTextEdit()
        self.chapter_summary.setPlaceholderText("Chapter Summary")
        set_standard_stylesheet(self.chapter_summary)

        self.chapter_notes = QTextEdit()
        self.chapter_notes.setPlaceholderText("Chapter Notes")
        set_standard_stylesheet(self.chapter_notes)

        self.word_count_label = QLabel("Words: 0")
        self.save_chapter_button = QPushButton("Save")
        self.save_chapter_button.clicked.connect(self.save_chapter)
        self.spell_check_button = QPushButton("Spell Check")
        self.spell_check_button.clicked.connect(self.spell_check_chapter)
        self.spell_checks_left = QLabel("Spell Check Chars left: ?")
        self.spellcheck_layout = QHBoxLayout()
        self.spellcheck_layout.addWidget(self.spell_check_button)
        self.spellcheck_layout.addWidget(self.spell_checks_left)

        # Assemble right panel
        right_layout.addLayout(self.date_layout)
        right_layout.addWidget(self.note_buttons)
        right_layout.addWidget(self.related_notes_container)
        right_layout.addWidget(QLabel("Chapter Summary:"))
        right_layout.addWidget(self.chapter_summary)
        right_layout.addWidget(QLabel("Chapter Notes:"))
        right_layout.addWidget(self.chapter_notes)
        right_layout.addWidget(self.word_count_label)
        right_layout.addWidget(self.save_chapter_button)
        right_layout.addLayout(self.spellcheck_layout)
        splitter.addWidget(right_panel)

        splitter.setSizes([150, 500, 300])  # adjust sizes

        self.populate_chapter_tree()

    def attach_location_func(self):
        # TODO MSUE
        pass

    def open_setup_modifier(self, mode):
        """
        mode: either "reinforced" or "resolved"
        """
        from ui.notes_window import NotesManagerWindow

        if not self.current_sentence or not self.current_chapter:
            QMessageBox.warning(self, "No sentence selected", "Please select a sentence first.")
            return

        candidates = []

        full_text = self.chapter_text.toPlainText()
        sentences = self.split_into_sentences(full_text)
        sentence_index = None
        for i,d in enumerate(sentences):
            if d == self.current_sentence:
                sentence_index = i
                break

        # Step 1: Gather all setup notes
        setups = load_notes(type="setup")
        for file, data in setups:
            # Skip if reinforced or resolved already present
            if mode == "reinforced" and data.get("reinforced", {}).get("sentence"):
                continue
            if mode == "resolved" and data.get("resolved", {}).get("sentence"):
                continue

            setup_sentence = data.get("sentence", "")
            setup_sentence_index = None
            for i,d in enumerate(sentences):
                if d == setup_sentence:
                    setup_sentence_index = i
                    break

            if setup_sentence_index is None or sentence_index is None:
                QMessageBox.information(self, "No eligible setups", f"No setup found that can be {mode}.")
                return
            
            reinforced_sentence = data.get("reinforced", {}).get("sentence")
            if mode == "resolved" and reinforced_sentence:
                reinforced_index = None
                for i,d in enumerate(sentences):
                    if d == reinforced_sentence:
                        reinforced_index = i
                        break
                if reinforced_index and reinforced_index >= sentence_index:
                    continue
                    
            if setup_sentence_index >= sentence_index:
                continue

            # TODO check chapter order

            candidates.append((filename, data))

        if not candidates:
            QMessageBox.information(self, "No eligible setups", f"No setup found that can be {mode}.")
            return

        # Step 2: Ask user to pick one
        dialog = QDialog(self)
        dialog.setWindowTitle(f"Select setup to {mode}")
        layout = QVBoxLayout(dialog)

        list_widget = QListWidget()
        for filename, data in candidates:
            list_widget.addItem(data.get('name'))
        layout.addWidget(list_widget)

        button_box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        layout.addWidget(button_box)

        def accept():
            selected_items = list_widget.selectedItems()
            if not selected_items:
                QMessageBox.warning(dialog, "None selected", "Please select a setup.")
                return
            selected = list_widget.row(selected_items[0])+1
            dialog.done(selected)

        button_box.accepted.connect(accept)
        button_box.rejected.connect(dialog.reject)

        result = dialog.exec()
        if result == QDialog.Rejected:
            return
        result -= 1

        # Step 3: Load selected note
        selected_file, data = candidates[result]

        # Pre-fill the reinforced/resolved section
        data[mode] = {
            "chapter": self.current_chapter,
            "sentence": self.current_sentence,
            "description": ""
        }

        # Save immediately
        save_note(selected_file, data)

        # Open manager and load the edited note
        self.selector = NotesManagerWindow()
        self.selector.show()
        self.selector.display_note_editor(data)
        
    def create_setup_note(self):
        if not self.current_sentence or not self.current_sentence.strip():
            QMessageBox.warning(self, "No Sentence Selected", "Please select a sentence before adding a setup.")
            return

        dialog = NewNoteDialog("setup", self)
        if dialog.exec() == QDialog.Accepted:
            name = dialog.get_name()
            if not name:
                QMessageBox.warning(self, "Invalid Name", "Name cannot be empty.")
                return

            if map_exists(name):
                QMessageBox.warning(self, "File Exists", f"A setup named '{name}' already exists.")
                return

            # Setup note structure with Chapter, Sentence, Description at top level (not inside 'setup')
            note_data = {
                "type": "setup",
                "name": name,
                "chapter": getattr(self, "current_chapter", ""),
                "sentence": self.current_sentence,
                "description": "",  # new field at top level
                "archived": False,
                "reinforced": {"chapter": "", "sentence": "", "description": ""},
                "resolved": {"chapter": "", "sentence": "", "description": ""}
            }

            save_note(name, note_data)

            self.selector = NotesManagerWindow()
            self.selector.show()

            def select_new_note():
                self.selector.load_notes()
                items = self.selector.note_list_widget.findItems(name, Qt.MatchExactly)
                if items:
                    self.selector.note_list_widget.setCurrentItem(items[0])
                    self.selector.handle_note_clicked(items[0])
            QTimer.singleShot(100, select_new_note)
            self.load_notes_for_sentence()
            
    def update_note_buttons_state(self):
        enabled = bool(self.current_sentence and self.current_sentence.strip())
        self.date_field.setVisible(enabled)
        self.date_save_button.setVisible(enabled)
        self.date_label.setVisible(enabled)
        self.note_buttons.setVisible(enabled)
        self.related_notes_container.setVisible(enabled)
        
    def populate_chapter_tree(self):
        self.chapter_tree.clear()
        acts = {}
        for chap in self.chapter_data:
            act_name = chap["act"]
            act_item = acts.setdefault(act_name, QTreeWidgetItem([act_name]))
            chapter_item = QTreeWidgetItem([chap["title"]])
            act_item.addChild(chapter_item)
        for act in acts.values():
            self.chapter_tree.addTopLevelItem(act)
            self.chapter_tree.expandItem(act)

    def reset_sentence_pane(self):
        self.date_field.setVisible(False)
        self.date_save_button.setVisible(False)
        self.date_label.setVisible(False)
        self.note_buttons.setVisible(False)
        self.related_notes_container.setVisible(False)

    def update_timeline(self):
        full_text = self.chapter_text.toPlainText()
        sentences = self.split_into_sentences(full_text)
        date = self.date_field.text()
        if date == "":
            date = None
        update_timeline(chapter=self.current_chapter, sentence=self.current_sentence, date=date, chapter_sentences=sentences)

    def load_chapter(self, item):
        if item.parent() is None:
            return  # clicked on an act
        chapter_title = item.text(0)
        self.current_chapter = chapter_title
        self.current_act = item.parent().text(0)
        text = extract_full_text(CHAPTER_ODT_PATH, chapter_title)
        self.chapter_text.setText(text)
        self.word_count_label.setText(f"Words: {word_count(text)}")
        self.load_summary()
        self.load_chapter_notes()
        self.reset_sentence_pane()

        # Highlighting logic
        doc = self.chapter_text.document()
        full_text = self.chapter_text.toPlainText()
        sentences = self.split_into_sentences(full_text)

        timeline = load_timeline(chapter=self.current_chapter).get("direct", {})

        notes_map = self.get_notes_map()

        cursor = QTextCursor(doc)
        for sentence in sentences:
            if not sentence.strip():
                continue
            pos = full_text.find(sentence)
            if pos < 0:
                continue
            cursor.setPosition(pos)
            cursor.setPosition(pos + len(sentence), QTextCursor.KeepAnchor)

            key = f"{self.current_chapter}::{sentence}"
            if key in notes_map:
                if notes_map[key] == "todo":
                    highlight_sentence(cursor, "#ffcccc")  # Red for todos
                    continue
                elif notes_map[key] == "setup":
                    highlight_sentence(cursor, "#ccdfff")  # Blue for setups
                    continue
                elif notes_map[key] == "note":
                    highlight_sentence(cursor, "#f7f313")  # Yellow for notes
                    continue
            elif sentence in timeline:
                highlight_sentence(cursor,  "#ccffcc") # Green for dated sentences
                continue

    def get_notes_map(self):
        note_map = {}
        notes = load_notes()
        for file,data in notes:
            chapter = data.get("chapter")
            sentence = data.get("sentence")
            reinforced_chapter = data.get("reinforced", {}).get("chapter")
            reinforced_sentence = data.get("reinforced", {}).get("sentence")
            resolved_chapter = data.get("resolved", {}).get("chapter")
            resolved_sentence = data.get("resolved", {}).get("sentence")
            if chapter and sentence:
                note_map[f"{chapter}::{sentence}"] = data["type"]
            if reinforced_chapter and reinforced_sentence:
                note_map[f"{reinforced_chapter}::{reinforced_sentence}"] = data["type"]
            if resolved_chapter and resolved_sentence:
                note_map[f"{resolved_chapter}::{resolved_sentence}"] = data["type"]
            
        return note_map 

    def split_into_sentences(self, text):
        sentence_endings = '.!?…:'
        #closing_quotes = '“"\''
        sentences = []

        i = 0
        while i < len(text):
            # Skip leading whitespace
            while i < len(text) and text[i] in ' \n\r\t“"\'„':
                i += 1
            if i >= len(text):
                break

            # Mark the start of the sentence
            start_pos = i

            # Scan forward to find sentence-ending punctuation
            while i < len(text) and text[i] not in sentence_endings:
                i += 1

            # If found punctuation, move past it and a closing quote (if any)
            if i < len(text) and text[i] in sentence_endings:
                i += 1
                #if i < len(text) and text[i] in closing_quotes:
                #    i += 1

                # Add the sentence using extract_sentence (for correct trimming)
                b, a, sentence = self.extract_sentence(text, start_pos)
                if sentence:
                    sentences.append(sentence.strip())

        return sentences
    
    def extract_sentence(self, text, pos):
        sentence_endings = '.!?…:'
        whitespace = ' \n\r\t“"\'„'

        # === Find sentence start ===
        before = pos - 1
        while before >= 0:
            if text[before] in sentence_endings:
                idx = before + 1
                # Skip any whitespace after punctuation + closing quote
                while idx < len(text) and text[idx] in whitespace:
                    idx += 1
                before = idx
                break
            before -= 1
        else:
            before = 0

        # === Find sentence end ===
        after = pos
        while after < len(text):
            if text[after] in sentence_endings:
                after += 1
                break
            after += 1
        else:
            after = len(text)

        # Extract sentence, strip spaces
        sentence = text[before:after].strip()

        return before, after, sentence

    def handle_text_click(self, event):
        cursor = self.chapter_text.cursorForPosition(event.position().toPoint())
        cursor.select(QTextCursor.WordUnderCursor)
        text = self.chapter_text.toPlainText()
        pos = cursor.position()

        before, after, sentence = self.extract_sentence(text, pos)
        
        self.current_sentence = sentence

        # Select the sentence in QTextEdit
        cursor.setPosition(before)
        cursor.setPosition(after, QTextCursor.KeepAnchor)
        self.chapter_text.setTextCursor(cursor)

        self.load_date()
        self.load_notes_for_sentence()

        self.update_note_buttons_state()

    def load_chapter_notes(self):
        chapter_notes = load_chapters().get(self.current_chapter, {}).get("chapter_notes", "")
        self.chapter_notes.setText(chapter_notes)

    def load_summary(self):
        summary = load_chapters().get(self.current_chapter, {}).get("summary", "")
        self.chapter_summary.setText(summary)

    def save_date(self):
        if not (self.current_chapter and self.current_sentence):
            return
        text = self.date_field.text()
        if not is_valid_date_string(text) and text != "":
            QMessageBox.warning(self, "Invalid Date String", "The date string needs to be [-]yyy-s-dd[.t]")
            return
        
        self.update_timeline()

    def load_date(self):
        chapter_data = load_timeline(chapter=self.current_chapter)
        date = chapter_data.get("direct", {}).get(self.current_sentence)
        if date is None:
            inherited = chapter_data.get("inherited", [])
            date = next((x["date"] for x in inherited if x["sentence"] == self.current_sentence), None)
            if date:
                date += " (inherited)"

        self.date_field.setText(date or "")

    def create_note(self, note_type):
        if not self.current_sentence or not self.current_sentence.strip():
            QMessageBox.warning(self, "No Sentence Selected", "Please select a sentence before adding a note.")
            return

        dialog = NewNoteDialog(note_type, self)
        if dialog.exec() == QDialog.Accepted:
            name = dialog.get_name()
            if not name:
                QMessageBox.warning(self, "Invalid Name", "Name cannot be empty.")
                return

            #if note_exists(name):
            #    QMessageBox.warning(self, "File Exists", f"A note named '{name}' already exists.")
            #    return

            cnt = 2
            base_name = name
            while note_exists(name):
                name = f"{base_name}{cnt}"
                cnt += 1

            # Create initial note JSON data
            note_data = {
                "type": note_type,
                "name": name,
                "chapter": getattr(self, "current_chapter", ""),  # fallback if missing
                "sentence": self.current_sentence,
                "archived": False
            }
            if note_type == "note":
                note_data["note"] = ""
            elif note_type == "setup":
                note_data["setup"] = {"chapter": "", "sentence": "", "description": ""}
                note_data["reinforced"] = {"chapter": "", "sentence": "", "description": ""}
                note_data["resolved"] = {"chapter": "", "sentence": "", "description": ""}
            elif note_type == "todo":
                note_data["done"] = False
                note_data["description"] = ""

            # Write to file
            save_note(name, note_data)
            
            # Open notes manager and auto-select new note
            self.selector = NotesManagerWindow()
            self.selector.show()

            # Delay selection until notes are loaded (you might add a method to NotesManagerWindow for that)
            def select_new_note():
                self.selector.load_notes()
                items = self.selector.note_list_widget.findItems(name, Qt.MatchExactly)
                if items:
                    self.selector.note_list_widget.setCurrentItem(items[0])
                    self.selector.handle_note_clicked(items[0])
            QTimer.singleShot(100, select_new_note)
            self.load_notes_for_sentence()

    def load_notes_for_sentence(self):
        for i in reversed(range(self.related_notes_layout.count())):
            self.related_notes_layout.itemAt(i).widget().deleteLater()

        if not self.current_chapter or not self.current_sentence:
            return

        related = []

        notes = load_notes()

        for file, data in notes:
            file_name = data["name"]
            if data.get("chapter") == self.current_chapter and data.get("sentence") == self.current_sentence:
                related.append((file_name, data["type"].capitalize()))
            elif data.get("reinforced", {}).get("chapter") == self.current_chapter and data.get("reinforced", {}).get("sentence") == self.current_sentence:
                related.append((file_name, "Setup Reinforcement"))
            elif data.get("resolved", {}).get("chapter") == self.current_chapter and data.get("resolved", {}).get("sentence") == self.current_sentence:
                related.append((file_name, "Setup Resolution"))

        if not related:
            label = QLabel("No related notes.")
            self.related_notes_layout.addWidget(label)
            return

        for name, type in related:
            btn = QPushButton(f"{type}: [{name}]")
            btn.clicked.connect(lambda _, fn=name: self.open_note_in_manager(fn))
            self.related_notes_layout.addWidget(btn)

    def open_note_in_manager(self, filename):
        data = load_note(filename)
        
        if not data:
            QMessageBox.warning(self, "Missing Note", "Note file not found.")
            return

        self.selector = NotesManagerWindow()
        self.selector.show()
        self.selector.display_note_editor(data)


    def spell_check_chapter(self):
        full_text = self.chapter_text.toPlainText()
        sentences = self.split_into_sentences(full_text)
        self.remaining_spellcheck_chars = check_spelling(sentences, self.remaining_spellcheck_chars, self.current_chapter)
        self.spell_checks_left.setText(f"Spell Check Chars left: {self.remaining_spellcheck_chars}")
    
    def save_chapter(self):
        data = load_chapters()
        summary = self.chapter_summary.toPlainText()
        chapter_notes = self.chapter_notes.toPlainText()
        chapter_data = data.get(self.current_chapter, {})
        chapter_data["summary"] = summary
        chapter_data["chapter_notes"] = chapter_notes
        data[self.current_chapter] = chapter_data
        save_chapter(self.current_chapter, chapter_data)

    def apply_theme(self):
        set_standard_stylesheet(self, "base_window")
        for widget in [self.add_note, self.add_setup, self.reinforce_setup, self.resolve_setup, self.add_todo, self.save_chapter_button, self.spell_check_button, self.date_save_button, self.attach_location]:
            set_standard_stylesheet(widget)
        set_standard_stylesheet(self.date_field)
        self.centralWidget().setStyleSheet("""
            QSplitter::handle {
                background-color: #888;
                width: 1px;
                border-left: 1px solid #444;
                border-right: 1px solid #444;
            }
        """)
        self.related_notes_container.setStyleSheet("border: 1px solid #ccc; padding: 5px;")
        self.note_buttons.setStyleSheet("border: 1px solid #ccc; padding: 5px;")
        set_standard_stylesheet(self.chapter_summary, "text_edit")
        set_standard_stylesheet(self.chapter_notes, "text_edit")
