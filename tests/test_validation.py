import json

from mcvoxel.importers.validation import discover_models, validate_model_files


def test_discover_models_recurses_and_ignores_other_files(tmp_path) -> None:
    nested = tmp_path / "source"
    nested.mkdir()
    model = nested / "scene.glb"
    model.write_bytes(b"placeholder")
    (tmp_path / "notes.txt").write_text("not a model", encoding="utf-8")
    assert discover_models(tmp_path) == (model,)


def test_gltf_validation_reports_missing_external_dependencies(tmp_path) -> None:
    model = tmp_path / "scene.gltf"
    model.write_text(
        json.dumps(
            {
                "asset": {"version": "2.0"},
                "buffers": [{"uri": "scene.bin"}],
                "images": [{"uri": "textures/color.png"}],
            }
        ),
        encoding="utf-8",
    )
    result = validate_model_files(model)
    assert not result.valid
    assert {path.name for path in result.missing} == {"scene.bin", "color.png"}


def test_gltf_validation_accepts_complete_package(tmp_path) -> None:
    textures = tmp_path / "textures"
    textures.mkdir()
    (tmp_path / "scene.bin").write_bytes(b"buffer")
    (textures / "color.png").write_bytes(b"image")
    model = tmp_path / "scene.gltf"
    model.write_text(
        json.dumps(
            {
                "asset": {"version": "2.0"},
                "buffers": [{"uri": "scene.bin"}],
                "images": [{"uri": "textures/color.png"}],
            }
        ),
        encoding="utf-8",
    )
    assert validate_model_files(model).valid
