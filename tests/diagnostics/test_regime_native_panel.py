"""Source-linked direct-target folds with independent account and return checks."""

from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path
from statistics import mean

import numpy as np
import pytest

from examples.ri_research_panel import seal_panel
from quantbt.backends.native_strategy_ir import NativeIRFold
from quantbt.backends.native_wfo import NativeTargetWfoRuntimeV2
from quantbt.backends.target_wfo_work import TargetWfoWorkCapture
from quantbt.diagnostics import (
    AccessPolicy, AccessWitness, AlphaDiagnostics, DiagnosticContext, DiagnosticObservation, DiagnosticResearch,
    DiagnosticTrial, freeze_regime_trial_ledger,
)
from quantbt.diagnostics.regime_capture import TargetCaptureRegistration, TargetCaptureTrial, qualify_target_capture
from quantbt.diagnostics.regime_native_panel import RESET_PATH, RESET_PROFILE, RESET_SCHEMA, native_reset_output
from quantbt.mode5.dossier.records import Record
from tests.diagnostics.test_regime_native_evidence import native_module, original_directory, save
from tests.test_phase66_rust_target_vectorized import _target_fixture

HOUR = 3_600_000_000_000
METRIC = "net_simple_mean.v1"
ROLE = "development"
CAPITAL = 10_000.
IDS = (2**64-1, 2**53+1, 2**53)
UNITS = (1, -1, 0)
FOLDS = (NativeIRFold(10, 0, 0, 4, 4, 8), NativeIRFold(20, 0, 0, 8, 8, 12))


def _oracle(prices, funding, units):
    # The strategy is flat at both reset openings and enters once at the second close.
    fill = prices[1] * (1 + units * .0002)
    fee = abs(units) * 1.5 * fill * .0005
    equity = [CAPITAL, CAPITAL - units * 1.5 * (fill - prices[1]) - fee]
    for bar in (2, 3):
        equity.append(equity[-1] + units * 1.5 * (prices[bar] - prices[bar-1] - prices[bar]*funding[bar]))
    returns = [close / opening - 1 for opening, close in zip((CAPITAL, *equity[:-1]), equity, strict=True)]
    return equity, returns, fee


def _read(root, owner, research, rows, records, ready):
    start, end = research.witness.start_ns, research.witness.end_ns
    clocks = {name: (start, end, ready) for name in records}
    clocks["bank"] = (start-HOUR, start-HOUR//2, start-HOUR//2)
    request = seal_panel(root, owner, research, records, clocks=clocks)
    return owner.qualify_regime_panel(rows, **request), request


def _assert_controls(tmp_path, owner, research, rows, records, ready, request):
    policy = owner.access
    owner.access = replace(policy, cutoff_ns=ready-1)
    with pytest.raises(PermissionError, match="future or immature"):
        owner.qualify_regime_panel(rows, **request)
    owner.access = replace(policy, manifests=policy.manifests[:-1])
    with pytest.raises(PermissionError, match="not authorized"):
        owner.qualify_regime_panel(rows, **request)
    owner.access = policy

    for fault, message in (
        ("fold", "capture roster"), ("clock", "exact fold, clock"), ("candidate", "capture roster"),
        ("request", "captured request"), ("cost", "score and compact parity"),
        ("metric", "metric, partition or trial ledger"), ("future", "opening-available"),
        ("marks", "booked costs do not reconcile"),
    ):
        paths, partition = records["paths"].data, records["partition"].data
        if fault == "fold":
            paths["registration"]["fold_id"] = 99
        elif fault == "clock":
            paths["registration"]["mark_times_ns"][0] += 1
        elif fault == "candidate":
            paths["members"][0]["candidate_id"] = paths["members"][1]["candidate_id"]
        elif fault == "request":
            paths["members"][0]["request"]["score_id"] = "a" * 64
        elif fault == "cost":
            paths["members"][0]["output"]["total_fee"] += 1
        elif fault == "metric":
            paths["metric"]["unit"] = "points"
        elif fault == "future":
            partition["intervals"][0]["available_ns"] += 1
        elif fault == "marks":
            paths["members"][0]["output"]["fees"][1] += 1
        changed = records | dict(paths=Record.of(paths), partition=Record.of(partition))
        with pytest.raises(ValueError, match=message):
            _read(tmp_path / fault, owner, research, rows, changed, ready)

    paths = records["paths"].data
    first, second, third = paths["members"]
    first.update(output=None, reason="ORIGINAL_COMPACT_PATH_UNAVAILABLE")
    second["output"]["truncated"] = True
    # Controlled terminal case under an alternate source revision.
    third["output"].update(terminal_bar=1, equity=[CAPITAL, 0., 0., 0.])
    registration_id = paths["registration"]["fold_id"]
    entry = next(row for row in paths["capture"]["rows"]
                 if row["fold_id"] == registration_id and row["effective_candidate_id"] == third["candidate_id"])
    entry["path_score"]["liquidated"] = True
    entry["path_score"]["error"] = "CONTROLLED_TERMINAL_LOSS"
    old = Record.of(records["paths"].data["capture"]).identity
    new = Record.of(paths["capture"]).identity
    alternate = tuple(replace(row, source_ref=row.source_ref.replace(old, new)) for row in rows)
    ledger = freeze_regime_trial_ledger(research, alternate, path_kind=RESET_PATH)
    paths["ledger_snapshot_id"] = ledger.data["snapshot_id"]
    report, _ = _read(tmp_path / "incomplete", owner, research, alternate,
                      records | dict(ledger=ledger, paths=Record.of(paths)), ready)
    panel = report.data["panel"]
    assert panel["status"] == "UNAVAILABLE"
    assert [r["status"] for r in panel["native_reset"]["dispositions"]] == [
        "PATH_UNAVAILABLE", "TRUNCATED_PATH", "TERMINAL_ACCOUNT"]
    assert panel["native_reset"]["dispositions"][2]["original_error"] == "CONTROLLED_TERMINAL_LOSS"
    assert all(cell["rank"] is None for group in panel["states"] for cell in group["cells"])


def test_native_target_reset_panel(tmp_path):
    native = native_module()
    if not hasattr(native, "TARGET_WFO_ACTUAL_WORK_SCHEMA_VERSION"):
        pytest.skip("this native artifact predates target-WFO capture")
    index, prices, _, _, funding, _, cache, template = _target_fixture(symbols=1)
    origin = os.environ.get("QUANTBT_RI_NATIVE_MANIFEST")
    artifact = json.loads(Path(origin).read_bytes())["wheel_sha256"] if origin else sha256(
        Path(native._quantbt_native.__file__).read_bytes()).hexdigest()
    times = tuple(int(value) for value in index.as_unit("ns").asi8)
    assert times[1] - times[0] == HOUR and int(index.view("int64")[0]) == times[0]
    ready = times[-1]+HOUR
    out = original_directory(tmp_path)
    previous = os.environ.get("QUANTBT_RI_PARTIAL_TARGET_SOURCE")
    previous = Path(previous) if previous else None
    scope = dict(fee_rate=.0005, slippage_rate=.0002, leverage=3., maintenance=.005, contract_size=1.5,
                 funding_model="booked_native", opening_equity=CAPITAL, flow_contract="NONE", currency="USD")
    context = DiagnosticContext("literal-units", template.market.signature, Record.of(scope).identity, RESET_PROFILE,
        ((METRIC, "decimal_return"),), METRIC, "maximize", "fixed-bank", outcome_blind_roster=True)
    grants = tuple(AccessWitness(f"reset-cohort-{fold.fold_id}", ROLE,
                                 times[fold.test_start]-HOUR, times[fold.test_end-1], ready) for fold in FOLDS)
    owner = AlphaDiagnostics({"units": (-1, 1, 1)}, context=context,
        access=AccessPolicy("native-reset-panel", (ROLE,), tuple(item.manifest_id for item in grants), ready, "diagnostic"))
    bank = Record.of(dict(schema="quantbt.ri.regime_candidate_bank.v1", context_id=context.identity,
        geometry_id=owner.geometry.identity, objective=dict(metric_id=METRIC, unit="decimal_return", direction="maximize"),
        path_kind=RESET_PATH, candidate_ids=[owner.geometry.resolve(dict(units=n)).identity for n in UNITS]))
    target = np.broadcast_to(np.asarray(UNITS, dtype=np.float64)[:, None, None], (len(IDS), len(times), 1)).copy()
    for fold in FOLDS:
        target[:, fold.test_start, :] = 0.
    runtime = NativeTargetWfoRuntimeV2(template, FOLDS)
    prepared = None
    try:
        prepared = runtime.prepare_shared(target, candidate_ids=IDS)
        registration = TargetCaptureRegistration(owner.geometry, runtime.plan_fingerprint, prepared.intent_fingerprint,
            "final_equity", tuple(TargetCaptureTrial(candidate, fold.fold_id, f"trial-{i}", "literal-units",
            Record.of(dict(units=n))) for fold in FOLDS for i, (candidate, n) in enumerate(zip(IDS, UNITS, strict=True))),
            FOLDS)
        save(out / "target-registration.json", registration.record)
        save(out / "bank.json", bank)
        preimages = []
        for fold, witness in zip(FOLDS, grants, strict=True):
            local = cache.window_template(template, start=fold.test_start, end=fold.test_end)
            marks = times[fold.test_start:fold.test_end]
            requests = tuple(tuple(cache.direct_target_request(local,
                targets=target[i, fold.test_start:fold.test_end], output_profile=profile) for profile in (0, 1))
                for i in range(len(IDS)))
            window = dict(start_ns=witness.start_ns, end_ns=witness.end_ns)
            binding = dict(context_id=context.identity, bank_id=bank.identity, path_kind=RESET_PATH, role=ROLE, window=window)
            clock = [dict(id=f"{fold.fold_id}/{i}", start_ns=t-HOUR, end_ns=t,
                state="opening" if not i else "following", available_ns=t-HOUR, vintage=f"causal-fixture:{t-HOUR}")
                     for i, t in enumerate(marks)]
            partition = Record.of(dict(schema="quantbt.ri.regime_scoring_partition.v1", binding=binding,
                axis_id="scheduled-development-axis", states=["opening", "following", "UNKNOWN"], intervals=clock))
            declared = dict(profile=RESET_PROFILE, geometry_id=owner.geometry.identity, market_id=template.market.signature,
                role=ROLE, bank_id=bank.identity, window=window, template_id=local.core.fingerprint,
                economics_id=context.economics_id,
                native_artifact_sha256=artifact, crosswalk_registration_id=registration.record.identity,
                opening_equity=CAPITAL, mark_times_ns=list(marks), fold_id=fold.fold_id,
                scored_bars=[fold.test_start, fold.test_end])
            request_ids = [dict(score_id=score.core.fingerprint, compact_id=compact.core.fingerprint)
                           for score, compact in requests]
            save(out / f"{fold.fold_id}-before-score.json", dict(economics=scope, registration=declared,
                permit=vars(witness), requests=request_ids, partition=partition.data,
                target=target[:, fold.test_start:fold.test_end].tolist()))
            preimages.append((fold, witness, binding, partition, declared, requests, request_ids))
        if previous is not None:
            assert Record.of(json.loads((previous / "target-registration.json").read_bytes())) == registration.record
            crosswalk = Record.of(json.loads((previous / "target-crosswalk.json").read_bytes()))
            save(out / "target-crosswalk-reused.json", crosswalk)
        else:
            capture = TargetWfoWorkCapture(max_rows=6)
            matrix = runtime.score_prepared_batch(prepared, work_capture=capture)
            crosswalk = qualify_target_capture(registration, capture, include_path_score=True)
            save(out / "target-original-capture.json", capture.snapshot().metadata())
            save(out / "target-crosswalk.json", crosswalk)
            assert capture.execution_crossings == 1
            assert matrix.audit is False and len(matrix.candidate_id) == 6
        assert crosswalk.data["status"] == "COMPLETE"
        raw_paths = {}
        for fold, _, _, _, _, requests, _ in preimages:
            for i, (_, compact) in enumerate(requests):
                if previous is not None and (fold.fold_id, i) == (10, 0):
                    continue
                result = native_reset_output(compact.core.execute_typed())
                raw_paths[fold.fold_id, i] = result
                save(out / f"{fold.fold_id}-original-compact-{i}.json", result)
        for fold, witness, binding, partition, declared, _, request_ids in preimages:
            observations, attempts, members, expected = [], [], [], []
            native_rows = [row for row in crosswalk.data["rows"] if row["fold_id"] == fold.fold_id]
            for i, (native_row, n) in enumerate(zip(native_rows, UNITS, strict=True)):
                raw = raw_paths.get((fold.fold_id, i))
                equity, returns, fee = _oracle(prices[fold.test_start:fold.test_end, 0],
                                               funding[fold.test_start:fold.test_end, 0], n)
                expected.append(returns)
                if raw is not None:
                    assert raw["equity"] == pytest.approx(equity, rel=1e-14, abs=2e-12)
                    assert raw["fees"] == pytest.approx([0., fee, 0., 0.])
                    assert raw["funding"] == [0.] * 4  # Funding occurs at a reset before exposure.
                evaluation = f"fold-{fold.fold_id}-candidate-{i}"
                reference = f"target-wfo:{crosswalk.identity}:{fold.fold_id}:{native_row['native_candidate_id']}"
                observations.append(DiagnosticObservation.from_params(geometry=owner.geometry, params=dict(units=n),
                    metrics={METRIC: mean(returns)}, context_id=context.identity, evaluation_id=evaluation,
                    witness=witness, source_ref=reference, status="COMPLETE" if n else "NO_TRADE"))
                attempts.append(DiagnosticTrial(native_row["trial_id"], i, "COMPLETE", evaluation))
                members.append(dict(candidate_id=observations[-1].point.identity, evaluation_id=evaluation,
                                    request=request_ids[i], output=raw,
                                    reason=None if raw is not None else "INITIAL_RETENTION_ADAPTER_IMPORT_FAILED"))
            rows = tuple(observations)
            research = DiagnosticResearch(context.identity, witness, crosswalk.identity,
                                         trials=tuple(attempts), requested_trials=3)
            ledger = freeze_regime_trial_ledger(research, rows, path_kind=RESET_PATH)
            paths = Record.of(dict(schema=RESET_SCHEMA, binding=binding, partition_id=partition.identity,
                ledger_snapshot_id=ledger.data["snapshot_id"], metric=dict(bank.data["objective"],
                    estimator="arithmetic_mean.v1", channel="RETAINED_PERIOD_NET_SIMPLE_RETURN"),
                registration=declared, capture=crosswalk.data, members=members))
            records = dict(bank=bank, ledger=ledger, partition=partition, paths=paths)
            evidence = out / f"fold-{fold.fold_id}"
            report, request = _read(evidence, owner, research, rows, records, ready)
            save(out / f"fold-{fold.fold_id}-report.json", report)
            panel = report.data["panel"]
            if previous is not None and fold.fold_id == 10:
                assert panel["status"] == "PARTIAL"
                assert panel["native_reset"]["dispositions"][0]["status"] == "PATH_UNAVAILABLE"
                continue
            assert panel["status"] == "COMPLETE"
            assert [row["status"] for row in panel["native_reset"]["dispositions"]] == ["COMPLETE"] * 3
            assert panel["native_reset"]["fold_id"] == fold.fold_id
            assert [cell["rank"] for cell in panel["states"][0]["cells"]] == [1, 1, 1]
            assert [cell["value"] for cell in panel["states"][0]["cells"]] == [0.] * 3
            following = panel["states"][1]["cells"]
            assert [cell["value"] for cell in following] == pytest.approx([mean(row[1:]) for row in expected], abs=1e-13)
            assert [cell["rank"] for cell in following] == [1, 3, 2]
            if fold.fold_id == 10:
                _assert_controls(tmp_path, owner, research, rows, records, ready, request)
    finally:
        if prepared is not None:
            prepared.close()
        runtime.close()
        cache.clear()
