"""Independent controls for V6 imported action roots before and after restore."""
from dataclasses import replace
from hashlib import sha256
import pickle

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_stream_binding import FinancialInputClockV2
from quantbt.core.outcome_source import OutcomeInvalid

from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance
from .test_physical_action_imported_receipts import _first_owner, _imported_requests, _values
from .test_physical_action_receipts import _actions, _run


def _requests(cross):
    prior, terminal, plan = _imported_requests(35, cross=cross)
    requests = []
    for horizon in (17, 29, 35):
        financial = terminal.financial
        requests.append(replace(terminal, financial=replace(financial, as_of=horizon,
            operations=tuple(op for op in financial.operations if op.available_at <= horizon),
            carry_bundle=replace(financial.carry_bundle,
                events=tuple(row for row in financial.carry_bundle.events if row.available_at <= horizon)))))
    return prior, requests, plan


def _restore(root, raw, config):
    owner, caller = NativeFinancialStreamSessionV2.restore(root, raw,
        expected_sha256=sha256(raw).hexdigest(), caller_schema=CALLER_SCHEMA, **config)
    assert caller == CALLER_BYTES
    return owner


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'cross'))
def test_imported_linear_actions_restore_before_and_after_real_fx(cross):
    prior, (root, middle, terminal), plan = _requests(cross)
    original = _first_owner(prior, plan).with_action_fx_basis((prior,))
    config = dict(execution_source='recorded_reports', outcome_plan=plan, imported_action_prefix=original.action_prefix_for_import())
    with NativeFinancialStreamSessionV2(root, **config) as owner:
        _advance(owner)
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 2
        saved = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    serialized = pickle.dumps(config['imported_action_prefix'], protocol=5)
    config['imported_action_prefix'] = pickle.loads(serialized)
    with _restore(root, saved, config) as owner:
        assert owner.continuation_work()['inherited_nonzero_fills'] == 2
        clocks = tuple(FinancialInputClockV2(operation_id=identity, source_id=identity, source_sequence=0)
                       for identity in (50, 51))
        owner.append(middle, financial_clocks=clocks, expected_generation=0)
        _advance(owner)
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 2
        restored_mid = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, restored_mid, config) as owner:
        assert owner.continuation_work()['inherited_nonzero_fills'] == 4
        owner.append(terminal, expected_generation=1)
        assert _advance(owner) == [31, 33]
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 0
        result = owner.result(finalize=True).with_action_fx_basis((root, middle, terminal))
    assert _values(result.closed_outcomes()['closed_action']) == [2, 24, 12, .5]
    assert _values(result.closed_outcomes(start_ns=33, end_ns=35)['closed_action']) == [1, -99, 7, 0.]
    actions = tuple(_actions(result).values())
    assert [a['reporting_net_count'] for a in actions] == [123, -99]
    assert [a['completion']['terminal_at_ns'] for a in actions] == [29, 33]
    truth = _run(terminal, plan).with_action_history(original).with_action_fx_basis(terminal)
    for section in ('account.cash_postings', 'account.position_postings', 'account.terminal_balances'):
        assert result.financial_audit_page(section, 0)['rows'] == truth.financial_audit_page(section, 0)['rows']


def test_imported_stream_requires_before_root_ownership_and_matching_basis():
    prior, (root, _, _), plan = _requests(False)
    certified = _first_owner(prior, plan).with_action_fx_basis((prior,))
    with pytest.raises(OutcomeInvalid, match='complete prior action history'):
        NativeFinancialStreamSessionV2(root, execution_source='recorded_reports', outcome_plan=plan)
    financial = root.financial
    old, other = financial.opening_positions
    wrong = replace(root, financial=replace(financial, opening_positions=((old[0], old[1], old[2], 101., old[4]), other)))
    with pytest.raises(OutcomeInvalid, match='position/basis/realized continuity'):
        NativeFinancialStreamSessionV2(wrong, execution_source='recorded_reports', outcome_plan=plan,
            imported_action_prefix=certified.action_prefix_for_import())


def test_restore_refuses_an_equivalent_book_from_a_different_prior_execution():
    prior, (root, _, _), plan = _requests(False)
    old = _first_owner(prior, plan).with_action_fx_basis((prior,)).action_prefix_for_import()
    replacement = _first_owner(prior, plan).with_action_fx_basis((prior,)).action_prefix_for_import()
    assert old.identity != replacement.identity and replacement.preflight(root, plan) == replacement.identity
    config = dict(execution_source='recorded_reports', outcome_plan=plan, imported_action_prefix=old)
    with NativeFinancialStreamSessionV2(root, **config) as owner:
        _advance(owner)
        saved = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with pytest.raises(ValueError, match='checkpoint|sealed|root'):
        _restore(root, saved, dict(config, imported_action_prefix=replacement))
    with _restore(root, saved, config) as intact:
        assert intact.continuation_work()['inherited_nonzero_fills'] == 2
        assert intact.continuation_work()['physical_suffix'].original_nonzero_fills == 0
