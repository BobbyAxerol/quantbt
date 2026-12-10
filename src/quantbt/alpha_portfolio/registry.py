"""Resolve trusted component registrations without invoking their factories."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from decimal import Decimal
from types import MappingProxyType

from ..contracts._shared import ContractError, content_digest, require_digest
from .spec import ComponentRef, _identifier, _plain

_KINDS = ("strategy", "capital", "risk", "admission")
_PARAM_TYPES = (type(None), bool, int, str, Decimal, dict, list)


def _parameter_types(value, path):
    kinds = value if type(value) is tuple else (value,)
    if not kinds or any(not any(kind is permitted for permitted in _PARAM_TYPES) for kind in kinds):
        raise ContractError("INVALID_FIELDS", path, "expected declared JSON parameter types or Decimal")
    return tuple(sorted(set(kinds), key=lambda kind: kind.__name__))


def _decode(value):
    if isinstance(value, Mapping):
        if set(value) == {"$decimal"}:
            return Decimal(value["$decimal"])
        return MappingProxyType({key: _decode(item) for key, item in value.items()})
    if isinstance(value, tuple):
        return tuple(_decode(item) for item in value)
    return value


def _matches(value, kind):
    if kind is dict:
        return type(value) is MappingProxyType
    if kind is list:
        return type(value) is tuple
    return type(value) is kind


@dataclass(frozen=True, slots=True)
class ComponentRegistration:
    kind: str
    ref: str
    version: str
    code_sha256: str
    factory: Callable
    parameter_schema: Mapping[str, type | tuple[type, ...]]
    requirement: tuple[str, bool, str] | None = None

    def __post_init__(self):
        if type(self.kind) is not str or self.kind not in _KINDS:
            raise ContractError("INVALID_FIELDS", "registry.kind", "unknown component kind")
        _identifier(self.ref, "registry.ref")
        _identifier(self.version, "registry.version")
        object.__setattr__(self, "code_sha256", require_digest(self.code_sha256, "registry.code_sha256"))
        if not callable(self.factory) or type(self.parameter_schema) not in (dict, MappingProxyType):
            raise ContractError("INVALID_FIELDS", "registry", "expected a trusted callable and a parameter schema")
        schema = {}
        for key, parameter in self.parameter_schema.items():
            if type(key) is not str or not key or key.startswith("$"):
                raise ContractError("INVALID_PARAM_KEY", "registry.parameter_schema", "expected a nonreserved parameter name")
            schema[key] = _parameter_types(parameter, f"registry.parameter_schema.{key}")
        object.__setattr__(self, "parameter_schema", MappingProxyType(schema))
        if self.requirement is not None:
            req = self.requirement
            if self.kind != "strategy" or type(req) is not tuple or len(req) != 3 or type(req[1]) is not bool:
                raise ContractError("INVALID_FIELDS", "registry.requirement", "expected an intent, feedback and data role")
            _identifier(req[0], "registry.requirement.intent_kind")
            _identifier(req[2], "registry.requirement.data_role")

    @property
    def key(self):
        return self.kind, self.ref, self.version


@dataclass(frozen=True, slots=True)
class ResolvedComponent:
    registration: ComponentRegistration
    params: Mapping

    def instantiate(self):
        """Invoke the already-resolved callable at the explicit runtime boundary."""
        return self.registration.factory(_plain(self.params))


@dataclass(frozen=True, slots=True, init=False)
class ComponentRegistry:
    _entries: Mapping = field(repr=False)

    def __init__(self, entries=()):
        registered = {}
        for entry in entries:
            if type(entry) is not ComponentRegistration:
                raise ContractError("INVALID_FIELDS", "registry", "expected a ComponentRegistration")
            if entry.key in registered:
                raise ContractError("DUPLICATE_REGISTRATION", "registry", "component identities must be unique")
            registered[entry.key] = entry
        object.__setattr__(self, "_entries", MappingProxyType(registered))

    @property
    def fingerprint(self):
        return content_digest([
            {"kind": entry.kind, "ref": entry.ref, "version": entry.version, "code_sha256": entry.code_sha256,
             "parameter_schema": {key: [kind.__name__ for kind in kinds]
                                  for key, kinds in entry.parameter_schema.items()},
             "requirement": entry.requirement}
            for _, entry in sorted(self._entries.items())
        ])

    def resolve(self, ref, kind, *, path="component"):
        if type(ref) is not ComponentRef or type(kind) is not str:
            raise ContractError("INVALID_FIELDS", path, "expected a typed component reference and kind")
        entry = self._entries.get((kind, ref.ref, ref.version))
        if entry is None:
            raise ContractError("UNREGISTERED_COMPONENT", path, "component kind, reference or version is not registered")
        if ref.code_sha256 != entry.code_sha256:
            raise ContractError("COMPONENT_DIGEST_MISMATCH", f"{path}.code_sha256", "component digest differs from the registry")
        params = _decode(ref.params)
        schema = entry.parameter_schema
        if params.keys() != schema.keys():
            raise ContractError("INVALID_FIELDS", f"{path}.params", "parameters differ from the registered schema",
                                details={"missing": sorted(schema.keys() - params.keys()),
                                         "unknown": sorted(params.keys() - schema.keys())})
        for key, value in params.items():
            if not any(_matches(value, kind) for kind in schema[key]):
                raise ContractError("NON_SERIALIZABLE_PARAM", f"{path}.params.{key}", "parameter type differs from its declaration")
        return ResolvedComponent(entry, params)
