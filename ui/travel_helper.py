import os, json, math
from PySide6.QtWidgets import (QWidget, QLabel, QLineEdit, QSpinBox, 
                               QComboBox, QPushButton, QColorDialog, QDoubleSpinBox,
                               QCheckBox, QVBoxLayout, QHBoxLayout, QDialog,QListWidget, QListWidgetItem)
from PySide6.QtGui import QColor, QPainter, QPen, QPolygon
from PySide6.QtCore import Qt, QPointF

from date_format import *
from ui.checkable_combobox import CheckableComboBox
from styling import set_standard_stylesheet

# --- Utilities for JSON paths ---
def get_speed_benchmarks_path():
    return os.path.join("data", "speed_benchmarks.json")

def get_journeys_path(map_name):
    return os.path.join("data", "journeys", f"{map_name}.json")

def load_characters():
    path = os.path.join("data", "character_data.json")
    if not os.path.exists(path):
        return []
    with open(path, "r") as f:
        return json.load(f)

# --- Load / Save speed benchmarks ---
def load_speed_benchmarks():
    path = get_speed_benchmarks_path()
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        json.dump({"Walking": 5, "Running": 15}, open(path, "w"))
    with open(path, "r") as f:
        return json.load(f)

def save_speed_benchmarks(data):
    path = get_speed_benchmarks_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(data, f, indent=2)

# --- Load / Save journeys per map ---
def load_journeys(map_name):
    path = get_journeys_path(map_name)
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        json.dump([], open(path, "w"))
    with open(path, "r") as f:
        return json.load(f)

def save_journeys(map_name, data):
    path = get_journeys_path(map_name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(data, f, indent=2)

# --- Travel Simulation Functions ---
def simulate_travel(travel, date_filter, canvas):
    # Lookup speed in km/h
    benchmarks = load_speed_benchmarks()
    speed_kmh = benchmarks.get(travel["speed_benchmark"], 0)
    if speed_kmh <= 0:
        return travel["start_coord"], 0.0

    # Map size in km
    map_size_km = canvas.map_size / 1000 if canvas.current_unit == "Meters" else canvas.map_size
    speed_norm_per_hour = speed_kmh / map_size_km

    # Elapsed time in t-units
    elapsed_t_units = DateObj(date_filter) - DateObj(travel["start_time"])
    elapsed_hours = elapsed_t_units * 4.8  # 1 t ≈ 4.8 hours
    if elapsed_hours <= 0:
        return travel["start_coord"], 0.0

    # Subtract sleep hours
    full_days = elapsed_hours // 24
    travel_hours = elapsed_hours - full_days * travel.get("hours_sleep_per_day", 0)
    travel_hours = max(travel_hours, 0)

    # Total journey distance
    dx = travel["end_coord"][0] - travel["start_coord"][0]
    dy = travel["end_coord"][1] - travel["start_coord"][1]
    total_distance = math.sqrt(dx**2 + dy**2)
    if total_distance == 0:
        return travel["start_coord"], 1.0

    # Distance travelled in normalized units
    distance_travelled = speed_norm_per_hour * travel_hours
    progress_ratio = min(distance_travelled / total_distance, 1.0)

    current_x = travel["start_coord"][0] + dx * progress_ratio
    current_y = travel["start_coord"][1] + dy * progress_ratio
    return (current_x, current_y), progress_ratio

def compute_end_time(travel, canvas):
    dx = travel["end_coord"][0] - travel["start_coord"][0]
    dy = travel["end_coord"][1] - travel["start_coord"][1]
    total_distance = math.sqrt(dx ** 2 + dy ** 2)
    if total_distance == 0:
        return travel["start_time"]

    # Get speed in km/h
    benchmarks = load_speed_benchmarks()
    speed_kmh = benchmarks.get(travel["speed_benchmark"], 0)
    if speed_kmh <= 0:
        return travel["start_time"]

    # Map size in km
    map_size_km = canvas.map_size / 1000 if canvas.current_unit == "Meters" else canvas.map_size
    speed_norm_per_hour = speed_kmh / map_size_km  # fraction of map per real hour

    # Total hours needed for journey (ignoring sleep)
    hours_needed = total_distance / speed_norm_per_hour

    # Account for sleep
    sleep_per_day = travel.get("hours_sleep_per_day", 0)
    effective_hours_per_day = 24 - sleep_per_day
    if effective_hours_per_day <= 0:
        effective_hours_per_day = 1  # prevent zero division

    full_days = int(hours_needed // effective_hours_per_day)
    remaining_hours = hours_needed - full_days * effective_hours_per_day

    # Convert remaining_hours into t-units (1 t = 4.8 hours)
    t_units = int(remaining_hours / 4.8) + 1
    if t_units > 5:
        # carry over extra t-units into days
        extra_days = (t_units - 1) // 5
        full_days += extra_days
        t_units = ((t_units - 1) % 5) + 1

    # Compute end date using add()
    end_date = add(travel["start_time"], d=full_days, t=t_units)
    return end_date

def draw_arrow_head(painter, x1, y1, x2, y2, size=10):
    angle = math.atan2(y2 - y1, x2 - x1)

    p1 = QPointF(
        x2 - size * math.cos(angle - math.pi / 6),
        y2 - size * math.sin(angle - math.pi / 6)
    )
    p2 = QPointF(
        x2 - size * math.cos(angle + math.pi / 6),
        y2 - size * math.sin(angle + math.pi / 6)
    )

    painter.drawLine(QPointF(x2, y2), p1)
    painter.drawLine(QPointF(x2, y2), p2)

# --- Side panel integration ---
class TravelManager:
    def __init__(self, editor):
        self.editor = editor
        self.map_name = editor.map_data.get("name") or "new_map"
        self.travels_data = load_journeys(self.map_name)
        self.benchmarks = load_speed_benchmarks()
        self.characters = load_characters()
        self.current_travel = None
        self.temp_start = None
        self.temp_end = None

        # --- Show Travels Checkbox (ALWAYS visible) ---
        self.show_travels_checkbox = QCheckBox("Show Travels")
        self.show_travels_checkbox.setChecked(True)
        self.show_travels_checkbox.stateChanged.connect(self.toggle_travel_ui)
        set_standard_stylesheet(self.show_travels_checkbox)
        editor.side_layout.addWidget(self.show_travels_checkbox)

        # --- Container for everything else ---
        self.travels_container = QWidget()
        self.travels_layout = QVBoxLayout()
        self.travels_container.setLayout(self.travels_layout)
        editor.side_layout.addWidget(self.travels_container)

        self.travels_container.setVisible(
            self.show_travels_checkbox.isChecked()
        )

        # --- Travel selection row ---
        self.travels_dropdown = QComboBox()
        self.travels_dropdown.currentIndexChanged.connect(self.on_travel_selected)

        self.new_travel_button = QPushButton("New Travel")
        self.new_travel_button.clicked.connect(self.new_travel)

        set_standard_stylesheet(self.new_travel_button)
        set_standard_stylesheet(self.travels_dropdown)

        travel_layout = QHBoxLayout()
        travel_layout.addWidget(self.travels_dropdown)
        travel_layout.addWidget(self.new_travel_button)

        self.travels_layout.addLayout(travel_layout)

        # --- Travel Form ---
        self.travel_form = QWidget()
        form_layout = QVBoxLayout()
        self.travel_form.setLayout(form_layout)
        self.travels_layout.addWidget(self.travel_form)

        # Name
        form_layout.addWidget(QLabel("Journey Name:"))
        self.name_edit = QLineEdit()
        set_standard_stylesheet(self.name_edit)
        form_layout.addWidget(self.name_edit)

        # Participants
        form_layout.addWidget(QLabel("Participants:"))
        self.participants_combo = CheckableComboBox()
        self.participants_combo.clear()

        for char in self.characters:
            self.participants_combo.addItem(char["name"])
            item = self.participants_combo.model().item(
                self.participants_combo.count() - 1, 0
            )
            item.setCheckState(Qt.Unchecked)

        set_standard_stylesheet(self.participants_combo)
        form_layout.addWidget(self.participants_combo)

        # Speed Benchmark
        form_layout.addWidget(QLabel("Speed Benchmark:"))
        self.speed_dropdown = QComboBox()
        self.speed_dropdown.addItems(list(self.benchmarks.keys()))

        self.add_speed_button = QPushButton("Add Speed Benchmark")
        self.add_speed_button.clicked.connect(self.add_speed_benchmark)

        set_standard_stylesheet(self.speed_dropdown)
        set_standard_stylesheet(self.add_speed_button)

        speed_layout = QHBoxLayout()
        speed_layout.addWidget(self.speed_dropdown)
        speed_layout.addWidget(self.add_speed_button)

        form_layout.addLayout(speed_layout)

        # Start picker
        self.pick_start_button = QPushButton("Pick Start on Map")
        self.pick_start_button.clicked.connect(self.enable_pick_start)
        self.start_label = QLabel("Start: N/A")

        set_standard_stylesheet(self.pick_start_button)

        start_layout = QHBoxLayout()
        start_layout.addWidget(self.pick_start_button)
        start_layout.addWidget(self.start_label)
        form_layout.addLayout(start_layout)

        # End picker
        self.pick_end_button = QPushButton("Pick End on Map")
        self.pick_end_button.clicked.connect(self.enable_pick_end)
        self.end_label = QLabel("End: N/A")

        set_standard_stylesheet(self.pick_end_button)

        end_layout = QHBoxLayout()
        end_layout.addWidget(self.pick_end_button)
        end_layout.addWidget(self.end_label)
        form_layout.addLayout(end_layout)

        # Sleep
        form_layout.addWidget(QLabel("Hours Sleep per Day:"))
        self.sleep_spin = QSpinBox()
        self.sleep_spin.setRange(0, 24)
        set_standard_stylesheet(self.sleep_spin)
        form_layout.addWidget(self.sleep_spin)

        # Start Time
        form_layout.addWidget(QLabel("Start Time:"))
        self.start_time_edit = QLineEdit()
        self.start_time_edit.setText("000-1-01")
        self.start_time_edit.textChanged.connect(
            self.update_possible_participant_selection
        )
        set_standard_stylesheet(self.start_time_edit)
        form_layout.addWidget(self.start_time_edit)

        # Color picker
        form_layout.addWidget(QLabel("Journey Color:"))
        self.color_button = QPushButton()
        self.color_button.setFixedHeight(25)
        self.color_button.setStyleSheet("background-color: black;")
        self.color_button.clicked.connect(self.choose_color)
        #set_standard_stylesheet(self.color_button)
        form_layout.addWidget(self.color_button)

        self.current_color = QColor("black")

        # Save
        self.save_button = QPushButton("Save Travel")
        self.save_button.clicked.connect(self.save_travel)
        set_standard_stylesheet(self.save_button)
        form_layout.addWidget(self.save_button)

        form_layout.addStretch()

        self.update_dropdown()



    def toggle_travel_ui(self):
        visible = self.show_travels_checkbox.isChecked()
        if visible:
            self.editor.location_selector.setCurrentIndex(0)
            self.editor.on_location_selected(0)

        self.travels_container.setVisible(visible)
        self.update_canvas()
        
    # --- Methods ---
    def new_travel(self):
        self.current_travel = None
        self.name_edit.clear()
        self.participants_combo.clear()
        self.speed_dropdown.setCurrentIndex(0)
        self.temp_start = None
        self.temp_end = None
        self.start_label.setText("Start: N/A")
        self.end_label.setText("End: N/A")
        self.sleep_spin.setValue(8)
        self.start_time_edit.setText("000-1-01")
        self.current_color = QColor("black")
        self.color_button.setStyleSheet("background-color: black;")
        self.participants_combo.clear()
        for char in self.characters:
            self.participants_combo.addItem(char["name"])
            item = self.participants_combo.model().item(
                self.participants_combo.count() - 1, 0
            )
            item.setCheckState(Qt.Unchecked)

    def on_travel_selected(self, idx):
        if idx < 0 or idx >= len(self.travels_data):
            return
        self.current_travel = self.travels_data[idx]
        t = self.current_travel
        self.name_edit.setText(t["name"])
        selected_names = set(t.get("participants", []))
        for i in range(self.participants_combo.count()):
            item = self.participants_combo.model().item(i,0)
            item.setCheckState(Qt.Checked if item.text() in selected_names else Qt.Unchecked)
        self.participants_combo.update_text()
        benchmark_idx = self.speed_dropdown.findText(t["speed_benchmark"])
        if benchmark_idx >= 0:
            self.speed_dropdown.setCurrentIndex(benchmark_idx)
        self.temp_start = t["start_coord"]
        self.temp_end = t["end_coord"]
        self.start_label.setText(f"Start: ({self.temp_start[0]:.2f}, {self.temp_start[1]:.2f})")
        self.end_label.setText(f"End: ({self.temp_end[0]:.2f}, {self.temp_end[1]:.2f})")
        self.sleep_spin.setValue(t["hours_sleep_per_day"])
        self.start_time_edit.setText(t["start_time"])
        self.current_color = QColor(t.get("color","black"))
        self.color_button.setStyleSheet(f"background-color: {self.current_color.name()};")

    def save_travel(self):
        name = self.name_edit.text().strip()
        participants = self.participants_combo.selected_items()
        start_coord = getattr(self, "temp_start", getattr(self, "start_coord", None))
        end_coord = getattr(self, "temp_end", getattr(self, "end_coord", None))
        start_time = self.start_time_edit.text().strip()

        if not name or not participants or not start_coord or not end_coord or not start_time or not is_valid_date_string(start_time):
            return
        
        self.temp_start = None
        self.temp_end = None
        self.editor.canvas.update()

        # --- Construct travel object ---
        travel = {
            "name": name,
            "participants": participants,
            "speed_benchmark": self.speed_dropdown.currentText(),
            "start_coord": start_coord,
            "end_coord": end_coord,
            "hours_sleep_per_day": self.sleep_spin.value(),
            "start_time": start_time,
            "color": self.current_color.name()
        }

        # --- Update existing or append new ---
        if self.current_travel and self.current_travel in self.travels_data:
            idx = self.travels_data.index(self.current_travel)
            self.travels_data[idx] = travel
        else:
            self.travels_data.append(travel)

        # --- Save and refresh ---
        save_journeys(self.map_name, self.travels_data)
        self.update_dropdown()
        self.update_canvas()

    def enable_pick_start(self):
        self.temp_start = None
        self.temp_end = None
        self.editor.canvas.pick_mode = "start"
        self.editor.canvas.pick_callback = self.set_start_coordinate

    def enable_pick_end(self):
        self.temp_end = None
        self.editor.canvas.pick_mode = "end"
        self.editor.canvas.pick_callback = self.set_end_coordinate

    def set_start_coordinate(self, nx, ny):
        self.temp_start = [nx, ny]
        self.start_label.setText(f"Start: ({nx:.2f}, {ny:.2f})")
        self.editor.canvas.pick_mode = None
        self.editor.canvas.pick_callback = None
        # Draw temporary start indicator if no end yet
        self.editor.canvas.temp_travel_start = [nx, ny] if not getattr(self, "temp_end", None) else None
        self.editor.canvas.update()

    def set_end_coordinate(self, nx, ny):
        self.temp_end = [nx, ny]
        self.end_label.setText(f"End: ({nx:.2f}, {ny:.2f})")
        self.editor.canvas.pick_mode = None
        self.editor.canvas.pick_callback = None
        self.editor.canvas.update()

    # --- UI methods ---
    def choose_color(self):
        color = QColorDialog.getColor(initial=self.current_color)
        if color.isValid():
            self.current_color = color
            self.color_button.setStyleSheet(f"background-color: {color.name()};")

    def add_speed_benchmark(self):
        dialog = QDialog(self.editor)
        dialog.setWindowTitle("Add Speed Benchmark")
        layout = QVBoxLayout()
        name_edit = QLineEdit()
        layout.addWidget(QLabel("Name:"))
        layout.addWidget(name_edit)
        speed_edit = QDoubleSpinBox(); speed_edit.setRange(0.1, 1000); speed_edit.setDecimals(1)
        layout.addWidget(QLabel("Speed (km/h):"))
        layout.addWidget(speed_edit)
        btn = QPushButton("Add"); btn.clicked.connect(dialog.accept)
        layout.addWidget(btn)
        dialog.setLayout(layout)
        if dialog.exec():
            name = name_edit.text().strip()
            speed = speed_edit.value()
            if name:
                self.benchmarks[name] = speed
                save_speed_benchmarks(self.benchmarks)
                self.speed_dropdown.addItem(name)

    def update_dropdown(self):
        self.travels_dropdown.blockSignals(True)
        self.travels_dropdown.clear()
        for t in self.travels_data:
            self.travels_dropdown.addItem(t["name"])
        self.travels_dropdown.blockSignals(False)

    def update_possible_participant_selection(self, string):
        if not is_valid_date_string(string):
            return
        
        selected = set(self.participants_combo.selected_items())
        self.participants_combo.clear()
        for char in self.characters:
            birth = DateObj(char.get("birthday", "000-1-01"))
            death = DateObj(char.get("day_of_death")) if char.get("day_of_death") else None
            now = DateObj(string)
            if not now or (now >= birth and (death is None or now <= death)):
                self.participants_combo.addItem(char["name"])
                item = self.participants_combo.model().item(self.participants_combo.count()-1, 0)
                item.setCheckState(Qt.Checked if char["name"] in selected else Qt.Unchecked)
        self.participants_combo.update_text()

    def update_canvas(self):
        self.editor.canvas.update()
