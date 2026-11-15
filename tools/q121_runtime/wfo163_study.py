"""Approved public studies only; external admission/resource controller required.

This entrypoint does not grant admission, resume WFO, publish, or launch a queue.
"""
from __future__ import annotations

import argparse
from dataclasses import replace
from pathlib import Path
from time import perf_counter

import pandas as pd

from examples import q121_public_carry as carry, q121_public_ta as ta
from quantbt import QuantBTEndpoint
from quantbt.financial_wfo import FinancialWfoWindowV1
from quantbt.optimization.meta_selection.config import MetaHistoryContext
from quantbt.optimization.meta_selection.history import MetaHistory
from quantbt.optimization.meta_selection.observer import market_signature
from quantbt.optimization.meta_selection.persistence import retention_chunk
from quantbt.wfo_execution import execute_window, stitch_execution_windows
from tools.q121_runtime.wfo163_carry_fill_oracle import audit_actual_carry
from tools.q121_runtime.wfo163_pilot import LANE
from tools.q121_runtime.wfo163_public_market import prepare
from tools.q121_runtime.wfo163_risk_probe import original_calendar
from tools.q121_runtime.wfo163_study_archive import StudyEvidenceArchive
from tools.q121_runtime.wfo163_study_reporting import (
    account_parity, check_attempts, report_mode4, retain, retain_account, save, values,
)


class ArchivedHistory(MetaHistory):
    """Retain completed origin evidence, not optimizer/account checkpoints."""

    def __init__(self, archive, output):
        super().__init__()
        self.archive, self.output, self.completed = archive, output, set()

    def append(self, revision):
        rid = super().append(revision)
        if rid not in self.completed:
            self.archive.append(retention_chunk(revision, chunk_id="revision:"+rid))
            receipt = dict(stage="ORIGIN_OBSERVED", revision_id=rid,
                task_id=revision.task.task_id, origin=revision.task.origin.isoformat(),
                candidates=len(revision.task.candidates), outcomes=len(revision.outcomes),
                available_at=revision.revision_available_at.isoformat(),
                checkpoint_recovery="NOT_PROVIDED")
            save(self.output/f"origin-{len(self.completed):02d}.json", receipt)
            self.completed.add(rid)
            print(receipt, flush=True)
        return rid


def make_endpoint(recipe, mode, facts, *, preserve_undefined_oos=False):
    if type(preserve_undefined_oos) is not bool or preserve_undefined_oos and (recipe, mode) != ("carry", "mode4"):
        raise ValueError("registered OOS successor applies only to Carry Mode4")
    active, trials = ("active", 128) if mode == "mode4" else ("off", 256)
    base = (ta.make_endpoint(active, trials=trials) if recipe == "ta" else
        carry.make_endpoint(carry.make_provider(facts), meta_mode=active, trials=trials))
    wf = base.config.walkforward_config
    metadata = {**wf.metadata, "research_retention": "full_trial_ledger",
        "financial_retention": "score"}
    if preserve_undefined_oos:
        metadata["financial_undefined_oos_policy"] = "preserve_undefined_v1"
    wf = replace(wf, metadata=metadata, optuna_trials=trials, random_seed=731,
        optuna_early_stopping=None, sampler_config=None, sampler_warm_start=(),
        optimization_mode="mode_4_is_only_robust" if mode == "mode4" else "mode_5_full_robust",
        optimization_schedule="per_fold_causal" if mode == "mode4" else "global",
        candidate_selection_metric="is_only_robust" if mode == "mode4" else "full_robust")
    return QuantBTEndpoint(replace(base.config, walkforward_config=wf))


def output_path(output, *, custody_root=None):
    output = Path(output)
    parent = LANE if custody_root is None else Path(custody_root)
    if not parent.is_absolute() or parent != parent.resolve() or parent.is_symlink():
        raise ValueError("canonical explicit custody root required")
    if (not output.is_absolute() or output != output.resolve() or output.is_symlink()
            or output.exists() or output.parent != parent):
        raise ValueError("output must be a canonical new direct subdirectory under LANE")
    return output


def window(recipe, endpoint, frame, params, index, fold=None):
    if recipe == "ta":
        return ta.strategy(frame, params, index if fold is None else fold.train_index, index, fold)
    return FinancialWfoWindowV1(route="event_driven", index=index,
        provider=endpoint.config.wfo_financial_provider, params=params,
        interval_ns=3_600_000_000_000, source_signature=market_signature(frame, index))


def deployment(recipe, endpoint, frame, folds, params):
    return stitch_execution_windows([window(recipe, endpoint, frame, params[f.fold_id],
        f.test_index, f) for f in folds], frame.index)


def replay(recipe, endpoint, frame, payload, label, archive, facts, output):
    from quantbt.optimization.work_lineage import task_scope
    config = endpoint.config.wfo_execution_config
    retention = "score" if recipe == "carry" else "minimal"
    with task_scope("selected_replay", labels=(("generation_contract",
            "prebuilt_financial_window_no_strategy_dispatch_v1"), ("policy", label), ("retention", retention))):
        score = execute_window(replace(config, report_level=retention),
            frame, payload, symbols=["ETHUSDT"])
    retain_account(archive, label+":score", score)
    with task_scope("selected_replay", labels=(("generation_contract",
            "prebuilt_financial_window_no_strategy_dispatch_v1"), ("policy", label), ("retention", "audit"))):
        audit = execute_window(replace(config, report_level="audit"),
            frame, payload, symbols=["ETHUSDT"])
    retain_account(archive, label+":audit", audit)
    save(output/(label+"-archive.json"), archive.manifest())
    parity = account_parity(score, audit)
    oracle = (audit_actual_carry(audit, payload.prepare("audit").request, facts)
        if recipe == "carry" else dict(status="NOT_APPLICABLE"))
    retain(archive, label+":metrics", values(score.full_report()))
    return score, dict(parity=parity, oracle=oracle,
        metrics=values(score.full_report()), executions=2,
        account_policy="ONE_ORIGINAL_ENGINE_ACCOUNT_NOT_DIAGNOSTIC_NAV_CONCAT")


def run(recipe, mode, output, *, preserve_undefined_oos=False, custody_root=None):
    if recipe not in {"ta", "carry"} or mode not in {"mode4", "mode5"}:
        raise ValueError("registered recipe/mode required")
    output = output_path(output, custody_root=custody_root)
    output.mkdir()
    archive = StudyEvidenceArchive(output/"evidence", maximum_bytes=128*1024**2, codec="xz")
    started = perf_counter()
    try:
        frame, facts, market = prepare(LANE/"market-pack", LANE/"market-facts-review-v3.json",
            LANE/"market-pack/boundary-20240501-host", start=1577836800000, stop=1714521600000)
        endpoint = make_endpoint(recipe, mode, facts, preserve_undefined_oos=preserve_undefined_oos)
        folds = original_calendar(frame.index)
        if (len(folds) != 28 or any(len(f.train_index) != 730*24 for f in folds)
                or folds[0].test_index[0] != pd.Timestamp("2022-01-01T01:00Z")
                or folds[-1].test_index[-1] != pd.Timestamp("2024-05-01T00:00Z")):
            raise ValueError("registered 28 monthly / 730D calendar differs")
        manifest = dict(schema="quantbt.q121163.public_study.v1", recipe=recipe, mode=mode,
            recipe_id=ta.RECIPE_ID if recipe == "ta" else carry.RECIPE_ID,
            market_identity=market.identity, custody_identity=market.custody_identity,
            trials=128 if mode == "mode4" else 256, folds=28, seed=731,
            sampler="legacyTPE", meta="active_ridge_origin_sum_v1" if mode == "mode4" else "off",
            clock="DEFAULT_ELAPSED_HISTORICAL_REPLAY", corpus="historical_counterfactual",
            financial_undefined_oos_policy="preserve_undefined_v1" if preserve_undefined_oos else "raise",
            publication="NOT_AUTHORIZED", resource_admission="EXTERNAL_CONTROLLER_OWNED")
        save(output/"manifest.json", manifest)
        context = MetaHistoryContext(ArchivedHistory(archive, output),
            "q121163-public-"+recipe+"-"+market.identity, "ETHUSDT", "1h", output.name)
        result = endpoint.backtest(data=frame,
            param_ranges=ta.PARAM_RANGES if recipe == "ta" else carry.PARAM_RANGES,
            **({"meta_history": context} if mode == "mode4" else {}))
        # Retain original finance and typed ledgers before any checker/report.
        retain_account(archive, "original-final", result)
        wf = result.metadata["walk_forward"]
        artifact = wf["research_audit"]
        for name in artifact.table_names:
            for chunk in artifact.chunks(name):
                archive.append(chunk)
        retain(archive, "research-manifests", dict(run=artifact.run_manifest,
            search=artifact.search_space_manifest, instrument=artifact.instrument_manifest))
        if mode == "mode4":
            retain(archive, "meta-selection", wf["meta_selection"])
        save(output/"original-archive.json", archive.manifest())
        attempts = check_attempts(artifact, mode, folds)
        if mode == "mode4":
            records = wf["meta_selection"]["records"]
            native_params = {r["fold_id"]: r["native_selected_params"] for r in records}
            applied_params = {r["fold_id"]: r["selected_params"] for r in records}
            applied = deployment(recipe, endpoint, frame, folds, applied_params)
        else:
            applied = window(recipe, endpoint, frame, wf["params"], frame.index)
        scored, applied_report = replay(recipe, endpoint, frame, applied,
            "applied" if mode == "mode4" else "full-development", archive, facts, output)
        applied_report["original_final_parity"] = account_parity(result, scored)
        if mode == "mode4":
            del scored
            native, native_report = replay(recipe, endpoint, frame,
                deployment(recipe, endpoint, frame, folds, native_params), "same-pool-native",
                archive, facts, output)
            del native
            support = report_mode4(result, output)
        else:
            del scored
            native_report = None
            support = dict(status="NOT_APPLICABLE_RETROSPECTIVE_FULL_DEVELOPMENT",
                historical_causal_claim=False, independent_oos_claim=False,
                diagnostics_first_claim=False, uncertainty="NOT_ESTIMATED_NO_REGISTERED_CI_PROTOCOL")
        final = dict(**manifest, status="COMPLETED", attempts=attempts, support=support,
            applied=applied_report, same_pool_native=native_report,
            repeated_execution_cost="SEPARATE_SCORE_AND_AUDIT_REPLAYS_NO_NEW_SEARCH",
            seconds=perf_counter()-started, archive=archive.manifest(),
            embedded_archive_scope="BEFORE_COMPLETED_REPORT_CHUNK_FINAL_TOTALS_IN_ARCHIVE_JSON",
            checkpoint_recovery="NOT_PROVIDED", economic_superiority="NOT_REQUIRED")
        retain(archive, "completed-report", final)
        save(output/"result.json", final)
        (output/"result.md").write_text("# Public Study\n\n"+recipe+" / "+mode+"\n\n"
            +"Support: "+support["status"]+"\n\n"
            +"Attempts retained: "+str(attempts["attempts"])+"\n\n"
            +"Shortfalls: "+", ".join(support.get("shortfalls", ()))+"\n\n"
            +"Original account metrics and exact support masks: [JSON](result.json).\n\n"
            +"Negative economics retained; no new uncertainty estimator.\n\n"
            +"Full-development Mode5 is retrospective, not independent OOS.\n")
        save(output/"archive.json", archive.manifest())
        return final
    except BaseException as error:
        save(output/"failure.json", dict(status="FAIL_RETAINED", error_type=type(error).__name__,
            message=str(error), seconds=perf_counter()-started, archive=archive.manifest(),
            checkpoint_recovery="NOT_PROVIDED", completed_attempt_ledger="NOT_IMPLIED"))
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recipe", choices=("ta", "carry"), required=True)
    parser.add_argument("--mode", choices=("mode4", "mode5"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--preserve-undefined-oos", action="store_true")
    args = parser.parse_args()
    run(args.recipe, args.mode, args.output, preserve_undefined_oos=args.preserve_undefined_oos)


if __name__ == "__main__":
    main()
