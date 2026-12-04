# Compiled Numba Chronological Intrabar Admission

19 November2026UTC; baseline `fdb6662`. Previous goal turn made concrete
progress: ordered-risk/public native qualification and the zero-maintenance
reference correction, committed with complete source/output/custody receipts.
Continue approved P0/P3 in Q121-16.7; do not reopen16.6 or call final16.8done.
Follow the[P0 plan](../../../upgrade/implement.md#q121-16-7-execution-p0-p3),
[guide15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15),
[clock](../../contracts/v1_1_execution_clock.md),[intrabar](../../fast_intrabar.md),
[execution ownership](../../architecture/execution-plan.md),
[strategy boundary](../../adr/ADR-RP-002-strategy-engine-boundary.md),
[WFO schedules](../../adr/ADR-RP-005-wfo-optimizer-schedules.md),
[completion](COMPLETION_EXECUTION_CONTRACT.md) and cleanup runbook.

## Scope And Frozen Semantics

Connect `intrabar_bracket_chronological_v1` to the existing scalar and
session-aware Numba kernels/public/prepared consumers. Preserve the contract,
post-fee admission, explicit OHLC/OLHC, true opening insolvency before funding,
post-funding risk, actual-entry marking and first-passage risk/SL/TP order.
Closing price risk precedes settlement; trailing applies to later bars only.
Keep legacy numerical behavior/defaults/outputs when the new policy is off.
No new account engine, endpoint, fill matcher or Python fallback advertised as
compiled. Multi-TP remains explicitly unsupported on Numba; no fake scalar TP.
Closed net outcomes stay unavailable where no admitted owner facts exist.

Prepared-consumer review finds the current profile omits the execution contract,
and `run()` reads the endpoint's current config while reporting the old shallow
profile dict. Qualify the zero-account old-method alias before correction claims.
Use an immutable financial-profile V2 including full contract, symbol/clock,
resolved sizing/account/execution/session inputs. This intentionally versions
Python prepared signatures (not native request IDs or account economics).
Recompute current financial binding before execute; config drift rejects before
an account instead of executing under stale provenance. Output profiles remain
per-run and can vary without changing accounting. Every returned profile is a
fresh projection from the frozen binding, not a nested mutable alias. Old
serialized/unbound runners must request fresh preparation rather than fabricate
V2 authority. This is existing-consumer integrity, not another account/cache.

The shared numeric helper is geometry only. Positional scalar inputs correspond
to the Python reference boundary; return `(equity, reference, reason, limit,
funding, ambiguous, funding_applied)`, reasons0/5/6/7 for none/stop/TP/liquidation,
NaN absent limit. Use checked finite arithmetic and no fast-math. Account/fill
mutations remain in each existing kernel. Both scalar/session wrappers pass
the explicit policy flag; metadata/config/preparation must retain the actual
contract. Legacy contract may not be silently relabeled as chronological.

## Proof Ladder And Work

Disjoint source delegation is allowed; all writers finish before seal/runtime.
Pure literal/property geometry, negative input/contract and architecture gates
precede execution. Demonstrate actual Numba nopython signatures with JIT enabled,
no objectmode, real scalar/session entry points and both audit passes.

Use the saved13ordered-risk native packets and zero-MM packet only for supported
single-TP shapes, with exact financial input/contract matching. Do not reexecute
those native accounts or claim identical full fingerprints when inactive inputs
differ. Save full new Numba/public outputs before assertions; compare all equity,
position,average entry,protection,fee,funding,flags,actual fills and dispositions.
Add only genuinely missing session/reversal/trailing/gap/sizing/future-mutation
controls under a frozen tiny roster and independent amounts. At most48Numba
interface calls/96kernel passes,24new reference accounts,16new native accounts;
old source/unit/financial evidence reuse is reported separately. No optimizer,
alpha retune, shortened old research study or new economics-superiority claim.

The changed two compiled owners and prepared binding also invalidate their
legacy unit-regression witnesses. Prospectively include the selected Phase31
kernel/session/prepared suites, not old research optimizers. Their tiny controls
are counted separately from the clinical roster: cumulative caps256Numba
interfaces/512physical kernel passes and128reference interfaces for the whole
lane, with complete input/output capture and observed dispatcher counters.
These caps replace the earlier48/96/24bounds; native remains16new accounts.
At most16legacy FillReplay unit interfaces are additionally counted explicitly;
their numerical behavior is not changed. Deselect the one historical warm-speed
test from this instrumented correctness run; leave performance to the registered
matched16.7measurement protocol, not a speed claim from instrumented tests.
Collection/roster and source gates precede the mixed JIT regression command;
JIT commands use the2GiB runtime limit, not a misleading512MiB source label.
If actual fixture sizes threaten retention, stop before launch and reforecast;
do not drop outputs or change the cases to make the gate green. Native packets
from the previous lane remain cold reuse, not newly executed controls.

Test standard/minimal/audit accounting, immutable inputs/reuse/reset, independent
source/market/parameter roles and causal prefix mutation. Public/prepared proof
is separate from helpers. Where representative WFO checks use tiny fixed pools,
label them software conformance, not mature-meta or full long-study economics.
No whole-P0/P3/WFO claim from a geometry suite or terminal-equity equality.

## Resource And Cleanup Admission

Opening14:57:22UTC; hard stop17:57:22UTC; <=1800commandseconds, one financial/JIT
worker and one numeric thread. Source512MiB/runtime2GiB RSS; JIT/runtime commands
<=600s, short account<=120s; keep RAMavailable>=512MiB. Scratch256MiB,retained
64MiB+8MiBpublication,disk>=5GiB+whole328MiBforecast and10000inodes. Exact existing
9cea3280native wheel only, fresh staging/origin/schema before new native calls;
no Rust changes/build/network/CI/push/release. Preserve source/preimages, all
FAILs and complete outputs; no blind financial retry. Source-qualified guards
may not be bypassed to make the test run. Host PID/FD/maps, two protected hash
passes and exact inactive scratch cleanup before commit. Full original16.7and
16.8and remaining P0--P3 continue until requirement-level closure.

## Collection Resource Stop

The first collection was terminated by the unchanged512MiBavailable guard before
any tests/accounts/JIT; stdout was empty and owned peak110MiB. Keep that FAIL
and4.04s cost. No successful account is replayed. Register one collection
successor only after800MiBavailable for import/collection; require1536MiBbefore
the mixed JIT/clinical command, keeping the live512MiBreserve and all other caps.
Instrumented dispatcher entries are attempts; completed passes are a separate
counter, so a compilation failure is never counted as completed execution.

## No-Touch Preflight Capture Recovery

The first regression had168PASS/1FAIL: the recorder tried to pickle a deliberate
`_Untouched` sentinel before the unsupported multi-TP refusal. No kernel ran for
that failed call. Correct only capture of this exact already-unsupported typed
multi-TP preflight: retain the intent plus opaque argument type/field descriptors
without touching execution inputs; then record the original explicit refusal.
Financial requests still require complete input/output packets, no fallback or
dropped payload. Reuse168source-identical PASS and five completed reference
packets; run the failed/unvisited nodes, not those successful accounts again.
Keep the first FAIL/partial ledger, attempt counts and all costs. Source/Rust/
account equations and every cap/deadline remain unchanged. Collection/old-code
pins and exact node identities must authenticate the reuse before continuation.

The continuation added8PASS then hit the same recorder fault in the paired
legacy-validation negative test, whose multi-TP is deliberately absent. Its
exact `_Untouched` type from the named test module also receives opaque type
descriptors; this is a no-execution preflight capture, not a financial payload.
Keep both failed ledgers and reuse176unchanged PASS; execute only failed and
unvisited nodes under round3. No completed account is repeated, no source or
test expectation changes, and every cap/deadline remains unchanged.

## Review And Frozen Clinical Roster

The compiled/source regression qualified730selected nodes (554fresh+176exact
unchanged PASS reused); both scalar/session dispatchers are nopython. Instrumented
speed test stays excluded. A read-only independent review then identified two
additional prepared provenance gaps: funding/clock preparation-config drift and
runner-owned contract/session replacement. Bind full active funding config values
and index plus configured clock/source rules, and compare executed runner fields
as well as endpoint config. Requalify the profile suite and affected real prepared
legacy control, not all scalar accounts. Series fingerprint checking is O(N) in
the active funding config; no new performance PASS is inferred.

Freeze13new tiny native controls: funded session reversal (literal1179.616),
next-bar trailing1015, target-gap1045, stop-gap970, protective-reentry985,
session force/reset1000, entry-window/stale1000, flat-only1030, dual-level OHLC
1015/OLHC985, terminal close1030 and two future suffixes970/1090. All start1000,
quantity3, single TP; detailed source-pinned builders declare account, costs,
multiplier and session policies. Reuse12saved native packets for new Numba
executions only. Whole path/fill/flags/accounting/cold assertions and native
origin gate precede any conclusion; no financial retry or new build.

The affected profile continuation completed20PASS including two actual prepared
Numba accounts, then its supervisor wrongly demanded a session dispatcher in
this scalar-only subset. Retain FAIL and all packets; recover cold from stored
JUnit/work exit0 plus unchanged scalar/session kernel hashes and prior real
nopython witnesses. No account/test rerun to repair this certificate. The next
profile-proof action authenticates the composite proof before clinical finance.
Its first attempt stopped before preparation because the checker used absolute
keys against the existing relative source-pin schema. One source-only successor
uses the producer's relative keys; no financial/test execution is repeated.

The first clinical command completed all12new Numba comparisons against saved
native outputs, then stopped before the first new native account because the
public harness indexed the one-dimensional funding-event mask as a matrix.
Correct that exact schema mapping, authenticate the saved12outputs/counts cold
and continue only the13unused native cases. Preserve FAIL; no repeated Numba or
native account. Preflight all public builders before the continuation's finance.

All13new matched native/Numba/reference controls passed, with the12previous
native packets reused cold. Complete the planned actual public NumBa prepared
retention/ownership witness using the funded session-reversal input: three new
Numba runs (audit/standard/minimal), same runner/immutable binding, independent
accounts and full outputs before assertions. Compare to the already saved native
output, not another native run; alter inspection/returned profile projections
between runs to prove no authority alias. Existing caps cover this work. The
cold audit also rejects six deliberate whole-output/fill mutations, no finance.

Close the genuinely missing sizing/cost coordinates with three permanent tiny
regressions: pct-equity/multiplier10 =>quantity0.5/final1050; risk10%/stop90/
multiplier10 =>quantity1/final1100; quantity3/multiplier2/slippage1%/fee0.0004/
tick0.1 =>final1046.89624. Execute each new NumBa/reference test once with full
capture; compare three NEW native counterparts against those saved outputs,
not repeat the existing13cases. Total native16remains within the original cap;
all API/kernel caps stay unchanged. No optimizer or performance claim.
The first new sizing fixture accidentally used weight3for percentage sizing,
which correctly produced1.5contracts,not the independently intended0.5. Keep
that complete NumBa/reference pair and FAIL; the successor uses weight1for
pct/risk modes,quantity3only for units. This is a new corrected fixture,not a
changed sizing formula or rerun of any successfully qualified account; the two
unvisited coordinates still run once. All observed work remains cumulative.

## Prospective Tick-Rounding Closure Amendment

An independent read-only review identified double quantization of an already
quantized TP in both chronological Numba owners and the Python reference. This
is a real candidate defect to reproduce, not a successful source-freeze claim.
First capture one scalar/session/reference pre-fix control: long1at2200,
tick0.1,absoluteTP2201.65 =>stored2201.6,but a second round may fill2201.5.
Only after confirmation fix the chronological TP fill conversion: consume the
stored target directly, quantize a genuinely improved raw opening once and
clamp to the target, matching the existing Rust owner. Preserve legacy behavior.

Under the owner's documented in-scope auto-approval, recommend four NEW native
witnesses (long scalar/session, short and opening-gap), expanding only this
lane's native count16to20before launch. Same financial/source/RSS/output/time/
retained/deadline caps; no Rust change/build. New permanent tests and complete
Numba/reference captures precede native; no previous account is repeated.
Keep the old740-node/16native intermediate evidence and scope its reuse by
actual tick/protection inputs; current compiled-owner proof must be renewed.
