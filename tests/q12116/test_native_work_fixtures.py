"""Pure input/oracle checks through private packages, without a public facade.

These tests construct typed inputs only. They never create an account, execute
finance, import a native extension, or use measured output to set a golden.
"""
import ast
import builtins
from dataclasses import FrozenInstanceError, asdict, fields, is_dataclass, replace
from decimal import Decimal
import hashlib
from importlib.machinery import ModuleSpec
import importlib.util
import json
from pathlib import Path
import sys
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "tools/q121_runtime/native_work167_fixtures.py"
CASES = (
    "FACTS_SCORE", "FACTS_COMPACT", "FACTS_AUDIT", "STATIC", "CALLBACK",
    "CALLBACK_ERROR", "PACKAGE", "RAW_REJECT",
)
ORIGINS = (
    "static_external_submissions", "callback_submissions", "algorithm_submissions",
    "package_submissions", "bar_controller_submissions", "atomic_package_submissions",
)


@pytest.fixture
def fixture_module():
    """Load real core types under a private namespace, skipping initializers."""
    prefix = "_q12116_native_work_fixtures_private"
    assert not any(name == prefix or name.startswith(prefix + ".") for name in sys.modules)
    canonical_before = {name: module for name, module in sys.modules.items()
                        if name == "quantbt" or name.startswith("quantbt.")
                        or name == "_quantbt_native" or name.startswith("_quantbt_native.")}
    ordinary_import = builtins.__import__

    def private_import(name, globals=None, locals=None, fromlist=(), level=0):
        if level == 0 and (name == "quantbt" or name.startswith("quantbt.")):
            name = prefix + name[len("quantbt"):]
        return ordinary_import(name, globals, locals, fromlist, level)

    try:
        for suffix, relative in (("", ""), (".core", "core"), (".contracts", "contracts")):
            name = prefix + suffix
            package = ModuleType(name)
            package.__path__ = [str(ROOT / "src/quantbt" / relative)]
            package.__package__ = name
            package.__spec__ = ModuleSpec(name, loader=None, is_package=True)
            sys.modules[name] = package
        name = prefix + ".fixtures"
        spec = importlib.util.spec_from_file_location(name, SOURCE)
        module = importlib.util.module_from_spec(spec)
        module.__dict__["__builtins__"] = dict(vars(builtins), __import__=private_import)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        yield module
    finally:
        for name in tuple(sys.modules):
            if name == prefix or name.startswith(prefix + "."):
                del sys.modules[name]
        canonical_after = {name: module for name, module in sys.modules.items()
                           if name == "quantbt" or name.startswith("quantbt.")
                           or name == "_quantbt_native" or name.startswith("_quantbt_native.")}
        assert canonical_after.keys() == canonical_before.keys()
        assert all(canonical_after[name] is module for name, module in canonical_before.items())


def serialized(value):
    return json.dumps(asdict(value) if is_dataclass(value) else value,
                      sort_keys=True, separators=(",", ":"), allow_nan=False)


def assert_immutable(value):
    if is_dataclass(value):
        assert value.__dataclass_params__.frozen
        for field in fields(value):
            assert_immutable(getattr(value, field.name))
    elif type(value) is tuple:
        for item in value:
            assert_immutable(item)
    else:
        assert type(value) in (str, int, float, bool, type(None))


def test_source_imports_only_standard_dataclasses_and_core_input_types():
    tree = ast.parse(SOURCE.read_bytes())
    allowed = {
        "__future__", "dataclasses", "quantbt.core.financial_replay",
        "quantbt.core.order_execution", "quantbt.core.package_execution",
    }
    imports = [node for node in ast.walk(tree) if isinstance(node, (ast.Import, ast.ImportFrom))]
    assert all(isinstance(node, ast.ImportFrom) and node.module in allowed for node in imports)
    names = {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}
    assert names == {"_check_case", "place_command", "_facts", "_orders", "build_request", "expected"}
    assert not any(isinstance(node, (ast.AsyncFunctionDef, ast.ClassDef)) for node in ast.walk(tree))


def test_roster_opening_currency_units_and_valuation_clock(fixture_module):
    m = fixture_module
    assert type(m.CASES) is tuple and m.CASES == CASES
    request = m.build_request("STATIC")
    assert request.accounts == (0,)
    assert request.as_of == 10 and request.reporting_currency == 0
    assert [asdict(currency) for currency in request.currencies] == [
        {"quantum": "0.01", "rounding": "half_even", "principal_limit": 0},
        {"quantum": "0.01", "rounding": "half_even", "principal_limit": 0},
    ]
    assert request.opening_balances == (
        (0, 0, (100000, 0, 0, 0, 0, 0, 0)),
        (0, 1, (0, 0, 0, 0, 0, 0, 0)),
    )
    assert [price.value for price in request.fx] == [1.0, 100.0]
    for price in request.fx:
        assert (price.economic_at, price.available_at, price.revision, price.maximum_age_ns) == (0, 0, 0, 100)
        assert price.available_at <= request.as_of <= price.economic_at + price.maximum_age_ns
    assert request.instruments == request.marks == request.opening_positions == ()
    assert request.opening_reservations == request.opening_transfer_claims == ()
    assert request.risk_request is request.carry_bundle is request.product_bundle is None
    assert request.observation_plan is None and request.maximum_operations == 128
    for case in CASES:
        other = m.build_request(case)
        assert type(other) is m.FinancialReplayRequest
        assert type(other).__module__.startswith("_q12116_native_work_fixtures_private.core.")
        assert other.opening_balances == request.opening_balances
        assert other.fx == request.fx and other.currencies == request.currencies
        assert (other.accounts, other.as_of, other.reporting_currency) == ((0,), 10, 0)
        assert_immutable(other)


def test_place_and_cancel_are_exact_typed_commands(fixture_module):
    m = fixture_module
    command = m.place_command()
    assert type(command) is m.OrderExecutionCommand
    assert asdict(command) == {
        "command_id": 100, "action": "place", "order_id": 100, "task_id": 100,
        "revision_id": 1, "account": 0, "symbol": 0, "side": 1, "style": "limit",
        "price_ticks": 100, "tif": "gtc", "expires_at": None, "demand_unit": "lots",
        "demand_count": 100, "reduce_only": False, "post_only": False,
    }
    cancel = m.place_command(cancel=True)
    assert type(cancel) is m.OrderExecutionCommand
    assert (cancel.command_id, cancel.order_id, cancel.action) == (101, 100, "cancel")
    assert all(value is None for name, value in asdict(cancel).items()
               if name not in ("command_id", "order_id", "action"))
    assert m.place_command() == command and m.place_command() is not command
    with pytest.raises(FrozenInstanceError):
        command.demand_count = 1


def test_facts_retry_and_explicit_correction_preserve_identity(fixture_module):
    m = fixture_module
    request = m.build_request("FACTS_AUDIT")
    assert request.retention == "audit" and request.admission == "recorded_fact"
    assert request.order_bundle is None
    buy, duplicate, sell, correction = request.operations
    assert buy is duplicate and asdict(buy) == asdict(duplicate)
    assert (buy.operation_id, buy.source_event_id, buy.kind, buy.payload) == (1, 1, "spot_fill", (0, 1, 0, 100))
    assert (buy.price, buy.economic_at, buy.available_at, buy.fees) == ("100", 1, 1, ((0, 1, 1),))
    assert (sell.operation_id, sell.source_event_id, sell.payload) == (2, 2, (0, 1, 0, -40))
    assert (sell.kind, sell.price, sell.economic_at, sell.available_at, sell.fees) == (
        "spot_fill", "110", 2, 2, ((0, 1, 2),))
    assert (correction.operation_id, correction.source_event_id, correction.kind, correction.payload) == (
        3, 1, "correction", (1,))
    assert (correction.economic_at, correction.available_at, correction.price, correction.fees) == (3, 3, "0", ())
    assert correction.revision == 1
    assert correction.replacement == replace(buy, price="90", revision=1, available_at=3)
    assert correction.replacement.available_at == correction.available_at
    assert correction.replacement.source_event_id == buy.source_event_id


def test_modeled_rules_and_bounded_clocks_without_initial_risk(fixture_module):
    m = fixture_module
    request = m.build_request("STATIC")
    bundle = request.order_bundle
    assert request.operations == () and request.admission == "model_proposal"
    assert request.retention == "audit"
    assert asdict(bundle.profile) == {
        "revision": 1, "maximum_orders": 8, "maximum_reports_per_order": 16,
        "maximum_commands_per_callback": 8, "submit_latency_ns": 0,
        "cancel_latency_ns": 1, "amend_latency_ns": 0, "feedback_latency_ns": 1,
        "report_mode": "incremental",
    }
    assert bundle.initial_risk is bundle.risk_observation_plan is None
    assert bundle.liquidity_bundle is bundle.algorithm_bundle is bundle.business_response_plan is None
    assert bundle.recorded_reports == bundle.fee_profiles == bundle.definition_events == ()
    assert bundle.started_at == 0 and bundle.maximum_events == 128
    instrument, = bundle.instruments
    assert (instrument.kind, instrument.symbol, instrument.base, instrument.quote, instrument.instrument) == (
        "spot", 0, 1, 0, None)
    assert instrument.definition_revision == 1
    assert (instrument.price_quantum, instrument.quantity_quantum) == ("1", "0.01")
    assert (instrument.minimum_lots, instrument.maximum_lots) == (1, 1000)
    assert (instrument.lower_price_ticks, instrument.upper_price_ticks) == (1, 125)
    assert instrument.minimum_quote_notional_count == 0 and instrument.maker_fees == ()
    fee, = instrument.taker_fees
    assert asdict(fee) == {"currency": 0, "basis": "quote_notional", "rate": "0.001", "minimum_count": 0}
    assert [(row.economic_at, row.available_at, row.received_at, row.lots) for row in bundle.opportunities] == [
        (2, 2, 2, 40), (4, 4, 4, 60)]
    events = (*bundle.opportunities, *bundle.scheduled_commands)
    assert len({row.event_id for row in events}) == len(events)
    assert len({(row.source_id, row.source_sequence) for row in events}) == len(events)
    for row in events:
        assert 0 <= row.event_id < 2 ** 56 and 0 < row.source_id < 2 ** 63
        assert 0 <= row.source_sequence < 2 ** 64
        assert 0 <= row.economic_at <= row.available_at <= row.received_at <= request.as_of
    for row in bundle.opportunities:
        assert (row.symbol, row.side, row.price_ticks, row.role, row.maximum_age_ns) == (0, 1, 100, "taker", 0)
        assert instrument.minimum_lots <= row.lots <= instrument.maximum_lots
        assert instrument.lower_price_ticks <= row.price_ticks <= instrument.upper_price_ticks
    for case in CASES[4:]:
        other = m.build_request(case).order_bundle
        assert other.profile == bundle.profile and other.instruments == bundle.instruments
        assert other.initial_risk is None
        assert other.opportunities == (() if case == "RAW_REJECT" else bundle.opportunities)


def test_only_the_declared_command_origin_is_populated(fixture_module):
    m = fixture_module
    scheduled, = m.build_request("STATIC").order_bundle.scheduled_commands
    assert scheduled.command == m.place_command()
    assert (scheduled.economic_at, scheduled.available_at, scheduled.received_at) == (0, 0, 0)
    for case in CASES[3:]:
        bundle = m.build_request(case).order_bundle
        if case != "STATIC":
            assert bundle.scheduled_commands == ()
        assert bundle.decision_times == ((0,) if case in ("CALLBACK", "CALLBACK_ERROR", "RAW_REJECT") else ())
        if case != "PACKAGE":
            assert bundle.package_bundle is None
    package = m.build_request("PACKAGE").order_bundle.package_bundle
    plan, = package.plans
    assert (plan.policy, plan.account, plan.profile_revision, plan.starts_at, plan.deadline_at) == (
        "sequential", 0, 1, 0, 9)
    assert plan.maximum_steps == 16 and plan.maximum_attempts == 1
    trade, = plan.nodes
    assert type(trade) is m.PackageTrade and trade.command == m.place_command()
    assert trade.not_before == 0 and trade.after == () and trade.resource is None
    assert not trade.recovery
    assert plan.deadline_at < m.build_request("PACKAGE").as_of
    assert trade.command.command_id + plan.maximum_steps + plan.maximum_attempts + 32 < 2 ** 63
    assert trade.command.order_id + plan.maximum_attempts + 2 < 2 ** 63
    assert package.quotes == package.risk_updates == package.hedge_updates == ()


def test_literal_goldens_and_disjoint_command_populations(fixture_module):
    rows = (
        ("FACTS_SCORE", 95398, 60, 1013.98, "COMPLETE", 2, 2, None, None, 0),
        ("FACTS_COMPACT", 95398, 60, 1013.98, "COMPLETE", 2, 2, None, None, 0),
        ("FACTS_AUDIT", 95398, 60, 1013.98, "COMPLETE", 2, 2, None, None, 0),
        ("STATIC", 89990, 100, 999.9, "COMPLETE", 2, 10, 1, "static_external_submissions", 0),
        ("CALLBACK", 89990, 100, 999.9, "COMPLETE", 2, 10, 1, "callback_submissions", 1),
        ("CALLBACK_ERROR", 95996, 40, None, "INCOMPLETE", 1, 4, 1, "callback_submissions", 1),
        ("PACKAGE", 89990, 100, 999.9, "COMPLETE", 2, 10, 1, "package_submissions", 0),
        ("RAW_REJECT", 100000, 0, None, "INCOMPLETE", 0, 0, 2, "callback_submissions", 0),
    )
    for case, cash, base, nav, status, fills, fees, commands, origin, typed in rows:
        result = fixture_module.expected(case)
        assert result == {
            "cash_total": cash, "base_total": base, "nav": nav, "status": status,
            "fills": fills, "fee_count": fees, "commands": commands,
            "command_status": "NOT_APPLICABLE" if commands is None else "MEASURED",
            "origins": {**{name: commands if name == origin else 0 for name in ORIGINS},
                        "typed_callback_submissions": typed},
        }
        assert all(type(result[name]) is int for name in ("cash_total", "base_total", "fills", "fee_count"))
        assert all(type(count) is int for count in result["origins"].values())
        assert sum(result["origins"][name] for name in ORIGINS) == (commands or 0)
        assert result["origins"]["typed_callback_submissions"] <= result["origins"]["callback_submissions"]
        assert json.loads(serialized(result)) == result


def test_independent_decimal_amounts_and_incomplete_totals(fixture_module):
    m = fixture_module
    quantum = Decimal("0.01")
    corrected_cash = Decimal("1000") - Decimal("1") * 90 + Decimal("0.4") * 110 - Decimal("0.02")
    assert corrected_cash == Decimal("953.98")
    for case in CASES[:3]:
        result = m.expected(case)
        assert result["cash_total"] * quantum == corrected_cash
        assert result["base_total"] * quantum == Decimal("0.6")
        assert Decimal(str(result["nav"])) == corrected_cash + Decimal("0.6") * 100
    full_quantity = Decimal("0.4") + Decimal("0.6")
    full_fee = full_quantity * 100 * Decimal("0.001")
    assert full_fee == Decimal("0.10")
    for case in ("STATIC", "CALLBACK", "PACKAGE"):
        result = m.expected(case)
        assert result["cash_total"] * quantum == Decimal("1000") - full_quantity * 100 - full_fee
        assert result["fee_count"] * quantum == full_fee
        assert Decimal(str(result["nav"])) == Decimal("1000") - full_fee
    partial = m.expected("CALLBACK_ERROR")
    first_fee = Decimal("0.4") * 100 * Decimal("0.001")
    assert partial["cash_total"] * quantum == Decimal("1000") - Decimal("0.4") * 100 - first_fee
    assert partial["base_total"] * quantum == Decimal("0.4")
    assert partial["fee_count"] * quantum == first_fee
    assert partial["nav"] is None and partial["status"] == "INCOMPLETE"
    assert not any("available" in name or "reserved" in name or "locked" in name for name in partial)
    raw = m.expected("RAW_REJECT")
    assert raw["cash_total"] == 100000 and raw["base_total"] == raw["fills"] == 0
    assert raw["nav"] is None and raw["status"] == "INCOMPLETE"


def test_retention_changes_identity_not_facts_or_goldens(fixture_module):
    m = fixture_module
    requests = [m.build_request(case) for case in CASES[:3]]
    assert [request.retention for request in requests] == ["score", "compact", "audit"]
    assert len({hashlib.sha256(serialized(request).encode()).hexdigest() for request in requests}) == 3
    assert all(replace(request, retention="score") == requests[0] for request in requests)
    assert m.expected("FACTS_SCORE") == m.expected("FACTS_COMPACT") == m.expected("FACTS_AUDIT")


def test_serialization_is_deterministic_and_copies_are_private(fixture_module):
    m = fixture_module
    for case in CASES:
        first, second = m.build_request(case), m.build_request(case)
        assert first == second and first is not second
        assert serialized(first) == serialized(second)
        assert first.currencies[0] is not second.currencies[0]
        assert first.fx[0] is not second.fx[0]
        baseline = serialized(second)
        copied = asdict(first)
        copied["as_of"] = 999
        copied["currencies"][0]["quantum"] = "1"
        assert serialized(first) == baseline == serialized(m.build_request(case))
        golden = m.expected(case)
        golden["origins"]["callback_submissions"] = 999
        golden["cash_total"] = -1
        assert m.expected(case)["origins"]["callback_submissions"] != 999
        assert m.expected(case)["cash_total"] > 0
        assert serialized(m.expected(case)) == serialized(m.expected(case))
