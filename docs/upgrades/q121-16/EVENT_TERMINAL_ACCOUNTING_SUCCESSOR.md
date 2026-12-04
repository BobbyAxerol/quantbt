# P0 Terminal Accounting Projection Successor

18 November 2026 UTC, within public admission's original3h/1200seconds/caps.
Cold diagnostic read103successful public returns and found two audit residuals
of95in the funding-liquidation case; engine equity0, fills, fee0.76 and
funding1197are retained unchanged. This is a reporting/accounting-projection
defect, not permission to replay a financial account.

The audit computes liquidation allocation with unrealized PnL, then clears that
PnL without a balancing terminal transfer. It also copies actual post-liquidation
equity/positions into expected paths, masking some errors. Correct the independent
projection: transfer the remaining position PnL into an explicitly NON-TRADE
terminal allocation, zero expected positions independently, and never overwrite
expected equity with actual. Use the chronological point witness when available,
otherwise retain a clearly labeled legacy close projection. No fictitious fill,
closed trade, fee, exchange liquidation or credit facility is introduced.

Hand oracle: capital1000,entry19@100,fee0.76,terminal point105,funding1197;
terminal position PnL95,pre-projection equity-102.76,zero-projection adjustment
-102.76,final0. The signed adjustment is NOT an exchange liquidation fee.
Qualify with pure result fixtures, prefix/suffix and tampered equity/position/
point tests; no account engine. Cold-rebuild reporting on all saved returns,
save complete derivative objects linked to original hashes before assertions,
and preserve the two original bad certificates unchanged. Only audit/trace
metadata may change; compare all financial paths/fills exactly. Keep source
tests already valid; requalify affected projection requirements and architecture.
RegisterREG3 before execution; no new finance/native/JIT/build/optimizer/CI.
