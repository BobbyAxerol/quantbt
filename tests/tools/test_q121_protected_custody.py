"""Cold custody equivalence; no financial/native imports or execution."""
import hashlib
import json
from pathlib import Path

import pytest

from tools.q121_runtime import protected_custody as module


def write(path, row):
    data = json.dumps(row, sort_keys=True).encode()
    path.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


def original(path):
    row = json.loads(path.read_bytes())
    if 'parent' not in row: return row
    parent = Path(row['parent'])
    assert hashlib.sha256(parent.read_bytes()).hexdigest() == row['parent_sha256']
    result = original(parent)
    for name in row.get('removed_files', ()): del result[name]
    result.update(row.get('added_files', {}))
    for name, change in row.get('authorized_changed_files', {}).items():
        assert result[name] == change['old']
        result[name] = change['current']
    return result


@pytest.mark.parametrize('depth', [0, 1, 83, 160])
def test_iterative_reader_matches_original_all_mutation_kinds(tmp_path, depth):
    path = tmp_path / 'root.json'
    sha = write(path, {'stable':'s', 'changing':'0', 'remove-0':'x'})
    for i in range(1, depth + 1):
        child = tmp_path / f'layer-{i}.json'
        sha = write(child, dict(parent=str(path), parent_sha256=sha,
            removed_files=[f'remove-{i-1}'], added_files={f'remove-{i}':'x', f'new-{i}':'y'},
            authorized_changed_files={'changing':dict(old=str(i-1), current=str(i))}))
        path = child
    assert module.read_protected_files(path) == original(path)


def test_changed_parent_is_rejected(tmp_path):
    parent, child = tmp_path / 'root.json', tmp_path / 'child.json'
    sha = write(parent, {'x':'a'})
    write(child, dict(parent=str(parent), parent_sha256=sha))
    write(parent, {'x':'b'})
    with pytest.raises(ValueError, match='hash changed'): module.read_protected_files(child)


def test_changed_layer_between_discovery_and_replay_is_rejected(tmp_path, monkeypatch):
    parent, child = tmp_path / 'root.json', tmp_path / 'child.json'
    sha = write(parent, {'x':'a'})
    write(child, dict(parent=str(parent), parent_sha256=sha))
    read = module._read
    def adversarial(path, expected=None):
        result = read(path, expected)
        if path == parent: write(child, dict(parent=str(parent), parent_sha256=sha, added_files={'x':'fake'}))
        return result
    monkeypatch.setattr(module, '_read', adversarial)
    with pytest.raises(ValueError, match='hash changed'): module.read_protected_files(child)


@pytest.mark.parametrize('kind', ['bad_old', 'missing_remove'])
def test_invalid_delta_is_not_silently_accepted(tmp_path, kind):
    parent, child = tmp_path / 'root.json', tmp_path / 'child.json'
    sha = write(parent, {'x':'a'})
    row = dict(parent=str(parent), parent_sha256=sha)
    if kind == 'bad_old': row['authorized_changed_files'] = {'x':dict(old='wrong', current='b')}
    else: row['removed_files'] = ['absent']
    write(child, row)
    with pytest.raises((ValueError, KeyError)): module.read_protected_files(child)


def test_cycle_alias_is_rejected_before_recursion(tmp_path):
    path = tmp_path / 'loop.json'
    write(path, dict(parent=str(path), parent_sha256='untrusted'))
    with pytest.raises(ValueError, match='cycle'): module.read_protected_files(path)


def test_current_image_peak_has_explicit_kib_units():
    assert module.current_image_peak_rss('Name: python\nVmHWM: 20 kB\nVmRSS: 12 kB\n') == 20480


@pytest.mark.parametrize('text', ['', 'VmHWM: 20 kB', 'VmHWM: 20 B\nVmRSS: 12 kB',
    'VmHWM: 10 kB\nVmRSS: 12 kB', 'VmHWM: 20 kB\nVmRSS: 0 kB',
    'VmHWM: 20 kB\nVmRSS: -1 kB', 'VmHWM: 20 kB\nVmRSS: 12 kB\nVmHWM: 20 kB'])
def test_current_image_peak_rejects_missing_malformed_or_inconsistent_values(text):
    with pytest.raises(ValueError): module.current_image_peak_rss(text)
