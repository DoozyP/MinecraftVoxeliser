from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

from mcvoxel.models import VoxelModel


def material_counts(model: VoxelModel) -> dict[str, int]:
    if any(voxel.minecraft_block is None for voxel in model.voxels):
        raise ValueError("All voxels need assigned blocks before material export")
    counts = Counter(voxel.minecraft_block for voxel in model.voxels)
    return dict(sorted(counts.items()))


def export_materials(model: VoxelModel, output_dir: str | Path) -> tuple[Path, Path, Path]:
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    counts = material_counts(model)
    json_path = directory / "materials.json"
    json_path.write_text(json.dumps(counts, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    csv_path = directory / "materials.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(("block", "count"))
        writer.writerows(counts.items())

    function_path = directory / "creative_materials.mcfunction"
    function_path.write_text(
        "".join(f"give @s {block} 1\n" for block in counts), encoding="utf-8"
    )
    return json_path, csv_path, function_path
