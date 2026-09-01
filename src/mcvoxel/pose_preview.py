from __future__ import annotations

import math

import numpy as np
import trimesh
from PySide6.QtCore import QPointF
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPolygonF


def render_pose_preview(
    mesh: trimesh.Trimesh,
    width: int = 760,
    height: int = 560,
    *,
    yaw_degrees: float = 32.0,
    pitch_degrees: float = -12.0,
    zoom: float = 1.0,
    pan_x: float = 0.0,
    pan_y: float = 0.0,
) -> QImage:
    """Render a quick shaded isometric mesh preview without OpenGL."""
    image = QImage(width, height, QImage.Format.Format_RGB32)
    image.fill(QColor("#eef0f3"))
    if mesh.is_empty or not len(mesh.faces):
        return image

    vertices = np.asarray(mesh.vertices, dtype=np.float64)
    vertices -= (vertices.min(axis=0) + vertices.max(axis=0)) / 2.0
    yaw, pitch = math.radians(yaw_degrees), math.radians(pitch_degrees)
    x = vertices[:, 0] * math.cos(yaw) + vertices[:, 2] * math.sin(yaw)
    depth0 = -vertices[:, 0] * math.sin(yaw) + vertices[:, 2] * math.cos(yaw)
    y = vertices[:, 1] * math.cos(pitch) - depth0 * math.sin(pitch)
    depth = vertices[:, 1] * math.sin(pitch) + depth0 * math.cos(pitch)
    span = max(float(np.ptp(x)), float(np.ptp(y)), 1e-9)
    scale = min(width, height) * 0.84 * zoom / span
    screen = np.column_stack(
        (width / 2 + pan_x + x * scale, height / 2 + pan_y - y * scale)
    )

    try:
        colors = np.asarray(mesh.visual.to_color().face_colors)[:, :3]
    except Exception:
        colors = np.tile((176, 112, 104), (len(mesh.faces), 1))
    if len(colors) != len(mesh.faces):
        colors = np.tile((176, 112, 104), (len(mesh.faces), 1))
    normals = np.asarray(mesh.face_normals)
    light = np.asarray((0.35, 0.7, 0.62))
    light /= np.linalg.norm(light)
    shade = np.clip(0.48 + 0.52 * np.abs(normals @ light), 0.35, 1.0)

    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setPen(QPen(QColor(35, 35, 40, 35), 0.4))
    face_depth = depth[np.asarray(mesh.faces)].mean(axis=1)
    for face_index in np.argsort(face_depth):
        face = mesh.faces[face_index]
        rgb = np.clip(colors[face_index] * shade[face_index], 0, 255).astype(int)
        painter.setBrush(QColor(int(rgb[0]), int(rgb[1]), int(rgb[2])))
        painter.drawPolygon(QPolygonF([QPointF(*screen[index]) for index in face]))
    painter.end()
    return image
