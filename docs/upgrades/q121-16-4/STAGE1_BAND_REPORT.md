# Stage 1 Prefix-Band Successor Report

Status: **PASS_BOUNDED_SPOT_PILOTS_AND_COLD_READBACK**. The
[original stopped result](STAGE1_NATIVE_REPORT.md) stays
unchanged. This remains Q121-16.4; other families and full phase acceptance stay open.

## Contract And Authority

The [owner-approved amendment](STAGE1_BAND_SUCCESSOR_PROPOSAL.md) changes only
the pilot's declared upper price: ceil(1.25 x completed prior-hour close / tick),
at Jan3,2022 00:00UTC+1ms, frozen through the fixed week. Source execution quotes
outside that band block admission; they never widen the band. This is a modeled
caller risk bound, not a historical venue filter.

Original request reconstruction remains byte-exact. Four successor requests are
sealed separately, with full bytes, family definition digest, prefix witness,
source-band and root-affordability results. Account capital, quantum/rounding,
fees, margins, package graph, finite opportunity capacities and clocks do not
change. Rust alone executes matching/accounting; the cold oracle checks supplied
actual fills, every retained NAV/wallet snapshot, fees and dependent resources.

The same qualified observation-V2 native wheel is restored, never rebuilt.
Original two inactive controls remain negative evidence. Successor accounting
PASS alone is insufficient: prescribed positive/adverse branches must execute.
Family/generic outputs are compared in full, including report reason strings.

## Actual Results

All 407 current pure tests PASS, with zero failures, errors or skips. Both preparation
commands have zero pure-boundary violations. Four new full request seals and
source/affordability/writer gates PASS before the exact unchanged native restore.
All 12 guarded commands PASS: tests, preflight, restore, eight distinct native runs,
and final cold readback. There was no successor financial retry or failed run.

The freeze used the completed Jan2 23:00UTC candle, available at the approved
Jan3 00:00UTC+1ms prefix:

| Pair | Completed close | Frozen upper price | Tick |
|---|---:|---:|---:|
| ETH/USDT |3828.27|4785.34|0.01|
| BTC/USDT |47286.18|59107.73|0.01|
| SOL/USDT |176.35|220.4375|0.0001|
| ETH/BTC |0.080962|0.10120250|0.00000001|

All 6/5/21/14 execution quotes in basket-base/basket-adverse/triangle-base/
triangle-adverse respectively are within those frozen bands. The gate evaluates
suffix quotes only to accept/block the unchanged band, never to select it.
All-root worst-case opening-USDT obligations are 2000.79984810 for basket and
1400.00000000 for seven triangle roots, below the 20,000 opening wallet. Conditional
descendant resources are not assumed prefunded; actual outputs are checked later.

Each row below occurs identically through **both** family and generic facades.
Counts are fills, not closed campaigns; NAV includes residual assets.

| Fixture | Fills per route | Snapshots per route | Terminal NAV, USDT | Fees, by actual currency | Terminal residual |
|---|---:|---:|---:|---|---|
| Basket base |6|1241|19670.16352450|1.46842918USDT|Flat ETH/BTC/SOL|
| Basket adverse |4|1234|19789.55289844|0.95984524USDT|0.0508ETH +0.000749BTC|
| Triangle base |21|926|19998.2062085876|1.11858203USDT +0.00001267BTC|0.00003432BTC dust|
| Triangle adverse |14|898|19927.3537175274|0.27995291USDT +0.00000632BTC|0.1997ETH +0.00002643BTC|

Basket base fills all three entries/exits and ends flat. Adverse omits SOL entry
and uses quarter-capacity exits; it retains actual ETH/BTC instead of inventing
completion. Triangle base completes seven three-leg flows with genuine dust;
adverse completes only the first two legs per day, retaining actual ETH and BTC.
Descendants never exceed available predecessor net resources or declared finite
opportunity capacity. Adverse NAV exceeding another fixture is **not** proof of
a better policy: different exposure paths and missing liquidity are intentional.
No positive-profitability requirement or outcome-selected adjustment was used.

Cold readback checks 8,598 snapshots total, four exact full-numeric/policy pairs,
and matching native report-reason strings. Every wallet, per-fill currency fee,
source FX observation and terminal NAV reconciles to the independent supplied-fill
oracle. Maximum floating NAV difference is 7.275957614183426e-12 USDT, below the
unchanged 1e-8 tolerance; integer counts and resource bounds match exactly.
Reservation/posting continuity is checked, not an independent margin-sizing oracle.

## Identity And Measured Cost

Evidence root: `.maturin/q121-16-4/attempt-001/stage1-native-bands-v2`.

- Current source-pin manifest SHA256:
  `e7f28ecf3cee7b9b7e4587c7508ae9c1755890764e44045a5e1de23893374dd8`.
- Preflight gate SHA256:
  `c591045af4bef4789e3f60caea5ece2de27dd5ae948d5b01319703be82c6382d`.
- Final `commands/readback-01/cold.json` SHA256:
  `89758c01827132ce7c778e8bc86340f94d0adac0f0ea078df934e490e800bcfc`.
- Native wheel SHA256:
  `0554d6dedfcd4238155fb5ffe5103e792b3b9c816947b08561bf95ed4bbc244c`.
- Four request SHA256, in the fixture order above:
  `4586320e2ceccebd36c780dbc9b88daa180f3182b446f84f0f102554072fce5c`,
  `ef0c79bbb3e495c54dc4ce8040caf37208d3e0b99b659aece1b0d8675a858c6b`,
  `e84a7104e5799f54e60944e0b95941521adf5af8f61542227a6882d7c666a7e5`,
  `29963bbeceb4fde97b1c2487a99c66637576b764b0bb45d528c2180da01ef690`.

New guarded work totals 72.5177774920594 seconds; inherited debit 62.44118582899682
includes all nine old commands and the four recorded diagnostic/stop/cleanup/
metadata costs, not nested finance time counted twice. Through readback the total
is 134.95896332105622 / 1,200 seconds. Cleanup/terminal metadata are charged separately.
Peak owned RSS 241,057,792 bytes, scratch 17,989,632 bytes, retained 69,476,352 bytes.
Eight public `simulate` calls sum 0.325445483 seconds; these short modeled controls
are **not a speedup benchmark**, and that number excludes preparation, guards,
packet persistence and independent audits. Total tranche sessions are 2 old + 8 new = 10.

## Terminal Custody And Cleanup

[Host cleanup receipt](../../maintenance/Q121_16_4_STAGE1_BAND_CLEANUP.md) records
168 PIDs and 7,243 protected files, zero busy owners or hash mismatches. Only the
two inventoried ignored scratch roots were removed; observed available-space
increase is 26,038,272 bytes. No environment or service was removed. Native import
staging is now absent and requires exact restoration before any future consumer.

Final `metadata-01/receipt.json` is `PASS_BOUNDED_SUCCESSOR_TERMINAL_CUSTODY`:
the 115 original files, all original/new intent counts, current source pins,
complete cold-output pins and exact artifacts remain unchanged. Final retained
evidence is 70,492,160 bytes, below the whole-phase 128 MiB ceiling; scratch is 0.
Available disk at metadata is 13,960,454,144 bytes and 6,211,180 inodes.
Including cleanup (4.661352190 seconds) and metadata (1.021051600 seconds),
aggregate charged work is **140.641367111 / 1,200 seconds**. No cap was raised.
The subsequent six-file documentation link/anchor check passes with no findings
and unchanged qualified code pins; its 1.054965475 seconds brings charged work
through that check to **141.696332586 / 1,200 seconds**. No finance was repeated.

## Reproduction

Run from the repository with its existing Python tooling:

```bash
/root/bobby/pool_alpha/.venv/bin/python -B -s -m tools.q121_runtime.spot164_native_guard --round bands-v2 --name tests-01 --role tests
/root/bobby/pool_alpha/.venv/bin/python -B -s -m tools.q121_runtime.spot164_native_guard --round bands-v2 --name preflight-01 --role preflight
/root/bobby/pool_alpha/.venv/bin/python -B -s -m tools.q121_runtime.spot164_native_guard --round bands-v2 --name restore-01 --role restore
```

Finance is only admitted after same-source tests/preflight/exact restore PASS,
using fresh names and one family/scenario/facade per command. Read every result
before the next; failure stops, not an automatic retry. The guarded names and
outputs are create-only. The original stopped lane cannot be resumed by this
grant. All old and new guarded work plus standalone recorded costs share the
original1,200seconds; there is no budget reset.

## Evidence Boundaries

Input prices are retained real hourly opens/closes. Fees, risk, liquidity capacity,
timing and price band are modeled. These short conformance controls do not
establish observed order-book realism, long-run alpha profitability, sufficient
long-campaign activity, or completion of other Q121-16.4 families.

Cleanup must follow the [registered inventory](STAGE1_BAND_INVENTORY.md), with
host PID/FD/maps/cwd and protected-source/data/artifact/receipt hash checks.
No HTTP/build/optimizer/push/CI/release or Q121-16.5 activation is authorized.
