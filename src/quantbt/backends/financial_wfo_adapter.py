"""Opt-in request/result binding around the existing native financial authority.

This is one execution call, not an account replay or a walk-forward scheduler.
Standalone endpoint results retain their existing metadata and behavior.
"""
from __future__ import annotations

from dataclasses import replace
from types import MappingProxyType

from ..core.financial_transport import FinancialExecutionRequestV1, financial_component
from ..contracts._shared import content_digest
from ..metrics.financial_wfo import financial_wfo_request_identity
from .financial_replay_adapter import NativeFinancialReplayResult


def execute_financial_wfo_account(endpoint, request, *, strategy=None, portfolio=None, periods=(), work=None):
    """Execute and bind one explicitly requested account, without legacy fallback.

    Python caller code is trusted, not sandboxed. A free old result/new request
    pair is not accepted as provenance. Stateful candidate/deployment scheduling
    and request construction remain outside this cold execution boundary.
    """
    from ..endpoint import QuantBTEndpoint

    if not isinstance(endpoint, QuantBTEndpoint):
        raise TypeError("financial WFO requires an existing QuantBTEndpoint")
    if type(request) is dict:
        request = FinancialExecutionRequestV1.from_mapping(request)
    component = financial_component(request)
    mode = endpoint.config.mode
    contract = endpoint.config.metadata.get("financial_contract")
    if contract != "native_currency_v1" or mode not in {"fill_replay", "orders", "native_event_strategy"}:
        raise ValueError("financial WFO requires the explicit native-currency financial endpoint")
    if component.observation_plan is None:
        raise ValueError("financial WFO requires requested native observations before execution")
    if component.retention != endpoint.config.report_level:
        raise ValueError("financial WFO request retention must match execution endpoint")
    if strategy is not None and mode != "native_event_strategy":
        raise ValueError("financial replay cannot execute a callback strategy")
    fingerprint = financial_wfo_request_identity(component)
    extra = {}
    if portfolio is None:
        options = {} if strategy is None else {"strategy": strategy}
        result = endpoint.simulate(financial_request=request, **options)
    else:
        from ..alpha_portfolio._runner import AlphaPortfolioEndpoint
        from ..core.financial_wfo import FinancialWfoPeriodV1

        if (type(portfolio) is not AlphaPortfolioEndpoint or request is not portfolio.market.request
                or component.retention != "audit" or strategy is not None or type(periods) is not tuple
                or not periods or any(type(period) is not FinancialWfoPeriodV1 for period in periods)):
            raise ValueError("financial WFO portfolio execution requires the exact audited request and approved periods")
        if (periods[0].opening_at_ns != component.observation_plan.opening_at
                or periods[-1].closing_at_ns != component.as_of
                or any(a.closing_at_ns != b.opening_at_ns for a, b in zip(periods, periods[1:]))):
            raise ValueError("financial WFO portfolio action windows must bind the full account horizon")
        mac = portfolio._backtest_wfo(periods, work)
        result = mac.native_result
        extra = {
            "financial_wfo_mac_run_sha256": mac.manifest.run_sha256,
            "financial_wfo_mac_execution_sha256": content_digest((mac.manifest.run_sha256, periods)),
        }
    if (not isinstance(result, NativeFinancialReplayResult)
            or financial_wfo_request_identity(component) != fingerprint):
        raise RuntimeError("financial WFO original execution/request binding failed")
    if "financial_wfo_request_identity" in result.metadata:
        raise RuntimeError("financial WFO request binding must not overwrite a prior identity")
    metadata = MappingProxyType({**result.metadata, **extra, "financial_wfo_request_identity": fingerprint})
    return replace(result, metadata=metadata)
