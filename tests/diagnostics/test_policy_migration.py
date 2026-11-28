from dataclasses import replace

import pytest

from quantbt.diagnostics import AccessPolicy, bind_regime_evidence_source
from quantbt.diagnostics.apf.errors import EvidenceError
from quantbt.diagnostics.decisions.migration import SCHEMA
from quantbt.diagnostics.decisions.report import ResearchDecisionReport
from quantbt.mode5.dossier.evidence import EvidenceCatalog, Source
from quantbt.mode5.dossier.records import Record
from quantbt.optimization.meta_selection.config import normalize_meta_config
from quantbt.optimization.meta_selection.regime_gate import Mode4EfficiencyGateV1
from quantbt.walkforward import WalkForwardConfig


def control(*, failed=False):
    plan = dict(origin="o1", deployment="development-control", account="account-1", scope="one-instrument",
        currency="USD", mode="MODE4", route="order_commands", authority="REACTIVE_POLICY", rule="WAIT_FLAT",
        incumbent="base", challenger="new", regime="EFFICIENT", published_ns=-2, regime_known_ns=2,
        decision_ns=3, fit_ready_ns=6, earliest_activation_ns=7, end_ns=18, materiality=.5)

    def row(clock, *, position=0, orders=(), obligations=(), fills=(), status="WAIT", active="base"):
        return dict(time_ns=clock, available_ns=clock, active=active, position=position, orders=list(orders),
                    obligations=list(obligations), fills=list(fills), status=status, source=f"witness-{clock}",
                    replan_ref=None)

    rows = [
        row(3, position=2, orders=("entry",), obligations=("loan",)),
        row(7, position=1, orders=("exit",), obligations=("loan",), fills=("partial",)),
        row(9, obligations=("loan",), fills=("final-exit",)),
        row(12, status="FAILED", obligations=("loan",)) if failed else row(12, status="ACTIVATED", active="new"),
    ]
    return dict(schema=SCHEMA, plan=plan, observations=rows,
        cost=dict(basis="INCREMENTAL_ONLY", benefit_floor=2., amount=3., available_ns=3, source="fixed switching estimate"),
        outcome=dict(account="account-1", terminal_ns=18, terminal_net=-5 if failed else 1,
                     source="full-horizon retained account", status="COMPLETE"))


def query(tmp_path, data):
    content = Record.of(data)
    path = tmp_path / "migration.json"
    path.write_text(content.payload)
    witness = bind_regime_evidence_source(content.identity, role="synthetic", start_ns=0, end_ns=18, ready_ns=20)
    access = AccessPolicy("migration-control", ("synthetic",), (witness.manifest_id,), 20, "diagnostic")
    catalog = EvidenceCatalog((Source("trace", str(path), content.identity, path.stat().st_size, witness),), access)
    return dict(catalog=catalog, evidence_ref=catalog.ref("trace"), access=access)


@pytest.mark.parametrize("failed", [False, True])
def test_wait_flat_keeps_order_fill_and_debt_or_terminal_failure(tmp_path, failed):
    out = ResearchDecisionReport.review_migration(**query(tmp_path, control(failed=failed))).data
    assert [row["blocker"] for row in out["observations"][1:3]] == ["POSITION_ORDER_OR_DEBT_OPEN"] * 2
    assert [fill for row in out["observations"] for fill in row["fills"]] == ["partial", "final-exit"]
    assert out["outcome"]["terminal_net"] == (-5 if failed else 1)
    assert out["outcome"]["terminal_ns"] == 18
    assert out["activation_ns"] == (None if failed else 12)
    assert out["delay_ns"] == (None if failed else 5)
    assert out["disposition"] == ("FAILED_ACTIVATION" if failed else "ACTIVATED")
    assert out["cost_decision"]["status"] == "KEEP_INCUMBENT"
    assert out["cost_decision"]["benefit_after_cost"] == -1
    assert out["policy_value"] is None


def test_cost_already_in_net_and_source_route_claim_limit(tmp_path):
    data = control()
    data["plan"].update(authority="FIXED_INTENT", route="intrabar")
    data["cost"].update(basis="EMBEDDED_IN_NET", amount=0)
    out = ResearchDecisionReport.review_migration(**query(tmp_path, data)).data
    assert out["execution_scope"] == "FIXED_INTENT_ONLY"
    assert out["cost_decision"]["benefit_after_cost"] == 2
    assert out["cost_decision"]["status"] == "CANDIDATE_READY"
    data["cost"]["amount"] = 1
    with pytest.raises(EvidenceError, match="once"):
        ResearchDecisionReport.review_migration(**query(tmp_path, data))


@pytest.mark.parametrize(("change", "error"), [
    ({"obligations": ["debt"]}, "live obligations"),
    ({"orders": ["pending"]}, "live obligations"),
    ({"available_ns": 13}, "live obligations"),
    ({"fills": ["partial"]}, "duplicate fill"),
])
def test_activation_can_only_use_current_linked_evidence(tmp_path, change, error):
    data = control()
    data["observations"][-1].update(change)
    with pytest.raises(EvidenceError, match=error):
        ResearchDecisionReport.review_migration(**query(tmp_path, data))


def test_replan_and_existing_default_preserve_distinct_owner_contracts(tmp_path):
    data = control()
    data["plan"]["rule"] = "REPLAN"
    data["observations"][-1]["obligations"] = ["loan"]
    with pytest.raises(EvidenceError, match="live obligations"):
        ResearchDecisionReport.review_migration(**query(tmp_path, data))
    data["observations"][-1]["replan_ref"] = "native-contract:preserve-loan"
    thesis = query(tmp_path, data)
    assert ResearchDecisionReport.review_migration(**thesis).data["observations"][-1]["obligations"] == ["loan"]
    with pytest.raises(PermissionError, match="future or immature"):
        ResearchDecisionReport.review_migration(**dict(thesis, access=replace(thesis["access"], cutoff_ns=19)))
    for mode in ("mode_4_is_only_robust", "mode_5_full_robust"):
        config = WalkForwardConfig(target_mode="intrabar", optimization_mode=mode)
        assert config.target_mode == "intrabar" and config.meta_selection is None
        assert config.mode5_calibration is None
    assert normalize_meta_config(dict(mode="off")) is None
    gate = Mode4EfficiencyGateV1("a" * 64)
    with pytest.raises(ValueError, match="RI_REGIME_POLICY_UNSUPPORTED"):
        gate.validate_route(WalkForwardConfig(target_mode="intrabar"), timeframe="1D")
