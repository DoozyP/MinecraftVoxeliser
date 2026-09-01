import numpy as np
import trimesh

from mcvoxel.pose_preview import render_pose_preview


def test_pose_preview_renders_mesh_to_image() -> None:
    mesh = trimesh.creation.box()
    mesh.visual.face_colors = np.tile((80, 170, 110, 255), (len(mesh.faces), 1))
    image = render_pose_preview(mesh, 320, 240)
    assert image.width() == 320
    assert image.height() == 240
    assert image.pixelColor(160, 120).name() != "#eef0f3"
