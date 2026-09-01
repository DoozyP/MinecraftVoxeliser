import json
import struct

from mcvoxel.importers.gltf_extensions import DRACO_EXTENSION, glb_required_extensions


def test_required_extensions_are_read_from_glb_json_chunk(tmp_path) -> None:
    payload = json.dumps(
        {
            "asset": {"version": "2.0"},
            "extensionsRequired": [DRACO_EXTENSION, "EXT_texture_webp"],
        },
        separators=(",", ":"),
    ).encode("utf-8")
    payload += b" " * ((4 - len(payload) % 4) % 4)
    total_length = 12 + 8 + len(payload)
    model = tmp_path / "compressed.glb"
    model.write_bytes(
        struct.pack("<4sII", b"glTF", 2, total_length)
        + struct.pack("<I4s", len(payload), b"JSON")
        + payload
    )
    assert glb_required_extensions(model) == frozenset(
        {DRACO_EXTENSION, "EXT_texture_webp"}
    )


def test_non_glb_has_no_binary_extensions(tmp_path) -> None:
    model = tmp_path / "scene.gltf"
    model.write_text('{}', encoding="utf-8")
    assert not glb_required_extensions(model)
