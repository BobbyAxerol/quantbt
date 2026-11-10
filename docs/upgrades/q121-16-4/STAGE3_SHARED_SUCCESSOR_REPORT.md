# Shared-Account Successor Pilot Report

Date: 10 November 2026 UTC. Phase: **Q121-16.4 OPEN**, not16.5.
Status: **TWO_BASE_ACCOUNTS_AND_FULL_FACADE_PARITY_PASS / ADVERSE_SOURCE_CLOCK_BLOCKED**.
This is the result of the [owner-approved admission](STAGE3_SHARED_SUCCESSOR_ADMISSION.md),
not four-account or full-guide acceptance. No core/Rust, fee, risk, sizing,
request, market, execution clock or strategy recipe changed in this round.

## Planned Versus Actual

| Case | Native intent | Outcome |
|---|---:|---|
| Base/family | Fresh1; cumulative Stage3=6 | Complete financial output, accounting, behavior, packet and lifecycle PASS. |
| Base/generic | Fresh2; cumulative=7 | Same independent gates PASS; full canonical numeric/scalar/reason/policy parity with family. |
| Adverse/family | Fresh3; cumulative=8 | `InvalidInput("carry causal/source ordering")` before first callback; FAIL retained, no financial result/packet available to certify. |
| Adverse/generic | NOT_RUN | Stop-on-error; fourth allowance is not an automatic retry. |

Five historical intents/packets/failed receipts stay unchanged. Three fresh
intents do not mean three completed accounts: **two completed accounts** are
proved. The failed legacy wrapper's `physical_accounts=1` is a preallocated
attempt annotation, not proof that a native account was constructed. The stopped
cold receipt explicitly distinguishes attempted/completed counts.

## Exact Artifact And Preparation

Reuse the qualified pending-dust CPython3.12 native0.4.4/API0.4/ABI0.5 wheel:
`7b0fc622079364bc9523fb3801eb3fa1d1352c1343afa817bc4c363ac7c1f19c`.
Extension SHA-256:
`356c1e39e8194ec49468c9a63ec49dc6a99038766f522b032593a6f3736defc2`.
RECORD, exact members, unchanged qualified production core/Rust, build receipt,
native authority and actual loaded origin are checked. New transport/control
source has its own pins; no false equality with the earlier all-tool snapshot.
No build, installed-native fallback or site-packages modification occurs.

Current final pure suite: **716 PASS, zero failures/skips**. This includes
exact four-slot grant/old-ledger/duplicate/failed-prior debit negatives, native
artifact substitution/RECORD negatives, shared immutable live/deepcopy/pickle,
count/NAV/clock/mask/horizon negatives, source-order contradiction, effective
cancel identity/clock, exchange-versus-client receipt, and lossless cold transport.
The sidecar writer now rejects masked arrays before writing, rather than losing
their mask through `asarray`. No financial calculation changes.

History is not rewritten: tests01 has713PASS/1FAIL because the new bounded
lifecycle validator initially omitted input setup/opportunity event classes;
tests02 has714PASS after correction; tests03 has716PASS after stopped-source
diagnostics. All2,144 executions and the failed JUnit remain; these are716current
test IDs, not independent economic experiments. Boundary violations are zero.
The earlier pure preparation PASS did **not** certify the missing source-order
condition on adverse; this is an admission coverage gap, now explicit/tested.

Preflight independently audits the old two-fill shared packet, rewrites/reads
its complete packet losslessly and keeps **its original behavior FAIL**. Copied
history cannot regain write access. No cold replay creates missing BTC fills.

## Base Accounting And Actual Behavior

Both public facades return the following exact same outcome on one physical
account, net opening20,000USDT with existing0.5ETH and500USDT principal:

| Measure | Family | Generic |
|---|---:|---:|
| Original fills | 4 | 4 |
| ETH entry/exit | 5,251lots each =0.5251ETH | Same |
| BTC entry/exit | 42,490lots each =0.042490BTC | Same |
| Terminal NAV | 19,069.62900561USDT | Same |
| Fees | 2.96611245USDT | Same |
| Outstanding principal | 500USDT | Same |
| Accrued unpaid interest | 0.48230594USDT | Same |
| Terminal ETH/BTC | Original0.5ETH /0BTC | Same |
| Terminal reservations | Zero | Same |
| Financial observations reconciled | 413 | 413 |
| Maximum absolute NAV oracle error | 3.637978807091713e-12USDT | Same |

Independent Fraction/integer arithmetic checks every observed wallet/FX/NAV,
posting continuity, per-original-fill half-even fees, finite source liquidity,
cumulative fee-inclusive budgets, protected opening inventory and exact simple
interest/source identities, with unchanged1e-8NAV tolerance. Reservation checks
are structural, not a second independent margin-admission engine.

Tasks201/202/401/402 each really fill once. Both explicit cancel responses are
joined to their own parent/order/command at requested+1ms and received+1ms;
physical fills are joined to base-count transitions before client fill receipt.
All413history rows, canonical numeric buffers, scalar/product sidecars, policy
and reason outputs match across facades. Live-to-cold checks include array
dtype/shape/bits and immutable headers, not merely final NAV equality.

The old base had only ETH fills because BTC was rejected by the dust bug. The
new base exercises BTC correctly; the lower NAV is **not** a matched performance
regression or evidence of alpha profitability. Execution is real-price with
modeled liquidity/fees/risk, not an observed venue calibration.

## Adverse Blocker: Source Sequence, Not Accounting Retuning

The unchanged adverse request contains this single source2stream:

| Event ID / source sequence | Available relative to cancel request |
|---|---:|
| 40001 /40001, late ETH buy opportunity | +0.5ms |
| 30001 /30001, ETH exit opportunity | +3ms |

Sorting by declared source sequence requires event30001before40001, although
its available time is **2.5ms later**. An independent pure source-order check
finds the contradiction in the original sealed request. Native rejects its
initial causal admission at `carry/runtime.rs`, before the financial account
constructor and before any strategy callback (`callback_calls=0`). No NAV/fill/
debt result exists for this failed attempt; no zero replacement is manufactured.

The builder used the event ID as source sequence. Identity is not necessarily
chronological order. The earlier pure request tests missed this whole-stream
condition. This evidence identifies an input/admission defect; it does not
justify weakening the causal scheduler, changing market times or altering Rust.

Current grant requires exact old request bytes, so this round **does not repair
or rerun adverse**. [Proposed narrow successor](STAGE3_SHARED_CLOCK_PROPOSAL.md)
needs separate approval. Adverse also intentionally has insufficient spendable
cash for both2000budgets: a legitimate BTC cash rejection must not be replaced
with invented fills to force a behavior PASS.

## Evidence, Cost And Cleanup

Ignored local lane: `.maturin/q121-16-4/attempt-001/stage3-shared-successor/`.
`commands/tests-01..03`, `preflight-01`, `restore-01`, both base commands,
`portfolio-adverse-family`, and `stopped-readback-01` retain exact source/grant/
artifact/log/JUnit identities. Individual packets precede text rendering.
`scope-stop.json` and the cold receipt certify only two completed base accounts,
one full facade comparison, the retained adverse failure and one NOT_RUN case.
A command-level passing stopped readback is **not** four-pilot acceptance.

Guarded work through cold readback:111.785909s, plus30s conservative external
read/docs/metadata charge=141.785909s of1200s. This includes the failed test and
native attempt, not only successful execution. Historical Stage3/native grant
charges remain separate/additive, not reset. Observed peak owned RSS253,407,232B,
scratch48,177,152B; these are bounded operational readings, not a speedup study.
[Host cleanup](../../maintenance/Q121_16_4_SHARED_SUCCESSOR_CLEANUP.md) PASS:
157PIDs,8,321protectedfiles,0busy/mismatch;onlythetwo registered pytest/import
roots removed. Observed free bytes +68,739,072 (not solely attributed to scratch
size), scratch0, retained112,521,216B below128MiB. All source/data/artifacts/
envs and failed evidence remain. Cleanup8.930519s brings charged aggregate to
**150.716428/1200s**; final small metadata remains within the prepaid30s external
charge. Native staging is absent and cannot be reused without exact restoration.

Limits remain: adverse behavior/parity unqualified; short shared pilot is not
long-regime/activity evidence; basis/carry activity remains insufficient and
option/receipt/through-expiry data/lifecycle blockers remain. No16.5, new data,
optimizer, CI, push, merge or release has been activated.
