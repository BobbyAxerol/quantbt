"""Common-capital insertion controls; mixtures are never joint-account replay."""
from dataclasses import asdict
import numpy as np

from .baseline import PortfolioBaseline
from .contracts import RunKey
from .errors import EvidenceError
from .inference import contrast_intervals, decision
from .research_inputs import aligned
from .research_metrics import path_metrics, value


def baseline_weights(baseline, keys, capital):
    if not isinstance(baseline,PortfolioBaseline):
        raise EvidenceError("explicit immutable portfolio baseline required")
    weights = np.zeros(len(keys))
    for row in baseline.record.data["constituents"]:
        key = RunKey(**row["run_key"])
        if key not in keys:
            raise EvidenceError("baseline constituent missing; do not silently renormalize survivors")
        weights[keys.index(key)] = row["allocated_capital"]/capital
    if weights.sum()>1+1e-12:
        raise EvidenceError("baseline capital exceeds mandate; no hidden leverage")
    return weights, max(0.,float(1-weights.sum()))


def _weights(base, cash, candidate_index, keys, size, mandate):
    if size > mandate.candidate_cap:
        return None,"CANDIDATE_CAP"
    new, cash_control = base.copy(),base.copy()
    new_cash, control_cash = cash,cash
    if mandate.funding_rule in {"proportional","new_capital"}:
        new *= 1-size
        cash_control *= 1-size
        new_cash, control_cash = cash*(1-size),cash*(1-size)+size
    elif mandate.funding_rule == "cash":
        if cash-size < mandate.reserve_floor:
            return None,"CASH_OR_RESERVE_CONSTRAINT"
        new_cash = cash-size
    else:
        if mandate.replacement not in keys:
            raise EvidenceError("specific replacement not in admitted universe")
        j = keys.index(mandate.replacement)
        if base[j] < size:
            return None,"REPLACEMENT_CAPITAL_CONSTRAINT"
        new[j] -= size
        cash_control[j] -= size
        control_cash += size
    new[candidate_index] += size
    if new[candidate_index] > mandate.candidate_cap:
        return None,"FINAL_CANDIDATE_WEIGHT_CAP"
    if new_cash < mandate.reserve_floor:
        return None,"RESERVE_CONSTRAINT"
    return (new,new_cash,cash_control,control_cash),None


def sleeve_path(values, weights, cash, mandate):
    """Pre-return sleeve weights and the explicitly declared cash yield."""
    return values@weights+cash*mandate.cash_return_per_period


def insertion_paths(values, base, cash, keys, candidate, size, mandate):
    allocated, reason = _weights(base, cash, keys.index(candidate), keys, size, mandate)
    if allocated is None:
        return None, reason
    weights, new_cash, cash_weights, control_cash = allocated
    extra = mandate.allocator_cost_per_period if size else 0.
    return dict(pnew=sleeve_path(values, weights, new_cash, mandate)-extra,
                pcash=sleeve_path(values, cash_weights, control_cash, mandate)-extra,
                new_weights=weights, new_cash=new_cash, cash_weights=cash_weights,
                control_cash=control_cash, extra=extra), None


def contribution(result, keys, candidate, baseline, mandate, recipe):
    if baseline.record.data["available_at_ns"] > recipe.evaluation_start_ns:
        raise EvidenceError("baseline was not available before evaluation; register a retrospective experiment separately")
    panel = aligned(result,keys,recipe.evaluation_start_ns,recipe.evaluation_end_ns)
    if not panel["complete"]:
        return dict(status="BLOCKED",reason="COMPLETE_COMMON_CALENDAR_REQUIRED",excluded=panel["excluded"],surface=[])
    if candidate not in keys:
        raise EvidenceError("exact candidate required")
    pairs = result.record.data["comparability"]["pairs"]
    if any(set(p["reasons"])-{"NONPOSITIVE_EQUITY_LOG_PANEL_BLOCKED"} for p in pairs):
        return dict(status="BLOCKED",reason="COMPARABILITY_REQUIRES_ECONOMICS_OR_REPLAY",surface=[])
    base,cash = baseline_weights(baseline,keys,mandate.initial_capital)
    rows,x = panel["intervals"],panel["values"]
    p0 = sleeve_path(x,base,cash,mandate)
    plan = result.record.data["plan"]
    def reduce(path):
        return path_metrics(path,rows,plan["reporting_currency"],plan["year_days"],recipe.tail_mass)
    p0_summary = reduce(p0)
    # Two paired contrasts x three registered endpoints for every attempted size.
    family_size = max(1,6*sum(s>0 for s in mandate.sizes))
    surface, attempts, work_cache = [],[],{}
    for size in mandate.sizes:
        paths,reason = insertion_paths(x,base,cash,keys,candidate,size,mandate)
        attempts.append(dict(size=size,recipe=recipe.identity,mandate=mandate.identity,
            status="BLOCKED" if reason else "EVALUATED",reason=reason,role="FIXED_GRID_EVALUATION_NOT_SELECTED_WINNER"))
        if paths is None:
            surface.append(dict(size=size,status="BLOCKED",reason=reason))
            continue
        new,control = paths["pnew"],paths["pcash"]
        new_summary, cash_summary = reduce(new),reduce(control)
        contrasts = {}
        for label,other,other_summary in (("new_minus_p0",p0,p0_summary),("new_minus_cash",control,cash_summary)):
            ci = contrast_intervals(new,other,recipe,family_size=family_size,work_cache=work_cache) if size else dict(status="NOT_TESTED_ZERO_SIZE",reason="IDENTITY_CONTROL")
            contrasts[label] = dict(intervals=ci,verdict=decision(ci,mandate),
                deltas={name:(value(new_summary,key)-value(other_summary,key)
                    if value(new_summary,key) is not None and value(other_summary,key) is not None else None)
                    for name,key in (("mean_return","period.mean_arithmetic"),("max_drawdown","drawdown.max_depth"),
                        ("loss_es","period.loss_es"),("sharpe","period.sharpe"),("total_return","account.total_return"))})
        surface.append(dict(size=size,status="APPROXIMATE_INDEPENDENT_SLEEVE_SCREEN",p0=p0_summary,pcash=cash_summary,pnew=new_summary,
            effective_weights=dict(incumbent=base.tolist(),candidate_book=paths["new_weights"].tolist(),cash=paths["new_cash"]),
            weight_timing="EFFECTIVE_BEFORE_EACH_PERIOD_DAILY_REBALANCE",
            extra_allocator_cost=paths["extra"],sleeve_fees="ALREADY_NET_NOT_SUBTRACTED_AGAIN",
            capital_required=mandate.initial_capital/(1-size) if mandate.funding_rule=="new_capital" else mandate.initial_capital,
            contrasts=contrasts,execution_status="REQUIRES_ACTUAL_JOINT_REPLAY",
            unobserved_fields={k:"AUTHORITATIVE_REPLAY_OR_LEDGER_REQUIRED" for k in
                ("margin_buffer","borrow_quota","liquidity_capacity","fee_savings","completion","funding_attribution")}))
    return dict(status="RETURN_SCREEN_NOT_EXECUTION_VERIFIED",baseline_id=baseline.record.identity,
        candidate=asdict(candidate),mandate=asdict(mandate),mandate_id=mandate.identity,surface=surface,
        attempt_ledger=attempts,family_size=family_size,assumptions="INDEPENDENT_SLEEVES_PRE_RETURN_REBALANCED_WEIGHTS",
        limitations=["No automatic grid winner, order, capital or score change.",
            "Cash yield and allocator cost are explicit assumptions; collateral/borrow opportunity costs require replay.",
            "New-capital experiments disclose larger funds and are not same-capital dollar-PnL comparisons."])
