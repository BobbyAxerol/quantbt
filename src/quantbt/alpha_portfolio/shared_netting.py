"""One physical account, one receipt-driven NET cohort per instrument."""
from dataclasses import dataclass

from ..backends._financial_callback import RequestBoundOrders
from ..contracts._shared import ContractError, canonical_json, strict_json
from ..contracts.numeric import checked_count
from ..core.financial_transport import financial_component
from .nav_targets import NettedNavBatchV1
from .netted_intents import NettedAlphaIntentsV1, NettedTargetBatchV1
from .netted_risk_attribution import _audit


@dataclass(frozen=True, slots=True, kw_only=True)
class NettedMarketV1:
    symbol: int
    opening: tuple[tuple[str, int], ...]
    opening_mark_ticks: int
    gross_lot_cap: int
    batches: tuple[NettedTargetBatchV1 | NettedNavBatchV1, ...]

    def __post_init__(self):
        if type(self.symbol) is not int or not 0 <= self.symbol <= 255:
            raise ValueError("expected a native symbol ID")
        if (type(self.batches) is not tuple or type(self.opening) is not tuple
                or any(type(pair) is not tuple or len(pair) != 2 for pair in self.opening)
                or len(dict(self.opening)) != len(self.opening)):
            raise ValueError("bind immutable batches and distinct opening owners")


class SharedNettingV1(RequestBoundOrders):
    """Submit staged IOC deltas in ascending symbol order on one native session."""

    @staticmethod
    def from_orders(*, financial_request, command_owners, opening_owners=(), opening_splits=(),
                    pooled_maintenance=(), reduction_policy="opening_only"):
        """Bind independently owned native orders instead of merging target deltas."""
        from .owned_orders import SharedOrderPlanV1

        return SharedOrderPlanV1(financial_request=financial_request, command_owners=command_owners,
                                 opening_owners=opening_owners, opening_splits=opening_splits,
                                 pooled_maintenance=pooled_maintenance, reduction_policy=reduction_policy)

    def __init__(self, *, financial_request, markets, first_order_id=200_000):
        component = financial_component(financial_request)
        orders = component.order_bundle
        if (len(component.accounts) != 1 or component.retention != "audit" or orders is None
                or orders.scheduled_commands or component.operations):
            raise ValueError("shared netting needs one audited account without other order or fill producers")
        markets = tuple(markets)
        if not markets or any(type(row) is not NettedMarketV1 for row in markets):
            raise TypeError("declare the complete NettedMarketV1 roster")
        symbols = {market.symbol for market in markets}
        if (len(symbols) != len(markets) or symbols != {row.symbol for row in orders.instruments}
                or {row.instrument for row in orders.instruments} != set(range(len(component.instruments)))):
            raise ValueError("bind each physical symbol and instrument exactly once")
        if checked_count(first_order_id) < 0:
            raise ValueError("first order ID must be nonnegative")
        self._request = financial_request
        self._bind_request(financial_request)
        self._books = {}
        cursor = checked_count(first_order_id)
        for row in sorted(markets, key=lambda item: item.symbol):
            child = NettedAlphaIntentsV1(
                financial_request=financial_request, account=component.accounts[0], symbol=row.symbol,
                opening=dict(row.opening), opening_mark_ticks=row.opening_mark_ticks,
                gross_lot_cap=row.gross_lot_cap, batches=row.batches, first_order_id=cursor,
            )
            if any(max(order, command) >= first_order_id for order, (command, _) in child._maintenance.items()):
                raise ValueError("reserve maintenance IDs below the shared order range")
            self._books[row.symbol] = child
            # Each batch can reduce once and open once. No runtime allocation race.
            cursor = checked_count(cursor + 2 * len(row.batches))

    def needs_received_nav(self, at):
        return any(child.needs_received_nav(at) for child in self._books.values())

    def on_order_event(self, context):
        for child in self._books.values():
            child.on_order_event(context)

    @property
    def accounts(self):
        return {symbol: child.accounts for symbol, child in self._books.items()}

    @property
    def sizing_receipts(self):
        return {symbol: child.sizing_receipts for symbol, child in self._books.items()}

    @property
    def fill_allocations(self):
        return {symbol: child.fill_allocations for symbol, child in self._books.items()}

    @property
    def internal_transfers(self):
        return {symbol: child.internal_transfers for symbol, child in self._books.items()}

    @property
    def outstanding_target_times(self):
        return {symbol: child.outstanding_target_times for symbol, child in self._books.items()}

    def financial_attribution(self, result):
        """Validate all books against the same native audit and dispatch clock."""
        audit = _audit(result, self._request)
        return {symbol: child._reconcile(result, audit) for symbol, child in self._books.items()}

    def snapshot_state(self):
        return canonical_json([(symbol, child.snapshot_state().decode("ascii"))
                               for symbol, child in self._books.items()]).encode("ascii")

    def restore_state(self, packet):
        from copy import copy

        rows = strict_json(packet.decode("ascii"))
        if [key for key, _ in rows] != list(self._books):
            raise ContractError("NETTING_CHECKPOINT_MISMATCH", "symbols", "different shared market roster")
        restored = {}
        for symbol, state in rows:
            child = copy(self._books[symbol])
            child.restore_state(state.encode("ascii"))
            restored[symbol] = child
        self._books = restored
