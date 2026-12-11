"""Canonical configuration for the flat shared-account portfolio contract."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, fields, replace
from decimal import Decimal, InvalidOperation
import re
from types import MappingProxyType

from ..contracts._shared import (
    ContractError,
    canonical_json,
    content_digest,
    require_digest,
    require_identifier,
    strict_json,
)
from ..contracts.numeric import DecimalQuantumV1

_SCHEMA_VERSION = 1
_MAX_JSON_BYTES = 1_048_576
_MAX_PARAM_DEPTH = 32
_MAX_SAFE_INTEGER = (1 << 53) - 1
_RETENTIONS = ("score", "compact", "audit")
_UNSET = object()
_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}")
_DECIMAL = re.compile(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?")


def _identifier(value, path):
    require_identifier(value, path)
    if not _IDENTIFIER.fullmatch(value):
        raise ContractError("INVALID_IDENTITY", path, "expected a stable ASCII identifier")
    return value


def _decimal_text(value, path, *, positive=False):
    if type(value) not in (Decimal, str, int, float):
        raise ContractError("INVALID_DECIMAL", path, "expected a decimal-compatible scalar")
    try:
        if type(value) is str and (len(value) > 100 or not _DECIMAL.fullmatch(value)):
            raise ValueError("expected a bounded decimal string")
        number = value if type(value) is Decimal else Decimal(str(value))
        if not number.is_finite() or abs(number.as_tuple().exponent) > 40:
            raise ValueError("expected a finite decimal with a bounded exponent")
        if positive and number <= 0:
            raise ValueError("amount must be positive")
        if not number:
            return "0"
        normalized = DecimalQuantumV1(number.copy_abs()).step
        return format(normalized.copy_negate() if number.is_signed() else normalized, "f")
    except (InvalidOperation, ValueError) as error:
        raise ContractError("INVALID_DECIMAL", path, str(error)) from error


def _record(data, record, path, *, optional=()):
    if type(data) not in (dict, MappingProxyType):
        raise ContractError("INVALID_FIELDS", path, "expected a configuration object")
    expected = {field.name for field in fields(record)}
    if any(type(key) is not str for key in data):
        raise ContractError("INVALID_FIELDS", path, "field names must be strings")
    missing = expected - data.keys() - set(optional)
    extra = data.keys() - expected
    if missing or extra:
        raise ContractError("INVALID_FIELDS", path, "unknown or missing configuration fields",
                            details={"missing": sorted(missing), "unknown": sorted(extra)})
    return dict(data)


def _sequence(value, path):
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes, bytearray)):
        raise ContractError("INVALID_FIELDS", path, "expected a sequence")
    return tuple(value)


def _freeze_param(value, path, depth=0, *, allow_tag=True):
    if depth > _MAX_PARAM_DEPTH:
        raise ContractError("NON_SERIALIZABLE_PARAM", path, "parameter nesting exceeds the supported limit")
    if value is None or type(value) in (bool, str):
        return value
    if type(value) is int:
        if abs(value) > _MAX_SAFE_INTEGER:
            raise ContractError("PARAM_INTEGER_RANGE", path, "integer exceeds JSON portable precision")
        return value
    if type(value) is Decimal:
        return MappingProxyType({"$decimal": _decimal_text(value, path)})
    if type(value) in (tuple, list):
        return tuple(_freeze_param(item, f"{path}[{index}]", depth + 1) for index, item in enumerate(value))
    if type(value) in (dict, MappingProxyType):
        if any(type(key) is not str or not key for key in value):
            raise ContractError("INVALID_PARAM_KEY", path, "parameter keys must be nonempty strings")
        if allow_tag and set(value) == {"$decimal"}:
            tagged = value["$decimal"]
            if type(tagged) is not str:
                raise ContractError("INVALID_DECIMAL", path, "a decimal tag requires a string")
            return MappingProxyType({"$decimal": _decimal_text(tagged, path)})
        if any(key.startswith("$") for key in value):
            raise ContractError("RESERVED_PARAM_KEY", path, "only the exact decimal tag may use a reserved key")
        return MappingProxyType({
            key: _freeze_param(value[key], f"{path}.{key}", depth + 1) for key in sorted(value)
        })
    raise ContractError("NON_SERIALIZABLE_PARAM", path, "use JSON values or an explicit Decimal parameter")


def _plain(value):
    if isinstance(value, Mapping):
        return {key: _plain(item) for key, item in value.items()}
    if isinstance(value, tuple):
        return [_plain(item) for item in value]
    return value


@dataclass(frozen=True, slots=True)
class ComponentRef:
    ref: str
    version: str
    code_sha256: str
    params: Mapping

    def __post_init__(self):
        _identifier(self.ref, "component.ref")
        _identifier(self.version, "component.version")
        object.__setattr__(self, "code_sha256", require_digest(self.code_sha256, "component.code_sha256"))
        if type(self.params) not in (dict, MappingProxyType):
            raise ContractError("INVALID_FIELDS", "component.params", "expected a parameter mapping")
        object.__setattr__(self, "params", _freeze_param(self.params, "component.params", allow_tag=False))

    @classmethod
    def from_dict(cls, data, *, path="component"):
        return cls(**_record(data, cls, path))

    def to_dict(self):
        return {"ref": self.ref, "version": self.version, "code_sha256": self.code_sha256, "params": _plain(self.params)}


@dataclass(frozen=True, slots=True)
class AccountSpec:
    id: str
    backend: str
    contract: str
    product: str
    mode: str
    currency: str
    cash_quantum: str
    admission: str
    risk_profile: str

    def __post_init__(self):
        for field in fields(self):
            if field.name != "cash_quantum":
                _identifier(getattr(self, field.name), f"account.{field.name}")
        object.__setattr__(self, "cash_quantum", _decimal_text(self.cash_quantum, "account.cash_quantum", positive=True))

    @classmethod
    def from_dict(cls, data, *, path="account"):
        return cls(**_record(data, cls, path))

    def to_dict(self):
        return {field.name: getattr(self, field.name) for field in fields(self)}


@dataclass(frozen=True, slots=True)
class InitialFunds:
    account_id: str
    currency: str
    amount: str

    def __post_init__(self):
        _identifier(self.account_id, "initial_funds.account_id")
        _identifier(self.currency, "initial_funds.currency")
        object.__setattr__(self, "amount", _decimal_text(self.amount, "initial_funds.amount", positive=True))

    @classmethod
    def from_dict(cls, data, *, path="initial_funds"):
        return cls(**_record(data, cls, path))

    def to_dict(self):
        return {"account_id": self.account_id, "currency": self.currency, "amount": self.amount}


@dataclass(frozen=True, slots=True)
class AlphaSpec:
    id: str
    instruments: tuple[str, ...]
    strategy: ComponentRef
    intent_kind: str
    needs_feedback: bool
    data_role: str
    account_id: str | None = None

    def __post_init__(self):
        for name in ("id", "intent_kind", "data_role"):
            _identifier(getattr(self, name), f"alpha.{name}")
        if self.account_id is not None:
            _identifier(self.account_id, "alpha.account_id")
        if type(self.strategy) is not ComponentRef:
            raise ContractError("INVALID_FIELDS", "alpha.strategy", "expected a ComponentRef")
        if type(self.needs_feedback) is not bool:
            raise ContractError("INVALID_FEEDBACK_FLAG", "alpha.needs_feedback", "expected an exact boolean")
        instruments = tuple(_identifier(value, "alpha.instruments")
                            for value in _sequence(self.instruments, "alpha.instruments"))
        if not instruments:
            raise ContractError("MISSING_UNIVERSE", "alpha.instruments", "expected at least one instrument")
        if len(set(instruments)) != len(instruments):
            raise ContractError("DUPLICATE_INSTRUMENT", "alpha.instruments", "instruments must be unique")
        object.__setattr__(self, "instruments", tuple(sorted(instruments)))

    @classmethod
    def from_dict(cls, data, *, path="alpha", default_account=None):
        optional = ("account_id",) if default_account is not None else ()
        value = _record(data, cls, path, optional=optional)
        if default_account is not None:
            value.setdefault("account_id", default_account)
        value["strategy"] = ComponentRef.from_dict(value["strategy"], path=f"{path}.strategy")
        return cls(**value)

    def to_dict(self):
        return {"id": self.id, "instruments": list(self.instruments), "strategy": self.strategy.to_dict(),
                "intent_kind": self.intent_kind, "needs_feedback": self.needs_feedback,
                "data_role": self.data_role, "account_id": self.account_id}


@dataclass(frozen=True, slots=True)
class AlphaPortfolioSpec:
    schema_version: int
    portfolio_id: str
    reporting_currency: str
    initial_funds: tuple[InitialFunds, ...]
    accounts: tuple[AccountSpec, ...]
    alphas: tuple[AlphaSpec, ...]
    capital_policy: ComponentRef
    risk_policy: ComponentRef | None = None
    admission_policy: ComponentRef | None = None
    retention: str = "audit"

    def __post_init__(self):
        _require_schema(self.schema_version)
        _identifier(self.portfolio_id, "portfolio_id")
        _identifier(self.reporting_currency, "reporting_currency")
        if type(self.retention) is not str or self.retention not in _RETENTIONS:
            raise ContractError("INVALID_RETENTION", "retention", "expected score, compact or audit")
        accounts = _sequence(self.accounts, "accounts")
        funds = _sequence(self.initial_funds, "initial_funds")
        alphas = _sequence(self.alphas, "alphas")
        if len(accounts) != 1 or type(accounts[0]) is not AccountSpec:
            raise ContractError("TOPOLOGY_UNSUPPORTED", "accounts", "expected one physical account")
        if len(funds) != 1 or type(funds[0]) is not InitialFunds:
            raise ContractError("FUNDING_BINDING", "initial_funds", "expected one opening funding row")
        account, funding = accounts[0], funds[0]
        if self.reporting_currency != account.currency:
            raise ContractError("FX_PROFILE_UNSUPPORTED", "reporting_currency", "expected the native account currency")
        if funding.account_id != account.id or funding.currency != account.currency:
            raise ContractError("FUNDING_BINDING", "initial_funds[0]", "funding must belong to the selected account and currency")
        try:
            DecimalQuantumV1(account.cash_quantum).count(funding.amount)
        except ContractError as error:
            raise ContractError("FUNDING_QUANTUM", "initial_funds[0].amount", str(error)) from error
        if not alphas or any(type(alpha) is not AlphaSpec for alpha in alphas):
            raise ContractError("INVALID_FIELDS", "alphas", "expected at least one AlphaSpec")
        owners = {self.portfolio_id}
        instruments = set()
        for index, alpha in enumerate(alphas):
            path = f"alphas[{index}]"
            if alpha.id in owners:
                raise ContractError("DUPLICATE_OWNER", f"{path}.id", "owner IDs must be distinct from each other and the root")
            if alpha.account_id != account.id:
                raise ContractError("UNKNOWN_ACCOUNT", f"{path}.account_id", "alpha must bind to the selected account")
            if instruments.intersection(alpha.instruments):
                raise ContractError("OVERLAPPING_OWNER_UNIVERSE", f"{path}.instruments", "alpha instrument sets must be disjoint")
            owners.add(alpha.id)
            instruments.update(alpha.instruments)
        for name in ("capital_policy", "risk_policy", "admission_policy"):
            policy = getattr(self, name)
            if type(policy) is not ComponentRef and (policy is not None or name == "capital_policy"):
                raise ContractError("INVALID_FIELDS", name, "expected a ComponentRef")
        object.__setattr__(self, "accounts", accounts)
        object.__setattr__(self, "initial_funds", funds)
        object.__setattr__(self, "alphas", tuple(sorted(alphas, key=lambda alpha: alpha.id)))

    @classmethod
    def from_dict(cls, data):
        if type(data) in (dict, MappingProxyType) and "schema_version" in data:
            _require_schema(data["schema_version"])
        value = _record(data, cls, "spec", optional=("risk_policy", "admission_policy", "retention"))
        for name, row_type in (("accounts", AccountSpec), ("initial_funds", InitialFunds), ("alphas", AlphaSpec)):
            value[name] = tuple(row_type.from_dict(row, path=f"{name}[{index}]")
                                for index, row in enumerate(_sequence(value[name], name)))
        for name in ("capital_policy", "risk_policy", "admission_policy"):
            if value.get(name) is not None:
                value[name] = ComponentRef.from_dict(value[name], path=name)
        return cls(**value)

    @classmethod
    def from_json(cls, payload):
        if type(payload) is not str:
            raise ContractError("INVALID_FIELDS", "spec", "expected JSON text")
        try:
            if len(payload.encode("utf-8")) > _MAX_JSON_BYTES:
                raise ValueError("configuration exceeds the JSON size limit")
            value = strict_json(payload)
        except (ValueError, RecursionError) as error:
            raise ContractError("INVALID_FIELDS", "spec", str(error)) from error
        return cls.from_dict(value)

    @classmethod
    def from_simple(cls, *, initial_capital, alphas, account, capital_policy,
                    reporting_currency=None, risk_policy=None, admission_policy=None,
                    portfolio_id="root", retention="audit"):
        if type(account) is not AccountSpec:
            account = AccountSpec.from_dict(account)
        rows = []
        for index, alpha in enumerate(_sequence(alphas, "alphas")):
            if type(alpha) is AlphaSpec:
                rows.append(replace(alpha, account_id=account.id) if alpha.account_id is None else alpha)
            else:
                rows.append(AlphaSpec.from_dict(alpha, path=f"alphas[{index}]", default_account=account.id))
        capital = _component(capital_policy, "capital_policy")
        risk = _component(risk_policy, "risk_policy")
        admission = _component(admission_policy, "admission_policy")
        return cls(_SCHEMA_VERSION, portfolio_id, account.currency if reporting_currency is None else reporting_currency,
                   (InitialFunds(account.id, account.currency, initial_capital),), (account,), tuple(rows),
                   capital, risk, admission, retention)

    def to_dict(self):
        result = {"schema_version": self.schema_version, "portfolio_id": self.portfolio_id,
                  "reporting_currency": self.reporting_currency, "retention": self.retention}
        for name in ("accounts", "initial_funds", "alphas"):
            result[name] = [record.to_dict() for record in getattr(self, name)]
        for name in ("capital_policy", "risk_policy", "admission_policy"):
            value = getattr(self, name)
            result[name] = None if value is None else value.to_dict()
        return result

    def to_json(self):
        payload = canonical_json(self.to_dict())
        if len(payload) > _MAX_JSON_BYTES:
            raise ContractError("INVALID_FIELDS", "spec", "configuration exceeds the JSON size limit")
        return payload

    @property
    def fingerprint(self):
        return content_digest(self.to_dict())

    @property
    def spec_fingerprint(self):
        return self.fingerprint

    @property
    def economic_fingerprint(self):
        value = self.to_dict()
        del value["retention"]
        return content_digest(value)


def _require_schema(value):
    if type(value) is not int or value != _SCHEMA_VERSION:
        raise ContractError("SCHEMA_VERSION", "schema_version", "only version 1 is supported")


def _component(value, path):
    if value is None or type(value) is ComponentRef:
        return value
    return ComponentRef.from_dict(value, path=path)


def normalize_alpha_portfolio(*, spec=_UNSET, initial_capital=_UNSET, alphas=_UNSET, account=_UNSET,
                              capital_policy=_UNSET, reporting_currency=_UNSET, risk_policy=_UNSET,
                              admission_policy=_UNSET, portfolio_id=_UNSET, retention=_UNSET):
    """Normalize one input form without invoking a strategy or admitting funds."""
    values = dict(initial_capital=initial_capital, alphas=alphas, account=account, capital_policy=capital_policy,
                  reporting_currency=reporting_currency, risk_policy=risk_policy,
                  admission_policy=admission_policy, portfolio_id=portfolio_id, retention=retention)
    supplied = {name: value for name, value in values.items() if value is not _UNSET}
    if spec is not _UNSET:
        if supplied:
            raise ContractError("INVALID_CONFIG_CONFLICT", "spec", "spec cannot be combined with Simple fields",
                                details={"fields": sorted(supplied)})
        return spec if type(spec) is AlphaPortfolioSpec else AlphaPortfolioSpec.from_dict(spec)
    required = {"initial_capital", "alphas", "account", "capital_policy"}
    if missing := required - supplied.keys():
        raise ContractError("INVALID_FIELDS", "spec", "missing Simple fields", details={"missing": sorted(missing)})
    return AlphaPortfolioSpec.from_simple(**supplied)
