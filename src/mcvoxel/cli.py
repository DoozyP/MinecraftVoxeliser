from __future__ import annotations

import argparse
import logging
from pathlib import Path

from mcvoxel.exporters.metadata import export_metadata
from mcvoxel.exporters.materials import export_materials
from mcvoxel.exporters.preview import export_previews
from mcvoxel.exporters.schem import export_schematic
from mcvoxel.importers.model_loader import load_model
from mcvoxel.models import load_palette, load_pose
from mcvoxel.processing.color_sampler import sample_model_colors
from mcvoxel.processing.block_replacement import force_material_blocks, replace_blocks
from mcvoxel.processing.normalize import normalize_mesh
from mcvoxel.processing.orient import rotate_mesh
from mcvoxel.processing.palette_matcher import match_palette
from mcvoxel.processing.voxelize import voxelize_mesh

DEFAULT_DATA_VERSION = 3953  # Minecraft Java 1.21


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="mcvoxel")
    subparsers = parser.add_subparsers(dest="command", required=True)
    convert = subparsers.add_parser("convert", help="Convert a 3D model to .schem")
    convert.add_argument("input", type=Path, help="Input .glb, .gltf, or .obj model")
    convert.add_argument("--height", type=int, required=True, help="Target block height")
    convert.add_argument("--output", type=Path, required=True, help="Output directory")
    convert.add_argument("--rotate-x", type=float, default=0.0, help="X-axis rotation in degrees")
    convert.add_argument("--rotate-y", type=float, default=0.0, help="Y-axis rotation in degrees")
    convert.add_argument("--rotate-z", type=float, default=0.0, help="Z-axis rotation in degrees")
    convert.add_argument("--pose", type=Path, help="Pose preset JSON for a rigged glTF/GLB model")
    convert.add_argument(
        "--palette",
        default="pokemon",
        help="pokemon, concrete, wool, terracotta, or a custom palette JSON path",
    )
    convert.add_argument(
        "--exclude-block",
        action="append",
        default=[],
        metavar="BLOCK",
        help="Exclude a block from palette matching; may be specified more than once",
    )
    convert.add_argument(
        "--exclude-block-for-material",
        action="append",
        default=[],
        metavar="MATERIAL=BLOCK",
        help="Exclude a block only for one source material; may be repeated",
    )
    convert.add_argument(
        "--no-preview", action="store_true", help="Do not create coloured PNG previews"
    )
    convert.add_argument(
        "--replace-block",
        action="append",
        default=[],
        metavar="FROM=TO",
        help="Replace a matched Minecraft block before export; may be repeated",
    )
    convert.add_argument(
        "--force-block-for-material",
        action="append",
        default=[],
        metavar="MATERIAL=BLOCK",
        help="Assign one block to every voxel from a source material; may be repeated",
    )
    convert.add_argument(
        "--data-version",
        type=int,
        default=DEFAULT_DATA_VERSION,
        help=f"Minecraft Java data version (default: {DEFAULT_DATA_VERSION})",
    )
    return parser


def convert(
    input_path: Path,
    output_dir: Path,
    height: int,
    data_version: int,
    palette_name: str = "pokemon",
    previews: bool = True,
    excluded_blocks: tuple[str, ...] = (),
    material_exclusion_specs: tuple[str, ...] = (),
    rotate_x: float = 0.0,
    rotate_y: float = 0.0,
    rotate_z: float = 0.0,
    block_replacement_specs: tuple[str, ...] = (),
    material_override_specs: tuple[str, ...] = (),
    pose_path: Path | None = None,
    pose_rotations: dict[str, tuple[float, float, float]] | None = None,
) -> None:
    logger = logging.getLogger("mcvoxel")
    name = input_path.stem
    logger.info("[1/9] Loading model...")
    pose_name = None
    if pose_path:
        pose = load_pose(pose_path)
        pose_name = pose.name
        pose_rotations = {**pose.rotations, **(pose_rotations or {})}
    if pose_rotations:
        logger.info("      pose: %s (%d rotated bones)", pose_name or "Custom", len(pose_rotations))
    mesh = load_model(input_path, pose_rotations)
    logger.info("      %s triangles", f"{len(mesh.faces):,}")

    if any((rotate_x, rotate_y, rotate_z)):
        logger.info(
            "      rotation: X=%g°, Y=%g°, Z=%g°", rotate_x, rotate_y, rotate_z
        )
        mesh = rotate_mesh(
            mesh, rotate_x=rotate_x, rotate_y=rotate_y, rotate_z=rotate_z
        )
    logger.info("[2/9] Normalising to %d blocks high...", height)
    mesh = normalize_mesh(mesh, height)

    logger.info("[3/9] Voxelising...")
    model = voxelize_mesh(mesh, str(input_path))
    logger.info(
        "      %s occupied voxels (%d x %d x %d)",
        f"{len(model.voxels):,}", model.width, model.height, model.depth,
    )

    logger.info("[4/9] Sampling surface texture colours...")
    model, surface_count = sample_model_colors(mesh, model)
    logger.info("      %s surface voxels", f"{surface_count:,}")

    logger.info("[5/9] Matching the %s Minecraft palette...", palette_name)
    palette = load_palette(palette_name)
    if excluded_blocks:
        excluded = set(excluded_blocks)
        palette = tuple(entry for entry in palette if entry.block not in excluded)
        if not palette:
            raise ValueError("Block exclusions removed every palette entry")
        logger.info("      excluded: %s", ", ".join(sorted(excluded)))
    material_exclusions: dict[str, set[str]] = {}
    for specification in material_exclusion_specs:
        if "=" not in specification:
            raise ValueError(
                "Material exclusion must use MATERIAL=minecraft:block format"
            )
        material, block = specification.split("=", 1)
        if not material or ":" not in block:
            raise ValueError(
                "Material exclusion must use MATERIAL=minecraft:block format"
            )
        material_exclusions.setdefault(material, set()).add(block)
    if material_exclusions:
        logger.info(
            "      material rules: %s",
            ", ".join(
                f"{material}!={block}"
                for material in sorted(material_exclusions)
                for block in sorted(material_exclusions[material])
            ),
        )
    model = match_palette(model, palette, material_exclusions)
    replacements: dict[str, str] = {}
    for specification in block_replacement_specs:
        if "=" not in specification:
            raise ValueError("Block replacement must use minecraft:from=minecraft:to format")
        source, target = specification.split("=", 1)
        if ":" not in source or ":" not in target:
            raise ValueError("Block replacement must use minecraft:from=minecraft:to format")
        replacements[source] = target
    if replacements:
        logger.info(
            "      replacements: %s",
            ", ".join(f"{source}->{target}" for source, target in sorted(replacements.items())),
        )
        model = replace_blocks(model, replacements)
    material_overrides: dict[str, str] = {}
    for specification in material_override_specs:
        if "=" not in specification:
            raise ValueError("Material override must use MATERIAL=minecraft:block format")
        material, block = specification.split("=", 1)
        if not material or ":" not in block:
            raise ValueError("Material override must use MATERIAL=minecraft:block format")
        material_overrides[material] = block
    if material_overrides:
        logger.info(
            "      forced materials: %s",
            ", ".join(
                f"{material}->{block}" for material, block in sorted(material_overrides.items())
            ),
        )
        model = force_material_blocks(model, material_overrides)
    unique_blocks = len({voxel.minecraft_block for voxel in model.voxels})
    logger.info("      %d blocks selected", unique_blocks)

    logger.info("[6/9] Exporting Sponge schematic v3...")
    schematic_path = export_schematic(
        model, output_dir / f"{name}.schem", name=name, data_version=data_version
    )

    logger.info("[7/9] Writing material lists...")
    material_paths = export_materials(model, output_dir)

    logger.info("[8/9] Writing metadata...")
    metadata_path = export_metadata(
        model,
        output_dir / "metadata.json",
        name=name,
        target_height=height,
        data_version=data_version,
        palette=palette_name,
        rotation={"x": rotate_x, "y": rotate_y, "z": rotate_z},
        pose={"name": pose_name or "Custom", "bones": pose_rotations} if pose_rotations else None,
    )
    preview_paths = ()
    logger.info("[9/9] Creating previews...")
    if previews:
        preview_paths = export_previews(model, output_dir, palette)
    else:
        logger.info("      skipped")
    outputs = (schematic_path, metadata_path, *material_paths, *preview_paths)
    logger.info("DONE\n%s", "\n".join(str(path) for path in outputs))


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    args = _parser().parse_args(argv)
    try:
        if args.command == "convert":
            convert(
                args.input,
                args.output,
                args.height,
                args.data_version,
                palette_name=args.palette,
                previews=not args.no_preview,
                excluded_blocks=tuple(args.exclude_block),
                material_exclusion_specs=tuple(args.exclude_block_for_material),
                rotate_x=args.rotate_x,
                rotate_y=args.rotate_y,
                rotate_z=args.rotate_z,
                block_replacement_specs=tuple(args.replace_block),
                material_override_specs=tuple(args.force_block_for_material),
                pose_path=args.pose,
            )
    except (FileNotFoundError, ValueError) as exc:
        logging.getLogger("mcvoxel").error("ERROR: %s", exc)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
