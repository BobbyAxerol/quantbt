"""Compare supplied joint-account paths without executing or mixing sleeves."""
from dataclasses import asdict
from math import isclose

from quantbt.mode5.dossier.records import Record
from quantbt.mode5.diagnostics.identity import digest
from quantbt.metrics.reporting.drawdown import scan_ordered_mark_depth

from .errors import EvidenceError
from .contracts import EvidenceBundle
from .inference import contrast_intervals, decision
from .recipes import APFMandate, APFRecipe
from .replay_contracts import APFJointReplayCase, APFJointReplayPlan
from .research_inputs import aligned, series_map
from .research_metrics import path_metrics, value
from .results import APFResult
from .normalization_inputs import external_amount


def compare_joint_replays(result, *, replay_plan, replays, recipe, mandate, source_bundles):
    """Return canonical paired statistics with explicit supplied-provenance scope.

    Only caller-pinned ACCOUNT paths enter this reducer. Source authentication
    and native replay qualification remain separate, never inferred from a
    nonempty artifact reference. No independent-sleeve mixture is computed.
    """
    if (not isinstance(replay_plan, APFJointReplayPlan) or not isinstance(recipe, APFRecipe)
            or not isinstance(mandate, APFMandate) or type(replays) is not tuple
            or any(not isinstance(r, APFJointReplayCase) for r in replays)):
        raise TypeError("typed replay plan, cases, recipe and mandate required")
    if tuple(r.name for r in replays) != replay_plan.cases:
        raise EvidenceError("exact ordered unique replay roster required; aliases are not new runs")
    if (type(source_bundles) is not tuple or any(not isinstance(b, EvidenceBundle) for b in source_bundles)
            or tuple(b.manifest.key for b in source_bundles) != tuple(r.run for r in replays)):
        raise EvidenceError("exact immutable source bundles required for gross-flow admission")
    if len({r.run for r in replays}) != len(replays) or len({r.request_digest for r in replays}) != len(replays):
        raise EvidenceError("unique runs/requests required; register duplicate views as aliases")
    if any(len({getattr(r, field) for r in replays}) != 1 for field in (
            "opening_state_digest", "market_snapshot_digest", "coordinator_digest")):
        raise EvidenceError("same opening state, market snapshot and coordinator required")
    if mandate.initial_capital != replay_plan.initial_capital:
        raise EvidenceError("mandate and replay common capital differ")
    if replay_plan.evidence_role != "retrospective" and replay_plan.registered_at_ns > recipe.evaluation_start_ns:
        raise EvidenceError("prospective comparison was registered after evaluation started")
    source = series_map(result)
    plan = result.record.data["plan"]
    if plan["asof_ns"] < replay_plan.registered_at_ns:
        raise EvidenceError("comparison registration is beyond the knowledge frontier")
    if plan["risk_numeraire"] != replay_plan.risk_numeraire:
        raise EvidenceError("display FX cannot silently change the risk numeraire")
    blocks, summaries, paths, economics = [], {}, {}, []
    for case, bundle in zip(replays, source_bundles, strict=True):
        if case.run not in source:
            raise EvidenceError("pinned replay is missing from the normalized source")
        entry = source[case.run]
        m, panel = entry["manifest"], entry["panel"]
        if bundle.identity != panel["evidence_id"]:
            raise EvidenceError("gross-flow source differs from the normalized account path")
        if digest(m) != case.manifest_digest:
            raise EvidenceError("replay manifest/table binding differs from supplied provenance")
        e = m["economics"]
        if (m["scope"]["kind"] != "ACCOUNT" or e["capital_basis"] != "FULL_ACCOUNT"
                or e["valuation_basis"] != "FULL_ECONOMIC_NAV"):
            raise EvidenceError("joint comparison requires full economic ACCOUNT paths, not sleeve sums")
        if (e["risk_numeraire"] != replay_plan.risk_numeraire
                or e["native_currency"] != replay_plan.capital_currency):
            raise EvidenceError("common native capital/risk contract required; reporting FX alone is insufficient")
        economics.append({k: v for k, v in e.items() if k != "flow_attestation"})
        if m["evidence_role"] != replay_plan.evidence_role:
            raise EvidenceError("replay role must match the registered comparison, not be promoted")
        opening = panel["rows"][:1]
        if (not opening or opening[0]["observed_at_ns"] != m["clock"]["start_ns"]
                or opening[0].get("native_equity") is None
                or not isclose(opening[0]["native_equity"], replay_plan.initial_capital,
                               rel_tol=1e-12, abs_tol=0.)):
            raise EvidenceError("separately observed common opening capital required")
        p = aligned(result, (case.run,), recipe.evaluation_start_ns, recipe.evaluation_end_ns)
        flows = bundle.record.data["tables"].get("cashflows", ())
        if any(external_amount(r, m) != 0 for r in flows
               if r["time_ns"] <= min(m["clock"]["watermark_ns"], plan["asof_ns"])):
            raise EvidenceError("fixed common-capital replay cannot add or withdraw external capital")
        if panel["status"] != "SUPPORTED_RETURN" or not p["complete"]:
            blocks.append(dict(case=case.name, reason="COMPLETE_QUALIFIED_JOINT_CALENDAR_REQUIRED",
                               panel_reasons=panel["reasons"], exclusions=p["excluded"]))
        paths[case.name] = p
    if any(e != economics[0] for e in economics[1:]):
        raise EvidenceError("replay account/fee/funding/execution contracts differ")
    data = dict(schema="quantbt.apf_joint_replay.v1", plan=asdict(replay_plan),
        replay_plan_id=replay_plan.identity, recipe_id=recipe.identity,
        recipe=asdict(recipe), mandate=asdict(mandate), manifest_bindings=[asdict(r) for r in replays],
        unique_replays=len(replays), family_size=3*len(replay_plan.contrasts),
        source_result_id=result.identity, snapshot_id=result.record.data["snapshot_id"],
        reporting_currency=plan["reporting_currency"], risk_numeraire=plan["risk_numeraire"],
        capital_currency=replay_plan.capital_currency,
        drawdown_inference_basis=replay_plan.drawdown_basis,
        status="BLOCKED" if blocks else "SUPPLIED_JOINT_PATH_COMPARISON",
        blockers=blocks, summaries=summaries, contrasts=[],
        evidence_scope="CALLER_BOUND_ACCOUNT_PATHS_NOT_INDEPENDENT_EXECUTION_CERTIFICATION",
        execution_verified=False, automatic_execution=False, score_or_capital_mutation=False,
        limitations=["Artifact/request/coordinator identities are supplied provenance, not verified native execution.",
            "No standalone sleeve weighting, duplicate fee charge or automatic replay occurs.",
            "Outcome intervals are conditional on the frozen procedure, not refitted learning uncertainty."])
    if not blocks:
        for name, p in paths.items():
            summary = path_metrics(p["values"][:, 0], p["intervals"],
                                   "unit_NAV[" + plan["reporting_currency"] + "]",
                                   plan["year_days"], recipe.tail_mass)
            panel = p["series"][0]["panel"]
            retained = [r for r in panel["unit_path"]
                        if recipe.evaluation_start_ns <= r["time_ns"] <= recipe.evaluation_end_ns]
            summaries[name] = dict(status="SUPPORTED_PERIOD_ENDPOINT_PATH"
                if summary["status"] == "SUPPORTED_RETURN_SCREEN" else summary["status"],
                reducer_status=summary["status"], drawdown_basis=replay_plan.drawdown_basis,
                **{k: summary[k] for k in ("metrics", "path", "episodes") if k in summary},
                retained_marks=dict(path_basis="ORIGINAL_FULL_RUN_UNIT_NAV_AND_PEAK_FIELDS_WITHIN_WINDOW",
                    drawdown_basis="WINDOW_RESET_ORDERED_RETAINED_UNIT_MARKS_INCLUDING_FLOW_BOUNDARIES",
                    unit_path=retained, window_reset_max_drawdown=scan_ordered_mark_depth(
                        [r["time_ns"] for r in retained], [r["unit_nav"] for r in retained])),
                physical_marks=[r for r in panel["physical_path"]
                    if recipe.evaluation_start_ns <= r["time_ns"] <= recipe.evaluation_end_ns],
                physical_currency=plan["reporting_currency"])
            if summary["status"] != "SUPPORTED_RETURN_SCREEN" or any(
                    value(summaries[name], key) is None for key in (
                        "period.mean_arithmetic", "drawdown.max_depth", "period.loss_es")):
                blocks.append(dict(case=name, reason="JOINT_PATH_REDUCER_UNAVAILABLE",
                                   reducer_status=summary["status"]))
        if blocks:
            data["status"] = "BLOCKED"
    if not blocks:
        cache = {}
        for name, left, right in replay_plan.contrasts:
            a, b = replay_plan.resolve(left), replay_plan.resolve(right)
            intervals = contrast_intervals(paths[a]["values"][:, 0], paths[b]["values"][:, 0],
                recipe, family_size=data["family_size"], work_cache=cache)
            intervals["drawdown_basis"] = replay_plan.drawdown_basis
            verdict = decision(intervals, mandate)
            if verdict["status"] == "MATERIAL_GAIN_WITHIN_SCREEN_SCOPE":
                verdict = dict(status="MATERIAL_GAIN_WITHIN_SUPPLIED_REPLAY_PATHS", reason=verdict["reason"])
            data["contrasts"].append(dict(name=name, left=left, right=right,
                resolved_left=a, resolved_right=b, intervals=intervals, verdict=verdict,
                deltas={label: value(summaries[a], key)-value(summaries[b], key)
                    if value(summaries[a], key) is not None and value(summaries[b], key) is not None else None
                    for label, key in (("mean_return", "period.mean_arithmetic"),
                        ("max_drawdown", "drawdown.max_depth"), ("loss_es", "period.loss_es"))}))
    enriched = result.record.data
    enriched["joint_replay"] = Record.of(data).data
    return APFResult(Record.of(enriched), result.protected_roots)
