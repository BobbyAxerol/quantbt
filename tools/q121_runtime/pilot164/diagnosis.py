"""Exact source-directed price diagnosis, not another financial simulator."""
from fractions import Fraction

from .oracle import _scope, _get, _terminal, _journal, _risk, _history, _need
from .order_oracle import reservations, orders


def premium_control(cash, execution_price):
    if type(cash) not in (int, str) or type(execution_price) not in (int, str):
        raise TypeError("explicit exact scalar controls required")
    cash, price = Fraction(cash), Fraction(execution_price)
    if cash < 0 or price <= 0:
        raise ValueError("positive bounded premium/control required")
    after = cash + price
    nav, scenario_nav = after-10, after-30
    im = max(nav-scenario_nav, 0)
    return dict(premium_price=str(price), cash_after=str(after), nav=str(nav),
        scenario_nav=str(scenario_nav), im=str(im), mm=str(im/2),
        im_shortfall=str(max(im-nav, 0)))


def reconcile_saved(case, result):
    """Preserve strict expected rejection while certifying unaffected arithmetic."""
    _need(case.key == "U04-cash-19", "only the actual failed first pilot is admitted for this recovery")
    r, _e, opening, initial_lots, mark = _scope(case)
    n = _get(result, "native")
    terminal, lots, fee, nav = _terminal(case, n, opening, mark)
    groups, states = _journal(case, n, opening, initial_lots, mark, terminal, lots)
    risk = _risk(case, n, nav, lots, mark)
    count, lineage = _history(case, result, groups, states, opening, initial_lots, mark)
    reservations(case, n, terminal[1])
    o=n.order_execution
    from .oracle import _rows, _values, _REASON
    _need(_rows(o, "report_codes", 2, "uint8") == [(1, 0), (7, 0)]
        and _rows(o, "report_times", 3) == [(1, 1, 1), (2, 2, 2)]
        and o.report_reasons == [None, _REASON] and o.original_fill_count == 0
        and o.rejected_count == 0 and o.order_count == 1, "saved actual lifecycle changed")
    ids=_rows(o, "report_ids", 6, "uint64")
    _need(all(row[1:5] == (10000, 10000, 10000, 1) for row in ids), "actual order provenance changed")
    _need(_values(o, "report_fee_counts") == [], "rejected opportunity posted a fee")
    try:
        orders(case, n, groups, lineage)
    except ValueError as exc:
        _need(str(exc) == "pilot oracle: actual short-option rejection/zero mutation differs",
            "unexpected behavior-oracle failure")
        failure = str(exc)
    else:
        raise ValueError("strict admission oracle must not accept Accepted-then-Canceled")
    binding=r.order_bundle.instruments[0]
    control=premium_control(19, 10);optimistic=premium_control(19, binding.upper_price_ticks)
    _need(binding.upper_price_ticks == 1000 and binding.lower_price_ticks == 1
        and control["im_shortfall"] == "1" and optimistic["im_shortfall"] == "0",
        "registered price-domain arithmetic differs")
    return dict(status="FAIL_ADMISSION_BEHAVIOR_ACCOUNTING_RECONCILED", finance_gate="FAIL_RETAINED",
        financial_accounting="PASS_SAVED_12_SNAPSHOT_ARITHMETIC_NOT_ADMISSION", snapshots_checked=count,
        nav=str(nav), cash_counts=list(terminal), position_lots=lots, fees_counts=fee,
        risk_status=risk, observed_reports=["Accepted@1", "Canceled@2"],
        required_reports=["Rejected@1"], behavioral_failure=failure,
        root_cause_status="SOURCE_DIRECTED_PRICE_SELECTION_DIAGNOSIS_NO_NEW_FINANCE",
        controls=dict(limit_price=control, upper_price=optimistic, boundary_cash20=premium_control(20, 10)),
        source_chain=["orders/admission.rs:validate_working_order:reserve_price_ticks",
            "orders/admission.rs:order_completion_proposal", "orders/risk.rs:check_order_risk_inner"],
        actual_event_lineage=lineage, new_native_calls=0, financial_retry=False,
        unspent_pilots=4, unspent_status="BLOCKED_PENDING_SEPARATE_CONTRACT_SOURCE_BUILD_APPROVAL")
