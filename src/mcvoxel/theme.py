"""Shared desktop styling for the converter and palette editor."""

from pathlib import Path

from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

from mcvoxel.preview_colors import PREVIEW_BACKGROUND


def apply_dark_theme() -> None:
    app = QApplication.instance()
    if app.styleSheet() == _STYLE:
        return
    app.setStyle("Fusion")
    palette = app.palette()
    for role, color in (
        (QPalette.Window, PREVIEW_BACKGROUND), (QPalette.WindowText, "#eff6e9"),
        (QPalette.Base, "#131c16"), (QPalette.AlternateBase, "#1b261e"),
        (QPalette.Text, "#eff6e9"), (QPalette.Button, "#2b3b30"),
        (QPalette.ButtonText, "#eff6e9"), (QPalette.PlaceholderText, "#b4c6b6"),
        (QPalette.Highlight, "#407638"), (QPalette.HighlightedText, "#ffffff"),
        (QPalette.ToolTipBase, "#2b3b30"), (QPalette.ToolTipText, "#eff6e9"),
    ):
        palette.setColor(role, QColor(color))
    app.setPalette(palette)
    app.setStyleSheet(_STYLE)


_ICONS = Path(__file__).parent / "data" / "icons"
_STYLE = """
QWidget { font-size: 13px; }
QWidget#workspace, QDialog, QMainWindow { background: @canvas; }
QLabel#title { font-size: 21px; font-weight: bold; }
QLabel#hint { color: #b4c6b6; }
QLabel#preview { background: @canvas; color: #b4c6b6; border-radius: 7px; }
QGroupBox, QTabWidget::pane {
    background: #1b261e; border: 1px solid #435748; border-radius: 8px;
}
QGroupBox { padding: 6px; }
QScrollArea { border: none; background: transparent; }
QScrollArea > QWidget > QWidget, QWidget#results { background: #1b261e; }
QLineEdit, QComboBox, QAbstractSpinBox, QPlainTextEdit, QTableWidget, QTreeWidget {
    background: #131c16; color: #eff6e9; border: 1px solid #435748;
    border-radius: 6px; padding: 6px 8px; selection-background-color: #407638;
    selection-color: white;
}
QLineEdit:hover, QComboBox:hover, QAbstractSpinBox:hover { border-color: #79947d; }
QLineEdit:focus, QComboBox:focus, QAbstractSpinBox:focus { border-color: #a5dd68; }
QAbstractSpinBox, QComboBox { min-height: 20px; padding-right: 38px; }
QAbstractSpinBox { padding-left: 38px; }
QAbstractSpinBox QLineEdit, QComboBox QLineEdit {
    background: transparent; padding: 0; border: none;
}
QAbstractSpinBox::up-button, QAbstractSpinBox::down-button, QComboBox::drop-down {
    subcontrol-origin: padding; subcontrol-position: center right;
    width: 32px; background: #2b3b30; border-left: 1px solid #435748;
    border-top-right-radius: 5px; border-bottom-right-radius: 5px;
}
QAbstractSpinBox::up-button, QAbstractSpinBox::down-button { height: 34px; }
QAbstractSpinBox::down-button {
    subcontrol-position: center left; border-left: none; border-right: 1px solid #435748;
    border-radius: 0; border-top-left-radius: 5px; border-bottom-left-radius: 5px;
}
QAbstractSpinBox::up-button:hover, QAbstractSpinBox::down-button:hover,
QComboBox::drop-down:hover { background: #344c38; }
QAbstractSpinBox::up-button:pressed, QAbstractSpinBox::down-button:pressed,
QComboBox::drop-down:on { background: #407638; }
QAbstractSpinBox::up-button:off, QAbstractSpinBox::down-button:off { background: #2b3b30; }
QAbstractSpinBox::up-arrow { image: url("@icons/plus.svg"); width: 16px; height: 16px; }
QAbstractSpinBox::down-arrow { image: url("@icons/minus.svg"); width: 16px; height: 16px; }
QComboBox::down-arrow { image: url("@icons/down.svg"); width: 16px; height: 16px; }
QComboBox QAbstractItemView { background: #1b261e; border: 1px solid #435748; padding: 4px; }
QComboBox QAbstractItemView::item { padding: 6px; min-height: 19px; }
QPushButton { background: #2b3b30; color: #eff6e9; padding: 7px 11px;
    border: 1px solid #435748; border-radius: 6px; font-weight: 600; }
QPushButton::menu-indicator {
    image: url("@icons/down.svg"); width: 14px; height: 14px;
    subcontrol-position: center right; right: 7px;
}
QPushButton:has-menu { padding-right: 28px; }
QMenu { background: #1b261e; color: #eff6e9; border: 1px solid #435748; padding: 4px; }
QMenu::item { padding: 8px 14px; border-radius: 4px; }
QMenu::item:selected { background: #344c38; color: #a5dd68; }
QPushButton:hover, QPushButton:focus { background: #344c38; border-color: #a5dd68; }
QPushButton:pressed { background: #407638; }
QPushButton#generate { background: #a5dd68; color: #101711; border-color: #a5dd68; padding: 10px; }
QPushButton#generate:hover { background: #c1f28a; }
QPushButton:disabled, QPushButton#generate:disabled {
    background: #2b3b30; border-color: #435748; color: #b4c6b6;
}
QTabBar::tab { padding: 9px 12px; color: #b4c6b6; border-bottom: 3px solid transparent; }
QTabBar::tab:hover { background: #344c38; color: #eff6e9; }
QTabBar::tab:selected { color: #a5dd68; background: #1b261e;
    border-bottom-color: #a5dd68; font-weight: bold;
    border-top-left-radius: 6px; border-top-right-radius: 6px; }
QProgressBar { text-align: center; background: #1b261e; color: white;
    border: 1px solid #435748; border-radius: 6px; min-height: 22px; }
QProgressBar::chunk { background: #407638; border-radius: 5px; }
QHeaderView, QHeaderView::section, QTableCornerButton::section {
    background: #2b3b30; color: #b4c6b6; border: none; padding: 4px;
}
QHeaderView { padding: 0; }
QTableWidget, QTreeWidget { padding: 3px; gridline-color: #435748; }
QAbstractItemView::indicator { width: 15px; height: 15px; border-radius: 4px;
    border: 1px solid #79947d; background: #131c16; }
QAbstractItemView::indicator:checked { background: #a5dd68; border-color: #a5dd68;
    image: url("@icons/check.svg"); }
QScrollBar:vertical { width: 11px; background: #131c16; margin: 0; }
QScrollBar:horizontal { height: 11px; background: #131c16; margin: 0; }
QScrollBar::handle { background: #516b55; border-radius: 4px; min-height: 24px; min-width: 24px; }
QScrollBar::handle:hover { background: #79947d; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; width: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
QSplitter::handle { background: @canvas; width: 7px; height: 7px; }
QSplitter::handle:hover { background: #344c38; }
""".replace("@canvas", PREVIEW_BACKGROUND).replace("@icons", _ICONS.as_posix())
