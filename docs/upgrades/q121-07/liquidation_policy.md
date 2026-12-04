# Risk Action Policy

Frozen mathematics and priorities: [ADR007](../../adr/ADR-Q121-007-risk-liquidity-and-planning.md).

1. Preserve committed fills, fees, debt and outstanding claims.
2. Assess native physical-account collateral, IM/MM and due currency shortfalls.
3. Restrict new risk and propose cancellation of relevant live commitments.
4. Preview only bounded explicitly supplied action packets, with exact capacity,
   credit, actual fee-currency and financial-application checks.
5. Reject maintenance-worsening or newly currency-short candidates even when
   they reduce contract quantity. Rank feasible improving candidates using the
   frozen priority/deficit/shortfall/cost/action-ID ordering.
6. Return a plan, stalled reason or unresolved deficit. Do not generate a
   fictional fill, forced conversion, repayment or positive-equity reset.

Initial-only shortfall restricts new exposure; it does not itself authorize
maintenance liquidation. Retry budget is finite. Accepted adverse actual fills
are not deleted. Real cancel-effective, partial liquidation fills, slippage,
shared depth and repeated revaluation integrate in08/11/12. No ADL, insurance,
cross-venue collateral pooling or exchange bankruptcy certificate is implied.
