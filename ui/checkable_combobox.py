from PySide6.QtWidgets import QStyledItemDelegate, QComboBox
from PySide6.QtCore import Qt, QEvent
from PySide6.QtGui import QStandardItemModel

class CheckableComboBox(QComboBox):
    def __init__(self, parent=None):
        super().__init__(parent)
        # Replace the model with a QStandardItemModel
        model = QStandardItemModel(self)
        self.setModel(model)
        
        self.view().pressed.connect(self.handle_item_pressed)
        self.setEditable(True)      # allows showing text
        self.lineEdit().setReadOnly(True)  # user cannot type, only see
        self.lineEdit().setText("Select participants")
        
        # Connect to update when check states change
        self.model().dataChanged.connect(self.update_text)
        
        # Block currentIndexChanged from changing the display text
        self.currentIndexChanged.connect(self.on_index_changed)
    
    def on_index_changed(self, index):
        """Intercept index changes and restore our custom text"""
        self.update_text()
    
    def showPopup(self):
        """Override to maintain text when opening dropdown"""
        super().showPopup()
    
    def hidePopup(self):
        """Override to maintain text when closing dropdown"""
        super().hidePopup()
        self.update_text()
    
    def handle_item_pressed(self, index):
        """Toggle the check state on click"""
        item = self.model().itemFromIndex(index)
        if item.checkState() == Qt.Checked:
            item.setCheckState(Qt.Unchecked)
        else:
            item.setCheckState(Qt.Checked)
        # Immediately update text
        self.update_text()
    
    def update_text(self):
        """Update the combo line edit to show all selected items"""
        selected = []
        for i in range(self.model().rowCount()):
            item = self.model().item(i)
            if item and item.checkState() == Qt.Checked:
                selected.append(item.text())
        text = ", ".join(selected) if selected else "Select participants"
        
        # Use blockSignals to prevent recursion
        self.blockSignals(True)
        self.lineEdit().setText(text)
        self.blockSignals(False)
    
    def wheelEvent(self, event):
        """Disable mouse wheel"""
        event.ignore()
    
    def selected_items(self):
        """Return a list of currently checked items"""
        selected = []
        for i in range(self.model().rowCount()):
            item = self.model().item(i)
            if item and item.checkState() == Qt.Checked:
                selected.append(item.text())
        return selected