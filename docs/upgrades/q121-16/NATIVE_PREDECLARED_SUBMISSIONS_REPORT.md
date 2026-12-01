# Native predeclared submission handoff /139

An audited V6 owner can transfer scheduled client commands that were
registered in the predecessor and have yet to reach their client decision
clock. The successor uses the original external event ID, source sequence,
economic time, availability time, received time and microstep. The seed
rebinds initialization dependencies to the inherited order book and
response plan. It leaves commands unexecuted until their original
dispatch instead of materializing them as working inventory.

The action segment seals predeclared order IDs separately from actual
working obligations. Each predeclared order is traced to its original
submission in the request or to the previous imported packet. The
successor's request omits submissions already carried by the prefix.
Repetition by event ID, source slot, command ID or placement order ID
fails atomically.

## Matching and accounting

The exact /138 pair requires full-state restore for a predecessor with
these registered external submissions. The successor matches the
uninterrupted run for the following cases:

- Isolated and pooled cross cuts before any command dispatch and
  with one order in flight preserve both placements through repeated
  owner changes. A command economically dated 2 and available at 3
  still dispatches at the client receive time 4. The trades remain
  four lots at 100 at time 5 and one short lot at 100 at time 7.
  The first account ends with settlement cash 217.
- Predeclared amendment and cancellation preserve one-lot executions
  at 100, 101 and 100. No extra fill occurs after the cancel effect.
  Both tested margin books release the outstanding reservation.
- A predeclared exchange acknowledgement stays tied to its original
  command and revision. In the isolated accepted case it yields one
  sell lot at 49 at time 13 and final cash 165. In the pooled rejected
  case it produces no exit fill and cash stays 217. The client receives
  each response at its original time.
- The recorded reductions preserve prices 110 and 95, final cash 108
  and 92, two closed actions, fees 5, net PnL 0 and win rate 50%.

## Local qualification

- 14 focused source controls and 677
  installed cases pass, including 20 /94–/95 controls.
  Core and native inputs both changed. The matching core wheel and
  sdist are built once for the final source and share an installed
  regression on byte-identical core wheels. The independent offline
  sdist-wheel installation and import takes 6.45 seconds.
- 2 fresh-process checkpoints pass for modeled
  and recorded submissions. Two sealed /138 checkpoints also restore
  on the new pair with their original arithmetic.
- Rust passes 1,095 tests with 12 ignored.
  The module ownership gate passes. Cleanup reclaims
  313,970,688 filesystem bytes.
  Original refusals and intermediate build/test evidence remain available.

## Remaining scope

Other registered future inputs, including future market snapshots and
recorded fills, retain their full-state restore requirements when the
detached route lacks complete authority. Generated maintenance,
depth/queue, strategies/packages, generalized outcome and restore,
and native margin/partial/async/FX/hedge stay open. Q121-16.7 and
16.8 stay open. The historical Rust case still lacks boundary evidence.
Nautilus stays opt-in for owned stops. OHLC and OLHC are declared
paths. CI and release await approval.

[Machine-readable result](native_predeclared_submissions_result.json).
