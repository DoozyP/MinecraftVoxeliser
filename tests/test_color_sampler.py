import numpy as np
import trimesh
from PIL import Image
from trimesh.visual.material import SimpleMaterial
from trimesh.visual.material import PBRMaterial
from trimesh.visual.texture import TextureVisuals

from mcvoxel.models import VoxelModel
from mcvoxel.processing.color_sampler import sample_model_colors


def test_texture_is_sampled_through_triangle_uv_coordinates() -> None:
    texture = Image.fromarray(
        np.asarray(
            [
                [[255, 0, 0], [0, 0, 255]],
                [[0, 255, 0], [255, 255, 255]],
            ],
            dtype=np.uint8,
        ),
        mode="RGB",
    )
    mesh = trimesh.Trimesh(
        vertices=[[0, 0, 0], [1, 0, 0], [0, 1, 0]],
        faces=[[0, 1, 2]],
        process=False,
    )
    mesh.visual = TextureVisuals(
        uv=np.asarray([[0, 0], [1, 0], [0, 1]], dtype=float),
        material=SimpleMaterial(image=texture),
    )
    model = VoxelModel.from_positions(
        [(0, 0, 0)], "triangle.obj", sample_origin=(0.25, 0.25, 0.0)
    )

    sampled, surface_count = sample_model_colors(mesh, model)

    assert surface_count == 1
    assert sampled.voxels[0].source_color == (96, 191, 64)


def test_gltf_pbr_base_color_texture_is_sampled() -> None:
    texture = Image.fromarray(
        np.asarray([[[10, 20, 30], [40, 50, 60]], [[70, 80, 90], [100, 110, 120]]], dtype=np.uint8),
        mode="RGB",
    )
    mesh = trimesh.Trimesh(
        vertices=[[0, 0, 0], [1, 0, 0], [0, 1, 0]], faces=[[0, 1, 2]], process=False
    )
    mesh.visual = TextureVisuals(
        uv=np.asarray([[0, 0], [1, 0], [0, 1]], dtype=float),
        material=PBRMaterial(baseColorTexture=texture),
    )
    model = VoxelModel.from_positions(
        [(0, 0, 0)], "triangle.gltf", sample_origin=(0.25, 0.25, 0.0)
    )

    sampled, _ = sample_model_colors(mesh, model)

    assert sampled.voxels[0].source_color == (62, 72, 82)


def test_transparent_texture_falls_through_to_opaque_surface() -> None:
    mesh = trimesh.Trimesh(
        vertices=[
            [0, 0, 0], [1, 0, 0], [0, 1, 0],
            [0, 0, 0.1], [1, 0, 0.1], [0, 1, 0.1],
        ],
        faces=[[0, 1, 2], [3, 4, 5]],
        process=False,
    )
    mesh.face_attributes["source_material_index"] = np.asarray([0, 1])
    mesh.metadata["source_materials"] = {0: "head", 1: "eyes"}
    mesh.metadata["transparent_material_indices"] = (1,)
    mesh.metadata["source_face_uv"] = np.asarray(
        [[[0, 0], [1, 0], [0, 1]], [[0, 0], [1, 0], [0, 1]]], dtype=float
    )
    mesh.metadata["source_textures"] = {
        0: Image.new("RGBA", (2, 2), (30, 120, 220, 255)),
        1: Image.new("RGBA", (2, 2), (0, 0, 0, 0)),
    }
    model = VoxelModel.from_positions(
        [(0, 0, 0)], "layered.glb", sample_origin=(0.25, 0.25, 0.1)
    )

    sampled, _ = sample_model_colors(mesh, model)

    assert sampled.voxels[0].source_color == (30, 120, 220)
    assert sampled.voxels[0].source_material == "head"
