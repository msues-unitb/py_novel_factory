from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QFrame,
    QComboBox, QListWidget, QListWidgetItem, QScrollArea, QTextEdit, QFormLayout,
    QSpinBox, QInputDialog, QMessageBox, QDialog, QDialogButtonBox,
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
        self.num_lines = 3
        self.short_dates = False
        self.line_ranges = None
        self.line_names = []
        self.event_hitboxes = []
        self.selected_event = None
        self.setMinimumWidth(800)
        self.setMinimumHeight(600)

    def _fmt(self, timestamp):
        return timestamp if self.short_dates else readable(timestamp)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(self.theme["CANVAS_BG"]))
        self.event_hitboxes.clear()

        if not self.events:
            painter.setPen(QColor(self.theme["MUTED"]))
            painter.setFont(QFont("Arial", 14))
            painter.drawText(self.rect(), Qt.AlignCenter, lit("no_events", "timeline"))
            return

        line_pen  = QPen(QColor(self.theme["LINE_COLOR"]))
        point_pen = QPen(QColor(self.theme["POINT_COLOR"]))
        text_pen  = QPen(QColor(self.theme["TEXT_COLOR"]))
        muted_pen = QPen(QColor(self.theme["MUTED"]))

        margin_v = 65
        top_y    = margin_v
        bottom_y = self.height() - margin_v
        W        = self.width()
        N        = max(1, min(4, self.num_lines))

        line_xs = [W * (i + 1) // (N + 1) for i in range(N)]
        col_w   = max(80, (W // (N + 1)) - 30)

        # ── Sort events globally ──────────────────────────────────────────────
        try:
            sorted_evs = sorted(self.events, key=lambda e: DateObj(e['timestamp']))
        except Exception:
            return

        min_abs = DateObj(sorted_evs[0]['timestamp']).absolute
        max_abs = DateObj(sorted_evs[-1]['timestamp']).absolute
        total   = max_abs - min_abs

        # ── Determine segment bounds ──────────────────────────────────────────
        # Each entry: (abs_start, abs_end, label_start_str_or_None, label_end_str_or_None)
        seg_bounds = []
        lr = self.line_ranges
        has_manual = lr and len(lr) == N
        for i in range(N):
            if has_manual:
                start_str, end_str = lr[i]
                try:
                    s = DateObj(start_str).absolute if start_str and is_valid_date_string(start_str) else (min_abs + (i / N) * total)
                except Exception:
                    s = min_abs + (i / N) * total
                try:
                    e = DateObj(end_str).absolute if end_str and is_valid_date_string(end_str) else (min_abs + ((i + 1) / N) * total)
                except Exception:
                    e = min_abs + ((i + 1) / N) * total
                lbl_s = start_str if start_str and is_valid_date_string(start_str) else None
                lbl_e = end_str if end_str and is_valid_date_string(end_str) else None
            else:
                s = min_abs + (i / N) * total
                e = min_abs + ((i + 1) / N) * total
                lbl_s = None
                lbl_e = None
            seg_bounds.append((s, e, lbl_s, lbl_e))

        # ── Assign events to lines ────────────────────────────────────────────
        line_events = [[] for _ in range(N)]
        for ev in sorted_evs:
            ev_abs = DateObj(ev['timestamp']).absolute
            placed = False
            for i, (s, e, _, _) in enumerate(seg_bounds):
                if s <= ev_abs <= e:
                    line_events[i].append(ev)
                    placed = True
                    break
            if not placed:
                midpoints = [(s + e) / 2 for s, e, _, _ in seg_bounds]
                nearest = min(range(N), key=lambda ii: abs(ev_abs - midpoints[ii]))
                line_events[nearest].append(ev)

        # ── Draw vertical lines ───────────────────────────────────────────────
        painter.setPen(line_pen)
        for lx in line_xs:
            painter.drawLine(lx, top_y, lx, bottom_y)

        # ── Draw line names ───────────────────────────────────────────────────
        for i, lx in enumerate(line_xs):
            name_str = self.line_names[i] if self.line_names and i < len(self.line_names) else ""
            if name_str:
                painter.setFont(QFont("Arial", 9, QFont.Weight.Bold))
                painter.setPen(text_pen)
                painter.drawText(
                    QRectF(lx - col_w // 2, top_y - 46, col_w, 14),
                    Qt.AlignCenter, name_str
                )

        # ── Draw "continues →" connectors ─────────────────────────────────────
        painter.setFont(QFont("Arial", 8))
        painter.setPen(muted_pen)
        for i in range(N - 1):
            lx = line_xs[i]
            painter.drawText(
                QRectF(lx + 6, bottom_y - 10, col_w, 14),
                Qt.AlignLeft | Qt.AlignVCenter,
                "▼  →"
            )

        # ── Draw segment boundary labels ──────────────────────────────────────
        painter.setFont(QFont("Arial", 8))
        painter.setPen(muted_pen)
        for i, lx in enumerate(line_xs):
            _, _, lbl_s, lbl_e = seg_bounds[i]
            evs_on = line_events[i]

            start_label = self._fmt(lbl_s) if lbl_s else (self._fmt(evs_on[0]['timestamp']) if evs_on else "")
            end_label   = self._fmt(lbl_e) if lbl_e else (self._fmt(evs_on[-1]['timestamp']) if evs_on else "")

            if start_label:
                painter.drawText(QRectF(lx - col_w // 2, top_y - 18, col_w, 14), Qt.AlignCenter, start_label)
            if end_label:
                painter.drawText(QRectF(lx - col_w // 2, bottom_y + 4, col_w, 14), Qt.AlignCenter, end_label)

        # ── Draw events ───────────────────────────────────────────────────────
        painter.setFont(QFont("Arial", 10))
        for line_idx, (lx, evs) in enumerate(zip(line_xs, line_events)):
            if not evs:
                continue

            s_abs, e_abs, _, _ = seg_bounds[line_idx]
            seg_span = e_abs - s_abs

            for ev in evs:
                ev_abs = DateObj(ev['timestamp']).absolute
                if seg_span <= 0:
                    y_frac = 0.5
                else:
                    y_frac = max(0.0, min(1.0, (ev_abs - s_abs) / seg_span))
                y = top_y + y_frac * (bottom_y - top_y)

                name   = ev['name']
                ts_str = self._fmt(ev['timestamp'])

                if line_idx % 2 == 0:
                    name_rect  = QRectF(lx - col_w - 12, y - 8, col_w, 16)
                    time_rect  = QRectF(lx + 12,         y - 8, col_w, 16)
                    name_align = Qt.AlignRight | Qt.AlignVCenter
                    time_align = Qt.AlignLeft  | Qt.AlignVCenter
                else:
                    time_rect  = QRectF(lx - col_w - 12, y - 8, col_w, 16)
                    name_rect  = QRectF(lx + 12,         y - 8, col_w, 16)
                    name_align = Qt.AlignLeft  | Qt.AlignVCenter
                    time_align = Qt.AlignRight | Qt.AlignVCenter

                painter.setPen(point_pen)
                painter.setBrush(QColor(self.theme["POINT_COLOR"]))
                painter.drawEllipse(QRectF(lx - 5, y - 5, 10, 10))
                painter.setPen(text_pen)
                painter.drawText(name_rect, name_align, name)
                painter.setPen(muted_pen)
                painter.drawText(time_rect, time_align, ts_str)
                self.event_hitboxes.append(
                    (name_rect.united(time_rect).adjusted(-5, -4, 5, 4), ev)
                )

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
        self.setWindowTitle(lit("new_event_dialog", "timeline"))
        self.setMinimumWidth(400)
        layout = QFormLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(16, 16, 16, 16)

        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText(lit("event_name_placeholder", "timeline"))
        set_standard_stylesheet(self.name_input, "line_edit")

        self.timestamp_input = QLineEdit()
        self.timestamp_input.setPlaceholderText(lit("timestamp_placeholder", "timeline"))
        set_standard_stylesheet(self.timestamp_input, "line_edit")

        self.description_input = QTextEdit()
        self.description_input.setPlaceholderText(lit("description_placeholder", "timeline"))
        set_standard_stylesheet(self.description_input, "text_edit")
        self.description_input.setFixedHeight(80)

        layout.addRow(lit("name_label", "timeline"), self.name_input)
        layout.addRow(lit("timestamp_label", "timeline"), self.timestamp_input)
        layout.addRow(lit("description_label", "timeline"), self.description_input)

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
        self._config_ready = False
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
        self._load_ui_config()
        self._config_ready = True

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
        self.date_from.setPlaceholderText(lit("date_from_placeholder", "timeline"))
        self.date_to.setPlaceholderText(lit("date_to_placeholder", "timeline"))

        set_standard_stylesheet(self.location_combo, "combobox")
        set_standard_stylesheet(self.character_combo, "combobox")
        set_standard_stylesheet(self.date_from, "line_edit")
        set_standard_stylesheet(self.date_to, "line_edit")

        # Timeline lines control
        lines_row = QHBoxLayout()
        lines_lbl = QLabel(lit("num_lines", "timeline"))
        set_standard_stylesheet(lines_lbl)
        self.num_lines_spin = QSpinBox()
        self.num_lines_spin.setRange(1, 4)
        self.num_lines_spin.setValue(3)
        set_standard_stylesheet(self.num_lines_spin)
        self.num_lines_spin.valueChanged.connect(self._on_num_lines_changed)
        lines_row.addWidget(lines_lbl)
        lines_row.addWidget(self.num_lines_spin)
        lines_row.addStretch()
        left_layout.addLayout(lines_row)

        # Per-line scope inputs (rebuilt dynamically when num_lines changes)
        self.line_ranges_container = QWidget()
        self.line_ranges_layout = QVBoxLayout(self.line_ranges_container)
        self.line_ranges_layout.setContentsMargins(0, 0, 0, 0)
        self.line_ranges_layout.setSpacing(4)
        self.line_range_inputs = []
        left_layout.addWidget(self.line_ranges_container)
        self._rebuild_line_range_inputs(3)

        self.date_fmt_btn = QPushButton(lit("date_format_short", "timeline"))
        self.date_fmt_btn.setCheckable(True)
        self.date_fmt_btn.setChecked(False)
        self.date_fmt_btn.clicked.connect(self._on_date_fmt_toggled)
        set_standard_stylesheet(self.date_fmt_btn)
        left_layout.addWidget(self.date_fmt_btn)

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
        self.timestamp_save_button = QPushButton(lit("save"))
        self.timestamp_save_button.clicked.connect(self.save_timestamp)
        set_standard_stylesheet(self.timestamp_save_button)
        ts_row.addWidget(self.timestamp_input)
        ts_row.addWidget(self.timestamp_save_button)

        self.location_input = QComboBox()
        self.location_input.addItems(load_location_names())
        set_standard_stylesheet(self.location_input, "combobox")

        self.characters_input = QListWidget()
        self.characters_input.setMinimumHeight(80)
        self.characters_input.setFocusPolicy(Qt.NoFocus)
        set_standard_stylesheet(self.characters_input)

        self.description_input = QTextEdit()
        set_standard_stylesheet(self.description_input, "text_edit")
        self.description_input.setFixedHeight(80)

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

        # Character block: label → list → button row (stacked vertically)
        char_block = QWidget()
        char_block_layout = QVBoxLayout(char_block)
        char_block_layout.setContentsMargins(0, 0, 0, 0)
        char_block_layout.setSpacing(4)
        char_block_layout.addWidget(self.characters_input)
        char_btn_row = QHBoxLayout()
        char_btn_row.addWidget(self.add_character_btn)
        char_btn_row.addWidget(self.remove_character_btn)
        char_block_layout.addLayout(char_btn_row)

        detail_form.addRow(lit("new_event_name", "timeline"), self.name_input)
        detail_form.addRow(lit("new_event_timestamp", "timeline"), ts_row)

        loc_row = QHBoxLayout()
        loc_row.addWidget(self.location_input)
        loc_row.addWidget(self.show_location_btn)
        detail_form.addRow(lit("new_event_location", "timeline"), loc_row)

        detail_form.addRow(lit("new_event_characters", "timeline"), char_block)
        detail_form.addRow(lit("new_event_description", "timeline"), self.description_input)
        detail_form.addRow(self.save_changes_btn)

        set_standard_stylesheet(self.detail_group, "detail_group")
        left_layout.addWidget(self.detail_group)
        left_layout.addStretch(1)

        set_standard_stylesheet(left_widget, "filter_panel")
        left_widget.setFixedWidth(440)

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
                QMessageBox.warning(self, lit("duplicate_event", "timeline"), f"An event named '{event_data['name']}' already exists.")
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
            ci = QListWidgetItem(selected)
            ci.setForeground(QColor(get_theme()['TEXT_COLOR']))
            self.characters_input.addItem(ci)

    def save_event_changes(self):
        name = self.name_input.text().strip()
        if not name:
            return
        ts = self.timestamp_input.text().strip()
        if ts and not is_valid_date_string(ts):
            QMessageBox.warning(self, "Invalid Date", "Must be in format [-]yyy-s-dd[.t]")
            return
        event = {
            "name": name,
            "timestamp": ts,
            "location": self.location_input.currentText(),
            "description": self.description_input.toPlainText(),
            "characters": [self.characters_input.item(i).text()
                           for i in range(self.characters_input.count())],
        }
        try:
            event["parsed_date"] = DateObj(ts)
        except Exception:
            pass
        for i, e in enumerate(self.all_events):
            if e["name"] == name:
                self.all_events[i] = event
                break
        # Strip non-serialisable parsed_date before writing to JSON
        save_event_timeline([{k: v for k, v in e.items() if k != "parsed_date"}
                              for e in self.all_events])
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
        fg = QColor(get_theme()['TEXT_COLOR'])
        for character in event.get("characters", []):
            ci = QListWidgetItem(character)
            ci.setForeground(fg)
            self.characters_input.addItem(ci)
        self.description_input.setPlainText(event.get("description", ""))
        self.detail_group.setVisible(True)
        self.delete_event_btn.setEnabled(True)
        self.show_location_btn.setEnabled(bool(event.get("location")))

    def _on_num_lines_changed(self, value):
        self.canvas_widget.num_lines = value
        self._rebuild_line_range_inputs(value)
        self._on_line_range_changed()
        self._save_ui_config()

    def _on_date_fmt_toggled(self, checked):
        self.canvas_widget.short_dates = checked
        self.date_fmt_btn.setText(
            lit("date_format_long", "timeline") if checked
            else lit("date_format_short", "timeline")
        )
        self.canvas_widget.update()
        self._save_ui_config()

    def _rebuild_line_range_inputs(self, n):
        """Clear and rebuild the per-line date range input rows.
        Each entry in self.line_range_inputs is a (name_edit, from_edit, to_edit) triple.
        """
        while self.line_ranges_layout.count():
            item = self.line_ranges_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.line_range_inputs = []
        for i in range(n):
            # Outer container for both rows of this line
            block = QWidget()
            block_layout = QVBoxLayout(block)
            block_layout.setContentsMargins(0, 0, 0, 2)
            block_layout.setSpacing(2)

            # Row 1: "L{n}" label + name input
            name_row = QWidget()
            name_row_layout = QHBoxLayout(name_row)
            name_row_layout.setContentsMargins(0, 0, 0, 0)
            name_row_layout.setSpacing(4)
            lbl = QLabel(f"L{i + 1}")
            set_standard_stylesheet(lbl)
            lbl.setFixedWidth(22)
            name_edit = QLineEdit()
            name_edit.setPlaceholderText(lit("line_name_placeholder", "timeline"))
            apply_input_border(name_edit)
            name_row_layout.addWidget(lbl)
            name_row_layout.addWidget(name_edit)

            # Row 2: from → to date inputs
            date_row = QWidget()
            date_row_layout = QHBoxLayout(date_row)
            date_row_layout.setContentsMargins(0, 0, 0, 0)
            date_row_layout.setSpacing(4)
            from_edit = QLineEdit()
            from_edit.setPlaceholderText(lit("line_from_placeholder", "timeline"))
            apply_input_border(from_edit)
            arrow_lbl = QLabel("→")
            set_standard_stylesheet(arrow_lbl)
            arrow_lbl.setFixedWidth(14)
            to_edit = QLineEdit()
            to_edit.setPlaceholderText(lit("line_to_placeholder", "timeline"))
            apply_input_border(to_edit)
            date_row_layout.addWidget(from_edit)
            date_row_layout.addWidget(arrow_lbl)
            date_row_layout.addWidget(to_edit)

            block_layout.addWidget(name_row)
            block_layout.addWidget(date_row)
            self.line_ranges_layout.addWidget(block)

            self.line_range_inputs.append((name_edit, from_edit, to_edit))
            name_edit.textChanged.connect(self._on_line_range_changed)
            from_edit.textChanged.connect(self._on_line_range_changed)
            to_edit.textChanged.connect(lambda text, idx=i: self._on_to_changed(idx, text))

    def _on_to_changed(self, line_idx, text):
        """Auto-populate next line's 'from' to keep ranges continuous."""
        if line_idx + 1 < len(self.line_range_inputs):
            nxt = self.line_range_inputs[line_idx + 1][1]  # index 1 = from_edit
            if nxt.text() != text:
                nxt.blockSignals(True)
                nxt.setText(text)
                nxt.blockSignals(False)
        self._on_line_range_changed()

    def _on_line_range_changed(self):
        ranges = [(f.text().strip(), t.text().strip()) for _, f, t in self.line_range_inputs]
        names  = [n.text().strip() for n, _, _ in self.line_range_inputs]
        self.canvas_widget.line_ranges = ranges
        self.canvas_widget.line_names = names
        self.canvas_widget.update()
        self._save_ui_config()

    def _load_ui_config(self):
        from core.resource_handler import load_timeline_ui_config
        cfg = load_timeline_ui_config()
        n = cfg.get("num_lines", 3)
        short = cfg.get("short_dates", False)
        saved_ranges = cfg.get("line_ranges", [])
        # Apply num_lines — triggers _on_num_lines_changed if value differs
        self.num_lines_spin.setValue(n)
        # If value was already n, the signal didn't fire → ensure inputs exist
        if len(self.line_range_inputs) != n:
            self._rebuild_line_range_inputs(n)
        # Apply date format toggle
        self.date_fmt_btn.setChecked(short)
        self.canvas_widget.short_dates = short
        self.date_fmt_btn.setText(
            lit("date_format_long", "timeline") if short
            else lit("date_format_short", "timeline")
        )
        # Populate saved line ranges without triggering saves
        if saved_ranges and len(saved_ranges) == len(self.line_range_inputs):
            for i, entry in enumerate(saved_ranges):
                name_val = entry[0] if isinstance(entry, (list, tuple)) and len(entry) > 0 else ""
                from_val = entry[1] if isinstance(entry, (list, tuple)) and len(entry) > 1 else ""
                to_val   = entry[2] if isinstance(entry, (list, tuple)) and len(entry) > 2 else ""
                for j in range(3):
                    self.line_range_inputs[i][j].blockSignals(True)
                self.line_range_inputs[i][0].setText(str(name_val))
                self.line_range_inputs[i][1].setText(str(from_val))
                self.line_range_inputs[i][2].setText(str(to_val))
                for j in range(3):
                    self.line_range_inputs[i][j].blockSignals(False)
        # Push loaded ranges and names to canvas
        loaded_ranges = [(f.text().strip(), t.text().strip()) for _, f, t in self.line_range_inputs]
        loaded_names  = [n.text().strip() for n, _, _ in self.line_range_inputs]
        self.canvas_widget.line_ranges = loaded_ranges
        self.canvas_widget.line_names = loaded_names
        self.canvas_widget.update()

    def _save_ui_config(self):
        if not getattr(self, '_config_ready', False):
            return
        from core.resource_handler import save_timeline_ui_config
        ranges = [(n.text().strip(), f.text().strip(), t.text().strip()) for n, f, t in self.line_range_inputs]
        save_timeline_ui_config({
            "num_lines": self.num_lines_spin.value(),
            "short_dates": self.canvas_widget.short_dates,
            "line_ranges": ranges,
        })

    def on_theme_changed(self, _):
        self.theme = get_theme()
        self.canvas_widget.theme = self.theme
        self.canvas_widget.update()
        style_window_base(self)
