"""Typed preparation plan joining one V2 market and instrument registry."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
from typing import Mapping, Optional

from .event_contracts import EVENT_LIFECYCLE_V2_NEXT_BAR_CLOSE, reject_retired_event_contract
from .instrument_registry_v2 import InstrumentRegistryV2
from .market_calendar_v2 import PreparedMarketHandleV2


PREPARED_EXECUTION_V2_SCHEMA = "prepared-execution-v2"


@dataclass(frozen=True, slots=True)
class PreparedExecutionPlanV2:
    """Immutable compatibility-checked execution request preparation.

    This is intentionally a preparation contract, not another engine.  Current
    public endpoints may lower it through legacy adapters while later Rust
    phases can consume the same fingerprints without reconstructing Python
    state or inferring constraints independently.
    """

    market: PreparedMarketHandleV2
    instruments: InstrumentRegistryV2
    account_contract: str
    timing_contract: str
    execution_model: Mapping[str, object]
    metric_contract: str
    fingerprint: str
    boundary_json: Optional[str] = None

    def __setstate__(self, state):
        from ..contracts._shared import ContractError, strict_json

        if not isinstance(state, (list, tuple)) or len(state) not in (7, 8):
            raise ContractError("SCHEMA_VERSION_MISMATCH", "prepared_plan_pickle", "expected trusted legacy7 or current8 field state")
        names = ("market", "instruments", "account_contract", "timing_contract", "execution_model",
                 "metric_contract", "fingerprint", "boundary_json")
        for name, value in zip(names, state):
            object.__setattr__(self, name, value)
        if len(state) == 7:
            object.__setattr__(self, "boundary_json", None)
        if self.boundary_json is not None:
            value = strict_json(self.boundary_json)
            if not isinstance(value, dict) or value.get("schema") != "quantbt.preparation_boundary.v1":
                raise ContractError("SCHEMA_VERSION_MISMATCH", "boundary_json", "unknown prepared boundary schema")

    def __reduce_ex__(self, protocol):
        if self.boundary_json is not None:
            return (_restore_canonical_plan_v1, (self.__getstate__(),))
        return object.__reduce_ex__(self, protocol)

    def require_open(self) -> None:
        self.market.require_open()

    def metadata(self) -> dict[str, object]:
        self.require_open()
        return {
            "schema": PREPARED_EXECUTION_V2_SCHEMA,
            "fingerprint": self.fingerprint,
            "market_fingerprint": self.market.fingerprint,
            "instrument_fingerprint": self.instruments.fingerprint,
            "account_contract": self.account_contract,
            "timing_contract": self.timing_contract,
            "execution_model": dict(self.execution_model),
            "metric_contract": self.metric_contract,
            **({"boundary": json.loads(self.boundary_json)} if self.boundary_json is not None else {}),
        }


def prepare_execution_plan_v2(
    *,
    market: PreparedMarketHandleV2,
    instruments: InstrumentRegistryV2,
    account_contract: str = "linear_gross_cross_v1",
    timing_contract: str = EVENT_LIFECYCLE_V2_NEXT_BAR_CLOSE,
    execution_model: Optional[Mapping[str, object]] = None,
    metric_contract: str = "standard_daily_v2",
    catalog=None,
    boundary_handshake=None,
    native_module=None,
) -> PreparedExecutionPlanV2:
    """Bind V2 handles only when their canonical symbol layouts match exactly."""
    reject_retired_event_contract(timing_contract)
    market.require_open()
    if market.symbols != instruments.symbols:
        raise ValueError(
            "prepared execution plan market/instrument symbols differ: "
            f"market={market.symbols} instruments={instruments.symbols}"
        )
    from ..contracts.preparation import qualify_plan_boundary

    boundary = qualify_plan_boundary(market, instruments, account_contract=account_contract, catalog=catalog)
    if boundary_handshake is not None:
        from ..contracts.compatibility import BoundaryHandshakeV1, require_native_boundary

        if not isinstance(boundary_handshake, BoundaryHandshakeV1):
            raise ValueError("boundary_handshake must be BoundaryHandshakeV1")
        require_native_boundary(boundary_handshake, native_module)
        boundary["native_handshake"] = boundary_handshake.fingerprint
        from ..contracts._shared import content_digest

        boundary.pop("fingerprint", None)
        boundary["fingerprint"] = content_digest(boundary)
    elif native_module is not None:
        raise ValueError("native_module requires an explicit boundary_handshake")
    execution = dict(execution_model or {})
    payload = {
        "schema": PREPARED_EXECUTION_V2_SCHEMA,
        "market": market.fingerprint,
        "instruments": instruments.fingerprint,
        "account_contract": str(account_contract),
        "timing_contract": str(timing_contract),
        "execution_model": execution,
        "metric_contract": str(metric_contract),
    }
    if boundary:
        payload["boundary"] = boundary
    fingerprint = sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")).hexdigest()
    return PreparedExecutionPlanV2(
        market=market,
        instruments=instruments,
        account_contract=str(account_contract),
        timing_contract=str(timing_contract),
        execution_model=execution,
        metric_contract=str(metric_contract),
        fingerprint=fingerprint,
        boundary_json=json.dumps(boundary, sort_keys=True, separators=(",", ":"), allow_nan=False) if boundary else None,
    )


__all__ = [
    "PREPARED_EXECUTION_V2_SCHEMA",
    "PreparedExecutionPlanV2",
    "prepare_execution_plan_v2",
]


def _restore_canonical_plan_v1(state):
    plan = object.__new__(PreparedExecutionPlanV2)
    plan.__setstate__(state)
    return plan
