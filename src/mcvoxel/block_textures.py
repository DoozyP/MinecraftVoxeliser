from __future__ import annotations

import json
import os
import zipfile
from functools import lru_cache
from io import BytesIO
from pathlib import Path

from PIL import Image


def discover_resource_pack() -> Path | None:
    candidates: list[Path] = []
    minecraft = Path(os.environ.get("APPDATA", "")) / ".minecraft"
    candidates.extend(minecraft.glob("versions/*/*.jar"))
    candidates.extend(minecraft.glob("resourcepacks/*.zip"))
    candidates.extend(Path.cwd().glob("resourcepacks/*.zip"))
    return max(candidates, key=lambda path: path.stat().st_mtime) if candidates else None


class BlockTexturePack:
    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path else discover_resource_pack()

    @lru_cache(maxsize=512)
    def texture(self, block: str) -> Image.Image | None:
        if not self.path or not self.path.is_file():
            return None
        namespace, name = (block.split(":", 1) if ":" in block else ("minecraft", block))
        name = name.split("[", 1)[0]
        try:
            with zipfile.ZipFile(self.path) as archive:
                texture_path = self._texture_path(archive, namespace, name)
                if texture_path and texture_path in archive.namelist():
                    return Image.open(BytesIO(archive.read(texture_path))).convert("RGBA")
        except (OSError, zipfile.BadZipFile, KeyError, json.JSONDecodeError):
            return None
        return None

    def _texture_path(self, archive: zipfile.ZipFile, namespace: str, name: str) -> str | None:
        names = set(archive.namelist())
        base = f"assets/{namespace}/textures/block/"
        for candidate in (name, f"{name}_side", f"{name}_top", f"{name}_front"):
            path = f"{base}{candidate}.png"
            if path in names:
                return path
        blockstate = f"assets/{namespace}/blockstates/{name}.json"
        if blockstate not in names:
            return None
        payload = json.loads(archive.read(blockstate))
        model = None
        variants = payload.get("variants", {})
        if variants:
            choice = next(iter(variants.values()))
            model = (choice[0] if isinstance(choice, list) else choice).get("model")
        elif payload.get("multipart"):
            apply = payload["multipart"][0].get("apply", {})
            model = (apply[0] if isinstance(apply, list) else apply).get("model")
        if not model:
            return None
        model_namespace, model_name = (
            model.split(":", 1) if ":" in model else (namespace, model)
        )
        textures: dict[str, str] = {}
        for _ in range(8):
            model_path = f"assets/{model_namespace}/models/{model_name}.json"
            if model_path not in names:
                break
            model_payload = json.loads(archive.read(model_path))
            textures = {**model_payload.get("textures", {}), **textures}
            parent = model_payload.get("parent")
            if not parent:
                break
            model_namespace, model_name = (
                parent.split(":", 1) if ":" in parent else (model_namespace, parent)
            )
        reference = next(
            (textures[key] for key in ("all", "side", "north", "top", "particle") if key in textures),
            next(iter(textures.values()), None),
        )
        seen: set[str] = set()
        while reference and reference.startswith("#") and reference not in seen:
            seen.add(reference)
            reference = textures.get(reference[1:])
        if not reference:
            return None
        texture_namespace, texture_name = (
            reference.split(":", 1) if ":" in reference else (namespace, reference)
        )
        return f"assets/{texture_namespace}/textures/{texture_name}.png"
