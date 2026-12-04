"""Source-only lowering uses actual CarryEvent types, never a native account."""
from importlib.machinery import ModuleSpec
from pathlib import Path
import sys
from types import ModuleType

import pytest

from tools.q121_runtime.apf166_funding import FundingQuote, JointCase, funding_events

# Load only the actual typed carry input, not eager engine package initializers.
for name, relative in (("quantbt", ""), ("quantbt.core", "core")):
    if name not in sys.modules:
        module = ModuleType(name)
        module.__path__ = [str(Path(__file__).resolve().parents[2] / "src/quantbt" / relative)]
        module.__package__ = name
        module.__spec__ = ModuleSpec(name, loader=None, is_package=True)
        sys.modules[name] = module


def case(name="Pnew5", **changes):
    quote = dict(usd_per_usdt="0.98", economic_at_ns=-10**9, available_at_ns=-10**9 + 10**6,
                 source_revision="a" * 64)
    quote.update(changes)
    return JointCase(name, 0, FundingQuote(**quote))


def test_matched_cash_and_new_use_same_native_conversion_inputs():
    for a, b in (("Pcash5", "Pnew5"), ("Pcash10", "Pnew10")):
        left, right = funding_events(case(a)), funding_events(case(b))
        assert [r.kind for r in right] == ["redeem_request", "redeem_accept", "redeem_payment"]
        assert left[0].payload == right[0].payload
        assert left[0].rate == right[0].rate == "0.98"
        assert left[-1].payload[1] == right[-1].payload[1]
        assert not any(row.kind == "capital" for row in right)


def test_no_implicit_peg_or_external_usd_capital_and_allocation_caps():
    value = case()
    rows = funding_events(value)
    assert value.reserve_input_count == 1000 * 100_000_000
    assert rows[-1].payload[1] == 980 * 100_000_000
    assert rows[0].payload[1:3] == (0, 2)
    assert value.entry_caps == {"carry_usdt": 1900, "ta_usd": 100}
    assert funding_events(case("P0")) == ()


def test_pending_and_partial_inputs_do_not_create_payment_implicitly():
    rows = funding_events(case(), accepted_input_count=100 * 100_000_000, paid_output_count=0)
    assert [r.kind for r in rows] == ["redeem_request", "redeem_accept"]
    assert rows[0].payload[3] == 1000 * 100_000_000
    assert rows[1].payload[1] == 100 * 100_000_000
    assert rows[0].available_at < rows[1].available_at < 10**9
    assert funding_events(case()) == funding_events(case())


@pytest.mark.parametrize("changes", [dict(usd_per_usdt="0"), dict(usd_per_usdt="NaN"),
    dict(usd_per_usdt=0.98), dict(usd_per_usdt="invalid"), dict(available_at_ns=1),
    dict(economic_at_ns=-7201*10**9), dict(economic_at_ns=-7200*10**9), dict(source_revision="unknown")])
def test_wrong_stale_future_quote_blocks(changes):
    with pytest.raises(ValueError):
        case(**changes)


@pytest.mark.parametrize("kwargs", [dict(accepted_input_count=0), dict(accepted_input_count=10**15),
    dict(paid_output_count=10**15), dict(accepted_input_count=True)])
def test_no_capacity_refresh_or_overpayment(kwargs):
    with pytest.raises(ValueError):
        funding_events(case(), **kwargs)
