"""Synthetic cold recovery and corrected cumulative-resource accounting."""
import gzip
import hashlib
import json

import pytest

from tools.q121_runtime.actual165_recovery import MAX_RAW, decode_orphan, join_rows


def h(value): return hashlib.sha256(value).hexdigest()


def test_exact_orphan_roundtrip_reconstructs_both_hashes_and_expansion_charge():
    raw=b'{"case_id":"synthetic","fx":[]}\n'
    encoded=gzip.compress(raw,mtime=0)
    actual,ref=decode_orphan(encoded,h(encoded),len(raw))
    assert actual==raw and ref==dict(encoding='gzip',encoded_bytes=len(encoded),encoded_sha256=h(encoded),
                                   raw_bytes=len(raw),raw_sha256=h(raw))


@pytest.mark.parametrize('mutation',['hash','crc','truncated','trailing','two-members','reservation','oversized-footer'])
def test_orphan_corruption_and_expansion_cannot_be_relabelled_recovered(mutation):
    encoded=gzip.compress(b'payload',mtime=0); remaining=100
    if mutation=='crc': encoded=encoded[:-8]+bytes([encoded[-8]^1])+encoded[-7:]
    if mutation=='truncated': encoded=encoded[:-1]
    if mutation=='trailing': encoded+=b'X'
    if mutation=='two-members': encoded+=gzip.compress(b'other',mtime=0)
    if mutation=='reservation': remaining=1
    if mutation=='oversized-footer': encoded=encoded[:-4]+(MAX_RAW+1).to_bytes(4,'little')
    with pytest.raises(ValueError):
        decode_orphan(encoded,'0'*64 if mutation=='hash' else h(encoded),remaining)


def test_partial_input_is_not_published_until_its_exact_request_is_present():
    d,r='a'*64,'b'*64
    row=dict(case_id='W1-GAP',descriptor_sha256=d,request_sha256=r)
    descriptor=dict(raw_sha256=d); request=dict(raw_sha256=r)
    assert join_rows([row],{d:descriptor},blob_store='fixed')==[]
    assert join_rows([row],{d:descriptor,r:request},blob_store='fixed')==[
        dict(row,refs=dict(descriptor=descriptor,request=request),blob_store='fixed')]
    with pytest.raises(ValueError,match='REFERENCE_ROLE_HASH'):
        join_rows([row],{d:descriptor,r:dict(raw_sha256='c'*64)},blob_store='fixed')
    with pytest.raises(ValueError,match='DUPLICATE_CASE'):
        join_rows([row,row],{d:descriptor,r:request},blob_store='fixed')


def test_source_resource_counter_counts_entry_file_and_predecessor_costs(tmp_path, monkeypatch):
    from tools.q121_runtime import actual165_execute as c

    prior = tmp_path / "prior"
    prior.mkdir()
    prior_bytes = 2048
    (prior / "cleanup.json").write_text(
        json.dumps({"resources": {"combined_source_proof_bytes": prior_bytes}}),
    )
    initial, recovery = (tmp_path / name for name in ("initial", "recovery"))
    charged_files = {}
    for lane, pure_record in ((initial, "source" * 2000), (recovery, "recovery" * 1000)):
        (lane / "pure").mkdir(parents=True)
        charged_files[lane / "entry.json"] = '{"scope":"synthetic"}'
        charged_files[lane / "pure/receipt.txt"] = pure_record
    for path, contents in charged_files.items():
        path.write_text(contents)

    monkeypatch.setattr(c, "ROOT", tmp_path)
    monkeypatch.setattr(c, "PHASE", tmp_path)
    monkeypatch.setattr(c, "PRIOR", prior)
    monkeypatch.setattr(c, "INITIAL", initial)
    monkeypatch.setattr(c, "LANE", recovery)
    monkeypatch.setattr(c, "SCRATCH", tmp_path / "scratch")
    monkeypatch.setattr(c, "CONTEXT", "recovery")
    expected = prior_bytes + sum(path.stat().st_blocks * 512 for path in charged_files)
    assert c.resources(enforce=False)["combined_source_proof_bytes"] == expected
    assert expected <= 6 * 1024**2


def test_control_oracle_inputs_are_actual_lots_not_probe_slot_counts():
    from tools.q121_runtime.limited165.native_case import _audit_inputs
    from tools.q121_runtime.limited165.request import controls,typed
    from tools.q121_runtime import actual165_execute as c
    tasks=c.load(c.ROOT/'docs/upgrades/q121-16-5/limited_pilot_task_manifest.json')
    for d in controls(tasks):
        units,expected,source,arrivals,policy=_audit_inputs(d,typed(d,control=True))
        assert units.opening_quote_counts==1000 and units.opening_base_counts==0
        assert [o.lots for o in expected]==[s['lots'] for s in d['slots']]
        assert all(e.source_row is None for e in source)
        assert len(arrivals)==len(expected) and policy.as_of==d['end']
