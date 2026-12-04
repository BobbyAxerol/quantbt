# Financial owner durable continuation

26 November 2026 UTC. [Admission](FINANCIAL_OWNER_RESTORE_ADMISSION.md),
[process controls](FINANCIAL_RESTORE_PROCESS_CONTROLS_ADMISSION.md),
[result](financial_owner_restore_result.json), [API](../../native_session_checkpoint.md).
This extends the existing CarrySession/account/order owner. It creates no second
matcher and applies no historical financial operations to reconstruct state.
Whole requested completion remains false; continue the remaining work below.
No CI/release/push/default promotion or unrelated arb/orderbook/FFI work.

The explicit financial checkpoint preserves exact balances in all seven currency
buckets, position basis, original/revised operation and cost histories, funding,
debt/interest, product claims, transfers, causal clock, partial orders, delayed
reports, received callback knowledge, queue state and retained observations.
Configure then arm before dispatch. Restore into a pristine owner with the same
complete immutable request/configuration and an explicit caller codec. A pending
callback stays pending; inspect it without advancing and resolve it once.
Fresh live account/order/liquidity authority is minted without changing history.
The bounded typed QBTFC001 codec shares integrity/limits with FullSession. Flat
observation encoding avoids recursive tape depth; diagnostic labels use a checked
finite vocabulary. No implicit Python object serialization or append-input claim.

A frozen control exposed a real stale-authority defect: a liquidity preview from
the old process could commit after durable restore. The fix rotates the book nonce
and queue generation, skips the persisted nonce even if the fresh process counter
restarts, and rebinds retained qualified prints/cursors off-target before install.
The original failing assertion is retained. Normal matching, fee, funding,
interest, PnL and financial commit bodies remain unchanged.

963 engine +166 execution Rust tests and12 session safety tests PASS. The exact
unchanged Python707 members/core artifacts reuse2071 previously qualified pure
nodes per source/target. Native07b is independently installed beside each core
wheel/sdist target. Nineteen accepted logical controls have28 actual fills, with
41 native instances including every failed prefix/fixture. Fifteen earlier
completed controls are reused through exact source, no-liquidity guard and
installed-member joins; their financial histories are never replayed.

The controls cover a partial fill and delayed report across restart; a completed
account restored without new financial work; corrected I0 fills/funding combined
with separate I1 product claims, EUR borrowing/interest and USD internal capital
transfer;302 observation rows; and a populated FullSession batch cache followed
by its unvisited exit bar. The composition is not same-instrument correction
following product settlement. Literal partial cash is979/base52 with fills10,9
and two fee counts. The combined account ends A/USD991, B/USD10, A/EUR44.

Three new queue controls across source/wheel/sdist use two explicit sell-aggressor
prints. Each produces buy maker fills1@10 and1@10, fees1+1, report receive times7
and13, terminal quote978/base52, no reservation, inherited fills0 and physical
suffix fills2. The first print and active queue authority survive the process
boundary and cannot be spent twice. This constructed observed_l1 fidelity fixture
makes no venue-data calibration claim.

A separate completed quote-through account correctly has one fill, quote
available978/reserved11, base51 and one pending lot. Resting limits do not become
later takers under the declared L1 contract; a later quote alone grants no passive
fill. The original two-fill oracle stays FAIL and its retained result qualifies
only this negative witness. Financial horizon completion does not make the action
complete. Positive two-print controls supply the separate completion evidence.

Every raw fill, price, fee, execution/report time, posting before/after value,
original/revised correction and continuation work count is checked cold from
saved output, with native financial imports blocked, on both current targets.
Earlier593 originals remain joined; the result gives the complete current union.
No equity statistic substitutes for a closed outcome or settled obligation.

All compile/fixture/oracle failures remain. One original batch recorder failed
after a financial prefix: its exact counters were not captured, bounded at at most
one fill, one fee count and1.1 funding, never reported as zero. One crossed-book
fixture correctly failed after partial execution; received views remain, but its
full failed account snapshot was not captured. The corrected valid quote fixture
completed and is not replayed. These limits are separate from accepted controls.

Only this lane's ignored inactive scratch, the superseded13 consumer sites and
initial07 consumer sites may retire after host PID/FD/maps review and two full
inherited SHA reads. Preserve current07b sites,06 native04 dependency, exact
artifacts, all originals/FAILs/source/data/offline cache and protected Codex
recovery archive. The terminal receipt records actual reclaimed space.

Remaining required implementation: general imported historical owner/cost lineage;
same-instrument corrected fills interacting with product/funding/settlement;
multi-strategy/package shared ownership and completion authority; general FX
valuation/conversion and independent hedge/margin semantics; arbitrary appendable
inputs and caller/retention restore chains; broader native partial/async/margin.
This lane certifies the named immutable-request continuation, not those families.
Keep Python V4/V5 static linear-perpetual qualification, declared OHLC/OLHC paths,
frozen V2/V3 reproduction, separate close-target portfolio allocation and Nautilus
opt-in owned-stop scope. Required next work continues after this local commit.
