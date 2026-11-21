"""Cold rendering controls, not financial-account or venue-execution tests."""
from copy import deepcopy
import json
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest

from quantbt.backends import native_event_chronological_public as public
from quantbt.backends.native_event import NativeEventBackend
from quantbt.core.event_chronology_contract import ChronologicalOHLCV1
from quantbt.core.reactive import NativeFillEvent
from quantbt.core.schema import OrderSide


LINEAGE = dict(tag="exit-tag", campaign_id="campaign-7", cycle_id="cycle-3",
               level_id="tp-2", parent_order_id="entry", oco_group_id="exits")


def fixture(path, *, count=1, sink="jsonl"):
    fills = tuple(NativeFillEvent(timestamp=pd.Timestamp("2024-01-01T04:00:00Z"),
        symbol="A", side=OrderSide.SELL, qty=float(index + 2), price=110., fee=.25,
        order_id="partial-exit", **LINEAGE,
        metadata=dict(campaign_id="stale-metadata", custom={"id": 2**60 + 1, "empty": None}))
        for index in range(count))
    session = SimpleNamespace(chronology=ChronologicalOHLCV1((0,), "OHLC"),
        retain_event_ledger=True, _chronology_liquidation=None, fill_count=count,
        event_count=0, rejected_count=0, canceled_count=0, events=(),
        retain_terminal_orders=False, fills=fills)
    result = SimpleNamespace(fills=NativeEventBackend._fills_from_reactive_session(session),
        metadata=dict(audit_sink=sink, audit_sink_path=str(path), lifecycle_counters={},
            command_report=pd.DataFrame([dict(order_id="partial-exit")]),
            order_events=pd.DataFrame([dict(event_name="not-the-canonical-table")]),
            chronology_lifecycle_v1=pd.DataFrame([
                dict(event_name="place", order_id="partial-exit", sequence=0),
                dict(event_name="fill", order_id="partial-exit", sequence=1)])))
    return result, session


def test_project_result_exports_canonical_fill_lineage(tmp_path):
    result, session = fixture(tmp_path)
    public.project_result(result, session=session, commands=(), report_level="audit")
    rows = [json.loads(line) for line in (tmp_path / "fill_ledger.jsonl").read_text().splitlines()]
    assert rows[0]["metadata"] == dict(result.fills[0].metadata)
    assert {key: rows[0]["metadata"][key] for key in LINEAGE} == LINEAGE
    assert result.metadata["audit_artifacts"]["format"] == "jsonl"


def test_writer_keeps_every_partial_fill_and_all_metadata(tmp_path):
    result, _ = fixture(tmp_path, count=2)
    public._write_audit_tables(result)
    rows = [json.loads(line) for line in (tmp_path / "fill_ledger.jsonl").read_text().splitlines()]
    assert [row["order_id"] for row in rows] == ["partial-exit"] * 2
    assert [row["qty"] for row in rows] == [2., 3.]
    assert all(row["metadata"] == dict(fill.metadata) for row, fill in zip(rows, result.fills))


def test_writer_does_not_mutate_native_or_public_fills(tmp_path):
    result, session = fixture(tmp_path)
    native_before = deepcopy(session.fills)
    public_before = deepcopy(result.fills)
    tables_before = {key: result.metadata[key].copy(deep=True) for key in
                     ("command_report", "order_events", "chronology_lifecycle_v1")}
    public._write_audit_tables(result)
    assert session.fills == native_before and result.fills == public_before
    for key, table in tables_before.items():
        pd.testing.assert_frame_equal(result.metadata[key], table)
    actual = [json.loads(line) for line in (tmp_path / "order_events.jsonl").read_text().splitlines()]
    assert actual == tables_before["chronology_lifecycle_v1"].to_dict(orient="records")


def test_writer_preserves_null_lineage_and_empty_fill_table(tmp_path):
    result, _ = fixture(tmp_path / "empty", count=0)
    public._write_audit_tables(result)
    assert not (tmp_path / "empty/fill_ledger.jsonl").read_text().strip()
    result, _ = fixture(tmp_path / "null")
    result.fills = tuple(__import__("dataclasses").replace(fill,
        metadata={key: None for key in LINEAGE}) for fill in result.fills)
    public._write_audit_tables(result)
    row = json.loads((tmp_path / "null/fill_ledger.jsonl").read_text())
    assert row["metadata"] == {key: None for key in LINEAGE}


@pytest.mark.parametrize("sink", ["jsonl", "parquet"])
@pytest.mark.parametrize("name", ["command_report", "order_events", "fill_ledger"])
def test_writer_will_not_overwrite_existing_export(tmp_path, monkeypatch, sink, name):
    result, _ = fixture(tmp_path, sink=sink)
    if sink == "parquet":
        monkeypatch.setattr(pd.DataFrame, "to_parquet", lambda table, stream, **kw: stream.write(b"synthetic-complete"))
    target = tmp_path / (name + "." + sink)
    target.write_text("protected")
    old_artifacts = {"format": "old", "sentinel": "keep"}
    result.metadata["audit_artifacts"] = old_artifacts
    with pytest.raises(FileExistsError):
        public._write_audit_tables(result)
    assert target.read_text() == "protected"
    names = ["command_report", "order_events", "fill_ledger"]
    assert {p.stem for p in tmp_path.iterdir()} == set(names[:names.index(name) + 1])
    assert result.metadata["audit_artifacts"] is old_artifacts
    for prior in names[:names.index(name)]:
        data = (tmp_path / (prior + "." + sink)).read_bytes()
        assert data == b"synthetic-complete" if sink == "parquet" else bool(data) and data != b"protected"


@pytest.mark.parametrize("sink", ["jsonl", "parquet"])
@pytest.mark.parametrize("name", ["command_report", "order_events", "fill_ledger"])
def test_writer_failure_keeps_original_exception_and_partial_file(tmp_path, monkeypatch, sink, name):
    result, _ = fixture(tmp_path, sink=sink)
    failure = OSError("test-partial-writer")
    original = pd.DataFrame.to_json
    def writer(table, stream, **kwargs):
        if Path(stream.name).stem == name:
            stream.write("partial" if sink == "jsonl" else b"partial")
            raise failure
        return original(table, stream, **kwargs) if sink == "jsonl" else stream.write(b"synthetic-complete")
    monkeypatch.setattr(pd.DataFrame, "to_json" if sink == "jsonl" else "to_parquet", writer)
    old_artifacts = {"format": "old", "sentinel": "keep"}
    result.metadata["audit_artifacts"] = old_artifacts
    with pytest.raises(OSError) as captured:
        public._write_audit_tables(result)
    assert captured.value is failure
    assert (tmp_path / (name + "." + sink)).read_bytes() == b"partial"
    names = ["command_report", "order_events", "fill_ledger"]
    assert {p.stem for p in tmp_path.iterdir()} == set(names[:names.index(name) + 1])
    assert result.metadata["audit_artifacts"] is old_artifacts
    for prior in names[:names.index(name)]:
        data = (tmp_path / (prior + "." + sink)).read_bytes()
        assert data == b"synthetic-complete" if sink == "parquet" else bool(data) and data != b"partial"


def test_parquet_routing_uses_same_canonical_fill_table(tmp_path, monkeypatch):
    result, _ = fixture(tmp_path, sink="parquet")
    captured = []
    def record(table, stream, *, index):
        assert index is False
        captured.append((Path(stream.name).name, table.copy(deep=True)))
        stream.write(b"synthetic-writer-not-a-parquet-file")
    monkeypatch.setattr(pd.DataFrame, "to_parquet", record)
    public._write_audit_tables(result)
    assert [name for name, _ in captured] == ["command_report.parquet", "order_events.parquet", "fill_ledger.parquet"]
    assert captured[-1][1].iloc[0]["metadata"] == dict(result.fills[0].metadata)
    assert result.metadata["audit_artifacts"]["format"] == "parquet"


@pytest.mark.parametrize("level,sink", [("audit", "memory"), ("audit", "none"), ("standard", "jsonl"), ("score", "jsonl")])
def test_other_result_paths_do_not_call_export_writer(tmp_path, monkeypatch, level, sink):
    result, session = fixture(tmp_path, sink=sink)
    def forbidden(*args, **kwargs):
        pytest.fail("this result path must not write audit exports")
    monkeypatch.setattr(public, "_write_audit_tables", forbidden)
    public.project_result(result, session=session, commands=(), report_level=level)
    assert not list(tmp_path.iterdir())
