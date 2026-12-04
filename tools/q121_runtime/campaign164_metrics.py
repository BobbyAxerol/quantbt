"""Pure, continuous-account campaign support and renderer data; no execution."""
from bisect import bisect_right
from fractions import Fraction

import numpy as np

from quantbt.metrics.report_contracts import ReportingContractV1, ReportingCoverageV1
from quantbt.metrics.reporting.account import reduce_account
from quantbt.metrics.reporting.inputs import AccountObservations, UndefinedPeriodReturn
from . import family164_oracle as linear
from .campaign164_calendar import DAY
from .campaign164_loan_evidence import LoanEvidence

Q, LOT = 100_000_000, 10_000


def fill_identity(fills):
    """Economic fills in original order, excluding the fee being controlled."""
    return [(f.economic, f.available, f.symbol, f.quantity, str(f.price)) for f in fills]


def fee_control(base_fills, stressed_fills, base, stressed):
    """Only assert a double-rate identity when the observed fills are equal."""
    if fill_identity(base_fills) != fill_identity(stressed_fills):
        return dict(status="REACTIVE_POLICY_DIFFERENCE", actual_fills_equal=False,
            fixed_fill_identity="NOT_APPLICABLE", base_fills=len(base_fills), stressed_fills=len(stressed_fills))
    expected = sum(linear._count(abs(f.quantity)*Fraction(1, LOT)*f.price*Fraction(8, 10_000))
                   for f in base_fills)
    extra = stressed["fees_quote_count"]-base["fees_quote_count"]
    if (stressed["fees_quote_count"] != expected
            or base["terminal_quote_count"]-stressed["terminal_quote_count"] != extra
            or any(base.get(k, 0) != stressed.get(k, 0) for k in ("funding_quote_count",
                "realized_perp_quote_count", "interest_quote_count", "terminal_principal_count",
                "terminal_interest_count", "terminal_spot_count", "terminal_perp_lots"))):
        raise AssertionError("equal-fill double-rate accounting identity differs")
    linear._near(base["terminal_nav"]-stressed["terminal_nav"], extra/Q, "double-rate NAV delta")
    return dict(status="PASS_EQUAL_FILL_DOUBLE_RATE_ACCOUNTING", actual_fills_equal=True,
        incremental_fee_quote_count=extra,
        double_fee_rounding_residual_quote_count=expected-2*base["fees_quote_count"],
        rounding="Half-even per actual fill at each rate; rounded counts need not double exactly.")


def activity(fills, slots, carry_boundaries, *, start, stop):
    """Count actual exposure episodes; weekly policy state is never an input."""
    fills, slots = tuple(fills), tuple(slots)
    frontiers = {s.entry for s in slots} | {s.exit for s in slots}
    exposure, episodes, current = [0, 0], [], None
    times, perp_prefix = [], [0]
    for f in fills:
        if (f.economic not in frontiers or f.available != f.economic or f.symbol not in (0, 1)
                or not f.quantity or times and f.economic < times[-1]):
            raise ValueError("chronological actual fills on registered weekly frontiers required")
        if current is None:
            current = dict(opened_at=f.economic, closed_at=None, fills=0)
            episodes.append(current)
        previous = exposure[f.symbol]
        exposure[f.symbol] += f.quantity
        if previous * exposure[f.symbol] < 0 or exposure[0] < 0:
            raise ValueError("unsupported exposure reversal or short spot")
        current["fills"] += 1
        if not any(exposure):
            current["closed_at"] = f.economic
            current = None
        times.append(f.economic)
        perp_prefix.append(exposure[1])
    weeks = []
    for s in slots:
        left, right = max(start, s.entry), min(s.exit, stop)
        if left >= right:
            continue
        n = sum(left <= f.economic < right for f in fills)
        held = any(e["opened_at"] < right and
                   (e["closed_at"] is None or e["closed_at"] > left) for e in episodes)
        weeks.append(dict(slot=s.identifier, entry=s.entry, exit=s.exit, fills=n, active=bool(n or held)))
    boundaries = tuple(carry_boundaries)
    if any(b <= a for a, b in zip(boundaries, boundaries[1:])):
        raise ValueError("unique chronological funding entitlement boundaries required")
    carry = sum(start < at <= stop and perp_prefix[bisect_right(times, at-1)] != 0 for at in boundaries)
    closed = sum(e["closed_at"] is not None and start < e["closed_at"] <= stop for e in episodes)
    counts = dict(fills=sum(start < f.economic <= stop for f in fills), closed_campaigns=closed,
                  carry_boundaries=carry)
    support = {k: dict(actual=v, minimum=m, status="MET" if v >= m else "INSUFFICIENT")
               for k, v, m in (("fills", counts["fills"], 30), ("closed_campaigns", closed, 20),
                               ("carry_boundaries", carry, 20))}
    return dict(**counts, support=support, weekly_slots=weeks,
        inactive_slots=sum(not w["active"] for w in weeks),
        open_campaigns_at_end=sum(e["opened_at"] <= stop and
            (e["closed_at"] is None or e["closed_at"] > stop) for e in episodes),
        campaigns=[e for e in episodes if e["opened_at"] <= stop and
                   (e["closed_at"] is None or e["closed_at"] > start)],
        definition="Actual flat/nonflat spot+perp episodes; carry uses perp lots strictly before funding entitlement.")


def daily_indices(buffers, start, stop):
    """Include baseline once and exact (start, stop] daily closes, not events."""
    if start % DAY or stop % DAY or start >= stop:
        raise ValueError("UTC midnight scope required")
    selected = {}
    for i, (clock, kind) in enumerate(zip(buffers["clocks"], buffers["kinds"], strict=True)):
        at = int(clock[0])
        if kind not in (0, 4, 5) or not start <= at <= stop:
            continue
        if at in selected and buffers["nav"][selected[at]] != buffers["nav"][i]:
            raise AssertionError("grid/closing NAV at shared boundary differs")
        selected[at] = i
    expected = tuple(range(start, stop+1, DAY))
    if set(selected) != set(expected):
        raise ValueError("complete exact daily boundary observations required")
    rows = [selected[t] for t in expected]
    if not all(buffers["valid"][rows]) or not np.isfinite(buffers["nav"][rows]).all():
        raise ValueError("invalid daily NAV cannot be dropped")
    return rows


def account_report(points, identity):
    """Reuse Reporting V1 unchanged; opening NAV is a baseline, not a return."""
    first, last = points[0], points[-1]
    if first["nav"] <= 0:
        return dict(status="undefined", reason="nonpositive scope-entry NAV", metrics=[])
    contract = ReportingContractV1(scope="full" if first["at"] == points[0]["account_opening_at"] else "scoped",
        unit="account_period", currency="USDT", baseline_equity=first["nav"],
        baseline_time_ns=first["at"], scope_end_ns=last["at"], sampling="observed_daily_utc",
        annual_periods=365., equity_clock="daily_close")
    coverage = ReportingCoverageV1(result_identity=identity, producer=__name__, profile="cold_daily_boundaries",
        ledger="complete", retained_rows=len(points)-1, dropped_rows=0)
    obs = AccountObservations(times_ns=np.array([p["at"] for p in points[1:]], dtype=np.int64),
        equity=np.array([p["nav"] for p in points[1:]]), coverage=coverage)
    try:
        obs = obs.with_derived_returns(contract, partial_mask=np.zeros(len(points)-1, dtype=bool),
            witness="Original midnight grid/closing NAV; period (previous midnight, boundary]; baseline excluded.")
    except UndefinedPeriodReturn as error:
        obs = AccountObservations(times_ns=obs.times_ns, equity=obs.equity, coverage=coverage,
                                  returns=error.observations)
    return reduce_account(obs, contract, backend="python").to_metadata()


def _loan_curve(result, request):
    if request.order_bundle.package_bundle is None:
        return [(request.observation_plan.opening_at, 0, 0)]
    loan = LoanEvidence(request, result.native)
    b, rows, cash = result.observation_history.buffers, [], 20_000*Q
    for i, clocks in enumerate(b["clocks"]):
        identity, source, sequence = map(int, b["identities"][i])
        if b["kinds"][i] == 1 and loan.observe(identity, tuple(map(int, clocks)), source, sequence, available_cash=cash):
            rows.append((int(clocks[0]), loan.interest, loan.cash_delta))
        for key, value in zip(linear._slice(b, "wallet", i, "wallet_keys"),
                              linear._slice(b, "wallet", i, "wallet_counts"), strict=True):
            if tuple(key) == (0, 0):
                cash = int(value[0])
    loan.complete()
    return [(request.observation_plan.opening_at, 0, 0), *rows]


def economics(result, request, fills, reconciliation):
    """Daily original resources, cumulative exact costs and a marked PnL bridge."""
    b, opening, stop = result.observation_history.buffers, request.observation_plan.opening_at, request.as_of
    rows = daily_indices(b, opening, stop)
    events = {e.event_id: e for e in request.carry_bundle.events}
    funding = sorted((int(r[2]), int(r[6])) for r in result.native.carry_trace.reshape(-1, 9)
        if int(r[0]) in events and events[int(r[0])].kind == "funding_payment")
    loans = _loan_curve(result, request)
    state, cursor, fc, paid, lc, spot_cash = linear._State(), 0, 0, 0, 0, 0
    points = []
    for i in rows:
        at = int(b["clocks"][i, 0])
        while cursor < len(fills) and fills[cursor].available <= at:
            f = fills[cursor]
            state = state.fill(f)
            if f.symbol == 0:
                spot_cash -= linear._count(f.quantity*Fraction(1, LOT)*f.price)
            cursor += 1
        while fc < len(funding) and funding[fc][0] <= at:
            paid += funding[fc][1]
            fc += 1
        while lc+1 < len(loans) and loans[lc+1][0] <= at:
            lc += 1
        interest, loan_cash = loans[lc][1:]
        wallet = {tuple(map(int, k)): tuple(map(int, v)) for k, v in zip(
            linear._slice(b, "wallet", i, "wallet_keys"), linear._slice(b, "wallet", i, "wallet_counts"), strict=True)}
        quote, base = wallet[(0, 0)], wallet.get((0, 1), (0,)*7)
        prices = {tuple(map(int, k)): float(v) for k, v in zip(linear._slice(b, "price", i, "price_keys"),
            linear._slice(b, "price", i, "price_values"), strict=True)}
        lots = sum(map(int, linear._slice(b, "position", i, "position_lots")))
        upl = sum(float(v) for v, valid in zip(linear._slice(b, "position", i, "position_value"),
            linear._slice(b, "position", i, "position_valid"), strict=True) if valid)
        spot, cash, debt = sum(base[:3]), sum(quote[:3]), quote[3]+quote[4]
        if (spot, lots, cash) != (state.base, state.lots, state.quote+paid+loan_cash):
            raise AssertionError("daily resource counts differ from audited fill/loan bridge")
        spot_value = spot/Q*prices[(0, 1)]
        pnl = (spot_cash+state.realized+paid-state.fees-interest)/Q+spot_value+upl
        nav = float(b["nav"][i])
        points.append(dict(at=at, account_opening_at=opening, nav=nav, cash_quote_count=cash,
            spendable_quote_count=quote[0], reserved_quote_count=quote[1], locked_quote_count=quote[2],
            principal_quote_count=quote[3], interest_due_quote_count=quote[4], debt_quote_count=debt,
            spot_count=spot, spendable_spot_count=base[0], reserved_spot_count=base[1], perp_lots=lots,
            spot_value_quote=spot_value, perp_notional_quote=lots/LOT*prices[(1, 0)],
            perp_unrealized_quote=upl, spot_trade_cash_quote_count=spot_cash,
            realized_perp_quote_count=state.realized, fees_quote_count=state.fees,
            funding_quote_count=paid, interest_quote_count=interest, pnl_since_open_quote=pnl,
            nav_resource_residual_quote=nav-((cash-debt)/Q+spot_value+upl),
            pnl_bridge_residual_quote=nav-20_000-pnl))
    for name in ("fees_quote_count", "funding_quote_count", "realized_perp_quote_count", "interest_quote_count"):
        if points[-1][name] != reconciliation.get(name, 0):
            raise AssertionError("terminal reducer/oracle component differs: "+name)
    if any(abs(p[k]) > 1e-8 for p in points for k in ("nav_resource_residual_quote", "pnl_bridge_residual_quote")):
        raise AssertionError("daily PnL/resource residual exceeds oracle tolerance")
    return points


def scope_report(points, fills, slots, boundaries, start, stop, identity):
    selected = [p for p in points if start <= p["at"] <= stop]
    first, last = selected[0], selected[-1]
    components = {k: last[k]-first[k] for k in ("spot_trade_cash_quote_count", "realized_perp_quote_count",
        "fees_quote_count", "funding_quote_count", "interest_quote_count", "spot_value_quote", "perp_unrealized_quote")}
    expected = (components["spot_trade_cash_quote_count"]+components["realized_perp_quote_count"]
        +components["funding_quote_count"]-components["fees_quote_count"]-components["interest_quote_count"])/Q
    expected += components["spot_value_quote"]+components["perp_unrealized_quote"]
    return dict(start=start, stop=stop, baseline=first, terminal=last, pnl_quote=last["nav"]-first["nav"],
        pnl_components=components, pnl_bridge_residual_quote=last["nav"]-first["nav"]-expected,
        account=account_report(selected, identity), activity=activity(fills, slots, boundaries, start=start, stop=stop))
