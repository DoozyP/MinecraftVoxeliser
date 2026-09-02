from __future__ import annotations

from dataclasses import replace

import numpy as np
import trimesh
from PIL import Image
from scipy.spatial import cKDTree
from collections.abc import Callable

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


def _outward_vectors(model: VoxelModel, voxels: list[Voxel]) -> np.ndarray:
    occupied = {(v.x, v.y, v.z) for v in model.voxels}
    vectors = []
    for voxel in voxels:
        vector = np.sum(
            [
                np.asarray((dx, dy, dz), dtype=np.float64)
                for dx, dy, dz in NEIGHBOURS
                if (voxel.x + dx, voxel.y + dy, voxel.z + dz) not in occupied
            ],
            axis=0,
        )
        length = np.linalg.norm(vector)
        vectors.append(vector / length if length else vector)
    return np.asarray(vectors)


def _prefer_visible_triangles(
    mesh: trimesh.Trimesh,
    points: np.ndarray,
    closest: np.ndarray,
    triangle_ids: np.ndarray,
    outward: np.ndarray,
    face_tree: cKDTree,
) -> tuple[np.ndarray, np.ndarray]:
    alignment = np.einsum("ij,ij->i", np.asarray(mesh.face_normals)[triangle_ids], outward)
    wrong_side = np.flatnonzero(alignment < -0.15)
    if not len(wrong_side):
        return closest, triangle_ids
    candidate_count = min(12, len(mesh.faces))
    _distances, candidates = face_tree.query(points[wrong_side], k=candidate_count)
    candidates = np.asarray(candidates).reshape(len(wrong_side), candidate_count)
    for row, point_index in enumerate(wrong_side):
        ids = candidates[row]
        repeated = np.repeat(points[point_index][None, :], candidate_count, axis=0)
        candidate_points = trimesh.triangles.closest_point(mesh.triangles[ids], repeated)
        distances = np.linalg.norm(candidate_points - repeated, axis=1)
        facing = np.asarray(mesh.face_normals)[ids] @ outward[point_index]
        score = distances + np.maximum(0.0, -facing) * 1.5
        choice = int(np.argmin(score))
        if score[choice] < np.linalg.norm(closest[point_index] - points[point_index]) + 1.5:
            closest[point_index] = candidate_points[choice]
            triangle_ids[point_index] = ids[choice]
    return closest, triangle_ids


def _material_fallback(mesh: trimesh.Trimesh) -> tuple[int, int, int]:
    material = getattr(mesh.visual, "material", None)
    for attribute in ("diffuse", "main_color"):
        value = getattr(material, attribute, None)
        if value is not None and len(value) >= 3:
            return tuple(int(channel) for channel in value[:3])
    return (128, 128, 128)


def _sample_texture_bilinear(image: Image.Image, uv: np.ndarray) -> np.ndarray:
    texture = np.asarray(image.convert("RGBA"), dtype=np.float64)
    height, width = texture.shape[:2]
    px = np.mod(uv[:, 0], 1.0) * (width - 1)
    py = (1.0 - np.mod(uv[:, 1], 1.0)) * (height - 1)
    x0, y0 = np.floor(px).astype(int), np.floor(py).astype(int)
    x1, y1 = np.minimum(x0 + 1, width - 1), np.minimum(y0 + 1, height - 1)
    fx, fy = (px - x0)[:, None], (py - y0)[:, None]
    top = texture[y0, x0] * (1 - fx) + texture[y0, x1] * fx
    bottom = texture[y1, x0] * (1 - fx) + texture[y1, x1] * fx
    return np.clip(np.rint(top * (1 - fy) + bottom * fy), 0, 255).astype(np.uint8)


def _sample_triangle_colors(
    mesh: trimesh.Trimesh,
    closest: np.ndarray,
    triangle_ids: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    triangles = np.asarray(mesh.triangles)[triangle_ids]
    barycentric = trimesh.triangles.points_to_barycentric(triangles, closest)
    face_vertices = np.asarray(mesh.faces)[triangle_ids]
    face_uv = mesh.metadata.get("source_face_uv")
    textures = mesh.metadata.get("source_textures", {})
    material_indices = mesh.face_attributes.get("source_material_index")
    colors = np.zeros((len(closest), 3), dtype=np.uint8)
    alpha = np.full(len(closest), 255, dtype=np.uint8)
    textured = np.zeros(len(closest), dtype=bool)
    if face_uv is not None and material_indices is not None:
        sampled_uv = np.einsum("ij,ijk->ik", barycentric, np.asarray(face_uv)[triangle_ids])
        sampled_materials = np.asarray(material_indices)[triangle_ids]
        for material_index in np.unique(sampled_materials):
            image = textures.get(int(material_index))
            selected = sampled_materials == material_index
            if image is None or not np.isfinite(sampled_uv[selected]).all():
                continue
            sampled = _sample_texture_bilinear(image, sampled_uv[selected])
            colors[selected] = sampled[:, :3]
            alpha[selected] = sampled[:, 3]
            textured[selected] = True

    uv = getattr(mesh.visual, "uv", None)
    material = getattr(mesh.visual, "material", None)
    image = getattr(material, "image", None) or getattr(material, "baseColorTexture", None)
    if np.any(~textured) and uv is not None and image is not None and len(uv) == len(mesh.vertices):
        selected = ~textured
        vertex_uv = np.asarray(uv, dtype=np.float64)[face_vertices[selected]]
        sampled_uv = np.einsum("ij,ijk->ik", barycentric[selected], vertex_uv)
        sampled = _sample_texture_bilinear(image, sampled_uv)
        colors[selected], alpha[selected] = sampled[:, :3], sampled[:, 3]
        textured[selected] = True

    vertex_colors = getattr(mesh.visual, "vertex_colors", None)
    if vertex_colors is not None and len(vertex_colors) == len(mesh.vertices):
        rgb = np.asarray(vertex_colors, dtype=np.float64)[face_vertices, :3]
        selected = ~textured
        colors[selected] = np.clip(
            np.rint(np.einsum("ij,ijk->ik", barycentric[selected], rgb[selected])), 0, 255
        ).astype(np.uint8)
        textured[selected] = True

    colors[~textured] = _material_fallback(mesh)
    return colors, alpha


def sample_model_colors(
    mesh: trimesh.Trimesh,
    model: VoxelModel,
    *,
    batch_size: int = 512,
    alpha_threshold: int = 16,
    progress_callback: Callable[[float, int, int], None] | None = None,
) -> tuple[VoxelModel, int]:
    surface_indices = surface_voxel_indices(model)
    if not surface_indices:
        raise ValueError("Voxel model has no surface voxels")
    surface_voxels = [model.voxels[index] for index in surface_indices]
    points = np.asarray([model.sample_position(voxel) for voxel in surface_voxels])
    outward_vectors = _outward_vectors(model, surface_voxels)
    face_tree = cKDTree(np.asarray(mesh.triangles_center))

    surface_colors: list[np.ndarray] = []
    surface_materials: list[str | None] = []
    face_material_indices = mesh.face_attributes.get("source_material_index")
    material_names = mesh.metadata.get("source_materials", {})
    transparent_materials = set(mesh.metadata.get("transparent_material_indices", ()))
    opaque_face_ids = (
        np.asarray(
            [
                index
                for index, material_index in enumerate(face_material_indices)
                if int(material_index) not in transparent_materials
            ],
            dtype=np.int64,
        )
        if face_material_indices is not None
        else np.arange(len(mesh.faces))
    )
    opaque_mesh = (
        trimesh.Trimesh(vertices=mesh.vertices, faces=mesh.faces[opaque_face_ids], process=False)
        if len(opaque_face_ids)
        else None
    )
    for start in range(0, len(points), batch_size):
        batch = points[start : start + batch_size]
        closest, _distance, triangle_ids = trimesh.proximity.closest_point_naive(mesh, batch)
        closest, triangle_ids = _prefer_visible_triangles(
            mesh,
            batch,
            closest,
            triangle_ids,
            outward_vectors[start : start + batch_size],
            face_tree,
        )
        colors, alpha = _sample_triangle_colors(mesh, closest, triangle_ids)
        transparent = alpha < alpha_threshold
        if np.any(transparent) and opaque_mesh is not None:
            fallback_closest, _fallback_distance, fallback_ids = trimesh.proximity.closest_point_naive(
                opaque_mesh, batch[transparent]
            )
            original_ids = opaque_face_ids[fallback_ids]
            fallback_colors, _fallback_alpha = _sample_triangle_colors(
                mesh, fallback_closest, original_ids
            )
            colors[transparent] = fallback_colors
            triangle_ids[transparent] = original_ids
        surface_colors.append(colors)
        if face_material_indices is None:
            surface_materials.extend([None] * len(triangle_ids))
        else:
            surface_materials.extend(
                material_names.get(int(face_material_indices[triangle_id]))
                for triangle_id in triangle_ids
            )
        if progress_callback:
            completed = min(start + len(batch), len(points))
            progress_callback(completed / len(points), completed, len(points))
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
