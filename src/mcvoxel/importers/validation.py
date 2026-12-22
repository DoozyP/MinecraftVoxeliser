from __future__ import annotations

import json
import shlex
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote

from mcvoxel.importers.model_loader import SUPPORTED_EXTENSIONS


@dataclass(frozen=True, slots=True)
class ValidationResult:
    missing: tuple[Path, ...] = ()
    warnings: tuple[str, ...] = ()

    @property
    def valid(self) -> bool:
        return not self.missing


def discover_models(path: str | Path) -> tuple[Path, ...]:
    candidate = Path(path)
    if candidate.is_file():
        return (candidate,) if candidate.suffix.lower() in SUPPORTED_EXTENSIONS else ()
    if not candidate.is_dir():
        return ()
    return tuple(
        sorted(
            (item for item in candidate.rglob("*") if item.suffix.lower() in SUPPORTED_EXTENSIONS),
            key=lambda item: str(item).lower(),
        )
    )


def _local_uri(base: Path, uri: str) -> Path | None:
    if uri.startswith(("data:", "http://", "https://")):
        return None
    return base / Path(unquote(uri).replace("\\", "/"))


def validate_model_files(path: str | Path) -> ValidationResult:
    model = Path(path)
    if not model.is_file():
        return ValidationResult(missing=(model,))
    suffix = model.suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        return ValidationResult(warnings=(f"Unsupported model format: {suffix}",))

    missing: list[Path] = []
    warnings: list[str] = []
    if suffix == ".stl":
        warnings.append("STL has no standard textures or colours; default grey will be used. Force a block for material STL to choose its block. STL has no skeleton for posing.")
    if suffix == ".gltf":
        try:
            payload = json.loads(model.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            return ValidationResult(warnings=(f"Invalid glTF JSON: {exc}",))
        for section in ("buffers", "images"):
            for entry in payload.get(section, []):
                uri = entry.get("uri")
                dependency = _local_uri(model.parent, uri) if uri else None
                if dependency is not None and not dependency.is_file():
                    missing.append(dependency)
    elif suffix == ".obj":
        material_files: list[Path] = []
        try:
            for line in model.read_text(encoding="utf-8", errors="replace").splitlines():
                if line.lower().startswith("mtllib "):
                    material_files.extend(model.parent / item for item in shlex.split(line[7:]))
        except OSError as exc:
            return ValidationResult(warnings=(f"Unable to inspect OBJ: {exc}",))
        if not material_files:
            warnings.append("OBJ has no material library; colours may be unavailable")
        for material_file in material_files:
            if not material_file.is_file():
                missing.append(material_file)
                continue
            for line in material_file.read_text(encoding="utf-8", errors="replace").splitlines():
                key = line.split(maxsplit=1)[0].lower() if line.strip() else ""
                if key in {"map_kd", "map_ka", "map_d", "bump", "map_bump"}:
                    texture = material_file.parent / line.split(maxsplit=1)[1].strip()
                    if not texture.is_file():
                        missing.append(texture)
    return ValidationResult(
        missing=tuple(dict.fromkeys(path.resolve() for path in missing)),
        warnings=tuple(warnings),
    )
