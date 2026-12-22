import numpy as np
import trimesh

from mcvoxel.pose_preview import arcball_vector, render_pose_preview, rotation_between


def test_pose_preview_renders_mesh_to_image() -> None:
    mesh = trimesh.creation.box()
    mesh.visual.face_colors = np.tile((80, 170, 110, 255), (len(mesh.faces), 1))
    image = render_pose_preview(mesh, 320, 240)
    assert image.width() == 320
    assert image.height() == 240
    assert image.pixelColor(0, 0).name() == "#101711"
    assert image.pixelColor(160, 120) != image.pixelColor(0, 0)


def test_pose_preview_camera_changes_projection() -> None:
    mesh = trimesh.creation.box(extents=(1.0, 2.0, 3.0))
    first = render_pose_preview(mesh, 200, 160, yaw_degrees=0)
    second = render_pose_preview(mesh, 200, 160, yaw_degrees=90)
    assert first != second


def test_arcball_rotation_starts_from_clicked_model_position() -> None:
    start = arcball_vector(100, 80, 200, 160)
    end = arcball_vector(130, 80, 200, 160)
    rotation = rotation_between(start, end)
    assert np.allclose(rotation @ start, end)
    assert np.allclose(rotation.T @ rotation, np.eye(3))
