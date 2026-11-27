# RI-05 — Retained Mechanism Evidence Qualification

**Status** `EVIDENCE_SCOPE_REVIEW_READY / FULL_TRACK_OPEN`. The approved
read-only slice is complete and awaits owner acceptance. RI-11 Quick and the
scoped RI-Q milestone were accepted on 27 November 2026 UTC.
[Unified plan](../../../upgrade/implement.md#ri-05) ·
[Public request](../../diagnostics/RI_QUICK_PREFLIGHT.md#mechanism-evidence) ·
[Machine report](ri-05-evidence-report.json)

## Source Evidence And Disposition

The same Quick service rechecks account and transitive source grants before
reading the sealed account tables. The optional evidence inventory is scoped
to that bundle and lists only requested views. The dossier links each
affected output to the inventory using an exact JSON pointer and digest.
The original PnL, returns and episodes remain available under their own
qualification. Mechanism-only requests reuse the retained artifact without
normalizing a return panel.

| Requested output | Verified retained evidence | Required for the actual mechanism |
| --- | --- | --- |
| Participation | Economic path mark count and marks carrying references. The retained RI-Q archive has four marks and zero carrying references. | `PARTICIPATION_EVENT_ROSTER_REQUIRED`. An eligible cohort and a decision-to-fill lifecycle are needed to report participation. |
| Realized exposure time | Sampled APF opening mark coverage and optional detached exposure table presence/count. All three opening samples are missing in the retained archive, and no detached table is present. | `REALIZED_EXPOSURE_INTERVALS_REQUIRED`. Actual effective durations, availability and a common exposure measure/unit are needed to calculate realized exposure. |
| Cost attribution | Declared fee, carry and settlement source revisions. The retained archive declares zero of each. | `RECONCILED_COST_POSTINGS_REQUIRED`. Component postings must reconcile to the same account and net NAV on explicit economic and availability clocks. |

Existing APF `active_exposure` values and gross-exposure risk observations
are samples. The evidence inventory does not qualify the detached rows as
continuous realized history. APF return adapters can leave exposure null.
The APF bundle's table contract has no decision roster or reconciled cost
posting table. Q121 owns separate execution evidence and booked accounting.
Joining those sources requires an exact same-account, same-revision binding
and coverage contract. Asset NAV already includes its booked economics.
The three unavailable outputs lead to `ABSTAINED` with no hypotheses.
[APF account contract](../q121-13/apf_contracts.md) ·
[Risk observation contract](../../contracts/apf_risk_comparability.md)

## Verification

| Gate | Result | Evidence |
| --- | --- | --- |
| Scoped source | **7 passed** | In-memory/directory identity, missing versus zero, nonzero and late reported samples, closing mark exclusion, detached table presence, separate output blockers and access denial before table reads. |
| Owner source regressions | **419 passed** | Explicit read-only RI-02/03/04/11, APF evidence and return/risk/reporting, and Q121 information-vintage cases. |
| Retained public archive | **PASS** | Existing CLI returned the previous explicit dossier byte for byte. On the default request it matched the retained RI-Q wheel's package bytes. The extended request preserved the three existing numeric outputs and legacy bindings. |
| Documentation and source layout | **PASS** | Scoped links and current canonical source inventory. |

On the detached control the three opening samples contain one missing, one
reported zero and one nonzero reported late. The terminal nonzero sample is
excluded from the opening counts. Two of four marks carry event references.
The manifest declares one fee, one carry and one settlement revision. These
witnesses do not change the three blocked dispositions. The exact net PnL
continues to reconcile on the same account.

The first compatibility reader tried to import the prior wheel as a ZIP.
Numba refused its disk-cache path. The failed log is retained. The
successor verified 752 existing package files and loaded them from reviewed
scratch. No account execution, private data, native or package build, new
installation, or publication occurred.

## Parallel Checkpoint And Custody

The branch used RI `c3e9691` on Q121 `353fa51`. Q121 `ed410fe` (/33)
and pending /34 live risk own execution, risk and ledger facts, and the
detached follow-up was `f2636b3`. The affected RI account inventory
and APF source contracts did not change on these lanes. The two upgrades
edit independent hunks in the unified plan. At integration, adopt the
accepted Q121 version first and rerun the affected APF and RI gates.
[Q121 handoff](../q121-16/SESSION_HANDOFF_2026_11_24.md)

The attempt reserved 128 MiB peak disk with 5 GiB free headroom and used
one worker. Maximum measured command RSS was 193,944 KiB. Cleanup reviewed
168 host process entries and rechecked 68 protected paths twice. Free space
increased by an observed 11,026,432 bytes and 1,027 inodes. Scratch is zero.
Protected source, earlier archives and installed artifacts, the retained
new output and command evidence remain in custody.
[Cleanup and resource measurements](ri-05-evidence-report.json)

## Remaining Work And Owner Decision

| Owner | Debt or gap | Disposition |
| --- | --- | --- |
| RI-05 and Q121 producer owners | Eligible decisions, event coverage, actual exposure intervals and reconciled component costs for the same account revision | Qualify a covered source binding before publishing any participation rate, exposure-time or cost attribution. |
| RI-05 | Conditional participation decomposition, opportunity and transition/recovery views, mechanism hypotheses and controlled comparisons | Admit the required evidence and computation as separate work. |
| RI-12 | Installed and final integrated verification for the new RI-05 outputs | The present phase verifies source and the retained Quick consumer contract. Requalify new installed routes on the final candidate. |

**Owner review requested.** Accept this RI-05 evidence slice. Separately
approve the proposed initial RI-06 read-only trial and geometry evidence
qualification. Full RI-05 stays open. [Next owner approval](../../../upgrade/implement.md#ri-next-approval)
