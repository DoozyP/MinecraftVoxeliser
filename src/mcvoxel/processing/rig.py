from __future__ import annotations

import base64
import math
from pathlib import Path
from urllib.parse import unquote

import numpy as np
import trimesh
from pygltflib import GLTF2

from mcvoxel.models import Bone, RigInfo

COMPONENT_DTYPES = {
    5120: np.int8,
    5121: np.uint8,
    5122: np.int16,
    5123: np.uint16,
    5125: np.uint32,
    5126: np.float32,
}
TYPE_COMPONENTS = {
    "SCALAR": 1,
    "VEC2": 2,
    "VEC3": 3,
    "VEC4": 4,
    "MAT2": 4,
    "MAT3": 9,
    "MAT4": 16,
}


def _buffers(gltf: GLTF2, source: Path) -> list[bytes]:
    result: list[bytes] = []
    binary = gltf.binary_blob()
    for index, buffer in enumerate(gltf.buffers):
        if buffer.uri:
            if buffer.uri.startswith("data:"):
                result.append(base64.b64decode(buffer.uri.split(",", 1)[1]))
            else:
                result.append((source.parent / unquote(buffer.uri)).read_bytes())
        elif index == 0 and binary is not None:
            result.append(binary)
        else:
            raise ValueError(f"Unable to resolve glTF buffer {index}")
    return result


def _accessor_array(gltf: GLTF2, buffers: list[bytes], index: int) -> np.ndarray:
    accessor = gltf.accessors[index]
    dtype = np.dtype(COMPONENT_DTYPES[accessor.componentType]).newbyteorder("<")
    components = TYPE_COMPONENTS[accessor.type]
    if accessor.bufferView is None:
        array = np.zeros((accessor.count, components), dtype=dtype)
    else:
        view = gltf.bufferViews[accessor.bufferView]
        offset = (view.byteOffset or 0) + (accessor.byteOffset or 0)
        stride = view.byteStride or dtype.itemsize * components
        array = np.ndarray(
            shape=(accessor.count, components),
            dtype=dtype,
            buffer=buffers[view.buffer],
            offset=offset,
            strides=(stride, dtype.itemsize),
        ).copy()
    if accessor.sparse is not None and accessor.sparse.count:
        sparse = accessor.sparse
        index_view = gltf.bufferViews[sparse.indices.bufferView]
        index_dtype = np.dtype(COMPONENT_DTYPES[sparse.indices.componentType]).newbyteorder("<")
        index_offset = (index_view.byteOffset or 0) + (sparse.indices.byteOffset or 0)
        sparse_indices = np.frombuffer(
            buffers[index_view.buffer], dtype=index_dtype, count=sparse.count, offset=index_offset
        ).astype(np.int64)
        value_view = gltf.bufferViews[sparse.values.bufferView]
        value_offset = (value_view.byteOffset or 0) + (sparse.values.byteOffset or 0)
        sparse_values = np.frombuffer(
            buffers[value_view.buffer],
            dtype=dtype,
            count=sparse.count * components,
            offset=value_offset,
        ).reshape(sparse.count, components)
        array[sparse_indices] = sparse_values
    if accessor.normalized and np.issubdtype(dtype, np.integer):
        if np.issubdtype(dtype, np.unsignedinteger):
            array = array.astype(np.float64) / np.iinfo(dtype).max
        else:
            array = np.maximum(array.astype(np.float64) / np.iinfo(dtype).max, -1.0)
    return array


def _quaternion_matrix(rotation: list[float] | tuple[float, ...] | None) -> np.ndarray:
    x, y, z, w = rotation or (0.0, 0.0, 0.0, 1.0)
    return trimesh.transformations.quaternion_matrix((w, x, y, z))


def _node_local_matrix(node, delta: tuple[float, float, float] | None = None) -> np.ndarray:  # type: ignore[no-untyped-def]
    if node.matrix:
        base = np.asarray(node.matrix, dtype=np.float64).reshape(4, 4).T
        if not delta:
            return base
        # trimesh decomposition order isn't convenient for this path; matrix nodes
        # are uncommon for joints, so apply a local delta directly.
        return base @ trimesh.transformations.euler_matrix(
            *(math.radians(value) for value in delta), axes="sxyz"
        )
    translation = np.eye(4)
    translation[:3, 3] = node.translation or (0.0, 0.0, 0.0)
    rotation = _quaternion_matrix(node.rotation)
    if delta:
        rotation = rotation @ trimesh.transformations.euler_matrix(
            *(math.radians(value) for value in delta), axes="sxyz"
        )
    scale = np.eye(4)
    scale[np.diag_indices(3)] = node.scale or (1.0, 1.0, 1.0)
    return translation @ rotation @ scale


def _parents(gltf: GLTF2) -> dict[int, int]:
    return {
        child: parent
        for parent, node in enumerate(gltf.nodes)
        for child in (node.children or ())
    }


def _global_matrices(
    gltf: GLTF2, rotations: dict[str, tuple[float, float, float]]
) -> list[np.ndarray]:
    parents = _parents(gltf)
    cache: dict[int, np.ndarray] = {}

    def global_matrix(index: int) -> np.ndarray:
        if index in cache:
            return cache[index]
        node = gltf.nodes[index]
        local = _node_local_matrix(node, rotations.get(node.name or ""))
        cache[index] = global_matrix(parents[index]) @ local if index in parents else local
        return cache[index]

    return [global_matrix(index) for index in range(len(gltf.nodes))]


def rig_info_from_gltf(path: str | Path) -> RigInfo | None:
    gltf = GLTF2().load(str(path))
    if not gltf.skins:
        return None
    parents = _parents(gltf)
    joint_set = {joint for skin in gltf.skins for joint in skin.joints}
    names = {
        index: gltf.nodes[index].name or f"Bone_{index}" for index in joint_set
    }
    bones = []
    for index in sorted(joint_set):
        children = tuple(
            names[child]
            for child in (gltf.nodes[index].children or ())
            if child in joint_set
        )
        parent = names.get(parents.get(index))
        bones.append(Bone(names[index], index, parent, children))
    return RigInfo(tuple(bones))


def apply_pose_to_scene(
    path: str | Path,
    scene: trimesh.Scene,
    rotations: dict[str, tuple[float, float, float]],
    hidden_bones: tuple[str, ...] = (),
) -> trimesh.Scene:
    if not rotations and not hidden_bones:
        return scene
    source = Path(path)
    gltf = GLTF2().load(str(source))
    if not gltf.skins:
        raise ValueError("This model has no skeleton and cannot be posed")
    rig = rig_info_from_gltf(source)
    known_bones = set(rig.bone_names if rig else ())
    unknown = sorted((set(rotations) | set(hidden_bones)) - known_bones)
    if unknown:
        raise ValueError(f"Pose references unknown bones: {', '.join(unknown)}")
    buffers = _buffers(gltf, source)
    globals_posed = _global_matrices(gltf, rotations)
    globals_rest = _global_matrices(gltf, {})
    hidden_node_indices: set[int] = set()
    if hidden_bones:
        named_nodes = {node.name or f"Bone_{index}": index for index, node in enumerate(gltf.nodes)}

        def include_descendants(index: int) -> None:
            hidden_node_indices.add(index)
            for child in gltf.nodes[index].children or ():
                include_descendants(child)

        for name in hidden_bones:
            include_descendants(named_nodes[name])
    geometry_names = list(scene.geometry)
    geometry_cursor = 0

    for node in gltf.nodes:
        if node.mesh is None or node.skin is None:
            continue
        skin = gltf.skins[node.skin]
        if skin.inverseBindMatrices is None:
            inverse_bind = np.asarray(
                [np.linalg.inv(_global_matrices(gltf, {})[joint]) for joint in skin.joints]
            )
        else:
            inverse_bind = _accessor_array(
                gltf, buffers, skin.inverseBindMatrices
            ).reshape(-1, 4, 4).transpose(0, 2, 1)
        rest_joint_matrices = np.asarray(
            [globals_rest[joint] @ inverse_bind[index] for index, joint in enumerate(skin.joints)]
        )
        # Exporters differ in whether inverse bind matrices include the mesh
        # node transform. Deriving the bind-space matrix from the skin itself
        # keeps a zero pose identical for both conventions.
        bind_space = rest_joint_matrices[0]
        bind_space_inverse = np.linalg.inv(bind_space)
        joint_matrices = np.asarray(
            [
                bind_space_inverse
                @ (globals_posed[joint] @ inverse_bind[index])
                @ np.linalg.inv(rest_joint_matrices[index])
                @ bind_space
                for index, joint in enumerate(skin.joints)
            ]
        )
        for primitive in gltf.meshes[node.mesh].primitives:
            if geometry_cursor >= len(geometry_names):
                raise ValueError("Unable to map glTF primitives to loaded mesh geometry")
            geometry = scene.geometry[geometry_names[geometry_cursor]]
            geometry_cursor += 1
            attributes = primitive.attributes
            if attributes.POSITION is None or attributes.JOINTS_0 is None or attributes.WEIGHTS_0 is None:
                continue
            positions = _accessor_array(gltf, buffers, attributes.POSITION).astype(np.float64)
            joints = _accessor_array(gltf, buffers, attributes.JOINTS_0).astype(np.int64)
            weights = _accessor_array(gltf, buffers, attributes.WEIGHTS_0).astype(np.float64)
            totals = weights.sum(axis=1, keepdims=True)
            weights = np.divide(weights, totals, out=np.zeros_like(weights), where=totals != 0)
            homogeneous = np.column_stack((positions, np.ones(len(positions))))
            transformed = np.zeros((len(positions), 4), dtype=np.float64)
            for slot in range(joints.shape[1]):
                matrices = joint_matrices[joints[:, slot]]
                slot_positions = np.einsum("nij,nj->ni", matrices, homogeneous)
                transformed += slot_positions * weights[:, slot, None]
            unweighted = totals[:, 0] == 0
            transformed[unweighted] = homogeneous[unweighted]
            if len(geometry.vertices) != len(transformed):
                raise ValueError("Pose vertex count does not match loaded mesh geometry")
            geometry.vertices = transformed[:, :3]
            if hidden_node_indices:
                joint_nodes = np.asarray(skin.joints, dtype=np.int64)[joints]
                hidden_influences = np.isin(joint_nodes, tuple(hidden_node_indices))
                hidden_weight = np.sum(weights * hidden_influences, axis=1)
                hidden_vertices = hidden_weight >= 0.5
                keep_faces = ~np.any(hidden_vertices[np.asarray(geometry.faces)], axis=1)
                geometry.update_faces(keep_faces)
                geometry.remove_unreferenced_vertices()
    return scene
