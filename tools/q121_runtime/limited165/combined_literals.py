"""Reviewed source literals for combined output, never a payload witness.

Only fixed schemas and complete finite label catalogs are narrowed. Layout has
length domains, not literal-equality domains: values are still captured in full.
Counts, dynamic diagnostics, Debug payloads, unknowns and error domains stay as
declared by the parent. This is not completion, scheduler or native admission.
"""
from dataclasses import replace
import hashlib
from pathlib import Path
from types import MappingProxyType

from .actual_domains import domain
from .wire_capture import CapturePlan
from .wire_schema import Layout, need

ROOT = Path(__file__).resolve().parents[3]
_NATIVE = "rust/native_event/src/"
_ORDER = _NATIVE + "order_output/"
_ENGINE = "rust/crates/quantbt-engine/src/"
_PACKAGE = _ENGINE + "account/carry/orders/packages/"
_WIRE = "tools/q121_runtime/limited165/"

# A new catalog requires review, not a digest refresh or a live getter call.
SOURCE_PINS = MappingProxyType({
    _WIRE + "actual_domains.py": "70d2fc2b8fc7932d075a2bb727da1a090c2e7ba5af7279eb3ab183f619f4f78a",
    _WIRE + "wire_schema.py": "cd3eb24cf0a20a368c80738ce7f97c384800be19aecf91c44a8b4ffd287b058a",
    _WIRE + "wire_capture.py": "e93517332816dec21ea8aebbb5a9e8f19e5673a4b04889b2d92329a3f7731908",
    _WIRE + "actual_roster.json": "e233ceab6b24648d800fc13122366f0238dc4ed5f5be3baf56c380f825419faa",
    _NATIVE + "order_output.rs": "f04c4b990628a683fb97f87e7473bec776c2a9b7aaeee2fe70665740ed6f0888",
    _ORDER + "execution.rs": "9d07d283f4df64b15761ea853d50bdca0be27793427ecec35aa9a2492ad7096f",
    _ORDER + "execution_api.rs": "a29d3485ccc65a65a08126a30901069db02e7cd3cffaab351aa0339e2048c318",
    _ORDER + "commands.rs": "17427cfc98f0476e16b28f9b28b3e2184b0ebd4111272b2ccf0f64e27f4f1bbe",
    _ORDER + "orders.rs": "c89116af543fad3322e729e321eecb30200e7629b9c8629ee147e9bc127c5066",
    _ORDER + "instruments.rs": "e1a16e0fda5b22fa8cc8ba1b66963394e66287e01b5e3ea3ced06127abe19bab",
    _ORDER + "reports.rs": "a5c82944beb79bf805d31a037e54a86a873671cc2d5b393693d509f0c99e16e0",
    _ORDER + "account.rs": "9e26cd973983d18c9380eb011c7ab75c41b8bff6482c125eada5e70a6455950f",
    _ORDER + "rules.rs": "4e3d4c0e115f2c2ed8967f9a8aff1798c2dbfe1f9e6faa5de62f60985b167187",
    _ORDER + "codes.rs": "044d08f5584a5d91c7e6be4aa32653ee595cb7881d81824df5627c952cc21053",
    _ORDER + "algorithms.rs": "281ea6f0d0574d4cd776de88bcaf8d8430509ffd534fce445e11dbfaa02dc82b",
    _ORDER + "packages.rs": "f675ddae874a2fa6e51c3ad9eba7264ee400e18990e67f22b96fbdab3bc5f4aa",
    _ORDER + "liquidity.rs": "8090126b59909dd37b4b41d5c2ec3004dfc7317d595186ae68b23c23a343c981",
    _NATIVE + "financial_output.rs": "3f69c4a4772d6be1c094dba44d7455b4d1d56431e2e5b6d6587c53a5756c0ec5",
    _NATIVE + "financial_observations.rs": "8010f5e9e891d9e89b287e3df648770432128ffeb95066b583d55e675a8a56d4",
    _NATIVE + "financial_replay.rs": "6c6572a34f3cff688185f61dd9f15db647d5769d099f946a8b62bef4657d4051",
    _NATIVE + "feedback_financial.rs": "b06c94d461dc04ac96d27a20856f765bdda55349c6f071d498813d84894083bb",
    _ENGINE + "orders/algorithms_v1/types.rs": "6f4e6dc1ffe84e19bf45bbde0be93ff7add7d2d33569027ba35d9f2082803b75",
    _ENGINE + "orders/execution_v1/algorithm_output.rs": "5b0f56f4c3507e2896d4ef98b0d9840f0fb20d00f015d846dc3839d48a2eb6d6",
    _ENGINE + "orders/execution_v1/package_output.rs": "fa56d7f67dda90596a9db605c6eab653cff7d5989038fbd7387f756645e39c2a",
    _ENGINE + "orders/packages_v1/types.rs": "55e07db4012e0b57891ad7536bc38f6ea95e641edf9ae975664a7d1f8f1baff8",
    _ENGINE + "account/carry/runtime.rs": "7f6cf69ba75cb04de2350eaec7cdfeb9cd3529f665bd9a9f599523d10534949b",
    _PACKAGE + "mod.rs": "de41f6748be5ae3921930aedecabdda2454748b684b5a6229e37d11be656f727",
    _PACKAGE + "adverse.rs": "6650581b7364cb6acb9403d854ffb9f4323b7ddf7e283b48738903dca7073f3b",
    _PACKAGE + "runtime.rs": "b1bb8e09931dd03fd06f8c85df79970c3f2ffd6f8a59a3d5a1c99c1c052c6e84",
    _PACKAGE + "trade.rs": "d9eafaeaa23b951e0be7875d1aab5e1fd7b4d0f2d31b1b2ce8f7a4d5bcbe502f",
    _PACKAGE + "lifecycle.rs": "2dd853564e8e47e130bf89c778acce423e8250cd87d4dc3e5892204435808548",
    _PACKAGE + "hedge.rs": "2762474267a36f3854a728a4b5edd72d0d58fe5087bb9ecf265707602c3ac8f7",
    _PACKAGE + "financial.rs": "efe224e7e380abe30e4c37e4879d0d9193bcabd506a87a9a8be7e2a63a502116",
    _PACKAGE + "sync.rs": "0d764c313a26c7a7475352ccbbefb50a64385bbe122c002520eb0322b77db8ed",
    _PACKAGE + "atomic.rs": "faa63de6c371e2bcabf247339b666a2f231f485cb6002dfdb760a5cd15ee4a87",
    _PACKAGE + "atomic_helpers.rs": "f98fbb7c322947c8d44fddd2b3d500def056f6468274f0ea517fc2270ddedb3e",
    _PACKAGE + "validation.rs": "ecd53743c4f707e01533dac906972242145acc49c1ee87b3fdb7f55df753201b",
    _PACKAGE + "views.rs": "0a29fb86e8e6c07ea08dccb891435252d8f93678e79d67e7fb019a3d9b9dd148",
})


def verify_sources(root=ROOT):
    """Source reads only; no caching. Parent must recheck at its admission gate."""
    root = Path(root)
    bad = []
    for name, expected in sorted(SOURCE_PINS.items()):
        path = root / name
        try:
            parents = (root, *(root / Path(*Path(name).parts[:i])
                               for i in range(1, len(Path(name).parts))))
            valid = not any(p.is_symlink() for p in (*parents, path))
            valid = valid and hashlib.sha256(path.read_bytes()).hexdigest() == expected
        except OSError:
            valid = False
        if not valid:
            bad.append(name)
    return tuple(bad)


def _schemas(rows):
    # Rust order_output::schema supplies the width from the ordered columns.
    return tuple((name, dtype, len(columns), columns) for name, dtype, columns in rows)


_COMMAND_IDS = ("command_id", "order_id", "task_id", "revision_id")
_COMMAND_KEYS = ("account", "symbol")
_COMMAND_TIMES = ("requested_at", "expires_at")
_COMMAND_COUNTS = ("demand_count", "price_ticks")
_COMMAND_CODES = ("command_kind", "demand_unit", "style", "tif")
_FLAGS = ("reduce_only", "post_only")
_ORDER_IDS = ("order_id", "task_id", "revision_id", "reservation_id",
              "pending_command_id", "terminal_economic_ordinal")
_ORDER_QUANTITIES = ("original_total", "accepted_total", "filled", "leaves",
                     "working", "pending_submission", "terminal_remainder", "actual_fill_lots")
_ORDER_TIMES = ("expires_at", "terminal_economic_at", "terminal_available_at", "terminal_received_at")
_ORDER_CODES = ("demand_unit", "style", "tif", "lifecycle", "pending_action", "terminal_reason")
_INSTRUMENT_KEYS = ("symbol", "base", "quote", "instrument")
_INSTRUMENT_COUNTS = ("minimum_lots", "maximum_lots", "minimum_quote_notional_count",
                      "lower_price_ticks", "upper_price_ticks")
_QUANTA = ("price_quantum", "quantity_quantum")
_FEE_COUNTS = ("rate_coefficient", "minimum_count")
_REPORT_IDS = ("report_id", "order_id", "task_id", "command_id", "revision_id",
               "execution_detail_watermark")
_REPORT_TIMES = ("economic_at", "available_at", "received_at")
_REPORT_QUANTITIES = ("accepted_count", "filled_count", "working_count",
                      "terminal_unfilled_count", "actual_fill_lots")
_REPORT_CODES = ("report_kind", "liquidity_role")

# execution_api concatenates these six groups in this exact order. Report
# schemas are emitted even when retention makes the report getters absent.
ORDER_ARRAY_SCHEMA = _schemas((
    ("command_ids", "uint64", _COMMAND_IDS),
    ("command_ids_valid", "bool", _COMMAND_IDS),
    ("command_keys", "uint32", _COMMAND_KEYS),
    ("command_keys_valid", "bool", _COMMAND_KEYS),
    ("command_times", "int64", _COMMAND_TIMES),
    ("command_times_valid", "bool", _COMMAND_TIMES),
    ("command_counts", "int64", _COMMAND_COUNTS),
    ("command_counts_valid", "bool", _COMMAND_COUNTS),
    ("command_codes", "uint8", _COMMAND_CODES),
    ("command_codes_valid", "bool", _COMMAND_CODES),
    ("command_sides", "int8", ("side",)),
    ("command_sides_valid", "bool", ("side",)),
    ("command_flags", "bool", _FLAGS),
    ("command_flags_valid", "bool", _FLAGS),
    ("order_ids", "uint64", _ORDER_IDS),
    ("order_ids_valid", "bool", _ORDER_IDS),
    ("order_keys", "uint32", _COMMAND_KEYS),
    ("order_quantities", "int64", _ORDER_QUANTITIES),
    ("order_quantities_valid", "bool", _ORDER_QUANTITIES),
    ("order_terms", "int64", _COMMAND_COUNTS),
    ("order_terms_valid", "bool", _COMMAND_COUNTS),
    ("order_times", "int64", _ORDER_TIMES),
    ("order_times_valid", "bool", _ORDER_TIMES),
    ("order_codes", "uint8", _ORDER_CODES),
    ("order_codes_valid", "bool", _ORDER_CODES),
    ("order_sides", "int8", ("side",)),
    ("order_flags", "bool", _FLAGS),
    ("reserve_ids", "uint64", ("order_id", "reservation_id")),
    ("reserve_ids_valid", "bool", ("order_id", "reservation_id")),
    ("reserve_currencies", "uint32", ("currency",)),
    ("reserve_counts", "int64", ("count",)),
    ("instrument_revisions", "uint64", ("definition_revision",)),
    ("instrument_keys", "uint32", _INSTRUMENT_KEYS),
    ("instrument_keys_valid", "bool", _INSTRUMENT_KEYS),
    ("instrument_kinds", "uint8", ("instrument_kind",)),
    ("instrument_counts", "int64", _INSTRUMENT_COUNTS),
    ("instrument_counts_valid", "bool", _INSTRUMENT_COUNTS),
    ("instrument_quantum_coefficients", "int64", _QUANTA),
    ("instrument_quantum_valid", "bool", _QUANTA),
    ("instrument_quantum_scales", "uint32", _QUANTA),
    ("instrument_fee_symbols", "uint32", ("symbol",)),
    ("instrument_fee_currencies", "uint32", ("currency",)),
    ("instrument_fee_codes", "uint8", ("liquidity_role", "fee_basis")),
    ("instrument_fee_counts", "int64", _FEE_COUNTS),
    ("instrument_fee_counts_valid", "bool", _FEE_COUNTS),
    ("instrument_fee_rate_scales", "uint32", ("rate_scale",)),
    ("report_ids", "uint64", _REPORT_IDS),
    ("report_ids_valid", "bool", _REPORT_IDS),
    ("report_keys", "uint32", ("symbol", "account")),
    ("report_keys_valid", "bool", ("symbol", "account")),
    ("report_times", "int64", _REPORT_TIMES),
    ("report_quantities", "int64", _REPORT_QUANTITIES),
    ("report_quantities_valid", "bool", _REPORT_QUANTITIES),
    ("report_fill_delta_lots", "int64", ("fill_delta_lots",)),
    ("report_fill_price_ticks", "int64", ("fill_price_ticks",)),
    ("report_fill_price_valid", "bool", ("fill_price_ticks",)),
    ("report_codes", "uint8", _REPORT_CODES),
    ("report_codes_valid", "bool", _REPORT_CODES),
    ("report_sides", "int8", ("side",)),
    ("report_sides_valid", "bool", ("side",)),
    ("report_fee_report_ids", "uint64", ("report_id",)),
    ("report_fee_currencies", "uint32", ("currency",)),
    ("report_fee_counts", "int64", ("count",)),
    ("account_report_ids", "uint64", ("report_id", "source_event_id")),
    ("account_report_times", "int64", _REPORT_TIMES),
    ("account_operation_ptr", "uint64", ("offset",)),
    ("account_operation_ids", "uint64", ("operation_id",)),
    ("account_report_delivered", "bool", ("delivered",)),
    ("definition_keys", "uint32", ("symbol",)),
    ("definition_ids", "uint64", ("definition_revision",)),
    ("definition_times", "int64", ("effective_at", "available_at")),
    ("definition_tick_multiples", "int64", ("price_tick_multiple",)),
    ("report_definitions", "uint64", ("report_id", "definition_revision")),
    ("fee_volume_keys", "uint32", ("account", "currency")),
    ("fee_volume_counts", "int64", ("committed_gross_quote_count",)),
))

ORDER_ENUM_SCHEMA = (
    ("report_kind", tuple(enumerate(("Submitted", "Accepted", "Rejected", "Filled",
        "Corrected", "Reconciled", "CancelPending", "Canceled", "AmendPending", "Amended", "Expired")))),
    ("command_kind", tuple(enumerate(("Place", "Cancel", "Amend")))),
    ("demand_unit", tuple(enumerate(("Lots", "TradeNotional", "FeeInclusive")))),
    ("style", tuple(enumerate(("Market", "Limit")))),
    ("tif", tuple(enumerate(("Gtc", "Ioc", "Fok", "Gtd")))),
    ("lifecycle", tuple(enumerate(("Created", "Submitted", "Working", "PartiallyFilled", "Terminal")))),
    ("terminal_reason", tuple(enumerate(("Filled", "Rejected", "Canceled", "Expired")))),
    ("pending_action", tuple(enumerate(("None", "Submit", "Amend", "Cancel")))),
    ("liquidity_role", tuple(enumerate(("Maker", "Taker")))),
    ("report_mode", tuple(enumerate(("Incremental", "Cumulative")))),
    ("instrument_kind", tuple(enumerate(("Spot", "Position")))),
    ("fee_basis", tuple(enumerate(("QuoteNotional", "BaseQuantity", "NativePerLot")))),
)

_TASK_TIMES = ("starts_at", "submit_at", "deadline_at", "known_at", "as_of")
_ALGORITHM_TRACE_IDS = ("policy_id", "order_id", "command_id", "report_id")
_ALGORITHM_TRACE_VALUES = ("at", "price_ticks", "auxiliary_ticks", "source_known_at",
                            "reference_level", "quote_age_ns")
ALGORITHM_ARRAY_SCHEMA = _schemas((
    ("task_ids", "uint64", ("policy_id", "profile_revision", "task_id", "order_id_base",
                             "command_id_base", "target_revision")),
    ("task_times", "int64", _TASK_TIMES),
    ("task_time_valid", "bool", _TASK_TIMES),
    ("task_values", "int64", ("original_target_count", "known_filled_count", "known_entry_fill_lots",
        "known_working_count", "known_pending_count", "known_unreleased_count",
        "known_terminal_unfilled_count", "known_exit_fill_lots", "known_open_protection_lots",
        "known_virtual_protection_lots", "known_exit_committed_lots", "known_pending_protection_lots",
        "actual_filled_count", "actual_entry_fill_lots", "actual_exit_fill_lots", "actual_working_count",
        "actual_pending_count", "actual_unreleased_count", "actual_terminal_unfilled_count", "action_count")),
    ("trace_ids", "uint64", _ALGORITHM_TRACE_IDS),
    ("trace_id_valid", "bool", _ALGORITHM_TRACE_IDS),
    ("trace_values", "int64", _ALGORITHM_TRACE_VALUES),
    ("trace_valid", "bool", _ALGORITHM_TRACE_VALUES),
    ("child_ids", "uint64", ("policy_id", "order_id")),
    ("child_values", "int64", ("accepted_count", "filled_count", "actual_fill_lots",
                               "working_count", "committed_count")),
))

_PACKAGE_RISK = ("actual_residual", "actor_known_residual", "projected_residual",
                 "absolute_residual_seconds", "peak_residual", "unknown_seconds",
                 "adverse_residual_min", "adverse_residual_max")
_PACKAGE_TRACE_IDS = ("package_id", "node_id", "order_id")
_MATCH_IDS = ("package_id", "source_event_id", "quote_id")
PACKAGE_ARRAY_SCHEMA = _schemas((
    ("package_ids", "uint64", ("package_id", "profile_revision", "account")),
    ("package_values", "int64", ("starts_at", "deadline_at", "as_of", "target_units",
        "actual_matched_units", "known_matched_units", "steps", "trace_dropped", "actor_at",
        "physical_observed_at", "adverse_completion_paths", "rejected_completion_paths")),
    ("package_flags", "bool", ("quantity_complete", "lifecycle_complete", "sweep_complete",
        "sweep_specified", "stopped", "failed", "pending_atomic", "actor_at_valid", "physical_observed_at_valid")),
    ("package_risk", "float64", _PACKAGE_RISK),
    ("package_risk_valid", "bool", _PACKAGE_RISK),
    ("leg_ids", "uint64", ("package_id", "node_id")),
    ("leg_values", "int64", ("requested_count", "actual_filled_count", "actual_fill_lots",
        "working_count", "pending_count", "terminal_count", "attempts", "allocated_resource_count")),
    ("balance_ids", "uint64", ("package_id", "account", "currency")),
    ("balance_counts", "int64", ("available", "reserved", "locked", "principal", "interest", "receivable", "payable")),
    ("trace_ids", "uint64", _PACKAGE_TRACE_IDS),
    ("trace_valid", "bool", _PACKAGE_TRACE_IDS),
    ("trace_values", "int64", ("at", "count")),
    ("mandate_ids", "uint64", ("factor_id", "factor_unit_code", "risk_currency")),
    ("mandate_values", "float64", ("target", "tolerance", "exposure_per_lot")),
    ("mandate_clocks", "int64", ("factor_economic_at", "factor_available_at", "maximum_age_ns")),
    ("mandate_valid", "bool", ("has_hedge_mandate",)),
    ("match_ids", "uint64", _MATCH_IDS),
    ("match_valid", "bool", _MATCH_IDS),
    ("match_values", "int64", ("actual_units", "economic_at", "available_at")),
))

LIQUIDITY_ARRAY_SCHEMA = _schemas((
    ("level_keys", "uint64", ("symbol", "epoch", "sequence")),
    ("level_sides", "int8", ("side",)),
    ("level_values", "int64", ("price_ticks", "displayed_lots", "consumed_lots", "available_lots", "known_at")),
    ("level_valid", "bool", ("valid",)),
    ("queue_keys", "uint64", ("order_id", "symbol", "epoch", "priority")),
    ("queue_sides", "int8", ("side",)),
    ("queue_values", "int64", ("price_ticks", "remaining_lots", "external_ahead_lots", "own_ahead_lots", "known_at")),
    ("queue_valid", "bool", ("valid",)),
))

STATIC_VALUES = MappingProxyType({
    ("FinancialReplayOutputCore", "fx_validity_schema"): (
        ("fx_validity_ids", "uint64", ("asset", "event_id", "source_id", "source_sequence")),
        ("fx_validity_metadata", "int64", ("economic_at", "available_at", "received_at", "revision", "invalid_reason"))),
    ("OrderExecutionOutputCore", "array_schema"): ORDER_ARRAY_SCHEMA,
    ("OrderExecutionOutputCore", "enum_schema"): ORDER_ENUM_SCHEMA,
    ("AlgorithmExecutionCore", "array_schema"): ALGORITHM_ARRAY_SCHEMA,
    ("PackageExecutionCore", "array_schema"): PACKAGE_ARRAY_SCHEMA,
    ("LiquidityExecutionCore", "array_schema"): LIQUIDITY_ARRAY_SCHEMA,
    ("LiquidityExecutionCore", "counter_names"): (
        "events", "levels_visited", "consumptions", "lots_consumed", "gaps", "resets"),
    ("LiquidityExecutionCore", "queue_counter_names"): (
        "trades", "entries_visited", "lots_granted", "external_lots_removed", "gaps", "resets"),
})

_LOCI = ("client", "native_modeled")
_RISK_UNAVAILABLE = ("UNAVAILABLE_WITHOUT_QUALIFIED_RISK_PROFILE",)
FINITE_LABELS = MappingProxyType({
    ("FinancialReplayOutputCore", "status"): ("COMPLETE", "UNPRICEABLE", "INCOMPLETE"),
    ("FinancialReplayOutputCore", "lifecycle_status"): (
        "NOT_REQUESTED", "NO_OUTSTANDING_OBLIGATIONS", "OUTSTANDING_OR_CENSORED", "CARRY_INCOMPLETE"),
    ("FinancialReplayOutputCore", "withdrawable_status"): _RISK_UNAVAILABLE,
    ("FinancialReplayOutputCore", "available_margin_status"): _RISK_UNAVAILABLE,
    ("OrderExecutionOutputCore", "report_mode"): ("Incremental", "Cumulative"),
    ("AlgorithmExecutionCore", "locus"): _LOCI,
    ("AlgorithmExecutionCore", "quantity_unit"): ("lots", "quote_notional_count", "quote_fee_inclusive_count"),
    ("AlgorithmExecutionCore", "policy_kind"): ("bbo", "chase", "twap", "visible_slicing", "bracket", "trailing"),
    ("AlgorithmExecutionCore", "known_status"): ("Waiting", "Running", "Complete", "Incomplete"),
    ("AlgorithmExecutionCore", "actual_status"): ("OVER_TARGET", "COMPLETE", "INCOMPLETE", "CENSORED_OR_WORKING"),
    ("AlgorithmExecutionCore", "trace_kinds"): (
        "reference", "command", "report", "observation", "protection_evaluation",
        "protection_activation", "protection_rearmed", "trailing_extreme", "trigger", "cancel_request", "stopped"),
    ("PackageExecutionCore", "policies"): ("sequential", "concurrent_best_effort", "hedge_after_primary",
        "sim_account_atomic", "modeled_native_spread", "modeled_rfq"),
    ("PackageExecutionCore", "loci"): _LOCI,
    ("PackageExecutionCore", "adverse_status"): ("SESSION_ADAPTATION_REQUIRED", "NOT_CONFIGURED",
        "OMITTED_BY_RETENTION", "UNAVAILABLE_COMPLETION_INPUTS", "INFEASIBLE_COMPLETIONS_PRESENT",
        "AVAILABLE_FROZEN_PRICE_FULL_FILL_ENVELOPE"),
    ("PackageExecutionCore", "leg_units"): ("financial_operation", "lots", "quote_count"),
    ("PackageExecutionCore", "leg_dispositions"): ("WAITING", "WORKING", "FILLED", "TERMINAL_PARTIAL",
        "REJECTED_OR_UNFILLED", "NO_NET_OUTPUT", "FINANCIAL_PENDING", "ATOMIC_PENDING", "APPLIED"),
    ("PackageExecutionCore", "trace_kinds"): ("FINANCIAL_REQUEST", "CANCEL_REQUEST", "ATOMIC_REJECTED",
        "ATOMIC_REQUEST", "ATOMIC_RECEIVED", "FINANCIAL_EFFECTIVE", "FINANCIAL_FEEDBACK",
        "ATOMIC_COMMITTED", "TRADE_REQUEST", "HEDGE_REQUEST"),
    ("LiquidityExecutionCore", "fidelity"): ("synthetic", "observed_l1", "observed_l2", "bar_conditional"),
})

# FinancialObservationOutputCore only emits data-bearing issue Debug strings.
# Forwarded reasons, exact decimals, user aliases, child TakeProfit { target },
# risk errors and trace Debug descriptions have no literal-only catalog here.


def _label_layout(node, labels):
    if node.kind == "unknown":
        return node
    if node.kind == "list":
        return replace(node, item=_label_layout(node.item, labels))
    need(node.kind == "str", "finite label layout kind")
    need(all(value and all(32 <= ord(c) <= 126 for c in value) for value in labels),
         "reviewed printable ASCII labels")
    maximum = max(len(value.encode("utf-8")) for value in labels)
    # Never silently widen a contradictory caller declaration.
    return replace(node, maximum=maximum if node.maximum is None else min(node.maximum, maximum),
                   text_domain="printable_ascii")


def _static_domain(value):
    def literal_node(node, item):
        if node.kind == "str":
            return replace(node, text_domain="printable_ascii")
        if node.kind == "int":
            return replace(node, maximum=max(1, item.bit_length()))
        return replace(node, fields=tuple((name, literal_node(child, value))
            for (name, child), value in zip(node.fields, item, strict=True)))

    def printable(item):
        if type(item) is str:
            return all(32 <= ord(c) <= 126 for c in item)
        if type(item) is tuple:
            return all(printable(child) for child in item)
        return type(item) is int

    need(printable(value), "reviewed printable ASCII static value")
    return literal_node(domain(value), value)


def _has_unknown(node):
    return (node.kind == "unknown" or any(_has_unknown(child) for _, child in node.fields)
            or node.item is not None and _has_unknown(node.item))


def _static_fits(node, value):
    if node.kind == "list":
        return (type(value) is tuple and (node.maximum is None or len(value) <= node.maximum)
                and all(_static_fits(node.item, child) for child in value))
    if node.kind == "tuple":
        return (type(value) is tuple and len(node.fields) == len(value)
                and all(_static_fits(child, item) for (_, child), item in zip(node.fields, value)))
    if node.kind == "str":
        return type(value) is str and (node.maximum is None or len(value.encode("utf-8")) <= node.maximum)
    if node.kind == "int":
        return type(value) is int and (node.maximum is None or abs(value) < 2**node.maximum)
    return False


def tighten_static_layout(plan, *, root=ROOT):
    """Replace only reviewed getter domains in a complete immutable plan.

    Source mismatch raises before returning a plan. Static list layouts become
    fixed heterogeneous tuples via actual_domains.domain; dynamic list counts,
    array shapes, masks, nullability and every unreviewed field are retained.
    Unknown declarations stay unknown, even for a catalogued getter. Reapply
    or call verify_sources immediately before the parent's certification gate.
    """
    need(type(plan) is CapturePlan, "typed literal capture plan")
    bad = verify_sources(root)
    need(not bad, "combined literal source pins: " + ", ".join(bad))

    def visit(node):
        fields = []
        for name, child in node.fields:
            key = (node.class_name, name)
            if key in STATIC_VALUES and not _has_unknown(child):
                need(child.kind in {"list", "tuple"}, "static schema sequence layout")
                need(_static_fits(child, STATIC_VALUES[key]), "contradictory static schema layout")
                child = replace(_static_domain(STATIC_VALUES[key]), nullable=child.nullable)
            elif key in FINITE_LABELS:
                child = _label_layout(child, FINITE_LABELS[key])
            else:
                child = visit(child)
            fields.append((name, child))
        return replace(node, fields=tuple(fields), item=None if node.item is None else visit(node.item))

    return replace(plan, native=visit(plan.native))
