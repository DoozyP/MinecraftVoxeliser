from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, replace
from pathlib import Path


@dataclass(frozen=True, slots=True, order=True)
class Voxel:
    x: int
    y: int
    z: int
    source_color: tuple[int, int, int] | None = None
    source_material: str | None = None
    minecraft_block: str | None = None


@dataclass(frozen=True, slots=True)
class VoxelModel:
    width: int
    height: int
    depth: int
    voxels: tuple[Voxel, ...]
    source_model: str
    sample_origin: tuple[float, float, float] = (0.0, 0.0, 0.0)

    def __post_init__(self) -> None:
        if min(self.width, self.height, self.depth) < 1:
            raise ValueError("Voxel model dimensions must be positive")
        for voxel in self.voxels:
            if not (0 <= voxel.x < self.width):
                raise ValueError(f"Voxel x coordinate is out of bounds: {voxel}")
            if not (0 <= voxel.y < self.height):
                raise ValueError(f"Voxel y coordinate is out of bounds: {voxel}")
            if not (0 <= voxel.z < self.depth):
                raise ValueError(f"Voxel z coordinate is out of bounds: {voxel}")

    @classmethod
    def from_positions(
        cls,
        positions: Iterable[tuple[int, int, int]],
        source_model: str | Path,
        sample_origin: tuple[float, float, float] = (0.0, 0.0, 0.0),
    ) -> "VoxelModel":
        unique = sorted(set(positions), key=lambda p: (p[1], p[2], p[0]))
        if not unique:
            raise ValueError("Voxelisation produced no occupied voxels")
        min_x = min(p[0] for p in unique)
        min_y = min(p[1] for p in unique)
        min_z = min(p[2] for p in unique)
        shifted = [(x - min_x, y - min_y, z - min_z) for x, y, z in unique]
        voxels = tuple(Voxel(x, y, z) for x, y, z in shifted)
        return cls(
            width=max(v.x for v in voxels) + 1,
            height=max(v.y for v in voxels) + 1,
            depth=max(v.z for v in voxels) + 1,
            voxels=voxels,
            source_model=str(source_model),
            sample_origin=sample_origin,
        )

    def assign_block(self, block: str) -> "VoxelModel":
        if ":" not in block:
            raise ValueError("Block must be a namespaced Minecraft resource location")
        return replace(
            self,
            voxels=tuple(replace(voxel, minecraft_block=block) for voxel in self.voxels),
        )

    def sample_position(self, voxel: Voxel) -> tuple[float, float, float]:
        return (
            voxel.x + self.sample_origin[0],
            voxel.y + self.sample_origin[1],
            voxel.z + self.sample_origin[2],
        )
