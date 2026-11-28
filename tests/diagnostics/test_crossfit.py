from dataclasses import replace

import pytest

from quantbt.diagnostics import AccessPolicy, bind_regime_evidence_source
from quantbt.diagnostics.apf.errors import EvidenceError
from quantbt.diagnostics.decisions.crossfit import EVIDENCE, PLAN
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
