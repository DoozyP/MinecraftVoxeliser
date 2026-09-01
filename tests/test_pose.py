from pathlib import Path

from mcvoxel.importers.model_loader import inspect_rig, load_model
from mcvoxel.models import PosePreset, load_pose, save_pose


def test_pose_json_round_trip(tmp_path: Path) -> None:
    expected = PosePreset(
        "Wave", {"LArm": (10.0, -20.0, 35.0)}, ("LForeArm",)
    )
    path = save_pose(expected, tmp_path / "wave.json")
    assert load_pose(path) == expected


def test_pokemon_api_models_expose_reusable_rigs() -> None:
    model_root = Path(r"C:\Users\joshn\Documents\Repo\Pokemon\assets-main\models\opt\regular")
    for number, minimum_bones in ((5, 30), (8, 30), (9, 40)):
        path = model_root / f"{number}.glb"
        if not path.is_file():
            continue
        rig = inspect_rig(path)
        assert rig is not None
        assert len(rig.bones) >= minimum_bones


def test_zero_pose_preserves_model_bounds() -> None:
    root = Path(r"C:\Users\joshn\Documents\Repo\Pokemon\assets-main\models\opt\regular")
    for number in (5, 8, 9):
        path = root / f"{number}.glb"
        if not path.is_file():
            continue
        rig = inspect_rig(path)
        resting = load_model(path)
        posed = load_model(path, {rig.bone_names[0]: (0.0, 0.0, 0.0)})
        assert abs(resting.bounds - posed.bounds).max() < 0.00001


def test_hidden_bone_removes_its_weighted_geometry() -> None:
    path = Path(r"C:\Users\joshn\Documents\Repo\Pokemon\assets-main\models\opt\regular\16.glb")
    if not path.is_file():
        return
    visible = load_model(path)
    hidden = load_model(path, hidden_bones=("049 LShoulder",))
    assert len(hidden.faces) < len(visible.faces)
