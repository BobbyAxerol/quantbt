"""Synthetic canonical-consumer controls; no saved packet or engine execution."""
from copy import deepcopy
import json

import pytest

from tests.apf_q12113 import fixtures as f
from tools.q121_runtime import u08_consumer166_service as subject
from quantbt.diagnostics.apf.results import APFResult
from quantbt.diagnostics.apf.service import QuantBTDiagnostics
from quantbt.diagnostics.apf.sources import InMemoryEvidenceSource
from quantbt.mode5.dossier.records import Record


def source(*, run="synthetic", currency="USD"):
    meta = f.manifest(run=run, end=20, currency=currency, evidence_role="retrospective")
    meta["source_revisions"] = [
        dict(source_id="carry", revision="1", kind="carry", depends_on=[], independent=True),
        dict(source_id="nav", revision="1", kind="valuation", independent=False,
             depends_on=[dict(source_id="carry", revision="1")])]
    return f.bundle(values=(100., 110., 99.), times=(0, 10, 20), meta=meta, cashflows=[])


def panel(original):
    return QuantBTDiagnostics(InMemoryEvidenceSource((original,))).apf(
        runs=(original.manifest.key,), plan=f.plan(asof_ns=30, allowed_roles=("retrospective",)))


def test_closed_record_roundtrip_keeps_original_immutable():
    original = source()
    data = original.record.data
    restored = subject.bundle(data)
    assert restored.identity == original.identity
    data["tables"]["economic_path"][0]["equity"] = 1.
    assert original.record.data["tables"]["economic_path"][0]["equity"] == 100.
    assert restored.identity == original.identity


def test_no_flow_independent_ratios_and_whole_growth():
    original = source()
    facts = subject.independent_ratios(panel(original), (original,))
    assert facts[0]["qualified_intervals"] == 2
    assert facts[0]["checkpoint_count"] == 3
    assert facts[0]["metrics"]["total_return"]["value"] == pytest.approx(-.01, abs=1e-12)
    assert facts[0]["metrics"]["closed_trade_profit_factor"]["value"] is None


@pytest.mark.parametrize("fault", ("ratio", "clock", "trade", "action", "rows"))
def test_consumer_rejects_wrong_math_clocks_or_fabricated_attribution(fault):
    original = source()
    data = panel(original).to_dict()
    row = data["series"][0]["panel"]
    if fault == "ratio": row["rows"][1]["simple_net_return"] = 0.
    elif fault == "clock": row["rows"][1]["period_end_ns"] += 1
    elif fault == "trade": row["metrics"]["closed_trade_profit_factor"]["value"] = 1.
    elif fault == "action": row["metrics"]["closed_action_win_rate"]["value"] = .5
    else: row["rows"].pop()
    with pytest.raises(ValueError):
        subject.independent_ratios(APFResult(Record.of(data)), (original,))


def test_future_source_cache_and_carry_dependency_negative_controls():
    original = source()
    before = original.record.payload
    proof = subject.revision_guards(original, f.plan(asof_ns=30, allowed_roles=("retrospective",)))
    assert proof["future_revision_refused"] and proof["cache_authorization_rechecked"]
    assert any("DEPENDENCY_REVISION_MISMATCH" in r for r in proof["dependency_invalidation_reasons"])
    assert proof["old_snapshot_unchanged"] and original.record.payload == before


def test_unrelated_independent_valuation_is_not_a_carry_dependency_witness():
    data = source().record.data
    data["manifest"]["source_revisions"][-1].update(depends_on=[], independent=True)
    original = subject.bundle(data)
    with pytest.raises(ValueError, match="carry-dependent"):
        subject.revision_guards(original, f.plan(asof_ns=30, allowed_roles=("retrospective",)))


def test_all_transports_cli_markdown_and_notebook_table_use_same_facts(tmp_path):
    original = source()
    result = subject.request("synthetic", (original,), tmp_path / "request", asof_ns=30)
    assert result["status"] == "SOFTWARE_CHAIN_QUALIFIED_NO_ALLOCATION_ACTION"
    assert result["allocation_action"] == "NONE" and not result["independent_OOS"]
    assert result["same_canonical_identity"] and result["work"]["financial_replays"] == 0
    frames = tmp_path / "request/frames-report"
    cli = tmp_path / "request/cli-report"
    assert (frames / "report.json").read_bytes() == (cli / "report.json").read_bytes()
    assert (frames / "report.md").read_bytes() == (cli / "report.md").read_bytes()
    tables = json.loads((tmp_path / "request/tables.json").read_bytes())
    assert tables["result_id"] == result["result_id"] and len(tables["tables"][0]["rows"]) == 3


def test_mixed_native_currencies_refuse_before_export(tmp_path):
    path = tmp_path / "mixed"
    with pytest.raises(ValueError, match="no inferred peg"):
        subject.request("mixed", (source(run="a"), source(run="b", currency="USDT")), path, asof_ns=30)
    assert not path.exists()


def test_cli_mismatch_keeps_original_report_instead_of_retry(tmp_path, monkeypatch):
    from quantbt.diagnostics.apf import __main__ as cli
    def wrong(argv):
        path = tmp_path / "wrong/cli-report"
        path.mkdir()
        (path / "report.json").write_text("{}")
        return 0
    monkeypatch.setattr(cli, "main", wrong)
    with pytest.raises(ValueError, match="CLI"):
        subject.request("synthetic", (source(),), tmp_path / "wrong", asof_ns=30)
    assert (tmp_path / "wrong/frames-report/report.json").is_file()
    assert (tmp_path / "wrong/cli-report/report.json").read_text() == "{}"


@pytest.mark.parametrize("flow", ("UNKNOWN", "EXPLICIT_EVENTS"))
def test_simple_ratio_oracle_refuses_unreconciled_or_external_flow_contract(flow):
    original = source()
    data = deepcopy(original.record.data)
    data["manifest"]["economics"]["flow_contract"] = flow
    data["manifest"]["economics"]["flow_attestation"] = None
    changed = subject.bundle(data)
    with pytest.raises(ValueError, match="no-flow"):
        subject.independent_ratios(panel(changed), (changed,))
