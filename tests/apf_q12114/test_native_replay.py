"""Tiny actual public Rust runs, not mixture arithmetic or observed venue data."""
from dataclasses import asdict, replace

import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.package_execution import PackagePlan, PackageTrade
from quantbt.diagnostics.apf import capture_financial_execution, reconcile_execution
from quantbt.diagnostics.apf.execution_adapters import financial_execution_evidence
from tests.families_q12112.support import command, family_spec, opportunity, price, request, run, spot
from tests.families_q12112.funding_calendar import PrefixRatioPolicy, stat_pair
from tests.families_q12112.test_late_entitlement import replay_request
from .test_bridge import bindings


def bridge_evidence(witness, mode):
    return financial_execution_evidence(witness,bindings=bindings(),mode=mode,
        source_revisions=[dict(source_id="native",revision="q12112-v2",kind="valuation",depends_on=[],independent=True)],
        artifact_refs=["exact-q12112-native-candidate002","generic-public-policy-pilot"],
        currency_names=tuple(str(i) for i in range(len(witness.request.currencies))))


def capture_family(value, strategy=None):
    endpoint = QuantBTEndpoint.portfolio(financial_family=family_spec(value),input_mode="strategy" if strategy else "orders",
        backend="rust",accounting_backend="native_currency_v1",report_level=value.retention)
    return capture_financial_execution(endpoint,value,strategy=strategy)


def test_actual_shared_liquidity_and_equal_total_capital_differ_from_independent_sleeves():
    def packet(count,cash):
        plans = tuple(PackagePlan(package_id=i+1,profile_revision=1,account=0,starts_at=2,deadline_at=90,
            policy="concurrent",nodes=(PackageTrade(node_id=1,command=command(i,0,1,10000,price=2)),)) for i in range(count))
        return request(plans,(spot(0,1,0),),(opportunity(0,0,1,5,2,10000),),cash=cash,currencies=2)
    captured = capture_family(packet(2,1_000_000))
    joint = captured.result
    left,right = run(packet(1,500_000)),run(packet(1,500_000))
    assert joint.native.order_execution.original_fill_count == 1
    assert left.native.order_execution.original_fill_count+right.native.order_execution.original_fill_count == 2
    assert joint.nav == pytest.approx(9900.)
    assert left.nav+right.nav == pytest.approx(9800.)
    one = bridge_evidence(captured,"observed_intent_execution")
    report = reconcile_execution(one,one,mode="observed_intent_execution",asof_ns=100).data
    assert report["claims"]["simulator_fill_generation_verified"] is False
    assert report["observed_events_retained"] > 1


def test_changed_capital_requires_fresh_reactive_policy_not_static_commands():
    class CashBudgetPolicy(PrefixRatioPolicy):
        def on_order_event(self,context):
            available = context.known_balance_count(0,0)
            if available is not None and available < 5000:
                self.decisions.append((context.received_at,"cash_reserve_guard",available))
                return
            super().on_order_event(context)
    value = stat_pair()
    a,b = CashBudgetPolicy(),CashBudgetPolicy()
    captured = capture_family(value,strategy=a)
    rich = captured.result
    poor_request = replace(value,opening_balances=((0,0,(100,0,0,0,0,0,0)),))
    poor = run(poor_request,strategy=b)
    assert rich.native.order_execution.original_fill_count == 2
    assert poor.native.order_execution.original_fill_count == 0
    assert len(a.commands)==2 and len(b.commands)==0
    observed = bridge_evidence(captured,"policy_replay")
    assert observed.record.data["kind"] == "policy_replay"
    assert rich.metadata["callback_invocations"] > 0


def test_recorded_fill_accounting_preserves_historical_funding_and_future_prefix():
    value = replay_request()
    endpoint = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1",report_level="audit")
    captured = capture_financial_execution(endpoint,value)
    actual = captured.result
    assert actual.nav == pytest.approx(1000.2)
    assert actual.native.position_lots.tolist()==[0]
    evidence = bridge_evidence(captured,"recorded_fill_accounting")
    assert evidence.record.data["events"][-1]["nav"] == pytest.approx(1000.2)
    report = reconcile_execution(evidence,evidence,mode="recorded_fill_accounting",asof_ns=value.as_of).data
    assert report["claims"]["financial_reconciliation"] is False  # terminal NAV alone is not a complete accounting ledger
    assert report["claims"]["policy_rerun_question"] is False


def test_actual_fresh_policy_prefix_is_unchanged_by_unseen_future_vintage():
    a,b = PrefixRatioPolicy(future_ratio=-1),PrefixRatioPolicy(future_ratio=-99)
    value = replace(stat_pair(),as_of=20)
    left,right = run(value,strategy=a),run(value,strategy=b)
    assert a.commands == b.commands
    assert a.decisions == b.decisions
    assert left.nav == right.nav
    assert left.native.position_lots.tolist() == right.native.position_lots.tolist()


def test_later_native_nav_cannot_be_backdated_with_an_unrelated_request():
    from quantbt.diagnostics.apf import FinancialExecutionWitness
    value = replay_request()
    endpoint = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1",report_level="audit")
    captured = capture_financial_execution(endpoint,value)
    earlier = replace(value,as_of=20)
    assert earlier.as_of < captured.request.as_of
    result = bridge_evidence(captured,"recorded_fill_accounting").record.data
    assert result["events"][-1]["economic_at_ns"]==value.as_of
    assert result["events"][-1]["nav"]==pytest.approx(1000.2)
    with pytest.raises(TypeError):
        FinancialExecutionWitness()
    with pytest.raises(TypeError):
        financial_execution_evidence(captured.result,earlier,bindings=bindings(),mode="recorded_fill_accounting",
            source_revisions=[],artifact_refs=[],currency_names=("0",))
