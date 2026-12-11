from dataclasses import replace

import pytest

from quantbt.core.binance_closeout import (
    BinanceAdlPositionV1,
    BinanceInsuranceCapacityV1,
    BinancePostIocPositionV1,
    allocate_binance_post_ioc,
    bind_binance_closeout_receipts,
)
from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
from quantbt.core.financial_replay import (
    FinancialCurrency, FinancialInstrument, FinancialOperation, FinancialPrice, FinancialReplayRequest,
)

from .support import endpoint


def case():
    mark = FinancialPrice(39.0, 9, 10, revision=3, maximum_age_ns=10)
    position = BinancePostIocPositionV1(account=0, instrument=0, settlement=0, remaining_lots=7,
        cutoff_ns=12, ioc_terminal_at_ns=11, ioc_received_at_ns=12, mark=mark, bankruptcy_price="40",
        ioc_receipt_sha256="1" * 64, policy_sha256="2" * 64)
    fund = BinanceInsuranceCapacityV1(account=10, instrument=0, settlement=0, maximum_lots=7,
        available_count=17, coverage_per_lot_count=7,
        mark_revision=3, available_at_ns=12, source_sha256="3" * 64)
    high = BinanceAdlPositionV1(account=21, instrument=0, settlement=0, signed_lots=-1,
        maximum_reducible_lots=1, unrealized_pnl_count=131, account_equity_count=151,
        mark_revision=3, available_at_ns=12, source_sha256="4" * 64)
    low = replace(high, account=22, signed_lots=-4, maximum_reducible_lots=3,
                  unrealized_pnl_count=359, account_equity_count=759, source_sha256="5" * 64)
    return position, fund, (low, high)


def test_fund_precedes_ranked_profitable_opposite_capped_adl_lots():
    position, fund, (low, high) = case()
    same_side = replace(high, account=23, signed_lots=1)
    losing = replace(high, account=24, unrealized_pnl_count=-20)
    plan = allocate_binance_post_ioc(position=position, fund=fund, candidates=(low, high, same_side, losing))
    assert [(row.stage, row.counterparty, row.lots, row.price, row.coverage_count)
            for row in plan.allocations] == [
        ("insurance_fund", 10, 2, "40", 14),
        ("adl", 21, 1, "40", 0),
        ("adl", 22, 3, "40", 0),
    ]
    assert (plan.unallocated_lots, plan.unused_coverage_count) == (1, 3)
    reverse = allocate_binance_post_ioc(position=position, fund=fund, candidates=(losing, same_side, high, low))
    assert reverse.fingerprint == plan.fingerprint


def test_full_fund_and_equal_adl_scores_use_whole_lots_and_stable_account_order():
    position, fund, (low, high) = case()
    all_fund = allocate_binance_post_ioc(position=position, fund=replace(fund, available_count=50),
                                        candidates=(low, high))
    assert [(row.stage, row.lots) for row in all_fund.allocations] == [("insurance_fund", 7)]
    assert (all_fund.unallocated_lots, all_fund.unused_coverage_count) == (0, 1)
    tied = replace(low, unrealized_pnl_count=262, account_equity_count=302)
    only_adl = allocate_binance_post_ioc(position=replace(position, remaining_lots=2),
        fund=replace(fund, available_count=6), candidates=(tied, high))
    assert [(row.counterparty, row.lots) for row in only_adl.allocations] == [(21, 1), (22, 1)]


@pytest.mark.parametrize("part,changes,error", (
    ("position", {"ioc_received_at_ns": 13}, "terminal IOC"),
    ("position", {"mark": FinancialPrice(40.0, 9, 10, revision=3, maximum_age_ns=2)}, "current"),
    ("fund", {"settlement": 1}, "settlement"),
    ("fund", {"available_at_ns": 13}, "unavailable"),
    ("adl", {"mark_revision": 4}, "mark scope"),
    ("adl", {"available_at_ns": 13}, "unavailable"),
    ("adl", {"maximum_reducible_lots": 5}, "maximum_reducible_lots"),
    ("adl", {"account": 10}, "duplicate"),
))
def test_closeout_fails_closed_on_late_foreign_or_overstated_authority(part, changes, error):
    position, fund, (low, high) = case()
    if part == "position":
        position = replace(position, **changes)
    elif part == "fund":
        fund = replace(fund, **changes)
    else:
        low = replace(low, **changes)
    with pytest.raises(ValueError, match=error):
        allocate_binance_post_ioc(position=position, fund=fund, candidates=(low, high))


def replay_inputs():
    position, fund, candidates = case()
    plan = allocate_binance_post_ioc(position=position, fund=fund, candidates=candidates)
    financial = FinancialReplayRequest(accounts=(0, 10, 21, 22),
        currencies=(FinancialCurrency("0.01"),), operations=(), as_of=15,
        reporting_currency=0, fx=(FinancialPrice(1., 9, 10, maximum_age_ns=10),),
        marks=(position.mark,), instruments=(FinancialInstrument(0, "1", multiplier="100", product="inverse"),),
        opening_positions=((0, 0, 7, 50., 0), (21, 0, -1, 80., 0), (22, 0, -4, 60., 0)),
        opening_balances=tuple((account, 0, (cash, 0, 0, 0, 0, 0, 0))
                               for account, cash in ((0, 350), (10, 17), (21, 20), (22, 400))),
        retention="audit")
    opening = FinancialAuditedReplayRequestV2.from_financial(financial,
        audit_plan=FinancialAuditPlanV1(opening_at=12, maximum_operations=50,
            maximum_cash_postings=100, maximum_position_postings=100,
            maximum_state_cells=150, maximum_auxiliary_rows=100))
    receipts = (
        (FinancialOperation(1, 101, "position_fill", (0, 0, -2), 13, 13, price="40", correlation_id=1),
         FinancialOperation(2, 102, "position_fill", (10, 0, 2), 13, 13, price="40", correlation_id=1)),
        (FinancialOperation(3, 103, "position_fill", (0, 0, -1), 14, 14, price="40", correlation_id=2),
         FinancialOperation(4, 104, "position_fill", (21, 0, 1), 14, 14, price="40", correlation_id=2)),
        (FinancialOperation(5, 105, "position_fill", (0, 0, -3), 15, 15, price="40", correlation_id=3),
         FinancialOperation(6, 106, "position_fill", (22, 0, 3), 15, 15, price="40", correlation_id=3)),
    )
    return opening, plan, receipts


def test_post_ioc_facts_replay_in_the_existing_native_ledger():
    opening, plan, receipts = replay_inputs()
    request = bind_binance_closeout_receipts(opening, plan=plan, paired_operations=receipts)
    result = endpoint().simulate(financial_request=request)
    positions = result.financial_audit_page("account.terminal_positions", 0)["rows"]
    assert {row["account"]: row["lots"] for row in positions if row["lots"]} == {0: 1, 10: 2, 22: -1}
    balances = result.financial_audit_page("account.terminal_balances", 0)["rows"]
    assert {row["account"]: row["available"] for row in balances} == {0: 50, 10: 17, 21: 145, 22: 650}
    fees = result.financial_audit_page("account.fees", 0)["rows"]
    assert fees == []
    operations = result.financial_audit_page("account.operations", 0)["rows"]
    assert [(row["operation_id"], row["correlation_id"]) for row in operations] == [
        (1, 1), (2, 1), (3, 2), (4, 2), (5, 3), (6, 3),
    ]


def test_receipt_binding_rejects_swapped_priority_wrong_cash_or_winner_fees_before_execution():
    opening, plan, receipts = replay_inputs()
    with pytest.raises(ValueError, match="position fact"):
        bind_binance_closeout_receipts(opening, plan=plan,
                                      paired_operations=(receipts[0], receipts[2], receipts[1]))
    with pytest.raises(ValueError, match="available cash"):
        bind_binance_closeout_receipts(replace(opening, opening_balances=opening.opening_balances[:1]),
                                      plan=plan, paired_operations=receipts)
    with pytest.raises(ValueError, match="zero fees"):
        loser, winner = receipts[-1]
        bind_binance_closeout_receipts(opening, plan=plan, paired_operations=(
            *receipts[:-1], (loser, replace(winner, fees=((0, 1, 106),))),
        ))
    with pytest.raises(ValueError, match="one fact pair"):
        bind_binance_closeout_receipts(opening, plan=plan, paired_operations=receipts[:-1])
