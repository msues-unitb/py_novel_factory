from PySide6.QtWidgets import QMainWindow, QWidget, QVBoxLayout, QLabel, QPushButton, QComboBox
from PySide6.QtCore import Signal

from theme_manager import theme_manager, set_theme, get_theme
import config

class OptionsWindow(QMainWindow):
    theme_changed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Options")
        self.setFixedSize(400, 200)

        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)

        layout.addWidget(QLabel("Select Theme:"))

        self.theme_selector = QComboBox()
        
        # Populate combo box with theme names (keys of themes dict)
        self.theme_selector.addItems(sorted(config.THEMES.keys()))

        # Set current theme in dropdown
        current = theme_manager.current_theme
        index = self.theme_selector.findText(current)
        if index >= 0:
            self.theme_selector.setCurrentIndex(index)

        layout.addWidget(self.theme_selector)

        self.apply_button = QPushButton("Apply Theme")
        layout.addWidget(self.apply_button)

        self.apply_button.clicked.connect(self.apply_theme)

    def apply_theme(self):
        selected = self.theme_selector.currentText()
        set_theme(selected)
        self.theme_changed.emit(selected)
