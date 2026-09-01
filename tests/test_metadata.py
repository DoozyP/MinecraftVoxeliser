import json

from mcvoxel.exporters.metadata import export_metadata
from mcvoxel.models import VoxelModel


def test_metadata_count_matches_blocks(tmp_path) -> None:
    model = VoxelModel.from_positions([(0, 0, 0), (0, 1, 0)], "cube.obj").assign_block(
        "minecraft:stone"
    )
    path = export_metadata(
        model, tmp_path / "metadata.json", name="cube", target_height=2, data_version=3953
    )
    metadata = json.loads(path.read_text(encoding="utf-8"))
    assert metadata["total_voxels"] == len(model.voxels)
    assert metadata["dimensions"] == {"width": 1, "height": 2, "depth": 1}

