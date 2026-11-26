# Native working-stop authority qualification

26 November 2026 UTC. [Admission](NAUTILUS_TRIGGER_AUTHORITY_ADMISSION.md),
[hypothesis/oracle correction](NAUTILUS_TRIGGER_AUTHORITY_CORRECTION.md),
[machine result](nautilus_trigger_authority_result.json). Local qualification
requires `nautilus-trigger-authority-11/closure/final-validation.json` and
`exit-custody.json`; no CI/release/promotion is authorized or performed.

The original policy-change defect hypothesis was **not reproduced**: two real
long accounts passed the literal financial oracle. Repricing already performs
native cancel/replace, updating the submitted command too. The test harness
then wrongly demanded ACK_UPDATED; both original FAILs and complete returns
remain. Their oracle was corrected cold, with no successful-account replay.
Do not describe these results as a discovered historical matching bug.

The controller now takes stop activation from the actual native working order
trigger, validates it and records both working and submitted triggers. This
hardens the authority boundary against acknowledged native trigger changes.
Ten focused pure controls cover long/short tighten/loosen, invalid native state,
partial-fill activation and unchanged default guards. The original deliberately
changed-native-state test run retained nine expected failures and one pass.

Six actual Nautilus1.230.0 accounts, twelve actual fills, all closed, reconcile
literal quantities/prices/fees, native wallet/NAV, inventory, trigger activation,
native cancellation/child lineage, independent accounting and actual closed
episodes. The two original successful accounts are reused; only four further
accounts ran. Empty crossing has zero current supply; a triggered mandatory
market intent executes at later observed supply, including a recovered price.

| Original account | Actual exit | Net PnL | Terminal NAV |
|---|---:|---:|---:|
| Source long loosen,1000 entry |900|−10.0342|9989.9658|
| Source long tighten,1000 entry |1000|−0.036|9999.964|
| Source short loosen,1000 entry |1100|−10.0378|9989.9622|
| Source short tighten,1000 entry |1000|−0.036|9999.964|
| Wheel long loosen,2000 entry |1800|−20.0684|9979.9316|
| Sdist-wheel short tighten,2000 entry |2000|−0.072|9999.928|

Each episode has actual entry/exit fills and once-only fees. No equity-derived
win population is used. A source/wheel/sdist-wheel frozen suite passes2025
unique pure IDs per target, not6075independent financial controls. Each current
installed target cold-reads403prior original packet paths plus six new returns:
409distinct originals, preserving old failed prefixes and original dispositions.
No compiled Numba kernel, native04 rebuild or successful financial replay.

Current705-member core wheel and sdist-derived wheel SHA256
`1f19c09c636a8504586882a66caeaf8e3ed02d800925eb88cd02b86f4aae00f5`;
sdist `3c68df066ea5367bac95171bb62d821e6a35af5f56e6e97095c2613a0a93ac87`.
Native04wheel9e29b7ef/ELF24494e1c unchanged.704core members are identical;
only the optional Nautilus controller changes. Python V4/V5 static linear
perpetual certification and frozen legacy reproduction retain their boundaries.

The runtime lock rejected one early architecture launch before any child ran;
its FAIL remains and the unexecuted gate passed after the pure worker exited.
The inherited runtime counter observes `public/` only, so its first two gate
counts miss `pre-fix/` accounts. The separate six-intent financial work ledger
corrects that instrumentation defect without rewriting original receipts.

Cleanup retires only this lane's exact inactive scratch and, after new target
qualification, the two exact superseded09consumer sites. Preserve original
artifacts/source/FAILs/evidence/offline dependencies, current11targets,
06wheel-native04source dependency and protected Codex recovery archive. Actual
free-space change is in the terminal receipt; no directory-size saving claim.

This closes the working-trigger hardening and six-account policy regression
gate. It does **not** close general imported/product/shared-owner outcomes,
durable financial restore, native margin/partial-liquidation/async/FX/hedge,
standalone persistent native stops, ordinary allocation-to-conditional adapter
or whole16.7/16.8. OHLC/OLHC remain declared simulated price paths. Actual
Rust forced-fill liquidation remains a separate implementation dependency;
legacy zero-equity termination is not evidence for that gate.
