"""Versioned actual-fill protection inputs; execution remains in the V4 owner."""
from dataclasses import dataclass
import math
from numbers import Real


@dataclass(frozen=True)
class ActualFillGroupV1:
    """Exclusive-symbol, full-fill cycle with percentage protection."""

    take_profit_pct: float | None = None
    stop_loss_pct: float | None = None

    def __post_init__(self):
        if self.take_profit_pct is None and self.stop_loss_pct is None:
            raise ValueError('ActualFillGroupV1 requires percentage protection')
        for name in ('take_profit_pct','stop_loss_pct'):
            value=getattr(self,name)
            if value is not None and (isinstance(value, bool) or not isinstance(value,Real)
                    or not math.isfinite(value) or not 0 < value < 1):
                raise ValueError('ActualFillGroupV1 percentages must be finite and between zero and one')
            if value is not None:
                object.__setattr__(self,name,float(value))

    def to_metadata(self):
        return dict(schema='actual-fill-group-v1',take_profit_pct=self.take_profit_pct,
                    stop_loss_pct=self.stop_loss_pct,inventory='exclusive_symbol',
                    basis='actual_entry_fill_vwap',capacity='full_eligible_quantity')

    @classmethod
    def from_metadata(cls,value):
        if isinstance(value,cls):
            return value
        if not isinstance(value,dict):
            raise TypeError('actual_fill_group metadata requires a versioned mapping')
        policy=cls(value.get('take_profit_pct'),value.get('stop_loss_pct'))
        if value!=policy.to_metadata():
            raise ValueError('unsupported actual_fill_group metadata contract')
        return policy


def validate_actual_fill_command(command):
    from .orders import OrderAction
    from .schema import OrderType, TimeInForce
    policy=command.actual_fill_group
    if policy is None:
        return
    if not isinstance(policy,ActualFillGroupV1):
        raise TypeError('actual_fill_group requires ActualFillGroupV1')
    if (command.action is not OrderAction.PLACE or not command.group_id
            or not isinstance(command.group_id,str) or not command.group_id.strip()
            or command.qty is None or not math.isfinite(command.qty)):
        raise ValueError('actual_fill_group requires finite PLACE quantity and group_id')
    if command.reduce_only:
        percentage=(policy.take_profit_pct if command.order_type is OrderType.LIMIT
                    else policy.stop_loss_pct if command.order_type is OrderType.STOP_MARKET else None)
        if not command.close_group_on_flat_fill or percentage is None or command.tif is not TimeInForce.GTC:
            raise ValueError('actual_fill_group exit requires GTC LIMIT/STOP_MARKET percentage and group closure')
    elif command.order_type not in (OrderType.MARKET,OrderType.LIMIT):
        raise ValueError('actual_fill_group entries require MARKET or LIMIT')


def validate_actual_fill_batch(commands):
    """A complete predeclared ladder is the only v1 admission shape."""
    from .orders import OrderActivationPolicy
    from .schema import OrderType
    groups={}
    for command in commands:
        if command.actual_fill_group is not None:
            groups.setdefault((command.symbol,command.group_id),[]).append(command)
    for key,rows in groups.items():
        base=rows[0]
        if (base.reduce_only or base.order_type is not OrderType.MARKET or not base.order_id
                or base.activation_policy is not OrderActivationPolicy.IMMEDIATE):
            raise ValueError('actual_fill_group batch requires its market base first')
        exits=[c for c in rows if c.reduce_only]
        kinds={c.order_type for c in exits}
        policy=base.actual_fill_group
        expected=({OrderType.LIMIT} if policy.take_profit_pct is not None else set())
        expected|=({OrderType.STOP_MARKET} if policy.stop_loss_pct is not None else set())
        oco={c.oco_group_id for c in exits}
        if len(exits)!=len(expected) or kinds!=expected or len(oco)!=1 or not next(iter(oco)):
            raise ValueError('actual_fill_group batch requires exactly its declared OCO protection')
        for c in rows:
            if (c.actual_fill_group!=policy or c.timestamp!=base.timestamp
                    or c.side.sign!=(-base.side.sign if c.reduce_only else base.side.sign)
                    or (c is not base and (c.parent_order_id!=base.order_id
                        or c.activation_policy is not OrderActivationPolicy.ON_PARENT_FIRST_FILL
                        or (not c.reduce_only and c.order_type is not OrderType.LIMIT)))):
                raise ValueError('actual_fill_group batch requires one policy, boundary, side and actual base parent')
        if any(c.oco_group_id in oco and (c.symbol,c.group_id)!=key for c in commands):
            raise ValueError('actual_fill_group OCO identity must be exclusive')
