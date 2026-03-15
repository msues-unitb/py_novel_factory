from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QListWidget, QPushButton, QFileDialog, QMainWindow
)
from PySide6.QtGui import QColor
import os

from ui.map_editor_window import MapEditor
from theme_manager import get_theme, connect_theme_changed
from resource_handler import load_map_names, load_map, MAPS_FOLDER
from styling import set_standard_stylesheet

class MapSelectorWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Select a Map")
        self.setMinimumSize(600, 400)

        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        self.layout = QVBoxLayout(self.central_widget)

        self.map_list_widget = QListWidget()
        self.layout.addWidget(self.map_list_widget)

        self.new_map_button = QPushButton("Create New Map")
        self.layout.addWidget(self.new_map_button)
        self.new_map_button.clicked.connect(self.create_new_map)

        self.close_button = QPushButton("Back")
        self.layout.addWidget(self.close_button)
        self.close_button.clicked.connect(self.go_back_to_landing)  

        self.load_maps()

        self.map_list_widget.itemClicked.connect(self.handle_map_clicked)

        self.apply_theme()
        connect_theme_changed(self.on_theme_changed)

    def load_maps(self):
        self.map_list_widget.clear()
        maps = load_map_names()
        for m in maps:
            self.map_list_widget.addItem(m)                

    def go_back_to_landing(self):
        from ui.landing_window import LandingWindow
        self.landing = LandingWindow()
        self.landing.show()
        self.close()

    def create_new_map(self):
        name, _ = QFileDialog.getSaveFileName(self, "Create New Map", MAPS_FOLDER, "JSON Files (*.json)")
        if name:
            if not name.endswith(".json"):
                name += ".json"
            base_name = os.path.basename(name)
            map_name = os.path.splitext(base_name)[0]
            self.editor = MapEditor(map_data={"name":map_name}, editing_existing=False)
            self.editor.show()

    def handle_map_clicked(self, item):
        map_name = item.text()
        map_data = load_map(map_name)
        if map_data:
            self.editor = MapEditor(map_data=map_data, editing_existing=True)
            self.editor.show()

    def apply_theme(self):
        theme = get_theme()
        self.setAutoFillBackground(True)
        p = self.palette()
        p.setColor(self.backgroundRole(), QColor(theme["BG"]))
        self.setPalette(p)

        for btn in [self.new_map_button, self.close_button]:
            set_standard_stylesheet(btn)
            
    def on_theme_changed(self, new_theme_name):
        self.apply_theme()