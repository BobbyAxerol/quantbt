# Stage 2 Decision Provenance Followup

Status: **PASS_PURE_CURRENT_SOURCE / FINANCE_NOT_AUTHORIZED**.
9 November 2026, Asia/Saigon. Still Q121-16.4; the separate native-pilot question
has not been answered. This stays within the original 600-second
[code/pure grant](stage2_pure_admission.json), with the same
[cleanup inventory](STAGE2_PURE_INVENTORY.md).

## Finding And Correction

Post-commit review found that the pair's decision view included only the latest
two closes, while its 24-hour return predictor also consumed the two closes one
day earlier. Full market/source custody included those older records, and the
strategy was causal, but the narrower decision fingerprint did not completely
identify its consumed inputs. This was a research-tooling provenance gap, not
evidence of future leakage or a financial-accounting defect.

The pair view now binds four exact source tuples: both assets at each of the two
24-hour endpoints, with source ordinals and row hashes. Its cutoff remains
3 January 2022 00:00 UTC +1 ms; no additional market access, new data or alpha
logic is introduced. Predictor returns are computed from those same witnessed
tuples. Mutating the first close or its row hash changes decision identity;
future suffix changes still cannot change the decision.

The final metadata gate compares all four current request/spec/policy digests
against the original `preflight-02` seals. **All four financial payloads and
policies are unchanged**; only the pair decision provenance is more complete.
Core/Rust, wheel bytes, rates, sizing, fees, source clocks and expected native
actions are unchanged. Actual financial execution remains NOT_RUN.

## Tests And Receipts

The current suite has **220 distinct tests in ten files**, not 215 plus 220
independent tests. Five added cases cover both pair endpoints, row-witness-only
mutation, cumulative closeout/document cost, create-only successor receipts and
refusal to reset an unfinished cleanup. All final cases pass without skips.

| Receipt Under `stage2-pure/` | Result | Seconds |
|---|---|---:|
| `commands/tests-04` | FAIL retained: two new tests missed the DAY import; one expected the wrong exception class | 7.870396 |
| `commands/tests-05` | 220 PASS on final source | 7.402518 |
| `commands/preflight-03` | Four complete requests and pure oracle/packet gate PASS | 3.760728 |
| `cleanup-02` | Host-verified exact cleanup PASS | 3.102874 |
| `readback-02` | Current source/custody/cold readback PASS | 2.751449 |

The failed round remains unchanged. Its fixes concern only test setup/expected
exception; no production guard, accounting tolerance or economic recipe is
weakened. Final source/test/custody pins remain stable.

Closeout now creates successor receipt directories without overwriting earlier
ones; readback requires cleanup bound to the current source. Cumulative budget
includes every prior cleanup, readback and document gate, including the first
round's retained failures. Through `readback-02`, total charged work is
**62.711658/600 seconds**. The final metadata gate is recorded separately in
`docs-final-02/receipt.json`; its time is also charged, not a new allowance.

## Cleanup And Limits

The same exact inactive pytest root was the only deletion. Cleanup checked
**170 host PIDs/3,940 protected files**, zero busy owners/hash mismatches.
Observed free-space delta is **+6,107,136 bytes**; logical scratch fell from
4,055,040 bytes to zero. Readback checked 168 host PIDs/3,942 protected files.

Readback resources: retained **75,821,056 bytes**, scratch **0**, free disk
**13,916,028,928 bytes**, free inodes **6,210,819**. All old/new artifacts, market
data, financial ledgers and failed/passing evidence remain. No environment or
service is changed. The original [pure report](STAGE2_PURE_REPORT.md) retains
its first-round numbers; this document supplies the current-source followup.

New native imports/calls/restorations, builds, HTTP, optimizers, CI/push/release
and phase transitions remain **zero**. Native-output oracle/consumer readiness
and at most eight future pilots still need the separately requested approval.
The followup neither activates that work nor closes parent Q121-16.4.
