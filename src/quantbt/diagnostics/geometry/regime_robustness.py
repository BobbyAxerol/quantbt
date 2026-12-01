"""Fixed-bank design weights, witnessed local probes and explicit timeframe transfer."""

from itertools import combinations, product
from math import fsum, isclose, isfinite

from quantbt.mode5.diagnostics.identity import digest
from quantbt.mode5.statistics.tails import FrozenReference, lower_tail, regret

from .basins import basin_catalog
from .neighborhoods import active_neighbors


NO_EVALUATION = "SEPARATE_REGISTERED_EVALUATION_REQUIRED"


def _shape(fields, row, role):
    if type(row) is not dict or set(row) != set(fields.split()):
        raise ValueError(f"exact {role} fields required")


def _finite(value):
    return type(value) in (int, float) and isfinite(value)


def _basin_design(design, candidates, basins, geometry, points, work_budget):
    _shape("revision weights linkage_radius minimum_members", design, "frozen design measure")
    weights = design["weights"]
    radius, minimum = design["linkage_radius"], design["minimum_members"]
    if (type(weights) is not dict or set(weights) != set(candidates)
            or any(not _finite(v) or v <= 0 for v in weights.values())
            or not isclose(fsum(weights.values()), 1., rel_tol=0., abs_tol=1e-12)
            or not isinstance(design["revision"], str) or not design["revision"]
            or not _finite(radius) or not 0 < radius <= 1 or type(minimum) is not int or minimum < 2):
        raise ValueError("positive normalized fixed-bank weights and admissible basin settings required")
    sizes = [len(row["candidates"]) for row in basins]
    if sum(n**3 for n in sizes) + len(candidates)*len(basins)**2 > work_budget:
        raise ValueError("weighted basin geometry exceeds the observation budget")
    observed = []
    for row in basins:
        ids = row["candidates"]
        components = basin_catalog(geometry, tuple(points[key] for key in ids), linkage_radius=radius,
                                   minimum_members=minimum) if ids else ()
        observed.append(dict(state=row["state"], support=row["status"], design_mass=fsum(weights[key] for key in ids),
                             candidates=ids,
                             components=[dict(basin_id=component["basin_id"], status=component["status"],
                                            members=[point.identity for point in component["members"]],
                                            medoid=component["medoid"].identity)
                                         for component in components]))
    overlaps = []
    for a, b in combinations(observed, 2):
        left, right = set(a["candidates"]), set(b["candidates"])
        denominator = fsum(weights[key] for key in candidates if key in left | right)
        numerator = fsum(weights[key] for key in candidates if key in left & right)
        overlaps.append(dict(left=a["state"], right=b["state"], intersection_mass=numerator,
            union_mass=denominator, weighted_jaccard=numerator/denominator if denominator else None,
            reason=None if denominator else "NO_ADMISSIBLE_BASIN"))
    return dict(status="OBSERVED" if observed else "INSUFFICIENT_COMMON_SUPPORT",
                basis="REGISTERED_FINITE_DESIGN_MASS", revision=design["revision"], weights=weights,
                basins=observed, overlaps=overlaps)


def _registered_probe(geometry, center, axes, radius, signs, points, values):
    params = dict(center.params)
    targets = []
    for axis, direction in zip(axes, signs, strict=True):
        center_z = geometry.coordinate(axis, params[axis])
        targets.append(center_z + direction*radius)
    base = dict(axes=axes, signs=signs, normalized_targets=targets)
    if any(not 0 <= target <= 1 for target in targets):
        return base | dict(status="INFEASIBLE_BOUNDARY", point=None)
    for axis, target in zip(axes, targets, strict=True):
        params[axis] = geometry.decode(axis, target)
    try:
        probe = geometry.resolve(params)
    except ValueError as exc:
        return base | dict(status="INFEASIBLE_SCHEMA", point=None, reason=str(exc))
    if probe.active_names != center.active_names:
        return base | dict(status="INCOMPATIBLE_ACTIVE_MASK", point=None)
    coordinates = [geometry.coordinate(axis, probe.params[axis]) for axis in axes]
    if any(coordinate == geometry.coordinate(axis, center.params[axis])
           for axis, coordinate in zip(axes, coordinates, strict=True)):
        return base | dict(status="COLLAPSED_UNDER_SCHEMA", point=probe.identity)
    actual = {state: cells.get(probe.identity) for state, cells in values.items()}
    missing = sorted(state for state, value in actual.items() if value is None)
    if probe.identity not in points:
        status = "FEASIBLE_OUTSIDE_FROZEN_BANK"
    else:
        status = "OBSERVED" if not missing and actual else "MISSING_COMPARABLE_CELLS"
    return base | dict(status=status, point=probe.identity, effective=probe.params, effect_coordinates=coordinates,
                       cells=actual, missing_states=missing, action=None if status=="OBSERVED" else NO_EVALUATION)


def _contrasts(probes, states, pair):
    values = {state: None for state in states}
    if all("cells" in row for row in probes):
        by_point = [row["cells"] for row in probes]
        for state in states:
            v = [row[state] for row in by_point]
            if any(value is None for value in v):
                continue
            coordinates = [row["effect_coordinates"] for row in probes]
            span = coordinates[-1][0]-coordinates[0][0]
            contrast = (v[-1]-v[0]) / span
            if pair:
                contrast = (v[3]-v[2]-v[1]+v[0]) / (span*(coordinates[3][1]-coordinates[0][1]))
            values[state] = contrast if isfinite(contrast) else None
    return dict(estimate=values, reason={key: "SIGNED_PROBE_SUPPORT_REQUIRED" for key,value in values.items()
                                         if value is None})


def _local_controls(requests, geometry, points, candidates, values, work_budget):
    if type(requests) is not list or len(requests) > work_budget:
        raise ValueError("bounded frozen local probe requests required")
    rendered, work = [], 0
    for request in requests:
        _shape("center axes radius cloud cloud_radius seed", request, "independent schema probes")
        center = points.get(request["center"])
        axes, radius = request["axes"], request["radius"]
        cloud, cloud_radius, seed = (request[key] for key in ("cloud","cloud_radius","seed"))
        if (request["center"] not in candidates or type(axes) is not list or not 1 <= len(axes) <= 2
                or len(set(axes)) != len(axes)
                or not _finite(radius) or not 0 < radius <= 1
                or type(cloud) is not list or len(set(cloud)) != len(cloud) or not set(cloud) <= candidates
                or not _finite(cloud_radius) or not 0 < cloud_radius <= 1 or type(seed) is not int or seed < 0):
            raise ValueError("eligible frozen point, numeric axes and bounded cloud/radius required")
        if center is None:
            rendered.append(dict(center_id=request["center"], status="CENTER_POINT_EVIDENCE_MISSING",
                                 execution=NO_EVALUATION))
            continue
        if not set(axes) <= set(geometry.numeric_names(center)):
            raise ValueError("requested probe axes must be active and numeric")
        work += len(cloud)*max(1,len(geometry.specs))+len(axes)*6+sum(len(spec.choices) for spec in geometry.specs)
        if work > work_budget:
            raise ValueError("schema directions exceed the observation budget")
        unavailable_cloud = [key for key in cloud if key not in points]
        neighborhood = active_neighbors(geometry, center, radius=radius, minimum_radius=radius/2,
            seed=seed, role="local_validation", cloud=() if unavailable_cloud else tuple(points[key] for key in cloud),
            cloud_radius=cloud_radius)
        indexed = []
        groups = [(axis,) for axis in axes] + ([tuple(axes)] if len(axes)==2 else [])
        for group in groups:
            evaluations = [_registered_probe(geometry, center, group, radius, signs, points, values)
                           for signs in product((-1,1), repeat=len(group))]
            indexed.append(dict(axes=group, requests=evaluations, **_contrasts(evaluations, values, len(group)==2),
                                definition="NORMALIZED_CENTRAL_SECANT" if len(group)==1 else "NORMALIZED_FOUR_CORNER_CONTRAST"))
        boundary = {name: min(z, 1-z) for name in axes
                    for z in (geometry.coordinate(name, center.params[name]),) if min(z,1-z) < radius}
        observed = [row["cells"] for group in indexed for row in group["requests"] if "cells" in row]
        downside = {}
        for state, cells in values.items():
            baseline = cells.get(center.identity)
            scores = [row[state] for row in observed if row[state] is not None]
            downside[state] = max(0., baseline-min(scores)) if baseline is not None and scores else None
        rendered.append(dict(center_id=center.identity, covariance_status=("SCHEMA_ONLY_UNAVAILABLE_CLOUD"
                             if unavailable_cloud else neighborhood.covariance_status), missing_cloud=unavailable_cloud,
                             independent_axis_coverage=neighborhood.coverage, boundary_distance=boundary,
                             observed_max_downside=downside, contrasts=indexed))
    return rendered


def _transfer(request, geometry, points, candidates):
    _shape("candidate_id source_bar_ns target_bar_ns elapsed_axes transform", request, "timeframe transfer")
    point = points.get(request["candidate_id"])
    source, target, axes = (request[key] for key in ("source_bar_ns","target_bar_ns","elapsed_axes"))
    if (request["candidate_id"] not in candidates or any(type(key) is not int or key <= 0 for key in (source,target))
            or type(axes) is not list or not axes or len(set(axes)) != len(axes)
            or request["transform"] not in (None,"PRESERVE_ELAPSED_DURATION_V1")):
        raise ValueError("registered timeframe and active elapsed-duration axes required")
    base = dict(candidate_id=request["candidate_id"], source_bar_ns=source, target_bar_ns=target,
                transform=request["transform"], scope="PARAMETER_SEMANTICS_ONLY")
    if point is None:
        return base | dict(status="INCOMPATIBLE", reason="CANDIDATE_POINT_EVIDENCE_MISSING")
    if not set(axes) <= set(geometry.numeric_names(point)):
        raise ValueError("elapsed-duration axes must be active and numeric")
    if source != target and request["transform"] is None:
        return base | dict(status="INCOMPATIBLE", reason="EXPLICIT_ELAPSED_TRANSFORM_REQUIRED")
    params = point.params
    for name in axes:
        value = params[name]
        if type(value) is not int or value <= 0 or value*source % target:
            return base | dict(status="INCOMPATIBLE", reason="EXACT_POSITIVE_BAR_COUNT_REQUIRED")
        params[name] = value*source//target
    try:
        converted = geometry.resolve(params)
    except ValueError as exc:
        return base | dict(status="INCOMPATIBLE", reason="TARGET_SCHEMA_INFEASIBLE", detail=str(exc))
    if converted.active_names != point.active_names:
        return base | dict(status="INCOMPATIBLE", reason="TARGET_ACTIVE_MASK_DIFFERS")
    return base | dict(status="FEASIBLE_TRANSFORM", target_effective=converted.params,
                       transfer_id=digest(dict(source=point.identity,target=target,converted=converted.identity)),
                       evaluation=NO_EVALUATION)


def _reference(report, reference, values):
    if reference is None:
        return None
    _shape("id revision states weights values alpha unit", reference, "fixed utility reference")
    names = reference["states"]
    if (type(names) is not list or not names or names != list(values)
            or reference["unit"] != report["binding"]["metric"]["unit"]
            or not _finite(reference["alpha"]) or not 0 < reference["alpha"] <= 1):
        raise ValueError("shared ordered state roster, utility unit and tail mass required")
    frozen = FrozenReference(reference["id"], tuple(names), tuple(reference["values"]),
                             tuple(reference["weights"]), reference["unit"], reference["revision"])
    output = []
    for candidate in report["candidate_ids"]:
        sample = [values[state].get(candidate) for state in names]
        if any(value is None for value in sample):
            output.append(dict(candidate_id=candidate,status="MISSING_FIXED_STATE",missing=[
                label for label,value in zip(names,sample,strict=True) if value is None]))
            continue
        tail = lower_tail(sample, reference["alpha"], weights=frozen.weights, unit=frozen.channel)
        output.append(dict(candidate_id=candidate,status="OBSERVED",lower_tail=tail.to_metadata(),
            regret=regret(sample, environment_ids=frozen.environment_ids,channel=frozen.channel,reference=frozen)))
    return dict(scope="FIXED_REFERENCE_SCREEN", reference_id=frozen.identity,
                reference_state_ids=names, unit=frozen.channel, alpha=reference["alpha"], candidates=output)


def describe_robustness(panel, plan, report, *, geometry, points, work_budget):
    """Augment existing descriptive geometry without altering original study results."""
    _shape("schema binding minimum_periods rank_tolerance basin_floor basin_tolerance design probes transfers reference",
           plan, "version-two geometry plan")
    candidates = set(report["candidate_ids"])
    if not points.keys() <= candidates:
        raise ValueError("exact scoped bank and plan required")
    missing = [candidate for candidate in report["candidate_ids"] if candidate not in points]
    eligible = {row["state"] for row in report["support"] if row["status"] == "ELIGIBLE_PERIODS"}
    occupied = [row for row in panel["states"] if row["state"] in eligible]
    values = {row["state"]:{cell["candidate_id"]:cell["value"] for cell in row["cells"] if cell["status"]=="COMPARABLE"}
              for row in occupied}
    design = _basin_design(plan["design"], report["candidate_ids"], report["basins"], geometry, points, work_budget)
    transfers = plan["transfers"]
    if type(transfers) is not list or len(transfers)*len(geometry.specs) > work_budget:
        raise ValueError("bounded registered timeframe transfers required")
    return dict(status="PARTIAL_POINT_EVIDENCE" if missing else "DESCRIPTIVE_DESIGN", missing_candidates=missing,
                weighted_design=design, probes=_local_controls(plan["probes"], geometry, points, candidates, values, work_budget),
                transfers=[_transfer(row, geometry, points, candidates) for row in transfers],
                reference_utility=_reference(report, plan["reference"], values),
                execution=NO_EVALUATION)
