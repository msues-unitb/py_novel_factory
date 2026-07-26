from PySide6.QtWidgets import QMainWindow, QWidget, QVBoxLayout, QLabel, QPushButton, QComboBox
from PySide6.QtCore import Signal

from core.theme_manager import theme_manager, set_theme, get_theme
from core.styling import set_standard_stylesheet
from core.localization import lit
import core.config as config


class OptionsWindow(QMainWindow):
    theme_changed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(lit("options"))
        self.setFixedSize(400, 200)

        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        lbl = QLabel(lit("select_theme", "options_win"))
        set_standard_stylesheet(lbl)
        layout.addWidget(lbl)

        self.theme_selector = QComboBox()
        self.theme_selector.addItems(sorted(config.THEMES.keys()))
        set_standard_stylesheet(self.theme_selector, "combobox")
        current = theme_manager.current_theme
        index = self.theme_selector.findText(current)
        if index >= 0:
            self.theme_selector.setCurrentIndex(index)
        layout.addWidget(self.theme_selector)

        self.apply_button = QPushButton(lit("apply_theme", "options_win"))
        set_standard_stylesheet(self.apply_button)
        self.apply_button.clicked.connect(self.apply_theme)
        layout.addWidget(self.apply_button)

    def apply_theme(self):
        selected = self.theme_selector.currentText()
        set_theme(selected)
        self._update_app_palette()
        self.theme_changed.emit(selected)

    def _update_app_palette(self):
        from PySide6.QtWidgets import QApplication
        from PySide6.QtGui import QPalette, QColor
        theme = get_theme()
        p = QPalette()
        for group in (QPalette.ColorGroup.Active, QPalette.ColorGroup.Inactive, QPalette.ColorGroup.Disabled):
            p.setColor(group, QPalette.ColorRole.Window,          QColor(theme["BG"]))
            p.setColor(group, QPalette.ColorRole.WindowText,      QColor(theme["TEXT_COLOR"]))
            p.setColor(group, QPalette.ColorRole.Base,            QColor(theme["INPUT_BG"]))
            p.setColor(group, QPalette.ColorRole.AlternateBase,   QColor(theme["CANVAS_BG"]))
            p.setColor(group, QPalette.ColorRole.Text,            QColor(theme["TEXT_COLOR"]))
            p.setColor(group, QPalette.ColorRole.BrightText,      QColor(theme["TEXT_COLOR"]))
            p.setColor(group, QPalette.ColorRole.Button,          QColor(theme["BUTTON_BG"]))
            p.setColor(group, QPalette.ColorRole.ButtonText,      QColor(theme["TEXT_COLOR"]))
            p.setColor(group, QPalette.ColorRole.Highlight,       QColor(theme["BUTTON_BG_HOVER"]))
            p.setColor(group, QPalette.ColorRole.HighlightedText, QColor(theme["TEXT_COLOR"]))
            p.setColor(group, QPalette.ColorRole.ToolTipBase,     QColor(theme["INPUT_BG"]))
            p.setColor(group, QPalette.ColorRole.ToolTipText,     QColor(theme["TEXT_COLOR"]))
            p.setColor(group, QPalette.ColorRole.PlaceholderText, QColor(theme["MUTED"]))
        QApplication.instance().setPalette(p)
