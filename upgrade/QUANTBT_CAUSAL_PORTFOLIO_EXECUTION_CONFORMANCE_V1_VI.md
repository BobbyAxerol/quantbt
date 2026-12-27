# Đối soát P0 về causality, execution và shared account

## Goal và phạm vi

Goal `qbt-p0-causal-execution-local` xác định sai lệch giữa alpha đóng băng, QuantBT và Trading System, rồi sửa các đường công khai tái hiện được trên ứng viên dev. Guide đầu vào là `upgrade/QuantBT_P0_Causal_Portfolio_Execution_Upgrade_Request_v1.0.md`, SHA-256 `1838413460c6b9acafa9985b1885498e4ade5d3a9f5c39d240aae2525a738853`. Các ID S/E/T/R/N/F/D/H giữ nguyên nghĩa của guide.

Phạm vi local gồm V4/V5, intrabar reference/Numba/Rust, portfolio và prepared market, mô hình native event/BAR1M, adapter OKX SWAP và replay. Dùng cùng ledger hiện có. Giữ chế độ phát hành ở trạng thái tạm dừng. Phạm vi venue và dữ liệu nghiên cứu đủ kỳ đi qua G4/G5 của guide.

## Nền, dữ liệu và trách nhiệm

| Đầu vào | Định danh và bằng chứng |
|---|---|
| Baseline đã phát hành | `v1.3.0`, commit `9604f11ab6e327fa956bffac5a094eaefb986a54`. Core wheel SHA-256 `f12e60c325fe7985652a705baa7a87f218e095293457b05ae019087a80f47dfc`, native CPython 3.12 0.4.5 `e53497d4880a620e5067a11e7dcb22369a5ce677495e38699512fde90ea72e63`. |
| Nền làm việc | `origin/dev` `0f84d585daf09ae5269f780279e32ace08ac2e38`, tree `047197ffb63cdd3d3b78787672bf421d7c138e51`, cùng tree với tag `v1.4.0`. Bản cài từ artifacts tag dùng core `cadf4dd8983515eb90afbe5b11a3003803d8d773d36f7d77a4d6b695381eb679` và native 0.4.6 `76adf5ef7fb099f90a1a2928e49111145748a97725805e978241a245629a8ce7`. Hash ELF CPython 3.12 `c7a9b4cb48ed78e244b2a30079d11f99017dcb81bba8131c80a337e365f27f43`. |
| Alpha BB Standalone | Thư mục `upgrade/alphas/v2_1_q130_standalone_1h_antichase_okx`. Source `strategy_unified.py` SHA-256 `3e42616d9458ebd72f91b7d447b5fb4e0baf241cfb08d1167a8fa77e9050a81d`. Biên nhận có hash config, manifest và kết quả. |
| Dynamic Grid Conformance | `QuantBT_OKX_Conformance_DynamicGrid_V1.zip`, SHA-256 `14634f2f7ea3b64ef7197269263146ec7649137a9f8ff936ff012becbcecd1b7`. Đã đối chiếu 20 mục trong manifest ZIP. |
| Trading System | `quantbt-dynamic-grid-audit-20261211.zip`, SHA-256 `b079dc5838f1bcb6741e6778f7e80e0c47b053fce9f88f1b9fe3f38b3407f448`. Đã đối chiếu bảy mục trong manifest ZIP. |

Tất cả phép chạy mới dùng CPython 3.12.13, fixture ngắn từ hai audit, fixture có sẵn và đối chứng tổng hợp. HMD và trace venue thực thuộc các lượt riêng. Biên nhận local nằm dưới `.maturin/causal-execution/`. `intake/input-sha.json` giữ manifest đầu vào. `audits/release130/` và `audits/release140/` giữ hash wheel, import origin, kết quả nguyên bản, kết quả harness đã chuẩn hóa và các lỗi.

## Phát hiện và quyền ghi sổ

### BB và đối chứng độc lập

- **S01.** Tái chạy hàm frozen, giữ nguyên dữ kiện trước 01:01. Đổi NAV muộn của B từ 20.000 lên 22.000 làm tape ghi lượng của A từ 20 lên 24 và phí từ 1 lên 1,2. Sai lệch xảy ra trước khi chuyển sang FillReplay.
- **E01/E02.** Cùng hàm mô phỏng frozen cho long `80 @101,0101` hoặc short `80 @98,9901` ở timeout Close, rồi dùng râu cũ để thoát ở `106,01` hoặc `93,99`. Owner V5 đã giữ đúng vị thế ±80 trên cả hai đường giá và hai backend trong phép thử đối ứng. Dedicated intrabar đã có ca entry tại Open, TP 105/SL 98 theo đường OHLC/OLHC trên nến `100/106/97/101`.
- **E04.** Đổi volume đầy phút từ 1.000 lên 100.000 làm giá mua tại Open ở hàm frozen đổi `100,5656854 → 100,0565685`. V4 với model 1 bp giữ `80 @100,01` và giữ đúng clock Open khi đổi riêng OHLCV phía sau Open. Kiểm này xác nhận model đã khai báo. Cần biên nhận khác cho dự báo impact và schedule TWAP của alpha.
- **F01.** Intrabar reference, Numba và Rust ở 1.3.0 đều từ chối funding tape rỗng. Trên artifact tag 1.4.0, cả ba tách đúng funding tắt, funding có lịch hợp lệ rỗng, và thiếu lịch bắt buộc.
- **Conformance V4.** Gói ngoài chưa chạy được engine do import. Harness local ban đầu ghi 28 phép khớp số mỗi backend trên 36 lượt fast/audit. E08/E09 dùng nhầm trường ID và E16/E17 dùng nhầm proxy settlement UTC. Bản vá harness dùng `target_order_id`, đưa `funding_rate` và `funding_event_mask` vào đúng bar, giữ nguyên kỳ vọng. Ứng viên tag đạt 18/18 mỗi tổ hợp Python/Rust × fast/audit, tổng 72/72. Baseline đạt 15/18 mỗi tổ hợp. E16–E18 cần lịch frame mà 1.3.0 chưa có. Cả hai giữ bất biến prefix trong fixture. Bốn đoạn tài khoản funding của tag có số dư đúng oracle. 24 ca mở rộng của gói ngoài cần thêm binding.

`audits/bb-frozen-witness.json` giữ điểm phát sinh sau khi trích AST hai hàm nguồn nguyên trạng. `audits/release140/engine-witness.json` giữ kết quả khớp và đối chứng ledger ở public endpoint. `intake/conformance-harness.patch` ghi các sửa đổi harness.

### Trading System

Chạy nguyên script ngoài thu **21 ca** trên hai bản cài. Giá trị theo từng ca giống nhau. Đây là phép tái hiện, gồm cả hành vi mô hình còn khác sàn. Tài liệu ngoài ghi cùng 2.265 giờ, PnL Standalone `+268,81` ở QuantBT và `+108,27` ở Paper. Tier-2 `+115,62` và `−137,53`. Cấp cùng fills, phí, funding và marks cho đối chứng thì chênh NAV tối đa `3,09e-11 USDT`. So sánh tự khớp dùng profile chi phí và margin khác nhau. A06 và A09 cho thấy phải đối chiếu lifecycle, admission, khối lượng và giá khớp trước khi kết luận lỗi ledger.

| Nhóm và owner | Route, oracle và tình trạng |
|---|---|
| A01/A02/A03/A05 · Q121/OMA matching | V4/V5 và intrabar giữ thứ tự theo đường giá khai báo. A03 cùng gap Open có thể đổi OCO thắng theo priority mô hình. Kết quả chỉ chứng nhận phase/path tương ứng. Quote/trade và priority thực của sàn vẫn cần để kết luận. |
| A06 · OMA và adapter OKX | Generic V4 mô phỏng SL đã cross thành fill. Opt-in `placement_reference` mới kiểm nguồn LAST/MARK/INDEX và clock trước khi hạ lệnh, tái hiện từ chối DOGE `51280`. Lệnh đã working vẫn có thể trigger ở touch đến sau. Các ca equality, ACK và trạng thái sibling của cặp attached cần evidence cùng account/clock. [OKX mã lỗi](https://app.okx.com/docs-v5/en/#error-code) |
| A09/A10 · Q121 ledger và OMA venue policy | Hai GTC pending ở V4 có IM mô hình bằng 0. Bài toán reserve/admission thực thi đi qua `event_driven(accounting_backend="native_currency_v1")` và profile native có giá, lot, pending, phí theo role. Header liquidity của V4 chỉ là nhãn. Cần thêm ca cùng profile và book làm đối chứng cho order loss, tiers, phí và vị thế. [OKX futures margin](https://www.okx.com/en-gb/help/futures-margin-calculation-rules) |
| A13 · Trading System venue bridge | V4 AMEND nhận leaves. OKX `newSz` là total. Sau partial 2/4, yêu cầu 2 leaves vẫn còn lệnh. Yêu cầu total 2 có kết quả khác. Exit là adapter dùng cumulative fill đúng revision và đọc effect/ACK thật, kể cả Binance theo rule riêng. [OKX amend](https://app.okx.com/docs-v5/en/#order-book-trading-trade-post-amend-order) · [Binance modify](https://developers.binance.com/en/docs/catalog/core-trading-derivatives-trading-usd-m-futures/api/rest-api/trade#modify-order-trade) |
| A14 · Q121 accounting và nguồn execution | FillReplay V2 mô hình có tái kiểm admission và phí không âm. Replay fact có rebate chạy qua `FinancialExecutionRequestV1` + `recorded_fact` trong native. Oracle hai fills về cash 1.003,20, position +1, NAV 1.005,20, rebate −0,40 và phí +0,20 đúng các audit pages. Dữ liệu thật cần exact thứ tự fill/funding, FX và receipt. [OKX funding](https://www.okx.com/help/perps-funding-fee-mechanism) |
| A16/T02/T04 · Đầu vào thị trường, Q121/OMA | Hai nhánh V4/V5 trước đây có thể khớp râu của nến có `tradable=False`. Strict/raw/prepared nay từ chối nến điền, chưa FINAL hoặc không tradable đã khai báo. Từ chối lịch khai báo mâu thuẫn và event funding khác với tape đã niêm phong. Producer giữ flags và manifest để guard có bằng chứng nguồn. |

## Phase, exit và theo dõi nợ

| Cổng | Yêu cầu đóng và trạng thái |
|---|---|
| **G0 · Freeze** | **PASS_SCOPED.** Hash đầu vào, baseline và ứng viên, exact wheel/ELF, import origin, kết quả external nguyên trạng và bản chuẩn hóa đã lưu. Mốc lịch sử đủ kỳ tiếp tục theo G4. |
| **G1 · Clock và causal prefix** | **LOCAL_PASS_SCOPED.** BB mới đạt S01/E04 trên dữ liệu cutoff và hàm tín hiệu frozen. F01 đạt reference/Numba/Rust. `FillReplayV2` nhận Close tường minh cho market gắn nhãn Open, giữ thứ tự/identity và từ chối interval chồng lấn hoặc lịch mâu thuẫn. Producer của mỗi tape tĩnh vẫn cần chứng cứ cutoff riêng. |
| **G2 · Lifecycle** | **LOCAL_PASS_SCOPED.** E01–E06, dual touch, trailing, GTC/IOC/FOK, post-only và order ownership qua ca public đã khai báo. Timeout parent và child của BB dùng lượng khớp được nhận, cả qua cold restore. Đã kiểm thêm entry/protection trước và sau touch trên appended bar. R02–R04 external lifecycle cần sequence và effect theo G5. |
| **G3 · Capital và ledger** | **LOCAL_PASS_SCOPED.** Shared account trên instrument rời giữ ledger hiện có. Actor N01/N02 hỗ trợ nhiều alpha virtual trên **một** instrument, một vị thế NETTING và ledger native, có internal transfer, funding, liquidation, partial receipts và netting qua checkpoint. Quyền dùng trùng mã giữa các actor `alpha_portfolio` độc lập tiếp tục theo hợp đồng phân bổ chung. |
| **G4 · Tái lập nghiên cứu BB** | **OPEN cho kết quả R2 đủ kỳ.** H01/H02, preset và lịch market point-in-time dùng khi tái lập nghiên cứu trên đúng kỳ. Các sửa đổi S01/E01/E04 của BB native intents đã có oracle kiểm hành vi engine. |
| **G5 · Đối chiếu venue theo profile** | **OPEN cho parity quan sát của Standalone và Tier-2.** Chấm lifecycle, fill, phí, ledger và reconnect bằng trace có thứ tự của môi trường được công bố. Có thể dùng capture mới đủ trường và đúng profile cho kết quả mới. SHA gốc G97 dùng để tái lập chính báo cáo G97. |

**Phạm vi nghiệm thu engine.** G0–G3 chấm hành vi trên route và profile
đã công bố bằng oracle độc lập, dữ liệu có clock phù hợp và kết quả
installed. Với intrabar, kiểm thứ tự theo đường giá đã khai báo, quyền
dùng depth và việc kích hoạt protection sau entry. Với ledger, kiểm
reserve, margin, fee, funding, cash, vị thế và restore bằng dữ kiện
đủ cho phép thử. G4/G5 áp dụng khi xác nhận kết quả nghiên cứu hoặc
parity của môi trường quan sát tương ứng.
[Điều kiện G0–G5 trong yêu cầu gốc](../../../QuantBT_P0_Causal_Portfolio_Execution_Upgrade_Request_v1.0.md#11-validation--acceptance-gates).

Khi thay đổi producer, source, artifact hoặc profile, thêm biên nhận
mới cùng diff và ca âm. Giữ kết quả FAIL, BLOCKED và phạm vi bằng
chứng để kiểm lại.

## Chạy local và cleanup

Dùng một worker qua `primus-build`, 3 CPU và giới hạn RAM 6–8 GiB.
Ngân sách tăng tối đa 2 GiB với 5 GiB và 100.000 inode dự phòng. Build
core trực tiếp và từ sdist với cùng native đã ghim. Exit installed cần import
origin, exact wheel/ELF, roster, JUnit và hash sau cleanup. Lưu nguồn, gói
audit, exact artifacts, kết quả thành công và lỗi. Chỉ loại scratch tái tạo
được đã kiểm tra không còn process sử dụng. Danh sách file và số byte
thu hồi nằm ở biên nhận unified plan.

## Lượt tiếp nối với native intents

Lượt này kế thừa baseline `c550f39`. Hành vi alpha mới được khai báo bằng
`quantbt.bb_native_intents.v1`. Cùng một owner native định giá, admission,
khớp và ghi cash. Notebook hoặc adapter gọi signal của BB qua
[`bind_frozen_bb_signals`](bb_frozen_signals.py) rồi chạy
[`BBNativeIntents`](causal_bb_session.py). Cả hai SHA của code signal và
params frozen phải khớp. Signal 1h chỉ sẵn sàng khi cả prefix cần dùng đã
nhận đủ. Close label và nhận muộn được ghi riêng.

```python
from upgrade.causal_bb_session import BBNativeIntents, BBExecution

actor = BBNativeIntents(markets, BBExecution())
with actor.open(financial_request) as owner:
    while actor.advance(owner) is not None:
        pass
    result = owner.result(finalize=True)
```

`markets` khai báo symbol native, price tick, số base unit trên lot,
weight và các tín hiệu, BBO, Last, turnover phút đã FINAL. Cần khớp exact
định nghĩa instrument của request. `financial_request` mang mark, funding,
risk, phí, lịch callback và cơ hội khớp ở clock tương ứng. Feed timestamp
độc lập tới cùng nanosecond với callback được đọc ở wake sau. Trường price
collar do BBO và lịch phút đã nhận đủ xác định. Full volume của phút đang
mở không tham gia. Giá khớp thực do native opportunity quyết định.

| Hàng | Exit local và điều kiện tiếp theo |
|---|---|
| S01/S02 | Mark của B làm NAV thực thành 22.000 trước khi client nhận tin. Tại cùng quyết định, BB vẫn dùng NAV đã nhận 20.000 và đặt 20 lot cho A. Ca alpha frozen tạo signal thật trên 260 nến tổng hợp. Đổi cả hậu đoạn và đổi nhãn Open/Close tương đương giữ đúng prefix, cả khi một bar cũ đến muộn. |
| E01/E02/E04–06/E08 | Long/short timeout gửi IOC sau hiệu lực hủy và lượng đã nhận. Fill 10 lot trước ACK giảm fallback từ 80 còn 70. Liquidity đến sau IOC không được sử dụng. Protection dùng chỉ báo đã nhận sau fill, giữ touch đã quan sát trước khi giá quay lại. Các ca trước và sau cold restore dùng cùng native cash/position. Adaptive slice giữ residual và tôn trọng lịch từng child. |
| N01/N02 | [Actor netting](../src/quantbt/alpha_portfolio/netted_intents.py) chạy trong native financial strategy. Case `+12k/−8k/+4k` thật sự mở net `+8k`, giảm `8k` rồi mở `−4k` khi nhận terminal. Partial giữ exposures chưa hoàn tất. Internal cross có price và owner, giữ conservation, không sinh volume hoặc phí sàn. Một cohort cùng instrument giữ phạm vi cố định, chưa cấp quyền trùng symbol cho các actor độc lập của MAC. |
| A09 | OKX SWAP net cross USDT dùng preflight theo mark, net IM, order loss và fee allowance đã khai báo. Hai BUY 4 @80 và 4 @85 trên equity 100 ở 5x cho IM 132. Batch ngăn lệnh thứ hai dùng lại phần hạn mức của lệnh thứ nhất. Admission và posting sau đó vẫn do native quyết định. [OKX margin](https://www.okx.com/en-ae/help/futures-margin-calculation-rules) |
| A13 | OKX `newSz` và Binance `quantity` mang tổng size. Với partial 2/4, total 2 khác leaves 2. Oracle dùng cumulative tại effect để chấm `FILLED` ở OKX và `CANCELED` ở Binance trong ca total đã đạt. Giữ request ID riêng, hiệu lực chỉ hiện ở đúng receipt. Các áp dụng cần sổ thật giữ price/queue và filter theo profile. [OKX amend](https://app.okx.com/docs-v5/en/#order-book-trading-trade-post-amend-order) · [Binance modify](https://developers.binance.com/en/docs/catalog/core-trading-derivatives-trading-usd-s-m-futures/api/rest-api/trade#modify-order-trade) |
| A06 | Bộ đọc effect của hai leg giữ `AWAITING_SIBLING_EFFECT` cho tới khi nhận effect terminal của sibling. Tóm tắt exact-ID g97 trong gói TS ghi refusal 51280, ACK hủy TP và nhả reserve. Fixture có kiểm late fill, cumulative overfill, retry, source revision và các thứ tự nạp input. Receipt g97 đầy đủ vẫn cần để đối chiếu clock từng leg và reconnect. |
| A16/T04/F01 | Guard cờ dữ liệu và xung đột lịch đã được mở rộng ra đường compatibility. Intrabar reference/Numba/Rust với `use_funding=False` và tape đã chứa funding giữ NAV 1.000. Lượt funding bật đúng fixture trừ 1 và để NAV 999. Tape đầu vào giữ nguyên schedule cho các lượt bật. |

G4 giữ phạm vi tái lập BB đủ kỳ. Thành phần execution mới dùng passive
GTC, fallback giới hạn IOC, phí và cơ hội khớp từ native. Dữ liệu backtest
giữ lịch, liquidity và nguồn giá theo profile cần kiểm. G5 dùng ordered
trace có order effect, fill, fee, funding và snapshot reconnect để so
quyền khớp, margin và posting giữa các môi trường. Export gốc dùng cho
việc tái lập đúng báo cáo G97. Native transfer dùng giá tham chiếu khai
báo. Phạm vi funding và thanh lý theo virtual sleeve nằm trong audit
tiếp theo.

## Audit Execution Trust · đối chiếu X01–X10

Biên bản ngày 2026-12-11 mô tả release 1.3.0 trên CPython 3.13.5 với
dependency lệch dải. Lượt này dùng baseline CPython 3.12 với tổ hợp đã ghim,
test từ hai core wheel của ứng viên và ELF dùng chung. Dùng audit để chọn
đối chứng; mỗi claim đi theo route/owner hiện tại và bằng chứng tương ứng.
Sổ C0–C7 nằm trong [unified plan](implement.md#p0--audit-execution-trust-và-đóng-nợ-g4g5).

| ID | Nơi kiểm và giới hạn |
|---|---|
| X01 · Multiplier | `NativePortfolioBackend._scale_target_units` và `scale_signal_notional_matrix` nhận contract sizes. Kiểm cả hai alias, năm multiplier, long/short, direct/prepared/legacy và binding WFO qua roster đã có. |
| X02 · ID | `FillReplayTapeV2.from_frame` dùng số nguyên/text chính xác. Kiểm biên `2^53`, uint64, từ chối float mơ hồ và đối chiếu typed/native receipts. ID order và trade được giữ theo hai vai trò. Hai cohort Demo nguyên bản trong báo cáo cần artifact riêng để tái chạy. |
| X03/X08 · Clock | Market tape tách funding rỗng đã khai báo, thiếu và tắt. `FillReplayV2` binding `datetime_index` đóng tường minh cho dữ liệu gắn nhãn Open. Guard minute chặn nến synthetic hoặc thiếu điều kiện trước matcher. |
| X04/X05 · Reserve, role và lifecycle | Native V2 gross/model để kiểm pending, release, phí, partial, OCO/TP/SL, STP và amendment. Adapter OKX preflight và effect theo receipt có oracle riêng. Các route OHLC V4/V5 giữ scope priority/capacity mô hình đã khai báo. |
| X06/X09 · Neutral và report | Kiểm neutral sau round, legacy/native và WFO/direct/prepared theo policy của route. Kiểm tài khoản qua fields có nguồn, gồm fees/funding và vị thế; report phải để rõ unavailable nếu profile thiếu capture. Bảng 274 ca và 37 hàng field gap cần pack có từng row để đối chiếu lại theo cùng manifest. |
| X07 · BB và Dynamic Grid | BB có adapter causal. Dynamic Grid frozen ghi các ca partial exit 10 → 3, râu trước entry, cặp bảo vệ bị từ chối, warmup macro 720h, nến stale, fixing và cap mark. Khi tích hợp, alpha owner bind phần tồn `7` vào receipt của lệnh giảm, lưu trạng thái khi bảo vệ bị từ chối, đợi warmup thật và lấy reserve/mark từ native. Guard và fixture engine bao phủ từng hành vi trong scope. Chạy lại producer DG trên một account/session với source đã ghim trước khi đổi claim chiến lược. |
| X10 · Evidence | Ghim HMD snapshot qua SDK, so market data và cash fact theo đúng profile. Dùng [receipt comparator](../tools/compare_execution_receipts.py) để thử cả ca khớp, thiếu reconnect, sai ID, cùng NAV nhưng lệch fill/fee và receipt đến muộn. Chạy Nautilus có dependency trên phần semantics đã binding. |

Attribution bổ sung đi qua cùng native ledger của N01/N02. Trong ca một
native net `+80` từ `+120/−80/+40` virtual, bill `−8` phân `−12/+8/−4` theo
fixing. Khi native liquidation bán `32 @82`, hai sleeve cùng dấu giảm
`24/8` và mỗi sleeve nhận một đơn vị phí. Native thực hiện giảm, định giá,
ghi cash và tính phí. Allocation chỉ đọc các khoản đó và dùng đúng
dispatch để gắn eligibility. Sau full close, các sleeve có thể giữ hai
phần virtual đối ứng có tổng 0. Dừng cấp target mới nếu mandate đã đến
và còn thiếu terminal receipt. [Quy tắc và usage](../docs/alpha_portfolio.md#allocate-virtual-targets-on-one-instrument).

Khi xác nhận lại hiệu năng BB đủ kỳ theo G4, ghim lịch instrument,
mark, fee, nguồn liquidity và funding cho phạm vi được công bố. Dùng
nến thật với dung lượng khớp khai báo để kiểm cơ chế; gắn provenance
mô hình cho giá, liquidity và funding dùng trong oracle. Khi công bố
parity G5, dùng lifecycle theo đúng môi trường, tài khoản và profile.
Một ordered tape tương đương hoặc một capture Demo mới có thể chứng
minh hành vi trên phạm vi đã chạy. [Hướng dẫn cho alpha và TS](../docs/execution_validation.md).

## C6/C7 · Đối chiếu G97 v2 và HMD · 2026-12-11

Ghim ứng viên `9d8f9fa7dac7be93255b2790adb3d81f8c44b516`, tree
`396efa4065619246c2564ecfc54ea0def6270321`. Gói
`upgrade/alphas/raw-supplied/quantbt-dynamic-grid-audit-g97-v2-20261211`
có **16 tệp khớp manifest**, SHA-256 manifest
`b24954d37e9c770671578dbd0fe4d2180a39d40d6bef5afcb79e477793a4df56`.
Áp dụng gói cho Dynamic Grid Standalone và Tier-2. Bộ BB nghiên cứu có
source và lịch riêng. [Hồ sơ xác minh đầu vào](../.maturin/causal-execution-v4/receipts/installed/direct/bound-evidence-v2.json).

| Phép đối chiếu | Kết quả và quyền sở hữu |
|---|---|
| BNB · V4 và coordinator | Nến 15:10 UTC 2025-10-23 trên HMD OKX khớp OHLC `1122.50/1140.60/1117.50/1139.80`, khả dụng từ 15:11. Ca đưa qua OHLC và OLHC dùng V4 nguyên tử hoặc hai lệnh độc lập. `ClientCoordinatedOcoV1` dùng hai lệnh native đã được admission riêng. Chiến lược gửi hủy khi nhận fill đầu tiên. Native giữ hai fill phát sinh trước hiệu lực hủy, báo `ORDER_NOT_WORKING` nếu cả hai đã khớp, và trả reserve theo lifecycle. Ca hủy có hiệu lực trước chỉ khớp một rung. Đạt cả hai chế độ feedback, partial, mức giá hết liquidity và cold restore. Oracle Decimal cho riêng giao dịch rung thêm sau phí là `−1,285636` và `−0,92039850 USDT` trước funding. Fixture native dùng post-only và queue mô hình để ghim maker eligibility. G97 dùng BBO dựng từ OHLC và thời điểm nội phút mô hình. [Engine](../tests/q12116/test_g97_coordinated_orders.py) · [Nến HMD](../.maturin/causal-execution-v4/receipts/hmd-bnb-overlap.json). |
| DOGE · Partial và stop placement | Chạy riêng handler source frozen SHA `dc9180a10a6e`. TP khớp `2,00` trên chân `7,58` làm registry frozen ghi `10,30` hợp đồng và bỏ TP. `read_protection_pair_v1` giữ TP còn work `5,58`; tổng vị thế là `15,88`. Đối chứng không fill và full fill là `17,88` và `10,30`. Bộ đọc cộng số lot chính xác quanh biên int64. Candidate kiểm riêng LAST `0,13155` tại đặt SELL STOP mới `0,13376`, từ chối 51280. Stop hợp lệ đã đứng chờ có thể trigger. Gói TS ghi TP canceled có ACK, reserve 0, 0 fill, 0 booking và vị thế `17,88` ở lần dừng. Registry mới dùng readback theo receipt khi chuyển producer. [Đối chứng](../.maturin/causal-execution-v4/receipts/installed/direct/bound-evidence-v2.json) · [Placement](../tests/q12116/test_okx_conditional_placement.py). |
| ETH · Book quan sát | HMD rc13 snapshot `d2c8a324c697` trả **95** trạng thái `ETH-USDT-SWAP` trong một giây ghi theo archive push time. Lấy trạng thái đầu kiểm trước khi thấy book, IOC ở best, IOC qua hai mức và FOK thiếu depth rồi IOC chạy được cùng lô. Cả hai wheel khớp giá và số lot với oracle nguyên trên sổ lệnh đó. Quy đổi account ở fixture theo factor mô hình. Source chỉ có native contracts và archive time. Dated factors, venue sequence và queue authority còn thiếu. [Book và capability](../.maturin/causal-execution-v4/receipts/hmd-dated-book.json) · [IOC/FOK](../.maturin/causal-execution-v4/receipts/installed/direct/hmd-displayed-depth.json). |
| Paper · Cùng facts và tự khớp | Biên nhận báo cáo 2.265 giờ chung mỗi preset, cùng **174/291 fills** và **118/193 funding bookings**, sai số NAV tối đa **`1,09e−11/3,09e−11 USDT`** tương ứng. Paper dừng ở callback **2.266**. Báo cáo QuantBT 10.000 nến và báo cáo Paper prefix đi theo hai phạm vi riêng. Biên nhận giữ vai trò, phí và các số đếm của nguồn. Đã đối chiếu các giá trị có trong pack, gồm exact-ID terminal 51280 và phép tính độc lập của rung BNB. [Hồ sơ G97](../.maturin/causal-execution-v4/receipts/installed/direct/bound-evidence-v2.json). |

| Cổng còn mở | Owner và điều kiện đóng |
|---|---|
| **G4 · BB đủ kỳ và H01/H02** | Alpha/data. HMD manifest `e00892a86250` có 0 khoảng mark 1m trên cả năm SWAP trong core history. **25 truy vấn** instrument as-of trên năm mốc trả thiếu định nghĩa. Funding bắt đầu **2022-01-16 16:00 UTC** cho BTC, ETH, SOL, DOGE và **2022-12-23** cho BNB. Cần manifest bao phủ các giai đoạn instrument đã niêm yết, lịch/đơn vị as-of và mark/liquidity/funding theo role để chạy 2020-01-01 đến hết 2026-12-08. Xử lý khoảng chưa niêm yết và gắn coverage trước replay. Giữ provenance rõ cho mọi kịch bản mô hình. Bộ 15/15 sleeve, tám biến thể và kiểm causal Mode 1/4/5 còn theo H01/H02. [Funding và candle coverage](../.maturin/causal-execution-v4/receipts/hmd-coverage.json) · [Mark/trade](../.maturin/causal-execution-v4/receipts/hmd-market-authority.json) · [Rule coverage](../.maturin/causal-execution-v4/receipts/hmd-dated-book.json). |
| **G5 · Dữ liệu thực và producer cutover** | TS, alpha và OMA. Các SHA `7c95f3bb1a0a`, `28537034b86e`, `78d2e03f6dc7` và `b60f92d8b3e2` định danh nguồn khi tái lập báo cáo G97. Để đối chiếu một profile, dùng trace có order/ACK/amend/cancel/fill, fee, funding, sequence và snapshot cần cho hành vi được chấm. Ghim TIF và role phí của lệnh GTC. Producer mới cần đọc lượng partial còn lại và trạng thái stop bị từ chối khi áp dụng trên route của mình. Áp dụng [receipt comparator](../tools/compare_execution_receipts.py) trên cùng intent và profile. [Hash gốc và kết quả phân loại](../.maturin/causal-execution-v4/receipts/installed/direct/bound-evidence-v2.json). |

Installed offline đạt **132 native/adapter và 100 Python V4 mỗi wheel**,
thêm **21 ca tổng hợp TS**, **8 ca BNB** và **4 ca depth HMD** mỗi wheel.
Lượt gộp ban đầu giữ log lỗi cấu hình fixture Python V4. Lượt đạt chạy
Python V4 trong tiến trình riêng theo đúng contract của fixture. Cùng
ELF và hai core wheel trùng byte. Thu hồi **583.532.544 byte** và
**20.873 inode**, giữ **1.017 tệp** đã đối chiếu cùng các manifest trước.
Hosted CI và phát hành vẫn tạm dừng. [Qualification](../.maturin/causal-execution-v4/qualification.json)
· [Cleanup](../.maturin/causal-execution-v4/cleanup.json).

### C6/C7 · Tín hiệu BB lịch sử và khớp cùng clock · 2026-12-11

**Nguồn tín hiệu G4 đạt trong phạm vi dữ liệu đã xuất bản.** Reader HMD
`0.1.0rc13`, snapshot nến `eea9c6d68f79`, kiểm **15.846.120 phút** và
**264.102 giờ theo instrument** cho 5 OKX SWAP đến hết 2026-12-08 UTC.
Mỗi mã bắt đầu từ giờ đầy đủ đầu tiên trong phạm vi nguồn và cửa sổ yêu
cầu. Bỏ 41 phút đầu chưa đủ giờ của DOGE và 2 phút của BNB. Kiểm đủ 60
phút mỗi giờ, giờ mở/đóng tương đương và prefix bất biến khi đổi dữ liệu
tương lai. Gắn lại lưới giá trong `params.py` frozen cho đúng **1.429 tín
hiệu vào lệnh** của `mode5_sobol_032`. Preset đã dùng mẫu này để tuyển
chọn. Bằng chứng bao phủ tín hiệu và clock của nguồn, với sáu hồ sơ
nghiên cứu ngoài gói còn thiếu để kiểm H01/H02.
[Calendar và tín hiệu](../.maturin/causal-execution-v5/receipts/historical-input/coverage-and-signals.json)
· [Lưới frozen và hồ sơ thiếu](../.maturin/causal-execution-v5/receipts/bb-full-grid.json).

**Native IOC/FOK đạt trên cùng tài khoản.** Wheel cũ bỏ lệnh thứ hai
khi hai lệnh đến cùng lúc với phí maker/taker khác nhau. Bản sửa
`2037350` dùng role từ cơ hội đúng mã, side, giá và tuổi tại lần
kiểm risk. Matcher kiểm lại cơ hội thực thi. Sáu ca kiểm có cả
hai thứ tự maker/taker và trường hợp thiếu margin. Replay BB từ
20:00 UTC ngày 18-10 đến 08:01 ngày 19-10-2026 mở một lot short
DOGE và BNB tại cùng clock. Oracle Fraction khớp phí, vị thế, cash,
NAV và **0,00010562 USDT** funding từ bốn bút toán có số tiền khác
0. Cả hai vai trò wheel cho biên nhận giống từng byte sau khi kiểm
cold restore. Kịch bản dùng nến HMD đã nhận và rate settlement đã
công bố, với mark tham chiếu từ trade close đã hoàn tất, depth một
lot và lịch phí khai báo. Clock nhận bill dùng độ trễ của kịch bản
sau mốc fixing lịch sử. [Thất bại trên ELF cũ](../.maturin/causal-execution-v6/receipts/control.log)
· [Replay cùng tài khoản](../.maturin/causal-execution-v6/receipts/direct/bb-funded.json)
· [Cách kiểm giả định](../docs/execution_validation.md#check-orders-and-the-account).

**Đối chiếu G5 đạt theo fixture.** `b567cd4` phát hiện funding bill
trùng revision dưới source ID khác. `6ae1e5f` đối chiếu kiểu dữ liệu
JSON, gồm cờ reduce-only. Bộ so receipt đạt **15 ca**. Với Nautilus
1.230.0 và hai preset G97, bốn ca BNB trước/sau cancel trùng giá, lượng,
role và phí. Hai ca partial có cùng fill đầu `0,20`. Mô hình Nautilus
L1 khớp phần còn lại của rung gần ở một print đi qua giá limit. Mô hình
QuantBT ràng buộc capacity của print vào đúng mức giá nên giữ phần dư
đang chờ. Ghi riêng khác biệt về liquidity và clock khi so từng fill.
[Đối chiếu Nautilus](../.maturin/causal-execution-v5/receipts/g97-nautilus-differential.json)
· [Kiểm công cụ receipt](../.maturin/causal-execution-v6/receipts/g5-types.log).

Manifest HMD đăng lúc 14:25 UTC đã được rà lại qua SDK. Snapshot mới
có cùng **3.905 nến và 10 rate settlement** trong cửa sổ replay BB đã
kiểm, gồm clock và nguồn của từng nến. Kết quả về khoảng mark 1m,
định nghĩa instrument as-of và mốc funding đầu tiên giữ đúng phạm vi
điều kiện bên dưới. [Manifest và coverage](../.maturin/causal-execution-v7/comparison.json)
· [Readback nến](../.maturin/causal-execution-v7/compare-execution-candles.json)
· [Readback funding](../.maturin/causal-execution-v7/bind-latest.json).

| Cổng | Owner và exit còn lại |
|---|---|
| G4 `OPEN_FULL_PERIOD` | Alpha và data ghim mark 1m, instrument as-of, liquidity và coverage funding đúng profile. Manifest HMD đang dùng trả 0 đoạn mark 1m cả năm mã, báo thiếu định nghĩa as-of và công bố rate settlement từ năm 2022. Các preset và phân chia mẫu H01/H02 giữ điều kiện riêng theo frozen manifest. [Coverage hiện hành](../.maturin/causal-execution-v5/receipts/hmd-current-gates.json) |
| G5 `OPEN_RAW_LIFECYCLE` | TS, alpha và OMA đối chiếu cùng intent/profile cho Standalone và Tier-2. G97 đã bàn giao báo cáo và hash của nguồn. Cần chuỗi gốc order/effect/ACK/amend/cancel/fill/fee/bill, snapshot đầu/reconnect/cuối và kết quả producer sau cutover. Sai số NAV `3,09e−11 USDT` trên 2.265 mốc là bằng chứng kế toán khi dùng chung fills và funding. [Hồ sơ G97](../.maturin/causal-execution-v4/receipts/installed/direct/bound-evidence-v2.json) |

**Exit local `PASS_SCOPED`.** Hai vai trò wheel đạt **476 ca mỗi bên**,
gồm sáu ca IOC/FOK mới, và Rust đạt **95 ca**. ELF ứng viên
`ee08bec89504`. Kiểm lại manifest và giữ 151 tệp ở hai lượt sau khi
thu hồi scratch. Tăng **651.026.432 byte** và **6.482 inode** trống.
CI và phát hành vẫn tạm dừng.
[Qualification](../.maturin/causal-execution-v6/qualification.json)
· [Cleanup nguồn](../.maturin/causal-execution-v5/cleanup.json)
· [Cleanup native và installed](../.maturin/causal-execution-v6/cleanup.json).

### C6/C7 · Sổ lệnh ETH và nguồn receipt G97 · 2026-12-11

**NAV cho BB trên native L2.** `909505d` đọc NAV riêng từ cash, vị
thế, mark và FX client đã nhận, dùng đúng ID của callback đang giữ.
Tài khoản trong scope là một tài khoản linear NET và một đồng quote.
Đối chứng đổi mark của mã có vị thế từ 100 lên 200 trước receipt giữ
NAV dùng để sizing ở 20.000. Sau receipt, giá trị đi lên 22.000.
Kiểm tương tự trên route cơ hội khớp mô hình. Bảng tài nguyên MAC đi
qua cổng qualification của MAC. Core mới với ELF cũ đạt ca đọc NAV
trên route cơ hội mô hình. [Ca clock](../tests/q12116/test_bb_native_causal_session.py)
· [Tái hiện trên ELF cũ](../.maturin/causal-execution-v9/receipts/baseline.log).

**Depth đã quan sát cho hai tín hiệu frozen.** Trong tháng book CORE30,
reader HMD trả hai cửa sổ ETH từ 14 thời điểm entry của năm mã. Đọc
58.240 trạng thái gốc và ghim hai trạng thái có hai phía giá ở từng
cửa sổ trước entry và trước cancel. Native dùng năm mức của sổ lệnh
và BB `mode5_sobol_032` với maker timeout 5 phút. Đối chứng IOC dùng
sổ lệnh đã nhận, lần lượt khớp **922/2.484 lot ở 5 mức giá** và
**1.485/1.485 lot ở một mức**. Dời depth sau arrival cho 0 fill.
Ledger đạt phí, cash, NAV, trả reserve và cold restore. Clock của
book là archive push time. Lịch arrival/receipt, định giá từ completed
trade close, phí và quy đổi hợp đồng theo frozen research là giả định
của kịch bản. Ca này kiểm taker IOC trên depth hiển thị.
[HMD depth](../.maturin/causal-execution-v8/receipts/source-books.json)
· [Replay và đối chứng causal](../.maturin/causal-execution-v9/receipts/direct/observed-depth.json).

**Đối chiếu độc lập.** Nautilus 1.230.0 giữ đúng lượng, giá và vai
trò taker ở cả hai IOC. Hai bút toán có phí chính xác `1,029132525`
và `0,001124705 USDT` nằm giữa hai đơn vị hạch toán. QuantBT theo
half-even đã khai báo, Nautilus ghi cao hơn `0,00000001 USDT` ở từng
bút toán. Xác nhận quy tắc fee rounding của profile khi có bill venue.
[Giá, lượng và phí từng fill](../.maturin/causal-execution-v9/receipts/nautilus-depth.json).

**G97 · Truy nguồn.** Đối chiếu SHA gói 16 tệp, hai ZIP và archive
lồng bên trong với chín hash gốc mà G97 trỏ đến. Ba Parquet có tên
`l0_ledger` chứa schema trial, candidate và chỉ số hiệu năng. Chín
hash nguồn TS đều thiếu tệp tương ứng trong archive, gồm manifest,
cuts, ledger, matching và các receipt Demo/refusal. TS có thể dùng export gốc để đối
chiếu prefix hoặc cung cấp một cặp capture đủ vòng đời và provenance
trên lần replay mới. [Đối chiếu tên, schema và SHA](../.maturin/causal-execution-v8/receipts/source-ownership.json).

**Exit local `PASS_SCOPED`.** Đạt 133 ca trên mỗi vai trò wheel,
95 ca Rust và một ca tương thích ELF cũ. Replay BB có funding trước đó
trùng từng byte trên ELF mới. Giữ 111 tệp bằng chứng và thu hồi
**1.045.032.960 byte**, **21.642 inode**. G4 đủ kỳ còn theo cổng H01/H02
và dữ liệu point-in-time. G5 còn chuỗi receipt Paper/venue và reconnect
theo từng preset. CI và phát hành tạm dừng.
[Qualification](../.maturin/causal-execution-v9/qualification.json)
· [Cleanup nguồn](../.maturin/causal-execution-v8/cleanup.json)
· [Cleanup native](../.maturin/causal-execution-v9/cleanup.json).

### C7 · G97 từ receipt native qua khôi phục · 2026-12-11

**Định danh funding correction.** `f6823d2` nối mỗi revision với
receipt logic đầu tiên của bill. Ca hai bill có cùng lượng, clock và
cash bắt được correction trỏ sang bill khác. Hai lane đổi mã bill
vật lý nhưng giữ liên kết logic vẫn khớp. Bản trước lỗi một ca, bản
sửa đạt 16/16. [Trước sửa](../.maturin/causal-execution-v11/receipts/baseline.log)
· [Sau sửa](../.maturin/causal-execution-v11/receipts/qualified.log).

**Ledger và lifecycle trên G97 mô phỏng.** Trên core và ELF của lượt
C6/C7, trích command, effect, fee, clock callback, ledger posting và
snapshot từ native cho Standalone và Tier-2. Mỗi preset được kiểm ở
cả hai chế độ feedback. Chạy liên tục và qua cold checkpoint khớp 11
receipt trong mỗi cặp, gồm snapshot giữa lúc lệnh sibling đang chờ
hủy. Cả hai giữ vị thế short 20 lot. Cancel có hiệu lực ở t15 và
được nhận ở t17. Sổ nhả reserve **0,88/0,63 USDT** và khớp phí maker
**0,04506640/0,04506960 USDT**. Đối chứng chỉ làm mất trạng thái
chờ hủy, giữ nguyên tiền và lượng, báo lệch ngay ở snapshot reconnect.
[Raw capture, checkpoint và oracle](../.maturin/causal-execution-v12/receipts/verified/qualification.json)
· [Import và ELF](../.maturin/causal-execution-v12/receipts/import.json).

**Exit C7 local.** Hai preset và hai chế độ đạt phạm vi mô phỏng.
Lưu 44 tệp và thu hồi **94.404.608 byte** và **1.929 inode**. TS/OMA
còn phải đối chiếu chuỗi gốc của đúng profile, gồm order/effect,
ACK/amend/cancel, fill, fee/bill và snapshot đầu/reconnect/cuối.
G5 vẫn `OPEN_RAW_LIFECYCLE`. [Cleanup](../.maturin/causal-execution-v12/cleanup.json)
· [Đối chiếu hồ sơ nguồn TS](../.maturin/causal-execution-v8/receipts/source-ownership.json).

### C6 · G4 baseline BB 1h trên HMD · 2026-12-11

**Baseline R2 trong phạm vi preset đã bàn giao.** Dùng QuantBT 1.3.0,
native 0.4.5 và source `mode5_sobol_032` đã ghim. Tắt funding theo
đúng cấu hình đối chứng R2. Lấy nến giao dịch 1m từ HMD `0.1.0rc13`,
snapshot `2b5369fb0ddf`. Mỗi mã chạy từ giờ đầy đủ đầu tiên của nguồn
trong cửa sổ yêu cầu đến hết 2026-12-08 UTC. Đọc **15.846.120 phút**
và **264.102 giờ theo instrument**. Toàn bộ 5 taker Rust và 5 hybrid
frozen có fill tape và NAV theo giờ. Readback độc lập tính lại cash từ
từng fill và phí, giữ terminal flat và khớp số giao dịch đóng ở 10/10
lượt. Sai số cash lớn nhất **`4,98e−9 USDT`**.
[Kết quả và SHA từng tape](../.maturin/causal-execution-v10/receipts/baseline/qualification.json)
· [Readback Decimal](../.maturin/causal-execution-v10/receipts/verified-baseline.json)
· [Import origin và ELF](../.maturin/causal-execution-v10/receipts/import.json).

| OKX SWAP | Taker NAV cuối / fills | Hybrid NAV cuối / fills |
|---|---:|---:|
| BTC | 39.459,66 / 570 | 41.071,38 / 585 |
| ETH | 45.835,17 / 546 | 44.608,09 / 589 |
| SOL | 27.592,19 / 596 | 27.383,76 / 706 |
| DOGE | 37.515,64 / 424 | 38.662,82 / 517 |
| BNB | 21.835,26 / 320 | 21.931,08 / 672 |

**Đối chứng giá và clock.** BTC tái lập mốc R2 285 giao dịch đóng,
NAV 39.459,66 USDT. Hai đường OHLC và OLHC có cùng fill tape. Chênh
NAV theo giờ lớn nhất `6,86e−9 USDT`. Với BNB 2026-11-08 22:00 UTC,
giá high vừa chạm stop của short. Cả hai đường giá vào và thoát trong
phút này. Hạ riêng High một tick giữ nguyên entry và dời exit đúng
một phút. Với DOGE 2022-12-05 09:00 UTC, Low xuyên stop sau entry mô
phỏng trên cả hai đường giá. Phép thử khởi động lại đúng tín hiệu BB
trên cửa sổ này tái hiện E04 trong hybrid frozen. Giữ entry, price path
và lịch sử, giảm riêng volume cả phút làm giá stop đổi từ
`0,107159283` xuống `0,106996695`. Route BB native đã kiểm ở các mục
trước dùng depth khả dụng tại cutoff và ghi receipt riêng. Giá và
thứ tự thực thi trên venue vẫn thuộc dữ liệu quan sát ở G5.
[BNB exact touch](../.maturin/causal-execution-v10/receipts/bnb-same-minute.json)
· [DOGE E04](../.maturin/causal-execution-v10/receipts/doge-same-minute.json).

**Đầu vào G4 còn mở.** Manifest công bố lúc 15:00 UTC cho cùng 3.905
nến và 10 rate settlement trong cửa sổ đã kiểm. Mark 1m vẫn thiếu cả
năm mã. Truy vấn quy tắc instrument tại 2026-10-18 tiếp tục thiếu
định nghĩa as-of. Funding bắt đầu từ năm 2022 theo các rate quan sát
được. Có 465 lượt mở vị thế trước rate đầu tiên tính trên 10 lượt
baseline. Thiếu lịch bao phủ, depth và funding để tái lập kinh tế
đủ kỳ của ứng viên causal. Alpha/data còn cần bộ TriCore frozen
4h/6h và hồ sơ nghiên cứu H01/H02 để chạy đủ 15/15 sleeve, tám biến
thể portfolio và Mode 1/4/5 trên đúng điều kiện. G4 giữ
`OPEN_FULL_PERIOD`. [HMD coverage](../.maturin/causal-execution-v10/receipts/hmd-current/coverage.json)
· [Ghim lại rate cửa sổ đã kiểm](../.maturin/causal-execution-v10/receipts/hmd-current/bind-funding.json)
· [Yêu cầu H01/H02](../../../QuantBT_P0_Causal_Portfolio_Execution_Upgrade_Request_v1.0.md#11-validation--acceptance-gates).

**Exit local.** `PASS_AVAILABLE_STANDALONE_FIRST_COMPARISON`. Wall
time 32 phút 12 giây, RSS tối đa 2.445.356 KiB. Thu hồi **679.796.736
byte** và **1.865 inode**, giữ 87 tệp cùng wheel/ELF đã ghim. CI và
phát hành đang tạm dừng. [Timing](../.maturin/causal-execution-v10/receipts/full.time)
· [Cleanup](../.maturin/causal-execution-v10/cleanup.json).

### C6/C7 · So ứng viên trên hai nến lịch sử và rà receipt TS · 2026-12-11

**Ứng viên BB native intents.** Ghim wheel core 1.4.0/native 0.4.6
và ELF đã kiểm ở lượt depth. Tính lại tín hiệu đóng băng từ prefix
1h và khớp event source của cả hai cửa sổ. Mỗi cửa sổ giữ 65 nến HMD
đã quan sát và receipt khi nến hoàn tất. Dùng tài khoản khởi động
20.000 USDT, risk 0,8%, cùng đơn vị đã ghi trong nghiên cứu cũ.
Khả năng maker, quote nội phút và IOC là kịch bản mô hình có clock
riêng. Mark là giá đóng của nến giao dịch đã nhận. Funding tắt.
Lượt đầu gặp guard phiên bản 1.3.0 của alpha gốc. Lượt đạt dùng bộ
đọc đồ thị tín hiệu đã ghim, config và tham số lot/giá frozen.
[Qualification và các input](../.maturin/causal-execution-v13/receipts/paired-2.json)
· [Biên nhận guard](../.maturin/causal-execution-v13/receipts/paired-1.log).

| Ca và đối chứng | Kết quả trên hai đường giá |
|---|---|
| DOGE 2022-12-05 09:00 UTC | Fill maker **95.808 lot tại 0,10883**. Sau khi nhận quote Low, IOC reduce-only khớp **0,10705** ở clock mô hình tương ứng. Thay tổng turnover tại seal giữ nguyên lệnh, giá collar, receipt, phí, cash và NAV. Bỏ cơ hội maker cho 0 fill và 0 lệnh thoát, với reserve của GTC đang chờ. |
| BNB 2026-11-08 22:00 UTC | Lệnh passive mở short **49,23 BNB tại 679,89**, đặt mốc stop **683,14**. High lịch sử **683,00** giữ vị thế. Nâng riêng High đến **683,14** khớp giảm toàn bộ ở quote bảo vệ. Baseline native vào short taker tại **679,75**, nên có mốc stop **683,00**. |

Cả bốn ca gốc khớp toàn bộ command, fill, fee, snapshot và NAV khi
cold restore sau receipt entry. Oracle Fraction kiểm phí theo role,
cash, số lot và định giá cuối. Kết quả dùng cùng nến và tín hiệu với
baseline. Clock, thanh khoản mô hình và cách vào passive là các giả
định của ứng viên. Phần H01/H02 đủ kỳ vẫn `OPEN_FULL_PERIOD`.
[Checkpoint và đối chứng](../.maturin/causal-execution-v13/receipts/paired-2.json).

**G5 · Truy tìm bản nguồn trong repo.** So chín SHA gốc với 3.985
tệp có tên phù hợp ở repo, gồm evidence ignored và các worktree
nằm trong workspace. Xử lý đủ danh sách ứng viên, đọc 11.501.349
byte. Kết quả 0/9 hash trùng. Kế thừa phép đọc thành viên bên trong
ZIP của lượt trước. TS/OMA còn cần export gốc của hai preset cùng
profile và snapshot reconnect. G5 giữ `OPEN_RAW_LIFECYCLE`.
[Phạm vi truy tìm và SHA](../.maturin/causal-execution-v13/receipts/g97-lookup.json).

**Exit local.** Giữ 29 tệp và thu hồi **94.408.704 byte** và
**1.929 inode**. Candidate thực thi giữ cùng source và exact artifact
của lượt depth. CI và phát hành đang tạm dừng.
[Cleanup](../.maturin/causal-execution-v13/cleanup.json).

### C6 · Funding settlement và lượng tại fixing của BB 1h · 2026-12-11

Đọc **25.766 rate settlement** HMD cho năm mã trong các khoảng
baseline 1h và đối chiếu lại toàn bộ dòng với manifest **15:55:32
UTC**. Rate, event key, clock và provenance giữ nguyên. Có **5.611**
mốc nguồn lệch mốc đầu giờ. HMD phân loại các dòng là settlement đã
quan sát và timestamp khả dụng là giả định theo thời điểm sự kiện.
Truy vấn vượt lịch dữ liệu bị từ chối trên cả năm mã. Mark 1m vẫn
thiếu và truy vấn instrument as-of vẫn trả thiếu định nghĩa.
[Từng rate và coverage](../.maturin/causal-execution-v14/receipts/settlement-2.json)
· [Đối chiếu manifest mới](../.maturin/causal-execution-v14/receipts/rebound-1555.json).

Ghép đúng hash 10 fill tape baseline, dùng lot grid frozen. Trong
**51.532** cặp rate và tape, xác định được **48.906** mốc flat và
**2.315** mốc có vị thế ổn định suốt phút fixing. Còn **311** cặp
có fill trong phút fixing, tương ứng **177** sự kiện theo mã và
clock. Rate của cả 311 cặp này khác 0. Biên nhận giữ lượng trước
phút và lượng sau từng fill theo thứ tự tape để đối chiếu khi có
clock chi tiết. [Bảng cutoff và hash fill tape](../.maturin/causal-execution-v14/receipts/settlement-2.json).

**Đối chứng native BNB.** Dùng rate HMD tại **2023-01-12 00:00:13
UTC** và fill mua **53,655 BNB** từ tape baseline. Hai kịch bản
đặt cùng fill trước và sau fixing 1 ns, với giá đóng nến giao dịch
trước đó **284,79** làm tham chiếu cho oracle. Native giữ cùng vị
thế cuối. Lượng chịu funding lần lượt là **53,655 BNB** và **0**,
bút toán **+3,43128751 USDT** và **0**. Cả hai giữ kết quả khi gửi
lại đúng ID và cold restore trước lúc booking. Lượt đầu ghi nhận
manifest vừa đổi. Lượt đạt ghim snapshot nến gốc bằng SDK.
[Native receipt](../.maturin/causal-execution-v14/receipts/native-2.json)
· [Log lượt đầu](../.maturin/causal-execution-v14/receipts/native-1.log).

**Exit local.** Đã ghim rate và điều kiện xác định entitlement.
G4 đủ kỳ vẫn cần mark, instrument và liquidity theo profile, clock
fill/fixing theo nguồn, coverage funding còn thiếu và hồ sơ H01/H02.
G5 còn export TS gốc. Giữ 53 tệp và thu hồi **94.404.608 byte**,
**1.929 inode**. CI và phát hành đang tạm dừng.
[Cleanup](../.maturin/causal-execution-v14/cleanup.json).

### C7 · Receipt nhiều instrument trên cùng tài khoản · 2026-12-11

Standalone và Tier-2 trong báo cáo G97 có giao dịch trên năm mã.
So theo một capture của tài khoản giữ được trật tự nhận fill giữa
các mã và snapshot cash chung qua reconnect. `facts.instrument` giữ
phạm vi ID lệnh, trade và bill. `facts.order_key` giữ định danh
logic của lệnh trong cả tài khoản. Phiên bản capture v1 vẫn đọc
được các tape một mã dùng phạm vi ngầm định.
[Hướng dẫn chuẩn hóa](../docs/execution_validation.md#compare-a-simulation-with-paper-demo-or-live-evidence).

**Exit local.** Lượt trước sửa có 6 ca lỗi và 18 ca đạt. Bản sửa
đạt **24/24 ca** và đọc lại **4 cặp G97** một mã đã niêm phong.
Capture hai mã có thể dùng lại ID cục bộ giữa hai phạm vi, vẫn
phân định duplicate trade trong cùng mã và nối correction vào đúng
bill. Ca đổi thứ tự hai fill ở cùng mốc nhận báo sai tại fill đầu.
Ca amend thiếu `order_id` báo sai so với receipt có ID, dù trạng thái
tài khoản trùng. Amend gắn nhầm mã hoặc trộn receipt thiếu instrument
trong capture đã khai phạm vi bị từ chối.
[Trước sửa](../.maturin/causal-execution-v15/receipts/before.log)
· [Sau sửa](../.maturin/causal-execution-v15/receipts/after.log)
· [Readback G97](../.maturin/causal-execution-v15/receipts/retained-g97-readback.json).

G5 giữ `OPEN_RAW_LIFECYCLE` cho đối chiếu lịch sử hai preset trong
G97. Một trace đủ dữ kiện theo đúng profile có thể dùng cho đối
chiếu mới. Lượt này giữ 15 tệp và thu hồi hai thư mục scratch rỗng.
[Cleanup](../.maturin/causal-execution-v15/cleanup.json).

### G0–G3 · Xác nhận nghiệp vụ engine · 2026-12-11

**PASS_LOCAL_SCOPED.** Trên ứng viên `b7dd307`, đã đạt 222 ca riêng
biệt trong 10 tệp. Kiểm BB native intents, kích hoạt protection, thứ
tự khớp theo từng đường giá, cancel/amend, TIF, quyền dùng depth,
reserve, funding tại fixing, phân bổ rủi ro, receipt và restore. Lượt
đầu đạt 156 ca và dừng ở bước thiết lập 66 ca chronology do thiếu
đường dẫn lưu capture. Lượt chạy lại đúng 66 ca đạt và lưu 65 capture
tài khoản. [Biên nhận và artifact](../.maturin/causal-execution-v16/qualification.json)
· [Roster](../.maturin/causal-execution-v16/receipts/roster.txt)
· [Lượt đầu](../.maturin/causal-execution-v16/receipts/core.xml)
· [Chronology](../.maturin/causal-execution-v16/receipts/chronology.xml).

Dùng lại core wheel đã nghiệm thu ở hai vai trò với cùng ELF. Mã
engine và pipeline đóng gói trùng nguồn của ứng viên artifact; bộ
đối chiếu receipt đã được kiểm ở phiên bản hiện tại. H01/H02 và
coverage HMD đủ kỳ thuộc kết quả nghiên cứu G4. Trace thực thuộc
claim parity G5 tương ứng. Hướng dẫn chấm hành vi đã cập nhật cho
agent và người dùng. [Hai vai trò installed](../.maturin/causal-execution-v9/qualification.json)
· [Hướng dẫn kiểm hành vi](../docs/execution_validation.md#compare-a-simulation-with-paper-demo-or-live-evidence).

### Kiểm định giả định từ intrabar đến dữ liệu vĩ mô · 2026-12-11

**OHLC và OLHC là hai kịch bản.** Cách đọc “bounds” ở §4.3 của yêu
cầu gốc dễ dẫn đến kết luận sai cho limit, bracket, trailing và các
lệnh phụ thuộc đường giá. Với BUY LIMIT 99, TP 105, SL 98 và nến
`100/106/97/101`, V4 Python và Rust đều vào 99 rồi thoát SL 98 trên
cả hai đường, NAV **998,803** sau phí. NautilusTrader replay quote
`100 → 99 → 105 → 106 → 97 → 101` khớp TP 105, NAV **1.005,796** với
cùng phí. Đường này cũng đạt High trước Low. Khi cần chấm mức độ
nhạy, giữ kết quả theo từng kịch bản và kiểm thêm các lần đổi hướng
có thể làm đổi hiệu lực lệnh. Muốn công bố biên PnL, phải định nghĩa
tập đường giá và chứng minh biên trong tập đó.
[Yêu cầu gốc §4.3](../../../QuantBT_P0_Causal_Portfolio_Execution_Upgrade_Request_v1.0.md#43-resolution-and-ambiguity-policies)
· [Đối chứng long/short](../.maturin/causal-execution-v17/receipts/path-oracle.json).

Khi chuyển chiến lược từ TradingView, ghi lại chế độ tính lại, thời
điểm lệnh đủ điều kiện, kiểm limit theo touch hay xuyên một số tick,
và phần vị thế mà từng exit đã giữ. Tách tín hiệu dùng nến tổng hợp
khỏi giá thực thi. Các lựa chọn đó có thể đổi fill ngay cả khi hai
engine chạy cùng mã và khung thời gian.
[TradingView Strategies](https://www.tradingview.com/pine-script-docs/concepts/strategies/).

| Phạm vi | Cách chấm và kết quả |
|---|---|
| Giá, khoảng gap và quyền khớp | TradingView mặc định giả lập đường theo khoảng cách từ Open đến hai cực trị và có thể dùng dữ liệu nhỏ hơn với Bar Magnifier. NautilusTrader hỗ trợ bar giả lập và tape quote/trade theo thứ tự. Chỉ ghép từng fill khi hai bên có cùng giả định về event, loại book, tick, depth, latency, vai trò phí và TIF. Trong **sáu ca chung** dùng cùng geometry, quote đủ depth và phí hằng, QuantBT và NautilusTrader 1.230.0 đều khớp oracle Decimal về fill, lượng, phí và số dư khi phẳng. Gap qua stop 98 khớp 95 trong ca long. Một stop cắt tại 98 trên đoạn giá liên tục có thể khớp 97 trên tape rời rạc có quote đầu tiên sau trigger tại 97. [TradingView Strategies](https://www.tradingview.com/pine-script-docs/concepts/strategies/#broker-emulator) · [NautilusTrader Matching](https://nautilustrader.io/docs/latest/concepts/backtesting/fill-prices-and-matching/) · [Biên nhận](../.maturin/causal-execution-v17/receipts/path-oracle.json) |
| Tick và nguồn giá ở adapter Nautilus V1/V2 | **Tái hiện trước sửa.** Cả hai dựng quote **105,0** từ High **104,99** với tick **0,1**, làm TP khớp và đưa NAV từ **1.000,982** ở ca miss trên lưới lên **1.004,961**. Low **98,01** dựng quote **98,0** làm SL khớp và NAV còn **997,96436**. V4 Python/Rust giữ vị thế ở cả hai giá raw chưa chạm. Mốc giờ tương đương UTC/ms và US/Eastern/ms qua endpoint công khai cho cùng fill. [Đối chứng tick và clock](../.maturin/causal-execution-v17/receipts/edge-oracle.json) · [Kết quả sửa](#ràng-buộc-tick-và-kiểm-đường-giá-khả-dĩ--2026-12-11) |
| Lifecycle và hạch toán | **266 ca** ở nhóm khớp lệnh, bracket, partial, TIF, amend/cancel, receipt và basket. **404 ca** ở nhóm risk, sizing, portfolio, ledger, cutoff feature và cách đọc kết quả. **230 ca** ở nhóm trailing, TWAP/chase, grid, funding, margin và deadline WFO. Khóa giá trigger theo nguồn Last/Mark/Index và clock riêng. Tách giá khớp từ depth, phí theo vai trò, còn lại sau partial và cash sau posting. Kết luận về queue hoặc margin venue cần bằng chứng của đúng profile. [NautilusTrader Execution Flow](https://nautilustrader.io/docs/latest/concepts/backtesting/execution-flow/) · [Accounts and Margin](https://nautilustrader.io/docs/latest/concepts/backtesting/accounts-and-margin/) · [Tổng hợp](../.maturin/causal-execution-v17/review.json) |
| HTF, regime và vĩ mô | Dùng bar đã FINAL và nhận đúng cutoff cùng vintage chỉ báo. Phân biệt kỳ quan sát, lần công bố, revision, clock nhận, lịch phiên và universe theo thời điểm. Trên native session, dời receipt của HTF hoặc revision vĩ mô **1 ns** qua quyết định t14 làm lệnh chuyển sang t18. Đổi giá trị revision chưa nhận giữ nguyên toàn bộ prefix đến t14. Ba ca mở 1 lot cho NAV **19.999,90**, ca điều kiện không đạt giữ **20.000**. Fold WFO giữ train/selection trước OOS và được kiểm khi nối hậu đoạn. [TradingView HTF](https://www.tradingview.com/pine-script-docs/concepts/other-timeframes-and-data/#avoiding-repainting) · [ALFRED vintages](https://fred.stlouisfed.org/docs/api/fred/realtime_period.html) · [Đối chứng native](../.maturin/causal-execution-v17/receipts/macro-oracle.json) |

Nghiệm thu local hoàn tất trên `1391caa` với đúng wheel và ELF đã
ghim. Hai lượt probe đầu cho thấy lỗi ở harness do tên thuộc tính
trùng phương thức NautilusTrader và do giả định vị thế rỗng phải có
một ô zero. Các lượt sửa harness đã đạt và giữ bằng chứng trước sửa.
Lượt này cập nhật hướng dẫn theo kết quả và làm cơ sở cho phép sửa
giá thực thi ở mục tiếp theo.
[Artifact và test](../.maturin/causal-execution-v17/review.json)
· [Cleanup](../.maturin/causal-execution-v17/cleanup.json).

### Ràng buộc tick và kiểm đường giá khả dĩ · 2026-12-11

**Giá gốc V1/V2.** Profile mặc định `price_grid_policy="strict"`
từ chối đỉnh giá thực thi ngoài tick trước khi tạo native account.
Giá limit/trigger sai tick bị từ chối ở đúng command. Trước sửa, cả
12 ca long/short và PLACE/AMEND/REPLACE đổi giá yêu cầu **99,99** hoặc
**100,01** thành **100**, rồi khớp ở giá đó. Sau sửa, AMEND/REPLACE
bị từ chối vẫn để lệnh trước khớp ở **90/110** khi giá chạm. Phiên
kiểm có cả miss một tick, touch, xuyên mức, gap stop và UTC tương
đương dưới hai độ phân giải. [Đối chứng trước sửa](../.maturin/causal-execution-v18/receipts/original-command-price.json)
· [Roster hồi quy giá](../tests/q12116/test_nautilus_price_grid.py).

**Chiếu giá có khai báo.** `price_grid_policy="round_to_tick"` dùng
chung một giá native đã mã hóa cho quote, book, mark và replay.
Audit/standard giữ từng đỉnh giá đổi cùng giá nguồn, giá hiệu lực
và tick. Lifecycle lưu giá yêu cầu và giá hiệu lực của lệnh đã
chiếu. Score giữ bộ đếm. TP/SL sinh từ VWAP của actual fills giữ
giá tính và giá native trong receipt submit.
[Cách dùng profile](../docs/nautilus_backend.md)
· [Source binding](../src/quantbt/adapters/nautilus/price_grid.py).

**Giới hạn của bằng chứng đường giá.** Oracle đã duyệt **97 trạng
thái** bước một tick của fixture một limit đang chờ, một lot và bracket
kích hoạt ngay. Khi ép High trước Low vẫn có **79 trạng thái**, và
cả hai lối thoát TP/SL vẫn khả dĩ. V4/V5 Python/Rust cho cùng SL ở
hai đường chuẩn. Biên nhận so sánh BAR1M ghi khoảng NAV/PnL trong
các đường đã thử và `pnl_bounds_established=False` ở cả hai chế độ
feedback. Report OHLCV cũng gắn cờ này. Kiểm lại tám tape quote
độc lập bằng NautilusTrader 1.230.0, gồm hai đường có lần đổi hướng
trước khi chạm cực trị và các ca stop qua gap.
[Đối chứng hữu hạn](../.maturin/causal-execution-v18/qualification.json)
· [Quote replay](../.maturin/causal-execution-v18/receipts/direct/ordered-quote-oracle.json).

**Exit `PASS_LOCAL_SCOPED`.** 1.071 ca mỗi wheel, hai core wheel
trùng byte và cùng ELF. Lượt thử source đầu bắt lỗi ở phép cộng
Decimal với float và kiểm chuỗi hiển thị giá trong oracle. Đã sửa
oracle, chạy source đạt 129 ca, rồi chạy lại cả hai vai trò.
Thu hồi **392.527.872 byte** và **17.460 inode**, giữ 67 tệp.
[Trước sửa oracle](../.maturin/causal-execution-v18/receipts/initial.xml)
· [Sau sửa oracle](../.maturin/causal-execution-v18/receipts/corrected.xml)
· [Cleanup](../.maturin/causal-execution-v18/cleanup.json).

### Đối chiếu event-driven với OKX và NautilusTrader · 2026-12-11

**Hợp đồng đối chiếu.** Chạy `event_driven()` trên native currency
và NautilusTrader 1.230.0 trên cùng tape L2 có delta sổ lệnh, trade
và lệnh theo lịch. Khóa tick, lot, lượng đứng trước tại giá, giá
limit, vai trò phí và số dư đầu phiên. Oracle Decimal kiểm từng
fill và bút toán. Mô hình dùng `ts_init` của tape NautilusTrader
làm mốc sàn mô phỏng có thể dùng dữ liệu. QuantBT giữ clock nhận
của client riêng. Sàn mô phỏng có thể dùng depth từ t11, còn chiến
lược chỉ được đọc depth khi nhận ở t13. Kiểm riêng nguồn Last,
Mark, Index và quyền thực thi trong roster hồi quy.
[NautilusTrader execution flow](https://nautilustrader.io/docs/latest/concepts/backtesting/execution-flow/)
· [Clock dữ liệu](https://nautilustrader.io/docs/latest/concepts/data/)
· [OKX algo order](https://app.okx.com/docs-v5/en/#order-book-trading-algo-trading-post-place-algo-order).

| Trường hợp | Oracle và kết quả |
|---|---|
| TIF và quyền dùng depth | IOC 6 lot khớp **2 @100 và 3 @101**, phí **1,006**, hủy 1 lot dư. FOK 5 lot khớp đủ. Post-only đang cắt giá bị chặn và IOC sau vẫn dùng đủ 5 lot. IOC tại t8 gặp depth chưa khả dụng và khớp 0. IOC theo lịch tại t12 khớp **3 @101** ở cả hai engine. |
| Fill quanh cancel | Với cả BUY và SELL, partial 2 lot tại t9 vẫn được ghi, cancel có hiệu lực t10, fill đến client t12 và receipt cancel đến t13. Trade sau hiệu lực cancel khớp 0. Nếu trade cùng t10, QuantBT xử lý cancel trước và khớp 0, còn NautilusTrader xử lý trade trước và khớp 2 lot. Khi timestamp bị hòa, dùng sequence nếu nguồn có ghi, hoặc giữ kết quả theo thứ tự đã giả định. |
| FOK hụt và IOC ngay sau | FOK 6 gặp 5 lot đủ giá, cả hai hủy với fill 0. QuantBT để IOC sau khớp đủ 5 lot. NautilusTrader 1.230.0 thấy 0 lot vì trừ lượng khớp dự kiến trước khi chặn FOK thiếu size. Phép chẩn đoán riêng tắt `liquidity_consumption` và IOC NautilusTrader khớp đủ 5. Chấm ca này theo oracle bảo toàn depth trên book cố định. [OKX FOK và IOC](https://www.okx.com/en-gb/help/x-basic-order-types) · [Mã NautilusTrader 1.230.0](https://github.com/nautechsystems/nautilus_trader/blob/v1.230.0/nautilus_trader/backtest/engine.pyx). |
| Snapshot lặp cùng mức giá và lượng | QuantBT giữ lượng đã khớp trên sổ mô phỏng, tổng fill **5 lot**. NautilusTrader làm mới lượng sau snapshot, tổng fill **10 lot**. Muốn so fill trực tiếp, hai bên cần cùng quy tắc làm mới depth. Heartbeat OKX có mảng cập nhật rỗng và sequence giữ nguyên, nên lượng trên sổ giữ nguyên. [OKX order book](https://app.okx.com/docs-v5/en/#order-book-trading-market-data-ws-order-book-channel). |

**Sửa đọc receipt amend.** Với lệnh cũ 4 lot và yêu cầu giảm về 3,
nguồn cũ có thể nhận `FILLED 2`, `FILLED 5` hoặc `CANCELED 5`.
Adapter kiểm tổng fill và leaves theo hai lượng đã cấp quyền, kiểm
`WORKING` theo tổng và revision mới, rồi kiểm riêng điều kiện
`FILLED` của từng venue. Giữ được ca fill đủ 4 trước khi amend có
hiệu lực và ca fill đủ 3 sau khi sửa. Với lệnh đã fill 2, yêu cầu
tổng 2 và cumulative đạt 3 trước hiệu lực, OKX cho `FILLED 3`
còn Binance USDⓈ-M cho `CANCELED` với cùng cumulative 3.
`REQUEST_ACCEPTED` giữ nghĩa ACK và hiệu lực chỉ khả dụng từ
receipt. [OKX amend](https://app.okx.com/docs-v5/en/#order-book-trading-trade-post-amend-order)
· [OKX order channel](https://app.okx.com/docs-v5/en/#order-book-trading-trade-ws-order-channel)
· [Binance USDⓈ-M modify](https://developers.binance.com/docs/derivatives/usds-margined-futures/trade/rest-api/Modify-Order)
· [Source](../src/quantbt/adapters/venue_order_effects.py).

**Exit `PASS_LOCAL_SCOPED`.** Hai engine cùng đạt oracle ở **8/12
ca**. Bốn ca còn lại tái hiện đúng các khác biệt trong bảng. Sửa
harness tách delta L2 thành nhóm input riêng để NautilusTrader giữ
đúng loại feed. Giữ cả lượt lỗi harness và lượt phát hiện FOK.
Trên wheel cũ, **12/26** ca amend mới bắt được effect sai được
nhận. Source đã sửa đạt **238/238** với đúng native ELF đã ghim,
bao gồm 26 ca amend mới. Replay event dùng wheel đã ghim tại
`35025c4`. Phần sửa adapter được xác nhận qua import source và
hash ELF.
[Replay 12 ca](../.maturin/causal-execution-v19/receipts/event-final.json)
· [Amend trước sửa](../.maturin/causal-execution-v19/amend-authority/receipts/amend-baseline.xml)
· [Hồi quy sau sửa](../.maturin/causal-execution-v19/amend-authority/receipts/source.xml)
· [Hướng dẫn sử dụng](../docs/execution_validation.md#compare-event-driven-execution-on-the-same-book).

Bằng chứng nghiệm thu gắn với tape và phiên bản nêu trên. Phần
khác biệt về thứ tự khi clock hòa, làm mới depth và FOK của bản
tham chiếu được ghi để chọn oracle cho từng kịch bản. Hai lượt
cleanup tăng lần lượt **47.554.560** và **47.202.304 byte** trống.
[Cleanup replay](../.maturin/causal-execution-v19/cleanup.json)
· [Cleanup amend](../.maturin/causal-execution-v19/amend-authority/cleanup.json).
