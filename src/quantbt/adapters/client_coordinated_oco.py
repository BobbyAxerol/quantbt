"""A client cancellation policy for two independently admitted native orders."""
from ..contracts._shared import canonical_json, content_digest, strict_json
from ..core.order_execution import OrderExecutionCommand


_FILL_REPORT = 3  # Native order report kind Filled.


class ClientCoordinatedOcoV1:
    """Request sibling cancellation on the first received nonzero fill.

    Both orders are placed separately through the native owner. A partial
    fill can choose the winner. Native matching and accounting keep every
    admissible fill while cancellation is in flight. A cancellation request
    carries no guarantee about the sibling's final size or reserves.
    """

    caller_schema = "quantbt.client-coordinated-oco.v1"

    def __init__(self, cancellations: tuple[OrderExecutionCommand, OrderExecutionCommand]):
        if (type(cancellations) is not tuple or len(cancellations) != 2
                or any(type(cancel) is not OrderExecutionCommand or cancel.action != "cancel"
                       for cancel in cancellations)):
            raise ValueError("client OCO requires two exact cancellation commands")
        left, right = cancellations
        if left.order_id == right.order_id or left.command_id == right.command_id:
            raise ValueError("client OCO cancellation and target IDs must be distinct within the pair")
        self._plan = content_digest(cancellations)
        self._sibling = {left.order_id: right, right.order_id: left}
        self._winner_order_id: int | None = None

    @property
    def winner_order_id(self) -> int | None:
        """First filled order visible at the callback, in native delivery order."""
        return self._winner_order_id

    def on_order_event(self, context) -> tuple[OrderExecutionCommand, ...]:
        if self._winner_order_id is not None:
            return ()
        view = context.observations
        rows = zip(view.received_report_ids.reshape(-1, 6)[:, 1],
                   view.received_report_ids_valid.reshape(-1, 6)[:, 1],
                   view.received_report_codes.reshape(-1, 2)[:, 0],
                   view.received_report_fill_delta_lots, strict=True)
        for order, bound, kind, lots in rows:
            if bound and kind == _FILL_REPORT and lots > 0 and int(order) in self._sibling:
                self._winner_order_id = int(order)
                return (self._sibling[self._winner_order_id],)
        return ()

    def checkpoint(self) -> bytes:
        return canonical_json({"plan": self._plan, "winner_order_id": self._winner_order_id}).encode()

    @classmethod
    def restore(cls, cancellations, payload):
        if type(payload) is not bytes or len(payload) > 256:
            raise ValueError("client OCO checkpoint requires bounded bytes")
        owner = cls(cancellations)
        state = strict_json(payload.decode())
        if type(state) is not dict or set(state) != {"plan", "winner_order_id"} or state["plan"] != owner._plan:
            raise ValueError("client OCO checkpoint plan mismatch")
        winner = state["winner_order_id"]
        if winner is not None and (type(winner) is not int or winner not in owner._sibling):
            raise ValueError("client OCO checkpoint winner is outside the pair")
        owner._winner_order_id = winner
        if owner.checkpoint() != payload:
            raise ValueError("client OCO checkpoint requires canonical encoding")
        return owner
