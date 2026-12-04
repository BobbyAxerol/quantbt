"""Retain direct-target reset marks and project them into the frozen panel."""

from math import fsum, isfinite
from statistics import mean

from quantbt.metrics.reporting.flow_units import exact_interval
from quantbt.mode5.dossier.records import Record, require_text

from .regime_catalog import _is_sha256

RESET_PATH = "INDEPENDENT_RESET_ENVIRONMENTS"
RESET_SCHEMA = "quantbt.ri.native_target_reset_paths.v1"
RESET_PROFILE = "DIRECT_TARGET_UNITS_CLOSE_RESET_V1"
_METRICS = ("final_equity", "total_fee", "total_funding", "total_turnover")


def native_reset_output(output):
    """Detach original native compact account columns from a completed request."""
    from _quantbt_native import NativeCompactOutputV1

    if not isinstance(output, NativeCompactOutputV1) or output.output_profile != "compact":
        raise TypeError("original compact native account output required")
    return dict(
        request_id=output.fingerprint, result_id=output.terminal_fingerprint,
        template_id=output.template_fingerprint, workload=output.workload_kind,
        authority=output.account_authority, truncated=output.detail_truncated,
        terminal_bar=output.liquidation_bar if output.liquidated else None,
        equity=output.equity.tolist(), fees=output.fees.tolist(), funding=output.funding.tolist(),
        turnover=output.turnover.tolist(),
        **{name: getattr(output, name) for name in _METRICS},
    )


def reset_returns(opening_equity, marks):
    """Use the canonical no-flow return owner at original account closes."""
    opening_nav = 1.
    for equity in marks:
        if opening_nav <= 0:
            break
        value = exact_interval(opening_equity, opening_nav, equity, ())
        opening_nav = value.unit_nav
        yield value.simple_return


def _numbers(values):
    return all(type(value) in (int, float) and isfinite(value) for value in values)


def _validate_marks(output, request, score, declared, bars, equal):
    if (output["template_id"] != declared["template_id"] or output["workload"] != "target_units_v1"
            or output["authority"] != "rust_linear_close_target_v2"
            or not all(_is_sha256(output[key]) for key in ("request_id", "result_id"))
            or type(output["truncated"]) is not bool
            or (output["terminal_bar"] is not None) != score["liquidated"]):
        raise ValueError("native reset output differs from the registered account profile")
    if (output["request_id"] != request["compact_id"] or output["result_id"] != score["result_id"]
            or not _numbers(score[name] for name in _METRICS)
            or any(not equal(output[name], score[name]) for name in _METRICS)):
        raise ValueError("native reset marks fail original score and compact parity")
    columns = [output[name] for name in ("equity", "fees", "funding", "turnover")]
    if (any(type(column) is not list or not _numbers(column) for column in columns)
            or len({len(column) for column in columns}) != 1 or not 0 < len(columns[0]) <= bars):
        raise ValueError("native reset account columns have incompatible support")
    equity, fees, funding, turnover = columns
    terminal = output["terminal_bar"]
    if terminal is not None:
        if type(terminal) is not int or not 0 <= terminal < len(equity):
            raise ValueError("native reset terminal mark falls outside observed support")
        return equity[:terminal + 1], "TERMINAL_ACCOUNT"
    if output["truncated"] or len(equity) < bars:
        return equity, "TRUNCATED_PATH"
    if (any(value <= 0 for value in equity) or any(value < 0 for value in (*fees, *turnover))
            or not all(equal(actual, expected) for actual, expected in (
                (equity[-1], output["final_equity"]), (fsum(fees), output["total_fee"]),
                (fsum(funding), output["total_funding"]), (fsum(turnover), output["total_turnover"]),
            ))):
        raise ValueError("native reset account marks or booked costs do not reconcile")
    return equity, "COMPLETE"


def project_native_reset(raw, *, admitted, intervals, rows, budget, equal, context):
    """Check producer-bound paths before constructing descriptive cells."""
    declared = raw["registration"]
    capture = raw["capture"]
    members = raw["members"]
    clock = list(intervals.values())
    if (declared["profile"] != RESET_PROFILE or declared["geometry_id"] != admitted["geometry_id"]
            or declared["role"] != admitted["role"]
            or (declared["market_id"], declared["economics_id"]) != (context.market_id, context.economics_id)
            or declared["bank_id"] != admitted["bank_id"] or declared["window"] != admitted["window"]
            or not all(_is_sha256(declared[key]) for key in (
                "market_id", "template_id", "native_artifact_sha256", "crosswalk_registration_id",
            ))
            or capture["schema"] != "quantbt.ri.target_capture_crosswalk.v1"
            or capture["registration_id"] != declared["crosswalk_registration_id"]
            or capture["metric"] != "final_equity"
            or not _numbers((declared["opening_equity"],)) or declared["opening_equity"] <= 0
            or not clock or declared["mark_times_ns"] != [row["end_ns"] for row in clock]):
        raise ValueError("native reset registration differs from the exact fold, clock or bank")
    if (type(members) is not list or len(members) > budget or len(capture["rows"]) > budget
            or len(clock) * len(members) > budget):
        raise ValueError("native reset path census exceeds the evidence budget")

    crosswalk_id = Record.of(capture).identity
    fold_id = declared["fold_id"]
    original = [row for row in capture["rows"] if row["fold_id"] == fold_id]
    expected = {row["effective_candidate_id"]: row for row in original}
    bank = admitted["coverage"]["candidate_ids"]
    if (set(expected) != set(bank) or len(original) != len(expected) or len(expected) != len(members)
            or [member["candidate_id"] for member in members] != bank
            or any(row["scored_bars"] != declared["scored_bars"] for row in expected.values())
            or declared["scored_bars"][1] - declared["scored_bars"][0] != len(clock)):
        raise ValueError("native reset candidates and fold must match the original capture roster")
    observations = {row.evaluation_id: row for row in rows}
    attempts = {row["trial_id"]: row for row in admitted["coverage"]["attempts"]}
    retained, dispositions = [], []
    for member in members:
        candidate = member["candidate_id"]
        planned = expected[candidate]
        trial = attempts.get(planned["trial_id"])
        evaluation = member["evaluation_id"]
        reference = f"target-wfo:{crosswalk_id}:{fold_id}:{planned['native_candidate_id']}"
        if (trial is None or trial["evaluation_id"] != evaluation
                or (trial["candidate_id"] is not None and trial["candidate_id"] != candidate)):
            raise ValueError("native reset path differs from the original trial or effective candidate")
        score, output = planned.get("path_score"), member["output"]
        observation = observations.get(evaluation)
        if observation is not None and observation.source_ref != reference:
            raise ValueError("native reset path differs from the original evaluation source")

        if output is None:
            require_text(member["reason"])
            status, sample_count = "PATH_UNAVAILABLE", 0
        else:
            request = member["request"]
            if (score is None or request["score_id"] != planned["request_fingerprint"] or not _is_sha256(request["score_id"])
                    or (planned["result_fingerprint"] is not None and
                        (score["result_id"], score["final_equity"]) !=
                        (planned["result_fingerprint"], planned["objective"]))
                    or (planned["result_fingerprint"] is None and output["terminal_bar"] is None)):
                raise ValueError("native reset output differs from the captured request or terminal identity")
            equity, status = _validate_marks(output, request, score, declared, len(clock), equal)
            values = list(reset_returns(declared["opening_equity"], equity))
            sample_count = len(values)
            if sample_count != len(equity):
                raise ValueError("native reset path contains account marks after its terminal loss")
            if status == "COMPLETE":
                if trial["eligibility"] != "ELIGIBLE_RETAINED_SCALAR":
                    raise ValueError("complete native reset path requires its eligible original evaluation")
                samples = [dict(interval_id=row["id"], net_simple_return=value)
                           for row, value in zip(clock[:sample_count], values, strict=True)]
                cells = []
                support = {}
                for interval, value in zip(clock, values, strict=True):
                    support.setdefault(interval["state"], []).append((interval["id"], value))
                for state, items in support.items():
                    ids, selected = zip(*items)
                    cells.append(dict(state=state, interval_ids=list(ids), value=mean(selected)))
                retained.append(dict(candidate_id=candidate, evaluation_id=evaluation,
                                     source_ref=reference, samples=samples, cells=cells))
        dispositions.append(dict(
            candidate_id=candidate, evaluation_id=evaluation, native_candidate_id=planned["native_candidate_id"],
            status=status, original_outcome=planned["outcome"], reason=member["reason"],
            original_error=score["error"] if score is not None else None,
            observed_mark_count=sample_count, result_id=output["result_id"] if output is not None else None,
        ))
    provenance = dict(profile=RESET_PROFILE, fold_id=fold_id, registration_id=Record.of(declared).identity,
                      capture_id=crosswalk_id, market_id=declared["market_id"],
                      native_artifact_sha256=declared["native_artifact_sha256"], dispositions=dispositions)
    return retained, provenance
