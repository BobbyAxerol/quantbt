# Static Request Ownership: Observations And Capture Limitation

20 November 2026 UTC. **Python reference observations PASS;
constructor interception NOT_QUALIFIED.** This is not a full-admission,
resource-soak or physical-work certificate. See the
[admission](STATIC_REQUEST_OWNERSHIP_ADMISSION.md),
[bootstrap successor](STATIC_REQUEST_BOOTSTRAP_SUCCESSOR.md),
[cold recovery](STATIC_REQUEST_COLD_RECOVERY_SUCCESSOR.md) and
[machine index](static_request_ownership_result.json).

## Actual Native Observations

The exact current native wheel is `c02dc97b`, ELF `c4b73cb1`; RECORD,
origin, current Rust pins, API 0.4 / ABI 0.5 and runner work capability were
checked on fresh staging. Core source and Rust were not changed or rebuilt.
The original public static fixture is reused as immutable preparation only.
The previous 147 financial calls and 144-account series were not rerun.

| Observation | Score | Compact | Audit |
|---|---:|---:|---:|
| Cache lookups, including 16 settling lookups | 144 | 144 | 144 |
| Recorded checkpoints, cycles 0 through 144 | 10 | 10 | 10 |
| Request references at every cached checkpoint | 4 | 4 | 4 |
| Request references after cache clear, identical sampling call site | 3 | 3 | 3 |
| Cached request/runner entries after clear | 0 / 0 | 0 / 0 | 0 / 0 |
| Wrapper weak reference cleared after normal release | Yes | Yes | Yes |
| Initial and successor request/runner objects distinct | Yes | Yes | Yes |
| Original native execution-boundary counters | 0 | 0 | 0 |

The four references are caller, cache, sampler argument and `getrefcount`
temporary. Losing exactly the cache reference explains 4 to 3; this is not
normalization or an inferred zero. Each profile keeps one immutable request
identity through supported reset scopes at cycles 16/32/64/96. Account-only
and unknown reset reject explicitly; the next lookup still returns the same
request/runner. A successor has equal immutable fingerprint and an independent
mutable runner. All saved open-runner run counts are zero. After close the
native API omits run_count; it remains null/NOT_EXPOSED_WHEN_CLOSED, not zero.

## Failure And Honest Recovery

Two original FAIL receipts remain. First, the child-process guard blocked the
read-only Git source-pin query before native import. A prospective bootstrap
successor kept financial-call protection active and enabled the child guard
after identity checks; no account or constructor was retried there.

Second, the ownership sequence saved every native sample, error and complete
report before the oracle rejected its constructor counter. The module-based
Python profiling classifier recorded zero despite six distinct saved runner
owners. That raw counter is not qualified and has not been replaced with six.
The precise interception mechanism was not diagnosed by another native run.
The cold result reports constructor-call count **null/UNAVAILABLE**; six is
the observed owner roster (two per lifetime), not an intercepted FFI count.

Cold recovery validates only the reference/cache/reset/identity/native-counter
and weak-release observations. Zero execution is supported by the original
native boundary/run counters and sealed no-execute source/AST proof, not by
the failed constructor classifier. No ownership, reset, lookup, constructor
or account was run again to repair telemetry. Constructor-interception
qualification remains open if that harness is used for future work authority.

## Verification And Disposition

Original pure roster: 203 PASS. The bootstrap successor reused 202 unchanged
nodes and ran two source nodes (one affected, one new). Cold recovery reran
176 affected oracle nodes, added 12 adversarial recovery nodes and reran the
whole-runtime AST proof: 189 PASS. Together with 27 unaffected source nodes
whose relevant function dependencies are unchanged, there are **216 distinct
current source checks**, plus one publication control. No sums count a rerun
as another distinct test. Architecture and complete saved-report readback PASS.

R07's missing current Python request-reference observation now has a bounded
native answer. Its historical missing series is not reconstructed. Rust Arc
reclamation, account-output lifetime, resource plateau and other owners remain
separate obligations. R04/R05, remaining R07, final installed artifacts/16.8,
broader P0-P3 and CI/release remain open. This report does not amend defaults,
economics, performance gates or the guide's requirement count.

The machine index requires final host custody: two protected hash passes,
original source versions/FAILs preserved, only exact inactive ignored native/
test scratch removed. All artifacts, old evidence, data/alphas, environments
and offline dependencies remain. A later native use requires fresh staging.
