"""Decode the bounded JSON transport into the same typed Quick request."""

from .access import AccessPolicy, AccessWitness
from .quick_context import QuickContextV1, QuickSourceAccessV1, QuickStateV1
from .regime_conditional_risk import RegimeConditionalRiskV1


def _array(values):
    if type(values) is not list:
        raise ValueError("RI Quick request arrays must be JSON arrays")
    return tuple(values)


def _observation(value):
    return QuickStateV1(**(value | {
        "dependencies": tuple(AccessWitness(**item) for item in _array(value["dependencies"])),
    }))


def decode_access(value):
    return AccessPolicy(**(value | {name: _array(value[name]) for name in ("roles", "manifests")}))


def decode_context(value):
    return QuickContextV1(**(value | {
        "observations": tuple(_observation(row) for row in _array(value["observations"])),
    }))


def decode_source_grants(values):
    return tuple(QuickSourceAccessV1(**(row | {"witness": AccessWitness(**row["witness"])}))
                 for row in _array(values))


def quick_options(config):
    required = {"schema", "access", "context", "path_kind", "source_dependencies"}
    if (type(config) is not dict or not required <= config.keys() <= required | {"outputs", "economics_profile", "conditional_plan"}
            or config["schema"] != "quantbt.ri.quick_request.v1"):
        raise ValueError("versioned RI Quick request with explicit context and access required")
    options = dict(
        path_kind=config["path_kind"],
        access=decode_access(config["access"]),
        context=decode_context(config["context"]),
        source_dependencies=decode_source_grants(config["source_dependencies"]),
    )
    if "outputs" in config:
        options["outputs"] = _array(config["outputs"])
    if "economics_profile" in config:
        options["economics_profile"] = config["economics_profile"]
    if "conditional_plan" in config:
        recipe = dict(config["conditional_plan"])
        if "mixture" in recipe:
            recipe["mixture"] = tuple(_array(row) for row in _array(recipe["mixture"]))
        if "chronology_order" in recipe:
            recipe["chronology_order"] = _array(recipe["chronology_order"])
        options["conditional_plan"] = RegimeConditionalRiskV1(**recipe)
    return options
