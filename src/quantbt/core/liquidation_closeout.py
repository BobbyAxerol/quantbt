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
    from .capacity_closeout import LiquidationCloseoutV2
    if type(policy) not in (LiquidationCloseoutV1, LiquidationCloseoutV2):
        raise TypeError('exact LiquidationCloseoutV1 or V2 required')
    policy.__post_init__()
    from .event_chronology_contract import ChronologicalOHLCV1
    from .close_ingress import CloseIngressOHLCV1
    if type(chronology) not in (ChronologicalOHLCV1, CloseIngressOHLCV1):
        raise NotImplementedError('executed liquidation requires explicit V4/V5 chronology')
    if native_backend not in ('python','rust'):
        error = NotImplementedError('executed liquidation requires explicit Python or descriptor-qualified Rust')
        error.quantbt_preflight_refusal_v1 = dict(native_owner_started=False,
                                                contract='liquidation_closeout_v1')
        raise error
    if type(policy) is LiquidationCloseoutV1 and chronology.fill_capacity is not None:
        raise NotImplementedError('executed partial-liquidity liquidation needs its own continuing obligation authority')
    if type(policy) is LiquidationCloseoutV2 and chronology.fill_capacity is None:
        raise NotImplementedError('continuing liquidation requires explicit predeclared shared capacity')


def require_endpoint_closeout_support(policy, *, mode, backend, native_backend,
                                      chronology, portfolio_execution=None,
                                      report_level=None, audit_sink=None):
    """Select existing owners; ordinary close-target allocation stays separate."""
    if policy is None:return
    from .capacity_closeout import is_capacity_closeout
    if is_capacity_closeout(policy) and mode != 'orders':
        raise NotImplementedError('continuing liquidation currently requires static chronological orders; callback/portfolio frontier qualification is pending')
    if is_capacity_closeout(policy) and (report_level != 'audit' or audit_sink != 'memory'):
        raise NotImplementedError('continuing liquidation requires complete in-memory audit retention')
    if backend!='native_event':
        raise NotImplementedError('executed liquidation requires the shared chronological native_event owner')
    if mode=='portfolio':
        from .portfolio_conditional import PortfolioConditionalV1
        if type(portfolio_execution) is not PortfolioConditionalV1:
            raise NotImplementedError('portfolio closeout requires explicit PortfolioConditionalV1 execution')
        chronology=portfolio_execution.chronology
    elif mode not in ('orders','native_event_strategy'):
        raise NotImplementedError('executed liquidation requires chronological orders, strategy or conditional portfolio')
    require_closeout_support(policy,chronology=chronology,native_backend=native_backend)
