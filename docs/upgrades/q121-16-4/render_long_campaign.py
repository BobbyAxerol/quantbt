"""Render only certified daily readback facts; never import or run an engine."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import time


def render(source, output):
    started = time.monotonic()
    raw = source.read_bytes()
    report = json.loads(raw)
    if report["status"] != "PASS_LONG_CAMPAIGN_READBACK" or output.exists():
        raise ValueError("passing cold input and fresh figure output required")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.dates as dates
    from matplotlib.ticker import StrMethodFormatter

    colors = dict(nav="#007f73", cash="#586175", price="#3274ad", funding="#238543",
                  fees="#b43643", interest="#ac6c00", spot="#007f73", perp="#b43643")
    wanted = ("funding", "basis", "financed_carry")
    titles = ("Funding", "Spot / Perpetual Basis", "Financed Carry")
    selected = {r["key"]: r for r in report["cases"]}
    with plt.rc_context({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
                         "axes.titleweight": "bold", "axes.labelcolor": "#323944",
                         "figure.facecolor": "white", "axes.facecolor": "white"}):
        fig, axes = plt.subplots(3, 3, figsize=(15, 9), sharex="col")
        for column, (recipe, title) in enumerate(zip(wanted, titles, strict=True)):
            row = selected[recipe+"-family-00004"]
            points = row["daily"]
            times = [datetime.fromtimestamp(p["at"]/1e9, timezone.utc) for p in points]
            def series(key, scale=1):
                return [p[key]/scale for p in points]
            ax = axes[0, column]
            ax.plot(times, series("nav"), color=colors["nav"], label="Net NAV", linewidth=1.6)
            ax.plot(times, series("spendable_quote_count", 1e8), color=colors["cash"],
                    label="Spendable USDT", linewidth=1, linestyle="--")
            ax.axhline(20_000, color="#abb1b8", linewidth=.7)
            ax.set_title(title, loc="left", pad=12)
            ax.yaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
            ax.legend(loc="best", frameon=False, fontsize=8)
            activity = row["scopes"]["whole"]["activity"]
            ax.text(0, 1.01, f'{activity["fills"]} fills | {activity["closed_campaigns"]} closed episodes',
                    transform=ax.transAxes, fontsize=8, color="#586175")
            price_pnl = [(p["spot_trade_cash_quote_count"]+p["realized_perp_quote_count"])/1e8
                         +p["spot_value_quote"]+p["perp_unrealized_quote"] for p in points]
            ax = axes[1, column]
            ax.plot(times, price_pnl, color=colors["price"], label="Price PnL", linewidth=1.3)
            for field, label, color, sign in (("funding_quote_count", "Funding", "funding", 1),
                    ("fees_quote_count", "Fees", "fees", -1),
                    ("interest_quote_count", "Interest", "interest", -1)):
                ax.plot(times, [sign*v for v in series(field, 1e8)], color=colors[color], label=label, linewidth=1)
            ax.axhline(0, color="#abb1b8", linewidth=.7)
            ax.legend(loc="best", frameon=False, fontsize=8)
            ax = axes[2, column]
            ax.plot(times, series("spot_count", 1e8), color=colors["spot"], label="Actual spot", linewidth=1)
            ax.plot(times, series("perp_lots", 1e4), color=colors["perp"], label="Actual perp", linewidth=1)
            ax.axhline(0, color="#abb1b8", linewidth=.7)
            ax.legend(loc="best", frameon=False, fontsize=8)
            ax.xaxis.set_major_locator(dates.MonthLocator(interval=6, tz=timezone.utc))
            ax.xaxis.set_major_formatter(dates.DateFormatter("%b %Y", tz=timezone.utc))
            for chart in axes[:, column]:
                chart.grid(axis="y", color="#e2e5e9", linewidth=.6)
                chart.margins(x=.01)
        for axis, label in zip(axes[:, 0], ("NAV / Spendable Cash (USDT)", "Cumulative Attribution (USDT)",
                                           "Daily Actual Exposure (ETH)"), strict=True):
            axis.set_ylabel(label)
        fig.suptitle("Q121-16.4 | Continuous Native Accounts | ETHUSDT 2022-2023", x=.055, ha="left", fontsize=16)
        fig.text(.055, .035, "Real prices/rates; modeled execution, rules and credit. Daily boundaries only; intraday peaks are not shown.",
                 color="#586175", fontsize=9)
        fig.text(.055, .015, "Accounting PASS does not certify profitability. Basis/carry: 8 closed episodes < 20 required; no activity promotion.",
                 color="#586175", fontsize=9)
        fig.subplots_adjust(left=.075, right=.985, top=.88, bottom=.10, hspace=.25, wspace=.25)
        output.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(output, dpi=135)
        plt.close(fig)
    if source.read_bytes() != raw:
        raise ValueError("cold input changed during render")
    return dict(status="PASS_COLD_RENDER", input_sha256=hashlib.sha256(raw).hexdigest(),
        output_sha256=hashlib.sha256(output.read_bytes()).hexdigest(), seconds=time.monotonic()-started,
        new_native_sessions=0, financial_replay=0, new_metrics=0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(render(args.input, args.output), sort_keys=True))
