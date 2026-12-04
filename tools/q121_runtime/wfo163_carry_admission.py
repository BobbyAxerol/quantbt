"""Read-only controls for the frozen public carry policy, not an alternate engine."""
from dataclasses import replace
from types import SimpleNamespace

from examples._q121_carry_policy import BASE_COUNTS_PER_LOT, DAY, HOUR, CarryPolicy


def exit_controls():
    bars = tuple((t, "100.00", "100.00") for t in range(0, 6*DAY, HOUR))
    from examples._q121_carry_inputs import CarryFacts
    from quantbt.core.financial_wfo import FinancialWfoPeriodV1, FinancialWfoPolicyV1
    facts = CarryFacts(bars, bars, tuple((t, "-0.0001") for t in range(0, 6*DAY, 8*HOUR)), "a"*64)
    period = FinancialWfoPeriodV1(opening_at_ns=2*DAY, closing_at_ns=6*DAY,
        interval_ns=HOUR, first_action_at_ns=2*DAY+HOUR)
    policies = (FinancialWfoPolicyV1(period=period,
        params={"funding_lookback": 3, "entry_bps": 0.}),)
    at = 3*DAY+HOUR
    class Context:
        received_at = at
        observations = SimpleNamespace()
        def __init__(self, base, hedge):
            self.base, self.hedge, self.commands = base, hedge, []
        def known_balance_count(self, *args): return self.base
        def known_position_count(self, *args): return self.hedge
        def submit(self, value): self.commands.append(value)
    missing = replace(facts, spot=tuple(r for r in facts.spot if r[0] != at))
    left = Context(10*BASE_COUNTS_PER_LOT, -10)
    CarryPolicy(missing, policies).on_order_event(left)
    right = Context(0, -10)
    CarryPolicy(facts, policies).on_order_event(right)
    commands = lambda rows: [dict(symbol=c.symbol, side=c.side, lots=c.demand_count,
        reduce_only=c.reduce_only) for c in rows]
    unsafe = bool(any(c.symbol == 1 and c.side == 1 for c in left.commands)
                  and not any(c.symbol == 0 and c.side == -1 for c in left.commands))
    residual = not any(c.symbol == 1 and c.side == 1 for c in right.commands)
    return dict(missing_spot_open=dict(base_lots=10, hedge_lots=-10,
        emitted=commands(left.commands), unpaired_hedge_close=unsafe),
        residual_short=dict(base_lots=0, hedge_lots=-10,
        emitted=commands(right.commands), no_recovery_command=residual),
        status="BLOCKED_POLICY_EXIT_CONTRACT" if unsafe or residual else "CONTROL_PASS",
        native_accounting_defect_demonstrated=False, actual_pilot_occurrence="NOT_ESTABLISHED")
