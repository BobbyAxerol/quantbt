# Public Financial Controller Work Qualification

20 November 2026 UTC. **EIGHT_ORIGINAL_PUBLIC_CONTROLLER_ACCOUNTS_QUALIFIED /
WHOLE_PHASE_OPEN**. Baseline `049e52b`; [admission](FINANCIAL_CONTROLLER_PUBLIC_ADMISSION.md),
[result index](financial_controller_public_result.json),
[plan](../../../upgrade/implement.md#q121-16-7) and
[detailed guide](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15).

## Scope And Actual Work

Exactly eight new bounded accounts through ordinary `QuantBTEndpoint.event_driven`
and current SDK source, exact native wheel `cd5274b8a8f301cb17b6c43abca53c9dea843f3cd7bb787de6f7578b3c36936e`.
Seven reach their full horizon; one deliberately failed callback preserves an
incomplete committed prefix. No financial retry, optimizer, model fit, JIT,
build, market download, completed-study rerun, default change or CI/release.

89 current source/harness nodes and architecture PASS. Original generation,
task, request, financial-window and native owner bind in the existing shared
capture; no synthetic scheduler rows or work inferred from last bar IDs.
20 original fills/commands and43 execution crossings are observed. Getter/close
calls are retained separately, not counted as execution crossings. Additional
read-only metadata/getter cost is explicit; no zero-FFI-overhead claim.

## Independent Account Results

The request opens1000 modeled USD, no other inventory/credit/debt. The modeled
USD/index-point instrument keeps quantum0.001, tick0.01, fee0.0004 and existing
grossIM10%/MM0.5%. This is a tiny execution/accounting witness, not alpha economics.

| Case | Route / controller capture / retention | Native NAV USD | Cash USD | Actual residual lots | Fills | Callbacks | Execution crossings |
|---|---|---:|---:|---:|---:|---:|---:|
| A01 | static / off / audit |997.9528|997.9528|0|3|0|1|
| A02 | static / on / audit |997.9528|997.9528|0|3|0|1|
| A03 | feedback / off / audit |997.9528|997.9528|0|3|6|15|
| A04 | feedback / on / audit |997.9528|997.9528|0|3|6|15|
| A05 | static / on / compact |997.9528|997.9528|0|3|0|1|
| A06 | static / on / score |997.9528|997.9528|0|3|0|1|
| A07 | event-only static / on / audit |1000|1000|0|0|0|1|
| A08 | expected callback failure / on / audit |null: INCOMPLETE|997.9688|400|2|3|8|

Entry600lots@100, stop200@90 and residual400@100 imply realizedPnL-2USD and
fees0.024+0.0072+0.016=0.0472USD. Independent Decimal amounts reconcile actual
wallet buckets, posting continuity, positions, native fills/prices, fees,
reservations and terminal controller state. Retention omits only declared audit;
financial terminal state and raw-work counters remain unchanged.

**A08 correction:** the original admission's997.9688 NAV expectation was wrong.
Existing feedback failure contract does not perform terminal valuation: NAV must
remain null/statusINCOMPLETE. Cash997.9688 is not certified NAV. Residual400,
realizedPnL-2, fees0.0312 and original failed-event ID stay. No advancement to
the next open, flatten, owner resume or source accounting repair occurred.

## Controller And Source Findings

Completed controller cases retain two open attempts/installations and one
started/completed OHLC range; duplicates0. A08 retains one open and one completed
range, positive original failed event, uncertainty null and complete raw prefix.
Owner/generation/policy/account/symbol/instrument agree across original raw
packet, detached capture and V3 joined record. Exact failed scheduler-ID
derivation is not independently witnessed here; its cross-layer identity is.
A07 correctly has no controller: NOT_APPLICABLE/null, not measured zero phases.

All original joins are source-binding complete. V1 controller `scored_bars`
remains UNAVAILABLE/null; event-only bars are NOT_APPLICABLE/null. V3 does not
invent daily-NAV/Sharpe samples, aggregate inherited prefixes or certify a whole
study. Failed-prefix raw capture completeness is not account completion.
Two successful feedback controls verify closed-owner work getter rejection;
A08's original close call succeeds, but its extra negative getter assertion's
text was not durably saved before the later oracle failure, so it is not claimed
as a separately certified A08 getter-negative witness.

## Parity, Output And Retained Failures

Off/on same-route pairs match892 complete native leaves each, excluding only
actual-work provenance. Static/feedback compare966 leaves each: financial
amounts/fills/reports/postings/quantities/timestamps/controller and every field
at opening, three requested grids and closing are exact.

**Not full trace equality:** callback scheduling adds six visited events and
six event-history rows (24/30visits,29/35rows). Static duplicate-operation count
is0; feedback reports null. Terminal economic ordinals differ, while the other
five order-ID columns and all masks match. Full original histories/ordinals and
the exhaustive difference inventory are retained. No normalization is applied
to raw evidence and no unknown quantity/cost change is excluded.

Complete outputs contain164--193arrays,138013--241943raw bytes and
24297--49329encoded bytes. Existing256arrays/256KiBmetadata/4MiB aggregate and
financial256KiB/public2MiB caps remain unchanged. This is measured finite-fixture
admission, not a proven general upper bound. Registered exception graph, traceback,
args and native-root alias are lossless; failed prefix is `complete_output=false`.

Four original FAIL receipts stay: source preparation attempted a prohibited Git
subprocess; event-only oracle confused NOT_APPLICABLE with UNAVAILABLE; failed
callback oracle expected terminal NAV/no failed event; cross-route comparator
incorrectly demanded byte-identical callback observations. All recoveries are
documented in [preparation](FINANCIAL_CONTROLLER_PUBLIC_PREPARATION_SUCCESSOR.md),
[event-only](FINANCIAL_CONTROLLER_PUBLIC_EVENT_ONLY_SUCCESSOR.md),
[failed-prefix](FINANCIAL_CONTROLLER_PUBLIC_FAILED_PREFIX_SUCCESSOR.md) and
[route comparison](FINANCIAL_CONTROLLER_PUBLIC_ROUTE_COMPARISON_SUCCESSOR.md).
Every account packet was saved before assertions; zero account replacements.

## Resources, Cleanup And Next Work

All guarded commands including failures cost100.977477seconds before final
architecture/publication; peak observed process-tree RSS184139776B. Caps remain
one thread/worker, runtime2GiB/source512MiB, scratch128MiB, retained96MiB plus16MiB
publication/Git,5GiB disk reserve plus forecast and15:00UTC hard stop. Source
writers close before seals. A code-only delegated writer was stopped without
producing a file; parent authored/qualified tests. A separate read-only P0--P3
review was closed. No live agent, unrelated service or notebook was stopped.

Final host PID/FD/maps inventory, two full protected hash passes and exact
inactive scratch cleanup are mandatory in the index's custody receipt. Keep
source/Git, owner changes, exact artifacts, every FAIL/output, private data,
current environments and offline dependencies. Fresh staging is required after
cleanup; actual free-space delta is not a net task-saving claim.
One separate publication preflight FAIL was retained before any deletion:
the admission-only plan preimage was missing. Its exact used bytes were
[recovered and hash-verified](FINANCIAL_CONTROLLER_PUBLIC_CUSTODY_RECOVERY.md),
without changing current plan or claiming original stat metadata. Both hash
passes remain mandatory; its time is charged separately from guarded commands.

This closes only public controller capture/account/source-prefix qualification.
R04 whole-WFO/scoring/first-shadow provenance, R05 whole-work/performance,
remaining R07 owners/lifetimes and Q121-16.8 source/artifact/installed/coverage
handoff remain open. P0--P3 is not declared complete; the read-only review names
historical stop-limit ambiguity as concrete remaining execution/report work.
No release, universal parity, market edge or speedup claim follows from this lane.
