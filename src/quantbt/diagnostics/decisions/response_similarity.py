"""Bounded feature-neighbor estimates over the admitted development training roster."""

from math import dist, fsum, isfinite


def validate_similarity(recipe, train_count, evaluation_count):
    if type(recipe) is not dict or recipe.keys() != {"bandwidth", "minimum_neighbors"}:
        raise ValueError("explicit origin similarity bandwidth and support required")
    bandwidth, minimum = recipe["bandwidth"], recipe["minimum_neighbors"]
    if (type(bandwidth) not in (float, int) or not isfinite(bandwidth) or bandwidth <= 0
            or type(minimum) is not int or not 1 <= minimum <= train_count):
        raise ValueError("finite origin similarity bandwidth and registered neighbor support required")
    if train_count * evaluation_count > 65_536:
        raise ValueError("origin similarity pair budget exceeded")


def origin_similarity(recipe, source, training, target, feature_reason):
    """Use caller-scaled features in the registered order and matured training labels."""
    result = dict(status="UNAVAILABLE", reason=feature_reason, neighbors=[], prediction=None, residual=None)
    if source is None:
        return result
    neighbors = []
    for row in training:
        distance = dist(source, row["features"]["source"])
        if distance < recipe["bandwidth"]:
            weight = 1.0 - distance / recipe["bandwidth"]
            if weight > 0:
                neighbors.append((row, weight))
    weights = [dict(group_id=row["group_id"], weight=weight) for row, weight in neighbors]
    if len(neighbors) < recipe["minimum_neighbors"]:
        return result | dict(reason="INSUFFICIENT_ORIGIN_NEIGHBORS", neighbors=weights)
    mass = fsum(weight for _, weight in neighbors)
    prediction = fsum((weight / mass) * row["label"] for row, weight in neighbors)
    residual = target - prediction if target is not None else None
    if not isfinite(prediction) or (residual is not None and not isfinite(residual)):
        raise ValueError("nonfinite origin similarity prediction or residual")
    return dict(status="ESTIMATED", reason=None, neighbors=weights, prediction=prediction, residual=residual)
