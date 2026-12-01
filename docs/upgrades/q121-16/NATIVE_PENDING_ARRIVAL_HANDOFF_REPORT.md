# Native pending arrival handoff /138

A V6 imported owner now continues an accepted client submission while
its exchange arrival is still pending. This applies to ordinary
incremental modeled orders and qualified recorded linear reductions.
The packet binds the original command and due time before the first
exchange acknowledgement is available. A submitted order has zero
filled quantity, zero working quantity and zero reserve. If no order
reports exist at the cut, the successor starts from the original initial
report sequence.

## Matching and accounting

The exact /137 pair retained Submitted at times 3 and 10 under isolated
and pooled cross but required the original owner checkpoint. The new
successors match the uninterrupted exchange and client clocks:

- Before the first exchange acknowledgement, the native arrival at 4
  precedes a four-lot fill at 100 at time 5. The separate short fills
  one lot at 100 at 7. The first account ends with cash 217 in its
  settlement currency. The observed client reports are at 7 and 8.
- After an existing book is present, the IOC arrives at 11 and sells
  one lot at 50. The first account ends with cash 126. There is no
  stranded hold.
- Two submitted GTD orders with the same arrival time contend for one
  available lot. The first order fills one lot at 100. The second order
  receives Accepted at 7 and Expired at 9, with zero fills and its hold
  released. Both margin laws have
  matching uninterrupted and detached results.
- The recorded profile uses its original reductions at 110 and 95.
  The final cash counts are 108 and 92. Two actions complete, with
  net PnL 0, fees 5 and win rate 50%.

## Local qualification

- 27 focused cases pass, including 8 new cases.
- 663 installed cases pass, including 20 /94 and /95 controls.
  The existing core wheel and sdist are reused. The independent offline
  sdist-wheel install and import with the new native wheel takes
  6.51 seconds.
- 2 fresh-process checkpoints pass across the modeled and
  recorded cases. Four retained /137 checkpoints also restore with this
  pair. The module ownership gate passes. Rust passes
  1,095 tests with 12 ignored.
  Cleanup reclaims 303,603,712 filesystem bytes.

## Remaining scope

The control with extra external submissions registered in the predecessor
beyond the observed cutoff requires the full-state checkpoint. Its
refusal remains in the evidence. General future-input authority,
generated maintenance, depth/queue, strategies and packages, outcome,
restore and native margin/partial/async/FX/hedge remain open. Q121-16.7
and 16.8 remain open. The historical Rust case lacks boundary evidence.
Nautilus remains opt-in for owned stops. OHLC and OLHC remain declared
paths. CI and release await approval.

[Machine-readable result](native_pending_arrival_handoff_result.json).
