import numpy as np
import pytest
import trimesh

from mcvoxel.importers.model_loader import load_model, inspect_rig
from mcvoxel.importers.validation import discover_models, validate_model_files
from mcvoxel.cli import convert


@pytest.mark.parametrize('kind,suffix', [('stl', '.stl'), ('stl_ascii', '.STL')])
def test_stl_import_and_conversion(tmp_path, kind, suffix):
    source = trimesh.creation.box(extents=[1, 2, 3])
    path = tmp_path / ('box' + suffix)
    source.export(str(path), file_type=kind)
    mesh = load_model(path)
    assert len(mesh.faces) == 12
    assert mesh.is_watertight
    assert np.allclose(mesh.extents, source.extents)
    assert mesh.metadata['source_materials'] == {0: 'STL'}
    assert not mesh.metadata['source_textures']
    assert inspect_rig(path) is None
    assert discover_models(tmp_path) == (path,)
    assert discover_models(path) == (path,)
    validation = validate_model_files(path)
    assert validation.valid
    assert any('STL' in warning for warning in validation.warnings)
    with pytest.raises(ValueError, match='skeleton'):
        load_model(path, {'Head': (0, 30, 0)})
    convert(path, tmp_path / 'result', 6, 3953,
            material_override_specs=('STL=minecraft:purple_concrete',))
    assert list((tmp_path / 'result').glob('*.schem'))


def test_empty_stl_is_rejected(tmp_path):
    path = tmp_path / 'empty.stl'
    path.write_text('solid empty\nendsolid empty\n')
    with pytest.raises(ValueError):
        load_model(path)
