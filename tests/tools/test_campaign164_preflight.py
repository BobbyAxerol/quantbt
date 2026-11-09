"""Literal source-clock boundaries, no native account or historical outcomes."""
from types import SimpleNamespace

import numpy as np
import pytest

from tools.q121_runtime.campaign164_facts import START,HOUR
from tools.q121_runtime.campaign164_preflight import inspect,permitted_view,snapshot_inventory

DAY=24*HOUR
DECISION=START+2*DAY+1


def facts():
    stop=START+21*DAY
    rows=tuple((t,"100.00","100.00") for t in range(START,stop+HOUR,HOUR))
    return SimpleNamespace(spot=rows,perpetual=rows,
        funding=tuple((t,"0.0001") for t in range(START,stop+1,8*HOUR)),source_identity="a"*64)


def test_exact_ms_after_midnight_cannot_enter_one_ns_decision():
    f=facts();f.funding=tuple(sorted(f.funding+((DECISION+999_999,"0.9"),)))
    view,_=permitted_view(f,DECISION)
    assert view["rates"][-1][0]==DECISION-1
    assert all(at<=DECISION for at,_ in view["rates"])


def test_future_and_full_custody_changes_cannot_change_prefix_view_identity():
    f=facts();before=permitted_view(f,DECISION)
    f.spot=tuple((t,o,"200.00") if t>=DECISION else (t,o,c) for t,o,c in f.spot)
    f.funding=tuple((t,"0.9") if t>DECISION else (t,r) for t,r in f.funding)
    f.source_identity="b"*64
    assert permitted_view(f,DECISION)==before


def test_permitted_historical_price_changes_view_identity():
    f=facts();before=permitted_view(f,DECISION)[1];prior=DECISION-1-HOUR
    f.spot=tuple((t,o,"101.00") if t==prior else (t,o,c) for t,o,c in f.spot)
    assert permitted_view(f,DECISION)[1]!=before


def test_missing_exact_prior_candle_is_not_asof_repaired():
    f=facts();f.spot=tuple(row for row in f.spot if row[0]!=DECISION-1-HOUR)
    with pytest.raises(ValueError,match="exact prior"):permitted_view(f,DECISION)


def test_insufficient_history_is_not_three_copies_of_one_rate():
    f=facts();f.funding=((START,"0.1"),)
    with pytest.raises(ValueError,match="three available"):permitted_view(f,DECISION)


@pytest.mark.parametrize("clock",[float(DECISION),True,DECISION+1])
def test_invalid_decision_clock_is_rejected(clock):
    with pytest.raises(ValueError,match="explicit hourly"):permitted_view(facts(),clock)


def test_unclosable_last_new_entry_is_omitted_not_flattened_at_horizon():
    result=inspect(facts(),start=START,stop=START+21*DAY)
    assert result["source_checks"]=="PASS_SOURCE_ONLY"
    assert result["complete_weekly_input_slots"]==2
    assert result["omitted_unclosable_new_entries"]==1
    assert result["first_entry_ns"]==START+2*DAY+HOUR
    assert result["last_entry_ns"]==START+9*DAY+HOUR
    assert result["last_exit_ns"]==START+16*DAY+HOUR
    assert result["actual_fills"] is None and result["financial_executions"]==0


def test_missing_action_price_is_not_a_guessed_fill():
    f=facts();f.spot=tuple(row for row in f.spot if row[0]!=START+2*DAY+HOUR)
    result=inspect(f,start=START,stop=START+21*DAY)
    assert result["source_checks"]=="SOURCE_PREFLIGHT_BLOCKED"
    assert any(r.get("reason")=="MISSING_EXACT_ACTION_OPEN" for r in result["missing_inputs"])


def test_off_grid_open_is_not_clipped_to_valid_price():
    f=facts();f.spot=tuple((t,"100.001",c) if t==START+2*DAY+HOUR else (t,o,c) for t,o,c in f.spot)
    result=inspect(f,start=START,stop=START+21*DAY)
    assert len(result["off_grid"])==1 and result["off_grid"][0]["value"]=="10000.100"


def test_missing_prior_funding_reference_is_not_next_close():
    f=facts();f.perpetual=tuple(row for row in f.perpetual if row[0]!=START+7*HOUR)
    result=inspect(f,start=START,stop=START+21*DAY)
    assert result["missing_funding_reference_ns"]==[START+8*HOUR]


def test_opening_plus_ms_funding_requires_prior_year_reference_even_when_initially_flat():
    f=facts();f.funding=tuple(sorted(f.funding+((START+6_000_000,"0.0001"),)))
    result=inspect(f,start=START,stop=START+21*DAY)
    assert result["missing_funding_reference_ns"]==[START+6_000_000]
    f.perpetual=((START-HOUR,"100.00","99.00"),)+f.perpetual
    assert not inspect(f,start=START,stop=START+21*DAY)["missing_funding_reference_ns"]


def test_age_limit_is_not_rounded_when_funding_is_one_ns_late():
    f=facts();f.spot=tuple(row for row in f.spot if row[0] not in (START+12*HOUR,START+13*HOUR))
    assert not inspect(f,start=START,stop=START+21*DAY)["conservative_price_age_breaches"]
    f.funding=tuple(sorted(f.funding+((START+14*HOUR+1,"0.0001"),)))
    result=inspect(f,start=START,stop=START+21*DAY)
    assert result["conservative_price_age_breaches"]==[dict(at=START+14*HOUR+1,symbol=0,source_age_ns=2*HOUR+1)]


def test_snapshot_namespace_inventory_only_reads_the_declared_packet(tmp_path):
    path=tmp_path/"synthetic.npz"
    np.savez_compressed(path,history__kinds=np.array([0,1,1,5]),
        history__identities=np.array([[0,0,0],[1,1,1],[2**57+3,2**63+5,0],[0,0,0]],dtype=np.uint64))
    result=snapshot_inventory(path)
    assert result==dict(snapshots=4,boundaries=2,event_namespaces=[
        dict(id_high_byte=0,internal_source=False,count=1),dict(id_high_byte=2,internal_source=True,count=1)])
