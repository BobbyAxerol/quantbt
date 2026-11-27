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
