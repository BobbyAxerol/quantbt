"""Exact candidate boundary and identifiers, with no financial replay oracle."""
from dataclasses import replace

import pytest

from test_public_financial_orders import endpoint, fixture_request


def test_actual_public_output_preserves_high_command_task_and_revision_ids():
    request = fixture_request(static=True)
    row = request.order_bundle.scheduled_commands[0]
    value = replace(row.command, command_id=(1 << 63) + 7,
        task_id=(1 << 64) - 1, revision_id=(1 << 63) + 9)
    request = replace(request, order_bundle=replace(request.order_bundle,
        scheduled_commands=(replace(row, command=value),)))
    result = endpoint("orders").simulate(financial_request=request)
    output = result.native.order_execution
    assert output.command_ids.reshape(-1, 4)[0].tolist() == [value.command_id, 10, value.task_id, value.revision_id]
    assert int(output.order_ids.reshape(-1, 6)[0, 1]) == value.task_id
    assert int(output.order_ids.reshape(-1, 6)[0, 2]) == value.revision_id
    unsigned = result.native.reservation_metadata_u64.reshape(-1, 4)
    assert int(unsigned[0, 2]) == value.task_id
    with pytest.raises(ValueError, match="signed|int64|uint64|represent"):
        _ = result.native.reservation_metadata
    assert output.original_fill_count == 1
    assert result.nav == 20000


@pytest.mark.parametrize("value", [True, 1.0])
@pytest.mark.parametrize("field", ["submit_latency_ns", "command_id"])
def test_native_cold_boundary_rejects_coercion_even_when_python_record_is_tampered(field, value):
    request = fixture_request(static=True)
    target = request.order_bundle.profile if field == "submit_latency_ns" else request.order_bundle.scheduled_commands[0].command
    # Deliberately bypass frozen Python validation to exercise the native reader.
    object.__setattr__(target, field, value)
    with pytest.raises(TypeError, match="actual Python int"):
        endpoint("orders").simulate(financial_request=request)
