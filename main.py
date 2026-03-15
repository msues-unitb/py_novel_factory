from PySide6.QtWidgets import QApplication
import sys
import os
import config


# Enable High DPI scaling attributes:
os.environ["QT_ENABLE_HIGHDPI_SCALING"] = "1"
os.environ["QT_AUTO_SCREEN_SCALE_FACTOR"] = "1"

app = QApplication(sys.argv)

from resource_handler import init

proj = sys.argv[1] if len(sys.argv) > 1 else config.BASE_PROJ
config.BASE_PROJ = proj
init(proj)

from ui.landing_window import LandingWindow
window = LandingWindow()
window.show()

sys.exit(app.exec())