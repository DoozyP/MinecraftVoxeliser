from mcvoxel.cli import _parser


def test_excluded_blocks_can_be_repeated() -> None:
    args = _parser().parse_args(
        [
            "convert",
            "model.glb",
            "--height",
            "40",
            "--output",
            "output",
            "--exclude-block",
            "minecraft:prismarine",
            "--exclude-block",
            "minecraft:dark_prismarine",
        ]
    )
    assert args.exclude_block == ["minecraft:prismarine", "minecraft:dark_prismarine"]


def test_material_scoped_exclusion_is_parsed() -> None:
    args = _parser().parse_args(
        [
            "convert",
            "model.gltf",
            "--height",
            "40",
            "--output",
            "output",
            "--exclude-block-for-material",
            "Material_63=minecraft:prismarine",
        ]
    )
    assert args.exclude_block_for_material == ["Material_63=minecraft:prismarine"]


def test_axis_rotations_are_parsed() -> None:
    args = _parser().parse_args(
        [
            "convert",
            "model.glb",
            "--height",
            "40",
            "--output",
            "output",
            "--rotate-x",
            "90",
            "--rotate-z",
            "-90",
        ]
    )
    assert args.rotate_x == 90
    assert args.rotate_y == 0
    assert args.rotate_z == -90


def test_forced_material_block_is_parsed() -> None:
    args = _parser().parse_args(
        [
            "convert",
            "model.glb",
            "--height",
            "40",
            "--output",
            "output",
            "--force-block-for-material",
            "Material #37=minecraft:cyan_concrete",
        ]
    )
    assert args.force_block_for_material == ["Material #37=minecraft:cyan_concrete"]
