"""Use the shared lossless publisher; validate new fields only after custody."""
from ..limited165 import packets
from ..campaign164_store import json_bytes
from .requests import WHEEL_SHA256, identity
from .roster import check_tree


def binding(case, request):
    return dict(schema="quantbt.packet_a.public_witness.v1", case=case,
        request_sha256=identity(request), artifact_sha256=WHEEL_SHA256)


def write(output, result, *, case, request, proof_kind, exception=None):
    # The shared writer persists intent and every result before schema assertions.
    manifest = packets.write_packet(output, result, binding=binding(case, request),
        provenance=dict(kind=proof_kind, fidelity="declared_modeled_business_responses_v1"),
        exception=exception)
    packet = read(output, manifest_sha256=manifest["manifest_sha256"], case=case, request=request)
    return packet


def read(output, *, manifest_sha256, case, request):
    packet = packets.read_packet(output, manifest_sha256=manifest_sha256)
    if packet.manifest["binding"] != binding(case, request):
        raise ValueError("Packet A request/artifact binding")
    return validate_saved(packet, request)


def validate_saved(packet, request):
    """One post-custody completeness/response law for both transport versions."""
    if packet.result.exception is not None or packet.result.capture_errors or not packet.manifest["complete_output"]:
        raise ValueError("Packet A incomplete output remains retained")
    check_tree(packet.result)
    plan = request.financial.order_bundle.business_response_plan
    orders = packet.result.native.order_execution
    if plan is None:
        if orders.business_responses is not None or orders.report_frontiers is not None:
            raise ValueError("Packet A default unexpectedly captured frontiers")
    else:
        rows = orders.business_responses
        if rows is None or len(rows) != len(plan.responses) or plan.capture_frontiers and orders.report_frontiers is None:
            raise ValueError("Packet A omitted requested business/frontier observations")
        for actual, expected in zip(rows, plan.responses, strict=True):
            wanted = (expected.event_id, expected.source_id, expected.source_sequence,
                expected.command_id, expected.order_id, expected.revision_id,
                (expected.economic_at, expected.effective_at, expected.available_at, expected.received_at),
                expected.microstep, expected.outcome)
            if (len(actual) != 11 or tuple(actual[:6]) != wanted[:6]
                    or tuple(actual[6]) != wanted[6] or tuple(actual[7:9]) != wanted[7:9]
                    or type(actual[9]) is not bool or type(actual[10]) is not bool
                    or actual[9] and actual[10]):
                raise ValueError("Packet A response identity/clock/disposition")
    return packet


def json_report_bytes(report, *, public=False):
    raw = json_bytes(report)
    cap = (2*1024**2) if public else (256*1024)
    if len(raw) > cap:
        raise ValueError("Packet A full JSON output cap; no truncation")
    return raw
