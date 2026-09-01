from __future__ import annotations

from pathlib import Path

import numpy as np
import trimesh

from mcvoxel.importers.gltf_extensions import decoded_model_path
from mcvoxel.models import RigInfo
from mcvoxel.processing.rig import apply_pose_to_scene, rig_info_from_gltf

SUPPORTED_EXTENSIONS = frozenset({".glb", ".gltf", ".obj"})


def load_model(
    path: str | Path,
    pose_rotations: dict[str, tuple[float, float, float]] | None = None,
) -> trimesh.Trimesh:
    model_path = Path(path)
    if model_path.suffix.lower() not in SUPPORTED_EXTENSIONS:
        supported = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise ValueError(f"Unsupported model format. Expected one of: {supported}")
    if not model_path.is_file():
        raise FileNotFoundError(f"Model does not exist: {model_path}")

    try:
        with decoded_model_path(model_path) as load_path:
            loaded = trimesh.load(load_path, force="scene", process=False)
            if pose_rotations:
                loaded = apply_pose_to_scene(load_path, loaded, pose_rotations)
    except ModuleNotFoundError as exc:
        raise ValueError(
            f"A dependency required to load {model_path.name} is missing: {exc.name}"
        ) from exc
    if not isinstance(loaded, trimesh.Scene):
        loaded = trimesh.Scene(loaded)

    meshes = []
    material_indices: dict[str, int] = {}
    for node_name in sorted(loaded.graph.nodes_geometry):
        transform, geometry_name = loaded.graph[node_name]
        try:
            mesh = loaded.geometry[geometry_name].copy()
        except ModuleNotFoundError as exc:
            raise ValueError(
                f"A dependency required to process {model_path.name} is missing: {exc.name}"
            ) from exc
        mesh.apply_transform(transform)
        if len(mesh.faces):
            material = getattr(mesh.visual, "material", None)
            material_name = getattr(material, "name", None) or geometry_name
            material_index = material_indices.setdefault(
                material_name, len(material_indices)
            )
            mesh.face_attributes["source_material_index"] = np.full(
                len(mesh.faces), material_index, dtype=np.int32
            )
            meshes.append(mesh)
    if not meshes:
        raise ValueError(f"Model contains no triangle meshes: {model_path}")

    combined = trimesh.util.concatenate(meshes)
    if combined.is_empty:
        raise ValueError(f"Model contains no usable geometry: {model_path}")
    combined.metadata["source_materials"] = {
        index: name for name, index in material_indices.items()
    }
    return combined


def inspect_rig(path: str | Path) -> RigInfo | None:
    model_path = Path(path)
    with decoded_model_path(model_path) as load_path:
        return rig_info_from_gltf(load_path)
