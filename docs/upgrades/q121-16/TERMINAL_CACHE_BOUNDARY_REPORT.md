# Actual Prepared Terminal Cache And Original FOK Scope

24 November 2026 UTC. **CAU-13/E121-26 selected profiles qualified;
Q121-16.7/16.8 and release handoff remain OPEN.**
[Result](terminal_cache_boundary_result.json),
[register](effective_requirement_register_terminal_cache.json),
[plan](../../../upgrade/implement.md#q121-16-8).

## What Was Actually Tested

The new control uses the real `NativePreparedPublicWfoScorerV1`,
`PreparedWalkForwardContext`, isolated generation callsite and
`WfoExecutionReuseRuntimeV1`. It is not a substitute scorer with an invented
reuse declaration. Eight synthetic daily bars feed three independent prepared
contracts: base, fee-only 0.0004 to 0.0008, and one supplied funding-observation
change. Each constructs one original immutable native market, one template and
one idle prepared runtime: **nine preparations, zero native score executions**.

The terminal cache is deliberately populated with labelled **TEST SENTINEL**
metrics. The sentinel number is not measured Sharpe or evidence of alpha edge,
PnL or financial correctness. Account execution, prepared evaluation and the
optimizer entry are denied. Native runtime diagnostics independently show
score batches, request executions and active batches all zero, with no poison.

| Boundary | Observed Result |
|---|---|
|Exact repeated output|Warm hit; returned mapping is a copy. Mutating it does not change the next hit.|
|Generation before a hit|Six real generation calls remain visible; cache hits do not skip strategy generation.|
|Changed fixture state/output|Integrated batch lookup misses and reaches the score-dispatch tripwire.|
|Failed dispatch|The exact failed task/key is looked up again and remains a miss; no completed result is fabricated.|
|In-place output mutation|Same Series object produces a different warm key.|
|Adaptive sampling context|Reads remain store-only and reach the tripwire even when an exact terminal value exists.|
|Fee-only change|Prepared data/context signatures remain equal; only template identity changes. New owner misses.|
|Funding-only change|The actual native market argument changes only funding; market/template identities change. New owner misses.|
|Missing/incomplete/NaN/audit-object commit|All four full inputs are retained before use; none becomes reusable.|
|Native financial WFO profile|Its real scorer returns no terminal reuse contract; `require` rejects before account dispatch.|
|Release|All three terminal caches and prepared-cache references are released explicitly.|

The complete witness has 36 saved events, including original inputs, lookup
attempts, source-attempt provenance, actual generated arrays, errors, native
counters and release metadata. Independent stdlib decoding verifies every
captured buffer and the single-variable contract changes. It distinguishes
the internal sentinel store counter from actual native execution work.

## Scope Of CAU-13

The new control completes the missing cache-authority join for the declared
fixed prepared scalar profile. Existing current witnesses separately establish
supplied immutable input identity, fee/fill/profile request sensitivity, warm
prefix freshness, reactive/financial live-actor rejection and actual generated
command-prefix invariance after future append/scramble. Ten reached causal
dependencies and five installed owner members are checked against current bytes.

This does not certify arbitrary Python closure/module state or arbitrary
external future-dependent features. The counting function deliberately closes
over controlled state to test changed output; it is not a closure-isolation
certificate. Fee/funding changes create new immutable prepared runs, not an
unsupported hot-swap or private cache transplant. A nonnumeric audit-payload
rejection is not whole public audit-history parity. Mode 5 and strict causal
Mode 4 have no general terminal reuse in their existing schedules.

The retained historical public native off/require test is a real named PASS,
and its terminal owner is byte-identical today. Its old complete test-body and
native pipeline provenance are not renewed by this control; no optimizer or
financial account from that test is rerun or advertised as a new current result.

## Original Economic Clause

E121-26 explicitly permits **missing one lot OR final-leg/risk failure**. Its
retained executed ordinary FOK request asks for six lots against five eligible
lots. Named returned-state assertions show no fill, NAV 20,000, no reserve and
no consumed liquidity. Three retained shortage cases and 16 authenticated
original native/Python preimages support the exact selected current branch.
This is an allowed original fixture, not a newly waived conjunct.

T26's separate price-limit variant remains OPEN. E121-35 also stays OPEN:
the old Chase test proves limit/post-only commands, cancellation and no fills,
but does not retain/assert the actual deadline task reason and remainder.
Source deduction alone is not substituted for that returned-state evidence.

## Work And Custody

Two distinct current pytest nodes are qualified: the unchanged prospective
constructor node and one original installed exercise. The constructor proof is
reused after exact dependency-AST comparison, not unnecessarily rerun. Native
preparations are nine original calls, financial/native scoring calls zero,
optimizer proposals/fits/builds/network zero. Main retained joins authenticate
60 references, 13 successful named outcomes and 16 economic source preimages;
the historical terminal positive is reported separately with its limitation.

Pre-execution review tightened idle counters, failed-key and full-input guards
without increasing the roster. One overlapping cold preimage launch was correctly
blocked by the owner lock; its parent then lacked a log/normal receipt. Both
facts remain FAIL, with a separate conservative one-second recovered debit.
One cold verifier used the wrong retained XML filename; that FAIL and original
source remain, corrected without any native preparation/account replay.

The register is **154 selected /3 accepted limits /153 OPEN**, preserving all
310 original IDs, 734 fields, 96 work packages and five manifest identities.
Core 1.2.1 `5fd2a1ea`/native 0.4.4 `d8f8c07a` and all production code remain
unchanged. Host-owner checks, two full protected reads and exact scratch/target
cleanup are separately required by the result index. R05 remains numerical
INCONCLUSIVE; 16.6 is not reopened. No CI, push, release or default promotion.
