"""Expected dispatch ordering for the frozen, zero-latency pilot graphs."""


class CommittedFillBoundary:
    """An opportunity schedules a match; it is not itself an executed fill."""

    ORDER_NAMESPACE = 2
    ORDINAL_MASK = (1 << 56) - 1

    def __init__(self, opportunity_id, expected_fill, need):
        self.opportunity_id = opportunity_id
        self.expected_fill = expected_fill
        self.need = need
        self.pending = None
        self.filled = False
        self.matched = False
        self.previous_ordinal = None

    def observe(self, kind, ident, external, clocks):
        sampled, economic, available, received = clocks
        generated_order = kind == 1 and ident not in external and ident >> 56 == self.ORDER_NAMESPACE
        ordinal = ident & self.ORDINAL_MASK
        if kind == 1 and ident == self.opportunity_id:
            self.need(self.pending is None and not self.matched, "duplicate opportunity boundary")
            self.pending = available
        elif self.pending is not None and generated_order:
            # Earlier allocation may include a future deadline. Only this frozen
            # opportunity-to-match edge has no intervening allocation.
            self.need(self.previous_ordinal is not None and ordinal == self.previous_ordinal + 1,
                      "missing/reordered committed order dispatch in bounded graph")
            self.need(sampled == economic == available == received == self.pending,
                      "committed match differs from zero-latency opportunity clock")
            self.pending = None
            self.matched = True
            self.filled = self.expected_fill
        elif self.pending is not None:
            self.need(kind == 1 and available == self.pending,
                      "missing committed match before grid/closing boundary")
        if generated_order:
            self.previous_ordinal = ordinal
        return self.filled

    def finish(self):
        self.need(self.pending is None and self.matched, "missing committed match witness")
