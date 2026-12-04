"""Declared statistical-endpoint priorities, not a weighted estimator or score."""
from dataclasses import dataclass
from math import fsum, isclose

from quantbt.mode5.diagnostics.identity import digest

from .contracts import number
from .errors import EvidenceError


@dataclass(frozen=True, kw_only=True)
class APFEndpointWeights:
    mean_return: float
    max_drawdown: float
    loss_es: float

    def __post_init__(self):
        values = [number(getattr(self, name), "endpoint weight") for name in
                  ("mean_return", "max_drawdown", "loss_es")]
        if any(value < 0 or value > 1 for value in values) or not isclose(fsum(values), 1., rel_tol=1e-12, abs_tol=0.):
            raise EvidenceError("nonnegative endpoint weights summing to one required; no implicit normalization")

    def to_dict(self):
        return dict(schema="quantbt.apf_endpoint_weights.v1", weights={name: float(getattr(self, name))
            for name in ("mean_return", "max_drawdown", "loss_es")})

    @classmethod
    def from_dict(cls, data):
        if (type(data) is not dict or set(data) != {"schema", "weights"}
                or data["schema"] != "quantbt.apf_endpoint_weights.v1"
                or type(data["weights"]) is not dict
                or set(data["weights"]) != {"mean_return", "max_drawdown", "loss_es"}):
            raise EvidenceError("exact versioned statistical endpoint weights required")
        return cls(**data["weights"])

    @property
    def identity(self):
        return digest(self.to_dict())
