"""Before-execution action membership on partitioned physical native accounts."""
from dataclasses import asdict, dataclass, field
import hashlib

from .financial_outcome_pages import _encode
from .outcome_source import OutcomeInvalid


def _require(condition, message):
    if not condition:
        raise OutcomeInvalid(message)


@dataclass(frozen=True, slots=True, kw_only=True)
class FinancialActionScopeV1:
    action_id: str
    accounts: tuple[int, ...]
    strategy_id: str | None = None
    package_id: int | None = None

    def __post_init__(self):
        _require(type(self) is FinancialActionScopeV1, 'exact financial action scope required')
        _require(type(self.action_id) is str and bool(self.action_id.strip()), 'nonblank action ID required')
        _require(type(self.accounts) is tuple and 1 <= len(self.accounts) <= 64
                 and all(type(a) is int and 0 <= a < 1 << 32 for a in self.accounts)
                 and len(set(self.accounts)) == len(self.accounts),
                 'one to64 distinct physical account IDs required')
        _require(self.strategy_id is None or type(self.strategy_id) is str and bool(self.strategy_id.strip()),
                 'nonblank declared strategy label required')
        _require(self.package_id is None or type(self.package_id) is int and 0 <= self.package_id < 1 << 64,
                 'exact declared package ID required')


@dataclass(frozen=True, slots=True, kw_only=True)
class FinancialActionPlanV2:
    actions: tuple[FinancialActionScopeV1, ...]
    reporting_currency: int
    completion: str = 'all_obligations_discharged_and_actual_conversion_v1'
    schema: str = field(default='quantbt.financial-action-plan.v2', init=False)

    def __post_init__(self):
        _require(type(self) is FinancialActionPlanV2, 'exact financial action plan V2 required')
        _require(type(self.actions) is tuple and 1 <= len(self.actions) <= 64
                 and all(type(a) is FinancialActionScopeV1 for a in self.actions),
                 'one to64 immutable action scopes required')
        for action in self.actions:
            action.__post_init__()
        names = [a.action_id for a in self.actions]
        accounts = [account for a in self.actions for account in a.accounts]
        _require(len(set(names)) == len(names), 'distinct action IDs required')
        _require(len(set(accounts)) == len(accounts), 'physical accounts cannot belong to overlapping actions')
        _require(type(self.reporting_currency) is int and 0 <= self.reporting_currency < 1 << 16,
                 'exact reporting currency ID required')
        _require(self.completion == 'all_obligations_discharged_and_actual_conversion_v1',
                 'unsupported partitioned action completion contract')

    @property
    def identity(self):
        self.__post_init__()
        return hashlib.sha256(_encode(asdict(self))).hexdigest()

    @property
    def accounts(self):
        return tuple(account for action in self.actions for account in action.accounts)

    def validate_request(self, request):
        from .financial_execution_binding import _component
        self.__post_init__()
        component, _ = _component(request)
        _require(component is not None, 'partitioned actions require an explicit audited native request')
        _require(len(component.accounts) == len(self.accounts)
                 and set(component.accounts) == set(self.accounts),
                 'action scopes must partition every requested physical account')
        _require(component.reporting_currency == self.reporting_currency,
                 'action reporting currency differs from actual execution request')


@dataclass(frozen=True, slots=True, kw_only=True)
class FinancialActionPlanV6:
    """Disjoint physical linear actions closed by actual client dispatch."""

    actions: tuple[FinancialActionScopeV1, ...]
    reporting_currency: int
    completion: str = 'physical_cash_and_actual_client_receipt_v1'
    schema: str = field(default='quantbt.financial-action-plan.v6', init=False)

    def __post_init__(self):
        _require(type(self) is FinancialActionPlanV6, 'exact financial action plan V6 required')
        FinancialActionPlanV2(actions=self.actions, reporting_currency=self.reporting_currency)
        _require(self.completion == 'physical_cash_and_actual_client_receipt_v1'
                 and all(scope.package_id is None for scope in self.actions),
                 'V6 requires physical account actions with actual client receipt')

    @property
    def accounts(self):
        return tuple(account for scope in self.actions for account in scope.accounts)

    @property
    def identity(self):
        self.__post_init__()
        return hashlib.sha256(_encode(asdict(self))).hexdigest()

    def validate_request(self, request, *, execution_source=None, imported=False):
        from .financial_action_receipts import CAPABILITY, MODELED_CAPABILITY
        from .financial_actual_clock import CAPABILITY as CLOCK_CAPABILITY
        from .financial_audit import FinancialAuditedReplayRequestV2
        from .financial_imported_order_receipts import MODELED_TERMINAL_CAPABILITY, MODELED_WORKING_CAPABILITY
        from .financial_transport import FinancialExecutionRequestV1
        from .order_risk_observations import RecordedOrderRiskObservationPlanV1, recorded_linear_product_risk_capabilities

        self.__post_init__()
        modeled = (type(request) is FinancialExecutionRequestV1
                   and MODELED_CAPABILITY in request.handshake.required_capabilities)
        _require(modeled or execution_source is None or execution_source == 'recorded_reports',
                 'V6 action streams require the recorded_reports execution source or modeled receipt capability')
        _require(type(request) is FinancialExecutionRequestV1
                 and type(request.financial) is FinancialAuditedReplayRequestV2
                 and {CAPABILITY, CLOCK_CAPABILITY}.issubset(request.handshake.required_capabilities),
                 'V6 requires an audited typed native request with actual clock and receipt capabilities')
        FinancialActionPlanV2(actions=self.actions, reporting_currency=self.reporting_currency).validate_request(request)
        component = request.financial
        terminal_handoff = MODELED_TERMINAL_CAPABILITY in request.handshake.required_capabilities
        working_handoff = MODELED_WORKING_CAPABILITY in request.handshake.required_capabilities
        _require(not terminal_handoff or modeled, 'modeled terminal handoff requires modeled action receipts')
        _require(not working_handoff or terminal_handoff,
                 'modeled working handoff requires modeled terminal receipt authority')
        if modeled:
            self._validate_modeled_request(component, execution_source, imported, terminal_handoff, working_handoff)
            return
        from .financial_action_debt import qualified_opening_balance, qualified_raw_operation
        from .financial_action_transfers import opening_claim_receivables, qualified_transfer_operation
        from .financial_direct_corrections import CAPABILITY as RAW_CORRECTION_IMPORT, qualifies
        from .order_financial_revision import CAPABILITY as RAW_CORRECTION
        raw_corrections = tuple(op for op in component.operations if op.kind == 'correction')
        if raw_corrections:
            required = {RAW_CORRECTION}
            if imported:
                required.add(RAW_CORRECTION_IMPORT)
            _require(required.issubset(request.handshake.required_capabilities)
                     and all(qualifies(op) for op in raw_corrections),
                     'V6 raw linear corrections require a position-fill replacement and native correction authority')
        receivables = opening_claim_receivables(component)
        opening_receivables = {(owner, currency): counts[5] for owner, currency, counts in component.opening_balances
                               if counts[5]}
        imported_debt = any(any(counts[3:5]) for _, _, counts in component.opening_balances)
        bundle = component.order_bundle
        products = component.product_bundle
        has_expiry = False
        if products is not None:
            _require(bool(recorded_linear_product_risk_capabilities(component)),
                     'V6 product settlement requires recorded gross linear product risk authority')
            has_expiry = any(row.kind in ('expiry', 'expiry_retire_orders_v1') for row in products.events)
        _require(execution_source is None or imported or not (component.opening_positions or imported_debt),
                 'imported positions or debt require complete prior action history before opening a native action stream')
        _require(execution_source is None or imported or not component.opening_transfer_claims,
                 'imported transfer claims require complete prior action history before opening a native action stream')
        _require(all(instrument.product == 'linear' for instrument in component.instruments)
                 and not (component.observation_plan or component.risk_request)
                 and (imported or not component.opening_reservations)
                 and all(qualified_opening_balance(counts, transfer_receivable=receivables.get((owner, currency), 0),
                                                   imported=imported, allow_reserved=imported and bool(component.opening_reservations))
                         for owner, currency, counts in component.opening_balances)
                 and (all(opening_receivables.get(key, 0) >= amount for key, amount in receivables.items())
                      if imported else receivables == opening_receivables)
                 and all(qualified_raw_operation(op) or qualified_transfer_operation(op) or op.kind == 'correction'
                         for op in component.operations)
                 and (component.carry_bundle is None or all(
                     row.kind in ('mark', 'mark_invalidate', 'fx', 'fx_invalidate',
                                  'funding_entitlement', 'funding_payment', 'funding_correction')
                     for row in component.carry_bundle.events)),
                 'V6 requires qualified cash, debt or transfer claims, ordinary native fills and supported carries')
        from .order_recorded import recorded_fill_rows
        reports = tuple(recorded_fill_rows(bundle.recorded_reports)) if bundle is not None else ()
        _require(bundle is not None and type(bundle.risk_observation_plan) is RecordedOrderRiskObservationPlanV1
                 and not (bundle.decision_times or bundle.business_response_plan or bundle.fee_profiles or bundle.definition_events)
                 and all(row.command.action == 'cancel'
                         or row.command.action == 'amend' and row.command.demand_unit == 'lots'
                         or row.command.action == 'place' and row.command.reduce_only
                         for row in bundle.scheduled_commands)
                 and all((row.mode == 'cumulative' and row.report_revision == 0 and row.quantity_lots > 0)
                         if row.operation is None else
                         (row.operation.kind == 'position_fill' or row.operation.kind == 'correction'
                          and row.operation.replacement is not None and row.operation.replacement.kind == 'position_fill')
                         for row in reports),
                 'V6 requires scheduled reduce-only placements, owned lot amendments or cancellations, and recorded linear exit facts')
        placements = {}
        for row in bundle.scheduled_commands:
            if row.command.action == 'place':
                order_id = row.command.order_id
                instant = row.received_at, row.microstep
                placements[order_id] = min(instant, placements.get(order_id, instant))
        for row in bundle.scheduled_commands:
            action = row.command.action
            if action in ('amend', 'cancel'):
                earlier = placements.get(row.command.order_id)
                command = 'amendment' if action == 'amend' else 'cancellation'
                _require((earlier is None and imported) or earlier is not None and earlier < (row.received_at, row.microstep),
                         f'V6 {command} requires the earlier declared reduce-only placement for that order')
        if execution_source is None:
            _require((bundle.scheduled_commands and bundle.recorded_reports)
                     or (has_expiry and not bundle.scheduled_commands and not bundle.recorded_reports),
                     'V6 requires recorded order exits or a dedicated linear expiry without order ingress')
        if any(row.operation is not None and row.operation.kind == 'correction' for row in reports):
            _require('order_recorded_working_linear_reduction_correction_v1' in request.handshake.required_capabilities,
                     'V6 recorded corrections require the native linear reduction correction capability')

    def _validate_modeled_request(self, component, execution_source, imported, terminal_handoff, working_handoff):
        from .order_execution import OrderExecutionBundle
        from .order_maintenance import KIND as MAINTENANCE_CHECK
        from .order_risk_observations import OrderRiskObservationPlanV2

        _require(execution_source in (None, 'native') and (not imported or terminal_handoff),
                 'modeled receipt actions require their original modeled owner')
        carried_orders = imported and working_handoff
        _require(component.admission == 'model_proposal'
                 and component.carry_bundle is not None
                 and all(instrument.product == 'linear' for instrument in component.instruments)
                 and (imported or not component.opening_positions)
                 and (carried_orders or not component.opening_reservations)
                 and not (component.opening_transfer_claims or component.operations
                          or component.product_bundle or component.observation_plan)
                 and all(counts[0] >= 0 and (carried_orders or not counts[1]) and not any(counts[2:])
                         for _, _, counts in component.opening_balances)
                 and all(row.kind in ('mark', 'mark_invalidate', 'fx', 'fx_invalidate', 'funding_entitlement',
                                      'funding_payment', 'funding_correction', MAINTENANCE_CHECK)
                         for row in component.carry_bundle.events),
                 'modeled receipt actions require original linear positions, cash and supported carry')
        bundle = component.order_bundle
        _require(type(bundle) is OrderExecutionBundle
                 and type(bundle.risk_observation_plan) is OrderRiskObservationPlanV2
                 and bundle.profile.report_mode == 'incremental'
                 and any(binding.kind == 'position' for binding in bundle.instruments)
                 and not (bundle.recorded_reports or bundle.decision_times or bundle.algorithm_bundle
                          or bundle.package_bundle)
                 and all(row.command.action == 'cancel' or row.command.demand_unit == 'lots'
                         for row in bundle.scheduled_commands),
                 'modeled receipt actions require static incremental orders with a linear book and live V2 risk')
        if working_handoff:
            _require(not (bundle.liquidity_bundle or bundle.fee_profiles or bundle.definition_events),
                     'modeled working handoff requires ordinary static opportunity definitions')
        if carried_orders:
            _require(bundle.business_response_plan is None and all(
                event.kind in ('mark', 'mark_invalidate', 'fx', 'fx_invalidate') for event in component.carry_bundle.events),
                'imported modeled working owner requires ordinary orders and price observations')
        elif imported:
            validate_modeled_terminal_inputs(component)


def validate_modeled_terminal_inputs(component):
    bundle = component.order_bundle
    _require(not (bundle.scheduled_commands or bundle.opportunities or bundle.liquidity_bundle
                  or bundle.business_response_plan or bundle.fee_profiles or bundle.definition_events
                  or component.carry_bundle.events),
             'imported modeled terminal owner accepts only already-booked client receipts')


@dataclass(frozen=True, slots=True, kw_only=True)
class FinancialActionPlanV3:
    """Native package and actor authority on disjoint physical accounts.

    V2 package IDs remain labels. V3 binds one actual sequential trade package
    to each account before execution; it does not allocate a shared account.
    """
    actions: tuple[FinancialActionScopeV1, ...]
    reporting_currency: int
    completion: str = 'native_package_obligations_and_received_knowledge_v1'
    schema: str = field(default='quantbt.financial-action-plan.v3', init=False)

    def __post_init__(self):
        _require(type(self) is FinancialActionPlanV3, 'exact financial action plan V3 required')
        FinancialActionPlanV2(actions=self.actions, reporting_currency=self.reporting_currency)
        _require(self.completion == 'native_package_obligations_and_received_knowledge_v1',
                 'unsupported native package action completion contract')
        _require(all(len(a.accounts) == 1 and a.package_id is not None for a in self.actions),
                 'V3 requires one physical account and explicit package ID per action')
        _require(len({a.package_id for a in self.actions}) == len(self.actions),
                 'distinct native package IDs required')

    @property
    def identity(self):
        self.__post_init__()
        return hashlib.sha256(_encode(asdict(self))).hexdigest()

    @property
    def accounts(self):
        return tuple(account for action in self.actions for account in action.accounts)

    def validate_request(self, request):
        from .financial_execution_binding import _component
        from .package_execution import PackageTrade
        self.__post_init__()
        FinancialActionPlanV2(actions=self.actions, reporting_currency=self.reporting_currency).validate_request(request)
        component, _ = _component(request)
        bundle = component.order_bundle
        packages = None if bundle is None else bundle.package_bundle
        _require(packages is not None and packages.schema_version == 1,
                 'V3 requires an explicit native package bundle V1')
        _require(bundle.algorithm_bundle is None and not bundle.scheduled_commands
                 and not bundle.decision_times and not bundle.recorded_reports,
                 'V3 package action does not admit algorithms or external command/report ingress')
        expected = {(a.package_id, a.accounts[0]) for a in self.actions}
        actual = {(p.package_id, p.account) for p in packages.plans}
        _require(len(packages.plans) == len(expected) and actual == expected,
                 'V3 actions must match every actual requested package and physical owner')
        for package in packages.plans:
            _require(package.policy == 'sequential' and package.locus == 'client'
                     and package.hedge is None and not package.risk_recovery
                     and package.sweep_currency == self.reporting_currency
                     and all(type(n) is PackageTrade and not n.recovery for n in package.nodes),
                     'V3 requires client sequential trade packages with reporting-currency sweep; '
                     'financial nodes, hedge and recovery need separate authority')


@dataclass(frozen=True, slots=True, kw_only=True)
class _OwnedSpotPackagePlan:
    actions: tuple[FinancialActionScopeV1, ...]
    reporting_currency: int

    def _validate(self, completion):
        _require(type(self.actions) is tuple and 1 <= len(self.actions) <= 64
                 and all(type(a) is FinancialActionScopeV1 for a in self.actions),
                 'one to64 immutable action scopes required')
        for action in self.actions:
            action.__post_init__()
            _require(len(action.accounts) == 1 and action.package_id is not None,
                     'V4 requires one physical account and explicit package ID per action')
        _require(len({a.action_id for a in self.actions}) == len(self.actions), 'distinct action IDs required')
        _require(len({a.package_id for a in self.actions}) == len(self.actions),
                 'distinct native package IDs required')
        _require(type(self.reporting_currency) is int and 0 <= self.reporting_currency < 1 << 16,
                 'exact reporting currency ID required')
        _require(self.completion == completion,
                 'unsupported owned spot package completion contract')

    @property
    def identity(self):
        self.__post_init__()
        return hashlib.sha256(_encode(asdict(self))).hexdigest()

    @property
    def accounts(self):
        return tuple(dict.fromkeys(scope.accounts[0] for scope in self.actions))

    def validate_request(self, request):
        from .financial_execution_binding import _component
        from .order_execution import OrderExecutionBundle
        from .package_execution import PackageExecutionBundle, PackageExecutionBundleV3, PackageTrade

        self.__post_init__()
        component, _ = _component(request)
        _require(component is not None and set(component.accounts) == set(self.accounts)
                 and component.reporting_currency == self.reporting_currency,
                 'V4 requires an explicit audited request with the declared owners and currency')
        _require(not (component.operations or component.instruments or component.opening_positions
                      or component.opening_reservations or component.opening_transfer_claims
                      or component.product_bundle or component.risk_request
                      or component.carry_bundle is not None and component.carry_bundle.events),
                 'V4 requires original spot package orders with no external financial ingress or liabilities')
        _require(all(currency == self.reporting_currency and counts[0] >= 0 and not any(counts[1:])
                     for _, currency, counts in component.opening_balances)
                 and all(currency.principal_limit == 0 for currency in component.currencies),
                 'V4 requires opening cash in the reporting currency')
        bundle = component.order_bundle
        _require(type(bundle) is OrderExecutionBundle
                 and type(bundle.package_bundle) in (PackageExecutionBundle, PackageExecutionBundleV3),
                 'V4 requires an explicit native package bundle V1 or cash-budget V3')
        packages = bundle.package_bundle
        _require(not (bundle.algorithm_bundle or bundle.liquidity_bundle or bundle.initial_risk
                      or bundle.risk_observation_plan or bundle.business_response_plan
                      or bundle.scheduled_commands or bundle.decision_times or bundle.recorded_reports
                      or bundle.fee_profiles or bundle.definition_events or packages.quotes
                      or packages.risk_updates or packages.hedge_updates),
                 'V4 requires fixed spot definitions and package-owned order and feedback ingress')
        expected = {(a.package_id, a.accounts[0]) for a in self.actions}
        _require({(p.package_id, p.account) for p in packages.plans} == expected,
                 'V4 actions must match every actual requested package and physical owner')
        intermediate_quotes = type(self) is FinancialActionPlanV5
        for asset in bundle.instruments:
            _require(asset.kind == 'spot' and (intermediate_quotes or asset.quote == self.reporting_currency)
                     and all(fee.currency == self.reporting_currency for fee in (*asset.maker_fees, *asset.taker_fees)),
                     'owned spot packages require reporting-currency fees'
                     if intermediate_quotes else 'V4 requires direct reporting-currency spot trades and fees')
        for package in packages.plans:
            _require(package.policy == 'sequential' and package.locus == 'client'
                     and package.sweep_currency == self.reporting_currency
                     and package.hedge is None and not package.risk_recovery
                     and package.recovery_policy == 'abandon'
                     and all(type(n) is PackageTrade and not n.recovery and n.resource is None
                             and n.command.demand_unit == 'lots' for n in package.nodes),
                     'V4 requires sequential client spot packages with fixed lots and direct cash sweep')


@dataclass(frozen=True, slots=True, kw_only=True)
class FinancialActionPlanV4(_OwnedSpotPackagePlan):
    """Direct spot cash and received-report authority by native package.

    Actions may share physical cash and liquidity. Each action needs its own
    uniquely identified package and must discharge the inventory it acquired.
    """

    completion: str = 'owned_spot_package_and_terminal_receipt_v1'
    schema: str = field(default='quantbt.financial-action-plan.v4', init=False)

    def __post_init__(self):
        _require(type(self) is FinancialActionPlanV4, 'exact financial action plan V4 required')
        self._validate('owned_spot_package_and_terminal_receipt_v1')


@dataclass(frozen=True, slots=True, kw_only=True)
class FinancialActionPlanV5(_OwnedSpotPackagePlan):
    """Owned spot packages with actual conversion of their own native cash."""

    completion: str = 'owned_spot_package_actual_conversion_and_terminal_receipt_v1'
    schema: str = field(default='quantbt.financial-action-plan.v5', init=False)

    def __post_init__(self):
        _require(type(self) is FinancialActionPlanV5, 'exact financial action plan V5 required')
        self._validate('owned_spot_package_actual_conversion_and_terminal_receipt_v1')
