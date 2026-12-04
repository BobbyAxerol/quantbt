"""Reconcile multi-owner transfer fees using the original native FX clocks."""
from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryEvent
from quantbt.core.financial_replay import FinancialCurrency, FinancialOperation, FinancialPrice
from quantbt.core.financial_stream_binding import FinancialInputClockV2
from quantbt.core.risk import CollateralSchedule, CollateralTier

from .test_imported_action_transfer_receipts import _requests
from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance
from .test_physical_action_imported_receipts import _first_owner, _values
from .test_physical_action_receipts import _actions
from .test_physical_imported_root_restore import _restore


def _currency_scope(request, opening, foreign_fx, foreign_balances, events):
    data = request.financial
    bundle = data.order_bundle
    risk = bundle.initial_risk
    fx = (*data.fx, foreign_fx)
    collateral = CollateralSchedule(1, (CollateralTier(None, 1.),))
    risk = replace(risk, frame=replace(risk.frame, as_of=opening, fx=fx), profiles=tuple(
        replace(profile, collateral=(*profile.collateral, collateral)) for profile in risk.profiles))
    bundle = replace(bundle, started_at=opening, initial_risk=risk)
    balances = []
    for (account, _, counts), (available, receivable) in zip(data.opening_balances, foreign_balances, strict=True):
        balances.append((account, 0, (*counts[:5], 0, counts[6])))
        balances.append((account, 1, (available, 0, 0, 0, 0, receivable, 0)))
    return replace(request, financial=replace(
        data, fx=fx, order_bundle=bundle, currencies=(*data.currencies, FinancialCurrency("1")),
        opening_balances=tuple(balances), audit_plan=replace(data.audit_plan, opening_at=opening),
        carry_bundle=replace(data.carry_bundle, events=events),
    ))


def _with_inputs(request, **changes):
    return replace(request, financial=replace(request.financial, **changes))


def _foreign_requests(cross):
    prior, template, plan = _requests(cross)
    open_a, open_b, pending = prior.financial.operations
    settle, returned = template.financial.operations
    first_quote = CarryEvent(790, "fx", (1, 100), 20, 20, 790, 0, reference="3", revision=2)
    second_quote = CarryEvent(791, "fx", (1, 100), 24, 24, 791, 0, reference="4", revision=3)
    third_quote = CarryEvent(792, "fx", (1, 100), 33, 33, 792, 0, reference="5", revision=4)
    prior = _currency_scope(prior, 0, FinancialPrice(2., 0, 0, revision=1, maximum_age_ns=100),
                            ((100, 0), (100, 0)), (first_quote,))
    prior = _with_inputs(prior, operations=(open_a, open_b, replace(
        pending, payload=(7, 0, 1, 1, 30), fees=((1, 1, 810),))))

    data = template.financial
    carried = data.opening_transfer_claims[0]
    quote_cash = ((0, 0, (108, 0, 0, 0, 0, 0, 0)), (1, 0, (92, 0, 0, 0, 0, 0, 0)))
    middle = _with_inputs(template, as_of=28, opening_balances=quote_cash,
        opening_transfer_claims=(replace(carried, currency=1),),
        operations=(replace(settle, fees=((1, 2, 811),)),))
    middle = _currency_scope(middle, 21, FinancialPrice(3., 20, 20, revision=2, maximum_age_ns=100),
                             ((69, 30), (100, 0)), (second_quote,))

    returned = replace(returned, economic_at=30, available_at=30, fees=((0, 3, 812),))
    root = _with_inputs(template, as_of=30, opening_balances=quote_cash,
        opening_transfer_claims=(replace(carried, currency=1, count=20),), operations=(returned,))
    root = _currency_scope(root, 28, FinancialPrice(4., 24, 24, revision=3, maximum_age_ns=100),
                           ((67, 20), (110, 0)), ())
    conversions = tuple(FinancialOperation(i, i, "spot_fill", (account, 1, 0, -amount), at, at,
                        price="5", fees=((0, 1, 820 + account),), definition_revision=1)
                        for i, account, amount, at in ((801, 0, 87, 34), (802, 1, 110, 35)))
    terminal = _with_inputs(root, as_of=45, operations=(returned, *conversions),
                           carry_bundle=replace(root.financial.carry_bundle, events=(third_quote,)))
    return prior, middle, root, terminal, plan


@pytest.mark.parametrize("cross", (False, True), ids=("isolated", "pooled-cross"))
def test_transfer_fees_survive_two_import_boundaries_and_account_restore(cross):
    prior, middle, root, terminal, plan = _foreign_requests(cross)
    original = _first_owner(prior, plan).with_action_fx_basis((prior,))
    config = dict(execution_source="recorded_reports", outcome_plan=plan,
                  imported_action_prefix=original.action_prefix_for_import())
    with NativeFinancialStreamSessionV2(middle, **config) as owner:
        assert _advance(owner) == [28]
        interim = owner.result(finalize=True).with_action_fx_basis((middle,))
    assert _values(interim.closed_outcomes()["closed_action"]) == [0, 0, 0, None]
    config["imported_action_prefix"] = interim.action_prefix_for_import()
    with NativeFinancialStreamSessionV2(root, **config) as owner:
        assert _advance(owner) == []
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, packet, config) as owner:
        clocks = tuple(FinancialInputClockV2(operation_id=i, source_id=i, source_sequence=0) for i in (801, 802))
        owner.append(terminal, financial_clocks=clocks, expected_generation=0)
        assert _advance(owner) == [36, 40, 41]
        assert owner.continuation_work()["physical_suffix"].original_nonzero_fills == 2
        result = owner.result(finalize=True).with_action_fx_basis((root, terminal))

    actions = tuple(_actions(result).values())
    assert [row["completion"]["terminal_at_ns"] for row in actions] == [40, 41]
    assert [row["reporting_net_count"] for row in actions] == [269, 311]
    assert [row["native_capital_counts"] for row in actions] == [{0: 0, 1: -10}, {0: 0, 1: 10}]
    assert [row["native_fee_counts"] for row in actions] == [{0: 6, 1: 3}, {0: 4, 1: 0}]
    group = result.closed_outcomes()["closed_action"]
    assert _values(group) == [2, 580, 18, 1.]
    fixings = group["source"]["fx_basis"]["fixings"]
    selected = {row["operation_id"]: row for row in fixings if row["kind"] == "CURRENT_FEE"}
    assert (selected[701]["fixing_at_ns"], selected[701]["reporting_count"]) == (15, 2)
    assert (selected[702]["fixing_at_ns"], selected[702]["reporting_count"], selected[702]["quote_event_id"]) == (22, 6, 790)
    settlement, = (row for row in fixings if row["kind"] == "CURRENT_EXTERNAL_CAPITAL")
    assert (settlement["operation_id"], settlement["reporting_count"], settlement["quote_event_id"]) == (702, 30, 790)
    scope = result.closed_outcomes(start_ns=29, end_ns=45)["closed_action"]
    assert _values(scope) == [2, 580, 18, 1.]
    assert scope["source"]["scope_opening_available_count"] == 908
    balances = result.financial_audit_page("account.terminal_balances", 0)["rows"]
    assert [(row["available"], row["receivable"]) for row in balances] == [(539, 0), (0, 0), (641, 0), (0, 0)]
    risk = result.native.risk_summary()["actual"]
    assert [row["eligible_collateral"] for row in risk["units"]] == [539, 641]
    if cross:
        assert risk["margin_pools"][0]["eligible_collateral"] == 1180
