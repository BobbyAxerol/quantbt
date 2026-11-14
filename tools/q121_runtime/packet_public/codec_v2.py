"""Opt-in frontier transport through the existing shared packet publisher."""
from ..limited165 import packets
from .codec import binding, validate_saved
from .frontier_columns import FrontierColumnsV2


def publish(output, result, *, case, request, proof_kind="synthetic_test", exception=None):
    """Return the custody identity before any financial-success assertion."""
    if proof_kind not in {"synthetic_test", "actual_native"}:
        raise ValueError("explicit Packet A V2 proof kind")
    return packets.write_packet(output, result, binding=binding(case, request),
        provenance=dict(kind=proof_kind, fidelity="declared_modeled_business_responses_v1"),
        exception=exception, tree_codec=FrontierColumnsV2())


def write(output, result, *, case, request, exception=None):
    manifest = publish(output, result, case=case, request=request, exception=exception)
    return read(output, manifest_sha256=manifest["manifest_sha256"], case=case, request=request)


def custody(output, *, manifest_sha256, case, request):
    """Verify complete saved bytes, including partial/error packets; no PASS."""
    packet = packets.read_packet(output, manifest_sha256=manifest_sha256, tree_codec=FrontierColumnsV2())
    expected = dict(binding(case, request), frontier_codec_schema=FrontierColumnsV2.schema,
                    frontier_codec_fingerprint=FrontierColumnsV2.fingerprint)
    if packet.manifest["binding"] != expected:
        raise ValueError("Packet A V2 request/artifact/codec binding")
    return packet


def read(output, *, manifest_sha256, case, request):
    packet = custody(output, manifest_sha256=manifest_sha256, case=case, request=request)
    return validate_saved(packet, request)
