"""Synthetic boundary custody/rights controls; no network or financial execution."""
from copy import deepcopy
from dataclasses import FrozenInstanceError, replace
import hashlib
import io
import json
from pathlib import Path
import pickle
import zipfile

import pytest

from tools.q121_runtime import wfo163_boundary as boundary
from tools.q121_runtime import wfo163_data as data
from tools.q121_runtime import wfo163_hybrid as hybrid
from tools.q121_runtime.wfo163_market import HOUR_MS, month_bounds, parse_month

START = 1714521600000
HEADER = b"calc_time,funding_interval_hours,last_funding_rate\n"


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("boundary tests cannot open a network connection")

    monkeypatch.setattr(data, "build_opener", forbidden)


def csv_bytes(*rows):
    if not rows:
        rows = ((START, 8, "0.0001"), (START + 8 * HOUR_MS, 8, "0.0002"))
    return HEADER + ("\n".join(",".join(map(str, row)) for row in rows) + "\n").encode()


def archive_bytes(contents, *, members=None):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in members or [boundary.BASENAME.removesuffix(".zip") + ".csv"]:
            archive.writestr(name, contents)
    payload = stream.getvalue()
    checksum = f"{hashlib.sha256(payload).hexdigest()}  {boundary.BASENAME}\n".encode()
    return payload, checksum


def downloader_for(payload, checksum, *, calls=None, before=None):
    def download(url, maximum):
        if before:
            before(url, maximum)
        if calls is not None:
            calls.append((url, maximum))
        assert url in {boundary.URL, boundary.URL + ".CHECKSUM"}
        return checksum if url.endswith(".CHECKSUM") else payload

    return download


def acquire_fixture(output, contents=None):
    payload, checksum = archive_bytes(csv_bytes() if contents is None else contents)
    return boundary.acquire(output, downloader=downloader_for(payload, checksum))


def load(output, **changes):
    options = dict(closing_time_ms=START, purpose=boundary.PURPOSE)
    options.update(changes)
    return boundary.load_closing_funding(output, **options)


def write_json(path, value):
    path.write_text(json.dumps(value, sort_keys=True, allow_nan=False))


def test_fixed_source_reuses_guards_without_extending_old_pack():
    assert boundary.CLOSING_TIME_MS == START == month_bounds("2024-05")[0]
    assert boundary.URL == (
        "https://data.binance.vision/data/futures/um/monthly/fundingRate/ETHUSDT/"
        "ETHUSDT-fundingRate-2024-05.zip")
    assert boundary.acquire.__kwdefaults__["downloader"] is data.fetch
    assert boundary.verify_archive is data.verify_archive
    assert boundary._rows is hybrid._rows
    for kind in data.KINDS:
        with pytest.raises(ValueError, match="outside registered"):
            data.archive_path(kind, "2024-05")
    with pytest.raises(ValueError, match="outside registered"):
        parse_month(csv_bytes(), kind="funding", month="2024-05")
    with pytest.raises(ValueError, match="inside registered pack"):
        hybrid._bounds(month_bounds("2024-04")[0], START + HOUR_MS)


def test_registers_before_exactly_two_fetches_and_exposes_one_closing_fact(tmp_path):
    output, calls = tmp_path / "supplement", []
    payload, checksum = archive_bytes(csv_bytes())

    def registered_before_fetch(url, maximum):
        registration = json.loads((output / "source-registration.json").read_text())
        assert registration["source"] == dict(kind="funding", month="2024-05",
            url=boundary.URL, checksum_url=boundary.URL + ".CHECKSUM")
        assert registration["limits"] == dict(zip_bytes=2_097_152, checksum_bytes=512,
            csv_bytes=4_194_304, total_body_bytes=2_097_664, requests=2,
            workers=1, timeout_seconds=30, retries=0)
        assert registration["closing_time_ms"] == START
        assert registration["purpose"] == "CLOSING_CALCULATION_ONLY"
        assert not (output / "collection.json").exists()

    result = boundary.acquire(output,
        downloader=downloader_for(payload, checksum, calls=calls, before=registered_before_fetch))
    assert calls == [(boundary.URL + ".CHECKSUM", 512), (boundary.URL, 2_097_152)]
    assert result["schema"] == "quantbt.q121163.boundary_funding.v1"
    assert result["status"] == "EXACT_CLOSING_CALCULATION_FACT_ONLY"
    assert result["body_bytes"] == len(payload) + len(checksum)
    assert json.loads((output / "boundary.json").read_text()) == result
    fact = load(output)
    assert fact.calc_time_ms == START and fact.interval_hours == 8 and fact.rate == 0.0001
    assert fact.source_row == (str(START), "8", "0.0001")
    assert fact.source_row_ordinal == 0 and fact.purpose == boundary.PURPOSE
    assert result["closing_fact"]["identity"] == fact.identity
    assert result["archive_custody_identity"] == fact.custody_identity
    assert (output / "funding" / boundary.BASENAME).read_bytes() == payload
    assert (output / "funding" / (boundary.BASENAME + ".CHECKSUM")).read_bytes() == checksum
    assert not list(output.rglob("*.csv")) and not list(output.rglob("collection.json"))
    assert not hasattr(fact, "rates") and not hasattr(fact, "available_at_ms")
    assert result["publication_clock"] == result["mark_price"] == "NOT_SUPPLIED"
    assert result["payment_clock"] == "CALLER_CONTRACT_REQUIRED"
    assert result["quantity_entitlement"] == "RUNTIME_STATE_REQUIRED"
    assert result["financial_study_admission"] == "NOT_CERTIFIED"


@pytest.mark.parametrize("suffix", [
    (), ((START + 8 * HOUR_MS, 8, "-0.9999"),),
    ((START + 8 * HOUR_MS, 8, "0.0002"), (START + 16 * HOUR_MS, 8, "0.0003")),
])
def test_valid_suffix_changes_custody_not_exact_row_identity(tmp_path, suffix):
    first, second = tmp_path / "first", tmp_path / "second"
    acquire_fixture(first)
    acquire_fixture(second, csv_bytes((START, 8, "0.0001"), *suffix))
    a, b = load(first), load(second)
    assert a.identity == b.identity
    assert a.source_row == b.source_row
    assert a.custody_identity != b.custody_identity


@pytest.mark.parametrize("row", [(START, 8, "-0.0001"), (START, 4, "0.0001"),
                                  (START, 8, "0.000100")])
def test_closing_value_interval_or_exact_source_text_changes_row_identity(tmp_path, row):
    acquire_fixture(tmp_path / "first")
    acquire_fixture(tmp_path / "second", csv_bytes(row))
    assert load(tmp_path / "first").identity != load(tmp_path / "second").identity


@pytest.mark.parametrize("purpose", ["signal", "SIGNAL", "FEATURE", "TRAINING", "PREFIX",
                                     "PAYMENT", "closing_calculation_only", None])
def test_nonclosing_use_rejects_before_any_read(monkeypatch, purpose):
    def forbidden(*args):
        pytest.fail("rights must be checked before any source reads")

    monkeypatch.setattr(boundary, "_read", forbidden)
    with pytest.raises(ValueError, match="signals forbidden"):
        load("nonexistent", purpose=purpose)


@pytest.mark.parametrize("stamp", [START - 1, START + 1, START + 8 * HOUR_MS,
                                   START * 1000, float(START), True, None])
def test_other_closing_clocks_reject_before_any_read(monkeypatch, stamp):
    def forbidden(*args):
        pytest.fail("clock must be checked before any source reads")

    monkeypatch.setattr(boundary, "_read", forbidden)
    with pytest.raises(ValueError, match="exact registered closing"):
        load("nonexistent", closing_time_ms=stamp)


@pytest.mark.parametrize("contents", [
    b"", HEADER, b"time,interval,rate\n1714521600000,8,0.0001\n",
    b"1714521600000,8,0.0001\n", b"\xff\n",
    csv_bytes((START + 8 * HOUR_MS, 8, "0.0001")),
    csv_bytes((START - 1, 8, "0.0001")),
    csv_bytes((START * 1000, 8, "0.0001")),
    csv_bytes((START, 0, "0.0001")), csv_bytes((START, "8.0", "0.0001")),
    csv_bytes((START, -8, "0.0001")), csv_bytes((START, 8, "nan")),
    csv_bytes((START, 8, "inf")), csv_bytes((START, 8)),
    csv_bytes((START, 8, "0.0001"), (START, 8, "0.0002")),
    csv_bytes((START, 8, "0.0001"), (START + 8 * HOUR_MS, 0, "0.0002")),
    csv_bytes((START, 8, "0.0001"), (START + 8 * HOUR_MS, 8, "nan")),
    csv_bytes((START, 8, "0.0001"), (START + 8 * HOUR_MS, 8)),
    csv_bytes((START, 8, "0.0001"), (boundary.MONTH_STOP_MS, 8, "0.0002")),
    csv_bytes((START, 8, "0.0001"), (START + 16 * HOUR_MS, 8, "0.0002"),
              (START + 8 * HOUR_MS, 8, "0.0003")),
])
def test_bad_csv_including_suffix_is_retained_and_never_admitted(tmp_path, contents):
    output = tmp_path / "bad"
    with pytest.raises(ValueError):
        acquire_fixture(output, contents)
    report = json.loads((output / "boundary.json").read_text())
    assert report["status"] == "FAIL_RETAINED" and "closing_fact" not in report
    assert (output / "source-registration.json").is_file()
    assert (output / "funding" / boundary.BASENAME).is_file()
    assert (output / "funding" / (boundary.BASENAME + ".CHECKSUM")).is_file()
    assert not list(output.rglob("collection.json"))
    with pytest.raises(ValueError, match="failed or unrecognized"):
        load(output)


@pytest.mark.parametrize("members", [["../escape.csv"], ["wrong.csv"],
    [boundary.BASENAME.removesuffix(".zip") + ".csv", "extra.csv"]])
def test_reuses_strict_member_validation_without_extracting(tmp_path, members):
    payload, checksum = archive_bytes(csv_bytes(), members=members)
    with pytest.raises(ValueError, match="one bounded"):
        boundary.acquire(tmp_path / "bad", downloader=downloader_for(payload, checksum))
    assert not (tmp_path / "escape.csv").exists()


@pytest.mark.parametrize("mutation", ["checksum_digest", "checksum_name", "archive", "csv_limit"])
def test_archive_validation_failures_retain_raw_bytes(tmp_path, mutation):
    payload, checksum = archive_bytes(csv_bytes())
    if mutation == "checksum_digest":
        checksum = b"0" * 64 + b"  " + boundary.BASENAME.encode()
    elif mutation == "checksum_name":
        checksum = checksum.replace(boundary.BASENAME.encode(), b"other.zip")
    elif mutation == "archive":
        payload += b"tamper"
    else:
        payload, checksum = archive_bytes(b"x" * (boundary.CSV_LIMIT + 1))
    output = tmp_path / "bad"
    with pytest.raises(ValueError):
        boundary.acquire(output, downloader=downloader_for(payload, checksum))
    assert json.loads((output / "boundary.json").read_text())["status"] == "FAIL_RETAINED"
    assert (output / "funding" / boundary.BASENAME).read_bytes() == payload


@pytest.mark.parametrize("object_name", ["checksum", "zip"])
def test_oversize_responses_stop_without_retry_or_unbounded_storage(tmp_path, object_name):
    payload, checksum = archive_bytes(csv_bytes())
    calls = []
    if object_name == "checksum":
        checksum = b"x" * (boundary.CHECKSUM_LIMIT + 1)
    else:
        payload = b"x" * (boundary.ZIP_LIMIT + 1)
    output = tmp_path / "bad"
    with pytest.raises(ValueError, match="ceiling"):
        boundary.acquire(output, downloader=downloader_for(payload, checksum, calls=calls))
    assert len(calls) == (1 if object_name == "checksum" else 2)
    assert not (output / "funding" / boundary.BASENAME).exists()
    assert json.loads((output / "boundary.json").read_text())["status"] == "FAIL_RETAINED"


@pytest.mark.parametrize("fail_at", [1, 2])
def test_fetch_failure_has_registration_failure_receipt_and_no_retry(tmp_path, fail_at):
    output, calls = tmp_path / "failed", []
    _, checksum = archive_bytes(csv_bytes())

    def fail(url, maximum):
        calls.append(url)
        if len(calls) == fail_at:
            raise OSError("synthetic missing object")
        return checksum

    with pytest.raises(OSError, match="synthetic missing"):
        boundary.acquire(output, downloader=fail)
    report = json.loads((output / "boundary.json").read_text())
    assert report["status"] == "FAIL_RETAINED" and report["error_type"] == "OSError"
    assert report["body_bytes"] == (0 if fail_at == 1 else len(checksum))
    assert (output / "source-registration.json").exists() and len(calls) == fail_at
    with pytest.raises(ValueError, match="fresh exclusive"):
        boundary.acquire(output, downloader=fail)
    assert len(calls) == fail_at


@pytest.mark.parametrize("mutation", ["status", "schema", "purpose", "suffix", "row", "identity",
    "custody", "source", "csv_digest", "checksum_digest", "path", "body_bytes", "csv_bytes", "clock"])
def test_manifest_tampering_cannot_substitute_row_or_custody(tmp_path, mutation):
    output = tmp_path / "supplement"
    report = acquire_fixture(output)
    if mutation in {"status", "schema", "purpose"}:
        report[mutation] = "not-permitted"
    elif mutation == "suffix":
        report["suffix_use"] = "SIGNALS_ALLOWED"
    elif mutation == "row":
        report["closing_fact"]["source_row"][2] = "0.9999"
    elif mutation == "identity":
        report["closing_fact"]["identity"] = "0" * 64
    elif mutation == "custody":
        report["archive_custody_identity"] = "0" * 64
    elif mutation in {"source", "csv_digest", "checksum_digest"}:
        key = {"source": "archive_sha256", "csv_digest": "csv_sha256",
               "checksum_digest": "checksum_sha256"}[mutation]
        report["source"][key] = "0" * 64
    elif mutation == "path":
        report["source"]["relative_path"] = "../different.zip"
    elif mutation in {"body_bytes", "csv_bytes"}:
        report[mutation] += 1
    else:
        report["retrieved_utc"][boundary.BASENAME] = "2000-01-01T00:00:00+00:00"
    write_json(output / "boundary.json", report)
    with pytest.raises(ValueError):
        load(output)


@pytest.mark.parametrize("mutation", ["url", "month", "ceiling", "clock", "digest"])
def test_reregistered_source_or_larger_ceiling_is_not_accepted(tmp_path, mutation):
    output = tmp_path / "supplement"
    report = acquire_fixture(output)
    path = output / "source-registration.json"
    registration = json.loads(path.read_text())
    if mutation == "url":
        registration["source"]["url"] = boundary.URL.replace("data.binance.vision", "example.com")
    elif mutation == "month":
        registration["source"]["month"] = "2024-06"
    elif mutation == "ceiling":
        registration["limits"]["zip_bytes"] += 1
    elif mutation == "clock":
        registration["registered_utc"] = "not-a-clock"
    write_json(path, registration)
    report["source_registration_sha256"] = (
        "0" * 64 if mutation == "digest" else hashlib.sha256(path.read_bytes()).hexdigest())
    write_json(output / "boundary.json", report)
    with pytest.raises(ValueError):
        load(output)


def test_readonly_loading_rechecks_raw_custody_and_preserves_files(tmp_path):
    output = tmp_path / "supplement"
    acquire_fixture(output)
    before = {path: path.read_bytes() for path in output.rglob("*") if path.is_file()}
    fact = load(output)
    assert all(path.read_bytes() == content for path, content in before.items())
    for owned in (fact, deepcopy(fact), pickle.loads(pickle.dumps(fact))):
        assert owned.identity == fact.identity and owned.custody_identity == fact.custody_identity
        with pytest.raises(FrozenInstanceError):
            owned.source_row = (str(START), "8", "0.9")
        with pytest.raises(FrozenInstanceError):
            owned.source.archive_sha256 = "0" * 64
    raw = output / "funding" / boundary.BASENAME
    raw.write_bytes(raw.read_bytes() + b"tamper")
    with pytest.raises(ValueError, match="checksum"):
        load(output)


@pytest.mark.parametrize("changes", [dict(source_row=[str(START), "8", "0.1"]),
    dict(source_row=(str(START + HOUR_MS), "8", "0.1")), dict(source_row=(str(START), "0", "0.1")),
    dict(source_row=(str(START), "8", "nan")), dict(source_row_ordinal=True), dict(source_row_ordinal=1)])
def test_typed_fact_reconstruction_cannot_extend_rights(tmp_path, changes):
    acquire_fixture(tmp_path / "supplement")
    with pytest.raises(ValueError):
        replace(load(tmp_path / "supplement"), **changes)


def test_output_and_source_symlinks_reject_without_fetching(tmp_path):
    target = tmp_path / "target"
    target.mkdir()
    link = tmp_path / "link"
    link.symlink_to(target, target_is_directory=True)

    def forbidden(*args):
        pytest.fail("invalid output cannot reach downloader")

    with pytest.raises(ValueError, match="nonsymlink"):
        boundary.acquire(link / "new", downloader=forbidden)
    assert not (target / "new").exists()
    output = tmp_path / "supplement"
    acquire_fixture(output)
    with pytest.raises(ValueError, match="symlinks"):
        load(link / "../supplement")
    source = output / "funding" / boundary.BASENAME
    saved = target / "raw.zip"
    source.rename(saved)
    source.symlink_to(saved)
    with pytest.raises(ValueError, match="symlinks"):
        load(output)


def test_cli_paths_stay_under_registered_pack_and_old_discovery_ignores_supplement(tmp_path):
    with pytest.raises(ValueError, match="registered market-pack"):
        boundary._registered_path(tmp_path / "outside")
    registered = Path(boundary.__file__).resolve().parents[2] / ".maturin/q121-16-3/attempt-001/market-pack"
    assert boundary._registered_path(registered / "boundary-20240501") == registered / "boundary-20240501"
    for path in (registered, registered / "child/..", registered / "../escape"):
        with pytest.raises(ValueError, match="registered market-pack"):
            boundary._registered_path(path)
    pack = tmp_path / "pack"
    acquire_fixture(pack / "boundary")
    old = pack / "old"
    old.mkdir()
    write_json(old / "collection.json", dict(schema="quantbt.q121163.archive_collection.v1",
        status="CHECKSUM_VERIFIED_NOT_DATA_ADMITTED", objects=[]))
    assert hybrid._manifest(pack, set()) == {}
    with pytest.raises(ValueError, match="required source archive is missing"):
        hybrid._manifest(pack, {("funding", "2024-05")})
