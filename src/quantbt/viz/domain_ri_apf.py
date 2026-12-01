"""Headless projection of retained, state-conditioned APF dependence."""

from itertools import combinations

import numpy as np

from quantbt.diagnostics.apf.errors import EvidenceError, ResourceLimit
from quantbt.mode5.dossier.records import Record

from .domain_renderer import export_figure


def dependence_view(dossier, state):
    comparison = dossier.data["comparison"]
    states = comparison["log_dependence"]
    if not isinstance(state, str) or state not in states:
        raise EvidenceError("requested APF state has no retained dependence table")
    table = states[state]
    runs = [item["run"] for item in comparison["evidence"]]
    if not 2 <= len(runs) <= 8 or any(
            len(run["run_id"]) > 36 or len(run["revision"]) > 24 for run in runs):
        raise ResourceLimit("dependence figure requires 2–8 runs and bounded run labels")
    if len(state) > 96 or len(comparison["context"]["axis"]) > 96:
        raise ResourceLimit("dependence figure requires bounded state and axis labels")
    count = table["common_log_observations"]
    if type(count) is not int or count < 0:
        raise EvidenceError("nonnegative common log support required")
    keys = set(combinations(range(len(runs)), 2))
    cells = [[dict(value=None, status="SELF_NOT_RETAINED", n=None, reason=None) for _ in runs] for _ in runs]
    for pair in table["pairs"]:
        left, right, metric = pair["left"], pair["right"], pair["pearson"]
        if (type(left) is not int or type(right) is not int or (left, right) not in keys
                or type(metric["n"]) is not int or metric["n"] != count or metric["unit"] != "ratio"):
            raise EvidenceError("retained APF pair IDs or support are inconsistent")
        keys.remove((left, right))
        value = metric["value"]
        if (metric["status"] == "VALID"
                and (type(value) not in (int, float) or not -1 <= value <= 1)
                or metric["status"] != "VALID" and (value is not None or not metric["reason"])):
            raise EvidenceError("retained Pearson value and status are inconsistent")
        cells[left][right] = cells[right][left] = metric
    if keys and table["pairs"]:
        raise EvidenceError("retained APF dependence table has missing pairs")
    for left, right in keys:
        missing = dict(value=None, status="UNAVAILABLE", n=count, reason="PAIR_NOT_RETAINED")
        cells[left][right] = cells[right][left] = missing
    scope = comparison["context"]
    return Record.of(dict(dossier_id=dossier.identity, comparison_id=dossier.data["comparison_id"],
        table_id=Record.of(table).identity, state=state, axis=scope["axis"], vintage=scope["vintage"],
        evaluation=comparison["evaluation"], stage_scope=comparison["normalization_plan"]["allowed_stages"],
        role_scope=comparison["normalization_plan"]["allowed_roles"], log_observations=count,
        log_excluded=table["log_excluded"], runs=runs, cells=cells))


def dependence_figure(dossier, *, state, theme, figsize, export):
    view = dependence_view(dossier, state)
    data = view.data
    if (len(figsize) != 2 or any(type(v) not in (int, float) for v in figsize)
            or not 7 <= figsize[0] <= 20 or not 5 <= figsize[1] <= 16):
        raise ResourceLimit("dependence figure requires width 7–20 and height 5–16 inches")
    from matplotlib import rc_context
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
    from matplotlib.figure import Figure
    from matplotlib.patches import Rectangle

    from .themes import PALETTE

    if theme not in PALETTE:
        raise ValueError("theme must be light or dark")
    palette = PALETTE[theme]
    with rc_context({"figure.facecolor": palette["bg"], "axes.facecolor": palette["axes_bg"],
                     "text.color": palette["text"], "axes.labelcolor": palette["text"],
                     "xtick.color": palette["text"], "ytick.color": palette["text"], "text.usetex": False}):
        figure = Figure(figsize=figsize, layout="constrained")
        FigureCanvasAgg(figure)
        axis = figure.add_subplot()
        cells = data["cells"]
        matrix = np.ma.masked_invalid(np.asarray([[cell["value"] for cell in row] for row in cells], dtype=float))
        cmap = LinearSegmentedColormap.from_list("RI Pearson", [palette["drawdown"], palette["axes_bg"], palette["equity"]])
        cmap.set_bad(palette["grid"])
        image = axis.imshow(matrix, cmap=cmap, norm=TwoSlopeNorm(vmin=-1., vcenter=0., vmax=1.), interpolation="nearest")
        ticks = range(len(data["runs"]))
        labels = [f"{index + 1} {key['run_id']}\n{key['revision']}" for index, key in enumerate(data["runs"])]
        axis.set_xticks(ticks, labels, rotation=40, ha="right", parse_math=False)
        axis.set_yticks(ticks, labels, parse_math=False)
        axis.grid(False)
        for left, row in enumerate(cells):
            for right, cell in enumerate(row):
                value, n = cell["value"], cell["n"]
                if value is None:
                    axis.add_patch(Rectangle((right - .5,left - .5),1,1,facecolor="none",
                        edgecolor=palette["benchmark"], linewidth=0, hatch="//"))
                    label = "Self · N/A" if n is None else f"{cell['status']}\nN={n}"
                else:
                    label = f"{value:.3f}\nN={n}"
                axis.text(right,left,label,ha="center",va="center",fontsize=7,parse_math=False,
                          bbox={"facecolor":palette["axes_bg"],"edgecolor":"none","alpha":.9,"pad":1})
        figure.colorbar(image, ax=axis, ticks=(-1,-.5,0,.5,1), label="Pearson correlation of log returns")
        figure.suptitle(f"{data['state']} · {data['axis']} · {data['vintage']}\n"
                       f"Common logarithmic observations {data['log_observations']} · excluded {data['log_excluded']}",
                       parse_math=False)
        axis.set_xlabel(f"Evaluation UTC ns {data['evaluation'][0]}–{data['evaluation'][1]}\n"
                        "Eligible roles " + ", ".join(data["role_scope"]), parse_math=False)
        figure.quantbt_dependence = view
        figure.canvas.draw()
        path = export_figure(figure, export)
        figure.quantbt_export_paths = () if path is None else (path,)
    return figure
