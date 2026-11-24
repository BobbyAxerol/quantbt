"""Missing exact withdrawal timing branches, not another account simulation."""
from decimal import Decimal
import json

import pytest

from quantbt.diagnostics.apf.normalization import normalize
from tests.apf_q12113.fixtures import YEAR,bundle,flow,flow_manifest,plan


@pytest.mark.parametrize('clock,pre,post,terminal,sequence',[
    (0,100.,50.,55.,3),
    (YEAR,110.,60.,60.,1),
])
def test_missing_begin_and_end_withdrawal(clock,pre,post,terminal,sequence):
    event=flow(clock,50.,pre,post,source='account',target='investor',kind='WITHDRAWAL',sequence=sequence)
    evidence=bundle((100.,terminal),meta=flow_manifest(),cashflows=[event])
    result=normalize(evidence,plan()).data
    print('APF_WITHDRAWAL_ACTUAL',json.dumps(dict(clock=clock,input=evidence.record.data,output=result),sort_keys=True))
    expected=float(Decimal('1.1')-1)
    assert result['status']=='SUPPORTED_RETURN'
    assert result['metrics']['total_return']['value']==pytest.approx(expected,abs=2e-14)
    assert result['metrics']['cagr']['value']==pytest.approx(expected,abs=2e-14)
    assert result['metrics']['physical_funds_growth']['value']==pytest.approx(terminal/100.-1)
    assert result['metrics']['investment_max_drawdown']['value']==pytest.approx(0.)
    assert result['rows'][-1]['external_flow']==-50.
    assert result['rows'][-1]['net_pnl']==pytest.approx(5. if clock==0 else 10.)
    assert result['rows'][-1]['units']==pytest.approx(50. if clock==0 else 100.-50./1.1)
    assert result['rows'][-1]['unit_nav']==pytest.approx(1.1)


def test_missing_prevaluation_withdrawal_stays_blocked_not_approximation():
    event=flow(YEAR,50.,110.,60.,source='account',target='investor',kind='WITHDRAWAL')
    event['pre_equity']=None
    result=normalize(bundle((100.,60.),meta=flow_manifest(),cashflows=[event]),plan()).data
    print('APF_WITHDRAWAL_MISSING_BOUNDARY_ACTUAL',json.dumps(result,sort_keys=True))
    assert result['status']=='BLOCKED'
    assert result['metrics']['total_return']['value'] is None
    assert result['rows'][-1]['simple_net_return'] is None
    assert result['rows'][-1]['external_flow'] is None
    assert result['rows'][-1]['normalization']=='BLOCKED'
    assert 'finite amount required' in result['reasons']
