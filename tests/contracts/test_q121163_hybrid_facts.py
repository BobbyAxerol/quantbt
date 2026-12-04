"""Tiny synthetic source packs; no financial execution or observed-venue claim."""
from copy import deepcopy
from dataclasses import fields, replace
import hashlib
import io
import json
import pickle
from pathlib import Path
import zipfile

import numpy as np
import pytest

from tools.q121_runtime import wfo163_hybrid as hybrid
from tools.q121_runtime.wfo163_data import HOST, KINDS, archive_path
from tools.q121_runtime.wfo163_market import HOUR_MS, month_bounds

START, _ = month_bounds("2024-04")


def candle(hour, **changes):
    opening = START + hour * HOUR_MS
    row = [str(opening), "100", "110", "90", "101", "2", str(opening+HOUR_MS-1),
           "202", "1", "1", "101", "0"]
    for column, value in changes.items():
        row[int(column.removeprefix("c"))] = str(value)
    return row


def pack_fixture(root, *, spot=None, perpetual=None, funding=None, anomalies=None, hours=4):
    rows = {
        "spot": spot if spot is not None else [candle(i) for i in range(hours)],
        "perpetual": perpetual if perpetual is not None else [candle(i) for i in range(hours)],
        "funding": funding if funding is not None else [[str(START), "8", "-0.0001"]],
    }
    root = Path(root)
    folder = root / "collection"
    folder.mkdir(parents=True)
    objects, reviewed, total = [], [], 0
    for kind in KINDS:
        relative = archive_path(kind, "2024-04")
        name = Path(relative).name
        source_rows = ([list(hybrid.FUNDING_HEADER)] if kind == "funding" else []) + rows[kind]
        contents = ("\n".join(",".join(row) for row in source_rows) + "\n").encode()
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w") as archive:
            archive.writestr(name.removesuffix(".zip") + ".csv", contents)
        payload = stream.getvalue()
        digest, csv_sha = hashlib.sha256(payload).hexdigest(), hashlib.sha256(contents).hexdigest()
        checksum = f"{digest}  {name}\n".encode()
        target = folder / kind
        target.mkdir()
        (target / name).write_bytes(payload)
        (target / (name + ".CHECKSUM")).write_bytes(checksum)
        objects.append(dict(kind=kind, month="2024-04", url=f"https://{HOST}/data/{relative}",
                            archive_sha256=digest, csv_sha256=csv_sha))
        reviewed.append(dict(kind=kind, month="2024-04", archive_sha256=digest, csv_sha256=csv_sha,
            nonstandard_close_rows=(anomalies or {}).get(kind, [])))
        total += len(payload) + len(checksum)
    (folder / "collection.json").write_text(json.dumps(dict(schema="quantbt.q121163.archive_collection.v1",
        status="CHECKSUM_VERIFIED_NOT_DATA_ADMITTED", objects=objects, body_bytes=total)))
    review = dict(schema="quantbt.q121163.market_facts_review.v1", status="SOURCE_REVIEW_BLOCKED", per_object=reviewed)
    return root, review


def load(pack, review, hours=4):
    return hybrid.load_hybrid_market(pack, start_open_ms=START, end_open_exclusive_ms=START+hours*HOUR_MS,
                                     fact_review=review)


def input_hashes(root):
    return {str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in root.rglob("*") if path.is_file()}


def test_reviewed_bad_spot_is_excluded_and_missing_hours_stay_explicit(tmp_path):
    bad = dict(row_ordinal=1, open_ms=START+2*HOUR_MS, source_close_ms=START-1)
    pack, review = pack_fixture(tmp_path, spot=[candle(0), candle(2, c6=START-1), candle(3)],
                                anomalies={"spot": [bad]})
    before, original_review = input_hashes(pack), deepcopy(review)
    result = load(pack, review)
    np.testing.assert_array_equal(result.grid_open_ms, START+np.arange(4)*HOUR_MS)
    np.testing.assert_array_equal(result.perpetual.open_ms, result.grid_open_ms)
    np.testing.assert_array_equal(result.spot.open_ms, [START, START+3*HOUR_MS])
    np.testing.assert_array_equal(result.spot.close, [101, 101])
    assert result.spot_gaps == (
        hybrid.SpotGapV1(START+HOUR_MS, START+2*HOUR_MS, "MISSING_SOURCE_OPEN"),
        hybrid.SpotGapV1(START+2*HOUR_MS, START+3*HOUR_MS, "EXCLUDED_MALFORMED_SOURCE_CLOSE"),
    )
    excluded, = result.excluded_spot
    assert (excluded.source_row, excluded.source_close_ms) == (1, START-1)
    assert result.sources[excluded.source_index].kind == "spot"
    assert result.spot.source_row.tolist() == [0, 2]
    assert input_hashes(pack) == before and review == original_review
    assert review["status"] == "SOURCE_REVIEW_BLOCKED"


def test_bytes_owned_arrays_remain_immutable_after_copy_and_pickle(tmp_path):
    result = load(*pack_fixture(tmp_path))
    for snapshot in (result, deepcopy(result), pickle.loads(pickle.dumps(result))):
        assert snapshot.identity == result.identity
        assert snapshot.custody_identity == result.custody_identity
        for facts in (snapshot.spot, snapshot.perpetual, snapshot.funding):
            for item in fields(facts):
                value = getattr(facts, item.name)
                if not isinstance(value, np.ndarray):
                    continue
                assert not value.flags.writeable
                with pytest.raises(ValueError):
                    value.setflags(write=True)
        with pytest.raises(ValueError):
            snapshot.grid_open_ms[0] = 0


def test_funding_calculation_is_not_published_or_payment_evidence(tmp_path):
    pack, review = pack_fixture(tmp_path, funding=[
        [str(START), "8", "-0.0001"], [str(START+4*HOUR_MS), "8", "0.0003"]])
    result = load(pack, review)
    assert result.funding.calc_time_ms.tolist() == [START]
    assert result.funding.rate.tolist() == [-0.0001]
    assert result.assumptions.funding_publication_clock == "NOT_SUPPLIED"
    assert result.assumptions.funding_payment_clock == "CALLER_CONTRACT_REQUIRED"
    assert result.assumptions.funding_range == "HALF_OPEN_CALC_TIME_RANGE_NOT_PAYMENT_COVERAGE"
    assert result.assumptions.funding_mark_prices == "NOT_SUPPLIED"
    assert "funding_available_at" in result.assumptions.modeled_inputs_required
    assert result.assumptions.financial_study_admission == "NOT_CERTIFIED_BY_MARKET_FACTS"
    assert not hasattr(result.funding, "available_at_ms")


def test_prefix_identity_does_not_import_future_archive_prices_or_rates(tmp_path):
    first, review_a = pack_fixture(tmp_path / "a", hours=8,
        funding=[[str(START), "8", "0.0001"], [str(START+6*HOUR_MS), "8", "0.0002"]])
    changed = [candle(i, c4=105 if i >= 4 else 101) for i in range(8)]
    second, review_b = pack_fixture(tmp_path / "b", hours=8, spot=changed, perpetual=changed,
        funding=[[str(START), "8", "0.0001"], [str(START+6*HOUR_MS), "8", "-0.9999"]])
    full_a, full_b = load(first, review_a, 8), load(second, review_b, 8)
    assert full_a.identity != full_b.identity
    prefix_a = full_a.prefix(START+4*HOUR_MS)
    prefix_b = full_b.prefix(START+4*HOUR_MS)
    direct_b = load(second, review_b, 4)
    assert prefix_a.identity == prefix_b.identity == direct_b.identity
    assert prefix_a.custody_identity != prefix_b.custody_identity
    assert prefix_b.perpetual.open_ms.max() < START+4*HOUR_MS


def test_prefix_reads_no_archives_again(tmp_path, monkeypatch):
    pack, review = pack_fixture(tmp_path)
    reads = []
    original = hybrid.verify_archive

    def count(*args):
        reads.append(args[2])
        return original(*args)

    monkeypatch.setattr(hybrid, "verify_archive", count)
    result = load(pack, review)
    assert len(reads) == 3
    result.prefix(START+2*HOUR_MS)
    assert len(reads) == 3


@pytest.mark.parametrize("kind,reviewed", [("spot", False), ("perpetual", True)])
def test_unknown_spot_and_all_perpetual_close_errors_fail_closed(tmp_path, kind, reviewed):
    row = dict(row_ordinal=0, open_ms=START, source_close_ms=START-1)
    anomalies = {kind: [row]} if reviewed else {}
    prices = [candle(0, c6=START-1), *[candle(i) for i in range(1, 4)]]
    pack, review = pack_fixture(tmp_path, **{kind: prices}, anomalies=anomalies)
    with pytest.raises(ValueError, match="malformed clock"):
        load(pack, review)


def test_malformed_spot_close_does_not_excuse_invalid_price(tmp_path):
    row = dict(row_ordinal=0, open_ms=START, source_close_ms=START-1)
    pack, review = pack_fixture(tmp_path, spot=[candle(0, c6=START-1, c4="nan")],
                                anomalies={"spot": [row]})
    with pytest.raises(ValueError, match="finite"):
        load(pack, review)


def test_perpetual_gaps_block_normalization_without_zero_or_forward_fill(tmp_path):
    pack, review = pack_fixture(tmp_path, perpetual=[candle(0), candle(2), candle(3)])
    with pytest.raises(ValueError, match="every authoritative hour"):
        load(pack, review)


@pytest.mark.parametrize("mutation", ["checksum", "archive", "review", "missing_source", "failed_collection"])
def test_custody_mismatch_and_missing_sources_reject(tmp_path, mutation):
    pack, review = pack_fixture(tmp_path)
    folder = pack / "collection"
    name = Path(archive_path("funding", "2024-04")).name
    source = folder / "funding" / name
    if mutation == "checksum":
        source.with_suffix(".zip.CHECKSUM").write_bytes(b"0"*64 + b"  " + name.encode())
    elif mutation == "archive":
        source.write_bytes(source.read_bytes() + b"tamper")
    elif mutation == "review":
        review["per_object"][0]["archive_sha256"] = "0"*64
    else:
        manifest = json.loads((folder / "collection.json").read_text())
        if mutation == "missing_source":
            manifest["objects"] = manifest["objects"][:-1]
        else:
            manifest["status"] = "FAIL_RETAINED"
        (folder / "collection.json").write_text(json.dumps(manifest))
    with pytest.raises(ValueError):
        load(pack, review)


@pytest.mark.parametrize("rows", [
    [[str(START), "0", "0.0001"]], [[str(START), "8", "nan"]],
    [[str(START*1000), "8", "0.0001"]],
    [[str(START), "8", "0.0001"], [str(START), "8", "0.0002"]],
])
def test_invalid_funding_values_and_clock_are_not_normalized(tmp_path, rows):
    pack, review = pack_fixture(tmp_path, funding=rows)
    with pytest.raises(ValueError):
        load(pack, review)


def test_snapshot_header_mutation_cannot_return_cached_identity(tmp_path):
    result = load(*pack_fixture(tmp_path))
    result.spot.close.shape = (2, 2)
    with pytest.raises(ValueError, match="header changed"):
        _ = result.identity
    with pytest.raises(ValueError, match="header changed"):
        result.prefix(START+2*HOUR_MS)


def test_snapshot_reconstruction_revalidates_gap_map(tmp_path):
    result = load(*pack_fixture(tmp_path, spot=[candle(0), candle(3)]))
    with pytest.raises(ValueError, match="gap map"):
        replace(result, spot_gaps=())


@pytest.mark.parametrize("end", [START, START+1, START+5*HOUR_MS])
def test_prefix_cannot_change_calendar_or_extend_ownership(tmp_path, end):
    result = load(*pack_fixture(tmp_path))
    with pytest.raises(ValueError):
        result.prefix(end)
