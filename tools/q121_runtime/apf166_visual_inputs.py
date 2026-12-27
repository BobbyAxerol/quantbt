"""Bounded Packet B cold inputs and lossless page admission, never rendering.

These are data adapters, not restored live/public/installed result instances.
Only the two retained N05 field manifests and installed FullCodec WFO graph
are supported. The original JSON is retained alongside the extracted facts.
Retained JSON and public DomainViews are immutable. Pandas view_data tables
are ephemeral adapters, not a fully immutable or live result object graph.
"""
from __future__ import annotations

import base64
from dataclasses import dataclass
import math
from pathlib import Path
import re
from types import MappingProxyType, SimpleNamespace
import zlib

from .campaign164_store import absolute, digest, json_object, read_file, require

ROOT = Path(__file__).absolute().parents[2]
MAX_MANIFEST = 64 * 1024
MAX_MEMBER = 256 * 1024
MAX_TOTAL = 1024 * 1024
MAX_WFO_RAW = 256 * 1024
ACCOUNT_TYPE = "quantbt.core.results.BacktestResultV2"
FINANCIAL_TYPE = "quantbt.backends.financial_replay_adapter.NativeFinancialReplayResult"
ACCOUNT_FIELDS = frozenset("closes diagnostics equity fees fills funding initial_capital leverage "
    "liquidated liquidation_bar margin metadata orders positions returns symbols trades".split())
WFO_FIELDS = frozenset("closes equity fills initial_capital leverage liquidated liquidation_bar "
    "metadata orders positions returns symbols".split())
ACTUAL_SOURCES = MappingProxyType({
    "account": (
        ".maturin/q121-16-8/attempt-001/night-n05-04/consumer-wheel/account-full-output/manifest.json",
        "b85540ae943a8a7c797a7bb0868db0839c887b93abf7253943050c32145621db"),
    "financial": (
        ".maturin/q121-16-8/attempt-001/night-n05-04/consumer-wheel/calendar_roll-full-output/manifest.json",
        "f4edc566bb9c363c1f589c1124fb94ab3dd800a6b76b6ac8d5fb52e7ba8b755c"),
    "wfo": (
        ".maturin/q121-16-8/attempt-001/runtime-actual-05/output-installed-wheel/public-01-manifest.json",
        "023eb3094ceb4b44061da750264fa111b639465a379e4bcb148f65583eeecab7"),
})


@dataclass(frozen=True)
class InputPin:
    path: str
    bytes: int
    sha256: str


@dataclass(frozen=True)
class ColdVisualInput:
    role: str
    result_type: str
    pins: tuple[InputPin, ...]
    retained: object
    view_data: object
    unavailable_roles: tuple[tuple[str, str], ...] = ()


def _hash(value):
    require(type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value), "invalid SHA256")
    return value


def _read(path, limit, expected):
    path = absolute(path)
    require(type(limit) is int and 0 < limit <= MAX_TOTAL, "input byte bound")
    raw = read_file(path.parent, path.name, limit)
    require(digest(raw) == _hash(expected), "input hash mismatch")
    return raw, InputPin(str(path), len(raw), expected)


def _json(raw):
    try:
        value = json_object(raw)
    except (RecursionError, UnicodeError) as error:
        raise ValueError("invalid bounded JSON") from error
    nodes = 0

    def check(item, depth):
        nonlocal nodes
        nodes += 1
        require(depth <= 64 and nodes <= 65536, "JSON depth/node bound")
        if type(item) is float:
            require(math.isfinite(item), "nonfinite JSON number")
        if type(item) is dict:
            require(not item.get("capture_errors") and not item.get("native_capture_errors"),
                    "incomplete producer capture")
            for child in item.values():
                check(child, depth + 1)
        elif type(item) is list:
            for child in item:
                check(child, depth + 1)
    check(value, 0)
    return value


def _member(root, value):
    require(type(value) is str and value and "\\" not in value and "\x00" not in value
            and ".." not in value.split("/"), "unsafe manifest member")
    path = Path(value)
    require((path.is_absolute() and path.parent == root) or value == path.name,
            "manifest member must be a sibling, not traversal or external input")
    require(re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", path.name)
            and path.name not in {".", ".."}, "unsafe manifest member")
    return root / path.name


def _retained_member(manifest_pin, value):
    """Resolve a relocated, already authenticated archive without opening its former path."""
    manifest = Path(manifest_pin.path)
    if type(value) is str and Path(value).is_absolute():
        for relative, expected in ACTUAL_SOURCES.values():
            if manifest_pin.sha256 != expected:
                continue
            # Only the workspace prefix may change. Keep the full packet directory,
            # the original manifest name and the sibling-only read and digest checks.
            member = Path(value)
            packet = Path(relative)
            if (manifest.parts[-len(packet.parts):] == packet.parts
                    and member.parent.parts[-len(packet.parent.parts):] == packet.parent.parts
                    and ".." not in member.parts and str(member) == value and "\\" not in value):
                return _member(manifest.parent, member.name)
    return _member(manifest.parent, value)


def _freeze(value):
    if type(value) is dict:
        return MappingProxyType({key: _freeze(item) for key, item in value.items()})
    if type(value) is list:
        return tuple(_freeze(item) for item in value)
    return value


def _array(value, unpack):
    import numpy as np

    shape, code = value.get("shape"), value.get("dtype")
    require(type(shape) is list and len(shape) <= 4 and all(type(n) is int and 0 <= n <= 65536
            for n in shape) and math.prod(shape) <= 65536, "array shape bound")
    if code == "|O":
        require(set(value) in ({"dtype", "shape", "items"},
                {"dtype", "dtype_description", "shape", "items"})
                and ("dtype_description" not in value or value["dtype_description"] == [["", "|O"]])
                and len(shape) == 1 and type(value["items"]) is list
                and len(value["items"]) == shape[0], "object array schema")
        # Object pointers are never restored from bytes; immutable plain values only.
        return tuple(unpack(item) for item in value["items"])
    require(type(code) is str and re.fullmatch(r"[<|>][biuf][1248]", code), "array dtype schema")
    dtype = np.dtype(code)
    require(dtype.str == code and not dtype.hasobject and dtype.itemsize <= 8
            and set(value) == {"dtype", "dtype_description", "shape", "order", "bytes_base64", "sha256"}
            and value["dtype_description"] == [["", code]] and value["order"] == "C",
            "numeric array schema")
    require(type(value["bytes_base64"]) is str and len(value["bytes_base64"]) <= MAX_MEMBER,
            "base64 bound")
    try:
        raw = base64.b64decode(value["bytes_base64"], validate=True)
    except ValueError as error:
        raise ValueError("invalid array base64") from error
    require(len(raw) == math.prod(shape) * dtype.itemsize and digest(raw) == _hash(value["sha256"]),
            "array hash/size mismatch")
    return np.frombuffer(raw, dtype=dtype).reshape(shape)


def _pandas(kind, value, unpack):
    import numpy as np
    import pandas as pd

    if kind in {"Index", "RangeIndex", "DatetimeIndex"}:
        require(set(value) == {"names", "dtype", "data"}, "index schema")
        names, data = unpack(value["names"]), unpack(value["data"])
        require(len(names) == 1, "single index name required")
        if kind == "DatetimeIndex":
            require(value["dtype"] == "datetime64[ns, UTC]", "UTC nanosecond index schema")
            ticks = [pd.Timestamp(item).value for item in data]
            require(all(t != np.iinfo(np.int64).min for t in ticks), "NaT observation clock")
            raw = np.asarray(ticks, dtype="<i8").tobytes()
            result = pd.DatetimeIndex(np.frombuffer(raw, dtype="datetime64[ns]"), tz="UTC", name=names[0])
            result.asi8.setflags(write=False)
            return result
        require(value["dtype"] in {"object", "int64"}, "index dtype schema")
        return pd.Index(data, dtype=value["dtype"], name=names[0])
    if kind == "Series":
        require(set(value) == {"name", "index", "dtype", "data"}, "series schema")
        return _series(unpack(value["data"]), value["dtype"], unpack(value["index"]),
                       unpack(value["name"]))
    require(kind == "DataFrame" and set(value) == {"index", "columns", "dtypes", "data"}, "frame schema")
    index, columns = unpack(value["index"]), unpack(value["columns"])
    require(not columns.has_duplicates and type(value["data"]) is list and type(value["dtypes"]) is list
            and len(columns) == len(value["data"]) == len(value["dtypes"]), "frame column alignment")
    result = pd.DataFrame({key: _series(unpack(data), dtype, index, key)
        for key, data, dtype in zip(columns, value["data"], value["dtypes"], strict=True)}, index=index, copy=False)
    result.columns = columns
    return result


def _series(data, dtype, index, name):
    import numpy as np
    import pandas as pd

    require(dtype in {"float64", "int64", "uint64", "uint32", "bool", "object", "datetime64[ns, UTC]"},
            "series dtype schema")
    require(len(data) == len(index), "series/index length mismatch")
    if dtype not in {"object", "datetime64[ns, UTC]"}:
        require(isinstance(data, np.ndarray) and data.ndim == 1
                and data.dtype.kind == np.dtype(dtype).kind and data.dtype.itemsize == np.dtype(dtype).itemsize,
                "declared series dtype disagrees with numeric buffer")
    result = pd.Series(data, index=index, dtype=dtype, name=name, copy=False)
    if result.dtype.kind != "O" and not isinstance(result.dtype, pd.DatetimeTZDtype):
        # Casts can allocate; freeze those numeric buffers too, not just the JSON bytes.
        raw = result.to_numpy().tobytes()
        result = pd.Series(np.frombuffer(raw, dtype=result.dtype), index=index, name=name, copy=False)
    else:
        result.to_numpy(copy=False).setflags(write=False)
    return result


def _plain(value):
    import pandas as pd

    if type(value) is list:
        return tuple(_plain(item) for item in value)
    if type(value) is not dict:
        return value
    if "dtype_description" in value or "dtype" in value and "shape" in value:
        return _array(value, _plain)
    if "type" in value:
        kind = value["type"]
        if kind == "Timestamp":
            require(set(value) == {"type", "iso8601"} and type(value["iso8601"]) is str,
                    "timestamp schema")
            return pd.Timestamp(value["iso8601"])
        require(kind in {"Index", "RangeIndex", "DatetimeIndex", "Series", "DataFrame"},
                "unsupported cold data type")
        return _pandas(kind, {k: v for k, v in value.items() if k != "type"}, _plain)
    if "native_type" in value:
        require(set(value) == {"native_type", "native_fields", "native_capture_errors"}
                and value["native_type"] in {"_quantbt_native.FinancialReplayOutputCore",
                    "_quantbt_native.OrderExecutionOutputCore"}
                and value["native_capture_errors"] == {} and type(value["native_fields"]) is dict,
                "native snapshot schema")
        return SimpleNamespace(**{key: _plain(item) for key, item in value["native_fields"].items()})
    if "nonfinite" in value:
        require(set(value) == {"nonfinite"} and value["nonfinite"] in {"nan", "inf", "-inf"},
                "nonfinite leaf schema")
        return float(value["nonfinite"])
    return {key: _plain(item) for key, item in value.items()}


@dataclass(frozen=True)
class CalendarViewData:
    metadata: object
    native: object

    def summary(self):
        """Copy the supported public summary fields; no valuation or metrics."""
        n, m = self.native, self.metadata
        result = dict(financial_contract="native_currency_v1", nav=n.nav,
            collateral_adjusted_value=n.collateral_adjusted_value, financial_status=n.status,
            lifecycle_status=n.lifecycle_status, carry_events=n.carry_visited,
            carry_shortfalls=n.carry_shortfalls, carry_rejected=n.carry_rejected,
            outstanding=list(n.carry_outstanding), performance_status=m["performance_status"])
        if "funding_entitlement_policy" in m:
            result["funding_entitlement_policy"] = m["funding_entitlement_policy"]
        if m.get("product_schema") is not None:
            valid = n.product_risk_valid.tolist()
            result.update(product_status=list(n.product_status),
                product_profile_metadata=n.product_profile_metadata.reshape(-1, 9).tolist(),
                product_profile_strike=n.product_profile_strike.tolist(),
                instrument_units=[list(row) for row in m["instrument_units"]],
                product_risk_as_of=n.product_risk_as_of, product_risk_event_id=n.product_risk_event_id,
                product_risk_base_nav=n.product_risk_base_nav,
                product_pending_claims=n.product_pending_claims.reshape(-1, 8).tolist(),
                product_risk_metadata=n.product_risk_metadata.reshape(-1, 3).tolist(),
                product_risk_values=[[float(v) if ok else None for v in row]
                    for row, ok in zip(n.product_risk_values.reshape(-1, 2), valid, strict=True)],
                product_risk_valid=valid, product_scenario_ids=n.product_scenario_ids.tolist(),
                product_scenario_nav=[float(v) if ok else None for v, ok in zip(
                    n.product_scenario_values, n.product_scenario_valid, strict=True)],
                product_basis_keys=n.product_basis_keys.reshape(-1, 2).tolist(),
                product_trade_basis=n.product_trade_basis.tolist())
        if m.get("order_schema") is not None:
            orders = n.order_execution
            result["orders"] = dict(schema_version=orders.schema_version, profile_revision=orders.profile_revision,
                order_count=orders.order_count, command_count=orders.command_count,
                report_count=orders.report_count, original_fill_count=orders.original_fill_count,
                correction_count=orders.correction_count, rejected_command_count=orders.rejected_count,
                report_detail_status="AVAILABLE" if orders.reports_available else "OMITTED_BY_RETENTION",
                completion_unit_policy="DECLARED_DEMAND_UNIT_NOT_SUM_OF_MIXED_LEGS")
        return result


def read_field_input(path, *, manifest_sha256):
    path = absolute(path)
    raw, pin = _read(path, MAX_MANIFEST, manifest_sha256)
    manifest = _json(raw)
    require(set(manifest) == {"result_type", "fields", "errors", "status"}
            and manifest["errors"] == {} and manifest["status"] == "FULL_OUTPUT_RETAINED",
            "field manifest schema/status")
    kind = manifest["result_type"]
    require(kind in {ACCOUNT_TYPE, FINANCIAL_TYPE} and type(manifest["fields"]) is dict,
            "unsupported result schema")
    expected = ACCOUNT_FIELDS if kind == ACCOUNT_TYPE else {"metadata", "native", "observation_history"}
    require(set(manifest["fields"]) == expected, "missing/mismatched result field schema")
    pins, retained, names, total = [pin], {}, set(), len(raw)
    for name, ref in manifest["fields"].items():
        require(type(ref) is dict and set(ref) == {"path", "sha256"}, "field reference schema")
        member = _retained_member(pin, ref["path"])
        require(member.name not in names and member != path, "duplicate/self manifest member")
        names.add(member.name)
        data, member_pin = _read(member, min(MAX_MEMBER, MAX_TOTAL - total), ref["sha256"])
        total += len(data)
        field = _json(data)
        require(set(field) == {"field", "value"} and field["field"] == name, "field envelope schema")
        retained[name] = field["value"]
        pins.append(member_pin)
    fields = {name: _plain(value) for name, value in retained.items()}
    require(type(fields["metadata"]) is dict, "metadata mapping required")
    unavailable = ()
    if kind == ACCOUNT_TYPE:
        import pandas as pd

        require(isinstance(fields["equity"], pd.Series) and isinstance(fields["equity"].index, pd.DatetimeIndex),
                "retained account equity schema")
        for name in ("returns", "positions", "closes"):
            require(isinstance(fields[name], pd.Series if name == "returns" else pd.DataFrame)
                    and fields[name].index.equals(fields["equity"].index), "account path alignment")
        require(type(fields["initial_capital"]) in {int, float} and fields["initial_capital"] > 0,
                "explicit positive account baseline required")
        view_data = SimpleNamespace(**fields)
        role = "account"
    else:
        require(fields["metadata"].get("financial_contract") == "native_currency_v1"
                and type(retained["native"]) is dict
                and retained["native"].get("native_type") == "_quantbt_native.FinancialReplayOutputCore"
                and type(getattr(fields["native"], "schema_version", None)) is int
                and fields["native"].schema_version == 1, "financial schema mismatch")
        require(fields["metadata"].get("family") == "calendar_spread"
                and all(type(fields["metadata"].get(key)) is int and fields["metadata"][key] == 1
                    for key in ("family_schema", "product_schema", "order_schema")),
                "retained calendar family/product/order schema mismatch")
        required = {"nav", "collateral_adjusted_value", "status", "lifecycle_status", "carry_visited",
            "carry_shortfalls", "carry_rejected", "carry_outstanding", "balance_keys", "balance_counts",
            "position_keys", "position_lots", "valuation_issues", "order_execution", "product_status",
            "product_profile_metadata", "product_profile_strike", "product_risk_valid", "product_risk_as_of",
            "product_risk_event_id", "product_risk_base_nav", "product_pending_claims", "product_risk_metadata",
            "product_risk_values", "product_scenario_ids", "product_scenario_values", "product_scenario_valid",
            "product_basis_keys", "product_trade_basis"}
        native = fields["native"]
        require(required <= vars(native).keys() and "performance_status" in fields["metadata"],
                "missing financial snapshot fields")
        import numpy as np

        for key, counts, width in (("balance_keys", "balance_counts", 7), ("position_keys", "position_lots", 1)):
            left, right = getattr(native, key), getattr(native, counts)
            require(isinstance(left, np.ndarray) and isinstance(right, np.ndarray)
                    and left.dtype.kind in "iu" and right.dtype.kind in "iu" and left.size % 2 == 0
                    and right.size == left.size // 2 * width, "financial snapshot array alignment")
        unsupported = [key for key in ("risk_schema", "liquidity_schema", "package_schema", "algorithm_schema",
            "business_response_schema") if fields["metadata"].get(key) is not None]
        if fields["observation_history"] is not None:
            unsupported.append("observation_history")
        orders = getattr(fields["native"], "order_execution", None)
        order_fields = {"schema_version", "profile_revision", "order_count", "command_count", "report_count",
            "original_fill_count", "correction_count", "rejected_count", "reports_available"}
        require(type(orders) is SimpleNamespace and order_fields <= vars(orders).keys()
                and type(orders.schema_version) is int and orders.schema_version == 1,
                "retained order snapshot schema mismatch")
        for key in ("liquidity", "packages", "algorithms"):
            if orders is not None and getattr(orders, key, None) is not None:
                unsupported.append("order_execution." + key)
        view_data = CalendarViewData(fields["metadata"], fields["native"]) if not unsupported else None
        if unsupported:
            unavailable = (("financial", "Unsupported retained summary roles: " + ", ".join(unsupported)),)
        role = "financial"
    return ColdVisualInput(role, kind, tuple(pins), _freeze(dict(manifest=manifest, fields=retained)),
                           view_data, unavailable)


class _WfoGraph:
    """Index inert FullCodec nodes; extract only closed data/table types."""

    def __init__(self, root):
        self.nodes, refs, self.active, self.visits = {}, set(), set(), 0
        self.array_bytes = 0
        known = {"builtins.dict", "builtins.list", "builtins.tuple", "numpy.ndarray",
            "pandas.core.frame.DataFrame", "pandas.core.series.Series", "pandas.core.indexes.base.Index",
            "pandas.core.indexes.range.RangeIndex", "pandas.core.indexes.datetimes.DatetimeIndex",
            "quantbt.core.types.BacktestResult", "quantbt.walkforward.WalkForwardResult",
            "quantbt.walkforward.WalkForwardFold"}

        def visit(value):
            if type(value) is list:
                for item in value:
                    visit(item)
            elif type(value) is dict:
                if "$ref" in value:
                    require(set(value) == {"$ref"} and type(value["$ref"]) is str, "graph reference schema")
                    refs.add(value["$ref"])
                elif "$id" in value:
                    key = value["$id"]
                    require(set(value) == {"$id", "type", "value"} and type(key) is str
                            and re.fullmatch(r"[0-9]{1,5}", key) and key not in self.nodes
                            and value["type"] in known and type(value["value"]) is dict,
                            "graph node/type schema")
                    self.nodes[key] = value
                elif "type" in value:
                    require(value["type"] == "Timestamp" and set(value) == {"type", "iso8601"},
                            "unsupported graph leaf schema")
                for child in value.values():
                    visit(child)
        visit(root)
        require(refs <= self.nodes.keys(), "dangling graph reference")

    def node(self, value):
        return self.nodes[value["$ref"]] if type(value) is dict and "$ref" in value else value

    def mapping(self, value):
        node = self.node(value)
        require(type(node) is dict and node.get("type") == "builtins.dict"
                and set(node["value"]) == {"items"} and type(node["value"]["items"]) is list,
                "graph mapping schema")
        result = {}
        for pair in node["value"]["items"]:
            require(type(pair) is list and len(pair) == 2 and type(pair[0]) is str
                    and pair[0] not in result, "graph mapping key schema")
            result[pair[0]] = pair[1]
        return result

    def unpack(self, value):
        self.visits += 1
        require(self.visits <= 65536 and len(self.active) <= 64, "extracted graph depth/node bound")
        node = self.node(value)
        if type(node) is not dict or "$id" not in node:
            return _plain(node)
        key, kind, data = node["$id"], node["type"], node["value"]
        require(key not in self.active, "cycle in extracted view data")
        self.active.add(key)
        try:
            if kind == "builtins.dict":
                return {name: self.unpack(item) for name, item in self.mapping(node).items()}
            if kind in {"builtins.list", "builtins.tuple"}:
                require(set(data) == {"items"} and type(data["items"]) is list, "graph sequence schema")
                return tuple(self.unpack(item) for item in data["items"])
            if kind == "numpy.ndarray":
                result = _array(data, self.unpack)
                self.array_bytes += result.nbytes if hasattr(result, "nbytes") else 8 * len(result)
                require(self.array_bytes <= MAX_TOTAL, "extracted array byte bound")
                return result
            short = kind.rsplit(".", 1)[-1]
            if short in {"DataFrame", "Series"}:
                require("attrs" in data and "extension_metadata" in data, "graph pandas schema")
                extension = data["extension_metadata"]
                require(extension is None or type(extension) is list and all(v is None for v in extension),
                        "unsupported pandas extension schema")
                projected = {name: item for name, item in data.items() if name not in {"attrs", "extension_metadata"}}
                result = _pandas(short, projected, self.unpack)
                result.attrs = self.unpack(data["attrs"])
                return result
            if short in {"Index", "RangeIndex"}:
                return _pandas(short, data, self.unpack)
            raise ValueError("unsupported extracted graph type: " + kind)
        finally:
            self.active.remove(key)


def read_wfo_input(path, *, manifest_sha256):
    path = absolute(path)
    encoded, pin = _read(path, MAX_MANIFEST, manifest_sha256)
    manifest = _json(encoded)
    require(set(manifest) == {"path", "sha256", "raw_sha256", "raw_bytes", "packed_bytes",
            "readback_bytes_verified", "status"} and manifest["status"] == "FULL_OUTPUT_RETAINED"
            and manifest["readback_bytes_verified"] is True, "WFO manifest schema/status")
    for key in ("raw_bytes", "packed_bytes"):
        require(type(manifest[key]) is int and 0 < manifest[key] <= MAX_WFO_RAW, "WFO byte bound")
    packed, member_pin = _read(_retained_member(pin, manifest["path"]), manifest["packed_bytes"], manifest["sha256"])
    require(len(packed) == manifest["packed_bytes"], "WFO packed size mismatch")
    decoder = zlib.decompressobj(16 + zlib.MAX_WBITS)
    try:
        raw = decoder.decompress(packed, manifest["raw_bytes"] + 1)
    except zlib.error as error:
        raise ValueError("corrupt WFO gzip") from error
    require(len(raw) == manifest["raw_bytes"] and decoder.eof and not decoder.unused_data
            and not decoder.unconsumed_tail, "WFO gzip truncated/trailing/size mismatch")
    require(digest(raw) == _hash(manifest["raw_sha256"]), "WFO raw hash mismatch")
    root = _json(raw)
    require(root.get("type") == "quantbt.core.types.BacktestResult" and "$id" in root
            and type(root.get("value")) is dict and set(root["value"]) == WFO_FIELDS, "WFO result schema")
    graph = _WfoGraph(root)
    metadata = graph.mapping(root["value"]["metadata"])
    require("walk_forward" in metadata, "missing WFO metadata schema")
    wf = graph.mapping(metadata["walk_forward"])
    selection = graph.unpack(wf["fold_selection_table"]) if "fold_selection_table" in wf else None
    if selection is not None:
        import pandas as pd

        require(isinstance(selection, pd.DataFrame) and "fold_id" in selection
                and not selection["fold_id"].isna().any() and not selection["fold_id"].duplicated().any(),
                "fold selection schema/identities")
    # Preserve every source node; only extract the fields consumed by the public WFO view.
    extracted = {key: graph.unpack(wf[key]) for key in ("optimization_mode", "optimization_schedule",
        "causality_claim", "signal_causality_scope", "full_sample_used_for_selection",
        "oos_used_for_selection", "report_scope") if key in wf}
    if selection is not None:
        extracted["fold_selection_table"] = selection
    view_metadata = {key: graph.unpack(metadata[key]) for key in ("engine_id", "backend") if key in metadata}
    view_metadata["walk_forward"] = extracted
    missing = (("rq", "Authorized ResearchDecisionReport not supplied"),
               ("scope_account", "No canonical continuous-account scope baseline handoff"))
    if selection is None or selection.empty:
        missing += (("fold_selection_table", "Original populated fold table not retained"),)
    view_data = SimpleNamespace(metadata=view_metadata) if selection is not None and not selection.empty else None
    return ColdVisualInput("wfo", root["type"], (pin, member_pin),
        _freeze(dict(manifest=manifest, graph=root)), view_data, missing)


def read_actual_inputs(root=ROOT):
    """Explicit, pinned reads of the three retained roles; no import-time I/O."""
    return tuple((read_wfo_input if role == "wfo" else read_field_input)(
        Path(root) / path, manifest_sha256=sha) for role, (path, sha) in ACTUAL_SOURCES.items())


def build_input_view(source, *, preset=None):
    """Use real cold public builders; no renderer, engine or report reduction."""
    require(source.view_data is not None, "input role unavailable: " + repr(source.unavailable_roles))
    preset = preset or source.role
    allowed = {"account": {"account", "portfolio"}, "financial": {"financial", "replay"}, "wfo": {"wfo"}}
    require(preset in allowed[source.role], "preset does not match retained actual input role")
    from quantbt.viz.domain_views import build_domain_view

    return build_domain_view(source.view_data, preset=preset, scope="auto")


@dataclass(frozen=True)
class VisualRequest:
    role: str
    preset: str
    source: ColdVisualInput | None
    unavailable_reason: str = ""


@dataclass(frozen=True)
class PlannedView:
    request: VisualRequest
    status: str
    reason: str
    canvas: tuple[int, int]
    theme: str
    view: object
    pages: tuple


@dataclass(frozen=True)
class VisualPlan:
    rows: tuple[PlannedView, ...]
    figure_count: int
    export_count: int
    figure_limit: int
    within_figure_limit: bool
    all_inputs_available: bool
    formats: tuple[str, ...]
    canvas_dpi: int = 100
    export_dpi: int = 150
    runtime_identity: str = "UNVERIFIED_SOURCE_PLAN_NOT_RENDER_CERTIFICATION"


def plan_visual_inputs(requests, *, canvases=((1440, 1000), (720, 1100)),
                       themes=("light", "dark"), formats=("png", "svg", "pdf"), figure_limit=24):
    """Count real paginator pages; over-budget plans retain every page/role."""
    from quantbt.viz.domain_layout import plan_pages

    require(type(figure_limit) is int and figure_limit > 0, "positive figure ceiling required")
    require(canvases and len(canvases) <= 8 and themes and len(themes) == len(set(themes))
            and set(themes) <= {"light", "dark"} and formats and len(formats) == len(set(formats))
            and set(formats) <= {"png", "svg", "pdf"}, "bounded visual roster required")
    requests = tuple(requests)
    require(0 < len(requests) <= 12, "bounded input request roster required")
    rows = []
    for request in requests:
        require(request.role and (request.source is not None or request.unavailable_reason),
                "missing input needs explicit reason")
        source = request.source
        require(source is None or request.role == source.role, "request data role differs from retained source")
        view = build_input_view(source, preset=request.preset) if source is not None and source.view_data is not None else None
        reason = request.unavailable_reason if source is None else repr(source.unavailable_roles) if view is None else ""
        for canvas in canvases:
            require(type(canvas) is tuple and len(canvas) == 2
                    and all(type(n) is int and 600 <= n <= 4000 for n in canvas), "bounded canvas required")
            pages = plan_pages(view, tuple(n / 100 for n in canvas)) if view is not None else ()
            for theme in themes:
                rows.append(PlannedView(request, "INPUT_MISSING" if source is None else
                    "ROLE_UNAVAILABLE" if view is None else "COLD_VIEW_READY", reason, canvas, theme, view, pages))
    figures = sum(len(row.pages) for row in rows)
    return VisualPlan(tuple(rows), figures, figures * len(formats), figure_limit,
        figures <= figure_limit, all(row.view is not None for row in rows), tuple(formats))
