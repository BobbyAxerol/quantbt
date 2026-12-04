# Mode 1 Whole-Call Phase Profile Source Admission

Prospective 16 November 2026 UTC. Opening read12:34:52UTC; this is a new
source/cold grant, not renewal of the closed archive/census grant. Hard stop
14:04:52UTC,600commandseconds cumulative,120seconds per command. Book60seconds
for initial source/contract/dependency reads and delegated source inspection;
charge subsequent tests/architecture/host checks explicitly.

Authority: [completion contract](COMPLETION_EXECUTION_CONTRACT.md),
[phase16.7](../../../upgrade/implement.md#q121-16-7), detailed guide
[15.A--I](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15)
and42.4--42.6, [frozen factory/route](MODE1_NEXT_DIAGNOSTIC_ROUTE_MAP.md).
The explicit429group historical dedup is already complete; no repeated mutation.

## Scope And Isolation

Only the detached `upgrade/local/q121-16-7-owner-followup` worktree, starting
atfd7580d, receives code/tests. Canonical source, native/dependency/artifact pins,
Carry accounts and its runtime lock stay frozen. One delegated author may own
only the phase-hook registry and its tests; main owns profiler/driver source.
Close writers before seal/qualification. No financial/native/JIT calls,
optimizer, build, install, network, CI/release or production activation.

Implement an external opt-in profiler and original-factory binding preparation,
not a replacement scorer, new WFO method or execution endpoint. Keep one original
delegate call, arguments/return identity, exception precedence, RNG/order and
ownership. Bind hooks to actual loaded code/file/qualified-name identities;
restore descriptors on normal/error exits. Unknown hook/source/profile state is
an instrumentation failure, not an economic outcome or retry authorization.

## Measurement Contract

Use cProfile for the complete call graph and wrappers for nested phase spans;
do not install a competing sys.setprofile hook. Inclusive spans overlap and must
not be summed. Export exclusive attributed time and unattributed residual against
the same outer monotonic interval, plus process CPU and instrumentation limits.
Sampling branches must be observed at actual RandomSampler/TPESampler dispatch,
never inferred from trial ordinals or additional history/RNG/suggest calls.
Native delegate duration excludes capsule/getter/adaptation; it is still Python
boundary elapsed time, not Rust-internal matching time. Setup, persistence and
cold reduction are outside the original public-call interval. Instrumented timing
does not qualify matched latency, same work, accounting or whole-study correctness.

Keep outputs/source binding/status explicit and bounded; missing hooks/overflow
or profiling failure preserve the original public output/error and fail closed.
Raw financial/native/public custody uses the existing archive, not another codec.
Future actual diagnostic requires separate exact-artifact/factory/output/RSS/time
admission and cannot overlap the live Carry timing/financial lane.

## Tests, Resources And Cleanup

Cold synthetic tests: nesting/exclusive/residual, recursion, exceptions, failed
clock/capture, unsupported source/descriptors, restore after partial installation,
actual branch observation, one-call/unchanged return and source/factory identity.
Inspect the fixed source anchors without importing an optimizer/native backend;
actual factory/runtime remains NOT_RUN. Architecture thresholds unchanged.

One cold worker/thread, RSS512MiB, scratch16MiB. Existing proof49,496,064B and
worktree123,691,008B are protected. Prospectively forecast at most8MiB additional
retained plus16MiB temporary test scratch: source proof64MiB, inclusive worktree
144MiB, conservative source peak160MiB. No output-cap changes. Preserve5GiBfree
plus the entire remaining Carry6GiBretention/128MiBscratch and remaining source
peak; RAM available512MiB/inodes10,000. Check before each test command.

Cleanup inventory only ignored synthetic pytest/import scratch from this grant;
save inventory/protected hashes before deletion, host-owner checks and Carry pin
verification before/after. No evidence/source/artifact/environment/cache deletion.
Commit focused WT source and canonical docs separately, excluding owner plan hunk.
Archive/census/earlier FAILs and costs remain. Actual Mode1 call/profile, remaining
owners/compiled qualification/matched/reset/cancel/soak and16.8remain mandatory.
