# Financial Audit Pages And Exact Episode Counts

22 November 2026 UTC. Source increment within Q121-16.7 EXM-04/05, from
`4519ba0`; not completed financial report integration, a whole-phase PASS or
release authorization. [Admission](FINANCIAL_OUTCOME_SOURCE_ADMISSION.md),
[result index](financial_outcome_source_result.json) and the
[12 original public controls](FINANCIAL_AUDIT_PUBLIC_CONTROLS_REPORT.md).

## Implemented And Verified

- Immutable, bounded `FinancialAuditPagesV1` reads every declared raw account /
  carry / package section, including empty sections. Exact schema, owner,
  generation, horizon, cursor, row and byte budgets are checked; integers and
  decimal strings are not converted to floats. Missing or partial capture is
  unavailable, not a complete empty ledger. Capture completeness is distinct
  from financial success and action completion.
- `FinancialPositionFillV1` and the exact native-count episode projection take
  realized-before/after values from committed native facts. They do not compute
  PnL from prices, requested quantity or bars. Scale-in/out and partial reduction
  preserve episode identity; reversal fees split proportionally using rational
  counts, without rounding or charging the same fee twice.
- Current source/cold suite: **407 PASS**, including literal, property,
  ownership, deepcopy/pickle, invalid-scope, mixed-currency and negative tests.
  Architecture PASS without a new threshold exception. Independent review
  found and resolved three pre-seal validation gaps: repeated fee payloads,
  duplicate per-fill fee sources and multiple open episodes for one position.

## Existing Native Evidence Reused

All 12 original controls were cold-read from their exact final custody and
request/artifact/file manifests. **Zero new financial invocations, native
imports, JIT, builds or optimizer proposals.** Nine controls retain complete
raw sections. Three are omitted/partial and remain unavailable. The cold page
adapter is explicitly archive re-paging, not a new native-getter execution proof.

| Case | Native Gross | Allocated Fee | Realized Net | Episode State |
|---|---:|---:|---:|---|
| A02 | 20.00 | 0.08 | 19.92 | One closed position episode |
| A03 | 12.00 | 0.05 | 11.95 | One open episode, two lots remain; not a completed win |
| A04 | 25.00 | 0.06 | 24.94 | Two closed episodes: net19.96 and4.98; three fills |

Amounts above use the controls' declared currency0 quantum0.01; reconciliation
was performed in integer/rational counts first. Open mark-to-market is not
manufactured or mixed into realized net. These are hand-computable controls,
not new alpha economics or a profitability claim.

The other nine controls have explicit non-selection dispositions: omitted audit
(A01/A12), correction (A05), unpriceable mixed currency (A06), carry-in lifetime
(A07/A08), funding attribution (A09), incomplete financial prefix (A10) and
partial capture (A11). Their data and original errors remain retained; none is
dropped to create a successful ledger. A10's complete raw capture does not
make its incomplete request successful. A11's complete financial arithmetic
does not make its partial audit complete.

## Failures, Work And Cleanup

Two cold-consumer failures are retained: assuming one PASS label for all case
types, and attempting to JSON-encode the nested original exception again.
Successors use the exact original per-case status and reference the complete
lossless exception packet by manifest, respectively. No account was rerun.
The first architecture command ran independently after the second cold failure;
it was not used as evidence that cold had passed. Final current gates were
run after diagnosis. Historical402/406 PASS are not added to current407.

Source600seconds, RSS512MiB, scratch64MiB, retained96+16MiB,5GiB reserve plus
remaining forecast and11:00UTC hard stop stay registered. All command,
format/preparation, failed and publication costs are charged. Final publication
tests, two full inherited hash passes, host PID/FD/maps checks and exact scratch
cleanup are required by the index's `required_exit_custody`; numerical cleanup
and final work/resource observations live in that immutable receipt. No broad
cache, environment, historical-evidence or private-source deletion.

## Still Open

This is a data/projection foundation, **not yet an executed request-source
certificate**. Before automatic official financial metrics, bind the exact
request executed to retained result/owner, complete population, units, horizon
and cost/vintage authority, then use the shared Reporting V1 reducers. Funding
entitlement/correction, carry-in, asynchronous action completion and other
product/currency profiles remain mandatory follow-up where applicable; the
current unsupported dispositions do not close that wider work.

Default V1/score paths, native accounting, optimizer objectives, Ridge, samplers
and existing official report keys are unchanged. Remaining16.7,16.8and final
source/artifact/installed-consumer handoff are OPEN. No CI/release/publication.
