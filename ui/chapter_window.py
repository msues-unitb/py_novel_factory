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
    load_character_names, resolve_bracket_references,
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
        self.setWindowTitle(f"Create new {note_type.capitalize()}")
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
        self.ok_button = QPushButton("OK")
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
        self.setWindowTitle("Attribute Quote to Character")
        self.setMinimumWidth(400)
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(16, 16, 16, 16)

        layout.addWidget(QLabel("Quote detected:"))
        quote_lbl = QLabel(f'"{quote_text}"')
        quote_lbl.setWordWrap(True)
        quote_lbl.setStyleSheet("font-style: italic; padding: 8px;")
        layout.addWidget(quote_lbl)

        layout.addWidget(QLabel("Spoken by:"))
        self.char_combo = QComboBox()
        self.char_combo.addItem("— Select character —")
        self.char_combo.addItems(characters)
        set_standard_stylesheet(self.char_combo, "combobox")
        layout.addWidget(self.char_combo)

        btns = QHBoxLayout()
        ok = QPushButton("Assign")
        cancel = QPushButton("Cancel")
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
        self.setWindowTitle(f"Resolve [{phrase}]")
        self.setMinimumWidth(360)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(8)

        layout.addWidget(QLabel(f"No exact match for [{phrase}]. Did you mean:"))
        self.list_widget = QListWidget()
        for type_, name in candidates:
            self.list_widget.addItem(f"{type_.capitalize()}: {name}")
        set_standard_stylesheet(self.list_widget)
        layout.addWidget(self.list_widget)

        btns = QHBoxLayout()
        ok = QPushButton("Use Selected")
        skip = QPushButton("Skip")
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

        title = QLabel("PROGRESS")
        set_standard_stylesheet(title, "section_label")
        layout.addWidget(title)

        # 1. Todos
        self.todo_bar = QProgressBar()
        self.todo_bar.setTextVisible(True)
        self.todo_bar.setFormat("Todos: %p%")
        self.todo_bar.setFixedHeight(18)
        layout.addWidget(QLabel("Tasks"))
        layout.addWidget(self.todo_bar)

        # 2. Spell check
        self.spell_bar = QProgressBar()
        self.spell_bar.setTextVisible(True)
        self.spell_bar.setFormat("Spell checked: %p%")
        self.spell_bar.setFixedHeight(18)
        layout.addWidget(QLabel("Spell Check"))
        layout.addWidget(self.spell_bar)

        # 3. First draft
        draft_row = QHBoxLayout()
        draft_row.addWidget(QLabel("First Draft:"))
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
        final_row.addWidget(QLabel("Finalized:"))
        self.final_slider = QSlider(Qt.Horizontal)
        self.final_slider.setRange(0, 100)
        self.final_slider.setTickInterval(10)
        self.final_label = QLabel("0%")
        self.final_label.setMinimumWidth(36)
        self.final_slider.valueChanged.connect(lambda v: self.final_label.setText(f"{v}%"))
        final_row.addWidget(self.final_slider)
        final_row.addWidget(self.final_label)
        layout.addLayout(final_row)

        self.save_progress_btn = QPushButton("Save Progress")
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
            self.todo_bar.setFormat(f"Todos: {done}/{total} ({int(done/total*100)}%)")
        else:
            self.todo_bar.setMaximum(1)
            self.todo_bar.setValue(0)
            self.todo_bar.setFormat("Todos: none")

        # Auto-compute spell check progress
        if all_sentences:
            checked = set(data.get("spell_checked_sentences", []))
            total_s = len([s for s in all_sentences if s.strip()])
            done_s = len([s for s in all_sentences if s.strip() and s.strip() in checked])
            self.spell_bar.setMaximum(max(total_s, 1))
            self.spell_bar.setValue(done_s)
            pct = int(done_s / total_s * 100) if total_s else 0
            self.spell_bar.setFormat(f"Spell checked: {pct}%")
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

        self.init_ui()
        self.apply_theme()
        connect_theme_changed(self.on_theme_changed)

    def eventFilter(self, obj, event):
        if obj == self.chapter_text.viewport():
            if event.type() == QEvent.Type.MouseButtonRelease:
                self.handle_text_click(event)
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

        # --- Middle: chapter text ---
        self.chapter_text = QTextEdit()
        self.chapter_text.setReadOnly(True)
        self.chapter_text.viewport().installEventFilter(self)
        set_standard_stylesheet(self.chapter_text, "text_edit")
        self.chapter_text.setFont(QFont("Georgia", 13))
        splitter.addWidget(self.chapter_text)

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

        self.add_note = QPushButton("Note")
        self.add_todo = QPushButton("ToDo")
        self.add_setup = QPushButton("Setup")
        self.reinforce_setup = QPushButton("Reinforce")
        self.resolve_setup = QPushButton("Resolve")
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
        rn_lbl = QLabel("LINKED NOTES")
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
        summary_lbl = QLabel("CHAPTER SUMMARY")
        set_standard_stylesheet(summary_lbl, "section_label")
        right_layout.addWidget(summary_lbl)
        self.chapter_summary = QTextEdit()
        self.chapter_summary.setPlaceholderText("Chapter summary...")
        self.chapter_summary.setFixedHeight(100)
        set_standard_stylesheet(self.chapter_summary, "text_edit")
        right_layout.addWidget(self.chapter_summary)

        notes_lbl = QLabel("CHAPTER NOTES")
        set_standard_stylesheet(notes_lbl, "section_label")
        right_layout.addWidget(notes_lbl)
        self.chapter_notes = QTextEdit()
        self.chapter_notes.setPlaceholderText("Chapter notes...")
        self.chapter_notes.setFixedHeight(80)
        set_standard_stylesheet(self.chapter_notes, "text_edit")
        right_layout.addWidget(self.chapter_notes)

        self.word_count_label = QLabel("Words: 0")
        set_standard_stylesheet(self.word_count_label)
        right_layout.addWidget(self.word_count_label)

        # --- Bracket reference resolver ---
        self.resolve_refs_btn = QPushButton(lit("resolve_refs", loc_name))
        set_standard_stylesheet(self.resolve_refs_btn)
        self.resolve_refs_btn.setToolTip("Scan chapter notes for [Term] references and resolve them")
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

        sc_lbl = QLabel("AUTO SPELL CHECK")
        set_standard_stylesheet(sc_lbl, "section_label")
        right_layout.addWidget(sc_lbl)

        sc_btn_row = QHBoxLayout()
        self.auto_spell_btn = QPushButton("Check New Sentences")
        set_standard_stylesheet(self.auto_spell_btn)
        self.auto_spell_btn.setToolTip(
            "Send unchecked sentences to LanguageTool API and cache results"
        )
        self.auto_spell_btn.clicked.connect(self.run_auto_spell_check)
        self.spell_abort_btn = QPushButton("Stop")
        set_standard_stylesheet(self.spell_abort_btn)
        self.spell_abort_btn.setEnabled(False)
        self.spell_abort_btn.clicked.connect(self.abort_spell_check)
        sc_btn_row.addWidget(self.auto_spell_btn)
        sc_btn_row.addWidget(self.spell_abort_btn)
        right_layout.addLayout(sc_btn_row)

        self.spell_status_lbl = QLabel("")
        set_standard_stylesheet(self.spell_status_lbl)
        right_layout.addWidget(self.spell_status_lbl)

        sc_errors_lbl = QLabel("ERRORS FOUND")
        set_standard_stylesheet(sc_errors_lbl, "section_label")
        right_layout.addWidget(sc_errors_lbl)

        self.spell_errors_list = QListWidget()
        self.spell_errors_list.setFixedHeight(120)
        set_standard_stylesheet(self.spell_errors_list)
        self.spell_errors_list.itemClicked.connect(self._on_spell_error_clicked)
        right_layout.addWidget(self.spell_errors_list)

        sep2 = QFrame()
        sep2.setFrameShape(QFrame.HLine)
        set_standard_stylesheet(sep2)
        right_layout.addWidget(sep2)

        save_row = QHBoxLayout()
        self.save_chapter_button = QPushButton("Save Chapter")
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
        self.reset_sentence_pane()

        act_data = load_act(act_name)
        act_chapters = [c for c in self.chapter_data if c["act"] == act_name]

        # Build act summary text for the middle panel
        lines = [f"ACT: {act_name}", "=" * 60, ""]
        lines.append("Chapters in this act:")
        for i, ch in enumerate(act_chapters, 1):
            wc = word_count(ch.get("text", ""))
            lines.append(f"  {i}. {ch['title']}  [{wc} words]")
        self.chapter_text.setText("\n".join(lines))
        self.word_count_label.setText(f"Chapters: {len(act_chapters)}")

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
        self.save_chapter_button.setText("Save Act")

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

        text = extract_full_text(CHAPTER_ODT_PATH, chapter_title)
        self.chapter_text.setText(text)
        self._all_sentences = self.split_into_sentences(text)

        self.word_count_label.setText(f"Words: {word_count(text)}")
        self.load_summary()
        self.load_chapter_notes()
        self.reset_sentence_pane()
        self._apply_highlighting()
        self.progress_widget.load_for_chapter(chapter_title, self._all_sentences)
        self._populate_spell_errors_from_cache()
        from core.spell_checker import unchecked_sentences
        n_unchecked = len(unchecked_sentences(self._all_sentences))
        if n_unchecked:
            self.spell_status_lbl.setText(f"{n_unchecked} sentence(s) not yet checked.")
        else:
            self.spell_status_lbl.setText("All sentences cached.")

        # Restore save button for chapter
        try:
            self.save_chapter_button.clicked.disconnect()
        except Exception:
            pass
        self.save_chapter_button.clicked.connect(self.save_chapter)
        self.save_chapter_button.setText("Save Chapter")

    def _apply_highlighting(self):
        doc = self.chapter_text.document()
        full_text = self.chapter_text.toPlainText()
        timeline = load_timeline(chapter=self.current_chapter).get("direct", {})
        notes_map = self.get_notes_map()
        quotes_map = load_chapter_quotes(self.current_chapter)
        progress_data = load_chapter_progress(self.current_chapter)
        spell_checked = set(progress_data.get("spell_checked_sentences", []))

        cursor = QTextCursor(doc)
        for sentence in self._all_sentences:
            if not sentence.strip():
                continue
            pos = full_text.find(sentence)
            if pos < 0:
                continue
            cursor.setPosition(pos)
            cursor.setPosition(pos + len(sentence), QTextCursor.KeepAnchor)

            key = f"{self.current_chapter}::{sentence}"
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
            elif sentence.strip() in spell_checked:
                highlight_sentence(cursor, "#d4edda")  # Light green for spell checked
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
            QMessageBox.warning(self, "Invalid Date", "Must be [-]yyy-s-dd[.t]")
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
            QMessageBox.information(self, "No Chapter", "Open a chapter first.")
            return
        from core.spell_checker import unchecked_sentences
        todo = unchecked_sentences(self._all_sentences)
        if not todo:
            self.spell_status_lbl.setText("All sentences already checked (cached).")
            self._populate_spell_errors_from_cache()
            return

        self.auto_spell_btn.setEnabled(False)
        self.spell_abort_btn.setEnabled(True)
        self.spell_errors_list.clear()
        self.spell_status_lbl.setText(f"Checking 0 / {len(todo)}…")

        self._spell_worker = SpellCheckWorker(self._all_sentences, self._lt_language(), self)
        self._spell_worker.progress.connect(self._on_spell_progress)
        self._spell_worker.result_ready.connect(self._on_spell_result)
        self._spell_worker.finished_all.connect(self._on_spell_finished)
        self._spell_worker.start()

    def abort_spell_check(self):
        if self._spell_worker:
            self._spell_worker.abort()

    def _on_spell_progress(self, done, total, sentence):
        self.spell_status_lbl.setText(f"Checking {done} / {total}…")

    def _on_spell_result(self, sentence, errors):
        for err in errors:
            short = err.get("short") or err.get("message", "")
            reps = ", ".join(err.get("replacements", [])[:3])
            text = f"{sentence[:40]}… — {short}"
            if reps:
                text += f"  [{reps}]"
            item = QListWidgetItem(text)
            item.setData(Qt.UserRole, {"sentence": sentence, "error": err})
            item.setToolTip(err.get("message", ""))
            self.spell_errors_list.addItem(item)

    def _on_spell_finished(self, total_checked, total_errors):
        self.auto_spell_btn.setEnabled(True)
        self.spell_abort_btn.setEnabled(False)
        if total_checked == 0:
            self.spell_status_lbl.setText("All sentences already cached.")
        else:
            self.spell_status_lbl.setText(
                f"Done. {total_checked} new sentences checked, {total_errors} error(s) found."
            )
        self._spell_worker = None
        # Refresh highlighting — sentences with no errors can be auto-marked
        self._auto_mark_clean_sentences()
        self._apply_highlighting()
        self.progress_widget.load_for_chapter(self.current_chapter, self._all_sentences)

    def _auto_mark_clean_sentences(self):
        """Mark sentences with zero LanguageTool errors as spell-checked."""
        from core.spell_checker import get_cached_result
        for sentence in self._all_sentences:
            entry = get_cached_result(sentence.strip())
            if entry and entry.get("clean"):
                # Only mark if not already toggled off manually
                progress = load_chapter_progress(self.current_chapter)
                if sentence.strip() not in progress.get("spell_checked_sentences", []):
                    toggle_sentence_spell_checked(self.current_chapter, sentence.strip())

    def _populate_spell_errors_from_cache(self):
        """Fill the errors list from already-cached results for the current chapter."""
        from core.spell_checker import get_cached_result
        self.spell_errors_list.clear()
        for sentence in self._all_sentences:
            entry = get_cached_result(sentence.strip())
            if entry and entry.get("errors"):
                for err in entry["errors"]:
                    short = err.get("short") or err.get("message", "")
                    reps = ", ".join(err.get("replacements", [])[:3])
                    text = f"{sentence.strip()[:40]}… — {short}"
                    if reps:
                        text += f"  [{reps}]"
                    item = QListWidgetItem(text)
                    item.setData(Qt.UserRole, {"sentence": sentence.strip(), "error": err})
                    item.setToolTip(err.get("message", ""))
                    self.spell_errors_list.addItem(item)

    def _on_spell_error_clicked(self, item):
        """Jump to the sentence in the text that has the error."""
        data = item.data(Qt.UserRole)
        if not data:
            return
        sentence = data["sentence"]
        text = self.chapter_text.toPlainText()
        pos = text.find(sentence)
        if pos < 0:
            return
        cursor = self.chapter_text.textCursor()
        cursor.setPosition(pos)
        cursor.setPosition(pos + len(sentence), QTextCursor.KeepAnchor)
        self.chapter_text.setTextCursor(cursor)
        self.chapter_text.ensureCursorVisible()

    # -----------------------------------------------------------------------
    # Quote attribution
    # -----------------------------------------------------------------------

    def assign_quote(self):
        if not self.current_sentence or not self.current_chapter:
            QMessageBox.warning(self, "No Sentence", "Select a sentence first.")
            return

        # Look for quoted text in the sentence
        matches = re.findall(r'["""„]([^"""„]+)["""„]', self.current_sentence)
        if not matches:
            QMessageBox.information(self, "No Quote Found",
                                    "No quoted text (\"...\") detected in the selected sentence.")
            return

        # Use the first/longest match
        quote_text = max(matches, key=len)
        characters = load_character_names()
        if not characters:
            QMessageBox.information(self, "No Characters", "No characters defined yet.")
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
        # Scan chapter notes and summary for any known entity names
        text_to_scan = (
            self.chapter_notes.toPlainText() + "\n" + self.chapter_summary.toPlainText()
        )
        refs = resolve_bracket_references(text_to_scan)
        if not refs:
            QMessageBox.information(self, "No Entities Found",
                                    "No known characters, locations, events or glossary terms "
                                    "were found in the chapter notes/summary.")
            return

        lines = [f"{r['type'].capitalize()}: {r['phrase']}" for r in refs]
        QMessageBox.information(self, "Entities in Notes",
                                "Recognised entities:\n" + "\n".join(lines))

    # -----------------------------------------------------------------------
    # Notes
    # -----------------------------------------------------------------------

    def create_note(self, note_type):
        if not self.current_sentence or not self.current_sentence.strip():
            QMessageBox.warning(self, "No Sentence", "Select a sentence first.")
            return

        dialog = NewNoteDialog(note_type, self)
        if dialog.exec() == QDialog.Accepted:
            name = dialog.get_name()
            if not name:
                QMessageBox.warning(self, "Invalid Name", "Name cannot be empty.")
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
            QMessageBox.warning(self, "No Sentence", "Select a sentence first.")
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
            QMessageBox.warning(self, "No Sentence", "Select a sentence first.")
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
            QMessageBox.information(self, "No Eligible Setups", f"No setup found that can be {mode}.")
            return

        dialog = QDialog(self)
        dialog.setWindowTitle(f"Select Setup to {mode.title()}")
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
                QMessageBox.warning(dialog, "None selected", "Select a setup.")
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
            QMessageBox.warning(self, "Missing Note", "Note file not found.")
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
    # Theme
    # -----------------------------------------------------------------------

    def apply_theme(self):
        style_window_base(self)
        self.progress_widget._apply_bar_style()

    def on_theme_changed(self, _):
        self.apply_theme()
