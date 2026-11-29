"""Bounded feature-neighbor estimates over the admitted development training roster."""

from math import dist, fsum, isfinite

from quantbt.mode5.diagnostics.identity import canonical

from ..apf.errors import ResourceLimit


class NeighborOutputBudget:
    """Account for exact retained neighbor JSON bytes before storing each entry."""

    def __init__(self, maximum, training):
        self.remaining = maximum
        self.identifier_sizes = {row["group_id"]: len(canonical(row["group_id"])) for row in training}

    def reserve(self, group_id, weight, *, first):
        overhead = len('{"group_id":,"weight":}') + (0 if first else 1)
        length = overhead + self.identifier_sizes[group_id] + len(repr(weight))
        if length > self.remaining:
            raise ResourceLimit("response report output budget exceeded in retained neighbors")
        self.remaining -= length


def validate_similarity(recipe, train_count, evaluation_count):
    if type(recipe) is not dict or recipe.keys() != {"bandwidth", "minimum_neighbors"}:
        raise ValueError("explicit origin similarity bandwidth and support required")
    bandwidth, minimum = recipe["bandwidth"], recipe["minimum_neighbors"]
    if (type(bandwidth) not in (float, int) or not isfinite(bandwidth) or bandwidth <= 0
            or type(minimum) is not int or not 1 <= minimum <= train_count):
        raise ValueError("finite origin similarity bandwidth and registered neighbor support required")
    if train_count * evaluation_count > 65_536:
        raise ValueError("origin similarity pair budget exceeded")


def origin_similarity(recipe, source, training, target, feature_reason, budget):
    """Use caller-scaled features in the registered order and matured training labels."""
    result = dict(status="UNAVAILABLE", reason=feature_reason, neighbors=[], prediction=None, residual=None)
    if source is None:
        return result
    weights, labels = [], []
    for row in training:
        distance = dist(source, row["features"]["source"])
        if distance < recipe["bandwidth"]:
            weight = 1.0 - distance / recipe["bandwidth"]
            if weight > 0:
                group_id = row["group_id"]
                budget.reserve(group_id, weight, first=not weights)
                weights.append(dict(group_id=group_id, weight=weight))
                labels.append(row["label"])
    if len(weights) < recipe["minimum_neighbors"]:
        return result | dict(reason="INSUFFICIENT_ORIGIN_NEIGHBORS", neighbors=weights)
    mass = fsum(row["weight"] for row in weights)
    prediction = fsum((row["weight"] / mass) * label for row, label in zip(weights, labels, strict=True))
    residual = target - prediction if target is not None else None
    if not isfinite(prediction) or (residual is not None and not isfinite(residual)):
        raise ValueError("nonfinite origin similarity prediction or residual")
    return dict(status="ESTIMATED", reason=None, neighbors=weights, prediction=prediction, residual=residual)
