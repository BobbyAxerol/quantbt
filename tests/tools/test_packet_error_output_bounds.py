import pytest

from tools.q121_runtime.packet_public import error_output_bounds as b
from tools.q121_runtime.packet_public.requests import build, manifest


@pytest.mark.parametrize("row", manifest(), ids=lambda row: "-".join(row[k] for k in ("case", "variant", "retention")))
def test_declared_partial_keeps_complete_error_and_native_domains(row):
    request = build(row["case"], variant=row["variant"], retention=row["retention"])
    proof = b.bound(request, message_bytes=282, traceback_bytes=2048)
    assert proof["status"] == "DECLARED_PARTIAL_ERROR_DOMAIN_FITS", proof
    assert proof["bounds"]["header_bytes"] <= 262144
    assert proof["bounds"]["array_count"] <= 256
    assert proof["native_execution_authorized"] is False
    assert proof["source_closure_external"] is True


@pytest.mark.parametrize("message,trace", ((None, 2048), (168, None), (-1, 2048), (168, True)))
def test_unknown_error_terms_cannot_acquire_a_bound(message, trace):
    with pytest.raises(ValueError, match="source-proved"):
        b.bound(build("G01"), message_bytes=message, traceback_bytes=trace)


def test_large_trace_cannot_silently_use_a_smaller_cap():
    proof = b.bound(build("G02"), message_bytes=168, traceback_bytes=262144)
    assert proof["status"] == "HOLD_PARTIAL_ERROR_BOUND"
