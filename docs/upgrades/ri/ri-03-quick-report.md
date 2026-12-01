# RI-03 Quick — Immutable Trend-Efficiency Tape

**Status** `QUICK_SCOPE_REVIEW_READY`. The admitted Quick slice is implemented
and verified on source. The owner accepted RI-02 Quick on 27 November 2026 UTC.
The full RI-03 track and installed Quick qualification remain open.
[Unified plan](../../../upgrade/implement.md#ri-03) ·
[Public tape API](../../diagnostics/RI_QUICK_EFFICIENCY_TAPE.md) ·
[Machine report](ri-03-quick-report.json)

## Scope And Ownership

The RI source base was `625994e` on Q121 checkpoint `353fa51`. The parallel
checkout still has its own durable callback work and earlier plan hunks. RI
changed its companion section and diagnostics exports. The Q121 checkpoint
and RI-02 context, preflight and APF source files were checked for overlap
before editing and before exit. [Q121 handoff](../q121-16/SESSION_HANDOFF_2026_11_24.md)

The opt-in `build_quick_efficiency_tape` producer implements the guide's
close-to-close trend-efficiency ratio on a single declared scope. It uses a
frozen rule, an explicit bar frequency and age limit, and registered source
and rule witnesses. It returns the existing `QuickContextV1` plus an
immutable audit record. The audit preserves the raw close identity, score,
explicit thresholds, state references and reasons. The rule uses declared
low/high inclusive thresholds and reports an undefined flat window as
`UNKNOWN`. [Detailed guide](../../../upgrade/QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s03)

The producer validates chronological completed intervals, delivery keys and
cutoff. A rule that is not yet ready produces no earlier state. A gap,
missing close or already expired delivery resets the window and produces
a scoped `UNKNOWN`. Expiry is exclusive and starts from the bar end.
Rule and source grants are checked at build, and selected publication
grants and their dependencies are rechecked by RI-02 preflight. A changed
close yields new identities for the affected windows. The original
published tape is immutable.

## Verification

| Check | Result | Scope |
|---|---|---|
| RI-03 producer and public handoff | **23 passed** | Independent literal efficiency ratios, inclusive thresholds, positive extreme values, warmup, gaps, explicit missing, flat and stale inputs, readiness, rights, immutable revisions, cutoff and expiry. |
| Existing Quick and owner regressions | **311 passed** | RI-02 preflight, APF source and return tests, and Q121 information vintages. |
| Documentation links and canonical source layout | **PASS** | Public API example and plan/report cross-references. |

The literal window `100, 103, 102` yielded `0.5` and the independent
monotone/reversal control yielded `1, 1/3, 0, 1` after warmup. A public
preflight case withheld a delivery at the exact opening key, used it at
the next period, and returned `UNKNOWN` at exclusive expiry. Changing a
future close outside the requested cutoff kept the published prefix
identical. These are deterministic synthetic controls. No model fit,
financial account, native build, wheel build or remote action was run.

The admitted residency budget used one worker, 128 MiB peak disk growth
and a 5 GiB reserve. The largest command peak RSS was 246,176 KiB.
Cleanup removed 76 reproducible files, 16 internal links and 82 directories
in the exact ignored scratch path. It checked 179 process entries and
re-read 37 protected artifact, test log and source paths twice. Scratch
is zero. Free bytes moved from 7,709,847,552 to 7,710,564,352 and available
inodes moved from 5,615,719 to 5,615,894. The observed free-byte gain was
716,800 B. The previously recorded RI-01/02 failures and other receipts
remain available.

## Remaining Work And Owner Decision

- **RI-03 full track** still owns additional axes, calendar and optional
  providers, hysteresis, duration and age eligibility, correction lineage
  across sealed vintages and stateful chunk/checkpoint qualification.
- **RI-04/11 Quick** still owns state attribution, conditional return
  metrics, episodes, dossier and installed consumer qualification.
- **Existing debt** includes RI-02's broader account/economics coverage and
  the historical Q121 inventory mismatch recorded at RI-02. This slice
  exercises the current shared owners and does not reissue that old gate.

**Owner decision requested** Accept RI-03 Quick with these limits. The next
proposed admission is **RI-04 Quick** for state attribution, conditional
returns and observed contiguous episodes on the approved single-account,
no-flow path. RI-04 needs separate approval.
