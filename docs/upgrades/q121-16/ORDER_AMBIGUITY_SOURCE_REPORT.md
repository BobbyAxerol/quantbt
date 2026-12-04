# Primary Order Ambiguity History: Python Source Result

20 November 2026 UTC. **PYTHON_PRIMARY_HISTORY_QUALIFIED / COMPILED_NUMBA_AND_NATIVE_OPEN**.
[Admission](ORDER_AMBIGUITY_SOURCE_ADMISSION.md), [index](order_ambiguity_source_result.json),
[plan](../../../upgrade/implement.md#q121-16-7-execution-p0-p3),
[guide15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15).
Baseline `bd93311`; this is EXM-02 implementation progress, not full P0--P3 closure.

## Reproduced Gap And Correction

Four original Python public controls (static/reactive x fill/cancel) retained
complete financial returns but no historical ambiguity data. The stop-limit
first arms on bar1's unknown path, then either fills1@102 on bar2 with current
fill ambiguity0 or cancels without fill. The existing trace promise requires
preserving that prior observation, not overwriting the later fill's zero.

Shared immutable `OrderAmbiguityObservationV1` and `OrderAmbiguityHistoryV1`
retain primary-matcher facts through `result.metadata["order_ambiguity_history_v1"]`.
Source key is static command slot or reactive creation sequence plus external
order ID; these coordinates are explicit and are not asserted interchangeable.
Non-place command rows do not claim matcher observations. Never-observed state
has null code/bar; observed/no ambiguity has known0 and null first bar; a first
ambiguity has its original bar and versioned nonzero code. Missing/omitted
producer data are not measured zeros. Records are detached immutable values;
metadata copies, deepcopy and pickle cannot mutate their source buffers/owner.

The static kernel accepts optional caller-owned buffers without widening its
legacy return tuple. Reactive retained terminal state preserves the first
nonzero observation even after fill/cancel/expiry. Amend keeps the instance;
replacement receives a new instance. Score/no-terminal paths do not allocate
these history buffers/tuples; absence remains missing, not certified zero.
The current native audit adapter explicitly returns UNAVAILABLE (or omitted)
and cannot accept caller metadata falsely asserting AVAILABLE.

## Financial And Causal Evidence

| Witness | Actual verified result |
|---|---|
| Long ambiguous arm then fill | First ambiguity bar1/code2; later fill1@102/current ambiguity0; fee0.0408; final equity19999.9592 from20000 |
| Short counterpart | First bar1/code2; fill1@98; fee0.0392; final equity19999.9608 |
| Cancel / expiry after arm | First bar1/code2 retained; no fill/fee; flat equity20000 |
| Untouched trigger | Matcher observed, no ambiguity: code0/bar null |
| Waiting child | Never matched: code/bar null, NOT_OBSERVED; not counted as measured0 |
| Amend after arm | Same instance keeps bar1/code2; changed working limit does not erase history |
| Replace after arm | Old instance retains bar1/code2; new instance observed/no ambiguity, distinct identity |
| Future suffix mutation | Earlier fills, first-history records and first three equity rows exact; later mark PnL changes correctly to20010.1592, fee0.0408 |
| Independent runs | An ambiguous run cannot contaminate a later unambiguous run or old metadata |
| Unsupported native adapter | Synthetic source-reader control rejects injected AVAILABLE claim; not actual native execution |

Four exact before/after pairs match whole equity/returns/positions/closes/fees/
funding/margin, liquidation, orders/fills, command reports, lifecycle/event
reports and old fill-policy diagnostics. No fee, account, margin predicate,
trigger/fill price, timestamp, liquidity, sampler/Ridge/objective/default change.
No extra lifecycle event is manufactured to carry provenance.

## Executed Tests And Custody

215 fresh current focused nodes,48 frontier regressions and8 lifecycle/future/
adapter nodes PASS; one additional focused node's current assertions PASS by
cold reuse of its original account: **272 distinct current source nodes**,
not272 fresh account runs. Original failing node remains FAIL in its JUnit.
Full cold readback covers89 original public returns; native imports/calls,
optimizer, Rust compile/build and JIT execution are zero. Numba is imported only
with DISABLE_JIT=1, so this is not compiled-Numba qualification.

One original post-patch test failed because my expected enum1 was wrong:
existing1=unordered OHLC,2=stop-limit path unknown. Correct only that oracle;
preserve the complete original account and FAIL. Exact caller/input ASTs stayed
unchanged; run current assertions on that saved packet and deselect only that
node afterward. No account retry. [Successor](ORDER_AMBIGUITY_SOURCE_ENUM_SUCCESSOR.md).
The original admission also double-counted frontier forecast96; actual complete
6x2x2x2matrix is48, reported separately rather than running duplicates.

89 public returns comprise4 pre-patch,1 original failed-test account,24 remaining
focused,4 matched post-patch,48 frontier and8 lifecycle/future calls. All are
saved before assertions. This is finite execution qualification, not an
optimizer/campaign rerun or research economics claim. Architecture and full
money/old-output parity PASS. One read-only review and one disjoint test writer
were closed before sealing. Every FAIL, preimage and original packet remains.

## Resources And Remaining Gates

At the last cold gate,48.653744 cumulative command seconds including the failed
test; observed peak process-tree RSS185090048B. Final architecture/custody costs
are additional and indexed. One worker/thread,512MiB RSS,64MiB scratch/64MiB
retained+16MiBpublication,5GiB disk reserve plus forecast,14:00UTC hard stop stay.
Audit adds17raw buffer bytes per static command plus cold report objects;
reactive state adds one optional slot and retained history tuples. There is no
zero-overhead or performance-improvement claim; matched performance remains16.7.
Host ownership/two full hash passes and exact ignored inactive scratch cleanup
are mandatory in the index's final custody receipt. Source/Git/owner changes,
artifacts, data/private alphas, current env and offline dependencies are preserved.
Two separate publication preflight FAILs are retained: earlier gate and worker
preimages were missing. [Exact recovery](ORDER_AMBIGUITY_SOURCE_CUSTODY_SUCCESSOR.md)
checks original registration hashes without changing live source/gate or claiming
historical stat metadata. All used pins are audited together before proceeding;
costs are charged, second duration conservatively at180seconds because exact
async duration was not retained. Both full hash passes remain mandatory.

**Still required, not waived:** authoritative Rust first-observation/retired
state, FFI static/reactive/chronology sidecar, CountOnly/retention and checkpoint/
reset rights, compiled Numba parity, actual native/public profiles, exact current
artifact/installed qualification. Python history does not certify these routes;
existing native tuple schemas are not silently widened. R04/R05/R07 and the
remaining P0--P3/16.7/16.8 obligations stay OPEN. No CI/release/default promotion.
