"""Exact capability check and typed receipt decoding for the shared native owner."""
from ..core.bar_input_stream import BarInputStatusV1

CAPABILITY = "native_event_bar_input_v1"
DESCRIPTOR = dict(schema="quantbt.native_event.bar_input_descriptor.v1",
    status_schema="quantbt.native_event.bar_input_status.v1", checkpoint_magic="QBTBS001",
    driver_schema="quantbt.bar_reactive_driver_checkpoint.v1", account_authority="FullSession",
    inspection_schema="quantbt.native_event.bar_input_inspection.v1",
    caller_max_bytes=1_048_576, driver_max_bytes=4_194_304, packet_body_max_bytes=33_554_432,
    scoped_cancel=True, chunk_finalizes_outcomes=False, default_promotion=False)
METHODS = ("from_prepared_window_v1", "begin_bar_inputs_v1", "append_bar_inputs_v1",
    "bar_input_status_v1", "bar_input_columns_v1", "finalize_bar_inputs_v1",
    "bar_input_checkpoint_v1", "restore_bar_input_checkpoint_v1",
    "step_chronological_v1", "chronological_snapshot_v1", "advance_chronological_v1")


def require_support(native):
    descriptor = getattr(native, "event_bar_input_descriptor_v1", None)
    capabilities = getattr(native, "capabilities", None)
    core = getattr(native, "FullReactiveSessionCore", None)
    actual = descriptor() if callable(descriptor) else None
    if (not callable(capabilities) or capabilities().get(CAPABILITY) is not True
            or type(actual) is not dict or actual != DESCRIPTOR
            or any(type(actual[name]) is not type(value) for name, value in DESCRIPTOR.items())
            or not callable(getattr(native, "inspect_bar_input_checkpoint_v1", None))
            or not all(callable(getattr(core, name, None)) for name in METHODS)):
        raise NotImplementedError("owned bar inputs require the exact native descriptor/methods; rebuild the native wheel")


def decode_status(payload):
    return BarInputStatusV1.from_payload(payload)
