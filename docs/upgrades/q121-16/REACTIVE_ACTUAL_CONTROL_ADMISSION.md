# Reactive Work - Actual Native/Public/Process Controls

17 November 2026 UTC; source baseline `db2506c8417b0de1675a0f6510842ffd3a85a25c`.
Previous turn is PROGRESS: original-witness integration, real PyO3 export defect
fixed, current exact wheel produced/metadata-qualified and scratch cleaned.
New in-scope recommendation under [completion authority](COMPLETION_EXECUTION_CONTRACT.md),
Q121-16.7/guide03/15/chapter42. No phase transition, CI or release.

## Frozen Economics And Roster
TINY_DOMAIN correctness/control work, NOT an alpha/edge/long-WFO study. Fixed
32 UTC hourly bars from2025-01-01, OHLC100, volume1000, funding0/off. One linear
symbol ETH, multiplier1, capital1000, leverage5, maintenance0.005, one-way fee
0.001, slippage0, quantity step0.001/minimums0, fresh flat account. Event contract
`event_lifecycle_v3_next_open`; no external flows/borrow or implicit liquidation.
Trading strategy buys1 IOC at bar0, sells1 reduce-only IOC at bar3. Actual fills
at next opens1/4, fees0.1+0.1, net final999.8, flat. It never depends on prices.

| Case pair/control | Financial dispatches / account slots | Expected behavior |
|---|---:|---|
| R1 audit off/on |2 /2 |32callbacks,2commands/fills,999.8; scalar metrics disabled |
| R1 scalar off/on |2 /2 |Same economics,32optional reducer observations |
| R2 sparse scalar flat off/on |2 /2 |One wake,32steps/observations,zero commands/fills,1000 |
| R3 block scalar flat off/on |2 /2 |One block,32steps/observations,zero commands/fills,1000 |
| R3B two-candidate flat scalar off/on |2 /4 |32shared dispatches,not64; both flat1000, participant callbacksnull |
| R1 scalar callback failure on |1 /1 |Raise at2 after staging an exit:3callbacks/steps/observations,only1submitted command/fill; callback observes999.9/qty1; no successful financial report |
| Original-result witness in-process off/on |2 /2 |Same trading recipe/999.8,original native pass and metric witness |
| Original-result witness process off/on |2 /2 |Same recipe/witness,one active financial child,exact IPC binding |
| Scalar process off/on |2 /2 |Same recipe/scalar result,one active financial child |

Exactly17dispatch slots/19account slots, no optimizer/fit. Eight matched pairs
plus one expected-failure control. Capture-on native starts expected10; nine off
slots remain unmeasured, never inferred zero. Expected captured committed steps291,
enabled reducer observations259 (audit disabled remains unavailable), shared-root
callbacks197 and committed commands/fills11each. Keep definitions/units separate;
these sums are fixture predictions to check, not observations or a full ledger.

## Artifact, Capture And Independent Proof
Fresh RECORD/source/origin staging of the existing wheel SHA
`a678b03a7011ae9c0ae936a634cdec942992c6fea92ee97af1ef982681984e0c`,
ELF`2b8786904417f10c22e05b48ffc1aa832c21906e066d828fa9e6fd0b3e251324`.
No build/reinstall into site-packages. Verify markers/exports/thread plan before
finance. A raw-output recorder delegates the existing Python wrapper exactly
once, saves the complete native payload before padding/adaptation/assertions,
then returns the original object unchanged. Process children inherit only this
finite recorder; use the existing fork-safe worker, not a new execution engine.

Debits/intents persist before every attempt. Preserve exception/work prefix and
callback-observed financial state for the expected failure; do not fabricate a
terminal financial output. Save full raw/returned/witness/work/transport packets
before checking them. Reuse the authenticated numeric float-bits/array codec;
no omitted fields, repr fallback, truncation or execution to regenerate output.
Round-trip all output. Reject overflow after preserving it; source bounds and
actual capture are different evidence. Unsupported serialization must be caught
by source/synthetic gates before finance, not papered over after account execution.

Compare every deterministic raw field for each off/on pair, excluding only the
explicit work sidecar and source-listed `*_ns` runtime measurements. Compare
strategy input/decisions and public witness packets; do not ignore a financial
field because it differs. Independent Decimal oracle checks cash/fees/positions/
linear PnL for trading/flat cases. Scalar final-equity and full audit fields must
agree with it. Failure only qualifies its observable prefix/work, not completion.

Prospective absolute tolerances: equity/collateral/margins1e-10, quantities/
fees/turnover/funding1e-12, exact integers/booleans/clocks. The ONLY excluded
raw timing keys are callback_plan_compile_ns, callback_lookup_ns,
python_callback_ns, context_projection_ns, command_ingest_ns, engine_ns and
result_materialization_ns. No wildcard exclusion of timestamp fields. The
physical_work sidecar is excluded only for off/on financial comparison and is
independently checked in full. Full output capture is measured admission, not
a claim of a source-static bound for arbitrary external failures.

Declared capture hashes are not automatic complete WFO source/generation proof.
No inference from requested bars to work. Never multiply shared batch callbacks.
No claim of long-horizon economics, throughput, platform portability or soak from
these tiny controls. Other owners/WFO/soak/performance/16.8 remain mandatory.

## Gates, Resources And Recovery
Planning18:18UTC, hard stop20:00UTC17November. Source/pure/negative/oracle/codec/
architecture gates and zero-account exact-wheel startup precede finance. One
financial worker at a time (parent coordinator plus at most one active child),
one numeric thread/process, explicit all-1 parallelism plan. Source RSS<=512MiB;
runtime process-tree RSS<=2GiB, RAM available>=512MiB. Commands<=900s and<=1800s
cumulative, each short financial call<=120s; native deadline10,000ms where offered.
Register actual-work and write-before-assert gates before the17-slot launch.

Scratch<=64MiB, additional retained<=64MiB, disk>=5GiB plus remaining128MiB
forecast and>=10,000inodes. Native packet<=256arrays/256KiBJSON/4MiBraw arrays;
financial JSON<=256KiB/public<=2MiB. Fixed32bar output expected well below these;
complete raw/native envelopes are bounded by the stricter native cap. Preserve
overflow, stop, never lower trials/horizon or strip mandatory evidence.
Cleanup inventory only this lane's inactive native-only staging/pytest/temp,
after host PID/FD/maps and protected-chain checks; keep exact wheels/source/all
evidence/FAILs/data/env/cache. No download, environment creation, Rust build or
historical study/account replay. New unexpected failure stops and is diagnosed
from retained packets; in-scope successor is documented before any continuation,
never blind account retry. Already completed controls are not rerun for cosmetics.
