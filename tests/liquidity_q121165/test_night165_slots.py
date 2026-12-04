"""Prospective input/manifest reservations, not estimated financial outcomes."""
import json
import pytest

from quantbt.contracts._shared import canonical_json
from tools.q121_runtime.limited165.combined_requests import CASES, build
from tools.q121_runtime.limited165.reason_binding import bind

from test_night165_binding import reviewed_reason_source_root


@pytest.mark.parametrize("case", CASES)
def test_complete_request_and_source_certificate_fit_registered_slots(case, reviewed_reason_source_root):
    request = build(case)
    proof = bind(request, case_id=case, root=reviewed_reason_source_root)
    cert = proof.certificate()
    assert len(canonical_json(request).encode()) <= 128*1024
    # Every declared array is represented, including an independent alias copy.
    arrays = {f"native__a{i:04d}": dict(dtype="<u8", shape=[2**63-1]*8, fortran_order=False)
              for i in range(cert["wire"]["array_count"])}
    manifest = dict(binding=dict(case_id=case, source_certificate=cert,
                                request_sha256="f"*64, artifact_sha256="f"*64),
                    arrays=arrays, payloads={role:dict(raw_sha256="f"*64, stored_sha256="f"*64,
                         bytes=4*1024**2, path="x"*192) for role in ("header","arrays")})
    assert len(json.dumps(manifest,indent=2,sort_keys=True,allow_nan=False).encode()) <= 256*1024
    assert cert["wire"]["array_count"] <= 256
    assert cert["wire"]["header_bytes"] <= 256*1024
    assert not cert["native_execution_authorized"]
