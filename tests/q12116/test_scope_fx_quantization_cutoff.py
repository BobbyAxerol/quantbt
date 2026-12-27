"""Foreign cash after a close, at the interval boundary and before the receipt."""

from dataclasses import replace
from fractions import Fraction

import pytest

from tests.q12116.test_physical_action_fx_receipts import _fx_inputs
from tests.q12116.test_physical_action_imported_receipts import _first_owner
from tests.q12116.test_physical_action_receipts import _actions, _metrics, _run
from tests.q12116.test_physical_imported_foreign_debt_restore import _foreign_requests


def _balance(report, start, rate, revision, quote, gross, debt):
    scope = report.closed_outcomes(start_ns=start, end_ns=38)["closed_action"]
    assert scope["status"] == "available", scope
    source = scope["source"]
    rows = source["scope_opening_fx_basis"]
    assert len(rows) == 2
    owners = {r["account"]: r for r in rows}
    assert owners.keys() == {0, 1}
    native = [gross, 100 + (100 - 95) - 3]
    converted = [round(n * rate) for n in native]
    net = round((gross - debt) * rate)
    for owner, row in owners.items():
        assert row["currency"] == 1
        assert row["quote_revision"] == revision
        assert row["quote_available_at"] == (22 if revision == 2 else 0) < start
        assert row["native_count"] == native[owner]
        assert row["reporting_count"] == converted[owner]
        assert row.get("native_debt_count", 0) == (0 if owner else debt)
    assert owners[0]["reporting_net_count"] == net
    assert source["scope_opening_available_count"] == quote + sum(converted)
    assert source["scope_opening_reporting_debt_count"] == converted[0] - net
    assert scope["contract"]["baseline_equity"] == quote + net + converted[1]


@pytest.mark.parametrize("cross", [False, True])
@pytest.mark.parametrize(
    "fx", ["1.024", "1.026", "1.00390625", "1.0625", "1.1875", "1.75"]
)
def test_fx_at_owner_quantum_before_settlement_and_repayment(cross, fx):
    prior, terminal, plan = _foreign_requests(cross)
    history = _first_owner(prior, plan).with_action_fx_basis((prior,))
    f = terminal.financial
    assert f.currencies[0].rounding == "half_even"
    first, future = f.carry_bundle.events
    # One account sold a long at 110 with fee 2, the other covered at 95
    # with fee 3. Only the former has principal 20 plus accrued interest 4.
    gross = 120 + (110 - 100) - 2
    rate = Fraction(fx)
    for after in ("1", "7"):
        bundle = replace(
            f.carry_bundle,
            events=(replace(first, reference=fx), replace(future, reference=after)),
        )
        req = replace(terminal, financial=replace(f, carry_bundle=bundle))
        result = _run(req, plan).with_action_history(history).with_action_fx_basis(req)
        _balance(result, 22, Fraction(2), 1, 200, gross, 24)
        _balance(result, 23, rate, 2, 200, gross, 24)
        quote = 200 + 104 * 3 - 1
        _balance(result, 24, rate, 2, quote, gross - 104, 24)
        _balance(result, 25, rate, 2, quote, gross - 104 - 20, 4)


@pytest.mark.parametrize("cross", [False, True])
@pytest.mark.parametrize("receipt", [32, 33, 34])
def test_fx_after_both_settlements_cannot_reprice_correction(cross, receipt):
    base, plan = _fx_inputs(35, cross=cross)
    f = base.financial
    reports = list(f.order_bundle.recorded_reports)
    reports[1] = replace(reports[1], received_at=receipt)
    orders = replace(f.order_bundle, recorded_reports=tuple(reports))
    last = f.carry_bundle.events[-1]
    for rate in ("0.25", "9"):
        after = replace(
            last,
            event_id=603,
            source_id=603,
            economic_at=28,
            available_at=28,
            received_at=28,
            reference=rate,
            revision=4,
        )
        bundle = replace(f.carry_bundle, events=(*f.carry_bundle.events, after))
        req = replace(
            base, financial=replace(f, order_bundle=orders, carry_bundle=bundle)
        )
        result = _run(req, plan).with_action_fx_basis(req)
        assert result.native.order_execution.correction_count == 1
        actions = _actions(result)
        assert set(actions) == {"alpha", "beta"}
        for name, at, pnl in [("alpha", receipt, 75), ("beta", 33, -96)]:
            action = actions[name]
            assert action["completion"]["terminal_at_ns"] == at
            assert action["reporting_net_count"] == pnl
            assert action["fx_basis_counts"]["fee_count"] == 7
        metrics = _metrics(result)
        assert (
            metrics["net_pnl"],
            metrics["allocated_fee"],
            metrics["closed_count"],
        ) == (-21, 14, 2)
