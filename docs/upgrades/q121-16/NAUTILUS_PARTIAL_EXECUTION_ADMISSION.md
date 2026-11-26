# Native partial-liquidity candle execution

26November2026UTC. Owner's execution-extension scope after3ee7d02. Add an
explicit partial-liquidity profile to the existing optional Nautilus orders
facade, keeping the full-eligible V1profile and frozen defaults unchanged.
This is not unrelated orderbook/arbitrage/FFI work or observed venue calibration.

## Native model

Use the installed1.230.0 native L2_MBP matching owner. One declared single-level
depth snapshot per candle vertex supplies immutable bid/ask quantities. Snapshot
flag32 resets native consumption once; repeated settlement quotes do not supply
new depth. Zero supply and partial native fills remain explicit. No observed
bar volume or future-price interpolation sets liquidity. Both OHLC/OLHC paths
keep their declared clocks; a new-bar book must follow the prior close.

Actual native callbacks, Money wallet, positions, cancellations and owner lots
remain authoritative. Working eligible leaves are valid when liquidity is
exhausted, but unacknowledged submit/update/cancel at a settled frontier must
refuse. Protective quantities follow actual fills. No Python price matcher or
cash ledger is added. Preserve native per-side/price-level capacity and source
book/quote identity in the result, with full independent literal controls.

Margin remains the existing conservative predeclared financing envelope.
Installed native risk/engine.pyx691--692 explicitly bypasses margin-account
risk checks; partial liquidity does not certify dynamic margin/liquidation or
async message queues. Those requested extensions remain OPEN separately.

## First source admission

Implement typed finite immutable liquidity inputs and pure book/quote planning,
shared native feed wiring, actual pending-message checks, facade discovery and
explicit metadata. New modules own feed/planning responsibilities; do not grow
the financial engine or add a second accounting owner. Freeze exact pure node
roster after authoring and before execution. Pure tests deny native imports and
cover nonreplenishing pulses, both paths, finite caps, zero sizes, timestamps,
lot preflight and unchanged V1defaults. Native public controls remain
NOT_ADMITTED until exact requests and money/fill/capacity oracles are frozen.

One worker/numeric thread, source/cold RSS<=512MiB, optional native<=2GiB;
commands<=600s/source total<=1800s plus<=600shost custody. Source retained64MiB,
scratch64MiB/publication8MiB, peak136MiB plus5GiB disk reserve. Actual opening
bytes/inodes and genuine preimages are in `nautilus-partial-03/opening.json`.
Only disposable root is that lane's `scratch`; preserve all sources/private
data/raw/FAILs/exact artifacts/active consumers/offline dependencies and Codex
cold archive. Require two inherited protected reads and host PID/FD/maps-reviewed
cleanup before exit/local commit. No build/CI/release/push/default promotion.

Status: IN_PROGRESS, source unbuilt. General outcome/import/restore, revised
product/funding episodes, hedge margin accounts, ordinary portfolio conditional
allocation and whole16.7/16.8 remain OPEN.

## First actual native pilot

45pure nodes and architecturePASS. Installed1.230.0 `backtest/engine.pyx`
has an L1-only exhausted-book fallback that fills remaining market quantity
one tick beyond the final level. Reducing V1quote_size cannot certify partial
liquidity. V2therefore uses actual L2snapshots and native capacity consumption.

Admit one finite public pilot after freezing its complete request/oracle:
three flat1000candles, BTCUSDT .001instrument lot, one .3GTC limit buy1000at
bar1, .1bid/.1ask per vertex including initial snapshot. Initial capital10000,
leverage10, predeclared ceiling1300, no external fee/slippage/funding override.
Expected three .1fills at1000on bar1OPEN/HIGH/LOW; no repeated-pulse refill.
Expected first taker fee.018, later maker fees.020/.020; final quantity.3,
equity9999.942and total fee.058. There is no closed episode or invented win.
Source-policy/liquidity proof and literal native wallet/position/fill checks
are mandatory. Save the full original return or actual failure prefix before
checking the oracle. No successful account replay. Additional native controls
remain NOT_ADMITTED pending the pilot and separate exact rosters.

Pilot <=120s, native RSS<=2GiB; source runner's1GiBstricter cap may apply.
Existing136MiBwhole storage forecast and one worker/thread remain. No native
producer, dependency change or installed-core qualification is admitted here.

### Pre-owner importer failure

The first pilot command failed before intent/public dispatch or account
construction: BookOrder is exported by the installed `model.data`, not
`model.book`. Preserve its full command log/source generation. Correct only
that import and run a zero-account actual native namespace/instrument preflight
before the still-unrun pilot. No financial execution is repeated.

### Reached pilot and expanded native roster

The actual pilot returns three .1fills on three different vertices, fee.058,
quantity.3and equity9999.942. No settlement-pulse refill or L1synthetic slip
fill occurs. The initial importer failure had zero public dispatches/accounts.

Before further finance freeze twelve exact new requests and literal oracles:
long/short TP-first and SL-first under both declared paths; partial long/short
entry with cycle retirement before the opposite extreme; zero-supply until a
later snapshot; stop-limit trigger-before-fill; partial IOC market versus
insufficient FOK; two symbols sharing the native wallet with separate depth;
and a full entry followed by partial TP then two actual stop
fills on separate supplied vertices. Every fill, fee, wallet/NAV/position mark,
native capacity counter, closed episode and cancel ACK must reconcile.

V2market entries require explicit IOC/FOK; GTC market remainder semantics are
not silently changed. GTC limits/stop-limits and native protective stops retain
their declared lifecycle. The partial-stop control requires actual later native
liquidity to discharge the remaining exit, not an invented fill or flat mark.
Each request <=120s, one command<=600s, no successful account replay; all FAILs
and genuine prefixes retained. Existing one-worker/RSS/storage limits remain.

### Partial-stop defect and bounded successor

The first expanded command returns eleven literal PASS controls, then a genuine
complete but incorrect final protection lifecycle on the twelfth. Its saved
five-fill return has .1remaining inventory: after the first partial stop fill,
the controller unnecessarily cancels unchanged native stop leaves and resubmits
into exhausted depth. Native rejects the replacement, leaving inventory without
SL. The wallet/NAV faithfully retains open inventory; do not call that a fully
executed protected cycle. Preserve this original FAIL and its source generation.

Fix the shared controller to retain unchanged partial stops and to refuse a
settled frontier if an owned open quantity lacks its required live full-size
TP/SL. Freeze the successor pure roster before testing and admit exactly one
new successor invocation of this invalidated twelfth case, using the unchanged
original request and literal six-fill oracle. Eleven successful accounts and
the pilot are reused by cold readback, never replayed for this correction.

The successor reaches all six native fills/net-7.1128. Further primary-source
review finds installed matching_core.pyx325--331 retests STOP_MARKET trigger
on every market event rather than retaining a market residual across recovery.
Do not certify general persistent stop semantics. Add explicit guards for a
partial stop remaining after recovery and a first stop crossing with exhausted
capacity but no execution witness. Admit two new guarded public requests with
unchanged money/lot oracle prefixes; no account replay. A future actual native
trigger-latch extension, general async and margin remain OPEN.
