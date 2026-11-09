"""Versioned lossless campaign packets; no finance, replay or pilot writes."""
import ast
import io
import re
import stat
import struct
from types import SimpleNamespace
import zipfile
import zlib

import numpy as np

from quantbt.backends.financial_observations import FinancialObservationHistory
from . import campaign164_store as store
from .pilot164_packet import NATIVE_ARRAYS, NATIVE_FIELDS, ORDER_FIELDS

HISTORY_ARRAYS = ("clocks", "identities", "kinds", "nav", "valid", "account_offsets",
    "account_ids", "account_nav", "account_valid", "wallet_offsets", "wallet_keys",
    "wallet_counts", "position_offsets", "position_keys", "position_lots", "position_basis",
    "position_value", "position_valid", "price_offsets", "price_keys", "price_clocks",
    "price_revisions", "price_values", "flow_counts")
PACKAGE_FIELDS = ("schema_version", "audit_available", "policies", "loci", "reasons",
    "adverse_status", "leg_dispositions", "leg_units", "trace_kinds", "trace_reasons")
MAX_MEMBERS = 256
MAX_NPY_HEADER = 16 * 1024
_HEADER_KEYS = {"native", "orders", "order_array_schema", "missing_order_arrays", "packages", "history_header"}


def _field(name):
    store.require(type(name) is str and re.fullmatch(r"[a-z][a-z0-9_]{0,63}", name)
                  and "__" not in name, "unknown or unsafe array field")


def _spec(dtype, shape, fortran):
    store.require(type(dtype) is str and len(dtype) <= 64, "invalid array dtype")
    dtype = np.dtype(dtype)
    store.require(not dtype.hasobject and dtype.kind in "biufc", "object/non-numeric arrays forbidden")
    store.require(type(shape) in (list, tuple) and len(shape) <= 8 and type(fortran) is bool,
                  "invalid array shape/order")
    size = dtype.itemsize
    for dimension in shape:
        store.require(type(dimension) is int and 0 <= dimension <= store.MAX_DECODED, "invalid array dimension")
        size *= dimension
        store.require(size <= store.MAX_DECODED, "array size budget exceeded")
    return dict(dtype=dtype.str, shape=list(shape), fortran_order=fortran), size


def _schema(rows, reserved):
    store.require(type(rows) in (list, tuple) and len(rows) <= MAX_MEMBERS, "invalid array schema")
    result = {}
    for row in rows:
        store.require(type(row) in (list, tuple) and len(row) == 4, "invalid array schema row")
        name, dtype, width, columns = row
        _field(name)
        store.require(name not in result and name not in reserved, "duplicate/reserved array field")
        store.require(type(width) is int and 0 < width <= 256 and type(columns) in (list, tuple)
                      and len(columns) == width and all(type(c) is str for c in columns), "invalid array columns")
        result[name] = (_spec(dtype, (), False)[0]["dtype"], width)
    return result


def _validate(header, specs):
    store.require(type(header) is dict and set(header) == _HEADER_KEYS, "missing or unknown buffer header field")
    for group, fields in (("native", NATIVE_FIELDS), ("orders", ORDER_FIELDS)):
        store.require(type(header[group]) is dict and set(header[group]) == set(fields), "invalid scalar header group")
    history = header["history_header"]
    store.require(type(history) is dict and {"schema_version", "complete", "issues"} <= set(history)
                  and type(history["schema_version"]) is int and history["schema_version"] == 1
                  and type(history["complete"]) is bool and type(history["issues"]) in (list, tuple), "invalid history header")
    orders = _schema(header["order_array_schema"], set(ORDER_FIELDS) | {"array_schema", "packages"})
    missing = header["missing_order_arrays"]
    store.require(type(missing) in (list, tuple) and all(type(n) is str for n in missing)
                  and len(missing) == len(set(missing)) and set(missing) <= set(orders), "invalid missing order arrays")
    packages = header["packages"]
    package_schema = {}
    if packages is not None:
        store.require(type(packages) is dict and set(packages) == set(PACKAGE_FIELDS) | {"array_schema"},
                      "invalid package header")
        package_schema = _schema(packages["array_schema"], set(PACKAGE_FIELDS) | {"array_schema"})
    store.require(type(specs) is dict and 0 < len(specs) <= MAX_MEMBERS, "invalid array manifest")
    groups = {n: {} for n in ("native", "history", "orders", "packages")}
    for name, spec in specs.items():
        store.require(type(name) is str and name.count("__") == 1, "invalid array member")
        group, field = name.split("__")
        _field(field)
        store.require(group in groups and type(spec) is dict
                      and set(spec) == {"dtype", "shape", "fortran_order"}, "unknown array group/schema")
        normalized, _ = _spec(spec["dtype"], spec["shape"], spec["fortran_order"])
        store.require(normalized == spec, "noncanonical array descriptor")
        groups[group][field] = spec
    store.require(set(groups["native"]) == set(NATIVE_ARRAYS) and set(groups["history"]) == set(HISTORY_ARRAYS),
                  "missing or unknown native/history arrays")
    store.require(set(groups["orders"]) == set(orders) - set(missing)
                  and set(groups["packages"]) <= set(package_schema), "missing or unknown order/package arrays")
    if packages is not None and packages["audit_available"] is True:
        store.require(set(groups["packages"]) == set(package_schema), "missing requested audit package arrays")
    for group, schema in (("orders", orders), ("packages", package_schema)):
        for name, spec in groups[group].items():
            dtype, width = schema[name]
            store.require(spec["dtype"] == dtype, "schema dtype mismatch")
            count = 1
            for dimension in spec["shape"]:
                count *= dimension
            store.require(count % width == 0, "schema array width mismatch")


def _npy(stream, file_size):
    prefix = stream.read(8)
    store.require(len(prefix) == 8 and prefix[:6] == b"\x93NUMPY" and prefix[6:] in
                  (b"\x01\x00", b"\x02\x00", b"\x03\x00"), "invalid NPY magic/version")
    width = 2 if prefix[6] == 1 else 4
    length = stream.read(width)
    store.require(len(length) == width, "truncated NPY header length")
    length = int.from_bytes(length, "little")
    store.require(0 < length <= MAX_NPY_HEADER and 8 + width + length <= file_size, "NPY header budget exceeded")
    raw = stream.read(length)
    store.require(len(raw) == length and raw.endswith(b"\n"), "truncated NPY header")
    tree = ast.parse(raw.decode("utf-8" if prefix[6] == 3 else "latin1").strip(), mode="eval")
    store.require(isinstance(tree.body, ast.Dict) and len(tree.body.keys) == 3, "invalid NPY header schema")
    header = ast.literal_eval(tree)
    store.require(type(header) is dict and set(header) == {"descr", "shape", "fortran_order"}, "invalid NPY header schema")
    spec, size = _spec(header["descr"], header["shape"], header["fortran_order"])
    store.require(8 + width + length + size == file_size, "NPY data length/shape mismatch")
    return spec


def _inspect_npz(raw):
    try:
        return _inspect_archive(raw)
    except (zipfile.BadZipFile, zlib.error, EOFError, struct.error, SyntaxError, TypeError) as error:
        raise ValueError("corrupt NPZ/NPY payload") from error


def _inspect_archive(raw):
    store.require(22 <= len(raw) <= store.MAX_DECODED and raw[-22:-18] == b"PK\x05\x06"
                  and raw[-2:] == b"\x00\x00", "invalid/trailing NPZ data")
    end = struct.unpack("<4s4H2IH", raw[-22:])
    store.require(end[1] == end[2] == 0 and end[3] == end[4] and end[5] + end[6] == len(raw) - 22,
                  "invalid NPZ directory")
    specs = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        members = archive.infolist()
        store.require(0 < len(members) <= MAX_MEMBERS and len(members) == end[4]
                      and archive.start_dir == end[6] and members[0].header_offset == 0, "NPZ member budget/directory mismatch")
        store.require(sum(m.file_size for m in members) <= store.MAX_DECODED
                      and sum(m.compress_size for m in members) <= store.MAX_ENCODED, "NPZ decompression budget exceeded")
        for member in members:
            name = member.filename
            store.require(re.fullmatch(r"(?:native|history|orders|packages)__[a-z][a-z0-9_]{0,63}\.npy", name)
                          and name[:-4] not in specs, "unknown, duplicate or unsafe NPZ member")
            store.require(not stat.S_ISLNK(member.external_attr >> 16) and not member.flag_bits & 1
                          and member.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED), "unsafe NPZ member encoding")
            with archive.open(member) as stream:
                specs[name[:-4]] = _npy(stream, member.file_size)
                # Drain with a small bound before numpy.load; also verifies ZIP CRC.
                remaining = member.file_size - stream.tell()
                while remaining:
                    chunk = stream.read(min(65536, remaining))
                    store.require(chunk, "truncated NPZ member")
                    remaining -= len(chunk)
                store.require(not stream.read(1), "oversized NPZ member")
    return specs


class _BoundedArchive(io.BytesIO):
    def write(self, data):
        store.require(self.tell() + len(data) <= store.MAX_DECODED, "NPZ encoded budget exceeded")
        return super().write(data)


def _extract(result):
    native, history = result.native, result.observation_history
    order = native.order_execution
    arrays = {"native__" + n: getattr(native, n) for n in NATIVE_ARRAYS}
    arrays.update({"history__" + n: v for n, v in history.buffers.items()})
    missing = []
    for name, *_ in order.array_schema:
        value = getattr(order, name)
        if value is None:
            missing.append(name)
        else:
            arrays["orders__" + name] = value
    packages = getattr(order, "packages", None)
    package_header = None
    if packages is not None:
        package_header = {n: getattr(packages, n) for n in PACKAGE_FIELDS}
        package_header["array_schema"] = packages.array_schema
        for name, *_ in packages.array_schema:
            value = getattr(packages, name)
            if value is not None:
                arrays["packages__" + name] = value
    specs = {}
    for name, value in arrays.items():
        value = np.asarray(value)
        if value.dtype.hasobject or np.ma.isMaskedArray(arrays[name]):
            raise TypeError("pickle/object arrays and masked arrays are forbidden")
        specs[name] = _spec(value.dtype.str, value.shape, bool(value.flags.f_contiguous and not value.flags.c_contiguous))[0]
        arrays[name] = value
    header = dict(native={n: getattr(native, n) for n in NATIVE_FIELDS},
        orders={n: getattr(order, n) for n in ORDER_FIELDS}, order_array_schema=order.array_schema,
        missing_order_arrays=missing, packages=package_header, history_header=dict(history.header))
    _validate(header, specs)
    store.require(sum(a.nbytes for a in arrays.values()) <= store.MAX_DECODED, "array decoded budget exceeded")
    with _BoundedArchive() as stream:
        np.savez_compressed(stream, **arrays)
        raw = stream.getvalue()
    store.require(_inspect_npz(raw) == specs, "NPZ serialization changed array schema")
    return raw, store.json_bytes(header), specs


def _check_payloads(payloads, specs):
    header, entry, policy = (store.json_object(payloads[n]) for n in ("header", "entry", "policy"))
    store.require(type(entry.get("request")) is str and entry["request"].encode("utf-8") == payloads["request"],
                  "request bytes differ from original entry")
    _validate(header, specs)
    store.require(_inspect_npz(payloads["arrays"]) == specs, "NPZ members differ from manifest")
    return header, entry, policy


def write_packet(output_dir, result, *, store_dir, entry: dict, policy: dict, max_store_bytes=None):
    """Seal all original buffers/header and JSON metadata, without overwrites."""
    store.require(type(entry) is dict and type(policy) is dict and type(entry.get("request")) is str,
                  "entry/request and policy dictionaries required")
    arrays, header, specs = _extract(result)
    payloads = dict(arrays=arrays, header=header, request=entry["request"].encode("utf-8"),
                    entry=store.json_bytes(entry), policy=store.json_bytes(policy))
    store.seal(output_dir, store_dir, payloads, specs, max_store_bytes=max_store_bytes)


def _read(output_dir):
    manifest, payloads = store.read_bundle(output_dir)
    header, entry, policy = _check_payloads(payloads, manifest["arrays"])
    return payloads, header, entry, policy


def read_packet(output_dir):
    """Return the pilot cold-reader result shape after bounded full validation."""
    payloads, header, _, _ = _read(output_dir)
    native = SimpleNamespace(**header["native"])
    order = SimpleNamespace(**header["orders"], array_schema=header["order_array_schema"])
    packages = SimpleNamespace(**header["packages"]) if header["packages"] is not None else None
    for name in header["missing_order_arrays"]:
        setattr(order, name, None)
    with np.load(io.BytesIO(payloads["arrays"]), allow_pickle=False, max_header_size=MAX_NPY_HEADER) as archive:
        arrays = {name: archive[name] for name in archive.files}
    for name, value in arrays.items():
        group, field = name.split("__")
        if group != "history":
            setattr({"native": native, "orders": order, "packages": packages}[group], field, value)
    order.packages, native.order_execution = packages, order
    history = FinancialObservationHistory(buffers={n.split("__")[1]: v for n, v in arrays.items()
        if n.startswith("history__")}, header=header["history_header"])
    return SimpleNamespace(native=native, observation_history=history)


def read_entry(output_dir) -> dict:
    return _read(output_dir)[2]


def read_policy(output_dir) -> dict:
    return _read(output_dir)[3]


def migrate_packet(old_pilot_dir, new_dir, store_dir, *, max_store_bytes=None):
    """Copy exact old NPZ/JSON bytes through the bounded reader; never replay."""
    payloads = {}
    for role, name, limit in (
        ("arrays", "buffers.npz", store.MAX_ENCODED), ("header", "buffer-header.json", store.MAX_DECODED),
        ("entry", "entry.json", store.MAX_DECODED), ("policy", "policy.json", store.MAX_DECODED)):
        remaining = store.MAX_DECODED - sum(map(len, payloads.values()))
        payloads[role] = store.read_file(old_pilot_dir, name, min(limit, remaining))
    entry = store.json_object(payloads["entry"])
    store.require(type(entry.get("request")) is str, "entry request string required")
    payloads["request"] = entry["request"].encode("utf-8")
    store.require(sum(map(len, payloads.values())) <= store.MAX_DECODED, "packet decoded budget exceeded")
    specs = _inspect_npz(payloads["arrays"])
    _check_payloads(payloads, specs)
    store.seal(new_dir, store_dir, payloads, specs, max_store_bytes=max_store_bytes)
