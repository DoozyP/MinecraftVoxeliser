from __future__ import annotations

import math

import numpy as np
import trimesh
from PySide6.QtCore import QPointF
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPolygonF

from mcvoxel.preview_colors import PREVIEW_BACKGROUND


def camera_rotation(yaw_degrees: float = 32.0, pitch_degrees: float = -12.0) -> np.ndarray:
    yaw, pitch = math.radians(yaw_degrees), math.radians(pitch_degrees)
    return np.asarray(
        (
            (math.cos(yaw), 0.0, math.sin(yaw)),
            (math.sin(pitch) * math.sin(yaw), math.cos(pitch), -math.sin(pitch) * math.cos(yaw)),
            (-math.cos(pitch) * math.sin(yaw), math.sin(pitch), math.cos(pitch) * math.cos(yaw)),
        )
    )


def arcball_vector(x: float, y: float, width: float, height: float, pan_x: float = 0, pan_y: float = 0) -> np.ndarray:
    radius = max(min(width, height) * 0.48, 1.0)
    vx = (x - width / 2 - pan_x) / radius
    vy = -(y - height / 2 - pan_y) / radius
    length_squared = vx * vx + vy * vy
    if length_squared <= 1.0:
        vector = np.asarray((vx, vy, math.sqrt(1.0 - length_squared)))
    else:
        vector = np.asarray((vx, vy, 0.0)) / math.sqrt(length_squared)
    return vector


def rotation_between(start: np.ndarray, end: np.ndarray) -> np.ndarray:
    axis = np.cross(start, end)
    dot = float(np.clip(np.dot(start, end), -1.0, 1.0))
    axis_length = float(np.linalg.norm(axis))
    if axis_length < 1e-9:
        return np.eye(3)
    axis /= axis_length
    angle = math.acos(dot)
    cross = np.asarray(((0, -axis[2], axis[1]), (axis[2], 0, -axis[0]), (-axis[1], axis[0], 0)))
    return np.eye(3) + math.sin(angle) * cross + (1 - math.cos(angle)) * (cross @ cross)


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
    view_rotation: np.ndarray | None = None,
) -> QImage:
    """Render a quick shaded isometric mesh preview without OpenGL."""
    image = QImage(width, height, QImage.Format.Format_RGB32)
    image.fill(QColor(PREVIEW_BACKGROUND))
    if mesh.is_empty or not len(mesh.faces):
        return image

    vertices = np.asarray(mesh.vertices, dtype=np.float64)
    vertices -= (vertices.min(axis=0) + vertices.max(axis=0)) / 2.0
    rotation = view_rotation if view_rotation is not None else camera_rotation(yaw_degrees, pitch_degrees)
    viewed = vertices @ np.asarray(rotation).T
    x, y, depth = viewed[:, 0], viewed[:, 1], viewed[:, 2]
    span = max(float(np.ptp(x)), float(np.ptp(y)), 1e-9)
    scale = min(width, height) * 0.84 * zoom / span
    screen = np.column_stack(
        (width / 2 + pan_x + x * scale, height / 2 + pan_y - y * scale)
    )

    try:
        colors = np.asarray(mesh.visual.to_color().face_colors)[:, :3].copy()
    except Exception:
        colors = np.tile((176, 112, 104), (len(mesh.faces), 1))
    if len(colors) != len(mesh.faces):
        colors = np.tile((176, 112, 104), (len(mesh.faces), 1))
    face_uv = mesh.metadata.get("source_face_uv")
    material_indices = mesh.face_attributes.get("source_material_index")
    textures = mesh.metadata.get("source_textures", {})
    if face_uv is not None and material_indices is not None and len(face_uv) == len(mesh.faces):
        uv_centres = np.asarray(face_uv).mean(axis=1)
        material_indices = np.asarray(material_indices)
        for material_index in np.unique(material_indices):
            texture_image = textures.get(int(material_index))
            selected = material_indices == material_index
            if texture_image is None or not np.isfinite(uv_centres[selected]).all():
                continue
            texture = np.asarray(texture_image.convert("RGBA"), dtype=np.uint8)
            texture_height, texture_width = texture.shape[:2]
            u = np.mod(uv_centres[selected, 0], 1.0)
            v = np.mod(uv_centres[selected, 1], 1.0)
            px = np.clip(np.rint(u * (texture_width - 1)).astype(int), 0, texture_width - 1)
            py = np.clip(np.rint((1.0 - v) * (texture_height - 1)).astype(int), 0, texture_height - 1)
            sampled = texture[py, px]
            visible = sampled[:, 3] >= 16
            selected_indices = np.flatnonzero(selected)
            colors[selected_indices[visible]] = sampled[visible, :3]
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
