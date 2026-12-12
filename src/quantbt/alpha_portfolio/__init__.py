"""Typed configuration for the shared-account alpha portfolio."""

from .registry import ComponentRegistration, ComponentRegistry, ResolvedComponent
from .spec import AccountSpec, AlphaPortfolioSpec, AlphaSpec, ComponentRef, InitialFunds
from ._allocation import StaticAllocation
from ._binding import PortfolioMarket, RunManifest
from ._capital import CapitalIntent
from ._result import AlphaContribution, AlphaPortfolioResult

from .nav_targets import NettedNavBatchV1
from .netted_intents import NettedTargetBatchV1
from .owned_orders import SharedOrderPlanV1, SharedOrderResultV1
from .shared_netting import NettedMarketV1, SharedNettingV1

__all__ = [
    "NettedMarketV1",
    "NettedNavBatchV1",
    "NettedTargetBatchV1",
    "SharedNettingV1",
    "SharedOrderPlanV1",
    "SharedOrderResultV1",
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
