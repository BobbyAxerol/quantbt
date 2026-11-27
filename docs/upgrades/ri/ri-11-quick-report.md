# RI-11 Quick — Dossier And Installed Qualification

**Status** `QUICK_SCOPE_REVIEW_READY / FULL_TRACK_OPEN`. The owner accepted
RI-04 Quick and approved this Quick slice on 27 November 2026 UTC. Its
registered implementation and verification gates have passed. The scope is
one completed, attested no-flow account, one currency, one capital segment
and one hard regime axis. [Unified plan](../../../upgrade/implement.md#ri-11) ·
[Public API and CLI](../../diagnostics/RI_QUICK_DOSSIER.md) ·
[Machine report](ri-11-quick-report.json)

## Implementation

`QuantBTDiagnostics.quick_dossier` calls the approved Quick preflight and
analysis on the same sealed account and current grants. It retains the
canonical numeric payload, independently marks each requested view
complete, partial, unavailable or blocked, and links available data to
its exact JSON pointer and digest. The dossier exposes an explicit
descriptive abstention. Markdown and strict JSON read the detached report.
The exporter uses APF's new-directory contract and writes a hash-bound
manifest and a final commit marker. The existing APF CLI delegates to the
same service when the caller supplies `--quick-request`.

RI owns the dossier, opt-in CLI and service wiring, and the scoped geometry
import-timing fix. Q121 advanced from the admitted `353fa51` to `ed410fe`
during this phase and started /34 live-risk work. Its restore, execution
and risk contract changes do not enter the Quick path over sealed account
marks. The detached Q121 follow-up remained at `f2636b3`. Plan hunks are
independent. Promotion should apply the accepted Q121 base before RI and
rerun shared APF/Quick source and installed parity. The proof here is bound
to the registered `353fa51` base. [Q121 handoff](../q121-16/SESSION_HANDOFF_2026_11_24.md)

## Verification

| Gate | Result | Scope |
| --- | --- | --- |
| Quick source | **65 passed** | Dossier and preflight rights, exact numeric refs, scoped population, terminal/unknown views, strict JSON, byte budget, protected source, interrupt and retry. |
| Admitted source regressions | **489 passed** | Pure geometry, APF source/return/CLI/reporting and Q121 information vintages. |
| Public example | **Source, wheel and sdist-wheel passed** | Actual CLI and Python, directory and memory, identical dossier and export bytes, unchanged sealed archive. |
| APF compatibility | **Byte-identical** | Regular APF CLI for the same example versus the pinned existing Q121 wheel and across all three targets. |
| Package custody | **Exact** | 752 package files matched source on both wheel routes. Both installed consumers verified the retained native wheel members and ELF. Quick left the native companion unloaded. |

The fixture observes NAV `100→110→88→96.8`. Efficient trend periods
contribute +18.8 USD and the chop-like period contributes −22 USD. The later
efficient episode opens at 20% inherited global drawdown. The dossier is
`PARTIAL` because `CLOSED_ACTION_RECOVERY` remains blocked by a missing
closed-action roster. The three Quick metric outputs are fulfilled.
The same aligned, strict JSON data reached each consumer.
[Runnable example](../../../examples/regime_intelligence_quick.py)

The first minimal install exposed eager `scipy.stats` imports in the
existing geometry package. The repair defers import to the Sobol and
rank-association call sites. The original wheel pair and failed import
log remain in custody. A follow-up CLI proof initially counted pandas and
Numba lookups for absent PyArrow and SciPy as successful imports. The
corrected probe verified the modules were absent and retained both
records. The public flow ran without optimizer, ML or plotting extras.

An initial source regression glob included one existing geometry test
that executed three synthetic accounts. This was outside the read-only
admission. The full log is retained and excluded from the Quick exit
gate. The explicit 489-case successor and all Quick public, build and
export gates use the admitted scope. No private alpha, package publication
or native build was involved.

## Resources And Custody

The phase used one worker and a 1 GiB peak disk admission with a 5 GiB
reserve. The maximum admitted command RSS was 261,272 KiB. Cleanup reviewed
171 host process entries and verified 928 protected paths twice. Free space
increased by an observed 168,763,392 bytes and 9,702 inodes. Scratch is zero.
The exact wheels and sdists, source, example payloads, failed and passing
logs, and previous phase evidence stay retained. Consumers must be freshly
installed to rerun the installed proof. [Machine report](ri-11-quick-report.json)

## Remaining Work And Owner Decision

| Owner | Debt or gap | Impact and disposition |
| --- | --- | --- |
| RI-11 | Research and Full presets, generated hypotheses, failure explorer, plots, Parquet and portal | This Quick report supports descriptive interpretation and JSON/Markdown. Qualify each broader workflow and adapter against its own upstream evidence. |
| RI-04 | Broader economic and path estimators | Keep the current hard-state, observed-account definitions. Component economics, richer statistics and replay require their own evidence. |
| RI-12 and applicable RI pilots | Real-alpha usefulness, matched retention and performance, other consumer targets and final integrated candidate | The synthetic software proof covers CPython 3.12 on Linux x86-64. Defer scientific and release claims to their separate gates. |
| Q121 and RI | Accepted integration base | Check the Q121 handoff and rerun affected gates when integrating RI for promotion. |

**Owner review requested.** Accept the RI-11 Quick closeout and scoped RI-Q
milestone. Separately approve the initial read-only RI-05 evidence and
mechanism qualification slice described in the plan.
[Next owner approval](../../../upgrade/implement.md#ri-next-approval)
