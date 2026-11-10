# Shared Pending-Cancel Recovery And Generic Parity

Date: 10 November 2026 UTC. Phase: **Q121-16.4 OPEN**, not16.5.
Status: **PASS_LOCAL_SHARED_CLOCK_RECOVERY_AND_GENERIC_PARITY**.
This closes the approved narrow shared-account gap, not all-guide acceptance,
observed venue calibration, strategy efficacy, installed-public or release proof.

## Scope And Immutable History

The owner accepted the [cold-recovery admission](STAGE3_SHARED_CLOCK_RECOVERY_ADMISSION.md).
No production `src/` or Rust change, build, request/price/clock/fee/risk change,
optimizer, network, service action, CI, push or publication occurs. The only new
account execution in this round is the previously unrun adverse/generic. The
two base accounts and adverse/family are read from their exact saved packets.
Historical eight plus the earlier family plus one generic is **10 intents**;
there is no financial retry or ledger reset.

The original family child and parent remain **FAIL_RETAINED**. Raw packet,
callback, metadata, report IDs, fees and all three fill facts are untouched. A
separate current-source cold successor certifies the account, rather than
changing a failed receipt to PASS. The earlier diagnostic scope-stop stays
byte-identical and grants no continuation by itself.

## What The Cold Oracle Now Proves

Ordinary place-command checks stay strict. A fill reporting latest command301
must join actual submitted original order51456/task201/revision1/account0/ETH
buy and its exact cancel, including action, parent, masks and requested clock.
Execution and native availability must be strictly after request and before
cancel-effective; client receipt follows the unchanged feedback latency. Missing
or duplicate provenance, foreign order/side/revision, masked facts, amend-as-
cancel, future/effective/retroactive cancel and changed amounts are rejected.

The actual late fill is **1 lot =0.0001ETH**, at request+0.5ms, before the
registered +1ms cancel effect; it is received1ms after fill, not backdated into
client knowledge. Latest command provenance is not a claim that cancel caused
the fill. Exchange opportunity/source and physical/client clocks retain their
separate joins. Cancel responses are filtered by response kind: ETH command301
is Canceled; BTC command302 is Rejected after the intentionally cash-limited
BTC place rejection. Neither response is mistaken for the late fill.

Every snapshot and terminal wallet is reconciled independently with exact
currency/lot arithmetic, original posting chains, per-fill fee rounding,
Actual/365 debt accrual, explicit FX, locked cash and reservation continuity.
Received contexts are replayed only for intent verification, not to create
financial fills. No monetary tolerance is widened.

## Results

| Witness | Base family/generic, reused | Adverse family, recovered / generic, new |
|---|---:|---:|
| Independent snapshots per account |413|406|
| Actual fills per account |4|3|
| Terminal NAV, USDT |19,069.62900561|19,565.40392921|
| Trading fees, USDT |2.96611245|0.36493985|
| Surviving principal, USDT |500|500|
| Surviving interest, USDT |0.48230594|0.48230594|
| Maximum NAV absolute error, USDT |3.637978807091713e-12|3.637978807091713e-12|
| Full family/generic comparison |PASS|PASS|

The four saved accounts cover **1,638 independently checked snapshots**, with
two full facade comparisons. Adverse buys1,313ETH lots then1late lot, and sells
1,314lots at the registered exit: acquired residual0. The original0.5ETH remains
protected; BTC has0fills after legitimate native-currency rejection. Terminal
reserved balances are zero. Adverse also retains15,000USDTlocked cash, surviving
debt and the original inventory; this is not an entirely flat/debt-free account.
NAV includes that inventory's MTM, so it is not standalone strategy profit.

Full comparison includes financial/history buffers, scalar and extra fields,
received policy, reported text/reason codes and immutable transport. Monetary
agreement and policy/lifecycle behavior are separate gates; positive PnL is not
required. This remains a short real-price/modeled-execution fixture, not an
independent matching, queue, margin-admission or venue-calibration proof.

## Source, Artifact And Tests

Final source pin manifest SHA-256:
`76feffc1312296a6b383a36c4a3d123d56749412850f9cca3b6ff9c61d78a851`.
The same native0.4.4 CPython3.12 wheel is restored, not rebuilt:
`7b0fc622079364bc9523fb3801eb3fa1d1352c1343afa817bc4c363ac7c1f19c`.
Exact core/Rust source, wheel/RECORD, extension/member and loaded-origin checks
pass; this is source-core plus staged-native local proof, not remote/PyPI proof.

Final regression: **819 current-source pure tests PASS**, zero failures/skips.
It covers the saved full packet, handwritten financial goldens, mask/clock/
foreign-command negatives, corrupted lots/fees/postings, immutable copy/pickle,
source-bound recovery authority, counters and spent-cleanup custody. Native
execution/import is denied during pure tests and cold readback.

All preparation history is retained: tests05 has809PASS/1FAIL because a malformed
packet missing command columns raised AttributeError; explicit provenance
validation fixes that and adds a regression. Tests06 has811PASS. The first cold
command fails before account audit because child owner binding was missing;
the wiring regression and versioned cold-only successor preserve its FAIL.
Tests07 has816PASS and cold02PASS. Static review then identifies that deleting
cleanup receipts could refund budget; v3 pins all three already-spent cleanup
receipts and the previous cold parent. Missing/changed debit evidence now fails
closed before generic; final tests08 has819PASS and cold03PASS. None of these
preparation corrections consumes or retries a financial session.

## Evidence And Resources

Lane: `.maturin/q121-16-4/attempt-001/stage3-shared-clock/`.
Final command chain: tests08 -> preflight04 -> restore04 -> reconcile-cancel03
-> portfolio-adverse-generic -> final-readback01, with exact hyphenated command
folders and create-only parent/child receipts. The failed original packets,
old authorities, old cold failure and earlier source-bound PASS receipts remain.

Through final readback, charged total is **390.192784861/600seconds**, including
the prior149.664239430seconds, a new conservative30-second external charge,
all preparation failures and intervening cleanup. Prior grant costs remain
separate/additive. The sandbox cleanup refusal made no deletion; the verified
host cleanup follows, and the refusal overhead fits the external charge.
Peak owned RSS in this round is255,365,120bytes, below2GiB; scratch peaks at
36,331,520bytes before intermediate cleanup, below64MiB. These are operational
readings, not speedup benchmarks. Final host cleanup and protected custody are
reported in the [cleanup receipt](../../maintenance/Q121_16_4_SHARED_CLOCK_RECOVERY_CLEANUP.md).

## Remaining Decision

The shared source-clock/provenance/accounting/parity gap is closed locally.
Other phase limitations remain: short family pilots do not replace required
long activity or dated lifecycle support; pre-expiry is not through-expiry
settlement, and missing mandatory observed/issuer facts remain blocked. Owner
review of those dispositions precedes any whole16.4closure or16.5admission.
No new phase, data collection, optimizer, CI or release is activated here.

## Terminal Cleanup

Host cleanup04PASS checks157PIDs/8,557protectedfiles with0busy/mismatch. Only
the two registered roots are removed; scratch0,stagingabsent and retained
122,232,832bytes below128MiB. Lossless hardlink dedup keeps every source-pin
path/hash and reclaims3,932,160allocatedbytes. Cleanup's observed free-space
increase is28,401,664bytes, reported separately rather than double-counted.
All failures/artifacts/data/packets/logs/JUnit/environments remain. Terminal
charged total is**399.770056407/600seconds**, including1.627804154seconds of
dedup in addition to the cleanup guard aggregate398.142252253seconds. Only
report/plan/runbook summaries are intentionally updated after cleanup; final
source/packet/artifact and protected-hash reconciliation is mandatory.
