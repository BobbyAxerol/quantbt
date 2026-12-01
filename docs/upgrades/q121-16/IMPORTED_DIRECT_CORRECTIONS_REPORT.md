# Imported direct position corrections

On the exact `/127` artifacts, the financial journal applied a direct
correction and changed cash from 109 to 91. The client still saw 109 at
time 10 and received the revised balance at 15. The V6 action plan refused
this input before the stream opened. The same gap appeared under isolated
and pooled cross margin.

V6 now binds an admitted raw linear position correction to the original
native fill and replacement. For a target in an earlier sealed owner,
native execution uses the inherited correction journal and commits the
suffix delta to the current account. The pending receipt carries the exact
balance and position effects, including a cash-only fee change or a
position-only lot change. Outcome completion uses the client's dispatched
receipt. A direct correction of an order-owned fill is rejected before it
changes the journal.

| Control | Accounting and client receipt result |
| --- | --- |
| Price and fee revision | Client cash is 109 at 10 and 91 at 15. The two completed actions have net PnL −17, fees 6 and win rate 0%. |
| Fee-only revision | Client cash is 108 at 15. Final net PnL is 0, fees are 6 and win rate is 50%. |
| Quantity-only revision | Client lots are 0, 1 and 0 at 10, 15 and 22. Cash remains 109 and the action completes at the later exit receipt at 22. |
| Correction with delayed funding | Client cash is 109, 91 and 89 at 10, 15 and 18. Final net PnL is −19, allocated fees are 6 and funding cost is 2. The first action completes at 18. |

The foreign-fee controls raised the market FX quote from 2 to 3 before the
correction. The revised fee was 3 units of the foreign currency and
valued to 6 at the original fill time 4. Both margin profiles finished
with cash 385 and 392, net reporting PnL 177 and fees 9.

## Local qualification

Eleven focused source cases and all 215 direct wheel regression cases
passed. Two additional installed controls verified the corrected foreign
fee using the same wheel pair.
The direct and rebuilt sdist wheels have identical bytes. The rebuilt
wheel's separate offline installation, RECORD checks and isolated import
took 6.31 seconds. The regression
used one sealed installation with two workers. Separate processes
restored three current checkpoints and a saved `/127` checkpoint. The adapter
and native factory rejected the new receipt authority with the older
native wheel. Rust passed 1,095 tests with 12 ignored. The module
ownership check passed.

Cleanup confirmed 17 temporary roots absent
and verified 1,952 retained hashes.
The native compiler scratch used 301,309,952 bytes.
The two identical wheel paths share one copy and recovered
2,383,872 bytes of duplicate allocation.

## Scope

The qualified profile is the audited Rust V6 recorded stream for direct
linear position corrections. A correction of a predecessor fill requires
the predecessor's native correction journal. Direct corrections of
modeled product claims still require recorded report authority.
General outcome, restore, native liquidity, async, FX, margin and hedge
composition remain open. Historical Rust still lacks original boundary
evidence. Nautilus is opt-in for owned stops. OHLC and OLHC remain declared
simulation paths. Q121-16.7 and 16.8 remain open. CI and release await
approval.
[Structured result](imported_direct_corrections_result.json).
