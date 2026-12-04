# Long TA Binding - Finite SELL Price Witness Successor

## Observed Stop And Diagnosis

P0/Pcash5 finished 730D and their independent accounting/history/ownership.
Pnew5 failed at2022-03-29T13:00:00.001Z with4,096orders/4,081rejections, only one
TA committed fill and31,160partial snapshots. Every rejected report reason is
`UNBOUNDED_ORDER_PRICE`. Audit10,340/131,072 and history31,160/200,000 are not
the limiting capacities. The complete native partial/error packet is retained;
capture_complete=true, complete_output=false, native statusINCOMPLETE. It is
not a finished account, economic result or resumable session checkpoint.

Cold witness:
`.maturin/q121-16-6/attempt-001/joint-long-diagnosis-02/capacity.json`.
Original failed manifest:
`4f6ef8dcd942afde96aafef52aa10b36927283bd93c06c8954dfa780a3823d1c`.
The first histogram JSON failure/partial file and conservative15-second debit
remain; successor diagnosis1.728500770s made0financial calls.

The source branch is `orders/admission.rs`: a SELL limit is only a lower fill
bound, so a binding with fees needs an upper price for finite fee reservation.
The research TA binding omits it. Native correctly rejects; do not weaken the
guard, infer that reduce-only means zero fees or increase order capacity. The
short Pnew pilot qualified accounting of its open inventory, not this long exit
lifecycle. No Rust/core patch or rebuild is warranted for this builder omission.

## Prospective Narrow Amendment

Under full in-scope auto-approval, add an opt-in research input adapter for ONLY
active Pnew5/Pnew10. Derive `upper_price_ticks = ceil(1.25 * initial_TA_mark /
price_quantum)` by exact rational arithmetic. The mark must already be available
before opening, with its original economic/available/age clocks; use the existing
pre-opening mark, not a future maximum. Freeze the bound for the entire account.
Validate typed event price observations against it; an out-of-band source is
BLOCKED, not clipped or used to enlarge the band. This is retrospective dataset
admission, not evidence of a causal automatic router or prospective robustness.

Only symbol2's `upper_price_ticks` may change. Keep all prices, fees, lower
bound, lots, sizing, cash/reserve, risk/margin predicate, controller signals,
timing, calendars, RNG, account state and capacities unchanged. Validate complete
structural request identity after removing that one new field. P0/Pcash5/Pcash10
keep their ORIGINAL byte identities because TA is inactive; do not rerun the
two completed accounts. Register new hashes/witnesses for the two active arms
before any financial successor; old hashes/failure remain historical evidence.

## Gated Recovery And Budget

First host-clean the stopped runtime's disposable staging only, preserving all
three actual packets/intents/logs, source, wheel and data. Snapshot changed
runner/controller files. Source/pure/negative proof and a zero-account two-arm
request freeze precede architecture; then fresh-stage exact existing wheel,
zero-account handshake and cold-bind the two completed original rows. No finance
may run until these gates pass. Do not pretend the captured prefix is sufficient
for full session continuation.

Only failed Pnew5 starts from its original opening as a NEW amended request;
Pcash10 and amended Pnew10 are first invocations. Thus final target is five
accepted accounts plus one retained failed prefix: at most6attempts total,
not6successful accounts or a rerun of a completed account. Cold oracle/render
failures still recover stored finance, never trigger an automatic rerun.

Source continuation opens22:39UTC/hard23:09UTC, <=300new command seconds,
180per command, RSS512MiB, combined new long-source retained32MiB/scratch64MiB.
Keep all original source costs. Runtime retains its original deadline/budget:
two hours from the FIRST runtime seal,6,600seconds combined INCLUDING failed
Pnew5, <=1,200seconds/case, RSS2GiB, scratch512MiB/retained1GiB, one worker/thread,
RAMavailable512MiB and disk5GiB+1.5GiB forecast. No new native build/network/
optimizer/CI/release. Stop/retain a new failure; any further repair is separately
documented prospectively, not an unchecked retry or silent method change.
