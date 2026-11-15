"""One fixed financial invocation per durable case, then full cold custody."""
from dataclasses import asdict
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace as NS

from . import qualify as q
from .native_work167_public_oracle import check, packet, require


def raw_rejection(request, native):
    from quantbt.optimization.financial_work_capture import financial_execution_work
    from quantbt.optimization.work_capture import _safe_note
    owner = None
    error = None
    result = None
    with financial_execution_work(request, native, "feedback") as work:
        owner = work.call("construct", native.NativeFeedbackSessionCore.from_financial_request, request)
        try:
            require(work.call("advance", owner.advance_orders) is not None, "registered raw decision missing")
            try:
                work.call("getter", owner.financial_actual_work_snapshot)
            except RuntimeError:
                pass
            else:
                raise ValueError("active owner leaked actual-work facts")
            try:
                work.call("submit", owner.submit_orders, (None, None))
            except (ValueError, TypeError, AttributeError) as failure:
                error = failure
                work.recover(owner, failure)
                try:
                    result = work.call("result", owner.financial_result)
                    failure.quantbt_financial_partial = result
                    work.result(result)
                except BaseException as auxiliary:
                    _safe_note(failure, "raw rejection partial capture failed: " + type(auxiliary).__name__)
                raise
            else:
                raise ValueError("malformed callback tuple unexpectedly accepted")
        except BaseException as failure:
            error = failure
            raise
        finally:
            try:
                work.call("close", owner.close)
            except BaseException as auxiliary:
                work.cleanup_failed(auxiliary)
                if error is None:
                    raise
                _safe_note(error, "raw rejection cleanup failed: " + type(auxiliary).__name__)


def execute(context, name, *, output=None):
    from .native_work167_public_surface import identity
    from .native_work167_fixtures import build_request, expected, place_command
    from .limited165.packets import read_packet
    native, core, candidate, origin = identity(context)
    from quantbt.optimization.work_capture import capture_actual_work
    from quantbt.optimization.financial_work_capture import NativeWorkBinding
    from quantbt.optimization.native_work_snapshot import read_native_work
    from quantbt.metrics.financial_wfo import financial_wfo_request_identity
    request, wanted = build_request(name), expected(name)
    out = context.lane / "cases" / name if output is None else output
    out.mkdir(parents=True, exist_ok=False)
    binding = NativeWorkBinding(origin["extension"], origin["extension_sha256"],
        q.digest(context.lane / "commands/native-build/rust-pins.json"),
        q.digest(context.lane / "commands/surface/receipt.json"))
    sealed = json.loads((context.lane / "seal.json").read_bytes())
    revision = sealed["python_producer_revision"]
    request_hash = financial_wfo_request_identity(request)
    q.save(out / "intent.json", dict(case=name, request_sha256=request_hash, expected=wanted,
        source_seal_sha256=q.digest(context.lane / "seal.json"), artifact=origin,
        financial_invocations_authorized=1, pid=os.getpid(), native_owner_id_scope="PROCESS_LOCAL"))
    seen = []
    class Strategy:
        entered = False
        def on_order_event(self, ctx):
            seen.append(int(ctx.received_at))
            if name == "CALLBACK_ERROR" and ctx.known_balance_count(0, 1) > 0:
                ctx.submit(place_command(cancel=True))
                raise RuntimeError("REGISTERED_CALLBACK_FAILURE_AFTER_FIRST_FILL")
            if not self.entered:
                self.entered = True
                return (place_command(),)
            return ()
    result, error, capture = None, None, None
    try:
        with capture_actual_work(run_id="native-work-" + name, producer_revision=revision,
                native_work_binding=binding) as capture:
            if name == "RAW_REJECT": raw_rejection(request, native)
            elif name.startswith("FACTS_"):
                endpoint = core.QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level=request.retention)
                result = endpoint.simulate(financial_request=request)
            else:
                strategy_mode = name in ("CALLBACK", "CALLBACK_ERROR")
                endpoint = core.QuantBTEndpoint.event_driven(input_mode="strategy" if strategy_mode else "orders",
                    accounting_backend="native_currency_v1", backend="rust", profile="audit")
                result = endpoint.simulate(financial_request=request, **({"strategy": Strategy()} if strategy_mode else {}))
    except BaseException as failure:
        error = failure
        partial = getattr(failure, "quantbt_financial_partial", None)
        if result is None and partial is not None:
            result = NS(native=partial, metadata=dict(registered_failure=name), observation_history=None)
    telemetry = None
    try:
        telemetry = None if capture is None else capture.financial_snapshot()
        work_data = dict(status="NO_CAPTURE_AVAILABLE") if telemetry is None else telemetry.metadata()
    except BaseException as failure:
        work_data = dict(status="CAPTURE_FAILED", error_type=type(failure).__name__)
    q.save(out / "work.json", work_data)
    try:
        unchanged = financial_wfo_request_identity(request) == request_hash
    except BaseException:
        unchanged = False
    q.save(out / "dispatch.json", dict(user_received_times=seen, exception_type=None if error is None else
        type(error).__module__ + "." + type(error).__qualname__, original_request_unchanged=unchanged))
    saved, manifest = packet(out / "packet", result, binding=dict(case=name, request_sha256=request_hash,
        wheel_sha256=candidate["wheel_sha256"], native_source_sha256=binding.native_source_sha256), error=error)
    # No finance-success assertion occurs until complete original bytes are saved.
    require(unchanged, "original request was mutated during dispatch")
    require(telemetry is not None, "telemetry capture unavailable")
    require(error is not None if name in ("CALLBACK_ERROR", "RAW_REJECT") else error is None, "registered outcome")
    require(len(telemetry.records) == 1 and telemetry.identity_status == "VERIFIED_CLOSED", "one exact bridge attempt")
    record = telemetry.records[0]
    require(record.capture_complete and record.request_contract == request_hash, "complete original work/request")
    require(record.user_callbacks == len(seen), "true user callback delegation count")
    require(record.native_work == read_native_work(saved.result.native.actual_work), "saved native work equals bridge")
    require(record.outcome == ("FAILED" if error is not None else "COMPLETE"), "failure is not success")
    oracle = check(saved.result, wanted, case=name)
    live = result.native.actual_work
    try:
        live.original_nonzero_fills = 999
    except (AttributeError, TypeError):
        pass
    else:
        raise ValueError("native work getter is mutable")
    require(read_native_work(result.native.actual_work) == record.native_work, "native scalar getter detached/frozen")
    q.save(out / "result.json", dict(status="PASS_EXACT_NATIVE_WORK_AND_INDEPENDENT_FINANCE", case=name,
        packet_manifest_sha256=manifest["manifest_sha256"], expected_failure=error is not None,
        user_callbacks=len(seen), bridge=asdict(record), financial=oracle, source=origin,
        financial_invocations=1, optimizer_proposals=0))
    return 0


def main(context, name):
    if name == "pure":
        from .native_work167_public_lane import pure
        return pure(context)
    if name == "stage":
        from .dust164_candidate import stage
        stage(context.lane / "commands/native-build/receipt.json", receipt_path=context.candidate,
            target=context.roots[2], wheel_directory=context.wheels, require_output_seal=True,
            python=context.python, scope="NATIVE_WORK_V1_LOCAL_NOT_RELEASE_OR_INSTALLED_CORE")
        return 0
    if name == "surface":
        from .native_work167_public_surface import surface
        return surface(context)
    if name.startswith("control-"): return execute(context, name.removeprefix("control-"))
    if name == "reconcile":
        from .native_work167_fixtures import CASES
        records = [json.loads((context.lane / "cases" / case / "result.json").read_bytes()) for case in CASES]
        require(all(row["status"] == "PASS_EXACT_NATIVE_WORK_AND_INDEPENDENT_FINANCE" for row in records), "all eight cases")
        common = [row["financial"]["balances"] for row in records if row["case"] in ("STATIC", "CALLBACK", "PACKAGE")]
        require(common[0] == common[1] == common[2], "static/callback/package shared monetary law")
        q.save(context.lane / "reconciliation.json", dict(status="PASS_EIGHT_UNIQUE_INVOCATIONS_AND_COLD_PACKETS",
            financial_invocations=8, expected_failures=2, successful_accounts=6, monetary_parity=True,
            case_result_hashes={case:q.digest(context.lane / "cases" / case / "result.json") for case in CASES}))
        return 0
    raise ValueError("unregistered native work public worker")
