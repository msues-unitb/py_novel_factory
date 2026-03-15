from PySide6.QtWidgets import QMainWindow, QPushButton, QVBoxLayout, QWidget
from PySide6.QtGui import QColor

from ui.map_selector_window import MapSelectorWindow
from ui.notes_window import NotesManagerWindow
from ui.chapter_window import ChapterEditorWindow 
from ui.character_window import CharacterEditorWindow
from theme_manager import get_theme, connect_theme_changed
from ui.options_window import OptionsWindow
from ui.glossary_window import GlossaryWindow
from ui.event_window import TimelineWindow
import config
from styling import set_standard_stylesheet

class LandingWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        self.setWindowTitle("Landing Page")
        self.setFixedSize(config.SCREEN_WIDTH // 3, config.SCREEN_HEIGHT // 3)

        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)

        self.open_map_editor_button = QPushButton("Map Editor")
        layout.addWidget(self.open_map_editor_button)
        self.open_map_editor_button.clicked.connect(self.open_map_selector)

        self.open_chapter_editor_button = QPushButton("Chapter Editor")
        layout.addWidget(self.open_chapter_editor_button)
        self.open_chapter_editor_button.clicked.connect(self.open_chapter_editor)

        self.open_character_editor_button = QPushButton("Character Editor")
        layout.addWidget(self.open_character_editor_button)
        self.open_character_editor_button.clicked.connect(self.open_character_editor)

        self.open_notes_manager_button = QPushButton("Notes Manager")
        layout.addWidget(self.open_notes_manager_button)
        self.open_notes_manager_button.clicked.connect(self.open_notes_manager)

        self.open_timeline_button = QPushButton("Timeline")
        layout.addWidget(self.open_timeline_button)
        self.open_timeline_button.clicked.connect(self.open_timeline)

        self.open_glossary_button = QPushButton("Glossary")
        layout.addWidget(self.open_glossary_button)
        self.open_glossary_button.clicked.connect(self.open_glossary)

        self.options_button = QPushButton("Options")
        layout.addWidget(self.options_button)

        self.close_button = QPushButton("Close")
        layout.addWidget(self.close_button)
        self.close_button.clicked.connect(self.close)

        self.options_window = None
        self.options_button.clicked.connect(self.open_options)

        self.note = []

        self.apply_theme()
        connect_theme_changed(self.on_theme_changed)

    def apply_theme(self):
        theme = get_theme()
        self.setAutoFillBackground(True)
        p = self.palette()
        p.setColor(self.backgroundRole(), QColor(theme["BG"]))
        self.setPalette(p)

        for btn in [
            self.options_button,
            self.open_map_editor_button,
            self.open_notes_manager_button,
            self.open_chapter_editor_button,  
            self.open_character_editor_button,  
            self.close_button,
            self.open_glossary_button,
            self.open_timeline_button
        ]:
            set_standard_stylesheet(btn)
            
    def open_options(self):
        if not self.options_window:
            self.options_window = OptionsWindow(self)
            self.options_window.theme_changed.connect(self.on_theme_changed)
        self.options_window.show()
        self.options_window.raise_()
        self.options_window.activateWindow()

    def on_theme_changed(self, new_theme_name):
        self.apply_theme()

    def open_map_selector(self):
        self.selector = MapSelectorWindow()
        self.selector.show()

    def open_notes_manager(self):
        self.note.append(NotesManagerWindow())
        self.note[-1].show()

    def open_chapter_editor(self):
        self.chapter_editor = ChapterEditorWindow()
        self.chapter_editor.show()

    def open_character_editor(self):
        self.character_editor = CharacterEditorWindow()
        self.character_editor.show()

    def open_glossary(self):
        self.glossary = GlossaryWindow()
        self.glossary.show()

    def open_timeline(self):
        self.timeline = TimelineWindow()
        self.timeline.show()