from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class Bone:
    name: str
    node_index: int
    parent: str | None
    children: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class RigInfo:
    bones: tuple[Bone, ...]

    @property
    def bone_names(self) -> tuple[str, ...]:
        return tuple(bone.name for bone in self.bones)


@dataclass(frozen=True, slots=True)
class PosePreset:
    name: str
    rotations: dict[str, tuple[float, float, float]]
    hidden_bones: tuple[str, ...] = ()


def load_pose(path: str | Path) -> PosePreset:
    source = Path(path)
    payload = json.loads(source.read_text(encoding="utf-8"))
    rotations = {
        name: tuple(float(value) for value in values)
        for name, values in payload.get("bones", {}).items()
    }
    if any(len(values) != 3 for values in rotations.values()):
        raise ValueError("Every pose bone must contain X, Y, and Z rotation degrees")
    hidden_bones = tuple(str(name) for name in payload.get("hidden_bones", ()))
    return PosePreset(payload.get("name", source.stem), rotations, hidden_bones)


def save_pose(pose: PosePreset, path: str | Path) -> Path:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "name": pose.name,
        "bones": {name: list(values) for name, values in sorted(pose.rotations.items())},
        "hidden_bones": sorted(pose.hidden_bones),
    }
    output.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return output
