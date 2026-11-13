"""Explicit retained-account projections, not a valuation or simulation engine."""
import numpy as np


def grid_rows(times, nav, valid, grid, *, source):
    times,nav,valid,grid=map(np.asarray,(times,nav,valid,grid))
    if (times.dtype.kind not in 'iu' or times.ndim!=1 or nav.shape!=times.shape
            or valid.shape!=times.shape or valid.dtype.kind!='b'
            or grid.ndim!=1 or grid.dtype.kind not in 'iu'
            or np.any(np.diff(times)<=0) or np.any(np.diff(grid)<=0)):
        raise ValueError('N03_EXPLICIT_ORDERED_ALIGNED_MARKS_REQUIRED')
    if np.any(valid & ~np.isfinite(nav)):
        raise ValueError('N03_VALID_MARK_REQUIRES_FINITE_NAV')
    rows=[]
    for at in grid:
        i=int(np.searchsorted(times,at)); found=i<len(times) and times[i]==at
        valued=bool(found and valid[i])
        rows.append(dict(time_ns=int(at),sequence=2,available_at_ns=int(at),
            equity=float(nav[i]) if valued else None,
            status='VALID' if valued else 'UNVALUED' if found else 'MISSING',
            segment_id='retained_continuous_account',active_exposure=None,
            event_refs=[source+':'+str(i)] if found else ['SOURCE_GRID_MARK_MISSING']))
    return rows


def ta_rows(payload,grid):
    equity=payload['equity']; times=np.asarray(equity['index']); nav=np.asarray(equity['values'])
    return grid_rows(times,nav,np.isfinite(nav),grid,source='archived_native_ta_equity')


def carry_rows(payload,grid):
    score=payload['score']; observations=payload['observations']; native=payload['native']
    if np.asarray(native['capital_flows']).size or np.any(observations['flow_counts']):
        raise ValueError('N03_FLOW_BOUNDARY_PROJECTION_REQUIRES_EXPLICIT_RECONCILIATION')
    clocks=np.asarray(observations['clocks']); kinds=np.asarray(observations['kinds'])
    selected=np.flatnonzero(np.isin(kinds,(0,4)))
    times=clocks[selected,0]; nav=np.asarray(observations['nav'])[selected]
    valid=np.asarray(observations['valid'])[selected]
    if (clocks.ndim!=2 or clocks.shape[1]!=4
            or np.any(clocks[selected,1:]!=clocks[selected,:1])
            or int(times[0])!=score['opening_at_ns'] or nav[0]!=score['opening_nav']):
        raise ValueError('N03_NATIVE_BOUNDARY_CLOCK_OR_OPENING_DIFFERS')
    score_times=np.asarray(score['end_times_ns']); where=np.searchsorted(times,score_times)
    if (np.any(where>=len(times)) or not np.array_equal(times[where],score_times)
            or not np.array_equal(nav[where],score['nav'],equal_nan=True)):
        raise ValueError('N03_NATIVE_GRID_AND_SCORED_NAV_DIFFER')
    return grid_rows(times,nav,valid,grid,source='archived_native_carry_grid')


def independent_returns(rows):
    """No-flow arithmetic comparator only; invalid continuity stays unavailable."""
    result=[]; blocked=False
    for previous,current in zip(rows,rows[1:]):
        if previous['status']!='VALID' or current['status']!='VALID' or previous['equity']<=0:
            blocked=True
        result.append(None if blocked else current['equity']/previous['equity']-1.)
    return result
