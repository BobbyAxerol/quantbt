"""Explicit native research presets share the retained account authority."""
import math

from .domain_financial_history import financial_history_panels
from .domain_financial_packages import financial_package_panels
from .domain_financial_fees import financial_fee_panel
from .domain_types import DomainPanel


def financial_research_panels(result):
    native, metadata = result.native,result.metadata
    value = getattr(native,"nav",None)
    nav = "UNAVAILABLE" if value is None or not math.isfinite(value) else str(value)
    identity = DomainPanel("native_history:identity", "Native account identity and terminal status",
        "producer metadata and reporting numeraire",
        facts=(("Numeraire",str(metadata.get("reporting_numeraire","UNAVAILABLE"))),
               ("Terminal NAV",nav),("Financial status",str(getattr(native,"status","UNAVAILABLE"))),
               ("Lifecycle status",str(getattr(native,"lifecycle_status","UNAVAILABLE"))),
               ("Family",str(metadata.get("family","UNAVAILABLE"))),
               ("Fidelity",str(metadata.get("economic_fidelity",metadata.get("family_profile_scope","UNAVAILABLE")))),
               ("Accounting", "One native owner; no independent-equity sum or reconstructed fills")))
    return (identity,)+financial_history_panels(result)+(financial_fee_panel(result),)+financial_package_panels(result)
