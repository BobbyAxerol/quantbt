# Carry TPE State-Transition Source Audit

Date: 2026-11-16 UTC. Status: source-only research/design; NOT a replay
certificate, recovered original state, Carry completion, or new execution grant.

## Scope And Identity

Canonical root: /root/bobby/pool_alpha/quantbt.
Observed HEAD: 6341692572b13488e2c7a174066ce01679c46312, branch
feat/v1.2.1-economics-apf. The four inspected tracked QuantBT files had no diff.
Existing owner changes were preserved. No frozen pin was changed; original-run provenance was not reauthenticated.

Admission: CARRY_PREFIX_HEADER_AUDIT_ADMISSION.md, optional disjoint sidecar.
No journal/header/payload inspection or project execution/import/test/replay,
trials/finance/build/network/commit/process control. Only this report is written.

Ten algorithm files: 420,781 unique bytes. Cumulative exported source text is
conservatively <=761,741 bytes (<1 MiB): 688,187 for four rg searches, charged
as each whole input per invocation, plus 73,554 metered excerpt bytes including
repeats. Source-read command wall time <1 s
(tool receipts), within 60 s. AGENTS/admission/distribution
metadata are separate context. Local METADATA declares Optuna 4.8.0; neither
that nor today's source proves what executed in the original Carry run.

## Verdict And Conditional Proof

Importing history populates observations; a seed initializes RNGs but does not
advance them to the historical frontier. Deterministically re-executing the
SAME initializer and complete ordered sampler/API trace can instead reconstruct
state-equivalent evolution WITHOUT an original RNG checkpoint, conditionally.
Archived objective/prune/error inputs could replace objective evaluation;
this audit grants no execution permission.

Let S include both RNGs, sampler/cache/study/queue/active-Trial state, duplicate
tracking, callbacks/pruner and every influential value. Let E_i include each
ordered call/argument and all exogenous inputs/effects. Identical initializer
I gives equal S_0; deterministic transitions S_(i+1)=F(S_i,E_i) then prove equal
reachable state by induction. Equivalence may exclude proven-irrelevant
timestamps/names/object identities; it is not process resurrection. An original
RNG checkpoint is sufficient but not logically necessary.

Bitwise matching proposals are necessary witnesses, NOT standalone proof of
hidden-state equality: integer/category projection, clipping or rejection can
hide different RNG positions. Do not infer unique original state from outputs.

No unavoidable influential unseeded entropy was found in the inspected default
independent-TPE core. Transitive closure is incomplete: Trial, BaseSampler,
storage, Parzen/numeric and some QuantBT helpers were not inspected. Thus neither
absence of every hidden dependency nor equivalence to the original Carry run
is certified. Source alone does not recover that original state.

## Frozen-Recipe Hypotheses

H1: Original resolved recipe is fresh, single-objective maximize, per-fold
independent TPE with exact known kwargs, non-None uint32 seeds and no patches
or unlogged sampler calls.

H2: n_jobs=1, no concurrent writer, heartbeat, timeout decision, interrupt or
unlogged reseed; exact callback/pruner/constraint/queue/space policies.
Disabled settings need evidence, not inference from defaults.

H3: Authentic complete history from initialization through a named event
frontier, including unsuccessful/partial calls, exact numeric types/bits and
all influential side effects.

H4: Deterministic transitive behavior and bitwise arithmetic in the pinned
Python/Optuna/NumPy/SciPy/platform environment.

These are unverified original-run proof obligations.

## Source Findings

References Q1-Q4 and O1-O6 resolve to the exact hashed paths below.

### Initialization And RNGs

Q3:46-64,87-93 maps tpe_legacy to tpe and forwards kwargs; the alias does not
force every default. setdefault preserves kwargs.seed; Q2:79-82 rejects a
bridge seed mismatch. Archive actual resolved constructor arguments.

Q1:1644-1695,5332-5334 derives fold seed =
(base_seed + fold_id * 1,000,003) mod 2**32, passes fold_id as QuantBT study ID,
and Q1:1896-1907 resolves/checks execution seed. Q2:347-352 distinguishes global
base seed from per-fold derive_seed. Default base 42 is not original evidence.

O1:305-359 constructs TWO separate RNG streams: TPE._rng and
TPE._random_sampler._rng, each LazyRandomState(seed), with independent positions.
Defaults: startup 10, EI candidates 24, multivariate/group/constant_liar false,
constraints_func None; gamma/weights are callables (O1:53-69). Pin effective
defaults/callable identities, not just explicit kwargs.

O3:14-27 lazily constructs np.random.RandomState(), then .seed(seed) when seed
is non-None. Under pinned NumPy full-seeding semantics, initial ambient entropy
is overwritten before use; its presence alone does not prove influential
nondeterminism. Seed=None or later argument-free .seed() breaks that premise
unless resulting entropy/state is archived. O1:381-383 and O2:48-49 reseed both
streams without a seed.

O4:67-78 selects sequential optimization with reseed_sampler_rng=False;
parallel dispatch passes True (107-119), causing reseed_rng (142-143).
Q1:2015-2020 supplies no n_jobs/timeout; O6:388-397 defaults to 1/None.
This supports only the frozen single-thread path.

### Call Order And Parameter Order

Q1:1923-1942 samples before duplicate rejection via local seen_params and
TrialPruned. DuplicatePruner separately owns a set (931-942), but this
objective has no explicit should_prune call; do not invent one.

Q1:5665-5666 delegates _sample_params to Q4.suggest_params (import Q1:60).
For non-Mapping legacy specs, Q4:64-75 iterates dict(param_ranges).items() in
insertion order, NOT sorted order. Scalars make no suggest call (Q4:54);
int/float/categorical selection and choice order follow Q4:24-53.
Names/order/types/bounds/step/log/choices/fixed values are trace inputs.
Canonical log sorting must not reorder execution.

Mapping specs or explicit sampler config can activate the bridge
(Q1:1898-1905); Q2:195-204 delegates to NormalizedSearchSpace, NOT inspected.
Prove that route inactive or audit its order before certification.

Independent TPE returns empty relative space (O1:385-389), whose sampling makes
no draw (414-456). O1:467-474 uses RandomSampler below the startup threshold;
O2:61-72 transforms a distribution, draws uniform from its RNG and untransforms.
After startup, O1:523-560 rebuilds estimators and passes the OTHER RNG to
mpe_below.sample. np.argmax chooses the candidate (603-618); candidate order
and exact arithmetic matter.

O6:575-586 clears cache, pops WAITING or creates a trial, constructs Trial,
then suggests fixed_distributions in dict order. Trial constructor/_suggest
were NOT inspected: placement of before_trial/relative inference and
cached/single/fixed/repeated-suggestion bypasses remains a dependency.
Record actual method order; do not double-call hooks already invoked by APIs.

### History, States And Hooks

O1:467-471 counts COMPLETE+PRUNED for startup, not FAIL/RUNNING.
Default constant_liar=False fits COMPLETE/PRUNED (526-531); True also sees
RUNNING, excluding current trial. FAIL can consume draws without becoming a
fitted observation. WAITING is queue state. Dropping failures loses draw history.

O1:686-742 uses stable objective sorting, then orders below/above by trial.number.
Preserve storage/tie order and numbers. O1:782-800 ranks PRUNED by latest
intermediate step/value, direction and NaN handling; no-intermediate pruning
has a distinct score. QuantBT's ledger -inf (Q1:1914-1921,1929-1941) is NOT
automatically Optuna's PRUNED value; never substitute COMPLETE(-inf).

O5:129-166 normalizes tell values: invalid/NaN implicit returns become FAIL;
invalid explicit COMPLETE raises; PRUNED may use last feasible intermediate.
Archive input AND normalized state/values/reports. O5:101-114 clears cache
and checks RUNNING/finished state. O5:169-174 calls after_trial BEFORE final
storage, with storage in finally; a hook exception can still leave a terminal
record. O4:197-224 does ask/objective/exception mapping/tell; 258-263 can
rethrow an uncaught failure after finalization.

O1:663-676 delegates before/after to RandomSampler and optionally processes
constraints. Inherited BaseSampler behavior was NOT inspected: no-op semantics
is a dependency to verify, not an assumption that hooks never matter.

### Callbacks, Time, IDs And Numeric Environment

O4:174-177 runs callbacks in order after _run_trial returns; uncaught failure
may prevent them. Q1:2008-2014 chooses logging and optional early stopping.
Q1:945-949 updates previous_best_value; Q2:393-402 has a completion/constraint
guard. First/all-pruned history with no best value can differ between these
paths. Early-stopping code was NOT inspected; reproduce/prove irrelevant its
counters, stops, mutations and exceptions. Bare ask/tell omits optimize callbacks.

Q2:32-37,195-196 measures time with no observed proposal feedback. O4:148-162
uses wall time for timeout decisions only if timeout is not None. Different
diagnostic timestamps can be excluded only after proving no feedback.

O6:1295-1313 delegates study names/IDs to storage. Inspected default TPE does
not use time, study name/ID, Python random or module-global NumPy RNG as
proposal entropy. IDs address storage; trial numbers affect ordering; QuantBT
fold identity affects seed. Name/ID differences are harmless only under a
proven lookup-preserving mapping and no ID-observing helper/callback.
Storage UUID/naming/heartbeat internals were NOT inspected.

Transitive global-RNG/thread independence remains unproved. Archived objectives
avoid financial recomputation, not sampler numeric risk. Parzen sample/log_pdf, transforms, distribution conversion and numerical
helpers can alter rejection counts/draws/argmax through build/rounding/SIMD or
thread-dependent reductions. No such active nondeterminism was demonstrated.
Pin/verify Python/NumPy/SciPy wheels, CPU/FP behavior and BLAS/OpenMP thread
policy. Single-thread Optuna is not bitwise portability. Exclude or fully model
custom gamma/weights, categorical distances, constraints, patches and ambient
RNG consumers.

## Why Shortcuts Are Insufficient

O6:971-980,1019-1020 inserts add_trial(s) templates through storage, without
executing historical sample/hooks or advancing either RNG. Preloading all
records also exposes future observations during earlier proposal steps.

O6:902-907 enqueues WAITING with fixed_params; 1074-1093 pops to RUNNING.
Forced proposals do not prove the sampler generated them. Trial._suggest's
fixed-value bypass remains to audit; enqueue cannot substitute for historical
draw consumption. Preserve a queue only if it actually existed originally.

Same-seed construction restarts both streams; reseed_rng requests fresh entropy.
Neither establishes the old frontier. Trial count cannot determine draws:
parameter order/kinds, startup, repeats, fixed values, failed/partial calls and
numeric rejection paths matter. Degenerate coincidental equality is not proof.

## Minimum Evidence For A Future Certificate

1. Authenticated original initializer/config/source/environment identities,
   fold/stage mapping, resolved kwargs/seeds, ordered space, direction, initial
   study/queue and callback/pruner policies; complete original log roster/seal.
   Later observed hashes are not original authentication. Close the transitive
   source gaps, or prove those branches inactive.
2. Total ordered history from initialization: constructor/reseed; ask/Trial
   creation; infer/sample/before/after calls with arguments/results/exceptions;
   all suggests including cached/fixed/single/partial failures; numbers/ID
   mapping, queue, reports with exact steps/bits, attributes/constraints,
   storage transitions, callback effects/stops and external mutations.
   Preserve mid-RUNNING/suggestion/tell frontiers, not just terminal records.
3. Lossless objective/control tape: original returns/exceptions, tell inputs
   AND normalized state/values/intermediates/prunes. Preserve numeric types,
   signed zero, infinity/NaN policy and categorical identity. No rounding,
   tolerance, selected-best subset or PRUNED-to-COMPLETE(-inf) replacement.
4. Separately authorized protocol: initialize the exact recipe, expose only
   the historical prefix at each step, execute the exact method/API order,
   supply archived nonfinancial inputs, and check every RAW proposal bitwise
   before effective-parameter normalization. Compare hook/storage boundaries;
   establish draw/state ledgers in controlled fixtures and a closed transition
   argument. Never force archived proposals. A new replay checkpoint alone
   cannot authenticate the original.
5. Fail closed per fold at the exact authenticated frontier: mismatch, missing
   event, unknown tail or unsupported dependency stops certification. Finite
   output matches cannot uniquely identify hidden state. Preserve full 28 x 128
   intended work, including failures/prunes as such, not fabricated completions.
   This audit verifies no original counts and does not narrow the no-rerun/
   full-goal requirement or authorize financial/account/optimizer reruns.

## Required Negative Fixtures (Design Only; Not Run)

- Wrong base/fold/kwargs seed; seed=None; unlogged reseed; extra draw in either
  RNG; omitted call returning the same integer/category. Proposal-only matching
  must not certify hidden-state mismatch. Synthetic positive controls compare
  known full states of BOTH RNGs, including positions/caches, at startup,
  post-startup and mid-trial boundaries.
- Swapped parameter/choice order or scalar types; changed bounds/log/step;
  omitted fixed/single/repeated suggest; requested/effective collisions; bridge
  substituted for legacy order; signed-zero/lossless versus rounded float logs.
- 9/10/11 COMPLETE+PRUNED boundary; FAIL consuming draws; PRUNED with/without
  intermediates, changed step or NaN; duplicate params; tied objectives with
  changed trial/storage order; implicit-invalid versus explicit-COMPLETE tell.
- Missing/duplicate/reordered ask/hooks/tell; after_trial exception before
  storage; uncaught failure skipping callback; truncation mid-RUNNING/suggest
  or hook/commit boundary; stale cache; reordered WAITING queue; omitted failure.
- add_trials-only, forced enqueue, seed restart, reseed and future-history
  preload must fail equivalence claims. Include degenerate output equality so
  matching values cannot replace method-trace/state proof.
- Changed callback order/state/stop or callback RNG draw; constraints/custom
  callable/patch; concurrent writer, constant_liar/multivariate, heartbeat,
  timeout/interrupt or altered dependency/CPU/thread policy. Inject one-ULP
  likelihood/argmax perturbations. Independently detect log/provenance tampering
  and missing original custody despite matching proposals.

Future admission requirements only: no tests or replay were executed.

## Exact Source Hashes

Paths are relative to the canonical repository. O-prefix =
.venv/lib/python3.12/site-packages/optuna/. SHA-256, full file bytes:

~~~text
Q1 src/quantbt/walkforward.py (270126)
cf3b8eb0d660f96954c8dea0b1325fc152a1e0ede0b7a99eccfd38e4754221af
Q2 src/quantbt/optimization/wfo_study.py (17185)
05823cf9f4ba2d9a7befc5b7e17d0a12a5c57cb89714b3a557309345a83b7637
Q3 src/quantbt/optimization/samplers.py (7235)
620b6a9f1ca8c48e39962a604b3fe4da791051d13d66be78b28c5449d6eaceac
Q4 src/quantbt/optimization/space.py (9180)
f19c93bda0025fdd5fb948e387b50686c56f396dd255dc7a64db29e975fc2df3
O1 samplers/_tpe/sampler.py (38355)
e679c8dcf0af6cc85b70a31154b84c25f0f505ec8a574d2e475797fb78ea051d
O2 samplers/_random.py (1991)
136a60abd5c882bf05a3bd4e2f8d9fa5f9b4549936a1e6e5563984b4a925bc93
O3 samplers/_lazy_random_state.py (729)
f4234f5fd7388d4337d9fec9afe8c32b263b69e22bd7a2cc54c6d08d7ff9e502
O4 study/_optimize.py (9438)
ad1b5b8e88f4f04a17924f0f01cf81035f27152d51053cf7cf13e8982b89adc2
O5 study/_tell.py (6463)
f3da976c840e5059f6f33b9bf2e5aa3b60f7d64a6026c2e269739bca5b8626e9
O6 study/study.py (60079)
9376f6a4b0cdee99d15b784750308b33c796380487a8ae9f12be159b222fa747
~~~

Installed implementation is study/study.py, not study/_study.py. The tenth
file follows QuantBT's parameter-order delegate; Trial internals remain unaudited.

