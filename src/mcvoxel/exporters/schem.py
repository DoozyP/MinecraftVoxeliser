from __future__ import annotations

import gzip
import io
from pathlib import Path

from nbtlib import ByteArray, Compound, File, Int, IntArray, List, Short, String

from mcvoxel.models import VoxelModel

SCHEMATIC_VERSION = 3


def _encode_varints(values: list[int]) -> list[int]:
    encoded: list[int] = []
    for value in values:
        if value < 0:
            raise ValueError("Palette indices cannot be negative")
        current = value
        while True:
            byte = current & 0x7F
            current >>= 7
            if current:
                byte |= 0x80
            encoded.append(byte if byte < 128 else byte - 256)
            if not current:
                break
    return encoded


def build_schematic_nbt(
    model: VoxelModel, *, name: str, data_version: int
) -> File:
    blocks = sorted({v.minecraft_block for v in model.voxels if v.minecraft_block})
    if any(v.minecraft_block is None for v in model.voxels):
        raise ValueError("All occupied voxels must have a Minecraft block assigned")
    palette_names = ["minecraft:air", *blocks]
    palette = Compound({block: Int(index) for index, block in enumerate(palette_names)})
    palette_index = {block: index for index, block in enumerate(palette_names)}

    volume = model.width * model.height * model.depth
    data = [0] * volume
    for voxel in model.voxels:
        index = voxel.x + voxel.z * model.width + voxel.y * model.width * model.depth
        data[index] = palette_index[voxel.minecraft_block]

    schematic = Compound(
        {
            "Version": Int(SCHEMATIC_VERSION),
            "DataVersion": Int(data_version),
            "Metadata": Compound({"Name": String(name)}),
            "Width": Short(model.width),
            "Height": Short(model.height),
            "Length": Short(model.depth),
            "Offset": IntArray([0, 0, 0]),
            "Blocks": Compound(
                {
                    "Palette": palette,
                    "Data": ByteArray(_encode_varints(data)),
                    "BlockEntities": List[Compound](),
                }
            ),
        }
    )
    return File({"Schematic": schematic}, gzipped=False)


def export_schematic(
    model: VoxelModel, path: str | Path, *, name: str, data_version: int
) -> Path:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    nbt = build_schematic_nbt(model, name=name, data_version=data_version)
    raw = io.BytesIO()
    nbt.write(raw)
    with output_path.open("wb") as target:
        with gzip.GzipFile(filename="", mode="wb", fileobj=target, mtime=0) as compressed:
            compressed.write(raw.getvalue())
    return output_path

