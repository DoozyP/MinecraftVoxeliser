from __future__ import annotations

from dataclasses import replace

from mcvoxel.models import VoxelModel


def replace_blocks(model: VoxelModel, replacements: dict[str, str]) -> VoxelModel:
    for source, target in replacements.items():
        if ":" not in source or ":" not in target:
            raise ValueError("Block replacements require namespaced Minecraft blocks")
    return replace(
        model,
        voxels=tuple(
            replace(
                voxel,
                minecraft_block=replacements.get(
                    voxel.minecraft_block or "", voxel.minecraft_block
                ),
            )
            for voxel in model.voxels
        ),
    )


def force_material_blocks(
    model: VoxelModel, material_blocks: dict[str, str]
) -> VoxelModel:
    if any(":" not in block for block in material_blocks.values()):
        raise ValueError("Forced material blocks require namespaced Minecraft blocks")
    return replace(
        model,
        voxels=tuple(
            replace(
                voxel,
                minecraft_block=material_blocks.get(
                    voxel.source_material or "", voxel.minecraft_block
                ),
            )
            for voxel in model.voxels
        ),
    )
