"""Two prescribed financing fixtures; intent only, never account simulation."""
from dataclasses import replace
from decimal import Decimal, ROUND_FLOOR

from quantbt.core.financial_observations import FinancialObservationPlanV2

from .pilot164_policy import WeeklyPolicy, ENTRY, EXIT, COUNTS_PER_LOT, BUDGET, LOT
from .pilot164_request import make_request

Q = 100_000_000


def make_control(facts, case):
    if case not in ("full", "adverse"):
        raise ValueError("unregistered financing control")
    request = make_request(facts, "financed_carry")
    bundle = request.order_bundle
    opportunities = []
    for opportunity in bundle.opportunities:
        if case == "adverse" and opportunity.available_at == EXIT and opportunity.symbol == 1:
            continue
        if case == "adverse" and opportunity.available_at == ENTRY:
            price = Decimal(opportunity.price_ticks) / 100
            lots = int((Decimal(1000) / (price * LOT)).to_integral_value(rounding=ROUND_FLOOR))
            opportunity = replace(opportunity, lots=lots)
        opportunities.append(opportunity)
    if case == "adverse":
        package = bundle.package_bundle
        plan = package.plans[0]
        draw, repay = plan.nodes
        payment = replace(repay.event, payload=(0, 0, 500*Q, 1, 1))
        package = replace(package, plans=(replace(plan, nodes=(draw, replace(repay, event=payment))),))
        bundle = replace(bundle, package_bundle=package)
    observation = request.observation_plan
    return replace(request,
        order_bundle=replace(bundle, opportunities=tuple(opportunities), maximum_events=4096),
        carry_bundle=replace(request.carry_bundle, maximum_events=4096),
        observation_plan=FinancialObservationPlanV2(opening_at=observation.opening_at,
            grid_times=observation.grid_times, capture_events=True, maximum_snapshots=5000,
            maximum_cells=40000))


class ForcedFinancingPolicy(WeeklyPolicy):
    """Wait for received debt, hedge actual spot, and release backing first."""

    def __init__(self, facts):
        super().__init__(facts, "financed_carry")
        self.view = dict(scope="FORCED_ENTRY_CONFORMANCE_NO_ALPHA_SIGNAL", entry_at=ENTRY, exit_at=EXIT)

    @staticmethod
    def _known(context, value, keys, key):
        if value is None and any(tuple(row) == key for row in keys.reshape(-1, 2)):
            raise ValueError("received quantity is unrepresentable, not zero")
        return 0 if value is None else value

    def on_order_event(self, context):
        at = context.received_at
        if at not in (ENTRY, EXIT):
            return
        base = self._known(context, context.known_balance_count(0, 1),
            context.observations.known_balance_keys, (0, 1))
        principal = self._known(context, context.known_balance_count(0, 0, 3),
            context.observations.known_balance_keys, (0, 0))
        position = self._known(context, context.known_position_count(0, 0),
            context.observations.known_position_keys, (0, 0))
        lots = base // COUNTS_PER_LOT
        self.decisions.append((at, int(base), int(position), int(principal)))
        if at == ENTRY:
            if principal < 1000*Q:
                return
            if not lots and not position:
                self._send(context, "spot_entry", 0, 1, BUDGET, budget=True)
            if lots + position > 0:
                self._send(context, "hedge_entry", 1, -1, lots + position)
        else:
            surplus = max(0, -position-lots)
            if surplus:
                self._send(context, "hedge_exit", 1, 1, surplus, reduce=True)
            elif lots:
                self._send(context, "spot_exit", 0, -1, lots)
