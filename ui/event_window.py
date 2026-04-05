from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QFrame,
    QComboBox, QListWidget, QScrollArea, QTextEdit, QFormLayout,
    QInputDialog, QMessageBox, QDialog, QDialogButtonBox,
)
from PySide6.QtGui import QPainter, QPen, QColor, QFont
from PySide6.QtCore import Qt, QRectF, Signal

from core.resource_handler import (
    load_events, save_event_timeline, add_event, delete_event,
    load_character_names, find_locations_for_name, load_map, load_location_names,
)
from core.config import SCREEN_WIDTH, SCREEN_HEIGHT
from core.theme_manager import get_theme, connect_theme_changed
from core.date_format import DateObj, readable, is_valid_date_string
from ui.map_editor_window import MapEditor
from core.styling import set_standard_stylesheet, apply_input_border, style_window_base
from core.localization import lit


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
            painter.setPen(QColor(self.theme["MUTED"]))
            painter.setFont(QFont("Arial", 14))
            painter.drawText(self.rect(), Qt.AlignCenter, "No events to display.\nAdd events using the button on the left.")
            return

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

        if neg_events:
            min_neg = neg_events[0]['timestamp']
            max_neg = neg_events[-1]['timestamp']
            for ev in neg_events:
                y = get_y(ev['timestamp'], min_neg, max_neg)
                name = ev['name']
                timestamp = readable(ev['timestamp'])
                name_rect = QRectF(left_x - 220, y - 8, 200, 16)
                time_rect = QRectF(left_x + 20, y - 8, 400, 16)

                painter.setPen(point_pen)
                painter.setBrush(QColor(self.theme["POINT_COLOR"]))
                painter.drawEllipse(QRectF(left_x - 5, y - 5, 10, 10))
                painter.setPen(text_pen)
                painter.drawText(name_rect, Qt.AlignRight | Qt.AlignVCenter, name)
                painter.drawText(time_rect, Qt.AlignLeft | Qt.AlignVCenter, timestamp)
                self.event_hitboxes.append((name_rect.united(time_rect).adjusted(-5, -2, 5, 2), ev))

        if pos_events:
            min_pos = pos_events[0]['timestamp']
            max_pos = pos_events[-1]['timestamp']
            for ev in pos_events:
                y = get_y(ev['timestamp'], min_pos, max_pos)
                name = ev['name']
                timestamp = readable(ev['timestamp'])
                time_rect = QRectF(right_x - 420, y - 8, 400, 16)
                name_rect = QRectF(right_x + 20, y - 8, 200, 16)

                painter.setPen(point_pen)
                painter.setBrush(QColor(self.theme["POINT_COLOR"]))
                painter.drawEllipse(QRectF(right_x - 5, y - 5, 10, 10))
                painter.setPen(text_pen)
                painter.drawText(time_rect, Qt.AlignRight | Qt.AlignVCenter, timestamp)
                painter.drawText(name_rect, Qt.AlignLeft | Qt.AlignVCenter, name)
                self.event_hitboxes.append((time_rect.united(name_rect).adjusted(-5, -2, 5, 2), ev))

    def mousePressEvent(self, event):
        pos = event.pos()
        for rect, evt in self.event_hitboxes:
            if rect.contains(pos):
                self.selected_event = evt
                self.eventClicked.emit(evt)
                self.update()
                return


class NewEventDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("New Timeline Event")
        self.setMinimumWidth(400)
        layout = QFormLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(16, 16, 16, 16)

        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Event name")
        set_standard_stylesheet(self.name_input, "line_edit")

        self.timestamp_input = QLineEdit()
        self.timestamp_input.setPlaceholderText("yyy-s-dd[.t]  e.g. 245-2-15")
        set_standard_stylesheet(self.timestamp_input, "line_edit")

        self.description_input = QTextEdit()
        self.description_input.setPlaceholderText("Description (optional)")
        set_standard_stylesheet(self.description_input, "text_edit")
        self.description_input.setFixedHeight(80)

        layout.addRow("Name *", self.name_input)
        layout.addRow("Timestamp *", self.timestamp_input)
        layout.addRow("Description", self.description_input)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.validate_and_accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

    def validate_and_accept(self):
        name = self.name_input.text().strip()
        ts = self.timestamp_input.text().strip()
        if not name:
            QMessageBox.warning(self, "Missing name", "Please enter an event name.")
            return
        if not is_valid_date_string(ts):
            QMessageBox.warning(self, "Invalid date", "Please enter a valid date string (e.g. 245-2-15).")
            return
        self.accept()

    def get_event(self):
        return {
            "name": self.name_input.text().strip(),
            "timestamp": self.timestamp_input.text().strip(),
            "location": "",
            "characters": [],
            "description": self.description_input.toPlainText(),
        }


class TimelineWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.theme = get_theme()
        self.all_events = []
        self.filtered_events = []

        set_standard_stylesheet(self, "base_window")
        self.setWindowTitle(lit("title", "timeline"))
        self.setMinimumSize(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2)

        self.setup_ui()
        self.load_events()
        self.apply_filters()
        connect_theme_changed(self.on_theme_changed)

    def setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # === Left panel: filters + event details ===
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(12, 12, 12, 12)
        left_layout.setSpacing(8)

        # Filter controls
        filter_label = QLabel(lit("filters", "timeline"))
        set_standard_stylesheet(filter_label, "section_label")
        left_layout.addWidget(filter_label)

        self.location_combo = QComboBox()
        self.character_combo = QComboBox()
        self.date_from = QLineEdit()
        self.date_to = QLineEdit()
        self.date_from.setPlaceholderText("From date")
        self.date_to.setPlaceholderText("To date")

        set_standard_stylesheet(self.location_combo, "combobox")
        set_standard_stylesheet(self.character_combo, "combobox")
        set_standard_stylesheet(self.date_from, "line_edit")
        set_standard_stylesheet(self.date_to, "line_edit")

        left_layout.addWidget(QLabel(lit("location", "timeline")))
        left_layout.addWidget(self.location_combo)
        left_layout.addWidget(QLabel(lit("character", "timeline")))
        left_layout.addWidget(self.character_combo)
        left_layout.addWidget(QLabel(lit("date_range", "timeline")))
        date_row = QHBoxLayout()
        date_row.addWidget(self.date_from)
        date_row.addWidget(self.date_to)
        left_layout.addLayout(date_row)

        filter_btn = QPushButton(lit("apply_filters", "timeline"))
        filter_btn.clicked.connect(self.apply_filters)
        set_standard_stylesheet(filter_btn)
        left_layout.addWidget(filter_btn)

        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        set_standard_stylesheet(sep)
        left_layout.addWidget(sep)

        # New event button
        self.new_event_btn = QPushButton(lit("new_event", "timeline"))
        set_standard_stylesheet(self.new_event_btn, "accent_button")
        self.new_event_btn.clicked.connect(self.create_new_event)
        left_layout.addWidget(self.new_event_btn)

        self.delete_event_btn = QPushButton(lit("delete_event", "timeline"))
        set_standard_stylesheet(self.delete_event_btn)
        self.delete_event_btn.clicked.connect(self.delete_selected_event)
        self.delete_event_btn.setEnabled(False)
        left_layout.addWidget(self.delete_event_btn)

        sep2 = QFrame()
        sep2.setFrameShape(QFrame.HLine)
        set_standard_stylesheet(sep2)
        left_layout.addWidget(sep2)

        # Event detail form
        detail_label = QLabel(lit("event_detail", "timeline"))
        set_standard_stylesheet(detail_label, "section_label")
        left_layout.addWidget(detail_label)

        self.detail_group = QWidget()
        self.detail_group.setVisible(False)
        detail_form = QFormLayout(self.detail_group)
        detail_form.setSpacing(6)

        self.name_input = QLineEdit()
        self.name_input.setReadOnly(True)
        set_standard_stylesheet(self.name_input, "line_edit")

        self.timestamp_input = QLineEdit()
        self.timestamp_input.setPlaceholderText("yyy-s-dd[.t]")
        set_standard_stylesheet(self.timestamp_input, "line_edit")

        ts_row = QHBoxLayout()
        self.timestamp_save_button = QPushButton("Save")
        self.timestamp_save_button.clicked.connect(self.save_timestamp)
        set_standard_stylesheet(self.timestamp_save_button)
        ts_row.addWidget(self.timestamp_input)
        ts_row.addWidget(self.timestamp_save_button)

        self.location_input = QComboBox()
        self.location_input.addItems(load_location_names())
        set_standard_stylesheet(self.location_input, "combobox")

        self.characters_input = QListWidget()
        self.characters_input.setMinimumHeight(60)
        self.characters_input.setMaximumWidth(200)
        self.characters_input.setFocusPolicy(Qt.NoFocus)
        set_standard_stylesheet(self.characters_input)

        self.description_input = QTextEdit()
        set_standard_stylesheet(self.description_input, "text_edit")
        self.description_input.setFixedHeight(80)

        detail_form.addRow("Name", self.name_input)
        detail_form.addRow("Timestamp", ts_row)
        detail_form.addRow("Location", self.location_input)

        char_col = QVBoxLayout()
        self.show_location_btn = QPushButton(lit("show_on_map", "timeline"))
        self.show_location_btn.setEnabled(False)
        self.show_location_btn.clicked.connect(self.show_location)
        set_standard_stylesheet(self.show_location_btn)

        self.add_character_btn = QPushButton(lit("add_character", "timeline"))
        self.add_character_btn.clicked.connect(self.add_character)
        set_standard_stylesheet(self.add_character_btn)

        self.remove_character_btn = QPushButton(lit("remove", "timeline"))
        self.remove_character_btn.clicked.connect(self.remove_selected_character)
        set_standard_stylesheet(self.remove_character_btn)

        self.save_changes_btn = QPushButton(lit("save_changes", "timeline"))
        self.save_changes_btn.clicked.connect(self.save_event_changes)
        set_standard_stylesheet(self.save_changes_btn, "accent_button")

        char_col.addWidget(self.show_location_btn)
        char_col.addWidget(self.add_character_btn)
        char_col.addWidget(self.remove_character_btn)
        char_col.addWidget(self.save_changes_btn)

        char_row = QHBoxLayout()
        char_row.addWidget(self.characters_input)
        char_container = QWidget()
        char_container.setLayout(char_col)
        char_row.addWidget(char_container)
        char_widget = QWidget()
        char_widget.setLayout(char_row)

        detail_form.addRow("Characters", char_widget)
        detail_form.addRow("Description", self.description_input)

        set_standard_stylesheet(self.detail_group, "detail_group")
        left_layout.addWidget(self.detail_group)
        left_layout.addStretch(1)

        set_standard_stylesheet(left_widget, "filter_panel")
        left_widget.setFixedWidth(340)

        # === Canvas ===
        self.canvas_widget = TimelineCanvas([], self.theme)
        self.canvas_widget.eventClicked.connect(self.show_event_details)

        self.canvas_container = QScrollArea()
        self.canvas_container.setWidgetResizable(True)
        self.canvas_container.setWidget(self.canvas_widget)
        set_standard_stylesheet(self.canvas_container, "canvas")

        layout.addWidget(left_widget)
        layout.addWidget(self.canvas_container, 1)

    def create_new_event(self):
        dlg = NewEventDialog(self)
        if dlg.exec() == QDialog.Accepted:
            event_data = dlg.get_event()
            # Check for duplicate name
            existing_names = [e["name"] for e in self.all_events]
            if event_data["name"] in existing_names:
                QMessageBox.warning(self, "Duplicate Name", f"An event named '{event_data['name']}' already exists.")
                return
            add_event(event_data)
            try:
                event_data["parsed_date"] = DateObj(event_data["timestamp"])
            except Exception:
                pass
            self.all_events.append(event_data)
            self.apply_filters()
            # Auto-select new event
            self.show_event_details(event_data)

    def delete_selected_event(self):
        name = self.name_input.text()
        if not name:
            return
        reply = QMessageBox.question(self, "Delete Event", f"Delete event '{name}'?",
                                     QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.Yes:
            delete_event(name)
            self.all_events = [e for e in self.all_events if e["name"] != name]
            self.apply_filters()
            self.detail_group.setVisible(False)
            self.delete_event_btn.setEnabled(False)

    def save_timestamp(self):
        text = self.timestamp_input.text()
        if not is_valid_date_string(text) and text.strip() != "":
            QMessageBox.warning(self, "Invalid Date", "Must be in format [-]yyy-s-dd[.t]")
            return
        self.save_event_changes()

    def remove_selected_character(self):
        selected = self.characters_input.currentRow()
        if selected >= 0:
            self.characters_input.takeItem(selected)

    def show_location(self):
        location = self.location_input.currentText()
        if not location:
            return
        maps = find_locations_for_name(location)
        if not maps:
            QMessageBox.information(self, "Not Found", f"No map found for '{location}'.")
            return
        if len(maps) == 1:
            map_name = maps[0][0]
        else:
            items = [m[0] for m in maps]
            selected, ok = QInputDialog.getItem(self, "Select Map", "Choose map:", items, 0, False)
            if not ok:
                return
            map_name = selected
        map_data = load_map(map_name)
        self.editor = MapEditor(map_data=map_data, editing_existing=True)
        self.editor.show()

    def add_character(self):
        current_chars = [self.characters_input.item(i).text() for i in range(self.characters_input.count())]
        available = [c for c in load_character_names() if c not in current_chars]
        if not available:
            QMessageBox.information(self, "No Characters", "All known characters already added.")
            return
        selected, ok = QInputDialog.getItem(self, "Add Character", "Choose character:", available, 0, False)
        if ok and selected:
            self.characters_input.addItem(selected)

    def save_event_changes(self):
        event = {
            "name": self.name_input.text(),
            "timestamp": self.timestamp_input.text(),
            "location": self.location_input.currentText(),
            "description": self.description_input.toPlainText(),
            "characters": [self.characters_input.item(i).text() for i in range(self.characters_input.count())],
        }
        for i, e in enumerate(self.all_events):
            if e["name"] == event["name"]:
                self.all_events[i] = event
                break
        save_event_timeline(self.all_events)
        self.apply_filters()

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
        self.location_combo.addItems(sorted(loc for loc in locations if loc))
        self.character_combo.addItem("All Characters")
        self.character_combo.addItems(sorted(characters))

    def apply_filters(self):
        location = self.location_combo.currentText().strip()
        character = self.character_combo.currentText().strip()
        from_date = DateObj(self.date_from.text()) if self.date_from.text() and is_valid_date_string(self.date_from.text()) else None
        to_date = DateObj(self.date_to.text()) if self.date_to.text() and is_valid_date_string(self.date_to.text()) else None

        def match(e):
            if location != "All Locations" and e.get("location") != location:
                return False
            if character != "All Characters" and character not in e.get("characters", []):
                return False
            pd = e.get("parsed_date")
            if pd:
                if from_date and pd < from_date:
                    return False
                if to_date and pd > to_date:
                    return False
            return True

        self.filtered_events = sorted(
            [e for e in self.all_events if "parsed_date" in e and match(e)],
            key=lambda e: e["parsed_date"],
        )
        self.canvas_widget.events = self.filtered_events
        self.canvas_widget.update()

    def show_event_details(self, event):
        self.name_input.setText(event.get("name", ""))
        self.timestamp_input.setText(event.get("timestamp", ""))
        # Refresh location options
        current_locations = [self.location_input.itemText(i) for i in range(self.location_input.count())]
        for loc in load_location_names():
            if loc not in current_locations:
                self.location_input.addItem(loc)
        idx = self.location_input.findText(event.get("location", ""))
        self.location_input.setCurrentIndex(max(idx, 0))
        self.characters_input.clear()
        for character in event.get("characters", []):
            self.characters_input.addItem(character)
        self.description_input.setPlainText(event.get("description", ""))
        self.detail_group.setVisible(True)
        self.delete_event_btn.setEnabled(True)
        self.show_location_btn.setEnabled(bool(event.get("location")))

    def on_theme_changed(self, _):
        self.theme = get_theme()
        self.canvas_widget.theme = self.theme
        self.canvas_widget.update()
        style_window_base(self)
