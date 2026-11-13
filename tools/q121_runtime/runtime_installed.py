"""Finite installed successor worker. Importing this module executes no work.

The parent owns admission, resources, installation and cleanup. Invoke with
``python -I -B runtime_installed.py --action identity|installed|pexec
--target /fresh/site --output /existing/new-worker-output --checkout /repo``.
``bootstrap_only(target)`` is also available to the separately owned P-EXEC
worker. P-EXEC's interface is ``run(outputdir) -> dict``; it owns save-first
native capture. No historical consumer or financial control is rerun here.
"""
from __future__ import annotations

import argparse
import ast
from collections.abc import Mapping
import contextlib
from dataclasses import fields, is_dataclass
import fcntl
import gzip
import hashlib
import importlib.abc
import importlib.machinery
import importlib.util
import io
import json
import os
from pathlib import Path, PurePosixPath
import site
import stat
import subprocess
import sys
import sysconfig
import time
import traceback
from types import ModuleType

ROOT = Path(__file__).resolve().parents[2]
PRODUCTION = frozenset(("quantbt", "quantbt_native", "_quantbt_native"))
MAX_FINANCE = 23
MAX_PROPOSALS = 12
MAX_FIGURES = 64  # Two target reservations: 128 figures / 96 visual files.
MAX_EXPORTS = 48
MAX_RETAINED = 28 * 1024**2
FIXTURE_PATHS = (
    "examples/mode5_diagnostic_handoff.py",
    "examples/mode5_cross_mode_qualification.py",
    "docs/upgrades/q121-13/folder_and_frames_examples.py",
)
_BOOTSTRAP = None


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest_file(path):
    result = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024**2), b""):
            result.update(block)
    return result.hexdigest()


def canonical_path(path, *, exists=True):
    value = Path(path)
    require(value.is_absolute() and ".." not in value.parts
            and value.resolve(strict=exists) == value, "canonical absolute path required")
    return value


def save(path, value):
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    with Path(path).open("xb") as stream:
        stream.write(payload + b"\n")
        stream.flush()
        os.fsync(stream.fileno())
    fsync_directory(Path(path).parent)
    return dict(path=str(Path(path)), sha256=digest_file(path), bytes=len(payload) + 1)


def fsync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def load_tool(checkout, name):
    path = canonical_path(Path(checkout) / "tools/q121_runtime" / (name + ".py"))
    module_name = "_q121_successor_" + name
    if module_name in sys.modules:
        module = sys.modules[module_name]
        require(Path(module.__file__) == path, "tool module origin changed")
        return module
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(module_name, None)
        raise
    return module


def interpreter_roots():
    """Derive roots from this interpreter, never from caller-supplied sys.path."""
    config = sysconfig.get_paths()
    roots = {Path(config[k]).resolve() for k in ("stdlib", "platstdlib", "purelib", "platlib")}
    roots.update(Path(p).resolve() for p in site.getsitepackages())
    for key in ("stdlib", "platstdlib"):
        standard = Path(config[key]).resolve()
        roots.add(standard / "lib-dynload")
        roots.add(standard.parent / ("python" + str(sys.version_info.major)
                                    + str(sys.version_info.minor) + ".zip"))
    return roots


class TargetOnlyFinder(importlib.abc.MetaPathFinder):
    """Missing target production modules must not fall through to dependency sites."""

    def __init__(self, target):
        self.target = Path(target)

    def find_spec(self, fullname, path=None, target=None):
        if fullname.split(".")[0] not in PRODUCTION:
            return None
        search = [str(self.target)] if path is None else list(path)
        require(all(Path(p).resolve().is_relative_to(self.target) for p in search),
                "production package search escaped target: " + fullname)
        spec = importlib.machinery.PathFinder.find_spec(fullname, search)
        if spec is None:
            raise ModuleNotFoundError("production module absent from exact target: " + fullname)
        locations = list(spec.submodule_search_locations or ())
        if spec.origin not in (None, "built-in", "frozen"):
            locations.append(spec.origin)
        require(locations and all(Path(p).resolve().is_relative_to(self.target) for p in locations),
                "production module resolved outside target: " + fullname)
        return spec


def verify_module_origins(target):
    for name, module in tuple(sys.modules.items()):
        if name.split(".")[0] not in PRODUCTION:
            continue
        locations = list(getattr(module, "__path__", ()))
        origin = getattr(module, "__file__", None)
        if origin:
            locations.append(origin)
        spec_origin = getattr(getattr(module, "__spec__", None), "origin", None)
        if spec_origin not in (None, "built-in", "frozen"):
            locations.append(spec_origin)
        require(locations and all(Path(p).resolve().is_relative_to(target) for p in locations),
                "loaded production module outside target: " + name)


def bootstrap_only(target, checkout=ROOT):
    """Keep only exact interpreter roots; install a non-fallthrough target lock."""
    global _BOOTSTRAP
    target, checkout = canonical_path(target), canonical_path(checkout)
    require(target.is_dir() and not target.is_relative_to(checkout), "fresh outside-checkout target required")
    if _BOOTSTRAP is not None:
        require(_BOOTSTRAP == target, "worker cannot switch installed targets")
        verify_module_origins(target)
        return target
    require(not any(n.split(".")[0] in PRODUCTION for n in sys.modules),
            "fresh bootstrap rejects preloaded production modules")
    allowed = interpreter_roots()
    preserved = [str(Path(p).resolve()) for p in sys.path if p and Path(p).resolve() in allowed
                 and Path(p).resolve() != target]
    require(preserved, "interpreter dependency roots unavailable")
    sys.path[:] = [str(target), *dict.fromkeys(preserved)]
    sys.dont_write_bytecode = True
    sys.meta_path.insert(0, TargetOnlyFinder(target))
    importlib.invalidate_caches()
    _BOOTSTRAP = target
    return target


def inherited_owner(checkout=ROOT):
    path = canonical_path(Path(checkout) / ".maturin/q121-runtime-owner.lock")
    expected = path.lstat()
    require(stat.S_ISREG(expected.st_mode) and expected.st_nlink == 1, "unsafe runtime owner inode")
    matches = []
    for value in os.listdir("/proc/self/fd"):
        try:
            fd = int(value)
            actual = os.fstat(fd)
        except (ValueError, OSError):
            continue
        if (actual.st_dev, actual.st_ino) == (expected.st_dev, expected.st_ino):
            matches.append(fd)
    require(len(matches) == 1, "one inherited runtime owner FD required")
    # A separate open description must be unable to acquire the held flock.
    with path.open("rb") as stream:
        try:
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            pass
        else:
            fcntl.flock(stream.fileno(), fcntl.LOCK_UN)
            raise ValueError("inherited runtime owner FD is not locked")
    return matches[0]


def verify_entry(lane, checkout=ROOT):
    lane, checkout = canonical_path(lane), canonical_path(checkout)
    entry = json.loads((lane / "entry.json").read_bytes())
    require(entry["schema"] == "quantbt.runtime_successor.v1"
            and entry["status"] == "SEALED_NOT_EXECUTED", "successor entry seal required")
    source = checkout / ".maturin/q121-16-8/attempt-001/source-prep-01"
    for field, root in (("pins", checkout), ("inputs", source)):
        require(isinstance(entry[field], dict) and entry[field], "nonempty sealed pins required")
        for name, expected in entry[field].items():
            member = PurePosixPath(name)
            require(not member.is_absolute() and ".." not in member.parts, "unsafe sealed member")
            path = canonical_path(root / name)
            require(digest_file(path) == expected, "runtime sealed " + field + " changed: " + name)
    return entry


def verify_installation(target, lane):
    target, lane = canonical_path(target), canonical_path(lane)
    kind = target.parent.name
    require(kind in ("wheel", "sdist") and target.name == "site", "registered target kind required")
    receipt_path = lane / ("installed-" + kind + ".json")
    receipt = json.loads(receipt_path.read_bytes())
    require(receipt["schema"] == "quantbt.runtime_successor.install.v1"
            and receipt["status"] == "PASS_INSTALLED_BYTES"
            and receipt["target"] == str(target) and receipt["kind"] == kind,
            "exact successor installation receipt required")
    actual = {}
    for path in target.rglob("*"):
        require(not path.is_symlink(), "installed symlink rejected")
        if path.is_file():
            actual[path.relative_to(target).as_posix()] = digest_file(path)
        else:
            require(path.is_dir(), "nonregular installed member")
    require(actual == receipt["installed_members"], "installed members changed")
    require(receipt["native_members"] and all(actual.get(n) == h
            for n, h in receipt["native_members"].items()), "exact native members changed")
    source_seal = canonical_path(receipt["source_seal"])
    require(digest_file(source_seal) == receipt["source_seal_sha256"], "installation source seal changed")
    return dict(receipt=str(receipt_path), receipt_sha256=digest_file(receipt_path),
                target=str(target), member_count=len(actual), kind=kind)


def no_socket(event, args):
    if event.startswith("socket."):
        raise RuntimeError("runtime successor forbids network access")


def runtime_audit(action, target, output):
    def audit(event, args):
        no_socket(event, args)
        if event == "subprocess.Popen":
            argv = args[1]
            allowed = (action == "installed" and isinstance(argv, (tuple, list))
                       and list(argv[:4]) == [sys.executable, "-I", "-B", str(Path(__file__).resolve())])
            if allowed:
                for flag, expected in (("--action", "apf-cli"), ("--target", str(target)),
                                       ("--output", str(output)), ("--checkout", str(ROOT))):
                    allowed = allowed and argv.count(flag) == 1 and argv[argv.index(flag) + 1] == expected
            if not allowed:
                # Matplotlib catches OSError for optional fontconfig discovery
                # and uses local fonts; no discovery process is launched.
                raise PermissionError("only the exact installed APF CLI subprocess is admitted")
        elif event in {"os.system", "os.exec", "os.fork", "os.forkpty", "os.posix_spawn"}:
            raise RuntimeError("unregistered runtime process forbidden")
    return audit


class FullCodec:
    """Qualified numeric codec plus typed graph references for actual WFO cycles."""

    def __init__(self, leaf_codec):
        self.leaf_codec = leaf_codec
        self.seen = {}
        self.owners = []

    def encode(self, value):
        import numpy as np
        import pandas as pd

        if isinstance(value, np.dtype):
            dtype_codec = load_tool(ROOT, "runtime_dtype")
            return {"numpy_dtype": dtype_codec.encode_dtype(value)}
        if isinstance(value, (pd.Index, pd.Series, pd.DataFrame, np.ndarray, Mapping, list, tuple)) or is_dataclass(value):
            identity = id(value)
            if identity in self.seen:
                return {"$ref": self.seen[identity]}
            key = str(len(self.seen))
            self.seen[identity] = key
            self.owners.append(value)
            kind = type(value).__module__ + "." + type(value).__qualname__
            if isinstance(value, pd.MultiIndex):
                payload = dict(names=self.encode(list(value.names)), levels=self.encode(list(value.levels)),
                               codes=self.encode(list(value.codes)))
            elif isinstance(value, pd.DatetimeIndex):
                payload = dict(names=self.encode(list(value.names)), timezone=str(value.tz),
                               dtype=str(value.dtype), unit=value.unit, ticks=self.encode(value.asi8))
            elif isinstance(value, pd.Index):
                payload = dict(names=self.encode(list(value.names)), dtype=str(value.dtype),
                               data=self.encode(value.to_numpy()))
            elif isinstance(value, pd.DataFrame):
                payload = dict(index=self.encode(value.index), columns=self.encode(value.columns),
                               dtypes=list(map(str, value.dtypes)),
                               data=[self.encode(value.iloc[:, i].to_numpy()) for i in range(value.shape[1])],
                               extension_metadata=[self.extension_metadata(value.iloc[:, i]) for i in range(value.shape[1])],
                               attrs=self.encode(value.attrs))
            elif isinstance(value, pd.Series):
                payload = dict(name=self.encode(value.name), index=self.encode(value.index),
                               dtype=str(value.dtype), data=self.encode(value.to_numpy()),
                               extension_metadata=self.extension_metadata(value), attrs=self.encode(value.attrs))
            elif isinstance(value, np.ma.MaskedArray):
                payload = dict(data=self.encode(value.data), mask=self.encode(np.ma.getmaskarray(value)),
                               fill_value=self.encode(value.fill_value), hardmask=value.hardmask)
            elif isinstance(value, np.ndarray):
                payload = (dict(dtype=value.dtype.str, shape=list(value.shape),
                                items=[self.encode(v) for v in value.flat]) if value.dtype.hasobject
                           else self.leaf_codec(value))
            elif isinstance(value, Mapping):
                items, errors = [], {}
                for ordinal, (name, item) in enumerate(value.items()):
                    try:
                        encoded_key = self.encode(name)
                        encoded_value = self.encode(item)
                        items.append([encoded_key, encoded_value])
                    except BaseException:
                        errors[str(ordinal)] = traceback.format_exc()
                payload = dict(items=items)
                if errors:
                    payload["capture_errors"] = errors
            elif isinstance(value, (list, tuple)):
                payload = dict(items=[self.encode(v) for v in value])
            else:
                names = sorted({f.name for f in fields(value)} | set(vars(value) if hasattr(value, "__dict__") else ()))
                payload, errors = {}, {}
                for name in names:
                    try:
                        payload[name] = self.encode(getattr(value, name))
                    except BaseException:
                        errors[name] = traceback.format_exc()
                if errors:
                    payload["capture_errors"] = errors
            return {"$id": key, "type": kind, "value": payload}
        if isinstance(value, (set, frozenset)):
            items = [self.encode(v) for v in value]
            return dict(type=type(value).__name__, items=sorted(items, key=lambda v: json.dumps(v, sort_keys=True)))
        return self.leaf_codec(value)

    def extension_metadata(self, series):
        import pandas as pd

        if isinstance(series.dtype, pd.CategoricalDtype):
            return dict(categories=self.encode(series.cat.categories), codes=self.encode(series.cat.codes.to_numpy()),
                        ordered=series.cat.ordered)
        return None


def incomplete(value):
    if isinstance(value, dict):
        return bool(value.get("capture_errors") or value.get("native_capture_errors")) or any(incomplete(v) for v in value.values())
    if isinstance(value, list):
        return any(incomplete(v) for v in value)
    return False


def retain_full(output, label, value, leaf_codec, *, limit):
    """Write/fsync complete bytes before checking capture or contract failures."""
    encoded = FullCodec(leaf_codec).encode(value)
    raw = json.dumps(encoded, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    path = Path(output) / (label + ".json.gz")
    with path.open("xb") as stream:
        stream.write(gzip.compress(raw, compresslevel=6, mtime=0))
        stream.flush()
        os.fsync(stream.fileno())
    fsync_directory(path.parent)
    roundtrip = gzip.decompress(path.read_bytes()) == raw
    record = dict(path=str(path), sha256=digest_file(path), raw_sha256=hashlib.sha256(raw).hexdigest(),
                  raw_bytes=len(raw), packed_bytes=path.stat().st_size,
                  readback_bytes_verified=roundtrip,
                  status="FAIL_RETAINED" if not roundtrip or incomplete(encoded) or len(raw) > limit else "FULL_OUTPUT_RETAINED")
    save(Path(output) / (label + "-manifest.json"), record)
    require(record["status"] == "FULL_OUTPUT_RETAINED", "incomplete or out-of-bound full output; no retry")
    return record


def fixture_bounds(checkout, target):
    """Source-bound finite roster with explicitly unproved storage reservations.

    A finite input/proposal roster does not prove a lossless upper byte bound
    for dynamic WFO metadata or arbitrary result attachments. Do not promote
    these reservations to an execution admission or rely on measured sizes.
    """
    checkout, target = Path(checkout), Path(target)
    cross = ast.parse((checkout / FIXTURE_PATHS[1]).read_bytes())
    constants = {n.targets[0].id: ast.literal_eval(n.value) for n in cross.body
                 if isinstance(n, ast.Assign) and len(n.targets) == 1
                 and isinstance(n.targets[0], ast.Name) and isinstance(n.value, ast.Constant)}
    require(all(constants.get(k) == v for k, v in dict(MODE4_FOLDS=2, MODE4_TRIALS=2,
            MODE5_TRIALS=4, FINANCE_CEILING=23).items()), "finite fixture constants changed")
    handoff = ast.parse((checkout / FIXTURE_PATHS[0]).read_bytes())
    periods = [n for n in ast.walk(handoff) if isinstance(n, ast.Call)
               and isinstance(n.func, ast.Attribute) and n.func.attr == "date_range"]
    require(len(periods) == 1, "unknown synthetic market shape")
    period = next(k.value for k in periods[0].keywords if k.arg == "periods")
    require(isinstance(period, ast.BinOp) and isinstance(period.op, ast.Mult)
            and ast.literal_eval(period.left) == 32 and ast.literal_eval(period.right) == 24,
            "exact 768-bar source fixture required")
    source_paths = [checkout / p for p in FIXTURE_PATHS]
    source_paths += [target / "quantbt" / p for p in (
        "endpoint.py", "backtester.py", "core/types.py", "walkforward.py",
        "mode5/continuous.py", "mode5/continuous_retention.py", "viz/domain_renderer.py")]
    pins = {str(p): digest_file(p) for p in source_paths}
    financial_packet = 256 * 1024
    public_packet = 2 * 1024**2
    # Each target gets half the shared visual allocation, never an extra quota.
    total = MAX_FINANCE * financial_packet + 3 * public_packet + 4 * 1024**2 + 6 * 1024**2 + 1024**2
    require(total <= MAX_RETAINED, "save-first output reservation exceeds target budget")
    return dict(schema="quantbt.runtime_successor.installed_bounds.v1", status="HOLD_UNPROVEN_COMPLETE_OUTPUT_BOUND",
        source_pins=pins, bars=768, symbols=1, mode4_folds=2, environments=2,
        proposals=12, financial_invocations=23, financial_packet_raw_bytes=financial_packet,
        public_result_count=3, public_packet_raw_bytes=public_packet,
        reports_raw_bytes=4 * 1024**2, visual_bytes=6 * 1024**2, logs_and_manifests_bytes=1024**2,
        reserved_raw_bytes=total, target_retained_ceiling=MAX_RETAINED,
        figures=MAX_FIGURES, visual_files=MAX_EXPORTS, shared_figures=128, shared_visual_files=96,
        complete_output_upper_bound_proven=False,
        unproved_domains=["dynamic public WFO metadata and attachments", "all serialized continuous retention graphs",
                          "complete PNG/SVG/PDF export bytes"],
        rule="No omission, slicing, page truncation, quota increase, replacement, or retry")


class CaptureSession:
    def __init__(self, output, bounds, leaf_codec):
        self.output, self.bounds, self.leaf_codec = Path(output), bounds, leaf_codec
        self.finance = self.proposals = self.public_returns = 0
        self.phase = "finance"
        self.fallback_depth = 0
        self.poisoned = False

    def event(self, kind, **payload):
        path = self.output / "invocations.jsonl"
        first = not path.exists()
        with path.open("ab") as stream:
            stream.write(json.dumps(dict(event=kind, time_ns=time.time_ns(), **payload),
                                    sort_keys=True, allow_nan=False).encode() + b"\n")
            stream.flush()
            os.fsync(stream.fileno())
        if first:
            fsync_directory(path.parent)

    def call(self, label, method, *args, **kwargs):
        require(not self.poisoned, "first failure forbids further finance")
        require(self.phase == "finance", "renderer/CLI cannot invoke finance or fit")
        require(self.finance < self.bounds["financial_invocations"], "financial invocation ceiling")
        self.finance += 1
        number = self.finance
        save(self.output / f"finance-{number:02d}-intent.json", dict(invocation=number, label=label,
             status="DEBITED_BEFORE_CALL_NO_RETRY", financial_invocation_ceiling=MAX_FINANCE,
             reserved_proposal_slots=MAX_PROPOSALS))
        self.event("DEBITED_BEFORE_CALL", invocation=number, label=label, ceiling=MAX_FINANCE)
        try:
            result = method(*args, **kwargs)
            packet = retain_full(self.output, f"finance-{number:02d}", result, self.leaf_codec,
                                 limit=self.bounds["financial_packet_raw_bytes"])
            self.event("RETURN_SAVED_BEFORE_DOWNSTREAM", invocation=number, packet=packet)
            return result
        except BaseException as error:
            self.poisoned = True
            self.event("FAIL_RETAINED_NO_RETRY", invocation=number, error_type=type(error).__name__,
                       traceback=traceback.format_exc())
            if vars(error):
                retain_full(self.output, f"finance-{number:02d}-exception", vars(error), self.leaf_codec,
                            limit=self.bounds["public_packet_raw_bytes"])
            raise

    @contextlib.contextmanager
    def hooks(self, endpoint_class, scorer_class, study_class=None):
        original_single = endpoint_class._run_single
        original_fallback = scorer_class._score_fallback
        original_backtest = endpoint_class.backtest
        original_score = getattr(scorer_class, "score", None)
        original_ask = study_class.ask if study_class is not None else None
        session = self

        def fallback(scorer, *args, **kwargs):
            session.fallback_depth += 1
            try:
                return session.call("scorer._score_fallback", original_fallback, scorer, *args, **kwargs)
            finally:
                session.fallback_depth -= 1

        def single(endpoint, *args, **kwargs):
            if session.fallback_depth:
                return original_single(endpoint, *args, **kwargs)
            return session.call("endpoint._run_single.final", original_single, endpoint, *args, **kwargs)

        def backtest(endpoint, *args, **kwargs):
            require(session.phase == "finance" and not session.poisoned, "cold report attempted backtest")
            result = original_backtest(endpoint, *args, **kwargs)
            if not session.fallback_depth:
                session.public_returns += 1
                require(session.public_returns <= 3, "unregistered public financial result")
                packet = retain_full(session.output, f"public-{session.public_returns:02d}", result,
                    session.leaf_codec, limit=session.bounds["public_packet_raw_bytes"])
                session.event("PUBLIC_RETURN_SAVED_BEFORE_FIXTURE", ordinal=session.public_returns, packet=packet)
            return result

        def ask(study, *args, **kwargs):
            require(session.phase == "finance" and not session.poisoned, "cold report attempted optimizer")
            require(session.proposals < session.bounds["proposals"], "proposal ceiling")
            session.proposals += 1
            save(session.output / f"proposal-{session.proposals:02d}-intent.json",
                 dict(proposal=session.proposals, status="DEBITED_BEFORE_ASK_NO_RETRY", reserved_slots=MAX_PROPOSALS))
            session.event("PROPOSAL_DEBITED_BEFORE_ASK", proposal=session.proposals)
            return original_ask(study, *args, **kwargs)

        def score(scorer, *args, **kwargs):
            require(session.phase == "finance" and not session.poisoned, "cold report attempted scorer")
            return original_score(scorer, *args, **kwargs)

        endpoint_class._run_single, endpoint_class.backtest = single, backtest
        scorer_class._score_fallback = fallback
        if original_score is not None:
            scorer_class.score = score
        if study_class is not None:
            study_class.ask = ask
        try:
            yield
        finally:
            endpoint_class._run_single, endpoint_class.backtest = original_single, original_backtest
            scorer_class._score_fallback = original_fallback
            if original_score is not None:
                scorer_class.score = original_score
            if study_class is not None:
                study_class.ask = original_ask


class VisualBudget:
    def __init__(self):
        self.figures = self.files = 0
        self.bytes = 0

    def debit(self, figures, files):
        require(self.figures + figures <= MAX_FIGURES and self.files + files <= MAX_EXPORTS,
                "shared visual reservation exceeded; every page retained, no retry")
        self.figures += figures
        self.files += files

    def measure(self, paths):
        for path in paths:
            path = Path(path)
            require(path.is_file() and not path.is_symlink(), "regular retained export required")
            self.bytes += path.stat().st_size
        require(self.bytes <= 6 * 1024**2, "visual byte cap exceeded; complete files retained")


def render_exports(probe, budget, session, name, plot, view, output):
    import matplotlib.pyplot as plt
    from quantbt.viz.domain_layout import plan_pages

    require(session.phase == "cold", "rendering must be cold")
    rows = []
    retain_full(output, name + "-canonical-view", view, session.leaf_codec, limit=4 * 1024**2)
    page_count = len(plan_pages(view, (14, 9)))
    require(page_count > 0, "empty visual page plan")
    for theme in ("light", "dark"):
        for extension in ("png", "svg", "pdf"):
            budget.debit(page_count, 1 if extension == "pdf" else page_count)
            session.event("VISUAL_RESERVATION_DEBITED_BEFORE_RENDER", name=name, theme=theme,
                          format=extension, pages=page_count, files=1 if extension == "pdf" else page_count)
            first = None
            try:
                first = plot(theme, Path(output) / (name + "-" + theme + "." + extension))
                pages, paths = tuple(first.quantbt_pages), tuple(first.quantbt_export_paths)
                budget.measure(paths)
                require(len(pages) == page_count, "actual page count differs from finite plan")
                # PDFs contain every page in one file; PNG/SVG have one file per page.
                require(len(paths) == (1 if extension == "pdf" else len(pages)), "truncated export pages")
                artists = probe.inspect_artists(first, view)
                exports = [probe.inspect_export(p) for p in paths]
                require(len(artists["pages"]) == len(pages), "uninspected visual page")
                for figure in pages:
                    renderer = figure.canvas.get_renderer()
                    width, height = figure.canvas.get_width_height()
                    for axis in figure.axes:
                        for text in [axis.title, axis.xaxis.label, axis.yaxis.label, *axis.texts]:
                            if text.get_visible() and text.get_text():
                                box = text.get_window_extent(renderer)
                                require(box.x0 >= -2 and box.y0 >= -2 and box.x1 <= width + 2
                                        and box.y1 <= height + 2, "visual text clipped outside page")
                rows.append(dict(theme=theme, format=extension, artists=artists, files=exports))
            finally:
                if first is not None:
                    for figure in first.quantbt_pages:
                        plt.close(figure)
                        figure.clear()
    return rows


def load_fixtures(probe, checkout, sources):
    require("examples" not in sys.modules, "preloaded examples not permitted")
    namespace = ModuleType("examples")
    namespace.__path__ = []
    sys.modules["examples"] = namespace
    probe.load_fixture(checkout, FIXTURE_PATHS[0], "examples.mode5_diagnostic_handoff", sources)
    return probe.load_fixture(checkout, FIXTURE_PATHS[1], "_q121_successor_cross_mode", sources)


def mode5_reports(outcome, probe, session, budget, output):
    import numpy as np
    from quantbt.diagnostics import AccessWitness, ResearchDecisionReport
    from quantbt.viz.domain_research import build_research_view
    from quantbt.viz.domain_views import build_domain_view

    observed = outcome["summary"]
    # All original financial returns were saved by hooks before reaching here.
    save(output / "mode5-summary.json", observed)
    require(observed["observed_proposals"] == session.proposals == 12
            and observed["observed_financial_invocations"] == session.finance <= 23,
            "actual invocation/proposal ledger differs from original fixture")
    require(session.public_returns == 3, "all three public WFO outputs required")
    require(observed["challenger_warm_start_attempts"] == 1 and observed["challenger_attempts"] == 4,
            "fresh donor work changed")
    require(observed["sampler_cutoff_authority"] == "sealed_mode5_selection_policy", "cutoff authority changed")
    reports = {}
    for arm in ("baseline", "challenger"):
        current, completed = outcome[arm], outcome["completed"][arm]
        result = completed["result"]
        runtime = result.metadata["walk_forward"]["mode5_diagnostics_first"]
        witness = AccessWitness(**current["binding"].data["continuous"]["witness"])
        access, witness = probe.completed_report_rights(current["access"], witness, runtime, time.time_ns())
        report = ResearchDecisionReport.mode5(completed["context"].decision, access=access,
                                             witness=witness, source_ref="public-synthetic")
        full = report.to_json(private=True, detail=True)
        save(output / (arm + "-mode5-private.json"), json.loads(full))
        save(output / (arm + "-mode5-public.json"), json.loads(report.to_json(private=False, detail=True)))
        for private, suffix in ((True, "private"), (False, "public")):
            with (output / (arm + "-mode5-" + suffix + ".md")).open("x", encoding="utf-8") as stream:
                stream.write(report.to_markdown(private=private, detail=True))
                stream.flush()
                os.fsync(stream.fileno())
            fsync_directory(output)
        save(output / (arm + "-reconciliation-private.json"), completed["report"].to_dict(private=True))
        save(output / (arm + "-reconciliation-public.json"), completed["report"].to_dict(private=False))
        require(runtime["status"] == "SELECTED_REPLAY_VERIFIED", "selected replay not verified")
        reports[arm] = (report, access, full)
    winner = outcome["winner"]
    winner_data = winner.to_dict(private=True)
    save(output / "winner-private.json", winner_data)
    save(output / "winner-public.json", winner.to_dict(private=False))
    for private, suffix in ((True, "private"), (False, "public")):
        with (output / ("winner-" + suffix + ".md")).open("x", encoding="utf-8") as stream:
            stream.write(winner.to_markdown(private=private))
            stream.flush()
            os.fsync(stream.fileno())
        fsync_directory(output)
    require(winner_data["baseline"]["status"] == "SOURCE_BOUND_SELECTED_PATHS", "winner baseline not source-bound")
    current, completed = outcome["challenger"], outcome["completed"]["challenger"]
    result = completed["result"]
    runtime = result.metadata["walk_forward"]["mode5_diagnostics_first"]
    starts = current["binding"].data["warm_start"]
    save(output / "donor-plan.json", current["donors"].to_dict())
    require(len(starts) == 1 and runtime["trial_ledger"][0]["state"] == "COMPLETE"
            and runtime["trial_ledger"][0]["effective_params"] == starts[0]["params"], "donor not evaluated fresh")
    report, access, before = reports["challenger"]
    view = build_research_view(report, access=access)
    summary = report.to_dict(private=True)["summary"]["environments"]
    utility = next(p for p in view.panels if p.key == "utility")
    numeric = probe.numeric_proof(utility.series[0].y, [r["utility"]["value"] for r in summary])
    require(next(p for p in view.panels if p.key == "independent_oos").status == "UNAVAILABLE",
            "synthetic full development acquired independent OOS")
    financial_before = probe.digest(probe.financial_snapshot(result))
    exports = render_exports(probe, budget, session, "mode5-report", lambda theme, path:
        report.plot(access=access, theme=theme, export=path, figsize=(14, 9)), view, output)
    wfo_exports = render_exports(probe, budget, session, "wfo", lambda theme, path:
        result.quick_plot(view="canonical", preset="wfo", theme=theme, export=path, figsize=(14, 9)),
        build_domain_view(result, preset="wfo"), output)
    require(np.abs(result.positions.to_numpy()).sum() > 0, "Mode5 never held positions")
    require(report.to_json(private=True, detail=True) == before, "render mutated report")
    require(probe.digest(probe.financial_snapshot(result)) == financial_before, "render mutated finance")
    return dict(work=observed, utility_numeric=numeric, exports=exports, wfo_exports=wfo_exports,
                financial_sha256=financial_before, validation_scope="SYNTHETIC_FULL_DEVELOPMENT_NOT_INDEPENDENT_OOS")


def cli_child(target, checkout, output, request, owner_fd):
    command = [sys.executable, "-I", "-B", str(Path(__file__).resolve()), "--action", "apf-cli",
               "--target", str(target), "--checkout", str(checkout), "--output", str(output),
               "--cli-request", json.dumps(request, separators=(",", ":"))]
    with (output / "apf-cli-stdout.log").open("xb") as stdout, (output / "apf-cli-stderr.log").open("xb") as stderr:
        completed = subprocess.run(command, cwd=os.environ["QUANTBT_RUNTIME_SCRATCH"],
            stdout=stdout, stderr=stderr, timeout=120, check=False, pass_fds=(owner_fd,))
    require(completed.returncode == 0, "APF CLI failed; no retry")
    return json.loads((output / "apf-cli-proof.json").read_bytes())


def apf_reports(target, checkout, probe, session, budget, output, sources, owner_fd):
    from dataclasses import asdict
    from quantbt import APFPlan, DirectoryEvidenceSource, InMemoryEvidenceSource, QuantBTDiagnostics
    from quantbt.viz.domain_views import build_domain_view

    example = probe.load_fixture(checkout, FIXTURE_PATHS[2], "_q121_successor_apf", sources)
    example_proof = example.run_example(output / "apf-example")
    bundle = example.example_bundle()
    plan = APFPlan(**{**example_proof["plan"], "allowed_roles": tuple(example_proof["plan"]["allowed_roles"])})
    frames = QuantBTDiagnostics(InMemoryEvidenceSource((bundle,)))
    folder = QuantBTDiagnostics(DirectoryEvidenceSource(output / "apf-example/archive"))
    try:
        a = frames.apf(runs=(bundle.manifest.key,), plan=plan)
        b = folder.apf(runs=(bundle.manifest.key,), plan=plan)
        save(output / "apf-frames.json", json.loads(a.to_json()))
        save(output / "apf-folder.json", json.loads(b.to_json()))
        require(a.to_json() == b.to_json(), "APF frame/folder mismatch")
        request = ["--root", str(output / "apf-example/archive"), "--plan", str(output / "apf-example/plan.json"),
                   "--run", json.dumps(asdict(bundle.manifest.key)), "--output", str(output / "apf-cli-report")]
        cli = cli_child(target, checkout, output, request, owner_fd)
        require(cli["result"] == json.loads(a.to_json()), "APF CLI/frame/folder mismatch")
        require(json.loads((output / "apf-cli-report/report.json").read_bytes()) == cli["result"], "CLI export mismatch")
        metrics = a.to_dict()["series"][0]["panel"]["metrics"]
        numeric = dict(total_return=probe.numeric_proof(metrics["total_return"]["value"], .1, atol=1e-12),
            physical_funds_growth=probe.numeric_proof(metrics["physical_funds_growth"]["value"], .65, atol=1e-12))
        before = a.to_json()
        exports = render_exports(probe, budget, session, "apf", lambda theme, path:
            a.plot(view="canonical", theme=theme, export=path, figsize=(14, 9)),
            build_domain_view(a, preset="apf"), output)
        require(a.to_json() == before, "APF render mutated result")
        require(frames.work["financial_replays"] == folder.work["financial_replays"] == 0, "APF replayed finance")
        return dict(example=example_proof, numeric=numeric, cli_installation=cli["installation"],
                    frame_work=dict(frames.work), folder_work=dict(folder.work), exports=exports)
    finally:
        frames.clear()
        folder.clear()


@contextlib.contextmanager
def forbid_finance():
    """Defense in depth for identity and the separately bootstrapped APF child."""
    from quantbt import QuantBTEndpoint
    from quantbt.endpoint import _WalkForwardEndpointScorer

    def denied(*args, **kwargs):
        raise RuntimeError("zero-finance installed action attempted account/optimizer/fit")

    originals = []
    for cls, names in ((QuantBTEndpoint, ("simulate", "backtest", "_run_single", "_run_walk_forward")),
                       (_WalkForwardEndpointScorer, ("_score_fallback", "score"))):
        for name in names:
            if hasattr(cls, name):
                originals.append((cls, name, cls.__dict__[name]))
                setattr(cls, name, denied)
    try:
        yield
    finally:
        for cls, name, method in originals:
            setattr(cls, name, method)


def worker(target, outputdir, *, checkout=ROOT, owner_fd=None):
    """Installed I01/I02 only; parent has already verified entry and installation."""
    target, output = bootstrap_only(target, checkout), canonical_path(outputdir)
    probe = load_tool(checkout, "installed16_probe")
    old_codec = load_tool(checkout, "night168_consumer")
    bounds = fixture_bounds(checkout, target)
    sealed = verify_entry(canonical_path(os.environ["QUANTBT_RUNTIME_LANE"]), checkout)
    if "output_admission" in sealed:
        bounds = load_tool(checkout, "runtime_admission").admit(bounds, sealed["output_admission"])
    save(output / "output-bounds.json", bounds)
    require(bounds["complete_output_upper_bound_proven"] or
            bounds["status"] == "ADMITTED_MEASURED_OUTPUT_CHECKS_NOT_STATIC_PROOF",
            "HOLD: static proof or explicit sealed measured-output owner admission required")
    session, budget = CaptureSession(output, bounds, old_codec.full_value), VisualBudget()
    require(owner_fd is not None, "inherited owner FD required for installed child")
    import matplotlib
    matplotlib.use("Agg", force=True)
    from quantbt import QuantBTEndpoint
    from quantbt.endpoint import _WalkForwardEndpointScorer
    from optuna.study import Study

    for method in (QuantBTEndpoint._run_single, QuantBTEndpoint.backtest, _WalkForwardEndpointScorer._score_fallback):
        require(Path(method.__code__.co_filename).resolve().is_relative_to(target), "financial hook source outside target")
    sources = {}
    fixture = load_fixtures(probe, checkout, sources)
    require((fixture.PROPOSALS, fixture.FINANCE_CEILING) == (12, 23), "fixture budget changed")
    with session.hooks(QuantBTEndpoint, _WalkForwardEndpointScorer, Study):
        try:
            outcome = fixture.run_demo(output / "cross-mode", donor_folds=(0,))
            session.phase = "cold"
            with forbid_finance():
                mode5 = mode5_reports(outcome, probe, session, budget, output)
                from quantbt import QuantBTDiagnostics
                custody = load_tool(checkout, "runtime_custody")
                with custody.capture_returns(QuantBTDiagnostics, lambda n, v:
                        retain_full(output, f"apf-return-{n:02d}", v, old_codec.full_value,
                                    limit=bounds["public_packet_raw_bytes"]), ceiling=4):
                    apf = apf_reports(target, checkout, probe, session, budget, output, sources, owner_fd)
        except BaseException:
            session.poisoned = True
            session.event("WORKER_FAIL_RETAINED_NO_RETRY", traceback=traceback.format_exc())
            raise
    for path, expected in bounds["source_pins"].items():
        require(digest_file(path) == expected, "bounded source changed during fixture")
    verify_module_origins(target)
    retained = sum(p.stat().st_size for p in output.rglob("*") if p.is_file())
    require(retained <= MAX_RETAINED, "installed retention reservation exceeded; outputs retained")
    return dict(schema="quantbt.runtime_successor.installed.v1", status="PASS_BOUNDED_SYNTHETIC_CONSUMER",
        proposals=session.proposals, financial_invocations=session.finance, public_returns=session.public_returns,
        mode5=mode5, apf=apf, sources=sources, figure_count=budget.figures, export_files=budget.files,
        export_bytes=budget.bytes, target_retained_before_result_bytes=retained,
        output_admission_status=bounds["status"], complete_output_upper_bound_proven=False,
        validation_scope="NO_ECONOMIC_OR_INDEPENDENT_OOS_QUALIFICATION")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--action", choices=("identity", "installed", "pexec", "apf-cli"), required=True)
    parser.add_argument("--target", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--checkout", default=str(ROOT))
    parser.add_argument("--cli-request", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    checkout, output = canonical_path(args.checkout), canonical_path(args.output)
    require(checkout == ROOT and output.is_dir(), "registered checkout and provisioned output required")
    lane = canonical_path(os.environ["QUANTBT_RUNTIME_LANE"])
    require(output.is_relative_to(lane), "worker output must remain in retained lane")
    try:
        owner_fd = inherited_owner(checkout)
        verify_entry(lane, checkout)
        installation = verify_installation(args.target, lane)
        target = bootstrap_only(args.target, checkout)
        sys.addaudithook(runtime_audit(args.action, target, output))
        probe = load_tool(checkout, "installed16_probe")
        with forbid_finance():
            identity = probe.installation_identity(target, checkout)
        save(output / ("cli-identity-before.json" if args.action == "apf-cli" else "identity-before.json"),
             dict(installation=installation, identity=identity, sys_path=list(sys.path)))
        if args.action == "identity":
            pexec = load_tool(checkout, "runtime_pexec")
            with forbid_finance():
                transport = pexec.preflight(output)
            result = dict(status="PASS_ZERO_FINANCE_IDENTITY", installation=identity,
                          transport=transport, financial_invocations=0, proposals=0,
                          figure_count=0, export_files=0)
        elif args.action == "installed":
            result = worker(target, output, checkout=checkout, owner_fd=owner_fd)
        elif args.action == "pexec":
            module = load_tool(checkout, "runtime_pexec")
            result = module.run(output / "pexec")
            result.update(financial_invocations=1, proposals=0, figure_count=0, export_files=0)
        else:
            require(args.cli_request is not None, "APF CLI request required")
            from quantbt.diagnostics.apf.__main__ import main as apf_main
            captured = io.StringIO()
            from quantbt import QuantBTDiagnostics
            old_codec = load_tool(checkout, "night168_consumer")
            custody = load_tool(checkout, "runtime_custody")
            with forbid_finance(), contextlib.redirect_stdout(captured), custody.capture_returns(
                    QuantBTDiagnostics, lambda n, v: retain_full(output, "apf-cli-return", v,
                        old_codec.full_value, limit=2 * 1024**2), ceiling=1):
                require(apf_main(json.loads(args.cli_request)) == 0, "installed APF CLI failed")
            with (output / "apf-cli-complete-stdout.log").open("x") as stream:
                stream.write(captured.getvalue())
                stream.flush()
                os.fsync(stream.fileno())
            fsync_directory(output)
            result = dict(result=json.loads(captured.getvalue()), installation=probe.installation_identity(target, checkout),
                          financial_invocations=0, proposals=0)
        verify_entry(lane, checkout)
        verify_installation(target, lane)
        verify_module_origins(target)
        result.update(action=args.action)
        save(output / ("apf-cli-proof.json" if args.action == "apf-cli" else "result.json"), result)
        load_tool(checkout, "runtime_custody").check_retention(output, MAX_RETAINED)
    except BaseException:
        debit_path = output / "invocations.jsonl"
        debits = [json.loads(row) for row in debit_path.read_text().splitlines()] if debit_path.exists() else []
        save(output / ("apf-cli-failure.json" if args.action == "apf-cli" else "failure.json"),
             dict(status="FAIL_RETAINED_NO_RETRY", action=args.action, traceback=traceback.format_exc(),
                  financial_invocations=sum(r["event"] == "DEBITED_BEFORE_CALL" for r in debits)
                    + int(args.action == "pexec" and (output / "pexec/intent.json").exists()),
                  proposals=sum(r["event"] == "PROPOSAL_DEBITED_BEFORE_ASK" for r in debits),
                  reserved_proposal_slots=12 if args.action == "installed" else 0,
                  reserved_proposal_slots_both_targets=24, retry_authorized=False))
        raise
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
