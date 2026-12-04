"""Development-only response comparisons on one registered origin and feature roster."""

from math import fsum, isfinite
from types import SimpleNamespace

import numpy as np

from quantbt.mode5.diagnostics.identity import digest
from quantbt.mode5.dossier.records import Record, require_text
from quantbt.optimization.meta_selection.numerics import NumericLimits, reference_fit, solution_diagnostics

from ..access import AccessPolicy, DEVELOPMENT_ROLES
from ..apf.inference import paired_indices
from ..regime_catalog import require_regime_catalog_sources
from .response_similarity import NeighborOutputBudget, origin_similarity, validate_similarity


_PLAN = "quantbt.ri.response_study_plan.v1"
_SIMILARITY_PLAN = "quantbt.ri.response_study_plan.v2"
_EVIDENCE = "quantbt.ri.response_study_labels.v1"
_BOOTSTRAP_GATHER_BYTES = 2 * 1024**2
_ARM_FEATURES = {
    "A_NO_CONTEXT": (),
    "B_FULL_SOURCE_FEATURES": ("source",),
    "C_LABELS_ONLY": ("representation",),
    "D_FEATURES_AND_LABELS": ("source", "representation"),
}


def _fields(value, expected, label):
    if type(value) is not dict or set(value) != set(expected.split()):
        raise ValueError(f"unexpected {label} fields")


def _finite(value):
    return type(value) in (float, int) and isfinite(value)


def _unique_names(values, *, minimum=1):
    if type(values) is not list or len(values) < minimum:
        raise ValueError("bounded explicit string identifiers required")
    for value in values:
        require_text(value)
    if len(set(values)) != len(values):
        raise ValueError("distinct registered identifiers required")


def _validate_plan(plan, witness, max_groups):
    with_similarity = type(plan) is dict and plan.get("schema") == _SIMILARITY_PLAN
    _fields(plan, "schema family_id economics_id unit feature_ids representation fit_cutoff_ns fit_ready_ns "
                  "horizon_ns groups min_train min_evaluate ridge_penalty seed draws block_size confidence scenarios"
                  + (" origin_similarity" if with_similarity else ""),
            "response plan")
    integers = ("fit_cutoff_ns", "fit_ready_ns", "horizon_ns", "min_train", "min_evaluate", "seed", "draws", "block_size")
    if (plan["schema"] not in (_PLAN, _SIMILARITY_PLAN) or plan["unit"] != "decimal_return"
            or any(type(plan[key]) is not int for key in integers)
            or not witness.ready_ns < plan["fit_cutoff_ns"] <= plan["fit_ready_ns"]
            or min(plan["horizon_ns"], plan["draws"], plan["block_size"]) <= 0
            or plan["min_train"] < 2 or plan["min_evaluate"] < 2 or plan["seed"] < 0
            or not _finite(plan["ridge_penalty"]) or plan["ridge_penalty"] <= 0
            or not _finite(plan["confidence"]) or not 0 < plan["confidence"] < 1):
        raise ValueError("registered cutoff, horizon, support, uncertainty and loss contract required")
    require_text(plan["family_id"])
    require_text(plan["economics_id"])
    columns = plan["feature_ids"]
    _unique_names(columns, minimum=2)
    if len(columns) > 16:
        raise ValueError("bounded full-source feature roster required")
    representation = plan["representation"]
    _fields(representation, "transform axes labels", "frozen representation")
    _unique_names(representation["axes"], minimum=2)
    _unique_names(representation["labels"])
    if (representation["transform"] != "SIGNED_PAIR_PRODUCT_V1" or len(representation["axes"]) != 2
            or not set(representation["axes"]) <= set(columns) or len(representation["labels"]) > 16):
        raise ValueError("representation must reuse its exact registered full-source features")
    _unique_names(plan["scenarios"])
    if len(plan["scenarios"]) > 8:
        raise ValueError("bounded model-sensitivity scenarios required")

    groups = plan["groups"]
    if type(groups) is not list or not 0 < len(groups) <= max_groups:
        raise ValueError("bounded registered origin groups required")
    ids, last_end, seen_eval = set(), None, False
    for row in groups:
        _fields(row, "group_id role origin_ns cutoff_ns start_ns end_ns", "paired origin")
        require_text(row["group_id"])
        origin, cutoff, start, end = (row[key] for key in ("origin_ns", "cutoff_ns", "start_ns", "end_ns"))
        role = row["role"]
        if (row["group_id"] in ids or any(type(value) is not int for value in (origin,cutoff,start,end))
                or not witness.ready_ns <= cutoff <= origin < start
                or end - start != plan["horizon_ns"] or (last_end is not None and origin < last_end)
                or role not in ("train", "development_evaluation") or (seen_eval and role == "train")
                or (role == "train" and origin >= plan["fit_cutoff_ns"])
                or (role == "development_evaluation" and cutoff < plan["fit_ready_ns"])):
            raise ValueError("non-overlapping, predeclared origin groups with fixed fit chronology required")
        ids.add(row["group_id"])
        last_end = end
        seen_eval = seen_eval or role == "development_evaluation"
    n_train = sum(row["role"] == "train" for row in groups)
    n_evaluate = len(groups) - n_train
    if n_train < plan["min_train"] or n_evaluate < plan["min_evaluate"]:
        raise ValueError("distinct registered development train and evaluation groups required")
    if plan["draws"] * n_evaluate > 2_097_152:
        raise ValueError("response interval work budget exceeded")
    if with_similarity:
        validate_similarity(plan["origin_similarity"], n_train, n_evaluate)
    return groups


def _evidence(data, plan_id, groups):
    _fields(data, "schema plan_id rows scenario_deltas", "response evidence")
    ids = {row["group_id"] for row in groups}
    rows = data["rows"]
    if data["schema"] != _EVIDENCE or data["plan_id"] != plan_id or type(rows) is not list or len(rows) != len(groups):
        raise ValueError("response rows must bind the exact full origin roster")
    by_id = {}
    for row in rows:
        _fields(row, "group_id features feature_ready_ns target candidate_return anchor_return label_ready_ns",
                "retained response row")
        key = row["group_id"]
        if key not in ids or key in by_id:
            raise ValueError("each response group needs one retained disposition")
        by_id[key] = row
    return by_id


def _features(row, plan, cutoff, after_seal):
    values = row["features"]
    if values is None:
        return None, "MISSING_FULL_SOURCE_FEATURES"
    if type(row["feature_ready_ns"]) is not int or row["feature_ready_ns"] > after_seal:
        raise ValueError("explicit registered feature readiness required")
    if row["feature_ready_ns"] > cutoff:
        return None, "FEATURES_UNAVAILABLE_AT_ORIGIN"
    if not isinstance(values, dict) or set(values) != set(plan["feature_ids"]) or any(
            not _finite(value) for value in values.values()):
        raise ValueError("full declared feature inputs required")
    x = tuple(values[key] for key in plan["feature_ids"])
    a, b = (values[key] for key in plan["representation"]["axes"])
    sign = 0.0 if a == 0 or b == 0 else 1.0 if (a > 0) == (b > 0) else -1.0
    return {"source": x, "representation": (sign,)}, None


def _label(row, cutoff, window_end, seal):
    target = row["target"]
    ready = row["label_ready_ns"]
    if target == "NOT_SUPPLIED" and ready is None:
        ready = seal
    if target not in ("OBSERVED", "FAILED", "NOT_SUPPLIED") or type(ready) is not int or not (
            window_end <= ready <= seal):
        raise ValueError("target maturity must follow the exact registered outcome window")
    if ready > cutoff:
        return None, "IMMATURE_TARGET"
    if target == "NOT_SUPPLIED":
        return None, "TARGET_NOT_SUPPLIED"
    if target == "FAILED":
        return None, "FAILED_TARGET"
    candidate, anchor = row["candidate_return"], row["anchor_return"]
    if not _finite(candidate) or not _finite(anchor) or not isfinite(candidate - anchor):
        raise ValueError("finite matched additive target operands required")
    return candidate - anchor, None


def _vector(features, kinds):
    return tuple(value for kind in kinds for value in features[kind])


def _fit(training, plan):
    target = np.asarray([row["label"] for row in training], dtype=np.float64)
    anchor = float(np.mean(target))
    arms = {}
    for arm, kinds in _ARM_FEATURES.items():
        values = np.asarray([_vector(row["features"], kinds) for row in training], dtype=np.float64)
        center = values.mean(axis=0)
        if kinds:
            limits = NumericLimits(max_workspace_bytes=16*1024**2)
            gram, beta_target, beta = reference_fit(values - center, target - anchor,
                                                     np.ones(len(training)), plan["ridge_penalty"], limits)
            solution_diagnostics(gram, beta_target, beta, limits)
        else:
            beta = np.empty(0)
        arms[arm] = dict(kinds=kinds, intercept=anchor, center=center.tolist(), coefficients=beta.tolist(),
                         ids=[row["group_id"] for row in training])
    return arms


def _evaluate(group, row, cutoff, label_seal, plan, models, training, neighbor_budget):
    similarity = plan.get("origin_similarity")
    group_id, origin = group["group_id"], group["origin_ns"]
    if origin > cutoff:
        pending = dict(group_id=group_id, origin_ns=origin, target=None, target_reason="ORIGIN_PENDING_AT_CUTOFF",
                       feature_reason="ORIGIN_PENDING_AT_CUTOFF", predictions={}, paired=False)
        if similarity is not None:
            pending["origin_similarity"] = origin_similarity(
                similarity, None, (), None, pending["feature_reason"], neighbor_budget,
            )
        return pending
    features, issue = _features(row, plan, group["cutoff_ns"], label_seal)
    target, reason = _label(row, cutoff, group["end_ns"], label_seal)
    predictions = {}
    if features is not None:
        for arm, model in models.items():
            values = np.asarray(_vector(features, model["kinds"])) - model["center"]
            predictions[arm] = model["intercept"] + float(np.dot(values, model["coefficients"]))
    if any(not _finite(value) for value in predictions.values()):
        raise ValueError("nonfinite development response estimates")
    result = dict(group_id=group_id, origin_ns=origin, target=target,
                  target_reason=reason, feature_reason=issue, predictions=predictions,
                  paired=target is not None and bool(predictions))
    if similarity is not None:
        source = features["source"] if features is not None else None
        result["origin_similarity"] = origin_similarity(
            similarity, source, training if models else (), target, issue, neighbor_budget,
        )
    return result


def _paired_ranking(predictions, targets, names):
    wins = np.zeros(len(names))
    pairs = 0
    for i, target in enumerate(targets[:-1]):
        signs = np.sign(targets[i + 1:] - target)
        comparable = signs != 0
        predicted = np.sign(predictions[i + 1:][comparable] - predictions[i])
        wins += np.count_nonzero(predicted == signs[comparable, None], axis=0)
        wins += 0.5 * np.count_nonzero(predicted == 0, axis=0)
        pairs += np.count_nonzero(comparable)
    scores = dict(zip(names, (wins / pairs).tolist(), strict=True)) if pairs else {}
    return dict(comparable_pairs=pairs, concordance=scores)


def _comparisons(rows, plan):
    observed = [row for row in rows if row["paired"]]
    n = len(observed)
    names = list(_ARM_FEATURES)
    if not observed:
        return dict(status="INSUFFICIENT", paired_groups=0, mean_squared_error={}, uncertainty=None)
    predictions = np.asarray([[row["predictions"][key] for key in names] for row in observed])
    targets = np.asarray([row["target"] for row in observed])
    errors = (predictions - targets[:, None])**2
    if not np.isfinite(errors).all():
        raise ValueError("nonfinite paired model loss")
    means = errors.mean(axis=0)
    differences = dict(full_source_minus_no_context=float(means[1] - means[0]),
                       labels_minus_full_source=float(means[2] - means[1]),
                       combined_minus_full_source=float(means[3] - means[1]))
    interval = dict(status="INSUFFICIENT", reason="COMPLETE_GROUPED_EVALUATION_SUPPORT_REQUIRED",
                    complete_groups=n, registered_groups=len(rows), block_size=plan["block_size"],
                    whole_blocks=n // plan["block_size"], draws=plan["draws"], seed=plan["seed"])
    if n == len(rows) and n >= plan["min_evaluate"] and interval["whole_blocks"] >= 2:
        family_size = len(differences)
        alpha = (1 - plan["confidence"]) / (2 * family_size)
        if plan["draws"] * alpha < 1:
            return _evaluation_summary(names, n, means, predictions, targets, differences, plan,
                                       interval | dict(reason="MONTE_CARLO_TAIL_RESOLUTION_INSUFFICIENT"))
        recipe = SimpleNamespace(draws=plan["draws"], block_size=plan["block_size"], seed=plan["seed"])
        indices = paired_indices(n,recipe)
        contrasts = np.column_stack((errors[:, 1] - errors[:, 0], errors[:, 2] - errors[:, 1],
                                     errors[:, 3] - errors[:, 1]))
        draw_means = np.empty((len(indices), contrasts.shape[1]), dtype=contrasts.dtype)
        bytes_per_draw = n * contrasts.shape[1] * contrasts.itemsize
        draws_per_batch = max(1, _BOOTSTRAP_GATHER_BYTES // bytes_per_draw)
        for start in range(0, len(indices), draws_per_batch):
            batch = slice(start, start + draws_per_batch)
            draw_means[batch] = contrasts[indices[batch]].mean(axis=1)
        bounds = np.quantile(draw_means, (alpha, 1 - alpha), axis=0)
        interval.update(status="CONDITIONAL_FIXED_FIT", family_confidence=plan["confidence"], reason=None,
                        method="PAIRED_ORDERED_ORIGIN_GROUP_BLOCKS_BONFERRONI",
                        intervals={key: bounds[:, i].tolist() for i, key in enumerate(differences)})
    return _evaluation_summary(names, n, means, predictions, targets, differences, plan, interval)


def _evaluation_summary(names, n, means, predictions, targets, differences, plan, interval):
    return dict(status="DESCRIPTIVE_EVALUATION" if n >= plan["min_evaluate"] else "INSUFFICIENT",
                paired_groups=n, mean_squared_error=dict(zip(names, means.tolist(), strict=True)),
                ranking=_paired_ranking(predictions, targets, names), loss_differences=differences,
                uncertainty=interval)


def _sensitivity(scenarios, deltas, evaluation, evaluation_groups, cutoff, seal):
    if type(deltas) is not dict or set(deltas)!=set(scenarios):
        raise ValueError("scenario register must preserve every declared scope")
    paired = {row["group_id"] for row in evaluation if row["paired"]}
    declared = {row["group_id"]:row["end_ns"] for row in evaluation_groups}
    results, values = {}, []
    for name in scenarios:
        row = deltas[name]
        if row is None:
            results[name] = dict(status="UNAVAILABLE",reason="SCENARIO_EVIDENCE_NOT_SUPPLIED")
            continue
        _fields(row,"ready_ns by_group","scenario outcome")
        clocks, vector = row["ready_ns"],row["by_group"]
        if type(clocks) is not int or clocks > seal:
            raise ValueError("scenario availability requires its own exact retained clock")
        if clocks > cutoff:
            results[name] = dict(status="UNAVAILABLE",reason="SCENARIO_NOT_AVAILABLE_AT_CUTOFF")
            continue
        if type(vector) is not dict or not set(vector) <= set(declared) or any(
                not _finite(v) or clocks < declared[key] for key,v in vector.items()):
            raise ValueError("scenario deltas require complete finite original outcome windows")
        if not paired or not paired <= set(vector):
            results[name] = dict(status="UNAVAILABLE",reason="MATCHED_SCENARIO_GROUPS_REQUIRED")
            continue
        value=fsum(vector[key]/len(paired) for key in declared if key in paired)
        values.append(value)
        results[name]=dict(status="OBSERVED_COMMON_COHORT",mean_net_delta=value,groups=len(paired))
    return dict(scope="TESTED_EXECUTION_ASSUMPTIONS",unit="decimal_return",scenarios=results,
                coverage=len(values),declared=len(scenarios),model_range=[min(values),max(values)] if values else None,
                uncertainty_kind="SCENARIO_SENSITIVITY")


def compare_regime_representations(*, catalog, plan_ref, evidence_ref, access, asof_ns,
                                   max_groups=128,max_report_bytes=4*1024**2):
    if (type(access) is not AccessPolicy or access.purpose!="diagnostic"
            or type(asof_ns) is not int or asof_ns>access.cutoff_ns):
        raise PermissionError("bounded current diagnostic development policy required")
    plan_witness, label_witness = require_regime_catalog_sources(catalog,access,plan_ref,evidence_ref)
    if plan_witness.role != label_witness.role or plan_witness.role not in DEVELOPMENT_ROLES:
        raise PermissionError("registered development sources required")
    if (type(max_groups) is not int or not 1 <= max_groups <= 2048
            or type(max_report_bytes) is not int or max_report_bytes < 1
            or any(source["bytes"] > max_report_bytes for source in catalog.manifest.data["sources"])):
        raise ValueError("response report input budget exceeded")
    plan = catalog.require_ref(plan_ref)
    groups = _validate_plan(plan, plan_witness, max_groups)
    if label_witness.start_ns != groups[0]["origin_ns"] or label_witness.end_ns != groups[-1]["end_ns"]:
        raise ValueError("response witness must bind the exact registered origin and outcome span")
    if asof_ns < plan["fit_ready_ns"]:
        raise PermissionError("current review precedes the declared model readiness")
    data = catalog.require_ref(evidence_ref)
    rows = _evidence(data,Record.of(plan).identity,groups)
    catalog.verify_current()
    training, ledger = [], []
    for group in groups:
        if group["role"] != "train":
            continue
        row=rows[group["group_id"]]
        features, feature_reason=_features(row,plan,group["cutoff_ns"],label_witness.ready_ns)
        target, reason=_label(row,plan["fit_cutoff_ns"],group["end_ns"],label_witness.ready_ns)
        eligible = features is not None and target is not None
        ledger.append(dict(group_id=group["group_id"], admitted=eligible, reason=feature_reason or reason))
        if eligible:
            training.append(dict(group_id=group["group_id"],features=features,label=target))
    models=_fit(training,plan) if len(training)>=plan["min_train"] else {}
    with_similarity = plan["schema"] == _SIMILARITY_PLAN
    neighbor_budget = NeighborOutputBudget(max_report_bytes, training) if with_similarity else None
    evaluation_groups=[group for group in groups if group["role"]=="development_evaluation"]
    evaluation=[_evaluate(group,rows[group["group_id"]],asof_ns,label_witness.ready_ns,plan,models,training,
                          neighbor_budget)
                for group in evaluation_groups]
    compared=_comparisons(evaluation,plan)
    representation=dict(semantic_id=digest({k:v for k,v in plan["representation"].items() if k!="labels"}),
                        aliases=plan["representation"]["labels"],full_source_features=plan["feature_ids"],
                        information_scope="SAME_SUPPLIED_SOURCE_INFORMATION")
    result=Record.of(dict(schema=("quantbt.ri.response_study_report.v2" if with_similarity
                                  else "quantbt.ri.response_study_report.v1"),unit=plan["unit"],
         scope="DEVELOPMENT_ONLY",asof_ns=asof_ns,plan=plan_ref,evidence=evidence_ref,arm_order=list(_ARM_FEATURES),
         family_id=plan["family_id"],economics_id=plan["economics_id"],representation=representation,
         training=ledger,models=models,evaluation=evaluation,comparison=compared,
         model_sensitivity=_sensitivity(plan["scenarios"],data["scenario_deltas"],evaluation,evaluation_groups,
                                        asof_ns,label_witness.ready_ns),
         verdict="DEVELOPMENT_CONTROL_ONLY",financial_executions=0,holdout_looks=0)
         | ({"origin_similarity": dict(contract="TRIANGULAR_EUCLIDEAN_ORIGIN_FEATURES_V1",
                                       feature_ids=plan["feature_ids"], **plan["origin_similarity"])}
            if with_similarity else {}))
    if len(result.payload.encode())>max_report_bytes:
        raise ValueError("response report output budget exceeded")
    return result
