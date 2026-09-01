from mcvoxel.models import VoxelModel
from mcvoxel.processing.block_replacement import force_material_blocks, replace_blocks


def test_replace_blocks_changes_only_requested_match() -> None:
    model = VoxelModel.from_positions([(0, 0, 0), (1, 0, 0)], "model.glb").assign_block(
        "minecraft:prismarine"
    )
    changed = replace_blocks(
        model, {"minecraft:prismarine": "minecraft:green_wool"}
    )
    assert {voxel.minecraft_block for voxel in changed.voxels} == {"minecraft:green_wool"}


def test_force_material_blocks_only_changes_target_material() -> None:
    from mcvoxel.models import Voxel, VoxelModel

    model = VoxelModel(
        2,
        1,
        1,
        (
            Voxel(0, 0, 0, source_material="iris", minecraft_block="minecraft:coal_block"),
            Voxel(1, 0, 0, source_material="outline", minecraft_block="minecraft:coal_block"),
        ),
        "eye.glb",
    )
    changed = force_material_blocks(model, {"iris": "minecraft:cyan_concrete"})
    assert changed.voxels[0].minecraft_block == "minecraft:cyan_concrete"
    assert changed.voxels[1].minecraft_block == "minecraft:coal_block"
