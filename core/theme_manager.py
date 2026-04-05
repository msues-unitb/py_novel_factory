from PySide6.QtCore import QObject, Signal
import core.config as config


class ThemeManager(QObject):
    theme_changed = Signal(str)

    def __init__(self):
        super().__init__()
        self.current_theme = config.DEFAULT_THEME

    def get_theme(self):
        return config.THEMES[self.current_theme]

    def set_theme(self, theme_name):
        if theme_name in config.THEMES and theme_name != self.current_theme:
            self.current_theme = theme_name
            self.theme_changed.emit(theme_name)


# Singleton instance
theme_manager = ThemeManager()


def get_theme():
    return theme_manager.get_theme()


def set_theme(name):
    theme_manager.set_theme(name)


def connect_theme_changed(slot):
    theme_manager.theme_changed.connect(slot)
