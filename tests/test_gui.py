import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from mcvoxel.gui import MainWindow  # noqa: E402
from mcvoxel.palette_editor import PaletteEditorDialog  # noqa: E402


def test_main_window_accepts_a_complete_model_package() -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    model = Path("input/venusaur/scene.gltf")
    if model.is_file():
        window._set_model(model)
        assert window.convert_button.isEnabled()
        assert window.model_path.text().endswith("scene.gltf")
    assert window.preview_tabs.count() == 6
    assert window.height.value() == 40
    window.close()
    app.processEvents()


def test_palette_editor_filters_and_checks_visible_blocks() -> None:
    app = QApplication.instance() or QApplication([])
    dialog = PaletteEditorDialog("pokemon")
    assert dialog.table.rowCount() >= 50
    dialog.search.setText("prismarine")
    visible = [
        row for row in range(dialog.table.rowCount()) if not dialog.table.isRowHidden(row)
    ]
    assert visible
    dialog._clear_visible()
    assert all(
        dialog.table.item(row, 0).checkState() == Qt.CheckState.Unchecked for row in visible
    )
    assert len(dialog.selected_entries()) < dialog.table.rowCount()
    dialog.close()
    app.processEvents()
