"""Immutable financial binding for the existing prepared intrabar consumer."""
from dataclasses import asdict, dataclass
import hashlib
import json
from numbers import Real

import pandas as pd


def _funding_config_identity(value):
    if isinstance(value, pd.Series):
        hashed = pd.util.hash_pandas_object(value, index=True).to_numpy().tobytes()
        return {"kind": "series", "dtype": str(value.dtype), "index_dtype": str(value.index.dtype),
                "length": len(value), "sha256": hashlib.sha256(hashed).hexdigest()}
    if isinstance(value, dict):
        return {str(key): _funding_config_identity(item) for key, item in value.items()}
    if isinstance(value, Real):
        return float(value)
    raise TypeError("prepared funding config requires a scalar, Series or symbol mapping")


@dataclass(frozen=True, slots=True)
class IntrabarPreparedProfileV2:
    encoded: bytes

    def __post_init__(self):
        if type(self.encoded) is not bytes:
            raise TypeError("immutable intrabar profile bytes required")
        payload = json.loads(self.encoded)
        if not isinstance(payload, dict) or payload.get("schema") != "quantbt.intrabar.prepared_financial.v2":
            raise ValueError("unsupported prepared intrabar financial profile")

    @property
    def signature(self):
        return hashlib.sha256(self.encoded).hexdigest()

    def to_metadata(self):
        payload = json.loads(self.encoded)
        payload["prepared_signature"] = self.signature
        return payload


def bind_intrabar_profile_v2(*, config, market_signature, bar_timestamp_semantics,
                            symbol, contract, execution_kwargs, contract_size,
                            session_policy, session_tape):
    payload = {
        "schema": "quantbt.intrabar.prepared_financial.v2",
        "mode": config.mode, "backend": config.backend, "symbol": symbol,
        "account": asdict(config.account), "execution": asdict(config.execution),
        "fee_rate": config.v2_fee_rate, "contract_size": contract_size,
        "intrabar": dict(execution_kwargs), "execution_contract": contract.to_metadata(),
        "data_signature": market_signature, "bar_timestamp_semantics": bar_timestamp_semantics,
        "use_funding": bool(config.use_funding),
        "preparation_config": {
            "funding": _funding_config_identity(config.funding_rate) if config.use_funding else None,
            "bar_timestamp_semantics": config.metadata.get("bar_timestamp_semantics", "close"),
            "source_timezone": config.metadata.get("source_timezone"),
            "missing_funding_policy": config.metadata.get("missing_funding_policy", "raise"),
        },
        "session_policy": None if session_policy is None else session_policy.to_metadata(),
        "session_tape_signature": None if session_tape is None else session_tape.signature,
    }
    if contract.engine_id=='intrabar_bracket_chronological_v1':
        from ..core.quantity_request import REQUESTED_QUANTITY_RULE_V2
        payload['requested_quantity_rule_v2']=REQUESTED_QUANTITY_RULE_V2
    return IntrabarPreparedProfileV2(json.dumps(payload, sort_keys=True, separators=(",", ":"),
        default=str, allow_nan=False).encode("utf-8"))
