"""Qualified OKX portfolio margin conversions on the native carry clock."""

from .carry import CarryEvent
from .order_execution import _I64_MAX, _I64_MIN, _U16_MAX, _U32_MAX, _integer

OKX_FORCED_REPAY_CAPABILITY = "financial_okx_forced_repay_v1"
OKX_FORCED_REPAY_UPL_CAPABILITY = "financial_okx_forced_repay_upl_v1"


def okx_forced_repayment(
    *, event_id: int, source_id: int, source_sequence: int, at: int, account: int,
    debt: tuple[int, int], bridge: tuple[int, int], collateral_sale: tuple[int, int] | None = None,
    include_unrealized_loss: bool = False,
) -> CarryEvent:
    """Bind exact currency/count conversion authority to a repayment decision.

    The loan terms supply the interest-free limit. The bridge may be spent
    directly or bought from one named collateral asset. Both conversion
    legs, if present, use the declared native counts at this event.
    """
    for name, value in (("event_id", event_id), ("source_id", source_id)):
        _integer(value, name, 1, _I64_MAX)
    _integer(source_sequence, "source_sequence", 0, _I64_MAX)
    _integer(at, "at", _I64_MIN, _I64_MAX)
    _integer(account, "account", 0, _U32_MAX)
    assets = (debt, bridge) if collateral_sale is None else (debt, bridge, collateral_sale)
    for amount in assets:
        if type(amount) is not tuple or len(amount) != 2:
            raise ValueError("OKX forced repayment requires (currency, native count)")
        _integer(amount[0], "currency", 0, _U16_MAX)
        _integer(amount[1], "count", 1, _I64_MAX)
    if len({amount[0] for amount in assets}) != len(assets):
        raise ValueError("OKX forced repayment requires distinct currencies")
    collateral = (-1, 0) if collateral_sale is None else collateral_sale
    if type(include_unrealized_loss) is not bool:
        raise TypeError("OKX unrealized-loss repayment requires an explicit boolean")
    kind = "okx_forced_repay_upl_v1" if include_unrealized_loss else "okx_forced_repay_v1"
    return CarryEvent(event_id, kind, (account, *debt, *bridge, *collateral),
                      at, at, source_id, source_sequence, received_at=at)
