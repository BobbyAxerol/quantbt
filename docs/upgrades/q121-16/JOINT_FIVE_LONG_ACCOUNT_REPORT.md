# Five Actual 730-Day Shared Accounts - Financial Qualification

## Scope And Outcome

All five unique full-account replays, 2022-01-01 through 2024-01-01, now PASS
complete capture, independent terminal/interim accounting, public/native history
parity and getter/snapshot-copy ownership. The original P0/Pcash5 are reused,
not rerun. Only amended Pnew5, original Pcash10 and amended Pnew10 execute in
the successor. Exact native wheel remains `03ea0ad1...935d3`; no Rust rebuild.

| Account | Terminal NAV (USDT) | Orders / fills | Snapshots | Invalid event snapshots | Valid daily endpoints |
|---|---:|---:|---:|---:|---:|
| P0 | 20,214.621067920000 | 42 / 42 | 53,887 | 0 | 730 |
| Pcash5 | 20,204.364330931105 | 42 / 42 | 53,896 | 3 | 730 |
| Pnew5 | 20,183.107355337448 | 618 / 618 | 93,542 | 9 | 730 |
| Pcash10 | 20,194.033538702206 | 42 / 42 | 53,896 | 3 | 730 |
| Pnew10 | 20,149.940028539564 | 618 / 618 | 93,542 | 9 | 730 |

Invalid event valuations/masks and their reasons are preserved, not filled;
each requested daily endpoint is independently reconciled and valid. All five
accounts retain marked open inventory (`lifecycle_complete=false`); this is not
an asserted flat/settled terminal account. Final NAV alone is not the registered
economic comparison. Paired 2023 return/DD/ES inference remains separate.

## Preserved Failure And Economic Contract

There are six attempts, five accepted accounts and one retained failed prefix.
The original Pnew5 binding omitted a finite SELL fee-reservation price witness,
leading to 4,081 rejections and order-cap exhaustion. Its packet/errors/costs
remain. The [qualified successor](JOINT_LONG_TA_WITNESS_SOURCE_REPORT.md) changes
only active TA's finite upper band from pre-opening information. No margin
predicate, price/fee/signal, capital, order cap or terminal convention is relaxed.
This is an input-executability amendment, not unchanged economics versus the
rejected profile, and the failed prefix is not an adverse alpha outcome.

Pnew arms share one actual capital owner with carry, internal finite conversion
and paid USD reserve. No standalone equity curves are added. TA entry caps are
100/200 USD inside 1,000/2,000 USDT reserve allocations, not 5/10% constant gross
TA exposure. Carry caps are 2,000/1,900/1,800. Real prices/rates coexist with
explicit modeled execution, USD/index-point TA, FX availability and range-commit
timing; neither venue calibration nor independent causal OOS is certified.

## Full Output And Work

| Account | Complete raw bytes | Lossless encoded bytes | Public simulate seconds |
|---|---:|---:|---:|
| P0 | 61,323,805 | 2,742,937 | 4.744898224 |
| Pcash5 | 68,240,285 | 3,085,045 | 5.099297711 |
| Pnew5 | 128,122,623 | 4,974,292 | 20.114288655 |
| Pcash10 | 68,240,284 | 3,087,589 | 5.176805344 |
| Pnew10 | 128,122,622 | 4,983,139 | 19.893691147 |

These are measured capture sizes/timings, not source-static bounds or matched
speedup measurements. Command-level total is 382.016177963 seconds across both
runtime lanes, including the failed account, staging/surface/recovery and
reconciliation. Preparation/capture/cold accounting are additional to the
simulate spans but included in those command times. Maximum observed owned RSS
is 1,032,024,064 bytes, below the 2 GiB guard; original deadline was not reset.
Zero optimizer proposals; no successful financial account is retried.

## Custody And Remaining Work

Authoritative final reconciliation:
`.maturin/q121-16-6/attempt-001/joint-long-runtime-02/result.json`.
Original complete rows live in `joint-long-runtime-01/cases/P0` and `Pcash5`;
three new complete rows live under `joint-long-runtime-02/cases`. Each has full
packet/capture, daily NAV, independent accounting document, ownership and result.

Successor host cleanup PASS: 151 PIDs/4,839 protected files, only two native
staging files and empty pytest scratch removed. Observed free-space increase
5,980,160 bytes, ending free 9,770,098,688 bytes. Combined runtime retained
24,993,792 bytes includes complete/failed packets and logs; 8,192 bytes of empty
scratch parents remain. Source/data/wheel/artifacts/all evidence are unchanged.
Staging is no longer installed and requires fresh installation for future use.

Next [cold economics admission](JOINT_ECONOMICS_COLD_ADMISSION.md) reuses only
captured outputs through canonical APF service, then qualifies remaining plots.
Q121-16.6 is not yet closed; 16.7 performance/WFO and 16.8 final qualification
remain mandatory. No CI, release or publication is authorized or claimed.
