"""MAC-R02 factory ownership at native account construction and restore."""

from dataclasses import replace
import json

import pytest

from quantbt import QuantBTEndpoint
from quantbt.alpha_portfolio import CapitalIntent, StaticAllocation
from quantbt.alpha_portfolio import _runner, _session
from quantbt.alpha_portfolio._binding import bind_portfolio
from quantbt.contracts._shared import ContractError
from quantbt.core.financial_wfo import FinancialWfoPeriodV1
from tests.test_mac_p09_native_reference import SingleAlpha, _limit, assert_native_reference
from tests.test_mac_p09_session import configuration as single_configuration
from tests.test_mac_p11_joint import (
    A_ENTRY, A_OPEN, B_CLOSE, B_ENTRY, B_EXIT, B_OPEN, CLOCKS, DYNAMIC_CLOCKS, HOUR,
    ClockedAlpha, FundingAlpha, RecallPolicy, _inputs, _native_fills, dynamic_request, joint_request,
)


def _new_a(params=None):
    return ClockedAlpha(0, {A_OPEN: _limit(A_ENTRY, side=1, lots=2, price=100)})


def _new_b(params=None):
    return ClockedAlpha(1, {
        B_OPEN: replace(_limit(B_ENTRY, side=-1, lots=1, price=100), symbol=1),
        B_CLOSE: replace(_limit(B_EXIT, side=1, lots=1, price=90, reduce_only=True), symbol=1),
    })


def _static(params=None):
    return StaticAllocation({"a": "0.4", "b": "0.3"})


def _joint(create_a=_new_a, create_b=_new_b, create_policy=_static):
    spec, registry, market = _inputs(joint_request(), CLOCKS, create_a, create_b, create_policy)
    return QuantBTEndpoint.alpha_portfolio(registry=registry, market=market, spec=spec)


def _finish(run):
    while run.advance() is not None:
        pass
    return run.finish()


def _unexpected_account(*args, **kwargs):
    pytest.fail("invalid factory ownership opened or restored a native account")


def _assert_economics(result):
    assert result.nav == 1030
    assert [(row[0], row[4]) for row in _native_fills(result)] == [(B_ENTRY, -1), (A_ENTRY, 2), (B_EXIT, 1)]


def test_cached_strategy_pair_refused_on_second_public_backtest(monkeypatch):
    a, b = _new_a(), _new_b()
    endpoint = _joint(lambda _: a, lambda _: b)
    first_manifest = endpoint.validate()
    first = endpoint.backtest()
    _assert_economics(first)
    assert first.manifest == first_manifest == endpoint.validate()

    monkeypatch.setattr(_runner, "CapitalSession", _unexpected_account)
    with pytest.raises(ContractError, match="SHARED_STRATEGY_STATE: a"):
        endpoint.backtest()


class GrantOnce:
    def __init__(self):
        self.granted = False

    def on_capital_frontier(self, context):
        if self.granted:
            return ()
        self.granted = True
        return (CapitalIntent("a-open", "grant", "a", 400), CapitalIntent("b-open", "grant", "b", 300))


@pytest.mark.parametrize("make_policy", (GrantOnce, _static), ids=("callback", "static"))
def test_cached_policy_refused_while_another_run_owns_it(monkeypatch, make_policy):
    policy = make_policy()
    endpoint = _joint(create_policy=lambda _: policy)
    with endpoint.begin() as first:
        first.advance()
        with monkeypatch.context() as patch:
            patch.setattr(_runner, "CapitalSession", _unexpected_account)
            with pytest.raises(ContractError, match="SHARED_CAPITAL_POLICY_STATE"):
                endpoint.begin()
        _assert_economics(_finish(first))


def test_fresh_runs_overlap_and_failed_batch_does_not_claim_other_actor():
    endpoint = _joint()
    with endpoint.begin() as left, endpoint.begin() as right:
        assert left.advance().received_at == right.advance().received_at == B_OPEN
        first, second = _finish(left), _finish(right)
    _assert_economics(first)
    _assert_economics(second)
    assert first.manifest == second.manifest
    assert _native_fills(first) == _native_fills(second)

    cached_b = _new_b()
    _assert_economics(_joint(create_b=lambda _: cached_b).backtest())
    unclaimed_a = _new_a()
    failing = _joint(lambda _: unclaimed_a, lambda _: cached_b)
    with pytest.raises(ContractError, match="SHARED_STRATEGY_STATE: b"):
        failing.begin()
    _assert_economics(_joint(create_a=lambda _: unclaimed_a).backtest())


def test_cold_restore_refuses_cached_strategy_before_loading_account(monkeypatch):
    a = FundingAlpha(0)
    spec, registry, market = _inputs(
        dynamic_request(), DYNAMIC_CLOCKS, lambda _: a, lambda _: FundingAlpha(1), lambda _: RecallPolicy(),
    )
    endpoint = QuantBTEndpoint.alpha_portfolio(registry=registry, market=market, spec=spec)
    with endpoint.begin() as first:
        assert first.advance().received_at == 2
        checkpoint = first.checkpoint()
    before = json.loads(a.snapshot_state())
    monkeypatch.setattr(_runner.CapitalSession, "restore", _unexpected_account)
    with pytest.raises(ContractError, match="SHARED_STRATEGY_STATE: a"):
        endpoint.begin(checkpoint=checkpoint)
    assert json.loads(a.snapshot_state()) == before


@pytest.mark.parametrize("wfo_first", (False, True))
def test_wfo_and_public_run_share_actor_custody(monkeypatch, wfo_first):
    a = _new_a()
    endpoint = _joint(create_a=lambda _: a)
    period = FinancialWfoPeriodV1(
        opening_at_ns=0, closing_at_ns=24 * HOUR, interval_ns=HOUR, first_action_at_ns=HOUR,
    )

    def wfo():
        return endpoint._backtest_wfo((period,))

    first, second = (wfo, endpoint.backtest) if wfo_first else (endpoint.backtest, wfo)
    _assert_economics(first())
    monkeypatch.setattr(_runner, "CapitalSession", _unexpected_account)
    with pytest.raises(ContractError, match="SHARED_STRATEGY_STATE: a"):
        second()


def test_slotted_callbacks_require_a_weakref_slot(monkeypatch):
    class Slotted:
        __slots__ = ()

        def on_order_event(self, context):
            return ()

    class WeakSlotted(Slotted):
        __slots__ = ("__weakref__",)

    with monkeypatch.context() as patch:
        patch.setattr(_runner, "CapitalSession", _unexpected_account)
        with pytest.raises(ContractError, match="UNSUPPORTED_ACTOR_OWNERSHIP.*__weakref__"):
            _joint(lambda _: Slotted()).begin()
    viable = _joint(lambda _: WeakSlotted(), lambda _: WeakSlotted())
    assert viable.backtest().nav == viable.backtest().nav == 1000


def test_single_alpha_factory_reuse_refused_before_account_open(monkeypatch):
    actor = SingleAlpha()
    spec, registry, market = single_configuration(lambda _: actor)
    bound = bind_portfolio(spec, registry, market)
    assert_native_reference(_session.run_single_alpha(bound), actor)
    monkeypatch.setattr(_session, "AccountSession", _unexpected_account)
    with pytest.raises(ContractError, match="SHARED_STRATEGY_STATE: trend"):
        _session.run_single_alpha(bound)
