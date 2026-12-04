# Native recorded execution revision timing

A delayed recorded fill with the same economic timestamp as order acceptance
previously closed a position without establishing whether the revision was
working at execution. Both isolated gross margin and pooled cross gross margin
booked operation 210 and its fee. The control produced two closed actions,
zero net PnL, five in fees and a 50% win rate. The zero portfolio total hid
the separate gain and loss.

The native recorded-order path now requires a strictly later native dispatch
edge when execution and revision acceptance share a timestamp. A delayed
source report has its own availability clock. That clock cannot order the
earlier execution against acceptance. Existing lifecycle and recorded-account checks continue to enforce
revisions, prices, reduce-only ownership and terminal boundaries.
An authorized correction inherits the original execution's ordinal and
cannot supply a different one.

Both margin modes reject the ambiguous report before posting its fill,
fee or close. A later economic timestamp delivered late and a same-timestamp
execution ordered by the native dispatcher remain eligible. The positive
control closes two actions with net PnL 0, fees 5, a 50% win rate and native
available balances 108 and 92. Separate amended-order controls confirm that
the previous revision's eligible fill survives a late delivery and a
same-timestamp fill uses the amendment only after native acceptance. The
amended controls verify the actual fill price and cash via the V2 action
plan. The V6 action-plan preflight refused amendments at this checkpoint. The successor covers selected owned amendments. [Owned amendment receipts](OWNED_RECORDED_AMENDMENT_RECEIPTS_REPORT.md). The initial
V6 test refusal remains in the retained evidence. A second regression found
an older mock native descriptor missing its required limit and reduce-only
capabilities. The predecessor wheel reproduces that failure. The refreshed
fixture checks the historical requirements and the new revision guard.

An earlier wheel supplied pending and processed checkpoints for both margin
laws. A pending ambiguous fill cannot post after restore. A processed
ambiguous fill prevents publication of the restored book. Ordered same-time
fills resume from pending checkpoints and processed checkpoints restore
with zero additional fills. The original checkpoint bytes and result
are retained as evidence.

A separate recorded control tests risk admission while an FX rate is missing.
Recovery at the admission timestamp retains the valid execution and cash
[1269, 0, 1104, 0]. Recovery after order refusal leaves cash
[1210, 50, 1104, 0] with zero fills. The revised error names the rejected
order while preserving the native per-margin rejection reasons and postings.

Current core requires the native capability
`order_recorded_revision_frontier_v1` before native recorded execution or
recorded-stream construction, including an empty root. The mixed-package
control pairs the current core wheel with the preceding native wheel and
observes refusal before both entry points can start. A prior packet with a booked
uncertified tie needs the original execution order to establish a valid
ledger. Shifting timestamps or replaying the stale cash as trusted opening
state would change the economics. The recorded ingress does not accept a caller-supplied native ordinal.
For coarse historical data, a general external tie-order contract remains open.

This test uses controlled events to isolate order acceptance, execution,
availability and receipt. The selected ICT V13 market replay exercises
a separate limit/TP question with replacement Binance BTCUSDT data.
[ICT V13 market replay](ICT_V13_MARKET_REPLAY_REPORT.md).

General outcome and restore, plus native margin, partial liquidity,
asynchronous execution, FX and hedge remain open beyond named controls.
The older Rust boundary still lacks evidence. Nautilus remains opt-in for
owned stops. OHLC and OLHC remain declared price paths. CI, release and
default promotion remain outside this local acceptance.

Source, wheel and sdist-derived wheel each passed 166 affected native tests and independently read all eight earlier checkpoints. Source passed 3319 strict tests. Rust recorded 1035 unit and 47 product passes with twelve unit tests ignored. Build and test scratch is empty. The last empty-directory cleanup freed 24576 bytes.
