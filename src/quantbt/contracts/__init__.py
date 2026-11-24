"""Versioned ingress contracts shared by preparation and execution adapters."""

from importlib import import_module


_EXPORTS = {
    "ContractError": "._shared",
    **{name: ".identity" for name in (
        "AssetIdentityV1", "InstrumentIdentityV1", "AccountIdentityV1", "PhysicalPositionKeyV1",
        "AttributionKeyV1", "InstrumentAliasV1", "IdentityRegistryV1")},
    **{name: ".profiles" for name in (
        "RevisionWindowV1", "ProfileRefV1", "ProfileRevisionV1", "ProductUnitsV1", "InstrumentDefinitionV1")},
    **{name: ".catalog" for name in ("DefinitionBindingV1", "InstrumentCatalogV1")},
    **{name: ".compatibility" for name in ("BoundaryHandshakeV1", "ChartFieldContractV1", "require_native_boundary")},
    **{name: ".numeric" for name in (
        "PriceDomain", "QuantityUnit", "RoundingMode", "PricePurpose", "BudgetMode", "FeeCurrencyRole",
        "DecimalQuantumV1", "QuantityV1", "PricePolicyV1", "CurrencyRoundingPolicyV1", "NumericToleranceV1",
        "common_lot_step", "quote_budget_to_base", "validate_rate")},
    **{name: ".data" for name in (
        "DataIntervalV1", "OpeningStateV1", "DataLayerV1", "DataRequirementV1",
        "DataCapabilityManifestV1", "DataCapabilityRequestV1", "preflight_data_capabilities")},
    **{name: ".bundle" for name in ("QualifiedMiniBundle", "read_mini_bundle")},
    **{name: ".information" for name in (
        "InformationKeyV1", "InformationRevisionV1", "InformationSelectionV1",
        "InformationViewV1", "BoundInformationViewV1")},
    **{name: ".intrabar_multi_tp" for name in ("IntrabarMultiTpPlanV1", "MultiTpTargetV1")},
}

__all__ = list(_EXPORTS)


def __getattr__(name):
    if name not in _EXPORTS:
        raise AttributeError(name)
    value = getattr(import_module(_EXPORTS[name], __name__), name)
    globals()[name] = value
    return value
