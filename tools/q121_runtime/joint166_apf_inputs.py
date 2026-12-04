"""Cold actual-account admission into existing canonical APF reducers."""
from datetime import datetime, timezone
import math

from quantbt.diagnostics.apf.contracts import APFPlan, EvidenceBundle
from quantbt.diagnostics.apf.recipes import APFMandate, APFRecipe
from quantbt.diagnostics.apf.replay_contracts import APFJointReplayCase, APFJointReplayPlan
from quantbt.mode5.diagnostics.identity import digest

DAY = 86_400_000_000_000
OPENING, SPLIT, CLOSING = 1640995200000000000, 1672531200000000000, 1704067200000000000
CASES = ("P0", "Pcash5", "Pnew5", "Pcash10", "Pnew10")


def daily_rows(daily):
    """Opening plus exact GRID marks; never coalesce native event snapshots."""
    if (daily["schema"] != "quantbt.joint166.actual_daily_nav.v1"
            or daily["numeraire"] != "USDT" or daily["calendar"] != "UTC"
            or daily["opening_at"] != OPENING or daily["closing_at"] != CLOSING
            or daily["external_flow_count"] != 0 or not daily["opening_valid"]
            or daily["opening_nav"] != 20_000 or len(daily["periods"]) != 730):
        raise ValueError("complete common-capital daily account contract required")
    rows = [dict(time_ns=OPENING, sequence=0, available_at_ns=OPENING, equity=20_000.,
                 status="VALID", segment_id="continuous-account", active_exposure=None,
                 event_refs=["native:opening"])]
    previous = OPENING
    for i, period in enumerate(daily["periods"], 1):
        if (period["period_start"] != previous or period["period_end"] != OPENING+i*DAY
                or type(period["valid"]) is not bool):
            raise ValueError("exact complete daily calendar/mask required")
        nav = period["nav"]
        if ((period["valid"] and (type(nav) not in (int, float) or not math.isfinite(nav)))
                or (not period["valid"] and nav is not None)):
            raise ValueError("daily NAV validity/nonfinite mismatch")
        previous = period["period_end"]
        rows.append(dict(time_ns=previous, sequence=0, available_at_ns=previous, equity=nav,
            status="VALID" if period["valid"] else "UNVALUED", segment_id="continuous-account",
            active_exposure=None, event_refs=["native:grid:"+str(i)]))
    return rows


def bundle(name, daily, *, known_at, code_digest, parameter_digest, flow_attestation, receipt_digest):
    if name not in CASES or type(known_at) is not int or known_at < CLOSING:
        raise ValueError("registered case and actual archive availability required")
    manifest = dict(schema="quantbt.run_evidence.v1",
        key=dict(source_namespace="q12116-actual", producer_id="native-joint-owner", run_id=name, revision="1"),
        alpha=dict(family_id="joint-ta-carry", version_id="grid-range-commit-v2", lineage_id="joint-ta-carry",
            code_digest=code_digest, parameter_binding=dict(kind="SCHEDULE", digest=parameter_digest)),
        scope=dict(scope_id=name+"-full-account", kind="ACCOUNT", members=[], attribution="ACCOUNT_ONLY"),
        clock=dict(start_ns=OPENING, end_ns=CLOSING, available_at_ns=known_at, watermark_ns=CLOSING,
                   calendar="UTC_24x7", frequency_ns=DAY),
        stage="research", execution_environment="simulated", promotion_stage="research",
        evidence_role="retrospective", observation_status="modeled", status="COMMITTED",
        economics=dict(native_currency="USDT", risk_numeraire="USDT", capital_basis="FULL_ACCOUNT",
            valuation_basis="FULL_ECONOMIC_NAV", flow_contract="ATTESTED_NONE", flow_attestation=flow_attestation,
            execution_profile="actual-native-real-prices-modeled-grid-range-commit-v2",
            account_profile="single-owner-netting-no-borrow-finite-conversion-v1",
            fee_profile="already-net-oneway-0.0004-conversion-0-v1", funding_profile="exact-source-time-modeled-availability-v1"),
        reconciliation="RECONCILED",
        source_revisions=[dict(source_id="native-nav", revision=receipt_digest, kind="valuation",
                               depends_on=[], independent=True)],
        supersedes=None, worker_attempt="captured-long-account", research_attempt="frozen-joint-730d")
    return EvidenceBundle.from_frames(manifest, economic_path=daily_rows(daily), cashflows=[])


def comparison_options(bundles, *, known_at, bindings, common):
    if tuple(b.manifest.key.run_id for b in bundles) != CASES or set(bindings) != set(CASES):
        raise ValueError("exact ordered five-account evidence roster required")
    cases = tuple(APFJointReplayCase(name, b.manifest.key, digest(b.manifest.record.data),
        bindings[name]["request_sha256"], common["opening"], common["market"], common["coordinator"],
        bindings[name]["artifact_ref"]) for name, b in zip(CASES, bundles, strict=True))
    return dict(replays=cases,
        replay_plan=APFJointReplayPlan("actual-shared-730d-v1", CASES,
            (("insert5", "Pnew5", "Pcash5"), ("insert10", "Pnew10", "Pcash10"),
             ("replace10", "Preplace10", "P0")), (("Preplace10", "Pnew10"),),
            20_000., "USDT", "USDT", known_at),
        plan=APFPlan(known_at, "USDT", "USDT", "UTC_24x7", DAY, allowed_roles=("retrospective",)),
        recipe=APFRecipe(SPLIT, CLOSING, "packet-b-frozen-evaluation-2023-v1", block_size=8,
                         min_blocks=16, draws=16384, seed=731, confidence=.95, tail_mass=.1, min_tail_mass=4.),
        mandate=APFMandate("diversifier", "proportional", 20_000., (0., .05, .1), 0., 0., .00005, .02, .002))


def calendar_metrics(result):
    from quantbt.diagnostics.apf.research_inputs import aligned
    from quantbt.diagnostics.apf.research_metrics import path_metrics
    periods = [("whole", OPENING, CLOSING), ("2022", OPENING, SPLIT), ("2023", SPLIT, CLOSING)]
    for year in (2022, 2023):
        for month in range(1, 13):
            def at(y, m):
                return int(datetime(y, m, 1, tzinfo=timezone.utc).timestamp())*1_000_000_000
            end = at(year+1, 1) if month == 12 else at(year, month+1)
            periods.append((f"{year}-{month:02}", at(year, month), end))
        for quarter in range(1, 5):
            month = 1+3*(quarter-1)
            end = at(year+1, 1) if quarter == 4 else at(year, month+3)
            periods.append((f"{year}-Q{quarter}", at(year, month), end))
    summaries = {}
    for entry in result.record.data["series"]:
        from quantbt.diagnostics.apf.contracts import RunKey
        key = RunKey(**entry["manifest"]["key"])
        summaries[key.run_id] = {}
        for label, start, end in periods:
            panel = aligned(result, (key,), start, end)
            reduction = path_metrics(panel["values"][:, 0], panel["intervals"], "unit_NAV[USDT]", 365., .1) if panel["complete"] else dict(
                status="UNAVAILABLE", reason="COMPLETE_CALENDAR_REQUIRED_NO_ROW_INTERSECTION", metrics={}, path=[])
            summaries[key.run_id][label] = dict(complete=panel["complete"], observations=len(panel["intervals"]),
                basis="UTC_DAILY_ENDPOINTS_CALENDAR_STRATA_NOT_LEARNED_REGIMES",
                reduction=reduction)
    return summaries
