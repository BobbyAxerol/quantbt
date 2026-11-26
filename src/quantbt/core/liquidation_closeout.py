"""Explicit modeled liquidation execution on the existing linear account owner."""
from dataclasses import dataclass
import hashlib
import json
import math


@dataclass(frozen=True, slots=True, kw_only=True)
class LiquidationCloseoutV1:
    additional_fee_rate: float = 0.
    after_liquidation: str = 'halt_account_preserve_residual_v1'
    insolvency: str = 'separate_limited_liability_writeoff_v1'

    def __post_init__(self):
        if (type(self.additional_fee_rate) not in (int, float)
                or not 0. <= self.additional_fee_rate < 1.
                or not math.isfinite(self.additional_fee_rate)):
            raise ValueError('finite additional liquidation fee rate in [0,1) required')
        if (self.after_liquidation != 'halt_account_preserve_residual_v1'
                or self.insolvency != 'separate_limited_liability_writeoff_v1'):
            raise ValueError('unsupported closeout halt/insolvency contract')
        object.__setattr__(self, 'additional_fee_rate', float(self.additional_fee_rate))

    def to_metadata(self):
        self.__post_init__()
        return dict(schema='quantbt.liquidation-closeout.v1',
                    additional_fee_rate=self.additional_fee_rate,
                    after_liquidation=self.after_liquidation, insolvency=self.insolvency,
                    execution='actual_forced_full_quantity_at_current_declared_point',
                    fees='configured_one_way_execution_fee_plus_declared_liquidation_fee',
                    market_model='linear_perpetual_candle_not_observed_venue_liquidation')

    @property
    def identity(self):
        return hashlib.sha256(json.dumps(self.to_metadata(), sort_keys=True,
                                         separators=(',', ':')).encode()).hexdigest()


def require_closeout_support(policy, *, chronology, native_backend):
    if policy is None:
        return
    if type(policy) is not LiquidationCloseoutV1:
        raise TypeError('exact LiquidationCloseoutV1 required')
    policy.__post_init__()
    from .event_chronology_contract import ChronologicalOHLCV1
    from .close_ingress import CloseIngressOHLCV1
    if type(chronology) not in (ChronologicalOHLCV1, CloseIngressOHLCV1):
        raise NotImplementedError('executed liquidation requires explicit V4/V5 chronology')
    if native_backend != 'python':
        error = NotImplementedError('executed liquidation requires explicit Python; native capability not qualified')
        error.quantbt_preflight_refusal_v1 = dict(native_owner_started=False,
                                                contract='liquidation_closeout_v1')
        raise error
    if chronology.fill_capacity is not None:
        raise NotImplementedError('executed partial-liquidity liquidation needs its own continuing obligation authority')
