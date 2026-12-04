# RI-02 Quick — Evidence, Clocks, Rights And Preflight

**Status** `QUICK_SCOPE_REVIEW_READY`. The approved Quick slice is implemented
and verified on source. RI-01 was accepted on 27 November 2026 UTC. The
broader RI-02 catalog and the installed Quick milestone remain open.
[Unified plan](../../../upgrade/implement.md#ri-02) ·
[Approved Quick scope](ri_quick_plan.json) ·
[Machine report](ri-02-quick-report.json)

## Source And Scope

The RI base was `9d04bb5`, on Q121 checkpoint `353fa51`. Git and the
Q121 handoff were checked before editing and before exit. RI owns its
preflight and the opt-in APF manifest filter. The parallel session owns its
uncommitted durable callback changes and its existing plan hunks. This slice
uses completed-account evidence and has no dependency on that controller.
Recheck APF, account provenance and clock contracts before adopting a later
Q121 checkpoint. [Q121 handoff](../q121-16/SESSION_HANDOFF_2026_11_24.md)

The existing `QuantBTDiagnostics` service now accepts an opt-in
`preflight_quick` request. It reads one sealed account with explicit no-flow
attestation, one currency and capital segment, and actual UTC valuation
marks. It uses the APF catalog and revision-closure rules, and reuses
`AccessPolicy` for the pinned account manifest, each account source revision
and each selected context publication and dependency. The built-in catalog
filters by authorized manifest before snapshot and duplicate table reads.
Existing ordinary catalog requests retain their full duplicate checks.
[Public interface](../../diagnostics/RI_QUICK_PREFLIGHT.md)

Context is supplied by the caller for one exclusive axis. The binding checks
completed observations, revision knowledge, delivery sequence and expiry
against actual period openings. Equal delivery/opening keys are treated
conservatively as unavailable. Corrections affect only eligible later
openings. The record has separate content and usage identities. Current
authorization is required even when the APF numeric cache is warm.

Each output has its own status, required fields and reason. An unsupported
flow/FX/reset path or incomplete valuation grid leaves qualification metadata
available when the evidence is authorized. Missing closed-action evidence
blocks that output independently. The APF canonical producer owns monetary
and return fields and their individual validity. RI preflight creates no NAV,
fills, returns or strategy results and changes no retention policy.

## Verification

| Check | Result | Evidence scope |
|---|---|---|
| RI Quick source | **25 passed** | 4h/8h timing and sequence, delayed delivery and corrections, future mutation, expiry, archive/memory parity, role and exact source grants, hidden/absent inputs, terminal field validity and a duplicate archive read guard. |
| Existing source regressions | **351 passed**, one historical gate excluded on successor | APF returns/sources/rights, completed decision readers and Q121 information vintages. The original full run had the same 351 passing and one failing inventory gate. |
| Historical accessor successor witness | **PASS**, 3 exact files | Endpoint and two result modules match the RI base and the previously qualified Q121 wheel by bytes. Six expected accessor definitions remain. The historical gate continues to report its own mismatch. |
| Documentation and canonical source layout | **PASS** | New public guide and plan links, source layout and strict report/evidence checks. |

The first Quick test collection failed because its stale fixture supplied
`status` twice. The corrected fixture passes. The first full regression run
also failed one pre-existing historical transport inventory assertion on
`endpoint.py`. Its required bytes predate the admitted Q121 base. Both
original failures are retained. The follow-up verifies the three files on
the admitted baseline with no changes to the historical gate. Source-layout
verification used the existing CPython 3.12 environment after the command
with system Python 3.10 lacked `tomllib`.

The literal canonical control retained PnL `+10, −22, +8.8` and drawdown 20%
on NAV `100→110→88→96.8`. For `100→0→0`, APF retained monetary loss −100
and terminal simple return −1. The log-return reason and next-period
zero-denominator reason remain distinct. Those are canonical producer
checks. Regime metric aggregation is a later track.

## Resources And Custody

Attempt `001` used one worker. The admitted budget was 256 MiB peak,
32 MiB retained with a 5 GiB free reserve. The largest measured pytest
command RSS was 257,436 KiB, including the original failed regression
invocation. No financial account, native build, new wheel, or external
service was invoked.

The exact ignored scratch path was inactive across the 177 process entries
visible at cleanup. Cleanup removed 154 reproducible files, 34 internal
links without following them, and 164 directories. Scratch is zero.
Free bytes moved from 7,712,567,296 to 7,714,037,760 and free inodes from
5,615,589 to 5,615,942. The observed free-byte gain is 1,470,464 B.
The two protected hash reads matched 36 source/artifact/log paths. Existing
Q121 wheels, sdist, consumer environments, historical source receipts and
original failures remain available.

## Debt, Gaps And Owner Decision

| Open item | Owner and impact |
|---|---|
| Historical Q121 transport inventory mismatch | Q121 qualification owner. The old regression gate remains failed on this newer baseline. The RI byte witness covers the three touched-by-test accessors only. |
| Full RI-02 coverage | RI-02 follow-on. Cross-route fee/sizing and economic parity, event/cost/pending telemetry and restatement profiles require their own admitted witnesses. |
| Context producer, reducers and installed Quick | RI-03/04/11. The current slice consumes a caller-published tape, exposes no state fitting, and qualifies source behavior. Installed RI and performance gates remain pending. |
| Real-alpha and external profiles | Asset owner and RI-12. The synthetic controls establish deterministic contract behavior. Authorized real-alpha evidence is still required for empirical claims. |

**Owner decision requested** Accept the completed RI-02 Quick slice and its
recorded limits. The next proposed admission is **RI-03 Quick**, limited to
the immutable tape producer contract and transparent rules for a declared
axis, with chronology, unknown and expiry controls. RI-03 remains pending
separate approval.
