# P0 Chronological Execution Source Admission

18 November 2026 UTC. Owner approved P0--P3, with P0 first. Baseline
`0a7c3b0`; parent custody is reducer-public-01's checkpoint-protected-delta.
Follow the [approved plan](../../../upgrade/implement.md#q121-16-7-execution-p0-p3),
[guide13](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-13),
[guide42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-testplan),
[execution clock](../../contracts/v1_1_execution_clock.md) and architecture/
completion/cleanup contracts. No return to telemetry controls as a prerequisite.

## Prospective Contract

The corrected contract is provisionally named `event_lifecycle_v4_chronological`.
Do not put it in public capability/contract registries until execution and
projection consumers actually implement it; old wheels must reject it. V2/V3
and historical evidence keep their existing meanings and defaults.

- Bars are close-labelled; explicit opening/closing boundaries define time.
  Observations to strategy remain completed-bar observations, not future H/L.
- At an opening boundary, mark actual carried inventory to declared available
  valuation/risk prices. Apply due settlement/expiry facts under a fixed tie
  order, recheck maintenance, then admit/match eligible opening commands.
  Negative free initial margin alone cannot prevent a valid reducing exit.
- An explicit OHLC or OLHC path is modeled, never observed ticks. A shared
  multi-symbol path requires a declared joint model; independent worst extrema
  are not chronological history. Each child can use only the unconsumed suffix
  after actual activation. Unknown path/feed is not an optimistic fill.
- For each constant-inventory linear segment, solve the first risk crossing
  and each eligible trigger/price crossing, then process the earliest event.
  Risk precedes an ordinary fill at a true margin-failure tie. Scheduled funding
  precedes fills at its registered settlement clock, followed by a risk check.
  Neither risk nor order admission may consult the future segment endpoint as
  an already-realized balance. The endpoint only defines the modeled crossing.
- Last/mark/index feeds, timestamp availability, sizing, trigger-to-market/limit,
  IOC/FOK/GTD, partial activation, Q0/VWAP, runner and reversal remain explicit
  worksheet/consumer requirements, not newly claimed by a numerical helper.
- Preserve gross-cross/netting scope and the declared liquidation convention.
  No isolated/hedge inventory, exchange tiers, queue or live OMS is added.

## This Source Stage And Remaining P0

First establish common price-boundary arithmetic and first-passage rules in a
focused Python oracle and Rust engine arithmetic module. The execution-request
crate depends on the engine, so placing shared math there would introduce a
reverse dependency for FullSession. Keep the helper with the financial owner,
reusable by specialized execution without a second account. Use actual quantity,
multiplier, per-symbol leverage and maintenance; distinguish equity, IM, MM and
free margin. Include positive-under-MM and negative-equity opening controls,
solvent gaps, exact crossing/tie, multiple symbols and invalid units/NaN.
Expected amounts are computed independently, before implementation.

Then wire the same phases into generic static/reactive Python/Numba/Rust,
pre-command projection, margin caches and trace adapters. Correct the eight
original next-open counterexamples without always-exit-first shortcuts; test
child suffix, funding/expiry and future mutation. This first arithmetic stage
alone is NOT the execution fix, endpoint support or P0 completion.

## Execution, Budget And Cleanup

Fresh source stage <=90 minutes and 600 cumulative command seconds, <=120 per
command; one test/compiler worker and numeric thread. Source RSS<=512 MiB,
Rust compiler <=2 GiB, RAM available>=512 MiB. Retained<=64 MiB,
scratch<=64 MiB; keep disk>=5 GiB plus the full 128-MiB forecast. Only std-only
Rust mathematical unit compilation is admitted here; no full Cargo build,
wheel, installed consumer, account replay, market execution, optimizer,
network, CI or release. Python and Rust source workers have disjoint files,
finish before sealing/tests. Whole-crate/native/public parity follows actual
runtime integration, not a claim from standalone helper tests.

Preserve all old/new counterexamples, source preimages, full logs and exact
test binaries. On failure save evidence, diagnose cold and register a narrow
successor; no blind account retry. Disposable inventory is this new lane's
scratch only. Host ownership, preserved-file hashes and cleanup receipts are
required before exit. No caches/environments/data/alphas/evidence removal.
