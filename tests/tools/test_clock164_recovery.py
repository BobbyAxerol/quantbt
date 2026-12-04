"""Synthetic successor custody and source/counter corruption; no execution."""
import json

import pytest

from tools.q121_runtime import clock164_guard as owner, clock164_recovery as recovery


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding='ascii')


@pytest.fixture
def cold(tmp_path, monkeypatch):
    monkeypatch.setattr(owner, 'LANE', tmp_path / 'lane')
    monkeypatch.setattr(owner, 'ADMISSION', tmp_path / 'admission.json')
    monkeypatch.setattr(recovery, 'AUTHORITY', tmp_path / 'authority.json')
    monkeypatch.setattr(owner, 'source_pins', lambda: {'tools/synthetic.py': 'a' * 64})
    monkeypatch.setattr(recovery, 'authority', lambda: {'protected_pins': {'failed': 'b' * 64}})
    out = owner.LANE / 'commands' / recovery.COMMAND
    for n in recovery.CHECKS: save(out / (n + '.json'), {'synthetic': n})
    for p in (owner.ADMISSION, recovery.AUTHORITY): save(p, {'synthetic': True})
    save(out / 'source-pins.json', owner.source_pins())
    save(out / 'entry.json', {'role': 'readback', 'admission_sha256': owner.q.digest(owner.ADMISSION)})
    save(out / 'pure-boundary.json', {'status': 'PASS_PURE_BOUNDARY', 'violation_count': 0})
    save(out / 'cold.json', dict(status=recovery.PASS, new_native_sessions=0, native_imports=0,
        failed_receipts_preserved=True, protected_pins=recovery.authority()['protected_pins'],
        authority_sha256=owner.q.digest(recovery.AUTHORITY),
        **{n + '_sha256': owner.q.digest(out / (n + '.json')) for n in recovery.CHECKS}))
    save(out / 'receipt.json', dict(status='PASS', source_unchanged=True,
        financial_intents_unchanged=True, roster_unchanged=True, new_native_sessions=0,
        original_native_sessions=8, successor_native_sessions=1, cumulative_native_sessions=9,
        entry_sha256=owner.q.digest(out / 'entry.json'), source_pins_sha256=owner.q.digest(out / 'source-pins.json'),
        output_sha256={n: owner.q.digest(out / n) for n in ('cold.json', 'pure-boundary.json')}))
    return out


def test_explicit_cold_proof_preserves_failed_case_and_allows_only_its_source(cold):
    assert recovery.recovered(owner.LANE / recovery.CASE)
    assert recovery.checks_path(owner.LANE / recovery.CASE) == cold
    assert owner.scope_continuation_allowed(owner.source_pins())
    assert not recovery.recovered(owner.LANE / 'portfolio-adverse-generic')
    with pytest.raises(ValueError): recovery.recovered(owner.LANE / recovery.CASE, {'wrong': 'c' * 64})


@pytest.mark.parametrize('file,field,value', [
    ('receipt.json', 'status', 'FAIL_RETAINED'), ('receipt.json', 'source_unchanged', False),
    ('receipt.json', 'financial_intents_unchanged', False), ('receipt.json', 'roster_unchanged', False),
    ('receipt.json', 'new_native_sessions', 1), ('receipt.json', 'new_native_sessions', False),
    ('receipt.json', 'original_native_sessions', 0), ('receipt.json', 'successor_native_sessions', 0),
    ('receipt.json', 'cumulative_native_sessions', 8), ('receipt.json', 'source_pins_sha256', '0' * 64),
    ('receipt.json', 'entry_sha256', '0' * 64), ('receipt.json', 'output_sha256', {}),
    ('cold.json', 'status', 'PASS_OTHER'), ('cold.json', 'new_native_sessions', 1),
    ('cold.json', 'native_imports', 1), ('cold.json', 'failed_receipts_preserved', False),
    ('cold.json', 'authority_sha256', '0' * 64), ('cold.json', 'protected_pins', {}),
    ('cold.json', 'oracle_sha256', '0' * 64), ('pure-boundary.json', 'violation_count', 1),
    ('pure-boundary.json', 'status', 'FAIL_RETAINED'), ('source-pins.json', 'tools/synthetic.py', '0' * 64),
    ('entry.json', 'role', 'finance'), ('entry.json', 'admission_sha256', '0' * 64)])
def test_recovery_never_bypasses_unknown_failures_source_or_counter(cold, file, field, value):
    path = cold / file
    save(path, json.loads(path.read_bytes()) | {field: value})
    with pytest.raises(ValueError): recovery.recovered(owner.LANE / recovery.CASE)


def test_checks_cannot_be_modified_after_cold_successor(cold):
    save(cold / 'oracle.json', {'changed_money': 1})
    with pytest.raises(ValueError): recovery.recovered(owner.LANE / recovery.CASE)


def test_cold_child_binds_owner_before_source_and_prerequisite_checks(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(owner, 'configure', lambda: calls.append('bind'))
    def stop():
        assert calls == ['bind']
        raise ValueError('synthetic stop before source gate')
    monkeypatch.setattr(recovery, 'authority', stop)
    with pytest.raises(ValueError, match='synthetic stop'): recovery.run(tmp_path / 'cold.json')
