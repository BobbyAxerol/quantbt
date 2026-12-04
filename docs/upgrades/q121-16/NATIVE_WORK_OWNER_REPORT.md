# Native Financial Work Owner Qualification

15 November 2026, UTC. **SOURCE_AND_RUST_QUALIFIED / EXACT_WHEEL_AND_BRIDGE_OPEN**.
Authority: [admission](NATIVE_WORK_OWNER_ADMISSION.md), [FX fixture recovery](NATIVE_WORK_FIXTURE_SUCCESSOR.md),
[unrun negative-fixture review](NATIVE_WORK_UNRUN_NEGATIVE_FIXTURE_REVIEW.md),
[callback/rights continuation](NATIVE_WORK_CALLBACK_SUCCESSOR.md) and
[unconfigured API closure](NATIVE_WORK_UNCONFIGURED_API_SUCCESSOR.md).

## Actual Implemented Owners

| Quantity | Authority and exact interpretation |
|---|---|
| Original nonzero fills | FinancialAccount commit: newly committed original SpotFill/PositionFill, each partial separately. Not unique orders, fees, funding, settlement, corrections, retries or rejected previews. |
| Submitted commands | Disjoint static, typed callback, algorithm, package, controller and atomic-package origins. Count elements before rejection/dedup, not retained unique IDs. |
| Callback ingress | FFI observes exact-tuple cardinality before decoding. Its subtotal replaces the typed callback subtotal, never adds to it. Unknown cardinality/overflow is unavailable, not zero. |
| Scored bars | Strict event-only financial owner declares N/A. Controller input remains unavailable until its scoring-calendar contract is qualified; events/NAV samples are not renamed bars. |

The native snapshot is compact, frozen and scalar-only. It binds current
account owner/generation, definition IDs, counts/applicability and completeness.
Reading does not value, advance or replay an account. A public feedback-owner
read is allowed **only after done/failed**, preventing a live client from
inferring unreceived fills. Internal error/final-result capture does not depend
on successful NAV/report generation. A returned snapshot remains detached.

Checkpoint counters inherit committed history, with a different account owner;
never subtract baselines across owners. Atomic rollback retains attempted
command work but discards workspace fills. Post-commit output failure retains
committed fill counts. Counter overflow cannot reject or alter finance.
An invalid submit on an unconfigured account still has a real command population.

Capability `financial_actual_work_v1` and native schema constant1 are additive.
Python accepts explicit opt-in negotiation; a package label0.4.4 without the
capability is rejected by the required-reader check. Legacy request defaults
do not automatically require this capability. No alternate ledger/engine or
endpoint was added, and margin/fee/funding/clock/selection/RNG code was not
retuned to obtain these results.

## Proof And Failures

Final current source: **624 engine Rust PASS + 21 FFI Rust PASS**, zero ignored;
**90 cold Python PASS** (84 unchanged transport nodes and6new capability cases).
Architecture PASS. Full engine includes existing financial, correction,
funding, order, product, observation, risk and session safety oracles plus new
counter controls. FFI tests include raw rejected tuples, detached/frozen scalar
snapshots, no callback double count and the terminal-only rights predicate.
Rust unit tests create actual tiny test accounts; this is not zero financial
work. There were **zero Python financial API calls or research proposals**.

Retained failures: the first cold fixture omitted required FX; the first engine
batch incorrectly expected no acceptance-feedback callback. Both originals,
passed prefixes and costs remain. Source review also corrected the unrun
revision0 negative fixture, pre-observation submission custody, controller
completeness, active-owner information rights and unconfigured API applicability.
No guard, tolerance, risk predicate or monetary expected value was weakened.

The initial503library/4integration prefix and later623/21PASS are historical
or intermediate proofs, **not added again** to final624/21. The last common-owner
change intentionally requalified its engine/FFI dependency closure. Doctests
contain0examples, not an extra positive economic witness.

## Resource Closure

All admitted command costs, including both failures and requalification:
300.494992s; host cleanup1.717482s; combined **302.212474s /1800s**.
Observed peak RSS1377087488B, scratch2156494848B, within2GiB/4GiB.
Host cleanup checked156PIDs and1852protected files, removed677reproducible
compile-cache files plus registered empty pytest roots, preserving source,
artifacts, all logs/FAILs/data, environments and offline dependencies.
Observed free-space gain1990037504B; free9785663488B at receipt. Retained3567616B
within32MiB; empty scratch parents20480B remain, not reported as zero.

## Still Required

- Build/qualify the exact native wheel only after remaining bridge changes are
  frozen; this Rust test binary is not an installed0.4.4distribution receipt.
- Wire per-owner Python callback/FFI aggregates and lossless failure capture
  before close; reconcile full physical role/cache/alias lineage. Do not retain
  one permanent row per callback for an entire long study.
- Actual public static/feedback/package/failed-owner getter and accounting
  parity on that exact wheel. Normal-package count and full output-codec
  integration are not certified merely by an internal origin hook.
- Legacy target/event scoring-bar producers, Mode1regression diagnosis and
  affected matched measurements, current Carry pilot/full study, soak/resources.
- Final source/artifact/installed/evidence/docs closure in16.8.

No new speedup, whole-study telemetry, causal economics, whole16.7PASS or
CI/release claim. Historical INCONCLUSIVE/negative economics remain unchanged.
Evidence index: [native_work_owner_result.json](native_work_owner_result.json).
