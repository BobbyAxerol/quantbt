import hashlib

import pytest

from tools.q121_runtime.packet_public import custody_proof as c


def pins():
    return {name: hashlib.sha256((c.ROOT/name).read_bytes()).hexdigest() for name in c.SOURCES}


def rows():
    domain = dict(header_bytes=190000, array_count=200, expanded_npy_bytes=950000)
    return [dict(normal=dict(normal_source_certified=True, wire=dict(bounds=dict(domain))),
        partial=dict(status="DECLARED_PARTIAL_ERROR_DOMAIN_FITS", bounds=dict(domain))) for _ in range(15)]


def test_real_writer_order_and_finite_complete_quarantine():
    proof = c.certificate(rows(), pins=pins())
    assert proof["status"] == "PASS_FINITE_CUSTODY_SOURCE"
    assert proof["quarantine_upper_bytes"] < 4194304
    assert proof["allowed_getter_errors"] == proof["allowed_codec_errors"] == []
    assert not proof["native_execution_authorized"]


def test_missing_or_changed_source_cannot_certify():
    value = pins()
    value[c.SOURCES[1]] = "0"*64
    with pytest.raises(ValueError, match="immutable source pin"):
        c.certificate(rows(), pins=value)


@pytest.mark.parametrize("change", ("missing", "normal", "partial", "large"))
def test_unknown_incomplete_or_oversized_domain_remains_rejected(change):
    value = rows()
    if change == "missing":
        value.pop()
    elif change == "normal":
        value[0]["normal"]["normal_source_certified"] = False
    elif change == "partial":
        value[0]["partial"] = None
    else:
        value[0]["partial"]["bounds"]["expanded_npy_bytes"] = 4194304
    with pytest.raises(ValueError, match="custody source proof"):
        c.certificate(value, pins=pins())
