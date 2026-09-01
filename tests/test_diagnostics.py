import trimesh

from mcvoxel.processing.diagnostics import model_warnings


def test_diagnostics_report_transparency_and_open_geometry() -> None:
    mesh = trimesh.Trimesh(
        vertices=[[0, 0, 0], [1, 0, 0], [0, 1, 0]],
        faces=[[0, 1, 2]],
        process=False,
    )
    mesh.metadata["source_materials"] = {2: "eyes"}
    mesh.metadata["transparent_material_indices"] = (2,)
    warnings = model_warnings(mesh, 40)
    assert any("eyes" in warning for warning in warnings)
    assert any("not watertight" in warning for warning in warnings)
