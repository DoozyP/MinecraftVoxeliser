from __future__ import annotations

import numpy as np
import trimesh

from mcvoxel.models import VoxelModel


def voxelize_mesh(
    mesh: trimesh.Trimesh, source_model: str, *, mode: str = "solid"
) -> VoxelModel:
    if mode not in {"solid", "shell", "repair"}:
        raise ValueError("Voxel mode must be solid, shell, or repair")
    source = mesh
    if mode == "repair":
        source = mesh.copy()
        trimesh.repair.fix_normals(source)
        trimesh.repair.fill_holes(source)
    grid = source.voxelized(pitch=1.0)
    if mode != "shell":
        grid = grid.fill()
    points = np.asarray(grid.points, dtype=np.float64)
    if points.size == 0:
        raise ValueError("Voxelisation produced no occupied voxels")

    # Grid points are separated by exactly one pitch. Rounding relative to the
    # minimum avoids floating-point and negative-coordinate ambiguity.
    minimum = points.min(axis=0)
    indices = np.rint(points - minimum).astype(np.int64)
    positions = ((int(x), int(y), int(z)) for x, y, z in indices)
    return VoxelModel.from_positions(
        positions,
        source_model,
        sample_origin=tuple(float(value) for value in minimum),
    )
