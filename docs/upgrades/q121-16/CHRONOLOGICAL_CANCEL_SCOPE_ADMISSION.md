# Chronological Native Cancel Scope Closure

20 November 2026 UTC, baseline3344025, under continuing
[completion authority](COMPLETION_EXECUTION_CONTRACT.md),
[P0--P3](../../../upgrade/implement.md#q121-16-7-execution-p0-p3) and
[guide15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15).
Previous goal turn progressed: selected multi-TP policy/holdout qualification.
This lane closes the explicit native scoped-CANCEL_ALL implementation gap; it
does not reopen old optimizer studies or claim venue queue/attached fidelity.

## Contract And Architecture

Keep legacy API0.4/coreABI0.5,command buffers,contract IDs and default no-scope
fingerprints unchanged. Add separate opt-in capability/schema
`native_event_cancel_creator_scope_v1` /
`quantbt.native_event.cancel_creator_scope.v1` on existing chronological
request/session consumers. Old wheels reject required scopes before finance.

Python pure ingress compiles tag/tag-prefix and campaign/cycle/level predicates
against immutable source PLACE/REPLACE command identities into a CSR relation:
`command_indices:i64`, `offsets:i64`, `creator_indices:i64`. Command IDs are
nonboolean0..u32max; each relation row is a CANCEL_ALL,sorted/unique; offsets
start0,end at element count,monotonic; each creator row sorted/unique. Present
empty means match none,not unrestricted. No scope remains the frozen old path.
Retain Python equality/missing-value and prefix semantics,including explicit
metadataNone. Standard symbol/side/type/parent/group/OCO filters remain ANDed
inside the native owner. AMEND changes quantity/price,not creator metadata;
REPLACE/new accepted revisions carry their own creator identity.

The relation does not certify acceptance or live orders. The existing FullSession
matches it against each actual pending/waiting order's creator index at dispatch.
Rejected,filled,canceled,expired or future creators cannot become cancel targets
merely because ingress listed them. Do not expand into per-order CANCEL based
on a stale Python active snapshot. Do not add a second ledger/account,mutable
prepared cache,venue profile or metadata dictionary in the native per-bar loop.

Prefer borrowed immutable scope arguments over persistent session state so
reset/checkpoint/abort cannot leak a prior call's filter. Typed static requests
own immutable relations and include them in their request/cache identity; raw
callback steps pass only their admitted per-call relation. Disabled requests
must retain old bytes,keys,accounting and traces. Source projection retains real
creator metadata; never infer it from external order ID after replacement.

## Tests And Runtime Admission

Pure literal/negative tests first: exact/prefix/compound/None/empty scopes,
bool/int equality where already defined,immutable/deepcopy/pickle input ownership,
shape/dtype/CSR/order bounds,unknown wheel and cache identity. Source compilation
may scan creator metadata during preparation; budget comparisons/relations
explicitly and do not claim a performance improvement without measurements.

Rust source/library/FFI tests cover actual accepted creator IDs,same-bar command
priority,waiting children,AMEND/REPLACE/alias reuse,rejected/reused IDs,scope
ANDfilters,empty scope,expiry/reset/checkpoint/rollback,retention and future
metadata mutations. Existing no-scope oracles stay byte/financial unchanged.
Only after source gates admit one exact default offline wheel and at most32
tiny native accounts across Python/Rust/static/callback/prepared/scalar routes,
with literal fills/cancel transitions/accounting and complete output saved
before assertions. Reuse qualified unchanged witnesses instead of rerunning
completed studies. Finance failure stops; cold recovery before any replacement.

## Resources And Exit

Lane`chronological-cancel-scope-01`; new hardstop18:45UTC,3600commandseconds,
900percompile/build command,120perpure/short finance,240final custody. One
worker/numeric thread;sourceRSS512MiB/native2GiB;scratch3GiB,retained96MiB+
16publication;diskreserve5GiBpluswhole3184MiBforecast,RAMavailable512MiB,
10000inodes. Seal source/requests before each stage; retain all used versions,
FAILs,outputs,exact artifacts and costs. Host two-hash/exact inactive scratch
cleanup and coherent local commit required. No network/JIT/service changes,
research optimizer/model fit,CI,push,tag,release or default promotion. Other
partial-parent/venue/CountOnly/action/R04/R05/R07/16.8obligations remain open.
