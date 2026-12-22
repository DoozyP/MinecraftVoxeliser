from __future__ import annotations

import argparse
from collections import Counter
import logging
from pathlib import Path

from mcvoxel.exporters.metadata import export_metadata
from mcvoxel.exporters.materials import export_materials
from mcvoxel.exporters.preview import export_previews
from mcvoxel.exporters.schem import export_schematic
from mcvoxel.importers.model_loader import load_model
from mcvoxel.models import load_palette, load_pose
from mcvoxel.processing.color_sampler import sample_model_colors
from mcvoxel.processing.diagnostics import model_warnings
from mcvoxel.processing.block_replacement import force_material_blocks, replace_blocks
from mcvoxel.processing.normalize import normalize_mesh
from mcvoxel.processing.orient import rotate_mesh
from mcvoxel.processing.palette_matcher import match_palette
from mcvoxel.processing.voxelize import voxelize_mesh
from mcvoxel.progress import ConversionProgress, ProgressCallback

DEFAULT_DATA_VERSION = 3953  # Minecraft Java 1.21


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="mcvoxel")
    subparsers = parser.add_subparsers(dest="command", required=True)
    convert = subparsers.add_parser("convert", help="Convert a 3D model to .schem")
    convert.add_argument("input", type=Path, help="Input .glb, .gltf, .obj, or .stl model")
    convert.add_argument("--height", type=int, required=True, help="Target block height")
    convert.add_argument("--output", type=Path, required=True, help="Output directory")
    convert.add_argument("--rotate-x", type=float, default=0.0, help="X-axis rotation in degrees")
    convert.add_argument("--rotate-y", type=float, default=0.0, help="Y-axis rotation in degrees")
    convert.add_argument("--rotate-z", type=float, default=0.0, help="Z-axis rotation in degrees")
    convert.add_argument("--pose", type=Path, help="Pose preset JSON for a rigged glTF/GLB model")
    convert.add_argument(
        "--hide-bone", action="append", default=[], metavar="BONE",
        help="Hide geometry controlled by a bone and its descendants; may be repeated",
    )
    convert.add_argument(
        "--voxel-mode", choices=("solid", "shell", "repair"), default="solid",
        help="Solid fill, thin surface shell, or repair before filling",
    )
    convert.add_argument(
        "--alpha-threshold", type=int, default=16, metavar="0-255",
        help="Texture alpha below this value reveals the opaque surface behind it",
    )
    convert.add_argument(
        "--max-block-types", type=int, default=0, metavar="COUNT",
        help="Limit the matched palette to the most useful block types (0 keeps all)",
    )
    convert.add_argument(
        "--resource-pack", type=Path,
        help="Minecraft client JAR or resource-pack ZIP used for textured previews",
    )
    convert.add_argument(
        "--palette",
        default="pokemon",
        help="pokemon, latest-no-gravity, concrete, wool, terracotta, or a custom palette JSON path",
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
    voxel_mode: str = "solid",
    alpha_threshold: int = 16,
    max_block_types: int = 0,
    hidden_bones: tuple[str, ...] = (),
    resource_pack: Path | None = None,
    progress_callback: ProgressCallback | None = None,
) -> None:
    logger = logging.getLogger("mcvoxel")
    name = input_path.stem
    history_key = "|".join(
        (str(input_path.resolve()), str(height), palette_name, voxel_mode, str(bool(previews)))
    )
    progress = ConversionProgress(
        output_dir.parent / ".mcvoxel-timings.json", history_key, progress_callback
    )
    progress.begin("load")
    logger.info("[1/9] Loading model...")
    pose_name = None
    if pose_path:
        pose = load_pose(pose_path)
        pose_name = pose.name
        pose_rotations = {**pose.rotations, **(pose_rotations or {})}
        hidden_bones = tuple(dict.fromkeys((*pose.hidden_bones, *hidden_bones)))
    if pose_rotations:
        logger.info("      pose: %s (%d rotated bones)", pose_name or "Custom", len(pose_rotations))
    if hidden_bones:
        logger.info("      hidden bones: %s", ", ".join(hidden_bones))
    mesh = load_model(input_path, pose_rotations, hidden_bones)
    logger.info("      %s triangles", f"{len(mesh.faces):,}")
    if not 0 <= alpha_threshold <= 255:
        raise ValueError("Alpha threshold must be between 0 and 255")

    if any((rotate_x, rotate_y, rotate_z)):
        logger.info(
            "      rotation: X=%g°, Y=%g°, Z=%g°", rotate_x, rotate_y, rotate_z
        )
        mesh = rotate_mesh(
            mesh, rotate_x=rotate_x, rotate_y=rotate_y, rotate_z=rotate_z
        )
    warnings = model_warnings(mesh, height)
    for warning in warnings:
        logger.warning("      WARNING: %s", warning)
    progress.finish("load")
    progress.begin("normalise")
    logger.info("[2/9] Normalising to %d blocks high...", height)
    mesh = normalize_mesh(mesh, height)
    progress.finish("normalise")

    progress.begin("voxelise")
    logger.info("[3/9] Voxelising...")
    model = voxelize_mesh(mesh, str(input_path), mode=voxel_mode)
    logger.info(
        "      %s occupied voxels (%d x %d x %d)",
        f"{len(model.voxels):,}", model.width, model.height, model.depth,
    )
    progress.finish("voxelise")

    progress.begin("sample")
    logger.info("[4/9] Sampling surface texture colours...")
    model, surface_count = sample_model_colors(
        mesh,
        model,
        alpha_threshold=alpha_threshold,
        progress_callback=lambda fraction, completed, total: progress.report(
            fraction, f"{completed:,} / {total:,} surface voxels"
        ),
    )
    logger.info("      %s surface voxels", f"{surface_count:,}")
    expected_materials = set(mesh.metadata.get("source_materials", {}).values())
    sampled_materials = {voxel.source_material for voxel in model.voxels if voxel.source_material}
    missing_materials = sorted(expected_materials - sampled_materials)
    if missing_materials:
        warning = "Source materials produced no blocks: " + ", ".join(missing_materials)
        warnings = (*warnings, warning)
        logger.warning("      WARNING: %s", warning)
    progress.finish("sample")

    progress.begin("match")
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
    if max_block_types < 0:
        raise ValueError("Maximum block types cannot be negative")
    if max_block_types and len({v.minecraft_block for v in model.voxels}) > max_block_types:
        counts = Counter(v.minecraft_block for v in model.voxels)
        retained = {block for block, _count in counts.most_common(max_block_types)}
        reduced_palette = tuple(entry for entry in palette if entry.block in retained)
        model = match_palette(model, reduced_palette, material_exclusions)
        logger.info("      palette limited to %d block types", max_block_types)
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
    progress.finish("match")

    progress.begin("schematic")
    logger.info("[6/9] Exporting Sponge schematic v3...")
    schematic_path = export_schematic(
        model, output_dir / f"{name}.schem", name=name, data_version=data_version
    )
    progress.finish("schematic")

    progress.begin("materials")
    logger.info("[7/9] Writing material lists...")
    material_paths = export_materials(model, output_dir)
    progress.finish("materials")

    progress.begin("metadata")
    logger.info("[8/9] Writing metadata...")
    metadata_path = export_metadata(
        model,
        output_dir / "metadata.json",
        name=name,
        target_height=height,
        data_version=data_version,
        palette=palette_name,
        rotation={"x": rotate_x, "y": rotate_y, "z": rotate_z},
        pose={
            "name": pose_name or "Custom",
            "bones": pose_rotations or {},
            "hidden_bones": list(hidden_bones),
        } if pose_rotations or hidden_bones else None,
        warnings=warnings,
        voxel_mode=voxel_mode,
        alpha_threshold=alpha_threshold,
        max_block_types=max_block_types,
    )
    progress.finish("metadata")
    preview_paths = ()
    progress.begin("previews")
    logger.info("[9/9] Creating previews...")
    if previews:
        preview_paths = export_previews(model, output_dir, palette, resource_pack)
    else:
        logger.info("      skipped")
    progress.finish("previews")
    progress.save()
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
                voxel_mode=args.voxel_mode,
                alpha_threshold=args.alpha_threshold,
                max_block_types=args.max_block_types,
                hidden_bones=tuple(args.hide_bone),
                resource_pack=args.resource_pack,
            )
    except (FileNotFoundError, ValueError) as exc:
        logging.getLogger("mcvoxel").error("ERROR: %s", exc)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
