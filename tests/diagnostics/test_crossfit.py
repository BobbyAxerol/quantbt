from dataclasses import replace

import pytest

from quantbt.diagnostics import AccessPolicy, bind_regime_evidence_source
from quantbt.diagnostics.apf.errors import EvidenceError, ResourceLimit
from quantbt.diagnostics.decisions import crossfit_blocks
from quantbt.diagnostics.decisions.crossfit import EVIDENCE, PLAN, PLAN_V2
from quantbt.diagnostics.decisions.crossfit_blocks import EVIDENCE_V2
from quantbt.diagnostics.decisions.report import ResearchDecisionReport
from quantbt.mode5.dossier.evidence import EvidenceCatalog, Source
from quantbt.mode5.dossier.records import Record


def control():
    origins = [dict(id=str(i), start_ns=i*10, end_ns=i*10+8, state=state, state_known_ns=i*10-1)
               for i, state in enumerate(("A","B","A","B"))]
    plan = dict(schema=PLAN, bank="bank", ledger="ledger", partition="partition",
                metric="net_simple_mean.v1", candidates=["base","specialist"], origins=origins,
                split_ns=20, end_ns=40)
    outcomes = []
    for origin, (base, specialist, disposition) in zip(origins, (
            (.10,.12,"COMPLETE"), (.20,.10,"COMPLETE"), (.05,-1.,"TERMINAL"), (.02,.25,"COMPLETE")), strict=True):
        outcomes.append(dict(origin_id=origin["id"], candidates=[
            dict(id="base", status="COMPLETE", utility=base, available_ns=origin["end_ns"], source="base-mark"),
            dict(id="specialist",status=disposition,utility=specialist,available_ns=origin["end_ns"],source="specialist-mark"),
        ]))
    return plan, dict(schema=EVIDENCE, plan_id=Record.of(plan).identity,outcomes=outcomes)


def query(directory, plan, evidence, *, start=0, end=40, ready=42):
    sources = []
    for name, data, clocks in (("plan",plan,(start-2,start-1,start-1)),("evidence",evidence,(start,end,ready))):
        record = Record.of(data)
        path = directory / f"{name}.json"
        path.write_text(record.payload)
        witness = bind_regime_evidence_source(record.identity, role="synthetic",
            start_ns=clocks[0],end_ns=clocks[1],ready_ns=clocks[2])
        sources.append(Source(name,str(path),record.identity,path.stat().st_size,witness))
    access = AccessPolicy("crossfit",("synthetic",),tuple(row.witness.manifest_id for row in sources),ready,"diagnostic")
    catalog = EvidenceCatalog(tuple(sources),access)
    return dict(catalog=catalog,plan_ref=catalog.ref("plan"),evidence_ref=catalog.ref("evidence"),access=access)


def test_signed_full_horizon_gap_keeps_terminal_and_selection_frozen(tmp_path):
    plan, evidence = control()
    result = ResearchDecisionReport.compare_crossfit(**query(tmp_path,plan,evidence)).data
    assert result["static_winner"] == "base"
    assert result["state_winners"] == {"A":"specialist","B":"base"}
    assert result["full_origin_signed_gap"] == pytest.approx(-.525)
    assert result["evaluation_rows"][0]["terminal_disposition"] == "CANDIDATE_TERMINAL_ANCHOR_SURVIVED"
    evidence["outcomes"][-1]["candidates"][1]["utility"] = 42
    after = ResearchDecisionReport.compare_crossfit(**query(tmp_path,plan,evidence)).data
    assert [after[key] for key in ("static_winner","state_winners","training_rows")] == [
        result[key] for key in ("static_winner","state_winners","training_rows")]


def test_missing_operand_preserved_before_common_mask(tmp_path):
    plan, evidence = control()
    evidence["outcomes"][2]["candidates"][1].update(utility=None,status="FAILED")
    out = ResearchDecisionReport.compare_crossfit(**query(tmp_path,plan,evidence)).data
    assert out["full_origin_signed_gap"] is None
    assert out["evaluation_origins"] == 2 and out["matched_origins"] == 1
    assert out["common_mask_signed_gap"] == 0 and out["common_mask_claim"] == "DESCRIPTIVE_PAIRED_SUBSET"
    assert out["evaluation_rows"][0]["candidates"]["specialist"]["status"] == "FAILED"


def test_training_winner_is_ranked_when_finite_utilities_exceed_float_sum(tmp_path):
    plan, evidence = control()
    for row in evidence["outcomes"][:2]:
        row["candidates"][0]["utility"] = 1e308
        row["candidates"][1]["utility"] = 9e307
    report = ResearchDecisionReport.compare_crossfit(**query(tmp_path, plan, evidence)).data
    assert report["static_winner"] == "base"
    assert report["state_winners"] == {"A": "base", "B": "base"}
    assert report["full_origin_signed_gap"] == 0


def test_single_split_retains_finite_mean_of_large_signed_gaps(tmp_path):
    plan, evidence = control()
    plan["origins"][-1]["state"] = "A"
    evidence["plan_id"] = Record.of(plan).identity
    for row in evidence["outcomes"][2:]:
        row["candidates"][0]["utility"] = 0
        row["candidates"][1].update(status="COMPLETE", utility=1e308)
    report = ResearchDecisionReport.compare_crossfit(**query(tmp_path, plan, evidence)).data
    assert [row["signed_gap"] for row in report["evaluation_rows"]] == [1e308, 1e308]
    assert report["matched_origins"] == 2
    assert report["full_origin_signed_gap"] == report["common_mask_signed_gap"] == 1e308


def test_unrepresentable_origin_gap_returns_typed_evidence_error(tmp_path):
    plan, evidence = control()
    baseline, challenger = evidence["outcomes"][2]["candidates"]
    baseline["utility"] = -1e308
    challenger.update(status="COMPLETE", utility=1e308)
    request = query(tmp_path, plan, evidence)
    with pytest.raises(EvidenceError, match="signed gap.*finite numeric domain"):
        ResearchDecisionReport.compare_crossfit(**request)


def test_future_training_labels_and_reordered_roster_fail_closed(tmp_path):
    plan, evidence = control()
    evidence["outcomes"][0]["candidates"][1]["available_ns"] = 20
    q = query(tmp_path,plan,evidence)
    with pytest.raises(PermissionError,match="future or immature"):
        ResearchDecisionReport.compare_crossfit(**dict(q,access=replace(q["access"],cutoff_ns=41)))
    out = ResearchDecisionReport.compare_crossfit(**q).data
    assert out["static_winner"] is None and out["full_origin_signed_gap"] is None
    assert out["training_rows"][0]["candidates"]["specialist"]["status"] == "IMMATURE"
    evidence["outcomes"].reverse()
    with pytest.raises(EvidenceError,match="frozen origin"):
        ResearchDecisionReport.compare_crossfit(**query(tmp_path,plan,evidence))


def multiblock():
    plan = dict(
        schema=PLAN_V2, bank="registered-bank", ledger="ordered-trials", partition="observed-state-v1",
        metric="net_simple_mean.v1", unknown_policy="STATIC_BASELINE", embargo_ns=1, min_train=2, min_state=1,
        economics=dict(contract_id="matched-carry-net-cost", currency="USD", opening_capital=100., horizon_ns=8),
        candidates=["base", "specialist"],
        origins=[dict(id=str(i), start_ns=i*10, end_ns=i*10+8, market_block=f"market-{i//2}")
                 for i in range(10)],
        blocks=[dict(id=f"outer-{i}",fit_cutoff_ns=i*10,evaluation_ids=[str(i),str(i+1)]) for i in (4,6,8)],
    )
    outcomes = []
    deltas = (.25,-.375,.125,-.5,-1.,.5,.5,-.25,.375,.25)
    for i, (origin, delta) in enumerate(zip(plan["origins"], deltas, strict=True)):
        base = 0. if i == 4 else .125
        outcomes.append(dict(
            origin_id=origin["id"], state=("A","B")[i%2], state_known_ns=i*10+1 if i==9 else i*10-1,
            candidates=[
                dict(id="base",status="COMPLETE",utility=base,available_ns=origin["end_ns"],source="anchor"),
                dict(id="specialist",status="TERMINAL" if i==4 else "COMPLETE",utility=base+delta,
                     available_ns=origin["end_ns"],source="challenger"),
            ],
        ))
    return plan, dict(schema=EVIDENCE_V2,plan_id=Record.of(plan).identity,
                      economics=dict(plan["economics"]),outcomes=outcomes)


def read_blocks(path, plan, evidence, **options):
    path.mkdir()
    req = query(path,plan,evidence,end=98,ready=100)
    return ResearchDecisionReport.compare_crossfit(**req,**options).data


@pytest.mark.parametrize("fixture, end, ready", [(control, 40, 42), (multiblock, 98, 100)])
def test_output_budget_refuses_before_record_validation(tmp_path, monkeypatch, fixture, end, ready):
    plan, evidence = fixture()
    plan["bank"] = "ngân hàng 🧪"
    evidence["plan_id"] = Record.of(plan).identity
    evidence["outcomes"][0]["candidates"][0]["source"] = 'source\n"é"'
    request = query(tmp_path, plan, evidence, end=end, ready=ready)
    read = ResearchDecisionReport.compare_crossfit
    expected = read(**request)
    size = len(expected.payload.encode("utf-8"))
    assert sum(row["bytes"] for row in request["catalog"].manifest.data["sources"]) < size
    assert r"\ud83e\uddea" in expected.payload

    validated = []
    validate = Record.__post_init__

    def track_report(record):
        if '"schema":"quantbt.ri.crossfit_report.' in record.payload:
            validated.append(record.payload)
        validate(record)

    monkeypatch.setattr(Record, "__post_init__", track_report)
    with pytest.raises(ResourceLimit, match="cross-fit report byte budget exceeded"):
        read(**request, maximum_bytes=size - 1)
    assert len(validated) == 0
    assert read(**request, maximum_bytes=size) == expected
    assert validated == [expected.payload]


def test_multiblock_signed_terminal_and_paired_refit_sensitivity(tmp_path):
    report = read_blocks(tmp_path/"exact",*multiblock())
    first, second, third = report["blocks"]
    assert first["state_winners"]["A"] == "specialist"
    assert second["state_winners"]["A"] == third["state_winners"]["A"] == "base"
    assert first["evaluation_rows"][0]["terminal_disposition"] == "CANDIDATE_TERMINAL_ANCHOR_SURVIVED"
    last = third["evaluation_rows"][-1]
    assert last["state"] == "UNKNOWN" and last["state_known_ns"] is None
    assert last["anchor"] == last["challenger"] == "base"
    assert report["summary"] == pytest.approx(
        dict(registered=6,matched=6,full_origin_signed_gap=-1/6,common_mask_signed_gap=-1/6),
    )
    assert report["fixed_fit"]["range"] == pytest.approx([-.25,0.])
    assert report["refit"]["range"] == pytest.approx([-.25,7/32])
    assert report["refit"]["deletions"][2]["omitted_market_block"] == "market-2"
    assert report["refit"]["deletions"][2]["full_origin_signed_gap"] == pytest.approx(7/32)


def test_multiblock_retains_large_finite_gaps_through_both_deletion_ranges(tmp_path):
    plan, evidence = multiblock()
    for i, row in enumerate(evidence["outcomes"]):
        state_a = i % 2 == 0 or i >= 8
        row.update(state="A" if state_a else "B", state_known_ns=i * 10 - 1)
        row["candidates"][0].update(status="COMPLETE", utility=0 if state_a else .25)
        row["candidates"][1].update(status="COMPLETE", utility=1e308 if i >= 8 else (.125 if state_a else 0))
    report = read_blocks(tmp_path / "large-finite", plan, evidence)
    summary = report["summary"]
    assert summary["matched"] == summary["registered"] == 6
    assert summary["full_origin_signed_gap"] == summary["common_mask_signed_gap"] == 1e308 / 3
    assert [row["signed_gap"] for row in report["blocks"][-1]["evaluation_rows"]] == [1e308, 1e308]
    for name in ("fixed_fit", "refit"):
        uncertainty = report[name]
        assert uncertainty["status"] == "OBSERVED"
        assert uncertainty["range"] == [.0625, 1e308 / 2]


def test_multiblock_earlier_review_is_invariant_to_future_outcomes_and_state(tmp_path):
    plan, evidence = multiblock()
    first = read_blocks(tmp_path/"one",plan,evidence,asof_ns=47)
    evidence["outcomes"][4]["candidates"][1].update(status="MISSING",utility=None)
    evidence["outcomes"][8]["state"] = "other"
    later_revision = read_blocks(tmp_path/"two",plan,evidence,asof_ns=47)
    assert later_revision["evidence_ref"] != first["evidence_ref"]
    assert later_revision["blocks"] == first["blocks"]
    assert [b["status"] for b in first["blocks"]] == ["FIT_READ","FIT_PENDING","FIT_PENDING"]
    later = read_blocks(tmp_path/"observed",plan,evidence)
    assert later["summary"]["registered"] == 6 and later["summary"]["matched"] == 4
    assert later["summary"]["full_origin_signed_gap"] is None and later["refit"]["range"] is None
    assert later["blocks"][0]["evaluation_rows"][0]["candidates"]["specialist"]["status"] == "MISSING"


def test_multiblock_embargo_and_label_maturity_are_independent(tmp_path):
    plan, evidence = multiblock()
    plan["embargo_ns"] = 3
    evidence["plan_id"] = Record.of(plan).identity
    evidence["outcomes"][2]["candidates"][1]["available_ns"] = 40
    report = read_blocks(tmp_path/"regulated",plan,evidence)
    ledger = {r["origin_id"]:r["status"] for r in report["blocks"][0]["training"]}
    assert ledger == {"0":"MATURE_COMMON_BANK","1":"MATURE_COMMON_BANK","2":"IMMATURE","3":"EMBARGOED"}
    assert report["blocks"][1]["training"][2]["status"] == "MATURE_COMMON_BANK"
    assert report["refit"]["status"] == "UNAVAILABLE" and report["refit"]["deletions"]


def test_refit_only_when_deletion_removes_a_mature_common_bank_row(tmp_path, monkeypatch):
    plan, evidence = multiblock()
    delayed, incomplete = evidence["outcomes"][2:4]
    delayed.update(state="UNKNOWN", state_known_ns=None)
    delayed["candidates"][1]["available_ns"] = 40
    incomplete["candidates"][1].update(status="FAILED", utility=None)
    calls = []
    fit = crossfit_blocks._fit

    def tracked_fit(outcomes, plan, cutoff, omit=None, **options):
        if omit is not None:
            calls.append((cutoff, omit))
        return fit(outcomes, plan, cutoff, omit, **options)

    monkeypatch.setattr(crossfit_blocks, "_fit", tracked_fit)
    report = read_blocks(tmp_path / "eligible", plan, evidence)
    assert report["summary"]["matched"] == report["summary"]["registered"] == 6
    assert report["blocks"][0]["training"][2:] == [
        {"origin_id": "2", "status": "IMMATURE"},
        {"origin_id": "3", "status": "INCOMPLETE_BANK"},
    ]
    assert calls == [
        (40, "market-0"), (60, "market-0"), (80, "market-0"),
        (60, "market-1"), (80, "market-1"), (60, "market-2"),
        (80, "market-2"), (80, "market-3"),
    ]
    assert [row["registered"] for row in report["refit"]["deletions"]] == [6, 6, 4, 4, 4]


def test_multiblock_requires_exact_capital_cutoff_and_order(tmp_path):
    plan, evidence = multiblock()
    with pytest.raises(PermissionError,match="fit inside the grant"):
        read_blocks(tmp_path/"cutoff",plan,evidence,asof_ns=101)
    with pytest.raises(ResourceLimit,match="rectangular row budget"):
        read_blocks(tmp_path/"budget",plan,evidence,maximum_rows=19)
    evidence["economics"]["opening_capital"] = 101.
    with pytest.raises(EvidenceError,match="frozen economics"):
        read_blocks(tmp_path/"capital",plan,evidence)
    plan["blocks"][1]["evaluation_ids"].reverse()
    evidence["economics"] = dict(plan["economics"])
    evidence["plan_id"] = Record.of(plan).identity
    with pytest.raises(EvidenceError,match="disjoint and follow"):
        read_blocks(tmp_path/"order",plan,evidence)


def test_multiblock_refuses_oversized_training_ledger_before_scoring(tmp_path, monkeypatch):
    plan, evidence = multiblock()
    plan["origins"] = [
        dict(id=str(i), start_ns=i*10, end_ns=i*10+8, market_block=f"market-{i//8}")
        for i in range(80)
    ]
    plan["blocks"] = [
        dict(id=f"outer-{i}", fit_cutoff_ns=i*10, evaluation_ids=[str(i), str(i+1)])
        for i in range(32, 80, 2)
    ]
    prototype = evidence["outcomes"][0]
    evidence["plan_id"] = Record.of(plan).identity
    evidence["outcomes"] = [
        dict(prototype, origin_id=origin["id"], state_known_ns=origin["start_ns"]-1,
             candidates=[dict(row, available_ns=origin["end_ns"]) for row in prototype["candidates"]])
        for origin in plan["origins"]
    ]
    request = query(tmp_path, plan, evidence, end=798, ready=800)
    raw_bytes = sum(row["bytes"] for row in request["catalog"].manifest.data["sources"])

    def forbid_scoring(*args, **kwargs):
        pytest.fail("The retained training ledger alone exceeds the cap")

    with monkeypatch.context() as context:
        context.setattr(crossfit_blocks, "_score", forbid_scoring)
        with pytest.raises(ResourceLimit, match="cross-fit report byte budget exceeded"):
            ResearchDecisionReport.compare_crossfit(**request, maximum_bytes=raw_bytes)

    report = ResearchDecisionReport.compare_crossfit(**request, maximum_bytes=1_000_000)
    report_bytes = len(report.payload.encode())
    assert ResearchDecisionReport.compare_crossfit(**request, maximum_bytes=report_bytes) == report
    with pytest.raises(ResourceLimit, match="cross-fit report byte budget exceeded"):
        ResearchDecisionReport.compare_crossfit(**request, maximum_bytes=report_bytes-1)
    early = ResearchDecisionReport.compare_crossfit(**request, asof_ns=300, maximum_bytes=raw_bytes)
    assert all(block["status"] == "FIT_PENDING" and not block["training"] for block in early.data["blocks"])
