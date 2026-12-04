"""Explicit research recipes; none of these authorize an allocation or order."""
from dataclasses import asdict, dataclass

from quantbt.mode5.diagnostics.identity import digest

from .contracts import RunKey, integer, number, text
from .errors import EvidenceError, ResourceLimit


@dataclass(frozen=True)
class APFRecipe:
    evaluation_start_ns: int
    evaluation_end_ns: int
    recipe_id: str
    min_pair: int = 16
    rolling_window: int = 32
    lags: tuple[int, ...] = (-2, -1, 0, 1, 2)
    tail_mass: float = .10
    min_tail_mass: float = 4.
    block_size: int = 8
    min_blocks: int = 16
    draws: int = 1024
    seed: int = 731
    confidence: float = .95
    shrinkage: float = .10
    mi_bins: tuple[float, ...] = ()
    max_discrete_states: int = 16
    factor_runs: tuple[RunKey, ...] = ()
    allocator: str = "inverse_vol"
    max_weight: float = 1.

    def __post_init__(self):
        text(self.recipe_id)
        integer(self.evaluation_start_ns)
        integer(self.evaluation_end_ns)
        if self.evaluation_start_ns >= self.evaluation_end_ns:
            raise EvidenceError("ordered explicit evaluation interval required")
        for name in ("min_pair", "rolling_window", "block_size", "min_blocks", "draws", "max_discrete_states"):
            integer(getattr(self, name), name, minimum=2)
        integer(self.seed, "seed", minimum=0)
        if self.draws > 16384 or self.rolling_window > 4096 or self.max_discrete_states > 64:
            raise ResourceLimit("bounded statistical work required")
        if type(self.lags) is not tuple or not self.lags or len(set(self.lags)) != len(self.lags) or len(self.lags) > 9:
            raise EvidenceError("bounded distinct immutable lag ladder required")
        for lag in self.lags:
            integer(lag, "lag")
            if abs(lag) > 32:
                raise ResourceLimit("lag exceeds research budget")
        for name in ("tail_mass", "min_tail_mass", "confidence", "shrinkage", "max_weight"):
            number(getattr(self, name), name)
        if not 0 < self.tail_mass <= 1 or self.min_tail_mass <= 0 or not 0 < self.confidence < 1:
            raise EvidenceError("valid tail/support/confidence required")
        if not 0 <= self.shrinkage <= 1 or not 0 < self.max_weight <= 1:
            raise EvidenceError("bounded covariance shrinkage and weight cap required")
        if type(self.mi_bins) is not tuple or len(self.mi_bins) > 33:
            raise EvidenceError("explicit finite fixed MI bins required")
        for edge in self.mi_bins:
            number(edge, "MI edge")
        if self.mi_bins and (len(self.mi_bins) < 3 or any(a >= b for a,b in zip(self.mi_bins,self.mi_bins[1:]))):
            raise EvidenceError("strictly increasing fixed MI edges required")
        if type(self.factor_runs) is not tuple or any(not isinstance(k, RunKey) for k in self.factor_runs):
            raise EvidenceError("immutable exact factor RunKeys required")
        if len(set(self.factor_runs)) != len(self.factor_runs) or len(self.factor_runs) > 8:
            raise EvidenceError("bounded distinct factor roster required")
        if self.allocator not in {"equal_weight", "inverse_vol"}:
            raise EvidenceError("explicit qualified research allocator required")

    @property
    def identity(self):
        return digest(asdict(self))


@dataclass(frozen=True)
class APFMandate:
    candidate_role: str
    funding_rule: str
    initial_capital: float
    sizes: tuple[float, ...]
    cash_return_per_period: float
    allocator_cost_per_period: float
    materiality: float
    dd_noninferiority: float
    es_noninferiority: float
    reserve_floor: float = 0.
    candidate_cap: float = 1.
    replacement: RunKey | None = None

    def __post_init__(self):
        if self.candidate_role not in {"diversifier", "return_enhancer", "hedge", "replacement", "capacity"}:
            raise EvidenceError("explicit candidate role required")
        if self.funding_rule not in {"proportional", "cash", "specific_sleeve", "new_capital"}:
            raise EvidenceError("explicit funding policy required")
        for name,value in asdict(self).items():
            if name not in {"candidate_role", "funding_rule", "replacement", "sizes"}:
                number(value, name)
        if self.initial_capital <= 0 or self.cash_return_per_period <= -1 or self.allocator_cost_per_period < 0:
            raise EvidenceError("positive capital and valid explicit cash/cost assumptions required")
        if any(getattr(self,n) < 0 for n in ("materiality", "dd_noninferiority", "es_noninferiority")):
            raise EvidenceError("nonnegative registered materiality/margins required")
        if not 0 <= self.reserve_floor <= 1 or not 0 < self.candidate_cap <= 1:
            raise EvidenceError("valid reserve/candidate bounds required")
        if type(self.sizes) is not tuple or not self.sizes or len(self.sizes) > 9 or len(set(self.sizes)) != len(self.sizes):
            raise EvidenceError("bounded immutable allocation grid required")
        for size in self.sizes:
            if not 0 <= number(size, "size") < 1:
                raise EvidenceError("allocation sizes must be fractions in [0,1)")
        if self.funding_rule == "specific_sleeve" and not isinstance(self.replacement, RunKey):
            raise EvidenceError("specific replacement needs an exact incumbent, not hindsight worst sleeve")
        if self.funding_rule != "specific_sleeve" and self.replacement is not None:
            raise EvidenceError("replacement key conflicts with funding rule")

    @property
    def identity(self):
        return digest(asdict(self))
