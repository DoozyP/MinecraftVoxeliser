import numpy as np
import trimesh
from scipy.spatial import cKDTree

from mcvoxel.processing.color_sampler import _closest_points_indexed, _sample_triangle_colors


def test_indexed_closest_points_match_simple_mesh():
    mesh = trimesh.creation.icosphere(subdivisions=2)
    points = np.asarray([[1.4, 0.1, 0.0], [0.0, -1.3, 0.2], [0.1, 0.1, 0.1]])
    tree = cKDTree(mesh.triangles_center)
    closest, distance, faces = _closest_points_indexed(mesh, points, tree, candidates=32)
    exact_closest, exact_distance, _ = trimesh.proximity.closest_point_naive(mesh, points)
    assert np.allclose(distance, exact_distance)
    assert np.allclose(closest, exact_closest)
    assert len(faces) == len(points)


def test_per_material_fallback_colour():
    mesh = trimesh.Trimesh(
        vertices=[[0, 0, 0], [1, 0, 0], [0, 1, 0], [2, 0, 0], [3, 0, 0], [2, 1, 0]],
        faces=[[0, 1, 2], [3, 4, 5]], process=False,
    )
    mesh.face_attributes['source_material_index'] = np.asarray([0, 1])
    mesh.metadata['source_material_colors'] = {0: (10, 20, 30), 1: (200, 210, 220)}
    mesh.metadata['source_face_uv'] = np.full((2, 3, 2), np.nan)
    colors, alpha = _sample_triangle_colors(mesh, np.asarray([[.2, .2, 0], [2.2, .2, 0]]), np.asarray([0, 1]))
    assert colors.tolist() == [[10, 20, 30], [200, 210, 220]]
    assert alpha.tolist() == [255, 255]
