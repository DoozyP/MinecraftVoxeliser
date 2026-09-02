from __future__ import annotations

import json
from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path


@dataclass(frozen=True, slots=True)
class PaletteEntry:
    block: str
    rgb: tuple[int, int, int]
    category: str


def load_palette(name_or_path: str = "pokemon") -> tuple[PaletteEntry, ...]:
    candidate = Path(name_or_path)
    if candidate.is_file():
        payload = json.loads(candidate.read_text(encoding="utf-8"))
    else:
        if name_or_path == "pokemon":
            resource = files("mcvoxel.data").joinpath("pokemon_palette.json")
            payload = json.loads(resource.read_text(encoding="utf-8"))
        elif name_or_path in {"latest-no-gravity", "minecraft-26.2-no-gravity"}:
            resource = files("mcvoxel.data").joinpath("minecraft_26_2_no_gravity.json")
            payload = json.loads(resource.read_text(encoding="utf-8"))
        else:
            resource = files("mcvoxel.data").joinpath("minecraft_palette.json")
            payload = json.loads(resource.read_text(encoding="utf-8"))
            payload = [entry for entry in payload if entry["category"] == name_or_path]
    if not payload:
        raise ValueError(f"Palette is empty or unknown: {name_or_path}")
    entries = tuple(
        PaletteEntry(
            block=entry["block"],
            rgb=tuple(int(channel) for channel in entry["rgb"]),
            category=entry.get("category", "custom"),
        )
        for entry in payload
    )
    if any(len(entry.rgb) != 3 for entry in entries):
        raise ValueError("Every palette RGB value must contain exactly three channels")
    return entries


def save_palette(entries: tuple[PaletteEntry, ...], path: str | Path) -> Path:
    if not entries:
        raise ValueError("A custom palette must contain at least one block")
    blocks = [entry.block for entry in entries]
    if len(blocks) != len(set(blocks)):
        raise ValueError("A custom palette cannot contain duplicate blocks")
    if any(":" not in block for block in blocks):
        raise ValueError("Every block must use a namespaced Minecraft resource location")
    if any(any(channel < 0 or channel > 255 for channel in entry.rgb) for entry in entries):
        raise ValueError("Palette RGB channels must be between 0 and 255")
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    payload = [
        {"block": entry.block, "rgb": list(entry.rgb), "category": entry.category}
        for entry in entries
    ]
    output.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return output
