# P0 Rust Chronological Account Owner

18 November 2026 UTC. **RUST_LIBRARY_OWNER_PASS / FFI_AND_FULL_P0_OPEN**.
Baseline `27be8aa`; [admission](EVENT_CHRONOLOGY_RUST_OWNER_ADMISSION.md),
[machine proof](event_chronology_rust_owner_result.json),
[approved plan](../../../upgrade/implement.md#q121-16-7-execution-p0-p3).

## Implemented Behavior

The existing Rust `FullSession` now owns the explicit modeled OHLC/OLHC phases.
It reuses the same command admission, order arena, parent facts, matching,
position, fee and account code as legacy execution. No second ledger, strategy
callback or replay was introduced. A typed profile supplies exact opening
clocks and a finite per-symbol minimum-notional vector. Legacy V2/V3 IDs,
generated registry, default financial semantics and old counterexamples remain
frozen for historical reproduction.

Opening maintenance precedes eligible opening orders. A solvent reduce-only
exit can proceed despite negative free initial margin. Remaining path segments
use first order/risk crossings with risk first at ties. Triggered stop-limit
can remain unfilled; children cannot consume a prior extremum. IOC/FOK stops
wait for their trigger before immediate-or-cancel rules apply. Each fill checks
maintenance before another candidate can rescue the account.

At close, price-arrival risk precedes exact-boundary expiry, declared funding,
funding risk and final point fills. Funding uses actual carried inventory.
Expiry inputs for this native V4 owner are UTC nanoseconds, not legacy bar
indices; unsupported boundaries reject. Pre-command projection uses open,
not the future close or funding. Fill-point minima use actual execution price.

Current-step typed records join phase spans to event/fill offsets and preserve
trigger, funding and pre-zero liquidation facts. They do not invent a fill or
exchange liquidation fee. Immutable profile/data identity and mutable point/
journal state participate in reset, bar retry/abort and committed checkpoint
restore. Restore rejects a different path even on the same market owner.
Phase-span offsets refer to the native legacy event buffers; additional typed
trigger/funding/account records are separate. They are not yet the public Python
lifecycle-counter schema. The versioned FFI/output adapter must reconcile those
identities and counters, not relabel them as already identical traces.

## Actual Test Evidence

Offline exact-binary runs qualified **584 engine + 67 execution = 651 tests**,
zero failed, ignored or filtered. This includes **18 new chronological-owner
test functions** and the 11 mathematical chronology units previously witnessed
only in a standalone binary. Tiny parameter loops inside a test are not counted
as separate named tests or optimizer trials. No Python public account, FFI,
optimizer, JIT or wheel producer ran in this lane. Rust unit tests do execute
synthetic financial accounts; this is not a zero-account computation claim.

| Control | Independently Expected And Observed |
| --- | --- |
| 1,000 capital, 19 contracts, fee 0.0004; solvent opening exit before later wick | 998.48 equity, both sides and both paths |
| Long gap to 80 | 618.632 equity; total fees 1.368 |
| Short gap to 120 | 618.328 equity; total fees 1.672 |
| Positive equity under MM at open 47.6 / 151.9 | Pre-zero equity 3.64 / 13.14; liquidation before exit |
| Insolvent open 40 / 160 | Pre-zero equity -140.76; no exit fill |
| Carried one contract; close funding 10; new close fill one contract | Equity 990, funding 10, final quantity 2 |
| Carried 19; terminal point 105; funding 1,197 | Pre-zero equity -102.76 retained; declared terminal equity 0 |
| Parent buy-limit 95 after an earlier high 120; child TP 115 | No reuse of high; child fills next open 116, equity 1,021 |
| Joint long/short identical modeled paths | No impossible mixed adverse-extrema liquidation |

Other actual controls cover future-close mutation, actual-price minimum,
stop-limit suffix, IOC/FOK trigger, exact open/close expiry with complete event
phase coverage, per-fill risk, score/detail accounting parity, non-mutating
opening projection, cache consistency, reset, transaction retry/abort and
committed checkpoint continuation. A native legacy V3 control still reproduces
the original zero-equity wick defect; it is not relabeled corrected.

## Failures, Costs And Scope

The original whole-workspace formatting check FAIL is retained: historical
files outside this patch need final hygiene. Exact changed Rust files pass
their scoped formatting gate; this is not whole-workspace formatting PASS.
A compile launch attempted while that formatter still owned the lock was
rejected before a compiler child. The first actual compile then found four
test-type errors (integer event rows and `step` arity), not a runtime account
failure. After the fixture-only correction, the two retained binaries were
listed and all unit names executed once. Every FAIL, log, source preimage and
elapsed cost stays; see [controller](EVENT_CHRONOLOGY_RUST_OWNER_CONTROLLER_SUCCESSOR.md)
and [fixture continuation](EVENT_CHRONOLOGY_RUST_OWNER_FIXTURE_SUCCESSOR.md).

Both source agents are closed. The test writer was stopped without a file;
the parent authored the bounded test roster. Read-only review identified the
untriggered-stop and phase-span issues before execution. Their fixes did not
change legacy semantics or risk gates. Source preimages reconstructed from
exact Git baseline plus the preserved owner hunk were hash-verified; these
are content preimages, not original filesystem metadata.

## Remaining Required Work

This qualifies the Rust library owner, **not a public native endpoint or wheel**.
FFI profile ingress/handshake, typed lossless chronology output transport,
whole-run output/retention, Python-to-native actual parity, compiled Numba,
public cancel/reset/segmentation and WFO policy/campaign continuity remain.
Last-price, full eligible quantity and joint modeled path remain declared
assumptions, not observed queue/latency or venue mark-tier liquidation.

P1 reusable multi-TP, P2 venue profiles, P3 conformance/closed-outcome reporting,
original 16.7 performance/telemetry/Carry/soak and final 16.8 remain open. Unit
timings are not speedup evidence. No default promotion, CI or release.
Host cleanup and complete protected hash readbacks are indexed in the machine
proof; only exact inactive compiler/test scratch is disposable.
