"""Source-authored concrete type gates; main alone seals/runs under no-native.

This is not the full 115/49-field output, a trained model, runtime/tap completion,
or financial acceptance. Original WalkForwardResult/Fold/window/back-reference
dispatch, real provider closures and maximum-size nesting remain unproved.
"""
from dataclasses import fields, replace
from decimal import Decimal

import numpy as np
import pandas as pd
import pytest

from tests.q12116.carry_imports import carry_imports, carry_import_scope as carry_import_scope

with carry_imports():
    from quantbt.core.research_audit import ColumnarResearchTableV1, ResearchAuditSchemaError
    from tools.q121_runtime.carry167_public_projection import input_tree, public_value
    from tools.q121_runtime.carry167_score_supplement import TAG
    from tools.q121_runtime.carry167_study_archive import Limits, StudyArchive, iter_records
    from tools.q121_runtime.carry167_study_provenance import StudySink
    from tools.q121_runtime.wfo163_study_archive import chunk_payload, restore_chunk
    from .carry167_actual_public_fixture import (
        ECONOMICS, SCOPE, actual_public_fixture, forbidden_provider_build, public_meta_rows,
    )


MIB = 1024**2
LIMITS = Limits(max_bytes=4 * MIB, max_object_bytes=2 * MIB, max_records=128, max_accounts=1)


class WriterSpy:
    def __init__(self):
        self.closed = self.poisoned = False
        self.chunks = []

    def append_chunk(self, chunk):
        assert isinstance(chunk, ColumnarResearchTableV1)
        self.chunks.append(chunk)

    def rows(self, table):
        return [r for c in self.chunks if c.table_name == table for r in c.to_records()]


@pytest.fixture(scope="module")
def authored():
    return actual_public_fixture()


@pytest.fixture(autouse=True)
def tiny_disk_budget(tmp_path):
    yield
    files = [p.stat() for p in tmp_path.rglob("*") if p.is_file()]
    assert sum(s.st_size for s in files) < 4 * MIB
    assert sum(s.st_blocks * 512 for s in files) < 4 * MIB


def assert_exact(actual, expected):
    assert type(actual) is type(expected)
    if isinstance(expected, np.ndarray):
        assert actual.dtype.str == expected.dtype.str
        assert actual.shape == expected.shape
        assert actual.tobytes(order="C") == expected.tobytes(order="C")
    elif isinstance(expected, dict):
        assert set(actual) == set(expected)
        for key in expected:
            assert_exact(actual[key], expected[key])
    elif isinstance(expected, (tuple, list)):
        assert len(actual) == len(expected)
        for left, right in zip(actual, expected, strict=True):
            assert_exact(left, right)
    elif isinstance(expected, float):
        assert actual.hex() == expected.hex()
    elif isinstance(expected, pd.Timestamp):
        assert actual.value == expected.value
        assert str(actual.tz) == str(expected.tz) == "UTC"
    else:
        assert actual == expected


def roundtrip(value, *, inputs=False):
    projected = public_value(input_tree(value) if inputs else value)
    chunk = ColumnarResearchTableV1.from_records(
        table_name="authored_actual_types", chunk_id="authored:single",
        records=[dict(key="authored", payload=projected)],
    )
    restored = restore_chunk(chunk_payload(chunk))
    assert restored.logical_digest == chunk.logical_digest
    row, = restored.to_records()
    assert row["key"] == "authored"
    assert_exact(row["payload"], projected)
    return row["payload"]


def assert_dataclass_declaration(payload, original):
    assert set(payload) == {"kind", "fields"}
    assert payload["kind"] == type(original).__module__ + "." + type(original).__qualname__
    assert set(payload["fields"]) == {f.name for f in fields(original)}


@pytest.mark.parametrize("name", [
    "metric", "family", "candidate", "role", "observation", "task", "panel", "forward",
    "revision", "empty_snapshot", "snapshot", "settings", "numeric_limits", "scaler",
    "model", "decision",
])
def test_actual_production_dataclasses_keep_exact_declared_field_sets(authored, name):
    revision = authored.snapshot.revisions[0]
    values = dict(
        metric=authored.metric, family=authored.task.family,
        candidate=authored.task.candidates[0], role=authored.task.roles[0],
        observation=authored.task.candidates[0].observation, task=authored.task,
        panel=revision.panel, forward=revision.outcomes[0], revision=revision,
        empty_snapshot=authored.empty_snapshot, snapshot=authored.snapshot,
        settings=authored.model.settings, numeric_limits=authored.model.numeric_limits,
        scaler=authored.scaler, model=authored.model, decision=authored.decision,
    )
    original = values[name]
    declared = roundtrip(original)
    assert_dataclass_declaration(declared, original)
    assert_dataclass_declaration(roundtrip(original, inputs=True), original)


def test_authored_support_references_and_model_fields_are_not_a_fit_claim(authored):
    model = roundtrip(authored.model)["fields"]
    assert authored.snapshot.origin_count == authored.model.origin_count == 12
    assert authored.empty_snapshot.origin_count == 0
    assert model["settings"]["fields"]["min_matured_origins"] == 12
    assert model["settings"]["fields"]["learner_id"] == "ridge_origin_sum_v1"
    assert model["numeric_limits"]["fields"]["max_workspace_bytes"] == 256_000_000
    assert model["training_snapshot_id"] == authored.snapshot.snapshot_id
    assert len(model["revision_references"]) == len(model["fit_row_references"]) == 12
    for revision, reference, row in zip(authored.snapshot.revisions,
                                      model["revision_references"], model["fit_row_references"], strict=True):
        assert reference == (revision.task.task_id, revision.revision_id, revision.content_digest)
        assert row == (revision.task.task_id, revision.revision_id,
                       revision.task.candidates[1].evaluation_id, 1.0)
    assert model["coefficients"] == model["reference_b"] == (0.0, 0.0, 0.0)
    assert model["reference_gram"] == ((10.0, 0.0, 0.0), (0.0, 10.0, 0.0), (0.0, 0.0, 10.0))
    assert model["scaler"]["mean"] == (0.0, 0.0, 0.0)
    assert model["scaler"]["scale"] == (1.0, 1.0, 1.0)
    assert model["backend"] == dict(scope=SCOPE, ffi_calls=0, fitted=False)
    assert model["information_as_of"] == pd.Timestamp("2021-01-01", tz="UTC")
    assert model["fit_completed_at"] == pd.Timestamp("2021-01-01 01:00", tz="UTC")
    assert model["wall_generated_at"] == pd.Timestamp("2022-01-01", tz="UTC")


def test_mature_and_empty_history_and_revision_nulls_survive(authored):
    empty, mature = (roundtrip(s)["fields"] for s in (authored.empty_snapshot, authored.snapshot))
    assert empty["revisions"] == ()
    assert len(mature["revisions"]) == 12
    assert mature["authorized_corpora"] == ("authored-corpus",)
    assert mature["snapshot_order"] == 3
    first = mature["revisions"][0]["fields"]
    assert first["parent_revision_id"] is first["correction_reason"] is None
    assert first["verification"] == "reviewed_import"
    assert first["revision_available_at"] == pd.Timestamp("2020-01-01 03:00", tz="UTC")
    assert first["panel"]["fields"]["base_cap"] == 16
    observation = first["outcomes"][0]["fields"]["observation"]["fields"]
    assert observation["status"] == {
        TAG: "enum", "type": "quantbt.optimization.meta_selection.records.OutcomeStatus", "value": "VALID",
    }
    assert first["outcomes"][0]["fields"]["reporting_lag_seconds"] == 3600.0


def test_decision_predictions_and_legitimate_fallback_nulls(authored):
    declaration = roundtrip(authored.decision)["fields"]
    winner = authored.task.candidates[1].evaluation_id
    assert declaration["proposed_evaluation_id"] == declaration["actual_evaluation_id"] == winner
    assert declaration["ranked_ids"] == (winner, authored.task.anchor_candidate_evaluation_id)
    assert declaration["predictions"][1]["yhat"] == -0.25
    assert declaration["predictions"][1]["qhat"] == 1.25
    assert declaration["predictions"][1]["eligible"] is True
    anchor = authored.task.anchor_candidate_evaluation_id
    fallback = replace(
        authored.decision, proposed_evaluation_id=anchor, actual_evaluation_id=None,
        proposed_params=dict(authored.task.anchor.effective_params), model_id=None,
        training_snapshot_id=None, fit_completed_at=None, mode="proposal",
        status="META_SUPPORT_INSUFFICIENT", predictions=(), tie_set=(), ranked_ids=(),
    )
    cold = roundtrip(fallback)["fields"]
    assert cold["proposed_evaluation_id"] == anchor
    assert cold["actual_evaluation_id"] is cold["model_id"] is cold["fit_completed_at"] is None
    assert cold["training_snapshot_id"] is None and cold["predictions"] == ()


def test_default_public_projection_retains_pandas_typed_keys_and_null_risk(authored):
    writer = WriterSpy()
    sink = StudySink(writer)
    for table, rows in public_meta_rows(authored).items():
        sink.rows(table, iter(rows))
        assert_exact(writer.rows(table), public_value(rows))
    metadata = {r["key"]: r["payload"] for r in writer.rows("public_wfo_metadata")}
    assert metadata["params_by_fold"] == dict(kind="typed_mapping", items=(
        (0, dict(funding_lookback=6)), (7, dict(funding_lookback=3)),
    ))
    populated, empty = metadata["fold_selection_table"], metadata["inner_fold_table"]
    assert populated["kind"] == empty["kind"] == "pandas.DataFrame"
    assert populated["columns"]["name"] == "authored_fields"
    assert populated["index"]["name"] == "observed_at"
    assert populated["index"]["dtype"]["timezone"] == "UTC"
    assert_exact(populated["index"]["nanoseconds"], authored.frame.index.as_unit("ns").asi8)
    assert empty["index"]["nanoseconds"].shape == (0,)
    assert tuple(column["values"] for column in empty["data"]) == ((), (), (), ())
    assert populated["data"][0]["dtype"]["text"] == "Int64"
    assert populated["data"][0]["values"][1] == dict(kind="pandas_null", value="NA")
    assert populated["data"][1]["dtype"]["storage"] == "python"
    assert populated["data"][1]["values"] == ("AUTHORED", dict(kind="pandas_null", value="NA"))
    minus_zero, missing_float = populated["data"][2]["values"]
    assert minus_zero == {
        TAG: "numpy_scalar", "dtype": np.dtype("float64").str, "data": np.float64(-0.0).tobytes(),
    }
    assert missing_float == {
        TAG: "numpy_scalar", "dtype": np.dtype("float64").str, "data": np.float64(float("nan")).tobytes(),
    }
    assert populated["data"][3]["values"] == (None, None)
    assert populated["attrs"] == dict(scope=SCOPE)
    risk = {r["key"]: r["payload"] for r in writer.rows("public_result_metadata")}
    assert risk == authored.result_metadata
    assert risk["risk_schema"] is risk["risk_configuration_json"] is None
    assert risk["currency_units"][0][1] == "0.01"
    assert risk["instrument_units"][0][2:4] == ("0.001", "1")
    assert not writer.poisoned


def test_provider_input_tree_uses_source_identity_without_calling_builder(authored):
    declaration = roundtrip(authored.provider, inputs=True)
    assert declaration == dict(
        kind="quantbt.core.financial_wfo.FinancialWfoProviderV1",
        provider_id="authored-no-execution-provider", economics_id=ECONOMICS, schema_version=1,
        trial_retention="score",
        build=dict(module=forbidden_provider_build.__module__,
                   qualified_name="forbidden_provider_build",
                   scope="PINNED_SOURCE_AND_FULL_EXECUTED_REQUESTS_NOT_CHECKPOINT"),
    )
    writer = WriterSpy()
    sink = StudySink(writer)
    sink.value("authored_input_trees", "provider", input_tree(authored.provider))
    assert writer.rows("authored_input_trees") == [dict(key="provider", payload=declaration)]
    assert authored.provider.build is forbidden_provider_build
    audit = replace(authored.provider, trial_retention="audit")
    assert roundtrip(audit, inputs=True) == {**declaration, "trial_retention": "audit"}
    with pytest.raises(ResearchAuditSchemaError, match="unsupported research-audit value type"):
        roundtrip(authored.provider)


@pytest.mark.parametrize("array", [
    np.array([0x8000000000000000, 0x7FF8000000000033], dtype=">u8").view(">f8").reshape(1, 2),
    np.arange(12, dtype="<i2").reshape(3, 4)[:, ::2],
    np.empty((0, 2), dtype=">f4"), np.array(-0.0, dtype="<f8"),
])
def test_default_sink_preserves_numeric_ndarray_dtype_shape_and_bits(array):
    writer = WriterSpy()
    StudySink(writer).value("public_wfo_metadata", "authored-array", array)
    restored = restore_chunk(chunk_payload(writer.chunks[0]))
    row, = restored.to_records()
    assert row["key"] == "authored-array"
    assert_exact(row["payload"], array)


def test_real_archive_exhaustively_reads_every_authored_type_chunk(tmp_path, authored):
    source = public_meta_rows(authored)
    source["authored_input_trees"] = [dict(key="provider", payload=input_tree(authored.provider))]
    source["authored_empty_table"] = []
    expected = {name: public_value(rows) for name, rows in source.items()}
    sizes = {
        "public_meta_models": (1,), "public_meta_tasks": (1,),
        "public_meta_snapshots": (1, 1), "public_meta_observed_revisions": (1,),
        "public_meta_records": (1,), "public_wfo_metadata": (1, 1, 1),
        "public_result_metadata": (1, 1, 1, 1, 1, 1),
        "authored_input_trees": (1,), "authored_empty_table": (0,),
    }
    roster = {}
    for table, pages in sizes.items():
        for ordinal, count in enumerate(pages):
            identity = f"provenance:{table}:{len(roster):06d}:{ordinal:06d}"
            roster[identity] = dict(table=table, rows=count)
    writer = StudyArchive(tmp_path / "authored-types", binding=dict(scope=SCOPE), limits=LIMITS)
    sink = StudySink(writer, page_rows=2)
    for table, rows in source.items():
        sink.rows(table, iter(rows))
    assert sink.chunks == roster
    manifest = writer.finalize(expected_chunks=roster)
    assert manifest["account_intents"] == 0 and manifest["financial_execution"] == "NONE"
    assert writer.closed and not writer.poisoned
    assert (writer.root / "COMMIT").is_file()
    records = list(iter_records(writer.root, manifest_sha256=manifest["manifest_sha256"], limits=LIMITS))
    assert len(records) == manifest["record_count"] == len(roster) + 2
    assert [r["ordinal"] for r in records] == list(range(len(records)))
    assert [r["kind"] for r in records] == ["binding"] + ["table_chunk"] * len(roster) + ["source_chunk_roster"]
    assert records[0]["decoded"] == dict(scope=SCOPE)
    assert records[-1]["decoded"] == roster
    observed, chunks = {}, {}
    for record in records[1:-1]:
        chunk = restore_chunk(record["decoded"])
        chunks[chunk.chunk_id] = dict(table=chunk.table_name, rows=chunk.row_count)
        observed.setdefault(chunk.table_name, []).extend(chunk.to_records())
    assert chunks == roster and list(chunks) == list(roster)
    assert_exact(observed, expected)


class OpaqueLeaf:
    def __repr__(self):
        raise AssertionError("opaque leaf must not be stringified")


@pytest.mark.parametrize("leaf", [
    Decimal("0.01"), forbidden_provider_build, {1, 2}, frozenset({1}), OpaqueLeaf(),
], ids=["decimal", "callable", "set", "frozenset", "opaque"])
def test_unsupported_leaf_fails_closed_without_repr_or_later_publication(leaf):
    payload = dict(nested=(dict(value=leaf),))
    assert public_value(payload)["nested"][0]["value"] is leaf
    with pytest.raises(ResearchAuditSchemaError, match="unsupported research-audit value type"):
        ColumnarResearchTableV1.from_records(
            table_name="authored-rejected", chunk_id="authored:bad",
            records=[dict(key="bad", payload=public_value(payload))],
        )
    writer = WriterSpy()
    sink = StudySink(writer)
    consumed = []

    def rows():
        consumed.append("prefix")
        yield dict(key="prefix", payload=dict(status="AUTHORED", risk_schema=None))
        consumed.append("bad")
        yield dict(key="bad", payload=payload)
        consumed.append("late")
        yield dict(key="late", payload="must not publish")

    with pytest.raises(ResearchAuditSchemaError, match="unsupported research-audit value type"):
        sink.rows("public_wfo_metadata", rows())
    assert consumed == ["prefix", "bad"]
    assert writer.rows("public_wfo_metadata") == [dict(key="prefix", payload=dict(status="AUTHORED", risk_schema=None))]
    assert sink.counts == {"public_wfo_metadata": 1}
    assert len(writer.chunks) == 1 and sink.poisoned
    with pytest.raises(ValueError, match="closed or failed sink"):
        sink.value("public_wfo_metadata", "late", None)
    assert len(writer.chunks) == 1
