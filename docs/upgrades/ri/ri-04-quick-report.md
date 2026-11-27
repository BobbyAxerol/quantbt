# RI-04 Quick — Regime Attribution And Observed Episodes

**Status** `QUICK_SCOPE_REVIEW_READY`. The approved Quick metrics are
implemented and verified on source. The owner accepted RI-03 Quick on
27 November 2026 UTC. Full RI-04 and the installed Quick milestone remain open.
[Unified plan](../../../upgrade/implement.md#ri-04) ·
[Public API](../../diagnostics/RI_QUICK_METRICS.md) ·
[Machine report](ri-04-quick-report.json)

## Scope And Ownership

The RI source base was `c7b4bc7` on Q121 checkpoint `353fa51`. RI owns its
Quick analysis, preflight handoff and companion plan section. The parallel
checkout owns durable callback and outcome work and its existing plan hunks.
Both were checked before editing and before exit. The canonical APF
normalizer, drawdown routine and RI-03 tape producer retain their existing
contracts. [Q121 handoff](../q121-16/SESSION_HANDOFF_2026_11_24.md)

The opt-in `QuantBTDiagnostics.analyze_quick` reuses RI-02 qualification
and the APF panel from the same authorized snapshot. It checks manifest,
evidence and plan identities, the capital segment and every interval edge
before joining canonical observations to their START_ASOF state. It
rechecks current grants before reading a warm cache. The original preflight
method and standard APF paths keep their existing behavior.

State attribution sums the available canonical monetary increments,
including the `UNKNOWN` bucket. Grouped and account totals reconcile over
the same observed rows. Conditional returns retain the arithmetic mean,
population volatility and simple/log eligibility counts. Contiguous
known-state episodes use the actual opening unit NAV and subsequent marks.
Each retains local max drawdown, opening and worst inherited global
drawdown, observed boundary reasons and censor flags. Undefined counts and
amounts remain visible independently of available fields.

## Verification

| Check | Result | Scope |
|---|---|---|
| RI-04 source controls | **9 passed** | Independent monetary/return oracles, population volatility, contiguous anchors, unknown state, terminal zero/deficit, blocked outputs, exact panel clocks and rights on a warm cache. |
| Existing owner regressions | **342 passed** | RI-02/03, canonical APF source/return/open-MTM tests and Q121 information vintages. |
| Documentation and source layout | **PASS** | Public example, plan/report links, canonical layout and JSON evidence. |

On NAV `100→110→88→96.8`, the observed subtotal was −3.2 in USD, with +18.8
assigned to A and −22 preserved when the middle label was UNKNOWN. The
episode oracle separately checked that a later A run beginning at unit NAV
0.88 inherited 20% global drawdown, while its own local drawdown followed
only its contiguous marks. The terminal controls preserved a −100 loss at
zero NAV and a −150 loss at negative NAV. Invalid log returns and
post-terminal denominators remained unavailable. Directory and memory sources
produced identical records.

No strategy, financial replay, native build, wheel build or remote service
was invoked. The tests verify the approved continuous no-flow, one-currency,
one-axis profile. The output contains descriptive observed statistics.

## Resources And Custody

One worker used the 128 MiB peak disk budget and a 5 GiB free reserve. Maximum
measured test command RSS was 244,648 KiB. Cleanup inspected 174 process
entries, removed 79 reproducible files, 17 internal links and 86 directories
in the exact ignored scratch path, and verified 42 protected inputs twice.
Scratch is zero. Free bytes moved from 8,091,279,360 to 8,092,028,928 and
available inodes moved from 5,615,616 to 5,615,799. The observed free-byte
gain was 749,568 B. Earlier phase receipts, artifacts, source and logs remain
preserved.

## Remaining Work And Owner Decision

- **Full RI-04** retains soft-state and masked growth views, robust inference,
  richer episode recovery, cost-component and settlement attribution, and
  counterfactual proof. The current episode scope reports observed boundaries
  and drawdown without estimating regime duration.
- **RI-11 Quick** retains user-facing dossier rendering, CLI/export and
  installed-package qualification. Broader RI-02/03 coverage and the
  historical Q121 inventory mismatch remain recorded under their owners.

**Owner decision requested** Accept RI-04 Quick with the recorded limits.
The proposed next admission is **RI-11 Quick** for a dossier rendered from
the qualified Quick record, with source and installed verification gates
and a separate resource registration. RI-05 and later research slices keep
their separate prerequisites.
