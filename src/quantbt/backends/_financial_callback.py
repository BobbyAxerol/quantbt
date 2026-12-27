"""Internal callback policy boundary; wrapper dispatch is not itself user work."""


class FinancialCallbackPolicy:
    def dispatch_order_callback(self, context, work):
        raise NotImplementedError


def dispatch_callback(strategy, callback, context, work):
    if isinstance(strategy, FinancialCallbackPolicy):
        return strategy.dispatch_order_callback(context, work)
    if work is not None:
        work.callback()
    return callback(context)


class RequestBoundOrders:
    """Opt-in strategy binding checked before constructing the native owner."""

    def _bind_request(self, request):
        from ..core.financial_execution_binding import prepare_financial_binding
        from ..core.financial_transport import financial_component
        from ..metrics._financial_wfo_identity import request_identity

        binding = prepare_financial_binding(request)
        self._request_key = binding.identity if binding else request_identity(financial_component(request))

    def claim_execution(self, binding, component):
        from ..contracts._shared import ContractError
        from ..metrics._financial_wfo_identity import request_identity

        key = binding.identity if binding else request_identity(component)
        if key != self._request_key:
            raise ContractError("NETTING_REQUEST_MISMATCH", "financial_request",
                                "the order actor belongs to a different financial request")

        if getattr(self, "_execution_started", False):
            raise ContractError("NETTING_ACTOR_REUSE", "strategy", "create a fresh actor for each execution")
        self._execution_started = True

    def needs_received_nav(self, at):
        return False
