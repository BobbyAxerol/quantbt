"""Synthetic cold account paths, never native executions or empirical outcomes."""
from copy import deepcopy
from dataclasses import asdict, replace
import pickle

import numpy as np
import pytest

from quantbt.diagnostics.apf import (APFJointReplayCase, APFJointReplayPlan, APFMandate,
    APFPlan, APFRecipe, EvidenceBundle, EvidenceError, InMemoryEvidenceSource,
    QuantBTDiagnostics)
from quantbt.mode5.diagnostics.identity import digest
from quantbt.viz.domain_views import build_domain_view
from tests.apf_q12113.fixtures import DAY, manifest, mark


def setup(*, changes=None, fx=False, draws=2):
    names = ("P0", "Pcash5", "Pnew5", "Pcash10", "Pnew10")
    bundles = []
    for i, name in enumerate(names):
        m = manifest(run=name, end=16*DAY, currency="USDT", evidence_role="retrospective")
        m["clock"]["frequency_ns"] = DAY
        m["scope"]["scope_id"] = name + "-actual-account"
        returns = np.full(16, i*.001)
        nav = 20_000*np.r_[1., np.cumprod(1+returns)]
        rows = [mark(j*DAY, float(v)) for j, v in enumerate(nav)]
        tables = dict(economic_path=rows)
        if fx:
            m["source_revisions"].append(dict(source_id="fx", revision="1", kind="fx",
                independent=True, depends_on=[]))
            tables["fx"] = [dict(time_ns=j*DAY, available_at_ns=j*DAY,
                native_currency="USDT", reporting_currency="USD", rate=1-j*.001,
                max_age_ns=0, source_id="fx", revision="1") for j in range(17)]
        if changes:
            changes(i, m, tables)
        bundles.append(EvidenceBundle.from_frames(m, **tables))
    cases = tuple(APFJointReplayCase(name, b.manifest.key, digest(b.manifest.record.data),
        str(i+1)*64, "a"*64, "b"*64, "c"*64, "synthetic-receipt:"+name)
        for i, (name, b) in enumerate(zip(names, bundles)))
    plan = APFJointReplayPlan("synthetic-cold-v1", names,
        (("insert5", "Pnew5", "Pcash5"), ("insert10", "Pnew10", "Pcash10"),
         ("replace10", "Preplace10", "P0")), (("Preplace10", "Pnew10"),),
        20_000., "USDT", "USDT", 16*DAY)
    options = dict(replays=cases, replay_plan=plan,
        plan=APFPlan(16*DAY, "USD" if fx else "USDT", "USDT", "UTC_24x7", DAY,
                     allowed_roles=("retrospective",)),
        recipe=APFRecipe(0, 16*DAY, "tiny-only", min_pair=2, block_size=2, min_blocks=2,
                         tail_mass=.5, min_tail_mass=1., draws=draws),
        mandate=APFMandate("diversifier", "proportional", 20_000., (0., .05, .1),
                          0., 0., .00005, .02, .002))
    return QuantBTDiagnostics(InMemoryEvidenceSource(tuple(bundles))), options


def test_literal_common_capital_contrasts_are_not_sleeve_mixes_or_double_costs():
    service, options = setup(draws=1024)
    result = service.compare_joint_replays(**options)
    data = result.record.data["joint_replay"]
    assert data["status"] == "SUPPLIED_JOINT_PATH_COMPARISON"
    assert data["unique_replays"] == 5 and data["family_size"] == 9
    assert [r["deltas"]["mean_return"] for r in data["contrasts"]] == pytest.approx([.001, .001, .004])
    assert data["contrasts"][2]["resolved_left"] == "Pnew10"
    ci = data["contrasts"][0]["intervals"]
    assert ci["status"] == "VALID" and ci["intervals"]["mean_return"] == pytest.approx([.001, .001])
    assert ci["family_size"] == 9 and not ci["independent_column_resampling"]
    assert ci["expected_tail_draws"] == pytest.approx(1024*.05/18)
    assert not data["execution_verified"] and not data["automatic_execution"]
    assert service.work["financial_replays"] == 0
    assert result.record.data["joint_replay"]["summaries"]["P0"]["metrics"]["period.sharpe"]["value"] is None
    summary = data["summaries"]["P0"]
    assert summary["metrics"]["account.final_equity"]["unit"] == "unit_NAV[USDT]"
    assert summary["metrics"]["account.final_equity"]["value"] == 1
    assert summary["physical_marks"][-1]["physical_equity"] == 20_000


def test_insufficient_mc_resolution_is_not_a_positive_verdict():
    service, options = setup()
    data = service.compare_joint_replays(**options).record.data["joint_replay"]
    assert all(r["verdict"]["status"] == "INCONCLUSIVE" for r in data["contrasts"])
    assert all(r["intervals"]["reason"] == "MONTE_CARLO_TAIL_RESOLUTION_INSUFFICIENT" for r in data["contrasts"])


@pytest.mark.parametrize("field", ("opening_state_digest", "market_snapshot_digest", "coordinator_digest"))
def test_different_shared_contract_identity_rejects(field):
    service, options = setup()
    cases = options["replays"]
    options["replays"] = (replace(cases[0], **{field: "f"*64}), *cases[1:])
    with pytest.raises(EvidenceError, match="same opening"):
        service.compare_joint_replays(**options)


@pytest.mark.parametrize("change", ("roster", "run", "request", "manifest", "mandate", "risk", "role", "registration"))
def test_no_identity_or_role_promotion(change):
    service, options = setup()
    cases = options["replays"]
    if change == "roster":
        options["replays"] = cases[::-1]
    elif change == "run":
        options["replays"] = (replace(cases[0], run=cases[1].run), *cases[1:])
    elif change == "request":
        options["replays"] = (replace(cases[0], request_digest=cases[1].request_digest), *cases[1:])
    elif change == "manifest":
        options["replays"] = (replace(cases[0], manifest_digest="f"*64), *cases[1:])
    elif change == "mandate":
        options["mandate"] = replace(options["mandate"], initial_capital=40_000.)
    elif change == "risk":
        options["plan"] = replace(options["plan"], risk_numeraire="USD")
    elif change == "role":
        options["replay_plan"] = replace(options["replay_plan"], evidence_role="strict_OOS", registered_at_ns=0)
    else:
        options["replay_plan"] = replace(options["replay_plan"], registered_at_ns=17*DAY)
    with pytest.raises(EvidenceError):
        service.compare_joint_replays(**options)


@pytest.mark.parametrize("change", ("capital", "scope", "valuation", "native", "fee", "funding", "gap", "stale"))
def test_invalid_or_inequivalent_accounts_never_become_contribution(change):
    def mutate(i, m, tables):
        if i != 2:
            return
        if change == "capital":
            tables["economic_path"][0]["equity"] = 40_000.
        elif change == "scope":
            m["scope"]["kind"] = "SLEEVE"
        elif change == "valuation":
            m["economics"]["valuation_basis"] = "MARGIN_ONLY"
        elif change == "native":
            m["economics"]["native_currency"] = "USD"
        elif change in {"fee", "funding"}:
            m["economics"][change + "_profile"] = "different"
        elif change == "gap":
            del tables["economic_path"][8]
        else:
            tables["economic_path"][8]["status"] = "STALE"
    service, options = setup(changes=mutate)
    if change in {"gap", "stale"}:
        data = service.compare_joint_replays(**options).record.data["joint_replay"]
        assert data["status"] == "BLOCKED" and data["contrasts"] == []
        assert data["blockers"][0]["case"] == "Pnew5"
    else:
        with pytest.raises(EvidenceError):
            service.compare_joint_replays(**options)


def test_display_fx_changes_returns_not_native_capital_or_risk_identity():
    service, options = setup(fx=True)
    result = service.compare_joint_replays(**options)
    data = result.record.data["joint_replay"]
    assert data["reporting_currency"] == "USD" and data["capital_currency"] == data["risk_numeraire"] == "USDT"
    assert data["status"] == "SUPPLIED_JOINT_PATH_COMPARISON"
    row = result.record.data["series"][0]["panel"]["rows"][-1]
    assert row["native_equity"] == 20_000.
    assert row["physical_equity"] == pytest.approx(19_680.)
    assert data["summaries"]["P0"]["metrics"]["account.total_return"]["value"] == pytest.approx(-.016)


@pytest.mark.parametrize("change", ("missing", "stale", "future", "revision"))
def test_fx_defects_block_without_peg_or_future_backfill(change):
    def mutate(i, m, tables):
        if i != 2:
            return
        if change in {"missing", "stale"}:
            del tables["fx"][8]
        elif change == "future":
            tables["fx"][8]["available_at_ns"] += 1
        else:
            m["source_revisions"][-1]["revision"] = "2"
    service, options = setup(fx=True, changes=mutate)
    if change == "revision":
        with pytest.raises(EvidenceError, match="revision"):
            service.compare_joint_replays(**options)
    else:
        data = service.compare_joint_replays(**options).record.data["joint_replay"]
        assert data["status"] == "BLOCKED" and not data["contrasts"]


@pytest.mark.parametrize("aliases", ((("P0", "Pnew10"),), (("a", "b"), ("b", "P0")),
                                   (("a", "P0"), ("a", "Pnew10")), (("a", "missing"),)))
def test_alias_chains_conflicts_and_missing_targets_reject(aliases):
    _, options = setup()
    with pytest.raises(EvidenceError):
        replace(options["replay_plan"], aliases=aliases)


@pytest.mark.parametrize("clone", (deepcopy, lambda x: pickle.loads(pickle.dumps(x))))
def test_detached_result_reporting_and_projection_share_facts(clone):
    service, options = setup()
    result = service.compare_joint_replays(**options)
    restored = clone(result)
    assert restored.identity == result.identity
    payload = restored.to_json()
    copy = restored.record.data
    copy["joint_replay"]["contrasts"][0]["deltas"]["mean_return"] = 99
    assert restored.to_json() == payload
    assert "not independently certified execution" in restored.markdown()
    public = restored.to_dict(public=True)["joint_replay"]
    assert "artifact_ref" not in repr(public) and "manifest_bindings" not in public
    view = build_domain_view(restored, preset="apf")
    panel = next(p for p in view.panels if p.key == "joint:mean_return")
    np.testing.assert_allclose(panel.series[0].y, [.001, .001, .004], atol=1e-14)
    assert service.work["financial_replays"] == 0


def test_copy_mutation_and_repeat_read_preserve_original_report():
    service, options = setup()
    first = service.compare_joint_replays(**options)
    old = first.to_json()
    changed = first.record.data
    changed["series"][0]["manifest"]["clock"]["available_at_ns"] += 1
    assert first.to_json() == old
    assert service.compare_joint_replays(**options).identity == first.identity
    assert service.work["cache_hits"] == 5


def test_unavailable_source_revision_cannot_mutate_an_earlier_joint_comparison():
    service, options = setup()
    first = service.compare_joint_replays(**options)
    runs = tuple(r.run for r in options["replays"])
    old = service.source.catalog(asof_ns=16*DAY).snapshot(runs)
    for suffix_equity in (1., 1_000_000.):
        data = old[0].record.data
        m = data["manifest"]
        m.pop("table_digest")
        m["key"]["revision"] = "future"
        m["supersedes"] = asdict(old[0].manifest.key)
        m["clock"]["available_at_ns"] = 17*DAY
        m["observation_status"] = "reconciled_revision"
        data["tables"]["economic_path"][-1]["equity"] = suffix_equity
        future = EvidenceBundle.from_frames(m, **data["tables"])
        fresh = QuantBTDiagnostics(InMemoryEvidenceSource((*old, future)))
        assert fresh.compare_joint_replays(**options).to_json() == first.to_json()


def test_boundary_drawdown_is_preserved_separately_from_endpoint_inference():
    from tests.apf_q12113.fixtures import flow

    def mutate(i, m, tables):
        m["economics"].update(flow_contract="EXPLICIT_EVENTS", flow_attestation=None)
        m["scope"]["members"] = ["wallet-a", "wallet-b"]
        m["source_revisions"].append(dict(source_id="flows", revision="1", kind="flow",
            independent=True, depends_on=[]))
        tables["cashflows"] = []
        if i == 2:
            for r in tables["economic_path"][1:]:
                r["equity"] = 30_000.
            tables["cashflows"] = [dict(flow(DAY//2, 1., 40_000., 40_000., kind="TRANSFER",
                source="wallet-a", target="wallet-b"), currency="USDT",
                legs=[dict(scope_id="wallet-a", amount=-1., link_id="internal"),
                      dict(scope_id="wallet-b", amount=1., link_id="internal")])]
    service, options = setup(changes=mutate)
    data = service.compare_joint_replays(**options).record.data["joint_replay"]
    summary = data["summaries"]["Pnew5"]
    assert summary["retained_marks"]["window_reset_max_drawdown"] == pytest.approx(.25)
    assert summary["metrics"]["drawdown.max_depth"]["value"] == 0.
    assert data["drawdown_inference_basis"] == "period_endpoints_v1"
    assert data["contrasts"][0]["intervals"]["drawdown_basis"] == "period_endpoints_v1"


def test_reducer_failure_status_blocks_inference_instead_of_disappearing(monkeypatch):
    from quantbt.diagnostics.apf import joint_replay
    service, options = setup()
    monkeypatch.setattr(joint_replay, "path_metrics", lambda *args:
        dict(status="NUMERIC_OVERFLOW", metrics={}, path=[]))
    data = service.compare_joint_replays(**options).record.data["joint_replay"]
    assert data["status"] == "BLOCKED" and not data["contrasts"]
    assert all(r["reason"] == "JOINT_PATH_REDUCER_UNAVAILABLE" for r in data["blockers"])
    assert data["summaries"]["P0"]["status"] == "NUMERIC_OVERFLOW"


def test_external_funding_is_not_a_same_capital_experiment():
    from tests.apf_q12113.fixtures import flow
    def mutate(i, m, tables):
        m["economics"].update(flow_contract="EXPLICIT_EVENTS", flow_attestation=None)
        m["source_revisions"].append(dict(source_id="flows", revision="1", kind="flow",
            independent=True, depends_on=[]))
        tables["cashflows"] = [] if i != 2 else [dict(flow(DAY//2, 20_000., 20_000., 40_000.,
            target=m["scope"]["scope_id"]), currency="USDT")]
    service, options = setup(changes=mutate)
    with pytest.raises(EvidenceError, match="external capital"):
        service.compare_joint_replays(**options)


def test_offsetting_external_flows_cannot_hide_in_a_zero_period_net_flow():
    from tests.apf_q12113.fixtures import flow
    def mutate(i, m, tables):
        m["economics"].update(flow_contract="EXPLICIT_EVENTS", flow_attestation=None)
        m["source_revisions"].append(dict(source_id="flows", revision="1", kind="flow",
            independent=True, depends_on=[]))
        tables["cashflows"] = []
        if i == 2:
            scope = m["scope"]["scope_id"]
            tables["cashflows"] = [dict(flow(DAY//3, 20_000., 20_000., 40_000.,
                target=scope), currency="USDT"),
                dict(flow(2*DAY//3, 20_000., 40_000., 20_000., kind="WITHDRAWAL",
                    source=scope, target="investor"), currency="USDT", flow_id="f2")]
    service, options = setup(changes=mutate)
    with pytest.raises(EvidenceError, match="external capital"):
        service.compare_joint_replays(**options)


def test_retained_historical_peak_fields_are_not_relabeled_window_reset():
    def mutate(i, m, tables):
        if i == 2:
            tables["economic_path"][1]["equity"] = 40_000.
            for r in tables["economic_path"][2:]:
                r["equity"] = 30_000.
    service, options = setup(changes=mutate)
    options["recipe"] = replace(options["recipe"], evaluation_start_ns=4*DAY)
    marks = service.compare_joint_replays(**options).record.data["joint_replay"]["summaries"]["Pnew5"]["retained_marks"]
    assert marks["unit_path"][0]["investment_drawdown"] == pytest.approx(.25)
    assert marks["window_reset_max_drawdown"] == 0.
    assert marks["path_basis"] == "ORIGINAL_FULL_RUN_UNIT_NAV_AND_PEAK_FIELDS_WITHIN_WINDOW"
    assert marks["drawdown_basis"].startswith("WINDOW_RESET")
