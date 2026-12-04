"""Stable physical identities, independent of display symbols and rule revisions."""

from __future__ import annotations

from dataclasses import dataclass

from ._shared import ContractError, content_digest, require_identifier


class _Identity:
    @property
    def key(self) -> str:
        return f"{self.namespace}:{content_digest(self)}"

    def _validate(self, *names):
        for name in names:
            require_identifier(getattr(self, name), name)


@dataclass(frozen=True)
class AssetIdentityV1(_Identity):
    """A wrapped asset or receipt is not its underlying, nor another issuer's IOU."""

    issuer: str
    network: str
    native_asset_id: str
    namespace = "asset"

    def __post_init__(self):
        self._validate("issuer", "network", "native_asset_id")


@dataclass(frozen=True)
class InstrumentIdentityV1(_Identity):
    venue: str
    legal_entity: str
    product_id: str
    namespace = "instrument"

    def __post_init__(self):
        self._validate("venue", "legal_entity", "product_id")


@dataclass(frozen=True)
class AccountIdentityV1(_Identity):
    venue: str
    legal_entity: str
    account: str
    subaccount: str
    namespace = "account"

    def __post_init__(self):
        self._validate("venue", "legal_entity", "account", "subaccount")


@dataclass(frozen=True)
class PhysicalPositionKeyV1:
    account_id: str
    instrument_id: str
    position_side: str = "net"

    def __post_init__(self):
        require_identifier(self.account_id, "account_id")
        require_identifier(self.instrument_id, "instrument_id")
        if self.position_side not in ("net", "long", "short"):
            raise ContractError("POSITION_SIDE", "position_side", "expected net, long or short")


@dataclass(frozen=True)
class AttributionKeyV1:
    """A bookkeeping view references a physical key; it creates no collateral."""

    physical_position: PhysicalPositionKeyV1
    book_id: str
    alpha_id: str

    def __post_init__(self):
        if not isinstance(self.physical_position, PhysicalPositionKeyV1):
            raise ContractError("POSITION_KEY", "physical_position", "expected a physical position key")
        require_identifier(self.book_id, "book_id")
        require_identifier(self.alpha_id, "alpha_id")


@dataclass(frozen=True)
class InstrumentAliasV1:
    alias: str
    instrument_id: str

    def __post_init__(self):
        require_identifier(self.alias, "alias")
        require_identifier(self.instrument_id, "instrument_id")


@dataclass(frozen=True)
class IdentityRegistryV1:
    assets: tuple[AssetIdentityV1, ...]
    instruments: tuple[InstrumentIdentityV1, ...]
    aliases: tuple[InstrumentAliasV1, ...]
    accounts: tuple[AccountIdentityV1, ...] = ()

    def __post_init__(self):
        for field, kind in (("assets", AssetIdentityV1), ("instruments", InstrumentIdentityV1),
                            ("accounts", AccountIdentityV1), ("aliases", InstrumentAliasV1)):
            items = tuple(getattr(self, field))
            if any(not isinstance(item, kind) for item in items):
                raise ContractError("IDENTITY_TYPE", field, f"expected {kind.__name__}")
            keys = [item.alias if field == "aliases" else item.key for item in items]
            if len(keys) != len(set(keys)):
                raise ContractError("ALIAS_COLLISION" if field == "aliases" else "DUPLICATE_IDENTITY",
                                    field, "identities must be unique; aliases cannot overwrite bindings")
            object.__setattr__(self, field, tuple(sorted(items, key=lambda item: item.alias if field == "aliases" else item.key)))
        instruments = {item.key for item in self.instruments}
        if any(item.instrument_id not in instruments for item in self.aliases):
            raise ContractError("MISSING_BINDING", "aliases", "alias refers to an undeclared stable instrument")
        if any(item.alias in instruments and item.alias != item.instrument_id for item in self.aliases):
            raise ContractError("ALIAS_COLLISION", "aliases", "an alias cannot shadow another canonical identity")

    def resolve(self, alias: str) -> str:
        if alias in {item.key for item in self.instruments}:
            return alias
        for item in self.aliases:
            if item.alias == alias:
                return item.instrument_id
        raise ContractError("MISSING_BINDING", "symbol", f"no explicit identity binding for {alias!r}")

    def dense_ids(self, symbols) -> tuple[str, ...]:
        """Map once in the existing market-column order, never in a per-bar loop."""
        ids = tuple(self.resolve(str(symbol)) for symbol in symbols)
        if not ids:
            raise ContractError("MISSING_BINDING", "symbols", "at least one physical instrument is required")
        if len(set(ids)) != len(ids):
            raise ContractError("DUPLICATE_PHYSICAL_INSTRUMENT", "symbols", "two columns alias the same inventory")
        return ids
