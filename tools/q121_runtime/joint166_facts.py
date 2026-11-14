"""Read retained admitted originals once; no account, optimizer or downloader."""
from dataclasses import dataclass
import hashlib
from pathlib import Path

import pandas as pd

from examples._q121_carry_inputs import CarryFacts
from quantbt.core.carry import CarryEvent
from quantbt.core.financial_replay import FinancialPrice

from .apf166_fx_binding import QualifiedReference, MAX_AGE
from .wfo163_data import ZIP_LIMIT, verify_archive
from .wfo163_hybrid import _hash_parts, _read, _rows, load_hybrid_market

START_MS, STOP_MS = 1577836800000, 1704070800000
REVIEW_SHA = "d3e23e4f0a7a8135fe1c4e3980ca92d6b664aa390191f0d2bced821b5bf9ad78"
SCHEDULE_SHA = "bed8f41cead8755f912c14cf81a580603010a187175668bceb68a9b2d0b363d9"
HOUR, MS = 3_600_000_000_000, 1_000_000


@dataclass(frozen=True, slots=True)
class JointFacts:
    """Original tuples are immutable; `frame()` returns a fresh signal adapter."""
    carry: CarryFacts
    ohlc_rows: tuple
    fx_raw: bytes
    schedule_raw: bytes
    market_identity: str
    custody_identity: str

    def frame(self):
        rows = self.ohlc_rows
        return pd.DataFrame({name:[float(row[i]) for row in rows]
            for i,name in enumerate(("open", "high", "low", "close"), 1)},
            index=pd.to_datetime([row[0]+HOUR for row in rows], unit="ns", utc=True))


def prepare(root):
    root = Path(root)
    original = root/".maturin/q121-16-3/attempt-001"
    pack, review = original/"market-pack", original/"market-facts-review-v3.json"
    if hashlib.sha256(_read(review, 1024**2)).hexdigest() != REVIEW_SHA:
        raise ValueError("retained original market review changed")
    market = load_hybrid_market(pack, start_open_ms=START_MS,
        end_open_exclusive_ms=STOP_MS, fact_review=review)
    selected = {kind:{(int(i), int(j)):None for i,j in zip(frame.source_index, frame.source_row, strict=True)}
        for kind,frame in (("spot",market.spot), ("perpetual",market.perpetual), ("funding",market.funding))}
    full_ohlc = {}
    for index, source in enumerate(market.sources):
        name = Path(source.relative_path).name
        matches = list(pack.glob("*/"+source.kind+"/"+name))
        if len(matches) != 1:
            raise ValueError("one exact retained source archive required")
        path = matches[0]
        sha, body = verify_archive(_read(path, ZIP_LIMIT), _read(path.with_suffix(".zip.CHECKSUM"), 512), name)
        if sha != source.archive_sha256 or hashlib.sha256(body).hexdigest() != source.csv_sha256:
            raise ValueError("original CSV/archive changed after normalized admission")
        for ordinal, at, row in _rows(body, source, START_MS, STOP_MS):
            key = index, ordinal
            if key in selected[source.kind]:
                selected[source.kind][key] = ((at*1_000_000,row[2]) if source.kind == "funding"
                    else (at*1_000_000,row[1],row[4]))
                if source.kind == "perpetual":
                    full_ohlc[key] = (at*1_000_000, *row[1:5])
    if any(value is None for rows in selected.values() for value in rows.values()):
        raise ValueError("missing original decimal row; no normalized-price substitution")
    rows = {kind:tuple(sorted(values.values())) for kind,values in selected.items()}
    ohlc = tuple(sorted(full_ohlc.values()))
    if len(ohlc) != len(market.perpetual.open_ms):
        raise ValueError("original complete perpetual OHLC population differs")
    carry = CarryFacts(rows["spot"], rows["perpetual"], rows["funding"], _hash_parts([market.identity, rows]))
    base = root/".maturin/q121-16-6/attempt-001"
    fx_raw = _read(base/"packet-b-fx-f1-01/reference-pack.json", 8*1024**2)
    QualifiedReference(fx_raw)
    schedule = _read(base/"packet-b-native-schedules-02/schedules.json", 256*1024)
    if hashlib.sha256(schedule).hexdigest() != SCHEDULE_SHA:
        raise ValueError("retained native anchor schedule changed")
    return JointFacts(carry, ohlc, fx_raw, schedule, market.identity, market.custody_identity)


def fx_inputs(raw, *, name, opening_at_ns, closing_at_ns):
    reference = QualifiedReference(raw)
    initial = reference.at(economic_at_ns=opening_at_ns, received_at_ns=opening_at_ns)
    case = reference.funding_case(name, opening_at_ns)
    events = []
    for point in reference.points:
        if opening_at_ns < point.available_at_ns <= closing_at_ns:
            number = len(events)+1
            price = point.native_risk_price()
            events.append(CarryEvent(event_id=700_000_000+number, kind="fx", payload=(2, MAX_AGE),
                economic_at=point.economic_at_ns, available_at=point.available_at_ns,
                received_at=point.available_at_ns, source_id=121167, source_sequence=number,
                reference=repr(price.value)))
    return case, initial.native_risk_price(), tuple(events)


def initial_ta_mark(rows, opening_at_ns):
    selected = next((row for row in reversed(rows) if row[0]+HOUR+MS <= opening_at_ns), None)
    if selected is None or opening_at_ns-(selected[0]+HOUR) > 8*HOUR:
        raise ValueError("no available fresh pre-opening TA mark")
    economic = selected[0]+HOUR
    return FinancialPrice(float(selected[4]), economic, economic+MS,
                          revision=121166, maximum_age_ns=8*HOUR)
