# Limited Two-Window Taker Pilot Admission

**PREPARED_ONLY / EXECUTION_NOT_AUTHORIZED.** Owner approved preparing this
admission after `159bf25`, not implementing/restoring/running it. Numeric
choices below are frozen proposals for the next gated grant, not new defaults.
Q121-16.5 remains OPEN; no phase16.6, HTTP, native/account, build or release.

## Goal And Guide

Validate a small declared-model bridge from retained public ETH-USDT book facts
to the existing native financial authority. Establish exact units, causal
arrival, finite shared depth, actual fees and partial IOC remainder before any
larger algorithm campaign. This is not alpha economics or empirical calibration.

Detailed guide: [09.A-I](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-09),
[08](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-08),
[10](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-10),
[11](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-11),
[37.4-37.5](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-handoff),
[39](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-legs-atomic)
and companion [6](../../../upgrade/QUANTBT_HISTORICAL_DATA_REQUIREMENTS_ARB_EXECUTION_V1_VI.md#6-orderbook-và-trades-dữ-liệu-tối-thiểu-cho-mô-phỏng-sâu).
The [row-order contract](ROW_ORDER_CONTRACT.md) and its47 executed pure tests
remain historical; their helper deliberately does not authorize native calls.

Machine handoff: [admission](limited_pilot_admission.json),
[sources/lineage](limited_pilot_data_manifest.json),
[case/task register](limited_pilot_task_manifest.json) and
[static source/artifact bindings](limited_pilot_source_bindings.json).
These are successor manifests, not edits to the original five phase manifests.

## Data And Bootstrap

Only retained Nov4 UTC `[00:00,00:03)` and `[12:00,12:03)` cells. Preserve
10,629/11,387 book rows,1,085/1,526 public trade rows, both external closing
witnesses and original raw SHA256. Trades remain display-only; no passive fills,
aggressor inference, shared book/trade ordering, queue or own-fill targets.
No replacement date or outcome-picked action time.

| Boundary | Frozen Proposal |
|---|---|
| Source representation | Original row-ordered snapshots/absolute sizes; zero deletes; native decimal strings unchanged |
| Source clock | Exact `epoch_ms *1000000` to integer ns; original missing receive/sequence/checksum remain null/unknown |
| Modeled transport | Separate, labeled event-time availability and receipt; integer source/book cursors are model-local, never venue sequence |
| Source freshness | Global age<=250 ms, interval<=500 ms; age equality allowed; no assertion a longer interval proves outage |
| Executable depth freshness | Additional native per-price age<=250 ms; unrelated updates cannot refresh a price |
| Timestamp ties | Close and validate whole group; retain ordered zero/re-add transitions; no decision/action between tied source rows |
| Arrival | Fixed task decision cutoff, modeled submit delay1 ms, feedback1 ms; arrival strictly later; cancel/amend delay1 ms reserved but not exercised |
| Depth | At most400 known levels per side; source/effective eligible depth distinct; no fill outside price cap or known eligible quantity |
| Gap | First invalid source/cursor/group or interval violation blocks matching through cell end; no recovery reset/overlay clearing in this pilot |

Freshness numbers are declared model parameters, not latency measurements or
calibration to profitable fills. They were chosen before opening pilot outcomes;
there is no post-result sweep or automatic more-permissive fallback.

Midnight keeps unavailable `[0,3ms)`. The noon derived state binds original
snapshot11:45:00.002, prefix tail11:59:59.962/row2,289,030 and the next expected
source row2,289,031. Its exact saved state hash and full archive/member/row
lineage are preserved; **raw-prefix byte SHA256 remains NOT_COMPUTED**.
A hash of the lineage descriptor is named accordingly, never substituted for
an absent raw-prefix hash or described as independent prefix reconstruction.

**Conservative initialization, version `in_window_reconfirmation_v1`:** each
independent native scenario starts with an explicitly modeled empty setup book.
The full noon derived source state is a lineage/reference sidecar, not an
injectable fresh native snapshot. A source price level with unknown individual
last-touch time is not executable until an actual in-window absolute update
or actual in-window snapshot confirms it. Midnight's actual+3ms snapshot can
confirm levels then, not at0. Ordinary snapshots retain native consumption;
no source snapshot is mapped to a new-epoch reset. Missing executable depth
is unknown/unconfirmed, not a declaration that the real venue has no liquidity.

This narrower initialization/eligibility model needs dedicated adapter/pure
proof. It is not already certified by the47 source-only tests. If the bridge
cannot preserve unknown ages, row order, exact identity or timestamp-group
isolation, keep the affected case BLOCKED; do not silently relabel the full
derived book as fresh or collapse transitions into one convenient snapshot.

## Account, Rules And Valuation

One account, one ETH-USDT SPOT symbol, cash-funded long-only buys. Each native
case starts independently with20,000 USDT and zero ETH/debt/orders/reservations;
no joining accounts across source windows. This is START_FLAT_BY_DESIGN for
independent controls, not reset of an existing campaign. No leverage/credit,
short inventory, derivatives, funding, base-paid fees, packages or algorithm
bundle. BBO is only a source price reference, **not BBO algorithm certification**.

- Price tick0.01 USDT/ETH; size lot0.000001 ETH; minimum100 lots; maximum
  10,000,000 lots/order; minimum quote notional0; all explicitly modeled.
  These resemble current metadata but are not historical rule certification.
- Both currency quanta/rounding are explicit: USDT0.000000000001 and
  ETH0.000001; `half_even`. Opening USDT count20,000,000,000,000,000 fits i64.
  Exact source conversion must prove on-grid; no price/size clipping or float
  rounding to rescue input. Native principal and fee counts must match exactly.
- One-way taker quote fee0.0004, minimum0; maker not exercised. No additional
  slippage, impact, cash yield or double spread charge. For integer tick P and
  lot Q, principal is10000*P*Q quote counts; fee4*P*Q counts, both exact before
  i64 bounds. Native remains the sole posting/fee/reservation authority.
- Window band is frozen at the first permitted valid opening reference:
  lower=floor(0.75*mid/tick), upper=ceil(1.25*mid/tick). Missing opening
  reference keeps setup/actions held. Never use a later whole-window extremum.
  An order reference outside the band is blocked/rejected, not clipped.
- Reporting currency is USDT, not an assumed USD peg. Base valuation is an
  explicitly modeled as-of BBO mid requiring both quotes individually fresh.
  Carry/FX observations must preserve prefix availability. No future terminal
  FX is preloaded into initial risk or account state. Missing/stale base FX
  produces invalid NAV/status, not a fabricated value or zero metric.
- Final account keeps acquired ETH and obligations; no automatic flatten.
  Conservation/actual counts are the gate. Valid MTM is reported separately;
  these three-minute controls do not support Sharpe/decay/economic-edge claims.

## Native Consumption, Not A Python Matcher

Use the existing native overlay: eligible remaining quantity A=D-C.
An absolute update sets D'=q and C'=min(C,q). Ordinary snapshot replacement
preserves min(old consumption,new displayed quantity) at retained prices;
unchanged snapshots do not refill. A delete sets displayed/consumed0; a later
re-add can supply new modeled capacity. This clipping behavior is the declared
native model, not proof of historical replenishment or actual queue priority.

No per-task copy of a shared session's book. Competing orders share one cash/
reservation/depletion owner; independent cases start fresh. No public trades
are lowered as executable print events. No special fill opportunities, recorded
fills, Python balance updates, per-row full snapshots, queue simulation or
new matching authority. Preserve intermediate source order and fail closed on
native-incompatible crossed/intermediate state instead of sorting it away.

## Prospective Runs And Tasks

**Not a grant to execute.** Proposal: two new tiny adapter controls, then six
real-source/model runs (two windows x BASE/COMPETE/GAP), at most8 attempted
financial requests total. Persist intent before each call and output before
assertions; any new failure stops, no automatic retry or free replacement slot.

| Cases | Proposed Work | Required Disposition |
|---|---|---|
| K01 | Synthetic zero/delete/re-add tie group; two IOC orders | Preserve ordered overlay, no intra-group action; exact cash500/base5 from1000 opening at price100, fee0 |
| K02 | Synthetic empty setup/confirmation then repeated identical snapshot; three IOC attempts | Early unconfirmed no fill; later total4 lots; exact cash600/base4, fee0; no snapshot refill |
| W0/W1-BASE | Four buy IOC probes at+1s/+45s/+90s/+135s; counterparty levels1/5/1/5, caps50/100/250/500 USDT | Source-prefix limit, on-grid lots, actual filled/leaves, fees/cash and cost oracle |
| W0/W1-COMPETE | Two pairs at+45s/+135s; each pair shares one arrival/book/cash; counterparty level1 | Deterministic simulator priority; aggregate fills never exceed modeled shared depth; no queue/truth claim |
| W0/W1-GAP | Same four BASE slots; injected source gap at+500ms and quarantine remaining executable-book feed | Synthetic-fault label; no matching after gap, explicit blocked/no-quote tasks and remainder |

BASE quantity is floor(cap / (selected limit *1.0004) / lot). COMPETE quantity
per order is floor(min(0.75*eligible source top-level size,
2000/(limit*1.0004))/lot). Below100 lots or insufficient source/FX/age blocks
that fixed slot; no alternate time/side/price/size. Both competing orders see
the same pre-pair source prefix, with task-ID order as modeled admission priority.
Actual arrival-book conditions, not decision quantity, determine execution.
Pairs need not exhaust depth: record visited/unvisited partial branches rather
than increase size or choose a later favorable timestamp.

Six source/model runs contain exactly24 registered probe slots. K01/K02 add5
synthetic control slots. These29 slots are **not** guide algorithm-task support;
there is no algorithm bundle and no claim of100 admitted tasks/30fills per
algorithm. No-fill/reject/invalid/source-blocked/incomplete outcomes stay visible.

K01/K02 have a separate tiny synthetic unit profile: price tick1, base lot1,
both currency quanta1, minimum1 lot, fee0, opening1000 quote/zero base and
constant base FX100. Clocks are relative milliseconds converted exactly to ns;
submit/feedback delay1 ms, horizon30 ms. K01 initial ask100x4 at0; buy3 arrives2;
zero/re-add ask100x4 are ordered at10; buy2 arrives11. K02 empty setup0; early
buy1 arrives1 before confirmation3; buy3 arrives5; identical snapshot10;
buy2 arrives12. Those monetary/time simplifications do not change the modeled
market pilot's grids, cash, fees or source clocks.

## Gates Before Any Account Call

1. Freeze dedicated research adapter/request descriptors and whole executable
   inventory. Source/current wheel must match their pins. No production code
   modification or native rebuild is admitted by this proposal.
2. Bounded decode of the two retained normalized book slices only, once; verify
   CRC, row counts/ranges, exact grids, group closure/crossings and original
   source lineage. No raw archive/prefix replay, trade decoding or HTTP.
3. Pure independent oracles for conservative bootstrap/per-level ages, source
   and modeled clocks, both snapshot transitions, native depth-cap semantics,
   exact monetary arithmetic/overflow and future mutation. No rerun of the47
   unchanged source tests merely to inflate counts.
4. Complete lossless writer/cold-consumer proof: no truncation; final/account/
   error state retained before assertions. Source provenance and native schema
   IDs/counters/actual arrays must join; absent data never defaults to zero.
5. Fresh exact-wheel staging/RECORD/source checks and one zero-account handshake.
   No reuse of a cleaned consumer or installed older wheel. Handshake is not
   an account attempt. If any gate is missing/failed, do not launch K01.
6. K01/K02 pass before any W case. Every run has its own cold monetary/source
   audit before continuing. Branches/data gaps can remain insufficient; a real
   accounting/clock/identity defect cannot become an acceptable no-fill result.

Exact route: `QuantBTEndpoint.event_driven(input_mode="orders", profile="audit",
backend="rust", accounting_backend="native_currency_v1")` with
`FinancialReplayRequest(admission="model_proposal")` and the existing order/
liquidity bundles. Native fidelity enum is `synthetic`; provenance separately
states real public source facts plus modeled ordering/rules/eligibility.
Never use `observed_l2` to imply unproved exchange continuity.

## Proposed Execution Budget And Output

One financial worker/numeric thread; RSS<=2 GiB; scratch<=256 MiB; new retained
<=64 MiB (inputs<=16/output<=40/metadata<=8 MiB); non-raw phase retained<=96 MiB.
Raw+temporary combined<=512 MiB and disk free>=5 GiB+512 MiB/RAM>=512 MiB.
Per native call<=120 seconds; total gated preparation/controls/pilots/cold audit/
failures/cleanup<=2400 seconds. This is a guard, **not a measured ETA**.

Normalized book expansion<=32 MiB aggregate, charged against the existing2 GiB
decompression ceiling; prior1,765,380,253 bytes are not reset. Input prepared
once, no decode per case. Forecasts are bounded proposals, not measured output
size/time from a pilot. If a source/output cap is inadequate, stop before the
next call; no silent truncation, raised cap, retry or rebuild.

Per request: <=8orders, <=512reports/order (<=4096 total), <=400levels/side,
<=12000book facts and <=100000combined retained scheduler events including
setup/FX/generated nodes; <=1024events/timestamp and64microsteps. Counts and
native limit minima must be proven before launch, not auto-expanded. The
writer reserves bounded space for a full error/partial packet before a call.

Retain task/command/order/source IDs, source/model clock sidecars, limits,
accepted/filled/leaves, per-level native fills and fees, all balance buckets,
liquidity consumed/source quantities, counters/quality masks, FX validity,
terminal inventory/reservations, exact hashes, logs and failure packets.
Spread/walk/delay arithmetic uses the same actual filled cohort and valid
decision/arrival references; unavailable components stay null. No extra posting
of costs already inside execution prices, no invented completion opportunity cost.

Prospective disposable roots only:
`.maturin/q121-16-5/attempt-001/scratch/limited-pilot-01/{prepare,native-stage,run}`.
They do not exist yet. Retained future lane `limited-pilot-01` is also absent.
Host PID/FD/maps, stable lock and protected-hash checks precede any future cleanup.
Raw captures, normalized input evidence, exact artifacts, logs and failed
receipts remain protected; no service/environment/global-cache cleanup.

## Current Preparation Exit And Next Approval

Current work is metadata/docs only: zero scratch, test suites, QuantBT/native
imports, restoration, account, decompression, network or build; new metadata
<=2 MiB, one serial reader, RSS<=512 MiB, <=600 seconds recorded validation/
closeout budget, disk reserve5 GiB+2 MiB. Future budget above is not activated.
Current cleanup is a no-deletion custody receipt, not a host-cleanup claim.

The [preparation receipt](limited_pilot_preparation_receipt.json) records actual
source/artifact/manifest/link reconciliation; [cleanup](../../maintenance/Q121_16_5_LIMITED_PILOT_PREPARATION_CLEANUP.md)
records resource/inactivity scope. No runtime files or old receipts are changed.

Next request: approve implementing the dedicated adapter/request writer and
independent pure/cold gates under this frozen proposal; finance remains held
until gate evidence and exact-wheel execution admission are reviewed. No new
phase, full algorithm campaign or unbounded calibration tournament is implied.
