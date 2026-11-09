"""Exact original-byte input custody, with no native or financial run."""
from dataclasses import replace
import hashlib
import json

import pytest

from quantbt.contracts._shared import canonical_json
from tools.q121_runtime import spot164_native_inputs as inputs
from tools.q121_runtime.campaign164_store import BlobStore
from tools.q121_runtime.spot164_policy import make_pilot
from test_spot164_facts import market, changed


def original(tmp_path, monkeypatch):
    value = market()
    pilot = make_pilot(value, "triangular")
    raw = canonical_json(pilot.request).encode()
    blobs = tmp_path/"requests"
    blobs.mkdir()
    row = dict(family="triangular", scenario="base", request_sha256=hashlib.sha256(raw).hexdigest(),
        request_bytes=len(raw), spec_sha256=pilot.spec.fingerprint, request_ref=BlobStore(blobs).put(raw))
    gate = dict(market_custody_identity=value.identity, requests=[row])
    monkeypatch.setattr(inputs, "original_gate", lambda: (tmp_path/"gate.json", gate))
    return value, pilot, raw, gate, blobs


def test_exact_whole_request_blob_and_spec_are_reused_not_just_terminal_summary(tmp_path, monkeypatch):
    value, pilot, raw, _gate, _blobs = original(tmp_path, monkeypatch)
    copied, encoded = inputs.sealed_pilot(value, "triangular", "base")
    assert copied == pilot and encoded == raw


@pytest.mark.parametrize("field", ["market", "request", "spec", "blob"])
def test_source_request_definition_and_blob_tampering_rejects_before_native(tmp_path, monkeypatch, field):
    value, _pilot, _raw, gate, blobs = original(tmp_path, monkeypatch)
    if field == "market":
        value = changed(value)
    elif field == "request":
        gate["requests"][0]["request_sha256"] = "a"*64
    elif field == "spec":
        gate["requests"][0]["spec_sha256"] = "a"*64
    else:
        path = next(blobs.glob("*.blob"))
        path.chmod(0o600)
        path.write_bytes(b"corrupted")
    with pytest.raises(ValueError):
        inputs.sealed_pilot(value, "triangular", "base")


def test_unregistered_case_is_not_reconstructed_from_another_case(tmp_path, monkeypatch):
    value, *_ = original(tmp_path, monkeypatch)
    with pytest.raises(ValueError, match="exact original case"):
        inputs.sealed_pilot(value, "triangular", "adverse")


def test_child_rejects_direct_execution_before_any_native_import_or_source_read(monkeypatch):
    from tools.q121_runtime import spot164_native_execute as execute
    monkeypatch.delenv("Q121_SPOT_NATIVE_OWNER", raising=False)
    monkeypatch.setattr(execute, "load_market", lambda *_: pytest.fail("source read before owner gate"))
    with pytest.raises(ValueError, match="serial guard required"):
        execute.run("triangular", "base", "family")


def test_child_does_not_retry_failed_or_duplicate_financial_intent(tmp_path, monkeypatch):
    from tools.q121_runtime import spot164_native_execute as execute
    monkeypatch.setattr(execute.q, "ROOT", tmp_path)
    ledger = tmp_path/"ledger"
    ledger.mkdir()
    assert execute.admit_session(ledger, "base") == 1
    (ledger/"01.json").write_text(json.dumps(dict(key="old", output="old")))
    (tmp_path/"old").mkdir()
    (tmp_path/"old/receipt.json").write_text('{"status":"FAIL_RETAINED"}')
    with pytest.raises(ValueError, match="failed"):
        execute.admit_session(ledger, "new")
    (tmp_path/"old/receipt.json").write_text('{"status":"PASS_BOUNDED_SPOT_PILOT"}')
    with pytest.raises(ValueError, match="duplicate"):
        execute.admit_session(ledger, "old")
    assert execute.admit_session(ledger, "new") == 2
