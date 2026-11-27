"""Partitioned actions reduced from the one actual native financial journal."""
import hashlib

from .financial_action_cash import reconcile_action_cash, require
from .financial_outcome_pages import _encode
from .financial_outcome_source import validate_financial_units
from .outcome_source import OutcomeUnavailable


def partition_pending(pages, scope, all_accounts, terminal, currency):
    """Unattributed future work blocks completion; it is never silently assigned."""
    selected = set(scope.accounts)
    pending = []
    sections = pages.metadata()['sections']
    for (account, c), state in terminal.items():
        if account not in selected:
            continue
        for bucket, value in state.items():
            if value and (bucket != 'Available' or c != currency):
                pending.append(f'balance:{account}:{c}:{bucket.lower()}')
    owned = (
        ('account.terminal_positions', 'instrument', lambda r: r['lots']),
        ('account.terminal_reservations', 'reservation_id', lambda r: r['remaining_count']),
        ('carry.entitlements', 'entitlement_id', lambda r: not r['paid']),
        ('carry.claims', 'claim_id', lambda r: r['remaining']),
        ('carry.products.claims', 'claim_id', lambda r: r['remaining']),
        ('carry.redemptions', 'request_id', lambda r: r['pending'] or r['locked']),
    )
    for section, identity, outstanding in owned:
        if section not in sections:
            continue
        for row in pages.rows(section):
            require(row['account'] in all_accounts, 'obligation refers to an undeclared physical owner')
            if row['account'] in selected and outstanding(row):
                pending.append(f"{section}:{row['account']}:{row[identity]}")
    for row in pages.rows('account.terminal_transfer_claims'):
        require(row['from'] in all_accounts and row['to'] in all_accounts,
                'transfer claim refers to an undeclared physical owner')
        if row['count'] and selected.intersection((row['from'], row['to'])):
            pending.append('transfer:' + str(row['claim_id']))
    if 'carry.frontier' in sections and any(row['pending_events'] for row in pages.rows('carry.frontier')):
        pending.append('carry:unassigned-future-events')
    return pending


def partitioned_action_metrics(result, binding, pages, *, history=None):
    from .financial_action_orders import order_obligations
    from .financial_outcomes import _amount
    from ..metrics.report_contracts import ReportingContractV1, ReportingCoverageV1
    from ..metrics.reporting.action_lifecycle import ActionCompletionV1, ActionRosterV2
    from ..metrics.reporting.ledger import reduce_ledger
    from ..metrics.reporting.ledger_inputs import LedgerObservations, RecordedOutcome

    plan, executed = binding.plan, binding.executed
    validate_financial_units(result.metadata, pages, plan.reporting_currency)
    opening_ns = executed.request.opening_ns
    history_metadata = None
    if history is None:
        opening, terminal, changes, capital, fees, quantums = reconcile_action_cash(pages, plan)
        funding_pages=(pages,)
    else:
        from .financial_action_history import FinancialActionHistoryV1, capture_action_segment
        require(type(history) is FinancialActionHistoryV1, 'typed complete prior action history required')
        current = capture_action_segment(result, context=(binding, pages))
        complete = history.append(current)
        opening, terminal, changes, capital, fees, quantums = complete.reconcile()
        opening_ns = complete.segments[0].binding.executed.request.opening_ns
        history_metadata = complete.to_metadata()
        funding_pages=tuple(s.pages for s in complete.segments)
    from .financial_action_funding import native_action_funding
    funding=native_action_funding(funding_pages,accounts=plan.accounts,currencies=tuple(quantums))
    from .financial_action_foreign import native_action_foreign_activity
    foreign=native_action_foreign_activity(funding_pages,accounts=plan.accounts,currencies=tuple(quantums))
    currency = plan.reporting_currency
    quantum = quantums[currency]
    horizon = executed.request.closing_ns
    order_pending, order_ids = {}, {}
    for scope in plan.actions:
        extra, identity = order_obligations(result, scope.accounts, all_accounts=plan.accounts)
        order_pending[scope.action_id], order_ids[scope.action_id] = extra, identity
    identity_parts = [plan.identity, executed.result_identity, pages.identity, order_ids]
    if history_metadata is not None:
        identity_parts.append(history_metadata['identity'])
    source_identity = hashlib.sha256(_encode(identity_parts)).hexdigest()
    rows, rosters, detail = [], [], []
    for ordinal, scope in enumerate(plan.actions):
        net = {c: sum(changes[a, c] - capital[a, c] for a in scope.accounts) for c in quantums}
        costs = {c: sum(fees[a, c] for a in scope.accounts) for c in quantums}
        flows = {c: sum(capital[a, c] for a in scope.accounts) for c in quantums}
        paid_funding=funding.for_accounts(scope.accounts)
        funding_cost=funding.reporting_cost_count(scope.accounts,currency)
        pending = partition_pending(pages, scope, set(plan.accounts), terminal, currency)
        if foreign.requires_capital_basis(scope.accounts,currency):
            pending.append('capital:foreign-flow-conversion-basis-unavailable')
        pending = tuple(sorted(set(pending + order_pending[scope.action_id])))
        completed = not pending
        completion = ActionCompletionV1(
            action_id=scope.action_id, source_identity=source_identity,
            request_identity=executed.request.identity, result_identity=source_identity,
            observed_at_ns=horizon, available_at_ns=horizon, membership_complete=True,
            status='closed' if completed else 'open', pending_obligation_ids=pending,
            terminal_at_ns=horizon if completed else None,
            terminal_sequence=ordinal if completed else None,
            completion_witness=source_identity if completed else None)
        row_id = source_identity + ':' + str(ordinal)
        rows.append(RecordedOutcome(
            trade_id=row_id, symbol='physical-accounts:' + ','.join(map(str, scope.accounts)),
            side='mixed', currency=f'currency:{currency}', opened_at_ns=opening_ns,
            closed_at_ns=horizon if completed else None, close_sequence=ordinal,
            action_id=scope.action_id, net_pnl=_amount(net[currency], quantum),
            # Foreign fees are retained in their own native vector. Real conversion
            # already affects report-currency cash; a guessed FX fee is forbidden.
            allocated_fee=_amount(costs[currency], quantum) if not foreign.requires_fee_basis(scope.accounts,currency) else None,
            allocated_funding_cost=_amount(funding_cost,quantum) if funding_cost is not None else None,
            close_reason='NATIVE_OBLIGATIONS_AND_ACTUAL_CONVERSION_COMPLETE' if completed else None))
        rosters.append(ActionRosterV2(
            action_id=scope.action_id, outcome_ids=(row_id,), shared_net_adjustment=0.,
            allocation_witness=source_identity + ':physical-cash-partition', completion=completion))
        detail.append(dict(action_id=scope.action_id, accounts=list(scope.accounts),
                           strategy_id=scope.strategy_id, package_id=scope.package_id,
                           completion=completion.to_metadata(), native_net_counts=net,
                           native_fee_counts=costs, native_capital_counts=flows,native_funding_counts=paid_funding))
    coverage = ReportingCoverageV1(result_identity=source_identity,
        producer='native_partitioned_actions_v2', profile=plan.completion,
        ledger='complete', retained_rows=len(rows), dropped_rows=0)
    ledger = LedgerObservations(records=tuple(rows), coverage=coverage, matching='recorded_lot',
                                rosters=tuple(rosters), valuation_time_ns=horizon)
    baseline = sum(state['Available'] for (a, c), state in opening.items() if c == currency)
    if baseline <= 0:
        raise OutcomeUnavailable('Reporting V1 requires a positive reporting-currency opening baseline')
    contract = ReportingContractV1(scope='full', unit='closed_action', currency=f'currency:{currency}',
        baseline_equity=_amount(baseline, quantum), baseline_time_ns=opening_ns,
        scope_end_ns=horizon, sampling='explicit_period_returns', annual_periods=365.,
        equity_clock='recorded_event', matching='recorded_lot', grouping='authoritative_action_id',
        ledger_scope='closed_in_scope_lifetime', cost_basis='authoritative_net', slippage_basis='included_in_fill_price')
    return dict(status='available', reason=None, population='predeclared_physical_account_actions',
        source_identity=source_identity, result_identity=source_identity,
        source=dict(schema='quantbt.financial-action-source.v2', plan_identity=plan.identity,
            request_identity=executed.request.identity, audit_identity=pages.identity,
            currency_quantums={c: str(q) for c, q in quantums.items()}, actions=detail,
            conversion='ACTUAL_NATIVE_CONVERSION_FOREIGN_CASH_REMAINS_PENDING',
            costs='SIGNED_NATIVE_CASH_BUCKETS_ONCE_CAPITAL_EXCLUDED',
            funding_attribution=funding.to_metadata(),foreign_activity=foreign.to_metadata(),
            **({'history': history_metadata} if history_metadata is not None else {}),
            membership='DISJOINT_PHYSICAL_ACCOUNTS_LABELS_DO_NOT_PROVE_PACKAGE_LIFECYCLE'),
        contract=contract.to_metadata(), **reduce_ledger(ledger, contract).to_metadata())
