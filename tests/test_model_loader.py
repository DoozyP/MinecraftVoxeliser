from pathlib import Path

from mcvoxel.importers.model_loader import load_model


def test_load_textured_obj_material_path(tmp_path: Path) -> None:
    (tmp_path / "texture.mtl").write_text(
        "newmtl body\nKd 0.2 0.8 0.3\n", encoding="utf-8"
    )
    model = tmp_path / "textured.obj"
    model.write_text(
        "\n".join(
            (
                "mtllib texture.mtl",
                "v 0 0 0",
                "v 1 0 0",
                "v 0 1 0",
                "usemtl body",
                "f 1 2 3",
            )
        )
        + "\n",
        encoding="utf-8",
    )

    mesh = load_model(model)

    assert len(mesh.faces) == 1
