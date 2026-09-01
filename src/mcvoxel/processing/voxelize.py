from __future__ import annotations

import numpy as np
import trimesh

from mcvoxel.models import VoxelModel


def voxelize_mesh(mesh: trimesh.Trimesh, source_model: str) -> VoxelModel:
    grid = mesh.voxelized(pitch=1.0).fill()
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
