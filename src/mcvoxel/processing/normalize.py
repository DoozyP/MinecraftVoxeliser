from __future__ import annotations

import numpy as np
import trimesh


def normalize_mesh(mesh: trimesh.Trimesh, target_height: int) -> trimesh.Trimesh:
    if target_height < 1:
        raise ValueError("Target height must be at least 1 block")
    if target_height > 256:
        raise ValueError("Target heights above 256 require a future --force mode")

    result = mesh.copy()
    bounds = np.asarray(result.bounds, dtype=np.float64)
    height = float(bounds[1, 1] - bounds[0, 1])
    if not np.isfinite(height) or height <= 0:
        raise ValueError("Model must have a non-zero Y-axis height")

    centre_x = (bounds[0, 0] + bounds[1, 0]) / 2.0
    centre_z = (bounds[0, 2] + bounds[1, 2]) / 2.0
    result.apply_translation((-centre_x, -bounds[0, 1], -centre_z))
    result.apply_scale(target_height / height)
    return result

