import json

from mcvoxel.exporters.materials import export_materials
from mcvoxel.models import VoxelModel


def test_material_outputs_equal_total_voxel_count(tmp_path) -> None:
    model = VoxelModel.from_positions([(0, 0, 0), (1, 0, 0)], "two.obj").assign_block(
        "minecraft:green_concrete"
    )
    json_path, csv_path, function_path = export_materials(model, tmp_path)
    counts = json.loads(json_path.read_text(encoding="utf-8"))
    assert sum(counts.values()) == len(model.voxels)
    assert "minecraft:green_concrete,2" in csv_path.read_text(encoding="utf-8")
    assert "give @s minecraft:green_concrete 1" in function_path.read_text(encoding="utf-8")
