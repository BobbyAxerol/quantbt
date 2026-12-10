"""Typed configuration for the shared-account alpha portfolio."""

from .registry import ComponentRegistration, ComponentRegistry, ResolvedComponent
from .spec import AccountSpec, AlphaPortfolioSpec, AlphaSpec, ComponentRef, InitialFunds

__all__ = [
    "AccountSpec",
    "AlphaPortfolioSpec",
    "AlphaSpec",
    "ComponentRef",
    "ComponentRegistration",
    "ComponentRegistry",
    "InitialFunds",
    "ResolvedComponent",
]
