import numpy as np
import pytest

from tools.q121_runtime.night166_projection import carry_rows,grid_rows,independent_returns,ta_rows


def test_ta_exact_grid_does_not_fill_missing_or_use_future_mark():
    payload={'equity':{'index':np.array([0,1,3]),'values':np.array([100.,110.,80.])}}
    rows=ta_rows(payload,np.arange(4))
    assert [r['equity'] for r in rows]==[100.,110.,None,80.]
    assert [r['status'] for r in rows]==['VALID','VALID','MISSING','VALID']
    assert independent_returns(rows)==[pytest.approx(.1),None,None]


@pytest.mark.parametrize('times',([0,0],[1,0]))
def test_grid_projection_rejects_duplicate_or_backwards_marks(times):
    with pytest.raises(ValueError,match='ORDERED'):
        grid_rows(np.array(times),np.array([100.,101.]),np.array([True,True]),np.array([0,1]),source='fixture')


def carry():
    return dict(score=dict(opening_at_ns=0,opening_nav=100.,end_times_ns=np.array([1,2]),nav=np.array([90.,110.])),
        native=dict(capital_flows=np.array([],dtype=np.int64)),
        observations=dict(clocks=np.array([[0,0,0,0],[1,1,1,1],[2,2,2,2]]),
            kinds=np.array([0,4,4]),nav=np.array([100.,90.,110.]),valid=np.array([True,True,True]),
            flow_counts=np.array([0,0,0])))


def test_carry_uses_actual_grid_opening_and_matches_retained_score():
    payload=carry(); rows=carry_rows(payload,np.arange(3))
    assert [r['equity'] for r in rows]==[100.,90.,110.]
    np.testing.assert_allclose(independent_returns(rows),[-.1,110/90-1],rtol=0,atol=1e-14)
    assert not payload['native']['capital_flows'].size


@pytest.mark.parametrize('field',('clock','nav','flow'))
def test_carry_projection_rejects_unreconciled_clock_nav_or_flows(field):
    payload=carry()
    if field=='clock': payload['observations']['clocks'][1,2]=2
    elif field=='nav': payload['score']['nav'][0]=91
    else: payload['observations']['flow_counts'][-1]=1
    with pytest.raises(ValueError,match='N03_'):
        carry_rows(payload,np.arange(3))


def test_bankruptcy_is_not_a_zero_return_or_post_bankruptcy_reset():
    rows=grid_rows(np.arange(4),np.array([100.,-20.,5.,6.]),np.ones(4,dtype=bool),np.arange(4),source='fixture')
    assert independent_returns(rows)==[-1.2,None,None]
