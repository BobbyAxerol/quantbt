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
