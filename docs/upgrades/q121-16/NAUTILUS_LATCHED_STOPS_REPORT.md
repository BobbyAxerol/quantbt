# Native owned stop market continuation

26 November 2026 Asia/Saigon; base87b59e7. [Admission](NAUTILUS_LATCHED_STOPS_ADMISSION.md)
and [structured result](nautilus_latched_stops_result.json) define the scope.
Required terminal: `nautilus-latched-stops-09/exit-custody.json`; without its
successful host custody receipt, this is not a completed checkpoint.

## Matching change

Nautilus1.230.0 retests a stop-market trigger after each partial fill. The
default bounded V2 profile refuses recovery/empty-crossing cases whose
remaining stop cannot be certified. A first trigger-pin candidate failed:
native rejects modifying its stop into the market. Its five-fill prefix,
actual wallet9997.9043, raw failure/source/cost are retained, not accepted.
The failed policy value now refuses before financial owners.

Explicit `persistent_native_market_v1` latches a generated owned GTC stop-loss
at the currently observed declared vertex or actual partial-fill witness,
gets the original native cancellation ACK and retires entries/TP. At a fresh
vertex with actual side capacity it submits a native MARKET IOC child for
the actual owned residual. Native L2 remains the only matcher/fill/fee/cash
authority. Quote pulses add no depth; child lifetime and root/child lineage
come from actual internal native order states. TP cannot recreate after
activation. Scope-matching CANCEL_ALL returns a business rejection while the
mandatory exit remains pending. Missing ACK, wrong owner side, child rejection
or unsettled executable capacity fails explicitly.

Native adapter admission also rejects noncanonical OrderSide values. Existing
defaults/legacy results are preserved.701of705package members are unchanged;
four explicit-profile/adapter/assumption files change, no native build or
Python/Rust account-engine change. Default-guard originals stay historical.

## Independent actual controls

| Actual request | Fills | Terminal equity | Closed episodes | Intent |
|---|---:|---:|---:|---|
| Long partial-stop recovery |6|9997.8863|1 losing|Discharged|
| Short partial-stop recovery |6|9997.8857|1 losing|Discharged|
| Long empty crossing, next940 |6|9991.88738|1 losing|Discharged|
| Short empty crossing, next1060 |6|9991.88462|1 losing|Discharged|
| Long empty crossing, recovery1050 then940 |6|10001.88558|1 winning|Discharged|
| Long empty horizon |5|9992.9043|0 / winrate null|Pending; .1open|
| Installed wheel BTC+ETH long |12|9995.7077|2 losing|Both discharged|
| Installed sdist-wheel BTC+ETH short |12|9995.7043|2 losing|Both discharged|

Every original is persisted before assertions; literal fill/bar/fee/position/
equity, native capacity and independent accounting/outcome checks pass.
The1050recovery exit uses the native market price, not the retired1030TP.
The horizon wallet is9997.9043, fees.0957; mark-to-market equity does not
invent a closed trade. Two-symbol controls verify distinct native BTC/ETH
fees, shared wallet and no cross-symbol stop cancellation.

Total9actual attempts/owners: eight complete accepted returns (59fills),
one failed pin prefix (5fills). The first completed long return has a retained
post-oracle harness FAIL from an unavailable summary method; reporting was
repaired cold with financial execution denied. No completed account replay.
All collection/fixture/cold harness failures and their costs remain retained;
they do not change financial population counts. Completed prior cold consumers
are reused only with exact source/target joins.

## Installed and retention

One offline705-member core wheel/sdist and one sdist-derived wheel. Core wheel
SHA256 `1d29195fde7d8290ffd47bad4383831ea490089c9c7fdc7d3f0b5200c05be531`;
sdist `f8bec5ab59eff4c78ddcc6bcfa38b6bbd439ffa183ea1c70148bee439fd69dd3`.
Native04wheel9e29b7ef/ELF24494e1c remains exact; optional native1.230.0 is
separately pinned.756frozen pure nodes pass source and each exact target.
Each target cold verifies55distinct original packets, including46prior,
the failed pin prefix and eight new complete returns; the five corrected/
funded episode checks are a subset, not five additional originals.
Every loaded core module must originate in that target; cold tests deny native
imports/account construction. Exact artifacts, originals and failed receipts
remain local protected evidence.

Two full inherited protected reads, host PID/FD/maps review and exact inactive
scratch/superseded08consumer retirement are required at the named terminal.
Retained08artifacts must be installed again for any future historical rerun.
Current09consumers/dependencies/private data/Codex recovery archive stay intact.
Actual reclaimed bytes are recorded by the terminal, not inferred from du.

## Boundaries and next required work

Opt-in generated owned GTC stop-loss only; standalone conditional stops,
general async/partial-liquidity scheduling and real venue queue calibration
are not certified. The declared path/depth/pulse/financed price envelope is a
modeled contract. Native general margin, multi-currency/FX/hedge, imported/
product/order-phase/general shared-owner outcomes and durable financial restore
remain required. Python V4/V5 static linear perpetual isolated/cross scope
retains its separate certificate. Ordinary allocation retains close-target
semantics. Frozen V2/V3 reproduction is not causal recertification.
Whole16.7/16.8and126OPENregister are not promoted; R05staysINCONCLUSIVE.
NoCI/release/push/default promotion/private-strategy replay/arb/book/FFI.
