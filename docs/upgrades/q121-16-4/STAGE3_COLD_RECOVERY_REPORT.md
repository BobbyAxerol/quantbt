# Stage 3 Cold Recovery And Native Checkpoint

Date: 10 November 2026, Asia/Saigon. Remains **Q121-16.4**.
Disposition: **CALENDAR_COLD_ACCOUNTING_AND_PARITY_PASS / SHARED_BEHAVIOR_STOP**.

Follow-up: [independent pending-dust diagnosis and proposed repair](STAGE3_PENDING_DUST_DESIGN.md)
is complete in its design-only scope. No production fix/build or fresh pilot
has been authorized by that investigation; the behavior blocker below remains.

The approved Mapping defect is closed. The original calendar packet reconciles
without rerunning its account, and the three unspent calendar cases pass.
The first shared-account case reconciles financially but fails the registered
behavior gate. The queue stopped: **five cumulative sessions, three NOT_RUN**.
This is not whole-Stage-3 or whole-Q121-16.4 acceptance.

## Authority And Unchanged Economics

The [owner-approved recovery](STAGE3_COLD_RECOVERY.md) and
[machine custody](stage3_native_recovery.json) bind the original
[admission](STAGE3_NATIVE_ADMISSION.md), the failed parent/child, first intent,
packet, sidecar and content blobs: **23 protected files**. Original FAIL receipts
are not relabeled. The old [checkpoint](STAGE3_NATIVE_REPORT.md) remains historical.

Only the calendar cold row helper changes from `dict` to the read-only
`collections.abc.Mapping` interface. Tests and the source-pinned recovery guard
are additive; no writable conversion, monetary tolerance relaxation or native
account mutation is introduced. Four complete request/spec/policy seals,
core/Rust, market inputs, fee/risk/clock recipes and native artifacts are unchanged.
Wheel SHA-256 remains
`0554d6dedfcd4238155fb5ffe5103e792b3b9c816947b08561bf95ed4bbc244c`.

## Tests And Execution Ledger

Evidence root: `.maturin/q121-16-4/attempt-001/stage3-native/`.
Current source-pin manifest SHA-256:
`e3b38f6451435e94ea337c5170ebac1df24e35fbbf512e54a28002b755412a3c`.

| Step | Result | Scope |
|---|---|---|
| `commands/tests-03` | **591 passed**, zero errors/skips | Full affected pure roster, including immutable history and cold recovery guards. |
| `commands/preflight-02` | PASS | Four original full seals, source/artifact custody and unchanged output forecast. |
| `commands/restore-02` | PASS | Restore the exact existing wheel, not a build or site-packages replacement. |
| `commands/reconcile-first-01` | PASS_SAVED_STAGE3_PACKET_RECONCILED_NO_RERUN | Original calendar/base/family packet: full accounting, behavior, received-policy and actual-command gates; zero native imports/sessions. |
| `commands/calendar-base-generic` | PASS | One fresh account; not a retry of the first family account. |
| `commands/calendar-adverse-family` | PASS | One fresh account; partials and residuals preserved. |
| `commands/calendar-adverse-generic` | PASS | One fresh account; same request and economics. |
| `commands/shared-base-family` | **FAIL_RETAINED** | Accounting, policy and command checks pass, but the two-policy behavior gate fails. Immediate stop. |
| `readback-diagnosis-03` | Calendar parity PASS / shared behavior FAIL retained | Cold audit of the five saved accounts, zero new sessions/imports. |
| `cleanup-02` | Operational PASS | Exact inactive scratch removal, not a waiver of the shared behavior failure. |

591 is the current distinct suite, not a sum of previous runs. It includes
live/deepcopy/pickle immutable histories, native-shaped adaptation, exact
read-packet-to-full-calendar-oracle integration on the original saved output,
writeability/hash preservation, and negative count/NAV/clock/mask/issues cases.
The integration test requires its original artifact; it never silently skips.
Recovery tests reject custody/source/checksum tampering, another failed case,
new session debits and attempts to rerun the first account. A separate PASS
receipt references the failed account rather than rewriting its historical FAIL.

## Calendar Results And Limits

Each row below represents two independently executed accounts, family and
generic, with **exact full numeric/product/received-policy/reason parity**.
The first family account is the original saved account, not a new execution.

| Scenario | Fills/run | NAV observations/run | Valid / invalid | Final NAV, USDC | Native fees, USDC | Remaining near / far |
|---|---:|---:|---:|---:|---:|---|
| Base | 4 | 58 | 57 / 1 | 19,987.10416040 | 3.31983960 | 0 / 0 ETH |
| Adverse | 3 | 55 | 54 / 1 | 20,096.73168110 | 1.21281890 | +0.599 / -0.199 ETH |

All **226 calendar observations** are checked against original fills/fees,
exact-count cash and realized PnL, weighted basis, marks/clocks, product metadata,
position postings, reservation continuity and NAV validity. Maximum NAV absolute
error is **3.637978807091713e-12**, below unchanged `1e-8`; money/quantity counts
are exact. Invalid snapshots retain the explicit stale far-mark reason and mask;
they are neither removed nor filled with zero/stale NAV.

Base realized near/far PnL is +133.665 / -143.241 USDC, before total fees.
Adverse retains partial hedge/unwind exposure; its +0.400 ETH net residual is
not a completed neutral spread. Its higher terminal NAV is not proof of an
arbitrage edge. Only two dated definitions and **pre-expiry** behavior are used;
there is no fixing/payment/through-expiry or three-quarterly-cycle certificate.

Received-state policy replay checks the saved actual decisions, separately
from native accounting. The base account has 12 callbacks, four retained
actionable contexts, three callback commands and one native-package command.
This does not reconstruct a venue order book or certify observed liquidity.

## Shared Account: Accounting Pass, Behavior Failure

The unchanged shared/base request uses one physical ETH/BTC/USDT account:
opening net NAV 20,000, 0.5 ETH inventory and 500 USDT existing principal;
two fee-inclusive 2,000-USDT GTC entry budgets, fixed ETH-before-BTC priority,
finite depth, then explicit cancel/exit. No new credit or summed sleeve equity.

The saved account passes **407 observations** of independent fill/fee/FX/loan
and NAV arithmetic, with maximum error `3.637978807091713e-12`. Policy and all
five submitted callback commands reconcile. Its result is:

| Field | Saved and independently reconciled value |
|---|---:|
| Actual fills | **2**, ETH entry and ETH exit; no BTC fill |
| Terminal NAV | 19,300.36594121 USDT |
| Terminal available quote | 18,232.45824715 USDT |
| Terminal opening ETH inventory | 0.5 ETH |
| Remaining principal | 500 USDT |
| Accrued/payable simple interest | 0.48230594 USDT |
| Native reported USDT fees | 1.45847785 USDT |

NAV includes the opening ETH holding's market movement and the retained loan;
it is not a standalone two-policy trading return. The failure is **not** a
positive-PnL requirement or an accounting mismatch. The registered base behavior
requires at least four entry/exit fills; only one policy actually traded.

### Trace And Source Diagnosis

Both entry orders are initially accepted. ETH task 201 then fills 5,251 lots,
using 199,987,108,158 of its 200,000,000,000 quote-budget counts. The remaining
12,891,842 counts are **0.12891842 USDT**. BTC task 202 receives no fill and is
rejected with:

```text
pending order risk completion is untradable dust
```

The later BTC cancel reports `ORDER_NOT_WORKING`. ETH's residual working budget
is canceled at the scheduled cancel time, and its filled 5,251 lots exit.
No BTC holding, fee or invented fill is introduced to make activity look adequate.

The existing native
[pending-order risk envelope](../../../rust/crates/quantbt-engine/src/account/carry/orders/risk.rs)
excludes the current candidate, sizes other working commitments at their reserve
price, and rejects if a completion has zero executable lots. The trace and this
source path identify a **pending-budget-dust interaction with the second policy**.
Whether to change completion semantics or treat the shape as unsupported needs
its own narrow contract review and independent reproducer. No Rust/accounting
correction, order auto-cancel, policy reorder or tolerance change was authorized
or performed here. Simply reducing the fill-count gate would not qualify shared
two-policy behavior.

The three unspent cases are shared/base/generic and shared/adverse through each
facade. They remain **NOT_RUN**. The four-case calendar cold parity is a separate
partial certificate, not a fabricated eight-case readback PASS.

## Resource, Cleanup And Exit

[Host cleanup](../../maintenance/Q121_16_4_STAGE3_NATIVE_CLEANUP.md) checks 157
host PIDs and 8,084 protected files, zero busy/hash mismatches. Only registered
inactive test fixtures/exact-wheel extraction are removed. Observed free space
increases **26,468,352 bytes**; scratch is zero; retained at cleanup is
**98,050,048 bytes**, below 128 MiB. No environment/service is removed or stopped.
Peak guarded RSS is **248,197,120 bytes**, below 2 GiB.

Cumulative charged work is **141.224017 / 1,200 seconds through cleanup-02**,
including all old failures/costs and the new five-second admission charge.
Final metadata is additive. Total sessions are **five**, not reset to four for
the new source. No optimizer, build, HTTP, push, CI, release or phase transition.

**Closed in scope:** immutable Mapping defect and its regression; original
calendar cold recovery; four calendar accounts and two facade comparisons.
**Open:** shared two-policy behavior blocker and three unrun cases. All broader
Q121-16.4 source/lifecycle/activity limitations remain. Further risk-envelope
investigation/fix and any fresh financial qualification need separate approval;
the approved cold-only recovery does not grant a native rebuild, a retry or an
extra session. Q121-16.5 has not started.
