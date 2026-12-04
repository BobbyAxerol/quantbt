# Numeric Reactive Owner: Audit And Scalar Lifetimes

Prospective18November2026UTC under [completion authority](COMPLETION_EXECUTION_CONTRACT.md),
baseline0397d1e, existing[16.7](../../../upgrade/implement.md#q121-16-7).
Read detailed guide[03](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-03),
[09](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-09),
[15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15),
[42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-42),
ownership/strategy/WFO ADRs and cleanup runbook. Prior turn PROGRESS: static public
capture qualified, request-refcounts missing and other owners still required.
Bounded fixture read/delegation precedes this document; charge it to planning
allowance. No tests/native imports/accounts/builds or financial source changes
have occurred in this tranche. Historical receipts and every open target remain.

## Exact Scope And Economics

Qualify the existing `RustReactiveNumericCoRuntime` R1 owner in two separately
constructed retention modes: full audit and scalar. This is not the pure-Python
session, Rust callback adapter or process worker; their obligations remain.
Reuse exact12f85765native wheel/ELF2d2fe5ef, no source/account/default/Rust change
or rebuild. Only test-owned interception records the original consumed payload
before adaptation; it never substitutes an execution method, result or score.

Fixed128UTC hourly constant100OHLC/volume1000,ETH,capital1000,leverage5,MM.005,
multiplier1,fee1/128,no funding/slippage/flows,next-open V3. `normal`: BUY1 after
bar0, SELL1 reduce-only afterbar3; final998.4375/twofills. `churn`: alternate
BUY1/SELL1 reduce-only after evenbars0..126;64fills,final950. Independent Decimal
paths/fills and complete input seals precede runtime. No strategy optimization,
private alpha or claim of real-market edge/fill calibration.

Each retention mode runs:
1. Pure/negative/source gates and architecture; exact RECORD staging and origin/
   handshake. Startup may construct two dormant native owners, but0executions.
2. Three fresh pilot accounts: normal off/on plus churn on. Save original raw
   native output/work/diagnostics and complete returned Python object before
   assertions. Public binary capture uses trusted local pickle/gzip only; no
   external or public pickle decoder. Native packets use the lossless numeric
   codec. Do not call a partial failed account a complete terminal result.
3. Measured time/storage forecast then144invocations on one persistent Core.
   Explicit reset before each independent invocation; faults reset immediately.
   This is not an account continuation or a claim of implicit automatic reset.
   Odd cycles normal, even cycles churn, except16/64callback-error and32/96cancel.
   Callback error atbar2 stages reduce-only exit then raises the exact supplied
   exception: that staged row must be discarded, not counted submitted. Cancel
   atbar2 calls the actual session token, no staged exit; stop at a safe boundary.
   Both preserve committed prefix/equity999.21875/position1 and observed work;
   native observations, not predictions, establish the precise frontier.
4. Explicit reset after faults, clear cancellation and keep old/new token
   generation semantics observable. Release scratch capacity at128. Every next
   scheduled normal/churn invocation is recovery, not retry of the failed account.
5. Keep an escaped normal/churn result and work alive through reuse/reset/release.
   There is no numeric close API: drop the test-owned runner normally, GC and
   check reclamation; then one separate fresh normal account after release.

At most148financial invocations/mode,296total;288normal returned results and
eight intentional native callback/cancellation failures. No automatic retries.
Caller binding hashes remain caller-declared, not certified whole-WFO lineage.
Source predictions per mode:147captured starts,4,568commands/fills,18,316committed
steps;one offaccount's work unknown. Scalar observations expected18,316; audit
metric observations unavailable. Never turn unavailable scored bars into zeros.

Only seven native timing keys and the physical-work sidecar are excluded from
fresh deterministic native equality, as explicitly sealed by the fixture policy.
Everything else, including finance, arrays/dtypes/bits, command/callback/retention
fields, is retained and compared. Validate original work separately. Keep full
public outputs, even when only native canonical fields are the cross-run oracle.

## Resources, Failure And Exit

Lane `.maturin/q121-16-7/attempt-001/numeric-public-lifetime-01`;hard stop10:00UTC.
One runtime/numeric worker serially,sourceRSS512MiB/runtime2GiB,RAMavailable512MiB,
inodes10000. Source<=600commandseconds,total<=1800plus180planning/closeoutbooking;
source<=120s/command,runtime<=600s/command/120s peraccount. No performance claim.
Each main forecast uses2xworst measured pilot cost plus120sheadroom.
Retained64MiB/scratch16MiB,disk>=5GiBplus whole80MiBforecast. Measured guards,
not a universal source-static exception bound; overflow is retained, never cut.
Native256arrays/256KiBheader/4MiB;financialJSON256KiB/public2MiB; complete public
trusted-local binary<=2MiB/account. Compression must read back byte-identically.

Sample0/1/4/8/16/32/64/96/128/144/released: current/peak process-treeRSS,FD/thread/
child counts,prepared-market/Core Python refcounts,weak strategy liveness and
native arena/cache/buffer diagnostics. Record reference counts from actual live
owners, not null placeholders. GC percycle,no allocator trim. Cycle64+RSSrange
<=max8MiB/5%RSS64,positive slope<=64KiB/cycle;refcounts stable in that region,
no test-owned strategy afterGC,postreleaseFD/thread/children not above baseline.
Reset counters are generation-local,not subtracted to create work counts.

New failure: preserve raw output/error/debit, stop and diagnose cold; a narrow
in-scope successor is documented before unused work, never financial retry.
HostPID/cwd/FD/maps checks and exact inactive scratch cleanup with protected
source/artifact/evidence readback before exit. No completed study replay,network,
build,CI/release or phase transition. These two lifetimes do not close allRC05/12,
fullWFO,scoring,strictperformance,clonepolicy or final16.8 qualification.
