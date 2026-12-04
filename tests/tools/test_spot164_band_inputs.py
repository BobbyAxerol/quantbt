"""Successor byte seals reject substitutions without any financial execution."""
import json

import pytest

from tools.q121_runtime import spot164_band_inputs as inputs
from tools.q121_runtime.spot164_policy import make_pilot
from test_spot164_facts import market


def sealed(tmp_path, monkeypatch):
    value = market()
    monkeypatch.setattr(inputs, "make_banded_pilot", lambda m, f, s: make_pilot(m, f, scenario=s))
    monkeypatch.setattr(inputs, "inspect_bands", lambda m, p: {
        "status": "PASS_BOUNDED_BANDS_PURE_NOT_EXECUTED", "literal_band": 125, "prefix": (1, 2)})
    output = tmp_path/"commands/preflight-01/gate.json"
    output.parent.mkdir(parents=True)
    rows = inputs.seal_banded_requests(value, output)
    gate = dict(round="bands-v2", market_identity=value.identity, requests=rows)
    output.write_text(json.dumps(gate))
    receipt = dict(status="PASS", output_sha256={"gate.json": inputs.q.digest(output)})
    output.with_name("receipt.json").write_text(json.dumps(receipt))
    return value, output, gate, receipt


def test_successor_stores_full_four_requests_and_reconstructs_exact_bytes(tmp_path, monkeypatch):
    value, output, gate, _ = sealed(tmp_path, monkeypatch)
    assert len(gate["requests"]) == 4
    for family in ("index_basket", "triangular"):
        for scenario in ("base", "adverse"):
            pilot, raw = inputs.sealed_banded_pilot(value, family, scenario, tmp_path)
            assert pilot == make_pilot(value, family, scenario=scenario)
            assert len(raw) > 10000
    with pytest.raises(FileExistsError):
        inputs.seal_banded_requests(value, output)


@pytest.mark.parametrize("field", ["round", "market", "request", "spec", "band", "blob", "receipt"])
def test_successor_rejects_wrong_round_provenance_or_whole_request(tmp_path, monkeypatch, field):
    value, output, gate, receipt = sealed(tmp_path, monkeypatch)
    if field == "round":
        gate["round"] = "original"
    elif field == "market":
        gate["market_identity"] = "a"*64
    elif field in ("request", "spec"):
        gate["requests"][0][field+"_sha256"] = "a"*64
    elif field == "band":
        gate["requests"][0]["bands"]["literal_band"] = 126
    elif field == "blob":
        path = next((output.parent/"requests").glob("*.blob"))
        path.chmod(0o600)
        path.write_bytes(b"corrupt")
    else:
        receipt["status"] = "FAIL_RETAINED"
    output.write_text(json.dumps(gate))
    receipt["output_sha256"]["gate.json"] = inputs.q.digest(output)
    output.with_name("receipt.json").write_text(json.dumps(receipt))
    if field == "blob":
        with pytest.raises(ValueError):
            for family in ("index_basket", "triangular"):
                for scenario in ("base", "adverse"):
                    inputs.sealed_banded_pilot(value, family, scenario, tmp_path)
    else:
        with pytest.raises(ValueError):
            inputs.sealed_banded_pilot(value, "index_basket", "base", tmp_path)


def test_blocked_band_does_not_get_a_successor_seal(tmp_path, monkeypatch):
    value = market()
    monkeypatch.setattr(inputs, "make_banded_pilot", lambda m, f, s: make_pilot(m, f, scenario=s))
    monkeypatch.setattr(inputs, "inspect_bands", lambda *_: {"status": "BLOCKED", "reasons": ["SOURCE_BAND"]})
    output = tmp_path/"gate.json"
    with pytest.raises(ValueError, match="BLOCKED"):
        inputs.seal_banded_requests(value, output)
    assert not output.exists() and not list((tmp_path/"requests").glob("*.blob"))
