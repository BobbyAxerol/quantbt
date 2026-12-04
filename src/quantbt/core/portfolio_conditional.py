"""Explicit target sizing at the shared chronological matcher frontier."""
from dataclasses import dataclass
import math
from .event_chronology_contract import ChronologicalOHLCV1
from .close_ingress import CloseIngressOHLCV1
from .owned_protection import OwnedProtectionV2

@dataclass(frozen=True)
class PortfolioTargetV1:
    value: float
    basis: str = 'units'
    limit_offset_pct: float | None = None
    def __post_init__(self):
        if isinstance(self.value,bool) or not isinstance(self.value,(int,float)) or not math.isfinite(self.value):
            raise ValueError('target value must be a finite number')
        if self.basis not in ('units','notional','weight'):raise ValueError('target basis must be units/notional/weight')
        p=self.limit_offset_pct
        if p is not None and (isinstance(p,bool) or not math.isfinite(p) or not 0.<=p<1.):
            raise ValueError('target limit offset must be in [0,1)')
    def to_metadata(self):return dict(schema='portfolio-target-v1',value=float(self.value),basis=self.basis,
        limit_offset_pct=self.limit_offset_pct,
        sizing='first_eligible_actual_price_and_equity',residual='frozen_units_minus_actual_owner_inventory')

@dataclass(frozen=True)
class PortfolioConditionalV1:
    chronology: ChronologicalOHLCV1
    protection: OwnedProtectionV2
    basis: str = 'units'
    strategy_id: str = 'portfolio'
    reentry: str = 'on_target_change'
    limit_offset_pct: float | None = None
    def __post_init__(self):
        if type(self.chronology) not in (ChronologicalOHLCV1,CloseIngressOHLCV1) or type(self.protection) is not OwnedProtectionV2:
            raise TypeError('conditional portfolio requires typed chronology and protection')
        PortfolioTargetV1(0.,self.basis)
        if not self.strategy_id or self.strategy_id=='__account__':raise ValueError('portfolio strategy owner required')
        if self.reentry not in ('on_target_change','every_bar'):raise ValueError('explicit target reentry policy required')
        if not self.protection.adopt_inventory or not self.protection.allow_reversal:
            raise ValueError('portfolio target protection must explicitly adopt inventory and allow reversal')
        p=self.limit_offset_pct
        if p is not None and (isinstance(p,bool) or not math.isfinite(p) or not 0.<=p<1.):
            raise ValueError('limit offset must be finite in [0,1)')
    def to_metadata(self):return dict(schema='portfolio-conditional-v1',basis=self.basis,strategy_id=self.strategy_id,
        reentry=self.reentry,limit_offset_pct=self.limit_offset_pct,observation='bar_close',
        admission='existing_pending_then_target_input_order',effective='next_bar_close_after_funding' if isinstance(self.chronology,CloseIngressOHLCV1) else 'next_bar_open',
        target_supersession='cancel_owned_entry_leaves_keep_protection',
        chronology=self.chronology.to_metadata(),protection=self.protection.to_metadata())

def validate_target_command(command):
    if command.portfolio_target is None:return
    from .orders import OrderAction
    from .schema import OrderType
    if type(command.portfolio_target) is not PortfolioTargetV1:raise TypeError('portfolio_target requires PortfolioTargetV1')
    if (command.action is not OrderAction.PLACE or command.reduce_only or not command.strategy_id
            or command.owned_protection is None or command.parent_order_id
            or command.order_type not in (OrderType.MARKET,OrderType.LIMIT)):
        raise ValueError('target requires a strategy-owned protected MARKET/LIMIT placement')
    if not command.owned_protection.adopt_inventory or not command.owned_protection.allow_reversal:
        raise ValueError('target must explicitly adopt/reverse actual inventory')
    if (command.order_type is OrderType.LIMIT)!=(command.portfolio_target.limit_offset_pct is not None):
        raise ValueError('target LIMIT requires its typed predeclared offset')
