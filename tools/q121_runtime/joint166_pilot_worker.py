"""Exact-binary pilot dispatch; full durable output precedes every cold assertion."""
from importlib.machinery import ModuleSpec
import json
import os
import sys
import time
from types import ModuleType, SimpleNamespace

from . import joint166_pilot_lane as lane
from .controller_actual_lane import save
from .joint166_archive import Limits, read_output, write_output


def pure(context):
    from .packet_native.worker import pure as run
    for suffix in ("", "core", "contracts", "backends", "viz", "diagnostics", "diagnostics.apf",
                   "mode5", "mode5.diagnostics", "mode5.dossier", "optimization", "metrics"):
        name = "quantbt"+("."+suffix if suffix else "")
        module = ModuleType(name)
        module.__path__ = [str(context.root/"src/quantbt"/suffix.replace(".", "/"))]
        module.__package__, module.__spec__ = name, ModuleSpec(name, loader=None, is_package=True)
        sys.modules[name] = module
    context.roots[3].mkdir(parents=True, exist_ok=True)
    return run(context)


def stage(context):
    from .dust164_candidate import stage as install
    return install(lane.NATIVE/"commands/native-build/receipt.json",
        receipt_path=context.lane/"candidate.json", target=context.target,
        wheel_directory=lane.NATIVE/"wheels", require_output_seal=True,
        python=context.python, scope="JOINT_FOUR_NATIVE_PILOTS_NOT_LONG_ACCEPTANCE")


def load():
    from .controller_actual_worker import load as checked
    return checked(audit_budget_v2=True)


def preparation(context):
    from .controller_native.bootstrap import FinanceGuard
    _, identity = load()
    from . import joint166_pilot_prepare as inputs
    save(context.lane/"commands/prepare/identity.json", identity)
    guard = FinanceGuard()
    sys.setprofile(guard.profile)
    try:
        value = inputs.prepare(context)
    finally:
        sys.setprofile(None)
    if guard.denied:
        raise ValueError("preparation attempted a financial account")
    return value


def _binding(context, name, sha):
    return dict(case_id=name, request_sha256=sha, wheel_sha256=lane.WHEEL_SHA,
                source_seal_sha256=lane.q.digest(context.lane/"seal.json"))


def original_context(context):
    return SimpleNamespace(root=context.root, lane=lane.PREVIOUS_RUNTIME)


def case_context(context, name):
    return original_context(context) if name in {"BUDGET_V1", "BUDGET_V2", "BASE_WEEK"} else context


def _read_case(context, name):
    from . import joint166_pilot_prepare as inputs
    origin = case_context(context, name)
    row = json.loads((origin.lane/"cases"/name/"capture.json").read_bytes())
    packet = read_output(origin.lane/"cases"/name/"packet",
                         manifest_sha256=row["manifest_sha256"])
    if (not packet.manifest["complete_output"] or packet.manifest["binding"] != row["binding"]
            or row["binding"] != _binding(origin, name, inputs.prepared(original_context(context))["cases"][name]["request_sha256"])):
        raise ValueError("complete original case/source/request binding required")
    return packet


def budget_parity(left, right):
    """Exclude precisely the storage-version descriptor, never economic facts."""
    from .controller_actual_history import _same
    a, b = vars(left.native).copy(), vars(right.native).copy()
    ca, cb = a.pop("bar_controller").copy(), b.pop("bar_controller").copy()
    if ca.pop("schema_version") != 1 or cb.pop("schema_version") != 2:
        raise ValueError("V1/V2 controller versions required")
    if cb.pop("audit_budget") != dict(schema_version=2, maximum_rows=131072):
        raise ValueError("declared V2 audit capacity differs")
    _same(ca, cb, "full controller economics/audit")
    _same(a, b, "full native V1/V2 economics/history")
    _same(left.observation_history, right.observation_history, "full public V1/V2 history")
    return dict(status="PASS_FULL_NATIVE_AND_HISTORY_V1_V2_PARITY",
                excluded_controller_fields=["schema_version", "audit_budget"])


def _failed(context, root, error, binding):
    from .controller_route_custody import retain_failure
    custody = retain_failure(error, source_pins=lane.verify(context)["pins"])
    provenance = dict(kind="actual_native", fidelity="FAILED_PILOT_NOT_QUALIFIED")
    if custody.native is not None:
        result = SimpleNamespace(native=custody.native, metadata=None, observation_history=None)
        manifest = write_output(root/"failed-packet", result, binding=binding,
            provenance=provenance, exception=error, limits=Limits(max_encoded_bytes=16*1024**2))
    else:
        from .limited165.packets import write_packet
        manifest = write_packet(root/"failed-packet", None, binding=binding,
            provenance=provenance, exception=error, failure_custody=True)
    save(root/"failed-account.json", dict(status="FAIL_RETAINED", route=custody.route,
         manifest_sha256=manifest["manifest_sha256"], financial_invocations=1))


def case(context, name):
    if name != "BLEND_WEEK":
        raise ValueError("only the single unused pilot may execute in this successor")
    previous = {p.parent.name for p in (lane.PREVIOUS_RUNTIME/"cases").glob("*/account-intent.json")}
    if previous != {"BUDGET_V1", "BUDGET_V2", "BASE_WEEK"}:
        raise ValueError("exactly three original invocations and one unused pilot required")
    core, identity = load()
    from . import joint166_pilot_prepare as inputs
    from examples.q121_public_ta import generate
    from .controller_controls import request_sha256
    facts, prepared = inputs.restored(original_context(context))
    request, joint = inputs.request_for(name, facts, generate)
    sha = request_sha256(request)
    if sha != prepared["cases"][name]["request_sha256"]:
        raise ValueError("request drift before account intent")
    root, binding = context.lane/"cases"/name, _binding(context, name, sha)
    endpoint = core.QuantBTEndpoint.event_driven(input_mode="orders" if joint is None else "strategy",
        backend="rust", accounting_backend="native_currency_v1", profile="audit")
    arguments = dict(financial_request=request)
    if joint is not None:
        arguments["strategy"] = joint.strategy()
    save(root/"account-intent.json", dict(case_id=name, binding=binding,
        financial_invocations=1, identity=identity, automatic_retry=False))
    start = time.perf_counter()
    try:
        result = endpoint.simulate(**arguments)
    except BaseException as error:
        _failed(context, root, error, binding)
        raise
    elapsed = time.perf_counter()-start
    manifest = write_output(root/"packet", result, binding=binding,
        provenance=dict(kind="actual_native", fidelity=("SYNTHETIC_CONTROL" if joint is None else
            "REAL_PRICES_MODELED_EXECUTION_RETROSPECTIVE")),
        limits=Limits(max_encoded_bytes=16*1024**2))
    save(root/"capture.json", dict(manifest_sha256=manifest["manifest_sha256"], binding=binding,
                                  identity=identity, account_seconds=elapsed))
    from .controller_controls_output import json_report_bytes
    from .limited165.packets import _publish
    for label, value, public in (("financial-report", result.summary(), False),
                                 ("public-report", endpoint.full_report(), True)):
        _publish(root, label+".json", json_report_bytes(value, public=public))
    cold = _read_case(context, name)
    from .joint166_history import validate_history
    history, history_proof = validate_history(cold.result, request)
    from .controller_actual_ownership import native_getters, snapshot_copies
    ownership = dict(**native_getters(result.native, controller_required=name != "BASE_WEEK"),
                     **snapshot_copies(result.observation_history))
    save(root/"ownership.json", ownership)
    if name == "BUDGET_V1":
        from .controller_actual_money import audit
        money = audit("paid_open", cold.result.native)
    elif name == "BUDGET_V2":
        money = budget_parity(_read_case(context, "BUDGET_V1").result, cold.result)
    else:
        from .joint166_accounting import audit, audit_history
        money, path = audit(request, cold.result), audit_history(request, cold.result)
        save(root/"accounting.json", dict(terminal=money, history=path))
        if not money["financial_pass"] or not path["financial_pass"]:
            raise ValueError("independent financial oracle incomplete; retained without PASS")
        money = dict(terminal=money, history=path)
    value = dict(status="PASS_ACTUAL_PILOT_ACCOUNT_AND_COLD_ORACLES", case_id=name,
        request_sha256=sha, manifest_sha256=manifest["manifest_sha256"], financial_invocations=1,
        account_seconds=elapsed, history=history_proof, ownership=ownership, money=money,
        array_count=manifest["array_count"], raw_bytes=manifest["raw_bytes"],
        encoded_bytes=manifest["encoded_bytes"], wheel_sha256=identity["wheel_sha256"],
        native_nav=cold.result.native.nav, native_status=cold.result.native.status,
        original_fills=cold.result.native.order_execution.original_fill_count,
        source_counts=None if joint is None else prepared["cases"][name]["input_witness"]["source_counts"],
        long_account_qualification=False, economics_superiority_claim=False)
    save(root/"result.json", value)
    return value


def recover(context):
    """Reconcile the already captured P0 owner without a public simulate call."""
    from .controller_native.bootstrap import FinanceGuard
    _, identity = load()
    guard = FinanceGuard()
    sys.setprofile(guard.profile)
    try:
        value = _recover_output(context, identity)
    finally:
        sys.setprofile(None)
    if guard.denied:
        raise ValueError("cold recovery attempted financial execution")
    return value


def _recover_output(context, identity):
    from . import joint166_pilot_prepare as inputs
    from .controller_controls import request_sha256
    from .joint166_accounting import audit, audit_history
    from .joint166_history import validate_history
    facts, prepared = inputs.restored(original_context(context))
    request, joint = inputs.request_for("BASE_WEEK", facts, None)
    if request_sha256(request) != prepared["cases"]["BASE_WEEK"]["request_sha256"]:
        raise ValueError("cold account request drift")
    packet = _read_case(context, "BASE_WEEK")
    _, history = validate_history(packet.result, request)
    money, path = audit(request, packet.result), audit_history(request, packet.result)
    root = context.lane/"cases/BASE_WEEK"
    save(root/"accounting.json", dict(terminal=money, history=path))
    if not money["financial_pass"] or not path["financial_pass"]:
        raise ValueError("cold accounting/history still incomplete; no account retry")
    origin = original_context(context).lane/"cases/BASE_WEEK"
    capture = json.loads((origin/"capture.json").read_bytes())
    proof = json.loads((origin/"ownership.json").read_bytes())
    value = dict(status="PASS_COLD_RECOVERY_NO_ACCOUNT_RERUN", case_id="BASE_WEEK",
        request_sha256=request_sha256(request), manifest_sha256=capture["manifest_sha256"],
        financial_invocations=1, newly_executed_financial_invocations=0,
        account_seconds=capture["account_seconds"], history=history, ownership=proof,
        money=dict(terminal=money, history=path), array_count=packet.manifest["array_count"],
        raw_bytes=packet.manifest["raw_bytes"], encoded_bytes=packet.manifest["encoded_bytes"],
        wheel_sha256=identity["wheel_sha256"], native_nav=packet.result.native.nav,
        native_status=packet.result.native.status,
        original_fills=packet.result.native.order_execution.original_fill_count,
        source_counts=prepared["cases"]["BASE_WEEK"]["input_witness"]["source_counts"],
        long_account_qualification=False, economics_superiority_claim=False,
        original_capture=str((origin/"capture.json").relative_to(context.root)))
    save(root/"result.json", value)
    return dict(status="PASS_COLD_RECOVERY_REUSE_TWO_CONTROLS", financial_invocations=0,
        original_accounts_retained=3, recovered_account=value,
        budget_parity=budget_parity(_read_case(context, "BUDGET_V1").result,
                                    _read_case(context, "BUDGET_V2").result))


def reconcile(context):
    from . import joint166_pilot_prepare as inputs
    rows = {name:json.loads(((original_context(context).lane if name in {"BUDGET_V1", "BUDGET_V2"}
        else context.lane)/"cases"/name/"result.json").read_bytes()) for name in inputs.CASES}
    if sum(row["financial_invocations"] for row in rows.values()) != 4:
        raise ValueError("exactly four actual invocations required")
    parity = budget_parity(_read_case(context, "BUDGET_V1").result,
                          _read_case(context, "BUDGET_V2").result)
    result = dict(status="PASS_FOUR_BOUNDED_PILOTS_NOT_LONG_ACCEPTANCE", cases=rows,
                  financial_invocations=4, newly_executed_financial_invocations=1,
                  budget_parity=parity, long_replays_remaining=5)
    save(context.lane/"result.json", result)
    return result


def main():
    mode, action = os.environ.get("Q121_JOINT_PILOT_MODE"), sys.argv[1]
    context = lane.Context(mode)
    lane.verify(context)
    if mode == "source":
        if action != "pure":
            raise ValueError("source worker only runs pure qualification")
        return pure(context)
    lane.configure_runtime()
    value = (stage(context) if action == "stage" else load()[1] if action == "surface" else
             recover(context) if action == "recover" else reconcile(context) if action == "reconcile"
             else case(context, action))
    save(context.lane/"commands"/action/"result.json", value)
    print(json.dumps(value, sort_keys=True, allow_nan=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
