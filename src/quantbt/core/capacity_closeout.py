"""Explicit continuing liquidation policy; this module never executes an account."""
from dataclasses import dataclass
import hashlib
import json
import math

REJECT_LATCHED_LIQUIDATION_V2 = 14


@dataclass(frozen=True, slots=True, kw_only=True)
class LiquidationCloseoutV2:
    additional_fee_rate: float = 0.
    after_liquidation: str = 'halt_after_actual_flat_inventory_v2'
    insolvency: str = 'separate_limited_liability_writeoff_v1'
    horizon: str = 'retain_unfilled_inventory_and_obligations_v2'

    def __post_init__(self):
        if (type(self.additional_fee_rate) not in (int, float)
                or not math.isfinite(self.additional_fee_rate)
                or not 0. <= self.additional_fee_rate < 1.):
            raise ValueError('finite additional liquidation fee rate in [0,1) required')
        if (self.after_liquidation != 'halt_after_actual_flat_inventory_v2'
                or self.insolvency != 'separate_limited_liability_writeoff_v1'
                or self.horizon != 'retain_unfilled_inventory_and_obligations_v2'):
            raise ValueError('unsupported continuing liquidation completion contract')
        object.__setattr__(self, 'additional_fee_rate', float(self.additional_fee_rate))

    def to_metadata(self):
        self.__post_init__()
        return dict(schema='quantbt.liquidation-closeout.v2',
                    additional_fee_rate=self.additional_fee_rate,
                    after_liquidation=self.after_liquidation, insolvency=self.insolvency,
                    horizon=self.horizon, execution='latched_capacity_bounded_actual_reductions_v2',
                    capacity='shared_remaining_predeclared_bar_symbol_capacity',
                    capacity_scope='ONE_PHYSICAL_ACCOUNT_NOT_SHARED_BETWEEN_INDEPENDENT_RUNS',
                    ordering='symbol_then_existing_owner_insertion_order',
                    pending='actual_positions_marks_funding_and_negative_equity_continue',
                    fees='committed_quantity_ordinary_plus_declared_liquidation_fee',
                    writeoff='once_after_actual_flat_inventory',
                    market_model='linear_perpetual_candle_not_observed_venue_liquidation')

    @property
    def identity(self):
        return hashlib.sha256(json.dumps(self.to_metadata(), sort_keys=True,
                                         separators=(',', ':')).encode()).hexdigest()


def is_capacity_closeout(policy):
    return type(policy) is LiquidationCloseoutV2
