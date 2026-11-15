"""Bounded request-sharing evidence, never financial or optimizer admission."""
from dataclasses import asdict, replace
import os
from pathlib import Path
import resource
from time import perf_counter

from . import campaign164_store as store

SCHEMA = "quantbt.q121167.full_preparation.v1"
HEADER = 256 * 1024
MIB = 1024**2
EXTREMES = ((3, 0.0), (60, 2.0))
PARAMS = dict(funding_lookback=33, entry_bps=1.2)
CASE_COUNT = 114


def _need(condition, reason):
    store.require(condition, "Carry full preparation: " + reason)


def cases(folds):
    for fold in folds:
        for label, (lookback, threshold) in zip(("low", "high"), EXTREMES):
            yield dict(case=f"is-{fold.fold_id:02d}-{label}", role="is", fold_id=fold.fold_id,
                retention="score", params=dict(funding_lookback=lookback, entry_bps=threshold))
    for fold in folds:
        for retention in ("score", "audit"):
            yield dict(case=f"forward-{fold.fold_id:02d}-{retention}", role="forward",
                fold_id=fold.fold_id, retention=retention, params=dict(PARAMS))
    for retention in ("score", "audit"):
        yield dict(case="continuous-" + retention, role="continuous", fold_id=None,
            retention=retention, params=dict(PARAMS))


def _original_entry(inputs, spec):
    from .wfo163_study import deployment, window
    if spec["role"] == "continuous":
        return deployment("carry", inputs.endpoint, inputs.frame, inputs.folds,
            {fold.fold_id: dict(spec["params"]) for fold in inputs.folds})
    fold = inputs.folds[spec["fold_id"]]
    return window("carry", inputs.endpoint, inputs.frame, dict(spec["params"]),
        fold.train_index if spec["role"] == "is" else fold.test_index, fold)


def _source_bytes(inputs, encode):
    _need(inputs.source_identity == inputs.facts.source_identity, "source/prefix pin differs")
    frame = inputs.frame
    return dict(facts=encode(inputs.facts), frame=encode(dict(
        index_ns=[int(t) for t in frame.index.as_unit("ns").asi8],
        index_name=frame.index.name, timezone=str(frame.index.tz),
        columns=list(frame.columns), dtypes=[str(t) for t in frame.dtypes],
        values=frame.to_numpy().tolist())))


def _footprint(root):
    paths = [root, *root.rglob("*")]
    _need(all(not path.is_symlink() for path in paths), "unsafe custody member")
    return dict(logical_bytes=sum(p.stat().st_size for p in paths if p.is_file()),
        allocated_bytes=sum(p.stat().st_blocks * 512 for p in paths),
        files=sum(p.is_file() for p in paths), directories=sum(p.is_dir() for p in paths))


class _Custody:
    def __init__(self, output, limits):
        from .carry167_study_archive import Objects
        self.root, self.limits, self.metadata_bytes = store.absolute(output), limits, 0
        with store.directory(self.root.parent) as parent:
            os.mkdir(self.root.name, dir_fd=parent)
            os.fsync(parent)
        self.objects = Objects(self.root / "objects", limits)

    def body(self, raw):
        ref = self.objects.put(raw)
        _need(self.objects.get(ref) == raw, "full object roundtrip differs")
        return ref

    def document(self, name, value):
        raw = store.json_bytes(value)
        if len(raw) > HEADER:
            raw = store.json_bytes(dict(schema=SCHEMA + ".lossless_document", object=self.body(raw)))
        _need(len(raw) <= HEADER and self.metadata_bytes + len(raw) <= 8 * MIB,
            "metadata budget; full rows cannot be truncated")
        store.write_file(self.root, name, raw)
        self.metadata_bytes += len(raw)
        _need(store.read_file(self.root, name, HEADER) == raw, "document readback differs")
        return dict(path=name, sha256=store.digest(raw), bytes=len(raw))


def _binding(inputs, window, spec, dependencies, custody, encode):
    def calendar(index):
        return custody.body(encode([int(t) for t in index.as_unit("ns").asi8]))
    children = window.parts or (window,)
    policies = [dict(period=asdict(child.period), params=dict(child.params),
        source_signature=child.source_signature, calendar=calendar(child.index)) for child in children]
    opening = children[0].period.opening_at_ns
    prefix = {key: tuple(row for row in getattr(inputs.facts, key) if row[0] <= opening)
        for key in ("spot", "perpetual", "funding")}
    prefix_raw = encode(prefix)
    return dict(**spec, source_identity=inputs.source_identity,
        market_identity=inputs.market_identity, custody_identity=inputs.custody_identity,
        dependencies=dependencies, source_signature=window.source_signature,
        account_role="continuous_deployment" if window.parts else "independent_diagnostic",
        period=asdict(replace(children[0].period,
            closing_at_ns=children[-1].period.closing_at_ns)), interval_ns=window.interval_ns,
        provider_id=window.provider.provider_id, economics_id=window.provider.economics_id,
        bound_params=dict(window.params),
        calendar=calendar(window.index), policies=policies,
        prefix=dict(sha256=store.digest(prefix_raw), canonical_bytes=len(prefix_raw),
            through_at_ns=opening, rows={key: len(value) for key, value in prefix.items()},
            reconstruction="FULL_FACTS_ROWS_AT_OR_BEFORE_OPENING", facts=dependencies["facts"]),
        strategy_inputs_equivalent="NOT_INFERRED_FROM_REQUEST_EQUALITY")


def _request(request, custody, encode):
    from .carry167_pilot_inputs import request_projection
    raw = encode(request)
    ref = custody.body(raw)
    canonical = dict(sha256=store.digest(raw), canonical_bytes=len(raw))
    return raw, dict(object=ref, canonical_identity=canonical, projection=request_projection(request))


def _inventory(custody, rows):
    objects = custody.objects.refs
    requests = {row["request"]["object"]["sha256"]: row["request"]["object"] for row in rows}
    def counts(refs):
        parts = [part for ref in refs.values() for part in ref["parts"]]
        unique = {(p["shard"], p["encoded_sha256"]): p for p in parts}
        return dict(unique_objects=len(refs), raw_bytes=sum(r["raw_bytes"] for r in refs.values()),
            parts=len(parts), unique_encoded_parts=len(unique),
            encoded_bytes=sum(p["encoded_bytes"] for p in unique.values()),
            hashes=sorted(refs))
    return dict(requests=counts(requests), all_objects=counts(objects),
        preparation_raw_bytes=sum(row["request"]["object"]["raw_bytes"] for row in rows),
        case_record_metadata_bytes=sum(row["case_record"]["bytes"] for row in rows),
        conservative_encoded_debit=custody.objects.used, metadata_bytes=custody.metadata_bytes)


def prepare(load_inputs, output, *, preparation_entry, validate_inputs, limits=None,
            max_seconds=900, clock=perf_counter, previous_root=None, previous_proof_sha256=None,
            previous_prefix="original17"):
    """Injected cold entry for authored tests; the actual run supplies original owners.

    load_inputs is called once inside the existing execution guard. Each entry
    returns a window; fresh cases call prepare(retention), never its factory.
    previous_root permits only the registered original17 or completion110 prefix.
    """
    from .carry167_pilot_worker import _zero_account
    from .carry167_study_archive import Limits
    limits = (Limits(max_bytes=48 * MIB, max_object_bytes=16 * MIB,
        max_records=CASE_COUNT, max_accounts=1) if limits is None else limits).validate()
    _need(limits.max_bytes <= 48 * MIB and limits.max_object_bytes <= 16 * MIB
        and limits.max_records <= 128 and limits.max_accounts == 1, "explicit finite cold-store capacities")
    _need(type(max_seconds) in (int, float) and 0 < max_seconds <= 900, "finite preparation time cap")
    _need(previous_root is not None or previous_proof_sha256 is None, "proof without an explicit previous root")
    _need(type(previous_prefix) is str and previous_prefix in {"original17", "completion110"}
        and (previous_root is not None or previous_prefix == "original17"), "registered recovery prefix required")

    def action():
        from quantbt.contracts._shared import canonical_json
        encode = lambda value: canonical_json(value).encode("utf-8")
        started, rows, pairs, fresh, reused = clock(), [], {}, 0, 0
        lineage = dict(preparation_02=0, preparation_03=0, current=0)
        custody = _Custody(output, limits)
        custody.document("intent.json", dict(schema=SCHEMA, limits=asdict(limits),
            max_seconds=max_seconds, account_capacity=0, automatic_retry=False))
        def check():
            _need(clock() - started < max_seconds, "preparation time budget exhausted")
            _need(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024 <= 1024 * MIB,
                "preparation RSS budget exhausted")
            _need(_footprint(custody.root)["allocated_bytes"] <= 63 * MIB,
                "retained allocation budget exhausted")
        try:
            inputs = load_inputs()
            folds = tuple(validate_inputs(inputs))
            identities = (inputs.market_identity, inputs.custody_identity, inputs.source_identity)
            _need(len(folds) == 28 and tuple(f.fold_id for f in folds) == tuple(range(28)),
                "exact 28-fold case roster required")
            sources = _source_bytes(inputs, encode)
            dependencies = {key: custody.body(raw) for key, raw in sources.items()}
            custody.document("dependencies.json", dict(**dependencies, source_identity=inputs.source_identity,
                market_identity=inputs.market_identity, custody_identity=inputs.custody_identity))
            recovery = None
            if previous_root is not None:
                from .carry167_preparation_recovery import PrefixRecovery, registration
                recovery = PrefixRecovery(previous_root, custody=custody, dependencies=dependencies,
                    sources=sources, inputs=inputs, encode=encode,
                    proof_sha256=registration(previous_prefix)[4] if previous_proof_sha256 is None else previous_proof_sha256,
                    prefix_kind=previous_prefix)
            for spec in cases(folds):
                check()
                _need(len(rows) < limits.max_records, "case record row limit; no truncation")
                before = clock()
                window = preparation_entry(inputs, store.json_object(store.json_bytes(spec)))
                binding = _binding(inputs, window, spec, dependencies, custody, encode)
                restored = None if recovery is None else recovery.reuse(spec, binding)
                if restored is None:
                    execution = window.prepare(spec["retention"])
                    raw, request = _request(execution.request, custody, encode)
                    del execution
                else:
                    raw, request, provenance = restored
                row = dict(binding=binding, request=request, seconds=clock() - before,
                    binding_sha256=store.digest(encode(binding)),
                    preparation_origin="FRESH" if restored is None else "REUSED_VERIFIED_PREFIX")
                if restored is not None: row["previous"] = provenance
                # The whole original case survives an invariance failure.
                row["case_record"] = custody.document(spec["case"] + ".json", row)
                rows.append(row)
                if restored is None:
                    fresh += 1
                    lineage["current"] += 1
                else:
                    reused += 1
                    lineage["preparation_02" if previous_prefix == "original17" else provenance["original_lineage"]] += 1
                if spec["role"] == "is":
                    first = pairs.pop(spec["fold_id"], None)
                    if first is None:
                        pairs[spec["fold_id"]] = request
                    else:
                        _need(custody.objects.get(first["object"]) == raw
                            and first["canonical_identity"] == request["canonical_identity"]
                            and first["projection"]["request_contract"] == request["projection"]["request_contract"],
                            "IS extreme request byte/typed invariance failed")
                del window, raw, restored
            _need(len(rows) == CASE_COUNT and not pairs, "complete 114 preparations required")
            _need(_source_bytes(inputs, encode) == sources, "full frame/facts/source prefix drift")
            _need((inputs.market_identity, inputs.custody_identity, inputs.source_identity) == identities,
                "market/custody/source identity drift")
            read_started = clock()
            for ref in tuple(custody.objects.refs.values()):
                custody.objects.get(ref)
            for row in rows:
                ref = row["case_record"]
                _need(store.digest(store.read_file(custody.root, ref["path"], HEADER)) == ref["sha256"],
                    "durable case record changed")
            readback_seconds = clock() - read_started
            check()
            recovered = None if recovery is None else recovery.complete()
            _need(sum(lineage.values()) == CASE_COUNT, "full original lineage census required")
            manifest = custody.document("manifest.json", dict(schema=SCHEMA, dependencies=dependencies,
                cases=rows, recovery=recovered, fresh_preparations=fresh, reused_preparations=reused,
                original_lineage=lineage))
            inventory = _inventory(custody, rows)
            storage = _footprint(custody.root)
            result = dict(schema=SCHEMA, status="PASS_CURRENT_CARRY_REQUEST_SHARING_ZERO_ACCOUNTS",
                preparations=len(rows), IS_preparations=56, forward_preparations=56,
                continuous_preparations=2, is_equal_pairs=28, manifest=manifest,
                fresh_preparations=fresh, reused_preparations=reused, recovery=recovered,
                original_lineage=lineage,
                source_identity=inputs.source_identity, dependencies=dependencies,
                inventory=inventory, storage=storage,
                storage_scope="COMPLETE_CUSTODY_BEFORE_RESULT_JSON", readback_seconds=readback_seconds,
                peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
                seconds=clock() - started, financial_invocations=0, optimizer_proposals=0,
                account_capacity=0, full_study_admitted=False, whole_study_bound=False,
                scope="PREPARATION_QUANTITIES_NOT_FINANCIAL_WORK_ETA_OR_SPEEDUP")
            check()
            custody.document("result.json", result)
            return result
        except BaseException as error:
            try:
                custody.document("failure.json", dict(schema=SCHEMA, status="FAIL_RETAINED_NO_RETRY",
                    error_type=type(error).__module__ + "." + type(error).__qualname__, reason=str(error),
                    complete_case_records=len(rows), seconds=clock() - started,
                    fresh_preparations=fresh, reused_preparations=reused,
                    original_lineage=lineage,
                    financial_invocations=0, optimizer_proposals=0, inventory=_inventory(custody, rows)))
            except BaseException as auxiliary:
                error.add_note("Carry preparation failure receipt: " + type(auxiliary).__name__)
            raise
    return _zero_account(action)


def run(context):
    from .carry167_coordinator_bindings import actual_inputs
    from .carry167_coordinator import validate
    from .carry167_preparation_recovery import COMPLETION_PROOF_SHA256
    entry = store.json_object(store.read_file(Path(context.lane) / "commands/prepare", "entry.json", HEADER))
    prepare(actual_inputs, Path(context.lane) / "preparation",
        preparation_entry=_original_entry, validate_inputs=validate, max_seconds=entry["timeout"],
        previous_root=Path(context.lane).parent / "carry-full-preparation-03/preparation",
        previous_proof_sha256=COMPLETION_PROOF_SHA256, previous_prefix="completion110")
    return 0
