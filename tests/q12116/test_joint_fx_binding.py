from dataclasses import FrozenInstanceError
from fractions import Fraction
import json
from pathlib import Path

import pytest

from tools.q121_runtime.apf166_fx_binding import PACK_SHA256, QualifiedReference

ROOT = Path(__file__).resolve().parents[2]
PACK = ROOT / ".maturin/q121-16-6/attempt-001/packet-b-fx-f1-01/reference-pack.json"


@pytest.fixture(scope="module")
def reference():
    return QualifiedReference(PACK.read_bytes())


def test_real_retained_pack_binds_funding_and_both_fx_directions(reference):
    opening = 1640995200 * 10**9
    point = reference.at(economic_at_ns=opening, received_at_ns=opening)
    assert point.usd_per_usdt * point.usdt_per_usd == 1
    assert point.usd_per_usdt == Fraction(point.source_text)
    assert point.pack_sha256 == PACK_SHA256
    assert point.available_at_ns <= opening
    assert point.economic_at_ns < opening  # Boundary candle needs +1ms.
    left, right = reference.funding_case("Pcash5", opening), reference.funding_case("Pnew5", opening)
    assert left.quote == right.quote
    assert left.reserve_input_count == right.reserve_input_count


def test_received_future_fx_cannot_rewrite_earlier_economic_value(reference):
    point = 1640995200 * 10**9
    at_boundary = reference.at(economic_at_ns=point, received_at_ns=point + 10**6)
    late = reference.at(economic_at_ns=point, received_at_ns=point + 1000 * 86400 * 10**9)
    assert late == at_boundary


def test_native_risk_price_explicitly_inverts_direction_without_refresh(reference):
    point = reference.at(economic_at_ns=1640995200 * 10**9, received_at_ns=1640995200 * 10**9)
    value = point.native_risk_price()
    assert value.value == float(point.usdt_per_usd)
    assert value.economic_at == point.economic_at_ns
    assert value.available_at == point.available_at_ns
    assert value.maximum_age_ns == 7200 * 10**9
    assert abs(point.native_binary_error) <= Fraction(1, 2**52) * point.usdt_per_usd
    assert value.value != 1.0


def test_known_four_hour_gap_has_no_peg_or_clock_refresh(reference):
    # Missing source buckets are18--21UTC; each rate's economic time is its end.
    gap = 1677963600 * 10**9  # 2023-03-04 21:00UTC.
    with pytest.raises(ValueError, match="missing/stale"):
        reference.at(economic_at_ns=gap, received_at_ns=gap + 10**6)
    with pytest.raises(ValueError):
        reference.funding_case("Pnew5", gap)


def test_snapshot_cannot_mutate_and_wrong_direction_pack_is_not_trusted(reference):
    with pytest.raises(FrozenInstanceError):
        reference._points = ()
    pack = json.loads(PACK.read_bytes())
    pack["units"] = "USDT/USD"
    with pytest.raises(ValueError, match="changed"):
        QualifiedReference(json.dumps(pack).encode())


@pytest.mark.parametrize("kwargs", [dict(economic_at_ns=0, received_at_ns=0),
    dict(economic_at_ns=10, received_at_ns=9), dict(economic_at_ns=True, received_at_ns=1)])
def test_unqualified_missing_or_wrong_clocks_block(reference, kwargs):
    with pytest.raises(ValueError):
        reference.at(**kwargs)
