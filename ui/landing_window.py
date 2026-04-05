from PySide6.QtWidgets import (
    QMainWindow, QPushButton, QVBoxLayout, QHBoxLayout, QWidget,
    QLabel, QFrame, QGridLayout, QDialog, QFormLayout, QLineEdit,
    QDialogButtonBox, QMessageBox, QComboBox, QFileDialog,
)
from PySide6.QtGui import QColor, QFont
from PySide6.QtCore import Qt

from ui.map_selector_window import MapSelectorWindow
from ui.notes_window import NotesManagerWindow
from ui.chapter_window import ChapterEditorWindow
from ui.character_window import CharacterEditorWindow
from core.theme_manager import get_theme, connect_theme_changed
from ui.options_window import OptionsWindow
from ui.glossary_window import GlossaryWindow
from ui.event_window import TimelineWindow
from ui.subplot_window import SubplotWindow
from core.styling import set_standard_stylesheet, style_window_base
from core.resource_handler import (
    get_project_display_name, load_projects, save_project,
    delete_project, set_active_project, init,
)
from core.localization import lit
import core.config as config


class LandingWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Novel Factory")
        self.setFixedSize(520, 580)

        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(32, 28, 32, 28)
        main_layout.setSpacing(0)

        # --- App title ---
        title_lbl = QLabel(lit("title", "landing"))
        title_font = QFont()
        title_font.setPointSize(22)
        title_font.setWeight(QFont.Weight.Bold)
        title_lbl.setFont(title_font)
        title_lbl.setAlignment(Qt.AlignCenter)
        main_layout.addWidget(title_lbl)

        self.proj_lbl = QLabel(get_project_display_name())
        self.proj_lbl.setAlignment(Qt.AlignCenter)
        main_layout.addWidget(self.proj_lbl)

        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        main_layout.addSpacing(14)
        main_layout.addWidget(sep)
        main_layout.addSpacing(16)

        # --- Main navigation grid ---
        grid = QGridLayout()
        grid.setSpacing(10)

        L = "landing"
        btn_data = [
            (lit("chapter_editor", L), lit("chapter_editor_tip", L), self.open_chapter_editor),
            (lit("characters", L), lit("characters_tip", L), self.open_character_editor),
            (lit("subplots", L), lit("subplots_tip", L), self.open_subplot_tracker),
            (lit("notes", L), lit("notes_tip", L), self.open_notes_manager),
            (lit("timeline", L), lit("timeline_tip", L), self.open_timeline),
            (lit("glossary", L), lit("glossary_tip", L), self.open_glossary),
            (lit("map_editor", L), lit("map_editor_tip", L), self.open_map_selector),
        ]

        self.nav_buttons = []
        for i, (label, tooltip, handler) in enumerate(btn_data):
            btn_widget = QWidget()
            btn_layout = QVBoxLayout(btn_widget)
            btn_layout.setContentsMargins(0, 0, 0, 0)
            btn_layout.setSpacing(2)

            btn = QPushButton(label)
            btn.setFixedHeight(44)
            btn.setToolTip(tooltip)
            btn.clicked.connect(handler)
            set_standard_stylesheet(btn)

            btn_layout.addWidget(btn)
            row = i // 2
            col = i % 2
            grid.addWidget(btn_widget, row, col)
            self.nav_buttons.append(btn)

        main_layout.addLayout(grid)
        main_layout.addSpacing(16)

        sep2 = QFrame()
        sep2.setFrameShape(QFrame.HLine)
        main_layout.addWidget(sep2)
        main_layout.addSpacing(12)

        # --- Bottom row ---
        bottom_row = QHBoxLayout()
        bottom_row.setSpacing(10)

        self.options_button = QPushButton(lit("options"))
        self.projects_button = QPushButton(lit("projects"))
        self.close_button = QPushButton(lit("close"))
        set_standard_stylesheet(self.options_button)
        set_standard_stylesheet(self.projects_button)
        set_standard_stylesheet(self.close_button)
        self.close_button.clicked.connect(self.close)
        self.options_button.clicked.connect(self.open_options)
        self.projects_button.clicked.connect(self.open_project_manager)
        bottom_row.addWidget(self.options_button)
        bottom_row.addWidget(self.projects_button)
        bottom_row.addStretch()
        bottom_row.addWidget(self.close_button)
        main_layout.addLayout(bottom_row)

        self.options_window = None
        self._open_windows = []

        self.apply_theme()
        connect_theme_changed(self.on_theme_changed)

    def apply_theme(self):
        theme = get_theme()
        self.setAutoFillBackground(True)
        p = self.palette()
        p.setColor(self.backgroundRole(), QColor(theme["BG"]))
        self.setPalette(p)

        # Style title
        title_color = theme["TEXT_COLOR"]
        accent_color = theme["ACCENT"]
        for i, widget in enumerate(self.centralWidget().findChildren(QLabel)):
            if widget.font().pointSize() >= 18:
                widget.setStyleSheet(f"color: {accent_color}; font-weight: bold;")
            else:
                widget.setStyleSheet(f"color: {theme['MUTED']}; font-size: 12px;")

        for btn in self.nav_buttons + [self.options_button, self.projects_button, self.close_button]:
            set_standard_stylesheet(btn)

    def on_theme_changed(self, _):
        self.apply_theme()

    def open_options(self):
        if not self.options_window:
            self.options_window = OptionsWindow(self)
            self.options_window.theme_changed.connect(self.on_theme_changed)
        self.options_window.show()
        self.options_window.raise_()
        self.options_window.activateWindow()

    def _open(self, WindowClass):
        w = WindowClass()
        w.show()
        self._open_windows.append(w)

    def open_map_selector(self):
        self._open(MapSelectorWindow)

    def open_notes_manager(self):
        self._open(NotesManagerWindow)

    def open_chapter_editor(self):
        self._open(ChapterEditorWindow)

    def open_character_editor(self):
        self._open(CharacterEditorWindow)

    def open_glossary(self):
        self._open(GlossaryWindow)

    def open_timeline(self):
        self._open(TimelineWindow)

    def open_subplot_tracker(self):
        self._open(SubplotWindow)

    def open_project_manager(self):
        dlg = ProjectManagerDialog(self)
        if dlg.exec() == QDialog.Accepted:
            new_key = dlg.selected_project_key()
            if new_key and new_key != config.BASE_PROJ:
                config.BASE_PROJ = new_key
                set_active_project(new_key)
                init(new_key)
                self.proj_lbl.setText(get_project_display_name())
                self.apply_theme()


class ProjectManagerDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        P = "project_mgr"
        self.setWindowTitle(lit("title", P))
        self.setMinimumWidth(420)
        self.setModal(True)
        self._selected_key = None

        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(16, 16, 16, 16)

        # Project selector
        sel_lbl = QLabel(lit("switch_to", P))
        layout.addWidget(sel_lbl)
        self.project_combo = QComboBox()
        layout.addWidget(self.project_combo)
        self._populate_combo()

        switch_btn = QPushButton(lit("switch_btn", P))
        switch_btn.clicked.connect(self._switch)
        layout.addWidget(switch_btn)

        from PySide6.QtWidgets import QFrame as _F
        sep = _F()
        sep.setFrameShape(_F.HLine)
        layout.addWidget(sep)

        # New project form
        new_lbl = QLabel(lit("create_new", P))
        layout.addWidget(new_lbl)
        form = QFormLayout()
        self.key_input = QLineEdit()
        self.key_input.setPlaceholderText(lit("key_placeholder", P))
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText(lit("name_placeholder", P))
        self.odt_input = QLineEdit()
        self.odt_input.setPlaceholderText(lit("odt_placeholder", P))
        browse_btn = QPushButton(lit("browse", P))
        browse_btn.clicked.connect(self._browse_odt)
        odt_row = QHBoxLayout()
        odt_row.addWidget(self.odt_input)
        odt_row.addWidget(browse_btn)
        form.addRow(lit("key_label", P), self.key_input)
        form.addRow(lit("name_label", P), self.name_input)
        form.addRow(lit("odt_label", P), odt_row)
        layout.addLayout(form)

        create_btn = QPushButton(lit("create_btn", P))
        create_btn.clicked.connect(self._create_project)
        layout.addWidget(create_btn)

        sep2 = _F()
        sep2.setFrameShape(_F.HLine)
        layout.addWidget(sep2)

        close_btn = QPushButton(lit("close"))
        close_btn.clicked.connect(self.reject)
        layout.addWidget(close_btn)

    def _populate_combo(self):
        self.project_combo.clear()
        projects = load_projects()
        for key, info in projects.items():
            label = f"{info.get('name', key)} [{key}]"
            self.project_combo.addItem(label, userData=key)
        # Highlight current
        from core.config import BASE_PROJ
        idx = self.project_combo.findData(BASE_PROJ)
        if idx >= 0:
            self.project_combo.setCurrentIndex(idx)

    def _switch(self):
        key = self.project_combo.currentData()
        if not key:
            return
        self._selected_key = key
        self.accept()

    def _browse_odt(self):
        path, _ = QFileDialog.getOpenFileName(self, "Select ODT file", "", "ODT Files (*.odt);;All Files (*)")
        if path:
            self.odt_input.setText(path)

    def _create_project(self):
        key = self.key_input.text().strip()
        name = self.name_input.text().strip()
        odt = self.odt_input.text().strip()
        if not key:
            QMessageBox.warning(self, "Missing key", "Project key is required.")
            return
        if not key.isidentifier():
            QMessageBox.warning(self, "Invalid key", "Key must be a valid identifier (letters, digits, underscores).")
            return
        projects = load_projects()
        if key in projects:
            QMessageBox.warning(self, "Exists", f"Project '{key}' already exists.")
            return
        save_project(key, name or key, odt)
        QMessageBox.information(self, "Created", f"Project '{key}' created.")
        self._populate_combo()
        # Select the new one
        idx = self.project_combo.findData(key)
        if idx >= 0:
            self.project_combo.setCurrentIndex(idx)

    def selected_project_key(self):
        return self._selected_key
