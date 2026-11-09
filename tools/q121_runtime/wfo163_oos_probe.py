"""Two fixed original Carry OOS accounts, no search or checkpoint recovery."""
from __future__ import annotations

import argparse
from dataclasses import replace
from pathlib import Path

from quantbt.backends.financial_wfo_scorer import FinancialWfoEndpointScorerV1
from quantbt.wfo_execution import execute_window

from .wfo163_carry_fill_oracle import audit_actual_carry
from .wfo163_pilot import LANE
from .wfo163_public_market import prepare
from .wfo163_risk_probe import original_calendar
from .wfo163_study import make_endpoint, window
from .wfo163_study_archive import StudyEvidenceArchive
from .wfo163_study_reporting import account_parity, retain, retain_account, save


def run(output):
    if output.exists() or output.is_symlink() or output.resolve().parent != LANE:
        raise ValueError("new fixed-proof output must stay in the registered lane")
    output.mkdir()
    archive = StudyEvidenceArchive(output/"evidence", maximum_bytes=4*1024**2, codec="xz")
    frame, facts, market = prepare(LANE/"market-pack", LANE/"market-facts-review-v3.json",
        LANE/"market-pack/boundary-20240501-host", start=1577836800000, stop=1714521600000)
    endpoint = make_endpoint("carry", "mode4", facts)
    wf = replace(endpoint.config.walkforward_config, metadata={
        **endpoint.config.walkforward_config.metadata,
        "financial_undefined_oos_policy": "preserve_undefined_v1"})
    scorer = FinancialWfoEndpointScorerV1(config=endpoint.config, wf_config=wf,
        symbols=["ETHUSDT"], meta_metric_support=True)
    folds = original_calendar(frame.index)
    rows = []
    for ordinal, params, expected in ((0, {"funding_lookback": 3, "entry_bps": 0.}, "VALID"),
            (8, {"funding_lookback": 57, "entry_bps": .2}, "ZERO_VARIANCE")):
        fold = folds[ordinal]
        payload = window("carry", endpoint, frame, params, fold.test_index)
        config = endpoint.config.wfo_execution_config
        score = execute_window(replace(config, report_level="score"), frame, payload, symbols=["ETHUSDT"])
        retain_account(archive, f"fold-{ordinal}:score", score)
        audit = execute_window(replace(config, report_level="audit"), frame, payload, symbols=["ETHUSDT"])
        retain_account(archive, f"fold-{ordinal}:audit", audit)
        parity = account_parity(score, audit)
        oracle = audit_actual_carry(audit, payload.prepare("audit").request, facts)
        measured = scorer(data=frame, output=payload, index=fold.test_index, fold=fold,
            params=params, context="post-selection outer OOS realization", trading_days=365)
        if score.score.status.value != expected or measured["financial_metric_status"] != expected:
            raise AssertionError("registered original Carry OOS disposition differs")
        evidence = measured["financial_undefined_oos_measurement"]
        if expected == "ZERO_VARIANCE":
            if (score.score.original_fill_count != 0 or evidence["returns"] != [0.]*30
                    or evidence["raw_sharpe"] is not None
                    or measured["meta_observation"]["status"] != "NO_VARIANCE"):
                raise AssertionError("failed-origin flat facts must not become a zero Sharpe or valid label")
        row = dict(fold_id=ordinal, params=params, status=expected,
            raw_sharpe=score.score.raw_sharpe, final_nav=float(score.nav),
            actual_fills=score.score.original_fill_count, samples=score.score.sample_count,
            evidence=evidence, parity=parity, accounting=oracle)
        retain(archive, f"fold-{ordinal}:disposition", row)
        rows.append(row)
    result = dict(status="PASS", scope="TWO_FIXED_ORIGINAL_OOS_CONTROLS_NOT_A_WFO_STUDY",
        market_identity=market.identity, custody_identity=market.custody_identity,
        optimizer_attempts=0, original_account_executions=6, rows=rows,
        archive=archive.manifest(), recovery="NOT_PROVIDED", publication="NOT_AUTHORIZED")
    save(output/"result.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args().output.resolve())
