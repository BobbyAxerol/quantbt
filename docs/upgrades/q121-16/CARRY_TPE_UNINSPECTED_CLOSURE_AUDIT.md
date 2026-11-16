# Carry TPE Previously Uninspected Closure Audit

2026-11-16 UTC. SOURCE-ONLY; NOT original-state recovery, a continuation
certificate, Carry completion, or execution authority.

## Scope And Budget

Root: /root/bobby/pool_alpha/quantbt. Read AGENTS.md,
MODE1_ACTUAL_RUNTIME_ADMISSION.md and CARRY_TPE_STATE_TRANSITION_SOURCE_AUDIT.md.
HEAD 9798a6538d2f0b35107bfffc47564c130d952ae4, feat/v1.2.1-economics-apf,
differs from prior HEAD. Owner upgrade/implement.md preserved. Local METADATA
declares Optuna 4.8.0, not proof of original execution.

TEN NEW source files: 152,681 full-file bytes. No prior algorithm file reread.
N2-N9: full numbered reads; N1/N10: lifecycle/conversion excerpts plus N1 method
index. Whole-file hashes matched before/after; not every line was reviewed.
N references use the manifest; prior findings were not revalidated.

Budget: 14 source-text commands charged each WHOLE input including repeats:
260,984 bytes. Add 212,654 metered output/context bytes (double-charge) and
32,768 final hash/readback/metadata reserve =506,406 bytes, <512 KiB/<1 MiB.
Read-command receipts through source hashes <0.05 s; conservative total with
final metadata/readback <1 s, below 60 s.

Only this <=16 KiB report written. No original journal/header/payload/bundle/
checkpoint reads; no imports/execution/tests/ask-tell/financial/native/replay/
build/network/commit. Owner census/frontier accepted without recounting or
certification. Parent Mode1 composition remains disjoint.

## Verdict

With equal initializer, TWO sampler RNG states, ordered calls/observations,
distributions, storage and pinned arithmetic, the inspected independent
single-objective single-thread path has no newly found unavoidable proposal
entropy. This is conditional, not proof of original inputs or complete closure.

Whole-process initialization is NOT deterministic: unnamed studies use uuid4
and trial lifecycle writes use datetime.now. Proposal-equivalent state may
exclude these fields only after proving no name/time/ID-observing hook, timeout,
routing or external consumer feeds them back. Such exclusion is still unproved
for the original calls. Source alone cannot identify the pending API boundary.

Induction needs equal initializer/inputs and deterministic transitions.
Proposal matches do not establish missing events, unique RNG state or original
authenticity. Seed restart/history import does not reproduce draw consumption.

## New Source Findings

### Trial And Hooks

N1:56-81: constructor fetches FrozenTrial, applies pruners._filter_study, then
calls sampler.before_trial. Relative inference/sampling is LAZY: first
relative_params access calls infer_relative_search_space then sample_relative,
once per Trial object. Do not eagerly invoke these again around the public API.
The prior independent TPE empty-relative path makes no draw, but placement and
exceptions matter; all-fixed/single trials can avoid it, explicit access can
trigger it earlier.

N1:624-653: repeated name -> compatibility and cached first value; otherwise
fixed -> single -> relative -> independent, in that precedence. The first
ordinary independent suggestion evaluates the lazy relative path first.
Fixed/single/repeated suggestions bypass sample_independent. Conversion/storage
FOLLOW sampling: failures can consume draws without leaving a stored parameter.
Suggest-call count is not draw count.

N1:655-668: a numeric fixed value that converts but is outside the distribution
only WARNS and is still used, not sampled instead. Warning-as-error policy can
abort before storage. Do not clamp/drop a queue item. Invalid conversion raises.

N1:168-171,335-338,689-701; N9:623-658: numeric compatibility checks class/log,
NOT bounds/step. Repeats can return the first value then warn; constructor
validation precedes caching. Categorical choice changes raise. Preserve both
distributions, calls, warning policy and exception boundaries.

N1:484-515: report float-casts value and int-casts step, rejects negative steps
and keeps only the first report per converted step. Raw steps can collide;
conversion errors precede duplicate suppression. N10:451-462 uses max step,
not insertion time. should_prune explicitly calls the pruner (N1:517-547);
the constructor/suggest filter remains a dependency without should_prune.

N1:703-707,770-782 uses shallow cached trials/lazy storage attrs. N3:358-365
returns stored FrozenTrial directly; deepcopy=False copies only the LIST
(399-403). N10:140-172,298-303,419-449 retains mutable dicts. Prove no aliased
mutations or record them; out-of-band replacement need not refresh Trial cache.

N2:165-228: inherited before_trial/after_trial/reseed_rng are pass, closing
the prior RandomSampler inherited-hook gap, NOT TPE's override reseed or custom
hooks. N2:241-267 invokes enabled constraints_func on COMPLETE/PRUNED, rejects
NaNs and writes constraints in finally even on failure. Prove None or close it.

### Normalization And Numeric Path

N9:139-197,340-392,661-703: float bounds/step cast and incompatible high is
reduced using Decimal(str(...)); integer bounds/step int-cast and high is grid-
adjusted. Single tests can bypass RNG. Decimal precision/rounding/traps/context
and str/float conversion semantics are influential ambient inputs. Pin them
or prove irrelevance for the original ranges; source defaults are not evidence.

N9:457-548 preserves ordered categorical tuples. Internal conversion chooses
the FIRST equality match, with NaN-aware fallback: True, 1 and 1.0 can alias.
Stored external choice can differ in type from raw returned/cached value
(N1:648-652 vs N3:215). Preserve both and the internal index; JSON equality or
choice deduplication is insufficient. Numeric conversion rejects NaN/nonpositive
log values, but is not general range/grid validation. Do not add skipped checks.

N8:61-76,171-239 preserves dict/choice order, one-hot encodes categories and
expands stepped/log-integer bounds appropriately. N8:153-168,265-301 decodes by
first argmax, rounding/clipping, math exp and nextafter for continuous upper
bounds. This is the startup RandomSampler transform, NOT a universal TPE
postprocessor. Distinguish requested, adjusted, sampled, returned/stored and
QuantBT effective parameters.

N4:54-78,89-115 appends prior weight, normalizes weights and preserves space/
observation order. Exact weights callable/result, counts and prior affect
mixtures. N4:139-166 normalizes category kernels; distance functions are external
code. N4:174-251 computes stepped/log bounds, sorted means plus prior, neighbor
bandwidths, endpoint handling and magic clip. Its argsort has NO explicit stable
kind: the prior objective stable-sort finding does not extend to all sorts.
Pin NumPy/order; do not "stabilize" or substitute a revised algorithm.

N5:86-150 consumes supplied RNG via mixture choice, categorical rand, then a
broadcast numerical batch passed to N6.rvs(random_state=rng). It forces the
categorical CDF tail to 1 and rounds/clips discrete draws. Branch/size/shape/
distribution/candidate order determine calls. Independent TPE still handles
parameters sequentially; batching across parameters changes its draw schedule.

N6:269-283 draws ONE uniform array then applies inverse CDF. There is NO random
rejection loop here. Newton's <=100 iterations (198-221) and tail convergence
(78-106) consume no RNG: arithmetic affects results, not additional draws.
N5:154-223 likelihoods depend on unique/inverse operations, Gaussian masses and
log-sum-exp; rounding can change final argmax. NumPy choice/uniform internals
remain uninspected: output counts do not prove full RNG state advancement.

N7:133-142 switches at x.size=2000: smaller arrays use scalar math.erf; larger
ones use piecewise NumPy Polynomial approximations (112-130). Actual candidate/
kernel shapes and central/tail masks matter. Splitting/repacking batches can
alter arithmetic while retaining logical inputs. This is a proof obligation,
not demonstrated original nondeterminism.

N6 imports NumPy/math/sys/functools and local N7 erf, NOT scipy.special.
_ndtri_exp is defined inside N6, not a separate local file. The local helper
path is now inspected, not NumPy RNG/ufunc/sorting/Polynomial internals, libm,
FP modes or dependency initialization. A SciPy-derived license is not proof
of a SciPy runtime call; other original callbacks may still depend on SciPy.

### Storage, Time, IDs And Global State

N3:49-58 starts study/trial counters at -1. Study IDs increment per storage;
trial IDs across all its studies, trial.number by per-study list length
(156-172). Deletion does not rewind counters. Duplicate explicit study-name
failure increments the study counter BEFORE rejection (72-81). Templates are
copied, then ID/number overwritten. Storage lifetime and all creation/failure
order matter, not just terminal count.

N3:371-405 preserves insertion order with state filtering; WAITING-only reads
maintain a mutable cursor (382-392). State/value transitions update timestamps
and best cache (265-323). Only COMPLETE updates best; strict comparisons keep
the first cached winner on ties. These affect callbacks/early stops even when
TPE sees all trials. No COMPLETE makes best lookup raise (244-256).

N3:80-81 uses UUID names; 186,280,283 writes wall-clock timestamps. N10:305-318
validates presence and 464-475 derives duration. ID renaming requires a
lookup-preserving bijection, preserved trial.number/tie/queue ordering and no
ID/name-observing callback/filter/constraint/seed logic. QuantBT fold identity
used in seed derivation is NOT a disposable storage ID.

N4/N5 sampling uses only supplied RNG. N6:280 creates unseeded RandomState
ONLY without a truthy random_state; N5 supplies it. No module-global NumPy
sampling or Python random draw was found in these selected helpers. N6's
process-global LRU caches memoize numeric functions, not RNG: under fixed pure
arithmetic they affect timing, not results. This does not close custom
callables/imports/patches/pruners/callbacks/cross-study consumers. Pin warning
filters/hooks, np.seterr, Decimal context and FP environment.

N10:205-296,344-364: FrozenTrial suggestions return recorded values, report
does nothing, should_prune=False. create_trial (556-593) supplies timestamps/
validation. Neither evaluation nor template insertion proves Trial transitions.

## Exact Original-Call Inputs To Check

Require authenticated original evidence, not inferred defaults:

1. Loaded source/artifact/module/class identities; explicit AND resolved seed,
   startup/EI, gamma/weights, prior/magic/endpoints, multivariate/group/liar/
   constraints/distances/hooks/patches; both RNG initializations and reseeds.
2. Base/fold seeds/mapping and derive route; sampler/storage lifetime/sharing.
   Prove study27 independent of earlier RNG/seen-set/callback state. Check actual
   legacy/bridge route, original ranges/types/order, not sorted model JSON.
3. Ordered suggest APIs/types/names/bounds/steps/log/choices, raw/adjusted
   distributions, fixed/queue/template inputs, repeated/single/partial calls,
   warnings/exceptions, relative_params access and Trial/hook boundaries.
   Keep sampled/returned/stored/effective representations, signed zero and
   categorical aliases separate.
4. Direction; full eligible prefix/order/numbers/states/value bits; failures/
   partial RUNNING records; raw AND normalized reports/tell inputs; attrs/
   constraints; queue/cursor/best/live-Trial caches; duplicates, pruner/callback/
   early-stop state and mutations. PRUNED is not the QuantBT ledger's -inf.
5. Actual public optimize/ask/tell order, n_jobs=1, one writer, catch/stop/
   callback policy; no influential timeout/heartbeat/interrupt or external
   RNG/ID/time feedback. Pin Python/NumPy/libm/CPU/FP/thread/shapes, Decimal,
   warnings and np.seterr.
6. Last authenticated event and pending study27/trial112 boundary: pre-creation,
   RUNNING, mid-suggest, post-sample/pre-storage, pre-tell, hook or post-terminal
   differ. Census and model/history custody do not identify it or RNG position.

## Missing Closure

NOT a transitive-closure PASS. Uninspected local obligations include
pruners/__init__.py::_filter_study and the selected pruner; storages/__init__.py
backend selection and storages/_base.py inherited updatability/attr helpers;
trial/_base.py, trial/_state.py and study/_study_direction.py contracts;
_convert_positional_args.py, _deprecated.py and _warnings.py wrapper/policy.
Trial's skipped deprecated aliases need inspection if used. No eleventh file
was read.

At QuantBT boundaries, prior NormalizedSearchSpace bridge, effective-parameter
normalization and early-stop/callback helpers remain open unless proved inactive.
Resolve exact defining paths/active calls, not guesses from filenames. Custom
gamma/weights/distance/constraint/hooks extend closure. Numeric/environment
qualification must cover NumPy RNG/sorting/reductions/Polynomial and Python/
libm/Decimal. One Optuna thread is not cross-platform bitwise portability.

## Bounded Next Proof Design (Not Run Or Authorized)

1. Separate source pass: <=10 unresolved files/256 KiB export/20 read seconds,
   <=8 KiB receipt. Prioritize active filter/storage/wrapper and QuantBT
   normalization/callback edges. Prove inactive branches; caps leave explicit
   gaps, not PASS. Authenticate original environment separately.
2. Separately authorized OWNER exporter seals study27 initializer/event tape:
   <=128 creation slots/32,768 API events/16 MiB, including unsuccessful/partial
   calls and raw/normalized types/bits through the authenticated frontier.
   Missing events/overflow STOP, not trim. Shared earlier influential state
   invalidates isolation and requires a separately bounded all-prefix design.
3. NEW nonfinancial admission only: one worker/thread, <=512 MiB RSS,
   <=60 s/command/180 s total, <=16 MiB scratch/16 MiB retained proof.
   <=12 known-state fixtures, <=16 trial creations each; compare BOTH full RNG
   states including positions/Gaussian caches and Trial/storage/hooks. Cover
   hidden draws with equal outputs, cached/fixed/single/startup paths, post-draw
   failure, Decimal/warnings, category aliases, 1999/2000-element erf. Preserve
   FAILs; no financial/native/JIT/original-data evaluation.
4. After gates pass, reconstruct only the authenticated prefix from its exact
   initializer, <=128 study trial creations. Generate, never force/enqueue,
   proposals; no future-history preload or frontier reseed. Supply archived
   nonfinancial returns/prunes/control inputs at original boundaries. Compare
   every raw proposal AND normalized/storage transition; retain both RNG
   ledgers. Stop on mismatch, missing event or cap. Do not consume the next
   unknown call/pending proposal as a diagnostic.
5. Require closed transitions and authenticated initializer/tape, not two
   agreeing reconstructions. Without an original RNG checkpoint, induction
   depends on complete authentic trace/closure; outputs alone cannot prove it.
   End at the proven frontier. Sampler equivalence is NOT full WFO/model/
   financial continuation, completion or permission for a suffix.

## Source Hash Manifest

N1-N10 prefix: .venv/lib/python3.12/site-packages/optuna/ under the root above.
SHA-256; full-file bytes in parentheses.

~~~text
N1 trial/_trial.py (30178)
87f517aea771c97f77a3d348b5fbb80d667bd8a93979b71d71bf0354165b9134
N2 samplers/_base.py (9695)
2a0c042e887f9d56127f9c1157419edf5d083720856cc3c123d5bb2fcc7409df
N3 storages/_in_memory.py (15560)
1f7fe9b8a1860488faa46fb5539f103c61f0d5c0628d81a324c0d5d51a4b22c9
N4 samplers/_tpe/parzen_estimator.py (10723)
f9a7bafbfc5d6e26d51bad4b6700e65d8a59c045a435f236155b1b496ad25a99
N5 samplers/_tpe/probability_distributions.py (9882)
ed849bb38b41d538c783f3d1dcd9c134615ae6c396e2917311880a4e4150b871
N6 samplers/_tpe/_truncnorm.py (11698)
9a688320ca2c9b255ea9fc259ac8641a79e89bb08240523e2899a077017fb382
N7 samplers/_tpe/_erf.py (5072)
0298f162fce1ed49d2ebd18637a365b8aa8cf3d47ac8f5cbb28174767054df0b
N8 _transform.py (11926)
4580f03fd2338262fa6d4a47b6f1a39950134835b2f0dfa96e01bec942fa4fdc
N9 distributions.py (27625)
3a0eed600201308b60b09a3b6413ed110fdff1ef649a7c7f70fa5f783527c170
N10 trial/_frozen.py (20322)
9dd51b946b8b73b589425f715ec10373cb794b18f87f766048259f3d0cdc318d
~~~

