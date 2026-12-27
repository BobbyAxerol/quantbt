"""AG81 independent audit: same-timestamp funding, stop, liquidation, and cancel;
late-arriving events; input-order permutation invariance; future-Low causality.

Base pin: 04e38c76c84a2828c54e01a2eb5c2708d8f4cbdb (tree 7e18f2f413c56cc69b95a0328bcc736619075dc2).
Seed: 20261281.

Oracle summary (frozen before running):
- V4/V5 chronological schedule: Open maintenance precedes Open commands; Open
  exit executes before intrabar Low; funding posts exactly once at declared
  boundary; `use_funding=False` emits zero funding postings.
- Permuting symbol columns preserves net funding, fills, liquidation state,
  and equity.
- Native `CarrySession`: separating fixing (`economic_at`), payment
  (`available_at`), booking, and client receipt (`received_at`).
  - Targeted bug probe AG81-F01: delayed `ObservedReport` fill (`economic=90`,
    `available=150`) + on-time fill (`economic=100`, `available=100`) + late
    `FundingEntitlement` (`economic=100`, `available=200`, citing on-time fill
    at 100): economic oracle expects 15 entitled lots (10 + 5), NOT 5!
  - Targeted bug probe AG81-F02: permuting two same-timestamp raw
    `request.operations` (no explicit causal edge) silently flips execution
    order because `prepare_carry_inputs_v1` assigns `source_id=0,
    source_sequence=index`.
  - Permuting `CarryBundle.events` (explicit `source_id`/`source_sequence`)
    must remain invariant.
"""
from __future__ import annotations

from dataclasses import replace
from decimal import Decimal
from itertools import permutations
import random

import pandas as pd
import pytest

from quantbt import ChronologicalOHLCV1, CloseIngressOHLCV1, QuantBTEndpoint
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_audit import FinancialAuditedReplayRequestV2, FinancialAuditPlanV1
from quantbt.core.financial_replay import (
    FinancialCurrency,
    FinancialInstrument,
    FinancialOperation,
    FinancialPrice,
    FinancialReplayRequest,
)
from quantbt.core.order_execution import (
    OrderExecutionBundle,
    OrderExecutionCommand,
    OrderExecutionInstrument,
    OrderExecutionProfile,
    OrderExecutionScheduledCommand,
)
from quantbt.core.order_recorded import OrderExecutionRecordedReport
from quantbt.core.schema import OrderSide, OrderType, TimeInForce

from tests.q12116.test_chronological_input_funding_replacement import (
    IDX,
    OPENINGS,
    SYMBOL,
    endpoint as chrono_endpoint,
    frame as chrono_frame,
    place as chrono_place,
)

SEED = 20261281


def _audit_plan():
    return FinancialAuditPlanV1(
        opening_at=0,
        maximum_operations=64,
        maximum_cash_postings=256,
        maximum_position_postings=128,
        maximum_state_cells=256,
        maximum_auxiliary_rows=1024,
    )


def _run_native(req):
    return QuantBTEndpoint.event_driven(
        input_mode="orders",
        backend="rust",
        profile="audit",
        accounting_backend="native_currency_v1",
    ).simulate(financial_request=req)


def _run_fill_replay(req):
    return QuantBTEndpoint.fill_replay(
        accounting_backend="native_currency_v1",
        report_level="audit",
    ).simulate(financial_request=req)


def _rows(result, section):
    return result.financial_audit_page(section, 0)["rows"]


@pytest.mark.parametrize("runtime", ("python", "rust"))
def test_ag81_future_low_cannot_liquidate_open_exit_on_v4(runtime):
    """V4 processes an Open market exit before walking the bar's catastrophic Low.
    Long 10@100 with capital=15, leverage=10, mm=0.05: at Open=100 equity is 15 > 5.
    Bar Low plunges to 1 (catastrophic), yet Open exit MUST close cleanly at 100
    without liquidation!"""
    data = chrono_frame([100.0, 100.0, 100.0, 100.0, 100.0])
    data.loc[IDX[2], ["open", "high", "low", "close"]] = [100.0, 102.0, 1.0, 100.0]
    entry = chrono_place(1, "entry", OrderSide.BUY, 1.0)
    exit_cmd = chrono_place(2, "exit", OrderSide.SELL, 1.0, reduce_only=True)
    res = QuantBTEndpoint.event_driven_chronological(
        chronology=ChronologicalOHLCV1(OPENINGS, "OLHC"),
        input_mode="orders",
        backend=runtime,
        profile="audit",
        initial_capital=15.0,
        leverage=10.0,
        maintenance_ratio=0.05,
        fee_rate=0.0,
        slippage_bps=0.0,
        qty_step=1.0,
        use_funding=False,
    ).simulate(data=data, symbols=[SYMBOL], order_commands=(entry, exit_cmd))
    assert [(f.order_id, f.price, f.qty) for f in res.fills] == [
        ("entry", 100.0, 1.0),
        ("exit", 100.0, 1.0),
    ]
    assert res.positions.iloc[-1, 0] == pytest.approx(0.0)
    assert res.equity.iloc[-1] == pytest.approx(15.0)
    assert not bool(res.metadata.get("liquidated", False))


@pytest.mark.parametrize("runtime", ("python", "rust"))
def test_ag81_use_funding_false_emits_zero_funding_negative_control(runtime):
    """Negative control: explicit use_funding=False ignores non-zero funding_rate."""
    data = chrono_frame([100.0] * 5).assign(
        funding_rate=0.10,
        funding_event_mask=IDX == IDX[2],
    )
    entry = chrono_place(1, "entry", OrderSide.BUY, 1.0)
    res = QuantBTEndpoint.event_driven_chronological(
        chronology=ChronologicalOHLCV1(OPENINGS, "OLHC"),
        input_mode="orders",
        backend=runtime,
        profile="audit",
        initial_capital=1000.0,
        leverage=10.0,
        fee_rate=0.0,
        slippage_bps=0.0,
        qty_step=1.0,
        use_funding=False,
    ).simulate(data=data, symbols=[SYMBOL], order_commands=(entry,))
    assert res.funding.sum() == 0.0
    assert res.equity.iloc[-1] == pytest.approx(1000.0)


@pytest.mark.parametrize("runtime", ("python", "rust"))
def test_ag81_funding_once_with_same_bar_stop_and_cancel_v4_v5(runtime):
    """Position held through bar 2 funding boundary while a reduce-only stop and
    working cancel coexist at the same boundary: funding posts exactly once."""
    data = chrono_frame([100.0, 100.0, 100.0, 95.0, 95.0]).assign(
        funding_rate=0.01,
        funding_event_mask=IDX == IDX[2],
    )
    entry = chrono_place(1, "entry", OrderSide.BUY, 2.0)
    working_tp = chrono_place(1, "tp", OrderSide.SELL, 2.0, order_type=OrderType.LIMIT, price=120.0, reduce_only=True)
    cancel_tp = chrono_place(2, "cancel_tp", OrderSide.SELL, 2.0, action="cancel", target_order_id="tp")
    stop = chrono_place(2, "stop", OrderSide.SELL, 2.0, order_type=OrderType.STOP_MARKET, trigger_price=96.0, reduce_only=True)
    res = QuantBTEndpoint.event_driven_chronological(
        chronology=ChronologicalOHLCV1(OPENINGS, "OLHC"),
        input_mode="orders",
        backend=runtime,
        profile="audit",
        initial_capital=1000.0,
        leverage=10.0,
        fee_rate=0.0,
        slippage_bps=0.0,
        qty_step=1.0,
        use_funding=True,
    ).simulate(data=data, symbols=[SYMBOL], order_commands=(entry, working_tp, cancel_tp, stop))
    # Funding at bar 2 close: 2 * 100 * 0.01 = 2.0 exactly once!
    assert res.funding.sum() == pytest.approx(2.0, abs=1e-12)
    assert res.funding.iloc[2] == pytest.approx(2.0, abs=1e-12)
    assert res.positions.iloc[-1, 0] == pytest.approx(0.0)
    # Bar 3 opens at 95 (gap below stop 96): stop exits at 95 -> PnL = 2*(95-100) - 2 = -12
    assert res.equity.iloc[-1] == pytest.approx(988.0, abs=1e-12)


@pytest.mark.parametrize("runtime", ("python", "rust"))
def test_ag81_seeded_multi_symbol_funding_permutation_invariance(runtime):
    """Seeded sweep (SEED=20261281): permute symbol column order across 3 symbols
    with signed funding rates; net funding and ending equity must be bit-identical
    to an independent Decimal oracle."""
    rng = random.Random(SEED)
    for trial in range(4):
        rates = {
            s: rng.choice([Decimal("-0.005"), Decimal("0.0025"), Decimal("0.0075"), Decimal("0.01")])
            for s in ("SYM_A", "SYM_B", "SYM_C")
        }
        qtys = {s: rng.randint(1, 3) for s in ("SYM_A", "SYM_B", "SYM_C")}
        oracle_bill = sum(Decimal(qtys[s]) * Decimal(100) * rates[s] for s in rates)

        outputs = []
        for order in permutations(("SYM_A", "SYM_B", "SYM_C")):
            data = {
                s: chrono_frame([100.0] * 5).assign(
                    funding_rate=float(rates[s]),
                    funding_event_mask=IDX == IDX[2],
                )
                for s in order
            }
            cmds = tuple(chrono_place(1, "e_" + s, OrderSide.BUY, float(qtys[s]), symbol=s) for s in order)
            res = QuantBTEndpoint.event_driven_chronological(
                chronology=ChronologicalOHLCV1(OPENINGS, "OLHC"),
                input_mode="orders",
                backend=runtime,
                profile="audit",
                initial_capital=10_000.0,
                leverage=10.0,
                fee_rate=0.0,
                slippage_bps=0.0,
                qty_step=1.0,
                use_funding=True,
            ).simulate(data=data, symbols=list(order), order_commands=cmds)
            outputs.append((float(res.funding.sum()), float(res.equity.iloc[-1])))
        for got_bill, got_eq in outputs:
            assert got_bill == pytest.approx(float(oracle_bill), abs=1e-12), f"trial={trial}"
            assert got_eq == pytest.approx(float(Decimal(10_000) - oracle_bill), abs=1e-12), f"trial={trial}"


def test_ag81_carry_bundle_event_permutation_invariant():
    """Permuting CarryBundle.events (which carry explicit source_id/source_sequence)
    must leave ledger, funding postings, and NAV completely invariant."""
    first = FinancialOperation(11, 11, "position_fill", (0, 0, 5), 2, 2, price="100")
    fixing = CarryEvent(101, "funding_entitlement", (0, 0, 5), 5, 5, 501, 0, reference="100")
    bill = CarryEvent(102, "funding_payment", (101,), 8, 8, 501, 1, rate="0.01", causes=(101,))
    corr = CarryEvent(103, "funding_correction", (102,), 10, 10, 501, 2, rate="0.02", revision=1, causes=(102,))
    events = (fixing, bill, corr)

    navs = []
    payments = []
    for perm in permutations(events):
        req = FinancialAuditedReplayRequestV2.from_financial(
            FinancialReplayRequest(
                accounts=(0,),
                currencies=(FinancialCurrency("1"),),
                instruments=(FinancialInstrument(0, "1"),),
                as_of=15,
                reporting_currency=0,
                fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=100),),
                marks=(FinancialPrice(100.0, 0, 0, maximum_age_ns=100),),
                opening_balances=((0, 0, (1000, 0, 0, 0, 0, 0, 0)),),
                operations=(first,),
                carry_bundle=CarryBundle(perm),
                retention="audit",
            ),
            audit_plan=_audit_plan(),
        )
        res = _run_fill_replay(req)
        navs.append(res.nav)
        payments.append([(r["entitlement"], r["amount"], r["revision"]) for r in _rows(res, "carry.funding_payments")])
    # Oracle: 5 lots * 100 * 0.02 = 10 -> NAV = 990
    assert navs == [990.0] * len(navs)
    assert all(p == payments[0] for p in payments)


def test_ag81_f01_late_funding_with_same_ts_cause_drops_delayed_prior_fill():
    """AG81-F01 probe:
    - Order 10 places BUY 10 (linear) at t=1.
    - Order 11 places BUY 5 (linear) at t=1.
    - Delayed ObservedReport fill F1 for order 10: economic_at=90 (<100), available_at=150 (>100), lots=10.
    - On-time ObservedReport fill F2 for order 11: economic_at=100, available_at=100, lots=5.
    - Late FundingEntitlement at economic_at=100, available_at=200, citing on-time fill F2 (event_id=302).
    - Economic oracle: BOTH F1 (econ=90) and F2 (econ=100) are committed and preceded/at fixing 100,
      so entitled lots = 15 and funding debit at rate 0.01 * ref 100 = 15 (NOT 5!)."""
    op_f1 = FinancialOperation(21, 21, "position_fill", (0, 0, 10), 90, 150, price="100", correlation_id=10, definition_revision=1)
    op_f2 = FinancialOperation(22, 22, "position_fill", (0, 0, 5), 100, 100, price="100", correlation_id=11, definition_revision=1)
    p1 = OrderExecutionScheduledCommand(
        command=OrderExecutionCommand(
            command_id=10, order_id=10, task_id=10, revision_id=1, action="place",
            account=0, symbol=0, side=1, style="limit", price_ticks=100, tif="gtc",
            demand_unit="lots", demand_count=10, post_only=False, reduce_only=False,
        ),
        event_id=201, source_id=201, source_sequence=0, economic_at=1, available_at=1, received_at=1,
    )
    p2 = OrderExecutionScheduledCommand(
        command=OrderExecutionCommand(
            command_id=11, order_id=11, task_id=11, revision_id=1, action="place",
            account=0, symbol=0, side=1, style="limit", price_ticks=100, tif="gtc",
            demand_unit="lots", demand_count=5, post_only=False, reduce_only=False,
        ),
        event_id=202, source_id=202, source_sequence=0, economic_at=1, available_at=1, received_at=1,
    )
    r1 = OrderExecutionRecordedReport(
        event_id=301, source_id=301, source_sequence=0, economic_at=90, available_at=150, received_at=155,
        order_id=10, report_id=101, order_revision_id=1, mode="incremental", quantity_lots=10,
        fill_id=101, price_ticks=100, operation=op_f1,
    )
    r2 = OrderExecutionRecordedReport(
        event_id=302, source_id=302, source_sequence=0, economic_at=100, available_at=100, received_at=105,
        order_id=11, report_id=102, order_revision_id=1, mode="incremental", quantity_lots=5,
        fill_id=102, price_ticks=100, operation=op_f2,
    )
    fixing_cited = CarryEvent(501, "funding_entitlement", (0, 0, 15), 100, 200, 900, 0, reference="100", causes=(302,))
    bill_cited = CarryEvent(502, "funding_payment", (501,), 210, 210, 900, 1, rate="0.01", causes=(501,))

    from quantbt.core.risk import CollateralSchedule, CollateralTier, MarginParameters, RiskFrame, RiskProfile, RiskRequest
    fx = (FinancialPrice(1.0, 0, 0, maximum_age_ns=1000),)
    marks = (FinancialPrice(100.0, 0, 0, maximum_age_ns=1000),)
    risk_profile = RiskProfile(
        account=0, profile_id=1, revision=1, effective_at=0, available_at=0, maximum_age_ns=1000,
        method="gross",
        collateral=(CollateralSchedule(currency=0, tiers=(CollateralTier(upper_bound=None, factor=1.0),)),),
        margin=MarginParameters(initial_rate=0.1, maintenance_rate=0.05),
    )
    init_risk = RiskRequest(profiles=(risk_profile,), frame=RiskFrame(as_of=0, risk_currency=0, fx=fx, marks=marks))
    final_risk = RiskRequest(profiles=(risk_profile,), frame=RiskFrame(as_of=250, risk_currency=0, fx=fx, marks=marks))

    def build(events):
        return FinancialAuditedReplayRequestV2.from_financial(
            FinancialReplayRequest(
                accounts=(0,),
                currencies=(FinancialCurrency("1"),),
                instruments=(FinancialInstrument(0, "1"),),
                as_of=250,
                reporting_currency=0,
                fx=fx,
                marks=marks,
                opening_balances=((0, 0, (10_000, 0, 0, 0, 0, 0, 0)),),
                operations=(),
                carry_bundle=CarryBundle(events),
                risk_request=final_risk,
                order_bundle=OrderExecutionBundle(
                    profile=OrderExecutionProfile(
                        revision=1, maximum_orders=8, maximum_reports_per_order=8,
                        maximum_commands_per_callback=4, submit_latency_ns=0, cancel_latency_ns=0,
                        amend_latency_ns=0, feedback_latency_ns=5,
                    ),
                    instruments=(
                        OrderExecutionInstrument(
                            symbol=0, definition_revision=1, kind="position", base=None, quote=None,
                            instrument=0, price_quantum="1", quantity_quantum="1", minimum_lots=1,
                            maximum_lots=100, minimum_quote_notional_count=0, lower_price_ticks=1,
                            upper_price_ticks=1000,
                        ),
                    ),
                    initial_risk=init_risk,
                    scheduled_commands=(p1, p2),
                    recorded_reports=(r1, r2),
                ),
                retention="audit",
                admission="recorded_fact",
            ),
            audit_plan=_audit_plan(),
        )

    res = _run_native(build((fixing_cited, bill_cited)))
    (payment,) = _rows(res, "carry.funding_payments")
    # Independent economic oracle: F1 (10 lots @ econ=90) + F2 (5 lots @ econ=100) = 15 lots -> debit 15!
    assert payment["amount"] == -15, (
        f"AG81-F01 REPRODUCED: late funding with same-ts cause charged {payment['amount']} "
        f"instead of -15 (dropped delayed fill F1 with economic_at=90, available_at=150)!"
    )


def test_ag81_f02_raw_operations_permutation_changes_execution_order():
    """AG81-F02 probe: two raw same-timestamp FinancialOperations with distinct
    operation_ids and NO declared causal edge reverse execution order when input
    list order is permuted (prepare_carry_inputs_v1 synthesizes source_sequence=index)."""
    # Deposit 100 at t=5 and buy 1 lot at price 100 with opening cash 0.
    # Order A (deposit then fill): succeeds! NAV = 100.
    # Order B (fill then deposit): fails InsufficientSpendable (or changes cash/admission order)!
    deposit = FinancialOperation(11, 11, "capital", (-1, 0, 0, 100), 5, 5)
    fill = FinancialOperation(12, 12, "spot_fill", (0, 1, 0, 1), 5, 5, price="100")

    def build(ops):
        return FinancialAuditedReplayRequestV2.from_financial(
            FinancialReplayRequest(
                accounts=(0,),
                currencies=(FinancialCurrency("1"), FinancialCurrency("1")),
                operations=ops,
                as_of=10,
                reporting_currency=0,
                fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=100), FinancialPrice(100.0, 0, 0, maximum_age_ns=100)),
                opening_balances=((0, 0, (0, 0, 0, 0, 0, 0, 0)),),
                retention="audit",
                admission="model_proposal",
            ),
            audit_plan=_audit_plan(),
        )

    res_ab = _run_fill_replay(build((deposit, fill)))
    assert res_ab.nav == 100.0
    # Permute identical operations with identical timestamps:
    res_ba = _run_fill_replay(build((fill, deposit)))
    assert res_ba.nav == res_ab.nav, (
        f"AG81-F02 REPRODUCED: permuting same-timestamp request.operations changed outcome "
        f"({res_ab.nav} vs {res_ba.nav})"
    )
