"""Lossless original-input custody tests, not financial account evidence."""
from dataclasses import replace

import pytest

from examples._q121_carry_inputs import CarryFacts
from tools.q121_runtime import campaign164_store as store
from tools.q121_runtime.joint166_cache import write_inputs, read_inputs
from tools.q121_runtime.joint166_facts import JointFacts


def facts():
    carry = CarryFacts(((0, "100.00", "101.00"),), ((0, "100.00", "101.00"),),
                       ((0, "0.0001000"),), "a"*64)
    return JointFacts(carry, ((0, "100.00", "102.00", "99.00", "101.00"),),
                      b"FX source", b"schedule source", "b"*64, "c"*64)


def test_derived_input_cache_preserves_original_spelling_and_sources(tmp_path):
    original = facts()
    ref = write_inputs(tmp_path/"blobs", original)
    copied = read_inputs(tmp_path/"blobs", ref, fx_raw=original.fx_raw, schedule_raw=original.schedule_raw)
    assert copied == original and copied is not original
    assert copied.carry.funding[0][1] == "0.0001000"
    assert copied.ohlc_rows[0][1] == "100.00"


@pytest.mark.parametrize("which", ("fx", "schedule"))
def test_external_source_identity_cannot_be_rebound(tmp_path, which):
    original = facts()
    ref = write_inputs(tmp_path/"blobs", original)
    with pytest.raises(ValueError, match="source changed"):
        read_inputs(tmp_path/"blobs", ref,
            fx_raw=b"other" if which == "fx" else original.fx_raw,
            schedule_raw=b"other" if which == "schedule" else original.schedule_raw)


def test_original_decimal_ohlc_cannot_silently_differ_from_carry_price_source(tmp_path):
    original = replace(facts(), ohlc_rows=((0, "105.00", "106.00", "99.00", "101.00"),))
    ref = write_inputs(tmp_path/"blobs", original)
    with pytest.raises(ValueError, match="source population differs"):
        read_inputs(tmp_path/"blobs", ref, fx_raw=original.fx_raw, schedule_raw=original.schedule_raw)


def test_blob_corruption_is_detected_before_preparing_any_request(tmp_path):
    original = facts()
    root = tmp_path/"blobs"
    ref = write_inputs(root, original)
    path = root/(ref["encoded_sha256"]+".blob")
    path.chmod(0o644)
    path.write_bytes(b"wrong")
    with pytest.raises(ValueError):
        read_inputs(root, ref, fx_raw=original.fx_raw, schedule_raw=original.schedule_raw)
