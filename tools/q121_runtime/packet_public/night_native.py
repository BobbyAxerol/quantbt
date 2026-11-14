"""Conditional exact-wheel controls; no account is created by importing this module."""
import importlib.machinery
import json
import os
from pathlib import Path
import sys
import traceback

from ..campaign164_store import json_bytes, write_file
from . import codec_v2
from .night_control import HOME, ROOT, native_admission, q, read, resources, save, verify
from .requests import EXTENSION_SHA256, WHEEL, WHEEL_SHA256, build, manifest

SELECTION = HOME/"N08/staging-selection.json"
BUILD = HOME.parent/"packet-a-native-qualification-02/commands/native-build/receipt.json"


def invoke(endpoint, request):
    return endpoint.simulate(financial_request=request)


def _run(endpoint, request):
    try:
        return invoke(endpoint, request), None
    except BaseException as error:
        return None, error


def make_endpoint(retention="audit"):
    from quantbt import QuantBTEndpoint
    # The facade's profile names differ from their financial report levels.
    profile = {"score": "optimize", "compact": "research", "audit": "audit"}[retention]
    endpoint = QuantBTEndpoint.event_driven(input_mode="orders", profile=profile,
        backend="rust", accounting_backend="native_currency_v1")
    if endpoint.config.report_level != retention:
        raise ValueError("public profile must resolve to the exact financial retention")
    return endpoint


def selection_file():
    successors = sorted(SELECTION.parent.glob("staging-selection-round-*.json"))
    return successors[-1] if successors else SELECTION


def selection():
    row = read(selection_file())
    target = ROOT/row["target"]
    if (not target.is_relative_to(HOME) or "scratch" not in target.parts or target.is_symlink()
            or target.resolve() != target):
        raise ValueError("registered fresh native staging target")
    from ..dust164_candidate import verify_candidate
    candidate = verify_candidate(receipt_path=ROOT/row["candidate"], target=target,
        wheel_directory=(ROOT/WHEEL).parent, require_output_seal=True, python=sys.executable)
    actual = {str(p.relative_to(target)) for p in target.rglob("*") if p.is_file()}
    if actual != set(candidate["files"]) or candidate["wheel_sha256"] != WHEEL_SHA256:
        raise ValueError("exact staged native roster/artifact")
    return target, candidate


def stage(out, lane):
    from ..dust164_candidate import stage as stage_candidate
    native_admission()
    target, receipt = lane/"scratch/native", out/"candidate.json"
    value = stage_candidate(BUILD, receipt_path=receipt, target=target,
        wheel_directory=(ROOT/WHEEL).parent, require_output_seal=True, python=sys.executable,
        scope="PACKET_A_V2_APPROVED_GATED_LOCAL_CONTROLS")
    save(SELECTION.with_name("staging-selection-"+lane.name+".json"),
        dict(target=str(target.relative_to(ROOT)), candidate=str(receipt.relative_to(ROOT)),
        wheel_sha256=value["wheel_sha256"], build_receipt_sha256=q.digest(BUILD)))
    return dict(status="PASS_FRESH_EXACT_STAGE", financial_calls=0, files=len(value["files"]))


def zero_finance(frame, event, arg):
    name = getattr(arg, "__name__", "") if event == "c_call" else frame.f_code.co_name if event == "call" else ""
    if name in {"run_financial_account_v1", "from_financial_request", "run_financial_replay"}:
        raise RuntimeError("zero-account handshake cannot call a financial owner")


def imports():
    target, candidate = selection()
    sys.path[:0] = [str(target), str(ROOT/"src")]
    sys.setprofile(zero_finance)
    try:
        return _imports(target, candidate)
    finally:
        sys.setprofile(None)


def _imports(target, candidate):
    import _quantbt_native as native
    import quantbt as core
    from ..packet_native.surface import check_surface
    extension = [Path(module.__file__).resolve() for name, module in sys.modules.items()
        if name.startswith("_quantbt_native") and getattr(module, "__file__", None)
        and any(module.__file__.endswith(suffix) for suffix in importlib.machinery.EXTENSION_SUFFIXES)]
    if (len(extension) != 1 or not extension[0].is_relative_to(target)
            or q.digest(extension[0]) != EXTENSION_SHA256):
        raise ValueError("one exact staged native extension origin/hash")
    surface = check_surface(native, core, core_origin=ROOT/"src/quantbt/__init__.py")
    for retention in ("score", "compact", "audit"):
        make_endpoint(retention)  # All three constructors, still zero account.
    surface["public_profiles"] = {"score": "optimize", "compact": "research", "audit": "audit"}
    from .known_errors import live_plan
    plan = live_plan(native_admission()["source_pins"], worker_functions=(_run, invoke))
    surface["live_error_binding"] = dict(plan.bound(168), binding="LIVE_EXACT_SOURCE",
        source_pins=dict(plan.source_pins), formatter_sha256=plan.formatter_sha256)
    surface.update(extension=str(extension[0]), extension_sha256=EXTENSION_SHA256,
        staged_files=candidate["files"], wheel_sha256=WHEEL_SHA256)
    return surface


def choose(key):
    rows = [row for row in manifest() if key == "-".join(row[k] for k in ("case", "variant", "retention"))]
    if len(rows) != 1:
        raise ValueError("exact registered native control identity")
    return rows[0]


def call_inventory():
    rows = [read(path) for path in (HOME/"N08").glob("round-*/commands/*/financial-intent.json")]
    if len(rows) >= 18:
        raise ValueError("Packet A V2 maximum eighteen attempted financial invocations")
    return rows


def run(out, key):
    native_admission()
    save(out/"surface.json", imports())
    from .report_contract import SCHEMA, encode, encode_public
    from .n07_audit import audit
    from .ownership import check_parent_copies
    from ..packet_a_source import no_runtime_io
    row = choose(key)
    for old in call_inventory():
        if old["request_sha256"] == row["request_sha256"]:
            from .preflight_v2 import verify_zero_account
            verify_zero_account(old)
    request = build(row["case"], variant=row["variant"], retention=row["retention"])
    endpoint = make_endpoint(row["retention"])
    resources(runtime=True)
    save(out/"financial-intent.json", dict(row, output=str((out/"packet").relative_to(ROOT)),
        artifact_sha256=WHEEL_SHA256, maximum_invocations=1))
    count = 0
    def counter(frame, event, arg):
        nonlocal count
        name = getattr(arg, "__name__", "") if event == "c_call" else ""
        if name == "run_financial_account_v1":
            count += 1
            save(out/"financial-debit.json", dict(native_invocations=count))
            if count != 1:
                raise RuntimeError("only one native financial invocation per control")
        if name == "from_financial_request":
            raise RuntimeError("feedback sessions are not part of the static control")
    result, error = None, None
    sys.addaudithook(no_runtime_io)
    sys.setprofile(counter)
    try:
        result, error = _run(endpoint, request)
    finally:
        sys.setprofile(None)
    if error is not None:
        save(out/"returned-error.json", dict(module=type(error).__module__, type=type(error).__qualname__,
            message=str(error), args=list(error.args), traceback="".join(traceback.format_exception(error)),
            native_invocations=count, status="ORIGINAL_ERROR_NOT_FINANCIAL_PASS"))
    # Publication and the manifest receipt precede every financial assertion.
    packet_manifest = codec_v2.publish(out/"packet", result, case=row["case"], request=request,
        proof_kind="actual_native", exception=error)
    save(out/"packet-manifest-receipt.json", packet_manifest)
    packet = codec_v2.custody(out/"packet", manifest_sha256=packet_manifest["manifest_sha256"],
        case=row["case"], request=request)
    if error is not None:
        from .known_errors import capture
        record, _ = capture(error, pins=native_admission()["source_pins"], worker_functions=(_run, invoke))
        save(out/"known-financial-error.json", dict(status="FINANCIAL_FAIL_FULL_CUSTODY", record=record))
        if record != packet.result.exception:
            raise ValueError("saved native exception differs from exact source-bound capture")
        raise RuntimeError("native financial error retained; no retry") from error
    if count != 1:
        raise ValueError("actual financial invocation count not established")
    financial = result.summary()
    public = endpoint.full_report()
    write_file(out, "financial-report.json", json_bytes(financial))
    write_file(out, "public-report.json", json_bytes(public))
    encode(financial, request=request, schema=SCHEMA)
    encode_public(public, request=request)
    if financial != public:
        raise ValueError("endpoint public report differs from full financial summary")
    codec_v2.read(out/"packet", manifest_sha256=packet_manifest["manifest_sha256"], case=row["case"], request=request)
    money = audit(row["case"], packet, variant=row["variant"], retention=row["retention"], request=request)
    ownership = (check_parent_copies(result.native.order_execution) if row["variant"] != "default"
                 else dict(status="NOT_REQUESTED_DEFAULT_FRONTIERS"))
    return dict(status="PASS_ACTUAL_WHOLE_PACKET_CONTROL", request=row, financial_calls=count,
        packet_manifest_sha256=packet_manifest["manifest_sha256"], money=money, ownership=ownership,
        financial_json_bytes=len(json_bytes(financial)), public_json_bytes=len(json_bytes(public)))


def main():
    sys.addaudithook(no_network)
    lane, out = Path(os.environ["Q121_NIGHT_LANE"]), Path(os.environ["Q121_NIGHT_COMMAND"])
    verify(lane)
    native_admission()
    task, *args = sys.argv[1:]
    try:
        if task == "stage" and not args:
            row = stage(out, lane)
        elif task == "surface" and not args:
            row = dict(status="PASS_ZERO_ACCOUNT_HANDSHAKE", financial_calls=0, surface=imports())
        elif task == "run" and len(args) == 1:
            row = run(out, args[0])
        else:
            raise ValueError("registered finite native task")
        save(out/"result.json", row)
        return 0
    except BaseException as error:
        save(out/"failure.json", dict(status="FAIL_RETAINED", type=type(error).__qualname__,
            message=str(error), traceback="".join(traceback.format_exception(error))))
        raise


def no_network(event, args):
    if event in {"socket.connect", "socket.getaddrinfo"}:
        raise RuntimeError("Packet A native qualification is offline")


if __name__ == "__main__":
    raise SystemExit(main())
