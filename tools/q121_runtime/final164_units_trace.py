"""Complete U03 public-buffer capture and strict first-divergence comparison.

No ledger reconstruction, matching, native import or NumPy dependency. Audit
and lower-retention visible-output certificates remain explicitly distinct.
"""
from dataclasses import asdict
from math import isfinite, isnan
from types import SimpleNamespace

from .final164_units_registry import DimensionError
from .final164_units_normalize import (
    Analytic, Buffer, normalize_arrays, normalize_risk, _freeze, _quanta,
)
from .final164_units_trace_fields import (
    ORDER_LAYOUTS, PACKAGE_LAYOUTS, HISTORY_LAYOUTS, NATIVE_LAYOUTS,
    NATIVE_EXACT, ORDER_EXACT, PACKAGE_EXACT, DECISION_EXACT,
)


def buffer(value):
    if value is None:
        return None
    if not all(hasattr(value, name) for name in ("dtype", "shape", "reshape")):
        raise DimensionError("typed numeric buffer required")
    return Buffer(str(value.dtype), tuple(value.shape), tuple(value.reshape(-1).tolist()))


def _surface(obj, known):
    unknown = {name for name in dir(obj) if not name.startswith("_")} - set(known)
    if unknown:
        raise DimensionError("unknown public trace fields: " + ",".join(sorted(unknown)))


def _schema_buffers(obj, layouts, *, omitted=False):
    result = {}
    seen = set()
    for name, dtype, width, columns in obj.array_schema:
        if name in seen or layouts.get(name) != (dtype, tuple(columns)) or width != len(columns):
            raise DimensionError("unknown trace array/columns: " + name)
        seen.add(name)
        value = buffer(getattr(obj, name))
        if value is None:
            if not omitted or not name.startswith(("report_", "account_report_", "account_operation_", "trace_")):
                raise DimensionError("requested visible array unavailable: " + name)
            result[name] = None
            continue
        if value.dtype != dtype or len(value.values) % width:
            raise DimensionError("trace dtype/width differs: " + name)
        result[name] = value
    return result


def _fixed_buffers(obj, layouts):
    result = {}
    for name, (dtype, width) in layouts.items():
        value = buffer(obj[name] if isinstance(obj, dict) else getattr(obj, name))
        if value is None or value.dtype != dtype or len(value.values) % width:
            raise DimensionError("missing/invalid typed trace: " + name)
        result[name] = value
    return result


class RecordedPolicy:
    """Capture every received callback, including callbacks issuing no command."""
    def __init__(self, policy):
        self.policy = policy
        self.records = []

    def on_order_event(self, context):
        obs = context.observations
        arrays = _schema_buffers(obs, ORDER_LAYOUTS)
        expected = {name for name in ORDER_LAYOUTS if name.startswith(("known_", "received_"))}
        if set(arrays) != expected:
            raise DimensionError("incomplete received decision schema")
        _surface(obs, (*expected, *DECISION_EXACT, "array_schema", "known_balance_count",
                       "known_position_count", "known_position_count_by_side"))
        record = {name: _freeze(getattr(obs, name)) for name in DECISION_EXACT}
        record["arrays"] = arrays
        self.records.append(record)
        submitted = []
        def submit(command):
            context.submit(command)
            submitted.append(command)
        received = SimpleNamespace(received_at=context.received_at, decision_id=context.decision_id,
            observations=obs, known_balance_count=context.known_balance_count,
            known_position_count=context.known_position_count, submit=submit)
        returned = self.policy.on_order_event(received)
        if submitted and returned is not None:
            raise DimensionError("policy mixed submitted and returned commands")
        record["commands"] = tuple(asdict(v) for v in (submitted if returned is None else returned))
        return returned


def capture(result, arm, decisions=()):
    native = result.native
    _surface(native, (*NATIVE_LAYOUTS, *NATIVE_EXACT, "nav", "collateral_adjusted_value", "product_risk_base_nav",
                      "order_execution", "observation_history", "risk_summary"))
    scalars = {name: _freeze(getattr(native, name)) for name in NATIVE_EXACT}
    for name in ("nav", "collateral_adjusted_value", "product_risk_base_nav"):
        value = getattr(native, name)
        scalars[name] = None if value is None else Analytic(value / arm.units.factor, 1e-8)
    order = native.order_execution
    retention = arm.request.retention
    if retention not in ("audit", "score", "compact"):
        raise DimensionError("unregistered retention visibility contract")
    audit = retention == "audit"
    if order is None or (audit and not order.reports_available):
        raise DimensionError("complete public orders/fills required")
    if not audit and order.reports_available:
        raise DimensionError("lower-retention report omission contract changed")
    expected = {name for name in ORDER_LAYOUTS if not name.startswith(("known_", "received_"))}
    orders = _schema_buffers(order, ORDER_LAYOUTS, omitted=not audit)
    if set(orders) != expected:
        raise DimensionError("incomplete order trace schema")
    _surface(order, (*expected, *ORDER_EXACT, "array_schema", "instrument_quantum_exact", "fee_rate_exact", "packages", "algorithms", "liquidity"))
    if order.algorithms is not None or order.liquidity is not None:
        raise DimensionError("unregistered algorithm/liquidity trace")
    _quanta(order, orders, arm.units)
    order_scalars = {name: _freeze(getattr(order, name)) for name in ORDER_EXACT}
    packages = None
    if order.packages is not None:
        package = order.packages
        if audit and not package.audit_available:
            raise DimensionError("package trace omitted")
        _surface(package, (*PACKAGE_LAYOUTS, *PACKAGE_EXACT, "array_schema"))
        arrays = _schema_buffers(package, PACKAGE_LAYOUTS, omitted=not audit)
        if set(arrays) != set(PACKAGE_LAYOUTS):
            raise DimensionError("incomplete package trace schema")
        packages = dict(scalars={name: _freeze(getattr(package, name)) for name in PACKAGE_EXACT},
                        arrays=normalize_arrays("packages", arrays, arm.units))
    history = result.observation_history
    if history is None or not history.complete or set(history.buffers) != set(HISTORY_LAYOUTS):
        raise DimensionError("complete untruncated observation history required")
    if set(history.header) != {"schema_version", "complete", "issues"}:
        raise DimensionError("unknown history header dimensions")
    arrays = _fixed_buffers(dict(history.buffers), HISTORY_LAYOUTS)
    visibility = dict(retention=retention,
        certificate="FULL_PUBLIC_TRACE_AUDIT" if audit else "VISIBLE_ECONOMIC_OUTPUTS_EXPLICIT_OMISSIONS",
        reports="AVAILABLE" if order.reports_available else "OMITTED_BY_RETENTION",
        omitted_order_arrays=tuple(name for name, value in orders.items() if value is None),
        audit_posting_rows=native.audit_posting_rows)
    return dict(visibility=visibility, native=scalars, native_arrays=normalize_arrays("native", _fixed_buffers(native, NATIVE_LAYOUTS), arm.units),
        risk=normalize_risk(native.risk_summary(), arm.units),
        orders=order_scalars, order_arrays=orders, packages=packages,
        history_header=_freeze(dict(history.header)), history=normalize_arrays("history", arrays, arm.units),
        decisions=tuple(decisions))


def compare_trace(left, right, path="trace"):
    """No re-sorting, clipping, relative epsilon, masked-value omission or retry."""
    if type(left) is not type(right):
        raise AssertionError(path + ": type differs")
    if isinstance(left, Analytic):
        if left.tolerance != right.tolerance:
            raise AssertionError(path + ": tolerance differs")
        a, b = left.value, right.value
        if isnan(a) and isnan(b):
            return
        if not isfinite(a) or not isfinite(b) or abs(a - b) > left.tolerance:
            raise AssertionError(f"{path}: analytic differs: {a!r} != {b!r}")
    elif isinstance(left, Buffer):
        compare_trace(left.dtype, right.dtype, path + ".dtype")
        compare_trace(left.shape, right.shape, path + ".shape")
        compare_trace(left.values, right.values, path + ".values")
    elif isinstance(left, dict):
        if left.keys() != right.keys():
            raise AssertionError(path + ": field roster differs")
        for key in left:
            compare_trace(left[key], right[key], path + "." + str(key))
    elif isinstance(left, tuple):
        if len(left) != len(right):
            raise AssertionError(path + ": length differs")
        for i, (a, b) in enumerate(zip(left, right, strict=True)):
            compare_trace(a, b, f"{path}[{i}]")
    elif type(left) is float:
        raise DimensionError(path + ": unregistered bare float")
    elif left != right:
        raise AssertionError(f"{path}: exact value differs: {left!r} != {right!r}")
