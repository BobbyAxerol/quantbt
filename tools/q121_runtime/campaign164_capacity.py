"""Source-only cardinality proof for the proposed continuous client loan.

Call ``analyze_capacity(facts.spot, facts.perpetual, facts.funding, clocks=...)``
with the immutable tuples returned by campaign164_facts.prepare. This module
does not import that loader, quantbt, numpy, or a native extension, and does no
I/O. The caller owns custody verification, request construction and reporting.

Retained evidence: .maturin/q121-16-4/attempt-001/
campaign-source-preflight-02/receipt.json has 17518 spot closes, 17520 perpetual
closes, 2191 funding records and 208 action refreshes (39628 base carry nodes).
Its original pilot-finance/financed_carry-family-00004-audit-base/buffers.npz
inventory is 1034 snapshots: 404 source, 5 namespace-1, 615 namespace-2 and 10
boundaries. Those namespaces are NOT action classifications. Neither that week
nor 1034*104 is a measured long count or a proven lower bound.

The declared candidate is ONE two-leg sequential financial package: borrow at
first_entry_ns, then repay at repay_at_ns after last_exit_ns. Explicit daily
UTC-midnight accruals are noncapitalizing; repayment services the final partial
day. No interest/cash/fill/accounting calculation belongs here. PackagePlan's
default locus is client (src/quantbt/core/package_execution.py:291-315); the
pilot uses that default (tools/q121_runtime/pilot164_request.py:91-110).

All bounds mean required retention IF dispatch and capture complete, not that
the current cap allows completion. They are not upper bounds or admission.
"""

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation


HOUR_NS = 3_600_000_000_000
DAY_NS = 24 * HOUR_NS
PUBLIC_MAX_SNAPSHOTS = 100_000
_CARRY = "rust/crates/quantbt-engine/src/account/carry/"
_OBS = _CARRY + "observations.rs:26-28,55-83,109-128"
_LIFE = _CARRY + "orders/packages/lifecycle.rs:306-369"
_WAKE = _CARRY + "orders/packages/runtime.rs:310-403"
_TIMER = _CARRY + "orders/packages/runtime.rs:19-49,60-81,257-305"
_PILOT = "tools/q121_runtime/pilot164_request.py:64-107"
_PREFLIGHT = "tools/q121_runtime/campaign164_preflight.py:67-92"


@dataclass(frozen=True)
class CapacityClocks:
    opening_at_ns: int
    horizon_ns: int
    configured_at_ns: int
    first_entry_ns: int
    last_exit_ns: int
    repay_at_ns: int
    package_deadline_ns: int
    action_times_ns: tuple[int, ...]
    accrual_times_ns: tuple[int, ...]
    grid_times_ns: tuple[int, ...]
    risk_update_times_ns: tuple[int, ...] = ()
    locus: str = "client"
    capitalizing: bool = False
    submit_latency_ns: int = 0
    feedback_latency_ns: int = 0
    include_modeled_opportunities: bool = False


@dataclass(frozen=True)
class CapacityComponent:
    name: str
    count: int
    source_refs: tuple[str, ...]


@dataclass(frozen=True)
class CapacityEstimate:
    status: str
    source_counts: tuple[tuple[str, int], ...]
    typed_event_components: tuple[CapacityComponent, ...]
    boundary_components: tuple[CapacityComponent, ...]
    conditional_components: tuple[CapacityComponent, ...]
    typed_input_snapshot_lower_bound: int
    conditional_snapshot_lower_bound: int | None
    conditional_exceeds_public_cap: bool | None
    mandatory_client_wake_times_ns: tuple[int, ...]
    missing_close_times_ns: tuple[tuple[str, int], ...]
    source_blockers: tuple[str, ...]
    assumptions: tuple[str, ...]
    limits: tuple[str, ...]
    actual_snapshot_count: None = None


_ASSUMPTIONS = (
    "The caller verifies original prepare() fact custody and emits the listed typed inputs once.",
    "capture_events=True; successful full-horizon dispatch, valuation and finish_observations.",
    "One sequential client package is configured once and remains in the package map through horizon.",
    "The package is not stopped from first entry through repayment; borrow succeeds and its feedback arrives.",
    "The two financial legs use zero submit/feedback latency; repay.not_before is repay_at_ns.",
    "Explicit daily accruals are noncapitalizing; no extra borrow or servicing leg is inferred.",
    "When enabled, modeled opportunities have a distinct liquidity identity per symbol/side/action, as in the pilot.",
)
_LIMITS = (
    "Actual long snapshots/fills/closed campaigns are UNKNOWN; NEEDS_NATIVE_PILOT, not financial admission.",
    "A bound below the public cap does not prove capacity: no upper bound is supplied.",
    "Decisions, commands, fills, account/financial feedback, retries and deadline wakes are omitted.",
    "Modeled opportunities and their mandatory matches are counted only when explicitly enabled.",
    "Generated borrow/repay nodes and their valuation feedback are also omitted conservatively.",
    "Same-clock feedback can produce additional wakes after timer removal; only one wake per active clock is bounded.",
    "No native 1,000,000-cell, order/event/trace, byte/RSS, risk or combined debt/accounting oracle proof.",
    "Missing closes are not synthesized; source-backed cardinality alone does not prove valid valuations.",
)


def _clock(name, value):
    if type(value) is not int or not 0 <= value < 2**63:
        raise ValueError(f"{name} must be a nonnegative int64 clock")


def _clocks(name, values):
    if type(values) is not tuple:
        raise ValueError(f"{name} must be an immutable tuple")
    for value in values:
        _clock(name, value)
    if any(a >= b for a, b in zip(values, values[1:])):
        raise ValueError(f"{name} must be strictly increasing, without duplicate clocks")


def _facts(name, rows, *, prices):
    if type(rows) is not tuple:
        raise ValueError(f"{name} facts must be an immutable tuple")
    for row in rows:
        if type(row) is not tuple or len(row) != (3 if prices else 2):
            raise ValueError(f"{name} fact shape differs")
        _clock(name, row[0])
        if prices and row[0] % HOUR_NS:
            raise ValueError(f"{name} candle must have an exact hourly opening")
        for value in row[1:]:
            try:
                valid = (type(value) is str and Decimal(value).is_finite()
                         and (not prices or Decimal(value) > 0))
            except InvalidOperation:
                valid = False
            if not valid:
                raise ValueError(f"{name} requires finite original decimal text")
    _clocks(name, tuple(row[0] for row in rows))


def analyze_capacity(spot: tuple, perpetual: tuple, funding: tuple, *,
                     clocks: CapacityClocks) -> CapacityEstimate:
    """Return exact listed-input counts and a conditional prospective lower bound.

    Source close events use opening < close <= horizon; preload/closing-source
    rows outside this interval do not create events. Action opens are separate
    typed refreshes, even when a close has the same timestamp. Funding creates
    entitlement AND payment, not one event per clock. Terms are declared at
    opening; configuration and risk-update clocks are explicit.

    One committed-event snapshot per listed typed node, plus opening/grid/close
    boundaries, follows carry/observations.rs. Coincident boundaries/events are
    distinct captures, not deduplicated wall clocks. No capital-flow pre/post
    snapshots are added: borrow/repay are NOT external Capital operations
    (carry/observations.rs:99-104,120-121).

    Conditional feedback: one per carry node strictly AFTER configuration,
    through horizon, even before first entry or after repayment/stopping, since
    lifecycle.rs:314 only checks packages.is_empty(). Configuration-clock carry
    is excluded because relative dispatch order is not established here. Risk
    updates independently enqueue one valuation feedback (lifecycle.rs:115-166).

    Conditional wakes: union active feedback clocks with initial entry and the
    repay-not-before timer. Client feedback (not exchange/native carry) triggers
    refresh_packages. Pending (package_id, clock) timers deduplicate triggers;
    wake dispatch removes a timer. Thus this union is only a LOWER bound, never
    an exact internal-node count. Feedback/execution/decision phase ordering is
    preserved by not adding a native wake, a wake per source, or a second copy
    of an already-counted entry/repay timer. See _WAKE, _TIMER and
    rust/crates/quantbt-engine/src/orders/execution_v1/types.rs:254-271.

    Invalid/mutable/nonmonotone inputs raise ValueError. Missing required source
    or unsupported clocks/semantics return UNKNOWN and no conditional total.
    Hourly source gaps are exposed but never filled; available rows still have
    exact counts. A supported result is NEEDS_NATIVE_PILOT, never PASS.
    """
    if type(clocks) is not CapacityClocks:
        raise ValueError("CapacityClocks required")
    c = clocks
    if type(c.include_modeled_opportunities) is not bool:
        raise ValueError("include_modeled_opportunities must be boolean")
    for name in ("opening_at_ns", "horizon_ns", "configured_at_ns", "first_entry_ns",
                 "last_exit_ns", "repay_at_ns", "package_deadline_ns",
                 "submit_latency_ns", "feedback_latency_ns"):
        _clock(name, getattr(c, name))
    for name in ("action_times_ns", "accrual_times_ns", "grid_times_ns", "risk_update_times_ns"):
        _clocks(name, getattr(c, name))
    for name, rows, prices in (("spot", spot, True), ("perpetual", perpetual, True),
                               ("funding", funding, False)):
        _facts(name, rows, prices=prices)
    if c.horizon_ns < c.opening_at_ns:
        raise ValueError("horizon precedes opening")
    if any(not c.opening_at_ns <= at <= c.horizon_ns for at in c.grid_times_ns):
        raise ValueError("observation grid outside horizon")
    if any(not c.first_entry_ns < at < c.repay_at_ns for at in c.accrual_times_ns):
        raise ValueError("explicit accrual must be after draw and before repayment")

    blockers = []
    if not (c.opening_at_ns <= c.configured_at_ns <= c.first_entry_ns <= c.last_exit_ns
            < c.repay_at_ns < c.package_deadline_ns <= c.horizon_ns):
        blockers.append("Loan/configuration/deadline interval is not covered by the horizon")
    if c.locus != "client" or c.capitalizing is not False or c.submit_latency_ns or c.feedback_latency_ns:
        blockers.append("Only a noncapitalizing zero-latency client-locus candidate is proved")
    daily = tuple(range((c.first_entry_ns // DAY_NS + 1) * DAY_NS, c.repay_at_ns, DAY_NS))
    if c.accrual_times_ns != daily:
        blockers.append("Explicit daily UTC-midnight accrual schedule is incomplete or differs")
    if (not c.action_times_ns or c.action_times_ns[0] != c.first_entry_ns
            or c.action_times_ns[-1] != c.last_exit_ns):
        blockers.append("Action clocks must start at first entry and end at last exit")

    def inside(at):
        return c.opening_at_ns <= at <= c.horizon_ns

    actions = tuple(at for at in c.action_times_ns if inside(at))
    sources = ({row[0]: row[1:] for row in spot}, {row[0]: row[1:] for row in perpetual})
    for symbol, rows in zip(("spot", "perpetual"), sources):
        if c.opening_at_ns not in rows:
            blockers.append(f"Missing {symbol} opening source at {c.opening_at_ns}")
        for at in actions:
            if at not in rows:
                blockers.append(f"Missing {symbol} action open at {at}")
            else:
                numerator, denominator = Decimal(rows[at][0]).as_integer_ratio()
                if numerator * 100 % denominator:
                    blockers.append(f"Off-grid {symbol} action open at {at}")
    rates = tuple(at for at, _ in funding if c.opening_at_ns < at <= c.horizon_ns)
    for at in rates:
        prior = at // HOUR_NS * HOUR_NS - HOUR_NS
        if prior not in sources[1]:
            blockers.append(f"Missing exact perpetual funding reference at {prior}")

    spot_closes, perp_closes = (
        tuple(at + HOUR_NS for at in rows if c.opening_at_ns < at + HOUR_NS <= c.horizon_ns)
        for rows in sources
    )
    # Clock multiplicity is intentional: distinct typed sources remain distinct.
    carry = (
        ("spot_closes", spot_closes, (_PILOT, _PREFLIGHT)),
        ("perpetual_closes", perp_closes, (_PILOT, _PREFLIGHT)),
        ("funding_entitlements", rates, (_PILOT, _PREFLIGHT)),
        ("funding_payments", rates, (_PILOT, _PREFLIGHT)),
        ("action_spot_refreshes", tuple(at for at in actions if at in sources[0]), (_PILOT, _PREFLIGHT)),
        ("action_perpetual_refreshes", tuple(at for at in actions if at in sources[1]), (_PILOT, _PREFLIGHT)),
        ("borrow_terms", (c.opening_at_ns,), ("tools/q121_runtime/pilot164_request.py:91-94",)),
        ("explicit_daily_accruals", tuple(at for at in c.accrual_times_ns if inside(at)),
         ("tools/q121_runtime/pilot164_request.py:93-94",)),
    )
    risk = tuple(at for at in c.risk_update_times_ns if inside(at))
    typed = tuple(CapacityComponent(name, len(times), refs + (_OBS,)) for name, times, refs in carry)
    typed += (
        CapacityComponent("package_configuration", int(inside(c.configured_at_ns)), (_TIMER, _OBS)),
        CapacityComponent("risk_updates", len(risk), (_PILOT, _OBS)),
    )
    opportunity_count = (2 * sum(at in rows for rows in sources for at in actions)
                         if c.include_modeled_opportunities else 0)
    if c.include_modeled_opportunities:
        typed += (CapacityComponent("unique_modeled_opportunities", opportunity_count,
                  (_PILOT, _CARRY + "orders/matching.rs:9-83", _OBS)),)
    boundaries = tuple(CapacityComponent(name, count, (_OBS,)) for name, count in (
        ("opening_boundary", 1), ("declared_grid_boundaries", len(c.grid_times_ns)), ("closing_boundary", 1)))
    base = sum(item.count for item in typed + boundaries)

    feedback = tuple(at for _, times, _ in carry for at in times if at > c.configured_at_ns)
    # Risk feedback is unconditional on package-map presence; include only the
    # post-configuration subset so the same conservative wake rule applies.
    risk_feedback = tuple(at for at in risk if at > c.configured_at_ns)
    wakes = tuple(sorted({c.first_entry_ns, c.repay_at_ns} | {
        at for at in feedback + risk_feedback if c.first_entry_ns <= at <= c.repay_at_ns
    }))
    conditional = (
        CapacityComponent("carry_valuation_feedback", len(feedback), (_LIFE, _OBS)),
        CapacityComponent("risk_valuation_feedback", len(risk_feedback),
                          (_CARRY + "orders/packages/lifecycle.rs:115-166", _OBS)),
        CapacityComponent("distinct_active_client_wakes_including_entry_repay", len(wakes),
                          (_WAKE, _TIMER, _OBS)),
    ) if not blockers else ()
    if not blockers and c.include_modeled_opportunities:
        conditional += (CapacityComponent("mandatory_opportunity_matches", opportunity_count,
                        (_CARRY + "orders/matching.rs:17-75", _OBS)),)
    lower = base + sum(item.count for item in conditional) if not blockers else None
    expected_closes = range((c.opening_at_ns // HOUR_NS + 1) * HOUR_NS, c.horizon_ns + 1, HOUR_NS)
    gaps = tuple((symbol, at) for symbol, closes in (("spot", set(spot_closes)),
                                                   ("perpetual", set(perp_closes)))
                 for at in expected_closes if at not in closes)
    counts = (
        ("spot_closes", len(spot_closes)), ("perpetual_closes", len(perp_closes)),
        ("funding_records", len(rates)), ("funding_events", 2 * len(rates)),
        ("action_frontiers", len(actions)),
        ("action_price_updates", len(carry[4][1]) + len(carry[5][1])),
        ("base_external_carry_events", sum(len(times) for _, times, _ in carry[:6])),
    )
    return CapacityEstimate(
        status="UNKNOWN" if blockers else "NEEDS_NATIVE_PILOT", source_counts=counts,
        typed_event_components=typed, boundary_components=boundaries,
        conditional_components=conditional, typed_input_snapshot_lower_bound=base,
        conditional_snapshot_lower_bound=lower,
        conditional_exceeds_public_cap=None if lower is None else lower > PUBLIC_MAX_SNAPSHOTS,
        mandatory_client_wake_times_ns=() if blockers else wakes,
        missing_close_times_ns=gaps, source_blockers=tuple(blockers),
        assumptions=_ASSUMPTIONS, limits=_LIMITS,
    )
