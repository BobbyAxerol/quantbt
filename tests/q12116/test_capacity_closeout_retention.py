"""Missing optional outcome retention cannot invalidate committed execution."""
from copy import deepcopy

import pytest

from quantbt.core.native_capacity_closeout_witness import capacity_closeout_witness
from quantbt.core.outcome_source import OutcomeUnavailable
from .test_native_capacity_closeout_facts import packet, facts, literal_result


@pytest.mark.parametrize("pending", [False, True])
def test_live_progress_accepts_missing_outcome_prefix_and_preserves_unavailability(pending):
    p = packet(pending)
    header = p['header']
    raw = header['capacity_closeout']
    raw['trigger_fill_count'] = None
    n = header['bar_count']
    decoded = capacity_closeout_witness(raw, symbols=1, multipliers=(1.,), fee_rate=.01,
        bar=n - 1, positions=header['terminal_positions'], equity=header['terminal_equity'],
        liquidated=not pending, liquidation_bar=-1 if pending else n - 1,
        opening_ns=tuple(i * 10 for i in range(n)), calendar_ns=tuple((i + 1) * 10 for i in range(n)))
    assert decoded['trigger_fill_count'] is None
    assert decoded['orders'] == tuple((at, tuple(order), tuple(point)) for at, order, point in raw['orders'])
    # Adequate live execution facts do not certify the missing outcome source.
    with pytest.raises(OutcomeUnavailable, match="original pre-trigger"):
        facts(p)


@pytest.mark.parametrize("complete", [False, True])
def test_independent_full_ledger_audit_uses_actual_population_without_inventing_native_count(complete):
    from quantbt.core.accounting_contracts import build_native_accounting_audit
    result = literal_result(complete)
    state = result.metadata['capacity_liquidation_v2']
    state['trigger_fill_count'] = None
    result.metadata['observed_total_fill_count'] = len(result.fills)
    before = deepcopy(state)
    audit = build_native_accounting_audit(result)
    assert audit.invariants['passed']
    assert state == before and state['trigger_fill_count'] is None
    report = audit.liquidation_report.iloc[0]
    assert report['fill_population_authority'] == 'complete_fill_ledger_and_observed_native_total'
    assert report['status'] == ('COMPLETE_ACTUAL_FLAT_INVENTORY' if complete else 'PENDING_ACTUAL_REDUCTIONS')
    assert audit.ledger['insolvency_writeoff'].sum() == pytest.approx(12.35 if complete else 0.)


@pytest.mark.parametrize("count", [None, True, 3., -1, 0, 2, 4])
def test_missing_native_prefix_requires_exact_complete_observed_fill_population(count):
    from quantbt.core.accounting_contracts import build_native_accounting_audit
    result = literal_result(True)
    result.metadata['capacity_liquidation_v2']['trigger_fill_count'] = None
    result.metadata['observed_total_fill_count'] = count
    with pytest.raises(ValueError, match="complete observed fill population"):
        build_native_accounting_audit(result)
