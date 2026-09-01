from __future__ import annotations

from dataclasses import replace

import numpy as np

from mcvoxel.models import PaletteEntry, VoxelModel
from mcvoxel.utils.colors import rgb_to_lab


def match_palette(
    model: VoxelModel,
    palette: tuple[PaletteEntry, ...],
    material_exclusions: dict[str, set[str]] | None = None,
) -> VoxelModel:
    if any(voxel.source_color is None for voxel in model.voxels):
        raise ValueError("Every voxel must have a source colour before palette matching")
    palette_rgb = np.asarray([entry.rgb for entry in palette], dtype=np.float64)
    palette_lab = rgb_to_lab(palette_rgb)
    colors = np.asarray([voxel.source_color for voxel in model.voxels], dtype=np.float64)
    color_lab = rgb_to_lab(colors)
    distances = np.sum((color_lab[:, None, :] - palette_lab[None, :, :]) ** 2, axis=2)
    if material_exclusions:
        for row, voxel in enumerate(model.voxels):
            excluded = material_exclusions.get(voxel.source_material or "", set())
            if excluded:
                for column, entry in enumerate(palette):
                    if entry.block in excluded:
                        distances[row, column] = np.inf
                if np.all(np.isinf(distances[row])):
                    raise ValueError(
                        f"Material exclusions removed every match for {voxel.source_material}"
                    )
    matches = np.argmin(distances, axis=1)
    return replace(
        model,
        voxels=tuple(
            replace(voxel, minecraft_block=palette[int(match)].block)
            for voxel, match in zip(model.voxels, matches, strict=True)
        ),
    )
