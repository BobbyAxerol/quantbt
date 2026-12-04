"""Unit-keyed normalization of explicit price, risk and quantum fields."""
from dataclasses import dataclass, replace
from fractions import Fraction

from .final164_units import DimensionError, scaled


@dataclass(frozen=True)
class Analytic:
    value: float
    tolerance: float


@dataclass(frozen=True)
class Buffer:
    dtype: str
    shape: tuple
    values: tuple


def _freeze(value):
    if isinstance(value, dict):
        return {k: _freeze(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return tuple(_freeze(v) for v in value)
    if type(value) not in (type(None), bool, int, float, str):
        raise DimensionError("unregistered scalar trace value")
    return value


def _float_buffer(value, factors, tolerance):
    if len(factors) != len(value.values):
        raise DimensionError("dimensional join length differs")
    return replace(value, values=tuple(Analytic(v / float(s), tolerance) for v, s in zip(value.values, factors, strict=True)))


def _exact_prices(arrays, units):
    # Price witnesses used exact equality in the retained oracle. Validate the
    # transformed binary witness against ingress, then relabel it to its sealed
    # original binary witness; do not introduce a price-comparison epsilon.
    sources = {}
    def add(key, original, transformed):
        table = sources.setdefault(key, {})
        if transformed in table and table[transformed] != original:
            raise DimensionError("nonbijective binary price normalization")
        table[transformed] = original
    for kind, values in ((0, units.request.fx), (1, units.request.marks)):
        for i, value in enumerate(values):
            if value is not None:
                factor = units.fx(i) if kind == 0 else units.mark(i)
                add((kind, i), value.value, scaled(value.value, factor))
    bundle = units.request.carry_bundle
    for event in (() if bundle is None else bundle.events):
        if event.kind in ("fx", "mark"):
            kind, i = (0 if event.kind == "fx" else 1), event.payload[0]
            factor = units.fx(i) if kind == 0 else units.mark(i)
            add((kind, i), float(event.reference), float(scaled(event.reference, factor)))
    keys = arrays["price_keys"].values
    values = arrays["price_values"]
    if len(keys) != 2 * len(values.values):
        raise DimensionError("price key/value join differs")
    normalized = []
    for i, value in enumerate(values.values):
        key = keys[2 * i:2 * i + 2]
        if value not in sources.get(key, {}):
            raise DimensionError("committed price differs from exact transformed ingress")
        normalized.append(Analytic(sources[key][value], 0.0))
    return replace(values, values=tuple(normalized))


def normalize_arrays(group, arrays, units):
    """Every float buffer has an explicit unit and key join, or fails closed."""
    arrays = dict(arrays)
    def rows(name, width):
        values = arrays[name].values
        return tuple(values[i:i + width] for i in range(0, len(values), width))
    for name, value in tuple(arrays.items()):
        if value is None or value.dtype != "float64":
            continue
        tolerance = 1e-8  # Existing family164_oracle._near; never a new epsilon.
        if group == "history" and name == "price_values":
            arrays[name] = _exact_prices(arrays, units)
            continue
        elif name in ("position_basis", "position_posting_basis", "product_trade_basis", "product_trace_basis", "product_profile_strike"):
            key, width, index, repeat = {
                "position_basis": ("position_keys", 2, 1, 1),
                "position_posting_basis": ("position_posting_keys", 6, 5, 2),
                "product_trade_basis": ("product_basis_keys", 2, 1, 1),
                "product_trace_basis": ("product_trace_metadata", 10, 2, 2),
                "product_profile_strike": ("product_profile_metadata", 9, 0, 1),
            }[name]
            factors = [units.mark(row[index]) for row in rows(key, width) for _ in range(repeat)]
            tolerance = 1e-10  # Existing family/calendar position-basis tolerance.
        elif name == "position_value":
            # The observation API exposes economic_value_native, not its FX
            # conversion into reporting units. Accepted linear contracts settle
            # in reporting currency, but the unit law must still be explicit.
            factors = [units.currency(units.request.instruments[i].settlement) for _a, i in rows("position_keys", 2)]
        elif name in ("nav", "account_nav", "risk_unit_values", "product_scenario_values"):
            factors = [units.factor] * len(value.values)
        elif group == "packages" and name == "package_risk":
            # Accepted plans have NO hedge mandate. Residuals are unavailable
            # zero sentinels; unknown_seconds is a duration, never money.
            valid = arrays["package_risk_valid"].values
            if any(v for i, v in enumerate(valid) if i % 8 != 5):
                raise DimensionError("package residual factor unit is not declared by accepted profile")
            factors = [1] * len(value.values)
            tolerance = 0.0
        elif group == "packages" and name == "mandate_values":
            valid = arrays["mandate_valid"].values
            if any(valid):
                raise DimensionError("unregistered residual mandate target/tolerance/exposure")
            if len(value.values) != 3 * len(valid) or any(v != 0 for v in value.values):
                raise DimensionError("invalid absent-mandate zero sentinel")
            factors = [1] * len(value.values)
            tolerance = 0.0
        elif name == "product_risk_values":
            if value.values:
                raise DimensionError("unregistered product delta/gamma factor dimension")
            factors = []
        else:
            raise DimensionError("unknown floating trace dimension: " + group + "." + name)
        arrays[name] = _float_buffer(value, factors, tolerance)
    return arrays


def _quanta(order, arrays, units):
    bindings = {b.symbol: b for b in units.request.order_bundle.instruments}
    keys = arrays["instrument_keys"].values
    symbols = keys[::4]
    factors = [factor for symbol in symbols for factor in units.grids(bindings[symbol])]
    raw = tuple(Fraction(v) for v in order.instrument_quantum_exact)
    coefficients = arrays["instrument_quantum_coefficients"].values
    scales = arrays["instrument_quantum_scales"].values
    valid = arrays["instrument_quantum_valid"].values
    if not len(raw) == len(factors) == len(coefficients) == len(scales) == len(valid):
        raise DimensionError("exact quantum metadata join differs")
    for exact, coefficient, scale, ok in zip(raw, coefficients, scales, valid, strict=True):
        if ok and exact != Fraction(coefficient, 10 ** scale):
            raise DimensionError("quantum numeric view differs from exact string")
    # Decimal coefficient/scale spelling may change, but the grid is EXACT.
    arrays.pop("instrument_quantum_coefficients")
    arrays.pop("instrument_quantum_scales")
    arrays["instrument_quantum_exact"] = tuple(v / s for v, s in zip(raw, factors, strict=True))
    # Admitted real pilots have local quote-notional percentage fees only.
    for binding in bindings.values():
        quote = binding.quote if binding.kind == "spot" else units.request.instruments[binding.instrument].settlement
        if any(f.basis != "quote_notional" or f.currency != quote for f in binding.maker_fees + binding.taker_fees):
            raise DimensionError("full trace fee-coefficient registry requires admitted local quote fees")
    arrays["fee_rate_exact"] = tuple(Fraction(v) for v in order.fee_rate_exact)


def normalize_risk(report, units):
    """Typed public RiskReport tree, including IM/MM, scenarios and liquidity."""
    if report is None:
        return None
    if type(report) is not dict:
        raise DimensionError("unknown actual risk report schema")
    def record(value, exact, money="", children=None):
        children = {} if children is None else children
        if type(value) is not dict or set(value) != set(exact.split()) | set(money.split()) | set(children):
            raise DimensionError("unknown risk report fields/dimensions")
        out = {k: _freeze(value[k]) for k in exact.split()}
        for name in money.split():
            v = value[name]
            out[name] = None if v is None else Analytic(v / units.factor, 1e-8)
        for name, convert in children.items():
            out[name] = convert(value[name])
        return out
    def many(convert):
        return lambda values: tuple(convert(v) for v in values)
    def flags(value):
        return record(value, "unavailable negative_nav margin_breach currency_shortfall borrow_recall_pending settlement_pending")
    def exposure(values):
        return tuple((currency, Analytic(value / float(units.currency(currency)), 1e-8)) for currency, value in values)
    def factors(values):
        if values:
            raise DimensionError("unregistered actual risk factor delta/gamma/target/tolerance dimensions")
        return ()
    def liquidity(value):
        return record(value, "currency horizon available_count reserved_count locked_count eligible_settled_inflow_count due_outflow_count liquidity_count shortfall_count recalled settlement_pending",
                      "shortfall_risk_value")
    def scenario(value):
        return record(value, "scenario_id", "nav eligible_collateral nav_loss collateral_loss loss")
    def unit(value):
        return record(value, "account position_lots profile_id profile_revision method status issues",
            "nav eligible_collateral gross_exposure initial_margin maintenance_margin initial_shortfall maintenance_shortfall currency_shortfall_risk_value",
            dict(flags=flags, currency_exposures=exposure, factors=factors, liquidity=many(liquidity), scenarios=many(scenario)))
    def snapshot(value):
        return None if value is None else record(value, "status", children=dict(flags=flags, units=many(unit)))
    def path(value):
        return record(value, "completed_mask completed_commitments rejection", children=dict(snapshot=snapshot))
    def adverse(value):
        return record(value, "account status",
            "minimum_nav minimum_collateral maximum_initial_shortfall maximum_maintenance_shortfall maximum_currency_shortfall_risk_value",
            dict(flags=flags))
    def action(value):
        return record(value, "action_id disposition financial_error",
            "maintenance_deficit_reduction currency_shortfall_reduction actual_fee_cost", dict(preview=snapshot))
    def planner(value):
        return record(value, "status restrict_new_risk cancel_commitments ranked_action_ids attempted retry_budget",
                      children=dict(actions=many(action)))
    if report.get("risk_currency") != units.request.reporting_currency:
        raise DimensionError("mixed actual risk/reporting denomination")
    return record(report, "schema_version as_of risk_currency execution_integration_pending",
        children=dict(actual=snapshot, projected=path, completion_paths=many(path), adverse=many(adverse), planner=planner))
