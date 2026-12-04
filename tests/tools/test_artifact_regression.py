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


@pytest.mark.parametrize('changed', ('receipt', 'wheel', 'native', 'inputs', 'sdist', 'junit', 'roster', 'smoke', None))
def test_reuse_installed_join_checks_current_inputs_without_installing(tmp_path, monkeypatch, changed):
    core = {'records_verified': True, 'metadata_parity': True, 'privacy_allowlist': True, 'artifacts': {}}
    for role in ('wheel', 'sdist-wheel', 'sdist'):
        archive = tmp_path / role
        archive.write_bytes(b'sdist' if role == 'sdist' else b'wheel')
        core['artifacts'][role] = {'path': str(archive), 'sha256': reuse.artifacts.digest(archive)}
    extension = tmp_path / 'native'
    extension.write_bytes(b'native')
    native = {'wheel': str(extension), 'wheel_sha256': reuse.artifacts.digest(extension)}
    fixture = tmp_path / 'fixture'
    fixture.write_bytes(b'fixture')
    test_inputs = {str(fixture): reuse.artifacts.digest(fixture)}
    junit = tmp_path / 'direct.xml'
    junit.write_text('<testsuite><testcase classname="account" name="partial"/></testsuite>')
    cases = [('account', 'partial')]
    inputs = reuse.regression_inputs(core, native, 'wheel', test_inputs)
    shared = reuse.installed_regression_receipt(inputs, inputs, junit, exit_code=0, expected_cases=cases)
    proof = dict(status='PASS_IDENTICAL_WHEEL_REGRESSION_JOIN', installed_smoke='PASS',
                 sdist_sha256=core['artifacts']['sdist']['sha256'], shared_regression=shared)
    if changed == 'smoke':
        proof['installed_smoke'] = 'FAIL'
    receipt = tmp_path / 'join.json'
    receipt.write_text(json.dumps(proof))
    receipt_sha256 = reuse.artifacts.digest(receipt)

    edits = {'receipt': receipt, 'wheel': tmp_path / 'sdist-wheel', 'native': extension,
             'inputs': fixture, 'sdist': tmp_path / 'sdist', 'junit': junit}
    if changed in edits:
        edits[changed].write_bytes(b'changed')
    if changed == 'roster':
        cases = [('account', 'cancel')]

    def unexpected_install(*args, **kwargs):
        pytest.fail('a prior join readback attempted an install')

    monkeypatch.setattr(reuse.subprocess, 'run', unexpected_install)

    def readback():
        return reuse.reusable_installed_join(core, native, receipt, test_inputs, receipt_sha256=receipt_sha256,
                                             direct_junit=junit, expected_cases=cases)

    if changed is None:
        assert readback() == proof
    else:
        messages = {'receipt': 'installed join receipt changed', 'wheel': 'installed wheel bytes changed',
                    'native': 'installed wheel bytes changed', 'inputs': 'test input changed', 'sdist': 'sdist hash changed',
                    'junit': 'direct regression report changed', 'roster': 'roster changed', 'smoke': 'successful installed join'}
        with pytest.raises(ValueError, match=messages[changed]):
            readback()
