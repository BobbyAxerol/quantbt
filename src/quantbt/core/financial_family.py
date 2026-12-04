"""Immutable public-family declarations for the existing financial owner.

This is an identity and requirements boundary, not an intent compiler. Native
requests retain every quantity, clock, fee, execution and accounting decision.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..contracts._shared import ContractError, content_digest, require_identifier
from ..contracts.identity import AccountIdentityV1, AssetIdentityV1, InstrumentIdentityV1
from ..contracts.profiles import ProfileRefV1
from .order_execution import OrderExecutionInstrument, _integer, _tuple

ARBITRAGE_FAMILIES = (
    "basis", "calendar_spread", "funding", "stat_arb_pair", "index_basket",
    "triangular", "cross_exchange", "spot_perp_cash_carry", "options_vol",
)
FAMILY_DOMAINS = (
    "orders", "packages", "carry", "products", "joint_risk", "liquidity",
    "transfers", "prefunded_partitions",
)
GUARDED_FAMILY_DOMAINS = (
    "amm", "chain_finality", "gas", "reorg", "bridge", "flash_loan", "lp",
    "corporate_actions", "coupons", "complex_deliverables", "american_exercise",
    "physical_delivery", "quanto", "historical_venue_exact", "observed_rfq",
    "observed_native_spread",
)


def _unique(items, key, name):
    values = [key(item) for item in items]
    if len(values) != len(set(values)):
        raise ContractError("FAMILY_DUPLICATE_BINDING", name, "bindings must be one-to-one")


@dataclass(frozen=True, slots=True, kw_only=True)
class FamilyAssetBinding:
    identity: AssetIdentityV1
    currency: int

    def __post_init__(self):
        if type(self.identity) is not AssetIdentityV1:
            raise TypeError("identity must be AssetIdentityV1")
        _integer(self.currency, "currency", high=(1 << 16) - 1)


@dataclass(frozen=True, slots=True, kw_only=True)
class FamilyAccountBinding:
    identity: AccountIdentityV1
    account: int

    def __post_init__(self):
        if type(self.identity) is not AccountIdentityV1:
            raise TypeError("identity must be AccountIdentityV1")
        _integer(self.account, "account", high=(1 << 32) - 1)


@dataclass(frozen=True, slots=True, kw_only=True)
class FamilyInstrumentBinding:
    identity: InstrumentIdentityV1
    alias: str
    definition: OrderExecutionInstrument
    accounts: tuple[int, ...]

    def __post_init__(self):
        if type(self.identity) is not InstrumentIdentityV1:
            raise TypeError("identity must be InstrumentIdentityV1")
        if type(self.definition) is not OrderExecutionInstrument:
            raise TypeError("definition must be OrderExecutionInstrument")
        require_identifier(self.alias, "alias")
        _tuple(self.accounts, "accounts", int)
        if not self.accounts or len(self.accounts) != len(set(self.accounts)):
            raise ValueError("instrument accounts must be nonempty and distinct")
        for account in self.accounts:
            _integer(account, "accounts", high=(1 << 32) - 1)


@dataclass(frozen=True, slots=True, kw_only=True)
class FamilyExecutionSpec:
    """Bind stable identities to request-local IDs without creating wallets.

    profile_scope describes the requested rule basis, never a certification.
    This is a supplied-intent path, not a translation of legacy arbitrage specs.
    """

    family: str
    assets: tuple[FamilyAssetBinding, ...]
    accounts: tuple[FamilyAccountBinding, ...]
    instruments: tuple[FamilyInstrumentBinding, ...]
    domain_requirements: tuple[str, ...] = ("orders",)
    profiles: tuple[ProfileRefV1, ...] = ()
    profile_scope: str = "generic_modeled"
    schema_version: int = field(default=1, init=False)

    def __post_init__(self):
        if self.family not in (*ARBITRAGE_FAMILIES, "receipt_debt_hedge", "european_options_hedge", "portfolio"):
            raise ContractError("FAMILY_UNKNOWN", "family", "declare a registered economic family")
        if self.profile_scope not in ("generic_modeled", "current_rules_counterfactual", "historical_profile_requested"):
            raise ContractError("FAMILY_PROFILE_SCOPE", "profile_scope", "unknown profile evidence scope")
        for name, kind in (("assets", FamilyAssetBinding), ("accounts", FamilyAccountBinding),
                           ("instruments", FamilyInstrumentBinding), ("profiles", ProfileRefV1)):
            values = getattr(self, name)
            _tuple(values, name, kind)
            if any(type(value) is not kind for value in values):
                raise TypeError(f"{name} must contain exact {kind.__name__} records")
            if name != "profiles" and not values:
                raise ValueError(f"{name} must be nonempty")
        _tuple(self.domain_requirements, "domain_requirements", str)
        if (any(type(value) is not str or value not in (*FAMILY_DOMAINS, *GUARDED_FAMILY_DOMAINS)
                for value in self.domain_requirements)
                or len(set(self.domain_requirements)) != len(self.domain_requirements)):
            raise ContractError("FAMILY_DOMAIN", "domain_requirements", "declare distinct known domains")
        if "orders" not in self.domain_requirements:
            raise ContractError("FAMILY_DOMAIN", "domain_requirements", "the family route requires orders")
        if self.family in ("triangular", "cross_exchange") and "packages" not in self.domain_requirements:
            raise ContractError("FAMILY_DOMAIN", "domain_requirements", "this family requires packages")
        if self.family == "cross_exchange" and "prefunded_partitions" not in self.domain_requirements:
            raise ContractError("FAMILY_DOMAIN", "domain_requirements", "cross-exchange requires explicit partitions")
        if self.family in ("european_options_hedge", "options_vol") and "products" not in self.domain_requirements:
            raise ContractError("FAMILY_DOMAIN", "domain_requirements", "options require product lifecycle inputs")
        for name, native_key in (("assets", "currency"), ("accounts", "account")):
            values = getattr(self, name)
            _unique(values, lambda value: value.identity.key, name)
            _unique(values, lambda value: getattr(value, native_key), name)
        _unique(self.instruments, lambda value: value.identity.key, "instruments")
        _unique(self.instruments, lambda value: value.definition.symbol, "instruments")
        _unique(self.instruments, lambda value: value.alias, "instruments")
        positions = tuple(value for value in self.instruments if value.definition.kind == "position")
        _unique(positions, lambda value: value.definition.instrument, "instruments")
        _unique(self.profiles, lambda value: (value.kind, value.profile_id), "profiles")
        currencies = {value.currency for value in self.assets}
        accounts = {value.account: value.identity for value in self.accounts}
        for value in self.instruments:
            definition = value.definition
            if definition.kind == "spot" and not {definition.base, definition.quote} <= currencies:
                raise ContractError("FAMILY_ASSET_BINDING", "instruments", "spot currencies need asset identities")
            if not set(value.accounts) <= accounts.keys():
                raise ContractError("FAMILY_ACCOUNT_BINDING", "instruments", "instrument references an undeclared account")
            for account in value.accounts:
                identity = accounts[account]
                if (identity.venue, identity.legal_entity) != (value.identity.venue, value.identity.legal_entity):
                    raise ContractError("FAMILY_PARTITION", "instruments", "instrument and account custody scopes differ")
        kinds = {value.definition.kind for value in self.instruments}
        if self.family == "spot_perp_cash_carry" and kinds != {"spot", "position"}:
            raise ContractError("FAMILY_SHAPE", "instruments", "spot-perp requires spot and position instruments")
        if self.family == "index_basket" and len(self.instruments) < 3:
            raise ContractError("FAMILY_SHAPE", "instruments", "an index basket requires at least three instruments")
        if self.family == "triangular":
            edges = {frozenset((value.definition.base, value.definition.quote)) for value in self.instruments}
            used = {currency for edge in edges for currency in edge}
            if len(self.instruments) != 3 or kinds != {"spot"} or len(edges) != 3 or len(used) != 3:
                raise ContractError("FAMILY_SHAPE", "instruments", "triangle requires three distinct spot edges on three assets")
        if self.family == "cross_exchange" and len({(value.identity.venue, value.identity.legal_entity)
                                                    for value in self.accounts}) < 2:
            raise ContractError("FAMILY_PARTITION", "accounts", "cross-exchange requires at least two custody scopes")
        if self.family == "cross_exchange" and len({(value.identity.venue, value.identity.legal_entity)
                                                    for value in self.instruments}) < 2:
            raise ContractError("FAMILY_PARTITION", "instruments", "cross-exchange requires instruments in distinct custody scopes")

    @property
    def fingerprint(self):
        return content_digest(self)
