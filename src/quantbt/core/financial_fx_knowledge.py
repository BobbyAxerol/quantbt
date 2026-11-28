"""Read actual native FX knowledge; no scheduler, account or timestamp guess."""
from bisect import bisect_left
import math

from .financial_fx_fixing import FinancialFxQuoteV1
from .financial_fx_source import FinancialActionFxSourceV1
from .financial_action_cash import require
from .financial_action_plan import FinancialActionPlanV3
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
        self.trace={} if source.chronology is None else {r['event_id']:r for r in source.chronology.rows()}
        self.package_orders = frozenset()
        if type(source.segment.binding.plan) is FinancialActionPlanV3:
            headers = {row['package_row']: row['account'] for row in source.pages.rows('package.headers')}
            self.package_orders = frozenset((headers[row['package_row']], row['id'])
                                            for row in source.pages.rows('package.orders'))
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

    @staticmethod
    def _event_identity(node,event):
        require(all(node[k]==getattr(event,k) for k in
            ('event_id','economic_at','available_at','source_id','source_sequence'))
            and node['received_at']==(event.available_at if event.received_at is None else event.received_at),
            'original FX event differs from actual native clocks/source')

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
        if (root['kind'] == 'SpotFill' and root['revision'] == 0
                and root['source_event_id'] == operation_id
                and (root['account'], root['correlation_id']) in self.package_orders):
            cause = self.events.get(root['causation_id'])
            if (cause is not None and cause['role'] == 'order' and cause['actor'] == 'Exchange'
                    and cause['phase'] == 'Execution'
                    and all(cause[key] == root[key] for key in ('economic_at', 'available_at'))):
                return dict(cause, binding='NATIVE_PACKAGE_SPOT_FILL_CAUSE')
        # Carry funding explicitly records its economic event in correlation_id;
        # source_event_id identifies the derived financial operation instead.
        if root['kind']=='SettledCashflow' and root['channel']=='Funding':
            event=self.carry.get(root['correlation_id']);row=self.trace.get(root['correlation_id'])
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
            quote_event_id=quote.event_id,quote_dispatch_ordinal=quote.dispatch_ordinal,
            root_binding=node.get('binding','ACTUAL_NATIVE_CLOCK'),journal_root_row=node.get('journal_root_row'),
            quote_economic_at=quote.economic_at,quote_available_at=quote.available_at,
            quote_revision=quote.revision,quote_maximum_age_ns=quote.maximum_age_ns)

    def quote_at_opening(self,currency):
        quote=self.initial.get(currency)
        if quote is None:raise OutcomeUnavailable('foreign opening cash lacks its original FX observation')
        at=self.source.segment.binding.executed.request.opening_ns
        value=quote.at(at)
        return value,dict(currency=currency,value_hex=quote.value_hex,fixing_at_ns=at,
            quote_economic_at=quote.economic_at,quote_available_at=quote.available_at,
            quote_revision=quote.revision,quote_maximum_age_ns=quote.maximum_age_ns,
            baseline='BEFORE_FIRST_NATIVE_DISPATCH')
