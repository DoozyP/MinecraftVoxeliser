from __future__ import annotations

from dataclasses import replace

import numpy as np
import trimesh
from PIL import Image
from scipy.spatial import cKDTree

from mcvoxel.models import Voxel, VoxelModel

NEIGHBOURS = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))


def surface_voxel_indices(model: VoxelModel) -> list[int]:
    occupied = {(v.x, v.y, v.z) for v in model.voxels}
    return [
        index
        for index, voxel in enumerate(model.voxels)
        if any(
            (voxel.x + dx, voxel.y + dy, voxel.z + dz) not in occupied
            for dx, dy, dz in NEIGHBOURS
        )
    ]


def _material_fallback(mesh: trimesh.Trimesh) -> tuple[int, int, int]:
    material = getattr(mesh.visual, "material", None)
    for attribute in ("diffuse", "main_color"):
        value = getattr(material, attribute, None)
        if value is not None and len(value) >= 3:
            return tuple(int(channel) for channel in value[:3])
    return (128, 128, 128)


def _sample_triangle_colors(
    mesh: trimesh.Trimesh,
    closest: np.ndarray,
    triangle_ids: np.ndarray,
) -> np.ndarray:
    triangles = np.asarray(mesh.triangles)[triangle_ids]
    barycentric = trimesh.triangles.points_to_barycentric(triangles, closest)
    face_vertices = np.asarray(mesh.faces)[triangle_ids]
    uv = getattr(mesh.visual, "uv", None)
    material = getattr(mesh.visual, "material", None)
    image = getattr(material, "image", None)
    if image is None:
        image = getattr(material, "baseColorTexture", None)

    if uv is not None and image is not None and len(uv) == len(mesh.vertices):
        vertex_uv = np.asarray(uv, dtype=np.float64)[face_vertices]
        sampled_uv = np.einsum("ij,ijk->ik", barycentric, vertex_uv)
        texture = np.asarray(image.convert("RGB"), dtype=np.uint8)
        height, width = texture.shape[:2]
        # OBJ/glTF UVs originate at the lower left; image rows originate at the top.
        u = np.mod(sampled_uv[:, 0], 1.0)
        v = np.mod(sampled_uv[:, 1], 1.0)
        px = np.clip(np.rint(u * (width - 1)).astype(int), 0, width - 1)
        py = np.clip(np.rint((1.0 - v) * (height - 1)).astype(int), 0, height - 1)
        return texture[py, px]

    vertex_colors = getattr(mesh.visual, "vertex_colors", None)
    if vertex_colors is not None and len(vertex_colors) == len(mesh.vertices):
        rgb = np.asarray(vertex_colors, dtype=np.float64)[face_vertices, :3]
        return np.clip(np.rint(np.einsum("ij,ijk->ik", barycentric, rgb)), 0, 255).astype(
            np.uint8
        )

    return np.tile(np.asarray(_material_fallback(mesh), dtype=np.uint8), (len(closest), 1))


def sample_model_colors(
    mesh: trimesh.Trimesh, model: VoxelModel, *, batch_size: int = 512
) -> tuple[VoxelModel, int]:
    surface_indices = surface_voxel_indices(model)
    if not surface_indices:
        raise ValueError("Voxel model has no surface voxels")
    surface_voxels = [model.voxels[index] for index in surface_indices]
    points = np.asarray([model.sample_position(voxel) for voxel in surface_voxels])

    surface_colors: list[np.ndarray] = []
    surface_materials: list[str | None] = []
    face_material_indices = mesh.face_attributes.get("source_material_index")
    material_names = mesh.metadata.get("source_materials", {})
    for start in range(0, len(points), batch_size):
        batch = points[start : start + batch_size]
        closest, _distance, triangle_ids = trimesh.proximity.closest_point_naive(mesh, batch)
        surface_colors.append(_sample_triangle_colors(mesh, closest, triangle_ids))
        if face_material_indices is None:
            surface_materials.extend([None] * len(triangle_ids))
        else:
            surface_materials.extend(
                material_names.get(int(face_material_indices[triangle_id]))
                for triangle_id in triangle_ids
            )
    sampled = np.concatenate(surface_colors, axis=0)

    colors = np.empty((len(model.voxels), 3), dtype=np.uint8)
    materials: list[str | None] = [None] * len(model.voxels)
    colors[surface_indices] = sampled
    for index, material in zip(surface_indices, surface_materials, strict=True):
        materials[index] = material
    surface_set = set(surface_indices)
    interior_indices = [i for i in range(len(model.voxels)) if i not in surface_set]
    if interior_indices:
        surface_coords = np.asarray(
            [(v.x, v.y, v.z) for v in surface_voxels], dtype=np.float64
        )
        interior_coords = np.asarray(
            [
                (model.voxels[i].x, model.voxels[i].y, model.voxels[i].z)
                for i in interior_indices
            ],
            dtype=np.float64,
        )
        nearest = cKDTree(surface_coords).query(interior_coords, workers=1)[1]
        colors[interior_indices] = sampled[nearest]
        for index, nearest_index in zip(interior_indices, nearest, strict=True):
            materials[index] = surface_materials[int(nearest_index)]

    return (
        replace(
            model,
            voxels=tuple(
                replace(
                    voxel,
                    source_color=tuple(int(c) for c in color),
                    source_material=material,
                )
                for voxel, color, material in zip(
                    model.voxels, colors, materials, strict=True
                )
            ),
        ),
        len(surface_indices),
    )
