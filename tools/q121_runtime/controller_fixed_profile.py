"""Exact-input witnesses for fixed controls, not a general Rust flow solver."""
import ast
from dataclasses import fields, is_dataclass
from decimal import Decimal
import json
import math

from . import controller_output_inventory as inventory
from .controller_error_ingress import Uncertified, _need, _calls, rust

REVIEW = "docs/upgrades/q121-16/packet_b_error_route_reconciliation.json"
REVIEW_SHA256 = "e5f17207d2dad87f6781bdba96d666127eebc25b84152d4d8bdd04db4de8ff33"
OBS = "src/quantbt/backends/financial_observations.py"
CONVERTERS = ("unsigned", "physical", "currency", "instrument", "exact", "small")


def exact_integer(value, low, high, field):
    _need(type(value) is int and low <= value <= high, "typed integer argument: " + field)
    return value


def exact_decimal(value, *, positive=False):
    _need(type(value) is str and value.isascii(), "exact decimal primitive")
    try:
        result = Decimal(value)
    except Exception as error:
        raise Uncertified("exact decimal syntax") from error
    _need(result.is_finite(), "finite exact decimal")
    parts = result.as_tuple()
    _need(type(parts.exponent) is int and -18 <= parts.exponent <= 0,
          "fixed decimal scale")
    coefficient = int("".join(map(str, parts.digits))) * (-1 if parts.sign else 1)
    _need(-(1 << 127) < coefficient < (1 << 127), "fixed decimal coefficient")
    _need(not positive or result > 0, "positive exact quantum")
    return result


def same_typed(value, expected, path="request"):
    """Exact classes/primitives avoid bool/int equality and arbitrary getters."""
    _need(type(value) is type(expected), "fixed typed identity: " + path)
    if is_dataclass(expected):
        _need(type(expected).__dataclass_params__.frozen, "frozen request record")
        for field in fields(expected):
            same_typed(getattr(value, field.name), getattr(expected, field.name), path + "." + field.name)
    elif type(expected) is tuple:
        _need(len(value) == len(expected), "fixed tuple length: " + path)
        for index, (item, other) in enumerate(zip(value, expected, strict=True)):
            same_typed(item, other, path + f"[{index}]")
    else:
        _need(type(expected) in (type(None), bool, int, float, str), "fixed scalar class")
        _need(type(value) is not float or math.isfinite(value), "fixed finite float")
        _need(value == expected, "fixed scalar value: " + path)


def _review(root):
    path = root / REVIEW
    _need(path.is_file() and not path.is_symlink()
          and inventory.digest(path) == REVIEW_SHA256, "fixed review identity")
    review = json.loads(path.read_bytes())
    _need(len(review["sites"]) == 47, "complete47 site review")
    sources = {}
    for name, row in review["sources"].items():
        path = root / row["path"]
        _need(path.is_file() and not path.is_symlink()
              and inventory.digest(path) == row["sha256"], "fixed source drift: " + row["path"])
        sources[name] = path.read_text()
    return review, sources


def exclusions(request):
    """Each predicate is tied to the reviewed option/match guard, not a file."""
    f, b = request.financial, request.financial.order_bundle
    _need(b is not None and b.initial_risk is not None and f.carry_bundle is not None,
          "fixed order/initial-risk/carry components required")
    kinds = {row.kind for row in f.carry_bundle.events}
    predicates = {
        "H01": "fx" not in kinds, "H02": "fx_invalidate" not in kinds,
        "H03": "mark" not in kinds,
        "H15": not f.operations and b.package_bundle is None and not b.recorded_reports
               and b.initial_risk.planner is None,
        "H21": b.algorithm_bundle is None, "H22": b.business_response_plan is None,
        "H28": b.package_bundle is None, "H30": not b.fee_profiles,
        **{f"H{i:02}": f.product_bundle is None for i in range(31, 36)},
        "H36": b.initial_risk.planner is None and f.risk_request is None,
        "H37": b.initial_risk.planner is None and f.risk_request is None,
    }
    _need(len(predicates) == 15 and all(predicates.values()), "fixed exclusion predicate changed")
    _need(b.initial_risk is not None and b.risk_observation_plan is not None,
          "initial risk remains required")
    _need(f.observation_plan is not None and f.observation_plan.capture_events is True,
          "requested observations remain required")
    _need(b.instruments[2].maker_fees and b.instruments[2].taker_fees,
          "binding fee path remains active")
    return tuple(sorted(predicates))


def argument_witnesses(request):
    """Validate the fixed caller values; never reinterpret all payloads as IDs."""
    f, b = request.financial, request.financial.order_bundle
    c, o = f.carry_bundle, f.observation_plan
    for row in c.events:
        for name in ("event_id", "source_id", "source_sequence"):
            exact_integer(getattr(row, name), 0, (1 << 63)-1, name)
        for name in ("microstep", "revision"):
            exact_integer(getattr(row, name), 0, (1 << 32)-1, name)
        _need(not row.causes and not row.fees, "fixed empty supplied causes/fees")
        for value in row.payload:
            exact_integer(value, -(1 << 63), (1 << 63)-1, "signed payload")
        exact_decimal(row.rate)
        exact_decimal(row.reference)
        if row.kind == "redeem_request":
            exact_integer(row.payload[0], 0, (1 << 32)-1, "redeem.account")
            for index in (1, 2):
                exact_integer(row.payload[index], 0, (1 << 16)-1, "redeem.currency")
        elif row.kind in ("redeem_accept", "redeem_payment"):
            exact_integer(row.payload[0], 0, (1 << 63)-1, "redeem.request")
    for name in ("maximum_events", "max_events_per_timestamp", "max_microstep"):
        exact_integer(getattr(c, name), 0, (1 << 32)-1, name)
    exact_integer(f.maximum_operations, 0, (1 << 32)-1, "maximum_operations")
    for account in f.accounts:
        exact_integer(account, 0, (1 << 32)-1, "account")
    for currency in f.currencies:
        exact_decimal(currency.quantum, positive=True)
        _need(currency.rounding == "half_even", "fixed rounding")
    for item in f.instruments:
        exact_decimal(item.quantity_quantum, positive=True)
        exact_decimal(item.multiplier, positive=True)
        exact_integer(item.settlement, 0, len(f.currencies)-1, "settlement")
        _need(item.product == "linear" and item.price_domain == "positive", "fixed instrument domain")
    for item in b.instruments:
        price, quantity = exact_decimal(item.price_quantum, positive=True), exact_decimal(
            item.quantity_quantum, positive=True)
        _need(quantity * item.maximum_lots == 100, "fixed quantity conversion")
        _need(price * item.upper_price_ticks in (Decimal(2500), Decimal(125)), "fixed price conversion")
        _need(item.lower_price_ticks is None, "fixed lower band")
        for fee in (*item.maker_fees, *item.taker_fees):
            exact_integer(fee.currency, 0, len(f.currencies)-1, "fee.currency")
            exact_decimal(fee.rate)
    _need(o.schema_version == 1 and o.opening_at <= f.as_of
          and 2 <= o.maximum_snapshots <= 100000
          and len(o.grid_times)+2 <= o.maximum_snapshots
          and tuple(sorted(set(o.grid_times))) == o.grid_times
          and all(o.opening_at <= t <= f.as_of for t in o.grid_times), "observation horizon arguments")
    return dict(carry_limits=(c.maximum_events, c.max_events_per_timestamp, c.max_microstep),
        operation_capacity=f.maximum_operations, account_ids=f.accounts,
        currency_ids=tuple(range(len(f.currencies))), instrument_ids=tuple(range(len(f.instruments))),
        quantity_products=(100, 100, 100), price_products=(2500, 2500, 125),
        signed_signal_preserved=True, initial_risk_present=True, observation_plan_present=True)


def caller_census(root, pins):
    """Record every converter reference; a census alone is not reachability."""
    rows = []
    for path in sorted(p for p in pins if p.startswith("rust/native_event/src/") and p.endswith(".rs")):
        tokens = rust._tokens((root / path).read_text())
        for helper in CONVERTERS:
            for index, args, _ in _calls(tokens, helper):
                rows.append(dict(path=path, line=tokens[index].line, helper=helper,
                    arguments=[" ".join(t.text for t in argument) for argument in args]))
    return rows


def observation_witness(sources):
    tree = ast.parse(sources["observation_adapter"])
    assignment = next(n for n in tree.body if isinstance(n, ast.Assign)
                      and any(isinstance(t, ast.Name) and t.id == "_NATIVE_DTYPES" for t in n.targets))
    expected = {ast.literal_eval(k): ast.literal_eval(v.args[0])
                for k, v in zip(assignment.value.keys, assignment.value.values, strict=True)}
    tokens = rust._tokens(sources["observation_ingress"])
    getter_types = {}
    for index, token in enumerate(tokens):
        if token.text == "getters" and index+2 < len(tokens) and tokens[index+1].text == "!":
            args, _ = rust._arguments(tokens, index+2)
            for argument in args:
                values = [t.text for t in argument]
                if values:
                    _need(len(values) == 3 and values[1] == ":", "typed getter declaration")
                    getter_types[values[0]] = values[2]
    dtypes = {"i64":"int64", "u64":"uint64", "u32":"uint32", "u8":"uint8", "f64":"float64", "bool":"bool"}
    _need(len(expected) == 24 and {k:dtypes[v] for k,v in getter_types.items()} == expected,
          "complete24 typed observation getters")
    _need("PyArray1<$ty>" in sources["observation_ingress"]
          and "make_nonwriteable" in sources["observation_ingress"], "flat readonly getter ownership")
    functions = {n.name:n for n in tree.body if isinstance(n, ast.FunctionDef)}
    mapping_names = set()
    for call in ast.walk(tree):
        if isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id == "_named_mapping":
            _need(len(call.args) == 2 and isinstance(call.args[1], ast.Constant), "literal mapping name callers")
            mapping_names.add(call.args[1].value)
    _need(mapping_names == {"header", "buffers"}, "finite mapping names")
    cause = [n for n in ast.walk(functions["_native_field"]) if isinstance(n, ast.Raise)]
    _need(len(cause) == 1 and isinstance(cause[0].cause, ast.Name), "missing getter cause retained")
    return dict(getter_dtypes=expected, flat_native_arrays=True, mapping_names=sorted(mapping_names),
        validity_names=("nav", "account_nav", "position_value"),
        offset_names=("account_offsets", "wallet_offsets", "position_offsets", "price_offsets"),
        missing_getter_chain="EXCLUDED_ONLY_FOR_EXACT_CLASS_WITH_PINNED24_GETTERS",
        foreign_owner_or_dtype="UNQUALIFIED_NOT_A_FIXED_NATIVE_OWNER",
        runtime_getter_values_checked=False, actual_ownership_checked=False)


def profile(case_id, envelope=None, *, root=inventory.ROOT):
    from .controller_controls import pilot_roster, request_sha256
    root = root.resolve()
    review, sources = _review(root)
    pins = inventory.verify_build_sources(root)
    roster = pilot_roster()
    _need(case_id in roster, "registered case ID required")
    expected = roster[case_id]
    request = expected if envelope is None else envelope
    same_typed(request, expected)
    identity = inventory.authenticate_request(case_id, request)
    _need(identity == request_sha256(request), "fixed request fingerprint")
    excluded = exclusions(request)
    arguments = argument_witnesses(request)
    observations = observation_witness(sources)
    sites = [dict(row, fixed_profile_status=("EXCLUSION_WITNESS_VERIFIED" if row["id"] in excluded
        else "ARGUMENT_WITNESS_CALLER_CLOSURE_HELD" if row["group"] == "R"
        else "TYPED_GETTER_WITNESS_ROUTE_COMPOSITION_HELD")) for row in review["sites"]]
    return dict(schema="quantbt.fixed_profile_witness.v1", case_id=case_id, request_sha256=identity,
        wheel_sha256=inventory.WHEEL_SHA256, sites=sites, exclusions=excluded,
        argument_witnesses=arguments, observation_witness=observations,
        converter_references=caller_census(root, pins),
        source_reference=dict(review_sha256=REVIEW_SHA256, build_sources=len(pins)),
        complete_output_bound=False, native_execution_authorized=False,
        remaining=["ACTIVE_SHARED_CALLER_ARGUMENT_FLOW_NOT_CLOSED_BY_CENSUS",
            "ROUTE_SPECIFIC_TRACEBACK_AND_CAPTURE_ERROR_COMPOSITION_REQUIRED"])
