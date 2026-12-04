"""Full-shape original export/readback; all work/economics remain authored."""
from collections import Counter
from dataclasses import fields
import gc
from pathlib import Path
import resource
import time

from quantbt.core.research_audit import _logical_digest
from tools.q121_runtime import qualify as q
from tools.q121_runtime.carry167_public_projection import input_tree, public_value
from tools.q121_runtime.carry167_study_archive import StudyArchive, Limits, iter_records
from tools.q121_runtime.carry167_study_provenance import StudySink
from tools.q121_runtime.carry167_transcode import footprint
from .carry167_whole_metadata_fixture import (
    SCOPE, capture_view, work_shape, original_revisions, large_revisions, public_shape, live_meta,
)

COLLECTIONS = frozenset({"records", "work_units", "logical_tasks", "source_spans",
    "physical_accounts", "financial_records"})


class Expected:
    """Independent row roster from original typed fields, not observed writer count."""
    def __init__(self): self.tables = {}
    def chunk(self, table, rows):
        records = [public_value(row) for row in rows]
        names = tuple(dict.fromkeys(key for row in records for key in row))
        records = [{key:row.get(key) for key in names} for row in records]
        value = dict(rows=len(records), logical_digest=_logical_digest(dict(table_name=table, records=records)))
        self.tables.setdefault(table, []).append(value)
    def rows(self, table, rows, *, size=128):
        page = []
        for row in rows:
            page.append(row)
            if len(page) == size:
                self.chunk(table, page)
                page = []
        if page or table not in self.tables: self.chunk(table, page)
    def value(self, table, key, payload): self.chunk(table, [dict(key=key, payload=payload)])


def expected_work(shape):
    expected = Expected()
    for owner, snapshot in (("source", shape.source), ("financial", shape.financial),
            ("lineage", shape.lineage), ("work", shape.work)):
        payload = snapshot.metadata()
        for key, value in payload.items():
            if key in COLLECTIONS: expected.rows("actual_" + owner + "_" + key, value)
        expected.value("actual_work_summaries", owner, {k:v for k,v in payload.items() if k not in COLLECTIONS})
        del payload
    return expected


def expected_public(result, native_reference):
    expected = Expected()
    wf, original = result.metadata["walk_forward"], result.metadata["walk_forward_result"]
    artifact, roster = wf["research_audit"], []
    for table in artifact.table_names:
        count, ids = 0, []
        for chunk in artifact.chunks(table):
            expected.tables.setdefault(table, []).append(dict(rows=chunk.row_count, logical_digest=chunk.logical_digest))
            count += chunk.row_count
            ids.append(chunk.chunk_id)
        roster.append(dict(table=table, rows=count, chunks=tuple(ids)))
    expected.rows("research_table_roster", roster)
    for key in ("run_manifest", "search_space_manifest", "instrument_manifest"):
        expected.value("research_manifests", key, getattr(artifact, key))
    expected.rows("public_wfo_metadata", (dict(key=k, payload=v) for k,v in wf.items()
        if k not in {"research_audit", "meta_selection"}), size=1)
    expected.rows("public_result_metadata", (dict(key=k, payload=v) for k,v in result.metadata.items()
        if k not in {"walk_forward", "walk_forward_result"}), size=1)
    names = []
    for field in fields(original):
        key, value = field.name, getattr(original, field.name)
        if key == "backtest_result":
            payload = dict(scope="ORIGINAL_CONTINUOUS_WINDOW_ACCOUNT",
                native_custody="EXISTING_WINDOW_ACCOUNT_REFERENCE", account=0,
                request=native_reference["request"], native_binding_sha256=native_reference["native_binding_sha256"])
        elif key == "metadata":
            payload = dict(scope="FULL_PUBLIC_WFO_METADATA_AND_META_ARTIFACT_TABLES", keys=tuple(value))
        else: payload = input_tree(value)
        expected.value("public_wfo_fields", key, payload)
        names.append(key)
    expected.value("public_result_references", "walk_forward_result", dict(
        scope="ORIGINAL_WFO_RESULT_ALL_DECLARED_FIELDS_WITH_EXPLICIT_BACK_REFERENCES",
        fields=tuple(names), research_tables=tuple(artifact.table_names), wfo_metadata=tuple(wf),
        native_custody="EXISTING_WINDOW_ACCOUNT_REFERENCE"))
    for key, collection in wf["meta_selection"].items():
        if key == "models": records = (dict(key=k, payload=v) for k,v in collection.items())
        elif key in {"records", "tasks", "snapshots", "observed_revisions"}:
            records = (dict(ordinal=i, payload=v) for i,v in enumerate(collection))
        else:
            expected.value("public_meta_metadata", key, collection)
            continue
        expected.rows("public_meta_" + key, records, size=1 if key == "snapshots" else 128)
    return expected


def expected_live(result):
    expected = Expected()
    meta = result.metadata["walk_forward"]["meta_selection"]
    for fi, snapshot in enumerate(meta["snapshots"]):
        expected.value("meta_snapshots", str(fi), dict(snapshot_id=snapshot.snapshot_id, snapshot=snapshot))
        record, task, revision = meta["records"][fi], meta["tasks"][fi], meta["observed_revisions"][fi]
        model_id = record["proposal"].model_id
        expected.value("meta_models", model_id, public_value(meta["models"][model_id]))
        expected.value("meta_decisions", str(fi), dict(record=record,
            decision_bundle=public_value(record["proposal"]), task=task,
            panel=revision.panel, provenance="AUTHORED_INJECTED"))
        expected.value("meta_origins", str(fi), dict(revision_id=revision.revision_id,
            revision=revision, completed_record=record))
    collections = {"records", "models", "tasks", "snapshots", "observed_revisions"}
    expected.rows("meta_runtime_metadata", (dict(key=k, payload=v) for k,v in meta.items() if k not in collections))
    return expected


def readback(writer, manifest, expected):
    actual, rows, largest, consumed = {}, 0, 0, 0
    for record in iter_records(writer.root, manifest_sha256=manifest["manifest_sha256"], limits=writer.limits):
        consumed += 1
        if record["kind"] == "table_chunk":
            value, payload = record["decoded"], record["payload"]
            table = payload["table"]
            ordinal = len(actual.setdefault(table, []))
            measured = dict(rows=payload["rows"], logical_digest=payload["logical_digest"])
            if (table not in expected.tables or ordinal >= len(expected.tables[table])
                    or measured != expected.tables[table][ordinal]):
                raise ValueError("whole cold independent row identity differs: " + table)
            actual[table].append(measured)
            largest = max(largest, payload["object"]["raw_bytes"])
            rows += payload["rows"]
            if value["logical_digest"] != measured["logical_digest"]:
                raise ValueError("decoded original chunk identity differs")
    if actual != expected.tables or consumed != manifest["record_count"] or manifest["account_intents"] != 0:
        raise ValueError("whole cold source roster/readback completion differs")
    return dict(exhausted=True, records=consumed, tables=len(actual), chunks=sum(map(len, actual.values())),
        rows=rows, largest_object_raw_bytes=largest, original_archive_census=True,
        account_intents=0, native_accounts=0, table_rows={k:sum(r["rows"] for r in v) for k,v in actual.items()})


def save_case(folder, name, producer):
    target = folder / name
    q.save(folder / (name + "-intent.json"), dict(case=name, scope=SCOPE,
        account_calls_authorized=0, raw_request_decodes=0, format="UNCHANGED_ORIGINAL_STUDY_ARCHIVE"))
    started = time.monotonic()
    try:
        writer, expected, counts = producer(target)
        manifest = writer.finalize(expected_chunks=dict(writer_sink_chunks(writer)))
        # Persist the completion seal before any independent assertion/readback.
        q.save(folder / (name + "-archive.json"), manifest)
        measured = readback(writer, manifest, expected)
        result = dict(status="PASS_WHOLE_AUTHORED_METADATA_STORAGE_ONLY", case=name, scope=SCOPE,
            population=counts, archive=manifest, readback=measured, footprint=footprint(target),
            seconds=time.monotonic() - started, financial_invocations=0, optimizer_proposals=0,
            model_fits=0, request_body_decodes=0)
        q.save(folder / (name + "-result.json"), result)
        return result
    except BaseException as error:
        q.save(folder / (name + "-failure.json"), dict(status="FAIL_RETAINED_WHOLE_METADATA",
            case=name, scope=SCOPE, exception_type=type(error).__module__ + "." + type(error).__qualname__,
            reason=str(error), seconds=time.monotonic() - started, financial_invocations=0,
            available_partial_archive=str(target), completion_not_implied=True))
        raise


def writer_sink_chunks(writer):
    # Source declarations are attached by the fixture, never inferred from files.
    return writer._authored_source_chunk_roster


def store(target):
    return StudyArchive(target, binding=dict(scope=SCOPE, financial_authority=False),
        limits=Limits(max_bytes=48 * 1024**2, max_object_bytes=64 * 1024**2,
            max_records=4096, max_accounts=4121))


def work_case(target, *, unavailable):
    shape = work_shape(unavailable=unavailable)
    counts = shape.population
    if counts != dict(generations=4116, tasks=7705, spans=8237, accounts=4121):
        raise ValueError("full closed work population differs")
    expected = expected_work(shape)
    q.save(target.parent / (target.name + "-expected.json"), expected.tables)
    writer, sink = store(target), None
    sink = StudySink(writer)
    ledger = sink.export_work(capture_view(shape), require_complete=not unavailable)
    if (ledger["coverage_complete"] is unavailable or ledger["counters_available"] is unavailable
            or len(ledger["work_units"]) != 8237):
        raise ValueError("typed normal/unavailable storage disposition differs")
    writer._authored_source_chunk_roster = dict(sink.chunks)
    return writer, expected, counts


def public_state(root):
    revisions = large_revisions(original_revisions(root))
    shape = work_shape(external=0, capture_closed=False)
    if shape.population != dict(generations=4116, tasks=7701, spans=8233, accounts=4117):
        raise ValueError("full open public work population differs")
    population = dict(shape.population)
    result = public_shape(shape, revisions)
    del shape
    gc.collect()
    native_reference = dict(request=dict(scope=SCOPE, request_identity="b" * 64), native_binding_sha256="f" * 64)
    return result, population, native_reference


def public_declaration(root):
    result, population, native_reference = public_state(root)
    expected = expected_public(result, native_reference)
    live_expected = expected_live(result)
    if set(expected.tables) & set(live_expected.tables): raise ValueError("live/public table identities overlap")
    expected.tables.update(live_expected.tables)
    return dict(schema="quantbt.q121167.public_metadata_declaration.v1", scope=SCOPE,
        tables=expected.tables, population=population, independent_of_writer=True,
        financial_invocations=0, optimizer_proposals=0, model_fits=0)


def validate_public_declaration(value):
    keys = {"schema", "scope", "tables", "population", "independent_of_writer",
        "financial_invocations", "optimizer_proposals", "model_fits"}
    required = {"trials", "candidates", "folds", "research_table_roster", "research_manifests",
        "public_wfo_metadata", "public_result_metadata", "public_wfo_fields", "public_result_references",
        "public_meta_records", "public_meta_tasks", "public_meta_snapshots", "public_meta_models",
        "public_meta_observed_revisions", "public_meta_metadata", "meta_snapshots", "meta_models",
        "meta_decisions", "meta_origins", "meta_runtime_metadata"}
    if (type(value) is not dict or set(value) != keys
            or value["schema"] != "quantbt.q121167.public_metadata_declaration.v1" or value["scope"] != SCOPE
            or type(value["population"]) is not dict
            or value["population"] != dict(generations=4116, tasks=7701, spans=8233, accounts=4117)
            or any(type(v) is not int for v in value["population"].values())
            or value["independent_of_writer"] is not True
            or any(type(value[k]) is not int or value[k] != 0 for k in
                ("financial_invocations", "optimizer_proposals", "model_fits"))
            or type(value["tables"]) is not dict or set(value["tables"]) != required):
        raise ValueError("exact independent public metadata declaration required")
    for name, rows in value["tables"].items():
        if type(rows) is not list or not rows or len(rows) > 4096:
            raise ValueError("finite declared metadata chunk roster required")
        for row in rows:
            if (type(row) is not dict or set(row) != {"rows", "logical_digest"}
                    or type(row["rows"]) is not int or not 0 <= row["rows"] <= 1000000
                    or type(row["logical_digest"]) is not str or len(row["logical_digest"]) != 64
                    or any(c not in "0123456789abcdef" for c in row["logical_digest"])):
                raise ValueError("exact declared metadata row/digest required")
    for name in ("meta_snapshots", "public_meta_snapshots", "meta_models", "meta_decisions", "meta_origins"):
        if len(value["tables"][name]) != 28 or any(r["rows"] != 1 for r in value["tables"][name]):
            raise ValueError("full28origin metadata declarations required")
    for name in ("public_wfo_metadata", "public_result_metadata"):
        if len(value["tables"][name]) > 64 or any(r["rows"] != 1 for r in value["tables"][name]):
            raise ValueError("one public metadata field per chunk required")
    return value


def public_case(target, root, *, declaration=None):
    if declaration is None: declaration = public_declaration(root)
    validate_public_declaration(declaration)
    result, population, native_reference = public_state(root)
    if (declaration.get("schema") != "quantbt.q121167.public_metadata_declaration.v1"
            or declaration.get("scope") != SCOPE or declaration.get("population") != population
            or declaration.get("independent_of_writer") is not True
            or any(type(declaration.get(k)) is not int or declaration[k] != 0
                for k in ("financial_invocations", "optimizer_proposals", "model_fits"))):
        raise ValueError("exact independent zero-account public metadata declaration required")
    expected = Expected()
    expected.tables = declaration["tables"]
    q.save(target.parent / (target.name + "-expected.json"), expected.tables)
    writer = store(target)
    class MetadataOnlyOwner:
        # A reference-only fixture: underlying archive has ZERO account intents.
        accounts = {0:native_reference}
        def __getattr__(self, name): return getattr(writer, name)
        @property
        def poisoned(self): return writer.poisoned
        @poisoned.setter
        def poisoned(self, value): writer.poisoned = value
    sink = StudySink(MetadataOnlyOwner())
    sink.native_returns = {0:result.native}
    live_meta(sink, result)
    sink.export_public(result)
    if not sink.public or not sink.public_meta or writer.accounts:
        raise ValueError("full public metadata not exported or account intent was fabricated")
    counts = dict(**population, history_snapshots=28, candidates_per_origin=128, panel_members=18,
        training_timestamps=sum(len(f.train_index) for f in result.metadata["walk_forward_result"].folds),
        training_revision_occurrences=sum(range(28)), fit_authority=False)
    counts["snapshot_representations"] = 2
    if counts["training_timestamps"] != 490560 or counts["training_revision_occurrences"] != 378:
        raise ValueError("whole public calendar/history populations differ")
    writer._authored_source_chunk_roster = dict(sink.chunks)
    return writer, expected, counts


def publish_case(context, name, *, declaration=None):
    folder = context.lane / "inspection"
    folder.mkdir(exist_ok=True)
    q.save(folder / (name + "-intent.json"), dict(case=name, scope=SCOPE, account_calls_authorized=0,
        raw_request_decodes=0, status="PUBLICATION_NOT_READBACK"))
    started = time.monotonic()
    try:
        writer, expected, counts = (public_case(folder / name, context.root, declaration=declaration) if name == "open-public-history"
            else work_case(folder / name, unavailable=True))
        manifest = writer.finalize(expected_chunks=dict(writer_sink_chunks(writer)))
        result = dict(status="COMPLETE_ARCHIVE_PENDING_INDEPENDENT_READBACK", case=name,
            population=counts, archive=manifest, expected_sha256=q.digest(folder / (name + "-expected.json")),
            seconds=time.monotonic() - started, financial_invocations=0, scope=SCOPE)
        q.save(folder / (name + "-publication.json"), result)
        command = "public-export" if name == "open-public-history" else "unavailable-export"
        q.save(context.lane / "commands" / command / "publication-reference.json", dict(
            publication_sha256=q.digest(folder / (name + "-publication.json")),
            expected_sha256=result["expected_sha256"], manifest_sha256=manifest["manifest_sha256"], case=name))
        return result
    except BaseException as error:
        q.save(folder / (name + "-failure.json"), dict(status="FAIL_RETAINED_METADATA_PUBLICATION", case=name,
            exception_type=type(error).__module__ + "." + type(error).__qualname__, reason=str(error),
            seconds=time.monotonic() - started, financial_invocations=0, scope=SCOPE))
        raise


def verify_case(context, name):
    import json
    from types import SimpleNamespace
    folder = context.lane / "inspection"
    folder.mkdir(exist_ok=True)
    started = time.monotonic()
    if name == "closed-work":
        target = context.root / ".maturin/q121-16-7/attempt-001/carry-whole-metadata-02/inspection/closed-work"
        manifest = json.loads(target.with_name("closed-work-archive.json").read_bytes())
        expected = expected_work(work_shape())
        q.save(folder / (name + "-expected.json"), expected.tables)
    else:
        target = folder / name
        command = "public-export" if name == "open-public-history" else "unavailable-export"
        out = context.lane / "commands" / command
        receipt, custody = (json.loads((out / n).read_bytes()) for n in ("receipt.json", "custody.json"))
        reference_path = out / "publication-reference.json"
        if (receipt["status"] != "PASS" or custody["status"] != "PASS"
                or custody["controller_receipt_sha256"] != q.digest(out / "receipt.json")
                or custody["evidence_pins"].get(str(reference_path.relative_to(context.root))) != q.digest(reference_path)):
            raise ValueError("completed publisher and exact pinned declaration required")
        reference = json.loads(reference_path.read_bytes())
        publication = json.loads((folder / (name + "-publication.json")).read_bytes())
        if (reference["case"] != name
                or reference["publication_sha256"] != q.digest(folder / (name + "-publication.json"))
                or reference["manifest_sha256"] != publication["archive"]["manifest_sha256"]
                or reference["expected_sha256"] != publication["expected_sha256"]
                or publication["expected_sha256"] != q.digest(folder / (name + "-expected.json"))):
            raise ValueError("independent declaration changed after publication")
        manifest, expected = publication["archive"], Expected()
        expected.tables = json.loads((folder / (name + "-expected.json")).read_bytes())
    limits = Limits(max_bytes=48 * 1024**2, max_object_bytes=64 * 1024**2, max_records=4096, max_accounts=4121)
    measured = readback(SimpleNamespace(root=target, limits=limits), manifest, expected)
    result = dict(status="PASS_WHOLE_AUTHORED_METADATA_STORAGE_ONLY", case=name, readback=measured,
        source_archive=str(target), archive=manifest, footprint=footprint(target),
        seconds=time.monotonic() - started, financial_invocations=0, optimizer_proposals=0,
        model_fits=0, raw_request_decodes=0, scope=SCOPE)
    q.save(folder / (name + "-result.json"), result)
    return result
