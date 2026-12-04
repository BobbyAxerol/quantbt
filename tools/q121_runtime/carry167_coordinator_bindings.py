"""Original owner bindings; imported only after separate runtime admission."""
from dataclasses import replace
from functools import partial
from types import SimpleNamespace

from . import qualify as q
from .carry167_coordinator import CONTRACT, OPS, StudyInputs


def actual_inputs():
    from .carry167_live_pilot import OLD, verify_prepared_inputs
    from .carry167_pilot_inputs import load_inputs
    from .wfo163_study import make_endpoint
    from .wfo163_risk_probe import original_calendar
    verify_prepared_inputs()
    frame, facts, prepared = load_inputs(SimpleNamespace(lane=OLD))
    return StudyInputs(frame, facts, make_endpoint("carry", "mode4", facts, preserve_undefined_oos=True),
        tuple(original_calendar(frame.index)), prepared["market_identity"], prepared["custody_identity"], facts.source_identity)


def _execute(inputs, payload, retention, label):
    from quantbt.optimization.work_lineage import task_scope
    from quantbt.wfo_execution import execute_window
    with task_scope("selected_replay", labels=(("generation_contract",
            "prebuilt_financial_window_no_strategy_dispatch_v1"), ("policy", label), ("retention", retention))):
        return execute_window(replace(inputs.endpoint.config.wfo_execution_config, report_level=retention),
            inputs.frame, payload, symbols=["ETHUSDT"])


def _report(result, output):
    from .wfo163_study_reporting import report_mode4
    support = report_mode4(result, output)
    refs = []
    for name, maximum in (("decision-report.json", 16 * 1024**2), ("decision-report.md", 16 * 1024**2)):
        path = output / name
        if path.is_symlink() or not path.is_file() or path.stat().st_size > maximum:
            raise ValueError("complete private researcher report overflow retained")
        refs.append(dict(path=str(path), sha256=q.digest(path), bytes=path.stat().st_size))
    return {**support, "private_complete_report_files": refs}


def _readback(writer, archived):
    from .carry167_study_archive import iter_records
    count = 0
    for record in iter_records(writer.root, manifest_sha256=archived["manifest_sha256"], limits=writer.limits):
        count += 1
    if count != archived["record_count"]: raise ValueError("whole archive readback census differs")
    return dict(status="PASS_COMPLETE_RECORD_STREAM", records=count, financial_qualification="SEPARATE_ORACLES")


def _summary(result):
    score = result.score
    return dict(nav=result.nav, raw_sharpe=score.raw_sharpe, metric_status=score.status.value,
        metric_reason=score.reason, daily_samples=score.sample_count, original_fills=score.original_fill_count,
        bankruptcy_at_ns=score.bankruptcy_at_ns)


def writer_factory(supplement_encoding="inline_v1"):
    if type(supplement_encoding) is not str or supplement_encoding not in ("inline_v1", "native_refs_v1"):
        raise ValueError("explicit supported study supplement encoding required")
    from .carry167_study_archive import StudyArchive
    return StudyArchive if supplement_encoding == "inline_v1" else partial(
        StudyArchive, supplement_encoding=supplement_encoding)


def actual_ops(*, supplement_encoding="inline_v1"):
    writer = writer_factory(supplement_encoding)
    from examples.q121_public_carry import PARAM_RANGES
    from quantbt.optimization.work_capture import capture_actual_work
    from quantbt.optimization.meta_selection.config import MetaHistoryContext
    from .carry167_study_capture import record_study
    from .carry167_study_provenance import StudySink, capture_meta
    from .wfo163_study import ArchivedHistory, deployment
    from .wfo163_study_reporting import account_parity, check_attempts, save
    from .wfo163_carry_fill_oracle import audit_actual_carry

    def capture(binding, native):
        return capture_actual_work(run_id=binding["run_id"], producer_revision=binding["python_producer_revision"],
            native_work_binding=native, lineage=True, maximum_records=100000)

    def history(inputs, output, sink):
        return MetaHistoryContext(ArchivedHistory(sink, output), "q121163-public-carry-" + inputs.market_identity,
            "ETHUSDT", "1h", output.name)

    result = SimpleNamespace(scope="ORIGINAL_PUBLIC_CARRY_BACKTEST", writer=writer, sink=StudySink,
        capture=capture, record=lambda sink, binding: record_study(sink, run_binding=binding,
            maximum_windows=CONTRACT["maximum_windows"], maximum_proposals=CONTRACT["proposals"]),
        meta=lambda sink, folds: capture_meta(sink, expected_fold_ids=folds), history=history,
        deployment=lambda inputs, params: deployment("carry", inputs.endpoint, inputs.frame, inputs.folds, params),
        execute=_execute, parity=account_parity,
        oracle=lambda result, payload, facts: audit_actual_carry(result, payload.prepare("audit").request, facts),
        attempts=check_attempts, report=_report, save=save, readback=_readback, summary=_summary, param_ranges=PARAM_RANGES)
    if set(vars(result)) != OPS: raise ValueError("complete current Carry original binding roster required")
    return result
