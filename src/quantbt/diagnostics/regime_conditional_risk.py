"""Opt-in conditional risk on an authorized Quick account's original periods."""

from collections import defaultdict
from dataclasses import asdict, dataclass
from math import fsum, isclose, isfinite

from quantbt.metrics.report_contracts import ReportingContractV1, ReportingCoverageV1
from quantbt.metrics.reporting.account import reduce_observed_period_ratios
from quantbt.metrics.reporting.drawdown import DAY_NS, scan_ordered_mark_depth
from quantbt.metrics.reporting.ledger import reduce_ledger
from quantbt.metrics.reporting.ledger_inputs import LedgerObservations
from quantbt.mode5.diagnostics.access import AccessPolicy, AccessWitness
from quantbt.mode5.diagnostics.identity import digest
from quantbt.mode5.dossier.records import Record
from quantbt.mode5.statistics.tails import expected_shortfall

from .apf.contracts import EvidenceBudget, integer, number, text
from .apf.errors import ResourceLimit
from .regime_catalog import bind_regime_evidence_source


_SCHEMA = "quantbt.ri.conditional_risk.v1"


@dataclass(frozen=True, slots=True)
class RegimeConditionalRiskV1:
    """Frozen periodic metric support, thresholds and optional composition control."""

    minimum_observations: int
    tail_confidence: float
    risk_free_per_period: float = 0.
    mar_per_period: float = 0.
    omega_threshold_per_period: float = 0.
    mixture: tuple[tuple[str, float], ...] = ()
    chronology_order: tuple[int, ...] = ()

    def __post_init__(self):
        integer(self.minimum_observations, "minimum observations", minimum=2)
        if not 0 <= number(self.tail_confidence, "tail confidence") < 1:
            raise ValueError("tail confidence must lie in [0, 1)")
        for field in ("risk_free_per_period", "mar_per_period", "omega_threshold_per_period"):
            number(getattr(self, field), field)
        if type(self.mixture) is not tuple or type(self.chronology_order) is not tuple:
            raise TypeError("immutable mixture and chronology controls required")
        names, weights = set(), []
        for row in self.mixture:
            if type(row) is not tuple or len(row) != 2:
                raise ValueError("each mixture member requires label and weight")
            label, weight = row
            text(label, "mixture label")
            if label in names or not 0 <= number(weight, "mixture weight") <= 1:
                raise ValueError("distinct state names and weights in [0, 1] required")
            names.add(label)
            weights.append(weight)
        if weights and not isclose(fsum(weights), 1., rel_tol=0., abs_tol=1e-12):
            raise ValueError("mixture weights must sum to one")
        if self.chronology_order and (any(type(index) is not int or index < 0 for index in self.chronology_order)
                or len(set(self.chronology_order)) != len(self.chronology_order)):
            raise ValueError("chronology requires distinct nonnegative period indices")

    @property
    def identity(self):
        return digest(dict(schema=_SCHEMA, **asdict(self)))


def _feature(value, status="VALID", reason=None, **support):
    if value is not None and not isfinite(value):
        value, status, reason = None, "INVALID", "NUMERIC_OVERFLOW"
    return dict(value=value, status=status, reason=reason, **support)


def _mass_ratio(values, *, minimum=1):
    if len(values) < minimum:
        return _feature(None, "INSUFFICIENT", "CONDITIONAL_SUPPORT_BELOW_MINIMUM", count=len(values))
    try:
        gain = fsum(max(amount, 0.) for amount in values)
        loss = fsum(max(-amount, 0.) for amount in values)
    except OverflowError:
        return _feature(None, "INVALID", "NUMERIC_OVERFLOW", count=len(values))
    if not loss:
        return _feature(None, "NO_LOSS" if gain else "UNDEFINED", "ZERO_NEGATIVE_PNL_MASS", count=len(values))
    return _feature(gain / loss, count=len(values), positive_mass=gain, negative_mass=loss)


def _shares(amounts, reason):
    try:
        mass = fsum(amounts.values())
    except OverflowError:
        return dict(status="INVALID", reason="NUMERIC_OVERFLOW", mass=None, shares=None, hhi=None)
    if not mass:
        return dict(status="UNDEFINED", reason=reason, mass=0., shares=None, hhi=None)
    shares = {label: amount / mass for label, amount in amounts.items()}
    return dict(status="VALID", reason=None, mass=mass, shares=shares,
                peak_share=max(shares.values()), hhi=fsum(value * value for value in shares.values()))


def _net_concentration(groups):
    totals = {}
    for label, rows in groups.items():
        values = [row["net_pnl"] for row in rows if row["net_pnl"] is not None]
        try:
            totals[label] = fsum(values) if values else None
        except OverflowError:
            return dict(status="INVALID", reason="NUMERIC_OVERFLOW", population="NET_REGIME_CONTRIBUTION")
    observed = {key: value for key, value in totals.items() if value is not None}
    missing = sum(row["net_pnl"] is None for rows in groups.values() for row in rows)
    if not observed:
        return dict(status="UNAVAILABLE", reason="NO_OBSERVED_NET_PNL",
                    population="NET_REGIME_CONTRIBUTION", missing_periods=missing)
    return dict(status="OBSERVED_ONLY" if missing else "COMPLETE", population="NET_REGIME_CONTRIBUTION",
                missing_periods=missing, net_pnl=totals,
                positive=_shares({key: max(value, 0.) for key, value in observed.items()}, "NO_POSITIVE_PNL"),
                negative=_shares({key: max(-value, 0.) for key, value in observed.items()}, "NO_NEGATIVE_PNL"))


def _moments(samples):
    mean = fsum(value / len(samples) for value in samples)
    variance = fsum((value - mean) ** 2 / len(samples) for value in samples)
    return mean, variance


def _mix_summary(samples, weights, recipe):
    absent = sorted(label for label, weight in weights.items()
                    if weight and len(samples.get(label, ())) < recipe.minimum_observations)
    if absent:
        return dict(status="INSUFFICIENT", reason="MIX_STATE_SUPPORT_BELOW_MINIMUM",
                    absent_or_sparse_states=absent, weights=weights)
    values, masses, means, within_terms = [], [], {}, []
    try:
        for label, weight in weights.items():
            if weight:
                sample = samples[label]
                mean, variance = _moments(sample)
                means[label] = mean
                within_terms.append(weight * variance)
                values.extend(sample)
                masses.extend([weight / len(sample)] * len(sample))
        center = fsum(weights[label] * mean for label, mean in means.items())
        within = fsum(within_terms)
        between = fsum(weights[label] * (mean - center) ** 2 for label, mean in means.items())
        variance = fsum((within, between))
    except OverflowError:
        return dict(status="INVALID", reason="NUMERIC_OVERFLOW", weights=weights)
    if not all(map(isfinite, (center, within, between, variance))):
        return dict(status="INVALID", reason="NUMERIC_OVERFLOW", weights=weights)
    tail = expected_shortfall([-value for value in values], recipe.tail_confidence, weights=masses)
    return dict(status="VALID", weights=weights, mean=center, population_variance=variance,
                within=within, between=between, loss_es=tail.to_metadata(),
                max_drawdown=None, drawdown_reason="ORDERED_PATH_REQUIRED")


def _composition(samples, recipe, total_periods):
    observed_count = sum(map(len, samples.values()))
    if observed_count != total_periods:
        return dict(status="UNAVAILABLE", reason="COMPLETE_RETURN_POPULATION_REQUIRED",
                    missing_periods=total_periods-observed_count)
    actual = {label: len(values) / total_periods for label, values in samples.items()}
    weights = dict(recipe.mixture)
    if weights and "UNKNOWN" in actual and "UNKNOWN" not in weights:
        scenario = dict(status="UNAVAILABLE", reason="EXPLICIT_UNKNOWN_SCENARIO_WEIGHT_REQUIRED", weights=weights)
    else:
        scenario = _mix_summary(samples, weights, recipe) if weights else None
    reference = _mix_summary(samples, actual, recipe)
    if scenario is not None and scenario["status"] == reference["status"] == "VALID":
        scenario["delta_mean"] = scenario["mean"] - reference["mean"]
    return dict(status="DESCRIPTIVE_COMPOSITION", observed=reference, scenario=scenario,
                occupancy=actual, interpretation="OCCUPANCY_REWEIGHT")


def _order_control(rows, recipe, path_identity):
    order = recipe.chronology_order
    if not order:
        return None
    if len(order) != len(rows) or max(order) >= len(rows):
        raise ValueError("chronology must be an exact permutation of the qualified periods")
    if any(row["simple_net_return"] is None for row in rows):
        return dict(status="UNAVAILABLE", reason="COMPLETE_RETURN_POPULATION_REQUIRED")
    if len({row["segment_id"] for row in rows}) != 1:
        return dict(status="UNAVAILABLE", reason="SINGLE_CAPITAL_SEGMENT_REQUIRED")
    source = [row["simple_net_return"] for row in rows]
    starts = [rows[0]["period_start_ns"], *(row["period_end_ns"] for row in rows)]
    output = {}
    for name, indices in (("observed_order", tuple(range(len(rows)))), ("counterfactual_order", order)):
        nav = [1.]
        for index in indices:
            if nav[-1] <= 0:
                return dict(status="UNAVAILABLE", reason="NONPOSITIVE_CAPITAL_CONTINUATION")
            nav.append(nav[-1] * (1. + source[index]))
        if not all(map(isfinite, nav)):
            return dict(status="INVALID", reason="NUMERIC_OVERFLOW")
        output[name] = dict(path_id=digest(dict(source=path_identity, indices=indices)), indices=indices,
                            max_drawdown=scan_ordered_mark_depth(starts, nav))
    return dict(status="ORDERED_RETURN_CONTROL", basis="REORDERED_PERIOD_GROWTH_ARITHMETIC", **output)


def conditional_account_risk(periods, panel, *, panel_id, currency, frequency_ns, recipe):
    rows = panel["rows"][1:]
    groups = defaultdict(list)
    for period, row in zip(periods, rows, strict=True):
        groups[period["label"]].append(row)
    contract = ReportingContractV1(scope="full", unit="account_period", currency=currency,
        baseline_equity=1., baseline_time_ns=periods[0]["start_ns"], scope_end_ns=periods[-1]["end_ns"],
        equity_clock="recorded_event", sampling="explicit_period_returns", annual_periods=1., variance_ddof=0,
        risk_free_per_period=recipe.risk_free_per_period, mar_per_period=recipe.mar_per_period,
        omega_threshold_per_period=recipe.omega_threshold_per_period)
    coverage = ReportingCoverageV1(result_identity=panel_id, producer="APF canonical account panel",
        profile="start_asof_conditional", ledger="unsupported", retained_rows=0, dropped_rows=0,
        reason="canonical return periods and net PnL carry no campaign membership authority")
    daily = frequency_ns == DAY_NS and periods[0]["start_ns"] % DAY_NS == 0
    states, samples = [], {}
    for label, group in groups.items():
        sample = [row["simple_net_return"] for row in group if row["simple_net_return"] is not None]
        samples[label] = sample
        observed_pnl = [row["net_pnl"] for row in group if row["net_pnl"] is not None]
        ratios = reduce_observed_period_ratios(sample, contract, coverage, minimum_observations=recipe.minimum_observations)
        tail = (expected_shortfall([-value for value in sample], recipe.tail_confidence).to_metadata()
                if len(sample) >= recipe.minimum_observations else _feature(
                   None, "INSUFFICIENT", "CONDITIONAL_SUPPORT_BELOW_MINIMUM", sample_count=len(sample), unit="decimal_return"))
        states.append(dict(label=label, periods=len(group), return_observations=len(sample),
            observed_pnl_periods=len(observed_pnl), pnl_coverage="COMPLETE" if len(observed_pnl) == len(group) else "OBSERVED_ONLY",
            returns_coverage="COMPLETE" if len(sample) == len(group) else "OBSERVED_ONLY",
            ratios={metric.metric_id.removeprefix("reporting.period."): metric.to_metadata() for metric in ratios},
            loss_es=tail, daily_pnl_pf=_mass_ratio(observed_pnl, minimum=recipe.minimum_observations) if
            daily else _feature(None, "UNAVAILABLE", "OBSERVED_DAILY_GRID_REQUIRED"),
            campaign_pf=_feature(None, "UNAVAILABLE", "OWNER_CAMPAIGN_ENTRY_COHORT_REQUIRED")))
    return dict(schema=_SCHEMA, plan_id=recipe.identity, canonical_panel_id=panel_id, period_clock_ns=frequency_ns,
                cohort_id=digest(dict(panel=panel_id, periods=periods)), currency=currency,
                contract=contract.to_metadata(), states=sorted(states, key=lambda row: row["label"]),
                monetary_concentration=_net_concentration(groups), composition=_composition(samples, recipe, len(rows)),
                ordered_control=_order_control(rows, recipe, panel_id))


def campaign_concentration_witness(ledger, contract, *, entry_states, role, ready_ns):
    """Bind caller-reviewed entry cohorts to an exact closed-action owner ledger."""
    if (type(ledger) is not LedgerObservations or type(contract) is not ReportingContractV1
            or contract.unit != "closed_action" or contract.scope_end_ns <= contract.baseline_time_ns):
        raise ValueError("typed closed-action scope and authoritative recorded ledger required")
    if type(entry_states) is not tuple or any(type(row) is not tuple or len(row) != 2 for row in entry_states):
        raise TypeError("immutable action ID and entry state pairs required")
    action_ids = {roster.action_id for roster in ledger.rosters}
    assignments = {}
    for action, label in entry_states:
        text(label, "entry cohort state")
        if type(action) is not str or action not in action_ids or action in assignments:
            raise ValueError("distinct entry assignments to recorded action IDs required")
        assignments[action] = label
    content_id = digest(dict(schema="quantbt.ri.campaign_entry_cohorts.v1", ledger=ledger.identity,
                             reporting_contract=contract.identity, entry_states=assignments))
    return bind_regime_evidence_source(content_id, role=role, start_ns=contract.baseline_time_ns,
                                       end_ns=contract.scope_end_ns, ready_ns=ready_ns)


def review_regime_campaign_concentration(*, ledger, contract, entry_states, witness, access, budget=None):
    """Describe profits and losses of closed campaigns on their reviewed entry cohort."""
    if type(witness) is not AccessWitness or type(access) is not AccessPolicy or access.purpose != "diagnostic":
        raise PermissionError("current diagnostic grant for the retained campaign roster required")
    if witness != campaign_concentration_witness(ledger, contract, entry_states=entry_states,
                                                  role=witness.role, ready_ns=witness.ready_ns):
        raise PermissionError("campaign witness differs from its owner ledger, scope or entry cohorts")
    access.require(witness)
    budget = EvidenceBudget() if budget is None else budget
    if type(budget) is not EvidenceBudget:
        raise TypeError("typed evidence budget required")
    if len(ledger.records) + len(ledger.rosters) > budget.max_rows:
        raise ResourceLimit("campaign population exceeds the row budget")

    report = reduce_ledger(ledger, contract, retain_campaign_economics=True)
    metadata = report.to_metadata()["provenance"]
    base = dict(schema="quantbt.ri.campaign_concentration.v1", currency=contract.currency,
                ledger_id=ledger.identity, contract_id=contract.identity, usage_id=access.identity,
                witness_id=witness.identity, population="COMPLETE_CLOSED_ACTIONS_BY_REVIEWED_ENTRY_STATE")
    if not metadata["population_complete"]:
        return Record.of(base | dict(status="UNAVAILABLE", reason=metadata["unavailable_reason"]))
    outcomes = metadata["campaign_economics"]
    if any(row["net_pnl"] is None for row in outcomes["closed"]):
        return Record.of(base | dict(status="INVALID", reason="NUMERIC_OVERFLOW"))
    labels = dict(entry_states)
    groups, unfinished = defaultdict(list), defaultdict(int)
    for row in outcomes["closed"]:
        groups[labels.get(row["action_id"], "UNKNOWN")].append(row["net_pnl"])
    for action_id in outcomes["unfinished_action_ids"] or ():
        unfinished[labels.get(action_id, "UNKNOWN")] += 1
    positive, negative = {}, {}
    states = []
    try:
        for label in sorted(set(groups) | set(unfinished)):
            values = groups[label]
            positive[label] = fsum(max(value, 0.) for value in values)
            negative[label] = fsum(max(-value, 0.) for value in values)
            states.append(dict(label=label, closed_count=len(values),
                unfinished_count=unfinished[label] if outcomes["unfinished_action_ids"] is not None else None,
                positive_campaign_mass=positive[label], negative_campaign_mass=negative[label],
                profit_factor=_mass_ratio(values)))
    except OverflowError:
        return Record.of(base | dict(status="INVALID", reason="NUMERIC_OVERFLOW"))
    result = Record.of(base | dict(status="AVAILABLE" if outcomes["closed"] else "EMPTY", states=states,
        unfinished_roster_available=outcomes["unfinished_action_ids"] is not None,
        positive=_shares(positive, "NO_POSITIVE_CLOSED_CAMPAIGN_PNL"),
        negative=_shares(negative, "NO_NEGATIVE_CLOSED_CAMPAIGN_PNL")))
    if len(result.payload.encode()) > budget.max_total_bytes:
        raise ResourceLimit("campaign concentration exceeds the evidence byte budget")
    return result
