from copy import deepcopy
from dataclasses import asdict, replace
import json
import pickle

import numpy as np
import pytest

from quantbt.diagnostics.apf import APFMandate, InMemoryEvidenceSource, QuantBTDiagnostics
from quantbt.diagnostics.apf.errors import EvidenceError
from quantbt.diagnostics.apf.models import covariance, risk_components
from quantbt.diagnostics.apf.research_inputs import aligned
from quantbt.diagnostics.apf.research_metrics import path_metrics, value
from .fixtures import DAY, evidence, execute, study


def test_mixture_uses_simple_returns_and_existing_metric_authority():
    report = path_metrics([0.],[ (0,DAY)],"USD",365,.1)
    assert value(report,"account.total_return") == 0
    x = np.array([[.5,-.5]])
    assert (x@np.array([.5,.5])).item() == 0
    assert float(np.log1p(x).mean()) != 0
    loss = path_metrics([-1.5],[(0,DAY)],"USD",365,.1)
    assert value(loss,"drawdown.max_depth") == 1.5
    assert value(loss,"account.cagr_elapsed") is None
    assert loss["path"][-1]["unit_nav"] == -.5


def test_public_contribution_coherent_paths_attempts_and_train_only_weights():
    options,_ = study()
    result = execute(options)
    a = result.to_dict()["analysis"]
    assert a["support"]["joint_observations"] == 256
    assert a["support"]["temporal_blocks"] == 32
    assert a["allocator"]["fit"]["observations"] == 128
    assert a["allocator"]["fit"]["fit_available_at_ns"] == 128*DAY
    assert a["allocator"]["same_allocator_without_candidate"]["fit"]["observations"] == 128
    cells = a["contribution"]["surface"]
    assert len(a["contribution"]["attempt_ledger"]) == 2
    assert cells[0]["pnew"]["path"] == cells[0]["p0"]["path"]
    c = cells[1]
    assert c["execution_status"] == "REQUIRES_ACTUAL_JOINT_REPLAY"
    assert c["contrasts"]["new_minus_cash"]["intervals"]["status"] == "VALID"
    assert c["contrasts"]["new_minus_cash"]["deltas"]["mean_return"] > 0
    assert c["unobserved_fields"]["fee_savings"] == "AUTHORITATIVE_REPLAY_OR_LEDGER_REQUIRED"
    assert a["score_or_capital_mutation"] is False
    assert a["dependence"][0]["diagnostics"]["active_only"]["status"] == "AVAILABLE"
    assert "same_allocator_without_candidate" in a["allocator"]
    json.loads(result.to_json())
    assert "APF Research Dossier" in result.markdown()


def test_same_pool_new_future_values_cannot_change_prefix_fit_or_weights():
    options,full = study()
    first = execute(options).to_dict()["analysis"]
    original = full[-1].record.data
    later_returns = np.r_[.5*np.resize([-.012,.013,.003,-.002],128)+.004,np.full(256,-.01)]
    changed = evidence("c",later_returns)
    options["service"] = QuantBTDiagnostics(InMemoryEvidenceSource((*full[:2],changed)))
    second = execute(options).to_dict()["analysis"]
    assert first["allocator"]["fit"] == second["allocator"]["fit"]
    assert first["factor_replication"]["coefficients"] == second["factor_replication"]["coefficients"]
    assert first["allocator"]["evaluation"] != second["allocator"]["evaluation"]
    assert full[-1].record.data == original


def test_hindsight_full_snapshot_cannot_be_row_sliced_into_training():
    options,_ = study()
    options["training"] = options["service"].prepare_returns(runs=options["runs"],plan=options["plan"])
    with pytest.raises(EvidenceError,match="separately available prefix"):
        execute(options)


def test_cash_dilution_is_not_candidate_edge():
    options,_ = study(candidate_returns=np.zeros(384))
    c = execute(options).to_dict()["analysis"]["contribution"]["surface"][1]
    assert c["pnew"]["path"] == c["pcash"]["path"]
    assert c["contrasts"]["new_minus_cash"]["deltas"]["mean_return"] == 0
    assert c["contrasts"]["new_minus_cash"]["verdict"]["status"] == "NO_MATERIAL_GAIN_WITHIN_SCOPE"


def test_explicit_cost_and_cash_yield_no_double_sleeve_fees():
    options,_ = study(cost=.00001,cash=.0001)
    c = execute(options).to_dict()["analysis"]["contribution"]["surface"][1]
    assert c["extra_allocator_cost"] == .00001
    assert c["sleeve_fees"] == "ALREADY_NET_NOT_SUBTRACTED_AGAIN"
    assert c["capital_required"] == 20000


@pytest.mark.parametrize("funding",["cash","specific_sleeve","new_capital"])
def test_funding_constraints_are_explicit_not_hidden_leverage(funding):
    options,_ = study()
    m = options["mandate"]
    options["mandate"] = replace(m,funding_rule=funding,replacement=options["runs"][0] if funding=="specific_sleeve" else None)
    c = execute(options).to_dict()["analysis"]["contribution"]["surface"][1]
    if funding=="cash":
        assert c["status"] == "BLOCKED" and c["reason"] == "CASH_OR_RESERVE_CONSTRAINT"
    elif funding=="new_capital":
        assert c["capital_required"] == pytest.approx(20000/.9)
    else:
        assert c["effective_weights"]["candidate_book"] == pytest.approx([.4,.5,.1])


def test_joint_covariance_is_psd_signed_components_reconcile():
    x = np.tile([-.01,.01],32)
    c = covariance(np.column_stack((x,-x)),0)
    components = risk_components(c["matrix"],[1.,.5])
    assert components["variance_components"][1] < 0
    assert sum(components["volatility_components"]) == pytest.approx(components["volatility"])
    assert components["variance"] == pytest.approx(np.var(x,ddof=1)/4)
    with pytest.raises(EvidenceError,match="PSD"):
        risk_components([[1,2],[2,1]],[.5,.5])


def test_gap_blocks_complete_contribution_inference_and_row_number_lags():
    options,full = study()
    d = full[-1].record.data
    d["manifest"].pop("table_digest")
    d["tables"]["economic_path"][200]["status"] = "STALE"
    from quantbt.diagnostics.apf import EvidenceBundle
    changed = EvidenceBundle.from_frames(d["manifest"],**d["tables"])
    options["service"] = QuantBTDiagnostics(InMemoryEvidenceSource((*full[:2],changed)))
    r = execute(options).to_dict()["analysis"]
    assert r["contribution"]["status"] == "BLOCKED"
    assert r["support"]["complete_calendar"] is False
    assert r["dependence"][0]["diagnostics"]["lags"]["status"] == "BLOCKED"


def test_report_is_immutable_and_export_tables_reconcile(tmp_path):
    options,_ = study()
    r = execute(options)
    for copied in (deepcopy(r),pickle.loads(pickle.dumps(r))):
        assert copied.identity == r.identity
        detached = copied.to_dict()
        detached["analysis"]["contribution"]["surface"].clear()
        assert copied.identity == r.identity
    target = tmp_path/"report"
    r.export(target,include_tables=True)
    import pyarrow.parquet as pq
    table = pq.read_table(target/"marginal_allocation_surface.parquet").to_pylist()
    assert len(table)==4
    cash_row = next(row for row in table if row["size"]==.1 and row["comparison"]=="new_minus_cash")
    assert cash_row["mean_return"] == r.to_dict()["analysis"]["contribution"]["surface"][-1]["contrasts"]["new_minus_cash"]["deltas"]["mean_return"]
    public = r.to_dict(public=True)
    assert "analysis" in public and "candidate" not in public["analysis"]
    assert "alpha_code_digest" not in r.to_json(public=True)


def test_representative_view_artists_use_canonical_paths_without_recomputation():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    options,_ = study()
    r = execute(options)
    for theme in ("light","dark"):
        fig = r.plot(theme=theme,size=.1)
        expected = r.to_dict()["analysis"]["contribution"]["surface"][1]["pnew"]["path"]
        np.testing.assert_array_equal(fig.axes[0].lines[2].get_ydata(),[x["unit_nav"] for x in expected])
        np.testing.assert_array_equal(fig.axes[2].lines[2].get_ydata(),[x["drawdown"] for x in expected])
        fig.canvas.draw()
        assert len(set(fig.canvas.buffer_rgba().cast("B"))) > 20
        assert len(fig.axes[0].get_legend().get_texts())==3
        plt.close(fig)
        positioning = r.plot(theme=theme,view="positioning")
        expected_pair = r.to_dict()["analysis"]["dependence"][0]["diagnostics"]
        assert positioning.axes[0].patches[0].get_height() == expected_pair["unconditional"]["pearson_simple"]["value"]
        assert positioning.axes[1].get_ylabel()=="nats (unsigned)"
        positioning.canvas.draw()
        plt.close(positioning)
