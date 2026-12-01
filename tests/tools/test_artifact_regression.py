from hashlib import sha256
import json

import pytest

from tools.q121_runtime import artifact_regression as reuse


@pytest.mark.parametrize('changed', ('receipt', 'inventory', 'source', 'tag', 'elf', None))
def test_native_reuse_requires_current_sources_and_sealed_compatible_wheel(tmp_path, monkeypatch, changed):
    source = tmp_path / 'rust' / 'Cargo.lock'
    source.parent.mkdir()
    source.write_bytes(b'cargo input')
    raw = b'rust/Cargo.lock\0'
    if changed == 'inventory':
        raw += b'rust/new.rs\0'
    monkeypatch.setattr(reuse.artifacts, 'ROOT', tmp_path)
    monkeypatch.setattr(reuse.subprocess, 'check_output', lambda *args, **kwargs: raw)

    tag = next(tag for tag in reuse.sys_tags() if tag.platform != 'any')
    wheel_tag = 'py3-none-any' if changed == 'tag' else str(tag)
    wheel = tmp_path / f'quantbt_native-0.4.4-{wheel_tag}.whl'
    elf = b'\x7fELF test binary'
    monkeypatch.setattr(reuse, '_sealed_archive', lambda *args: (wheel, {'_quantbt_native/native.so': elf}))
    native = dict(wheel=str(wheel), wheel_sha256='sealed', members={},
                  elf_sha256=sha256(elf).hexdigest() if changed != 'elf' else 'changed',
                  rust_sources={'rust/Cargo.lock': sha256(source.read_bytes()).hexdigest()})
    receipt = tmp_path / 'native.json'
    payload = json.dumps(native).encode()
    receipt.write_bytes(payload)
    expected = sha256(payload).hexdigest()
    if changed == 'source':
        source.write_bytes(b'edited cargo input')
    if changed == 'receipt':
        receipt.write_bytes(payload + b' ')

    if changed is None:
        assert reuse.reusable_native_artifact(receipt, receipt_sha256=expected) == native
    else:
        messages = dict(receipt='build receipt changed', inventory='source inventory changed',
                        source='source changed', tag='wheel tag is incompatible', elf='ELF identity changed')
        with pytest.raises(ValueError, match=messages[changed]):
            reuse.reusable_native_artifact(receipt, receipt_sha256=expected)


def test_direct_receipt_requires_passed_exact_roster(tmp_path):
    junit = tmp_path / 'direct.xml'
    junit.write_text('<testsuite><testcase classname="account" name="partial"/></testsuite>')
    expected = [('account', 'partial')]
    key = {'core': 'original'}
    receipt = reuse.installed_regression_receipt(key, key, junit, exit_code=0, expected_cases=expected)
    assert receipt['cases'] == 1
    with pytest.raises(ValueError, match='roster changed'):
        reuse.installed_regression_receipt(key, key, junit, exit_code=0, expected_cases=[('account', 'cancel')])
    with pytest.raises(ValueError, match='inputs changed'):
        reuse.installed_regression_receipt(key, {'core': 'changed'}, junit, exit_code=0, expected_cases=expected)
    junit.write_text('<testsuite><testcase classname="account" name="partial"><skipped/></testcase></testsuite>')
    with pytest.raises(ValueError, match='failed, skipped or duplicate'):
        reuse.installed_regression_receipt(key, key, junit, exit_code=0, expected_cases=expected)


@pytest.mark.parametrize('field', ('core', 'native', 'test_inputs'))
def test_join_rejects_changed_inputs_before_install(monkeypatch, field):
    key = {'core': 'core hash', 'native': 'native hash', 'test_inputs': 'suite key'}
    changed = {**key, field: 'different'}
    monkeypatch.setattr(reuse, 'regression_inputs', lambda *args: key)
    with pytest.raises(ValueError, match='run the rebuilt wheel regression'):
        reuse.join_rebuilt_wheel({}, {}, {'inputs': changed, 'cases': 1}, {},
                                direct_junit=None, uv=None, scratch_parent=None)


def test_join_rejects_changed_junit_before_install(tmp_path, monkeypatch):
    key = {'core': 'core hash'}
    junit = tmp_path / 'report.xml'
    junit.write_text('changed report')
    monkeypatch.setattr(reuse, 'regression_inputs', lambda *args: key)
    with pytest.raises(ValueError, match='direct regression report changed'):
        reuse.join_rebuilt_wheel({}, {}, {'inputs': key, 'cases': 1, 'junit_sha256': 'old report'}, {},
                                direct_junit=junit, uv=None, scratch_parent=None)
