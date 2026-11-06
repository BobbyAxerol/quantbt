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
    for row in surface_rows(analysis):
        def show(name):
            return f"{row[name]:.8g}" if row[name] is not None else "UNAVAILABLE"
        lines.append(f"| {row['size']:.2%} | {row['comparison']} | {show('mean_return')} | {show('max_drawdown')} | {row['verdict']} |")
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


def plot_analysis(analysis, *, theme, size):
    if analysis is None:
        raise EvidenceError("APF research analysis required")
    import matplotlib.pyplot as plt
    from quantbt.viz.themes import PALETTE
    if theme not in PALETTE:
        raise EvidenceError("theme must be light or dark")
    palette = PALETTE[theme]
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
