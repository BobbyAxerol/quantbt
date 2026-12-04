"""Durable hand-built packet tests; never execute a financial producer."""
import gzip
import hashlib
import json

import pandas as pd
import pytest

from quantbt.core.results import BacktestResultV2
from tools.q121_runtime.domain166_result_transport import retain_result,read_result,ResultCodecError


def result():
    index = pd.date_range("2025-01-01",periods=3,freq="h",tz="UTC")
    series = pd.Series([100.,101.,99.],index=index,name="equity")
    frame = pd.DataFrame({"X":[0.,1.,0.]},index=index)
    return BacktestResultV2(equity=series,returns=series,positions=frame,closes=frame,symbols=["X"],
        initial_capital=100.,metadata={"frame":frame})


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_full_packet_roundtrip_preserves_aliases_fields_and_frequency(tmp_path):
    original = result()
    saved = retain_result(tmp_path,"result",original)
    actual = read_result(tmp_path,"result",manifest_sha256=saved["manifest_sha256"])
    assert saved["status"] == "FULL_OUTPUT_RETAINED" and saved["readback_bytes_verified"]
    assert actual.equity is actual.returns
    assert actual.positions is actual.closes is actual.metadata["frame"]
    assert actual.equity.index.freqstr == "h"
    assert type(actual.margin.index) is pd.RangeIndex and actual.margin.empty
    pd.testing.assert_series_equal(actual.equity,original.equity)


@pytest.mark.parametrize("fault",("overflow","incomplete"))
def test_full_bytes_and_fail_manifest_exist_before_rejection(tmp_path,fault):
    original = result()
    if fault == "incomplete": original.metadata["unsupported"] = object()
    with pytest.raises(ResultCodecError,match="retained"):
        retain_result(tmp_path,"result",original,max_raw_bytes=1 if fault == "overflow" else 2*1024**2)
    manifest = json.loads((tmp_path/"result-manifest.json").read_bytes())
    raw = gzip.decompress((tmp_path/"result.json.gz").read_bytes())
    assert len(raw) == manifest["raw_bytes"] and hashlib.sha256(raw).hexdigest() == manifest["raw_sha256"]
    assert manifest["status"] == "FAIL_RETAINED"
    assert (b"capture_errors" in raw) is (fault == "incomplete")
    with pytest.raises(ResultCodecError): read_result(tmp_path,"result",manifest_sha256=sha(tmp_path/"result-manifest.json"))


def test_reused_label_is_never_overwritten(tmp_path):
    saved = retain_result(tmp_path,"result",result())
    before = {p.name:sha(p) for p in tmp_path.iterdir()}
    with pytest.raises(ResultCodecError,match="already used"): retain_result(tmp_path,"result",result())
    assert before == {p.name:sha(p) for p in tmp_path.iterdir()}
    assert saved["manifest_sha256"] == sha(tmp_path/"result-manifest.json")


@pytest.mark.parametrize("fault",("manifest-hash","payload-hash","raw-hash","raw-size","gzip-trailing","gzip-member","gzip-truncated","missing","schema","status","extra-field","raw-cap","packed-cap"))
def test_reader_rejects_corruption_mismatch_or_out_of_budget(tmp_path,fault):
    saved = retain_result(tmp_path,"result",result())
    manifest,payload = tmp_path/"result-manifest.json",tmp_path/"result.json.gz"
    value = json.loads(manifest.read_bytes())
    kwargs = {}
    expected = saved["manifest_sha256"]
    if fault == "manifest-hash": expected = "0"*64
    elif fault == "payload-hash": payload.write_bytes(payload.read_bytes()+b"bad")
    elif fault == "raw-hash": value["raw_sha256"] = "0"*64
    elif fault == "raw-size": value["raw_bytes"] += 1
    elif fault == "missing": payload.unlink()
    elif fault == "schema": value["schema"] = "unknown"
    elif fault == "status": value["status"] = "FAIL_RETAINED"
    elif fault == "extra-field": value["extra"] = True
    elif fault == "raw-cap": kwargs["max_raw_bytes"] = 1
    elif fault == "packed-cap": kwargs["max_packed_bytes"] = 1
    else:
        original = payload.read_bytes()
        payload.write_bytes(original+b"trailing" if fault == "gzip-trailing" else original+gzip.compress(b"{}")
                            if fault == "gzip-member" else original[:-4])
        value["packed_bytes"],value["packed_sha256"] = payload.stat().st_size,sha(payload)
    if fault in {"raw-hash","raw-size","schema","status","extra-field","gzip-trailing","gzip-member","gzip-truncated"}:
        manifest.write_text(json.dumps(value))
        expected = sha(manifest)
    with pytest.raises(ResultCodecError): read_result(tmp_path,"result",manifest_sha256=expected,**kwargs)


def test_reader_refuses_symlink_payload_and_noncanonical_parent(tmp_path):
    saved = retain_result(tmp_path,"result",result())
    payload = tmp_path/"result.json.gz"
    original = tmp_path/"retained.json.gz"
    payload.rename(original); payload.symlink_to(original)
    with pytest.raises(ResultCodecError): read_result(tmp_path,"result",manifest_sha256=saved["manifest_sha256"])
    linked = tmp_path/"linked"; linked.symlink_to(tmp_path,target_is_directory=True)
    with pytest.raises(ResultCodecError): retain_result(linked,"new",result())


@pytest.mark.parametrize("bad",("null","[]",'{"schema":1,"schema":2}',"not-json"))
def test_malformed_manifest_is_a_typed_failure_even_with_updated_hash(tmp_path,bad):
    retain_result(tmp_path,"result",result())
    manifest = tmp_path/"result-manifest.json"; manifest.write_text(bad)
    with pytest.raises(ResultCodecError): read_result(tmp_path,"result",manifest_sha256=sha(manifest))


def test_archive_v1_cannot_silently_downgrade_to_raw_graph_without_index_custody(tmp_path):
    retain_result(tmp_path,"result",result())
    manifest,payload = tmp_path/"result-manifest.json",tmp_path/"result.json.gz"
    value = json.loads(manifest.read_bytes())
    raw = json.dumps(json.loads(gzip.decompress(payload.read_bytes()))["graph"],allow_nan=False).encode()
    payload.write_bytes(gzip.compress(raw))
    value.update(raw_bytes=len(raw),packed_bytes=payload.stat().st_size,raw_sha256=hashlib.sha256(raw).hexdigest(),packed_sha256=sha(payload))
    manifest.write_text(json.dumps(value))
    with pytest.raises(ResultCodecError,match="versioned"):
        read_result(tmp_path,"result",manifest_sha256=sha(manifest))
