"""Literal source/clock witnesses independent of retained real-market outcomes."""
from dataclasses import FrozenInstanceError, replace
import copy
import hashlib
import json

import pytest

from tools.q121_runtime.spot164_facts import Bar, SpotMarket, START, EXIT, HOUR, DAY, MS, NAMES, load_market


def market():
    prices = dict(ETHUSDT="3000", BTCUSDT="45000", SOLUSDT="150", ETHBTC="0.06666666")
    return SpotMarket((name, tuple(Bar(at, value, value, i, hashlib.sha256(f"{name}:{at}".encode()).hexdigest())
        for i, at in enumerate(range(START-DAY-HOUR, EXIT+HOUR, HOUR)))) for name, value in prices.items())


def changed(source, *, name="ETHUSDT", at=EXIT, field="opening", value="2999"):
    return SpotMarket((key, tuple(replace(bar, **{field: value}) if key == name and bar.opened_at == at else bar
        for bar in rows.values())) for key, rows in source.rows.items())


def test_future_open_close_and_custody_do_not_change_earlier_permitted_view():
    original = market()
    before = original.view(START+MS, NAMES)
    for field in ("opening", "closing"):
        mutant = changed(original, field=field)
        assert mutant.identity != original.identity
        assert mutant.view(START+MS, NAMES) == before
    past = changed(original, at=START-HOUR, field="closing")
    assert past.view(START+MS, NAMES) != before


def test_market_bars_and_decision_view_are_recursively_immutable():
    value = market()
    view, _ = value.view(START+MS, NAMES)
    with pytest.raises(TypeError):
        value.rows["ETHUSDT"][START] = None
    for owner, key in ((value, "identity"), (value.bar("ETHUSDT", START), "opening"), (view, "cutoff")):
        with pytest.raises(FrozenInstanceError):
            setattr(owner, key, None)
    assert copy.deepcopy(view) == view


@pytest.mark.parametrize("cutoff", [START, START+1, START+MS+1, True, 1.0])
def test_decisions_require_registered_one_ms_clock(cutoff):
    with pytest.raises(ValueError):
        market().view(cutoff, NAMES)


def test_no_future_high_low_volume_or_open_in_decision_view():
    view, _ = market().view(START+MS, NAMES)
    assert view.available_at == view.cutoff
    assert all(row[1] == START-HOUR for row in view.prices)
    assert all(len(row) == 5 for row in view.prices)


def test_duplicate_missing_or_out_of_order_sources_fail_closed():
    rows = tuple(market().rows["ETHUSDT"].values())
    for values in ((rows[0], rows[0]), tuple(reversed(rows)), ()):
        with pytest.raises((ValueError, TypeError)):
            SpotMarket((("ETHUSDT", values),))
    empty = SpotMarket((("ETHUSDT", rows[:-1]),))
    with pytest.raises(ValueError, match="no fill or price substitution"):
        empty.bar("ETHUSDT", EXIT)
    for names in ((), ("ETHUSDT", "ETHUSDT")):
        with pytest.raises(ValueError):
            market().view(START+MS, names)


@pytest.mark.parametrize("text", ["0", "-1", "NaN", "Infinity", 1.0, None])
def test_nonpositive_nonfinite_or_binary_source_price_rejected(text):
    with pytest.raises((ValueError, TypeError)):
        Bar(START, text, "1", 0, "a"*64)


def test_source_witness_hash_is_checked_before_decoding_archives(tmp_path):
    grant = tmp_path/"docs/upgrades/q121-16-4"
    witness = tmp_path/".maturin/q121-16-4/attempt-001/remaining-admission/source-week-01"
    grant.mkdir(parents=True)
    witness.mkdir(parents=True)
    (grant/"stage1_pure_admission.json").write_text(json.dumps(dict(selected_week_receipt_sha256="a"*64)))
    (witness/"receipt.json").write_text('{"status":"PASS_SELECTED_WEEK_SOURCE_UNITS_ONLY"}')
    with pytest.raises(ValueError, match="source admission"):
        load_market(tmp_path)
