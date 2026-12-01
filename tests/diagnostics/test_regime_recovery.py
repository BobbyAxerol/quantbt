from dataclasses import replace

import pytest

from quantbt.diagnostics import AccessPolicy, InMemoryEvidenceSource, QuantBTDiagnostics, bind_regime_evidence_source
from quantbt.diagnostics.apf.contracts import EvidenceBudget
from quantbt.diagnostics.apf.errors import EvidenceError, ResourceLimit
from quantbt.diagnostics.regime_recovery import SCHEMA
from quantbt.mode5.dossier.evidence import EvidenceCatalog, Source
from quantbt.mode5.dossier.records import Record


def control():
    def episode(key, start, end, boundary="OBSERVED_END"):
        return dict(id=key, state="A", clock="CONFIRMED", onset_ns=start, start_ns=start, end_ns=end,
                    available_ns=end, boundary=boundary, source=f"episode:{key}")

    def campaign(key, start, values, terminal=None):
        return dict(id=key, origin_ns=start, available_ns=start, source=f"campaign:{key}", terminal=terminal,
                    marks=[dict(id=f"{key}:{i}", time_ns=start+i, available_ns=start+i, price=p, net_cash=c)
                           for i, (p, c) in enumerate(values)])

    stop = dict(id="stop-fill", kind="COMPETING_STOP", time_ns=32, available_ns=32, source="owner:terminal-fill")
    return dict(schema=SCHEMA, definition=dict(account="literal-original-account", currency="USD",
        axis="A-registered-axis", clock="CONFIRMED", state="A", current_episode="current", published_ns=-1,
        minimum_survivors=1, remaining_horizon_ns=2, followup_ns=4, grid_ns=1, cash_target=0,
        price_target=100, price_direction="AT_OR_ABOVE"), episodes=[
            episode("short", 0, 1), episode("long", 2, 11), episode("current", 12, 20, "RIGHT_CENSORED")],
        campaigns=[
            campaign("recovers", 30, [(95,-8),(100,-5),(101,-1),(101,0),(102,1)]),
            campaign("stops", 30, [(94,-8),(95,-7),(96,1),(100,2),(101,3)], stop),
            campaign("gap", 30, [(94,-6),(None,None),(102,1),(102,2),(103,3)]),
            campaign("censor", 39, [(90,-3),(91,-2)]),
        ])


def query(directory, data, *, cutoff=42):
    record = Record.of(data)
    path = directory / "recovery.json"
    path.write_text(record.payload)
    witness = bind_regime_evidence_source(record.identity, role="synthetic", start_ns=0, end_ns=40, ready_ns=42)
    access = AccessPolicy("cohort", ("synthetic",), (witness.manifest_id,), 42, "diagnostic")
    catalog = EvidenceCatalog((Source("recovery", str(path), record.identity, path.stat().st_size, witness),), access)
    return dict(access=access, catalog=catalog, evidence_ref=catalog.ref("recovery"), context=None,
                recovery_as_known_ns=cutoff)


def test_age_condition_and_recovery_competition(tmp_path):
    out = QuantBTDiagnostics(InMemoryEvidenceSource(())).analyze_regime_mechanism(**query(tmp_path, control())).data
    reference = out["reference"]
    assert reference["age_ns"] == 8 and reference["survivors"] == ["long"]
    assert reference["mean_remaining_ns"] == 1 and reference["probability_bounds"] == [0,0]
    recovers, stops, gap, censor = out["campaigns"]
    assert recovers["price_reference"]["mark_id"] == "recovers:1"
    assert recovers["net_cash"]["mark_id"] == "recovers:3"
    assert recovers["price_reference"]["time_ns"] == 31
    assert recovers["net_cash"]["time_ns"] == 33
    assert stops["net_cash"]["status"] == "COMPETING_STOP"
    assert stops["net_cash"]["terminal_id"] == "stop-fill"
    assert stops["price_reference"]["time_ns"] == 33
    assert gap["net_cash"] == dict(status="MISSING_MARK", missing_at_ns=31)
    assert censor["net_cash"]["status"] == "RIGHT_CENSORED"
    assert out["recovery_fraction_bounds"] == [0.25,0.75]
    assert out["interpretation"]["status"] == "ABSTAINED"


@pytest.mark.parametrize(("change", "reason"), [
    ({"onset_ns": None}, "UNKNOWN_ONSET"),
    ({"end_ns": 21, "available_ns": 21}, "EMPTY_SURVIVOR_SET"),
])
def test_unknown_onset_and_no_survivors(tmp_path, change, reason):
    data = control()
    data["episodes"][-1].update(change)
    out = QuantBTDiagnostics(InMemoryEvidenceSource(())).analyze_regime_mechanism(**query(tmp_path, data)).data
    assert out["reference"]["status"] == reason
    assert out["reference"].get("mean_remaining_ns") is None


def test_sparse_and_censored_survivor_summary(tmp_path):
    data = control()
    data["episodes"][1]["boundary"] = "RIGHT_CENSORED"
    service = QuantBTDiagnostics(InMemoryEvidenceSource(()))
    out = service.analyze_regime_mechanism(**query(tmp_path, data)).data
    assert out["reference"]["censored_survivors"] == 1
    assert out["reference"]["probability_bounds"] == [0,1]
    assert out["reference"]["mean_remaining_ns"] is None
    data["definition"]["minimum_survivors"] = 2
    out = service.analyze_regime_mechanism(**query(tmp_path, data)).data
    assert out["reference"]["status"] == "SPARSE_SURVIVOR_SET"


def test_pending_tail_and_future_cash_are_cutoff_bound(tmp_path):
    service = QuantBTDiagnostics(InMemoryEvidenceSource(()))
    data = control()
    before = service.analyze_regime_mechanism(**query(tmp_path, data, cutoff=31)).data
    assert before["net_cash_counts"] == {"MISSING_MARK":1, "PENDING":2}
    data["campaigns"][0]["marks"][-1]["net_cash"] = 333
    changed = service.analyze_regime_mechanism(**query(tmp_path, data, cutoff=31)).data
    assert changed["campaigns"] == before["campaigns"]
    request = query(tmp_path, data)
    with pytest.raises(PermissionError, match="future or immature"):
        service.analyze_regime_mechanism(**dict(request, access=replace(request["access"], cutoff_ns=41)))


def test_missing_grid_and_clock_mismatch_are_explicit(tmp_path):
    service = QuantBTDiagnostics(InMemoryEvidenceSource(()))
    data = control()
    del data["campaigns"][0]["marks"][1]
    out = service.analyze_regime_mechanism(**query(tmp_path, data)).data
    assert out["campaigns"][0]["price_reference"]["status"] == "MISSING_MARK"
    data["episodes"][0]["clock"] = "RAW_ONSET"
    with pytest.raises(EvidenceError, match="clock"):
        service.analyze_regime_mechanism(**query(tmp_path, data))


def test_aggregate_row_budget_precedes_mark_validation(tmp_path):
    data = control()
    data["campaigns"][0]["marks"][0]["price"] = "malformed"
    rows = len(data["episodes"]) + len(data["campaigns"]) + sum(len(row["marks"]) for row in data["campaigns"])
    limited = QuantBTDiagnostics(InMemoryEvidenceSource(()), budget=EvidenceBudget(max_rows=rows - 1))
    request = query(tmp_path, data)
    with pytest.raises(ResourceLimit, match="recovery observation row budget"):
        limited.analyze_regime_mechanism(**request)
    admitted = QuantBTDiagnostics(InMemoryEvidenceSource(()), budget=EvidenceBudget(max_rows=rows))
    with pytest.raises(EvidenceError, match="price mark"):
        admitted.analyze_regime_mechanism(**request)


def test_recovery_report_byte_budget_preserves_exact_fit(tmp_path):
    data = control()
    data["campaigns"] = [
        dict(id=f"quiet:{index}", origin_ns=30, available_ns=30, source=f"chưa có mark:{index}", marks=[], terminal=None)
        for index in range(12)
    ]
    request = query(tmp_path, data)
    expected = QuantBTDiagnostics(InMemoryEvidenceSource(())).analyze_regime_mechanism(**request)
    report_bytes = len(expected.payload.encode("utf-8"))
    assert (tmp_path / "recovery.json").stat().st_size < report_bytes
    limited = QuantBTDiagnostics(InMemoryEvidenceSource(()), budget=EvidenceBudget(max_total_bytes=report_bytes - 1))
    with pytest.raises(ResourceLimit, match="recovery cohort report byte budget"):
        limited.analyze_regime_mechanism(**request)
    exact = QuantBTDiagnostics(InMemoryEvidenceSource(()), budget=EvidenceBudget(max_total_bytes=report_bytes))
    assert exact.analyze_regime_mechanism(**request) == expected
