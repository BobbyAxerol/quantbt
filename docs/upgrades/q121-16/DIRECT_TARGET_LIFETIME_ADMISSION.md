# Direct Target Output Lifetime Admission

20 November 2026 UTC, baseline `9d2527d`, under the
[completion authority](COMPLETION_EXECUTION_CONTRACT.md) and
[Q121-16.7](../../../upgrade/implement.md#q121-16-7).
This implements the six explicitly named RC01 routes in the
[remaining lifetime map](REMAINING_RESET_CANCEL_SOAK_MAP.md), not another study.

## Contract And Roster

Use `NativeVectorizedBackend` with explicit Rust authority for units, notional,
weights, equity-fraction, pct-equity-transition and static-DCA schedule. Each
route gets one backend, two distinct immutable requests/accounts, cache clear
and normal owner release. Keep the first complete output/native view/work
snapshot alive and verify its bytes after the second call and release. Do not
invent reset/cancel APIs for immutable one-shot requests.

Each request has eight UTC hourly bars with constant price 64, multiplier 2,
initial capital 1,000, leverage 5, maintenance 0.005, one-way fee 1/128, no
funding/slippage, lot step 0.5. A enters one long contract at bar 1 and exits at
bar 4: fees 1+1, final equity 998. B starts one day later, enters short 0.5 and
exits at bar 4: fees 0.5+0.5, final equity 999. Notional targets are 128/-64;
weights 0.2/-0.1; capped-fraction/transition inputs 0.8/-0.4 with cap 0.25.
The lot grid holds quantities constant despite fees. DCA declares entry/exit
absolute targets before execution. No liquidation, rejection or extra orders
is expected; all other target values are zero. This is a lifecycle/accounting
fixture, not market or investment evidence.

Exactly twelve maximum original financial invocations, no reference replay or
optimizer. Native starts, scoring steps, submissions and fills must be read
from the actual producer, not inferred from that ceiling. Bind real generation
and physical-task scopes. Preserve full original native/public returns and
source/work/error prefixes before assertions; no retry if a new failure occurs.
First account is a measured feasibility gate for the remaining eleven, not a
performance benchmark. Saved outputs are cold-read later without execution.

## Artifact And Verification

No production source or Rust changes. Reuse only the exact current native
wheel `c02dc97b9127374f798e9569167626a5c9bbd962b66f4e3dcc26229516d44f76`
after current Rust pins, build output seal, RECORD, origin, handshake and
zero-account surface checks. Fresh staging required; no installed-core claim.
Pure dispatch/oracle/negative tests and architecture precede staging/accounts.
Independent whole equity/positions/fee/funding/turnover/margin expectations,
request/native-call identity separation, frozen snapshots, output-buffer
nonaliasing and cache/owner reclamation are required. Existing unchanged
cross-profile accounting proofs are reused, not rerun in three profiles here.

Record current RSS/FD/thread/child/reference/cache observations around the
sequence and release, distinguishing live outputs from released owners. A
two-call owner sequence is not a sustained memory-plateau/RC12 certificate.
Unobserved Rust Arc reclamation stays unqualified. RC02-RC12, broader R04/R05,
whole-WFO, final artifacts and 16.8 are not inherited from RC01.

## Resources And Custody

Fresh hard stop 20 November 2026 11:30 UTC. One worker/numeric thread, source
RSS <=512 MiB, native RSS <=2 GiB; <=120 seconds/command, <=1,800 seconds combined
including <=600 seconds source/cold and <=180 seconds publication reserve.
Scratch <=256 MiB, retained <=64 MiB plus 16 MiB publication/Git forecast;
disk >=5 GiB plus remaining 336 MiB forecast, RAM available >=512 MiB and
>=10,000 inodes. No build/JIT/fit/network/CI/release/default change.

Native packet caps stay 256 arrays/256 KiB header/4 MiB raw; financial JSON
256 KiB and complete public JSON 2 MiB. Keep full overflow/failure evidence,
never truncate. Original public object pickle is additional custody; codecs
must retain every declared field, dtype, shape and value.

Only ignored inactive
`.maturin/q121-16-7/attempt-001/direct-target-lifetime-01/scratch`
may be removed after host PID/FD/maps review and two protected hash passes.
Parent custody is `financial-reuse-validation-01/publication/final-protected-delta.json`.
Preserve all old evidence, FAILs, source, data/alphas, artifacts and environments.
