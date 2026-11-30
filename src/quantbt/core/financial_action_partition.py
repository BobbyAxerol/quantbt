"""Partitioned actions reduced from the one actual native financial journal."""
import hashlib
from dataclasses import replace

from .financial_action_cash import reconcile_action_cash, require
from .financial_outcome_pages import _encode
from .financial_outcome_source import validate_financial_units
from .outcome_source import OutcomeUnavailable

PACKAGE_NET_PNL_RULE_V1 = 'CLOSED_NATIVE_PACKAGE_CASH_ONLY_V1'
OWNED_SPOT_CASH_RULE_V1 = 'OWNED_NATIVE_SPOT_CASH_AND_TERMINAL_RECEIPT_V1'
OWNED_SPOT_CONVERSION_RULE_V1 = 'OWNED_NATIVE_SPOT_CONVERSION_AND_TERMINAL_RECEIPT_V1'


def _order_simultaneous_action_closures(rows, rosters, detail):
    closed = [(row.closed_at_ns, row.close_sequence) for row in rows if row.closed_at_ns is not None]
    if len(set(closed)) == len(closed):
        return
    # One shared receipt can close several scopes at the same native dispatch.
    # Preserve the dispatch coordinate and only add a stable reporting tie-break.
    for ordinal, (row, roster, action) in enumerate(zip(rows, rosters, detail, strict=True)):
        if row.closed_at_ns is None:
            continue
        sequence = row.close_sequence * len(rows) + ordinal
        completion = replace(roster.completion, terminal_sequence=sequence)
        rows[ordinal] = replace(row, close_sequence=sequence)
        rosters[ordinal] = replace(roster, completion=completion)
        action['terminal_receipt_dispatch_sequence'] = row.close_sequence
        action['completion'] = completion.to_metadata()


def partition_pending(pages, scope, all_accounts, terminal, currency, *, assign_receipts=False):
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
    if not assign_receipts and 'carry.frontier' in sections and any(row['pending_events'] for row in pages.rows('carry.frontier')):
        pending.append('carry:unassigned-future-events')
    return pending


def partitioned_action_metrics(result, binding, pages, *, history=None, interval=None):
    from .financial_action_orders import order_obligations
    from .financial_outcomes import _amount
    from ..metrics.report_contracts import ReportingContractV1, ReportingCoverageV1
    from ..metrics.reporting.action_lifecycle import ActionCompletionV1, ActionRosterV2
    from ..metrics.reporting.ledger import reduce_ledger
    from ..metrics.reporting.ledger_inputs import LedgerObservations, RecordedOutcome

    plan, executed = binding.plan, binding.executed
    from .financial_action_plan import FinancialActionPlanV3, FinancialActionPlanV4, FinancialActionPlanV5, FinancialActionPlanV6
    package_owned = type(plan) in (FinancialActionPlanV3, FinancialActionPlanV4, FinancialActionPlanV5)
    package_cash = None
    intermediate = type(plan) is FinancialActionPlanV5
    receipt_authority = type(plan) is FinancialActionPlanV6
    receipts = None
    validate_financial_units(result.metadata, pages, plan.reporting_currency)
    if history is not None:
        from .financial_action_history import FinancialActionHistoryV1
        require(type(history) is FinancialActionHistoryV1, 'typed complete prior action history required')
    from .financial_action_fx import selected_action_fx_sources
    fx_sources = selected_action_fx_sources(result, history)
    if receipt_authority:
        if fx_sources is None and len(pages.rows('account.plan_currencies')) > 1:
            raise OutcomeUnavailable('multi-currency physical receipt actions require the original historical FX basis')
        from .financial_action_receipts import collect_action_receipts
        receipts = collect_action_receipts(result, executed, pages, plan.accounts)
    opening_ns = executed.request.opening_ns
    history_metadata = None
    if type(plan) in (FinancialActionPlanV4, FinancialActionPlanV5):
        if history is not None or fx_sources is not None:
            raise OutcomeUnavailable('owned spot package needs its original journal without imported cash or FX')
        from .financial_shared_package_cash import owned_spot_package_cash
        package_cash = owned_spot_package_cash(result, plan, pages)
        opening, quantums = package_cash.opening, package_cash.quantums
        funding_pages = (pages,)
    elif history is None:
        opening, terminal, changes, capital, fees, quantums = reconcile_action_cash(pages, plan,
            _allow_foreign_opening=fx_sources is not None)
        funding_pages=(pages,)
    else:
        from .financial_action_history import capture_action_segment
        current = capture_action_segment(result, context=(binding, pages))
        complete = history.append(current)
        opening, terminal, changes, capital, fees, quantums = complete.reconcile(
            _allow_foreign_opening=fx_sources is not None)
        opening_ns = complete.segments[0].binding.executed.request.opening_ns
        history_metadata = complete.to_metadata()
        funding_pages=tuple(s.pages for s in complete.segments)
        if receipt_authority:
            from .financial_action_receipts import combine_action_receipts, imported_receipts
            prefix = imported_receipts(result.metadata, history.segments)
            receipts = combine_action_receipts((*[value for _, value in prefix.rows], receipts))
    from .financial_action_funding import native_action_funding
    funding=native_action_funding(funding_pages,accounts=plan.accounts,currencies=tuple(quantums))
    from .financial_action_foreign import native_action_foreign_activity
    foreign=native_action_foreign_activity(funding_pages,accounts=plan.accounts,currencies=tuple(quantums))
    currency = plan.reporting_currency
    quantum = quantums[currency]
    debt = {}
    if receipt_authority:
        from .financial_action_debt import native_debt_counts, opening_reporting_debt
        debt = native_debt_counts(funding_pages, plan.accounts, quantums)
    fx=None;fx_metadata=None
    if fx_sources is not None:
        from .financial_fx_attribution import attribute_action_fx
        require(tuple(s.pages.identity for s in fx_sources)==tuple(p.identity for p in funding_pages),
            'FX sources must own the exact complete native action population')
        fx=attribute_action_fx(fx_sources,plan,opening=opening,expected_capital=capital,expected_fees=fees,
            expected_funding={(a,c):n for a,c,n in funding.counts}, native_debt=debt)
        fx_metadata=fx.to_metadata()
    horizon = executed.request.closing_ns
    order_pending, order_ids = {}, {}
    if package_cash is None:
        for scope in plan.actions:
            extra, identity = order_obligations(result, scope.accounts, all_accounts=plan.accounts,
                **(dict(package_plan=plan,pages=pages) if package_owned else {}))
            order_pending[scope.action_id], order_ids[scope.action_id] = extra, identity
    identity_parts = [plan.identity, executed.result_identity, pages.identity, order_ids]
    if package_cash is not None:
        authority = OWNED_SPOT_CONVERSION_RULE_V1 if intermediate else OWNED_SPOT_CASH_RULE_V1
        identity_parts.extend((authority, package_cash.order_identity))
    elif package_owned:
        identity_parts.append(PACKAGE_NET_PNL_RULE_V1)
    if receipts is not None:
        identity_parts.append(receipts.identity)
    if history_metadata is not None:
        identity_parts.append(history_metadata['identity'])
    if fx_metadata is not None:identity_parts.append(fx_metadata['identity'])
    source_identity = hashlib.sha256(_encode(identity_parts)).hexdigest()
    rows, rosters, detail = [], [], []
    for ordinal, scope in enumerate(plan.actions):
        terminal_at, terminal_sequence = horizon, ordinal
        fx_scope = None
        paid_funding = funding.for_accounts(scope.accounts)
        if package_cash is not None:
            package = scope.package_id
            net = package_cash.net[package]
            fee_cost = package_cash.fees[package]
            costs = dict.fromkeys(quantums, 0)
            costs[currency] = fee_cost
            flows = dict.fromkeys(quantums, 0)
            funding_cost = 0
            reporting_net = net[currency]
            pending = package_cash.pending[package]
            if not pending:
                terminal_at, terminal_sequence = package_cash.receipts[package]
        else:
            net = {c: sum(changes[a, c] - capital[a, c] for a in scope.accounts) for c in quantums}
            costs = {c: sum(fees[a, c] for a in scope.accounts) for c in quantums}
            flows = {c: sum(capital[a, c] for a in scope.accounts) for c in quantums}
            funding_cost=funding.reporting_cost_count(scope.accounts,currency)
            fee_cost=costs[currency] if not foreign.requires_fee_basis(scope.accounts,currency) else None
            reporting_net=net[currency]
            fx_scope=None
            if fx is not None:
                fx_scope=fx.for_scope(scope.accounts)
                reporting_net-=fx_scope['foreign_capital_count']+fx_scope['opening_foreign_count']
                fee_cost=fx_scope['fee_count'];funding_cost=-fx_scope['funding_count']
            pending = partition_pending(pages, scope, set(plan.accounts), terminal, currency,
                                        assign_receipts=receipt_authority)
            if receipts is not None:
                receipt_pending, terminal_receipt = receipts.for_accounts(scope.accounts)
                pending += receipt_pending
                if terminal_receipt is not None:
                    terminal_at, terminal_sequence = terminal_receipt
            if fx is None and foreign.requires_capital_basis(scope.accounts,currency):
                pending.append('capital:foreign-flow-conversion-basis-unavailable')
            pending += order_pending[scope.action_id]
        pending = tuple(sorted(set(pending)))
        completed = not pending
        completion = ActionCompletionV1(
            action_id=scope.action_id, source_identity=source_identity,
            request_identity=executed.request.identity, result_identity=source_identity,
            observed_at_ns=horizon, available_at_ns=horizon, membership_complete=True,
            status='closed' if completed else 'open', pending_obligation_ids=pending,
            terminal_at_ns=terminal_at if completed else None,
            terminal_sequence=terminal_sequence if completed else None,
            completion_witness=source_identity if completed else None)
        row_id = source_identity + ':' + str(ordinal)
        rows.append(RecordedOutcome(
            trade_id=row_id, symbol='physical-accounts:' + ','.join(map(str, scope.accounts)),
            side='mixed', currency=f'currency:{currency}', opened_at_ns=opening_ns,
            closed_at_ns=terminal_at if completed else None, close_sequence=terminal_sequence,
            # An open spot package can hold acquired foreign inventory: its
            # quote cash spend is not a realized loss. V3 certifies whole-action
            # net only after native obligations and actor knowledge are complete.
            action_id=scope.action_id, net_pnl=_amount(reporting_net, quantum)
                if completed or not (package_owned or receipt_authority) and fx is None else None,
            # Foreign fees are retained in their own native vector. Real conversion
            # already affects report-currency cash; a guessed FX fee is forbidden.
            allocated_fee=_amount(fee_cost,quantum) if fee_cost is not None else None,
            allocated_funding_cost=_amount(funding_cost,quantum) if funding_cost is not None else None,
            close_reason=('NATIVE_PACKAGE_SPOT_CASH_AND_TERMINAL_RECEIPT_COMPLETE' if package_cash is not None else
                'NATIVE_OBLIGATIONS_AND_HISTORICAL_FX_BASIS_COMPLETE' if fx is not None else
                'PHYSICAL_NATIVE_CASH_AND_ACTUAL_CLIENT_RECEIPT_COMPLETE' if receipt_authority else
                'NATIVE_OBLIGATIONS_AND_ACTUAL_CONVERSION_COMPLETE') if completed else None))
        rosters.append(ActionRosterV2(
            action_id=scope.action_id, outcome_ids=(row_id,), shared_net_adjustment=0.,
            allocation_witness=source_identity + (
                ':original-spot-package-ownership' if package_cash is not None else ':physical-cash-partition'),
            completion=completion))
        detail.append(dict(action_id=scope.action_id, accounts=list(scope.accounts),
                           strategy_id=scope.strategy_id, package_id=scope.package_id,
                           completion=completion.to_metadata(), native_net_counts=net,
                           native_fee_counts=costs, native_capital_counts=flows,native_funding_counts=paid_funding,
                           **(dict(reporting_net_count=reporting_net if completed else None,fx_basis_counts=fx_scope)
                              if fx is not None else {}),
                           **(dict(reporting_net_count=reporting_net if completed else None,
                                   terminal_fill_receipt=package_cash.receipts[scope.package_id] if completed else None)
                              if package_cash is not None else {})))
        scope_debt = {}
        for (account, denomination), counts in debt.items():
            if account not in scope.accounts:
                continue
            totals = scope_debt.setdefault(denomination, dict.fromkeys(counts, 0))
            for name, count in counts.items():
                totals[name] += count
        if set(scope_debt) == {currency}:
            detail[-1]['native_debt_counts'] = scope_debt[currency]
        elif scope_debt:
            detail[-1]['native_debt_by_currency'] = scope_debt
    if receipt_authority:
        _order_simultaneous_action_closures(rows, rosters, detail)
    coverage = ReportingCoverageV1(result_identity=source_identity,
        producer='native_owned_spot_package_converted_actions_v1' if intermediate else
            'native_owned_spot_package_actions_v1' if package_cash is not None else
            'native_package_partitioned_actions_v2' if package_owned else
            'native_physical_action_receipts_fx_v1' if receipt_authority and fx is not None else
            'native_partitioned_actions_with_fx_basis_v1' if fx is not None else
            'native_physical_action_receipts_v1' if receipt_authority else 'native_partitioned_actions_v2',
        profile='all_native_obligations_and_observed_fx_basis_v1' if fx is not None and not receipt_authority else plan.completion,
        ledger='complete', retained_rows=len(rows), dropped_rows=0)
    ledger = LedgerObservations(records=tuple(rows), coverage=coverage, matching='recorded_lot',
                                rosters=tuple(rosters), valuation_time_ns=horizon)
    baseline = sum(state['Available'] for (_, c), state in opening.items() if c == currency)
    if fx is not None:baseline+=sum(n for _,n in fx.opening_foreign)
    baseline_debt = opening_reporting_debt(funding_pages[0], currency) if debt else 0
    start = opening_ns
    scope_fx = None
    if interval is not None:
        start, end = interval
        if start < opening_ns or end != horizon:
            raise OutcomeUnavailable('native action scope needs the original observation at scope end and a start within its lifetime')
        scope_index = complete.before_scope(start) if history is not None else 0
        scope_pages = funding_pages[scope_index]
        if fx_sources is not None:
            from .financial_fx_attribution import scope_opening_fx_cash
            baseline, baseline_debt, scope_fx = scope_opening_fx_cash(
                fx_sources[:scope_index + 1], currency, start, include_debt=bool(debt),
            )
        else:
            baseline = sum(row['available'] for row in scope_pages.rows('account.opening_balances')
                           if row['currency'] == currency)
            baseline += sum(row['after_count'] - row['before_count'] for row in scope_pages.rows('account.cash_postings')
                            if row['currency'] == currency and row['bucket'] == 'Available' and row['available_at'] < start)
            baseline_debt = opening_reporting_debt(scope_pages, currency, before=start) if debt else 0
    if baseline - baseline_debt <= 0:
        raise OutcomeUnavailable('Reporting V1 requires a positive reporting-currency opening baseline')
    contract = ReportingContractV1(scope='full' if interval is None else 'scoped', unit='closed_action', currency=f'currency:{currency}',
        baseline_equity=_amount(baseline - baseline_debt, quantum), baseline_time_ns=start,
        scope_end_ns=horizon, sampling='explicit_period_returns', annual_periods=365.,
        equity_clock='recorded_event', matching='recorded_lot', grouping='authoritative_action_id',
        ledger_scope='closed_in_scope_lifetime', cost_basis='authoritative_net', slippage_basis='included_in_fill_price')
    return dict(status='available', reason=None, population=(
        'predeclared_owned_native_spot_packages' if package_cash is not None else 'predeclared_physical_account_actions'),
        source_identity=source_identity, result_identity=source_identity,
        source=dict(schema='quantbt.financial-action-source.v8' if receipt_authority else
            'quantbt.financial-action-source.v7' if intermediate else
            'quantbt.financial-action-source.v6' if package_cash is not None else
            'quantbt.financial-action-source.v5' if package_owned else
            'quantbt.financial-action-source.v3' if fx is not None else 'quantbt.financial-action-source.v2', plan_identity=plan.identity,
            request_identity=executed.request.identity, audit_identity=pages.identity,
            currency_quantums={c: str(q) for c, q in quantums.items()}, actions=detail,
            **(dict(net_pnl_authority=authority if package_cash is not None
                    else PACKAGE_NET_PNL_RULE_V1) if package_owned else {}),
            conversion='ACTUAL_OWNED_NATIVE_SPOT_CONVERSION' if intermediate else
                'ORIGINAL_REPORTING_CURRENCY_SPOT_CASH_AND_OWNED_INVENTORY_SWEEP' if package_cash is not None else
                'NATIVE_FOREIGN_CASH_ZERO_WITH_QUALIFIED_HISTORICAL_FX_BASIS' if fx is not None else
                'ACTUAL_NATIVE_CONVERSION_FOREIGN_CASH_REMAINS_PENDING',
            costs='SIGNED_NATIVE_CASH_BUCKETS_ONCE_CAPITAL_EXCLUDED',
            funding_attribution=funding.to_metadata(),foreign_activity=foreign.to_metadata(),
            **(dict(receipt_frontier_identity=receipts.identity, unassigned_pending_events=receipts.unknown_pending)
               if receipts is not None else {}),
            **(dict(scope_authority='NATIVE_RECEIPT_LIFETIME_AT_ORIGINAL_OBSERVATION_END',
                    scope_opening_available_count=baseline) if interval is not None else {}),
            **(dict(scope_opening_reporting_debt_count=baseline_debt) if debt and interval is not None else {}),
            **(dict(scope_opening_fx_basis=scope_fx) if scope_fx is not None else {}),
            **(dict(fx_basis=fx_metadata,fx_execution_sources=[s.to_metadata() for s in fx_sources]) if fx is not None else {}),
            **({'history': history_metadata} if history_metadata is not None else {}),
            membership='BEFORE_BOUND_PACKAGE_ORDER_AND_ACTUAL_RECEIPT' if package_cash is not None else
                'BEFORE_BOUND_NATIVE_PACKAGE_DISJOINT_PHYSICAL_ACCOUNTS_AND_RECEIVED_KNOWLEDGE'
                if package_owned else 'DISJOINT_PHYSICAL_ACCOUNTS_LABELS_DO_NOT_PROVE_PACKAGE_LIFECYCLE'),
        contract=contract.to_metadata(), **reduce_ledger(ledger, contract).to_metadata())
