"""Source admission shape/confirmation/clock errors, with no HTTP."""
from dataclasses import replace
import pytest
from tools.q121_runtime.stage2164_facts import daily_rows, load_sources
from tools.q121_runtime.stage2164_venue import DailyMarket, START, DAY, EXIT


def payload():
    return dict(code="0",data=[[str(at//1_000_000),"3000","3100","2900","3050","1","1","1","1"]
        for at in range(START-DAY,EXIT+DAY,DAY)])


def test_confirmed_daily_source_is_exact_nine_days_not_fabricated_hourly():
    rows=daily_rows(payload());market=DailyMarket(rows)
    assert len(rows)==9 and rows[0].opened_at==START-DAY and rows[-1].opened_at==EXIT
    assert market.view(START+1_000_000)[0].prices[0][2]=="3050"
    with pytest.raises(ValueError):DailyMarket(rows[:-1])
    with pytest.raises(ValueError):market.bar(START+1)


@pytest.mark.parametrize("fault",["duplicate","unconfirmed","clock","shape","price","code"])
def test_bad_source_rows_fail_closed(fault):
    value=payload()
    if fault=="duplicate":value['data'].append(value['data'][0])
    elif fault=="unconfirmed":value['data'][0][8]="0"
    elif fault=="clock":value['data'][0][0]=str((START-DAY)//1_000_000+1)
    elif fault=="shape":value['data'][0].pop()
    elif fault=="price":value['data'][0][1]="NaN"
    else:value['code']="1"
    with pytest.raises(ValueError):DailyMarket(daily_rows(value))


def test_missing_retained_source_is_not_downloaded(tmp_path):
    with pytest.raises(ValueError,match="retained"):
        load_sources(tmp_path)


def test_daily_future_suffix_mutation_changes_custody_not_earlier_rights():
    rows=daily_rows(payload());before=DailyMarket(rows)
    after=DailyMarket((*rows[:-1],replace(rows[-1],closing="2900")))
    assert before.identity!=after.identity
    assert before.view(START+1_000_000)==after.view(START+1_000_000)
