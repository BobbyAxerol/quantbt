"""Read actual native FX knowledge; no scheduler, account or timestamp guess."""
from bisect import bisect_left
from decimal import Decimal
import math

from .financial_fx_fixing import FinancialFxQuoteV1
from .financial_fx_source import FinancialActionFxSourceV1
from .financial_action_cash import require
from .financial_actual_clock import generated_spot_dispatch
from .financial_action_plan import FinancialActionPlanV3
from .financial_imported_order_receipts import modeled_terminal_authority
from .financial_imported_funding import funding_inputs
from .financial_replay import FinancialPrice
from .order_recorded import recorded_fill_rows
from .order_risk_observations import validate_recorded_order_risk_continuity
from .outcome_source import OutcomeUnavailable

class FinancialFxKnowledgeV1:
    """Transient bounded index over one immutable executed source."""
    def __init__(self,source):
        require(type(source) is FinancialActionFxSourceV1,'exact actual FX source required')
        source.validate();self.source=source;component=source.component
        self.events={} if source.clock_binding is None else {r['event_id']:r for r in source.clock_binding.clock.events()}
        self.bound={} if source.clock_binding is None else {r['operation_id']:r for r in source.clock_binding.clock.roots()}
        self.roots={r['operation_id']:r for r in source.pages.rows('account.operations') if r['parent_row'] is None}
        self.raw={r.operation_id:r for r in component.operations}
        require(len(self.raw)==len(component.operations),'distinct original raw FX operation identities required')
        self.carry={} if component.carry_bundle is None else {e.event_id:e for e in component.carry_bundle.events}
        self.funding_inputs = funding_inputs(source)
        self.trace={} if source.chronology is None else {r['event_id']:r for r in source.chronology.rows()}
        self.package_orders = frozenset()
        if type(source.segment.binding.plan) is FinancialActionPlanV3:
            headers = {row['package_row']: row['account'] for row in source.pages.rows('package.headers')}
            self.package_orders = frozenset((headers[row['package_row']], row['id'])
                                            for row in source.pages.rows('package.orders'))
        self.spot_links = self._spot_links(source.pages)
        bundle = component.order_bundle
        self.recorded_spot_reports = {}
        self.original_spot_fees = {}
        if bundle is not None:
            for report in recorded_fill_rows(bundle.recorded_reports):
                fact = report.operation
                if report.report_revision == 0 and fact is not None and fact.kind == 'spot_fill':
                    self.recorded_spot_reports.setdefault((report.order_id, report.report_id), []).append(report)
        if self.recorded_spot_reports:
            spot_rows = {root['row'] for root in self.roots.values() if root['kind'] == 'SpotFill'}
            for fee in source.pages.rows('account.fees'):
                if fee['operation_row'] in spot_rows:
                    self.original_spot_fees.setdefault(fee['operation_row'], []).append(
                        (fee['currency'], fee['count'], fee['source_id']))
        self.initial={};self.updates={};self.derived={}
        for currency,price in enumerate(component.fx):
            if price is not None:
                require(type(price.value) is float and math.isfinite(price.value) and price.value>0,
                    'positive finite original native FX quote required')
                self.initial[currency]=FinancialFxQuoteV1(currency=currency,value_hex=price.value.hex(),
                    economic_at=price.economic_at,available_at=price.available_at,revision=price.revision,
                    maximum_age_ns=price.maximum_age_ns)
        for event in self.carry.values():
            node=self.events.get(event.event_id)
            if node is None:continue  # Registered future input is not actual knowledge.
            if event.kind=='share_ratio':
                self.derived.setdefault(event.payload[0],[]).append(node['dispatch_ordinal'])
                continue
            if event.kind not in ('fx','fx_invalidate'):continue
            require(node['role']=='other' and node['actor']=='Exchange' and node['phase']=='Observation',
                'FX input lacks actual native observation dispatch')
            self._event_identity(node,event)
            currency=event.payload[0];row=self.trace.get(event.event_id)
            require(row is not None and row['disposition']==1 and row['currency']==currency
                and row['economic_at']==event.economic_at and row['available_at']==event.available_at,
                'FX quote lacks its actual retained native observation')
            try:value=None if event.kind=='fx_invalidate' else float(event.reference)
            except (ValueError,OverflowError) as error:
                from .outcome_source import OutcomeInvalid
                raise OutcomeInvalid('FX observation input is not a finite native quote') from error
            if value is not None:require(math.isfinite(value) and value>0,'positive finite observed native FX required')
            quote=FinancialFxQuoteV1(currency=currency,value_hex=None if value is None else value.hex(),
                economic_at=event.economic_at,available_at=event.available_at,revision=event.revision,
                maximum_age_ns=event.payload[1] if event.kind=='fx' else 0,
                event_id=event.event_id,dispatch_ordinal=node['dispatch_ordinal'])
            self.updates.setdefault(currency,[]).append(quote)
        for currency,values in self.updates.items():
            values.sort(key=lambda q:q.dispatch_ordinal)
        self.ordinals={c:tuple(q.dispatch_ordinal for q in values) for c,values in self.updates.items()}
        self.source_authority = None
        self.inherited_quote_witnesses = {}

    def inherit_quote_witnesses(self, predecessor):
        """Retain exact predecessor dispatch evidence for carried opening quotes."""
        predecessor.validate_successor_opening(self.source.component)
        for currency in self.initial:
            updates = predecessor.updates.get(currency)
            if updates:
                quote = updates[-1]
                node = predecessor.events[quote.event_id]
                self.inherited_quote_witnesses[currency] = dict(
                    quote_event_id=quote.event_id, quote_dispatch_ordinal=quote.dispatch_ordinal,
                    quote_segment_identity=predecessor.source.segment.identity,
                    quote_source_id=node['source_id'], quote_source_sequence=node['source_sequence'],
                )
            elif currency in predecessor.inherited_quote_witnesses:
                self.inherited_quote_witnesses[currency] = predecessor.inherited_quote_witnesses[currency]

    def inherit_funding_inputs(self, predecessor):
        if predecessor.source.segment.funding_handoff_digest is None or not any(
            row['role'] == 'imported_funding' for row in self.events.values()
        ):
            return
        closing = predecessor.source.segment.binding.executed.request.closing_ns
        for identity, event in predecessor.funding_inputs.items():
            if event.available_at > closing:
                require(self.funding_inputs.setdefault(identity, event) == event,
                        'inherited funding FX input differs from the original source')

    def _quote_dispatch_witness(self, quote):
        if quote.event_id is None and quote.currency in self.inherited_quote_witnesses:
            return self.inherited_quote_witnesses[quote.currency]
        return dict(quote_event_id=quote.event_id, quote_dispatch_ordinal=quote.dispatch_ordinal)

    def continue_source_authority(self, predecessor):
        """Retain the native source clock even when an owner has no new FX."""
        inherited = predecessor.source_authority if predecessor is not None else None
        if inherited is None and not any(event.kind == 'fx_invalidate' for event in self.carry.values()):
            return
        authority = {} if inherited is None else inherited.copy()
        for currency, updates in self.updates.items():
            for quote in updates:
                event = self.carry[quote.event_id]
                prior = authority.get(currency)
                if prior is not None:
                    require(event.source_id == prior.source_id and event.source_sequence > prior.source_sequence
                            and event.revision >= prior.revision and event.economic_at >= prior.economic_at
                            and event.available_at >= prior.available_at
                            and (prior.kind != 'fx_invalidate' or event.kind != 'fx'
                                 or event.economic_at > prior.economic_at),
                            'retrograde/conflicting FX witness across imported V6 owners')
                authority[currency] = event
        self.source_authority = authority

    def imported_source_rows(self):
        if self.source_authority is None:
            return None
        return tuple((currency, event.event_id, event.source_id, event.source_sequence, event.economic_at,
                      event.available_at, event.received_at if event.received_at is not None else event.available_at,
                      event.revision, event.payload[1] if event.kind == 'fx_invalidate' else None)
                     for currency, event in sorted(self.source_authority.items()))

    def validate_successor_opening(self, component):
        """Check the successor's initial frame and policy against its predecessor."""
        self._validate_successor_marks(component.marks)
        frontier = self.source.segment.binding.executed.request.closing_ns
        predecessor = self.source.component
        require(len(component.fx) == len(predecessor.fx),
                'imported V6 opening FX currency dimensions changed')
        for currency, opening in enumerate(component.fx):
            if self.derived.get(currency):
                raise OutcomeUnavailable('imported V6 derived FX requires full-state durable restore')
            updates = self.updates.get(currency)
            terminal = updates[-1] if updates else self.initial.get(currency)
            if terminal is None:
                require(opening is None, 'imported V6 opening FX differs from sealed predecessor')
                continue
            if terminal.value_hex is None:
                require(opening is None and self.source_authority is not None
                        and currency in self.source_authority
                        and self.source_authority[currency].event_id == terminal.event_id,
                        'imported V6 invalidated FX must remain absent until native recovery')
                continue
            expected = (terminal.value_hex, terminal.economic_at, terminal.available_at,
                        terminal.revision, terminal.maximum_age_ns)
            require(terminal.available_at <= frontier and opening is not None
                    and (float(opening.value).hex(), opening.economic_at, opening.available_at,
                         opening.revision, opening.maximum_age_ns) == expected,
                    'imported V6 opening FX differs from sealed predecessor')
        validate_recorded_order_risk_continuity(predecessor, component, frontier,
            modeled=modeled_terminal_authority(self.source.segment.binding.executed.request))

    def _validate_successor_marks(self, opening_marks):
        terminal = list(self.source.component.marks)
        require(len(terminal) == len(opening_marks), 'imported V6 opening mark dimensions changed')
        observed = sorted(
            ((self.events[event.event_id]['dispatch_ordinal'], event)
             for event in self.carry.values() if event.kind == 'mark' and event.event_id in self.events),
            key=lambda pair: pair[0],
        )
        for _, event in observed:
            node = self.events[event.event_id]
            self._event_identity(node, event)
            trace = self.trace.get(event.event_id)
            require(node['role'] == 'other' and node['actor'] == 'Exchange' and node['phase'] == 'Observation'
                    and trace is not None and trace['disposition'] == 1 and trace['currency'] is None
                    and trace['economic_at'] == event.economic_at and trace['available_at'] == event.available_at,
                    'mark lacks its actual retained native observation')
            instrument, max_age = event.payload
            require(0 <= instrument < len(terminal), 'observed mark has unknown instrument')
            try:
                value = float(event.reference)
            except (ValueError, OverflowError) as error:
                from .outcome_source import OutcomeInvalid
                raise OutcomeInvalid('mark observation input is not a finite native price') from error
            require(math.isfinite(value), 'finite observed native mark required')
            terminal[instrument] = FinancialPrice(value, event.economic_at, event.available_at, event.revision, max_age)
        frontier = self.source.segment.binding.executed.request.closing_ns
        for opening, prior in zip(opening_marks, terminal, strict=True):
            require(opening == prior and (prior is None or prior.available_at <= frontier),
                    'imported V6 opening mark differs from sealed predecessor')

    @staticmethod
    def _event_identity(node,event):
        require(all(node[k]==getattr(event,k) for k in
            ('event_id','economic_at','available_at','source_id','source_sequence'))
            and node['received_at']==(event.available_at if event.received_at is None else event.received_at),
            'original FX event differs from actual native clocks/source')

    def _spot_links(self, pages):
        if 'carry.execution_links' not in pages.metadata()['sections']:
            return {}
        by_operation = {}
        for row in pages.rows('carry.execution_links'):
            operation_id = row['operation_id']
            root = self.roots.get(operation_id)
            if root is not None and root['kind'] == 'SpotFill':
                require(row['source_id'] == operation_id and operation_id not in by_operation,
                        'native spot execution root does not have an exact unique report link')
                by_operation[operation_id] = row['order_id'], row['report_id']
        return by_operation

    def _recorded_spot_dispatch(self, root, link):
        candidates = []
        for report in self.recorded_spot_reports.get(link, ()):
            fact = report.operation
            if fact.operation_id != root['operation_id']:
                continue
            node = self.events.get(report.event_id)
            if node is None:
                continue
            self._event_identity(node, report)
            require(node['role'] == 'recorded_report' and node['actor'] == 'Exchange'
                    and node['phase'] == 'Execution',
                    'recorded spot fill lacks its actual exchange execution dispatch')
            native_payload = tuple(root[name] for name in ('account', 'base', 'quote', 'base_count'))
            require(fact.payload == native_payload and Decimal(fact.price) == Decimal(root['price'])
                    and all(getattr(fact, name) == root[name] for name in (
                        'source_event_id', 'economic_at', 'available_at', 'definition_revision', 'revision'))
                    and fact.fees == tuple(self.original_spot_fees.get(root['row'], ())),
                    'recorded spot fill differs from the original native financial posting or fee')
            candidates.append(node)
        if candidates:
            return dict(min(candidates, key=lambda node: node['dispatch_ordinal']),
                        binding='RECORDED_REPORT')

    def _generated_spot_dispatch(self, root, order_id, binding):
        cause = generated_spot_dispatch(root, order_id, self.events)
        if cause is not None:
            return dict(cause, binding=binding)

    def root_dispatch(self,operation_id):
        root=self.roots.get(operation_id)
        require(root is not None,'FX monetary root is absent from original native owner')
        raw=self.raw.get(operation_id)
        if raw is not None:
            require(all(root[k]==getattr(raw,k) for k in ('operation_id','source_event_id','economic_at',
                'available_at','revision','definition_revision')),'raw FX monetary root differs from original input')
            if self.source.clock_binding is None:
                return dict(event_id=None,dispatch_ordinal=None,at_ns=root['available_at'],
                    journal_root_row=root['row'],binding='STATIC_NATIVE_JOURNAL_WITH_BOUND_CONSTANT_FX_INPUT')
            node=self.events.get(operation_id)
            require(node is not None and node['role']=='raw_financial' and node['actor']=='Exchange'
                and node['phase']=='Execution' and node['economic_at']==root['economic_at']
                and node['available_at']==root['available_at'],'raw FX root lacks actual execution dispatch')
            return node
        bound=self.bound.get(operation_id)
        if bound is not None and bound['event_id'] is not None:
            return self.events[bound['event_id']]
        if root['kind'] == 'SpotFill':
            package = root['account'], root['correlation_id']
            if package in self.package_orders:
                cause = self._generated_spot_dispatch(root, package[1], 'NATIVE_PACKAGE_SPOT_FILL_CAUSE')
                if cause is not None:
                    return cause
            link = None if self.package_orders else self.spot_links.get(operation_id)
            if link is not None:
                recorded = self._recorded_spot_dispatch(root, link)
                if recorded is not None:
                    return recorded
                cause = self._generated_spot_dispatch(root, link[0], 'NATIVE_ORDER_SPOT_FILL_CAUSE')
                if cause is not None:
                    return cause
        # Carry funding explicitly records its economic event in correlation_id;
        # source_event_id identifies the derived financial operation instead.
        if root['kind']=='SettledCashflow' and root['channel']=='Funding':
            event=self.funding_inputs.get(root['correlation_id']);row=self.trace.get(root['correlation_id'])
            node=self.events.get(root['correlation_id'])
            if event is not None and event.kind in ('funding_payment','funding_correction') and node is not None:
                self._event_identity(node,event)
                require(node['actor']=='Exchange' and node['role']=='other' and row is not None
                    and (row['account'],row['currency'],row['amount_count'],row['disposition'],
                        row['economic_at'],row['available_at'])==(root['account'],root['currency'],root['count'],0,
                        root['economic_at'],root['available_at']),
                    'funding FX root differs from its actual payment/adjustment observation')
                return node
        raise OutcomeUnavailable('monetary FX root lacks qualified original native dispatch authority')

    def quote_at_root(self,operation_id,currency):
        node=self.root_dispatch(operation_id);ordinal=node['dispatch_ordinal']
        if ordinal is not None and any(value<ordinal for value in self.derived.get(currency,())):
            raise OutcomeUnavailable('derived share FX needs its own actual quote lineage')
        index=-1 if ordinal is None else bisect_left(self.ordinals.get(currency,()),ordinal)-1
        quote=self.updates[currency][index] if index>=0 else self.initial.get(currency)
        if quote is None:raise OutcomeUnavailable('native FX observation is missing at monetary dispatch')
        value=quote.at(node['at_ns'])
        return value,dict(operation_id=operation_id,root_event_id=node['event_id'],root_dispatch_ordinal=ordinal,
            fixing_at_ns=node['at_ns'],currency=currency,value_hex=quote.value_hex,
            root_binding=node.get('binding','ACTUAL_NATIVE_CLOCK'),journal_root_row=node.get('journal_root_row'),
            quote_economic_at=quote.economic_at,quote_available_at=quote.available_at,
            quote_revision=quote.revision,quote_maximum_age_ns=quote.maximum_age_ns,
            **self._quote_dispatch_witness(quote))

    def quote_at_opening(self,currency):
        quote=self.initial.get(currency)
        if quote is None:raise OutcomeUnavailable('foreign opening cash lacks its original FX observation')
        at=self.source.segment.binding.executed.request.opening_ns
        value=quote.at(at)
        return value,dict(currency=currency,value_hex=quote.value_hex,fixing_at_ns=at,
            quote_economic_at=quote.economic_at,quote_available_at=quote.available_at,
            quote_revision=quote.revision,quote_maximum_age_ns=quote.maximum_age_ns,
            baseline='BEFORE_FIRST_NATIVE_DISPATCH')

    def quote_before_scope(self, currency, start):
        updates = self.updates.get(currency, ())
        quote = next((row for row in reversed(updates) if self.events[row.event_id]['at_ns'] < start),
                     self.initial.get(currency))
        if quote is None:
            raise OutcomeUnavailable('scope opening foreign cash lacks an original FX observation')
        return quote.at(start), dict(currency=currency, fixing_at_ns=start, value_hex=quote.value_hex,
            quote_economic_at=quote.economic_at, quote_available_at=quote.available_at,
            quote_revision=quote.revision, quote_maximum_age_ns=quote.maximum_age_ns,
            baseline='BEFORE_FIRST_DISPATCH_AT_SCOPE_START', **self._quote_dispatch_witness(quote))
