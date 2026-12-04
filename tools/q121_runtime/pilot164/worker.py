"""One bounded command; financial calls are ledgered, never retried."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback
from types import SimpleNamespace

from . import control as c
from ..owner import runtime_owner

TESTS = ("tests/tools/test_u04_u07_native_packet.py", "tests/tools/test_u04_u07_native_oracle.py",
    "tests/tools/test_request164_cases.py", "tests/tools/test_request164_u06.py",
    "tests/tools/test_campaign164_store.py", "tests/tools/test_cold164_packets.py")


def require_pass(role, *, owner=c):
    c = owner
    if hasattr(c, "require_gate"):
        return c.require_gate(role)
    paths = list((c.LANE / "commands").glob(role + "*/receipt.json"))
    if not any(json.loads(p.read_text())["status"] == "PASS" and (role == "restore"
            or json.loads(p.read_text())["entry_sha256"] == c.digest(c.ENTRY)) for p in paths):
        raise ValueError("required preparation gate missing: " + role)


def require_core_origin(*, owner=c):
    c = owner
    spec = importlib.util.find_spec("quantbt")
    expected = c.ROOT / "src/quantbt/__init__.py"
    origin = getattr(spec, "origin", None)
    if type(origin) is not str or Path(origin).resolve() != expected or Path(origin).is_symlink():
        raise ValueError("explicit candidate source PYTHONPATH/core origin required before native import")
    return str(expected)


def probe(*, owner=c):
    c = owner
    core_origin = require_core_origin(owner=c)
    if hasattr(c, "verify_staging"):
        c.verify_staging()
    sys.path.insert(0, str(c.TARGET))
    import _quantbt_native as native
    from quantbt.contracts.compatibility import require_native_boundary
    identity = json.loads((c.LANE / "restore.json").read_text())
    for name, expected in identity["files"].items():
        if c.digest(c.TARGET / name) != expected:
            raise ValueError("restored wheel member differs")
    package_origin = Path(native.__file__).resolve()
    extension = sys.modules.get("_quantbt_native._quantbt_native")
    if extension is None:
        raise ValueError("exact wheel's extension module must be loaded")
    origin = Path(extension.__file__).resolve()
    if (not origin.is_relative_to(c.TARGET) or origin.suffix != ".so"
            or c.digest(origin) != getattr(c, "EXTENSION_SHA", "356c1e39e8194ec49468c9a63ec49dc6a99038766f522b032593a6f3736defc2")
            or not package_origin.is_relative_to(c.TARGET)):
        raise ValueError("wrong native module origin")
    if getattr(c, "REQUIRE_OUTPUT_SEAL", False):
        import quantbt
        if (quantbt.__version__ != "1.2.1" or native.__version__ != "0.4.4"
                or native.api_version() != "0.4" or native.core_abi_version() != "0.5"):
            raise ValueError("successor core/native pair or API/ABI differs")
    fingerprints = {key: require_native_boundary(env.handshake, native)
        for key, (_, env, _) in c.cases().items()}
    return dict(status="PASS_ACTUAL_LOADED_ORIGIN_AND_HANDSHAKES", origin=str(origin),
        package_origin=str(package_origin), core_origin=core_origin,
        extension_sha256=c.digest(origin), wheel_sha256=c.WHEEL_SHA,
        descriptor=native.q121_boundary_descriptor(), fingerprints=fingerprints, native_calls=0)


def finance(key, output, *, owner=c):
    c = owner
    for gate in (("pure", "recover", "restore", "probe") if getattr(c,"RECOVERY",False)
                 else ("pure", "restore", "probe")):
        require_pass(gate, owner=c)
    if hasattr(c, "require_case"):
        c.require_case(key)
    ledger = c.LANE / "native-session-intents"
    ledger.mkdir(exist_ok=True)
    prior = sorted(ledger.glob("*.json"))
    selected=getattr(c,"FINANCIAL_SELECTED",c.SELECTED)
    if len(prior) >= len(selected) or key != selected[len(prior)]:
        raise ValueError("fixed financial roster/cap, no retry")
    if any(json.loads(p.read_text())["status"] != "PASS"
            for p in (c.LANE / "commands").glob("case-*/receipt.json")):
        raise ValueError("prior case failure stops tranche")
    c.resources(forecast=512 * 1024)
    require_core_origin(owner=c)
    if hasattr(c, "verify_staging"):
        c.verify_staging()
    sys.path.insert(0, str(c.TARGET))
    import _quantbt_native as native
    from quantbt import QuantBTEndpoint
    from quantbt.core.financial_replay import native_financial_module
    from .packet import write_packet, read_packet
    from .oracle import audit
    case, envelope, row = c.cases()[key]
    identity = json.loads((c.LANE / "identity.json").read_text())
    for name, expected in json.loads((c.LANE / "restore.json").read_text())["files"].items():
        if c.digest(c.TARGET / name) != expected:
            raise ValueError("restored native member changed since probe")
    extension = sys.modules.get("_quantbt_native._quantbt_native")
    if (str(Path(native.__file__).resolve()) != identity["package_origin"] or extension is None
            or str(Path(extension.__file__).resolve()) != identity["origin"]
            or c.digest(Path(extension.__file__)) != identity["extension_sha256"]
            or native_financial_module(case.request) is not native):
        raise ValueError("exact previously probed native authority required")
    kwargs = dict(accounting_backend="native_currency_v1")
    endpoint = (QuantBTEndpoint.fill_replay(report_level="audit", **kwargs) if case.tuple_id == "U06"
        else QuantBTEndpoint.event_driven(input_mode="orders", backend="rust", profile="audit", **kwargs))
    binding = dict(key=key, request_sha256=row["request_sha256"], expected_sha256=row["expected_sha256"],
        native_wheel_sha256=c.WHEEL_SHA, entry_sha256=c.digest(c.ENTRY))
    c.save(output / "binding.json", binding)
    c.save(ledger / (str(len(prior) + 1).zfill(2) + ".json"), dict(binding=binding,
        output=str(output.relative_to(c.ROOT)), native_calls=1, clock_ns=time.time_ns()))
    at = time.monotonic()
    try:
        result = endpoint.simulate(financial_request=envelope)
    except BaseException as exc:
        partial = getattr(exc, "quantbt_financial_partial", None)
        c.save(output / "native-exception.json", dict(type=type(exc).__name__, message=str(exc),
            partial_available=partial is not None, seconds=time.monotonic() - at))
        if partial is not None:
            write_packet(output, SimpleNamespace(native=partial, metadata={"partial": True},
                observation_history=None), store_root=c.LANE / "blobs", binding=binding,
                emergency_root=c.SCRATCH / ("emergency-" + key))
        raise
    simulate_seconds = time.monotonic() - at
    # Financial custody precedes every oracle/reducer. It is never a retry grant.
    manifest = write_packet(output, result, store_root=c.LANE / "blobs", binding=binding,
        emergency_root=c.SCRATCH / ("emergency-" + key))
    c.save(output / "finance-committed.json", dict(status="COMPLETED_PACKET_SAVED_NOT_ORACLE_QUALIFIED",
        simulate_seconds=simulate_seconds, native_status=result.native.status,
        full_output_manifest_sha256=c.digest(output / "full-output.json"),
        encoded_blob_bytes=sum(r["encoded_bytes"] for r in manifest["blobs"].values())))
    cold = read_packet(output, store_root=c.LANE / "blobs", binding=binding)
    report = audit(case, cold)
    c.save(output / "oracle.json", report)
    c.save(output / "finance-timing.json", dict(simulate_seconds=simulate_seconds,
        full_blob_encoded_bytes=sum(r["encoded_bytes"] for r in manifest["blobs"].values())))
    return report


def main(*, owner=c, tests=TESTS):
    c = owner
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role", choices=("pure", "recover", "restore", "probe", "case", "cold"))
    parser.add_argument("--name", required=True)
    parser.add_argument("--case", choices=c.SELECTED)
    args = parser.parse_args()
    if (sys.flags.optimize or not sys.dont_write_bytecode
            or os.environ.get("PYTEST_DISABLE_PLUGIN_AUTOLOAD") != "1"
            or any(os.environ.get(n) != "1" for n in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "NUMBA_NUM_THREADS"))
            or not args.name.replace("-", "").isalnum() or not args.name.startswith(args.role)):
        raise ValueError("explicit serial/no-bytecode/no-plugin owner environment required")
    entry = c.load_entry()
    if entry.get("cold_only_revision") and args.role not in ("pure", "cold"):
        raise ValueError("successor is cold-only; no new native import/probe/account authorized")
    before = c.resources()
    output = c.LANE / "commands" / args.name;output.mkdir(parents=True, exist_ok=False)
    started = time.monotonic();error = None;code = 0;boundary = None
    resource.setrlimit(resource.RLIMIT_AS, (2 * 1024**3, 2 * 1024**3))
    resource.setrlimit(resource.RLIMIT_CPU, (120, 120))
    import signal
    def timeout(signum, frame):
        raise TimeoutError("120-second command guard")
    signal.signal(signal.SIGALRM, timeout);signal.alarm(120)
    context = (c.command_owner(sys.argv) if hasattr(c, "command_owner") else
        runtime_owner(c.ROOT / ".maturin/q121-runtime-owner.lock", phase="q121164-u04-u07-native", command=sys.argv))
    with context:
        try:
            if args.role in ("pure", "recover", "cold"):
                from ..request164.boundary import RequestBoundary
                boundary = RequestBoundary(c.ROOT);boundary.install()
            if args.role == "pure":
                import pytest
                c.SCRATCH.mkdir(exist_ok=True)
                code = int(pytest.main(["-q", "--noconftest", "-p", "no:cacheprovider",
                    "--basetemp=" + str(c.SCRATCH / args.name),
                    "--junitxml=" + str(output / "junit.xml"), *tests]))
                from .forecast import forecast
                c.save(output / "output-forecast.json", forecast(c.cases(), owner=c))
            elif args.role == "recover":
                require_pass("pure",owner=c)
                if not getattr(c,"RECOVERY",False):
                    raise ValueError("explicit committed-dispatch recovery context required")
                c.recover(output)
            elif args.role == "restore":
                require_pass("pure", owner=c)
                if getattr(c,"RECOVERY",False):
                    require_pass("recover",owner=c)
                c.resources(forecast=getattr(c, "RESTORE_RETAINED_FORECAST", 2 * 1024**2))
                from .artifact import restore
                c.save(c.LANE / "restore.json", restore(owner=c))
            elif args.role == "probe":
                require_pass("restore", owner=c)
                if (c.LANE / "identity.json").exists():
                    raise ValueError("one identity probe only")
                if len(list((c.LANE / "commands").glob("probe-*/receipt.json"))) >= 2:
                    raise ValueError("one failed original plus one owner-approved replacement only")
                c.save(c.LANE / "identity.json", probe(owner=c))
            elif args.role == "case":
                finance(args.case, output, owner=c)
            else:
                from .packet import read_packet
                from .diagnosis import reconcile_saved
                if getattr(c, "COLD_FULL_ORACLE", False):
                    from .oracle import audit as reconcile_saved
                indexed = c.cold_cases() if hasattr(c,"cold_cases") else c.cases()
                reports = {}
                packets = (c.saved_packets() if hasattr(c, "saved_packets") else
                    sorted((c.LANE / "commands").glob("case-*/full-output.json")))
                for packet in packets:
                    binding = json.loads((packet.parent / "binding.json").read_text())
                    store=c.packet_store(packet) if hasattr(c,"packet_store") else c.LANE/"blobs"
                    reports[binding["key"]] = reconcile_saved(indexed[binding["key"]][0],
                        read_packet(packet.parent, store_root=store, binding=binding))
                if getattr(c, "COLD_FULL_ORACLE", False) and tuple(reports) != getattr(c,"COLD_SELECTED",c.SELECTED):
                    raise ValueError("complete four-case cold oracle required")
                c.save(output / "cold-audits.json", reports)
            c.load_entry()
        except BaseException as exc:
            code = 1;error = dict(type=type(exc).__name__, message=str(exc), traceback=traceback.format_exc())
            traceback.print_exc()
        finally:
            signal.alarm(0)
        if boundary is not None:
            try:
                boundary_report = boundary.report()
            except BaseException as exc:
                code = 1;boundary_report = dict(status="FAIL_RETAINED", error=str(exc))
        else:
            boundary_report = None
        try:
            after = c.resources()
        except BaseException as exc:
            code = 1;after = dict(status="FAIL_RESOURCE_GUARD", error=str(exc))
        label = ("PASS_COLD_DIAGNOSIS_FINANCIAL_GATE_FAIL"
            if args.role == "cold" and not getattr(c, "COLD_FULL_ORACLE", False) else "PASS")
        receipt = dict(status=label if code == 0 else "FAIL_RETAINED", error=error, role=args.role,
            seconds=time.monotonic() - started, maximum_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            resources_before=before, resources_after=after, boundary=boundary_report,
            entry_sha256=c.digest(c.ENTRY), builds=0, network_requests=0, optimizer_attempts=0)
        c.save(output / "receipt.json", receipt)
        print(json.dumps(receipt, sort_keys=True))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
