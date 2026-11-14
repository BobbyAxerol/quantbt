"""Authored paid_open financial packet, never observed native execution.

Only packing/layout helpers are reused from combined_goldens. Every economic
checkpoint, posting, order and controller row below is hand-authored. Generated
operation/event/report ordinals are authored labels, not predictions of native
dispatch. The history deliberately says complete=False: this is a complete
getter/custody witness with selected checkpoints, not a full native event trace.

Layouts: rust/native_event/src/{financial_output,financial_observations}.rs and
order_output/{execution,execution_api,commands,orders,instruments,reports,
account,rules,codes}.rs. Initial order risk is not a final risk_request:
financial_replay.rs therefore leaves risk_summary=None for B01.
"""
from types import SimpleNamespace as NS

from . import controller_controls_output as output
from .limited165.combined_goldens import ORDER_SCHEMA, HISTORY_LAYOUT, _frozen, _soa

HOUR = 3_600_000_000_000
MS = 1_000_000
AT = 3_600_002_000_000
ORDER = 2_000_000
OP = 1 << 61
EVENT = 1 << 57
LIMITATIONS = (
    "paid_open only; not all eleven controls",
    "selected authored checkpoints; full native event history remains unproved",
    "generated IDs and carry visit counts are authored, not observed native",
    "no native ownership, source-bound, error-bound or execution certificate",
)
PROVENANCE = dict(kind="synthetic_test", fixture="authored_paid_open_v1",
                  fidelity="HAND_AUTHORED_NOT_OBSERVED_NATIVE",
                  input_kind="AUTHORED_SYNTHETIC_FINANCIAL_PACKET_NOT_NATIVE_RESULT",
                  generated_ids="AUTHORED_LABELS_NOT_NATIVE_DISPATCH_ORDINALS",
                  limitations=LIMITATIONS)

# operation, source, clock, currency, bucket, before, after. Reserve/release
# move only the fee: a linear position fill does not exchange its notional.
POSTINGS = (
    (OP, 900000032, 2 * MS, 0, 0, 2000000000000, 1900000000000),
    (OP, 900000032, 2 * MS, 0, 2, 0, 100000000000),
    (OP + 1, 900000033, 3 * MS, 0, 2, 100000000000, 0),
    (OP + 1, 900000033, 3 * MS, 2, 5, 0, 100100000000),
    (OP + 2, 900000034, 4 * MS, 2, 0, 0, 100100000000),
    (OP + 2, 900000034, 4 * MS, 2, 5, 100100000000, 0),
    (OP + 3, EVENT + 1, AT, 2, 0, 100100000000, 100096000000),
    (OP + 3, EVENT + 1, AT, 2, 1, 0, 4000000),
    (OP + 4, EVENT + 2, AT, 2, 0, 100096000000, 100100000000),
    (OP + 4, EVENT + 2, AT, 2, 1, 4000000, 0),
    (OP + 5, EVENT + 2, AT, 2, 0, 100100000000, 100096000000),
)


def _controller():
    rows = []
    for status, oid, requested, filled, position, average, protected in (
        ("OPEN_AVAILABLE", None, 0, 0, 0, 0.0, False),
        ("ORDER_STAGED", ORDER, 1000, 0, 0, 0.0, False),
        ("IOC_COMMITTED", ORDER, 1000, 1000, 1000, 100.0, True),
    ):
        rows.append(dict(bar_id=HOUR, source_event_id=102, source_economic_at=HOUR,
            committed_at=AT, order_id=oid, reason=None if oid is None else "ENTRY",
            requested_lots=requested, actual_fill_lots=filled, actual_position_lots=position,
            average_entry=average, stop_ticks=9000 if protected else None,
            take_ticks=12000 if protected else None,
            raw_stop_numerator=90000 if protected else None,
            raw_take_numerator=120000 if protected else None,
            level_denominator=10 if protected else None, ambiguous=False, status=status))
    return dict(schema_version=1, product=output.PRODUCT, policy_id=1, account=0,
        symbol=2, instrument=1, budget_count=10000000000, bar_id=HOUR,
        actual_position_lots=1000, average_entry=100.0, pending_order_id=None,
        residual_exit_latched=False, audit_dropped=0, audit_detail_status="AVAILABLE",
        timing=output.TIMING, entry_basis=output.ENTRY_BASIS, audit=rows)


ENUM_SCHEMA = (
    ("report_kind", tuple(enumerate(("Submitted", "Accepted", "Rejected", "Filled",
        "Corrected", "Reconciled", "CancelPending", "Canceled", "AmendPending", "Amended", "Expired")))),
    ("command_kind", ((0, "Place"), (1, "Cancel"), (2, "Amend"))),
    ("demand_unit", ((0, "Lots"), (1, "TradeNotional"), (2, "FeeInclusive"))),
    ("style", ((0, "Market"), (1, "Limit"))),
    ("tif", ((0, "Gtc"), (1, "Ioc"), (2, "Fok"), (3, "Gtd"))),
    ("lifecycle", tuple(enumerate(("Created", "Submitted", "Working", "PartiallyFilled", "Terminal")))),
    ("terminal_reason", ((0, "Filled"), (1, "Rejected"), (2, "Canceled"), (3, "Expired"))),
    ("pending_action", ((0, "None"), (1, "Submit"), (2, "Amend"), (3, "Cancel"))),
    ("liquidity_role", ((0, "Maker"), (1, "Taker"))),
    ("report_mode", ((0, "Incremental"), (1, "Cumulative"))),
    ("instrument_kind", ((0, "Spot"), (1, "Position"))),
    ("fee_basis", ((0, "QuoteNotional"), (1, "BaseQuantity"), (2, "NativePerLot"))),
)


def _orders():
    return _soa(ORDER_SCHEMA, dict(
        command_ids=[(ORDER, ORDER, 1, 1)], command_ids_valid=[(True,) * 4],
        command_keys=[(0, 2)], command_keys_valid=[(True, True)],
        command_times=[(AT, 0)], command_times_valid=[(True, False)],
        command_counts=[(1000, 10000)], command_counts_valid=[(True, True)],
        command_codes=[(0, 0, 1, 1)], command_codes_valid=[(True,) * 4],
        command_sides=[1], command_sides_valid=[True],
        command_flags=[(False, False)], command_flags_valid=[(True, True)],
        order_ids=[(ORDER, 1, 1, 0, 0, 10)],
        order_ids_valid=[(True, True, True, False, False, True)],
        order_keys=[(0, 2)], order_quantities=[(1000, 1000, 1000, 0, 0, 0, 0, 1000)],
        order_quantities_valid=[(True,) * 8], order_terms=[(1000, 10000)],
        order_terms_valid=[(True, True)], order_times=[(0, AT, AT, AT)],
        order_times_valid=[(False, True, True, True)], order_codes=[(0, 1, 1, 4, 0, 0)],
        order_codes_valid=[(True,) * 6], order_sides=[1], order_flags=[(False, False)],
        instrument_revisions=[1, 1, 1],
        instrument_keys=[(0, 1, 0, 0), (1, 0, 0, 0), (2, 0, 0, 1)],
        instrument_keys_valid=[(True, True, True, False), (True, False, False, True),
                               (True, False, False, True)], instrument_kinds=[0, 1, 1],
        instrument_counts=[(1, 100000, 0, 0, 250000), (1, 100000, 0, 0, 250000),
                           (1, 100000, 0, 0, 12500)],
        instrument_counts_valid=[(True, True, True, False, True)] * 3,
        instrument_quantum_coefficients=[(1, 1)] * 3,
        instrument_quantum_valid=[(True, True)] * 3, instrument_quantum_scales=[(2, 3)] * 3,
        instrument_fee_symbols=[2, 2], instrument_fee_currencies=[2, 2],
        instrument_fee_codes=[(0, 0), (1, 0)], instrument_fee_counts=[(4, 0), (4, 0)],
        instrument_fee_counts_valid=[(True, True)] * 2, instrument_fee_rate_scales=[4, 4],
        report_ids=[(1, ORDER, 1, ORDER, 1, 0), (2, ORDER, 1, ORDER, 1, 2)],
        report_ids_valid=[(True, True, True, True, True, False), (True,) * 6],
        report_keys=[(2, 0)] * 2, report_keys_valid=[(True, True)] * 2,
        report_times=[(AT, AT, AT)] * 2,
        report_quantities=[(1000, 0, 1000, 0, 0), (1000, 1000, 0, 0, 1000)],
        report_quantities_valid=[(True,) * 5] * 2, report_fill_delta_lots=[0, 1000],
        report_fill_price_ticks=[0, 10000], report_fill_price_valid=[False, True],
        report_codes=[(1, 0), (3, 1)], report_codes_valid=[(True, False), (True, True)],
        report_sides=[1, 1], report_sides_valid=[True, True],
        report_fee_report_ids=[2], report_fee_currencies=[2], report_fee_counts=[4000000],
        account_operation_ptr=[0], definition_keys=[0, 1, 2], definition_ids=[1, 1, 1],
        definition_times=[(0, 0)] * 3, definition_tick_multiples=[1, 1, 1],
        report_definitions=[(1, 1), (2, 1)],
    ), schema_version=1, profile_revision=1, report_mode_code=0, report_mode="Incremental",
        maximum_orders=16, maximum_reports_per_order=16, maximum_commands_per_callback=4,
        submit_latency_ns=0, cancel_latency_ns=0, amend_latency_ns=0, feedback_latency_ns=0,
        command_count=1, order_count=1, instrument_count=3, report_count=2,
        original_fill_count=1, correction_count=0, rejected_count=0, callback_failed=False,
        reports_available=True, account_report_count=0, delivered_account_report_count=0,
        command_early_rejections=[None], report_reasons=[None, None],
        instrument_quantum_exact=["0.01", "0.001"] * 3, fee_rate_exact=["0.0004", "0.0004"],
        definition_aliases=["symbol:0", "symbol:1", "symbol:2"], enum_schema=ENUM_SCHEMA,
        algorithms=None, packages=None, liquidity=None, business_responses=None, report_frontiers=None)


# at, kind, event, USDT available/locked, USD available/reserved/receivable,
# position lots, USD NAV. These are literal checkpoints, not journal reduction.
CHECKPOINTS = (
    (0, 0, 0, 2000000000000, 0, 0, 0, 0, 0, 20020.0),
    (2 * MS, 1, 900000032, 1900000000000, 100000000000, 0, 0, 0, 0, 20020.0),
    (3 * MS, 1, 900000033, 1900000000000, 0, 0, 0, 100100000000, 0, 20020.0),
    (4 * MS, 1, 900000034, 1900000000000, 0, 100100000000, 0, 0, 0, 20020.0),
    (4 * MS, 4, 0, 1900000000000, 0, 100100000000, 0, 0, 0, 20020.0),
    (5 * MS, 1, 101, 1900000000000, 0, 100100000000, 0, 0, 0, 20020.0),
    (AT, 1, 102, 1900000000000, 0, 100100000000, 0, 0, 0, 20020.0),
    (AT, 1, EVENT + 1, 1900000000000, 0, 100096000000, 4000000, 0, 0, 20020.0),
    (AT, 1, EVENT + 2, 1900000000000, 0, 100096000000, 0, 0, 1000, 20019.96),
    (AT, 4, 0, 1900000000000, 0, 100096000000, 0, 0, 1000, 20019.96),
    (AT, 5, 0, 1900000000000, 0, 100096000000, 0, 0, 1000, 20019.96),
)


def _history():
    rows = {name: [] for name, *_ in HISTORY_LAYOUT}
    for name in ("account_offsets", "wallet_offsets", "position_offsets", "price_offsets"):
        rows[name] = [0]
    for at, kind, event, usdt, locked, usd, reserved, receivable, lots, nav in CHECKPOINTS:
        economic = HOUR if event == 102 else at
        rows["clocks"].append((at, economic, at, at))
        if 900000032 <= event <= 900000034:
            identity = (event, 121166, event - 900000031)
        elif event in (101, 102):
            identity = (event, 16602, event)
        else:
            identity = (event, EVENT, event - EVENT) if event else (0, 0, 0)
        rows["identities"].append(identity)
        rows["kinds"].append(kind)
        rows["nav"].append(nav)
        rows["valid"].append(True)
        rows["account_ids"].append(0)
        rows["account_nav"].append(nav)
        rows["account_valid"].append(True)
        rows["account_offsets"].append(len(rows["account_ids"]))
        rows["wallet_keys"].extend(((0, 0), (0, 2)))
        rows["wallet_counts"].extend(((usdt, 0, locked, 0, 0, 0, 0),
                                      (usd, reserved, 0, 0, 0, receivable, 0)))
        rows["wallet_offsets"].append(len(rows["wallet_keys"]))
        if lots:
            rows["position_keys"].append((0, 1))
            rows["position_lots"].append(lots)
            rows["position_basis"].append(100.0)
            rows["position_value"].append(0.0)
            rows["position_valid"].append(True)
        rows["position_offsets"].append(len(rows["position_lots"]))
        rows["flow_counts"].append(0)
        rows["price_keys"].extend(((0, 0), (0, 1), (0, 2), (1, 0), (1, 1)))
        rows["price_values"].extend((1.001, 2002.0, 1.0, 2000.0, 100.0))
        rows["price_clocks"].extend(((0, 0, 3 * HOUR),) * 4
                                   + ((HOUR, AT, 3 * HOUR) if at >= AT else (0, 0, 3 * HOUR),))
        rows["price_revisions"].extend((0, 0, 0, 0, 1 if at >= AT else 0))
        rows["price_offsets"].append(len(rows["price_values"]))
    return NS(schema_version=1, complete=False, issues=[[] for _ in CHECKPOINTS], **{
        name: _frozen(rows[name], dtype, width) for name, dtype, width in HISTORY_LAYOUT})


def _native():
    n = NS(schema_version=1, status="COMPLETE", nav=20019.96, collateral_adjusted_value=20019.96,
        valuation_issues=[], risk_discrepancies=[], accepted_operations=6, duplicate_operations=0,
        posting_count=11, audit_posting_rows=11, last_committed_operation=OP + 5,
        bar_controller=_controller(), order_execution=_orders(), observation_history=_history(),
        risk_summary=None, carry_visited=5, carry_observations=1, carry_shortfalls=0,
        carry_rejected=0, carry_pending_events=0, lifecycle_status="NO_OUTSTANDING_OBLIGATIONS",
        carry_outstanding=[], product_status=[], product_risk_as_of=None,
        product_risk_event_id=None, product_risk_base_nav=None,
        withdrawable_status="UNAVAILABLE_WITHOUT_QUALIFIED_RISK_PROFILE",
        available_margin_status="UNAVAILABLE_WITHOUT_QUALIFIED_RISK_PROFILE",
        fx_validity_schema=[
            ("fx_validity_ids", "uint64", ["asset", "event_id", "source_id", "source_sequence"]),
            ("fx_validity_metadata", "int64", ["economic_at", "available_at", "received_at", "revision", "invalid_reason"]),
        ])
    for dtype, names in (
        ("int64", "reservation_metadata reservation_resources capital_flows transfer_claims "
         "fx_validity_metadata product_trace_metadata product_pending_claims product_risk_metadata product_profile_metadata"),
        ("uint64", "reservation_metadata_u64 fx_validity_ids product_scenario_ids"),
        ("uint32", "product_basis_keys risk_unit_keys"),
        ("float64", "risk_unit_values product_trace_basis product_trade_basis product_risk_values "
         "product_scenario_values product_profile_strike"),
        ("bool", "risk_unit_valid product_risk_valid product_scenario_valid"),
    ):
        for name in names.split():
            setattr(n, name, _frozen((), dtype))
    for name, dtype, values in (
        ("balance_keys", "uint32", [(0, 0), (0, 2)]),
        ("balance_counts", "int64", [(1900000000000, 0, 0, 0, 0, 0, 0), (100096000000, 0, 0, 0, 0, 0, 0)]),
        ("liquidity_counts", "int64", [(1900000000000, 1900000000000, 0, 0, 0), (100096000000, 100096000000, 0, 0, 0)]),
        ("carry_liquidity", "int64", [(0, 0, 1900000000000, 0, 0, 0, 0, 0, 0, 0),
                                      (0, 2, 100096000000, 0, 0, 0, 0, 0, 0, 0)]),
        ("position_keys", "uint32", [(0, 1)]), ("position_lots", "int64", [1000]),
        ("position_basis", "float64", [100.0]), ("position_realized_counts", "int64", [0]),
        ("position_posting_keys", "int64", [(OP + 5, EVENT + 2, AT, AT, 0, 1)]),
        ("position_posting_lots", "int64", [(0, 1000)]),
        ("position_posting_basis", "float64", [(0.0, 100.0)]),
        ("account_ids", "uint32", [0]), ("account_nav", "float64", [20019.96]),
        ("account_nav_valid", "bool", [True]),
        ("posting_metadata", "int64", [(op, event, at, at, 0, currency, bucket)
                                       for op, event, at, currency, bucket, _, _ in POSTINGS]),
        ("posting_counts", "int64", [(before, after) for *_, before, after in POSTINGS]),
        ("carry_trace", "int64", [
            (900000032, 2 * MS, 2 * MS, 0, 0, 0, 100000000000, 100000000000, 0),
            (900000033, 3 * MS, 3 * MS, 0, 2, 100000000000, 100100000000, 100000000000, 0),
            (900000034, 4 * MS, 4 * MS, 0, 2, 0, 100100000000, 0, 0),
            (101, 5 * MS, 5 * MS, -1, -1, 0, 0, 0, 1),
            (102, HOUR, AT, -1, -1, 0, 0, 0, 1),
        ]),
    ):
        setattr(n, name, _frozen(values, dtype))
    return n


def result(name="paid_open"):
    """Use the actual cold public adapter; no endpoint, engine or simulator."""
    if name != "paid_open":
        raise ValueError("only authored paid_open is supported")
    from quantbt.backends.financial_replay_adapter import adapt_native_financial_result
    from .controller_controls import build_request
    from .controller_output_reports import metadata_values

    request = build_request("paid_open")
    return adapt_native_financial_result(request, _native(),
        extra_metadata=metadata_values(request))


def write_paid_open_packet(path, *, request_sha256):
    """Publish the full authored public result using unchanged shared custody."""
    return output.write_packet(path, result(), request_sha256=request_sha256,
                               provenance=PROVENANCE)
