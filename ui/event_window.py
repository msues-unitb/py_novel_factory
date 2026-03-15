from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QFrame,
    QComboBox, QListWidget, QScrollArea, QTextEdit, QFormLayout, QInputDialog, QMessageBox
)
from PySide6.QtGui import QPainter, QPen, QColor, QFont
from PySide6.QtCore import Qt, QRectF, Signal

from resource_handler import load_events, save_event_timeline, load_character_names, find_locations_for_name, load_map, load_location_names
from config import SCREEN_WIDTH, SCREEN_HEIGHT
from theme_manager import get_theme
from date_format import DateObj, readable, is_valid_date_string
from ui.map_editor_window import MapEditor
from styling import set_standard_stylesheet, apply_input_border

class TimelineCanvas(QWidget):
    eventClicked = Signal(dict)

    def __init__(self, events, theme, parent=None):
        super().__init__(parent)
        self.events = events
        self.theme = theme
        self.event_hitboxes = []
        self.selected_event = None
        self.setMinimumWidth(800)
        self.setMinimumHeight(600)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(self.theme["CANVAS_BG"]))
        self.event_hitboxes.clear()

        if not self.events:
            return

        # Setup
        painter.setFont(QFont("Arial", 10))
        line_pen = QPen(QColor(self.theme["LINE_COLOR"]))
        point_pen = QPen(QColor(self.theme["POINT_COLOR"]))
        text_pen = QPen(QColor(self.theme["TEXT_COLOR"]))

        margin = 50
        top_y = margin
        bottom_y = self.height() - margin

        width = self.width()
        left_x = width // 4
        right_x = left_x + width // 2

        # Draw vertical lines
        painter.setPen(line_pen)
        painter.drawLine(left_x, top_y, left_x, bottom_y)
        painter.drawLine(right_x, top_y, right_x, bottom_y)

        sorted_events = sorted(self.events, key=lambda e: DateObj(e['timestamp']))
        neg_events = [e for e in sorted_events if DateObj(e["timestamp"]) < DateObj("000-1-01")]
        pos_events = [e for e in sorted_events if DateObj(e["timestamp"]) >= DateObj("000-1-01")]

        def get_y(date, min_date, max_date):
            total_range = DateObj(max_date) - DateObj(min_date)
            current_offset = DateObj(date) - DateObj(min_date)
            if total_range == 0:
                return (top_y + bottom_y) // 2
            return top_y + (current_offset / total_range) * (bottom_y - top_y)

        painter.setPen(text_pen)

        # Draw BCE (left side)
        if neg_events:
            min_neg = neg_events[0]['timestamp']
            max_neg = neg_events[-1]['timestamp']
            for event in neg_events:
                y = get_y(event['timestamp'], min_neg, max_neg)

                name = event['name']
                timestamp = readable(event['timestamp'])

                name_x = left_x - 220
                time_x = left_x + 20
                name_rect = QRectF(name_x, y - 8, 200, 16)
                time_rect = QRectF(time_x, y - 8, 400, 16)

                painter.setPen(point_pen)
                painter.setBrush(QColor(self.theme["POINT_COLOR"]))
                painter.drawEllipse(QRectF(left_x - 5, y - 5, 10, 10))

                painter.setPen(text_pen)
                painter.drawText(name_rect, Qt.AlignRight | Qt.AlignVCenter, name)
                painter.drawText(time_rect, Qt.AlignLeft | Qt.AlignVCenter, timestamp)

                total_rect = name_rect.united(time_rect).adjusted(-5, -2, 5, 2)
                self.event_hitboxes.append((total_rect, event))

        # Draw CE (right side)
        if pos_events:
            min_pos = pos_events[0]['timestamp']
            max_pos = pos_events[-1]['timestamp']
            for event in pos_events:
                y = get_y(event['timestamp'], min_pos, max_pos)

                name = event['name']
                timestamp = readable(event['timestamp'])

                time_x = right_x - 420
                name_x = right_x + 20
                time_rect = QRectF(time_x, y - 8, 400, 16)
                name_rect = QRectF(name_x, y - 8, 200, 16)

                painter.setPen(point_pen)
                painter.setBrush(QColor(self.theme["POINT_COLOR"]))
                painter.drawEllipse(QRectF(right_x - 5, y - 5, 10, 10))

                painter.setPen(text_pen)
                painter.drawText(time_rect, Qt.AlignRight | Qt.AlignVCenter, timestamp)
                painter.drawText(name_rect, Qt.AlignLeft | Qt.AlignVCenter, name)

                total_rect = time_rect.united(name_rect).adjusted(-5, -2, 5, 2)
                self.event_hitboxes.append((total_rect, event))

    def mousePressEvent(self, event):
        pos = event.pos()
        for rect, evt in self.event_hitboxes:
            if rect.contains(pos):
                self.selected_event = evt
                self.eventClicked.emit(evt)
                self.update()
                return


class TimelineWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.theme = get_theme()
        self.all_events = []
        self.filtered_events = []

        set_standard_stylesheet(self, "base_window")
        self.setWindowTitle("Timeline Viewer")
        self.setFixedSize(SCREEN_WIDTH, SCREEN_HEIGHT)

        self.setup_ui()
        self.load_events()
        self.apply_filters()

    def setup_ui(self):
        layout = QHBoxLayout(self)

        # === Filters Panel ===
        self.location_combo = QComboBox()
        self.character_combo = QComboBox()
        self.date_from = QLineEdit()
        self.date_to = QLineEdit()

        self.date_from.setPlaceholderText("From")
        self.date_to.setPlaceholderText("To")

        filter_btn = QPushButton("Apply Filters")
        filter_btn.clicked.connect(self.apply_filters)
        set_standard_stylesheet(filter_btn)

        left_layout = QVBoxLayout()
        left_layout.addWidget(QLabel("Location"))
        left_layout.addWidget(self.location_combo)
        
        left_layout.addWidget(QLabel("Character"))
        left_layout.addWidget(self.character_combo)
        left_layout.addWidget(QLabel("Date Range"))
        date_range = QHBoxLayout()
        date_range.addWidget(self.date_from)
        date_range.addWidget(self.date_to)
        left_layout.addLayout(date_range)
        left_layout.addWidget(filter_btn)
        left_layout.addStretch(1)

        filter_panel = QWidget()
        filter_panel.setLayout(left_layout)
        set_standard_stylesheet(filter_panel, "filter_panel")

        line_1 = QFrame()
        line_1.setFrameShape(QFrame.HLine)
        set_standard_stylesheet(line_1)
        left_layout.addWidget(line_1)
        
        for widget in [self.location_combo, self.character_combo]:
            set_standard_stylesheet(widget, "combobox")
                
        for widget in [self.date_from, self.date_to]:
            set_standard_stylesheet(widget, "line_edit")
            
        # === Config ===

        # TODO ADD CONFIG HERE
        

        # === Event Details Panel ===
        self.detail_group = QWidget()
        self.detail_group.setVisible(False)

        self.detail_form = QFormLayout()

        self.name_input = QLineEdit()

        self.timestamp_input = QLineEdit()
        self.timestamp_input.setPlaceholderText("Date: yyy-s-dd[.t]")
        self.timestamp_save_button = QPushButton("Save")
        self.timestamp_save_button.clicked.connect(self.save_timestamp)

        timestamp_row = QHBoxLayout()
        timestamp_row.addWidget(self.timestamp_input)
        timestamp_row.addWidget(self.timestamp_save_button)

        self.location_input = QComboBox()
        self.location_input.addItems(load_location_names())
        set_standard_stylesheet(self.location_input, "combobox")

        self.characters_input = QListWidget()
        self.characters_input.setMinimumHeight(60)
        self.characters_input.setMaximumWidth(200)
        self.characters_input.setFocusPolicy(Qt.NoFocus)
        set_standard_stylesheet(self.characters_input)
        apply_input_border(self.characters_input)

        self.description_input = QTextEdit()
        self.description_input.setReadOnly(False)
        set_standard_stylesheet(self.description_input)

        self.name_input.setReadOnly(True)
        set_standard_stylesheet(self.name_input, "line_edit")
        set_standard_stylesheet(self.timestamp_input, "line_edit")        

        self.detail_form.addRow("Name", self.name_input)
        self.detail_form.addRow("Timestamp", timestamp_row)
        self.detail_form.addRow("Location", self.location_input)

        button_column = QVBoxLayout()

        self.show_location_btn = QPushButton("Show Location")
        self.show_location_btn.setEnabled(False)
        self.show_location_btn.clicked.connect(self.show_location)
        button_column.addWidget(self.show_location_btn)

        self.show_character_btn = QPushButton("Show Character")
        self.show_character_btn.setEnabled(False)
        self.show_character_btn.clicked.connect(self.show_selected_character)
        button_column.addWidget(self.show_character_btn)

        self.add_character_btn = QPushButton("Add Character")
        self.add_character_btn.clicked.connect(self.add_character)
        button_column.addWidget(self.add_character_btn)

        self.remove_character_btn = QPushButton("Remove Character")
        self.remove_character_btn.clicked.connect(self.remove_selected_character)
        button_column.addWidget(self.remove_character_btn)

        self.save_changes_btn = QPushButton("Save Changes")
        self.save_changes_btn.clicked.connect(self.save_event_changes)
        button_column.addWidget(self.save_changes_btn)

        character_buttons = QWidget()
        character_buttons.setLayout(button_column)

        character_row = QHBoxLayout()
        character_row.addWidget(self.characters_input)
        character_row.addWidget(character_buttons)
        character_container = QWidget()
        character_container.setLayout(character_row)
        
        for btn in [self.save_changes_btn, self.add_character_btn, self.show_character_btn, self.show_location_btn, self.remove_character_btn, self.timestamp_save_button]:
            set_standard_stylesheet(btn)

        self.detail_form.addRow("Characters", character_container)
        self.detail_form.addRow("Description", self.description_input)

        self.detail_group.setLayout(self.detail_form)
        set_standard_stylesheet(self.detail_group, "detail_group")
        
        line_2 = QFrame()
        line_2.setFrameShape(QFrame.HLine)
        set_standard_stylesheet(line_2)

        left_layout.addWidget(line_2)
        left_layout.addWidget(self.detail_group, 3)

        # === Canvas ===
        self.canvas_widget = TimelineCanvas([], self.theme)
        self.canvas_widget.eventClicked.connect(self.show_event_details)

        self.canvas_container = QScrollArea()
        self.canvas_container.setWidgetResizable(True)
        self.canvas_container.setWidget(self.canvas_widget)
        set_standard_stylesheet(self.canvas_container, "canvas")

        # === Layout Assembly ===
        layout.addWidget(filter_panel, 2)
        layout.addWidget(self.canvas_container, 6)

    def save_timestamp(self):
        text = self.timestamp_input.text()
        if not is_valid_date_string(text) and text.strip() != "":
            QMessageBox.warning(self, "Invalid Date String", "The date string must be in format [-]yyy-s-dd[.t]")
            return
        self.save_event_changes()

    def remove_selected_character(self):
        selected = self.characters_input.currentRow()
        if selected >= 0:
            self.characters_input.takeItem(selected)
            
    def get_characters(self):
        return [c for c in load_character_names() if c not in [self.characters_input.item(i).text() for i in range(self.characters_input.count())]]

    def show_location(self):
        location = self.location_input.currentText()
        if location:
            maps = find_locations_for_name(location)

            if not maps:
                QMessageBox.information(self, "Location Not Found", f"No maps found for location '{location}'.")
                return

            if len(maps) == 1:
                map_name, _ = maps[0]
            else:
                items = [m[0] for m in maps]
                selected, ok = QInputDialog.getItem(
                    self,
                    "Select Map",
                    f"Multiple maps contain '{location}'. Choose one:",
                    items,
                    0,
                    False
                )
                if not ok or not selected:
                    return
                # Find the selected map
                for m in maps:
                    if m[0] == selected:
                        map_name, location_name = m
                        break

            map_data = load_map(map_name)
            self.editor = MapEditor(map_data=map_data, editing_existing=True)
            self.editor.show()

            i = self.editor.location_selector.findText(location_name)
            self.editor.location_selector.setCurrentIndex(i)
            self.editor.on_location_selected(i)

    def show_selected_character(self):
        item = self.characters_input.currentItem()
        if item:
            print(f"Show character: {item.text()}")  # Replace with real logic
        #TODO

    def add_character(self):
        characters = self.get_characters()
        if characters:
            selected, ok = QInputDialog.getItem(self, "Add Character", "Choose character:", characters, 0, False)
            if ok and selected:
                self.characters_input.addItem(selected)

    def save_event_changes(self):
        event = {
            "name": self.name_input.text(),
            "timestamp": self.timestamp_input.text(),
            "location": self.location_input.currentText(),
            "description": self.description_input.toPlainText(),
            "characters": [self.characters_input.item(i).text() for i in range(self.characters_input.count())]
        }
        for i, e in enumerate(self.all_events):
            if e["name"] == self.name_input.text():
                self.all_events[i] = event

        save_event_timeline(self.all_events)

    def load_events(self):
        events = load_events()

        locations, characters = set(), set()
        for e in events:
            try:
                e["parsed_date"] = DateObj(e["timestamp"])
                self.all_events.append(e)
                locations.add(e.get("location", ""))
                characters.update(e.get("characters", []))
            except Exception as err:
                print(f"Skipping event {e.get('name')}: {err}")

        self.location_combo.addItem("All Locations")
        self.location_combo.addItems(sorted(locations))
        self.character_combo.addItem("All Characters")
        self.character_combo.addItems(sorted(characters))

    def apply_filters(self):
        location = self.location_combo.currentText().strip()
        character = self.character_combo.currentText().strip()
        from_date = DateObj(self.date_from.text()) if self.date_from.text() else None
        to_date = DateObj(self.date_to.text()) if self.date_to.text() else None

        def match(e):
            if location != "All Locations" and e.get("location") != location:
                return False
            if character != "All Characters" and character not in e.get("characters", []):
                return False
            if from_date and e["parsed_date"] < from_date:
                return False
            if to_date and e["parsed_date"] > to_date:
                return False
            return True

        self.filtered_events = sorted(filter(match, self.all_events), key=lambda e: e["parsed_date"])
        self.canvas_widget.events = self.filtered_events
        self.canvas_widget.update()
        self.detail_group.setVisible(False)

    def show_event_details(self, event):
        self.name_input.setText(event.get("name", ""))
        self.timestamp_input.setText(event.get("timestamp", ""))
        self.location_input.addItems(load_location_names())
        idx = self.location_input.findText(event.get("location", ""))
        self.location_input.setCurrentIndex(idx)
        self.characters_input.clear()
        for character in event.get("characters", []):
            self.characters_input.addItem(character)
        self.description_input.setPlainText(event.get("description", ""))

        self.detail_group.setVisible(True)