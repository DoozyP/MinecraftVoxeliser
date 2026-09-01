from __future__ import annotations

import json
from pathlib import Path

from mcvoxel.models import VoxelModel


def export_metadata(
    model: VoxelModel,
    path: str | Path,
    *,
    name: str,
    target_height: int,
    data_version: int,
    palette: str = "pokemon",
    rotation: dict[str, float] | None = None,
    pose: dict[str, object] | None = None,
) -> Path:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "name": name,
        "source": model.source_model,
        "minecraft_data_version": data_version,
        "dimensions": {
            "width": model.width,
            "height": model.height,
            "depth": model.depth,
        },
        "total_voxels": len(model.voxels),
        "unique_blocks": len({v.minecraft_block for v in model.voxels}),
        "target_height": target_height,
        "palette": palette,
        "rotation": rotation or {"x": 0.0, "y": 0.0, "z": 0.0},
        "pose": pose,
    }
    output_path.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return output_path
