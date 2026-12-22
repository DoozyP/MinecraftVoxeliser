import os
from pathlib import Path

import pytest

from mcvoxel.importers.model_loader import inspect_rig, load_model
from mcvoxel.models import PosePreset, load_pose, save_pose


def test_pose_json_round_trip(tmp_path: Path) -> None:
    expected = PosePreset(
        "Wave", {"LArm": (10.0, -20.0, 35.0)}, ("LForeArm",)
    )
    path = save_pose(expected, tmp_path / "wave.json")
    assert load_pose(path) == expected


def _rig_model(number: int) -> Path:
    root = os.environ.get("MCVOXEL_RIG_MODELS")
    if not root:
        pytest.skip("Set MCVOXEL_RIG_MODELS to the optional GLB fixture directory")
    path = Path(root) / f"{number}.glb"
    if not path.is_file():
        pytest.skip(f"Missing optional rig fixture: {path.name}")
    return path


@pytest.mark.parametrize("number, minimum_bones", [(5, 30), (8, 30), (9, 40)])
def test_pokemon_api_models_expose_reusable_rigs(number: int, minimum_bones: int) -> None:
    rig = inspect_rig(_rig_model(number))
    assert rig is not None
    assert len(rig.bones) >= minimum_bones


@pytest.mark.parametrize("number", [5, 8, 9])
def test_zero_pose_preserves_model_bounds(number: int) -> None:
    path = _rig_model(number)
    rig = inspect_rig(path)
    assert rig is not None
    resting = load_model(path)
    posed = load_model(path, {rig.bone_names[0]: (0.0, 0.0, 0.0)})
    assert abs(resting.bounds - posed.bounds).max() < 0.00001


def test_hidden_bone_removes_its_weighted_geometry() -> None:
    path = _rig_model(16)
    visible = load_model(path)
    hidden = load_model(path, hidden_bones=("049 LShoulder",))
    assert len(hidden.faces) < len(visible.faces)
