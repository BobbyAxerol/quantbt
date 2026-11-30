"""Review sealed forecasts against separately registered observable outcomes."""

from math import fsum, isclose, log

from quantbt.mode5.dossier.records import Record

from .access import DEVELOPMENT_ROLES
from .apf.contracts import integer, number, text
from .apf.errors import EvidenceError, ResourceLimit
from .contracts import require_diagnostic_access
from .regime_catalog import require_regime_catalog_sources


_PLAN = "quantbt.ri.regime_forecast_plan.v1"
_ROSTER = {"schema", "scope", "axis", "classes", "model", "target", "horizon_ns", "log_floor", "min_paired", "origins"}
_MODEL = {"identity", "fit_cutoff_ns", "ready_ns", "emission_kind"}
_TARGET = {"identity", "kind"}
_BINS = (0.0, 0.25, 0.5, 0.75, 1.0)


def regime_provider_capabilities():
    """Describe the qualified provider lifecycles and observable forecast reader."""
    return Record.of({
        "schema": "quantbt.ri.regime_provider_capabilities.v1",
        "immutable_tape": {"status": "SUPPORTED", "contract": "RegimeAxisTapeV1"},
        "stateful_incremental": {"status": "SUPPORTED", "contract": "RegimeConfirmationSession"},
        "hmm_filter": {"status": "DISABLED_ADAPTER", "decision_emissions": False},
        "observable_forecast": {
            "status": "DEVELOPMENT_REVIEW_ONLY",
            "contract": "ResearchDecisionReport.review_regime_forecast",
        },
    })


def _fields(value, keys, name):
    if type(value) is not dict or value.keys() != keys:
        raise EvidenceError("unexpected " + name + " fields")


def _clock(value, name):
    if type(value) is not list or len(value) != 2:
        raise EvidenceError(name + " requires an exact time and sequence")
    return integer(value[0], name), integer(value[1], "sequence", minimum=0)


def _plan(raw, witness, maximum):
    _fields(raw, _ROSTER, "forecast plan")
    model, target = raw["model"], raw["target"]
    _fields(model, _MODEL, "forecast model")
    _fields(target, _TARGET, "forecast target")
    if raw["schema"] != _PLAN or target["kind"] != "OBSERVABLE_OUTCOME":
        raise EvidenceError("registered observable target required; latent self-labels are ineligible")
    if model["emission_kind"] != "RETAINED_POINT_IN_TIME":
        raise EvidenceError("unsupported forecast emission capability")
    for value in (raw["scope"], raw["axis"], model["identity"], target["identity"]):
        text(value, "forecast plan identity")
    if model["identity"] == target["identity"]:
        raise EvidenceError("forecast model and observation authority must be separate")
    classes, origins = raw["classes"], raw["origins"]
    if (type(classes) is not list or not 2 <= len(classes) <= 32
            or len(set(text(label, "forecast class") for label in classes)) != len(classes) or "UNKNOWN" in classes):
        raise EvidenceError("distinct observable forecast classes required")
    if type(origins) is not list or not 1 <= len(origins) <= maximum:
        raise ResourceLimit("forecast origin row budget exceeded")
    if not 0 < number(raw["log_floor"], "log floor") < .5:
        raise EvidenceError("explicit finite log score floor between zero and one half required")
    if integer(raw["min_paired"], "minimum matched origins", minimum=1) > len(origins):
        raise EvidenceError("forecast support exceeds registered population")
    horizon = integer(raw["horizon_ns"], "forecast horizon", minimum=1)
    fit = integer(model["fit_cutoff_ns"], "fit cutoff")
    ready = integer(model["ready_ns"], "model ready clock")
    if fit > ready:
        raise EvidenceError("model readiness precedes its fit cutoff")
    seen = set()
    previous = None
    for row in origins:
        _fields(row, {"id", "decision", "target_end_ns"}, "forecast origin")
        key = text(row["id"], "origin identity")
        decision = _clock(row["decision"], "decision")
        end = integer(row["target_end_ns"], "forecast target end")
        if (key in seen or (previous is not None and decision <= previous)
                or max(witness.ready_ns, ready) >= decision[0] or end - decision[0] != horizon):
            raise EvidenceError("forecast roster requires fixed past fit, ordered origins and one registered horizon")
        seen.add(key)
        previous = decision
    return classes, origins


def _rows(data, *, schema, plan_id, basis, origins):
    _fields(data, {"schema", "plan_id", "basis", "rows"}, "forecast evidence")
    rows = data["rows"]
    if (data["schema"], data["plan_id"], data["basis"]) != (schema, plan_id, basis):
        raise EvidenceError("forecast and observable outcome sources must bind the exact plan and authority")
    if type(rows) is not list or len(rows) != len(origins):
        raise EvidenceError("every registered origin needs a retained forecast and target disposition")
    return rows


def _probability(values, classes):
    if type(values) is not list or len(values) != len(classes):
        raise EvidenceError("forecast probability vector must match the frozen class order")
    probabilities = [number(value, "class probability") for value in values]
    if any(not 0 <= value <= 1 for value in probabilities) or not isclose(
        fsum(probabilities), 1.0, rel_tol=0, abs_tol=1e-12,
    ):
        raise EvidenceError("forecast class probabilities must sum to one")
    return probabilities


def _loss(probabilities, actual, floor):
    return dict(brier=fsum((value - (i == actual))**2 for i, value in enumerate(probabilities)),
                log_loss=-log(max(probabilities[actual], floor)), log_clipped=probabilities[actual] < floor)


def _observation(origin, forecast, outcome, context):
    _fields(forecast, {"id", "probabilities", "issued", "features_ready", "state", "state_ready"}, "forecast row")
    _fields(outcome, {"id", "class", "available_ns"}, "observable target row")
    if forecast["id"] != origin["id"] or outcome["id"] != origin["id"]:
        raise EvidenceError("forecast and target rows must preserve the frozen origin roster")
    decision = tuple(origin["decision"])
    result = dict(id=origin["id"], decision=decision, target_end_ns=origin["target_end_ns"],
                  forecast_status="ORIGIN_PENDING", persistence_status="ORIGIN_PENDING", target_status="ORIGIN_PENDING",
                  forecast=None, persistence=None, actual=None, loss=None)
    if decision[0] > context["asof_ns"]:
        return result

    classes = context["classes"]
    result["forecast_status"] = "FORECAST_UNAVAILABLE_AT_ORIGIN"
    if forecast["probabilities"] is not None:
        issued, features = (_clock(forecast[name], name) for name in ("issued", "features_ready"))
        if issued[0] > context["forecast_seal"] or features > issued:
            raise EvidenceError("forecast issue clock is inconsistent with source publication or feature readiness")
        if issued < decision and issued[0] >= context["model_ready_ns"]:
            result.update(forecast=_probability(forecast["probabilities"], classes), forecast_status="AVAILABLE")
    elif forecast["issued"] is not None or forecast["features_ready"] is not None:
        raise EvidenceError("missing forecast cannot carry issue or feature clocks")

    state = forecast["state"]
    result["persistence_status"] = "STATE_UNAVAILABLE_AT_ORIGIN"
    if state is not None:
        state_ready = _clock(forecast["state_ready"], "state readiness")
        if state_ready[0] > context["forecast_seal"]:
            raise EvidenceError("state readiness exceeds forecast source publication")
        if state != "UNKNOWN" and state not in classes:
            raise EvidenceError("persistence state must use the registered class namespace")
        if state_ready < decision and state in classes:
            result.update(persistence=[int(label == state) for label in classes], persistence_status="AVAILABLE")
    elif forecast["state_ready"] is not None:
        raise EvidenceError("missing persistence state cannot carry a ready clock")

    available = outcome["available_ns"]
    if available is None and outcome["class"] is None:
        available = context["target_seal"]
    available = integer(available, "target availability")
    if not origin["target_end_ns"] <= available <= context["target_seal"]:
        raise EvidenceError("observable target cannot mature before its exact future horizon")
    if available > context["asof_ns"]:
        result["target_status"] = "TARGET_IMMATURE"
        return result
    if outcome["class"] is None:
        result["target_status"] = "TARGET_MISSING"
        return result
    if outcome["class"] not in classes:
        raise EvidenceError("observable target class differs from the registered namespace")
    result.update(actual=outcome["class"], target_status="OBSERVED")
    if result["forecast"] is not None and result["persistence"] is not None:
        actual = classes.index(outcome["class"])
        result["loss"] = {arm: _loss(result[arm], actual, context["floor"]) for arm in ("forecast", "persistence")}
    return result


def _reliability(rows, classes, arm):
    vectors = [row[arm] for row in rows]
    actuals = [row["actual"] for row in rows]
    result = {}
    for index, label in enumerate(classes):
        # Only one class needs retained probabilities at a time. Keep the
        # origin order and divide each value before summing as before.
        bins = [[], [], [], []]
        positives = [0, 0, 0, 0]
        for vector, actual in zip(vectors, actuals):
            probability = vector[index]
            bucket = min(int(probability * 4), 3)
            bins[bucket].append(probability)
            positives[bucket] += actual == label
        result[label] = [
            dict(lower=_BINS[bucket], upper=_BINS[bucket + 1], count=len(cell),
                 mean_probability=fsum(p / len(cell) for p in cell) if cell else None,
                 observed_frequency=positives[bucket] / len(cell) if cell else None)
            for bucket, cell in enumerate(bins)
        ]
    return result


def _summarize(rows, classes, minimum):
    matched = [row for row in rows if row["loss"] is not None]
    count = len(matched)
    if count < minimum:
        return dict(status="INSUFFICIENT_PAIRED_SUPPORT", paired=count, scores=None, reliability=None)
    scores, reliability = {}, {}
    for arm in ("forecast", "persistence"):
        scores[arm] = {key: fsum(row["loss"][arm][key] / count for row in matched)
                       for key in ("brier", "log_loss")}
        scores[arm]["log_clipped"] = sum(row["loss"][arm]["log_clipped"] for row in matched)
        reliability[arm] = _reliability(matched, classes, arm)
    return dict(status="MATCHED_DEVELOPMENT_FORECAST_SCORES", paired=count, scores=scores, reliability=reliability)


def review_regime_forecast(*, catalog, plan_ref, forecast_ref, target_ref, access, asof_ns,
                           max_origins=512, max_bytes=4 * 1024**2):
    """Score an exact read-only forecast roster on the admitted observable class population."""
    require_diagnostic_access(access)
    integer(asof_ns, "forecast review cutoff")
    integer(max_origins, "forecast row budget", minimum=1)
    integer(max_bytes, "forecast byte budget", minimum=1)
    if asof_ns > access.cutoff_ns:
        raise PermissionError("forecast review cutoff exceeds the current grant")
    refs = plan_ref, forecast_ref, target_ref
    plan_witness, forecast_witness, target_witness = require_regime_catalog_sources(catalog, access, *refs)
    if (plan_witness.role not in DEVELOPMENT_ROLES
            or len({w.role for w in (plan_witness, forecast_witness, target_witness)}) != 1
            or asof_ns < plan_witness.ready_ns):
        raise PermissionError("a ready plan and exact same-role development sources are required")
    if sum(row["bytes"] for row in catalog.manifest.data["sources"]) > max_bytes:
        raise ResourceLimit("forecast catalog byte budget exceeded")

    catalog.verify_current()
    plan = catalog.require_ref(plan_ref)
    classes, origins = _plan(plan, plan_witness, max_origins)
    if (forecast_witness.start_ns, forecast_witness.end_ns) != (
        origins[0]["decision"][0], origins[-1]["decision"][0],
    ) or (target_witness.start_ns, target_witness.end_ns) != (origins[0]["target_end_ns"], origins[-1]["target_end_ns"]):
        raise EvidenceError("forecast and target archives must bind the exact registered spans")
    plan_id = Record.of(plan).identity
    forecast_rows = _rows(catalog.require_ref(forecast_ref), schema="quantbt.ri.forecast_rows.v1",
                          plan_id=plan_id, basis=plan["model"]["identity"], origins=origins)
    target_rows = _rows(catalog.require_ref(target_ref), schema="quantbt.ri.forecast_targets.v1",
                        plan_id=plan_id, basis=plan["target"]["identity"], origins=origins)
    context = dict(asof_ns=asof_ns, classes=classes, floor=plan["log_floor"], model_ready_ns=plan["model"]["ready_ns"],
                   forecast_seal=forecast_witness.ready_ns, target_seal=target_witness.ready_ns)
    rows = [_observation(origin, forecast, target, context)
            for origin, forecast, target in zip(origins, forecast_rows, target_rows, strict=True)]
    report = Record.of(dict(schema="quantbt.ri.forecast_review.v1", plan_id=plan_id, plan=plan_ref,
        forecast_source=forecast_ref, target_source=target_ref, asof_ns=asof_ns, role=target_witness.role,
        scope="OBSERVABLE_DEVELOPMENT_FORECAST_ONLY", classes=classes, log_floor=plan["log_floor"],
        registered=len(origins), rows=rows, comparison=_summarize(rows, classes, plan["min_paired"]),
        financial_executions=0, holdout_looks=0))
    if len(report.payload.encode()) > max_bytes:
        raise ResourceLimit("forecast report byte budget exceeded")
    return report
