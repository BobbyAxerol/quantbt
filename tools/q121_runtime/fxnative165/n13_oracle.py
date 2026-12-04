"""Independent tiny capital-flow/rollback oracle for live and saved FX packets."""
import math


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def expected_capital_counts(opening_counts, capital_payload):
    require(type(opening_counts) is int and opening_counts >= 0, "invalid opening counts")
    require(isinstance(capital_payload, (tuple, list)) and len(capital_payload) == 4,
            "invalid capital payload")
    require(all(type(v) is int for v in capital_payload), "capital fields must be integers")
    source, destination, currency, amount = capital_payload
    require({source, destination} == {-1, 0} and currency == 0 and amount > 0,
            "oracle requires external/account0 capital in currency0")
    closing = opening_counts + (amount if destination == 0 else -amount)
    require(closing >= 0, "capital withdrawal exceeds opening counts")
    return closing


def fields(packet, expected_type):
    require(isinstance(packet, dict) and packet.get("type") == expected_type,
            "wrong encoded packet type")
    value = packet.get("fields")
    require(isinstance(value, dict), "encoded packet fields required")
    return value


def array(packet, name, dtype, count):
    value = packet.get(name)
    require(isinstance(value, dict) and value.get("dtype") == dtype
            and value.get("shape") == [count], "wrong array schema: " + name)
    values = value.get("values")
    require(isinstance(values, list) and len(values) == count, "wrong array length: " + name)
    expected_type = bool if dtype == "bool" else float if dtype == "float64" else int
    require(all(type(v) is expected_type for v in values), "wrong array element type: " + name)
    if dtype == "float64":
        require(all(math.isfinite(v) for v in values), "nonfinite array: " + name)
    elif dtype.startswith("uint"):
        maximum = 2 ** int(dtype[4:]) - 1
        require(all(0 <= v <= maximum for v in values), "unsigned array out of range: " + name)
    return values


def assert_n13_rollback(prefix, partial, *, failed_operation, capital_payload):
    before = fields(prefix, "FinancialReplayOutputCore")
    after = fields(partial, "FinancialReplayOutputCore")
    require(type(failed_operation) is int and failed_operation == 10_020, "wrong failed operation")
    require(before.get("status") == "COMPLETE" and after.get("status") == "INCOMPLETE",
            "wrong prefix/partial status")
    closing = expected_capital_counts(100_000, capital_payload)
    direction = "DEPOSIT" if capital_payload[1] == 0 else "WITHDRAWAL"
    layouts = {
        "balance_keys": ("uint32", 4), "balance_counts": ("int64", 14),
        "posting_metadata": ("int64", 7), "posting_counts": ("int64", 2),
        "capital_flows": ("int64", 6), "fx_validity_ids": ("uint64", 4),
        "fx_validity_metadata": ("int64", 5), "carry_trace": ("int64", 9),
    }
    for name, (dtype, count) in layouts.items():
        left, right = array(before, name, dtype, count), array(after, name, dtype, count)
        require(left == right, "rollback changed " + name)
    expected = {
        "balance_keys": [0, 0, 0, 1],
        "balance_counts": [closing, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0],
        "posting_metadata": [500, 500, 5, 5, 0, 0, 0],
        "posting_counts": [100_000, closing],
        "capital_flows": [500, 5, *capital_payload],
        "fx_validity_ids": [1, 10_010, 7_001, 1],
        "fx_validity_metadata": [10, 10, 10, 0, 0],
        "carry_trace": [10_010, 10, 10, -1, 1, 0, 0, 0, 1],
    }
    for name, values in expected.items():
        require(after[name]["values"] == values, "wrong independent expected " + name)
    for packet in (before, after):
        for name, value in (("accepted_operations", 1), ("last_committed_operation", 500)):
            require(type(packet.get(name)) is int and packet[name] == value, "wrong " + name)
        orders = fields(packet.get("order_execution"), "OrderExecutionOutputCore")
        for name in ("command_count", "original_fill_count"):
            require(type(orders.get(name)) is int and orders[name] == 0, "unexpected " + name)
        packages = fields(orders.get("packages"), "PackageExecutionCore")
        identities = array(packages, "package_ids", "uint64", 6)
        require(identities == [1, 1, 0, 2, 1, 0], "wrong package identities")
        risk = array(packages, "package_risk", "float64", 16)
        valid = array(packages, "package_risk_valid", "bool", 16)
        for offset in (0, 8):
            for column in (0, 1):
                require(valid[offset + column], "missing package risk authority")
                require(math.isclose(risk[offset + column], 1.0, rel_tol=0, abs_tol=1e-12),
                        "wrong physical/known package residual")
    return dict(cash_counts=closing, posting_counts=[100_000, closing], direction=direction)
