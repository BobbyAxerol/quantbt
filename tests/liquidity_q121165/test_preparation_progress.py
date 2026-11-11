"""Synthetic preparation custody only; no retained normalized inputs or QuantBT."""
from copy import deepcopy
from dataclasses import replace
import gzip
import hashlib
import json

import pytest

from tools.q121_runtime.campaign164_store import json_bytes, json_object
from tools.q121_runtime.limited165 import progress as custody, source
from tools.q121_runtime.limited165.progress import (HISTORICAL_DEBIT, MAX_READ_BYTES,
                                                   PreparationProgress, identity)
from tools.q121_runtime.limited165.source import Row
from tools.q121_runtime.limited165.units import I64, ns

BUILDER = {"builder.py": "1" * 64, "source.py": "2" * 64}
START = 1_793_750_400_000
MEMBER = "synthetic-book.data"


def fixture(tmp_path, *, window_id="W0", corrupt_crc=False):
    values = [dict(instId="ETH-USDT", action="snapshot", ts=str(START + 3),
                   bids=[["99", "0.000005", "opaque"]], asks=[["100", "0.000007", "opaque"]]),
              dict(instId="ETH-USDT", action="update", ts=str(START + 4),
                   bids=[], asks=[["100", "0", "opaque"]]),
              dict(instId="ETH-USDT", action="update", ts=str(START + 4),
                   bids=[], asks=[["100", "0.000009", "opaque"]])]
    # Normalized sources have one wrapper object per physical line.
    raw = b"".join(json.dumps(dict(member=MEMBER, row=18 + n, raw=json.dumps(value))).encode() + b"\n"
                   for n, value in enumerate(values))
    encoded = gzip.compress(raw, mtime=0)
    if corrupt_crc:
        encoded = encoded[:-8] + bytes([encoded[-8] ^ 1]) + encoded[-7:]
    path = tmp_path / (window_id + ".jsonl.gz")
    path.write_bytes(encoded)
    window = dict(window_id=window_id, start_ms=START, end_exclusive_ms=START + 1000,
                  first_in_window_source_row=18, book_rows=3,
                  book=dict(path=path.name, bytes=len(encoded), sha256=hashlib.sha256(encoded).hexdigest()),
                  lineage_descriptor=dict(member=MEMBER, prefix_rows=17, tail_ms=START - 1))
    rows = (Row(18, ns(START + 3), "snapshot", ((1, 9900, 5), (-1, 10000, 7)), MEMBER),
            Row(19, ns(START + 4), "absolute", ((-1, 10000, 0),), MEMBER),
            Row(20, ns(START + 4), "absolute", ((-1, 10000, 9),), MEMBER))
    return window, identity(window, BUILDER), rows, len(raw)


def journal(tmp_path):
    return PreparationProgress(tmp_path / "progress")


def overwrite(path, raw):
    path.chmod(0o644)
    path.write_bytes(raw)


def rewrite_event(path, mutate):
    event = json_object(path.read_bytes())
    mutate(event)
    event["sha256"] = custody._digest({k: v for k, v in event.items() if k != "sha256"})
    overwrite(path, json_bytes(event))


def test_empty_status_preserves_historical_upper_debit(tmp_path):
    window, bound, _, _ = fixture(tmp_path)
    progress = journal(tmp_path)
    assert HISTORICAL_DEBIT == 1_798_934_685
    assert progress.summary()["cumulative_decompression_upper_debit"] == HISTORICAL_DEBIT
    assert progress.summary()["normalized_expanded_bytes"] == 0
    assert progress.load_rows(window["window_id"], bound) is None


def test_reader_cross_checks_current_window_against_cached_identity(tmp_path):
    window, bound, rows, expanded = fixture(tmp_path)
    progress = journal(tmp_path)
    progress.reserve_read("W0", bound)
    progress.complete_read("W0", bound, rows, expanded)
    changed = deepcopy(window); changed["book"]["path"] = "other-source.gz"
    with pytest.raises(ValueError, match="WINDOW_IDENTITY_MISMATCH"):
        source.read_window(tmp_path, changed, {"expanded_bytes": 0}, progress=progress, identity=bound)


def test_source_intent_is_durable_before_open_and_cached_rows_never_reopen(tmp_path, monkeypatch):
    window, bound, rows, expanded = fixture(tmp_path)
    progress, opens = journal(tmp_path), []
    original = source.normalized_lines

    def checked_open(*args, **kwargs):
        prior = PreparationProgress(progress.root)
        assert prior.summary()["normalized_reserved_bytes"] == MAX_READ_BYTES
        assert prior.summary()["normalized_expanded_bytes"] == 0
        with pytest.raises(ValueError, match="NO_RETRY"):
            prior.load_rows("W0", bound)
        opens.append(args[0])
        return original(*args, **kwargs)

    monkeypatch.setattr(source, "normalized_lines", checked_open)
    assert source.read_window(tmp_path, window, {"expanded_bytes": 0}, progress=progress, identity=bound) == rows
    assert len(opens) == 1
    assert progress.summary()["cumulative_decompression_upper_debit"] == HISTORICAL_DEBIT + expanded

    def forbidden_open(*args, **kwargs):
        pytest.fail("validated parsed-row checkpoint reopened normalized gzip")

    monkeypatch.setattr(source, "normalized_lines", forbidden_open)
    monkeypatch.setattr(source, "read_file", forbidden_open)
    meter = {"expanded_bytes": 0}
    assert source.read_window(tmp_path, window, meter, progress=PreparationProgress(progress.root), identity=bound) == rows
    assert meter == {"expanded_bytes": 0}


@pytest.mark.parametrize("failure", ["crc", "count", "interrupt"])
def test_source_failure_holds_entire_reservation_and_prevents_retry(tmp_path, monkeypatch, failure):
    window, bound, _, _ = fixture(tmp_path, corrupt_crc=failure == "crc")
    if failure == "count":
        window["book_rows"] += 1
        bound = identity(window, BUILDER)
    if failure == "interrupt":
        def interrupted(*args, **kwargs):
            raise KeyboardInterrupt()
        monkeypatch.setattr(source, "normalized_lines", interrupted)
    progress = journal(tmp_path)
    error_type = KeyboardInterrupt if failure == "interrupt" else (ValueError, gzip.BadGzipFile)
    with pytest.raises(error_type):
        source.read_window(tmp_path, window, {"expanded_bytes": 0}, progress=progress, identity=bound)
    restored = PreparationProgress(progress.root)
    assert restored.summary()["normalized_reserved_bytes"] == MAX_READ_BYTES
    assert restored.summary()["cumulative_decompression_upper_debit"] == HISTORICAL_DEBIT + MAX_READ_BYTES
    assert restored.events[-1]["state"] == ("INTERRUPTED" if failure == "interrupt" else "FAILED")
    with pytest.raises(ValueError, match="NO_RETRY"):
        source.read_window(tmp_path, window, {"expanded_bytes": 0}, progress=restored, identity=bound)


def test_crash_after_intent_cannot_be_completed_or_retried_by_new_owner(tmp_path):
    _, bound, rows, expanded = fixture(tmp_path)
    progress = journal(tmp_path)
    assert progress.reserve("W0", bound, MAX_READ_BYTES) == MAX_READ_BYTES
    restored = PreparationProgress(progress.root)
    with pytest.raises(ValueError, match="NO_RETRY"):
        restored.reserve_read("W0", bound)
    with pytest.raises(ValueError, match="NO_RETRY"):
        restored.load_rows("W0", bound)
    with pytest.raises(ValueError, match="NOT_OWNED"):
        restored.complete_read("W0", bound, rows, expanded)
    assert restored.summary()["normalized_reserved_bytes"] == MAX_READ_BYTES


def test_two_window_exact_cumulative_upper_debit_and_finite_intents(tmp_path):
    _, first, rows, expanded = fixture(tmp_path)
    _, second, _, _ = fixture(tmp_path, window_id="W1")
    _, third, _, _ = fixture(tmp_path, window_id="W2")
    progress = journal(tmp_path)
    progress.reserve_read("W0", first)
    progress.reserve_read("W1", second)
    assert progress.summary()["cumulative_decompression_upper_debit"] == 1_832_489_117
    progress.complete_read("W0", first, rows, expanded)
    progress.fail_read("W1", second, TimeoutError())
    restored = PreparationProgress(progress.root)
    status = restored.summary()
    assert status["normalized_expanded_bytes"] == expanded
    assert status["normalized_reserved_bytes"] == MAX_READ_BYTES
    assert status["cumulative_decompression_upper_debit"] == HISTORICAL_DEBIT + expanded + MAX_READ_BYTES
    assert (status["read_intents"], status["completed_reads"]) == (2, 1)
    with pytest.raises(ValueError, match="READ_BUDGET"):
        restored.reserve_read("W2", third)


def test_lossless_rows_keep_bigints_ties_zero_readd_order_and_lineage(tmp_path):
    _, bound, rows, expanded = fixture(tmp_path)
    rows = rows[:-1] + (replace(rows[-1], levels=((-1, 10000, I64),)),)
    progress = journal(tmp_path)
    progress.reserve_read("W0", bound)
    progress.complete_read("W0", bound, rows, expanded)
    restored = PreparationProgress(progress.root)
    actual = restored.load_rows("W0", bound)
    assert actual == rows and type(actual) is tuple
    assert actual[-1].levels == ((-1, 10000, I64),)
    assert actual[1].at == actual[2].at > 2**53
    assert all(type(row) is Row and type(row.levels) is tuple for row in actual)
    with pytest.raises(ValueError, match="NO_RETRY"):
        restored.reserve_read("W0", bound)


@pytest.mark.parametrize("change", ["source", "builder", "window", "lineage"])
def test_identity_changes_cannot_reuse_or_replace_rows(tmp_path, change):
    window, bound, rows, expanded = fixture(tmp_path)
    progress = journal(tmp_path)
    progress.reserve_read("W0", bound)
    progress.complete_read("W0", bound, rows, expanded)
    changed, pins = deepcopy(window), dict(BUILDER)
    if change == "source":
        changed["book"]["sha256"] = "3" * 64
    elif change == "builder":
        pins["source.py"] = "4" * 64
    elif change == "window":
        changed["end_exclusive_ms"] += 1
    else:
        changed["lineage_descriptor"]["tail_ms"] -= 1
    other = identity(changed, pins)
    restored = PreparationProgress(progress.root)
    with pytest.raises(ValueError, match="IDENTITY_MISMATCH"):
        restored.load_rows("W0", other)
    with pytest.raises(ValueError, match="IDENTITY_MISMATCH"):
        restored.reserve_read("W0", other)


@pytest.mark.parametrize("bad", [0, -1, True, MAX_READ_BYTES + 1])
def test_read_count_bounds_cannot_release_reservation(tmp_path, bad):
    _, bound, rows, _ = fixture(tmp_path)
    progress = journal(tmp_path)
    progress.reserve_read("W0", bound)
    with pytest.raises(ValueError, match="READ_COMPLETION"):
        progress.complete_read("W0", bound, rows, bad)
    assert PreparationProgress(progress.root).summary()["normalized_reserved_bytes"] == MAX_READ_BYTES


@pytest.mark.parametrize("flag", ["crc_validated", "count_validated"])
def test_validation_is_required_before_checkpoint_seal(tmp_path, flag):
    _, bound, rows, expanded = fixture(tmp_path)
    progress = journal(tmp_path)
    progress.reserve_read("W0", bound)
    with pytest.raises(ValueError, match="READ_COMPLETION"):
        progress.complete_read("W0", bound, rows, expanded, **{flag: False})
    with pytest.raises(ValueError, match="NO_RETRY"):
        PreparationProgress(progress.root).load_rows("W0", bound)


@pytest.mark.parametrize("change", ["count", "cursor", "member", "clock", "kind", "size", "duplicate"])
def test_bad_parsed_rows_never_get_sealed(tmp_path, change):
    _, bound, rows, expanded = fixture(tmp_path)
    if change == "count":
        rows = rows[:-1]
    else:
        fields = {"cursor": dict(row=2), "member": dict(member="wrong"), "clock": dict(at=ns(START)),
                  "kind": dict(kind="invented"), "size": dict(levels=((-1, 10000, -1),)),
                  "duplicate": dict(levels=((-1, 10000, 1), (-1, 10000, 2)))}
        rows = rows[:-1] + (replace(rows[-1], **fields[change]),)
    progress = journal(tmp_path)
    progress.reserve_read("W0", bound)
    with pytest.raises(ValueError, match="CHECKPOINT"):
        progress.complete_read("W0", bound, rows, expanded)
    assert progress.summary()["completed_reads"] == 0


@pytest.mark.parametrize("damage", ["hash", "partial", "oversize", "gap"])
def test_journal_corruption_fails_closed(tmp_path, damage):
    _, bound, rows, expanded = fixture(tmp_path)
    progress = journal(tmp_path)
    progress.reserve_read("W0", bound)
    progress.complete_read("W0", bound, rows, expanded)
    first = progress.root / "event-0000.json"
    if damage == "hash":
        event = json_object(first.read_bytes())
        event["data"]["reserved_bytes"] = 1
        overwrite(first, json_bytes(event))
    elif damage == "partial":
        overwrite(first, b'{"sequence":')
    elif damage == "oversize":
        overwrite(first, b" " * (custody.MAX_RECEIPT_BYTES + 1))
    else:
        first.unlink()
    with pytest.raises(ValueError):
        PreparationProgress(progress.root)


@pytest.mark.parametrize("damage", ["missing", "partial", "hash", "schema", "pickle"])
def test_bad_checkpoint_is_not_a_reason_to_decode_again(tmp_path, damage):
    _, bound, rows, expanded = fixture(tmp_path)
    progress = journal(tmp_path)
    progress.reserve_read("W0", bound)
    progress.complete_read("W0", bound, rows, expanded)
    end = progress.events[-1]
    ref = end["data"]["rows_ref"]
    blob = progress.store.root / (ref["encoded_sha256"] + ".blob")
    if damage == "missing":
        blob.unlink()
    elif damage in {"partial", "hash"}:
        encoded = blob.read_bytes()
        overwrite(blob, encoded[:-1] if damage == "partial" else bytes([encoded[0] ^ 1]) + encoded[1:])
    else:
        raw = b"\x80\x04not-a-supported-format" if damage == "pickle" else json_bytes(dict(rows=[]))
        wrong = progress.store.put(raw)
        rewrite_event(progress.root / "event-0001.json", lambda event: event["data"].update(rows_ref=wrong))
    restored = PreparationProgress(progress.root)
    with pytest.raises((ValueError, UnicodeDecodeError)):
        restored.load_rows("W0", bound)
    with pytest.raises(ValueError, match="NO_RETRY"):
        restored.reserve_read("W0", bound)


def test_intent_publication_failure_does_not_open_source(tmp_path, monkeypatch):
    window, bound, _, _ = fixture(tmp_path)
    progress = journal(tmp_path)

    def fail_write(*args, **kwargs):
        raise OSError("synthetic fsync/publication failure")

    def forbidden_open(*args, **kwargs):
        pytest.fail("gzip opened despite failed durable intent")

    monkeypatch.setattr(custody, "write_file", fail_write)
    monkeypatch.setattr(source, "normalized_lines", forbidden_open)
    with pytest.raises(OSError):
        source.read_window(tmp_path, window, {"expanded_bytes": 0}, progress=progress, identity=bound)
    assert progress.summary()["read_intents"] == 0


def test_crash_during_checkpoint_publication_leaves_no_usable_unsealed_rows(tmp_path, monkeypatch):
    _, bound, rows, expanded = fixture(tmp_path)
    progress = journal(tmp_path)
    progress.reserve_read("W0", bound)
    original = custody.write_file

    def fail_completion(root, name, raw):
        if name == "event-0001.json":
            raise OSError("interrupted after blob fsync")
        return original(root, name, raw)

    monkeypatch.setattr(custody, "write_file", fail_completion)
    with pytest.raises(OSError):
        progress.complete_read("W0", bound, rows, expanded)
    assert list(progress.store.root.glob("*.blob"))
    restored = PreparationProgress(progress.root)
    assert restored.summary()["normalized_reserved_bytes"] == MAX_READ_BYTES
    with pytest.raises(ValueError, match="NO_RETRY"):
        restored.load_rows("W0", bound)


def test_stage_start_and_lossless_output_are_durable_with_timing(tmp_path):
    _, bound, _, _ = fixture(tmp_path)
    progress = journal(tmp_path)
    output = dict(integer=I64, nullable=None, flags=[True, False])
    with progress.stage("lower.BASE", bound) as mark:
        started = PreparationProgress(progress.root)
        assert started.events[-1]["state"] == "STARTED"
        with pytest.raises(ValueError, match="NO_RETRY"):
            started.load_stage("lower.BASE", bound)
        mark.seal(output)
    restored = PreparationProgress(progress.root)
    assert restored.events[-1]["state"] == "SEALED"
    assert restored.events[-1]["elapsed_ns"] >= 0
    assert restored.load_stage("lower.BASE", bound) == output
    assert restored.summary()["cumulative_decompression_upper_debit"] == HISTORICAL_DEBIT


@pytest.mark.parametrize("error", [RuntimeError("synthetic"), KeyboardInterrupt(), SystemExit(2)])
def test_failed_or_interrupted_stage_does_not_invalidate_parsed_rows(tmp_path, error):
    _, bound, rows, expanded = fixture(tmp_path)
    progress = journal(tmp_path)
    progress.reserve_read("W0", bound)
    progress.complete_read("W0", bound, rows, expanded)
    with pytest.raises(type(error)):
        with progress.stage("lower.BASE", bound) as mark:
            mark.seal(dict(not_committed=True))
            raise error
    restored = PreparationProgress(progress.root)
    assert restored.events[-1]["state"] == ("FAILED" if isinstance(error, RuntimeError) else "INTERRUPTED")
    assert restored.load_rows("W0", bound) == rows
    with pytest.raises(ValueError, match="NO_RETRY"):
        restored.load_stage("lower.BASE", bound)
    with pytest.raises(ValueError, match="ALREADY_STARTED"):
        with restored.stage("lower.BASE", bound):
            pytest.fail("a failed stage ran again")


def test_stage_encoding_failure_is_retained_not_sealed(tmp_path):
    progress = journal(tmp_path)
    with pytest.raises(ValueError):
        with progress.stage("typed.BASE") as mark:
            mark.seal(dict(nonfinite=float("nan")))
    assert PreparationProgress(progress.root).events[-1]["state"] == "FAILED"


def test_fixed_caps_and_immutable_existing_intent(tmp_path):
    _, bound, _, _ = fixture(tmp_path)
    progress, stale = journal(tmp_path), journal(tmp_path)
    with pytest.raises(ValueError, match="FIXED_READ_CAP"):
        progress.reserve("W0", bound, MAX_READ_BYTES + 1)
    progress.reserve_read("W0", bound)
    original = (progress.root / "event-0000.json").read_bytes()
    with pytest.raises(FileExistsError):
        stale.reserve_read("W0", bound)
    assert (progress.root / "event-0000.json").read_bytes() == original
    assert not stale.active_reads


def test_bounded_checkpoint_reload_rejects_oversized_reference(tmp_path):
    _, bound, rows, expanded = fixture(tmp_path)
    progress = journal(tmp_path)
    progress.reserve_read("W0", bound)
    progress.complete_read("W0", bound, rows, expanded)
    rewrite_event(progress.root / "event-0001.json", lambda event: event["data"]["rows_ref"].update(
        raw_bytes=custody.MAX_CHECKPOINT_BYTES + 1))
    with pytest.raises(ValueError, match="CHECKPOINT_BOUND"):
        PreparationProgress(progress.root)


def test_journal_event_count_is_finite(tmp_path, monkeypatch):
    monkeypatch.setattr(custody, "MAX_EVENTS", 4)
    progress = journal(tmp_path)
    for name in ("bootstrap", "lower.BASE"):
        with progress.stage(name):
            pass
    assert len(PreparationProgress(progress.root).events) == 4
    with pytest.raises(ValueError, match="JOURNAL_BOUND"):
        with progress.stage("typed.BASE"):
            pytest.fail("journal event cap did not stop stage")
