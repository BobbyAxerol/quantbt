"""Read a frozen chronological comparison of training-selected candidates."""

from fractions import Fraction
from io import StringIO
from math import fsum

from quantbt.mode5.diagnostics.identity import canonical
from quantbt.mode5.dossier.records import Record

from ..apf.contracts import integer, number, text
from ..apf.errors import EvidenceError, ResourceLimit
from ..contracts import require_diagnostic_access
from ..regime_catalog import require_regime_catalog_sources


PLAN = "quantbt.ri.crossfit_plan.v1"
PLAN_V2 = "quantbt.ri.crossfit_plan.v2"
EVIDENCE = "quantbt.ri.crossfit_evidence.v1"
_PLAN = {"schema", "bank", "ledger", "partition", "metric", "candidates", "origins", "split_ns", "end_ns"}
_ORIGIN = {"id", "start_ns", "end_ns", "state", "state_known_ns"}
_ROW = {"id", "status", "utility", "available_ns", "source"}
_STATUS = {"COMPLETE", "TERMINAL", "FAILED", "MISSING"}


def _fields(row, fields):
    if type(row) is not dict or row.keys() != fields:
        raise EvidenceError("unexpected cross-fit evidence fields")


def _roster(plan, plan_witness, evidence_witness, maximum):
    _fields(plan, _PLAN)
    if plan["schema"] != PLAN or plan["metric"] != "net_simple_mean.v1":
        raise EvidenceError("cross-fit requires the shared additive net-return objective")
    for name in ("bank", "ledger", "partition"):
        text(plan[name], name)
    split, end = integer(plan["split_ns"]), integer(plan["end_ns"])
    if not (plan_witness.ready_ns <= evidence_witness.start_ns < split < end == evidence_witness.end_ns):
        raise EvidenceError("cross-fit plan must be frozen before the chronological observation window")
    bank, rows = plan["candidates"], plan["origins"]
    if type(bank) is not list or len(bank) < 2 or len(bank) != len({text(c, "candidate") for c in bank}):
        raise EvidenceError("distinct ordered common bank required")
    if not isinstance(rows, list) or len(rows) < 2 or len(bank) * len(rows) > maximum:
        raise ResourceLimit("cross-fit rectangular row budget exceeded")
    origin_ids = set()
    previous_end = evidence_witness.start_ns
    for row in rows:
        _fields(row, _ORIGIN)
        identifier = text(row["id"], "origin")
        start, stop, known = (integer(row[k]) for k in ("start_ns", "end_ns", "state_known_ns"))
        text(row["state"], "state")
        if (identifier in origin_ids or not previous_end <= start < stop <= end or known > start
                or start < split < stop):
            raise EvidenceError("origins must be disjoint, previsible and wholly on one side of the split")
        origin_ids.add(identifier)
        previous_end = stop
    return bank, rows


def _facts(source, plan_id, bank, roster, witness, cutoff):
    _fields(source, {"schema", "plan_id", "outcomes"})
    if source["schema"] != EVIDENCE or source["plan_id"] != plan_id:
        raise EvidenceError("outcomes differ from the frozen register")
    outcomes = source["outcomes"]
    if type(outcomes) is not list or len(outcomes) != len(roster):
        raise EvidenceError("every registered origin needs an explicit outcome roster")
    results = []
    for origin, group in zip(roster, outcomes, strict=True):
        _fields(group, {"origin_id", "candidates"})
        if group["origin_id"] != origin["id"] or type(group["candidates"]) is not list or len(group["candidates"]) != len(bank):
            raise EvidenceError("outcome groups must preserve the frozen origin and candidate bank order")
        visible = {}
        for key, row in zip(bank, group["candidates"], strict=True):
            _fields(row, _ROW)
            status = row["status"]
            complete = status in ("COMPLETE", "TERMINAL")
            if (row["id"] != key or status not in _STATUS or complete != (row["utility"] is not None)
                    or not origin["end_ns"] <= integer(row["available_ns"]) <= witness.ready_ns):
                raise EvidenceError("retained outcome identity, status or availability is inconsistent")
            text(row["source"], "outcome source")
            number(row["utility"], "full-horizon net utility", nullable=True)
            visible[key] = row if row["available_ns"] <= cutoff(origin) else dict(
                id=key, status="IMMATURE", utility=None, available_ns=None, source=None)
        results.append(dict(origin, candidates=visible))
    return results


def _train(rows, bank):
    if not rows or any(row["candidates"][c]["utility"] is None for row in rows for c in bank):
        return None

    def utilities(candidate):
        return (row["candidates"][candidate]["utility"] for row in rows)

    try:
        return max(bank, key=lambda candidate: fsum(utilities(candidate)))
    except OverflowError:
        # Compare exact totals for the whole bank and retain its tie order.
        return max(bank, key=lambda candidate: sum(map(Fraction, utilities(candidate))))


def _signed_gap(challenger, anchor):
    try:
        return fsum((challenger, -anchor))
    except OverflowError as error:
        raise EvidenceError("cross-fit signed gap exceeds the finite numeric domain") from error


def _signed_mean(values):
    try:
        return fsum(values) / len(values)
    except OverflowError:
        # The mean of finite gaps is finite even when the intermediate sum is not.
        return float(sum(map(Fraction, values)) / len(values))


def _evaluate(rows, static, by_state):
    values = []
    for row in rows:
        challenger = by_state.get(row["state"])
        options = row["candidates"]
        operands = [options.get(key) for key in (challenger, static)]
        filled = all(r is not None and r["utility"] is not None for r in operands)
        values.append(dict(row, challenger=challenger, anchor=static,
            status="PAIRED" if filled else "UNAVAILABLE",
            terminal_disposition="CANDIDATE_TERMINAL_ANCHOR_SURVIVED"
            if filled and operands[0]["status"] == "TERMINAL" and operands[1]["status"] == "COMPLETE"
            else "SEE_ORIGINAL_OUTCOMES",
            signed_gap=_signed_gap(operands[0]["utility"], operands[1]["utility"]) if filled else None))
    return values


def _bounded_report(data, maximum_bytes):
    with StringIO() as output:
        remaining = maximum_bytes

        def append(fragment):
            nonlocal remaining
            size = len(fragment) if fragment.isascii() else len(fragment.encode("utf-8"))
            if size > remaining:
                raise ResourceLimit("cross-fit report byte budget exceeded")
            remaining -= size
            output.write(fragment)

        append("{")
        for index, (name, value) in enumerate(sorted(data.items())):
            append(("," if index else "") + canonical(name) + ":")
            if isinstance(value, list):
                # Admit retained rows or outer blocks separately.
                append("[")
                for offset, row in enumerate(value):
                    if offset:
                        append(",")
                    append(canonical(row))
                append("]")
            else:
                append(canonical(value))
        append("}")
        payload = output.getvalue()
    return Record(payload)


def compare_crossfit(*, catalog, plan_ref, evidence_ref, access, maximum_rows=65_536, maximum_bytes=8*1024**2,
                     asof_ns=None):
    require_diagnostic_access(access)
    integer(maximum_rows, "cross-fit row cap", minimum=1)
    integer(maximum_bytes, "cross-fit byte cap", minimum=1)
    plan_witness, evidence_witness = require_regime_catalog_sources(catalog, access, plan_ref, evidence_ref)
    if plan_witness.role != evidence_witness.role:
        raise PermissionError("cross-fit source roles differ")
    if sum(row["bytes"] for row in catalog.manifest.data["sources"]) > maximum_bytes:
        raise ResourceLimit("cross-fit byte budget exceeded")
    catalog.verify_current()
    plan = catalog.require_ref(plan_ref)
    if isinstance(plan, dict) and plan.get("schema") == PLAN_V2:
        from .crossfit_blocks import compare_crossfit_blocks

        cutoff = access.cutoff_ns if asof_ns is None else integer(asof_ns, "cross-fit review cutoff")
        if not plan_witness.ready_ns <= cutoff <= access.cutoff_ns:
            raise PermissionError("cross-fit review cutoff must follow the registered plan and fit inside the grant")
        return compare_crossfit_blocks(plan, catalog.require_ref(evidence_ref),
            plan_ref=plan_ref, evidence_ref=evidence_ref, plan_witness=plan_witness,
            evidence_witness=evidence_witness, asof_ns=cutoff, maximum_rows=maximum_rows, maximum_bytes=maximum_bytes)
    if asof_ns is not None:
        raise EvidenceError("an explicit review cutoff requires the multi-block cross-fit contract")
    bank, roster = _roster(plan, plan_witness, evidence_witness, maximum_rows)
    plan_id = Record.of(plan).identity
    split = plan["split_ns"]
    outcomes = _facts(catalog.require_ref(evidence_ref), plan_id, bank, roster, evidence_witness,
                      lambda row: split - 1 if row["end_ns"] <= split else access.cutoff_ns)
    train = [row for row in outcomes if row["end_ns"] <= split]
    evaluation = [row for row in outcomes if row["start_ns"] >= split]
    states = sorted({row["state"] for row in evaluation})
    static = _train(train, bank)
    winners = {state: _train([row for row in train if row["state"] == state], bank)
               if state != "UNKNOWN" else None for state in states}
    rows = _evaluate(evaluation, static, winners)
    comparable = [row["signed_gap"] for row in rows if row["signed_gap"] is not None]
    complete = bool(rows) and len(comparable) == len(rows)
    paired_mean = _signed_mean(comparable) if comparable else None
    report = dict(schema="quantbt.ri.crossfit_report.v1", plan_id=plan_id, plan_ref=plan_ref, evidence_ref=evidence_ref,
        bank=plan["bank"], partition=plan["partition"], ledger=plan["ledger"], role=evidence_witness.role,
        training_cutoff_ns=split-1, training_rows=train, tie_break="FROZEN_BANK_ORDER",
        static_winner=static, state_winners=winners, evaluation_rows=rows,
        scope="FROZEN_CHRONOLOGICAL_DEVELOPMENT_ESTIMATE", status="COMPLETE" if complete else "PARTIAL",
        full_origin_signed_gap=paired_mean if complete else None,
        common_mask_signed_gap=paired_mean,
        common_mask_claim="DESCRIPTIVE_PAIRED_SUBSET", evaluation_origins=len(rows), matched_origins=len(comparable))
    return _bounded_report(report, maximum_bytes)
