from dataclasses import replace
from io import BytesIO
from pathlib import Path
import zipfile

from PIL import Image

from mcvoxel.block_textures import BlockTexturePack
from mcvoxel.exporters.preview import _orthographic
from mcvoxel.models import VoxelModel


def test_resource_pack_loads_block_texture(tmp_path: Path) -> None:
    buffer = BytesIO()
    Image.new("RGBA", (16, 16), (12, 34, 56, 255)).save(buffer, "PNG")
    pack_path = tmp_path / "pack.zip"
    with zipfile.ZipFile(pack_path, "w") as archive:
        archive.writestr(
            "assets/minecraft/textures/block/test_block.png", buffer.getvalue()
        )
    texture = BlockTexturePack(pack_path).texture("minecraft:test_block")
    assert texture is not None
    assert texture.getpixel((0, 0)) == (12, 34, 56, 255)


def test_unknown_preview_block_uses_source_colour_not_pink() -> None:
    model = VoxelModel.from_positions([(0, 0, 0)], "test.glb")
    voxel = replace(
        model.voxels[0], source_color=(42, 84, 126), minecraft_block="mod:unknown"
    )
    model = replace(model, voxels=(voxel,))
    image = _orthographic(model, {}, axis="z", reverse=True, scale=1)
    assert image.getpixel((0, 0)) == (42, 84, 126)
