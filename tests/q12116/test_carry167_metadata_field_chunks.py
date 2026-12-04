"""Tiny authored output-only chunk gates; no data, alpha, or native execution."""
from copy import deepcopy
from pathlib import Path

import numpy as np
import pytest

from tools.q121_runtime.joint166_full_inputs import isolated_packages

isolated_packages(Path(__file__).resolve().parents[2])

from quantbt.core.research_audit import ColumnarResearchTableV1
from tools.q121_runtime import carry167_score_supplement as codec
from tools.q121_runtime.carry167_study_archive import Limits, StudyArchive, iter_records
from tools.q121_runtime.carry167_study_provenance import StudySink
from tools.q121_runtime.wfo163_study_archive import chunk_payload, restore_chunk


FIELD_TABLES = (
    "public_wfo_metadata", "public_result_metadata", "public_meta_snapshots",
)
ORDINARY_TABLES = (
    "ordinary", "public_meta_records", "public_meta_tasks", "public_meta_models",
    "public_meta_observed_revisions", "public_meta_metadata", "actual_work_work_units",
    "public_wfo_metadata_extra", "public_result_metadata_extra", "public_meta_snapshots_extra",
)
MIB = 1024**2
LIMITS = Limits(max_bytes=MIB, max_object_bytes=64 * 1024, max_records=64, max_accounts=1)
BINDING = dict(scope="AUTHORED_METADATA_STORAGE_ONLY", optional=None)


class WriterSpy:
    """The existing provenance spy's typed, synchronous chunk capture pattern."""

    def __init__(self):
        self.chunks = []
        self.closed = self.poisoned = False

    def append_chunk(self, chunk):
        assert isinstance(chunk, ColumnarResearchTableV1)
        self.chunks.append(chunk)

    def rows(self, table):
        return [row for chunk in self.chunks if chunk.table_name == table
                for row in chunk.to_records()]


@pytest.fixture(autouse=True)
def tiny_disk_budget(tmp_path):
    yield
    files = [path.stat() for path in tmp_path.rglob("*") if path.is_file()]
    assert sum(info.st_size for info in files) < MIB
    assert sum(info.st_blocks * 512 for info in files) < MIB


def assert_exact(actual, expected):
    """Compare source literals without losing container types or array bits."""
    assert type(actual) is type(expected)
    if isinstance(expected, np.ndarray):
        assert actual.dtype.str == expected.dtype.str
        assert actual.shape == expected.shape
        assert actual.tobytes(order="C") == expected.tobytes(order="C")
    elif isinstance(expected, dict):
        assert set(actual) == set(expected)
        for key in expected:
            assert_exact(actual[key], expected[key])
    elif isinstance(expected, (list, tuple)):
        assert len(actual) == len(expected)
        for left, right in zip(actual, expected, strict=True):
            assert_exact(left, right)
    elif isinstance(expected, float):
        assert actual.hex() == expected.hex()
    else:
        assert actual == expected


def field_rows(table):
    values = [
        ("zeta", None),
        ("empty", dict(mapping={}, sequence=[], tuple=(), text="", raw=b"")),
        ("alpha", dict(status="UNAVAILABLE", value=None, enabled=False, count=0,
                       provenance=dict(source="AUTHORED", revision="fixture-1"))),
        ("nested", dict(tasks=[dict(task_id="b", value=None), dict(task_id="a", value=7)],
                        note="x" * 4096, ranking=(("b", -0.0), ("a", 1.25)))),
        ("array", np.array([0x8000000000000000, 0x7FF8000000000033],
                           dtype=">u8").view(">f8").reshape(1, 2)),
    ]
    if table == "public_meta_snapshots":
        return [dict(ordinal=i, payload=dict(snapshot_id=key, fields=value))
                for i, (key, value) in enumerate(values)]
    return [dict(key=key, payload=value) for key, value in values]


def assert_physical_read_only(chunk):
    arrays = list(chunk.primitive_columns.values())
    arrays.extend(codes for codes, _ in chunk.dictionary_columns.values())
    for column in chunk.encoded_columns.values():
        arrays.extend((column.offsets, column.data))
    for array in arrays:
        assert not array.flags.writeable
        if array.size:
            with pytest.raises(ValueError):
                array.flat[0] = 0


@pytest.mark.parametrize("table", ORDINARY_TABLES)
@pytest.mark.parametrize("page_rows,sizes", [(2, [2, 2, 1]), (3, [3, 2]), (128, [5])])
def test_ordinary_tables_keep_requested_pagination(table, page_rows, sizes):
    writer = WriterSpy()
    sink = StudySink(writer, page_rows=page_rows)
    rows = [dict(key=key, payload=dict(ordinal=i, optional=None))
            for i, key in enumerate(("z", "a", "m", "b", "a"))]
    sink.rows(table, iter(rows))
    assert [chunk.row_count for chunk in writer.chunks] == sizes
    assert_exact(writer.rows(table), rows)
    assert sink.counts == {table: 5}
    assert not sink.poisoned


def test_default_ordinary_page_size_remains_128():
    writer = WriterSpy()
    sink = StudySink(writer)
    rows = [dict(ordinal=i, optional=None) for i in range(129)]
    sink.rows("ordinary", iter(rows))
    assert sink.page_rows == 128
    assert [chunk.row_count for chunk in writer.chunks] == [128, 1]
    assert [chunk.chunk_id for chunk in writer.chunks] == [
        "provenance:ordinary:000000:000000", "provenance:ordinary:000001:000001",
    ]
    assert_exact(writer.rows("ordinary"), rows)


@pytest.mark.parametrize("table", FIELD_TABLES)
@pytest.mark.parametrize("page_rows", [2, 128, 1024])
def test_metadata_flushes_each_whole_field_before_consuming_the_next(table, page_rows):
    writer = WriterSpy()
    sink = StudySink(writer, page_rows=page_rows)
    rows = field_rows(table)
    expected = deepcopy(rows)

    def source():
        for index, row in enumerate(rows):
            assert len(writer.chunks) == index
            yield row

    sink.rows(table, source())
    assert [chunk.row_count for chunk in writer.chunks] == [1, 1, 1, 1, 1]
    assert [chunk.chunk_id for chunk in writer.chunks] == [
        f"provenance:{table}:000000:000000", f"provenance:{table}:000001:000001",
        f"provenance:{table}:000002:000002", f"provenance:{table}:000003:000003",
        f"provenance:{table}:000004:000004",
    ]
    assert sink.chunks == {f"provenance:{table}:{i:06d}:{i:06d}": dict(table=table, rows=1)
                           for i in range(5)}
    assert sink.counts == {table: 5}
    assert_exact(writer.rows(table), expected)
    for chunk in writer.chunks:
        assert_physical_read_only(chunk)


@pytest.mark.parametrize("table", (*FIELD_TABLES, "ordinary"))
def test_empty_input_retains_one_named_zero_row_chunk(table):
    writer = WriterSpy()
    sink = StudySink(writer, page_rows=2)
    sink.rows(table, iter(()))
    chunk, = writer.chunks
    assert (chunk.table_name, chunk.chunk_id, chunk.row_count) == (
        table, f"provenance:{table}:000000:000000", 0)
    assert chunk.to_records() == []
    assert not chunk.primitive_columns and not chunk.dictionary_columns and not chunk.encoded_columns
    assert sink.chunks == {f"provenance:{table}:000000:000000": dict(table=table, rows=0)}
    assert sink.counts == {table: 0}


@pytest.mark.parametrize("table", FIELD_TABLES)
def test_null_empty_and_false_values_are_not_dropped_or_coerced(table):
    writer = WriterSpy()
    sink = StudySink(writer, page_rows=128)
    rows = [dict(key=key, payload=value) for key, value in (
        ("null", None), ("list", []), ("tuple", ()), ("mapping", {}),
        ("text", ""), ("bytes", b""), ("false", False), ("zero", 0), ("negative_zero", -0.0),
    )]
    sink.rows(table, iter(rows))
    assert [chunk.row_count for chunk in writer.chunks] == [1] * 9
    assert_exact(writer.rows(table), rows)


@pytest.mark.parametrize("table", FIELD_TABLES)
def test_array_fields_keep_dtype_shape_bits_and_detach_from_source(table):
    arrays = [
        np.array([0x8000000000000000, 0x7FF8000000000033,
                  0x7FF0000000000000, 0xFFF0000000000000], dtype=">u8").view(">f8").reshape(2, 2),
        np.arange(12, dtype=">i2").reshape(3, 4)[:, ::2],
        np.empty((2, 0, 3), dtype=">f4"),
        np.array(-0.0, dtype="<f8"),
        np.array([True, False]),
    ]
    rows = [dict(ordinal=i, payload=dict(array=array, status="AUTHORED", optional=None))
            for i, array in enumerate(arrays)]
    expected = deepcopy(rows)
    writer = WriterSpy()
    StudySink(writer, page_rows=128).rows(table, iter(rows))
    for array in arrays:
        array[...] = 0
    assert [chunk.row_count for chunk in writer.chunks] == [1, 1, 1, 1, 1]
    assert_exact(writer.rows(table), expected)
    for chunk, row in zip(writer.chunks, expected, strict=True):
        assert_physical_read_only(chunk)
        decoded = codec.decode(codec.encode(chunk_payload(chunk)))
        for column in decoded["encoded"].values():
            for array in (column["offsets"], column["data"]):
                assert not array.flags.writeable
                with pytest.raises(ValueError):
                    array.setflags(write=True)
        restored = restore_chunk(decoded)
        assert restored.logical_digest == chunk.logical_digest
        assert_physical_read_only(restored)
        assert_exact(restored.to_records(), [row])


@pytest.mark.parametrize("table", FIELD_TABLES)
def test_field_source_failure_preserves_only_the_published_prefix(table):
    writer = WriterSpy()
    sink = StudySink(writer, page_rows=128)
    error = RuntimeError("authored source failure")

    def source():
        yield dict(key="first", payload=None)
        raise error

    with pytest.raises(RuntimeError) as caught:
        sink.rows(table, source())
    assert caught.value is error
    assert writer.rows(table) == [dict(key="first", payload=None)]
    assert len(writer.chunks) == 1 and sink.counts == {table: 1}
    assert sink.poisoned
    with pytest.raises(ValueError, match="closed or failed sink"):
        sink.rows(table, [dict(key="late", payload=[])])
    assert len(writer.chunks) == 1


@pytest.mark.parametrize("table", FIELD_TABLES)
@pytest.mark.parametrize("change", [
    "extra_row", "missing_row", "extra_field", "missing_field", "status", "null_to_empty",
    "array_dtype", "array_shape", "array_bits",
])
def test_changed_field_chunk_cannot_retain_the_original_logical_pin(table, change):
    rows = [dict(key="authored", payload=dict(status="UNAVAILABLE", optional=None,
        array=np.array([0x8000000000000000, 0x7FF8000000000033], dtype=">u8").view(">f8")))]
    original = ColumnarResearchTableV1.from_records(table_name=table, chunk_id="authored-pin", records=rows)
    changed = deepcopy(rows)
    if change == "extra_row":
        changed.append(dict(key="foreign", payload=None))
    elif change == "missing_row":
        changed.clear()
    elif change == "extra_field":
        changed[0]["foreign"] = None
    elif change == "missing_field":
        del changed[0]["key"]
    elif change == "status":
        changed[0]["payload"]["status"] = "COMPLETE"
    elif change == "null_to_empty":
        changed[0]["payload"]["optional"] = []
    elif change == "array_dtype":
        changed[0]["payload"]["array"] = changed[0]["payload"]["array"].view(">u8")
    elif change == "array_shape":
        changed[0]["payload"]["array"] = changed[0]["payload"]["array"].reshape(1, 2)
    else:
        changed[0]["payload"]["array"].view(">u8")[1] ^= np.uint64(1)
    replacement = ColumnarResearchTableV1.from_records(
        table_name=table, chunk_id="authored-pin", records=changed)
    assert replacement.logical_digest != original.logical_digest
    payload = chunk_payload(replacement)
    payload["logical_digest"] = original.logical_digest
    with pytest.raises(ValueError, match="restored logical research identity differs"):
        restore_chunk(payload)


def test_real_archive_finalize_and_exhaustive_readback_match_authored_source(tmp_path):
    ordinary = [dict(ordinal=i, optional=None) for i in range(5)]
    authored = {table: field_rows(table) for table in FIELD_TABLES}
    expected_rows = {"ordinary": ordinary, **deepcopy(authored), "empty_rows": []}
    # This declaration is fixed before publication, never copied from sink/writer observations.
    plan = [
        ("ordinary", (2, 2, 1)),
        ("public_wfo_metadata", (1, 1, 1, 1, 1)),
        ("public_result_metadata", (1, 1, 1, 1, 1)),
        ("public_meta_snapshots", (1, 1, 1, 1, 1)),
        ("public_wfo_metadata", (0,)),
        ("public_result_metadata", (0,)),
        ("public_meta_snapshots", (0,)),
        ("empty_rows", (0,)),
    ]
    expected_chunks = {}
    for table, sizes in plan:
        for ordinal, size in enumerate(sizes):
            identity = f"provenance:{table}:{len(expected_chunks):06d}:{ordinal:06d}"
            expected_chunks[identity] = dict(table=table, rows=size)
    writer = StudyArchive(tmp_path / "study", binding=BINDING, limits=LIMITS)
    sink = StudySink(writer, page_rows=2)
    sink.rows("ordinary", iter(ordinary))
    for table in FIELD_TABLES:
        sink.rows(table, iter(authored[table]))
    for table in (*FIELD_TABLES, "empty_rows"):
        sink.rows(table, iter(()))
    assert sink.chunks == expected_chunks
    manifest = writer.finalize(expected_chunks=expected_chunks)
    assert writer.closed and not writer.poisoned
    assert (writer.root / "COMMIT").is_file()
    assert manifest["table_chunks"] == 22 and manifest["record_count"] == 24
    assert manifest["account_intents"] == 0 and manifest["financial_execution"] == "NONE"
    records = list(iter_records(writer.root, manifest_sha256=manifest["manifest_sha256"], limits=LIMITS))
    assert len(records) == manifest["record_count"]
    assert [record["ordinal"] for record in records] == list(range(24))
    assert [record["kind"] for record in records] == ["binding"] + ["table_chunk"] * 22 + ["source_chunk_roster"]
    assert_exact(records[0]["decoded"], BINDING)
    assert records[-1]["decoded"] == expected_chunks
    observed_rows, observed_chunks = {}, {}
    for record in records[1:-1]:
        chunk = restore_chunk(record["decoded"])
        assert_physical_read_only(chunk)
        observed_chunks[chunk.chunk_id] = dict(table=chunk.table_name, rows=chunk.row_count)
        observed_rows.setdefault(chunk.table_name, []).extend(chunk.to_records())
    assert list(observed_chunks) == list(expected_chunks)
    assert observed_chunks == expected_chunks
    assert_exact(observed_rows, expected_rows)


def test_real_archive_retains_all_empty_table_schemas(tmp_path):
    declaration = {
        "provenance:ordinary:000000:000000": dict(table="ordinary", rows=0),
        "provenance:public_wfo_metadata:000001:000000": dict(table="public_wfo_metadata", rows=0),
        "provenance:public_result_metadata:000002:000000": dict(table="public_result_metadata", rows=0),
        "provenance:public_meta_snapshots:000003:000000": dict(table="public_meta_snapshots", rows=0),
    }
    writer = StudyArchive(tmp_path / "study", binding=BINDING, limits=LIMITS)
    sink = StudySink(writer, page_rows=2)
    for table in ("ordinary", *FIELD_TABLES):
        sink.rows(table, iter(()))
    manifest = writer.finalize(expected_chunks=declaration)
    records = list(iter_records(writer.root, manifest_sha256=manifest["manifest_sha256"], limits=LIMITS))
    assert manifest["table_chunks"] == 4 and manifest["record_count"] == len(records) == 6
    assert records[-1]["kind"] == "source_chunk_roster" and records[-1]["decoded"] == declaration
    chunks = [restore_chunk(record["decoded"]) for record in records if record["kind"] == "table_chunk"]
    assert [chunk.chunk_id for chunk in chunks] == list(declaration)
    assert [chunk.table_name for chunk in chunks] == ["ordinary", *FIELD_TABLES]
    assert [chunk.row_count for chunk in chunks] == [0, 0, 0, 0]
    assert all(chunk.to_records() == [] and not chunk.primitive_columns
               and not chunk.dictionary_columns and not chunk.encoded_columns for chunk in chunks)


def test_exhaustive_iteration_rejects_extra_member_after_yielding_valid_records(tmp_path):
    declaration = {
        "provenance:public_wfo_metadata:000000:000000": dict(table="public_wfo_metadata", rows=1),
    }
    writer = StudyArchive(tmp_path / "study", binding=BINDING, limits=LIMITS)
    StudySink(writer).rows("public_wfo_metadata", [dict(key="authored", payload=None)])
    manifest = writer.finalize(expected_chunks=declaration)
    (writer.root / "unexpected-authored-member").write_bytes(b"not declared")
    stream = iter_records(writer.root, manifest_sha256=manifest["manifest_sha256"], limits=LIMITS)
    prefix = [next(stream) for _ in range(manifest["record_count"])]
    assert [record["kind"] for record in prefix] == ["binding", "table_chunk", "source_chunk_roster"]
    with pytest.raises(ValueError, match="unexpected study root member"):
        next(stream)


@pytest.mark.parametrize("table", FIELD_TABLES)
@pytest.mark.parametrize("change", ["missing", "extra", "rows", "table"])
def test_real_archive_cannot_seal_missing_extra_or_changed_source_census(tmp_path, table, change):
    identity = f"provenance:{table}:000000:000000"
    declaration = {identity: dict(table=table, rows=1)}
    if change == "missing":
        declaration.clear()
    elif change == "extra":
        declaration[f"provenance:{table}:000001:000001"] = dict(table=table, rows=1)
    elif change == "rows":
        declaration[identity]["rows"] = 2
    else:
        declaration[identity]["table"] = "foreign"
    writer = StudyArchive(tmp_path / "study", binding=BINDING, limits=LIMITS)
    sink = StudySink(writer, page_rows=128)
    sink.rows(table, [dict(key="authored", payload=dict(status="UNAVAILABLE", value=None))])
    with pytest.raises(ValueError, match="source (chunk roster incomplete|table row census differs)"):
        writer.finalize(expected_chunks=declaration)
    assert writer.poisoned and not writer.closed
    assert not (writer.root / "manifest.json").exists()
    assert not (writer.root / "COMMIT").exists()
