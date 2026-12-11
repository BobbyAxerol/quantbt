"""Typed configuration for the shared-account alpha portfolio."""

from .registry import ComponentRegistration, ComponentRegistry, ResolvedComponent
from .spec import AccountSpec, AlphaPortfolioSpec, AlphaSpec, ComponentRef, InitialFunds
from ._allocation import StaticAllocation
from ._binding import PortfolioMarket, RunManifest
from ._capital import CapitalIntent
from ._result import AlphaContribution, AlphaPortfolioResult

__all__ = [
    "AccountSpec",
    "AlphaContribution",
    "AlphaPortfolioResult",
    "AlphaPortfolioSpec",
    "AlphaSpec",
    "CapitalIntent",
    "ComponentRef",
    "ComponentRegistration",
    "ComponentRegistry",
    "InitialFunds",
    "PortfolioMarket",
    "ResolvedComponent",
    "RunManifest",
    "StaticAllocation",
]
