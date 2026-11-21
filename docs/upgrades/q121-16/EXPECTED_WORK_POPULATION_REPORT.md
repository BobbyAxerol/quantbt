# Independent Expected-Work Population Qualification

21 November 2026 UTC. **SCOPED_SOURCE_AND_SAVED_PACKET_PASS; Q121-16.7 OPEN.**
[Admission](EXPECTED_WORK_POPULATION_ADMISSION.md),
[machine index](expected_work_population_result.json),
[current status](CURRENT_ACCEPTANCE_STATUS.md) and
[cleanup](../../maintenance/Q121_16_7_EXPECTED_WORK_POPULATION_CLEANUP.md).
Baseline `0591749`; core source 1.2.1, no native artifact change.

## Requirement And Implementation

Observed rows alone cannot establish that a workflow captured every expected
task. The new cold consumer
[`work_population.py`](../../../src/quantbt/optimization/work_population.py)
compares the existing `WorkPlanSnapshotV1` with a separate immutable declaration:

- `ExpectedWorkTaskV1`: logical key, role, exact typed label projection,
  PHYSICAL/ALIAS/CACHE_HIT disposition, original reuse key and optional request.
- `WorkPopulationManifestV1`: run, producer revision, expectation-registration
  digest, bounded unique task identities and earlier physical reuse origins.
- `reconcile_work_population`: full source plan, matches, missing/extra tasks,
  conflicts and failed/canceled/unstarted/partial outcomes. No source record is
  discarded to make the census complete.

The reducer never generates expectations from observed successes. Bool and int,
missing and null, roles and dispositions remain distinct. Duplicate identities
or supplied foreign execution/request identities reject. A physical task cannot
claim a reused execution attempt. A reused result cannot qualify an unfinished
or failed logical origin. Mutable account/order/RNG state is never shared.

This is additive, cold-only source functionality, not a new endpoint or an
execution/scoring producer. Existing V1 layouts, capture defaults, accounting,
Ridge, sampler, financial clocks and metrics remain unchanged.

## Independent Declarations Before Packet Decode

The original public calls used a fixed fixture, not an optimizer. Expectations
were authored from their original pre-account calendar, runtime call chain and
current byte-identical workflow definitions. All three original request files
bind those source hashes. The batch matrix is the actual original runtime's
`direction=-1.0/+1.0`; its candidate-ID hash body is AST-identical to the original
production function. Selected replay declarations do not predict the winner.

A separate completed command froze all expectations before this lane decoded
any observed task packet. The cold reader authenticates its output seal,
original command-entry registration, every template's registration and the
unchanged declaration/workflow bytes against both original and current pins.
Later cold-adapter fixes do not permit changed declarations to inherit that
freeze. This is retrospective technical qualification, not a claim that this
new registration existed before the old financial calls or an independent OOS
research experiment.

## Actual Saved-Packet Results

| Original Public Fixture | Expected Tasks | Physical Task Matches | Cache Readers | Outer Reports | Native Scalar Visits |
|---|---:|---:|---:|---:|---:|
| Mode 4 scalar |16|16|0|8|360|
| Mode 1 process |12|12|0|8|300|
| Mode 5 fixed batch |13|7|6|2|363|
| **Total** |**41**|**35**|**6**|**18**|**1,023**|

All expected identities match; no missing or extra task is hidden. These are
matches to original accounts, not 35 newly started accounts. Cache readers
reuse their declared origins and are not additional physical executions.

Every physical task joins a unique original native unit by invocation,
candidate slot and request fingerprint. Planner request identity is checked
when present; an omitted optional planner hash is not fabricated. Every outer
report joins the expected selected-replay task through the already-qualified
original attribution. Native scalar calendar visits remain a named scoring
unit, not Python samples, account steps or a universal interchangeable bar unit.

**Three batch native participants remain FAILED; their enclosing seven logical
physical scopes remain COMPLETE.** Both layers are published unchanged. A
complete task census is not a successful financial result. The old mapped
ledger's `six_counter_complete=False` and `whole_study_qualified=False` remain;
the new reducer also always denies whole-study/financial qualification.

All nine original metadata inputs are authenticated and decoded with a bounded
plain-container reader that rejects pickle globals, trailing data and overflow.
Typed reconstruction round-trips the entire source-plan metadata exactly.
The full joined cold JSON is 133,171 bytes; frozen expectations are 35,579 bytes.
No output field, failed participant, audit record or original receipt is removed.

## Tests And Independent Review

Current **75 focused/harness nodes plus 414 disjoint regression nodes PASS**,
zero skips. Architecture passes without threshold changes. The first focused
67-node run is historical and overlaps the current 75; do not add it again.
Coverage includes six roles, three dispositions, all task outcome states,
copy/deepcopy/pickle immutability, duplicate/foreign identities, missing/null,
expectation-source drift, registration mismatch, foreign invocation/candidate
slots, unknown schema fields and bounded lossless decoding.

Two independent reviews found and closed a contradictory physical reuse claim
and an insufficient freeze-to-registration check. The second also reviews the
final cold/publication integration. Original preimages and all failures remain.

The financial reuse-reader and public controller are not newly discovered
open defects. Their already-closed named receipts are authenticated here:
65 original reader tests / 1,039 saved scopes, and eight original controller
accounts. The later controller composition changed one reader file, but all
nine original V1 class/helper ASTs and the other five source/test hashes remain
exact. That scoped reuse does not certify a new native artifact or final source
pair. No old account, optimizer or research study was rerun.

## Retained Failures And Resource Custody

- An architecture launch was refused before its child because regression still
  held the runtime lock. Original entry is retained; a conservative one-second
  debit records this prelaunch refusal, not a child runtime or passing gate.
- The first cold join incorrectly equated an optional absent planner request
  with a mandatory native fingerprint. Its FAIL remains. The successor binds
  the original invocation/participant request and checks any supplied planner
  request, with negative tests; no native output was changed or replayed.
- Current pure/cold successors rerun only source/cold work. Original expectation
  bytes remain frozen; they were not rebuilt after seeing task outcomes.

Before publication, all registered command debits total 27.237326 seconds,
including that prelaunch booking and the failed cold command. Maximum sampled
owned RSS is 105,570,304 bytes. Metadata and final host custody are charged
separately within the admitted 1,200-second total. These are qualification
costs, not a matched performance or speedup benchmark.

Five document preimages were genuinely captured before edits. Final publication
requires two full inherited protected hash passes, host PID/FD/maps checks,
archive/readback of exact inactive test scratch, cleanup and a local commit.
All source, raw data, artifacts, alphas, original packets, FAILs, active
environments and offline dependencies remain protected. No global cache purge,
service stop, native/JIT/account/optimizer/fit/build/network/CI/release occurs.

## Remaining Mandatory Work

This closes the independent population gap for these three fixed public
fixtures and adds a reusable caller-declared consumer. It does not close all
R04 routes, prove arbitrary WFO populations, recover lost first-shadow public
RNG provenance or transfer counters to capture-off B0/ENTRY timing samples.
Remaining whole-work joins, strict performance disposition, P0--P3 scope and
Q121-16.8 final artifacts/installed coverage remain mandatory. Existing negative
economics and INCONCLUSIVE benchmarks are unchanged.
