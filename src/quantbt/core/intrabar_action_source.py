"""Immutable native campaign membership, separate from position-episode facts."""
from dataclasses import dataclass, field
import hashlib
import json
import pickle

import numpy as np

from .intrabar_outcome_source import IntrabarOutcomeSourceV1
from .outcome_source import OutcomeInvalid


SCHEMA = "quantbt.intrabar.action_membership.v1"
POLICY = "single_campaign_synchronous_v1"
CLOSURE = "native_flat_fill_no_async_obligations_v1"
PROFILE = "modeled_ohlc_full_eligible_single_campaign_v1"
_HEADER = {"schema", "policy", "closure", "event_count", "retained_rows", "dropped_rows", "invalid"}


def _identity(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def terminal_identity(terminal, width):
    if terminal is None:
        return _identity(None)
    names = {"active", "initial_lots", "remaining_lots", "runner_initial_lots",
             "unfilled_target_lots", "active_target_lots", "target_prices"}
    if type(terminal) is not dict or set(terminal) != names or type(terminal["active"]) is not bool:
        raise OutcomeInvalid("exact native campaign terminal fields required")
    value = {"active": terminal["active"]}
    for name in ("initial_lots", "remaining_lots", "runner_initial_lots"):
        number = terminal[name]
        if type(number) is not int or not 0 <= number <= (1 << 63) - 1:
            raise OutcomeInvalid("exact native campaign terminal lots required")
        value[name] = number
    for name in ("unfilled_target_lots", "active_target_lots", "target_prices"):
        array = terminal[name]
        dtype = np.dtype("float64" if name == "target_prices" else "int64")
        if (type(array) is not np.ndarray or array.dtype != dtype or array.shape != (width,)
                or not np.isfinite(array).all() or (array < 0).any()
                or (name == "target_prices" and (array <= 0).any())):
            raise OutcomeInvalid("exact native campaign terminal target arrays required")
        value[name] = dict(dtype=array.dtype.str, bytes=array.tobytes().hex())
    if (terminal["initial_lots"] == 0 or terminal["remaining_lots"] > terminal["initial_lots"]
            or terminal["runner_initial_lots"] > terminal["initial_lots"]
            or any(int(v) > terminal["initial_lots"] for v in terminal["unfilled_target_lots"])
            or sum(map(int, terminal["active_target_lots"])) > terminal["remaining_lots"]
            or (terminal["active_target_lots"] > terminal["unfilled_target_lots"]).any()):
        raise OutcomeInvalid("native campaign terminal commitments exceed actual entry")
    if (not terminal["active"] and (terminal["remaining_lots"] != 0 or terminal["active_target_lots"].any())):
        raise OutcomeInvalid("closed native campaign cannot retain working quantities")
    return _identity(value)


@dataclass(frozen=True, slots=True, kw_only=True)
class IntrabarActionSourceV1:
    parent_result_identity: str
    request_fingerprint: str
    terminal_fingerprint: str
    terminal_state_identity: str
    target_count: int
    event_count: int
    retained_rows: int
    dropped_rows: int
    invalid: bool
    action_data: bytes
    schema: str = SCHEMA
    policy: str = POLICY
    closure: str = CLOSURE
    result_identity: str = field(init=False)

    def __post_init__(self):
        if (self.schema, self.policy, self.closure) != (SCHEMA, POLICY, CLOSURE):
            raise OutcomeInvalid("unsupported native action membership policy")
        for name in ("parent_result_identity", "request_fingerprint", "terminal_fingerprint", "terminal_state_identity"):
            if type(getattr(self, name)) is not str or not getattr(self, name).strip():
                raise OutcomeInvalid("explicit native action source identity required")
        for name in ("target_count", "event_count", "retained_rows", "dropped_rows"):
            value = getattr(self, name)
            if type(value) is not int or not 0 <= value <= (1 << 64) - 1:
                raise OutcomeInvalid("exact native action counts required")
        if not 1 <= self.target_count <= 64 or self.retained_rows + self.dropped_rows != self.event_count:
            raise OutcomeInvalid("native action membership coverage mismatch")
        if type(self.invalid) is not bool or type(self.action_data) is not bytes or len(self.action_data) != self.retained_rows * 8:
            raise OutcomeInvalid("immutable exact uint64 native action bytes required")
        object.__setattr__(self, "result_identity", _identity(self.to_metadata()))

    def action_ids(self):
        return np.frombuffer(self.action_data, dtype="<u8")

    def to_metadata(self):
        value = {name: getattr(self, name) for name in self.__dataclass_fields__ if name not in {"action_data", "result_identity"}}
        value.update(action_data_sha256=hashlib.sha256(self.action_data).hexdigest(), fact_bytes=len(self.action_data))
        if hasattr(self, "result_identity"):
            value["result_identity"] = self.result_identity
        return value


@dataclass(frozen=True, slots=True, kw_only=True)
class InvalidIntrabarActionSourceV1:
    parent_result_identity: str
    request_fingerprint: str
    terminal_fingerprint: str
    reason: str
    raw_sidecar_pickle: bytes

    def __post_init__(self):
        if (any(type(getattr(self, name)) is not str or not getattr(self, name) for name in
                ("parent_result_identity", "request_fingerprint", "terminal_fingerprint", "reason"))
                or type(self.raw_sidecar_pickle) is not bytes):
            raise OutcomeInvalid("immutable native action failure capture required")

    def to_metadata(self):
        return dict(schema="quantbt.intrabar.action_failure.v1", parent_result_identity=self.parent_result_identity,
            request_fingerprint=self.request_fingerprint, terminal_fingerprint=self.terminal_fingerprint,
            reason=self.reason, raw_sidecar_bytes=len(self.raw_sidecar_pickle),
            raw_sidecar_sha256=hashlib.sha256(self.raw_sidecar_pickle).hexdigest(),
            status="invalid", raw_format="trusted-native-output-pickle-no-automatic-decoder")


def capture_intrabar_action_failure(*, payload, source, error):
    """Preserve received sidecar bytes; no pickle reader or financial fallback."""
    raw = {key: payload[key] for key in ("executed_action_membership_v1", "executed_action_ids_u64") if key in payload}
    return InvalidIntrabarActionSourceV1(parent_result_identity=source.result_identity,
        request_fingerprint=source.request_fingerprint, terminal_fingerprint=source.terminal_fingerprint,
        reason=str(error), raw_sidecar_pickle=pickle.dumps(raw, protocol=5))


def attach_intrabar_action_source(*, payload, result, source):
    """Keep valid account/episode authority when only optional membership fails."""
    if {"intrabar_action_source_v1", "intrabar_action_invalid_v1"}.intersection(result.metadata):
        raise OutcomeInvalid("native action authority is already attached")
    try:
        action = build_intrabar_action_source(payload=payload, result=result, source=source)
    except OutcomeInvalid as error:
        result.metadata["intrabar_action_invalid_v1"] = capture_intrabar_action_failure(payload=payload, source=source, error=error)
    else:
        if action is not None:
            result.metadata["intrabar_action_source_v1"] = action


def build_intrabar_action_source(*, payload, result, source):
    header = payload.get("executed_action_membership_v1")
    if header is None:
        if "executed_action_ids_u64" in payload:
            raise OutcomeInvalid("native action IDs lack a membership header")
        return None
    if type(source) is not IntrabarOutcomeSourceV1:
        raise OutcomeInvalid("native action membership requires its executed-outcome source")
    if (type(header) is not dict or set(header) != _HEADER or payload.get("output_profile") != "audit"
            or payload.get("multi_tp_policy_id") != "intrabar_multi_tp_v1"):
        raise OutcomeInvalid("exact native multi-TP audit membership header required")
    for key in ("event_count", "retained_rows", "dropped_rows", "invalid"):
        if type(header[key]) is not type(getattr(source, key)) or header[key] != getattr(source, key):
            raise OutcomeInvalid("native membership and outcome coverage differ")
    array = payload.get("executed_action_ids_u64")
    if (type(array) is not np.ndarray or array.dtype != np.dtype("uint64")
            or array.shape != (source.retained_rows,) or not array.flags.aligned):
        raise OutcomeInvalid("native action IDs require exact aligned uint64 vector; no casting")
    metadata = result.metadata
    if metadata.get("multi_tp_execution_profile") != PROFILE:
        raise OutcomeInvalid("native action membership requires the synchronous campaign profile")
    width = metadata.get("multi_tp_target_count")
    return IntrabarActionSourceV1(parent_result_identity=source.result_identity,
        request_fingerprint=source.request_fingerprint, terminal_fingerprint=source.terminal_fingerprint,
        terminal_state_identity=terminal_identity(metadata.get("multi_tp_terminal"), width), target_count=width,
        action_data=np.ascontiguousarray(array, dtype="<u8").tobytes(), **header)
