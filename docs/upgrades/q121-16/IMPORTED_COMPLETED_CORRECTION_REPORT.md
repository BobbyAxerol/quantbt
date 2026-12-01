# Detached correction after completed expiry

The `/123` wheel lost the settled claim at a detached boundary where both
orders were terminal. The uninterrupted book still held the original cash
settlement and could post a new signed claim when its pre-expiry fill was
corrected. The current V6 recorded owner retains the original order history
even if every report was already received. It carries the settled claim's
identity and total with zero opening balance. The new capability is
`financial_imported_completed_correction_v1`.

The native owner checks the retained claim against the original expiry and
its latest committed revision. Historical receipts and reserves stay in
their original accounting segments. A new authorized correction posts the
change in the residual claim in the successor's segment. The next payment
uses the sign of that revised claim. A duplicate payment without correction
is refused and leaves the saved checkpoint unchanged.

| Original expiry | Amount already settled | Reopened claim | Total after correction | Final PnL in reporting counts |
| --- | ---: | ---: | ---: | ---: |
| Receivable | 16 received | 8 payable | 8 receivable | -27 |
| Payable | 16 paid | 8 receivable | 8 payable | -75 |

Both isolated and pooled cross match uninterrupted execution on balances,
funding, original fee FX and the final two-action outcome. The order and
account receipt times remain 24, 28, 32 and 33 in the focused controls. The
further detached owner also delivers the inherited report due at 31.

A separate installed check starts with two already reported closed actions. The affected action reopens when its native claim changes and closes again at 41 after its last FX receipt. The other stays closed at 26. The final outcome matches uninterrupted execution.

## Local qualification

Six focused cases passed from source and 161 cases passed on the direct
installed wheel. The independently built sdist wheel had identical bytes
and was freshly installed for member and import verification. It shares the
exact full regression for the direct wheel. Fresh installed processes
restored two completed-expiry corrections and one `/123` checkpoint. The
`/123` native pair refuses the new authority through both entry points.
Rust passed 1,095 tests with 12 ignored. The module ownership gate passed.

Cleanup confirmed 12 temporary roots absent,
reclaimed 300,154,880 bytes of compiler scratch
on tmpfs and 2,383,872 bytes from the identical
wheel on disk. It verified 1,924 retained hashes. The predecessor custody record stored a plan diff in its
parent field. This acceptance used the actual Git parent and checked it
against the predecessor's qualification result.

## Scope

This proof covers incremental recorded reduce-only orders in V6, a sealed
terminal order history with native linear expiry, and correction of a
historical fill that changes the settled total. General outcome and
restore, arbitrary venue queues and partial liquidity, margin, async,
FX, hedge and shared strategy/package ownership remain open. Historical
Rust still lacks boundary evidence. Nautilus remains opt-in for owned
stops. OHLC/OLHC remain declared simulation paths. Q121-16.7 and 16.8 remain
open. CI and release await approval. [Structured result](imported_completed_correction_result.json).
