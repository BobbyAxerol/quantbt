"""Cold existing-record/codec feasibility only; no finance, fit or native import."""
from dataclasses import fields, replace
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time

from . import carry167_capacity_lane as base
from . import carry167_capacity_recovery as controller
from . import qualify as q

ROOT = base.ROOT
OLD = ROOT / ".maturin/q121-16-3/attempt-001/public-study-carry-mode4-v3"
PREP = ROOT / ".maturin/q121-16-7/attempt-001/carry-full-preparation-04/preparation"
ADMISSION = "docs/upgrades/q121-16/CARRY_METADATA_COLD_ADMISSION.md"
SIDECAR = "docs/upgrades/q121-16/NUMBA_UNIT_OWNER_SOURCE_PROPOSAL.md"
MANIFEST_SHA = "7082dabdad9731d1d5f7ef6ad59505a6e02abd027279d9e3b3fb4877b0fd86fc"
ORDER = ("pure", "architecture", "inspect")
TESTS = tuple("tests/q12116/" + n + ".py" for n in (
    "test_carry167_score_supplement", "test_carry167_study_archive", "test_carry167_study_provenance")) \
    + ("tests/tools/test_wfo163_study_archive.py",)
LIMITS = dict(base.LIMITS, command_seconds=600, pure_seconds=180, inspect_seconds=180)


class Context(base.Context):
    @property
    def lane(self): return self.root / ".maturin/q121-16-7/attempt-001/carry-metadata-cold-02"
    @property
    def tests(self): return TESTS
    @property
    def order(self): return ORDER
    def command(self, name):
        if name not in ORDER: raise ValueError("registered metadata command required")
        return [self.python, "-B", "tools/check_module_architecture.py"] if name == "architecture" else [
            self.python, "-B", "-m", "tools.q121_runtime.carry167_metadata_cold", "worker", name]


def resources(context, *, entry=False):
    result = ORIGINAL_RESOURCES(context, entry=entry)
    result["combined_retained_bytes"] = result["retained_bytes"] + base.retained_allocation((
        ROOT / ".maturin/q121-16-7/attempt-001/carry-capacity-recovery-01",))
    if result["combined_retained_bytes"] > 32 * 1024**2:
        raise ValueError("combined cold capacity retained guard")
    return result


ORIGINAL_RESOURCES = base.resources


def configure():
    controller.ORDER, controller.TESTS, controller.ADMISSION = ORDER, TESTS, ADMISSION
    controller.LIMITS = LIMITS
    controller.configure()
    base.resources = resources


def seal(context):
    if context.lane.exists() or time.time() + 60 >= controller.DEADLINE:
        raise ValueError("fresh unexpired cold lane required")
    source, deps = base.source_inventory(context), base.python_dependencies()
    pins = {**source, **deps["pins"], SIDECAR: q.digest(ROOT / SIDECAR)}
    for path in (OLD / "archive.json", PREP / "result.json", PREP / "manifest.json"):
        pins[str(path.relative_to(ROOT))] = q.digest(path)
    if q.digest(OLD / "archive.json") != MANIFEST_SHA: raise ValueError("original complete Carry manifest drift")
    manifest = json.loads((OLD / "archive.json").read_bytes())
    selected = {k: v for k, v in manifest["chunks"].items() if v["table"] == "meta_task_revisions"}
    if len(selected) != 28 or sum(r["raw_bytes"] for r in selected.values()) != 3133548:
        raise ValueError("exact28original revisions required")
    for row in selected.values():
        path = OLD / "evidence" / row["file"]
        if q.digest(path) != row["compressed_sha256"]: raise ValueError("original revision bytes drift")
        pins[str(path.relative_to(ROOT))] = row["compressed_sha256"]
    for path in (Path(context.python).resolve(), ROOT / ".venv/pyvenv.cfg"):
        pins[str(path)] = q.digest(path)
    before = resources(context, entry=True)
    context.lane.mkdir()
    q.save(context.lane / "seal.json", dict(schema="quantbt.q121167.cold_metadata_lane.v1", pins=pins,
        source_pins=source, tests=TESTS, commands={n: context.command(n) for n in ORDER},
        deadline=controller.DEADLINE, limits=LIMITS, all_writers_done=True,
        selected=selected, resources=before, financial_calls_authorized=0,
        classification="HISTORICAL_UNVERIFIED_AND_AUTHORED_STORAGE_SHAPES_NOT_STUDY"))
    return dict(status="SEALED_COLD_METADATA", pins=len(pins), resources=before)


def inspect(context, sealed):
    import gzip
    import pandas as pd
    from quantbt.core.research_audit import ColumnarResearchTableV1, _canonical_bytes
    from quantbt.optimization.meta_selection.persistence import restore_chunk as revision_from_chunk
    from quantbt.optimization.meta_selection.records import CandidateRoleRef, CandidateForwardRecord, OutcomeStatus
    from quantbt.optimization.meta_selection.history import HistorySnapshot, SealedTaskRevision
    from quantbt.optimization.meta_selection.panel import FrozenLabelPanel
    from .wfo163_study_archive import StudyEvidenceArchive, chunk_payload, restore_chunk
    from .carry167_public_projection import public_value, input_tree
    from .carry167_score_supplement import encode, decode
    from .carry167_study_archive import Objects, Limits
    from . import campaign164_store as store
    archive = StudyEvidenceArchive.from_manifest(OLD / "evidence", manifest_path=OLD / "archive.json",
        manifest_sha256=MANIFEST_SHA, maximum_bytes=48 * 1024**2, maximum_raw_bytes=1024**2,
        maximum_packed_bytes=1024**2, maximum_total_raw_bytes=4 * 1024**2)
    pairs = []
    for key in sealed["selected"]:
        chunk = archive.read(key)
        restored = revision_from_chunk(chunk, expected_logical_digest=chunk.logical_digest)
        if len(restored) != 1 or restored[0].verification != "unverified":
            raise ValueError("unverified exact original revision import required")
        pairs.append((restored[0], chunk.to_records()[0]["revision_id"]))
    pairs.sort(key=lambda item: item[0].task.origin)
    revisions, original_ids = tuple(zip(*pairs))
    if len({r.task.origin for r in revisions}) != 28: raise ValueError("original origin census differs")
    output = context.lane / "inspection"
    output.mkdir()
    rows, maxima = [], {}
    started = time.monotonic()

    def case(role, ordinal, payload):
        number = len(rows) + 1
        q.save(output / f"intent-{number:03d}.json", dict(role=role, ordinal=ordinal,
            scope="REPRODUCIBLE_COLD_DERIVATIVE_NOT_FINANCIAL_OUTPUT", raw_body_available=False))
        chunk = ColumnarResearchTableV1.from_records(table_name=role, chunk_id=f"cold:{role}:{ordinal}",
            records=[dict(scope="COLD_STORAGE_NOT_TRAINING_AUTHORITY", ordinal=ordinal, payload=public_value(payload))])
        raw = None
        try:
            raw = encode(chunk_payload(chunk))
            restored = restore_chunk(decode(raw))
            if restored.logical_digest != chunk.logical_digest or encode(decode(raw)) != raw:
                raise ValueError("complete current codec/chunk roundtrip differs")
        except BaseException as error:
            if raw is not None:
                store.write_file(output, f"failure-{number:03d}.json.gz", gzip.compress(raw, mtime=0))
            q.save(output / f"failure-{number:03d}.json", dict(role=role, ordinal=ordinal,
                exception_type=type(error).__module__ + "." + type(error).__qualname__,
                available_raw_body_retained=raw is not None, original_source_reproducer_preserved=True))
            raise
        packed = gzip.compress(raw, mtime=0)
        row = dict(role=role, ordinal=ordinal, raw_bytes=len(raw), gzip_bytes=len(packed),
            raw_sha256=store.digest(raw), logical_digest=chunk.logical_digest)
        rows.append(row)
        if role not in maxima or len(raw) > maxima[role][0]: maxima[role] = (len(raw), packed, row)
        q.save(output / f"case-{len(rows):03d}.json", row)

    def snapshot_shape(items, task):
        values = dict(family_id=task.family.family_id, authorized_corpora=(task.corpus_id,),
            outcome_origins=(task.outcome_origin,), research_exposures=(task.research_exposure,),
            information_as_of=task.data_cutoff, revisions=tuple(items), snapshot_order=None)
        if set(values) != {f.name for f in fields(HistorySnapshot)}:
            raise ValueError("declared snapshot layout changed")
        return dict(kind="quantbt.optimization.meta_selection.history.HistorySnapshot", fields=values)

    synthetic = []
    for fi, revision in enumerate(revisions):
        task, source = revision.task, revision.task.candidates[0]
        candidates = []
        for ci in range(128):
            identity = hashlib.sha256(f"AUTHORED_STORAGE_ONLY:{fi}:{ci}".encode()).hexdigest()
            obs = replace(source.observation, status=OutcomeStatus.UNVERIFIED, verification="unverified",
                output_ref="authored-storage-" + identity, input_signature="authored-storage-is-" + str(fi),
                raw_sharpe=(ci + 1) / 137, sample_std=0.00123456789)
            params = dict(funding_lookback=3 * (ci // 21 + 1), entry_bps=(ci % 21) / 10)
            candidates.append(replace(source, evaluation_id=identity, candidate_id=identity, native_trial_id=ci,
                requested_params=params, effective_params=params, observation=obs, objective=(ci + 1) / 137))
        fake = replace(task, family=replace(task.family, strategy_id="AUTHORED_STORAGE_ONLY_NOT_ALPHA"),
            corpus_id="authored-storage-not-training", run_id="authored-storage-not-study", candidates=tuple(candidates),
            anchor_candidate_evaluation_id=candidates[0].evaluation_id,
            roles=(CandidateRoleRef("native_anchor", "authored-storage", candidates[0].evaluation_id),),
            sampling_provenance=dict(scope="AUTHORED_STORAGE_NOT_SEARCH_OR_FINANCE"))
        base_ids = tuple(c.evaluation_id for c in candidates[:16])
        extras = tuple(c.evaluation_id for c in candidates[-2:])
        panel = FrozenLabelPanel(fake.task_id, base_ids, (base_ids[0], *extras), extras,
            fake.decision_sealed_at, tuple(("anchor" if i == 0 else "storage", key) for i, key in enumerate(base_ids)),
            policy_id="AUTHORED_STORAGE_ONLY_NOT_SELECTION")
        outcomes = tuple(CandidateForwardRecord(fake.task_id, c.evaluation_id, replace(c.observation,
            window_start=fake.forward_start, window_end=fake.forward_end, input_frontier=fake.forward_end,
            input_signature="authored-storage-forward-" + str(fi)), revision.revision_available_at, 3600)
            for c in candidates if c.evaluation_id in panel.members)
        synthetic.append(SealedTaskRevision(fake, panel, outcomes, revision.revision_available_at,
            verification="unverified"))
    prefix_sizes = []
    for fi, revision in enumerate(revisions):
        cutoff = revision.task.data_cutoff
        indices = [i for i, r in enumerate(revisions[:fi]) if r.revision_available_at <= cutoff
            and all(o.label_available_at <= cutoff for o in r.outcomes)]
        prefix_sizes.append(len(indices))
        for role, source in (("historical", revisions), ("authored128x18", synthetic)):
            shape = snapshot_shape([source[i] for i in indices], source[fi].task)
            identity = hashlib.sha256(f"UNVERIFIED_STORAGE_SHAPE:{role}:{fi}".encode()).hexdigest()
            case(role + "_live_snapshot", fi, dict(snapshot_id=identity, snapshot=shape))
            case(role + "_public_snapshot", fi, dict(ordinal=fi, payload=shape))
        case("original_revision", fi, dict(original_revision_id=original_ids[fi],
            imported_unverified_revision=revision))
    objects = Objects(PREP / "objects", Limits(max_bytes=48 * 1024**2, max_object_bytes=16 * 1024**2))
    calendars = []
    for fi in range(28):
        index = {}
        for role, file in (("train_index", f"is-{fi:02d}-low.json"), ("test_index", f"forward-{fi:02d}-score.json")):
            meta = json.loads((PREP / file).read_bytes())
            times = json.loads(objects.get(meta["binding"]["calendar"]))
            index[role] = pd.to_datetime(times, unit="ns", utc=True)
        if len(index["train_index"]) != 17520: raise ValueError("original730Dcalendar differs")
        calendars.append(dict(fold_id=fi, **index))
    case("current_calendar_layout", 0, input_tree(tuple(calendars)))
    # These are reproducible cold derivatives, not financial output. Preserve
    # all case identities and the complete largest body per publication role.
    for role, (_, packed, row) in maxima.items():
        store.write_file(output, role + ".json.gz", packed)
        if gzip.decompress(store.read_file(output, role + ".json.gz", 16 * 1024**2)) != encode(
                decode(gzip.decompress(packed))): raise ValueError("largest-case byte readback differs")
    result = dict(status="PASS_SCOPED_COLD_METADATA_AND_CALENDAR_CODEC", cases=len(rows),
        original_revisions=28, original_checkpoint_trust="UNVERIFIED_NOT_AUTHORIZED_FOR_FIT",
        historical_prefix_sizes=prefix_sizes, synthetic_candidates_per_origin=128, synthetic_panel_members=18,
        largest_by_role={k: row for k, (_, _, row) in maxima.items()},
        total_case_raw_bytes=sum(r["raw_bytes"] for r in rows), total_case_gzip_bytes=sum(r["gzip_bytes"] for r in rows),
        preserved_largest_derivatives=len(maxima), all_case_identities_retained=True,
        full_financial_output_retention_changed=False, aggregate_meta_blob_decoded=False,
        wall_seconds=time.monotonic() - started, process_peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
        native_accounts=0, optimizer_proposals=0, model_fits=0, actual_work_public_metadata="NOT_YET_QUALIFIED",
        whole_study_admitted=False)
    q.save(output / "result.json", result)
    return result


def worker(context, name):
    from .joint166_full_inputs import isolated_packages
    from .packet_a_source import NoNative, no_runtime_io, IO_DENIALS
    sealed = controller.verify(context)
    out = context.lane / "commands" / name
    entry = json.loads((out / "entry.json").read_bytes())
    owner = json.loads((ROOT / ".maturin/q121-runtime-owner.lock").read_bytes())
    if (name not in {"pure", "inspect"} or (out / "receipt.json").exists()
            or time.time() >= controller.DEADLINE or entry["command"] != context.command(name)
            or entry["python_financial_calls_authorized"] != 0
            or owner != dict(pid=os.getppid(), phase="Q121-controller-native", command=context.command(name))):
        raise ValueError("live admitted cold metadata worker required")
    isolated_packages(ROOT)
    boundary, calls = NoNative(), []
    sys.meta_path.insert(0, boundary)
    def guard(frame, event, arg):
        if event != "call": return
        module = frame.f_globals.get("__name__", "")
        if module.startswith("quantbt.") and (frame.f_code.co_name in {
                "backtest", "simulate", "optimize_params", "execute_window", "run_financial_replay",
                "run_native_financial_orders"} or frame.f_code.co_name == "fit"
                and module.startswith("quantbt.optimization.meta_selection.model")):
            calls.append(module + "." + frame.f_code.co_name)
            raise ValueError("cold metadata cannot execute finance, search or fit")
    sys.setprofile(guard)
    try:
        import numpy
        sys.addaudithook(no_runtime_io)
        if name == "pure":
            from .packet_native.worker import pure
            return pure(context)
        result = inspect(context, sealed)
        print(json.dumps(result, sort_keys=True), flush=True)
        return 0
    finally:
        sys.setprofile(None)
        q.save(context.lane / "commands" / name / "boundary.json",
            dict(native=boundary.denied, execution_calls=calls, io=IO_DENIALS))
        if boundary.denied or calls or IO_DENIALS: raise ValueError("cold metadata boundary violated")


def main():
    configure()
    context, name = Context(), sys.argv[1]
    if name == "seal": value = seal(context)
    elif name == "worker": return worker(context, sys.argv[2])
    elif name == "cleanup": value = base.cleanup(context)
    else: value = base.run(context, name)
    print(json.dumps({k: v for k, v in value.items() if k not in {"pins", "source_pins", "evidence_pins"}}, sort_keys=True), flush=True)
    return int(value["status"].startswith("FAIL"))


if __name__ == "__main__": raise SystemExit(main())
