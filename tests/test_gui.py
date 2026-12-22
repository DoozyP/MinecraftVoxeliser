import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from mcvoxel.gui import MainWindow  # noqa: E402
from mcvoxel.palette_editor import PaletteEditorDialog  # noqa: E402


def test_main_window_accepts_a_complete_model_package() -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    assert not window.convert_button.isEnabled()
    window._set_model(Path("examples/missing.obj"))
    assert not window.convert_button.isEnabled()
    window._accept_dropped_path(Path("examples/cube.obj"))
    assert window.convert_button.isEnabled()
    assert window.model_path.text().endswith("cube.obj")
    assert window.preview_tabs.currentWidget() is window.pose_preview_label
    window.output_path.clear()
    assert not window.convert_button.isEnabled()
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


def test_export_results_reset_when_switching_models(tmp_path: Path) -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    window._set_model(Path("examples/cube.obj"))
    (tmp_path / "materials.json").write_text('{"minecraft:stone": 12}', encoding="utf-8")
    window._conversion_succeeded(str(tmp_path))
    window.output_path.setText("next-export")
    assert window.completed_output == tmp_path.resolve()
    assert window.open_output_button.isEnabled()
    assert window.material_table.rowCount() == 1
    window.material_table.selectRow(0)
    assert all(button.isEnabled() for button in window.material_actions)
    window._set_model(tmp_path / "missing.obj")
    assert not window.open_output_button.isEnabled()
    assert not window.convert_button.isEnabled()
    assert window.material_table.rowCount() == 0
    assert window.completed_output is None
    window.close()
    app.processEvents()


def test_dark_theme_controls_respond_across_button_height() -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    window.show()
    app.processEvents()
    assert app.palette().window().color().lightness() < 100
    for page, field in [(0, window.height), (2, window.bone_rotations["x"])]:
        window.settings.setCurrentIndex(page)
        app.processEvents()
        initial = field.value()
        QTest.mouseClick(field, Qt.LeftButton, pos=QPoint(field.width() - 16, 5))
        assert field.value() == initial + field.singleStep()
        QTest.mouseClick(field, Qt.LeftButton, pos=QPoint(16, field.height() - 5))
        assert field.value() == initial
    window.settings.setCurrentIndex(0)
    combo = window.rotations["x"]
    QTest.mouseClick(combo, Qt.LeftButton, pos=QPoint(combo.width() - 16, combo.height() // 2))
    assert combo.view().isVisible()
    combo.hidePopup()
    window.close()
    app.processEvents()


def test_feedback_actions_match_readme_and_github_forms(monkeypatch) -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    window._set_model(Path("examples/cube.obj"))
    opened = []
    monkeypatch.setattr(
        "mcvoxel.gui.QDesktopServices.openUrl", lambda url: opened.append(url.toString()) or True
    )
    readme = Path("README.md").read_text(encoding="utf-8")
    actions = window.feedback_button.menu().actions()
    assert len(actions) == 4
    for action, key in zip(actions, ("bug", "feature", "conversion", "help"), strict=True):
        action.trigger()
        url = f"https://github.com/DoozyP/MinecraftVoxeliser/issues/new?template={key}.yml"
        assert opened.pop() == url
        assert f"[![{action.text()}](docs/feedback/{key}.svg)]({url})" in readme
        assert Path(f"docs/feedback/{key}.svg").is_file()
        assert Path(f".github/ISSUE_TEMPLATE/{key}.yml").is_file()
    window.close()
    app.processEvents()


def test_feedback_shows_link_if_browser_cannot_open(monkeypatch) -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    warnings = []
    monkeypatch.setattr("mcvoxel.gui.QDesktopServices.openUrl", lambda url: False)
    monkeypatch.setattr(
        "mcvoxel.gui.QMessageBox.warning", lambda parent, title, text: warnings.append(text)
    )
    window.feedback_button.menu().actions()[0].trigger()
    assert "https://github.com/DoozyP/MinecraftVoxeliser/issues/new?template=bug.yml" in warnings[0]
    window.close()
    app.processEvents()
