from PySide6.QtWidgets import QComboBox
from PySide6.QtCore import Qt
from PySide6.QtGui import QStandardItemModel


class CheckableComboBox(QComboBox):
    def __init__(self, parent=None):
        super().__init__(parent)
        model = QStandardItemModel(self)
        self.setModel(model)

        self.view().pressed.connect(self.handle_item_pressed)
        self.setEditable(True)
        self.lineEdit().setReadOnly(True)
        self.lineEdit().setText("Select participants")

        self.model().dataChanged.connect(self.update_text)
        self.currentIndexChanged.connect(self.on_index_changed)

    def on_index_changed(self, index):
        self.update_text()

    def showPopup(self):
        super().showPopup()

    def hidePopup(self):
        super().hidePopup()
        self.update_text()

    def handle_item_pressed(self, index):
        item = self.model().itemFromIndex(index)
        if item.checkState() == Qt.Checked:
            item.setCheckState(Qt.Unchecked)
        else:
            item.setCheckState(Qt.Checked)
        self.update_text()

    def update_text(self):
        selected = []
        for i in range(self.model().rowCount()):
            item = self.model().item(i)
            if item and item.checkState() == Qt.Checked:
                selected.append(item.text())
        text = ", ".join(selected) if selected else "Select participants"
        self.blockSignals(True)
        self.lineEdit().setText(text)
        self.blockSignals(False)

    def wheelEvent(self, event):
        event.ignore()

    def selected_items(self):
        selected = []
        for i in range(self.model().rowCount()):
            item = self.model().item(i)
            if item and item.checkState() == Qt.Checked:
                selected.append(item.text())
        return selected
