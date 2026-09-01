from __future__ import annotations

from mcvoxel.models import VoxelModel


def assign_single_block(
    model: VoxelModel, block: str = "minecraft:stone"
) -> VoxelModel:
    return model.assign_block(block)

