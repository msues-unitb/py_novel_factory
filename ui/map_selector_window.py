from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QListWidget, QPushButton, QFileDialog, QMainWindow
)
from PySide6.QtGui import QColor
import os

from ui.map_editor_window import MapEditor
from core.theme_manager import get_theme, connect_theme_changed
from core.resource_handler import load_map_names, load_map, MAPS_FOLDER
from core.styling import set_standard_stylesheet, style_window_base
from core.localization import lit


class MapSelectorWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(lit("title", "map_selector"))
        self.setMinimumSize(600, 400)

        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        layout = QVBoxLayout(self.central_widget)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        self.map_list_widget = QListWidget()
        set_standard_stylesheet(self.map_list_widget)
        layout.addWidget(self.map_list_widget)

        self.new_map_button = QPushButton(lit("create_new", "map_selector"))
        set_standard_stylesheet(self.new_map_button)
        layout.addWidget(self.new_map_button)
        self.new_map_button.clicked.connect(self.create_new_map)

        self.close_button = QPushButton(lit("back", "map_selector"))
        set_standard_stylesheet(self.close_button)
        layout.addWidget(self.close_button)
        self.close_button.clicked.connect(self.close)

        self.load_maps()
        self.map_list_widget.itemClicked.connect(self.handle_map_clicked)

        self.apply_theme()
        connect_theme_changed(self.on_theme_changed)

    def load_maps(self):
        self.map_list_widget.clear()
        for m in load_map_names():
            self.map_list_widget.addItem(m)

    def create_new_map(self):
        name, _ = QFileDialog.getSaveFileName(self, "Create New Map", MAPS_FOLDER or ".", "JSON Files (*.json)")
        if name:
            if not name.endswith(".json"):
                name += ".json"
            base_name = os.path.basename(name)
            map_name = os.path.splitext(base_name)[0]
            self.editor = MapEditor(map_data={"name": map_name}, editing_existing=False)
            self.editor.show()

    def handle_map_clicked(self, item):
        map_data = load_map(item.text())
        if map_data:
            self.editor = MapEditor(map_data=map_data, editing_existing=True)
            self.editor.show()

    def apply_theme(self):
        style_window_base(self)
        for btn in [self.new_map_button, self.close_button]:
            set_standard_stylesheet(btn)

    def on_theme_changed(self, _):
        self.apply_theme()
