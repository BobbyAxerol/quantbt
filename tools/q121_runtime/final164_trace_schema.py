"""Frozen U10 comparison records, saved-input identity and explicit limits."""
from dataclasses import dataclass
from pathlib import Path


CASE = "U07-main-cancel-remainder"
SCHEMA = "quantbt.q121164.u10.full_common_contract.v1"
ROOT = Path(__file__).resolve().parents[2]
LANE = Path(".maturin/q121-16-4/attempt-001/u07-fee-baseline-native-01")
PACKET_SHA256 = "b08aaffccf2b129f534ec659db26de1eaf01a21fe9d7e530dcbf7f7fb55b9e05"
BINDING = {
    "key": CASE,
    "request_sha256": "7bc2983007d200d7677c4b4904fc4ece830cff879fb9cbb3023aa68104158db3",
    "expected_sha256": "580bbe10d80cf3adf69ef8708b0e2b8bf17bae7275054d6cdbf6551106c38b9c",
    "native_wheel_sha256": "b9615a853a8345dc1ce0794e1a940658942fb6af46303a00e01782198b19ae0b",
    "entry_sha256": "a03f779fe926bbd23b2b50ce3ba28c7153e91d789c20058f8bd26908917ef492",
}
REASON = "order risk initial deficit requires a nonreversing risk reduction"
RISK_FIELDS = (
    "nav", "eligible_collateral", "gross_exposure", "initial_margin",
    "maintenance_margin", "initial_shortfall", "maintenance_shortfall",
    "currency_shortfall_risk_value",
)
NOT_ASSERTED = {
    "parent_cause_dag": "NOT_ASSERTED: not exposed by the public saved packet",
    "internal_dispatch_id_literals": "NOT_ASSERTED: allocation-relative history oracle only",
    "absolute_financial_operation_ids": "NOT_ASSERTED: first-occurrence and source/position joins only",
    "posting_received_at": "NOT_ASSERTED: financial postings expose economic/available clocks only",
    "report_sequence_microstep": "NOT_ASSERTED: no separate sequence/microstep columns are exposed",
    "internal_history_roster": "NOT_ASSERTED: no independent literal internal dispatch tape",
    "other_cases_and_profiles": "NOT_ASSERTED: this graph is the one saved U07 main successor",
    "liquidation_and_venue_calibration": "NOT_ASSERTED: integration pending; no planner was requested",
}


@dataclass(frozen=True)
class Field:
    name: str
    expected: object
    units: str
    approximate: bool = False


@dataclass(frozen=True)
class Event:
    key: str
    stream: str
    index: int
    at: int
    cause: str
    fields: tuple[Field, ...]
