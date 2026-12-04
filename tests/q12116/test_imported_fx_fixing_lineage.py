"""A detached owner preserves the causal quote for carried positions."""
from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryEvent
from quantbt.core.financial_action_fx import FX_KEY
from quantbt.core.financial_replay import FinancialPrice
from quantbt.core.financial_stream_binding import FinancialInputClockV2

from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance
from .test_physical_action_imported_receipts import _first_owner, _imported_requests, _values
from .test_physical_action_receipts import _actions
from .test_physical_imported_root_restore import _restore


def _requests(cross):
    prior, terminal, plan = _imported_requests(35, cross=cross)
    original = prior.financial
    alpha, beta = original.operations
    observation = CarryEvent(603, "fx", (1, 100), 2, 2, 603, 0, reference="2", revision=2)
    prior = replace(prior, financial=replace(
        original, operations=(replace(alpha, payload=(0, 0, 2)), beta),
        carry_bundle=replace(original.carry_bundle, events=(observation,)),
    ))

    component = terminal.financial
    bundle = component.order_bundle
    alpha_exit, beta_exit = bundle.recorded_reports
    first = replace(alpha_exit.operation, correlation_id=0)
    last = replace(first, operation_id=53, source_event_id=53, price="90",
                   economic_at=12, available_at=12, fees=((1, 1, 705),))
    alpha_fx, beta_fx = component.operations
    alpha_fx = replace(alpha_fx, payload=(0, 1, 0, -97))
    fx = (component.fx[0], FinancialPrice(2., 2, 2, revision=2, maximum_age_ns=100))
    risk = replace(bundle.initial_risk, frame=replace(bundle.initial_risk.frame, as_of=3, fx=fx))
    bundle = replace(bundle, started_at=3, scheduled_commands=bundle.scheduled_commands[1:],
                     recorded_reports=(beta_exit,), initial_risk=risk)
    component = replace(
        component, fx=fx, opening_positions=((0, 0, 2, 100., 0), (1, 0, -1, 100., 0)),
        order_bundle=bundle, operations=(first, last, alpha_fx, beta_fx),
        carry_bundle=replace(component.carry_bundle, events=tuple(
            replace(row, revision=row.revision + 1) for row in component.carry_bundle.events)),
    )
    terminal = replace(terminal, financial=component)
    root = replace(terminal, financial=replace(
        component, as_of=19, operations=(first, last),
        carry_bundle=replace(component.carry_bundle, events=()),
    ))
    return prior, root, terminal, plan


def _at_opening(request, opening):
    component = request.financial
    orders = component.order_bundle
    risk = replace(orders.initial_risk, frame=replace(orders.initial_risk.frame, as_of=opening))
    return replace(request, financial=replace(
        component, audit_plan=replace(component.audit_plan, opening_at=opening),
        order_bundle=replace(orders, started_at=opening, initial_risk=risk),
    ))


@pytest.mark.parametrize("cross", (False, True), ids=("isolated", "pooled-cross"))
@pytest.mark.parametrize("intermediate", (False, True), ids=("two-owners", "three-owners"))
def test_carried_raw_reductions_retain_prior_fx_observation_after_restore(cross, intermediate):
    prior, root, terminal, plan = _requests(cross)
    original = _first_owner(prior, plan).with_action_fx_basis((prior,))
    prefix = original.action_prefix_for_import()
    config = dict(execution_source="recorded_reports", outcome_plan=plan, imported_action_prefix=prefix)
    if intermediate:
        component = root.financial
        idle = replace(root, financial=replace(
            component, as_of=4, operations=(),
            order_bundle=replace(component.order_bundle, scheduled_commands=(), recorded_reports=()),
        ))
        with NativeFinancialStreamSessionV2(idle, **config) as owner:
            _advance(owner)
            middle = owner.result(finalize=True).with_action_fx_basis((idle,))
        config["imported_action_prefix"] = middle.action_prefix_for_import()
        root, terminal = (_at_opening(request, 4) for request in (root, terminal))
    with NativeFinancialStreamSessionV2(root, **config) as owner:
        _advance(owner)
        saved = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, saved, config) as owner:
        clocks = tuple(FinancialInputClockV2(operation_id=i, source_id=i, source_sequence=0) for i in (50, 51))
        owner.append(terminal, financial_clocks=clocks, expected_generation=0)
        _advance(owner)
        assert owner.continuation_work()["physical_suffix"].original_nonzero_fills == 2
        result = owner.result(finalize=True).with_action_fx_basis((root, terminal))
    actions = _actions(result)
    assert [row["reporting_net_count"] for row in actions.values()] == [90, -99]
    assert [row["completion"]["terminal_at_ns"] for row in actions.values()] == [29, 33]
    report = result.closed_outcomes()["closed_action"]
    assert _values(report) == [2, -9, 14, .5]
    balances = result.financial_audit_page("account.terminal_balances", 0)["rows"]
    assert [(row["available"], row["reserved"]) for row in balances] == [(390, 0), (0, 0), (201, 0), (0, 0)]
    fees = [row for row in report["source"]["fx_basis"]["fixings"] if row["kind"] == "CURRENT_FEE"]
    assert sorted((row["fixing_at_ns"], row["reporting_count"], row["quote_event_id"]) for row in fees) == [
        (8, 4, 603), (12, 2, 603), (12, 6, 603),
    ]
    original_source = original.metadata[FX_KEY]
    dispatch, = (row["dispatch_ordinal"] for row in original_source.clock_binding.clock.events()
                 if row["event_id"] == 603)
    scope = result.closed_outcomes(start_ns=21, end_ns=35)["closed_action"]
    assert _values(scope) == [2, -9, 14, .5]
    assert scope["contract"]["baseline_equity"] == 598
    scope_quotes = scope["source"]["scope_opening_fx_basis"]
    assert len(scope_quotes) == 2
    for row in [*fees, *scope_quotes]:
        assert row["quote_event_id"] == row["quote_source_id"] == 603
        assert row["quote_source_sequence"] == 0
        assert row["quote_dispatch_ordinal"] == dispatch
        assert row["quote_segment_identity"] == original_source.segment.identity
