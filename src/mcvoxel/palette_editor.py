from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QComboBox,
    QColorDialog,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from mcvoxel.models import PaletteEntry, load_palette, save_palette
from mcvoxel.theme import apply_dark_theme


class PaletteEditorDialog(QDialog):
    def __init__(self, palette: str = "pokemon", parent=None) -> None:  # type: ignore[no-untyped-def]
        super().__init__(parent)
        apply_dark_theme()
        self.setWindowTitle("Minecraft block palette editor")
        self.resize(820, 650)
        self.saved_path: Path | None = None
        self._build_ui()
        self.set_entries(load_palette(palette))

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        explanation = QLabel(
            "Checked blocks are available to colour matching. Double-click a colour to edit it, "
            "or add your own full Minecraft block."
        )
        explanation.setWordWrap(True)
        layout.addWidget(explanation)

        filters = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search block names…")
        self.search.textChanged.connect(self._apply_filter)
        self.category = QComboBox()
        self.category.addItem("All categories")
        self.category.currentTextChanged.connect(self._apply_filter)
        filters.addWidget(QLabel("Search"))
        filters.addWidget(self.search, 1)
        filters.addWidget(QLabel("Category"))
        filters.addWidget(self.category)
        layout.addLayout(filters)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Use", "Minecraft block", "Colour", "Category"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.cellDoubleClicked.connect(self._edit_cell)
        layout.addWidget(self.table, 1)

        controls = QHBoxLayout()
        for label, callback in (
            ("Select visible", self._select_visible),
            ("Clear visible", self._clear_visible),
            ("Add block…", self._add_block),
            ("Remove selected", self._remove_selected),
        ):
            button = QPushButton(label)
            button.clicked.connect(callback)
            controls.addWidget(button)
        controls.addStretch(1)
        save_button = QPushButton("Save palette as…")
        save_button.setObjectName("generate")
        save_button.setDefault(True)
        save_button.clicked.connect(self._save)
        controls.addWidget(save_button)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        controls.addWidget(cancel)
        layout.addLayout(controls)

    def set_entries(self, entries: tuple[PaletteEntry, ...]) -> None:
        self.table.setRowCount(0)
        for entry in entries:
            self._append_entry(entry, checked=True)
        self._refresh_categories()

    def _append_entry(self, entry: PaletteEntry, *, checked: bool) -> None:
        row = self.table.rowCount()
        self.table.insertRow(row)
        use = QTableWidgetItem()
        use.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable)
        use.setCheckState(Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)
        self.table.setItem(row, 0, use)
        self.table.setItem(row, 1, QTableWidgetItem(entry.block))
        color = QTableWidgetItem(f"{entry.rgb[0]}, {entry.rgb[1]}, {entry.rgb[2]}")
        color.setData(Qt.ItemDataRole.UserRole, entry.rgb)
        color.setBackground(QColor(*entry.rgb))
        brightness = sum(entry.rgb) / 3
        color.setForeground(QColor("black") if brightness > 130 else QColor("white"))
        self.table.setItem(row, 2, color)
        self.table.setItem(row, 3, QTableWidgetItem(entry.category))

    def _refresh_categories(self) -> None:
        current = self.category.currentText()
        categories = sorted(
            {self.table.item(row, 3).text() for row in range(self.table.rowCount())}
        )
        self.category.blockSignals(True)
        self.category.clear()
        self.category.addItem("All categories")
        self.category.addItems(categories)
        self.category.setCurrentText(current if current in categories else "All categories")
        self.category.blockSignals(False)
        self._apply_filter()

    def _apply_filter(self) -> None:
        search = self.search.text().strip().lower()
        category = self.category.currentText()
        for row in range(self.table.rowCount()):
            block = self.table.item(row, 1).text().lower()
            row_category = self.table.item(row, 3).text()
            visible = (not search or search in block) and (
                category == "All categories" or category == row_category
            )
            self.table.setRowHidden(row, not visible)

    def _set_visible_checks(self, state: Qt.CheckState) -> None:
        for row in range(self.table.rowCount()):
            if not self.table.isRowHidden(row):
                self.table.item(row, 0).setCheckState(state)

    def _select_visible(self) -> None:
        self._set_visible_checks(Qt.CheckState.Checked)

    def _clear_visible(self) -> None:
        self._set_visible_checks(Qt.CheckState.Unchecked)

    def _edit_cell(self, row: int, column: int) -> None:
        if column != 2:
            return
        item = self.table.item(row, 2)
        rgb = tuple(item.data(Qt.ItemDataRole.UserRole))
        selected = QColorDialog.getColor(QColor(*rgb), self, "Select representative block colour")
        if selected.isValid():
            updated = (selected.red(), selected.green(), selected.blue())
            item.setText(f"{updated[0]}, {updated[1]}, {updated[2]}")
            item.setData(Qt.ItemDataRole.UserRole, updated)
            item.setBackground(selected)
            item.setForeground(QColor("black") if sum(updated) / 3 > 130 else QColor("white"))

    def _add_block(self) -> None:
        block, accepted = QInputDialog.getText(
            self, "Add Minecraft block", "Namespaced block ID:", text="minecraft:"
        )
        if not accepted or not block.strip():
            return
        block = block.strip()
        if ":" not in block:
            QMessageBox.warning(self, "Invalid block", "Use a block ID such as minecraft:moss_block")
            return
        color = QColorDialog.getColor(QColor(128, 128, 128), self, "Representative block colour")
        if not color.isValid():
            return
        category, accepted = QInputDialog.getText(
            self, "Block category", "Category:", text="custom"
        )
        if not accepted:
            return
        self._append_entry(
            PaletteEntry(block, (color.red(), color.green(), color.blue()), category.strip() or "custom"),
            checked=True,
        )
        self._refresh_categories()

    def _remove_selected(self) -> None:
        rows = sorted({index.row() for index in self.table.selectedIndexes()}, reverse=True)
        for row in rows:
            self.table.removeRow(row)
        self._refresh_categories()

    def selected_entries(self) -> tuple[PaletteEntry, ...]:
        entries = []
        for row in range(self.table.rowCount()):
            if self.table.item(row, 0).checkState() != Qt.CheckState.Checked:
                continue
            rgb = tuple(int(value) for value in self.table.item(row, 2).data(Qt.ItemDataRole.UserRole))
            entries.append(
                PaletteEntry(
                    self.table.item(row, 1).text().strip(),
                    rgb,
                    self.table.item(row, 3).text().strip() or "custom",
                )
            )
        return tuple(entries)

    def _save(self) -> None:
        default_directory = Path.cwd() / "config" / "palettes"
        default_directory.mkdir(parents=True, exist_ok=True)
        filename, _ = QFileDialog.getSaveFileName(
            self,
            "Save custom Minecraft palette",
            str(default_directory / "custom_palette.json"),
            "JSON palette (*.json)",
        )
        if not filename:
            return
        try:
            self.saved_path = save_palette(self.selected_entries(), filename)
        except ValueError as exc:
            QMessageBox.warning(self, "Unable to save palette", str(exc))
            return
        self.accept()
