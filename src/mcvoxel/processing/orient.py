from __future__ import annotations

import math

import trimesh


def rotate_mesh(
    mesh: trimesh.Trimesh,
    *,
    rotate_x: float = 0.0,
    rotate_y: float = 0.0,
    rotate_z: float = 0.0,
) -> trimesh.Trimesh:
    result = mesh.copy()
    for angle, axis in (
        (rotate_x, (1.0, 0.0, 0.0)),
        (rotate_y, (0.0, 1.0, 0.0)),
        (rotate_z, (0.0, 0.0, 1.0)),
    ):
        if angle:
            result.apply_transform(
                trimesh.transformations.rotation_matrix(math.radians(angle), axis)
            )
    return result
