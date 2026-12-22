from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

from mcvoxel.models import PaletteEntry, Voxel, VoxelModel
from mcvoxel.block_textures import BlockTexturePack
from mcvoxel.preview_colors import PREVIEW_BACKGROUND


def _block_colors(palette: tuple[PaletteEntry, ...]) -> dict[str, tuple[int, int, int]]:
    return {entry.block: entry.rgb for entry in palette}


def _orthographic(
    model: VoxelModel,
    colors: dict[str, tuple[int, int, int]],
    *,
    axis: str,
    reverse: bool,
    scale: int = 12,
    texture_pack: BlockTexturePack | None = None,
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
    image = Image.new("RGB", (width * scale, height * scale), PREVIEW_BACKGROUND)
    draw = ImageDraw.Draw(image)
    for (horizontal, y), voxel in selected.items():
        block = voxel.minecraft_block or ""
        texture = texture_pack.texture(block) if texture_pack else None
        color = colors.get(block) or voxel.source_color or (128, 128, 128)
        x0 = horizontal * scale
        y0 = (height - y - 1) * scale
        if texture is not None:
            tile = texture.resize((scale, scale), Image.Resampling.NEAREST).convert("RGB")
            image.paste(tile, (x0, y0))
        else:
            draw.rectangle((x0, y0, x0 + scale - 1, y0 + scale - 1), fill=color)
    return image


def _cube_tile(
    scale: int, color: tuple[int, int, int], texture: Image.Image | None,
) -> Image.Image:
    """Project one block onto three faces lit from above and to the left."""
    size = 2 * scale
    tile = Image.new("RGBA", (size, size))
    pixels = texture.convert("RGB").resize((scale, scale), Image.Resampling.NEAREST) if texture else None
    for x in range(size):
        # Distance from the centre line determines the diamond's top and bottom.
        offset = x + 0.5 - scale
        edge = abs(offset) / 2
        for y in range(size):
            if y + 0.5 < edge or y + 0.5 >= size - edge:
                continue
            depth = y + 0.5 - (scale - edge)
            if depth < 0:
                u, v = int(y + 0.5 + offset / 2), int(y + 0.5 - offset / 2)
                light = 1.0
            else:
                u, v = x % scale, int(depth)
                light = 0.82 if offset < 0 else 0.62
            rgb = pixels.getpixel((u, v)) if pixels else color
            tile.putpixel((x, y), tuple(round(channel * light) for channel in rgb))
    return tile


def _isometric(
    model: VoxelModel,
    colors: dict[str, tuple[int, int, int]],
    scale: int = 6,
    texture_pack: BlockTexturePack | None = None,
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
        "RGB", (max_x - min_x + margin * 2, max_y - min_y + margin * 2), PREVIEW_BACKGROUND
    )
    tiles = {}
    for px, py, voxel in projected:
        block = voxel.minecraft_block or ""
        color = colors.get(block) or voxel.source_color or (128, 128, 128)
        key = (block, color)
        if key not in tiles:
            texture = texture_pack.texture(block) if texture_pack else None
            tiles[key] = _cube_tile(scale, color, texture)
        tile = tiles[key]
        image.paste(tile, (px - min_x + margin - scale, py - min_y + margin - scale), tile)
    return image


def export_previews(
    model: VoxelModel,
    output_dir: str | Path,
    palette: tuple[PaletteEntry, ...],
    resource_pack: str | Path | None = None,
) -> tuple[Path, ...]:
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    colors = _block_colors(palette)
    texture_pack = BlockTexturePack(resource_pack)
    images = {
        "preview_front.png": _orthographic(model, colors, axis="z", reverse=True, texture_pack=texture_pack),
        "preview_back.png": _orthographic(model, colors, axis="z", reverse=False, texture_pack=texture_pack),
        "preview_left.png": _orthographic(model, colors, axis="x", reverse=False, texture_pack=texture_pack),
        "preview_right.png": _orthographic(model, colors, axis="x", reverse=True, texture_pack=texture_pack),
        "preview_iso.png": _isometric(model, colors, texture_pack=texture_pack),
    }
    paths = []
    for filename, image in images.items():
        path = directory / filename
        image.save(path, format="PNG", optimize=False)
        paths.append(path)
    return tuple(paths)
