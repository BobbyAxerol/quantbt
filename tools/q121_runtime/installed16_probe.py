"""Bounded installed consumer, never a build or release certificate.

Run under the parent's admitted -I bootstrap:
    python -I /absolute/installed16_probe.py --target /clean/site \
        --output /new/proof.json --work /new/synthetic-work

Only named public synthetic examples/fixtures are loaded from the checkout.
Production imports must resolve to target, including in the APF CLI subprocess.
The parent owns artifact/member qualification, admission and eventual cleanup.
"""
from __future__ import annotations

import argparse
from collections.abc import Mapping
import contextlib
from dataclasses import asdict, fields, is_dataclass, replace
from datetime import date, datetime
from enum import Enum
import hashlib
import importlib
import importlib.metadata as metadata
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import time
from types import ModuleType
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
MAX_BYTES = 64 * 1024**2
MAX_PROOF_BYTES = 512 * 1024
CORE_DISTRIBUTION = "quantbt-engine"
FINANCIAL_COMPONENT_SCHEMAS = {
    "FINANCIAL_CARRY_SCHEMA_VERSION": 1,
    "FINANCIAL_PRODUCT_SCHEMA_VERSION": 1,
    "FINANCIAL_RISK_SCHEMA_VERSION": 1,
    "ORDER_EXECUTION_SCHEMA_VERSION": 1,
    "LIQUIDITY_EXECUTION_SCHEMA_VERSION": 1,
    "ORDER_ALGORITHMS_SCHEMA_VERSION": 1,
    "PACKAGE_EXECUTION_SCHEMA_VERSION": 1,
    "ORDER_EFFECTIVE_RULES_SCHEMA_VERSION": 1,
    "FUNDING_ENTITLEMENT_HISTORY_SCHEMA_VERSION": 1,
}
EXPECTED_DESCRIPTOR = {
    "request_schema": "quantbt.execution_request.q121.v1",
    "result_schema": "quantbt.execution_result.q121.v1",
    "instrument_schema": "quantbt.instrument_definition.v1",
    "data_schema": "quantbt.data_capability_manifest.v1",
    "numeric_policy": "quantbt.numeric_policy.v1",
    "native_api": "0.4", "core_abi": "0.5",
}
FIXTURES = frozenset({
    "docs/upgrades/q121-13/folder_and_frames_examples.py",
    "docs/upgrades/q121-15/public_example.py",
    "tests/families_q12112/support.py",
    "tests/families_q12112/funding_calendar.py",
    "examples/mode5_diagnostic_handoff.py",
    "examples/mode5_cross_mode_qualification.py",
})


def require(condition, message):
    if not condition:
        raise ValueError(message)


def dumps(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024**2), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canonical(value):
    """Typed arrays retain exact bytes; unavailable report scalars stay explicit."""
    import numpy as np
    import pandas as pd

    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else {"nonfinite": str(value)}
    if isinstance(value, Enum):
        return canonical(value.value)
    if isinstance(value, np.generic):
        return canonical(value.item())
    if isinstance(value, (date, datetime, pd.Timestamp, pd.Timedelta)):
        return value.isoformat()
    if isinstance(value, np.ndarray):
        require(not value.dtype.hasobject, "object arrays require an explicit table schema")
        return dict(dtype=value.dtype.str, shape=list(value.shape),
                    sha256=hashlib.sha256(value.tobytes(order="C")).hexdigest())
    if isinstance(value, pd.DataFrame):
        return canonical(dict(columns=list(value.columns), index=list(value.index),
                              values=value.to_numpy().tolist(), dtypes=list(map(str, value.dtypes))))
    if isinstance(value, pd.Series):
        return canonical(dict(name=value.name, index=list(value.index),
                              values=value.tolist(), dtype=str(value.dtype)))
    if isinstance(value, Mapping):
        require(all(isinstance(k, str) for k in value), "JSON mappings need explicit string keys")
        return {k: canonical(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [canonical(v) for v in value]
    if is_dataclass(value):
        return {field.name: canonical(getattr(value, field.name)) for field in fields(value)}
    raise TypeError(f"unregistered proof value: {type(value).__module__}.{type(value).__name__}")


def digest(value):
    return hashlib.sha256(dumps(canonical(value)).encode()).hexdigest()


def assert_origins(target, checkout=ROOT, *, modules=None):
    target, checkout = Path(target).resolve(), Path(checkout).resolve()
    require(not target.is_relative_to(checkout), "installed target must be outside checkout")
    origins = {}
    for name, module in list((sys.modules if modules is None else modules).items()):
        if name.split(".")[0] not in {"quantbt", "_quantbt_native", "quantbt_native"}:
            continue
        locations = list(getattr(module, "__path__", ()))
        filename = getattr(module, "__file__", None)
        if filename:
            locations.append(filename)
        spec_origin = getattr(getattr(module, "__spec__", None), "origin", None)
        if spec_origin and spec_origin not in {"built-in", "frozen"}:
            locations.append(spec_origin)
        require(bool(locations), f"unverifiable production module: {name}")
        for location in locations:
            path = Path(location).resolve()
            require(path.is_relative_to(target) and not path.is_relative_to(checkout),
                    f"production import outside target: {name}: {path}")
        if filename:
            path = Path(filename).resolve()
            origins[name] = dict(path=str(path), sha256=digest_file(path))
    return origins


def bootstrap(target, checkout=ROOT, *, search_paths=None):
    """Keep the admitted dependency environment, never checkout import roots."""
    target, checkout = Path(target).resolve(strict=True), Path(checkout).resolve(strict=True)
    assert_origins(target, checkout)
    paths = sys.path if search_paths is None else search_paths
    clean = [str(Path(p).resolve()) for p in paths
             if p and not Path(p).resolve().is_relative_to(checkout)
             and Path(p).resolve() != target]
    sys.path[:] = [str(target), *dict.fromkeys(clean)]
    sys.dont_write_bytecode = True
    importlib.invalidate_caches()
    return target


def require_versions(core, native, core_version, native_version):
    actual = dict(core_module=core.__version__, core_distribution=core_version,
                  native_module=native.__version__, native_function=native.version(),
                  native_distribution=native_version,
                  native_api=native.api_version(), core_abi=native.core_abi_version())
    expected = dict(core_module="1.2.1", core_distribution="1.2.1", native_module="0.4.4",
                    native_function="0.4.4", native_distribution="0.4.4",
                    native_api="0.4", core_abi="0.5")
    require(actual == expected, f"installed version/API/ABI mismatch: {actual}")
    return actual


def validate_descriptor(native):
    """Canonical-envelope validator contract, not an implemented-reader claim."""
    method = getattr(native, "q121_boundary_descriptor", None)
    require(callable(method), "SCHEMA_HANDSHAKE_REQUIRED: no Q121 native descriptor")
    value = method()
    require(isinstance(value, dict) and set(value) == {*EXPECTED_DESCRIPTOR, "required_capabilities"},
            "INVALID_NATIVE_DESCRIPTOR: every independent schema/API/ABI is required")
    for key, expected in EXPECTED_DESCRIPTOR.items():
        require(value[key] == expected, f"SCHEMA_VERSION_MISMATCH: {key}: {value[key]}")
    caps = value["required_capabilities"]
    require(isinstance(caps, (list, tuple)) and all(isinstance(c, str) for c in caps)
            and len(caps) == len(set(caps)) and "q121.numeric.v1" in caps,
            "MISSING_NATIVE_CAPABILITY: q121.numeric.v1 (or malformed capability roster)")
    return value


def validate_financial_transport(native, expected_product_descriptor):
    require(callable(getattr(native, "run_financial_account_v1", None)),
            "native financial-account request v1 entrypoint missing")
    schemas = {name: getattr(native, name, None) for name in FINANCIAL_COMPONENT_SCHEMAS}
    for name, expected in FINANCIAL_COMPONENT_SCHEMAS.items():
        require(type(schemas[name]) is int and schemas[name] == expected,
                f"native financial component schema mismatch: {name}: {schemas[name]}")
    method = getattr(native, "product_descriptor", None)
    require(callable(method), "native product_descriptor missing")
    actual = method()
    require(isinstance(actual, dict) and actual == expected_product_descriptor,
            "native product descriptor differs from core native_runtime_product_descriptor")
    return dict(entrypoint="run_financial_account_v1", component_schemas=schemas,
                product_descriptor=actual,
                product_descriptor_sha256=hashlib.sha256(dumps(actual).encode()).hexdigest(),
                expected_product_descriptor_sha256=hashlib.sha256(dumps(expected_product_descriptor).encode()).hexdigest())


def canonical_reader_status(native, request, negotiate):
    """An absent canonical reader must reject, never borrow transport capability."""
    method = getattr(native, "q121_boundary_descriptor", None)
    if method is None:
        try:
            negotiate(request, native)
        except ValueError as error:
            require(getattr(error, "code", None) == "SCHEMA_HANDSHAKE_REQUIRED",
                    f"absent canonical reader returned unexpected rejection: {error}")
            return dict(status="NOT_SUPPORTED", native_reader="canonical_execution_envelope",
                        descriptor_present=False, rejection_code=error.code,
                        rejection_message=str(error), request_schema=request.request_schema,
                        financial_transport_capability_inferred=False)
        raise ValueError("absent canonical native reader was accepted")
    require(callable(method), "canonical native descriptor is not callable")
    fingerprint = negotiate(request, native)
    require(fingerprint == request.fingerprint, "typed canonical negotiation fingerprint mismatch")
    return dict(status="SUPPORTED", native_reader="canonical_execution_envelope",
                descriptor_present=True, descriptor=method(), handshake_fingerprint=fingerprint)


def extreme_interval_proof(interval):
    expected = math.log(1e-200) - math.log(1e200)
    require(interval.log_return is not None and math.isfinite(interval.log_return)
            and interval.log_return == expected, "installed exact_interval lost finite log difference")
    require(interval.log_reason is None, "installed positive exact_interval acquired a log reason")
    proof = dict(api="quantbt.metrics.reporting.flow_units.exact_interval",
                 inputs=[1, 1e200, 1e-200, []], log_return=interval.log_return,
                 expected_log_return=expected, log_reason=interval.log_reason,
                 absolute_error=abs(interval.log_return - expected))
    return {**proof, "sha256": hashlib.sha256(dumps(proof).encode()).hexdigest()}


def installation_identity(target, checkout=ROOT):
    import quantbt
    import _quantbt_native as native
    from quantbt import BoundaryHandshakeV1
    from quantbt.contracts.compatibility import require_native_boundary
    from quantbt.core.product_contracts import (
        native_runtime_product_descriptor, require_native_package_pair,
        validate_native_runtime_product_descriptor,
    )
    from quantbt.metrics.reporting.flow_units import exact_interval

    distributions = {}
    for name in (CORE_DISTRIBUTION, "quantbt-native"):
        dist = metadata.distribution(name)
        require(Path(dist.locate_file("")).resolve() == Path(target).resolve(),
                f"distribution outside target: {name}")
        files = [dist.locate_file(p) for p in (dist.files or ())
                 if str(p).endswith(".dist-info/METADATA")]
        require(len(files) == 1, f"unverifiable distribution metadata: {name}")
        require(Path(files[0]).resolve().is_relative_to(Path(target).resolve()), "metadata escaped target")
        distributions[name] = dict(version=dist.version, metadata_path=str(files[0]),
                                   metadata_sha256=digest_file(files[0]))
    versions = require_versions(quantbt, native, distributions[CORE_DISTRIBUTION]["version"],
                                distributions["quantbt-native"]["version"])
    transport = validate_financial_transport(native, native_runtime_product_descriptor())
    pair = require_native_package_pair(versions["core_module"], versions["native_module"])
    validate_native_runtime_product_descriptor(transport["product_descriptor"], pair=pair)
    canonical_reader = canonical_reader_status(native, BoundaryHandshakeV1(), require_native_boundary)
    interval = extreme_interval_proof(exact_interval(1, 1e200, 1e-200, ()))
    origins = assert_origins(target, checkout)
    require(any(Path(v["path"]).suffix in {".so", ".pyd"} for k, v in origins.items()
                if k.split(".")[0] == "_quantbt_native"), "native extension origin missing")
    return dict(versions=versions, distributions=distributions, financial_transport=transport,
                canonical_native_reader=canonical_reader, exact_interval=interval, origins=origins)


def load_fixture(checkout, relative, name, sources):
    """Load a named fixture file, without adding any checkout directory to sys.path."""
    require(relative in FIXTURES, f"unregistered fixture: {relative}")
    path = (Path(checkout) / relative).resolve(strict=True)
    require(path.is_relative_to(Path(checkout).resolve()), "fixture symlink escaped checkout")
    require(name not in sys.modules, f"fixture module name already in use: {name}")
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    sources[relative] = dict(path=str(path), sha256=digest_file(path))
    return module


def numeric_proof(actual, expected, *, atol=0.0):
    import numpy as np

    a, b = np.asarray(actual), np.asarray(expected)
    require(a.shape == b.shape, "numeric shape mismatch")
    np.testing.assert_allclose(a, b, atol=atol, rtol=0, equal_nan=True)
    finite = np.isfinite(a) & np.isfinite(b)
    return dict(actual=canonical(a), expected=canonical(b), atol=atol, rtol=0,
                max_abs_error=float(np.max(np.abs(a[finite] - b[finite]))) if finite.any() else 0.,
                equal_nan=True)


def inspect_export(path):
    path = Path(path)
    require(path.is_file() and path.stat().st_size > 100, f"missing/empty export: {path}")
    payload = path.read_bytes()
    result = dict(path=str(path.resolve()), bytes=len(payload), sha256=hashlib.sha256(payload).hexdigest())
    if path.suffix.lower() == ".png":
        import numpy as np
        from PIL import Image

        with Image.open(path) as image:
            pixels = np.asarray(image.convert("RGB"))
        require(float(pixels.std()) > 1., f"blank PNG: {path}")
        result.update(shape=list(pixels.shape), pixel_std=float(pixels.std()))
    elif path.suffix.lower() == ".svg":
        root = ET.fromstring(payload)
        require(root.tag.endswith("}svg") and len(list(root.iter())) > 20, f"empty SVG: {path}")
        result.update(width=root.attrib.get("width"), height=root.attrib.get("height"),
                      elements=len(list(root.iter())))
    elif path.suffix.lower() == ".pdf":
        require(payload.startswith(b"%PDF-") and b"%%EOF" in payload[-1024:], f"invalid PDF: {path}")
    else:
        raise ValueError(f"unregistered export format: {path.suffix}")
    return result


def inspect_artists(first, expected_view):
    """Compare the actual artists with each page's canonical series, not just labels."""
    import numpy as np

    expected_digest = digest(expected_view)
    pages, keys, comparisons = [], set(), 0
    for figure in first.quantbt_pages:
        require(digest(figure.quantbt_view) == expected_digest, "artist source view changed")
        figure.canvas.draw()
        pixels = np.asarray(figure.canvas.buffer_rgba())
        require(float(pixels.std()) > 1., "blank canonical canvas")
        axes = [a for a in figure.axes if a.get_visible()]
        tiles = figure.quantbt_layout.tiles
        require(len(axes) == len(tiles), "page axes/tile mismatch")
        for axis, tile in zip(axes, tiles, strict=True):
            require(axis.quantbt_source_key == tile.source_key, "wrong artist panel origin")
            keys.add(tile.source_key)
            if tile.facts:
                require(axis.quantbt_fact_rows == tile.facts, "table facts changed")
                table = next(iter(axis.tables))
                for i, fact in enumerate(tile.facts, 1):
                    require(table[i, 0].get_text().get_text() == fact.key
                            and table[i, 1].get_text().get_text() == fact.value, "table artist differs")
                comparisons += len(tile.facts)
                continue
            series = tile.panel.series
            if not series or not any(s.valid.any() for s in series):
                continue
            times = np.unique(np.concatenate([s.x for s in series])) if series[0].clock == "time" else None
            line, scatter, bar = 0, 0, 0
            for s in series:
                x = s.x
                if times is not None:
                    x = s.x - int(times[0]) if int(times[-1]) - int(times[0]) <= 2**53 else np.searchsorted(times, s.x)
                y = np.where(s.valid, s.y, np.nan)
                if s.kind in {"line", "step"}:
                    artist = axis.lines[line]
                    numeric_proof(artist.get_xdata(), x)
                    numeric_proof(artist.get_ydata(), y)
                    line += 1
                elif s.kind == "scatter":
                    offsets = axis.collections[scatter].get_offsets()
                    numeric_proof(offsets[:, 0][s.valid], x[s.valid])
                    numeric_proof(offsets[:, 1][s.valid], y[s.valid])
                    require(np.array_equal(np.ma.getmaskarray(offsets)[:, 1], ~s.valid), "scatter gaps changed")
                    scatter += 1
                else:
                    bars = axis.patches[bar:bar + len(y)]
                    numeric_proof([p.get_x() + p.get_width()/2 for p in bars], x, atol=1e-12)
                    numeric_proof([p.get_height() for p in bars], y)
                    bar += len(y)
                comparisons += len(y)
        pages.append(dict(page=figure.quantbt_page_number, shape=list(pixels.shape),
                          pixel_std=float(pixels.std())))
    require({p.key for p in expected_view.panels} <= keys, "canonical panel missing from pages")
    return dict(view_sha256=expected_digest, pages=pages, panel_keys=sorted(keys),
                compared_values_or_facts=comparisons, numeric_rtol=0,
                bar_center_atol=1e-12, other_numeric_atol=0)


def render_exports(name, plot, view, work, *, max_bytes=MAX_BYTES):
    import matplotlib.pyplot as plt

    rows = []
    for theme in ("light", "dark"):
        for extension in ("png", "svg", "pdf"):
            path = Path(work) / f"{name}-{theme}.{extension}"
            started = time.perf_counter_ns()
            first = plot(theme, path)
            elapsed = time.perf_counter_ns() - started
            try:
                artists = inspect_artists(first, view)
                exports = [inspect_export(p) for p in first.quantbt_export_paths]
                require(bool(exports), "result API did not export any pages")
                require(sum(p.stat().st_size for p in Path(work).rglob("*") if p.is_file()) <= max_bytes,
                        "consumer retained-work budget exceeded; outputs retained")
                rows.append(dict(theme=theme, format=extension, render_export_ns=elapsed,
                                 artists=artists, files=exports))
            finally:
                for figure in first.quantbt_pages:
                    plt.close(figure)
                    figure.clear()
    return rows


def financial_snapshot(result):
    if hasattr(result, "native"):
        n = result.native
        return dict(nav=n.nav, balance_keys=n.balance_keys, balance_counts=n.balance_counts,
                    position_lots=n.position_lots,
                    fills=n.order_execution.original_fill_count,
                    fee_counts=n.order_execution.report_fee_counts)
    snapshot = {name: getattr(result, name) for name in ("equity", "returns", "positions")}
    for name in ("fees", "funding"):
        snapshot[name] = (dict(status="RETAINED", values=getattr(result, name)) if hasattr(result, name)
                          else dict(status="NOT_RETAINED"))
    return snapshot


def _write_report(path, value):
    payload = dumps(canonical(value)).encode()
    with Path(path).open("xb") as stream:
        stream.write(payload)
    return dict(path=str(Path(path).resolve()), bytes=len(payload), sha256=hashlib.sha256(payload).hexdigest())


def financial_consumers(checkout, work, sources):
    package = "_q12116_family_fixtures"
    require(package not in sys.modules, "consumer requires a fresh fixture namespace")
    namespace = ModuleType(package)
    namespace.__path__ = []
    sys.modules[package] = namespace
    support = load_fixture(checkout, "tests/families_q12112/support.py", package + ".support", sources)
    fixtures = load_fixture(checkout, "tests/families_q12112/funding_calendar.py", package + ".funding_calendar", sources)
    from quantbt.viz.domain_views import build_domain_view

    rows = {}
    cases = (("financed_carry", fixtures.carry_round_trip(financed=True), "spot_perp_cash_carry", 98_800, [0], 988.),
             ("calendar_roll", fixtures.calendar_expiry(as_of=44, roll=True), "calendar_spread", 100_700, [0, 0, -1], 1007.))
    for name, request, family, cash, lots, nav in cases:
        started = time.perf_counter_ns()
        result = support.run(request, family=family)
        compute_ns = time.perf_counter_ns() - started
        before = digest(financial_snapshot(result))
        balances = support.balances(result)
        proof = dict(cash=numeric_proof(balances[(0, 0)], (cash, 0, 0, 0, 0, 0, 0)),
                     position_lots=numeric_proof(result.native.position_lots, lots),
                     fills=numeric_proof(result.native.order_execution.original_fill_count, 4),
                     nav=numeric_proof(result.nav, nav, atol=1e-10))
        if name == "financed_carry":
            proof["fees"] = numeric_proof(result.native.order_execution.report_fee_counts, [200, 200, 210, 210])
        started = time.perf_counter_ns()
        report = result.summary()
        report_file = _write_report(work / f"{name}-report.json", report)
        report_ns = time.perf_counter_ns() - started
        view = build_domain_view(result, preset="financial")
        exports = render_exports(name, lambda theme, path: result.quick_plot(
            view="canonical", preset="financial", theme=theme, export=path, figsize=(14, 9)), view, work)
        require(digest(financial_snapshot(result)) == before, "financial output mutated by reporting")
        rows[name] = dict(api="QuantBTEndpoint.arbitrage.simulate(financial_request=...)",
                          family=family, request_sha256=digest(request), numeric=proof,
                          financial_before_sha256=before, financial_after_sha256=digest(financial_snapshot(result)),
                          summary=report_file, compute_ns=compute_ns, report_ns=report_ns, exports=exports)
    return rows


def apf_consumer(target, checkout, work, sources):
    from quantbt import APFPlan, DirectoryEvidenceSource, InMemoryEvidenceSource, QuantBTDiagnostics

    example = load_fixture(checkout, "docs/upgrades/q121-13/folder_and_frames_examples.py", "_q12116_apf_example", sources)
    started = time.perf_counter_ns()
    example_proof = example.run_example(work / "apf-example")
    bundle = example.example_bundle()
    plan = APFPlan(**{**example_proof["plan"], "allowed_roles": tuple(example_proof["plan"]["allowed_roles"])})
    frame_service = QuantBTDiagnostics(InMemoryEvidenceSource((bundle,)))
    folder_service = QuantBTDiagnostics(DirectoryEvidenceSource(work / "apf-example/archive"))
    try:
        a = frame_service.apf(runs=(bundle.manifest.key,), plan=plan)
        b = folder_service.apf(runs=(bundle.manifest.key,), plan=plan)
        require(a.to_json() == b.to_json(), "APF folder/frame canonical mismatch")
        compute_ns = time.perf_counter_ns() - started
        args = ["--root", str(work / "apf-example/archive"), "--plan", str(work / "apf-example/plan.json"),
                "--run", dumps(asdict(bundle.manifest.key)), "--output", str(work / "apf-cli-report")]
        command = [sys.executable, "-I", str(Path(__file__).resolve()), "--target", str(target),
                   "--checkout", str(checkout), "--search-paths", dumps(sys.path), "--cli-request", dumps(args)]
        started = time.perf_counter_ns()
        completed = subprocess.run(command, cwd=work, capture_output=True, text=True, timeout=120, check=True)
        cli_ns = time.perf_counter_ns() - started
        require(len(completed.stdout.encode()) <= MAX_PROOF_BYTES, "CLI stdout budget exceeded")
        cli = json.loads(completed.stdout)
        require(cli["result"] == json.loads(a.to_json()), "APF CLI/folder/frame numeric mismatch")
        saved = work / "apf-cli-report/report.json"
        require(json.loads(saved.read_text()) == cli["result"], "CLI exported report differs")
        metrics = a.to_dict()["series"][0]["panel"]["metrics"]
        proof = dict(total_return=numeric_proof(metrics["total_return"]["value"], .1, atol=1e-12),
                     physical_funds_growth=numeric_proof(metrics["physical_funds_growth"]["value"], .65, atol=1e-12))
        from quantbt.viz.domain_views import build_domain_view

        before = a.to_json()
        exports = render_exports("apf", lambda theme, path: a.plot(view="canonical", theme=theme,
            export=path, figsize=(14, 9)), build_domain_view(a, preset="apf"), work)
        require(a.to_json() == before, "APF rendering mutated canonical result")
        require(frame_service.work["financial_replays"] == folder_service.work["financial_replays"] == 0,
                "return-only APF replayed finance")
        return dict(example=example_proof, result_id=a.identity, canonical_sha256=hashlib.sha256(before.encode()).hexdigest(),
                    numeric=proof, cli_command=command, cli_installation=cli["installation"],
                    cli_stdout_sha256=hashlib.sha256(completed.stdout.encode()).hexdigest(),
                    cli_stderr_sha256=hashlib.sha256(completed.stderr.encode()).hexdigest(),
                    cli_report_sha256=digest_file(saved), cli_ns=cli_ns, compute_ns=compute_ns,
                    frame_work=dict(frame_service.work), folder_work=dict(folder_service.work), exports=exports)
    finally:
        frame_service.clear()
        folder_service.clear()


def account_consumer(checkout, work, sources):
    import matplotlib.pyplot as plt
    from quantbt.viz.domain_views import build_domain_view

    example = load_fixture(checkout, "docs/upgrades/q121-15/public_example.py", "_q12116_account_example", sources)
    started = time.perf_counter_ns()
    result, figures = example.example(work / "account-example")
    example_ns = time.perf_counter_ns() - started
    for figure in figures:
        for page in figure.quantbt_pages:
            plt.close(page)
            page.clear()
    before = digest(financial_snapshot(result))
    require(result.positions.abs().to_numpy().sum() > 0 and result.fees.sum() > 0,
            "public account example did not execute fee-bearing positions")
    started = time.perf_counter_ns()
    report_file = _write_report(work / "account-report.json", result.full_report())
    report_ns = time.perf_counter_ns() - started
    exports = render_exports("account", lambda theme, path: result.quick_plot(view="canonical", preset="account",
        theme=theme, export=path, figsize=(14, 9)), build_domain_view(result, preset="account"), work)
    require(before == digest(financial_snapshot(result)), "account rendering changed finance")
    return dict(example_compute_and_export_ns=example_ns, report_ns=report_ns, report=report_file,
                financial_before_sha256=before, financial_after_sha256=digest(financial_snapshot(result)), exports=exports)


def completed_report_rights(access, witness, runtime, ready_ns):
    first = (runtime.get("chronology") or {}).get("first_trial_ns")
    require(ready_ns >= witness.ready_ns and (first is None or ready_ns >= first),
            "completed result reporting cannot predate its input or first trial")
    return (replace(access, purpose="diagnostic", cutoff_ns=max(access.cutoff_ns, ready_ns)),
            replace(witness, ready_ns=ready_ns))


def mode5_consumer(checkout, work, sources):
    import numpy as np
    from quantbt.diagnostics import AccessPolicy, AccessWitness, ResearchDecisionReport
    from quantbt.viz.domain_research import build_research_view
    from quantbt.viz.domain_views import build_domain_view

    require("examples" not in sys.modules, "preloaded examples package is not an isolated consumer")
    namespace = ModuleType("examples")
    namespace.__path__ = []
    sys.modules["examples"] = namespace
    load_fixture(checkout, "examples/mode5_diagnostic_handoff.py", "examples.mode5_diagnostic_handoff", sources)
    fixture = load_fixture(checkout, "examples/mode5_cross_mode_qualification.py", "_q12116_cross_mode", sources)
    started = time.perf_counter_ns()
    outcome = fixture.run_demo(work / "cross-mode", donor_folds=(0,))
    compute_ns = time.perf_counter_ns() - started
    observed = outcome["summary"]
    require(observed["observed_proposals"] == 12
            and 0 < observed["observed_financial_invocations"] <= 23,
            "cross-mode work exceeded registered public-example budget")
    require(observed["challenger_warm_start_attempts"] == 1
            and observed["challenger_attempts"] == 4, "donor was not actually evaluated in-budget")
    require(observed["sampler_cutoff_authority"] == "sealed_mode5_selection_policy",
            "donor cutoff authority changed")
    current = outcome["challenger"]
    completed = outcome["completed"]["challenger"]
    result = completed["result"]
    wf = result.metadata["walk_forward"]
    runtime = wf["mode5_diagnostics_first"]
    require(runtime["status"] == "SELECTED_REPLAY_VERIFIED", "Mode5 selected replay not verified")
    decision = completed["context"].decision
    original_witness = AccessWitness(**current["binding"].data["continuous"]["witness"])
    # The completed result is later evidence than the pre-search input binding.
    # These rights authorize only this retrospective report, never search reuse.
    access, witness = completed_report_rights(current["access"], original_witness, runtime, time.time_ns())
    started = time.perf_counter_ns()
    report = ResearchDecisionReport.mode5(decision, access=access, witness=witness, source_ref="public-synthetic")
    before = report.to_json(private=True, detail=True)
    report_file = _write_report(work / "mode5-report.json", json.loads(before))
    winner = outcome["winner"]
    winner_data = winner.to_dict(private=True)
    require(winner_data["baseline"]["status"] == "SOURCE_BOUND_SELECTED_PATHS", "winner baseline not source-bound")
    winner_file = _write_report(work / "winner-report.json", winner_data)
    with (work / "winner-report.md").open("x", encoding="utf-8") as stream:
        stream.write(winner.to_markdown(private=True))
    starts = current["binding"].data["warm_start"]
    require(len(starts) == 1 and runtime["trial_ledger"][0]["state"] == "COMPLETE"
            and runtime["trial_ledger"][0]["effective_params"] == starts[0]["params"],
            "first donor point was not a fresh COMPLETE trial")
    donor_file = _write_report(work / "donor-plan.json", current["donors"].to_dict())
    report_ns = time.perf_counter_ns() - started
    view = build_research_view(report, access=access)
    summary = report.to_dict(private=True)["summary"]["environments"]
    utility = next(p for p in view.panels if p.key == "utility")
    numeric = numeric_proof(utility.series[0].y, [r["utility"]["value"] for r in summary])
    require(next(p for p in view.panels if p.key == "independent_oos").status == "UNAVAILABLE",
            "full-development fixture acquired an independent OOS claim")
    financial_before = digest(financial_snapshot(result))
    exports = render_exports("mode5-report", lambda theme, path: report.plot(access=access,
        theme=theme, export=path, figsize=(14, 9)), view, work)
    wfo_exports = render_exports("wfo", lambda theme, path: result.quick_plot(view="canonical", preset="wfo",
        theme=theme, export=path, figsize=(14, 9)), build_domain_view(result, preset="wfo"), work)
    require(np.abs(result.positions.to_numpy()).sum() > 0, "Mode5 fixture never held positions")
    require(report.to_json(private=True, detail=True) == before, "Mode5 report changed during plotting")
    require(digest(financial_snapshot(result)) == financial_before, "WFO plotting changed finance")
    return dict(status=runtime["status"], work=observed, report_id=report.identity,
                selected_params=wf["best_trial"]["params"], utility_numeric=numeric,
                financial_before_sha256=financial_before, financial_after_sha256=digest(financial_snapshot(result)),
                report=report_file, winner_report=winner_file, donor_plan=donor_file,
                winner_markdown_sha256=digest_file(work / "winner-report.md"),
                fresh_donor_params=starts[0]["params"],
                compute_ns=compute_ns, report_ns=report_ns, exports=exports, wfo_exports=wfo_exports,
                validation_scope="SYNTHETIC_FULL_DEVELOPMENT_NOT_INDEPENDENT_OOS")


def run_probe(*, target, output, work, checkout=ROOT):
    """Reusable parent entry point; errors propagate and no PASS proof is written."""
    target = bootstrap(target, checkout)
    checkout, output, work = Path(checkout).resolve(), Path(output).absolute(), Path(work).absolute()
    require(not output.exists() and not output.is_symlink(), "proof output must be new")
    require(not work.exists() and not work.is_symlink(), "work directory must be new")
    require(not work.resolve().is_relative_to(target) and not output.resolve().is_relative_to(target),
            "consumer output must not modify installed target")
    require(output.parent.is_dir() and work.parent.is_dir(), "parent must provision output/work parents")
    for parent in (work.parent, output.parent):
        stat = os.statvfs(parent)
        require(stat.f_bavail * stat.f_frsize >= 5 * 1024**3 + MAX_BYTES,
                "consumer needs 5GiB disk headroom beyond its 64MiB retained ceiling")
        require(stat.f_favail >= 1024, "insufficient consumer inode headroom")
    identity = installation_identity(target, checkout)
    work.mkdir()
    os.environ.setdefault("MPLCONFIGDIR", str(work / "mplconfig"))
    import matplotlib
    matplotlib.use("Agg", force=True)
    from matplotlib import font_manager

    started = time.perf_counter_ns()
    sources = {}
    sections = {}
    for name, call in (("financial", lambda: financial_consumers(checkout, work, sources)),
                       ("apf", lambda: apf_consumer(target, checkout, work, sources)),
                       ("account", lambda: account_consumer(checkout, work, sources)),
                       ("mode5", lambda: mode5_consumer(checkout, work, sources))):
        sections[name] = call()
    final_identity = installation_identity(target, checkout)
    for name, origin in identity["origins"].items():
        require(final_identity["origins"][name] == origin, "installed module changed during probe")
    for source in sources.values():
        require(digest_file(source["path"]) == source["sha256"], "fixture source changed during probe")
    files = [p for p in work.rglob("*") if p.is_file()]
    retained_bytes = sum(p.stat().st_size for p in files)
    require(retained_bytes <= MAX_BYTES, "consumer retained-work budget exceeded")
    font = Path(font_manager.findfont("DejaVu Sans"))
    proof = dict(schema="quantbt.q12116.installed_consumer.v1", status="PASS_BOUNDED_SYNTHETIC_CONSUMER",
        target=str(target), work=str(work), installation=final_identity, sources=sources, sections=sections,
        environment=dict(python=sys.version, executable=sys.executable, platform=platform.platform(),
            matplotlib=matplotlib.__version__, backend=matplotlib.get_backend(),
            font=dict(path=str(font), sha256=digest_file(font)), sys_path=list(sys.path),
            threads={k: os.environ.get(k) for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS")}),
        resources=dict(wall_ns=time.perf_counter_ns()-started,
            peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
            retained_bytes=retained_bytes, retained_limit_bytes=MAX_BYTES, files=len(files),
            timing_scope="single descriptive execution; render_export_ns includes real result API exports, not parity inspection"),
        limitations=["Synthetic fixtures only; no observed-market, calibration, profitability or release certificate.",
            "Parent separately qualifies exact wheel/sdist origins and artifact members.",
            "Local interpreter/platform only; no remote matrix or human visual review.",
            "Rendering/export timings are overhead observations, not a speedup or performance gate.",
            "Work and failed outputs are retained; parent owns guarded execution and cleanup."])
    payload = dumps(canonical(proof)).encode()
    require(len(payload) <= MAX_PROOF_BYTES, "JSON proof budget exceeded")
    with output.open("xb") as stream:
        stream.write(payload + b"\n")
    return proof


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", required=True)
    parser.add_argument("--output")
    parser.add_argument("--work")
    parser.add_argument("--checkout", default=str(ROOT))
    parser.add_argument("--search-paths", help=argparse.SUPPRESS)
    parser.add_argument("--cli-request", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.cli_request is not None:
        bootstrap(args.target, args.checkout, search_paths=json.loads(args.search_paths))
        installation_identity(args.target, args.checkout)
        from quantbt.diagnostics.apf.__main__ import main as apf_main

        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            require(apf_main(json.loads(args.cli_request)) == 0, "installed APF CLI failed")
        print(dumps(dict(result=json.loads(stream.getvalue()),
                         installation=installation_identity(args.target, args.checkout))))
        return 0
    if args.output is None or args.work is None:
        parser.error("--output and --work are required for the consumer")
    proof = run_probe(target=args.target, output=args.output, work=args.work, checkout=args.checkout)
    print(dumps(dict(status=proof["status"], output=str(Path(args.output).absolute()),
                     proof_sha256=digest_file(args.output), retained_bytes=proof["resources"]["retained_bytes"])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
