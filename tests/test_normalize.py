import numpy as np
import trimesh

from mcvoxel.processing.normalize import normalize_mesh


def test_normalize_preserves_aspect_ratio_centres_and_sets_bottom() -> None:
    mesh = trimesh.creation.box(extents=(2.0, 4.0, 6.0))
    mesh.apply_translation((10.0, -3.0, 20.0))
    result = normalize_mesh(mesh, 20)

    assert np.allclose(result.extents, (10.0, 20.0, 30.0))
    assert np.isclose(result.bounds[0, 1], 0.0)
    assert np.isclose(result.centroid[0], 0.0)
    assert np.isclose(result.centroid[2], 0.0)


def test_normalize_rejects_excessive_height() -> None:
    mesh = trimesh.creation.box()
    try:
        normalize_mesh(mesh, 257)
    except ValueError as exc:
        assert "256" in str(exc)
    else:
        raise AssertionError("Expected height limit to be enforced")

