from PySide6.QtWidgets import (
    QLineEdit, QPushButton, QFrame, QComboBox, QListWidget, QTextEdit,
    QMessageBox, QTreeWidget, QSpinBox, QColorDialog, QCheckBox, QLabel,
    QWidget, QScrollArea, QGroupBox,
)
from PySide6.QtGui import QColor, QFont, QPalette

from core.theme_manager import get_theme


def _apply_list_palette(widget, theme):
    """Force palette colours on list/tree widgets so Qt's native style can't override them."""
    p = widget.palette()
    p.setColor(QPalette.ColorRole.Text, QColor(theme['TEXT_COLOR']))
    p.setColor(QPalette.ColorRole.Base, QColor(theme['INPUT_BG']))
    p.setColor(QPalette.ColorRole.AlternateBase, QColor(theme['CANVAS_BG']))
    p.setColor(QPalette.ColorRole.Highlight, QColor(theme['BUTTON_BG_HOVER']))
    p.setColor(QPalette.ColorRole.HighlightedText, QColor(theme['TEXT_COLOR']))
    p.setColor(QPalette.ColorRole.Window, QColor(theme['INPUT_BG']))
    p.setColor(QPalette.ColorRole.WindowText, QColor(theme['TEXT_COLOR']))
    widget.setPalette(p)

# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

def _btn_style(theme, bg=None, hover=None, pressed=None, text_color=None):
    bg = bg or theme["BUTTON_BG"]
    hover = hover or theme["BUTTON_BG_HOVER"]
    pressed = pressed or theme["BUTTON_PRESS_BG"]
    tc = text_color or theme["TEXT_COLOR"]
    border = theme["BORDER"]
    return f"""
        QPushButton {{
            background-color: {bg};
            border: 1px solid {border};
            color: {tc};
            padding: 6px 14px;
            border-radius: 5px;
            font-weight: 600;
            font-size: 13px;
        }}
        QPushButton:hover {{
            background-color: {hover};
        }}
        QPushButton:pressed {{
            background-color: {pressed};
            border-color: {theme['BUTTON_PRESS_BORDER']};
        }}
        QPushButton:disabled {{
            background-color: {theme['CANVAS_BG']};
            color: {theme['MUTED']};
            border-color: {theme['BORDER']};
        }}
    """


def _input_style(theme, padding=4):
    return f"""
        background-color: {theme['INPUT_BG']};
        color: {theme['TEXT_COLOR']};
        border: 1px solid {theme['BORDER']};
        padding: {padding}px;
        border-radius: 4px;
        selection-background-color: {theme['BUTTON_BG_HOVER']};
    """


def _checkbox_style(theme):
    return f"""
        QCheckBox {{
            color: {theme['TEXT_COLOR']};
            spacing: 6px;
            font-size: 13px;
        }}
        QCheckBox::indicator {{
            width: 16px;
            height: 16px;
            border: 1px solid {theme['BORDER']};
            border-radius: 3px;
            background: {theme['INPUT_BG']};
        }}
        QCheckBox::indicator:hover {{
            border-color: {theme['ACCENT']};
        }}
        QCheckBox::indicator:checked {{
            background-color: {theme['ACCENT']};
            border-color: {theme['ACCENT']};
        }}
        QCheckBox::indicator:pressed {{
            background-color: {theme['BUTTON_PRESS_BG']};
        }}
    """


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def set_standard_stylesheet(item, style_name=None, padding=None, color=None):
    theme = get_theme()

    if isinstance(color, QColor):
        color = color.name()

    if style_name:
        match style_name:
            case "base_window":
                item.setStyleSheet(
                    f"QWidget {{ background-color: {theme['BG']}; color: {theme['TEXT_COLOR']}; }}"
                )
                return

            case "filter_panel":
                item.setStyleSheet(f"""
                    QWidget {{
                        background-color: {theme['INPUT_BG']};
                        color: {theme['TEXT_COLOR']};
                    }}
                    QLabel {{
                        color: {theme['TEXT_COLOR']};
                        font-weight: 600;
                        font-size: 12px;
                    }}
                """)
                return

            case "line_edit":
                item.setStyleSheet(f"""
                    QLineEdit {{
                        {_input_style(theme, padding or 5)}
                    }}
                """)
                return

            case "combobox":
                item.setStyleSheet(f"""
                    QComboBox {{
                        background-color: {theme['INPUT_BG']};
                        color: {theme['TEXT_COLOR']};
                        border: 1px solid {theme['BORDER']};
                        border-radius: 4px;
                        padding: {padding or 3}px 6px;
                        font-size: 13px;
                    }}
                    QComboBox::drop-down {{
                        border: none;
                        width: 20px;
                    }}
                    QComboBox QAbstractItemView {{
                        background-color: {theme['INPUT_BG']};
                        color: {theme['TEXT_COLOR']};
                        border: 1px solid {theme['BORDER']};
                        selection-background-color: {theme['BUTTON_BG_HOVER']};
                        selection-color: {theme['TEXT_COLOR']};
                        outline: 0;
                    }}
                """)
                return

            case "text_edit":
                item.setStyleSheet(f"""
                    QTextEdit {{
                        background-color: {theme['INPUT_BG']};
                        color: {theme['TEXT_COLOR']};
                        border: 1px solid {theme['BORDER']};
                        border-radius: 4px;
                        padding: 5px;
                        font-size: 13px;
                        selection-background-color: {theme['BUTTON_BG_HOVER']};
                    }}
                """)
                return

            case "canvas":
                item.setStyleSheet(
                    f"QWidget {{ background-color: {theme['CANVAS_BG']}; color: {theme['TEXT_COLOR']}; }}"
                )
                return

            case "detail_group":
                item.setStyleSheet(f"""
                    QWidget {{
                        background-color: {theme['INPUT_BG']};
                        color: {theme['TEXT_COLOR']};
                    }}
                    QLabel {{
                        color: {theme['MUTED']};
                        font-size: 11px;
                        font-weight: 600;
                        text-transform: uppercase;
                        letter-spacing: 1px;
                    }}
                """)
                return

            case "side_panel":
                item.setStyleSheet(f"""
                    QWidget {{
                        background-color: {theme['BG']};
                        color: {theme['TEXT_COLOR']};
                    }}
                """)
                return

            case "map_editor":
                item.setStyleSheet(f"""
                    QLabel {{
                        color: {theme['TEXT_COLOR']};
                        font-size: 12px;
                    }}
                    QLineEdit, QSpinBox {{
                        background-color: {theme['INPUT_BG']};
                        color: {theme['TEXT_COLOR']};
                        border: 1px solid {theme['BORDER']};
                        border-radius: 4px;
                        padding: 3px;
                        font-size: 13px;
                    }}
                    QComboBox {{
                        background-color: {theme['INPUT_BG']};
                        color: {theme['TEXT_COLOR']};
                        border: 1px solid {theme['BORDER']};
                        border-radius: 4px;
                        padding: 3px;
                        font-size: 13px;
                    }}
                    QComboBox QAbstractItemView {{
                        background-color: {theme['INPUT_BG']};
                        color: {theme['TEXT_COLOR']};
                        selection-background-color: {theme['BUTTON_BG_HOVER']};
                        selection-color: {theme['TEXT_COLOR']};
                    }}
                    {_checkbox_style(theme)}
                """)
                return

            case "colored_button":
                item.setStyleSheet(_btn_style(theme, bg=color, hover=color, pressed=color))
                return

            case "accent_button":
                item.setStyleSheet(_btn_style(
                    theme,
                    bg=theme["ACCENT"],
                    hover=theme["BUTTON_BG_HOVER"],
                    pressed=theme["BUTTON_PRESS_BG"],
                    text_color="#ffffff",
                ))
                return

            case "section_label":
                item.setStyleSheet(f"""
                    QLabel {{
                        color: {theme['MUTED']};
                        font-size: 11px;
                        font-weight: 700;
                        letter-spacing: 1px;
                        padding: 4px 0 2px 0;
                    }}
                """)
                return

            case "group_box":
                item.setStyleSheet(f"""
                    QGroupBox {{
                        background-color: {theme['INPUT_BG']};
                        border: 1px solid {theme['BORDER']};
                        border-radius: 6px;
                        margin-top: 12px;
                        padding: 8px;
                        font-weight: 600;
                        color: {theme['TEXT_COLOR']};
                    }}
                    QGroupBox::title {{
                        subcontrol-origin: margin;
                        left: 10px;
                        padding: 0 4px;
                        color: {theme['ACCENT']};
                    }}
                """)
                return

    # --- Widget-type based styling ---
    if isinstance(item, QTreeWidget):
        item.setStyleSheet(f"""
            QTreeWidget {{
                background-color: {theme['INPUT_BG']};
                color: {theme['TEXT_COLOR']};
                border: 1px solid {theme['BORDER']};
                border-radius: 4px;
                font-size: 13px;
                outline: 0;
            }}
            QTreeWidget::item {{
                color: {theme['TEXT_COLOR']};
                padding: 3px 6px;
            }}
            QTreeWidget::item:selected {{
                background-color: {theme['BUTTON_BG_HOVER']};
                color: {theme['TEXT_COLOR']};
            }}
            QTreeWidget::item:hover {{
                background-color: {theme['HIGHLIGHT']};
                color: {theme['TEXT_COLOR']};
            }}
        """)
        _apply_list_palette(item, theme)
    elif isinstance(item, QTextEdit):
        set_standard_stylesheet(item, "text_edit")
    elif isinstance(item, QLineEdit):
        set_standard_stylesheet(item, "line_edit")
    elif isinstance(item, QFrame):
        item.setStyleSheet(f"QFrame {{ color: {theme['BORDER']}; background-color: {theme['BORDER']}; }}")
    elif isinstance(item, QPushButton):
        item.setStyleSheet(_btn_style(theme))
    elif isinstance(item, QListWidget):
        item.setStyleSheet(f"""
            QListWidget {{
                background-color: {theme['INPUT_BG']};
                color: {theme['TEXT_COLOR']};
                border: 1px solid {theme['BORDER']};
                border-radius: 4px;
                font-size: 13px;
                outline: 0;
            }}
            QListWidget::item {{
                color: {theme['TEXT_COLOR']};
                padding: 4px 8px;
            }}
            QListWidget::item:selected {{
                background-color: {theme['BUTTON_BG_HOVER']};
                color: {theme['TEXT_COLOR']};
            }}
            QListWidget::item:hover {{
                background-color: {theme['HIGHLIGHT']};
                color: {theme['TEXT_COLOR']};
            }}
        """)
        _apply_list_palette(item, theme)
    elif isinstance(item, QCheckBox):
        item.setStyleSheet(_checkbox_style(theme))
    elif isinstance(item, QSpinBox):
        item.setStyleSheet(f"""
            QSpinBox {{
                background-color: {theme['INPUT_BG']};
                color: {theme['TEXT_COLOR']};
                border: 1px solid {theme['BORDER']};
                border-radius: 4px;
                padding: 3px;
                font-size: 13px;
            }}
            QSpinBox::up-button, QSpinBox::down-button {{
                width: 0;
                height: 0;
                border: none;
            }}
        """)
    elif isinstance(item, QMessageBox):
        item.setStyleSheet(f"""
            QMessageBox {{
                background-color: {theme['INPUT_BG']};
                color: {theme['TEXT_COLOR']};
            }}
            QLabel {{
                color: {theme['TEXT_COLOR']};
                font-size: 13px;
            }}
            QPushButton {{
                {_btn_style(theme)}
            }}
        """)
    elif isinstance(item, QColorDialog):
        item.setStyleSheet(f"""
            QWidget {{
                background-color: {theme['INPUT_BG']};
                color: {theme['TEXT_COLOR']};
            }}
        """)
    elif isinstance(item, QLabel):
        item.setStyleSheet(f"QLabel {{ color: {theme['TEXT_COLOR']}; font-size: 13px; }}")
    elif isinstance(item, QGroupBox):
        set_standard_stylesheet(item, "group_box")


def apply_input_border(widget):
    theme = get_theme()
    if isinstance(widget, QListWidget):
        set_standard_stylesheet(widget)
    elif isinstance(widget, QTextEdit):
        set_standard_stylesheet(widget, "text_edit")
    elif isinstance(widget, QLineEdit):
        set_standard_stylesheet(widget, "line_edit")
    else:
        widget.setStyleSheet(f"""
            background-color: {theme['INPUT_BG']};
            color: {theme['TEXT_COLOR']};
            border: 1px solid {theme['BORDER']};
            padding: 4px;
            border-radius: 4px;
        """)


def style_window_base(window):
    """Apply base window background styling."""
    theme = get_theme()
    window.setAutoFillBackground(True)
    from PySide6.QtGui import QPalette
    p = window.palette()
    p.setColor(window.backgroundRole(), QColor(theme["BG"]))
    window.setPalette(p)
    window.setStyleSheet(f"QMainWindow, QWidget {{ background-color: {theme['BG']}; color: {theme['TEXT_COLOR']}; }}")
