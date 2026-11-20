# Q121-16.7 - Static Request Reference Ownership Admission

20 November 2026 UTC; baseline `b7541c3`. Authority is the
[completion contract](COMPLETION_EXECUTION_CONTRACT.md),
[16.7 plan](../../../upgrade/implement.md#q121-16-7) and
[guide 15.I](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15).
This is the missing Python request-reference observation from the
[static owner report](STATIC_PUBLIC_OWNER_REPORT.md), not a replay of its
147 financial calls or a new economic/performance certificate.

## Exact Scope

Use the current qualified native wheel `c02dc97b` and the original immutable
128-bar static fixture. Fresh staging must verify RECORD, extension origin,
current Rust pins, API/ABI and runner capability before creating mutable state.
There are three independent Python wrapper lifetimes: score, compact and audit.
Each creates one cached request/runner, performs 128 bounded cache lookups plus
16 settling lookups, and uses the supported reset scopes at fixed checkpoints.
Unknown/account-only reset errors must leave the same cached request usable.
Cache close must remove its one Python reference, close the native runner and
release the wrapper; one newly prepared successor request per profile must
have equal immutable identity and a distinct mutable owner, then close.

Maximum six native runner constructions, **zero executions**, zero optimizer,
fit, build, network, benchmark, CI or release. A runtime call guard rejects all
financial execution, submit/advance and legacy-session routes. This qualifies
Python reference/cache ownership only: Rust Arc reclamation, output lifetime
and account execution are not inferred from Python reference counts.

At the identical sampling call site, the request has four references while
cached (caller, cache, sampler argument and `getrefcount` temporary), three
after cache clear. Lookup temporaries must be gone before sampling. No null
observation, post-hoc reference band or substitution with RSS is allowed.
Exact request identity is stable through supported reset and rejected reset;
all native diagnostics must retain zero execution/run counts. The wrapper
weak reference must clear after normal release. Old static soak receipts remain
unchanged; this does not reconstruct their missing historical series.

## Verification And Resources

Source-only checker, fake-owner adversarial tests and runtime guard tests run
before staging. Positive and negative cold checks cover missing/extra profiles,
wrong reference counts, reset failures, owner aliasing, nonzero execution,
missing samples and incomplete cleanup. Save every native diagnostic/error and
sample before assertions; then cold-read the complete report without loading
native code. Architecture and scoped links/whitespace precede publication.

Prospective wall 60 minutes, conservative hard stop 04:50 UTC; commands at most 600 seconds
cumulative including failures and custody, 120 seconds per command. One worker
and one numeric thread; source RSS 512 MiB, native 2 GiB; RAM available at least
512 MiB. New retained cap 16 MiB, scratch 64 MiB, disk at least 5 GiB plus the
80 MiB whole-lane forecast, 10,000 free inodes. No timing or memory-soak claim.

Only disposable inventory:
`.maturin/q121-16-7/attempt-001/static-request-ownership-01/scratch`.
Host PID/FD/maps checks, two protected hash passes and exact scratch cleanup
are required. Parent custody is
`carry-boundary-native-01/publication/final-protected-delta.json`. Keep every
source, wheel, old receipt/FAIL, data/alpha, active environment and offline
dependency; no global cache deletion. Commit the coherent result locally,
excluding the owner's unrelated plan hunk. Other R04/R05/R07/16.8 and P0-P3
obligations remain separate.
