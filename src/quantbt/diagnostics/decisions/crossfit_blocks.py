"""Chronological cross-fit across a frozen outer-block roster."""

from bisect import bisect_right
from collections import defaultdict
from itertools import groupby
from math import fsum

from quantbt.mode5.diagnostics.identity import canonical
from quantbt.mode5.dossier.records import Record

from ..apf.contracts import integer, number, text
from ..apf.errors import EvidenceError, ResourceLimit
from .crossfit import EVIDENCE, _evaluate, _facts, _fields, _train


EVIDENCE_V2 = "quantbt.ri.crossfit_evidence.v2"
_PLAN = {"schema", "bank", "ledger", "partition", "metric", "economics", "candidates", "origins",
         "blocks", "embargo_ns", "min_train", "min_state", "unknown_policy"}
_ORIGIN = {"id", "start_ns", "end_ns", "market_block"}
_BLOCK = {"id", "fit_cutoff_ns", "evaluation_ids"}
_ECONOMICS = {"contract_id", "currency", "opening_capital", "horizon_ns"}
_MAX_REFIT_CELLS = 2_097_152
_MIN_TRAINING_ROW_BYTES = len(canonical({"origin_id": "", "status": ""}))


def _plan(plan, plan_witness, evidence_witness, maximum_rows):
    _fields(plan, _PLAN)
    if plan["metric"] != "net_simple_mean.v1" or plan["unknown_policy"] not in ("ABSTAIN", "STATIC_BASELINE"):
        raise EvidenceError("registered additive outcome and explicit unknown-state fallback required")
    for name in ("bank", "ledger", "partition"):
        text(plan[name], name)
    economics = plan["economics"]
    _fields(economics, _ECONOMICS)
    text(economics["contract_id"], "economics identity")
    text(economics["currency"], "common capital currency")
    if number(economics["opening_capital"], "common opening capital") <= 0:
        raise EvidenceError("positive common opening capital required")
    horizon = integer(economics["horizon_ns"], "common outcome horizon", minimum=1)
    integer(plan["embargo_ns"], "embargo", minimum=0)
    integer(plan["min_train"], "minimum training origins", minimum=1)
    integer(plan["min_state"], "minimum training origins per state", minimum=1)
    if plan_witness.ready_ns > evidence_witness.start_ns:
        raise EvidenceError("cross-fit plan must be frozen before the chronological observation window")

    bank, origins, blocks = (plan[k] for k in ("candidates", "origins", "blocks"))
    if type(bank) is not list or len(bank) < 2 or len(bank) != len({text(c, "candidate") for c in bank}):
        raise EvidenceError("distinct ordered common bank required")
    if type(origins) is not list or not origins or len(bank) * len(origins) > maximum_rows:
        raise ResourceLimit("cross-fit rectangular row budget exceeded")
    ordered = {}
    last_end = evidence_witness.start_ns
    for origin in origins:
        _fields(origin, _ORIGIN)
        key = text(origin["id"], "registered origin")
        start, stop = (integer(origin[k]) for k in ("start_ns", "end_ns"))
        text(origin["market_block"], "registered market block")
        if key in ordered or not last_end <= start < stop <= evidence_witness.end_ns or stop - start != horizon:
            raise EvidenceError("origin order, identity or registered common horizon changed")
        ordered[key] = origin
        last_end = stop
    if origins[0]["start_ns"] != evidence_witness.start_ns or last_end != evidence_witness.end_ns:
        raise EvidenceError("cross-fit source must bind the exact horizon")
    chunks = tuple(key for key, _ in groupby(origin["market_block"] for origin in origins))
    if len(chunks) != len(set(chunks)):
        raise EvidenceError("a registered market block must occupy one contiguous span")

    if type(blocks) is not list or not 2 <= len(blocks) <= len(origins):
        raise EvidenceError("at least two registered chronological outer blocks required")
    block_ids = set()
    previous_end = evidence_witness.start_ns
    for block in blocks:
        _fields(block, _BLOCK)
        key = text(block["id"], "outer block")
        cutoff = integer(block["fit_cutoff_ns"], "fit cutoff")
        ids = block["evaluation_ids"]
        if key in block_ids or type(ids) is not list or not ids or not previous_end <= cutoff:
            raise EvidenceError("distinct ordered outer blocks required")
        if any(type(origin) is not str or origin not in ordered for origin in ids):
            raise EvidenceError("outer block refers to an unregistered origin")
        previous_end = cutoff
        for origin in (ordered[key] for key in ids):
            if origin["start_ns"] < previous_end:
                raise EvidenceError("outer evaluation origins must be disjoint and follow their fit cutoff")
            previous_end = origin["end_ns"]
        block_ids.add(key)
    estimated = len(chunks) * len(blocks) * len(origins) * len(bank)
    if estimated > _MAX_REFIT_CELLS:
        raise ResourceLimit("cross-fit market-block refit budget exceeded")
    return chunks


def _observed(evidence, plan_id, plan, witness, cutoff):
    _fields(evidence, {"schema", "plan_id", "economics", "outcomes"})
    groups = evidence["outcomes"]
    if (evidence["schema"] != EVIDENCE_V2 or evidence["plan_id"] != plan_id
            or evidence["economics"] != plan["economics"]):
        raise EvidenceError("outcomes differ from the frozen economics and origin registration")
    if type(groups) is not list or len(groups) != len(plan["origins"]):
        raise EvidenceError("every registered origin needs an explicit outcome roster")
    projected = []
    for origin, group in zip(plan["origins"], groups, strict=True):
        _fields(group, {"origin_id", "state", "state_known_ns", "candidates"})
        state = text(group["state"], "retained state")
        known = group["state_known_ns"]
        if known is not None:
            integer(known, "state availability")
            if known > witness.ready_ns:
                raise EvidenceError("state availability exceeds the sealed source cutoff")
        if state != "UNKNOWN" and known is None:
            raise EvidenceError("observable state requires its original availability")
        visible = known is not None and known <= min(cutoff, origin["start_ns"])
        projected.append(dict(origin, state=state if visible else "UNKNOWN", state_known_ns=known if visible else None))
    data = dict(schema=EVIDENCE, plan_id=plan_id, outcomes=[
        dict(origin_id=row["origin_id"], candidates=row["candidates"]) for row in groups
    ])
    outcomes = _facts(data, plan_id, plan["candidates"], projected, witness, lambda _: cutoff)
    return {row["id"]: row for row in outcomes}


def _fit(outcomes, plan, cutoff, omit=None, *, retain_ledger=True):
    limit = cutoff - plan["embargo_ns"]
    bank = plan["candidates"]
    train, ledger, by_state = [], [], defaultdict(list)
    for row in outcomes.values():
        if row["end_ns"] > cutoff or row["market_block"] == omit:
            continue
        if row["end_ns"] > limit:
            status = "EMBARGOED"
        elif any(value["available_ns"] is None or value["available_ns"] >= cutoff for value in row["candidates"].values()):
            status = "IMMATURE"
        elif any(value["utility"] is None for value in row["candidates"].values()):
            status = "INCOMPLETE_BANK"
        else:
            status = "MATURE_COMMON_BANK"
            train.append(row)
            if row["state"] != "UNKNOWN":
                by_state[row["state"]].append(row)
        if retain_ledger:
            ledger.append(dict(origin_id=row["id"], status=status))
    static = _train(train, bank) if len(train) >= plan["min_train"] else None
    winners = {state: _train(rows, bank) for state, rows in sorted(by_state.items()) if len(rows) >= plan["min_state"]}
    if plan["unknown_policy"] == "STATIC_BASELINE":
        winners["UNKNOWN"] = static
    return static, winners, ledger


def _score(block, outcomes, plan, cutoff):
    ids = block["evaluation_ids"]
    fit_cutoff = block["fit_cutoff_ns"]
    if fit_cutoff > cutoff:
        return dict(block, status="FIT_PENDING", training=[], static_winner=None, state_winners={},
                    evaluation_rows=_evaluate([outcomes[key] for key in ids], None, {}))
    static, winners, ledger = _fit(outcomes, plan, fit_cutoff)
    rows = _evaluate([outcomes[key] for key in ids], static, winners)
    return dict(block, status="FIT_READ", training=ledger, static_winner=static, state_winners=winners,
                evaluation_rows=rows)


def _gaps(rows):
    values = [row["signed_gap"] for row in rows if row["signed_gap"] is not None]
    paired = fsum(values) / len(values) if values else None
    return dict(registered=len(rows), matched=len(values), common_mask_signed_gap=paired,
                full_origin_signed_gap=paired if len(values) == len(rows) else None)


def _deletion(scores, outcomes, plan, omit, *, fit_markets):
    selected = []
    for block in scores:
        eval_rows = [row for row in block["evaluation_rows"] if row["market_block"] != omit]
        if not eval_rows:
            continue
        if omit in fit_markets.get(block["id"], ()):
            # Sensitivity publishes the deletion result, with no per-refit training ledger.
            anchor, winners, _ = _fit(outcomes, plan, block["fit_cutoff_ns"], omit, retain_ledger=False)
            eval_rows = _evaluate([outcomes[row["id"]] for row in eval_rows], anchor, winners)
        selected.extend(eval_rows)
    return dict(omitted_market_block=omit, **_gaps(selected))


def _uncertainty(scores, outcomes, plan, chunks, *, complete, refit):
    assumptions = dict(
        method="PAIRED_DELETE_ONE_REGISTERED_MARKET_BLOCK",
        scope="RESELECT_PAST_COMMON_BANK" if refit else "CONDITIONAL_ON_FROZEN_CHOICES",
        interpretation="SENSITIVITY_RANGE_WITHOUT_COVERAGE_PROBABILITY",
    )
    if not complete or len(chunks) < 3:
        return dict(assumptions, status="UNAVAILABLE", reason="COMPLETE_OUTER_ROSTER_AND_THREE_MARKET_BLOCKS_REQUIRED",
                    range=None, deletions=[])
    # Removing a market with no eligible training rows leaves the full fit intact.
    fit_markets = {
        block["id"]: {outcomes[row["origin_id"]]["market_block"] for row in block["training"]
                      if row["status"] == "MATURE_COMMON_BANK"}
        for block in scores
    } if refit else {}
    deletions = [_deletion(scores, outcomes, plan, omit, fit_markets=fit_markets) for omit in chunks]
    values = [row["full_origin_signed_gap"] for row in deletions]
    defined = all(value is not None for value in values)
    return dict(assumptions, status="OBSERVED" if defined else "UNAVAILABLE",
                reason=None if defined else "INCOMPLETE_DELETION_SUPPORT", deletions=deletions,
                range=[min(values), max(values)] if defined else None)


def compare_crossfit_blocks(plan, evidence, *, plan_ref, evidence_ref, plan_witness, evidence_witness,
                            asof_ns, maximum_rows, maximum_bytes):
    chunks = _plan(plan, plan_witness, evidence_witness, maximum_rows)
    plan_id = Record.of(plan).identity
    outcomes = _observed(evidence, plan_id, plan, evidence_witness, asof_ns)
    # Each fitted block emits one training row per origin ending by its cutoff,
    # including embargoed, immature and incomplete outcomes. Pending fits emit none.
    origin_ends = [origin["end_ns"] for origin in plan["origins"]]
    training_rows = sum(
        bisect_right(origin_ends, block["fit_cutoff_ns"])
        for block in plan["blocks"] if block["fit_cutoff_ns"] <= asof_ns
    )
    if training_rows * _MIN_TRAINING_ROW_BYTES > maximum_bytes:
        raise ResourceLimit("cross-fit report byte budget exceeded")

    scores = [_score(block, outcomes, plan, asof_ns) for block in plan["blocks"]]
    summary = _gaps([row for score in scores for row in score["evaluation_rows"]])
    complete = summary["full_origin_signed_gap"] is not None
    report = Record.of(dict(
        schema="quantbt.ri.crossfit_report.v2", role=evidence_witness.role, plan_id=plan_id,
        plan_ref=plan_ref, evidence_ref=evidence_ref, asof_ns=asof_ns, bank=plan["bank"],
        partition=plan["partition"], ledger=plan["ledger"], economics=plan["economics"],
        tie_break="FROZEN_BANK_ORDER", unknown_policy=plan["unknown_policy"], embargo_ns=plan["embargo_ns"],
        scope="CHRONOLOGICAL_DEVELOPMENT_DIAGNOSTIC", blocks=scores, summary=summary,
        fixed_fit=_uncertainty(scores, outcomes, plan, chunks, complete=complete, refit=False),
        refit=_uncertainty(scores, outcomes, plan, chunks, complete=complete, refit=True),
    ))
    if len(report.payload.encode()) > maximum_bytes:
        raise ResourceLimit("cross-fit report byte budget exceeded")
    return report
