"""Render canonical research fields without a second financial calculator."""
from html import escape
import io

from .errors import EvidenceError


def surface_rows(analysis):
    if analysis is None:
        raise EvidenceError("APF research recipe/result required")
    rows = []
    for cell in analysis["contribution"]["surface"]:
        for comparison,data in cell.get("contrasts",{}).items():
            rows.append(dict(size=cell["size"],comparison=comparison,status=cell["status"],
                verdict=data["verdict"]["status"],**data["deltas"],
                primary_lower=(data["intervals"].get("intervals") or {}).get("mean_return",[None,None])[0],
                primary_upper=(data["intervals"].get("intervals") or {}).get("mean_return",[None,None])[1]))
    return rows


def markdown_analysis(analysis):
    lines = ["## APF Research Dossier","",escape(analysis["status"]),"",
        "| Size | Comparator | Delta Mean / Period | Delta DD | Verdict |",
        "| --- | --- | ---: | ---: | --- |"]
    registration = analysis.get("research_registration")
    if registration is not None:
        lines[4:4] = ["Research registration: " + registration["status"],
            "Chronology: " + registration["chronology_status"],
            "Changed choices: " + (", ".join(registration["changed_components"]) or "none"),
            f"Materiality registered/current: {registration['registered_materiality']} / {registration['current_materiality']}.",
            "Caller-declared access history; not externally authenticated or an independent-OOS certificate.", ""]
        priorities = registration.get("endpoint_weight_review")
        if priorities is not None:
            def weights(value):
                return str(value["weights"]) if value is not None else "UNREGISTERED"
            lines[4:4] = ["Endpoint weights registered/current: " + weights(priorities["registered"])
                + " / " + weights(priorities["current"]) + ".",
                "Endpoint priorities are audit-only, not capital weights, a weighted estimator, CI allocation or canonical verdict.", ""]
    for row in surface_rows(analysis):
        def show(name):
            return f"{row[name]:.8g}" if row[name] is not None else "UNAVAILABLE"
        lines.append(f"| {row['size']:.2%} | {row['comparison']} | {show('mean_return')} | {show('max_drawdown')} | {row['verdict']} |")
    support = analysis["support"]
    lines += ["",f"Support: {support['joint_observations']} aligned observations; {support['temporal_blocks']} time blocks; "
        f"{support['lineages']} declared lineages (not independent experiments).", "",
        "### Dependence And Stress", "",
        "| Reference | Pearson Simple | Pearson Log | Spearman | MI (nats) | Joint Loss Frequency | Tail Co-exceedance |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    def scalar(v):
        return f"{v['value']:.6g}" if v.get("value") is not None else "UNAVAILABLE: "+str(v.get("reason",v.get("status")))
    for p in analysis["dependence"]:
        d = p["diagnostics"]
        if "unconditional" not in d:
            continue
        u = d["unconditional"]
        label = escape(p["reference"]["run_id"]).replace("|","\\|").replace("\n"," ")
        lines.append("| "+" | ".join((label,scalar(u["pearson_simple"]),scalar(u["pearson_log"]),scalar(u["spearman"]),
            scalar(u["mutual_information"]),scalar(d["co_loss"]["frequency"]),scalar(d["finite_quantile_coexceedance"]["probability"])))+" |")
    allocator = analysis["allocator"]
    if "fit" in allocator:
        fit = allocator["fit"]
        lines += ["", "### Frozen Fit And Economic Scope", "",
            f"Fit cutoff: {fit['fit_available_at_ns']} UTC ns; training observations: {fit['observations']}.",
            f"Allocator: {fit['weights']['policy']}; weights: {fit['weights']['weights']}; residual cash: {fit['weights']['cash_weight']}.",
            f"Risk estimator: {fit['covariance']['estimator']}; status: {fit['covariance']['status']}."]
        capital = allocator.get("capital_risk")
        if capital is not None:
            currency = escape(capital["currency"]).replace("|", "\\|").replace("\n", " ").replace("\r", " ")
            lines += ["", "### Fixed-Capital Model Risk", "",
                f"Status: {capital['status']}; fixed opening capital: {capital['capital']} {currency}; interval: {capital['interval_ns']} ns.",
                "Frozen train model, not current-NAV risk, not realized PnL or an execution certificate."]
            if capital["status"] == "VALID":
                lines += [f"Model variance: {capital['variance']:.8g} {currency}^2; volatility: {capital['volatility']:.8g} {currency} per interval.",
                    "", f"| Component | Variance ({currency}^2) | Volatility ({currency}) |",
                    "| --- | ---: | ---: |"]
                for key, var, vol in zip(fit["run_keys"], capital["variance_components"], capital["volatility_components"], strict=True):
                    label = escape(key["run_id"]).replace("|", "\\|").replace("\n", " ").replace("\r", " ")
                    lines.append(f"| {label} | {var:.8g} | {vol:.8g} |")
                lines += ["Signed hedge contributions are retained; their sums reconcile to the model totals."]
            else:
                lines += ["Reason: " + str(capital["reason"])]
    factor = analysis["factor_replication"]
    lines += ["", "Factor/replication status: "+factor["status"]]
    if "oos_r2_train_mean_baseline" in factor:
        lines += ["OOS R2 versus frozen train mean: "+str(factor["oos_r2_train_mean_baseline"]),
            "Signed coefficients: "+str(factor["coefficients"])]
    lines += ["","All grid attempts are retained; none is automatically selected.",
        "Cash dilution is a separate comparator. Return mixtures are not shared-account replay.",
        "Intervals are paired-block frozen-outcome uncertainty, not learning-procedure uncertainty.",
        "Factor intercept and in-sample fit are not alpha-edge certificates.","", "### Required Next Evidence"]
    lines += ["- "+escape(x) for x in analysis["next_inputs"]]
    return "\n".join(lines)


def surface_parquet(analysis):
    try:
        import pyarrow as pa
        import pyarrow.parquet as pq
    except ImportError as error:
        raise EvidenceError("Parquet export requires existing optional pyarrow; JSON remains available") from error
    table = pa.Table.from_pylist(surface_rows(analysis))
    out = io.BytesIO()
    pq.write_table(table,out,compression="zstd")
    return out.getvalue()


def plot_analysis(analysis, *, theme, size, view="contribution"):
    if analysis is None:
        raise EvidenceError("APF research analysis required")
    import matplotlib.pyplot as plt
    from quantbt.viz.themes import PALETTE
    if theme not in PALETTE:
        raise EvidenceError("theme must be light or dark")
    palette = PALETTE[theme]
    if view == "positioning":
        return _positioning(analysis,palette)
    if view != "contribution":
        raise EvidenceError("view must be contribution or positioning")
    cells = [c for c in analysis["contribution"]["surface"] if "pnew" in c]
    if not cells:
        raise EvidenceError("qualified contribution paths required; no empty success figure")
    # A fixed explicit size is selected for display only, never for inference.
    selected = cells[0] if size is None else next((c for c in cells if c["size"]==size),None)
    if selected is None:
        raise EvidenceError("display size must name an evaluated cell")
    with plt.rc_context({"figure.facecolor":palette["bg"],"axes.facecolor":palette["axes_bg"],
        "text.color":palette["text"],"axes.labelcolor":palette["text"],"xtick.color":palette["text"],"ytick.color":palette["text"]}):
        fig,axes = plt.subplots(2,2,figsize=(12,7),layout="constrained")
        colors = {"p0":palette["benchmark"],"pcash":palette["neutral"],"pnew":palette["equity"]}
        for label,style in (("p0","-"),("pcash","--"),("pnew","-")):
            path = selected[label]["path"]
            for ax,field in ((axes[0,0],"unit_nav"),(axes[1,0],"drawdown")):
                ax.plot([r["time_ns"]/86400_000_000_000 for r in path],[r[field] for r in path],
                    label=label,color=colors[label],linestyle=style)
        axes[0,0].set(title=f"Unit NAV | display size {selected['size']:.0%}",ylabel="unit NAV")
        axes[1,0].set(title="Investment Drawdown",ylabel="fraction",xlabel="UTC days since epoch")
        axes[1,0].invert_yaxis()
        axes[0,0].legend(loc="best")
        rows = [r for r in surface_rows(analysis) if r["comparison"]=="new_minus_cash"]
        axes[0,1].plot([r["size"] for r in rows],[r["mean_return"] for r in rows],marker="o",color=palette["long"])
        axes[0,1].axhline(0,color=palette["benchmark"],linewidth=.8)
        axes[0,1].set(title="Mean Net Return Delta vs Cash Control",xlabel="allocation fraction",ylabel="return / period")
        support = analysis["support"]
        axes[1,1].axis("off")
        axes[1,1].text(0,1,f"Observations: {support['joint_observations']}\nTemporal blocks: {support['temporal_blocks']}\n"
            f"Lineages: {support['lineages']}\nReturn screen only\nActual joint replay required",
            va="top",transform=axes[1,1].transAxes,wrap=True)
    return fig


def _positioning(analysis,palette):
    import numpy as np
    import matplotlib.pyplot as plt
    panels = [p for p in analysis["dependence"] if "unconditional" in p["diagnostics"]]
    if not panels:
        raise EvidenceError("qualified paired returns required; no empty positioning figure")
    with plt.rc_context({"figure.facecolor":palette["bg"],"axes.facecolor":palette["axes_bg"],
        "text.color":palette["text"],"axes.labelcolor":palette["text"],"xtick.color":palette["text"],"ytick.color":palette["text"]}):
        fig,axes = plt.subplots(2,2,figsize=(12,7),layout="constrained")
        for j,p in enumerate(panels):
            d = p["diagnostics"]
            label = p["reference"]["run_id"]
            u = d["unconditional"]
            for ax,m in ((axes[0,0],u["pearson_simple"]),(axes[0,1],u["mutual_information"]),
                         (axes[1,1],d["finite_quantile_coexceedance"]["probability"])):
                if m["value"] is None:
                    ax.text(j,0,"UNAVAILABLE",rotation=90,va="bottom",fontsize=8)
                else:
                    ax.bar(j,m["value"],color=palette["equity"])
            rolling = d["rolling"]
            if rolling.get("windows"):
                windows = rolling["windows"]
                times = [d["intervals"][w["stop"]-1][1]/86400_000_000_000 for w in windows]
                values = [w["pearson_simple"]["value"] for w in windows]
                axes[1,0].plot(times,[v if v is not None else np.nan for v in values],label=label)
        labels = [p["reference"]["run_id"] for p in panels]
        for ax in (axes[0,0],axes[0,1],axes[1,1]):
            ax.set_xticks(range(len(labels)),labels)
        axes[0,0].set(title="Signed Pearson Simple",ylabel="correlation",ylim=(-1.05,1.05))
        axes[0,1].set(title="Mutual Information",ylabel="nats (unsigned)")
        axes[1,0].set(title="Registered Rolling Correlation",xlabel="UTC days since epoch",ylabel="correlation",ylim=(-1.05,1.05))
        axes[1,1].set(title="Finite-Quantile Tail Co-exceedance",ylabel="conditional probability",ylim=(0,1.05))
        handles,_ = axes[1,0].get_legend_handles_labels()
        if handles:
            axes[1,0].legend(loc="best")
    return fig
