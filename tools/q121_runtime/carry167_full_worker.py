"""Exact artifacts and zero-account preparation before a distinct full-study grant."""
import json
import sys

from . import qualify as q
from . import carry167_full_lane as lane
from .carry167_full_run import worker_admission


def pure(context):
    from .joint166_full_inputs import isolated_packages
    from .carry167_live_capture_lane import CaptureSourceBoundary
    from .packet_a_source import NoNative, no_runtime_io, IO_DENIALS
    isolated_packages(context.root)
    native, execution = NoNative(), CaptureSourceBoundary()
    sys.meta_path[:0] = [native, execution]
    original = None
    try:
        import numpy
        sys.addaudithook(no_runtime_io)
        from .packet_native.worker import pure as run
        return run(context)
    except BaseException as error:
        original = error
        raise
    finally:
        try:
            execution.verify_loaded()
            q.save(context.lane / "commands/pure/boundary.json", dict(native=native.denied, execution=execution.denied,
                io=IO_DENIALS, financial_invocations=0))
            if native.denied or execution.denied or IO_DENIALS: raise ValueError("full Carry cold boundary violated")
        except BaseException as auxiliary:
            if original is None: raise
            original.add_note("full Carry cold custody: " + type(auxiliary).__name__ + ": " + str(auxiliary))


def worker(context, name):
    sealed = lane.verify(context)
    worker_admission(context, name, sealed)
    if name == "pure": return pure(context)
    if name == "stage":
        from .dust164_candidate import stage
        stage(context.native_receipt, receipt_path=context.candidate, target=context.roots[2], wheel_directory=context.wheels,
              require_output_seal=True, python=context.python, scope="FULL_CARRY_PREPARATION_CURRENT_SOURCE_NOT_INSTALLED_CORE")
        return 0
    if name == "surface":
        from .lineage167_public_worker import surface
        return surface(context)
    if name == "prepare" and context.mode == "prepare":
        from .carry167_pilot_worker import _zero_account
        from .carry167_full_preparation import run
        return _zero_account(lambda: run(context))
    if name == "study-carry-mode4" and context.mode == "runtime":
        from .carry167_coordinator import run
        run(context)
        return 0
    if name == "reconcile" and context.mode == "runtime":
        from .carry167_pilot_worker import _zero_account
        def action():
            result = lane.read(context.lane / "study/result.json")
            if (result["status"] != "COMPLETE_CURRENT_CARRY_STUDY_PENDING_ACCEPTANCE"
                    or result["archive_readback"]["status"] != "PASS_COMPLETE_RECORD_STREAM"
                    or result["proposals"] != 3584 or result["folds"] != 28):
                raise ValueError("complete original current Carry study/readback required")
            q.save(context.lane / "reconciliation.json", dict(status="PASS_FULL_CURRENT_CARRY_PENDING_PHASE_ACCEPTANCE",
                study_result_sha256=q.digest(context.lane / "study/result.json"), financial_invocations=0,
                whole_phase_qualified=False, public_speedup_qualified=False))
        _zero_account(action)
        return 0
    raise ValueError("registered full Carry worker/mode required")
