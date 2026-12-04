"""Retained sample identities and support heatmaps, never return estimators."""
from quantbt.mode5.dossier.records import Record

from .errors import EvidenceError


def _support(intervals, observations):
    return dict(n=observations, intervals=intervals,
        start_ns=min((row[0] for row in intervals), default=None) if intervals is not None else None,
        end_ns=max((row[1] for row in intervals), default=None) if intervals is not None else None)


def sample_coverage(result):
    """Project the whole sealed result, keeping three sample contracts separate."""
    data = result.record.data
    compared = data["comparability"]
    sample_plan = compared["sample_plan"]
    keys = [series["manifest"]["key"] for series in data["series"]]
    indices = {Record.of(key).payload: index for index, key in enumerate(keys)}
    axis = sorted({tuple(interval) for pair in compared["pairs"]
        for field in ("intervals", "eligible_intervals") for interval in pair[field]}
        | {tuple(interval) for interval in sample_plan["joint_intervals"]})
    valid_counts = [[None for _ in keys] for _ in keys]
    eligible_counts = [[None for _ in keys] for _ in keys]
    pairs = []
    for pair in compared["pairs"]:
        try:
            left, right = (indices[Record.of(pair[field]).payload] for field in ("left", "right"))
        except KeyError as error:
            raise EvidenceError("coverage pair must identify retained result runs") from error
        valid_counts[left][right] = valid_counts[right][left] = pair["simple_overlap"]
        eligible_counts[left][right] = eligible_counts[right][left] = pair["eligible_overlap"]
        cell = {field: pair[field] for field in ("left", "right", "status", "role_eligibility",
            "reasons", "warnings", "simple_overlap", "log_overlap", "eligible_overlap")}
        for name, field, count in (("valid", "intervals", "simple_overlap"),
                                   ("eligible", "eligible_intervals", "eligible_overlap")):
            support = _support(pair[field], pair[count])
            members = {tuple(interval) for interval in pair[field]}
            support["mask"] = [interval in members for interval in axis]
            cell[name] = support
        pairs.append(cell)
    analysis = data.get("analysis") or {}
    allocator = analysis.get("allocator") or {}
    fit = allocator.get("fit")
    retained_fit = None
    if fit is not None:
        retained_fit = {field: fit.get(field) for field in ("schema", "status", "snapshot_id",
            "fit_available_at_ns", "interval", "intervals", "run_keys", "train_run_keys",
            "recipe_id", "observations", "selection", "covariance")}
        retained_fit["support"] = _support(fit.get("intervals"), fit.get("observations"))
    recipe = analysis.get("recipe") or {}
    return Record.of(dict(schema="quantbt.apf_sample_coverage.v1", result_id=result.identity,
        result_schema=data["schema"], snapshot_id=data["snapshot_id"], plan_id=data["plan_id"],
        plan=data["plan"], analysis_schema=analysis.get("schema"), recipe_id=analysis.get("recipe_id"),
        evaluation_interval=[recipe.get("evaluation_start_ns"), recipe.get("evaluation_end_ns")],
        evaluation_support=analysis.get("support"),
        interval_convention=data.get("field_manifest", {}).get("interval"),
        series=[dict(run_key=series["manifest"]["key"], clock=series["manifest"]["clock"],
            stage=series["manifest"]["stage"], evidence_role=series["manifest"]["evidence_role"],
            data_role_intervals=series["manifest"].get("data_role_intervals", []))
            for series in data["series"]],
        pairwise=dict(source_schema=compared["schema"], run_keys=keys, interval_axis=axis,
            valid_counts=valid_counts, eligible_counts=eligible_counts, pairs=pairs,
            basis="RETAINED_PAIRWISE_SUPPORT_COUNTS_NOT_COVARIANCE",
            unavailable_cells="SELF_OR_UNRETAINED_PAIR_NOT_ZERO_SUPPORT"),
        joint=dict(basis="RETAINED_DOSSIER_ELIGIBLE_INTERSECTION_NOT_TRAINING_SAMPLE",
            sample_plan=sample_plan,
            support=_support(sample_plan["joint_intervals"], len(sample_plan["joint_intervals"]))),
        training=dict(allocator_status=allocator.get("status", "NOT_REQUESTED"),
            allocator_reason=allocator.get("reason"),
            fit_status=fit.get("status") if fit is not None else "UNAVAILABLE_NOT_RETAINED",
            reason=None if fit is not None else "FIT_NOT_RETAINED_IN_RESULT",
            basis="RETAINED_JOINT_TRAIN_FIT_ONLY_NO_PAIRWISE_COVARIANCE_SUBSTITUTION", fit=retained_fit)))


def plot_coverage(coverage, *, theme="light", figsize=(14, 9)):
    """Render retained valid/eligible counts; missing and self cells stay masked."""
    if not isinstance(coverage, Record) or coverage.data.get("schema") != "quantbt.apf_sample_coverage.v1":
        raise EvidenceError("versioned immutable APF sample coverage required")
    data = coverage.data
    pairwise = data["pairwise"]
    keys = pairwise["run_keys"]
    if not keys:
        raise EvidenceError("retained result runs required for coverage heatmap")
    import numpy as np
    import matplotlib.pyplot as plt
    from matplotlib.colors import LinearSegmentedColormap
    from quantbt.viz.themes import PALETTE
    if theme not in PALETTE:
        raise EvidenceError("theme must be light or dark")
    palette = PALETTE[theme]
    labels = [f"{index + 1}: {key['run_id']}\n{key['revision']}" for index, key in enumerate(keys)]
    with plt.rc_context({"figure.facecolor": palette["bg"], "axes.facecolor": palette["axes_bg"],
        "text.color": palette["text"], "axes.labelcolor": palette["text"],
        "xtick.color": palette["text"], "ytick.color": palette["text"], "axes.edgecolor": palette["border"]}):
        figure, axes = plt.subplots(1, 2, figsize=figsize, layout="constrained")
        for ax, field, title, color in ((axes[0], "valid_counts", "Pairwise Valid Support", "equity"),
                                      (axes[1], "eligible_counts", "Pairwise Eligible Support", "long")):
            counts = pairwise[field]
            matrix = np.ma.masked_invalid(np.array([
                [np.nan if value is None else value for value in row] for row in counts], dtype=float))
            cmap = LinearSegmentedColormap.from_list(field, [palette["axes_bg"], palette[color]])
            cmap.set_bad(palette["grid"])
            maximum = max((value for row in counts for value in row if value is not None), default=0)
            image = ax.imshow(matrix, cmap=cmap, vmin=0, vmax=max(1, maximum), interpolation="nearest")
            ax.set(title=title, xlabel="Retained run / revision", ylabel="Retained run / revision")
            ax.set_xticks(range(len(keys)), labels, rotation=45, ha="right")
            ax.set_yticks(range(len(keys)), labels)
            ax.grid(False)
            for row, values in enumerate(counts):
                for column, value in enumerate(values):
                    ax.text(column, row, "N/A" if value is None else str(value), ha="center", va="center",
                        color=palette["bg"] if value is not None and value > maximum / 2 else palette["text"])
            figure.colorbar(image, ax=ax, label="Retained coincident intervals (N)")
        training = data["training"]
        fit = training["fit"]
        train_n = fit["support"]["n"] if fit is not None else None
        fit_cutoff = fit["fit_available_at_ns"] if fit is not None else None
        evaluation = data["evaluation_support"] or {}
        evaluation_n = evaluation.get("joint_observations", "unavailable")
        figure.suptitle("Pairwise Coverage (Not Covariance)\n"
            f"Dossier joint eligible N={data['joint']['support']['n']} | "
            f"Evaluation joint N={evaluation_n}\n"
            f"Joint train N={train_n if train_n is not None else 'unavailable'} | {training['fit_status']}\n"
            f"Result as-of={data['plan']['asof_ns']} ns | Fit available-at={fit_cutoff} ns")
    return figure
