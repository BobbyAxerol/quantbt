"""W03 explicit custody partitions and transfer-dependent generic policy."""
from dataclasses import replace

from quantbt.core.carry import CarryBundle
from quantbt.core.order_execution import OrderExecutionFee
from quantbt.core.package_execution import PackagePlan, PackageTrade

from .support import carry, command, opportunity, price, request, spot


def prefunded(*, funded=True, transfer=False, as_of=50, retention="audit"):
    fee = () if transfer else (OrderExecutionFee(currency=0, basis="quote_notional",
                                               rate="0.01", minimum_count=0),)
    buy = command(0, 0, 1, 200, price=100, account=0)
    sell = command(1, 1, -1, 200, price=102, account=1)
    plans = (PackagePlan(package_id=1, profile_revision=1, account=0,
        starts_at=2, deadline_at=49, policy="concurrent", nodes=(PackageTrade(node_id=1, command=buy),)),)
    if not transfer:
        plans += (PackagePlan(package_id=2, profile_revision=1, account=1,
            starts_at=2, deadline_at=49, policy="concurrent", nodes=(PackageTrade(node_id=1, command=sell),)),)
    opening = ((0, 0, (100_000, 0, 0, 0, 0, 0, 0)),)
    if funded and not transfer:
        opening += ((1, 1, (200, 0, 0, 0, 0, 0, 0)),)
    events = () if not transfer else (
        carry(2001, "transfer_request", (0, 1, 1, 200), 10),
        carry(2002, "transfer_credit", (2001, 100), 20),
        carry(2003, "transfer_credit", (2001, 100), 30),
    )
    value = request(plans, (spot(0, 1, 0, fees=fee), spot(1, 1, 0, fees=fee)),
        (opportunity(0, 0, 1, 5, 100, 200),
         opportunity(1, 1, -1, 40 if transfer else 6, 102, 200)), currencies=2,
        accounts=(0, 1), opening_balances=opening, fx=(price(1), price(100)),
        as_of=as_of, retention=retention, carry_bundle=CarryBundle(events))
    return replace(value, order_bundle=replace(value.order_bundle,
        decision_times=(15, 25, 35, 45) if transfer else ()))


class TransferPolicy:
    """No synthetic balance: only the received account1 BASE availability."""
    def __init__(self):
        self.sent = False
        self.submitted_at = None
        self.decisions = []

    def on_order_event(self, context):
        available = context.known_balance_count(1, 1)
        self.decisions.append((context.received_at, available))
        if not self.sent and available is not None and available >= 200:
            context.submit(command(1, 1, -1, 200, price=102, account=1))
            self.sent = True
            self.submitted_at = context.received_at
