# ADR-Q121-024: Continuing liquidation under declared candle capacity

Status: source/installed static scope qualified, final custody required; see
[report](../upgrades/q121-16/CAPACITY_CLOSEOUT_REPORT.md). Broader requested
completion remains open. No CI/release/push/default
promotion or unrelated arb/orderbook/FFI phase. This is a required execution
extension; source-only results do not qualify the public or installed endpoint.

Extend the existing Python/Rust chronological account owner with an explicit
LiquidationCloseoutV2 policy. V1 full-quantity execution and legacy termination
stay frozen. V2 requires the existing exogenous CandleFillCapacityV1 on a V4/V5
linear-perpetual path. OHLC/OLHC remains a declared model, not observed tick order.
Do not invent capacity from volume, transfer cash, run a second account or create
fills in a result adapter. Native owns its actual system orders and accounting.

At the first maintenance breach latch the mandatory liquidation obligation and
retire ordinary working orders. Subsequent caller commands cannot create new
ordinary executions. Mandatory reductions use only the remaining shared
bar/symbol capacity, in stable symbol/owner order, through the same committed-fill
path as normal orders. Request at most that known capacity. Zero capacity means
zero fill. Keep the remaining position; the next bar supplies its independently
declared capacity. A later price recovery does not silently cancel a latched
obligation or resume ordinary trading.

Unclosed inventory continues to receive actual modeled marks and close funding.
Charge ordinary and explicit additional liquidation fees only on committed
quantities. Preserve negative equity while inventory remains; no insolvency
writeoff or fabricated flat position may discharge a partial obligation. Only
after actual flat inventory apply the declared separate limited-liability
writeoff once, preserve positive residual equity and halt the account. A finite
horizon may finish with pending liquidation. Report the unresolved position,
obligation and debt; do not publish a completed action or an invented exit.

Keep triggered/pending/complete states distinct. Native step, outcome, system
order, reset/rollback/checkpoint, counter and public projections must retain
their exact original authority. Existing artifact descriptors refuse V2 before
owner creation. Unknown or unsupported callback/frontier projections must refuse
explicitly rather than expose a full-flat approximation. Every newly admitted
route requires its own actual public controls and installed evidence.

Independent controls must cover long/short, OHLC/OLHC, V4/V5, zero and shared
capacity, multiple symbols/owners, ordinary orders retired before forced work,
price recovery, fees/funding, final pending versus complete, negative equity and
once-only writeoff, source/native parity, reset/rollback/durable continuation.
Literal oracle example: long2@100 with capital30, no ordinary fee and additional
fee1%; entry consumes bar capacity2. Breach cannot fill with zero remaining
capacity. Next bar closes1@85, then pays funding0.75 at75; next closes1@75.
Gross−40, fees1.60, funding0.75, pre-writeoff−12.35 and separate credit12.35.
It must never claim a full close at the earlier maintenance crossing.

One numeric/build worker/thread. Retained384MiB+16MiB publication, scratch4GiB,
reserve5GiB beyond the remaining peak; opening1243genuine preimages and exact
free bytes/inodes are in capacity-closeout-24/opening.json. Source/cold RSS512MiB,
native/build/installed2GiB; available RAM512MiB; source600s/build900s/producer1800s.
First admission permits source controls and affected native unit regression;
freeze rosters before running. Public requests, new native artifact and installed
consumers need their finite exact input/command rosters before execution. Save
original results/prefixes before oracles; never rerun completed financial work
to repair a report. Reuse all1149old raw originals without execution.

Only reviewed ignored inactive24scratch is initially disposable. Keep current23
sites/06dependency, all source/private strategies/data/artifacts/raw/FAILs/cache
and protected Codex archive. Exit requires actual qualified current artifacts,
full affected regression/cold readback/docs/migration, two protected SHA reads,
host PID/FD/maps-reviewed cleanup and a local commit excluding owner changes.
General outcome/append restore/native async/FX/hedge remain required beyond the
proved scope. Whole completion remains false until every required family passes.

Capacity-floor correctness extension, frozen before repair: source characterization
source-capacity-characterize-01 confirms that capacity0.9999999999999 with step1
incorrectly grants quantity1. Native available() uses the same unsafe absolute
unit epsilon; qualify its actual helper independently before calling it fixed.
Repair the existing shared modeled-capacity floor in Python/Rust with an explicit
8ULP boundary; preserve decimal-grid values such as0.3/0.1 without admitting a
whole lot beyond a materially smaller cap. Quantized capacity above the exact
f64 integer-count range must refuse before trading, never overflow a later commit
or become silent zero liquidity. Continuous step0 keeps its declared semantics.
Add negative original-helper evidence plus pure/native helper boundary controls
and affected ordinary-capacity regression. This is a correctness repair within
declared V4/V5 capacity, not a change to frozen legacy or V1 full-quantity closeout.
