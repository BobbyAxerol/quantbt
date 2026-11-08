"""Cold request binding for financial scorer evidence, not execution identity."""
from dataclasses import fields, is_dataclass
import hashlib

from ._financial_wfo_evidence import fail


def request_identity(request):
    """Hash exact typed request fields, including initial state and revisions.

    The result adapter must stamp this value from the request it executed; the
    scorer cannot establish provenance by hashing a caller-supplied pair alone.
    """
    digest = hashlib.sha256(b"quantbt.financial_wfo.request.v1")
    active = set()

    def part(tag, value):
        data = value.encode("utf-8")
        digest.update(tag + str(len(data)).encode("ascii") + b":" + data)

    def walk(value):
        kind = type(value)
        if value is None:
            part(b"n", "")
        elif kind is bool:
            part(b"b", "1" if value else "0")
        elif kind is int:
            part(b"i", str(value))
        elif kind is float:
            part(b"f", value.hex())
        elif kind is str:
            part(b"s", value)
        elif kind is tuple or is_dataclass(value) and not isinstance(value, type):
            if id(value) in active:
                fail("request_identity", "cyclic request evidence")
            active.add(id(value))
            try:
                if kind is tuple:
                    part(b"t", str(len(value)))
                    for item in value:
                        walk(item)
                else:
                    if (not kind.__module__.startswith("quantbt.core.")
                            or not kind.__dataclass_params__.frozen):
                        fail("request_identity", "unsupported financial request record")
                    part(b"d", kind.__module__ + "." + kind.__qualname__)
                    for descriptor in fields(value):
                        part(b"k", descriptor.name)
                        walk(getattr(value, descriptor.name))
            finally:
                active.remove(id(value))
        else:
            fail("request_identity", "only typed immutable financial fields can bind evidence")

    walk(request)
    return digest.hexdigest()
