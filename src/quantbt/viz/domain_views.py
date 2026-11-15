"""Public cold adapter: retained results in, immutable chart facts out."""

from .domain_account import account_panels, scope_unavailable
from .domain_data import identity_metadata, metadata_of, unavailable
from .domain_types import DomainPanel, DomainSeries, DomainView


PRESETS = frozenset({"account", "target", "portfolio", "event", "intrabar", "reactive",
                     "arbitrage", "options", "financial", "apf", "replay", "wfo"})


def build_domain_view(result, *, preset="account", scope="auto"):
    """Project retained canonical data only; never run engines or full_report.

    Account drawdown uses initial capital, not the first retained mark. Native
    financial defaults remain terminal snapshots; explicit research presets can
    expose retained native NAV/inventory, never inferred investment returns.
    Explicit WFO OOS/scoped views require a separate canonical scope handoff.
    """
    if result is None:
        raise ValueError("completed result required; domain adapters never simulate")
    if preset not in PRESETS:
        raise ValueError(f"unknown domain preset {preset!r}; expected {sorted(PRESETS)}")
    if scope not in {"auto", "full", "test", "oos"}:
        raise ValueError("scope must be auto, full, test, or oos")
    metadata = metadata_of(result)
    record = getattr(result, "record", None)
    data = record.data if record is not None else None
    if isinstance(data, dict) and data.get("schema") == "quantbt.apf_result.v1":
        if preset not in {"account", "apf"} or scope not in {"auto", "full"}:
            raise ValueError("APF canonical panels own their scope; use preset='apf', scope='auto' or 'full'")
        from .domain_apf import apf_panels

        panels = apf_panels(data)
        identity = (("result_id", str(result.identity)), ("plan_id", str(data.get("plan_id", "UNAVAILABLE"))))
        return DomainView("apf", preset, scope, tuple(panels), identity,
                          ("Unit NAV and physical funds are separate canonical facts",))
    if metadata.get("financial_contract") == "native_currency_v1":
        if preset in {"apf", "wfo"}:
            raise TypeError("terminal financial snapshot cannot supply an APF or WFO analysis")
        if scope not in {"auto", "full"}:
            raise ValueError("native financial snapshot has no test/OOS return scope")
        if preset in {"arbitrage", "portfolio", "replay"}:
            from .domain_financial_research import financial_research_panels

            return DomainView("financial",preset,scope,financial_research_panels(result),identity_metadata(result),
                ("Retained native account facts; no new TWR/DD or per-leg PnL; missing observations are not zero",))
        from .domain_financial import financial_panels

        return DomainView("financial", preset, scope, tuple(financial_panels(result)), identity_metadata(result),
                          ("Terminal financial snapshot; no TWR or invented NAV history",))
    missing = scope_unavailable(result, scope)
    if preset == "wfo" or missing is not None:
        from .domain_wfo import wfo_panels

        return DomainView("wfo", preset, scope, wfo_panels(result), identity_metadata(result),
                          ("Original selection facts; global calibration is not independent OOS",))
    if preset in {"financial", "apf"}:
        raise TypeError("preset requires its canonical financial/APF result")
    from .domain_retained import retained_panels

    panels = account_panels(result) + tuple(retained_panels(result, preset))
    return DomainView("options" if hasattr(result, "greeks_report") else "account", preset, scope,
                      panels, identity_metadata(result), ("Observed retained data only; missing detail is not zero activity",))


__all__ = ["DomainView", "DomainPanel", "DomainSeries", "build_domain_view"]
