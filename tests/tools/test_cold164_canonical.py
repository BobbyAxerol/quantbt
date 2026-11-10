from dataclasses import replace
from fractions import Fraction
from math import log

import pytest

from test_cold164_checkpoints import fixture, project
from tools.q121_runtime.cold164.canonical import NativeCurrencyBinding, canonical_checkpoint_panel
from tools.q121_runtime.cold164.packets import freeze

from quantbt.diagnostics.apf.contracts import APFPlan, EvidenceBundle
from quantbt.diagnostics.apf.normalization import normalize

DAY = 86400000000000


def bind():
    return NativeCurrencyBinding("USDT", "tools/q121_runtime/stage3164_shared_actual.py", "a" * 64, "b" * 64)


def source_packet():
    p = fixture()
    return replace(p, entry=freeze(dict(p.entry) | {
        "key": "literal-public", "family_digest": "c" * 64, "market_identity": "d" * 64}),
        request=freeze(dict(p.request) | {"reporting_currency": 0, "accounts": [0]}),
        payload_digests=freeze(dict(p.payload_digests) | {k: "e" * 64 for k in (
            "arrays", "header", "extra_arrays", "policy")}))


def normalized():
    p = source_packet()
    return canonical_checkpoint_panel(p, project(p), bind())


def test_calls_canonical_source_keeps_manifest_and_full_sidecar_separate():
    bundle, plan, result = normalized()
    d = result.data
    assert d["schema"] == "quantbt.canonical_return_panel.v1"
    assert d["status"] == "SUPPORTED_RETURN" and d["qualified_intervals"] == 1
    assert d["rows"][0]["simple_net_return"] is None
    assert d["rows"][1]["simple_net_return"] == pytest.approx(float(Fraction(99, 100) - 1))
    assert d["rows"][1]["log_net_return"] == pytest.approx(log(.99))
    assert bundle.manifest.record.data["economics"]["native_currency"] == "USDT"
    assert bundle.manifest.record.data["evidence_role"] == "retrospective"
    assert plan.frequency_ns is None and plan.asof_ns == 10
    assert d["metrics"]["closed_trade_profit_factor"]["value"] is None
    assert "sharpe" not in d["metrics"]


def test_invalid_selected_canonical_does_not_generate_fake_zero_return():
    bundle, plan, _ = normalized(); data = bundle.record.data
    points = data["tables"]["economic_path"]
    points[-1].update(equity=None, status="UNVALUED")
    manifest = data["manifest"];manifest.pop("table_digest")
    result = normalize(EvidenceBundle.from_frames(manifest, economic_path=points, cashflows=[]), plan).data
    assert result["status"] == "BLOCKED" and result["rows"][-1]["simple_net_return"] is None
    assert "VALUATION_UNVALUED" in result["reasons"]


def test_unknown_flow_and_dependency_revision_cannot_normalize_as_exact():
    bundle, plan, _ = normalized()
    for bad in ("flow", "revision"):
        d = bundle.record.data;m = d["manifest"];m.pop("table_digest")
        if bad == "flow":
            m["economics"].update(flow_contract="UNKNOWN", flow_attestation=None)
        else:
            m["source_revisions"][-1]["depends_on"][0]["revision"] = "mismatch"
        result = normalize(EvidenceBundle.from_frames(m, **d["tables"]), plan).data
        assert result["status"] == "BLOCKED"
        assert result["rows"][-1]["simple_net_return"] is None


def test_archive_knowledge_time_is_not_historical_asof_availability():
    bundle, plan, _ = normalized()
    d = bundle.record.data
    assert d["manifest"]["clock"]["available_at_ns"] > d["manifest"]["clock"]["end_ns"]
    # Canonical plan clipping is not an archive catalog/as-of permission proof.
    assert d["manifest"]["evidence_role"] != "strict_OOS"


def test_exact_tiny_oracle_100_110_99_and_no_double_costs():
    bundle, _, _ = normalized(); m = bundle.record.data["manifest"];m.pop("table_digest")
    m["clock"].update(start_ns=0, end_ns=2 * DAY, watermark_ns=2 * DAY, available_at_ns=2 * DAY)
    points = [dict(time_ns=t * DAY, sequence=0, available_at_ns=t * DAY, equity=v,
                   status="VALID", segment_id="s", active_exposure=None, event_refs=[])
              for t, v in enumerate((100., 110., 99.))]
    result = normalize(EvidenceBundle.from_frames(m, economic_path=points, cashflows=[]),
                       APFPlan(2 * DAY, "USDT", "USDT", "UTC_24x7", None)).data
    assert [r["simple_net_return"] for r in result["rows"][1:]] == pytest.approx([.1, -.1])
    assert sum(r["log_net_return"] for r in result["rows"][1:]) == pytest.approx(log(.99))
    assert result["metrics"]["total_return"]["value"] == pytest.approx(-.01)
    assert result["metrics"]["investment_max_drawdown"]["value"] == pytest.approx(.1)


def test_binding_is_explicit_not_a_stablecoin_peg_guess():
    with pytest.raises(ValueError):
        NativeCurrencyBinding("USD", "tools/q121_runtime/a.py", "a" * 64, "b" * 64)
    with pytest.raises(ValueError):
        NativeCurrencyBinding("USDC", "tools/q121_runtime/stage3164_shared_actual.py", "a" * 64, "b" * 64)
    p = source_packet()
    with pytest.raises(ValueError, match="reporting-currency"):
        canonical_checkpoint_panel(replace(p, request=freeze(dict(p.request) | {"reporting_currency": 1})),
                                   project(p), bind())
