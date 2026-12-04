"""Exact-wheel Packet B controls; save full output before cold assertions."""
from importlib.machinery import ModuleSpec
import json
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace

from . import controller_actual_lane as lane
from . import controller_actual_output as output
from . import controller_controls_output as schema
from . import qualify as q


def pure():
    from . import packet_a_source as source
    from .packet_native.worker import pure as run
    for suffix in ("", "core", "contracts", "backends", "viz", "diagnostics", "diagnostics.apf",
                   "mode5", "mode5.diagnostics", "mode5.dossier", "optimization", "metrics"):
        name = "quantbt" + ("."+suffix if suffix else "")
        module = ModuleType(name)
        module.__path__ = [str(lane.ROOT/"src/quantbt"/suffix.replace(".", "/"))]
        module.__package__, module.__spec__ = name, ModuleSpec(name, loader=None, is_package=True)
        sys.modules[name] = module
    (lane.SCRATCH/"pytest").mkdir(parents=True, exist_ok=True)
    context = SimpleNamespace(lane=lane.LANE, roots=(None, None, None, lane.SCRATCH/"pytest"),
                              generation="actual-v2", tests=lane.TESTS)
    return run(context)


def stage():
    from .dust164_candidate import stage as install
    return install(lane.OLD/"commands/native-build/receipt.json", receipt_path=lane.LANE/"candidate.json",
        target=lane.TARGET, wheel_directory=lane.OLD/"wheels", require_output_seal=True,
        python=str(lane.ROOT/".venv/bin/python"), scope="ACTUAL_FIXED_ELEVEN_CONTROLS_V2")


def load(*, audit_budget_v2=False):
    from .dust164_candidate import verify_candidate
    from .controller_native.bootstrap import BootstrapGuard, FinanceGuard
    from .controller_native.surface import check_surface
    candidate = verify_candidate(receipt_path=lane.LANE/"candidate.json", target=lane.TARGET,
        wheel_directory=lane.OLD/"wheels", require_output_seal=True, python=str(lane.ROOT/".venv/bin/python"))
    expected = candidate["files"]
    actual = {str(p.relative_to(lane.TARGET)) for p in lane.TARGET.rglob("*") if p.is_file()}
    if actual != set(expected):
        raise ValueError("unexpected staged member")
    library = lane.verify()["bootstrap_library"]
    guard, finance = BootstrapGuard(library["path"], library["sha256"]), FinanceGuard()
    sys.addaudithook(guard.audit)
    sys.setprofile(finance.profile)
    try:
        import _quantbt_native as native
        import quantbt as core
        guard.close()
        extensions = [Path(m.__file__).resolve() for n,m in sys.modules.items()
            if n.startswith("_quantbt_native") and getattr(m, "__file__", "").endswith(".so")]
        if len(extensions) != 1 or not extensions[0].is_relative_to(lane.TARGET):
            raise ValueError("exact native extension origin required")
        extension = extensions[0]
        if q.digest(extension) != expected[str(extension.relative_to(lane.TARGET))]:
            raise ValueError("loaded native extension hash mismatch")
        proof = check_surface(native, core, core_origin=lane.ROOT/"src/quantbt/__init__.py",
                              audit_budget_v2=audit_budget_v2)
    finally:
        sys.setprofile(None)
    if guard.denied or finance.denied:
        raise ValueError("zero-account boundary failure")
    return core, dict(proof, extension=str(extension), extension_sha256=q.digest(extension),
                      wheel_sha256=candidate["wheel_sha256"], bootstrap_loads=guard.loads)


def same_array(a, b):
    from .controller_actual_ownership import arrays_equal
    arrays_equal(a, b)


def ownership(result):
    from .controller_actual_ownership import audit
    return audit(result)


def case(case_id):
    core, identity = load()
    from .controller_controls import pilot_roster, request_sha256, NAMES
    from .controller_output_inventory import authenticate_request
    from .controller_actual_money import audit as audit_money
    from .controller_route_custody import retain_failure, packet_arguments
    request = pilot_roster()[case_id]
    sha = authenticate_request(case_id, request)
    if sha != request_sha256(request):
        raise ValueError("fixed request identity changed")
    root = lane.LANE/"cases"/case_id
    lane.save(root/"account-intent.json", dict(case_id=case_id, request_sha256=sha,
        financial_invocations=1, identity=identity, automatic_retry=False))
    retention = request.financial.retention
    endpoint = core.QuantBTEndpoint.event_driven(input_mode="orders", backend="rust",
        accounting_backend="native_currency_v1",
        profile={"audit":"audit", "compact":"research", "score":"optimize"}[retention])
    try:
        result = endpoint.simulate(financial_request=request)
    except BaseException as error:
        custody = retain_failure(error, source_pins=lane.verify()["pins"])
        partial, original = packet_arguments(custody)
        manifest = output.capture(root/"packet", partial, request_sha256=sha,
                                  retention=retention, exception=original, wheel_sha256=identity["wheel_sha256"])
        lane.save(root/"failed-account.json", dict(status="FAIL_RETAINED", route=custody.route,
                  manifest_sha256=manifest["manifest_sha256"]))
        raise
    manifest = output.capture(root/"packet", result, request_sha256=sha, retention=retention,
                              wheel_sha256=identity["wheel_sha256"])
    lane.save(root/"capture.json", dict(manifest_sha256=manifest["manifest_sha256"], identity=identity))
    cold = output.read(root/"packet", manifest_sha256=manifest["manifest_sha256"],
                       request_sha256=sha, retention=retention, wheel_sha256=identity["wheel_sha256"])
    proof = ownership(result)
    lane.save(root/"ownership.json", proof)
    from .controller_actual_history import validate_history, compare_retention
    for label, value, public in (("financial-report", result.summary(), False),
                                 ("public-report", endpoint.full_report(), True)):
        raw = schema.json_report_bytes(value, public=public)
        from .limited165.packets import _publish
        _publish(root, label+".json", raw)
    validated_history = validate_history(cold.result, request)
    names = {f"B{i:02d}":name for i,name in enumerate(NAMES, 1)}
    money = None
    if retention == "audit":
        money = audit_money(names.get(case_id, "paid_open"), cold.result.native)
    else:
        original = json.loads((lane.LANE/"cases/B01/capture.json").read_bytes())
        baseline = output.read(lane.LANE/"cases/B01/packet", manifest_sha256=original["manifest_sha256"],
                               request_sha256=pilot_sha("B01"), wheel_sha256=identity["wheel_sha256"])
        money = compare_retention(baseline.result, cold.result, baseline_request=pilot_roster()["B01"],
                                  candidate_request=request)
    facts = dict(status="PASS_ACTUAL_ACCOUNT_AND_COLD_ORACLE", case_id=case_id,
        request_sha256=sha, retention=retention, money=money, ownership=proof,
        arrays=len(manifest["arrays"]), header_bytes=manifest["payloads"]["header"]["raw_bytes"],
        encoded_bytes=sum(r["encoded_bytes"] for r in manifest["payloads"].values()),
        manifest_sha256=manifest["manifest_sha256"], wheel_sha256=identity["wheel_sha256"], financial_invocations=1)
    facts["complete_history_snapshots"] = len(validated_history.buffers["nav"])
    lane.save(root/"result.json", facts)
    return facts


def pilot_sha(name):
    from .controller_controls import pilot_roster, request_sha256
    return request_sha256(pilot_roster()[name])


def reconcile():
    rows = {name:json.loads((lane.LANE/"cases"/name/"result.json").read_bytes())
            for name in lane.ORDER if name.startswith("B")}
    if len(rows) != 11 or sum(r["financial_invocations"] for r in rows.values()) != 11:
        raise ValueError("eleven actual invocations required")
    from .controller_controls import pilot_roster, mutation_pair
    from .controller_actual_history import compare_prefix
    packets = {name:output.read(lane.LANE/"cases"/name/"packet", manifest_sha256=r["manifest_sha256"],
        request_sha256=r["request_sha256"], wheel_sha256=r["wheel_sha256"])
        for name,r in rows.items() if name in {"B05", "B09", "B10", "B11"}}
    prefix = compare_prefix({k:p.result for k,p in packets.items()}, pilot_roster(), cutoff=mutation_pair()[2])
    result = dict(status="PASS_ELEVEN_CONTROLS", financial_invocations=11, distinct_request_hashes=10,
        future_mutation_prefix_equal=True, prefix=prefix, cases=rows, long_account_qualification=False)
    lane.save(lane.LANE/"result.json", result)
    return result


def main():
    lane.verify()
    action = sys.argv[1]
    if action == "pure":
        return pure()
    if action == "architecture":
        import runpy
        sys.argv = [str(lane.ROOT/"tools/check_module_architecture.py")]
        runpy.run_path(sys.argv[0], run_name="__main__")
        return 0
    value = stage() if action == "stage" else load()[1] if action == "surface" else (
        reconcile() if action == "reconcile" else case(action))
    lane.save(lane.LANE/"commands"/action/"result.json", value)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
