"""Typed strategy-owned protection and deterministic nonfinancial lowering."""
from dataclasses import dataclass
import hashlib
import json
from .fill_group_policy import ActualFillGroupV1


@dataclass(frozen=True)
class OwnedProtectionV2:
    take_profit_pct: float | None = None
    stop_loss_pct: float | None = None
    adopt_inventory: bool = False
    allow_reversal: bool = False
    refill_after_partial_tp: bool = False

    def __post_init__(self):
        validated=ActualFillGroupV1(self.take_profit_pct,self.stop_loss_pct)
        object.__setattr__(self,'take_profit_pct',validated.take_profit_pct)
        object.__setattr__(self,'stop_loss_pct',validated.stop_loss_pct)
        if any(type(v) is not bool for v in (self.adopt_inventory,self.allow_reversal,self.refill_after_partial_tp)):
            raise TypeError('owned protection adoption/reversal flags must be bool')

    def to_metadata(self):
        return dict(schema='owned-protection-v2',take_profit_pct=self.take_profit_pct,
            stop_loss_pct=self.stop_loss_pct,adopt_inventory=self.adopt_inventory,
            allow_reversal=self.allow_reversal,inventory='strategy_symbol_netted',
            refill_after_partial_tp=self.refill_after_partial_tp,
            basis='actual_owner_entry_vwap',partial_exit='resize_and_keep_protection',
            exit_side='opposite_actual_owner_inventory',
            flat='cancel_pending_owned_cycle',policy_change='explicit_amend')

    @classmethod
    def from_metadata(cls,value):
        if isinstance(value,cls):return value
        if not isinstance(value,dict):raise TypeError('owned protection requires versioned metadata')
        policy=cls(value.get('take_profit_pct'),value.get('stop_loss_pct'),
            value.get('adopt_inventory',False),value.get('allow_reversal',False),
            value.get('refill_after_partial_tp',False))
        if value!=policy.to_metadata():raise ValueError('unsupported owned protection metadata')
        return policy


def validate_owned_command(command):
    from .orders import OrderAction,OrderActivationPolicy
    from .schema import OrderType,TimeInForce
    policy=command.owned_protection
    if policy is None:return
    if not isinstance(policy,OwnedProtectionV2):raise TypeError('owned_protection requires OwnedProtectionV2')
    if command.actual_fill_group is not None:raise ValueError('owned and exclusive-symbol protection cannot be combined')
    if not command.symbol or not command.strategy_id or not command.group_id or not isinstance(command.group_id,str):
        raise ValueError('owned protection requires strategy_id and group_id')
    if command.action is OrderAction.AMEND:
        if command.qty is not None or command.price is not None or command.trigger_price is not None:
            raise ValueError('owned policy amendment is separate from manual quantity/price edits')
        return
    if command.action not in (OrderAction.PLACE,OrderAction.REPLACE):
        raise ValueError('owned protection requires entry or explicit policy amendment')
    if not command.order_id:raise ValueError('owned protection requires a stable unique order_id')
    if command.reduce_only:
        if (command.order_type not in (OrderType.LIMIT,OrderType.STOP_MARKET)
                or command.tif is not TimeInForce.GTC
                or command.activation_policy is not OrderActivationPolicy.ON_PARENT_FIRST_FILL
                or not command.parent_order_id or not command.close_group_on_flat_fill):
            raise ValueError('owned protective orders require a parent-first GTC reducing bracket')


def protection_ids(command):
    body=json.dumps((command.strategy_id,command.symbol,command.group_id,command.order_id),ensure_ascii=True).encode()
    stem='owned-v2-'+hashlib.sha256(body).hexdigest()[:24]
    return stem+'-tp',stem+'-sl',stem+'-oco'


def expand_owned_brackets(commands):
    """Predeclare guarded placeholders; execution prices/quantities come later.

    Each possible entry has parent-first protection. A refused first entry
    cannot disable the protection of a later accepted entry in the same cycle.
    Reapplying the lowering keeps the existing exact command objects.
    """
    from .orders import OrderCommand,OrderAction,OrderActivationPolicy
    from .schema import OrderSide,OrderType,TimeInForce
    commands=tuple(commands)
    if not any(getattr(c,'owned_protection',None) is not None for c in commands):return commands
    if any(not isinstance(c,OrderCommand) for c in commands):raise TypeError('owned brackets require OrderCommand objects')
    existing={c.order_id:c for c in commands if c.order_id};positions={id(c):i for i,c in enumerate(commands)};out=[]
    for c in commands:
        out.append(c)
        policy=c.owned_protection
        if policy is None or c.reduce_only or c.action not in (OrderAction.PLACE,OrderAction.REPLACE):continue
        tp,sl,oco=protection_ids(c)
        for role,pct,identifier,kind in [('tp',policy.take_profit_pct,tp,OrderType.LIMIT),
                                       ('sl',policy.stop_loss_pct,sl,OrderType.STOP_MARKET)]:
            if identifier in existing:
                child=existing[identifier]
                if (child.parent_order_id!=c.order_id or child.strategy_id!=c.strategy_id
                        or child.owned_protection!=policy or not child.reduce_only
                        or child.order_type is not kind or child.group_id!=c.group_id):
                    raise ValueError('derived owned protection ID conflicts with another command')
                if positions[id(child)]<positions[id(c)] or child.timestamp!=c.timestamp:
                    raise ValueError('owned derived bracket must follow its entry at the same boundary')
                continue
            child=OrderCommand(timestamp=c.timestamp,symbol=c.symbol,
                side=OrderSide.SELL if c.side.sign>0 else OrderSide.BUY,order_type=kind,
                qty=c.qty,price=1. if role=='tp' else None,trigger_price=1. if role=='sl' else None,
                tif=TimeInForce.GTC,reduce_only=True,order_id=identifier,parent_order_id=c.order_id,
                activation_policy=OrderActivationPolicy.ON_PARENT_FIRST_FILL,group_id=c.group_id,
                oco_group_id=oco,strategy_id=c.strategy_id,owned_protection=policy,
                close_group_on_flat_fill=True,tag='owned-protection:'+role,
                metadata={**c.metadata,'owned_protection_role':role,'derived_from_order_id':c.order_id,
                          'portfolio_target_derived_placeholder':c.portfolio_target is not None,
                          'quantity_price_authority':'actual_owner_fill_before_matching',
                          'activation_authority':('explicit_actual_inventory_adoption' if policy.adopt_inventory
                                                  else 'actual_parent_first_fill')})
            existing[identifier]=child;out.append(child)
    return tuple(out)
