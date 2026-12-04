# Native Intrabar Outcomes And Official Net Metrics

19 November 2026 UTC; baseline `7b45d1e`. **Scoped qualification only; full
P0--P3, Q121-16.7 and16.8 remain OPEN.** This is execution/account measurement,
not a new alpha study or evidence of profitable trading.
[Admission](INTRABAR_OUTCOMES_ADMISSION.md) /
[machine index](intrabar_outcomes_result.json) /
[current status](CURRENT_ACCEPTANCE_STATUS.md).

## What Is Now Usable

Existing `intrabar_bracket_rust(...)`, its prepared runner and official
`full_report()`/`show_metrics()` now share native executed-outcome authority.
Rust records facts during the same actual simulated account execution, not a
second account or a Python fill matcher. The cold producer uses the same
flat-to-flat position-episode accumulator as FillReplay V2 and the existing
Reporting V1 statistical reducer.

TP1--TP4 and the runner remain **one position episode**. Partial realized
profits do not create closed wins while residual inventory stays open.
Reversal closes the old episode and opens another. Actual fee and signed
funding costs are allocated once. Open realized and unrealized PnL stay separate.
No strategy campaign/action roster is invented from timestamps or symbols.

The immutable versioned source binds native fact bytes, request/terminal IDs,
full calendar, currency, actual fills and completed account paths. Changed
paths/facts/counters or unsupported scope do not silently become a new ledger.
Source snapshots remain immutable through copy/pickle. Score/compact allocate
no journal; missing or truncated necessary evidence returns N/A, not zero wins.
The journal's independent retention does not displace old fill/ambiguity rows.

## Native Financial Controls

All start at **1,000 USD**, with declared synthetic OHLC/OLHC/tick/lot/fee rules.
These are actual local native executions, not exchange fills or market-alpha
profitability results. Full native/public/report packets precede assertions.

| Control | All-Episode Realized Net | Open Unrealized | Account Adjustment | Final Equity | Closed / Wins |
|---|---:|---:|---:|---:|---:|
| Four TPs + runner, long or short | +180.000 | 0 | 0 | 1,180.000 | 1 / 1 |
| Same long, one-way fee0.0004 | +179.128 | 0 | 0 | 1,179.128 | 1 / 1 |
| Same short, same fee | +179.272 | 0 | 0 | 1,179.272 | 1 / 1 |
| Adverse-first stop | -100.000 | 0 | 0 | 900.000 | 1 / 0 |
| Slipped entry101, relative targets, runner2 open | +200.000 | -2.000 | 0 | 1,198.000 | 0 / 0 |
| TP partial, close funding on residual8 | +12.000 | 0 | 0 | 1,012.000 | 0 / 0 |
| Same with funding credit8 | +28.000 | 0 | 0 | 1,028.000 | 0 / 0 |
| Opening funding10 before next-open exit | -10.000 | 0 | 0 | 990.000 | 1 / 0 |
| Funding-induced maintenance liquidation | -997.500 | 0 | -2.500 | 0 | 1 / 0 |
| Path-risk liquidation under zero-equity convention | -190.000 | 0 | -810.000 | 0 | 1 / 0 |
| Insolvent opening40, actual costs | -1,141.064 | 0 | +141.064 | 0 | 1 / 0 |
| Solvent opening80 exit before later adverse wick | -381.368 | 0 | 0 | 618.632 | 1 / 0 |
|64targets,66actual fills | +4,140.000 | 0 | 0 | 5,140.000 | 1 / 1 |
| Reversal + final close, both breakeven | 0 | 0 | 0 | 1,000.000 | 2 / 0 |
| No fills | 0 | 0 | 0 | 1,000.000 | 0 / 0 |

Zero closed episodes has **undefined win rate**, not0%. Two breakeven closed
episodes have a valid0/2win rate. Single-TP long/short each close one +100
episode; session/final close retain their actual exit reasons. Rounding, dust,
fractional grids and multiplier10 are included in the complete29-case matrix
in the machine evidence. Truncating to1of6journal rows preserves account1,180
but blocks closed-outcome metrics. Compact and score preserve account1,180
without materializing an outcome journal.

## Liquidation And Clock Meaning

`initial + all_episode_net + terminal_unrealized + account_adjustment = terminal_equity`.
Maximum observed reconciliation error is below5e-13USD on these controls.
Account adjustment is separate, visible in default text and JSON provenance.
It is not trade PnL or funding. Under the existing zero-equity liquidation
convention, it can discard positive residual equity or offset negative equity.
No fabricated price/exit is inserted to force the trading loss to equal capital.
This exposes the model's economic limitation; it does not certify exchange
liquidation, margin tiers, isolated collateral or hedge inventory.

Events retain actual simulation order and bar indices. OHLC labels are not
observed fill instants: exact elapsed holding days remain unavailable; recorded
holding bars may be reported. No scoped/whole-WFO timing proof is inferred.

## Verification And Reuse

- 627 current Python source/reducer/display tests PASS; earlier 623/625 runs are
  retained history, not added to the final count. Architecture/format PASS.
- 142 execution-library and 203 FFI tests freshly PASS; 14 new owner-fact tests and
  two new FFI tests are included.738unchanged domain/engine witnesses reused
  by source/binary/log identity, not newly run.
- One exact default native 0.4.4 wheel: SHA-256
  `ca4324880d14da75e67817d5b84dd16db3d220bc6f4949a3043361f5e3401191`.
  RECORD/origin/capability and29zero-account request preflights PASS.
- 29 actual native accounts and 29 complete saved-output readbacks PASS.
  The first completed account was cold-recovered; only28unused accounts then
  executed. No financial retry, optimizer or old study rerun.
- 21 old native financial outputs match in every financial field and terminal
  fingerprint. Public/helper **request identities are not falsely equated**:
  both are reconstructed without execute and the differing inactive units-
  sizing fields are recorded.34cold-harness controls include forged identity,
  fill mutation and unknown-field rejection.
- 12 old FillReplay groups match exactly through the current shared accumulator,
  with financial loaders blocked. No old account was re-executed.

Two original FAIL receipts remain: an unsupported harness keyword before any
account, then the helper/public request-ID assumption after one complete saved
account. [Prelaunch recovery](INTRABAR_OUTCOMES_PRELAUNCH_SUCCESSOR.md) and
[identity recovery](INTRABAR_OUTCOMES_IDENTITY_SUCCESSOR.md) preserve those
failures and costs. No production relaxation or native rebuild was used for
either recovery. Historical source pin bytes are retained or reconstructed
against exact hashes; original stat metadata is not claimed reconstructed.

## Resources And Remaining Work

One financial/build worker and numeric thread. The single wheel build took
219.52s; this is build duration, **not a performance speedup**. Guarded commands
and peak RSS/scratch, exact artifact/binary archives, all outputs/preimages and
host cleanup with two full protected-file hash passes are in the index.
Only inactive lane scratch is removed. No network, private alpha/data, CI,
push or release.

Generic native-event outcome production, CountOnly, full partial/cancel/venue
lifecycle, P0clock/risk closure, Mode4/5/holdout continuity, matched performance
and final16.8installed artifacts remain required. Python/Numba automatic
intrabar outcomes are not qualified by this Rust result. This does not close
the full roadmap or promote any default financial execution policy.
