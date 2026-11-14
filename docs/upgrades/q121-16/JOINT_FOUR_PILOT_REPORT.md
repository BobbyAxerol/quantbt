# Joint Account - Four Bounded Pilots

## Disposition

**PASS: four actual pilot invocations, full output readback, accounting,
requested history and ownership.** No account was rerun. Q121-16.6 remains
partial: five 730-day accounts, registered economics and remaining visuals
are mandatory and have not run.

The exact native wheel is SHA-256
`03ea0ad1afd47c4306cf06b4bcec0d69afed259d02f75d833984c097e23935d3`.
Fresh RECORD/origin/21-capability checks preceded execution. This is local
CPython 3.12 qualification, not portability or observed venue calibration.

## Actual Results

| Case | Terminal NAV | Fills | Snapshots / valid | Public simulate time | Raw / encoded archive bytes |
|---|---:|---:|---:|---:|---:|
| Fixed V1 audit control | 20,019.96 USD | 1 | 20 / 20 | 0.028361 s | 336,982 / 214,511 |
| Same economics, V2 audit | 20,019.96 USD | 1 | 20 / 20 | 0.024639 s | 337,127 / 214,545 |
| P0, Jan 3--10, 2022 | 20,000.71322126 USDT | 2 | 544 / 544 | 0.053419 s | 872,818 / 214,425 |
| Pnew10, same week | 19,965.4860487571 USDT | 3 | 2,140 / 2,140 | 0.149747 s | 3,269,064 / 311,420 |

**Do not compare the fixed controls' USD NAV with P0's USDT NAV.** Their opening
20,000 USDT is valued at 20,020 USD under the synthetic 1.001 FX control.
The V1/V2 comparison retains every financial field, native/public history and
controller audit row; only the declared controller version/audit-budget
descriptor differs. No default or financial economics changed.

The times measure the public `endpoint.simulate` call, not native-only CPU,
preparation, storage or cold-audit time. The earlier cold-admission phrase
"native execution took 0.053418654s" refers to this public-call measurement;
it must not be interpreted as a native-kernel benchmark. No paired speedup
or universal long-run ETA follows from four short calls.

## Financial And Causal Scope

P0 and Pnew10 use one native account each, opening with 20,000 USDT and zero
USD. Pnew10's finite reserve conversion pays USD before the controller can
spend it. The original carry policy consumes actual spot fills before hedging;
TA executes through the qualified native controller with the declared grid,
USD/index-point denomination and range-end timing variant. It is not exact
intrabar equivalence to the standalone TA recipe.

The independent oracle reconciles P0's 33 and Pnew10's 44 postings with original
fills, fees, spot inventory, position basis/realization, funding, conversion
and source price vintages. All 7 requested daily grids in each account are
valid. P0 retains short 525 lots of instrument 0; Pnew10 retains short 472
lots of instrument 0 and long 51 lots of instrument 1. These are explicitly
marked open positions, not forced closes or hidden unpaid debt.

Financial reconciliation is PASS while `lifecycle_complete=false`. That flag
is required by the open-exposure contract; it is not rewritten to flat/complete.
There are no pending source events or unmatched debt/claim disclosures in
these two pilot accounts. Getter storage and deepcopy/pickle snapshots pass.

## Retained Stops And Cold Recovery

The original P0 packet was saved completely before the first oracle stop.
The first cold limitation was competing close/open prices at the same daily
action clock. The successor uses committed event identities/clocks to order
the original source facts. It does not read reported NAV as an expected price.

The next cold stop concerned multiple ledger prefixes with the same economic
state at one timestamp. The qualified oracle accepts them only when every
wallet count, lot, binary basis and retained position state is identical,
keeps the earliest feasible nondecreasing prefix, and records all compatible
frontiers. Exact event commit ordinals remain explicitly unidentified in
those rows. Distinct economic states, missing source facts, incorrect masks
or NAV discrepancies still fail. P0 was audited from the same archive, never
executed again. Both original FAIL receipts and all costs remain unchanged.

Source05 records **104 fresh passing tests and 287 verified reused nodes =
391 distinct current nodes**, plus architecture PASS. Earlier 371/387 counts
are superseded source populations, not extra independent experiments. All
affected accounting/harness tests were recertified. See the
[cold admission](JOINT_PILOT_COLD_RECOVERY_ADMISSION.md) and
[equivalent-prefix contract](JOINT_PILOT_EQUIVALENT_PREFIX_RECOVERY.md).

## Economics: What Is Not Established

Pnew10 is lower than P0 in this week. That is not an isolated TA effect:
the contrast also changes carry budget and USD reserve/FX exposure. No matched
Pcash pilot or registered 365-day evaluation exists in this four-case tranche.
It cannot establish contribution, superiority, no-edge or long-horizon risk.
The full five-account design and nine-coordinate inference remain unchanged.

## Resources And Custody

Guarded runtime commands across three lanes total **111.442325540 s**;
source commands across five lanes total **41.107195255 s**, including FAILs.
Peak runtime owned RSS was 295,903,232 B; source peak 163,627,008 B. These are
qualification costs, not uninstrumented performance samples.

Host cleanup checked up to 175 PIDs and 4,535 protected files in the successor
work. Final runtime03 cleanup preserved the source, exact wheel, all four
full packets, reports, logs and failed evidence, removing only inactive native
staging. Its observed free-space gain was 5,971,968 B, final free space
9,862,684,672 B. Combined runtime retained 11,390,976 B / 80 MiB at receipt;
source retained 17,760,256 B / 32 MiB at its preceding receipt. Only empty
scratch parents remain (20,480 B source; 12,288 B runtime). Staging was removed;
later native execution needs a newly verified installed target.

## Traceability And Next Work

Original accounts and complete packets:
`.maturin/q121-16-6/attempt-001/joint-pilot-runtime-01/cases/`.
Successful P0 cold proof and Pnew10 account:
`.maturin/q121-16-6/attempt-001/joint-pilot-runtime-03/`.
The original failed cold pass is retained separately in runtime02.

Next prepare all five unchanged 730-day requests without finance and review
actual emitter/retention capacity. Short-pilot snapshot/cell/raw-size density
warns that simply extrapolating the present 200,000-snapshot / 2,000,000-cell
and 128 MiB archive allowances may not admit the long TA arms. This is a
capacity question to prove from the full inputs/source, not permission to drop
events/audit, shorten the horizon, reset accounts or launch into a known guard.
Only after capacity, output and whole-queue admission pass may long replay run.
No optimizer, private alpha, network, CI or release was invoked here.
