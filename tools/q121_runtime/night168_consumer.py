"""N05 receipt-bound installed proof, launched only by the admitted driver.

Use the existing interpreter with -I -B and explicit --receipt,
--receipt-sha256, --target, --output and --work absolute paths. This is not an
execution grant: N05 remains held until final source is separately qualified.

The older financial_consumers/account_consumer assert or plot before durable
full-output persistence. Their exact synthetic recipes are reproduced below;
their identity, fixture and numeric helpers are reused, not run_probe, Mode5,
family-roster runners, optimizers or any private source.
"""
from __future__ import annotations

import argparse
from collections.abc import Mapping
import contextlib
from dataclasses import fields, is_dataclass
from datetime import date, datetime, timedelta
from enum import Enum
import base64
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import sys
import sysconfig
import time
import traceback
from types import ModuleType

ROOT = Path(__file__).resolve().parents[2]
MAX_RETAINED_BYTES = 32 * 1024**2
ROSTER = ("financed_carry", "calendar_roll", "account")


def full_value(value):
    """Retain actual typed buffers/tables, not the older probe's array digests."""
    import numpy as np
    import pandas as pd

    if value is pd.NA or value is pd.NaT:
        return {"pandas_null": "NA" if value is pd.NA else "NaT"}
    if isinstance(value, Enum):
        return dict(enum=type(value).__qualname__, value=full_value(value.value))
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else {"nonfinite": str(value)}
    if isinstance(value, np.generic):
        return full_value(value.item())
    if isinstance(value, (datetime, date, pd.Timestamp, pd.Timedelta)):
        return {"type": type(value).__name__, "iso8601": value.isoformat()}
    if isinstance(value, timedelta):
        return dict(days=value.days, seconds=value.seconds, microseconds=value.microseconds)
    if isinstance(value, np.ndarray):
        result = dict(dtype=value.dtype.str, dtype_description=value.dtype.descr, shape=list(value.shape))
        if value.dtype.hasobject:
            result["items"] = [full_value(v) for v in value.flat]
        else:
            payload = value.tobytes(order="C")
            result.update(order="C", bytes_base64=base64.b64encode(payload).decode("ascii"),
                          sha256=hashlib.sha256(payload).hexdigest())
        return result
    if isinstance(value, pd.DataFrame):
        return dict(type="DataFrame", index=full_value(value.index), columns=full_value(value.columns),
                    dtypes=[str(d) for d in value.dtypes],
                    data=[full_value(value.iloc[:, i].to_numpy()) for i in range(value.shape[1])])
    if isinstance(value, pd.Series):
        return dict(type="Series", name=full_value(value.name), index=full_value(value.index),
                    dtype=str(value.dtype), data=full_value(value.to_numpy()))
    if isinstance(value, pd.Index):
        return dict(type=type(value).__name__, names=full_value(list(value.names)),
                    dtype=str(value.dtype), data=full_value(value.to_numpy()))
    if isinstance(value, Mapping):
        if all(isinstance(k, str) for k in value):
            return {k: full_value(v) for k, v in value.items()}
        return {"mapping_items": [[full_value(k), full_value(v)] for k, v in value.items()]}
    if isinstance(value, (tuple, list)):
        return [full_value(v) for v in value]
    if isinstance(value, (bytes, bytearray, memoryview)):
        return {"bytes_base64": base64.b64encode(bytes(value)).decode("ascii")}
    if isinstance(value, Path):
        return str(value)
    if is_dataclass(value):
        return {field.name: full_value(getattr(value, field.name)) for field in fields(value)}
    if type(value).__module__.split(".")[0] == "_quantbt_native":
        captured, errors = {}, {}
        for name in sorted(n for n in dir(value) if not n.startswith("_")):
            try:
                item = getattr(value, name)
                if callable(item):
                    if name != "risk_summary":
                        continue
                    item = item()
                captured[name] = full_value(item)
            except Exception:
                errors[name] = traceback.format_exc()
        return dict(native_type=type(value).__module__ + "." + type(value).__qualname__,
                    native_fields=captured, native_capture_errors=errors)
    raise TypeError("unregistered complete-output value: " + type(value).__module__ + "." + type(value).__qualname__)


def capture_incomplete(value):
    if isinstance(value, dict):
        return bool(value.get("native_capture_errors")) or any(capture_incomplete(v) for v in value.values())
    if isinstance(value, list):
        return any(capture_incomplete(v) for v in value)
    return False


def retain_result(package, work, label, result):
    """Save independent top-level fields even if another field cannot serialize."""
    root = work / (label + "-full-output")
    root.mkdir()
    names = [f.name for f in fields(result)] if is_dataclass(result) else []
    package.require(bool(names), "result must expose declared complete-output fields")
    # Backtest result implementations may attach additional public audit tables.
    names = sorted(set(names) | {n for n in getattr(result, "__dict__", {}) if not n.startswith("_")})
    retained, errors = {}, {}
    for ordinal, name in enumerate(names):
        path = root / f"{ordinal:03d}.json"
        try:
            captured = full_value(getattr(result, name))
            package.save(path, dict(field=name, value=captured))
            retained[name] = dict(path=str(path), sha256=package.digest(path))
            if capture_incomplete(captured):
                errors[name] = "native getter/capture errors retained alongside all available fields"
        except BaseException:
            errors[name] = traceback.format_exc()
    package.save(root / "manifest.json", dict(result_type=type(result).__module__ + "." + type(result).__qualname__,
                 fields=retained, errors=errors, status="FULL_OUTPUT_RETAINED" if not errors else "FAIL_RETAINED"))
    package.require(not errors, "incomplete output serialization; do not rerun finance")
    return dict(manifest=str(root / "manifest.json"), sha256=package.digest(root / "manifest.json"))


@contextlib.contextmanager
def retained_stdio(work):
    """Capture Python and native file-descriptor output without truncation."""
    sys.stdout.flush()
    sys.stderr.flush()
    old_out, old_err = os.dup(1), os.dup(2)
    try:
        with (work / "stdout.log").open("xb") as out, (work / "stderr.log").open("xb") as err:
            os.dup2(out.fileno(), 1)
            os.dup2(err.fileno(), 2)
            try:
                yield
            finally:
                sys.stdout.flush()
                sys.stderr.flush()
                os.dup2(old_out, 1)
                os.dup2(old_err, 2)
                out.flush()
                err.flush()
                os.fsync(out.fileno())
                os.fsync(err.fileno())
    finally:
        os.close(old_out)
        os.close(old_err)


class Session:
    """A one-shot, three-intent ledger; there is no retry path."""

    def __init__(self, package, probe, receipt, receipt_path, receipt_hash, target, work):
        self.package, self.probe, self.receipt = package, probe, receipt
        self.receipt_path, self.receipt_hash = receipt_path, receipt_hash
        self.target, self.work = target, work
        self.attempts, self.sources, self.calls = 0, {}, []

    def identity(self):
        p = self.package
        p.require(p.digest(self.receipt_path) == self.receipt_hash, "installation receipt changed")
        p.verify_installed(self.receipt)
        identity = self.probe.installation_identity(self.target, ROOT)
        origins = self.probe.assert_origins(self.target, ROOT)
        for origin in origins.values():
            path = p.canonical(origin["path"], exists=True)
            name = path.relative_to(self.target).as_posix()
            p.require(self.receipt["installed_members"].get(name) == origin["sha256"],
                      "loaded production module is not a sealed installed member")
        identity["origins"] = origins
        return identity

    def call(self, label, request, method, **kwargs):
        p = self.package
        p.require(self.attempts < 3 and label == ROSTER[self.attempts], "unregistered financial call")
        p.require(method.__name__ in {"simulate", "backtest"}
                  and Path(method.__func__.__code__.co_filename).resolve().is_relative_to(self.target),
                  "capture must directly wrap an installed endpoint return")
        identity = self.identity()
        p.save(self.work / (label + "-identity-before.json"), identity)
        request_path = self.work / (label + "-request.json")
        p.save(request_path, full_value(request))
        self.attempts += 1
        # Debit and fsync intent BEFORE the only financial invocation.
        p.save(self.work / (label + "-intent.json"), dict(financial_attempt=self.attempts,
            financial_attempt_ceiling=3, label=label, status="DEBITED_BEFORE_CALL_NO_RETRY",
            endpoint_method=method.__func__.__qualname__,
            request=str(request_path), request_sha256=p.digest(request_path),
            installation_receipt_sha256=self.receipt_hash, optimizer_calls=0))
        started = time.monotonic_ns()
        try:
            result = method(**kwargs)
        except BaseException as error:
            p.save(self.work / (label + "-exception.json"), dict(module=type(error).__module__,
                   type=type(error).__qualname__, message=str(error), traceback=traceback.format_exc()))
            # Preserve any original partial native return attached by the engine;
            # failure is terminal even if that packet cannot be fully serialized.
            for ordinal, (name, value) in enumerate(vars(error).items()):
                p.save(self.work / f"{label}-exception-attribute-{ordinal:03d}.json",
                       dict(attribute=name, value=full_value(value)))
            raise
        elapsed = time.monotonic_ns() - started
        full = retain_result(p, self.work, label, result)
        row = dict(label=label, financial_attempt=self.attempts, compute_ns=elapsed, full_output=full)
        p.save(self.work / (label + "-returned.json"), row)
        self.calls.append(row)
        return result


def load_fixture(session, relative, name):
    p = session.package
    p.require(relative in session.probe.FIXTURES, "unregistered public fixture")
    expected = session.receipt["source_pins"][relative]
    module = p.load_source(ROOT / relative, expected, module_name=name)
    session.sources[relative] = dict(path=str(ROOT / relative), sha256=expected)
    return module


def financial_consumers(session):
    """The same two financial recipes as installed16_probe, with save-first ordering."""
    p, probe = session.package, session.probe
    from quantbt import QuantBTEndpoint

    name = "_q121_n05_family_fixtures"
    p.require(name not in sys.modules, "fresh fixture namespace required")
    namespace = ModuleType(name)
    namespace.__path__ = []
    namespace.__package__ = name
    namespace.__spec__ = importlib.util.spec_from_loader(name, loader=None, is_package=True)
    sys.modules[name] = namespace
    support = load_fixture(session, "tests/families_q12112/support.py", name + ".support")
    fixtures = load_fixture(session, "tests/families_q12112/funding_calendar.py", name + ".funding_calendar")
    cases = (
        ("financed_carry", fixtures.carry_round_trip(financed=True), "spot_perp_cash_carry", 98_800, [0], 988.),
        ("calendar_roll", fixtures.calendar_expiry(as_of=44, roll=True), "calendar_spread", 100_700, [0, 0, -1], 1007.),
    )
    rows = {}
    for label, request, family, cash, lots, nav in cases:
        spec = support.family_spec(request, family)
        endpoint = QuantBTEndpoint.arbitrage(family, spec, input_mode="orders", backend="rust",
            accounting_backend="native_currency_v1", report_level=request.retention)
        result = session.call(label, dict(family=family, financial_request=request),
                              endpoint.simulate, financial_request=request)
        before = probe.digest(probe.financial_snapshot(result))
        p.save(session.work / (label + "-summary.json"), full_value(result.summary()))
        balances = support.balances(result)
        proof = dict(cash=probe.numeric_proof(balances[(0, 0)], (cash, 0, 0, 0, 0, 0, 0)),
            position_lots=probe.numeric_proof(result.native.position_lots, lots),
            fills=probe.numeric_proof(result.native.order_execution.original_fill_count, 4),
            nav=probe.numeric_proof(result.nav, nav, atol=1e-10))
        if label == "financed_carry":
            proof["fees"] = probe.numeric_proof(result.native.order_execution.report_fee_counts, [200, 200, 210, 210])
        p.require(probe.digest(probe.financial_snapshot(result)) == before, "reporting changed original finance")
        p.save(session.work / (label + "-assertions.json"), proof)
        rows[label] = dict(family=family, numeric=proof, financial_sha256=before)
    return rows


def account_consumer(session):
    """Exact public_example.py account recipe, without its pre-return plotting."""
    import numpy as np
    import pandas as pd
    from quantbt import QuantBTEndpoint

    p, probe = session.package, session.probe
    recipe = "docs/upgrades/q121-15/public_example.py"
    session.sources[recipe] = dict(path=str(ROOT / recipe), sha256=p.digest(ROOT / recipe))
    index = pd.date_range("2025-01-01", periods=128, freq="h", tz="UTC")
    close = 100. + np.sin(np.arange(len(index)) / 9.) * 3.
    data = pd.DataFrame(dict(open=close, high=close + 1., low=close - 1., close=close, volume=10_000.), index=index)
    signal = pd.Series(np.where(np.arange(len(index)) % 32 < 16, 1., -1.), index=index)
    config = dict(initial_capital=20_000., leverage=1., alloc_per_trade=.1,
                  fee=.0008, fee_rate=.0004, target_runtime="rust", report_level="audit")
    endpoint = QuantBTEndpoint.pct_equity(**config)
    result = session.call("account", dict(recipe=recipe, endpoint=config, data=data,
                          signal=signal, symbols=["SYNTHETIC"]),
                          endpoint.backtest, data=data, signal=signal, symbols=["SYNTHETIC"])
    before = probe.digest(probe.financial_snapshot(result))
    p.save(session.work / "account-report.json", full_value(result.full_report()))
    p.require(result.positions.abs().to_numpy().sum() > 0 and result.fees.sum() > 0,
              "public account fixture did not execute fee-bearing positions")
    p.require(before == probe.digest(probe.financial_snapshot(result)), "account report changed original finance")
    proof = dict(financial_sha256=before, rows=len(result.equity), fee_bearing_positions=True,
                 recipe_source_sha256=session.sources[recipe]["sha256"], plots="NOT_RUN_MINIMAL_SAVE_FIRST_PROOF")
    p.save(session.work / "account-assertions.json", proof)
    return proof


def apf_consumer(session):
    """Return-only public folder/frame parity, with both results saved first."""
    from quantbt import APFPlan, DirectoryEvidenceSource, InMemoryEvidenceSource, QuantBTDiagnostics
    from quantbt.diagnostics.apf import export_evidence

    p, probe = session.package, session.probe
    example = load_fixture(session, "docs/upgrades/q121-13/folder_and_frames_examples.py",
                           "_q121_n05_apf_example")
    session.identity()
    work = session.work / "apf"
    work.mkdir()
    bundle = example.example_bundle()
    plan = APFPlan(asof_ns=example.YEAR, reporting_currency="USD", risk_numeraire="USD",
                   calendar="UTC_24x7", frequency_ns=None, allowed_roles=("retrospective",))
    p.save(work / "plan.json", full_value(plan))
    frames = QuantBTDiagnostics(InMemoryEvidenceSource((bundle,)))
    folder = None
    try:
        a = frames.apf(runs=(bundle.manifest.key,), plan=plan)
        first = a.to_json()
        p.save(work / "frames-result.json", json.loads(first))
        archive = export_evidence(bundle, work / "archive")
        folder = QuantBTDiagnostics(DirectoryEvidenceSource(archive))
        b = folder.apf(runs=(bundle.manifest.key,), plan=plan)
        second = b.to_json()
        p.save(work / "folder-result.json", json.loads(second))
        counters = dict(frames=dict(frames.work), folder=dict(folder.work))
        p.save(work / "work-counters.json", counters)
        p.require(first == second, "APF folder/frame canonical mismatch")
        metrics = a.to_dict()["series"][0]["panel"]["metrics"]
        numeric = dict(total_return=probe.numeric_proof(metrics["total_return"]["value"], .1, atol=1e-12),
                       physical_funds_growth=probe.numeric_proof(metrics["physical_funds_growth"]["value"], .65, atol=1e-12))
        p.require(frames.work["financial_replays"] == folder.work["financial_replays"] == 0,
                  "return-only APF unexpectedly replayed finance")
        proof = dict(canonical_sha256=hashlib.sha256(first.encode()).hexdigest(), numeric=numeric,
                     counters=counters, financial_calls=0, cli_and_exports="NOT_RUN_MINIMAL_RETURN_ONLY_PROOF")
        p.save(work / "assertions.json", proof)
        return proof
    finally:
        frames.clear()
        if folder is not None:
            folder.clear()


def _canonical(path, *, exists=False):
    path = Path(path)
    if not path.is_absolute() or ".." in path.parts or path.resolve(strict=exists) != path:
        raise ValueError("absolute nonsymlink canonical path required")
    return path


def run_consumer(*, receipt, receipt_sha256, target, output, work):
    """Fail-stop entry point; the final receipt records every debited intent."""
    receipt, target = _canonical(receipt, exists=True), _canonical(target, exists=True)
    output, work = _canonical(output), _canonical(work)
    if (output.exists() or work.exists() or not output.parent.is_dir() or not work.parent.is_dir()
            or output == work or output.is_relative_to(work) or work.is_relative_to(target)
            or output.is_relative_to(target)):
        raise ValueError("new, separately retained output/work paths required")
    if not receipt.is_relative_to(ROOT / ".maturin/q121-16-8"):
        raise ValueError("N05 installation receipt required")
    if output.parent != receipt.parent or work.parent != receipt.parent:
        raise ValueError("consumer outputs must remain in the installation receipt's retained lane")
    work.mkdir()
    started, session, package = time.monotonic_ns(), None, None
    proof, error = {}, None
    with retained_stdio(work):
        try:
            if not sys.flags.isolated or not sys.dont_write_bytecode:
                raise ValueError("consumer must be launched with -I -B")
            raw = receipt.read_bytes()
            if hashlib.sha256(raw).hexdigest() != receipt_sha256:
                raise ValueError("explicit installation receipt SHA256 mismatch")
            installed = json.loads(raw)
            if installed.get("schema") != "quantbt.night.n05.install.v1" or installed.get("status") != "PASS_INSTALLED_BYTES":
                raise ValueError("qualified N05 installation receipt required")
            if installed["target"] != str(target):
                raise ValueError("explicit target differs from receipt")
            helper = ROOT / "tools/q121_runtime/night168_package.py"
            expected = installed["source_pins"]["tools/q121_runtime/night168_package.py"]
            helper_payload = helper.read_bytes()
            if hashlib.sha256(helper_payload).hexdigest() != expected:
                raise ValueError("package helper source pin changed")
            name = "_q121_n05_package_bootstrap"
            spec = importlib.util.spec_from_file_location(name, helper)
            package = importlib.util.module_from_spec(spec)
            sys.modules[name] = package
            exec(compile(helper_payload, str(helper), "exec"), package.__dict__)
            package.require_source_pins(installed["source_pins"])
            package.require(installed["native_sha256"] == package.NATIVE_SHA256, "wrong admitted native artifact")
            package.require(installed["python"] == sys.executable, "use the exact installation interpreter")
            package.require(sys.implementation.name == "cpython" and sys.version_info[:2] == (3, 12),
                            "local CPython 3.12 required")
            package.verify_installed(installed)
            runtime = work / "environment"
            os.environ.clear()
            os.environ.update(package.environment(runtime))
            os.environ.update(MPLBACKEND="Agg", MPLCONFIGDIR=str(runtime / "cache/matplotlib"),
                              NUMBA_CACHE_DIR=str(runtime / "cache/numba"))
            # Claim the installation, not just this output directory: no second
            # invocation can repeat successful accounts using a fresh work path.
            package.save(target.parent / "consumer-intent.json", dict(receipt=str(receipt),
                receipt_sha256=receipt_sha256, work=str(work), output=str(output),
                financial_roster=list(ROSTER), financial_call_ceiling=3, retry="FORBIDDEN"))
            probe_name = "tools/q121_runtime/installed16_probe.py"
            probe = package.load_source(ROOT / probe_name, installed["source_pins"][probe_name])
            # The existing interpreter may keep dependencies in a checkout-local
            # .venv. Admit only its original sysconfig site roots, never src/ or
            # a checkout fixture root; production modules still must be in site.
            startup = {str(Path(v).resolve()) for v in sys.path if v}
            dependency_paths = {str(Path(sysconfig.get_path(k)).resolve()) for k in ("purelib", "platlib")}
            probe.bootstrap(target, ROOT)
            for path in sorted(startup & dependency_paths):
                if path not in sys.path:
                    sys.path.append(path)
            session = Session(package, probe, installed, receipt, receipt_sha256, target, work)
            initial = session.identity()
            package.save(work / "installation-before.json", initial)
            sections = dict(financial=financial_consumers(session))
            sections["apf"] = apf_consumer(session)
            sections["account"] = account_consumer(session)
            final = session.identity()
            for name, origin in initial["origins"].items():
                package.require(final["origins"].get(name) == origin, "initial production origin changed")
            for name, value in session.sources.items():
                package.require(value["sha256"] == installed["source_pins"][name]
                                and package.digest(Path(value["path"])) == value["sha256"], "fixture source changed")
            package.require(session.attempts == len(session.calls) == 3, "exact bounded consumer roster incomplete")
            proof = dict(status="PASS_BOUNDED_SYNTHETIC_LOCAL_CONSUMER", installation=final,
                         sections=sections, dependency_search_paths=list(sys.path))
        except BaseException:
            error = traceback.format_exc()
            traceback.print_exc()
    inventory = {p.relative_to(work).as_posix(): dict(bytes=p.stat().st_size,
                 sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in sorted(work.rglob("*")) if p.is_file()}
    retained_bytes = sum(v["bytes"] for v in inventory.values())
    if retained_bytes > MAX_RETAINED_BYTES:
        error = (error or "") + "\nretained-output budget exceeded; all overflow retained, no retry"
    result = dict(schema="quantbt.night.n05.installed_consumer.v1", **proof,
        receipt=str(receipt), receipt_sha256=receipt_sha256, target=str(target), work=str(work),
        financial_attempts=0 if session is None else session.attempts,
        calls=[] if session is None else session.calls, sources={} if session is None else session.sources,
        financial_call_ceiling=3, optimizer_calls=0, error=error,
        resources=dict(wall_ns=time.monotonic_ns() - started, retained_bytes=retained_bytes,
                       retained_limit_bytes=MAX_RETAINED_BYTES), files=inventory,
        limitations=["Synthetic local proof only; no remote/publication/performance certificate.",
                     "Minimal save-first recipes; no Mode5, family roster, CLI or plotting qualification.",
                     "Final-source correctness and N05 execution admission belong to the parent driver.",
                     "All failed outputs/logs/overflow retained; never rerun a successful account."],
        publication="NOT_AUTHORIZED")
    if error is not None:
        result["status"] = "FAIL_RETAINED"
    # Also retain pre-import/preflight failures without trusting an unqualified
    # repository helper to write the receipt.
    with output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    if error is not None:
        raise RuntimeError("N05 consumer failed; full output and error receipt retained: " + str(output))
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("receipt", "receipt-sha256", "target", "output", "work"):
        parser.add_argument("--" + option, required=True)
    args = parser.parse_args(argv)
    result = run_consumer(receipt=args.receipt, receipt_sha256=args.receipt_sha256,
                          target=args.target, output=args.output, work=args.work)
    print(json.dumps(dict(status=result["status"], output=args.output,
                          financial_attempts=result["financial_attempts"]), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
