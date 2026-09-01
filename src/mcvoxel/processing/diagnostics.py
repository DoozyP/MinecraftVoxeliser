from __future__ import annotations

import trimesh
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components


def model_warnings(mesh: trimesh.Trimesh, target_height: int) -> tuple[str, ...]:
    warnings: list[str] = []
    materials = mesh.metadata.get("source_materials", {})
    transparent = mesh.metadata.get("transparent_material_indices", ())
    if transparent:
        names = [materials.get(index, f"material {index}") for index in transparent]
        warnings.append(
            "Transparent texture areas detected and will fall through to opaque surfaces: "
            + ", ".join(names)
        )
    if not mesh.is_watertight:
        warnings.append(
            "Model is not watertight; Solid mode may close intentional gaps. Try Shell mode if parts merge."
        )
    adjacency = np.asarray(mesh.face_adjacency)
    if len(adjacency):
        rows = np.concatenate((adjacency[:, 0], adjacency[:, 1]))
        columns = np.concatenate((adjacency[:, 1], adjacency[:, 0]))
        graph = coo_matrix((np.ones(len(rows)), (rows, columns)), shape=(len(mesh.faces), len(mesh.faces)))
        component_count, labels = connected_components(graph, directed=False)
    else:
        component_count, labels = len(mesh.faces), np.arange(len(mesh.faces))
    if component_count > 1:
        warnings.append(f"Model contains {component_count} disconnected geometry components.")
    source_height = float(mesh.extents[1])
    if source_height > 0:
        scale = target_height / source_height
        tiny = 0
        for label in range(component_count):
            face_ids = np.flatnonzero(labels == label)
            vertex_ids = np.unique(mesh.faces[face_ids])
            extents = np.ptp(mesh.vertices[vertex_ids], axis=0)
            tiny += min(extents) * scale < 0.75
        if tiny:
            warnings.append(
                f"{tiny} thin component(s) are smaller than one block and may disappear or thicken."
            )
    return tuple(warnings)
