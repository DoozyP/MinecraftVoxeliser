from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

from PySide6.QtCore import QPoint, QThread, QTimer, Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QDragEnterEvent, QDropEvent, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QSplitter,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from mcvoxel.cli import DEFAULT_DATA_VERSION, convert
from mcvoxel.importers.validation import discover_models, validate_model_files
from mcvoxel.importers.model_loader import inspect_rig
from mcvoxel.models import PosePreset, load_palette, load_pose, save_pose
from mcvoxel.palette_editor import PaletteEditorDialog
from mcvoxel.pose_preview import arcball_vector, camera_rotation, render_pose_preview, rotation_between
from mcvoxel.progress import format_duration
from mcvoxel.theme import apply_dark_theme

PREVIEWS = (
    ("Front", "preview_front.png"),
    ("Back", "preview_back.png"),
    ("Left", "preview_left.png"),
    ("Right", "preview_right.png"),
    ("Isometric", "preview_iso.png"),
)


class _SignalLogHandler(logging.Handler):
    def __init__(self, signal: Signal) -> None:
        super().__init__()
        self.signal = signal

    def emit(self, record: logging.LogRecord) -> None:
        self.signal.emit(self.format(record))


class ConversionWorker(QThread):
    message = Signal(str)
    succeeded = Signal(str)
    failed = Signal(str)
    progress_changed = Signal(int, str)

    def __init__(self, settings: dict[str, object]) -> None:
        super().__init__()
        self.settings = settings

    def run(self) -> None:
        logger = logging.getLogger("mcvoxel")
        handler = _SignalLogHandler(self.message)
        handler.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        try:
            convert(
                **self.settings,
                progress_callback=lambda percent, eta, _detail: self.progress_changed.emit(
                    percent, f"ETA {format_duration(eta)}"
                ),
            )
        except Exception as exc:  # GUI boundary: report importer/library failures cleanly.
            self.failed.emit(f"{type(exc).__name__}: {exc}")
        else:
            self.succeeded.emit(str(self.settings["output_dir"]))
        finally:
            logger.removeHandler(handler)


class PosePreviewWorker(QThread):
    succeeded = Signal(object)
    failed = Signal(str)

    def __init__(
        self,
        model: Path,
        rotations: dict[str, tuple[float, float, float]],
        hidden_bones: tuple[str, ...],
    ) -> None:
        super().__init__()
        self.model = model
        self.rotations = rotations
        self.hidden_bones = hidden_bones

    def run(self) -> None:
        try:
            from mcvoxel.importers.model_loader import load_model

            self.succeeded.emit(load_model(self.model, self.rotations, self.hidden_bones))
        except Exception as exc:
            self.failed.emit(f"{type(exc).__name__}: {exc}")


class PreviewLabel(QLabel):
    def __init__(self) -> None:
        super().__init__("Drop a model here or use Browse")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumSize(270, 160)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.setWordWrap(True)
        self.setObjectName("preview")
        self._source: Path | None = None
        self._pixmap: QPixmap | None = None

    def set_image(self, path: Path) -> None:
        self._source = path
        self._pixmap = None
        self._refresh()

    def set_preview_pixmap(self, pixmap: QPixmap) -> None:
        self._source = None
        self._pixmap = pixmap
        self._refresh()

    def clear_image(self) -> None:
        self._source = None
        self._pixmap = None
        self.clear()
        self.setText("Generate a preview to inspect the voxel build")

    def resizeEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        super().resizeEvent(event)
        self._refresh()

    def _refresh(self) -> None:
        if self._source and self._source.is_file():
            pixmap = QPixmap(str(self._source))
        elif self._pixmap is not None:
            pixmap = self._pixmap
        else:
            return
        self.setPixmap(
            pixmap.scaled(
                self.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )


class InteractivePosePreview(PreviewLabel):
    def __init__(self) -> None:
        super().__init__()
        self.mesh = None
        self.view_rotation = camera_rotation()
        self.zoom = 1.0
        self.pan_x = 0.0
        self.pan_y = 0.0
        self._drag_position: QPoint | None = None
        self._drag_button = Qt.MouseButton.NoButton
        self._arcball_start = None
        self._rotation_start = None
        self.setText("Select a model to see its live pose")
        self.setToolTip(
            "Left-drag: grab and rotate   Mouse wheel: zoom   Right-drag: pan   Double-click: reset"
        )

    def set_mesh(self, mesh) -> None:  # type: ignore[no-untyped-def]
        self.mesh = mesh
        self._render_camera()

    def _render_camera(self) -> None:
        if self.mesh is None:
            return
        image = render_pose_preview(
            self.mesh,
            max(self.width(), 320),
            max(self.height(), 240),
            zoom=self.zoom,
            pan_x=self.pan_x,
            pan_y=self.pan_y,
            view_rotation=self.view_rotation,
        )
        self.set_preview_pixmap(QPixmap.fromImage(image))

    def mousePressEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        if event.button() in (Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton):
            self._drag_position = event.position().toPoint()
            self._drag_button = event.button()
            if event.button() == Qt.MouseButton.LeftButton:
                self._arcball_start = arcball_vector(
                    event.position().x(), event.position().y(), self.width(), self.height(), self.pan_x, self.pan_y
                )
                self._rotation_start = self.view_rotation.copy()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        if self._drag_position is None:
            super().mouseMoveEvent(event)
            return
        position = event.position().toPoint()
        delta = position - self._drag_position
        self._drag_position = position
        if self._drag_button == Qt.MouseButton.LeftButton:
            current = arcball_vector(
                event.position().x(), event.position().y(), self.width(), self.height(), self.pan_x, self.pan_y
            )
            if self._arcball_start is not None and self._rotation_start is not None:
                self.view_rotation = rotation_between(self._arcball_start, current) @ self._rotation_start
        elif self._drag_button == Qt.MouseButton.RightButton:
            self.pan_x += delta.x()
            self.pan_y += delta.y()
        self._render_camera()
        event.accept()

    def mouseReleaseEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        self._drag_position = None
        self._drag_button = Qt.MouseButton.NoButton
        self._arcball_start = None
        self._rotation_start = None
        event.accept()

    def wheelEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        steps = event.angleDelta().y() / 120.0
        self.zoom = max(0.2, min(5.0, self.zoom * (1.12**steps)))
        self._render_camera()
        event.accept()

    def mouseDoubleClickEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        self.view_rotation = camera_rotation()
        self.zoom = 1.0
        self.pan_x = self.pan_y = 0.0
        self._render_camera()
        event.accept()

    def resizeEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        super().resizeEvent(event)
        if self.mesh is not None:
            self._render_camera()


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        apply_dark_theme()
        self.setWindowTitle("Minecraft 3D Model Voxeliser")
        self.resize(1160, 750)
        self.model_ready = False
        self.completed_output: Path | None = None
        self.setAcceptDrops(True)
        self.worker: ConversionWorker | None = None
        self.preview_labels: dict[str, PreviewLabel] = {}
        self.pose_rotations: dict[str, tuple[float, float, float]] = {}
        self.hidden_bones: set[str] = set()
        self._pose_updating = False
        self._bone_visibility_updating = False
        self.pose_preview_worker: PosePreviewWorker | None = None
        self._pose_preview_pending = False
        self.pose_preview_timer = QTimer(self)
        self.pose_preview_timer.setSingleShot(True)
        self.pose_preview_timer.setInterval(300)
        self.pose_preview_timer.timeout.connect(self._start_pose_preview)
        self._build_ui()

    def _build_ui(self) -> None:
        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)

        root.setObjectName("workspace")
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(10)
        header = QHBoxLayout()
        title = QLabel("Minecraft Voxeliser")
        title.setObjectName("title")
        header.addWidget(title)
        header.addStretch()
        self.summary = QLabel("Drop a model or folder to start")
        header.addWidget(self.summary)
        header.addSpacing(8)
        self.feedback_button = QPushButton("Help && feedback")
        self.feedback_button.setToolTip("Open a public issue form on GitHub in your browser")
        menu = QMenu(self.feedback_button)
        for label, filename in (
            ("Report a bug", "bug.yml"),
            ("Request a feature", "feature.yml"),
            ("Report a conversion issue", "conversion.yml"),
            ("Get help", "help.yml"),
        ):
            action = menu.addAction(label)
            action.setData(filename)
        menu.triggered.connect(lambda action: self._open_issue_form(action.data()))
        self.feedback_button.setMenu(menu)
        header.addWidget(self.feedback_button)
        layout.addLayout(header)
        self.inputs = input_group = QGroupBox()
        input_layout = QGridLayout(input_group)
        self.model_path = QLineEdit()
        self.model_path.textEdited.connect(self._model_edited)
        self.model_path.editingFinished.connect(self._apply_model_path)
        self.model_path.setAcceptDrops(False)
        self.model_path.setPlaceholderText("Drop a .glb, .gltf, .obj, .stl, or a model folder")
        browse_model = QPushButton("Browse…")
        browse_model.clicked.connect(self._browse_model)
        self.output_path = QLineEdit()
        self.output_path.setPlaceholderText("Choose a model to set the output folder automatically")
        self.output_path.textChanged.connect(self._update_generate)
        browse_output = QPushButton("Browse…")
        browse_output.clicked.connect(self._browse_output)
        input_layout.addWidget(QLabel("Model"), 0, 0)
        input_layout.addWidget(self.model_path, 0, 1)
        input_layout.addWidget(browse_model, 0, 2)
        input_layout.addWidget(QLabel("Output"), 1, 0)
        input_layout.addWidget(self.output_path, 1, 1)
        input_layout.addWidget(browse_output, 1, 2)
        self.validation_label = QLabel("Supported formats  •  GLB, glTF, OBJ and STL")
        self.validation_label.setTextFormat(Qt.TextFormat.PlainText)
        self.validation_label.setWordWrap(True)
        input_layout.addWidget(self.validation_label, 2, 1, 1, 2)
        layout.addWidget(input_group)

        workspace = QSplitter(Qt.Orientation.Horizontal)
        workspace.setChildrenCollapsible(False)
        self.settings = QTabWidget()
        workspace.addWidget(self.settings)
        geometry_group = QWidget()
        geometry_form = QFormLayout(geometry_group)
        self.height = QSpinBox()
        self.height.setRange(1, 256)
        self.height.setValue(40)
        self.height.setSuffix(" blocks")
        geometry_form.addRow("Height", self.height)
        self.voxel_mode = QComboBox()
        self.voxel_mode.addItem("Solid (filled)", "solid")
        self.voxel_mode.addItem("Shell (preserve gaps)", "shell")
        self.voxel_mode.addItem("Repair then fill", "repair")
        geometry_form.addRow("Geometry mode", self.voxel_mode)
        self.alpha_threshold = QSpinBox()
        self.alpha_threshold.setRange(0, 255)
        self.alpha_threshold.setValue(16)
        self.alpha_threshold.setToolTip("Transparent texture pixels below this value reveal the surface behind them")
        geometry_form.addRow("Alpha cutoff", self.alpha_threshold)
        self.max_block_types = QSpinBox()
        self.max_block_types.setRange(0, 200)
        self.max_block_types.setSpecialValueText("Unlimited")
        self.max_block_types.setToolTip("Optionally reduce the number of different blocks in the final build")
        geometry_form.addRow("Block type limit", self.max_block_types)
        self.rotations: dict[str, QComboBox] = {}
        for axis in ("X", "Y", "Z"):
            combo = QComboBox()
            combo.setEditable(True)
            combo.addItems(["-180", "-90", "0", "90", "180"])
            combo.setCurrentText("0")
            self.rotations[axis.lower()] = combo
            geometry_form.addRow(f"Rotate {axis}", combo)
        geometry_form.addRow(self._hint(
            "Rotation is in degrees. A higher block count adds detail and increases conversion time."
        ))

        palette_group = QWidget()
        palette_form = QFormLayout(palette_group)
        self.palette = QComboBox()
        self.palette.setMinimumContentsLength(9)
        self.palette.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.palette.addItems(
            ["pokemon", "latest-no-gravity", "concrete", "wool", "terracotta"]
        )
        palette_row = QWidget()
        palette_row_layout = QHBoxLayout(palette_row)
        palette_row_layout.setContentsMargins(0, 0, 0, 0)
        palette_row_layout.addWidget(self.palette, 1)
        edit_palette = QPushButton("Edit…")
        edit_palette.clicked.connect(self._edit_palette)
        load_custom_palette = QPushButton("Load…")
        load_custom_palette.clicked.connect(self._load_custom_palette)
        palette_row_layout.addWidget(edit_palette)
        palette_row_layout.addWidget(load_custom_palette)
        self.global_exclusions = QLineEdit()
        self.global_exclusions.setPlaceholderText("minecraft:prismarine, minecraft:deepslate")
        self.material_exclusions = QLineEdit()
        self.material_exclusions.setPlaceholderText("Material_63=minecraft:prismarine")
        self.replacements = QLineEdit()
        self.replacements.setPlaceholderText("minecraft:prismarine=minecraft:green_wool")
        self.material_overrides = QLineEdit()
        self.material_overrides.setPlaceholderText("Material #37=minecraft:cyan_concrete")
        palette_form.addRow("Palette", palette_row)
        palette_form.addRow("Exclude blocks", self.global_exclusions)
        palette_form.addRow("Material rules", self.material_exclusions)
        palette_form.addRow("Replace blocks", self.replacements)
        palette_form.addRow("Force material", self.material_overrides)
        resource_pack_row = QWidget()
        resource_pack_layout = QHBoxLayout(resource_pack_row)
        resource_pack_layout.setContentsMargins(0, 0, 0, 0)
        self.resource_pack = QLineEdit()
        self.resource_pack.setPlaceholderText("Automatic or JAR / ZIP")
        browse_resource_pack = QPushButton("Browse…")
        browse_resource_pack.clicked.connect(self._browse_resource_pack)
        resource_pack_layout.addWidget(self.resource_pack, 1)
        resource_pack_layout.addWidget(browse_resource_pack)
        palette_form.addRow("Preview textures", resource_pack_row)
        palette_form.addRow(self._hint("Separate multiple block IDs or rules with commas."))
        pose_group = QWidget()
        pose_layout = QVBoxLayout(pose_group)
        pose_layout.addWidget(self._hint("Rigged GLB or glTF only. Select a bone to rotate it or uncheck it to hide it."))
        self.bone_tree = QTreeWidget()
        self.bone_tree.setHeaderLabel("Bones — select to rotate; uncheck to hide")
        self.bone_tree.setMinimumHeight(120)
        self.bone_tree.currentItemChanged.connect(self._bone_selected)
        self.bone_tree.itemChanged.connect(self._bone_visibility_changed)
        pose_layout.addWidget(self.bone_tree, 1)
        pose_controls = QFormLayout()
        self.bone_rotations: dict[str, QDoubleSpinBox] = {}
        for axis in ("x", "y", "z"):
            spin = QDoubleSpinBox()
            spin.setRange(-180.0, 180.0)
            spin.setSingleStep(5.0)
            spin.setSuffix("°")
            spin.valueChanged.connect(self._bone_rotation_changed)
            self.bone_rotations[axis] = spin
            pose_controls.addRow(f"Bone {axis.upper()}", spin)
        pose_buttons = QGridLayout()
        for text, callback in (
            ("Load pose…", self._load_pose), ("Save pose…", self._save_pose),
            ("Mirror", self._mirror_selected_bone), ("Reset bone", self._reset_selected_bone),
            ("Reset all", self._reset_pose), ("Show all", self._show_all_bones),
        ):
            button = QPushButton(text)
            button.clicked.connect(callback)
            pose_buttons.addWidget(button, *divmod(pose_buttons.count(), 2))
        pose_controls.addRow(pose_buttons)
        pose_layout.addLayout(pose_controls, 1)
        for name, panel in (("Geometry", geometry_group), ("Block palette", palette_group), ("Pose", pose_group)):
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setWidget(panel)
            self.settings.addTab(scroll, name)
        for field in (self.height, self.alpha_threshold, self.max_block_types, *self.bone_rotations.values()):
            field.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.settings.setMinimumWidth(350)
        self.settings.currentChanged.connect(self._settings_changed)

        actions = QHBoxLayout()
        self.convert_button = QPushButton("Generate preview and schematic")
        self.convert_button.setDefault(True)
        self.convert_button.setObjectName("generate")
        self.convert_button.setEnabled(False)
        self.convert_button.clicked.connect(self._start_conversion)
        self.open_output_button = QPushButton("Open output folder")
        self.open_output_button.clicked.connect(self._open_output)
        self.open_output_button.setEnabled(False)
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.eta_label = QLabel("ETA —")
        actions.addWidget(self.convert_button)
        actions.addWidget(self.open_output_button)
        actions.addWidget(self.progress, 1)
        actions.addWidget(self.eta_label)
        splitter = QSplitter(Qt.Orientation.Vertical)
        splitter.setChildrenCollapsible(False)
        self.preview_tabs = QTabWidget()
        for title, filename in PREVIEWS:
            label = PreviewLabel()
            self.preview_labels[filename] = label
            self.preview_tabs.addTab(label, title)
        self.pose_preview_label = InteractivePosePreview()
        self.preview_tabs.addTab(self.pose_preview_label, "Live pose")
        self.preview_tabs.setCurrentWidget(self.pose_preview_label)
        self.pose_preview_label.setText("Drop a model here or use Browse…")
        splitter.addWidget(self.preview_tabs)
        self.details = QTabWidget()

        results = QWidget()
        results.setObjectName("results")
        results_layout = QVBoxLayout(results)
        results_layout.setContentsMargins(6, 6, 6, 6)
        self.material_table = QTableWidget(0, 2)
        self.material_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.material_table.verticalHeader().hide()
        self.material_table.setShowGrid(False)
        self.material_table.setHorizontalHeaderLabels(["Minecraft block", "Count"])
        self.material_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.material_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        results_layout.addWidget(self.material_table, 2)
        material_actions = QHBoxLayout()
        exclude_selected = QPushButton("Exclude selected")
        exclude_selected.clicked.connect(self._exclude_selected)
        replace_selected = QPushButton("Replace selected…")
        replace_selected.clicked.connect(self._replace_selected)
        material_actions.addWidget(exclude_selected)
        material_actions.addWidget(replace_selected)
        results_layout.addLayout(material_actions)
        self.material_actions = (exclude_selected, replace_selected)
        self.material_table.itemSelectionChanged.connect(self._update_material_actions)
        self._update_material_actions()
        self.details.addTab(results, "Materials")
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.details.addTab(self.log, "Conversion log")
        splitter.addWidget(self.details)
        splitter.setSizes([360, 180])
        workspace.addWidget(splitter)
        workspace.setSizes([410, 710])
        workspace.setStretchFactor(1, 1)
        layout.addWidget(workspace, 1)
        layout.addLayout(actions)

    @staticmethod
    def _hint(text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("hint")
        label.setWordWrap(True)
        return label

    def _settings_changed(self, index: int) -> None:
        if index == 2:
            self.preview_tabs.setCurrentWidget(self.pose_preview_label)

    def _update_material_actions(self) -> None:
        for button in self.material_actions:
            button.setEnabled(bool(self.material_table.selectedItems()))

    def _update_generate(self) -> None:
        self.convert_button.setEnabled(
            bool(self.output_path.text().strip()) and self.model_ready and self.inputs.isEnabled()
        )

    def _set_busy(self, busy: bool) -> None:
        self.setAcceptDrops(not busy)
        self.inputs.setEnabled(not busy)
        self.settings.setEnabled(not busy)
        self._update_generate()

    def closeEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        if any(thread and thread.isRunning() for thread in (self.worker, self.pose_preview_worker)):
            self.statusBar().showMessage("Wait for processing to finish before closing.", 4000)
            event.ignore()
            return
        self.pose_preview_timer.stop()
        super().closeEvent(event)

    @staticmethod
    def _comma_values(value: str) -> tuple[str, ...]:
        return tuple(item.strip() for item in value.split(",") if item.strip())

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:
        local_paths = [Path(url.toLocalFile()) for url in event.mimeData().urls() if url.isLocalFile()]
        if local_paths:
            self._accept_dropped_path(local_paths[0])
            event.acceptProposedAction()

    def _accept_dropped_path(self, path: Path) -> None:
        models = discover_models(path)
        if not models:
            QMessageBox.warning(self, "No model found", "No supported model was found in that location.")
            return
        selected = models[0]
        if len(models) > 1:
            labels = [str(model.relative_to(path)) if path.is_dir() else str(model) for model in models]
            choice, accepted = QInputDialog.getItem(
                self, "Select model", "Multiple models were found:", labels, editable=False
            )
            if not accepted:
                return
            selected = models[labels.index(choice)]
        self._set_model(selected)

    def _browse_model(self) -> None:
        filename, _ = QFileDialog.getOpenFileName(
            self,
            "Select 3D model",
            str(Path.cwd() / "input"),
            "3D models (*.glb *.gltf *.obj *.stl)",
        )
        if filename:
            self._set_model(Path(filename))

    def _model_edited(self) -> None:
        self.model_ready = False
        self._update_generate()
        self.validation_label.setText("Press Enter to load the model or folder.")

    def _apply_model_path(self) -> None:
        if self.model_path.isModified() and self.model_path.text().strip():
            self.model_path.setModified(False)
            self._accept_dropped_path(Path(self.model_path.text().strip().strip('"')))

    def _set_model(self, path: Path) -> None:
        path = path.resolve()
        self.pose_preview_timer.stop()
        self._pose_preview_pending = False
        self.pose_preview_label.mesh = None
        self.pose_preview_label.clear_image()
        self.pose_preview_label.setText("Loading model…")
        self.preview_tabs.setCurrentWidget(self.pose_preview_label)
        self.completed_output = None
        self.open_output_button.setEnabled(False)
        self.material_table.setRowCount(0)
        self.log.clear()
        self.progress.setValue(0)
        self.eta_label.setText("ETA —")
        self.summary.setTextFormat(Qt.TextFormat.PlainText)
        self.summary.setText(path.name)
        self.model_path.setText(str(path))
        self.output_path.setText(str((Path.cwd() / "output" / f"{path.stem}-gui").resolve()))
        result = validate_model_files(path)
        self.model_ready = result.valid
        if result.missing:
            message = "Missing required files:\n" + "\n".join(str(item) for item in result.missing)
            self.validation_label.setToolTip(message)
            self.validation_label.setText(f"Missing {len(result.missing)} required file(s) — {result.missing[0].name}")
            self.log.setPlainText(message)
            self.details.setCurrentWidget(self.log)
            self.validation_label.setStyleSheet("color: #ff928e;")
            self.pose_preview_label.setText("Resolve missing files and reopen the model.")
        else:
            self.validation_label.setToolTip("")
            message = "Model package is ready"
            if result.warnings:
                message += " — " + "; ".join(result.warnings)
            self.validation_label.setText(message)
            self.validation_label.setStyleSheet("color: #a5dd68;")
        self._update_generate()
        for label in self.preview_labels.values():
            label.clear_image()
        self._load_rig(path)
        if self.model_ready:
            self._schedule_pose_preview()

    def _load_rig(self, path: Path) -> None:
        self.bone_tree.clear()
        self.pose_rotations.clear()
        self.hidden_bones.clear()
        try:
            rig = inspect_rig(path) if path.suffix.lower() in {".glb", ".gltf"} else None
        except Exception as exc:
            self.bone_tree.setHeaderLabel(f"Skeleton unavailable: {exc}")
            return
        if not rig:
            self.bone_tree.setHeaderLabel("This model has no movable skeleton")
            return
        self.bone_tree.setHeaderLabel(
            f"Bones ({len(rig.bones)}) — select to rotate; uncheck to hide"
        )
        self._bone_visibility_updating = True
        items = {bone.name: QTreeWidgetItem([bone.name]) for bone in rig.bones}
        for item in items.values():
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(0, Qt.CheckState.Checked)
        for bone in rig.bones:
            if bone.parent in items:
                items[bone.parent].addChild(items[bone.name])
            else:
                self.bone_tree.addTopLevelItem(items[bone.name])
        self.bone_tree.expandToDepth(1)
        self._bone_visibility_updating = False

    def _bone_visibility_changed(self, item: QTreeWidgetItem, _column: int) -> None:
        if self._bone_visibility_updating:
            return
        self._bone_visibility_updating = True
        state = item.checkState(0)

        def set_children(parent: QTreeWidgetItem) -> None:
            for index in range(parent.childCount()):
                child = parent.child(index)
                child.setCheckState(0, state)
                set_children(child)

        set_children(item)
        all_items = self.bone_tree.findItems(
            "*", Qt.MatchFlag.MatchWildcard | Qt.MatchFlag.MatchRecursive
        )
        self.hidden_bones = {
            bone.text(0) for bone in all_items if bone.checkState(0) == Qt.CheckState.Unchecked
        }
        self._bone_visibility_updating = False
        self._schedule_pose_preview()

    def _show_all_bones(self) -> None:
        self._bone_visibility_updating = True
        for item in self.bone_tree.findItems(
            "*", Qt.MatchFlag.MatchWildcard | Qt.MatchFlag.MatchRecursive
        ):
            item.setCheckState(0, Qt.CheckState.Checked)
        self.hidden_bones.clear()
        self._bone_visibility_updating = False
        self._schedule_pose_preview()

    def _selected_bone(self) -> str | None:
        item = self.bone_tree.currentItem()
        return item.text(0) if item else None

    def _bone_selected(self, current, _previous) -> None:  # type: ignore[no-untyped-def]
        values = self.pose_rotations.get(current.text(0), (0.0, 0.0, 0.0)) if current else (0, 0, 0)
        self._pose_updating = True
        for axis, value in zip(("x", "y", "z"), values):
            self.bone_rotations[axis].setValue(value)
        self._pose_updating = False

    def _bone_rotation_changed(self) -> None:
        bone = self._selected_bone()
        if not bone or self._pose_updating:
            return
        values = tuple(self.bone_rotations[a].value() for a in ("x", "y", "z"))
        if any(values):
            self.pose_rotations[bone] = values
        else:
            self.pose_rotations.pop(bone, None)
        self._schedule_pose_preview()

    def _reset_selected_bone(self) -> None:
        bone = self._selected_bone()
        if bone:
            self.pose_rotations.pop(bone, None)
            self._bone_selected(self.bone_tree.currentItem(), None)
            self._schedule_pose_preview()

    def _reset_pose(self) -> None:
        self.pose_rotations.clear()
        self._show_all_bones()
        self._bone_selected(self.bone_tree.currentItem(), None)
        self._schedule_pose_preview()

    @staticmethod
    def _mirror_name(name: str) -> str | None:
        pairs = (("Left", "Right"), ("left", "right"), (".L", ".R"), ("_L", "_R"))
        for left, right in pairs:
            if left in name:
                return name.replace(left, right, 1)
            if right in name:
                return name.replace(right, left, 1)
        if name.startswith("L"):
            return "R" + name[1:]
        if name.startswith("R"):
            return "L" + name[1:]
        return None

    def _mirror_selected_bone(self) -> None:
        bone = self._selected_bone()
        target = self._mirror_name(bone) if bone else None
        iterator = self.bone_tree.findItems(target or "", Qt.MatchFlag.MatchExactly | Qt.MatchFlag.MatchRecursive)
        if not bone or not target or not iterator:
            QMessageBox.information(self, "Mirror pose", "No matching left/right bone was found.")
            return
        x, y, z = self.pose_rotations.get(bone, (0.0, 0.0, 0.0))
        self.pose_rotations[target] = (x, -y, -z)
        self.bone_tree.setCurrentItem(iterator[0])
        self._schedule_pose_preview()

    def _load_pose(self) -> None:
        filename, _ = QFileDialog.getOpenFileName(self, "Load pose", str(Path.cwd()), "Pose JSON (*.json)")
        if not filename:
            return
        try:
            pose = load_pose(filename)
            known = {item.text(0) for item in self.bone_tree.findItems("*", Qt.MatchFlag.MatchWildcard | Qt.MatchFlag.MatchRecursive)}
            unknown = set(pose.rotations) - known
            if unknown:
                raise ValueError("Unknown bones: " + ", ".join(sorted(unknown)))
            self.pose_rotations = dict(pose.rotations)
            self._show_all_bones()
            self._bone_visibility_updating = True
            for name in pose.hidden_bones:
                matches = self.bone_tree.findItems(
                    name, Qt.MatchFlag.MatchExactly | Qt.MatchFlag.MatchRecursive
                )
                if matches:
                    matches[0].setCheckState(0, Qt.CheckState.Unchecked)
            self.hidden_bones = set(pose.hidden_bones)
            self._bone_visibility_updating = False
            self._bone_selected(self.bone_tree.currentItem(), None)
            self._schedule_pose_preview()
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            QMessageBox.warning(self, "Unable to load pose", str(exc))

    def _save_pose(self) -> None:
        filename, _ = QFileDialog.getSaveFileName(self, "Save pose", str(Path.cwd() / "pose.json"), "Pose JSON (*.json)")
        if filename:
            save_pose(
                PosePreset(
                    Path(filename).stem,
                    dict(self.pose_rotations),
                    tuple(sorted(self.hidden_bones)),
                ),
                filename,
            )

    def _schedule_pose_preview(self) -> None:
        self.pose_preview_timer.start()

    def _start_pose_preview(self) -> None:
        model = Path(self.model_path.text())
        if not self.model_ready or not model.is_file():
            return
        if self.pose_preview_worker is not None:
            self._pose_preview_pending = True
            return
        self.pose_preview_label.setText("Updating pose preview…")
        self.pose_preview_worker = PosePreviewWorker(
            model, dict(self.pose_rotations), tuple(sorted(self.hidden_bones))
        )
        self.pose_preview_worker.succeeded.connect(self._pose_preview_ready)
        self.pose_preview_worker.failed.connect(self._pose_preview_failed)
        self.pose_preview_worker.finished.connect(self._pose_preview_finished)
        self.pose_preview_worker.start()

    def _pose_preview_ready(self, mesh) -> None:  # type: ignore[no-untyped-def]
        if self.pose_preview_worker and self.pose_preview_worker.model == Path(self.model_path.text()):
            self.pose_preview_label.set_mesh(mesh)

    def _pose_preview_failed(self, message: str) -> None:
        if self.pose_preview_worker and self.pose_preview_worker.model != Path(self.model_path.text()):
            return
        self.pose_preview_label.mesh = None
        self.pose_preview_label.clear_image()
        self.pose_preview_label.setText(f"Pose preview unavailable\n{message}")

    def _pose_preview_finished(self) -> None:
        self.pose_preview_worker = None
        if self._pose_preview_pending:
            self._pose_preview_pending = False
            self.pose_preview_timer.start(50)

    def _browse_output(self) -> None:
        directory = QFileDialog.getExistingDirectory(
            self, "Select output folder", self.output_path.text() or str(Path.cwd() / "output")
        )
        if directory:
            self.output_path.setText(directory)

    def _browse_resource_pack(self) -> None:
        filename, _ = QFileDialog.getOpenFileName(
            self,
            "Select Minecraft client or resource pack",
            str(Path.home() / "AppData" / "Roaming" / ".minecraft"),
            "Minecraft resources (*.jar *.zip)",
        )
        if filename:
            self.resource_pack.setText(filename)

    def _rotation(self, axis: str) -> float:
        try:
            return float(self.rotations[axis].currentText())
        except ValueError as exc:
            raise ValueError(f"Rotation {axis.upper()} must be a number") from exc

    def _palette_value(self) -> str:
        return str(self.palette.currentData() or self.palette.currentText())

    def _add_custom_palette(self, path: Path) -> None:
        resolved = str(path.resolve())
        for index in range(self.palette.count()):
            if self.palette.itemData(index) == resolved:
                self.palette.setCurrentIndex(index)
                return
        self.palette.addItem(f"Custom: {path.stem}", resolved)
        self.palette.setCurrentIndex(self.palette.count() - 1)

    def _edit_palette(self) -> None:
        try:
            source = self._palette_value()
            load_palette(source)
        except ValueError as exc:
            QMessageBox.warning(self, "Unable to load palette", str(exc))
            return
        dialog = PaletteEditorDialog(source, self)
        if dialog.exec() and dialog.saved_path:
            self._add_custom_palette(dialog.saved_path)

    def _load_custom_palette(self) -> None:
        filename, _ = QFileDialog.getOpenFileName(
            self,
            "Load custom Minecraft palette",
            str(Path.cwd() / "config" / "palettes"),
            "JSON palette (*.json)",
        )
        if not filename:
            return
        try:
            load_palette(filename)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            QMessageBox.warning(self, "Unable to load palette", str(exc))
            return
        self._add_custom_palette(Path(filename))

    def _start_conversion(self) -> None:
        if self.worker and self.worker.isRunning():
            return
        model = Path(self.model_path.text())
        validation = validate_model_files(model)
        if not validation.valid:
            self._set_model(model)
            return
        try:
            settings: dict[str, object] = {
                "input_path": model,
                "output_dir": Path(self.output_path.text()),
                "height": self.height.value(),
                "data_version": DEFAULT_DATA_VERSION,
                "palette_name": self._palette_value(),
                "previews": True,
                "excluded_blocks": self._comma_values(self.global_exclusions.text()),
                "material_exclusion_specs": self._comma_values(self.material_exclusions.text()),
                "block_replacement_specs": self._comma_values(self.replacements.text()),
                "material_override_specs": self._comma_values(self.material_overrides.text()),
                "rotate_x": self._rotation("x"),
                "rotate_y": self._rotation("y"),
                "rotate_z": self._rotation("z"),
                "pose_rotations": dict(self.pose_rotations),
                "hidden_bones": tuple(sorted(self.hidden_bones)),
                "resource_pack": Path(self.resource_pack.text()) if self.resource_pack.text().strip() else None,
                "voxel_mode": self.voxel_mode.currentData(),
                "alpha_threshold": self.alpha_threshold.value(),
                "max_block_types": self.max_block_types.value(),
            }
        except ValueError as exc:
            QMessageBox.warning(self, "Invalid settings", str(exc))
            return
        self.log.clear()
        self.material_table.setRowCount(0)
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.eta_label.setText("Calculating ETA…")
        self._set_busy(True)
        self.details.setCurrentWidget(self.log)
        self.open_output_button.setEnabled(False)
        self.summary.setText("Converting…")
        for label in self.preview_labels.values():
            label.clear_image()
        self.worker = ConversionWorker(settings)
        self.worker.message.connect(self.log.appendPlainText)
        self.worker.progress_changed.connect(self._conversion_progress)
        self.worker.failed.connect(self._conversion_failed)
        self.worker.succeeded.connect(self._conversion_succeeded)
        self.worker.start()

    def _conversion_progress(self, percent: int, eta: str) -> None:
        self.progress.setValue(percent)
        self.eta_label.setText(eta)

    def _conversion_failed(self, message: str) -> None:
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.eta_label.setText("ETA —")
        self._set_busy(False)
        self.summary.setText("Conversion failed")
        self.log.appendPlainText(f"ERROR: {message}")
        QMessageBox.critical(self, "Conversion failed", message)

    def _conversion_succeeded(self, output: str) -> None:
        output_dir = Path(output)
        self.progress.setRange(0, 100)
        self.progress.setValue(100)
        self.eta_label.setText("Complete")
        self._set_busy(False)
        self.completed_output = output_dir.resolve()
        self.details.setCurrentIndex(0)
        self.summary.setText("Export complete")
        self.open_output_button.setEnabled(True)
        for _title, filename in PREVIEWS:
            self.preview_labels[filename].set_image(output_dir / filename)
        materials_path = output_dir / "materials.json"
        if materials_path.is_file():
            counts = json.loads(materials_path.read_text(encoding="utf-8"))
            types = "block type" if len(counts) == 1 else "block types"
            self.summary.setText(f"{sum(counts.values()):,} blocks   •   {len(counts)} {types}")
            self.material_table.setRowCount(len(counts))
            for row, (block, count) in enumerate(counts.items()):
                self.material_table.setItem(row, 0, QTableWidgetItem(block))
                count_item = QTableWidgetItem(f"{count:,}")
                count_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.material_table.setItem(row, 1, count_item)
            self.material_table.resizeColumnToContents(1)
        self.preview_tabs.setCurrentIndex(4)

    def _selected_block(self) -> str | None:
        row = self.material_table.currentRow()
        item = self.material_table.item(row, 0) if row >= 0 else None
        return item.text() if item else None

    def _exclude_selected(self) -> None:
        block = self._selected_block()
        if not block:
            return
        values = list(self._comma_values(self.global_exclusions.text()))
        if block not in values:
            values.append(block)
        self.global_exclusions.setText(", ".join(values))

    def _replace_selected(self) -> None:
        block = self._selected_block()
        if not block:
            return
        replacement, accepted = QInputDialog.getText(
            self, "Replace Minecraft block", f"Replace {block} with:", text="minecraft:green_wool"
        )
        if accepted and replacement.strip():
            values = list(self._comma_values(self.replacements.text()))
            values.append(f"{block}={replacement.strip()}")
            self.replacements.setText(", ".join(values))

    def _open_issue_form(self, filename: str) -> None:
        url = QUrl(f"https://github.com/DoozyP/MinecraftVoxeliser/issues/new?template={filename}")
        if not QDesktopServices.openUrl(url):
            QMessageBox.warning(
                self, "Unable to open GitHub",
                f"Copy this address into your browser to open the form:\n\n{url.toString()}",
            )

    def _open_output(self) -> None:
        if self.completed_output:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.completed_output)))


def main(argv: list[str] | None = None) -> int:
    arguments = list(sys.argv if argv is None else argv)
    app = QApplication(arguments)
    app.setApplicationName("Minecraft 3D Model Voxeliser")
    window = MainWindow()
    window.show()
    if len(arguments) > 1:
        window._accept_dropped_path(Path(arguments[1]))
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
