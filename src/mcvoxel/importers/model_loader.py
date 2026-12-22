from __future__ import annotations

from pathlib import Path

import numpy as np
import trimesh

from mcvoxel.importers.gltf_extensions import decoded_model_path
from mcvoxel.models import RigInfo
from mcvoxel.processing.rig import apply_pose_to_scene, rig_info_from_gltf

SUPPORTED_EXTENSIONS = frozenset({".glb", ".gltf", ".obj", ".stl"})


def load_model(
    path: str | Path,
    pose_rotations: dict[str, tuple[float, float, float]] | None = None,
    hidden_bones: tuple[str, ...] = (),
) -> trimesh.Trimesh:
    model_path = Path(path)
    if model_path.suffix.lower() not in SUPPORTED_EXTENSIONS:
        supported = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise ValueError(f"Unsupported model format. Expected one of: {supported}")
    if not model_path.is_file():
        raise FileNotFoundError(f"Model does not exist: {model_path}")
    if (pose_rotations or hidden_bones) and model_path.suffix.lower() not in {".glb", ".gltf"}:
        raise ValueError("Bone posing and hiding require a rigged GLB/glTF model; STL and OBJ have no skeleton")

    try:
        with decoded_model_path(model_path) as load_path:
            loaded = trimesh.load(load_path, force="scene", process=False)
            if pose_rotations or hidden_bones:
                loaded = apply_pose_to_scene(
                    load_path, loaded, pose_rotations or {}, hidden_bones
                )
    except ModuleNotFoundError as exc:
        raise ValueError(
            f"A dependency required to load {model_path.name} is missing: {exc.name}"
        ) from exc
    if not isinstance(loaded, trimesh.Scene):
        loaded = trimesh.Scene(loaded)

    meshes = []
    material_indices: dict[str, int] = {}
    face_uv_sets: list[np.ndarray] = []
    texture_sources: dict[int, object] = {}
    normal_texture_sources: dict[int, object] = {}
    material_colors: dict[int, tuple[int, int, int]] = {}
    transparent_materials: set[int] = set()
    for node_name in sorted(loaded.graph.nodes_geometry):
        transform, geometry_name = loaded.graph[node_name]
        try:
            mesh = loaded.geometry[geometry_name].copy()
        except ModuleNotFoundError as exc:
            raise ValueError(
                f"A dependency required to process {model_path.name} is missing: {exc.name}"
            ) from exc
        mesh.apply_transform(transform)
        if model_path.suffix.lower() == ".stl":
            # STL repeats vertices per triangle. Weld coincident vertices so
            # connectivity checks and solid voxelization see the actual surface.
            mesh.merge_vertices()
        if len(mesh.faces):
            material = getattr(mesh.visual, "material", None)
            material_name = "STL" if model_path.suffix.lower() == ".stl" else (getattr(material, "name", None) or geometry_name)
            material_index = material_indices.setdefault(
                material_name, len(material_indices)
            )
            if material_index not in material_colors:
                color = getattr(material, "diffuse", None)
                if color is None:
                    color = getattr(material, "main_color", None)
                if color is not None and len(color) >= 3:
                    values = np.asarray(color[:3], dtype=np.float64)
                    if np.max(values) <= 1.0:
                        values *= 255.0
                    material_colors[material_index] = tuple(
                        np.clip(np.rint(values), 0, 255).astype(np.uint8)
                    )
            mesh.face_attributes["source_material_index"] = np.full(
                len(mesh.faces), material_index, dtype=np.int32
            )
            uv = getattr(mesh.visual, "uv", None)
            if uv is not None and len(uv) == len(mesh.vertices):
                face_uv_sets.append(np.asarray(uv, dtype=np.float64)[mesh.faces])
            else:
                face_uv_sets.append(np.full((len(mesh.faces), 3, 2), np.nan))
            image = getattr(material, "baseColorTexture", None)
            if image is None:
                image = getattr(material, "image", None)
            if image is not None:
                texture_sources[material_index] = image.copy()
                if "A" in image.getbands():
                    alpha_min, alpha_max = image.getchannel("A").getextrema()
                    if alpha_min < alpha_max or alpha_min < 255:
                        transparent_materials.add(material_index)
            normal_image = getattr(material, "normalTexture", None)
            if normal_image is not None:
                normal_texture_sources[material_index] = normal_image.copy()
            meshes.append(mesh)
    if not meshes:
        raise ValueError(f"Model contains no triangle meshes: {model_path}")

    combined = trimesh.util.concatenate(meshes)
    if combined.is_empty:
        raise ValueError(f"Model contains no usable geometry: {model_path}")
    combined.metadata["source_materials"] = {
        index: name for name, index in material_indices.items()
    }
    combined.metadata["source_face_uv"] = np.concatenate(face_uv_sets, axis=0)
    combined.metadata["source_textures"] = texture_sources
    combined.metadata["source_normal_textures"] = normal_texture_sources
    combined.metadata["source_material_colors"] = material_colors
    combined.metadata["transparent_material_indices"] = tuple(sorted(transparent_materials))
    return combined


def inspect_rig(path: str | Path) -> RigInfo | None:
    model_path = Path(path)
    if model_path.suffix.lower() not in {".glb", ".gltf"}:
        return None
    with decoded_model_path(model_path) as load_path:
        return rig_info_from_gltf(load_path)
