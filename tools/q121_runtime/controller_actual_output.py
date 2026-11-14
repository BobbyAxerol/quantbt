"""Prospective measured-output qualification; historical static gates stay intact."""
from types import SimpleNamespace

from . import controller_controls_output as schema
from .limited165 import packets

SCHEMA = "quantbt.q121166.controller.actual_measured.v2"


def binding(request_sha256, *, retention="audit", wheel_sha256=schema.WHEEL_SHA256):
    schema._sha256(wheel_sha256, "actual artifact hash")
    return dict(schema.controller_binding(request_sha256, retention=retention),
                artifact_sha256=wheel_sha256, actual_admission=SCHEMA)


def validate(packet, *, request_sha256, retention="audit", wheel_sha256=schema.WHEEL_SHA256):
    """Capture-schema gate only; history/accounting need the independent oracle."""
    schema._need(packet.manifest["binding"] == binding(request_sha256, retention=retention,
                                                      wheel_sha256=wheel_sha256),
                 "actual request/artifact/admission binding mismatch")
    schema._need(packet.manifest["provenance"].get("kind") == "actual_native"
                 and type(packet.manifest["native_class"]) is str
                 and packet.manifest["native_class"].startswith("_quantbt_native."),
                 "actual native origin required")
    result = packet.result
    schema._need(packet.manifest["complete_output"] and result.exception is None
                 and not result.capture_errors, "actual incomplete/exception/capture error")
    schema._need(type(result.native) is SimpleNamespace, "cold native object required")
    schema._roster(vars(result.native), schema.FINANCIAL_FIELDS, "actual financial output")
    schema._need(type(result.metadata) is dict and result.observation_history is not None,
                 "complete public metadata and requested history required")
    schema.validate_controller_output(result.native.bar_controller,
                                     require_full_audit=retention == "audit")
    schema._need(result.native.observation_history is not None, "native history required")
    return packet


def read(output, *, manifest_sha256, request_sha256, retention="audit", wheel_sha256=schema.WHEEL_SHA256):
    return validate(packets.read_packet(output, manifest_sha256=manifest_sha256),
                    request_sha256=request_sha256, retention=retention, wheel_sha256=wheel_sha256)


def capture(output, result, *, request_sha256, retention="audit", exception=None,
            wheel_sha256=schema.WHEEL_SHA256):
    """Publish whole output first; caller must already have debited the account."""
    return packets.write_packet(output, result,
        binding=binding(request_sha256, retention=retention, wheel_sha256=wheel_sha256),
        provenance=dict(kind="actual_native", fidelity="MODELED_FIXED_CONTROL_NOT_VENUE_CALIBRATED",
                        admission=SCHEMA, static_universal_error_bound=False), exception=exception,
        failure_custody=True)
