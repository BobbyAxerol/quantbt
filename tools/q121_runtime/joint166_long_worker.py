"""One unique actual account per case, then lossless custody and cold oracles."""
import json
import os
from types import SimpleNamespace
import sys
import time

from . import joint166_long_lane as lane
from .controller_actual_lane import save
from .joint166_long_contract import CASES, CLOSING, OPENING, check_counts, complete_capture, evidence, fresh_case, match_request


def pure(context):
    from .joint166_full_inputs import isolated_packages
    from .packet_native.worker import pure as run
    isolated_packages(context.root)
    return run(context)


def load(context):
    lane.configure(context)
    from .controller_actual_worker import load as original
    return original(audit_budget_v2=True)


def stage(context):
    from .dust164_candidate import stage as install
    return install(lane.NATIVE/"commands/native-build/receipt.json",
        receipt_path=context.lane/"candidate.json", target=context.target,
        wheel_directory=lane.NATIVE/"wheels", require_output_seal=True,
        python=context.python, scope="FIVE_LONG_JOINT_ACCOUNTS_NOT_SCIENTIFIC_SUPERIORITY")


def surface(context):
    _, identity = load(context)
    save(context.lane/"commands/surface/identity.json", identity)
    return dict(status="PASS_EXACT_WHEEL_ZERO_ACCOUNT_SURFACE", financial_invocations=0)


def legacy_inputs(context, name):
    from examples.q121_public_ta import generate
    from .joint166_inputs import make_case
    from .joint166_pilot_prepare import restored
    original = SimpleNamespace(root=context.root, lane=lane.BASE/"joint-pilot-runtime-01")
    facts, _ = restored(original)
    joint = make_case(facts, name, opening_at_ns=OPENING, closing_at_ns=CLOSING, generate=generate)
    sha = match_request(joint.request, name, evidence(context.root))
    return joint, sha


def inputs(context, name):
    joint, legacy_sha = legacy_inputs(context, name)
    if joint.tape is None:
        return joint, legacy_sha
    from .joint166_identity import canonical_identity
    from .joint166_ta_bound import with_price_witness
    amended, witness = with_price_witness(joint)
    frozen = json.loads((lane.Context("source").lane/"successor-inputs.json").read_bytes())
    row = frozen["cases"][name]
    identity = canonical_identity(amended.request)
    if (row["legacy_sha256"] != legacy_sha or row["request_identity"] != identity
            or row["price_witness"] != witness or frozen["financial_invocations"] != 0):
        raise ValueError("frozen amended TA input/price witness drift before account")
    return amended, identity["sha256"]


def prepare_successors(context):
    from .joint166_full_inputs import isolated_packages, original_generator
    isolated_packages(context.root)
    from .packet_a_source import NoNative, no_runtime_io, IO_DENIALS
    from .joint166_source_boundary import SourceExecutionBoundary
    boundary, execution = NoNative(), SourceExecutionBoundary()
    execution.verify_loaded()
    sys.meta_path.insert(0, boundary)
    sys.meta_path.insert(0, execution)
    sys.addaudithook(no_runtime_io)
    original_generator(context.root)
    from .joint166_identity import canonical_identity
    from .joint166_ta_bound import with_price_witness
    rows = {}
    for name in ("Pnew5", "Pnew10"):
        joint, sha = legacy_inputs(context, name)
        amended, witness = with_price_witness(joint)
        rows[name] = dict(legacy_sha256=sha, request_identity=canonical_identity(amended.request),
                          price_witness=witness)
        save(context.lane/"inputs"/(name+".json"), rows[name])
        print("FROZEN_AMENDED_TA "+name+" "+rows[name]["request_identity"]["sha256"], flush=True)
    execution.verify_loaded()
    if boundary.denied or execution.denied or IO_DENIALS:
        raise ValueError("source-only amended input boundary denied")
    value = dict(schema="quantbt.joint166.amended_ta_inputs.v1", cases=rows,
                 financial_invocations=0, source_census_sha256=lane.q.digest(context.root/lane.CENSUS))
    save(context.lane/"successor-inputs.json", value)
    return value


def origin(context, name):
    return lane.PREVIOUS if name in {"P0", "Pcash5"} else context.lane


def recover(context):
    from .joint166_archive_v2 import read_output
    recovered = {}
    for name in ("P0", "Pcash5"):
        root = origin(context, name)/"cases"/name
        row = json.loads((root/"result.json").read_bytes())
        capture = json.loads((root/"capture.json").read_bytes())
        packet = read_output(root/"packet", manifest_sha256=capture["manifest_sha256"])
        complete_capture(packet, capture["binding"])
        if (row["status"] != "PASS_ACTUAL_LONG_ACCOUNT_AND_COLD_ACCOUNTING"
                or row["binding"] != capture["binding"] or row["daily_valid_count"] != 730):
            raise ValueError("original long account capture/result mismatch")
        recovered[name] = dict(result_sha256=lane.q.digest(root/"result.json"),
                               manifest_sha256=capture["manifest_sha256"], binding=capture["binding"])
    value = dict(status="PASS_TWO_COMPLETED_LONG_ACCOUNTS_REUSED", cases=recovered, financial_invocations=0)
    save(context.lane/"commands/recover/recovered.json", value)
    return value


def failed(context, root, error, binding):
    from .controller_route_custody import packet_arguments, retain_failure
    from .joint166_archive_v2 import Limits, write_output
    from .limited165.packets import write_packet
    custody = retain_failure(error, source_pins=lane.verify(context)["pins"])
    partial, original = packet_arguments(custody)
    if custody.native is not None:
        if partial is None:
            partial = SimpleNamespace(native=custody.native, metadata=None, observation_history=None)
        manifest = write_output(root/"failed-packet", partial, binding=binding,
            provenance=dict(kind="actual_native", fidelity="FAILED_LONG_ACCOUNT_UNCERTIFIED"),
            exception=original, limits=Limits(max_raw_bytes=512*1024**2))
    else:
        manifest = write_packet(root/"failed-packet", None, binding=binding,
            provenance=dict(kind="actual_native", fidelity="FAILED_LONG_ACCOUNT_UNCERTIFIED"),
            exception=original, failure_custody=True)
    save(root/"failed-account.json", dict(status="FAIL_RETAINED", route=custody.route,
        financial_invocations_attempted=1, manifest_sha256=manifest["manifest_sha256"], automatic_retry=False))


def daily_facts(history, request):
    import numpy as np
    buffers = history.buffers
    indexes = np.flatnonzero(buffers["kinds"] == 4)
    rows, previous = [], request.financial.observation_plan.opening_at
    for index in indexes:
        valid, value = bool(buffers["valid"][index]), float(buffers["nav"][index])
        if valid != bool(np.isfinite(value)):
            raise ValueError("daily NAV validity/nonfinite mismatch")
        closing = int(buffers["clocks"][index, 0])
        rows.append(dict(period_start=previous, period_end=closing, nav=value if valid else None, valid=valid))
        previous = closing
    opening_valid = bool(buffers["valid"][0])
    return dict(schema="quantbt.joint166.actual_daily_nav.v1", numeraire="USDT", calendar="UTC",
        opening_at=request.financial.observation_plan.opening_at,
        closing_at=request.financial.as_of, opening_valid=opening_valid,
        opening_nav=float(buffers["nav"][0]) if opening_valid else None,
        external_flow_count=int(buffers["flow_counts"].sum()), periods=rows,
        source="ACTUAL_NATIVE_OBSERVATIONS_AFTER_INDEPENDENT_COLD_RECONCILIATION",
        interpretation="RETROSPECTIVE_REAL_PRICES_MODELED_EXECUTION_NOT_INDEPENDENT_OOS")


def case(context, name):
    root = context.lane/"cases"/name
    fresh_case(root, name)
    core, identity = load(context)
    started = time.perf_counter()
    joint, sha = inputs(context, name)
    prepared = time.perf_counter()-started
    request = joint.request
    binding = dict(case_id=name, request_sha256=sha, wheel_sha256=lane.WHEEL_SHA,
                   source_seal_sha256=lane.q.digest(context.lane/"seal.json"))
    endpoint = core.QuantBTEndpoint.event_driven(input_mode="strategy", backend="rust",
        accounting_backend="native_currency_v1", profile="audit")
    strategy = joint.strategy()
    save(root/"account-intent.json", dict(case_id=name, binding=binding, identity=identity,
        financial_invocations_authorized=1, original_optimizer_proposals=0, automatic_retry=False))
    started = time.perf_counter()
    try:
        result = endpoint.simulate(financial_request=request, strategy=strategy)
    except BaseException as error:
        failed(context, root, error, binding)
        raise
    simulated = time.perf_counter()-started
    from .joint166_archive_v2 import Limits, read_output, write_output
    started = time.perf_counter()
    manifest = write_output(root/"packet", result, binding=binding,
        provenance=dict(kind="actual_native", fidelity="REAL_PRICES_MODELED_EXECUTION_RETROSPECTIVE"),
        limits=Limits(max_raw_bytes=512*1024**2))
    captured = time.perf_counter()-started
    save(root/"capture.json", dict(binding=binding, identity=identity, manifest_sha256=manifest["manifest_sha256"],
        financial_invocations=1, prepare_seconds=prepared, public_simulate_seconds=simulated,
        capture_seconds=captured, raw_bytes=manifest["raw_bytes"], encoded_bytes=manifest["encoded_bytes"]))
    from .controller_controls_output import json_report_bytes
    from .limited165.packets import _publish
    for label, value, public in (("financial-report", result.summary(), False),
                                 ("public-report", endpoint.full_report(), True)):
        _publish(root, label+".json", json_report_bytes(value, public=public))
    started = time.perf_counter()
    packet = read_output(root/"packet", manifest_sha256=manifest["manifest_sha256"])
    complete_capture(packet, binding)
    from .joint166_history import validate_history
    from .controller_actual_ownership import native_getters, snapshot_copies
    from .joint166_accounting import audit, audit_history
    from .joint166_documents import read_document, write_document
    history, history_proof = validate_history(packet.result, request)
    check_counts(name, history_proof, packet.result.native)
    ownership = dict(**native_getters(result.native, controller_required=joint.tape is not None),
                     **snapshot_copies(result.observation_history))
    save(root/"ownership.json", ownership)
    money = dict(terminal=audit(request, packet.result), history=audit_history(request, packet.result))
    document_binding = dict(binding, financial_manifest_sha256=manifest["manifest_sha256"])
    document = write_document(root/"accounting", money, binding=document_binding)
    if read_document(root/"accounting", manifest_sha256=document["manifest_sha256"], binding=document_binding) != money:
        raise ValueError("whole independent cold-document readback mismatch")
    save(root/"accounting-reference.json", dict(document, binding=document_binding))
    if not money["terminal"]["financial_pass"] or not money["history"]["financial_pass"]:
        raise ValueError("independent long-account accounting incomplete; original packet retained")
    daily = daily_facts(history, request)
    _publish(root, "daily-nav.json", json_report_bytes(daily))
    cold_seconds = time.perf_counter()-started
    native = packet.result.native
    value = dict(status="PASS_ACTUAL_LONG_ACCOUNT_AND_COLD_ACCOUNTING", case_id=name, binding=binding,
        financial_invocations=1, manifest_sha256=manifest["manifest_sha256"], accounting_document=document,
        prepare_seconds=prepared, public_simulate_seconds=simulated, capture_seconds=captured,
        cold_seconds=cold_seconds, history=history_proof, ownership=ownership, nav=native.nav,
        native_status=native.status, order_count=native.order_execution.order_count,
        original_fills=native.order_execution.original_fill_count,
        lifecycle_complete=money["terminal"]["lifecycle_complete"],
        daily_valid_count=sum(row["valid"] for row in daily["periods"]),
        economic_inference="SEPARATE_REGISTERED_REDUCER_REQUIRED")
    save(root/"result.json", value)
    return value


def reconcile(context):
    rows = {name:json.loads((origin(context, name)/"cases"/name/"result.json").read_bytes()) for name in CASES}
    if any(row["status"] != "PASS_ACTUAL_LONG_ACCOUNT_AND_COLD_ACCOUNTING"
           or row["financial_invocations"] != 1 for row in rows.values()):
        raise ValueError("all five unique captured long accounts and accounting required")
    value = dict(status="PASS_FIVE_LONG_ACCOUNTS_ECONOMICS_PENDING", cases=rows,
                 accepted_financial_invocations=5, attempted_financial_invocations=6,
                 retained_failed_prefixes=1, optimizer_proposals=0, automatic_retry=False)
    save(context.lane/"result.json", value)
    return value


if __name__ == "__main__":
    context = lane.Context(os.environ["Q121_LONG_MODE"])
    lane.verify(context)
    name = sys.argv[1]
    if name == "pure" and context.mode == "source":
        raise SystemExit(pure(context))
    if name == "prepare" and context.mode == "source":
        value = prepare_successors(context)
        print(json.dumps(value, sort_keys=True), flush=True)
        raise SystemExit(0)
    if context.mode != "runtime" or name not in context.order:
        raise ValueError("registered source/actual long worker required")
    value = (stage(context) if name == "stage" else surface(context) if name == "surface"
             else recover(context) if name == "recover"
             else reconcile(context) if name == "reconcile" else case(context, name))
    print(json.dumps(value, sort_keys=True), flush=True)
