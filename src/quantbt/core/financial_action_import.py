"""Carry sealed, detached V6 history into a new native financial stream."""
from dataclasses import dataclass, field
from hashlib import sha256

from .financial_action_cash import SIGNS, require
from .financial_action_history import FinancialActionHistoryV1, _positions, collect_action_history
from .financial_action_plan import FinancialActionPlanV6
from .financial_action_receipts import ImportedActionReceiptsV1, RECEIPT_HISTORY_KEY, imported_receipts
from .financial_action_transfers import validate_imported_claims
from .financial_execution_binding import _component
from .financial_fx_source import FinancialActionFxSourceV1
from .financial_imported_product_claims import imported_product_claims
from .financial_imported_cash_receipts import ordered_product_receipts, unified_receipt_wire
from .financial_imported_order_receipts import (
    CORRECTION_SEED_EVENT, MODELED_TERMINAL_CAPABILITY, MODELED_WORKING_CAPABILITY, cumulative_order_authority,
    modeled_terminal_authority, modeled_working_authority,
)
from .financial_outcome_pages import _encode
from .financial_outcome_source import validate_financial_units
from .financial_reporting_context import prepare_financial_reporting_context
from .outcome_source import OutcomeUnavailable
from .product_lifecycle import ProductProfile


PRODUCT_BOUNDARY_CAPABILITY = 'financial_imported_product_boundary_v1'
DORMANT_PRODUCT_CLAIMS_CAPABILITY = 'financial_imported_dormant_product_claims_v1'
FX_BOUNDARY_CAPABILITY = 'financial_imported_fx_source_boundary_v1'
FX_INVALIDATION_BOUNDARY_CAPABILITY = 'financial_imported_fx_invalidation_boundary_v1'
OPENING_FRONTIER_CAPABILITY = 'financial_imported_opening_frontier_v1'
SPENT_IDENTITIES_CAPABILITY = 'financial_imported_spent_identities_v1'


@dataclass(frozen=True, slots=True, kw_only=True)
class FinancialActionImportV1:
    """Audited predecessor owned facts, independent of a live native owner."""

    history: FinancialActionHistoryV1
    receipts: ImportedActionReceiptsV1
    fx_sources: tuple[FinancialActionFxSourceV1, ...] | None = None
    identity: str = field(init=False)

    def __post_init__(self):
        self._validate()
        object.__setattr__(self, 'identity', self._digest())

    def _digest(self):
        sources = None if self.fx_sources is None else [source.identity for source in self.fx_sources]
        return sha256(_encode(['quantbt.financial-action-import.v1', self.history.identity,
                               self.receipts.identity, sources])).hexdigest()

    def _validate(self):
        from .financial_action_fx import FX_PREFIX_KEY

        require(type(self) is FinancialActionImportV1 and type(self.history) is FinancialActionHistoryV1
                and type(self.receipts) is ImportedActionReceiptsV1
                and type(self.history.segments[0].binding.plan) is FinancialActionPlanV6,
                'exact imported native V6 action history and receipt prefix required')
        imported_receipts({RECEIPT_HISTORY_KEY: self.receipts, FX_PREFIX_KEY: self.fx_sources}, self.history.segments)
        predecessor_fx = None
        if self.fx_sources is not None:
            from .financial_action_fx import validate_action_fx_prefix
            predecessor_fx = validate_action_fx_prefix(self.fx_sources, self.history.segments)
        self.history.reconcile(_allow_foreign_opening=self.fx_sources is not None)
        if self.history.segments[-1].boundary_obligations(product_claims=bool(self.product_claims()),
                                                         product_receipts=bool(self.product_receipts() or self.cash_receipts()
                                                                               or self.terminal_order_receipts()),
                                                         working_orders=bool(self.working_order_ids()),
                                                         funding=self.funding_handoff() is not None,
                                                         product_lifecycle=self.product_lifecycle() is not None):
            raise OutcomeUnavailable('unrestored order/carry authority at action history boundary; use full-state durable restore')
        return predecessor_fx

    def product_receipts(self):
        return self.receipts.rows[-1][1].product_payments

    def cash_receipts(self):
        return self.receipts.rows[-1][1].cash_payments

    def funding_handoff(self):
        return self.receipts.rows[-1][1].funding_handoff

    def product_lifecycle(self):
        return self.receipts.rows[-1][1].product_lifecycle

    def requires_expiry_boundary(self):
        return (self.history.segments[-1].pages.metadata()['financial_status'] == 'UNPRICEABLE'
                or any(row.kind == 'product_expiry' for row in self.cash_receipts()))

    def position_receipts(self):
        return tuple((row.event_id, row.account, *row.position)
                     for row in self.cash_receipts() if row.position is not None)

    def has_position_corrections(self):
        return any(row.kind in ('position_correction', 'position_claim_correction') for row in self.cash_receipts())

    def has_position_claim_corrections(self):
        return any(row.kind == 'position_claim_correction' for row in self.cash_receipts())

    def terminal_order_receipts(self):
        return self.receipts.rows[-1][1].terminal_order_feedback

    def working_order_ids(self):
        feedback = self.terminal_order_receipts()
        return () if feedback is None else feedback.working

    def correction_history(self):
        feedback = self.terminal_order_receipts()
        return None if feedback is None else feedback.correction

    def validate_order_commands(self, component):
        bundle = component.order_bundle
        if bundle is None:
            return
        if self.modeled_terminal_handoff() and not self.modeled_working_handoff():
            from .financial_action_plan import validate_modeled_terminal_inputs

            validate_modeled_terminal_inputs(component)
        placements = {}
        working = set(self.working_order_ids())
        for row in bundle.scheduled_commands:
            if row.command.action == 'place':
                instant = row.received_at, row.microstep
                identity = row.command.order_id
                placements[identity] = min(placements.get(identity, instant), instant)
        for row in bundle.scheduled_commands:
            if row.command.action in ('cancel', 'amend'):
                identity = row.command.order_id
                earlier = placements.get(identity)
                require(identity in working or earlier is not None and earlier < (row.received_at, row.microstep),
                        'V6 cancel or amend requires an imported working order or an earlier declared reduce-only placement')

    def modeled_terminal_handoff(self):
        return modeled_terminal_authority(self.history.segments[-1].binding.executed.request)

    def modeled_working_handoff(self):
        request = self.history.segments[-1].binding.executed.request
        orders = self.terminal_order_receipts()
        return orders is not None and bool(orders.working or orders.scheduled) and modeled_working_authority(request)

    def product_claims(self):
        prior = self.history.segments[-1]
        feedback = self.terminal_order_receipts()
        include_settled = feedback is not None and feedback.correction is not None
        if (include_settled and not (feedback.working or feedback.scheduled)
                and self.fx_sources is not None and self.requires_cumulative_order_history()):
            # Retaining a terminal journal by default only restores outstanding claims.
            include_settled = cumulative_order_authority(prior.binding.executed.request)
        rows = imported_product_claims(prior.pages, include_settled=include_settled)
        self._validate_claim_origins(rows)
        return rows

    def receipt_only_order_handoff(self, component):
        orders = self.terminal_order_receipts()
        return (orders is not None and orders.receipt_only is not None
                and self.fx_sources[-1].component.order_bundle.profile != component.order_bundle.profile)

    def dormant_product_claims(self, component):
        orders = self.terminal_order_receipts()
        if orders is None or orders.receipt_only is None or self.receipt_only_order_handoff(component):
            return ()
        latest = {}
        for source in reversed(self.fx_sources):
            for row in imported_product_claims(source.pages, include_settled=True):
                latest.setdefault(row[0], row)
            # A receipt-only handoff ends the imported correction journal.
            if not any(event['event_id'] == CORRECTION_SEED_EVENT
                       for event in source.clock_binding.clock.events()):
                break
        rows = tuple(sorted(row for row in latest.values() if not row[4]))
        self._validate_claim_origins(rows)
        return rows

    def _validate_claim_origins(self, rows):
        if rows:
            remaining = {row[0]: row[4] for row in rows}
            expected = {(claim, account, instrument, currency) for claim, account, instrument, currency, *_ in rows}
            roots = [(op['correlation_id'], op['account'], op['instrument'], op['payout_currency'])
                     for segment in self.history.segments for op in segment.pages.rows('account.operations')
                     if op['parent_row'] is None and op['kind'] == 'PositionSettlement'
                     and op['close'] and op['correlation_id'] in remaining
                     and (op['pending'] or not remaining[op['correlation_id']])]
            require(len(roots) == len(expected) and set(roots) == expected,
                    'imported product claim lacks its exact original native expiry')

    def requires_completed_correction_history(self):
        return self.correction_history() is not None and (
            not self.working_order_ids() or any(not row[4] for row in self.product_claims()))

    def requires_cumulative_order_history(self):
        orders = self.terminal_order_receipts()
        return orders is not None and orders.retains_order_history() and (
            self.fx_sources[-1].component.order_bundle.profile.report_mode == 'cumulative')

    def validate(self):
        self._validate()
        require(self.identity == self._digest(), 'sealed imported action prefix changed')

    def preflight(self, request, plan):
        self._preflight_fx(request, plan)
        return self.identity

    def _preflight_fx(self, request, plan):
        predecessor_fx = self._validate()
        require(self.identity == self._digest(), 'sealed imported action prefix changed')
        prior = self.history.segments[-1]
        component, _ = _component(request)
        require(type(plan) is FinancialActionPlanV6 and prior.binding.plan == plan and component is not None,
                'imported action history changed before-execution membership/strategy/package plan')
        feedback = self.terminal_order_receipts()
        modeled = self.modeled_terminal_handoff()
        capabilities = getattr(getattr(request, 'handshake', None), 'required_capabilities', ())
        require(modeled == (MODELED_TERMINAL_CAPABILITY in capabilities),
                'imported V6 terminal order execution authority differs from sealed predecessor')
        require(modeled_working_authority(prior.binding.executed.request) == (MODELED_WORKING_CAPABILITY in capabilities),
                'imported V6 modeled working execution authority differs from sealed predecessor')
        if modeled:
            require(feedback is not None and (self.modeled_working_handoff() or not feedback.retains_order_history()),
                    'imported modeled receipts require the original order history')
            plan.validate_request(request, execution_source='native', imported=True)
        if feedback is not None:
            original = self.fx_sources[-1].component.order_bundle
            require(component.order_bundle is not None and original.instruments == component.order_bundle.instruments,
                    'imported terminal order definitions changed across the handoff')
            if modeled or feedback.retains_order_history() and not self.receipt_only_order_handoff(component):
                require(original.profile == component.order_bundle.profile, 'imported native order profile changed across the handoff')
        self.validate_order_commands(component)
        require(prior.binding.executed.request.closing_ns == component.audit_plan.opening_at,
                'action history requires contiguous nonoverlapping frontiers')
        require(prior.pages.metadata()['profile_revision'] == component.profile_revision,
                'action history financial profile revision changed')
        validate_financial_units(prepare_financial_reporting_context(request), prior.pages, plan.reporting_currency)
        if predecessor_fx is not None:
            predecessor_fx.validate_successor_opening(component)
        elif len(component.currencies) > 1:
            raise OutcomeUnavailable('imported V6 multicurrency opening requires sealed predecessor FX sources')
        elif component.instruments:
            raise OutcomeUnavailable('imported V6 opening requires sealed predecessor mark sources')
        require({row['currency']: row['principal_limit'] for row in prior.pages.rows('account.plan_currencies')}
                == {i: definition.principal_limit for i, definition in enumerate(component.currencies)}
                and {row['account']: row['maximum_operations'] for row in prior.pages.rows('account.plan_accounts')}
                == dict.fromkeys(component.accounts, component.maximum_operations),
                'action history native definition/unit/limit continuity mismatch')
        prior_positions = _positions(prior.pages, 'terminal')
        opening = {(account, instrument): (lots, float(price).hex(), realized)
                   for account, instrument, lots, price, realized in component.opening_positions}
        zero = (0, float(0.).hex(), 0)
        require({key: value for key, value in prior_positions.items() if value != zero}
                == {key: value for key, value in opening.items() if value != zero},
                'action history position/basis/realized continuity mismatch')
        prior_balances = {(row['account'], row['currency']): tuple(row[name.lower()] for name in SIGNS)
                          for row in prior.pages.rows('account.terminal_balances')}
        balances = {(account, currency): buckets for account, currency, buckets in component.opening_balances}
        require({key: value for key, value in prior_balances.items() if any(value)}
                == {key: value for key, value in balances.items() if any(value)},
                'action history seven-bucket opening continuity mismatch')
        resources = {}
        for row in prior.pages.rows('account.terminal_reservation_resources'):
            resources.setdefault(row['reservation_id'], []).append((row['currency'], row['count']))
        expected = {row['reservation_id']: (row['account'], row['parent_id'], row['package_id'], tuple(resources[row['reservation_id']]))
                    for row in prior.pages.rows('account.terminal_reservations')}
        actual = {row.reservation_id: (row.account, row.parent_id, row.package_id, row.resources)
                  for row in component.opening_reservations}
        require(len(actual) == len(component.opening_reservations) and actual == expected and (not actual or self.working_order_ids()),
                'imported working order reservation differs from the original native book')
        validate_imported_claims(prior.pages, component)
        return predecessor_fx


def prepare_action_import(previous_results):
    history, receipts, fx_sources = collect_action_history(previous_results)
    if len(history.segments) >= 64:
        raise OutcomeUnavailable('no native action history capacity remains for an imported owner')
    return FinancialActionImportV1(history=history, receipts=receipts, fx_sources=fx_sources)


def _native_imported_product_boundary(before, request, prefix):
    _native_imported_financial_boundary(before, request, prefix)
    return (), ()


def _native_imported_financial_boundary(before, request, prefix):
    """An older native bridge lacks the opening frontier admission rule."""
    if prefix is not None or before.action_import_identity() is not None:
        raise OutcomeUnavailable('native wheel lacks imported V6 opening frontier authority')
    return (), (), None


def _native_imported_owner_boundary(before, request, prefix):
    """Compatibility boundary for native wheels predating product claim carry."""
    opening, profiles, closed, fx, claims = _native_imported_owner_boundary_v2(before, request, prefix)
    if claims:
        raise OutcomeUnavailable('native wheel lacks imported product claim authority')
    return opening, profiles, closed, fx


def _native_imported_owner_boundary_v2(before, request, prefix):
    opening, profiles, closed, fx, claims, receipts = _native_imported_owner_boundary_v3(before, request, prefix)
    if receipts:
        raise OutcomeUnavailable('native wheel lacks imported product receipt authority')
    return opening, profiles, closed, fx, claims


def _native_imported_owner_boundary_v3(before, request, prefix):
    opening, profiles, closed, fx, claims, products, cash = _native_imported_owner_boundary_v4(before, request, prefix)
    if cash:
        raise OutcomeUnavailable('native wheel lacks imported cash receipt authority')
    return opening, profiles, closed, fx, claims, products


def _native_imported_owner_boundary_v4(before, request, prefix):
    opening, profiles, closed, fx, claims, products, cash, orders = _native_imported_owner_boundary_v5(before, request, prefix)
    if orders is not None:
        raise OutcomeUnavailable('native wheel lacks imported terminal order receipt authority')
    return opening, profiles, closed, fx, claims, products, cash


def _native_imported_owner_boundary_v5(before, request, prefix):
    *boundary, working = _native_imported_owner_boundary_v6(before, request, prefix)
    if working is not None:
        raise OutcomeUnavailable('native wheel lacks imported working order authority')
    return tuple(boundary)


def _native_imported_owner_boundary_v6(before, request, prefix):
    boundary, correction = _native_imported_owner_boundary_v7(before, request, prefix)
    if correction is not None:
        raise OutcomeUnavailable('native wheel lacks imported correction history authority')
    return boundary


def _native_imported_owner_boundary_v7(before, request, prefix):
    boundary, correction, completed = _native_imported_owner_boundary_v8(before, request, prefix)
    if completed:
        raise OutcomeUnavailable('native wheel lacks imported completed correction authority')
    return boundary, correction


def _native_imported_owner_boundary_v8(before, request, prefix):
    boundary, correction, completed, cumulative = _native_imported_owner_boundary_v9(before, request, prefix)
    if cumulative:
        raise OutcomeUnavailable('native wheel lacks imported cumulative order history authority')
    return boundary, correction, completed


def _native_imported_owner_boundary_v9(before, request, prefix):
    boundary, correction, completed, cumulative, positions = _native_imported_owner_boundary_v10(
        before, request, prefix)
    if positions:
        raise OutcomeUnavailable('native wheel lacks imported position receipt authority')
    return boundary, correction, completed, cumulative


def _native_imported_owner_boundary_v10(before, request, prefix):
    boundary = _native_imported_owner_boundary_v11(before, request, prefix)
    if prefix is not None and prefix.has_position_corrections():
        raise OutcomeUnavailable('native wheel lacks imported position correction authority')
    return boundary


def _native_imported_owner_boundary_v11(before, request, prefix):
    boundary = _native_imported_owner_boundary_v12(before, request, prefix)
    if prefix is not None and prefix.has_position_claim_corrections():
        raise OutcomeUnavailable('native wheel lacks imported position claim correction authority')
    return boundary


def _native_imported_owner_boundary_v12(before, request, prefix):
    """Lower the exact sealed predecessor, including products from earlier owners."""
    expected = before.action_import_identity()
    if expected is None:
        require(prefix is None, 'imported action history requires a sealed stream root')
        return (None, (), (), None, (), (), (), None, None), None, False, False, ()
    require(type(prefix) is FinancialActionImportV1 and prefix.identity == expected,
            'native imported product boundary requires its sealed predecessor')
    predecessor_fx = prefix._preflight_fx(request, before.outcome_plan())
    profiles, closed = {}, set()
    for segment in prefix.history.segments:
        pages = segment.pages
        if 'carry.products.profiles' not in pages.metadata()['sections']:
            continue
        for row in pages.rows('carry.products.profiles'):
            instrument = row['instrument']
            require(row['kind'] == 'LinearFuture', 'imported V6 product must be a native linear future')
            profiles[instrument] = ProductProfile(instrument, 'linear_future', row['quote'],
                row['settlement'], row['last_trade'], row['fixing_start'], row['fixing_end'],
                row['expires_at'], row['earliest_payment'], row['strike'], row['allow_early_termination'])
        closed.update((row['account'], row['instrument']) for row in pages.rows('carry.products.closed'))
    fx = None if predecessor_fx is None else predecessor_fx.imported_source_rows()
    opening = prefix.history.segments[-1].binding.executed.request.closing_ns
    products, cash = prefix.product_receipts(), prefix.cash_receipts()
    orders = prefix.terminal_order_receipts()
    component, _ = _component(request)
    receipt_only = prefix.receipt_only_order_handoff(component)
    if cash or orders is not None:
        unified = tuple(unified_receipt_wire(row) for row in ordered_product_receipts((*products, *cash)))
        native_history = orders is not None and orders.retains_order_history() and not receipt_only
        terminal = (orders.receipt_only or None) if receipt_only else (
            orders.body if orders is not None and not native_history else None)
        working = orders.body if native_history else None
        boundary = (opening, tuple(profiles.values()), tuple(sorted(closed)), fx, prefix.product_claims(), (),
                    unified, terminal, working)
        if receipt_only:
            return boundary, None, False, False, prefix.position_receipts()
        return (boundary, prefix.correction_history(), prefix.requires_completed_correction_history(),
                prefix.requires_cumulative_order_history(), prefix.position_receipts())
    return (opening, tuple(profiles.values()), tuple(sorted(closed)), fx, prefix.product_claims(),
            tuple(row.wire() for row in products), (), None, None), None, False, False, ()


def _native_imported_spent_identities_v1(before, prefix):
    """Root postings of every predecessor owner: operation, source event and revision."""
    require(type(prefix) is FinancialActionImportV1 and prefix.identity == before.action_import_identity(),
            'spent identities require their sealed predecessor')
    return [(row['operation_id'], row['source_event_id'], row['revision'])
            for segment in prefix.history.segments for row in segment.pages.rows('account.operations')
            if row['parent_row'] is None]


def _native_imported_dormant_product_claims_v1(before, request, prefix):
    require(type(prefix) is FinancialActionImportV1 and prefix.identity == before.action_import_identity(),
            'dormant product claims require their sealed predecessor')
    component, _ = _component(request)
    return prefix.dormant_product_claims(component)


def _native_imported_funding_boundary_v1(before, prefix):
    require(type(prefix) is FinancialActionImportV1 and prefix.identity == before.action_import_identity(),
            'native funding boundary requires its sealed predecessor')
    funding = prefix.funding_handoff()
    return funding.body if funding is not None else None


def _native_imported_product_lifecycle_boundary_v1(before, prefix):
    require(type(prefix) is FinancialActionImportV1 and prefix.identity == before.action_import_identity(),
            'native product lifecycle requires its sealed predecessor')
    lifecycle = prefix.product_lifecycle()
    return lifecycle.body if lifecycle is not None else None


def _native_imported_owner_boundary_v13(before, request, prefix):
    return (*_native_imported_owner_boundary_v12(before, request, prefix),
            prefix is not None and prefix.modeled_working_handoff())
