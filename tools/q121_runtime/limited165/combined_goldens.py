"""Literal synthetic D04 output; no matcher, account, engine, or native imports.

The positive target is 6,000 algorithm lots plus 4,000 package lots from one
10,000-lot opportunity. At price 2 and quantum .0001, the two spot exchanges
cost 12,000 and 8,000 quote counts. The package's 2,000-lot remainder reserves
4,000 counts until its deadline cancel becomes effective at 92.

Layouts are transcribed from rust/native_event/src/order_output/{commands,
orders,instruments,reports,account,rules,algorithms,packages}.rs and
financial_{output,observations}.rs, independently of combined_oracle.py.
Generated event IDs/ordinals below are synthetic labels, not predicted native
dispatch ordinals. Packing helpers only encode these authored facts.

Order fills publish financial effects through
order reports (orders/{fills,financial,reports}.rs), not standalone account
reports (orders/account_feedback.rs). The request has no standalone financial
operations. Its empty account-report roster is therefore intentional. The
oracle must not require fill operation IDs there. Do not invent account reports
to obtain PASS. The oracle independently joins every actual fill to its journal.

At time 5 the pre-acceptance wallet recurs after release. The oracle preserves
compatible monotone journal prefixes rather than greedily skipping an event.
"""
from types import SimpleNamespace as NS

import numpy as np

__all__ = ("d04_result", "write_d04_packet")
_OP = 1 << 61
_EVENT = 1 << 57


def _schema(*rows):
    return tuple((name, dtype, len(columns.split()), tuple(columns.split()))
                 for name, dtype, columns in rows)


def _masked(schema, names):
    masks = set(names.split())
    return tuple(entry for row in schema for entry in (
        (row, (row[0] + "_valid", "bool", row[2], row[3]))
        if row[0] in masks else (row,)))


ORDER_SCHEMA = (
    _masked(_schema(
        ("command_ids", "uint64", "command_id order_id task_id revision_id"),
        ("command_keys", "uint32", "account symbol"),
        ("command_times", "int64", "requested_at expires_at"),
        ("command_counts", "int64", "demand_count price_ticks"),
        ("command_codes", "uint8", "command_kind demand_unit style tif"),
        ("command_sides", "int8", "side"),
        ("command_flags", "bool", "reduce_only post_only"),
    ), "command_ids command_keys command_times command_counts command_codes command_sides command_flags")
    + _masked(_schema(
        ("order_ids", "uint64", "order_id task_id revision_id reservation_id pending_command_id terminal_economic_ordinal"),
        ("order_keys", "uint32", "account symbol"),
        ("order_quantities", "int64", "original_total accepted_total filled leaves working pending_submission terminal_remainder actual_fill_lots"),
        ("order_terms", "int64", "demand_count price_ticks"),
        ("order_times", "int64", "expires_at terminal_economic_at terminal_available_at terminal_received_at"),
        ("order_codes", "uint8", "demand_unit style tif lifecycle pending_action terminal_reason"),
        ("order_sides", "int8", "side"),
        ("order_flags", "bool", "reduce_only post_only"),
        ("reserve_ids", "uint64", "order_id reservation_id"),
        ("reserve_currencies", "uint32", "currency"),
        ("reserve_counts", "int64", "count"),
    ), "order_ids order_quantities order_terms order_times order_codes reserve_ids")
    + _masked(_schema(
        ("instrument_revisions", "uint64", "definition_revision"),
        ("instrument_keys", "uint32", "symbol base quote instrument"),
        ("instrument_kinds", "uint8", "instrument_kind"),
        ("instrument_counts", "int64", "minimum_lots maximum_lots minimum_quote_notional_count lower_price_ticks upper_price_ticks"),
    ), "instrument_keys instrument_counts")
    + _schema(
        ("instrument_quantum_coefficients", "int64", "price_quantum quantity_quantum"),
        ("instrument_quantum_valid", "bool", "price_quantum quantity_quantum"),
        ("instrument_quantum_scales", "uint32", "price_quantum quantity_quantum"),
    )
    + _masked(_schema(
        ("instrument_fee_symbols", "uint32", "symbol"),
        ("instrument_fee_currencies", "uint32", "currency"),
        ("instrument_fee_codes", "uint8", "liquidity_role fee_basis"),
        ("instrument_fee_counts", "int64", "rate_coefficient minimum_count"),
        ("instrument_fee_rate_scales", "uint32", "rate_scale"),
    ), "instrument_fee_counts")
    + _masked(_schema(
        ("report_ids", "uint64", "report_id order_id task_id command_id revision_id execution_detail_watermark"),
        ("report_keys", "uint32", "symbol account"),
        ("report_times", "int64", "economic_at available_at received_at"),
        ("report_quantities", "int64", "accepted_count filled_count working_count terminal_unfilled_count actual_fill_lots"),
        ("report_fill_delta_lots", "int64", "fill_delta_lots"),
    ), "report_ids report_keys report_quantities")
    + _schema(
        ("report_fill_price_ticks", "int64", "fill_price_ticks"),
        ("report_fill_price_valid", "bool", "fill_price_ticks"),
    )
    + _masked(_schema(
        ("report_codes", "uint8", "report_kind liquidity_role"),
        ("report_sides", "int8", "side"),
        ("report_fee_report_ids", "uint64", "report_id"),
        ("report_fee_currencies", "uint32", "currency"),
        ("report_fee_counts", "int64", "count"),
    ), "report_codes report_sides")
    + _schema(
        ("account_report_ids", "uint64", "report_id source_event_id"),
        ("account_report_times", "int64", "economic_at available_at received_at"),
        ("account_operation_ptr", "uint64", "offset"),
        ("account_operation_ids", "uint64", "operation_id"),
        ("account_report_delivered", "bool", "delivered"),
        ("definition_keys", "uint32", "symbol"),
        ("definition_ids", "uint64", "definition_revision"),
        ("definition_times", "int64", "effective_at available_at"),
        ("definition_tick_multiples", "int64", "price_tick_multiple"),
        ("report_definitions", "uint64", "report_id definition_revision"),
        ("fee_volume_keys", "uint32", "account currency"),
        ("fee_volume_counts", "int64", "committed_gross_quote_count"),
    )
)

ALGORITHM_SCHEMA = _schema(
    ("task_ids", "uint64", "policy_id profile_revision task_id order_id_base command_id_base target_revision"),
    ("task_times", "int64", "starts_at submit_at deadline_at known_at as_of"),
    ("task_time_valid", "bool", "starts_at submit_at deadline_at known_at as_of"),
    ("task_values", "int64", "original_target_count known_filled_count known_entry_fill_lots known_working_count known_pending_count known_unreleased_count known_terminal_unfilled_count known_exit_fill_lots known_open_protection_lots known_virtual_protection_lots known_exit_committed_lots known_pending_protection_lots actual_filled_count actual_entry_fill_lots actual_exit_fill_lots actual_working_count actual_pending_count actual_unreleased_count actual_terminal_unfilled_count action_count"),
    ("trace_ids", "uint64", "policy_id order_id command_id report_id"),
    ("trace_id_valid", "bool", "policy_id order_id command_id report_id"),
    ("trace_values", "int64", "at price_ticks auxiliary_ticks source_known_at reference_level quote_age_ns"),
    ("trace_valid", "bool", "at price_ticks auxiliary_ticks source_known_at reference_level quote_age_ns"),
    ("child_ids", "uint64", "policy_id order_id"),
    ("child_values", "int64", "accepted_count filled_count actual_fill_lots working_count committed_count"),
)
PACKAGE_SCHEMA = _schema(
    ("package_ids", "uint64", "package_id profile_revision account"),
    ("package_values", "int64", "starts_at deadline_at as_of target_units actual_matched_units known_matched_units steps trace_dropped actor_at physical_observed_at adverse_completion_paths rejected_completion_paths"),
    ("package_flags", "bool", "quantity_complete lifecycle_complete sweep_complete sweep_specified stopped failed pending_atomic actor_at_valid physical_observed_at_valid"),
    ("package_risk", "float64", "actual_residual actor_known_residual projected_residual absolute_residual_seconds peak_residual unknown_seconds adverse_residual_min adverse_residual_max"),
    ("package_risk_valid", "bool", "actual_residual actor_known_residual projected_residual absolute_residual_seconds peak_residual unknown_seconds adverse_residual_min adverse_residual_max"),
    ("leg_ids", "uint64", "package_id node_id"),
    ("leg_values", "int64", "requested_count actual_filled_count actual_fill_lots working_count pending_count terminal_count attempts allocated_resource_count"),
    ("balance_ids", "uint64", "package_id account currency"),
    ("balance_counts", "int64", "available reserved locked principal interest receivable payable"),
    ("trace_ids", "uint64", "package_id node_id order_id"),
    ("trace_valid", "bool", "package_id node_id order_id"),
    ("trace_values", "int64", "at count"),
    ("mandate_ids", "uint64", "factor_id factor_unit_code risk_currency"),
    ("mandate_values", "float64", "target tolerance exposure_per_lot"),
    ("mandate_clocks", "int64", "factor_economic_at factor_available_at maximum_age_ns"),
    ("mandate_valid", "bool", "has_hedge_mandate"),
    ("match_ids", "uint64", "package_id source_event_id quote_id"),
    ("match_valid", "bool", "package_id source_event_id quote_id"),
    ("match_values", "int64", "actual_units economic_at available_at"),
)

HISTORY_LAYOUT = (
    ("clocks", "int64", 4), ("identities", "uint64", 3), ("kinds", "uint8", 1),
    ("nav", "float64", 1), ("valid", "bool", 1), ("account_offsets", "int64", 1),
    ("account_ids", "uint32", 1), ("account_nav", "float64", 1), ("account_valid", "bool", 1),
    ("wallet_offsets", "int64", 1), ("wallet_keys", "uint32", 2), ("wallet_counts", "int64", 7),
    ("position_offsets", "int64", 1), ("position_keys", "uint32", 2), ("position_lots", "int64", 1),
    ("position_basis", "float64", 1), ("position_value", "float64", 1), ("position_valid", "bool", 1),
    ("flow_counts", "uint64", 1), ("price_offsets", "int64", 1), ("price_keys", "uint32", 2),
    ("price_clocks", "int64", 3), ("price_revisions", "uint64", 1), ("price_values", "float64", 1),
)


def _frozen(values, dtype, width=1, *, matrix=False):
    raw = np.asarray(values, dtype=dtype).reshape(-1)
    if raw.size % width:
        raise ValueError("literal row width differs")
    array = np.frombuffer(raw.tobytes(), dtype=dtype)
    return array.reshape(-1, width) if matrix else array


def _soa(schema, rows, **metadata):
    if set(rows) - {name for name, *_ in schema}:
        raise ValueError("unknown literal getter")
    return NS(array_schema=schema, **metadata, **{
        name: _frozen(rows.get(name, ()), dtype, width)
        for name, dtype, width, _ in schema
    })


# Each tuple is (available quote, reserved quote, acquired base). These are
# authored checkpoints, not a reduction of orders, reports, or journal rows.
_WALLETS = ((1000000, 0, 0), (988000, 12000, 0), (988000, 0, 6000),
            (976000, 12000, 6000), (976000, 4000, 10000), (980000, 0, 10000))
# (sampled time, kind, synthetic generated offset / external event ID, wallet).
_HISTORY_ROWS = (
    (0, 0, 0, 0),
    (2, 1, 1, 0), (2, 1, 2, 1), (2, 1, 3, 1),
    (3, 1, 510001, 2), (3, 1, 4, 2), (3, 4, 0, 2),
    (5, 1, 5, 2), (5, 1, 6, 3), (5, 1, 7, 3),
    (5, 1, 8, 4), (5, 1, 9, 4), (6, 4, 0, 4),
    (89, 4, 0, 4), (90, 1, 10, 4), (92, 1, 11, 5),
    (92, 1, 12, 5), (93, 4, 0, 5), (100, 5, 0, 5),
)


def _history():
    rows = {name: [] for name, *_ in HISTORY_LAYOUT}
    for name in ("account_offsets", "wallet_offsets", "position_offsets", "price_offsets"):
        rows[name] = [0]
    for at, kind, event, state in _HISTORY_ROWS:
        rows["clocks"].append((at, at, at, at))
        rows["identities"].append((510001, 511, 0) if event == 510001 else
                                  (_EVENT + event, (1 << 63) | (_EVENT + event), 0)
                                  if kind == 1 else (0, 0, 0))
        rows["kinds"].append(kind)
        rows["nav"].append(100.0)
        rows["valid"].append(True)
        rows["account_ids"].append(0)
        rows["account_nav"].append(100.0)
        rows["account_valid"].append(True)
        rows["account_offsets"].append(len(rows["account_ids"]))
        available, reserved, base = _WALLETS[state]
        rows["wallet_keys"].append((0, 0))
        rows["wallet_counts"].append((available, reserved, 0, 0, 0, 0, 0))
        if base:
            rows["wallet_keys"].append((0, 1))
            rows["wallet_counts"].append((base, 0, 0, 0, 0, 0, 0))
        rows["wallet_offsets"].append(len(rows["wallet_keys"]))
        rows["position_offsets"].append(0)
        rows["flow_counts"].append(0)
        rows["price_keys"].extend(((0, 0), (0, 1), (0, 2)))
        rows["price_clocks"].extend(((0, 0, 1000),) * 3)
        rows["price_revisions"].extend((0, 0, 0))
        rows["price_values"].extend((1.0, 2.0, 1.0))
        rows["price_offsets"].append(len(rows["price_keys"]))
    buffers = {name: _frozen(rows[name], dtype, width, matrix=width > 1)
               for name, dtype, width in HISTORY_LAYOUT}
    issues = [[] for _ in _HISTORY_ROWS]
    wrapper = NS(header=dict(schema_version=1, complete=True, issues=issues), buffers=buffers)
    alias = NS(schema_version=1, complete=True, issues=[[] for _ in _HISTORY_ROWS],
               **{name: value.reshape(-1) for name, value in buffers.items()})
    return wrapper, alias


def _algorithm():
    return _soa(ALGORITHM_SCHEMA, dict(
        task_ids=[(1, 1, 77, 10000, 10000, 1)], task_times=[(2, 2, 90, 3, 100)],
        task_time_valid=[(True,) * 5],
        task_values=[(6000, 6000, 6000, 0, 0, 0, 0, 0, 0, 0, 0, 0,
                      6000, 6000, 0, 0, 0, 0, 0, 1)],
        child_ids=[(1, 10000)], child_values=[(6000, 6000, 6000, 0, 0)],
        trace_ids=[(1, 10000, 10000, 0), (1, 10000, 0, 1), (1, 10000, 0, 2)],
        trace_id_valid=[(True, True, True, False), (True, True, False, True),
                        (True, True, False, True)],
        trace_values=[(2, 0, 0, 0, 0, 0), (2, 0, 0, 0, 0, 0), (3, 0, 0, 0, 0, 0)],
        trace_valid=[(True, False, False, False, False, False)] * 3,
    ), schema_version=1, audit_available=True, locus=["client"], quantity_unit=["lots"],
        policy_kind=["visible_slicing"], known_status=["Complete"], actual_status=["COMPLETE"],
        reasons=[None], trace_dropped=[0], child_roles=["Entry"],
        trace_kinds=["command", "report", "report"],
        trace_descriptions=["Place 10000", "Accepted 1", "Filled 2"])


def _package():
    return _soa(PACKAGE_SCHEMA, dict(
        package_ids=[(1, 1, 0)], package_values=[(5, 90, 100, 1, 0, 0, 2, 0, 92, 0, 0, 0)],
        package_flags=[(False, False, False, False, True, False, False, True, False)],
        package_risk=[(0.0,) * 8],
        package_risk_valid=[(False,) * 8],
        leg_ids=[(1, 1)], leg_values=[(6000, 4000, 4000, 0, 0, 2000, 1, 0)],
        balance_ids=[(1, 0, 0), (1, 0, 1)],
        balance_counts=[(980000, 0, 0, 0, 0, 0, 0), (10000, 0, 0, 0, 0, 0, 0)],
        trace_ids=[(1, 1, 100000), (1, 1, 100000)], trace_valid=[(True,) * 3] * 2,
        trace_values=[(5, 6000), (90, 0)], mandate_ids=[(0, 0, 0)],
        mandate_values=[(0.0, 0.0, 0.0)], mandate_clocks=[(0, 0, 0)], mandate_valid=[False],
    ), schema_version=1, audit_available=True, policies=["concurrent_best_effort"], loci=["client"],
        reasons=["PACKAGE_DEADLINE"], adverse_status=["NOT_CONFIGURED"],
        leg_dispositions=["TERMINAL_PARTIAL"], leg_units=["lots"],
        trace_kinds=["TRADE_REQUEST", "CANCEL_REQUEST"], trace_reasons=[None, None])


def _orders():
    # No Submitted/CancelPending report is manufactured: Rust publishes the
    # acceptance, two actual fills, and effective cancellation in this case.
    return _soa(ORDER_SCHEMA, dict(
        command_ids=[(10000, 10000, 77, 1), (100000, 100000, 1, 1), (100006, 100000, 0, 0)],
        command_ids_valid=[(True,) * 4, (True,) * 4, (True, True, False, False)],
        command_keys=[(0, 0)] * 3, command_keys_valid=[(True, True)] * 2 + [(False, False)],
        command_times=[(2, 0), (5, 0), (90, 0)], command_times_valid=[(True, False)] * 3,
        command_counts=[(6000, 2), (6000, 2), (0, 0)],
        command_counts_valid=[(True, True)] * 2 + [(False, False)],
        command_codes=[(0, 0, 1, 0), (0, 0, 1, 0), (1, 0, 0, 0)],
        command_codes_valid=[(True,) * 4, (True,) * 4, (True, False, False, False)],
        command_sides=[1, 1, 0], command_sides_valid=[True, True, False],
        command_flags=[(False, False)] * 3,
        command_flags_valid=[(True, True)] * 2 + [(False, False)],
        order_ids=[(10000, 77, 1, 0, 0, 16), (100000, 1, 1, 0, 0, 64)],
        order_ids_valid=[(True, True, True, False, False, True)] * 2,
        order_keys=[(0, 0)] * 2, order_sides=[1, 1], order_flags=[(False, False)] * 2,
        order_terms=[(6000, 2)] * 2, order_terms_valid=[(True, True)] * 2,
        order_quantities=[(6000, 6000, 6000, 0, 0, 0, 0, 6000),
                          (6000, 6000, 4000, 2000, 0, 0, 2000, 4000)],
        order_quantities_valid=[(True,) * 8] * 2,
        order_times=[(0, 3, 3, 3), (0, 92, 92, 92)],
        order_times_valid=[(False, True, True, True)] * 2,
        order_codes=[(0, 1, 0, 4, 0, 0), (0, 1, 0, 4, 0, 2)], order_codes_valid=[(True,) * 6] * 2,
        instrument_revisions=[1], instrument_keys=[(0, 1, 0, 0)],
        instrument_keys_valid=[(True, True, True, False)], instrument_kinds=[0],
        instrument_counts=[(1, 10000000, 0, 1, 1000)], instrument_counts_valid=[(True,) * 5],
        instrument_quantum_coefficients=[(1, 1)], instrument_quantum_valid=[(True, True)],
        instrument_quantum_scales=[(0, 4)],
        report_ids=[(1, 10000, 77, 10000, 1, 0), (2, 10000, 77, 10000, 1, 2),
                    (3, 100000, 1, 100000, 1, 0), (4, 100000, 1, 100000, 1, 4),
                    (5, 100000, 1, 100006, 1, 4)],
        report_ids_valid=[(True,) * 5 + (False,), (True,) * 6,
                          (True,) * 5 + (False,), (True,) * 6, (True,) * 6],
        report_keys=[(0, 0)] * 5, report_keys_valid=[(True, True)] * 5,
        report_times=[(2, 2, 2), (3, 3, 3), (5, 5, 5), (5, 5, 5), (92, 92, 92)],
        report_quantities=[(6000, 0, 6000, 0, 0), (6000, 6000, 0, 0, 6000),
                           (6000, 0, 6000, 0, 0), (6000, 4000, 2000, 0, 4000),
                           (6000, 4000, 0, 2000, 4000)],
        report_quantities_valid=[(True,) * 5] * 5, report_fill_delta_lots=[0, 6000, 0, 4000, 0],
        report_fill_price_ticks=[0, 2, 0, 2, 0], report_fill_price_valid=[False, True, False, True, False],
        report_codes=[(1, 0), (3, 1), (1, 0), (3, 1), (7, 0)],
        report_codes_valid=[(True, False), (True, True), (True, False), (True, True), (True, False)],
        report_sides=[1] * 5, report_sides_valid=[True] * 5,
        account_operation_ptr=[0], definition_keys=[0], definition_ids=[1],
        definition_times=[(0, 0)], definition_tick_multiples=[1],
        report_definitions=[(1, 1), (2, 1), (3, 1), (4, 1), (5, 1)],
    ), schema_version=1, profile_revision=1, report_mode_code=0, report_mode="Incremental",
        maximum_orders=64, maximum_reports_per_order=64, maximum_commands_per_callback=64,
        submit_latency_ns=0, cancel_latency_ns=2, amend_latency_ns=0, feedback_latency_ns=0,
        command_count=3, order_count=2, instrument_count=1, report_count=5,
        original_fill_count=2, correction_count=0, rejected_count=0, callback_failed=False,
        reports_available=True, account_report_count=0, delivered_account_report_count=0,
        command_early_rejections=[None] * 3, report_reasons=[None] * 5,
        instrument_quantum_exact=["1", "0.0001"], fee_rate_exact=[], definition_aliases=["symbol:0"],
        enum_schema=[
            ("report_kind", [(0, "Submitted"), (1, "Accepted"), (2, "Rejected"), (3, "Filled"),
                             (4, "Corrected"), (5, "Reconciled"), (6, "CancelPending"),
                             (7, "Canceled"), (8, "AmendPending"), (9, "Amended"), (10, "Expired")]),
            ("command_kind", [(0, "Place"), (1, "Cancel"), (2, "Amend")]),
            ("demand_unit", [(0, "Lots"), (1, "TradeNotional"), (2, "FeeInclusive")]),
            ("style", [(0, "Market"), (1, "Limit")]),
            ("tif", [(0, "Gtc"), (1, "Ioc"), (2, "Fok"), (3, "Gtd")]),
            ("lifecycle", [(0, "Created"), (1, "Submitted"), (2, "Working"), (3, "PartiallyFilled"), (4, "Terminal")]),
            ("terminal_reason", [(0, "Filled"), (1, "Rejected"), (2, "Canceled"), (3, "Expired")]),
            ("pending_action", [(0, "None"), (1, "Submit"), (2, "Amend"), (3, "Cancel")]),
            ("liquidity_role", [(0, "Maker"), (1, "Taker")]),
            ("report_mode", [(0, "Incremental"), (1, "Cumulative")]),
            ("instrument_kind", [(0, "Spot"), (1, "Position")]),
            ("fee_basis", [(0, "QuoteNotional"), (1, "BaseQuantity"), (2, "NativePerLot")]),
        ], algorithms=_algorithm(), packages=_package(), liquidity=None)


# operation offset, clock, currency, bucket, before, after. Each operation is
# independent: reserve; release; fill; reserve; release; fill; reserve; release.
_POSTINGS = (
    (0, 2, 0, 0, 1000000, 988000), (0, 2, 0, 1, 0, 12000),
    (1, 3, 0, 0, 988000, 1000000), (1, 3, 0, 1, 12000, 0),
    (2, 3, 0, 0, 1000000, 988000), (2, 3, 1, 0, 0, 6000),
    (3, 5, 0, 0, 988000, 976000), (3, 5, 0, 1, 0, 12000),
    (4, 5, 0, 0, 976000, 988000), (4, 5, 0, 1, 12000, 0),
    (5, 5, 0, 0, 988000, 980000), (5, 5, 1, 0, 6000, 10000),
    (6, 5, 0, 0, 980000, 976000), (6, 5, 0, 1, 0, 4000),
    (7, 92, 0, 0, 976000, 980000), (7, 92, 0, 1, 4000, 0),
)


def d04_result():
    """Fresh COMPLETE synthetic getter tree, with bytes-backed readonly arrays."""
    history, alias = _history()
    native = NS(schema_version=1, status="COMPLETE", nav=100.0, collateral_adjusted_value=100.0,
                valuation_issues=[], risk_discrepancies=[], accepted_operations=8, duplicate_operations=0,
                posting_count=16, audit_posting_rows=16, last_committed_operation=_OP + 7,
                order_execution=_orders(), observation_history=alias, risk_summary=None,
                carry_visited=0, carry_observations=0, carry_shortfalls=0, carry_rejected=0,
                carry_pending_events=0, lifecycle_status="NO_OUTSTANDING_OBLIGATIONS", carry_outstanding=[],
                product_status=[], product_risk_as_of=None, product_risk_event_id=None, product_risk_base_nav=None,
                withdrawable_status="UNAVAILABLE_WITHOUT_QUALIFIED_RISK_PROFILE",
                available_margin_status="UNAVAILABLE_WITHOUT_QUALIFIED_RISK_PROFILE",
                fx_validity_schema=[
                    ("fx_validity_ids", "uint64", ["asset", "event_id", "source_id", "source_sequence"]),
                    ("fx_validity_metadata", "int64", ["economic_at", "available_at", "received_at", "revision", "invalid_reason"]),
                ])
    for dtype, names in (
        ("int64", "position_lots position_realized_counts position_posting_keys position_posting_lots "
         "reservation_metadata reservation_resources capital_flows transfer_claims carry_trace carry_liquidity "
         "fx_validity_metadata product_trace_metadata product_pending_claims product_risk_metadata product_profile_metadata"),
        ("uint64", "reservation_metadata_u64 fx_validity_ids product_scenario_ids"),
        ("uint32", "position_keys product_basis_keys risk_unit_keys"),
        ("float64", "position_basis position_posting_basis risk_unit_values product_trace_basis product_trade_basis "
         "product_risk_values product_scenario_values product_profile_strike"),
        ("bool", "risk_unit_valid product_risk_valid product_scenario_valid"),
    ):
        for name in names.split():
            setattr(native, name, _frozen((), dtype))
    for name, dtype, values in (
        ("balance_keys", "uint32", [(0, 0), (0, 1)]),
        ("balance_counts", "int64", [(980000, 0, 0, 0, 0, 0, 0), (10000, 0, 0, 0, 0, 0, 0)]),
        ("liquidity_counts", "int64", [(980000, 980000, 0, 0, 0), (10000, 10000, 0, 0, 0)]),
        ("carry_liquidity", "int64", [(0, 0, 980000, 0, 0, 0, 0, 0, 0, 0),
                                      (0, 1, 10000, 0, 0, 0, 0, 0, 0, 0)]),
        ("account_ids", "uint32", [0]), ("account_nav", "float64", [100.0]),
        ("account_nav_valid", "bool", [True]),
        ("posting_metadata", "int64", [(_OP + op, _OP + op, at, at, 0, currency, bucket)
                                       for op, at, currency, bucket, _, _ in _POSTINGS]),
        ("posting_counts", "int64", [(before, after) for *_, before, after in _POSTINGS]),
    ):
        setattr(native, name, _frozen(values, dtype))
    return NS(native=native, metadata=dict(evidence="LITERAL_SYNTHETIC_D04_NOT_NATIVE"),
              observation_history=history, exception=None, capture_errors=[])


def write_d04_packet(output):
    """After parent seal only: use shared custody and return (request, ColdPacket)."""
    from .combined_requests import build, identity
    from .packets import read_packet, write_packet

    request = build("D04")
    receipt = write_packet(output, d04_result(),
                           binding=dict(case_id="D04", request_sha256=identity(request)),
                           provenance=dict(kind="synthetic_test", fixture="literal_d04_v1"))
    return request, read_packet(output, manifest_sha256=receipt["manifest_sha256"])
