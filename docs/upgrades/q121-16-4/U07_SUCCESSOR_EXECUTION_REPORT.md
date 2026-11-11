# U07 Successor: One Native Account And Four Saved-Packet Audits

11 November 2026, UTC. **U07_SUCCESSOR_NATIVE_AND_FOUR_PACKET_COLD_PASS /
Q121-16.4_OPEN / NOT_FULL_GUIDE_PASS**.
[Owner-approved admission](U07_SUCCESSOR_EXECUTION_ADMISSION.md),
[machine result](u07_successor_execution_result.json),
[input successor qualification](U07_FEE_BASELINE_SUCCESSOR_REPORT.md),
[previous failed native input](U04_U07_COMMITTED_RECOVERY_REPORT.md),
[host cleanup](../../maintenance/Q121_16_4_U07_SUCCESSOR_EXECUTION_CLEANUP.md).
The admission links the authoritative Q121-07/08 guide and unchanged contracts.

## Scope And Source Boundary

Implement a distinct, singleton execution context; qualify its pure gates;
restore the exact existing wheel; perform one zero-account handshake; only
after PASS execute one new `U07-main-cancel-remainder` successor account.
Cold-audit that result and the three saved U04/U05/U06 packets. All authorized
steps completed. This is neither a rerun of the failed original U07 request nor
a waiver of its failure: the separately approved successor supplies its initial
fee schedule. The original request, partial packet and FAIL remain immutable.

Only three preexisting research harness files changed: explicit owner/child
hooks in `pilot164/successor_run.py`, saved-case/index hooks in
`pilot164/worker.py`, and a terminal budget hook in `pilot164/cleanup.py`.
Add focused `u07.py`, `u07_guards.py`, `u07_run.py`, tests and admission.
Public endpoint API, Rust/core, financial/order/history oracles, input builders,
accounting, margin predicate, expected values and tolerances did not change.
No build, optimizer, HTTP, CI, push, release or U04-U06 account execution.

The new owner requires its own context plus inherited FD/PID/inode/phase;
legacy compatibility imports do not confer financial authority. Guards require
current-entry child and parent PASS receipts, bind packet and intent identities,
reject stale/wrong gates and spent/uncertain slots, and enforce one-account,
time, RAM, scratch, retained-output and original-intent custody limits.

Two static-review findings were fixed before source freeze: bind the successor
packet to its actual intent and include cleanup in the additional 600-second
cap. Focused regressions cover both. Read-only recheck found no remaining
findings in its inspected scope; this is not an independent execution proof.
Execution then pinned 1,267 source files and 3,312 historical files. No pinned
source was changed while the commands ran; reviewers are closed.

## Exact Identity

Core source 1.2.1 / native 0.4.4, API 0.4 / ABI 0.5, CPython 3.12 / Linux.
This is source-core plus staged-native qualification, not an installed-core,
remote platform matrix, public-index consumer or release certificate.

| Identity | SHA-256 |
|---|---|
| Execution entry | `a03f779fe926bbd23b2b50ce3ba28c7153e91d789c20058f8bd26908917ef492` |
| Successor manifest | `bea380c999654c808638e668cd3da0f85a9f33029f4900858e92bbbcb3b3ec39` |
| Successor request | `7bc2983007d200d7677c4b4904fc4ece830cff879fb9cbb3023aa68104158db3` |
| Unchanged expected values | `580bbe10d80cf3adf69ef8708b0e2b8bf17bae7275054d6cdbf6551106c38b9c` |
| Retained wheel | `b9615a853a8345dc1ce0794e1a940658942fb6af46303a00e01782198b19ae0b` |
| Loaded extension | `196a2ebe2f9a4919bc8f2dbf5c6797c71435971c4142dca8efbc211e95d62626` |
| Build receipt | `5fa16fe36071b49dcabd714aa3275ba361433d8dcfc93849421fb77239fa85b4` |
| 303 unchanged Rust inputs manifest | `0491f258e38afee2647ee4d7ddb20ba37547f9edc2e712fc4d6ec711847cfd9b` |

## Gates And Actual Execution

Evidence root: `.maturin/q121-16-4/attempt-001/u07-fee-baseline-native-01/`.
Five monitored commands ran once, in order, on the same frozen entry.

| Command | Result |
|---|---|
| `pure-01` | 317 PASS; 0 failure/error/skip; no native import/account; boundary PASS |
| `restore-01` | Exact wheel, build seal, RECORD and source checks PASS; fresh staging |
| `probe-01` | One zero-account loaded-origin/API/ABI/seven-capability handshake PASS |
| `case-01` | Exactly one public native account COMPLETE; full packet saved before unchanged cold oracle PASS |
| `cold-01` | Four saved-packet independent audits PASS; no native import/account; boundary PASS |

The pure roster is 177 shared packet/oracle/request controls, 16 committed-
dispatch controls, 66 input-successor controls and 58 new one-case controls.
The 47 historical spent four-case grant tests were not rerun as if they proved
the new authority; their historical receipts remain. Counts are not added to
old suites as independent coverage. Parent and child receipts independently
record PASS with the same entry and child-receipt hashes. No retry occurred.

Execution uses the existing public orders endpoint:

```python
QuantBTEndpoint.event_driven(
    input_mode="orders", backend="rust", profile="audit",
    accounting_backend="native_currency_v1",
).simulate(financial_request=envelope)
```

A durable intent precedes the call. Original financial intent total is now
**63 = 62 historical + 1 successor**. No U04/U05/U06 account was rerun.

## Actual U07 Accounting And Order Lifecycle

Currency quantum is 0.01. The unchanged oracle checks committed dispatch,
journal, fee, reservation, position, NAV, risk and history, not only terminal NAV.

| Actual terminal quantity | Observed value |
|---|---|
| Available balance | 2,400 counts; reserved/debt/other balance fields zero |
| Position | Long 1 lot; basis 100 |
| Paid fee | 100 counts = 1 currency unit |
| NAV | 24 |
| Initial / maintenance margin | 12 / 5 |
| Initial / maintenance shortfall | 0 / 0 |
| Risk status | `SolventAndLiquid` |
| Independently checked history | 34 snapshots, 9 posting rows |

| Clock | Committed lifecycle |
|---|---|
| 1 | W BUY 2 accepted at revision 1; 200 fee-reserve counts |
| 2 | Real competing X command rejected by unchanged initial-risk predicate |
| 3 | TOTAL-3 amend rejected; W stays revision 1 / total 2 |
| 5 | Actual partial fill of 1 lot at 100 ticks, fee 100 counts; 100 reserve counts remain |
| 6 | Fee/risk revision becomes active; the revision alone creates no cash expense |
| 7 | Unfilled remainder canceled before another fill; reserve released |
| 8 | Closing solvent state with long 1 retained |

The filled report retains raw `command_id=10001` (the last rejected amend)
and `revision_id=1`, belonging to order 10000. No raw provenance is rewritten.
Prospective rejected-completion NAV **22**, IM **24**, deficit **2** is a
counterfactual preflight calculation, not actual terminal risk. In particular,
the expected `im_deficit="2"` must not be reported as observed terminal debt
or margin breach. Actual final shortfalls are zero.

Native simulate took 0.020287 seconds; full compressed packet blobs occupy
13,149 bytes. These are scoped work measurements, not a matched benchmark,
alpha economics, throughput target or speedup claim.

## Four Saved-Account Cold Synthesis

| Packet | NAV | Snapshots / posting rows checked | Actual risk disposition |
|---|---|---|---|
| U04 cash-20, original saved packet | 20 | 12 / 1 | `SolventAndLiquid` |
| U05 partial-one-lot, original saved packet | 19/4 = 4.75 | 24 / 7 | `MarginBreach`; residual reserve/debt remain |
| U06 quota/grace/daily, original saved packet | 246/5 = 49.2 | 0 / 1 | Risk/history unrequested; null/absent, not zero-risk proof |
| U07 new successor | 24 | 34 / 9 | `SolventAndLiquid` |

Each packet keeps its original input/source/entry/store bindings. No accounts
are combined into one portfolio, and no old account is rerun. Original U04
history-oracle FAIL and original U07 fee-input failure remain historical; new
cold certificates do not rewrite them. Old U07 stays INCOMPLETE / NAV null.

After all five guarded commands and cleanup PASS, a read-only metadata display
called `vars()` on a mapping and raised `TypeError`. Its separate
`FAIL_RETAINED_METADATA_DISPLAY_ONLY` receipt remains. Corrected cold readback
uses the actual mapping schema, confirms terminal values and has zero native
imports/accounts; it did not retry finance, alter source or replace a receipt.

## Resources, Cleanup And Limits

Prior charged work 219.417685 seconds plus entry 2.455586, five monitored
commands 34.729601, cleanup 3.948057 and explicit metadata allowance 30 totals
**290.550928 / 1,200 seconds**, additional **71.133243 / 600 seconds**.
This ledger is not conversation wall time or a performance benchmark.
Largest monitored process-tree RSS is 220,733,440 bytes. Cleanup reclaimed only
the registered inactive scratch; observed free-space increase 9,506,816 bytes,
with 13,002,276,864 bytes free afterward. Retained lane after metadata readback
is 405,504 bytes and whole phase 121,278,464 bytes, within 2 MiB / 128 MiB.
Host checks covered 159 PIDs, no busy owner or protected hash mismatch.
Artifacts, all old/new receipts, packet blobs, logs/JUnit, data and environments
remain; staging is removed and cannot be reused.

This closes the authorized **one successor witness plus four-packet cold audit**.
It does not certify the other 12 U07 variants natively or admit the other 29
original cases. D01/D02, remaining U01-U11 coverage and phase disposition still
need review. The raw risk result retains `execution_integration_pending=True`,
`method="Gross"`, profile revision 2 and planner `NotRequested`; no liquidation
planner or exchange-calibrated risk behavior is inferred. The frozen oracle's
relative-ID/committed-dispatch projection is not a general unexposed cause-DAG
certificate. No claim of full-guide PASS or Q121-16.5 activation follows.

Recommended next approval: reconcile remaining U01-U11/D01-D02 obligations and
phase disposition against existing witnesses, without new finance. Present
only genuinely missing tests and scope decisions for separate approval.
