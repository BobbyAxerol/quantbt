"""Bijective typed semantic identity renaming; numeric ABI slots stay fixed."""
from dataclasses import dataclass, fields, replace
from hashlib import sha256

from quantbt.contracts.identity import AccountIdentityV1, AssetIdentityV1, InstrumentIdentityV1
from .final164_units_registry import DimensionError


@dataclass(frozen=True)
class IdentityBijection:
    pairs: tuple[tuple[str, str], ...]

    def __post_init__(self):
        left, right = zip(*self.pairs, strict=True) if self.pairs else ((), ())
        if len(set(left)) != len(left) or len(set(right)) != len(right) or set(left) & set(right):
            raise DimensionError("rename must be a disjoint bijection")

    def apply(self, value, *, inverse=False):
        mapping = {b: a for a, b in self.pairs} if inverse else dict(self.pairs)
        try:
            return mapping[value]
        except KeyError as error:
            raise DimensionError("unmapped identity reference: " + value) from error


def rename_spec(spec):
    """Rename common venue/entity components coherently without sorting slots."""
    if spec.profiles:
        raise DimensionError("unregistered typed profile identity references")
    atoms = []
    for binding in (*spec.assets, *spec.accounts, *spec.instruments):
        atoms.extend(getattr(binding.identity, field.name) for field in fields(binding.identity))
    atoms.extend(binding.alias for binding in spec.instruments)
    unique = tuple(dict.fromkeys(atoms))
    bijection = IdentityBijection(tuple((v, "u03-" + sha256(v.encode()).hexdigest()) for v in unique))
    def identity(value):
        if type(value) not in (AssetIdentityV1, AccountIdentityV1, InstrumentIdentityV1):
            raise DimensionError("unregistered symbolic identity type")
        return replace(value, **{field.name: bijection.apply(getattr(value, field.name)) for field in fields(value)})
    renamed = replace(spec,
        assets=tuple(replace(b, identity=identity(b.identity)) for b in spec.assets),
        accounts=tuple(replace(b, identity=identity(b.identity)) for b in spec.accounts),
        instruments=tuple(replace(b, identity=identity(b.identity), alias=bijection.apply(b.alias)) for b in spec.instruments))
    return renamed, bijection


def inverse_spec(spec, bijection):
    def identity(value):
        return replace(value, **{field.name: bijection.apply(getattr(value, field.name), inverse=True) for field in fields(value)})
    return replace(spec,
        assets=tuple(replace(b, identity=identity(b.identity)) for b in spec.assets),
        accounts=tuple(replace(b, identity=identity(b.identity)) for b in spec.accounts),
        instruments=tuple(replace(b, identity=identity(b.identity), alias=bijection.apply(b.alias, inverse=True)) for b in spec.instruments))
