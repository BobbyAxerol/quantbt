from dataclasses import replace

import numpy as np
import pytest

from quantbt.diagnostics.apf import (APFResult, EvidenceBundle, InMemoryEvidenceSource, PortfolioBaseline,
    QuantBTDiagnostics, reconcile_execution)
from quantbt.diagnostics.apf.errors import EvidenceError
from .fixtures import DAY, evidence as market_evidence, execute, study
from .test_bridge import bindings, evidence


def fast_study(**kwargs):
    options,full = study(**kwargs)
    options["analysis_recipe"] = replace(options["analysis_recipe"],draws=2)
    return options,full


@pytest.mark.parametrize("field",["opening_state_digest","capital_policy_digest","market_snapshot_digest","execution_fidelity"])
def test_incompatible_replay_bindings_do_not_certify_financial_reconciliation(field):
    value = "f"*64 if field.endswith("digest") else "OTHER_MODEL"
    result = reconcile_execution(evidence(),evidence(bindings=bindings(**{field:value})),mode="recorded_fill_accounting",asof_ns=10).data
    assert field in result["binding_differences"]
    assert result["claims"]["financial_reconciliation"] is False


@pytest.mark.parametrize("future",[False,True])
def test_bridge_cannot_be_attached_to_wrong_candidate_or_future_dossier(future):
    options,_ = fast_study()
    bound = bindings(currency="USD",risk_numeraire="USD",scope_id="c")
    if not future:
        bound["alpha_code_digest"] = "f"*64
    left,right = evidence(bindings=bound),evidence(bindings=bound)
    options["execution_bridge"] = reconcile_execution(left,right,mode="recorded_fill_accounting",
        asof_ns=385*DAY if future else 384*DAY)
    with pytest.raises(EvidenceError,match="frontier|candidate identity"):
        execute(options)


def test_training_currency_contract_must_match_even_when_both_panels_are_valid():
    options,_ = fast_study()
    from quantbt.diagnostics.apf import APFPlan
    from tests.apf_q12113.fixtures import manifest, mark
    prefix = []
    for key in options["runs"]:
        source = options["training"].to_dict()["series"][list(options["runs"]).index(key)]
        meta = source["manifest"]
        meta.pop("table_digest")
        meta["source_revisions"].append(dict(source_id="fx",revision="1",kind="fx",independent=True,depends_on=[]))
        values = source["panel"]["rows"]
        path = [dict(mark(r["period_end_ns"],r["native_equity"]),active_exposure=0.) for r in values]
        fx = [dict(time_ns=0,available_at_ns=0,native_currency="USD",reporting_currency="EUR",rate=.9,
            max_age_ns=128*DAY,source_id="fx",revision="1")]
        prefix.append(EvidenceBundle.from_frames(meta,economic_path=path,fx=fx))
    options["training"] = QuantBTDiagnostics(InMemoryEvidenceSource(prefix)).prepare_returns(
        runs=tuple(b.manifest.key for b in prefix),plan=APFPlan(128*DAY,"EUR","USD","UTC_24x7",DAY))
    assert all(s["panel"]["status"]=="SUPPORTED_RETURN" for s in options["training"].to_dict()["series"])
    with pytest.raises(EvidenceError,match="reporting contracts differ"):
        execute(options)


def test_planner_calendar_block_is_enforced_before_research_math():
    options,full = fast_study()
    d = full[-1].record.data
    d["manifest"].pop("table_digest")
    d["manifest"]["clock"]["calendar"] = "OTHER_CALENDAR"
    changed = EvidenceBundle.from_frames(d["manifest"],**d["tables"])
    options["service"] = QuantBTDiagnostics(InMemoryEvidenceSource((*full[:2],changed)))
    with pytest.raises(EvidenceError,match="incompatible calendar"):
        execute(options)


def test_raw_bridge_record_cannot_preserve_positive_claim_after_observed_identity_changes():
    from quantbt.mode5.dossier.records import Record
    options,_ = fast_study()
    bound = bindings(currency="USD",risk_numeraire="USD",scope_id="c")
    valid = reconcile_execution(evidence(bindings=bound),evidence(bindings=bound),mode="recorded_fill_accounting",asof_ns=384*DAY).data
    assert valid["claims"]["financial_reconciliation"] is True
    valid["observed_bindings"]["alpha_code_digest"] = "f"*64
    options["execution_bridge"] = Record.of(valid)
    with pytest.raises(EvidenceError,match="binding differences"):
        execute(options)


def test_final_candidate_weight_cap_includes_existing_capital():
    options,_ = fast_study(funding="cash")
    d = options["baseline"].record.data
    d["constituents"][0]["allocated_capital"] = 12000.
    d["constituents"][1]["allocated_capital"] = 0.
    from dataclasses import asdict
    d["constituents"].append(dict(run_key=asdict(options["candidate"]),alpha_family_id="c",allocated_capital=4000.))
    options["baseline"] = PortfolioBaseline.from_dict(d)
    options["constituent_action"] = "incremental_weight_change"
    options["mandate"] = replace(options["mandate"],candidate_cap=.25)
    cell = execute(options).to_dict()["analysis"]["contribution"]["surface"][1]
    assert cell["status"]=="BLOCKED" and cell["reason"]=="FINAL_CANDIDATE_WEIGHT_CAP"


def test_terminal_bankruptcy_only_blocks_logs_not_solvent_simple_portfolio():
    candidate = np.full(384,.003)
    candidate[-1] = -1.
    options,_ = fast_study(candidate_returns=candidate)
    report = execute(options).to_dict()
    assert report["series"][-1]["panel"]["rows"][-1]["simple_net_return"] == -1.
    c = report["analysis"]["contribution"]["surface"][1]
    assert c["status"]=="APPROXIMATE_INDEPENDENT_SLEEVE_SCREEN"
    assert c["pnew"]["path"][-1]["unit_nav"]>0
    assert report["analysis"]["dependence"][0]["diagnostics"]["unconditional"]["pearson_log"]["value"] is None
