"""Predeclared modeled quantity capacity, independent of future bar volume."""
from dataclasses import dataclass
import math
from numbers import Real


@dataclass(frozen=True)
class CandleFillCapacityV1:
    quantities: tuple[tuple[float,...],...]

    def __post_init__(self):
        if not isinstance(self.quantities,tuple) or not self.quantities:
            raise TypeError('capacity requires immutable bar/symbol tuples')
        width=None;rows=[]
        for row in self.quantities:
            if not isinstance(row,tuple) or not row or (width is not None and len(row)!=width):
                raise ValueError('capacity rows must have one fixed positive symbol width')
            if any(isinstance(q,bool) or not isinstance(q,Real) or not math.isfinite(q) or q<0 for q in row):
                raise ValueError('capacity quantities must be finite nonnegative reals')
            width=len(row);rows.append(tuple(map(float,row)))
        object.__setattr__(self,'quantities',tuple(rows))

    def to_metadata(self):
        return dict(schema='predeclared-candle-capacity-v1',quantities=self.quantities,
            source='exogenous_modeled_capacity_not_observed_bar_volume',
            allocation='shared_per_bar_symbol_in_matching_order',rejected_fill_consumes=0)

    def validate_shape(self,bars,symbols):
        if len(self.quantities)!=bars or len(self.quantities[0])!=symbols:
            raise ValueError('capacity must match the complete bar/symbol market shape')

    def validate_quantity_steps(self,steps):
        from .capacity_quantity import capacity_quantity_floor
        if len(steps)!=len(self.quantities[0]):
            raise ValueError('capacity quantity steps must match the symbol shape')
        for row in self.quantities:
            for capacity,step in zip(row,steps,strict=True):
                capacity_quantity_floor(capacity,step)
