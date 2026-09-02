import numpy as np

from mcvoxel.models import PaletteEntry, Voxel, VoxelModel, load_palette, save_palette
from mcvoxel.processing.palette_matcher import match_palette
from mcvoxel.utils.colors import rgb_to_lab


def test_rgb_to_lab_reference_extremes() -> None:
    lab = rgb_to_lab(np.asarray([[0, 0, 0], [255, 255, 255]]))
    assert np.allclose(lab[0], (0, 0, 0), atol=1e-6)
    assert np.allclose(lab[1], (100, 0, 0), atol=1e-3)


def test_palette_matcher_selects_perceptually_nearest_entries() -> None:
    model = VoxelModel.from_positions([(0, 0, 0), (1, 0, 0)], "colors.obj")
    model = type(model)(
        model.width,
        model.height,
        model.depth,
        (
            type(model.voxels[0])(0, 0, 0, (250, 20, 20)),
            type(model.voxels[1])(1, 0, 0, (10, 20, 240)),
        ),
        model.source_model,
        model.sample_origin,
    )
    palette = (
        PaletteEntry("minecraft:red_concrete", (142, 32, 32), "concrete"),
        PaletteEntry("minecraft:blue_concrete", (44, 46, 143), "concrete"),
    )
    matched = match_palette(model, palette)
    assert [v.minecraft_block for v in matched.voxels] == [
        "minecraft:red_concrete",
        "minecraft:blue_concrete",
    ]


def test_palette_exclusion_can_be_scoped_to_source_material() -> None:
    model = VoxelModel(
        width=2,
        height=1,
        depth=1,
        voxels=(
            Voxel(0, 0, 0, source_color=(100, 156, 151), source_material="body"),
            Voxel(1, 0, 0, source_color=(100, 156, 151), source_material="leaves"),
        ),
        source_model="plant.gltf",
    )
    palette = (
        PaletteEntry("minecraft:prismarine", (99, 156, 151), "special"),
        PaletteEntry("minecraft:green_wool", (84, 109, 27), "wool"),
    )
    matched = match_palette(
        model, palette, {"leaves": {"minecraft:prismarine"}}
    )
    assert matched.voxels[0].minecraft_block == "minecraft:prismarine"
    assert matched.voxels[1].minecraft_block == "minecraft:green_wool"


def test_custom_palette_save_and_load_round_trip(tmp_path) -> None:
    entries = (
        PaletteEntry("minecraft:moss_block", (89, 109, 45), "custom"),
        PaletteEntry("minecraft:green_wool", (84, 109, 27), "wool"),
    )
    path = save_palette(entries, tmp_path / "green.json")
    assert load_palette(str(path)) == entries


def test_latest_palette_contains_only_non_gravity_full_blocks() -> None:
    palette = load_palette("latest-no-gravity")
    blocks = {entry.block for entry in palette}
    assert len(palette) >= 350
    assert "minecraft:stone" in blocks
    assert "minecraft:white_concrete" in blocks
    for excluded in (
        "minecraft:sand",
        "minecraft:red_sand",
        "minecraft:gravel",
        "minecraft:white_concrete_powder",
        "minecraft:anvil",
        "minecraft:dragon_egg",
        "minecraft:oak_slab",
    ):
        assert excluded not in blocks


def test_pokemon_palette_is_expanded_but_curated() -> None:
    palette = load_palette("pokemon")
    blocks = {entry.block for entry in palette}
    assert len(palette) >= 160
    for included in (
        "minecraft:brown_wool",
        "minecraft:dark_prismarine",
        "minecraft:mud_bricks",
        "minecraft:verdant_froglight",
        "minecraft:waxed_oxidized_copper",
    ):
        assert included in blocks
    for excluded in (
        "minecraft:sand",
        "minecraft:white_concrete_powder",
        "minecraft:diamond_ore",
        "minecraft:crafting_table",
        "minecraft:oak_leaves",
        "minecraft:blue_glazed_terracotta",
    ):
        assert excluded not in blocks
