import numpy as np
import trimesh

from mcvoxel.processing.orient import rotate_mesh


def test_rotate_x_90_exchanges_y_and_z_extents() -> None:
    mesh = trimesh.creation.box(extents=(2, 4, 6))
    rotated = rotate_mesh(mesh, rotate_x=90)
    assert np.allclose(rotated.extents, (2, 6, 4))


def test_rotate_z_90_exchanges_x_and_y_extents() -> None:
    mesh = trimesh.creation.box(extents=(2, 4, 6))
    rotated = rotate_mesh(mesh, rotate_z=90)
    assert np.allclose(rotated.extents, (4, 2, 6))
