"""Complete imported physical-owner cash lifetimes from immutable native facts.

This joins audit observations. It never constructs, advances or restores an
account, invents FX rates, or turns mixed actions into position episodes.
"""
from dataclasses import dataclass, field, fields, replace
import hashlib
from types import MappingProxyType

from .financial_action import FinancialActionBindingV1, _financial_action_context, _pending
from .financial_action_cash import reconcile_action_cash, require
from .financial_action_plan import FinancialActionPlanV2, FinancialActionPlanV3, FinancialActionPlanV6
from .financial_outcome_pages import FinancialAuditPagesV1, _encode, _decode
from .outcome_source import OutcomeUnavailable

_ACTION_SEGMENT_PLANS = (FinancialActionPlanV2, FinancialActionPlanV3, FinancialActionPlanV6)


def _definitions(pages, section):
    return tuple(sorted(_encode({k: v for k, v in row.items() if k != 'row'})
                        for row in pages.rows(section)))


def _positions(pages, side):
    values = {(r['account'], r['instrument']): (
        r['lots'], float(r['average_entry']).hex(), r['realized_native_count'])
        for r in pages.rows('account.' + side + '_positions')}
    keys = [(a['account'], i['instrument']) for a in pages.rows('account.plan_accounts')
            for i in pages.rows('account.plan_instruments')]
    return {key: values.get(key, (0, float(0.).hex(), 0)) for key in keys}


def _reconcile_product_authority(pages, profiles, closed, detached):
    sections = pages.metadata()['sections']
    current = ({row['instrument']: row for row in pages.rows('carry.products.profiles')}
               if 'carry.products.profiles' in sections else {})
    for instrument in profiles.keys() & current.keys():
        require(profiles[instrument] == current[instrument],
                'imported action history changed the native product lifecycle definition')
    if profiles:
        replacements = {link.replacement['row'] for link in detached.values()}
        for row in pages.rows('account.operations'):
            if row['kind'] != 'PositionFill' or not row['lots'] or row['row'] in replacements:
                continue
            instrument = row['instrument']
            if instrument not in profiles:
                continue
            require(row['economic_at'] < profiles[instrument]['last_trade']
                    and (row['account'], instrument) not in closed,
                    'imported action history contains a fill after the native product trading boundary')
            if instrument not in current:
                raise OutcomeUnavailable('imported action fill lacks original native product lifecycle authority; '
                                         'use full-state durable restore')
    profiles.update(current)
    if 'carry.products.closed' in sections:
        closed.update((row['account'], row['instrument']) for row in pages.rows('carry.products.closed'))


@dataclass(frozen=True, slots=True, kw_only=True)
class FinancialActionSegmentV1:
    binding: FinancialActionBindingV1
    pages: FinancialAuditPagesV1
    order_facts: tuple  # (action_id, pending tuple, immutable observation identity)
    identity: str = field(init=False)
    terminal_feedback_digest: str | None = None
    working_order_ids: tuple[int, ...] = ()
    predeclared_order_ids: tuple[int, ...] = ()
    funding_handoff_digest: str | None = None
    product_lifecycle_digest: str | None = None

    def __post_init__(self):
        require(type(self) is FinancialActionSegmentV1 and type(self.binding) is FinancialActionBindingV1
                and type(self.binding.plan) in _ACTION_SEGMENT_PLANS
                and type(self.pages) is FinancialAuditPagesV1, 'exact audited physical-owner action segment required')
        self.binding.validate()
        self.pages.validate()
        require(_decode(self.binding.executed.audit_header_json) == self.pages.metadata(),
                'action history audit header differs from its original execution')
        require(type(self.order_facts) is tuple and len(self.order_facts) == len(self.binding.plan.actions),
                'complete immutable action order facts required')
        for fact, scope in zip(self.order_facts, self.binding.plan.actions, strict=True):
            require(type(fact) is tuple and len(fact) == 3 and fact[0] == scope.action_id
                    and type(fact[1]) is tuple and all(type(p) is str for p in fact[1])
                    and (fact[2] is None or type(fact[2]) is str and len(fact[2]) == 64),
                    'invalid action history order authority')
        authority = [
            self.binding.plan.identity, self.binding.executed.result_identity,
            self.pages.identity, self.order_facts]
        if self.terminal_feedback_digest is not None:
            from .financial_execution_binding import _sha
            _sha(self.terminal_feedback_digest, 'terminal order feedback')
            authority.append(self.terminal_feedback_digest)
        require(type(self.working_order_ids) is tuple and all(type(order) is int for order in self.working_order_ids)
                and self.working_order_ids == tuple(sorted(set(self.working_order_ids))), 'invalid native working order IDs')
        planned = self.predeclared_order_ids
        require(type(planned) is tuple and all(type(order) is int for order in planned)
                and planned == tuple(sorted(set(planned))) and set(planned).issubset(self.working_order_ids),
                'invalid native predeclared order IDs')
        if self.working_order_ids:
            declared = {f'order:{order}' for order in set(self.working_order_ids).difference(planned)}
            observed = {label for _, pending, _ in self.order_facts for label in pending if label.startswith('order:')}
            require(declared == observed and self.terminal_feedback_digest is not None, 'working order snapshot differs from native obligations')
            authority.append(self.working_order_ids)
        if planned:
            authority.append(('predeclared_submissions_v1', planned))
        if self.funding_handoff_digest is not None:
            from .financial_execution_binding import _sha
            _sha(self.funding_handoff_digest, 'funding handoff')
            authority.append(('funding_handoff_v1', self.funding_handoff_digest))
        if self.product_lifecycle_digest is not None:
            from .financial_execution_binding import _sha
            _sha(self.product_lifecycle_digest, 'product lifecycle handoff')
            authority.append(('product_lifecycle_handoff_v1', self.product_lifecycle_digest))
        object.__setattr__(self, 'identity', hashlib.sha256(_encode(authority)).hexdigest())

    def __setstate__(self, state):
        if len(state) == 4:
            state = (*state, None)
        if len(state) == 5:
            state = (*state, ())
        if len(state) == 6:
            state = (*state, ())
        if len(state) == 7:
            state = (*state, None)
        if len(state) == 8:
            state = (*state, None)
        for member, value in zip(fields(self), state, strict=True):
            object.__setattr__(self, member.name, value)

    def validate(self):
        rebuilt = FinancialActionSegmentV1(binding=self.binding, pages=self.pages, order_facts=self.order_facts,
                                           terminal_feedback_digest=self.terminal_feedback_digest,
                                           working_order_ids=self.working_order_ids,
                                           predeclared_order_ids=self.predeclared_order_ids,
                                           funding_handoff_digest=self.funding_handoff_digest,
                                           product_lifecycle_digest=self.product_lifecycle_digest)
        require(rebuilt.identity == self.identity, 'action history segment identity changed')

    def boundary_obligations(self, *, product_claims=False, product_receipts=False, working_orders=False,
                             funding=False, product_lifecycle=False):
        # Position/balance/resource carry is explicitly compared at import.
        # Opaque order/clock/entitlement state cannot be reconstructed from it.
        adopted = {f'order:{order}' for order in self.working_order_ids} if working_orders else set()
        if adopted:
            adopted.add('orders:reserved-resources')
        blocked = [p for _, pending, _ in self.order_facts for p in pending if p not in adopted]
        blocked += [p for p in _pending(self.pages)
                    if p.startswith(('carry:', 'carry.', 'funding:', 'redemption:'))
                    and not (product_claims and p.startswith('carry.products.claims:'))
                    and not (funding and p.startswith('funding:'))
                    and not ((product_receipts or funding or product_lifecycle) and p == 'carry:pending-events')]
        sections = self.pages.metadata()['sections']
        if 'carry.borrow' in sections:
            terminal = {(r['account'], r['currency']): r for r in self.pages.rows('account.terminal_balances')}
            for row in self.pages.rows('carry.borrow'):
                balance = terminal.get((row['account'], row['currency']), {})
                if balance.get('principal', 0) or balance.get('interest', 0):
                    blocked.append('carry:unrestored-borrow-terms')
        if not product_lifecycle and 'carry.products.profiles' in sections:
            managed = {r['instrument'] for r in self.pages.rows('carry.products.profiles')}
            if any(r['instrument'] in managed and r['lots'] for r in self.pages.rows('account.terminal_positions')):
                blocked.append('carry:unrestored-live-product-lifecycle')
        return tuple(sorted(set(blocked)))


def capture_action_segment(result, *, context=None):
    binding, pages = _financial_action_context(result, allow_expiry_state=True) if context is None else context
    plan = binding.plan
    require(type(plan) in _ACTION_SEGMENT_PLANS, 'action segment requires an exact before-execution physical plan')
    from .financial_action_orders import order_obligations
    facts = []
    package_context = dict(package_plan=plan, pages=pages) if type(plan) is FinancialActionPlanV3 else {}
    for scope in plan.actions:
        pending, identity = order_obligations(result, scope.accounts, all_accounts=plan.accounts,
                                              **package_context)
        facts.append((scope.action_id, tuple(sorted(set(pending))), identity))
    digest = None
    working = ()
    predeclared = ()
    funding_digest = None
    product_digest = None
    if type(plan) is FinancialActionPlanV6:
        from .financial_imported_funding import read_funding_handoff
        from .financial_imported_order_receipts import feedback_digest, read_order_feedback
        from .financial_imported_product_lifecycle import read_product_lifecycle
        funding = read_funding_handoff(result.native)
        if funding is not None:
            funding_digest = funding.digest()
        product = read_product_lifecycle(result.native)
        if product is not None:
            product_digest = product.digest()
        packet = read_order_feedback(result, binding.executed.request, pages)
        if packet is not None:
            digest = feedback_digest(*packet)
            working = packet[2]
            observed = {label for _, pending, _ in facts for label in pending}
            predeclared = tuple(sorted({order for event, order, _ in packet[3]
                                        if order is not None and event < 1 << 56 and f'order:{order}' not in observed}))
    return FinancialActionSegmentV1(binding=binding, pages=pages, order_facts=tuple(facts),
                                   terminal_feedback_digest=digest, working_order_ids=working,
                                   predeclared_order_ids=predeclared, funding_handoff_digest=funding_digest,
                                   product_lifecycle_digest=product_digest)


@dataclass(frozen=True, slots=True, kw_only=True)
class FinancialActionHistoryV1:
    segments: tuple[FinancialActionSegmentV1, ...]
    schema: str = field(default='quantbt.financial-action-history.v1', init=False)
    identity: str = field(init=False)

    def __post_init__(self):
        require(type(self) is FinancialActionHistoryV1 and type(self.segments) is tuple
                and 1 <= len(self.segments) <= 64
                and all(type(s) is FinancialActionSegmentV1 for s in self.segments),
                'one to64 complete immutable physical-owner action segments required')
        plan_type = type(self.segments[0].binding.plan)
        for segment in self.segments:
            segment.validate()
            require(type(segment.binding.plan) is plan_type and plan_type in (FinancialActionPlanV2, FinancialActionPlanV6),
                    'imported action history requires one before-execution V2 or V6 plan type')
        require(len({s.binding.executed.result_identity for s in self.segments}) == len(self.segments),
                'duplicate action history execution')
        size = sum(len(s.pages.metadata_json) + sum(len(r) for _, rows in s.pages.section_rows for r in rows)
                   for s in self.segments)
        if size > 16 * 1024**2:
            raise OutcomeUnavailable('complete action history exceeds16MiB retained audit cap')
        object.__setattr__(self, 'identity', hashlib.sha256(_encode([
            self.schema, [s.identity for s in self.segments]])).hexdigest())

    def append(self, segment):
        return FinancialActionHistoryV1(segments=(*self.segments, segment))

    def to_metadata(self):
        return dict(schema=self.schema, identity=self.identity,
                    segments=[s.identity for s in self.segments],
                    scope='COMPLETE_PHYSICAL_ACTION_LIFETIME',
                    restore='EXPLICIT_IMPORTED_STATE_NOT_FULL_OWNER_RESTORE',
                    costs='ALL_NATIVE_POSTINGS_AND_FEES_ONCE_CAPITAL_EXCLUDED')

    def before_scope(self, start):
        """Return the segment that owned the account immediately before start."""
        return next((i for i in reversed(range(len(self.segments)))
                     if self.segments[i].binding.executed.request.opening_ns < start), 0)

    def reconcile(self,*,_allow_foreign_opening=False):
        rebuilt = FinancialActionHistoryV1(segments=self.segments)
        require(rebuilt.identity == self.identity, 'action history identity changed')
        plan = self.segments[0].binding.plan
        first = previous = aggregate = None
        product_profiles, closed_products = {}, set()
        prior_pages = []
        for index, segment in enumerate(self.segments):
            require(segment.binding.plan.identity == plan.identity,
                    'action history changed before-execution membership/strategy/package plan')
            detached = {}
            if type(plan) is FinancialActionPlanV6 and index > 0:
                from .financial_correction_history import detached_fill_corrections
                detached = detached_fill_corrections(segment.pages, prior_pages)
                if detached:
                    authority = segment.binding.executed.request.action_import_identity()
                    require(authority is not None, 'detached correction requires a sealed native action import')
            values = reconcile_action_cash(segment.pages, plan, _allow_imported=index > 0,
                _allow_foreign_opening=_allow_foreign_opening and index==0, _detached_corrections=detached)
            opening, terminal, changes, capital, fees, units = values
            if previous is not None:
                prior, prior_values = previous
                boundary = segment.binding.executed.request.opening_ns
                require(prior.binding.executed.request.closing_ns == boundary,
                        'action history requires contiguous nonoverlapping frontiers')
                require(prior_values[1] == opening, 'action history seven-bucket opening continuity mismatch')
                require(_positions(prior.pages, 'terminal') == _positions(segment.pages, 'opening'),
                        'action history position/basis/realized continuity mismatch')
                for suffix in ('reservations', 'reservation_resources', 'transfer_claims'):
                    require(_definitions(prior.pages, 'account.terminal_' + suffix)
                            == _definitions(segment.pages, 'account.opening_' + suffix),
                            'action history imported resource identity mismatch')
                for section in ('account.plan_accounts', 'account.plan_currencies', 'account.plan_instruments'):
                    require(_definitions(prior.pages, section) == _definitions(segment.pages, section),
                            'action history native definition/unit/limit continuity mismatch')
                require(prior.pages.metadata()['profile_revision'] == segment.pages.metadata()['profile_revision'],
                        'action history financial profile revision changed')
                product_claims = False
                product_receipts = False
                funding = False
                product_lifecycle = False
                if type(plan) is FinancialActionPlanV6:
                    from .financial_imported_funding import validate_funding_transition
                    from .financial_imported_product_claims import validate_product_claim_transition
                    from .financial_imported_product_lifecycle import validate_product_lifecycle_transition
                    product_claims = validate_product_claim_transition(prior.pages, segment,
                        detached=detached, predecessors=prior_pages)
                    import_identity = getattr(segment.binding.executed.request, 'action_import_identity', None)
                    product_receipts = callable(import_identity) and import_identity() is not None
                    funding = (product_receipts and prior.funding_handoff_digest is not None
                               and segment.funding_handoff_digest is not None)
                    if funding:
                        validate_funding_transition(prior.pages, segment.pages)
                    product_lifecycle = product_receipts and prior.product_lifecycle_digest is not None
                    if product_lifecycle:
                        validate_product_lifecycle_transition(prior.pages, segment.pages)
                if prior.boundary_obligations(product_claims=product_claims, product_receipts=product_receipts,
                                              working_orders=product_receipts, funding=funding,
                                              product_lifecycle=product_lifecycle):
                    raise OutcomeUnavailable('unrestored order/carry authority at action history boundary; use full-state durable restore')
                roots = [r for r in segment.pages.rows('account.operations') if r['parent_row'] is None]
                require(all(r['available_at'] > boundary for r in roots),
                        'same-frontier imported operations require explicit phase authority')
            if type(plan) is FinancialActionPlanV6:
                _reconcile_product_authority(segment.pages, product_profiles, closed_products, detached)
            if first is None:
                first = opening
                aggregate = [dict(changes), dict(capital), dict(fees)]
            else:
                for total, current in zip(aggregate, (changes, capital, fees), strict=True):
                    require(total.keys() == current.keys(), 'action history native currency population changed')
                    for key, value in current.items():
                        total[key] += value
            previous = segment, values
            prior_pages.append(segment.pages)
        return first, terminal, *aggregate, units


def collect_action_history(previous_results):
    if not previous_results:
        raise ValueError('actual prior financial action results required for imported lifetime history')
    from .financial_action_receipts import (
        MODELED_CAPABILITY, RECEIPT_HISTORY_KEY, ImportedActionReceiptsV1, collect_action_receipts, imported_receipts,
    )
    from .financial_imported_order_receipts import modeled_terminal_authority
    segments, receipt_rows = [], []
    for prior in previous_results:
        prefix = prior.metadata.get('financial_action_history_v1')
        if prefix is not None:
            require(not segments and type(prefix) is FinancialActionHistoryV1,
                    'one complete ordered action history prefix required')
            segments.extend(prefix.segments)
            if type(prefix.segments[0].binding.plan) is FinancialActionPlanV6:
                receipt_rows.extend(imported_receipts(prior.metadata, prefix.segments).rows)
        segment = capture_action_segment(prior)
        segments.append(segment)
        if type(segment.binding.plan) is FinancialActionPlanV6:
            if (MODELED_CAPABILITY in prior.metadata.get('financial_transport_capabilities', ())
                    and not (modeled_terminal_authority(segment.binding.executed.request)
                             and segment.terminal_feedback_digest is not None)):
                raise OutcomeUnavailable('modeled action receipts require the original owner checkpoint')
            binding = segment.binding
            receipts = collect_action_receipts(prior, binding.executed, segment.pages, binding.plan.accounts)
            receipt_rows.append((segment.identity, receipts))
    prefix = FinancialActionHistoryV1(segments=tuple(segments))
    from .financial_action_fx import FX_PREFIX_KEY, action_fx_prefix
    fx_prefix = action_fx_prefix(previous_results)
    receipts = ImportedActionReceiptsV1(rows=tuple(receipt_rows)) if receipt_rows else None
    if receipts is not None:
        imported_receipts({RECEIPT_HISTORY_KEY: receipts, FX_PREFIX_KEY: fx_prefix}, prefix.segments)
    return prefix, receipts, fx_prefix


def bind_action_history(result, prefix, receipts, fx_prefix):
    from .financial_action_fx import FX_KEY, FX_PREFIX_KEY, validate_action_fx_prefix
    from .financial_action_receipts import MODELED_CAPABILITY, RECEIPT_HISTORY_KEY
    from .financial_imported_order_receipts import modeled_terminal_authority
    binding, pages = _financial_action_context(result, allow_expiry_state=True)
    sealed_import = getattr(binding.executed.request, 'action_import_identity', None)
    expected = sealed_import() if callable(sealed_import) else None
    if (type(binding.plan) is FinancialActionPlanV6
            and MODELED_CAPABILITY in result.metadata.get('financial_transport_capabilities', ())
            and (expected is None or not modeled_terminal_authority(binding.executed.request))):
        raise OutcomeUnavailable('modeled action receipts require the original owner checkpoint')
    if receipts is not None and expected is None:
        prior = receipts.rows[-1][1]
        if prior.product_payments or prior.cash_payments:
            raise OutcomeUnavailable('pending account receipts require a sealed native stream handoff')
        if prior.terminal_order_feedback:
            raise OutcomeUnavailable('pending order receipts require a sealed native stream handoff')
    if expected is not None:
        from .financial_action_import import FinancialActionImportV1
        imported = FinancialActionImportV1(history=prefix, receipts=receipts, fx_sources=fx_prefix)
        require(imported.identity == expected, 'imported action history differs from sealed stream root')
    metadata = {**result.metadata, 'financial_action_history_v1': prefix}
    metadata.pop(FX_PREFIX_KEY, None)
    metadata.pop(RECEIPT_HISTORY_KEY, None)
    if receipts is not None:
        metadata[RECEIPT_HISTORY_KEY] = receipts
    if fx_prefix is not None:
        metadata[FX_PREFIX_KEY] = fx_prefix
    view = replace(result, metadata=MappingProxyType(metadata))
    if result.metadata.get(FX_KEY) is None or pages.metadata()['financial_status'] == 'UNPRICEABLE':
        has_complete_fx_prefix = fx_prefix is not None and all(source is not None for source in fx_prefix)
        if has_complete_fx_prefix:
            validate_action_fx_prefix(fx_prefix, prefix.segments)
        prefix.append(capture_action_segment(result, context=(binding, pages))).reconcile(_allow_foreign_opening=has_complete_fx_prefix)
    else:
        from .financial_action import financial_action_metrics
        financial_action_metrics(view)
    return view


def with_financial_action_history(result, previous_results):
    return bind_action_history(result, *collect_action_history(previous_results))
