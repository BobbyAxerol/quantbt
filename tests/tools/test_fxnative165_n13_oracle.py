"""Independent cold N13 contracts; no retained packets or native execution."""
from copy import deepcopy

import pytest

from tools.q121_runtime.fxnative165.n13_oracle import (
    assert_n13_rollback, expected_capital_counts,
)


CASES = [
    pytest.param((0, -1, 0, 700), 99_300, "WITHDRAWAL", id="withdrawal"),
    pytest.param((-1, 0, 0, 700), 100_700, "DEPOSIT", id="deposit"),
]
ROLLBACK_ARRAYS = (
    "balance_keys", "balance_counts", "posting_metadata", "posting_counts",
    "capital_flows", "fx_validity_ids", "fx_validity_metadata", "carry_trace",
)
PACKAGE_ARRAYS = ("package_ids", "package_risk", "package_risk_valid")


def _array(dtype, values):
    return {"dtype": dtype, "shape": [len(values)], "values": list(values)}


def _packet(status, closing, source, destination):
    return {"type": "FinancialReplayOutputCore", "fields": {
        "status": status, "accepted_operations": 1,
        "last_committed_operation": 500,
        "balance_keys": _array("uint32", [0, 0, 0, 1]),
        "balance_counts": _array("int64", [closing, 0, 0, 0, 0, 0, 0,
                                            1, 0, 0, 0, 0, 0, 0]),
        "posting_metadata": _array("int64", [500, 500, 5, 5, 0, 0, 0]),
        "posting_counts": _array("int64", [100_000, closing]),
        "capital_flows": _array("int64", [500, 5, source, destination, 0, 700]),
        "fx_validity_ids": _array("uint64", [1, 10_010, 7_001, 1]),
        "fx_validity_metadata": _array("int64", [10, 10, 10, 0, 0]),
        "carry_trace": _array("int64", [10_010, 10, 10, -1, 1, 0, 0, 0, 1]),
        "order_execution": {"type": "OrderExecutionOutputCore", "fields": {
            "command_count": 0, "original_fill_count": 0,
            "packages": {"type": "PackageExecutionCore", "fields": {
                "package_ids": _array("uint64", [1, 1, 0, 2, 1, 0]),
                "package_risk": _array("float64", [1., 1., 1., 0., 1., 0., 1., 1.] * 2),
                "package_risk_valid": _array("bool", [True] * 16),
            }},
        }},
    }}


def _fixtures(payload, closing):
    return (_packet("COMPLETE", closing, payload[0], payload[1]),
            _packet("INCOMPLETE", closing, payload[0], payload[1]))


def _encoded_array(packet, name):
    fields = packet["fields"]
    if name in PACKAGE_ARRAYS:
        fields = fields["order_execution"]["fields"]["packages"]["fields"]
    return fields[name]


def _check(prefix, partial, payload, *, failed_operation=10_020):
    before = deepcopy((prefix, partial, payload))
    try:
        return assert_n13_rollback(prefix, partial,
                                   failed_operation=failed_operation,
                                   capital_payload=payload)
    finally:
        assert (prefix, partial, payload) == before


@pytest.mark.parametrize("payload,closing,direction", CASES)
def test_expected_capital_counts_are_exact(payload, closing, direction):
    actual = expected_capital_counts(100_000, payload)
    assert type(actual) is int
    assert actual == closing
    large = expected_capital_counts(2**60 + 100_000, payload)
    assert type(large) is int
    assert large == 2**60 + closing


@pytest.mark.parametrize("payload", [
    (), (0, -1, 0), (0, -1, 0, 700, 1), None, "0,-1,0,700",
    (0, 0, 0, 700), (-1, -1, 0, 700), (1, -1, 0, 700),
    (-1, 1, 0, 700), (0, 1, 0, 700), (0, -2, 0, 700),
    (0, -1, 1, 700), (0, -1, -1, 700),
    (0, -1, 0, 0), (0, -1, 0, -700), (0, -1, 0, 700.0),
    (0, -1, 0, "700"), (0, -1, 0, None),
    (False, -1, 0, 700), (-1, False, 0, 700),
    (0, -1, False, 700), (0, -1, 0, True), (0, -1, 0, False),
    (0.0, -1, 0, 700), (-1, 0.0, 0, 700), (0, -1, 0.0, 700),
])
def test_invalid_capital_payload_raises_assertion(payload):
    with pytest.raises(AssertionError):
        expected_capital_counts(100_000, payload)


@pytest.mark.parametrize("opening", [True, False, 100_000.0, "100000", None])
def test_opening_counts_require_an_integer_not_bool(opening):
    with pytest.raises(AssertionError):
        expected_capital_counts(opening, (0, -1, 0, 700))


@pytest.mark.parametrize("payload,closing,direction", CASES)
def test_full_rollback_checker_is_nonmutating(payload, closing, direction):
    prefix, partial = _fixtures(payload, closing)
    assert _check(prefix, partial, payload) == {
        "cash_counts": closing, "posting_counts": [100_000, closing],
        "direction": direction,
    }


@pytest.mark.parametrize("payload,closing,direction", CASES)
@pytest.mark.parametrize("side", [0, 1], ids=["prefix", "partial"])
@pytest.mark.parametrize("name", ROLLBACK_ARRAYS)
def test_every_rollback_array_value_is_preserved(payload, closing, direction, side, name):
    size = len(_encoded_array(_fixtures(payload, closing)[side], name)["values"])
    for index in range(size):
        packets = _fixtures(payload, closing)
        _encoded_array(packets[side], name)["values"][index] += 1
        with pytest.raises(AssertionError):
            _check(*packets, payload)


@pytest.mark.parametrize("side", [0, 1], ids=["prefix", "partial"])
@pytest.mark.parametrize("name", ROLLBACK_ARRAYS + PACKAGE_ARRAYS)
@pytest.mark.parametrize("corruption", ["dtype", "length", "rank"])
def test_encoded_array_dtype_and_shape_are_checked(side, name, corruption):
    payload = (0, -1, 0, 700)
    packets = _fixtures(payload, 99_300)
    array = _encoded_array(packets[side], name)
    if corruption == "dtype":
        array["dtype"] = "float32"
    elif corruption == "length":
        array["shape"] = [len(array["values"]) + 1]
    else:
        array["shape"] = [1, len(array["values"])]
    with pytest.raises(AssertionError):
        _check(*packets, payload)


@pytest.mark.parametrize("side,name,value", [
    (0, "status", "INCOMPLETE"), (1, "status", "COMPLETE"),
    (0, "accepted_operations", 0), (1, "accepted_operations", 0),
    (0, "accepted_operations", 2), (1, "accepted_operations", 2),
    (0, "last_committed_operation", 501), (1, "last_committed_operation", 501),
])
def test_status_and_committed_operation_authority(side, name, value):
    payload = (0, -1, 0, 700)
    packets = _fixtures(payload, 99_300)
    packets[side]["fields"][name] = value
    with pytest.raises(AssertionError):
        _check(*packets, payload)


@pytest.mark.parametrize("failed_operation", [0, 500, 10_010, 10_021, None])
def test_failed_operation_must_be_the_uncommitted_fx_event(failed_operation):
    payload = (0, -1, 0, 700)
    with pytest.raises(AssertionError):
        _check(*_fixtures(payload, 99_300), payload, failed_operation=failed_operation)


@pytest.mark.parametrize("payload,closing,direction", CASES)
@pytest.mark.parametrize("delta", [-1, 1, 1e-9])
def test_joint_cash_corruption_cannot_pass_by_equality(payload, closing, direction, delta):
    packets = _fixtures(payload, closing)
    for packet in packets:
        _encoded_array(packet, "balance_counts")["values"][0] = closing + delta
        _encoded_array(packet, "posting_counts")["values"][1] = closing + delta
    with pytest.raises(AssertionError):
        _check(*packets, payload)


def test_payload_direction_cannot_be_inferred_from_matching_bad_packets():
    withdrawal = (0, -1, 0, 700)
    packets = _fixtures((-1, 0, 0, 700), 100_700)
    with pytest.raises(AssertionError):
        _check(*packets, withdrawal)


@pytest.mark.parametrize("index", [0, 1, 8, 9])
@pytest.mark.parametrize("value", [False, 1, None])
def test_each_package_residual_requires_a_true_boolean_mask(index, value):
    payload = (0, -1, 0, 700)
    prefix, partial = _fixtures(payload, 99_300)
    _encoded_array(partial, "package_risk_valid")["values"][index] = value
    with pytest.raises(AssertionError):
        _check(prefix, partial, payload)


@pytest.mark.parametrize("index", [0, 1, 8, 9])
@pytest.mark.parametrize("value", [0., 1. + 2e-12, 1. - 2e-12, float("nan"), float("inf")])
def test_each_package_residual_rejects_invalid_factors(index, value):
    payload = (0, -1, 0, 700)
    prefix, partial = _fixtures(payload, 99_300)
    _encoded_array(partial, "package_risk")["values"][index] = value
    with pytest.raises(AssertionError):
        _check(prefix, partial, payload)


@pytest.mark.parametrize("index", [0, 1, 8, 9])
@pytest.mark.parametrize("delta", [-5e-13, 5e-13])
def test_factor_absolute_tolerance_is_one_trillionth(index, delta):
    payload = (0, -1, 0, 700)
    prefix, partial = _fixtures(payload, 99_300)
    _encoded_array(partial, "package_risk")["values"][index] += delta
    assert _check(prefix, partial, payload)["cash_counts"] == 99_300


@pytest.mark.parametrize("ids", [[1, 1, 0, 1, 1, 0], [1, 1, 0, 3, 1, 0]])
def test_both_distinct_package_identities_are_required(ids):
    payload = (0, -1, 0, 700)
    prefix, partial = _fixtures(payload, 99_300)
    _encoded_array(partial, "package_ids")["values"] = ids
    with pytest.raises(AssertionError):
        _check(prefix, partial, payload)


@pytest.mark.parametrize("name", ["command_count", "original_fill_count"])
def test_failed_fx_event_cannot_leave_generated_order_or_fill(name):
    payload = (0, -1, 0, 700)
    prefix, partial = _fixtures(payload, 99_300)
    partial["fields"]["order_execution"]["fields"][name] = 1
    with pytest.raises(AssertionError):
        _check(prefix, partial, payload)
