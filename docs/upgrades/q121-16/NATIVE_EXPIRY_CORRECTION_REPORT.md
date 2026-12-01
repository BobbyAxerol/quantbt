# Native futures expiry correction /147

An audited recorded V6 futures owner with outstanding expiry claims
retains the native terminal order and correction journals needed for late
authorized revisions. The paired core preserves original cumulative fill
authority across the detached cutoff. Each revision still needs its
original native authorization and must pass the existing after-expiry
admission and settlement guards.

## Matching and accounting

The exact /146 pair passed the four registered controls and refused the
four learned controls at correction admission. The old native payload
already retained the cumulative order state and the correction journal.
The previous core selected the smaller terminal receipt packet when the
root had not requested cumulative correction history. The first candidate
kept the journal and carried an unrelated fully paid claim into a later
handoff. The next candidate restored the outstanding balance correctly.
Its installed regression found that a receipt-only handoff still required
the original order feedback latency. The qualified candidate retains the
terminal journal by default when a claim remains outstanding. A handoff
with only pending receipts keeps its established profile rules. A cumulative
stream still needs its existing opt-in or predeclared handoff to reopen a
fully paid claim.

- Both isolated and pooled cross follow the same uninterrupted cash,
  claim and client books, including the held same-side and hedged books.
  Already delivered and pending expiry rights retain their original clocks.
- The atomic revision preserves the partial payments and changes the
  remaining claims to -2 and +6 or -6. The claims settle once in the
  original currency. Two actual spot conversions clear that currency.
- Reporting cash is 1371 and 1107 for the same-side books, or 1371 and
  1091 for the hedged books. Net PnL is 78 and 62 respectively. Both have
  fees 10 and closed-action win rate 50%. Funding cost is 11 or -1.
- The two-cut control carries already booked corrections with their
  pending receipts into a second detached owner. It creates no duplicate
  expiry, correction or claim repricing. Removing either required
  authority prevents the whole atomic correction before generation changes.

## Local qualification

- 10 new source controls, two unpaid-claim handoffs and
  six receipt-only handoffs pass from source. All 783
  installed cases pass, including 20 depth
  controls from /94–/95. One core build produces byte-identical direct
  and sdist-derived wheels for the corrected source. The wheel regression
  runs once for this pair and takes 36.8 minutes.
  The independent sdist install and import takes 6.25 seconds.
- Two new composition checkpoints and two sealed /146 expiry checkpoints
  restore on the exact reused native wheel and current core.
- The unchanged native wheel and its Rust source inventory reuse all
  1,096 passing Rust cases and 12
  ignored cases from /146. No Rust build or suite replay occurred.
  Deduplicating the identical wheels in each of the three tested pairs reclaims
  7,204,864 filesystem bytes.

## Remaining scope

General outcome and durable restore, arbitrary products and
unpriced horizons, shared strategy and package actions, native
margin/partial/async/FX/hedge, and 16.7–16.8 remain open.
The historical Rust case still lacks boundary evidence. Nautilus stays
opt-in for owned stops. OHLC and OLHC remain declared simulated paths.
CI and release await approval.

[Machine-readable result](native_expiry_correction_result.json).
