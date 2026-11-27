"""Actual checkpoint inspection regression; never construct or step an account."""
import gzip
import hashlib
import json
from pathlib import Path
import struct
from types import SimpleNamespace

import pytest

from quantbt.backends.native_bar_input import METHODS, require_support


@pytest.fixture(scope="module")
def native():
    module = pytest.importorskip("_quantbt_native")
    try:
        require_support(module)
    except NotImplementedError as error:
        pytest.skip(str(error))
    original = module.FullReactiveSessionCore

    def denied(*args, **kwargs):
        raise AssertionError("inspection regression cannot construct or step a financial owner")

    module.FullReactiveSessionCore = SimpleNamespace(**{name: denied for name in METHODS})
    try:
        yield module
    finally:
        module.FullReactiveSessionCore = original


@pytest.fixture(scope="module")
def packet():
    root = Path(__file__).parent / "fixtures"
    record = json.loads((root / "bar_driver_v1_synthetic_partial.json").read_text())
    compressed = (root / "bar_driver_v1_synthetic_partial.bin.gz").read_bytes()
    assert record["synthetic"] is True
    assert hashlib.sha256(compressed).hexdigest() == record["gzip_sha256"]
    data = gzip.decompress(compressed)
    assert len(data) == record["uncompressed_bytes"] < 33_554_432
    assert hashlib.sha256(data).hexdigest() == record["full_sha256"]
    return data, record


def test_inspection_preserves_actual_partial_account_without_root_authority(native, packet):
    data, record = packet
    view = native.inspect_bar_input_checkpoint_v1(data, hashlib.sha256(data).digest())
    assert view["financial_execution"] is False
    assert view["original_root_prefix_verified"] is False
    assert view["driver_scalar_fields_valid"] is True
    assert view["equity"] == record["equity"] == 987.0
    assert view["positions"] == [record["position"]]
    assert view["cumulative_work"]["original_nonzero_fills"] == 2
    assert len(view["caller_state"]) == record["caller_bytes"]


@pytest.mark.parametrize("value", [float("nan"), float("inf"), -float("inf"), -18.0])
def test_valid_digest_cannot_make_invalid_driver_scalar_valid(native, packet, value):
    data, record = packet
    header = native.inspect_bar_input_checkpoint_v1(data, hashlib.sha256(data).digest())
    metadata = bytes(header["owner_metadata"])
    needle = struct.pack("<d", record["initial_margin"])
    assert metadata.count(needle) == 1
    assert data[-32 - len(metadata):-32] == metadata
    offset = len(data) - 32 - len(metadata) + metadata.index(needle)
    altered = bytearray(data)
    struct.pack_into("<d", altered, offset, value)
    altered[-32:] = hashlib.sha256(altered[:-32]).digest()
    altered = bytes(altered)
    view = native.inspect_bar_input_checkpoint_v1(altered, hashlib.sha256(altered).digest())
    assert view["driver_scalar_fields_valid"] is False
    assert view["financial_execution"] is False
    assert view["original_root_prefix_verified"] is False
    assert view["equity"] == record["equity"]
    assert view["positions"] == [record["position"]]
