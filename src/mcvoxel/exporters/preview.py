from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

from mcvoxel.models import PaletteEntry, Voxel, VoxelModel


def _block_colors(palette: tuple[PaletteEntry, ...]) -> dict[str, tuple[int, int, int]]:
    return {entry.block: entry.rgb for entry in palette}


def _orthographic(
    model: VoxelModel,
    colors: dict[str, tuple[int, int, int]],
    *,
    axis: str,
    reverse: bool,
    scale: int = 12,
) -> Image.Image:
    if axis == "z":
        width, height = model.width, model.height
        key = lambda v: (v.x, v.y)
        depth = lambda v: v.z
    else:
        width, height = model.depth, model.height
        key = lambda v: (v.z, v.y)
        depth = lambda v: v.x
    selected: dict[tuple[int, int], Voxel] = {}
    ordered = sorted(model.voxels, key=depth, reverse=reverse)
    for voxel in ordered:
        selected.setdefault(key(voxel), voxel)
    image = Image.new("RGB", (width * scale, height * scale), (238, 240, 243))
    draw = ImageDraw.Draw(image)
    for (horizontal, y), voxel in selected.items():
        color = colors.get(voxel.minecraft_block or "", (255, 0, 255))
        x0 = horizontal * scale
        y0 = (height - y - 1) * scale
        draw.rectangle((x0, y0, x0 + scale - 1, y0 + scale - 1), fill=color)
    return image


def _isometric(
    model: VoxelModel,
    colors: dict[str, tuple[int, int, int]],
    scale: int = 6,
) -> Image.Image:
    projected = []
    for voxel in sorted(model.voxels, key=lambda v: (v.x + v.z, v.y)):
        px = (voxel.x - voxel.z) * scale
        py = (voxel.x + voxel.z) * scale // 2 - voxel.y * scale
        projected.append((px, py, voxel))
    min_x = min(item[0] for item in projected)
    max_x = max(item[0] for item in projected)
    min_y = min(item[1] for item in projected)
    max_y = max(item[1] for item in projected)
    margin = scale * 3
    image = Image.new(
        "RGB", (max_x - min_x + margin * 2 + scale, max_y - min_y + margin * 2 + scale), (238, 240, 243)
    )
    draw = ImageDraw.Draw(image)
    for px, py, voxel in projected:
        color = colors.get(voxel.minecraft_block or "", (255, 0, 255))
        x = px - min_x + margin
        y = py - min_y + margin
        draw.rectangle((x, y, x + scale, y + scale), fill=color)
    return image


def export_previews(
    model: VoxelModel, output_dir: str | Path, palette: tuple[PaletteEntry, ...]
) -> tuple[Path, ...]:
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    colors = _block_colors(palette)
    images = {
        "preview_front.png": _orthographic(model, colors, axis="z", reverse=True),
        "preview_back.png": _orthographic(model, colors, axis="z", reverse=False),
        "preview_left.png": _orthographic(model, colors, axis="x", reverse=False),
        "preview_right.png": _orthographic(model, colors, axis="x", reverse=True),
        "preview_iso.png": _isometric(model, colors),
    }
    paths = []
    for filename, image in images.items():
        path = directory / filename
        image.save(path, format="PNG", optimize=False)
        paths.append(path)
    return tuple(paths)
