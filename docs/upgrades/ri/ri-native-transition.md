# RI-05/12 native transition and recovery

Phase 2 reached the local exit gate on the RI branch. The existing
Rust V5 modeled close-ingress owner produced a single-currency
account with 16 close marks, a long entry, a partial reduction and
a final reduce-only exit. The development roster, one regime axis,
four-hour lookback, 12-hour follow-up and overlap rule were registered
before execution. The existing mechanism reader joins the original
lifecycle and recognition rows to the canonical Quick/APF account.
[Approved plan](../../../upgrade/implement.md#ri-native-transition-phase-2)

| Registered event | Observed disposition |
| --- | --- |
| Underwater at regime confirmation | Recovered the prior high-water mark after 8 hours. Post-window gross was 6.00 USD, with 0.048 USD of fees and 0.96 USD of booked funding, for 4.992 USD net. |
| Second transition inside the first window | Excluded by the registered overlap rule and retained in the roster. |
| Underwater while carrying a position | The original reduce-only exit competed with recovery. Gross was −2.00 USD and fees were 0.0475 USD, for −2.0475 USD net in the post window. |
| State delivered at the account mark's same microstep | The state became eligible for the next opening. The registered anchor preserves the late-state disposition. |
| Follow-up extends past the last observed mark | Right-censored after 4 hours. |

The eligible denominator is three, including the competing exit and
the censored event. The observed recovery fraction lies between
one third and two thirds under the recorded outcomes. The window
statistics are descriptive and the reader records an abstention for
counterfactual conclusions.

## Verification and owners

- The corrected source account and terminal control passed, along with
  195 regression tests. The direct wheel and rebuilt sdist wheel each
  passed 45 tests. The three retained native account, source grants
  and report hashes are identical. Memory and archive results agree.
  Both phase 1 panel reports were read back exactly on all three
  current targets with zero target-account replay.
- The initial source fixture supplied funding at a non-settlement
  close. The original failure and zero-booking account are retained.
  The second source account uses the model's 16:00 UTC settlement
  close and verifies the independent oracle. The first archive
  prelaunch failure also remains retained. Each installed target
  ran one transition account.
- The synchronized test candidate applied Q121 /44 `df92e4e` before
  RI `b42ddf6`. Q121 owns event chronology, fills, accounting and
  custody. RI owns the roster, source grants and descriptive readback.
  /44's stream restoration was checked against the shared V5 outcome
  and clock contracts. The phase uses static close-ingress orders.
  Pending spot FX changes belong to Q121. They do not apply to the
  admitted single-currency profile. The shared plan hunks are disjoint.
- No debt blocks this phase. Broader liquidation, venue settlement
  and policy counterfactuals require their own evidence under RI and
  the respective execution owners. The study owner and independent
  reviewer still own the untouched holdout manifest, exact grant and
  cutoff. Q121's terminal receipt preserves 15,988 missing paths and
  three changed paths. The guide custodian owns the exact V1 preimage
  and the workstation custodian owns the host-side originals.
- Both approved phases are complete locally. Further scope needs
  separate approval. [Machine receipt](ri-native-transition.json)
