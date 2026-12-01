"""Registered reduction of continuous Mode 4 policy accounts and decisions."""

from dataclasses import dataclass
from math import fsum, isclose, isfinite
from types import SimpleNamespace

import numpy as np
import pandas as pd

from quantbt.core.results import BacktestResultV2
from quantbt.metrics.reporting.drawdown import scan_ordered_mark_depth
from quantbt.mode5.dossier.records import Record, require_text
from quantbt.optimization.meta_selection.common import wire
from quantbt.optimization.meta_selection.regime_gate import Mode4EfficiencyGateV1, RULE

from ..apf.inference import paired_indices
from .confirmation import DAY_NS


PROTOCOL = Record.of(dict(
    schema="quantbt.ri.confirmation_protocol.v1",
    hypothesis_family_id="ri-mode4-calendar-efficiency-v1",
    parent_registration_sha256="aff4effcb0aab8d0a0fcd84f6522b453557c2562af278d836c3b019c4ef456b9",
    execution="MODE4_PER_FOLD_CAUSAL_RUST_ORDER_COMMANDS",
    arms={"C0": "active QMS", "C1": "same active QMS with frozen efficiency gate"},
    regime_rule=dict(RULE),
    account_policy="carry_position",
    horizon="one fixed common continuous account, complete UTC calendar-month origin groups",
    search=dict(rolling_days=90, windows=[3, 5, 7, 9], optimizer="legacy_tpe", seed=731, attempts_per_origin=8),
    costs=dict(currency="USD", initial_capital=20000.0, leverage=2.0, one_way_fee_rate=0.0005,
               slippage_bps=1.0, funding="actual original postings", external_cash_flows="none"),
    initial_exposure="same cash-only opening; preserve actual exposure, carry, and execution thereafter",
    selection_history="frozen reviewed development labels only; no evaluated labels or outcomes returned to fitting",
    selection_features="same IS bank and market; C1 uses only the 21 completed closes strictly before cutoff",
    primary="C1 minus C0 terminal equity in USD; retain all origins and failed/missing pairs",
    materiality_usd=20.0,
    risk=dict(max_drawdown_delta=0.01, new_terminal_loss="fails", both_terminal_loss="inconclusive"),
    inference=dict(method="paired_nonwrapping_contiguous_monthly_group_bootstrap_on_net_equity_changes",
                   block_size=3, min_groups=12, min_blocks=4, draws=4096, seed=270611, confidence=0.95,
                   primary_hypotheses=1, scope="conditional on the frozen policy, not refit uncertainty"),
    use="one fixed look after complete registered horizon or explicit terminal failure; never extend after opening",
))


class MissingConfirmationArm(Exception):
    """The original runner supplied an explicit reason that an arm is unavailable."""


@dataclass(frozen=True)
class ConfirmationArm:
    """Original returned result and its producer's exact immutable source reference."""

    result: BacktestResultV2
    source_ref: str

    def __post_init__(self):
        if not isinstance(self.result, BacktestResultV2):
            raise ValueError("original V2 account result required")
        require_text(self.source_ref)


def _account(plan, result):
    spec = PROTOCOL.data
    costs = spec["costs"]
    metadata = result.metadata
    route = metadata.get("wfo_execution_window", {})
    if (route.get("route") != "order_commands" or route.get("final_stitch") != "one_original_continuous_account"
            or route.get("financial_replays") != 0 or metadata.get("native_event_backend_resolved") != "rust"
            or result.initial_capital != costs["initial_capital"] or result.leverage != costs["leverage"]
            or metadata.get("canonical_one_way_fee_rate") != costs["one_way_fee_rate"]
            or metadata.get("slippage_bps") != costs["slippage_bps"] or metadata.get("use_funding") is not True
            or list(result.symbols) != [plan.instrument]):
        raise ValueError("original carried Rust route, instrument and frozen cost contract required")
    index = result.equity.index
    names = ("equity", "returns", "positions", "closes", "fees", "funding")
    tables = {name: getattr(result, name) for name in names}
    if index.tz is None or any(not table.index.equals(index) for table in tables.values()):
        raise ValueError("same original UTC account clock required for positions and costs")
    times = index.as_unit("ns").asi8
    first, last = plan.origins[0].start_ns, plan.origins[-1].stop_ns - 1
    witness = plan.source.witness
    if (not 0 < len(times) <= 6000 or times[0] != witness.start_ns
            or times[-1] != last or np.any(np.diff(times) != DAY_NS) or first not in times):
        raise ValueError("original account must cover the exact matched calendar and preload")
    values = {name:frame.to_numpy(dtype=float) for name,frame in tables.items()}
    if (not all(np.isfinite(a).all() for a in values.values()) or values["positions"].shape != (len(index), 1)
            or values["closes"].shape != (len(index), 1)
            or any(values[name].ndim != 1 for name in ("equity", "returns", "fees", "funding"))):
        raise ValueError("complete finite single-instrument original account paths required")
    prefix = times < first
    initial = result.initial_capital
    if (not np.all(values["equity"][prefix] == initial)
            or any(np.any(values[name][prefix]) for name in ("positions", "returns", "fees", "funding"))):
        raise ValueError("original account must open with matched cash and no exposure or prior PnL")
    coordinate = {int(t): n for n,t in enumerate(times)}
    fills = wire(tuple(result.fills))
    if len(fills) > 5000:
        raise ValueError("original fill retention budget exceeded")
    booked = {}
    fill_times = []
    previous = first
    for fill in fills:
        time = pd.Timestamp(fill["timestamp"]).value
        if (time not in coordinate or not previous <= time <= last or fill["symbol"] != plan.instrument
                or not isclose(fill["fee"], fill["qty"] * fill["price"] * costs["one_way_fee_rate"],
                               rel_tol=1e-10, abs_tol=1e-10)):
            raise ValueError("original fill timestamp, instrument or fee differs from the registered account")
        booked.setdefault(time, []).append(fill["fee"])
        fill_times.append(time)
        previous = time
    if any(not isclose(fsum(booked.get(int(t), ())), fee, rel_tol=1e-10, abs_tol=1e-10)
           for t, fee in zip(times, values["fees"], strict=True)):
        raise ValueError("the original fill fees and per-bar account fees must reconcile")
    finals = values["equity"]
    groups = []
    for slot in plan.origins:
        row0, row1 = coordinate[slot.start_ns], coordinate[slot.stop_ns-1]
        opening = float(finals[row0-1]) if row0 else initial
        groups.append(dict(fold_id=slot.fold_id, start_ns=slot.start_ns, stop_ns=slot.stop_ns,
            opening=opening, closing=float(finals[row1]), net_usd=float(finals[row1])-opening,
            fill_count=sum(slot.start_ns <= time < slot.stop_ns for time in fill_times),
            fees_usd=fsum(values["fees"][row0:row1+1]), funding_usd=fsum(values["funding"][row0:row1+1])))
    if sum(row["fill_count"] for row in groups) != len(fills) or not isclose(
            fsum(row["net_usd"] for row in groups), float(finals[-1])-initial, rel_tol=1e-12, abs_tol=1e-8):
        raise ValueError("original groups and continuous account do not reconcile")
    risk = scan_ordered_mark_depth(np.r_[first, times[~prefix]], np.r_[initial, finals[~prefix]])
    margin = result.margin
    if not margin.index.equals(index):
        raise ValueError("complete original margin observations on the account clock required")
    margin_values = margin.to_numpy(dtype=float)
    if np.isinf(margin_values).any():
        raise ValueError("invalid original margin observation")
    return dict(times_ns=times.tolist(), **{k:a.tolist() for k,a in values.items()}, original_fills=fills,
        original_orders=wire(tuple(result.orders)), margin_columns=list(margin.columns),
        margin=margin.astype(object).where(margin.notna(), None).to_numpy().tolist(),
        initial_capital=initial, terminal_equity=float(finals[-1]), max_drawdown=risk,
        terminal_loss=bool(result.liquidated or (finals <= 0).any()),
        owner_liquidated=bool(result.liquidated), owner_liquidation_bar=int(result.liquidation_bar),
        fee_total=fsum(values["fees"]), funding_total=fsum(values["funding"]), groups=groups)


def _decisions(arm, plan, access, original):
    meta = original.result.metadata["walk_forward"]["meta_selection"]
    wf = original.result.metadata["walk_forward"]
    active_gate = meta.get("regime_gate")
    if (meta["account_authority"] != "existing_execution_endpoint_continuous_account"
            or meta["observer_account_scope"] != "independent_reset_counterfactual_diagnostics"
            or meta["current_outer_oos_used_for_selection"] is not False or meta["config"]["mode"] != "active"
            or (arm == "C0" and active_gate is not None)
            or (arm == "C1" and active_gate != Mode4EfficiencyGateV1(plan.identity).metadata())):
        raise ValueError("actual C0/C1 route, original observer and regime gate binding required")
    training = set(plan.selection_revision_ids)
    for slot, row, task in zip(plan.origins, meta["records"], meta["tasks"], strict=True):
        cutoff = slot.start_ns - DAY_NS
        if (slot.fold_id != str(row["fold_id"]) or task.data_cutoff.value != cutoff
                or task.is_end.value - task.is_start.value != 89 * DAY_NS
                or task.corpus_id != plan.source.witness.manifest_id
                or not plan.source.witness.start_ns <= task.is_start.value
                or task.forward_start.value != slot.start_ns or task.forward_end.value + 1 != slot.stop_ns
                or task.resolved_fold_seed != 731 + 1_000_003 * int(slot.fold_id)
                or not set(row["training_revision_ids"]) <= training):
            raise PermissionError("decision, trials or eligible fit snapshot differ from the frozen cohort")
    trial_keys = ["study_id", "trial_id", "params", "objective", "pruned"]
    trials = wf["trial_table"][trial_keys].to_dict("records")
    order = [(t["study_id"], t["trial_id"]) for t in trials]
    expected_order = [(fold, trial) for fold in range(len(plan.origins)) for trial in range(8)]
    if (order != expected_order or any(set(t["params"]) != {"window"} or
            t["params"]["window"] not in {3, 5, 7, 9} for t in trials)):
        raise ValueError("all ordered attempts of the registered candidate bank required")
    # Some legacy trial rows retain a nonvalue for pruned attempts.
    for trial in trials:
        if trial["objective"] is None or not isfinite(trial["objective"]):
            if not trial["pruned"]:
                raise ValueError("missing objective on completed trial")
            trial["objective"] = None
    report = original.result.research_report(access=access, source_ref=original.source_ref, role=plan.source.witness.role)
    dossier = report.record.data
    groups = dossier["payload"]["rows"]
    if len(groups) != len(plan.origins):
        raise ValueError("declared origin groups and decision report differ")
    return dict(dossier=dossier, dossier_id=report.record.identity, trials=wire(trials),
        observer_attempts=int(meta["observer_attempts"]), observer_failures=int(meta["observer_failures"]),
        complete=not meta["observer_failures"] and all(row["status"] == "OBSERVED" for row in groups))


def read_arm(arm, plan, access, execute, payload, history):
    try:
        original = execute(arm, payload, history)
        if not isinstance(original, ConfirmationArm):
            raise TypeError("original owner must return a typed confirmation arm")
        account = _account(plan, original.result)
    except MissingConfirmationArm as exc:
        return dict(status="MISSING", reason=str(exc) or "original arm unavailable", account=None, decisions=None)
    except Exception as exc:
        return dict(status="FAILED", reason=type(exc).__name__, account=None, decisions=None)
    try:
        decisions = _decisions(arm, plan, access, original)
    except Exception as exc:
        return dict(status="MISSING_DECISION_EVIDENCE", reason=type(exc).__name__, source_ref=original.source_ref,
                    detail=str(exc) if plan.synthetic else None, account=account, decisions=None)
    return dict(status="OBSERVED" if decisions["complete"] else "PARTIAL_DECISION_EVIDENCE",
                source_ref=original.source_ref, reason=None, account=account, decisions=decisions)


def analyze_pair(plan, arms):
    a, b = (arms[name]["account"] for name in ("C0", "C1"))
    matched = bool(a and b) and all(a[name] == b[name] for name in ("initial_capital", "times_ns", "closes"))
    groups = []
    for i, slot in enumerate(plan.origins):
        rows = {arm: value["account"]["groups"][i] if value["account"] else None for arm,value in arms.items()}
        groups.append(dict(fold_id=slot.fold_id, arms={arm: {"status": arms[arm]["status"], "account": row}
            for arm,row in rows.items()}, delta_usd=rows["C1"]["net_usd"]-rows["C0"]["net_usd"] if matched else None))
    summary = dict(groups=groups, arms=arms, total_groups=len(groups), paired_groups=len(groups) if matched else 0,
        net_terminal_delta_usd=None, max_drawdown_delta=None, interval_usd=None, verdict="NOT_EVALUABLE",
        reason="MISSING_OR_FAILED_ORIGINAL_ACCOUNT")
    if not a or not b:
        return summary
    if not matched:
        return summary | dict(reason="INCOMPATIBLE_ORIGINAL_ACCOUNT_CLOCK_OR_MARKS")
    d0, d1 = (arms[name]["decisions"] for name in ("C0", "C1"))
    if d0 and d1 and (d0["trials"] != d1["trials"] or
            d0["dossier"]["payload"]["family_id"] != d1["dossier"]["payload"]["family_id"]):
        for group in groups:
            group["delta_usd"] = None
        return summary | dict(reason="DIFFERENT_ORDERED_SEARCH_OR_DECISION_FAMILY", paired_groups=0)
    delta = b["terminal_equity"] - a["terminal_equity"]
    risk = b["max_drawdown"] - a["max_drawdown"]
    samples = np.asarray([r["delta_usd"] for r in groups], dtype=float)
    if not isclose(fsum(samples), delta, rel_tol=1e-12, abs_tol=1e-8):
        raise ValueError("paired groups and full-policy terminal delta differ")
    summary.update(net_terminal_delta_usd=delta, max_drawdown_delta=risk)
    if not d0 or not d1 or not d0["complete"] or not d1["complete"]:
        return summary | dict(reason="INCOMPLETE_ORIGINAL_DECISIONS_OR_OBSERVER")
    if b["terminal_loss"] and not a["terminal_loss"]:
        return summary | dict(verdict="DETRIMENTAL_WITHIN_SCOPE", reason="NEW_OBSERVED_TERMINAL_LOSS")
    if a["terminal_loss"] and b["terminal_loss"]:
        return summary | dict(verdict="INCONCLUSIVE", reason="BOTH_ARMS_TERMINAL_LOSS")
    spec = PROTOCOL.data
    method = spec["inference"]
    if len(samples) < method["min_groups"] or len(samples)//method["block_size"] < method["min_blocks"]:
        return summary | dict(verdict="INCONCLUSIVE", reason="INSUFFICIENT_PREDECLARED_GROUP_SUPPORT")
    draws = paired_indices(len(samples), SimpleNamespace(**method))
    alpha = (1-method["confidence"])/2
    lower, upper = np.quantile(samples[draws].sum(axis=1), [alpha, 1-alpha])
    summary["interval_usd"] = [float(lower), float(upper)]
    margin = spec["materiality_usd"]
    if upper < -margin:
        return summary | dict(verdict="DETRIMENTAL_WITHIN_SCOPE", reason="INTERVAL_BELOW_NEGATIVE_MATERIALITY")
    if lower > margin and risk <= spec["risk"]["max_drawdown_delta"]:
        return summary | dict(verdict="SUPPORTS_WITHIN_SCOPE", reason="MATERIAL_NET_GAIN_AND_OBSERVED_RISK_GATE")
    if upper < margin:
        return summary | dict(verdict="NO_MATERIAL_GAIN_WITHIN_SCOPE", reason="UPPER_BOUND_BELOW_MATERIALITY")
    return summary | dict(verdict="INCONCLUSIVE", reason="PRIMARY_OR_RISK_GATE_UNRESOLVED")
