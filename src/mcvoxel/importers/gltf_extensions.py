from __future__ import annotations

import json
import shutil
import struct
import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

DRACO_EXTENSION = "KHR_draco_mesh_compression"


def glb_required_extensions(path: str | Path) -> frozenset[str]:
    model = Path(path)
    if model.suffix.lower() != ".glb":
        return frozenset()
    with model.open("rb") as stream:
        header = stream.read(12)
        if len(header) != 12:
            return frozenset()
        magic, version, _length = struct.unpack("<4sII", header)
        if magic != b"glTF" or version != 2:
            return frozenset()
        chunk_header = stream.read(8)
        if len(chunk_header) != 8:
            return frozenset()
        chunk_length, chunk_type = struct.unpack("<I4s", chunk_header)
        if chunk_type != b"JSON":
            return frozenset()
        payload = json.loads(stream.read(chunk_length).decode("utf-8").rstrip("\x00 \t\r\n"))
    return frozenset(payload.get("extensionsRequired", ()))


def _decoder_executable() -> Path | None:
    command = "gltf-transform.cmd" if __import__("os").name == "nt" else "gltf-transform"
    project_candidate = Path(__file__).resolve().parents[3] / "node_modules" / ".bin" / command
    if project_candidate.is_file():
        return project_candidate
    discovered = shutil.which("gltf-transform")
    return Path(discovered) if discovered else None


@contextmanager
def decoded_model_path(path: str | Path) -> Iterator[Path]:
    model = Path(path)
    extensions = glb_required_extensions(model)
    if DRACO_EXTENSION not in extensions:
        yield model
        return

    decoder = _decoder_executable()
    if decoder is None:
        raise ValueError(
            "This GLB requires Draco decompression. Install project dependencies "
            "with 'npm install' or convert it to an uncompressed GLB in Blender."
        )
    with tempfile.TemporaryDirectory(prefix="mcvoxel-draco-") as directory:
        decoded = Path(directory) / f"{model.stem}-decoded.glb"
        completed = subprocess.run(
            [str(decoder), "copy", str(model.resolve()), str(decoded)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            check=False,
        )
        if completed.returncode != 0 or not decoded.is_file():
            detail = completed.stderr.strip() or completed.stdout.strip() or "unknown decoder error"
            raise ValueError(f"Unable to decompress Draco GLB: {detail}")
        yield decoded
