"""Small retained visual QA from actual public synthetic result producers."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT / ".maturin/q121-15/attempt-001"


def modern_mode5(root):
    from quantbt.diagnostics import AccessPolicy, AccessWitness, ResearchDecisionReport
    from quantbt.mode5 import DecisionReport

    sys.path.insert(0, str(ROOT / "tests/mode5"))
    from public_fixtures import public_setup

    endpoint, frame, ranges, _ = public_setup(root, trials=8, two_windows=True)
    result = endpoint.backtest(data=frame, param_ranges=ranges)
    wf = result.metadata["walk_forward"]
    decision = DecisionReport.read(wf["mode5_diagnostics_first"], selected_params=wf["best_trial"]["params"])
    ready = time.time_ns()
    access = AccessPolicy("gallery-mode5", ("synthetic",), ("gallery-mode5",), ready, "diagnostic")
    witness = AccessWitness("gallery-mode5", "synthetic", int(frame.index[0].value),
                           int(frame.index[-1].value) + 3_600_000_000_000, ready)
    report = ResearchDecisionReport.mode5(decision, access=access, witness=witness, source_ref="public-synthetic")
    return lambda theme: report.plot(access=access, theme=theme, figsize=(14, 9))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", required=True)
    args = parser.parse_args()
    if os.environ.get("Q121_QUALIFICATION_PHASE") != "q121-15" or not args.name.replace("-", "").isalnum():
        raise ValueError("registered Q12115 serial owner and new explicit name required")
    output = LANE / args.name
    output.mkdir(exist_ok=False)
    import matplotlib.pyplot as plt
    import numpy as np
    sys.path.insert(0, str(ROOT))
    from tests.q12115.test_actual_route_rendering import actual_result

    financial, preset = actual_result("calendar", None)
    service, options, _, _, _ = runpy.run_path(str(ROOT / "docs/upgrades/q121-14/public_example.py"))["request"](rows=384)
    apf = service.apf(**options)
    mode5 = modern_mode5(LANE / "scratch/pytest/gallery-mode5")
    factories = {
        "financial": lambda theme: financial.quick_plot(view="canonical", preset=preset, theme=theme, figsize=(14, 9)),
        "apf": lambda theme: apf.plot(view="canonical", theme=theme, figsize=(14, 9)),
        "mode5": mode5,
    }
    rows, total = {}, 0
    try:
        for name, factory in factories.items():
            rows[name] = {}
            for theme in ("light", "dark"):
                first = factory(theme)
                pages = []
                for number, figure in enumerate(first.quantbt_pages, 1):
                    figure.canvas.draw()
                    pixels = np.asarray(figure.canvas.buffer_rgba())
                    if pixels.std() <= 1.:
                        raise ValueError("blank domain canvas")
                    pages.append(dict(page=number, shape=list(pixels.shape), pixel_std=float(pixels.std()),
                        source_keys=[axis.quantbt_source_key for axis in figure.axes if axis.get_visible()]))
                path = output / f"{name}-{theme}.png"
                with path.open("xb") as stream:
                    first.savefig(stream, format="png", dpi=100)
                path.chmod(0o444)
                total += path.stat().st_size
                if total > 2 * 1024**2:
                    raise ValueError("2MiB representative gallery budget exceeded; evidence retained")
                rows[name][theme] = dict(path=str(path.relative_to(ROOT)),
                    sha256=hashlib.sha256(path.read_bytes()).hexdigest(), saved_page=1, checked_pages=pages)
                plt.close("all")
    finally:
        plt.close("all")
        service.clear()
    with (output / "manifest.json").open("x") as stream:
        json.dump(dict(schema="quantbt.q12115.visual_gallery.v1", rows=rows, png_bytes=total,
            policy="actual public synthetic producers; all pages pixel-checked; representative first pages retained",
            human_visual_review="PENDING", installed_release="NOT_QUALIFIED"), stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
    (output / "manifest.json").chmod(0o444)
    print(json.dumps(dict(output=str(output), png_bytes=total, producer_count=len(rows))))


if __name__ == "__main__":
    main()
