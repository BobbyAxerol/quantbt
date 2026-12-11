"""Actual-account capital control, with independent timing and cash controls."""

from dataclasses import replace

import pytest

from quantbt.alpha_portfolio._binding import bind_portfolio
from quantbt.alpha_portfolio._capital import CapitalIntent
from quantbt.alpha_portfolio._capital_session import CapitalSession
from quantbt.backends.financial_order_adapter import FinancialOrderContext
from quantbt.contracts._shared import ContractError
from quantbt.core.financial_replay import FinancialOperation

from tests.test_mac_p09_native_reference import (
    CANCEL_RECEIPT_AT, CHECKPOINT_AT, ENTRY_ID, ENTRY_RECEIPT_AT, FUNDING_RECEIPT_AT,
    SingleAlpha, assert_native_reference, request,
)
from tests.test_mac_p09_session import configuration


def _decide(session, frontier, *intents):
    return session.apply(intents, expected=frontier, expected_version=session.controller.view().version)


def _run(with_restore):
    spec, registry, market = configuration()
    bound = bind_portfolio(spec, registry, market)
    actor = SingleAlpha()
    effects = {}
    session = CapitalSession(bound)
    try:
        first = session.advance()
        assert first is not None
        resources = first.committed.resources
        assert (resources.available_count, resources.headroom_count, first.committed.nav_count) == (1000, 1000, 1000)
        assert _decide(session, first, CapitalIntent("grant-start", "grant", "trend", 102))[0].accepted_count == 102

        frontier = first
        while frontier is not None:
            at = frontier.account.received_at
            account = frontier.committed
            if at == ENTRY_RECEIPT_AT:
                assert account.positions == ((0, 3, 100., 0),)
                assert account.working_orders[0][0:5] == (ENTRY_ID, 1, 0, 1, False)
                assert session.controller.view().holds == {("trend", ENTRY_ID): 22}
                hold = session.controller.order_hold("trend", ENTRY_ID)
                assert (hold.committed, hold.working) == (66, 22)
                assert dict(account.resources.owner_margin) == {"trend": 60}
                refused, partial = _decide(
                    session, frontier, CapitalIntent("recall-aon", "recall", "trend", 50),
                    CapitalIntent("recall-partial", "recall", "trend", 50, allow_partial=True),
                )
                assert (refused.status, refused.accepted_count) == ("WAIT", 0)
                assert (partial.status, partial.accepted_count) == ("PARTIAL", 20)
                effects[at] = (refused, partial)
            if at == CHECKPOINT_AT:
                assert account.positions == ((0, 3, 100., 0),)
                assert account.working_orders == ()
                assert account.resources.pending_owner == ("trend",)
                assert account.balances[0] == 995
                assert frontier.account.observations.known_balance_count(0, 0, 0) == 996
                assert frontier.account.observations.known_balance_count(0, 0, 1) == 2
                wait, = _decide(session, frontier, CapitalIntent("late-cancel", "recall", "trend", 50))
                assert (wait.status, wait.reason) == ("WAIT", "PENDING_OWNER_RECEIPT")
                effects[at] = wait
                if with_restore:
                    packet = session.checkpoint(b"pending-capital")
                    session.close()
                    session, state = CapitalSession.restore(bound, packet)
                    assert state == b"pending-capital"
                    restored = session.pending
                    assert restored is not None
                    assert restored.committed == account
                    with pytest.raises(ContractError, match="STALE_DECISION"):
                        _decide(session, frontier, CapitalIntent("not-current", "recall", "trend", 50))
                    frontier = restored
            if at == CANCEL_RECEIPT_AT:
                assert not account.resources.pending_owner
                assert not session.controller.view().holds
                recall, = _decide(session, frontier, CapitalIntent("after-cancel", "recall", "trend", 20))
                assert recall.accepted_count == 20
                effects[at] = recall
                _decide(session, frontier, CapitalIntent("lock-increases", "lock", "trend"))
            if at == FUNDING_RECEIPT_AT:
                assert frontier.account.observations.known_balance_count(0, 0, 0) == 995
            context = FinancialOrderContext(frontier.account.observations, session.session.maximum_commands)
            actor.on_order_event(context)
            commands = context._finished_commands(None)
            budgets = ((ENTRY_ID, 22),) if any(command.command_id == ENTRY_ID for command in commands) else ()
            assert session.submit((("trend", commands),), expected=frontier, per_lot_budgets=budgets) == ()
            frontier = session.advance()

        output = session.finish()
        assert_native_reference(output, actor)
        view = session.controller.view(authoritative_root_count=1023)
        assert (view.treasury, dict(view.claims), view.root_residual_count) == (938, {"trend": 62}, 23)
        return effects, output.financial_audit_page("account.operations", 0)["rows"]
    finally:
        session.close()


def test_actual_order_holds_cancel_delay_funding_and_cold_restore():
    continuous, original = _run(False)
    restored, replayed = _run(True)
    assert continuous == restored
    for left, right in zip(original, replayed, strict=True):
        assert left == right


def test_actual_external_tape_principal_and_fees_use_native_receipt_clock():
    flow = (
        FinancialOperation(31, 301, "capital", (0, -1, 0, 100), 4, 4, fees=((0, 1, 9301),)),
        FinancialOperation(32, 302, "capital", (-1, 0, 0, 60), 16, 16, fees=((0, 1, 9302),)),
    )
    source = request()
    component = replace(source.financial, operations=flow, carry_bundle=replace(source.financial.carry_bundle, events=()))
    spec, registry, market = configuration(native=replace(source, financial=component))
    with pytest.raises(ContractError, match="UNSUPPORTED_INTENT_SOURCE"):
        bind_portfolio(spec, registry, market)
    bound = bind_portfolio(spec, registry, replace(market, capital_events=flow))
    with CapitalSession(bound) as session:
        cash_and_claims = {}
        while (frontier := session.advance()) is not None:
            at = frontier.account.received_at
            if at == 2:
                assert _decide(session, frontier, CapitalIntent("before-flow", "grant", "trend", 950))[0].accepted_count == 950
            view = session.controller.view(authoritative_root_count=frontier.committed.nav_count)
            cash_and_claims[at] = (frontier.committed.balances[0], view.treasury, view.root_residual_count)
            session.submit((), expected=frontier)
        result = session.finish()
    assert cash_and_claims[7] == (899, -50, -1)
    assert cash_and_claims[19] == (958, 10, -2)
    assert result.nav == pytest.approx(958.)
    flows = result.financial_audit_page("account.capital_flows", 0)["rows"]
    assert [(row["operation_id"], row["from"], row["to"], row["count"]) for row in flows] == [
        (31, 0, None, 100), (32, None, 0, 60),
    ]


def test_actual_order_budget_failure_never_ingests_order(monkeypatch):
    bound = bind_portfolio(*configuration())
    with CapitalSession(bound) as session:
        frontier = session.advance()
        assert frontier is not None
        _decide(session, frontier, CapitalIntent("only-five", "grant", "trend", 5))
        actor = SingleAlpha()
        context = FinancialOrderContext(frontier.account.observations, session.session.maximum_commands)
        actor.on_order_event(context)
        before = session.controller.view()
        commands = context._finished_commands(None)
        monkeypatch.setattr(session.session._owner, "submit_orders", lambda _: (_ for _ in ()).throw(ValueError("injected")))
        with pytest.raises(ValueError, match="injected"):
            session.submit((("trend", commands),), per_lot_budgets=((ENTRY_ID, 22),), expected=frontier)
        assert session.controller.view() == before and session.pending is frontier
        monkeypatch.undo()
        assert session.submit((("trend", commands),), per_lot_budgets=((ENTRY_ID, 22),), expected=frontier) == (ENTRY_ID,)
        while (frontier := session.advance()) is not None:
            session.submit((), expected=frontier)
        result = session.finish()
        assert ENTRY_ID not in result.native.order_execution.command_ids
