# Custom atomic linear packages

Use the existing [arbitrage endpoint](../../endpoint.md#arbitrage) with
`linear_package_v1` for a spread or basket with two or more distinct linear
contracts, both positive and negative weights, one venue and one quote wallet.
Choose the named basis, calendar, funding or stat-arb spec if its defaults
describe the strategy. This profile requires an externally supplied signal.

For this profile, set `use_funding` and each leg's `funding_enabled` to
Python `True` or `False`. Parse configuration strings explicitly before
constructing the package. Python treats the nonempty string `"False"` as
truthy. Use numeric quantities, multipliers, fees and rates. A leg with
`fee_rate=0.0` pays zero fees even when the endpoint charges a fee.
`fee_rate=None` inherits the endpoint rate. Recreate older saved specs
with typed values if the simulation rejects their controls.

The same numeric rule covers contract multiplier overrides, dynamic
hedge weights, and both observed and settled funding rates. For example,
pass a signed numeric weight of `-2` for a two-contract short. A boolean
condition cannot specify its direction or size. Convert a mask into explicit
weights before submission. Keep the signal separate from those weights.

The same checks apply when calling `run_package_arbitrage` directly
on either native backend. Pass numeric fee and leverage overrides by
symbol. The public `build_arbitrage_order_plan` helper accepts a mapping
such as `contract_sizes={"A": 2.0}`. A string or boolean is invalid
even when it would convert to a positive number. Reconstruct a saved
spec with valid leg fields before replaying it.

```python
import pandas as pd
from quantbt import (ArbitrageLeg, HedgePolicy, LinearPackageArbSpec,
                     QuantBTEndpoint, SizingPolicy)

idx = pd.date_range("2026-01-01 06:00", periods=5, freq="h", tz="UTC")
spec = LinearPackageArbSpec(
    "four_leg",
    (ArbitrageLeg("A", 1, contract_size=2, funding_enabled=True),
     ArbitrageLeg("B", -2), ArbitrageLeg("C", 3), ArbitrageLeg("D", -1)),
    HedgePolicy("signed_contracts"),
    SizingPolicy("target_base_qty", base_qty=1),
)
ep = QuantBTEndpoint.arbitrage(
    arb_type="linear_package_v1", spec=spec, backend="native_event",
    initial_capital=1000, leverage=1, maintenance_ratio=0.05,
    fee_rate=0.001, slippage_bps=0, use_funding=True, funding_rate=0.01,
)
closes = {s: pd.Series(p, index=idx, dtype=float)
          for s, p in dict(A=100, B=50, C=20, D=40).items()}
result = ep.simulate(datetime_index=idx, closes=closes,
                     signal=pd.Series([0, 1, 1, 0, 0], index=idx))
assert abs(result.equity.iloc[-1] - 997.2) < 1e-9
```

Gross entry is 400. Entry and exit each cost 0.40. A pays 2 at 08:00 UTC.
Use `native_vectorized` for the same close-clock contract. The linear package uses observed closes. An unordered OHLC
matcher has a separate retirement warning. Neither route certifies intrabar ordering.

## Sizing and clocks

- Supply signals available **before** execution at the indexed close. Lag signals
  derived from that close until the next executable observation. Never use
  future data to compute leg weights. A zero decision requests closure of the package. Check the actual fills.
- Inspect `plan.metadata["signal_policy"]` and the [signal rules](#ack77--nhiễu-tín-hiệu).
  The raw aligned signal remains in `plan.signals`. A tiny nonzero residual
  can mean flat, and noise around a held signal need not change the frozen size.
- `signed_contracts` weights are contract counts per unit. `base_qty_equal`
  divides each signed base weight by the contract multiplier. Signal sign
  reverses the book and absolute magnitude scales the budget. Supply
  `hedge_ratios={"A": series}` to override weights as of a signal transition.
  Earlier rows use the declared weight. By default, ratio changes alone do not rebalance.
- `SizingPolicy("target_gross_notional", notional=400)` budgets all legs.
  `SizingPolicy("target_notional_to_base_qty", notional=200, reference_symbol="A")`
  budgets only A. The common scale rounds down to the joint lot grid.
- Use finite, time-ordered inputs. A missing execution close defers the
  entire update. Carry marks can value inventory. They cannot authorize a fill.

### One executable close per instrument and instant

For `linear_package_v1`, supply real integer or floating close series.
Never pass a condition mask as a price. Use real signals. Resolve duplicate
timestamps at the source using the revision available at the decision
cutoff, including when timestamps use different offsets for the same instant.
The package rejects duplicate clocks before alignment on Series and frame
inputs. Missing bars still defer the entire trade. A duplicate is ambiguous
even when one of the rows is missing a price. This guard does not determine
which vendor revision was available.

## Atomicity and limits

The model assumes simultaneous MARKET IOC fills at observed closes with the
configured slippage. There is no order book, queue, live guarantee, working
reserve, settlement conversion or inter-leg transfer. Use a dedicated route
for spot conversion triangles, expiry or options. BAR1M and shared account
execution are separate profiles.

An increase needs post-cost equity at least equal to gross initial margin
and strictly above maintenance. Compute this once for the final book,
including capital released in the same update. Quantity and notional minima
apply to nonzero targets and changed deltas. A failed leg blocks the entire
update. After rejection the model requires a fresh decision to submit another IOC.
A rejection does not reverse prior funding or price changes.

Inspect `metadata["package_rejection_report"]`, `leg_pnl_report`,
`package_pnl_report`, `spread_report` and `linear_package_v1`.
Use actual positions for inventory, especially after terminal liquidation.
Inventory divergence aborts the simulation. The exposure report gives gross
and signed notionals. [Regression cases](../../../tests/q12116/test_p0_linear_package.py)
cover both backends. To roll back, remove the opt-in profile and use the prior
pinned build with a supported named spec only where its economics match.

### Review on top of b2bbaa5

By default, weights are fixed at the signal transition even if a missing close delays
submission. Size the order with the executable prices when all legs have a
close. A new transition supersedes a deferred decision. Signal changes are
compared before scaling with no contract-unit tolerance. Lot projection uses
decimal representations, so 33.73 on a 0.01 grid stays 33.73. A quantity one
floating-point step below the grid rounds down. Rebuild plans generated by
earlier code for affected signals. See [precision tests](../../../tests/q12116/test_p0_package_precision.py).

### Runtime and exit checks

The vectorized package uses Numba units. Selecting the direct Rust target ABI
explicitly raises `NotImplementedError` before preparation because that ABI
checks the legs sequentially. This restriction applies only to the custom package.
A close that violates the declared tick grid rejects the whole IOC even for a
flat target. Check `atomic_leg_constraint` and actual inventory before assuming
the book closed. A later valid quote alone cannot revive a rejected IOC.
Correct invalid data and replay, or send a new decision. The reconciliation
check deliberately refuses nonzero inventory against a flat book.

### Admission and liquidation reporting

For this close model, compute initial and maintenance margin on the final
absolute units at the observed mark, including units carried from earlier
bars. Slippage applies to the change in units and fees use the fill price.
Track price changes, funding and costs with rational arithmetic during
package preflight. Equality suffices for initial margin. Equality fails for
maintenance on growth. The execution kernels and account reports still use
binary64 for posted amounts. A kernel must not repeat the preflight cash
check in binary64 for individual legs of an admitted atomic target. A
reduction exactly covered by equity can otherwise fail on the last leg.
Unrelated order paths still perform their own admission checks. See
[Boundary and terminal checks](../../../tests/q12116/test_p0_package_account.py).

For `linear_package_v1` with maintenance disabled, an admitted exit to
zero on every leg pays the full exit cost, even when the remaining positive
equity cannot cover that cost. With 0.05 left and 0.18 of exit fees, both
positions close and final equity is −0.13. A later price change cannot
recover the deficit. This rule grants no buying power for a reversal or
a new position. It does not model an exchange insurance fund.

After liquidation, inspect the executed order report and the filtered
`arbitrage_plan`. The original `scheduled_arbitrage_plan` retains future
requests for input audit only. No post-liquidation target, rejection or
deferral in that schedule represents account activity.

## Optional rebalancing and capital limits

Use this continuation of the four-leg example to change the hedge without
changing the entry signal. The new B target is three short contracts at 08:00,
even though the signal remains +1. The example assumes the weight was already
available at the decision cutoff.

```python
from dataclasses import replace

active = replace(
    spec,
    hedge_policy=HedgePolicy("signed_contracts", freeze_on_entry=False),
    min_free_equity=50,
    max_gross_notional=450,
)
rotation = QuantBTEndpoint.arbitrage(
    arb_type="linear_package_v1", spec=active, backend="native_vectorized",
    initial_capital=1000, leverage=1, maintenance_ratio=0.05,
    fee_rate=0.001, slippage_bps=0, use_funding=False,
).simulate(
    datetime_index=idx, closes=closes,
    signal=pd.Series([0, 1, 1, 0, 0], index=idx),
    hedge_ratios={"B": pd.Series([-3.0], index=idx[2:3])},
)
assert rotation.positions.Position_B.tolist() == [0, -2, -3, 0, 0]
assert abs(rotation.equity.iloc[-1] - 999.1) < 1e-9
```

With dynamic weights, any changed as-of weight while the signal is nonzero
constitutes a new decision. If a required close is missing, the latest decision
supersedes the pending one. A price move by itself does not trigger a rotation.
Supply a prefiltered weight series to encode a strategy-specific threshold or
schedule. Preserve its actual availability times.

Both limits are in quote currency. On exposure growth or reversal, the final
gross notional must be at most `max_gross_notional` (default unlimited).
Equity after funding, slippage and fees less final IM must be at least
`min_free_equity` (default zero). This is a strategy cash buffer. It creates
no working-order reserve posting or locked wallet balance. Even when limits
are exceeded, simultaneous reductions of all or some legs without adding
exposure or reversing any leg remain eligible for normal exit checks.

Inspect `package_rejection_report` for `atomic_risk_limit` and the fields
`violations`, `gross_notional` and `free_after_im` in its details. When one
required change is too small for the account kernel (at most 1e-12 contracts),
the whole update is refused. A rejected proposal cannot become the reference
position for subsequent deltas. [Eight-leg example and boundary tests](../../../tests/q12116/test_p0_atomic_limits.py).

### Partial reduction below the free equity floor

[Funding and reentry regression](../../../tests/q12116/test_p0_atomic_reduction_buffer.py)
starts at 410 with a floor of 9. Entry costs 0.4. Funding debits 2 before
the reduction from gross 400 to 399.6. The reduction costs 0.0004 and leaves
7.9996 free. The account may reduce again or exit. Restoring gross to 400
would leave 7.5992 free. Reversing would leave 6.8. Both requests are
rejected with no change to inventory or cash. Closing costs 0.3996 and leaves
407.2. This example uses one quote wallet, no slippage and a close clock.

## Spot packages on the native order route

For spot FOK legs sharing one quote wallet, use a `PackagePlan` with
`policy="sim_account_atomic"` on the event-driven orders route. The package
commits all legs together, but the simulator checks funding in declared
node order. An earlier sale from inventory can pay for a later purchase.
A future sale cannot fund the first buy. If the strategy requires all
purchases to be funded at submission, check the wallet against their
combined reservations before submitting. Keep this assumption separate
from the close-based linear strategy above and from live venue guarantees.

[Runnable six-order test](../../../tests/q12116/test_p0_atomic_spot_order.py).
A buys 400 lots at limit 20, B sells 500 at limit 30, C buys 600 at limit
10. The book yields A cost 6,600, B proceeds 16,400 and C cost 3,600
before fees. Values are integer quote counts, one count per lot per tick.
The 1% configuration reserves one extra count per lot at each buy limit.
The actual fee uses the filled notional. B inventory is present at entry.

| Node order | Minimum opening quote, free | Minimum opening quote, 1% |
|---|---:|---:|
| B A C or B C A | 0 | 0 |
| C B A | 6,000 | 6,600 |
| A B C | 8,000 | 8,400 |
| C A B | 11,600 | 12,036 |
| A C B | 12,600 | 13,266 |

For A C B with fees, A spends 6,666 and C must reserve 6,600.
At 13,265 the package leaves all four balances and reserves unchanged.
At 13,266 it executes and adds 5,934 quote counts after fees. At 15,000
all six orders give identical balances in this fixture. The fixture uses
distinct instruments and fixed snapshots. Recheck these boundaries if
the fee basis, lot grid, available depth or settlement policy changes.

### Firm quotes and the cash needed before each leg

The spot profiles `modeled_native_spread` and `modeled_rfq` use the same
declared funding order when the plan specifies a single net currency.
A firm quote fixes prices and eligible quantity. Its net price does not
grant credit. Preserve node order and the matching quote ratios and prices
when preparing a plan. Sorting by node ID can change admission.

For example, buying two at 10 and selling three at 8 yields four quote
counts per unit before fees. With 19 available and three in inventory,
buy first fails and leaves both wallets unchanged. Sell first succeeds
and leaves 23 available. For a firm two-unit FOK, buying first requires
40 up front. With only five of the six required sale lots the entire
package fails in either order, with no residual hold.
[Paired wallet tests](../../../tests/q12116/test_p0_firm_package_wallet.py)
cover the fee-free simulation. A venue offering net settlement or requiring
all legs to be funded up front needs separate admission rules.

### Signed opening balances in a replay

The minimum in the table above assumes nonnegative opening cash. When
that minimum is zero, subtracting one steps outside the table's domain.
A signed replay can start in deficit. Preserve that deficit when checking
the next purchase. A cash-only strategy requiring a nonnegative starting
wallet should validate its input before constructing the replay.

In the [five-leg example](../../../tests/q12116/test_p0_atomic_spot_order.py)
two inventory sales credit 2,401 and 2,205 after fees. Purchases debit
2,040 and 1,224. The final purchase reserves 1,240 and spends 1,020.
Opening at −102 leaves exactly enough for the reservation. Opening at
−103 rolls back all five legs. Opening at −1 ends at 321. This checks
signed inputs on native and client simulation with a 2% fee. It gives
no borrowing authority and makes no claim about venue credit.

### ACK33 · Tín hiệu khác 0 nhưng ngân sách dưới bước chung

Với TARGET_NOTIONAL_TO_BASE_QTY, engine chọn bội số lớn nhất của
bước khối lượng chung trong ngân sách. Beta hồi quy nhiều chữ số có
thể làm bội số dương đầu tiên vượt ngân sách. Xem plan.rejections,
precision_or_min_notional và below_package_quantum trên các chân.
Cả atomic và best effort giữ nguyên inventory khi toàn gói bị chiếu
về 0. Tín hiệu flat thực vẫn phát lệnh đóng. Nếu chiến lược giới hạn
độ chính xác của beta, hãy khai báo trước quy tắc làm tròn, kiểm lại
exposure và sai số hedge. Engine không tự đổi tỷ lệ để ép khớp.

### ACK75 · Ngưỡng hợp đồng ở từng chân

`build_arbitrage_order_plan` dùng `min_abs_delta` hữu hạn, không âm
(mặc định 1e−12) theo số hợp đồng mỗi chân. Quyết định 0 sau lọc nhiễu yêu cầu flat.
Nếu cần vùng chết cho tín hiệu, áp dụng rõ ràng trong chiến lược trước
khi gọi planner. Tín hiệu 0,125 có thể tương ứng 12,5 hợp đồng.

Kiểm cả gói trước khi phát lệnh. Chân có lượng thay đổi bằng 0 không
cần lệnh. Với mục tiêu khác 0 hoặc độ thay đổi khác 0 nằm ngay tại
hoặc dưới ngưỡng, xem plan.rejections và metadata.details. Atomic giữ
vị thế hiện có. Best effort giữ chân bị từ chối và có thể phát các chân
hợp lệ, nên có rủi ro lệch hedge. Ví dụ mục tiêu −100/+0,5 với ngưỡng
0,5 không được mở riêng −100 trong atomic. Tính chênh lệch trên cùng
lưới thập phân với sizing. Khi account quyết định lượng thay đổi dựa
trên fill, vẫn để account tính bước đó. Đây là kiểm tra của planner.
Thanh khoản thực và quyền khớp từng chân cần bằng chứng execution riêng.

[Xem ca mở, đổi cỡ, ngưỡng và thoát](../../../tests/test_p0_arb_delta_atomic.py).

### ACK77 · Nhiễu tín hiệu

Trước khi khóa tỷ lệ hedge, planner so tín hiệu từng mốc với quyết định
gần nhất đã giữ. Ưu tiên chuẩn hóa về 0 rồi mới xét thay đổi. Khi thiếu giá,
tỷ lệ frozen vẫn gắn với quyết định ban đầu. Với dynamic, thay đổi tỷ lệ
thực vẫn được xét kể cả khi tín hiệu không đổi. Một quyết định chưa phải
là fill. Kiểm order, rejection và vị thế thực tế.

- Các gói dựng sẵn dùng `legacy_signal_floor_v1`. Trị tuyệt đối không
  quá 1e−12 trở thành 0. Thay đổi không quá 1e−12 giữ quyết định cũ.
  Ngưỡng này độc lập với min_abs_delta tính bằng hợp đồng.
- `linear_package_v1` dùng `linear_local_relative_v4` (ACK91). Gọi S là
  base_qty hoặc notional khai báo. ULP là bước biểu diễn binary64.
  Khi bắt đầu và sau số 0 chính xác, vùng nhiễu quanh 0 có bán kính
  `min(ulp(1), 1e-12 / S)`. Sau quyết định khác 0, bán kính bằng
  `min(abs(quyết định) * 1e-12, 1e-6 / S)`. Giữ bán kính này qua
  phần dư liên tiếp. Giới hạn thứ hai tránh để một đề xuất rất lớn
  bị từ chối làm mất các quyết định thông thường về sau.
  Ngoài vùng đó, khi đang giữ quyết định khác 0, chỉ thay đổi nếu
  chênh lệch tuyệt đối với quyết định gần nhất vượt
  `min(8 * ulp(1) * abs(quyết định), 1e-6 / S)`. Điều này giữ tỷ lệ
  hedge đã khóa qua nhiễu làm tròn nhỏ. Ví dụ tín hiệu 1 tăng 4 lần
  epsilon với S bằng 1 không khóa lại tỷ lệ, còn cùng thay đổi với S
  bằng 10¹⁵ vượt ngưỡng theo lượng nên được xét lại. Chính sách này
  vẫn xét tỷ lệ mới nếu tắt `freeze_on_entry`. Không dùng cực đại
  toàn chuỗi. Tín hiệu 1e−18 với base_qty 1e18 vẫn đặt được một hợp
  đồng. Phần dư của 1 − 0,9 − 0,1 sau tín hiệu 1 với base_qty 1e6
  được xử lý như tín hiệu đóng.

Ở bước kiểm tài khoản, thay đổi khác 0 phải vượt 1e−12 hợp đồng cả
trên lưới thập phân và khi trừ bằng binary64 trong kernel. Nếu A tăng
từ 1 lên 1,000000000001 còn B đổi từ −2 xuống −3, cả hai phải giữ
nguyên. Kiểm lượng thực có sau các lần từ chối trước đó.

Các ngưỡng này là quy ước mô phỏng. Gửi 0 chính xác khi muốn thoát.
Nếu chiến lược chủ ý dùng tín hiệu dưới ngưỡng, kiểm lại thang đo và
[ca đổi thang, trôi chậm và thiếu giá](../../../tests/test_p0_arb_signal_noise.py).

### ACK88 · Giảm một phần trên package linear

Với IOC đã qua kiểm tra toàn gói và khớp đủ, vị thế sau khớp dùng
đích đã lượng tử hóa. Ví dụ giảm 50,1 xuống 0,3 giữ đúng 0,3.
Lệnh reduce-only chỉ áp dụng đích cùng phía có độ lớn giảm hoặc về 0.
Phí và turnover vẫn dùng lượng thực thi binary64. Khi cần đối chiếu,
dùng đích và vị thế từng chân, kiểm cả delta và bước lot. Vùng nhiễu
quanh 0 nêu trên có thể gom tín hiệu rất nhỏ có chủ ý vào lệnh đóng.
