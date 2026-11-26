"""Explicit OHLCV model selection for the existing execution owners."""
from __future__ import annotations

from ..core.event_chronology_contract import ChronologicalOHLCV1
from ..core.close_ingress import CloseIngressOHLCV1
from ..core.execution_contract import ExecutionContract, IntrabarSameBarPolicy


def event_options(chronology: ChronologicalOHLCV1, options: dict) -> dict:
    if type(chronology) not in (ChronologicalOHLCV1,CloseIngressOHLCV1):
        raise TypeError("chronology must be an immutable ChronologicalOHLCV1 request")
    if "execution_contract" in options or "accounting_backend" in options:
        raise ValueError("chronological OHLCV owns execution_contract; financial requests use their own endpoint")
    return {**options, "execution_contract": chronology}


def bracket_options(path: str, close_on_last_bar: bool, options: dict) -> dict:
    if path not in ("OHLC", "OLHC"):
        raise ValueError("path must explicitly be OHLC or OLHC; candle data does not identify the tick path")
    if type(close_on_last_bar) is not bool:
        raise TypeError("close_on_last_bar must be an explicit boolean")
    if "execution_contract" in options:
        raise ValueError("chronological bracket owns execution_contract")
    policy = IntrabarSameBarPolicy.OHLC_PATH if path == "OHLC" else IntrabarSameBarPolicy.OLHC_PATH
    contract = ExecutionContract.intrabar_bracket_chronological(
        same_bar_policy=policy, close_on_last_bar=close_on_last_bar)
    return {**options, "execution_contract": contract}
