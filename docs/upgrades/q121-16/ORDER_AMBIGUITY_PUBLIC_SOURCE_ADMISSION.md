# Primary Ambiguity: Public Consumer And Window Source Admission

20 November 2026 UTC, baseline `b1b25e4`, under
[completion authority](COMPLETION_EXECUTION_CONTRACT.md),
[Q121-16.7](../../../upgrade/implement.md#q121-16-7-execution-p0-p3) and
[guide15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15).
Previous turn PROGRESS: current745engine/236FFI and exactc71bd8aewheel qualified,
fresh-seek false-support defect reproduced/fixed, cleanup/local commit complete.
This is source integration, not another account engine or an optimizer study.

## Public Request And Identities

Add `native_order_ambiguity_capture_limit: int | None = None` beside existing
native controls in EndpointConfig/NativeEventConfig and propagate through
current engine/API/preparation wrappers. Require exactint, notbool,1..65536.
None remains disabled. Requested capture is independent of report level: score,
compact/audit must retain requested primary facts without replay, while default
CountOnly allocates no history. Do not reconstruct from fills/terminal events.

Support current full-contract Rust static/prepared typed and0.4compat, legacy-loop
reactive (including reset-flat callback windows), and explicit chronological
static/reactive owners. Unsupported Python/replay/numeric co-runtime/IR or
financial-currency/non-event combinations reject before financial mutation;
never silently ignore the request or route through a different engine. Old
wheels lacking the route-specific capability/setter/getter reject before owner
creation/execution. Existing unsupported/default combinations remain unchanged.

Tag BacktestRequest metadata, public run/prepared profile identities and active
native immutable request fingerprints only when limit is non-None. Preserve
the exact default fingerprint preimage, economic payload, market/instrument/
command identities and existing RNG/sampler/selector/Ridge behavior. Partition
observer-bearing request caches; do not reuse a mutable capture owner under a
different requested limit. General prepared command builders must propagate
the option or explicitly reject unbridged request kinds before mutation.

## Same Native Owner, Typed Bridge And Window Rights

Extend immutable NativeExecutionRequestV1 through an additive opt-in builder;
the capture limit participates in a versioned fingerprint domain only when
requested. The existing NativeExecutionRunnerV1 configures the same FullSession
on independent reset, clears an earlier optional capture for a disabled request,
and exposes its committed snapshot. The existing FFI request/runner classes
delegate to the shared transport; old output tuples/headers are not widened.
Capture-bearing direct request execution rejects before creating its temporary
runner: callers must keep `new_runner()` to read the primary snapshot. Default
direct execution stays unchanged. Work-capsule preflight invalidates an earlier
snapshot without resetting financial state; a failed attempt cannot expose a
previous run's complete history. Disabled typed execution skips capture-removal
validation when no archive exists, avoiding an added pristine-position scan.
Full rebuild/reset/close, failed execution and independent results retain their
declared ownership. No Python matcher, new bridge per mode or second ledger.

Keep the full-source V1fresh-seek guard. Add explicit capture window(start,end)
to the same pristine FullSession for existing callback-window execution. Bounds
are local to its immutable market_range, start<end<=n_bars; configuration does
not step, seek or mutate money. A nonzero fresh seek is permitted only to that
declared start; all captured execution must remain in the declared window and
preflight rejects another bar before account mutation. Capture population starts
with native creation sequence0on the pristine owner, not hidden earlier orders.

Store first-bar observations relative to that declared capture window; snapshot
source coordinates include the immutable market-range offset exactly once,
executed_end is local committed support, complete only at the declared end.
No skipped prefix is described as executed. Checkpoint compatibility includes
limit/window; transactional undo remains O(changes), explicit checkpoint copies
only on request, reset preserves declaration and clears records. Invalid/tentative/
failed snapshots stay unavailable, never certifiedzero. Window and typed bridges
have distinct additive capabilities so old base-history wheels cannot claim them.

Python common consumers parse one exact committed snapshot with explicit ID
mapping after the primary run, validate window/limit/source against that owner,
and attach detached immutable facts to public full/score metadata. A requested
None/malformed/mismatched payload fails explicitly with original native output
retained; caller metadata cannot inject AVAILABLE. Clear per-run cold sidecars
before execution; reuse/cache clear/reset cannot leak previous observations.

## Verification And Resources

Author literal Rust tests for declared-window seek, bounds, relative/absolute
mapping, no false prefix completion, rollback/checkpoint/reset/independence and
typed request fingerprint/default/mixed-capture reuse. Add FFI bridge/ownership
witnesses. These remain NOT_RUN until separate compile/native qualification.
Python source/pure tests cover option validation/propagation, conditional default
identity, missing capabilities/unsupported ingress, immutable parsing, retention,
owner-bound projection and failure custody; architecture/format must pass.
Do not use synthetic mocks as an actual public/native accounting certificate.

Lane `.maturin/q121-16-7/attempt-001/order-ambiguity-public-source-01`, hardstop
16:30UTC. Source commands<=900seconds including180custody,120per command,
one test/numeric worker,RSS512MiB,scratch96MiB/retained128MiB plus16publication;
disk>=5GiB plus whole240MiBforecast,RAMavailable>=512MiB,10,000inodes.
Two disjoint writers own Rust source/tests and high-level Python/config tests;
parent owns low-level Python consumers/docs/harness. Both writers finished and
closed before guarded tests. A read-only Rust reviewer may inspect the frozen
candidate; any finding is resolved and recorded before the first test seal.
Close writers and freeze source before guarded tests; independent review bounded.
Zero compile/build/JIT/native/account/optimizer/network/CI/release in this lane.
Compiled and bounded actual-public gates get their own prospective admission.

Parent is `order-ambiguity-native-01/publication/final-protected-delta.json`.
Preserve all old source/FAILs/artifacts/binaries/data/private alphas/env/offline
caches and owner plan hunk. Archive every used source/document version before
editing; host PID/FD/maps plus two full protected hash passes, exact ignored
inactive scratch cleanup, report/current-status and local commit required.
No wholeP0--P3/16.7/16.8, performance, installed pair or release promotion.
