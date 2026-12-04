# Financial stream action ownership qualification

28 November 2026 UTC. This local work advances R2, R2B, R3, R5, R8 and R10 in
the [correctness register](GENERAL_COMPLETION_REQUIREMENTS.md) from the
[live risk checkpoint](LIVE_ORDER_RISK_V2_REPORT.md) at `2429b23`.

The existing watched financial stream accepts an optional action plan when it
opens the original request. The native admission chain and checkpoint bind
that membership. A suffix can add financial input, and the original plan still
governs membership. A finalized stream result uses the existing native action
and accounting readers. A chunk result alone grants no closed action.

Run a distinct static reserve control before changing reporting. Account 0
buys two linear lots at 100 and closes at 110. Two native fees reduce gross 20
to net 18. Account 1 leaves a two-lot limit unfilled. Its own reserve must keep
that action open while account 0 is closed. The initial expectation of one
reserved unit understated the conservative two-fill fee bound. The original
native return and failed comparison are retained. Correct the report using the
same book, with zero matching or financial replay.

Run two new multi-account financial lifetimes through source, exact wheel and
the wheel rebuilt from sdist. Each lifetime starts at a bound root and restores
in a fresh process with the original root, whole packet SHA and full 1 MiB
caller state. Record the original books before testing them.

| Lifetime | Independent expectation |
|---|---|
| Linear recorded fills and paid funding correction | Four original fills. Corrected entry lots and basis yield gross +50 on account 0. The already observed funding entitlement remains four lots and adjusts to −40. Fees of 2 yield +8. Account 1 earns −20 gross and −22 after fees. Two closed actions, net −14 and one win. |
| Two sequential client spot packages | Four entry fills and two newly admitted exit fills. Physically flat at horizon 27 with client knowledge still pending. Terminal exit receipts at 28 and 29. Fees 7.50 and 3.50. Two closed actions, net +9 and one win. |

The same exact native17c archive and provider are reused. Source architecture,
strict pure regression, local wheel/sdist joins, cold current books and
applicable historical readers must pass. Keep the two initial restore attempts
that stopped in the fixture before append and their measured zero suffix fills.
Do not use a successful financial replay to repair capture or readback.

One numeric worker, 256 MiB retained and 256 MiB scratch after the initial
disk preflight adjustment. Keep 5 GiB available beyond the admitted peak.
Use the 512 MiB source and 2 GiB native RSS ceilings and 600-second command
limit. The only disposable root is the reviewed inactive `scratch` beneath
`stream-action-ownership-35`. Keep all evidence and exact artifacts. Host
custody and cleanup are separate from the software checks.

General imported and shared-account action attribution, automatic outcome
authority on more endpoints, arbitrary FX and product/margin/hedge
compositions remain required. Legacy V2/V3 reproduction, opt-in Nautilus
owned stops and the declared OHLC/OLHC paths retain their scoped contracts.
CI, release, push, default promotion and the main arbitrage/orderbook/FFI
phases require separate authorization.
