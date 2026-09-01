import trimesh

from mcvoxel.processing.normalize import normalize_mesh
from mcvoxel.processing.voxelize import voxelize_mesh


def test_cube_voxelizes_with_positive_bounded_coordinates() -> None:
    mesh = normalize_mesh(trimesh.creation.box(extents=(1, 1, 1)), 20)
    model = voxelize_mesh(mesh, "cube.obj")

    assert 19 <= model.height <= 21
    assert 19 <= model.width <= 21
    assert 19 <= model.depth <= 21
    assert all(v.x >= 0 and v.y >= 0 and v.z >= 0 for v in model.voxels)
    assert all(v.x < model.width for v in model.voxels)
    assert all(v.y < model.height for v in model.voxels)
    assert all(v.z < model.depth for v in model.voxels)


def test_shell_mode_contains_fewer_blocks_than_solid_mode() -> None:
    mesh = trimesh.creation.box(extents=(8, 8, 8))
    solid = voxelize_mesh(mesh, "cube.obj", mode="solid")
    shell = voxelize_mesh(mesh, "cube.obj", mode="shell")
    assert len(shell.voxels) < len(solid.voxels)
