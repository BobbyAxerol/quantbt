"""Decode the bounded JSON transport into the same typed Quick request."""

from .access import AccessPolicy, AccessWitness
from .quick_context import QuickContextV1, QuickSourceAccessV1, QuickStateV1


def _array(values):
    if type(values) is not list:
        raise ValueError("RI Quick request arrays must be JSON arrays")
    return tuple(values)


def _observation(value):
    return QuickStateV1(**(value | {
        "dependencies": tuple(AccessWitness(**item) for item in _array(value["dependencies"])),
    }))


def quick_options(config):
    required = {"schema", "access", "context", "path_kind", "source_dependencies"}
    if (type(config) is not dict or not required <= config.keys() <= required | {"outputs"}
            or config["schema"] != "quantbt.ri.quick_request.v1"):
        raise ValueError("versioned RI Quick request with explicit context and access required")
    access = config["access"]
    context = config["context"]
    options = dict(
        path_kind=config["path_kind"],
        access=AccessPolicy(**(access | {name: _array(access[name]) for name in ("roles", "manifests")})),
        context=QuickContextV1(**(context | {
            "observations": tuple(_observation(row) for row in _array(context["observations"])),
        })),
        source_dependencies=tuple(QuickSourceAccessV1(**(row | {"witness": AccessWitness(**row["witness"])}))
                                  for row in _array(config["source_dependencies"])),
    )
    if "outputs" in config:
        options["outputs"] = _array(config["outputs"])
    return options
