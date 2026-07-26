import sys
import os

from PySide6.QtWidgets import QApplication

# Set working directory to script location so relative data paths work
os.chdir(os.path.dirname(os.path.abspath(__file__)))

os.environ["QT_ENABLE_HIGHDPI_SCALING"] = "1"
os.environ["QT_AUTO_SCREEN_SCALE_FACTOR"] = "1"

app = QApplication(sys.argv)
app.setStyle("Fusion")

import core.config as config
from core.resource_handler import init

proj = sys.argv[1] if len(sys.argv) > 1 else config.BASE_PROJ
config.BASE_PROJ = proj
init(proj)

from ui.landing_window import LandingWindow
from core.theme_manager import get_theme
from PySide6.QtGui import QPalette, QColor

def _apply_app_palette():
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
    app.setPalette(p)

_apply_app_palette()

window = LandingWindow()
window.show()

sys.exit(app.exec())
