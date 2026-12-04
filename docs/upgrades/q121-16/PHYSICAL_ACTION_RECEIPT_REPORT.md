# Native physical action receipt boundary

**Scoped qualification for FinancialActionPlanV6. General completion remains OPEN.**

The old V2 endpoint reported both physical actions open at query time 17,
although Alpha's closing fill reached the client at 14. At query time 35 it
reported both actions closed with terminal time 35. The native book already
contained the same two closing fills and terminal cash at both horizons.

V6 binds the before-execution action partition to the native order/account
reports and actual causal dispatches. It matches generated receipt IDs to the
exchange cause, physical owner and client dispatch ordinal. A native receipt
pending for one physical owner only affects that owner's action. The count of
other unresolved clock events still blocks completion. Current positions,
orders, reservations and account obligations also have to be discharged. The
observation and availability fields continue to identify the selected report
horizon. The terminal field records the actual client dispatch.

| Control | At 17 | At 35 |
| --- | --- | --- |
| Both margin laws, fees zero | Alpha closed at 14 with +10. Beta open. Win rate 1/1. | Closure times 14 and 31. Total net +5. Win rate 1/2. |
| Cross, paid fees 2 and 3 | Alpha contributes net +8 and fee 2. | Total net 0, fees 5, win rate 1/2. |
| Cross, both receipts at 14 | Both actions have a closing receipt. | Terminal time 14 for both, with actual dispatch ordinals 15 and 16. |

The economic exits were 1 lot at 110 for Alpha, and 1 lot at 95 for Beta.
The timing controls keep those fills, cash, reserves and position PnL for
comparison. In the earlier observation at 10, Beta has Available 90 and
Reserved 10, and an outstanding exchange event keeps the global barrier.
Paid fees reconcile to the original native operation and cash bucket once.

V6 requires typed static native audit, the actual clock and receipt frontier
capabilities, one settlement currency and ordinary recorded linear
reduce-only exits. It covers the complete requested lifetime. Imported
history, corrections and funding/products under V6, explicit closed-action
intervals, multi-currency packages and shared-owner completion remain OPEN.
Legacy V2 remains reproducible. The previous native wheel refuses the new
receipt capability in preflight.

## Local qualification and custody

Source, installed wheel and wheel rebuilt from sdist each pass 3,319 strict
regressions and 16 maintained native cases. Local Rust passes 1,035 tests with
12 ignored. Cold readback compares 27 native and outcome books, covering 51
original recorded exits, with zero owner construction and zero fill replay.
The saved failed probes were an Available-versus-Reserved expectation and an
indented harness retry before native execution. Their admitted successor
checks both buckets and validates the original causal obligation rule.

Exact cleanup removed 109,251,894 logical bytes of scratch
and 16,938,524 logical bytes from inactive previous core
extractions. Original wheels, admitted books and the current installed
consumers remain available. The inherited custody gaps retain OPEN status.
