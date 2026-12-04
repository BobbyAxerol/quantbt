"""Cold request binding for financial scorer evidence, not execution identity."""
from dataclasses import fields, is_dataclass
import hashlib

from ..contracts.contingent import LevelSpecV1, QuantitySpecV1
from ..contracts.numeric import RoundingMode
from ._financial_wfo_evidence import fail


def request_identity(request):
    """Hash exact typed request fields, including initial state and revisions.

    The result adapter must stamp this value from the request it executed; the
    scorer cannot establish provenance by hashing a caller-supplied pair alone.
    """
    digest = hashlib.sha256(b"quantbt.financial_wfo.request.v1")
    update = digest.update
    active = set()
    layouts = {}
    atoms = {}

    def encode_part(tag, value):
        data = value.encode("utf-8")
        return tag + str(len(data)).encode("ascii") + b":" + data

    def part(tag, value):
        # Cache only bounded encoded atoms, never records or subtree identities.
        if len(value) <= 256:
            key = (tag, value)
            data = atoms.get(key)
            if data is None:
                data = encode_part(tag, value)
                if len(atoms) < 4096 and len(data) <= 256:
                    atoms[key] = data
        else:
            data = encode_part(tag, value)
        update(data)

    def walk(value):
        kind = type(value)
        if value is None:
            update(b"n0:")
        elif kind is bool:
            update(b"b1:1" if value else b"b1:0")
        elif kind is int:
            part(b"i", str(value))
        elif kind is float:
            # Text keys preserve float.hex(), including distinct signed zeros.
            part(b"f", value.hex())
        elif kind is str:
            part(b"s", value)
        elif kind is RoundingMode:
            part(b"e", kind.__module__ + "." + kind.__qualname__)
            part(b"s", value.value)
        elif kind is tuple or is_dataclass(value) and not isinstance(value, type):
            identity = id(value)
            if identity in active:
                fail("request_identity", "cyclic request evidence")
            active.add(identity)
            try:
                if kind is tuple:
                    part(b"t", str(len(value)))
                    for item in value:
                        walk(item)
                else:
                    if ((not kind.__module__.startswith("quantbt.core.")
                         and kind not in (LevelSpecV1, QuantitySpecV1))
                            or not kind.__dataclass_params__.frozen):
                        fail("request_identity", "unsupported financial request record")
                    layout = layouts.get(kind)
                    if layout is None:
                        layout = (
                            encode_part(b"d", kind.__module__ + "." + kind.__qualname__),
                            tuple((descriptor.name, encode_part(b"k", descriptor.name))
                                  for descriptor in fields(value)),
                        )
                        layouts[kind] = layout
                    update(layout[0])
                    for name, prefix in layout[1]:
                        update(prefix)
                        walk(getattr(value, name))
            finally:
                active.remove(identity)
        else:
            fail("request_identity", "only typed immutable financial fields can bind evidence")

    walk(request)
    return digest.hexdigest()
