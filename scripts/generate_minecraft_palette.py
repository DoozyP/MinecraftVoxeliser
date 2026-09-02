from __future__ import annotations

import argparse
import json
import zipfile
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image


GRAVITY_BLOCKS = {
    "sand", "red_sand", "gravel", "suspicious_sand", "suspicious_gravel",
    "anvil", "chipped_anvil", "damaged_anvil", "dragon_egg",
}
EXCLUDED_BLOCKS = {
    "air", "cave_air", "void_air", "barrier", "bedrock", "structure_void",
    "structure_block", "jigsaw", "command_block", "chain_command_block",
    "repeating_command_block", "moving_piston", "end_portal", "end_portal_frame",
    "nether_portal", "light", "spawner", "trial_spawner", "vault",
    "reinforced_deepslate", "petrified_oak_slab",
    "test_block", "test_instance_block", "frosted_ice",
}


def _model_references(blockstate: dict) -> set[str]:
    references: set[str] = set()
    for value in blockstate.get("variants", {}).values():
        choices = value if isinstance(value, list) else [value]
        references.update(choice["model"] for choice in choices if "model" in choice)
    for part in blockstate.get("multipart", []):
        value = part.get("apply", {})
        choices = value if isinstance(value, list) else [value]
        references.update(choice["model"] for choice in choices if "model" in choice)
    return references


def _resolve_model(archive: zipfile.ZipFile, reference: str) -> dict:
    namespace, name = reference.split(":", 1) if ":" in reference else ("minecraft", reference)
    chain: list[dict] = []
    seen: set[tuple[str, str]] = set()
    while (namespace, name) not in seen:
        seen.add((namespace, name))
        path = f"assets/{namespace}/models/{name}.json"
        try:
            payload = json.loads(archive.read(path))
        except KeyError:
            break
        chain.append(payload)
        parent = payload.get("parent")
        if not parent:
            break
        namespace, name = parent.split(":", 1) if ":" in parent else (namespace, parent)
    result: dict = {"textures": {}}
    for payload in reversed(chain):
        result["textures"].update(payload.get("textures", {}))
        if "elements" in payload:
            result["elements"] = payload["elements"]
    return result


def _is_full_cube(model: dict) -> bool:
    elements = model.get("elements", [])
    return len(elements) == 1 and elements[0].get("from") == [0, 0, 0] and elements[0].get("to") == [16, 16, 16] and "rotation" not in elements[0]


def _texture_references(model: dict) -> set[str]:
    textures = model.get("textures", {})
    references: set[str] = set()
    for reference in textures.values():
        seen: set[str] = set()
        while isinstance(reference, str) and reference.startswith("#") and reference not in seen:
            seen.add(reference)
            reference = textures.get(reference[1:])
        if isinstance(reference, str) and not reference.startswith("#"):
            references.add(reference)
    return references


def _texture_rgb(archive: zipfile.ZipFile, reference: str) -> np.ndarray | None:
    namespace, name = reference.split(":", 1) if ":" in reference else ("minecraft", reference)
    try:
        image = Image.open(BytesIO(archive.read(f"assets/{namespace}/textures/{name}.png"))).convert("RGBA")
    except KeyError:
        return None
    pixels = np.asarray(image, dtype=np.float64).reshape(-1, 4)
    visible = pixels[:, 3] >= 32
    return pixels[visible, :3].mean(axis=0) if np.any(visible) else None


def _category(name: str) -> str:
    if name.endswith(("_wool", "_concrete", "_terracotta", "_glazed_terracotta")):
        return name.rsplit("_", 1)[-1]
    if any(token in name for token in ("log", "wood", "planks", "stem", "hyphae")):
        return "wood"
    if any(token in name for token in ("ore", "raw_", "coal_block", "iron_block", "gold_block", "diamond_block", "emerald_block", "lapis_block", "copper")):
        return "mineral"
    if any(token in name for token in ("bricks", "tiles", "chiseled", "polished", "cut_")):
        return "masonry"
    if name.endswith("_leaves"):
        return "leaves"
    return "building"


def _tinted_rgb(name: str, rgb: np.ndarray) -> np.ndarray:
    if not name.endswith("_leaves"):
        return rgb
    if name.startswith("spruce_"):
        return np.asarray((97, 153, 97))
    if name.startswith("birch_"):
        return np.asarray((128, 167, 85))
    if name.startswith("pale_oak_"):
        return np.asarray((119, 135, 107))
    if not name.startswith(("cherry_", "azalea_", "flowering_azalea_")):
        return np.asarray((72, 112, 52))
    return rgb


def generate(client_jar: Path, output: Path) -> int:
    entries: list[dict] = []
    with zipfile.ZipFile(client_jar) as archive:
        blockstates = sorted(
            name for name in archive.namelist()
            if name.startswith("assets/minecraft/blockstates/") and name.endswith(".json")
        )
        for path in blockstates:
            name = Path(path).stem
            if name in EXCLUDED_BLOCKS or name in GRAVITY_BLOCKS or name.endswith("_concrete_powder"):
                continue
            state = json.loads(archive.read(path))
            models = [_resolve_model(archive, ref) for ref in _model_references(state)]
            if not models or not all(_is_full_cube(model) for model in models):
                continue
            full_models = models
            colors = [
                color
                for model in full_models
                for ref in _texture_references(model)
                if (color := _texture_rgb(archive, ref)) is not None
            ]
            if not colors:
                continue
            rgb = np.clip(np.rint(np.mean(colors, axis=0)), 0, 255).astype(int)
            rgb = _tinted_rgb(name, rgb)
            entries.append(
                {"block": f"minecraft:{name}", "rgb": rgb.tolist(), "category": _category(name)}
            )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(entries, indent=2) + "\n", encoding="utf-8")
    return len(entries)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("client_jar", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(f"Wrote {generate(args.client_jar, args.output)} blocks to {args.output}")


if __name__ == "__main__":
    main()
