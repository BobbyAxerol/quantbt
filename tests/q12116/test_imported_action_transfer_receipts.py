"""Keep both physical actions open until an imported transfer is resolved and received."""
from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_replay import FinancialOpeningTransferClaim, FinancialOperation
from quantbt.core.outcome_source import OutcomeInvalid

from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance
from .test_physical_action_imported_receipts import _first_owner, _values
from .test_physical_action_receipts import _actions, _inputs
from .test_physical_imported_root_restore import _restore


def _requests(cross):
    request, plan = _inputs(35, cross=cross, with_fees=True, beta_receipt=14)
    component = request.financial
    pending = FinancialOperation(701, 701, "transfer_pending", (7, 0, 1, 0, 30), 15, 15)
    settled = FinancialOperation(702, 702, "settle_transfer", (7, 10), 22, 22)
    returned = FinancialOperation(703, 703, "return_transfer", (7, 20), 26, 26)
    prior = replace(request, financial=replace(
        component, as_of=21, operations=(*component.operations, pending),
    ))
    orders = component.order_bundle
    risk = replace(orders.initial_risk, frame=replace(orders.initial_risk.frame, as_of=21))
    orders = replace(orders, started_at=21, initial_risk=risk, scheduled_commands=(), recorded_reports=())
    successor = replace(component, audit_plan=replace(component.audit_plan, opening_at=21),
        order_bundle=orders, operations=(settled, returned),
        opening_positions=((0, 0, 0, 0., 10), (1, 0, 0, 0., -5)),
        opening_balances=((0, 0, (78, 0, 0, 0, 0, 30, 0)), (1, 0, (92, 0, 0, 0, 0, 0, 0))),
        opening_transfer_claims=(FinancialOpeningTransferClaim(7, 0, 1, 0, 30),))
    return prior, replace(request, financial=successor), plan


@pytest.mark.parametrize("cross", (False, True), ids=("isolated", "pooled-cross"))
def test_imported_transfer_receipts_gate_both_actions_after_restore(cross):
    prior, final, plan = _requests(cross)
    before = _first_owner(prior, plan).with_action_fx_basis((prior,))
    prior_actions = _actions(before)
    assert _values(before.closed_outcomes()["closed_action"]) == [0, 0, 0, None]
    assert all("transfer:7" in row["completion"]["pending_obligation_ids"] for row in prior_actions.values())
    config = dict(execution_source="recorded_reports", outcome_plan=plan,
                  imported_action_prefix=before.action_prefix_for_import())
    component = final.financial
    root = replace(final, financial=replace(component, as_of=26))
    wrong = replace(root, financial=replace(root.financial, opening_transfer_claims=(
        replace(component.opening_transfer_claims[0], destination_account=0),)))
    with pytest.raises(OutcomeInvalid, match="transfer claim identity"):
        NativeFinancialStreamSessionV2(wrong, **config)
    with NativeFinancialStreamSessionV2(root, **config) as owner:
        _advance(owner)
        assert owner.result().financial_audit_page("account.terminal_transfer_claims", 0)["rows"] == []
        saved = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)

    cutoff = replace(final, financial=replace(component, as_of=31))
    with _restore(root, saved, config) as owner:
        owner.append(cutoff, expected_generation=0)
        assert _advance(owner) == [28]
        assert owner.continuation_work()["physical_suffix"].original_nonzero_fills == 0
        result = owner.result(finalize=True).with_action_fx_basis((root, cutoff))
    pending = [row["completion"]["pending_obligation_ids"] for row in _actions(result).values()]
    assert len(pending[0]) == 1 and pending[0][0].startswith("client-receipt:")
    assert pending[0] == pending[1]
    assert _values(result.closed_outcomes()["closed_action"]) == [0, 0, 0, None]

    with _restore(root, saved, config) as owner:
        owner.append(final, expected_generation=0)
        assert _advance(owner) == [28, 32]
        assert owner.continuation_work()["physical_suffix"].original_nonzero_fills == 0
        result = owner.result(finalize=True).with_action_fx_basis((root, final))
    actions = tuple(_actions(result).values())
    assert [row["completion"]["terminal_at_ns"] for row in actions] == [32, 32]
    dispatch, = {row["terminal_receipt_dispatch_sequence"] for row in actions}
    assert [row["completion"]["terminal_sequence"] for row in actions] == [2 * dispatch, 2 * dispatch + 1]
    assert [row["native_capital_counts"] for row in actions] == [{0: -10}, {0: 10}]
    assert [row["reporting_net_count"] for row in actions] == [8, -8]
    assert _values(result.closed_outcomes()["closed_action"]) == [2, 0, 5, .5]
    assert _values(result.closed_outcomes(start_ns=32, end_ns=35)["closed_action"]) == [2, 0, 5, .5]
    balances = result.financial_audit_page("account.terminal_balances", 0)["rows"]
    assert [(row["available"], row["receivable"]) for row in balances] == [(98, 0), (102, 0)]
    risk = result.native.risk_summary()["actual"]
    assert [row["eligible_collateral"] for row in risk["units"]] == [98, 102]
    if cross:
        assert risk["margin_pools"][0]["eligible_collateral"] == 200
