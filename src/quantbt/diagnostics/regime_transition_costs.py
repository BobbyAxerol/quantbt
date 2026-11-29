"""Compare retained native window costs with a distinct pre-event model."""

from math import fsum

from quantbt.mode5.dossier.records import Record, require_text

from .regime_mechanism_evidence import _clock, _keys, _money


POST_WINDOW_COST_BASIS = "NET_RECOGNIZED_FEE_AND_CARRY"
TRANSITION_COST_MODEL_SCHEMA = "quantbt.ri.native_transition_cost_model.v1"


def _compare_row(event, modeled, followup_ns, witness):
    _keys(modeled, ("transition_id", "starts_ns", "ends_ns", "available_ns", "expected_cost"))
    start, end, available = (_clock(modeled[key]) for key in ("starts_ns", "ends_ns", "available_ns"))
    if (modeled["transition_id"], start, end) != (
        event["transition_id"], event["anchor_ns"], event["anchor_ns"] + followup_ns,
    ):
        raise ValueError("modeled cost row must bind the exact registered transition and post window")
    if not witness.start_ns <= available <= witness.ready_ns or available >= event["confirmation_ns"]:
        raise PermissionError("modeled cost must be known before the transition confirmation")

    expectation = modeled["expected_cost"]
    if expectation is not None:
        _money(expectation)
    result = dict(
        transition_id=event["transition_id"], start_ns=start, end_ns=end,
        model_available_ns=available, modeled_cost=expectation, observed_cost=None,
        observed_fee=None, observed_carry=None, observed_minus_modeled=None, fee_ids=[], carry_ids=[],
    )
    post = event["post"]
    if post is None or post["coverage"] != "COMPLETE" or post["recognized"] is None:
        return dict(result, status="OBSERVED_WINDOW_UNAVAILABLE", observed_disposition=event["disposition"])
    recognized = post["recognized"]
    fee, carry = recognized["fee"], recognized["carry"]
    observed = -fsum((fee, carry))
    result.update(observed_cost=observed, observed_fee=fee, observed_carry=carry,
                  fee_ids=post["fee_ids"], carry_ids=post["carry_ids"])
    if expectation is None:
        return dict(result, status="MODELED_COST_UNAVAILABLE", observed_disposition=event["disposition"])
    difference = observed - expectation
    _money(difference)
    return dict(result, status="MATCHED_COST_COMPONENTS", observed_disposition=event["disposition"],
                observed_minus_modeled=difference)


def compare_transition_cost_model(model, *, witness, registration, transitions, source_ref):
    """Read a preregistered cost comparator over an unchanged observed report."""
    _keys(model, ("schema", "transition_plan_id", "model_id", "currency", "basis", "rows"))
    require_text(model["model_id"])
    if (model["schema"], model["transition_plan_id"], model["currency"], model["basis"]) != (
        TRANSITION_COST_MODEL_SCHEMA, Record.of(registration).identity, transitions["currency"],
        POST_WINDOW_COST_BASIS,
    ):
        raise ValueError("modeled cost must bind the exact registration, currency and recognized cost basis")
    if witness.role != registration["role"] or witness.ready_ns > registration["published_ns"]:
        raise PermissionError("modeled cost source must be authorized before the registered study")
    roster, events = model["rows"], transitions["events"]
    if type(roster) is not list or len(roster) != len(events):
        raise ValueError("modeled cost roster must retain a disposition for every registered transition")
    rows = [
        _compare_row(event, modeled, registration["followup_ns"], witness)
        for event, modeled in zip(events, roster, strict=True)
    ]
    matched = sum(row["status"] == "MATCHED_COST_COMPONENTS" for row in rows)
    return dict(
        schema="quantbt.ri.native_transition_cost_review.v1",
        basis=POST_WINDOW_COST_BASIS, scope="DESCRIPTIVE_MODELED_COST_COMPONENTS",
        currency=model["currency"], model_id=model["model_id"], model_source=source_ref,
        registered=len(rows), matched=matched, rows=rows,
    )
