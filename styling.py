from PySide6.QtWidgets import (
    QLineEdit, QPushButton, QFrame, QComboBox, QListWidget, QTextEdit,
    QMessageBox, QTreeWidget, QSpinBox, QColorDialog, QCheckBox
)
from PySide6.QtGui import QColor, QFont

from theme_manager import get_theme

def set_standard_stylesheet(item, style_name=None, padding=None, color=None):
    theme = get_theme()

    if isinstance(color, QColor):
        color = color.name()
    
    if style_name:
        match style_name:
            case "base_window":
                item.setStyleSheet(f"background-color: {theme['BG']}; color: {theme['TEXT_COLOR']}")
                return
            case "filter_panel":
                item.setStyleSheet(f"""
                    background-color: {theme['INPUT_BG']};
                    color: {theme['TEXT_COLOR']};
                    padding: {padding or 12}px;
                """)
                return
            case "line_edit":
                item.setStyleSheet(f"""
                    QLineEdit {{
                        background-color: {theme['INPUT_BG']};
                        color: {theme['TEXT_COLOR']};
                        border: 1px solid {theme['LINE_COLOR']};
                        padding: {padding or 4}px;
                        border-radius: 4px;
                    }}
                """)
                return
            case "combobox":
                item.setStyleSheet(f"""
                    QComboBox {{
                        background-color: {theme['INPUT_BG']};
                        color: {theme['TEXT_COLOR']};
                        border: 1px solid {theme['LINE_COLOR']};
                        border-radius: 4px;
                        padding: {padding or 2}px;
                    }}
                    QComboBox QAbstractItemView {{
                        background-color: {theme['INPUT_BG']};
                        color: {theme['TEXT_COLOR']};
                        selection-background-color: {theme['BUTTON_BG_HOVER']};
                        selection-color: {theme['TEXT_COLOR']};
                    }}
                """)
                return
            case "text_edit":
                item.setStyleSheet(f"""
                    background-color: {theme['INPUT_BG']};
                    border: 1px solid {theme['LINE_COLOR']};
                    padding: 5px;
                """)
                return
            case "canvas":
                item.setStyleSheet(f"background-color: {theme['CANVAS_BG']}; color: {theme['TEXT_COLOR']}")                                   
                return
            case "detail_group":
                item.setStyleSheet(f"""
                    background-color: {theme['INPUT_BG']};
                    color: {theme['TEXT_COLOR']};
                    padding: 16px;
                    border-radius: 8px;
                """)                                   
                return
            case "side_panel":
                item.setStyleSheet(f"background-color: {theme['INPUT_BG']}; color: {theme['TEXT_COLOR']}")                                   
                return
            case "map_editor":
                item.setStyleSheet(f"""
                    QLabel {{
                        color: {theme['TEXT_COLOR']};
                    }}
                    QLineEdit, QSpinBox {{
                        background-color: {theme['INPUT_BG']};
                        color: {theme['TEXT_COLOR']};
                        border: 1px solid {theme['LINE_COLOR']};
                        border-radius: 4px;
                        padding: 2px;
                    }}
                    QComboBox {{
                        background-color: {theme['INPUT_BG']};
                        color: {theme['TEXT_COLOR']};
                        border: 1px solid {theme['LINE_COLOR']};
                        border-radius: 4px;
                        padding: 2px;
                    }}
                    QComboBox QAbstractItemView {{
                        background-color: {theme['INPUT_BG']};
                        color: {theme['TEXT_COLOR']};
                        selection-background-color: {theme['BUTTON_BG_HOVER']};
                        selection-color: {theme['TEXT_COLOR']};
                    }}
                    QCheckBox {{
                        color: {theme['TEXT_COLOR']};
                        spacing: 5px;
                    }}
                    QCheckBox::indicator {{
                        width: 18px;
                        height: 18px;
                        border: 1px solid {theme['BUTTON_PRESS_BORDER']};
                        border-radius: 3px;
                        background: {theme['CANVAS_BG']};
                    }}
                    QCheckBox::indicator:hover {{
                        border-color: {theme['BUTTON_BG']};
                    }}
                    QCheckBox::indicator:checked {{
                        background-color: {theme['BUTTON_BG']};
                        border-color: {theme['BUTTON_BG_HOVER']};
                    }}
                    QCheckBox::indicator:pressed {{
                        background-color: {theme['BUTTON_BG_HOVER']};
                    }}
                """)                                   
                return
            case "colored_button":
                item.setStyleSheet(f"""
                    QPushButton {{
                        background-color: {color or theme['BUTTON_BG']};
                        border: 1px solid {theme['TEXT_COLOR']};
                        color: {theme['TEXT_COLOR']};
                        padding: 6px 12px;
                        border-radius: 4px;
                        font-weight: bold;
                    }}
                    QPushButton:hover {{
                        background-color: {color or theme['BUTTON_BG_HOVER']};
                    }}
                    QPushButton:pressed {{
                        background-color: {color or theme['BUTTON_PRESS_BG']};
                        border-color: {theme['BUTTON_PRESS_BORDER']};
                    }}
                """)                   
                return
    
    if isinstance(item, QTreeWidget):
        item.setStyleSheet(f"background-color: {theme['INPUT_BG']}; border: 1px solid {theme['LINE_COLOR']};")
    elif isinstance(item, (QLineEdit, QTextEdit)):
        item.setStyleSheet(f"background-color: {theme['INPUT_BG']}; border: 1px solid {theme['LINE_COLOR']};")
        font = QFont()
        font.setPointSize(14)
        item.setFont(font)
    elif isinstance(item, QFrame):
        item.setStyleSheet(f"color: {theme['LINE_COLOR']};")
    elif isinstance(item, QPushButton):
        item.setStyleSheet(f"""
            QPushButton {{
                background-color: {theme['BUTTON_BG']};
                border: 1px solid {theme['TEXT_COLOR']};
                color: {theme['TEXT_COLOR']};
                padding: 6px 12px;
                border-radius: 4px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {theme['BUTTON_BG_HOVER']};
            }}
            QPushButton:pressed {{
                background-color: {theme['BUTTON_PRESS_BG']};
                border-color: {theme['BUTTON_PRESS_BORDER']};
            }}
        """)
    elif isinstance(item, QListWidget):
        item.setStyleSheet(f"""
            background-color: {theme['INPUT_BG']};
            color: {theme['TEXT_COLOR']};
            border: 1px solid {theme['TEXT_COLOR']};
            border-radius: 4px;
        """)
    elif isinstance(item, QCheckBox):
        item.setStyleSheet(f"""
            QCheckBox {{
                color: {theme['TEXT_COLOR']};
                spacing: 5px;
            }}
            QCheckBox::indicator {{
                width: 18px;
                height: 18px;
                border: 1px solid {theme['BUTTON_PRESS_BORDER']};
                border-radius: 3px;
                background: {theme['CANVAS_BG']};
            }}
            QCheckBox::indicator:hover {{
                border-color: {theme['BUTTON_BG']};
            }}
            QCheckBox::indicator:checked {{
                background-color: {theme['BUTTON_BG']};
                border-color: {theme['BUTTON_BG_HOVER']};
            }}
            QCheckBox::indicator:pressed {{
                background-color: {theme['BUTTON_BG_HOVER']};
            }}
        """)
    elif isinstance(item, QSpinBox):
        item.setStyleSheet("""
            QSpinBox::up-button, QSpinBox::down-button {
                width: 0;
                height: 0;
                border: none;
            }
        """)
    elif isinstance(item, QMessageBox):
        item.setStyleSheet(f"""
            QMessageBox {{
                background-color: {theme['INPUT_BG']};
                color: {theme['TEXT_COLOR']};
            }}
            QLabel {{
                color: {theme['TEXT_COLOR']};
            }}
            QPushButton {{
                background-color: {theme['BUTTON_BG']};
                color: {theme['TEXT_COLOR']};
                border: 1px solid {theme['LINE_COLOR']};
                padding: 4px 8px;
                border-radius: 4px;
            }}
            QPushButton:hover {{
                background-color: {theme['BUTTON_BG_HOVER']};
            }}
        """)
    elif isinstance(item, QColorDialog):
        item.setStyleSheet(f"""
            QWidget {{
                background-color: {theme['INPUT_BG']};
                color: {theme['TEXT_COLOR']};
            }}
            QLabel, QLineEdit {{
                color: {theme['TEXT_COLOR']};
            }}
        """)

def apply_input_border(widget):
    theme = get_theme()

    base_style = f"""
        background-color: {theme['INPUT_BG']};
        color: {theme['TEXT_COLOR']};
        border: 1px solid {theme['LINE_COLOR']};
        padding: 4px;
        border-radius: 4px;
    """

    if isinstance(widget, QListWidget):
        widget.setStyleSheet(base_style + " margin: 2px;")
    else:
        widget.setStyleSheet(base_style)
