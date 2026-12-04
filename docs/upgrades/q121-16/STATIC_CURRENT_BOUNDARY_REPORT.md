# Current Static Owner And Rejection Qualification

21 November 2026. Baseline `7ca596f`; continuing Q121-16.7/RC05/P0--P3,
not a new research study. Status: **PASS_CURRENT_STATIC_OWNER_AND_SUPPORTED_REJECTION_NOT_NEW_SOAK**,
subject to the final host cleanup/two-hash custody receipt in the
[machine index](static_current_boundary_result.json).

## Planned And Actual Work

All sixteen registered financial invocations ran once on the exact existing
native wheel `5860ebed7f50d9eba9fdd1fc7718cbaa918013c294e4ebd8e9f05ded87cf9937`.
Fourteen used the existing static wrapper; two used explicit bounded-audit
native requests. No optimizer, fitting, build, JIT, network, financial retry,
production/default change or repeated 144-cycle soak.

| Population | Invocations | Accounting And Purpose |
|---|---:|---|
| Original static fixture | 8 | One BUY 1 at 100; capital 1,000, fee 0.78125, final equity 999.21875, residual position 1; 96 passive orders remain working |
| Rejection fixture, three profiles off/on | 6 | Cancel missing order then passive bid: final equity 1,000, no position/fill/fee/funding, one rejection, two lifecycle events |
| Explicit audit caps 0/1 | 2 | Same rejection/accounting; physical detail retained 0/1 and dropped 2/1; complete terminal state retained |

Twelve capture-on invocations independently report twelve native account
starts, 689 commands, seven fills and 1,536 entered/completed FullSession
calendar steps including opening. Four capture-off calls stay **UNMEASURED**;
their fixture expectations are not added to measured telemetry.

## Owner And Output Contracts

Main fixture output agrees recursively, including dtype/shape/float bits, with
only the two declared owner generation/run-count fields checked separately.
Off/on capture, one intentional post-native diagnostics exception, immediate
recovery, all three existing reset scopes and a fresh owner after release agree.
The exception is a consumer failure after successful finance, not a failed
account or a reason to retry it.

Seven same-site Python request-reference observations are all 3. All nineteen
compiled input-array references remain stable: command pointer 6, other arrays
5. The complete command fingerprint is unchanged. Escaped raw/work outputs
remain unchanged after later calls and close; the Python wrapper is released.
Two closed-runner calls and two unsupported non-audit cap requests reject
before execution. These are not four extra financial invocations.

## Rejection And CountOnly Conclusion

Every supported profile reports one rejection. Audit terminal codes are `[3,0]`,
statuses `[3,0]`, processed `[true,true]`, active `[false,true]`: the failed
cancel is rejected and the later passive bid remains working. Audit caps do not
erase those terminal facts. Score/compact do not expose terminal capture;
absence is unavailable data, not a fabricated rejection code zero.

The [source reachability review](STATIC_CURRENT_BOUNDARY_SOURCE_REVIEW.md)
finds no supported active-terminal-capture plus CountOnly path: detail capture
selects Collect. Actual current controls agree. Therefore this evidence does
**not** justify a Rust getter patch or rebuild. This is a bounded supported-path
conclusion, not a guarantee about arbitrary private-state injection/panics.

## Tests, Cost And Retention

Fifty-two source/pure tests, architecture, exact-wheel staging/origin/handshake,
zero-account startup, sixteen controls and full independent cold readback PASS.
Four additional cold publication tests must pass before final custody. The
guarded commands through cold readback used 14.368719 seconds; controls used
5.041126 seconds, observed peak tree RSS 185,171,968 bytes. These tiny fixtures
are correctness/ownership witnesses, **not a throughput or speedup benchmark**.

The draft harness's nonexistent cap payload field was caught before sealing/
execution, corrected to the exposed request getter, and independently reviewed.
All commands so far PASS; earlier unrelated FAIL/UNKNOWN/INCONCLUSIVE receipts
and the original constructor-count limitation remain unchanged.

Six genuine inherited document preimages cover the disposition updates. Final
publication validates all saved packet hashes, both inherited full hash passes,
host PID/FD/maps twice, complete scratch archive/readback and exact inactive
staging/pytest cleanup. No global cache/service/environment/evidence deletion.
See the [cleanup receipt](../../maintenance/Q121_16_7_STATIC_CURRENT_BOUNDARY_CLEANUP.md).

## Allowed Conclusion And Remaining Work

This closes the named current static-owner dependency boundary and supported
rejection/capped-terminal question. It does not renew the historical plateau,
prove native constructor counts, certify arbitrary WFO or complete 16.7.
R1/default scalar-process boundaries, R04/R05, remaining P0--P3 action authority
and final 16.8 source/artifact/installed qualification remain mandatory. No
CI, push, release or default promotion. [Admission](STATIC_CURRENT_BOUNDARY_ADMISSION.md).
