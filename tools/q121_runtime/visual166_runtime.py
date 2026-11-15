"""Pin installed rendering implementation/fonts and inspect PDF page structure."""
from importlib.metadata import distribution
import json
import math
from pathlib import Path
import subprocess
import sys

from . import qualify as q

PDFINFO = Path("/usr/bin/pdfinfo")
DISTRIBUTIONS = ("matplotlib", "numpy", "pillow", "contourpy", "fonttools", "python-dateutil",
                 "kiwisolver", "cycler", "pyparsing", "packaging", "pandas")
FORBIDDEN = frozenset(("simulate", "backtest", "optimize_params", "full_report", "reduce_account",
    "path_metrics", "expected_shortfall", "contrast_intervals", "normalize", "scan_drawdown",
    "scan_ordered_mark_depth", "derived_returns"))


def no_render_calls(denied):
    def guard(frame, event, arg):
        if (event == "call" and frame.f_globals.get("__name__", "").startswith("quantbt.")
                and frame.f_code.co_name in FORBIDDEN):
            denied.append(frame.f_code.co_name)
            raise ValueError("drawing cannot execute or recompute financial metrics")
    return guard


def inventory(python, font_cache):
    pins, versions = {}, {}
    interpreter = Path(python).resolve(strict=True)
    pins[str(interpreter)] = q.digest(interpreter)
    pins[str(PDFINFO)] = q.digest(PDFINFO)
    for name in DISTRIBUTIONS:
        dist = distribution(name); versions[name] = dist.version
        for entry in dist.files:
            if "__pycache__" in entry.parts or entry.suffix == ".pyc":
                continue
            path = dist.locate_file(entry).resolve(strict=True)
            if path.is_file():
                pins[str(path)] = q.digest(path)
    data = Path(distribution("matplotlib").locate_file("matplotlib/mpl-data"))
    cache = json.loads(font_cache.read_bytes())
    for entry in (*cache["ttflist"], *cache["afmlist"]):
        path = Path(entry["fname"])
        path = (data/path if not path.is_absolute() else path).resolve(strict=True)
        pins[str(path)] = q.digest(path)
    return dict(invocation=str(python), interpreter=str(interpreter), python_version=sys.version,
                distributions=versions, pins=pins)


def permitted_pdf_argv(argv, root):
    if (type(argv) not in (tuple, list) or len(argv) != 7 or argv[0] != str(PDFINFO)
            or list(argv[1:5]) != ["-box", "-f", "1", "-l"] or type(argv[5]) is not str
            or not argv[5].isdigit() or not 1 <= int(argv[5]) <= 24 or type(argv[6]) is not str):
        return False
    path = Path(argv[6])
    return (path.is_absolute() and path.suffix == ".pdf" and not path.is_symlink()
            and path.resolve() == path and path.is_relative_to(root) and path.is_file())


def pdf_info(text, pages, width, height):
    found, sizes = None, {}
    for line in text.splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1); key = key.split(); fields = value.split()
        if key == ["Pages"]:
            if found is not None or len(fields) != 1:
                raise ValueError("ambiguous PDF page count")
            found = int(fields[0])
        elif len(key) == 3 and key[0] == "Page" and key[1].isdigit() and key[2] == "size":
            if len(fields) < 4 or fields[1] != "x" or fields[3] != "pts" or int(key[1]) in sizes:
                raise ValueError("invalid PDF page dimensions")
            sizes[int(key[1])] = (float(fields[0]), float(fields[2]))
    if found != pages or set(sizes) != set(range(1, pages+1)) or any(
            not math.isfinite(w) or not math.isfinite(h) or abs(w-width*.72) > .02 or abs(h-height*.72) > .02
            for w, h in sizes.values()):
        raise ValueError("PDF parsed page count/dimensions differ from frozen request")
    return dict(pages=found, page_sizes_points={str(k):v for k, v in sizes.items()},
                parser="EXACT_PINNED_POPPLER_PDFINFO_NOT_RASTERIZED_PAGE_COMPARISON")


def inspect_pdf(path, pages, width, height):
    import os
    argv = [str(PDFINFO), "-box", "-f", "1", "-l", str(pages), str(path)]
    result = subprocess.run(argv, capture_output=True, timeout=10, text=True,
                            env=dict(os.environ, LC_ALL="C"), check=False)
    raw = dict(command=argv, returncode=result.returncode, stdout=result.stdout, stderr=result.stderr)
    q.save(path.with_suffix(".pdf-info.json"), raw)
    if result.returncode:
        raise ValueError("PDF parser rejected complete saved export")
    return pdf_info(result.stdout, pages, width, height)
