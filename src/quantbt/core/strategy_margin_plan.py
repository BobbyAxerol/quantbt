"""Frozen capital partitions for explicit strategy-account margin comparisons."""
from dataclasses import dataclass, field
import hashlib
import json
import math

from .liquidation_closeout import LiquidationCloseoutV1
from .capacity_closeout import LiquidationCloseoutV2


@dataclass(frozen=True, slots=True, kw_only=True)
class StrategyCapitalV1:
    strategy_id: str
    initial_capital: float

    def __post_init__(self):
        if (type(self.strategy_id) is not str or not self.strategy_id.strip()
                or len(self.strategy_id) > 256
                or self.strategy_id != self.strategy_id.strip() or self.strategy_id == '__account__'):
            raise ValueError('explicit nonreserved strategy identity required')
        try:
            value = float(self.initial_capital)
        except (ValueError, TypeError, OverflowError) as error:
            raise ValueError('positive finite strategy capital required') from error
        if type(self.initial_capital) not in (int, float) or not math.isfinite(value) or value <= 0.:
            raise ValueError('positive finite strategy capital required')
        object.__setattr__(self, 'initial_capital', value)


@dataclass(frozen=True, slots=True, kw_only=True)
class StrategyMarginPlanV1:
    allocations: tuple[StrategyCapitalV1, ...]
    mode: str = 'both'
    liquidation: LiquidationCloseoutV1 | LiquidationCloseoutV2 = field(default_factory=LiquidationCloseoutV1)

    def __post_init__(self):
        if (type(self.allocations) is not tuple or not 1 <= len(self.allocations) <= 64
                or any(type(row) is not StrategyCapitalV1 for row in self.allocations)):
            raise ValueError('one to64 immutable typed strategy capital allocations required')
        for row in self.allocations:
            row.__post_init__()
        if len(set(self.strategy_ids)) != len(self.allocations):
            raise ValueError('strategy capital identities must be unique')
        if type(self.mode) is not str or self.mode not in ('isolated', 'cross', 'both'):
            raise ValueError('strategy margin mode must be isolated, cross or both')
        if type(self.liquidation) not in (LiquidationCloseoutV1, LiquidationCloseoutV2):
            raise TypeError('typed actual liquidation execution required')
        self.liquidation.__post_init__()
        if not math.isfinite(self.total_capital):
            raise ValueError('finite total strategy capital required')

    @property
    def strategy_ids(self):
        return tuple(row.strategy_id for row in self.allocations)

    @property
    def total_capital(self):
        try:
            return math.fsum(row.initial_capital for row in self.allocations)
        except OverflowError as error:
            raise ValueError('finite total strategy capital required') from error

    @property
    def physical_account_runs(self):
        return (len(self.allocations) if self.mode in ('isolated', 'both') else 0) + int(self.mode in ('cross', 'both'))

    def to_metadata(self):
        self.__post_init__()
        return dict(schema='quantbt.strategy-margin-plan.v1', mode=self.mode,
                    allocations=[dict(strategy_id=r.strategy_id, initial_capital=r.initial_capital) for r in self.allocations],
                    total_capital=self.total_capital, physical_account_runs=self.physical_account_runs,
                    liquidation=self.liquidation.to_metadata(),
                    isolated='one_physical_account_per_strategy_gross_cross_within_strategy',
                    cross='one_physical_pooled_account_netting_actual_owner_allocations',
                    financing='linear_perpetual_margin_no_implicit_spot_loan_principal',
                    comparison='independent_requested_models_common_inputs_not_reporting_replay')

    @property
    def identity(self):
        return hashlib.sha256(json.dumps(self.to_metadata(), sort_keys=True, separators=(',', ':')).encode()).hexdigest()
