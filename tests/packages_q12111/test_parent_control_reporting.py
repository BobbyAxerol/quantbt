"""Pure projection controls; no native owner or accounting is constructed."""
from types import SimpleNamespace

import numpy as np
import pytest

from quantbt.backends._package_parent_reporting import parent_control_summary
from quantbt.contracts._shared import ContractError
from quantbt.contracts.compatibility import BoundaryHandshakeV1, require_native_boundary
from quantbt.core.package_parent_control import CAPABILITY, required_capabilities


def snapshot():
    fields = {
        "parent_ids": ("uint64", ("package_id", "revision", "known_revision", "active_attempt"), [10, 1, 0, 0]),
        "parent_values": ("int64", ("original_target_units", "accepted_target_units", "known_target_units", "actual_matched_units", "known_matched_units", "eligible_units", "terminal_unfilled_units"), [10, 8, 10, 5, 3, 3, 0]),
        "parent_flags": ("bool", ("canceled", "known_canceled", "active_attempt_valid", "terminal"), [False, False, False, False]),
        "command_ids": ("uint64", ("package_id", "command_id", "expected_revision", "new_revision", "request_event_id"), [10, 600, 0, 1, 700]),
        "command_values": ("int64", ("target_total_units", "requested_at", "effective_at", "received_at", "accepted_target_units"), [8, 20, 24, 28, 8]),
        "command_flags": ("bool", ("target_valid", "requested_valid", "effective_valid", "received_valid", "accepted_valid", "accepted", "delivered", "request_event_id_valid", "accepted_target_valid"), [True, True, True, True, True, True, False, True, True]),
        "attempt_ids": ("uint64", ("package_id", "token", "revision", "quote_id", "cause_event_id"), [10, 1, 0, 77, 800]),
        "attempt_values": ("int64", ("units",), [2]),
        "attempt_flags": ("bool", ("quote_id_valid", "cause_event_id_valid", "outcome_valid", "committed", "delivered", "eligible"), [True, True, True, True, False, False]),
    }
    value = SimpleNamespace(schema_version=1, actions=["replace_total"], reasons=[None])
    value.array_schema = [(name, dtype, len(columns), columns) for name, (dtype, columns, _) in fields.items()]
    for name, (dtype, _, values) in fields.items():
        setattr(value, name, np.asarray(values, dtype=dtype))
    return value


def test_projection_retains_physical_known_quantities_and_distinct_clocks():
    output = snapshot()
    view = parent_control_summary(output)
    assert view["parents"][0]["actual_matched_units"] == 5
    assert view["parents"][0]["known_matched_units"] == 3
    assert view["parents"][0]["active_attempt"] is None
    assert view["commands"][0]["requested_at"] == 20
    assert view["commands"][0]["effective_at"] == 24
    assert view["commands"][0]["received_at"] == 28
    assert view["commands"][0]["delivered"] is False
    assert view["attempts"][0]["committed"] is True
    assert view["attempts"][0]["delivered"] is False
    output.parent_values[3] = 999
    assert view["parents"][0]["actual_matched_units"] == 5


def test_unavailable_zero_payloads_never_become_acceptance_or_execution_facts():
    output = snapshot()
    output.command_flags[:] = False
    output.attempt_flags[:] = False
    output.command_values[:] = 0
    output.command_ids[-1] = 0
    output.attempt_ids[-2:] = 0
    view = parent_control_summary(output)
    row = view["commands"][0]
    for name in ("target_total_units", "requested_at", "effective_at", "received_at", "accepted_target_units", "request_event_id", "accepted"):
        assert row[name] is None
    attempt = view["attempts"][0]
    assert attempt["quote_id"] is attempt["cause_event_id"] is attempt["committed"] is None


def test_non_canceled_deadline_snapshot_retains_terminal_quantity_separately():
    output = snapshot()
    output.parent_values[-2:] = [0, 3]
    output.parent_flags[-1] = True
    parent = parent_control_summary(output)["parents"][0]
    assert parent["terminal"] is True and parent["canceled"] is False
    assert parent["actual_matched_units"] + parent["eligible_units"] + parent["terminal_unfilled_units"] == parent["accepted_target_units"]


@pytest.mark.parametrize("field", ["parent_values", "command_flags", "attempt_ids"])
def test_incomplete_native_rows_are_rejected_not_padded(field):
    output = snapshot()
    setattr(output, field, getattr(output, field)[:-1])
    with pytest.raises(ValueError):
        parent_control_summary(output)


def test_source_boundary_rejects_old_reader_without_allocating_an_owner():
    requested = BoundaryHandshakeV1(required_capabilities=(CAPABILITY,))
    old = SimpleNamespace(q121_boundary_descriptor=lambda: {
        **{name: getattr(BoundaryHandshakeV1(), name) for name in BoundaryHandshakeV1.__dataclass_fields__},
        "required_capabilities": ("package_execution_v1",),
    })
    with pytest.raises(ContractError, match="MISSING_NATIVE_CAPABILITY"):
        require_native_boundary(requested, old)
    assert required_capabilities(SimpleNamespace(order_bundle=None)) == ()
