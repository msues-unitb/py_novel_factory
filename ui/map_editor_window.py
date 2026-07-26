from PySide6.QtWidgets import (
    QMainWindow, QWidget, QPushButton, QVBoxLayout, QHBoxLayout,
    QComboBox, QLabel, QLineEdit, QMessageBox, QColorDialog,
    QCheckBox, QSpinBox, QFrame
)
from PySide6.QtGui import QPainter, QPen, QColor, QFont
from PySide6.QtCore import Qt, QPoint, QPointF

from core.config import SCREEN_WIDTH, SCREEN_HEIGHT
from core.theme_manager import get_theme, connect_theme_changed
from core.date_format import DateObj
from core.resource_handler import save_map
from core.styling import set_standard_stylesheet
from core.localization import lit
from ui.widgets.travel_helper import *

class MapCanvas(QWidget):
    def __init__(self, parent):
        super().__init__(parent)
        self.polygons = []  # List of dicts
        self.current_polygon = []
        self.setMouseTracking(True)
        self.close_distance = 10
        self.selected_index = None
        self.date_filter = "000-1-01"

        self.show_grid = False
        self.map_size = 1000
        self.current_unit = "Meters"
        self.grid_size = 10
        self.grid_color = QColor("#B10000")
        self.bg_color = QColor("#C6CFD5")
        self.snap_distance = 20
        self.snap_order = 0
        self.show_mouse_coords = False
        self.mouse_pos = None
        self.border_snap_distance = 10  

        self.edit_mode = False
        self.dragging_vertex = None  

        self.apply_theme()

    def apply_theme(self):
        theme = get_theme()
        self.setAutoFillBackground(True)
        p = self.palette()
        p.setColor(self.backgroundRole(), QColor(theme["CANVAS_BG"]))
        self.setPalette(p)

        self.polygon_color = QColor(theme["POLYGON_COLOR"])
        self.point_color = QColor(theme["POINT_COLOR"])
        self.text_color = QColor(theme["TEXT_COLOR"])
        self.selected_polygon_color = QColor("red")

    def set_date_filter(self, string):
        self.date_filter = string
        self.update()

    def project_point_onto_segment(self, p, a, b):
        """Return the closest point on segment ab to point p."""
        ax, ay = a.x(), a.y()
        bx, by = b.x(), b.y()
        px, py = p.x(), p.y()

        ab = QPointF(bx - ax, by - ay)
        ap = QPointF(px - ax, py - ay)

        ab_length_sq = ab.x()**2 + ab.y()**2
        if ab_length_sq == 0:
            return a  # a == b, treat as point

        t = (ap.x() * ab.x() + ap.y() * ab.y()) / ab_length_sq
        t = max(0, min(1, t))  # Clamp to segment
        closest = QPointF(ax + t * ab.x(), ay + t * ab.y())
        return QPoint(int(closest.x()), int(closest.y()))

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and getattr(self, "pick_mode", None) and hasattr(self, "pick_callback"):
            nx = event.position().x() / self.width()
            ny = event.position().y() / self.height()
            if self.pick_mode == "start":
                self.travel_manager.temp_start = [nx,ny]
                self.travel_manager.temp_end = None   # reset end if new start
                self.pick_mode = None

            elif self.pick_mode == "end":
                self.travel_manager.temp_end = [nx,ny]
                self.pick_mode = None
            self.pick_callback(nx, ny)
            self.update()
            # Clear pick mode (done in callback)
            return
        
        elif event.button() == Qt.LeftButton and not self.edit_mode:
            clicked_point = event.pos()

            if len(self.current_polygon) >= 3:
                first_point = self.current_polygon[0]
                dist = (clicked_point - first_point).manhattanLength()
                if dist <= self.close_distance:
                    new_poly = {
                        "points": self.current_polygon.copy(),
                        "name": f"Location {len(self.polygons) + 1}",
                        "start_date": "-999-1-01",
                        "end_date": "999-4-90",
                        "color": "#000000",
                        "parent_location": None,
                    }
                    self.polygons.append(new_poly)
                    self.current_polygon.clear()
                    self.selected_index = len(self.polygons) - 1
                    self.window().refresh_location_list(select_index=self.selected_index)
                    self.update()
                    return

            self.current_polygon.append(clicked_point)
            self.update()

        elif event.button() == Qt.LeftButton and self.edit_mode:
            pos = event.pos()
            for poly_idx, poly in enumerate(self.polygons):
                if poly_idx != self.selected_index:
                    continue
                # Check if clicked near a vertex
                for pt_idx, pt in enumerate(poly["points"]):
                    if (pt - pos).manhattanLength() <= 10:
                        self.dragging_vertex = (poly_idx, pt_idx)
                        return

                # Check if clicked near an edge to insert a vertex
                for i in range(len(poly["points"])):
                    a = poly["points"][i]
                    b = poly["points"][(i + 1) % len(poly["points"])]
                    proj = self.project_point_onto_segment(pos, a, b)
                    if (proj - pos).manhattanLength() <= 10:
                        poly["points"].insert(i + 1, proj)
                        self.update()
                        self.window().save_map_to_file()
                        return

        elif event.button() == Qt.RightButton:
            if self.current_polygon:
                self.current_polygon.pop()
                self.update()

    def mouseReleaseEvent(self, event):
        if self.edit_mode and self.dragging_vertex:
            self.dragging_vertex = None
            self.window().save_map_to_file()

    def mouseMoveEvent(self, event):
        if self.edit_mode and self.dragging_vertex:
            poly_idx, pt_idx = self.dragging_vertex
            self.polygons[poly_idx]["points"][pt_idx] = event.pos()
            self.update()

        if self.show_mouse_coords or getattr(self, "pick_mode", None) and hasattr(self, "pick_callback"):
            self.mouse_pos = event.pos()
        else:
            self.mouse_pos = None
        self.update()

    def leaveEvent(self, event):
        self.mouse_pos = None
        self.update()

    def draw_travels_overlay(self, painter: QPainter, manager):
        if not manager.show_travels_checkbox.isChecked():
            return
            
        # Active Journeys
        for travel in manager.travels_data:
            if DateObj(self.date_filter) < DateObj(travel["start_time"]):
                continue
            end_time = compute_end_time(travel, self)
            if DateObj(self.date_filter) < DateObj(travel["start_time"]) or DateObj(self.date_filter) > DateObj(end_time):
                continue
            start_px = QPointF(travel["start_coord"][0]*self.width(), travel["start_coord"][1]*self.height())
            end_px = QPointF(travel["end_coord"][0]*self.width(), travel["end_coord"][1]*self.height())
            color = QColor(travel.get("color","black"))
            pen = QPen(color, 2)
            painter.setPen(pen)
            # Draw line
            painter.drawLine(start_px, end_px)
            # Draw arrowhead
            dx = end_px.x() - start_px.x()
            dy = end_px.y() - start_px.y()
            length = math.hypot(dx, dy)
            if length > 0:
                ux, uy = dx/length, dy/length
                arrow_size = 10
                perp_x, perp_y = -uy, ux
                arrow_p1 = QPointF(end_px.x() - ux*arrow_size + perp_x*arrow_size/2,
                                end_px.y() - uy*arrow_size + perp_y*arrow_size/2)
                arrow_p2 = QPointF(end_px.x() - ux*arrow_size - perp_x*arrow_size/2,
                                end_px.y() - uy*arrow_size - perp_y*arrow_size/2)
                painter.drawPolygon(QPolygon([end_px.toPoint(), arrow_p1.toPoint(), arrow_p2.toPoint()]))

            # Draw current location
            (current_x, current_y), _ = simulate_travel(travel, self.date_filter, self)
            canvas_x = current_x * self.width()
            canvas_y = current_y * self.height()

            painter.setBrush(QColor(travel.get("color","black")))
            painter.setPen(Qt.NoPen)
            painter.drawEllipse(QPointF(canvas_x, canvas_y), 6, 6)

            # Draw participant names next to circle
            painter.setPen(QColor("black"))
            participants_str = ", ".join(travel.get("participants", []))
            painter.drawText(canvas_x + 8, canvas_y - 8, participants_str)

        # Draw last known positions for inactive participants
        last_positions = {}  # participant -> (x, y, color, end_time)
        for travel in manager.travels_data:
            end_coord = travel.get("end_coord")
            if not end_coord:
                continue
            end_time = compute_end_time(travel, self)
            for p in travel.get("participants", []):
                # Only overwrite if this journey ends later than the previous one for this participant
                prev = last_positions.get(p)
                if prev is None or DateObj(end_time) > DateObj(prev[3]):
                    last_positions[p] = (end_coord[0], end_coord[1], travel.get("color", "black"), end_time)

        # Draw inactive participants at their last known positions
        for p, (x, y, color, end_time) in last_positions.items():
            # Skip if participant is currently traveling
            active = any(
                p in t.get("participants", []) and
                DateObj(t["start_time"]) <= DateObj(self.date_filter) <= DateObj(compute_end_time(t, self))
                for t in manager.travels_data
            )
            if active:
                continue

            canvas_x = x * self.width()
            canvas_y = y * self.height()
            painter.setBrush(QColor(color))
            painter.setPen(Qt.NoPen)
            painter.drawEllipse(QPointF(canvas_x, canvas_y), 4, 4)

            # Draw participant name next to circle
            painter.setPen(QColor(color))
            painter.drawText(canvas_x + 6, canvas_y - 6, p)


    def paintEvent(self, event):
        # Before drawing anything
        self.setAutoFillBackground(True)
        p = self.palette()
        p.setColor(self.backgroundRole(), self.bg_color)  # Use actual bg_color
        self.setPalette(p)

        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        if self.show_grid and self.grid_size > 0:
            self.draw_grid(painter)

        # Draw polygons filtered by date
        for idx, polygon in enumerate(self.polygons):
            start = DateObj(polygon["start_date"])
            end = DateObj(polygon["end_date"])

            if not (start <= self.date_filter and self.date_filter <= end):
                continue

            base_color = QColor(polygon.get("color", self.polygon_color.name()))
            outline_color = self.selected_polygon_color if idx == self.selected_index else base_color

            painter.setPen(QPen(outline_color, 2))
            points = polygon["points"]
            if len(points) < 2:
                continue

            for i in range(len(points)):
                painter.drawLine(points[i], points[(i + 1) % len(points)])

            fill_color = QColor(base_color)
            fill_color.setAlpha(50)
            painter.setBrush(fill_color)
            painter.drawPolygon(points)

            centroid = self.get_centroid(points)
            painter.setPen(QPen(self.text_color))
            painter.setFont(QFont("Arial", 12))
            painter.drawText(centroid, polygon["name"])

        # Draw current polygon lines
        if len(self.current_polygon) > 1:
            painter.setPen(QPen(self.polygon_color, 2, Qt.DashLine))
            for i in range(len(self.current_polygon) - 1):
                painter.drawLine(self.current_polygon[i], self.current_polygon[i + 1])

        # Draw current polygon points
        painter.setBrush(self.point_color)
        for point in self.current_polygon:
            painter.drawEllipse(point, 4, 4)

        if self.edit_mode and self.selected_index is not None:
            painter.setPen(QPen(Qt.black, 1))
            painter.setBrush(Qt.yellow)
            for pt in self.polygons[self.selected_index]["points"]:
                painter.drawEllipse(pt, 5, 5)

        # Draw travels
        if hasattr(self, "travel_manager"):
            self.draw_travels_overlay(painter, self.travel_manager)

        tm = self.travel_manager

        # ---- TEMP START ONLY ----
        if tm.temp_start and not tm.temp_end:
            x = tm.temp_start[0] * self.width()
            y = tm.temp_start[1] * self.height()

            painter.setBrush(Qt.darkGray)
            painter.setPen(Qt.NoPen)
            painter.drawEllipse(QPointF(x, y), 6, 6)

        # ---- TEMP PREVIEW ARROW ----
        if tm.temp_start and tm.temp_end:
            start_x = tm.temp_start[0] * self.width()
            start_y = tm.temp_start[1] * self.height()
            end_x = tm.temp_end[0] * self.width()
            end_y = tm.temp_end[1] * self.height()

            painter.setPen(QPen(Qt.darkGray, 2))
            painter.drawLine(start_x, start_y, end_x, end_y)

            # draw arrow head
            draw_arrow_head(painter, start_x, start_y, end_x, end_y)

        # Draw mouse coordinates if enabled and mouse inside canvas
        if (self.show_mouse_coords or getattr(self, "pick_mode", None) and hasattr(self, "pick_callback")) and self.mouse_pos:
            painter.setPen(QPen(self.text_color))
            painter.setFont(QFont("Arial", 10))
            text = f"({self.mouse_pos.x()}, {self.mouse_pos.y()})"
            rect = painter.fontMetrics().boundingRect(text)
            x = self.mouse_pos.x() + 10
            y = self.mouse_pos.y() - 10
            if x + rect.width() > self.width():
                x = self.mouse_pos.x() - rect.width() - 10
            if y - rect.height() < 0:
                y = self.mouse_pos.y() + rect.height() + 10
            painter.drawText(x, y, text)

    def draw_grid(self, painter):
        w, h = self.width(), self.height()
        pixels_per_unit = w / self.map_size  
        square_pixels = pixels_per_unit * self.grid_size
        full_rows = int(h // square_pixels)
        truncated_row_height = h - full_rows * square_pixels
        painter.setPen(QPen(self.grid_color, 1))
        num_cols = int(self.map_size / self.grid_size)
        for col in range(num_cols + 1):
            x = int(col * square_pixels)
            painter.drawLine(x, 0, x, h)
        for row in range(full_rows + 1):
            y = int(row * square_pixels)
            painter.drawLine(0, y, w, y)
        if truncated_row_height > 0:
            y = int(full_rows * square_pixels + truncated_row_height)
            painter.drawLine(0, y, w, y)
        painter.setPen(QPen(self.grid_color.darker(), 1))
        for col in range(num_cols + 1):
            x = int(col * square_pixels)
            painter.drawText(x + 2, 12, str(col * self.grid_size))
            painter.drawText(x + 2, h - 2, str(col * self.grid_size))
        for row in range(full_rows + 1):
            y = int(row * square_pixels)
            painter.drawText(2, y - 2, str(row * self.grid_size))
            painter.drawText(w - 40, y - 2, str(row * self.grid_size))

    def get_centroid(self, points):
        x = sum(p.x() for p in points) / len(points)
        y = sum(p.y() for p in points) / len(points)
        return QPoint(int(x), int(y))

    def load_polygons(self, map_data):
        self.polygons.clear()
        for poly in map_data.get("polygons", []):
            points = [QPoint(p[0], p[1]) for p in poly.get("points", [])]
            name = poly.get("name", "Unnamed")
            start_date = poly.get("start_date", "-999-1-01")
            end_date = poly.get("end_date", "999-4-90")
            color = poly.get("color", "#000000")
            parent_location = poly.get("parent_location", None)
            self.polygons.append({
                "points": points,
                "name": name,
                "start_date": start_date,
                "end_date": end_date,
                "color": color,
                "parent_location": parent_location,
            })
        self.current_polygon.clear()
        self.selected_index = None
        self.update()

    def get_serializable_polygons(self):
        return [{
            "points": [(pt.x(), pt.y()) for pt in poly["points"]],
            "name": poly["name"],
            "start_date": poly["start_date"],
            "end_date": poly["end_date"],
            "color": poly.get("color", "#000000"),
            "parent_location": poly.get("parent_location"),
        } for poly in self.polygons]

    def select_polygon(self, index):
        if 0 <= index < len(self.polygons):
            self.selected_index = index
        else:
            self.selected_index = None
        self.update()


class MapEditor(QMainWindow):
    def __init__(self, map_data=None, editing_existing=False):
        super().__init__()
        self.map_data = map_data or {}
        self.editing_existing = editing_existing

        _map_name = map_data.get('name') or lit("title_new", "map_editor")
        self.setWindowTitle(f"Map Editor - {_map_name}")
        self.setFixedSize(SCREEN_WIDTH, SCREEN_HEIGHT)

        self.main_widget = QWidget()
        self.setCentralWidget(self.main_widget)

        self.main_layout = QHBoxLayout()
        self.main_widget.setLayout(self.main_layout)

        self.canvas = MapCanvas(self)
        self.canvas.setFocusPolicy(Qt.NoFocus)
        self.main_layout.addWidget(self.canvas, stretch=3)

        self.side_panel = QWidget()
        self.side_layout = QVBoxLayout()
        self.side_panel.setLayout(self.side_layout)
        self.main_layout.addWidget(self.side_panel, stretch=1)

        # Date filter selector for showing polygons
        self.side_layout.addWidget(QLabel(lit("spectate_date", "map_editor")))
        self.date_filter_edit = QLineEdit()
        self.date_filter_edit.setPlaceholderText("yyy-s-d")
        self.date_filter_edit.setText("000-1-01")
        self.date_filter_edit.textChanged.connect(self.on_date_filter_changed)
        self.side_layout.addWidget(self.date_filter_edit)

        self.divider_0 = QFrame()
        self.divider_0.setFrameShape(QFrame.HLine)
        self.divider_0.setLineWidth(3) # TODO
        self.side_layout.addWidget(self.divider_0)

        # Location
        self.select_location_label = QLabel(lit("select_location", "map_editor"))
        self.side_layout.addWidget(self.select_location_label)
        self.location_selector = QComboBox()
        self.location_selector.currentIndexChanged.connect(self.on_location_selected)
        self.side_layout.addWidget(self.location_selector)

        self.location_group = QWidget()
        location_layout = QVBoxLayout()
        self.location_group.setLayout(location_layout)
        self.side_layout.addWidget(self.location_group)

        self.name_label = QLabel(lit("name", "map_editor"))
        location_layout.addWidget(self.name_label)
        self.name_edit = QLineEdit()
        location_layout.addWidget(self.name_edit)

        self.start_date_label = QLabel(lit("start_date", "map_editor"))
        location_layout.addWidget(self.start_date_label)
        self.start_date_edit = QLineEdit()
        location_layout.addWidget(self.start_date_edit)

        self.end_date_label = QLabel(lit("end_date", "map_editor"))
        location_layout.addWidget(self.end_date_label)
        self.end_date_edit = QLineEdit()
        location_layout.addWidget(self.end_date_edit)

        self.color_label = QLabel(lit("location_color", "map_editor"))
        location_layout.addWidget(self.color_label)
        self.color_button = QPushButton()
        self.color_button.setFixedHeight(30)
        self.color_button.clicked.connect(self.choose_color)
        location_layout.addWidget(self.color_button)

        self.parent_label = QLabel(lit("parent_location", "map_editor"))
        location_layout.addWidget(self.parent_label)
        self.parent_location_combo = QComboBox()
        location_layout.addWidget(self.parent_location_combo)
        self.update_parent_locations()

        self.update_button = QPushButton(lit("update_location", "map_editor"))
        self.update_button.clicked.connect(self.update_location)
        location_layout.addWidget(self.update_button)

        self.delete_button = QPushButton(lit("delete_location", "map_editor"))
        self.delete_button.clicked.connect(self.delete_location)
        location_layout.addWidget(self.delete_button)

        self.edit_mode_checkbox = QCheckBox(lit("polygon_edit", "map_editor"))
        self.edit_mode_checkbox.stateChanged.connect(self.toggle_edit_mode)
        location_layout.addWidget(self.edit_mode_checkbox)

        self.divider_1 = QFrame()
        self.divider_1.setFrameShape(QFrame.HLine)
        self.divider_1.setLineWidth(3) # TODO
        self.side_layout.addWidget(self.divider_1)

        # Snap  
        snap_distance_layout = QHBoxLayout()
        self.snap_distance_label = QLabel(lit("snap_distance", "map_editor"))
        self.snap_distance_spinbox = QSpinBox()
        self.snap_distance_spinbox.setMinimum(5)
        self.snap_distance_spinbox.setMaximum(50)
        self.snap_distance_spinbox.setValue(20)
        self.snap_distance_spinbox.valueChanged.connect(self.update_snap_distance)
        set_standard_stylesheet(self.snap_distance_spinbox)

        snap_distance_layout.addWidget(self.snap_distance_label)
        snap_distance_layout.addWidget(self.snap_distance_spinbox)
        self.side_layout.addLayout(snap_distance_layout)

        self.snap_button = QPushButton(lit("snap_vertices", "map_editor"))
        self.snap_button.clicked.connect(self.snap_self_vertices)
        location_layout.addWidget(self.snap_button)

        self.snap_all_button = QPushButton(lit("snap_all", "map_editor"))
        self.snap_all_button.clicked.connect(self.snap_all_vertices)
        self.side_layout.addWidget(self.snap_all_button)

        self.snap_to_border_checkbox = QCheckBox(lit("snap_to_borders", "map_editor"))
        self.snap_to_border_checkbox.setChecked(False)
        self.side_layout.addWidget(self.snap_to_border_checkbox)

        border_snap_layout = QHBoxLayout()
        self.border_snap_label = QLabel(lit("border_snap_distance", "map_editor"))
        self.border_snap_spinbox = QSpinBox()
        self.border_snap_spinbox.setMinimum(5)
        self.border_snap_spinbox.setMaximum(200)
        self.border_snap_spinbox.setValue(10)
        self.border_snap_spinbox.valueChanged.connect(self.update_border_snap_distance)
        border_snap_layout.addWidget(self.border_snap_label)
        border_snap_layout.addWidget(self.border_snap_spinbox)
        self.side_layout.addLayout(border_snap_layout)

        self.snap_order_label = QLabel(lit("snap_order", "map_editor"))
        self.side_layout.addWidget(self.snap_order_label)
        self.snap_order_selector = QComboBox()
        self.snap_order_selector.currentIndexChanged.connect(self.on_snap_order_selected)
        self.snap_order_selector.addItem(lit("ascending", "map_editor"))
        self.snap_order_selector.addItem(lit("descending", "map_editor"))
        self.side_layout.addWidget(self.snap_order_selector)

        self.divider_2 = QFrame()
        self.divider_2.setFrameShape(QFrame.HLine)
        self.divider_2.setLineWidth(3) # TODO
        self.side_layout.addWidget(self.divider_2)
        
        # Background Color
        self.bg_color_label = QLabel(lit("bg_color", "map_editor"))
        self.side_layout.addWidget(self.bg_color_label)
        self.bg_color_button = QPushButton()
        self.bg_color_button.setFixedHeight(30)
        self.bg_color_button.clicked.connect(self.choose_bg_color)
        self.side_layout.addWidget(self.bg_color_button)

        # Grid options
        self.show_grid_checkbox = QCheckBox(lit("show_grid", "map_editor"))
        self.show_grid_checkbox.stateChanged.connect(self.toggle_grid)
        self.side_layout.addWidget(self.show_grid_checkbox)
        self.show_grid_checkbox.setObjectName("show_grid_checkbox")

        grid_size_layout = QHBoxLayout()
        self.grid_size_label = QLabel(lit("grid_size", "map_editor"))
        self.grid_size_spinbox = QSpinBox()
        self.grid_size_spinbox.setMinimum(1)
        self.grid_size_spinbox.setMaximum(10000)
        self.grid_size_spinbox.setValue(10)
        self.grid_size_spinbox.valueChanged.connect(self.update_grid_size)
        set_standard_stylesheet(self.grid_size_spinbox)
        grid_size_layout.addWidget(self.grid_size_label)
        grid_size_layout.addWidget(self.grid_size_spinbox)
        self.side_layout.addLayout(grid_size_layout)

        # Unit + Map Size
        map_size_layout = QHBoxLayout()
        self.map_size_label = QLabel(lit("map_size", "map_editor"))
        self.map_size_spinbox = QSpinBox()
        self.map_size_spinbox.setRange(1, 10000)
        self.map_size_spinbox.setValue(1000)
        self.map_size_spinbox.valueChanged.connect(self.update_map_size)
        self.unit_selector = QComboBox()
        self.unit_selector.addItems([lit("meters", "map_editor"), lit("kilometers", "map_editor")])
        self.unit_selector.currentIndexChanged.connect(self.update_unit)
        map_size_layout.addWidget(self.map_size_label)
        map_size_layout.addWidget(self.map_size_spinbox)
        map_size_layout.addWidget(self.unit_selector)
        self.side_layout.addLayout(map_size_layout)

        # Show mouse coordinates checkbox
        self.show_coords_checkbox = QCheckBox(lit("show_coords", "map_editor"))
        self.show_coords_checkbox.setChecked(False)
        self.show_coords_checkbox.stateChanged.connect(self.toggle_mouse_coords)
        self.side_layout.addWidget(self.show_coords_checkbox)
        self.show_coords_checkbox.setObjectName("show_coords_checkbox")
        
        self.divider_3 = QFrame()
        self.divider_3.setFrameShape(QFrame.HLine)
        self.divider_3.setLineWidth(3) # TODO
        self.side_layout.addWidget(self.divider_3)

        # Init Travel Manager
        self.travel_manager = TravelManager(self)
        self.canvas.travel_manager = self.travel_manager
        self.canvas.update()
        
        self.divider_4 = QFrame()
        self.divider_4.setFrameShape(QFrame.HLine)
        self.divider_4.setLineWidth(3) # TODO
        self.side_layout.addWidget(self.divider_4)

        # Close button
        self.close_button = QPushButton(lit("close"))
        self.close_button.clicked.connect(self.close)
        self.side_layout.addWidget(self.close_button)

        self.side_layout.addStretch()

        self.load_map(map_data)
        self.apply_theme()
        connect_theme_changed(self.apply_theme)

    def on_date_filter_changed(self, string):
        if is_valid_date_string(string):
            self.canvas.set_date_filter(string)

    def update_border_snap_distance(self, value):
        self.canvas.border_snap_distance = value

    def toggle_edit_mode(self, state):
        self.canvas.edit_mode = (state == 2)

    def apply_theme(self):
        self.grid_color = QColor("#B10000")
        self.canvas.grid_color = self.grid_color

        # Main widget background
        set_standard_stylesheet(self, "canvas")

        # Side panel background
        set_standard_stylesheet(self.side_panel, "side_panel")

        # Set main stylesheet without QPushButton styles
        set_standard_stylesheet(self, "map_editor")

        # Apply the theme's button style to each button
        buttons = [self.color_button, self.update_button, self.delete_button, self.snap_button, self.snap_all_button, self.close_button]
        for btn in buttons:
            set_standard_stylesheet(btn)
            
        self.canvas.apply_theme()
        self.canvas.update()

    def project_point_onto_segment(self, p, a, b):
        """Return the closest point on segment ab to point p."""
        ax, ay = a.x(), a.y()
        bx, by = b.x(), b.y()
        px, py = p.x(), p.y()

        ab = QPointF(bx - ax, by - ay)
        ap = QPointF(px - ax, py - ay)

        ab_length_sq = ab.x()**2 + ab.y()**2
        if ab_length_sq == 0:
            return a  # a == b, treat as point

        t = (ap.x() * ab.x() + ap.y() * ab.y()) / ab_length_sq
        t = max(0, min(1, t))  # Clamp to segment
        closest = QPointF(ax + t * ab.x(), ay + t * ab.y())
        return QPoint(int(closest.x()), int(closest.y()))

    def load_map(self, map_data):
        self.canvas.load_polygons(map_data or {})
        self.refresh_location_list(select_index=None)
        self.update_parent_locations()
        self.clear_location_form()
        self.fill_global_form(map_data)

    def refresh_location_list(self, select_index=None):
        self.location_selector.blockSignals(True)
        self.location_selector.clear()
        self.location_selector.addItem("None")
        for poly in self.canvas.polygons:
            self.location_selector.addItem(poly["name"])
        self.location_selector.blockSignals(False)

        if select_index is None or select_index < 0 or select_index >= len(self.canvas.polygons):
            self.location_selector.setCurrentIndex(0)
            self.clear_location_form()
            self.canvas.selected_index = None
        else:
            self.location_selector.setCurrentIndex(select_index + 1)
            self.fill_location_form(select_index)

    def on_location_selected(self, index):
        idx = index - 1
        if idx < 0 or idx >= len(self.canvas.polygons):
            self.clear_location_form()
            self.canvas.selected_index = None
            return

        self.fill_location_form(idx)
        if hasattr(self, "travel_manager") and self.travel_manager.show_travels_checkbox.isChecked():
            self.travel_manager.show_travels_checkbox.setChecked(False)
            self.travel_manager.toggle_travel_ui()

    def fill_location_form(self, index):
        poly = self.canvas.polygons[index]
        self.name_edit.setText(poly["name"])
        self.start_date_edit.setText(poly["start_date"])
        self.end_date_edit.setText(poly["end_date"])
        set_standard_stylesheet(self.color_button, "colored_button", color=poly.get('color', '#000000'))
        self.location_group.setVisible(True)

        parent_loc = poly.get("parent_location")
        if parent_loc:
            idx = self.parent_location_combo.findText(parent_loc)
            self.parent_location_combo.setCurrentIndex(idx if idx >= 0 else 0)
        else:
            self.parent_location_combo.setCurrentIndex(0)

        self.canvas.selected_index = index
        self.canvas.update()

        self.snap_button.setEnabled(True)
        
    def fill_global_form(self, map_data):
        bg = map_data.get("bg_color", "#FFFFFF")
        self.canvas.bg_color = QColor(bg)

        set_standard_stylesheet(self.bg_color_button, "colored_button", color=bg)

        grid_size = map_data.get("grid_size")
        if not isinstance(grid_size, int):
            grid_size = 10
        self.canvas.grid_size = grid_size
        self.grid_size_spinbox.setValue(grid_size)

        self.canvas.grid_color = QColor(map_data.get("grid_color", "#B10000"))

        map_size = map_data.get("map_size")
        if not isinstance(map_size, int):
            map_size = 100
        self.canvas.map_size = map_size
        self.map_size_spinbox.setValue(map_size)

        unit = map_data.get("unit", "Kilometers")
        self.canvas.current_unit = unit
        self.unit_selector.setCurrentIndex(0 if unit == "Meters" else 1)

        p = self.canvas.palette()
        p.setColor(self.canvas.backgroundRole(), self.canvas.bg_color)
        self.canvas.setPalette(p)
        self.canvas.update()

    def clear_location_form(self):
        self.name_edit.clear()
        self.start_date_edit.setText("-999-1-01")
        self.end_date_edit.setText("999-4-90")
        set_standard_stylesheet(self.color_button)
        self.parent_location_combo.setCurrentIndex(0)
        self.canvas.selected_index = None
        self.location_group.setVisible(False)
        self.canvas.update()

    def update_location(self):
        index = self.location_selector.currentIndex() - 1
        if index < 0 or index >= len(self.canvas.polygons):
            self.call_themed_warning(lit("no_location_update", "map_editor"))
            return

        poly = self.canvas.polygons[index]
        poly["name"] = self.name_edit.text()
        poly["start_date"] = self.start_date_edit.text()
        poly["end_date"] = self.end_date_edit.text()

        # Extract color from style sheet, fallback to black
        style = self.color_button.styleSheet()
        color = "#000000"
        if "background-color:" in style:
            start = style.find("background-color:") + len("background-color:")
            end = style.find(";", start)
            color = style[start:end].strip()
        poly["color"] = color

        parent_text = self.parent_location_combo.currentText()
        poly["parent_location"] = parent_text if parent_text != "None" else None

        self.canvas.polygons[index] = poly

        self.update_parent_locations()
        self.refresh_location_list(select_index=index)
        self.save_map_to_file()
        self.canvas.update()

    def delete_location(self):
        index = self.location_selector.currentIndex() - 1
        if index < 0 or index >= len(self.canvas.polygons):
            self.call_themed_warning(lit("no_location_delete", "map_editor"))
            return

        confirm = self.call_themed_question(
            lit("delete_location", "map_editor"),
            lit("delete_location_confirm", "map_editor")
        )
        if confirm == QMessageBox.Yes:
            del self.canvas.polygons[index]

            # Refresh list, select empty after delete
            self.refresh_location_list(select_index=None)
            self.update_parent_locations()
            self.canvas.update()
            self.save_map_to_file()

    def save_map_to_file(self):
        map_name = self.map_data.get("name")
        if not map_name:
            self.call_themed_warning(lit("map_name_missing", "map_editor"))
            return

        data = {
            "name": map_name,
            "polygons": self.canvas.get_serializable_polygons(),
            "bg_color": self.canvas.bg_color.name(),
            "grid_size": self.canvas.grid_size,
            "grid_color": self.canvas.grid_color.name(),
            "map_size": self.canvas.map_size,
            "unit": self.canvas.current_unit,
        }
        
        save_map(map_name, data)

    def update_parent_locations(self):
        self.parent_location_combo.blockSignals(True)
        self.parent_location_combo.clear()
        self.parent_location_combo.addItem("None")
        for poly in self.canvas.polygons:
            self.parent_location_combo.addItem(poly["name"])
        self.parent_location_combo.blockSignals(False)

    def choose_color(self):
        dlg = QColorDialog(self)
        dlg.setOption(QColorDialog.ShowAlphaChannel, False)
        set_standard_stylesheet(dlg)
        dlg.setWindowFlag(Qt.Window)  
        color = dlg.getColor()
        if color.isValid():
            set_standard_stylesheet(self.color_button, "colored_button", color=color)

    def choose_bg_color(self):
        dlg = QColorDialog(self.canvas.bg_color, self)  # Use current bg as default
        dlg.setOption(QColorDialog.ShowAlphaChannel, False)
        set_standard_stylesheet(dlg)
        dlg.setWindowFlag(Qt.Window)
        color = dlg.getColor()

        if color.isValid():
            self.canvas.bg_color = color
            set_standard_stylesheet(self.bg_color_button, "colored_button", color=color)
            self.canvas.update()
            self.save_map_to_file()

    def call_themed_question(self, title, text):
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Question)
        box.setWindowTitle(title)
        box.setText(text)

        box.setStandardButtons(QMessageBox.Yes | QMessageBox.No)

        set_standard_stylesheet(box)

        return box.exec_()

    def call_themed_warning(self, msg):
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Warning)
        box.setWindowTitle("Warning")
        box.setText(msg)

        # Apply stylesheet directly
        set_standard_stylesheet(box)

        box.exec_()
        
    def toggle_grid(self, state):
        self.canvas.show_grid = (state == 2)
        self.canvas.update()

    def toggle_mouse_coords(self, state):
        self.canvas.show_mouse_coords = (state == 2)
        self.canvas.update()

    def update_grid_size(self, value):
        self.canvas.grid_size = value
        self.canvas.update()
        self.save_map_to_file()

    def update_map_size(self, value):
        self.canvas.map_size = value
        self.canvas.update()

    def update_unit(self):
        new_unit = self.unit_selector.currentText()
        self.canvas.current_unit = new_unit
        self.canvas.update()
        
    def update_snap_distance(self, value):
        self.canvas.snap_distance = value
        self.canvas.update()

    def on_snap_order_selected(self, index):
        self.canvas.snap_order = index

    def snap_self_vertices(self):
        index = self.location_selector.currentIndex() - 1
        if index < 0 or index >= len(self.canvas.polygons):
            self.call_themed_warning("No location selected to snap.")
            return
        
        self.snap_to_other_vertices(index)

    def snap_all_vertices(self):
        if self.canvas.snap_order == 0:
            indices = range(len(self.canvas.polygons))
        elif self.canvas.snap_order == 1:
            indices = range(len(self.canvas.polygons)-1, -1, -1)
        for i in indices:
            self.snap_to_other_vertices(i)

    def snap_to_other_vertices(self, index):
        poly = self.canvas.polygons[index]
        threshold = self.canvas.snap_distance  

        for p in self.canvas.polygons: 
            if p["name"] == poly["name"]:
                continue

            # Existing vertex snapping
            for i, vertex in enumerate(poly["points"]):
                for p_vertex in p["points"]:
                    if (vertex - p_vertex).manhattanLength() <= threshold:
                        poly["points"][i] = QPoint(p_vertex.x(), p_vertex.y())
                        break

            # NEW: snap to polygon edges
            for i, vertex in enumerate(poly["points"]):
                for j in range(len(p["points"])):
                    a = p["points"][j]
                    b = p["points"][(j + 1) % len(p["points"])]
                    projection = self.project_point_onto_segment(vertex, a, b)
                    if (vertex - projection).manhattanLength() <= threshold:
                        poly["points"][i] = projection
                        break

        self.canvas.update()
        self.save_map_to_file()

    def closeEvent(self, event):
        # Save map on close
        self.save_map_to_file()
        event.accept()