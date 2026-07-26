import re
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QListWidget, QTextEdit, QLabel,
    QPushButton, QLineEdit, QSplitter, QDialogButtonBox,
    QTreeWidget, QTreeWidgetItem, QDialog, QMessageBox, QMainWindow,
    QComboBox, QSlider, QGroupBox, QFormLayout, QScrollArea,
    QFrame, QProgressBar, QListWidgetItem,
)
from PySide6.QtGui import QTextCursor, QTextCharFormat, QColor, QFont, QWheelEvent
from PySide6.QtCore import Qt, QEvent, QTimer, QThread, Signal as pyqtSignal

from core.theme_manager import get_theme, connect_theme_changed
from core.config import SCREEN_WIDTH, SCREEN_HEIGHT, BASE_PROJ, LOCALE
from core.odt_parser import extract_chapters_from_odt, extract_full_text, word_count
from core.date_format import is_valid_date_string
from core.resource_handler import (
    map_exists, load_notes, load_note, save_note, load_chapters, save_chapter,
    note_exists, load_timeline, update_timeline, get_odt_path,
    load_act, save_act, load_chapter_progress, save_chapter_progress,
    toggle_sentence_spell_checked, count_todos_for_chapter,
    load_chapter_quotes, save_quote, delete_quote,
    load_character_names, resolve_bracket_references, scan_text_for_entities,
)
from core.styling import set_standard_stylesheet, apply_input_border, style_window_base
from core.localization import loc, lit


loc_name = "chapter"
CHAPTER_ODT_PATH = get_odt_path(BASE_PROJ)


def highlight_sentence(cursor, color):
    fmt = QTextCharFormat()
    fmt.setBackground(QColor(color))
    cursor.mergeCharFormat(fmt)


class NewNoteDialog(QDialog):
    def __init__(self, note_type, parent=None):
        super().__init__(parent)
        self.note_type = note_type
        self.setWindowTitle(lit(f"create_new_{note_type}", loc_name))
        self.setModal(True)
        self.setMinimumWidth(320)

        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(16, 16, 16, 16)

        layout.addWidget(QLabel(lit("enter_name", loc_name)))
        self.name_input = QLineEdit()
        set_standard_stylesheet(self.name_input, "line_edit")
        layout.addWidget(self.name_input)

        buttons = QHBoxLayout()
        self.ok_button = QPushButton(lit("ok"))
        self.cancel_button = QPushButton(lit("cancel"))
        set_standard_stylesheet(self.ok_button)
        set_standard_stylesheet(self.cancel_button)
        buttons.addWidget(self.ok_button)
        buttons.addWidget(self.cancel_button)
        layout.addLayout(buttons)

        self.ok_button.clicked.connect(self.accept)
        self.cancel_button.clicked.connect(self.reject)

    def get_name(self):
        return self.name_input.text().strip()


class QuoteDialog(QDialog):
    """Dialog for assigning a detected quote to a character."""

    def __init__(self, quote_text, characters, parent=None):
        super().__init__(parent)
        self.setWindowTitle(lit("attr_quote_dialog", "chapter"))
        self.setMinimumWidth(400)
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(16, 16, 16, 16)

        layout.addWidget(QLabel(lit("quote_detected", "chapter")))
        quote_lbl = QLabel(f'"{quote_text}"')
        quote_lbl.setWordWrap(True)
        quote_lbl.setStyleSheet("font-style: italic; padding: 8px;")
        layout.addWidget(quote_lbl)

        layout.addWidget(QLabel(lit("spoken_by", "chapter")))
        self.char_combo = QComboBox()
        self.char_combo.addItem(lit("select_character", "chapter"))
        self.char_combo.addItems(characters)
        set_standard_stylesheet(self.char_combo, "combobox")
        layout.addWidget(self.char_combo)

        btns = QHBoxLayout()
        ok = QPushButton(lit("assign_btn", "chapter"))
        cancel = QPushButton(lit("cancel"))
        set_standard_stylesheet(ok, "accent_button")
        set_standard_stylesheet(cancel)
        ok.clicked.connect(self.accept)
        cancel.clicked.connect(self.reject)
        btns.addWidget(ok)
        btns.addWidget(cancel)
        layout.addLayout(btns)

    def get_character(self):
        idx = self.char_combo.currentIndex()
        if idx == 0:
            return None
        return self.char_combo.currentText()


class BracketResolveDialog(QDialog):
    """Disambiguation dialog when [phrase] doesn't match any entity exactly."""

    def __init__(self, phrase, candidates, parent=None):
        super().__init__(parent)
        self.setWindowTitle(lit("resolve_dialog_title", loc_name).format(phrase=phrase))
        self.setMinimumWidth(360)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(8)

        layout.addWidget(QLabel(lit("resolve_no_match", loc_name).format(phrase=phrase)))
        self.list_widget = QListWidget()
        for type_, name in candidates:
            self.list_widget.addItem(f"{type_.capitalize()}: {name}")
        set_standard_stylesheet(self.list_widget)
        layout.addWidget(self.list_widget)

        btns = QHBoxLayout()
        ok = QPushButton(lit("resolve_use_selected", loc_name))
        skip = QPushButton(lit("resolve_skip", loc_name))
        set_standard_stylesheet(ok)
        set_standard_stylesheet(skip)
        ok.clicked.connect(self.accept)
        skip.clicked.connect(self.reject)
        btns.addWidget(ok)
        btns.addWidget(skip)
        layout.addLayout(btns)

        self.candidates = candidates

    def get_selected(self):
        row = self.list_widget.currentRow()
        if row >= 0:
            return self.candidates[row]
        return None


class ProgressWidget(QWidget):
    """Four-indicator progress panel for a chapter or act."""

    def __init__(self, chapter_name, parent=None):
        super().__init__(parent)
        self.chapter_name = chapter_name
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        title = QLabel(lit("progress", loc_name))
        set_standard_stylesheet(title, "section_label")
        layout.addWidget(title)

        # 1. Todos
        self.todo_bar = QProgressBar()
        self.todo_bar.setTextVisible(True)
        self.todo_bar.setFormat(lit("progress_todos_fmt", loc_name))
        self.todo_bar.setFixedHeight(18)
        layout.addWidget(QLabel(lit("progress_tasks", loc_name)))
        layout.addWidget(self.todo_bar)

        # 2. Spell check
        self.spell_bar = QProgressBar()
        self.spell_bar.setTextVisible(True)
        self.spell_bar.setFormat(lit("progress_spell_fmt", loc_name))
        self.spell_bar.setFixedHeight(18)
        layout.addWidget(QLabel(lit("progress_spell", loc_name)))
        layout.addWidget(self.spell_bar)

        # 3. First draft
        draft_row = QHBoxLayout()
        draft_row.addWidget(QLabel(lit("progress_draft", loc_name)))
        self.draft_slider = QSlider(Qt.Horizontal)
        self.draft_slider.setRange(0, 100)
        self.draft_slider.setTickInterval(10)
        self.draft_label = QLabel("0%")
        self.draft_label.setMinimumWidth(36)
        self.draft_slider.valueChanged.connect(lambda v: self.draft_label.setText(f"{v}%"))
        draft_row.addWidget(self.draft_slider)
        draft_row.addWidget(self.draft_label)
        layout.addLayout(draft_row)

        # 4. Finalized
        final_row = QHBoxLayout()
        final_row.addWidget(QLabel(lit("progress_final", loc_name)))
        self.final_slider = QSlider(Qt.Horizontal)
        self.final_slider.setRange(0, 100)
        self.final_slider.setTickInterval(10)
        self.final_label = QLabel("0%")
        self.final_label.setMinimumWidth(36)
        self.final_slider.valueChanged.connect(lambda v: self.final_label.setText(f"{v}%"))
        final_row.addWidget(self.final_slider)
        final_row.addWidget(self.final_label)
        layout.addLayout(final_row)

        self.save_progress_btn = QPushButton(lit("save_progress", loc_name))
        set_standard_stylesheet(self.save_progress_btn)
        self.save_progress_btn.clicked.connect(self.save_progress)
        layout.addWidget(self.save_progress_btn)

        self._apply_bar_style()

    def _apply_bar_style(self):
        theme = get_theme()
        bar_style = f"""
            QProgressBar {{
                background-color: {theme['INPUT_BG']};
                border: 1px solid {theme['BORDER']};
                border-radius: 4px;
                text-align: center;
                font-size: 11px;
                color: {theme['TEXT_COLOR']};
            }}
            QProgressBar::chunk {{
                background-color: {theme['ACCENT']};
                border-radius: 3px;
            }}
        """
        self.todo_bar.setStyleSheet(bar_style)
        self.spell_bar.setStyleSheet(bar_style)

    def load_for_chapter(self, chapter_name, all_sentences=None):
        self.chapter_name = chapter_name
        data = load_chapter_progress(chapter_name)
        self.draft_slider.setValue(data.get("draft_pct", 0))
        self.final_slider.setValue(data.get("final_pct", 0))

        # Auto-compute todo progress
        done, total = count_todos_for_chapter(chapter_name)
        if total > 0:
            self.todo_bar.setMaximum(total)
            self.todo_bar.setValue(done)
            self.todo_bar.setFormat(lit("todos_fmt", loc_name).format(
                done=done, total=total, pct=int(done/total*100)))
        else:
            self.todo_bar.setMaximum(1)
            self.todo_bar.setValue(0)
            self.todo_bar.setFormat(lit("todos_none", loc_name))

        # Auto-compute spell check progress
        if all_sentences:
            checked = set(data.get("spell_checked_sentences", []))
            total_s = len([s for s in all_sentences if s.strip()])
            done_s = len([s for s in all_sentences if s.strip() and s.strip() in checked])
            self.spell_bar.setMaximum(max(total_s, 1))
            self.spell_bar.setValue(done_s)
            pct = int(done_s / total_s * 100) if total_s else 0
            self.spell_bar.setFormat(lit("spell_pct_fmt", loc_name).format(pct=pct))
        else:
            self.spell_bar.setMaximum(1)
            self.spell_bar.setValue(0)

    def save_progress(self):
        data = load_chapter_progress(self.chapter_name)
        data["draft_pct"] = self.draft_slider.value()
        data["final_pct"] = self.final_slider.value()
        save_chapter_progress(self.chapter_name, data)


class SpellCheckWorker(QThread):
    """Runs spell-check API calls in a background thread."""
    progress = pyqtSignal(int, int, str)      # done, total, current sentence
    result_ready = pyqtSignal(str, list)      # sentence, errors
    finished_all = pyqtSignal(int, int)       # total_checked, total_errors

    def __init__(self, sentences, language="de-DE", parent=None):
        super().__init__(parent)
        self.sentences = sentences
        self.language = language
        self._abort = False

    def abort(self):
        self._abort = True

    def run(self):
        from core.spell_checker import check_sentence, unchecked_sentences
        to_check = unchecked_sentences(self.sentences)
        total = len(to_check)
        error_count = 0
        for i, sentence in enumerate(to_check):
            if self._abort:
                break
            entry = check_sentence(sentence, self.language)
            if entry["errors"]:
                error_count += len(entry["errors"])
            self.result_ready.emit(sentence, entry["errors"])
            self.progress.emit(i + 1, total, sentence)
        self.finished_all.emit(total, error_count)


class ChapterEditorWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(lit("chapter_editor", loc_name))
        self.setMinimumSize(int(SCREEN_WIDTH * 0.75), int(SCREEN_HEIGHT * 0.75))

        self.chapter_data = extract_chapters_from_odt(CHAPTER_ODT_PATH)
        self.current_act = None
        self.current_chapter = None
        self.current_sentence = None
        self._all_sentences = []
        self._text_font_size = 13
        self._spell_worker = None
        self._search_cursors = []
        self._search_idx = -1

        self.init_ui()
        self.apply_theme()
        connect_theme_changed(self.on_theme_changed)

    def eventFilter(self, obj, event):
        if obj == self.chapter_text.viewport():
            if event.type() == QEvent.Type.MouseButtonRelease:
                self.handle_text_click(event)
                return True
            if event.type() == QEvent.Type.MouseButtonDblClick:
                self._handle_text_dblclick(event)
                return True
            if event.type() == QEvent.Type.Wheel:
                modifiers = event.modifiers()
                if modifiers & Qt.ControlModifier:
                    delta = event.angleDelta().y()
                    if delta > 0:
                        self._text_font_size = min(self._text_font_size + 1, 32)
                    else:
                        self._text_font_size = max(self._text_font_size - 1, 8)
                    font = QFont("Georgia", self._text_font_size)
                    self.chapter_text.document().setDefaultFont(font)
                    return True
        return super().eventFilter(obj, event)

    # -----------------------------------------------------------------------
    # UI construction
    # -----------------------------------------------------------------------

    def init_ui(self):
        splitter = QSplitter(Qt.Horizontal)
        self.setCentralWidget(splitter)

        # --- Left: chapter tree ---
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(8, 8, 8, 8)
        left_layout.setSpacing(6)
        tree_lbl = QLabel(lit("structure", loc_name))
        set_standard_stylesheet(tree_lbl, "section_label")
        left_layout.addWidget(tree_lbl)
        self.chapter_tree = QTreeWidget()
        self.chapter_tree.setHeaderHidden(True)
        self.chapter_tree.itemClicked.connect(self.load_chapter)
        set_standard_stylesheet(self.chapter_tree)
        left_layout.addWidget(self.chapter_tree)
        set_standard_stylesheet(left_widget, "side_panel")
        splitter.addWidget(left_widget)

        # --- Middle: chapter text + search bar ---
        mid_widget = QWidget()
        mid_layout = QVBoxLayout(mid_widget)
        mid_layout.setContentsMargins(0, 0, 0, 0)
        mid_layout.setSpacing(0)
        mid_layout.addWidget(self._build_search_bar())

        self.chapter_text = QTextEdit()
        self.chapter_text.setReadOnly(True)
        self.chapter_text.viewport().installEventFilter(self)
        set_standard_stylesheet(self.chapter_text, "text_edit")
        self.chapter_text.setFont(QFont("Georgia", 13))
        mid_layout.addWidget(self.chapter_text)
        splitter.addWidget(mid_widget)

        # --- Right: tools panel ---
        right_scroll = QScrollArea()
        right_scroll.setWidgetResizable(True)
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(12, 12, 12, 12)
        right_layout.setSpacing(10)

        # --- Date row ---
        self.date_label = QLabel(lit("date_for_sentence", loc_name))
        set_standard_stylesheet(self.date_label, "section_label")
        self.date_field = QLineEdit()
        self.date_field.setPlaceholderText("yyy-s-dd[.t]")
        set_standard_stylesheet(self.date_field, "line_edit")
        self.date_save_button = QPushButton(lit("set_date", loc_name))
        set_standard_stylesheet(self.date_save_button)
        self.date_save_button.clicked.connect(self.save_date)
        date_row = QHBoxLayout()
        date_row.addWidget(self.date_field)
        date_row.addWidget(self.date_save_button)

        self.date_container = QWidget()
        dc_layout = QVBoxLayout(self.date_container)
        dc_layout.setContentsMargins(0, 0, 0, 0)
        dc_layout.setSpacing(4)
        dc_layout.addWidget(self.date_label)
        dc_layout.addLayout(date_row)
        self.date_container.setVisible(False)
        right_layout.addWidget(self.date_container)

        # --- Sentence action buttons ---
        self.note_buttons = QWidget()
        nb_layout = QHBoxLayout(self.note_buttons)
        nb_layout.setContentsMargins(0, 0, 0, 0)
        nb_layout.setSpacing(4)
        self.note_buttons.setVisible(False)

        self.add_note = QPushButton(lit("note_btn", loc_name))
        self.add_todo = QPushButton(lit("todo_btn", loc_name))
        self.add_setup = QPushButton(lit("setup_btn", loc_name))
        self.reinforce_setup = QPushButton(lit("reinforce_btn", loc_name))
        self.resolve_setup = QPushButton(lit("resolve_btn", loc_name))
        self.assign_quote_btn = QPushButton(lit("assign_quote", loc_name))
        self.spell_check_btn = QPushButton(lit("spell_checked", loc_name))

        for btn in [self.add_note, self.add_todo, self.add_setup,
                    self.reinforce_setup, self.resolve_setup,
                    self.assign_quote_btn, self.spell_check_btn]:
            set_standard_stylesheet(btn)
            nb_layout.addWidget(btn)

        self.add_note.clicked.connect(lambda: self.create_note("note"))
        self.add_todo.clicked.connect(lambda: self.create_note("todo"))
        self.add_setup.clicked.connect(self.create_setup_note)
        self.reinforce_setup.clicked.connect(lambda: self.open_setup_modifier("reinforced"))
        self.resolve_setup.clicked.connect(lambda: self.open_setup_modifier("resolved"))
        self.assign_quote_btn.clicked.connect(self.assign_quote)
        self.spell_check_btn.clicked.connect(self.toggle_spell_checked)

        right_layout.addWidget(self.note_buttons)

        # --- Related notes ---
        self.related_notes_container = QWidget()
        rn_layout = QVBoxLayout(self.related_notes_container)
        rn_layout.setContentsMargins(0, 0, 0, 0)
        rn_layout.setSpacing(4)
        rn_lbl = QLabel(lit("linked_notes", loc_name))
        set_standard_stylesheet(rn_lbl, "section_label")
        rn_layout.addWidget(rn_lbl)
        self.related_notes_layout = QVBoxLayout()
        rn_layout.addLayout(self.related_notes_layout)
        self.related_notes_container.setVisible(False)
        right_layout.addWidget(self.related_notes_container)

        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        set_standard_stylesheet(sep)
        right_layout.addWidget(sep)

        # --- Chapter-level fields ---
        summary_lbl = QLabel(lit("chapter_summary", loc_name))
        set_standard_stylesheet(summary_lbl, "section_label")
        right_layout.addWidget(summary_lbl)
        right_layout.addWidget(self._build_summary_search_bar())
        self.chapter_summary = QTextEdit()
        self.chapter_summary.setPlaceholderText(lit("chapter_summary_placeholder", loc_name))
        self.chapter_summary.setFixedHeight(100)
        set_standard_stylesheet(self.chapter_summary, "text_edit")
        right_layout.addWidget(self.chapter_summary)

        notes_lbl = QLabel(lit("chapter_notes", loc_name))
        set_standard_stylesheet(notes_lbl, "section_label")
        right_layout.addWidget(notes_lbl)
        self.chapter_notes = QTextEdit()
        self.chapter_notes.setPlaceholderText(lit("chapter_notes_placeholder", loc_name))
        self.chapter_notes.setFixedHeight(80)
        set_standard_stylesheet(self.chapter_notes, "text_edit")
        right_layout.addWidget(self.chapter_notes)

        self.word_count_label = QLabel(lit("words_count", loc_name).format(n=0))
        set_standard_stylesheet(self.word_count_label)
        right_layout.addWidget(self.word_count_label)

        # --- Bracket reference resolver ---
        self.resolve_refs_btn = QPushButton(lit("resolve_refs", loc_name))
        set_standard_stylesheet(self.resolve_refs_btn)
        self.resolve_refs_btn.setToolTip(lit("resolve_refs_tip", loc_name))
        self.resolve_refs_btn.clicked.connect(self.resolve_bracket_references)
        right_layout.addWidget(self.resolve_refs_btn)

        # --- Progress indicators ---
        self.progress_widget = ProgressWidget("")
        right_layout.addWidget(self.progress_widget)

        # --- Auto spell check ---
        sep_sc = QFrame()
        sep_sc.setFrameShape(QFrame.HLine)
        set_standard_stylesheet(sep_sc)
        right_layout.addWidget(sep_sc)

        sc_lbl = QLabel(lit("auto_spell_check", loc_name))
        set_standard_stylesheet(sc_lbl, "section_label")
        right_layout.addWidget(sc_lbl)

        sc_btn_row = QHBoxLayout()
        self.auto_spell_btn = QPushButton(lit("spell_check", loc_name))
        set_standard_stylesheet(self.auto_spell_btn)
        self.auto_spell_btn.setToolTip(lit("spell_tip", loc_name))
        self.auto_spell_btn.clicked.connect(self.run_auto_spell_check)
        self.spell_abort_btn = QPushButton(lit("spell_stop", loc_name))
        set_standard_stylesheet(self.spell_abort_btn)
        self.spell_abort_btn.setEnabled(False)
        self.spell_abort_btn.clicked.connect(self.abort_spell_check)
        sc_btn_row.addWidget(self.auto_spell_btn)
        sc_btn_row.addWidget(self.spell_abort_btn)
        right_layout.addLayout(sc_btn_row)

        self.spell_status_lbl = QLabel("")
        set_standard_stylesheet(self.spell_status_lbl)
        right_layout.addWidget(self.spell_status_lbl)

        sep2 = QFrame()
        sep2.setFrameShape(QFrame.HLine)
        set_standard_stylesheet(sep2)
        right_layout.addWidget(sep2)

        save_row = QHBoxLayout()
        self.save_chapter_button = QPushButton(lit("save_chapter", loc_name))
        set_standard_stylesheet(self.save_chapter_button, "accent_button")
        self.save_chapter_button.clicked.connect(self.save_chapter)
        save_row.addWidget(self.save_chapter_button)
        right_layout.addLayout(save_row)

        right_layout.addStretch()

        right_scroll.setWidget(right_panel)
        set_standard_stylesheet(right_scroll, "canvas")
        splitter.addWidget(right_scroll)

        splitter.setSizes([200, 600, 350])
        self.populate_chapter_tree()

    # -----------------------------------------------------------------------
    # Chapter tree
    # -----------------------------------------------------------------------

    def populate_chapter_tree(self):
        self.chapter_tree.clear()
        acts = {}
        for chap in self.chapter_data:
            act_name = chap["act"]
            if act_name not in acts:
                act_item = QTreeWidgetItem([act_name])
                act_item.setData(0, Qt.UserRole, {"type": "act", "name": act_name})
                acts[act_name] = act_item
            else:
                act_item = acts[act_name]
            chapter_item = QTreeWidgetItem([chap["title"]])
            chapter_item.setData(0, Qt.UserRole, {"type": "chapter", "title": chap["title"], "act": act_name})
            act_item.addChild(chapter_item)
        for act in acts.values():
            self.chapter_tree.addTopLevelItem(act)
            self.chapter_tree.expandItem(act)

    def load_chapter(self, item):
        data = item.data(0, Qt.UserRole)
        if data is None:
            return
        if data.get("type") == "act":
            self.load_act_view(data["name"])
        else:
            self.load_chapter_view(data["title"], data["act"])

    # -----------------------------------------------------------------------
    # Act view
    # -----------------------------------------------------------------------

    def load_act_view(self, act_name):
        self.current_act = act_name
        self.current_chapter = None
        self.current_sentence = None
        self._all_sentences = []
        self.reset_sentence_pane()

        act_data = load_act(act_name)
        act_chapters = [c for c in self.chapter_data if c["act"] == act_name]

        # Build act summary text for the middle panel
        lines = [f"ACT: {act_name}", "=" * 60, ""]
        lines.append(lit("chapters_in_act", loc_name))
        for i, ch in enumerate(act_chapters, 1):
            wc = word_count(ch.get("text", ""))
            lines.append(f"  {i}. {ch['title']}  [{wc} words]")
        self.chapter_text.setText("\n".join(lines))
        self.word_count_label.setText(lit("chapters_count", loc_name).format(n=len(act_chapters)))

        # Load act summary and notes into the right panel
        self.chapter_summary.setText(act_data.get("summary", ""))
        self.chapter_notes.setText(act_data.get("notes", ""))

        # Load aggregate progress for all chapters in act
        self.progress_widget.load_for_chapter(act_name)

        # Override save button to save act data
        try:
            self.save_chapter_button.clicked.disconnect()
        except Exception:
            pass
        self.save_chapter_button.clicked.connect(self.save_act)
        self.save_chapter_button.setText(lit("save_act", loc_name))

    def save_act(self):
        if not self.current_act:
            return
        save_act(self.current_act, {
            "summary": self.chapter_summary.toPlainText(),
            "notes": self.chapter_notes.toPlainText(),
        })

    # -----------------------------------------------------------------------
    # Chapter view
    # -----------------------------------------------------------------------

    def load_chapter_view(self, chapter_title, act_name):
        self.current_chapter = chapter_title
        self.current_act = act_name
        self.current_sentence = None
        self._clear_search()

        text = extract_full_text(CHAPTER_ODT_PATH, chapter_title)
        self.chapter_text.setText(text)
        self._all_sentences = self.split_into_sentences(text)

        self.word_count_label.setText(lit("words_count", loc_name).format(n=word_count(text)))
        self.load_summary()
        self.load_chapter_notes()
        self.reset_sentence_pane()
        self._apply_highlighting()
        self.progress_widget.load_for_chapter(chapter_title, self._all_sentences)
        from core.spell_checker import unchecked_sentences
        n_unchecked = len(unchecked_sentences(self._all_sentences))
        if n_unchecked:
            self.spell_status_lbl.setText(lit("n_unchecked", loc_name).replace("{n}", str(n_unchecked)))
        else:
            self.spell_status_lbl.setText(lit("all_cached", loc_name))

        # Restore save button for chapter
        try:
            self.save_chapter_button.clicked.disconnect()
        except Exception:
            pass
        self.save_chapter_button.clicked.connect(self.save_chapter)
        self.save_chapter_button.setText(lit("save_chapter", loc_name))

    def _apply_highlighting(self):
        if not self.current_chapter:
            return
        doc = self.chapter_text.document()
        full_text = self.chapter_text.toPlainText()
        timeline = load_timeline(chapter=self.current_chapter).get("direct", {})
        notes_map = self.get_notes_map()
        quotes_map = load_chapter_quotes(self.current_chapter)
        cursor = QTextCursor(doc)
        for sentence in self._all_sentences:
            if not sentence.strip():
                continue
            pos = full_text.find(sentence)
            if pos < 0:
                continue
            cursor.setPosition(pos)
            cursor.setPosition(pos + len(sentence), QTextCursor.KeepAnchor)

            key = f"{self.current_chapter}::{sentence.strip()}"
            if key in notes_map:
                nt = notes_map[key]
                if nt == "todo":
                    highlight_sentence(cursor, "#ffcccc")
                elif nt == "setup":
                    highlight_sentence(cursor, "#ccdfff")
                elif nt == "note":
                    highlight_sentence(cursor, "#f7f313")
            elif sentence.strip() in quotes_map:
                highlight_sentence(cursor, "#e8ccff")  # Purple for attributed quotes
            elif sentence in timeline:
                highlight_sentence(cursor, "#ccffcc")

    # -----------------------------------------------------------------------
    # Sentence interaction
    # -----------------------------------------------------------------------

    def reset_sentence_pane(self):
        self.date_container.setVisible(False)
        self.note_buttons.setVisible(False)
        self.related_notes_container.setVisible(False)

    def update_note_buttons_state(self):
        enabled = bool(self.current_sentence and self.current_sentence.strip())
        self.date_container.setVisible(enabled)
        self.note_buttons.setVisible(enabled)
        self.related_notes_container.setVisible(enabled)

    def handle_text_click(self, event):
        cursor = self.chapter_text.cursorForPosition(event.position().toPoint())
        text = self.chapter_text.toPlainText()
        pos = cursor.position()
        before, after, sentence = self.extract_sentence(text, pos)
        self.current_sentence = sentence

        cursor.setPosition(before)
        cursor.setPosition(after, QTextCursor.KeepAnchor)
        self.chapter_text.setTextCursor(cursor)

        self.load_date()
        self.load_notes_for_sentence()
        self.update_note_buttons_state()

    # -----------------------------------------------------------------------
    # Date
    # -----------------------------------------------------------------------

    def update_timeline(self):
        date = self.date_field.text()
        if date == "":
            date = None
        update_timeline(
            chapter=self.current_chapter,
            sentence=self.current_sentence,
            date=date,
            chapter_sentences=self._all_sentences,
        )

    def save_date(self):
        if not (self.current_chapter and self.current_sentence):
            return
        text = self.date_field.text()
        if not is_valid_date_string(text) and text != "":
            QMessageBox.warning(self, lit("invalid_date", "chapter"), lit("invalid_date_msg", "chapter"))
            return
        self.update_timeline()
        self._apply_highlighting()

    def load_date(self):
        chapter_data = load_timeline(chapter=self.current_chapter)
        if not isinstance(chapter_data, dict):
            chapter_data = {}
        date = chapter_data.get("direct", {}).get(self.current_sentence)
        if date is None:
            inherited = chapter_data.get("inherited", [])
            if isinstance(inherited, list):
                date = next((x["date"] for x in inherited if x["sentence"] == self.current_sentence), None)
            if date:
                date += " (inherited)"
        self.date_field.setText(date or "")

    # -----------------------------------------------------------------------
    # Spell check toggle
    # -----------------------------------------------------------------------

    def toggle_spell_checked(self):
        if not self.current_chapter or not self.current_sentence:
            return
        toggle_sentence_spell_checked(self.current_chapter, self.current_sentence.strip())
        self._apply_highlighting()
        self.progress_widget.load_for_chapter(self.current_chapter, self._all_sentences)

    # -----------------------------------------------------------------------
    # Auto spell check (LanguageTool, background thread, cached)
    # -----------------------------------------------------------------------

    def _lt_language(self):
        """Map app locale to a LanguageTool language code."""
        mapping = {"DE": "de-DE", "EN": "en-US"}
        return mapping.get(LOCALE, "de-DE")

    def run_auto_spell_check(self):
        if not self.current_chapter or not self._all_sentences:
            QMessageBox.information(self, lit("no_chapter", "chapter"), lit("no_chapter_msg", "chapter"))
            return
        from core.spell_checker import unchecked_sentences
        todo = unchecked_sentences(self._all_sentences)
        if not todo:
            self.spell_status_lbl.setText(lit("all_cached", loc_name))
            return

        self.auto_spell_btn.setEnabled(False)
        self.spell_abort_btn.setEnabled(True)
        self.spell_status_lbl.setText(lit("checking_status", loc_name).format(done=0, total=len(todo)))

        # Freeze chapter name now — self.current_chapter may change if user navigates away
        self._spell_chapter = self.current_chapter

        self._spell_worker = SpellCheckWorker(self._all_sentences, self._lt_language(), self)
        self._spell_worker.progress.connect(self._on_spell_progress)
        self._spell_worker.result_ready.connect(self._on_spell_result)
        self._spell_worker.finished_all.connect(self._on_spell_finished)
        self._spell_worker.start()

    def abort_spell_check(self):
        if self._spell_worker:
            self._spell_worker.abort()

    def _on_spell_progress(self, done, total, sentence):
        self.spell_status_lbl.setText(lit("checking_status", loc_name).format(done=done, total=total))

    def _on_spell_result(self, sentence, errors):
        import hashlib, re as _re
        # Filter out false positives from isolated-sentence checking
        _FALSE_POS_RULES = {"UNPAIRED_BRACKETS", "DE_UNPAIRED_BRACKETS"}
        errors = [e for e in errors if e.get("rule_id", "") not in _FALSE_POS_RULES]
        for err in errors:
            # Extract the actual problematic word from the sentence
            offset = err.get("offset", 0)
            length = err.get("length", 0)
            word = sentence[offset:offset + length].strip() if length else ""
            short = (err.get("short") or err.get("message", "")).strip()

            # Human-readable display name: e.g. 'Rechtschreibung "solange"'
            readable_name = f'{short} "{word}"' if word else short

            # Filesystem-safe unique key (hash prevents collisions between same word/error in different sentences)
            s_key = hashlib.sha256(sentence.encode()).hexdigest()[:8]
            safe = _re.sub(r"[^\w\-]", "_", f"{short}_{word}")[:40]
            file_key = f"{safe}_{s_key}"

            if not note_exists(file_key):
                reps = ", ".join(err.get("replacements", [])[:3])
                desc = err.get("message", "")
                if reps:
                    desc += f"\nSuggestions: {reps}"
                save_note(file_key, {
                    "type": "todo",
                    "name": readable_name,
                    "chapter": self._spell_chapter,
                    "sentence": sentence.strip(),
                    "archived": False,
                    "done": False,
                    "description": desc,
                })

    def _on_spell_finished(self, total_checked, total_errors):
        self.auto_spell_btn.setEnabled(True)
        self.spell_abort_btn.setEnabled(False)
        if total_checked == 0:
            self.spell_status_lbl.setText(lit("all_cached", loc_name))
        else:
            self.spell_status_lbl.setText(
                lit("spell_done", loc_name)
                .replace("{checked}", str(total_checked))
                .replace("{errors}", str(total_errors))
            )
        self._spell_worker = None
        self._apply_highlighting()
        self.progress_widget.load_for_chapter(self.current_chapter, self._all_sentences)

    # -----------------------------------------------------------------------
    # Quote attribution
    # -----------------------------------------------------------------------

    def assign_quote(self):
        if not self.current_sentence or not self.current_chapter:
            QMessageBox.warning(self, lit("no_sentence_title", "chapter"), lit("no_sentence", "chapter"))
            return

        # Look for quoted text in the sentence
        matches = re.findall(r'["""„]([^"""„]+)["""„]', self.current_sentence)
        if not matches:
            QMessageBox.information(self, lit("no_quote_title", "chapter"), lit("no_quote", "chapter"))
            return

        # Use the first/longest match
        quote_text = max(matches, key=len)
        characters = load_character_names()
        if not characters:
            QMessageBox.information(self, lit("no_chars", "chapter"), lit("no_chars_msg", "chapter"))
            return

        # Check if already attributed
        existing = load_chapter_quotes(self.current_chapter).get(self.current_sentence.strip())
        dlg = QuoteDialog(quote_text, characters, self)
        if existing:
            idx = dlg.char_combo.findText(existing.get("character", ""))
            if idx >= 0:
                dlg.char_combo.setCurrentIndex(idx)

        if dlg.exec() == QDialog.Accepted:
            character = dlg.get_character()
            if character:
                save_quote(self.current_chapter, self.current_sentence.strip(), quote_text, character)
                self._apply_highlighting()

    # -----------------------------------------------------------------------
    # Bracket reference resolver
    # -----------------------------------------------------------------------

    def resolve_bracket_references(self):
        if not self.current_chapter:
            return
        # Scan notes, summary, AND actual chapter text for known entity names
        text_to_scan = "\n".join([
            self.chapter_text.toPlainText(),
            self.chapter_notes.toPlainText(),
            self.chapter_summary.toPlainText(),
        ])
        refs = resolve_bracket_references(text_to_scan)
        if not refs:
            QMessageBox.information(self, lit("no_entities_title", "chapter"), lit("no_entities_msg", "chapter"))
            return

        lines = [f"{r['type'].capitalize()}: {r['phrase']}" for r in refs]
        QMessageBox.information(self, lit("entities_title", "chapter"),
                                lit("entities_prefix", "chapter") + "\n" + "\n".join(lines))

    # -----------------------------------------------------------------------
    # Notes
    # -----------------------------------------------------------------------

    def create_note(self, note_type):
        if not self.current_sentence or not self.current_sentence.strip():
            QMessageBox.warning(self, lit("no_sentence_title", "chapter"), lit("no_sentence", "chapter"))
            return

        dialog = NewNoteDialog(note_type, self)
        if dialog.exec() == QDialog.Accepted:
            name = dialog.get_name()
            if not name:
                QMessageBox.warning(self, lit("invalid_name", "chapter"), lit("invalid_name_msg", "chapter"))
                return

            cnt = 2
            base_name = name
            while note_exists(name):
                name = f"{base_name}{cnt}"
                cnt += 1

            note_data = {
                "type": note_type,
                "name": name,
                "chapter": self.current_chapter or "",
                "sentence": self.current_sentence,
                "archived": False,
            }
            if note_type == "note":
                note_data["note"] = ""
            elif note_type == "todo":
                note_data["done"] = False
                note_data["description"] = ""

            save_note(name, note_data)

            from ui.notes_window import NotesManagerWindow
            self.selector = NotesManagerWindow()
            self.selector.show()

            def select_new():
                self.selector.load_notes()
                items = self.selector.note_list_widget.findItems(name, Qt.MatchExactly)
                if items:
                    self.selector.note_list_widget.setCurrentItem(items[0])
                    self.selector.handle_note_clicked(items[0])

            QTimer.singleShot(100, select_new)
            self.load_notes_for_sentence()
            self._apply_highlighting()

    def create_setup_note(self):
        if not self.current_sentence or not self.current_sentence.strip():
            QMessageBox.warning(self, lit("no_sentence_title", "chapter"), lit("no_sentence", "chapter"))
            return

        dialog = NewNoteDialog("setup", self)
        if dialog.exec() == QDialog.Accepted:
            name = dialog.get_name()
            if not name:
                return

            note_data = {
                "type": "setup",
                "name": name,
                "chapter": self.current_chapter or "",
                "sentence": self.current_sentence,
                "description": "",
                "archived": False,
                "reinforced": {"chapter": "", "sentence": "", "description": ""},
                "resolved": {"chapter": "", "sentence": "", "description": ""},
            }
            save_note(name, note_data)

            from ui.notes_window import NotesManagerWindow
            self.selector = NotesManagerWindow()
            self.selector.show()

            def select_new():
                self.selector.load_notes()
                items = self.selector.note_list_widget.findItems(name, Qt.MatchExactly)
                if items:
                    self.selector.note_list_widget.setCurrentItem(items[0])
                    self.selector.handle_note_clicked(items[0])

            QTimer.singleShot(100, select_new)
            self.load_notes_for_sentence()

    def open_setup_modifier(self, mode):
        if not self.current_sentence or not self.current_chapter:
            QMessageBox.warning(self, lit("no_sentence_title", "chapter"), lit("no_sentence", "chapter"))
            return

        sentences = self._all_sentences
        sentence_index = next((i for i, s in enumerate(sentences) if s == self.current_sentence), None)

        setups = load_notes(type="setup")
        candidates = []

        for file_name, data in setups:
            if mode == "reinforced" and data.get("reinforced", {}).get("sentence"):
                continue
            if mode == "resolved" and data.get("resolved", {}).get("sentence"):
                continue

            setup_sentence = data.get("sentence", "")
            setup_index = next((i for i, s in enumerate(sentences) if s == setup_sentence), None)

            if setup_index is None or sentence_index is None:
                continue
            if setup_index >= sentence_index:
                continue

            if mode == "resolved":
                reinforced_s = data.get("reinforced", {}).get("sentence")
                if reinforced_s:
                    reinforced_index = next((i for i, s in enumerate(sentences) if s == reinforced_s), None)
                    if reinforced_index and reinforced_index >= sentence_index:
                        continue

            candidates.append((file_name, data))

        if not candidates:
            QMessageBox.information(self, lit("no_setups", "chapter"),
                                    lit("no_setups_fmt", "chapter").format(mode=mode))
            return

        dialog = QDialog(self)
        dialog.setWindowTitle(lit("select_setup", "chapter").format(mode=mode.title()))
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(16, 16, 16, 16)

        list_widget = QListWidget()
        set_standard_stylesheet(list_widget)
        for _, data in candidates:
            list_widget.addItem(data.get("name", ""))
        layout.addWidget(list_widget)

        button_box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        layout.addWidget(button_box)

        def accept():
            selected_items = list_widget.selectedItems()
            if not selected_items:
                QMessageBox.warning(dialog, lit("none_selected", "chapter"), lit("none_selected_msg", "chapter"))
                return
            dialog.done(list_widget.row(selected_items[0]) + 1)

        button_box.accepted.connect(accept)
        button_box.rejected.connect(dialog.reject)

        result = dialog.exec()
        if result == QDialog.Rejected or result == 0:
            return

        selected_file, data = candidates[result - 1]
        data[mode] = {
            "chapter": self.current_chapter,
            "sentence": self.current_sentence,
            "description": "",
        }
        save_note(selected_file.replace(".json", ""), data)

        from ui.notes_window import NotesManagerWindow
        self.selector = NotesManagerWindow()
        self.selector.show()
        self.selector.display_note_editor(data)

    def load_notes_for_sentence(self):
        # Clear existing
        for i in reversed(range(self.related_notes_layout.count())):
            w = self.related_notes_layout.itemAt(i).widget()
            if w:
                w.deleteLater()

        if not self.current_chapter or not self.current_sentence:
            return

        related = []
        for file, data in load_notes():
            file_name = data.get("name", file.replace(".json", ""))
            if data.get("chapter") == self.current_chapter and data.get("sentence") == self.current_sentence:
                related.append((file_name, data["type"].capitalize()))
            elif (data.get("reinforced", {}).get("chapter") == self.current_chapter
                  and data.get("reinforced", {}).get("sentence") == self.current_sentence):
                related.append((file_name, "Setup Reinforcement"))
            elif (data.get("resolved", {}).get("chapter") == self.current_chapter
                  and data.get("resolved", {}).get("sentence") == self.current_sentence):
                related.append((file_name, "Setup Resolution"))

        # Check quotes
        quotes = load_chapter_quotes(self.current_chapter)
        if self.current_sentence.strip() in quotes:
            q = quotes[self.current_sentence.strip()]
            char = q.get("character", "?")
            lbl = QLabel(f"Quote attributed to: {char}")
            set_standard_stylesheet(lbl)
            remove_btn = QPushButton("Remove")
            set_standard_stylesheet(remove_btn)
            remove_btn.clicked.connect(self._remove_quote)
            row = QHBoxLayout()
            row.addWidget(lbl)
            row.addWidget(remove_btn)
            row_widget = QWidget()
            row_widget.setLayout(row)
            self.related_notes_layout.addWidget(row_widget)

        if not related:
            lbl = QLabel("No notes for this sentence.")
            set_standard_stylesheet(lbl)
            self.related_notes_layout.addWidget(lbl)
            return

        for name, type_ in related:
            btn = QPushButton(f"{type_}: [{name}]")
            set_standard_stylesheet(btn)
            btn.clicked.connect(lambda _, fn=name: self.open_note_in_manager(fn))
            self.related_notes_layout.addWidget(btn)

    def _remove_quote(self):
        if self.current_chapter and self.current_sentence:
            delete_quote(self.current_chapter, self.current_sentence.strip())
            self._apply_highlighting()
            self.load_notes_for_sentence()

    def open_note_in_manager(self, filename):
        data = load_note(filename)
        if not data:
            QMessageBox.warning(self, lit("missing_note", "chapter"), lit("missing_note_msg", "chapter"))
            return
        from ui.notes_window import NotesManagerWindow
        self.selector = NotesManagerWindow()
        self.selector.show()
        self.selector.display_note_editor(data)

    def get_notes_map(self):
        note_map = {}
        for _, data in load_notes():
            chapter = data.get("chapter")
            sentence = data.get("sentence")
            if chapter and sentence:
                note_map[f"{chapter}::{sentence}"] = data["type"]
            for key in ["reinforced", "resolved"]:
                rc = data.get(key, {}).get("chapter")
                rs = data.get(key, {}).get("sentence")
                if rc and rs:
                    note_map[f"{rc}::{rs}"] = data["type"]
        return note_map

    # -----------------------------------------------------------------------
    # Chapter save
    # -----------------------------------------------------------------------

    def save_chapter(self):
        if not self.current_chapter:
            return
        data = load_chapters()
        chapter_data = data.get(self.current_chapter, {})
        chapter_data["summary"] = self.chapter_summary.toPlainText()
        chapter_data["chapter_notes"] = self.chapter_notes.toPlainText()
        save_chapter(self.current_chapter, chapter_data)

    def load_summary(self):
        summary = load_chapters().get(self.current_chapter, {}).get("summary", "")
        self.chapter_summary.setText(summary)

    def load_chapter_notes(self):
        notes_text = load_chapters().get(self.current_chapter, {}).get("chapter_notes", "")
        self.chapter_notes.setText(notes_text)

    # -----------------------------------------------------------------------
    # Sentence splitting
    # -----------------------------------------------------------------------

    # All characters that may surround sentences but aren't content
    _QUOTE_CHARS = set('\u0022\u0027\u00AB\u00BB\u201A\u201B\u201C\u201D\u201E\u201F\u2018\u2019')
    _SENTENCE_ENDINGS = set('.!?…')
    _BOUNDARY_SKIP = set(' \n\r\t') | _QUOTE_CHARS

    def split_into_sentences(self, text):
        sentences = []
        i = 0
        while i < len(text):
            # Skip leading boundary characters
            while i < len(text) and text[i] in self._BOUNDARY_SKIP:
                i += 1
            if i >= len(text):
                break
            start_pos = i
            # Walk to a sentence-ending punctuation
            while i < len(text) and text[i] not in self._SENTENCE_ENDINGS:
                i += 1
            if i < len(text) and text[i] in self._SENTENCE_ENDINGS:
                i += 1
                _, _, sentence = self.extract_sentence(text, start_pos)
                if sentence:
                    sentences.append(sentence.strip())
        return sentences

    def extract_sentence(self, text, pos):
        # Scan backwards to find the start of this sentence
        before = pos - 1
        while before >= 0:
            if text[before] in self._SENTENCE_ENDINGS:
                # Found end of previous sentence; skip past it and any boundary chars
                idx = before + 1
                while idx < len(text) and text[idx] in self._BOUNDARY_SKIP:
                    idx += 1
                before = idx
                break
            if before == 0:
                before = 0
                break
            before -= 1
        else:
            before = 0

        # Scan forward to find the end of this sentence
        after = pos
        while after < len(text):
            if text[after] in self._SENTENCE_ENDINGS:
                after += 1
                # Include any immediately trailing closing-quotes that belong to this sentence
                while after < len(text) and text[after] in self._QUOTE_CHARS:
                    after += 1
                break
            after += 1
        else:
            after = len(text)

        sentence = text[before:after].strip()
        return before, after, sentence

    # -----------------------------------------------------------------------
    # Search bar
    # -----------------------------------------------------------------------

    def _build_search_bar(self):
        theme = get_theme()
        bar = QWidget()
        bar.setStyleSheet(f"background-color: {theme['INPUT_BG']}; border-bottom: 1px solid {theme['BORDER']};")
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(6, 4, 6, 4)
        layout.setSpacing(4)

        self.search_field = QLineEdit()
        self.search_field.setPlaceholderText(lit("search_placeholder", loc_name))
        set_standard_stylesheet(self.search_field, "line_edit")
        self.search_field.textChanged.connect(self._on_search_text_changed)
        self.search_field.returnPressed.connect(lambda: self._search_navigate(1))

        self.search_prev_btn = QPushButton("<")
        self.search_next_btn = QPushButton(">")
        for btn in (self.search_prev_btn, self.search_next_btn):
            btn.setFixedHeight(26)
            set_standard_stylesheet(btn)
        self.search_prev_btn.clicked.connect(lambda: self._search_navigate(-1))
        self.search_next_btn.clicked.connect(lambda: self._search_navigate(1))

        layout.addWidget(self.search_field)
        layout.addWidget(self.search_prev_btn)
        layout.addWidget(self.search_next_btn)
        return bar

    def _build_summary_search_bar(self):
        bar = QWidget()
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        self.summary_search_field = QLineEdit()
        self.summary_search_field.setPlaceholderText(lit("search_summary_placeholder", loc_name))
        set_standard_stylesheet(self.summary_search_field, "line_edit")
        self.summary_search_field.setFixedHeight(24)

        self.summary_search_next_btn = QPushButton(">")
        self.summary_search_next_btn.setFixedWidth(28)
        self.summary_search_next_btn.setFixedHeight(24)
        set_standard_stylesheet(self.summary_search_next_btn)
        self.summary_search_next_btn.clicked.connect(self._summary_search_next)
        self.summary_search_field.returnPressed.connect(self._summary_search_next)

        layout.addWidget(self.summary_search_field)
        layout.addWidget(self.summary_search_next_btn)
        return bar

    def _clear_search(self):
        self._search_cursors = []
        self._search_idx = -1
        if hasattr(self, "search_field"):
            self.search_field.blockSignals(True)
            self.search_field.clear()
            self.search_field.blockSignals(False)
        if hasattr(self, "chapter_text"):
            self.chapter_text.setExtraSelections([])

    def _on_search_text_changed(self, text):
        self._search_cursors = []
        self._search_idx = -1
        self.chapter_text.setExtraSelections([])
        if not text:
            return
        self._rebuild_search_highlights()

    def _search_navigate(self, direction):
        if not self._search_cursors:
            return
        n = len(self._search_cursors)
        self._search_idx = (self._search_idx + direction) % n
        self._rebuild_search_highlights()

    def _rebuild_search_highlights(self):
        text = self.search_field.text()
        if not text:
            return

        normal_fmt = QTextCharFormat()
        normal_fmt.setBackground(QColor("#ffcc00"))
        normal_fmt.setForeground(QColor("#1a1a1a"))

        active_fmt = QTextCharFormat()
        active_fmt.setBackground(QColor("#ff7700"))
        active_fmt.setForeground(QColor("#ffffff"))

        doc = self.chapter_text.document()
        cursor = QTextCursor(doc)
        selections = []
        cursors = []
        while True:
            cursor = doc.find(text, cursor)
            if cursor.isNull():
                break
            sel = QTextEdit.ExtraSelection()
            sel.cursor = QTextCursor(cursor)
            sel.format = normal_fmt
            selections.append(sel)
            cursors.append(QTextCursor(cursor))

        n = len(selections)
        self._search_cursors = cursors

        if n == 0:
            self.chapter_text.setExtraSelections([])
            return

        if self._search_idx < 0:
            self._search_idx = 0
        self._search_idx = min(self._search_idx, n - 1)

        # Highlight the active match differently
        active_sel = QTextEdit.ExtraSelection()
        active_sel.cursor = QTextCursor(cursors[self._search_idx])
        active_sel.format = active_fmt
        selections[self._search_idx] = active_sel

        self.chapter_text.setExtraSelections(selections)
        self.chapter_text.setTextCursor(cursors[self._search_idx])
        self.chapter_text.ensureCursorVisible()

    def _summary_search_next(self):
        text = self.summary_search_field.text()
        if not text:
            return
        found = self.chapter_summary.find(text)
        if not found:
            # Wrap around: move cursor to start and search again
            c = self.chapter_summary.textCursor()
            c.movePosition(QTextCursor.Start)
            self.chapter_summary.setTextCursor(c)
            self.chapter_summary.find(text)

    # -----------------------------------------------------------------------
    # Entity lookup (double-click)
    # -----------------------------------------------------------------------

    def _handle_text_dblclick(self, event):
        cursor = self.chapter_text.cursorForPosition(event.position().toPoint())
        cursor.select(QTextCursor.WordUnderCursor)
        word = cursor.selectedText().strip()
        if not word:
            return
        entities = scan_text_for_entities(word)
        if not entities:
            return
        self._show_entity_popup(word, entities)

    def _show_entity_popup(self, word, entities):
        dlg = QDialog(self)
        dlg.setWindowTitle(f'"{word}"')
        dlg.setMinimumWidth(320)
        layout = QVBoxLayout(dlg)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(6)

        for ent in entities:
            type_ = ent["type"].capitalize()
            phrase = ent["phrase"]
            data = ent.get("data", {})

            if isinstance(data, dict):
                desc = data.get("description", "") or lit("entity_not_found", loc_name)
            else:
                desc = str(data) if data else lit("entity_not_found", loc_name)

            header = QLabel(f"<b>{phrase}</b>  <span style='color:#888;font-size:11px;'>{type_}</span>")
            header.setWordWrap(True)
            set_standard_stylesheet(header)
            layout.addWidget(header)

            if desc and desc != lit("entity_not_found", loc_name):
                body = QLabel(desc[:300] + ("…" if len(desc) > 300 else ""))
                body.setWordWrap(True)
                set_standard_stylesheet(body)
                layout.addWidget(body)

        close_btn = QPushButton(lit("close"))
        set_standard_stylesheet(close_btn)
        close_btn.clicked.connect(dlg.accept)
        layout.addWidget(close_btn)

        set_standard_stylesheet(dlg, "canvas")
        dlg.exec()

    # -----------------------------------------------------------------------
    # Theme
    # -----------------------------------------------------------------------

    def apply_theme(self):
        style_window_base(self)
        self.progress_widget._apply_bar_style()

    def on_theme_changed(self, _):
        self.apply_theme()
