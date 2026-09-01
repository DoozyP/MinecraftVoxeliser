import gzip

from nbtlib import File

from mcvoxel.exporters.schem import export_schematic
from mcvoxel.models import VoxelModel


def _model() -> VoxelModel:
    return VoxelModel.from_positions(
        [(0, 0, 0), (1, 0, 0), (1, 1, 0)], "synthetic.obj"
    ).assign_block("minecraft:stone")


def test_schematic_has_v3_shape_and_matching_dimensions(tmp_path) -> None:
    path = export_schematic(_model(), tmp_path / "test.schem", name="test", data_version=3953)
    with gzip.open(path, "rb") as stream:
        root = File.parse(stream)["Schematic"]

    assert int(root["Version"]) == 3
    assert int(root["Width"]) == 2
    assert int(root["Height"]) == 2
    assert int(root["Length"]) == 1
    assert int(root["Blocks"]["Palette"]["minecraft:air"]) == 0
    assert int(root["Blocks"]["Palette"]["minecraft:stone"]) == 1
    assert len(root["Blocks"]["Data"]) == 4


def test_schematic_output_is_byte_for_byte_deterministic(tmp_path) -> None:
    first = export_schematic(_model(), tmp_path / "a.schem", name="same", data_version=3953)
    second = export_schematic(_model(), tmp_path / "b.schem", name="same", data_version=3953)
    assert first.read_bytes() == second.read_bytes()

