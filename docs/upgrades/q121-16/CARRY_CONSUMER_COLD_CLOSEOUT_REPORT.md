# Carry Consumer: Terminal Cold Closeout

24 November 2026 UTC. Scoped completion under
[Q121-16.8](../../../upgrade/implement.md#q121-16-8), not whole-guide acceptance
or release authorization. [Accounting](CARRY_CONSUMER_RECOVERY_REPORT.md) and
[machine index](carry_consumer_recovery_result.json) retain the original results.

## Authority And Result

The owner explicitly approved a ten-minute cold-closeout successor, with at
most 15 seconds source checks and 110 seconds custody. Cumulative limits remain
780 seconds combined and 500 seconds custody. The conservative hard stop was
01:31:17 UTC; neither original deadline nor failed receipt was rewritten.

| Check | Actual result |
| --- | --- |
| Original final seal | Unchanged before first-read reuse and after second read |
| Protected image | 271,351 files; 4,712,457,632 bytes per complete pass |
| Full read one | Reused only after exact seal and saved-gate checks |
| Full read two | Completed in the explicit successor |
| New custody | 83.508726981 seconds |
| Cumulative custody, including interruption | 467.076307599 / 500 seconds |
| Combined booked work, including interruption and source reservation | 743.775012920 / 780 seconds |
| Scratch and installed staging | Absent, host ownership checked |
| New accounts / optimizer / builds / network | 0 / 0 / 0 / 0 |

Terminal evidence is retained under
`.maturin/q121-16-8/attempt-002/carry-consumer-recovery-01/closure/`:
`hash-pass-1.json`, `hash-pass-2.json`, `custody.json`, and
`final-validation.json`. The successor controller, source-check receipt and
explicit authority entry are retained under the sibling
`carry-consumer-closeout-01` lane. The original `custody-failure.json` remains
FAIL_RETAINED. The old score overflow also remains failed evidence, recovered
only under the separately approved financial JSON cap.

## Accounting And Acceptance

Original score was not rerun; the unused audit ran once. Both retained accounts
have four fills, terminal NAV 19,997.0012, zero spot/perpetual exposure and six
independently checked daily grids with zero absolute NAV error. Fees are 3.19872
and net funding credit is 0.19992. Complete native account projections, all
18 measurement fields and NAV histories agree. These are fixed accounting
controls, not evidence of profitable or regime-robust alpha performance.

The exact Carry work-package remainder is closed. The 96-work-package tally is
89 literal-role witnesses plus seven exact owner boundaries; it does not
certify all 310 original requirements or 734 fields. Independent
[requirement review](FINAL_REQUIREMENT_REVIEW_REPORT.md) and the bounded
[SIGINT source-applicability join](SIGINT_CURRENT_APPLICABILITY_REPORT.md)
have separate evidence and custody; neither silently substitutes for Carry's
approved timing contract.

Final requirement decisions, five-manifest applicability and handoff remain
open under Q121-16.7/16.8. R05 stays INCONCLUSIVE with the accepted conditional
local exception. Q121-16.6 is not reopened. No CI, push, release, publication,
default change or broader venue-fidelity claim is authorized.
