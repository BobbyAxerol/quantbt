"""Read two independent state axes on one authorized completed-account opening grid."""

from collections import Counter
from dataclasses import replace

from quantbt.mode5.diagnostics.access import AccessPolicy
from quantbt.mode5.diagnostics.identity import digest
from quantbt.mode5.dossier.records import Record

from .apf.contracts import integer
from .apf.errors import EvidenceError, ResourceLimit
from .quick_context import align_start_asof
from .quick_preflight import qualify_quick_snapshot
from .regime_axis import RegimeAxisTapeV1


def _reviewed_intervals(points, context, access):
    revisions = {}
    for row in sorted(context.observations, key=lambda observation: observation.delivery_key):
        if row.available_ns <= access.cutoff_ns:
            revisions[(row.start_ns, row.end_ns)] = row
    spans = sorted(revisions)
    if any(left[1] > right[0] for left, right in zip(spans, spans[1:])):
        raise EvidenceError("reviewed calendar intervals must be exclusive")
    intervals = iter(spans)
    span = next(intervals, None)
    witnessed, assignments = {}, []
    for opening, closing in zip(points, points[1:]):
        time = opening["time_ns"]
        while span is not None and span[1] <= time:
            span = next(intervals, None)
        ref, label, reason = None, "UNKNOWN", "NO_REVIEWED_INTERVAL"
        if span is not None and span[0] <= time < span[1]:
            row = revisions[span]
            publication = context.witness(row)
            if publication.identity not in witnessed:
                for witness in (publication, *row.dependencies):
                    access.require(witness)
                    witnessed[witness.identity] = witness
            ref, label = publication.manifest_id, row.label
            reason = "REVIEWED_STATE_UNKNOWN" if label == "UNKNOWN" else None
        assignments.append(dict(start_ns=time,start_sequence=opening["sequence"],end_ns=closing["time_ns"],
                                label=label,state_ref=ref,reason=reason))
    return assignments, tuple(witnessed.values())


def _axis_rows(points, tape, access):
    if tape.usage == "ASOF_ELIGIBLE":
        values, refs = align_start_asof(points, tape.context, access)
    else:
        values, refs = _reviewed_intervals(points, tape.context, access)
    reasons = {tape.context.witness(row).manifest_id: reason
               for row, reason in zip(tape.context.observations, tape.reasons)} if tape.reasons else {}
    for row in values:
        row["provider_reason"] = reasons.get(row["state_ref"])
    return values, refs


def qualify_regime_axes(service, *, run, plan, access, source_dependencies, axes, path_kind,
                        vintage="AS_KNOWN", min_periods=1):
    if (type(axes) is not tuple or len(axes) != 2
            or any(type(tape) is not RegimeAxisTapeV1 for tape in axes)):
        raise TypeError("two immutable RI axis tapes required")
    left, right = (tape.context for tape in axes)
    if left.scope_id != right.scope_id or left.axis_id == right.axis_id:
        raise EvidenceError("distinct axes must share their registered scope")
    if vintage not in ("AS_KNOWN", "RESTATED") or any(tape.vintage != vintage for tape in axes):
        raise EvidenceError("request must use two tapes from the explicit common vintage class")
    if type(access) is not AccessPolicy or access.purpose != "diagnostic":
        raise PermissionError("joint regime coverage requires diagnostic access")
    integer(min_periods, "minimum joint-cell period count", minimum=1)
    if sum(len(axis.context.observations) for axis in axes) > service.budget.max_rows:
        raise ResourceLimit("combined regime observations exceed evidence row budget")
    qualified, bundle = qualify_quick_snapshot(service, run=run, plan=plan, access=access,
        source_dependencies=source_dependencies, context=left, path_kind=path_kind, outputs=("QUALIFICATION",))
    account = qualified.data
    axes = tuple(tape.prefix(plan.asof_ns) for tape in axes)
    records, cells, timelines, dependencies = [], [], [], set(account["dependency_ids"])
    status = account["account_status"]
    if status == "compute_from_existing":
        points = bundle.record.data["tables"]["economic_path"]
        current = replace(access, cutoff_ns=plan.asof_ns)
        for tape in axes:
            timeline, refs = _axis_rows(points, tape, current)
            timelines.append(timeline)
            dependencies.update(witness.identity for witness in refs)
        counts = Counter()
        for a, b in zip(*timelines, strict=True):
            start, sequence, end = (a[key] for key in ("start_ns","start_sequence","end_ns"))
            state = (a["label"], b["label"])
            counts[state] += 1
            records.append(dict(start_ns=start,start_sequence=sequence,end_ns=end,
                states=[{key: row[key] for key in ("label","state_ref","reason","provider_reason")} for row in (a,b)]))
        for state, samples in sorted(counts.items()):
            coverage = "UNKNOWN_COMPONENT" if "UNKNOWN" in state else "BELOW_MIN_SUPPORT" if samples < min_periods else "SUPPORTED"
            cells.append(dict(labels=state, periods=samples, status=coverage))
    result = Record.of(dict(schema="quantbt.ri.joint_axis_coverage.v1", account_identity=bundle.identity,
        account_qualification_id=qualified.identity, status=status, reason=account["account_reason"],
        scope=left.scope_id, vintage=vintage, min_periods=min_periods, period_basis="ACCOUNT_OPENING_MICROSTEP",
        axes=[dict(axis_id=tape.context.axis_id, tape_id=tape.identity, recipe_id=tape.recipe_id,
                   predecessor_id=tape.predecessor_id, usage=tape.usage,
                   alignment="START_ASOF" if tape.usage == "ASOF_ELIGIBLE" else "REVIEWED_INTERVAL")
              for tape in axes],
        cutoff_ns=plan.asof_ns, dependencies=sorted(dependencies),
        usage_id=digest(dict(access_id=access.identity, cutoff_ns=plan.asof_ns, dependencies=sorted(dependencies))),
        periods=records, cells=cells))
    if len(result.payload.encode()) > service.budget.max_total_bytes:
        raise ResourceLimit("joint regime coverage exceeds evidence byte budget")
    return result
