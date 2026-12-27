# QuantBT · Rà soát backtest và matching core

## Goal và nền

Goal `quantbt-backtest-execution-audit` nghiệm thu từng đường chạy mô
phỏng công khai và sửa các sai lệch có phản chứng. Worktree
`feat/causal-execution-conformance` bắt đầu tại
`ce61ec90d65b51b88813e175779aad4d3a4893cd`, tree
`951cde15c864be544f1faa0958f8d05e4d0f6502`. Baseline phát hành là
`v1.3.0` khi cần kiểm tương thích. Mỗi test gắn với hợp đồng thực
thi, profile và đúng artifact mà nó đã chạy.
[Checkpoint P0](QUANTBT_CAUSAL_PORTFOLIO_EXECUTION_CONFORMANCE_V1_VI.md#đối-chiếu-event-driven-với-okx-và-nautilustrader--2026-12-11)
· [Kiến trúc và owner](../docs/architecture/execution-plan.md).

Census bắt đầu từ 51 phương thức public của `QuantBTEndpoint`
và các entry point engine tương thích được export từ `quantbt`.
Mỗi method có đường chạy hoặc chức năng chuẩn bị, discovery, đọc lại
tương ứng. Các biến thể backend và profile có kinh tế hoặc quyền
truy cập khác nhau có hàng kiểm riêng. Dùng code dispatch, tài liệu,
registry và kết quả probe để phân biệt route thực chạy với giới hạn
được công bố. `alpha_portfolio()` là phần thêm so với census
NEXT-07 có 50 phương thức.
[Endpoint](../docs/endpoint.md)
· [Capability native](../docs/native/capabilities.md)
· [Product registry](../docs/contracts/generated_product_compatibility.md).

Q121 sở hữu tính kinh tế của matcher, accounting và public adapter.
OMA sở hữu quy tắc order effect, margin theo profile và clock BAR1M.
MAC sở hữu phân bổ alpha, portfolio và quyền dùng ledger chung. RI
sở hữu phần đọc outcome, cutoff và attribution cho research. Lần
theo các owner này khi sửa một contract có nhiều caller. Đối chiếu
refs và handoff trước mỗi sửa đổi dùng chung. Nền hiện chứa các
checkpoint Q121 `95d4679`, RI `3000958`, OMA `26aaa56` và NEXT-07
`d05872d`. MAC `bcf5a33` có mục riêng trong `implement.md`.
[Handoff Q121](../docs/upgrades/q121-16/Q121_CONVERGENCE_HANDOFF.md)
· [Handoff RI](../docs/upgrades/ri/RI_CONVERGENCE_HANDOFF.md)
· [Handoff OMA](QUANTBT_PARALLEL_OMA_HANDOFF_V1_2_VI.md).

## Thứ tự và điều kiện hoàn thành

| Phase | Phạm vi | Điều kiện hoàn thành |
|---|---|---|
| **AUD-00 · Census** | Phương thức public, engine tương thích, backend, profile, preparation và report. Chốt điểm giao và artifact baseline. | Mỗi method gắn được owner, symbol, hợp đồng, phase kiểm, bằng chứng đã có và lỗ hổng cần test. Đối chiếu census với docs và registry. |
| **AUD-01 · Dữ liệu và clock** | Signal, target, bar, volume, mark/FX, calendar, HMD và cache. Kiểm direct/prepared, sparse/duplicate, timezone, timestamp thiếu và quan sát đến muộn. | Oracle theo instant và availability. Đổi ordering của bản ghi tương đương giữ nguyên kết quả. Đổi tương lai giữ nguyên prefix. Giá carry giữ đúng vai trò định giá. Clock sai bị chặn hoặc xử lý theo hợp đồng tương thích. |
| **AUD-02 · Matching và vòng đời** | Explicit Orders V1/V2, V4 next-open, V5 close ingress, intrabar reference/Numba/Rust, BAR1M opt-in và Nautilus Candle/Event. Kiểm MARKET, LIMIT, conditional, trailing, GTC/GTD, IOC, FOK, post-only, OCO, bracket, amend/cancel/replace và chase. | Oracle có lần chạm thật, miss, gap và trường hợp entry/TP/SL cùng bar. Kiểm race, partial, depth không âm, không khớp trước ingress, sizing child theo fill và quyền sinh receipt. Cùng semantics thì đối chiếu Python/Rust hoặc Nautilus event-driven. Lưu path và tie policy với kết quả. |
| **AUD-03 · Accounting và risk** | Native currency, replay và kế toán legacy. Cash, mark, multiplier, lot/tick, fee/rebate, reserve/debt, FX, funding, expiry, margin, liquidation, one-way/hedge; warm/cold/reconnect theo hợp đồng mô hình. | Oracle Decimal hoặc số nguyên cho mỗi fill/posting. Kiểm conservation, admission ở ngưỡng, funding entitlement, rollback, duplicate/correction và restore ở trước và sau mốc có hiệu lực. Dùng quy tắc OKX chính thức, Binance cho profile được chọn. |
| **AUD-04 · Route chiến lược và account chung** | pct_equity, signal_notional, DCA/grid, basket, arbitrage, portfolio, alpha_portfolio, options, Nautilus và engine tương thích. | Kiểm scalar đối chứng, sizing, giới hạn vốn, package/atomicity, chân thiếu data, attribution, thêm/bớt mã, thứ tự tie, options settlement và giới hạn từng route. Chạy lát cắt alpha đã cung cấp khi đủ đầu vào để kiểm hợp đồng. |
| **AUD-05 · WFO và readback** | Walk-forward/train-test, chuẩn bị reactive, execution metrics, audit, reports, export, APF/RI đọc kết quả. | Kiểm cùng economics qua result levels và readback. Oracle cutoff, purge, reset account/RNG, fills/fees chi tiết, rồi nối OOS. Biến đổi dữ liệu chưa đến giữ nguyên quyết định, metric và selection đã nhận. |
| **AUD-06 · Phản chứng cuối** | Rerun ma trận bị tác động trên ứng viên cuối và thử lịch, seed hoặc thứ tự receipt khác. | Census đủ hàng có disposition. Các lỗi tái hiện trong phạm vi có regression qua public entry và owner. Phiên bản cài local chạy hai vai trò core với ELF đúng provenance. Chuỗi kết quả và cleanup đã ghim. Nếu xuất hiện lỗi mới thì mở lại các hàng phụ thuộc và chạy lại trên ứng viên kế tiếp. |

Guide chi tiết hiện hành tiếp tục định nghĩa semantics của từng
route. Đối chiếu source và sửa theo ownership trước khi thêm luật.
Điều kiện nghiệm thu venue quan sát và tái lập một nghiên cứu cụ thể
áp dụng theo claim tương ứng. Hosted CI và phát hành đang tạm dừng.
[Q121 V1.4](QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md)
· [OMA V1.2](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md)
· [BAR1M và pool](QUANTBT_HEDGE_POOL_BAR1M_PORTFOLIO_MARGIN_GUIDE_VI.md)
· [MAC P00](implement.md#mac-v05-p00)
· [WFO và cutoff](../docs/adr/ADR-RP-005-wfo-optimizer-schedules.md).

## Vòng kiểm lỗi và bằng chứng

1. Ghim input, cutoff, thứ tự sự kiện, source, resolved route,
   wheel/ELF và phiên bản oracle. Ghi cả phép so sánh đã kế thừa
   cùng điều kiện sử dụng lại.
2. Chạy ca dương, ca một bước sát biên và ít nhất một phản chứng
   theo rủi ro của hàng. Luân phiên giá trị tương lai, đổi dấu,
   hoán vị dòng, đổi đơn vị tương đương, missing event, partial và
   restore. Đối chiếu bằng Decimal/số nguyên hoặc replay thương
   mại đã có cùng semantics. Dùng quy tắc nguồn sàn để xử lý khi
   hai engine mô phỏng khác giả định.
3. Khi lệch, giữ trace nhỏ nhất qua public entry, kỳ vọng độc lập,
   kết quả trước sửa và điểm đầu tiên đổi trong chain intent,
   match, posting, receipt hoặc report. Sửa tại owner. Chạy lại
   oracle và mọi caller có dùng cùng phần sửa.
4. Ghi từng phát hiện với ID, mức ảnh hưởng, route, owner, trace,
   commit, kiểm trước/sau và trạng thái. Một giới hạn hợp đồng
   có ca từ chối rõ. Khoảng trống evidence hoặc lỗi môi trường
   có lý do, ảnh hưởng và phép kiểm đóng cụ thể. Sau khi sửa, thử
   một biến thể khác trước khi đóng hàng.

Mỗi lượt dùng một worker trong `primus-build`, 3 CPU và 6–8 GiB RAM.
Ghi ngân sách theo lượt và giữ 5 GiB cùng 100.000 inode dự phòng.
Ưu tiên dùng lại đúng wheel, sdist, ELF và nguồn đã ghim. Giữ test
log, JUnit, dữ liệu có quyền dùng, source và artifact. Kiểm lsof,
hash và số byte/inode trước khi loại scratch riêng đã ngừng dùng.
Đối với HMD, dùng SDK với manifest và truy vấn giới hạn theo lát cắt
đã ghim. [Runbook cleanup](../docs/BUILD_TEST_CLEANUP.md)
· [Hướng dẫn kiểm giả định](../docs/execution_validation.md).

## AUD-01 · Chuỗi thưa và đồng hồ của từng hàng nến

| Phát hiện | Trace và cách đóng |
|---|---|
| **AUD-01.1 · Q121/MAC** | Chỉ đảo thứ tự tín hiệu thưa đã đưa fill từ **1 @120** sang **1,2 @100**, NAV từ **1.000** lên **1.024**. Tái hiện ở signal, prepared, native event, pct_equity, portfolio, basket, stat-arb và các đường Nautilus đã thử. Hedge ratio tương lai làm chân short của stat-arb đổi từ **−1,125** sang **−1,63636** trước giờ hiệu lực. Chủ căn chỉnh as-of sắp xếp theo instant trước khi giữ mẫu gần nhất. Kiểm cả chuỗi giảm dần và thứ tự không đơn điệu. |
| **AUD-01.2 · Q121** | Đảo cả hàng nến tại `BacktestEngineV2` trực tiếp làm NAV **1.000 → 980** trên native vectorized và native event. Nến đã giữ timestamp riêng bị gán lại theo lịch được sắp trước. Dùng cùng chuẩn hóa OHLCV với facade, sắp hàng đính kèm clock, giữ Open và volume của đúng nến, rồi kiểm calendar tường minh và ca timezone tương đương. Kiểm làm việc với index vị trí, index có nhãn và từ chối override lệch **1 ns**. |

**Kết quả `PASS_LOCAL_SCOPED` cho hai phát hiện.** 19 đường chạy
cho kết quả sai trên wheel nền. Sau sửa **21/21** ca thay thứ tự
khớp oracle, gồm hai ca Nautilus vốn đã bất biến. Public basket
vẫn từ chối hedge ratio theo hợp đồng factory. **589/589** hồi
quy, trong đó có 29 ca literal mới, trên source hiện tại và cùng
native ELF `19792fc2926f`. Giữ các lượt fixture lỗi về cấu hình
stat-arb, tham số factory và tên cột vị thế trước khi sửa fixture.
Đã thu hồi **58.662.912 byte** và **1.166 inode**.
[Trace trước sửa](../.maturin/backtest-execution-audit/aud-01-clock/receipts/baseline.json)
· [Trace sau sửa](../.maturin/backtest-execution-audit/aud-01-clock/receipts/source-probe.json)
· [JUnit](../.maturin/backtest-execution-audit/aud-01-clock/receipts/source-qualified.xml)
· [Cleanup](../.maturin/backtest-execution-audit/aud-01-clock/cleanup.json).

Các hàng calendar và hồ sơ dữ liệu còn lại tiếp tục theo census.
Kiểm hồi quy engines nhận cùng clock trong AUD-02, rồi đối chiếu
data cutoff của scorer trong AUD-05 và chạy lại trên artifact
cài mới tại AUD-06.

### Lượt phản chứng định dạng clock

**AUD-01.3 · Q121.** Cùng nến, index `DatetimeIndex` từ chối
calendar lệch còn index ISO dạng chuỗi từng nhận. Một cột
`timestamp` mâu thuẫn với nhãn ISO cũng qua. Cả endpoint và
`BacktestEngineV2` trực tiếp vì vậy đưa NAV từ **980** lên
**1.048,75** khi chỉ đổi nguồn chọn nhãn. Chuẩn hóa so instant
của các nguồn thời gian đã có. Row ID gốc và index vị trí vẫn
nhận calendar được cấp cho hàng đó. Hai route giờ từ chối cả
hai ca mâu thuẫn và giữ đúng NAV đối chứng khi nhãn trùng.
[Trước sửa](../.maturin/backtest-execution-audit/aud-01-market-axis/receipts/before.json)
· [Sau sửa](../.maturin/backtest-execution-audit/aud-01-market-axis/receipts/after.json).

**Exit AUD-01 `PASS_LOCAL_SCOPED`.** **215/215** ca bổ sung
kiểm clock, prepared, reader HMD và 29 ca hoán vị. Các phép
thử reader dùng fixture của SDK, còn dữ liệu quan sát kế thừa
theo đúng provenance của capture P0. Đã thu hồi **55.586.816
byte**. Mở lại hàng clock chịu ảnh hưởng nếu các phase sau có
phản chứng mới. [JUnit](../.maturin/backtest-execution-audit/aud-01-market-axis/receipts/qualified.xml)
· [Cleanup](../.maturin/backtest-execution-audit/aud-01-market-axis/cleanup.json).

## AUD-02 · Stop-limit trên các đường giá và replay L2

Đối chiếu **96 ca** trên V4/V5 Python/Rust, long và short đối
xứng, OHLC/OLHC, GTC/IOC/FOK, và hai mức limit quanh trigger.
Oracle Decimal ghim điểm kích hoạt, giá đủ điều kiện, fill, phí
và NAV. Với BUY trigger **104**, limit **102** và nến
**100/106/97/103**, GTC trên OHLC quay về **102** sau trigger
và khớp. OLHC đi qua 102 trước trigger và giữ lệnh chờ. IOC/FOK
hủy tại trigger khi limit chưa đủ điều kiện. Khi limit **105**,
cả ba TIF khớp tại trigger **104**. V4 dùng nhãn hiệu lực của
nến thực thi, V5 đưa lệnh vào từ close trước đó.
[Oracle và journal](../.maturin/backtest-execution-audit/aud-02-stop-path/receipts/bound-clock.json)
· [Hợp đồng V4/V5](../docs/ohlcv_execution.md)
· [OKX IOC và FOK](https://www.okx.com/en-gb/help/x-basic-order-types).

Phát lại **12 ca L2** của NautilusTrader 1.230.0 trên source
hiện tại và đúng ELF đã ghim. **8 ca** giữ cùng fill, tiền,
phí và vị thế. Bốn khác biệt về FOK hụt, tie cancel hai phía
và snapshot lặp giữ nguyên kết quả đã giải thích ở P0. Khi
chấm giả định của QuantBT, dùng lượng thực thi và sổ cố định
cho FOK hụt, cùng thứ tự agenda đã khai báo cho clock hòa.
[Replay L2](../.maturin/backtest-execution-audit/aud-02-stop-path/receipts/event-l2.json)
· [NautilusTrader matching](https://nautilustrader.io/docs/latest/concepts/backtesting/fill-prices-and-matching/)
· [P0 event-driven](QUANTBT_CAUSAL_PORTFOLIO_EXECUTION_CONFORMANCE_V1_VI.md#đối-chiếu-event-driven-với-okx-và-nautilustrader--2026-12-11).

**Lượt đầu AUD-02 `PASS_LOCAL_SCOPED`.** **594/594** ca trên
source với ELF đã ghim và **100/100** ca Python thuần cô lập.
Roster gồm vòng đời order và BAR1M, entry/protection cùng
nến, OCO, chase FOK, reduce-only, partial và các ca replay
chịu ảnh hưởng. Giữ biên nhận của lượt fixture dùng nhãn chưa
đủ điều kiện và lượt trước khi tách hai roster. Đã thu hồi
**48.828.416 byte**, kiểm hash **492** tệp giữ lại.
[JUnit với ELF](../.maturin/backtest-execution-audit/aud-02-stop-path/receipts/matching-installed-elf.xml)
· [JUnit Python thuần](../.maturin/backtest-execution-audit/aud-02-stop-path/receipts/matching-python.xml)
· [Cleanup](../.maturin/backtest-execution-audit/aud-02-stop-path/cleanup.json).

## AUD-03 · Funding, margin và sổ tiền

Native currency `fill_replay()` đạt **36/36** oracle Decimal
với vị thế 3 hoặc 5 lot tại fixing, rate **−2%, 0%, +1%**
và receipt trước hoặc sau khi giảm hết vị thế. Đối chiếu
fill, bút toán funding có dấu, outcome và NAV. Khi rate +1%,
ca fixing 3 lot chốt NAV **1.047**, ca fixing 5 lot chốt
**1.045**. Dời receipt giữ nguyên số tiền đã ghi sổ tại cùng
cutoff đủ nhận. Giá tham chiếu, lot và entitlement qua
lịch đã ghi trong từng ca. [Oracle Decimal](../.maturin/backtest-execution-audit/aud-03-funding-ledger/receipts/funding-matrix.json)
· [Quy tắc funding OKX](https://www.okx.com/help/perps-funding-fee-mechanism).

**AUD-03.1 · Q121.** Ba ca fee-affordability còn gọi V3 đã
retire. Đổi đúng ba ca sang public V4 với Open xác minh,
giữ short 190 @100, thoát tại Open **90**, phí thoát
**6,84** và NAV **21.885,56**. Kiểm static Python, callback
Python và static Rust. Phép đối chứng thiếu capability của
delayed BAR1M dùng đúng native phát hành **0.4.5** đã cài.
Phần này cập nhật roster, giữ nguyên runtime.
[Test V4](../tests/native_event/test_reduce_only_margin_release.py)
· [Ba ca V4](../.maturin/backtest-execution-audit/aud-03-funding-ledger/receipts/v4-approval.xml)
· [Đối chứng 0.4.5](../.maturin/backtest-execution-audit/aud-03-funding-ledger/receipts/released-native.xml).

**Lượt đầu AUD-03 `PASS_LOCAL_SCOPED`.** Giữ **497 ca đạt**
trên source và native ứng viên từ lượt đầu, kèm đúng ba
lỗi roster V3. Dùng kết quả của ba ca V4 và một ca native
0.4.5 ở hai lượt riêng để đóng các hàng đó. Phạm vi gồm
reserve, hedge theo side, funding trong pool, account
correction, thanh lý, restore và readback. Các profile
kết hợp package và options tiếp tục ở AUD-04. Thu hồi
**48.848.896 byte**. [Biên nhận](../.maturin/backtest-execution-audit/aud-03-funding-ledger/review.json)
· [Log nguyên trạng](../.maturin/backtest-execution-audit/aud-03-funding-ledger/receipts/financial-regression.xml)
· [Cleanup](../.maturin/backtest-execution-audit/aud-03-funding-ledger/cleanup.json).

## AUD-04 · Chiến lược, portfolio và sản phẩm

**500/500** ca trên source với native đã ghim. Có dấu method
đã chạy cho **25** phương thức của facade và cả **7** engine
tương thích trong lát cắt này. Dấu gọi tách khỏi oracle
kinh tế của từng test. Chạy portfolio direct/prepared, hai
alpha dùng một ledger, chuyển vốn qua receipt, netting
theo instrument, grid và DCA theo actual fill, basis/stat-arb,
basket và options. Giữ bằng chứng về giá bid/ask, rollback
package, phí, margin và settlement options. Chữ ký public
và profile từ chối đúng được kiểm cùng các ca dương.
[JUnit](../.maturin/backtest-execution-audit/aud-04-products/receipts/product-qualified.xml)
· [Method theo test](../.maturin/backtest-execution-audit/aud-04-products/receipts/method-calls.json)
· [Profile options](../docs/options_p0_containment.md)
· [Shared capital](../docs/alpha_portfolio.md).

Lượt setup đầu thiếu fixture options của repo. Bằng chứng
giữ lượt đó và lượt có fixture đầy đủ. Lượt đạt không cần
sửa runtime. Giới hạn của static DCA và các đường
compatibility giữ theo contract công bố. Thu hồi
**50.974.720 byte**. [Biên nhận](../.maturin/backtest-execution-audit/aud-04-products/review.json)
· [Cleanup](../.maturin/backtest-execution-audit/aud-04-products/cleanup.json).

## AUD-05 · WFO và đọc kết quả

Kiểm cutoff của fold, WFO scalar và tài khoản alpha chung.
Oracle giữ tài sản, vị thế, phí, funding, fills, margin,
metric và input quan sát của scorer khi đổi retention.
Hai ca WFO còn chọn V3 đã chuyển sang V4 có Open và path
riêng. Hai ca V2 vẫn dùng đồng hồ được khai báo. V4 standard
giữ account paths và kết quả scoring, còn hồ sơ closed
episodes lấy từ audit. Đối chiếu trạng thái cụ thể
`available` và `unavailable` của hai profile.
[WFO và retention](../docs/meta_selection/EXECUTION_WFO.md#trial-output-and-exact-full-is-reuse).

Ba file của readback có **6** accessor `research_report` được
so từng AST giữa module đang chạy và blob đã ghim của Q121/MAC.
Kiểm SHA blob và lineage như trước. Biên nhận lịch sử vẫn
ghim nguồn toàn file riêng. Q121 giữ WFO economics, RI giữ
cutoff và quyền đọc kết quả.
[Test accessor](../tests/diagnostics/test_completed_research_reporting.py).

**Lượt AUD-05 `PASS_LOCAL_SCOPED`.** Giữ **171 ca đạt**
từ roster trong scope cùng ba lỗi probe cần sửa. Chạy lại
**5/5** ca tập trung sau hiệu chỉnh. Roster rộng đầu chạm
trần 265 giây, giữ log và dùng bộ đối chứng có giới hạn cho
cutoff, accounting, archive và readback. AUD-04/AUD-05 đã
quan sát **36/51** phương thức public. Phần còn lại đi qua
roster cài mới. Thu hồi **55.275.520 byte**.
[Biên nhận](../.maturin/backtest-execution-audit/aud-05-wfo/review.json)
· [Hồi quy tập trung](../.maturin/backtest-execution-audit/aud-05-wfo/receipts/focused.xml)
· [Cleanup](../.maturin/backtest-execution-audit/aud-05-wfo/cleanup.json).

## AUD-06 · Nghiệm thu ứng viên cài local

**Trạng thái `PASS_LOCAL_SCOPED` ngày 2026-12-11.** Core ứng viên
`1.4.0` dựng từ `d1b476946dc15efec46ce4c4950a2888a028ae10`,
tree `f4ec0d35a2cce955c710893b62e24ef9152b6490`. Wheel trực tiếp
và wheel dựng riêng từ sdist có cùng SHA-256
`a53497c3776f8358d7e36e4358091550f215610a34a7f2f7559b5369e6ec02b9`.
Hai bản cài độc lập dùng chung wheel native `0.4.6`, với ELF
`19792fc2926f8bb42561b96ab3d9a4b4d8e09cd5ee1d97166f66e54430ff5866`.
Đã đối chiếu **889** tệp core trên từng bản cài. Commit kết sổ
cập nhật test W3, guide và plan. Source đóng gói và native giữ
đúng nội dung đã chạy. [Artifact core](../.maturin/backtest-execution-audit/aud-06-installed/receipts/artifacts.sha256)
· [Artifact native](../.maturin/backtest-execution-audit/aud-06-installed/receipts/native-artifact.sha256)
· [Biên nhận nguồn và cài đặt](../.maturin/backtest-execution-audit/aud-06-installed/review.json).

| Lượt kiểm | Wheel trực tiếp | Wheel từ sdist | Kinh tế và hợp đồng đã kiểm |
|---|---:|---:|---|
| Hồi quy cuối | 496/496 | 496/496 | Clock direct/prepared và causal prefix. OCO, bracket, order effects, hedge, BAR1M, funding, margin, restore. CSV giữ nguyên ID lớn hơn `2^53`, phí và NAV đối chiếu Decimal. |
| Bổ sung profile | 70/70 | 70/70 | R1/R2/R3 ở V2 trên minimal, standard và audit. IR Python/Rust, shared target, package V2, options, WFO W1/W2, Nautilus DCA và cửa từ chối V3. |
| W3 một luồng | 20/20 | 20/20 | Kinh tế reset-flat, R3B batched/scalar, vòng đời COW, reset và hủy worker trên profile dependency đủ điều kiện. |

Mỗi bản cài có **583 tên ca khác nhau**. Mỗi phương thức trong
**51/51** phương thức của facade và cả **7** engine tương thích
có vết trả kết quả gắn với ca đạt trên từng bản cài. Trong **18**
hàng registry native, 16 hàng có bằng chứng local theo hợp đồng
đã đóng băng. Hai hàng preflight chỉ có clock V3 được chấm theo
ca bác fresh V3 trước khi tạo tape. Registry còn giữ định danh
V3 để đọc hồ sơ lịch sử. [Census đã gắn ca kiểm](../.maturin/backtest-execution-audit/aud-06-installed/receipts/verified-census.json)
· [Chứng cứ profile public](../.maturin/backtest-execution-audit/aud-06-installed/receipts/direct-variant.xml)
· [Hồi quy wheel từ sdist](../.maturin/backtest-execution-audit/aud-06-installed/receipts/rebuilt.xml).

Q121 cập nhật fixture W3 từ V3 đã retire sang V2 next-close đã
công bố. Sửa phép kiểm subprocess để kiểm import origin của cả
core và native trên đúng bản cài của tiến trình cha. Môi trường
có PyArrow 24.0.0 tạo thêm luồng nền khi import pandas. Engine
từ chối fork trước khi mở worker. Profile W3 dùng các dependency
cần thiết cho ca kiểm và chạy được trong tiến trình một luồng.
Cùng phép kiểm đo được tái sử dụng worker và hai lần chạy scalar.
Giữ biên nhận của lượt test lỗi trước khi sửa fixture.
[Hợp đồng W3](../docs/reactive_wfo.md)
· [Probe tiến trình](../.maturin/backtest-execution-audit/aud-06-installed/receipts/pandas-thread-source.txt)
· [Lượt W3 một luồng](../.maturin/backtest-execution-audit/aud-06-installed/receipts/direct-w3-cow.xml)
· [Apache Arrow về luồng allocator](https://arrow.apache.org/docs/23.0/cpp/threading.html#jemalloc-background-threads).

### Phản chứng cuối và phạm vi áp dụng

Đổi hai seed hoán vị bar và target thưa, rồi đổi các mark ở
tương lai của Mode 4. Các ca giữ đúng prefix, giờ thực thi và
economics. WFO standard/audit giữ cùng kết quả scorer và ledger
theo retention đã khai báo. Vòng cuối không còn phát hiện đã
xác nhận nào mở trong ma trận. Cả ba lỗi runtime tại AUD-01
đều có trace trước sửa, owner, kiểm sau sửa và hồi quy các
caller dùng chung.
[Oracle và ca cài mới](../.maturin/backtest-execution-audit/aud-06-installed/test_final_public.py)
· [Ghim các đầu vào test](../.maturin/backtest-execution-audit/aud-06-installed/receipts/final-inputs.sha256).

Với dữ liệu OHLC, thứ tự trong bar vẫn theo đường giá đã chọn.
Hai đường OHLC/OLHC là kịch bản. Dùng event tape có clock khi cần
tái hiện đúng thứ tự quan sát, và lưu dấu kết quả theo đường giá
khi dùng BAR1M opt-in. DCA tĩnh có cảnh báo về safety order còn
chờ sau khi thoát. Route cycle theo actual fill có hợp đồng riêng.
Parity với môi trường quan sát và tái lập nghiên cứu lịch sử giữ
bằng chứng theo claim. Hosted CI và phát hành đang tạm dừng.
[Giả định OHLC và BAR1M](../docs/ohlcv_execution.md)
· [DCA cycle](../docs/upgrades/q121-16/DCA_CYCLE_PORTFOLIO_REPORT.md)
· [Đối chiếu event-driven](QUANTBT_CAUSAL_PORTFOLIO_EXECUTION_CONFORMANCE_V1_VI.md).

Một worker trong `primus-build`, 3 CPU, 8 GiB RAM, trần 1 GiB
tăng thêm, dự phòng 5 GiB và 100.000 inode theo inventory. Chỉ
thu hồi `aud-06-installed/scratch` sau kiểm process mở file.
Dung lượng trống tăng **428.523.520 byte**, thêm **16.574 inode**.
Giữ **72 tệp** artifact, log và chứng cứ, kiểm lại hash cùng
sáu manifest phase trước. Khi chạy lại cần cài mới từ artifact.
[Biên nhận cleanup](../.maturin/backtest-execution-audit/aud-06-installed/cleanup.json)
· [Manifest bằng chứng](../.maturin/backtest-execution-audit/aud-06-installed/retained.sha256).

## Vòng phản chứng thứ hai · 2026-12-12

Goal `quantbt-backtest-execution-audit-round-2` dùng worktree
`feat/causal-execution-conformance`. Ghim đầu vào
`9a77eb511367b4736c6892b4070a77b2ed17101f`, tree
`2b3f562d961dcf4f780b3f1f365472c3a82f1cc5`. Core và native
đầu vào giữ nguyên hash của AUD-06. Kiểm lại danh sách
**51** phương thức public, **7** engine tương thích và **18**
workload native. Giữ bằng chứng đã ghim cho hàng không bị
ảnh hưởng và chạy lại tại public entry nếu source, contract
hoặc input của hàng thay đổi.
[Census gốc](../.maturin/backtest-execution-audit/aud-06-installed/receipts/verified-census.json)
· [Ghim artifact](../.maturin/backtest-execution-audit/aud-06-installed/review.json).

| Phase | Owner và trọng tâm | Điều kiện đóng |
|---|---|---|
| AUD-07 | Q121 kiểm lại ba bản sửa clock. Đổi kiểu index, độ chính xác timestamp, time zone, thứ tự và cách ghim calendar. | Direct và prepared giữ cùng instants, fills và NAV khi input tương đương. Nguồn clock xung đột hoặc thiếu authority cho kết quả đúng hợp đồng. |
| AUD-08 | Q121/OMA kiểm price-time, liquidity, amend/cancel, protection, V4/V5, BAR1M và Nautilus. | Đối chứng độc lập cho exact touch, open gap, partial, path và cùng tick. Thay dữ liệu tương lai giữ nguyên prefix. |
| AUD-09 | Q121/OMA kiểm ledger, reserve, fee, margin, funding, liquidation và restore. | Kiểm số nguyên hoặc Decimal cho bút toán có dấu và cutoff. So account, journal và suffix qua checkpoint. |
| AUD-10 | Q121/MAC kiểm sizing, portfolio một ledger, packages, arbitrage, DCA/grid và options. | So scalar với portfolio một mã, nhiễu input không đủ điều kiện, đối chứng trạng thái gốc và rollback của thực thi nhiều chân. |
| AUD-11 | Q121/RI kiểm cutoff, WFO, retention, archive và report. | Worker dùng đúng core/ELF, ca threaded từ chối đúng lúc. Cùng economics qua retention và cutoff theo dữ liệu nhận. |
| AUD-12 | Hội tụ và kiểm lại ma trận local. | Cả hai vai trò core dùng native đúng lineage. Mỗi hàng có ca kiểm, artifact và disposition. Giữ trace trước/sau, thử thêm phản chứng rồi cleanup và commit local. |

Q121 `95d4679`, RI `3000958`, OMA `26aaa56` và NEXT-07
`d05872d` là ancestor. MAC `bcf5a33` phân nhánh từ `c4e5169`,
với phần giao trên nhánh MAC nằm ở `implement.md`. Thứ tự sửa
dùng ownership ở bảng trên và chạy lại các đường đọc phụ thuộc.
Giữ một ledger và các route, clock, profile đã công bố. Hosted
CI và phát hành đang tạm dừng.
[Handoff ba nhánh](QUANTBT_PARALLEL_OMA_HANDOFF_V1_2_VI.md#5-giao-thức-phối-hợp-ba-nhánh)
· [Kiểm giả định thực thi](../docs/execution_validation.md).

### AUD-07 · So clock theo từng hàng

| Phát hiện | Đối chứng trên artifact đầu vào | Bản sửa và xác nhận |
|---|---|---|
| AUD-07.1 · Q121 | Trong cột ISO trộn offset và độ chính xác, nến 02:00 bị bỏ. Direct và prepared khớp muộn, NAV **1.000** thay vì **1.010**. | Chuẩn hóa cả hai cách biểu diễn về UTC-ns. Fixture mới có mốc lệch 1 ns thực, target thưa đảo thứ tự, khớp đúng **1 @120** và NAV **1.010**. |
| AUD-07.2 · Q121 | Index số nguyên bị ép kiểu `object` được hiểu thành thời gian epoch, gây từ chối một calendar hợp lệ. | Nhận diện ID hàng theo kiểu giá trị. Đối chiếu direct và prepared với cùng dữ liệu có cột timestamp hoặc lịch tường minh đúng hợp đồng. |
| AUD-07.3 · Q121/OMA | Hoán đổi hai timestamp giữ nguyên tập lịch, nhưng V4/V5 cả Python lẫn Rust khớp **1 @100** thay vì **1 @120**, NAV **1.030** thay vì **1.010**. Nautilus trực tiếp cũng đổi fill và NAV **1.009,90 → 1.035,8896**. | Ghép và đối chiếu index với cột timestamp theo từng hàng trước khi sắp xếp hoặc tạo tape. Ca sai bị từ chối. Ca nhãn đúng giữ fill, phí và NAV. |
| AUD-07.4 · Q121/MAC | Chuẩn bị market có cột timestamp và index vị trí từng ghi clock **0–4 ns** thay cho lịch nến. | Dùng timestamp làm authority khi index là ID hàng. So cả timestamp và mảng Close với bản có DatetimeIndex. |

[Probe chuẩn hóa trước và sau](../.maturin/backtest-execution-audit-r2/aud-07-data-clock/receipts/baseline-probe.json)
· [Oracle độc lập về đổi nhãn](../.maturin/backtest-execution-audit-r2/aud-07-data-clock/receipts/baseline-authority.json)
· [Kết quả sửa](../.maturin/backtest-execution-audit-r2/aud-07-data-clock/receipts/source-authority.json)
· [Quy tắc dữ liệu public](../docs/endpoint.md#data-contract).

**Exit AUD-07 `PASS_LOCAL_SCOPED`.** **248/248** ca clock,
nguồn nến và chuẩn bị, **360/360** ca ở các caller dùng chung
với ELF `19792fc2926f`, và **100/100** ca Python không import
native. Lượt hồi quy đầu bắt được một tham chiếu tên cũ ở
nhánh strict prepared, đã sửa và chạy lại. Roster Python thuần
chạy riêng khi module test yêu cầu tắt JIT và chặn native.
Giữ log của cả hai lượt chưa đạt. Không còn phát hiện runtime
mở trong scope AUD-07. Kiểm lại cặp wheel và sdist ở AUD-12.
[Biên nhận](../.maturin/backtest-execution-audit-r2/aud-07-data-clock/review.json)
· [JUnit clock](../.maturin/backtest-execution-audit-r2/aud-07-data-clock/receipts/clock-qualified.xml)
· [JUnit caller](../.maturin/backtest-execution-audit-r2/aud-07-data-clock/receipts/clock-callers-qualified.xml).

Một worker, 3 CPU/8 GiB RAM, trần 384 MiB tăng thêm,
dự phòng 5 GiB/100.000 inode. Thu hồi **57.069.568 byte**
và **1.188 inode**, giữ **495 tệp** có hash. AUD-08 tiếp
tục kiểm đường giá và thứ tự matching ở sát điểm kích hoạt
lệnh và maintenance.
[Cleanup](../.maturin/backtest-execution-audit-r2/aud-07-data-clock/cleanup.json).

### AUD-08 · Ngưỡng stop, gap và vòng đời qua nến

**128/128** ca mới trên V4/V5 Python/Rust. Oracle Decimal đặt
maintenance tại **90** cho Long và **110** cho Short, rồi thử
stop ở hai phía ngưỡng, đúng ngưỡng và gap ở Open. Với Long,
stop **90,01** thoát tại trigger và NAV còn **17,91999** sau
phí. Stop đúng **90** gặp thanh lý trước theo contract. Hai
đường OHLC/OLHC cho cùng kết quả trong các ca một mức stop.

Stop-limit kích hoạt ở nến trước, rồi dùng giá tốt hơn tại
Open hoặc giá chạm limit ở nến sau. IOC/FOK kết thúc khi lần
kích hoạt chưa có giá eligible. GTD đúng mốc Open hết hạn
trước cơ hội khớp. GTD ở Close có thể khớp khi cơ hội đã đến
tại Open. Lượt đầu dùng nhầm tên journal trong fixture, đã
giữ log rồi chạy lại cả **48** ca stop-limit.
[JUnit ngưỡng và lifecycle](../.maturin/backtest-execution-audit-r2/aud-08-matching/receipts/path-qualified.xml)
· [Oracle Decimal](../.maturin/backtest-execution-audit-r2/aud-08-matching/test_path_boundaries.py).

**315/315** hồi quy BAR1M, các ca OCO/bracket, amend/cancel,
reserve, depth, chase và TIF. Replay event-driven trên
NautilusTrader 1.230.0 có **11** ca cùng kết quả kinh tế. Ba
ca mới đổi sang phía sell, kiểm IOC, FOK và post-only với
lệnh đối chứng **2 @101 và 3 @100**. Còn bốn khác biệt đã
ghim về FOK hụt, tie cancel và bổ sung depth từ snapshot.
[So ledger theo từng ca L2](../.maturin/backtest-execution-audit-r2/aud-08-matching/receipts/event-differential.json)
· [Quy tắc TIF OKX](https://www.okx.com/en-gb/help/x-basic-order-types)
· [Nautilus matching](https://nautilustrader.io/docs/latest/concepts/backtesting/fill-prices-and-matching/).

**Exit AUD-08 `PASS_LOCAL_SCOPED`.** Q121/OMA không xác nhận
lỗi runtime mới trong ma trận này. Phạm vi gồm đường giá đã
khai báo và các case L2 có cùng semantics. AUD-09 nối các
đối chứng sang cash, phí, funding theo side và restore. Một
worker, 3 CPU/8 GiB, trần 512 MiB tăng thêm, dự phòng 5 GiB
và 100.000 inode. Thu hồi **48.988.160 byte** và **1.012 inode**,
giữ **29 tệp**.
[Biên nhận](../.maturin/backtest-execution-audit-r2/aud-08-matching/review.json)
· [Cleanup](../.maturin/backtest-execution-audit-r2/aud-08-matching/cleanup.json).

### AUD-09 · Tiền theo từng side và receipt qua restore

**19/19** kiểm trên native ledger cho Long 10 và Short 6
cùng mã, lượng tử **0,01** và `half_even`. Rate có hai
dấu và hai mốc nửa cent. Với rate **0,013755**, funding
ghi **−13,76** và **+8,25** theo từng side. Cash thực
**998 → 992,49** tại t15. Client nhận cash mới tại t19.
Sau hai lệnh giảm vị thế, cash **1.014,49**, NAV **1.064,49**,
IM **52,5** và MM **10,5**. Đảo dấu rate đổi cả hai bút toán,
và NAV cuối khớp oracle **1.075,51**. Warm và cold ở bốn
cutoff có cùng lịch receipt, bút toán, phí và vị thế.
[Oracle theo cutoff](../.maturin/backtest-execution-audit-r2/aud-09-ledger/receipts/signed-hedge-oracle.json)
· [Quy tắc dấu funding OKX](https://www.okx.com/help/perps-funding-fee-mechanism).

Thử đổi rate của payment đã ghi sổ tại t15, t18 và t19.
Engine từ chối sửa sự kiện đã nhận diện, giữ nguyên ledger,
generation và byte checkpoint, rồi xử lý được suffix đúng.
**352** ca hồi quy đạt trên native ứng viên, gồm isolated,
cross, funding BAR1M, reserve, thanh lý, FX, kỳ hạn và
replay nguồn cash. Ca kiểm capability **0.4.5** đạt riêng
trên đúng ELF phát hành. Lượt rộng hết thời gian được lưu.
Ba roster nhỏ đều đạt và có JUnit riêng.
[Review và đếm theo roster](../.maturin/backtest-execution-audit-r2/aud-09-ledger/review.json)
· [Đối chứng ELF phát hành](../.maturin/backtest-execution-audit-r2/aud-09-ledger/receipts/released-native.xml).

**Exit AUD-09 `PASS_LOCAL_SCOPED`.** Q121/OMA không xác nhận
lỗi runtime mới trong ma trận ledger. Đối chứng nghiệp vụ
dùng rate và mark đã khai báo của mô hình. Một worker,
3 CPU/8 GiB, trần 512 MiB tăng thêm, dự phòng 5 GiB và
100.000 inode. Thu hồi **48.865.280 byte** và **1.006 inode**,
giữ **48 tệp**. AUD-10 nối sizing, phí và PnL giữa scalar,
portfolio và các sản phẩm có ledger chuyên biệt.
[Cleanup](../.maturin/backtest-execution-audit-r2/aud-09-ledger/cleanup.json).

### AUD-10 · Sizing, danh mục và sản phẩm

**20/20** oracle Decimal đổi cặp multiplier/lot từ
**2,5/0,25** sang **1,25/0,5** với cùng số vốn. Năm đường
scalar, portfolio, legacy và prepared giữ PnL gộp **98,4375**,
phí **1,0203125** và NAV **1.097,4171875**. Kiểm Long rồi Short,
giá sát bước lot, nến ISO trộn cách biểu diễn, signal thưa đảo
thứ tự và lần chạy flat kế tiếp trên cùng prepared context.
[Phép kiểm đổi đơn vị](../.maturin/backtest-execution-audit-r2/aud-10-products/test_scalar_portfolio_equivalence.py).

**331/331** hồi quy sản phẩm gồm **172** sizing và shared
capital, **121** ca BB intent, DCA actual-fill, atomic/hedge
package và triangle, **38** ca options và Nautilus. Các ca
chiến lược kiểm prefix của signal frozen, dùng NAV đã nhận,
tỷ lệ theo actual fill, rollback và settlement. Phép thử
options dùng fixture quote và exercise đã ghim.
[Review](../.maturin/backtest-execution-audit-r2/aud-10-products/review.json)
· [JUnit package và chiến lược](../.maturin/backtest-execution-audit-r2/aud-10-products/receipts/package.xml).

**Exit AUD-10 `PASS_LOCAL_SCOPED`.** Q121/MAC không xác nhận
lỗi mới trong phạm vi. Thu hồi **49.713.152 byte** và
**1.006 inode**, giữ **28 tệp**. Ngân sách một worker, 3 CPU
và 8 GiB, trần 512 MiB tăng thêm, dự phòng 5 GiB/100.000
inode. AUD-11 kiểm calendar WFO ở đầu callback và đường
đọc lại report có cutoff.
[Cleanup](../.maturin/backtest-execution-audit-r2/aud-10-products/cleanup.json).

### AUD-11 · Clock WFO, tính nhân quả và đọc lại kết quả

| Phát hiện | Đối chứng trước sửa | Kết quả trên route công khai |
|---|---|---|
| AUD-11.1 · Q121 | Lịch Exact từ chối cùng instants khi index lưu độ chính xác microsecond. | UTC-ns và UTC-us giữ cùng lịch, vị thế, NAV và fold. |
| AUD-11.2 · Q121 | WFO dùng index vị trí như clock epoch, bỏ qua timestamp hoặc lịch khai báo. Khi index và cột mâu thuẫn, callback đã chạy trước lúc endpoint từ chối. | Cột timestamp và các alias đã công bố được đối chiếu theo hàng. Lịch tường minh có thể cấp clock cho index vị trí. Ca xung đột có **0** callback. |
| AUD-11.3 · Q121 | Reindex Intersection trước khi chuẩn hóa timezone làm mất **87** giá hợp lệ của một mã. | Chuẩn hóa nguồn trước khi chiếu về lịch chung. Cả hai mã giữ đủ **87** quan sát trong fixture. |
| AUD-11.4 · Q121/RI | Trong Mode 4 `per_fold_causal`, mã có nhãn ISO đưa cả giá tháng 3 vào callback tháng 12. Đổi một giá tháng 3 làm vị thế trong prefix đến hết tháng 1 đổi **0 → 0,982318**. | Khóa clock từng mã trước khi cắt theo fold. Prepared và đường trực tiếp giữ toàn bộ prefix vị thế và equity giống nhau. |
| AUD-11.5 · Q121/MAC | Tài khoản cuối của Intersection vẫn xét wick ngoài lịch và bị thanh lý. Trên split price, giá ngoài lịch còn được carry qua nến thiếu làm NAV trung gian **60 → 40**. | Dùng lịch chung cho cả scorer và tài khoản cuối. Thay wick hoặc giá ngoài lịch giữ NAV trung gian **60**, NAV cuối **70** và không có thanh lý. |
| AUD-11.6 · Q121 | Split price truyền nhãn ISO qua được callback rồi lỗi kiểu timestamp khi thực thi hoặc chấm trên giá gốc. | Ghim cùng clock cho `closes/highs/lows` trên Exact và Intersection. Proxy, scorer prepared và scorer trực tiếp khớp NAV cuối **65** với đối chứng index UTC. |

[Trace cutoff trước sửa](../.maturin/backtest-execution-audit-r2/aud-11-wfo/receipts/strict-before-clock-probe.json)
· [Trace sau sửa](../.maturin/backtest-execution-audit-r2/aud-11-wfo/receipts/final-r2-clock-probe.json)
· [Tái hiện thanh lý](../.maturin/backtest-execution-audit-r2/aud-11-wfo/receipts/intersection-before.xml)
· [Tái hiện split price và alias](../.maturin/backtest-execution-audit-r2/aud-11-wfo/receipts/wfo-clock-edges-before.xml)
· [Publication cho WFO](../docs/endpoint.md#phase-64-causality-and-lifecycle-contracts).

**Exit AUD-11 `PASS_LOCAL_SCOPED`.** **169** lượt kiểm,
gồm **60** ca calendar và vòng đời fold, **42** ca WFO
native và trial, **60** ca readback và archive, **7** ca
phản chứng về clock nguồn. Phép so alias dùng cùng instants và
NAV. Lượt thử so cả tên index lưu hai lỗi vì cột timestamp
đặt tên trục theo hợp đồng. Lượt chạy đã sửa oracle và đạt.
Global calibration tiếp tục có nghĩa hồi cứu theo cấu hình
đã công bố. Cả core và native được xác minh lại tại AUD-12.
[Review](../.maturin/backtest-execution-audit-r2/aud-11-wfo/review.json)
· [JUnit calendar](../.maturin/backtest-execution-audit-r2/aud-11-wfo/receipts/wfo-calendar-final.xml)
· [JUnit readback](../.maturin/backtest-execution-audit-r2/aud-11-wfo/receipts/wfo-readback-final.xml).

Ngân sách một worker, 3 CPU và 8 GiB, trần 512 MiB tăng
thêm và dự phòng 5 GiB/100.000 inode. Thu hồi **54.321.152
byte** và **1.181 inode**, giữ **74 tệp** bằng chứng với
hash. AUD-12 dựng core từ commit này và nghiệm thu hai bản
cài bằng đúng native lineage.
[Cleanup](../.maturin/backtest-execution-audit-r2/aud-11-wfo/cleanup.json).

### AUD-12 · Nghiệm thu hai bản cài

**Exit `PASS_LOCAL_SCOPED`.** Core `1.4.0` dựng offline từ
`e36ea043498bd04dd096e7d6a59e51344cd9f7f4`, tree
`a2de81d4a12f72b2addb9fb3fec950056a59bffb`. Wheel trực tiếp
và wheel dựng từ sdist có chung SHA-256
`6b1bb342aa27383dfd56fe5d2d5270db9c8eeb9b64055f49b9bfb5871bcde8d4`.
Bản cài độc lập trên mỗi vai trò dùng native `0.4.6`, ELF
`19792fc2926f8bb42561b96ab3d9a4b4d8e09cd5ee1d97166f66e54430ff5866`.
Đã so byte của **889** tệp core giữa source, hai wheel và hai
bản đã cài. Ghim test tại `263084e450ea49acb7a647ed372eb3082d21d97f`.
[Artifact manifest](../.maturin/backtest-execution-audit-r2/aud-12-installed/receipts/artifacts.sha256)
· [Biên nhận ứng viên](../.maturin/backtest-execution-audit-r2/aud-12-installed/review.json).

| Roster | Wheel trực tiếp | Wheel từ sdist | Đối chứng |
|---|---:|---:|---|
| Hồi quy công khai và oracle vòng hai | 708/708 | 708/708 | Clock và target thưa đổi hai seed. Kiểm phản chứng prefix, matching V4/V5, BAR1M, phí, ledger theo side và checkpoint, portfolio, sản phẩm, WFO và archive APF. |
| Profile và capability | 70/70 | 70/70 | Profile R1/R2/R3, IR, shared target, package và options. V3 fresh ingress bị từ chối theo hợp đồng. Worker WFO kiểm core/ELF của tiến trình cha và từ chối fork khi có luồng nền. |
| Worker W3 một luồng | 20/20 | 20/20 | COW, reuse, reset-flat, hủy worker và đối chiếu batched/scalar. Origin trùng với đúng vai trò core và ELF đã ghim. |

**798** lượt kiểm cho mỗi vai trò, gồm **795** ca theo tên
phân biệt. Cả **51** API công khai, **7** engine tương thích và
**18** hàng registry có disposition và ca kiểm trên từng
bản cài. Registry, bảng capability sinh tự động và handshake
khớp nhau. **16** hàng đạt theo workload đã công bố và **2**
hàng V3 được xác nhận từ chối fresh ingress. Ghi owner,
source, hợp đồng, test và digest chứng cứ theo từng hàng.
[Census đối chiếu](../.maturin/backtest-execution-audit-r2/aud-12-installed/receipts/verified-census.json)
· [JUnit wheel trực tiếp](../.maturin/backtest-execution-audit-r2/aud-12-installed/receipts/direct.xml)
· [JUnit wheel từ sdist](../.maturin/backtest-execution-audit-r2/aud-12-installed/receipts/rebuilt.xml)
· [Handshake](../.maturin/backtest-execution-audit-r2/aud-12-installed/receipts/rebuilt-capabilities.json).

Lượt installed đầu có **707 ca đạt** và dừng ở đối chứng
APF yêu cầu reader nằm trong checkout. Chuyển phép kiểm sang
import trong đúng cây package và so byte với reader đã ghim.
Năm ca APF đạt riêng trên source và wheel. Test sửa nằm ngoài
hai artifact core đã dựng. Giữ JUnit lượt đầu và chạy lại đủ
roster trên cả hai vai trò. Vòng phản chứng chốt **10 nhóm
phát hiện đã sửa** và **0 nhóm lỗi runtime xác nhận còn mở**
trong ma trận.
[Lượt chưa đạt](../.maturin/backtest-execution-audit-r2/aud-12-installed/first-attempt/receipts/direct.xml)
· [Oracle đã sửa trên wheel](../.maturin/backtest-execution-audit-r2/aud-12-installed/first-attempt/reader-fixture-installed.xml).

| Phạm vi theo dõi | Owner | Khi nào cần đối chứng thêm |
|---|---|---|
| Thứ tự khớp trong một nến và BAR1M opt-in | Q121/OMA | OHLC/OLHC là các kịch bản giá. Claim tái hiện thứ tự thực tế cần chuỗi event theo clock phù hợp với route. |
| Khớp theo profile và parity venue | OMA | L2 Nautilus có cùng semantics đã đối chiếu. Claim queue, latency, fee tier hoặc reconnect trên venue cần quan sát tương ứng của chính profile đó. |
| Cutoff do bên sinh intent và lịch WFO | Q121/RI | Mode 4 fold-local có bằng chứng cắt prefix. Global calibration là hồi cứu. Claim về alpha sinh tape tĩnh cần clock availability của dữ liệu và thời điểm phát intent. |

[Cách công bố giả định thực thi](../docs/execution_validation.md)
· [Causal portfolio conformance](QUANTBT_CAUSAL_PORTFOLIO_EXECUTION_CONFORMANCE_V1_VI.md).
Hosted CI và phát hành giữ trạng thái tạm dừng.

Ngân sách một worker, 3 CPU và 8 GiB, trần 300 giây mỗi
lượt, 1 GiB tăng thêm và dự phòng 5 GiB/100.000 inode.
AUD-12 đã thu hồi **429.305.856 byte** và **16.715 inode**,
giữ **81 tệp**. Sau cleanup đã xác minh hash của artifact,
log, fixture, JUnit và năm manifest phase trước. Tổng cả
sáu phase tăng **688.263.168 byte** đĩa trống quan sát được.
[Cleanup](../.maturin/backtest-execution-audit-r2/aud-12-installed/cleanup.json)
· [Manifest giữ lại](../.maturin/backtest-execution-audit-r2/aud-12-installed/retained.sha256).

## Vòng phản chứng thứ ba · 2026-12-12

Goal `quantbt-backtest-execution-audit-round-3` bắt đầu từ
`a91a51d060844530cbb421bbfa63c68bf0b77a8c`, tree
`7cff0e115b1c9d63a0621dafd349a3aa596dbb6e`, trên
`feat/causal-execution-conformance`. Ghim core và native
đã qua AUD-12 để tái hiện lỗi trước sửa. Đối chiếu bằng
phản chứng khác dữ liệu vòng hai và giữ số tiền, vị thế,
ID, clock cùng dấu vết trước/sau. Kế thừa từng hàng khi
source, hợp đồng, đầu vào và artifact còn khớp.
[Biên nhận nền](../.maturin/backtest-execution-audit-r2/aud-12-installed/review.json)
· [Census nền](../.maturin/backtest-execution-audit-r2/aud-12-installed/receipts/verified-census.json).

| Phase | Owner và phạm vi | Điều kiện đóng |
|---|---|---|
| AUD-13 | Q121/OMA, row clock, alias, exact/as-of, cờ nến và direct/prepared. Thay cách biểu diễn từng field và cố ý mâu thuẫn hai nguồn clock. | Input hợp lệ giữ đúng thời điểm và giá. Ca mâu thuẫn từ chối trước matching. Bản sửa vòng hai còn giữ causal prefix. |
| AUD-14 | Q121/OMA, ưu tiên và order lifecycle V4/V5, BAR1M và venue/book ở phần semantics chung. Đối chứng long/short, nhiều lệnh, capacity, stop, parent/sibling và sửa/hủy. | Đối chiếu lượng khớp, giá, phí, lệnh dư và trạng thái tại đúng clock. Chạy lại ca lân cận và so Nautilus/OKX trong phạm vi chung. |
| AUD-15 | Q121/OMA/RI, funding, phí, margin, cash, FX, ghi sổ và nhận receipt qua restore. | Oracle số độc lập, replay cắt trước và sau mốc receipt, warm/cold giữ đúng thứ tự và khoản đã ghi. |
| AUD-16 | Q121/MAC/OMA, strategy, sizing, portfolio, package, arbitrage và options. | Thay multiplier/lot, đổi thứ tự mã và thử lỗi một chân, đối chiếu actual fills, cash, NAV và rollback. |
| AUD-17 | Q121/RI, WFO và readback. Đổi giá ngoài cutoff hoặc hàng ngoài lịch, kiểm cả scorer prepared/trực tiếp và quyền đọc archive. | Cùng economics với input tương đương và cùng clock cho scorer/replay. Core và ELF đúng nguồn, báo cáo giữ chính xác ID và giá trị. |
| AUD-18 | Q121/OMA/RI/MAC, đối chiếu toàn census và cài mới. | Từng API, engine, workload có ca local hoặc từ chối theo hợp đồng. Ghim hai vai trò wheel, ghi nợ có điều kiện, thu hồi scratch và commit. |

Q121 `95d4679`, RI `3000958`, OMA `26aaa56` và NEXT-07
`d05872d` đã nằm trong lịch sử ứng viên. MAC `bcf5a33`
giao tại unified plan từ nền chung `c4e5169`. Sửa tại
owner hiện hữu, rồi chạy lại các caller và nhóm đọc kết
quả. Một worker qua `primus-build`, trần 3 CPU và 8 GiB.
Mỗi phase có inventory và dự phòng 5 GiB/100.000 inode.
Ngân sách ban đầu 512 MiB scratch cho từng phase probe,
1 GiB cho đóng gói hai vai trò. Giữ log lỗi, SHA và artifact.
Hosted CI và phát hành tiếp tục tạm dừng.
[Giao thức bàn giao](QUANTBT_PARALLEL_OMA_HANDOFF_V1_2_VI.md#5-giao-thức-phối-hợp-ba-nhánh)
· [Quy tắc OKX cho lệnh limit](https://www.okx.com/en-us/help/x-basic-order-types)
· [OKX funding](https://www.okx.com/en-us/help/perps-funding-fee-mechanism)
· [Nautilus matching](https://nautilustrader.io/docs/latest/concepts/backtesting/fill-prices-and-matching/).

### AUD-13 · Clock nguồn, cutoff và nến đủ điều kiện

| Phát hiện | Bằng chứng và sửa tại owner |
|---|---|
| Q121 · Alias và cutoff | `Date` và `Datetime` trên index vị trí bị ghi thành **0–5 ns**. Lượt cắt tại 06:00 UTC giữ nhầm cả sáu nến. Dùng chung nhận diện alias. Sau sửa endpoint giữ đúng ba nến **100/103/120**. |
| Q121/OMA · Hai cột clock | V4/V5 và prepared dùng một cột và bỏ qua alias mâu thuẫn khai báo. Strict/Nautilus trả lỗi pandas khi tên cột chồng nhau. Dùng cùng phép từ chối rõ ràng ở các ingress. |
| Q121 · Offset nguồn | Strict tape từ chối nhiều offset tường minh đi qua DST. Hai biểu diễn nay cho cùng signature và UTC-ns. Ca trộn nhãn naive và aware bị từ chối. |
| OMA · Nến Nautilus trực tiếp | Nến gắn `synthetic` hoặc thiếu final vẫn được khớp. Trace cũ có **1 @120** từ nến synthetic và NAV **1.016,8972**. Adapter nay kiểm flags trước khi dựng bar. |
| Q121/MAC · Series giá và target tách riêng | ISO với offset xen kẽ làm scalar hoặc portfolio lỗi reindex. Chuẩn hóa clock trước khi so exact hoặc carry as-of. Direct và prepared giữ vị thế **0/0/1/1/0/0** và NAV **1.017**. Hai target cùng instant bị từ chối sau chuẩn hóa. |
| Q121 · Lịch engine tường minh | Native portfolio và legacy biến mốc có phần lẻ **1 ns** thành `NaT` khi trộn định dạng. Cùng parser UTC-ns cho hai engine cho NAV **1.017** và lịch đúng oracle. |

**Exit `PASS_LOCAL_SCOPED`.** **127** ca clock/prepared
và **322** ca caller đạt trên source với ELF đã ghim. Lượt
nền có **18** ca chưa đạt và hai ca lịch engine tách riêng.
Hai control nền xác nhận trace actual fill và oracle price
trước khi so biến hình dữ liệu. Thu hồi **56.619.008 byte**
và **1.150 inode**, giữ **36** tệp. Budget 512 MiB, một
worker 3 CPU và 8 GiB RAM, dự phòng 5 GiB/100.000 inode.
[Trace nền](../.maturin/backtest-execution-audit-r3/aud-13-input/receipts/old-artifact-economics.json)
· [JUnit clock](../.maturin/backtest-execution-audit-r3/aud-13-input/receipts/clock-qualified.xml)
· [Review](../.maturin/backtest-execution-audit-r3/aud-13-input/review.json)
· [Cleanup](../.maturin/backtest-execution-audit-r3/aud-13-input/cleanup.json).

### AUD-14 · Capacity, partial OCO và quyền thực thi

**76** oracle mới trên Python, Rust và API native-currency.
Trong fixture OCO, vị thế ba lot giảm hai lot ở lần chạm đầu.
Lệnh còn lại bị hủy, winner giữ đúng một lot cho cơ hội kế tiếp.
Cả hai phía và hai đường OHLC/OLHC khớp giá, phí và NAV tính
bằng Decimal. Tại ngưỡng capacity 0,25 đến 2,25 lot, FOK hụt
giữ depth cho IOC, rồi GTC mang phần dư sang bar sau. Đổi Low
phút kế tiếp từ 95 thành 94 làm phát sinh **1 @94** đúng phút đó,
giữ nguyên mọi fill và receipt của phút trước trên hai chế độ
phản hồi BAR1M.
[JUnit oracle](../.maturin/backtest-execution-audit-r3/aud-14-matching/receipts/matching-qualified.xml).

**6** ca L2 có cùng fill, phí, cash và vị thế trên QuantBT và
NautilusTrader. Hai ca FOK thiếu depth tại giới hạn tái hiện khác
biệt tiêu thụ depth đã ghi. QuantBT giữ một lot tại mức gần.
Nautilus với liquidity consumption bật mất lot đó cho IOC kế
tiếp dù FOK không có fill. Control chạy với consumption tắt khớp
oracle. Cả hai chỉ dùng giá hợp lệ theo limit.
[Trace FOK phía buy](../.maturin/backtest-execution-audit-r3/aud-14-matching/receipts/l2-1-fok-outside-limit.json)
· [Trace phía sell](../.maturin/backtest-execution-audit-r3/aud-14-matching/receipts/l2--1-fok-outside-limit.json)
· [Quy tắc OKX](https://www.okx.com/en-us/help/x-basic-order-types)
· [Nautilus matching](https://nautilustrader.io/docs/latest/concepts/backtesting/fill-prices-and-matching/).

**Exit `PASS_LOCAL_SCOPED`.** Ngoài 76 oracle có **268** ca
lifecycle và **166** ca Python thuần. Giữ lượt thử dùng nhầm
entry CLI của oracle L2 và lượt gom fixture Python thuần với
native, rồi tách đúng môi trường và chạy đạt. Q121/OMA có **0**
lỗi runtime xác nhận mới trong ma trận. Ngân sách một worker
3 CPU/8 GiB, 512 MiB, dự phòng 5 GiB/100.000 inode. Thu hồi
**47.206.400 byte** và **962 inode**, giữ **696 tệp**.
[Review](../.maturin/backtest-execution-audit-r3/aud-14-matching/review.json)
· [Cleanup](../.maturin/backtest-execution-audit-r3/aud-14-matching/cleanup.json).

### AUD-15 · Funding, correction và cold restore

**Exit `PASS_LOCAL_SCOPED`.** Q121 chuẩn hóa chuỗi funding về
cùng instant UTC trước exact/as-of và kiểm trùng. Lượt nền
tái hiện **12** ca lệch offset trên legacy, native vectorized
và native portfolio. Cùng fixing, long có tổng chi phí **4**,
NAV **996**, còn short có NAV **1.004**. Bản sửa giữ cả dấu
bill và thời điểm settlement qua biểu diễn cột khác nhau.

Trên net isolated và cross, bill gốc **−1**, bill sửa **+2**
và bút toán bổ sung **+3** đúng một lần. Cold restore ở hai
phía receipt gốc giữ cùng trace và cash **110**, available
cash **92**. Scheduled Hedge cùng instrument tiếp tục trả
lỗi rõ với correction ngoài profile đã công bố. Đã tách lỗi
fixture allocation và callback khỏi sai lệch runtime xác nhận.
**362 + 190** ca đạt. Thu hồi **51.277.824 byte** và **1.040
inode**, giữ **36 tệp** cùng ELF đã ghim.
[JUnit hồi quy](../.maturin/backtest-execution-audit-r3/aud-15-ledger/receipts/ledger-qualified.xml)
· [Review](../.maturin/backtest-execution-audit-r3/aud-15-ledger/review.json)
· [Cleanup](../.maturin/backtest-execution-audit-r3/aud-15-ledger/cleanup.json).

### AUD-16 · Multiplier, lot và clock hedge options

**Exit `PASS_LOCAL_SCOPED` với 680 ca.** Q121/MAC dùng cùng
multiplier hiệu lực cho sizing, gross notional, mức tối thiểu,
phí và ledger. Basis dùng cân theo lượng tài sản cơ sở và
quy đổi riêng từng chân. Fixture **+1/−4 hợp đồng** cho
gross **420** và NAV **1.040**. Với hai step cơ sở **2/3**,
budget **10** cho **+3/−2 hợp đồng**, thể hiện **6** đơn vị
mỗi phía và NAV **1.120**. Calendar, funding và index basket
đi qua cùng planner trên cả hai backend. Stat-arb, triangle
và shared-account sizing có ca hồi quy theo owner hiện hữu.

Lượt tự kiểm bản sửa đầu tiếp tục phát hiện hai sai lệch ở
ngưỡng. Khối lượng **3** bị biểu diễn thành **2,9999999999999996**
và notional **29** thành **28,999999999999996**, làm package
bị từ chối. Tính grid, qty đích và min-notional bằng số hữu tỉ
từ tham số thập phân. Đã chạy lại cả hai ca và toàn bộ roster.

OMA đối chiếu clock hedge từ cột với nhãn index, dùng chung
parser UTC và từ chối integer không còn chính xác ở chain
và giá hedge. Trace nền từng chọn **100.000/99.000/102.000**
theo clock mâu thuẫn. Khi quan sát thứ hai đến muộn **1 ns**,
overlay đúng giữ **100.000/100.000/99.000**. Giữ bằng chứng
trước sửa, cả lượt trước khi sửa biên số. Thu hồi **52.088.832
byte** và **1.032 inode**, giữ **30 tệp**.
[Quy ước số hợp đồng OKX](https://www.okx.com/docs-v5/en/#order-book-trading-trade-post-place-order)
· [Trace nền](../.maturin/backtest-execution-audit-r3/aud-16-products/receipts/products-before.log)
· [Tự kiểm biên](../.maturin/backtest-execution-audit-r3/aud-16-products/receipts/decimal-before.log)
· [Review](../.maturin/backtest-execution-audit-r3/aud-16-products/review.json)
· [Cleanup](../.maturin/backtest-execution-audit-r3/aud-16-products/cleanup.json).

### AUD-17 · Cutoff WFO và cùng economics giữa scorer và deployment

**Exit `PASS_LOCAL_SCOPED`.** Q121/RI khóa clock cho từng
market member trước khi callback chạy ở lịch fold-local.
Ở wheel nền, chỉ sửa phần tử cuối tháng 6 trong một
array không timestamp đã đảo vị thế quý trước từ **+0,5**
sang **−0,5**, objective **3,945 → −3,947**. Ca đầu chỉ
kiểm được input lọt qua với account phẳng. Nhân chứng kinh
tế kế tiếp dùng sizing theo đơn vị và giữ cả hai lần chạy.
Exact và legacy, prepared và direct cùng chặn input đó.
Khi feature có clock, đổi suffix giữ nguyên vị thế, NAV
và tham số đã chọn trên fold đã hoàn thành.

Scorer và deployment dùng cùng instrument và tỷ lệ hedge
as-of ở arbitrage. Trước sửa, scorer dùng tỷ lệ mặc định
và Sharpe IS **+16,548**, trong khi chạy đúng đầu vào cho
**−9,490**. Hai dạng frame/split price nay cùng kết quả
với oracle trực tiếp. Đối chứng bổ sung dùng multiplier
**2/0,5**, giữ **+1/−8 hợp đồng**, chặn ảnh hưởng tỷ lệ
tương lai lên IS và so lại Sharpe. WFO basket lấy các mã
từ spec và báo lỗi nếu nhận override tỷ lệ ngoài contract.

Đạt **50** ca cutoff, package và selection cùng **91** ca
scorer/readback gồm W1/W2, archive, APF và tài khoản fold.
Theo dõi riêng claim global hồi cứu và các adapter meta có
hợp đồng riêng. Thu hồi **53.329.920 byte** và **1.113 inode**,
giữ **35 tệp**.
[Trace prefix](../.maturin/backtest-execution-audit-r3/aud-17-wfo/receipts/clockless-economic-before.log)
· [Trace scorer](../.maturin/backtest-execution-audit-r3/aud-17-wfo/receipts/scorer-before.log)
· [Review](../.maturin/backtest-execution-audit-r3/aud-17-wfo/review.json)
· [Cleanup](../.maturin/backtest-execution-audit-r3/aud-17-wfo/cleanup.json).

### AUD-18 · Cài hai vai trò và chốt census

**Goal `quantbt-backtest-execution-audit-round-3` đạt
`PASS_LOCAL_SCOPED`.** Ứng viên
`8647078b3bb2f49d8f9fde6bcee1d5ad9c94a3a2`, tree
`f1b1ca209924b73db34c1aea805dd2445964243b`, đóng **12**
nhóm lỗi đã xác nhận. Core **1.4.0** được dựng offline từ
Git archive của ứng viên. Wheel trực tiếp và wheel dựng
từ sdist trùng SHA-256
`503809a09d18859e9744529243a108f1765aa0864e3b9b5b49b85ce5b95d0200`.
Sdist có SHA-256
`a505fdda541a2424d4239c9f95fe96b32c7a44452bb58021576734f0168924b1`.
So **889** tệp core giữa source đã ghim, wheel và bản đã cài.

Hai vai trò dùng native **0.4.6** từ producer `ce61ec9`,
ELF `19792fc2926f8bb42561b96ab3d9a4b4d8e09cd5ee1d97166f66e54430ff5866`.
Đã kiểm nguồn Rust, lock và cấu hình đóng gói native bằng
diff cùng hash artifact. Import origin trỏ vào mỗi bản cài.
Rust, Python, clock, tài khoản và reader đều được đối chiếu
trên roster tương ứng.
[Artifact manifest](../.maturin/backtest-execution-audit-r3/aud-18-installed/receipts/artifacts.sha256)
· [Biên nhận nguồn native](../.maturin/backtest-execution-audit-r3/aud-18-installed/receipts/native-source-binding.log).

| Roster | Wheel trực tiếp | Wheel từ sdist |
|---|---:|---:|
| API và oracle vòng ba, gồm hồi quy vòng hai | 985/985 | 985/985 |
| Capability, profile, route cũ và từ chối có chủ đích | 70/70 | 70/70 |
| Worker WFO W3 single-thread COW và reset-flat | 20/20 | 20/20 |
| Tổng lượt kiểm | **1.075/1.075** | **1.075/1.075** |

Census có **51 API**, gồm property, **7 engine tương thích**
và **18 workload**. Có **16** hàng thực thi theo profile
công bố và **2** hàng V3 xác nhận từ chối fresh ingress.
Mỗi hàng có test và danh tính artifact cho hai vai trò.
Bảng capability sinh tự động và native handshake cùng đạt.
Trong ma trận đã kiểm còn **0 nhóm lỗi runtime xác nhận mở**.
[Ma trận theo từng hàng](../.maturin/backtest-execution-audit-r3/aud-18-installed/receipts/verified-census.json)
· [Review](../.maturin/backtest-execution-audit-r3/aud-18-installed/review.json)
· [JUnit wheel trực tiếp](../.maturin/backtest-execution-audit-r3/aud-18-installed/receipts/direct.xml)
· [JUnit wheel từ sdist](../.maturin/backtest-execution-audit-r3/aud-18-installed/receipts/rebuilt.xml).

| Điều kiện theo phạm vi công bố | Owner | Bằng chứng tương ứng |
|---|---|---|
| Intrabar và BAR1M opt-in | Q121/OMA | OHLC và OLHC mô tả kịch bản. Dữ liệu event cung cấp thứ tự thực ở ca cần đối chiếu thực tế. |
| Venue, độ sâu, latency, reconnect và fee tier | OMA | Sáu ca cùng semantics L2 có đối chứng Nautilus. Hai ca khác biệt FOK giữ trace. Phiên paper/live thuộc profile và clock quan sát của venue. |
| Cutoff do producer và WFO | Q121/RI | Fold-local có oracle prefix. Global dùng lịch hồi cứu đã khai báo. Alpha dùng tape tĩnh khai báo clock của dữ liệu và intent. |

AUD-18 thu hồi **429.096.960 byte** và **16.649 inode**.
Tổng sáu phase thu hồi **689.618.944 byte** quan sát được.
Giữ wheel, sdist, biên nhận và log trước/sau. Toàn bộ hash
artifact và manifest của năm phase trước được kiểm lại
sau cleanup. Ngân sách cuối 1 GiB, một worker 3 CPU/8 GiB,
300 giây mỗi lượt và dự phòng 5 GiB/100.000 inode.
Hosted CI và phát hành ở trạng thái tạm dừng.
[Cleanup](../.maturin/backtest-execution-audit-r3/aud-18-installed/cleanup.json)
· [Manifest giữ lại](../.maturin/backtest-execution-audit-r3/aud-18-installed/retained.sha256).

## Vòng phản chứng thứ tư · 2026-12-12

Goal `quantbt-backtest-execution-audit-round-4` từ
`1813bdbcda6f17ae78c624f7adf6980c0d726c1b`. Dùng
[census AUD-18](../.maturin/backtest-execution-audit-r3/aud-18-installed/receipts/verified-census.json)
để giữ toàn bộ route. Mỗi phát hiện phải có đối chứng trên nền,
sửa tại owner và một cách kiểm khác sau sửa. Ghi lại giới hạn
và sai khác giữa các mô hình.

| Phase | Owner và phép phản chứng | Exit |
|---|---|---|
| AUD-19 | Q121/OMA kiểm điểm chạm, gap, lệnh có điều kiện, quyền khớp phần dư, hiệu lực lệnh V4/V5, nội nến và giới hạn margin. | Hai phía, hai path, Python/Rust, oracle độc lập cho giá, thời điểm, phí và vị thế. |
| AUD-20 | Q121/OMA/MAC kiểm BAR1M theo prefix, bracket, nhiều lệnh, book, portfolio và tài khoản. | So order, cash và NAV, đối chiếu Nautilus trong phần trùng hợp đồng, kiểm receipt và cold restore. |
| AUD-21 | Q121/RI/MAC/OMA kiểm toàn census, caller, scorer, chiến lược và archive trên hai bản cài. | Ghim artifact, từng route có test hoặc refusal đúng phạm vi, không còn lỗi xác nhận trong ma trận. |

Một worker qua primus-build, 3 CPU, tối đa 8 GiB RAM.
Ngân sách đĩa 512 MiB mỗi lượt probe, 1 GiB cho core
installed, thêm 8 GiB nếu thay Rust cần build lại. Giữ 5 GiB
và 100.000 inode trống. Mỗi phase chỉ thu hồi scratch đã
ghi inventory và kiểm inactive. Giữ log, JUnit, SHA và các gói.
[OKX limit và TIF](https://www.okx.com/en-us/help/x-basic-order-types)
và [Binance Spot TIF](https://developers.binance.com/docs/binance-spot-api-docs/enums)
cho phép kiểm tính tức thời của IOC, toàn bộ lượng FOK và
hiệu lực GTC. [Nautilus matching](https://nautilustrader.io/docs/latest/concepts/backtesting/fill-prices-and-matching/)
cần cùng kiểu book và chính sách tiêu thụ depth. OHLC/OLHC
là kịch bản đã khai báo. Không suy ra queue từ nến.

### AUD-19 · Biên khớp và ký quỹ

Q121/OMA đã sửa năm nhóm trên V4/V5, intrabar, DCA và
portfolio theo route trong [roster](../.maturin/backtest-execution-audit-r4/aud-19/receipts/final-margin-roster.txt).

| Sai lệch tái hiện | Phép kiểm sau sửa |
|---|---|
| FOK mất 0,1 sau fill 10 trên budget 10,1 | Trừ số lot đã dùng, đối chứng 10,099999999 và chia fill. |
| Min quantity/notional bỏ điểm bằng hoặc nhận thiếu | 0,29 × 100 đạt 29 và 0,03 × 11 đạt 0,33. Tăng minimum một bước binary64 để kiểm từ chối. |
| Mức tăng 10% từ 100 vượt 110 | Chạm đúng và sát cạnh cho TP/SL, limit, DCA và repricing cả hai phía. |
| Giá tick lớn bị lệch một bước | Sweep Decimal sau sửa lần đầu bắt thêm 68123,002 bị kéo về 68123,001. Kiểm lại reference, Numba và Rust. |
| IM sau phí từ chối đủ vốn hoặc nhận thiếu | 28/56 sai trước sửa, sau sửa kiểm cả phí, FOK replace và quyền của lệnh cũ. |

Đối chiếu [OKX instruments](https://www.okx.com/docs-v5/en/)
và [Binance Spot filters](https://developers.binance.com/en/docs/products/spot/filters)
cho lưới và minimum. Mô hình IM theo hợp đồng QuantBT.
[Phạm vi số học](../docs/ohlcv_execution.md#decimal-lots-and-exact-touches)
giới hạn ở tích nguyên biểu diễn chính xác và mẫu số thập phân
hỗ trợ, ngoài miền này còn binary64. Q121 giữ cảnh báo DCA tĩnh
về safety có thể mở lại sau TP/SL và quy tắc làm tròn TP legacy.

[Review](../.maturin/backtest-execution-audit-r4/aud-19/review.json)
ghi cả lần sai cấu hình 100 ca chronology. Tách đúng môi trường,
166 ca pure và 890 ca với native mới đạt. Rust 1.246 mặc định
và 12 ca checkpoint riêng đạt, Clippy thư viện đạt.
[Cleanup](../.maturin/backtest-execution-audit-r4/aud-19/cleanup.json)
giữ 2.743 tệp. Bước kế là đối chứng BAR1M và depth.

### AUD-20 · Điểm chạm BAR1M và sổ lệnh L2

[Oracle phân số](../tests/q12116/test_bar1m_rational_frontier.py)
đếm từng tick, so thời điểm hủy, đến và amend lệch −1/0/+1 ns,
cả hai path và feedback. 72 ca đạt. Lượt 144 ca trước đó
gồm 60 ca trùng, 76 đối chứng cũ và 8 ca L2 mới, ba mức,
hai phía, ba lệnh nối tiếp. NautilusTrader 1.230.0 khớp
fill và account cho tám ca đó. Giữ sai khác đã biết khi Nautilus
bật tiêu thụ depth và FOK thất bại ngoài limit. Kiểm riêng từ
chối native cũ trên 0.4.5 đạt. [Review](../.maturin/backtest-execution-audit-r4/aud-20/review.json)
ghi lượt BAR1M quá 300 giây và 13/28 lỗi kiểm maintenance.
[Cleanup](../.maturin/backtest-execution-audit-r4/aud-20/cleanup.json)
tăng trống 50.421.760 byte.

AUD-20b do Q121/OMA xử lý trước khi đóng AUD-20. Sau admission
đúng IM, đoạn giá phẳng vẫn thanh lý vốn cao hơn MM một bước.
Intrabar còn mở lệnh tại MM. Kiểm lại equity sau phí và mark,
cả hai hướng, lịch V4/V5 và ordered bracket, rebuild cùng trần
Rust AUD-19, chạy lại roster BAR1M với 600 giây và kiểm legacy
trên ELF riêng. Giữ hợp đồng cũ của route không tuần tự.

### AUD-20b · Maintenance tại Open và trên đoạn giá

Q121/OMA chốt nhóm lỗi thứ sáu. Với giá phẳng 100, 0,3 đơn vị
và MMR 12,5%, mức 3,75 cộng một bước binary64 vẫn thanh lý
về 0 trên bảy tổ hợp. Admission đã dùng lưới, còn bộ tìm điểm
chạm MM nhân trực tiếp lượng binary64. Ba backend bracket còn
nhận vị thế mới tại đúng MM cho cả 0,29 và 0,3.
[13/28 lỗi trước sửa](../.maturin/backtest-execution-audit-r4/aud-20/receipts/maintenance-counter.xml).

V4/V5 và bracket tính MM trên cùng lưới cho các đầu đoạn.
Bracket chronological và multi-TP kiểm mark tại Open sau phí
và trượt giá trước commit. [Quy tắc và cách đọc lại kết quả](../docs/fast_intrabar.md#first-mark-and-maintenance).
Hai test Rust từng đòi fill không đủ tài trợ đã được cập nhật.
Giữ ca tranh ưu tiên với stop trên đường giá và ca funding đưa
equity từ 1.000 xuống 820, MM 900, sau thanh lý còn 640 trước
điều chỉnh tài khoản. Không thay đổi thứ tự funding.

[Review AUD-20b](../.maturin/backtest-execution-audit-r4/aud-20b/review.json).
Đạt 28/28 và 228 ca hình học, 1.563 ca margin và intrabar
gồm 84 ca độc lập cho hai chiều và chi phí, 942 ca BAR1M/L2/portfolio
sau timeout, 166 pure và 1.258 Rust, Clippy thư viện đạt.
Các lượt có ca trùng. Ca legacy 0.4.5 chạy riêng ở AUD-20.
Hai lần đóng gói cuối khác đúng nguồn test Rust và có cùng ELF
0d4eeb409d36b8c446d1cf132dd4479510a1b471b7eb0c7f7884d8260cb67040.
[Cleanup](../.maturin/backtest-execution-audit-r4/aud-20b/cleanup.json)
tăng trống 650.752.000 byte. Tiếp theo kiểm census trên hai bản cài.

### AUD-21 · Hai bản cài trên a58e8fa

[Review](../.maturin/backtest-execution-audit-r4/aud-21/review.json)
và [census](../.maturin/backtest-execution-audit-r4/aud-21/receipts/verified-census.json)
ghi 2.181 + 70 + 20 ca mỗi vai trò, 2.268 tên khác nhau.
51/51 method public, 7 engine tương thích và 18 workload khai
báo. Hai wheel trùng hash, 890 member đối chiếu source.
[Cleanup](../.maturin/backtest-execution-audit-r4/aud-21/cleanup.json)
tăng trống 433.745.920 byte. Sau kiểm tra mới, kết quả này là
nền đối chứng cho AUD-22. Chưa đủ cho cờ listed_mask.

### AUD-22 và AUD-23 · Kiểm các giả thuyết từ alpha

Theo yêu cầu bổ sung của Bobby dùng alpha thật tại
[BB Standalone](QUANTBT_CAUSAL_PORTFOLIO_EXECUTION_CONFORMANCE_V1_VI.md)
và fixture tổng hợp. Giữ nguyên nguồn frozen. So cả Python thuần
và JIT, actor BB hiện hành qua restore, đối chiếu drawdown
theo clock, năm mã gap đồng thời, quyền dùng giá giả khi
đã có vị thế, TWAP lúc stop, cash và participation. Q121/Data
kiểm listed_mask ở cổng candle chung trước mọi khớp. OMA/MAC
kiểm stop, receipt, liquidation và công bố giới hạn. AUD-22
512 MiB tăng thêm, AUD-23 1 GiB cho hai bản cài và census sau
sửa, cùng giới hạn tài nguyên và nguyên tắc cleanup AUD-19–21.
Exit cần có ca thất bại cũ, đối chứng hợp lệ, result và artifact
đúng SHA. Giữ CI và public tạm dừng.

#### AUD-22 · Kết quả kiểm định từ alpha

Dùng giả thuyết trong báo cáo và xây fixture mới. Không suy diễn
kết quả Core-5/S7 gốc. Alpha BB Standalone có SHA 3e42616d
vẫn là bản frozen. [Python và JIT](../.maturin/backtest-execution-audit-r4/aud-22/receipts/bb.json)
và [wrapper có rolling](../.maturin/backtest-execution-audit-r4/aud-22/receipts/wrapper.json)
cho cùng kết quả theo từng fixture.

| Chủ thể | Kết quả và giới hạn |
|---|---|
| Q121/Data | 14/43 ca sai trước sửa. Cả bảy tổ hợp reference/Numba/Rust và V4/V5 Python/Rust nhận nến 50 với listed_mask=False rồi đóng Long 200. Bổ sung kiểm cờ nguồn ở cổng chung, kể cả khi tradable=True. Cờ rời khỏi frame vẫn cần upstream truyền vào. |
| Q121/RI | Short 200 @100, High 120 trước TP 90 cho mức giảm 20% theo OHLC. max_drawdown_pct trên chuỗi equity là 0%, tách mốc NAV tại High thì đúng 20%. OLHC có thể thoát trước High. Không có trường true_1m_worst_intrabar_mdd_pct trên các route này. |
| MAC/OMA | Hai chiều, hai path và hai thứ tự năm mã trên tài khoản 20.000, gross 29.000. Gap 88 điểm cho equity −5.520 trước thanh lý, năm closeout, NAV báo cáo 0. Test kiểm cả vị thế và MM. |
| BB frozen | Đổi volume từ phút 2 làm lượng đầu từ 3,2 thành 16 do bfill. Thay close từ phút 3 làm giá đầu từ 100,01 thành 100,16729085. Gap qua stop mua thêm 8 rồi bán 16. Chỉ đổi High sau Open làm giá mua thêm từ 97,50975 thành 102,51025. Ca stress tái dựng từ fills cho −29.089,79 dù NAV bị chặn ở 1, liquidated=False. Không dùng đường tự khớp này cho quyết định capacity hoặc pilot. |
| OMA/alpha | [BB native](../.maturin/backtest-execution-audit-r4/aud-22/receipts/native-bb-direct.json) qua 16 biến thể. Sau receipt 10 lot, gap đã nhận khiến owner giảm đúng 10 thay vì gửi tiếp 35. Kiểm cả restore và đổi quote tương lai. [20 ca spot](../.maturin/backtest-execution-audit-r4/aud-22/receipts/twap-cash.json) không chi vượt cash. 2% dùng để chọn lịch. Claim cap cứng cần budget thanh khoản từng cursor, quyền chia sẻ, audit phần dư và reserve theo profile. |

[Trước sửa](../.maturin/backtest-execution-audit-r4/aud-22/receipts/held-before.xml)
· [189/189 sau sửa](../.maturin/backtest-execution-audit-r4/aud-22/receipts/all-after.xml)
· [Hướng dẫn cho người dùng](../docs/conditional_execution.md#minute-risk-and-scheduled-entries)
· [Cleanup](../.maturin/backtest-execution-audit-r4/aud-22/cleanup.json).
Tăng trống 39.120.896 byte. Chạy lại census AUD-23 trên SHA mới.

### AUD-23 · Nghiệm thu hai bản cài sau sửa listed_mask

**PASS_LOCAL_SCOPED** trên source/test
`459574f1ac12bc3daabb52d62e804429be30fe75`, tree
`384b09ee4fb4bdcd62de1e25a3f8b2105f358145`. Python 3.12.13.
Core 1.4.0 và native 0.4.6 là ứng viên local, native dùng profile dev.
[Review, hash, import origin](../.maturin/backtest-execution-audit-r4/aud-23/review.json)
· [Census và đối chứng từng method](../.maturin/backtest-execution-audit-r4/aud-23/receipts/verified-census.json)
· [Manifest artifact](../.maturin/backtest-execution-audit-r4/aud-23/receipts/artifacts.sha256).

| Vai trò | Chính | Biến thể | W3 một luồng | Tên ca riêng | Skip/lỗi |
|---|---:|---:|---:|---:|---:|
| [Wheel trực tiếp](../.maturin/backtest-execution-audit-r4/aud-23/receipts/direct.xml) | 2.263 | 70 | 20 | 2.350 | 0 |
| [Wheel từ sdist](../.maturin/backtest-execution-audit-r4/aud-23/receipts/rebuilt.xml) | 2.263 | 70 | 20 | 2.350 | 0 |

Danh sách ca trùng nhau giữa hai vai trò, có ba tên trùng giữa
các suite trong một vai trò. Cả 890 member của quantbt đã đối chiếu
với source và tệp cài. Hai wheel giống nhau từng byte, SHA-256
`0398e0236b77cd015fe12054008b2da976460a32934ba4552c2dfea4905f7cdd`,
cùng ELF AUD-20b. Ghi nhận 51/51 method public trả kết quả,
7 engine tương thích, 16 workload có bằng chứng theo phạm vi
và 2 đường V3 từ chối đúng.

Q121/Data, OMA, MAC và RI giữ phạm vi của từng fixture. Bảy nhóm
lỗi engine đã có phản chứng sau sửa. Không suy ra từ độ phủ
method rằng mọi tổ hợp profile đều đạt. Giữ cảnh báo unordered
OHLC và DCA tĩnh, giới hạn số học AUD-19, sample drawdown và
rủi ro của alpha frozen ở AUD-22. Dữ liệu nến không xác lập
queue, thứ tự giao dịch thật hay parity paper/live. Không thay đổi
claim CI, release hoặc hiệu suất.
[Cleanup cuối](../.maturin/backtest-execution-audit-r4/aud-23/cleanup.json)
tăng trống 433.770.496 byte. Sáu lần thu hồi ghi tổng biến động
trống +2.458.615.808 byte và +44.275 inode tại các thời điểm đo.
Giữ manifest, log, thất bại đầu, wheel và sdist. Cần cài lại
khi chạy tiếp.

## Vòng 5 · Shared account và Dynamic Grid

Goal `quantbt-backtest-execution-audit-round-5` từ `fe68cdf`.
Đọc [P0 causal](../../../QuantBT_P0_Causal_Portfolio_Execution_Upgrade_Request_v1.0.md)
và [P0 trust](../../../QUANTBT_P0_EXECUTION_TRUST_AUDIT_2026_12_11_VI.md),
[Dynamic Grid](../../../alphas/quantbt-dynamic-grid-audit-20261211.zip)
và [phân loại theo hợp đồng](QUANTBT_CAUSAL_PORTFOLIO_EXECUTION_CONFORMANCE_V1_VI.md).
Bản gốc giữ nguyên. Q121 95d4679, RI 3000958, OMA 26aaa56, NEXT-07
d05872d và MAC bcf5a33 không có commit mới ngoài HEAD trên adapter và
alpha_portfolio. MAC sở hữu intent, attribution và snapshot. Q121/OMA
giữ matcher, reservation, fee, gross margin và một ledger vật lý. RI đọc
audit đã đóng. Giữ nguyên các mặc định, ưu tiên hợp đồng hiện có.

* AUD-24 kiểm prefix, native NET nhiều alpha, cùng tick nhận terminal và
  quyết định mới, đảo chiều, partial, funding, phí, margin, caller restore,
  đồng thời nhiều mã và sizing từ NAV đã nhận. Mở rộng actor opt-in trên
  event_driven cho linear quote. Đối chiếu ZIP A01–A19 với ngữ nghĩa
  từng route. Exit cần phản chứng và hồi quy trên nguồn, truy được từng
  khoản phân bổ về receipt và audit gốc hoặc từ chối có lý do.
* AUD-25 chạy lại census trên hai bản cài cùng ELF, thêm ca về lệnh,
  intrabar, BAR1M, portfolio và Dynamic Grid. Đối chiếu Nautilus trên book
  chung, OKX và Binance theo đúng profile. Exit cần nguồn, artifact, roster,
  JUnit, import, ledger và bản ghi giới hạn. CI và public giữ tạm dừng.

Một worker primus-build, tối đa 3 CPU và 8 GiB RAM, 512 MiB cho AUD-24,
1 GiB cho AUD-25. Dự phòng 5 GiB và 100.000 inode. Mỗi lane chỉ thu hồi
scratch sau kiểm inactive, giữ cả log lỗi, manifest, artifact và bằng chứng.

### AUD-24 · Tài khoản chung và các ca phản chứng

[Biên nhận](../.maturin/backtest-execution-audit-r5/aud-24/review.json)
· [Bảng băm đầu vào](../.maturin/backtest-execution-audit-r5/aud-24/receipts/bind.sha256)
· [Hướng dẫn tích hợp](../docs/alpha_portfolio.md#shared-net-targets-across-instruments).
Trên bản cài AUD-23, 305 ca nền đạt. Ba ca mới trước sửa tái hiện
actor chấp nhận fee khác (NAV 19.998 thành 20.080), đổi vốn mở
20.000 thành 1.000 khi restore caller, và tái dùng actor NET flat còn
vị thế ảo. Chặn cả ba tại binding, caller và vòng đời strategy.
Giữ các lỗi harness lúc thu thập ZIP, tick nguyên và so ULP trong log.
Sau sửa đạt 867 tên riêng, gồm chạy ví dụ trong docs, 128 đường giá
V4/V5, 16 kiểm gap, 24 so book NautilusTrader 1.230.0, 60 kiểm
BAR1M sát touch. Cleanup tăng trống 49.008.640 byte.

| Yêu cầu | Đường kiểm và giới hạn |
|---|---|
| S01–05, N01–03, X01, X04, X07 | SharedNettingV1 trên event_driven. Cùng một snapshot NAV từ native cho mọi mã cần sizing tại frontier. 20.000 ở t3, 19.996 ở t12 khi payment t10 nhận t22, 19.986 hoặc 20.006 ở t28. Hai mã, hai owner, multiplier 1/10, bước lot 1/0,5. Nội bộ chuyển 10, bên ngoài chỉ mua 7, attribution 17/−10. Cạnh tranh margin 250 chỉ nhận một lệnh cần 200. CapitalController kiểm 700 dùng, 200 pending, 80+20 hoặc 80+0, partial và cancel qua restore. |
| A01–05, A11, A15, A17–19 | V4/V5 có đường giá, priority gap Open khai báo rõ trong report. V2 là đối chứng unordered. Stop-limit đã arm có thể chờ, GTD giữa bar bị từ chối, OCO nguyên tử tách khỏi hủy do client. |
| A06–10, A12–13 | DOGE crossed placement, effect, reserve, G97, depth và TIF có kiểm riêng. V4 không chứng nhận reserve, liquidity hoặc ACK sàn. OKX newSz gồm đã khớp. Binance USDⓈ-M có thể hủy khi quantity sau sửa không vượt executedQty trên partial. [OKX](https://www.okx.com/docs-v5/en/) · [Binance](https://developers.binance.com/docs/derivatives/usds-margined-futures/trade/rest-api/Modify-Order) · [Nautilus L2](https://nautilustrader.io/docs/latest/concepts/backtesting/fill-prices-and-matching/). |
| A14, A16, X02–03, X05–06, X08–10 | Giữ phạm vi [trust P0](QUANTBT_CAUSAL_PORTFOLIO_EXECUTION_CONFORMANCE_V1_VI.md). Replay accounting cần facts, producer phải giữ cờ observed và FINAL. A16 xóa provenance trước khi gọi engine. OHLC hợp lệ, volume 0 tự nó không chứng minh bar được đệm. Không dùng tape này cho claim execution. |

Bảy hash thành viên ZIP đạt. Chạy nguyên 21 kết quả. 20 trùng tuyệt
đối. A06 chỉ khác IM/MM ở một ULP, giữ đúng số thập phân 0,270993
và 0,006774825. Đây là đối chiếu mô hình, gồm cả hạn chế đã biết.
Alpha owner còn phải chứng minh tín hiệu và giá tham chiếu có thật tại
cutoff. MAC giữ scope IOC tuyến tính cùng quote, chưa ghép nhiều
bracket GTC khác chủ trên một mã. Dùng lại actor cũ cần replay caller
từ request gốc. G5 tự khớp paper/live và H01/H02 đủ kỳ giữ điều kiện
dữ liệu riêng. Không có yêu cầu gửi lệnh sàn.

### AUD-25 · Hai bản cài và kết luận vòng 5

`PASS_LOCAL_SCOPED` trên source/test
`e30156b8af9f8caccef6743ab6c068d62c9a9305`, tree
`c1d1b18907a44984599c1c529f7d84b98d00952e`.
[Build và import](../.maturin/backtest-execution-audit-r5/aud-25/review.json)
· [Từng route](../.maturin/backtest-execution-audit-r5/aud-25/receipts/verified-census.json)
· [Các lượt bổ sung và tổng hợp](../.maturin/backtest-execution-audit-r5/aud-25/receipts/checked-extra.json)
· [Cleanup](../.maturin/backtest-execution-audit-r5/aud-25/cleanup.json).

Core 1.4.0 trực tiếp và dựng từ sdist cùng SHA-256
`c2861033baf0273c004d7fed1f6553f9adf09a52ea09c558b70ffb8873819431`.
Native 0.4.6 dùng lại ELF dev
`0d4eeb409d36b8c446d1cf132dd4479510a1b471b7eb0c7f7884d8260cb67040`
sau đối chiếu Rust, lock, wheel và import Python 3.12.13. Mỗi vai trò
đạt 3.031 ca chính, 70 biến thể, 20 ca W3 và 34 ca bổ sung.
3.155 lượt, 3.152 tên riêng, 0 skip, tập tên khớp nhau. Có 51/51
method public, 7 engine tương thích, 18 workload trong đó hai ca
kiểm từ chối V3. Giữ cảnh báo về hợp đồng legacy. 12 ca rebate ở
lượt bổ sung đầu thiếu minimum_count trong fixture. Đã giữ log,
khai báo 0 và chạy lại đủ 34 ca trên từng vai trò.

| Gate | Kết luận |
|---|---|
| G0 | Ghim đầu vào AUD-24, SHA/tree, nguồn cài và bộ đối chiếu. Chỉ dùng mô phỏng offline. |
| G1 | Mark từ 100 lên 200 ở t8 nhận t22. Tại t12 lượng vẫn 20, t28 thành 22. Khi nhận t11, t12 đã là 22. Đổi vốn 1x thành 4x với 7 lot khả dụng vẫn chỉ khớp 7, không nhân phí theo vốn. |
| G2 | Đạt ma trận public theo từng hợp đồng. Opening gap có hai bid 95/98 tại 92 có thể chọn sibling khác nhau theo priority. Di chuyển liên tục từ 100 chạm 98 trước. Chạy lại L2 và thứ tự hủy G97, giữ giới hạn dữ liệu nến và độ sâu. |
| G3 | Đạt hai mã, cùng một tài khoản linear quote NET, cả mục tiêu đối ứng, phân bổ theo receipt, cold restore, funding và kiểm số nguyên với 1/3/15/20 owner. Đọc NAV từ số thực native rồi chia theo tỷ lệ hữu tỉ. Vẫn tách grant/recall của alpha_portfolio và IOC của SharedNettingV1. |
| G4/G5 | Chưa nghiệm thu lịch sử BB đủ kỳ hoặc tự khớp paper/live. Dữ liệu lịch sử, latency, queue, biểu phí tài khoản thật và receipt reconnect thuộc các claim này. |

Cleanup AUD-25 tăng trống 433.987.584 byte, giữ 89 tệp, kiểm lại SHA
cả AUD-24 và AUD-23. Không còn phản chứng engine chưa xử lý trong
ma trận chạy lần này. CI, PR, tag và phát hành giữ tạm dừng.

## Vòng 6 · Quyền trên lệnh native dùng chung tài khoản

Goal `quantbt-backtest-execution-audit-round-6` từ `5b93d48`.
Theo [P0 và Dynamic Grid](#vòng-5--shared-account-và-dynamic-grid),
[profile HP1–14](QUANTBT_HEDGE_POOL_BAR1M_PORTFOLIO_MARGIN_GUIDE_VI.md)
và [sổ G0–G5](QUANTBT_CAUSAL_PORTFOLIO_EXECUTION_CONFORMANCE_V1_VI.md).
Không có commit mới ngoài HEAD trên alpha_portfolio, financial_hedge
và order_algorithms ở 95d4679, 3000958, 26aaa56, d05872d, bcf5a33.

AUD-26. MAC gắn owner cho từng lệnh và cây bracket trước khi chạy
qua event_driven. OMA/Q121 giữ matcher và ledger, RI đối chiếu
receipt và audit. Kiểm GTC cùng mã nhiều chủ, partial, hedge theo
side, nhiều đồng settlement và portfolio margin trong từng profile
native. Đối chứng lỗi phải chặn phân bổ không có quyền, khớp từng
lot, phí nguyên theo currency, trạng thái lệnh, thanh toán và margin.
Kiểm lại dữ liệu G4/G5. Không giả định tape tự dựng là quan sát sàn.
AUD-27. Kiểm toàn census hai vai trò, thêm kiểm cạnh biên BAR1M,
V4/V5, book và Dynamic Grid. Ghim source, JUnit, wheel, sdist,
ELF và các giới hạn. Một worker primus-build, 3 CPU, 8 GiB RAM,
512 MiB cho AUD-26, 1 GiB cho AUD-27, dự phòng 5 GiB và 100.000
inode. Chỉ thu hồi scratch đã kiểm inactive, giữ lại log và artifact.

### AUD-26 · Phân bổ theo lệnh và sổ native

[API và ví dụ](../docs/alpha_portfolio.md#shared-native-order-ownership) ·
[31 ca cho lớp mới](../tests/q12116/test_shared_owned_orders.py) ·
[416 ca PASS](../.maturin/backtest-execution-audit-r6/aud-26/receipts/final.xml) ·
[Đối chứng trước khi sửa oracle](../.maturin/backtest-execution-audit-r6/aud-26/review.json).

MAC khóa owner bằng command ID, dải ID của từng bracket, opening
và digest của request. Q121 giữ native matcher, cash và margin. OMA giữ
profile và clock. RI dùng projection tại receipt. Mỗi fill nối một
report và một posting, đối chiếu cả biến động tiền từng ví. Ledger dùng
giá vốn chung. Phân bổ bút toán realized cho chủ lệnh đóng không tạo
được PnL riêng như khi chạy một alpha độc lập.

| Ca | Oracle và kết quả |
|---|---|
| Hai GTC cùng mã | A khớp 5, B khớp 3 ở t6 và cùng nhận tại t9. TP của A thoát 2 ở 110. Stop của B thoát đúng 3 ở 85, A còn 3. NAV 19.975. Với OCO trigger, TP 101 bị hủy ở t23, stop 102 hết hạn t90. Với fill, 101 hết hạn t90. Hai assert đầu kỳ vọng sai ID, giữ [trace](../.maturin/backtest-execution-audit-r6/aud-26/receipts/trace.log) và sửa oracle theo hợp đồng từng chế độ. |
| Hedge | Long và Short có funding −1.000/+600 count, NAV cuối 1.066. Restore trước payment và trước receipt giữ nguyên cả hai phía. Thanh lý chỉ giảm hai lot ở bên có mandate. Sai owner bị chặn. |
| Hai settlement | Hai ví còn 1.001 và 19.997 sau phí, funding. FX 1 và 2 cho NAV 40.995. Thử sửa riêng cash, phí, số lot, link, closing wallet và thay mapping sau restore đều bị từ chối. |
| Margin | Native OKX/Binance linear giữ capacity GTC trước khi khớp. Lệnh B bị từ chối, chỉ A trả phí. Pool scenario hai tài khoản cho phép IOC giảm stress, từ chối chiều làm tăng stress. |
| Lệnh | AMEND sau partial đặt tổng 3, đã khớp 2 nên còn 1. Kiểm hai chiều, phí và rebate. Chặn amend/cancel sai owner, chồng dải ID và reduce-only lấy số lot của alpha khác. |
| V4/V5, BAR1M | 112 ca đi từng tick qua entry, TP, SL, đối xứng buy/sell trên Python và Rust, gồm mức đã chạm trước khi vào lệnh. 72 ca hai clock feedback với cursor hữu tỉ và biên ±1 ns. Hai đường OHLC/OLHC chỉ là kịch bản. |
| L2 | [OKX FOK](https://www.okx.com/docs-v5/en/) yêu cầu đủ lượng tại mức cho phép. 12/12 khớp oracle QuantBT. [Nautilus](https://nautilustrader.io/docs/latest/concepts/backtesting/fill-prices-and-matching/) 1.230.0 khớp 6/12. Khi từ chối 5, 6 hoặc 8 lot mà chỉ có 4 lot trong limit, cả hai chiều trên bản đối chứng bật consumption chỉ còn 3 cho IOC sau. QuantBT giữ 7. [6 sai khác giữ nguyên](../.maturin/backtest-execution-audit-r6/aud-26/receipts/extrema.log) và test riêng đặc tính này. |
| G4/G5 | Kiểm [manifest 06:29 UTC và 25.766 dòng funding](../.maturin/backtest-execution-audit-r6/aud-26/receipts/hmd-rebind.json) qua SDK. BTC, ETH, SOL, DOGE, BNB đều 0 khoảng mark 1m. Chưa thấy bộ TriCore 4h/6h và H01/H02 tương ứng. 16 checksum G97 đúng, 4 cặp capture simulated continuous/cold khớp. Chưa có bản xuất giao dịch TS gốc đủ so khớp độc lập. |

ZIP Dynamic Grid chạy lại 21 fixture theo [phân loại vòng 5](#vòng-5--shared-account-và-dynamic-grid).
Cảnh báo unordered là chủ ý của đối chứng legacy. Giữ các giới hạn A16,
clock dữ liệu, queue, phí thực và reconnect. API mới không suy ra
nguồn tape nhân quả. Giới hạn hiện tại là linear, owner riêng cho
reduce thủ công và maintenance theo book, phân bổ theo native profile
đã hỗ trợ. Không gộp các profile thành claim venue đầy đủ.
[Cleanup](../.maturin/backtest-execution-audit-r6/aud-26/cleanup.json)
tăng trống 47.312.896 byte, bảo toàn 75 tệp.

### AUD-27 · Hai bản cài và kết luận vòng 6

Ứng viên `da6e69c110f65181758d2bf3250af1682749236b`, tree
`0e264fff6acd23250d67bab136be508581cd8326`. Local Linux CPython 3.12.13,
core 1.4.0 và native 0.4.6. Wheel trực tiếp và từ sdist trùng SHA-256
`15f2609e431d53c2559e823bc6f6fa99e846b4de4788c4bece9f0e70336323a4`,
đối chiếu 894 thành viên mỗi bản. ELF
`0d4eeb409d36b8c446d1cf132dd4479510a1b471b7eb0c7f7884d8260cb67040`
được kế thừa sau kiểm hash nguồn native và điều kiện build.

| Đối chứng | Wheel trực tiếp | Từ sdist |
|---|---:|---:|
| [Danh sách chính](../.maturin/backtest-execution-audit-r6/aud-27/receipts/roster.txt) | 3.365 | 3.365 |
| Cấu hình endpoint | 70 | 70 |
| WFO một luồng | 20 | 20 |
| [Ngắt và restore khi có hai bracket](../.maturin/backtest-execution-audit-r6/aud-27/extra/test_bracket_resume.py) | 16 | 16 |
| Tổng sau loại ba tên trùng | 3.468 | 3.468 |

[Biên nhận artifact và ba bộ chính](../.maturin/backtest-execution-audit-r6/aud-27/review.json)
· [Đối chiếu cả bốn bộ, import và ELF](../.maturin/backtest-execution-audit-r6/aud-27/receipts/checked-extra.json)
· [Census chi tiết](../.maturin/backtest-execution-audit-r6/aud-27/receipts/verified-census.json).
Toàn bộ JUnit của hai vai trò không có failure, error hoặc skip.
Restore tại t8, t18, t24, t27 cho hai chế độ feedback và hai quy tắc OCO
giữ nguyên từng receipt, vị thế đã nhận và số dư cuối. Kiểm 51/51 method
public, 7 engine tương thích và 18 workload native. Hai workload preflight
portfolio và package xác nhận từ chối V3. Việc một method đã chạy
không chứng nhận mọi tổ hợp tham số của method đó.

Cảnh báo còn hiệu lực trên cả hai wheel. Tránh suy ra thứ tự khi dùng
OHLC unordered. DCA tĩnh có thể còn safety order sau khi thoát.
Portfolio vectorized có thể nhận từng mã theo thứ tự. Nên dùng
native_portfolio khi cần admission cho lần tái cân bằng. Close fallback
khi thiếu high/low không chứng nhận thanh lý nội bar. Chưa thấy sai
lệch QuantBT chưa xử lý trong ma trận này. Sáu khác biệt đối chứng L2,
phạm vi từng profile và điều kiện dữ liệu G4/G5 giữ như AUD-26.

[Cleanup](../.maturin/backtest-execution-audit-r6/aud-27/cleanup.json)
tăng trống 434.196.480 byte, giữ 82 tệp. Cả vòng tăng trống 481.509.376
byte qua hai lần cleanup. Muốn chạy lại cần cài mới từ artifact đã giữ.
Không CI, push, tag hoặc phát hành.

## Vòng 7 · Quyền giảm vị thế và stress chung

Bobby duyệt xử lý các giới hạn vòng 6 và công bố retired cho mô hình
legacy. Cùng nhánh trên dbf272e. Đối chiếu 95d4679, 3000958, 26aaa56,
d05872d, bcf5a33 không có commit riêng thay đổi shared orders,
financial_hedge, financial_replay hay ohlcv_sequence_notice ngoài HEAD.
Theo [hợp đồng AUD-26](#aud-26--phân-bổ-theo-lệnh-và-sổ-native)
và [clock và nguồn dữ liệu](../docs/execution_validation.md).

AUD-28. Q121/OMA kiểm joint stress theo profile declared trên hedge
nhiều ví. MAC khóa quyền thủ công theo số lot thực có và phân bổ IOC
bắt buộc theo vị thế trước fill. RI kiểm receipt, biến động từng ví và
restore. Kiểm các hoán vị, partial, sai profile và đối chứng không đủ
hạn mức. Công bố đường cũ retired cho công việc mới, giữ khả năng đọc
và tái lập nghiên cứu. Kiểm nguồn G4/G5 hiện có. AUD-29 kiểm bản cài
từ wheel và sdist. Mỗi pha một worker primus-build giới hạn 3 CPU,
8 GiB RAM, tăng đĩa tối đa 6 GiB và 1 GiB, dự phòng 5 GiB và 100k
inode. Chỉ thu hồi scratch sau kiểm tra. Giữ artifacts, log, SHA và
ca thất bại. CI và public vẫn dừng.

### AUD-28 · PASS_SOURCE_SCOPED

[Biên nhận](../.maturin/backtest-execution-audit-r7/aud-28/review.json)
và [cleanup](../.maturin/backtest-execution-audit-r7/aud-28/cleanup.json).
578/578 ca Python, trong đó 58 ca phân bổ. Rust đạt 1.076 ca, 12 ca
chạy riêng bằng fixture kiểm soát và 170 ca execution. Giữ log vòng
đầu có một lỗi thuộc tính trong test và mười mẫu kỳ vọng thiếu cờ
`pnl_bounds_established=False`. Kiểm lại với so sánh đủ trường.
Thu hồi 646.012.928 byte thực đo và giữ 355 tệp.

- MAC khóa quyền giảm từ `opening_splits`. Kiểm 6.240 cấu hình nguyên
  signed gồm 2–4 alpha, mọi lượng đóng, đổi thứ tự, thêm owner rỗng,
  phí và rebate. Ép thanh lý 4 trên 6/4 cho 2/2. Đổi lệnh ở t9
  không đổi cách chia tại t5. Giới hạn theo tổng amend lớn nhất.
  Không dùng fill dự kiến làm quyền giảm, không cấp mandate chung
  trên inventory có bracket cần bảo vệ. Cần hợp đồng cấp quyền
  theo fill động cho hai trường hợp này.
- Q121/OMA dùng `financial_joint_hedge_margin_v1` cho ordinary
  orders với pool stress khai báo. Bốn vị thế hai chiều trên hai mã,
  hai ví FX 1 và 2, NAV 1734 → 1726 khi có funding, IM/MM 120/80.
  Kiểm cold restore và thanh lý một phần đúng phía. Giữ gate riêng
  cho tổ hợp này với BAR1M và công thức riêng của sàn.
- [Công bố RETIRED](../docs/ohlcv_execution.md#retired-execution-profiles)
  cho OHLC unordered, DCA tĩnh và portfolio vectorized cũ. V3 tiếp tục
  từ chối. Mọi nghiên cứu mới nên bật lỗi từ RetiredExecutionWarning.
- Data/TS kiểm lại 83 đầu vào alpha và 16 tệp G97. Manifest HMD
  2026-12-12T08:18:51Z khớp 25.766 dòng funding, năm mã đều thiếu
  mark 1m. BB đủ kỳ cần dữ liệu mark đúng nguồn, bộ frozen và lịch
  tương ứng. Tự khớp TS cần intent, ACK, amend, fill, phí, funding
  và snapshot sau reconnect chung tài khoản và clock. Không thay mark
  bằng trade close, không nâng đối chiếu cùng fill thành parity.

### AUD-29 · PASS_LOCAL_SCOPED

Ứng viên `3ff0d30fba2559b75bbea88d443f12e8549075f6`,
tree `9fa128b678c87ee479b2dd218c5e4c81ebfd378d`.
[Hai bản cài](../.maturin/backtest-execution-audit-r7/aud-29/review.json)
có cùng SHA wheel `8207edcfcb1877de2ff5a97b29f696c893d380cc0e9e1223f64cbb281db7773b`
và ELF `0df692b62b74cce288769f9c17a8a753fe225a6b31c215e6cdf474a388c36cf9`.
Mỗi vai trò đạt 3.868 ca chính, 70 biến thể, 20 ca WFO.
Sau khử trùng còn 3.955. Đã đối chiếu 895 file mỗi wheel và ghi nhận
51/51 method, bảy engine tương thích và 18 workload native. Đây là
độ phủ gọi, không bao hàm mọi cấu hình. Giữ sáu khác biệt L2 FOK
với Nautilus 1.230.0 của AUD-26 trong phép kiểm hồi quy.

[13 ca bổ sung](../.maturin/backtest-execution-audit-r7/aud-29/supplemental.json)
đưa tổng lên 3.968 ca phân biệt mỗi vai trò. [Test ghép](../tests/q12116/test_shared_joint_split.py)
chia lệnh Long 4 thành 1+3, 2+2 hoặc 3+1, đổi thứ tự khai báo
hai owner. Cộng trước đúng một phí cố định phát sinh vào ví thứ hai.
So vị thế, tiền từng ví và stress pool với lệnh gốc. Kiểm riêng nhánh
funding và nhánh thanh lý một lot. Chạy lại cả 12 ca sau format,
không cộng lần hai. Ví dụ lấy trực tiếp từ hướng dẫn endpoint đã chạy
với cảnh báo retired nâng thành lỗi, gồm callback V4 và DCA có chủ.
Commit bàn giao chỉ giữ tài liệu và test đã chạy, không thay runtime.

[Cleanup](../.maturin/backtest-execution-audit-r7/aud-29/cleanup.json)
giữ 96 tệp, thu hồi thực đo 434.302.976 byte. Cần cài mới để chạy lại.
Kiểm hash tài liệu cũ với checkout ứng viên và tài liệu cập nhật với
supplemental.json. Giữ điều kiện dữ liệu và quyền giảm vị thế AUD-28.
Không chạy CI, push hay phát hành.

## Vòng 8 · Kiểm bất biến kinh tế

Bobby duyệt trên 4ee9527. AUD-30 kiểm tại nguồn, AUD-31 kiểm
wheel trực tiếp và wheel từ sdist. Mỗi pha một worker primus-build
3 CPU và 8 GiB RAM, tăng tối đa 6 GiB rồi 1 GiB, dự phòng 5 GiB
và 100.000 inode. Thu hồi đúng scratch bị ignore đã kiểm sau khi
khóa SHA. Giữ log lỗi, trace, JUnit, artifact và hồ sơ nguồn.

Q121 kiểm prefix khi đổi tương lai, chuỗi lệnh nhiều trạng thái,
đường giá hữu hạn cùng OHLC, lỗi chủ động cài vào bản thử, đối chiếu
Python/Rust, Nautilus và oracle số nguyên, checkpoint từng biên
event và tái dựng ledger. OMA kiểm maintenance, joint stress BAR1M
và sáu khác biệt FOK. MAC kiểm quyền động theo fill và bảo vệ
bracket cùng mã, RI kiểm receipt. Đối chiếu nguồn BB và TS.
Exit từng phần cần chỉ rõ ca bị chặn, sai khác thực, ca sửa và
giới hạn dữ liệu. Không nâng parity từ kết quả dùng chung fill.
Không đổi mặc định, không CI, phát hành hoặc giao dịch thật.

### AUD-30 · PASS_LOCAL_SCOPED

[Biên nhận](../.maturin/backtest-execution-audit-r8/aud-30/review.json)
và [JUnit](../.maturin/backtest-execution-audit-r8/aud-30/receipts/final.xml).
301 ca Python trên source và native8b, 1.076 engine, 170 execution,
12 control chạy riêng, Clippy hai thư viện. Không cộng lại các lượt
định vị lỗi. [Cleanup](../.maturin/backtest-execution-audit-r8/aud-30/cleanup.json)
giữ 406 tệp, thu hồi thực đo 741.085.184 byte.

| Trách nhiệm | Oracle và kết quả | Biên sử dụng |
|---|---|---|
| Q121 chronology | [16 đường unit tick](../tests/q12116/test_path_and_receipt_oracles.py) đủ 10 bước với cùng O/H/L/C, 128 replay hai chiều Python/Rust V4/V5. Sau entry có 15 đường SL và một TP trên mỗi cấu hình. Đối chiếu thời điểm, giá, phí, OCO và NAV | Không suy xác suất hoặc biên PnL từ nến |
| MAC/RI | [35 chuỗi có seed](../tests/q12116/test_owner_receipt_rights.py), STP, partial, amend tổng, cancel và thay depth tương lai. Fill tại 6 nhận 9 chỉ cấp quyền từ sau 9. Mỗi lệnh giữ tổng lớn nhất qua các revision | `received_fills_v1` tùy chọn, chặn kết quả replay sai trước readback. Không cấp quyền live, tái cấp sau cancel hay kết hợp quyền động với mandate và bracket |
| Q121/OMA | [Bốn mutant](../tests/q12116/test_economic_mutants.py) đều bị bắt sau đối chứng sạch. Đảo ưu tiên liquidation, đảo dấu funding, xóa phí và dùng quyền trước cutoff. Cold restore tại 32 biên trailing và 20 mốc funding/cancel. Dựng lại từng posting ví, reserve và vị thế ra NAV 1.726 | Mutant Python cô lập, chưa đại diện toàn bộ Rust. L2 giữ sáu khác biệt Nautilus đã ghi ở AUD-26 |
| OMA | [Joint BAR1M](../tests/q12116/test_bar1m_joint_margin.py) hai account hedge, một linear market, unit collateral, stress mark, FX V2. Phát hiện trong bản thử đầu khi FX đổi 1→2, stress cũ khiến SELL bị từ chối sau hủy bảo vệ. Native8b dùng cùng FX tại cursor. IOC 2 @83, NAV 44, MM 15. Hồi phục thì không IOC. Khớp cả hai feedback sau restore | Chặn FX shock và haircut. Không suy công thức riêng của sàn. Thanh lý chung chỉ chồng bracket khi agenda BAR1M thu hồi bảo vệ trước IOC. Chia lot theo tồn thực, phí và realized theo lot đã giao |
| Data/TS | [HMD](../.maturin/backtest-execution-audit-r8/aud-30/receipts/hmd-rebind.json) manifest mới, 25.766 dòng funding giữ nguyên, năm mã chưa có mark 1m. Đúng hash 83 đầu vào alpha và 17 tệp G97 gồm manifest | Replay BB đầy đủ và parity tự khớp cần dữ liệu tương ứng. Không thay thế bằng close hoặc dùng fills chung để xác nhận |

Rollback dùng lại cặp core/native AUD-29 và profile cũ, giữ nguyên
artifact đã ghim. Không gửi profile mới cho ELF cũ. Giữ chứng cứ thử
lỗi và cài lại môi trường khi chạy tiếp.

### AUD-31 · PASS_LOCAL_SCOPED

[Hồ sơ cài đặt](../.maturin/backtest-execution-audit-r8/aud-31/review.json)
trên source `b652fcf775f62c34ca760fab412eda2eba9f46d9`,
tree `d4550fe6729bb1ada579d0250cc9331a260fe776`.
Wheel trực tiếp và wheel từ sdist cùng SHA-256
`b4e22862c02b0e033d3bf8e6f522ce94ce7f25b5ca88e239edd6931ef2e929e1`.
Đã đối chiếu import, 895 tệp và ELF
`1dcedfdb3d0079ef962e65c3901336330d9d9436d9bac39a8093a8bae1c8a1ed`.
Bản local vẫn dùng tên 1.4.0/0.4.6. Không suy hỗ trợ từ số phiên bản.
Kiểm `bar1m_joint_hedge_margin_v1` trên cặp đã ghim. Quyết định
version mới và xuất bản thuộc maintainer khi mở lại release.

| Vai trò CPython 3.12.13 | Chính | Biến thể | WFO | Ca phân biệt |
|---|---:|---:|---:|---:|
| [Wheel](../.maturin/backtest-execution-audit-r8/aud-31/receipts/direct.xml) | 3.977 | 70 | 20 | 4.064 |
| [Từ sdist](../.maturin/backtest-execution-audit-r8/aud-31/receipts/rebuilt.xml) | 3.977 | 70 | 20 | 4.064 |

Trùng roster từng suite, không bỏ ca. [Census](../.maturin/backtest-execution-audit-r8/aud-31/receipts/verified-census.json)
ghi nhận 51/51 method, 7 engine tương thích và 18 workload native.
Ví dụ endpoint chạy với cảnh báo retired nâng thành lỗi. Fixture
stat-arb Phase H về atomic admission thiếu High/Low, chỉ kiểm close
fallback. Không dùng nó làm bằng chứng wick hoặc thanh lý nội nến.
Giữ phạm vi AUD-30 và giới hạn FOK, BB, TS. [Cleanup](../.maturin/backtest-execution-audit-r8/aud-31/cleanup.json)
giữ 71 tệp, tăng 434.429.952 byte trống. Phải cài lại khi chạy tiếp.
Không chạy hosted CI, push hay phát hành.

## Vòng 9 · Rủi ro tại biên sự kiện

Bobby duyệt kiểm tiếp trên 3b25951. AUD-32 đối chiếu tổ hợp chưa có
trong AUD-30/31, sửa sai lệch tái hiện và tự kiểm. AUD-33 dùng lại ELF
đúng hash khi Rust không đổi, xác minh hai vai trò installed trên roster
bị ảnh hưởng. Mỗi pha một worker primus-build 3 CPU, 8 GiB, tăng tối đa
1 GiB, dự phòng 5 GiB và 100.000 inode. Thu hồi scratch sau kiểm hash,
giữ nguyên log lỗi, nguồn và artifact. Nếu cần đổi Rust, lập thêm
inventory trước khi build. Không hosted CI, không public.

MAC kiểm quyền giảm khi có inventory được bảo vệ và thanh lý. Q121
kiểm sửa lệnh trên partial, fixing, payment, receipt, commission và
checkpoint qua điểm ngắt. OMA kiểm trailing, book FOK sau partial
và stress BAR1M. RI đối chiếu cutoff người đọc. Exit phải đối chiếu
mốc trước và sau, posting, quyền và khả năng khôi phục với kỳ vọng
độc lập. Không tính lại cùng ca là bằng chứng mới. Data/TS kiểm thay
đổi đầu vào trước khi xác nhận thêm claim.

### AUD-32a · Attribution BAR1M

[Tái hiện trên wheel AUD-31](../.maturin/backtest-execution-audit-r9/aud-32/receipts/read1.log).
MAC đã so giờ nguồn của fixing với giờ chốt fill. Với 10 lot
mở trước fixing, 4 thanh lý sau, readback từ chối tài khoản hợp lệ.
Ca khác trả funding ở C5+25 thay vì C5+26. MAC/RI nay dùng visit
native đã liên kết clock, giữ revision và kiểm lại từng posting.
[65 ca](../.maturin/backtest-execution-audit-r9/aud-32/receipts/fund1.xml)
đạt gồm 13 ca mới. Giữ scratch hoạt động tới exit AUD-32.

### AUD-32b · Quyền giảm và trạng thái qua ngắt phiên

[16 ca](../.maturin/backtest-execution-audit-r9/aud-32/receipts/mixed2.xml)
gồm 12 tổ hợp mới và bốn mutant. MAC cho phép nhận quyền từ
entry độc lập trên cùng tape với bracket và mandate theo pool.
Giữ cap toàn phần trên đúng book. Không cấp quyền từ parent, exit,
IOC cưỡng bức hoặc receipt đồng thời. Với Long có bracket và Short
cùng mã, tại +25 chặn cover, +26 qua kiểm quyền. Mark 100 cho cash
93 và +10/−4. Mark 65 thanh lý hai Long, giữ −6 và cash 41 do
risk chặn cover. Chỉ đối soát sau replay, không dùng để gửi lệnh.
[25 ca khác](../.maturin/backtest-execution-audit-r9/aud-32/receipts/tape2.xml)
ghép partial, amend, cancel, funding, correction, phí, rebate và
trailing qua cold restore. Kiểm fixing ngay trước fill cùng tick và
sau partial, so posting, receipt và tài khoản. Q121 giữ native.

### AUD-32c · PASS_LOCAL_SCOPED

[JUnit source](../.maturin/backtest-execution-audit-r9/aud-32/receipts/final.xml)
đạt 140 ca, gồm [93 ca mới](../.maturin/backtest-execution-audit-r9/aud-32/review.json)
và 47 hồi quy. OMA chặn cấu hình thiếu bảng collateral settlement
của từng thành viên trước khi mở phiên. Trước sửa, phiên mở nhưng
từ chối lệnh vì không định giá được. Kiểm hai hướng stress, đảo
thứ tự, khôi phục và IOC. FX shock và haircut chỉ nghiệm thu ở
định giá trên dữ kiện cố định. BAR1M chủ động chỉ stress mark.

Q121 kiểm spot với cả hai phía và ca thiếu vốn. Trên sổ linear,
sau IOC ăn một phần, post-only bị từ chối rồi FOK và IOC kế tiếp,
QuantBT đúng oracle độc lập 12/12. Sáu ca thiếu một lot trong limit
khác Nautilus ở depth cho lệnh kế. Giữ sai khác có kiểm chứng,
không tính là parity hoặc thêm sáu nguyên nhân mới.

[Manifest HMD](../.maturin/backtest-execution-audit-r9/aud-32/receipts/hmd-sync.json)
giữ digest AUD-30. Kế thừa 25.766 dòng funding, năm mã BB thiếu
mark 1m. Hash gói G97 giữ nguyên. Chưa chứng nhận tự khớp độc lập.
[Cleanup](../.maturin/backtest-execution-audit-r9/aud-32/cleanup.json)
giữ 96 tệp, tăng dung lượng trống 47.325.184 byte.

### AUD-33 · PASS_LOCAL_SCOPED

Ứng viên `49de2ffa42ffe72751f52a45d5c7e4cd1bf36719`, tree
`67fae83645b8dc064f9f6023f8f21cbb71028d91`. CPython 3.12, core
1.4.0, native 0.4.6 local. Đã đối chiếu đầu vào Rust với AUD-30,
giữ ELF `1dcedfdb3d0079ef962e65c3901336330d9d9436d9bac39a8093a8bae1c8a1ed`.
[Hai wheel và sdist](../.maturin/backtest-execution-audit-r9/aud-33/receipts/artifacts.sha256)
được dựng từ ứng viên. Hai wheel có chung SHA-256
`f0ca9874d157f4c465831d4ef1052daa7609ac7d19ae7ba850ad12796c8a688b`.

[Direct](../.maturin/backtest-execution-audit-r9/aud-33/receipts/direct.xml)
và [dựng lại từ sdist](../.maturin/backtest-execution-audit-r9/aud-33/receipts/rebuilt.xml)
cùng đạt 432/432 ca, không bỏ qua. Mỗi lượt gồm 81 ca mới trong
Git, 12 ca đối chứng mới bằng harness local, 339 hồi quy. Đã so
từng ID, dấu vết gọi API được theo dõi, import, ELF và 896 tệp
trong mỗi gói với source và bản cài. [Biên nhận](../.maturin/backtest-execution-audit-r9/aud-33/review.json).
Kiểm danh mục 51 method và 18 workload. Phạm vi chạy theo
[24 tệp](../.maturin/backtest-execution-audit-r9/aud-33/receipts/roster.txt)
chịu ảnh hưởng. 4.064 ca AUD-31 giữ nguyên trên SHA cũ.

MAC tiếp tục giới hạn quyền theo receipt ở replay, giữ chỗ cho
toàn bộ mandate cùng phía, loại inventory đang bảo vệ. OMA giữ
giới hạn stress BAR1M nêu ở AUD-32c. Giữ sai khác FOK, điều kiện
dữ liệu BB và TS. Không suy ra parity paper/live hoặc công thức
riêng của venue. [Cleanup](../.maturin/backtest-execution-audit-r9/aud-33/cleanup.json)
giữ 37 tệp, tăng dung lượng trống 407.638.016 byte. Cần cài mới
trước khi chạy lại. CI và phát hành vẫn dừng.

## Vòng 10 · Tranh chấp thanh khoản và khôi phục

Bobby duyệt kiểm tiếp từ a57d267. AUD-34 sinh tape có seed cố định
và kiểm chứng độc lập. MAC đối soát từng chủ, Q121 kiểm volume và
posting, OMA kiểm thay đổi lệnh sát maintenance, RI kiểm receipt.
So kết quả sau đổi phần đuôi, hoán vị owner, đặt lại phiên ở ranh giới
bút toán. Giữ seed, ca thu nhỏ và log lỗi nếu phát hiện sai khác.
AUD-35 kiểm installed direct và rebuilt trên roster chịu ảnh hưởng.
Dùng lại cặp AUD-33 khi đầu vào và hash không đổi. Exit yêu cầu
không lệch oracle trong tập đã công bố, nêu rõ nợ và nguồn còn thiếu.
Mỗi pha một worker primus-build 3 CPU, 8 GiB, tăng tối đa 1 GiB,
dự phòng 5 GiB và 100.000 inode. Chỉ thu hồi scratch sau khi giữ
hash và JUnit. Không CI, phát hành hay suy rộng ra venue.

### AUD-34 · PASS_LOCAL_SCOPED

[136 ca source](../.maturin/backtest-execution-audit-r10/aud-34/receipts/final.xml)
và [sáu đối chứng](../.maturin/backtest-execution-audit-r10/aud-34/receipts/control.xml).
Dùng ID pytest cùng seed từng hàm để tái hiện. Mỗi seed khởi tạo
Random riêng. Các lần chạy lại cùng tình huống chỉ đếm một lần.

| Phạm vi | Ca | Điều kiện đối chiếu |
| --- | ---: | --- |
| [Bốn alpha](../tests/q12116/test_seeded_owner_priority.py) | 24 | Seed 100–111, hai phía, giảm total giữ ưu tiên, tăng mất ưu tiên, fill khi cancel chờ, phí hoặc rebate, nhận từng phần hoặc lũy kế, đổi depth cuối và thứ tự khai chủ |
| [Pool](../tests/q12116/test_seeded_pool_race.py) | 24 | Sửa hoặc hủy có hiệu lực trước, đúng, sau t5. Với hủy tại t5, IOC có quyền dùng depth. Hủy tại t6 bỏ lượt t5, chỉ thử lại nếu có mandate và quote t12. Đối soát shortfall, từng phần sở hữu và cold restore |
| [BAR1M](../tests/q12116/test_seeded_bar1m_funding_arrival.py) | 32 | Seed 20261212 đến 20261227, hai feedback, dùng Decimal kiểm breach lúc phát hiện và lúc IOC tới sau funding, giữ số dư và vị thế cũ trước công bố |
| [Sổ L2](../tests/liquidity_q12109/test_seeded_depth_replay.py) | 16 | Seed 740–755, 384 lệnh IOC/FOK xen hai phía, snapshot, absolute và delta. Tính lại phí mỗi mức, cả hai ví và NAV, 80 lần khôi phục theo request gốc |
| [V4/V5](../tests/q12116/test_seeded_bracket_walks.py) | 8 | Seed 711–722, 192 replay Python/Rust có gap, đi từng tick OHLC và OLHC, hai phía, một exit và một sibling bị hủy |
| [Trailing](../tests/q12116/test_seeded_trailing_retry.py) | 32 | Seed 9137–9152, hai phía, kích hoạt khi chạm hoặc vượt ngưỡng, khớp một phần, hồi giá, fixing cùng tick hoặc sau fill và thanh toán nhận muộn |

[Đối chứng âm](../.maturin/backtest-execution-audit-r10/aud-34/test_sensitivity.py)
đổi từng đầu vào sau lần chạy sạch. Cả sáu bị bắt bởi assertion
trong ca đích khi bỏ phí, hủy muộn, đảo funding, đổi path, đổi FOK
thành IOC hoặc dời partial. Không sửa binary. Các log fifo0, depth0–2
và trail0 giữ lỗi fixture gồm thiếu trường, thiếu CarryBundle, hạn
mức callback của helper, sai root khi restore và ID trùng.
Không tìm thấy lỗi runtime mới trong tập này. Giữ quyền giảm động
ở replay. Không suy rộng quy tắc maintenance trên GTC thông thường
sang BAR1M. [Cleanup](../.maturin/backtest-execution-audit-r10/aud-34/cleanup.json)
tăng 47.329.280 byte, giữ 70 tệp.

### AUD-35 · PASS_LOCAL_SCOPED

Mã kiểm `011c8b415fe5a778b5eda61c9c183445c01185d2`, tree
`63d68cb8323bfae9ca26268a0a3854bec2b19883`. Source runtime, cấu hình
đóng gói và Rust không đổi từ 49de2ff. Dùng lại cặp AUD-33, cài
offline riêng hai vai trò. [Wheel trực tiếp](../.maturin/backtest-execution-audit-r10/aud-35/receipts/direct.xml)
và [wheel dựng từ sdist](../.maturin/backtest-execution-audit-r10/aud-35/receipts/rebuilt.xml)
mỗi bên đạt 190/190 gồm 136 mới và 54 hồi quy, không skip.
[Đối chiếu](../.maturin/backtest-execution-audit-r10/aud-35/review.json)
khớp ID ca, dấu vết API được theo dõi, import, wheel, ELF và 896
tệp mỗi gói với source. 51 method và 18 workload là kiểm danh mục.
Không cộng lượt chạy lặp hoặc sáu đối chứng âm vào độ phủ mới.

Q121 giữ sáu sai khác FOK với Nautilus khi thiếu một lot. MAC kiểm
quyền ở replay, OMA giữ stress mark ở BAR1M chủ động. Data/TS
đối chiếu hash các đầu vào đã ghim. [Manifest](../.maturin/backtest-execution-audit-r10/aud-34/receipts/hmd-sync.json)
trùng AUD-32, giữ bằng chứng cũ và giới hạn mark 1m của BB,
không xác nhận tự khớp paper/live. [Cleanup](../.maturin/backtest-execution-audit-r10/aud-35/cleanup.json)
tăng 94.642.176 byte, giữ 30 tệp. Đã dừng hai bản cài tạm.
Không cần quyết định xử lý lỗi runtime trong tập này. Duy trì
tạm dừng CI và phát hành theo quyết định của Bobby.

## Vòng 11 · Đối chiếu kinh tế giữa các endpoint

Bobby duyệt AUD-36–37 từ 55aa36f. Q121 đối chiếu event-driven
chronological V4/V5 Python/Rust và native event, MAC đối chiếu
native_portfolio, OMA kiểm BAR1M, RI giữ cutoff. Đóng băng intent
và dữ liệu tổng hợp trước khi chạy. So giá trị kinh tế tại các mốc
cùng điều kiện thực thi. Phân biệt giờ lệnh đủ điều kiện, ghi sổ,
nhận báo cáo và sự khác nhau của tài khoản spot và linear. Kiểm
phí, vị thế, tiền và NAV theo phép tính độc lập, có ca lệch clock
chủ ý. Lưu phản ví dụ nhỏ nhất và sửa lỗi trong phạm vi khi có.
AUD-37 kiểm installed hai vai trò, dùng lại artifact nếu không đổi
đầu vào. Mỗi pha một worker primus-build, 3 CPU, 8 GiB, tăng tối
đa 1 GiB, dự phòng 5 GiB và 100.000 inode. Chỉ dọn scratch khi đã
bảo toàn hash nguồn, artifact và bằng chứng. Không CI và phát hành.

AUD-36 tái hiện lỗi journal trên native AUD-33. Cập nhật inventory
trước build Rust offline lên 6 GiB tăng thêm như AUD-30. Giữ dự phòng,
worker và giới hạn RAM. Scratch gồm cả Cargo target riêng.

### AUD-36 · PASS_LOCAL_SCOPED

MAC và Q121 đã tái hiện lỗi trên wheel AUD-33. Trong 32 ca đối chứng,
[12 ca Rust V4/V5](../.maturin/backtest-execution-audit-r11/aud-36/receipts/before2.log)
dừng khi ghi journal. Ví dụ, hiệu hai số thực 0,18 và 0,17 nhỏ hơn
lượng khớp một lot 0,01. Sau khi định cỡ, Python và Rust lấy hiệu số lot
của mục tiêu và tồn kho thực rồi đổi về đơn vị giao dịch một lần.
Giữ quy tắc cho lệnh trực tiếp, bước 0, giới hạn đếm chính xác và kiểm
journal. [Hướng dẫn](../docs/conditional_execution.md#portfolio-sizing-and-risk).

- [142 ca linear](../tests/q12116/test_endpoint_target_equivalence.py).
  32 ca trên đã đạt. Kiểm phần khớp còn lại, thay mục tiêu và định cỡ
  theo units, notional, weight. 80 seed dùng chung tape định trước và
  nến một phút có giá mở bằng giá đóng. So từng mốc với Decimal cho V4
  và V5 Python/Rust, native_portfolio trực tiếp và prepared. Giữ vị thế
  qua fixing, kiểm phí, trượt giá, multiplier, funding, IM, MM và NAV.
  Đối chứng đảo long 1 sang short 1 ở 08:00 UTC với Open 110, Close 100
  cho NAV V4 10.021 và V5/portfolio 9.999. V4 nhận funding 1 sau khi
  đảo, V5/portfolio trả 1 trước khi đảo. Không ép đồng nhất clock.
- [18 ca round trip và đối chứng](../tests/q12116/test_endpoint_roundtrip_equivalence.py).
  Native event lifecycle V4/V5, portfolio và BAR1M spot ở hai chế độ
  feedback trả cùng giá trị cuối khi đủ thanh khoản và phí trùng nhau.
  Mua 5 ở 100 rồi bán 120, phí 5 và 6 cho NAV 20.089. Kiểm cả reserve
  và receipt trễ 20 ns. Khi còn bid 100, sell limit 100 bị STP hủy,
  sell limit 101 khớp ở 120. FX định giá spot cố định 100.
  Đây là chính sách mô phỏng đã khai báo cho fixture.

[Biên nhận](../.maturin/backtest-execution-audit-r11/aud-36/review.json)
gồm 678 ca Python và 1.258 ca Rust tính cả 12 control chạy riêng.
Clippy đạt. Giữ log lần biên dịch lỗi borrow, các lần sửa phép kiểm
cột vị thế, dấu chi phí funding và điều kiện STP.
[Cleanup](../.maturin/backtest-execution-audit-r11/aud-36/cleanup.json)
thu hồi quan sát 683.732.992 byte. Chuyển AUD-37 để kiểm hai bản cài.

### AUD-37 · PASS_LOCAL_SCOPED

Ứng viên df5b12beb339669064d1d46655d5003e5a865c6e, tree
5343776c3bb6ddc8e0b9af7d45886edfd2ad1362, core 1.4.0 và native
0.4.6 local. [Hai vai trò](../.maturin/backtest-execution-audit-r11/aud-37/review.json)
đạt cùng 678/678 ca, không skip. Mỗi vai trò có 30 cảnh báo từ
đối chứng portfolio legacy và DCA tĩnh đã retired. Wheel trực tiếp
và wheel từ sdist trùng SHA-256 83aa35075667c5812638927a7459d8c7be7ba7f3685c234c343e429bd3b6fefd.
Cả hai nạp ELF 6ef2ad4bf4ea6fd2a1ffbda2af6c6f05b9687f0fd5ad4371c51ccbd595bdb4e0.
So khớp 896 tệp với source, từng ID kiểm và số lần gọi endpoint.
Danh mục 51 method và 18 workload không đổi. Phạm vi kiểm kinh tế
là các route ở AUD-36. Các facade dùng chung matcher nên oracle
Decimal và các đối chứng khác clock vẫn cần thiết.

[Cleanup](../.maturin/backtest-execution-audit-r11/aud-37/cleanup.json)
tăng 414.478.336 byte trống, bảo toàn 37 tệp. Muốn chạy lại cần cài
mới. Không đổi điều kiện về quyền giảm động của MAC, stress BAR1M
của OMA, sáu sai khác FOK Nautilus của Q121 hay bằng chứng BB và TS.
Không suy ra parity venue hoặc chuyển chứng nhận từ local sang CI.

## Vòng 12 · Vốn chung và thanh khoản hữu hạn

Bobby duyệt từ 912a8aa. AUD-38 kiểm cùng tài khoản linear với nhiều
alpha, giới hạn IM và khối lượng. Q121 quyết định khả năng nhận lệnh,
giữ chỗ, sửa, khớp và bút toán. OMA xác định thứ tự fixing, payment
và kiểm maintenance. MAC phân bổ theo lượng thực, RI chỉ đọc đến
receipt. Kiểm ngay dưới, tại và trên ngưỡng, dư lệnh sau partial,
sửa bị từ chối, lệnh đến sau, phân bổ funding và thanh lý có giới hạn.
Dùng số nguyên hoặc phân số độc lập, đối chứng đuôi và khôi phục lạnh.
Giữ phản ví dụ, sửa lỗi có thể lặp lại trong phạm vi, không nới quyền.
AUD-39 chạy lại roster ảnh hưởng trên hai bản cài, dùng lại bộ AUD-37
nếu đầu vào không đổi. Exit cần đối chiếu từng posting và số dư, quyền
owner, trạng thái rủi ro, nêu rõ khác biệt và nợ. Mỗi pha một worker
primus-build, 3 CPU, 8 GiB RAM, tối đa 1 GiB đĩa tăng thêm hoặc 6 GiB
ở AUD-38 nếu phải dựng lại native. Dự phòng 5 GiB và 100.000 inode.
Chỉ dọn scratch sau kiểm hash, giữ log lỗi và artifact. Không CI,
phát hành, dữ liệu mới hoặc suy rộng sang venue.

### AUD-38 · PASS_LOCAL_SCOPED

[346 ca nguồn](../.maturin/backtest-execution-audit-r12/aud-38/review.json)
gồm 120 ca mới và 226 hồi quy. Không còn sai lệch runtime đã tái
hiện trong ma trận này. Giữ nguyên mã thực thi df5b12b.

- [60 ca lệnh nhiều chủ](../tests/q12116/test_shared_capital_pressure.py).
  IM 20%, MM 5%, phí 1%, một ví quote. Long và short kiểm ngay dưới,
  tại và trên ngưỡng. Ba alpha dùng chung giới hạn khối lượng. Sau khi
  khớp 3/5, giảm tổng xuống 4 chỉ giữ 1 lot. Tăng bị từ chối giữ 2 lot
  và ưu tiên cũ. Tăng được nhận mất ưu tiên. Kiểm từng posting, phí,
  vị thế, funding, dự trữ, NAV và phần thiếu IM/MM. Fixing t12 đứng
  trước hai fill cùng mốc, tính 3 lot. Tại t13 tính 9 lot. Hạch toán
  t16, client nhận t25. Kiểm chia IOC bắt buộc theo lượng thực,
  giới hạn 5 lot và depth 1, 4, 7. Khôi phục lạnh sau từng lần
  giao phản hồi, so sáu trang audit với lượt liên tục.
- [60 ca IOC hai mã](../tests/q12116/test_shared_ioc_capacity_clock.py).
  Phân biệt chuyển nội bộ và khớp ngoài. Hai cam kết 10 lot tại giá
  100 cần 402. Sau partial 7/10 và giải phóng dư, cần 342, hoặc 349
  nếu đã trả 7 funding. Kiểm cả funding credit và thay thứ tự khai báo.
  [Hướng dẫn](../docs/alpha_portfolio.md#shared-net-targets-across-instruments).

[Sáu đối chứng âm](../.maturin/backtest-execution-audit-r12/aud-38/test_sensitivity.py)
đạt riêng khi thay depth, fixing, tổng amend, giờ hủy, dấu funding
hoặc vốn. Giữ cả log thử nghiệm sai handshake, thay đổi risk frame
khi append và phép so sánh ID xuyên hai lịch lệnh. Dùng cùng root khi
restore. ID báo cáo thay đổi theo vị trí phản hồi trong dòng chung,
kiểm riêng với giá, lượng và clock. [Cleanup](../.maturin/backtest-execution-audit-r12/aud-38/cleanup.json)
tăng 47.333.376 byte. Chuyển AUD-39 trên đúng bộ AUD-37.

### AUD-39 · PASS_LOCAL_SCOPED

Commit kiểm thử 5b90138dec36df91c4694eefc22f5b9fe39ef857, tree
9a4257a9f69afc7844f3d7ec4e3c7823be91d8cc. Runtime df5b12b không đổi.
[Biên nhận installed](../.maturin/backtest-execution-audit-r12/aud-39/review.json).
Cài mới từ hai wheel AUD-37 trùng hash, dùng chung ELF 6ef2ad4b.
Mỗi vai trò đạt 346/346 ca, không skip. Cùng 896 tệp khớp source,
cùng ID kiểm thử và lượt gọi API theo từng ca. Danh mục 51 phương
thức và 18 workload giữ nguyên. Không suy rộng từ roster này ra
toàn bộ các tổ hợp endpoint. [Cleanup](../.maturin/backtest-execution-audit-r12/aud-39/cleanup.json)
tăng 94.646.272 byte, giữ 30 tệp. Muốn chạy lại cần cài mới.

Không có lỗi mới cần quyết định trong vòng 12. Phạm vi chứng minh
là fixture gross NET và IOC hai mã. Q121 giữ giới hạn một lần thử
cho mỗi mandate. Ở gross thông thường, hủy hiệu lực t20 cho phép
lượt kiểm t20, hủy t21 không cấp lại quyền dùng quote t22. MAC giữ
kiểm quyền giảm động ở replay. OMA giữ phạm vi BAR1M và stress riêng.
Không bổ sung bằng chứng BB, parity TS hoặc thay đổi kết luận FOK
Nautilus. CI và phát hành tiếp tục tạm dừng.

## Vòng 13 · Độ phân giải và thứ tự trong nến

Bobby duyệt từ 34a6322. AUD-40 dùng giá tổng hợp có thứ tự, giữ
clock chiến lược, lot, lượng khả dụng và điều kiện phí cố định trong
từng phép so. Q121 kiểm bracket, OCO, trailing, gap và thứ tự với
maintenance trên event V4/V5 và intrabar. OMA kiểm riêng cursor,
trigger, quyền khớp và posting BAR1M, MAC đối soát NAV, RI giữ cutoff.
So chuỗi tick với nến phút và nến gộp khi cùng lần chạm đủ điều kiện.
Dùng đối chứng mất thứ tự hoặc đổi clock để thể hiện giới hạn.
Không nội suy các mức giữa hai phút có gap. Không dùng OHLC trade
thay mark hay depth. Lưu phản ví dụ, sửa lỗi tái hiện trong phạm vi.
AUD-41 cài lại hai vai trò, kế thừa artifact đã ghim khi nguồn trùng.
Exit cần giá, thứ tự, phí, NAV hoặc lý do khác biệt được giải trình,
có đối chứng âm, kiểm lại các route bị ảnh hưởng và lưu hash.
Mỗi pha một worker primus-build, 3 CPU, 8 GiB RAM, tăng tối đa
1 GiB đĩa hoặc 6 GiB AUD-40 khi cần dựng native. Dự phòng 5 GiB và
100.000 inode. Dọn đúng scratch, giữ log và artifact. Không CI,
phát hành, thay đổi profile, dữ liệu mới hoặc chứng nhận venue.

### AUD-40 · Sửa ưu tiên maintenance đúng tại stop

**PASS_LOCAL_SCOPED** trên nguồn và ELF 430f3cbd. Cặp cũ AUD-37
[trượt 8/24](../.maturin/backtest-execution-audit-r13/aud-40/receipts/before.log).
Một lot ở 100, phí 0, MM 10%, vốn Long 19 hoặc Short 21. Tại 90
hoặc 110, equity bằng maintenance 9 hoặc 11. Đổi đoạn cuối tới 79
hoặc 119 khiến hai tỷ lệ nội suy lệch một bước số thực. Stop thắng
sai khi gộp nến, NAV 9 hoặc 11 thay vì 0 theo chính sách thanh lý
của profile. Q121 chặn đoạn tính risk tại mức bảo vệ đầu tiên.
Cùng oracle [đạt 24/24](../.maturin/backtest-execution-audit-r13/aud-40/receipts/fix.log),
kể cả vốn vừa đủ vượt ngưỡng. V4 và V5 đã đúng ở ca hòa. Giữ
nguyên giao diện và clock. Khi tái hiện cần ghép đúng core và ELF,
làm mới cache Numba. Rollback cả cặp về AUD-37 chỉ để đối chứng lỗi.

- [104 ca chronology](../tests/q12116/test_resolution_chronology.py)
  dùng bước giá nguyên dưới dạng bar phẳng từng giây, tổng hợp 60
  và 120 giây. Đối chiếu Long/Short, giá, phí, NAV, OCO, gap, cập
  nhật trailing, ưu tiên risk và Rust nhiều TP. Tín hiệu V5 dùng
  Close trước phút đầu. Probe đầu gửi tại quan sát mở đã bị từ chối.
- [30 ca native](../tests/q12116/test_resolution_bar1m.py) tách
  quan sát trigger khỏi quote, đối chiếu stop-limit qua gap và
  cold restore trước receipt, hai chế độ feedback, mark và depth
  của pool. Dịch 5 tick cả trục giá để khớp fixture BAR1M 95/92/105.
  So cùng trigger, giữ điều kiện khớp lệnh con theo profile.
- [Kết quả](../.maturin/backtest-execution-audit-r13/aud-40/review.json)
  134 mới và 619 hồi quy đạt, sáu đối chứng âm bắt đủ sai lệch.
  Rust 1.076 + 170 và 12 control chạy riêng đạt, Clippy đạt.
  [Cleanup](../.maturin/backtest-execution-audit-r13/aud-40/cleanup.json)
  tăng 687.575.040 byte trống. Giữ log, hash và artifact.
- Mất đảo chiều, gap hoặc mốc trailing khi gộp có thể đổi kết quả
  hợp lệ. Không suy ra đường tick thật, parity venue, BB hay paper/live.

### AUD-41 · Kiểm lại hai bản cài

**PASS_LOCAL_SCOPED** trên fb0a59ac950c1fcd4ca5462ee0376f67364f5b01,
tree f0f0fe2e74edd6b532fda11d597570646ad8d2e4.
[Biên nhận hai vai trò](../.maturin/backtest-execution-audit-r13/aud-41/review.json)
ghi 753/753 mỗi vai trò, không bỏ qua, cùng ID và dấu vết gọi endpoint.
Hai wheel core 1.4.0 có cùng SHA-256 f0961c2c…, 896 tệp khớp source.
ELF 0.4.6 cùng hash 430f3cbd…. Đã đối chiếu danh mục 51 method và
18 workload. Chỉ nghiệm thu các ca trong [danh sách](../.maturin/backtest-execution-audit-r13/aud-41/receipts/roster.txt).
[Cleanup](../.maturin/backtest-execution-audit-r13/aud-41/cleanup.json)
tăng 417.394.688 byte trống, giữ artifact và log. Cần cài lại khi chạy mới.
Giữ các giới hạn dữ liệu và parity của AUD-40. CI và phát hành vẫn dừng.

## Vòng 14 · Độ chính xác tại ngưỡng kinh tế

Duyệt từ 2a4faba. AUD-42 lập ca mới độc lập trước khi sửa. Q121
đối chiếu làm tròn giá hai chiều, lot, phí và ký quỹ sau phí.
OMA kiểm reserve và funding theo đơn vị sổ, ngưỡng thanh lý.
MAC đối chiếu tài khoản, RI giữ clock đọc lại. Dùng số nguyên hoặc
Decimal, thay đổi quy mô vốn, so sát dưới, bằng và trên ngưỡng,
ghi kết quả trước và sau. Giữ dung sai đã công bố và profile cũ.
Exit cần ca mới bắt lỗi thực hoặc đối chứng âm, chạy lại hồi quy
chịu ảnh hưởng, giữ log lỗi và hash. AUD-43 kiểm cả hai vai trò
installed với cùng ELF, đối chiếu danh sách test và nguồn. Mỗi
pha một worker primus-build, 3 CPU, 8 GiB RAM, đĩa tăng tối đa
6 GiB AUD-42 và 1 GiB AUD-43, dự phòng 5 GiB và 100.000 inode.
Chỉ dọn scratch đã kiểm kê. Không mở CI, phát hành hay data mới.

### AUD-42 · Đối chứng ngưỡng và sửa runtime

**PASS_LOCAL_SCOPED**. [Đối chiếu](../.maturin/backtest-execution-audit-r14/aud-42/review.json)
dùng 196 ID mới, 130 ca sai trên cặp của AUD-41 và 66 ca đối chứng
đạt. [Lần đầu](../.maturin/backtest-execution-audit-r14/aud-42/receipts/baseline.xml)
hoàn thành JUnit nhưng tiến trình kết thúc 143 trước khi lưu exit.
[Lặp lại](../.maturin/backtest-execution-audit-r14/aud-42/receipts/replication.xml)
xác nhận đúng từng ID và mã lỗi pytest 1. Các biến thể cùng nguyên nhân
được đếm theo ca kiểm.

- Q121 [108 ca intrabar](../tests/q12116/test_intrabar_economic_frontiers.py)
  trên reference, Numba và Rust, long/short. Scale giá 1, 1.024 và
  1.048.576. Bỏ phần bù 1e-12 khi làm tròn giá thị trường sau khi
  kiểm cửa sổ tối đa 2 ULP và 1e-8 tick. Với tick 1, giá mua cao hơn
  100 đúng 3 ULP cần khớp 101. Kiểm lượng 7 lot ở −9, −8, 0, +8 ULP
  và ba ngưỡng min notional. Dùng lot đã khớp cho phí, biến thiên
  giá và funding. Ba lot 0,1 tại 100, đòn bẩy 32 và phí 1/32 đủ
  IM khi vốn bằng 1,875. Với giá 10, debit 3/32 và MM 3/128, vốn
  cao hơn 15/128 một ULP phải giữ vị thế. Bằng MM sau trừ thì thanh lý.
- Q121/OMA [40 ca V4/V5](../tests/q12116/test_event_economic_frontiers.py)
  kiểm preview và ghi sổ qua kết quả thực, cả hai hướng. Tính lại
  phí theo lot tại thanh lý V1/V2. Khi thanh lý 0,1 rồi 0,2, đối soát
  tự dựng vị thế từ fill theo bước lượng trong metadata, tránh dư lẻ
  khi đã đóng hết. Giữ cách đọc cũ nếu thiếu bước. Lần thử đầu sai
  mốc funding đã được sửa về 08:00 UTC. Kiểm lại cũng bắt lỗi bản
  sửa trả phí kiểu scalar NumPy. Đã chuyển về float và giữ log lỗi.
- MAC/OMA [48 ca vốn](../tests/q12116/test_reserve_economic_frontiers.py)
  kiểm hai owner GTC, partial, hủy, phí tối thiểu và chênh một đơn vị
  vốn, gồm checkpoint phía controller quanh 2^53 và tới 2^60.
  Cả 48 ca đã đạt trên bản cũ. Không đổi chính sách phân bổ.
- [Sau sửa](../.maturin/backtest-execution-audit-r14/aud-42/receipts/final.xml)
  đạt 196 mới và 1.720 hồi quy. [Tám đối chứng](../.maturin/backtest-execution-audit-r14/aud-42/receipts/challenge.xml)
  gồm sáu thay đổi độc lập ở đầu vào và hai fill sai lưới. Rust
  engine 1.076, execution 170 và 12 ca chạy riêng đạt, Clippy đạt.
  Còn cảnh báo cấu hình manifest lúc dựng. Các tỷ lệ, giá và tổng số
  dư vẫn có giới hạn binary64. Khi thừa số vượt miền tái dựng thập
  phân, dùng phép nhân binary64. Chưa chứng nhận venue hoặc dữ liệu mới.

[Cleanup](../.maturin/backtest-execution-audit-r14/aud-42/cleanup.json)
tăng 686.026.752 byte trống, giữ 390 tệp và xác minh hash.
AUD-43 cài mới hai vai trò từ commit đã kiểm.

### AUD-43 · Đối chiếu hai bản cài

**PASS_LOCAL_SCOPED** trên 01aab54e407f7ee2511bf42e5d0084c2a518f437,
tree d4e70a0f6ae89940dc58849f1615daa198bd93c8. [Biên nhận](../.maturin/backtest-execution-audit-r14/aud-43/review.json)
ghi core 1.4.0 trực tiếp và dựng lại từ sdist có wheel giống từng byte
ddfe9491…, cùng ELF native 0.4.6 2b2536ff…. Đã so đủ 896 tệp package
với source và kiểm import từ đúng bản cài. [Wheel trực tiếp](../.maturin/backtest-execution-audit-r14/aud-43/receipts/direct.xml)
và [wheel từ sdist](../.maturin/backtest-execution-audit-r14/aud-43/receipts/rebuilt.xml)
đều đạt cùng 1.916 ID trong [40 module](../.maturin/backtest-execution-audit-r14/aud-43/receipts/roster.txt).
Mỗi vai trò có 196 ca mới và 1.720 ca hồi quy. Hai bản ghi lời gọi
giống nhau ở 1.077 ca có đi qua điểm đo. 51 method và 18 workload
là số khai báo được đối chiếu. Giới hạn bằng chứng theo AUD-42.
[Cleanup](../.maturin/backtest-execution-audit-r14/aud-43/cleanup.json)
tăng 417.550.336 byte trống, giữ 37 tệp và kiểm lại hash. Cần cài
lại cho lần chạy sau. Giữ CI và phát hành ở trạng thái tạm dừng.

## Vòng 15 · Sai số tích lũy và đối soát dài hạn

Từ 25ad128, AUD-44 dùng sổ Decimal độc lập trên dữ kiện tổng hợp,
so từng mốc fill, vị thế, phí, funding, NAV và quyết định kinh tế.
Kiểm hàng nghìn fill, chia lệnh, đảo chiều, funding nhiều kỳ, thanh
lý từng phần, tranh chấp vốn nhiều owner và restore với seed cố định.
Phản chứng trên cặp AUD-43 trước sửa và kiểm độ nhạy bằng đầu vào sai.
Q121 giữ vai trò ghi sổ, OMA sở hữu funding và thanh lý, MAC reserve
và phân bổ, RI chỉ đọc. Không thêm ledger sản xuất hay đổi profile.
Exit cần tách test mới và hồi quy, ghi nguyên nhân, giới hạn, hash,
cleanup. AUD-45 xác minh hai vai trò cài offline cùng ELF, provenance,
JUnit và roster. Một worker primus-build 3 CPU, 8 GiB RAM, dự phòng
5 GiB và 100.000 inode, tăng tối đa 6 GiB AUD-44, 1 GiB AUD-45.
Chỉ xóa scratch thuộc từng pha sau kiểm tra. Giữ log lỗi, artifact,
bằng chứng. Không mở CI, phát hành hay dùng dữ liệu mới.

### AUD-44 · Ghi nhận phần dư và đối soát

**PASS_LOCAL_SCOPED**. [Trước sửa](../.maturin/backtest-execution-audit-r15/aud-44/receipts/before.xml)
có 34/52 ca mới thất bại trên cặp AUD-43. Các ID gồm nhiều biến thể
của cùng nguyên nhân. [Sau sửa](../.maturin/backtest-execution-audit-r15/aud-44/review.json)
đạt 52 mới và 2.206 hồi quy trong [58 module](../.maturin/backtest-execution-audit-r15/aud-44/receipts/final-roster.txt).
Sáu cảnh báo là DCA tĩnh đã retired. Rust engine 1.077, execution
170 và 12 ca riêng đạt, Clippy đạt, còn cảnh báo cấu hình manifest.

- Q121 [đối chứng Decimal](../tests/q12116/test_long_ledger_decimal.py).
  14 ca quanh hạn mức vốn. Mỗi phí 1/16.384 bằng một phần tư ULP
  ở vốn 2^40 + 2^26 cộng 0,0625 hoặc 0,125. Sau 2.048 fill, chi
  phí đúng là 0,125. Trước sửa có lệnh thiếu 0,0625 vẫn được nhận
  hoặc Rust dừng ở đối soát owner. Giữ sai số cộng bằng TwoSum khi
  đánh dấu, ghi phí, funding và preview, theo cùng trạng thái sổ.
  Đã đối chiếu intrabar reference, Numba và Rust, V4/V5 Python và Rust.
- Tám ca đảo chiều trong 1.200 bar sau mốc đầu, seed 731. Theo dõi
  bằng tiền mua bán cơ sở cộng tồn kho theo mark, 1.051 hoặc 2.102
  fill, 150 mốc funding. Sửa oracle thử ban đầu ở mốc cuối. V4 khớp
  về flat trước fixing, V5 nhận lệnh sau fixing. Debit hoặc credit
  khác 0 ở 149 hoặc 150 mốc tương ứng.
- OMA kiểm tám ca thanh lý 128 lot trong 44 phần long hoặc 43 phần
  short. NAV khớp từng bar với Decimal dựng từ phí sau làm tròn từng
  thành phần binary64. So biểu phí thập phân lý tưởng, có chênh tối
  đa một ULP trong mẫu. Giữ cả hai kiểm tra riêng.
- MAC có 18 đối chứng đạt từ đầu. Ba owner cạnh tranh vốn sát biên,
  giữ và nhả reserve, partial, amend, funding nhận muộn, cưỡng chế
  khớp theo depth. Khôi phục nhiều lần theo seed 13, 41, 97, so từng
  posting, sáu trang audit, receipts, tồn kho và NAV.
- [Bốn đường stream](../tests/q12116/test_residual_stream_restore.py)
  kiểm V4/V5 qua tám lần cold restore mỗi chuỗi, seed 75 và 96.
  Trạng thái giao dịch, reset và checkpoint native giữ phần dư.
  Dùng tiền tố QBTEQ001 trong body nếu phần dư khác 0. Không thêm
  byte khi phần dư bằng 0. [Kiểm đọc tiếp](../.maturin/backtest-execution-audit-r15/aud-44/receipts/readback.xml)
  trên hai packet do ELF vòng 14 tạo đạt. Dùng cặp đã ghim cho
  checkpoint mới. Rollback cần packet cùng bản cũ, replay lại prefix
  nếu cần phục hồi các phí đã mất từ trước.
- Tự kiểm bắt lỗi đọc PnL từ phép trừ hai NAV đã làm tròn, lỗi cộng
  dồn riêng phí và funding ở audit, và [tám lỗi portfolio](../.maturin/backtest-execution-audit-r15/aud-44/receipts/portfolio-regression.xml)
  do bản sửa thử đọc trường Python trên adapter Rust. Đã trả snapshot
  về đúng owner, kiểm phép chiếu ngược và dùng fsum khi ULP vốn lớn
  hơn dung sai. [Bảy đối chứng](../.maturin/backtest-execution-audit-r15/aud-44/receipts/sensitivity.xml)
  bắt bỏ phần dư, đảo dấu funding, giảm vốn, bỏ phí và thay NAV ±1 ULP.
  [Kết quả cuối](../.maturin/backtest-execution-audit-r15/aud-44/receipts/final.xml).
- [Cleanup](../.maturin/backtest-execution-audit-r15/aud-44/cleanup.json)
  tăng 688.095.232 byte trống, giữ 401 tệp. Cần AUD-45 trên cùng ELF.
  Q121 giữ giới hạn binary64 cho giá, tỷ lệ, NAV và quyết định dưới
  độ phân giải NAV. RI không nhận thêm claim về parity từ các ca
  tổng hợp. Không đổi lịch funding, default, venue hay mở CI.

### AUD-45 · Nghiệm thu hai bản cài dài hạn

**PASS_LOCAL_SCOPED** trên e1e86319087972ba790889bf6921bc865252cc4f,
tree e4f47be0da07500f35c66f1561888f912d51b3ab. [Biên nhận](../.maturin/backtest-execution-audit-r15/aud-45/review.json)
xác minh core 1.4.0 trực tiếp và dựng lại từ sdist cùng SHA-256
07453648…, native 0.4.6 cùng ELF 2b080ee1…, đúng import và 897 tệp
package khớp source. [Wheel trực tiếp](../.maturin/backtest-execution-audit-r15/aud-45/receipts/direct.xml)
và [wheel từ sdist](../.maturin/backtest-execution-audit-r15/aud-45/receipts/rebuilt.xml)
đều đạt cùng 2.258 ID, gồm 52 mới và 2.206 hồi quy, sáu cảnh báo
retired DCA. [Roster](../.maturin/backtest-execution-audit-r15/aud-45/receipts/roster.txt)
có 58 module. So khớp lời gọi trong 1.195 ca có qua điểm đo. Kiểm
khai báo 51 method và 18 workload, chỉ nghiệm thu phần có test.
[Cleanup](../.maturin/backtest-execution-audit-r15/aud-45/cleanup.json)
tăng 417.865.728 byte trống, giữ 37 tệp và xác minh hash. Cài lại
khi chạy mới. Giữ giới hạn AUD-44 về binary64, phiên bản checkpoint
và dữ liệu tổng hợp. Chưa mở hosted CI hoặc phát hành.

## Vòng 16 · Sự kiện cạnh tranh cùng timestamp

- AUD-46 từ 83f6d02. Q121 giữ matcher và ledger, OMA giữ clock và
  maintenance, MAC giữ phân bổ, RI đọc kết quả. Kiểm hoán vị các
  khoản đồng thời độc lập và đối chứng thứ tự có ưu tiên, funding,
  partial, amend/cancel, reserve, bracket OCO, trailing và thanh lý.
  Dùng fixture tổng hợp, oracle Decimal hoặc số nguyên và ngắt ở
  biên checkpoint được phép. Ghi thất bại trên nền, sửa gap tái hiện,
  chạy lại ca mới và các module chịu ảnh hưởng, kiểm đối chứng âm.
- AUD-47 kiểm cùng roster trên wheel trực tiếp và dựng từ sdist,
  cùng ELF, đối chiếu nguồn, ID, hash, JUnit và biên nhận cleanup.
  Mỗi lượt một worker qua primus-build, tối đa 3 CPU, 8 GiB RAM.
  Đĩa tăng thêm 6 GiB cho AUD-46, 1 GiB cho AUD-47, dự phòng 5 GiB
  và 100.000 inode. Chỉ thu hồi scratch đã kiểm trong từng thư mục
  .maturin/backtest-execution-audit-r16. Giữ logs, JUnit, script và
  artifact. Giữ nguyên profile, clock, tạm dừng CI và phát hành.

### AUD-46 · Ma trận sự kiện và đối chứng

- [Giá trị sát biên](../tests/q12116/test_simultaneous_account.py) dùng
  cả sáu hoán vị ba mã, hai clock V4/V5, Python và Rust. Trước sửa,
  funding 0,009 + 7/1024 − 0,009 cho ra 0,006835937500000002 ở hai
  thứ tự. Khi vốn cao hơn 31/1024 đúng một bước binary64, hai thứ
  tự này làm NAV về 0 thay vì 0,023437500000000003. Sổ ba vị thế
  tại giá 1, 0,1 và 0,1 còn có lỗi từ chối chân thứ ba hoặc thanh lý
  sau payment do cộng dồn MM. Kiểm cả MM bằng equity và thấp hơn.
- [Phản hồi](../tests/q12116/test_same_tick_feedback.py) ngắt sau
  từng callback, kiểm lại theo chuỗi, kể cả cùng thời điểm. Profile
  có amend ngay và cancel trễ hai nhịp. So lệnh đến 11/12/13 với
  quote tại 12. Fixing ở 12 chỉ tính 3 lot trước quote, ở 13 tính
  10 lot. Với 10 lot, NAV trước payment cao hơn MM một đơn vị.
  Payment 19 hoặc 20 dẫn tới thanh lý 4 lot theo depth tại 22.
  Payment 21 không thay đổi lần kiểm tại 20. Receipt cùng đến ở 25.
  Kiểm chiều long/short, từng reserve, fee, posting và shortfall.
  Kiểm hai chủ bracket OCO trigger/fill và trailing khớp từng phần.
- [Hai ví](../tests/q12116/test_same_tick_wallets.py) đảo ưu tiên
  quote, payment và danh sách owner. Hai chủ, hai mã, hai settlement,
  hai đợt fill tại 8 và 12. Báo cáo funding và fill cùng đến ở 15.
  NAV dùng FX 1 và 2. Không giả định hai ví có cùng đơn vị.
- [Báo cáo](../tests/q12116/test_simultaneous_funding_report.py)
  kiểm khoản 0,01 nằm giữa hai khoản đối ứng 85.899.345,92.
  Từng entitlement phải còn nguyên, tổng tài khoản chỉ post một lần.
  Trên bản đầu, ledger đã sửa nhưng Python vẫn kiểm tổng cũ và
  Rust còn cộng tuần tự PnL các owner. Phải kiểm cả báo cáo sau đóng.

### AUD-46 · Kết quả đối chiếu nền

- [179 ca đầu](../.maturin/backtest-execution-audit-r16/aud-46/receipts/baseline.xml)
  trên hai wheel vòng 15 có 64 ca thất bại, gồm 24 về funding, 32
  về margin, 4 sau restore qua bar và 4 về định giá biên. Cộng
  [16 ca hai ví](../.maturin/backtest-execution-audit-r16/aud-46/receipts/wallet-old.xml)
  và [8 ca báo cáo](../.maturin/backtest-execution-audit-r16/aud-46/receipts/large-old.xml)
  thành 70 ca thất bại trên 203 ca mới. Đây là số ca theo biến thể.
- Q121 sửa phép cộng cùng thời điểm bằng math.fsum và phần dư
  không chồng lấn trong Rust. Tính lại IM và MM của danh mục
  dự kiến, kể cả FOK replacement. Xét lần lượt từng fill theo
  ưu tiên sẵn có. Áp dụng cùng cách cộng cho biên giá và đường
  cắt MM. Không thêm epsilon vào điều kiện cấp vốn hay thanh lý.
- [Bản đầu 07bc11e9](../.maturin/backtest-execution-audit-r16/aud-46/receipts/final.xml)
  qua 2.486 ca. Thử tiếp [quy mô chênh lệch](../.maturin/backtest-execution-audit-r16/aud-46/receipts/large.xml)
  còn 6 ca lỗi. Q121 sửa tổng PnL chủ lệnh và bút toán tổng
  trong journal, giữ từng leg để bộ đọc đối chiếu độc lập.
  [Ca báo cáo](../.maturin/backtest-execution-audit-r16/aud-46/receipts/scale.xml)
  trên ELF b5ea9f64 xác nhận đủ sáu fill, funding ròng 0,01,
  PnL đã đóng −0,01 và sai số reconcile bằng 0.
- Giữ nhật ký biên dịch đầu lỗi quyền truy cập trường prices
  và hai lần kiểm thử có giả định fixture sai. Đã sửa clock
  amend/cancel và mức cash để tách tác động của short MM.
  Packet từ vòng 15 có QBTEQ001. Kiểm mới yêu cầu đúng tag này.
  Các lần đầu vẫn giữ trạng thái lỗi trong thư mục receipts.

**AUD-46 PASS_LOCAL_SCOPED** theo [biên nhận](../.maturin/backtest-execution-audit-r16/aud-46/review.json).
[Roster cuối](../.maturin/backtest-execution-audit-r16/aud-46/receipts/candidate.xml)
đạt 1.605/1.605, gồm 203 mới và 1.402 hồi quy. Hai cảnh báo
RetiredSequenceWarning cho profile cũ. Rust đạt 1.078 engine,
170 execution và 12 ca có bộ kiểm soát riêng. Clippy đạt. Bảy
[đối chứng âm](../.maturin/backtest-execution-audit-r16/aud-46/receipts/controls.xml)
bắt cộng tuần tự, post trễ, sai dấu và nhân đôi phí.
[Restore](../.maturin/backtest-execution-audit-r16/aud-46/receipts/restore.xml)
đọc đúng hai packet V4/V5 vòng 15 với partial và cancel đang chờ.
[Cleanup](../.maturin/backtest-execution-audit-r16/aud-46/cleanup.json)
tăng 721.182.720 byte trống, giữ 758 tệp. Cần cài lại để tái kiểm.

Giới hạn do Q121 theo dõi gồm binary64 từng leg, chi phí quét qua
instrument để tính lại margin sau thay đổi inventory, và replay dữ
liệu cũ nếu bản cũ làm tròn mất một leg. Không suy diễn tốc độ.
OMA và MAC chỉ xác nhận các profile đã kiểm, ngắt theo callback
hoặc bar hợp lệ. Thứ tự nội bộ giao dịch nguyên tử và queue sàn
thực không nằm trong phép thử. RI chỉ dùng kết quả theo phiên bản.
AUD-47 đã duyệt, cần xác minh artifact trên commit runtime.

### AUD-47 · Đối chiếu hai bản cài

**PASS_LOCAL_SCOPED** trên aeaa715cad6c086c48644ec20e8883342831a3d3,
tree 72fa7b9b40a53ca28d3f93f9efcd1d09b2fe39a8.
[Biên nhận](../.maturin/backtest-execution-audit-r16/aud-47/review.json)
ghi hai wheel core 1.4.0 giống nhau từng byte, SHA-256 849a4f9c…,
native 0.4.6 dùng cùng ELF b5ea9f64…, import đúng thư mục cài.
897 tệp package khớp source. [Wheel trực tiếp](../.maturin/backtest-execution-audit-r16/aud-47/receipts/direct.xml)
và [wheel dựng từ sdist](../.maturin/backtest-execution-audit-r16/aud-47/receipts/rebuilt.xml)
đạt cùng 1.605 ID, gồm 203 ca mới và 1.402 hồi quy trên
[34 module](../.maturin/backtest-execution-audit-r16/aud-47/receipts/roster.txt).
Hai cảnh báo retired cho OHLC unordered. Lời gọi qua điểm đo khớp
trên 930 ca. Có kiểm khai báo 51 method, 18 workload. Một số
kiểm thử thuần nạp thẳng file nguồn để cô lập phép tính.
[Cleanup](../.maturin/backtest-execution-audit-r16/aud-47/cleanup.json)
tăng 397.508.608 byte trống, giữ 37 tệp và kiểm lại hash.
Cần cài mới để chạy lại. Đóng vòng theo giới hạn AUD-46.
Không mở CI, publish hay chứng nhận parity venue.

## Vòng 17 · Đóng vị thế và đối soát lịch sử

AUD-48 do Bobby duyệt từ 7b04e8f. Q121 giữ matcher, cash và outcome,
MAC giữ phân bổ, OMA giữ funding và liquidation, RI đọc báo cáo.
Đối chiếu fill thực, tài khoản và kết quả theo episode. Tạo fixture mới
cho đảo chiều qua zero, scale-in, partial exit, chuyển inventory giữa
alpha, correction sau đóng, maker rebate, phí nhiều đồng tiền, thanh
lý và restore. Dùng oracle độc lập từ dòng tiền, kiểm chiều đối xứng,
đối chứng âm và readback. Tái hiện trên cặp vòng 16 trước khi sửa.
Ghi lỗi, kiểm lại các route bị ảnh hưởng và giữ riêng phần chưa hỗ trợ.

AUD-49 kiểm SHA/tree, core trực tiếp và dựng từ sdist trên cùng ELF,
import, hash, roster, JUnit, source và cleanup. Một worker primus-build,
3 CPU, 8 GiB, đĩa tăng thêm tối đa 6 GiB AUD-48 và 1 GiB AUD-49.
Giữ dự phòng 5 GiB và 100.000 inode. Chỉ dọn scratch của từng bước
trong .maturin/backtest-execution-audit-r17 sau kiểm kê, giữ artifact,
log và chứng cứ. Giữ CI và phát hành tạm dừng.

### AUD-48 · Đối soát từ fill đến kết quả đóng

Trên cặp đã cài vòng 16, [148 ca mới](../.maturin/backtest-execution-audit-r17/aud-48/receipts/before.xml)
cho 28 đạt, 96 sai số so với oracle chính xác và 24 lần Rust dừng
ở đối chiếu PnL theo chủ lệnh với NAV. Phân nhóm theo nguyên nhân
để tránh đếm một lỗi nhiều lần.

1. **Q121 · Giá vốn.** Mua 1 ở L, thêm 2 ở L+1, bán 1 ở L+2,
   bán 4 ở L+3 rồi mua lại 2 ở L+2. Dòng tiền khớp cho hai episode
   là +6 và +2. Với L bằng 2^34, việc nhân lại VWAP đã làm tròn
   cho ra +5,999996185302734 ở episode đầu trên Python. Giữ phần dư
   theo lượng tuyệt đối trước multiplier, giải phóng theo số lượng
   thực đóng và hết phần cũ tại zero hoặc khi đổi chiều. Áp dụng cho
   journal và từng owner, bao gồm mark, termination và forced fill.
2. **Q121 và RI · Cộng PnL khi chia nhỏ.** Bản sửa đầu còn sai
   [24 ca](../.maturin/backtest-execution-audit-r17/aud-48/receipts/slices.xml)
   với 5, 6, 9 lần thoát một lot. Giá mua và bán có cùng tổng giá
   trị nhưng PnL còn lệch khoảng 10⁻¹⁶. Giữ cả phần mất khi trừ và
   khi cộng PnL đã thực hiện vào lần phân bổ sau. Kiểm hòa vốn và
   hai phía cách đúng 1/16, không dùng ngưỡng ép về zero.
   [Oracle dòng tiền](../tests/q12116/test_closed_book_invariance.py)
   dùng Fraction, các mức biểu diễn được chính xác và hai chiều trên
   V4/V5 Python/Rust. Hai lần thanh lý có phí thường 1/512 và phí
   bổ sung 1/256 phải khớp lỗ gộp 94 và tổng phí thực.
3. **MAC và OMA · Lịch sử tài khoản.** [28 ca](../tests/q12116/test_closure_history.py)
   giữ kết quả đúng từ nền. Giao 7 lot từ A sang B tại 110 rồi trả
   lại 1, 3 hoặc 6 tại 95. Toàn tài khoản chỉ có hai fill bên ngoài
   tại 100 và 103, phí 4, NAV 20.017. Đổi thứ tự owner vẫn giữ đúng
   sổ. Hai ví có rebate maker, phí taker và funding trái dấu kết thúc
   ở 1.034 và 20.019, NAV 41.072 với FX cố định 1 và 2. Kiểm cả hai
   vai trò vào và ra qua cold restore từng callback. Tách thời điểm
   đặt để lệnh chờ khác mã không còn vai trò phí chưa xác định.
   Hợp đồng đó vẫn từ chối dự phóng mơ hồ. Với V6 isolated và pooled
   cross, funding đổi từ −1 lên +2 chỉ ghi thêm +3. Hai biến thể còn
   lại xóa debit và tăng credit. Receipt t33 quyết định đưa alpha vào
   báo cáo, kiểm riêng quan sát t32 và t35 qua ba mốc checkpoint.
4. **Q121 · Restore và rollback.** [16 ca](../tests/q12116/test_entry_cost_restore.py)
   so toàn bộ snapshot owner và outcome khi ngắt sau từng bar với
   phiên chạy liền. Native durable và bar stream ghi QBTAC001 khi
   còn dư giá vốn hoặc PnL đóng một phần cần mang theo, có thể đi
   cùng QBTEQ001. Reader cũ cần dùng packet cũ cùng artifact. Hai
   checkpoint vòng 16 đọc lại được. Hai archive trước sửa giữ số
   liệu lịch sử. Chạy lại từ trước fill bị ảnh hưởng để tính lại.
   [Hướng dẫn người dùng](../docs/ohlcv_execution.md) nêu giới hạn
   và cách đối chiếu. Python lưu weighted_entry_cost_remainder_v1
   cho observer chronological. Không thay matcher hay quyền cấp vốn.

Giữ mọi lượt lỗi. Lượt đầu vướng Clippy ở cách đọc khối 8 byte và
các lỗi fixture về đơn vị tick, clock quan sát, so mảng, latency,
vai trò phí chờ và thụt dòng. Lượt collection đầu thiếu Hypothesis
trong môi trường consumer. Dùng dependency 6.164.0 đúng lock từ
venv repo sau đường dẫn core và native trong cả hai vai trò.

**PASS_LOCAL_SCOPED** theo [biên nhận](../.maturin/backtest-execution-audit-r17/aud-48/review.json).
[JUnit](../.maturin/backtest-execution-audit-r17/aud-48/receipts/candidate2.xml)
đạt 1.856/1.856 trên 39 module, gồm 148 ca mới, 1.708 hồi quy và
hai cảnh báo retired cho OHLC unordered. Rust đạt 1.079 engine,
170 execution, 12 ca kiểm riêng và Clippy. [Sáu phép thử âm](../.maturin/backtest-execution-audit-r17/aud-48/receipts/challenge.xml)
đều bắt được sai số cố ý. [Bốn lần đọc lịch sử](../.maturin/backtest-execution-audit-r17/aud-48/receipts/readback.xml)
khớp producer vòng 16. Ruff đạt trên ba module mới và entry_basis.
Kiểm F401 toàn file còn import cũ EVENT_LIFECYCLE_V4_CHRONOLOGICAL
trong native_event.py từ nền, ngoài diff nghiệp vụ.
[Cleanup](../.maturin/backtest-execution-audit-r17/aud-48/cleanup.json)
tăng 721.285.120 byte trống, giữ 734 tệp. Cần cài mới để chạy lại.
Q121 giữ giới hạn binary64 với số lượng, giá và multiplier bất kỳ.
OMA, MAC và RI giữ giới hạn profile, FX cố định và nguồn chứng cứ.
Chưa suy rộng sang đối soát tài khoản thật hoặc mọi đường thực thi.

### AUD-49 · Hai vai trò cài offline

**PASS_LOCAL_SCOPED** trên b477733f1296fb582b5724bb9f063ca623b8aa12,
tree f144b3acc290fd77bec27856f3ba4eac4134ab0c.
[Biên nhận](../.maturin/backtest-execution-audit-r17/aud-49/review.json)
ghim wheel core 1.4.0 SHA-256 55c915fe54c9…, native 0.4.6 ELF
d26bc3cf3775…, CPython 3.12, import và 897 tệp trùng source.
[Trực tiếp](../.maturin/backtest-execution-audit-r17/aud-49/receipts/direct.xml)
và [dựng từ sdist](../.maturin/backtest-execution-audit-r17/aud-49/receipts/rebuilt.xml)
đều đạt cùng 1.856 ID, gồm 148 mới và 1.708 hồi quy trên
[39 module](../.maturin/backtest-execution-audit-r17/aud-49/receipts/roster.txt).
Hai cảnh báo retired ở mỗi vai trò. Danh mục có 51 phương thức
và 18 workload. Trace trùng nhau trên 800 ca có lời gọi được ghi
nhận, bao gồm 18 phương thức public QuantBTEndpoint. Một số phép
kiểm thuần dùng source trực tiếp. Phạm vi theo AUD-48.
[Cleanup](../.maturin/backtest-execution-audit-r17/aud-49/cleanup.json)
tăng 417.128.448 byte trống, giữ 37 tệp, đã kiểm hash. Cần cài
lại trước khi chạy lại. Đóng vòng 17 local. CI và phát hành tạm dừng.

## Vòng 18 · Thanh khoản và số dư từng lệnh

Bobby duyệt AUD-50 từ b471014 trên nhánh causal. Q121 giữ matching
và reserve, OMA giữ profile, MAC phân bổ sau fill, RI đọc receipt.
Kiểm giao giữa giá giới hạn và giá thực, nhiều partial, đổi giá
và lượng, cancel/replace, post-only, IOC/FOK, OCO, trailing, bracket
nhiều tầng và tranh chấp depth. Đối chiếu từng bước bằng sổ độc lập
theo số nguyên hoặc số biểu diễn chính xác, thử đảo thứ tự, thay
tương lai, cắt phiên hợp lệ, kiểm absence của bút toán thừa.
Ràng buộc theo route hiện có. Sửa lỗi tái hiện và chạy hồi quy.

AUD-51 kiểm hai bản cài và SHA/tree sau AUD-50. Tái dùng artifact
nếu nguồn và hợp đồng đóng gói không đổi. Một worker primus-build
3 CPU và 8 GiB. AUD-50 tối đa 6 GiB, AUD-51 tối đa 1 GiB tăng
thêm, duy trì 5 GiB và 100.000 inode. Chỉ dọn scratch đã kiểm kê
của từng phase trong .maturin/backtest-execution-audit-r18, giữ
artifact, log, lỗi, oracle và biên nhận. CI và phát hành vẫn dừng.

### AUD-50 · Biên nhận theo giá và số dư

**PASS_LOCAL_SCOPED** từ b471014, runtime b477733. [Lịch sử 17 vòng](QUANTBT_EXECUTION_AUDIT_CHANGELOG_R01_R17_VI.md)
đối chiếu 58 commit và 181 path. Không phát hiện sai lệch runtime
mới từ 246 ca dưới đây. Giữ mã thực thi và mặc định hiện hành.

- **Q121 và MAC** · [76 ca depth và reserve](../tests/q12116/test_order_depth_cash_path.py).
  Mỗi prefix kiểm quote khả dụng, quote giữ, base nhận, lệnh và
  chi phí theo fill. Partial 2 lot tốn một phí, còn bốn lot có thể
  tốn bốn phí. Dịch một đơn vị quanh cận vốn khi đổi giá sang 104,
  khớp ở 103 và 104, kiểm lại cancel và quyền dùng depth còn lại.
  Kiểm priority khi giảm, tăng, sai giá post-only và thiếu tiền.
  Hai alpha chia 7 lot tại ba mức. Đảo tên trong bảng ánh xạ,
  đổi chiều, so IOC/FOK/GTC/post-only, kiểm từng cash posting và
  position posting, ngắt sau từng callback ở nhánh đảo thứ tự.
- **OMA và Q121** · [90 ca bảo vệ](../tests/q12116/test_protection_cash_partition.py).
  Bracket bốn TP dựa trên 40 lot thực khớp. Khi TP1 nhận 3 ở 110
  rồi 7 ở 120, TP2 chỉ nhận 3 ở 120. Stop thoát 20 và 7 tại 90
  sau khi phần giữ được giải phóng. Kiểm phí từng fill, trailing
  quanh 105 khi hồi giá. BAR1M kiểm volume 10–23, lệnh thường và
  TP cùng giá 106. Đảo priority qua thời điểm trigger, so giá từng
  fill, số dư khả dụng và reserve sau khi chuyển sang phút thứ hai.
  Kiểm hai chế độ feedback, cold restore sau seal trước receipt ở
  volume 11, 15 và 21.
- **Q121 và RI** · [80 ca thay lệnh](../tests/q12116/test_oco_capacity_replacement.py).
  Python và Rust V4/V5, hai chiều, hai hướng gap, capacity 0–4.
  FOK thay TP cần đủ 3 lot ở lượt của mình. Khi thất bại, IOC sau
  vẫn dùng phần đủ quyền, OCO cũ giữ đường thoát cho số còn lại.
  Đối chiếu trạng thái lệnh, giá thực, phí, vị thế và NAV.

[Biên nhận](../.maturin/backtest-execution-audit-r18/aud-50/review.json)
và [JUnit](../.maturin/backtest-execution-audit-r18/aud-50/receipts/candidate.xml)
ghi 931/931, gồm 246 mới và 685 hồi quy. Ruff đạt trên ba module.
Hai cảnh báo OHLC retired và một cảnh báo record_property trong
xunit2, thuộc tính depth_ledger vẫn có trong XML. Giữ lần probe lỗi
do thêm book vào request mà chưa cập nhật capability. Tạo lại
FinancialExecutionRequestV1 để handshake phản ánh book thực.
[Bảy đối chứng âm](../.maturin/backtest-execution-audit-r18/aud-50/receipts/mutations.xml)
phát hiện nhả tiền sớm, nhầm owner, ghi trùng reserve, tăng depth,
bỏ phí, trailing sớm và nhân đôi stop.
[Cleanup](../.maturin/backtest-execution-audit-r18/aud-50/cleanup.json)
tăng 49.078.272 byte trống, giữ 65 tệp.

**Giới hạn.** Q121 dùng [queue bảo thủ](../docs/upgrades/q121-09/queue_latency_limits.md).
Khi tăng size phải xếp lại theo lượng hiển thị, có thể khớp ít hơn.
OMA giữ [fill-OCO](../docs/upgrades/q121-10/policy_examples.md) với
khoảng chờ giải phóng TP trước khi dùng lại inventory cho stop.
Đối chiếu venue cần trace đúng profile. BAR1M chỉ theo đường giá
đã khai báo. MAC dùng tài khoản linear và phí cố định trong ca
tranh chấp. Không mở rộng sang parity thật hoặc mọi profile risk.

### AUD-51 · Hai bản cài vòng 18

**PASS_LOCAL_SCOPED.** Ứng viên kiểm thử `ff8ce7d3e32654fc058ed5640c8c7542b8aedee1`,
tree `5ff1ea74309c6afb1097e1bf5c841a5f6922cb52`.
[Những file thay đổi](../.maturin/backtest-execution-audit-r18/aud-51/receipts/changed-from-producer.txt)
từ `b477733f1296fb582b5724bb9f063ca623b8aa12` chỉ gồm kiểm thử và tài liệu.
Đã kiểm lại hash trước khi cài mới offline core 1.4.0 và native 0.4.6
từ artifact giữ lại của vòng 17. Hai wheel có cùng SHA-256 bắt đầu
bằng `55c915fe54c9`, cùng ELF `d26bc3cf3775`. Kiểm nguồn import độc lập
và 897 file trong mỗi package khớp cả wheel lẫn source.

[Wheel trực tiếp](../.maturin/backtest-execution-audit-r18/aud-51/receipts/direct.xml)
và [wheel dựng từ sdist](../.maturin/backtest-execution-audit-r18/aud-51/receipts/rebuilt.xml)
đều đạt 931/931. Cùng 246 ca mới và 685 hồi quy, trùng ID với AUD-50.
Mỗi vai trò có hai cảnh báo dự kiến từ V2 unordered OHLC đã retired.
Kiểm thuộc tính depth_ledger trên cả ba JUnit, số dư cuối của ca
đối chứng là 19.085 quote và 9 base, không còn giữ tài sản.
[Bản ghi gọi hàm](../.maturin/backtest-execution-audit-r18/aud-51/receipts/direct-method-calls.json)
khớp giữa hai vai trò. 838 ca gọi tổng cộng 10 method công khai khác
nhau của QuantBTEndpoint. [Danh mục](../.maturin/backtest-execution-audit-r18/aud-51/review.json)
khai báo 51 method và 18 workload. Giữ giới hạn đã nêu ở AUD-50.

[Cleanup](../.maturin/backtest-execution-audit-r18/aud-51/cleanup.json)
tăng 98.131.968 byte trống và 2.030 inode. Giữ 33 tệp, kiểm lại
hash của bằng chứng và artifact sau khi dọn. Cần cài lại môi trường
tạm nếu chạy lại. CI và phát hành vẫn tạm dừng.

## Vòng 19 · Đổi điều kiện trong khi lệnh còn hiệu lực

Bobby duyệt từ 1117bf4. AUD-52 kiểm Q121 ở effective_rules,
resources, fills và depth_fills. OMA giữ policy thị trường và
risk. MAC nhận số dư sau từng lệnh, RI theo receipt. Dùng dữ liệu
tổng hợp và hợp đồng đã khai báo của từng route. Tách thay đổi
definition, tier theo volume, lịch phí có hai clock, mất và cấp lại
depth, sửa lệnh, biến động collateral, funding và tier margin.
Đối chiếu số học độc lập, prefix, biến đổi dữ liệu tương lai,
checkpoint khi route cho phép. Ghi rõ tổ hợp nào phải từ chối.
Sửa lỗi tái hiện, giữ đối chứng trước và sau, chạy hồi quy liên quan.

AUD-53 kiểm hai bản cài offline với cùng ELF, gọi đúng ID và kiểm
origin, byte package, capability và hash. Dùng lại artifact khi đầu
vào không đổi. Một worker primus-build 3 CPU, 8 GiB. Dự trù 6 GiB
cho AUD-52 và 1 GiB cho AUD-53, giữ 5 GiB và 100.000 inode. Chỉ
dọn scratch đã kiểm kê và ngừng dùng của từng phase trong
.maturin/backtest-execution-audit-r19. Giữ artifact, log, biên
nhận và lỗi. CI và phát hành tiếp tục tạm dừng.

### AUD-52 · Số dư sau khi vượt bậc phí

**PASS_LOCAL_SCOPED.** [55/175 ca mới thất bại trên ELF cũ](../.maturin/backtest-execution-audit-r19/aud-52/receipts/baseline.xml).
Đó là một lỗi Q121 ở hai đường khớp. Sau khi mua 2 lot giá 100
và chịu phí 3, volume đạt 200. Phí tối thiểu tiếp theo giảm còn 1.
Ba lot còn lại từng giữ 309 thay vì 303. Với 607 ban đầu, lệnh
kế tiếp cần 101, chỉ thấy 95 và bị từ chối sai. Khi phí tăng từ 1
lên 3 với 612 ban đầu, lệnh cần 103 lại được nhận dù chỉ còn 102.
Sai lệch này có thể xuất hiện cả khi NAV chưa đổi.

[Quote](../rust/crates/quantbt-engine/src/account/carry/orders/fills.rs)
và [depth](../rust/crates/quantbt-engine/src/account/carry/orders/depth_fills.rs)
chuyển volume dự kiến sau fill cho [reserve](../rust/crates/quantbt-engine/src/account/carry/orders/resources.rs)
và [lot theo ngân sách](../rust/crates/quantbt-engine/src/account/carry/orders/quantities.rs).
Dùng bậc trước từng fill cho phí thực, cả các mức giá trong cùng lượt.
Chỉ ghi volume nếu giao dịch được ghi sổ. Các lệnh khác giữ reserve
đến lần xét lại của từng lệnh. [Hướng dẫn chạy lại](../docs/endpoint.md#fee-tiers-while-a-gtc-order-is-working)
và [hợp đồng](../docs/upgrades/q121-08/effective-rule-contract.md#fees-and-committed-volume).

- [74 ca phí](../tests/q12116/test_fee_tier_working_cash.py).
  Kiểm volume ngay dưới, bằng và trên ngưỡng, nhiều mức depth,
  ngân sách gồm phí, rebate maker, lịch phí và cold restore.
  Nếu 509 không đủ cho 201 đã dự tính và 309 giữ lại, lệnh bị
  hủy, FOK sau vẫn dùng 2 lot với đúng phí và volume.
- [55 ca rule và queue](../tests/q12116/test_definition_queue_transition.py).
  Định nghĩa mới hủy phần chờ tại lúc khả dụng. Kiểm tick, min/max
  lot, notional, gap, halt, epoch mới, amend và thứ tự sau partial.
  Đổi quantum phải bị chặn. Ca 0,5 vi phạm lưới tiền trước guard
  rebase. Giữ lần kiểm sai thông báo và tách hai nhánh từ chối.
- [46 ca margin](../tests/q12116/test_working_venue_funding.py).
  GTC tại 2.999, 3.000 và 3.001 lot kiểm MM Binance trước đổi
  FX, kiểm collateral OKX và Binance. Giữ lần thử ghép funding
  bị chặn. Venue linear chỉ nhận mark và FX. Hai ca âm kiểm guard.
  Gross margin kiểm riêng funding trước hoặc sau partial, cạnh
  tranh IM trước receipt và khôi phục. Không chứng nhận tổ hợp
  venue linear với funding hoặc thay bảng tier trong phiên.

[Biên nhận](../.maturin/backtest-execution-audit-r19/aud-52/review.json)
và [JUnit](../.maturin/backtest-execution-audit-r19/aud-52/receipts/candidate.xml)
ghi 175 mới và 423 hồi quy đạt trên source cùng ELF e956e4364203.
Rust engine và execution đạt 1.249 ca và 12 đối chứng chạy riêng,
Ruff đạt. Clippy đạt với cảnh báo manifest native chưa kế thừa lints.
[Cleanup](../.maturin/backtest-execution-audit-r19/aud-52/cleanup.json)
tăng 681.091.072 byte trống và 1.832 inode, giữ 382 file.

### AUD-53 · Hai bản cài vòng 19

**PASS_LOCAL_SCOPED** trên `475345eb8dd0adf76a935f61437d89ec4e14afaa`,
tree `8cbcfed3d645a5bd03c572b0e2bd38e617f1cd99`. Dựng mới native 0.4.6
offline ở dev profile, ELF `e956e4364203`. Kiểm hash Rust trước và
sau khi dựng. [Đối chiếu đầu vào](../.maturin/backtest-execution-audit-r19/aud-53/receipts/changed-from-producer.txt)
giữ nguyên hai wheel và sdist core 1.4.0 từ b477733. Cài lại mỗi vai
trò trong thư mục riêng. Hai wheel core cùng SHA-256 `55c915fe54c9…`.

[Wheel trực tiếp](../.maturin/backtest-execution-audit-r19/aud-53/receipts/direct.xml)
và [wheel từ sdist](../.maturin/backtest-execution-audit-r19/aud-53/receipts/rebuilt.xml)
cùng đạt 598/598, gồm 175 mới và 423 hồi quy. Trùng ID với source,
trùng bản ghi gọi hàm giữa hai vai trò. [Kiểm RECORD](../.maturin/backtest-execution-audit-r19/aud-53/receipts/installed-records.json)
đối chiếu hash và byte của 901 tệp core và 5 tệp native mỗi vai trò.
897 tệp package Python khớp source. Năm method QuantBTEndpoint có
lượt gọi là backtest, event_driven, simulate, fill_replay và full_report.
[Danh mục](../.maturin/backtest-execution-audit-r19/aud-53/review.json)
có 51 method và 18 workload. Phạm vi nghiệp vụ theo AUD-52.

[Cleanup](../.maturin/backtest-execution-audit-r19/aud-53/cleanup.json)
giữ 34 tệp, tăng 94.838.784 byte trống và 1.942 inode, kiểm lại
hash sau dọn. Phải cài lại nếu chạy tiếp. CI và phát hành tạm dừng.

## Vòng 20 · Các lệnh cùng tranh chấp tài khoản

Bobby duyệt từ 47c216d. AUD-54 kiểm các lệnh còn hiệu lực khi
một lệnh khác thay đổi phí theo volume, giá vốn, collateral,
inventory hoặc khả năng cấp margin. Q121 sở hữu reserve, matching
và posting, OMA sở hữu OCO và maintenance, MAC sở hữu phân bổ
alpha, RI theo receipt. Đối chiếu quote và depth trên các hợp đồng
hỗ trợ, nhiều instrument, amend, cancel, funding, thanh lý và cold
restore. Dùng oracle số nguyên hoặc Decimal trên fixture tổng hợp.
Kiểm thứ tự và số dư ở từng mốc, thay đổi dữ kiện tương lai,
tách giữ tiền hiện tại khỏi lần đánh giá lại theo rule đang hiệu lực.
Nếu tìm được lỗi, giữ phản chứng, sửa tại owner và kiểm hồi quy.

AUD-55 cài độc lập wheel trực tiếp và wheel từ sdist, kiểm cùng
ELF, nguồn import, hash, ID, số liệu và phạm vi. Dùng lại artifact
nếu đúng đầu vào. Một worker primus-build, 3 CPU, 8 GiB. Ngân sách
tăng thêm 6 GiB cho AUD-54, 1 GiB cho AUD-55, giữ 5 GiB và 100.000
inode. Chỉ thu hồi scratch của từng phase sau kiểm kê trong
.maturin/backtest-execution-audit-r20. Giữ log, artifact và biên
nhận. CI và phát hành vẫn tạm dừng.

### AUD-54 · Thứ tự maker sau giao dịch cùng tài khoản

[Ma trận 63 ca](../tests/q12116/test_sibling_fee_priority.py).
Trên native e956e4364203 của vòng 19, lệnh mua post-only tại 100,
ngân sách 202 gồm phí, xếp hàng một lot khi phí tối thiểu là 3.
Một lệnh FOK khác mua 1 tại 101, trả 3 và vượt ngưỡng volume 100.
Bậc mới giảm phí xuống 1. Hai lot đã vừa ngân sách nhưng slot maker
vẫn chỉ có một. Thêm snapshot không đổi có thể làm kết quả khác đi.
[Phản chứng](../.maturin/backtest-execution-audit-r20/aud-54/receipts/baseline.xml)
ghi nhận 16 ca về snapshot, hai ca phần dư sau print, hai ca FIFO.
Đây là 20 biến thể của một lỗi. Thử nghiệm queue-new còn nạp ELF
cũ nên bị loại, queue-20 kiểm lại đúng ELF.

Q121 sửa [đường khớp depth](../rust/crates/quantbt-engine/src/account/carry/orders/liquidity.rs)
và [hàng đợi](../rust/crates/quantbt-engine/src/account/carry/orders/liquidity_queue.rs).
So volume thực ghi trước và sau khi duyệt depth hoặc kết thúc print.
Tính lại số lot maker của limit đang chờ có ngân sách gồm phí trong
cùng account và đồng quote, kể cả khác mã. Số lot tăng thì lấy vị
trí mới sau các lệnh đã chờ. Không cấp thêm trên print đã xét, kể
cả print thứ hai cùng timestamp đã chốt quyền. FOK thất bại giữ
nguyên volume và ưu tiên. Kiểm biên ngưỡng 100/101/102, ngân sách
200/201/202, hủy và restore. [Hướng dẫn dùng](../docs/upgrades/q121-09/queue_latency_limits.md#maker-priority-across-fee-tiers).
Tiền giữ theo vòng đời tài chính của từng lệnh. Không tự chuyển
tiền giữa các lệnh khi cập nhật hàng đợi.

[96 ca giá vốn](../tests/q12116/test_shared_basis_competition.py).
5 tại 92 và 3 tại 100 trên một sổ có giá vốn 95. Đóng từng phần
tại 110 tạo lãi 15 mỗi lot, đóng 3 tại 85 lỗ 30. Kiểm OCO theo
trigger và fill, funding trước và sau thoát, độ trễ receipt. Ba
alpha có giá vốn 97 hoặc 103 sau amend. Với profile này thiếu một
đơn vị so với MM mới phát mandate IOC, tại đúng MM vẫn giữ vị thế.
Đối chiếu depth 1/3/4/7, giới hạn giảm 5, phí, reserve, NAV, số
lot phân bổ và các mốc nhận khi chạy lại từ checkpoint.

[36 ca hai ví](../tests/q12116/test_shared_wallet_competition.py).
Đối chiếu từng cash posting. Xét thời điểm kinh tế của funding t16
riêng với lúc client nhận t20. Vốn lớn ở ví A không cấp được phí
thiếu ở B. Khi đủ tiền khả dụng ở từng ví, thử tổng vốn quy đổi
170/171/172 quanh IM 160 cộng chi phí đã ghi 5 và dự phòng phí 6.
Oracle đầu bỏ hàng phân bổ 0 của C chưa khớp. Sửa oracle để kiểm
đúng owner và số tiền 0, giữ cả hai log. Các fixture tuyến tính
và depth có hợp đồng riêng, chưa chứng nhận công thức sàn, hàng
đợi thực, BB đủ kỳ hay parity tự khớp paper/live.

**PASS_LOCAL_SCOPED.** [Source](../.maturin/backtest-execution-audit-r20/aud-54/review.json)
đạt 895/895 ca gồm 195 mới và 700 hồi quy trên ELF fba05dd56418.
Cùng ID cho 20 ca từng thất bại, không bỏ qua. [Probe riêng](../.maturin/backtest-execution-audit-r20/aud-54/receipts/shrink.xml)
đạt 24/24 khi phí tăng từ 1 lên 3, ngân sách 201–204, print 2–4
lot, có hoặc không có snapshot lặp, warm và restore. Giữ probe
ngoài roster installed. Rust engine và execution đạt 1.249 ca cộng
12 đối chứng chạy riêng. Clippy đạt, còn cảnh báo kế thừa lints
ở manifest native. Ruff đạt trên ba file mới.
[Cleanup](../.maturin/backtest-execution-audit-r20/aud-54/cleanup.json)
tăng 681.320.448 byte trống và 1.832 inode. Kiểm lại 399 file giữ
lại và các manifest vòng 17–19. Phải cài lại khi chạy tiếp.

### AUD-55 · Hai bản cài vòng 20

**PASS_LOCAL_SCOPED** trên `b4819dc2b137797010d35396525c9baa4a5285db`,
tree `b62815de9508ae23b311a9768c98a7909f5186a9`. [Đối chiếu đầu vào core](../.maturin/backtest-execution-audit-r20/aud-55/receipts/changed-from-producer.txt)
với b477733 cho phép dùng lại wheel trực tiếp và wheel từ sdist
1.4.0 cùng SHA-256 55c915fe54c9… của AUD-49. Cài mới từng vai trò
offline, cùng native 0.4.6 dựng ở AUD-54 với dev profile, SHA-256
wheel 71f3ac09e7a7… và ELF fba05dd56418….

[Trực tiếp](../.maturin/backtest-execution-audit-r20/aud-55/receipts/direct.xml)
và [từ sdist](../.maturin/backtest-execution-audit-r20/aud-55/receipts/rebuilt.xml)
đều đạt 895/895 ca, gồm 195 mới và 700 hồi quy. ID khớp source.
Hai bản cài trùng trace gọi hàm. [Kiểm RECORD và method](../.maturin/backtest-execution-audit-r20/aud-55/receipts/installed-records.json)
xác nhận 901 file core và 5 file native trong mỗi bản. 897 file
package khớp source. Năm method QuantBTEndpoint thực gọi gồm
backtest, event_driven, event_driven_chronological,
native_event_lifecycle và simulate. [Danh mục](../.maturin/backtest-execution-audit-r20/aud-55/review.json)
khai báo 51 method và 18 workload. Phạm vi nghiệp vụ theo AUD-54.

[Cleanup](../.maturin/backtest-execution-audit-r20/aud-55/cleanup.json)
tăng 94.855.168 byte trống và 1.942 inode. Giữ 34 file, kiểm lại
hash và trạng thái Git. Cần cài lại nếu chạy tiếp. CI và phát hành
vẫn tạm dừng.

## Vòng 21 · Tranh chấp khi giá nhảy qua nhiều mức

Bobby duyệt từ 75190a9. AUD-56 kiểm giờ mở cửa, STOP chuyển thành
MARKET và STOP-LIMIT chờ hồi, trailing đảo chiều, OCO partial,
reduce-only cạnh tranh thanh lý và nhiều alpha thoát khi thiếu
thanh khoản. Q121 sở hữu ưu tiên khớp và hạch toán, OMA sở hữu
điều kiện kích hoạt và maintenance, MAC phân bổ inventory, RI đọc
receipt. So hai phía, hai đường giá, nhiều clock và backend trong
giao hợp đồng. Biến đổi giá sau cutoff, đổi depth quanh ngưỡng,
đối chiếu fill, phí, vị thế, NAV bằng oracle độc lập. Thử restore
khi route hỗ trợ. Lưu ca lệch trên nền cũ và sửa tại owner.

AUD-57 kiểm tập mới và hồi quy chịu ảnh hưởng ở cả hai vai trò cài
core offline cùng ELF, kiểm ID ca và nguồn import. Tái dùng đúng
artifact có đầu vào khớp hash. Mỗi phase một worker primus-build
3 CPU, tối đa 8 GiB RAM. Giới hạn đĩa tăng 8 GiB và 2 GiB tương
ứng, giữ 5 GiB và 100.000 inode. Kiểm kê và dọn riêng scratch đã
ngừng dùng trong .maturin/backtest-execution-audit-r21, giữ artifact,
log và receipt. Không bật CI, phát hành hoặc suy diễn parity sàn.

### AUD-56 · Cấp lại bảo vệ sau hủy TP

**R21-01 · P1 · OMA/Q121.** [Phản chứng ban đầu](../.maturin/backtest-execution-audit-r21/aud-56/receipts/detail.log)
trên ELF fba05dd56418. Mua 10 tại 95, TP dành 4 lot khớp 1 tại 106.
Phút kế mở 88, qua ngưỡng stop 92 và dưới limit bán 91. Khi hồi tới
91 chỉ 6 lot được phép bán vì TP còn giữ 3. Sau fill, hủy TP đã xác
nhận nhưng dispatcher đi thẳng tới điểm tiếp theo. Dù hồi tới 92
và còn 6 lot dung lượng, tài khoản vẫn có 3 lot tự do, cash 19.702.
Sổ dùng FX 100 để định giá, nên NAV cũ là 20.002.

[Native dispatcher](../rust/crates/quantbt-engine/src/account/carry/orders/modeled_path_protection.rs)
kiểm nguyên nhân của báo cáo hủy thành công trong cùng lượt duyệt.
Sau khi hủy có hiệu lực, policy tính lại lượng được bảo vệ từ fill
và cam kết đang còn trước khi đi tiếp. Lệnh mới không dùng lại giá
vừa khớp. Kiểm lịch sử checkpoint cho phép quan hệ này khi có chứng
cứ giải phóng lot. [Ví dụ sử dụng](../docs/upgrades/q121-10/oco_bracket_profiles.md#bar1m-after-a-partial-take-profit).
Khi High chỉ 91 rồi giá đi xuống thì 3 lot vẫn được giữ cho stop.
Khi High đạt 92 với đủ thanh khoản, bán 3 tại 92, cash và NAV đều
19.978. Tổng dung lượng phút là 7 thì chỉ bán thêm 1 lot.

| Ca mới | Phạm vi oracle |
| --- | --- |
| [192 STOP và STOP-LIMIT](../tests/q12116/test_gap_stop_competition.py) | V4/V5 Python và Rust, long/short, vượt trigger và limit ở Open, thiếu một tick, chạm đúng giá hoặc hồi qua. Giữ trigger khi hết dung lượng, kiểm IOC và FOK không dùng lại lần chạm sau. |
| [120 thanh lý](../tests/q12116/test_gap_owner_liquidation.py) | Hai alpha vào 4 và 6 lot, thứ tự stop ngược với thứ tự nhận inventory. Equity tại Open lệch MM −1/0/+1. Kiểm chủ từng fill, depth 0/3/4/7/10, phí thường, phí thanh lý, chốt hết sau khi giá hồi và dựng lại ledger. |
| [144 BAR1M](../tests/q12116/test_minute_protection_gap_competition.py) | TP đã khớp 1/3/4, High 90/91/92, depth 2/6/7/12, hai path, hai chế độ feedback. Kiểm thứ tự nhận, số dư, NAV và 48 ca khôi phục ở close +19 ns của phút đầu hoặc phút sau, ngay trước receipt. |
| [48 trailing](../tests/q12116/test_trailing_gap_reversal.py) | Reference, Numba, Rust và Rust có TP từng phần. Trail cập nhật sau close, không dùng râu cũ, không nới stop khi đảo chiều, giá mở lệch một tick hai phía hoặc bằng stop. |

Lượt minute0 ban đầu gộp stop mới vào lần chạm đầu. Phân tách
lại theo [hợp đồng OCO](../docs/upgrades/q121-10/oco_bracket_profiles.md).
Lượt minute1 lấy close 87 thay cho FX 100 khi định giá base. Đối
chiếu input FX ở minute2 và sửa kỳ vọng riêng phần định giá.
Giữ log các lượt này. Chỉ tính baseline và candidate trên cùng
bốn file test cuối. Chưa xác nhận parity hàng đợi và latency thực
của sàn, BB đủ kỳ hay hai engine paper/live tự khớp.

**PASS_LOCAL_SCOPED.** [Nền](../.maturin/backtest-execution-audit-r21/aud-56/receipts/baseline.xml)
trượt 64/504 ca mới. Có 48 sai lệch về reserve và 16 thiếu fill.
[Ứng viên](../.maturin/backtest-execution-audit-r21/aud-56/review.json)
đạt 504 ca mới và 1.364 hồi quy sau kiểm lại. Giữ nguyên JUnit
candidate có 20 kỳ vọng reserve cũ từ vòng 18. Tại chính 20 hàng đó,
[phép tính](../tests/q12116/test_protection_cash_partition.py) bổ
sung lượng TP hủy phải được cấp lại cho stop, kiểm thứ tự, ID và
lượng lệnh. Giữ nguyên kỳ vọng fill, cash và NAV của 20 hàng.
Đối chiếu hash chỉ đổi file này, [chạy lại cả module 90/90](../.maturin/backtest-execution-audit-r21/aud-56/receipts/partition21.xml).
[Ca riêng cho native phát hành 0.4.5](../.maturin/backtest-execution-audit-r21/aud-56/receipts/released-native.xml)
đạt trên ELF 99a644fbbcf2, ngoài 1.868 ca ứng viên. Rust 1.249
và 12 đối chứng riêng đạt. Clippy còn cảnh báo kế thừa lints ở
manifest native. Ruff đạt. [Cleanup](../.maturin/backtest-execution-audit-r21/aud-56/cleanup.json)
giữ 400 file, tăng 683.282.432 byte trống và 1.893 inode.

### AUD-57 · Hai bản cài vòng 21

**PASS_LOCAL_SCOPED** trên `17b1de2a0b8a5dfdbcd08348e8090b49068103f4`,
tree `453a720efe69c5485bc4cef2986954aa63be3499`. So đầu vào core
với b477733 rồi dùng lại [artifact](../.maturin/backtest-execution-audit-r21/aud-57/receipts/artifacts.sha256)
core 1.4.0 của AUD-49. Hai wheel cùng hash 55c915fe54c9…,
native 0.4.6 mới từ AUD-56 dựng offline ở dev profile, wheel
1b512fd67a87…, ELF 946ea3420d60….

[Wheel trực tiếp](../.maturin/backtest-execution-audit-r21/aud-57/receipts/direct.xml)
và [wheel dựng từ sdist](../.maturin/backtest-execution-audit-r21/aud-57/receipts/rebuilt.xml)
đạt 1.868/1.868 mỗi vai trò trong một lượt đầy đủ, gồm 504 mới,
1.364 hồi quy. Ca bắt buộc ELF 0.4.5 đã chạy riêng ở AUD-56.
[Đối chiếu](../.maturin/backtest-execution-audit-r21/aud-57/review.json)
kiểm từng ID với source, trace gọi hàm giữa hai bản cài, hai tệp
kịch bản BAR1M trùng byte với source. [RECORD và danh sách gọi](../.maturin/backtest-execution-audit-r21/aud-57/receipts/installed-records.json)
gồm 901 tệp core và 5 tệp native từng vai trò, 897 file package
khớp source. Thực gọi 13 method QuantBTEndpoint trong danh mục
51 method. 18 workload được kiểm theo registry.

Bộ tổng hợp đầu yêu cầu thuộc tính depth_ledger cả trong JUnit
riêng của module 90 ca. Giữ [lỗi kiểm tra](../.maturin/backtest-execution-audit-r21/aud-57/receipts/first-review.log)
và các XML gốc. [Bộ đối chiếu](../.maturin/backtest-execution-audit-r21/aud-57/verify-joined.py)
kiểm riêng 90 ID, vẫn buộc đối chiếu depth_ledger ở ba lượt đầy đủ.
[Cleanup](../.maturin/backtest-execution-audit-r21/aud-57/cleanup.json)
giữ 41 file, tăng 98.680.832 byte trống và 2.056 inode. Lần sau
phải cài mới. Không còn lỗi tái hiện chưa xử lý trong tập này.
Giữ giới hạn của AUD-56, CI và phát hành tạm dừng.

## Vòng 22 · Sửa lệnh và bảo vệ phần vị thế còn lại

Bobby duyệt từ ec8859c. AUD-58 rà thay đổi TP/SL sau fill một
phần, đổi giá vốn, hủy và thay lệnh sát trigger hoặc khi chưa nhận
báo cáo. Kiểm scale-in, scale-out, đảo chiều, trailing theo đúng
clock, nhiều chủ cùng mã, ưu tiên thanh lý và khôi phục giữa các
sự kiện. Q121 sở hữu khớp và ledger, OMA sở hữu bảo vệ và risk,
MAC sở hữu inventory, RI đọc receipt. Tách hợp đồng từng route theo
[owned V2](../docs/upgrades/q121-16/OWNED_ADAPTIVE_SOURCE_REPORT.md),
[fill-OCO](../docs/upgrades/q121-10/oco_bracket_profiles.md) và
[clock](../docs/ohlcv_execution.md). So số lot, chủ, phí, NAV,
lệnh còn chờ bằng oracle độc lập. Giữ phản chứng, sửa tại owner và
kiểm lại biến thể khác với cùng phần hợp đồng.

AUD-59 cài offline hai vai trò core, so nguồn import, ID, ELF,
artifact và kết quả. Dùng lại đầu vào đã ghim nếu khớp source.
Mỗi phase một worker primus-build, 3 CPU và tối đa 8 GiB RAM.
Giới hạn tăng 8 GiB và 2 GiB tương ứng, giữ 5 GiB và 100.000
inode. Chỉ dọn scratch đã kiểm kê và ngừng dùng của từng phase
trong .maturin/backtest-execution-audit-r22, giữ artifact, log
và receipt. Không mở CI hay phát hành.

### AUD-58 · Đúng mã và phần stop đã kích hoạt

Hai lỗi trên [bản vòng 21](../.maturin/backtest-execution-audit-r22/aud-58/receipts/baseline.xml)
tách theo đúng owner. Các ví dụ NAV dưới đây lấy từ [probe không
phí](../.maturin/backtest-execution-audit-r22/aud-58/receipts/probe.log).
Bộ hồi quy mới dùng thêm phí 1/256 trên từng fill.

- **R22-01, Q121.** 8 ca Rust nhận AMEND cho Y nhưng sửa bracket
  của X. Long 5 ở 100 bán nhầm tại 104, NAV 1.020 thay vì 1.000.
  Native phải đối chiếu symbol với leg được chỉ định trước khi
  thay policy. Giữ đối chứng sửa đúng mã và sai chủ.
- **R22-02, OMA/Q121.** 96 ca Python và Rust. SL ở 95 đã kích hoạt,
  khớp 2/5. Tắt SL qua một trong hai leg làm 3 lot còn lại bán tại
  TP 104, NAV 1.002 thay vì 990 khi có sức khớp lại tại 100. Chặn
  cả sửa đổi nếu gỡ SL đã kích hoạt của cùng strategy và symbol.
  Thử cả chưa khớp lot nào, sửa trước trigger, sửa vẫn giữ SL và
  chủ khác trên cùng mã. [Quy tắc sử dụng](../docs/ohlcv_execution.md#amending-a-v4-or-v5-owned-bracket).

| Ca mới | Oracle |
|---|---|
| 224 V4/V5 | Khóa chủ và mã, giữ lệnh thoát đã kích hoạt, kiểm giá, phí và NAV khi sức khớp trở lại. |
| 144 hai chủ | Tăng vị thế ở hai giá, chốt 1–3 lot rồi amend, cancel hoặc replace qua hai leg. Tính lại từng phần theo giá vốn và chủ. |
| 72 intrabar | Đảo 4 lot sang 2 lot phía ngược, áp trailing tại close mới, phân biệt gap và chạm liên tục trên reference, Numba và Rust. |
| 36 native | Hai giá vào, hai giá ra, hồi giá sau trigger. So từng report và NAV qua chín điểm khôi phục. |
| 80 BAR1M | Hủy TP đã kích hoạt trước IOC bắt buộc. Kiểm hai feedback, hai High sau đó và bốn cutoff quanh seal và receipt. Khôi phục phải trùng báo cáo, cash, phí, vị thế và trạng thái callback. |

**Kiểm lại oracle.** Với 10 lot ở 100, mark 65, FX 2, IOC bán
66, phí tối thiểu 2 mỗi fill và vốn 300, thiếu hụt trước IOC là
117. Bán một lot làm tăng lên 117,7. Bán 9 lot cần chi vượt cash.
Hai ca từ chối vẫn giữ việc hủy TP, không thu thêm phí. Depth 2
và 8 dẫn tới partial. Vốn 350 đủ đóng cả 10. Giữ [quét depth
1–10](../.maturin/backtest-execution-audit-r22/aud-58/receipts/depth.log)
và lần thử đầu dùng sai trường số lượng intrabar, chưa xét hai
điều kiện risk. Không tính lần thử đó vào kết quả đạt.

**R22-03, MAC/Q121.** [Lượt mở rộng](../.maturin/backtest-execution-audit-r22/aud-58/receipts/candidate.xml)
dừng 26 ca Python khi gắn provenance cho portfolio có điều kiện.
[Đối chứng ELF vòng 21](../.maturin/backtest-execution-audit-r22/aud-58/receipts/targets21.xml)
tái hiện 24 ca của module target. Hai ca còn lại thuộc thay mục tiêu
sau partial trong P08. [Probe](../.maturin/backtest-execution-audit-r22/aud-58/receipts/target-type.log)
ghi nhận equity 1.000,153 ở dạng numpy.float64. Chuẩn hóa equity và
inventory lúc [xuất snapshot](../src/quantbt/backends/portfolio_target.py)
sang float Python. Không đổi ledger, lưới lot hay hàm xác minh
[định danh](../src/quantbt/core/event_outcome_source.py). Kiểm NAV, giá trị
trước fill, đổi equity làm đổi digest và sai kiểu vẫn bị từ chối.

**PASS_LOCAL_SCOPED.** [Biên nhận source](../.maturin/backtest-execution-audit-r22/aud-58/review.json)
và [JUnit cuối](../.maturin/backtest-execution-audit-r22/aud-58/receipts/final.xml)
đạt 556 mới và 1.058 hồi quy trên đúng 25 module, 6 cảnh báo DCA
retired. Bổ sung [96 ca cancel/replace đúng Open](../.maturin/backtest-execution-audit-r22/aud-58/receipts/frontier.log)
và [8 ca provenance](../.maturin/backtest-execution-audit-r22/aud-58/receipts/identity-probe.log).
Rust 1.249 ca và 12 control chạy riêng. Clippy đạt với cảnh báo
kế thừa lints của manifest native. Native debug local, không đo tốc độ.
[Cleanup](../.maturin/backtest-execution-audit-r22/aud-58/cleanup.json)
tăng 685.801.472 byte trống, giữ 413 tệp. Tiếp tục AUD-59.

Giới hạn còn lại theo profile. V4/V5 bảo vệ inventory NET theo
chủ và mã. BAR1M kiểm checkpoint quanh seal và receipt, không chèn
lệnh vào giữa các bước nguyên tử. Không suy ra ACK mạng thật, thứ
tự giá trong nến, công thức venue, BB đủ kỳ hoặc parity paper/live.

### AUD-59 · Hai bản cài vòng 22

**PASS_LOCAL_SCOPED** trên `b2a2e2999cea2b07c4fbe757310a6abd938b1b3a`,
tree `9f40098341379709aecd960bf77e2b3a6ba5d16f`. Dựng offline từ
git archive trên CPython 3.12. [Hai wheel core](../.maturin/backtest-execution-audit-r22/aud-59/receipts/artifacts.sha256)
trực tiếp và qua sdist giống từng byte, SHA-256 bắt đầu 033411e0f672,
cùng native ELF 21a1118eb50a. Đã kiểm đường dẫn import tại từng nơi cài.

- [Mỗi bản cài](../.maturin/backtest-execution-audit-r22/aud-59/review.json)
  đạt 556 ca mới và 1.058 hồi quy. Thêm 96 phép kiểm đúng Open và
  8 phép kiểm snapshot riêng. Cùng sáu cảnh báo từ DCA retired.
- [Kiểm RECORD](../.maturin/backtest-execution-audit-r22/aud-59/receipts/installed-records.json)
  cho 901 mục core và 5 native mỗi vai trò. 897 tệp package trùng
  source. Trùng ID ca và trace lời gọi. Kiểm khai báo 51 method,
  18 workload. Roster thực gọi 13 method công khai.
- [Cleanup](../.maturin/backtest-execution-audit-r22/aud-59/cleanup.json)
  tăng 412.983.296 byte trống, giữ 42 tệp. Cần cài lại để chạy tiếp.
  Giữ các giới hạn AUD-58. CI và phát hành vẫn tạm dừng.

## Vòng 23 · Định giá và vốn dùng chung

Bobby duyệt trên 38738bb. AUD-60 kiểm nhiều mã, nhiều chủ,
mark/FX đến muộn hay hết hạn, funding cạnh rebalance, quyền dùng
lãi chưa thực hiện và chuỗi IOC thanh lý. Đối chiếu [clock V4/V5](../docs/conditional_execution.md#portfolio-sizing-and-risk)
và [pool nhiều ví](QUANTBT_HEDGE_POOL_BAR1M_PORTFOLIO_MARGIN_GUIDE_VI.md)
theo profile. Oracle số nguyên hoặc Decimal, thay tương lai, dịch
cutoff, đổi thứ tự mã, kiểm cold restore. Giữ phản chứng, sửa tại
owner và chạy lại các route chịu tác động. AUD-61 kiểm hai vai trò
core offline trên đúng ELF, nguồn import, RECORD và cùng roster.
Tái dùng artifact theo hash nếu đầu vào không đổi. Mỗi lượt một
worker primus-build, 3 CPU, 8 GiB RAM. Đĩa tăng tối đa 8 GiB và
2 GiB tương ứng, giữ 5 GiB và 100.000 inode. Dọn riêng scratch đã
kiểm kê từng phase trong .maturin/backtest-execution-audit-r23, giữ
log, artifact và biên nhận. Không chạy CI hay phát hành.

### AUD-60 · Vốn khả dụng theo mốc và thanh lý sát biên

| Route và owner | Oracle và ca đối chứng mới | Số ca |
| --- | --- | ---: |
| [Q121 V4/V5](../tests/q12116/test_cross_asset_funding_frontier.py) | Hai alpha ETH/BTC, long và short, hoán vị mã, IM ±1/8. V4 cho phép mở tại Open trước fixing, V5 xét sau funding. Thay riêng Close tương lai không đổi admission tại Open. | 90 |
| [MAC trên ledger Q121](../tests/q12116/test_shared_mark_fx_admission.py) | Ba chủ và hai ví. Đổi độc lập clock mark và FX quanh admission t25 và match t30. Kiểm hết hạn, đổi thứ tự chủ, restore, giữ 4 cho khả năng chia fill và thu 2 khi khớp một lần. | 57 |
| [OMA BAR1M](../tests/q12116/test_pool_fx_reassessment.py) | Hai đồng settlement, hai chế độ feedback. Tính lại NAV, MM, phí và shortfall sau funding và từng IOC. Dịch mark hoặc FX sau arrival để kiểm từ chối thông tin tương lai. | 40 |
| [Q121 V4/V5 nhiều mã](../tests/q12116/test_cross_margin_residual.py) | Python và Rust, OHLC và OLHC, đổi thứ tự mã. So khe giá mở cửa với râu chạm cùng mức, tính phí bằng phân số. | 48 |
| [Q121 intrabar](../tests/q12116/test_intrabar_residual_maintenance.py) | Reference, Numba và Rust. Kiểm ba mức phí trên cùng đường giá, gồm trường hợp bằng MM. | 36 |

[Baseline](../.maturin/backtest-execution-audit-r23/aud-60/receipts/baseline.xml)
có 25 ca đỏ cùng nguyên nhân, gồm 16 V4/V5 và 9 intrabar. 246 ca còn
lại đạt. Hai vị thế 1 đơn vị tại 128 và 64, vốn 80,1875 và phí suất
`1/1024 − 2⁻⁵⁶` cho equity hiển thị 80 và dư `3 × 2⁻⁵⁰`. Khi mã đầu
chạm 64, ledger cho 16,000000000000004 sau làm tròn. Dự báo cũ bỏ
phần dư, coi là chạm MM 16 và thanh lý về 0. Ca một mã có MM 8
và NAV sau hồi 72. Q121 sửa phép dự báo cuối đoạn trên cả hai họ
endpoint. Cộng dư đúng một lần với PnL trước khi làm tròn. Không
đổi clock, không nới điều kiện bằng MM, không đổi ABI hay checkpoint.
Xem [hướng dẫn chạy lại](../docs/conditional_execution.md#portfolio-sizing-and-risk).

Các probe ban đầu đọc sai thứ tự cột và giả định reserve chỉ cho
một fill. Đã giữ log và sửa oracle trước lượt baseline. Snapshot
cuối thiếu giá còn hạn có thể trả OutcomeUnavailable. Kiểm thêm
lượt nhận bản tin mới để phân biệt thiếu định giá với mất vị thế.
Launcher lượt source đầu trả 143 dù tiến trình pytest ghi đủ JUnit.
Giữ log và chạy lại trọn roster, chỉ dùng lần có mã thoát đầy đủ.

[Source](../.maturin/backtest-execution-audit-r23/aud-60/review.json)
đạt 271 ca mới và 1.033 hồi quy trên ELF `1336542c6496`. JUnit hai
lượt trùng ID. Rust engine/execution đạt 1.080 + 170, thêm 12 control
chạy riêng. Ruff và Clippy đạt, còn cảnh báo manifest lints của native.
[Cleanup](../.maturin/backtest-execution-audit-r23/aud-60/cleanup.json)
tăng 687.296.512 byte trống, giữ 391 tệp. Các profile kiểm riêng,
không suy rộng sang công thức venue hay mọi tổ hợp FX. Số dư vẫn dùng
binary64. Gate kế là AUD-61 trên đúng commit và ELF này.

### AUD-61 · Nghiệm thu hai bản cài

- Đóng gói từ commit `025bfe8ab4871404a2d33c921c52a56e67bde3bc`,
  tree `b9d985b81d0c3ba900a463f291edd2b281a2af74`. Hai wheel
  core 1.4.0 giống từng byte, cùng native 0.4.6 và ELF `1336542c6496`.
- [Mỗi vai trò](../.maturin/backtest-execution-audit-r23/aud-61/review.json)
  đạt 271 ca mới và 1.033 hồi quy. Trùng ID và trace lời gọi với
  nhau, trùng roster và ID với source. Không cộng gộp lượt chạy lại.
- [Kiểm RECORD](../.maturin/backtest-execution-audit-r23/aud-61/receipts/installed-records.json)
  đạt 901 mục core và 5 native mỗi bản cài. Đối chiếu import origin
  và 897 tệp package với source. Catalog khớp 51 method và 18 workload.
  Roster thực gọi 14 method công khai.
- [Cleanup](../.maturin/backtest-execution-audit-r23/aud-61/cleanup.json)
  tăng 413.040.640 byte trống, giữ 38 tệp. Cần cài lại khi chạy tiếp.
  PASS_LOCAL_SCOPED. Giữ giới hạn AUD-60, CI và phát hành tạm dừng.

## Vòng 24 · Nhiều mức cùng bị vượt tại Open

Bobby duyệt từ ae7b442. AUD-62 kiểm các tổ hợp khác vòng 21–23.
Đặt lệnh cạnh tranh tại cùng Open với gap qua entry và nhiều mức
thoát, kiểm ưu tiên, partial, OCO, STOP-LIMIT, trailing, thanh lý
và cold restore giữa trigger và fill trên route hỗ trợ. So với
[clock và dung lượng](../docs/ohlcv_execution.md), [bảo vệ](../docs/upgrades/q121-10/oco_bracket_profiles.md)
và oracle độc lập. Chạy trên bản cài vòng 23 trước, sửa sai lệch
tái hiện tại owner, kiểm lại hồi quy liên quan. AUD-63 đối chiếu
hai bản cài offline cùng ELF, roster, nguồn import và RECORD. Dùng
lại artifact đúng hash khi source tương ứng giữ nguyên. Mỗi phase
một worker primus-build, 3 CPU, 8 GiB RAM, đĩa tăng tối đa 8 và 2
GiB tương ứng, giữ 5 GiB và 100.000 inode. Chỉ dọn scratch mỗi
phase đã kiểm kê trong .maturin/backtest-execution-audit-r24,
giữ artifact, log và kết quả từng lượt. Không chạy CI hay phát hành.

### AUD-62 · Stop đã kích hoạt và gap ngược chiều

**R24-01 · Q121/OMA.** Trong chu kỳ `OwnedProtectionV2` của V4/V5,
khi stop đã thành lệnh thị trường nhưng chưa khớp hết, TP vẫn có
thể nhận lượng chờ thoát trước SL. Thử long 5 lot tại Open 100,
trượt giá 312,5 bps. Giá vào 103,125, TP 10% là 113,4375. Mở cửa
91 kích hoạt SL 5% khi không có sức khớp. Lúc giá bật lên 114 với
3 lot, TP cũ khớp 113,4375 thay vì SL tại 110,4375. Chênh 9 trước
phí, 8,96484375 sau phí 1/256. Với trượt giá 0, sai ID vẫn có thể
bị che bởi NAV trùng nhau.

Ở Python và Rust, đồng bộ từng cặp strategy/symbol từ stop thật
đang chờ. Giữ định danh TP để sửa policy, vô hiệu hóa quyền khớp
TP cho đến khi hoàn tất thoát. Không dùng riêng cờ closing vì TP
partial cũng có thể chặn thêm entry. Giữ quyền TP của chủ khác,
ưu tiên thanh lý, chính sách OCO tường minh và stop-limit BAR1M.
Không đổi ABI, checkpoint, tham số hay mặc định.
[Xem hướng dẫn chạy lại](../docs/ohlcv_execution.md#amending-a-v4-or-v5-owned-bracket).

| Ca mới | Oracle |
| --- | --- |
| [240 managed](../tests/q12116/test_owned_stop_gap_recovery.py) | Long/short, hai backend V4/V5. Gap xuyên SL, hồi qua TP, sửa policy qua cả hai leg, đổi thứ tự hai alpha, chia depth, so trạng thái đang chờ, ID, giá và NAV. |
| [160 explicit](../tests/q12116/test_gap_linked_orders.py) | STOP-LIMIT vượt cả hai mức rồi quay lại, child chỉ dùng phần đường sau khi đủ parent. OCO gồm FOK và GTC đổi thứ tự, không dùng capacity của lệnh chưa khớp. |
| [72 BAR1M](../tests/q12116/test_bar1m_gap_child_carry.py) | Giá mua cải thiện từ limit 95 xuống 88. Hết volume phút đầu, stop-limit 85 chờ Open 84/85/101. Hai feedback và hai path, warm/cold tại seal, +19 và +20 ns. Kiểm cash, NAV, lots, ID, clock và nguồn fill. |
| [104 risk và trailing](../tests/q12116/test_gap_risk_and_trailing_restart.py) | 56 ca trên bảy route, thêm một lot làm thay đổi quyết định thanh lý ở Open trước râu hồi. 48 ca trailing native nhảy qua stop hoặc thiếu một tick, không dùng quote trước trigger. So báo cáo và fill sau sáu cutoff restore. |

Lượt bar ban đầu gán nhầm mốc nhận lệnh cha bằng mốc seal.
Lịch task đặt lệnh ở ARRIVAL−1. Chỉ child được nhận tại C3.
Đã giữ log lỗi và sửa kỳ vọng trước khi ghim roster.

**R24-02 · Q121 Rust.** Việc vô hiệu hóa TP làm lộ thêm lỗi tra
cứu lệnh chờ. Rust bỏ qua leg có cờ policy_disabled khi tra ID.
Bản vòng 23 đã từ chối cả việc chủ hợp lệ bật TP vốn tắt từ đầu,
bỏ lỡ fill 5 lot tại 106 hoặc 94. Python xử lý đúng. Sau R24-01,
8 ca hồi quy cũng bị từ chối sửa qua ID của TP trong lúc đang chờ
SL. [Giữ kết quả lỗi](../.maturin/backtest-execution-audit-r24/aud-62/receipts/final.xml).
Sửa FullSession::find_pending để tìm được leg bị tắt nhưng còn
pending. Matching vẫn kiểm active và lệnh sửa vẫn kiểm owner, mã,
group và trạng thái stop. Giữ nguyên kỳ vọng cũ. Bổ sung 16 ca
bật TP và siết kiểm sự kiện reject khi sửa lúc chờ SL. [Lượt kiểm
riêng](../.maturin/backtest-execution-audit-r24/aud-62/receipts/targetB.xml)
đạt 464/464, gồm cả 8 ca trên.

[Nền vòng 23](../.maturin/backtest-execution-audit-r24/aud-62/receipts/baselineB.xml)
trượt 140/576 ca mới. R24-01 có 72 ca hồi giá, 48 ca hai chủ và
16 ca trạng thái chờ. R24-02 có 4 ca Rust. Các ca khác đạt.

[Ứng viên](../.maturin/backtest-execution-audit-r24/aud-62/review.json)
đạt 576 ca mới và 1.345 hồi quy trên ELF `2fbeac4485ca`.
Rust engine/execution đạt 1.080 + 170 và 12 control chạy riêng,
Ruff và Clippy đạt, còn cảnh báo manifest lints native.
[Cleanup](../.maturin/backtest-execution-audit-r24/aud-62/cleanup.json)
tăng 719.790.080 byte trống, giữ 717 tệp. PASS_LOCAL_SCOPED.
Giá và thứ tự trong gap theo profile đã chọn. OMA giữ giới hạn
bằng chứng queue và ACK venue thực, Q121 giữ giới hạn số học
binary64. AUD-63 cần cùng roster trên hai bản cài.

### AUD-63 · Hai bản cài sau sửa

- Nguồn `da498b76f057f3967aa966b092cbebfdc923d382`,
  tree `88fbbfaa4cd890a79aa414cd870f5f8f38a94ba4`.
  Hai wheel core 1.4.0 trùng byte, cùng native 0.4.6 và ELF
  `2fbeac4485ca`. Monitor lượt đầu còn ghim ELF trước sửa tra cứu
  ID nên dừng trước pytest. Giữ [log dừng](../.maturin/backtest-execution-audit-r24/aud-63/receipts/first-pin/direct.log),
  xác nhận ELF đã cài trùng artifact cuối và chỉ sửa pin của monitor.
- [Mỗi bản cài](../.maturin/backtest-execution-audit-r24/aud-63/review.json)
  đạt 576 mới + 1.345 hồi quy. ID trùng source, hai trace lời gọi
  trùng nhau. Kiểm danh mục 51 method và 18 workload, thực gọi 12
  method công khai. [RECORD](../.maturin/backtest-execution-audit-r24/aud-63/receipts/installed-records.json)
  đối chiếu 901 mục core và 5 native trên mỗi vai trò, 897 tệp
  package khớp source. Dùng baselineB đủ 576 ID sau khi kiểm số
  lượng phát hiện baseline đầu chỉ có 560.
- [Cleanup](../.maturin/backtest-execution-audit-r24/aud-63/cleanup.json)
  tăng 412.078.080 byte trống, giữ 45 tệp. Cần cài lại để chạy tiếp.
  PASS_LOCAL_SCOPED. Giữ giới hạn AUD-62. CI và phát hành tạm dừng.

## Vòng 25 · Đổi quyết định khi lệnh còn chờ

Bobby duyệt từ 8f1a40f. AUD-64 kiểm cancel/replace sau partial,
đảo chiều lúc SL đã kích hoạt, amend sát margin, DCA sau TP partial,
nhiều alpha đổi target và checkpoint giữa các quyết định. Theo
[hợp đồng quản lý vị thế](../docs/upgrades/q121-16/OWNED_ADAPTIVE_SOURCE_REPORT.md)
và [clock, capacity](../docs/ohlcv_execution.md). Dựng lại lượng,
giá, phí, tồn kho, reserve và cash theo từng profile. Kiểm ca mới
trên bản cài vòng 24, sửa sai lệch ở owner, chạy lại hồi quy.
AUD-65 nghiệm thu hai bản cài offline cùng roster, ELF, import,
trace và RECORD. Dùng lại artifact khi đầu vào trùng hash. Mỗi
phase một worker primus-build, 3 CPU, 8 GiB RAM, tăng đĩa tối đa
8 và 2 GiB tương ứng. Giữ 5 GiB và 100.000 inode. Chỉ dọn scratch
đã kiểm kê từng phase trong .maturin/backtest-execution-audit-r25,
giữ log, artifact và bằng chứng. CI và phát hành vẫn tạm dừng.

### AUD-64 · Quyền giữ lệnh khi qua 0

- Baseline 8f1a40f, core và ELF cài từ AUD-63. [Probe không phí](../.maturin/backtest-execution-audit-r25/aud-64/receipts/rev.log)
  cho thấy bán 8 từ Long 5 tại 100, mark cuối 97. Bán được đúng 5
  ở lượt đầu làm mất 3 lot còn lại, NAV 1.000 thay vì 1.009. Bán
  được 2 hoặc 8 đi đúng. Đây là một lỗi ở bước kết thúc chu kỳ.
- [588 ca mới trên bản cũ](../.maturin/backtest-execution-audit-r25/aud-64/receipts/baseline.xml)
  có 72 sai lệch, 36 mỗi backend. Mất fill 48, hủy sớm thay vì
  hết hạn 16, từ chối hủy 8. Đã giữ log thăm dò flat0. Oracle đầu
  hiểu sai 16 ca V5 vì SL đứng từ trước có thể kết thúc tại Open
  trước khi nhận quyết định mới tại Close. Đã sửa oracle và đo
  lại baseline. Không cộng số lỗi của các lần thăm dò.
- [Đảo chiều](../tests/q12116/test_target_flat_bridge.py) có 208 ca.
  Python và Rust giữ đúng parent còn chờ của nhóm mới có hai chân
  bảo vệ riêng, cho phép đảo chiều và TIF GTC/GTD. Đóng nhóm cũ,
  tắt bảo vệ khi flat, định giá lại khi có fill mới. Giữ quyền
  cancel, hết hạn, đổi target. IOC, cùng nhóm và SL đang đóng
  vẫn theo giới hạn cũ. [Hướng dẫn](../docs/conditional_execution.md#changing-a-protected-target-during-a-partial-fill).
- [224 ca partial](../tests/q12116/test_partial_decision_accounting.py)
  đổi quyết định sau TP/SL, DCA chờ sẵn và đặt sau, bật/tắt refill,
  hủy, thay lệnh và FOK thiếu sức khớp. Tính phí 1/256 theo từng
  fill và dựng NAV từ lượng có dấu, giá, mark và vốn ban đầu.
- [156 ca cạnh tranh](../tests/q12116/test_owner_decision_frontier.py)
  gồm 96 ca hai owner đổi target và 60 ca amend trong margin gross.
  IM 20 mỗi lot, tăng tổng lên 10 lot cần 200. Vốn 199 giữ lệnh
  và ưu tiên cũ. 200/201 nhận tăng lượng và xếp sau peer. Kiểm
  quyền tại receipt +3, số dư và cold restore ở mười điểm cắt.
  Kiểm sức chứa qua quyết định, thứ tự fill và số dư cuối.
  Không suy ra mọi số dư reserve trung gian hay mọi mô hình margin.
- [Kết quả source](../.maturin/backtest-execution-audit-r25/aud-64/review.json)
  588 mới và 1.262 hồi quy đạt, Rust 1.250 và 12 đối chứng riêng,
  Ruff ba tệp mới và Clippy đạt với cảnh báo manifest native có sẵn.
  [Cleanup](../.maturin/backtest-execution-audit-r25/aud-64/cleanup.json)
  tăng 683.646.976 byte trống, giữ 377 tệp. PASS_LOCAL_SCOPED.
  Kiểm theo hợp đồng mô phỏng, chưa chứng nhận parity sàn.

### AUD-65 · Hai bản cài offline

- [Nghiệm thu](../.maturin/backtest-execution-audit-r25/aud-65/review.json)
  trên commit 19c758a29c9b68e1f3db782b54dc0efba8fc2ca3, tree
  0a1b279d8151cc7083768acbf3fffcdc95becb96. Wheel trực tiếp và
  dựng lại từ sdist giống từng byte (f20b8b3f6f56). Cùng ELF
  ffe2d0b391f0, native dev build, CPython 3.12. Mỗi vai trò đạt
  1.850/1.850. ID ca kiểm khớp source, trace gọi method giữa hai
  vai trò trùng nhau. Không đo hiệu năng.
- [Đối chiếu cài đặt](../.maturin/backtest-execution-audit-r25/aud-65/receipts/installed-records.json)
  kiểm RECORD 901 tệp core và 5 native, 897 tệp package khớp
  source. Danh mục 51 method, 18 workload. Có 11 method
  QuantBTEndpoint thực gọi trong roster. Phạm vi theo AUD-64.
- [Cleanup](../.maturin/backtest-execution-audit-r25/aud-65/cleanup.json)
  tăng 412.995.584 byte trống, giữ 40 tệp. Cài lại khi chạy tiếp.
  PASS_LOCAL_SCOPED. CI, push và phát hành vẫn tạm dừng.

## Vòng 26 · Hai alpha ngược chiều trên cùng mã

Bobby duyệt từ ad16d1d. AUD-66 so sánh lệnh thoát với lệnh tăng,
quyền TP/SL khi thiếu thanh khoản, đổi dấu qua 0, phí và rebate,
funding, margin, thanh lý. Dùng [phân bổ](../docs/alpha_portfolio.md)
và [kiểm clock](../docs/execution_validation.md). Tách netting
ảo khỏi lệnh giao dịch vật lý. Oracle số nguyên hoặc phân số dựng
lại theo owner và kiểm tổng tài khoản. Đổi thứ tự, kiểm clock và
restore trong profile hỗ trợ. Chạy mới trên bản cài AUD-65, sửa
sai lệch tái hiện trong phạm vi rồi chạy hồi quy. AUD-67 kiểm lại
hai bản cài offline, ELF, RECORD, import và ID. Tái dùng artifact
đã ghim khi input trùng. Mỗi phase một primus-build tại một thời
điểm, 3 CPU, tối đa 8 GiB RAM. Đĩa tăng tối đa 8/2 GiB theo phase,
giữ 5 GiB và 100.000 inode. Chỉ dọn scratch đã kiểm của từng phase
trong .maturin/backtest-execution-audit-r26. Giữ log, bằng chứng
và artifact. Không mở CI, publish hoặc dữ liệu mới.

### AUD-66 · Phân bổ theo chủ lệnh và vị thế thực

- Base ad16d1d, bản cài AUD-65. [Probe](../.maturin/backtest-execution-audit-r26/aud-66/receipts/probe_net.log)
  trên V4/V5, Python/Rust. A Long 5, B bán 8, hai lượt tại 100,
  mark 88. Nếu bán được 2 hoặc 5 ở lượt đầu, SL của B kích hoạt
  khi chưa có lot của B, hủy sai phần chờ. Với target B −8, hai
  mức sức khớp đầu 6 và 8 làm tổng lượng bán là 13 và 8.
- [Baseline](../.maturin/backtest-execution-audit-r26/aud-66/receipts/baseline.xml)
  384/948 sai lệch, 192 mỗi backend. [Phân loại](../.maturin/backtest-execution-audit-r26/aud-66/receipts/failure_classes.json)
  theo tình huống gồm 32 kích hoạt không có lot, 72 mất phần
  lệnh cố định và 280 target đối chiều. Hai nguyên nhân có thể
  cùng tác động một target. Giữ log thăm dò owned0, trong đó 80
  ca dùng sai lịch funding 12 UTC. Đã dời fixture sang 16 UTC,
  chạy lại baseline và chỉ đếm kết quả cuối.
- [544 ca](../tests/q12116/test_opposing_owned_execution.py) dựng
  phí, vị thế, funding và PnL từng owner, so với NAV. Lệnh cố
  định 8 lot chỉ mở 3 sau khi bù 5. Target Short 8 có quyền
  đảo chiều phải bán 13 nếu đủ vốn và depth. Tính lại theo
  vị thế NET hiện tại khi mục tiêu ngược dấu. Tắt kích hoạt
  TP/SL khi lệnh chỉ bù lot của người khác, thu hồi con khi
  parent kết thúc mà owner chưa mở vị thế.
- [256 ca](../tests/q12116/test_owner_exit_add_contention.py)
  kiểm lệnh tăng cạnh tranh với TP/SL khi gap, nhóm trùng tên,
  target zero, cùng chiều và đảo chiều, hai clock và nhiều
  mức sức khớp. Chỉ target ngược dấu cần bù toàn bộ NET.
- [148 ca native](../tests/q12116/test_cross_owner_cashflows.py)
  gồm 40 ca maker rebate/taker fee và funding khi A giảm B
  tăng, 60 ca IOC thanh lý sâu 1–80 lot với gross 200 NET 80
  và 48 ca chuyển 20 lot tại 97, 120 tại 103, fixing trước,
  cùng hoặc sau quyết định, correction và cold restore. Chuyển
  nội bộ cho PnL gộp +420/−420, chỉ tính phí trên fill vật lý.
  Không cộng lại realized cash vào mark PnL từng alpha.
- [Hợp đồng sử dụng](../docs/strategy_inventory.md#opposing-owners-on-the-same-symbol).
  Giữ thứ tự xử lý lệnh và chính sách từng route. Không suy
  ra hỗ trợ giữ đồng thời Long/Short vật lý từ netting ảo.
  Chưa chứng nhận mọi tổ hợp hay parity với venue.
- [Biên nhận AUD-66](../.maturin/backtest-execution-audit-r26/aud-66/review.json)
  đạt 948 mới, 1.654 hồi quy trên source và ELF 52a7177bb2d3,
  Rust 1.250 và 12 đối chứng riêng. Ruff ba tệp mới và Clippy
  đạt với cảnh báo manifest native có sẵn. [Cleanup](../.maturin/backtest-execution-audit-r26/aud-66/cleanup.json)
  tăng 681.881.600 byte trống, giữ 380 tệp. PASS_LOCAL_SCOPED.

### AUD-67 · Nghiệm thu hai bản cài vòng 26

[Biên nhận](../.maturin/backtest-execution-audit-r26/aud-67/review.json)
từ c236b59109b47145f90febb1c787f71c525457cd, tree
ab83c1837b7f0b01d8db3a6b18949c96303ac289. Hai wheel giống
từng byte 0f01d3968443, cùng ELF 52a7177bb2d3. CPython 3.12,
native dev build. Cả hai đạt 2.602/2.602, cùng ID với source,
trace gọi method trùng nhau. [RECORD và method](../.maturin/backtest-execution-audit-r26/aud-67/receipts/installed-records.json)
kiểm 901 tệp core, 5 native. 897 tệp package khớp source.
Gọi thực tế 7 method QuantBTEndpoint trong danh mục 51 method,
18 workload khai báo. [Cleanup](../.maturin/backtest-execution-audit-r26/aud-67/cleanup.json)
tăng 409.436.160 byte trống, giữ 40 tệp. Cần cài lại khi chạy
tiếp. PASS_LOCAL_SCOPED. Giới hạn theo AUD-66. Không đo
tốc độ, không chạy hosted CI hoặc phát hành.

## Vòng 27 · Lệnh điều kiện qua gián đoạn và mở cửa lại

Bobby duyệt từ ac6fcaf. AUD-68 kiểm stop-market, stop-limit, GTD,
trailing, OCO và bracket sau TP partial, funding, margin và thanh lý
khi thanh khoản bị gián đoạn. Tách gap giữa giá quan sát, không có
sức khớp, thiếu dữ liệu và khoảng trống lịch. Theo [clock và path](../docs/ohlcv_execution.md),
[quy tắc lệnh](../docs/order_fill_policies.md) và
[agenda native](../docs/upgrades/q121-10/policy_examples.md).
Đối soát giá, lot, trạng thái, phí, NAV, quyền sử dụng depth, cutoff
và cold restore trên route hỗ trợ. Thử ca mới trên bản cài AUD-67,
sửa sai lệch đã tái hiện và kiểm hồi quy. AUD-69 kiểm hai bản cài
offline, import, ELF, RECORD, ID và trace. Tái dùng artifact khi trùng
đầu vào. Mỗi phase một primus-build tại một thời điểm, 3 CPU, 8 GiB
RAM, tăng đĩa tối đa 8/2 GiB theo phase, giữ 5 GiB và 100.000 inode.
Chỉ dọn scratch đã kiểm kê từng phase trong .maturin/backtest-execution-audit-r27.
Giữ log, bằng chứng và artifact. Không mở dữ liệu mới, CI hay public.

### AUD-68 · Tái hiện và quyết định nghiệp vụ

Trên bản cài AUD-67, [718 ca mới](../.maturin/backtest-execution-audit-r27/aud-68/receipts/baseline.xml)
có 88 ca sai do cùng một lỗi, gồm 80 ca public và 8 ca checkpoint.
Lệnh bán stop-limit 5 lot, trigger 96, limit 94 đã kích hoạt tại 90
nhưng thiếu thanh khoản. Tại 86, REPLACE GTD hết hạn ngay hoặc trước
lúc tiếp nhận vẫn hủy stop gốc. Khi mở lại, lệnh gốc đáng lẽ khớp
3 × 120 và 2 × 104. Với vốn 1.000, mua 5 × 100, NAV cuối trước phí
là 1.068. Bản cũ giữ 5 lot theo giá 104 nên NAV chỉ còn 1.020 và
vị thế mất bảo vệ. [Trace gốc](../.maturin/backtest-execution-audit-r27/aud-68/receipts/greplace.log).

Q121 kiểm hạn trên clock tiếp nhận trước khi thay đổi order và alias.
[Hợp đồng GTD](../docs/ohlcv_execution.md#replacing-an-order-across-a-gap-in-v4-or-v5)
dùng Open V4 hoặc Close V5. Lệnh thay thế đã hết hạn bị từ chối với
`REPLACEMENT_EXPIRED_AT_INGRESS` (16). Mục tiêu còn sống giữ trigger,
ưu tiên và ID cũ. Lệnh hợp lệ lúc tiếp nhận vẫn có thể hết hạn trước
giá khớp đầu tiên. Giữ từ chối mốc nằm ngoài biên lịch. Lượt thử đầu
báo [40 lỗi truyền kết quả Rust](../.maturin/backtest-execution-audit-r27/aud-68/receipts/focus.xml).
Đã nối mã 16 qua cả hai bộ kiểm disposition và event, chỉ cho phép
ở nhánh REPLACE hoặc event reject. [Kiểm lại 240 ca](../.maturin/backtest-execution-audit-r27/aud-68/receipts/focus2.xml).
Dùng core và native đi cùng nhau khi chạy lại.

| Ca mới | Phép kiểm |
| --- | --- |
| [240 GTD](../tests/q12116/test_reopen_expiry.py) | Hai phía, V4/V5, Python/Rust, tape và callback cho REPLACE, lịch nghỉ 24h, giá và phí từng fill, lệnh cũ so với lệnh thay thế. |
| [8 checkpoint](../tests/q12116/test_reopen_stop_checkpoint.py) | Đổi ID trước trigger, dùng alias cũ, kể cả child chờ parent. Ba lần restore sau trigger, reject và partial. |
| [108 trailing](../tests/q12116/test_halt_trailing_settlement.py) | Lệch một tick, rebound, book cũ, fixing, payment, receipt đến muộn và chín điểm cắt. |
| [72 funding](../tests/q12116/test_funding_without_depth.py) | Equity tại MM và hai bên biên, hai fixing, không còn depth, hồi giá rồi thanh lý hoặc thoát thường. Kiểm phí, NAV và audit. |
| [290 OCO](../tests/q12116/test_reopening_profit_commitment.py) | 216 lượt BAR1M qua hai feedback và ba cutoff, hai ca từ chối nhiều TP trên route này, 72 lượt native hai TP theo số lot còn rảnh và ngân sách từng quote. |

Không suy diễn tick thật từ OHLC. BAR1M trong fixture này có một TP.
Với native spot fill-OCO, khi mọi lot đều đang cam kết cho TP, stop
có thể chưa khớp được dù có quote. Giữ số dư thật qua hạn lệnh.
Sổ kiểm không chứng nhận nội quy riêng của sàn hoặc parity paper/live.

[Biên nhận AUD-68](../.maturin/backtest-execution-audit-r27/aud-68/review.json).
Lượt source đầu đạt 2.712 ca, 85 lỗi setup do fixture projection cô lập
thiếu market_tape và ohlcv_observations. Giữ [JUnit gốc](../.maturin/backtest-execution-audit-r27/aud-68/receipts/final.xml).
Chỉ sửa loader của fixture để nạp đủ phụ thuộc và chọn đúng package
đang kiểm. [Kiểm lại](../.maturin/backtest-execution-audit-r27/aud-68/receipts/cold.xml)
đạt đúng 85 ID trên cùng source runtime và ELF. Tổng 2.797 ID đạt,
gồm 718 mới và 2.079 hồi quy. Rust engine và execution 1.250 ca,
12 đối chứng tách riêng đều đạt. Clippy qua, còn cảnh báo kế thừa
lint trong native manifest. Ruff qua năm tệp mới.
[Cleanup](../.maturin/backtest-execution-audit-r27/aud-68/cleanup.json)
giữ 409 tệp, tăng 719.761.408 byte trống. Cần cài lại khi rerun.

### AUD-69 · Hai bản cài và bàn giao vòng 27

Ứng viên 9a62d3a1742f84470f30360eae171f47bdc3236f, tree
c6c537848a3e2d29f640031a4be30ef73423c021 đạt PASS_LOCAL_SCOPED.
[Hai lần chạy độc lập](../.maturin/backtest-execution-audit-r27/aud-69/review.json)
đều đạt 2.797/2.797 trong một lượt gồm cả 85 ca projection,
718 ca mới và tổng cộng 2.079 ca hồi quy. Hai cảnh báo V2 retired
ở đối chứng off-calendar. Wheel trực tiếp và wheel dựng từ sdist trùng
byte, SHA-256 1189f81bb9b2643a0b49cc71e70850875a8cb4d73853069fd37951f012ad3e5c.
ELF f6f4325fb6ad67e9be8ccdd53230c9531b84b98375f555f056f3fdd9ba440688.
[Kiểm RECORD](../.maturin/backtest-execution-audit-r27/aud-69/receipts/installed-records.json)
đủ 901 tệp core và 5 native, 897 tệp package khớp nguồn. ID và trace
trùng nhau. Có 17/51 method QuantBTEndpoint thực gọi. Danh mục có
18 workload. [Cleanup](../.maturin/backtest-execution-audit-r27/aud-69/cleanup.json)
tăng 415.567.872 byte trống, giữ 40 tệp. Cần cài mới khi chạy lại.
Giữ giới hạn AUD-68. Không chạy hosted CI, push hoặc phát hành.

Đề xuất vòng 28 kiểm retry sau mất kết nối khi chưa rõ lệnh đã được
chấp nhận hay chưa. Phân biệt gửi lại cùng ID, thay đổi nội dung,
lệnh mới và receipt muộn. Kiểm từng lần giữ vốn, fill, phí, trả vốn
và số dư sau restore theo đúng hợp đồng từng route. Chờ duyệt.

## Vòng 28 · Gửi lại lệnh và khôi phục trước ACK

Bobby duyệt từ e07050b. AUD-70 kiểm [vòng đời](../docs/upgrades/q121-08/order_transition_tables.md)
khi lệnh gửi lại, sửa hoặc hủy gặp fill trước ACK. Tách ID command,
order, report, fill và source event. Giữ quy tắc từng profile, phân biệt
gửi lại cùng nội dung, xung đột, lệnh mới và receipt sai thứ tự.
Đối chiếu tiền phong tỏa, cash khả dụng, phí, funding, vị thế và NAV
trước và sau restore. Tạo ca mới trên AUD-69, sửa lỗi có phản chứng,
chạy hồi quy theo owner. AUD-71 xác nhận wheel và sdist offline, kiểm
ID, trace, RECORD, import và ELF. Mỗi phase chạy tuần tự qua primus-build,
3 CPU, 8 GiB RAM, đĩa tăng tối đa 8/2 GiB, dự phòng 5 GiB và 100.000
inode. Chỉ dọn scratch đã kiểm kê trong .maturin/backtest-execution-audit-r28.
Giữ log, bằng chứng và artifact. Không mở dữ liệu mới, CI hoặc public.

### AUD-70 · Quyền sở hữu fill khi gửi lại lệnh

[Hợp đồng báo cáo](../docs/upgrades/q121-08/public-order-contract.md#retrying-an-order-after-a-missing-acknowledgement)
và [bảng chuyển trạng thái](../docs/upgrades/q121-08/order_transition_tables.md).
Trên wheel AUD-69, [294/444 ca mới thất bại](../.maturin/backtest-execution-audit-r28/aud-70/receipts/baseline.xml).
Đây là số biến thể, không cộng thành số nguyên nhân độc lập.

| Ca mới | Đối chứng trên bản trước và quyết định |
| --- | --- |
| [124 recorded](../tests/q12116/test_retry_recorded_lineage.py) | 112 fill, 4 nhóm correction và 8 expiry sai liên kết. Fill 1 lot giá 1.000 ở t10 phải thuộc PLACE revision 1, kể cả khi khả dụng t14 sau khi amend giá 990 hiệu lực t13. Kiểm ID trên 2^53, phí và rebate, cả hai loại report và bảy điểm restore. Expiry t16 trả vốn đúng một lần dù còn ACK hủy. |
| [108 ID và receipt](../tests/q12116/test_reconnect_command_ownership.py) | 14 PLACE tái dùng ID và 8 amend/cancel chưa có đích mượn task hoặc số lượng của lệnh khác. Từ chối không gắn order snapshot. Kiểm xung đột payload, trùng fill, hai receipt đảo thứ tự, che số lượng và số dư client. |
| [96 partial và funding](../tests/q12116/test_retry_modeled_settlement.py) | 96 ca gắn sai ID khi chờ hủy hoặc sửa. Khớp t6 và t9 theo PLACE, fixing t10, sửa hiệu lực t12, thanh toán t13, phần còn lại t17 và receipt t23. Kiểm hai phía, IM, phí, NAV và tám mốc cắt. |
| [116 ca qua route](../tests/q12116/test_retry_venue_paths.py) | 16 ca maker trong book và 36 ca BAR1M gắn sai command. Đối chiếu G97 tổng hợp, số tiền giữ cho 88 lot chưa khớp, hai feedback, sửa hoặc hủy đúng lúc touch và ngay sau đó. 48 đối chứng V4/V5 Python và Rust từ chối PLACE trùng order ID. |

Q121 lấy command từ lịch sử revision được nhận, dùng revision gốc cho
fill và correction, revision đang hiệu lực cho terminal tự động. Nhóm
correction qua nhiều revision trả một snapshot tổng hợp theo revision
đang hiệu lực. Cần đọc member khi phân bổ chi tiết. ACK giữ command
của yêu cầu. Giữ lịch, thuật toán matching và quy tắc posting. Trên
recorded, một fill cũ giá 1.000 phí 5 nhận sau khi dành 3.960 cho amend
có thể chỉ còn 2.955 so với 2.970 cần giữ. Kiểm [UnfundedRemainder](../.maturin/backtest-execution-audit-r28/aud-70/receipts/shortfall.log)
và số dư thật. Không tự bù từ tiền khả dụng.

[Source lần đầu](../.maturin/backtest-execution-audit-r28/aud-70/receipts/final.xml)
đạt 1.215/1.217. Hai ca Q121-10 cũ đòi fill t12 mang ID hủy 9000
chưa hiệu lực. [Ca sửa](../tests/algorithms_q12110/test_q12110_boundaries.py)
kiểm cả hai fill theo PLACE 1000, ACK hủy 9000 t15 nhận t17, giữ
nguyên kiểm tiền và task. [Chạy lại toàn module](../.maturin/backtest-execution-audit-r28/aud-70/receipts/boundary.xml)
33/33 trên cùng ELF, chỉ đổi file kiểm này. Tổng 1.217 ID đạt,
444 mới và 773 hồi quy. [18 restore bổ sung](../.maturin/backtest-execution-audit-r28/aud-70/receipts/rejected_cold.log)
kiểm từ chối không có task xen giữa hai report hợp lệ.
Giữ log thử ban đầu gồm lỗi handshake của fixture, shape vị thế,
observer phút dùng nhầm cho depth và oracle bỏ sót tiền giữ lệnh xa.
[Review](../.maturin/backtest-execution-audit-r28/aud-70/review.json)
ghi 1.250 Rust và 12 control đạt, Clippy đạt với cảnh báo kế thừa lint
của manifest native, Ruff qua bốn tệp mới. [Cleanup](../.maturin/backtest-execution-audit-r28/aud-70/cleanup.json)
tăng 681.574.400 byte trống, giữ 424 tệp. Cần cài lại để chạy tiếp.

### AUD-71 · Hai bản cài và bàn giao vòng 28

[Review hai bản cài](../.maturin/backtest-execution-audit-r28/aud-71/review.json)
PASS_LOCAL_SCOPED trên 4b1257785e7cdd66c4ddee65cf50fd44136414da,
tree e48a09898c0d07ff079ad59319ded34767845b6d. Wheel trực tiếp và
wheel dựng từ sdist đều đạt 1.217/1.217 trong một lượt mỗi bản, gồm
444 mới và 773 hồi quy. Trùng từng ID và trace gọi method, SHA-256 wheel
8a1f3054ae329bf1077de31039f91f694589df67f59e6d4c9fdeeff3114e76b4.
ELF 239f03b09d879de7cb21390ba0c180e4bd01d124b2ed37883c26f5c67bffe1f5.
[RECORD và phạm vi](../.maturin/backtest-execution-audit-r28/aud-71/receipts/installed-records.json)
đủ 901 core và 5 native mỗi bản. 897 tệp package khớp source.
Roster gọi 10/51 method public, kiểm danh mục 18 workload. Không suy ra
đã chạy toàn bộ 51 method. [Cleanup](../.maturin/backtest-execution-audit-r28/aud-71/cleanup.json)
tăng 408.674.304 byte trống, giữ 40 tệp. Cần cài lại để chạy tiếp.

Không còn lỗi tái hiện chưa xử lý trong ma trận. Quy tắc retry dựa trên
lịch sử còn lưu của cùng phiên hoặc checkpoint tương thích. Phiên độc lập
không tự biết lệnh của phiên trước. G97 dùng book tổng hợp. OMA và TS
vẫn cần trace venue nếu yêu cầu đối chứng tự khớp paper/live. Không
chạy CI, push hay phát hành.

Đề xuất vòng 29 cho Q121, OMA và RI kiểm correction nhiều revision với
partial fill trước và sau amend, hủy phần dư rồi đảo vị thế. Kiểm từng
member so với report tổng hợp, phí hoàn lại, giá vốn, PnL, reserve và
số dư client qua từng lần khôi phục. Dùng oracle tái dựng từ posting
độc lập, đổi thứ tự nhận và thử gửi lại sau correction. Chờ duyệt.

## Vòng 29 · Correction qua nhiều revision và đảo vị thế

Bobby duyệt từ 7642095, tree 8c8f10a84c11cd0f20c001ea6cf1b4931cdc29b3.
AUD-72 kiểm [quyền sửa và thời điểm báo cáo](../docs/upgrades/q121-08/public-order-contract.md)
với partial fill, amend, cancel phần dư, đảo chiều và sửa fill cũ.
So sánh từng member, posting, tiền giữ, phí, giá vốn, PnL, NAV và receipt
với oracle độc lập. Kiểm đổi thứ tự nhận, retry, sai witness và restore.
Tái hiện trên AUD-71, sửa sai lệch theo owner và kiểm hồi quy. AUD-73
kiểm hai bản cài offline, import, RECORD, ELF, case ID và trace. Chỉ dùng
dữ liệu tổng hợp. Mỗi lượt primus-build tuần tự 3 CPU, RAM 8 GiB,
đĩa tăng tối đa 8 GiB và 2 GiB theo phase, giữ 5 GiB và 100.000 inode.
Chỉ dọn scratch đã kiểm kê trong .maturin/backtest-execution-audit-r29,
giữ log, artifact và biên nhận. Không chạy CI hay phát hành.

### AUD-72 · Kiểm giới hạn từng lần sửa và mốc khớp hết

**Q121 lifecycle và OMA reserve.** [494 ca mới trên AUD-71](../.maturin/backtest-execution-audit-r29/aud-72/receipts/baseline.xml)
có 40 thất bại thuộc hai lỗi P1. [Ca tái hiện](../tests/q12116/test_historical_revision_demand.py)
giữ cùng dữ liệu và chỉ thay cách gửi, thứ tự nhận hoặc lượng khớp.

- 24 ca nhận quá số lot. Lệnh 2 lot đã khớp 1 rồi tăng lên 5. Khi
  sửa fill cũ thành 3, bản trước ghi tiền khả dụng 9.504, giữ 202 và
  có 3 lot. Bản sửa từ chối cả gói, giữ 9.495, 404 và 1 lot cùng phí
  cũ. Cả báo cáo từng fill và lũy kế phải tuân thủ từng tổng được chấp
  nhận theo thứ tự hiệu lực, kể cả bước 5 → 2 → 5 không có giao dịch
  ở giữa. Kiểm lại khi đọc trạng thái bền vững.
- 16 ca mất quyền sửa giá. Fill t5 đến ở t15 làm đủ 5 lot. Mốc
  khớp cuối vẫn là t11. Sửa giá của fill t11 từ 98 về 96 ở t22,
  nhận ở t26. Với 4 lot giá 97 và 1 lot giá 96, phí 5, tài khoản
  còn 9.511, dự trữ 0 và NAV 10.011. Giữ thời điểm biết đã khớp hết
  tách khỏi thời điểm kinh tế. Dùng thứ tự nguồn nếu trùng giờ và
  bỏ qua fill đã bị hủy.

**Đối soát tài khoản và báo cáo.** 64 ca về hai biên trên, 174 ca
[nhóm sửa spot](../tests/q12116/test_group_amend_reconciliation.py)
và 256 ca [đảo chiều linear](../tests/q12116/test_amended_reversal_journal.py).
Trong đó có 190 ca khôi phục từ checkpoint. Nhóm spot kiểm hai thành viên
với một báo cáo tổng, cả khi hủy phần dư. Sai revision, sai mốc xác nhận
hoặc quá lượng đều phải giữ nguyên trạng thái trước nhóm. Với linear,
dựng lại dòng tiền từng tài khoản, phí theo phân số và giá vốn từ fill.
Ví dụ mua 2 @100 và 1 @106, bán 5 @112 rồi mua lại 2 @108. Sửa giá bán
thành 115 và phí bán từ 5 về −1. Chia phí theo tỷ lệ 3/5 và 2/5,
hai khoản lãi ròng 36,6 và 12,4 cộng thành 49 thay cho 28. Kiểm cả
hai hướng, sửa kích thước đến 0, thu lại khoản hoàn trước lúc client
nhận báo cáo hoàn, và số giao dịch đóng sau sửa.

Q121 giữ ledger. RI dùng kết quả đã sửa qua `fill_replay` để đối chiếu
với posting của `event_driven`. Số liệu tại cutoff của client kiểm qua
receipt. Không dùng báo cáo tính lại cho quyết định trước đó. Giữ ABI và
schema checkpoint. Phạm vi theo [hợp đồng](../docs/upgrades/q121-08/public-order-contract.md),
chưa bao phủ mọi tổ hợp correction với bracket phụ thuộc hoặc venue thực.

[Biên nhận AUD-72](../.maturin/backtest-execution-audit-r29/aud-72/review.json)
đạt 494 ca mới và 870 hồi quy trên 43 module. Rust 1.253 ca và 12
đối chứng chạy riêng đều đạt. Ruff và Clippy đạt, còn cảnh báo manifest
có sẵn. Giữ cả log thử bị trùng mã nguồn sự kiện và sai thứ tự khả dụng.
[Cleanup](../.maturin/backtest-execution-audit-r29/aud-72/cleanup.json)
giữ 375 tệp và ghi nhận tăng 682.270.720 byte trống.

### AUD-73 · Hai bản cài với native vòng 29

**PASS_LOCAL_SCOPED** tại 3a518b00f9f1a84e5f6d08175c6e93b403f1c8e0,
tree fc8edcd5374b5c982bc0e0dfb12da7afca4feaa6. Q121 kiểm đúng artifact.
Đầu vào đóng gói core không đổi. Đối chiếu 1.132 tệp nguồn trong sdist
rồi kế thừa hai wheel core 1.4.0 của AUD-71, bản trực tiếp và bản dựng
từ sdist. Cài riêng offline bằng CPython 3.12 cùng native 0.4.6 mới.
[Biên nhận và SHA-256](../.maturin/backtest-execution-audit-r29/aud-73/review.json)
ghi 1.364/1.364 mỗi bên, trùng tập ID với AUD-72 và trùng trace giữa
hai bản cài. Cùng ELF và wheel core giống từng byte.

[Đối soát RECORD và đường gọi](../.maturin/backtest-execution-audit-r29/aud-73/receipts/installed-records.json)
đạt 901 mục core, 5 native mỗi bản. 897 tệp package khớp source.
Registry có 51 method và 18 workload. Tám method thực sự được gọi gồm
`backtest`, `event_driven`, `event_driven_chronological`, `fill_replay`,
`full_report`, `native_event_lifecycle`, `native_event_strategy` và
`simulate`. Kết quả gắn với các ca đã chạy trên từng route.
[Cleanup](../.maturin/backtest-execution-audit-r29/aud-73/cleanup.json)
giữ 40 tệp, tăng 95.014.912 byte trống. Cần cài lại trước khi chạy tiếp.
Chưa phát hiện lỗi còn tái hiện trong ma trận. CI và phát hành vẫn dừng.

Đề xuất vòng 30 kiểm lượng bảo vệ sau khi sửa hoặc hủy fill của lệnh
mẹ đã khớp một phần. Đối chiếu quyền bán của TP/SL, OCO và tiền giữ
khi một lệnh con đã khớp, lệnh kia đang chờ hủy và client mất kết nối.
Tại từng cutoff, kiểm lot thực còn lại, ngăn tự đảo vị thế và đối soát
phí sau restore. Với tổ hợp chưa hỗ trợ, kiểm lỗi rõ và tính nguyên tử
của trạng thái. Chờ Bobby duyệt.

## Vòng 30 · Quyền thoát sau khi thay đổi lượng khớp lệnh mẹ

Bobby duyệt từ cb9f643. AUD-74 kiểm trên dữ liệu tổng hợp theo
[hợp đồng lệnh](../docs/upgrades/q121-08/public-order-contract.md).
Dựng lại vị thế, phí, tiền giữ và quyền thoát khi TP đã khớp một phần,
SL chờ, sửa hoặc hủy fill trước đó, hủy lệnh và khôi phục. Tách
ActualFillBracket với báo cáo gốc khỏi correction trên lệnh reduce-only.
Kiểm cả từ chối nguyên tử cho tổ hợp ngoài hợp đồng. Tái hiện trên
AUD-73 trước khi sửa và chạy hồi quy theo phần giao. AUD-75 kiểm hai
bản cài offline, RECORD, đường import, ID, trace và ELF. Mỗi lượt
primus-build tuần tự 3 CPU, RAM 8 GiB. Đĩa tăng tối đa 8 và 2 GiB,
dự phòng 5 GiB và 100.000 inode. Chỉ dọn scratch của từng phase trong
.maturin/backtest-execution-audit-r30 theo inventory sau khi kiểm hash.
Giữ evidence và artifact. CI và phát hành dừng.

### AUD-74 · Hai mốc kiểm quyền thoát và chờ hủy sau STP

**PASS_LOCAL_SCOPED**. [Đối chứng trên AUD-73](../.maturin/backtest-execution-audit-r30/aud-74/receipts/baseline30.xml)
trượt 96/350 ca. Ba nhóm sai lệch P1 đã được sửa.

- **Q121, 34 ca linear.** [128 ca về quyền giảm](../tests/q12116/test_reduction_economic_rights.py)
  kiểm hai chiều, gross và cross, báo cáo từng fill và lũy kế. Khi sửa
  10 lot xuống 7 sau TP bán 4 thì chỉ còn quyền bán 3. Sửa xuống 3
  sẽ làm giao dịch đã bán 4 đảo chiều. Bản cũ vẫn chấp nhận nếu có
  thêm 4 lot sau t15 trước khi biết TP. So cặp mua t14 và t16 với
  cùng TP kinh tế t15, báo t34. Kiểm cả correction đến trước và sau TP.
  Bản sửa giữ nguyên posting, phí và vị thế trước gói sai.
- **Q121, 14 ca spot.** [36 ca về phí cơ sở](../tests/q12116/test_spot_protection_clock.py)
  kiểm debit gốc và sửa phí. Tại t10 cần 1 đơn vị để bán và 1 để trả
  phí. Mua thêm 1 ở t9 đủ điều kiện, mua ở t11 hoặc t13 không thể bù.
  Kiểm audit, compact, score và khôi phục. Kiểm tiền có thể chi và
  reservation tại lúc ghi sổ vẫn giữ nguyên.
- **OMA, 48 ca bracket.** [186 ca lệnh bảo vệ](../tests/q12116/test_protection_after_parent_change.py)
  gồm 144 tổ hợp khớp một phần, OCO theo trigger hoặc fill, actor
  client hoặc native, trễ phản hồi và thanh khoản chia nhỏ. Còn 24 ca
  restore và 18 ca từ chối correction trực tiếp trên recorded algorithm
  V2. TP bán 4, SL bị STP chặn ở t22 do còn lệnh mẹ mua. Phản hồi tức
  thời từng làm thuật toán phát lệnh lặp ngay trước khi biết hủy ở t24.
  Sau STP, chờ trạng thái kết thúc lệnh mẹ rồi tính lại lượng có thể bán.
  Giữ lần chặn đầu tiên, phí theo từng fill và chờ thanh khoản hợp lệ.

Trong 96 ca trượt, 24 restore bản cũ chạm giới hạn 32 phản hồi của bộ
kiểm. Đối chứng riêng tăng giới hạn nhận lên 256 và microstep lên 512
trên hai bản, không đổi mặc định sản phẩm. [Trước](../.maturin/backtest-execution-audit-r30/aud-74/receipts/fullDrainOld.log)
dùng 31 hành động và dư 6 hoặc 7 lot. [Sau](../.maturin/backtest-execution-audit-r30/aud-74/receipts/fullDrainNew.log)
dùng 6–8 hành động, không phát lệnh thay thế trong [22,24) và cuối
phiên hết vị thế trong cả 24 ca. Giữ log chạy thử, gồm lần build lỗi,
fixture thiếu clock và lần thử sai đường import. Chỉ tính JUnit của bộ
cuối cùng. Các phép kiểm tăng giới hạn không cộng thêm vào tổng.

[Biên nhận source](../.maturin/backtest-execution-audit-r30/aud-74/review.json)
đạt 350 mới, 1.608 hồi quy trong 37 module. Rust 1.254 và 12 đối chứng
đều đạt, Ruff và Clippy đạt, có cảnh báo Cargo manifest sẵn có.
[Cleanup](../.maturin/backtest-execution-audit-r30/aud-74/cleanup.json)
giữ 745 tệp, tăng 718.548.992 byte trống.

Q121 kiểm cả lượng tại mốc kinh tế và quyền tại lúc ghi sổ. Lịch sử
đảo thứ tự dùng bản sửa mới nhất của từng gốc, cùng giờ giữ thứ tự
commit. Chỉ đọc chênh lệch posting, không sửa lịch sử quyết định.
Score và compact dựng lại chênh lệch spot bằng kernel staging hiện có
khi thiếu posting. Chưa đo chi phí trên lịch sử dài bị đảo thứ tự.
Không đổi ABI, schema checkpoint hay phiên bản. Checkpoint vi phạm
điều kiện mới có thể bị từ chối. Dùng prefix hợp lệ và nguồn đã sửa.
RI chỉ đọc biên nhận theo cutoff. [Giới hạn bracket](../docs/upgrades/q121-10/oco_bracket_profiles.md#parent-changes-and-protective-retries)
vẫn tách V2 dùng fill gốc với lệnh reduce-only khai báo tường minh.
Chưa cấp quyền sửa tự động mọi lệnh con trên bracket V2.

### AUD-75 · Kiểm cài đặt quyền thoát

[Hai vai trò](../.maturin/backtest-execution-audit-r30/aud-75/review.json)
trên d086014b1a93fcf625fdefe53932cfb3f202e346, tree
3ddc6e4b15e705b454d3ad8060635c68f5896329 dùng lại core AUD-73
đã đối chiếu 1.132 tệp sdist và native AUD-74. Mỗi JUnit đạt 1.958
ca, cùng ID và dấu vết, gồm 350 ca mới. Bốn method chạy thực trong
51 method công bố. Từng RECORD hợp lệ và 897 tệp package khớp source.
Tiến trình cha thoát 143, mã thoát con rebuilt không thu được.
Giữ nguyên tình trạng này trong review cùng JUnit hoàn chỉnh,
log pytest 1.958 passed và kết quả kiểm độc lập sau khi con kết thúc.
[Cleanup](../.maturin/backtest-execution-audit-r30/aud-75/cleanup.json)
giữ 41 tệp và tăng 95.158.272 byte trống.

### AUD-76–77 · Vòng 30 bổ sung theo yêu cầu QBT-1/5/6

- AUD-76 do Q121 và OMA phụ trách. Dựng lại bằng API công khai trên
  core 1.3.0/native 0.4.5 và ứng viên, với 5,1 vốn, 10 × 100,
  rate 0,006 tại 08:00 UTC. Ghim leverage 200, phí 0 cho ca gốc,
  thay đổi MMR, chiều, phí, multiplier, phase và thời điểm. Kiểm
  trạng thái, bar, fill, funding, NAV có dấu và thiếu hụt sau thanh lý.
  Giữ quyền ghi sổ ở runtime hiện có. Đối chứng AMEND, stop mới
  và stop đang chờ, post-only, working IM và mark riêng theo route.
  [Mã OKX](https://www.okx.com/docs-v5/en/) quy định 51280 cho
  SL vượt last. Không suy diễn khả năng thực thi từ lớp dịch lệnh.
- AUD-77 kiểm cài đặt hai vai trò wheel và sdist cùng native,
  origin, RECORD, hồi quy bị ảnh hưởng và bàn giao giới hạn. Mỗi
  pha dùng một slot offline primus-build, 3 CPU, 8 GiB RAM, thêm
  tối đa 2 GiB đĩa, giữ 5 GiB và 100.000 inode. Chỉ thu hồi scratch
  riêng sau khi kiểm tệp đang mở và hash. Giữ artifact và log cả khi lỗi.
  CI, publish, tài khoản thật và quyết định paper/live vẫn tạm dừng.

### AUD-76 · Kết quả funding và năng lực lệnh

[Baseline phát hành](../.maturin/backtest-execution-audit-r30/aud-76/receipts/release-pre2.log)
và [ứng viên trước sửa](../.maturin/backtest-execution-audit-r30/aud-76/receipts/current-pre2.log)
dùng fixture tương đương. Không tìm thấy đúng hàm v58 trong nguồn đã rà.
Hạch toán tuyến tính. Với MMR 0,005, bill 6 tại bar 3 đóng đủ 10
hợp đồng. QBT-1 ghi Bankrupt 6, NAV −0,9, thiếu chỉ số bar và
deficit riêng. Tắt MMR thì còn 10 hợp đồng và deficit kinh tế 0,9,
chưa thanh lý. QBT-5 dùng mô hình NAV sàn 0, thiếu 0,9. Giữ nguyên
kinh tế, công bố một dòng deficit ở bar thanh lý, phân biệt equity
âm còn mở. Legacy sau funding đọc lại từ NAV trước, PnL theo hệ số
và bill ròng. V4/V5 dùng witness trước khi đặt NAV về 0. Audit
đối chiếu phần thiếu hụt trong phân bổ cuối, tránh trừ tiền hai lần.
Các profile có lệnh thanh lý thực tiếp tục theo ledger riêng của profile.

QBT-6 có AMEND, đã thay 2 @95 thành 1 @101. Generic stop không kiểm
51280. Giữ phép kiểm tại adapter OKX với reference có clock. Chặn
tham số venue bị bỏ qua trên candle, kể cả khi metadata đổi sau lúc
tạo lệnh. [Giới hạn và hướng sử dụng](../docs/ohlcv_execution.md#funding-insolvency-and-venue-requirements).
[Source](../.maturin/backtest-execution-audit-r30/aud-76/review.json)
trượt 60/62 phép kiểm đầu trước sửa, đạt 82 mới và 965 hồi quy
sau sửa. Ruff đạt trên hai tệp thêm. [Cleanup](../.maturin/backtest-execution-audit-r30/aud-76/cleanup.json)
tăng 42.700.800 byte trống. AUD-75 đã xác minh lại pytest_exit 0
ở cả hai monitor. Thiếu mã thoát của shell bọc lượt rebuilt.

### AUD-77 · Ứng viên local vòng 30

[Hai bản cài](../.maturin/backtest-execution-audit-r30/aud-77/review.json)
từ 16a57c4c343a90bb0f51cd8c73db3835194ce85d, tree
7ca106dd7338f02abebac3a1c87a8b8de262d841. Mỗi vai trò đạt 1.047/1.047
với 82 ca mới và 965 hồi quy, gồm 350 ca AUD-74. Cả hai lượt
có mã thoát 0 và 55 cảnh báo profile retired. Chín method public
chạy thực. Kiểm 51 khai báo và 18 workload. JUnit và dấu vết gọi
khớp theo ID. Hai wheel cùng SHA-256
`02b3afe19e2fefb0de64446fd6283de51a5891c530c25db5c763de9b9d7bcb45`,
dùng native AUD-74 với ELF
`db93d59459fe57a79fbfc3420961e720a771053e5c14aaf278927c2eb5d34f27`.
Đối chiếu 1.133 nguồn sdist, 898 tệp package, 902 mục RECORD core
và 5 mục native. [Cleanup](../.maturin/backtest-execution-audit-r30/aud-77/cleanup.json)
tăng 418.308.096 byte trống và 16.827 inode. Cài mới khi chạy lại.

Khi rollback, quay lại cả cặp artifact đã ghim của pha trước trong
môi trường riêng. Bản cũ có thể bỏ qua yêu cầu lệnh, thiếu deficit
và báo bar −1. Không lấy bản cũ làm bằng chứng cho các trường mới.
Chưa nghiệm thu profile sàn trọn gói hay đối chiếu live. Đề xuất
vòng 31 kiểm khả năng bảo toàn các yêu cầu venue qua prepared,
chuyển lệnh adapter, amend/replace, restore và đọc archive.

### AUD-78–79 · Vòng 31 giữ yêu cầu thực thi qua các lớp

Bobby duyệt sau 3e8a186593211144b278cb5547e074abcee95ca5, tree
d8197647753e8ddb476de40fd41a2bbaf5a099b2. Đối chiếu
[phạm vi](../docs/ohlcv_execution.md#funding-insolvency-and-venue-requirements)
và [kiến trúc](../docs/architecture/execution-plan.md). Rà Q121
95d4679, RI 3000958, OMA 26aaa56, NEXT d05872d và MAC bcf5a33.
Không có thay đổi source chưa ghép từ các mốc này. MAC còn biên nhận
tài liệu riêng. OMA giữ mapping, policy và preflight. Q121 giữ
execution, prepared và ledger. RI kiểm lịch sử, cutoff và readback.

AUD-78 dùng definition tổng hợp, trước hết chạy lại trên bản vòng 30.
Kiểm giữ nguyên instrument, multiplier, quyền và clock từ adapter
qua SDK đến matcher Python/Rust. Đổi một điều kiện mỗi lần, thử
đường trực tiếp, prepared, callback, AMEND/REPLACE, post-only,
reduce-only, working IM, mark_px và stop. So kết quả với số lượng,
giá và không phát sinh giao dịch khi hợp đồng bị từ chối. Đối chiếu
funding, deficit, restore và archive theo profile có hỗ trợ. Không
tự gán khả năng venue cho lệnh nến hay đổi mô hình tài khoản.
AUD-79 cài mới cả hai vai trò, xác minh source, RECORD, ELF, cùng
roster và dấu vết. Đóng từng sai lệch bằng phản chứng và hồi quy.
Mỗi pha dùng một slot primus-build, tối đa 3 CPU, 8 GiB RAM, 2 GiB
đĩa thêm, giữ 5 GiB và 100.000 inode. Chỉ thu hồi scratch riêng
đã kiểm kê, giữ log, hash và wheel. CI và phát hành tạm dừng.

### AUD-78 · Đối chiếu lệnh V4 và biên nhận

**PASS_LOCAL_SCOPED.** Nền 3e8a186 có 140 thất bại trong 152 ca mới.
Đây là các biến thể theo route và backend. Một lệnh 10 hợp đồng,
giá 100 lên 101, hệ số 0,1 và vốn 1.000 cho NAV 1.001. Tái dùng
lệnh với hệ số 1 cho 1.010, kể cả đường tính điểm Python và Rust.
Sau sửa, cùng đầu vào sai bị từ chối. Đối chứng OKX và Binance
đúng giữ NAV lần lượt 1.001 và 1.000,01.

* [146 ca](../tests/q12116/test_venue_command_custody.py) kiểm lệnh
  direct, prepared và callback, lịch mở, lưới, tài khoản, sửa lệnh,
  biên nhận, cold tape và cột mark_px. Đổi payload nguồn sau khớp
  từng làm mất dữ kiện trong fill. Hai bản ghi adapter nay được
  sao chép riêng. Cột mark độc lập không được bỏ qua khi chuẩn bị.
* [6 ca](../tests/q12116/test_venue_compiled_score.py) kiểm lưới
  thực thi và chữ ký tape khi cùng lượng nhưng khác thời điểm quyết
  định. [Hợp đồng](../docs/ohlcv_execution.md#reusing-a-modeled-venue-command)
  giữ dữ kiện adapter khi hạ lệnh. Tạo lại lệnh từ yêu cầu có kiểu
  nếu mapping cũ thiếu digest. Digest không xác nhận sàn đã nhận lệnh.
* [Biên nhận](../.maturin/backtest-execution-audit-r31/aud-78/review.json)
  ghi 2.138/2.138 trên 36 module với ELF AUD-74, gồm 1.986 hồi quy.
  Giữ log lỗi fixture funding ban đầu và hai lỗi trong suite1 do
  test tách hàm ra khỏi module, thiếu RequestBoundOrders. Test đã
  chuyển sang gọi adapter thực, thay hai điểm replay và đọc kết quả.
  12/12 ca module này đạt trước khi chạy lại toàn bộ suite2.
  127 cảnh báo từ các đường chạy đã ngừng khuyến nghị.
  [Cleanup](../.maturin/backtest-execution-audit-r31/aud-78/cleanup.json)
  tăng 55.672.832 byte trống, giữ 70 tệp.

OMA giữ kiểm định mapping. Q121 giữ thực thi, RI giữ đối chiếu
lịch sử. Chỉ chấp nhận profile đã khai báo. Không thêm khả năng
post-only, working IM hoặc stream mark vào candle. Không thay đổi
Rust hay công thức ledger. Khi quay lui dùng đúng cặp vòng 30 với
tape gốc tương thích, tránh tái dùng lệnh venue khác ngữ cảnh.

### AUD-79 · Đối chiếu hai bản cài vòng 31

**PASS_LOCAL_SCOPED** trên 04c6dbfbc12223e5ea16abb49fc5d2bc343f677a,
tree 20f8c112e764fcc111c0e7833c0c3d0b9cb70888.
[Biên nhận](../.maturin/backtest-execution-audit-r31/aud-79/review.json)
và [tệp cài, API thực gọi](../.maturin/backtest-execution-audit-r31/aud-79/receipts/installed-records.json)
ghi hai lượt offline độc lập đạt 2.138/2.138 mỗi lượt, cùng 152 ca
mới, 1.986 hồi quy và 127 cảnh báo legacy. Danh sách ca và dấu vết
gọi khớp nhau. Quan sát 24 method công khai của QuantBTEndpoint
trong 51 method khai báo. Lượt này không nghiệm thu toàn bộ tổ hợp.

Core 1.4.0 trực tiếp và dựng lại từ sdist có SHA-256
`7acedb79b910651c4624fc4bc00a2bf40e196bbcafee0207e8526a54a29f0b1c`.
899 tệp package khớp source. Đã kiểm RECORD cho 903 tệp core và
5 tệp native mỗi vai trò. Tái dùng native 0.4.6 AUD-74 sau kiểm
hash Rust và ELF `db93d59459fe57a79fbfc3420961e720a771053e5c14aaf278927c2eb5d34f27`.
[Cleanup](../.maturin/backtest-execution-audit-r31/aud-79/cleanup.json)
tăng 423.903.232 byte trống, giữ 40 tệp. Khi chạy lại cần cài mới.
Giữ phạm vi và cách quay lui AUD-78. Không xác nhận parity paper/live.
CI và phát hành vẫn tạm dừng.

### AUD-80–81 · Vòng 32 sau khi lệnh đã được nhận

Bobby duyệt từ 187d784, tree 01ad723c372d9d32e6fdd280e1818c393feb1360.
[Đối chiếu refs và dirty](../.maturin/backtest-execution-audit-r32/aud-80/receipts/overlap.txt).
Q121 95d4679, RI 3000958, OMA 26aaa56 và NEXT d05872d đã có trong nền.
RI và OMA kiểm trên ref. MAC bcf5a33 chỉ còn tài liệu sau base
c4e5169. Giữ nguyên tài liệu và dữ liệu riêng của Q121.

| Yêu cầu | Route và symbol | Owner và thứ tự | Exit |
| --- | --- | --- | --- |
| Giữ quyền sửa sau partial | adapter và VenueExecutionCheck V4 | OMA kiểm lệnh, Q121 giữ matcher | Đối chiếu quantity total và leaves, AMEND, CANCEL, REPLACE, thay đổi tick, lot, minimum |
| Kế toán theo thứ tự hiệu lực | native_currency_v1, OrderExecutionDefinition, NativeFinancialStreamSessionV2 | Q121 ghi sổ, OMA kiểm reserve, RI kiểm receipt | Oracle riêng cho phí, funding, vị thế, reduce-only, IM và cold restore |
| Kiểm bản cài | AUD-81 | Sau AUD-80 | Trùng test ID, RECORD, ELF, import và trace hai vai trò |

Dùng input tổng hợp và chạy phản chứng trước sửa. Giữ chính sách
cancel_all của definition và đơn vị lượng bất biến theo contract.
Mỗi pha tối đa 2 GiB đĩa tăng thêm, giữ 5 GiB và 100.000 inode,
một slot primus-build 3 CPU, 8 GiB RAM. Chỉ dọn scratch đã kiểm kê.
Quay lui bằng artifact AUD-79 và tape tương thích. Không đổi mặc
định, mở venue live, CI hay phát hành.

### AUD-80 · Sửa lệnh và khôi phục tại ranh giới hiệu lực

**PASS_LOCAL_SCOPED.** [Source](../.maturin/backtest-execution-audit-r32/aud-80/review.json)
đạt 2.980/2.980 trên 49 module, gồm 504 ca mới và 2.476 hồi quy
với toàn bộ 2.138 ID vòng 31. Trên nền 187d784, 156/504 ca mới
thất bại, gồm 155 ca không từ chối và một ca score REPLACE Python
báo lỗi muộn ở kiểm lot sau khớp. Đây là số ca theo biến thể.

* **OMA và Q121.** [Probe](../.maturin/backtest-execution-audit-r32/aud-80/receipts/probe.log)
  ghi Python và Rust khớp 4 @99,95 trên tick 0,1 và lot 1 khi yêu
  cầu 4,7. [128 ca](../tests/q12116/test_venue_revision_grid.py),
  [80 ca clock](../tests/q12116/test_revision_window.py) và
  [16 ca score](../tests/q12116/test_venue_revision_score.py)
  kiểm lưới gốc qua AMEND, REPLACE, alias, ID tự sinh, thứ tự tape,
  callback, prepared và cold tape. Kiểm hiệu lực tại Open dù không
  có policy override. Hết quyền sửa vẫn giữ đường hủy.
* **OMA và RI.** [50 ca](../tests/q12116/test_venue_amend_custody.py)
  ràng buộc nội dung yêu cầu với payload. Tổng cũ 4, đề nghị 8,
  khớp 3, từ chối tăng thì không thể giữ 5. Kiểm cutoff trước và
  sau receipt, fill cũ đua với sửa lệnh và quyền của revision mới.
  [OKX amend](https://www.okx.com/docs-v5/en/#order-book-trading-trade-post-amend-order)
  và [Binance USDⓈ-M](https://developers.binance.com/docs/derivatives/usds-margined-futures/trade/rest-api/Modify-Order)
  là tham chiếu. Revision nội bộ thuộc contract mô phỏng.
* **Q121.** [230 ca](../tests/q12116/test_revision_ledger_boundaries.py)
  đạt cả trước và sau sửa. Hai partial trước t12, sửa tổng 5 về 3,
  lên 7 hoặc hủy. Funding t11/12/13 trên lượng tại fixing t10,
  đối chiếu từng cutoff, reserve phí, IM, cash, NAV và reduce-only.
  Khi definition đổi sau amend, cancel_all hoàn đúng phần dư trước
  khi áp dụng bước giá và minimum mới. Lần đầu 180 ca lỗi oracle.
  Giữ [log](../.maturin/backtest-execution-audit-r32/aud-80/receipts/baselineLedger.log)
  và [probe](../.maturin/backtest-execution-audit-r32/aud-80/receipts/cold.log).
  Phí giữ theo cận giá hợp lệ, buy 100, sell 10.000, phí ghi theo
  fill 100. Số thứ tự đếm cả dispatch feedback. So đầy đủ ordinal
  giữa stream liên tục và cold restore, so clock, lệnh, report và
  tiền giữa batch và stream. Không sửa Rust hay ledger.

[Giới hạn](../docs/venue_execution_profiles.md#editing-a-working-order).
V4 giữ lưới cố định. Lệnh cũ thiếu thời hạn cần hạ lại từ typed
input. Thay quy tắc nội phiên dùng native definition cancel_all.
Không tự quy đổi đơn vị lot, không chứng nhận queue hoặc live.
[Cleanup](../.maturin/backtest-execution-audit-r32/aud-80/cleanup.json)
giữ 76 tệp, tăng 55.701.504 byte trống. AUD-81 kiểm đúng commit này.

### AUD-81 · Hai bản cài vòng 32

**PASS_LOCAL_SCOPED.** Commit e0065afc2d2d6c3857cb1bbc5acf86a4ca9e0836,
tree 10a78f26d1005d59dbd32dfb3ff78cc41c5d1982.
[Biên nhận](../.maturin/backtest-execution-audit-r32/aud-81/review.json)
và [đối chiếu RECORD](../.maturin/backtest-execution-audit-r32/aud-81/receipts/installed-records.json)
ghi 2.980/2.980 mỗi vai trò, 504 ca mới và 2.476 hồi quy. Mỗi lượt
có 127 cảnh báo legacy. Đã đối chiếu import từ hai thư mục cài mới,
899 tệp package với source, 903 tệp core và 5 tệp native với RECORD.
Cùng ID và trace, đã gọi 24 trong 51 method public của QuantBTEndpoint.
Wheel trực tiếp và wheel dựng lại từ sdist có cùng SHA-256
`803029ec92bbc1fad34615b211f784cd6cdd28b239a37b5c11f9c1c98b35d3c4`.
Đã kiểm nguồn Rust và tái dùng ELF AUD-74
`db93d59459fe57a79fbfc3420961e720a771053e5c14aaf278927c2eb5d34f27`.

[Cleanup](../.maturin/backtest-execution-audit-r32/aud-81/cleanup.json)
giữ 40 tệp, tăng 423.976.960 byte trống. Cần cài mới khi chạy lại.
[Diff runtime](../.maturin/backtest-execution-audit-r32/history/runtime.diff).
Giữ phạm vi AUD-80. Không còn lỗi tái hiện chưa xử lý trong ma trận.
OMA và Q121 còn ranh giới lệnh GTC chờ khi đổi định nghĩa mà chưa có
yêu cầu sửa, các lệnh con và quyền ưu tiên hàng đợi. Dùng profile native
đã mô tả cho đổi quy tắc. RI giữ phạm vi bằng chứng receipt, chưa xác
nhận parity paper/live. Đề xuất vòng 33 kiểm stop-limit đã kích hoạt,
bracket/OCO và trailing sau khi đổi quy tắc book, nhất là hủy/sửa đang
chờ và khôi phục khi mới khớp một phần. Chờ duyệt riêng.

### AUD-82–83 · Vòng 33 · Bảo vệ sau khi book thay đổi

Đã duyệt local từ AUD-81 `bd4a435`. Mục tiêu là giữ đúng quyền thoát,
số dư và trạng thái khi mới khớp một phần, nhận phản hồi muộn hoặc mất
thanh khoản. Đối chứng trước sửa dùng source lưu từ Git và ELF AUD-74.

| Route và chủ sở hữu | Điểm kiểm | Oracle và điều kiện đạt |
|---|---|---|
| OMA, RI · observed_amend_effect, read_protection_pair_v1 | Hiệu lực, revision, receipt, TP/SL | Giữ leaves sau sửa thất bại, chỉ kết thúc theo hiệu lực thật, chặn báo cáo mâu thuẫn |
| Q121, OMA · event_driven orders và checkpoint | Stop-limit, bracket, OCO, trailing, definition và reset depth | Chỉ dùng thanh khoản có quyền, bảo toàn partial, fee, reserve, cash khi khởi động lại |
| Q121 · liquidation và quản lý lệnh | Hủy/sửa cạnh tranh với thanh lý | Quyền đóng xác định tại cursor, không đóng hai lần |

AUD-82 ghi JUnit trước/sau, kiểm hồi quy và cleanup. AUD-83 kiểm lại
trên wheel trực tiếp và wheel từ sdist, cùng ELF, so roster, import và
hash với source. Mỗi bước 2 GiB tăng thêm, giữ 5 GiB và 100.000 inode,
một primus-build, chỉ dọn scratch riêng sau xác minh. Nếu sai quay lại
bộ artifact AUD-81. Không thay policy venue hay chạy CI.

AUD-82 bổ sung build Rust offline do 16 ca hủy hoặc sửa sau mandate dừng phiên. Nâng trần tăng thêm lên 8 GiB trước build, giữ mức dự phòng và chỉ dọn scratch gồm cả target riêng. Giữ wheel native mới, hash source Rust và log test, Clippy. AUD-83 dùng cùng ELF mới cho cả hai vai trò.

#### AUD-82 · Kết quả source

[Đối chiếu](../.maturin/backtest-execution-audit-r33/aud-82/review.json)
giữ 2.980 ca AUD-80, mở rộng hồi quy lên 3.648 ca và thêm 204 ca
trong 64 module. Trước sửa trượt 44 ca mới. Sau sửa 3.852/3.852 đạt.
Ruff đạt. Rust engine và execution đạt 1.254 ca và 12 control chạy
riêng, Clippy đạt. Một ca yêu cầu native công khai 0.4.5 được pytest
bỏ qua trên 0.4.6, [chạy riêng đạt](../.maturin/backtest-execution-audit-r33/aud-82/receipts/rollback-source.log).

- [OMA và RI](../tests/q12116/test_protection_revision_cutoff.py) có 24
  ca sửa thất bại với leaves dương, kể cả báo cáo đảo thứ tự. Giữ
  trạng thái đang chờ và cho nhận fill tiếp. Bốn ca thay đổi số lượng
  sau terminal phải bị từ chối. Giữ nguyên effect gốc và cutoff.
- [Q121 và OMA](../tests/q12116/test_protection_maintenance_race.py)
  có 16 ca dừng phiên ở +1 ns. Lần sửa đầu vẫn làm mất IOC ở tám ca
  có depth. Bốn ca khác cần phân biệt xác nhận cancel muộn theo ID với
  hủy do maintenance. Giữ cả hai receipt và chỉ giải phóng một lần.
  Native33b đạt 48/48 ở −1, 0, +1 ns và cả hai feedback, cold trước
  seal và trước receipt. Với 4 lot tại 66, còn 6 lot, cash 160 sau phí.
  Thiếu depth giữ 10 lot và cash 298. Chỉ bỏ qua quyền sửa/hủy trên
  GTC limit đã terminal khi kiểm lại IOC trong profile này.
- [Q121](../tests/q12116/test_protection_book_recovery.py) đạt 128/128
  trên hai nền. Kiểm stop-limit tái lập sau partial và đổi bước giá,
  TP sau stop, reset thiếu mức giá hoặc có hàng đợi, trailing hai phía
  và funding. Không suy rộng thứ tự thực của venue từ snapshot.

[Cleanup](../.maturin/backtest-execution-audit-r33/aud-82/cleanup.json)
tăng 738.660.352 byte trống, giữ 394 tệp. Lần so manifest Rust cũ
dừng trước khi xóa, đã đối chiếu đúng hai file đổi và xác minh manifest
mới. Cài mới khi chạy lại. Dùng native33b cho AUD-83. Chưa xác nhận
pending submit, sửa terminal có bút toán correction hay parity live.

#### AUD-83 · Installed vòng 33 · PASS_LOCAL_SCOPED

Ứng viên `c51cbe809da4feafa76dc974fbf25931ec569450`,
tree `ede9c959cdf67d4c3d059f38d96ea1154a183bc9`. [Hai bản cài](../.maturin/backtest-execution-audit-r33/aud-83/review.json)
đạt cùng 3.852 ID mỗi bản, gồm 204 mới và 3.648 hồi quy. 127 cảnh báo
retired mỗi lượt. [Control direct](../.maturin/backtest-execution-audit-r33/aud-83/receipts/rollback-direct.log)
và [control rebuilt](../.maturin/backtest-execution-audit-r33/aud-83/receipts/rollback-rebuilt.log)
đạt riêng trên native 0.4.5 cho từ chối delayed pool trước khi tạo owner.
Control này chỉ kiểm tương thích tại cổng vào.

- Core wheel trực tiếp và dựng từ sdist có SHA-256
  `262adcf6459ddacba68139247db7369b34ac0499400237cf09aa486934916400`.
- Native AUD-82 native33b dùng ELF
  `194211ec2772be673758c95daf75d1ab27806c20b819ac9f4169c7f2f987aa26`.
- [Kiểm RECORD và trace](../.maturin/backtest-execution-audit-r33/aud-83/receipts/installed-records.json)
  có 899 tệp package khớp source, 903 mục core và 5 mục native có hash.
  Hai vai trò có cùng trace, gọi 24 trong 51 method public khai báo.
- [Cleanup](../.maturin/backtest-execution-audit-r33/aud-83/cleanup.json)
  tăng 435.933.184 byte trống, giữ 44 tệp. Cài mới khi chạy lại.
  [Diff runtime](../.maturin/backtest-execution-audit-r33/history/runtime.diff).

Không còn lỗi đã tái hiện chưa xử lý trong ma trận. Giữ giới hạn AUD-82.
Đề xuất vòng 34 cho Q121 và OMA kiểm lệnh PLACE còn đang truyền khi
maintenance bắt đầu, lần kiểm tiếp sau partial và tác động đến vốn của
nhiều owner. RI đối chiếu thứ tự receipt qua restore. Chờ phê duyệt.

### AUD-84–85 · Vòng 34 · PLACE và thanh lý nhiều lần

Duyệt local từ `9efb2ec`, ELF AUD-82. Kiểm trước sửa trên source Git.
Phân biệt lệnh đang truyền trên native event với BAR1M active vốn yêu
cầu submit latency bằng 0. Giữ nguyên profile, clock và quyền hiện có.

| Owner và route | Bất biến | Bằng chứng cần giữ |
|---|---|---|
| Q121 · event_driven, maintenance_place | PLACE đang truyền, từ chối tại arrival, quyền IOC, không dùng hai lần depth | Lệnh, fill, phí, reserve và vị thế qua checkpoint |
| OMA · prepare_bar1m_close, Bar1MCloseStreamV1 | Mỗi mandate dùng lượng thực còn lại, mark/FX và quote của cursor, giữ đúng biên publication | Hai feedback, partial và kiểm lại sau thay đổi giá, cold restore |
| Q121 và RI · shared account | Quyền alpha đi cùng lệnh và từng posting, tổng ledger trùng tài khoản | Biến đổi owner, vốn và cutoff, đối chiếu sau reconnect |

AUD-84 cần ca mới, sửa sai lệch tái hiện, chạy hồi quy, kiểm Rust khi
đổi native, chốt source và cleanup. AUD-85 kiểm hai wheel với cùng ELF,
JUnit, RECORD, import thật và control 0.4.5 riêng. Tối đa 8 rồi 2 GiB
tăng thêm, giữ 5 GiB và 100.000 inode, một primus-build. Chỉ dọn scratch
riêng sau xác minh, giữ artifact và mọi lượt lỗi. Rollback AUD-83.

#### AUD-84 · PASS_LOCAL_SCOPED · Source và native

[Đối chiếu trước/sau](../.maturin/backtest-execution-audit-r34/aud-84/review.json)
từ `9efb2ec`, tree `66c5674b0d020e3f96fb33f51d794ca36f41d107`,
giữ 3.852 ID AUD-83. Trượt 102 trong 214 ca mới trên ELF trước.
Sau sửa 4.272/4.272 đạt gồm 4.058 hồi quy. Danh sách gồm 76 module.
Giữ log baselineFront với lỗi fixture ban đầu. Số trước sửa lấy từ
baselineAll và baselineExclusion sau khi sửa fixture checkpoint.
[Control 0.4.5](../.maturin/backtest-execution-audit-r34/aud-84/receipts/rollback-source.log)
đạt riêng. Ruff, Clippy đạt. Rust engine và execution đạt 1.254 ca
và 12 control chạy riêng trên cùng source native34.

- [Q121 · PLACE và IOC](../tests/q12116/test_inflight_maintenance_authority.py)
  trượt 42/76. 30 ca thiếu fill, 12 ca không ghi được checkpoint sau
  từ chối do thiếu nhãn rủi ro pool. Bổ sung hữu hạn các nhãn từ
  pool_admission. Lệnh thường đang truyền chưa có fill hoặc reserve
  không chặn mandate ở t9 và IOC đến t11. Với depth một lot tại 50,
  còn long 3, realized −50 và cash 126 sau phí và funding. Lệnh đã
  được nhận có quyền theo trạng thái thật. [Tám ca cạnh tranh](../tests/q12116/test_inflight_mandate_exclusion.py)
  giữ khóa IOC trước, cả gross và pool, qua restore.
- [OMA · BAR1M](../tests/q12116/test_bar1m_later_placement.py)
  trượt 36/60. Một PLACE sau cursor có ID trước khi seal, chưa có
  quyền phong tỏa vốn. Để admission xử lý ở đúng cursor thay vì dừng
  phiên khi thanh lý trước đó. Sau bán 4 tại 66 còn 6 lot, cash 160.
  Retry bán 2 tại 67 còn 4 lot và cash 92. Mark hồi lên 80 thì bỏ
  retry. Hai feedback và cold trước seal hoặc trước receipt đều đạt.
- [Q121 và RI · shared](../tests/q12116/test_inflight_shared_capital.py)
  trượt 24/40. So với cùng book không có lệnh cạnh tranh, giữ đúng
  fill và phân bổ từng alpha, cash, reserve, bill và quyền xem qua
  checkpoint tại t25. [30 ca FX](../tests/q12116/test_repeated_mandate_fx_frontier.py)
  đạt cả hai nền với 2 ví, 5 tỷ giá và 3 mức depth.

[Cleanup](../.maturin/backtest-execution-audit-r34/aud-84/cleanup.json)
tăng 703.627.264 byte trống, giữ 371 tệp. Cài lại khi chạy tiếp.
Chỉ dùng đúng native34 cho AUD-85. OMA giữ zero submit latency trên
BAR1M active. Q121 giữ kiểm lại rủi ro khi lệnh đến và giới hạn đối
với lệnh thực đang mở. RI không xác nhận mô phỏng ngang venue. Checkpoint
có nhãn mới cần runtime hỗ trợ, không bảo đảm đọc ngược trên runtime cũ.

#### AUD-85 · PASS_LOCAL_SCOPED · Installed vòng 34

[Biên nhận](../.maturin/backtest-execution-audit-r34/aud-85/review.json)
trên `5b21a670ba43c49cfa64997c618ec2b0b08bb1ff`,
tree `3347a4120c1575836d1bd2b24342161535377122`. Hai vai trò chạy
cùng 4.272 ID, gồm 214 mới và 4.058 hồi quy. 127 cảnh báo retired
mỗi lượt. Control từ chối delayed pool trên native công khai 0.4.5
đạt riêng trên [direct](../.maturin/backtest-execution-audit-r34/aud-85/receipts/rollback-direct.log)
và [rebuilt](../.maturin/backtest-execution-audit-r34/aud-85/receipts/rollback-rebuilt.log).
Control chỉ xác nhận cổng capability.

Wheel trực tiếp và từ sdist có cùng SHA-256
`5be491009a5eed904e112172106e1bc861b40026efe47f981f5d04599bb7fe41`.
Native34 có ELF `4ac444bba07584876ca785dcebf062768d9e84d63560ca73a6f7eba54888361c`.
[RECORD và trace](../.maturin/backtest-execution-audit-r34/aud-85/receipts/installed-records.json)
đối chiếu 903 mục core và 5 mục native có hash, 899 tệp package với
source, cùng trace trên hai bản cài, 24 trong 51 method được gọi.
[Cleanup](../.maturin/backtest-execution-audit-r34/aud-85/cleanup.json)
tăng 435.982.336 byte trống, giữ 44 tệp. Cài lại nếu chạy tiếp.
[Diff runtime](../.maturin/backtest-execution-audit-r34/history/runtime.diff).

Không còn lỗi tái hiện chưa xử lý trong ma trận. Giữ giới hạn AUD-84.
Đề xuất vòng 35 kiểm thay đổi vị thế thực giữa dispatch và arrival của
IOC khi một lệnh giảm thủ công khớp trước, nhất là đảo chiều, hết quyền
reduce-only và trùng depth. Q121 giữ quyền khớp và risk, OMA giữ
lifecycle, RI kiểm báo cáo qua restore. Chờ duyệt riêng.

### AUD-86–87 · Vòng 35 · Quyền giảm khi vị thế thay đổi

Duyệt local từ `e7bb6f6`. Dùng source Git, ELF AUD-84 và fixture
tổng hợp, không thay dữ liệu, default hoặc quyền venue. Giữ hợp đồng
[delayed IOC](../docs/upgrades/q121-16/NATIVE_MAINTENANCE_LATENCY_ADMISSION.md)
kiểm lại mandate khi đến và [kiểm execution](../docs/execution_validation.md).

| Owner và route | Rủi ro | Oracle và exit |
|---|---|---|
| Q121 · event_driven orders, maintenance_place và admission | Thoát thủ công giữa dispatch và arrival, lệnh cũ sau khi flat hoặc đảo phía | Chỉ khớp theo vị thế và quyền thực, từ chối mandate đã đổi, đối chiếu cash, fee và realized |
| OMA · matching IOC, FOK, GTC và reduce-only | Dùng chung depth hoặc đóng vượt quyền | Kiểm lượng còn lại tại từng fill, reserve và thứ tự, không chi hai lần |
| RI và Q121 · NativeFinancialStreamSessionV2 | Mất hoặc ghi trùng báo cáo qua reconnect | So audit, số dư và cutoff trước/sau receipt với phiên liên tục |

AUD-86 khóa ca mới trước sửa, sửa sai lệch tái hiện, kiểm lại và hồi quy.
AUD-87 xác minh wheel trực tiếp và từ sdist trên cùng ELF, test riêng
với native 0.4.5. Giữ 5 GiB và 100.000 inode, trần tăng thêm 8/2 GiB,
một primus-build. Chỉ thu hồi scratch đã kiểm từng bước. Giữ artifact,
JUnit, log lỗi và cleanup. Rollback AUD-85. Dừng CI và phát hành.

#### AUD-86 · PASS_LOCAL_SCOPED · Quyền giảm và thời điểm có hiệu lực

Nền `e7bb6f65c37897729d61af7c4d66e2a75fc6f167`, tree
`296a005b5047a4fd7b6c7fb09ba64324db903564`. Q121 kiểm lại quyền IOC
khi số lot còn lại, phía vị thế hoặc sức chịu lỗ thay đổi. Từ long 4 @100,
mark 60, fixing 4 lot, funding −40, bán thủ công 2 @60. Tại t11 tài khoản
riêng còn equity 16 so với MM 60, khớp thêm 1 @50, cash 45. Pool cộng
96 + 10/3 và MM 30 của thành viên thứ hai, đủ margin, từ chối IOC cũ,
cash của thành viên đầu là 96. Bán 3 để lại 1 lot khiến quyền 2 lot
không còn hợp lệ ở cả hai profile. Bán 5 có thể đảo phía trên pool.
Kiểm lại theo lượng thực khớp, kể cả FOK không khớp, IOC khớp thiếu.

- [128 ca manual và ACK](../tests/q12116/test_manual_exit_before_maintenance.py).
  Trong 40 ca ACK có thời điểm riêng, IOC đến t11, thoát t12, ACK có
  hiệu lực t13, client nhận lần lượt t15 và t16. Không dùng trạng thái
  đã gửi về client để quyết định vị thế thực. Đối chiếu số dư, fee,
  PnL đã thực hiện, vị thế, thời điểm và audit trước/sau cold restore.
- [108 ca depth](../tests/q12116/test_reduce_only_depth_reversal.py).
  OMA đối chiếu hai phía, GTC, IOC, FOK đúng và vượt quyền, bảy lot
  trên ba mức, lệnh sau quét phần còn lại. Tính lại giá từng fill,
  phí mỗi mức, realized +2, tồn kho ngược 3 lot, NAV và reserve.
- RI giữ [lần đầu lệch 88/196](../.maturin/backtest-execution-audit-r35/aud-86/receipts/baselineDraft.log).
  [So tĩnh với feedback](../.maturin/backtest-execution-audit-r35/aud-86/receipts/diff-native34.log)
  khác nhãn sự kiện nội bộ. [Hai stream](../.maturin/backtest-execution-audit-r35/aud-86/receipts/warm-native34.log)
  trùng nguyên bản. Theo [hợp đồng feedback](../docs/upgrades/q121-16/RECORDED_FEEDBACK_CUSTODY_SOURCE_REPORT.md#L78),
  chỉ ánh xạ song ánh ID sinh trong miền nội bộ ở causation và correlation
  giữa hai cách chạy. Giữ nguyên ID ngoài và kiểm toàn bộ raw operations
  giữa stream chạy liền và cold restore. Không sửa runtime.

[Biên nhận](../.maturin/backtest-execution-audit-r35/aud-86/review.json)
ghi 236/236 trên baseline sau hiệu chỉnh phép so, 4.537/4.537 source
trên 81 module, gồm 4.301 hồi quy. Giữ 127 cảnh báo trên roster,
control native 0.4.5 chạy riêng đạt 1/1. Ruff đạt. Kế thừa 1.266 ca
Rust AUD-84 sau xác nhận hash và ELF. [Cleanup](../.maturin/backtest-execution-audit-r35/aud-86/cleanup.json)
tăng 67.584.000 byte trống. Chuyển AUD-87 kiểm đúng hai artifact AUD-85.
Phạm vi chỉ bao gồm profile mô phỏng đã nêu. Hedge gross có latency
submit dương bị chặn ở ingress trong [probe](../.maturin/backtest-execution-audit-r35/aud-86/receipts/same-native34.log).
Q121/OMA cần hợp đồng quyền theo side và kiểm cả hai chân qua ACK
trước khi mở profile này. Không suy ra thứ tự queue hay parity venue.

#### AUD-87 · PASS_LOCAL_SCOPED · Bàn giao vòng 35

Ứng viên `ca80243471d0b33462eac8c818ed4d89773b93b8`, tree
`794e47c439afcbf8c89a461e4244071867dbc29c`. Đã kiểm diff với
`5b21a67` và danh sách sdist. Hai module test mới và hai tài liệu nằm
ngoài gói. Cài mới offline từ hai wheel AUD-85 đã ghim, một trực tiếp
và một dựng từ sdist. Native AUD-84 giữ nguyên. Wheel SHA-256
`5be491009a5eed904e112172106e1bc861b40026efe47f981f5d04599bb7fe41`,
ELF `4ac444bba07584876ca785dcebf062768d9e84d63560ca73a6f7eba54888361c`.

- [Hai vai trò installed](../.maturin/backtest-execution-audit-r35/aud-87/review.json)
  đều đạt 4.537/4.537, trùng ID với source. Control 0.4.5 đạt riêng từng
  vai trò. Giữ log cảnh báo và JUnit. [RECORD và trace](../.maturin/backtest-execution-audit-r35/aud-87/receipts/installed-records.json)
  trùng 903 mục core và 5 mục native mỗi vai trò, 899 tệp package khớp
  source. Ghi nhận 24/51 method public có lời gọi ở roster này.
- [Cleanup](../.maturin/backtest-execution-audit-r35/aud-87/cleanup.json)
  tăng 121.712.640 byte trống, giữ artifact và biên nhận. Cần cài lại
  khi chạy lại. Rollback bằng artifact AUD-85 và roster AUD-84.
- Giữ giới hạn AUD-86. Đề xuất vòng 36 kiểm thứ tự khi ACK có hiệu lực
  đúng tick khớp thủ công, cancel hoặc amend, đặc biệt lệnh FOK thiếu
  một lot và phần depth còn lại. Q121/OMA cần khóa microstep, quyền
  theo side, phí và kiểm hai thứ tự hợp lệ. RI kiểm cutoff sau restore.
  Chưa mở profile hedge delayed, CI hay phát hành.

### AUD-88–89 · Vòng 36 · Hiệu lực cùng tick và thanh lý hedge có độ trễ

Bobby duyệt từ AUD-87 trên `177bab8`. [Handoff song song](QUANTBT_PARALLEL_OMA_HANDOFF_V1_2_VI.md#5-giao-thức-phối-hợp-ba-nhánh)
giữ Q121 quản lý clock và maintenance, OMA quản lý khớp, RI đọc receipt.
Dùng fixture tổng hợp, [clock native](../docs/upgrades/q121-16/NATIVE_MAINTENANCE_LATENCY_ADMISSION.md)
và [checklist](../docs/execution_validation.md). Không thay default, ABI, endpoint, nguồn dữ liệu hay quyền live.

| Owner | Hợp đồng và ca mới | Exit |
|---|---|---|
| Q121 | Native linear gross, khai báo hedge theo side, latency submit và feedback, thay inventory hoặc hồi phục mark | Kiểm lại tại arrival, chỉ giảm đúng phía, giữ phía kia, cash và phí. Không mở rộng BAR1M hoặc cross theo suy diễn |
| OMA | ACK maintenance và fill thủ công cùng tick, cancel/amend lúc chạm, replace ở route có hỗ trợ, FOK đủ và thiếu một lot | So microstep, lượng thực, phần depth còn lại, reserve, PnL và NAV |
| RI | Cold restore quanh biên hiệu lực và client nhận báo cáo | Audit và receipt khớp phiên liên tục, không lộ sớm hoặc ghi hai lần |

AUD-88 ghim baseline, chạy test mới trước sửa, sửa trong phạm vi, kiểm
source, Rust và rollback. AUD-89 cài mới hai vai trò trên cùng ELF, so
RECORD, import, JUnit và trace. Giữ 5 GiB, 100.000 inode, tăng tối đa
8/2 GiB, một primus-build. Chỉ dọn scratch theo inventory. Giữ log lỗi,
artifact và biên nhận. Rollback AUD-87, không CI hoặc phát hành.

#### AUD-88 · PASS_LOCAL_SCOPED · Hiệu lực và quyền hedge

Nền `177bab8c91c4fb6e1dd320117a267b1bba55da0b`, tree
`3fc64d7f4beec1a01cfe85360109455007d1dce1`. [Kết quả source](../.maturin/backtest-execution-audit-r36/aud-88/review.json)
so đúng ID ca mới trên core và native vòng 35 với ứng viên. Trong
341 ca, 260 đã đạt từ đầu. [81 ca còn lại](../.maturin/backtest-execution-audit-r36/aud-88/receipts/baselineLatency.log)
gồm 78 ca trước đây bị ingress chặn và ba kiểm tra hợp đồng chưa có.

- Q121 mở submit latency cho IOC thanh lý Long hoặc Short trên một
  tài khoản linear gross, lệnh scheduled, risk V2 và báo cáo incremental.
  [Ingress](../rust/crates/quantbt-engine/src/account/carry/orders/risk/maintenance_ingress.rs)
  vẫn giữ kiểm tra binding theo phía, loại profile ngoài phạm vi.
  Dùng lại `maintenance_arrival_refusal`, book và ledger chung.
  [Core](../src/quantbt/core/financial_hedge.py) yêu cầu
  `financial_physical_hedge_maintenance_latency_v1` khi có mandate
  theo side và submit latency dương. [Reader](../rust/native_event/src/financial_transport.rs)
  kiểm riêng quyền này. [ELF cũ](../.maturin/backtest-execution-audit-r36/aud-88/receipts/old-module.log)
  bị từ chối trước khi tạo owner trên cả hai phía. Không đổi ABI,
  checkpoint mặc định hoặc profile BAR1M.
- [81 ca hedge](../tests/q12116/test_delayed_physical_maintenance.py).
  Long 10 @100 và Short 6 @110, cash sau phí 98, mark 60, NAV −2.
  Quyền t14 đến t16, client nhận t19. Bán Long 2 @65 còn cash 27.
  Mua đóng Short 2 @55 còn cash 207. Cả hai cho NAV 7 và MM 8,4.
  Đối chứng với quote hết hạn, depth thiếu, mark hồi phục và thay đổi
  Short trước arrival. Khi Short 6 giảm còn 3, quyền 4 lot cũ bị từ
  chối. Kiểm cả khi Long vẫn được phép giảm. Restore tại t13–16 và t18.
- OMA và RI kiểm [140 ca cùng tick](../tests/q12116/test_same_tick_mandate_edits.py)
  gồm cancel/amend, ACK thanh lý và khớp tay. Giữ [lần đầu lệch 44 ca](../.maturin/backtest-execution-audit-r36/aud-88/receipts/baselineTick.log).
  Quote ở bước 8 thay giá trước lượt khớp GTC hoặc đến sau lượt IOC.
  Tách đối chứng giá còn hiệu lực ở bước 3 và giá bị thay ở bước 8.
  [120 ca FOK](../tests/q12116/test_fok_priority_at_touch.py) kiểm phân
  bổ depth theo thứ tự nguồn, đảo thứ tự hàng, phí và phần còn lại.
  Khi râu chạm lệnh cũ, V4 xét REPLACE ở Open, V5 sau đường giá ở Close.
  Python và Rust khớp oracle đúng clock. Không sửa matcher cho các ca này.
- Giữ thử nghiệm ban đầu với handshake cũ, so nhầm handle giữa hai
  session và đổi policy khi nối mark. Bộ chốt tạo envelope mới, so
  posting, giữ policy và dùng mark đã commit cho recovery. Hướng dẫn
  [endpoint](../docs/endpoint.md#L2776). Các log thử được giữ riêng.

Đạt 5.334 ca source trên 97 module, 341 mới và 4.993 hồi quy, control
native 0.4.5 đạt riêng. Rust engine/execution đạt 1.254 + 12 ca riêng,
Clippy và Ruff đạt. Giữ 127 cảnh báo pytest và cảnh báo kế thừa lints
trong manifest native. [Cleanup](../.maturin/backtest-execution-audit-r36/aud-88/cleanup.json)
tăng 738.652.160 byte trống. Chuyển AUD-89. Q121/OMA giữ riêng latency
theo side trên shared pool và ACK do người dùng khai báo cho hedge.
Cần kiểm khóa pool, chồng quyền và thời điểm phản hồi trước khi mở.
Không suy ra parity venue hoặc mọi tổ hợp intrabar.

#### AUD-89 · PASS_LOCAL_SCOPED · Bàn giao vòng 36

[Biên nhận installed](../.maturin/backtest-execution-audit-r36/aud-89/review.json)
ghim `fc55728299a7d097eb6f72d876cf174aaaf01d3f`, tree
`752860af574c59cc4c31917f4e0bbcc2dd2543d9`. Hai vai trò cài mới
offline, mỗi vai trò đạt 5.334/5.334 ca, trùng ID source. Đối chứng
native 0.4.5 đạt riêng trên cả ba môi trường. Wheel trực tiếp và từ
sdist trùng SHA-256
`594ae15f878351b160a5a8538031739e06607d51029742aa5179a3aa0490cb97`,
ELF `e80dddfe99f8a550985dd078e51b975a95714fe9c1e4d39f99be72c9f3eefe4b`.
[RECORD và trace](../.maturin/backtest-execution-audit-r36/aud-89/receipts/installed-records.json)
xác nhận 903 mục core, 5 mục native, 899 tệp package trùng source,
24/51 method public có lời gọi. [Cleanup](../.maturin/backtest-execution-audit-r36/aud-89/cleanup.json)
tăng 435.912.704 byte trống, giữ manifest, wheel, sdist và log.
Cài lại trước khi chạy tiếp. Rollback về cặp AUD-87 chỉ cho các profile
cũ, gỡ cấu hình delayed hedge trước khi hạ bản.

Giữ giới hạn AUD-88. Đề xuất vòng 37 kiểm quyền thanh lý hedge trong
shared pool khi hai trader cùng bị thiếu margin. Q121 chốt khóa pool
đến khi quyền thứ nhất kết thúc, OMA đối chiếu depth và phí theo từng
ví, RI kiểm receipt và restore sau IOC đầu. Phải tái tính margin trước
IOC kế tiếp. Chưa mở vòng 37. CI và phát hành tiếp tục tạm dừng.

### AUD-90–91 · Vòng 37 · Hai trader hedge tranh quyền thanh lý

Bobby duyệt trên `368392c`. Tuân thủ [phối hợp](QUANTBT_PARALLEL_OMA_HANDOFF_V1_2_VI.md#5-giao-thức-phối-hợp-ba-nhánh),
[quyền IOC có độ trễ](../docs/upgrades/q121-16/NATIVE_MAINTENANCE_LATENCY_ADMISSION.md)
và [profile hiện hành](../docs/endpoint.md#L2811). Fixture tổng hợp trên
event_driven orders, linear CrossGross, hai trader có vị thế hai chiều,
một pool, một hoặc hai settlement. Dùng submit latency và receipt hiện
hành. Không mở BAR1M, stress, ACK khai báo hay parity sàn.

| Owner | Rủi ro và ràng buộc | Exit |
|---|---|---|
| Q121 | Hai check cùng giờ, xen lúc IOC đang chờ hoặc sau IOC | Thứ tự rõ theo microstep, từ chối hòa không xác định. Một IOC đang xử lý mỗi pool, đánh giá lại khi đến và trước lần sau |
| OMA | Dùng trùng depth, phí hoặc chuyển nhầm cash | Oracle theo lot và ví, khớp thiếu, không khớp, mark, FX và funding, dừng khi pool hồi phục |
| RI | Nhận kết quả muộn, nối phiên giữa hai IOC | So receipt, posting, vị thế mỗi phía và risk với bản chạy liền |

AUD-90 ghim ca mới trên bản gốc, sửa, hồi quy source, Rust và rollback.
AUD-91 so cài mới hai wheel trên cùng ELF, JUnit, RECORD và origin.
Giữ 5 GiB và 100.000 inode. Trần tăng thêm 8/2 GiB, một primus-build.
Chỉ dọn scratch đã kiểm kê, giữ artifact và log. Rollback AUD-89.
CI và phát hành tiếp tục dừng.

#### AUD-90 · Source và native · PASS_LOCAL_SCOPED

[Fixture](../tests/q12116/test_delayed_hedge_pool_race.py) và
[profile](../docs/endpoint.md#L2794) dùng lệnh đã lên lịch, hai tài khoản
linear có ID lệnh gắn với phía vị thế trên một instrument mỗi tài khoản.
Cả hai thuộc cùng CrossGross. Profile mới cần thêm
`financial_cross_pool_hedge_maintenance_latency_v1`. Hai yêu cầu cùng
giờ phải có microstep dương phân biệt. Lệnh đang chờ giữ quyền cho cả
pool đến terminal tại engine. Check cạnh tranh hết hiệu lực. Muốn thử
lại cần check mới, có thể trước khi client nhận receipt đầu tiên.

- Trên `368392c`, [426/427 ca không đạt](../.maturin/backtest-execution-audit-r37/aud-90/receipts/baselineReader.xml).
  Profile bị chặn từ đầu. Đối chứng Python chặn roster rỗng đã đạt.
  Khóa pool cũ chỉ nhận mandate NET. Bản thử đầu tiên còn nhận đăng ký
  rỗng của ví góp vốn. [Probe](../.maturin/backtest-execution-audit-r37/aud-90/receipts/scope-native37.log)
  và [hai ca lỗi](../.maturin/backtest-execution-audit-r37/aud-90/receipts/scopeCheck2.xml)
  được giữ. Đã chặn tại core và Rust, kiểm cả đường bỏ qua guard Python.
- 336 ca dùng Long/Short, đổi người ưu tiên, đảo thứ tự đầu vào, depth
  0–3 và bảy cutoff. IOC t22 đến t24, retry t25 đến t27, receipt t28
  và t31. NAV 10, MM 13,2. Giảm một lot tại mark 60 chỉ nhả MM 0,6
  với phí 1 nên phải chặn. [Lần thử đầu](../.maturin/backtest-execution-audit-r37/aud-90/receipts/risk-native37.xml)
  tính sai kỳ vọng này. Giữ đối chứng và thêm giá tốt hơn một tick.
  Khớp tốt hơn 5 đưa NAV lên 14, MM 12,6 nên dừng. Năm ca ví thiếu
  tiền giữ nguyên 30 và để trader khác khớp một lot tại 61.
- 80 ca hai settlement đối chiếu tỷ giá 1/2/3/6, funding −10 và +1
  theo ví khi bật, từ chối mandate nếu FX đã phục hồi pool. Dựng lại
  số dư, giá vốn, PnL, phí, vị thế và margin bằng số nguyên và Decimal.
  So báo cáo, posting và trạng thái với cold restore. Sáu ca còn lại
  kiểm hòa priority, thiếu capability và đăng ký rỗng.
- [Kết quả](../.maturin/backtest-execution-audit-r37/aud-90/review.json)
  5.761 ca đạt trên 98 module, gồm 427 mới và đủ 5.334 ca cũ. Rust
  1.254 cộng 12 đối chứng riêng, Clippy đạt. ELF `2f956ded0fcbffbf51437b0c451578e38c85e20e4c15c6b48630b1ac0883546c`.
  Native AUD-88 từ chối cả hai phía. Đối chứng native 0.4.5 đạt riêng.
  [Cleanup](../.maturin/backtest-execution-audit-r37/aud-90/cleanup.json)
  giữ 730 tệp, tăng 738.762.752 byte trống. Giới hạn như trên.

#### AUD-91 · PASS_LOCAL_SCOPED · Bàn giao vòng 37

- [Cài mới offline](../.maturin/backtest-execution-audit-r37/aud-91/review.json)
  tại `076c2fc8a9e997104d25bcbd677bd7f9a1af8c1f`, tree
  `975c55fd1a02eb88f82c943ba8e3c5f58dc6114b`, CPython 3.12.13.
  Core 1.4.0 trực tiếp và dựng lại từ sdist có cùng SHA-256
  `674f58d866ec7bc78dc5948ce4f3f5cf3aac6c930613ddcdcb9d9185c9c342e9`.
  Hai vai trò dùng đúng native 0.4.6 từ AUD-90.
- [Direct](../.maturin/backtest-execution-audit-r37/aud-91/receipts/direct.xml)
  và [rebuilt](../.maturin/backtest-execution-audit-r37/aud-91/receipts/rebuilt.xml)
  cùng 5.761 ID đạt, gồm 427 mới và 5.334 hồi quy. Ca cần native công
  khai 0.4.5 đạt riêng trên cả hai. Giữ 127 cảnh báo mỗi lượt trong log.
  [RECORD và trace](../.maturin/backtest-execution-audit-r37/aud-91/receipts/installed-records.json)
  xác nhận 903 mục core và 5 mục native, 899 tệp package trùng source.
  Registry có 51 method và 18 workload. Bộ kiểm trực tiếp gọi 24 method.
- [Cleanup](../.maturin/backtest-execution-audit-r37/aud-91/cleanup.json)
  tăng 435.970.048 byte trống. Giữ 44 tệp gồm wheel, sdist, log và hồ sơ.
  Muốn chạy lại cần cài mới. Rollback ghép đúng cặp AUD-89 cho phạm vi
  trước vòng 37. Không dùng cặp đó để đọc mandate mới.
- Giữ phạm vi AUD-90. Chưa kết luận về tổ hợp GTC thủ công của trader
  kia khớp ngay lúc IOC tới, BAR1M hay stress chung. CI và phát hành dừng.
  Đề xuất vòng 38 cho GTC tranh depth với IOC ở đúng mốc đến. Đổi thứ
  tự fill, amend, cancel theo clock khả dụng và khôi phục hai phía mốc
  này. Đối soát lại quyền, reserve, phí, shortfall từng bước. Chờ duyệt.

### AUD-92–93 · Vòng 38 · GTC và IOC cùng đến trong pool hedge

Bobby duyệt từ `77f25a4`. Áp dụng [hợp đồng vòng 37](../docs/endpoint.md#L2794),
[độ trễ](../docs/upgrades/q121-16/NATIVE_MAINTENANCE_LATENCY_ADMISSION.md)
và [phối hợp](QUANTBT_PARALLEL_OMA_HANDOFF_V1_2_VI.md#5-giao-thức-phối-hợp-ba-nhánh).
Chỉ dùng lịch lệnh synthetic, event_driven orders, CrossGross linear hai
trader, IOC maintenance theo phía và GTC reduce-only cùng mã.

| Owner | Ca mới và oracle | Exit |
|---|---|---|
| Q121 | GTC chờ, amend/cancel trước, đúng và sau arrival, khớp từng phần | Quyền giảm theo phía, xét lại breach và giá, không sử dụng lệnh tương lai |
| OMA | Hai trader tranh depth, hoán đổi phía và owner, phí và reserve | Tổng khớp không vượt quote, tiền từng ví và NAV/MM khớp sổ độc lập |
| RI | Ngắt phiên trước và sau hiệu lực, feedback muộn | Receipt và posting trùng bản chạy liền |

AUD-92 chạy bản gốc, kiểm ca mới và hồi quy chịu ảnh hưởng, Rust nếu đổi.
AUD-93 xác nhận cả wheel trực tiếp và wheel từ sdist với đúng ELF. Kế thừa
artifact và bằng chứng khi đầu vào tương ứng trùng hash. Giữ rollback
AUD-91. Trần tăng thêm 8 và 2 GiB, một primus-build, dự phòng 5 GiB và
100.000 inode. Chỉ dọn scratch đã kiểm, giữ artifact, log và biên nhận.
Không thay profile BAR1M hay ACK, không CI, push hoặc phát hành.

#### AUD-92 · Source và native · PASS_LOCAL_SCOPED

- [Ca mới](../tests/q12116/test_hedge_pool_manual_frontier.py) trên
  [baseline](../.maturin/backtest-execution-audit-r38/aud-92/receipts/baselineFinal.xml)
  `77f25a4` và ELF AUD-90 có 136/473 ca không đạt, 85 phía Long và 51
  phía Short. Giữ log thử đầu với ID 81 bị bộ đọc fixture lọc. Lượt
  chốt dùng 401/481, khai báo risk report theo mark đã ghi nhận cho cả
  hai nguồn thanh khoản. Chỉ so các ID giống hệt trong lượt chốt.
- Q121 kiểm lại mandate tại lượt khớp của IOC sau các posting có ưu tiên
  cao hơn, trên quote và depth. [Đối chứng Short](../.maturin/backtest-execution-audit-r38/aud-92/receipts/edges-native37b.log)
  tại t24, BUY 1 lot ở 56 với mark 60 và phí 1. GTC đưa NAV 10 lên 13
  và MM 13,2 xuống 12,6. Bản gốc mua thêm 1 lot, NAV 16. Bản sửa dừng
  tại 13, báo `MAINTENANCE_MANDATE_CHANGED` và giữ depth còn lại.
  IOC tự nguyện vẫn có thể đóng khi pool hồi phục.
- Q121/OMA giữ [giới hạn định giá SELL](../docs/upgrades/q121-16-4/U04_RISK_PRICE_SOURCE_REPORT.md)
  và thêm [ngoại lệ hẹp](../docs/endpoint.md#L2807). Hai SELL giảm
  vị thế theo lot, khác ví cùng mã trong pool hedge, một GTC và một IOC
  thanh lý có độ trễ. Khi có thiếu hụt IM/MM, xét từng tổ hợp hoàn tất
  với điều kiện collateral đủ chuẩn không giảm và cả IM/MM không tăng.
  Giữ guard thiếu tiền gốc và kiểm đầy đủ từng tổ hợp. Tại giá 61, GTC
  đóng 1 lot, NAV 10 vẫn thiếu 2,6. Với depth 2, IOC dùng lot còn lại,
  hai ví còn 48 và 42. Khi phí làm tăng thiếu hụt, giữ từ chối.
- RI đối soát thời điểm hiệu lực 23/24/25, receipt trễ 4, tổng sau amend,
  giữ/hoàn reserve, lệnh khớp từng phần, số dư native, số lot từng phía,
  giá vốn, phí, PnL, NAV, IM/MM và cold restore. Trong ca bán 2 lot ở
  61, phần giữ tiền từ 80 còn 40 sau một lot rồi về 0 khi cancel có hiệu lực.
- [Source](../.maturin/backtest-execution-audit-r38/aud-92/review.json)
  đạt 6.234 ca, 473 mới và đủ 5.761 ca AUD-90, 99 module. Rust 1.254
  cộng 12 đối chứng riêng, Clippy và rollback 0.4.5 đạt. ELF
  `c126b1e3aaf52f0b14460b25a6cae49f542c27e142c3eb9cb6ee5dcd142b0133`.
  [Cleanup](../.maturin/backtest-execution-audit-r38/aud-92/cleanup.json)
  tăng 738.848.768 byte trống và giữ 392 tệp. Chưa mở ngoại lệ cho nhiều
  GTC, IOC tự nguyện, nhiều mã, lệnh tăng vị thế hoặc PM. Sang AUD-93.

#### AUD-93 · PASS_LOCAL_SCOPED · Bàn giao vòng 38

[Ứng viên](../.maturin/backtest-execution-audit-r38/aud-93/review.json)
`8fd8af3c2bebc2f71d42bb22f977eafbf9ddc6c2`, tree
`133f1a0d6087a7090aaae98d5937f6e5feef3d9d`. CPython 3.12.13,
core 1.4.0 local và native 0.4.6 từ AUD-92. Hai wheel core trùng byte,
SHA-256 `50102c3e1053450dbfad5210d443cb948002fff7b955babcb39326ebea5cd2e7`.
Đối chiếu đúng ELF của AUD-92, origin và 899 tệp package với source.

- [Trực tiếp](../.maturin/backtest-execution-audit-r38/aud-93/receipts/direct.xml)
  và [từ sdist](../.maturin/backtest-execution-audit-r38/aud-93/receipts/rebuilt.xml)
  cùng 6.234 ID đạt, gồm 473 mới và đủ 5.761 cũ. 127 cảnh báo mỗi lượt
  được lưu. Đối chứng cần native công khai 0.4.5 đạt riêng trên cả hai.
- [RECORD và trace](../.maturin/backtest-execution-audit-r38/aud-93/receipts/installed-records.json)
  kiểm 903 mục core và 5 mục native. Registry có 51 method, 18 workload.
  Hai lượt có cùng dấu vết gọi 24 method public.
- [Cleanup](../.maturin/backtest-execution-audit-r38/aud-93/cleanup.json)
  tăng 436.015.104 byte trống, giữ 44 tệp. Cài mới khi chạy lại.
  Để tái hiện hành vi trước vòng này dùng cặp AUD-91 đã ghim.
- Giữ giới hạn AUD-92. Nhiều GTC có thể làm giá dự phóng SELL thay đổi
  theo tổ hợp và làm lệnh giảm bị từ chối. Chưa mở rộng ngoại lệ chỉ
  bằng tổng khối lượng. Đề xuất vòng 39 cho hai GTC và một IOC trong
  cùng pool. Q121 kiểm từng tổ hợp, ưu tiên sau amend và giá qua nhiều
  mức. OMA kiểm funding, phí và reserve theo ví. RI kiểm restore sau
  từng lần khớp và trước receipt. Chờ duyệt, giữ CI và phát hành dừng.

### AUD-94–95 · Vòng 39 · Nhiều GTC và một IOC thanh lý

Bobby duyệt từ `7fc0a64`. Tiếp tục [hợp đồng](../docs/endpoint.md#L2811)
và [độ trễ](../docs/upgrades/q121-16/NATIVE_MAINTENANCE_LATENCY_ADMISSION.md)
trên hai trader CrossGross linear cùng mã, lệnh native event_driven đã
lên lịch. Dùng [quy tắc phối hợp](QUANTBT_PARALLEL_OMA_HANDOFF_V1_2_VI.md#5-giao-thức-phối-hợp-ba-nhánh)
và [điều kiện giá SELL](../docs/upgrades/q121-16-4/U04_RISK_PRICE_SOURCE_REPORT.md).

| Owner | Ca mới | Exit |
|---|---|---|
| Q121 | Hai hoặc nhiều GTC giảm cùng phía, IOC của ví kia, amend tổng và giá, cancel | Xét các tổ hợp hoàn tất, ưu tiên đúng khi sửa, không vượt vị thế hoặc thanh khoản, dừng khi pool hồi phục |
| OMA | Quote, nhiều mức depth, partial, funding xen giữa | Oracle theo lot và từng ví cho phí, reserve, funding, realized, NAV và IM/MM |
| RI | Ngắt phiên quanh fill, bill và receipt | Cold restore giữ báo cáo, posting và trạng thái cuối, không ghi trùng |

AUD-94 đối chiếu bản gốc với source, Rust và hồi quy chịu ảnh hưởng.
AUD-95 cài offline hai vai trò trên cùng ELF và kiểm rollback. Mỗi
lượt một primus-build, tăng thêm tối đa 8/2 GiB, giữ 5 GiB và 100.000
inode. Chỉ dọn scratch đã kiểm kê. Giữ biên nhận, log và artifact.
Không đổi BAR1M, PM, lịch venue hoặc quyền mở vị thế. CI và phát hành dừng.

#### AUD-94 · PASS_LOCAL_SCOPED · Ưu tiên và tài sản theo ví

- [Ma trận mới](../tests/q12116/test_hedge_pool_gtc_ladder.py) có
  273 ID. [Bản gốc](../.maturin/backtest-execution-audit-r39/aud-94/receipts/baselineFinal.xml)
  `7fc0a64` với ELF AUD-92 trượt 129 ca do cùng một giới hạn khi định
  giá lại SELL. Giữ cả lượt thăm dò 268 ca trước khi thêm 5 đối chứng.
  [Ví dụ](../.maturin/backtest-execution-audit-r39/aud-94/receipts/ladder-native38b.log)
  depth 4 ở 61, phí 1 mỗi fill. Bản gốc hủy GTC 481, từ chối IOC 302,
  chỉ đóng GTC 401. Hai ví còn 118 và 92, NAV 10, MM 12,6.
- Q121 sửa [điều kiện xét nhóm bán](../rust/crates/quantbt-engine/src/account/carry/orders/risk.rs#L344).
  Hai hoặc ba GTC cùng ví trong ma trận có thể giảm Long theo lot,
  độc lập với việc IOC thanh lý ví kia đã đến hay chưa. Chỉ áp dụng
  phần mở rộng cho hai trader hedge linear, CrossGross, cùng mã, một
  đồng tiền, một bậc collateral 100%, lệnh có độ trễ. Xét mọi tập con
  trong giới hạn tám cam kết. Từng lệnh phải giảm đúng phía. Tại mỗi
  dự phóng thiếu margin, collateral đủ chuẩn không giảm, IM/MM không
  tăng. Giữ kiểm tra tiền gốc, giá bất lợi, phí và giới hạn từng ví.
  Không cấp quyền cho IOC tự nguyện, lệnh mở, haircut hay PM.
- OMA đối chiếu lại từng fill và dựng sổ theo cent. Ở ví dụ trên,
  481 rồi 401 mỗi lệnh bán 1, IOC 302 bán 2. Số dư 78 và 13, NAV 11,
  MM 10,8. Nếu có funding +2 tại t23 thì sau hai GTC, NAV bằng MM
  tại 12. IOC phải dừng, dù receipt funding tới t29. Đối chứng BUY
  đóng Short, funding −4, lệnh tăng, giảm, đổi giá, hủy tại t23–25,
  đảo thứ tự đầu vào và depth 1–3 mức đều đạt. Trong ca partial rồi
  giảm tổng, reserve ví 0 tại t21–24 đi qua 120, 80, 40, 0.
- RI kiểm cold restore t22–25, t28–29 theo từng ca, đối chiếu report,
  posting, hai phía vị thế, tiền, phí và risk với lượt liền mạch.
  [Hợp đồng](../docs/endpoint.md#L2826) giữ giới hạn mô phỏng, chưa
  xác nhận thứ tự ngoài sàn hoặc mọi tổ hợp tối đa tám cam kết.
- [Source](../.maturin/backtest-execution-audit-r39/aud-94/review.json)
  đạt 6.507 ID duy nhất, đủ 6.234 ID AUD-92, 100 module chia ba nhóm
  trong một suất primus-build. Rust 1.254 và 12 ca riêng, Clippy,
  Ruff và đối chứng native 0.4.5 đều đạt. Lưu 127 cảnh báo pytest và
  cảnh báo Cargo về kế thừa lints. ELF
  `a89cddff3076c6e880c3a3e99a80abc044d6db90b9efe4bc77e77a3808f1c7c2`.
  [Cleanup](../.maturin/backtest-execution-audit-r39/aud-94/cleanup.json)
  tăng 708.370.432 byte trống, giữ 388 tệp. Chuyển AUD-95.

#### AUD-95 · PASS_LOCAL_SCOPED · Bàn giao vòng 39

[Ứng viên](../.maturin/backtest-execution-audit-r39/aud-95/review.json)
`5c3562c8251aaaf9cede5726bef3e69365eb9982`, tree
`ec9d6a01cc7d23a351514a5d53bccbaec66bfb4c`. CPython 3.12,
core 1.4.0 local và native 0.4.6 từ AUD-94. Hai wheel core trùng byte,
SHA-256 `e94c04a66af1c260df87beb8dc1afb8249a8891bcef7ea9cae28d39d6512a5ca`.

- [Trực tiếp](../.maturin/backtest-execution-audit-r39/aud-95/receipts/direct.xml)
  và [dựng từ sdist](../.maturin/backtest-execution-audit-r39/aud-95/receipts/rebuilt.xml)
  cùng đạt đúng 6.507 ID, 273 mới và 6.234 cũ. Mỗi lượt có 127 cảnh
  báo. Đối chứng native 0.4.5 chạy riêng, đạt trên cả hai bản cài.
- [RECORD và trace](../.maturin/backtest-execution-audit-r39/aud-95/receipts/installed-records.json)
  kiểm origin, 903 mục core, 5 mục native, cùng ELF và 899 tệp package
  khớp source. Registry 51 method, 18 workload. Hai bản có cùng dấu vết
  gọi 24 method public. Khi cần quay lại bản trước dùng cặp AUD-93.
- [Cleanup](../.maturin/backtest-execution-audit-r39/aud-95/cleanup.json)
  tăng 445.595.648 byte trống và giữ 75 tệp. Cài lại khi chạy tiếp.
  Giữ giới hạn AUD-94. CI, push và phát hành tiếp tục dừng.
- Đề xuất vòng 40, chờ Bobby duyệt. Q121 kiểm GTC giảm ở cả hai ví
  cùng tranh một phía với IOC trên chính ví đang có lệnh. OMA kiểm
  giới hạn theo từng chủ, lệnh khớp một phần và hoàn tiền sau hủy.
  RI kiểm restore trước và sau từng lần ghi sổ. Exit cần oracle từng
  ví chứng minh cùng một lot không thể bị đóng hai lần và lệnh không
  lấy quyền của ví khác, kể cả khi thông báo về trễ.

### AUD-96–97 · Vòng 40 · Quyền giảm vị thế của hai ví

Bobby duyệt trên `29ed122`. Giữ [phạm vi AUD-94](#aud-94--pass_local_scoped--ưu-tiên-và-tài-sản-theo-ví),
[clock](../docs/upgrades/q121-16/NATIVE_MAINTENANCE_LATENCY_ADMISSION.md)
và [điều kiện SELL](../docs/upgrades/q121-16-4/U04_RISK_PRICE_SOURCE_REPORT.md).
Trên native event_driven, hai trader hedge linear cùng mã và đồng tiền,
CrossGross collateral 100%, GTC giảm ở cả hai ví và IOC thanh lý có độ trễ.

- Q121 đối chiếu quyền giảm từng phía khi GTC cùng chủ đang giữ một phần
  vị thế. Chỉ phần còn tự do được cấp cho IOC. Không tăng quyền sau dispatch.
  Kiểm các tổ hợp, ưu tiên, depth, dừng khi pool hồi phục và cấm đảo chiều.
- OMA dựng lại tiền từng ví, funding, reserve, phí, realized, NAV và IM/MM.
  Kiểm hủy, sửa, partial, thiếu tài trợ và hết quyền ở một ví.
- RI kiểm cold restore hai bên từng mốc thay đổi và trước receipt trễ.
  So sánh toàn bộ report, posting, vị thế và số dư với lượt liền mạch.

AUD-96 tái hiện trên ELF AUD-94, sửa sai lệch và kiểm source, Rust,
hồi quy cùng đối chứng native 0.4.5. AUD-97 cài hai wheel và đối chiếu
trên cùng ELF. Một primus-build tối đa 3 CPU, 8 GiB RAM, tăng đĩa
8/2 GiB, giữ 5 GiB và 100.000 inode. Chỉ thu hồi scratch đã kiểm kê.
Giữ artifact và biên nhận, không chạy CI, push, phát hành hay đổi BAR1M.

#### AUD-96 · PASS_LOCAL_SCOPED · GTC và IOC cùng ví

- [Ma trận 274 ID](../tests/q12116/test_hedge_pool_close_rights.py)
  dùng hai ví, hai chiều, GTC của hai chủ, tối đa hai GTC cùng chủ
  với IOC, quote và depth nhiều mức. [Bản gốc](../.maturin/backtest-execution-audit-r40/aud-96/receipts/baselineFinal.xml)
  `29ed122` với ELF AUD-94 trượt 206 ca. [Thăm dò](../.maturin/backtest-execution-audit-r40/aud-96/receipts/probe-native39.log)
  cho thấy GTC bán đến trước bị loại khi ví kia cũng có GTC.
  Với Short 2 đã giữ 1, engine còn chặn cả IOC trên lot tự do.
- Q121 sửa [quyền theo vị thế](../rust/crates/quantbt-engine/src/account/carry/orders/risk/maintenance.rs#L104)
  và [tổ hợp SELL](../rust/crates/quantbt-engine/src/account/carry/orders/risk.rs#L387).
  Tại dispatch trừ phần chưa khớp của GTC đã nhận, theo đúng ví, mã
  và phía. Kiểm lại tại arrival và trước khớp theo lệnh gốc. Nếu hủy
  làm tăng phần tự do, vẫn giữ trần đã gửi. Nếu quyền giảm dưới số
  đã gửi hoặc pool hồi phục, từ chối IOC cũ. Lệnh hết vị thế tự do
  không lấy lot ví bên cạnh. Ví kia chỉ đóng theo mandate riêng.
- [Lượt đầu 228 ca](../.maturin/backtest-execution-audit-r40/aud-96/receipts/risk-native40.xml)
  trượt 35. Trong đó 27 kỳ vọng sai về admission ở t19. Với mark 105,
  NAV 280, bán 4 ở 61 còn NAV 103 và IM 94,50. Thêm một lần bán sẽ
  còn NAV 58 dưới IM 89,25. Giữ nguyên từ chối và kiểm lý do, thời điểm.
  Tám ca còn lại phát hiện edit trễ trên GTC đã khớp hết vẫn chặn IOC.
  Nay GTC terminal không còn giữ lot dù edit tới t25.
- [Probe tiền](../.maturin/backtest-execution-audit-r40/aud-96/receipts/boundary-native40.log)
  trên bản sửa đầu còn thấy IOC chưa được giữ tiền làm mất GTC đủ
  tiền. Chỉ bỏ dự phóng đã thiếu tiền ngay khi xét riêng toàn IOC,
  thiếu cả trước và trong tổ hợp, với trạng thái hợp lệ khi bỏ IOC.
  Giữ kiểm tra từng fill thật. OMA đối chiếu độc lập theo cent,
  GTC 1 lot tốn 40, IOC 2 lot tốn 79. Ví 118 đủ cho GTC và IOC
  một lot khi depth còn một, thiếu tiền cho gói hai lot. Ví 119
  vừa đủ cả hai lần khớp. Phí, funding, reserve, NAV và IM/MM khớp.
- RI đối chiếu cold restore t21–24, t26, t28–29 tùy ca, cả trước
  receipt, so posting, phí, báo cáo, hai phía vị thế và số dư từng ví.
  [Phạm vi công bố](../docs/endpoint.md#L2826) giữ hai trader linear
  CrossGross, một mã, một đồng, collateral 100%, có submit latency.
  Không mở rộng sang PM, haircut, BAR1M hay parity venue.
- [Source](../.maturin/backtest-execution-audit-r40/aud-96/review.json)
  đạt 6.781 ID, 274 mới và đủ 6.507 cũ, 101 module. Rust đạt
  1.254 cộng 12 ca riêng, Clippy, Ruff và rollback 0.4.5 đạt.
  Lưu 127 cảnh báo pytest và cảnh báo Cargo kế thừa lints.
  ELF `d02063689bb4f5e49b0c1391a670d808546955a390811cb9919feca3b1e86375`.
  [Cleanup](../.maturin/backtest-execution-audit-r40/aud-96/cleanup.json)
  tăng 738.951.168 byte trống, giữ 395 tệp. Chuyển AUD-97.

#### AUD-97 · PASS_LOCAL_SCOPED · Bàn giao vòng 40

[Ứng viên](../.maturin/backtest-execution-audit-r40/aud-97/review.json)
`947d7ad1595556b5221219b632ca3638f503d879`, tree
`157a5b38c54dbd1c4c962e2238edce0a62d76e53`. CPython 3.12,
core 1.4.0 local và native 0.4.6 của AUD-96. Hai wheel core trùng byte,
SHA-256 `657b1767a54b8577090c305ee7876e1f952fbb64a5717af2c2130965ae514a3a`.

- [Trực tiếp](../.maturin/backtest-execution-audit-r40/aud-97/receipts/direct.xml)
  và [từ sdist](../.maturin/backtest-execution-audit-r40/aud-97/receipts/rebuilt.xml)
  mỗi lượt đạt 6.781 ID, gồm 274 mới và đủ 6.507 cũ. Lưu 127 cảnh báo
  mỗi lượt. Đối chứng native 0.4.5 đạt riêng trên cả hai bản cài.
- [RECORD và trace](../.maturin/backtest-execution-audit-r40/aud-97/receipts/installed-records.json)
  xác nhận 903 mục core, 5 mục native, cùng ELF, origin đúng, 899 tệp
  package khớp source. Registry có 51 method, 18 workload. Hai lượt
  ghi nhận cùng dấu vết gọi 24 method public.
- [Cleanup](../.maturin/backtest-execution-audit-r40/aud-97/cleanup.json)
  tăng 438.497.280 byte trống, giữ 75 tệp. Cài mới khi chạy lại.
  Quay về cặp AUD-95 để tái hiện trước sửa. Giữ giới hạn AUD-96.
  Không còn sai lệch đã tái hiện trong ma trận này. CI và phát hành dừng.
- Đề xuất vòng 41, chờ duyệt. Kiểm cùng tổng thanh khoản nhưng chia
  khác mức giá và thời điểm cập nhật. Q121 kiểm ưu tiên, giới hạn giá,
  partial và depth còn lại khi IOC quét nhiều mức sau GTC. OMA đối
  chiếu phí tối thiểu từng fill, reserve và biên tiền ví. RI kiểm
  restore giữa các cập nhật, trước receipt. Exit cần phân biệt chênh
  lệch do phí thật với khớp trùng hoặc từ chối sai vì dự phóng phí.

### AUD-98–99 · Vòng 41 · Phí tối thiểu và thanh khoản nhiều mức

Bobby duyệt từ `68f917b`. Giữ [hợp đồng AUD-96](#aud-96--pass_local_scoped--gtc-và-ioc-cùng-ví)
và [giới hạn ví](../docs/endpoint.md#L2826) trên hai trader linear
CrossGross cùng mã, một đồng, collateral 100% và IOC có độ trễ.

- Q121 kiểm GTC trước IOC, ưu tiên, partial, giới hạn giá và lượng còn lại.
  So tổng lot và notional cố định trên một hoặc nhiều mức giá, cập nhật
  trước và sau arrival. Lệnh bị từ chối không tiêu thụ depth.
- OMA dựng lại từng giao dịch theo cent, phí tối thiểu từng fill,
  reserve, cash khả dụng, funding, realized và margin. Phân biệt chi phí
  do nhiều fill với sai lệch do đánh giá dự phóng.
- RI đối chiếu cold restore giữa các cập nhật và trước khi nhận báo cáo.
  Không ghi trùng phí, giao dịch hay funding.

AUD-98 đối chiếu baseline, sửa lỗi trong phạm vi, kiểm source, Rust
và rollback. AUD-99 kiểm hai bản cài offline trên cùng ELF và giữ biên
nhận. Mỗi lượt một primus-build tối đa 3 CPU, RAM 8 GiB, tăng đĩa 8/2 GiB,
giữ 5 GiB và 100.000 inode. Chỉ dọn scratch đã kiểm kê. Giữ CI, push,
phát hành dừng. Không đổi BAR1M hoặc chính sách venue.

#### AUD-98 · PASS_LOCAL_SCOPED · Tiền thực trả khi quét depth

[Biên nhận](../.maturin/backtest-execution-audit-r41/aud-98/review.json)
từ `68f917b0ae0a59a2b7ce58714bbd51763841e073`, tree
`231a4521577277aff845561651191685f710bade`. Dùng core lưu từ Git
và ELF AUD-96 làm đối chứng. Trên [364 ID mới](../tests/q12116/test_hedge_pool_depth_cost.py),
[bản gốc](../.maturin/backtest-execution-audit-r41/aud-98/receipts/baselineCost.xml)
trượt 146, gồm 56 ca ngưỡng, 84 ca thay đổi depth và 6 ca GTC đang giữ tiền.

- Q121 sửa [admission](../rust/crates/quantbt-engine/src/account/carry/orders/admission.rs)
  và [phạm vi](../rust/crates/quantbt-engine/src/account/carry/orders/risk.rs).
  Lệnh 302 từng bị chặn bởi cận 120 gồm 40 của GTC và 80 cho hai lot IOC.
  Chỉ IOC thanh lý đúng quyền theo side của profile trên được thử khớp
  depth khi thiếu tiền cho cận đó. Vẫn kiểm lại mandate, rủi ro và toàn bộ
  gói bút toán trước khi trừ depth. Không mượn tiền của ví khác hoặc lấy
  tiền đã giữ. Không thay thuật toán cấp vốn cho lệnh tự nguyện.
- OMA kiểm [hai sổ lệnh](../docs/endpoint.md#L2859) cùng 4 lot trị giá 250.
  GTC của ví 7 bán một tại 63 mất 38. IOC hai lot tại 62 mất 77, còn
  một tại 63 và một tại 61 mất 78 do phí tối thiểu mỗi fill. Tổng chi
  lần lượt 115 và 116. NAV sau funding và các fill là 13 và 12. Thiếu
  một đơn vị phải từ chối toàn gói. Chỉ một lot trong giới hạn thì được
  khớp một và hủy phần dư. Đối chiếu lot tiêu thụ, phí, tiền, realized,
  IM, MM và việc dừng thanh lý sau khi margin phục hồi.
- RI kiểm restore ở các mốc t21–25, t28, t29 và sau hủy t35 tùy ca.
  Lượt đầu thêm năm ca giả định GTC đã nghỉ khớp khi bid mới xuất hiện.
  [Lưu sai lệch](../.maturin/backtest-execution-audit-r41/aud-98/receipts/risk-native41.log).
  Đã sửa oracle theo [quy tắc giao dịch đối ứng](../tests/liquidity_q12109/test_public_depth.py#L280)
  và mở thành 12 ca. Giữ 40 đến khi hủy. Ví 115 có thể trả 75, ví 114
  phải từ chối. Không thay matcher để khớp với kỳ vọng cũ.
- [Sau sửa](../.maturin/backtest-execution-audit-r41/aud-98/receipts/focusCost.xml)
  đạt 364/364. [Hồi quy](../.maturin/backtest-execution-audit-r41/aud-98/receipts/final.xml)
  đạt 7.145 ID gồm 6.781 cũ trên 102 module, 127 cảnh báo. Ca dùng native
  0.4.5 đạt [riêng](../.maturin/backtest-execution-audit-r41/aud-98/receipts/rollback-source.xml).
  Rust engine và execution đạt 1.254 cộng 12 ca kiểm soát riêng. Clippy,
  Ruff đạt. ELF `b367957d3cc11f0dbf1b1362f4d81bc1d17a184816c67e26134e4ec55ca3319e`.
  [Cleanup](../.maturin/backtest-execution-audit-r41/aud-98/cleanup.json)
  tăng 707.661.824 byte trống, giữ 393 tệp. Cài mới khi chạy lại.
  Sang AUD-99. Giới hạn bằng chứng ở bộ depth tổng hợp, phí cố định
  tối thiểu mỗi fill, lệnh bán giảm Long. Chưa suy rộng sang biểu phí
  theo volume, hàng đợi thực hoặc parity venue.

#### AUD-99 · PASS_LOCAL_SCOPED · Bàn giao vòng 41

[Ứng viên](../.maturin/backtest-execution-audit-r41/aud-99/review.json)
`394046820b7ed013b7f83e6223dc1dfb9fe55e97`, tree
`4d0d7667ccdaaa84f293ae4488b7aa661a592b8a`. CPython 3.12,
core 1.4.0 local và native 0.4.6 AUD-98. Hai wheel core trùng byte,
SHA-256 `332ca15b4937616e174d05314aca04a0135e8c8ce666d8514a2eebe3697d2334`.

- [Trực tiếp](../.maturin/backtest-execution-audit-r41/aud-99/receipts/direct.xml)
  và [từ sdist](../.maturin/backtest-execution-audit-r41/aud-99/receipts/rebuilt.xml)
  mỗi lượt đạt 7.145 ID đúng tập source, gồm 364 mới và 6.781 hồi quy.
  Ghi nhận 127 cảnh báo mỗi lượt. Đối chứng native 0.4.5 đạt riêng
  trên cả hai bản cài. Cặp AUD-97 để tái hiện trước sửa.
- [RECORD và trace](../.maturin/backtest-execution-audit-r41/aud-99/receipts/installed-records.json)
  xác nhận 903 mục core, 5 mục native, cùng ELF, origin đúng, 899 tệp
  package khớp source. Hai lượt ghi cùng dấu vết gọi 24 method public.
  Registry khai báo 51 method và 18 workload.
- [Cleanup](../.maturin/backtest-execution-audit-r41/aud-99/cleanup.json)
  tăng 446.013.440 byte trống, giữ 75 tệp. Cài mới khi chạy lại.
  Giữ giới hạn AUD-98. Không còn sai lệch đã tái hiện trong ma trận.
  CI, push và phát hành tiếp tục dừng.
- Đề xuất vòng 42, chờ duyệt. Kiểm cùng một GTC khớp ngay một phần
  rồi nghỉ trên book, gặp giao dịch đối ứng khi amend hoặc cancel có
  hiệu lực sát IOC thanh lý. Q121 kiểm thứ tự và ngân sách từng print.
  OMA đối chiếu phí taker rồi maker, reserve còn lại và tiền thực trả.
  RI kiểm restore trước và sau từng fill và receipt. Exit cần mỗi lot
  chỉ được dùng một lần, đúng vai trò tính phí và không giải tỏa tiền sớm.

### AUD-100–101 · Vòng 42 · GTC từ taker sang maker

Bobby duyệt từ `d801346` theo [AUD-99](#aud-99--pass_local_scoped--bàn-giao-vòng-41).
Giữ hai ví CrossGross cùng settlement và depth tổng hợp. Q121 kiểm
partial lúc vào sổ, hàng đợi, từng trade print và amend hoặc cancel
cạnh IOC thanh lý. OMA dựng lại phí theo vai trò, reserve, số dư,
funding và margin. RI kiểm receipt và cold restore quanh mỗi lần khớp.
Đối chiếu [quy tắc phí](../docs/endpoint.md#fee-tiers-while-a-gtc-order-is-working)
và [hàng đợi](../docs/upgrades/q121-09/queue_latency_limits.md).

AUD-100 chạy ca mới trên nền, sửa sai lệch tái hiện được, kiểm lại
source, Rust và rollback. AUD-101 kiểm hai bản cài cùng ELF. Exit cần
mỗi lot dùng đúng một lần, đúng phí và không giải tỏa sớm. Một slot
primus-build, tối đa 3 CPU và 8 GiB RAM, tăng đĩa 8/2 GiB, giữ 5 GiB
và 100.000 inode. Chỉ thu hồi scratch đã kiểm kê. CI và phát hành dừng.

#### AUD-100 · PASS_LOCAL_SCOPED · Vai trò phí và tiền giữ sau partial

[Nghiệm thu](../.maturin/backtest-execution-audit-r42/aud-100/review.json)
từ `d801346c7f0c220c49e3140961d83d90413a7e57`, tree
`53181bf0ec1816b2060c53ae04d1d874cdc73e36`, ELF AUD-98. Trong
[330 ca mới](../tests/q12116/test_hedge_pool_maker_transition.py),
[bản gốc](../.maturin/backtest-execution-audit-r42/aud-100/receipts/baselineFinal.xml)
trượt 244 ID gồm 112 ca queue, 60 ca edit, 36 ca sát cent và 36 ca
phí maker cao hơn taker. Đây là các biến thể của hai lỗi liên quan.

- Q121 sửa [risk](../rust/crates/quantbt-engine/src/account/carry/orders/risk.rs).
  [Probe](../.maturin/backtest-execution-audit-r42/aud-100/receipts/probe-native41.log)
  ghi nhận IOC 302 bị từ chối với lý do vai trò phí không rõ dù GTC
  481 đã nghỉ trên book. Với lệnh limit GTC reduce-only fixed-lot
  trong pool này, dùng trạng thái arrival của revision để phân biệt
  lượt taker với phần chờ maker. IOC thanh lý có quyền là taker.
  Tăng lượng hoặc đổi giá tạo lượt đến mới. Giảm lượng cùng giá giữ
  ưu tiên. Tách ngân sách print sau hàng đợi ngoài với depth bị quét.
- OMA sửa [reserve](../rust/crates/quantbt-engine/src/account/carry/orders/resources.rs)
  cho phần dư sau partial. Giá vốn 100, khớp một lot tại 61 trả cả phí
  taker là 40. Ví 156,25 sau funding giữ 39,25 cho lot chờ maker và
  có 77 trả hai lot IOC tại 62. Ví 156,24 thiếu một cent phải từ chối
  IOC, giữ GTC. Đối chiếu phí từng fill, realized, cash từng ví, NAV,
  IM, MM, shortfall và lot trên cả hai side. Khi còn SELL phải định giá
  lại, giữ điều kiện không giảm collateral. Sau IOC, phí 1,60 vừa
  bù bởi cải thiện giá 1 và giảm MM 0,60, phí 1,61 tăng thiếu hụt
  nên bị chặn. [Cách dùng](../docs/endpoint.md#L2880).
- RI đối chiếu báo cáo trễ 4 ns và cold restore quanh t21–26, t28,
  t29 tùy ca. [Ca mới](../.maturin/backtest-execution-audit-r42/aud-100/receipts/focusFinal.xml)
  đạt 330/330. [Source](../.maturin/backtest-execution-audit-r42/aud-100/receipts/final.xml)
  đạt 7.475 ID gồm đủ 7.145 cũ trên 103 module, 127 cảnh báo.
  [Đối chứng](../.maturin/backtest-execution-audit-r42/aud-100/receipts/rollback-source.xml)
  native 0.4.5 đạt riêng. Rust engine và execution đạt 1.254 cộng 12
  ca riêng. Clippy và Ruff đạt. Cargo cảnh báo manifest native chưa
  kế thừa workspace lints, để chủ gói xem riêng. ELF
  `0184c14de5c285c807b8b599cb70fb6cb227791a707c436ef2e6e4a21a450f13`.
- [Cleanup](../.maturin/backtest-execution-audit-r42/aud-100/cleanup.json)
  tăng 705.777.664 byte trống, giữ 392 tệp. Cài mới khi chạy lại.
  Sang AUD-101. Phạm vi chứng cứ là depth tổng hợp, giảm Long,
  phí tối thiểu tĩnh, một mã và hai ví CrossGross cùng settlement.
  Không đổi quote thiếu vai trò, BAR1M hoặc quy tắc margin. Phí biến
  thiên và hàng đợi thực cần kiểm riêng trước khi suy rộng.

#### AUD-101 · PASS_LOCAL_SCOPED · Bàn giao vòng 42

[Ứng viên](../.maturin/backtest-execution-audit-r42/aud-101/review.json)
`aa502be1819fb392c4d38d38f966607210ee6fe3`, tree
`cb653399942ed70ec1b1a5164a54fcf4809e9640`. CPython 3.12,
core 1.4.0 local và native 0.4.6 AUD-100. Hai wheel trùng byte,
SHA-256 `efc8ca4aa6bde8710d1280bab919bb9217df7314497fff72ec02c4c65a0a6148`.

- [Trực tiếp](../.maturin/backtest-execution-audit-r42/aud-101/receipts/direct.xml)
  và [từ sdist](../.maturin/backtest-execution-audit-r42/aud-101/receipts/rebuilt.xml)
  mỗi bản đạt 7.475 ID đúng tập source, gồm 330 mới và 7.145 hồi quy.
  Có 127 cảnh báo mỗi lượt. Đối chứng native 0.4.5 đạt riêng trên
  cả hai bản cài. Dùng cặp AUD-99 để tái hiện trước sửa.
- [RECORD và trace](../.maturin/backtest-execution-audit-r42/aud-101/receipts/installed-records.json)
  kiểm 903 mục core, 5 mục native, cùng ELF, origin đúng và 899 tệp
  package khớp source. Dấu vết hai lượt giống nhau trên 24 method
  public. Registry khai báo 51 method và 18 workload.
- [Cleanup](../.maturin/backtest-execution-audit-r42/aud-101/cleanup.json)
  tăng 442.003.456 byte trống, giữ 75 tệp. Cài mới khi chạy lại.
  Không còn sai lệch đã tái hiện trong ma trận. Giữ giới hạn AUD-100.
  CI, push và phát hành dừng.
- Đề xuất vòng 43, chờ duyệt. Hai GTC từ hai ví cùng chờ ở một mức
  sau partial. Q121 kiểm FIFO khi tăng, giảm, hủy và khi lệnh đầu
  không qua kiểm tra tài chính. OMA kiểm tiền riêng từng ví và tổng
  phí khi một print được chia cho nhiều lệnh. RI kiểm restore giữa
  hai print cùng clock. Exit cần đối chiếu từng lot, thứ tự ưu tiên,
  reserve và không sử dụng lại volume đã khớp.

### AUD-102–103 · Vòng 43 · Hai ví cùng hàng đợi

Bobby duyệt từ `044c6eb` theo [AUD-101](#aud-101--pass_local_scoped--bàn-giao-vòng-42).
Hai GTC reduce-only chung một mức giá trên depth tổng hợp, hai ví
CrossGross. Q121 kiểm FIFO, [queue](../docs/upgrades/q121-09/queue_latency_limits.md)
và volume từng print khi partial, tăng, giảm, đổi giá, hủy hoặc lệnh
đầu không qua kiểm tra tài chính. OMA kiểm lot, phí và reserve riêng
từng ví. RI kiểm lại qua cold restore, gồm điểm giữa hai print cùng
clock tại lớp native. Giữ nguyên hợp đồng priority, không dùng dữ liệu mới.

AUD-102 so baseline với oracle, sửa sai lệch, kiểm source, Rust và
rollback. AUD-103 kiểm hai bản cài cùng ELF. Exit cần đúng từng lot,
không khớp lặp, không chuyển tiền giữa ví và không mất thứ tự khi
restore. Một primus-build tối đa 3 CPU, RAM 8 GiB, tăng đĩa 8/2 GiB,
giữ 5 GiB và 100.000 inode, chỉ dọn scratch đã kiểm kê. CI, push và
phát hành tiếp tục dừng.

#### AUD-102 · PASS_LOCAL_SCOPED · FIFO khi mức giá bắt đầu hiển thị

[Nghiệm thu](../.maturin/backtest-execution-audit-r43/aud-102/review.json)
từ `044c6eb2a4ba5835271b8827729b392edc2979e7`, tree
`da09dc13651904bb216b6d8c062dd92bbd733ead`, ELF AUD-100.
Trong [311 ca mới](../tests/q12116/test_hedge_pool_shared_print.py),
[bản gốc](../.maturin/backtest-execution-audit-r43/aud-102/receipts/baseline1.xml)
trượt 172 biến thể của một lỗi FIFO. Có 84 ca thứ tự đến, 72 ca sửa
hoặc hủy, 8 ca từ chối tài chính và 8 ca giữ tiền.

- Q121. [Probe đủ vốn](../.maturin/backtest-execution-audit-r43/aud-102/receipts/funded-native42.log)
  với 123 mỗi ví sau phí mở và funding. Tại t22, lệnh 401 bán một
  lot giá 61, còn hai lot khi chưa thấy bên bán tại 61. Tại t23,
  mức này hiện ra đồng thời với lệnh bán 481 ba lot. Trước sửa,
  admission xếp 481 vào hàng trước khi 401 có ước lượng. Tại t25
  một giao dịch mua năm lot trừ một lot bên ngoài, chia sai 1/3
  cho 401/481. [Sửa admission](../rust/crates/quantbt-engine/src/account/carry/orders/liquidity_queue.rs)
  kiểm trước như cũ. Khi còn lệnh cùng mã, phía và giá ưu tiên hơn
  chưa có chỗ, bỏ chỗ của revision đã mất ưu tiên và để lượt match
  xếp các lệnh theo thứ tự sàn mô phỏng. Hai lệnh nhận đúng 2/2.
  Giảm lượng giữ chỗ. Tăng lượng đúng lúc giao dịch đã được xác nhận
  không cho revision mới dùng giao dịch đó. Đổi giá và hủy cũng
  được kiểm trước, đúng và sau t25.
- OMA. Giá vốn 100, mark 60, phí taker 1 và maker 0,25 mỗi fill.
  Sau hủy phần dư, cash hai ví đổi từ 43,75/5,75 thành 4,75/44,75.
  NAV vẫn 9,50. Trước hủy, ví sau có 5,50 khả dụng và 39,25 giữ
  cho lot cuối. Đảo ví, đảo thứ tự nhập, tách giao dịch cùng hoặc
  khác clock và đối chiếu vị thế, realized, phí, IM, MM, shortfall.
  Với phí maker 1,25, lệnh đầu một lot làm giảm collateral khi còn
  lệnh bán chờ định giá lại. Từ chối lệnh này giữ đủ hai lot cho
  lệnh sau. Không ghi phí lệnh bị từ chối.
- RI. Cold restore phiên public ở các cutoff t21–26 và t29 tùy ca,
  receipt trễ 4 ns. [Kiểm riêng trong Rust](../rust/crates/quantbt-engine/src/orders/liquidity_v1/tests/qualified_oracles.rs)
  dùng codec checkpoint cho book, queue và giao dịch chờ giữa hai
  print cùng clock. Khôi phục phải từ chối token cũ, giữ FIFO và chỉ
  cấp bốn lot sau khi trừ mười lot bên ngoài. API public cắt theo
  timestamp.
- [Source](../.maturin/backtest-execution-audit-r43/aud-102/receipts/final.xml)
  đạt 7.786 ID trong 104 module, gồm 311 mới và 7.475 hồi quy, 127
  cảnh báo. Đối chứng native 0.4.5 chạy riêng đạt 1/1. Rust đạt
  1.255 cộng 12 ca riêng, Ruff và Clippy đạt. Manifest native còn
  cảnh báo kế thừa lints. [Cleanup](../.maturin/backtest-execution-audit-r43/aud-102/cleanup.json)
  tăng 704.659.456 byte trống và giữ 379 tệp. Cần cài lại để chạy lại.
  Sang AUD-103 với ELF `9db797df367bcb563d0f355f863e7187bf4726e25d8e85af3e47419f689a1f75`.
- [Hướng dẫn replay](../docs/endpoint.md#L2899). Dùng lại cặp AUD-101
  để tái hiện bản cũ. Với lịch sử có thể bị ảnh hưởng, chạy lại từ
  trước lúc mức giá xuất hiện. Không sửa hồi tố checkpoint đã xếp sai.
  Phạm vi là hai GTC bán reduce-only trên depth tổng hợp. Chưa xác nhận
  vị trí thực trên sổ sàn hoặc qua mất đồng bộ nguồn.

#### AUD-103 · PASS_LOCAL_SCOPED · Bàn giao vòng 43

[Biên nhận](../.maturin/backtest-execution-audit-r43/aud-103/review.json)
trên `37e55d313e2a93cc906ccc2cb70e54f4693b7bfc`, tree
`02180fe8ea4d9334312ba190a1d3ad511ebb0b28`. Core 1.4.0 local,
native 0.4.6 dev của AUD-102. Hai [wheel](../.maturin/backtest-execution-audit-r43/aud-103/receipts/artifacts.sha256)
trùng byte, cùng ELF.

- [Trực tiếp](../.maturin/backtest-execution-audit-r43/aud-103/receipts/direct.xml)
  và [dựng từ sdist](../.maturin/backtest-execution-audit-r43/aud-103/receipts/rebuilt.xml)
  mỗi lượt đạt đúng 7.786 ID source, gồm 311 ca mới và 7.475 hồi quy.
  Có 127 cảnh báo mỗi lượt. Đối chứng từ chối profile chưa hỗ trợ
  bằng native 0.4.5 chạy riêng đạt trên cả hai bản cài.
- [RECORD và trace](../.maturin/backtest-execution-audit-r43/aud-103/receipts/installed-records.json)
  kiểm 903 mục core và 5 mục native mỗi bản, 899 tệp package khớp
  source, đúng đường dẫn import. Hai trace trùng nhau với 24 method
  public được gọi. Registry khai báo 51 method và 18 workload.
- [Cleanup](../.maturin/backtest-execution-audit-r43/aud-103/cleanup.json)
  tăng 439.455.744 byte trống, giữ 75 tệp. Cần cài mới khi chạy lại.
  Không còn sai lệch đã tái hiện trong ma trận. Giữ giới hạn AUD-102.
  CI, push và phát hành dừng.
- Đề xuất vòng 44, chờ duyệt. Khi mất chuỗi cập nhật depth giữa
  hai partial, Q121 kiểm ưu tiên sau snapshot mới, giao dịch lặp và
  giao dịch đến muộn thuộc phiên dữ liệu cũ. OMA kiểm không cấp lại
  volume, không thu phí hai lần, đối soát số dư giữ khi sửa hoặc hủy
  trong đoạn mất đồng bộ. RI khôi phục trước và sau snapshot. Exit
  cần khớp từng fill, phí, reserve và cash với oracle theo từng ví,
  kể cả khi hai phiên dữ liệu dùng chung timestamp.

### AUD-104–105 · Vòng 44 · Hàng đợi sau mất đồng bộ

Bobby duyệt [phạm vi AUD-103](#aud-103--pass_local_scoped--bàn-giao-vòng-43)
từ `5f9e5e6`. Q121 đối chiếu [quy tắc reset](../docs/upgrades/q121-09/liquidity_replenishment_contract.md)
và [FIFO](../docs/upgrades/q121-09/queue_latency_limits.md) khi gián đoạn
sau partial, snapshot mới, retry, trade đến muộn và cutoff cùng clock.
OMA kiểm tiền, phí và reserve khi amend hoặc cancel trong gap. RI kiểm
cold restore hai phía snapshot. Dùng depth tổng hợp, không đổi profile.

AUD-104 kiểm bản gốc, sửa sai lệch và kiểm source, Rust. AUD-105 kiểm
hai bản cài cùng ELF. Exit cần đối chiếu lot, quyền ưu tiên, phí, tiền
từng ví, rollback và cleanup. Một primus-build tối đa 3 CPU, RAM 8 GiB,
đĩa tăng 8/2 GiB, giữ 5 GiB và 100.000 inode, chỉ thu hồi scratch
đã kiểm kê. CI, push và phát hành dừng.

#### AUD-104 · PASS_LOCAL_SCOPED · Giao dịch đến muộn qua reset

[Nghiệm thu](../.maturin/backtest-execution-audit-r44/aud-104/review.json)
từ `5f9e5e68b90d0e7c3f34da361cd3fc92413445a2`, tree
`28680673a5a726c1e7d7805af3e259653082c36b`, ELF AUD-102.
Bản cũ trượt [56/274 ca hai ví](../.maturin/backtest-execution-audit-r44/aud-104/receipts/baseline1.xml)
và [5/12 ca spot](../.maturin/backtest-execution-audit-r44/aud-104/receipts/baselineSpot.xml).
Cùng một lỗi dùng thời điểm khả dụng để xác định mọi quyền khớp.

- Q121. [Probe](../.maturin/backtest-execution-audit-r44/aud-104/receipts/probe-native43.log)
  sau một partial tại t24, mất chuỗi t25, snapshot t27 có hai lot
  ngoài đứng trước. Một giao dịch mua bốn lot xảy ra t24 nhưng gắn
  epoch mới và đến t28 đã khớp sai mỗi ví một lot tại 61. Ngay cả
  một lot cũ cũng làm giảm sai lượng đứng trước. [Dispatch](../rust/crates/quantbt-engine/src/account/carry/orders/liquidity.rs)
  chuyển cả hai clock vào [queue](../rust/crates/quantbt-engine/src/orders/liquidity_v1/queue/qualified.rs).
  Giới hạn ưu tiên trên token hiện có chỉ cho phép các lệnh đã xếp
  khi giao dịch xảy ra. Trước lúc reset khả dụng, không cấp lot
  và không trừ lượng đứng trước của ước lượng mới. Giao dịch hợp lệ
  ba lot ở t29 phải trừ hai lot rồi cấp đúng một lot cho lệnh đầu.
  Thứ tự nguồn vẫn chi phối sự kiện cùng clock. Giữ clock thực thi,
  receipt và định dạng checkpoint.
- OMA. [Hai ví hedge](../tests/q12116/test_hedge_pool_queue_resync.py)
  giữ 39,25 và 120 qua gap. Hủy hoặc giảm về lượng đã khớp giải
  phóng 39,25 khi có hiệu lực. Đổi giá 61 lên 62 giữ 39. Kiểm đảo
  ví, funding, phí, vị thế, NAV, MM, snapshot thiếu giá, retry
  snapshot, retry giao dịch, trùng trade ID và mất chuỗi lần hai.
  [Spot](../tests/liquidity_q12109/test_queue_trade_cutoff.py)
  kiểm hai lệnh mua. Giao dịch bán sáu lot t7 đến t10 sau snapshot
  t6 chỉ khớp lệnh cũ, không cấp hai lot cho lệnh vừa đến t8.
- RI. Cold restore quanh t24–31 tùy ca, so từng báo cáo, pool, phí,
  tiền và vị thế. [Hai ca Rust](../rust/crates/quantbt-engine/src/orders/liquidity_v1/tests/qualified_oracles.rs)
  kiểm token chờ qua codec, giới hạn thứ tự và lượng ngoài sau reset.
  [Source](../.maturin/backtest-execution-audit-r44/aud-104/receipts/final.xml)
  đạt 8.072 ID trong 106 module gồm 286 mới và 7.786 hồi quy, 127
  cảnh báo. Chỉ xuống dòng import spot sau lượt source, AST trùng,
  chạy lại 12 ca trên hai phiên bản giữ nguyên kết quả. Đối chứng
  native 0.4.5 riêng đạt. Rust 1.257 cộng 12 riêng, Ruff và Clippy
  đạt. Manifest native còn cảnh báo kế thừa lints.
- [Cleanup](../.maturin/backtest-execution-audit-r44/aud-104/cleanup.json)
  tăng 707.239.936 byte trống, giữ 404 tệp. Sang AUD-105 với ELF
  `1ffd6ad429e286ff7ab70fee8221e866b83e38c815444e92c20bcce71be92cce`.
  [Cách replay](../docs/upgrades/q121-09/queue_latency_limits.md#delayed-trades-after-a-depth-gap)
  cần giữ clock và identity nguồn. Ước lượng mới bắt đầu khi snapshot
  khả dụng, có thể bỏ qua giao dịch trong thời gian chờ snapshot.
  Muốn tái hiện bản cũ dùng cặp AUD-103. Muốn tính lại phải replay
  từ trước quan sát sai. Chưa xác nhận thứ tự thật tại sàn.

#### AUD-105 · PASS_LOCAL_SCOPED · Bàn giao vòng 44

[Biên nhận](../.maturin/backtest-execution-audit-r44/aud-105/review.json)
trên `855cfa986d8a7bf714fb2dcb2265fb0480e52ef8`, tree
`71b472665120e0ffbe76e788d0a079e4a690573a`. Core 1.4.0 local,
native 0.4.6 dev của AUD-104. Hai [wheel](../.maturin/backtest-execution-audit-r44/aud-105/receipts/artifacts.sha256)
trùng byte, cùng ELF.

- [Trực tiếp](../.maturin/backtest-execution-audit-r44/aud-105/receipts/direct.xml)
  và [dựng từ sdist](../.maturin/backtest-execution-audit-r44/aud-105/receipts/rebuilt.xml)
  mỗi lượt đạt đúng 8.072 ID source gồm 286 mới và 7.786 hồi quy,
  127 cảnh báo. Đối chứng native 0.4.5 từ chối profile chưa hỗ trợ
  chạy riêng đạt trên cả hai bản cài.
- [RECORD và trace](../.maturin/backtest-execution-audit-r44/aud-105/receipts/installed-records.json)
  xác nhận 903 mục core và 5 mục native mỗi bản, 899 tệp package
  khớp source, đúng đường dẫn import. Hai trace trùng nhau trên
  24 method public. Registry khai báo 51 method và 18 workload.
- [Cleanup](../.maturin/backtest-execution-audit-r44/aud-105/cleanup.json)
  tăng 444.706.816 byte trống và giữ 75 tệp. Cần cài lại khi chạy lại.
  Không còn sai lệch đã tái hiện trong ma trận. Giữ giới hạn AUD-104.
  CI, push và phát hành dừng.
- Đề xuất vòng 45, chờ duyệt. Q121 kiểm tuổi dữ liệu tại từng mức
  bid/ask khi spread thay đổi, một phía mất cập nhật hoặc chỉ có
  giao dịch. OMA kiểm IOC, FOK, post-only và IOC thanh lý đi qua
  nhiều mức có thời hạn khác nhau, RI kiểm restore sát hạn. Exit
  cần đối chiếu giá, lượng, quyền dùng depth, phí và tiền giữ tại
  ba mốc trước, đúng và sau hạn, theo profile đã khai báo.

### AUD-106–107 · Vòng 45 · Tuổi từng mức giá

Bobby duyệt [phạm vi AUD-105](#aud-105--pass_local_scoped--bàn-giao-vòng-44)
từ `4fb8828`. Q121 kiểm [quyền dùng từng mức](../docs/upgrades/q121-09/liquidity_replenishment_contract.md)
trước, đúng và sau hạn khi chỉ một phía cập nhật hoặc có trade.
OMA kiểm IOC, FOK, post-only, thanh lý, chi phí và reserve. RI
đối chiếu restore qua hạn. Chỉ dùng fixture tự dựng trên route hiện có.

AUD-106 so bản gốc và oracle từng lot, sửa lỗi tái hiện, kiểm source
và Rust. AUD-107 kiểm hai bản cài cùng ELF. Exit cần khớp giá,
lượng, phí, cash, depth, rollback và cleanup. Một primus-build tối đa
3 CPU, RAM 8 GiB, đĩa tăng 8/2 GiB, giữ 5 GiB và 100.000 inode.
Chỉ dọn scratch đã kiểm kê. CI, push và phát hành dừng.

#### AUD-106 · PASS_LOCAL_SCOPED · Hạn của từng mức giá

[Oracle](../tests/q12116/test_depth_age_frontier.py) trên event-driven
native, spot và hedge có hai ví. [Bản vòng 44](../.maturin/backtest-execution-audit-r45/aud-106/receipts/baseline4.xml)
trượt 92/345 ca. Trong [ví dụ](../.maturin/backtest-execution-audit-r45/aud-106/receipts/probe-native44.log),
bid quan sát ở 20, khả dụng ở 23, hạn 3 ns. Tại 24 hai GTC mỗi
lệnh khớp một lot ở 63 và IOC thanh lý khớp hai lot ở 62. Dời
riêng lúc khả dụng về 20 thì không có fill. Cả hai phải cùng bỏ
qua các mức đó. Quan sát ở 21 vẫn cho dùng tại 24.

- Q121 tách thời điểm quan sát khỏi lúc khả dụng cho snapshot,
  absolute và delta. Giới hạn số mức áp dụng trước khi lọc hạn.
  Thay đổi phía khác và trade không kéo dài tuổi. Từng giá mới
  có hạn riêng. Reset đã hết hạn không cấp ước lượng hàng đợi.
- OMA giữ vốn cho GTC còn sống, so phí và cash hai ví, IOC từng
  phần và FOK nguyên lượng. Hai lot mua chờ ở 100 giữ 202 do mỗi
  lot có thể phát sinh phí tối thiểu 1. Post-only chỉ xét chéo
  trên depth đủ điều kiện. Các biến thể trượt gồm 54 ca đi qua
  depth, 18 thanh lý, 8 FOK rồi IOC, 6 ca trùng lúc khả dụng,
  4 reset và 2 callback.
- RI giữ nguyên trường khả dụng và biên nhận phía client. Restore
  dựng lại clock từ các identity đã áp dụng riêng trên mỗi sổ.
  Khi trùng thời gian, sequence cuối cập nhật chính giá đó thắng.
  Không áp lại fill. Xem [quy tắc sử dụng](../docs/upgrades/q121-09/usage.md#depth-age).
- [Các lượt thử](../.maturin/backtest-execution-audit-r45/aud-106/receipts/attempts.txt)
  giữ lỗi helper, kỳ vọng nhầm cột, lần chạy dừng 143 và bốn ca
  sai oracle reserve. Chỉ tính fixture4 trên cùng 345 ID, bản sửa
  [đạt đủ](../.maturin/backtest-execution-audit-r45/aud-106/receipts/risk-last.xml).
  [Source](../.maturin/backtest-execution-audit-r45/aud-106/review.json)
  đạt 8.417 ID trên 107 module gồm 8.072 hồi quy. Rust đạt 1.259
  cộng 12 ca riêng, Clippy và Ruff đạt. Đối chứng native 0.4.5
  chạy riêng kiểm từ chối profile ngoài capability.
- [Cleanup](../.maturin/backtest-execution-audit-r45/aud-106/cleanup.json)
  tăng 741.793.792 byte trống. Giữ native45b ELF
  `3e8fb74fcdec545c4148fbb04b7fb47c0d946b6f6a993f188dd46517f71ea8d5`.
  Có thể tái hiện behavior cũ bằng cặp AUD-105. Replay từ trước
  dữ kiện bị ảnh hưởng để tính lại lịch sử. Chưa xác nhận hàng
  đợi thật, chính sách riêng của algo hoặc parity paper/live.

#### AUD-107 · PASS_LOCAL_SCOPED · Bàn giao vòng 45

[Biên nhận](../.maturin/backtest-execution-audit-r45/aud-107/review.json)
trên `2bd8ecea8f7c1226e214131d9bea543f633ca479`, tree
`c2898a7334e849be6ff2e18e9000b9b33d9a9235`. Core 1.4.0 local,
native 0.4.6 dev từ AUD-106. Hai [wheel](../.maturin/backtest-execution-audit-r45/aud-107/receipts/artifacts.sha256)
trùng byte, cùng ELF.

- [Wheel trực tiếp](../.maturin/backtest-execution-audit-r45/aud-107/receipts/direct.xml)
  và [wheel từ sdist](../.maturin/backtest-execution-audit-r45/aud-107/receipts/rebuilt.xml)
  mỗi bản đạt cùng 8.417 ID như source. Đối chứng native 0.4.5
  đạt riêng trên cả hai. [Đối chiếu RECORD](../.maturin/backtest-execution-audit-r45/aud-107/receipts/installed-records.json)
  đạt, 899 tệp package khớp source. Trace trùng từng ca, thực gọi
  24 method trong 51 method đã khai báo. Giới hạn theo AUD-106.
- [Cleanup](../.maturin/backtest-execution-audit-r45/aud-107/cleanup.json)
  tăng 443.219.968 byte trống. Cần cài lại để chạy lại.
  CI, push và phát hành dừng.
- Đề xuất vòng 46, chờ duyệt. Q121 kiểm tuổi tham chiếu bid/ask
  của lệnh đuổi giá khi hạn riêng của thuật toán ngắn hơn hạn
  book. Đổi độ trễ nguồn và receipt độc lập, giữ nguyên đường giá.
  OMA đối chiếu amend, partial, post-only, ưu tiên và tiền giữ khi
  giá cũ hết hạn giữa quyết định và thực thi. RI kiểm cả native
  và client qua restore trước và sau từng mốc. Exit cần khớp giá
  tham chiếu, revision, fill, phí, cash và trace trên hai bản cài.

### AUD-108–109 · Vòng 46 · Tuổi tham chiếu và lệnh đuổi giá

Bobby duyệt [đề xuất AUD-107](#aud-107--pass_local_scoped--bàn-giao-vòng-45)
từ `290c520`. [Hợp đồng Q121-10](../docs/upgrades/q121-10/contract-freeze.md)
và [guide](QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-10)
giữ W01/W04, không đổi locus, cadence hay mặc định. AUD-108 cần
oracle độc lập cho hạn BBO riêng, độ trễ, thứ tự giá, amend khi
khớp một phần, cancel, post-only, ưu tiên, phí, tiền giữ và cold
restore. So với bản gốc, sửa sai lệch, kiểm Rust và hồi quy source.
AUD-109 cần hai bản cài cùng ELF, so trace, rollback, cleanup.
Fixture tự dựng, một primus-build, 3 CPU, 8 GiB RAM, đĩa tăng tối
đa 8/2 GiB, giữ 5 GiB và 100.000 inode. Chỉ dọn scratch đã kiểm kê.
CI, push và phát hành dừng.

#### AUD-108 · PASS_LOCAL_SCOPED · Tuổi giá tại quyết định

[Fixture](../tests/q12116/test_algorithm_depth_age.py) so trực tiếp
với [vòng 45](../.maturin/backtest-execution-audit-r46/aud-108/receipts/baseline1.xml).
204/309 biến thể trượt. Theo [assertion đầu](../.maturin/backtest-execution-audit-r46/aud-108/receipts/first-failures.json),
68 lệch fill, 10 lệch số dư và 126 lệch tuổi trong trace. Các ca
dùng chung một lỗi. Bản cũ tính tuổi theo lúc khả dụng thay vì
lúc quan sát khi hạn tham chiếu chặt hơn hạn book.

- Q121 W01/W04, `CarrySessionV1` đưa đúng book của từng actor
  vào `decide_on_book`. `resolve_reference` tra clock của mức giá
  đã chọn, giữ rank và giờ khả dụng. Kiểm trước, đúng và sau hạn,
  cả bid/ask, rank 1/2, BBO, chase và slicing. Trace thành công
  giữ `source_known_at`, ghi `quote_age_ns` tính từ lúc quan sát.
  Hạn kiểm tại lúc resolve, giá đã chốt được giữ trong lúc truyền.
  Rust kiểm cả tuổi vượt miền i64 và hạn bằng 0.
- OMA, [ví dụ](../docs/upgrades/q121-10/policy_examples.md#reference-age-and-cancel-latency)
  client đặt mua 5 lot ở 99. Bid mới 100 quan sát ở 3, khả dụng
  ở 6, hạn 3 ns. Tại 7 phải yêu cầu hủy. Fill ở 3 và 8 mỗi lần
  một lot ở 99, phí mỗi lần 1. Hủy hiệu lực ở 9. Tại 10, bản cũ
  mua thêm một lot ở 100, còn 19.497 khả dụng và giữ 202. Bản sửa
  giữ hai lot, còn 19.800 khả dụng và giữ 0. Khi bid quan sát ở 4,
  amend hợp lệ. Nếu chéo lúc đến, post-only bị từ chối và lệnh
  cũ vẫn giữ ưu tiên.
- RI so lệnh, revision, report, phí, số dư và trace sau cold restore
  tại 7 mốc, cả native và client. [309 ca mới](../.maturin/backtest-execution-audit-r46/aud-108/receipts/risk-native46.xml)
  đạt. [Source](../.maturin/backtest-execution-audit-r46/aud-108/review.json)
  đạt 9.165 ID gồm đủ 8.417 ID vòng trước và 439 ca có sẵn bổ sung.
  Rust 1.261 cộng 12 ca riêng, Clippy, rustfmt, Ruff đạt. Phép thử
  từ chối profile trên native 0.4.5 chạy riêng đạt.
- [Cleanup](../.maturin/backtest-execution-audit-r46/aud-108/cleanup.json)
  tăng 704.905.216 byte trống. Giữ native46 dev ELF
  `5a616961293b18bf01f691276d7c4115db946aa9a7548839714d62042ace7a8c`.
  Rollback bằng cặp AUD-107 để tái hiện lịch sử. Muốn tính lại phải
  replay từ trước quyết định bị ảnh hưởng. API Rust độc lập chỉ có
  một clock vẫn coi quan sát trùng lúc khả dụng. Mô hình latency,
  hàng đợi và policy trong fixture chưa chứng nhận venue hay paper/live.

#### AUD-109 · PASS_LOCAL_SCOPED · Bàn giao vòng 46

[Biên nhận](../.maturin/backtest-execution-audit-r46/aud-109/review.json)
trên `90cc6098161ab39b5644794f32fb45fc5b1d80d6`, tree
`0a8f4294a5ccc3b98f3af32b1346b9e83475ef63`. Core 1.4.0 local,
native 0.4.6 dev từ AUD-108. [Hai wheel và sdist](../.maturin/backtest-execution-audit-r46/aud-109/receipts/artifacts.sha256)
đã ghim. Hai wheel trùng byte, dùng cùng ELF.

- [Wheel trực tiếp](../.maturin/backtest-execution-audit-r46/aud-109/receipts/direct.xml)
  và [wheel từ sdist](../.maturin/backtest-execution-audit-r46/aud-109/receipts/rebuilt.xml)
  đạt cùng 9.165 ID như source, mỗi bản gồm 309 ca mới và 8.856
  hồi quy. Phép thử native 0.4.5 đạt riêng trên cả hai.
  [Đối chiếu tệp cài](../.maturin/backtest-execution-audit-r46/aud-109/receipts/installed-records.json)
  đạt 903 mục core và 5 mục native. 899 tệp package trùng source.
  Trace gọi API khớp từng ca, thực gọi 24 trong 51 method khai báo.
- [Cleanup](../.maturin/backtest-execution-audit-r46/aud-109/cleanup.json)
  tăng 443.105.280 byte trống. Cần cài lại trước khi chạy lại.
  Giữ giới hạn AUD-108. CI, push và phát hành dừng.
- Đề xuất vòng 47, chờ duyệt. Q121 kiểm ACK lệnh con, fill và
  báo cáo amend/cancel đến sát nhịp phát lệnh kế tiếp của chase và
  TWAP. OMA kiểm tổng lượng đã khớp, còn treo, đang hủy và có thể
  phát tiếp để phát hiện dùng lại vốn hoặc vượt lượng mục tiêu.
  RI so actual và known khi ngắt phiên giữa posting và receipt.
  Exit cần đối chiếu từng revision, thứ tự fill, phí, reserve,
  cash và lượng chưa thực hiện trên hai bản cài.

### AUD-110–111 · Vòng 47 · Phản hồi muộn và hạn mức lệnh con

Bobby duyệt [đề xuất AUD-109](#aud-109--pass_local_scoped--bàn-giao-vòng-46)
từ `23523f3`. [Q121-10 W04/W05](QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-10)
và [hợp đồng](../docs/upgrades/q121-10/contract-freeze.md) giữ một
financial owner. AUD-110 kiểm chase, TWAP khi ACK, amend, fill và
cancel đến sát cadence hoặc deadline. Tách actual khỏi known, đối
chiếu từng revision, commitment, lượng còn lại, phí, cash và reserve
qua restore. Dùng fixture tổng hợp trên route hiện có, so với bản cũ,
sửa lỗi tái hiện, kiểm Rust và source. AUD-111 kiểm hai bản cài,
trace, rollback và cleanup. Một primus-build, 3 CPU, RAM 8 GiB, đĩa
tăng 8/2 GiB, giữ 5 GiB và 100.000 inode. Chỉ dọn scratch đã kiểm kê.
CI, push và phát hành dừng.

#### AUD-110 · PASS_LOCAL_SCOPED · Phản hồi đảo thứ tự

- [Biên nhận](../.maturin/backtest-execution-audit-r47/aud-110/review.json)
  từ `23523f3`. [433 ca](../tests/q12116/test_algorithm_feedback_budget.py)
  trên `event_driven(input_mode="orders", backend="rust", profile="audit",
  accounting_backend="native_currency_v1")`. Q121-10 giữ quyền phát
  lệnh. OMA kiểm phí, reserve, tài sản theo từng fill. RI đọc actual
  và known. Dùng sổ spot tổng hợp, năm lot, phí một đơn vị mỗi fill.
- [Đối chứng cũ](../.maturin/backtest-execution-audit-r47/aud-110/receipts/baseline2.log)
  trượt 96 ca chase và 48 TWAP. Giữ cả lượt baseline1. Trong lượt
  đó 190 ca so trực tiếp ordinal giữa batch và stream dù stream có
  thêm dispatch, ba ca yêu cầu batch nhận phản hồi ngoài horizon.
  Lượt hai so đúng ordinal giữa hai stream, so clock, lệnh, revision,
  fill và tài sản với batch, đọc prefix bằng phiên chưa finalize.
- Chase nhận kết quả amend muộn sau partial t8, bỏ hủy ở t12 và
  khớp thêm t17. Khi amend được chấp nhận t7, nhận t9, sau sửa
  chỉ mua một lot ở 100, quote khả dụng 19.899, giữ 0 thay vì
  19.495 và giữ 303. Nếu nhận t13 thì gửi hủy t13, hiệu lực t15,
  vẫn có rủi ro khớp trong thời gian truyền. Có kiểm từ chối amend,
  retry, trùng thời điểm, khớp hết và cả hai locus.
- TWAP đã mua hai lot nhưng ghi một lot chờ hủy sau khi nhận từ
  chối. Phải giữ một lot working, 101 phong tỏa và 19.697 khả dụng.
  Kiểm incremental và cumulative, trước và sau deadline. Giữ lý do
  dừng đầu tiên. [Hợp đồng phản hồi](../docs/upgrades/q121-10/policy_examples.md#feedback-ordering)
  tách phản hồi đúng command khỏi snapshot lượng. Rust kiểm revision
  sai, retry trùng và phản hồi khác command. Không đổi ABI, schema
  checkpoint, quyền ghi sổ hay clock nhận.
- Source 9.598/9.598 trên 111 module gồm đủ 9.165 ID cũ. 380 seed
  riêng có cùng phân bố lý do dừng và đạt bất biến tiền, lượng trên
  hai bản. Rust 1.263 cộng 12 riêng, Clippy, rustfmt và Ruff đạt.
  Native 0.4.5 từ chối profile theo đối chứng riêng.
  ELF dev `0684bdd25c293113740bbfecfbb73c7d81f41b6d1046b06fc1eff2f597248ac0`.
- [Cleanup](../.maturin/backtest-execution-audit-r47/aud-110/cleanup.json)
  tăng 706.674.688 byte trống. Giữ cặp AUD-109 để tái hiện lịch sử.
  Tính lại từ trước phản hồi bị bỏ qua vì checkpoint sau đó có thể
  đã chứa fill thừa. Không suy ra parity venue, hàng đợi thực, giới
  hạn theo quote hay mọi tổ hợp nhiều alpha. Sang AUD-111.

#### AUD-111 · PASS_LOCAL_SCOPED · Bàn giao vòng 47

[Biên nhận installed](../.maturin/backtest-execution-audit-r47/aud-111/review.json)
trên `fa0ebe2fb6e15d0acc7ad914b1fdce359e2d8598`, tree
`5aca954c271212a72c2328f5558b21e9ab63f107`. Wheel trực tiếp và wheel
dựng từ sdist trùng SHA-256
`67bb05639615a0159cd57d7da93844911f70e9e27d2a5abfea96e608e15ab995`,
cùng ELF AUD-110. Mỗi bản đạt 9.598 ID gồm 433 mới và 9.165 hồi quy.
Trace gọi method khớp từng ca. [Kiểm RECORD](../.maturin/backtest-execution-audit-r47/aud-111/receipts/installed-records.json)
đạt 903 mục core và 5 native mỗi vai trò. 899 tệp package khớp
source. Thực gọi 24 trong 51 method công bố. Đối chứng native 0.4.5
đạt riêng từng bản. Giữ giới hạn và cách tính lại của AUD-110.
[Cleanup](../.maturin/backtest-execution-audit-r47/aud-111/cleanup.json)
tăng 415.096.832 byte trống. Giữ artifact và log, cài mới khi chạy lại.
CI, push và phát hành dừng.

Đề xuất vòng 48 kiểm lệnh con có hạn mức bằng đồng quote. So số
tiền thực chi, phí tối thiểu trên từng fill, phần dư dưới một lot,
thay đổi giá và phản hồi trễ qua restore. Phân biệt budget đã gồm
phí với budget chỉ tính notional. Chờ Bobby duyệt.

### AUD-112–113 · Vòng 48 · Hạn mức quote của lệnh con

Bobby duyệt từ AUD-111 `3420bc0`. Theo
[Q121-08 W02/W03](QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-08)
và [Q121-10 W04/W05](../docs/upgrades/q121-10/contract-freeze.md),
kiểm chase, TWAP, nhiều lệnh tranh vốn, fee-inclusive và notional,
thay đổi giá, minimum fee mỗi fill, lượng dư, cancel trễ và restore.
Tính tiền bằng số nguyên độc lập trên fixture tổng hợp. AUD-112 cần
đối chứng trước sửa, kiểm lại sau sửa, source, Rust và rollback.
AUD-113 đối chiếu hai bản cài cùng ELF, ID, trace và RECORD. Mỗi lượt
một primus-build, 3 CPU, 8 GiB RAM, đĩa tăng 8/2 GiB, giữ 5 GiB và
100.000 inode. Dọn scratch đã kiểm kê, giữ artifact, dữ liệu và log.
CI, push và phát hành dừng.

#### AUD-112 · PASS_LOCAL_SCOPED · Giới hạn lot theo lệnh

- [Biên nhận](../.maturin/backtest-execution-audit-r48/aud-112/review.json)
  từ `3420bc0`. Cùng [316 ca](../tests/q12116/test_algorithm_quote_commitments.py)
  trên event-driven orders, Rust native currency, spot BUY GTC tổng hợp.
  [Đối chứng](../.maturin/backtest-execution-audit-r48/aud-112/receipts/baseline2.log)
  trượt 144 trường hợp thanh khoản chia nhỏ, 64 chase sửa giá,
  60 TWAP và 24 tranh vốn. 24 ca sát biên phí đạt trên cả hai bản.
  Giữ log lần đầu. 20 ca kiểm TWAP ban đầu quên hai lệnh hủy cần
  gửi tại 12 và 24 khi client đã nhận ACK nhưng chưa biết fill cuối
  tới 14 và 26. Đã sửa oracle, chạy lại trên cả hai ELF.
- Q121-08 dùng [số lot còn lại](../rust/crates/quantbt-engine/src/account/carry/orders/quantities.rs)
  theo ID qua từng fill và revision. Trước sửa, giới hạn hai lot
  vẫn mua bốn khi chia thanh khoản. Chase mua một ở 100 rồi hai ở
  101. Sau sửa mua đúng một ở mỗi giá. OMA kiểm một lot ở 100
  cộng phí 1 trên vốn 303. Sau fill đầu, giữ 101, còn 101 cho lệnh
  khác. Thiếu đúng một đơn vị phải từ chối lệnh khác. Đạt trần
  thì ngừng khớp và giải phóng hold cho dư lượng GTC. Giữ kiểm
  FOK độc lập với trần theo [hợp đồng](../docs/upgrades/q121-16/DEPTH_QUOTE_FOK_RESIDUAL_REPORT.md).
- Q121-10 giữ nguyên mục tiêu cha. TWAP chỉ chuyển phần quote còn
  lại sang ID mới theo cadence và feedback. RI đối chiếu actual và
  known, fill ID, phí, cash, NAV, command và trace qua cold restore.
  [480 seed](../.maturin/backtest-execution-audit-r48/aud-112/receipts/property-native48.log)
  riêng cho hai mode phí và hai mode báo cáo, 32 lần restore.
  [Hướng dẫn dùng](../docs/upgrades/q121-10/policy_examples.md#quote-budgets-and-lot-caps).
- [Checkpoint vòng 47](../.maturin/backtest-execution-audit-r48/aud-112/receipts/packet-native48.log)
  tiếp tục được một prefix hợp lệ. Hai prefix đã chạm trần mà còn
  working hoặc đã vượt trần bị chặn. Không đổi schema. Với lịch sử
  đã thay definition, không lấy trần mới xét ngược lệnh terminal.
  Checkpoint cũ dưới trần vẫn có thể giữ thừa tiền. Q121 cần replay
  trước partial đầu để tính lại. Giữ AUD-111 nếu cần tái hiện bản cũ.
- Source 10.005/10.005 gồm đủ 9.598 ID cũ, 91 ca FOK, eligibility và
  phí lệnh cạnh tranh, 316 mới. Rust 1.264 cộng 12 đối chứng riêng,
  Clippy, rustfmt, Ruff, rollback từ chối profile trên 0.4.5 đạt.
  ELF dev `e418c0f54f7ad72cc7c5270ec2c4c2b28cd35bf97a35a3aae3f980d9e143ed16`.
  [Cleanup](../.maturin/backtest-execution-audit-r48/aud-112/cleanup.json)
  tăng 708.218.880 byte trống. Chưa suy rộng sang phí bằng tài sản
  khác, thay quy tắc sàn trong phiên hoặc parity venue. Sang AUD-113.

#### AUD-113 · PASS_LOCAL_SCOPED · Bàn giao vòng 48

[Biên nhận installed](../.maturin/backtest-execution-audit-r48/aud-113/review.json)
trên `a8c3aa63c4cc2e3bb9c53352c0f8997fc0715911`, tree
`03d75ff609c657702e32d815f42409ab53b3407f`. Wheel trực tiếp và
wheel dựng từ sdist trùng SHA-256
`78fb1f4e335f7ae7f5f0ab43a58cda91fa3c4a22a21a830af3af8da3c55d2b7e`
và dùng cùng ELF AUD-112. Mỗi bản đạt 10.005 ID gồm 316 mới và 9.689
hồi quy. Trace gọi method khớp từng ca. [Kiểm RECORD](../.maturin/backtest-execution-audit-r48/aud-113/receipts/installed-records.json)
đạt 903 mục core và 5 native mỗi vai trò, 899 tệp package khớp
source. Thực gọi 24 trong 51 method công bố. Đối chứng native 0.4.5
đạt riêng trên cả hai bản. Giữ giới hạn và rollback AUD-112.
[Cleanup](../.maturin/backtest-execution-audit-r48/aud-113/cleanup.json)
tăng 446.103.552 byte trống, giữ log và artifact. Cài mới khi chạy lại.
CI, push và phát hành dừng.

Đề xuất vòng 49 kiểm lệnh mua bị trừ phí bằng base và tài sản thứ ba,
số dư ròng có thể bán lại, mức phí tối thiểu, rebate và chuyển bậc
phí giữa hai lần khớp. Q121 so posting và restore, OMA kiểm reserve
và sell reduce-only, RI so receipt với tài sản thực nhận. Giữ từ
chối tường minh với profile không hỗ trợ. Chờ Bobby duyệt.

### AUD-114–115 · Vòng 49 · Phí và quyền bán lượng ròng

Bobby duyệt từ AUD-113 `843832b`. Giữ [chủ thể tài chính Q121-08](../docs/upgrades/q121-08/effective-rule-contract.md)
và [ưu tiên Q121-09](../docs/upgrades/q121-09/queue_latency_limits.md#maker-priority-across-fee-tiers).
AUD-114 kiểm phí base, quote, đồng thứ ba, rebate và thay đổi bậc
phí qua partial. So số dư thực nhận, bán reduce-only, tranh inventory,
reserve, clock và restore. Dùng fixture tổng hợp, oracle nguyên độc lập,
hồi quy funding sát fill, bản gốc và bản sửa, Rust, source. AUD-115
cần so hai bản cài, ELF, ID, trace, RECORD và rollback. Một primus-build,
3 CPU, 8 GiB RAM, đĩa tăng 8/2 GiB, giữ 5 GiB và 100.000 inode. Chỉ
dọn scratch theo kiểm kê, giữ bằng chứng và artifact. CI và phát hành dừng.

#### AUD-114 · PASS_LOCAL_SCOPED · Phí base và hàng chờ spot

Trên `843832b`, hai lot có sẵn cộng bốn lot mua ở 99 cho phép bán
sáu lot ở 101. Không có snapshot lặp thì chỉ bán hai. Lỗi thứ hai
nằm ở admission. Khi mua bảy, trả một base, lệnh bán reduce-only
tám lot IOC bị từ chối dù bán năm và trả thêm một vừa đủ sáu.

Q121-08 và OMA dùng cùng cách tính lượng đủ tài trợ ở admission và
matcher. Giữ số lượng yêu cầu gốc cho FOK, kiểm lại từng mức giá và
giữ reserve bảo thủ khi có thể phát sinh nhiều phí tối thiểu. Khi
dùng lượng giảm do phí để chứng minh an toàn trên nhiều giá, yêu cầu
bước một lot bất biến. Giữ các từ chối về fee tier và phí phụ thuộc
giá chưa có chứng minh. Không nới quyền chi từ nợ, rebate dự kiến
hoặc khoản giữ của lệnh khác. Không đổi RecordedFact hay định dạng
checkpoint.

Q121-09 so sức bán trước và sau lượt quét depth hoặc trade print.
Cập nhật sau khi khép cursor kể cả khi khớp trên mã khác dùng chung
ví. Tăng lượng thì xuống cuối hàng. Lượng không đổi giữ ưu tiên.
Một print đã đủ điều kiện từ trước không được dùng slot mới.
[Quy tắc sử dụng](../docs/endpoint.md#spot-sales-after-fees-on-the-native-order-route)
và [thứ tự](../docs/upgrades/q121-09/queue_latency_limits.md#spot-inventory-and-queue-size)
ghi rõ cần phát lại từ trước mốc thay đổi để so kết quả lịch sử.

[Oracle nguyên](../tests/q12116/test_fee_inventory_rights.py) kiểm
base, quote, đồng thứ ba, rebate, phí tối thiểu, hai bid, tranh ví,
đảo ưu tiên giữa hai account, đổi tier, funding và cold restore qua
các mốc nhận. Giữ các lần thử trước trong log. Fixture 1–3 có giả
định chưa đúng về reserve tách fill, tự khớp và binding mã thứ hai.
Chỉ tính cùng fixture 4 trên hai ELF. [Bản gốc](../.maturin/backtest-execution-audit-r49/aud-114/receipts/baseline4.xml)
sai 133/350 biến thể, [bản sửa](../.maturin/backtest-execution-audit-r49/aud-114/receipts/risk4.xml)
đạt 350/350. [Đối chiếu ID](../.maturin/backtest-execution-audit-r49/aud-114/review.json)
đạt 10.423 ca trên 123 module gồm đủ 10.005 ca AUD-112 và 68 ca
hồi quy bổ sung. Đối chứng native 0.4.5 chạy riêng đạt 1/1. Rust
1.264 và 12 ca riêng, Clippy, Ruff và rustfmt đạt. ELF
`252d5855fd681825da5f9efe6f41b9b6925074596f3f4a2cf2a503f1802a0d0f`.
[Cleanup](../.maturin/backtest-execution-audit-r49/aud-114/cleanup.json)
tăng 706.932.736 byte trống, bảo toàn 407 tệp. Phạm vi là sổ native
và hàng chờ mô phỏng. Chưa chứng nhận thứ hạng thật tại sàn, phí
theo tài khoản thật hoặc mọi tổ hợp correction. Chuyển AUD-115.

#### AUD-115 · PASS_LOCAL_SCOPED · Bàn giao vòng 49

[Hai bản cài](../.maturin/backtest-execution-audit-r49/aud-115/review.json)
trên `d156b023179850cc2920ab6eb3cdc6705e1d22df`, tree
`8a95e3983979c3ee3cf25c5d185f9500e100248b`. Wheel trực tiếp và
wheel dựng từ sdist giống từng byte, SHA-256
`ba3d17a1a0f90b51d068b3635ff9c29090659d60018bf3401679238e66f65d37`.
Mỗi bản dùng ELF AUD-114 và đạt 10.423 ca, gồm 350 ca mới. ID khớp
source, trace hai vai trò giống nhau, đối chứng 0.4.5 riêng đạt cả
hai. [RECORD](../.maturin/backtest-execution-audit-r49/aud-115/receipts/installed-records.json)
khớp 903 mục core và 5 native. 899 tệp package khớp source. Có 24
method được gọi trong 51 method công bố. Giữ giới hạn AUD-114.
[Cleanup](../.maturin/backtest-execution-audit-r49/aud-115/cleanup.json)
tăng 443.453.440 byte trống, giữ 75 tệp. Cần cài mới khi chạy lại.
Chỉ nghiệm thu local. CI, push và phát hành dừng.

Đề xuất vòng 50 kiểm quyền bán đổi khi hủy, giảm lượng hoặc hết hạn
một lệnh khác giữ cùng ví, không có fill mới. Đối chiếu một và hai
mã, partial trước khi hoàn reserve, amend bị từ chối, print đã được
xếp trước và sau khi hoàn, FIFO và cold restore. Q121 giữ sổ và
queue, OMA kiểm quyền chi, RI đối soát clock nhận. Chờ Bobby duyệt.

### AUD-116–117 · Vòng 50 · Hoàn reserve và quyền bán

Bobby duyệt từ AUD-115 `c53d7d9`. [Quyền bán](../docs/endpoint.md#spot-sales-after-fees-on-the-native-order-route),
[thứ tự](../docs/upgrades/q121-09/queue_latency_limits.md#spot-inventory-and-queue-size)
và [phí](../docs/upgrades/q121-08/effective-rule-contract.md#fees-and-committed-volume)
giữ nguyên. AUD-116 kiểm hoàn reserve khi cancel, amend, GTD trên
một hoặc hai mã chung ví, có và không partial, từ chối, cạnh tranh
FIFO, print sát effect, receipt và cold restore. Dựng số dư và lượng
đủ tài trợ từ fixture nguyên. So bản cũ, bản sửa, Rust và hồi quy.
AUD-117 kiểm wheel trực tiếp và từ sdist, ELF, trace, RECORD và rollback.
Một primus-build, 3 CPU, RAM 8 GiB, đĩa tăng 8/2 GiB, dự phòng 5 GiB
và 100.000 inode. Chỉ dọn scratch có kiểm kê. CI và phát hành dừng.

#### AUD-116 · PASS_LOCAL_SCOPED · Quyền bán sau hoàn reserve

Trên `c53d7d9` có hai lỗi trong mô phỏng depth spot. [Probe](../.maturin/backtest-execution-audit-r50/aud-116/receipts/free-native49.log)
có sáu lot, giữ bốn. Sau khi hủy hoặc hết hạn GTD, lệnh thứ hai bán
hai lot ở 101. Thêm snapshot y hệt thì bán sáu. Amend giảm trên cùng
mã đã đúng nhờ lượt quét book kế tiếp, còn amend trên mã khác chung
ví có thể giữ sai lượng. Trong ca tranh FIFO, chỉ thêm IOC không có
giá phù hợp hoặc FOK thiếu depth cũng làm mất ưu tiên dù không khớp.
Hai lot ở 101 chuyển từ lệnh 12 sang 14 của tài khoản khác.

Q121-08 tính biến động ròng của reserve trên cùng financial preview.
Q121-09 chuẩn bị cả hàng chờ của các lệnh bán reduce-only chung tài
khoản và tài sản bị tác động trước khi commit. Chỉ số dư sau khi
release và giữ lại mới có hiệu lực. IOC/FOK đợi kết thúc lượt quét
để đánh giá lại sức bán. Không dùng khoản giữ tạm làm mất ưu tiên.
OMA giữ phí bằng base và chỉ hoàn phần còn lại khi đã khớp một phần.
RI so mốc hiệu lực t7 với receipt t12 và cutoff của trade tới muộn.
Không thay đổi schema checkpoint, API, lịch phí hay lịch sự kiện.
[Hướng dẫn](../docs/endpoint.md#spot-sales-after-fees-on-the-native-order-route)
và [hợp đồng FIFO](../docs/upgrades/q121-09/queue_latency_limits.md#reserve-changes-without-a-fill).

[442 ca mới](../tests/q12116/test_reserve_release_priority.py) dùng
số nguyên cho cash, reserve, lot, phí và NAV. [Bản cũ](../.maturin/backtest-execution-audit-r50/aud-116/receipts/baseline3.xml)
sai 159 biến thể, gồm 80 ca quyền bán, 24 ca lệnh giữ khớp một phần,
18 ca trùng timestamp, 15 ca trade tới muộn, 12 ca giữ tạm và giữ
qua nhiều sự kiện, 10 ca ưu tiên hai tài khoản. [Bản sửa](../.maturin/backtest-execution-audit-r50/aud-116/receipts/risk3.xml)
đạt 442/442. Các lần thử trước giữ riêng, chỉ tính fixture 3 một lần.
[Đối chiếu](../.maturin/backtest-execution-audit-r50/aud-116/review.json)
đạt 10.918 ca source trên 129 module. Đủ 10.423 ID AUD-114, thêm
53 hồi quy depth, grid, halt và hủy sau partial. Native 0.4.5 đạt
đối chứng riêng. Rust 1.264 + 12, Clippy, Ruff, rustfmt đạt. ELF
`07cf1b20da8a016f1df4491819014d2f072b890503b92d6afaaaab2fc4ff4665`.
[Cleanup](../.maturin/backtest-execution-audit-r50/aud-116/cleanup.json)
tăng 707.108.864 byte trống, giữ 403 tệp. Không còn sai lệch đã
tái hiện trong ma trận. Giới hạn là queue mô phỏng, chưa xác nhận
rank sàn, mọi tổ hợp nhiều ví hay điều chỉnh hồi tố. Chuyển AUD-117.

#### AUD-117 · PASS_LOCAL_SCOPED · Bàn giao vòng 50

[Hai bản cài](../.maturin/backtest-execution-audit-r50/aud-117/review.json)
trên `b4158a46588b0d9dae2f3a077e21c3b964a67a05`, tree
`aafe42cd5c4e8681521cf977a04d0b028795854d`. Wheel trực tiếp và
wheel dựng từ sdist trùng từng byte, SHA-256
`16258a9942f9d75015f17389a26e0fe5fd93b565c2e9d4df440d39b299ac1e04`.
Cả hai dùng ELF AUD-116. Mỗi bản đạt 10.918 ca, gồm 442 ca mới.
ID khớp source, trace hai vai trò giống nhau. Native 0.4.5 đạt riêng
trên source và hai bản cài. [Kiểm RECORD](../.maturin/backtest-execution-audit-r50/aud-117/receipts/installed-records.json)
khớp 903 mục core, 5 native, 899 tệp package khớp source. Thực gọi
24/51 method công bố. [Cleanup](../.maturin/backtest-execution-audit-r50/aud-117/cleanup.json)
tăng 443.625.472 byte trống, giữ 75 tệp. Chạy lại cần cài mới.
Giữ giới hạn AUD-116. Chưa chạy CI, push hoặc phát hành.

Đề xuất vòng 51 kiểm nhiều lệnh giành cùng phần tài sản vừa hoàn
trong cùng timestamp. Hoán vị lệnh khác mã, đối chứng GTC, IOC khớp
một phần, FOK, STP và hai giao dịch cùng tick. Q121 kiểm thứ tự,
tổng depth và posting. OMA so quyền chi, RI kiểm thứ tự receipt và
restore. Chưa chứng nhận các tổ hợp này. Chờ Bobby duyệt.

### AUD-118–119 · Vòng 51 · Tranh tài sản cùng timestamp

Bobby duyệt từ AUD-117 `7f8669e`. Theo [hợp đồng hàng chờ](../docs/upgrades/q121-09/queue_latency_limits.md#reserve-changes-without-a-fill)
và [đồng hồ](../docs/execution_validation.md), AUD-118 kiểm một ví,
nhiều lệnh và mã, hoán vị IOC partial, FOK, GTC, hai print cùng tick,
STP trong profile được hỗ trợ. Dựng lại depth, lô, tiền, phí, hold,
thứ tự receipt và cold restore. So bản gốc, sửa lỗi trong phạm vi,
kiểm Rust và source. AUD-119 so hai bản cài, ELF, trace, RECORD và
rollback. Một primus-build, 3 CPU, 8 GiB RAM, đĩa 8/2 GiB tăng thêm,
giữ 5 GiB và 100.000 inode. Chỉ dọn scratch có kiểm kê. CI dừng.

#### AUD-118 · PASS_LOCAL_SCOPED · FIFO khi nhiều mã cùng giữ tạm một ví

Q121-09 tái hiện một lỗi trên `7f8669e`. Sau khi lệnh 10 hoàn bốn
đơn vị, lệnh bán reduce-only 12 được xếp trước 14 ở giá 101. Tại t8,
hai FOK bán hai lô trên hai mã, mỗi mã chỉ có một lô bid. Cả hai
FOK không khớp. Tại t11, print ba lô trừ một lô ngoài, bản cũ cấp
hai lô cho 14. Dời một FOK sang t9 thì 12 khớp. NAV gộp đều 21.002
khi phí bằng 0. Đối chiếu theo từng ví mới thấy sai tài khoản.

[Matcher](../rust/crates/quantbt-engine/src/account/carry/orders/liquidity_queue.rs)
đã tính cả khoản giữ tạm của mã chưa xử lý vào lần thu nhỏ maker
sau khi quét mã đầu. Lúc hoàn lại, maker bị coi là tăng lượng và mất
ưu tiên. Ước lượng FIFO giờ loại ảnh hưởng giữ tạm IOC/FOK theo đúng
account và đồng tiền trên các mã, có trần tồn kho đã thanh toán.
OMA giữ kiểm tra số dư thật khi admission và cấp fill. IOC khớp
một phần vẫn trừ lượng thực và phí. Hủy phần dư GTC làm lượng tăng
vẫn đổi ưu tiên. Không đổi ABI, checkpoint hay public endpoint.
[Hướng dẫn chạy lại](../docs/upgrades/q121-09/queue_latency_limits.md#simultaneous-orders-against-one-wallet).

[482 ca mới](../tests/q12116/test_same_tick_reserve_competition.py)
kiểm hai thứ tự mã, một hoặc hai print, fee, tiền giữ, hai tài khoản,
STP với FOK độc lập, ba alpha dùng chung vốn và restore. RI đối chiếu
effect với receipt. Lượt đầu có 16 ca fixture đặt trần bán quá cao
hoặc bỏ qua dòng vị thế 0. Đã sửa fixture và giữ riêng log đầu.
[Fixture 2 trên vòng 50](../.maturin/backtest-execution-audit-r51/aud-118/receipts/baseline2.xml)
sai 384 biến thể cùng lỗi, [sau sửa](../.maturin/backtest-execution-audit-r51/aud-118/receipts/risk-native51.xml)
đạt 482/482. [Probe ba mã](../.maturin/backtest-execution-audit-r51/aud-118/receipts/triad-native51.log)
đạt 48/48 trên source, tính riêng. Giữ log probe đầu lỗi import.

[Source](../.maturin/backtest-execution-audit-r51/aud-118/review.json)
đạt 11.644 ca trên 135 module, gồm đủ 10.918 ID trước, thêm 244 hồi
quy và 482 ca mới. Native 0.4.5 đạt đối chứng riêng. Rust 1.264 + 12
ca riêng, Clippy, Ruff và rustfmt đạt. ELF
`e1d12538d74ea5c0e01037a71b638258722c15b838d3197941ae78e42280b536`.
[Cleanup](../.maturin/backtest-execution-audit-r51/aud-118/cleanup.json)
tăng 706.637.824 byte trống, giữ 390 tệp. Phạm vi FIFO là spot
depth mô phỏng. STP dùng lệnh thường, ba alpha kiểm linear chung vốn.
Chưa xác nhận rank sàn, mọi tổ hợp STP với reduce-only hay parity
paper/live. Chuyển AUD-119.

#### AUD-119 · PASS_LOCAL_SCOPED · Bàn giao vòng 51

[Hai vai trò cài](../.maturin/backtest-execution-audit-r51/aud-119/review.json)
từ `6645eaaa860737e797fb6f0f125d18f77ee23761`, tree
`0e0d3d2cfd910b8bbf449124721af54e294f7989`. Wheel trực tiếp và
wheel dựng từ sdist trùng từng byte, SHA-256
`6cdf2d253b5479454d412cabc833902286bbd3ba9c959bce202b41b88b4e017e`.
Cùng ELF AUD-118. Mỗi vai trò đạt 11.644 ca, gồm 482 ca mới và
11.162 hồi quy. ID trùng source và trace gọi method khớp giữa hai
bản cài. Kiểm riêng native 0.4.5 đạt trên cả ba vai trò.
[RECORD](../.maturin/backtest-execution-audit-r51/aud-119/receipts/installed-records.json)
khớp 903 mục core, 5 native. 899 tệp package khớp source. Thực gọi
24/51 method công bố. [Cleanup](../.maturin/backtest-execution-audit-r51/aud-119/cleanup.json)
tăng 442.216.448 byte trống, giữ 75 tệp. Chạy lại cần cài mới.
Giữ giới hạn AUD-118. CI, push và phát hành vẫn dừng.

Đề xuất vòng 52 kiểm giao dịch đến muộn được xét đúng lúc một mã
khác đang giữ tạm cùng tài sản. Đổi thứ tự sàn, thời điểm nhận và
lượng print qua biên khả dụng. Q121 kiểm grant, depth và FIFO khi
IOC hoặc FOK thành công hay bị hủy. OMA dựng lại từng ví và phí,
RI đối chiếu receipt qua restore. Chờ Bobby duyệt.

### AUD-120–121 · Vòng 52 · Giao dịch đến muộn khi ví đang bị giữ

Bobby duyệt từ AUD-119 `d9f7176`. Theo [hàng chờ](../docs/upgrades/q121-09/queue_latency_limits.md#delayed-trades-after-a-depth-gap)
và [clock](../docs/execution_validation.md), AUD-120 kiểm print đến
muộn trước, cùng và sau lượt giữ vốn ở mã khác. Đổi thời gian sàn,
nguồn, biên lô, IOC partial, FOK đủ hoặc thiếu, amend/cancel, phí.
So từng tài khoản với oracle số nguyên, cold restore, đối chứng trên
bản trước. Sửa lỗi tái hiện được, chạy Rust và source. AUD-121 kiểm
hai bản cài, ELF, trace, rollback, RECORD. Một primus-build, 3 CPU,
8 GiB RAM. Đĩa tăng tối đa 8/2 GiB, giữ 5 GiB và 100.000 inode,
chỉ thu hồi scratch đã kiểm kê. CI và phát hành dừng.

#### AUD-120 · PASS_LOCAL_SCOPED · Giữ phần dư qua lần giữ tạm

Trên `d9f7176`, maker spot reduce-only 12 có thể bán tám lô ở
101. Print từ t7 đến t8 với bảy lô, trừ một lô ngoài. FOK 15 trên
mã khác đã giữ hai đơn vị. Maker chỉ được khớp sáu, nhưng [bản cũ](../.maturin/backtest-execution-audit-r52/aud-120/receipts/trace-native51.log)
còn ghi `REDUCE_ONLY_REMAINDER_CANCELED`. Khi FOK trượt, hai đơn vị
trở lại ví, lệnh 14 của tài khoản khác lại lấy lượt ở t12. [Đối chứng](../.maturin/backtest-execution-audit-r52/aud-120/receipts/more-native51.log)
cũng ghi `ORDER_NOT_WORKING` khi sửa hoặc hủy lệnh 12 tại t10 trước
lúc nhận báo cáo. Probe đầu có ba input TIF không hợp lệ, giữ log
riêng và đã thay bằng đối chứng không gửi lệnh.

Q121-09 giới hạn grant [trên từng print](../rust/crates/quantbt-engine/src/orders/liquidity_v1/queue/cursor.rs).
Phần chưa tài trợ giữ ưu tiên, lượng print chưa dùng có thể qua
maker hợp lệ tiếp theo. Không dùng lại print cũ sau khi hoàn tiền.
[Depth fill](../rust/crates/quantbt-engine/src/account/carry/orders/depth_fills.rs)
và [matcher](../rust/crates/quantbt-engine/src/account/carry/orders/liquidity_queue.rs)
tách hết quyền chi tạm thời khỏi hết tồn kho thật. Trong ví dụ,
sau FOK trượt, lệnh 12 có thể bán tiếp hai trên print mới. IOC bán
một để lại một. FOK bán cả hai kết thúc phần dư khi xác nhận hết
hàng. OMA kiểm GTC giữ thật, phí base và quote từng ví. RI kiểm
receipt, cutoff và cold restore. Giữ ABI, checkpoint và thứ tự sự kiện.
[Hướng dẫn và giới hạn](../docs/upgrades/q121-09/queue_latency_limits.md#late-print-during-an-immediate-hold).

[526 ca mới](../tests/q12116/test_late_print_reserve_frontier.py).
[Trước sửa](../.maturin/backtest-execution-audit-r52/aud-120/receipts/baseline1.xml)
sai 132 biến thể, gồm 72 ca biên khớp, 24 sửa/hủy, 12 hai print,
12 cutoff, 9 phí base và 3 trạng thái cuối. [Sau sửa](../.maturin/backtest-execution-audit-r52/aud-120/receipts/risk-native52.xml)
đạt 526/526 cùng fixture. [Ba mã](../.maturin/backtest-execution-audit-r52/aud-120/receipts/multiple-native52.log)
đạt 54/54 trên source, tính riêng. [Hồi quy và ca mới](../.maturin/backtest-execution-audit-r52/aud-120/review.json)
đạt 12.589 ca trên 139 module, giữ đủ 11.644 ID trước và thêm
419 hồi quy. Đối chứng native 0.4.5 riêng đạt. Rust 1.264 + 12 ca
riêng, Clippy, Ruff, rustfmt đạt. ELF
`da641aff82d5d98c1cd65139ee5e83b0ed50fcd5f6195e1fc683fad827f60716`.
[Cleanup](../.maturin/backtest-execution-audit-r52/aud-120/cleanup.json)
tăng 707.158.016 byte trống, giữ 384 tệp. Không còn sai lệch tái
hiện trong ma trận. Giới hạn ở spot depth mô phỏng, chưa xác nhận
rank sàn, mọi tổ hợp thay đổi phí hoặc nghĩa vụ nợ trong lúc giữ vốn.
Chuyển AUD-121.

#### AUD-121 · PASS_LOCAL_SCOPED · Bàn giao vòng 52

[Hai vai trò cài](../.maturin/backtest-execution-audit-r52/aud-121/review.json)
từ `28ee52d95eb4684ee6aae5d79b1aba5d689275ca`, tree
`f750c69d73a65c90156ccc434fdd66a5f4a420db`. Wheel trực tiếp và wheel
dựng từ sdist trùng byte, SHA-256
`1c45bb2fe9eaa94d3c951662e7223c690db90bb110fdb408bb1b76377fbb3c78`.
Cùng ELF AUD-120, mỗi bản đạt 12.589 ca gồm 526 ca mới và 12.063
hồi quy. ID trùng source, trace hai bản cài khớp. Đối chứng native
0.4.5 chạy riêng đạt trên source và hai wheel. [RECORD](../.maturin/backtest-execution-audit-r52/aud-121/receipts/installed-records.json)
khớp 903 mục core và 5 native. 899 tệp package khớp source. Thực gọi
24/51 method công bố. [Cleanup](../.maturin/backtest-execution-audit-r52/aud-121/cleanup.json)
tăng 442.826.752 byte trống, giữ 75 tệp. Cần cài mới khi chạy lại.
Giữ giới hạn AUD-120. CI, push và phát hành dừng.

Đề xuất vòng 53 kiểm khi một fill đổi bậc phí trong lúc lệnh khác
giữ tạm cùng tài sản. Q121 kiểm FIFO và số lô qua biên đủ trả phí.
OMA đối chiếu phí tối thiểu, rebate, nợ gốc và lãi. RI so thời điểm
ghi sổ, receipt và restore. Chưa chứng nhận tổ hợp này. Chờ Bobby duyệt.

### AUD-122–123 · Vòng 53 · Phí và tồn kho sau nợ

Bobby duyệt từ AUD-121 `2051ff0`. Theo [bậc phí và FIFO](../docs/upgrades/q121-09/queue_latency_limits.md#maker-priority-across-fee-tiers)
và [quyền bán](../docs/upgrades/q121-09/queue_latency_limits.md#spot-inventory-and-queue-size),
AUD-122 kiểm thay đổi bậc khi nhiều mã giữ cùng tài sản, phí tối
thiểu từng fill, rebate, principal, lãi và cutoff. Oracle độc lập
theo ví, so bản cũ, kiểm cold restore, sửa lỗi tái hiện, Rust và
source. AUD-123 kiểm hai bản cài, ELF, trace, RECORD và rollback.
Một primus-build, 3 CPU, 8 GiB RAM. Đĩa tăng tối đa 8/2 GiB, giữ
5 GiB và 100.000 inode. Chỉ dọn scratch kiểm kê. CI và phát hành dừng.

#### AUD-122 · PASS_LOCAL_SCOPED · Phí và quyền bán sau mỗi fill

Bản `2051ff0` hủy phần dư khi đã bán đủ lượng ban đầu dù rebate
bằng base đã tạo thêm một lô. Với 500 đơn vị/lô, 250.000 đơn vị
sở hữu sau nợ, bán 500 lô ở 101 và nhận lại 500 đơn vị, lệnh có
thể bán một lô trên giao dịch kế khi phí tiếp theo bằng 0. Nếu phí
tối thiểu là 1, cần 501 đơn vị. [Kết quả đối chứng](../.maturin/backtest-execution-audit-r53/aud-122/receipts/baseline3.xml)
bao gồm cả hai hướng sai, hủy sớm và giữ vốn khi không đủ một lô.

* Q121-09 kiểm [depth](../rust/crates/quantbt-engine/src/account/carry/orders/depth_fills.rs)
  và [cơ hội khớp](../rust/crates/quantbt-engine/src/account/carry/orders/fills.rs).
  Grant hiện tại phải trả đủ gốc và phí trước rebate. [Phần dư](../rust/crates/quantbt-engine/src/account/carry/orders/quantities.rs)
  dùng rebate vừa ghi và bậc sau giao dịch để kiểm quyền bán kế tiếp.
* [FIFO](../rust/crates/quantbt-engine/src/account/carry/orders/liquidity_queue.rs)
  tính lại cả khi số dư ròng đứng yên. Lượng tăng xếp sau tài khoản
  đang chờ và độ sâu hiển thị. Khi mã khác đổi bậc phí, maker đã
  xếp hàng chỉ có 100 đơn vị cho lô 100 cộng phí 1 được giải phóng
  100, báo `NO_TRADABLE_REMAINDER` ở t5. Vẫn tính riêng khoản giữ tạm
  của IOC/FOK. OMA so từng ví, principal, lãi, khoản phải trả,
  turnover, phí từng fill và NAV. RI so báo cáo, clock và cold restore.

[630 ca mới](../tests/q12116/test_spot_fee_debt_frontier.py) có 302 biến thể
sai trên bản cũ, gồm 120 rebate, 116 tranh chấp ví, 36 đổi bậc từ
mã khác, 21 FIFO hai tài khoản và 9 ca số dư ròng đứng yên. Lượt
baseline1 so nhầm ordinal nội bộ của batch và stream, giữ log riêng.
So ordinal giữa hai stream, so clock và trạng thái giữa cả ba đường.
Cặp baseline2 và risk-native53 kiểm 600 ca. Baseline3 và [risk3](../.maturin/backtest-execution-audit-r53/aud-122/receipts/risk3.xml)
thêm 30 ca FIFO, cùng fixture3. Sau sửa đạt 630/630.

[Source](../.maturin/backtest-execution-audit-r53/aud-122/review.json)
đạt 13.294 ca trên 143 module, gồm đủ 12.589 ID cũ, 75 hồi quy bổ
sung và 630 ca mới. Đối chứng native 0.4.5 riêng đạt. Rust 1.264
và 12 ca riêng, Clippy, Ruff, rustfmt đạt. ELF
`e1838fa7f2972cc9cdc9c9769ae4fea6de5d0bcd8408fabccd2609f2cf8166b1`.
[Cleanup](../.maturin/backtest-execution-audit-r53/aud-122/cleanup.json)
tăng 708.874.240 byte trống, giữ 402 tệp. Giữ ABI và schema checkpoint.
[Phạm vi](../docs/upgrades/q121-09/queue_latency_limits.md#base-rebates-and-the-next-spot-sale)
là mô hình spot đã khai báo. Chưa xác nhận thứ hạng sàn, lịch phí
riêng theo tài khoản hay mọi tổ hợp đổi nợ khi đang chờ. Chuyển AUD-123.

#### AUD-123 · PASS_LOCAL_SCOPED · Bàn giao vòng 53

[Hai bản cài](../.maturin/backtest-execution-audit-r53/aud-123/review.json)
từ `b41fdadc2794e4333bb59a489878401f247d9d0f`, tree
`29159a011dcd70df9ad598f87e3cc4c998ad7e44`. Mỗi bản đạt 13.294 ca,
gồm 630 mới và 12.664 hồi quy. Trùng ID, trace, 899 tệp package
khớp source. Đối chứng từ chối với native 0.4.5 chạy riêng đạt
trên cả hai bản. Hai core wheel trùng byte, SHA-256
`edd161355bd416a30565e542265d17a196aef0b4463424f7ce57c17fc801d818`,
cùng ELF AUD-122. [RECORD và trace](../.maturin/backtest-execution-audit-r53/aud-123/receipts/installed-records.json)
xác minh 903 mục core và 5 mục native. Có 24/51 phương thức công
khai được gọi. [Cleanup](../.maturin/backtest-execution-audit-r53/aud-123/cleanup.json)
tăng 446.009.344 byte trống, giữ 75 tệp. Cài mới trước khi chạy lại.
Giữ giới hạn AUD-122. CI, push và phát hành vẫn dừng.

Đề xuất vòng 54 kiểm thay đổi nghĩa vụ nợ sau khi lệnh đã vào
hàng chờ. Q121-09 so FIFO và quyền khớp khi lãi phát sinh, trả nợ
hoặc điều chỉnh khoản phải trả giữa hai lần khớp. OMA dựng lại
tồn kho khả dụng từng ví. RI kiểm cutoff, receipt đến muộn và
restore trước và sau từng bút toán. Chờ Bobby duyệt.

### AUD-124–125 · Vòng 54 · Nghĩa vụ nợ sau khi vào hàng chờ

Bobby duyệt từ AUD-123 `16e6d62`. Theo [quyền bán và FIFO](../docs/upgrades/q121-09/queue_latency_limits.md#spot-inventory-and-queue-size),
AUD-124 kiểm lãi, khoản phải trả và trả nợ giữa các lần khớp.
Đối chứng từng ví theo số nguyên, thứ tự hai maker, tiền giữ,
mốc có thể biết và cold restore. So bản trước, sửa gap, kiểm
Rust và source. AUD-125 kiểm hai bản cài với cùng ELF, JUnit,
trace, RECORD và đối chứng native cũ. Một primus-build, 3 CPU,
8 GiB RAM. Đĩa tăng tối đa 8/2 GiB, giữ 5 GiB và 100.000 inode.
Chỉ dọn scratch kiểm kê. CI và phát hành dừng.

#### AUD-124 · PASS_LOCAL_SCOPED · Lãi và khoản phải trả giữa hai lần khớp

[Oracle và kiểm thử](../tests/q12116/test_spot_liability_frontier.py)
chạy quote và depth trên ví có 8 đơn vị tự có, vay 2, bán 2 ở giá
101. Sau khi phát sinh lãi hoặc khoản phải trả 3, bản cũ vẫn giữ
6 dù chỉ còn quyền bán 3. Ví chỉ còn 2 khả dụng nên có thể từ
chối trả 3. Với phí bằng 0, sau khi trả đủ và bán tiếp 3 ở giá
101, ví còn 2, nợ gốc 2, tiền quote và NAV cùng bằng 20.505.

- Q121 dùng [cùng journal](../rust/crates/quantbt-engine/src/account/carry/orders/spot_liabilities.rs)
  để đổi nghĩa vụ và thay phần giữ có thể tài trợ. Trả nợ giảm cả
  tài sản và nghĩa vụ. Tính số có thể trả sau lãi phát sinh cùng event.
- OMA kiểm quyền theo ví, thứ tự lệnh, lot và phí khi tách fill.
  Điều chỉnh trực tiếp khoản phải trả giữ định danh và clock gốc.
  Chặn sửa sai ví, sai revision và làm mất bảo chứng của fill cũ.
- RI kiểm thời điểm công bố, print đến muộn, lệnh hết hạn và
  batch, warm, cold restore. Phần tăng không hưởng lượt khớp trước đó.
  [Phạm vi](../docs/upgrades/q121-09/queue_latency_limits.md#liabilities-between-spot-fills)
  gồm spot reduce-only GTC/GTD mô phỏng. Khi lệnh đã có fill ghi
  nhận từ bên ngoài, bảo toàn phần giữ theo nguồn. Sửa báo cáo
  phải cấp đủ toàn bộ phần còn lại. Không suy ra từ tape tương lai.

[Đối chứng AUD-123](../.maturin/backtest-execution-audit-r54/aud-124/receipts/baseline3.xml)
có 196 biến thể sai giữ vốn hoặc thanh toán và 99 biến thể chưa
hỗ trợ correction. Loại các lần nháp sai oracle, clock và build lỗi.
[Lượt hồi quy đầu](../.maturin/backtest-execution-audit-r54/aud-124/receipts/suiteFinal.log)
phát hiện 6 sai lệch về phần giữ của lệnh có fill ngoài. Tách quyền
theo liên kết bút toán đã commit, chạy lại 40/40 ca báo cáo với kỳ
vọng gốc. [Lượt chốt](../.maturin/backtest-execution-audit-r54/aud-124/review.json)
đạt 399 mới, 13.522 hồi quy trên 151 module, gồm đủ 13.294 ID
vòng trước. Native 0.4.5 đạt 1/1 riêng. Rust 1.264 và 12 ca
đối chứng riêng đạt, Clippy, Ruff và rustfmt đạt trên phạm vi kiểm.
[Cleanup](../.maturin/backtest-execution-audit-r54/aud-124/cleanup.json)
tăng 757.370.880 byte trống, giữ 753 tệp. Chưa mở sửa lãi phái
sinh từ hợp đồng vay hay điều chỉnh thanh toán sản phẩm khác.

#### AUD-125 · PASS_LOCAL_SCOPED · Bàn giao vòng 54

[Hai bản cài](../.maturin/backtest-execution-audit-r54/aud-125/review.json)
từ `140d573aabc8f6436ff4476fd8958e9182d25de5`, tree
`a4185ed57614969dc821ce90d38bfedacfb58f9b`.
Mỗi bản đạt 13.921/13.921 ca với 399 ca mới. Danh sách ID khớp
source. Trace gọi phương thức khớp giữa hai bản. Native 0.4.5
đạt phép kiểm từ chối riêng trên source và từng wheel.

Wheel trực tiếp và wheel dựng từ sdist trùng byte, SHA-256
`f2b2a374c07501836bc8bd80c07748071b713eaca8d33380dfdca57e4ddb0205`.
Cả hai dùng ELF `3c69c20bd4d9cc99e8eed06ab314a369ec5a31f8a5e84f8564908fca47a09c87`.
[Đối chiếu cài đặt](../.maturin/backtest-execution-audit-r54/aud-125/receipts/installed-records.json)
xác minh 903 mục core, 5 mục native và 899 tệp package khớp
source. Thực gọi 25/51 phương thức. Giữ giới hạn AUD-124.

[Cleanup](../.maturin/backtest-execution-audit-r54/aud-125/cleanup.json)
giữ 75 tệp, tăng 446.554.112 byte trống. Thư mục AUD-125 chiếm
tối đa 512.045.056 byte khi kiểm kê trước dọn. Mức thay đổi
2.587.742.208 byte trên toàn ổ dùng chung tính từ đầu pha đến
trước dọn gồm cả hoạt động ngoài thư mục này. Cần cài lại khi chạy
lại. CI, push và phát hành vẫn tạm dừng.

Đề xuất vòng 55 kiểm hai cặp spot cùng dùng một tài sản cơ sở
nhưng khác đồng định giá. Q121 kiểm quyền giữ khi amend hoặc hủy
lệnh ưu tiên trùng thời điểm thay đổi nợ. OMA tính số có thể bán
và phí từng cặp theo số nguyên. RI kiểm thứ tự nhận và khôi phục
ở từng mốc. Chờ Bobby duyệt.

### AUD-126–127 · Vòng 55 · Hai đồng định giá dùng chung tài sản cơ sở

Bobby duyệt từ AUD-125 `dc26a46`. AUD-126 kiểm hai cặp spot có cùng
ví base theo [quyền bán và FIFO](../docs/upgrades/q121-09/queue_latency_limits.md#liabilities-between-spot-fills).
Q121 chốt số giữ, khớp từng phần, amend và cancel khi nợ đổi cùng
clock. OMA dựng ví base và hai ví quote độc lập theo đơn vị nguyên
sau phí. RI kiểm thứ tự công bố và cold restore. Đối chứng trước sửa,
chạy ca mới và hồi quy chịu ảnh hưởng, kiểm Rust khi đổi native.
AUD-127 xác minh hai cài đặt offline cùng ELF, trace, JUnit, RECORD
và đối chứng 0.4.5. Mỗi pha một primus-build, tối đa 3 CPU và 8 GiB
RAM. Đĩa 8/2 GiB, giữ 5 GiB và 100.000 inode. Chỉ dọn scratch đã
kiểm kê. Giữ nguyên các lệnh có báo cáo gốc và phạm vi profile.

#### AUD-126 · PASS_LOCAL_SCOPED · Quyền bán dùng chung hai cặp spot

[Ca tái hiện trên AUD-125](../.maturin/backtest-execution-audit-r55/aud-126/receipts/two-native54c.log)
từ `dc26a46` cho cùng kết quả sai trên quote và depth. Với 8 tự
có và 2 đi vay, cặp A giữ 6, cặp B muốn bán 8. Bản cũ giữ tổng 10.
Sau khi A bán 2 tại 101 và phát sinh khoản phải trả 1, B chạm 103
trước, bán 4 rồi A chỉ bán thêm 1. Đúng ra B bán 1 rồi A bán 4.
Cả hai bán tổng 7. Với phí cố định 1 và 2 theo từng ví và FX bằng
1, NAV sai 21.711 thay vì 21.705. Khi sửa tổng yêu cầu của A
xuống 3, A còn quyền bán 1. Khi hủy A, B được bán 5.

- Q121 sửa [phép tính quyền bán](../rust/crates/quantbt-engine/src/account/native_currency/operations.rs)
  để đồng thời trừ nợ và phần giữ của lệnh khác. Giữ kiểm tra riêng
  trên ghi nhận thực. Thu hẹp phần giữ khi phát sinh nghĩa vụ sau
  khi loại các khoản không có quyền cấp lại. Chỉ khi ước lượng FIFO
  mới loại khóa tạm IOC/FOK trước khi áp cận 0.
- OMA [dựng lại ba ví](../tests/q12116/test_shared_spot_quote_wallets.py)
  theo đơn vị nguyên. Kiểm hai thứ tự chạm giá, bước lot 1/2/3, phí
  base hoặc quote, trả nợ, đổi riêng FX ví thứ hai 0,5/1/2 và
  [lệnh cố định cùng lệnh giảm](../docs/upgrades/q121-09/queue_latency_limits.md#one-base-wallet-and-two-quote-currencies).
- RI kiểm cutoff của giao dịch đến trễ, thời điểm nhận báo cáo, batch,
  warm và cold restore quanh partial fill, edit và khoản phải trả.

[Baseline](../.maturin/backtest-execution-audit-r55/aud-126/receipts/baseline2.xml)
trượt 223/454 biến thể. Lượt dựng fixture đầu chưa gắn mã thứ hai
bị từ chối trước engine, giữ log và loại khỏi kết quả.
[Nghiệm thu](../.maturin/backtest-execution-audit-r55/aud-126/review.json)
đạt 454 mới và toàn bộ 13.921 ID vòng 54 trong 152 module. Đối
chứng native 0.4.5 riêng đạt 1/1. Rust engine và execution đạt
1.264 cùng 12 ca riêng. Clippy, rustfmt, Ruff đạt trong phạm vi.
[Cleanup](../.maturin/backtest-execution-audit-r55/aud-126/cleanup.json)
tăng 708.378.624 byte trống, giữ 390 tệp. Phạm vi là mô phỏng
native spot dùng chung base với hai quote. Quy tắc margin riêng của
venue và độ khớp paper/live vẫn cần bằng chứng riêng theo profile.

#### AUD-127 · PASS_LOCAL_SCOPED · Bàn giao vòng 55

[Hai bản cài](../.maturin/backtest-execution-audit-r55/aud-127/review.json)
từ `0f8f59c49087c1933c938030a9678ace6839701f`, tree
`940afc860833ee1f6a417bd214b8586ea1af6b3b`. Mỗi bản đạt
14.375/14.375 ca, gồm 454 ca mới và toàn bộ ID hồi quy AUD-125.
Nguồn import được kiểm trong từng môi trường. Native 0.4.5 đạt
ca từ chối riêng trên source và từng bản cài.

Wheel trực tiếp và wheel dựng từ sdist trùng byte, SHA-256
`8d7e89c7c29b7aeac5b8dbbf3216389ea083f3ad33abca62fb25e8b0e508bf71`.
Cả hai dùng ELF `7fc2abf66962d9df86e077d855d9b86b526c3a581ed134f0deee6d449b851ff9`.
[Đối chiếu cài đặt](../.maturin/backtest-execution-audit-r55/aud-127/receipts/installed-records.json)
xác minh 903 mục core, 5 mục native, 899 tệp package khớp source.
Trace gọi 25/51 phương thức công khai khớp giữa hai bản. Giữ phạm
vi AUD-126. [Cleanup](../.maturin/backtest-execution-audit-r55/aud-127/cleanup.json)
tăng 443.756.544 byte trống, giữ 75 tệp. Cần cài lại khi chạy lại.
CI, push và phát hành vẫn tạm dừng.

Đề xuất vòng 56 kiểm cùng đồng tiền làm base của cặp này và quote
của cặp khác, ví dụ BTC-USDT và ETH-BTC. Q121 kiểm lệnh bán BTC
cạnh tranh với lệnh mua ETH trả BTC khi khớp từng phần, sửa hoặc
hủy. OMA kiểm tiền khả dụng và phí theo từng ví, RI kiểm receipt
đến trễ và restore. Cần xác nhận cặp thứ hai không thể tiêu khoản
BTC sẽ nhận trong tương lai. Chờ Bobby duyệt.

### AUD-128–129 · Vòng 56 · Một đồng tiền làm base và quote

Bobby duyệt từ AUD-127 `842c724`. Theo [quyền bán cùng ví](../docs/upgrades/q121-09/queue_latency_limits.md#one-base-wallet-and-two-quote-currencies),
AUD-128 kiểm bán BTC và mua ETH bằng BTC trong cùng tài khoản native
spot. Kiểm khớp một phần, phí, sửa và hủy lệnh, thời điểm nhận tiền
và funding từ vị thế thanh toán cùng ví. Đối chiếu sổ từng đồng,
thứ tự lệnh và cold restore. So với bản trước, sửa sai lệch, chạy lại
hồi quy, Rust khi đổi native. AUD-129 kiểm hai bản cài cùng ELF,
JUnit, trace, RECORD và đối chứng 0.4.5. Mỗi pha một primus-build,
3 CPU, 8 GiB RAM, đĩa 8/2 GiB, giữ 5 GiB và 100.000 inode.
Chỉ thu hồi scratch của pha sau khi kiểm hash và tệp đang mở.

#### AUD-128 · PASS_LOCAL_SCOPED · Quyền sử dụng BTC trên hai cặp

Từ `842c724`, chạy [444 ca mới](../tests/q12116/test_spot_base_quote_competition.py)
qua `event_driven` orders, Rust, native_currency_v1, audit, ModelProposal.
[Trước sửa](../.maturin/backtest-execution-audit-r56/aud-128/receipts/baseline3.xml)
trượt 195 biến thể. Q121 ghi nhận hai lỗi ở giao điểm giữa sổ tiền
và lệnh giảm spot đang chờ. Với 12 BTC, bid mua 3 ETH giá 2, sau
khi mua một ETH vẫn giữ 4 BTC cho bid. Khi 3 BTC thực về ví,
quote bán 9 nhưng depth chỉ bán 6. Funding trừ 3 lại có thể làm
phiên dừng dù giảm phần giữ của lệnh bán từ 6 xuống 3 là đủ.

Q121 sửa `spot_liability_plan` và dispatch funding trong `carry/runtime.rs`.
Cập nhật queue theo tiền đã nhận và chênh lệch correction. Đo tác
động ròng của bill và phí bằng preview riêng. Chỉ commit sau khi
kiểm lại toàn lô theo ModelProposal, gồm thay đổi hold trước debit.
Giữ quyền của bid, lệnh đã có fill ghi nhận từ nguồn và phần có ưu
tiên trước. Khi thiếu thật, kiểm nguyên trạng số dư và các khoản giữ.
OMA đối chiếu ba ví, phí, khoản vay và NAV. RI kiểm receipt muộn,
giao dịch cũ, chạy batch, warm và cold ở các điểm cắt.

Giữ cả lần thử đầu. Hai ca bid muộn cần tính một lot đứng trước
trên depth. Print 3/4 khớp 2/3, còn giữ 2/0 BTC. [Kiểm chéo bản đầu](../.maturin/backtest-execution-audit-r56/aud-128/receipts/recheck-native56.xml)
bắt thêm 10 biến thể khi tách phí cùng ví và khi phí ngoài trùng
correlation ID. Chỉ bill do carry sinh có quyền điều chỉnh hold.
[Quy tắc và cách chạy lại](../docs/upgrades/q121-09/queue_latency_limits.md#one-asset-used-as-both-base-and-quote)
giới hạn ở mô phỏng. Phí nhiều ví đồng thời, chuyển ví và thứ tự
thanh lý riêng từng sàn cần đối chứng riêng.

[Biên nhận](../.maturin/backtest-execution-audit-r56/aud-128/review.json)
đạt 444 mới và 14.384 hồi quy, giữ 14.375 ID trước và thêm 9 ca
receipt. Rust 1.264 và 12 ca kiểm riêng đạt, Clippy đạt. Đối chứng
native 0.4.5 chạy riêng đạt 1/1. [Cleanup](../.maturin/backtest-execution-audit-r56/aud-128/cleanup.json)
tăng 743.653.376 byte trống, giữ 724 tệp. AUD-129 kiểm hai bản cài.

#### AUD-129 · PASS_LOCAL_SCOPED · Bàn giao vòng 56

[Nghiệm thu hai bản cài](../.maturin/backtest-execution-audit-r56/aud-129/review.json)
từ `05b9487b83f23d28aa0b9be11839fdda14413a6f`, tree
`2bad4c3a2b5f4b1c93f1547220cde4747672400c`. CPython 3.12, core
1.4.0 trực tiếp và dựng lại từ sdist giống nhau từng byte, cùng native
0.4.6 ELF `d2e840c28c00e81c85adbffd66b56266530efacc65cb2cb2cf6476d6a90b9fcd`.
Mỗi bản đạt 14.828 ca gồm 444 mới và 14.384 hồi quy, khớp ID với
source, trace hai bản cài trùng nhau. Đối chứng riêng 0.4.5 đạt
trên từng bản. [RECORD và phương thức](../.maturin/backtest-execution-audit-r56/aud-129/receipts/installed-records.json)
khớp 903 mục core, 5 mục native, 899 tệp package khớp source.
Thực gọi 25/51 phương thức. Giữ giới hạn AUD-128.
[Cleanup](../.maturin/backtest-execution-audit-r56/aud-129/cleanup.json)
tăng 444.166.144 byte trống, giữ 75 tệp. Cần cài lại trước khi chạy
lại. CI, push và phát hành vẫn tạm dừng.

Đề xuất vòng 57 kiểm phí và hoàn phí bằng đồng thứ ba khi nhiều
lệnh dùng chung ví phí. Q121 kiểm tranh chấp vốn giữa hai sổ lệnh,
OMA đối chiếu từng ví và NAV khi tách khoản phí, RI kiểm sửa bill,
receipt muộn và restore. Exit cần đối chứng từ chối nguyên lô nếu
thiếu tiền thật và không chi trước rebate. Chờ Bobby duyệt.

### AUD-130–131 · Vòng 57 · Ví phí dùng chung

Bobby duyệt từ AUD-129 `e6ce389`. Giữ [quy tắc hoàn phí](../docs/upgrades/q121-09/queue_latency_limits.md#base-rebates-and-the-next-spot-sale)
và [quyền sử dụng ví](../docs/upgrades/q121-09/queue_latency_limits.md#one-asset-used-as-both-base-and-quote).
AUD-130 kiểm native orders, phí cùng đồng thứ ba trên hai sổ spot,
maker rebate, taker fee, partial, sửa và hủy, bill funding và correction.
Q121 kiểm quyền chi và tính nguyên tử, OMA dựng lại từng ví, phí và NAV,
RI kiểm clock nhận và khôi phục. Đối chứng thiếu tiền và sử dụng rebate
quá sớm. Giữ baseline, sửa sai lệch tái hiện được, chạy hồi quy và Rust
khi thay native. AUD-131 kiểm hai bản cài cùng ELF, JUnit, RECORD và
đối chứng native 0.4.5. Một primus-build, 3 CPU, 8 GiB RAM, đĩa 8/2 GiB,
giữ 5 GiB và 100.000 inode. Chỉ thu hồi scratch từng pha sau kiểm hash
và tệp mở. CI, push và phát hành dừng.

#### AUD-130 · PASS_LOCAL_SCOPED · Kiểm từng ví trên cùng bill

Từ `e6ce389`, chạy [324 ca mới](../tests/q12116/test_shared_fee_currency.py)
trên `event_driven` orders, native_currency_v1, Rust, audit, ModelProposal.
[Baseline](../.maturin/backtest-execution-audit-r57/aud-130/receipts/baseline2.xml)
trượt 115 biến thể. Có 94 ca báo thiếu tiền khi thanh toán hoặc
sửa bill và 21 ca sai lượng hoặc thứ tự khớp. Với funding BTC và
phí ETH, khi 9 ETH đang dành cho lệnh bán giảm vị thế, thu 2 ETH
làm dừng phiên. Hoàn 2 ETH cho phép quote bán 11 nhưng depth bán
9, có thể dùng cả giao dịch trước lúc hoàn phí.

Q121 sửa `spot_liability_plan` trên sổ native hiện hữu. Khi có bill
funding, tính riêng ngân sách của từng cặp tài khoản và đồng tiền
theo cả khoản chính, phí và hoàn phí, kể cả khi khoản chính bằng 0.
Giữ thứ tự ưu tiên, giữ nguyên các khoản dành cho lệnh thường và
lệnh có fill từ nguồn. Kiểm lại cả lô theo ModelProposal và cập nhật
queue trên trạng thái cuối. Mỗi lệnh tăng lượng phải chờ giao dịch
đủ điều kiện mới. OMA đối chiếu USD, BTC, ETH và token phí bằng
số nguyên, FX cố định và NAV. RI kiểm receipt, sửa bill, batch,
warm và cold restore. Không đổi ABI hoặc endpoint.

[Quy tắc](../docs/upgrades/q121-09/queue_latency_limits.md#shared-fee-currency-across-spot-books)
gồm dự phòng phí theo lần khớp, partial, amend, cancel, maker rebate,
taker IOC/FOK. Khi cả 21 token còn lại đang bị giữ và giảm lệnh ETH
giải phóng 2, thu 2 đạt, thu 3 bị từ chối. Với khoản thiếu lớn,
đối chiếu cả journal và khoản giữ trước lỗi. Phạm vi dùng phí khai
báo. OMA giữ riêng điều kiện venue cho chiết khấu và tự đổi tiền.

[Nghiệm thu](../.maturin/backtest-execution-audit-r57/aud-130/review.json)
đạt 324 mới và 14.828 hồi quy, 155 module. Rust 1.264 và 12 ca
kiểm riêng đạt, Clippy đạt, đối chứng 0.4.5 đạt 1/1.
[Cleanup](../.maturin/backtest-execution-audit-r57/aud-130/cleanup.json)
tăng 709.869.568 byte trống và giữ 384 tệp. AUD-131 kiểm hai bản cài.

#### AUD-131 · PASS_LOCAL_SCOPED · Bàn giao vòng 57

[Nghiệm thu](../.maturin/backtest-execution-audit-r57/aud-131/review.json)
từ `fb61c94bb6dfccfe3d022e47327b3f85afc2753e`, tree
`c28255afe4637ea400c391eb4c6b15b3c46312b6`. CPython 3.12,
core 1.4.0 trực tiếp và dựng từ sdist trùng byte. Cùng native
0.4.6 ELF `a072851a216ea40f6c4d60c43fbf10341db0db80db21ea83206923b3fa5bd560`.
Mỗi bản đạt 15.152 ca, gồm 324 mới và 14.828 hồi quy, cùng ID với
source, trace giữa hai bản trùng nhau. Đối chứng 0.4.5 riêng đạt
trên mỗi bản. [RECORD và phương thức](../.maturin/backtest-execution-audit-r57/aud-131/receipts/installed-records.json)
khớp 903 mục core, 5 mục native, 899 tệp package khớp source.
Thực gọi 25/51 phương thức. Giữ giới hạn AUD-130.
[Cleanup](../.maturin/backtest-execution-audit-r57/aud-131/cleanup.json)
tăng 446.775.296 byte trống, giữ 75 tệp. Cần cài lại trước khi chạy
lại. CI, push và phát hành dừng.

Đề xuất vòng 58 kiểm tiền bị khóa, mở khóa, chuyển giữa tài khoản và
hoàn tiền khi lệnh đang chờ. Q121 kiểm quyền chi ở từng bước và
queue sau khi tiền đến. OMA đối chiếu số dư bên gửi, đang chuyển và
bên nhận. RI kiểm giao dịch cũ đến trễ, receipt và restore. Exit cần
chứng minh không chi hai lần, không khớp trước khi tiền đến và không
mất vốn khi hoàn trả. Chờ Bobby duyệt.

### AUD-132–133 · Vòng 58 · Khóa và chuyển vốn khi có lệnh chờ

Bobby duyệt từ AUD-131 `17d6bc5`. Theo [hợp đồng vốn](../docs/upgrades/q121-04/financial_operation_spec.md#transfers-and-corrections)
và [quyền sử dụng ví](../docs/upgrades/q121-09/queue_latency_limits.md#one-asset-used-as-both-base-and-quote),
AUD-132 kiểm native orders với khóa, mở khóa, chuyển vốn cùng đồng
tiền, chuyển một phần, từ chối, hoàn trả, phí và funding. Q121 kiểm
lệnh GTC, quyền chi, queue và tính nguyên tử. OMA đối chiếu tiền
bên gửi, bên nhận, khoản đang chuyển và tổng NAV. RI kiểm giao dịch
cũ đến trễ, receipt và restore. Exit cần chặn chi trùng và khớp sớm,
giữ vốn khi hoàn, sửa lỗi tái hiện được, kiểm lại các route liên quan.
AUD-133 kiểm hai bản cài, JUnit, RECORD, ELF và đối chứng 0.4.5.
Mỗi pha một primus-build, 3 CPU, 8 GiB RAM, đĩa 8/2 GiB, giữ 5 GiB và
100.000 inode. Chỉ dọn scratch từng pha sau kiểm hash và tệp mở.
CI, push và phát hành vẫn dừng.

#### AUD-132 · PASS_LOCAL_SCOPED · Vốn khả dụng và hàng đợi

Từ `17d6bc5`, [314 ca mới](../tests/q12116/test_working_spot_transfers.py)
trên `event_driven` orders, native_currency_v1, Rust, audit, ModelProposal.
[Baseline](../.maturin/backtest-execution-audit-r58/aud-132/receipts/baseline2.xml)
trượt 126 biến thể. Khi mở khóa 3 sau partial, quote bán được 5
nhưng depth chỉ bán 2. Khi nhận 3 từ tài khoản khác, quote bán
được 9, depth chỉ bán 6. Hàng đợi còn có thể dùng giao dịch xảy ra
trước khi lượng tăng có hiệu lực. Probe phụ về phí lần đầu thiếu
import. [Chạy lại](../.maturin/backtest-execution-audit-r58/aud-132/receipts/limits-native57.log)
giữ phí đã khai báo kể cả khi yêu cầu bị từ chối.

Q121 sửa `spot_liability_plan` để kiểm cả lô khóa hoặc chuyển vốn
và phí trước khi thay đổi hold, đối chiếu đúng tài khoản theo claim.
Khi tăng lượng bán, áp dụng lại quy tắc vào cuối hàng đợi theo lúc
tiền khả dụng. OMA dựng tổng vốn, khoản đang chuyển và phí bằng
số nguyên. Chỉ phần ghi có đổi chủ, hoàn trả chỉ khôi phục phần còn
lại. Kiểm từ chối vượt claim, cấm rút, phí vượt tiền rảnh và funding
trước hoặc sau chuyển. RI đối chiếu receipt trễ, batch, warm, cold.
[Hướng dẫn sử dụng](../docs/upgrades/q121-09/queue_latency_limits.md#working-orders-during-locks-and-transfers)
giữ phí thực khai báo của hợp đồng hiện hành. Chuyển nội bộ cùng
đồng tiền 1:1, chưa suy rộng sang chuyển đổi FX hoặc thời gian
xác nhận mạng thực. OMA giữ riêng các điều kiện venue đó.

[Nghiệm thu](../.maturin/backtest-execution-audit-r58/aud-132/review.json)
đạt 314 mới, 15.164 hồi quy gồm 15.152 ID vòng 57 và 12 ca liên quan
transfer, FX và receipt. Rust 1.264 và 12 ca riêng, Clippy, đối chứng
native 0.4.5 đạt. [Cleanup](../.maturin/backtest-execution-audit-r58/aud-132/cleanup.json)
tăng 709.484.544 byte trống và giữ 386 tệp. AUD-133 kiểm hai bản cài.

#### AUD-133 · PASS_LOCAL_SCOPED · Bàn giao vòng 58

[Nghiệm thu](../.maturin/backtest-execution-audit-r58/aud-133/review.json)
từ `040229135a3a4262ea548494c330e4d016450b5d`, tree
`dd85c0c6c33d62952443594a51f0a0f44ab8480e`. CPython 3.12,
core 1.4.0 trực tiếp và dựng từ sdist giống nhau từng byte. Cùng native
0.4.6 ELF `ab53554b43751388e761af74290621ca35576700d48b10ea1dcab00aac112728`.
Mỗi bản đạt 15.478 ca, gồm 314 mới và 15.164 hồi quy, cùng ID với
source, trace giữa hai bản trùng nhau. Đối chứng 0.4.5 riêng đạt
trên mỗi bản. [RECORD và phương thức](../.maturin/backtest-execution-audit-r58/aud-133/receipts/installed-records.json)
khớp 903 mục core, 5 mục native, 899 tệp package khớp source.
Thực gọi 25/51 phương thức. Giữ giới hạn AUD-132.
[Cleanup](../.maturin/backtest-execution-audit-r58/aud-133/cleanup.json)
tăng 443.310.080 byte trống, giữ 75 tệp. Cần cài lại trước khi chạy
lại. CI, push và phát hành dừng.

Đề xuất vòng 59 kiểm nhiều khoản chuyển cùng đồng tiền theo hai chiều
A → B và B → A. Đan xen ghi có một phần, hoàn trả và khớp lệnh
tại cùng timestamp. Q121 kiểm thứ tự sử dụng vốn và thanh khoản,
OMA dựng lại số dư từng ví, phí và phần còn lại theo từng mã chuyển.
RI kiểm receipt trễ và restore giữa từng bước. Exit cần chứng minh
không hoàn nhầm khoản, không chi trùng và không đổi thứ tự hàng đợi
của tài khoản không liên quan. Chờ Bobby duyệt.

### AUD-134–135 · Vòng 59 · Nhiều khoản chuyển hai chiều

Bobby duyệt từ AUD-133 `84113ef`. Giữ [quyền sở hữu](../docs/upgrades/q121-04/financial_operation_spec.md#transfers-and-corrections)
và [quy tắc hàng đợi](../docs/upgrades/q121-09/queue_latency_limits.md#working-orders-during-locks-and-transfers).
AUD-134 kiểm nhiều mã chuyển cùng đồng tiền A ↔ B, ghi có một phần,
hoàn trả, giao dịch cùng mốc và đến muộn, tranh thanh khoản, lặp sự
kiện và restore. Q121 kiểm thứ tự và quyền chi, OMA dựng lại từng ví
và từng khoản đang chuyển bằng số nguyên, RI so batch, warm và cold.
Exit cần giữ tổng vốn sau phí, chặn chi trùng, hoàn sai và khớp ngược,
giữ thứ tự tài khoản ngoài giao dịch. Sửa lỗi tái hiện trong phạm vi.
AUD-135 đối chiếu các ca mới và hồi quy chịu ảnh hưởng trên hai bản cài
cùng ELF, kiểm RECORD và nguồn import. Tái sử dụng artifact khi đầu vào
và hash giữ nguyên. Mỗi pha một primus-build, 3 CPU, RAM 8 GiB,
đĩa 8/2 GiB, giữ 5 GiB và 100.000 inode. Chỉ dọn scratch đã kiểm kê
sau khi xác minh tệp mở và hash. Giữ dừng CI, push và phát hành.

#### AUD-134 · PASS_LOCAL_SCOPED · Chuyển hai chiều và tranh thanh khoản

Từ `84113ef`, [216 ca mới](../tests/q12116/test_opposing_spot_transfers.py)
trên `event_driven` orders, Rust, native_currency_v1, audit, ModelProposal.
Q121 kiểm ba maker trên một mã, cùng giá 101. A và B có tám đơn vị
mỗi ví, chuyển chờ bốn và ba, C có ba. Khi mỗi ví nhận hai đơn vị
ngay trước giao dịch, C khớp ba và ví vào lại hàng đợi trước khớp ba.
Nếu ghi có đúng timestamp của giao dịch đã quan sát, chỉ C khớp ba.
Lệnh đã hủy phần dư lúc 7 không hồi sinh khi có tiền lúc 8 dù đến 11
client mới biết. Giữ phân biệt quote và depth theo
[hướng dẫn](../docs/upgrades/q121-09/queue_latency_limits.md#opposing-transfers-and-retries).

OMA kiểm đủ 24 hoán vị bốn khoản ghi có và hoàn trên ba mốc restore,
dựng lại số dư, phí và mã chuyển, cả khi ba khoản cùng đồng tiền đang
chờ. RI kiểm trật tự nguồn và nguyên nhân, receipt đảo thứ tự, warm,
cold và gửi lại. [36 lỗi phép kiểm ban đầu](../.maturin/backtest-execution-audit-r59/aud-134/receipts/baseline.xml)
do áp bộ đếm batch lên stream. [Đối chứng](../.maturin/backtest-execution-audit-r59/aud-134/receipts/retry-metrics.log)
cho thấy stream trả None. Đã kiểm riêng `duplicate_operations` của
batch và `duplicate_inputs` mới trên từng append, so số bút toán,
phí và fill với bản không gửi lại. [Bảy sai lệch cài vào kết quả](../.maturin/backtest-execution-audit-r59/aud-134/receipts/negative-sanity.log)
đều bị oracle phát hiện, gồm sai bên chịu phí và mất lượt dù NAV đúng.

[Nghiệm thu source](../.maturin/backtest-execution-audit-r59/aud-134/review.json)
đạt 5.188/5.188 trên 36 module. Hồi quy gồm 4.971 ID AUD-132 và một
đối chứng MAC P12 FillReplay. Không chạy lại 10.507 ca ngoài phạm vi.
Đối chứng native 0.4.5 riêng đạt. Chưa tái hiện lỗi runtime mới.
Giữ runtime `0402291`, cùng mã nguồn Rust, không đổi ABI. Chỉ áp
dụng cho chuyển nội bộ cùng đồng tiền 1:1. Thời gian xác nhận thật và
FX tiếp tục theo profile OMA. [Cleanup](../.maturin/backtest-execution-audit-r59/aud-134/cleanup.json)
tăng 46.968.832 byte trống, giữ 62 tệp. AUD-135 kiểm hai bản cài.

#### AUD-135 · PASS_LOCAL_SCOPED · Bàn giao vòng 59

[Hai bản cài](../.maturin/backtest-execution-audit-r59/aud-135/review.json)
trên bộ kiểm `d174dfcda13db69d7593c5b5aba975f858facaa6`, tree
`f4a7eca1cd1e4f6a97f8cf0ee81648851859c714`. Tái sử dụng core 1.4.0
AUD-133 trực tiếp và dựng từ sdist, cùng native 0.4.6 AUD-132, cài
mới offline trên CPython 3.12. Code runtime và đầu vào đóng gói giữ
nguyên. Hai wheel trùng byte, dùng ELF
`ab53554b43751388e761af74290621ca35576700d48b10ea1dcab00aac112728`.
Đạt 5.188/5.188 mỗi vai trò, gồm 216 mới và 4.972 hồi quy. ID khớp
source và trace gọi phương thức khớp giữa hai bản. Đối chứng từ chối
native 0.4.5 đạt riêng từng bản.
[RECORD](../.maturin/backtest-execution-audit-r59/aud-135/receipts/installed-records.json)
khớp 903 mục core, 5 mục native, 899 tệp package khớp source. Thực
gọi 6/51 phương thức. Giữ giới hạn AUD-134. [Cleanup](../.maturin/backtest-execution-audit-r59/aud-135/cleanup.json)
tăng 107.352.064 byte trống, giữ 65 tệp. Cần cài mới trước khi
chạy lại. CI, push và phát hành tiếp tục dừng.

Đề xuất vòng 60 kiểm lệnh mua spot dùng chung đồng định giá khi
chuyển tiền, amend và cancel cạnh tranh sau partial fill. Q121 kiểm
thứ tự giải phóng và giữ lại tiền qua từng revision, OMA đối chiếu
giá trị đã khớp, phí và số tiền còn chi được, RI kiểm ACK đến muộn
và restore. Exit cần chứng minh không dùng lại tiền còn bị giữ,
không mất lệnh cũ khi amend bị từ chối và không ghi trùng sau restore.
Chờ Bobby duyệt.

### AUD-136–137 · Vòng 60 · Lệnh mua dùng chung ví sau partial fill

Bobby duyệt từ AUD-135 `95cf6f2`. Theo [quy tắc hàng đợi](../docs/upgrades/q121-09/queue_latency_limits.md#opposing-transfers-and-retries)
và [quyền chi](../docs/upgrades/q121-04/financial_operation_spec.md#transfers-and-corrections),
AUD-136 kiểm native orders, spot, ví quote dùng chung, partial fill,
amend tăng giảm, từ chối, hủy và giao dịch cùng mốc, chuyển đi, ghi có,
phí và feedback muộn. Q121 kiểm thứ tự và revision, OMA dựng số tiền
còn dùng được và hold theo từng lệnh, RI kiểm receipt và restore.
Exit cần chặn chi trùng, giữ lệnh cũ sau từ chối, khớp đúng thứ tự và
không lặp bút toán. Sửa lỗi tái hiện, kiểm hồi quy chịu ảnh hưởng,
Rust nếu đổi native. AUD-137 kiểm cài mới hai vai trò cùng ELF, trace,
RECORD và đối chứng 0.4.5. Kế thừa artifact khi nguồn và hash khớp.
Mỗi pha một primus-build, 3 CPU, RAM 8 GiB, đĩa 8/2 GiB, giữ 5 GiB
và 100.000 inode. Chỉ dọn scratch pha đã kiểm kê sau xác minh hash và
tệp mở. CI, push và phát hành dừng.

#### AUD-136 · PASS_LOCAL_SCOPED · Phần dư sau khi tách fill

[Lỗi tái hiện](../.maturin/backtest-execution-audit-r60/aud-136/receipts/before.log)
trên native AUD-132 với 23/154 ca thất bại, cùng một nguyên nhân.
Lệnh 10 mua hai lot giá 99, phí 1. Sau amend tổng 398 gồm phí còn
199. Tại t10 khớp một lot tốn 100, còn 99 chưa mua được một lot.
Depth giữ thừa một lot trong hàng đợi. Tại t12 engine tự hủy lệnh 10
làm lệnh sửa hoặc hủy ở t15 gặp `ORDER_NOT_WORKING`. Quote giữ đúng
phần dư. Lần chạy thăm dò đầu còn một [lỗi fixture](../.maturin/backtest-execution-audit-r60/aud-136/receipts/first.log)
do cắt batch trước ACK đã khai báo. Dùng stream để đọc trạng thái
trước ACK, giữ nguyên kiểm tra horizon của batch.

[Q121](../rust/crates/quantbt-engine/src/account/carry/orders/liquidity_queue.rs)
tính lại số lot có thể khớp sau fill dù phí cố định. Khi gặp slot cũ
không còn đủ ngân sách mua một lot, gỡ slot, giữ demand và xét lại
cùng giao dịch cho lệnh kế tiếp. Không đổi schema hay ABI. Cả
[ba checkpoint t10 từ ELF cũ](../.maturin/backtest-execution-audit-r60/aud-136/receipts/resume-native60.log)
khớp replay mới. Lệnh 11 nhận đủ hai lot t12. Tăng tổng lên 399 cho
phép mua thêm một lot t17, hủy giữ cash 100, tăng lên 498 bị từ chối
và giữ demand 99. Nếu checkpoint đã ghi hủy sai, cần chạy lại từ
trước lúc hủy. [Hợp đồng](../docs/upgrades/q121-09/queue_latency_limits.md#fee-inclusive-spot-bids-after-partial-fills).

[634 ca mới](../tests/q12116/test_spot_bid_transfer_revisions.py)
kiểm FIFO, ngân sách quote và lot, chuyển tiền cạnh thời điểm hiệu lực,
revision bị từ chối, ACK muộn, batch, warm và cold restore. OMA tính
riêng số lot, phí, cash hai ví, tiền đang chuyển, từng hold và NAV.
RI đối chiếu receipt và thời điểm. [Bảy đối chứng âm](../.maturin/backtest-execution-audit-r60/aud-136/receipts/negative-native60.log)
phát hiện cả tráo hold và phân sai phí khi tổng vẫn khớp.

[Source](../.maturin/backtest-execution-audit-r60/aud-136/review.json)
đạt 154/154 ca đối chứng sau sửa và 4.429/4.429 trong 30 module,
gồm 634 mới và 3.795 hồi quy. Rust đạt 1.264 ca lib và 12 ca control
chạy riêng, Clippy đạt, đối chứng từ chối native 0.4.5 đạt.
[Cleanup](../.maturin/backtest-execution-audit-r60/aud-136/cleanup.json)
tăng 685.535.232 byte trống, giữ 411 tệp. Chỉ áp dụng cho hợp đồng
spot và phí mô phỏng đã kiểm. Chưa suy ra vị trí hàng đợi thật của sàn.

#### AUD-137 · PASS_LOCAL_SCOPED · Bàn giao vòng 60

[Hai bản cài](../.maturin/backtest-execution-audit-r60/aud-137/review.json)
trên `c9a65e1e2dfd008278705ed3babe6e10d1eeeada`, tree
`37019d1dc188a261ebfc1f99923e5c259a77b627`. Core và đầu vào đóng gói
không đổi. Cài lại offline hai wheel core 1.4.0 AUD-133, trực tiếp
và dựng từ sdist, trùng byte. Cả hai dùng bản native 0.4.6 dựng mới
AUD-136 cho CPython 3.12, cùng ELF
`b61d61b2b9bf38699e8384a022eb58747568a3c887f4136a446c06ad8cb9a08f`.

Mỗi vai trò đạt 4.429/4.429, cùng ID với source và cùng trace gọi
phương thức giữa hai bản. Đối chứng từ chối native 0.4.5 đạt riêng
mỗi bản. [RECORD](../.maturin/backtest-execution-audit-r60/aud-137/receipts/installed-records.json)
khớp 903 mục core và 5 mục native. 899 tệp package khớp source.
Thực gọi 3/51 phương thức gồm `backtest`, `event_driven` và `simulate`.
Giữ phạm vi AUD-136. [Cleanup](../.maturin/backtest-execution-audit-r60/aud-137/cleanup.json)
tăng 107.704.320 byte trống, giữ 65 tệp. Cần cài mới khi chạy lại.
CI, push và phát hành vẫn dừng.

**Đề xuất AUD-138–139, vòng 61.** Kiểm phần dư đang có 0 lot
khả dụng khi một mã khác đổi bậc phí trong lúc amend hoặc cancel
chưa có hiệu lực. Q121 kiểm thứ tự quay lại hàng đợi và giao dịch
đến muộn. OMA kiểm khả năng chi trả khi tiền vừa chuyển đi hoặc
đang chờ ghi có. RI kiểm ACK và restore hai phía mốc đổi phí.
Exit cần chứng minh khớp đúng thứ tự, không dùng lại volume trước
khi đủ điều kiện, không chi trùng, không thu phí cho lệnh từ chối
và khớp sổ sau khôi phục. Chờ Bobby duyệt.

### AUD-138–139 · Vòng 61 · Phần dư trở lại hàng đợi khi đổi bậc phí

Bobby duyệt từ AUD-137 `ff60b35`. Theo [quy tắc FIFO](../docs/upgrades/q121-09/queue_latency_limits.md#maker-priority-across-fee-tiers)
và [phần dư không có reserve](../docs/upgrades/q121-16-4/STAGE3_DUST_NATIVE_REPORT.md),
AUD-138 kiểm lệnh mua spot vừa khớp một phần. Một mã khác cùng ví
đổi bậc phí khi amend hoặc cancel đang chờ. Q121 kiểm cấp lại lượt,
giao dịch đến muộn và thứ tự hiệu lực. OMA tính riêng từng khoản giữ,
chuyển, phí, vị thế và NAV. RI so ACK, replay liên tục và khôi phục.
Exit cần bảo toàn tiền và volume, chỉ ghi phí theo fill, chặn dùng
lại giao dịch cũ, giữ lệnh cũ khi từ chối sửa. Sửa lỗi tái hiện rồi
kiểm hồi quy chịu ảnh hưởng và Rust nếu đổi native. AUD-139 cài mới
hai vai trò trên cùng ELF, so ID, trace, RECORD và đối chứng 0.4.5.
Tái dùng artifact khớp nguồn và hash. Mỗi pha một primus-build,
3 CPU, RAM 8 GiB, đĩa 8/2 GiB, dự phòng 5 GiB và 100.000 inode.
Chỉ dọn scratch pha sau xác minh tệp mở và hash. CI và phát hành dừng.

#### AUD-138 · PASS_LOCAL_SCOPED · Phí, FIFO và tiền khả dụng

[632 ca mới](../tests/q12116/test_cross_symbol_bid_reentry.py) trên
hai mã spot cùng ví quote, gồm 150 ca ngưỡng doanh số và FOK, 120 ca
giao dịch muộn, 200 ca chuyển đi, 75 ca ghi có, 15 ca tranh lượt và
72 ca sửa hoặc hủy hai phía mốc đổi phí khi không có lệnh cùng giá.
Đối chiếu batch, stream và cold restore, gồm cả trước và sau ACK.

Lệnh 10 mua một lot giá 100, phí 3, còn 101 trên tổng 204. Tại t8,
mã thứ hai khớp 101 đưa doanh số lên 201, giảm phí tối thiểu còn 1.
FOK thất bại không tăng doanh số. Q121 xác nhận lệnh 10 tái nhập
sau lệnh 11 và lượng hiển thị. Giao dịch t7 đến t9 không thể khớp
lệnh 10 vừa tái nhập t8. Giao dịch đã được xét tại t8 không được
dùng lại sau lần khớp đổi phí cùng mốc. RI kiểm hiệu lực sửa t10
và receipt t14, kể cả khi khớp xong trước khi sửa hoặc hủy.

OMA kiểm hold từng lệnh, cả hai ví, phí, doanh số, base và NAV.
Khi lệnh 14 đã giữ 101, vốn đầu 509 chỉ để lại 100 cho lệnh 10
sau khớp lệnh 11. Engine từ chối lệnh 10 và cấp lượt cho lệnh 14.
Vốn 510 cho phép lệnh 10 khớp, giữ nguyên 101 của lệnh 14.
[Hướng dẫn](../docs/upgrades/q121-09/queue_latency_limits.md#re-entering-after-a-fee-change-on-a-different-symbol)
phân biệt đủ điều kiện vào hàng đợi với đã giữ tiền.
[Tám đối chứng âm](../.maturin/backtest-execution-audit-r61/aud-138/receipts/negative-native60.log)
phát hiện cả trường hợp tráo phí dù tổng không đổi.

[Source](../.maturin/backtest-execution-audit-r61/aud-138/review.json)
đạt 5.124/5.124 trên 32 module, gồm 632 mới, 4.429 ID AUD-136 và
63 ID sibling fee AUD-132. Lần so lịch sử đầu đọc cả ca rollback bị
skip ngoài module AUD-132. Đã so đúng 63 ID cần kế thừa, chạy lại
toàn bộ roster hiện tại không skip và kiểm từ chối 0.4.5 riêng.
Không tái hiện lỗi runtime trong phạm vi này. Giữ `c9a65e1`, hash
Rust khớp AUD-136, không dựng lại native. OMA giữ giới hạn mô phỏng
FIFO và phí khai báo, chưa dùng kết quả để suy ra queue thật.
[Cleanup](../.maturin/backtest-execution-audit-r61/aud-138/cleanup.json)
tăng 46.952.448 byte trống, giữ 56 tệp.

#### AUD-139 · PASS_LOCAL_SCOPED · Bàn giao vòng 61

[Hai bản cài](../.maturin/backtest-execution-audit-r61/aud-139/review.json)
trên `65754f27f834f591d296eca5f61d82a727a1520b`, tree
`e289570f8d959564a2232938dc2a67a79711810a`. Tái dùng hai wheel core
1.4.0 AUD-133 trực tiếp và dựng từ sdist, cùng native 0.4.6 AUD-136.
Cài mới offline trên CPython 3.12. Hai wheel trùng byte, cùng ELF
`b61d61b2b9bf38699e8384a022eb58747568a3c887f4136a446c06ad8cb9a08f`.
Mỗi bản đạt 5.124/5.124, cùng ID với source và cùng trace gọi phương
thức. Đối chứng từ chối native 0.4.5 đạt riêng mỗi bản.
[RECORD](../.maturin/backtest-execution-audit-r61/aud-139/receipts/installed-records.json)
khớp 903 mục core, 5 mục native và 899 tệp package khớp source.
Thực gọi 3/51 phương thức gồm `backtest`, `event_driven` và `simulate`.
Giữ giới hạn AUD-138. [Cleanup](../.maturin/backtest-execution-audit-r61/aud-139/cleanup.json)
tăng 107.704.320 byte trống, giữ 65 tệp. Cần cài lại trước khi chạy
lại. CI, push và phát hành vẫn dừng.

Theo yêu cầu của Bobby, báo khi phải chờ slot build lâu. Dùng mốc
5 phút cho các vòng tiếp theo, tách thời gian đợi khỏi thời gian chạy.
Giữ `primus-build` cho mọi job nặng và không ngắt tác vụ khác.

**Đề xuất AUD-140–141, vòng 62.** Kiểm lịch phí đổi theo thời điểm
hiệu lực và thời điểm nhận, khi chưa có thêm giao dịch tăng doanh số.
Q121 kiểm lệnh đang chờ và khả năng khớp trước và sau đổi lịch. OMA
kiểm phí, tiền giữ và khả năng thực chi. RI kiểm cutoff, ACK và restore.
Exit gồm đổi lịch sớm hoặc muộn, không áp hồi tố, không bỏ sót lượt
đã đủ điều kiện và khớp sổ qua từng checkpoint. Chờ Bobby duyệt.

### AUD-140–141 · Vòng 62 · Lịch phí đổi khi doanh số đứng yên

Bobby duyệt từ `62853c1`. AUD-140 kiểm maker spot khi lịch đã
khai báo đổi phí theo thời điểm hiệu lực và khả dụng. Q121 kiểm
lượt khớp trước, tại và sau đổi lịch, FIFO, dữ kiện đến muộn và
giao dịch cùng mốc. OMA kiểm fee, reserve và khả năng chi trả. RI
đối chiếu ACK, batch, stream và khôi phục. Exit cần bắt lệch so với
oracle độc lập, sửa sai lệch tái hiện, không áp hồi tố hay dùng lại
volume, kiểm các ca chịu ảnh hưởng và Rust khi đổi native. AUD-141
kiểm hai vai trò core cài mới cùng ELF, trace, RECORD và từ chối
native 0.4.5. Tái dùng artifact khi nguồn và hash khớp. Mỗi pha một
primus-build, tối đa 3 CPU, RAM 8 GiB, đĩa 8/2 GiB, giữ 5 GiB và
100.000 inode. Chỉ dọn scratch đã kiểm kê sau kiểm hash và tệp mở.
Báo khi chờ slot quá 5 phút. CI, push và phát hành vẫn dừng.

### AUD-140 · PASS_LOCAL_SCOPED · Hàng đợi theo lịch phí

Trên nền `62853c1` và ELF AUD-136, 323/498 ca mới lệch oracle
[trước sửa](../.maturin/backtest-execution-audit-r62/aud-140/receipts/old-all.xml).
Đây là số biến thể kiểm thử. Lỗi chung là hàng đợi depth chờ
giao dịch khác hoặc ảnh sổ lệnh mới để cập nhật số lot khả thi.
Lệnh mua 204 khớp 100 và trả phí 3 lúc t5, còn 101. Phí mới 1
có hiệu lực t7 và khả dụng t8. Trước sửa, thiếu ảnh lặp t8 khiến
lệnh bỏ lỡ giao dịch t9, chỉ mua 1 lot, cash 497, NAV 597. Sau
sửa mua đủ 2 lot, cash 396, NAV 596. Ca tăng sức mua từ một lên
hai lot trả ưu tiên cho lệnh ngang giá đang chờ. Bán 2 lot, mỗi
lot 100 đơn vị tài sản, có 201 và phí giảm 2 xuống 1 cũng khớp đủ.

Q121 xét từng lịch đã khai báo theo mốc muộn hơn giữa hiệu lực
và khả dụng, trước khi cấp thanh khoản cho sự kiện kế tiếp. Dùng
mốc dispatch thật để phục hồi cả khoảng trống giữa hai sự kiện.
Bỏ qua lịch cũ đến sau khi bản mới hơn đã áp dụng. OMA giữ kiểm
tiền thật lúc khớp, không sinh khoản giữ mới chỉ vì phí giảm. RI
kiểm báo cáo và thời điểm nhận riêng. Giữ schema, ABI, clock và
hợp đồng BAR1M. [Quy tắc mô phỏng](../docs/upgrades/q121-09/queue_latency_limits.md#scheduled-fees-and-resting-makers)
chỉ áp dụng cho mô hình xếp hàng đã kiểm. Không suy ra thứ tự sàn.

[Ma trận](../tests/q12116/test_fee_schedule_maker_clock.py) và
[biên nhận](../.maturin/backtest-execution-audit-r62/aud-140/review.json)
đạt 498 mới và 6.503 hồi quy trong 36 module, gồm 5.124 ID AUD-138
và 1.379 ID bán spot AUD-132. Ba checkpoint cũ t5/t7/t8 khớp batch
sau restore. Phát hiện 8/8 sai lệch cố ý ở kết quả. Rust engine và
execution đạt 1.264 ca thường cùng 12 ca kiểm soát chạy riêng.
Clippy sạch, kiểm từ chối native 0.4.5 đạt.
[Cleanup](../.maturin/backtest-execution-audit-r62/aud-140/cleanup.json)
giữ 393 tệp, tăng 686.276.608 byte trống và 1.001 inode. Lượt dựng
chờ khoảng 10 phút 24 giây. Không đổi cấu hình máy.

### AUD-141 · PASS_LOCAL_SCOPED · Bàn giao vòng 62

Ứng viên `e619107044d87a22bae0d89b1e8e7fd7d1cf69be`, tree
`d0de2a55b5bcc805eaf88f48669dbc44055c5be1`. Cài mới riêng từng
vai trò từ hai wheel core 1.4.0 của AUD-133 vì nguồn core và
pyproject giữ nguyên. Hai wheel cùng SHA-256 `e05122a7…`. Native
0.4.6 local từ AUD-140 có ELF `c50d86a4…`. Xem
[hash đầy đủ và kết quả](../.maturin/backtest-execution-audit-r62/aud-141/review.json).

Cả wheel trực tiếp lẫn wheel dựng từ sdist đạt 7.001/7.001 ID
trùng source. Trace hai vai trò khớp. Cả hai kiểm đúng đường dẫn
import, 899 tệp package với source, 903 mục RECORD core và 5 mục
native. Kiểm từ chối native 0.4.5 riêng ở cả hai. Catalog có 51
method và 18 workload. [Trace thực](../.maturin/backtest-execution-audit-r62/aud-141/receipts/installed-records.json)
có `backtest`, `event_driven` và `simulate`. Kết quả giới hạn
ở bộ kiểm nêu trên, chưa xác nhận chính sách xếp hàng thực tế của
sàn. [Cleanup](../.maturin/backtest-execution-audit-r62/aud-141/cleanup.json)
giữ 65 tệp, tăng 107.802.624 byte trống và 2.169 inode. Muốn chạy
lại phải cài mới. CI, push và phát hành vẫn tạm dừng.

**Đề xuất AUD-142–143, vòng 63.** Khi thay đổi quy tắc instrument
và lịch phí cùng mốc, kiểm lệnh LIMIT đã khớp một phần, đang chờ
amend/cancel và giao dịch có thời điểm nguồn sớm hơn lúc nhận.
Q121 kiểm thứ tự, giá hợp lệ và FIFO. OMA kiểm reserve, phí và số
lot còn khả thi. RI kiểm receipt và restore ở hai phía mốc đổi
quy tắc. Exit yêu cầu oracle độc lập, hồi quy và hai bản cài cho
đúng route chịu ảnh hưởng. Chờ Bobby duyệt.

### AUD-142–143 · Vòng 63 · Chuyển quy tắc và phí cùng mốc

Bobby duyệt từ `c3d027f`. AUD-142 dùng depth spot, LIMIT đã khớp
một phần, thay đổi tick hoặc alias đúng lúc phí đổi, amend/cancel
đang chờ, ảnh reset và giao dịch có thời điểm nguồn sớm. Q121 kiểm
cancel-all, FIFO, giá và epoch. OMA dựng lại phí, cash và reserve.
RI kiểm clock, ACK và restore. Exit cần kiểm trước, tại và sau mốc
bằng oracle độc lập, sửa lỗi tái hiện, hồi quy các route ảnh hưởng.
AUD-143 kiểm hai vai trò installed cùng artifact và các ID mới.
Tái dùng artifact đúng hash khi không đổi nguồn, kiểm Rust nếu đổi.
Đĩa 8/2 GiB, dự phòng 5 GiB và 100.000 inode. Dọn riêng scratch đã
kiểm kê. Tải nặng qua primus-build. CI và phát hành vẫn dừng.

### AUD-142 · PASS_LOCAL_SCOPED · Nguồn depth trước khi đổi quy tắc giá

Trên ELF AUD-140, [100/390 biến thể sai](../.maturin/backtest-execution-audit-r63/aud-142/receipts/before.xml).
Tick hoặc biên giá đổi ở t7, exchange biết lúc t8. Snapshot epoch 2
quan sát t6 đến t9 vẫn cấp thanh khoản trên lưới mới. FOK khớp sai
1 @105, cash 391 và NAV 591. Khi loại nguồn cũ chỉ còn fill t5,
cash 497 và NAV 597. Maker cũng có thể dùng sai hàng đợi. Cùng
ảnh có nguồn t7 hợp lệ vẫn cho phép khớp sau khi nhận.

Q121 kiểm thời điểm nguồn của snapshot, absolute và delta trước
khi dùng depth đã áp dụng, cả khi chưa có sổ cũ. Giữ thứ tự nguồn
và vô hiệu hóa depth cùng hàng đợi của mã khi nguồn thuộc quy tắc
giá cũ. Chỉ reset hợp lệ ở epoch cao hơn mới khôi phục. Alias giữ
mốc đổi giá gần nhất. Lặp đúng sequence không cấp lại quyền. OMA
kiểm reserve, phí, cash và NAV. RI kiểm receipt, append và checkpoint.
Không đổi ABI, dữ liệu đã ghi hay BAR1M. Xem
[quy tắc và cách khôi phục](../docs/upgrades/q121-09/queue_latency_limits.md#a-new-epoch-is-not-enough-when-the-tick-or-price-band-changes).

[684 ca mới](../tests/q12116/test_definition_fee_collision.py)
đạt trên ELF `07fb3eef`. Lượt đầu sau sửa còn 65 lỗi trong kỳ vọng
của test. Phản hồi hủy đến sớm nhất t12 với latency 4 kể từ t8.
Ví base chưa từng phát sinh không có dòng trong sổ thưa. Đã sửa
hai kỳ vọng, giữ log và chạy lại trọn bộ. [Biên nhận](../.maturin/backtest-execution-audit-r63/aud-142/review.json)
đạt 8.488 ID thuộc 43 module gồm toàn bộ 7.001 ID vòng 62 và 803
hồi quy bổ sung. Sáu checkpoint cũ cho bốn lần tiếp tục an toàn
và hai từ chối đúng do depth sai hoặc đã khớp sai. Dựng lại từ
prefix hợp lệ cho hai ca đó. Rust đạt 1.264 cùng 12 ca kiểm soát
riêng, Clippy và từ chối native 0.4.5 đạt. [Cleanup](../.maturin/backtest-execution-audit-r63/aud-142/cleanup.json)
giữ 388 tệp, tăng 686.804.992 byte trống và 994 inode.

### AUD-143 · PASS_LOCAL_SCOPED · Bàn giao vòng 63

Ứng viên `294fe99082f8d4e4e6f7453a1af83e55fc043d0a`, tree
`294ec5aac2ec208749ee78ebb332252106ae1192`. Hai vai trò core
AUD-133 giữ nguyên hash và 899 tệp package khớp source. Cài riêng
trên ELF AUD-142. Wheel trực tiếp chạy trên check, wheel dựng từ
sdist nhận main sau 408 giây. [Biên nhận và SHA đầy đủ](../.maturin/backtest-execution-audit-r63/aud-143/review.json)
xác nhận mỗi vai trò đạt 8.488/8.488 ID, cùng kết quả và trace.
[RECORD và lượt gọi](../.maturin/backtest-execution-audit-r63/aud-143/receipts/installed-records.json)
kiểm 903 mục core, 5 mục native và ba phương thức thực chạy
`backtest`, `event_driven`, `simulate`. Kiểm từ chối native 0.4.5
đạt ở cả hai vai trò. Không mở rộng claim sang các route chưa chạy
hoặc xác nhận quy tắc nội bộ từng sàn. [Cleanup](../.maturin/backtest-execution-audit-r63/aud-143/cleanup.json)
giữ 63 tệp, tăng 107.347.968 byte trống.

Vận hành local đã chuyển sang hai slice độc lập. Giữ nguyên main
3 CPU, RAM 6/8 GiB. Chọn `primus-build --lane check --wait -- COMMAND`
với tối đa hai worker phù hợp RAM 4/6 GiB khi main bận.
[Đối chứng](../.maturin/backtest-execution-audit-r63/host/bench.json)
hai lượt 18 ca tuần tự 11,30 giây, đồng thời 5,38 giây, cùng hash
ledger, phí và báo cáo. [Kiểm slot](../.maturin/backtest-execution-audit-r63/host/smoke-installed.log)
giữ khóa khi còn child và chặn job thứ ba. Không có OOM trong
phép kiểm. Chưa đo SLO dịch vụ. [Cleanup host](../.maturin/backtest-execution-audit-r63/host/cleanup.json)
tăng 47.841.280 byte trống. Không chạy rollback cấu hình trên máy.
CI, push và phát hành vẫn tạm dừng.

**Đề xuất AUD-144–145, vòng 64.** Q121 kiểm chênh lệch giữa sổ
lệnh đã nhận ở client và sổ có quyền thực thi khi reset, mất kết
nối và bản tin đến lệch thứ tự trên hai mã. OMA kiểm hai lệnh
tranh chấp tiền giữ khi chỉ một mã phục hồi. RI kiểm thứ tự báo
cáo, chống ghi trùng và khôi phục trước/sau từng cutoff. Exit cần
oracle riêng cho từng view, kiểm source và installed theo phạm vi
ảnh hưởng. Chờ Bobby duyệt.

### AUD-144–145 · Vòng 64 · Sổ client khi nối lại hai mã

Bobby duyệt từ `fbbd437`, runtime `294fe99`. Q121 kiểm độ sâu
được phép khớp và độ sâu client nhận riêng qua gap, reset, bản tin
trễ, retry và tín hiệu BBO. OMA kiểm quyền dùng một ví khi hai mã
tranh vốn và chỉ một mã hồi phục. RI kiểm clock, báo cáo và restore
trước và sau từng mốc. AUD-144 cần oracle độc lập cho hai view,
sửa lỗi tái hiện và chạy hồi quy liên quan. AUD-145 cài hai vai trò,
đối chiếu ID, ELF, trace, RECORD và từ chối native cũ. Mỗi job qua
primus-build, tối đa 3 CPU và 8 GiB ở main hoặc 2 CPU và 6 GiB ở
check. Đĩa 8/2 GiB, giữ 5 GiB và 100.000 inode, dọn riêng scratch
sau kiểm hash và tệp mở. Không CI, push hay phát hành.

#### AUD-144 · Đối chứng động và điều kiện đọc lại

[350 ca mới](../tests/q12116/test_reconnect_receipt_depth.py) dùng
hai sổ spot với ví quote chung, BBO mua và bán phía client hoặc
native, gap, trade, halt, absolute, delta, snapshot, FOK và IOC.
Trên ELF AUD-142, sai 113 biến thể trong [301 ca đầu](../.maturin/backtest-execution-audit-r64/aud-144/receipts/before.xml).
[28 ca đối chứng](../.maturin/backtest-execution-audit-r64/aud-144/receipts/control28.xml)
và [21 ca reset không hợp lệ](../.maturin/backtest-execution-audit-r64/aud-144/receipts/control21.xml)
đều đạt trên bản cũ. Tổng sai là số biến thể, nhiều ca dùng chung
nguyên nhân. Không tính lượt thử fixture sai binding hoặc sai horizon.

- Q121 dùng thứ tự dispatch thật cho từng mã. Reset tại 5 tới client
  tại 6. Khi gap cũ từ 3 tới lúc 9, BBO tại 10 vẫn dùng giá 100, tuổi
  5, khớp một lot, phí 1 và NAV 20.099. Bản trước bỏ lỡ fill, NAV
  20.100. Nếu gap theo sau reset tại cùng timestamp thì chặn giá.
  Đổi ID không đảo thứ tự. Thiếu predecessor cùng epoch vẫn khóa sổ.
- Một bản gửi lại cùng identity không được đưa reset dự kiến nhận
  tại 12 lên 8, đổi tuổi giá hoặc tạo thêm lượt match. Cùng trade ID
  với sequence mới vẫn nối chuỗi, giữ nguyên quyền tiêu thụ print.
  [Hợp đồng dùng depth](../docs/upgrades/q121-09/queue_latency_limits.md#client-depth-after-reconnect).
- OMA kiểm ví 101 khi một mã phục hồi. IOC giữ tiền trước có thể làm
  lệnh cùng tick bị từ chối. Sau khi hết hạn, lượt kế dùng được vốn.
  Với ví 200, lệnh giữ 99 cộng 1 phí qua gap. IOC cần 101 bị từ chối
  tại 10, hủy tại 11 rồi thử lại tại 12, cash 99, NAV 199.
- RI dựng lại mốc reset từ phản hồi đã dispatch, dùng chung điều kiện
  epoch, predecessor và clock, không chạy lại khớp hay bút toán. Trên
  13 checkpoint AUD-142, [6 tiếp tục và 2 từ chối](../.maturin/backtest-execution-audit-r64/aud-144/receipts/resumed-native64d.log)
  ở ca gap/halt, [1 tiếp tục và 4 từ chối](../.maturin/backtest-execution-audit-r64/aud-144/receipts/retryd-native64d.log)
  ở ca gửi trùng. Với depth ngoài bar, số feedback đã lên lịch phải
  bằng số identity đã nhận tại exchange. Kiểm này có thể loại cả
  checkpoint cũ có feedback thừa chưa làm lệch tài khoản. Phải phát
  lại từ trước retransmission hoặc trước receipt sai.

Tự kiểm các bản trung gian. So timestamp đơn thuần còn [30/50 sai](../.maturin/backtest-execution-audit-r64/aud-144/receipts/adversarial.xml).
Bỏ qua cả trade trùng trên sequence mới làm mất predecessor trong
[4 ca](../.maturin/backtest-execution-audit-r64/aud-144/receipts/corrected.xml).
Tin vào cờ reset khi restore gây [8 từ chối nhầm](../.maturin/backtest-execution-audit-r64/aud-144/receipts/invalid21.xml).
Dừng hai worker hồi quy của bản trung gian đó, lưu log riêng.
[350/350 trên ELF cuối](../.maturin/backtest-execution-audit-r64/aud-144/receipts/confirmed.xml).

**AUD-144 PASS_LOCAL_SCOPED.** [Kết quả nguồn](../.maturin/backtest-execution-audit-r64/aud-144/review.json)
trên native `13c93a4a975e9389d5f260ff8cc5c5b090665b8e1ad0764a41f4b0f3577c6a23`.
26 module đạt 4.988/4.988 ID gồm 350 ca mới và 4.638 hồi quy.
Hai slot chạy nhóm rời nhau, so ID không trùng. Rust 1.276 gồm
12 control riêng, Clippy, rustfmt, Ruff và từ chối native 0.4.5
đạt. [Cleanup](../.maturin/backtest-execution-audit-r64/aud-144/cleanup.json)
tăng 795.164.672 byte trống. Còn kiểm hai bản cài AUD-145.

#### AUD-145 · PASS_LOCAL_SCOPED · Nghiệm thu installed vòng 64

Runtime `3d6108be05538bc70827b7d54cf0a83e3da7cb24`, tree
`af527f74f1f693fc7e91d3b3b1784ef4f6bd6a75` trên nhánh phát triển.
[Hai bản cài](../.maturin/backtest-execution-audit-r64/aud-145/review.json)
dùng lại core 1.4.0 trực tiếp và dựng từ sdist AUD-133 vì src và
pyproject không đổi. Mỗi vai trò cài mới cùng native 0.4.6 AUD-144.
Cả hai đạt 4.988/4.988, cùng ID với source, trace giữa hai vai trò
trùng, gốc import và ELF đúng. [RECORD và method](../.maturin/backtest-execution-audit-r64/aud-145/receipts/installed-records.json)
khớp 903 mục core, 5 mục native mỗi vai trò và 899 tệp package
so với source. Trace đi qua 10 method public trong 51 method khai báo.
Đối chứng từ chối native 0.4.5 đạt riêng trên cả ba lượt.
Hai slot nhận việc ngay, [cleanup](../.maturin/backtest-execution-audit-r64/aud-145/cleanup.json)
tăng 111.484.928 byte trống. Giữ artifact, log thất bại và manifest.
Phải cài lại trước khi chạy lại. Chưa chứng nhận feed thực, vị trí
queue tại venue hay mọi tổ hợp reconnect. CI và phát hành tạm dừng.

**Đề xuất AUD-146–147, vòng 65.** Q121 và OMA kiểm lệnh chase
post-only đã khớp một phần khi thay epoch. Đổi best bid/ask, làm
mất mức giá đang xếp hàng, gửi lại print cũ, cho amend và cancel
đến trước hoặc sau reset. RI kiểm ACK cũ tới muộn sau khi client
đã đổi tham chiếu, đối soát lại từng revision sau restore. Exit
cần oracle giá, quyền ưu tiên, lượng còn treo, tiền giữ và phí
sau từng mốc trên hai phía, hồi quy và hai bản cài. Chờ duyệt.

### AUD-146–147 · Vòng 65 · Chase post-only qua reset

Bobby duyệt từ `94c2256`, runtime `3d6108b`. Q121 giữ matching
và queue. OMA kiểm quyền ưu tiên sau partial khi đổi BBO, mức giá
biến mất rồi xuất hiện, retry print, amend và cancel hai phía.
RI kiểm ACK đến trễ, cash, phí, lượng còn treo và cold restore.
AUD-146 cần oracle độc lập từng mốc và hồi quy các route ảnh hưởng.
AUD-147 kiểm trực tiếp và dựng từ sdist trên cùng native, ID,
trace, RECORD và đối chứng native cũ. Dùng fixture hữu hạn offline.
Đĩa 8/2 GiB, dự phòng 5 GiB và 100.000 inode. Chỉ dọn scratch đã
kiểm kê sau khi so hash và kiểm tệp mở. Mỗi việc qua primus-build
main 3 CPU 8 GiB hoặc check 2 CPU 6 GiB. CI và public tiếp tục dừng.

#### AUD-146 · Kiểm lệnh con và đối chứng theo thời điểm

[Hai ca Rust trước sửa](../.maturin/backtest-execution-audit-r65/aud-146/receipts/unit-before.log)
bắt được hai sai lệch ở trạng thái thuật toán. Sau 2/10 lot, chase
đổi revision 1 sang 3. Fill 8 lot ở revision mới đến trước ACK.
Bản cũ xóa pending khi terminal, vẫn báo revision 1 và bỏ qua cả
ACK sai revision. Q121 sửa [xử lý report](../rust/crates/quantbt-engine/src/orders/algorithms_v1/reports.rs)
để lấy limit từ amend khi fill xác nhận đúng command và revision.
Giá thực thi 101 không thay thế limit mua 102 hoặc bán 100.
Fill một phần vẫn phải đợi phản hồi. Kiểm ACK theo lịch sử lệnh
trước khi bỏ qua snapshot cũ. Có đối chứng fill theo giá cũ sau
khi amend bị từ chối, nhận lại ACK và lỗi không được đổi trạng thái.
[Hướng dẫn đọc trạng thái](../docs/upgrades/q121-10/policy_examples.md).

[436 ca Python mới](../tests/q12116/test_chase_reopen_priority.py)
trên hai phía, tài khoản spot 20.000 quote và 10 base, quy đổi 100,
phí một đơn vị mỗi fill. Bảng kiểm dùng số nguyên, trừ tiền giữ
riêng theo ví và đối chiếu cả NAV. Kiểm batch, stream và cold restore.

- 120 ca đổi giá đối ứng quanh mốc 9. Chạm lúc 8 hoặc 9 khiến amend
  post-only bị từ chối, giữ ưu tiên ở giá cũ. Chạm lúc 10 giữ revision
  mới, lệnh cạnh tranh được dùng thanh khoản tại giá cũ. Kiểm thêm
  bản gửi lại print từ epoch trước.
- 52 ca hủy lúc 7, hiệu lực 14. Nếu reset bỏ mức giá, print tại 8
  không cấp fill. Khi mức quay lại, hai lot ngoài đứng trước. Nếu
  reset còn mức giá, chase nhận một lot lúc 8 và ba lot lúc 11.
  Tài sản giữ chỉ giảm khi có fill hoặc hủy có hiệu lực.
- 192 ca ACK lúc 9, 11, 15, 17 với báo cáo lũy kế hoặc từng lần.
  Lệnh đủ 5 lot không phát cancel. Còn 2 lot thì yêu cầu hủy ở
  max(12, ACK), vẫn giữ vốn thêm 2 ns. 72 ca reset quanh hiệu lực
  amend hoặc cancel kiểm BBO cuối mà phía client đã nhận.
- Trên ELF AUD-144 các kiểm kinh tế đã đạt. Lượt [đầu](../.maturin/backtest-execution-audit-r65/aud-146/receipts/before.xml)
  có 104 fixture gọi finalize trước horizon ACK. Giữ 172 ca thuộc
  hai nhóm đầu, [chạy lại](../.maturin/backtest-execution-audit-r65/aud-146/receipts/corrected.xml)
  hai nhóm sau bằng stream chưa finalize cho mốc còn pending.
  Giữ [log đối chứng Rust sai clock](../.maturin/backtest-execution-audit-r65/aud-146/receipts/rust-test-native65.log)
  khi đặt snapshot cumulative thấp sau fill cuối. Đã chỉnh thứ tự
  kinh tế của fixture và chạy lại.
- [24 checkpoint AUD-144](../.maturin/backtest-execution-audit-r65/aud-146/receipts/parents-native64d.log)
  ở 6, 8, 9, 10, 12 và 15 cho kết quả tài khoản
  [trùng khi chạy tiếp](../.maturin/backtest-execution-audit-r65/aud-146/receipts/continuations-native65b.log).
  API Python kiểm revision của lệnh exchange. Giá và revision trong
  lệnh con được kiểm riêng bằng Rust. Muốn dựng lại lịch sử lệnh
  con đã bị sai phải phát lại từ trước fill vượt ACK.

**AUD-146 PASS_LOCAL_SCOPED.** [Kết quả nguồn](../.maturin/backtest-execution-audit-r65/aud-146/review.json)
trên ELF `0b8f46c9b4fbb43959daedc43066f272f685f71661c412e5a89a40d3aa083d99`.
15 module với 436 ca mới và 2.745 hồi quy đạt 3.181/3.181.
Rust đạt 1.279, gồm 3 ca mới và 12 control riêng. Clippy, rustfmt,
Ruff và từ chối native 0.4.5 đạt. [Cleanup](../.maturin/backtest-execution-audit-r65/aud-146/cleanup.json)
tăng 722.403.328 byte trống. AUD-147 sẽ cài lại hai vai trò core
AUD-133 song song, một việc mỗi slot, đối chiếu ID với source.

#### AUD-147 · PASS_LOCAL_SCOPED · Hai bản cài vòng 65

Runtime `7650a95b380ad3bce8cde4d09b8ac50ce7329453`, tree
`dd546774c897c3567b500171496f1993f52371de`.
[Hai lượt cài mới](../.maturin/backtest-execution-audit-r65/aud-147/review.json)
dùng wheel trực tiếp và wheel dựng từ sdist AUD-133 vì src và
pyproject không đổi. Hai wheel giống nhau từng byte, dùng cùng
ELF AUD-146. Đạt 3.181/3.181 mỗi lượt, ID trùng với source và
trace trùng giữa hai bản cài. [RECORD và route](../.maturin/backtest-execution-audit-r65/aud-147/receipts/installed-records.json)
khớp 903 mục core, 5 mục native và 899 tệp package so với nguồn.
Trace gọi event_driven, backtest và simulate. Kiểm danh mục 51
method và 18 workload là đối chiếu khai báo. Đối chứng từ chối
native 0.4.5 đạt trên nguồn và hai bản cài. Slot check nhận việc
ngay, main sau 48 giây. [Cleanup](../.maturin/backtest-execution-audit-r65/aud-147/cleanup.json)
tăng 107.261.952 byte trống. Giữ log, checkpoint, artifact và
manifest. Cài lại trước khi chạy tiếp. Chưa suy rộng sang hàng
đợi thực trên sàn hay mọi chuỗi phản hồi. CI và phát hành tạm dừng.

**Đề xuất vòng 66, AUD-148–149.** Q121 và OMA kiểm một lệnh chase
qua nhiều lần đổi giá liên tiếp, amend thứ nhất được nhận, lần kế
bị từ chối, rồi cancel tranh với fill cuối. Đổi thứ tự receipt,
gửi lại ACK của revision trước khi đã có revision mới và kiểm
quyền ưu tiên với lệnh cạnh tranh. RI đối chiếu lịch sử lệnh con,
tài sản giữ, phí và NAV khi restore giữa các phản hồi. Exit cần
ca đối chứng sai ID, hồi quy và hai bản cài. Chờ duyệt.

### AUD-148–149 · Vòng 66 · Chuỗi amend và cancel

Bobby duyệt từ `a6170f1`, runtime `7650a95`. Q121 kiểm thứ tự
và định danh lệnh khi amend thứ nhất được nhận, lần kế tiếp bị
từ chối hoặc được nhận rồi hủy. OMA đối soát hai phía, lệnh chờ
cạnh tranh, phí và reserve. RI kiểm ACK cũ, duplicate, sai ID,
cutoff và khôi phục giữa phản hồi. AUD-148 dùng oracle độc lập,
Rust và hồi quy các route ảnh hưởng. AUD-149 cần hai bản cài
trên cùng native, ID và trace khớp, kiểm RECORD và rollback.
Dùng dữ liệu tổng hợp offline, 8/2 GiB, giữ 5 GiB và 100.000 inode.
Chỉ dọn scratch từng phase sau kiểm hash và tệp mở. Mỗi slot
primus-build giới hạn 3 CPU 8 GiB hoặc 2 CPU 6 GiB. Dừng CI và public.

#### AUD-148 · Quyền ghi trạng thái sau hai amend

[Đối chứng Rust trên vòng 65](../.maturin/backtest-execution-audit-r66/aud-148/receipts/unit-before.log)
xác nhận bốn gói sai lọt qua API của bộ điều khiển chase. Đây là
kiểm thử tiêm phản hồi ở Rust. Chưa có chứng cứ producer công khai
sinh ra các gói sai đó.

- Sau khi nhận revision 3, một rejection báo revision 1 hoặc một
  ACK loại đặt mới mang ID amend có thể kết thúc yêu cầu đang chờ.
- Một command đã được chấp nhận vẫn nhận thêm rejection mang
  report ID mới. Fill cuối cũng có thể dùng ID của amend trước
  và revision của amend mới.
- Q121 kiểm theo [command đã phát](../rust/crates/quantbt-engine/src/orders/algorithms_v1/reports.rs),
  kiểm kết quả mâu thuẫn trước khi đổi trạng thái, giữ retry cùng
  report ID và nội dung. Phân biệt revision đề nghị với revision
  đang được chấp nhận. Giữ nguyên ABI, checkpoint và ledger.
- [Tự kiểm bản đầu](../.maturin/backtest-execution-audit-r66/aud-148/receipts/unit-control.log)
  phát hiện ACK hủy sai revision vẫn qua, đồng thời từ chối nhầm
  phản hồi hủy ngoài thuật toán thuộc revision trước đến trễ.
  Đã tách cancel do chính chase phát khỏi cancel bên ngoài.
  [Lượt Rust trung gian](../.maturin/backtest-execution-audit-r66/aud-148/receipts/rust-test-native66.log)
  có một kỳ vọng sai của fixture. Bộ điều khiển giữ lý do dừng
  đầu tiên MAXIMUM_ATTEMPTS khi cancel bị từ chối, còn giữ bảy lot.

[Ma trận công khai](../tests/q12116/test_chase_revision_races.py)
có 320 tổ hợp và tám ca sai định danh. [Bản trước sửa](../.maturin/backtest-execution-audit-r66/aud-148/receipts/before.xml)
đạt 328/328. Mua tại 99 hoặc bán tại 101 khớp một lot. Đổi lên
revision 3 tại 100, khớp thêm một lot trước đối thủ. Khi lần sửa
tiếp bị từ chối, ba lot cũ vẫn đứng trước đối thủ tại 100. Nếu
được nhận thì ba lot chuyển sang giá 101 hoặc 99 và phải đợi
một lot ngoài tại giá mới. Chốt cancel lúc 18 hoặc 20 tùy receipt.
Print trước hiệu lực một ns khớp ba lot cuối. Tại mốc hiệu lực
cancel thắng tie trong profile này. ACK hủy đang bay sau fill hết
có phần dư bằng 0, không hoàn tiền lần hai. Kiểm cả hai ví,
phí từng fill, NAV và thứ tự thực thi khi ngắt tại tám mốc.

[32 checkpoint vòng 65](../.maturin/backtest-execution-audit-r66/aud-148/receipts/parents-native65b.log)
được [đọc tiếp trên bản sửa](../.maturin/backtest-execution-audit-r66/aud-148/receipts/continuations-native66c.log).
RI kiểm cùng command, revision, mốc công bố và nhận, lượng treo
và NAV trên hai chiều khi cắt tại 10, 13, 18 và 19. Kiểm soát này
áp dụng cho checkpoint hợp lệ. Không sửa lại lịch sử đã ghi sai.

**AUD-148 PASS_LOCAL_SCOPED.** [Kết quả nguồn](../.maturin/backtest-execution-audit-r66/aud-148/review.json)
trên native `d4671ef25e4325e649122e5f1438225071d9596ce91dec70bf05a43b17c49ba3`.
16 module, 2.953/2.953 ID gồm 328 ca mới và 2.625 hồi quy.
Rust đạt 1.287 gồm tám ca mới và 12 control chạy riêng. Clippy,
rustfmt, Ruff và từ chối native 0.4.5 đạt. [Cleanup](../.maturin/backtest-execution-audit-r66/aud-148/cleanup.json)
tăng 722.632.704 byte trống. Còn kiểm hai bản cài AUD-149.

#### AUD-149 · PASS_LOCAL_SCOPED · Hai bản cài vòng 66

Runtime `c5d1e4a3bab535b67f480ac408bff822c32ba190`, tree
`5afd3c9c1967a53d654a36c2acfad2ad0c002ceb`.
[Hai lượt cài mới](../.maturin/backtest-execution-audit-r66/aud-149/review.json)
dùng lại core 1.4.0 trực tiếp và dựng từ sdist AUD-133 vì src và
pyproject không đổi. Hai wheel giống nhau từng byte. Cùng native
0.4.6 AUD-148, mỗi lượt đạt 2.953/2.953, ID khớp source và trace
hai bản khớp nhau. [RECORD và import](../.maturin/backtest-execution-audit-r66/aud-149/receipts/installed-records.json)
khớp 903 mục core, 5 mục native và 899 tệp package so với nguồn.
Trace thực thi event_driven, backtest và simulate. Kiểm khai báo
51 method và 18 workload. Kiểm từ chối native 0.4.5 riêng trên
nguồn và hai bản cài. Hai slot nhận việc ngay. [Cleanup](../.maturin/backtest-execution-audit-r66/aud-149/cleanup.json)
tăng 107.302.912 byte trống. Giữ log, artifact và manifest, cần
cài lại nếu chạy lại. Chưa chứng nhận queue sàn hoặc mọi trình tự
điều khiển ngoài thuật toán. CI và public tiếp tục tạm dừng.

**Đề xuất vòng 67, AUD-150–151.** Q121 kiểm quyền hủy khi lệnh
đuổi giá và lệnh hủy từ chủ tài khoản cùng nhắm một child.
Đảo thứ tự gửi, hiệu lực và nhận khi một amend đang chờ hoặc
khi đã khớp một phần. OMA dùng một lệnh khác tranh số dư vừa
được giải phóng để bắt hoàn sớm hoặc hoàn hai lần. RI kiểm
thời điểm client biết và restore trước từng phản hồi. Exit cần
ca sai owner, oracle số nguyên, hồi quy và hai bản cài. Chờ duyệt.

### AUD-150–151 · Vòng 67 · Hủy đồng thời và tái sử dụng vốn

Bobby duyệt từ `7338d08`, runtime `c5d1e4a`. Q121 kiểm lệnh hủy
từ chủ tài khoản và deadline của chase khi amend đang chờ hoặc
đã khớp một phần. OMA kiểm thời điểm giải phóng, dùng lệnh khác
tranh cùng ví, oracle số nguyên cho mỗi phía. RI kiểm thứ tự
nhận, khôi phục trước và sau phản hồi. AUD-150 cần ca sai owner,
ca hợp lệ, kiểm hồi quy và Rust. AUD-151 đối chiếu ID, trace,
RECORD và native cũ trên hai vai trò core. Dữ liệu mô phỏng offline,
8/2 GiB, dự phòng 5 GiB và 100.000 inode. Mỗi slot primus-build
giới hạn 3 CPU 8 GiB hoặc 2 CPU 6 GiB. Dọn scratch từng phase sau
kiểm hash và tệp mở. CI và phát hành vẫn dừng.

**Đối chứng nghiệp vụ.** [Ma trận tài khoản](../tests/q12116/test_chase_cancel_authority.py)
chạy event_driven trên sổ spot mô phỏng, hai chiều, feedback incremental
và cumulative. 224 tổ hợp cạnh tranh vốn, 48 ca hủy trước khi có
child và bốn ca chiếm command ID. Kiểm batch, stream và cold restart
cho các đầu vào hợp lệ. Giới hạn ID áp dụng cho cả command chưa
phát trong vùng dành riêng của thuật toán.

- [Lỗi công khai trước sửa](../.maturin/backtest-execution-audit-r67/aud-150/receipts/native-probe-prior.log).
  Hủy ở 1 hoặc 2 khi chưa có child 100. Lệnh đó khớp một lot ở 3.
  Phản hồi UNKNOWN_ORDER tới 4 hoặc 5 mang lượng bằng 0. Trước sửa,
  native gán nhầm cho child mới và dừng với lỗi giảm lượng lũy kế.
  Q121 giữ nguyên rejection trong lịch sử lệnh và loại phản hồi
  chưa gắn lệnh khỏi cả dự toán số report và cập nhật thuật toán.
- [Năm ca Rust đỏ trước sửa](../.maturin/backtest-execution-audit-r67/aud-150/receipts/unit-before.log)
  phát hiện xung đột ID ở bộ điều khiển, mất revision khi hủy đến
  trước ACK amend, nhận revision lạ hoặc đã bị thay thế và chấp nhận
  hủy mà còn lượng làm việc. API lên lịch đã có guard vùng ID.
  Phản hồi ngoài có thể xác nhận giá và revision mới. Nếu hủy bị
  từ chối thì vẫn phải đợi ACK amend. Một rejection trễ có bằng
  chứng revision cũ được giữ trong lịch sử.
- [Mốc thực thi và nhận](../.maturin/backtest-execution-audit-r67/aud-150/receipts/clock-candidate.log).
  Mua năm lot tại 99, khớp một lot, phí một, còn 404 quote gồm 400
  giữ trước amend. Tại 9 chuyển sang 100 và giữ cả 404. Chủ tài
  khoản gửi hủy ở 11. Tại 13 sổ đã ghi chờ hủy, client còn thấy
  bốn lot làm việc. Tại 14 hủy thành công. Lệnh cạnh tranh ba lot
  đúng lúc đó giữ 303, còn 101. Lệnh sớm và muộn một ns đều thiếu
  vốn. ACK amend ở 16 không mở lại child. Bán kiểm tương ứng trên
  số dư base. Giá định giá cố định 100, phí một mỗi fill. Thứ tự
  tại cùng timestamp thuộc profile đã kiểm.
- RI đọc [32 checkpoint vòng 66](../.maturin/backtest-execution-audit-r67/aud-150/receipts/parents-native66c.log)
  [trên bản mới](../.maturin/backtest-execution-audit-r67/aud-150/receipts/continuations-native67.log).
  Cắt tại 8, 10, 13, 15. Kiểm SHA, caller state, hành động,
  revision, clock, lượng treo và NAV khi tiếp tục. Chỉ áp dụng
  cho các checkpoint hợp lệ, không sửa lịch sử từng bị dừng.

**AUD-150 PASS_LOCAL_SCOPED.** [Đối chứng cùng đầu vào](../.maturin/backtest-execution-audit-r67/aud-150/receipts/before.xml)
trên bản trước có 24 ca native lỗi và 24 ca client đạt.
[Bản sửa](../.maturin/backtest-execution-audit-r67/aud-150/review.json)
đạt 48/48 ca đó. Tổng 3.229/3.229 trên 17 module, gồm 276 ca mới và
đủ 2.953 ID vòng 66. Rust 1.293 gồm sáu ca mới và 12 control riêng.
Clippy, rustfmt, Ruff và từ chối native 0.4.5 đạt. ELF mới
`06b803605245885e7126ab3c8347478fe4477dfa40ae42b98f3924cc19509ae8`.
[Cleanup](../.maturin/backtest-execution-audit-r67/aud-150/cleanup.json)
tăng 687.456.256 byte trống. Còn kiểm hai bản cài AUD-151.

#### AUD-151 · PASS_LOCAL_SCOPED · Hai bản cài vòng 67

Runtime `542b5649ef214bee1fb4b969de612776e1dc93cf`, tree
`7e678b528cc15511bce7879ca0bd2a59f7c9a07e`.
[Hai bản cài](../.maturin/backtest-execution-audit-r67/aud-151/review.json)
dùng core AUD-133 trực tiếp và dựng từ sdist vì src và pyproject
giữ nguyên, cùng ELF AUD-150. Mỗi lượt đạt 3.229/3.229. ID khớp
nguồn, trace hai lượt trùng nhau. [Kiểm RECORD](../.maturin/backtest-execution-audit-r67/aud-151/receipts/installed-records.json)
khớp 903 mục core, năm mục native và 899 tệp package với nguồn.
Ba method thực chạy là event_driven, backtest, simulate. Kiểm
danh mục 51 method và 18 workload. [Đối chứng native 0.4.5](../.maturin/backtest-execution-audit-r67/aud-151/receipts/records-launch.log)
đạt trên nguồn và cả hai bản cài. Slot chính bận nên hai lượt cài
chạy nối tiếp ở slot check. Lượt thứ hai bắt đầu sau 416 giây.
[Cleanup](../.maturin/backtest-execution-audit-r67/aud-151/cleanup.json)
tăng 107.282.432 byte trống. Giữ log, artifact và biên nhận.
Phải cài lại nếu chạy lại. Chưa chứng nhận hàng đợi tại sàn hay
mọi chính sách phân chia lệnh. CI và phát hành tiếp tục tạm dừng.

**Đề xuất vòng 68, AUD-152–153.** Q121 kiểm TWAP khi phản hồi hủy
lệnh con cũ tới sát lúc phát lệnh con tiếp theo, có partial fill
hoặc khớp hết trước khi hủy. OMA kiểm tổng lượng từng lệnh con,
phí, reserve và giới hạn của lệnh mẹ khi một lệnh khác tranh vốn.
RI kiểm nhận trễ, lặp phản hồi và khôi phục qua ranh giới hai
lệnh con. Exit cần oracle độc lập, sai ID, hồi quy và hai bản cài.
Chờ duyệt.

### AUD-152–153 · Vòng 68 · TWAP qua hai lệnh con

Bobby duyệt từ `ed8e5d0`, runtime `542b564`. Q121 kiểm lệnh hủy
đang chờ khi khớp một phần hoặc hết, lịch phát lệnh con và trần
lệnh mẹ. OMA kiểm lệnh khác tranh cùng ví, dùng oracle số nguyên
cho lượng, reserve, phí và tài sản. RI kiểm nhận trễ, lặp phản hồi,
sai định danh và restore. AUD-152 cần đối chứng, hồi quy và Rust.
AUD-153 kiểm hai bản cài, ID, trace, RECORD, ELF và native cũ.
Dữ liệu tổng hợp offline. Budget 8/2 GiB, tối thiểu 5 GiB và
100.000 inode trống. Dọn scratch riêng sau kiểm hash và tệp mở.
Giữ CI và phát hành tạm dừng.

**Phát hiện AUD-152.** [Bốn ca đỏ trên Rust vòng 67](../.maturin/backtest-execution-audit-r68/aud-152/receipts/unit-before.log)
tại `AlgorithmStateV1::on_report`. Bộ điều khiển nhận hủy sai revision,
hủy còn lượng working, kết quả hủy đảo chiều bằng report ID khác
và ACK đặt lệnh mang ID hủy. Dữ kiện bất hợp lệ có thể làm sai
quyền phát lệnh con. [Đối chứng public](../.maturin/backtest-execution-audit-r68/aud-152/receipts/before.xml)
trên native vòng 67 đạt 92/92 ca đã chọn. Chưa có bằng chứng
matcher tạo các phản hồi sai này trong giao dịch hợp lệ.

Q121 dùng chung kiểm tra command và revision với chase. Mỗi lệnh
con slicing giữ nguyên revision. Bản ghi terminal không được thay
đổi số đã khớp ở snapshot mới hơn nếu thiếu correction hoặc
reconciliation. Lặp nguyên report là no-op. Phạm vi áp dụng gồm
cả slicing ngoài TWAP vì chung bộ nhận report. Không đổi cadence.
Hai fixture Rust cũ từng gắn fill vào command hủy và từ chối lại
lệnh đã nhận. [Đối chiếu producer](../.maturin/backtest-execution-audit-r68/aud-152/receipts/details-prior.log)
theo `execution_report`. Giữ hai đầu vào sai làm ca âm và kiểm
lại dòng hợp lệ với ID place cho fill và ID riêng của chủ tài
khoản cho lần hủy bị từ chối.

[Ma trận mới](../tests/q12116/test_twap_slice_boundary.py) dùng
năm lot, mỗi lệnh tối đa ba lot, slot 2, 8, 14 và hạn 20. Khớp
một lot ở 4, yêu cầu hủy ở 8, khớp thêm 0, 1 hoặc 2 ở 9. Nếu khớp
hết thì chỉ còn hai lot được phát. Nếu còn dư thì lệnh hủy có
hiệu lực ở 10. Native biết ở 10, client nhận ở 10, 12, 13, 14,
15 hoặc 19. Một print cùng mốc nhận đã diễn ra trước lúc phát
lệnh con trong profile này. Slot lỡ không được phát bù hàng loạt.
OMA kiểm hai chiều trên ví 505 quote và 5 base. Lệnh khác tranh
ba lot ở 9, 10, 11. Tính phí một mỗi fill, mark 100. Kiểm lượng
được giữ, lượng thực khớp từng lệnh, tiền tự do và NAV. RI kiểm
batch, stream, cold restore, incremental và cumulative, gồm cả
lặp phản hồi. [Hướng dẫn](../docs/upgrades/q121-10/policy_examples.md).

**AUD-152 PASS_LOCAL_SCOPED.** [Source](../.maturin/backtest-execution-audit-r68/aud-152/review.json)
đạt 3.825/3.825 trong 18 module. Đủ 3.229 ID vòng 67 và 596 ca
mới gồm 576 tổ hợp, 14 ca sai định danh và sáu ca lặp ACK.
[32 checkpoint vòng 67](../.maturin/backtest-execution-audit-r68/aud-152/receipts/parents-native67.log)
khớp [khi chạy tiếp](../.maturin/backtest-execution-audit-r68/aud-152/receipts/continuations-native68.log)
về SHA checkpoint, caller state, command, report và NAV. Ngắt ở
8, 9, 10, 13 với ACK tới 14. Rust đạt 1.300 gồm bảy ca mới và
12 control chạy riêng. Clippy, rustfmt, Ruff, từ chối native 0.4.5
đạt. ELF `5267e6d972c82fafc461f023cbd6cccb212840c83470074dd869928305fdcf31`.
[Cleanup](../.maturin/backtest-execution-audit-r68/aud-152/cleanup.json)
tăng 687.046.656 byte trống. Còn đối chiếu hai bản cài.

#### AUD-153 · PASS_LOCAL_SCOPED · Hai bản cài vòng 68

Runtime `aa5a1c841dd6c5d06cc77099c67d203d539876f9`, tree
`2cad25b0702f3d1b3aa94b6fd2a5da74d6fbff54`. [Hai lượt cài](../.maturin/backtest-execution-audit-r68/aud-153/review.json)
dùng lại hai wheel core AUD-133 giống nhau từng byte vì src và
pyproject không đổi, cùng native AUD-152. Đạt 3.825/3.825 mỗi lượt,
ID khớp nguồn và trace hai bản trùng nhau. [RECORD và import](../.maturin/backtest-execution-audit-r68/aud-153/receipts/installed-records.json)
khớp 903 mục core, năm mục native và 899 tệp package với nguồn.
Các method thực thi gồm event_driven, backtest và simulate.
Danh mục khai báo 51 method, 18 workload. [Từ chối native 0.4.5](../.maturin/backtest-execution-audit-r68/aud-153/receipts/records-launch.log)
đạt trên nguồn và cả hai bản cài. Slot check chạy hai lượt nối tiếp,
lượt sdist bắt đầu sau 520 giây do giới hạn RAM và slot chính bận.
[Cleanup](../.maturin/backtest-execution-audit-r68/aud-153/cleanup.json)
tăng 112.218.112 byte trống. Giữ artifact, log và hash. Cần cài
lại trước khi chạy lại. Không còn lỗi đã tái hiện chưa xử lý
trong ma trận này. Chưa chứng nhận mô hình queue của sàn hoặc mọi
chuỗi correction. CI và phát hành vẫn dừng.

**Đề xuất vòng 69, AUD-154–155.** Q121 kiểm correction hoặc
reconciliation đến sau khi lệnh con kế tiếp đã giữ vốn hoặc
khớp một phần. Kiểm số lượng tăng và giảm, trường hợp vượt trần
phải dừng và hủy đúng phần còn treo, không đảo fill đã xảy ra.
OMA đối soát phí, cash và reserve theo từng posting. RI kiểm
cutoff, retry và restore. Phân biệt route nhận correction thực
với kiểm trực tiếp controller. Exit cần oracle độc lập, ca âm,
hồi quy và hai bản cài. Chờ duyệt.

### AUD-154–155 · Vòng 69 · Điều chỉnh sau khi phát lệnh con

Bobby duyệt từ `b5d1ec0`, runtime `aa5a1c8`. Q121 kiểm trực tiếp
controller slicing khi correction hoặc reconciliation đến sau
lệnh con tiếp theo. OMA dùng lệnh độc lập qua recorded reports
để kiểm ví spot, phí và reserve sau từng sự kiện. RI kiểm cutoff,
retry và restore. RecordedAlgorithmOrderBundleV2 chỉ nhận
ActualFillBracket và từ chối correction. Không mở rộng hợp đồng.
AUD-154 cần ca âm, oracle, hồi quy và Rust. AUD-155 cần ID, trace,
RECORD, ELF và rollback trên hai bản cài. Dữ liệu tổng hợp offline,
ngân sách 8/2 GiB và dự phòng 5 GiB, 100.000 inode. Giới hạn
primus-build theo slot, dọn scratch riêng sau kiểm hash và tệp mở.
CI và phát hành vẫn dừng.

**Q121 · Controller.** [Ba ca đỏ](../.maturin/backtest-execution-audit-r69/aud-154/receipts/unit-before.log)
tái hiện trực tiếp trên AlgorithmStateV1. [Kiểm quyền](../rust/crates/quantbt-engine/src/orders/algorithms_v1/reports.rs)
chặn ID hủy thay cho ID đặt, thay số lượng đã chấp nhận và
khôi phục phần treo đã đóng. Cả Corrected và Reconciled đều
phải khớp lệnh gốc cùng revision. Từ chối thay đổi trái với
quyết định từ chối đặt trước đó. Snapshot cũ đến muộn không
thay thế trạng thái mới hơn. [Kiểm trần](../rust/crates/quantbt-engine/src/orders/algorithms_v1/tests.rs)
gồm 40 tổ hợp trên mục tiêu sáu lot. Con đầu khớp một rồi hủy,
con sau nhận bốn, đã khớp 0, 1, 3 hoặc 4. Khi tổng sửa của con
đầu cộng bốn vượt sáu, dừng phát, yêu cầu hủy đúng một lần
nếu còn treo, giữ toàn bộ fill. Khi giảm thì chỉ được phát
phần còn thiếu tại slot hợp lệ. Đây là kiểm trực tiếp controller.

**Q121 · Recorded orders.** [Chín lỗi trên 24 ca](../.maturin/backtest-execution-audit-r69/aud-154/receipts/prior-confirm.log)
ở native vòng 68. Lệnh 10 khớp lúc 5, hủy lúc 6. Bản xác nhận
không mang bút toán lặp lại tổng tại 5, công bố ở 9, nhận ở 16.
Runtime cũ coi đó là một mốc kinh tế mới và từ chối correction
của fill gốc ở 10 khi đổi lượng. [Sửa lifecycle](../rust/crates/quantbt-engine/src/orders/lifecycle_v1/reports.rs)
chỉ nhận xác nhận có tổng dương giữ nguyên, revision hiện hành,
sequence tăng và thứ tự kinh tế trước hủy hoặc hết hạn. Giữ
giới hạn cùng timestamp. Sau sửa bước đầu, [cold restore còn lỗi](../.maturin/backtest-execution-audit-r69/aud-154/receipts/intermediate.log).
[Kiểm checkpoint](../rust/crates/quantbt-engine/src/account/carry/orders/observed/checkpoint.rs)
nay buộc phần treo và phần đã đóng trùng receipt trước đó,
bảo toàn tổng đã nhận và không phát sinh tiền hay phí.

**OMA và RI.** [369 ca mới](../tests/q12116/test_slice_correction_boundary.py)
trên hai lệnh độc lập. Dựng lại Available và Reserved mỗi lần
ghi, đối chiếu từng reservation, chênh phí có dấu, lượng tồn
và NAV với mark cố định 100. Lệnh đầu sửa thành 0, 1, 2 hoặc
4 lot giá 97. Lệnh sau giữ ba lot giá 100, khớp 0, 1 hoặc 3
tại 99. Phí một mỗi lot. 240 ca retry và restore, 96 ca kiểm
client trước và sau nhận, 24 ca xác nhận muộn, tám ca sức mua
và một ca từ chối dùng recorded algorithm cho TWAP. Với 404
quote, sửa lên hai lot sau khi lệnh sau khớp một, kết quả là
−94 khả dụng, 202 giữ, ba base, NAV 408. [Thử mua thêm](../.maturin/backtest-execution-audit-r69/aud-154/receipts/spend-before.log)
cần 101, bị từ chối khi còn 100 và nhận khi đủ 101. Số dư âm do
sự kiện đã ghi nhận không cấp quyền vay.

**Chuyển phiên.** [32 checkpoint](../.maturin/backtest-execution-audit-r69/aud-154/receipts/parents-native68.log)
tại 7, 8, 10, 13 khớp [sau nâng cấp](../.maturin/backtest-execution-audit-r69/aud-154/receipts/continuations-native69c.log)
về ID, caller state, lệnh, report, số dư và NAV. [Sáu ca chuyển phiên bổ sung](../.maturin/backtest-execution-audit-r69/aud-154/receipts/continue-old-native69c.log)
đều đọc được. Ba ca ngắt ở 8 tiếp tục đúng. Ba ca ngắt ở 9
đã lưu sai phân loại vẫn từ chối correction khi chạy tiếp.
Q121 giữ lịch sử cũ nguyên trạng. Người dùng cần [replay từ trước xác nhận](../docs/upgrades/q121-10/policy_examples.md#late-changes-to-a-slice)
với đúng nguồn. Không tự diễn giải lại snapshot lịch sử.

**AUD-154 PASS_LOCAL_SCOPED.** [Source](../.maturin/backtest-execution-audit-r69/aud-154/review.json)
đạt 4.292/4.292 trong 28 module, gồm 3.825 ID vòng 68, 98 ca
hồi quy bổ sung và 369 ca mới. Rust đạt 1.307 gồm bảy ca mới
và 12 ca tách riêng. Clippy, rustfmt, Ruff và kiểm từ chối native
0.4.5 đạt. ELF `c084b1389608de651fa6a011eb677df18061b2a59fca4db6d02f282196bfc9ab`.
[Cleanup](../.maturin/backtest-execution-audit-r69/aud-154/cleanup.json)
tăng 758.181.888 byte trống. AUD-155 đối chiếu hai bản cài.

#### AUD-155 · PASS_LOCAL_SCOPED · Hai bản cài vòng 69

Runtime `41f90ad5a1eed831be6af3db97eba697da321a98`, tree
`5d1f5e8d5e9ef55e821671d94f8ea26f005fa152`. [Biên nhận](../.maturin/backtest-execution-audit-r69/aud-155/review.json)
4.292/4.292 trên từng bản cài. Hai core AUD-133 trực tiếp và
dựng từ sdist giống nhau từng byte, dùng lại vì src và pyproject
không đổi. Native AUD-154 cùng ELF ở cả hai lượt. Kiểm từng
ID với source, so trace hai lượt, [RECORD](../.maturin/backtest-execution-audit-r69/aud-155/receipts/installed-records.json)
903 mục core và năm mục native, 899 tệp package khớp nguồn.
Ba method thực chạy là event_driven, simulate và backtest.
51 method và 18 workload là kiểm danh mục. [Kiểm từ chối native cũ](../.maturin/backtest-execution-audit-r69/aud-155/receipts/records-launch.log)
dùng ca delayed pool trên native 0.4.5. [Cleanup](../.maturin/backtest-execution-audit-r69/aud-155/cleanup.json)
tăng 98.918.400 byte trống. Hai slot chạy song song.

Hoàn tất phạm vi duyệt. Không có thay đổi trong quyền dùng
recorded algorithm hay chứng nhận venue. Vẫn cần replay trước
xác nhận nếu checkpoint cũ đã lưu sai phân loại. CI và phát hành
vẫn dừng.

**Đề xuất vòng 70, AUD-156–157.** RI kiểm trường hợp client nhận
correction trước fill gốc và nhiều revision về sai thứ tự.
Q121 đối chiếu thứ tự công bố, trùng ID, quyền phát lệnh và
retry. OMA kiểm số dư nhìn thấy, sức mua, phí và reserve theo
từng receipt. So batch và cold restore ở từng khoảng trống,
đối chứng lịch sử đủ, thiếu hoặc mâu thuẫn. Giữ nguyên route
và quyền hiện hành. Exit cần ca mới, ca âm, hồi quy chịu ảnh
hưởng, hai bản cài và cleanup. Chờ phê duyệt.

### AUD-156–157 · Vòng 70 · Correction đến trước báo cáo gốc

Bobby duyệt trên `cd75630`, runtime `41f90ad`. Theo
[hợp đồng chiếu delta](../docs/upgrades/q121-08/work-journal.md)
RI kiểm độ trễ, thứ tự và mask của từng snapshot client. OMA
dựng lại số dư từ các delta đã nhận, đối chiếu ledger thực tại
từng publication, phí, reserve và sức mua. Q121 kiểm authority,
retry, chuỗi revision, gap, trùng ID, checkpoint trước và sau
receipt. Dùng dữ liệu tổng hợp, giữ nguyên route và quyền. Exit
AUD-156 cần oracle độc lập, ca âm, so batch với cold restore và
hồi quy chịu ảnh hưởng. AUD-157 kiểm hai vai trò wheel với cùng
ELF, ID, trace, RECORD, import và rollback. Mỗi phase dọn riêng
scratch sau kiểm hash và tệp mở. Ngân sách 8/2 GiB, dự phòng 5 GiB
và 100.000 inode, primus-build offline. CI và phát hành vẫn dừng.

**Q121 · Chase.** [Bốn ca lỗi trước sửa](../.maturin/backtest-execution-audit-r70/aud-156/receipts/unit-before.log)
qua AlgorithmStateV1 trực tiếp. Correction đóng lệnh đến trước ACK
để lại revision 1 thay vì 3. Controller còn chấp nhận correction
gắn nhầm lần sửa, dựa trên amendment đã bị từ chối hoặc gán lại
lượng treo cho lệnh đóng. [Sửa tại nơi nhận report](../rust/crates/quantbt-engine/src/orders/algorithms_v1/reports.rs)
để ràng buộc cả Corrected và Reconciled với ID place hoặc amend,
revision và lượng đã nhận. Giá mới lấy từ lệnh sửa. Giữ pending
khi khớp một phần. Cho phép sửa fill đời cũ dưới đúng điều khoản
gốc mà không đổi giá đang treo. [Sáu ca Rust](../rust/crates/quantbt-engine/src/orders/algorithms_v1/tests.rs)
kiểm hai chiều, đảo thứ tự, ID hủy, xung đột và retry nguyên trạng.
[Hướng dẫn Chase](../docs/upgrades/q121-10/policy_examples.md#corrections-and-chase-amendments).
Không thêm quyền chạy Chase trên recorded algorithm.

**RI và OMA · Đơn hàng spot độc lập.** [Ma trận mới](../tests/q12116/test_inverted_correction_receipts.py)
gồm 120 tổ hợp hai chế độ báo cáo, có hoặc không hủy, năm cặp
số lượng và sáu hoán vị receipt. Gốc một lot giá 100, correction
giá 97 rồi 96. Kinh tế lúc 5, công bố ở 5, 10, 12, nhận ở 14,
18, 20 theo hoán vị. Một lệnh khác khớp một lot giá 99 còn giữ
202. Phí một mỗi lot. So batch với stream ngắt ở 9, 11, 13, 15,
19, 21, kiểm receipt, mask, tiền, phí, posting và NAV. [Lượt dò đầu](../.maturin/backtest-execution-audit-r70/aud-156/receipts/stream-old.log)
dùng sai root ở lần restore thứ hai. [Đối chứng đúng root](../.maturin/backtest-execution-audit-r70/aud-156/receipts/rebound-old.log)
qua cả 16 ca trên runtime cũ. Giữ cả hai log.

Thêm 16 ca trùng mốc, bốn ca đổi dữ liệu chưa nhận, tám ca
sức mua và 12 ca từ chối lịch sử hỏng. [Quy tắc receipt](../docs/upgrades/q121-08/public-order-contract.md#receiving-a-revision-before-its-fill)
giữ chênh lệch có dấu và che tổng khi thiếu chi tiết. Ví dụ
sau khi hủy, sửa về 0 rồi tăng lên 3, client đã nhận lần
đầu có 498 quote ở 15 nhưng ví thực còn 207. Lệnh cần 303
bị chặn, cần 202 được nhận. Chiều ngược lại client thấy 204
nhưng thực có 498. Lệnh thử do callback gửi độc lập với số
dư, không dùng ví thực làm tín hiệu. [24 checkpoint vòng 69](../.maturin/backtest-execution-audit-r70/aud-156/receipts/parents-native69c.log)
tại 15 và 19 khớp [khi chạy tiếp](../.maturin/backtest-execution-audit-r70/aud-156/receipts/continuations-native70.log)
về SHA, caller, snapshot nhận tiếp theo, báo cáo, số dư và NAV.

**AUD-156 PASS_LOCAL_SCOPED.** [Nguồn](../.maturin/backtest-execution-audit-r70/aud-156/review.json)
đạt 4.509/4.509 trong 33 module gồm 4.292 ID vòng 69, 57 hồi
quy bổ sung và 160 ca mới. Rust 1.313/1.313 gồm 12 ca chạy
riêng. Clippy, rustfmt, Ruff và kiểm từ chối native 0.4.5 đạt.
ELF `84026c28214403cf3dcf8b7d7c11d3f4240c2f18dac00a59c865658ef248c979`.
[Cleanup](../.maturin/backtest-execution-audit-r70/aud-156/cleanup.json)
tăng 687.489.024 byte trống. Tiếp AUD-157 trong phạm vi đã duyệt.

#### AUD-157 · PASS_LOCAL_SCOPED · Hai bản cài vòng 70

Runtime `79651507542100f6baee1dd032b40090bfac7d32`, tree
`4f42b57dc99384799ef51cc8b9e2b27f6c33f7c4`. [Biên nhận](../.maturin/backtest-execution-audit-r70/aud-157/review.json)
4.509/4.509 cho từng bản cài. Dùng lại hai core AUD-133 có
cùng SHA vì src và pyproject không đổi, cài mới cùng native
AUD-156. So ID với nguồn và trace 3.930 ca có gọi method được
theo dõi giữa hai bản. [RECORD và import](../.maturin/backtest-execution-audit-r70/aud-157/receipts/installed-records.json)
903 mục core và năm mục native, 899 tệp khớp nguồn. Đã chạy
event_driven, simulate, backtest. 51 method và 18 workload
là kiểm danh mục. [Từ chối native 0.4.5](../.maturin/backtest-execution-audit-r70/aud-157/receipts/records-launch.log)
đạt với delayed pool. Hai lượt dùng slot check nối tiếp khi
main bận. Lượt thứ hai bắt đầu sau 828 giây. [Cleanup](../.maturin/backtest-execution-audit-r70/aud-157/cleanup.json)
tăng 107.278.336 byte trống. Hoàn tất phạm vi duyệt, không còn
lỗi tái hiện mở trong ma trận. Không chứng nhận Chase trên
recorded algorithm, các profile ngoài ma trận hay parity venue.
CI và phát hành vẫn dừng.

**Đề xuất vòng 71, AUD-158–159.** OMA kiểm quyền bán spot khi
fill mua bị sửa giảm sau khi lệnh bán đã giữ hoặc tiêu một phần
base. Kiểm phí bằng base, rebate, hai lệnh bán cạnh tranh và
biên thiếu một lot. Q121 kiểm tính nguyên tử khi từ chối lịch sử
mâu thuẫn, amend và cancel. RI kiểm trước và sau từng receipt,
retry và cold restore. Exit cần oracle theo từng ví, đối chứng
âm, hồi quy bị ảnh hưởng, hai bản cài và cleanup. Chờ duyệt.

### AUD-158–159 · Vòng 71 · Quyền bán sau khi sửa fill mua

Bobby duyệt trên e488ee8. OMA dựng hai lệnh bán spot cùng ví,
tách base còn giữ, lượng đã tiêu, phí dương và rebate. Dùng
phép cộng số nguyên độc lập kiểm sát ngưỡng một lot trước và sau
sửa mua. Q121 kiểm lịch sử reduce-only và nguyên tử từng báo cáo,
amend, cancel và retry. RI kiểm quyền thấy từng delta tại receipt
và qua cold restore. Giữ hợp đồng [recorded spot](../docs/upgrades/q121-08/public-order-contract.md).
Exit AUD-158 cần ca mới, đối chứng âm, hồi quy chịu ảnh hưởng,
kiểm nguồn và cleanup. AUD-159 cần trùng ID trên wheel trực tiếp
và wheel từ sdist, xác minh RECORD, ELF, trace và rollback.
Ngân sách 8 và 2 GiB, dự phòng 5 GiB và 100.000 inode. Chỉ dọn
scratch riêng đã kiểm kê. Giữ artifact, probe, JUnit và log lỗi.

#### AUD-158 · PASS_LOCAL_SCOPED · Quyền bán và sửa giảm

[Đối chứng trước sửa](../.maturin/backtest-execution-audit-r71/aud-158/receipts/red.log)
trên native AUD-156. 8/16 ca lỗi, hai kiểu báo cáo. Mua 10, hai
lệnh giữ 4 và 3, sửa mua còn 6 làm ví còn −1 khả dụng. AMEND từ 4
xuống 3 bị chặn dù hoàn đúng phần giữ cũ đủ để tài trợ cả hai.

Q121 và OMA sửa [capacity](../rust/crates/quantbt-engine/src/account/carry/orders/quantities.rs)
và [reserve](../rust/crates/quantbt-engine/src/account/carry/orders/resources.rs).
Chỉ dự tính hoàn phần giữ của đúng lệnh giảm tổng theo lot, trừ nợ
và mọi quyền khác. Yêu cầu cấp đủ phần còn lại và phí theo từng
vai trò. Khi mua chỉ còn 5, sửa 4 thành 3 vẫn thiếu một, giữ
revision và hai khoản đặt trước. Lệnh cũ không được tiêu khi
available âm. Hủy không tài trợ ngược một giao dịch. Phí dương
cùng rebate vẫn cần đủ lượng gộp trước khi hưởng rebate.
[Hợp đồng công khai](../docs/upgrades/q121-08/public-order-contract.md).

[102 ca mới](../tests/q12116/test_spot_sell_rights_after_bust.py)
kiểm hai ví theo số nguyên. RI so 14 chuỗi ở từng mốc t4–25,
retry và sáu lần cold restore mỗi chuỗi. Hai lượt thử đầu so
ordinal của batch với stream có callback. [Đối chứng](../.maturin/backtest-execution-audit-r71/aud-158/receipts/operation-metadata.log)
cho thấy ID causation/correlation nội bộ cũng phụ thuộc dispatch.
Giữ so sánh tuyệt đối trên cùng luồng với và không restore. Khi
thêm retry kiểm các bút toán, trạng thái lệnh và số dư, cho phép
dịch số thứ tự sự kiện. Giữ log kiểm nhầm nhánh ghi checkpoint
của driver, 24 tệp cũ không bị ghi đè. [Đọc tiếp](../.maturin/backtest-execution-audit-r71/aud-158/receipts/continuations-native71.log)
đạt 24/24 tại t11 và t12, gồm quyền sửa mới trên dữ liệu cũ.

[Nguồn](../.maturin/backtest-execution-audit-r71/aud-158/review.json)
3.507/3.507 trên 23 module, 3.405 hồi quy gồm 251 ID vòng 70
trong các module chọn lại. Rust 1.313 gồm 12 đối chứng tách riêng,
Clippy đạt. [Cleanup](../.maturin/backtest-execution-audit-r71/aud-158/cleanup.json)
tăng 687.443.968 byte trống. Không mở quyền cho lệnh mới, thay
đổi mục tiêu tính theo quote hay xác nhận parity venue.

#### AUD-159 · PASS_LOCAL_SCOPED · Hai bản cài vòng 71

[Biên nhận](../.maturin/backtest-execution-audit-r71/aud-159/review.json)
trên runtime `4be730d98e0fd026fa459779805898ee3a81c120`,
tree `68dbf5c7e531f7c6b9096237f28b875deb850fe8`. Hai wheel core
AUD-133 giống từng byte, 899 tệp khớp source. Cùng ELF AUD-158
`f5a5afaa3b72be2a44527771f8cf0ca423ccdf790894bc10c95c317827a2de28`.
Mỗi vai trò đạt 3.507/3.507, cùng ID với nguồn và cùng trace
giữa hai bản cài. [RECORD và route](../.maturin/backtest-execution-audit-r71/aud-159/receipts/installed-records.json)
xác minh 903 mục core và 5 native mỗi bản. Ba method có gọi
thực tế là backtest, event_driven và simulate. Kiểm từ chối
native 0.4.5 cho delayed pool đạt riêng ở cả hai bản.
Slot check chạy nối tiếp khi main bận, lượt thứ hai bắt đầu
sau 488 giây. [Cleanup](../.maturin/backtest-execution-audit-r71/aud-159/cleanup.json)
tăng 107.286.528 byte trống. Chưa có lỗi tái hiện còn mở trong
ma trận này. CI và phát hành tiếp tục dừng.

**Đề xuất vòng 72, AUD-160–161.** OMA kiểm hai market dùng chung
base nhưng khác quote sau correction mua. Cho cả hai lệnh bán
cùng sửa giảm sát lúc lãi vay, phí hoặc rebate được ghi nhận.
Q121 hoán vị amend, cancel, partial fill và sửa lần hai tại
cùng timestamp có thứ tự xác định. RI kiểm số dư và quyền
từng lệnh tại receipt, retry và restore giữa hai lần sửa.
Exit cần oracle riêng cho ba ví, kiểm không cấp trùng một lot,
đối chứng âm, hồi quy chịu ảnh hưởng, hai bản cài và cleanup.
Chờ duyệt.

### AUD-160–161 · Vòng 72 · Hai market chung base qua hai lần sửa

Bobby duyệt trên e0177d6. OMA dùng hai cặp spot có chung base,
hai quote riêng và oracle số nguyên cho từng ví. Kiểm khoản vay,
lãi, phí và rebate khi cả hai seller cùng đổi lượng. Q121 kiểm
thứ tự có thẩm quyền tại cùng timestamp, sửa lần hai, partial,
amend, cancel, giữ quyền từng lệnh và từ chối nguyên tử. RI kiểm
từng receipt, retry, checkpoint giữa hai lần sửa và cold restore.
Theo [hợp đồng recorded](../docs/upgrades/q121-08/public-order-contract.md).
Exit AUD-160 cần ca mới, đối chứng âm và hồi quy chịu ảnh hưởng.
AUD-161 đối chiếu cùng ID, RECORD, hash ELF, trace, rollback
trên wheel trực tiếp và wheel từ sdist. Ngân sách 8 và 2 GiB,
dự phòng 5 GiB và 100.000 inode, chỉ dọn scratch đã kiểm kê.
Giữ log lỗi, JUnit, artifact và checkpoint. CI và phát hành dừng.

#### AUD-160 · PASS_LOCAL_SCOPED · Quyền trên base chung

[Đối chứng âm](../.maturin/backtest-execution-audit-r72/aud-160/receipts/red.log)
trên AUD-158 tái hiện 68 lỗi trong 80 ca. Mua 10 sửa còn 6,
hai market giữ 4 và 3. Khi vay 2, ví còn 1 khả dụng nhưng chỉ
sở hữu 6. Trước sửa, market thứ hai bán 3 được, để lại đúng
3 cho lệnh đang giữ 4. Khi chỉ đủ giữ 2, AMEND cũng có thể
nhận 3 rồi chỉ giữ 2. Lãi cộng dồn gây lệch tương tự.

OMA dùng chung [phép tính quyền bán](../rust/crates/quantbt-engine/src/account/native_currency/types.rs)
cho mô phỏng, report gốc và lịch sử sửa. Trừ đồng thời nợ gốc,
lãi, phải trả và các khoản giữ khác. Tính đủ debit trước rebate.
Q121 chặn sửa thiếu tài trợ khi đang thiếu base sở hữu, kiểm
token theo posting thực của từng lệnh khi đọc checkpoint.
[Hợp đồng](../docs/upgrades/q121-08/public-order-contract.md)
ghi cách xử lý phiên cũ. [24 checkpoint vòng 71](../.maturin/backtest-execution-audit-r72/aud-160/receipts/continuations-native72.log)
gồm 12 tiếp tục đúng và 12 bị từ chối do vi phạm quyền gốc hoặc
lịch sử đã sửa. Không đổi schema.

[168 ca mới](../tests/q12116/test_spot_cross_market_revision_rights.py)
bao gồm đảo thứ tự đầu vào, sửa hoặc hủy t14/15/16, hai report
cùng t15, rebate trước và sau bên trả phí. RI kiểm 24 chuỗi
incremental và cumulative qua bốn lần restore mỗi chuỗi. Lượt
đầu oracle thiếu hai receipt t6 và t7, đã thêm kiểm khoản vay
và giữ quote trước dải t10–27. Mỗi chuỗi đối chiếu cả tiền,
quyền, phí, lịch sử posting, retry và NAV cuối 1.995, hai ví
quote 1.425 và 170, ví base 7 trừ gốc 2 và lãi 1, giá 100.

[Nguồn](../.maturin/backtest-execution-audit-r72/aud-160/review.json)
4.129/4.129 trên 25 module gồm đủ 3.507 ID vòng 71, 454 hồi quy
bổ sung và 168 ca mới. Rust 1.313 gồm 12 đối chứng chạy riêng,
Clippy đạt, còn cảnh báo Cargo về kế thừa lints của manifest
native như vòng 71. [Cleanup](../.maturin/backtest-execution-audit-r72/aud-160/cleanup.json)
tăng 687.194.112 byte trống. Chỉ kết luận cho các profile spot
đã kiểm. Không suy rộng sang mọi nhóm correction hoặc parity sàn.

#### AUD-161 · PASS_LOCAL_SCOPED · Hai bản cài vòng 72

[Biên nhận](../.maturin/backtest-execution-audit-r72/aud-161/review.json)
trên runtime `5ff6ff586ad0f1c5cf304725436817ec7e51e618`,
tree `266aa2bd2000f60bd47851deead5e3e103ef5af6`. Core AUD-133
không đổi, 899 tệp trùng source, hai wheel giống từng byte.
Cùng ELF AUD-160
`02e868a6ea09602aa4f4477cc0090ae97d42f204fdc71c2e56d332475dff83c7`.
Mỗi bản 4.129/4.129, trùng ID với nguồn và trace giữa hai bản.
[RECORD](../.maturin/backtest-execution-audit-r72/aud-161/receipts/installed-records.json)
kiểm 903 mục core, 5 native mỗi bản. Các method có gọi thực tế
là backtest, event_driven và simulate. Từ chối native 0.4.5 khi
yêu cầu delayed pool đạt riêng ở cả hai bản. Hai slot nhận việc
ngay. [Cleanup](../.maturin/backtest-execution-audit-r72/aud-161/cleanup.json)
tăng 107.376.640 byte trống. Không còn lỗi tái hiện mở trong
ma trận này. Không chứng nhận mọi endpoint hoặc parity venue.
CI, push và phát hành dừng.

**Đề xuất vòng 73, AUD-162–163.** Q121 kiểm nhóm correction
đồng thời sửa giao dịch mua và hai giao dịch bán trên hai
market cùng base. OMA kiểm lượng giữ, phí, rebate, lãi và
quyền sau khi một phần giao dịch bị hủy. RI kiểm receipt trễ,
retry và checkpoint trước và sau cả nhóm. Exit cần oracle ba
ví, thay đổi thứ tự đầu vào, ca hỏng một thành viên không được
ghi một phần, kiểm trên nguồn và hai bản cài, cleanup. Chờ duyệt.

### AUD-162–163 · Vòng 73 · Sửa đồng thời giao dịch mua và hai giao dịch bán

Đã duyệt trên `71a929f`. Q121 kiểm batch ba lệnh trên simulate và
stream recorded. OMA dựng lại ba ví, nợ, lãi, phí, rebate, lượng
giữ và quyền giảm. RI kiểm receipt đảo thứ tự, retry và cold
restore hai phía transaction. Đổi thứ tự ba leg, làm sai từng
thành viên, kiểm toàn nhóm thành công hoặc prefix nguyên vẹn.
Giữ hợp đồng recorded hiện hành. Đạt khi oracle độc lập và hồi quy
đạt trên nguồn rồi hai wheel, cùng ELF, có rollback và cleanup.
Ngân sách AUD-162/163 lần lượt 8/2 GiB, giữ 5 GiB và 100.000 inode
trống. Dọn riêng scratch đã kiểm kê, giữ cả log lỗi và artifact.
Không CI, push hoặc phát hành.

#### AUD-162 · PASS_LOCAL_SCOPED · Quyền phong tỏa trên giao dịch sửa

[Đối chứng vòng 72](../.maturin/backtest-execution-audit-r73/aud-162/receipts/final-parent.log)
đạt 189/197. Tám ca nhận `replacement.reservation_id=123` do nguồn
gán, kể cả khi khai 77 base. [Audit](../.maturin/backtest-execution-audit-r73/aud-162/receipts/native72-audit.log)
xuất token 123, còn lịch sử tài chính dùng khoản giữ gốc. Đây là
lỗi về thẩm quyền và truy vết, chưa thấy thất thoát tiền do token
đó. Q121 kiểm ngay khi bind, xác minh retry và đọc checkpoint.
[Hợp đồng](../docs/upgrades/q121-08/public-order-contract.md)
giữ ownership native, không đổi schema. Trong 16 checkpoint thật
của native vòng 72, 8 hợp lệ tiếp tục đúng, [8 bị từ chối](../.maturin/backtest-execution-audit-r73/aud-162/receipts/native73-audit.log)
do khai token ngoài quyền. Dùng lại prefix hợp lệ trước khi nạp
giao dịch đã chỉnh.

[197 ca mới](../tests/q12116/test_shared_spot_correction_batch.py)
kiểm cả sáu thứ tự. OMA đối chiếu mua 10 còn 9, hai bán mỗi lệnh
2 còn 1, phí base bù rebate sau khi ghi đủ hai giao dịch. Hai ví
quote 1.198/290 thành 1.224/173. Base 5 khả dụng và 3 giữ thành
4 và 5, trừ vay 2 và lãi 1 tại giá 100 cho NAV 1.997. Lệnh mua
đã kết thúc không mở lại. Tại biên thiếu một đơn vị, hủy lệnh
khác sau khi bán không thể tài trợ phí trước đó. 27 ca sai một
thành viên giữ nguyên prefix, 18 ca retry mâu thuẫn giữ đúng một nhóm.
RI kiểm 24 chuỗi, mỗi chuỗi sáu lần restore. Lượt đầu oracle sót
hai lot trả về khi giảm hai giao dịch bán. Lượt tiếp giả định một
callback mỗi clock. [Trace](../.maturin/backtest-execution-audit-r73/aud-162/receipts/clock-new.log)
cho thấy tại t29 ba receipt và một quyết định theo lịch. Kiểm riêng
cả bốn, kể cả khi giao dịch gốc đến t32 mới được nhận.

[Nguồn](../.maturin/backtest-execution-audit-r73/aud-162/review.json)
đạt 4.365/4.365 trên 30 module, đủ 4.129 ID trước, 39 hồi quy
bổ sung và 197 mới. Giữ log 24 lỗi giả định callback. Loại toàn bộ
shard đó, [chạy lại 1.103/1.103](../.maturin/backtest-execution-audit-r73/aud-162/receipts/rerun.log).
Hai shard độc lập 1.618 và 1.644 không đổi đầu vào. Rust 1.313
gồm 12 control chạy riêng. Rustfmt, Ruff, Clippy và kiểm từ chối
native 0.4.5 đạt. Còn cảnh báo manifest Cargo về kế thừa lints.
[Cleanup](../.maturin/backtest-execution-audit-r73/aud-162/cleanup.json)
tăng 687.923.200 byte trống. AUD-163 dùng core AUD-133 và ELF
`6d76b68c7a0aed72caadae67f54339c8b8dd072aad6f10d7904237f869436402`.

#### AUD-163 · PASS_LOCAL_SCOPED · Hai bản cài vòng 73

[Biên nhận](../.maturin/backtest-execution-audit-r73/aud-163/review.json)
ghim `7ff2e38a4f83bee48616fa4c42f32c4b53026642`, tree
`9402987fd2135879317b6fce87fd87f87b5809ad`. Dùng lại wheel
core trực tiếp và wheel từ sdist AUD-133 sau đối chiếu source.
Hai wheel có cùng SHA-256, cùng ELF AUD-162. Cài mới offline
đạt 4.365/4.365 mỗi vai trò, không bỏ ca, cùng ID và lời gọi theo
từng ca. Kiểm origin, 899 tệp package và [RECORD](../.maturin/backtest-execution-audit-r73/aud-163/receipts/installed-records.json)
903 core và 5 native. Cả hai từ chối native 0.4.5 ở delayed pool.
Trace ghi nhận backtest, event_driven và simulate. Phạm vi gồm
recorded order và hồi quy liên quan, không chứng nhận mọi endpoint
hoặc parity venue. Hai slot nhận việc ngay.
[Cleanup](../.maturin/backtest-execution-audit-r73/aud-163/cleanup.json)
tăng 107.376.640 byte trống. Không thay phiên bản hay schema.
CI, push và phát hành dừng.

**Đề xuất vòng 74, AUD-164–165.** [Probe](../.maturin/backtest-execution-audit-r73/aud-162/receipts/invalid-old.log)
cho thấy thay correlation ID vẫn có thể được nhận. Chưa kết luận
lỗi vì ID này có thể là nhãn nguồn. Q121 phân biệt liên kết bắt
buộc với metadata qua hai lần sửa, thay đổi owner, giá, cause
và definition revision. OMA kiểm quyền bán và ghi phí khi các
lệnh trùng correlation ID. RI kiểm audit, retry và restore khi
lần sửa sau đến trước. Exit cần chứng minh không chuyển posting
sang lệnh khác, không ghi hai lần, không rò thông tin trước
receipt, đối chiếu nguồn và hai bản cài, cleanup. Chờ duyệt.

### AUD-164–165 · Vòng 74 · Liên kết qua hai lần sửa giao dịch

Đã duyệt trên `cc5d729`. Q121 kiểm root, previous, owner, nguồn,
giá, cause, definition revision và nhãn correlation riêng rẽ trên
recorded reports, cả đơn lẻ và batch. OMA dựng lại phí, quyền bán,
khoản giữ và NAV ba ví. RI kiểm retry, nhận lần hai trước lần một
và khôi phục. Exit yêu cầu oracle độc lập, từ chối nguyên tử ca sai,
đúng tiền và quyền theo từng receipt, kiểm nguồn, hai bản cài,
rollback và cleanup. Không đổi hợp đồng modeled hoặc mặc định.
AUD-164/165 giới hạn 8/2 GiB, giữ 5 GiB và 100.000 inode, chỉ dọn
scratch ghi trong inventory. Giữ artifact, dữ liệu, checkpoint,
log kể cả lỗi. CI và phát hành dừng.

#### AUD-164 · PASS_LOCAL_SCOPED · Ràng buộc nguồn của bản sửa

[Đối chứng](../.maturin/backtest-execution-audit-r74/aud-164/receipts/final-parent.log)
trên native AUD-162 có 19/131 ca nhận dữ kiện mâu thuẫn. Bản sửa
đơn lẻ nhận revision ngoài 98 cho fill revision 2. Lần sửa hợp lệ
thứ ba bị DuplicateConflict ở cả incremental và cumulative. Trong
[chuỗi ba lần sửa](../.maturin/backtest-execution-audit-r74/aud-164/receipts/sequence-old.log),
đối chứng hợp lệ đạt NAV 804, quote 99 khả dụng, 505 giữ. Cũng
có thể đổi nguồn bên ngoài, phiên bản định nghĩa hoặc gán nguyên
nhân không thuộc fill gốc. Batch đã chặn sai nguồn và revision,
vẫn lọt definition và cause.

Q121 kiểm [liên kết recorded](../rust/crates/quantbt-engine/src/account/carry/orders/observed.rs)
khi bind, xác minh retry và đọc checkpoint. Chỉ áp dụng cho
correction của recorded order. Giữ quyền của nguyên nhân ngoài
theo contract gốc. Nếu khai cause bên trong, phải khớp giao dịch
gốc. Không dùng correlation làm khóa. ID 0, ID trùng order hoặc
operation và ID trên 2^53 cho cùng sổ. Đổi nhãn trên revision mới
hợp lệ, đổi nhãn trong retry gây xung đột. [Hướng dẫn](../docs/upgrades/q121-08/public-order-contract.md)
ghi điều kiện nạp lại từ prefix hợp lệ, không đổi schema.

[131 ca mới](../tests/q12116/test_recorded_correction_lineage.py)
gồm hai lần sửa ba giao dịch, sáu hoán vị, quyền bán sau hủy và
từ chối nguyên tử khi sai một thành viên. OMA kiểm 8 lot mua tại
96, bán 2 tại 111 và 1 tại 117, phí quote theo lot, rebate và
phí base bù nhau. Quote 1.444 và 166, base 3 khả dụng và 4 giữ,
trừ gốc 2 và lãi 1, NAV 2.010. RI đối chiếu 24 chuỗi qua tám
lần restore mỗi chuỗi. Nhận lần hai t28 trước lần một t33.
Kiểm đủ bốn callback mỗi mốc. Không lộ lượng tuyệt đối trước khi
đủ chuỗi. Trong [38 checkpoint cũ](../.maturin/backtest-execution-audit-r74/aud-164/receipts/continuations-native74.log),
12 tiếp tục đúng và 26 bị chặn. Lần thử đầu đọc carry.execution_links
trên phiên lỗi bị Poisoned. Kiểm đúng trạng thái khóa này, dùng
account.operations và cash_postings để kiểm phần đã ghi. Giữ
log các lần thử lỗi, kể cả lỗi chuẩn bị probe.

[Nguồn](../.maturin/backtest-execution-audit-r74/aud-164/review.json)
đạt 4.827/4.827 trên 35 module gồm đủ 4.365 ID cũ, 331 hồi quy
bổ sung và 131 ca mới. Rust 1.313 gồm 12 control chạy riêng.
Ruff, rustfmt, Clippy và từ chối native 0.4.5 đạt. Còn cảnh báo
manifest Cargo về kế thừa lints. [Cleanup](../.maturin/backtest-execution-audit-r74/aud-164/cleanup.json)
tăng 687.951.872 byte trống. AUD-165 dùng core AUD-133, ELF
`478a3b0a6377ab3c039d34a7d710f21f2761fbbbc396c20eb2f493f204ede992`.

#### AUD-165 · PASS_LOCAL_SCOPED · Hai bản cài vòng 74

[Ứng viên](../.maturin/backtest-execution-audit-r74/aud-165/review.json)
`9c4ef523523368ac1acdf42cdf2e9a8de4f8774d`, tree
`a6f5109a7e368c74c869a2793f27866263022040`. Core trực tiếp và
wheel dựng từ sdist AUD-133 được dùng lại sau đối chiếu source.
Cài mới offline cùng ELF AUD-164, mỗi bản đạt 4.827/4.827 gồm
131 ca mới. Hai wheel core cùng SHA-256. Đối chiếu ID, trace,
origin, 899 tệp package và [RECORD](../.maturin/backtest-execution-audit-r74/aud-165/receipts/installed-records.json)
903 core và 5 native. Cả hai từ chối native 0.4.5 tại delayed
pool. Trace ghi nhận backtest, event_driven, fill_replay và simulate.
Không còn sai lệch đã tái hiện trong ma trận này. Chưa chứng nhận
mọi endpoint, phiên chuyển giao hoặc hành vi venue. Hai slot nhận
việc ngay. [Cleanup](../.maturin/backtest-execution-audit-r74/aud-165/cleanup.json)
tăng 107.384.832 byte trống. CI, push và phát hành dừng.

**Đề xuất vòng 75, AUD-166–167.** Q121 kiểm chuyển giao giữa
hai phiên khi lệnh mới khớp một phần và bản sửa đang trên đường
đến client. OMA xen amend, cancel và fill còn lại trên hai market
cùng base. RI so sánh với phiên liên tục khi receipt đến đảo thứ
tự và khi nguồn phát lại sau reconnect. Exit cần đối chiếu từng
mốc về tiền, phí, lượng giữ, quyền bán, kiểm không nhân đôi
posting, từ chối sửa nhầm phiên, chạy nguồn, hai bản cài và
cleanup. Chờ duyệt.

### AUD-166–167 · Vòng 75 · Chuyển giao phiên khi lệnh đang khớp

Bobby duyệt vòng 75 trên `db012b6`. Q121 đối chiếu phiên liên tục,
checkpoint và phiên kế tiếp với partial fill, correction và funding.
OMA kiểm amend, cancel, khớp phần dư, reserve và quyền bán trên
hai market chung base. RI kiểm receipt đảo thứ tự, retry, từ chối
nguồn sai và đối chiếu từng mốc với oracle riêng. Sửa sai lệch tái
hiện được trong phạm vi này. Exit gồm đối chứng âm, hồi quy nguồn,
hai bản cài, rollback và cleanup. Giữ nguyên phạm vi sản phẩm và ABI.

**AUD-166 · PASS_LOCAL_SCOPED.** Trên route recorded
có lịch sử tiền chuyển từ phiên trước, fill mới có thể lấy lại
`operation_id` hoặc `source_event_id` đã tiêu thụ. Chỉ bước dựng FX
mới báo trùng liên kết. [Probe](../.maturin/backtest-execution-audit-r75/aud-166/receipts/probe-old.log)
và [ca mới trên native 74](../.maturin/backtest-execution-audit-r75/aud-166/receipts/final-parent.log)
ghi 24 ca trượt trong 114 ca. Q121 kiểm journal nhập trước posting
và kiểm liên kết đã commit khi restore. Revision có thẩm quyền giữ
nguồn cũ. Retry chính xác đi theo lifecycle, không ghi tiền lần hai.

[114 ca mới](../tests/q12116/test_recorded_session_transition.py)
bao gồm các cut t8, t9, t11 trước khi client nhận fill t14 trên
isolated và pooled cross. RI so tiền, phí, nghĩa vụ và clock của
action. Hai lần chạy có định danh nguồn khác nhau. Phép so nguyên
object ban đầu trượt ba ca vì khác provenance, đã tách định danh
khỏi phép so kinh tế. Funding 3% sửa còn 1% và 2% sửa thành 4%
cho chi phí 1 và 4 trên giá trị 100. OMA kiểm hai market cùng base
qua checkpoint và append. Khi giữ một lot bán và có ba lot nợ
kể cả lãi, phí base 3 được nhận, 4 bị chặn. Tổng reserve đã nhận
có thể là −2 ở t32, về 0 ở t33. Reserve vật lý đã là 0 từ t27.
[Xem hợp đồng](../docs/upgrades/q121-08/public-order-contract.md).

[Checkpoint cũ](../.maturin/backtest-execution-audit-r75/aud-166/receipts/sealed75b-final.log)
được đọc cùng prefix gốc đã lưu. Bốn ca hợp lệ khôi phục, tám ca
trùng bị chặn. Lần thử dựng lại prefix khác đã bị từ chối vì sai
provenance ở hai đối chứng, giữ riêng log. Schema không đổi. Nếu
checkpoint đã chứa giao dịch trùng, dùng prefix sạch trước giao dịch.
[Biên nhận](../.maturin/backtest-execution-audit-r75/aud-166/review.json)
ghi 5.006 ca đạt trong 42 module, Rust 1.301 và 12 đối chứng riêng,
Clippy đạt, rollback 0.4.5 chặn delayed pool. [Cleanup](../.maturin/backtest-execution-audit-r75/aud-166/cleanup.json)
tăng 723.193.856 byte trống. Giới hạn ở journal đã nhập. Chưa đo
chi phí tra cứu tuyến tính trên lịch sử lớn hay chứng nhận venue.

**AUD-167 · PASS_LOCAL_SCOPED.** Ứng viên
`ad06b8dae8e90941f5258a5d2a788fb55a7a2ef1`, tree
`ed33bbc3072341843f5223f06a980d70762bff45`.
[Hai bản cài](../.maturin/backtest-execution-audit-r75/aud-167/review.json)
cùng đạt 5.006/5.006, gồm 114 ca mới. Core 1.4.0 không đổi,
dùng lại hai artifact AUD-133 (wheel trực tiếp và wheel qua sdist)
cùng SHA256 `e05122a7849b2cc0b5307b3bcb911764dc4795cd44eb528945eb7704d6068174`.
Native 0.4.6 dựng tại AUD-166, ELF
`667983f21c15e3f04ca9bd503b819ab4557b6ef0c1fb18abb129e8665949847c`.
Khớp JUnit, trace, origin, 899 tệp package và [RECORD](../.maturin/backtest-execution-audit-r75/aud-167/receipts/installed-records.json).
Bốn method xuất hiện trong trace toàn roster, 51 method là số khai báo.
Đối chứng 0.4.5 chặn delayed pool trên cả hai vai trò.
[Cleanup](../.maturin/backtest-execution-audit-r75/aud-167/cleanup.json)
tăng 107.352.064 byte trống. Cần cài mới để chạy lại.
CI, push và phát hành tiếp tục dừng.

**Đề xuất vòng 76 · AUD-168–169.** Qua ba phiên, cho một lệnh
partial đi qua hai lần chuyển giao rồi nhận bust, fill thay thế
và bản sửa phí ngược thứ tự. Q121 kiểm ID và bút toán từ phiên
đầu sau khi lệnh hết working, OMA kiểm tái sử dụng reserve giữa
các lệnh tranh chấp cùng base, RI kiểm PnL và thời điểm công bố
sau mỗi lần khôi phục. Đối chứng với phiên liên tục, thay nguồn
sai, replay trùng và kiểm lịch sử hợp lệ. Exit gồm hồi quy nguồn,
hai bản cài, rollback và cleanup. Chờ duyệt.

### AUD-168–169 · Vòng 76 · Ba phiên và phí đến muộn

Bobby duyệt trên `f64dfd4`. Q121 giữ journal, đối chiếu hai lần
chuyển giao khi fill một phần bị hủy hiệu lực rồi thay thế. OMA
kiểm quyền với cùng base sau nhả và giữ lại. RI kiểm receipt đảo
thứ tự, phí, PnL và mốc công bố. Đối chứng liên tục, phát lại,
nguồn sai và checkpoint. Sửa sai lệch tái hiện trong hợp đồng.
Exit AUD-168 gồm nguồn, kiểm âm và cleanup. AUD-169 cần hai
bản cài, kiểm rollback, hash và cleanup.

**AUD-168 · PASS_LOCAL_SCOPED.** [Sáu đối chứng trên cả hai
artifact cũ](../.maturin/backtest-execution-audit-r76/aud-168/receipts/parent.log)
gồm bốn ca lỗi opening FX ở t10 và hai ca mất lịch sử lệnh
ở t18. Khi chuyển một lệnh đang khớp rồi khớp hết ở phiên giữa,
Q121 giữ journal và liên kết gốc cho bản sửa phí mới biết ở phiên
cuối. Không cấp lại quyền khớp. RI nhận diện journal nhập qua
sự kiện seed, so số dư và vị thế với đầu journal, chỉ tính phần
phát sinh của từng phiên. Không thay schema, giá hay mặc định.
[Hợp đồng sử dụng](../docs/upgrades/q121-08/public-order-contract.md).

[67 ca mới](../tests/q12116/test_recorded_three_session_restatement.py)
gồm 6 tái hiện, 16 so từng callback với phiên liên tục, 8 ca sai
nguồn, 1 ca thay trang đầu kỳ có digest hợp lệ và 36 ca spot.
Với fill đầu bị hủy hiệu lực, khớp thay thế 3 lot và phí sửa
thành 3, số dư hai tài khoản là 95 và 105, phí 4 và 3, PnL −5
và +5. Client nhận sửa phí ở t27 và bust ở t32. Alpha hoàn tất
t32. OMA kiểm hai market chung base qua checkpoint và append.
Phí base 4 vượt phần trống 3 nếu lệnh kia chỉ nhả sau refill.
Các cut V6 linear là chuyển owner độc lập. Không suy rộng thành
chuyển owner V6 cho spot.

[Đọc checkpoint cũ](../.maturin/backtest-execution-audit-r76/aud-168/receipts/reader76-candidate.log)
tiếp tục bốn ca đủ liên kết. Hai ca t18 thiếu lịch sử khi xử lý
bản sửa. [Phát lại từ prefix t10](../.maturin/backtest-execution-audit-r76/aud-168/receipts/recover-reissued.log)
khôi phục đúng cả hai. Q121 yêu cầu dùng prefix sạch, không thể
tự bổ sung ID bị mất từ receipt. Giữ log lần thử gọi lại driver
đã hoàn tất và lần thay trang sai số dòng. Đã sửa fixture để
đọc kết quả sau restore và kiểm cả trang tự nhất quán.

[Biên nhận nguồn](../.maturin/backtest-execution-audit-r76/aud-168/review.json)
5.168/5.168 trong 53 module, giữ 5.006 ID, bổ sung 95 hồi quy.
Rust 1.301 và 12 đối chứng, Clippy đạt, rollback chặn delayed pool
với native 0.4.5. [Cleanup](../.maturin/backtest-execution-audit-r76/aud-168/cleanup.json)
tăng 700.375.040 byte trống. Chờ AUD-169 trên core và native mới.

**AUD-169 · PASS_LOCAL_SCOPED.** Ứng viên
`64c14f2dee7ebd6795926b64edc6262a74d2cb65`, tree
`9f1b54c8a4af00203bc39bd7bae6c6d44a21f4f4`.
[Hai bản cài](../.maturin/backtest-execution-audit-r76/aud-169/review.json)
mỗi bản đạt 5.168/5.168, cùng 67 ca mới và 5.101 hồi quy với
nguồn. Dựng mới core 1.4.0 từ Git và từ sdist
`2f1cea3d3febaa8d631e035bac1e4f56d266b600d47bff59cd39471e1846da47`.
Cả hai wheel có SHA-256
`d214e0cb6e6a86bf2acd5e4ba6b53158411bb547c6c1421dfd6a5b863632d6c2`.
Native 0.4.6 từ AUD-168, ELF
`479955ac4634fcd40a729c3a15bd00d43d09d6f9f6b9d6ed48fadcb82d96bbac`.
Khớp từng ID JUnit, trace hai bản cài, origin, 899 tệp package
và [RECORD](../.maturin/backtest-execution-audit-r76/aud-169/receipts/installed-records.json)
gồm 903 mục core và 5 native. Trace ghi nhận `backtest`,
`event_driven`, `fill_replay`, `simulate` trong 51 method khai báo.
Cả hai bản chặn delayed pool với native 0.4.5 như dự kiến.
[Cleanup](../.maturin/backtest-execution-audit-r76/aud-169/cleanup.json)
tăng 422.584.320 byte trống. Cần cài lại khi kiểm tiếp.
CI, push và phát hành vẫn dừng.

**Đề xuất vòng 77 · AUD-170–171.** Đổi tỷ giá giữa lúc khớp,
sửa phí và nhận thông báo sau hai lần chuyển giao. Q121 kiểm
bút toán gốc và phần chênh lệch khi đồng phí khác đồng thanh toán.
OMA kiểm quyền chi khi đổi phí về 0 hoặc thành rebate. RI đối chiếu
PnL từng thời điểm bằng oracle Decimal theo chính sách FX đã khai báo.
Thử thiếu tỷ giá, thay tỷ giá tương lai và gửi lại cùng bản sửa.
Kiểm cả trường hợp profile phải từ chối. Exit gồm nguồn, hai bản
cài, rollback và cleanup. Chờ duyệt.

### AUD-170–171 · Vòng 77 · Phí khác đồng và tỷ giá sau hai lần chuyển phiên

Bobby duyệt trên `3b28737`. Q121 giữ ledger và liên kết bản sửa với
fill gốc. OMA kiểm tiền khả dụng, phí về 0 và rebate. RI đối chiếu
thời điểm nhận, tỷ giá và PnL với Decimal. So phiên liên tục với hai
lần chuyển giao, thay tỷ giá tương lai, thiếu fixing và retry.
AUD-170 kiểm nguồn cùng hồi quy chịu ảnh hưởng. AUD-171 chạy lại
cùng danh sách trên hai bản cài, đối chiếu JUnit, RECORD, ELF,
rollback và cleanup. Kế thừa bằng chứng vòng 76 cho phần không đổi.

**AUD-170 · PASS_LOCAL_SCOPED.** [10 ca tái hiện](../.maturin/backtest-execution-audit-r77/aud-170/receipts/before.log)
trượt trên 3b28737. Cùng một fill có hai dòng phí 1 tại tỷ giá 2,5.
Half-even ghi 4 thay vì 5. Exact từ chối dù tổng quy đổi nguyên.
Rebate cũng sai. Theo [ADR-Q121-023](../docs/adr/ADR-Q121-023-observed-action-fx-basis.md),
RI cộng số nguyên có dấu theo phiên bản của từng nghiệp vụ và
đồng tiền trước khi quy đổi. Khi sửa, đảo đúng số đã làm tròn
của bản cũ rồi tính riêng bản mới theo tỷ giá tại fill gốc.
Giữ từng dòng chứng cứ. Q121 không đổi posting, cash, quyền chi
hay matcher. [Hướng dẫn](../docs/upgrades/q121-08/public-order-contract.md).

[29 ca mới](../tests/q12116/test_recorded_three_session_fx.py) kiểm
5 chế độ làm tròn với phí và rebate, tách hai fill, hai loại tiền,
retry, tài khoản riêng và pool, thiếu tiền, tỷ giá hết hạn hoặc
mất hiệu lực. Oracle Decimal dùng tỷ giá 2,5 biểu diễn chính xác.
Fill t12, sửa t19, nhận t27, đảo giao dịch cũ t32, bán số dư
ngoại tệ t33, hoàn tất khi nhận t39. Đổi tỷ giá t23 chỉ đổi
kết quả bán về sau. Hai fill riêng trả một đơn vị mỗi fill quy
đổi thành 2 + 2. Ca thiếu một đơn vị giữ CurrencyShortfall.
Giữ log probe ban đầu giả định mỗi timestamp chỉ có một callback.
Đã sửa fixture giữ đúng chuỗi callback trùng mốc.

[Nguồn](../.maturin/backtest-execution-audit-r77/aud-170/review.json)
1.982/1.982 ca trên 24 module, gồm 1.953 hồi quy. Trong đó
1.524 ID giao với vòng 76. Không tính lại cả bộ 5.168. Giữ
native AUD-168 sau khi kiểm nguồn Rust và ELF không đổi.
Rollback 0.4.5 chặn delayed pool. [Cleanup](../.maturin/backtest-execution-audit-r77/aud-170/cleanup.json)
tăng 46.792.704 byte trống. Chờ hai bản cài AUD-171.

**AUD-171 · PASS_LOCAL_SCOPED.** Ứng viên
`65baa2d7c5f5c9e5a5e9df8d57d847f859141079`, tree
`e703e506428a836a0e482a12ecb78cadeef96a39`.
[Hai bản cài](../.maturin/backtest-execution-audit-r77/aud-171/review.json)
đạt 1.982/1.982 mỗi bản. Trùng ID JUnit với nguồn, cùng trace
trên hai wheel và khớp 899 tệp package. Core 1.4.0 dựng từ Git
và từ sdist `bb04caa9755e5639e74ce1e7f706954c09f2648e99a338d00ee68970d769833a`
cùng SHA-256 `0ff33a0047838351db08dd9fa18dc3dd31c86c458e105f06f500e9688f490b02`.
Native 0.4.6 từ AUD-168 giữ ELF
`479955ac4634fcd40a729c3a15bd00d43d09d6f9f6b9d6ed48fadcb82d96bbac`.
Đối chứng 0.4.5 chặn delayed pool ở cả hai bản.

[Lượt kiểm RECORD đầu](../.maturin/backtest-execution-audit-r77/aud-171/receipts/records-launch.log)
dừng khi bộ đọc tìm tên module trong bảng thống kê theo hàm.
[Kiểm lại](../.maturin/backtest-execution-audit-r77/aud-171/receipts/installed-records.json)
đúng module, từng hàm và 29 ID trên nguyên JUnit và hai bản cài,
đạt 903 mục core và 5 native. Trace có 4 method public trong
51 method khai báo. [Cleanup](../.maturin/backtest-execution-audit-r77/aud-171/cleanup.json)
tăng 422.662.144 byte trống. Cần cài mới nếu chạy lại. CI,
push và phát hành vẫn dừng. Chưa mở rộng công thức FX của sàn.

**Đề xuất vòng 78 · AUD-172–173.** Sửa phí nhiều lần trên một
fill qua các phiên, đổi đồng thu phí giữa hai bản sửa và nhận
thông báo đảo thứ tự. Q121 kiểm liên kết từng revision, trùng ID
và checkpoint giữa hai bản sửa. OMA kiểm phần tiền được chi trên
từng ví. RI kiểm việc đảo đúng bản liền trước, không đảo lại bản
gốc, bằng oracle Decimal và nguồn tỷ giá từng đồng tại fill.
Kiểm từ chối khi profile không hỗ trợ. Exit gồm nguồn, hai bản
cài, rollback và cleanup. Chờ duyệt.

### AUD-172–173 · Vòng 78 · Sửa phí liên tiếp và đổi đồng thu phí

Bobby duyệt từ `04e38c7`. Q121 giữ liên kết fill gốc, sửa liên tiếp,
retry và checkpoint. OMA kiểm quyền chi mỗi ví. RI kiểm đồng phí,
tỷ giá lịch sử và PnL với Decimal, tách thứ tự ghi và nhận. So
phiên liên tục với chuyển phiên giữa hai bản sửa, thử sai ID và
hợp đồng bị từ chối. AUD-172 chốt nguồn và hồi quy liên quan.
AUD-173 đối chiếu hai bản cài, JUnit, ELF, RECORD, rollback và cleanup.

**Vận hành local · slot probe.** Bobby duyệt bổ sung slot để AG
và Codex chạy probe nhỏ. Đã cài launcher và helper có sao lưu
`/var/backups/primus-build-pre-probe-20261219`. Giữ nguyên hai
unit main và check, swap 0 và sudoers. Dùng
`primus-build --lane probe --wait -- COMMAND` với một worker,
1 CPU, RAM high 768 MiB, trần 1 GiB và 128 task. Chừa phần trần
chưa dùng của job khác, thêm 4 GiB dự phòng cho probe khi có
tối đa một slot khác, 8 GiB khi có hai. Không dùng cho build
nặng. [Kiểm slot](../.maturin/backtest-execution-audit-r78/host/review.json)
đạt 16 ca offline, khóa từ chối gọi trùng và 32 ca ví spot thật.
[Cleanup](../.maturin/backtest-execution-audit-r78/host/cleanup.json)
tăng 4.096 byte trống. Chưa thử rollback hệ thống hay đo SLO.
Chưa mở slot thứ tư. Hướng dẫn máy ở `upgrade/local/primus-build-probe-r78/README_VI.md`
tính từ repo gốc.

**AUD-172 · PASS_LOCAL_SCOPED.** [Nguồn](../.maturin/backtest-execution-audit-r78/aud-172/review.json)
đạt 2.210/2.210 trên 27 module, gồm đủ 1.982 ID vòng 77.
62 ca mới gồm 14 ca sửa phí hai lần (liên tục hoặc bốn phiên,
có retry), sáu hoán vị thông báo, mười từ chối sai liên kết
hoặc trùng ID và 32 ca quyền chi spot. Kiểm từng bút toán,
tỷ giá 2,5 và 1,5 ở t12, hoàn phí và đảo bản trước của từng ví,
hai tài khoản và PnL cuối. Ca sửa phí từ +3 sang −3 trên ví thứ
ba dùng half-even riêng cho mỗi bản. Không phát hiện sai runtime
trong phạm vi này. Sửa helper test để khôi phục đúng từng ví.
Native 0.4.5 từ chối delayed pool. Hủy xếp hàng cho probe phụ
other.py trước khi chạy, không tính vào kết quả. [Cleanup](../.maturin/backtest-execution-audit-r78/aud-172/cleanup.json)
tăng 46.792.704 byte trống. AUD-173 dùng lại hai wheel AUD-171
vì cây src, Rust và đầu vào đóng gói không đổi.

**AUD-173 · PASS_LOCAL_SCOPED.** [Biên nhận](../.maturin/backtest-execution-audit-r78/aud-173/review.json)
trên `62752f761b85803341ec9a9cf233b93351fb0f5e`, tree
`225ad78c4f7bd03e1e1550d9082c1c73e280d318`. Direct và rebuilt cùng
SHA-256 wheel `0ff33a0047838351db08dd9fa18dc3dd31c86c458e105f06f500e9688f490b02`,
ELF `479955ac4634fcd40a729c3a15bd00d43d09d6f9f6b9d6ed48fadcb82d96bbac`.
Mỗi vai trò khớp source 899 file, 903 mục core và 5 mục native có hash
trong RECORD, cùng 2.210 ID với AUD-172. [Trace](../.maturin/backtest-execution-audit-r78/aud-173/receipts/installed-records.json)
gồm event_driven, backtest, fill_replay và simulate. 51 method và
18 workload là inventory. Native 0.4.5 từ chối đúng trước khi mở owner.
Dừng riêng bộ điều phối đang chờ sau khi cả hai suite kết thúc. Probe
chạy xác minh và rollback. [Cleanup](../.maturin/backtest-execution-audit-r78/aud-173/cleanup.json)
giữ 68 tệp, tăng 107.360.256 byte trống.

## Tiếp nhận độc lập AG79–103

Theo [quy tắc AG](QUANTBT_AG_INDEPENDENT_AUDIT_R79_R85_VI.md),
[gói 86–93](../../ag-coordination-79-85/GOAL_AG86_93_VI.md) và
[gói 94–103](../../ag-coordination-79-85/GOAL_AG94_103_VI.md).
AG giữ nguyên SHA đối chứng 04e38c7 và ghi
[sổ trao đổi](../../ag-coordination-79-85/CHANNEL.md). Codex sở hữu
thay đổi trên worktree hội tụ. So từng ID và lỗi trên base, tách giả
định sai khỏi giới hạn có hợp đồng. Mỗi lỗi phải có ca phân biệt
trước/sau và đối chứng âm. Bỏ qua trùng nguyên nhân giữa các vòng.

- Q121/OMA kiểm clock fixing, transfer theo khả năng chi, haircut
  với số âm và thứ tự chia quyền đóng GTC/IOC trong pool có donor.
- MAC kiểm gross cap từng partial receipt theo owner và phí tài khoản.
- RI kiểm mark/FX từng mốc, receipt, APF khi thiếu NAV và archive
  packed đọc audit từ process sạch. Dữ liệu lưu không có quyền thực thi.
- AG94–103 kiểm toàn bộ census theo route. Tách gọi factory, execution,
  readback, từ chối và gap. Mutation phải đi qua comparator trên output.
- [Inventory](../.maturin/backtest-execution-audit-ag79-85/inventory.json)
  tối đa 11 GiB, chừa 5 GiB và 100.000 inode. Exit sửa runtime cần
  hồi quy chịu ảnh hưởng, Rust, installed cả hai wheel, cùng ELF,
  rollback và biên nhận cleanup. Chưa cho phép CI hoặc phát hành.

**AG91 · Source.** Packed `actual_native` giữ metadata và các page
theo section, có cả trang rỗng. [Giới hạn và đọc lại](../docs/upgrades/q121-16/CARRY_PACKED_ARCHIVE_SOURCE_REPORT.md#ag91--packed-custody-of-retained-native-financial-audit).
Oracle so từng row với owner sống, từ chối sai owner, thiếu row,
quá ngân sách và header partial. Đọc từ process sạch không nạp engine.
Archive trước thay đổi cần kiểm trường thực tế. Lần thử loader đầu
trượt do namespace path, lần thứ hai pytest đạt nhưng lệnh lọc lỗi
trả 1. [Chạy lại](../.maturin/backtest-execution-audit-ag79-85/receipts/confirmed-90-91.xml)
đạt 15 ca gồm cả AG90 trên cây thử. Kiểm installed thuộc lượt chung.

**AG94–103 và RETEST · tiếp nhận.** [Phiếu tám việc](../../ag-coordination-79-85/RETEST_AG94_103_VI.md)
và [sổ kết quả AG](../../ag-audit-79-85/.maturin/ag-audit/retest-94-103/08/attempt-001/coverage.json).
Mười vòng ghi 51 method có trace trên 04e38c7 và 53/54 ca đạt.
AG98 lặp lại AG89 với latency 0. Chưa tính tên endpoint hay factory
là chứng nhận kernel. Tám việc bổ sung đạt 45/45 sau khi sửa fixture.
Đối chiếu manifest của 10 vòng và 8 RETEST, hash file test, diff và
18 workload registry. AG ghi 15 workload thực thi, ba kế thừa từ
AG95–97/101. Các preflight là đường riêng, V3 public vẫn retired.
Codex chạy lại [45 ca](../.maturin/backtest-execution-audit-ag79-85/receipts/depth-candidate2.xml)
trên bản thử. Chỉ đổi điểm lấy thư mục gốc từ file test sang cwd cho
RETEST08 khi chạy bản sao. R2 cần đặt lại lịch đánh thức sau receipt.
LIMIT vào Open khớp ngay theo phí taker trong ca Nautilus. Đây là
profile tổng hợp, chưa chứng minh parity thị trường thực.
[RETEST01-OBS-01](../docs/native_event_rust_full_contract.md#phase-67-shared-account-portfolio-target-authority)
phân biệt trigger MM với giá trị tài khoản sau thanh lý. Không đổi ABI.

### AG79–103 · Sửa và kiểm nguồn

Kiểm lại 314 node AG trên đối chứng và ứng viên local. Các báo cáo
AG dùng cùng cây runtime gốc 04e38c7 và ELF 479955ac. R79 có một
newline ở runner sau seal. Giữ nguyên file gốc và lưu riêng runner
khớp hash nhờ bản R80. [Đối soát từng ID](../.maturin/backtest-execution-audit-ag79-85/receipts/ag-candidate2-summary.json)
ghi lại cả ca đỏ. File runner AG91 và RETEST08 dùng cwd của repo để
tìm tài liệu khi test được sao chép. Các assertion nguyên vẹn.

| Lượt | Gốc | Bản sửa | Đối chiếu |
|---|---:|---:|---|
| AG79–85 | 134/145 | 141/145 | MAC phân bổ reduction trước growth khi cần, Q121 không haircut nợ, transfer và phí đề xuất, RI giữ NAV null, cutoff receipt và witness FX/mark. |
| AG86–93 | 66/70 | 68/70 | Phí capital thuộc tài khoản, audit packed giữ page. |
| AG94–103 | 53/54 | 54/54 | AG98 lặp AG89 latency 0. GTC 401 và IOC 301 mỗi bên lấy một lot ở 65, NAV 11, donor giữ nguyên. |
| RETEST 01–08 | 45/45 | 45/45 | Tái lập tám nhóm, gồm MM sát ngưỡng, WFO, package, reactive, options, Nautilus và cold report. |

Sáu expectation AG còn đỏ, không loại khỏi tổng. AG81-F01 từng trả
−5 ở fixing t100 dù có fill kinh tế t90 nhận t150. Giờ từ chối
prefix không chứng minh được, giữ 15 lot và 10.000 tiền. AG đòi −15,
chỉ hợp lệ khi đủ dữ liệu trước anchor. AG81-F02 raw operations là
chuỗi có thứ tự. AG82-F01a đổi ID có thể đổi người nhận lô/phí lẻ.
AG85-F03 stream thiếu bộ đếm toàn kỳ giữ unknown. AG89 cấu hình trì
hoãn ba tài khoản và hai mandate cùng frontier vẫn bị từ chối.
[Hợp đồng](../docs/upgrades/q121-05/carry_contracts.md#ag8189--boundaries-for-proposed-and-recorded-account-operations)
và [quyền alpha](../docs/alpha_portfolio.md#allocate-virtual-targets-on-one-instrument).
Checkpoint giữa batch dùng reduce_first_v1 cần runtime tương thích.

Lần đầu [72/2.142 thất bại](../.maturin/backtest-execution-audit-ag79-85/receipts/source-candidate1.xml).
Thu hẹp guard của replay để bảo toàn custody của spot không có
risk profile và phí yêu cầu riêng trong order session.
[Bản thứ hai](../.maturin/backtest-execution-audit-ag79-85/receipts/source-candidate2.xml)
đạt cùng 2.142 ID, gồm 46 ca mới. Rust engine và execution đạt
1.131 + 170 ca, 12 ca kiểm soát chạy riêng, Clippy lib đạt.
Lần đầu gọi rollback lặp đường dẫn tuyệt đối trước khi cài. [Chạy lại](../.maturin/backtest-execution-audit-ag79-85/receipts/rollback-source.xml)
đạt đúng từ chối với native 0.4.5. Còn kiểm direct, rebuilt và cleanup.

### Giao AG104–111

[Phiếu chi tiết](../../ag-coordination-79-85/GOAL_AG104_111_VI.md).
AG giữ độc lập trên baseline và chỉ đọc bản ứng viên đã ghim khi
được bàn giao. Tám vòng mới tập trung vào tương tác lệnh, depth,
chuyển tiền, thanh lý, funding, multi-alpha, margin và archive.
Q121/OMA/MAC/RI lần lượt sở hữu triage theo hợp đồng. Exit gồm
JUnit, mutation từ output thực, oracle riêng, manifest và cleanup.
Không dùng các kết quả này để suy ra parity sàn hay cấp quyền CI.

### AG79–111 · Nghiệm thu installed của Codex

Ứng viên local `f55364c629395f3cfee21de111a78d7d4ff13f89`, tree
`98ae44425f3e672bfba1dba6abc3bdcc46cb3052`. [Kiểm package](../.maturin/backtest-execution-audit-ag79-85/review.json)
và [manifest artifact](../.maturin/backtest-execution-audit-ag79-85/receipts/artifacts.sha256).
Hai wheel core 1.4.0, trực tiếp và dựng lại từ sdist, giống nhau từng byte
(`c5c996e3`). Cùng native 0.4.6 local (`204f457d`, ELF `4dc4cf5e`).
Đã so RECORD, tệp cài và 899 tệp core với cây nguồn. Native 0.4.5
từ chối profile delayed theo hợp đồng ở cả hai vai trò.

| Kiểm | BASE AG | Source | Direct | Rebuilt |
|---|---:|---:|---:|---:|
| Hồi quy Codex, gồm 46 ca tập trung | — | 2.142/2.142 | 2.142/2.142 | 2.142/2.142 |
| AG79–103 và RETEST 01–08 | 298/314 | 308/314 | 308/314 | 308/314 |
| AG104–111 | 43/44 | 44/44 | 44/44 | 44/44 |
| Đối chứng bổ sung của Codex | — | 31/31 | 31/31 | 31/31 |

Giữ [sáu kỳ vọng đỏ](#ag79103--sửa-và-kiểm-nguồn) trong 352/358.
So với 341/358 ban đầu, 11 ID chuyển sang đạt. AG98 và AG107 lặp lỗi
AG89 ở cấu hình không trễ. Chỉ đếm một nguyên nhân. Đã đối chiếu
tám manifest AG104–111, khớp byte từng file test với diff đã niêm phong
và khớp 44 tên JUnit. Bản chạy lại AG111 chỉ chỉnh đường dẫn tooling.
[Đối chiếu](../.maturin/backtest-execution-audit-ag79-85/interactions.json)
và [31 ca độc lập](../.maturin/backtest-execution-audit-ag79-85/recheck/test_controls.py).

- OMA kiểm 18 ca trailing native Long/Short. Với ngưỡng 5 tick, lùi 4 tick
  giữ lệnh, lùi 5 hoặc 6 kích hoạt, khớp 2 rồi 3 lot qua restore, NAV 20.072.
  AG104 H3 gốc là OCO với stop cố định. Chưa suy rộng sang trailing V4.
- Q121 kiểm 12 ca checkpoint thực với ba tài khoản, thay một donor ±1
  minor và ngắt ở bốn biên vòng nhận. GTC 401 rồi IOC 301 tại t14,
  mỗi bên 1 lot ở 65. Donor không bị ghi nợ, pool hết thiếu hụt.
  AG107 H3 gốc chỉ chạy lại khi thay donor.
- RI kiểm một process lạnh với metadata rỗng, toàn bộ trang thực
  gồm cả section trống, không nạp engine. AG111 gốc đối chiếu thêm
  hàng tự chép vào metadata. Full FinancialExecutedBindingV1 còn bị
  từ chối bởi codec. Không coi bản đóng gói primitive là session sống.

[Phiếu cho AG](../../ag-coordination-79-85/CANDIDATE_AG104_111.md)
đã có START riêng. Kết quả trên là lượt của Codex, chưa tính kiểm bổ sung
của AG. Truy vết 51 method không đảm bảo mọi tổ hợp. Q121, OMA,
MAC và RI giữ giới hạn đã ghi cho từng profile. Không chạy hosted CI
hay phát hành. [Cleanup](../.maturin/backtest-execution-audit-ag79-85/cleanup.json)
tăng 1.241.321.472 byte trống và 32.124 inode trên ổ dùng chung. Giữ
[894 tệp](../.maturin/backtest-execution-audit-ag79-85/retained.sha256)
gồm cả lỗi trước khi sửa. Cài mới trước khi chạy lại.

### AG107 · IOC và quyền đóng khi thanh khoản dư

Bobby duyệt kiểm và sửa AG107 sau lượt AG104–111. Mốc đầu
`f55364c`, bản ghi nghiệm thu `26eb052`. Tại checkpoint Q121
95d4679, RI 3000958, OMA 26aaa56 và NEXT-07 d05872d nằm trong
lineage. Phần chênh MAC bcf5a33 là tài liệu về tạm dừng phát hành.
Giữ nguyên worktree khác, không đồng bộ. Q121 sở hữu matching và
risk, OMA sở hữu oracle pool, RI đọc receipt. Thứ tự là GTC, cập nhật
ledger, kiểm lại pool, xác định lượng IOC rồi commit theo risk hiện hành.
[Hợp đồng](../docs/upgrades/q121-05/carry_contracts.md#ag107--settlement-of-an-immediate-pooled-hedge-reduction).

[AG bàn giao](../../ag-audit-79-85/.maturin/ag-audit/r107/attempt-002/report.md).
Kiểm tám manifest và so [từng ID](../.maturin/ag107-pool-depth/receipts/ag-results.json)
trên hai vai trò tại f55364c. 44/44 gốc, 28/29 bổ sung. Một lỗi thực
AG107-CAND-F01 tái hiện trên cả hai. Checkpoint phải append phần
từ t16 đến t40 trước khi đọc tiếp. Một donor 200 so với hai donor
tổng 500 làm NAV chênh 3. AG106 giữ trần phí taker trong reserve.
[AG110](../.maturin/ag107-pool-depth/receipts/mm-check.log) xác nhận
10 điểm bằng phân số của giá trị binary64 thực, gồm equity bằng MM
tại low 88. AG109 chỉ chứng minh từ chối correction loại Capital.
Chưa hỗ trợ sửa phí vốn hồi tố và quyền rút phát sinh từ lần sửa đó.

Tại t14, quote SELL 65, 401 lấy một lot. Trader còn 62, đủ trả
35 lỗ và 1 phí. Tăng depth 2 lên 3 làm bản cũ hủy cả IOC 301, NAV
7, thiếu 2. Chọn lô theo preview native, không lấy tiền donor.
[Ca đối xứng](../tests/q12116/test_ag107_pool_depth.py) còn phát
hiện projection toàn bộ IOC mua làm hủy GTC đóng Short. Chỉ bỏ qua
projection không thể chi khi kiểm GTC đã giữ tiền, đúng nhóm reduce-only.
Không bỏ qua các tổ hợp khả thi. Với quote BUY 135, khớp hai lần
vẫn còn thiếu 8,6. Không tự đưa thiếu hụt này về 0.

[Trước sửa](../.maturin/ag107-pool-depth/receipts/before-all.xml)
7/26, [sau sửa sizing](../.maturin/ag107-pool-depth/receipts/focused-fix1.xml)
22/26, [sau sửa quyền GTC](../.maturin/ag107-pool-depth/receipts/focus-fix2.xml)
26/26 và bốn ca AG107. Dùng lại hai wheel core vì source Python
không đổi, thay native theo manifest Rust. Giới hạn ở pooled hedge
tức thời, một trader, quote đơn, một đồng settlement, lỗ hoặc hòa
vốn và phí không âm. Giữ nguyên cổng delayed, book nhiều mức,
rebate, margin venue, CI và phát hành.

### AG107 và AG112–121 · Nghiệm thu local

**PASS_LOCAL_SCOPED** tại `374ab03ab86e4a501312c60368f592d599be722d`,
tree `f93580ee0924c251bb74ae0b6c877a709c7ac5c7`. Q121 và OMA đóng
AG107-CAND-F01 và lỗi GTC phía Short trong phạm vi trên. Sau 401 và
301 phía Long còn cash 26, NAV 11, thiếu hụt 0. Phía Short vẫn thiếu
8,6. Kiểm lại checkpoint ba nhánh như đầu mục AG107, không đổi
lineage hay đồng bộ. Không có thay đổi producer Python. [Biên nhận](../.maturin/ag107-pool-depth/review.json)
ghim hai wheel core 1.4.0 giống byte (`c5c996e3`, sdist `b2e78c53`),
[native 0.4.6](../.maturin/ag107-pool-depth/receipts/fix2-artifact.sha256)
`5017eb4e`, ELF `6c2f5566`. Đã so origin, RECORD và 899 tệp
core mỗi vai trò. Rust 1.301 ca và 12 ca chạy riêng đạt. Clippy đạt,
Cargo còn cảnh báo kế thừa workspace lints.

| Phép kiểm | Source | Direct | Rebuilt |
|---|---:|---:|---:|
| [28 module](../.maturin/ag107-pool-depth/receipts/fix2-roster.sha256), gồm 26 regression mới và 4 AG107 | 3.962 | 3.962 | 3.962 |
| AG112–121 và 5 oracle mới của AG107 | — | 33 | 33 |
| DCA và option hedge định lượng | — | 5 | 5 |
| Đối chứng lịch sai và bốn ca OCO 1 phút | — | 5 | 5 |
| ID đạt, không trùng trong từng vai trò | 3.962 | 4.005 | 4.005 |
| Rollback native 0.4.5 từ chối delayed trước owner, tính riêng | 1 | 1 | 1 |

[Kiểm 11 manifest AG](../.maturin/ag107-pool-depth/ag-next-review.json).
AG107 có 9 ca, bốn ca đã có trong 28 module. AG112–121 có 28 ca.
AG114 của AG chạy trên f55364c, Codex chạy lại đủ 37 trên hai
vai trò của 374ab03. Giữ các lần thử trước. [Tổng hợp trace đã sửa](../.maturin/ag107-pool-depth/trace-counts.json)
đọc trường counts từng stem. Báo cáo gốc dùng nhầm khóa ngoài.
AG116 và AG120 kiểm lớp dưới, chưa chứng minh public endpoint.
AG115 đổi qty giữa hai cấu hình. AG117 đổi bar, chưa chứng minh
trả depth cho lệnh khác tại cùng cursor. AG121 kiểm lưu trang native
và cutoff của report tổng hợp riêng.

- [Đối chứng AG114](../.maturin/ag107-pool-depth/next-ag/test_true_minutes.py).
  Pandas date_range nhận `1m` thành cuối tháng, Timedelta hiểu một phút.
  Chỉ dùng lượt gốc cho kiểm thứ tự. Với `1min`, kiểm từng khoảng 60 giây
  và Open liền Close trước. Cùng OHLC 100/110/90/100, entry 100, hai
  đường thoát tại SL 94 và TP 107. Python và Rust cho NAV 9.994 và
  10.007, flat, bất biến khi đổi Close sau thoát. Đây là V4 trên chuỗi
  phút, không cấp chứng nhận cho mọi profile BAR1M.
- [Đối chứng tiền](../.maturin/ag107-pool-depth/next-ag/test_exact_review.py).
  DCA mua 99, 95, 91 rồi bán 105, phí 0,6 và PnL 29,4 ở cỡ một.
  Cỡ hai gấp đôi cả hai. Sau payment, giữ cash 1.014,8, claim 0,
  short 0,5 tại 100. Đổi riêng mark t30 thành 129/130/131 giữ NAV
  1.002,3 trước t30. Mark 130 đưa NAV về 999,8 từ t30.

[Kiểm kê](../.maturin/ag107-pool-depth/inventory.json) 11.264 MiB,
dự phòng 5 GiB và 100.000 inode. [Cleanup](../.maturin/ag107-pool-depth/cleanup.json)
tăng 847.515.648 byte trống và 4.726 inode trên ổ chung. Giữ
[746 tệp](../.maturin/ag107-pool-depth/retained.sha256), cần cài lại.

**Giao AG theo yêu cầu Bobby.** [Gói kiểm lại](../../ag-coordination-79-85/RETEST_AG81_107_AND_AG130_133_VI.md)
ghim [17 node ID](../../ag-coordination-79-85/RETEST_17_IDS.json) đã
đối chiếu trên hai vai trò f55364c. Giữ riêng sáu kỳ vọng chưa đạt
và 11 regression đã xanh. Tiếp tục [AG122–129](../../ag-coordination-79-85/GOAL_AG122_129_VI.md)
rồi AG130–133. Q121 kiểm quyền chi và reserve, OMA kiểm intrabar
và liquidation, MAC kiểm quyền alpha, RI kiểm receipt và archive.
Exit cần ID gốc, oracle riêng, đối chứng âm, trạng thái thực gọi,
hai wheel, cleanup và báo lại trên [kênh chung](../../ag-coordination-79-85/CHANNEL.md).
Codex xác minh trước khi nhận lỗi hoặc sửa runtime. Chưa tính các
lượt đã giao vào số đạt. CI và phát hành tiếp tục tạm dừng.

### AG81-B · Fill đến sau mốc xác định funding

**SOURCE_PASS_SCOPED, còn kiểm installed.** Nền `374ab03`, ELF
`6c2f5566`. Q121 giữ thứ tự dispatch và quyền ghi ledger. OMA
kiểm vị thế và dòng tiền, RI/APF đọc kết quả theo receipt. Giữ nguyên
endpoint event-driven, schema checkpoint và các quy tắc correction.
Đã đối chiếu lineage Q121 `95d4679`, RI `3000958`, OMA `26aaa56`,
NEXT `d05872d` và MAC `bcf5a33`. Phần riêng của MAC là tài liệu.
Giữ nguyên thay đổi riêng ở worktree gốc.

[Quét 48 tổ hợp](../.maturin/ag-retest17-codex/receipts/scan.log)
dùng fill 10 lot tại t90, fill 5 lot tại t100, giá 100 và rate 1%.
Fixing kinh tế t100, công bố t200, trả tiền t210. Khi cả hai đã vào
sổ trước hoặc đúng sự kiện 302 được viện dẫn, bill là −15 và cash
9.985. Bản cũ chấp nhận fill t90 đến tại t100 sau 302, hoặc sau khi
đã chốt entitlement, rồi chỉ trừ 5 dù cuối phiên giữ 15 lot.
AG130 xác nhận độc lập tại t100/303, t200 và t211. Tại t199 bản cũ
đã từ chối đúng. Ba ca của AG cùng nguyên nhân với AG81-B.

- [income.rs](../rust/crates/quantbt-engine/src/account/carry/income.rs)
  kiểm cả thứ tự dispatch cùng tick. Khi fill đã ghi nhưng ngoài
  phạm vi anchor, dừng tại fixing, giữ 15 lot và cash 10.000.
- [observed.rs](../rust/crates/quantbt-engine/src/account/carry/orders/observed.rs)
  kiểm trade mới sau bước phân loại idempotency, trước thay đổi reserve.
  Nếu giao dịch xảy ra trước fixing đã chốt trên cùng tài khoản, mã và
  phía, dừng tại report, giữ 5 lot và khoản đã thanh toán nếu có.
  Không tự tạo bill điều chỉnh. Không dùng sự kiện chưa xử lý để từ chối
  sớm. Xem [hợp đồng](../docs/upgrades/q121-05/carry_contracts.md#ag8189--boundaries-for-proposed-and-recorded-account-operations).

[28 ca](../tests/q12116/test_ag_funding_cutoff.py) gồm 24 ca mới,
13 thất bại trên [ELF cũ](../.maturin/ag-retest17-codex/receipts/before-full.xml).
Sau sửa đạt [24](../.maturin/ag-retest17-codex/receipts/focus.xml)
và [4](../.maturin/ag-retest17-codex/receipts/cut3-fix.xml), gồm
mã khác và warm/cold tại t205, t220. Giữ lần lỗi harness trước khi
chọn đúng nguồn recorded reports. Rust 1.301 cộng 12 ca chạy riêng
và Clippy đạt. Cargo còn cảnh báo kế thừa workspace lints.
Exit còn [23 module](../.maturin/ag-retest17-codex/receipts/final-roster.sha256)
trên source và hai core cài mới, đối chiếu ID gốc, kiểm bản AG bàn giao
và [cleanup theo inventory](../.maturin/ag-retest17-codex/inventory.json).
Giới hạn tăng 8 GiB, giữ trống ít nhất 5 GiB và 100.000 inode.

### AG81-B và AG122–133 · Kết quả installed

**PASS_LOCAL_SCOPED** trên `a535935052fe936a25c5f3919a95e93abe332eeb`,
tree `27dcb993f907d6bd9f4946db35a3416c1ebba722`.
[Kiểm artifact và nguồn](../.maturin/ag-retest17-codex/review.json)
giữ hai core 1.4.0 `c5c996e3` trùng byte, sdist `b2e78c53`.
Cài riêng native 0.4.6 `0aa183ea` với ELF `c5c9d637` cho từng vai trò.
Đã so import origin, RECORD, 899 tệp core và manifest Rust. Rollback
đối chứng dùng cặp 374ab03 cài riêng, giữ nguyên 13 lỗi cũ trong 28 ca
trọng tâm. Phiên kiểm cục bộ dùng bản dựng dev của native.

| Nhóm ID độc lập | Direct | Rebuilt |
|---|---:|---:|
| [Hồi quy 23 module](../.maturin/ag-retest17-codex/receipts/final-roster.sha256), source cũng đạt 565 | 565 | 565 |
| [AG122–133 và 5 đối chứng RETEST](../.maturin/ag-retest17-codex/receipts/ag-replay.txt) | 52 | 52 |
| [Queue, rebate, reserve và cấp vốn](../.maturin/ag-retest17-codex/receipts/maker-v2-direct.xml), loại bốn ID AG130 trùng | 31 | 31 |
| [Vị thế đảo chiều và thời điểm trả funding](../.maturin/ag-retest17-codex/receipts/reversal-v2-direct.xml) | 15 | 15 |
| [Stop qua gap và amend giảm](../.maturin/ag-retest17-codex/receipts/gaps-direct.log) | 10 | 10 |
| [Tổng theo ID trong từng vai trò](../.maturin/ag-retest17-codex/coverage.json) | **673** | **673** |

[13 manifest bàn giao](../.maturin/ag-retest17-codex/receipts/ag-external.sha256)
đã được kiểm cùng hash 63 tệp AG, trace từng vai trò 12 vòng và
trace direct 11 nhóm trước. AG ghi 44/47 trên 374ab03. Codex chạy
lại đúng các tệp đó, 47/47 trên bản sửa. Chỉ ba kết quả AG130 đổi.
Tại t209, t210 và t211, sau khi từ chối giao dịch xung đột,
cash lần lượt 10.000, 9.995 và 9.995 với anchor. Payment đi trước
report cùng tick t210. Khi đảo chiều +10 thành −6, đổi riêng lượng
yêu cầu không đổi bill. Đảo tại t9 trước fixing t10 cho +6, đảo tại
t10 hoặc t11 cho −10 theo quy tắc boundary-first của ca không anchor.

AG131 có cash khả dụng 596 và reserve 404 khi chưa đủ thông tin
queue. Khi biết một lot phía trước và có print 5 lot tại 100, khớp
4 lot, rebate 4, cash 604, reserve 0. Với print 3 lot, khớp 2 lot,
cash khả dụng 600 và reserve 202. AG133 H3 chỉ chạy V4 Rust.
Codex kiểm riêng sáu đường giá Long/Short có gap bằng NautilusTrader
1.230.0 trên quote, Python và Rust trên OHLC và OLHC, cùng phí 0,1%,
spread 0 và đủ depth. Bốn ca khác chứng minh giảm lượng sau partial
giữ ưu tiên, tăng rồi giảm không lấy lại ưu tiên. Phí tối thiểu
từng fill giải thích chênh một đơn vị khi số lần khớp khác nhau.
Không ngoại suy sang queue thật hay sáu sai khác FOK trước đây.

[17 ID nguyên bản](../.maturin/ag-retest17-codex/receipts/final-retest-direct.xml)
nằm ngoài bảng. Cả hai vai trò giữ 11 đạt và 6 FAIL như 374ab03.
Hai kỳ vọng AG81 đòi ghi bù qua anchor hoặc tiêu khoản nạp chưa tới.
AG82 thay ID làm đổi thứ tự chia phần dư. AG85 so bộ đếm chưa biết
với 0. AG89 còn thiếu hỗ trợ pool ba tài khoản có độ trễ và hai
mandate cùng frontier. Năm đối chứng theo hợp đồng đạt, giữ nguyên
kết quả gốc. [Phiếu chạy độc lập trên a535935](../../ag-coordination-79-85/CANDIDATE_AG81B_a535935.md)
đã gửi AG. Bảng trên ghi lượt Codex chạy lại, chưa nhận kết luận của
AG trên ELF mới.

[Cleanup](../.maturin/ag-retest17-codex/cleanup.json) chỉ dọn scratch
đã kiểm, giữ 464 tệp và xác minh lại hash. Dung lượng trống tăng
856.842.240 byte và 6.471 inode trên filesystem chung. Cần cài mới
khi chạy lại. CI và phát hành tiếp tục tạm dừng.

### AG134–141 · Đối chứng sau AG81-B

Giữ [pin a535935](../../ag-coordination-79-85/CANDIDATE_AG81B_a535935.md)
và kiểm độc lập theo [phiếu tám vòng](../../ag-coordination-79-85/GOAL_AG134_141_VI.md).
AG kiểm lại AG81-B trước khi chạy AG134–141. OMA kiểm stop-limit,
BAR1M, OCO, queue và thanh lý, MAC kiểm vốn, Q121 giữ ledger và
đối chứng khớp lệnh, RI/APF kiểm báo cáo. Mỗi vòng cần bằng chứng
hai vai trò, kiểm âm, manifest và cleanup theo phiếu. Không nhận
chứng nhận sàn từ kết quả mô phỏng.

Codex giữ riêng việc kiểm hai kỳ funding với thời gian công bố đảo
thứ tự trên route recorded reports. Tính từng khoản từ lot thực tại
mỗi fixing, kiểm cash, receipt muộn, trường hợp xung đột và restore.
Exit cần ledger, hai vai trò offline và kiểm âm. Dự trù 512 MiB
tăng thêm, chừa 5 GiB và 100.000 inode, chỉ dọn scratch riêng. Không
đổi hợp đồng, mở CI hoặc phát hành.

#### Hai kỳ funding của Codex

**PASS_LOCAL_SCOPED.** Runtime `a535935`. [62 ca mới](../tests/q12116/test_funding_windows.py)
và 46 ca hồi quy đạt 108/108 với cùng ID trên source, direct và
rebuilt. [Biên nhận](../.maturin/ag134-funding-windows/review.json)
kiểm hai target cài mới, 899 tệp core và ELF `c5c9d637`.
Không sửa runtime. Giữ nguyên phần bàn giao AG và các seal trước.

- Tại t100, 5 lot có mặt nếu fixing viện dẫn fill cùng tick.
  Không có anchor, fixing đi trước fill. Tại t150, thêm 10 lot chỉ
  ảnh hưởng kỳ hai nếu xảy ra trước t150. Đảo thứ tự công bố và trả
  hai kỳ, dời receipt t165 sang t235, kiểm từng entitlement và bill.
  Đối chứng âm đổi chỗ hai khoản giữ nguyên cash vẫn bị phát hiện.
- Với kỳ hai trả trước, checkpoint t175, t185, t205 giữ đúng cash
  10.000 hoặc 10.030. Warm và cold cùng kết thúc tại 10.025 khi
  kỳ đầu trả −5. Giao dịch đã xảy ra trước t150 nhưng tới sau khi
  chốt kỳ hai bị chặn, giữ nguyên các khoản đã ghi.
- Mua 5 tại 100, đóng tại 110 cho gross 50. Kỳ đầu trừ 5, kỳ sau
  cộng 0 hoặc 10 theo lúc đóng. Native có risk khớp cash 10.045
  hoặc 10.055. [Lượt thử ban đầu](../.maturin/ag134-funding-windows/receipts/close1-direct.xml)
  có 16 lỗi do đòi báo cáo ngoài quyền của profile. Đã kiểm lại
  [guard hiện hành](../src/quantbt/core/financial_outcome_source.py#L256).
  Q121/RI còn giới hạn báo cáo cho order kèm risk. Fill replay dùng
  clock cục bộ và xác nhận riêng net 45 hoặc 55, không xác nhận
  quyền xuất báo cáo của route có risk.

[Cleanup](../.maturin/ag134-funding-windows/cleanup.json) giữ 29 tệp,
kiểm lại hash, tăng dung lượng trống 95.952.896 byte và 1.944 inode.

#### Đóng từng phần và báo cáo có snapshot risk

**PASS_LOCAL_SCOPED.** Kiểm bổ sung biên Q121/RI trên cùng runtime
`a535935`. [24 ca mới](../tests/q12116/test_funded_partial_closes.py)
mua 5 tại 100, bán 2 tại 110 và 3 tại 95. Gross bằng 5. Phí ròng
2 hoặc 4 khi thay rebate bằng phí. Kỳ đầu trừ 5, kỳ hai cộng 6
nếu giảm trước t150, cộng 10 nếu giảm tại hoặc sau t150. Hoán đổi
lịch công bố và dời receipt sau bill. Kiểm từng khoản trên ba cấu hình.

Thu hẹp mô tả ở mục trước. Cùng report thực thi đã ghi, cùng initial
risk, khi chỉ có initial risk thì closed_outcomes và fill_replay
khớp gross, phí, funding và net. Khi yêu cầu thêm risk_request cuối
phiên, ledger vẫn khớp, [bộ đọc](../src/quantbt/core/financial_outcome_source.py#L256)
trả unavailable theo hợp đồng. Q121/RI còn nợ quyền xuất episode
cho cấu hình này. Không bỏ kiểm risk để tạo báo cáo.

[114/114 ID](../.maturin/codex-funded-partial-close/review.json) ở source
và từng wheel, gồm 90 hồi quy. Đã đối chiếu ELF và 899 tệp core.
Giới hạn tăng 512 MiB, giữ trống 5 GiB và 100.000 inode.
[Cleanup](../.maturin/codex-funded-partial-close/cleanup.json)
chỉ thu hồi scratch đã kiểm, dung lượng trống tăng 131.354.624 byte.
Không thay đổi runtime. Biên nhận riêng của AG tiếp tục theo sổ chung.

### Tiếp nhận AG134–141 và kiểm funding khi thanh lý

**PASS_LOCAL_SCOPED** trên runtime `a535935`, ELF `c5c9d637`.
[Đối chiếu AG](../.maturin/codex-hedge-reconnect-141/ag-review.json)
xác thực 71 tệp test, chín manifest bàn giao, trace và JUnit từng lượt.
Codex chạy lại 52/52 ID trên mỗi bản cài, gồm 41 ca của tám vòng,
bốn ca gốc và bảy ca bổ sung AG81-B. Đã chọn đúng bốn ca AG81-B
từ module AG130, loại ba ca khác của module đó. AG81-B đạt kiểm lại
độc lập trong phạm vi fill đến muộn. AG140 có ba đối chứng Nautilus
về gap, post-only và IOC. Sáu sai khác FOK trước đây vẫn giữ riêng.

**Q121 và OMA** dùng [fixture chung](../tests/q12116/test_hedge_pool_funding_reconnect.py)
với hai vị thế hedge, hai ví góp thế chấp và một ví chi trả. Tính
theo đơn vị tiền nhỏ nhất. Tại t11, fixing lấy Long 10 và Short 6.
Tại t13, GTC giảm một lot giữ 3.600. Tại t14, GTC và IOC dùng chung
depth ở 65. Mỗi lot mất 3.500 và mỗi fill chịu phí tối thiểu 100.
Kiểm bill ở t13, t14 hoặc t15 với hai dấu và hai thứ tự nguồn.
Với mark 55, sau GTC, NAV pool bằng MM 825 khi vốn ví đã tính
funding là 11.625. Profile này chỉ kích hoạt IOC khi thiếu hụt dương.
Kiểm thêm hai điểm cách ngưỡng một đơn vị. Không dùng ví donor trả phí.

Với 11.300, depth 5 và payment tại t15, còn 400 sau IOC hai lot.
Ghi +600 trước −1.000 thì còn 0. Đảo thứ tự thì dừng tại debit,
giữ 400. Hạ vốn một đơn vị và ghi có trước thì còn 999 ở trạng thái
INCOMPLETE. Đọc partial từ lỗi. Thử lấy kết quả hoàn tất trên stream
đó phải nhận OutcomeUnavailable. Giữ log thăm dò lỗi này và các lần
InsufficientSpendable. So sánh trace thực với phiên liên tục tại bảy
điểm ngắt quanh reserve, fill, receipt t17 và t20. Kiểm thêm warm và
cold restore trước payment lỗi theo cả hai thứ tự.

[143/143 mỗi vai trò](../.maturin/codex-hedge-reconnect-141/review.json)
trên source, wheel trực tiếp và wheel dựng từ sdist. Có 87 ca mới và
56 hồi quy. Cả ba vai trò phát hiện 9/9 lần sửa đầu ra có chủ ý ở
giá, lượng, phí, funding, ví, donor, reserve, clock và thứ tự posting.
Đã kiểm 899 tệp core mỗi wheel. Budget tăng 512 MiB, giữ trống 5 GiB
và 100.000 inode. [Cleanup](../.maturin/codex-hedge-reconnect-141/cleanup.json)
giữ 58 tệp, chỉ dọn scratch riêng, dung lượng trống tăng 131.653.632 byte.
Không sửa runtime. Kết quả chỉ áp dụng cho hợp đồng mô phỏng đã kiểm.

### Nhiệm vụ AG142–147

**ASSIGNED.** [Phiếu sáu vòng](../../ag-coordination-79-85/GOAL_AG142_147_VI.md)
giữ đúng pin trên. AG135 có entry đầy đủ và IOC đóng một phần.
OMA cần kiểm entry khớp một phần và giá amend thực. AG136 chưa chứng
minh quyền OCO giữa hai strategy_id. Q121 cần kiểm hai chủ, V5 hợp lệ
và đối chứng stop-limit qua Nautilus. AG141 có correction thực nhưng
metadata thời điểm công bố được dựng lại. RI/APF cần lần theo receipt
đến consumer. MAC kiểm reserve và collateral khi FX trễ. Exit theo
từng giả thuyết cần oracle độc lập, đối chứng âm, trace hai bản cài,
ID riêng và cleanup. Guard hoặc thiếu route phải ghi rõ phạm vi.
Chưa tính nhiệm vụ được giao là kết quả. CI và phát hành tạm dừng.

### GTC khớp một phần khi sửa hoặc hủy cạnh tranh với thanh lý

**Phạm vi local** trên `74d1561`, runtime `a535935`, ELF `c5c9d637`.
Đối chiếu Q121 `95d4679`, RI `3000958`, OMA `26aaa56`, NEXT-07
`d05872d` và MAC `bcf5a33`. Phần giao là tài liệu kế hoạch và hợp đồng
order, reserve, risk, receipt. Giữ nguyên lineage và hợp đồng, không
đồng bộ nhánh. Q121 kiểm lifecycle và ledger, OMA kiểm maintenance,
RI kiểm thời điểm công bố. Tách khỏi [phiếu AG142–147](../../ag-coordination-79-85/GOAL_AG142_147_VI.md).
AG đã ghi START. Không mở CI hay phát hành.

[Ma trận](../tests/q12116/test_hedge_pool_amend_reconnect.py) dùng quote
có depth và hai phía trên một mã. Sau khi khớp một lot ở t12, lệnh
sửa hoặc hủy gửi ở t13, đến t13, t14 hoặc t15. Kiểm thời điểm hiệu lực
theo [phase policy](../rust/crates/quantbt-engine/src/session/causal_clock.rs#L150)
và [quyền đóng](../rust/crates/quantbt-engine/src/account/carry/orders/risk/maintenance.rs#L105).
Giới hạn này chỉ áp dụng cho route quote kiểm ở đây. Không áp dụng
thứ tự cùng tick này cho mọi mô hình BAR1M.

Exit cần kiểm tiền khả dụng và phong tỏa, phí, revision, fills, NAV,
shortfall và receipt. So phiên liên tục với warm và cold restore, đổi
riêng quote tương lai và kiểm âm bằng cách sửa kết quả. Chạy source
và hai vai trò installed. Budget 512 MiB, chừa 5 GiB và 100.000 inode.
Chỉ dọn scratch ghi trong [inventory](../.maturin/codex-pool-amend-reconnect/inventory.json).

**PASS_LOCAL_SCOPED.** [Kết quả](../.maturin/codex-pool-amend-reconnect/review.json)
đạt 86/86 ID trên source, wheel trực tiếp và wheel dựng từ sdist,
gồm 30 ca biên vốn và depth, 24 ca reconnect, sáu ca thay giá tương
lai và 26 hồi quy. Hai target khớp 899 tệp core và đúng ELF. Từng
vai trò phát hiện 9/9 thay đổi có chủ ý trên output. Các ca thăm dò
ban đầu dùng một tiến trình Python nhỏ giới hạn 1 GiB và thời gian
CPU, bộ pytest và hai bản cài chạy qua primus-build probe.

Với ví 11.000 đơn vị nhỏ nhất, sau hai phí vào và lần bán đầu,
t13 còn 3.600 khả dụng và 3.600 giữ cho lệnh. Khi t14 hủy hiệu lực,
IOC bán hai lot ở 65. Khi sửa giá lên 66 có hiệu lực tại t14, IOC
bán một lot ở 65, GTC giữ 3.500 và chỉ bán nốt ở t18 khi có giá 66.
Hai đường cùng còn 100 vì phần giá tốt hơn bù đúng một phí. Khi sửa
tới t15, lệnh cũ đã khớp nốt trước đó, amend nhận ORDER_ALREADY_TERMINAL.
Bỏ quote t18 giữ nguyên báo cáo kinh tế trước t18 kể cả khi client
nhận muộn. Khôi phục ở t12, t13, t14, t15, t17, t18 giữ đúng trace
và từng bút toán. Không tái hiện sai lệch runtime trong ma trận này.

[Cleanup](../.maturin/codex-pool-amend-reconnect/cleanup.json) giữ 33 tệp,
dung lượng trống tăng 131.174.400 byte và 1.958 inode. Đã phản hồi
AG về ID, thời điểm checkpoint giữa khớp và hủy, định nghĩa trường
và phân loại lỗi fixture trên sổ chung. Chờ bàn giao độc lập theo từng
vòng. Chưa suy rộng sang quyền lợi ở venue hoặc chiến lược live.

### Từ chối amend sau partial và thời điểm hủy qua reconnect

**Phạm vi Codex** trên `505149f`, giữ runtime `a535935`. Các SHA
Q121, OMA, RI, NEXT-07 và MAC đã đối chiếu như vòng trước. Chỉ giao
ở plan và các hợp đồng dùng chung. Không sửa nhánh khác. Q121 kiểm
ưu tiên và bút toán, OMA kiểm quyền đóng và thời điểm khớp. RI giữ
clock công bố. Mọi kết luận áp dụng cho profile và dữ kiện đã kiểm.

- [Hedge](../tests/q12116/test_hedge_pool_rejected_amend.py) có GTC 401
  bán một trong hai lot tại t12. Lệnh cùng giá đến sau có ID nhỏ hơn
  hoặc lớn hơn. Thử tăng tổng tại t13 và t14 khi IOC cũng tranh depth.
  Khi từ chối, so với phiên bỏ hẳn amend. Khi nhận, kiểm phí tối thiểu
  dự phòng cho từng lot có thể khớp tách biệt. Đổi giá short để có cả
  trường hợp vẫn breach và trường hợp hết breach sau khi khớp GTC.
- [Cancel sau gap](../tests/q12116/test_partial_cancel_open_close_ingress.py)
  tách giả thuyết AG143 khỏi OCO và nhánh nhiều chủ. Theo clock trong
  [hướng dẫn OHLC](../docs/ohlcv_execution.md#replacing-an-order-across-a-gap-in-v4-or-v5),
  V4 nhận cancel tại Open, V5 tại Close. Đối chứng thêm một bar dưới
  giá bán trước gap, so NAV, vị thế và từng fill Python và Rust.
- [Spot](../tests/q12116/test_partial_spot_cancel_reconnect.py) bổ sung
  phần AG147 còn thiếu. Tách lúc gửi hủy khỏi lúc có hiệu lực. Cắt trước
  và sau mỗi mốc, so reserve, receipt và actual fill với phiên liên tục.

Exit yêu cầu source, hai wheel offline cùng ELF, hồi quy, kiểm âm,
kiểm origin và [inventory](../.maturin/codex-rejected-gtc/inventory.json).
Giới hạn tăng 512 MiB, giữ trống 5 GiB và 100.000 inode. Chỉ dọn
scratch đã kê. Không bật hosted CI hay phát hành.

### Nhận và giao việc liên tục cho AG

Bobby duyệt tiếp tục các vòng kiểm trong phạm vi mô phỏng. Mỗi lần AG
bàn giao, kiểm hash, pin, JUnit và trace theo từng vai trò, chạy lại
fixture, đối chiếu oracle. Tách lỗi fixture, lỗi runtime, khác hợp đồng
và giới hạn dữ liệu. Ghi yêu cầu kiểm lại khi chưa đủ bằng chứng.
Codex chịu trách nhiệm sửa runtime và kiểm hồi quy trước khi đổi pin.
Sau khi nghiệm thu, ghi ACCEPTED và ASSIGNED trong [sổ chung](../../ag-coordination-79-85/CHANNEL.md)
dưới flock, giữ một START cho mỗi gói. [AG148–153](../../ag-coordination-79-85/GOAL_AG148_153_VI.md)
đã chuẩn bị với GTD, bracket nhiều lần khớp, đổi lưới, package,
vốn nhiều alpha và correction sau flat. Tình trạng dựa trên sổ,
không suy diễn AG đang chạy từ việc tạo phiếu.

#### Kết quả Codex trên cùng pin

[PASS_LOCAL_SCOPED](../.maturin/codex-rejected-gtc/review.json) với
137/137 ID mỗi vai trò. Có 57 ca hedge, tám ca V4/V5 và 12 ca spot
mới cùng 60 hồi quy. Chín đối chứng âm mỗi vai trò đều bắt được
sai lệch, gồm đảo thứ tự hai fill cùng giá. Hai wheel khớp 899 tệp
core và ELF `c5c9d637`. Bộ pytest và cài đặt chạy trong primus-build.
Các probe ban đầu chạy Python nhỏ giới hạn một GiB và 9–10 giây CPU.

Ở giá 65 và tổng mới ba lot, vốn 14.599 bị thiếu một đơn vị. Lệnh
cũ giữ revision 1, vị trí hàng chờ và cả hai GTC giữ tổng 7.200.
Khi vốn 14.600, revision 2 giữ hai lot còn lại, cộng một lot của
lệnh khác, tổng 10.800. Khi từ chối, đổi ID lệnh đến sau qua hai
phía của 401 không đổi người khớp trước. Khi short có giá vốn 110
thay vì 100, sau khi hai GTC khớp hết thì không còn thiếu maintenance.
Khi còn thiếu, IOC chỉ dùng depth và tiền còn lại của đúng ví.

V4 hủy kịp trước gap, NAV 1.022. V5 hủy ở Close sau fill tại Open
109, NAV 1.021. Thêm bar chưa chạm trước gap thì cả hai giữ một lot.
Trong ca spot, giữ 300 khi mới gửi lệnh hủy ở t6, đến t8 mới giải
phóng. Warm và cold restore khớp kết quả liên tục. Không có lỗi
runtime tái hiện được trong phạm vi này. [Cleanup](../.maturin/codex-rejected-gtc/cleanup.json)
giữ 49 tệp, dung lượng trống tăng 130.822.144 byte và 1.958 inode.
Chưa nhận bàn giao cuối AG142–147. Tám ca chưa đạt ở lượt direct
v3 của AG cần tách lỗi tạo fixture, khác hợp đồng và lỗi runtime.

### Trailing tại Open sau khi cập nhật ở Close

**Q121/OMA · Codex.** Trên runtime `a535935` kiểm bổ sung độc lập cho
AG145. Dùng [hợp đồng trailing](../docs/fast_intrabar.md#L188) và
[fixture](../tests/q12116/test_trailing_gap_cap_clock.py). V5 và
intrabar bracket là hai route riêng. Không suy ra giá khớp từ việc
ba backend có NAV bằng nhau.

Quy đổi theo chiều long, mua hai đơn vị ở 100. Phút đầu có đỉnh 115,
đáy 99, đóng 110. Khoảng cách 4 lấy mốc Close nên stop từ phút kế
tiếp là 106. Open 105 hoặc 106 phải khớp ở Open trước nhịp hồi qua
120. Open 107 rồi chạm 106 phải khớp đúng 106. Đáy 107 chưa chạm,
Close 109 với khoảng cách 10 không được nới stop, gap phút sau
phải thoát ở 104. Đảo chiều quanh 100 cho short và đổi thứ tự hai râu.
Kiểm cả hai fill, lý do, từng vị thế, tổng phí theo giá thực thi và
NAV qua reference, Numba và Rust. Tách đối chứng âm khỏi số ca mới.

Exit cần cùng ID trên source và hai wheel, cùng ELF và nhập đúng
package. [Inventory](../.maturin/codex-trailing-ag147/inventory.json)
giới hạn tăng 512 MiB, dự phòng 5 GiB và 100.000 inode. Chỉ dọn
scratch của đợt sau khi kiểm nguồn, hash, tệp đang mở và log.
Bàn giao AG có cổng riêng theo [chu trình](#nhận-và-giao-việc-liên-tục-cho-ag).

[PASS_LOCAL_SCOPED](../.maturin/codex-trailing-ag147/review.json).
126/126 ID trên từng vai trò gồm source, wheel trực tiếp và wheel dựng từ sdist.
48 ca mới và 78 hồi quy đều đạt. Chín biến đổi kết quả mỗi vai trò
đều bị bắt, gồm sửa giá vào hoặc ra, sai hướng, số lượng, thiếu
fill, sai lý do, vị thế, phí hoặc NAV. Đã xác minh 899 tệp core,
ELF `c5c9d637` và [cleanup](../.maturin/codex-trailing-ag147/cleanup.json).
Giữ 25 tệp, dung lượng trống tăng 101.302.272 byte và 2.097 inode.
Không phát hiện sai lệch runtime trong ma trận này. Không suy rộng
sang trailing cập nhật theo từng tick hoặc cơ chế xếp hàng của sàn.

### V5 sau callback và lịch tape

Q121/OMA kiểm lại chênh giá ở AG145. Theo [hợp đồng callback](../docs/ohlcv_execution.md#L513),
so sánh tape tại t với lệnh từ callback tại t−1 có cùng thời điểm
thực thi. Đối chứng âm dời callback sang t, phải đổi giá và không
được sử dụng râu của t. Kiểm bằng giá vào, dãy vị thế, thời điểm
khớp stop-limit sau gap, phí và NAV. Exit cần cùng oracle trên Python
và Rust, source và hai wheel. Giữ phiếu AG142–147 độc lập. Dùng
[ngân sách](../.maturin/codex-v5-callback-147/inventory.json) 512 MiB,
dự phòng 5 GiB và 100.000 inode. Chỉ dọn scratch sau khi kiểm hash.

#### Tiếp nhận AG142–147

Đã giữ [bản đã chạy của sáu fixture](../.maturin/codex-v5-callback-147/receipts/inputs.sha256)
trước khi AG sửa tiếp AG145. Kiểm [37 ID](../.maturin/codex-v5-callback-147/ag-review.json)
trên cả hai wheel bằng bản sao độc lập, sáu manifest, 77 hash
fixture bao gồm 71 tệp cũ, origin, trace và từng JUnit. Khi AG thay
AG145, đối chiếu hash của attempt-001 với bản đã giữ. Phiên bản mới
cần manifest riêng. Không cộng hai lần các ID chạy lại.

| Vòng | ID | Kết quả thực kiểm và giới hạn |
|---|---:|---|
| AG142 | 13 | Entry mua được 2/5 tại 95, TP chỉ đóng 2. Kiểm cold restore và hai feedback. Amend sát touch là fixture riêng. |
| AG143 | 9 | V4/V5 có hai strategy cùng tên nhóm OCO, kiểm lệnh hủy sai chủ, sibling và thời điểm gap. Profile có phân quyền riêng vẫn theo guard. |
| AG144 | 3 | Correction và fill có clock riêng. APF nhận NAV 109,96 ở t30. Chưa có luồng trực tiếp từ mọi correction đến RI. |
| AG145 | 6 | Tape V5 tại Close t1 so với callback t0. SELL đã vượt trigger tại Close khác BUY vượt stop và limit tại Open rồi quay lại. |
| AG146 | 3 | FX t10 khả dụng t15, NAV 200 lên 300, collateral 260. Recall hai alpha mới kiểm trên controller. |
| AG147 | 3 | Stop-limit và post-only có đối chứng Nautilus. Quote L1 có hai fill 2+2, sổ depth cố định khớp 2 và giữ 300 đến khi hủy. Không suy ra parity thanh khoản. |

[Ca độc lập Codex](../tests/q12116/test_v5_prepared_callback_cutoff.py)
đặt entry và stop-limit cùng lúc, cả hai phía, cả hai path và hai
backend. Có 32 ID. Mỗi ID chạy direct, prepared tĩnh và callback
prepared, kiểm cả cutoff phát lệnh. Với Long, vào ở Close 100 thì gap
93 kích hoạt stop 96, chỉ thoát lúc giá quay lại 95. Vào ở Close
kế tiếp 97 thì không được khớp vào chính râu trước đó. Gap 91 mới
kích hoạt stop. Nếu giá chỉ quay lại 94, lệnh còn chờ và hưởng giá
Open 98 sau đó. Nếu chạm đúng 95, thoát tại 95. So từng dòng phí,
vị thế và NAV với oracle độc lập.

#### Gói tiếp theo cho AG148–153

[Phiếu sáu vòng](../../ag-coordination-79-85/GOAL_AG148_153_VI.md)
giữ pin, runtime và giới hạn kiểm cũ. AG kiểm bằng fixture độc lập.
Q121/OMA nhận GTD, BAR1M và thay lưới. Q121 nhận atomic package và
bút toán. MAC nhận quyền vốn, RI nhận cutoff của correction sau flat.
Mỗi vòng cần phân biệt guard với khả năng đã thực thi, có ca âm
và đối chứng gần nhất. Codex nhận lại hash và kiểm hai wheel trước
khi kết luận. Sổ chung quyết định thời điểm bắt đầu.

#### Kết quả V5 và giao việc

**PASS_LOCAL_SCOPED.** [319/319 ca mỗi vai trò](../.maturin/codex-v5-callback-147/review.json)
gồm 32 ca mới và 287 hồi quy. Hai cảnh báo retired từ ca V2 gọi
tape ngoài lịch trên Python và Rust. Chín đối chứng âm mỗi vai trò
đều bắt sai lệch, kể cả phí đúng tổng nhưng sai bar. Không phát
hiện lỗi runtime cần sửa trong các ca vừa kiểm.

[AG145 attempt-002](../.maturin/codex-v5-callback-147/ag145-overlay.json)
đã chạy lại 6/6 trên hai wheel với source `66bf8c65`. Direct và
prepared tại t1 vào 100, thoát 110. Callback sau t1 và tape t2 cho
cùng entry tại 111. Trailing từ Close 112 thực sự thoát ở 108, tổng
phí 1,625 và NAV 1.014,375. Giữ manifest cũ và áp dụng bản bổ sung
khi kiểm 77 file nguồn của AG.

[Đếm theo ID](../.maturin/codex-v5-callback-147/summary.json) trên mỗi
wheel cho ba phần Codex và AG142–147 có 619 ca riêng biệt, gồm 157
ca mới của Codex, 37 của AG và 425 hồi quy. Tách 27 kiểm âm của
Codex. [Cleanup](../.maturin/codex-v5-callback-147/cleanup.json)
giữ 48 tệp, dung lượng trống tăng 104.529.920 byte và 2.179 inode.
Sổ chung ghi ACCEPTED cho AG142–147 và ASSIGNED cho AG148–153 lúc
14:45:36 UTC ngày 19/12/2026. Chưa nghiệm thu gói mới.

### Stop-limit đã kích hoạt khi FOK tranh thanh khoản

**Codex, Q121/OMA.** Nền `3630a9d`, runtime `a535935`. Đối chiếu
Q121 `95d4679`, RI `3000958`, OMA `26aaa56`, NEXT-07 `d05872d`
và MAC `bcf5a33` như vòng trước. Giao ở kế hoạch và hợp đồng
matching, receipt. Q121 kiểm lịch, bút toán và trace, OMA kiểm quyền
đóng và OCO. Không đổi nhánh khác. AG148 giữ GTD riêng.

Theo [quy tắc FOK](../docs/ohlcv_execution.md#L476) và
`native_event_chronological.replacement_reject_reason`, tạo gap
qua stop và limit, sau đó gửi IOC và FOK thay thế. Đảo thứ tự hai
lệnh, đổi sức chứa trước và sau ngưỡng khớp đủ, đổi hướng lệnh,
kiểm cả lịch Open và Close. Nếu thay thế thất bại, so với phiên
bỏ lệnh thay thế. Phần chưa khớp phải còn quyền thoát khi giá hồi
mà không cần chạm stop lần nữa. So giá, phí, số lượng, thời điểm,
trạng thái và NAV với oracle. Giữ nguyên chính sách đã công bố.

Exit cần ca mới, hồi quy và kiểm âm trên source cùng hai wheel,
xác minh ELF, origin, ID JUnit và hash. [Inventory](../.maturin/codex-triggered-replace/inventory.json)
giới hạn tăng 512 MiB, giữ trống 5 GiB và 100.000 inode, chỉ dọn
scratch sau kiểm hash và tệp đang mở. Nếu phát hiện sai lệch runtime
thì lưu chứng cứ ban đầu, kiểm nguyên nhân và mở lượt xác minh mới.

[Fixture mới](../tests/q12116/test_triggered_replace_contention.py)
có hai nhóm. Trong nhóm đầu, entry bốn lot, stop-limit Long có
trigger 94 và limit 98. Gap 91 kích hoạt, tới 99 có thể bán một lot.
Khi thị trường về 96, IOC một lot tranh với FOK muốn thay lệnh cũ.
Kiểm trạng thái trigger duy nhất, sibling OCO, giới hạn trượt giá
khi khớp phần còn lại tại các Open 99 và 105. Đảo chiều quanh 100
cho Short. Trong nhóm hai, sau partial còn ba lot, thử đủ sáu thứ tự
của FOK ba lot, FOK hai lot cùng trỏ một target và IOC một lot.
Với ngân sách 1–4, lệnh đến sau phải phân biệt target đã bị thay
với chỉ thiếu số lot khả dụng. Dựng lại tiền từ từng fill, đối chiếu
phí theo bar và định giá vị thế ở từng Close.

**PASS_LOCAL_SCOPED** trên [source và hai wheel](../.maturin/codex-triggered-replace/review.json).
603/603 ID mỗi vai trò gồm 192 mới và 411 hồi quy. Không cộng lượt
thử 96 ID đầu. Chín kiểm âm mỗi vai trò phát hiện cả đảo hai fill
cùng giá và thay ID dù NAV giữ nguyên. Trên từng vai trò, engine giữ
lệnh cũ khi thiếu thanh khoản và từ chối thay lần hai nếu target đã
bị thay. Không tái hiện sai lệch runtime trong mô hình sức chứa theo
nến. Chưa suy ra quy tắc queue hay ACK của sàn. Đã [cleanup](../.maturin/codex-triggered-replace/cleanup.json)
giữ 26 tệp. Dung lượng trống tăng 95.944.704 byte và 1.944 inode.

### BAR1M đảo chiều sau khi khớp thêm lệnh cha

Q121/OMA đối chứng bổ sung AG149 trên `5fe9205`, giữ pin và chủ
sở hữu như vòng FOK. Kiểm cash-spot khi lệnh cha mua 2 tại 92,
còn 4 tại 95, TP có thể trigger trước khi mua thêm. Cho giá đảo
chiều xuyên stop ngay ở phút thứ hai. Đối chiếu
[fill-OCO](../docs/upgrades/q121-10/oco_bracket_profiles.md#bar1m-after-a-partial-take-profit)
và `orders/algorithms_v1/fill_bracket.rs`. Activation VWAP giữ giá
tại lúc kích hoạt. Số lot dựa vào lượng đã khớp và quyền còn lại.
Đổi riêng cực trị, độ sâu và thời điểm restore để kiểm fill, NAV,
balance và clock. Đối chiếu cả hai feedback, cold restore,
hai wheel và source. Giữ AG149 làm bằng chứng riêng. Giới hạn
[512 MiB](../.maturin/codex-bar1m-activation/inventory.json),
dự phòng 5 GiB và 100.000 inode, chỉ dọn scratch sau kiểm hash.

[Đối chứng theo từng bước giá](../tests/q12116/test_bar1m_activation_reversal.py)
có 144 ca kết hợp hai cách kích hoạt, hai feedback, hai path, hai
tỷ lệ TP và ba mức mỗi cực trị. Thêm 24 ca ngắt phiên trước hoặc
đúng receipt đầu, hoặc trước receipt cuối. Giữ các lần thăm dò
trong log, không cộng vào kết quả. Đối chiếu cash, lượng base tự
do và bị giữ, NAV, phía khớp, thứ tự, report ID và độ trễ 20 ns.

Trong ví dụ [công bố cho người dùng](../docs/ohlcv_execution.md#bar1m-after-the-parent-fills-again),
phút sau có O/H/L/C 100/103/88/96. Nếu first_fill kích hoạt TP
100% trên OHLC, sau khi bán 2 tại 103 và mua thêm 4 tại 95, cả
4 lot mới bị giữ bởi TP. Không còn lot cho stop. Đổi sang OLHC
thì stop bán 6 tại 88. Khi TP 50% trên OHLC, bán 1 tại 103 rồi
stop bán 3 tại 88, hủy phần TP và bán thêm 2 tại 89. Nếu chỉ có
9 lot thanh khoản trong phút này, còn 1 lot bị giữ. Kết quả tuân
theo `emit_protection` và `fill_bracket` của native. Quyền giữ
chung inventory cho TP và SL là hợp đồng khác. Chưa suy rộng
quy tắc này thành quyền khớp thực tế của sàn.

**PASS_LOCAL_SCOPED** với [416/416 ca](../.maturin/codex-bar1m-activation/review.json)
mỗi vai trò, gồm 168 mới và 248 hồi quy. Chín đối chứng âm mỗi vai
trò đều bị phát hiện. Đã [cleanup](../.maturin/codex-bar1m-activation/cleanup.json)
giữ 35 tệp. Dung lượng trống tăng 95.944.704 byte và 1.944 inode.
Không có sai lệch runtime trong ma trận này. Cảnh báo phạm vi
fill-OCO đã vào hướng dẫn OHLCV. AG148–153 chưa seal cả gói.

### Bán maker và quyền thu hồi vốn theo receipt

Q121 và MAC kiểm trên a535935 lệnh spot bán thụ động khớp hai lần, lịch phí
đổi giữa lệnh và callback đến muộn. Dùng số dư quote đã nhận làm giới hạn
trong fixture của CapitalController. Kiểm chuyển quyền, chống chi trùng và
restore. Đối chiếu sổ AG148–153 độc lập trước khi giao tiếp.
Giới hạn 512 MiB, dự phòng 5 GiB và 100.000 inode. Giữ artifact, log và
biên nhận, chỉ dọn scratch riêng sau kiểm hash. Không đổi hợp đồng production.

Bổ sung hồi quy AG148 cho cả hai phía, V4/V5 Python và Rust. Kiểm GTD
hết hạn khi đóng, khi mở lại sau khoảng trống và sau khi đã khớp hết.
Dịch hạn 1 ns khỏi ranh giới để kiểm từ chối. So từng bar với sổ tiền
độc lập. Ghi riêng giới hạn SELL dùng biểu phí động trong AG152.

Đối chứng SELL có cùng giá limit và giá trần với dải rộng hơn một tick.
Kiểm cùng biểu phí đổi ở lần khớp thứ hai. Định lượng riêng phần đã chuyển
chủ để tránh cấp lại số dư cùng một ví ở lần nhận tiếp theo.

#### Bàn giao AG148–153

Codex chạy lại bản sao sáu tệp của Antigravity trên hai target sạch.
[Đối chiếu theo ID](../.maturin/codex-maker-recall-153/ag-review.json)
khớp 30/30 mỗi vai trò, cùng origin đã kiểm và cùng ELF `c5c9d637`.
Các SHA rút gọn dưới đây nhận diện fixture gốc của AG, kể cả những lần
chỉnh fixture trước khi chốt. Seed lần lượt từ 20261148 đến 20261153.

| ID | Tệp SHA-256 | Lượt | Ca | Kết quả độc lập và ranh giới |
| --- | --- | --- | ---: | --- |
| AG148 | b1d65d17a703 | v1 | 16 | Stop-limit khớp 2/4 tại 95, hết hạn trước hoặc khớp tiếp tại 98 theo GTD. Codex bổ sung Short và lệch 1 ns. |
| AG149 | a498ee958f6d | v1 | 5 | BAR1M đóng băng giá kích hoạt nhưng cập nhật số lot theo entry. Giữ phân biệt first fill và full fill. |
| AG150 | 720376aef54f | v1 | 3 | Đổi tick 1 sang 5, loại giá 102, không nhân đôi depth khi nhận lại snapshot. |
| AG151 | 80ff987e0378 | v2 | 2 | Gói ba chân thiếu một đơn vị phí dự phòng được rollback. Tài khoản thứ hai giữ quyền khớp. |
| AG152 | 517f1df8fd19 | v1 | 2 | BUY thụ động ghi phí 3 rồi −1 hoặc 3. Kiểm vốn riêng với dữ kiện khai báo. Codex bổ sung SELL từ callback. |
| AG153 | f8b14fcf50e7 | v3 | 2 | Sửa phí sau flat và mở lại, cash 10.990 → 10.994 → 10.996. Đọc archive ở tiến trình khác. Oracle phân bổ funding riêng không xác nhận phân bổ phí từng episode. |

Giữ 83 hash tệp AG. [Lịch sử](../.maturin/codex-maker-recall-153/history.json)
có 94/95 manifest khớp toàn bộ, 2.911/2.912 mục khớp nguyên byte. Ngoại lệ
là đúng một LF cuối runner AG79 đã ghi ở sổ chung. Sáu manifest mới khớp
193/193 mục. Manifest Rust bổ sung từ AG147 khớp tệp thực.
Sau nghiệm thu, Codex ghi ACCEPTED và giao [AG154–159](../../ag-coordination-79-85/GOAL_AG154_159_VI.md)
lúc 15:14:23 UTC. Chờ AG xác nhận START. Không giao quyền sửa runtime
hoặc Git cho AG. Chưa chứng nhận parity paper/live.

Hai ca thăm dò ban đầu kỳ vọng sai rằng SELL dải giá rộng với phí động
được nhận. Lưu [lần thất bại](../.maturin/codex-maker-recall-153/receipts/first-source.log)
và [18 đối chứng số dư](../.maturin/codex-maker-recall-153/receipts/probe-source.log).
Đổi tiền quote từ 0 đến 100 vẫn bị từ chối trước khớp theo
[hợp đồng định giá](../docs/upgrades/q121-16-4/U04_RISK_PRICE_SOURCE_REPORT.md).

**PASS_LOCAL_SCOPED** trên source, wheel trực tiếp và wheel từ sdist.
[Bộ 695 ca](../.maturin/codex-maker-recall-153/review.json) gồm 72 GTD,
51 SELL và 572 hồi quy. Chín đối chứng âm mỗi vai trò bắt được thay đổi
giá, hai clock, phí, hai ví, NAV và hai lần cập nhật số dư sai hạn.

[Bộ 24 ca dải giá](../tests/q12116/test_spot_sale_fee_band.py) kiểm
lệnh bán 5 lot tại 101. Khi trần 101, lần khớp đầu hai lot nhận 199
ở t9. Nếu biểu phí được biết muộn nhất t9, ba lot còn lại hoàn phí 3,
tổng nhận 505 tại t13. Nếu biết từ t10, phí lần hai là 3, tổng nhận 499.
Giữ 199 ở ngân quỹ qua restore, quyền chuyển cho peer tối đa lần lượt
301 và 300 vì gốc cấp 500. Trần 102 buộc repricing và bị từ chối. Không
đổi trần thật để ép mô hình chạy. Cầu nối vốn do fixture cấp, chưa chứng
nhận tự động đồng bộ quyền giữa các frontier cho mọi profile.

[Tổng theo ID](../.maturin/codex-maker-recall-153/totals.json) của ba lượt
Codex từ 5fe9205 gồm 507 mới và 1.231 hồi quy. Thêm 30 ID gốc AG trên
mỗi wheel. Giữ riêng 27 kiểm âm mỗi vai trò. Slot check chưa được cấp
do dự phòng bộ nhớ nên rút yêu cầu chờ, chuyển bộ 24 ca sang probe
sau 176 giây xếp hàng. [Cleanup](../.maturin/codex-maker-recall-153/cleanup.json)
giữ 62 tệp, tăng dung lượng trống 96.149.504 byte và 1.988 inode.
Không phát hiện sai lệch runtime trong phạm vi đã kiểm. CI và phát hành dừng.

### Bán một mã để tài trợ lệnh trên mã khác

Q121 kiểm độc lập với AG154–159 trên a535935, không đổi pin. Dùng
[đường depth](../docs/upgrades/q121-09/usage.md) của event_driven native
currency, hai tài sản cơ sở và một ví quote. Lệnh đặt sẵn tại sàn có thể
dùng tiền đã ghi trước khi client nhận báo cáo. Không cho callback dùng
tiền chưa nhận. Tách chi phí của lần khớp chủ động và thụ động, so quyền
dùng depth còn lại giữa FOK, IOC và GTC. Kiểm tác động của hủy lệnh, đổi
thời điểm, thiếu một đơn vị và cold restore. Dựng lại tiền tự do, tiền
phong tỏa, hai ví cơ sở và NAV. Đối chứng âm trên dữ liệu trả về.
Giới hạn 512 MiB, dự phòng 5 GiB và 100.000 inode. Cài offline từ
artifact đã xác minh, chạy source và hai wheel trong primus-build, giữ
log và bằng chứng, chỉ dọn scratch có trong inventory.

Mở rộng đường gọi chiến lược với lịch quyết định trùng receipt.
Đối chiếu [hợp đồng retry](../docs/upgrades/q121-08/order_transition_tables.md)
và [lịch phản hồi](../docs/upgrades/oma/oma-06-report.md#same-clock-sequential-and-sealed-delivery).
Kiểm lệnh do client phát từ số dư quan sát, kể cả khi lệnh đã lưu ở sàn
tiêu tiền trước callback. Một ý định gửi lại cùng ID và payload chỉ được
ghi tiền và dùng depth một lần. Tách các ID khác nhau ở cùng clock.

#### Đối chứng tiền bán, quyết định và lệnh trùng

[Ma trận hai mã](../tests/q12116/test_spot_proceeds_rotation.py) tách
216 ca quyết định đã đặt trước, 42 ca khôi phục ở bảy điểm cắt, 36 ca
print muộn sát lúc hủy và 90 ca mua theo số dư client. Hai mã định giá
100, ví có năm A. Lệnh mua B giữ 99 cho đến lúc hủy có hiệu lực.

- Vốn 100 còn tự do 1. Bán 2 A tại 101 một lần thu 201 sau phí.
  Lệnh mua hai B cần 202 để dự phòng hai lần khớp. Nếu bán tách làm
  hai lần, thu 200 và hụt một đơn vị. Phí thực mỗi lần khớp được
  đối chiếu riêng với tiền giữ, kể cả rebate. Độ sâu một lot tách
  FOK hủy hết, IOC khớp một và GTC giữ thêm 101.
- Thứ tự [clock](../rust/crates/quantbt-engine/src/session/causal_clock.rs)
  đặt cancel hiệu lực và admission trước execution. Print từ t5 tới
  t7 không được ghi ngược vào t5. Hủy tại t7 chặn sale. Hủy tại t8
  giữ sale đã khớp ở t7. Ba kết quả cuối có cùng NAV 600 nhưng số
  lot A/B khác nhau, lần lượt 5/0, 3/1 và 3/2. Cần kiểm ví, phí,
  trạng thái và từng receipt để phân biệt.
- Callback mua dùng ví đã nhận. Tại sàn, một lệnh khác có thể đã
  mua B ở t10 trước khi client nhận báo cáo ở t14. Tách từ chối vì
  thiếu tiền, depth rỗng và depth dương nhưng thiếu để khớp FOK.

[Ma trận retry](../tests/q12116/test_spot_receipt_retries.py) có
24 ca đồng clock và 18 ca gửi trước receipt. Vốn 101, giữ 99,
bán hai lần mỗi lần thu 100, báo cáo và lịch quyết định cùng t9.
Tuần tự đọc 102, 202, 202. Chế độ gộp đọc 202 một lần. Mặc định
có thể gọi nhiều lần với cùng số dư. [Native kiểm ID](../rust/crates/quantbt-engine/src/orders/execution_v1/submission.rs)
giữ đúng một lần mua khi gửi cùng lệnh, từ chối thay đổi khối lượng
với DuplicateConflict và giữ phần đã ghi. Hai lệnh có command ID
và order ID riêng được mua hai lần khi đủ vốn và depth. Ở t10
client vẫn chưa thấy lần mua đầu trong ví. Không dùng clock làm ID.

Các lần thử chưa đạt giữ nguyên trong biên nhận. Lần đầu cấu hình
market thứ hai trước khi đăng ký instrument. Oracle cho ví chưa có
posting ban đầu đòi một dòng toàn zero, trong khi terminal lưu thưa.
Buyer đầu tiên gửi lại ở mỗi callback. Oracle kế tiếp gán chung mã
lỗi cho depth rỗng và thiếu. Tách hai trường hợp theo
[matcher](../rust/crates/quantbt-engine/src/account/carry/orders/matching.rs).
Không tính các lượt thử vào số ca mới.

**PASS_LOCAL_SCOPED**. [599/599 mỗi vai trò](../.maturin/codex-spot-rotation-154/review.json)
trên source, wheel trực tiếp và wheel dựng từ sdist. 426 ca mới và
173 hồi quy. Cùng 899 tệp core và ELF c5c9d637. Chín đối chứng âm mỗi
vai trò phát hiện thay đổi fill, clock kinh tế, receipt, phí, working,
vốn bị giữ, nguyên nhân từ chối, số dư tương lai và NAV. Slot probe chờ
129 và 111 giây ở hai lượt có tranh chấp tài nguyên, không vượt giới hạn.
[Cleanup](../.maturin/codex-spot-rotation-154/cleanup.json) giữ 54 tệp,
dung lượng trống tăng 95.944.704 byte và 1.944 inode.

Chưa tái hiện sai lệch runtime trong ma trận này. Hồ sơ chỉ kiểm spot
mô phỏng theo đúng thứ tự sự kiện đã khai báo và hai mã cùng quote.
Không suy rộng sang độ trễ sàn hay đồng bộ tự động của CapitalController.
[Hướng dẫn sử dụng](../docs/order_fill_policies.md#same-clock-callbacks-and-order-identity)
đã bổ sung cách quản lý retry. AG báo START lúc 15:43:31 UTC. Codex đã gửi
sáu yêu cầu review qua sổ chung lúc 15:51:06 và 15:51:30. Các yêu cầu
này cần kiểm sau bàn giao, chưa tính vào kết quả Codex.

### Kiểm độc lập AG154–159 và giao lượt tiếp

Bobby yêu cầu nghiệm thu trước khi giao. Codex giữ runtime a535935 và
bản bàn giao 0cb5f7f. Theo [phiếu AG154–159](../../ag-coordination-79-85/GOAL_AG154_159_VI.md)
đối chiếu 89 fixture, SHA/tree, 6 manifest, từng ID JUnit và trace theo
vai trò, kiểm sáu yêu cầu review và chạy lại hai bản cài offline.
Giới hạn 512 MiB đĩa, dự phòng 5 GiB và 100.000 inode. Giữ cả log
và biên nhận. Chỉ dọn scratch đã kê trong codex-verify-ag159 sau
xác minh. Lỗi runtime phải xử lý trước khi chuyển pin.

**Nghiệm thu local theo phạm vi.** Trên mỗi wheel, 31 ID duy nhất đạt
không skip. Cả 31 dòng kinh tế tái lập nguyên bản theo stem đã chốt,
gồm v2 của AG156 và AG158. Hai lượt là 31 ca mới, không cộng thành 62.
Đối chiếu 899 tệp package với source trên từng bản cài, ELF c5c9d637,
137/137 mục thuộc sáu manifest mới. Lịch sử đạt 3.048/3.049 mục.
Ngoại lệ cũ AG79 là một LF cuối runner, không sửa seal.

| Vòng | Ca | Oracle và giới hạn đã kiểm |
|---|---:|---|
| AG154 | 5 | Hai stop tranh vốn theo thứ tự tape, NAV 109,776 hoặc 101,768. Trong ca crash, equity từ 149,776 về 0 và có cờ thanh lý. |
| AG155 | 16 | BAR1M hai feedback, VWAP 509/5, chênh một tick quanh stop và điểm quay đầu. Kiểm trigger riêng với fill, từ chối EXACT và cấu hình parent ngoài profile. |
| AG156 | 4 | Fixing t9/t10 dùng +5, trả −520. Tại t11 dùng −3, nhận 312. Restore trước receipt giữ cash 101470 sau ghi. Chiếu episode dùng dữ kiện literal riêng. |
| AG157 | 2 | Đổi giá cơ hội B tại t22 từ 100 lên 140 làm mất fill B, giữ A tại t6. Đây là lịch opportunity. Settlement khác bị chặn, cutoff FX kiểm riêng. |
| AG158 | 2 | Hai báo cáo cùng NAV cuối 10000, drawdown 0 và 4%. Kiểm riêng mốc thiếu, bổ sung peak và availability APF qua archive. |
| AG159 | 2 | QuantBT L2 khớp t5 và t7, cancel t6 trả ORDER_NOT_WORKING. NautilusTrader 1.230.0 L1 là đối chứng riêng, không chứng nhận queue sàn. |

[Review](../.maturin/codex-verify-ag159/review.json) có SHA-256
`f728cdab6f1d8e2dfa1f93e99698d13f0121baab17b10b922364951b2355b8e9`.
[Cleanup](../.maturin/codex-verify-ag159/cleanup.json) giữ 30 tệp đã kiểm,
dọn hai bản cài và cache thử, dung lượng trống tăng 96.661.504 byte
và 1.973 inode. Cần cài lại để chạy tiếp.

Đã ghi ACCEPTED và giao [AG160–165](QUANTBT_AG_INDEPENDENT_AUDIT_R160_R165_VI.md)
trên [sổ chung](../../ag-coordination-79-85/CHANNEL.md). Mỗi vòng cần
ít nhất ba giả thuyết, oracle trước chạy và biến đổi output qua cùng
phép so. Chờ bàn giao để Codex kiểm độc lập trước khi nhận kết quả.

### Codex C01–C10 và hàng đợi AG166–185

Bobby duyệt 10 vòng Codex chạy song song với [20 goal của AG](QUANTBT_AG_ROLLING_R166_R185_VI.md)
nối tiếp [AG160–165](QUANTBT_AG_INDEPENDENT_AUDIT_R160_R165_VI.md).
AG ghi sổ và test ở worktree riêng. Codex giữ thẩm quyền sửa, nghiệm thu
và commit local. Đã giao cả bốn gói dưới khóa CHANNEL lúc 16:24:29 UTC.
AG không cần chờ nghiệm thu giữa các gói. Pin a535935, không thay đổi
cơ chế thực thi để ép các profile có cùng kết quả.

| Vòng Codex | Đối chứng mới |
|---|---|
| C01 | V4/V5. Hai limit cùng bên, đảo tape ở các mức chạm khác nhau, chỉ đủ sức khớp một phần. |
| C02 | Cùng hai mức nhưng Open cải thiện cả hai giá. Tách thứ tự ưu tiên cùng cursor và giá thực thu. |
| C03 | IOC cắt qua lệnh thường rồi FOK không đủ sức khớp. Kiểm phần sức khớp còn dùng được ở wick. |
| C04 | Lệnh limit đã đứng một bar, cancel tại biên trước gap. Đối chiếu với không hủy và dữ liệu wick sau gap. |
| C05 | BAR1M. TP một phần với tỷ lệ khác và entry cải thiện giá trước khoảng trống. |
| C06 | SL sau TP còn dư, không có tick kế tiếp đủ điều kiện. Đối chiếu từng lượng bị giữ. |
| C07 | Cùng chuỗi qua restore trước và sau receipt, thay volume chỉ ở suffix, kiểm clock và ví. |
| C08 | Native L2. Đảo FOK và IOC ở các mức giá không đều, so từng fill với oracle integer. |
| C09 | Chia nhỏ demand quanh ranh depth, kiểm phí tối thiểu theo từng lần khớp và NAV. |
| C10 | Biến đổi mức ngoài limit với lệnh sau vẫn có quyền dùng, so các mức retention và tái lập sổ. |

Mỗi vòng cần oracle độc lập, biến đổi âm và ID mới. Đối chiếu hai wheel
và hồi quy liên quan. Chung một phase build/test C01–C10, tối đa 512 MiB
đĩa, 5 GiB và 100.000 inode dự phòng. Dùng một slot primus-build, giữ
hai target riêng đến khi chạy xong. Chỉ dọn scratch trong codex-c01-c10,
giữ test, pin, log, lần lỗi, JUnit và receipt. Sau AG185, đối chiếu từng
ID của AG160–185, manifest, origin, oracle, trace và cleanup. Ghi thiếu
khả năng riêng. Không suy rộng sang live hay tự phát hành.

**Gia hạn theo Bobby.** [AG186–195](QUANTBT_AG_ROLLING_R186_R195_VI.md)
nối tiếp AG185 trên cùng pin, hợp đồng test và ngân sách từng vòng.
Codex vẫn giữ C01–C10. Nghiệm thu tổng sau AG195 thay cho AG185.

#### Kết quả Codex C01–C10

**PASS local theo phạm vi.** 977/977 trên mỗi bản cài offline độc lập
direct và rebuilt từ sdist, không skip, ID trùng khớp giữa hai vai trò.
346 ca mới và 631 hồi quy. Kiểm 899 tệp package từng vai trò, xuất xứ
import và ELF c5c9d637 trên runtime a535935. Đối chứng âm dùng giá, thứ
tự, owner, lượng, phí hoặc số sự kiện sai qua cùng phép đối chiếu.

| Phạm vi | ID mới | Điều đã kiểm |
|---|---:|---|
| [C01–04](../tests/q12116/test_candle_ladder_cursor.py) | 144 | V4/V5, Python và Rust, hai phía. Wick ưu tiên lần chạm đầu. Gap khớp cả hai tại Open theo thứ tự tape nếu đủ lượng. V5 xử lý lệnh mới tại Close nên không thể hủy fill ở Open. FOK thường không đủ lượng thì hủy. |
| [C05–07](../tests/q12116/test_minute_quota_gap.py) | 120 | BAR1M hai feedback, hai path. Entry 12 tại 93, TP tại 104 theo phần ba. Sau gap, SL tại 89, phần TP được giải phóng cần lượt giá mới tại 90. Ví, thời gian nhận và warm/cold khớp qua bốn cutoff. |
| [C08–10](../tests/q12116/test_depth_permutation_account.py) | 82 | Ba mức giá, sáu hoán vị FOK/IOC và lệnh quét dư. Tách ở giữa một mức tạo thêm một lần thu phí tối thiểu. Thay ask ngoài limit chỉ tác động lệnh sau. So audit, compact và score ở chỉ tiêu chung. |

Lần candle1 sai đường dẫn, không chạy ca nào. Candle2 sai 32 kỳ vọng do
áp thời điểm V4 cho V5 và dùng mã từ chối REPLACE cho FOK thường.
Giữ nguyên log và fixture lỗi. Đã sửa oracle, không thay runtime.
[Biên nhận](../.maturin/codex-c01-c10/review.json) SHA-256
`82fa442d7983a6625ce6b9fc7184e0bb703feaee8e6c461b2494df4f733cb442`.
[Cleanup](../.maturin/codex-c01-c10/cleanup.json) giữ 27 tệp, dung lượng
trống tăng 95.932.416 byte và 1.941 inode. Cần cài mới khi chạy lại.
AG đang chạy trên pin độc lập. Chưa kết luận parity venue hoặc kết quả AG.

#### Nghiệm thu AG160–195 và đối chứng Codex

**PASS local theo phạm vi ngày 19-12-2026.** Codex tiếp nhận bảy gói từ
Antigravity qua CHANNEL.md và hai lượt bổ sung cuối. Pin runtime a535935,
tree 27dcb993f907d6bd9f4946db35a3416c1ebba722. Codex đã chạy lại từng
test AG từ bản sao kiểm hash trên hai bản cài offline độc lập, wheel trực
tiếp và wheel dựng từ sdist. Đã đối chiếu đầu ra từng ID với AG, JUnit,
nguồn import, hash ELF c5c9d637 và 899 tệp package trên mỗi vai trò.
[Biên nhận](../.maturin/codex-verify-ag195/review.json) SHA-256
`508a1422527a94b0488e51f6a5297eaa0369d98ba2c8e3281fe957d1d229d8b0`.

| Gói theo thời điểm nhận | ID trên mỗi vai trò | Điểm kiểm và giới hạn |
|---|---:|---|
| AG160–165 | 52 | Stop-limit V4/V5, BAR1M, correction qua đảo chiều, mark và cơ hội khớp. Alpha portfolio và FX stale kiểm trên hai route riêng. |
| AG166–170 | 38 | Phân biệt trigger và fill, trailing native với guard BAR1M. Không suy ra mọi profile tách mark và last. |
| AG171–175 và bổ sung 167, 169, 170 | 32 | Đóng từng phần, margin theo side, FX, vay và expiry. Funding âm không chứng minh rebate maker. |
| AG176–180 và bổ sung 171–175 | 54 | Basket, triangle, options và reserve. Chỉ tính kết quả ở từng tổ hợp đã chạy. |
| AG181–185 và bổ sung 176–180 | 49 | Gồm WFO và đối chứng Nautilus. Lượt WFO đầu chỉ giữ 27 ngày trước biên. |
| AG186–190 và bổ sung 183 | 133 | WFO giữ trọn 28 ngày fold đầu khi đổi 31 ngày sau đó. 72 ID AG187 trùng tình huống hồi quy BAR1M. |
| AG191–195 và bổ sung 187, 189, 190 | 59 | Hai bracket, phí maker, guard thiếu policy rút tiền. AG191 kiểm halt và expiry, chưa chứng minh rời rồi nhập lại universe động. |
| Bổ sung 194b, 195b | 26 | Fixing 99/100/101/125, số lot thực và bill +500. So 18 biến thể linear giữa event_driven và fill_replay. Giữ riêng kết quả spot và linear ở lần đầu. |

**443 ID AG mỗi vai trò** gồm 355 chính và 88 bổ sung, 443 dòng workload
khớp. Phần chính và bổ sung được tính đúng một lần theo ID. Mỗi ID
có thể lặp lại một tình huống kinh tế. Không cộng số lượt chạy thử.
55 manifest vòng này khớp 1.458 mục. AG xác nhận khôi phục các file
test AG162, AG163, AG164 về cùng hash với bản đã chạy. Đã giữ bản sao
đối chiếu. Kiểm [lịch sử](../.maturin/codex-verify-ag195/history.json)
gồm cả các lượt retest cho kết quả 4.507/4.508 mục trên 157 manifest.
Ngoại lệ có từ AG79 là ký tự xuống dòng cuối run_ag.py. Không sửa seal.

**118 ID Codex bổ sung** đạt trên từng wheel. Chủ thể nghiệm thu là
Codex, AG giữ bài kiểm độc lập trong worktree riêng.

| Đối chứng | ID | Oracle |
|---|---:|---|
| [GTC sau TP](../tests/q12116/test_partial_parent_quote_lock.py) | 12 | Mua 2 tại 92, bán 2 tại 105. NAV 20.026. Sau cold restore giữ đúng (tổng lot − 2) × 95 và phần cash còn dùng được. |
| [Rebate và maintenance](../tests/q12116/test_hedge_fee_maintenance_boundary.py) | 6 | Với gross profile đã khai báo, NAV 9,59 dưới MM 9,60 mới giảm long 2. Tại 9,60 và 9,61 giữ nguyên. Short −6 không đổi. |
| [Funding và expiry](../tests/q12116/test_expiry_funding_retirement.py) | 24 | Correction tới trước, cùng hoặc sau report retirement. Ba lot nhận đúng một bill revision 1, đúng một lần nhả reserve. |
| [Amend sau trigger](../tests/q12116/test_armed_limit_amend_priority.py) | 48 | V4/V5 Python và Rust. Tăng, giảm và sai bước lot khi một lệnh khác tranh cùng Open. Đối chiếu trigger duy nhất, khối lượng còn lại và ledger. |
| [Qua nửa đêm UTC](../tests/q12116/test_funding_interest_midnight.py) | 18 | Dùng entitlement và funding_payment thật cùng pay_interest. Hai debit 5 trên cash 9. Model proposal chặn khoản thứ hai, khi cùng mốc khả dụng thì carry đi trước. Recorded fact giữ số dư −1. Cash 10 về 0. Clock lãi không cục bộ bị từ chối. |
| [Receipt của hedge](../tests/q12116/test_option_hedge_funding_receipt.py) | 10 | Giữ bill tại 19, chỉ dời receipt 19/21/25/27/28. Callback nhận đúng một lần ±500 và hai lần thanh toán option 100.000/150.000. Kiểm NAV, long option đã hết hạn và short −50. |

Tổng 977 + 443 + 118 = **1.538 ID đạt trên mỗi vai trò**, không skip.
Lượt dò biên ban đầu đã lưu lỗi clock và thiếu tiền, sau đó kiểm đúng
mã lỗi, ID và số dư còn lại. Không phát hiện lỗi runtime mới tái hiện
trong phạm vi này. Không thay đổi engine. Các kiểm tra trên fixture
không chứng nhận parity sàn, paper/live hay mọi tổ hợp backtest.
[Cleanup](../.maturin/codex-verify-ag195/cleanup.json) giữ 223 tệp và
thu hồi scratch sau kiểm hash. Trống tăng 95.379.456 byte và 2.052 inode,
trong ngân sách 512 MiB, dự phòng 5 GiB và 100.000 inode. Phải cài mới
khi chạy lại. Không chạy hosted CI, push hoặc phát hành.

### Nghiệm thu AG196–215 và đối chứng Codex

Ngày 20-12-2026, Codex kiểm lại [20 vòng](QUANTBT_AG_ROLLING_R196_R215_VI.md)
trên runtime `a535935052fe936a25c5f3919a95e93abe332eeb`, tree
`27dcb993f907d6bd9f4946db35a3416c1ebba722`, tools `2e83af1`.
[Biên nhận](../.maturin/codex-verify-ag215/review.json) SHA-256
`fcf586eb8d0c2081062763a255b3379ee6cec93094f20cb712c5fe89d47b62ae`. Mỗi lần cài CPython 3.12
dùng wheel trực tiếp hoặc wheel dựng từ sdist cùng native ELF
`c5c9d637`. Đối chiếu import origin, hash và 899 tệp package với source.

| Gói | ID mỗi bản cài | Bằng chứng và giới hạn |
|---|---:|---|
| AG196–200 | 23 | AG196 gọi lại cùng đối chứng khi không hủy. AG197 kiểm controller. AG198 đổi universe giữa các lần chạy. AG199 tách quyền và bracket. Chưa có đổi cột khi phiên đang mở. |
| AG201–205 | 11 | AG201–204 kiểm quyền vốn ở controller. AG205 gọi event_driven, simulate và backtest mỗi hàm hai lần theo trace độc lập. Giữ [đính chính](../.maturin/codex-verify-ag215/receipts/ag205-erratum.txt) cho bộ đếm rỗng do đọc nhầm khóa. |
| AG206–210 | 55 | AG208 chưa liên kết OCO. AG210 có Nautilus 1.230.0 và QuantBT cùng bán tại 104, hủy trước thì không bán. Chỉ xác nhận điều kiện kích hoạt, không đồng nhất clock, queue hay khối lượng. |
| AG211–215 | 47 | AG211 giữ độ trễ FX cố định, AG212 dùng NET, AG214 chưa có phí đồng thứ hai với FX trễ. AG215 gắn một số giá trị kỳ vọng vào dữ liệu so và lưu JSON. Không dùng lượt đó để chứng nhận archive native. |

Codex chạy lại 136 ID và so từng dòng workload, trace lời gọi, JUnit
và bản sao nguồn của 20 vòng. Cả 657 mục trong 20 manifest khớp.
[Kiểm lịch sử](../.maturin/codex-verify-ag215/history.json) khớp
5.164/5.165 mục trên 177 manifest, giữ nguyên ngoại lệ LF của AG79.
Số ID không đại diện cho số giả thuyết kinh tế độc lập.

| Kiểm bổ sung | ID | Oracle và điều kiện |
|---|---:|---|
| [Rời và vào lại trước ACK](../tests/q12116/test_universe_reentry_packed_ledger.py) | 12 | Strategy đổi membership và phát lệnh mới. GTC cũ đã khớp 2. Hủy hiệu lực đúng t14 thắng cơ hội khớp, hủy muộn hoặc không gửi thì khớp thêm 3. Funding −2 tại t11. Cash 994 hoặc 992. So ID, thời điểm, lượng, giá, phí, ví và NAV trên matching, fill replay và bản đọc lại trang native đã đóng gói. |
| [OCO sau partial](../tests/q12116/test_oco_retired_revision.py) | 80 | V4/V5 Python và Rust, hai chiều. Sau fill 1 hoặc 2 lot, AMEND và REPLACE vào sibling đã hủy phải báo unknown order. Sửa lượng còn chờ của lệnh sống về 1 hoặc 3, sửa sai bước không làm mất lệnh. |
| [TP trước thanh lý](../tests/q12116/test_partial_tp_before_pool_closeout.py) | 10 | BAR1M hai ví settlement. TP 1 tại 151, vốn 173 cho NAV 49 dưới MM 49,2 nên bán bắt buộc 4 tại 95. Vốn 174 cho NAV 51 nên không bán bắt buộc. Đổi lượng TP và kiểm lại sau restore tại C4 + 19 ns, cả hai chế độ feedback. |
| [Sửa bill sau mở lại](../tests/q12116/test_hedge_reopen_bill_revision.py) | 12 | BAR1M hedge đóng short −6 và mở lại −2. Khi đổi rate từ 1% sang −2%, khoản điều chỉnh riêng short là −18, riêng long là +30. Đối chiếu vị thế gốc, tiền, clock và restore. Route hedge thông thường vẫn từ chối correction ngoài capability. |

Giữ log lần đầu của 16 ca dùng sai nghĩa AMEND và 12 ca đối chứng âm
đọc thiếu trường currency. Đã sửa oracle theo [lượng còn chờ V4/V5](../docs/ohlcv_execution.md)
và kiểm đủ bộ ba clock, currency, amount cho funding. Sau sửa, mỗi bản
cài đạt 136 AG + 114 Codex mới + 327 hồi quy = **577 ID**, không skip.
Không tái hiện lỗi runtime mới. Không suy ra parity paper/live.

[Cleanup](../.maturin/codex-verify-ag215/cleanup.json) giữ 119 tệp,
kiểm hash trước và sau khi dọn hai bản cài riêng. Dung lượng trống
tăng 99.762.176 byte và 2.684 inode, trong ngân sách 512 MiB với
dự phòng 5 GiB và 100.000 inode. Lần sau cài lại từ artifact đã ghim.

### Nghiệm thu AG216–235 và đối chứng Codex

Ngày 20-12-2026, [gói 20 vòng](QUANTBT_AG_ROLLING_R216_R235_VI.md)
dùng runtime `a535935052fe936a25c5f3919a95e93abe332eeb`, tree
`27dcb993f907d6bd9f4946db35a3416c1ebba722`, tools `b1fa811`.
Codex kiểm lại JUnit, workload, trace theo từng ID, nguồn với bản sao
đã chạy và hash của 579 mục trên 20 manifest. [Đối chiếu lịch sử](../.maturin/codex-capital-ag235/history.json)
giữ nguyên 177 manifest cũ. Khớp 5.743/5.744 mục trên 197 manifest,
ngoại lệ là ký tự xuống dòng cuối tệp ở AG79.

| Gói | ID AG mỗi vai trò | Kết quả và phạm vi |
|---|---:|---|
| AG216–220 | 41 | Hai mã đã đăng ký tranh vốn quanh ACK hủy. AG217 đổi eligibility bên gọi, tập mã của engine cố định. AG218 kiểm controller và guard NET riêng. AG219 cấp FX đã chọn cho mỗi cutoff. AG220 kiểm phong tỏa phí khi giữ, giảm và hủy GTC. |
| AG221–225 | 29 | V4/V5 có hai nhóm OCO thật và stop-limit qua gap. AG223 so hai đường bằng tính tay. AG225 chạy Nautilus 1.230.0 cho hai ca thoát hết. Lần partial trên QuantBT còn hai lot bị TP giữ. Xem đính chính trong kênh chung, giữ nguyên báo cáo gốc. |
| AG226–230 | 28 | AG226 chạy TP và FX riêng. AG227 bán IOC thông thường. AG228 trễ receipt correction của short gốc, chưa có fixing thứ hai. AG229 tách ngưỡng IM và MM. AG230 gọi stream trực tiếp với lệnh thoát thường. |
| AG231–235 | 23 | AG231 phân trang hai mã và chặn source ID trùng. AG232 có ca hồi quy sửa phí. AG233 cho lệch 2 khi tách fill có phí cố định. AG234 lệch NAV 0,012 do funding theo mốc khác nhau. AG235 đọc archive tại t13 và t30, cash 995 và 1.023. Clock kiểm trên fill là thời điểm kinh tế. |

#### Bổ sung bằng chứng trên cùng ứng viên

| Bài kiểm | ID | Oracle và đối chứng |
|---|---:|---|
| [Arrival và admission](../tests/q12116/test_arrival_lots_vs_admission.py) | 45 | IOC chỉ khớp đúng cơ hội khi đến. SELL thường có thể mở short nếu BUY trượt. Với vốn 43, 44, 45, phân biệt từ chối với đã nhận nhưng hết depth và giữ 2 tiền phí. |
| [Post-only, FOK và FIFO](../tests/q12116/test_post_only_reject_fok_wallet.py) | 24 | AMEND bị từ chối phải giữ reserve và ưu tiên. FOK bốn lot cần giữ 416 dù khớp hết chỉ tốn 408. Kiểm hai IOC sau đó và snapshot trùng. |
| [TP một phần](../tests/q12116/test_partial_tp_commitment_gap.py) | 144 | Long và short, hai policy OCO, bốn độ trễ feedback. Fill-OCO chưa sinh stop khi TP giữ toàn bộ tồn còn lại. Trigger-OCO hủy TP và kịp cơ hội t26 khi delay 0 hoặc 1, trễ khi 2 hoặc 3. [Hợp đồng bracket](../docs/upgrades/q121-10/oco_bracket_profiles.md#when-a-stop-has-no-free-lots). |
| [Trailing cùng cực trị](../tests/q12116/test_trailing_equal_extrema.py) | 72 | Cùng OHLC, cùng thứ tự hai cực trị, hồi 4, 5 hoặc 6 tick cho NAV 19.991, 20.029 hoặc 20.028. Đối chiếu native và client qua restore. Last trước fill còn hiệu lực nếu chỉ Mark đổi. [Chọn nguồn giá](../docs/upgrades/q121-10/policy_examples.md#which-price-starts-a-trailing-stop). |
| [Stop đã kích hoạt và funding](../tests/q12116/test_funded_stop_release.py) | 30 | Stop tại t10, funding −3 tại t11, receipt t16, ngắt ở năm mốc. GTD t21 hoặc t22 hết hạn trước touch t22, cash 995. GTD t23 cho 3 lot tại 94, cash 975. Hủy child có thể dẫn tới retry của parent còn quyền. |
| [TP, FX và hai mandate](../tests/q12116/test_ranked_closeout_after_tp_fx.py) | 26 | Một lần BAR1M bán TP 1 tại 151, rồi FX 2,5, 3 hoặc 3,5 cần 0, 1 hoặc 2 IOC. Hai thứ tự ưu tiên chia năm lot thanh khoản, tính lại NAV và MM sau từng IOC. Từ chối FX tương lai. |
| [Ngân sách tín hiệu](../tests/q12116/test_signal_budget_vs_equity.py) | 16 | Hai mức vốn, long và short. Đính chính AG234 theo [cách tính portfolio](../docs/portfolio_engine_v3.md). Tín hiệu 0,003 nhân 100.000 được 300, còn nhân 10.000 được 30. Với multiplier 3 và giá 100 chỉ trường hợp đầu đủ một lot. |
| [Hai lần đảo chiều qua zero](../tests/q12116/test_split_reversal_packed_turnover.py) | 7 | Chốt từng tape tại t30, gồm funding −3 và phí khai báo 2 mỗi fill. Dựng turnover 301, 816, 1.422 từ trang archive, kiểm ví và UPL. Đổi riêng đồng phí hoặc giá trong bản đọc với cash giữ nguyên, cả hai sai lệch đều bị bắt. |

Bảy ca cuối bổ sung hai trường mà comparator của AG chưa kiểm trực tiếp.
AG233 tính turnover trong oracle nhưng bỏ qua khi so. AG235 lấy currency
nhưng chỉ so số lượng phí. Oracle bổ sung dùng phí của tape đầu vào,
không suy ra biểu phí sàn hay tự khớp từ fill replay.

Giữ log trước khi sửa fixture. AG227 từng đặt cơ hội trước arrival,
AG229 từng suy từ thiếu fill sang bị từ chối. Codex đã thử sai độ trễ
của stop và hiệu lực Last trước entry, sau đó tách đối chứng theo clock.
Với funding, lần đầu thiếu capability, retry chưa có giới hạn phù hợp
và so ID nội bộ giữa hai cách chia tape. Khi dùng cùng prefix, warm
và cold phải khớp nguyên trang operations. Khi so với chạy một lần,
chỉ đổi tên ID liên kết nội bộ trong miền [2^57, 2^58) theo thứ tự
xuất hiện, giữ nguyên các quan hệ, ID nguồn, lượng, tiền và clock.

Portfolio giữ việc đổi universe giữa phiên với lệnh GTC. Q121 và OMA
cần chứng cứ FX được phát hành trong phiên cho phí đồng thứ ba, lệnh
thanh lý có mandate cùng GTC giảm và correction gặp fixing kế tiếp.
RI giữ giới hạn đọc theo receipt. Không dùng NAV của tài khoản tại t13
để suy ra client biết bill trước t16. Chưa kết luận parity paper/live.

**PASS local theo phạm vi.** [Biên nhận](../.maturin/codex-capital-ag235/review.json)
SHA-256 `bcaf5ab15f8938edb65020372fc5e3f4853cfb21406613310edd2f1a46ea5041`.
Mỗi vai trò CPython 3.12 đạt 121 ID AG, 364 ID Codex bổ sung và 436 ID
hồi quy, tổng 921, không skip. Đây là số ID riêng biệt, có các phép
kiểm cùng giả thuyết. Đã đối chiếu import, 899 tệp package với source,
wheel trực tiếp và wheel từ sdist cùng ELF `c5c9d637`. Chưa tái hiện
lỗi runtime mới trong ma trận. Không CI, push hoặc phát hành.

[Cleanup](../.maturin/codex-capital-ag235/cleanup.json) giữ 141 tệp và
kiểm hash hai phía lúc dọn hai bản cài. Trống tăng 97.521.664 byte và
2.131 inode. Ngân sách tăng 512 MiB, dự phòng 5 GiB và 100.000 inode.
Cần cài lại từ artifact khi chạy lại.

## Nghiệm thu AG236–255 và đối chứng Codex

Ngày 20-12-2026, [phiếu](QUANTBT_AG_ROLLING_R236_R255_VI.md) với runtime
`a535935052fe936a25c5f3919a95e93abe332eeb`, tree
`27dcb993f907d6bd9f4946db35a3416c1ebba722`, tools 43fbdf6 trên
4d060b0, worktree AG 04e38c7. Codex kiểm từng test_copy của hai vai trò
với nguồn AG, sao chép riêng, cài offline CPython 3.12 và chạy lại từng
ID. JUnit, nội dung quan sát, trace, import origin, 899 tệp core với
source và ELF c5c9d637 đã đối chiếu trên direct và rebuilt từ sdist.
Giữ riêng các ca native stream không gọi QuantBTEndpoint. Cảnh báo
record_property của JUnit xunit2 thuộc bài hồi quy depth, đã kiểm cả
properties và trạng thái ca.

| Gói | ID AG mỗi wheel | Mục manifest | Phạm vi đã chạy |
|---|---:|---:|---|
| 236–240 | 65 | 205 | Trigger, chase, resync, phí maker, FOK và IOC |
| 241–245 | 141 | 139 | BAR1M, GTD, mandate thật, FX và hedge |
| 246–250 | 53 | 201 | Funding, phí, FX theo thời gian, quyền theo owner và expiry |
| 251–255 | 19 | 126 | Portfolio, triangle, archive, correction và reconnect |

**PASS local theo phạm vi.** [Biên nhận](../.maturin/codex-overlap-ag255/review.json)
SHA-256 `56c42d571e28e68a4504a3fc194a629fbfa30fea544730825a7a8e02de16a53f`.
Mỗi wheel đạt 278 ID AG, 513 ID bổ sung và 555 ID hồi quy, tổng 1.346,
không skip. ID đo số ca riêng trong JUnit. AG242 có 72 ca cùng ma trận
với hồi quy, AG239 cũng kế thừa ca phí. Các biến thể và hai vai trò
không nhân số giả thuyết kinh tế. Toàn bộ 671 mục của 20 manifest mới
khớp. [Kiểm lịch sử](../.maturin/codex-overlap-ag255/history.json)
duyệt cả thư mục lồng, xác minh 6.414/6.415 mục trong 217 manifest.
Giữ ngoại lệ LF đã biết của r79/attempt-001/run_ag.py. 197 manifest
trước giữ nguyên digest. Không nâng ngoại lệ cũ thành PASS.

### Ca bổ sung và giới hạn diễn giải

- Q121. AG240 cập nhật absolute tại 100, chưa xóa 101. Adapter AG dùng
  L2 và xét điều kiện FOK thủ công. [45 ca](../tests/q12116/test_fok_depth_omission.py)
  đo mức thứ hai bằng IOC qua snapshot, absolute và delta. Thêm
  [24 ca BacktestEngine](../.maturin/codex-overlap-ag255/test_fok_external.py)
  gửi lệnh hai chiều vào NautilusTrader và QuantBT. Cả hai khớp oracle
  lượng, giá, giờ, phí, wallet và NAV sau cập nhật depth. Sáu divergence
  FOK cũ dùng tape khác vẫn giữ riêng. [96 ca stop](../tests/q12116/test_partial_stop_edit_across_break.py)
  kiểm fill sau partial qua khoảng trống lịch. GTD trùng Open kế tiếp
  đã hết hạn khi AMEND V5 tới đúng mốc. Giữ log oracle ban đầu của
  Codex dự kiến sai ACK và lần sửa tuple trong harness Nautilus.
- OMA và Q121. [36 ca pool](../tests/q12116/test_cancel_hold_pool_penny.py)
  phân biệt NAV so với MM 12 bằng một cent qua GTC, funding, cancel,
  depth và restore. AG244 đảo dấu một bill giữa các lượt. AG245 mở
  lại Short. [36 ca hướng đối diện](../tests/q12116/test_bar1m_cover_increase_clock.py)
  giữ funding −10 và +6, đóng Short thủ công rồi tăng Long. Trước
  touch 1 ns cần vốn 130, đúng touch cần 108. Hai feedback giữ seal
  và receipt +20 ns. Không suy rộng sang hai bracket độc lập.
- Q121 và portfolio. [96 ca phí đổi ví](../tests/q12116/test_retro_fee_peer_cancel_clock.py)
  kiểm quyền bán tại mốc cũ và không có posting của revision bị bác.
  Oracle đã sửa vì phí base và một lot bán đều tiêu hold của lệnh bán.
  AG247 kiểm GTC và correction ở các lượt riêng. AG249 tách controller
  và shared netting. [72 ca hai fixing](../tests/q12116/test_funding_revision_at_next_fix.py)
  đảo chiều, sửa bill đầu đúng fixing sau, đối chiếu hai PnL qua restore.
  AG246 đặt correction trùng payment sau. Codex đã bổ sung source clock
  cho fill nối tiếp và sửa oracle để đọc revision hiện hành của bill.
  [4 ca FX](../tests/q12116/test_fee_wallet_late_fx_stream.py) đi qua
  bốn cold restore mỗi ca. AG248 bản cuối cũng nạp đủ hai FX cùng phiên.
- [96 ca expiry](../tests/q12116/test_expiry_claim_spend_frontier.py)
  ghép GTC bị retire, funding sửa, giải tỏa và bán spot trên chính ví.
  Vốn 100 trừ 7 lỗ, 2 phí và 6 funding còn 85 sau release. Claim 16
  chỉ nhả 5 lúc payment. Chi 90 đạt, 91 bị bác. AG250 kiểm thêm mã
  khác bằng replay riêng. Còn thiếu lệnh thật của mã thứ hai tranh
  quyền dùng tiền đúng mốc retirement.
- RI và portfolio. AG251 so prepared trên chronological một mã. Route
  portfolio từ chối prepared qua guard. AG252 kiểm rollback triangle.
  AG253 và AG255 dùng packed archive thật. Mutation sau đọc bắt sai
  đồng phí, correlation ID và economic_at khi NAV 1.023 giữ nguyên.
  Receipt, parent lineage và quyền đọc panel RI cần chứng cứ riêng.
  AG254 v3 nạp correction và mark tương lai khi flat. [8 ca mở lại](../tests/q12116/test_reopen_before_late_mark.py)
  dùng vị thế Long hoặc Short nhạy giá 105 và 200. Trước availability
  hai prefix NAV trùng nhau, sau đó chênh đúng theo side. Kiểm ở native
  NAV, chưa khẳng định đầy đủ exposure và drawdown RI.
- Đã giữ các lần AG lỗi do JSON tuple và Fraction, CapitalView và
  trạng thái quyết định, lịch thiếu B, turnover 808 và phí làm cash
  còn 1.002 rồi 996. Chưa tái hiện lỗi runtime mới trong các lượt chốt.
  Không sửa engine, không tuyên bố parity sàn hoặc paper/live.

[Cleanup](../.maturin/codex-overlap-ag255/cleanup.json) kiểm hash trước
và sau, giữ 153 tệp, dọn đúng hai bản cài và scratch riêng đã hết dùng.
Tăng trống quan sát 97.529.856 byte và 2.091 inode. Ngân sách tăng
512 MiB, giữ 5 GiB và 100.000 inode. Cần cài lại khi tái kiểm.

### Nghiệm thu AG256–265 và đối chứng Codex

[Phiếu và phạm vi](QUANTBT_AG_ROLLING_R256_R265_VI.md). Hai bản cài
CPython 3.12 offline từ wheel trực tiếp và wheel dựng từ sdist dùng
chung native 0.4.6, ELF c5c9d637. Core 1.4.0 tại a535935, tree
27dcb993f907d6bd9f4946db35a3416c1ebba722. Tools 43fbdf6 trên
4d060b0. Đối chiếu nguồn AG tại 04e38c7 với bản sao từng lượt,
manifest, import origin, JUnit, workload và số lần gọi thực.
Không cộng đôi ID giữa hai bản cài. Các biến thể có thể cùng kiểm
một giả thuyết kinh tế.

#### Các phép kiểm độc lập

- Q121 và OMA. [96 ca V4/V5](../tests/q12116/test_owned_tp_then_stop_rebound.py)
  dùng hai backend, hai phía và OHLC/OLHC. Stop thị trường đã kích
  hoạt dù hết volume tiếp tục giữ ưu tiên khi giá quay lại qua TP.
  FOK của alpha khác chỉ được phần còn lại. Kiểm từng fill, owner,
  phí, vị thế và equity trên từng bar.
- Q121 và OMA. [72 ca BAR1M](../tests/q12116/test_gap_rebound_child_priority.py)
  với một bracket kiểm cả hai feedback qua cold restore tại C3+19.
  Nếu TP đã giữ 4 lot và bán 1, lần chạm 112 có thể bán 3. Với fill-OCO,
  stop mới phải đợi lần giá tiếp theo. [Ví dụ và NAV](../docs/ohlcv_execution.md#bar1m-when-the-next-open-crosses-both-resting-exits).
  Hai chủ lệnh trong AG257 thuộc V4/V5. Phần BAR1M của AG257 kiểm
  warm và cold riêng. Không suy ra quyền hủy chéo hai bracket trên BAR1M.
- Q121. [64 ca đổi phí](../tests/q12116/test_transient_fee_queue_priority.py)
  ở budget 200–203. Phí 3 xuống 1 rồi về 3 làm lệnh mất ưu tiên khi
  lượng có thể mua tạm tăng. Tại 201–202, nếu đã biết giá phí thấp
  trước t8, peer 11 khớp trước 10. Nếu biết muộn, thứ tự vẫn là 10 rồi 11.
  AG256 kiểm REPLACE sau partial, AG258 tách partial maker QuantBT
  với đối chứng thật qua Nautilus BacktestEngine và hai ca hồi quy AG240.
  AG259 kiểm epoch mới trong lúc chase sửa giá. AG260 kiểm fee clock
  và giảm lượng, gồm một guard đổi đơn vị demand.
- Q121. [24 ca sửa bill](../tests/q12116/test_revised_bill_fee_hold.py)
  dùng cả depth và quote, đảo thứ tự hai phí. Ví thứ ba giữ 21 đơn vị
  sau fill. Correction nhả 1 hoặc 3. Chi quá đúng một đơn vị bị từ chối
  ở 503. So từng trang tài khoản với prefix, không ghi phí hoặc
  posting dở dang. Trang funding của phiên INCOMPLETE từ chối đọc.
  Giữ log đầu khi test cố đọc trang này và log chẩn đoán từng trang.
- Portfolio. [72 ca cấp vốn](../tests/q12116/test_capital_frontier_replay.py)
  cạnh tranh chuyển 30 và thu hồi 10, hạn mức khả dụng 29–35. Đảo
  input, thứ tự owner, debit ngoài, ID quanh 2^53 và retry qua
  checkpoint. Kiểm quyền giảm, ngân quỹ và residual. Đây là kiểm
  CapitalController. Có 8 ca trộn receipt đã xử lý với ý định mới.
  Khi dùng lại snapshot cũ, chỉ retry thuần được trả nguyên quyết định.
  Batch có ý định mới bị bác trước khi xét khóa, checkpoint bất biến.
  Lượt native trong AG263 chạy riêng.
- Q121. [48 ca bán hai lần](../tests/q12116/test_post_expiry_split_conversion.py)
  tách lần bán t24 với lần bán đúng payment t25. Sau sửa, cặp
  cash và nghĩa vụ là 90 phải trả 3 hoặc 87 phải thu 3. Hai lần
  được bán tổng cộng 87 hoặc 90. Kiểm hai phí, số dư và thứ tự
  thanh toán trước bán. Nếu vượt một đơn vị, phần đã trả vẫn còn
  nguyên. Giữ hai log probe cùng lỗi đọc trường count tùy loại
  nghiệp vụ, sau đó đối chiếu đúng loại ở t21, t22, t24 và t25.
- Q121 và RI. [8 ca archive](../tests/q12116/test_expiry_release_archive_links.py)
  kiểm trực tiếp liên kết giải tỏa và sửa quyết toán với cùng
  PositionSettlement. Đổi riêng causation_id hoặc settlement_operation_id
  sang ID thanh toán thật sau đọc. Bộ so chỉ ra ID và trường sai,
  kể cả khi toàn bộ số tiền giữ nguyên. Kiểm riêng bộ đọc bác hash
  manifest sai. Không gán khả năng phát hiện sai nghiệp vụ cho codec.

#### Kết quả và phần chưa chứng nhận

- AG256–260 có 159 ID. AG261–265 có 38 ID. Cả hai gói dùng 10 tệp
  nguồn đã đối chiếu với test_copy và 324 mục hash mới. Lần cuối
  AG263 v3 kiểm snapshot cũ rồi snapshot hiện hành, AG264 v2 phân
  biệt đã nhận 8 hay 5 ở t19. AG265 v2 kiểm đổi causation_id của
  hai fill đóng cùng giá và correlation_id của hai bill cùng tiền
  khi NAV vẫn là 1.024. Giữ riêng các log trước đó và bản sao chẩn
  đoán. AG262 kiểm NAV chưa khả dụng lúc FX mất hiệu lực và số dư
  ví bằng 27. Kiểm lại lịch sử 227 manifest với 6.739 mục. Giữ
  ngoại lệ AG79 thêm LF cuối file đã biết.
- Gói kỹ thuật cục bộ chỉ tính ID đạt trên cả hai bản cài. AG261
  đổi thứ tự phần hoàn và thu phí trong correction. Còn thiếu lệnh
  cancel GTC độc lập tranh với refund cùng mốc. AG264 nhận thanh toán
  đầu trước correction. Chưa chứng nhận mọi hoán vị payment.
  Hai chủ bracket BAR1M, parity sàn, sáu sai khác FOK cũ và tự khớp
  paper/live giữ điều kiện riêng. Không đổi engine, pin hay quyền CI.

[Biên nhận](../.maturin/codex-frontier-ag265/review.json) có SHA256
`b800fec8963e5a097fa5f4fc8b91da87298c0f9ce1b1e1df7fb13ba738276fef`.
Mỗi vai trò đạt 1.185 ID gồm 197 AG, 384 Codex mới và 604 hồi quy
Codex. Không cộng lượt thử trước seal hoặc 64 ca controller chạy
lại. Hai ca AG240 được giữ trong nhóm AG. Kiểm 899 tệp core mỗi vai
trò khớp source. [Cleanup](../.maturin/codex-frontier-ag265/cleanup.json)
giữ 122 tệp cùng mọi artifact gốc, kiểm hash trước và sau dọn hai
target riêng. Dung lượng trống tăng 94.949.376 byte và 1.984 inode.
Ngân sách 512 MiB, giữ trống 5 GiB và 100.000 inode. Cài mới khi chạy lại.

## Đối chứng Codex trong khi AG266–275 đang chạy

Bộ kiểm độc lập trên runtime a535935, tools 43fbdf6, Python 3.12,
core 1.4.0, native 0.4.6, ELF c5c9d637. Đọc cùng
[phiếu AG](QUANTBT_AG_ROLLING_R266_R275_VI.md) và
[quy tắc khớp thụ động](../docs/upgrades/q121-09/queue_latency_limits.md).
Mỗi ID tham số tính một lần qua hai vai trò. Năm nhóm dùng dữ kiện tổng hợp.

| Nguồn | ID mới | Phép kiểm và giới hạn |
|---|---:|---|
| [FOK và OCO](../tests/q12116/test_oco_partial_requote_peer.py) | 192 | V4/V5 Python và Rust, orders và callback. Hai chủ đặt cùng tên nhóm. Đảo thứ tự IOC với REPLACE FOK sau partial. Thiếu một lot phải giữ phần còn lại của lệnh gốc. So phí, tồn kho và equity từng bar. |
| [Hai bracket](../tests/q12116/test_dual_bracket_rebound_capacity.py) | 74 | Hai đường giá, hai chế độ feedback, restore tại close +19 ns. Với OHLC và 20 lot, sau entry 10, TP 4 và entry Short 5 chỉ còn một lot để mua lại. Khi phút sau có 5 lot ở 100, stop Short lấy 4 trước stop Long lấy 1. Hai ca từ chối cùng phía là guard. |
| [Trailing và funding](../tests/q12116/test_trailing_exit_revised_funding.py) | 72 | Fix tại 8 trước partial giữ năm lot, tại 9 chỉ giữ phần dư. Sửa bill trước, cùng hoặc sau lần thoát cuối. So posting, vị thế, entitlement, revision và NAV khi khôi phục. |
| [Ví phí](../tests/q12116/test_cancel_revision_wallet_order.py) | 54 | Quote và depth. Payment theo lịch đi trước cancel hiệu lực cùng tick. Kiểm giữ trước từng lot, thu phí theo fill, hoàn phí, dư khả dụng và tính nguyên vẹn sổ khi từ chối debit. |
| [L2 sau post-only](../tests/q12116/test_snapshot_touch_after_taker.py) | 48 | Đối chiếu hai phía, có hoặc thiếu mức cùng phía, chạm giá, bốn lượng trade và hai điểm restore. IOC còn đủ hai lot sau reject. Không gán vị trí hàng chờ khi chỉ thấy phía đối ứng. |

Giữ [lần thử đầu](../.maturin/codex-reversal-ag275/receipts/first-analysis.json).
Có 84 lỗi kỳ vọng gồm 66 ca chưa đổi FX báo cáo, 6 ca chờ dòng Short
chưa từng mở và 12 ca tính phí một fill bằng mức giữ trước. Hai probe
chẩn đoán không cộng vào kết quả. Lần tiếp có 24 lỗi trên 32 ca L2 do
giả định mỗi print tự cấp vị trí hàng chờ. Thay toàn bộ nhóm này bằng
48 ca có cả đối chứng cùng phía. Trên direct giữ đúng 661 ID xanh có
nguồn không đổi từ [lượt còn lỗi](../.maturin/codex-reversal-ag275/receipts/confirm-direct.xml)
và [48 ID mới](../.maturin/codex-reversal-ag275/receipts/validated-direct.xml).

[Wheel dựng từ sdist](../.maturin/codex-reversal-ag275/receipts/validated-rebuilt.xml)
đạt 709/709 trong một lượt. [Biên nhận Codex](../.maturin/codex-reversal-ag275/review.json)
SHA256 `8d1e28623b2c2920713ac0b3d0daff87cb30ff5bc2ba589e45d9d54fa402aa63`
đối chiếu cùng 709 ID ở hai vai trò, gồm 440 mới và 269 hồi quy.
899 tệp core mỗi vai trò khớp source. Kiểm lại 227 manifest trước
AG266, giữ ngoại lệ LF đã biết ở AG79. [Cleanup](../.maturin/codex-reversal-ag275/cleanup.json)
giữ 44 tệp, kiểm hash trước và sau khi dọn hai bản cài. Dung lượng
trống tăng 95.768.576 byte và 1.938 inode. Ngân sách 512 MiB, dự phòng
5 GiB và 100.000 inode. Cài mới khi chạy lại.

Nghiệm thu local phần Codex. Chưa có lỗi engine mới được tái hiện ở
các ca này. AG266–275 có biên nhận và quyết định riêng sau bàn giao.
Còn mở phối hợp hai alpha cùng phía trong bracket và thay lịch phí
động trong hedge pool. Không suy rộng thành parity sàn hoặc paper/live.

### Nghiệm thu AG266–275 và cận phí của lệnh đến sàn

[Phiếu AG](QUANTBT_AG_ROLLING_R266_R275_VI.md). Codex kiểm lại test ở
04e38c7 với bản sao của từng lượt, dùng hai bản cài offline CPython 3.12
trên runtime a535935052fe936a25c5f3919a95e93abe332eeb, tree
27dcb993f907d6bd9f4946db35a3416c1ebba722. Core 1.4.0 trực tiếp và
dựng từ sdist, native 0.4.6 cùng ELF c5c9d637. Tools 43fbdf6 trên 4d060b0.

| Vòng | ID mỗi wheel | Hành vi đã đối chiếu và giới hạn |
|---|---:|---|
| AG266–267 | 57 + 100 | Parent khớp hai giá, độ trễ ACK và gap sau trailing. V4/V5 so AMEND trước và sau khi stop đã kích hoạt nhưng hết volume. Trailing trên ba runtime intrabar được kiểm riêng. |
| AG268–269 | 67 + 31 | Hai owner dùng cùng ID nhóm OCO với FOK thiếu một lot. Tách L2 post-only, queue và trade print. BAR1M tăng parent khi TP đã giữ quyền, kiểm hai feedback. Lệnh tại clock công bố ngoài hợp đồng vẫn bị từ chối. |
| AG270 | 27 | Quyền đóng của ví 7 và phần giữ sau khi giảm GTC. Lịch phí đổi bậc trên spot chạy riêng. Hedge dùng phí cố định, giữ guard HEDGE_ORDER_SCOPE. |
| AG271–272 | 41 + 38 | Funding đổi dấu khi sửa GTC bị từ chối, tách receipt và thời điểm posting. Mandate trước khớp một phần, mandate tiếp theo thiếu FX đúng hạn. Restore FX được kiểm riêng. |
| AG273–275 | 27 + 19 + 4 | Đổi owner khi thiếu depth, giảm trước receipt, rebate ngoại tệ, FX mất rồi khôi phục, đóng và mở lại cùng mã. Đọc archive thật của fixture và phát hiện thay entitlement hoặc parent dù NAV giữ nguyên. |

[Gói đầu](../.maturin/codex-ownership-ag275/checked-266-270.json) có
282 ID JUnit và 26 dòng workload của AG. Codex thu riêng kết quả hoặc
ngoại lệ theo từng ID trên hai wheel. Lưu lượt đầu có 48 lỗi do bộ
quan sát đọc trực tiếp order_id tùy chọn. Sửa bộ quan sát rồi chạy lại
toàn gói trên cả hai vai trò. Kiểm hash trực tiếp trên artifact do trường
hash kỳ vọng ở gói đầu ghi đường dẫn. [Gói sau](../.maturin/codex-ownership-ag275/checked-271-275.json)
khớp 129 ID với 129 dòng trên mỗi wheel, sửa số 127 trong ghi chú của AG
theo JUnit. Chỉ chuẩn hóa đường dẫn module khi so ID. Đếm 411 ID riêng
biệt, có nhiều biến thể cùng kiểm một giả thuyết.

#### Đối chứng AG270 bổ sung của Codex

[96 ca đến sàn và 40 ca cận phí](../tests/q12116/test_hedge_pool_arrival_fee_bound.py)
tách hai giả định của lần thử AG270 v4. Lệnh đến t18 cần print để
khớp thụ động. Lệnh đến t24 có thể lấy depth tại snapshot mới. Khi ví
7 giữ cả hai lot Short, giảm GTC sau lúc phát mandate không thể tăng
quyền thanh lý đã cấp. Với Long 4 giữ hai lot, IOC được khớp một lot
ở 62 và một ở 61, phí lần lượt 62 và 61 cent. NAV pool còn 7,77.

[Ví dụ cho người dùng](../docs/endpoint.md#same-instrument-hedge-accounting). Mark 60, SELL 61
một lot, phí 1% theo notional. Cải thiện tối thiểu 100 cent và giảm MM
60 cent đủ bù cận phí 160 cent. Khi được nhận và khớp ở 62, sổ chỉ thu
62 cent, NAV 7,38. Tăng cận lên 161 cent khiến lệnh bị từ chối và NAV
giữ 6. Kiểm riêng hai phía, đảo thứ tự, hiệu lực sửa t23–25, restore
t22, t23, t24 và t28. Dựng lại tiền, phí, PnL, lot, depth, NAV, IM, MM
và thiếu hụt. Không cấp quyền đổi bậc phí động trong hedge pool.

#### Kết quả local ngày 20-12-2026

[Biên nhận](../.maturin/codex-ownership-ag275/review.json) SHA256
`4616201a2b5f3b9a43335587bcd8cf9a27b233c7fd611171da966cddaf812780`.
Mỗi vai trò đạt 700/700 ID gồm 411 AG, 136 bổ sung và 153 hồi quy.
[Ca mới direct](../.maturin/codex-ownership-ag275/receipts/trial-direct.xml)
và [hồi quy direct](../.maturin/codex-ownership-ag275/receipts/validated-direct.xml)
khớp tập ID [lượt gộp rebuilt](../.maturin/codex-ownership-ag275/receipts/validated-rebuilt.xml).
Mỗi bản cài có 899 tệp core khớp source. Kiểm 361 mục của mười
manifest mới. Trong 7.100 mục của 237 manifest lịch sử, chỉ còn
LF cuối tệp AG79 đã ghi nhận. Không sửa bằng chứng cũ.

[Cleanup](../.maturin/codex-ownership-ag275/cleanup.json) giữ và
xác minh 83 tệp, thu hồi hai bản cài tạm. Trống tăng 99.733.504 byte
và 2.099 inode. Ngân sách 512 MiB, dự phòng 5 GiB và 100.000 inode.
Cài lại khi chạy tiếp. Chưa tái hiện lỗi runtime mới trong ma trận đã
kiểm. OMA và Q121 giữ nợ đổi bậc phí động trong hedge và các tổ hợp
được đánh dấu riêng trên phiếu. Không suy rộng sang parity paper/live.

### AG276–280 và đối chứng Codex về quyền khớp sau gián đoạn

[Phiếu AG276–285](QUANTBT_AG_ROLLING_R276_R285_VI.md). Dùng runtime
a535935052fe936a25c5f3919a95e93abe332eeb và tree
27dcb993f907d6bd9f4946db35a3416c1ebba722. Hai bản cài core 1.4.0
offline CPython 3.12 dùng native 0.4.6, ELF c5c9d637. Tools 43fbdf6,
tools_base 4d060b0, AG tại 04e38c7. Q121 giữ khớp lệnh, posting và
funding. OMA giữ quyền sử dụng độ sâu, clock và maintenance. RI chỉ
đọc những gì đã đến client.

#### Ba bộ mới của Codex

- [96 ca L2](../tests/q12116/test_queue_reveal_split_print.py).
  Sau gap, epoch mới mở ở t27 nhưng mức 61 xuất hiện ở t28.
  Print hai lot đến t29 có clock kinh tế t26 hoặc t27 không thể lấy
  hai lot đứng trước ở 61. Print t28 lấy được. Kiểm print tiếp theo
  bốn lot hoặc tách 1 + 3, đảo owner, có hoặc không hủy trước reset.
  Tính trước từng phần khớp theo thứ tự hàng chờ. Đối soát phí theo
  từng fill, cash từng ví, lượng giữ, vị thế, PnL và NAV qua restore.
- [72 ca trailing](../tests/q12116/test_trailing_quote_lifetime_fix.py).
  Hai phía, nguồn t5, thanh khoản mô phỏng bắt đầu đủ điều kiện ở
  t7–10. Khi kích hoạt t9, quote từ t7 tuổi tối đa 2 còn hiệu lực,
  tuổi tối đa 1 đã hết. Fixing ở t9 đi trước khớp cùng mốc nên cả hai
  ca đều tính funding trên năm lot. Với Long, thoát sớm hai lot ở
  121 cho NAV 20.054. Lỡ mức này cho NAV 19.998. So từng receipt,
  posting và entitlement tại sáu điểm khôi phục. [Quy tắc tuổi theo
  route](../docs/endpoint.md#same-instrument-hedge-accounting).
- [64 ca BAR1M](../tests/q12116/test_partial_profit_maintenance_retry.py).
  Sau mua 10 ở 100 và TP khớp 2 ở 108 còn 312 tiền và 8 lot. Ở mark
  61, FX 2, IOC bán một lot ở 66 còn NAV 6 và MM 8,54. Bán hai lot
  còn NAV 16 và MM 7,32. Trường hợp đầu cho IOC tiếp theo bán 2 ở 67
  nếu deficit vẫn còn. Nếu mark lên 62 trước lần kiểm thứ hai ở phút
  sau, NAV 20 đã vượt MM 8,68. Dữ liệu phút sau không được loại IOC
  đã thực thi trong phút trước. Kiểm cả hai feedback, số lượng TP bị
  hủy, thời điểm seal, receipt trễ 20 ns và bốn điểm restore.

#### Đối soát độc lập gói đầu

[Gói AG276–280](../.maturin/codex-expiry-ag285/checked-276-280.json)
có 81 + 48 + 25 + 61 + 41 ID. AG phân loại 216 mới, 12 đối chứng và
28 hồi quy. Đã kiểm 194 mục trong năm manifest, test_copy, JUnit,
workload theo ID và số lần gọi thực. Trên 12 ca AG279 bỏ print trễ,
bộ quan sát Codex ban đầu không đọc hai biến with_stale và no_stale.
Đã thu lại riêng hai nhánh trên từng wheel, giữ nguyên 256 ID.
AG276 kiểm stop-limit GTD trên V4/V5. AG277 tách tuổi quote mô phỏng
khỏi tuổi depth. AG278 phân biệt thiếu inventory với thiếu depth trong
limit của FOK. AG279 tính quyền từng ví từ tape. AG280 kiểm mark đổi
một tick sau TP partial, giữ stress joint margin ở phép kiểm riêng.

#### AMEND và tự kiểm phép so

[96 ca V4/V5](../tests/q12116/test_stop_leaves_or_cancel.py) trên
Python và Rust, hai phía, lệnh tĩnh và callback. Stop 6 đã khớp 2.
AMEND 2 giữ hai lot có thể khớp tiếp. Muốn dừng toàn bộ lượng còn
lại cần CANCEL. Sửa lượng không hợp lệ phải giữ cả giá cũ và ưu tiên
của bốn lot còn lại. Lệnh cùng giá đo phần thanh khoản được nhường.

Giữ hai lượt direct có 16 lỗi kỳ vọng mỗi lượt. Lượt đầu coi số liền
dưới 1 là thiếu lot. Lượt sau dùng bước ngay dưới 1 làm đơn vị ULP.
[Hợp đồng lượng](../docs/ohlcv_execution.md) dùng thang lớn hơn giữa
lượng yêu cầu và lượng chuẩn hóa. Ở đây ULP tại 1 bằng 2 mũ −52,
gấp đôi bước ngay dưới 1. Thiếu 1 hoặc 8 ULP được nhận, thiếu 9 ULP
bị từ chối. Kiểm cả việc đổi giá, số lần kích hoạt, ưu tiên, phí và NAV.

[Tám đối chứng âm](../tests/q12116/test_expiry_readback_mutations.py)
chỉ sửa bản sao kết quả. Bỏ fill, đổi chủ, đẩy receipt sớm, ghi
ngược clock trailing, đổi funding, bỏ IOC thứ hai, nhân đôi phí và
đổi lượng TP còn lại đều phải hỏng ở chính phép so đã định. Giữ lượt
đầu có hai lỗi truyền ngược thời điểm và tuổi quote của bộ kiểm âm.

[Biên nhận](../.maturin/codex-expiry-ag285/review.json) SHA256
`7cceb20b11f9d37767aa60360d33803a11f4a4daed15a0621e47a25b16e57835`.
Mỗi wheel đạt 788/788 ID gồm 256 của AG, 328 mới của Codex và 204
hồi quy. Tám đối chứng âm đạt riêng trên mỗi vai trò. 899 tệp core
khớp source. 7.293/7.294 mục lịch sử khớp, giữ ngoại lệ LF của AG79.
[Cleanup](../.maturin/codex-expiry-ag285/cleanup.json) giữ 91 tệp,
trống tăng 95.932.416 byte và 1.941 inode. Ngân sách 512 MiB, dự
phòng 5 GiB và 100.000 inode. Không có lỗi runtime mới được tái hiện
trong gói này. Phí theo bậc trên hedge và parity venue vẫn chưa đóng.

### Codex · Hai lần thay ID trước khi khớp một phần

[Ma trận 128 ID](../tests/q12116/test_partial_stop_alias_chain.py).
Chạy V4/V5, Python/Rust, callback và tape lệnh, long và short.
Hai REPLACE hợp lệ nối root → middle → stop. Ở bar 2 lệnh đã kích
hoạt. Lệnh thay tiếp theo ở bar 3 hết hạn khi đến, không được chiếm
quyền của ba tên đã nhận. Sau khi khớp 3/5 lot, gửi AMEND 1 hoặc
CANCEL qua từng tên. Kiểm reject, lượng còn lại, số lần trigger,
thứ tự fill, phí, vị thế và NAV tại từng bar trên cả hai bản cài.

Nếu dùng tên đã bị từ chối, còn hai lot khớp ở lần quay lại.
Nếu dùng một trong ba tên hợp lệ, còn một hoặc không lot. Cả ba
nhánh đều có lãi 68 trước phí tại giá cuối, kể cả phần chưa thực hiện.
Vì thế so NAV trước phí riêng lẻ sẽ không phát hiện việc hủy nhầm.

[Biên nhận](../.maturin/codex-ag-history-280/aliases.json) SHA256
`240a3595ad028a2c2a4164f87c808f91d838c179f7a969a3de030ecb6dad7bab`.
Mỗi vai trò đạt 424/424 ID gồm 128 mới, 192 tranh quyền IOC/FOK,
8 checkpoint, 96 kiểm AMEND/CANCEL đã chạy tại d1db06c. Dùng cùng
pin a535935, ELF c5c9d637. Không tái hiện lỗi runtime trong phạm vi này.

### Kho kiểm AG79–285 và nghiệm thu AG281–285

[Tra commit](ag_cases/COMMITS_VI.md) và [từng tệp](ag_cases/files.tsv)
chốt khoảng 3a36f1c đến d1db06c, gồm 221 commit và 1.297 lượt thay
đổi tệp. Trong đó 84 commit chạm src hoặc rust, bao gồm cả test Rust.
Từ sau a535935 đến d1db06c có 20 commit kiểm thử và 11 commit tài liệu.
[Kết quả sửa theo giả thuyết](ag_cases/README.md#những-phát-hiện-đã-dẫn-đến-thay-đổi-mã)
phân biệt thay đổi engine với thay đổi bộ kiểm.

[Kho AG](ag_cases/README.md) lưu nguồn cho 207 vòng, các biến thể và
8 RETEST. Đặt ngoài roster mặc định vì có các oracle theo phiên bản cũ.
[Manifest](ag_cases/sources.json) ghim cả bản giao và bản tích hợp. Có
224 tệp trùng từng byte, 9 tệp chỉ chuẩn hóa docstring hoặc dòng cuối,
1 tệp tăng độ chặt phép kiểm. Giữ nguyên bản giao AG. Trong 247 manifest
cũ, 7.445/7.446 mục khớp. Ngoại lệ là LF cuối run_ag.py của AG79.
[Chạy lại](ag_cases/replay.py) xác minh nguồn, chỉ chạy ID đã chọn
hoặc liệt kê bằng `--collect`. Tổng 2.548 ID thu thập được. Chỉ 390 ID
AG276–285 được thực thi lại từ kho này trên mỗi bản cài trong lượt này.

| Vòng | ID mỗi wheel | Dữ kiện đối chiếu |
|---|---:|---|
| AG281 | 66 | Phí maker/taker khi qua bậc, phí bằng base, rollback FOK và IOC đến sau. |
| AG282 | 30 | Chuyển lưới giá, clock, phí và phân biệt lỗi tick với lỗi biên giá. |
| AG283 | 21 | Hai giá vốn, đổi thứ tự chủ, thay đổi một đơn vị funding và quyền thanh lý. |
| AG284 | 9 | Hai lần trả lãi theo hai FX. Hai khoản 2 với FX 1 rồi 2 trả tổng 6, NAV 612. |
| AG285 | 8 | Handoff hai lần, cumulative report, amend/cancel chờ và replay trùng ID. |

AG283 H1b lấy positions làm cả kết quả lẫn kỳ vọng lúc tiếp nhận.
Codex dùng tape để dựng bốn vị thế. Tài khoản 0 giữ +10 và −6.
Long của tài khoản 7 từ 4 xuống 3 khi khoản funding là 299,
giữ 4 ở 300. Short luôn −2. Đổi một lot trong bản sao phải báo sai
ngay ở positions. Giữ cả đối chứng đổi chủ và giá vốn. AG285 dùng
stream trực tiếp, đo thêm cuộc gọi native adapter khi không qua
QuantBTEndpoint. Kiểm dòng nhận thực và hoán đổi ID lệnh dù cash giữ
nguyên. Phạm vi recorded reports không chứng nhận tự khớp với sàn.

[Kiểm độc lập](../.maturin/codex-ag-history-280/review.json) SHA256
`f123a1b3cda4c57f4a3a512a5290864d136053b323d3105a828149e550694970`.
AG281–285 đạt 134/134 mỗi wheel, 57 mới và 77 hồi quy. Đối chiếu 152
mục trong 5 manifest, JUnit, nguồn import và một hàng workload cho từng
ID. So cùng kết quả quan sát hoặc lỗi guard và số cuộc gọi hai bản cài.
AG285 riêng có 31 lần khởi tạo stream, 11 append và 29 result mỗi vai trò.

[Kết quả gộp](ag_cases/verification.json) ghim runtime a535935, tools
43fbdf6 và cùng ELF. Có 930 ID mỗi vai trò gồm 390 AG, 328 mới Codex,
204 hồi quy và 8 đối chứng âm. Gộp 424 ID tại 24a3559, trừ 96 trùng
còn 1.258 ID mỗi vai trò. Không phát hiện thêm lỗi engine trong tập này.
[Cleanup dùng chung](../.maturin/codex-ag-history-280/cleanup.json) đã
xác minh hash trước và sau, tổng dung lượng kiểm kê 98.824.192 byte.
Không cộng hai lần số byte thu hồi đã ghi tại mục chuỗi ID.

### AG286–290 · Vòng đời lệnh và rủi ro chung

[Phiếu](QUANTBT_AG_ROLLING_R286_R295_VI.md) và [bộ kiểm](ag_cases/README.md).
Ghim a535935, tools 43fbdf6, hai core 1.4.0 offline và native 0.4.6,
ELF c5c9d637. Hai bản cài sạch được kiểm lại sau đợt trước.

| Vòng | ID mỗi vai trò | Phép phân biệt |
|---|---:|---|
| AG286 | 29 | Stop đã khớp 3/5. Hủy qua tên cũ trước bar quay lại giữ hai lot. Tại chính bar đó V4 hủy trước khớp, còn V5 nhận lệnh ở Close sau khớp. ID từng bị từ chối không được hủy. |
| AG287 | 37 | Print đến sau lúc giải phóng reserve, chia hai print quanh cutoff. So lượng từng lệnh, phí maker và ví. |
| AG288 | 17 | BAR1M mark 74, TP khớp 2. Dời fixing từ trước sang sau TP đổi bill −10 thành −8. Đổi riêng receipt không đổi bill. Sau IOC 4 tại 82, tiền là 134 hoặc 136. |
| AG289 | 37 | Sau hai gap, ID giao dịch có thể lặp ở epoch mới. Retry giống hệt trong cùng epoch không tiêu depth lần hai. Khác lượng bị chặn. |
| AG290 | 20 | Hai mark gần hòa, đảo thứ tự khai báo. H1 chỉ kiểm tổng tiền 67 sau IOC hai lot, cùng hướng vị thế ròng. |

Giữ các lượt lỗi của AG. AG286 sửa khoảng nến chồng, digest và phân
biệt Open với Close. Kiểm 110 mục trong năm manifest. Mỗi wheel đạt
140/140 ID có đủ một dòng workload mỗi ID và cùng kết quả quan sát
hoặc guard. Kiểm thêm 85 lần vào hàm restore ở AG286, tính cả ca âm.
Chỉnh diễn giải trong docstring AG286, 288 và 290 sau khi chạy bản AG,
kiểm hai cây cú pháp giống nhau sau khi bỏ docstring. Giữ SHA của cả
hai bản. Không sửa seal AG.

#### Kiểm bổ sung của Codex cho AG290

[Đổi chiều rủi ro sau IOC](../tests/q12116/test_pool_stress_side_switch.py)
kiểm 36 tổ hợp gồm hai feedback, hai thứ tự khai báo, ba mức thanh
khoản và ba mức stress tăng. Hai thành viên cùng pool, long 11 và
short 6. Với mark 65, FX 2 và stress giảm 40, mức lỗ theo số lot
trước IOC là 250. Lệnh IOC tối đa 6 lot tại giá 90 bị giới hạn bởi
lượng khớp thực. Ngắt ở C3 + 10 ns và kiểm khớp tại C3 + 1 phút,
receipt sau 20 ns. Đối chiếu chạy liên tục, warm và cold restore.

| Lot bán | Vị thế ròng | Tiền ví 0 | Tiền ví 1 | NAV | Lỗ stress lớn nhất |
|---:|---:|---:|---:|---:|---|
| 4 | +1 | 39 | 22 | 172 | 50 ở mark 40 |
| 5 | 0 | 29 | 22 | 222 | 0 dù vẫn còn long và short |
| 6 | −1 | 19 | 22 | 272 | 48, 50, 52 ở mark 89, 90, 91 |

Bốn fill cùng phí 2. Ví 1 chỉ trả phí mở một lot. Ví 0 thanh lý,
chịu khoản lỗ 10 mỗi lot và phí của IOC. Tính riêng từng NAV stress,
lỗ từng kịch bản, IM 12% và MM 10% trên lỗ lớn nhất. Mô hình chỉ sốc
mark, FX cố định. Không kết luận về stress FX động hoặc parity sàn.

[Biên nhận AG286–290 và đối chứng Codex](ag_cases/verification-286-290.json)
SHA256 `23c553d32f6dc0d295db60e26953f5dbbbd76ad11172f46db6bb5c42ce60fbae`.
Đạt 140 ID AG, 36 ID mới Codex và 25 hồi quy trên mỗi bản cài. Cộng
với e6fabf4 có 1.459 ID riêng biệt mỗi vai trò. Không phát hiện lỗi
mới trong runtime trên tập này. 7.555/7.556 mục lịch sử đã kiểm, ngoại
lệ LF của AG79 giữ nguyên. [Cleanup](../.maturin/codex-stress-ag290/cleanup.json)
giữ 49 tệp, trống tăng 95.932.416 byte và 1.941 inode.


### AG291–295 · Phí và quyền nhận báo cáo theo lệnh

[Phiếu chi tiết](QUANTBT_AG_ROLLING_R286_R295_VI.md). Pin a535935,
tools 43fbdf6 trên 4d060b0, hai core 1.4.0 được cài độc lập từ
wheel trực tiếp và wheel dựng từ sdist. Native 0.4.6, ELF c5c9d637.
Q121 giữ bút toán, OMA giữ profile, portfolio giữ quyền từng chủ,
RI đọc kết quả đã nhận. Ghi nhận 131 mục trong 5 manifest mới.
Trong 257 manifest đã kiểm, 7.686/7.687 mục khớp. Giữ ngoại lệ LF
của AG79 và các lượt lỗi trước khi sửa bộ kiểm.

| Vòng | ID mỗi wheel | Kết quả đối chiếu |
|---|---:|---|
| AG291 | 26 | Ba chủ, giá vốn vật lý 96. C đã bán tại t18 và chưa nhận báo cáo ở t20. Funding dựa trên lượng thực 5, 3, 0 tại t20. Dời riêng receipt không đổi tổng tiền. |
| AG292 | 43 | Turnover 101 từ mã thứ hai làm đổi bậc phí. Kiểm số dư base, nợ, tiền giữ, thứ tự print, phí và rebate. |
| AG293 | 23 | Lần ghi correction hợp lệ có thể đổi phí một đơn vị. Gửi lại cùng ID với nội dung khác bị từ chối, giữ nguyên ba correction đã ghi. Phí sai ở operation ngoài phải chặn cả nhóm. |
| AG294 | 31 | Correction đến trước báo cáo fill gốc. Kiểm số lượng client chưa biết, cancel, retry, NAV và các lần restore. |
| AG295 | 11 | Dời FX 603 từ t28 sang t30. Giao dịch chuyển đổi 51 ở t29 đã ghi giá thực hiện 1, nên giữ nguyên số tiền và PnL. Không suy ra rằng engine tự chọn giá FX mới nhất để khớp. |

AG có 110 ID mới và 24 hồi quy. Mỗi ID có một hàng workload và
quan sát kết quả hoặc guard. Đã kiểm nguồn import, SHA, JUnit, thứ
tự workload, call trace và quan sát trên cả hai wheel. AG295 dùng
stream trực tiếp, ghi nhận 21 lần append và 31 lần result mỗi vai trò.
Bản Git sửa docstring AG291, AG292 và AG295 cho đúng nội dung,
đếm 36 biến thể H1 ở AG292 và phân biệt giá FX với giá chuyển đổi
thực. Kiểm AST thực thi giống bản đã chạy. Giữ riêng SHA gốc của AG.

#### Codex kiểm phần chốt lời và funding

[36 ca mới](../tests/q12116/test_split_profit_owner_bill.py) và 48 ca
hồi quy mỗi vai trò. A mua 5 tại 92, B mua 3 tại 100. Giá vốn chung
95. A chốt 3 tại 110 thành một hoặc hai fill. B đóng 3 tại 85.
Lãi đã thực hiện 15 trước phí và funding. Hai lot còn lại có lãi
chưa thực hiện 10 ở mark 100. Tại t17, funding tính trên lượng A
sau phần khớp t16 và trước phần t17, dù receipt đầu tới t19.
Đối chiếu phí tối thiểu một hoặc ba đơn vị theo từng fill và từng
chủ. Kiểm hai chính sách OCO. Hai ca có restore sau từng callback.

#### Codex kiểm phí từng lệnh khi tổng phí không đổi

[48 ca mới](../tests/q12116/test_offsetting_quote_corrections.py)
gồm sáu thứ tự xử lý, hai lựa chọn lệnh có receipt trễ và bốn mức
dịch phí giữa lệnh 10 và 11. Giữ lệnh 12 ở đồng tiền khác làm
đối chứng. Đọc trước và sau correction tại t29, giữ lượng chưa biết
đến t32 cho lệnh đến muộn. Khôi phục ở t28, t29, t31. Kiểm bốn
lần đọc cùng clock và retry. Đảo riêng phí giữa hai lệnh giữ NAV
nhưng phải làm oracle thất bại ở lệnh 10. Chạy cùng 69 hồi quy.

#### Nghiệm thu local

[Biên nhận từng vai trò](ag_cases/verification-291-295.json) có SHA
333e758ada096659e434bdfff8a1e185f8e16f9da940e8e3be96d0bff98298be.
Mỗi wheel đạt 134 + 84 + 117 = 335/335. Gồm 194 ca mới và 141
hồi quy. Khử trùng theo module và ID có tham số với 1.459 ID đã
ghim tại 2474ac0 cho 1.794 ID. Không chạy lại toàn bộ 1.794 ID.
Không tái hiện sai lệch runtime trong gói này. Chưa suy rộng sang
công thức venue, paper/live hoặc dữ liệu chưa quan sát.

[Phiếu dọn](../.maturin/codex-bills-ag295/cleanup.json) giữ 57 tệp,
đã kiểm SHA và Git sau khi gỡ hai bản cài. Dung lượng trống tăng
95.698.944 byte và 1.941 inode trên ổ dùng chung. Ngân sách 384 MiB,
dự phòng 5 GiB và 100.000 inode. Một worker, chờ probe 288 giây ở
bộ kiểm phí. Cần cài mới để chạy lại.

### AG296–299 · Nhận từng vòng trước khi đóng gói

[Phiếu](QUANTBT_AG_ROLLING_R296_R305_VI.md) · [Biên nhận READY](ag_cases/ready-296-299.json).
Bốn vòng có 189 ID mỗi vai trò, trong đó AG ghi 175 mới và 14
hồi quy. Đã kiểm 118 mục manifest và tính lại từ workload của 168
tổ hợp chính. Mỗi tổ hợp trong tích các trục quan sát được chỉ có
một hàng. Giữ SHA của hai nguồn có đính chính mô tả, đã so AST.
Dùng [bộ đọc](ag_cases/check_ready.py) để kiểm khi có READY và
đọc lại sau DONE. Chưa dùng READY để thay kết quả thực thi độc lập.

| Vòng | Chính / tổng | Đối chiếu độc lập trên hàng AG đã xuất |
|---|---:|---|
| AG296 | 64/70 | Hai owner dùng cùng tên OCO. Kiểm mã từ chối 15 khi REPLACE thiếu một lot và lượng còn lại sau IOC. Cả hai lượt v1 đạt rồi được v2 thay thế. |
| AG297 | 64/70 | Dịch lệnh AMEND giữa bar 2 và 3. Kiểm số lần từ chối theo V4/V5 và khoảng cách trigger. Không có clock ACK độc lập. |
| AG298 | 24/29 | Dựng NAV bằng từng khoản chi thu của năm fill và năm phí. Không dùng công thức PnL gộp của AG. |
| AG299 | 16/20 | IOC yêu cầu sáu lot. Khi FOK thiếu phí, còn đủ năm lot. Khi FOK đủ phí, còn ba lot mức 101. Kiểm cờ từ chối và tổng năm lot. H2 có hai ID, H3 có hai ID. |

Cần chạy lại trên hai bản cài, kiểm trace từng ID, so các clock và
nhận cleanup của nhóm. AG300 giữ riêng các lần chưa đạt. Không sửa
giả định của engine theo một guard thuộc sai profile.

<a id="ag296-325-local"></a>

### Đối chiếu AG296–325 và bổ sung bốn phép thử tài khoản ngày 20-12-2026

Kết quả local thay cho PRELIMINARY của AG296–299.
[Biên nhận theo vòng](ag_cases/verification-296-325.json) ghim
runtime a535935, tree 27dcb993, tools 43fbdf6 và ELF c5c9d637.
Hai bản cài độc lập từ wheel trực tiếp và wheel dựng từ sdist đạt
1.180 ID mỗi bên trên fixture offline. Không cộng hai vai trò hay lượt
thu bổ sung vào số ca. Kiểm cả đường dẫn nạp, SHA nguồn và ELF.

| Vòng | ID mỗi bản cài | Phạm vi đã chạy |
|---|---:|---|
| 296–300 | 231 | OCO cùng tên, amend, trailing, FOK và reduce sau hai lần đảo chiều |
| 301–305 | 164 | Ví spot, funding, phí đảo chiều, options và trần quote ban đầu |
| 306–310 | 126 | Chase, amend FIFO, maker, BAR1M ±1 ns và quyền đóng theo ví |
| 311–315 | 152 | Tier, transfer, correction sau trailing, GTC và thời điểm ghi funding |
| 316–320 | 136 | Depth, gap, halt, TP kề nhau, stop đảo chiều và maintenance |
| 321–325 | 95 | Funding, stress, custody, thanh lý hedge và bàn giao expiry |

904 ID AG khớp 1:1 với workload và JUnit. Theo nhãn AG có 854 ENGINE,
6 ENGINE+CONTROLLER, 44 GUARD. 788 ID nhãn new và 116 regression không
đo số hành vi độc lập. Đã kiểm sáu seal nhóm và cleanup. AG310 dùng
schema cũ, xem [quy ước](ag_cases/README.md). Bộ quan sát ban đầu bỏ
sót 7 ID ở AG306–315 và 6 ID ở AG316–325. Đã chạy lại cả hai vai trò,
đối chiếu đúng ID, workload, trace gọi hàm và dữ kiện bổ sung. Giữ
nguyên log đầu. Mutation trên bảng dựng sẵn chỉ kiểm comparator.

Codex thêm 120 ca và chạy 156 hồi quy mỗi vai trò.

- [64 ca quote](../tests/q12116/test_quote_fok_committed_prefix.py).
  IOC đã lấy một lot. Trên ba mức 100, 101, 103, kiểm tiền gồm phí và
  depth trước FOK kế tiếp. Tổng khớp đúng bảy lot qua cold restore.
- [24 ca quyền đóng](../tests/q12116/test_sole_vs_shared_mandate.py).
  Sau cưỡng chế 4 trên 10 lot, một chủ còn được giảm tối đa 6. Với hai
  chủ, kiểm từ chối vượt quyền, phân bổ phần lẻ và đảo thứ tự khai báo.
- [24 ca mở lại](../tests/q12116/test_trailing_reopen_correction.py).
  Đóng 2 rồi 3 lot. Sửa bill cũ với receipt ở 19, 20 hoặc 24 quanh lần
  vào lại lúc 20. Kiểm cả đảo chiều, số lot kỳ cũ 5 hoặc 3, bill mới,
  vị thế và NAV. AG313 chỉ có receipt muộn sau khi đóng.
- [8 ca gửi lại](../tests/q12116/test_expiry_retry_after_restore.py).
  AG325 kiểm đọc lại và bàn giao. Codex gửi lại đúng append cuối trước
  và sau restore. Nhận cùng receipt, checkpoint giữ nguyên. Đổi as_of
  phải bị từ chối. Kiểm claim, số lần settlement, số dư và clock client.

Lượt own1 truyền sai lớp request. retry1 đòi từ chối cả retry hợp lệ.
Đối chiếu [hợp đồng Rust](../rust/crates/quantbt-engine/src/account/carry/stream.rs)
rồi sửa fixture và oracle. Giữ hai lần lỗi riêng với own2 và retry2.
Không tái hiện thêm lỗi runtime. AG305 chưa kiểm sửa trần sau fill,
AG309 old_exp dịch cả hai lưới, AG322 chỉ đảo thứ tự khai báo stress.
Không suy ra worst scenario đổi giữa hai lần khớp hoặc hủy GTC đồng
thời expiry. Không có kết luận parity sàn, paper/live hay kết quả CI.

[Cleanup](../.maturin/codex-depth-ag300/cleanup.json) giữ 197 tệp,
gồm log, nguồn ban đầu và biên nhận. Dọn hai bản cài tạm sau kiểm
hash và tệp đang mở. Dung lượng trống tăng 99.495.936 byte và 2.041
inode. Cần cài lại trước khi chạy lại.

<a id="path-levels-326"></a>

### Thứ tự mức giá và funding trên V4/V5 ngày 20-12-2026

**Phát hiện P1.** Trên bản a535935, cả hai backend lấy thời điểm
chạm theo tỷ phần của đoạn. Hai mức khác nhau có thể có cùng thương
binary64. Vòng lặp trước đây ghi đè mức đã chọn bằng mức duyệt sau,
và thương làm tròn thành 1 đưa lệnh nội đoạn sang xử lý cuối đoạn.

**Sửa.** Giữ riêng hai biên 0 và 1 cho giá đã đạt ở đầu và đúng
điểm cuối. Nếu nhiều mức cùng tỷ phần trên một mã, đi đến giá gần
nhất theo chiều đang đi rồi tính lại lệnh sống sau fill, phí và OCO.
Giữ ưu tiên cũ khi bằng giá, tại gap và tại kiểm tra maintenance.
Không đổi ABI, phiên bản hay cấu hình mặc định.

| Phép đối chứng | Trước | Sau |
|---|---|---|
| BUY LIMIT OCO 3 lot tại 10, 1 lot ngay trên 10, giá 100 xuống 10 rồi về 100 | 3 lot, NAV 1.270 | 1 lot, NAV 1.090 |
| OLHC 20/8/100/10, stop-limit BUY trigger 90, limit ngay trên 10 | CLOSE, funding 0, NAV 1.010 | PATH, funding 0,1, NAV 1.009,9 |
| Limit đúng 10 trong ca trên | CLOSE sau funding | Giữ nguyên |

Giá liền kề trong fixture là hai số binary64 liên tiếp, không giả
định đây là tick của một sàn. Bốn cặp Python/Rust × V4/V5 cho cùng
kết quả trên cả hai vai trò wheel cũ và mới khi chạy lại hai ví dụ.
[112 ca](../tests/q12116/test_distinct_price_crossings.py) gồm 32 lỗi
trên wheel gốc và 112 đạt mỗi wheel mới. Thêm [16 ca hai mã](../tests/q12116/test_symbol_local_crossing.py)
đảo thứ tự lệnh và mã. Bản đầu test V5 từng kỳ vọng hủy trước lệnh
đang chờ ở Close. Đã đối chiếu hai owner, sửa oracle và kiểm clock
bằng funding. Lượt đầu hai mã dùng nhầm tên cột vị thế. Giữ cả các
log chưa đạt. Xem [hướng dẫn sử dụng](../docs/ohlcv_execution.md#distinct-limit-prices-at-the-same-modeled-path-fraction).

**Giới hạn.** Chứng minh thứ tự trên từng mã của đường mô phỏng.
Không khẳng định thứ tự dưới độ phân giải của đồng hồ chung giữa
các mã, đường giá thật bên trong nến hay parity paper/live.

<a id="ag326-335"></a>

### AG326–335 trên ứng viên 6a938c6

[Biên nhận theo vòng](ag_cases/verification-326-335.json). AG chạy
đối chứng trên a535935. Codex kiểm lại trên hai bản cài mới. Mỗi
ID khớp JUnit và workload theo bản nguồn, số lượt sửa và SHA.
Kho có 284 module. Đọc số cuối ở `accepted_per_wheel`.

- 141 ca AG326–330 và 114 ca AG331–335 đều đạt. AG326 lần đầu đổi
  chân chứ chưa dịch bar. Sau review, 70 ca lần hai thay toàn bộ
  30 ca ban đầu, gồm 6 ID lặp. Phạm vi cuối gồm 295 ca AG. Đã kiểm
  `--attempt 2`, từ chối số lượt không hợp lệ và nguồn sai SHA.
- [64 ca CANCEL](../tests/q12116/test_owned_cancel_between_waves.py)
  giữ một bar không có thanh khoản giữa hai lần khớp theo
  mô hình bar. Hủy trực tiếp chân đang bảo vệ bị từ chối với mã 12,
  không chuyển lượng chờ sang chủ khác. Đảo thứ tự hai chủ, kiểm
  fill, phí, vị thế và NAV theo giá của từng đợt.
- [18 ca quy đổi](../tests/q12116/test_payable_conversion_authority.py)
  kiểm isolated và cross. Sau payable 5 từ 100, bán 95 tại tỷ giá
  1, 2 hoặc 3. Bán 96 hay 100 bị chặn dù tỷ giá tăng. Lỗi AG335
  ban đầu đã đổi lượng bán thay cho giá. AG331 trùng tên fixture
  request, AG332 cần phân biệt từ chối tại correction với giao dịch
  bổ sung đến muộn. Giữ các lượt lỗi riêng, kiểm lại cả ba lượt v2.
- AG328 cố định depth lúc 13, đổi payment 14/15 quanh execution 14.
  AG330 kiểm tuổi quote đúng hạn, dư 1 ns và guard quá hạn 1 ns.
  Không suy ra mọi tổ hợp timestamp. AG332 kiểm số dư và correction
  khi đảo receipt, không thay cho đối chiếu mọi snapshot phía client.

Tổng 3.526 ca mỗi vai trò gồm 295 AG, 210 Codex và 3.021 hồi quy.
Không cộng lại hai lần cài, lượt lỗi hay bản đã thay thế.

<a id="ag336-345"></a>
### V4 và V5 khi nhiều mã dùng chung vốn

- [Ca chạm](../tests/q12116/test_intermarket_price_priority.py)
  so chính xác tỷ lệ quãng đường trên từng đoạn đồng bộ. Trên fbc3ea5,
  64/192 ca hai mã sai qua tape và callback, cả hai backend. X mua
  600 ở mức ngay trên 10, Y mua 700 ở 10. Khi Y đứng đầu hàng,
  Y chiếm vốn dù X chạm trước. Tại Close 11, NAV xấp xỉ 1.700 thay
  vì 1.600. Ca thứ hai có tỷ lệ khác nhau nhưng giá nội suy làm
  limit ở 99,75 đủ điều kiện sớm. Đối chứng chạm đúng nửa đoạn giữ FIFO.
- Bản sửa đầu đạt 160 ca Python rồi rớt khi thêm mã thứ ba. Mốc của
  đoạn phải giữ nguyên qua lần khớp đầu, kể cả khi nội suy làm tròn
  giá. So lại trên 64 hoán vị ba mã, lệnh mua và bán. Q121 giữ
  matching và ledger, OMA kiểm vốn, RI đọc thứ tự fill. Xem
  [hướng dẫn](../docs/ohlcv_execution.md#orders-on-different-symbols-sharing-capital).
  Phân số trong báo cáo và clock thanh lý vẫn dùng binary64.
- [Ca bổ sung](../tests/q12116/test_isolated_trailing_and_depth.py)
  cố định lượng thoát khi đảo hai fill entry, cố định ví tại 115,
  116 hoặc 117 khi chuyển một lot giữa hai mức. Ở 116, hai fill
  IOC tốn 38 và 40 sau phần đã chi 38. Một fill hai lot ở mức
  sau tốn 79, thiếu một đơn vị. Đối chiếu restore, cash và MM.
- AG336–340 kiểm gap, alias OCO, BAR1M hồi giá, epoch của hai book
  và tuổi depth. AG341–345 kiểm trailing, vay spot, IOC nhiều bậc,
  phân chia thanh lý và revision quanh funding. Loại lượt fixture
  trùng ID, bỏ sót tiền nhận khi vay, giả định sai về thứ tự phân
  bổ và revision có hiệu lực sau khi đã khớp hết. Không tính các
  lỗi fixture vào lỗi engine. Xác minh hash và workload từng lượt.

<a id="ag346-reconciliation"></a>

### AG346–349 · Đối chiếu kinh tế trên kết quả đã lưu

Nguồn a535935, attempt-001. [Bộ đọc độc lập](ag_cases/reconcile_346_349.py)
kiểm hash, ID JUnit, hai vai trò, ma trận tham số và dữ kiện thực
`got` trong gói đã nhận. [Biên nhận](ag_cases/reconciliation-346-349.json)
giữ 120 ID, trong đó 96 ID mới loại ENGINE được kiểm số học qua
40 nhóm đối chiếu. 24 ID còn lại chỉ kiểm tính toàn vẹn gói.
Không nạp lại QuantBT trong phép kiểm này.

| Vòng | Dữ kiện kiểm độc lập trên 24 quan sát mỗi vòng | Đối chứng sai bị bắt |
|---|---|---|
| AG346 | Entry 5, TP 2, phần dư 3. So mức sửa với book và clock. | Cộng 1/256 vào phí |
| AG347 | Parent 11 hoặc 12, TP 4. TP cộng stop bằng lượng vào, NAV sau phí một đơn vị mỗi fill. | Bớt một lot stop |
| AG348 | Cực trị 114 đã đóng vị thế cũ tại 109 trước lúc mở lại. Mốc 110 mới đảo qua zero, có đối xứng short. | Đổi số dư trước lúc đảo |
| AG349 | Chia lượng thoát theo từng chủ. Stop của alpha đi trước TP của beta sau gap. | Gán nhầm chủ fill sau gap |

Dựng lại dòng tiền bằng phân số từ 72 chuỗi fill, phí bằng 1/256
giá trị tuyệt đối. AG346 và AG349 chỉ lưu độ lớn, dấu theo vai trò
vào và thoát của fixture. AG347 chỉ có tổng hợp, cùng một độ trễ cho
các report. Chưa kiểm được đảo thứ tự ACK độc lập. AG348 cần thêm
cực trị vẫn giữ vị thế qua reversal và biến thể không gap. Giữ riêng
lần 002 đang chuẩn bị. Không dùng kết quả này để cấp PASS cho ELF mới.

<a id="review-ag350"></a>

### AG350–355 · Rà nguồn trước khi tính độ phủ

[Ảnh kiểm 202 mục khai báo và hash](ag_cases/preflight-350-355.json)
giữ riêng từng thế hệ trên nhánh AG tại 04e38c7. Chỉ có JUnit của
hai lượt lỗi AG350 trong phép đối chiếu này. Mỗi lượt khớp danh sách
ID, thông báo lỗi và bản sao nguồn giữa direct và rebuilt. Lượt v1
có 14/30 lỗi vì constructor từ chối leaves dương khi đã terminal.
Lượt v2 có 4/30 lỗi, cả bốn ID nằm trong nhóm 14. Fixture vừa đổi
leaves vừa hạ cumulative từ 4 về 3. Engine từ chối theo
`PROTECTION_EFFECT_REGRESSION` trước bước kiểm terminal. Tổng là
14 ID lỗi fixture riêng biệt. Không cộng theo số lần chạy, không
quy cho runtime và chưa nhận v3.

| Vòng | Cần đối chứng ở lần nhận kế tiếp |
|---|---|
| AG350 | Giữ nguyên trạng thái và cumulative khi thay leaves. Dời receipt độc lập với cutoff. Ghi mã lỗi thực nhận. |
| AG351 | Cả 48 tổ hợp H1 dùng lại trục và builder của test_maintenance_and_gtc_edit. Cần mandate đầu không depth rồi IOC mới có quote riêng, so retry qua restore. |
| AG352 | Hai TP có hạn mức 10 lot mỗi chân. Hai lần cung cấp cộng lại tối đa 13 lot. Thêm 19/20/21 lot để qua biên TP2. Kiểm tiền bị giữ và phí từng fill. |
| AG353 | Với horizon 29 và 35 lần lượt có 4 và 5 lần restore. Kiểm riêng FX sau tất toán với giá quy đổi lúc trả từng bên. |
| AG354 | 24 ca H1 so economic_at với ID ENTITLEMENT bằng 800 trước khi chạy. So clock với ENTITLEMENT_AT và kiểm ID riêng. |
| AG355 | Tách chỉ số tài sản theo venue khỏi funding của gross margin. Gắn cả direct và cold cho IM, MM, cash và phần đã hủy theo đúng profile. |

Q121 giữ logic khớp, phí và ledger. OMA giữ quyền dùng depth và
hiệu lực hủy. RI kiểm receipt. Codex đã ghi yêu cầu vào CHANNEL của
worktree phối hợp, chưa có phản hồi mới.
Phải kiểm lại theo đúng mã bàn giao, giữ nguyên các lần thử lỗi.
Không dùng bản nháp để ký nghiệm thu hay cộng số ca mới.

<a id="effect-instant-347"></a>

### AG347/350 · Clock của lệnh và hiệu lực

- [Thứ tự thông báo](../tests/q12116/test_protection_receipt_permutations.py)
  kiểm hai profile, sáu hoán vị thời điểm nhận fill, xác nhận yêu cầu
  hủy và hiệu lực hủy. Báo cáo terminal đã chứa fill cũ. Khi một
  cumulative nhỏ hơn lượng khớp trước đó, chỉ được báo lỗi lúc đã biết
  cả hai. Đạt 48/48 lần gọi trực tiếp bằng Python với clock số nguyên.
- [Đảo chiều và trailing](../tests/q12116/test_trailing_reversal_boundary.py)
  kiểm mốc cũ 111 đến 114, hai phía, hai đường giá và gap. Đạt 32/32
  lần gọi trên reference. Rust và Numba chờ nghiệm thu installed.
- Cùng một thời điểm biểu diễn bằng Timestamp UTC hoặc ISO có offset
  qua được constructor nhưng làm lỗi tại phép so với int. Đã thấy
  12 TypeError ở hai profile cho cutoff 19, 20 và biên dịch yêu cầu
  sửa lệnh. Kiểm binding 1cadc35, runtime 6abcc89, giữ log ở
  .maturin/codex-effects-347. Cần chuẩn hóa ngay khi nhận giá trị
  và kiểm lại trên bản sửa độc lập với hash đang chờ của 6abcc89.

### Chuẩn hóa đầu vào trước khi so và cộng

[Ca kiểm mới](../tests/q12116/test_exact_venue_effect_inputs.py) ·
[Hợp đồng](../docs/conditional_execution.md#place-and-amend-venue-limits-with-declared-state).

Trước sửa, bốn ca Timestamp hoặc ISO có offset qua constructor nhưng
lỗi ở cutoff. Hai ca np.int64 tràn trước bộ kiểm khi cộng 2 lot vào
2^63−2. Hai ca np.uint64 trả scalar NumPy thay vì int chuẩn. Đây là
khác biệt kiểu trả về, chưa thấy sai giá trị ở hai ca unsigned.

VenueWorkingLimitV1 và VenueOrderEffectV1 lưu chính giá trị int đã
được kiểm. VenueAmendmentV1 lưu tổng lượng và giá đúng với payload
đã đối chiếu. Dùng chung timestamp_ns và checked_count. Không đổi
chính sách venue, giá khớp hay thứ tự sự kiện native.

15/15 ca mới sau sửa, 48/48 hoán vị receipt, 60/60 hồi quy trực
tiếp các hàm Python. Bản tin nhận tại t20 cho 0 lot khi đọc t19
và 3 lot khi đọc t20. Bản gửi lại cùng thời điểm nhưng khác múi giờ
chỉ tính một lần. Gói này cần hai bản cài mới của core vì đổi source.
Không kế thừa PASS của runtime trước. Chỉ tái dùng native nếu xác
minh lại hash đầu vào Rust, ABI, artifact và ELF.

<a id="codex352"></a>

### AG352 · Thời hạn báo giá khi chuyển quyền từ TP sang stop

[Ca độc lập](../tests/q12116/test_partial_bracket_depth_and_receipt.py)
và [biên nhận](ag_cases/codex-352.json). Trên hai bộ cài sẵn của
a535935, gọi trực tiếp từng hàm với dữ kiện tổng hợp. 72 ca đến
cuối và 31 ca cắt đầu vào trước các mốc quan trọng đạt trên mỗi vai
trò. Đối chiếu từng fill, phí một đơn vị mỗi fill, ID sở hữu phần
dư, toàn bộ hai số dư và NAV. Thời hạn quote bằng 0 ns.

Entry 40 tại 100. TP bán 3 tại 110, sau đó 7 và 9 tại 120.
Tại t15 stop có quyền bán 20 tại 90 trên báo giá 21 lot. Hủy ngay
cho phép bán nốt 1 lot ở 90, NAV 20.134. Hủy trễ 1 ns chuyển 1 lot
từ TP sang stop ở t16 khi giá cũ đã hết hạn. Lần khớp tiếp theo
tại t18 bán ở 140, NAV 20.184. Phí đều bằng 6. Đoạn t15–16 vẫn
giữ một lot nhưng ID lệnh đổi từ 102 sang 104. Hai hướng không
bán vượt 40 lot. Đây là kết quả theo cơ hội thanh khoản đã khai báo.

<a id="codex351"></a>

### AG351 · IOC không có báo giá rồi thử lại

[Ma trận 32 ca](../tests/q12116/test_retry_after_empty_maintenance.py)
và [sáu ca đã đối chiếu](ag_cases/codex-351-focused.json).
Đợt gọi trực tiếp cả ma trận bị dừng trước khi ghi kết quả.
Giữ nguyên log lần đó. Trên mỗi bộ cài a535935, lượt riêng đạt
6/6 ca qua gọi hàm trực tiếp, gồm amend muộn một ns cùng phút,
hai đối chứng thiếu quote hoặc đã hồi phục mark và restore sau
thực thi trước khi nhận báo cáo. Hai chế độ feedback đều kiểm
amend và restore. Hai đối chứng dùng sequential.

Lệnh đầu mua 10 tại 100, phí 2. IOC đầu thiếu quote trả dư 10,
không tạo fill hay phí. Chỉ IOC sau có quyền bán 2 tại 67.
Lỗ thực hiện 66 và tổng phí 4 đưa 300 về 230, giữ 8 lot.
Nếu thiếu quote tiếp hoặc mark đã hồi lên 95 thì giữ 10 và 298.
Khi đã thực thi nhưng chưa nhận receipt, caller còn thấy 10 và
298. Sau restore phải trùng từng fact, report và trạng thái caller.
Chưa nghiệm thu 26 tổ hợp còn lại hoặc ELF mới.

<a id="codex355"></a>

### AG355 · Giải phóng IM sau partial fill và funding

[Ca mới](../tests/q12116/test_cancel_funded_margin_boundary.py)
và [biên nhận](ag_cases/codex-355.json). Kiểm riêng mô hình gross.
Vốn đầu 310 long hoặc 290 short, 10 lot, lệnh tăng 4 khớp 2 tại
t10. Fixing t9 tính trên 10 lot, t11 tính trên 12. Payment t13
cho tiền 300, hoặc 298 long và 302 short. Client nhận ở t21.
Lệnh tăng 3 gửi t17 tới t19. Tại t19 chỉ có một quote 3 lot.

- Hủy gửi t16 hiệu lực t18. Cần 15 × 20 = 300. 298 bị từ chối,
  300 và 302 đủ cho lệnh mới.
- Hủy gửi t18 hiệu lực t20. Cần 17 × 20 = 340 ở t19. Lệnh mới
  bị chặn nhưng lệnh cũ còn quyền khớp 2. Không tái dùng quote.
  Phép kiểm đầu đã sai khi bỏ qua độ trễ hủy 2 ns. Giữ log lỗi,
  kiểm lại từng report và cộng 3 ns để đối chiếu thời điểm nhận.

8/8 ca mỗi bộ cài a535935 bằng gọi trực tiếp. Bốn ca có cash 300
còn kiểm cold restore từ t14. Chỉ dùng tỷ lệ khai báo IM 20%
và MM 5%. Không suy rộng kết quả sang tier venue.

<a id="codex354"></a>

### AG354 · Fixing của phút trước đến sát correction ở phút sau

[Ca kiểm](../tests/q12116/test_bar1m_delayed_fixing_correction.py)
và [biên nhận hai vai trò](ag_cases/codex-354.json).
Đặt R bằng C4 + 40 ns, lúc nhận correction. Giữ 10 lot mua tại
100 và thanh lý 4 tại 82. Ba posting funding lần lượt −2 trên 10,
−6 trên 6 và −2 điều chỉnh lại 10 lot gốc. Cash cuối bằng
200 − 4 × 18 − 2 − 6 − 2 = 118. Từng posting giữ ID riêng.

| Nhận fixing đầu | Cut trước lần nhận cuối 1 ns | Ảnh cuối |
|---|---|---|
| R − 1 | 6 lot, 126, thấy bill gốc | 6 lot, 118 tại R |
| R | 0 lot, 200, chưa thấy bill | 6 lot, 118 tại R |
| R + 1 | 0 lot, 200, chưa thấy bill | 6 lot, 118 tại R + 1 |

Hai feedback đạt đủ ba hàng. Hai hàng lệch 1 ns kiểm thêm
cold restore và đối chiếu toàn bộ ảnh client với warm.
Kết quả trên fixture tổng hợp, không chứng nhận thị trường thực.

<a id="codex353"></a>

### AG353 · Giá đổi tiền đã khớp và quan sát FX khi đáo hạn

[Ca kiểm](../tests/q12116/test_expiry_fx_conversion_vs_observation.py)
và [biên nhận](ag_cases/codex-353.json). Di chuyển từng biến riêng.
Mỗi tài khoản bắt đầu với 1.000 đơn vị báo cáo và 100 đơn vị
thanh toán trị giá 200. Sau đáo hạn, phía long đổi 100 + 20 − 8
đơn vị tại t23, phía short đổi 100 − 5 tại t27. Mỗi bên trả 1 phí
quy đổi. Kiểm cả sáu bút toán đổi tiền, tiền trong bốn ví và
thời điểm PnL hoàn tất t29, t33.

| Biến thay đổi | PnL alpha | PnL beta | Tổng |
|---|---:|---:|---:|
| Giá khớp 50 từ 3 lên 4, isolated | 247 | −106 | 141 |
| Giá khớp 51 từ 1 lên 4, cross | 135 | 179 | 314 |
| Quan sát 1004 hoặc 1006 đổi thành 4 | 135 | −106 | 29 |
| Thêm quan sát 1007 giá 9 tại t28, revision 5 | 135 | −106 | 29 |

Lần chẩn đoán kèm restore dừng trước khi ghi JSON. Giữ nguyên
lượt này, tách hai test reconnect ở t25 để kiểm bằng primus-build.
Năm ca chạy trực tiếp trên mỗi bản cài a535935 đạt. Không áp kết
quả này cho hợp đồng tự khớp hoặc cho giá trị các ví chưa đổi hết.

<a id="ag356-365"></a>

### AG356–365 · Đối chiếu mức khớp và quyền giảm

[Phiếu từng vòng](QUANTBT_AG_ROLLING_R356_R365_VI.md).
Q121 đối chiếu thanh khoản sau FOK, phí và lỗi ghi trùng.
OMA theo dõi quyền giảm giữa các chủ và điều kiện duy trì
mandate. RI kiểm mốc nhìn thấy từng vị thế và nghĩa vụ sau
khôi phục. Bản AG dùng a535935. Bản kiểm tích hợp phải đi qua
hai bộ cài có cùng ELF và có đối chiếu từng ID với hồ sơ AG.

<a id="installed-ag346-355"></a>

### AG346–355 · Quyền nhận fill khi hai lệnh cùng giá

[Biên nhận hai bản cài](ag_cases/verification-346-355.json) đối chiếu
bản AG a535935 với e2d27fc. Mỗi bản cài khớp 899 tệp nguồn, cùng
wheel và ELF với bản còn lại. Đối chiếu từng ID, tham số và kết quả
sau khi bỏ phần đường dẫn khác nhau của test.

| Nhóm | ID mỗi bản | Phạm vi |
|---|---:|---|
| AG346–355 | 418 | 336 ca engine mới, 24 ca adapter mới, 20 ca kiểm đầu vào và 38 hồi quy |
| Codex AG351–355 | 156 | 135 ca bracket và maintenance, 21 ca FX và funding, gồm 28 ca từng thiếu biên nhận |
| Adapter | 126 | Kiểu dữ liệu clock, lượng còn lại, thứ tự receipt và trạng thái cuối |

Tổng 700 ID riêng mỗi vai trò. Các ID có thể kiểm cùng một tình huống
kinh tế. [Bộ đọc độc lập](ag_cases/reconcile_346_355.py) kiểm lại
các điều kiện từ tham số và kết quả của 360 hàng mới có quan sát.
Mỗi lần thay một trường kết quả, cả 360 sai lệch đều bị phát hiện trên
mỗi bản cài. Đây là sửa dữ liệu đối chứng, không thay mã matcher.

Ở AG352, phép kiểm cũ chép lượng TP2 từ kỳ vọng sang kết quả. Nếu
hai TP có cùng giá, chỉ nhìn cash và phí sẽ bỏ sót đổi nhầm ID.
[Bản tích hợp](ag_cases/test_ag_r352_protection_cash_partition_three_exits_last_tp_boundary.py)
kiểm chuỗi ID và cộng lượng của 102. Chạy lại 54/54 trên mỗi bản cài.
Trong 44 ca có TP2, đổi 102 thành 101 trong khi giữ giá, lượng và
phí bị phát hiện đủ 44 lần. Các ca này nằm trong 418 ID đã ghi.

AG347 dùng độ trễ chung, không chứng minh đảo thứ tự ACK và fill
trong engine. Phép thử đảo thứ tự dùng adapter riêng. Không suy rộng
sang tự khớp trên sàn. Các lần thử trước vẫn giữ log và trạng thái gốc.

<a id="four-market-356"></a>

### Codex · Bốn mã tranh vốn qua ba thời điểm chạm

[Ca kiểm](../tests/q12116/test_four_market_priority.py) và
[biên nhận](ag_cases/verification-four-market.json). Vốn 1.000,
đòn bẩy 10, phí 1 điểm cơ bản. Mỗi mã xuất phát ở 100. Quãng
đường của X, Y, Z, W là 3, 1,5, 0,75 và 0,375. Dời limit của X và Y
một đơn vị biểu diễn về phía Open. Phép tính phân số trên đúng giá
đầu vào cho Y trước X, rồi W và Z cùng chạm tại 2/3. Thứ tự hai
lệnh cuối lấy theo tape. Mỗi lệnh cuối yêu cầu 30 lot.

| Lot mỗi mã Y và X | Số lệnh cuối khớp | Tổng lot khớp |
|---:|---:|---:|
| 12 | 2 | 84 |
| 30 | 1 theo FIFO | 90 |
| 40 | 0 | 80 |

Đảo long và short, thứ tự mã và tape, đường OHLC và OLHC, V4/V5,
callback và lệnh trực tiếp, Python và Rust. Kiểm ID, giá, lượng
có dấu, phí từng fill và NAV cuối theo số hữu tỷ. Mỗi bộ cài đạt
384/384, đã bao gồm ma trận đầu 128 ca. Hai đường giá ở đây có
cùng đoạn đơn điệu và một cực trị trùng Open. Không dùng phép thử
này để suy ra thứ tự giao dịch trên thị trường thật hoặc lý do chi
tiết của lệnh không khớp.

<a id="intermarket-exit"></a>

### Nghiệm thu lại thứ tự chạm V4/V5 và receipt

[Biên nhận từng artifact](ag_cases/verification-intermarket-336.json)
và [tình huống gốc](#ag336-345). Trên runtime fbc3ea5 có 96/256
ca sai gồm 32 va chạm do làm tròn, 32 do nội suy, 32 khi xác định
lại thứ tự sau lần khớp đầu. Bản 6abcc89 giữ điểm đầu của đoạn
đồng bộ và so thứ tự chạm trước khi cấp vốn. HEAD khi kiểm là
aae4210, cùng src và rust. Cả hai wheel khớp 899 tệp nguồn.

| Bộ kiểm | Direct | Từ sdist |
|---|---:|---:|
| Hai hoặc ba mã tranh vốn | 256 | 256 |
| Trailing và depth tách biến | 86 | 86 |
| AG336–345 | 299 | 299 |
| Hồi quy | 3.149 | 3.149 |
| Tổng ID không trùng trong bốn bộ | 3.790 | 3.790 |
| Bổ sung receipt, trailing và AG346–349 lịch sử | 264 | 264 |

Rust đạt 1.133 ca engine, 170 ca execution, 12 lượt kiểm riêng
và Clippy. Mỗi vai trò có 10 cảnh báo trong hồi quy. Giữ log lượt
hồi quy rebuilt bị ngắt với mã 143, không có JUnit. Chỉ tính lượt
chạy đủ sau đó. Bộ kiểm đường dẫn receipt ban đầu so đường dẫn
tuyệt đối với gốc tương đối. Đã phân giải gốc rồi xác minh lại đầy
đủ hash, origin, 264 ID và 120 hàng workload trên từng vai trò.

264 ca gồm 48 hoán vị receipt, 96 trailing và 120 ca AG346–349
lần đầu. Có 144 ID xuất hiện lại trong 700 ID trên e2d27fc.
Dùng [bản bàn giao đã cập nhật](#installed-ag346-355) cho AG347,
AG348. Không suy kết quả toàn bộ 3.790 ca cho wheel khác.
Hai ứng viên dùng cùng native ELF. Tệp runtime thay đổi giữa hai
ứng viên là [venue_order_effects.py](../src/quantbt/adapters/venue_order_effects.py).

<a id="ag366-375"></a>

### AG366–375 · Nối kiểm sau AG356–365

[Phiếu chi tiết](QUANTBT_AG_ROLLING_R366_R375_VI.md).
Q121 kiểm thứ tự chạm, độ sâu còn lại và phí. OMA giữ bracket,
trailing, reserve và margin. RI đối chiếu clock receipt và phần
đã biết khi khôi phục. MAC giữ sizing của portfolio. Phân biệt
lệnh chờ với lệnh đã có thể khớp lúc mở nến. Đối chiếu phần dư
qua từng fill. Phép thử đổi nhãn chủ nhưng giữ tiền và phí cần
thất bại ở trường chủ. Tách trường hợp cùng NAV nhưng phí khác.
Kiểm trực tiếp request trước khi đếm tổ hợp. Các test chưa có
biên nhận không được tính là đã nghiệm thu.

<a id="codex-357-365"></a>

### Codex · Khi NAV bằng nhau nhưng giao dịch hoặc margin khác nhau

Ba phép kiểm bổ sung cho [AG356–365](QUANTBT_AG_ROLLING_R356_R365_VI.md)
dùng fixture tổng hợp riêng. [Biên nhận chẩn đoán](ag_cases/codex-357-365-probes.json)
chỉ tính các hàm đã gọi. Không cộng số lần chạy warm, cold, các lần
đột biến hay hai vai trò cài.

| Phép kiểm | Oracle |
|---|---|
| [FOK, cập nhật depth và IOC](../tests/q12116/test_fok_after_depth_replenishment.py) | Tại 100, IOC đã lấy 2 trong 3 lot. Số hiển thị mới bằng 2, 3 hoặc 4 để lại 0, 1 hoặc 2 lot. FOK 3 lot còn được dùng 2 lot ở mức kế. Thiếu một lot thì giữ nguyên sổ cho IOC cuối. Kiểm snapshot, absolute, delta và hai chiều. |
| [AMEND đụng IOC](../tests/q12116/test_maker_amend_ioc_microstep.py) | Maker t3 khớp 2 lot ở 100. Edit gửi t4. Nếu có hiệu lực t6, edit đã được xếp trước arrival của IOC mới gửi t6 trong clock của fixture. Khi edit đến t7, IOC được 2 lot ở 104 trước. Phí maker 1, taker 3 mỗi fill. Tiền giữ trước cancel lần lượt 107 và 321, sau cancel bằng 0. |
| [Hai phía còn mở](../tests/q12116/test_zero_net_receipt_partition.py) | Long 10 tại 100, short 10 tại 110, hai phí mỗi lần 1. Tổng NAV 1.098 dù hedge hay đã đóng một chiều. Cash 998 và 1.098. Với mark 105, IM/MM bên hedge 105/21, bên đã đóng 0/0. Cắt đúng receipt cuối thì phần nối phải rỗng. |

Ở thử nghiệm FOK với phí 2, khi đổi lượng hiển thị từ 3 sang 4,
chi phí giá giảm 2 và thêm một phí 2. Cả hai kịch bản ra NAV
21.186. Kiểm chéo hai trace phải bắt sai ID, lượng hoặc mức giá.
Không suy rộng thứ tự trong fixture thành quy tắc ưu tiên của sàn.

#### Kết quả installed ngày 2026-12-21 · PASS_LOCAL_SCOPED

[Biên nhận hai vai trò](ag_cases/verification-codex-357-365.json)
trên e2d27fc với test 0ed3dba thay cho trạng thái chỉ kiểm chẩn đoán.
Cả wheel trực tiếp và wheel dựng từ sdist đạt 549 ca về depth và 146 ca
về lệnh, hedge và tiền. Mỗi vai trò có 695 ID riêng, cùng tập ID, cùng
hash wheel và ELF. Trong đó 165 ca mới gồm 110 FOK, 36 AMEND và 19 ca
phân chia receipt cùng đối chứng một chiều. 530 ca còn lại là hồi quy.
Q121 giữ quyền quyết định thứ tự xử lý. Không phát hiện sai lệch runtime
trong phạm vi này. Việc xác minh bài độc lập của AG trên a535935 vẫn
tách riêng, kể cả lỗi tách bộ ba ID bảo vệ trong AG356 direct-v1.

<a id="installed-ag356-360"></a>

### AG356–360 · Kiểm lại trên hai bản cài

[Biên nhận](ag_cases/verification-356-360.json) ghi 161 ID trên
a535935 được chạy lại trên e2d27fc, cùng hash wheel và ELF giữa hai vai trò.
So ID, tham số và kết quả trong từng hàng sau khi chuẩn hóa đường dẫn.
Giữ lần lỗi AG356 direct-v1 khi fixture chỉ đọc hai trong ba ID TP, SL,
OCO. Dùng direct-v2 và rebuilt-v1 đã sửa. AG357 dùng v2 ở cả hai vai trò.

| Vòng | ID | Có dữ liệu cho đối chiếu độc lập | Kiểm tra bổ sung |
|---|---:|---:|---|
| 356 | 38 | 32 | Vị thế về 0 theo từng chủ, phí và equity từ các fill. Đổi chủ lệnh cuối. |
| 357 | 23 | 18 | Độ sâu theo mức và tiền sau FOK, IOC. Đổi lượng còn lại một lot. |
| 358 | 28 | 20 | Lịch TWAP theo ACK, chu kỳ và hạn chót. Dời một lần đặt lệnh. |
| 359 | 40 | 36 | Tính phí theo thời điểm hiệu lực. Tăng phí, giảm cash và NAV cùng lượng. |
| 360 | 32 | 26 | Đối chiếu maker, taker và receipt hoặc phân bổ của từng chủ. Đổi receipt hoặc chủ. |

[Bộ kiểm](ag_cases/reconcile_356_360.py) phát hiện đủ 132 thay đổi trên
mỗi bản cài. Còn 29 ID được kiểm theo assertion và biên nhận gốc.
Không suy rộng sang kết hợp gross với phí khác nhau khi vai trò lệnh
chưa xác định. AG360 giữ phép thử từ chối trường hợp này.

<a id="ag361-monitor"></a>

#### Theo dõi AG361–375 tại workspace

[watch_handoffs.py](ag_cases/watch_handoffs.py) đọc kết quả tại
ag-audit-79-85. Chạy với Python 3.12 và `-IB` để xem một lần.
Thêm `--watch` để cập nhật tệp CODEX_STATUS_AG361_375.json trong
ag-coordination-79-85 mỗi phút. Một khóa chặn hai lượt theo dõi.
Tự kết thúc khi đủ 15 bộ hồ sơ sơ bộ hoặc sau sáu giờ.
Nếu trạng thái RUNNING nhưng UTC cũ hơn ba phút, kiểm phiên trước
khi dùng. Không lấy PID trong sandbox để tác động đến tiến trình.

Chỉ đọc lần nộp mới nhất của từng vòng. UNSEALED chưa có manifest,
REVIEW cần kiểm lỗi và PRELIMINARY đã qua check_ready trên hai vai trò.
Trạng thái này không thay thế so khớp trên ứng viên Codex, kiểm tính
mới hoặc nghiệm thu. CHANNEL vẫn là sổ giao việc. Bộ theo dõi không
khởi động lại AG hay điều khiển tiến trình khác.

Mức còn lại dưới 27 GiB là ước lượng tại lúc đọc, tính bằng ngân
sách trừ RAM đã dùng theo MemAvailable và phần có thể tăng đến
memory.max của từng lane đang hoạt động. Khi không đọc được hạn mức,
để trống ước lượng. Chỉ primus-build quyết định cấp slot. Không
thay cấu hình máy, ưu tiên, hạn mức hoặc hàng đợi đang có.

<a id="ag376-385"></a>

### AG376–385 · Quyền khớp sau khi điều kiện thay đổi

[Phiếu chi tiết](QUANTBT_AG_ROLLING_R376_R385_VI.md) chia hai gói.
Q121 giữ thứ tự khớp, depth, phí và posting. OMA giữ lệnh liên kết,
trailing, quyền giảm và thanh lý. RI đọc theo clock nhận. Phân biệt
giá đã chạm với thanh khoản đủ khớp và thời điểm được dùng lại tiền.
So trace theo từng ID, giá và lot. Chênh lệch đầu tiên phải có đối chứng
chỉ thay một điều kiện. Không suy ra parity sàn từ mô phỏng đường nến.

<a id="funding-362-clock"></a>

### AG362 và AG369 · Đối chiếu trước khi chạy đủ hai vai trò

[Bộ đọc AG362](ag_cases/reconcile_362.py) dựng lại vị thế, phí và cash
bằng Fraction từ các fill trên [hồ sơ gốc](ag_cases/reconciliation-362.json).
Hai vai trò a535935 có cùng 54 ID, 53 bộ tham số sau khi điền mặc định.
48 hàng có quan sát đầy đủ tạo 24 cặp ngược dấu rate kỳ hai. Giữ nguyên
giá và lượng thoát khi đảo dấu. Chênh equity phải bằng hai lần bill có dấu,
kể cả khi bill bằng 0 sau khi đóng hết. Thử thay bill thêm 1 và trừ 1 từ
equity, cả 48 hàng đều bị bắt theo funding. Chỉ 24 bộ tham số kỳ hai
đổi dấu là mới so với test_funding_without_depth.py. Đối chứng H3 của AG
cần kiểm đúng hai fill SL, 3 và 7 lot, đúng giá và vị thế cuối bằng 0.

[Thử hai mức trong một ns](../tests/q12116/test_bar1m_fractional_cancel_competition.py)
dùng dải giá tổng hợp rộng 60 tỷ tick cho đoạn 20 giây để phân biệt thứ
tự tick và thứ tự lệnh. Dải cũ từ chối đúng BAR1M_PATH_PRICE_BAND. Với
dải mới, hai lệnh bán cách điểm đầu 31 và 32 tick chạm sau 10⅓ và 10⅔ ns.
Chỉ có một lot. Hủy lệnh gần tại 10 ns để lại lệnh xa. Tại 11 ns, lệnh
gần đã ăn lot đó. Đối chứng 30 tick chạm chính xác tại 10 ns phải được
xử lý trước hủy. Tách giá chạm, seal, report và số dư đã biết. Hai callback
cùng thời điểm có thể nhận hai report kế tiếp. Bốn lần chẩn đoán direct
đã kiểm hai đường và hai mốc hủy với lệnh xa đặt trước. Đây là phép thử
biên số học theo đường giá giả định, không dùng làm cấu hình venue.

#### AG366 và AG371–374 · Phân loại đầu vào trước khi chạy

[Đối chiếu tham số trên bản nháp](ag_cases/preflight-366-374.json)
ghi SHA-256 của từng tệp và module đối chứng ở 04e38c7. 94 tổ hợp
đã có đầu vào tương ứng gồm 16 ca Open không đổi, 24 ca reset, 24 ca
reduce-only, 18 ca bậc phí và 12 ca print sau reset. Đây là đối chiếu
tĩnh, không phải 94 lỗi hoặc 94 lần chạy. Đối chiếu lại request và ID
khi nhận bản có hash khác. Giữ các phép kiểm mới trên đầu vào cũ dưới
nhãn hồi quy nếu chỉ bổ sung quan sát.

Đã giao AG ghép đổi bậc giữa hai fill với kiểm tiền của GTC kế tiếp,
đặt shrink và print trễ trong một lượt, và kiểm điều kiện stop đã vượt
ngưỡng ngay khi lệnh con có hiệu lực. Chỉ sửa bản chưa xếp hàng.

<a id="ag386-395"></a>

### AG386–395 · Đối chiếu tiền, quyền và thời điểm nhìn thấy

[Phiếu chi tiết](QUANTBT_AG_ROLLING_R386_R395_VI.md) nối AG385.
Đối chiếu từng chủ khi receipt lệch nhau dù tài khoản đã tất toán.
Phân biệt sửa số lot với đảo phí, tiền khả dụng với tài sản đã giữ.
Mỗi ca có đối chứng âm và kiểm số dòng trước khi so nội dung. Tránh
đếm hai lần ca chỉ đổi trình tự đọc. Chưa có kết luận runtime từ phiếu.

<a id="cent-361"></a>

### AG361 · Kiểm riêng một cent quanh maintenance sau hai fill

[Ca Codex](../tests/q12116/test_split_reduction_maintenance_cent.py)
và [biên nhận chẩn đoán](ag_cases/diagnostic-361-maintenance.json).
Giữ mark 60, hai lệnh cùng tranh ba lot ở t24. GTC đã giảm một lot
tại t23 nhưng tới t27 mới nhận report. Giá khớp hai phần là 61 rồi 63
cho Long và 59 rồi 57 cho Short. So với mark, hai lần cải thiện tạo
4 đơn vị, trừ hai phí riêng còn 2. Sau hai fill, MM bằng 12.

| NAV trước IOC | Quyền cưỡng chế ở t24 | NAV cuối | MM cuối |
|---|---|---|---|
| 11,99 | IOC giảm 2 lot, trừ thêm một phí | 16,99 | 10,80 |
| 12,00 | Thu hồi mandate | 12,00 | 12,00 |
| 12,01 | Thu hồi mandate | 12,01 | 12,00 |

Đây là đánh giá lại quyền thanh lý của pool đã có vị thế. Không dùng
quy tắc bằng ngưỡng này cho admission lệnh tăng rủi ro. Report fill
không có account. Trong fixture này, ghép duy nhất với PositionFillBySide
qua correlation_id, economic_at, lot có dấu và giá. Dùng operation_id
để kiểm posting và tài khoản. Nếu khóa không duy nhất, dừng đối chiếu.

Mỗi vai trò e2d27fc đã kiểm 12 đầu vào qua hàm chẩn đoán, trong đó
Short, chủ mandate 7, NAV đúng MM có cold restore sau t23. Đối soát
bắt 60 biến đổi trong kết quả từng vai trò, gồm đổi chủ, dịch receipt,
đổi giá, ghi đúp và chuyển một cent giữa hai ví mà tổng không đổi.
Đây là cùng 12 đầu vào trên hai bản. Giữ log lỗi đọc account và lần
dừng do trần CPU riêng, không cộng vào kết quả. Chờ JUnit cho toàn bộ
12 ca có restore. Không thay thế hồ sơ AG361.

<a id="ag396-405"></a>

### AG396–405 · Kiểm lần cuối theo nhóm rủi ro

[Phiếu vận hành](QUANTBT_AG_ROLLING_R396_R405_VI.md). AG396–400
kiểm thứ tự tranh quyền khớp, trailing, gap, FOK và chase. AG401–405
kiểm đánh giá lại margin, hedge, funding, các ví settlement và khác biệt
giữa tick với BAR1M. Chốt từng phần theo ba loại bằng chứng độc lập.

1. Kiểm phạm vi thực gọi, input khác nhau và oracle đúng clock. Dùng
   mã lệnh cùng posting có thể truy ngược. Một test guard đạt không
   chứng minh đường khớp đã chạy.
2. Phân loại chênh lệch do code, fixture, giới hạn mô hình hoặc thiếu
   bằng chứng. Giữ tối thiểu một ca trước sửa và một đối chứng âm.
   Sửa lỗi runtime trong phạm vi rồi kiểm lại các route bị ảnh hưởng.
3. Trên ứng viên được ghim, đối chiếu hai bản cài, ELF, ID và kinh tế.
   Ghi điều kiện kế thừa cho bằng chứng cũ, kiểm lại phần mất hiệu lực.
   Không còn lỗi thực thi hoặc sai tiền tái hiện được mà chưa xử lý
   trong phạm vi công bố. Lưu JUnit, hash và cleanup.

AG405 là điểm rà soát. Nếu còn khoảng trống, kiểm lại theo ID gốc
và giao thêm ca mới khi phát hiện tổ hợp chưa được kiểm. Phạm vi
[BB đủ kỳ và đối chiếu TS](QUANTBT_CAUSAL_PORTFOLIO_EXECUTION_CONFORMANCE_V1_VI.md)
giữ theo từng tuyên bố. Chứng nhận kỹ thuật mô phỏng không xác nhận
hai engine tự khớp tương đương hoặc thuật toán riêng của venue.

<a id="installed-362-369"></a>

### AG362 và đối chứng BAR1M cho AG369 · PASS local có phạm vi

[Biên nhận](ag_cases/verification-codex-362-369.json) trên e2d27fc,
nguồn test ce15470. Hai vai trò installed có cùng hash wheel và ELF,
cùng danh sách ID và nội dung workload. Mỗi vai trò đạt 258/258 gồm
54 ID AG362 với H3 siết điều kiện khớp đủ hai fill, 32 ca Codex kiểm
hai điểm chạm trong cùng nanosecond và 172 ca hồi quy về funding,
thứ tự điểm chạm và vòng đời BAR1M. Đã chạy lại bộ đối soát trên
48 hàng, gồm 24 cặp đảo dấu rate và 48 đột biến bị phát hiện mỗi bản.
Chỉ 24 đầu vào AG362 mới so với ma trận funding gốc. Không cộng lại
54 ID khi nhận cả gói AG361–365. AG369 vẫn có bài độc lập phải nhận.

<a id="ag406-410"></a>

### AG406–410 · Đối chứng bổ sung từ AG361–365 và AG369

[Phiếu công việc](QUANTBT_AG_ROLLING_R406_R410_VI.md) làm rõ năm
điều kiện còn thiếu. AG361 v2 có 24 lỗi truy cập trường account trên
report. Dùng operation và posting để xác nhận chủ. AG364 v2 có 17 ca
dừng ở kiểm tra interval của bundle. Phải tách thời hạn thực của điểm
giá khỏi policy tuổi mark. Đây là số ID lỗi của bài kiểm trên mỗi bản
cài. Không kết luận về runtime phía sau khi chưa qua lớp đầu vào.

AG363 v2 đã qua kiểm sơ bộ 16 ID, manifest 8a252fdc3bf0fd1d,
14 ID được AG đánh dấu mới và 2 hồi quy. NativeFinancialStreamSessionV2
là route trực tiếp. Chưa ghi nhận coverage cho endpoint có counter trống.
Kiểm tiếp khoản thanh toán của chủ còn lại, các vị thế khác nhau có
cùng NET và cạnh tranh sau amend ở mốc chạm phân số. Tách kiểm thử
đã có khỏi phần bổ sung và chỉ kết luận sau khi đối chiếu hai bản cài.

#### Tích hợp cuốn chiếu AG362

Đưa [test đã kiểm](ag_cases/test_ag_r362_funding_without_depth_second_rate_sign_flip.py)
vào [chỉ mục](ag_cases/sources.json) khi đủ bằng chứng. Giữ cả hash AG
và hash của bản Codex đã siết H3. Xác minh lại manifest, XML và nội dung
workload hai vai trò trên biên nhận 61aa1b5. Kết quả vẫn tính 54 ID.
Không đợi AG361 hoặc AG363–365 để ghi nhận riêng AG362.

<a id="ag361-365-baseline"></a>

### AG361–365 · Đối soát từng vòng trên nền AG

[Bộ kiểm độc lập](ag_cases/reconcile_361_365.py) và
[biên nhận](ag_cases/reconciliation-361-365.json) của a535935.
Cả hai bản cài đều có 142 ID. Đã kiểm hash nguồn và manifest, ánh xạ
JUnit với workload, trace và biên nhận cleanup của gói. Từng bản cho
112 hàng đủ trường quan sát. Bộ kiểm bỏ qua trường exp của AG, kiểm
đủ tổ hợp và phát hiện 112 thay đổi cố ý trên bản sao trong bộ nhớ.
30 ID còn lại dùng assertion và hồ sơ gốc. Không cộng ID trùng với
hồi quy vào số đầu vào mới.

| Vòng | ID | Đối soát kinh tế | Phép thử âm |
|---|---:|---:|---|
| AG361 v3 | 30 | 24 | Chuyển một cent giữa hai chủ, giữ tổng tiền. |
| AG362 v1 | 54 | 48 | Thay bill và bù lại trong equity. Đã tích hợp riêng ở b7fbf65. |
| AG363 v2 | 16 | 12 | Chuyển phí FX sang sai chủ. Dùng session trực tiếp, không suy ra số lượt gọi endpoint. |
| AG364 v5 | 26 | 16 | Đổi MM và phần đệm ngược chiều, giữ NAV. |
| AG365 v2 | 16 | 12 | Giảm cả hai phía cùng một lot, giữ NET. |

AG364 kiểm mark mở đầu tại Open 120 giây. Với offset 24 giây,
tuổi cho phép bằng 120 và 121 giây chạy được. Thiếu 1 ns ở ngưỡng
120 giây bị từ chối ở runtime. Thiếu 1 ns ở ngưỡng 58 giây bị chặn
ở prepare. Không ngoại suy cho toàn khoảng. Hiệu lực của dòng nguồn
là điều kiện riêng ở AG406. Giữ lỗi fixture và log trước khi đổi oracle.

Tái sử dụng AG362 trên e2d27fc theo đúng hash. Còn 88 ID phải kiểm
trên hai bản cài của ứng viên. Ghi riêng kết quả mỗi vòng khi có đủ
hai XML, workload, hash và cleanup.

<a id="ag368-partial"></a>
### AG368 · Thu hồi sau trailing stop, lần 1

Theo [nhiệm vụ AG368](QUANTBT_AG_ROLLING_R366_R375_VI.md),
[biên nhận](ag_cases/preflight-368.json) giữ 22 ID mỗi bản cài a535935.
Với 16 ID có quan sát, mỗi phía mở 5 lot ở t4, thoát q ∈ {1, 3}
ở t14 rồi hết ở t20. Vị thế chịu funding ở t15 còn 5 − q.
Từ giá khớp và side s, NAV nguyên kỳ vọng bằng
20.000 + 9q + 17(5 − q) − s(5 − q). Bốn nhóm (s, q) đều khớp
khi thay điểm khôi phục và độ lớn nhịp hồi. Sáu ID khác chỉ giữ
kết quả gốc.

PARTIAL. Cả t16 và t18 đều sau trigger t13, số nguyên không chứng minh
NAV gốc và phí. AG giữ v1, làm đối chứng dịch cùng một giá thuận lợi
qua trigger, thêm thanh khoản sau quan sát cuối, kiểm thời điểm phát lệnh,
phí và NAV chưa ép kiểu. Q121 kiểm fill, OMA kiểm trigger và RI kiểm
cutoff trước khi chạy lại trên ứng viên.

<a id="ag376-monitor"></a>
### AG376–410 · Kiểm từng lần nộp

[Bộ đọc](ag_cases/watch_next_handoffs.py) dùng lại kiểm tra hai bản
cài của [AG361–375](#ag361-monitor). Với Python 3.12 -IB và
`--watch`, mỗi phút cập nhật CODEX_STATUS_AG376_410.json tại
ag-coordination-79-85. Khóa riêng, thay tệp nguyên tử và giữ lịch sử
những thay đổi quan sát được qua các lần đọc. Dừng sau sáu giờ hoặc
khi cả 35 vòng có hồ sơ sơ bộ. Mốc bắt đầu 07:32 UTC ngày 21/12.
PRELIMINARY chỉ xác nhận hồ sơ. Không chạy mã do AG gửi.
Codex kiểm tính mới, oracle, ứng viên, cleanup và commit riêng từng vòng.

Rà bản nháp trước khi chạy theo [phiếu AG376–385](QUANTBT_AG_ROLLING_R376_R385_VI.md).
AG382 H1 tại hash 2e9659a1ccf4 có 24/24 bộ tham số nằm trong 36 bộ
của test_taker_cannot_use_a_future_maker_rebate. Năm câu lệnh tạo
request và chạy replay trùng cây cú pháp. Ghi hồi quy, yêu cầu giữ
IOC cố định và dời posting. AG379 giữ nguyên tick +2 để cô lập ảnh
hưởng của cực trị. AG384 lấy eligible_lots từ entitlement thực, kiểm
hai revision cùng fixing với amend xen giữa. Đã chuyển AG, chờ bản mới.

Kiểm cục bộ tại .maturin/ag-monitor-376-410. Ba hồ sơ đã niêm phong,
đọc lại, tranh khóa, đổi lần nộp, lỗi hồ sơ, timeout và hai trạng thái
kết thúc đều đạt. Lưu check.log, overlap.json, verified.sha256 và
cleanup.json. Không có scratch phải xóa. Tệp của hai luồng theo dõi tách biệt.

<a id="ag-capacity-27"></a>
### AG366–410 · Dự toán RAM cho lượt mới, 21/12/2026

[Ước lượng tại máy](ag_cases/primus_capacity.py) đọc cgroup và
MemAvailable, chạy bằng Python -IB. Chỉ tính phần RAM trong điều kiện
nhận lượt của helper fc33cc97. Không cấp slot. Kết quả null cho slot
đang bận. Phiên bản đã cài vẫn giữ trần main 8, check 6 và probe
1 GiB. Khi main đang chạy, check cần 8 GiB dự phòng cộng 6 GiB và
phần chưa dùng đến trần của các slot đang chạy. Với main dùng 1,88 GiB
và probe trống lúc 07:39:58 UTC, check cần 20,12 GiB, có 10,63 GiB.

Đề xuất cho **lượt mới** trên máy 31,34 GiB, không swap.

- Mức 27 GiB tính cho cả máy kể cả tải ngoài build, dự phòng 4,34 GiB.
  Mức 28 GiB cho job nhỏ dự phòng 3,34 GiB, cần duyệt riêng trước cài.
  Tính tổng đã dùng theo MemTotal trừ MemAvailable rồi cộng phần còn
  có thể tăng tới hard limit của từng job và trần của lượt mới.
  Khi ước lượng chỉ khấu trừ RAM anonymous đang dùng trong slot,
  tránh tính trùng cache tệp có thể thu hồi. Đây là phép dự toán lúc
  nhận việc. Tải ngoài có thể tiếp tục tăng.
- Giữ probe cho AG. Lượt Codex nhẹ có thể dùng probe khi trống.
  Để chạy song song, đề xuất profile check nhỏ có MemoryMax 1 GiB
  trên scope mới, 1 CPU và một worker. Check thường giữ 6 GiB.
  Bản triển khai phải đọc lại trần hiệu lực nhỏ nhất của scope và
  slice trước khi tính lượt sau, kiểm cgroup, PSI, OOM, swap, quyền
  sở hữu và khóa cấp phát như hiện tại. Không gán mức 1 GiB chỉ bằng
  khai báo của tác vụ. Mô hình bên trên tính slot cũ theo trần hiện hành.
- Lúc 07:40:08 UTC, có 11,56 GiB, check cần 20,54 GiB. Mức 27 còn
  0,14 GiB, mức 28 còn 1,14 GiB trước job mới. Ba mẫu khác ở mức 28
  chỉ còn 0,42–0,86 GiB. Ngay cả mức 28 cũng không đủ cho check 6 GiB.
- Nếu triển khai, quản trị host kiểm hash và giữ bản hoàn tác, chỉ
  thay helper khi không còn người dùng phiên bản cũ hoặc tách phiên
  bản cho lượt mới dưới cùng khóa. Kiểm nhận đúng ngưỡng và từ chối
  thiếu một byte, giới hạn thực trong scope, hai lượt cạnh tranh,
  khả năng chạy lại và hoàn tác khi rảnh. Giữ nguyên lượt đang đợi.
  Không tự đổi profile khi đang chạy.

Kiểm trong .maturin/primus-capacity-27 với 36 quyết định tại ngưỡng
so trực tiếp hàm capacity đã cài trên dữ liệu giả, 6 biên của hai mức
dự kiến và 2 đầu vào sai. Không cấp tải thật trong phép thử này.
Giữ snapshot, script, log, RSS, hash và cleanup. Không sửa host.

<a id="ag366-370-preflight"></a>
### AG366–370 · Đã đối chiếu hai vai trò trên a535935

[Biên nhận](ag_cases/preflight-366-370.json) gồm 52, 70, 22, 38
và 22 ID mỗi vai trò. Tám lượt v2 cho bốn vòng ngoài AG368 có
peak_rss_kib từ 206.980 tới 222.588. Đây là RSS của tiến trình,
không giới hạn được RAM cả cgroup. Đối chiếu manifest, JUnit, đầu
vào, workload và cleanup. AG368 dùng lại v1 đã ghim theo hash ở
[đợt trước](#ag368-partial). Giữ cả hai nguồn AG368 khi có retest,
bộ đọc chỉ cho phép một tệp theo glob nên phải đối chiếu riêng.
AG369 chưa chứng minh hai phân số khác nhau cùng ns trên lưới nhỏ,
AG367 giữ phạm vi fill-OCO. 204 ID không chứng minh 204 trường hợp
mới hay kết quả trên e2d27fc. Giữ nguyên lượt kiểm đã xếp hàng.

<a id="ag411-415"></a>
### AG411–415 · Đối chứng trước hội tụ

[Phiếu](QUANTBT_AG_ROLLING_R411_R415_VI.md) nêu năm câu hỏi còn
sau khi đọc hồ sơ AG366–372. Q121 giữ độ sâu, phí và vị thế. OMA
giữ bracket, OCO và kích hoạt. RI kiểm receipt. AG kiểm trên a535935,
Codex nhận từng vòng, đối chiếu, sửa lỗi đã tái hiện và kiểm lại trên
ứng viên. Ghi riêng guard, ca trùng và kết quả chưa đủ quan sát.

<a id="ag366-375-reconcile"></a>
### AG366–375 · Đối soát trên a535935

[Bộ kiểm](ag_cases/reconcile_366_375.py) đọc các hàng quan sát, không
dùng kết quả kỳ vọng do AG khai. [Biên nhận](ag_cases/reconciliation-366-375.json)
ghim hash theo vai trò. Đã kiểm hồ sơ 333 ID mỗi bản cài, gồm 22 AG368
v1 đã nhận và 22 AG375 chỉ chạy controller. Trong 311 ID ngoài AG368,
232 có trường quan sát được kiểm lại và 79 chỉ giữ assertion gốc.
Bắt 232/232 đột biến trên mỗi vai trò, không cộng vào số ID.

| Phạm vi | Số hàng mỗi vai trò | Biến đổi bị bắt |
|---|---:|---|
| AG366, AG367 | 32 + 64 | Đảo lệnh OCO bị hủy, giữ SL đã hết quyền. |
| AG369, AG370 | 24 + 16 | Lộ cash trước receipt, sai lineage short. AG370 chỉ có tổng lot mỗi ID và số dòng phí. |
| AG371, AG372 | 16 + 24 | Đổi thời điểm hủy, chuyển fill cuối sang reduce-only. |
| AG373, AG374 | 24 + 16 | Chuyển tiền vào reserve hoặc sai owner nhưng không đổi tổng. |
| AG375 | 16 | Tăng phần còn lại sau partial. Chỉ kiểm controller. |

AG374 dùng giá vốn short 110 của tài khoản 0 và 70 của tài khoản 7
theo test_hedge_pool_close_rights.py. Lần đầu bộ kiểm Codex gán cả
hai ở 110 khiến NAV dự kiến lệch 80. Đã sửa oracle theo từng tài khoản.
Không phát hiện sai lệch engine trên các trường đã kiểm.

AG368 attempt-002 và 003 có cùng 12 ID. Chỉ 003 duy trì cùng tập quan
sát khi dời tick 114. Đối chiếu 8 hàng có fill và funding trên mỗi
bản. Đỉnh đến t10 thì khớp một phần ở t12 trước fixing t13, còn đỉnh
t16 thì cả 5 lot chịu funding trước lần thoát t20. Kiểm riêng hash
nguồn theo từng attempt vì bộ đọc cũ yêu cầu một tệp mỗi vòng. Giữ
check_ready.py nguyên hash do lượt khác đang đợi. Còn kiểm dãy
requested_at không rỗng trên command thực và ca phí khác 0.

Giữ trace và log tại .maturin/rolling-366-372. Các ca mới cần thiết
theo [AG411–415](#ag411-415). Chưa suy rộng sang ứng viên e2d27fc.

<a id="ag376-gap-rolling"></a>
### AG376, AG377, AG379 · Đã kiểm trên a535935

[Đối chiếu](ag_cases/reconcile_gap_376.py) và
[biên nhận](ag_cases/reconciliation-gap-376.json). Mỗi vai trò có
106 ID, 80 có dữ liệu để dựng lại, 26 giữ phép kiểm gốc. Bắt 80/80
thay đổi khi chỉ sửa ID con, trạng thái còn chờ hoặc giờ thoát, giữ
nguyên tiền. AG376 duyệt từng tick sau gap, đợi khớp parent trước
khi kích hoạt con. AG377 kiểm FOK 2 lot gặp 1 lot thì không chiếm
quyền của follower, còn IOC dùng một lot. Cả hai trên V4. AG379 chỉ
đổi mốc cực trị qua lần vào thứ hai, phần còn lại thoát ở t11 và t13,
kiểm đủ lot và NAV. Chưa xác nhận trực tiếp mốc lệnh hay phí khác 0
từ các hàng trailing này. AG378 và AG380 chờ bản sửa fixture riêng.

<a id="ag381-385-preflight"></a>
### AG381 và AG385 · Kiểm công thức trước lượt chạy

[Phép tính độc lập](ag_cases/preflight-381-385.json) gắn với hash
của hai bản nháp tại thời điểm đọc. Các giá trị là kỳ vọng phải kiểm
lại qua endpoint, chưa thêm ID đạt. Không dùng mã AG để tính kết quả.

* AG381 dùng fee(0, 3) với rate 0 và minimum_count 3 cho một fill.
  FOK mua 2 lot một mức 101, mỗi lot được định giá 100. Khi 202 đủ
  chuyển bậc, maker khớp 2 lot ở 100 với phí 1. Kiểm riêng cash
  1000 − 202 − 3 − 200 − 1 = 594 và NAV 994. Bản nháp tính phí 6
  và bỏ chênh lệch định giá 2, cho NAV 993. Ngưỡng 203 kiểm nhánh
  không chuyển bậc. Không tổng quát phí tối thiểu sang nhiều fill.
* AG385 giữ long 10 ở 100, mark 65, FX 2. IOC bán 9 ở 66, hai phí 2,
  vốn 309/310/311 cho cash dự kiến −1/0/1. Tại 310, thiếu hụt giảm từ
  97 xuống 71,3. H1 dự kiến giảm được, H3 lại buộc từ chối. Yêu cầu
  đọc lý do trên report và kiểm số lot 10/1/1. Tách ca trước khi IOC
  có TP thực khớp 4 lot khỏi ca TP chỉ mới kích hoạt, không cho hai
  lệnh cùng sử dụng inventory. Phải cập nhật kỳ vọng cash và phí ở
  ca có TP. Nếu route thiếu khả năng, giữ giới hạn công khai.

<a id="cent-361-cold"></a>
### AG361 · Hoàn tất khôi phục sau t23 trên e2d27fc

[Bộ một cent](#cent-361) đã có [JUnit hai vai trò](ag_cases/verification-codex-361-cold.json).
Cùng 12 ID trên wheel trực tiếp và wheel dựng từ sdist, mỗi ID có cold
restore sau fill đầu tiên trước receipt. Tại t24, IOC chỉ giảm hai lot
khi NAV trước IOC là 11,99. Đúng 12,00 hoặc 12,01 thì thu hồi mandate.
Kiểm hai phía, đổi chủ 0 và 7, đối chiếu ví riêng, posting, phí và
vị thế. Không cộng lại 12 đầu vào chẩn đoán. Tách riêng replay AG361 v3.

<a id="ag369-subtick"></a>
### AG369 · Đối chứng Codex trước và sau điểm chạm phân số

[Ca độc lập](../tests/q12116/test_bar1m_subnanosecond_cancel.py) giữ
SELL LIMIT 102 và thay High đúng một tick. Trên đoạn tăng dài 20 giây
đặt D bằng 102 trừ giá đầu đoạn, độ tăng 200.000 × D cộng −1, 0 hoặc
1 tick. Cancel có hiệu lực tại 100.000 ns kể từ đầu đoạn, xê dịch ±1 ns.
Tại cùng thời điểm khớp đi trước hủy. So thời điểm chạm bằng Fraction
với số tick nguyên đã đi được khi hủy. Với OHLC, OLHC và hai feedback,
hai cách tính cùng cho 20 fill và 16 hủy. So cash, lot, seal, receipt
và 12 cold restore ở thời điểm trung tâm.

Hai vai trò lần đầu đạt 72 hồi quy mỗi vai trò và chặn 36 đầu vào mới
vì BAR1M_PATH_PRICE_BAND. Giữ nguyên lỗi fixture ở failed-band. Ca sửa
khai báo trần giá tổng hợp 2.500.000 tick cố định và kiểm riêng lỗi
trên instrument cũ. Kiểm công thức và Ruff đã đạt. Đợi kết quả installed
trên e2d27fc, chưa tính 36 ca đạt. Không thay policy hoặc dữ liệu sàn.

<a id="ag416-420"></a>
### AG416–420 · Phần còn lại sau gap, activation và định giá

[Phiếu chi tiết](QUANTBT_AG_ROLLING_R416_R420_VI.md) nối sau AG415.
OMA kiểm hành vi OCO khi parent mới partial và stop qua nhiều phút.
Q121 kiểm quyền dùng depth, phí, funding và mark. RI chỉ dùng dữ kiện
đã nhận. So prefix tại cutoff và qua cold, chặn phép so rỗng. Chỉ so
hai backend khi cùng hợp đồng. Tiếp nhận từng vòng, không cộng các
request đã có, không công bố parity venue từ fixture.

<a id="ag378-380-diagnostic"></a>
### AG378 và AG380 · Đối chiếu lần nộp lỗi đầu tiên

[Bộ đọc](ag_cases/diagnose_378_380.py) và
[kết quả](ag_cases/diagnostic-378-380.json) trên a535935. Giữ nguyên
exit 1 của attempt-001 trên direct và rebuilt. Kiểm hash bản sao test,
origin, ELF, JUnit và từng ID, không nhập mã test vào tiến trình đọc.

* AG378 có 4 ca hồi quy qua simulate. Cả 18 lỗi còn lại xảy ra tại
  _three_bar_case khi lấy frame từ risk_request của spot đang là None.
  Chưa có kết quả mới cho volume 0. Cần chạy lại sau khi sửa fixture.
* AG380 có 22 ca đạt và 16 lỗi NAV. Dựng lại đủ 32 hàng H1 mỗi bản
  từ 16 quan sát trong workload và 16 thông báo lỗi JUnit. Ở độ dời
  17, trailing đã kích hoạt, đóng 5 lot qua hai lần khớp. Ở 18 vẫn
  giữ 5 lot, mark độc lập 100 cho NAV 19.995 hoặc 20.005 sau funding.
  Dùng tick cuối 120 cho Long hoặc 80 cho Short như mark làm tăng NAV
  sai 100 ở cả 16 ca còn mở. Đối chứng đổi dấu bill bị bắt trên cả hai
  bản. Đây là phép tính trên dữ kiện đã có. AG420 phải thay mark ở
  nguồn thật để kiểm độ nhạy khi giữ nguyên chuỗi quan sát.

Không cộng vào số ID đã nghiệm thu. OMA phụ trách trigger và BAR1M,
Q121 kiểm valuation và cash. Chờ lần nộp mới và kiểm ứng viên.

<a id="primus-s123"></a>
### S1–S3 · Điều phối nghiệm thu trên máy Bobby

Phạm vi Bobby duyệt bổ sung cho [dự toán](#ag-capacity-27). S1 tăng
ngưỡng RAM probe lên 1,5/2 GiB. S2 thêm quick 1 CPU, 768 MiB/1 GiB,
tính 27 GiB toàn máy lúc nhận việc, giữ kiểm OOM, PSI và swap 0.
S3 kiểm FIFO, mượn slot với giới hạn tác vụ nhỏ, hồi quy hàng chờ,
quay lui khi rảnh và bàn giao AG. Không dừng, khởi động lại hoặc đổi
cgroup tiến trình đang chạy. Giữ launcher cũ đang đợi, giữ khóa chung.
Không chạm engine, CI hay phát hành.

**Lệnh dùng trên máy Bobby.** Kiểm tra `primus-build --status` và chọn
một lượt duy nhất. Dùng `primus-build --wait -- COMMAND` cho build lớn,
`primus-build --lane check --wait -- COMMAND` cho bộ kiểm vừa.
Dùng `--lane probe` cho tác vụ nhỏ một worker. Dùng `--lane quick`
cho fixture ngắn có dư địa dưới 768 MiB. Giới hạn BLAS, OMP và Numba
ở một luồng cho hai loại nhỏ. Nếu đợi quá năm phút, báo lane, wait_s
và nguyên nhân gần nhất. Giữ nguyên lượt đã đặt. Không chạy ngoài
launcher để vượt giới hạn. Quy trình vận hành và hoàn tác lưu trong
`upgrade/local/primus-build-s123/README_VI.md` tại workspace gốc.

Ưu tiên FIFO trong từng profile theo start tick và PID. Lượt quick
mới có thể mượn probe, check rồi main. Lượt probe mới có thể mượn
check rồi main. Ưu tiên người đang chờ đúng slot đích. Lượt gọi từ
launcher cũ vẫn gắn với lane ban đầu. Mốc 27 GiB là dự toán khi nhận
việc gồm tải máy và phần có thể tăng thêm đến trần của mỗi job.
Tải ngoài có thể tăng sau đó. Không dùng dự toán ba lane cũ để cấp
quyền. Khi còn áp lực bộ nhớ, helper kiểm thêm PSI và các bộ đếm
thu hồi trang, OOM và memory.high. Không xóa bộ đếm để nhận việc.

**Kết quả tại máy ngày 21/12/2026.** [Biên nhận S1–S3](ag_cases/primus-s123.json)
ghim hash của launcher, helper, unit, cấu hình gốc và kết quả. Tám PID
giữ start tick qua hai lần đổi. PID 54124 tiếp tục trong scope cũ.
13 ca S1 và 11 ca S2 đạt. Ba ticket quick chạy cùng ba lane còn lại
theo thứ tự vào, chờ 0, 8 và 10 giây. Lần đợi check rảnh đầu tiên
hết cửa sổ trước khi gửi job. Khi AG363 kết thúc, quick đã mượn check
trong 0 giây, đo trực tiếp 1 CPU, 768/1024 MiB, swap 0 và 128 task.
Chưa đo trực tiếp mọi hướng mượn. Không có OOM trong bốn slice.
Đối chiếu bản gốc do root giữ. Diễn tập trên bản sao chặn ba tình
huống còn chờ, đang chạy hoặc lệch hash, phục hồi đủ năm tệp. Chưa
hoàn tác trên máy thật. Chủ máy giữ quyền quyết định hoàn tác khi rảnh.

<a id="ag361-365-installed"></a>
### AG361–365 · Đối chiếu hai bản cài e2d27fc

[Biên nhận](ag_cases/verification-361-365.json) đối chiếu
[nền a535935](#ag361-365-baseline) với wheel trực tiếp và wheel từ
sdist. Hash wheel e82c6c13 và ELF 96d246d8 trùng nhau giữa hai vai trò.
Chạy lại 30 + 16 + 26 + 16 ID của AG361, 363, 364, 365. Từng bộ có
JUnit đầy đủ, đúng import và khớp từng hàng dữ liệu sau chuẩn hóa
đường dẫn. Đối chiếu độc lập 64 hàng và bắt 64 thay đổi cố ý trên
mỗi vai trò. Kế thừa riêng 54 ID của [AG362](ag_cases/verification-codex-362-369.json)
cùng artifact, gồm 48 hàng và 48 thay đổi cố ý. Không cộng 204 ID
khác trong biên nhận cũ. Tổng mỗi bản 142 ID, 112 đối chứng âm.
Nhãn đầu vào của AG gồm 126 mới và 16 hồi quy, không dùng làm số
ca kinh tế duy nhất xuyên các vòng.

Đã lưu bốn module đúng hash nguồn gốc. Giữ phiên bản AG362 kiểm chặt
hơn. Lượt quick kiểm hash và cú pháp 314 module chờ 0 giây. Chưa
chạy lại toàn bộ kho 314 module. Không phát hiện sai lệch runtime
trong phạm vi synthetic này. Không suy ra parity venue.

<a id="ag421-425"></a>
### AG421–425 · Phân bổ vốn sau khi khớp một phần

[Phiếu AG](QUANTBT_AG_ROLLING_R421_R425_VI.md) bổ sung năm phép kiểm
từ AG371 và AG373–375. Chốt riêng biên notional, rebate và reserve,
chống tiêu lại print sau reprice, lượng còn lại của target và tính
độc lập của capacity giữa hai mã. Dùng route portfolio thực để phân biệt
với kiểm controller AG375. Không dùng kết quả controller thay cho sổ
fill và quyền bảo vệ. AG bàn giao từng vòng, Codex đối chiếu trên
ứng viên và ghi quyết định theo bằng chứng. Chưa có kết quả cho gói này.

<a id="ag366-installed"></a>
### AG366–375 và AG376, 377, 379 · Đối chiếu e2d27fc

[357 ID](ag_cases/verification-366-375.json) và
[106 ID](ag_cases/verification-gap-376.json) trên mỗi vai trò. Giữ
bằng chứng [nền](#ag366-375-reconcile) và [gap](#ag376-gap-rolling)
riêng. Cả hai vai trò cùng wheel e82c6c13 và ELF 96d246d8. Kết quả
bao gồm hồi quy và guard, 22 ID AG375 chỉ kiểm controller. AG424–425
kiểm riêng portfolio public. Chưa nhận lại AG378 và AG380.

- Ngoài AG368, 311 ID và 106 ID khớp JUnit với quan sát từng hàng.
  Đối chiếu riêng 232 và 80 hàng bằng oracle kèm thay đổi âm mỗi bản.
  Bộ kiểm ban đầu trả 1 ở AG371 vì tách cả dấu gạch chéo trong tham số,
  chỉ còn 24 khóa từ 25 ID. Giữ log lỗi, sửa [cách đọc](ag_cases/installed_rows.py)
  và kiểm lại cả 12 module từ bản gốc, không thay JUnit. Kiểm âm với
  khóa lặp và ID thiếu module hoặc tên test. 25 ID giữ đủ cả hai tham số.
- AG368 gồm 22 ID gốc, 12 ID attempt-003, 12 ca bổ sung. Xác nhận
  requested_at trên commands, tránh all trên danh sách rỗng từ reports.
  Bản gốc chỉ thay quan sát sau trigger. Bản 003 dời riêng mức 114
  giữa t10 và t16 ở Long, phản chiếu ở Short. Hai lượt kiểm trong hai
  thư mục lệch hash JSON thô. Đổi riêng đường dẫn module thì khớp
  từng byte. Không cộng lượt trước, attempt-002 và các mutation.
- Ca thu phí 2 mỗi fill mở 5 lot tại 100. Lệnh thoát t11 khớp 3 ở t12,
  còn 2 chịu funding t13 rồi khớp t20. Lệnh thoát t15 khớp cả 5 ở
  t20, cả 5 chịu funding. Long có NAV 20.050 và 20.076, Short 20.054
  và 20.086. Đối chiếu cash và phí, không còn tiền giữ hoặc vị thế.
  Khôi phục tại t11, t14, t17. Cả 36 phép bỏ lệnh, đổi clock và gán
  nhầm ID đều bị bắt trên mỗi bản.
- Không tái hiện lỗi engine trên các trường đã so. Chưa suy ra mọi
  trạng thái trailing, thứ tự tick thật hay parity với sàn. Lượt
  Codex riêng cho hai phân số cùng nanosecond còn chờ probe.

### AG369 · Kiểm installed hoàn tất sau S3

[Biên nhận hai vai trò](ag_cases/verification-369-subtick.json) chốt
[đối chứng phân số](#ag369-subtick). Mỗi wheel e2d27fc đạt 108 ID.
36 ca mới cho 20 fill và 16 lần hủy, 12 ca trong đó kiểm cold restore
ngay trước receipt. 72 hồi quy đạt. Khi effect đúng 100.000 ns kể từ
đầu đoạn, chạm bằng hoặc sớm hơn thắng hủy, chạm muộn hơn dù cùng
phần nguyên vẫn bị hủy. Giữ nguyên lần đầu bị chặn bởi trần giá của
fixture cũ. Đã kiểm hai feedback và hai đường nội suy, không suy ra
thứ tự tick thực. Không cần thay runtime cho các quan sát này.

<a id="ag426-430"></a>
### AG426–430 · Báo cáo cùng clock và lượng khả dụng

[Phiếu](QUANTBT_AG_ROLLING_R426_R430_VI.md) nối sau AG425. Kiểm
quyền bảo vệ qua hai phút không có volume, sửa lệnh sát TP, tuổi quote
tại fixing hoặc IOC và thanh toán trước khi pool giảm vị thế. So
callback khi cùng clock theo chính ID đã nhận. Tách lỗi prepare,
quyết định không khớp hợp lệ và lỗi runtime. Không gộp số ca chưa chạy.

<a id="gap-third"></a>
### AG378 · Kiểm độc lập ba phút qua public event_driven

[Ca Codex](../tests/q12116/test_gap_stop_empty_minute.py) và
[biên nhận](ag_cases/verification-empty-minute.json). Trên e2d27fc mỗi
wheel đạt 186 ID. 144 hồi quy, 24 ca giá mở cửa và volume, 16 ca
kiểm từng callback và 2 guard deadline. Không cộng lượt thử và lần
chạy trước khi thêm observer. Tám ca khôi phục tại C4+19.

Sau 10 lot mua ở 95 và TP 2 ở 106, phút gap có volume 0 hoặc 1.
Stop 102 chỉ bán được 0 hoặc 1 tại 91. Phút tiếp có 1 lot, Open
90, 91 hoặc 92. Bán tại 91 khi hồi từ 90 hoặc mở đúng giá, bán ở
92 khi mở trên limit. Đối chiếu cash, base, NAV ở FX 100, ID, giá
và lượng. Với TP 1 hoặc 3, dựng riêng tiền và vị thế từ các ID fill
đã thấy đúng thứ tự trong từng callback. Callback đầu cùng clock
có thể chưa nhận fill. Không dùng thời điểm chung để gán trước cash.
Giữ guard deadline bằng C5, task hợp lệ có deadline sau C5.
Chưa thay thế biên nhận nộp lại của AG. Không có lỗi runtime trên ma trận này.

<a id="ag378-383-recheck"></a>
### AG378 và AG380–383 · Ledger tại cutoff

[Phiếu](QUANTBT_AG_ROLLING_R376_R385_VI.md) ·
[Oracle](ag_cases/reconcile_378_383.py) · [Biên nhận](ag_cases/verification-378-383.json).

Trên e2d27fc, cả hai vai trò đạt 154 ID mỗi bên, gồm 126 mới theo
phiếu AG và 28 hồi quy. So JUnit và từng workload với a535935 sau khi
chuẩn hóa thư mục. Giữ toàn bộ tham số trong ID. Dựng độc lập 116 hàng
H1 theo tích Descartes. Thay một trường nhưng giữ NAV ở từng hàng để
kiểm comparator. Các biến thể sai chỉ dùng làm đối chứng.

- AG378 đạt 22. So cash trước C4+20 và cuối nhóm callback cùng clock,
  ghép với đối chứng [từng callback](#gap-third). Giữ lịch sử v1–v5
  direct và v1–v3 rebuilt riêng.
- AG380 đạt 38. Bổ sung kiểm lệnh reduce-only tại t9, side, vị thế
  sau restore và phí bằng 0. Giá mark 100 giữ nguyên khi trượt trigger
  một tick. Lưu riêng hash trước và sau bổ sung.
- AG381 đạt 30. FOK thiếu một lot không tạo volume nâng bậc phí.
  AG382 đạt 34. Rebate lúc 7 không được cấp vốn ngược cho IOC lúc 6.
- AG383 đạt 30. Giữ 16 lỗi fixture v1. Một execution miễn phí vẫn
  có phần tử phí 0. Khi print t6 tới sau cancel t7, bản sửa hàng đợi
  chưa hợp lệ tại t6. Sau fill đầu, với 8 đơn vị và không phí, ví còn
  4 khả dụng và 3 bị giữ. Kiểm lại cả hai phần qua restart.

Kết quả chỉ áp dụng cho fixture đã ghim. Không suy rộng từ phí giả lập
sang tier của tài khoản thật hoặc từ kịch bản phút sang lịch sử tick.

<a id="ag384-385-corrections"></a>
### AG384–385 · Hiệu chỉnh funding và thanh lý sau TP

[Phiếu](QUANTBT_AG_ROLLING_R376_R385_VI.md) ·
[AG](ag_cases/verification-384-385.json) ·
[Oracle bổ sung](../tests/q12116/test_amend_between_funding_corrections.py) ·
[Danh sách lượt kiểm](ag_cases/verification-amend-funding.json).

- AG384 v3 đạt 18, gồm hai guard từ chối event 505 dùng lại revision 2
  và restore nhánh chỉ có 504. Trong fixture AG, amend ở 18 xảy ra trước
  hai correction 24 và 26. Codex thêm 42 ca với revision 1 ở 17, amend
  sau 17, fill ở 22 và revision 2 ở 23 nhận lúc 26. Kiểm hai chiều,
  ba tổng lot và bảy cutoff. Vị thế khi nhận thay đổi ở 25. Tại fixing
  hai chủ đã có 5 và 3 lot, nên tiền cuối theo từng chủ là −10 và −6
  cho long, ngược dấu cho short. Đối chiếu cả phí, ví, receipt và restore.
- AG385 v3 đạt 34. Khi depth 9, vốn 309 thiếu 1 đơn vị để chi trả.
  Vốn 310 cho phép khớp 9, cash về 0, còn 1 lot. Lý do hủy phần dư
  IOC nằm trên báo cáo fill. Phân biệt với từ chối không khớp. Khi TP
  bán 4 trước, IOC chỉ được bán tối đa 6. So cash, phí, MM, NAV, thiếu
  hụt và bản khôi phục. Hai guard 309/9 lặp đầu vào H1 ở hai feedback.
- Đối chiếu độc lập 36 hàng H1. Giữ biên nhận v1/v2 của AG riêng.
  Bản tích hợp sửa mô tả đầu hai module sau khi chạy, kiểm AST phần
  thực thi trùng nhau. Nguồn đã chạy ghim trong packet, hash lưu trữ
  trong sources.json. Không đổi runtime.
- Probe riêng trên direct xác minh 4 điểm mở 88/93 sau gap có 0/1 lot.
  Thứ tự các cột trong receipt là volume, Open, giá khớp, cash, số lot
  còn giữ và NAV. Chờ slot check 911 giây. Không tính vào hai vai trò.

<a id="ag386-local"></a>
### AG386–390 · Quyền đọc và làm tròn từng ví

[Phiếu](QUANTBT_AG_ROLLING_R386_R395_VI.md) ·
[Oracle](ag_cases/reconcile_386_390.py) · [Biên nhận](ag_cases/verification-386-390.json)
· [Ca độc lập](../tests/q12116/test_scope_fx_quantization_cutoff.py)
· [Kết quả FX](ag_cases/verification-owner-fx.json).

Đã ghép theo ID từng dòng JUnit với workload a535935, kiểm origin,
wheel và ELF e2d27fc trên từng vai trò. Số ID của AG386–390 lần lượt
là 16, 22, 16, 12 và 8. So độc lập 54 hàng H1, bắt các biến đổi
clock, chủ thể và số nợ ngay cả khi không đổi tổng PnL. Các ID còn lại
thuộc guard và hồi quy. Một guard có thể dùng lại đầu vào H1.

- AG386–387 tách việc hết nghĩa vụ tiền khỏi quyền đóng action.
  Khi chưa có receipt, không đưa PnL chủ đó vào mẫu đã đóng.
- AG388 đổi thời điểm nhận correction qua t33. Codex đổi thêm FX
  từ 0,25 lên 9 lúc t28 sau cả hai settlement để kiểm PnL và phí
  từng chủ. AG389 cắt phiên khi đã trả tiền, cho beta nhận tại
  t23 hoặc t34, đối chiếu sáu trang audit với chạy liền mạch.
- AG390 v1 có bốn kỳ vọng sai. Trước t23, ví A có 120+10−2=128,
  nợ 20+4, ví B có 100+5−3=102. Nợ quy đổi bằng chênh lệch giữa
  128 và 104 sau khi quy đổi và làm tròn riêng. Tại 1,024 và 1,026,
  bộ ba tiền, nợ và vốn lần lượt là (435,25,410) và (436,24,412).
  Hai tỷ giá này không tạo tie. AG dùng HALF_UP trên hai ca đó.
  Lượt riêng dùng Fraction với half-even đúng cấu hình, thêm bốn
  tỷ giá tạo tie, hai cấu hình margin và bốn cutoff t22–25. Đổi
  báo giá t26 không được viết lại số đầu kỳ. Không suy rộng sang
  chế độ làm tròn khác hoặc tài khoản thực.

Lưu nguyên packet và log lỗi, hiệu chỉnh mô tả module tích hợp.
AST phần thực thi giữ nguyên. Hash đã chạy trong biên nhận từng vai
trò và hash lưu trữ trong sources.json.

<a id="ag391-local"></a>
### AG391–395 · Tái định giá phí và quyền sử dụng tiền

[Phiếu](QUANTBT_AG_ROLLING_R386_R395_VI.md) · [Đối soát](ag_cases/reconcile_391_395.py)
· [Receipt AG](ag_cases/verification-391-395.json) · [Ca ranh giới](../tests/q12116/test_cross_market_fee_thresholds.py)
· [Kết quả](ag_cases/verification-fee-collisions.json).

Hai vai trò e2d27fc đạt 22, 17, 22, 22 và 20 ID, gồm 72 hàng H1
được đối soát độc lập. AG392 v1 có tám lỗi oracle. Với 302 lệnh gốc
thiếu một đơn vị, do đó report 301 trỏ tới lệnh đã bị từ chối. Khi
đủ 303, sửa giá thành 97. Bust về 0 lot nhưng giữ phí 1 cần 304.
Bản chạy Codex kiểm cả ví ban đầu và hai bộ đếm bằng 0 nếu không
được nhận. Confirmation có available 7 trước correction 8 và receipt
20 sau đó. Phạm vi này chưa kiểm confirmation mới sinh sau correction.

43 ca mới kiểm ba chỗ mà đầu vào của AG chưa tách được nguyên nhân.

- AG391. Ở t15, thay phí revision chưa được nhận từ 1 thành 2.
  Lệnh tiếp theo có thể bị từ chối dù số dư client giữ nguyên.
  Kiểm cancel, không cancel, incremental và cumulative.
- AG393. Đảo thứ tự ba thành viên của batch, trì hoãn receipt bên
  bán lớn. Chỉ có thể chi thêm một đơn vị phí tại t23 khi đã nhả
  hold lúc 22. Hủy tại 24 không cấp vốn ngược cho fill.
- AG395. Hai ngưỡng 100 và 102 đã bị vượt bởi fill đầu 10.100.
  Dùng ngưỡng 10.200, 10.201 và 10.202, FOK mua một lot hoặc
  thất bại khi yêu cầu hai. Với 202 đơn vị, phí 2 thay vì 1 có thể
  chặn lượt bán thứ hai. Kiểm depth, số dư từng đồng, gốc, lãi,
  doanh số, NAV và restore tại 5, 6, 7. AG394 kiểm riêng quote và
  depth với bước lot 2 hoặc 3. Chỉ kết luận cho các mức đã chạy.

<a id="ag396-local"></a>
### AG396–400 · Lượng khả dụng khi chạm giá bảo vệ

[Phiếu](QUANTBT_AG_ROLLING_R396_R405_VI.md) · [Đối soát](ag_cases/reconcile_396_400.py)
· [Kết quả AG](ag_cases/verification-396-400.json) · [Kiểm sát biên](../tests/q12116/test_protected_touch_at_boundary.py)
· [Kết quả bổ sung](ag_cases/verification-protected-touch.json).

Mỗi wheel e2d27fc đạt 38, 44, 22, 22 và 20 ca. Dựng lại 118 hàng
có trace và thử đổi ID hoặc phía của fill cuối, phát hiện đủ 118.
AG399 phân bổ sáu lot qua bốn mức, phí một đơn vị mỗi lần khớp.
FOK thiếu lượng trong limit phải để nguyên depth cho lệnh sau.
AG400 kiểm chase và post-only khi đổi thứ tự deadline và điểm chạm.

36 ca bổ sung trên mỗi wheel. Với V4/V5 Python và Rust, IOC lấy
một lot trước khi REPLACE. FOK reduce-only ba lot không thể dùng
hai lot còn lại. SL qua gap phải đóng đúng hai, cả long và short.
Sau đảo chiều, trailing chạm đúng Open phải giữ kết quả khi đổi râu
sau đó. BAR1M sau khi mua ba tại 88, giá hồi đúng 85 rồi quay đầu.
Kiểm một và hai lot thanh khoản, cả hai đường giá và hai chế độ
feedback, có restore trước receipt tại C3+19 ns. Phạm vi chỉ gồm
các đường giá và thanh khoản đã khai báo.

<a id="ag401-local"></a>
### AG401–405 · Kiểm độc lập quyết định vào lệnh và đánh giá lại sau IOC

[Phiếu](QUANTBT_AG_ROLLING_R396_R405_VI.md) · [Bảng AG361–405](ag_cases/AG361_405_REVIEW_VI.md)
· [Bộ đối soát](ag_cases/reconcile_401_405.py) · [Biên nhận](ag_cases/verification-401-405.json).

Mỗi vai trò e2d27fc đạt 16, 12, 8, 12 và 14 ID. Trên 40 hàng có
trace, kiểm lại kết quả theo đầu vào và phát hiện 40 thay đổi cố ý
trên bản sao. Các lần v1 của AG399, 401, 402 và 403 trên direct lần
lượt có 16, 4, 4 và 2 lỗi. AG399 cộng lại PnL của sáu lot theo bốn
mức giá và trừ phí từng fill. AG401 chặn MM âm về 0. AG402 khi thiếu
mark thì không khớp cover tại 112, bracket sau đó bán 3 tại 114, lãi
42 và ba phí 2 nên cash 1.036. AG403 v1 gọi nhầm fixture request.
Giữ log lỗi riêng. Không thay runtime.

- [AG401, 12 ca](../tests/q12116/test_joint_pool_admission_frontier.py)
  và [biên nhận](ag_cases/verification-joint-frontier.json). Bản AG
  dùng chính fill 100 để phân nhánh kỳ vọng. Codex tính trước IM bằng
  số hữu tỷ. Hai entry long cộng 11 lot, phí mỗi lần 2. Vốn trừ 4
  phải đủ 12% × 11 × (100 − giá stress). Với giá 25 thì IM bằng 99,
  vốn 102 bị từ chối và 103 vừa đủ. Đổi mark tương lai từ 65 lên 100
  không đổi admission tại C3. Đối chiếu tiếp reduction, cash, NAV,
  IM và MM trên cả hai chế độ feedback.
- [AG404, 16 ca](../tests/q12116/test_third_wallet_funding_recheck.py)
  và [biên nhận](ag_cases/verification-third-wallet.json). Hai chủ,
  ba market, bốn ví. Đối chiếu NET và hedge, đảo ưu tiên IOC, vốn ví
  thứ ba 133 hoặc 134, thay riêng funding 1% thành 2%. Khi chủ 0 đi
  trước, bán 2 tại 95, vốn 134 cho NAV 76 hoặc 52 so với MM 75.
  Chỉ kịch bản thứ hai tiếp tục bán. Vốn 133 và funding 1% cho NAV
  72 nên lệnh tiếp theo cũng chạy. Kiểm ví từng chủ, FX 2/3/4, phí,
  exposure, funding, restore sau fixing và tính bất biến của các fill mở.

**PARTIAL theo yêu cầu kết hợp.** AG402 cần hai mức cách một tick
và thay dữ kiện giữa hai lần chạm. AG403 mới kiểm riêng hedge và
correction, còn thiếu thao tác trên cùng lịch sau khi phía kia đóng.
AG404 còn hoán vị khai báo chủ với ưu tiên cố định. AG405 so các mức
TP/SL cố định trên ba độ phân giải. Cần thêm trailing tại ranh giới
phút, tách giá trigger khỏi giá khớp sau đó. Đã giao kiểm lại qua
CHANNEL. AG xác nhận thực hiện sau gói đến 430. Không dùng kết quả
này để xác nhận parity venue hoặc kết luận mọi đường giá đều đúng.

<a id="ag406-intake"></a>
### AG406–415 · Tiếp nhận nền AG và kiểm độc lập ba chuỗi

[Phiếu 406–410](QUANTBT_AG_ROLLING_R406_R410_VI.md) · [Phiếu 411–415](QUANTBT_AG_ROLLING_R411_R415_VI.md)
· [Kết quả nền](ag_cases/baseline-406-415.json) · [Oracle](ag_cases/reconcile_410_413_415.py).

Đọc manifest, JUnit, import, trace và workload niêm phong của AG trên
a535935 qua check_ready. Mỗi vai trò có 80 + 164 ID, trong đó AG gắn
215 nhãn mới và 29 hồi quy. Hash workload khớp giữa hai vai trò của
mỗi vòng. AG408 dùng session trực tiếp, không có bộ đếm endpoint.
AG415 có 16 tổ hợp lệnh và hai mốc restore, thành 32 ID H1. Chưa
chuyển kết quả nền sang e2d27fc.

- AG410, 24 ID. Tính thời điểm chạm bằng tỷ số trên đoạn tăng,
  bắt đầu từ 100 hoặc 90 tùy đường giá. Amend ở floor thắng trên
  cả hai độ dốc có thời điểm chạm không nguyên. Ở ceil hoặc sau đó
  một ns, giữ fill revision 1. Kiểm lượng, seal và tiền sau receipt.
- AG413, 12 ID. Hai thời điểm 100.000 và 20.000.000.000/199.999 ns
  có cùng phần nguyên. Cancel ở 100.000 cho fill 101 ở trường hợp
  đầu và hủy ở trường hợp sau. Dựng lại từng callback, đồng thời
  kiểm ID report và cash ở seal +19 và +20 ns. Đây là dải giá mở
  rộng của instrument tổng hợp, có guard cho dải mặc định.
- AG415, 32 ID. Với bốn lot bên trong limit và ba lot bên ngoài,
  FOK năm lot đi trước không chiếm depth. Reduce-only nhận bốn lot.
  IOC đi trước hoặc FOK bốn lot đi trước nhận bốn lot thay cho
  reduce-only. Lệnh cuối nhận ba lot còn lại. Lãi thực hiện 1, phí
  3, cash 19.998, NAV 19.995 ở cả hai phía và hai mốc restore.

Trên bản sao trong RAM, tráo revision hoặc bỏ phí đồng thời trong
got và exp, hoặc công bố fill và cash sớm một ns. Gọi lại bộ kiểm
cho từng biến đổi. Phát hiện 68/68 mỗi vai trò. Không sửa trace gốc.

**RETEST đã ACK.** AG406 cần manifest khớp với hạn mark mới hoặc
xác định tầng chặn. AG407 còn phép so hai fill cùng tổng notional
với một fill sát ngưỡng phí. AG409 cần hai lịch sử thật cùng NET
nhưng khác gross rồi giảm một phía. Thay dict chỉ kiểm được bộ đọc.
Cần chạy lại trên ứng viên và kiểm các hàng còn lại trước nghiệm thu.

<a id="ag431-440"></a>
### AG431–440 · Thời điểm chạm dưới một ns, quyền bán và tài khoản chung

[Phiếu](QUANTBT_AG_ROLLING_R431_R440_VI.md) nối AG430 sau các
RETEST đã giao cho AG401–405, AG406, AG407 và AG409. AG431–435 đối
chiếu hiệu lực lệnh sửa, SL đã kích hoạt, ACK, funding sát maintenance
và correction nhóm. AG436–440 kiểm phí base ở thời điểm bán, kết quả
package theo receipt, quyền giao dịch khi thiếu giá, tình huống equity
bằng MM và thứ tự correction khi trùng clock. Các số trong phiếu là
dự đoán cần thử. Yêu cầu tách từng lớp, báo PARTIAL khi thiếu profile
và giữ kết quả không đạt. Mỗi giả thuyết cần đầu vào, biến đổi, kết quả
gốc và phép tính độc lập. Nghiệm thu từng vòng trên ứng viên sau khi
AG niêm phong hai vai trò của nền.

<a id="ag416-intake"></a>
### AG416–420 · Tiếp nhận nền AG và trả lại nhánh callback

[Phiếu gốc](QUANTBT_AG_ROLLING_R416_R420_VI.md) · [Biên nhận](ag_cases/baseline-416-420.json).

Đối chiếu check_ready, bản sao nguồn, JUnit, ID workload, hash hai
vai trò và số guard. Trên a535935 mỗi vai trò có 56, 64, 22, 14 và
28 ID, gồm 164 nhãn mới và 20 hồi quy. 18 guard nằm trong các ID đó.
Không chuyển kết quả sang e2d27fc khi chưa chạy lại.

AG417 còn PARTIAL. Bốn lời gọi trong nguồn bàn giao đều dùng mặc
định orders của [_run](../tests/q12116/test_r3_b_chronology.py).
H1a có gap 10 tick ngược vị thế, limit cách 5 tick. Khi kích hoạt,
cả IOC và FOK đều không thể khớp tại Open vì giá. Peer chỉ đủ điều
kiện ở bar sau. Đã yêu cầu AG giữ nhánh này, bổ sung cùng lịch qua
callback strategy và tình huống giá Open đúng limit, 1 lot đối với
lệnh 2 lot và peer tranh cùng Open. Phải đối soát thứ tự, từng fill,
phí, tiền và lượng còn treo trước khi đổi capacity tương lai.

<a id="ag425-clock"></a>
### AG425 · Tách thời điểm khớp khỏi NAV cuối

[Phiếu](QUANTBT_AG_ROLLING_R421_R425_VI.md) · [Ca độc lập](../tests/q12116/test_shared_tp_tick_clocks.py)
· [Biên nhận](ag_cases/verification-shared-tp.json).

Khi capacity B bằng 0, chuỗi giá khớp của A có thể giống nhau dù TP
đến sớm một bar. Đối chứng trực tiếp qua portfolio native_event,
hai backend, hai clock V4/V5, capacity B bằng 0 hoặc 1. A mở 1 tại
95, multiplier 2, TP cách 10%. Đổi High tại bar 4 qua 104,25, 104,50
và 104,75. Với High 104,25, chỉ bán nếu bar 5 có giá chạm. Đúng
104,50 thì phải bán ngay tại bar 4. Đổi riêng High cuối giữa 104,25
và 106. Xác minh thời điểm, liên kết parent, giá, phí 0,190 và 0,209,
lượng tiêu thụ từng mã, vị thế và NAV từng bar bằng đơn vị 0,001.
Không được đổi các bar trước. 24 ID mỗi vai trò, mỗi ID hai đường.
Đây là kiểm riêng trên trọng số, không xác nhận mọi profile margin.

<a id="ag406-420-installed"></a>
### AG406–420 · Đối chiếu lần nộp đầu trên hai wheel

[406–410](QUANTBT_AG_ROLLING_R406_R410_VI.md) · [411–415](QUANTBT_AG_ROLLING_R411_R415_VI.md)
· [416–420](QUANTBT_AG_ROLLING_R416_R420_VI.md) · [Phép tính](ag_cases/reconcile_406_420.py)
· [Kết quả](ag_cases/verification-406-420.json).

Chỉ xét attempt-001, kể cả bản nguồn AG đã thay bằng lần nộp sau.
Kiểm SHA bản lưu, JUnit không skip, import, ELF và đối chiếu theo ID
giữa a535935 và hai bản cài e2d27fc. Mỗi vai trò đạt 428 ID
(379 mới theo phân loại AG và 49 hồi quy). Từ tham số đầu vào,
tính lại 338 dòng có đủ quan sát và làm sai một trường mỗi dòng
để kiểm độ nhạy của phép so sánh. Tên module lưu trữ giữ nguyên.
Ba lời dẫn 406, 414, 417 được thu hẹp sau khi so AST thân module.

OMA kiểm kích hoạt bracket sau entry, chạm cùng phút, giá qua gap,
trailing và khối lượng thoát. Q121 kiểm vị thế, phí, margin và clock
nhận. AG409 phải cộng đúng độ trễ feedback. AG414 lần đầu chỉ có
lượng đã sắp và số phí, thiếu giá có thứ tự. AG417 peer bán 104
chưa thể khớp ở 95. Hai kết quả này riêng lẻ chưa đủ kết luận về
thứ tự phân bổ. AG406 còn cần ràng buộc loại lỗi từ chối cụ thể.
Kết quả giới hạn trên fixture, không suy rộng sang parity sàn.

<a id="ag417-open"></a>
### AG417 · Hai lệnh cùng có thể thoát tại Open

[Phạm vi](QUANTBT_AG_ROLLING_R416_R420_VI.md) · [Ca mới](../tests/q12116/test_gap_exit_same_open.py)
· [Hai vai trò](ag_cases/verification-same-open.json).

Long và Short mở ba lot tại 100. Hai STOP_LIMIT reduce-only cùng
trigger cách 4 và cùng limit cách 5. Gap đến đúng limit, chỉ có
một lot thanh khoản. Lệnh hai lot FOK phải nhường cả lot cho IOC
một lot. Đổi FOK thành IOC thì lệnh đến trước lấy lot đó.
Hoán đổi thứ tự gửi và kiểm lệnh sau không còn treo. Kỳ vọng
NAV ở nến gap là 985 trừ (300 + giá khớp) / 128. Tại nến kế,
cho một lệnh khác thoát ở mức lãi 4 hoặc không cấp thanh khoản.
Đối chiếu lượng, hướng, phase OPEN, phí và NAV trước và sau thay đổi.
V4/V5 Python và Rust, mỗi ID chạy cả orders và strategy với cả
hai mức thanh khoản tương lai. Đây là ưu tiên theo tape mô phỏng.

<a id="ag421-430-installed"></a>
### AG421–430 · Queue, vốn chung và thanh lý theo phút

[421–425](QUANTBT_AG_ROLLING_R421_R425_VI.md) · [426–430](QUANTBT_AG_ROLLING_R426_R430_VI.md)
· [Phép tính](ag_cases/reconcile_421_430.py) · [Kết quả](ag_cases/verification-421-430.json).

Trên mỗi wheel e2d27fc cả 200 ID của lần nộp đầu (162 mới theo AG,
38 hồi quy) khớp quan sát đã ghim của a535935. Tính lại và thử thay
một trường ở 136 cấu hình. AG429 kiểm riêng bốn guard
ContractError BAR1M_RISK_QUOTE_CLOCK. Không tính các guard thành
lượt thanh lý. Không cộng đối chứng riêng AG425 vào số ID của AG.

OMA kiểm notional 299/300/301, queue sau retry, phút không volume,
AMEND và tuổi quote. Q121 kiểm phí theo thời điểm công bố, vốn
phong tỏa ở các cặp 613/614 và 609/610, cash và funding trước IOC.
MAC kiểm partial và quyền dùng capacity theo mã. Đối chiếu theo ID,
đúng log import và ELF. Giữ giới hạn về dữ liệu OHLC và thứ tự quan
sát, gồm [ca TP](#ag425-clock) khi cùng NAV cuối che mất sai khác.

<a id="ag441-450"></a>
### AG441–450 · Giao song song, chưa nghiệm thu

[Phiếu](QUANTBT_AG_ROLLING_R441_R450_VI.md). Sau AG440, ưu tiên
FOK đủ hoặc thiếu đúng một lot, gap tại biên maintenance, trailing
sau đảo chiều, alias qua restore và retry IOC. Sau đó kiểm funding,
phí theo prefix, quyền dùng rebate, OCO từng owner. AG chỉ chạy
baseline a535935. Codex kiểm lại trace, phân loại guard, tái hiện
trên ứng viên, sửa lỗi xác nhận được và commit riêng. Mỗi vòng tách
giả thuyết, cấu hình, ID, artifact, journal và biên nhận cleanup.

<a id="ag401-417-retest"></a>
### AG401–417 · Mười lần nộp thứ hai

[Nguồn](ag_cases/sources.json) · [Kết quả](ag_cases/verification-retest-401-417.json)
· [Đối chiếu](ag_cases/reconcile_retest_401_417.py).

AG401–407, 409, 414 và 417 được lưu riêng với ID có hậu tố -002
và tên tệp thêm _attempt_002. SHA nội dung giữ nguyên. Chạy theo
tên gốc ở thư mục tách biệt để tránh che khuất lần đầu. Hai vai trò
e2d27fc khớp từng ID của a535935 với 225 lượt mỗi vai trò.
Có 172 dòng tính lại độc lập và thử loại một phần tử. Các lượt
chạy lại có giao với lần đầu, không cộng thành số ca mới.

- AG401 tính MM theo một phần mười khoản lỗ stress, kể cả 26,4.
  AG404 thay payment của ví thứ ba từ −6 sang −12 ở FX 4,
  làm NAV đổi từ −284 sang −308. AG407 chia 2 lot tại 62 thành
  1 tại 61 và 1 tại 63 làm NAV giảm đúng 1 phí. AG409 giữ gross
  dù net giống nhau.
- AG414 short vào 110, High 125. Trigger 124 cho fill kế ở 125,
  trigger 125 cho fill kế ở 124. Trigger 126 không chạm, TP chỉ
  mua lại 2 tại 103. Đối chiếu danh sách có thứ tự, lineage, PnL
  theo phía và hai nguồn tiền qua restore. Xem [hợp đồng BAR1M](../docs/ohlcv_execution.md).
- AG403 hai ca PARTIAL do trùng identity nguồn, chưa thử được
  correction mong muốn. AG405 hai ca PARTIAL cho trailing đúng
  biên phút. AG406 kiểm lại cả ba mã từ chối, thiếu mark đang bị
  chặn ở causal order, stale mark ở coverage. Không dùng kết quả
  pytest xanh của fixture bắt Exception rộng để đóng các yêu cầu đó.
  AG417 còn có đối chứng [chung Open](#ag417-open).

<a id="ag431-435-base"></a>
### AG431–435 · Chỉ tiếp nhận baseline

[Phiếu](QUANTBT_AG_ROLLING_R431_R440_VI.md) · [Biên nhận](ag_cases/baseline-431-435.json).
Đối chiếu SHA của từng nguồn, manifest, import, JUnit và workload
trên hai vai trò a535935. 163 ID trùng giữa hai vai trò, gồm 149
mới theo AG, 14 hồi quy và 11 guard nằm trong tổng. Đây là intake,
chưa chuyển kết quả sang ứng viên.

AG431 cùng giá 101 nhưng có thể khác revision khi dời High một tick.
Cần giữ dãy callback gốc thay vì chỉ kết luận bool. AG433 báo
đúng clock của phản hồi AMEND cuối chưa đủ chứng minh mọi trạng thái
client giữa t19 và t22. AG435 đảo thứ tự receipt ở khoảng cách lớn
cần bổ sung cặp cách đúng 1 ns. Đã gửi yêu cầu, giữ phiên bản cũ.

<a id="ag439-frontier"></a>
### AG439 · Tìm điểm thanh lý đầu tiên trên từng đoạn

[Phiếu](QUANTBT_AG_ROLLING_R431_R440_VI.md) · [Oracle độc lập](../tests/q12116/test_shared_risk_segment_frontier.py)
· [Kết quả](ag_cases/verification-shared-risk-439.json).

Lần đầu AG ghi kết quả tại d = 24 nhưng thiếu assert bắt sai quyết
định ở đây. Ca bổ sung tính bằng Fraction trên hai đường đã khai báo.
A long 4, B short 4 cùng mở 100. Khi giá là x và y thì equity bằng
200 + 4(x − y), MM bằng 4(x + y)/100. Với surplus bằng equity trừ
MM, nếu tại Open đã không dương thì đóng ngay. Nếu đổi dấu trong
đoạn, lấy tỷ lệ surplus đầu chia cho chênh lệch surplus đầu và cuối.
Tính giá của cả hai mã tại cùng tỷ lệ, đối chiếu fill có quyền hệ
thống, phí, NAV, vị thế, MM và khoản bù thiếu hụt trong audit.

- Open 76 và 124 cho equity bằng MM bằng 8, hai chân đóng ngay.
  Với 74 và 126, equity −8, ghi writeoff 8 và NAV cuối bằng 0.
- Open 77 và 123 với râu bất lợi 2, OLHC. Cuối đoạn đầu hai giá
  là 75 và 123, equity 8 còn MM 7,92. Đoạn sau hai giá cùng tăng,
  equity giữ nguyên nhưng MM tăng đến 8 khi giá là 76 và 124.
  Phải đóng tại đó. Không dùng giá cuối đoạn để khớp ngược.
- 96 tổ hợp Python/Rust, đảo cột, OHLC/OLHC, gap 23–26 và râu
  0, 2, 5. Phạm vi portfolio conditional V4, closeout V1, miễn phí,
  không funding. Hai path là hai kịch bản mô phỏng đồng bộ.

<a id="ag403-correction"></a>
### AG403 · Hai vị thế có thật khi chốt funding

[Ca độc lập](../tests/q12116/test_hedge_correction_after_cover.py)
· [Receipt](ag_cases/verification-hedge-403.json).

Lần thứ ba của AG phân biệt đúng định danh nguồn nhưng Actor chỉ
ghi nhận callback. Phiếu kiểm cả hai phía cần thực sự mở Short.
Dùng chung tài khoản và mã, Long 10 tại 100 và Short 6 tại 110.
Hai bill gốc lần lượt −10 và +6. Mua lại 2 hoặc 6 tại 75 trong
phút sau, rồi sửa riêng một bill về 0 hoặc 2% ở giây 55. Tính
delta từ lượng tại fixing. Kể cả sau khi đóng hẳn Short, delta của
Short phải là −6 hoặc +6, của Long là +10 hoặc −10. Đối chiếu
opening operation, phí 3 × 2 và cash = 1000 − 6 − 10 + 6 + 35 ×
lượng mua lại + delta. Kiểm receipt C4 + 40, đối soát posting và
so sánh kết quả phiên liên tục với restore từ C3 + 25 bằng helper
cover_one_shot_and_restore. Hai feedback và 16 ID mỗi vai trò.

<a id="ag431-440-installed"></a>
### AG431–440 và AG403/406 lần ba · Đối chiếu local

[Phiếu](QUANTBT_AG_ROLLING_R431_R440_VI.md) · [Kiểm độc lập](ag_cases/reconcile_431_440.py)
· [Biên nhận](ag_cases/verification-431-440.json). Trên e2d27fc cả
hai vai trò lặp lại đúng 274 ID và 23 lượt kiểm lại trên a535935.
Kiểm 228 dòng từ tham số đầu vào, thử bỏ một trường mỗi dòng.
AG433 chuẩn hóa chuỗi số của clock khi đối chiếu với số nguyên.
AG403 xác minh bill Long và [ca riêng hai phía](#ag403-correction).
AG406 xác nhận ba mã từ chối tách biệt. Các nguồn lưu thêm hậu tố
_attempt_003 cho lần ba, thu hẹp một số mô tả sau khi so AST thân tệp.

Giữ giới hạn về receipt AG431/433/435 và thứ tự giao dịch đồng thời
AG436. AG437 tổng phí được phân bổ khi đủ hai package là 5. AG439
có [oracle riêng](#ag439-frontier). AG440 là reader, ba nhãn h50,
h100 và h150 chưa thay đổi cutoff. Không coi là ba lịch sử khác nhau.

**AG438 có lỗi dù test ban đầu xanh.** Ca thiếu dòng cho phép cả ba
kết quả. Mã đầu thiếu bar làm lịch rút xuống ba mốc. Đổi mã đứng
đầu thì lệnh thoát ở mã có giá trở lại. Kiểm mới định lượng bằng
NAV, vị thế và turnover. MAC xử lý lịch suy ra của native_portfolio
trước khi nghiệm thu, giữ lịch truyền trực tiếp và route khác.

<a id="ag451-455"></a>
### AG451–455 · Phiếu kiểm tiếp sau AG450

[Phiếu](QUANTBT_AG_ROLLING_R451_R455_VI.md). Trên baseline AG,
tách lỗi mất mốc giá của AG438 khỏi sai khác mới. OMA kiểm cancel và
REPLACE cạnh tranh depth, Q121 đối chiếu correction theo lượng
đã chốt, MAC kiểm funding và reserve trên hai market. Cần niêm
phong từng lượt, đối chứng lỗi và kiểm độc lập trước nghiệm thu.

<a id="ag438-clock"></a>
### AG438 · Lịch của portfolio khi thiếu dòng

[Ca hai mã](../tests/q12116/test_portfolio_missing_clock.py)
· [Ca ba mã](../tests/q12116/test_portfolio_sparse_union.py)
· [Bằng chứng source](ag_cases/verification-calendar-438-source.json)
· [Cách chuyển đổi](../docs/portfolio_engine_v3.md#close-targets-on-different-calendars).

A thiếu t2. B có thể thoát tại 100 ở t2 trước khi giá về 60.
Trên e2d27fc, 12/72 ca mỗi bản cài mất cơ hội thoát và NAV giảm
từ 1.000 về 960. Lịch suy ra của native_portfolio nay hợp các
mốc close có nhãn của các mã đã chọn. B thoát tại t2, A giữ
vị thế tới t3. Turnover lần lượt 0, 200, 100, 100. Khi người dùng
loại t2 bằng lịch tường minh, turnover là 0, 200, 160 và NAV 960.

Kiểm source 182/182 gồm 72 ca trên, 24 ca ba mã với sáu hoán vị
và 86 ca P07. Không suy diễn cho WFO, lịch ngoài danh sách được
chọn hoặc backend khác. Cổng installed cần cả hai vai trò, cùng
ELF và từng byte package khớp source trên patch đã ghim.

<a id="ag441-445-packets"></a>
### AG441–445 và AG431/433/435 lần hai · Đối chiếu bản ghi

[Phiếu](QUANTBT_AG_ROLLING_R441_R450_VI.md)
· [Intake](ag_cases/baseline-441-445.json)
· [Chi tiết tám lượt](ag_cases/baseline-review-431-445.json)
· [Kiểm giao dịch](ag_cases/reconcile_441_443.py)
· [Kiểm callback và restore](ag_cases/reconcile_444_445.py).

Trên a535935, AG441–445 có 227 ID mỗi vai trò, 211 mới và 16 hồi
quy. Ba lần kiểm lại có 91 ID, không cộng vào số ca mới. Hai tệp
quan sát của từng lượt khớp hash. Trong 318 ID, có 280 chuỗi được
dựng lại trên từng tệp. Phần còn lại gồm guard và ca đối chứng,
không đếm như chuỗi tiền đã tái lập.

- AG431/433/435 có 12, 16 và 48 chuỗi. Kiểm số dư khóa theo
  receipt, thứ tự ACK và fill, điều chỉnh phí và tiền giữ lại.
- AG441/442/443 có 48, 60 và 48 chuỗi. Kiểm cạnh tranh FOK/IOC
  ở depth 2–4, thanh lý theo owner sát ngưỡng và trailing sau
  đảo chiều. Bắt đột biến phí 1/256.
- AG444 có 24 chuỗi. Session Rust được gọi trực tiếp nên bộ đếm
  public bằng 0. V4 hủy phần còn lại trước khớp bar 5, V5 nhận
  cancel sau khớp và báo mã 3. Kiểm alias first và stop. Ca
  không gửi cancel là đối chứng.
- AG445 có 24 chuỗi. 10 lot còn 4, PnL −202. Hai lot retry cùng
  lần còn cash 92. Tách thành hai lượt ở hai phút còn 90 do phí
  tăng 2. Kiểm callback trước receipt, từng fill và cả batch.
  Các phép dịch ±1 ns này không chứng minh thứ tự giữa retry và
  lệnh sau trong mọi agenda.

<a id="primus-s4"></a>
### S4 · Phân biệt áp lực RAM của slot với thu hồi trang toàn máy

Bobby duyệt tiếp [S1–S3](#primus-s123). Chỉ mở thêm đường nhận
quick và probe khi PSI full 10 giây từ 10% và có bằng chứng
memory.high cục bộ. Cần kiểm bộ đếm toàn máy, ngân sách 27 GiB,
OOM, PID, FIFO và lần nhận slot thật. Giữ launcher, giới hạn từng
slot, tiến trình đang chạy và hàng chờ. Bằng chứng và hướng dẫn
host lưu tại upgrade/local/primus-build-s4.

**Đã áp dụng S4 trên máy Bobby ngày 21/12/2026.**
[Biên nhận](ag_cases/primus_s4/receipt.json)
· [Thay đổi helper](ag_cases/primus_s4/pressure.patch)
· [Kiểm policy](ag_cases/primus_s4/review_policy.py).
Phần dưới thay quy tắc chờ tuyệt đối của S1–S3 khi PSI full 10 giây
từ 10%. Cách gọi giữ nguyên. Chỉ launcher đã cài được cấp slot.

- Chỉ xét quick và probe. Phải còn ít nhất 2 GiB dưới dự toán trần
  sau khi tính cả việc mới, ở cả hai lần đo trước và sau 500 ms.
- Giữ tập slice có việc ổn định. Không nhận khi có tín hiệu OOM,
  thu hồi trang toàn máy qua direct reclaim hay kswapd, direct
  throttle, allocstall, tăng lần chạm trần cứng hoặc thiếu mẫu.
- Cùng một slice phải tăng bộ đếm memory.high và có thời gian
  full tăng ít nhất 50 ms, đồng thời ít nhất bằng mức tăng full
  của host. Không cộng chồng hai slot. Đây là kiểm theo mẫu ngắn,
  không bảo đảm tải ngoài sẽ giữ nguyên hoặc loại trừ mọi áp lực.
- Chạy lại 14 ca bằng Python hệ thống với -IB và review_policy.py
  trên đúng SHA256 của helper. pressure.patch được đối chiếu trên
  bản sao S1–S3, không áp trực tiếp cho tệp hệ thống. Bản gốc do
  quản trị giữ tại /var/backups/primus-build-before-s4-20261221.
  Khi đã duyệt hoàn tác, kiểm hash hai bản, thay nguyên tử riêng
  helper root 0644 dưới khóa cấp phát, rồi kiểm PID và hash.

<a id="ag441-445-installed"></a>
### AG441–445 và AG431/433/435 lần hai · Installed e2d27fc

[Đối chiếu 258 ID](ag_cases/verification-441-443.json)
· [60 ID](ag_cases/verification-444-445.json)
· [Oracle](#ag441-445-packets).

Mỗi bản cài chạy lại đủ 318 ID, gồm 227 ID AG441–445 và 91 ID
kiểm lại. Không nhân đôi số ca theo số vai trò. Kiểm nguồn
import, ELF, JUnit, khớp các quan sát với a535935, dựng lại 280
chuỗi kinh tế và nhận diện 280 đột biến trên mỗi bản. Sửa mô tả
tám script khi lưu, kiểm AST thân tệp và toàn bộ 410 hash nguồn.

AG444–445 dừng ở lần đầu do lệnh kiểm core2.sha256 chạy tại
worktree chứa thay đổi AG438. Giữ log lỗi trước pytest. Lần sau
kiểm tại cây e2d27fc sở hữu manifest và xác minh lại đúng các
đầu vào gốc. Không tính kết quả này cho bản sửa lịch portfolio.

<a id="ag446-450-intake"></a>
### AG446–450 · Kiểm bàn giao sau S4

[Phiếu](QUANTBT_AG_ROLLING_R441_R450_VI.md)
· [Biên nhận](ag_cases/baseline-446-450.json). AG chạy 187 ID
mỗi bản a535935, gồm 174 mới và 13 hồi quy. Kiểm hash, cặp bản
ghi, coverage, mã ca và cleanup. AG446 có 54 tổ hợp chính, gồm
hai lượng khớp, ba giờ, ba mức funding và ba mức vốn. Không
nhân đôi theo thứ tự market vì reverse phụ thuộc gap và giờ.

36 lần báo lỗi ban đầu đều gặp target ở t11 hoặc t13 trong khi
lịch native của fixture ghim t12. Dời cả decision_times và target
cùng nhau, giữ hai ca thiếu đồng bộ là đối chứng âm. Đã tính lại
54 tổ hợp trên cả hai tệp. Sau funding, cash trừ IM của vị thế đầu
còn 200, 201 hoặc 202. Lệnh thứ hai cần 200 IM và 1 phí. Chỉ hai
mức cuối cho phép khớp, kể cả khi client chưa thấy bill đến t22.
Không suy ra kết quả cho ứng viên mới từ cặp a535935.

<a id="ag456-465"></a>
### AG456–465 · Hai lô kiểm liên tiếp

[Phiếu](QUANTBT_AG_ROLLING_R456_R465_VI.md). Q121 giữ matcher và
ledger, OMA giữ BAR1M, margin và lifecycle, RI đọc outcome theo
receipt. Kiểm từng lần tiêu thụ depth, phí, reserve và tồn kho
khi cắt giữa hai sự kiện. Xác minh riêng bằng chứng trên baseline
AG và replay của Codex. Giữ nguyên giới hạn triển khai S4.

<a id="ag446-455-installed"></a>
### AG446–455 · Phân biệt xác nhận replay và tính đúng của ledger

[Receipt 446–450](ag_cases/verification-446-450.json)
· [Intake 451–455](ag_cases/baseline-451-455.json)
· [Receipt 451–455](ag_cases/verification-451-455.json)
· [Phép kiểm](ag_cases/reconcile_446_455.py).
Đối chiếu nguồn, JUnit, ELF và từng quan sát với a535935. Hai vai trò
e2d27fc đều chạy đủ 335 ID, 312 mới và 23 hồi quy. Kiểm độc lập 290
hàng có trường got mỗi vai trò, bắt 290 đột biến. Các script lưu trữ
đổi mô tả sau khi kiểm AST. Xác minh hash và cú pháp 420 tệp.

- Q121 kiểm 162 hàng AG446–450 về vốn IOC, phí trên hai lần
  khớp, funding chốt trên 7 lot, rebate sau nghĩa vụ và quyền đóng
  của từng chủ sở hữu. Thời điểm được bán tiếp khi đủ rebate
  là t7 với quote và t9 với depth do hàng chờ bên ngoài.
- AG451 có 16 ca đủ ngày, 2 đối chứng rỗng và **4 lần tái hiện
  lỗi AG438**. Khi thiếu dòng, lịch bị rút từ 5 xuống 3 ngày,
  khiến NAV đổi thành 920 hoặc 1.040. H2 lưu triệu chứng lịch sử.
  Không sử dụng H2 để chứng nhận runtime sau sửa.
- AG452 đối chiếu lượng đã khớp và phần hủy. Trường expected_covers
  do fixture dự đoán. assert_cover_ledger kiểm trực tiếp fill, phí,
  vị thế, cash và report trên runtime. AG453, 454, 455 kiểm lần lượt
  FOK với tồn còn lại, correction qua 0 và IM khi phí mỗi fill là 2.
- Phạm vi giữ riêng từng clock, profile và artifact. Không kết luận
  các route ngoài ma trận hoặc parity live.

<a id="ag451-daily"></a>
### AG451 · Kiểm sửa lịch giao dịch MAC trên source

[Hồi quy](../tests/q12116/test_portfolio_sparse_daily_exits.py)
· [Biên nhận](ag_cases/verification-ag451-source.json).
Chốt năm ngày và ba exit trên các ngày khác nhau. Dù A vắng ngày
B và C thoát, về sau B và C cùng giá 60 hay 120 thì NAV vẫn là
1.000. Kiểm riêng từng vị thế và turnover 0, 300, 100, 100, 100.
Sáu thứ tự mã, hai múi giờ, hai cặp giá và direct hoặc prepared.
Mỗi ca so lịch suy ra với lịch truyền rõ trên cùng dữ liệu thưa.
48 ca mới đạt trên source đã sửa ở 45d90c5. Không thay đầu vào của
lượt installed AG438 đã xếp hàng. Khi có cặp wheel mới cần chạy
thêm file này trên đúng hai vai trò.

<a id="ag466-475"></a>
### AG466–475 · Tách thời điểm đặt, khớp và ghi nhận

[Phiếu AG466–475](QUANTBT_AG_ROLLING_R466_R475_VI.md) tiếp nối
AG456–465 trên a535935. AG bàn giao từng ID. Codex kiểm độc lập
trên hai vai trò installed, tách đối chứng lỗi cũ với ca xác minh
sửa lỗi. Chỉ nhận khi khớp manifest, test ID, oracle, clock và
cleanup. Giữ riêng guard và tổ hợp ngoài capability.

<a id="ag436-440-repeat"></a>
### AG436, AG438 và AG440 · Nghiệm thu lần nộp thứ hai

[Biên nhận](ag_cases/verification-retest-436-440.json) và
[oracle](ag_cases/reconcile_retest_436_440.py). Hai bản cài e2d27fc
khớp đủ ID và workload của a535935. Mỗi vai trò có 22 + 30 + 15
test, tính lại độc lập 12 + 22 + 8 dòng có got, kiểm biến đổi âm.
59 nhãn new và 8 regression của AG có chồng lặp với lần đầu.

- AG436 ghi chính xác số dư tại t10 khi lệnh mua đứng trước bán
  trong nguồn. Với phí base 1 còn 0 base. Mua ở t11 không thể tài
  trợ phí ngược thời gian. Từ chối correction giữ nguyên sale đã ghi.
- AG438 giá A thiếu tại mốc B muốn thoát. B thoát khi tỷ trọng A
  là 0,1999 và bị giữ khi A cần 2 lot ở 0,2 hay 0,2001. Bốn kết
  quả INNER_JOIN_LEN_3 khi bỏ hẳn hàng là bằng chứng lỗi lịch cũ.
  Lượt xác nhận wheel đã sửa dùng gói AG438 và AG451 riêng.
- AG440 kiểm reader trên clock cố định, qua deepcopy và pickle.
  Từ chối receipt 24 trước available 25. Tại 25 và 26 giữ net
  1.588 sau phí, tách funding −17 và không thực thi lại lúc báo cáo.

<a id="ag456-460-installed"></a>
### AG456–460 · Đối chiếu khớp và ví e2d27fc

[Biên nhận](ag_cases/verification-456-460.json) và
[phép tính theo đầu vào](ag_cases/reconcile_456_460.py).
Khớp 116 ID và workload từng vai trò với a535935, gồm 106 new
và 10 regression theo AG. Có 96 dòng tính lại độc lập mỗi vai trò,
20 ID còn lại là hồi quy và kiểm âm. Giữ lần direct v1 lỗi AG460,
dùng v2 theo manifest.

| ID | ID mỗi bản | Kết luận tại fixture |
|---|---:|---|
| AG456 | 28 | Open 84 sau gap, High 84 chưa bán. High 85 hoặc 86 chỉ bán hai lot tại 85. |
| AG457 | 16 | 303 trả được hai lot có phí, còn 100. 304 trả được ba lot khi depth đủ. FOK thiếu depth giữ nguyên quyền IOC kế tiếp. |
| AG458 | 16 | Sau clip đầu, vượt đỉnh cũ không khôi phục lượng đã thoát. Hai phía cho NAV 20.043 hoặc 20.082. |
| AG459 | 28 | Hủy trước khi cưỡng chế 3 hoặc 7 lot. Còn 194 hoặc 58 cash sau hai khoản phí. TP cũ không khớp lại. |
| AG460 | 28 | Hai khoản rebate tại 5 và 11, IOC tại 3, 6 hoặc 12, checkpoint 4 hoặc 6. Định giá BTC 100, ETH 2 và token phí 7. |

Mốc AG460 lấy từ mã đã chạy và receipt. Mô tả gốc ghi nhầm mốc
thứ hai là 10 và có cut 11. Đã yêu cầu AG bổ sung tie tại 5 và 11.
Không suy rộng thứ tự khi trùng mốc từ bằng chứng hiện tại.
Direct v1 có bốn ca đỏ ở arrival 11 với 0 hoặc 1 token và cut
4 hoặc 6. V2 sửa oracle về t11 và dời IOC từ 11 sang 12. Đây là
ca khác. Vẫn phải xác minh ưu tiên trùng mốc trên chính t11.

<a id="stop-retouch"></a>
### BAR1M · Kiểm riêng giá mở sau khi stop đã kích hoạt

[48 ca Codex](../tests/q12116/test_stop_limit_open_retouch.py)
và [biên nhận](ag_cases/verification-open-retouch.json).
Lệnh mua 3 tại 88 dùng hết volume phút đầu, kích hoạt stop-limit bán
85. Phút sau mở 84, 85 hay 86, Low 80, High 86 hoặc 103 và đóng 86
theo hai path. Open 84 chỉ khớp lúc hồi lên 85. Open 85 và 86 giữ
giá mở. Dù chạm lại, chỉ bán 2, còn 1 base. Cash lần lượt là
19.906, 19.906 và 19.908. Ở mark 100, NAV bằng cash cộng 100.
Hai feedback và restore tại C4+19 hoặc C4+20 giữ nguyên trace, receipt
và tài khoản. Áp dụng cho volume và đường giá đã khai báo.

<a id="ag461-464-installed"></a>
### AG461–464 · Kiểm lại từng giới hạn của fixture

[Biên nhận hai wheel](ag_cases/verification-461-464.json),
[queue và touch](ag_cases/reconcile_queue_touch.py),
[phí và đáo hạn](ag_cases/reconcile_461_465.py).
Trên e2d27fc tái hiện đủ 101 ID mỗi vai trò, 93 new và 8 regression
theo AG. So 56 dòng kết quả, 20 phân bổ queue và 14 nhãn touch với
dự đoán riêng. Phân bổ và nhãn được kiểm qua assertion trong fixture.
Chúng không thay cho bản xuất ledger đầy đủ.

- AG461 giữ print mới sau reset, bỏ print cũ cùng receipt và loại
  trade trùng. Khi sửa hoặc hủy, peer nhận 2 ở 28 rồi 1 ở 29.
  Direct v1 bỏ sót lot cuối trong dự đoán, v2 đã sửa.
- AG462 giữ phí 3 của fill đầu, tick mới 5 loại giá 101. Tại 8
  cancel-all đi trước amend. Hai ma trận giá mới và amend chạy
  riêng. Đã giao lại tổ hợp sửa giá trên phần còn sau partial.
- AG463 v2 bỏ dịch thời gian hai lần của v1. Giá mark sau touch
  40, 100 hoặc 160 không đổi fill trước đó. Khi thiếu mark hoặc FX,
  cover bị hủy. Helper dịch 10 giây. Đã giao lại biên ±1 ns.
- AG464 hai horizon 29 và 35. Khi nhận đủ expiry và FX, tài khoản
  ghi 112 × 3 − 1 − 100 × 2 = 135. Funding −18 theo hai lần quy đổi.
  Đã yêu cầu thay đổi riêng receipt correction, hiện cố định ở 15.

<a id="ag476-485"></a>
### AG476–485 · Quyền dùng vốn và thanh khoản tại biên

[Phiếu](QUANTBT_AG_ROLLING_R476_R485_VI.md) nối sau AG475. AG
kiểm từng ID trên a535935. Codex kiểm lại trên hai bản cài, ghim
hash từng lần nộp, đối chiếu report với phép tính từ đầu vào và
giữ các lần thất bại. Tách phần bằng chứng lịch sử với bản sửa.

<a id="ag460-465-second"></a>
### AG460, AG462, AG464 và AG465 · Bốn lần nộp bổ sung

[Oracle độc lập](ag_cases/reconcile_revision_460_465.py) và
[biên nhận](ag_cases/verification-460-465-second.json).
Hai vai trò e2d27fc lặp lại 163 ID của a535935, 144 dòng có kết quả
định lượng được tính lại. Giữ riêng các lần đỏ và nguyên nhân.

- AG460 chạy ở 4, 5, 6, 10, 11 và 12, restore tại 11. Theo
  [BoundaryFirstV1](../rust/crates/quantbt-engine/src/session/causal_clock.rs#L153)
  và [phân pha](../rust/crates/quantbt-engine/src/orders/execution_v1/types.rs#L782),
  admission không thể tiêu rebate do print cùng timestamp. Khi đủ
  tiền, print đã lên lịch được ghi trước match của IOC tại hai mốc
  trùng trong fixture. Ba ca đỏ lần đầu đã suy thứ tự fill từ thứ tự
  admission. Đối chiếu riêng bốn ví, trace và NAV trên bản sửa oracle.
- AG462 sửa giá sau partial. Tại 7, giá 100 được nhận, giữ 206.
  Giá 101 bị chặn bởi post-only. Tại 8, cancel-all hoàn hết reserve
  trước amend. Alias vẫn đi kèm revision định nghĩa trong fixture.
- AG464 đổi độc lập receipt expiry và correction. Ledger giữ 1.335
  và 1.104. Alpha chỉ báo net 135 ở max(29, expiry, correction).
  Kiểm cả ID còn chờ và phép đếm khi beta đóng tại 33.
- AG465 TP khớp 1 trên 4 làm hủy SL theo hợp đồng OCO của fixture.
  Khi FOK thay 3 lot chỉ có depth 2, TP cũ còn 3 và khớp khi giá
  quay lại như nhánh đối chứng. Depth 3 hoặc 4 khớp lệnh thay thế.
  Kiểm hai phía, V4/V5 và Python/Rust. Không suy rộng sang mọi
  bracket hay hành vi venue.

<a id="ag465-470-installed"></a>
### AG465–470 · OCO, placement, sửa lệnh và BAR1M

[Biên nhận](ag_cases/verification-465-470.json) và
[oracle](ag_cases/reconcile_465_470.py). 238 ID trên mỗi bản cài
e2d27fc khớp a535935. Đối chiếu 205 dòng từ tham số, bao gồm nhãn
và chuỗi dự kiến đã được test kiểm. AG465 dùng source direct v3
được lưu trong manifest e0bfb5e3ce372699, tách lần nộp thứ hai.

| ID | Mỗi vai trò | Điều đã kiểm |
|---|---:|---|
| AG465 | 54 | Giữ 3 lot ở TP cũ khi FOK thiếu 1. Lần hai kiểm thêm bar hồi giá. |
| AG466 | 36 | Entry cải thiện 2 tick, exit đầu theo path. Wick TP trước entry không bán ngược thời gian. |
| AG467 | 39 | Guard last/index/mark tại ±1 ns. Tách khỏi 8 ca engine so stop mới với stop đang làm việc. |
| AG468 | 32 | Thời điểm retry và cancel phụ thuộc nơi nhận ACK. FOK tranh 3 lot chạy trên fixture riêng. |
| AG469 | 57 | 5 ca controller kiểm state khi amend. 48 ca engine kiểm disable và widen quanh ngưỡng trigger, tách khỏi 4 guard và hồi quy. |
| AG470 | 20 | GTC 4 + 4 trên ba phút. Bốn ca số dư base đầu kỳ bị chặn. Khi đã mua 5 trong phiên, tổng bán là 5 theo cả hai feedback. |

Không suy rộng việc kết hợp chase và FOK trong cùng session, hay
quyền sửa số lượng trên mọi route từ controller thụ động.

<a id="ag471-475-installed"></a>
### AG471–475 và AG463 lần hai · Kiểm thời điểm tài khoản

[Oracle](ag_cases/reconcile_471_475.py) và
[biên nhận](ag_cases/verification-471-475-touch.json).
Trên mỗi vai trò e2d27fc, 158 ID AG471–475 và 33 ID của AG463.002
khớp workload a535935. Kiểm riêng 158 dòng bằng phép tính từ đầu vào,
bao gồm nhãn và chuỗi đã được fixture đối chiếu với engine.

| ID | Mỗi vai trò | Phạm vi |
|---|---:|---|
| AG471 | 33 | Sau reset, chỉ book có quyền khớp tiêu 100 và phí 1. Đảo thứ tự nguồn giữ NAV 100. |
| AG472 | 28 | Phân biệt ngưỡng 308 và 409 sau đổi phí, trước và sau amend. Tại 509 peer nhận lot, 510 và 511 lệnh cũ nhận. |
| AG473 | 36 | Cùng tích mark × FX vẫn có thể khác UPL. Cần cả hai nguồn tại admission và khi khớp. |
| AG474 | 38 | Sau partial, chênh lệch vốn trên MM là −448 × offset / 2^56. Chỉ giá trị dương sống sót. Native kiểm riêng phân bổ phần còn lại với depth 1 và 80. |
| AG475 | 23 | Fixing giữ 3 và 2 lot của hai owner. Correction vẫn phân bổ 6 và 4 có dấu dù owner đầu đã flat. |
| AG463.002 | 33 | Cả hai feedback, kiểm timestamp thực ở mốc 196 giây và ±1 ns. Kiểm thêm mark tương lai, hồi quy và guard. |

Trên đường BAR1M này [thứ tự đã công bố](../docs/ohlcv_execution.md#L932)
và [StepOrder](../rust/crates/quantbt-engine/src/account/carry/orders/modeled_path_suffix.rs#L74)
đặt touch trước cập nhật risk cùng cursor. Điểm cũ hết hạn đúng
lúc chạm không còn dùng được. Khi điểm cũ đã hết hạn, nguồn mới đến
sớm 1 ns cho phép khớp. Đến đúng lúc hoặc muộn 1 ns đều không khớp.
Đổi effective_to trong fixture dịch lưới cả hai nguồn, trì hoãn
riêng nguồn được kiểm. Tại đúng biên, cả hai điểm cũ đều hết hạn.
Không quy lỗi cho riêng một nguồn từ nhãn ca này. Lần đỏ v3 gán
nhầm lý do hủy khi phải định giá lại phần SELL chờ.

#### Kiểm khả năng phát hiện sai lệch

[Script](ag_cases/check_controls_460_475.py) và
[kết quả](ag_cases/verification-controls-460-475.json). Chạy Python
với -IB, truyền lần lượt bốn thư mục dưới .maturin của worktree
causal-execution-conformance gồm codex-ag460-465-retake,
codex-ag465-470, codex-ag471-475 và codex-ag463-clock.
Đọc lại hash từng workload. Đổi từng dòng trong bộ nhớ và gán
kỳ vọng theo giá trị đã đổi. 507/507 biến đổi bị phát hiện trên 56 tên
trường. Bộ gốc đạt trước và sau mỗi lô, không ghi lại packet AG.
Đây là phép kiểm bộ đọc và oracle. Không cộng vào số lần chạy engine.
Giữ lỗi import của lần gọi script đầu, đã sửa đường dẫn module khi
chạy isolated. Không có scratch phải xóa ở bước này.

<a id="ag486-495"></a>
### AG486–495 · Ai được dùng phần khối lượng và tiền còn lại

[Phiếu AG](QUANTBT_AG_ROLLING_R486_R495_VI.md) nối AG485. Chốt
từng ID bằng phép tính độc lập cho queue, vị thế, phí và nghĩa vụ
qua thay đổi trạng thái. So hai bản cài và kiểm clock trước, sau
restore. Giữ guard và ca lỗi riêng. AG kiểm a535935, Codex nhận
lại từng ID và xác minh trên đúng ứng viên trước khi nâng phạm vi.

<a id="ag476-485-installed"></a>
### AG476–485 · Đồng hồ khớp, tài sản giữ lại và báo cáo

[Biên nhận](ag_cases/verification-476-485.json),
[kiểm độc lập](ag_cases/reconcile_476_485.py),
[đối chứng âm](ag_cases/check_controls_476_485.py) và
[kết quả](ag_cases/verification-controls-476-485.json). Đã kiểm nguồn,
manifest, JUnit, origin, ELF và toàn bộ hàng theo test ID trên direct
và rebuilt e2d27fc. Dữ liệu đo khớp a535935. 342 ID mỗi vai trò gồm
321 nhãn mới và 21 hồi quy. Không quy đổi số ID thành số hành vi mới.

| Vòng | ID | Kết luận và giới hạn |
|---|---:|---|
| AG476 | 64 | Sau partial bar 2, V4 cho IOC nhận 1 lot nếu FOK thiếu depth tại Open bar 3. V5 xét wick trước close ingress. Đối chứng native có 4 lot trong limit. |
| AG477 | 60 | Retry sau gap và maintenance qua 7 route. IOC gửi t6/9/12 tới t8/11/14. Cả ba đều lỡ quote, chưa kiểm tranh depth đúng mốc trong lô này. |
| AG478 | 34 | Tách entitlement 5 lot khỏi hai clip khi mở lại sau halt. Dời receipt không đổi bill. |
| AG479 | 27 | Giảm rồi tăng khi revision chưa xong hoặc lệnh đã đóng. Số dư và quyền đóng tách theo owner. |
| AG480 | 23 | Maker premium 160 được nhận tại t25, 161 làm xấu deficit. Ở t24 còn pending SELL nên dùng guard khác. |
| AG481 | 23 | Với FX 2 và depth 0, NAV 16 dưới MM 16,2. Thêm một lot thì NAV 18 vượt MM 14,58. Kiểm đủ chuỗi receipt tại seal +21 ns kể cả các view trung gian. |
| AG482 | 30 | Replay phân bổ funding hai phía. So hai IOC với trailing chỉ trên long trong lần AG nộp. Sửa submit latency 2 ns để đến quote. |
| AG483 | 26 | Dùng lại reserve trước receipt. Nhánh thử vượt 1 lot dùng FOK với bid 9 lot. |
| AG484 | 37 | FOK thất bại tương đương bỏ lệnh về fee volume. Khi đủ sức mua thêm một lot, lệnh tăng size nhường ưu tiên. |
| AG485 | 18 | Hai claim đối dấu theo receipt và FX. Net 135 và −106 theo fixture hedged expiry, không định giá lại hợp đồng sàn. |

323 hàng có got được đối chiếu theo đầu vào và kỳ vọng cố định của
fixture, 5 hàng kiểm lỗi, 14 hàng chỉ có nhãn phát hiện mutation.
Đổi cùng lúc từng trường đo và kỳ vọng trên bản sao, từ chối 1.100
trường hợp, không tính vào lượt chạy engine. Lần đầu oracle Codex
gộp hai reason của AG480. Đã tách theo risk.rs và pool_admission.rs,
giữ bản trước sửa ở codex-ag476-480. AG476, AG481, AG482 lưu direct
v1 đỏ lần lượt 24, 11 và 2 tại attempt-001. Với AG481, nhân FX cho
NAV và phân biệt view trung gian với view cuối. Hai vòng kia đã
thay thời điểm gửi lệnh, cần giữ kiểm chứng đầu vào ban đầu riêng.

<a id="ag476-483-arrival"></a>
### AG476, 477, 482, 483 · Tái kiểm thời điểm gửi và đến

[Biên nhận riêng](ag_cases/verification-arrival-476-483.json) trên
e2d27fc, ELF 96d246d8. 102 ID mỗi vai trò. Một số đầu vào trùng ca
AG đã chạy, không cộng vào số cấu hình kinh tế độc nhất.

- [54 ca giữ mốc gửi ban đầu](../tests/q12116/test_first_wick_and_quote_arrival.py).
  Khi gửi ngay ở bar 2 chỉ có 1 lot, FOK 3 lot không lấy depth.
  V4 cho peer IOC khớp tại Open trước wick, V5 khớp lệnh cũ tại
  wick trước close ingress. Python và Rust cùng kết quả về fill,
  phí, vị thế và NAV. Ở hợp đồng quote tuổi tối đa 0, độ trễ 2 ns,
  gửi sớm 0 hoặc 1 ns vẫn đến trễ, không có fill hay số tiền funding.
  Gửi sớm 2 ns mới khớp cả ba, bill −5 hoặc −3 theo fixing.
- [48 ca kiểm độc lập](../tests/q12116/test_exit_arrival_funding_and_holds.py).
  Giữ trail chưa trigger. IOC thực đến t9 hoặc t12 khớp 1 lot, lệch
  1 ns ở cả hai phía không khớp. Tách kiểm tra này khỏi trường hợp
  hai lệnh cùng đủ điều kiện tranh một print. Tách exit 5 lot thành
  hai IOC, clip đầu 1, 2 hoặc 4. Fixing t8 dùng đủ 5 lot, t9 dùng
  phần dư. Cả hai phía có đúng fill, NAV và một bill qua restore.
  Sau cancel, shrink hoặc amend bị từ chối, IOC đủ tiền có thể lấy
  3 lot ở book mỏng, FOK thiếu depth không lấy gì. Yêu cầu vượt
  inventory 1 lot không khớp ở profile này, cả trước khi client
  nhận ACK. So ví khả dụng, phần giữ lại và NAV sau cold restore.
- Lỗi lập thư mục receipts của lượt đầu xảy ra trước pytest, giữ log.
  Không có lỗi runtime tái hiện trong hai lô bổ sung. Đây là kiểm
  theo hợp đồng giả lập, chưa chứng nhận khớp lệnh thật trên sàn.

<a id="ag496-505"></a>
### AG496–505 · Chạm giá, độ mới của book và hạn mức của lệnh con

[Phiếu AG](QUANTBT_AG_ROLLING_R496_R505_VI.md) nối AG495. Chốt
từng ID bằng phép tính độc lập cho queue, vị thế, phí và nghĩa vụ
qua thay đổi trạng thái. So hai bản cài và kiểm clock trước, sau
restore. Giữ guard và ca lỗi riêng. AG kiểm a535935, Codex nhận
lại từng ID và xác minh trên đúng ứng viên trước khi nâng phạm vi.

<a id="ag489-490-reject"></a>
### AG489–490 · Đối chứng quyền sửa bracket và cập nhật trailing

[Test](../tests/q12116/test_owned_reject_and_trailing_defaults.py)
và [biên nhận](ag_cases/verification-owned-489-490.json). e2d27fc
đạt 72 ID mỗi wheel. 24 ca V4/V5 Python và Rust kiểm sau partial
TP, cả long và short. Sai owner nhận 11. Thêm parent dùng policy cũ
nhận 12 cho parent và hai lệnh con. Ca hợp lệ khép 5 lot của A,
giữ riêng 2 lot của B. Dùng action và ID để xác minh command,
đối chiếu phí, vị thế và lifecycle. Không suy ra nguyên nhân từ
danh sách reject_rows trống trong gói AG489.

48 ca intrabar reference, Numba và Rust. Khi không có stop trước đó,
NaN, −1 và 0 bỏ qua cập nhật. Khoảng cách 2 lấy Close 105 làm mốc
cho stop long 103. Bước 0 cho phép 1,5 lot, bước 1 nhận 1 lot. Hai
giả định ban đầu của AG490 về ValueError không thuộc profile này.
Xem [cách đọc report](../docs/ohlcv_execution.md#amending-a-v4-or-v5-owned-bracket)
và [cấu hình](../docs/fast_intrabar.md).

Giữ cả hai lần kiểm sai của Codex. Lần 1 có 20 lỗi mỗi vai trò do
đòi một mã chung và cùng tên sự kiện sửa policy nội bộ. Python và
Rust có cách ghi nhận sự kiện amend khác nhau. Lần 2 có 8 lỗi do
đọc theo số dòng đầu vào khi bảng đã chèn lệnh con. Lần 3 đối chiếu
trên trường công khai theo đúng lệnh. Không thay đổi input hay engine.

<a id="ag486-495-controls"></a>
#### AG486–495 · Kiểm chứng từng trường và chạy lại AG491–492

[Đầu bài](QUANTBT_AG_ROLLING_R486_R495_VI.md),
[đối soát](ag_cases/reconcile_486_495.py),
[phép thử âm](ag_cases/check_controls_486_495.py) và
[biên nhận](ag_cases/verification-controls-486-495.json).
327 ID trên a535935, gồm 303 mới theo nhãn bàn giao và 24 hồi quy.
Dựng lại các trường đã xuất từ input và điều kiện cố định của fixture.
Thay từng trường đo và chép cả thay đổi vào đáp án. Phát hiện 6.968
trên 6.968 lần sửa. Đây là thử độ nhạy của bộ đối soát. Trường
không xuất được kiểm riêng nếu có căn cứ, như mã từ chối AG489.
Không dùng tổng phép thử âm để cộng vào số lần chạy engine.

[Chạy lại AG491–492](ag_cases/verification-491-492.json) trên
e2d27fc, 78/78 mỗi wheel, trong đó 74 ID mới. Đối chiếu JUnit,
nguồn import, ELF, dòng kết quả và oracle. AG491 có 56 ca. Biên
phí dùng bước 2⁻²⁰, tên tệp gốc ghi 1 ULP là không chính xác.
Khi equity ≤ MM tại gap, liquidation đi trước stop của hai owner.
Đổi thứ tự hai owner có thể đổi thứ tự xử lý stop. AG492 có 22 ca.
NAV 19 sau khoản +13 vẫn cần IOC 4 lot. NAV 20 sau +14 đủ để
phục hồi pool theo quy tắc của route này. Cả hai fixing ở giây 20
và 23 đều trước payment và partial, chưa kiểm fixing sau giảm vị thế.

<a id="ag506-515"></a>
### AG506–515 · Quyền còn lại sau partial và nghĩa vụ sau khi đóng

[Phiếu nối AG505](QUANTBT_AG_ROLLING_R506_R515_VI.md).
Thử thay đổi một mốc hay một lot, giữ dữ liệu còn lại. Chốt thứ tự
trigger, replace, hold và FX theo quan sát ở từng bước. Với funding
đến muộn phải chỉ ra vị thế gốc. Mỗi ca lỗi cần có ca sát biên đạt
và phép tính độc lập. Giữ riêng fixture, guard, replay và engine.

<a id="ag493-495"></a>
#### AG493–495 · Funding sau đảo chiều, đáo hạn và thâm hụt

[Phiếu](QUANTBT_AG_ROLLING_R486_R495_VI.md) và
[biên nhận hai bản cài](ag_cases/verification-493-495.json).
Chạy lại e2d27fc trên cùng ELF 96d246d8. So từng ID, JUnit, import,
dòng đo và [oracle](ag_cases/reconcile_486_495.py) với gói a535935.

- AG493 đạt 17 ca. Quyền funding vẫn thuộc long 1 tại fixing sau khi
  đóng, đảo chiều và tách phiên hai lần. Cash 109 rồi 108, sau
  revision thành 107 hoặc 110. Giữ riêng ca bị guard V6 từ chối
  khi dùng placement mở vị thế. Ca dương dùng position fill.
- AG494 đạt 22 ca. Sửa 2002 từ 5 về 0 và 2003 từ 5 lên 10. Tổng
  không đổi nhưng nghĩa vụ còn lại ngay sau sửa là (−5, 10) hoặc
  (0, 5) tùy khoản nào đã trả. Sau thanh toán cả hai về 0.
  Kiểm checkpoint t20 và t25, trạng thái từng ví và thời gian nhận.
  AG493 và AG494 dùng session native, không cộng vào lượt Endpoint.
- AG495 đạt 44 ca. So một khoản 6 và hai khoản tổng 6 với vốn 5,9,
  6 và 6,1. Cash có dấu −0,1, 0 và +0,1. Deficit lần lượt 0,1, 0
  và 0. Kiểm đóng tự nguyện, thứ tự thanh lý, guard và sự khác nhau
  của clock V4/V5 trong fixture.

<a id="ag492-fixing"></a>
#### AG492 · Xác lập quyền trước, cùng lúc và sau khi giảm

[Test bổ sung](../tests/q12116/test_fixing_after_pool_reduction.py)
và [biên nhận](ag_cases/verification-pool-fixing-492.json).
Hai phút và hai đồng settlement trong pool, hai cách feedback.
Giữ nguyên fixing đầu 10 lot, ghi nợ 9 tại C4. IOC bán 4 lot ở 95
trên giá vốn 100. Fixing thứ hai khai 97 lot nhưng phải lấy đúng
vị thế thực tại cursor. Dùng reference 100, rate ±1%, thu hoặc trả
một đơn vị mỗi lot. Payment thứ hai diễn ra sau IOC, loại khỏi
danh sách nguyên nhân của IOC.

| Fixing so với IOC | Lot được tính | Cash ví giao dịch khi trả / nhận |
|---|---:|---:|
| −1 ns | 10 | 127 / 147 |
| 0 ns | 10 | 127 / 147 |
| +1 ns | 6 | 131 / 143 |

Cùng clock, [agenda native](../rust/crates/quantbt-engine/src/account/carry/orders/modeled_path_suffix.rs)
xếp fixing trước maintenance. Trước payment thứ hai, tiền còn
170 − 2 − 9 − 20 − 2 = 137. Ví thứ hai còn 23 và donor 10.
Kiểm mỗi bill một lần, clock bút toán C4/C5, nhận fill C5+25 ns,
khôi phục ở arrival và C5+19 ns. Lần đầu launcher thiếu thư mục
receipts nên dừng trước pytest. Tạo thư mục, giữ nguyên hash input,
đạt 24/24 mỗi vai trò. Phạm vi là lịch funding hai cặp của pool
đã khai báo, không suy rộng thứ tự của sàn.

<a id="ag499-ack"></a>
#### AG499 · Kiểm lại thay đổi sau khi trailing đã kích hoạt

[20 ca AG](ag_cases/verification-499.json),
[đối soát](ag_cases/reconcile_499.py), [24 ca bổ sung](../tests/q12116/test_trailing_suffix_ack.py)
và [biên nhận](ag_cases/verification-trailing-ack-499.json).
Cả hai bộ đạt trên mỗi wheel e2d27fc. Lần đầu kiểm hash lỗi do
launcher đối chiếu endpoint.py ở cây chờ AG438. Kiểm lại trong
đúng cây sản xuất e2d27fc trước khi chạy, giữ nguyên manifest.

Hai checkpoint t9 và t11 của ca gốc cùng trước ACK child t13.
Prefix t11 đã bỏ dữ liệu t12 và ép NAV sang int. Chỉ dùng giá trị
20017 để nhận diện gói, không kết luận về phần lẻ hay bất biến từ
hai prefix trùng input. Ca bổ sung chạy nguyên phiên, đối chiếu
hai đầu vào có observation t12 khác nhau và riêng nhánh đổi quote
cuối ở t15. So các report trước t15, ACK t13 và một child 101.
Hai phía, clip đầu 1, 2 hoặc 4 trong 5 lot, restore t11–14. NAV
cuối phải bằng 20000 + 6 × (5 − clip) + (10 hoặc 17) × clip
trên cả direct và restore, không ép kiểu. Thay giá quote cuối
làm NAV đổi đúng 7 × clip, đổi observation t12 không tái arm.

<a id="ag486-490-replay"></a>
#### AG486–490 · Xác nhận lại sau khi nhận slot probe

[166 ID trên cả hai bản cài](ag_cases/verification-486-490.json)
và [đối soát](#ag486-495-controls). Kiểm mỗi báo cáo bằng hash
nguồn, JUnit, kết quả gốc và phép tính theo fixture. AG486 kiểm
shrink rồi tăng lại qua hai print và priority khi sửa đang chờ.
AG487 tách funding từng ví khỏi thanh khoản dùng chung. AG488 giữ
riêng trường hợp bị từ chối và sửa hợp lệ mất ưu tiên. Đổi thứ tự
ACK trong fixture cũng đổi owner gắn ID và depth, không dùng để
chứng minh tác động riêng của receipt. AG489–490 đọc cùng
[72 ca bổ sung](#ag489-490-reject) về mã từ chối và trailing.

Tổng AG486–495 trên e2d27fc đạt 166 + 78 + 83 = 327 ID mỗi wheel.
303 mới theo nhãn AG, 24 hồi quy. Đối chiếu với a535935 trong
các fixture này. Chưa bao gồm ứng viên portfolio riêng của AG438.

<a id="ag497-constant"></a>
#### AG497 · Giữ nguyên limit khi thay cách làm tròn stop

[Gói AG](ag_cases/verification-497.json) đạt 28 ID mỗi wheel.
[Đối soát](ag_cases/reconcile_497.py) kiểm stop và limit cùng
thay đổi. Để tách hai ảnh hưởng, [24 ca mới](../tests/q12116/test_constant_limit_stop_rounding.py)
giữ limit bán 84 và Open nến sau 86. Cả hai feedback, OHLC và OLHC.
Mua 3 tại 88, stop 3,5% dưới giá thực là 84,92. Khi Low 85,
floor 84 chưa kích hoạt, ceiling 85 kích hoạt và bán 2 tại 86 do
giới hạn volume. Low 84 kích hoạt cả hai, Low 86 không kích hoạt.
Kiểm tiền, base và NAV ở mark 100 sau restore C3+19 ns. Đã so
report trước và sau khôi phục. [Biên nhận](ag_cases/verification-fixed-limit-497.json).
Phạm vi long spot, không suy rộng sang short.

<a id="ag496-500-controls"></a>
#### AG496–500 · Đối soát 144 ID trong bàn giao a535935

[Phiếu](QUANTBT_AG_ROLLING_R496_R505_VI.md),
[oracle](ag_cases/reconcile_496_500.py),
[thử âm](ag_cases/check_controls_496_500.py) và
[biên nhận](ag_cases/verification-controls-496-500.json).
Phát hiện đủ 1.518 lần sửa đồng thời trường đo và kỳ vọng.
Không cộng các biến thể này vào số ID chạy engine.

- AG496. Tính thời gian từng tick bằng Fraction. Sửa lệnh sau
  lần chạm 108 đầu tiên trên nhánh đi lên có thể bán ở tick 109.
  Đã qua lần chạm cuối thì so riêng prefix và phần tiếp theo.
  Open 120 phút kế có thể khớp tại 120. Giữ lần lỗi đọc giá trống
  và lỗi kỳ vọng 108 trước khi AG sửa phép kiểm.
- AG498. Gap qua stop cho PnL gộp −3, qua TP cho +6. Kiểm tiền
  phí 0,1% hai phía, một lần hủy sibling và wick trước entry.
- AG500. Khi vốn 350, trừ hai phí 2 và lỗ 34 mỗi lot thanh lý,
  đóng 9 còn cash 40, đóng 10 còn 6. Vốn 300 giữ riêng từ chối
  do tăng deficit và do không đủ tiền. Kiểm receipt tại giá trị
  lớn hơn giữa độ trễ khai báo và 20 ns trong fixture.
- AG497 và AG499 đã có kiểm bổ sung trên e2d27fc. AG496, AG498,
  AG500 chờ JUnit, origin và đối chiếu cài đặt riêng. Đã nhận
  AG504, 32 ID qua kiểm manifest. Chưa tính vào lô này.

<a id="ag496-500-installed"></a>
#### AG496–500 · Chốt chạy lại hai bản cài

[AG496, AG498 và AG500](ag_cases/verification-496-498-500.json)
đạt 32 + 40 + 24 trên từng wheel e2d27fc. Đã kiểm hash input,
nguồn import, ELF, JUnit, clock và giá trị đo. Cùng với
[AG497](#ag497-constant) và [AG499](#ag499-ack) đạt 144/144 ID mỗi
vai trò. [Phép thử âm](#ag496-500-controls) và các ca bổ sung được
tính riêng. Đây là kiểm hợp đồng mô phỏng trên đường giá khai báo.

<a id="ag516-525"></a>
### AG516–525 · Kết thúc lệnh, quyền tài sản và cutoff

[Phiếu AG](QUANTBT_AG_ROLLING_R516_R525_VI.md) tiếp sau AG515.
Tách AG506-F1 khỏi lỗi mới. So phiên bản lệnh có hiệu lực, dòng
tiền và trạng thái client theo thời điểm thực. Khi thử thay đổi
tương lai cần xác minh input khác nhau sau cutoff. Giữ một worker
và luân phiên bàn giao theo từng ID để Codex có thể kiểm lại.

<a id="ag506-f1"></a>
### AG506-F1 · Mã hủy reduce-only trên V4 và V5

[Phiếu](QUANTBT_AG_ROLLING_R506_R515_VI.md),
[test độc lập](../tests/q12116/test_reduce_only_cancel_evidence.py),
[biên nhận](ag_cases/verification-ag506-fix.json) và
[cách đọc](../docs/ohlcv_execution.md#reading-reduce-only-cancellations-in-v4-and-v5).
Trên e2d27fc, Python ghi mã 5 vào order state nhưng không chuyển
cho sự kiện cancel. Rust ghi đủ. Gói AG tái hiện 8 ca, kiểm độc lập
tái hiện 24 ca khác mỗi vai trò ở cả vị thế phẳng và lệnh cùng chiều.
Lần đầu kiểm bổ sung đặt lệnh tại quan sát mở, 48 ca dừng trước
matching. Giữ log và dời chuỗi lệnh một bar để kiểm được điều kiện.

Q121 sửa duy nhất đường truyền mã trong _cancel_state. IOC, GTC và
FOK hai phía giữ nguyên fill, phí và NAV. Lệnh giảm hợp lệ thực thi,
IOC không chạm về mã 0. Kiểm mã 5 tại cancel, Rust cold restore của
ca FOK, OCO và lệnh kế tiếp. Trên bản ghép với sửa calendar AG438,
mỗi wheel đạt 24 AG506 + 403 ca mục tiêu, gồm 72 ca mới. 899 tệp
package khớp source và hai wheel trùng từng byte. Giữ nguyên hồ sơ
lịch sử, ABI và lịch phát hành.

<a id="ag501-515-installed"></a>
### AG501–515 · Đối soát sau khi sửa mã hủy

[AG501–505](QUANTBT_AG_ROLLING_R496_R505_VI.md) ·
[AG506–515](QUANTBT_AG_ROLLING_R506_R515_VI.md) ·
[AG506-F1](#ag506-f1) · [Bảng kiểm](ag_cases/verification-501-516.json) ·
[Phép tính độc lập](ag_cases/reconcile_501_515.py).

Ứng viên local 24d798a trên fix/causal-portfolio-clock-438. Q121 đối
chiếu lệnh và dòng tiền, OMA kiểm lịch thực thi, MAC kiểm vốn dùng
chung. Hai bản cài đạt cùng 330 ID gồm 300 mới và 30 hồi quy. 14 gói
khớp toàn bộ dòng sau chuẩn hóa định danh file. AG506 giữ 16 kết quả
cũ, thêm 8 ca Python hết lệch sau sửa. Nguồn gốc, SHA và bằng chứng
được tách trong [sổ nguồn](ag_cases/sources.json). Chỉ thay mô tả đầu
module khi lưu bản test, giữ nguyên cây cú pháp phần thực thi.
Dùng witness AG506 từ bản cài đã sửa, giữ cả manifest lỗi ban đầu.

| Vòng | Phép kiểm lại tại các mốc quan trọng |
|---|---|
| 501–503 | Reserve khi đuổi giá, phí từng child TWAP, depth trong limit và phần dư FOK/IOC |
| 504–506 | Thứ tự queue qua reset, fee theo giờ khớp và mã hủy sibling sau REPLACE |
| 507–509 | Retouch BAR1M sau reconnect, risk tại Open trước funding, vị thế và IM/MM gross theo side |
| 510–512 | Vốn còn lại sau từng partial, retry và phí, quyền funding qua hai lần restore |
| 513–515 | Funding làm tròn về 0 và điều chỉnh có dấu, release khi hết hạn và tỷ giá phân bổ phí |

Tính lại một số trường từ params ở 226 dòng direct, không đọc exp.
Phát hiện 226/226 thay đổi có chủ đích trên bản sao kết quả. Phép
kiểm này đo khả năng phát hiện sai của bộ đối chiếu. Các ca đó đã
nằm trong 330 ID. Lần thử đầu của bộ đối chiếu giải phóng nhầm 300
khi amend post-only bị từ chối và chọn nhầm một dòng AG504 theo cut.
Đã sửa để giữ lệnh cũ và chọn đúng loại dữ kiện. AG512 đối chiếu
trực tiếp bill và revision từ hai lần chạy trước khi ghi giá trị dự
kiến vào một số trường got. Riêng JSON không đủ chứng minh hai trường
này. Đã yêu cầu AG ghi trực tiếp giá trị đo trong lượt sau.

[Kiểm độc lập AG515](../tests/q12116/test_imported_fee_without_intermediate_fx.py)
bổ sung phép kiểm sau khi bỏ quote 790. Tỷ giá mở 2 còn hiệu lực.
Khi chuyển 10 và mất phí 2 tại t22, số quy đổi là 20 và 4. Đổi tỷ
giá t24 từ 4 lên 7 không sửa hai khoản đó. Đủ isolated và pooled.
Lần đầu bộ đọc test tra operation_id trên cả dòng số dư đầu kỳ nên
4 ca dừng với KeyError. Sau khi tách hai loại bút toán hiện hành,
4 ca mới và 2 hồi quy đều đạt.

[AG516](QUANTBT_AG_ROLLING_R516_R525_VI.md) nộp tiếp 24 ca, 22 mới
và 2 hồi quy. Hai wheel khớp cả 24 dòng. Dựng lại 16 ca mở 2, đóng 1,
phí 0,3, NAV 9.999,7. Hủy chủ động và hết hạn GTD vẫn có mã 0.
Tách riêng với mã 5 của AG506. Tổng AG501–516 là 354 ID.

<a id="calendar-438-installed"></a>
### AG438 và AG451 · Lịch danh mục trên bản ghép 24d798a

[Quy tắc lịch](../docs/portfolio_engine_v3.md#close-targets-on-different-calendars)
· [Test Phase 16](../tests/test_phase16_prepared_service_context.py)
· [Biên nhận hai bản cài](ag_cases/verification-501-516.json).

Giữ lượt đầu 557 đạt, 3 lỗi trên 560 ca mỗi vai trò. Ba ca cũ kỳ vọng
lịch mã đầu dù không truyền datetime_index. Chỉ sửa fixture để chỉ
định lịch khi cần loại mốc ngoài lưới. Không đổi kết quả kỳ vọng cũ.
Thêm 12 ca direct và prepared cho lịch hợp, đảo thứ tự mã, kiểm cả
turnover và NAV. Giá 104 giữa giờ dùng để định giá. B chưa thể thoát
ở mốc kế vì thiếu giá thực, chờ đến 110. Với unit và multiplier 2,
ngân sách 100 và giá đầu 80 hoặc 125, số lot 0,625 hoặc 0,4. Truyền
lịch muộn có giá đầu đủ điều kiện 100 thì số lot là 0,5.

Mỗi vai trò có 354 ID AG, 403 ca mục tiêu, 454 ca của 12 file giữ
nguyên trừ 72 ID đã chạy, 118 ca Phase 16 chạy lại trọn file, 10 ca
đặc tả Phase 11, 24 ca ba mã và 6 ca FX. Tổng 1.297 ID duy nhất.
Trong đó có 72 ca missing clock, 48 sparse daily exits và 24 sparse
union. Chỉ tính từng ID một lần. Kết quả này áp dụng trên 24d798a,
không gán PASS cho job check cũ hoặc cho artifact AG a535935.

<a id="ag519-one-lot"></a>
### AG519 · Phí đầu vào và maintenance một lot

[Phiếu](QUANTBT_AG_ROLLING_R516_R525_VI.md) ·
[Đối soát](ag_cases/verification-519.json). OMA kiểm intrabar,
Q121 kiểm margin. Cả hai vai trò 24d798a khớp 28 dòng AG519.
Long và short có giá mở 128, giá bất lợi 64 và 192, MM lần lượt
8 và 24. So phí 1/8 cộng hoặc trừ 1/2^48 với biên vốn bằng
phân số. Còn dư thì giữ vị thế, bằng hoặc thiếu thì thanh lý.
18 ca reference, Numba và Rust, 2 gap Rust, 6 ca đổi wick sau
thanh lý và 2 guard. Dù tên file có post_tp, intent chỉ có một
lot và không đặt TP. Tách kiểm chứng partial TP thành lượt riêng.

<a id="ag520-intake"></a>
### AG520 · Tách bằng chứng của pool BAR1M theo artifact

[Phiếu](QUANTBT_AG_ROLLING_R516_R525_VI.md) ·
[Biên nhận](ag_cases/intake-ag520.json) ·
[Phép tính](ag_cases/reconcile_520.py). Q121 và OMA kiểm 16 ID trên
hai bản cài a535935 của AG, 14 mới và 2 hồi quy. Manifest giữ lần
đầu so nhầm trường input. Xác minh riêng 8 dòng chia depth và 4 dòng
restore. Phát hiện 36 thay đổi chủ đích trên các dòng này. Ở mark
65, short 5 hoặc 6 làm collateral đổi từ −82 sang 8, thiếu MM lần
lượt 101,5 hoặc 12,8. Mark 100 thì đủ MM ở cả hai volume. Đối chiếu
trên dữ liệu AG, chưa chạy lại trên 24d798a. Khi chạy lại phải cộng
lot từ từng report trước khi gom theo ID để phát hiện fill bị ghi đè.

<a id="ag526-535"></a>
### AG526–535 · Kiểm khi chuyển trạng thái

[Phiếu đối chứng](QUANTBT_AG_ROLLING_R526_R535_VI.md). OMA kiểm
từng khớp và quyền lệnh, Q121 đối chiếu dòng tiền và risk, MAC đối
chiếu vốn giữa owner, RI đọc clock và FX. Nộp từng vòng độc lập.
AG chạy trên bản cài a535935 và Codex kiểm lại trên ứng viên.
Cần có partial thực, giữ từng receipt cùng ID và chứng minh đúng
nhánh trước khi ghi độ phủ. Không suy kết quả venue từ dữ liệu giả lập.

<a id="ag519-partial"></a>
### AG519 · Maintenance sau TP khớp một phần

[Test Rust](../tests/q12116/test_partial_tp_fee_mm_boundary.py) ·
[Biên nhận](ag_cases/verification-519-partial.json). Lần đầu 24 ca
mỗi vai trò dừng vì thiếu stop bắt buộc trước khi khớp. Giữ nguồn
đó tại v1.py và hai JUnit lỗi. Đặt stop ngoài wick một tick,
long theo OHLC và short theo OLHC, phí 1/1024. Mở hai lot tại 128.
TP chốt một lot tại 132 hoặc 124. Tính phí cả hai fill, đánh giá
lot còn lại ở 64 hoặc 192. Dùng phân số để tính vốn khiến equity
chạm MM 8 hoặc 24. Chỉ tăng vốn một ULP thì giữ được lot cuối.
Tại biên hoặc thấp hơn một ULP, thanh lý đúng một lot. Kiểm cả
cùng phút và phút sau, direct và prepared. Mỗi bản cài 24/24.
Không suy rộng sang đường giá chưa quan sát, funding hoặc trượt giá.

<a id="ag517-525-installed"></a>
### AG517–525 · Khớp ba revision và hai amend cùng thời điểm

[Phiếu gốc](QUANTBT_AG_ROLLING_R516_R525_VI.md) ·
[Biên nhận](ag_cases/verification-517-525.json) ·
[Đối soát](ag_cases/reconcile_517_525.py) ·
[Pool](ag_cases/reconcile_520.py).

Trên hai bản cài 24d798a có 137 ID thuộc tám vòng trong bảng.
[AG516](ag_cases/verification-501-516.json) có 24 ID và
[AG519](ag_cases/verification-519.json) có 28 ID đã chốt trước.
Tổng AG516–525 là 189 ID, gồm 169 mới và 20 hồi quy theo phiếu AG.
Đã đối chiếu theo ID đầy đủ, tham số và kết quả của từng vai trò.
Hai phép đối soát riêng tính lại các trường chọn lọc từ input trên
118 dòng, bắt 356 thay đổi chủ đích. Không nhân đôi theo vai trò.

| ID | Số ca | Bằng chứng và giới hạn |
|---|---:|---|
| AG517 | 18 | OMA kiểm adapter OKX và Binance, phân biệt total và leaves khi fill tới trước ACK. |
| AG518 | 18 | BAR1M kiểm hai revision, amend dưới lượng đã khớp, cancel và restore. |
| AG520 | 16 | Cộng từng fill C3 theo order, không ghi đè. Phân biệt 16 và 17 lot depth, ví sau IOC, mark và shortfall. |
| AG521 | 20 | A giảm total ở t8, C gửi ở t9. Tách làm tròn phí trên từng lệnh khi xét IM với phong tỏa theo lot. |
| AG522 | 24 | Chuyển quyền bán spot, hoàn base, đối soát hai ví và phí chuyển, phân biệt print trước và sau quyền. |
| AG523 | 14 | Q121 kiểm horizon quanh ACK từ chối amend, giá vốn của revision gốc và completion. |
| AG524 | 13 | RI và Q121 kiểm hai lần tách phiên, clock funding, PnL và ID lệnh. |
| AG525 | 14 | Tách bill làm tròn 0 với phí khác 0 và thiếu bằng chứng sau import. |

Bốn ca H1b của AG524 ban đầu báo khác kiểu 2.0 và 2 ở chỉ số 0.
Sau khi so với oracle kinh tế, sao chép kết quả và chỉ tăng PnL
một đơn vị. Cả hai bản cài phát hiện đúng chỉ số 1 ở cả bốn ca.
Giữ riêng JUnit và nguồn trước sửa. Không cộng lại bốn ID.

#### Kiểm bổ sung của Codex

- [Ba revision](../tests/q12116/test_three_revision_bar1m_exit.py).
  Lệnh bán ba lot. Hai phút đầu lần lượt bán một lot giá 108 và
  109. Với limit mới 110, phút cuối giá 109 giữ một lot phong tỏa
  và cash 20.217. Giá 110 hoặc 111 khớp hết với cash 20.327 hoặc
  20.328. So revision, ACK, fill, trạng thái caller và phần việc sau
  cold restore tại C4−1 và C4+19 ns, hai feedback. Giữ lần đầu
  12 lỗi ACTUAL_COVERAGE_MISMATCH mỗi vai trò do thiếu khoảng hiệu
  lực tới C5. Chỉ nối hiệu lực hàng thứ hai rồi chạy lại cả hai file.
- [Hai amend](../tests/q12116/test_shared_peer_amend_tie.py).
  MAC và Q121 kiểm A giảm 5 về 3 lot đã khớp, B tăng 4 lên 6
  cùng t8. Đặt nguồn B trước A thì cần IM cho 11 lot, bị từ chối
  và còn 4 lot. Đặt sau A chỉ cần 9 lot, B tăng thành công.
  Khi đó C cần vốn 210 cho long hoặc 211 cho short để thêm một lot.
  Thử đúng ngưỡng và lệch một đơn vị. Đối chiếu reserve, FIFO,
  funding, phí, vị thế, thanh lý và NAV theo từng posting.

Mỗi file 12/12 trên từng vai trò. Cùng 24 ca [partial TP](#ag519-partial),
có 48 ca bổ sung ngoài 189 ID của AG. Đây là kiểm định theo hợp đồng
mô phỏng. Chưa chứng nhận thứ tự nguồn hoặc thanh khoản của sàn thật.

<a id="ag536-545"></a>
### AG536–545 · Quyền khớp và dòng tiền qua nhiều lần cập nhật

[Phiếu](QUANTBT_AG_ROLLING_R536_R545_VI.md). OMA kiểm lệnh bảo vệ,
depth và thời điểm khôi phục. Q121 kiểm thanh lý, phí và funding.
MAC đối soát quyền dùng vốn giữa owner. RI kiểm receipt và FX qua
import. Chỉ ghi độ phủ cho tổ hợp đã chạy. Kiểm hash sau bàn giao
và phân biệt thay đổi source đang làm với bản sao đã niêm phong.

<a id="ag526-534-intake"></a>
### AG526–534 · Đối soát gói niêm phong trước khi kiểm ứng viên

[Phiếu](QUANTBT_AG_ROLLING_R526_R535_VI.md) ·
[Manifest và trạng thái](ag_cases/intake-526-534.json) ·
[Oracle](ag_cases/reconcile_526_534.py).

Gói a535935 có 268 ID mỗi vai trò, gồm 248 mới và 20 hồi quy.
Đã xác minh JUnit, trace, workload, nguồn và manifest. Tại lúc
kiểm, file đang làm AG528–530 khác bản đã chạy. Giữ riêng hash
hai bản. Đọc đúng bản sao trong manifest của từng lượt đạt, đối
chiếu cả hai vai trò. Kho lưu rút gọn docstring và chuyển import
tương đối sang tests.q12116, kiểm AST phần còn lại. Chưa chuyển
trạng thái sang PASS trên 24d798a.

| ID | Số ca | Phần đã kiểm độc lập |
|---|---:|---|
| AG526 | 32 | Hai TP, phí 1/1024, số lot còn lại và MM khi vốn sát biên |
| AG527 | 34 | FOK thay thế và IOC cạnh tranh stop trên V4 Open và V5 Close |
| AG528 | 24 | Hai lần đảo chiều, gap qua trailing, turnover và phí |
| AG529 | 26 | Fixing 10 lot, IOC bốn lot, phí và publication theo receipt |
| AG530 | 30 | Lượng đứng trước, hai owner, shrink và phí mỗi print |
| AG531 | 32 | Ba owner hai mã, thứ tự target, IM và NAV sau IOC |
| AG532 | 32 | Sửa buy, phong tỏa từng phần, phí và rebate của peer |
| AG533 | 26 | Sai ID trong batch, retry và số dư ba đồng tiền |
| AG534 | 32 | Print cũ hoặc mới sau cancel, IOC chen một lot và lệnh còn sống |

Dựng lại các trường chọn lọc từ đầu vào, kiểm 190 dòng chính và
1.012 thay đổi đơn trường. Không cộng đôi theo vai trò. Đã sửa phép
tính AG534 ban đầu thiếu lot của IOC 15, giữ bản đầu trong hồ sơ.
AG531 thay thời điểm quyết định và opportunity của B. Không dùng
cho kết luận chỉ dời receipt. AG535 kiểm riêng clock FX trước và
sau import. Cần giữ lịch sử đồng phí thống nhất từ chặng có fill.

<a id="ag535-monitor"></a>
### AG535–545 · Theo dõi tiếp nhận khi các slot đang chạy

[Bộ đọc dùng chung](ag_cases/watch_next_handoffs.py) nhận thêm
`--rounds 535 545` để chọn cả hai đầu mút. Mặc định vẫn là
AG376–410. Chạy với Python 3.12 -IB và `--watch` đọc attempt
mới nhất mỗi phút, khóa và ghi riêng CODEX_STATUS_AG535_545.json
trong ag-coordination-79-85. Dừng khi đủ hồ sơ sơ bộ hoặc sau
sáu giờ. Tệp có trạng thái RUNNING phải có mốc utc còn mới.
Khi REVIEW, đối chiếu file đang làm và nguồn niêm phong. Không
chạy mã AG qua bộ đọc. Codex xác minh độc lập và commit riêng.
Kiểm tra lịch sử thiếu manifest, nguồn không hợp lệ, ID không lặp,
biên và tách biệt tệp trạng thái qua [ba test](ag_cases/test_handoff_monitor.py).

<a id="ag546-565"></a>
### AG546–565 · Theo dõi quyền lệnh và bút toán sau khớp

[Phiếu và thứ tự](QUANTBT_AG_ROLLING_R546_R565_VI.md). Nối AG536–545.
OMA kiểm bracket và depth, Q121 đối soát ledger và funding, MAC
kiểm vốn chung, RI kiểm thời điểm đọc. Giao trước bốn lô, năm ID
mỗi lô. AG bàn giao từng ID và báo nhu cầu bổ sung khi còn năm ID.
Mọi kết quả cần chỉ rõ hợp đồng, oracle, clock, nguồn, vai trò và
giới hạn. Không thay đổi nhánh phát hành.

<a id="ag526-535-installed"></a>
### AG526–535 · Đối soát hai bản cài trên 24d798a

[Phạm vi và nguồn](#ag526-534-intake) · [Kết quả](ag_cases/verification-526-535.json)
· [Kiểm FX](ag_cases/reconcile_535.py) · [Phiếu](QUANTBT_AG_ROLLING_R526_R535_VI.md).

Codex chạy độc lập trên wheel trực tiếp và wheel dựng từ sdist.
Cả hai có SHA bắt đầu aa2fca2c, ELF 96d246d8. Mỗi vai trò đạt
292/292 ID, gồm 270 mới theo phiếu và 22 hồi quy. Đối chiếu ID,
nguồn import, JUnit và từng dòng với AG a535935. Hợp với 1.510
ID đã đạt trên ứng viên thành 1.802 ID riêng biệt mỗi vai trò.
Đây là số ID pytest, gồm cả guard. Đối chiếu độc lập 214 dòng
chọn lọc và phát hiện 1.104 biến đổi một trường trên bản sao
hồ sơ. Giữ riêng các phép kiểm này với số ca chạy engine.

AG535 bổ sung 24 ID. Q121 kiểm hai chế độ isolated và cross sau
khi nhập checkpoint. Tại t40, quote t27 còn hiệu lực với tuổi
tối đa 13 và hết hạn với 12. Quote mới t39 khả dụng tại t39 hoặc
t40 cho phí quy đổi 2, đến t41 thì không thể cứu quote cũ hết
hạn. Cả khi báo cáo từ chối gắn FX quá hạn, bốn số dư vẫn là
1269, 0, 1104, 0. RI kiểm phí, revision và kết quả đóng trên
một lần nối phiên. Hai lần nối kiểm trạng thái và số dư. Có 16
ca biên, bốn thay đổi tương lai, hai hồi quy và hai guard.

AG526 giữ JUnit lần đầu thiếu workload. Lượt đủ trace chuyển
JSONL theo vai trò, giữ dữ liệu từng dòng. AG535 rebuilt lần
đầu dừng mã 143 sau 14 dòng, chưa có JUnit. Đã kiểm cả 14 dòng
trùng lần chạy đủ 24 ca. Hai lần thử thiếu bằng chứng không được
cộng. Bản đã chạy AG528–530 giữ nguyên theo manifest và test_copy.
AG xác nhận ba tệp đang làm có hash khác. Chưa xác định tác nhân,
không chuyển kết luận sang các tệp này. Giữ giới hạn AG531 ở trên.
Không phát hiện sai lệch runtime trong phạm vi đối chiếu.

<a id="ag536-542-intake"></a>
### AG536–542 · Kiểm nguồn và dựng lại các quyết định khớp

[Phiếu](QUANTBT_AG_ROLLING_R536_R545_VI.md) ·
[Manifest từng vòng](ag_cases/intake-536-542.json) ·
[Phép kiểm độc lập](ag_cases/reconcile_536_542.py).

Trên a535935, cả hai vai trò khớp 190 ID và nguồn sau khi đóng
gói, gồm 175 ID mới theo phiếu và 15 hồi quy. So từng dòng với
bản sao trong manifest, kiểm hash 515 tệp lưu trữ. Giữ cả log
lỗi và lần thử lại. Bản lưu chỉ đổi docstring và chuyển import
tương đối sang tests.q12116, so AST sau chuẩn hóa.

| Vòng | ID | Kết quả đối chiếu từ input |
|---|---:|---|
| 536 | 24 | Hai TP chiếu trùng tick khớp hai lot khi wick tới TP1. Cách một tick chỉ khớp một lot tại wick đó. Đối chiếu turnover, phí, NAV và dư theo hai phía. |
| 537 | 25 | Hủy có hiệu lực t6 hoặc t8 quanh clip t7, client nhận sau ba đơn vị. Trailing chỉ đóng lượng thực mở, qua khôi phục t9. Chỉ kiểm cancel ở nhánh chính. |
| 538 | 25 | Chase và FOK trong cùng phiên. Khi dừng do khoảng cách, cả hai ask vượt limit. Khi hết hạn, FOK năm lot chỉ đủ nếu mức hai có ít nhất ba lot. |
| 539 | 32 | Dựng lại sổ hai mức và inventory bốn lot. FOK thiếu quyền giảm không lấy depth. IOC lấy phần hợp lệ và chịu phí mỗi fill. |
| 540 | 28 | Hai epoch có cùng sequence 10. Tại t10 giá ask 99 từ t8 chỉ đủ mới khi tuổi tối đa là 2. Kiểm tín hiệu từ callback và khớp qua replay riêng. |
| 541 | 24 | Thanh lý bốn lot ở 65 hoặc 66 để cash 156 hoặc 160. Nếu mark hồi lên 80, giữ 10 lot và cash 298. Kiểm cả hai feedback. |
| 542 | 32 | Dựng lại NAV và MM bằng phân số sau từng IOC. Khi d1 bằng 2 và FX bằng 2,70 thì NAV bằng MM, chưa kích hoạt lần hai. |

Kiểm 130 dòng chính. Với mỗi trường con, đổi cùng giá trị ở
got và exp, tính lại độc lập rồi buộc phát hiện đúng đường dẫn
sai. Đạt 2.712 biến đổi, gồm giá và lượng từng fill. Đây là phép
thử độ nhạy bộ đối soát. Không cộng vào số ID engine. Xác nhận
trên ứng viên 24d798a cần JUnit và workload riêng từng vai trò.

<a id="ag542-mm-oracle"></a>
### AG542 · Sửa kỳ vọng ở ngưỡng thanh lý pool

Tại [kiểm tra mandate](../rust/crates/quantbt-engine/src/account/carry/orders/risk/maintenance.rs),
profile pool thông thường yêu cầu thiếu hụt lớn hơn sai số. NAV
bằng MM không kích hoạt lệnh mới trong fixture không áp haircut.
Giữ riêng phép so của OKX và Binance. [Oracle Decimal](../tests/q12116/test_pool_fx_reassessment.py)
được dùng trong ba fixture gồm [lần giảm thứ hai](../tests/q12116/test_repeated_mandate_fx_frontier.py)
và [xếp hạng sau TP](../tests/q12116/test_ranked_closeout_after_tp_fx.py).

Ở depth 2 và FX 2,70, bán hai lot giá 95 tốn phí 2, còn cash 196,
tám lot và NAV bằng MM ở 44,10. Kỳ vọng cũ cho bán tiếp ba lot.
Đã đối chiếu hai feedback của AG542 với cùng trạng thái ở ngưỡng
(depth thứ hai của AG là 5). Bổ sung FX 2,69, 2,70 và 2,71 cho
depth thứ hai bằng 3. Phép tính độc lập bằng phân số khớp 18 điểm,
kiểm thêm năm giá trị thiếu hụt quanh sai số. Chỉ sửa test.
AG538 ghi số fill FOK từ native nhưng gộp lượng trong trace. AG538-B
cần từng fill và IOC chứng minh depth dư. AG543-B tách reserve của
lệnh 30 và 40, kiểm lệnh 20 thực sự đã khớp trước khi dùng funding.

<a id="ag536-542-installed"></a>
### AG536–542 · 190 ID trên hai vai trò của 24d798a

[Biên nhận](ag_cases/verification-536-542.json) ·
[Phạm vi và oracle](#ag536-542-intake). Mỗi vai trò đạt 190/190,
khớp JUnit, nguồn import, SHA wheel aa2fca2c và ELF 96d246d8.
Đối chiếu workload sau khi chỉ chuẩn hóa thư mục module. Các ID
không giao với 1.802 ID đã đạt, tổng 1.992 mỗi vai trò. Hai
feedback cùng đạt điểm NAV bằng MM ở AG542. Không ghi nhận lỗi
runtime mới trong các hàng này. Lần chạy ba tệp sau sửa kỳ vọng
được quản lý riêng. AG543 trở đi chưa gộp vào kết quả.

<a id="ag542-mm-installed"></a>
### AG542 · Kết quả ba tệp hồi quy pool

[Biên nhận và nguồn](ag_cases/verification-536-542.json).
Hai bản cài trên 24d798a cùng đạt 102/102 ID, cùng ELF và tập ID.
Trong đó có 36 ca mandate liên tiếp, 40 ca cập nhật FX và 26 ca
xếp hạng sau TP. Đã kiểm các ID mới ở depth 2, FX 2,69, 2,70
và 2,71 trên cả hai feedback. Chỉ lần cuối thiếu MM sau IOC đầu,
bán tiếp ba lot và còn cash 179. Hai mức trước giữ cash 196.
Kết quả này giữ riêng với 1.992 ID của lô nghiệm thu AG.

<a id="ag566-585"></a>
### AG566–585 · Chuyển vị thế, quyền khớp và sức mua dùng chung

[20 vòng chi tiết](QUANTBT_AG_ROLLING_R566_R585_VI.md) nối
[AG546–565](#ag546-565). AG kiểm độc lập theo từng ID. OMA đọc dấu
tồn sau mỗi fill và vòng đời trail, hủy, sửa. Q121 kiểm số dư,
quyền dùng lại lượng đã trả, tier phí và độ sâu theo mức. RI chỉ
đọc dữ kiện đã nhận. Codex kiểm lại trên ứng viên với oracle riêng.
Đòi hỏi hai bộ JUnit khớp trace, xác minh từng lệnh tiền đề và đối
chứng âm trước khi chấp nhận một kết luận. Giữ riêng ca bị chặn
và ba hồ sơ bổ sung 538-B, 543-B, 544-B. Dùng lại giao thức S4,
một worker, 1 GiB mỗi vòng, chừa 5 GiB và 100.000 inode. Ghi rõ
cleanup và giới hạn từng route. Không kết luận parity venue.

<a id="ag543-545-intake"></a>
### AG543–545 · Đối soát hồ sơ trước khi kiểm ứng viên

[Phiếu](QUANTBT_AG_ROLLING_R536_R545_VI.md) · [Nguồn và kiểm tra](ag_cases/intake-543-545.json) · [Oracle](ag_cases/reconcile_543_545.py).
AG a535935 có 74 ID gồm 68 mới và 6 hồi quy. Trong 50 ca chính,
phát hiện 1.210/1.210 đột biến trên trường kinh tế. Giữ bản gốc.

- AG543 có 16 nhãn exits trong ca chính chỉ chọn lệnh 30 và 40.
  Khi khớp, cả hai làm tăng short từ 3 lên 6 hoặc 7 lot. Loại
  nhãn này khỏi đối soát quyền thoát. Credit 2 không đủ cho
  lệnh 20. Dùng AG543-B riêng cho biên lệnh 30 và 40.
- AG544 kiểm sức mua trước IOC với 2, 3 và 4 token. Phí cần
  3 token sau rebate, bill và correction. AG544-B kiểm ví client.
- AG545 có bút toán 703 trước restore. Lượt đầu của bộ kiểm Codex
  đặt t36 cố định, đã sửa thành thời điểm trả cộng 6 ns theo
  profile, cho t36 hoặc t38. Khoản tăng phí 703 không đổi phí
  702. Quy đổi hai ví dùng giá thực thi 5, giữ riêng FX tính phí.

Giữ log lỗi nạp module của phiên cài đầu. Chỉ tính lượt chạy
với fixture cùng package và JUnit đầy đủ. Không suy lỗi runtime.

<a id="ag543-545-installed"></a>
### AG543–545 · Đối soát hai bản cài

[Biên nhận từng vai trò và cleanup](ag_cases/verification-543-545.json).
Ứng viên 24d798a đạt 24, 26 và 24 ca mỗi vai trò. Hai bộ ID
khớp, giữ nguyên từng hàng workload sau chuẩn hóa đường dẫn
module. SHA wheel aa2fca2c, ELF 96d246d8. Tổng 2.066 ID mỗi vai
trò sau khi kiểm không trùng với 1.992 ID trước. Lô AG536–545
đủ 264 ID, 243 mới và 21 hồi quy. Giữ giới hạn của
[oracle](#ag543-545-intake). Các lượt B và observer kiểm riêng.

<a id="ag538b-543b"></a>
### AG538-B, AG543-B và kiểm riêng ví phí

[Biên nhận](ag_cases/verification-538b-543b.json) ·
[Bộ kiểm hồ sơ bổ sung](ag_cases/check_b_supplement.py) ·
[12 ca client](../tests/q12116/test_fee_receipt_frontier.py).
Hai hồ sơ B dùng nhãn riêng. Ghim manifest, nguồn và từng log
import, wheel và ELF, đối chiếu hai JUnit của AG và kiểm trên
hai bản cài 24d798a. Không suy commit từ header rút gọn của AG.

- AG538-B đạt 3/3. Khi mức 101 có hai lot, mức 102 có hai,
  ba hoặc bốn lot, FOK năm lot để IOC nhận lần lượt bốn, không
  hoặc một lot. Đã kiểm từng hàng và hai lần giữ rồi trả 510.
- AG543-B đạt 48/48. Kiểm hai fill tiền đề và lượng giữ trước
  khi có quote. Lệnh 40 đổi từ từ chối sang nhận tại 13 → 14.
  Mark và FX khả dụng tại t26 đưa biên của 30 về 46 → 47.
  Phát hiện đủ 51 lần thay đồng thời số thực và số dự kiến
  trong hai hồ sơ. Không dùng nhãn exits của AG543.
- Codex kiểm riêng 12/12 trên mỗi vai trò, 15 mốc mỗi ca, bốn
  lịch receipt và ba số dư mở. Kiểm tổng khả dụng và phong tỏa
  phía client, từng fill và phí, bốn ví cuối và NAV. Lượt đầu
  bỏ sót correction funding từ 0 xuống −4% trên một lot giá 100
  nên dự đoán thiếu 4 BTC. Giữ cả hai log lỗi và oracle đầu.
  Đây là lỗi test. AG544-B vẫn cần bàn giao độc lập.

Tổng 2.117 ID AG mỗi vai trò và 12 ID Codex riêng. Không nhân
đôi theo artifact. Kiểm không trùng theo ID, không coi mọi ca
là chiến lược khác nhau. Không phát hiện sai lệch runtime mới
trong phạm vi này.

<a id="ag586-605"></a>
### AG586–605 · Khớp tại biên thời gian, quyền đóng và đáo hạn

[Phiếu và tiêu chí từng vòng](QUANTBT_AG_ROLLING_R586_R605_VI.md)
nối [AG566–585](#ag566-585). OMA rà thời điểm chạm và tranh chấp
depth, Q121 đối soát reserve, margin, funding và khoản phải trả,
RI kiểm cutoff dữ liệu đã nhận. AG chạy đối chứng a535935. Codex
kiểm riêng trên ứng viên 24d798a, không ghi nhận lượt chỉ chuẩn bị
mã. Yêu cầu hai JUnit, nguồn cùng helper đã ghim, trace từng fill,
oracle độc lập, thử âm, thử phục hồi khi hỗ trợ và biên nhận dọn.
Giữ một job AG, chừa 5 GiB và 100.000 inode, tối đa 1 GiB mỗi
vòng. Duy trì job đang chờ và kiểm tĩnh các ca kế tiếp. Không
suy parity venue từ tình huống tổng hợp.

<a id="ag546-575-draft"></a>
### AG546–575 · Rà bản thảo trước khi chạy

[Kiểm tĩnh](ag_cases/draft_preflight.py) · [Hai lượt đối chiếu](ag_cases/preflight-546-575.json).
Áp dụng cho [546–565](#ag546-565) và mười ID đầu của
[566–585](#ag566-585). Kiểm cú pháp, tham số helper gọi trực tiếp,
tên fixture và trường đưa vào bản ghi. Không nạp module AG. Không
suy kết quả runtime, không kiểm được mọi nguồn gián tiếp, lệnh
gọi động hoặc tham số giải nén. Trùng biểu thức trong got/exp là
tín hiệu cần đọc assert và dữ kiện gốc. Một số guard có assert
riêng nhưng bản ghi vẫn cần lấy từ exception thực.

Hai lần đọc 30 tệp, 121 hàm test. Lượt đầu có 61 module trợ giúp
trực tiếp. Sau khi AG sửa 555, 558, 560, Ruff không còn lỗi trong
F811, F821, F822, F823. Hết sáu lần gọi nhầm fixture request.
Bản thứ hai còn 24 vị trí cùng biểu thức và 5 trường dùng kỳ
vọng để ghi lượng hoặc fill. Đã phản hồi qua CHANNEL. Cần so
AG555 shrink với cap đã giao ở test_hedge_pool_maker_transition,
AG546 cần tách tổng số fill khỏi số bán, AG574 phải đọc từng
fill thật. Khi nguồn thay đổi, đối chiếu lại theo SHA mới.

<a id="ag606-625"></a>
### AG606–625 · Phần dư sau partial, quyền chủ lệnh và phí

[Phiếu 20 vòng](QUANTBT_AG_ROLLING_R606_R625_VI.md) nối
[AG586–605](#ag586-605). AG tiếp tục chạy các ID đã chuẩn bị
theo thứ tự. Chỉ soạn trước khi có thời gian chờ. OMA kiểm thứ
tự khớp và bảo vệ phần dư. Q121 xác minh hạn mức lệnh con,
phí, tiền, nợ và revision. RI chỉ đọc phần đã công bố. Giữ cùng
một worker, 1 GiB mỗi vòng, dự phòng 5 GiB và 100.000 inode.
Mỗi ID cần hash nguồn, hai JUnit, bằng chứng âm, trace quan sát
và cleanup. Tách guard, ca gần nhất và giới hạn khi thiếu route.

<a id="ag544b-548"></a>
### AG544-B và AG546–548 · Đối soát độc lập trước khi chạy lại

[Hồ sơ nguồn](ag_cases/intake-544b-548.json) và
[oracle](ag_cases/reconcile_544b_548.py) trên a535935. Đối chiếu
hai bản ghi, manifest, SHA nguồn, AST sau đổi đường dẫn import
và 524 tệp trong kho. 108 ID gồm 102 mới và 6 hồi quy. Tính
lại 84 ca chính, phát hiện 1.810 thay đổi đơn trường trong kết
quả. Các thay đổi này kiểm bộ so sánh. Chưa cộng vào tổng
installed của ứng viên 24d798a.

Q121 kiểm available và reserved ở 11 mốc theo thời điểm nhận
rebate, bill, correction và IOC. OMA kiểm hai bracket, SL bị
hủy ngay sau phần TP đầu theo policy đã chọn. Một lot BTC còn
mở đến bar 3. Bảng chuẩn hóa theo mã không xác nhận thứ tự
giữa hai mã cùng tick. Đi từng tick của hai đường giả định để
loại TP trước entry, đối chiếu short đối xứng. AG548 chỉ kiểm
cạnh tranh cùng chủ. Giữ lần lỗi AG546 v1 và AG548 v1 để kiểm
lại giả định, bổ sung đối chứng khác chủ. RI đọc theo receipt.

<a id="ag549-610-drafts"></a>
### AG549–610 · Đối chiếu đề bài với bản thảo

[Biên nhận tĩnh](ag_cases/preflight-549-610.json). Kiểm 62
bản thảo, 251 hàm tại SHA ghi từng tệp, không còn cảnh báo
trong bộ kiểm chữ ký và Ruff F811, F821–823. Số ca engine
được cộng bằng 0. Cần kiểm lại sau sửa.

Q121 đối chiếu [hai ngân sách quote](../docs/upgrades/q121-10/policy_examples.md#quote-budgets-and-lot-caps).
Trong 24 tổ hợp của AG551, oracle bản thảo không nhận đơn vị
ngân sách. Với fee 1, extra 0, mức 100 còn một lot và mức 101
còn bốn lot, FOK có 202 đơn vị notional đủ mua hai lot, trả
phí riêng. IOC theo sau khớp 101, cash 19.695 từ 20.000.
Fee-inclusive cần 203 để mua hai lot. Với 202, FOK phải trả
lại depth và IOC mua 100, cash 19.899. Chờ so fill, phí và
depth cả hai bản cài. Chưa kết luận về runtime.

OMA đã yêu cầu bổ sung đúng phiếu AG606–610. Cần đo phần
dư và thời điểm mất SL sau TP partial, hoán đổi inventory
giữa owner, chuyển một lot trong tổng depth cố định, hai
stop gặp gap và hai lịch fill có cùng VWAP cuối. Ghi giới hạn
nếu route không hỗ trợ. [Hướng dẫn OCO](../docs/ohlcv_execution.md#own-the-tp-and-sl-when-migrating-a-callback)
phân biệt bảo vệ của structured bracket và owned protection.

<a id="ag611-625-writer"></a>
### AG611–625 · Kiểm đầu ra theo từng ID

[Biên nhận](ag_cases/preflight-611-625.json). Bộ kiểm tĩnh
[draft_preflight](ag_cases/draft_preflight.py) đánh dấu truy cập
AG_TRACE_PATH khi thiếu AG_WORKLOAD_RECEIPT_PATH. Nếu runner có
writer riêng, xác minh biên nhận thực so với JUnit. Bảy ca kiểm
cảnh báo và 62 bản thảo đối chứng đạt. Có 15 cờ tại lần chụp
AG611–625. Cần so kết quả sau sửa. Với AG624 và AG625 tách
hàm đọc, dữ kiện giả lập và replay trên public route.

Tính lại oracle AG551 đã sửa trên đúng 24 cấu hình đã ghim.
Fill, phí, lots, cash và reserve đều khớp phép tính độc lập.
AG606–610 đã cập nhật bản thảo. AG606 cần cấp fill_capacity
trước khi mô phỏng thay vì lấy volume làm trần khớp.
AG610 so giá theo hai chuỗi cùng VWAP, còn thiếu lần thực thi
tại điểm chạm giữa các fill. Chưa cộng ca engine.

<a id="ag544b-548-installed"></a>
### AG544-B, AG546–548 · Quyền giảm và số dư qua hai bản cài

[Biên nhận](ag_cases/verification-544b-548.json) tiếp
[đối soát nguồn](#ag544b-548). Trên 24d798a, mỗi bản cài đạt
108 ca AG và [96 ca khác chủ](../tests/q12116/test_gap_oco_owner_frontier.py).
Xác minh SHA wheel, ELF, origin, ID JUnit, từng workload và
oracle 84 ca chính. Ghi nhận riêng lần đỏ do đặt sai kỳ vọng
về thời điểm hủy SL và quyền reduce. Python và Rust V4/V5,
hai hướng, IOC và hai hạn GTD, depth 1 hoặc 2. Khi beta
không có inventory, lệnh reduce của beta không chiếm lot
của alpha. Thêm một lệnh hợp lệ của alpha để kiểm phần depth
còn lại, so phí và vị thế từng bar, NAV cuối. Chỉ kiểm beta
không có inventory trong ca này. Hai chủ có tồn cần AG607.

Hợp theo tên module và ID có tham số, mỗi vai trò có 2.225
ID AG và 108 ID Codex gồm 12 ca phí trước đó. Không nhân
đôi theo artifact hoặc coi các ID là số chiến lược độc lập.

<a id="ag549-565-installed"></a>
### AG549–565 · Tách quyền lệnh, thời điểm định giá và sổ tài khoản

[Phiếu](QUANTBT_AG_ROLLING_R546_R565_VI.md), [mô hình kiểm](ag_cases/reconcile_549_565.py)
và [biên nhận từng ID](ag_cases/verification-549-565.json).
Từ a535935 sang 24d798a, đối chiếu 17 nguồn đã niêm phong với
bản lưu, JUnit, trace, workload, wheel và ELF. Mỗi bản cài
đạt 443 ID, gồm 409 mới và 34 hồi quy. Trong 308 ca H1a,
dựng lại từ tham số và hằng số fixture, phát hiện 2.734
thay đổi từng trường. Bộ đếm này đo độ nhạy của phép đối
chiếu, không cộng thêm ca engine. Kho lưu có 541 tệp.

| Phạm vi | Kết quả trên hợp đồng đã chạy | Giới hạn của bằng chứng |
|---|---|---|
| OMA 549–553 | Xem cả thứ tự fill gốc khi mở lại. Lúc sửa stop ở bar 2 V4 đến tại Open, V5 đến tại Close. FOK 202 trả phí ngoài ngân sách mua được hai lot, IOC kế tiếp mua 101. Nếu tính phí trong ngân sách, IOC mua 100. Kiểm epoch và phí maker. | 549 đi thẳng qua session. Số lần gọi endpoint bằng 0. Không dùng giá đã sắp lại để suy thứ tự. |
| Q121 và OMA 554–558 | Giảm total qua hai lần sửa, kiểm bill và số dư hai chủ, maker/taker, quyền mandate khi close 1/2/8/9 lot, mark phục hồi và funding của đúng episode. | 556 chạy stream trực tiếp. 557 giữ FX cố định và đổi mark, cần ca dời FX riêng. 554 đổi opportunity tương lai sau guard của profile funding, không chứng minh funding tùy ý. |
| MAC và Q121 559–561 | Quyền từng alpha, custody bill sau revision 4, cash âm sau funding và deficit một lần ở bar 3. | Đối chiếu lượng nhận theo từng owner và cash theo fixture. Không mở rộng công thức sang tài khoản venue. |
| Q121 và RI 562–565 | Correction nhóm, khoanh vốn, phí đảo qua zero chia 3/5 và 2/5, biên IM một phần tám, PnL khi thay giá sau flat và đọc lại pickle. | 565 thay giá sau flat. Chưa chứng minh thay FX ngoại tệ sau flat. |

Giữ các lượt lỗi trước khi sửa phép kiểm. AG549 sai calendar,
550 dùng chung clock, 554 vượt profile, 560 đọc nhầm trường,
562 ép giá thiếu thành số, 565 dùng side dạng chuỗi và đổi
giá ngay tại lúc đóng. Không ghi nhận lỗi engine từ các lần đó.

<a id="ag557-fx-deadline"></a>
### AG557 · Kiểm FX đúng biên mandate

[Ca dời FX](../tests/q12116/test_joint_margin_fx_cutoff.py) và
[biên nhận](ag_cases/verification-joint-fx-557.json) nối
[kiểm stress](#ag549-565-installed). Hai trader, cùng pool,
shock mark 40, giữ FX 2, nhận FX tại check +5 ns. Tại cả
breach và arrival, đặt available sớm 1 ns hoặc đúng check
đều đủ điều kiện. Mark 65 khớp IOC giảm 2 lot tại 83, còn
67 quote, NAV 44, MM 15. Mark 100 không khớp IOC, còn 103
quote, NAV 326, MM 60. Cả hai feedback qua cold restore
tại C3 +10 ns. FX muộn 1 ns bị chặn với BAR1M_RISK_CAUSAL_ORDER
trước khi vào native. Giữ riêng 16 trường hợp thực thi và
8 trường hợp chặn. Phạm vi chỉ đổi clock khả dụng của FX.

<a id="ag566-570-installed"></a>
#### AG566–570 và AG566-B · Stop cũ, đảo chiều và tài sản giữ chỗ

[Phạm vi AG](QUANTBT_AG_ROLLING_R566_R585_VI.md) và
[biên nhận](ag_cases/verification-566-570.json) trên hai bản cài
24d798a. Mỗi bản đạt 183 ID AG (173 mới, 10 hồi quy) và 120 ID
[Codex](../tests/q12116/test_trailing_retained_stop.py).
[Mô hình độc lập](ag_cases/reconcile_566_570.py) dựng lại 142 bộ
đầu vào chính và phát hiện 2.594 lần sửa từng trường đầu ra trên
mỗi bộ kết quả. Không tính phép sửa trường thành ca backtest.

* AG566 và B chạy fast intrabar chronological, reference, Numba và
  Rust. Thay đỉnh cũ không đổi phí hay vị thế khi đảo chiều. Với
  stop đã có, chỉ quan sát Low 98 chưa thể xác định stop 95 còn
  hoạt động. Codex cho phút sau xuyên cả hai mức hoặc gap qua cả
  hai. Long từ 100, High 110, Close 106. NaN, 0, −1 và khoảng
  rộng 14 vẫn thoát tại 95. Khoảng 4 siết lên 102. Gap mở 92 khớp
  tại 92. Kiểm short đối xứng, hai path và phí 1/256. Chưa suy ra
  hành vi trailing V4/V5 từ route này.
* AG567 kiểm quote sau partial một lot. Việc qua hạn được tách
  sang AG567-B. AG568 giữ bill trên năm lot, tách thời điểm quote
  và receipt. AG569 phân biệt sửa bằng lượng đã khớp với lệnh đã
  terminal. AG570 kiểm quyền hủy của owner và thuật toán trong cả
  hai chế độ feedback.
* AG570 lượt đầu exit 143, thiếu JUnit rebuilt. Giữ nguyên log và
  chỉ tính lần chạy lại đầy đủ hai vai trò. Tổng phân biệt theo ID
  JUnit đạt 2.851 AG và 252 Codex mỗi bản. Kiểm SHA 547 tệp AG.

<a id="ag567b-575-installed"></a>
#### AG567-B và AG571–575 · Hạn của stop và quyền sử dụng tồn kho

[Biên nhận](ag_cases/verification-567b-575.json) và
[mô hình độc lập](ag_cases/reconcile_567b_575.py) nối
[đợt trước](#ag566-570-installed). Hai vai trò 24d798a đều đạt
154 ID AG (142 mới, 12 hồi quy) và 48 ID Codex. Đối chiếu
112 dòng chính, 108 bộ tham số thực sau khi bỏ nhãn thừa. Bắt
2.756 biến đổi từng trường kết quả. AG567-B có hai ID hồi quy
đích danh. Đã kiểm lại manifest của B ở 538, 543, 544, 566 và 567.

* AG567-B. [Điều kiện trong Rust](../rust/crates/quantbt-engine/src/orders/algorithms_v1/protection.rs)
  dừng từ deadline. Sau một lot tại t9, quote khả dụng t12 khớp
  thêm bốn lot, NAV 20.071 ngay cả khi nhận t14. Tại t13 hoặc
  t14, phần còn lại hết hạn GTD_EXPIRED, NAV 20.015. Có 16 ca
  qua restore tại t7, t9, t11 hoặc t13. Giữ lần AG direct-v1
  sai kỳ vọng, 14/26. Tại Codex, thiếu thư mục JUnit trong bước
  chuẩn bị đầu, đã giữ log và chỉ tính lần chạy đủ hai bản.
* AG571 H1a ghi qty_bad nhưng gửi cố định 0,05. Tám ID chỉ
  kiểm bốn chuỗi. [48 chuỗi Codex](../tests/q12116/test_amend_minimum_sequence.py)
  truyền đủ sáu mức đầu, hai mức tiếp theo rồi 1,1 để kiểm
  phục hồi. Kiểm mã reject 4, giá, trigger và lượng sau cả
  ba lệnh với ID gốc hoặc alias, có và không miễn minimum.
  Đây là phép kiểm handler trên lệnh chờ. FIFO sau partial,
  phí tối thiểu và revision phải kiểm riêng trên route có fill.
* AG572 giữ bảy lot trên ba mức, FOK reduce thiếu vị thế giữ
  depth cho probe. AG573 đối chiếu giá, tồn và phí khi tách
  print. AG574 H1a dời thời điểm khả dụng của print, độ trễ
  báo cáo cố định. Chưa chứng minh đảo receipt hai fill quanh
  amend. AG575 chặn depth cũ khi đổi lưới thực, giữ đối chứng
  alias. Đã giao AG571-B và AG574-B qua CHANNEL.
* Tổng theo JUnit mỗi bản là 3.005 ID AG và 300 ID Codex.
  Các ID có thể trùng hành vi. Đối chiếu SHA 553 tệp AG.

<a id="ag576-585-installed"></a>
#### AG576–585 · Phí, quyền dùng vốn và funding khi đóng một mã

[Biên nhận hai bản cài](ag_cases/verification-576-585.json),
[mô hình đối soát](ag_cases/reconcile_576_585.py) và
[32 ca hai mã](../tests/q12116/test_funding_close_two_symbols.py).
Mỗi bản đạt 248 ID AG và 32 ID Codex. Mô hình kiểm 169 dòng
chính và phát hiện 3.088 thay đổi riêng lẻ trên đầu ra. Đã
kiểm hash 563 nguồn AG. Tổng mỗi bản 3.253 ID AG và 332 ID Codex.
Số ID khác nhau không đo số hành vi mới.

* AG576–580 kiểm tài sản dùng để thu phí, hai ví quote, quyền
  sửa lệnh sau lãi, ngưỡng volume và rebate. Với charge bằng
  một đơn vị base, mua bốn lot một lần cho phép bán bảy, chia
  thành hai lần chỉ bán sáu. Với bước 500, rebate 499 chưa đủ
  quyền bán thêm, 500 đủ một lot.
* AG581–584 kiểm credit trước và sau sửa lệnh, reserve, phí và
  quyền tăng lượng trên effect đã nhận. AG582 còn thiếu chuỗi
  giảm rồi tăng trước receipt. 16 ca AG584 H1a kế thừa các
  trường hợp trong test_venue_amend_custody.py. Chưa suy ra
  quyền dùng cùng ID trên hai mã. Đã giao hai bổ sung qua CHANNEL.
* AG585 kiểm một mã khi funding và đảo chiều, gồm đối chứng
  REPLACE FOK bị từ chối vẫn giữ TP. Codex đóng hai lot long E
  tại 110, đúng 08:00 UTC. Short một lot F còn mở tại 190.
  Multiplier 10, F nhận 38. Series funding ghi chi dương. V4
  đã đóng E trước fixing nên ghi −38. V5 còn E tại fixing,
  ghi −16 với rate E +1% hoặc −60 với rate E −1%. Đổi riêng
  giá tương lai F từ 175 lên 235 giữ nguyên mọi giá trị tới
  fixing. Kiểm hai thứ tự mã, Python và Rust, direct và prepared,
  từng fill, funding, phí và NAV. Không suy parity paper/live.
* Lần thử đầu dùng lịch F chưa sắp xếp cho prepare_market.
  Lần hai nhân trực tiếp OrderSide với lượng. Cả hai lần dừng
  trong test, giữ log và JUnit riêng. Bản cuối kiểm guard lịch,
  sắp xếp dữ liệu cho prepared và dùng OrderSide.sign.

<a id="ag626-645"></a>
### AG626–645 · Kiểm thứ tự khớp, quyền chi và ranh giới rủi ro

[Phiếu 20 vòng](QUANTBT_AG_ROLLING_R626_R645_VI.md) nối
[AG606–625](#ag606-625) sau khi AG bàn giao AG625. OMA phụ trách
đường giá và thứ tự entry, stop, TP, quote, hiệu lực sửa lệnh.
Q121 đối soát quyền chi, nợ, phí, funding và thanh lý theo từng
phía. RI đọc đúng dữ kiện đã công bố. AG chạy hai bản cài a535935,
một worker, 1 GiB tăng thêm mỗi vòng, chừa 5 GiB và 100.000 inode.
Mỗi vòng lưu request thực, oracle độc lập, JUnit hai vai trò, trace,
đối chứng âm và cleanup. Đối chiếu cả tham số sau dựng request,
nhận diện hồi quy theo hành vi và tách receipt khỏi posting.
Thiếu tổ hợp thì ghi PARTIAL kèm guard và ca hợp lệ gần nhất.
Codex kiểm lại trên ứng viên trước khi nghiệm thu. Tại AG640,
AG báo số việc còn lại để chuẩn bị lô kế tiếp.

<a id="ag571b-584b-installed"></a>
#### AG571-B, AG574-B, AG582-B và AG584-B · Kết quả bổ sung

[Biên nhận](ag_cases/verification-571b-584b.json) và
[đối soát](ag_cases/reconcile_571b_584b.py) nối
[AG567-B và AG571–575](#ag567b-575-installed) cùng
[AG576–585](#ag576-585-installed). Cả hai bản cài 24d798a đạt
140 ID, gồm 47, 31, 32 và 30 theo thứ tự trên. Đối chiếu 120
dòng chính với 109 bộ tham số có hiệu lực sau khi bỏ lượng của
lệnh sửa không gửi. Phát hiện 2.152 biến đổi từng trường.
Kiểm lại chín manifest B và 567 tệp nguồn đã lưu.

* AG571-B truyền lượng thực, đo fill, phí và realized sau sửa.
  Ca giảm hợp lệ 0,29999999999999 còn 0,2 trên lưới 0,1.
  Sau partial sáu lot, sửa total dưới sáu bị từ chối, lần
  sửa tiếp theo tới bảy vẫn khớp một lot. Giữ riêng clock V4/V5.
* AG574-B bác bỏ giả thuyết chỉ có độ trễ cố định từ fill.
  Với latency 4 và print đầu tại t8 nhận ở t17, report tại
  t12 có thể đến ở t16 trước report của fill t8. Dãy posting
  và NAV giữ nguyên. Phép thử dùng receipt của nguồn thanh khoản.
* AG582-B giảm rồi tăng tại t7 và t10, print tại t11 trước hai
  receipt t12 và t15. Phần tăng của lệnh cạnh tranh đã làm mất
  ưu tiên. Với phí một đơn vị base, peer có hai đơn vị chỉ bán
  được một lot, phần còn lại khớp ở lệnh khác. Có warm và cold.
* AG584-B giữ account, request ID và order ID, thay riêng mã.
  Tại t19 effect chưa công bố. Tại t20 trả AMEND_EFFECT_MISMATCH
  nếu sai mã, nhận đúng effect cùng mã. Đây là kiểm hợp đồng
  adapter OKX và Binance, chưa xác nhận giao dịch thực.

<a id="ag586-600-installed"></a>
#### AG586–600 · Thứ tự khớp ở ranh giới và margin chung

[Phạm vi](QUANTBT_AG_ROLLING_R586_R605_VI.md),
[biên nhận](ag_cases/verification-586-600.json) và
[đối soát](ag_cases/reconcile_586_600.py). Mỗi bản cài 24d798a
chạy 15 module chung trong một tiến trình. Giữ nguyên JUnit, log,
trace và workload gốc của cả nhóm. Đủ 352 ID trên mỗi vai trò.
Kiểm membership và hash riêng từng vòng. Dựng lại 234 dòng chính,
bắt 4.412 thay đổi từng trường. 322 nhãn new do AG khai gồm các
lưới đã có, như AG586 và AG600. Không tính thành 322 hành vi mới.

* [24 ca BAR1M](../tests/q12116/test_bar1m_fixed_cancel_frontier.py)
  giữ nguyên mốc cancel cho hai nến chỉ khác High một tick.
  Tính thời điểm theo Fraction trên đoạn đi lên của OHLC và
  OLHC. Tại cả hai đầu khoảng phân biệt được, đỉnh thấp cho
  hủy trước chạm và đỉnh cao cho khớp trước hủy. Kiểm riêng
  thời điểm công bố, tiền và base ở cả hai chế độ feedback.
* AG587–590 kiểm gap của stop limit, phần TP còn lại, tranh
  capacity và OCO. Đối chiếu AG590 tách trường hợp client
  không có parent fill muộn. OCO theo fill giữ cam kết TP
  tới lúc khớp, nên số lần thu phí có thể khác OCO theo trigger.
  Cách chia child chỉ được kiểm trong profile đã ghim.
* AG591–599 kiểm epoch, sửa lượng, mark và FX, quyền giảm theo
  phía, fixing và correction. Tại AG598, fixing t14 dẫn hai
  fill ở t14, chỉ hai lot trước đó được hưởng. Tại t15 là tám
  lot, tới t16 còn bảy. Tách tiền posting với quyền đọc của
  client. AG599 dựng lại cả tiền khả dụng và hold từ revision
  cuối, kể cả khi revision trước đã làm lệnh terminal.
* [48 ca Open cố định vốn](../tests/q12116/test_gap_fixed_capital_owners.py)
  bổ sung cho AG600 vốn thay đổi tiền đầu phiên. Tại mỗi
  phía, giữ tiền, phí, hai owner và depth mười lot. Đổi giá
  Open quanh biên 20 tick bất lợi. Tại 19 tick, thoát theo stop
  a rồi z. Tại 20 và 21 tick, thanh lý z rồi a, cộng phí 1/128.
  Khi đã flat, đổi wick 22 sang 48 tick không đổi fill, phí
  và equity. Kiểm accounting audit trên V4/V5 Python và Rust.
* Bốn đối chứng đang giao riêng qua CHANNEL. AG589-B giữ capacity
  và đổi giá REPLACE, AG592-B chia print qua effect, AG596-B
  kiểm retry sau lần IOC rỗng và AG599-B tách phí giữa hai
  correction. Chưa xác nhận các tổ hợp này qua lô đã nhận.

<a id="wr01-08"></a>
#### WR01–08 · Tỷ lệ thắng sau phí và funding

[Phiếu giao AG](QUANTBT_AG_WIN_RATE_WR01_WR08_VI.md) ·
[Biên nhận source](ag_cases/win-rate-source.json) ·
[Quy ước](../docs/metrics/PUBLIC_REPORTING.md).

Tại nền 68a3612, Q121 giữ nguồn posting, OMA giữ matching và RI
đọc đúng tập các vị thế đã đóng. Không thay giá khớp, số dư, ngưỡng
hòa vốn hoặc mẫu số. Phạm vi sửa là PositionEpisodesV1 dùng chung
cho FillReplay, event, intrabar và bar có bằng chứng. Native financial
dùng bộ đếm và Fraction riêng. Không gán kết quả của đường này sang
đường khác. Đã đối chiếu worktree AG 04e38c7 và phối hợp b519fce.
Không ghi vào nguồn AG. CI và phát hành tạm dừng.

Wheel 24d798a trượt 24 trong 36 ca kiểm mới. Phí 0,1 cộng mười lần
cho tổng thấp hơn 1 khi cộng tuần tự, đủ biến một vị thế hòa thành
thắng. Đảo từ ba lot sang một lot với phí 0,4 làm phần phí mở lại
nhỏ hơn 0,1. Hai bút toán lớn bù nhau có thể nuốt khoản lãi hoặc
funding nằm giữa. Giờ mỗi nhóm posting ghi nhận được cộng chính xác
rồi làm tròn một lần ở độ chính xác báo cáo. Chia phí đảo theo tỷ lệ
hai lượng thực trước khi chuyển mỗi phần về binary64. Các dòng tiền
đang mở được giữ tạm tới khi chốt episode hoặc kết thúc quan sát.

Source cùng ELF đã ghim đạt 875 ca, thêm 24 ca V4 Rust qua orders
và strategy. Mỗi phía thử vào sáu lot một lần hoặc sáu lần, giữ giá
và thay phí quanh hòa vốn. Test ở cấp fact riêng kiểm một bước số
thực ở hai phía của 1, rebate, funding và gross. Chưa suy rộng sang
làm tròn tiền của venue hoặc sai số phát sinh trước khi thu posting.
AG kiểm độc lập toàn bộ WR01–08, gửi từng ID. AG602-B và AG604-B
trùng WR05–06 nên chỉ ghi một lần. Chờ nghiệm thu wheel trực tiếp
và wheel dựng từ sdist riêng trên đúng nội dung source.

<a id="ag601-605-installed"></a>
#### AG601–605 · Đáo hạn, báo cáo trễ và lệnh thay thế

[Phiếu](QUANTBT_AG_ROLLING_R586_R605_VI.md) · [Đối soát độc lập](ag_cases/reconcile_601_605.py)
· [AG601–602](ag_cases/verification-601-602.json) · [AG603–605](ag_cases/verification-603-605.json).
AG gửi 80 ID gồm 70 nhãn mới và 10 hồi quy. Hai bản cài 24d798a
trước sửa win rate đều đạt 24 + 56. Kiểm SHA, JUnit, từng dòng
workload và trace. Đối chiếu độc lập 48 cấu hình chính và nhận ra
580 thay đổi đơn trường. Không coi lưới kế thừa là hành vi mới.

- AG601 giữ hai claim 5, không lặp bút toán khi đổi chủ tại t16
  hoặc t17. Không chứng nhận biến đổi mark tạm chưa được gửi.
- AG602 có một action hoàn tất tại t29 với +135. Khoản −106 của
  action còn lại vào mẫu tại t33, tổng còn +29. WR05 kiểm trực
  tiếp tỷ lệ và dịch riêng giờ nhận.
- AG603 so dấu sửa claim khi hai phía đối nhau. AG604 tái lập
  tiền sau FX và phí, tổng +78 hoặc +62. WR06 riêng cho trễ FX.
  Chưa chứng minh mọi thứ tự correction và holder.
- AG605 tái lập ngân sách 3 rồi 5 lot, số lot thật và phí tại
  biên GTD V4/V5. Sử dụng lưới đã có. Tên test mới không tăng
  độ phủ hợp đồng. Bản gửi đầu lỗi helper được giữ. Lần kiểm
  AG603–605 đầu chặn trước chạy do source win rate thay đổi.
  Kiểm lại toàn bộ package cài cũ theo SHA rồi chạy với cùng ELF.

Không suy nghiệm thu bản sửa 40cfa91 hay parity sàn. Đã kiểm
587 file nguồn lưu. Tổng 3.825 ID AG và 404 Codex trên mỗi vai
trò của chuỗi trước sửa. Không gộp số liệu khác ứng viên.

<a id="ag589b-599b"></a>
#### AG589-B, AG592-B, AG596-B và AG599-B · Biên khớp và sổ tiền

[Đối soát](ag_cases/reconcile_589b_599b.py) · [Biên nhận](ag_cases/verification-589b-599b.json).
Trên mỗi bản cài 24d798a đạt 98 ID gồm 90 nhãn mới và tám hồi quy.
Đối chiếu độc lập 76 cấu hình chính và phát hiện 828 thay đổi đơn
trường. Tổng 3.923 ID AG, 404 ID riêng Codex trong chuỗi trước sửa.
Rà 591 tệp kiểm định. Đếm theo định danh JUnit, không theo số hành vi.

- Với capacity ba lot, IOC lấy một trước làm FOK ba lot không đủ.
  Nếu FOK đủ điều kiện đi trước thì khớp trọn. Khi FOK không khớp,
  TP cũ xử lý hai lot sau IOC. Đã đổi một tick và đảo thứ tự gửi.
- AG592-B chia print hai bên lúc giảm lượng. Receipt đầu dời tới t31
  có thể đến sau receipt t30 của lệnh khác. Kiểm cả hai owner.
- AG596-B sau lần đầu không có depth, funding ròng −9 hoặc +9 đưa
  NAV về 1 hoặc 19. Với MM 13,2 chỉ nhánh NAV 1 dùng được mandate.
- AG599-B giữ phí revision cuối bằng 2, đổi phí trung gian 1, 3, 5.
  Sổ client t15 thay đổi, NAV cuối vẫn 806. Giữ lần lỗi của fixture
  đối với đơn vị cent, độ dài chuỗi và ID của lệnh khác.

AG606 chưa nghiệm thu. Bản đầu có bốn sai kiểu dữ liệu và bốn lần
chạm guard đồng hồ V5. Đã yêu cầu AG bảo toàn số lượng thực và
thêm bar đệm, kiểm lại hai clock và khoảng trống bảo vệ sau TP.

<a id="ag606-610-installed"></a>
#### AG606–610 · TP từng phần, stop qua gap và VWAP

[Phiếu](QUANTBT_AG_ROLLING_R606_R625_VI.md) · [Đối soát](ag_cases/reconcile_606_610.py)
· [Biên nhận](ag_cases/verification-606-610.json).
Ghim AG 04e38c7 với hai bản cài a535935, chạy lại hai vai trò
24d798a trước sửa win rate. Đạt 128 ID mỗi vai trò, gồm 118 nhãn
mới theo AG và 10 hồi quy. So riêng 90 cấu hình, gồm nhánh partial
của AG606 và hai cặp VWAP của AG610. Phát hiện 1.194 thay đổi đơn
trường trong dữ liệu đối soát. Tổng trước sửa đạt 4.051 ID AG và
404 ID Codex theo JUnit. Kiểm 596 tệp nguồn lưu.

- AG606 vào bốn lot, TP hai hoặc ba lot hủy SL theo chính sách
  OCO đã chọn. Qua gap còn hai hoặc một lot chịu rủi ro. V4 và
  V5 có mốc vào riêng. Yêu cầu AG606-B kiểm số lượng gốc trước
  làm tròn. Xem [cảnh báo về phần dư](../docs/ohlcv_execution.md).
- AG607 kiểm thứ tự giảm trước tăng trong fixture tranh bốn lot.
  Giá vốn beta tính từ fill. AG608 kiểm chuyển một lot giữa lần
  chốt lời và lần chạm stop, cùng thứ tự hai owner. Chưa suy từ
  fixture này ra mọi phép sửa TP hay FIFO tổng quát.
- AG609 giữ stop đã kích hoạt sau hồi giá, tách TP 115 và 116.
  AG610 chỉ kiểm hàm tính mức, chưa có matcher giữa hai fill.
  Giao AG610-B kiểm route thực thi hoặc chỉ ra guard cụ thể.

Giữ các lần đỏ do đồng hồ, kiểu dữ liệu và kỳ vọng trong fixture.
Bộ kiểm không chứng nhận bản sửa win rate 40cfa91 hoặc parity venue.

<a id="wr01-source-ag646"></a>
#### WR01 · Kiểm độc lập win rate khi chia lệnh vào

Theo [gói WR01–08](QUANTBT_AG_WIN_RATE_WR01_WR08_VI.md), Q121 sở hữu
phí và episode, OMA kiểm fill, RI đọc tỷ lệ theo đơn vị đã đóng.
[Fixture AG646 v2](ag_cases/wr01_646.py) và [biên nhận đối chiếu](ag_cases/verification-wr01-source.json)
tách riêng khỏi registry hồi quy trước sửa.

- Hai bản cài a535935 cùng trượt 12/32 ca v2. Phí cộng tuần tự
  có thể đổi phân loại lãi, hòa, lỗ dù NAV hiển thị vẫn bằng nhau.
  V1 có thêm hai thất bại do kiểm sai đường dẫn sai khác H3
  trong đối chứng âm. Giữ JUnit của cả hai lần.
- Source 40cfa91 với ELF 96d246d84d đạt 30/32 v1, 32/32 v2.
  Đối chiếu ID và tập lỗi từng bản. Dựng lại 28 ca engine V4 Rust
  orders và strategy từ chiều, giá, lượng và phí thực ghi từng fill.
  Cộng phí bằng Fraction, làm tròn một lần khi xuất binary64, kiểm
  net PnL và win rate với điều kiện lãi dương. Bốn ca còn lại kiểm
  ở lớp báo cáo và đối chứng. Giữ log lần kiểm đường dẫn dừng trước
  pytest. Chờ chạy v2 trên hai bản cài sau sửa trước khi đóng WR01.

<a id="wr01-03-installed"></a>
#### WR01–03 · Đối chiếu hai bản cài tại 60fb0d8

[Biên nhận từng vai trò và từng lần đỏ](ag_cases/verification-wr01-03-installed.json).
Nguồn 60fb0d8 chứa runtime 40cfa91. Wheel trực tiếp và wheel từ
sdist cùng SHA-256 3945582f7c75…, 899 tệp đối chiếu mỗi bản,
ELF 96d246d84d…. Mỗi vai trò đạt 875 hồi quy và 24 ca public V4.
Bộ AG bổ sung giữ riêng từng version, đối chiếu ID JUnit, hash
fixture, origin và tập lỗi với hai bản cài a535935.

| Gói AG | Trước sửa | Ứng viên | Quyết định |
| --- | --- | --- | --- |
| [WR01 v2](ag_cases/wr01_646.py) | 20/32 | 32/32 | Đạt phạm vi chia lệnh vào, thay thế trạng thái chờ installed phía trên. |
| [WR02 v2](ag_cases/wr02_647_v2.py) | 9/12 | 10/12 | Rebate đạt. Một lỗi fixture truyền observation_cutoff_ns thay cho observed_at_ns. Một lỗi kinh tế cần WR02-B. |
| [WR03 v1](ag_cases/wr03_648_v1.py) | 15/30 | 28/30 | Giữ hai sai khác V4 và yêu cầu WR03-B xác định chính sách lượng tử. |

**WR02-B, Q121 accounting.** Mua một lot giá 100 và chín lot
giá 101, bán mười lot giá 101. Tổng phí 1, gross bằng
1010 − 100 − 909 = 1. Kết quả hòa bị xếp lỗ. Dùng giá vốn
binary64 100,9 trong (101 − 100,9) × 10 − 1 tái hiện đúng sai
số −5,684341886080802e−14. Kiểm ở producer realized trước khi sửa,
đối chiếu lệnh gộp, đổi thứ tự, hai chiều, partial và giá kế cận.
Không dùng epsilon để che sai lệch. Giữ v2 khi AG cập nhật fixture.

**WR03-B, Q121 reporting.** Đảo chiều 3:1 long sang short và 1:7
short sang long. Từ phí thực ghi, Fraction kiểm lại được cả hai
kết quả. AG giữ phân số cho tới khi xuất mỗi trường, còn engine
làm tròn phí chia cho từng chân rồi tính tổng phí và net từ các
trường binary64 đã ghi. Hai ca vẫn thắng 2/2, khác một bước
biểu diễn. Yêu cầu đối chứng quanh hòa vốn và đóng/mở riêng,
giữ phép so sánh gốc tới khi chốt quy tắc làm tròn.

<a id="wr02v5-04-installed"></a>
#### WR02 v5 và WR04 v1 · Đối chiếu hai bản cài tại 60fb0d8

[JUnit và hash](ag_cases/verification-wr02v5-04-installed.json).
[WR02 v5](ag_cases/wr02_647_v5.py) đạt 12/12 mỗi bản, nền cũ
10/12. Fixture dùng hợp đồng action hợp lệ, tách kiểm phí mười lần
0,1 trên cùng giá vốn 100 với hai lần thoát và kiểm rebate. Vì
chuỗi fill đã đổi, giữ WR02 v2 và lỗi giá vốn WR02-B riêng.
[WR04 v1](ag_cases/wr04_649_v1.py) đạt 18/18 mỗi bản, nền cũ
13/18. Đối chiếu funding hai dấu, giá trị nhỏ giữa hai số lớn
bù nhau, correction và restore. Khi chạy lại, đặt bản sao fixture
trong package tạm có đường dẫn module tới tests/q12116 của ứng viên
để nạp đúng ba helper tương đối. Giữ ELF 96d246d84d và kiểm origin.

Tổng WR01–04 theo bản mới nhất của từng fixture đạt 90/92 mỗi
vai trò. Hai ca còn lệch thuộc WR03. WR02-B vẫn mở ngoài mẫu
này. Không cộng lại các lần sửa fixture vào độ phủ.

<a id="wr05-07-installed"></a>
#### WR05–07 · Tỷ lệ thắng theo thời điểm nhận và đơn vị quan sát

[Đối chiếu ID, JUnit và SHA](ag_cases/verification-wr05-07.json).
Hai bản cài 60fb0d8 cùng ELF 96d246d84d, trước thay đổi giá vốn.
Đối chiếu từng ID với hai bản AG a535935, kiểm 53 kết quả mỗi vai trò.
Nạp helper tương đối từ tests/q12116 cùng nội dung với AG.

- [WR05, AG602-B](ag_cases/wr05_602b_v2.py) đạt 22/22. Ở t33
  khoản +135 đã công bố, khoản −106 chờ cả spot và receipt cuối.
  Dời receipt từ t33 sang t34 đổi tỷ lệ 1/2 thành 1/1.
- [WR06, AG604-B](ag_cases/wr06_604b_v2.py) đạt 24/24. Ở t37
  độ trễ FX 0 và 2 cho hai action, 3 cho một, 5 cho mẫu rỗng.
  Khi không có mẫu, tỷ lệ chưa xác định. Kiểm cả restore và
  thiếu FX basis. Mỗi mã bổ sung trên chỉ tính một lần.
- [WR07, AG650](ag_cases/wr07_650_v2.py) đạt 7/7 ở reducer.
  Trên cùng fixture có 3/5 episode, 1/2 action, 2/6 kỳ kể cả
  quan sát đầu bằng baseline và 2/3 kỳ có return khác 0.
  Đây là các mẫu số khác nhau. Không suy từ đó ra mọi lịch NAV.

Giữ lần đầu AG dùng cutoff chưa bao gồm spot, thiếu financial clocks
và bỏ quan sát ban đầu. V2 là phiên bản đối chiếu. Chờ WR08 và
hai kiểm tra bổ sung về giá vốn cùng quy tắc làm tròn.

<a id="ag652-671"></a>
### AG652–671 · Kiểm tương tác và đối soát phần còn thiếu

[Phiếu 20 vòng](QUANTBT_AG_ROLLING_R652_R671_VI.md) nối AG645.
ID 646–651 đã cấp cho WR. Đối chiếu 20 fixture có cùng SHA trên
AG 04e38c7, cây phối hợp b519fce và cây tích hợp 219619d. OMA
giữ quyền lệnh và thời điểm khớp, Q121 giữ số dư và phân bổ,
RI đọc theo cutoff. AG chạy hai vai trò a535935, Codex kiểm
độc lập trên ứng viên, giữ lỗi cũ, phân biệt helper, guard, engine
và kiểm ID thực sự chạy đến assertion. Dùng một worker, mỗi vòng
tăng tối đa 1 GiB, chừa 5 GiB và 100.000 inode. Exit từng vòng
cần oracle từ request, ca âm, JUnit, SHA và cleanup. Exit lô cần
ma trận và xử lý nhánh còn thiếu, không đếm lại cùng ca. Không
đổi policy hoặc mặc định. CI và phát hành vẫn dừng.

<a id="wr02b-ag615"></a>
#### WR08, WR02-B, WR03-B, AG606-B, AG610-B và AG611–615

Tiếp nhận từ AG 04e38c7 trên a535935, đối chiếu tại 219619d,
phối hợp b519fce. Q121 giữ giá vốn, posting và số tiền còn lại.
OMA giữ khớp và revision. RI đọc số liệu theo cutoff, không khớp lại.
Hai bản cài đối chứng 60fb0d8 dùng ELF 96d246d84d. So từng ID
với JUnit gốc của cả hai vai trò. Khi chuyển fixture ra ngoài
package, sửa đường import helper của WR08 và AG606-B sang
`tests.q12116`, giữ lần lỗi collection và giữ nguyên assertion.

| Phạm vi | Kết quả trên mỗi bản đối chứng trước sửa Rust |
| --- | --- |
| [WR08 v3](ag_cases/wr08_651_v3.py) | 15/15. Reader lạnh đọc đủ bốn trang và kiểm không nạp engine. Giữ hai lần AG chưa đạt vì thiếu trang và môi trường đọc. Đặt `AG_CAND_TOOLS_DIR` là thư mục gốc worktree khi chạy. |
| [AG606-B](ag_cases/ag606b_signed_residual.py) | 14/14. Lượng khớp có dấu, sibling bị hủy và phần dư sau gap, kể cả 2,5 và 1,25. |
| [AG610-B](ag_cases/ag610b_stop.py) | 12/12. Stop hoạt động giữa hai lần vào, giảm đúng vị thế. Giữ đối chứng không stop và tách resolver khỏi matcher. |
| [AG611](ag_cases/test_ag_r611_algorithm_depth_age.py) và [AG612](ag_cases/test_ag_r612_algorithm_feedback_budget.py) | 32/32 và 28/28. Tuổi giá, thứ tự nhận, khối lượng TWAP sau ACK và biên deadline. AG611 direct v1 sai chuỗi kiểm mutation, dùng v2 với cùng ID như rebuilt v1. |
| [AG613](ag_cases/test_ag_r613_algorithm_quote_commitments.py) | 36/36. Phí tối thiểu khi tách fill và quyền dùng một đơn vị quote cuối. |
| [AG614](ag_cases/test_ag_r614_chase_reopen_priority.py) và [AG615](ag_cases/test_ag_r615_chase_revision_races.py) | 32/32 và 30/30. FIFO sau post-only, reset epoch, print lặp, hai revision và race hủy. |
| [WR02-B v2](ag_cases/wr02b_647b_v2.py) | 42/46 sai như AG trên a535935. Sai số giá vốn tác động PnL đã và chưa thực hiện, cash, equity và số giao dịch hòa. |
| [WR03-B](ag_cases/wr03b_648b_model_a.py) | Giữ nguyên 6/18 lệch trên a535935 và 3/18 lệch trên 60fb0d8 so với giả thuyết A. Cả 12 quan sát engine của 60fb0d8 khớp C, 4 ca biên cùng 2 guard đạt. |

[Hợp đồng V1](../docs/metrics/REPORTING_CONTRACT_V1.md) phân bổ
từng phần phí như hai posting riêng rồi cộng từng thành phần và
tính net. Mô hình A giữ phân số đến tổng phí episode. Ở ca 1:7
short sang long, phí thứ hai theo V1 là 1,3930000000000002, theo
A là 1,393. Giá phẳng 3:1 cũng tách hai quy tắc. Không đổi ngưỡng
hòa hoặc tự chuyển policy. Giữ các phép thử giả thuyết A ngoài
roster đòi tất cả xanh.

Với vốn 10.000, phí đầu 1, đóng từng lot, 16/24 ca bổ sung
sai cash trước sửa. Tám ca đóng một lần có cash đúng nhưng sai
realized. [Oracle cash độc lập](../tests/q12116/test_fill_replay_cash_partitions.py)
dùng tổng dòng tiền khi về flat. [Đối chứng giá vốn](../tests/q12116/test_fill_replay_basis_precision.py)
giữ hai phía, một bước binary64 quanh phí 1 và đổi chiều.
[Thoát bù nhau](../tests/q12116/test_offsetting_exit_precision.py)
gồm hai lần thoát 117 và 85. [Readback](../tests/q12116/test_realized_readback_precision.py)
giữ phần dư phép trừ hai số tích lũy. [Stop giữa hai lần vào](../tests/q12116/test_between_entries_stop.py)
kiểm cả V4/V5 Python và Rust với hai đường giá.

- [WR02-C](ag_cases/wr02c_647c_v1.py) mở rộng kiểm cash. Trên
  60fb0d8, 32/36 ca không đạt, hai đối chứng 8 lot và hai kiểm
  mutation đạt. Các phân hoạch trùng oracle riêng chỉ tính theo
  bộ kiểm, không cộng thành số lỗi độc lập.
- [WR03-C](ag_cases/wr03c_648c_funding.py) tách giả thuyết khỏi
  hợp đồng. V1 của AG truyền ba keyword không tồn tại và thiếu
  position ở sáu ca, gây TypeError cả trên a535935 lẫn 60fb0d8.
  Đổi duy nhất lời gọi sang `funding(symbol=0, position=b, cost=0.01)`.
  Mô hình C đạt 22/22 trên cả hai bản cài 60fb0d8, gồm mười lần
  funding, hai biên kề và hai hướng đảo chiều. Giữ lỗi fixture
  riêng khỏi sai lệch kinh tế. Không ngoại suy sang venue.

#### AG616–620 · Quyền đóng và thanh lý

Trên từng bản cài trước sửa, 144/144, cùng danh sách ID với AG.
Giữ lần AG619 direct v1 nhầm phí cơ sở theo lot và AG620 direct
v1 đọc đối tượng thay vì số lot. V2 direct cùng rebuilt v1 đã
đối chiếu lại. Đây là kết quả theo fixture mô phỏng.

| Mục | Số ca mỗi vai trò | Điều kiện |
| --- | ---: | --- |
| [AG616](ag_cases/test_ag_r616_protection_cash_partition.py) | 40 | Quyền đóng lot cuối và tiền giữa các nhánh bảo vệ |
| [AG617](ag_cases/test_ag_r617_protection_book_recovery.py) | 36 | Khôi phục book và thứ tự kích hoạt bảo vệ |
| [AG618](ag_cases/test_ag_r618_protection_maintenance_race.py) | 32 | Thứ tự sửa lệnh và thanh lý tại biên maintenance |
| [AG619](ag_cases/test_ag_r619_spot_liquid_owned_reduction.py) | 20 | Lượng spot thực có sau nợ và phí base, IOC và FOK |
| [AG620](ag_cases/test_ag_r620_netted_risk_attribution.py) | 16 | Funding tại fixing, closeout, phân bổ vị thế bù trừ và NAV |

#### WR02-B–WR08 và AG611–620 · Kết quả trên d2b2

[Biên nhận hai vai trò](ag_cases/verification-wr02b-joint.json).
Cùng core `94e49ef0`, sdist `f2d40b18`, ELF `d2b2adb0`, 899 tệp
khớp source. Mỗi vai trò đạt 1.321 lượt theo roster, thêm 24 ca cash.
Các lượt kiểm lại có trùng ca nên không cộng dồn thành số ID duy nhất.
AG611–620 đạt 302/302. WR02-B đạt 46/46, WR02-C 36/36, WR03-C 22/22.
Giữ nguyên ba khác biệt giả thuyết A trong 18 ca WR03-B, cả 12 quan
sát engine khớp hợp đồng C. Rust workspace đạt 1.954 ca và 12 ca
input stream đạt khi chạy riêng đúng thứ tự. Giữ log lỗi thiếu NumPy
ở lượt đầu. Đã thu hồi 1.146.957.824 byte theo chênh lệch ổ đĩa.

Giới hạn mới phát hiện trên cả hai vai trò gồm 76/88 ca hòa vốn gộp
và 34/40 ca tách lệnh với nhiều multiplier bị phân loại sai. Giữ
bản này làm đối chứng. Q121 xử lý phần dư khi phân bổ giá vốn,
khi nhân hệ số hợp đồng và khi cộng dồn. RI kiểm báo cáo theo dấu
thật, kể cả hai mức phí liền kề. Không dùng dung sai để biến một
khoản lãi hoặc lỗ thật thành hòa vốn.

<a id="ag621-645-installed"></a>
#### AG621–645 · Kiểm lại kết quả trên bản cài

[Biên nhận và nguồn theo ID](ag_cases/verification-ag621-645.json).
Nguồn AG 04e38c7, baseline a535935, kiểm lại trên direct và
rebuilt của 18d816d, core 94e49ef0 và ELF d2b2adb0. Đạt 439/439
mỗi vai trò, gồm 399 ca mới và 40 hồi quy. Khớp danh sách ID,
nguồn helper, origin, workload từng ca và hai JUnit. Không có
chênh lệch workload so với bản AG trên các trường đã xuất trừ
định danh test và vai trò. Hai lượt cài không nhân đôi độ phủ.

| ID | Ca mỗi vai trò | Phạm vi đã kiểm |
| --- | ---: | --- |
| AG621–625 | 44 | Nợ nhập, receipt vị thế và FX, lịch sử revision |
| AG626–630 | 112 | Đường nội nến, tick TP, maintenance và trailing qua gap |
| AG631–635 | 98 | BAR1M, bảo vệ, funding và maintenance qua nhiều market |
| AG636–640 | 115 | FOK, chase, quyền dùng depth, reconnect và đổi grid |
| AG641–645 | 70 | Hedge, funding, closeout và risk theo phía |

Số trên gồm kiểm helper và oracle. AG624-B, AG625-B, AG629-B
kiểm bổ sung trên luồng thực, tách khỏi kết quả này. Q121 giữ
ledger và cutoff, OMA giữ quy tắc khớp, RI giữ readback. Không
suy rộng sang dữ liệu venue hoặc tự động kế thừa sang ELF mới.
Dọn bốn thư mục tạm, giữ 286 tệp bằng chứng, dung lượng trống
tăng 5.206.016 byte.

<a id="wr-zero"></a>
#### WR-D3 · Phân bổ phần dư và đối chứng cash

[Biên nhận a0bc03c7](ag_cases/verification-flat-zero.json).
Khi đóng từng phần, tính phần lớn hơn của sai số giá vốn trước,
lấy phần kia bằng hiệu. [88 ca](../tests/q12116/test_fill_replay_flat_zero.py)
từ 76 sai xuống 0 trên mỗi vai trò. Rust kiểm thêm 2.016 cách chia
lần đầu. Workspace đạt 1.955 và 12 ca luồng nhập chạy riêng sau
khi bổ sung đủ 899 tệp SDK vào bản sao. Lưu lần thiếu SDK làm lỗi
import và 12 lỗi dây chuyền. Cả hai vai trò đạt 1.458 ca bắt buộc,
tách ba sai khác của giả thuyết A.

Hypothesis phát hiện seed 546, ba mã bốn bar. Sau hai phí, cộng
phân số chính xác cho 999999,9349742525. Oracle cũ làm tròn sau
từng lần trừ cho 999999,9349742526, đổi hash trạng thái ở sequence
4. Đã sửa [oracle độc lập](../reference/python/fill_replay_v2_oracle.py)
và ghim [hai khoản phí](../tests/q12116/test_fill_replay_canonical_boundary.py).
Giữ phép so hash, kiểm lại 13 dòng của seed, hai lượt 17 ca và
997 ca hồi quy mỗi vai trò. Lưu lần CLI không nạp plugin.
Dung lượng trống tăng 1.046.507.520 byte sau cleanup.

AG kiểm lại WR-D3 trên d2b2 còn 7/23 ca sai. Kiểm trên a0bc03c7
cùng core 2741e044 còn 3/23, gồm hệ số 0,1 hai phía và hai mã
xen kẽ. Chưa ký phần này, cần kiểm sổ tổng và từng vị thế.

<a id="wr-scaled"></a>
### WR-D3 · Hệ số hợp đồng và các lần đóng bù trừ

Q121 kiểm riêng sổ linear trước khi thay bộ đọc. Mua rồi bán cùng
các mức giá theo partition khác nhau phải cho lãi gộp bằng 0 với
cả hai phía. 34/40 ca mới sai trên ELF a0bc03c7. Khi nhân phần giá
vốn còn lại với hệ số không biểu diễn chính xác, một phần dư bị mất.
Giữ phần dư của cả hai tích qua từng posting vào cash, realized và
từng mã. Kiểm fingerprint khi chỉ đổi phần dư. Đây vẫn là phép tính
binary64 với ba phần dư hữu hạn. Không làm tròn PnL về 0 theo ngưỡng.

[40 ca](../tests/q12116/test_fill_replay_multiplier_zero.py) và
[biên nhận](ag_cases/verification-wr-scaled.json) trên core 94e49ef0,
native f6bb28a8 và ELF a4da3cbe, CP312 dev offline. Mỗi vai trò đạt
1.498/1.498 bắt buộc, gồm 997 hồi quy. WR03-B giả thuyết A giữ riêng
15/18, ba ca khác khớp hợp đồng C về phí. Rust đạt 1.956, 12 ca
đòi input riêng được gọi độc lập thành công. Giới hạn 6 GiB, giữ
5 GiB và 100.000 inode. Sau thu hồi bản sao và target riêng, dung
lượng trống tăng 1.017.569.280 byte. Vẫn cần kiểm bộ đọc liên mã.

<a id="ag656-margin"></a>
### AG656 · Phân biệt lệnh được nhận và khớp bị từ chối

OMA và Q121. Trên V4/V5 với fill capacity, bốn ca sai ở cả Python và
phép chiếu Rust. REPLACE FOK 2 lot tại 64 cần 8 IM và 2 phí. Peer IOC
cần 5. So vốn 14 với 15. Dùng giá 64 từ request, giữ nguyên bản gốc
của AG có chú thích cũ ghi 128. Khi từ chối lúc khớp, lượng chờ về
zero, giữ nguyên receipt nhận command và các fill trước đó. Kiểm hai
phía, IOC và GTC qua [16 ca](../tests/q12116/test_capacity_match_rejection.py).
Xem [cách đọc](../docs/ohlcv_execution.md) và
[biên nhận](ag_cases/verification-ag652-656.json).

Mỗi bản cài core 2741e044, ELF a0bc03c7 đạt 181 ca, gồm AG652–656
và 624-B, 625-B, 629-B. Trong đó 165 mới và 16 hồi quy. Hồi quy
riêng đạt 796 ID, gồm 611 lượt đầu, 100 public cold không JIT và
85 projection cold sau bổ sung import cho loader. Giữ 185 lỗi setup
lần đầu. Core trung gian đóng gói qua lane check, bản ghép đóng gói
lại qua main. Dung lượng trống tăng 59.891.712 byte sau cleanup.
Không chuyển biên nhận này thành xác nhận mọi lệnh OCO hay venue.

<a id="ag672-679"></a>
### AG672–679 · Kiểm chéo quyền giảm và tiền đang giữ

[Phiếu tám ID](QUANTBT_AG_ROLLING_R672_R679_VI.md). Sau AG671, ưu tiên
các tập con của lệnh chờ có thể làm đổi giá vốn, sự cách ly hai phía,
phí, reset và quyền dùng thanh khoản. Tám fixture cùng nội dung trên
cây AG và cây tích hợp. Q121 giữ sổ, OMA giữ quyết định khớp, AG tự
xây oracle và kiểm bản sửa. Codex chịu trách nhiệm nhận, sửa và chạy lại.
Kết thúc bằng ma trận có cả các ca chưa đạt, giữ pin riêng cho từng lần.

<a id="wr-episode-multi"></a>
### WR-D3/D4 · PnL từng mã khi các lần đóng xen kẽ

Q121/metrics. Với mã A đóng một phần, B ghi lời hoặc lỗ rồi A đóng
hết, phép trừ hai số tổng tài khoản có thể làm đổi dấu ở điểm hòa vốn.
Ghim hệ số theo thứ tự mã vào identity của audit FillReplay V2 nhiều
mã. Khi lượng thực khép kín, tách đảo chiều tại zero, kiểm giá trị các
fill của từng mã với sổ tổng rồi tính net theo phí và funding đã ghi.
Giữ cách đọc cũ khi archive thiếu hệ số hoặc lượng chỉ về gần zero.
[Hợp đồng](../docs/metrics/REPORTING_CONTRACT_V1.md) và
[biên nhận](ag_cases/verification-wr-interleaved.json).

- 12/36 ca liên mã sai trước sửa. Trên core b0da76d4 và ELF a4da3cbe
  đạt 36/36. WR-D3 từ 7/23 sai trên d2b2 xuống 3/23 trên a0bc03c7,
  sau sửa đạt 23/23. AG656 đạt 30/30 và AG kiểm lại độc lập.
- Mỗi bản cài đạt 1.297 hồi quy và ca mới, 23 WR-D3, 30 AG656,
  22 ca identity và hai ví cùng NAV, 14 WR-D4 và 16 AG656-B.
  Các số là lượt chạy, có đối chứng lặp giữa các lô. Kiểm đủ
  899 tệp, hash ELF, JUnit và manifest AG. Sau seal, file WR-D4
  tại AG từng khác bản chạy ở hai dòng helper. Dùng test_copy v4
  đã ghim, AG đã phục hồi và Codex kiểm byte. Giữ lỗi setup cũ.
- Slot main dựng lại core qua hai đường. Dung lượng trống tăng
  69.165.056 byte khi thu hồi scratch. Không chứng nhận release.

<a id="ag657-666"></a>
### AG657–666 · Hai lô nghiệm thu độc lập

[Biên nhận](ag_cases/verification-ag657-666.json). Mỗi bản cài b0da76d4,
ELF a4da3cbe đạt 117 và 107 ID. Kiểm đối chiếu JUnit theo tên ca,
hash nguồn, helper, import origin và nội dung workload. Trong đó AG
phân loại 204 mới và 20 hồi quy. Không cộng lời gọi lồng nhau thành
ca. AG662 qua alias không hiện trong bộ đếm cũ, đã ghim hash helper
maintenance. Tách giả định hồi quy helper với ca khớp thực.

AG661 v1 có sáu kỳ vọng sai do quên phí 2 của lệnh 20. Còn 1 có
thể chi sau khi giữ 4 trên số dư 7. V2 sửa số tiền nhưng hai nhánh
khác NAV. [12 ca bổ sung](../tests/q12116/test_wallet_funding_equal_nav.py)
kiểm NAV 1.003 ở cả hai nhánh, thay đúng funding theo ví có FX 2 và 1.
Lệnh phải dùng tiền ở đúng ví tại arrival. Giữ AG657-B riêng vì bộ
gốc không phủ cùng lịch nhận. Đã tăng 40.960 byte trống sau cleanup.

<a id="ag667-671"></a>
### AG667–671 · Funding, FX và expiry

[Biên nhận](ag_cases/verification-ag667-671.json) trên core b0da76d4,
ELF a4da3cbe. Codex chạy lại đúng ID, kiểm hash helper và cả workload
qua hai bản cài. Kết quả mỗi vai trò có 90 ca mới, 10 hồi quy, không
lệch nội dung giữa hai bản hoặc so với biên nhận gốc.

| ID | Ca đạt | Điều kiện kiểm |
|---|---:|---|
| AG667 | 14 | Gắn bill đến muộn vào đúng episode trước khi mở lại, cả khôi phục BAR1M |
| AG668 | 16 | Tách sửa giá và FX, kiểm return bằng phân số và cutoff |
| AG669 | 20 | Thay lúc nhận một khoản trong chuỗi action, giữ nguyên số dư cuối |
| AG670 | 12 | Hai quyền cùng đáo hạn, chỉ một đã chi, sửa sau khôi phục |
| AG671 | 38 | Hoán vị ba khoản funding triệt tiêu gần hết, kiểm tiền và báo cáo |

AG669 giữ lần sai của fixture trước khi phân biệt receipt với lúc đủ
điều kiện hoàn tất action. AG668 và AG670 gọi qua helper ngoài hook,
không suy ra tổng số lượt gọi engine. Đã giữ 69 tệp và tăng 40.960
byte trống sau kiểm hash và cleanup. Chưa dùng kết quả này để ký bản
native sửa reserve.

<a id="ag673-679-review"></a>
### AG673–679 · Nghiệm thu hai vai trò cài đặt

[Biên nhận](ag_cases/verification-ag673-679.json) ·
[Đối chứng cùng NAV](../tests/q12116/test_hedge_pool_compensated_basis.py).
Codex xác minh lại trên core b0da76d4 và ELF 078bb6e2. Mỗi bản cài
đạt 204 ID gồm 188 ca AG phân loại mới và 16 hồi quy. So ID, helper,
hash nguồn, workload từng ca và hai vai trò, không lệch trên các trường
đối chiếu. Đây là kết quả của hai bản cài, phần kiểm Rust tổng hợp của
bản sửa dự phòng có biên nhận riêng.

| ID | Ca | Phạm vi |
|---|---:|---|
| 673 | 26 | Release cùng tick, tiền khả dụng và thiếu IM một đơn vị |
| 674 | 26 | Long/Short, giá vốn, quyền giảm và margin chung |
| 675 | 21 | Giá ưu tiên, sửa lệnh sai sau partial, OCO từng chủ |
| 676 | 37 | Bậc phí, sửa bị từ chối và thứ tự ACK |
| 677 | 20 | Reset hàng đợi, epoch và print trễ |
| 678 | 25 | Chase, post-only và quyền sau lần khớp đến trước ACK |
| 679 | 49 | Giữ phí và quyền chi qua print đến trễ |

Giữ v1 sai chữ ký AG673 và v2 nhầm lỗi IM với thiếu tiền ví. AG674
v1 không cô lập tác động UPL lên dispatch. Đối chứng Codex kiểm thêm
8 ca mỗi vai trò, bù đúng UPL bằng tiền trong cùng ví trước khi đổi
giá vốn Short, rồi đối chiếu số dư, lot và restore qua bốn cutoff.
AG675 và AG677 sai chuỗi trạng thái và đường dẫn khác biệt ở v1.
Những ca này không chứng minh queue thật hay mọi tổ hợp venue.

Reader chấp nhận count và receipt_count khi khớp ID thật. Nếu có cả
hai thì phải cùng số nguyên. Đối chiếu thêm digest và tổng JUnit khi có.
Sáu kiểm thử cùng tám vòng đã lưu đạt. Sau cleanup giữ 103 tệp và
tăng 40.960 byte trống. Bổ sung AG672-B vẫn là việc riêng.

<a id="claude-execution-01"></a>
### Chuyển giao kiểm định từ AG sang Claude

Bobby chỉ định Claude thay AG tới khi có lệnh đổi lại. AG ghi YIELDED
lúc 12:03:35 UTC ngày 22/12/2026, không còn job trong batch. Hai bản
chụp đã kiểm và cách ly theo prefix manifest 1398da0cf70b03e3 và
3a9bcb1cc462127c. AG672-B v2 đạt 13/17 trên mỗi vai trò. Bốn ca H1b
bị chặn ngay khi gắn quyền, chưa kiểm được lượng lệnh còn lại sau
khớp. Ba phần bổ sung 674/677/679 đạt sơ bộ 6/6 mỗi vai trò ở v2.
Giữ lịch sử v1 và đối chiếu thêm theo từng event.

[Phiếu thực hiện](QUANTBT_CLAUDE_EXECUTION_HANDOFF_VI.md) ·
[Prompt](QUANTBT_CLAUDE_START_VI.md) ·
[Bộ chạy](ag_cases/claude_installed_roles.sh) ·
[CL00](ag_cases/verification-claude-cl00.json). Codex kiểm 8/8 ca
có sẵn trên từng vai trò, xác minh import, SHA, JUnit và thu hồi
thư mục scratch trống. Tăng 32.768 byte trống. CL00 không thêm ca
nghiệp vụ. Kênh điều phối là CHANNEL.md trong ag-coordination-79-85,
chỉ một bên giữ vai trò kiểm định tại mỗi thời điểm.

<a id="claude-cl01"></a>
### CL01 · Quyền giảm theo lượng mở đầu

Claude nhận CL01–CL06 lúc 12:06:07 UTC. [Test CL01](ag_cases/test_cl01_partial_hold.py)
và [biên nhận](ag_cases/verification-claude-cl01.json). Claude và Codex
chạy riêng cùng 35 ID trên direct và rebuilt. Từng vai trò có 24 ca
kinh tế và 11 guard, bốn trace trùng từng byte. Codex dựng lại ví theo
từng fill và lệnh còn lại qua cả bốn tổ hợp Long/Short và cancel/amend.
Kiểm số lượng được nhận theo clock của client, tiền giữ theo clock sổ.

AG672-B H1b ghi nhận guard hợp lệ ở opening_only. Giữ nguyên bốn ca
từ chối. Với split mở đầu A có 4 lot và B có 2, A đóng 2/4 ở t20
với khoản lỗ 10 và phí 1. Tiền còn phải giữ là 14 gồm lỗ tiềm năng
10, phí tối đa 2 cho A và 2 cho B. Tiền khả dụng 19.975, tổng ví
19.989. Ca này không xác nhận quyền động dựa trên receipt mới.
Thu hồi riêng scratch đối chứng của Codex, tăng 45.056 byte trống.

<a id="ag657-protection"></a>
### AG657-B/C, AG661-B và AG672 · Dự phòng khi giá vốn có thể đổi

[Biên nhận](ag_cases/verification-ag657-protection.json) ·
[Hợp đồng](../docs/alpha_portfolio.md) ·
[Kiểm giá vốn](../tests/q12116/test_protection_pending_basis.py) ·
[Tập con](../tests/q12116/test_protection_basis_subsets.py) ·
[Ngưỡng margin](../tests/q12116/test_protection_margin_floor.py).

Q121/OMA, lệnh reduce-only có risk trên vị thế futures mô phỏng.
Sáu lot có tổng giá vốn 616. Lệnh mua 300 chờ 2 tại 120 nâng giá vốn
có thể có lên 107. Ở t31, dự phòng của stop 103 cần 428 thay vì
412. Hai đơn vị phí cho lệnh 300 thuộc về lệnh đó. Dự phòng thiếu
khiến stop 203 của chủ khác bị từ chối sai ở t35 ngay cả khi vốn
20.000. Kiểm cả tập rỗng và từng tập con các lệnh tăng đang làm việc
trên cùng tài khoản, mã và phía vị thế, theo thứ tự completion đã có.
Lấy mức lớn nhất theo đồng tiền. Không cộng các kịch bản loại trừ
nhau. Không tự khớp hay bỏ kiểm margin. Giới hạn tám cam kết của
profile, tối đa bảy lệnh tăng trước lệnh đóng.

| Kiểm | Trước và sau |
|---|---|
| AG657-B | 2/18 lỗi H1b ở giá 108 và 120. Sau sửa cả hai được nhận ở t35. Giữ hai lỗi H1c của fixture cũ. STP tại t36 hoặc t42 mới sinh retry 204 ở t41 hoặc t47. Khớp lịch sử sửa 18/18. |
| Giá vốn và tập con | 12/15 và 6/10 lỗi trên a4da3cbe. Sau sửa 15/15 và 10/10. Giữ lần tính gộp hai biên phí và lỗ sai 4 ca, cùng fixture mở nhầm Long cho Short sai 5 ca. |
| AG657-C và C2 | C gốc còn ba kỳ vọng 414 cố định trên bản sửa. Tính lại từng phân hoạch số lot đạt 11/11. C2 đạt 12/12 sau khi tách ngưỡng ví với IM. Giữ ba ca đỏ ban đầu ở biên ví. |
| AG672 | Đúng cùng 8/18 ca sai trên hai nền trước sửa. Lệnh 126 có thể khớp riêng trước lệnh 90. Cả hai vai trò đạt 18/18. Giữ lần đầu dùng sai biên vốn ở bốn ca. |
| AG661-B | Đạt 14/14 cùng NAV quy đổi. Giữ hai lỗi fixture v1 do amend có độ trễ bằng 0. Kiểm trước và sau lúc ví nhận credit. |
| MM và IM | 18/18 theo ba giá và sáu mức vốn quanh ngưỡng. |

Nếu lệnh tăng hết hạn, ví cần 627. Khi vẫn chờ ở 120, giữ đủ 653
cho tiền mặt chưa đảm bảo hai lot dư sau đóng còn đủ ký quỹ. Phí đã
trả 3, funding 6, phí dự phóng 3, lỗ thực hiện 636, lỗ chưa thực hiện
14. MM 10 cho mốc 672 và IM 40 cho mốc 702. Với lệnh 126, IM cần
714. Khi có cả 90 và 126, hai bút toán lỗ làm tròn riêng 415 và 208,
lỗ chưa chốt 19,2 và IM 80. Làm tròn lên 735,2 thành 736 để quyết
định theo đơn vị ví. Không làm tròn trước UPL thành 19.

Giữ lần lọc Rust đầu tiên không chọn ca nào và 13 lỗi import do bản
sao thiếu SDK. Đã bổ sung 899 tệp khớp hash và kiểm lại 18 ca SDK.
Phạm vi chứng cứ là cơ chế dự phòng và admission theo các đường đã
khai báo. Không suy ra khớp thực trên sàn, mọi lịch sửa lệnh, mọi
sản phẩm phái sinh hoặc khả năng thanh toán ở mức giá ngoài profile.

**Exit local**. Cả hai wheel core b0da76d4 với ELF 078bb6e2 đạt
116/116 ca từ tệp tích hợp và 2.708/2.708 hồi quy qua 22 module.
13 lỗi import đầu tiên thuộc bản sao thiếu SDK. Lần sau in 1.956
kết quả đạt nhưng wrapper trả 143 nên giữ riêng. Lần xác nhận qua
main chờ 328 giây, thoát 0 với 1.956 ca đạt. 12 ca có dữ liệu riêng
đều đạt khi chạy tách. Đã kiểm 614 tệp Rust và 899 tệp SDK, giữ
hai bản cài cho Claude, tăng 1.016.381.440 byte và 3.046 inode trống.
Không cộng số lần tái lập, ca guard và lượt cài thành số lỗi khác nhau.

<a id="cl10-cl39"></a>
### Claude CL10–CL39 · Ba mươi vòng kiểm chéo theo clock và ledger

[Phiếu chi tiết](QUANTBT_CLAUDE_EXECUTION_CL10_CL39_VI.md) kế thừa
[quy trình hai bản cài](QUANTBT_CLAUDE_EXECUTION_HANDOFF_VI.md).
Bobby duyệt thêm 30 vòng độc lập. Claude ACK lúc 12:31:17 UTC ngày
22/12/2026 sau CL01–09. ACK là xác nhận nhận việc. Bàn giao từng ID
trước khi chạy ID kế và kiểm lại bản sửa theo pin Codex giao riêng.

Q121/OMA theo dõi hai điểm rủi ro bằng CL11. CL03-02 và CL07-01 ghi nhận
phép so trực tiếp tại nonworsening_close trong risk/pool_admission.rs
và shortfall tại nhánh repriced_pending trong carry/orders/risk.rs.
Cần bảo toàn quyết định khi chuyển cent không đổi NAV và khi NAV bằng
IM, đồng thời vẫn chặn thiếu thật một đơn vị. Chỉ chốt khi có đối chứng
độc lập ở nhiều quy mô, test lại trên artifact sửa và biên nhận cleanup.
Các lần chạy lại cùng lỗi không làm tăng số lỗi. Các trường hợp guard
hoặc thiếu route phải nêu công khai bên cạnh số ca kinh tế đã kiểm.

**Đối chiếu đầu vào CL02–09** · [Chi tiết từng lượt](ag_cases/verification-claude-cl02-09-intake.json).
Kiểm 13 manifest. Ở tám lượt cuối của từng ID, hai vai trò có cùng
test ID, kết quả JUnit và trace khớp byte. Mỗi vai trò đạt 648/680.
CL03 có 10 ca đỏ. CL07 nhắc lại F1 với 6 ca và có thêm 8 ca F2 trong
45 đối chứng một tài khoản. Với mark m và gap g cent, lấy vốn
1000 − 8m + g/100. NAV trừ IM là vốn cộng 10(m − 100) trừ 2m, đúng
g/100. Cả tám quyết định lệch đều nằm ở g bằng 0.

CL09-02 có 8 ca đỏ. Sáu lot giá 100 và sáu lot thêm giá 102 đưa giá
vốn lên 101. Thoát ở 103 qua bốn fill, phí 3 mỗi fill, cần thêm 4.
Ở cả hai phía khi chỉ còn 0–3, câu trả lời giả định khớp cả hai lệnh
đòi số dư âm. Engine đã chặn và giữ tiền. Q121/OMA cần tách kiểm tra
lệnh tăng nhận sau với cam kết chỉ xét lệnh đang chờ khi nhận lệnh
đóng trong [tài liệu](../docs/alpha_portfolio.md). Đã trả Claude kiểm
lại quyền đóng và biên hết hạn. Đây là kiểm tra biên nhận cùng tính
lại các ngưỡng, chưa chạy lại độc lập toàn bộ các vòng của Claude.

<a id="cl40-cl59"></a>
### Claude CL40–59 · Kiểm chéo khi quyền lệnh và tài sản thay đổi

[20 vòng tiếp theo](QUANTBT_CLAUDE_EXECUTION_CL40_CL59_VI.md) dùng
cùng giao thức với CL10–39. Giao trước để Claude tiếp tục các phần độc
lập trong lúc Codex kiểm lại các ca đỏ. Ghi cả ngoại lệ trước khi tạo
trace. Thử guard không thay thế phép thử kinh tế.

**Biên nhận CL10–12 lượt 01** · [Kết quả](ag_cases/verification-claude-cl10-12.json)
và [đối chứng bổ sung](ag_cases/test_cl10_12_dispatch_cash.py). Codex chạy
riêng trên hai bản cài. JUnit cùng tập ID và trạng thái, trace khớp byte
với Claude. CL10 đạt 234/234, CL12 đạt 48/48, CL11 đạt 179/219. Chín
lỗi Overflow ở CL11 có trong JUnit nhưng xảy ra trước khi ghi trace.
Với mức vốn lớn nhất, số đơn vị tiền đầu vào khoảng 2,072 × 10^17,
vẫn nằm trong miền i64. Cần chỉ đúng phép tính gây tràn. Đối chiếu bằng
phân số cho 207 ca kinh tế còn lại cho thấy 22 lần từ chối SELL giảm
vị thế, 8 lần từ chối mở và một lần nhận mở khi thiếu 0,00000001 so
với IM theo oracle thập phân. Ba ca khác kiểm ngưỡng sai số.
Q121/OMA giữ F2, F4 và công đoạn tràn ở trạng thái mở. Không nới sai
số chung theo quy mô vì như vậy có thể bỏ qua thiếu tiền thật.

**Đối chứng hai lượt 02** · 24/24 mỗi vai trò. Khi cancel đi trước
print t14, order 11 nhận thêm một lot, đã trả hai phí và còn hai phí
dự phóng. 14 lot với IM 20 mỗi lot cần 284, từ chối ở 283. Cả hai
phía qua bốn điểm restore đều khớp chạy liền. Với lệnh đóng sau một
lot thêm, giá vốn mới cho lãi 19/7 mỗi lot. Ba lot còn lại cần dự
phòng 1 do phí lớn nhất 9 và lãi thấp nhất 8 được tính riêng. Kiểm
chia 1+3 và 1+1+1+1 với dư 0 hoặc 1. Đã gửi lại Claude sửa oracle.
Đây là giới hạn của cách giữ tiền hiện hành, chưa cam kết bảo toàn
mọi lệnh đóng trước lệnh tăng tới muộn. Giữ F3 riêng.

<a id="claude-cl16"></a>
### CL16 · Quyền dùng thanh khoản sau FOK

[Biên nhận](ag_cases/verification-claude-cl16.json) · 28/28 mỗi bản
cài, gồm 12 lịch và 16 lần cắt tại t4–7. Codex chạy lại CL16-01, đối
chiếu từng khoản tiền, mức giá và lot bằng phép quét độc lập. Trước
FOK t6 có thể đã tiêu một lot ở 100. Nếu giá 100 giảm độ sâu từ ba
xuống hai lot tại t5 hoặc t6, limit 101 thiếu một lot. FOK bị hủy
toàn bộ, không thu phí, không đụng mức 102 và 103. IOC t8 nhận toàn
bộ phần còn. Khi tăng limit lên 102, FOK dùng một lot ở 102, IOC chỉ
còn một lot ở giá đó. Giảm độ sâu t7 giữ nguyên các fill trước đó.
Hai ví có 20.000 mỗi ví và phí 1 mỗi lần khớp từng mức. Chốt riêng
displayed_overlay_clip_v1, chưa suy ra thứ tự xếp hàng thực trên sàn.

<a id="cl60-cl99"></a>
### CL60–99 · Thiết kế và kiểm chéo theo nhóm độc lập

[Phiếu 40 vòng](QUANTBT_CLAUDE_EXECUTION_CL60_CL99_VI.md) tiếp nối
[CL40–59](QUANTBT_CLAUDE_EXECUTION_CL40_CL59_VI.md). Áp dụng chỉ dẫn
song song của Bobby ngay cho phần còn dở. Mỗi ID giữ một launcher,
một worker và hai vai trò nối tiếp. Thay giới hạn tổng một job của
phiếu tiếp quản bằng tối đa một probe và một quick độc lập khi đã đo
đủ dư RAM, có thư mục riêng và được [Primus](#primus-s4) cấp slot.
Nếu chưa đủ điều kiện, thiết kế oracle vòng sau và niêm phong vòng
trước trong lúc chạy một job. Không can thiệp hàng chờ hoặc đổi host.

Chốt từng ID bằng hai bản cài đã ghim, oracle độc lập, ca âm, kiểm
cutoff, restore khi có, hash và cleanup. Bàn giao ngay từng lần.
Phân biệt dữ liệu mô phỏng, guard, lỗi fixture, sai lệch runtime và
các giả định ngoài profile. Q121/OMA giữ matching, reserve và ledger.
RI/APF kiểm phát hành kết quả theo receipt. Codex xác minh riêng
trước khi nghiệm thu. Giữ nợ CL11 và mọi ID dở của các gói trước.

**Nhận bàn giao 12:53:47 UTC ngày 22/12/2026** · Claude đã ACK CL40–99.
[Chín manifest](ag_cases/verification-claude-cl10-20-intake.json) đã được
kiểm hash, trạng thái cleanup, origin, ELF, exit, JUnit, workload và
trace của hai vai trò. Tập ID và trace từng lượt khớp. 920/990 ca đạt
trên mỗi vai trò, bao gồm 28 ca CL16 đã nghiệm thu riêng. CL11-02
có 22 ca từ chối đóng, 8 ca từ chối mở, một ca nhận khi thiếu tiền
so với oracle và 39 ca tràn. Trong 39 ca có 30 phép thử thay biên
giá vẫn tái hiện lỗi. Chưa kết luận đây là 39 lỗi khác nhau.
CL20-01 có 80 ca kinh tế thiếu hash request. Yêu cầu bổ sung định
danh input và ghi rõ đường bước giá tổng hợp. Chưa dùng các trace
này để công bố parity venue hoặc ký nghiệm thu toàn bộ.

<a id="cl100-cl139"></a>
### Claude CL100–139 · Mở rộng ID và điều tra phần còn mở

[Ma trận 40 vòng](QUANTBT_CLAUDE_EXECUTION_CL100_CL139_VI.md) và
[launcher](ag_cases/claude_next.sh) giữ hai lượt cài nối tiếp, dùng chung
khóa ID và lane với CL01–99. Bản chạy cũ và pin không thay đổi.
Các thử nghiệm launcher dùng bản sao chỉ thay thư mục nhận kết quả,
không chiếm CL100 hoặc CL139 của Claude. Ưu tiên tình huống CL49,
lệnh giảm rủi ro, sai số ngưỡng, FX và quyền sử dụng vốn. Kiểm các ca
thiếu bằng chứng trên đúng profile. Không suy rộng parity venue.

**Kiểm launcher và đối chứng CL49-05** · [Biên nhận](ag_cases/verification-claude-cl100-launch.json).
Trên bản sao chỉ thay D để tách dữ liệu, đạt 14 kiểm tra, gồm từ chối
ID sai, lane bận, trùng ID, ghi đè, thiếu plan và chuyển mã thoát
của bộ kiểm đỏ. CL00 đạt 8/8 mỗi vai trò. Lần chạy lại CL49-05 có
46/72 đạt mỗi vai trò và 26 ca đỏ trùng ID. Trace trùng byte với
bản Claude. Trong 12 ca native thay phía, budget và thời điểm mở lại,
trigger t12 dẫn tới 6 hoặc 30 lần thử ngay tại t12 với budget 8 hoặc
32. Vị thế vẫn còn 5 lot kể cả khi mở lại t13. Đây là phát hiện đang
mở. Cần so thời hạn, trạng thái khi halt và quyền đóng còn lại trước
khi chốt các điều kiện thử lại. Chưa thay đổi runtime.

<a id="cl140-cl179"></a>
### CL140–179 · Quyền bảo vệ khi đổi vị thế

[Phiếu kiểm định](QUANTBT_CLAUDE_EXECUTION_CL140_CL179_VI.md) và
[unified plan](implement.md#cl140-cl179). Bốn nhóm kiểm lot còn sống sau
khi qua zero, retry và quyền dùng depth, sai số ledger, cutoff và archive.
Chỉ dùng dữ kiện tổng hợp trên hai bản cài đã ghim. Ghi riêng kết quả
theo vị thế NET và theo lot của parent. Reduce-only ngăn đảo phía nhưng
không tự chứng minh quyền đóng inventory mới. Đối chiếu account, fill,
phí, lượng còn được bảo vệ tại trigger, receipt, retry và restore.

**Kiểm độc lập F7** · [Biên nhận](ag_cases/verification-claude-cl140-launch.json).
Codex chạy lại CL103-04 và CL128-03 trong thư mục riêng, hai bản cài
trùng trace với Claude. CL103 đạt 80/100. Ở một ca, t4 mua 5, t8 bán hết,
t20 mua lại 3. Lần thử lại của bảo vệ trước bán 3 tại 112 lúc t24.
Cash 20.020 thay vì 19.987 theo giả thiết chỉ bảo vệ lot parent.
CL128 đạt 98/98 nhưng hai ca mô tả cả hai feedback đều chấp nhận
bracket bán 10 tại 91 sau khi toàn bộ 10 lot gốc đã được bán và mua lại.
Giữ F7 mở. Cần đối chứng khi đóng một phần, qua zero và đổi owner,
xác định quyền theo từng profile trước khi đổi runtime.

<a id="cl180-cl219"></a>
### CL180–219 · Khả năng bảo vệ và độ chính xác ký quỹ

[Phiếu 40 ID](QUANTBT_CLAUDE_EXECUTION_CL180_CL219_VI.md) và
[unified plan](implement.md#cl180-cl219). Phân biệt việc nhận cấu hình,
khớp entry, quyền đóng, STP và xử lý từng phần. Với ngưỡng IM phải nêu
đơn vị ví trong request, số tiền chính xác, quy tắc dung sai và phép tính
thực tế. Giữ riêng oracle kinh tế và phép kiểm tái lập hành vi cũ.

**Kiểm độc lập CL154 và CL167** · [Biên nhận](ag_cases/verification-claude-cl180-intake.json).
Trên hai bản cài đã ghim, 86 ca CL154 và 88 ca CL167 trùng ID và trace
với Claude. Các phép kiểm này tái lập hành vi. Chưa ký đúng nghiệp vụ.

- F8. Trong 30 ca nhắm vào STP, 18 ca dùng SyntheticDepthStpBundleV1
  và reduce-only mở được 5 lot rồi bị từ chối thoát với
  STP_POLICY_REQUIRES_ORDINARY_LOTS. Gồm hai phía, ba chế độ STP,
  trailing, bracket và đóng hẹn giờ. Còn 5 lot, cash 19.995, lỗ chưa
  chốt 35. Mười hai đối chứng đóng hết, cash 19.955. Lệnh đóng thường
  chỉ dùng làm đối chứng. Không bỏ reduce-only để lách điều kiện.
  Q121/OMA kiểm ngoại lệ package_position_close trong stp.rs trước
  khi chốt xử lý tổ hợp bảo vệ thiếu capability.
- CL167. Request và trace dùng đơn vị ví 10⁻⁸. Bỏ qua mô tả cũ 10⁻⁹
  trong docstring. Với từng scale K, dùng phân số tính IM bằng
  10 × K × mark / 5 và NAV sau khớp bằng cash + 10 × K × (mark − 100).
  Vừa đủ vốn thì 22/22 lệnh mở được nhận. Thiếu hai đơn vị thì cả 22
  bị từ chối. Thiếu một đơn vị thì 11 được nhận và 11 bị từ chối.
  Tách chính sách dung sai và độ ổn định số khi kiểm CL200–209.
- CL175. Tỷ giá có event sau C5 nằm ngoài khoảng lấy dữ liệu của
  _lower_points trong planning/point_risk.py. Dòng trước đã bị cắt hạn.
  Không dùng tỷ giá ngoài phạm vi để điền NAV cuối. Giữ kiểm tại biên C5.

<a id="cl220-cl259"></a>
### CL220–259 · Quyền thoát lệnh và nguồn lịch sử

[Phiếu 40 ID](QUANTBT_CLAUDE_EXECUTION_CL220_CL259_VI.md) và
[unified plan](implement.md#cl220-cl259). Với OCO, so trigger đầu,
fill đầu, hủy có hiệu lực và ACK. Giữ riêng trạng thái TP treo chưa
khớp, partial và hủy sạch. Với trailing, ghi lúc flat và đỉnh/đáy dùng
để tính stop. Kiểm ngưỡng ký quỹ bằng đơn vị ví thật. Khi nối lịch sử,
dựng lại episode từ nguồn gốc và so với một chuỗi khác có cùng trạng
thái biên. Kiểm ảnh hưởng lên phí, PnL, win rate và thời gian nắm giữ.

**Đối chứng CL194-07 và CL219-03** · [Biên nhận](ag_cases/verification-claude-cl220-intake.json).
Hai bản cài trùng trace từng byte với Claude, lần lượt 35 và 96 ca mỗi bản.

- Với trigger-OCO ở CL194, mua 7 tại 100, TP 104 đã trigger nhưng
  chưa khớp, giá về 97 rồi không quay lại. Stop không trigger và còn
  7 lot. Nếu TP đã khớp 1 lot thì stop bán 6 lot tại 97. Nếu TP đã
  bị hủy sạch trước đó thì stop có thể bán cả 7 lot. Giữ riêng profile
  trigger và fill. Q121/OMA đối chiếu điều kiện bật lại trong CL220–229.
- CL219 dùng with_outcome_history. Cả 54 đối chứng thiếu hoặc sai trạng
  thái bị từ chối. Cả 18 chuỗi khác nguồn có cùng trạng thái biên được
  nhận. Trong 12 ca, báo cáo lệch phí và PnL so với chuỗi gốc. Một ca
  ghi phí 0,08 và net 11,92 thay vì 0,10 và 11,90. Tiền trong ledger
  không đổi. Chưa thấy đổi số lượt thắng. Q121/RI kiểm nguồn lịch sử
  và các trường hợp sát hòa vốn tại CL251–254. Khi đọc kết quả, chỉ
  nối các đoạn đã xác minh cùng lịch sử gốc.

<a id="cl260-cl299"></a>
### CL260–299 · Lệnh cạnh tranh vốn và xác minh nguồn kết quả

[Phiếu 40 ID](QUANTBT_CLAUDE_EXECUTION_CL260_CL299_VI.md) và
[unified plan](implement.md#cl260-cl299). So từng lệnh đang giữ tiền
với lệnh bị hủy trong bước khớp. Phân biệt rebate đã ghi sổ và khoản
dự kiến nếu lệnh khớp. Tách profile spot khỏi phái sinh. Giữ định danh
từng đoạn trước khi nối lịch sử, đối chiếu phí theo cent và số episode
thắng, thua, hòa. Phân biệt trigger và fill khi TP thiếu thanh khoản.

**Kiểm độc lập CL233, CL245 và CL251** · [Biên nhận](ag_cases/verification-claude-cl260-intake.json).
Codex chạy lại 4 ca chẩn đoán CL233-10, 56 ca CL245-05 và 72 ca CL251-02.
Trên từng bản cài, kết quả trùng ID và trace với Claude. Đây là kiểm
tái lập, không cộng vào số ca của bảng chính.

- F11. Long 5 tại 100, ba lệnh thường −5, +3, −3 đến cùng t10.
  Lệnh 500 đã nhận rồi bị hủy với RESERVATION_BOUND_EXCEEDED. Hai
  lệnh sau khớp. Không có mandate thì còn 5 lot. Với trailing trong
  ca gốc, lệnh khác đóng hết ở t12. Hạ cận trên từ 101 xuống 100
  trong đối chứng thì lệnh 500 khớp tại t10. Kiểm riêng cận giữ tiền
  của lệnh thứ ba và lệnh nào bị hủy. Quy tắc cover_pending_basis
  hiện gắn với reduce-only trong orders/resources.rs.
- F10. Với scale 1, mức IM dự kiến 300 và tiền sau phí 299, lệnh
  post-only thứ ba được nhận khi hai rebate 0,50 còn chờ. Thiếu thêm
  một đơn vị 10⁻⁸ thì bị từ chối. Tổng tiền khả dụng và dự phòng cuối
  khớp phép tính riêng từ phí taker và rebate đã thực khớp ở 56 ca.
  Chưa xác nhận từng khoản dự phòng tại từng clock. Tách quy tắc
  [budget có phí](../docs/adr/ADR-Q121-008-order-acceptance-and-feedback.md)
  và [dự phóng phí futures](../docs/upgrades/q121-16-4/U04_CARRY_PRICE_FEE_WITNESS_DESIGN.md).
  Chưa kết luận hạch toán sai từ chênh lệch chính sách admission.
- CL251. Trong 60 cặp nối có cùng trạng thái biên, 48 cặp đổi phí và
  net, 32 cặp đổi số episode thắng/thua/hòa, 20 cặp đổi win rate.
  12 đối chứng chạy liền khớp bảng độc lập. Ví dụ gốc có gross 200 cent,
  phí mở 199, đóng 1, net 0. Lịch sử khác phân bổ 1 cent cho vòng trước,
  phí mở còn 198, đóng 1, net +1. Một episode từ hòa thành thắng.
  Dùng số đã đính chính theo trace. Không suy ra lỗi công thức win rate
  khi dùng đúng nguồn. Khi nối phải xác minh định danh lịch sử gốc.

<a id="cl300-cl379"></a>
### CL300–379 · 80 vòng kiểm định song song

[Phiếu 80 ID](QUANTBT_CLAUDE_EXECUTION_CL300_CL379_VI.md) và
[unified plan](implement.md#cl300-cl379). Mỗi CL giữ một bộ bằng chứng
và một commit riêng khi đã kiểm. Claude chạy bốn nhóm và lưu từng attempt.
Codex xác minh test ID, trace, nguồn import, ELF, cleanup và profile.
Dùng riêng trạng thái tiếp nhận và kết luận nghiệp vụ. Giữ các lần sửa
fixture trong kho bằng chứng, chỉ tính một lượt chốt mỗi ID. Tách số
pytest khỏi số request và số cặp đối chứng. Kiểm lại bằng oracle độc lập
cho phản ví dụ trước khi đổi engine. Không lấy guard thay bằng chứng khớp.

<a id="cl380-cl539"></a>
### CL380–539 · Kiểm execution qua đêm

[160 phép kiểm](QUANTBT_CLAUDE_EXECUTION_CL380_CL539_VI.md) và
[plan](implement.md#cl380-cl539). Ghi mode STP của taker, master và ưu tiên
mức giá trước khi so OKX. Ghim Nautilus cài thực, loại sổ và cách tiêu thụ
depth, tách tape có thứ tự khỏi bar giả lập. Mỗi ID có oracle tiền độc lập,
đối chứng, cặp trace installed và điều kiện đóng. Mỗi commit local gắn
một ID đã kiểm. Không suy chứng nhận sàn từ kết quả mô phỏng.

<a id="cl300-intake"></a>
### CL220–299 và 16 ID đầu CL300–379 · Kiểm biên nhận và chạy lại

[Biên nhận và 61 SHA theo ID](ag_cases/verification-claude-cl300-intake.json).
Chốt 18:42:35 UTC ngày 22/12/2026. Kiểm hai bản cài của core b0da76d4,
ELF 078bb6e2, nguồn import, hash fixture và manifest từng attempt, JUnit
cùng tên và trạng thái từng ca, trace giống từng byte, cleanup. Đây là
bằng chứng quan sát. Ca ghim hành vi sai vẫn có thể xanh.

| Nhóm | ID | Ca mỗi bản cài | READY | PARTIAL | FINDING |
|---|---:|---:|---:|---:|---:|
| CL220–259 | 40 | 2.678 | 32 | 6 | 2 |
| CL260–299 | 40 | 2.439 | 38 | 1 | 1 |
| CL300–301, 320–323, 340–344, 360–364 | 16 | 951 | 15 | 0 | 1 |

Sửa phép đếm trước đó. CL224-03 có 56 ca trong ma trận. CL224-05 có
24 ca bổ sung về giá cũ khi bật lại stop. CL233-05 là ma trận, không cộng
các lượt chẩn đoán. Không cộng số lượt chạy lại vào số phép thử.
Bảy PARTIAL là CL222, 223, 239, 250, 253, 257 và 292. Giữ guard và
điều kiện mở lại theo phiếu, đặc biệt amend child không tương đương amend
lệnh thường. Không thay bằng chứng của route thiếu bằng route lân cận.

Codex chạy lại 390 ca mỗi vai trò qua Primus, log và trace ở
`.maturin/codex-cl300-intake`. Mỗi hàng dưới đây còn điều kiện nghiệp vụ.

| Ca và owner | Kết quả tái hiện và phép kiểm cần chốt |
|---|---|
| [CL268](ag_cases/claude_queue/receipts/CL268.json) · Q121/OMA F11 | FOK mua 3 khi chỉ có depth 2, khớp 0. Lệnh 500 bị từ chối do cận reserve. So quyền của lệnh đóng đã nhận trước và sau việc trả hold, cả lệnh khớp ngay và lệnh chờ. |
| [CL278](ag_cases/claude_queue/receipts/CL278.json) · Q121/OMA F10 | 12/100 trace có hủy, 38 khác quy tắc đề xuất. Phải tách rebate chưa nhận khỏi khoản đã post khi funding trừ tiền. Đối chiếu lại cả sáu cutoff, ví, IM và quyền khớp. |
| [CL293](ag_cases/claude_queue/receipts/CL293.json) · Q121/OMA F12 | Hai limit cùng chủ tại 110. Bid ngoài 110 hoặc 112 dẫn tới STP_CANCEL_TAKER. Bid 93 hay trống để GTC nằm chéo. Không thấy tự khớp. Chốt mode STP, độ ưu tiên và vai trò thanh khoản ngoài trước khi thay logic. |
| [CL289](ag_cases/claude_queue/receipts/CL289.json) · Q121/RI | Trùng operation bị cả V1 và V2 chặn. Trùng source event bị V2 chặn. 16 ca V2 list và nested cùng từ chối nhưng thông báo khác nhau do kiểm ở tầng khác nhau. |
| [CL341](ag_cases/claude_queue/receipts/CL341.json) · Q121/RI F13 | Trên cùng mã, phát lại 2 lot tại 100, giữ source event và đổi operation. Thoát 104. Lợi nhuận chuẩn 800 trừ 4 cent phí còn 796. V1 nối hai đoạn ghi 4 lot và 1.593 cent sau phí 7. Win rate cả hai đều 1. Chạy liền chặn DuplicateConflict, V2 từ chối khi nối. |

F13 có hai điểm kiểm. Đoạn replay độc lập đã ghi tiền trước khi nối.
Khi chuyển giữa đoạn, bên cấp lịch sử cần duy trì danh tính sự kiện nguồn
để chặn phát lại trước posting. Bộ đọc V1 hiện chỉ kiểm operation theo
[phạm vi V1](../docs/outcome_accounting.md). Cần kiểm danh tính xuyên đoạn
và khóa tương thích với V2. Test lại hợp đồng khi trùng mã, khác mã,
trùng ID nhưng khác payload, đổi thứ tự phân trang và restore. Chặn đọc
báo cáo chưa đủ để hoàn tác tiền đã ghi. Giữ các vấn đề F10–F13 mở.

<a id="cl540-cl563"></a>
### CL540–563 · Đối chứng cho F13–F18

[24 phép phân lập](QUANTBT_CLAUDE_EXECUTION_CL540_CL563_VI.md) theo
[plan](implement.md#cl540-cl563). Mỗi ca giữ rõ pin cũ, yếu tố thay đổi,
hợp đồng đang kiểm và ảnh hưởng ví, inventory hoặc báo cáo. Chỉ xác nhận
bản sửa sau khi chạy lại đúng ca cũ và đối chứng trên pin mới.

<a id="cl539-intake"></a>
### 2026-12-23 · CL300–539 · Nhận đủ bằng chứng, còn lỗi kinh tế

[Biên nhận và SHA theo từng ID](ag_cases/verification-claude-cl539-intake.json).
Đối chiếu từng SHA của hai bảng cuối với manifest đã niêm, file input,
test, runner, plan, trạng thái và tên ca JUnit, exit, đường import, ELF,
tập test ID và trace giống từng byte trên direct và rebuilt. Bốn ID
CL325, CL398, CL432 và CL503 có hai lượt bổ sung mỗi ID. Tính một ID
nhưng giữ cả hai lượt. Không cộng lại 16 ID trước hoặc lượt Codex chạy lại.

| Phạm vi | ID | Lượt chốt | READY | PARTIAL | FINDING | JUnit mỗi vai trò | Đỏ |
|---|---:|---:|---:|---:|---:|---:|---:|
| CL300–379 | 80 | 81 | 78 | 1 | 1 | 5.182 | 0 |
| CL380–539 | 160 | 163 | 135 | 16 | 9 | 5.633 | 65 |
| Tổng | 240 | 244 | 213 | 17 | 10 | 10.815 | 65 |

READY là tình trạng bàn giao. Một số test ghi nhận cả hành vi sai.
Các lượt chốt có tổng 5.194 và 5.475 hash theo từng lượt sau khi bỏ
null. Không suy số request phân biệt toàn cục từ tổng này. Có dấu vết
Nautilus trong cả 32 ID được giao đối chứng N. Vẫn phải xét tương thích
mô hình depth, queue, bar và clock theo từng hàng. OKX chưa được xác minh
cho CL407, CL452–455 và CL494–495. Đây là mô phỏng offline.

Codex tái lập trên pin cũ b0da76d4 và ELF 078bb6e2, toàn bộ 12 lượt
của ID đỏ và F15 đều khớp bản bàn giao. Mỗi vai trò có 323 đạt và 65
đỏ. Giữ 512 tệp ở `.maturin/codex-cl539-intake`, thu hồi 12 scratch
sau khi job kết thúc, đo tăng 1.900.544 byte trống và 120 inode.

| Vấn đề | Đỏ mỗi vai trò | Xác minh và phép thử sau sửa |
|---|---:|---|
| [F18](ag_cases/claude_queue/receipts/CL481.json) · Q121/OMA | 15 | Tại orders/risk.rs, guard cắt cỡ chạy trước khi phân biệt position key. Long 10 treo reduce 11 làm hủy buy đóng Short 2, cash 99.800 thay vì 100.100. Giữ giới hạn cạnh tranh cùng vị thế, kiểm quyền độc lập khác side và mã, hold và restore. |
| [F14](ag_cases/claude_queue/receipts/CL398.json) · Q121/OMA | 12 | Khi post-only được gửi trước thời điểm maker cùng nhóm vào book nhưng tới sau, bộ lọc sequence ở orders/stp.rs có thể bỏ qua maker. Lệnh mới giữ 505 quote. Kiểm cả amend, từ chối theo book lúc arrival và giữ lệnh cũ nếu sửa bị từ chối theo [hợp đồng nhóm](../docs/upgrades/oma/oma-07-report.md). |
| [F16](ag_cases/claude_queue/receipts/CL409.json) · Q121 | 8 | orders/admission.rs dùng giá reserve kiểm cả minimum notional. SELL trị giá 10.015 cent vượt qua ngưỡng 20.000 do giá trần. Tách giá kiểm limit khỏi cận dự phòng, đối chứng BUY, market, phí và partial. Xác minh hợp đồng riêng của route. |
| [F17](ag_cases/claude_queue/receipts/CL439.json) · OMA | 10 | Bốn ca dừng vì vượt 64 microstep khi reject tĩnh và retry cùng ns. Kiểm ngưỡng 22/23, dừng có lý do và không mất ledger. Sáu ca khác kiểm chính sách giữ sibling sau reject. Xem [guide OMA §11.1](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma11) và [hạn mức hành động](../docs/upgrades/q121-16/FILL_BRACKET_EXPIRY_REPORT.md). Không nâng trần để che lỗi. |
| [F15](ag_cases/claude_queue/receipts/CL503.json) · Q121/RI | 0 | 10 ca ghim lỗi đọc lại. Chuyển quyền lúc report hoặc funding receipt dùng event ID của wake, trong khi netted_risk_attribution.py chỉ nhận Decision. Kiểm đúng actor, phase, ordinal và quyền funding tại fixing, từ chối ID giả. |
| F13 · Q121/RI | 16 | [CL520](ag_cases/claude_queue/receipts/CL520.json), [521](ag_cases/claude_queue/receipts/CL521.json), [523](ag_cases/claude_queue/receipts/CL523.json), [527](ag_cases/claude_queue/receipts/CL527.json). Replay lặp đảo chiều làm net 186 xuống 176 cent trong khi win rate giữ 0,5. Hai hòa có thể thành một thắng, một hòa. Kiểm trùng trước posting và khi nối V1. |
| [CL517](ag_cases/claude_queue/receipts/CL517.json) · Arbitrage | 4 | Calendar nhận lifecycle ROLLING hoặc EXPIRY_SETTLEMENT nhưng vẫn giữ OLD sau expiry. Ma trận đã nêu giới hạn. Cần chốt guard hoặc metadata công khai ở cả event và vectorized, giữ đối chứng OPEN_ENDED. |

Danh sách 17 PARTIAL và nguyên nhân nằm trong trường partial của biên nhận.
Các điểm cần lưu ý khác gồm thiếu phút V4/V5 (CL448), volume 0 khi không
khai capacity (CL449), phần vị thế còn lại sau thanh lý thiếu depth (CL458)
và debt trước F13. Chưa xác nhận các trường hợp trên là lỗi mới ngoài
hợp đồng đã công bố. Giữ chúng trong review từng profile.

<a id="cl563-intake"></a>
### CL540–563 · Đọc lại hai bản cài và kiểm tra F14

[Biên nhận từng lượt](ag_cases/verification-claude-cl563-intake.json)
gắn commit với SHA manifest, JUnit và trace. Trên core b0da76d4 và ELF
078bb6e2, 24 lượt chính có 764 ca mỗi vai trò, 176 đỏ. Ba lượt bổ sung
CL543-04, CL544-04 và CL546-03 có 127 ca, 26 đỏ. Loại CL544-03 do bảng
tay sai thứ tự khi giá bằng nhau. Mỗi cặp trùng kết quả từng ca và trace.
Đây là kiểm chứng biên nhận, không phải số lỗi độc lập hay lần chạy lại
trên ứng viên. Giữ các điều kiện của [F13–18](#cl539-intake).

| Chủ trì | Ca đỏ chính + bổ sung mỗi vai trò | Việc phải xác minh |
|---|---:|---|
| Q121/OMA F14 | 41 + 14 | Post-only mới hoặc mất ưu tiên xét maker còn hiệu lực cùng nhóm tại arrival. Không dùng sequence trước cấp ưu tiên. IOC/FOK không thể treo. Giảm cùng giá giữ chỗ trên depth, quote đổi không phải print. Kiểm lại CL398, CL544–547 và hai bổ sung, hướng mua bán, tiền giữ, mất quyền khớp và restore. |
| Q121/OMA F18 | 26 + 12 | Tách cắt lệnh treo quá cỡ khác khóa khỏi giới hạn cùng vị thế. Mười ca CL543-04 cùng vị thế còn là câu hỏi hợp đồng. Kiểm thứ tự đảo, zero, thanh lý và readback tài nguyên. |
| Q121/RI F13 và F15 | 56 và 36 | Kiểm trùng event giữa đoạn V1, ownership và clock ở wake của transfer, payment hoặc correction. |
| Q121 F16 và OMA F17 | 9 và 8 | Tách notional SELL khỏi reserve. Kiểm retry bracket trước ngưỡng 64 microstep. |

Đường sửa F14 áp dụng cho sổ giả lập của QuantBT. Giữ quy tắc ưu tiên
khi match và phí hiện hành. Cả hai hướng GTC chạm và khớp hết trong
cùng timestamp cần hợp đồng riêng nếu công bố hành vi sàn. Không dùng
các assert chấp nhận hai kết quả làm oracle cho trường hợp đó.

<a id="cl564-cl603"></a>
### CL564–603 · Đóng băng đầu vào 40 vòng mới

[Phiếu kiểm từng ID](QUANTBT_CLAUDE_EXECUTION_CL564_CL603_VI.md) kế thừa
[đối chứng cũ](#cl563-intake). Q121/OMA đọc ranh giới quyền lot, priority,
depth và giả định đường giá. Q121/RI kiểm event trùng, episode, chuyển
quyền và attribution. Claude phân lập trên pin cũ. Codex kiểm bằng chứng
theo từng ID, so dữ kiện native, tái hiện ca sai và giữ gate bản sửa riêng.
Đã giao phiếu không đồng nghĩa với hoàn thành. Không gộp lỗi của oracle
với sai lệch engine. Giữ mọi debt chưa có bằng chứng trực tiếp.

<a id="primus-s5"></a>
### S5 · Cấp check khi áp lực bộ nhớ chỉ được ghi nhận ở main

Bobby duyệt ngày 23/12/2026 UTC. Kế thừa [S4](#primus-s4). Trên
máy Bobby, với PSI full 10 giây từ 1%, check được xét khi main là
slice duy nhất tăng memory.high và đủ bằng chứng cục bộ của S4. Còn
ít nhất 4 GiB dưới dự toán trần sau khi tính cả job mới, kiểm hai lần
cách nhau 500 ms dưới khóa. Không nới 27 GiB, FIFO, giới hạn cgroup,
hay cho check mượn slot. Khi tải thay đổi không suy rằng luôn còn chỗ.
Dùng đúng launcher đã cài, không chạy helper từ checkout. Quyền dùng
check cho build chỉ áp dụng với lượt F14 đã duyệt.

[Biên nhận](ag_cases/primus_s5/receipt.json),
[diff](ag_cases/primus_s5/pressure.patch) và
[kiểm offline](ag_cases/primus_s5/review_policy.py). Chạy
`/usr/bin/python3 -IB upgrade/ag_cases/primus_s5/review_policy.py`
trên host có đúng SHA. 25 kiểm trước và 8 kiểm mới đạt. Bản phục hồi
S4, hướng dẫn khóa và số liệu chuyển tiếp lưu ở upgrade/local/primus-build-s5.
Chỉ thay attach.py. Số đo sáu start tick giữ nguyên qua 11 mẫu.

<a id="cl-f14-installed"></a>
### F14 · FIXED_LOCAL trên 0cf36d2

[Biên nhận từng vai trò, SHA và cleanup](ag_cases/verification-f14-arrival.json).
Q121/OMA kiểm trên cặp core có cùng hash b0da76d4, native dev mới
7f25113e và bản đối chứng 078bb6e2, cùng roster 1.285 ca. Bản cũ
1.215 đạt, 70 lỗi. Bản mới 1.285 đạt. Cùng tên ca, 265 test ID và hash
request trên mỗi pin. Cả hai vai trò cho trace giống nhau trên từng pin.
Rust workspace đạt 1.956, 12 ca cần control đã chạy riêng và đạt.
Không cộng thêm 223 ca focus vì chúng đã có trong workspace.

- CL574–581 kiểm thêm 296 ca mỗi vai, 48 lỗi trên pin cũ, 0 lỗi
  trên pin mới. Bao gồm GTD hết hạn hoặc cancel ±1 ns, hai maker khác
  nhóm sau print, retry, GTC còn dư sau hai mức giá, cancel rồi đặt lại,
  sửa giá hai lần, callback và sáu thứ tự FOK cùng ns. Xác nhận cả phần
  tiền giữ và quyền được khớp. Ghi nhận không có oracle tách khỏi ca có
  kết quả bắt buộc. Phạm vi synthetic depth, không suy ra parity sàn.
- F18 vẫn mở. CL564–566 kiểm thêm 73 ca mỗi vai, 28 ca đỏ trên cả hai
  pin và trace giống nhau. Hai ví cùng pool, vị thế giảm do recorded fill
  sau khi đặt đúng cỡ, hoặc hai TP treo ở hai mã đều có thể chặn quyền
  của khóa khác. Q121/OMA cần kiểm completion theo account, instrument và
  side, giữ guard cùng khóa, spot và giới hạn packet. Với capped bằng 0
  phải kiểm lệnh khác có thể làm vị thế mở lại, tránh gán nhầm mask.
  CL584 còn câu hỏi về actor Running khi stop bị bác mà không còn
  lệnh bảo vệ. Không tính các ô chưa có hợp đồng là PASS nghiệp vụ.

Đã giữ lại lỗi trích đoạn fixture Rust và dấu nháy launcher CL574,
cả hai xảy ra trước khi có phép đo. Chạy lại với fixture đã sửa. Không
ghi đè bản cài cũ. Phục hồi bằng core cũ và ELF 078bb6e2 trong môi
trường riêng chỉ để đối chứng. Tiếp tục CL564–603 theo từng phiếu.

<a id="cl603-intake"></a>
### CL564–603 · Kiểm độc lập trên hai cặp bản cài

Ngày 23/12/2026 UTC. [Phiếu 40 vòng](QUANTBT_CLAUDE_EXECUTION_CL564_CL603_VI.md)
và [sổ từng ID](ag_cases/verification-claude-cl603-intake.json). Claude
giữ core b0da76d4 và ELF 078bb6e2. Codex xác minh manifest, import,
JUnit, request, trace, cleanup rồi chạy độc lập các test đã niêm trên
core cùng hash và ELF 7f25113e của [F14](#cl-f14-installed). Mỗi
bản cài dùng một worker. Số ca tính trên một vai trò. Đếm lại cả hai
vai trò sẽ nhân đôi cùng một kịch bản.

40 ID chính gồm 1.634 ca mỗi vai. Từ 152 ca đỏ
còn 104 trên F14. 1 lượt bổ sung có 34 ca,
0 đỏ trên F14. Số ca pytest gồm cả các đối chứng và ô
chỉ ghi hành vi. Nhiều ca có thể cùng một nguyên nhân. Ngoài bảng,
Codex chạy thêm 46 ca độc lập, 23 đỏ mỗi vai về F15 và F18.

| Nhóm | Vòng | Ca mỗi vai | Đỏ ban đầu | Đỏ trên F14 |
|---|---:|---:|---:|---:|
| F13 | 5 | 150 | 2 | 2 |
| F14 | 8 | 296 | 48 | 0 |
| F15 | 5 | 190 | 26 | 26 |
| F16 | 2 | 68 | 22 | 22 |
| F17 | 10 | 729 | 0 | 0 |
| F18 | 10 | 201 | 54 | 54 |
| Bổ sung | 1 | 34 | 0 | 0 |

#### Phát hiện ảnh hưởng tới tài khoản

1. **F18 · Q121/OMA.** [CL571](ag_cases/claude_queue/receipts/CL571.json)
   và [kiểm bổ sung](ag_cases/verification-cl571-independent.json).
   NET hai mã. A long 10 ở 100, B short 6 ở 110. Sau hai phí, tiền
   là 10.800 cent. Cùng mark 60, NAV bằng 10.800 − 40.000 + 30.000
   = 800 cent. MM bằng 960 cent. TP mua trên B tăng từ 6 lên 7 lot
   chặn IOC thanh lý A, để A còn 10 thay vì 8, tiền 10.800 thay vì
   3.700 cent. Khôi phục tại t13 cho cùng kết quả. Sáu kiểm riêng qua
   stream dùng committed_carry_prices_v2 xác nhận mốc thiếu MM. Báo cáo
   trên frame cố định còn dùng giá 100 của A, cho NAV 40.800 và MM
   1.360 cent. Không dùng frame đó làm oracle tại lúc xử lý mandate.
   Thử thêm 20 ca giá 85 với depth 1–5, trần 4 và phí 100 cent. TP 5, 6
   giữ đúng lượng và tiền so với bỏ TP. TP 7, 12 chặn cả mười lần.
   CL572 còn hủy phần dư lệnh đã khớp một phần ở phía hedge độc lập.
   Cần xét khóa vị thế trong orders/risk.rs trước khi bác completion.
   Kiểm giữ quyền ở cùng khóa, giới hạn tám packet, tiền giữ và trường
   hợp lệnh bị cắt về 0. CL573 chưa chốt quyền với spot chung tài sản
   cơ sở. Giữ guard SELL trên pool thiếu hụt theo hợp đồng đã công bố.
2. **F15 · Q121/RI.** [Đối chứng CL599](ag_cases/verification-cl599-independent.json).
   Với SEQUENTIAL_FEEDBACK, orders/dispatch.rs ghi quyết định ngay khi
   nhận Feedback. Trong 20 ca riêng gồm 10 cặp chạy liền và restore sau
   chuyển quyền, ID lưu trùng callback thực sự đổi sổ. Cả 12 ca đổi sổ
   ở Feedback bị netted_risk_attribution.py từ chối. Tám ca tại Decision
   đọc được. Loại sáu kỳ vọng chỉ cho phép Decision của CL599 khỏi
   kết luận lỗi nghiệp vụ. Giữ JUnit gốc. CL600–602 còn tái hiện ở
   correction và trường hợp nhận bill mã khác. Cần xác minh đúng event
   dẫn callback, actor, ordinal, receipt và quyền tại fixing. Tránh gán
   sang Decision kế tiếp hay nhận mọi Feedback. CL603 bác 24 bản sao
   sai khi đọc, chưa có kiểm archive và chưa chứng minh phân biệt hai
   report hợp lệ cùng ns. Kiểm lại các ca âm này sau khi sửa.
3. **F16 · Q121.** CL582–583 còn cho SELL qua minimum khi so bằng cận
   trên dùng để tính dự phòng. Cần kiểm minimum theo hợp đồng giá lệnh,
   giữ dự phòng theo cận, thử sát biên trước và sau amend.
4. **F13 · Q121/RI.** CL598 nối hai đoạn V1 ghi lại cùng source event
   khi đổi operation ID, phí 20 thành 25 cent, net 280 thành 275 cent.
   V2 từ chối. Kiểm định danh trước posting và tại phép nối. Giữ ca
   đối chứng hai fill thật cùng giá và các namespace độc lập.

#### F17 · OMA/Q121 · Bảo vệ lệnh và đường giá

- CL584-08 bổ sung 34 ca. Sau khi stop bị bác do minimum, có thể còn
  3 lot cần bảo vệ, 0 lệnh bảo vệ đang làm việc và trạng thái Running.
  Thêm giờ gọi chiến lược hoặc chỉ tăng thanh khoản không làm phát sinh
  retry. Report của lệnh khác có thể kích hoạt retry hoặc chuyển sang
  Incomplete. CL587 giữ tách OCO và hàng của hai chủ nhưng có trường
  hợp native dùng hết lượt, bỏ 5 lot không có stop. Khi thiết kế alpha
  phải đọc lượng bảo vệ thực tế, trạng thái task và lệnh đang làm việc.
  Chưa có cam kết về retry sau reject tĩnh. Cần chốt khi nào thử lại,
  giới hạn và lý do báo thiếu bảo vệ trước khi sửa hành vi.
- CL588 kiểm FOK không dùng mất depth khi thiếu một lot, IOC khớp một
  phần và GTC giữ 101 cho phần dư. Snapshot lặp không cho lệnh sau dùng
  lại lượng đã khớp. Còn câu hỏi về phần dư khi snapshot tăng cùng giá.
  CL589 kiểm cancel trước và sau partial. Sáu ca cancel trùng thanh
  khoản chỉ ghi hành vi. [20 ca đo trần giá](ag_cases/verification-cl589-band.json)
  ngoài bảng giữ giá thoát 110 và tiền 20.000. Với short tại 100, chỉ
  đổi trần 600 lên 601 cho 40 lot hoặc 433 lên 434 cho 60 lot làm
  chuyển từ đóng đủ sang từ chối. Trên các ca bị bác, native báo thiếu
  tiền 30 lần, client 20 lần. Cần chốt cận vốn cho cover thị trường
  reduce-only. Không thể suy ra quyền khớp chỉ từ giá thực hiện sau đó.
- CL590 dùng 84 ca với Python, Rust và NautilusTrader 1.230.0. Nến
  100/106/96/100, mua 98 TP 103 SL 97. OHLC và OLHC cho lãi gộp −1,
  chuỗi 100 → 106 → 98 → 104 → 96 → 100 cho +5. Mỗi bước giá là
  một nến phẳng tổng hợp. Bốn ca khác quy tắc stop của Nautilus chỉ
  ghi nhận. Không suy ra biên PnL hay parity phí. CL591–593 kiểm
  OCO khác chủ, liquidation ở Open và restore sau seal. CL591 có
  128 ca, vượt dự toán 100. Sau lỗi callback CL593 cần checkpoint
  từ trước lỗi để đọc lại kết quả. Chưa có kiểm reconnect thực.

#### Nghiệm thu hồ sơ và giới hạn

Đối chiếu đủ 86 manifest kể cả lượt loại. Riêng CL588-04, người viết
sửa số dòng tài liệu từ 40–44 thành 34–38 sau khi niêm. Bản khôi phục
riêng khớp đúng hash gốc. Đã so từng byte và lưu cả hai hash trong sổ.
Không thay manifest. Từ nay ghi đính chính riêng. Đã kiểm các commit
theo ID và kết luận FINAL. 22 FINDING, 14 READY, 4 PARTIAL trên pin
ban đầu. CL573 còn quyền spot chung base, CL585 thiếu ACK sau gap,
CL586 thiếu tương đương trailing trên BAR1M và CL603 thiếu archive.
48 ca chuyển xanh đều thuộc F14, gồm cả amend tăng cỡ nay bị từ chối
khi maker đối ứng cùng nhóm còn hiệu lực lúc đến. Không dùng kết quả
của F14 để đóng các mục khác. Giữ pin gốc để rollback trong môi trường
riêng. Không có nghiệm thu venue, paper/live hay CI trong lượt này.

<a id="cl604-cl643"></a>
### CL604–643 · Gói sửa và kiểm chéo

[Phiếu Claude](QUANTBT_CLAUDE_EXECUTION_CL604_CL643_VI.md).
Trên nền ede7f1b, Codex xử lý theo [ma trận cũ](#cl603-intake).
F18 giới hạn theo khóa và kiểm cả khi cắt về zero. F15 giữ event thực,
chặn giả mạo. F16 tách minimum khỏi reserve. F13 chặn trùng khi nối
trước khi trả kết quả. F17 kiểm số lần thử sau reject, tình trạng bảo vệ
và quyền thoát. Giữ quy tắc dự phòng và giá đã công bố. Kiểm cả ca sai
và đối chứng trên hai vai trò cài độc lập. Mỗi ca phải ghi giới hạn.

<a id="cl643-source"></a>
### CL604–643 · Checkpoint 1 trên 541e2f8 · Chờ installed

[Biên nhận source và hash](ag_cases/verification-cl643-source.json).
Trên pin Claude b0da76d4 và 078bb6e2, 18 ID đầu có 19 lượt niêm,
780 ca mỗi vai và 91 ca đỏ theo JUnit gốc. CL639-01 là 64 ca owned
bracket, CL639-03 là 36 ca OCO thường. Không cộng hai vai thành số
ca khác nhau. Các fixture sai và lần gọi wave3 không tìm thấy file
được giữ riêng. Các kết luận áp dụng cho mô phỏng local.

| Owner | Commit | Đối chứng và phạm vi |
|---|---|---|
| Q121/OMA F18 | 70fe320 | Cắt lượng giảm về tồn có thể đóng khi khóa độc lập, kể cả zero. Cùng khóa có thể đổi tồn vẫn bị bác. Kiểm thêm hedge và IOC sau breach 800 so với MM 960. |
| Q121/RI F15 | 8947f50 | Lưu cả callback và event thay đổi sổ. Đọc theo dispatch thật khi Feedback đến trước Decision. Snapshot cũ thiếu witness chỉ hỗ trợ Decision. Cần giữ digest đáng tin cho cả gói. |
| Q121 F16 | af5d81e | Dùng limit và lượng còn lại cho minimum. Cận trên vẫn dùng cho reserve. [23 ô quan sát](ag_cases/verification-cl628-minimum.json) có thêm 12 sai khác SELL trên pin cũ, gồm hai ô làm tròn. |
| Q121/RI F13 | 556028a | Chặn trùng source event kể cả khi đổi operation giữa các đoạn V1. Giữ kết quả độc lập, không công bố tỷ lệ thắng từ join lỗi. |
| OMA/Q121 F17 | 541e2f8 | Chặn phát lại cùng child bị bác vì minimum. Trả Incomplete khi stop bị bác trên lượng dư không thể đổi và mọi child đã terminal. Lượng thật vẫn còn trong ledger. |

Rust workspace 1.960 đạt, 12 ignored. Python source với ELF F14
7f25113e đạt 40/40 ca lịch sử và phân bổ. Lượt money có 288/302.
Sáu kỳ vọng CL599 chỉ cho Decision trái với log đổi sổ trực tiếp,
20/20 đối chứng độc lập qua cả restore đạt. Tám ô CL614 cố định hành
vi cũ nhận ID giả, kiểm lại 24 ô tráo ID đều không nhận ID khác.
Giữ 14 ca đỏ gốc. Các lượt wave2, wave3 chạy lại, paths, owned lần
lượt đạt 94, 168, 96, 64. CL641 chỉ dùng Nautilus trên đường từng
tick chung semantics. Không diễn giải OHLC/OLHC thành biên PnL.

Codex giữ mở phần replay native, hai wheel, các lượt Claude tiếp theo
và cleanup cuối. Khi đổi runtime phải kiểm lại input, SDK và ELF.
Giữ vùng scratch đang dùng trong .maturin/codex-cl643. Không suy
parity paper/live hoặc công thức riêng của sàn từ các kiểm này.

<a id="cl643-replay-24"></a>
### CL604–643 · Checkpoint 2 · 24 ID, 25 bộ dữ kiện

[Đối chiếu JUnit từng tên ca và hash test](ag_cases/verification-cl643-replay-24.json).
Hai vai cài trên pin cũ cùng ghi 1.048 ca mỗi vai, 108 đỏ gồm 47 F18,
36 F15 và 25 F16. Các ô quan sát được chấm sau niêm giữ riêng.
Trên source với ELF F14, 36/36 ca F15 cũ bị lỗi đã đạt. Tám ô CL614
giữ kỳ vọng cũ chấp nhận ID giả đã nêu ở checkpoint 1. CL620 đạt 72/72
gồm hai mã nhận bill t30, thay correction tương lai và đảo đầu vào.
CL634 giữ 36 ca đúng theo sổ cũ nhưng cần kiểm riêng số reject lặp
và lượng stop thật sau khi thay native.

Sau runtime 541e2f8, 153c98e chỉ bổ sung test Rust vào pending_tests.rs.
Engine đạt 1.144 ca và 12 ignored. Đã thử hai thứ tự lệnh spot và
reduce với tồn 0 hoặc 3 để kiểm vị trí bit và kích thước packet.
Không cộng các lượt hồi quy lặp vào số ca khác nhau. Q121/OMA còn
kiểm hai bản đóng gói với ELF mới. Giữ nguyên CI và phát hành.

<a id="cl644-cl683"></a>
### CL644–683 · Bàn giao cuốn chiếu ngày 23/12/2026

Theo [phiếu 40 vòng](QUANTBT_CLAUDE_EXECUTION_CL644_CL683_VI.md)
và [guide nghiệm thu](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#cl604-cl643),
Claude kiểm F17, F15, F18/F16 và F13 trên hai vai trò đã ghim, mỗi nhóm
nhận tiếp sau bàn giao. Codex kiểm độc lập từng ID qua hash, JUnit, trace,
oracle và đối chứng âm, giữ riêng bằng chứng bản cũ và tái kiểm bản sửa.
Exit cần biên nhận từng ID, đính chính có liên kết, cleanup và FINAL.
Ghi nợ theo ID, owner, route, ca tái hiện và điều kiện đóng. PARTIAL
không tính đạt. Giữ hạn mức Claude 1 GiB, Codex 12 GiB cho đợt đang chạy,
chừa 5 GiB và 100.000 inode. Không đổi job, nhánh khác, CI hoặc phát hành.

<a id="cl621-source"></a>
### CL621 · Quyền chuyển lot khi callback được đánh thức bởi receipt

Q121/RI phát hiện hồi quy từ 8947f50 ở 8/100 ca CL621 và hai ca mới
trước và sau checkpoint lúc nhận funding. Với delivery mặc định,
`wake_for_order_receipt` tạo Decision ở microstep kế. Ghép Feedback theo
thứ tự dispatch với Decision theo ID cấp tăng, cùng actor, role và các
clock mà `schedule_order_actions` đã sao chép. Cấm dùng sự kiện nguồn
làm sự kiện dispatch. Hai policy feedback trực tiếp giữ ID sự kiện thực.
Giữ điều kiện digest tin cậy của snapshot và khả năng đọc Decision cũ.

Source và ELF F14 7f25113e đạt 182/182, gồm 100 ca CL621 và 82 hồi quy
cùng đối chứng. Xem `.maturin/codex-cl643/wave7/{py,third}.xml`,
`receipts/red621b.xml` và `receipts/cl621.cleanup` trong cùng đợt.
Loại lần soạn fixture red621.xml do thiếu slot khai báo và một ô tráo
ID thành chính nó. Chờ kiểm hai vai trò trên ELF mới. CL654 trở đi kiểm
thêm hoán vị cùng ns và sai nguồn. Không suy diễn parity venue.

<a id="cl634-child"></a>
#### CL634–04 · Đính chính cách đọc lượng bảo vệ

OMA/Q121 giữ nguyên hồ sơ cũ và đính chính theo
`.maturin/claude-review-01/corrections/CL634-04.md`.
[Hướng dẫn](../docs/upgrades/q121-10/oco_bracket_profiles.md) và
`test_bar1m_stop_below_minimum_reports_unprotected_remainder` đã tách
lượng parent với cam kết thoát. Hai policy trên ELF F14 đều giữ 3 lot,
0 lot cam kết và không còn lệnh bán hoạt động. Cả hai vẫn báo Running
trên ELF cũ, đúng lỗi cần kiểm lại sau 541e2f8. Chỉ đạt khi ELF ứng viên
trả Incomplete, MINIMUM_CHILD_REMAINDER và đúng một lần bác.
Bằng chứng tại `.maturin/codex-cl643/receipts/residual634b.xml`
và `residual634.cleanup`. Không ghi đè lần chạy trước.

<a id="cl654-recheck"></a>
#### CL614–623, CL629–632 và CL654 · Tái kiểm source

[Đối soát từng ID và cleanup](ag_cases/verification-cl621-cl654-source.json).
Đối chiếu tên ca và hash bản niêm, JUnit và trace trên source 32a98bc
với ELF F14. Cả 116 ca từng đỏ trên pin của Claude trong 15 ID này đã
đạt. JUnit thô 998 đạt, 12 sai khác với kỳ vọng cũ trong 1.010 ca.
Tám ô CL614 từng chấp nhận tráo ID. Nay 52 lần thay bằng ID khác bị bác,
bản hợp lệ vẫn đọc được. Bốn ô CL623 từng không đọc được khi dùng
SEQUENTIAL. Nay cả ba policy đều đọc được và các test entitlement đạt.
Không đổi kỳ vọng trong bản niêm. Số này gồm 100 ca CL621 và loại 82
ca repo trong cùng JUnit. Lần gọi sai danh sách file không có ca chạy,
đã lưu log riêng. Dung lượng khả dụng của host giảm 29.786.112 byte
trong cửa sổ đo. Giữ nguyên môi trường, chứng cứ và job đang xếp hàng.

<a id="cl643-intake40"></a>
#### CL604–643 · Đã nhận 40/40 ID, chưa đóng ứng viên

[Biên nhận theo vai trò và tái kiểm](ag_cases/verification-cl643-intake40.json).
Claude chạy synthetic trên core b0da76d4 và ELF 078bb6e2. Codex đã
đối chiếu hash, JUnit và trace hai vai trò của 40 ID, gồm 27 FINDING,
11 READY, 2 PARTIAL. Mỗi vai trò có 1.798 ca, 210 ca đỏ trên bản cũ.
Một lỗi có thể xuất hiện ở nhiều ID. Tách 64 ca bổ sung CL639–01.
Loại CL621–03 quá hạn mức, CL639–02 nhầm tệp và CL638–03 thiếu cột.
Bản tổng kết ở `.maturin/claude-review-01/FINAL_CL604_CL643_VI.md`.

Source 32a98bc với ELF F14 đạt 134/138 trong lượt riêng CL633, CL638 và
CL655. Bốn đối chứng CL633 chưa đọc được đoạn restore có CarryBundle
rỗng. Q121/RI cần kiểm hợp đồng readback có funding, giữ chặn trùng
và kiểm đối chứng sạch trước khi mở rộng quyền. CL643 chỉ kiểm phát lại
trong một tiến trình. Không chứng nhận reconnect thực. CL654 và CL655
thuộc phiếu sau, đã tiếp nhận riêng. Giữ hàng đợi Primus main và nợ
hai bản installed. Không xóa scratch đang dùng. Host giảm 37.371.904 byte.

<a id="cl684-cl723"></a>
### CL684–723 · Thứ tự khớp, số vốn khả dụng và độ phủ lịch sử

[Phiếu 40 ID](QUANTBT_CLAUDE_EXECUTION_CL684_CL723_VI.md) nối
[CL644–683](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#cl644-cl683).
Claude nhận tiếp theo bốn nhóm, giới hạn chung bốn nhóm soạn, một probe
và một quick đủ điều kiện. Giữ pin hai vai trò và ngân sách 1 GiB của
Claude. Codex kiểm từng hash, trace, JUnit và đối chứng độc lập. Ưu tiên
CL679 với đoạn giữa trung tính, tách kết quả trên tập con với claim toàn kỳ.
Exit cần biên nhận từng ID, phân loại nợ theo owner và route, cleanup
và FINAL. PARTIAL không tính đạt. Chưa có quyền mở CI hoặc phát hành.

Bobby cho phép dùng slot khác cho lượt dựng ELF đang đợi. Codex dùng
Primus check 2 CPU, 6 GiB, giữ nguyên job và hàng đợi main. Khóa chung
chỉ cho phép một lượt dựng với source đã ghim. Giữ trần tăng 12 GiB,
dự phòng 5 GiB và 100.000 inode. Giữ lại log, wheel, sdist, ELF và receipt.
Không dùng quick hoặc probe để build. Hai vai trò installed phải cùng
ELF, khớp package source và đối chiếu từng ca, kể cả các ô ghim lỗi cũ.

<a id="cl724-cl843"></a>
### CL724–843 · 120 vòng, tám nhóm soạn và một người đọc chéo

Bobby duyệt tăng số nhóm ngày 23/12/2026. Theo [phiếu chi tiết 120 ID](QUANTBT_CLAUDE_EXECUTION_CL724_CL843_VI.md)
và [guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#cl684-cl723),
tám nhóm mỗi nhóm nhận 15 ID sau khi giao phần cũ. Thay mức bốn nhóm
soạn trước đó. Không tăng số lượt chạy đồng thời hoặc ngân sách.
Kiểm wick, trigger, matcher, sở hữu, funding, margin, reserve, win rate
và phạm vi archive bằng đối chứng một biến và oracle độc lập. Tách
đường giá mô phỏng với chứng cứ venue. Claude giao từng ID trên pin cũ.
Codex đối chiếu hai vai, hash, JUnit, trace và ghi nợ theo route, owner,
kết quả và điều kiện đóng. Exit cần đủ ID, cleanup, FINAL và tái kiểm
bản sửa riêng. Không tự ký PARTIAL. Giữ CI và phát hành tạm dừng.

<a id="cl679-source"></a>
### CL656–663 và CL674–681 · Hai lần kiểm độc lập về clock và lịch sử

[Đối soát 16 ID](ag_cases/verification-cl644-cl683-transfer-history.json).
Hai dải này khác 15 ID trong lượt CL621 dù tổng số ca cùng bằng 1.010.
Trên source 32a98bc và ELF F14, 92 ca đỏ theo pin cũ đều đạt.
JUnit thô có 1.004 đạt và 6 ô CL656 khác với kỳ vọng đã ghim.
Trong 24 đối chứng tráo ID, cả 52 lần tráo đều bị bác. Giữ hồ sơ lỗi
nạp fixture CL678 và lượt launcher thiếu script riêng. Đã kiểm lại sau
khi bổ sung các tệp import theo đúng hash. Chưa thay kết quả installed.

Q121/RI xác nhận dấu hiệu CL679 trên cả hai hướng và cả V1/V2.
[Điều kiện công bố win rate](../docs/outcome_accounting.md#linked-native-fill-history)
đòi đủ lịch sử gốc. Ranh giới bằng nhau không xác thực đủ đoạn. Tiếp tục
CL714 và CL814–828. [Cách chia funding](../docs/alpha_portfolio.md)
bổ sung ví dụ CL699 theo split_counts và thứ tự sorted của held.
Giữ nguyên cách ghi sổ. Tài khoản bảo toàn từng count, các chủ có thể
chịu phần dư lặp lại. Giữ đính chính CL651 và CL699 ngoài receipt cũ.

<a id="cl683-installed-checkpoint"></a>
### CL644–683 · Đã tiếp nhận đủ ID, đang kiểm installed

[Biên nhận và hash các lượt chạy](ag_cases/verification-cl683-installed-checkpoint.json).
Trên pin cũ Claude giao 40 ID, 1.915 ca mỗi vai, 186 đỏ, giữ riêng 36 ca
CL650–03. Nhãn lúc nhận gồm 21 FINDING, 17 READY, 2 PARTIAL. Sau đọc
chéo chuyển CL652 sang PARTIAL vì chưa có child IOC. Đợi phiếu bổ sung
CL646, CL652, CL655, CL670 và CL682. Giữ riêng thiếu lịch sử CL679.
Bốn ô CL677 chỉ chứng minh ID lặp chưa bị bác. Sáu ô CL670 thiếu tiền
lệnh sau, không cho biết depth còn hay hết.

Bobby cho dùng slot khác. Primus check dựng native sau 222 giây chờ.
Đóng gói core ban đầu thiếu build. Giữ nguyên wheel native, dùng build
1.5.0 và pyproject_hooks 1.2.0 từ cache, chạy lại sau 354 giây chờ.
Trong lúc đợi, kernel dừng job Python khác tại trần main 8 GiB. Đã lưu
chứng cứ main-oom ở .maturin/codex-cl643/receipts, xác minh không còn
process hay dependency, giữ khóa và khởi tạo lại riêng slice trống.
Hash của unit, launcher và helper giữ nguyên. Không đổi giới hạn.

Hai core wheel giống nhau, 899 file khớp source, ELF f7bd0976. Chín
nhóm đã đối chiếu ở checkpoint có 2.548 ca mỗi vai trò, 2.524 đạt và
24 đỏ. Đúng 16 ID của [roster lịch sử V3](../tests/v3_history_roster.json)
đều bị chặn bởi EVENT_V3_RETIRED. Bộ retirement riêng đạt 18/18.
Tám ô CL614 lưu hành vi cũ. Cả 52 lần tráo ID bị bác và 24 bản gốc
đọc đúng. Không tính các ca đỏ thành PASS. Lần nạp CL647 thiếu fixture
01 được lưu riêng. Chạy lại wave16r đạt 164/164 cả hai vai. Giữ artifact,
log, bộ cài và scratch còn dùng. Host giảm 250.171.392 byte trong cửa
sổ đo. Chưa kết luận các nhóm đang chạy. CI và phát hành vẫn tạm dừng.

<a id="cl844-cl963"></a>
### CL844–963 · 120 vòng kiểm định bổ sung ngày 23/12/2026 UTC

Mục tiêu là kiểm lại quyền dùng lot và vốn khi lệnh cạnh tranh, từ thứ tự
trigger trong nến đến ledger, mẫu số win rate và khôi phục. Theo
[phiếu và ma trận 120 ID](QUANTBT_CLAUDE_EXECUTION_CL844_CL963_VI.md)
và [quy trình](QUANTBT_CLAUDE_EXECUTION_HANDOFF_VI.md). Claude tiếp nhận
cuốn chiếu tám dải, mỗi dải 15 ID và một người đọc chéo dùng chung.
Giữ nguyên pin hai vai trò, một probe và một quick qua Primus. Claude
tăng tối đa 1 GiB, Codex dùng tiếp ngân sách 12 GiB, chừa 5 GiB và
100.000 inode. Giữ nguyên seal, JUnit, trace, artifact và receipt cleanup.

Exit từng ID cần oracle riêng, đối chứng thay một biến, hash khớp hai vai
trò và giải trình mọi ca đỏ. Codex kiểm độc lập, ghi commit local từng ID,
giữ riêng nợ theo owner F13/F15/F16/F17/F18 và chạy lại phần bị ảnh hưởng
trên ứng viên khi sửa. Giao việc chưa phải nghiệm thu. Không mở CI hay phát hành.

<a id="cl843-rolling-review"></a>
### CL644–843 · Kiểm độc lập và bàn giao CL844–963

[Biên nhận installed](ag_cases/verification-cl683-installed-final.json)
trên source 32a98bc, ELF f7bd0976, wheel trực tiếp và từ sdist cùng
39148704. Mỗi vai trò có 7.308 lượt chạy trong 28 nhóm, 7.254 xanh và
54 đỏ. Các lượt có giao nhau và gồm cả ô chỉ quan sát. Giữ nguyên JUnit.

| Số đỏ mỗi vai | Kết luận và điều kiện đóng |
|---|---|
| 16 | Đúng roster lịch sử V3 bị chặn. Guard V3 kiểm riêng. |
| 24 | CL614/623/656/599 giữ kỳ vọng cũ. Đã kiểm từ trace việc từ chối đổi nguồn, đọc ba đường callback và clock Feedback đúng ordinal. |
| 4 | CL633 ghi tiền đúng, từ chối report khi CarryBundle rỗng. CL720 đối chứng 38 ca. Q121/RI giữ giới hạn cho đến khi chốt quyền đọc theo schema. |
| 8 | CL694 đếm thiếu callback. Kiểm bốn cặp Feedback mỗi ca và chạy CL694-03 với oracle sửa. |
| 2 | F10/CL707. Rebate 800 cent của A tại t22 cấp sức mua cho B ở t20. B lên 9 thay vì 1 lot. Q121/OMA cần tách tiền đã post, kiểm lại ngưỡng 7.100 cent, lệch một cent và đổi thứ tự hai mốc. |

CL694-03, CL707-03 và CL716-03 đạt 20/20 mỗi vai. Đổi rebate thành tiền
sẵn có kiểm đúng ngưỡng nhưng chưa đóng F10. CL688 có 28 quan sát được
đối chiếu sau niêm theo [quy tắc trigger-OCO](../docs/upgrades/q121-10/oco_bracket_profiles.md#when-a-triggered-tp-remains-unfilled).
Oracle mức tối thiểu sai 12/23 trên pin cũ, không lệch trên hai wheel mới.

Pin Claude cũ có đủ 40 ID CL684–723, 1.632 ca mỗi vai, 40 đỏ. Sau đọc
chéo có 29 READY, 9 FINDING và 2 PARTIAL gồm CL697 và CL703. Đến 80eb034
đã kiểm 104/120 ID CL724–843, 4.517 ca mỗi vai, hai ca đỏ CL775 thuộc F15.
CL820 chỉ có số episode nên giữ PARTIAL. CL729 có bản gốc khôi phục đúng
hash và bản thêm một dòng giới hạn lưu riêng. Không nâng các lần đo bổ sung
thành xác nhận toàn ID. Claude đã ACK [120 vòng kế](QUANTBT_CLAUDE_EXECUTION_CL844_CL963_VI.md)
và nhận thêm đối chứng tại NAV bằng zero, FX hết hạn và giảm nhu cầu vay.

<a id="cl964-cl1155"></a>
### CL964–1155 · Nghiệm thu của Claude và kiểm độc lập của Codex

[Unified plan](implement.md#cl964-cl1155). Trước CL1000 dùng launcher và
seal hiện hành. Từ CL1000 dựng ba tệp bằng
[prepare_four_digit.py](ag_cases/claude_queue/prepare_four_digit.py)
từ W. Dùng đường dẫn tương đối trong D/four_digit khi gọi, giữ manifest
riêng từng lượt. Lỗi pin hoặc output khác bản dựng phải dừng riêng dải
chịu ảnh hưởng và báo chủ điều phối. Không thay bản ba chữ số.

Kiểm tại W ngày 23/12. Hai launcher qua 64 ô ID và attempt, seal qua sáu
ô. Đã so phần chạy và khóa với bản cũ, thử sai pin, chạy tạo hai lần và
xác minh lại D/pins.sha256. Giữ ba output f49727f4, d284d88a và 9fb3450e,
cùng launcher.log và launcher.sha256 ở .maturin/codex-cl643/intake964.
Không xóa tệp. Dung lượng trống toàn host giảm 15.626.240 byte, còn
516.646.473.728 byte và 80.709.240 inode. Đây là kiểm trình điều phối.
Phải kiểm receipt đầu bốn chữ số trước khi xác nhận chạy installed.

[Phiếu CL964–1155 và tiêu chí nghiệm thu từng ID](QUANTBT_CLAUDE_EXECUTION_CL964_CL1155_VI.md).
Claude chấm hai vai trên pin b0da76d4/078bb6e2, bàn giao từng ID và
kiểm chéo từng nhóm bốn ID. Tám dải 24 vòng gồm V4/V5, BAR1M, phân bổ,
khả dụng vốn F10, risk, depth, win rate và archive liên endpoint. Chung
một probe và một quick đủ điều kiện qua Primus. Giữ trần tăng 1 GiB
cho Claude, ngân sách Codex 12 GiB, chừa 5 GiB và 100.000 inode.
Exit có oracle, đối chứng, trace từng vai, hash, cleanup, verdict theo
profile và nợ có owner. Codex kiểm ca nghi vấn và xác nhận bản sửa riêng.
Giữ F10/CL707, báo cáo carry và khác biệt NAV bằng zero mở đến khi có
bằng chứng. Không dùng kết quả trên pin cũ thay kiểm ứng viên hiện hành.

<a id="cl889-rebate"></a>
### CL889 · Rebate chờ ghi sổ và sức mua của mã thứ hai

Claude ACK hash 13fa00e6 của phiếu 192 vòng và ba hash launcher lúc
06:42:47 UTC. Đã nhận kết luận kỹ thuật và kiểm chéo CL889-01/02.
[Đối chứng độc lập hai wheel](ag_cases/verification-cl889-rebate.json)
trên 32a98bc cho trace giống pin Claude. Mỗi vai có 1/2 và 9/34 ca đỏ,
đều thuộc F10 đã biết. Ngưỡng B lúc t20 là 7.100 cent. Với 6.300 cent,
rebate 800 của A ghi lúc t19 cho phép nhận B. Nếu tới t21 mới ghi thì
B vẫn được nhận sớm, tại t20 có 9 thay vì 1 lot và 6.200 thay vì 6.300
cent. Đổi riêng receipt và khôi phục ở t19, t20 hoặc t21 vẫn tái hiện.
Đối chứng vốn sẵn có 7.099/7.100/7.101 cent đều đúng. Giữ riêng MM sau
fill. Theo [quy tắc về rebate](../docs/upgrades/q121-09/queue_latency_limits.md),
Q121/OMA phải loại khoản chưa post khỏi sức mua lệnh khác, giữ quyền
dùng khoản đã post và chạy lại CL707, CL889 cùng đối chứng hai vai.
Không sửa runtime ở bước giao việc. Primus quick chờ 6 và 4 giây, giữ
bằng chứng, dung lượng trống toàn host giảm 1.994.752 byte.

<a id="cl1156-cl1283"></a>
### CL1156–1283 · Bàn giao 128 vòng sau khi Claude tiếp tục phiên

Bobby giao tiếp ngày 23/12/2026 UTC. Theo
[ma trận và tiêu chí nghiệm thu](QUANTBT_CLAUDE_EXECUTION_CL1156_CL1283_VI.md)
và [quy trình chung](QUANTBT_CLAUDE_EXECUTION_HANDOFF_VI.md).
Mục tiêu là xác minh thứ tự giá và lệnh, bảo vệ sau khi thanh lý bị bác,
vốn có thể dùng, độ mới FX và lịch sử. Tám nhóm chốt phần dở rồi nhận
mỗi nhóm 16 ID. Claude nghiệm thu hai vai trên pin cũ, báo từng ID và
kiểm chéo mỗi bốn ID. Codex kiểm nguồn, JUnit, trace, oracle và bản sửa
trên ứng viên riêng. Giữ mỗi ID thiếu hợp đồng hoặc dữ kiện ở PARTIAL.
Không coi số lượt xanh là số hành vi đã xác nhận.

Giữ một probe, một quick đủ điều kiện, tăng tối đa 1 GiB cho Claude,
Codex tiếp tục trong 12 GiB. Chừa 5 GiB và 100.000 inode, giữ artifacts,
JUnit, trace, log và cleanup từng lượt. Q121 95d4679, RI 3000958, OMA
26aaa56, NEXT-07 d05872d không đổi tại checkpoint. Phần giao chỉ là
plan và bằng chứng, không ghép nhánh, CI, push hay phát hành.

<a id="cl843-corrected"></a>
### CL724–843 · Đối chiếu biên nhận sau đính chính ngày 23/12

[Manifest theo ID, số đo và nguồn đính chính](ag_cases/verification-cl724-cl843-final.json).
Tại 69c2f3c, đối chiếu đủ 120 ID trên pin Claude b0da76d4, ELF 078bb6e2.
Mỗi vai có 4.684 lượt trong các attempt chốt, gồm cả ô quan sát và bốn
ca đỏ thuộc CL775 (F15, đọc bill sau revision) và CL827 (F13, đọc lại
source ID khi nối lịch sử V1). Giữ hai lỗi cho Q121/RI tái kiểm trên
ứng viên riêng. Không tính hai vai thành hai phát hiện độc lập.

- 113 READY theo phạm vi đo. CL817-07 nối đúng đoạn chỉ có reject,
  hai vòng và một thắng. CL828-02 phát hiện mất đoạn giữa bằng manifest
  đã lưu bên ngoài, dù số tiền không đổi và win rate từ 0,5 lên 1.
  Giữ cả FINAL trước đính chính và hash bản bổ sung.
- 5 PARTIAL. F15 còn CL759, CL762, CL776, CL780 về correction, quyền
  theo cohort và quy đổi. F18 còn CL788 về thanh lý khi không đủ tiền
  đóng toàn lượng. Không giả định có quyền tự chia nhỏ mandate.
- 2 FINDING nêu trên. Số ca trên pin cũ không xác nhận runtime mới.

Đã kiểm riêng tám lượt CL875–882 và CL1108–1109 thiếu tệp phân loại
rời. Ánh xạ test ID sang kind từ bản bổ sung khớp từng trace đã niêm
và JUnit hai vai. Giữ nguyên tệp gốc. CL859-05 có skip, CL861-03 thiếu
bốn trace và CL958-01 lệch byte được giữ riêng. Dùng lượt bổ sung đúng
phạm vi khi nhận bằng chứng. Chưa chốt hai phiếu CL844–963 và CL964–1155.
Đợt này kiểm dữ liệu đã lưu. Không chạy engine, không xóa scratch.
Toàn host giảm 67.977.216 byte trống, còn 516.421.472.256 byte.

<a id="cl1284-cl1443"></a>
### CL1284–1443 · Kiểm tra journal xuyên phiên và khớp lệnh

[Ma trận 160 ID](QUANTBT_CLAUDE_EXECUTION_CL1284_CL1443_VI.md) và
[quy trình phối hợp](QUANTBT_CLAUDE_EXECUTION_HANDOFF_VI.md). Bobby giao
tiếp ngày 23/12/2026 UTC. Claude nhận tám dải 20 ID, kiểm từng ID và
đọc chéo mỗi bốn ID, ưu tiên CL1256/F19, F10 và trạng thái bảo vệ sau
reject. Q121 phụ trách posting, OMA xét lifecycle, RI kiểm readback.
Codex kiểm độc lập trước khi sửa và xác nhận trên ứng viên riêng.
Ghi rõ oracle, giới hạn, JUnit, trace hai vai, lỗi có đối chứng, owner
và biên nhận cleanup. Không nâng kết quả pin cũ lên xác nhận bản sửa.

Đối chiếu Q121 95d4679, RI 3000958, OMA 26aaa56 và NEXT-07 d05872d.
Chỉ ghi kế hoạch và bằng chứng trong cây đang dùng. Claude dùng một
probe và một quick đủ điều kiện, tăng tối đa 1 GiB, Codex tiếp tục
trong 12 GiB. Chừa 5 GiB và 100.000 inode. Giữ bản cài, log và manifest.
Không chạm job khác, không đồng bộ, CI, push hoặc phát hành.

<a id="cl963-reviewed"></a>
### CL844–963 · 120 ID đã đối chiếu hai vai trên pin Claude

[Manifest chốt theo ID và trạng thái từng lượt](ag_cases/verification-cl844-cl963-final.json).
Mỗi vai có 4.669 lượt trong bảng chốt, gồm 35 đỏ và cả ô chỉ quan sát.
105 ID đạt phạm vi kiểm, 10 PARTIAL và năm FINDING thuộc nhóm đã biết.
F17 gồm CL861–862, F10 gồm CL889–890, F16 gồm CL920. CL889-03 chỉ
kiểm thứ tự bill và đạt, các ca rebate ở lượt 01–02 vẫn đỏ. CL950
chưa so được phí tối thiểu của portfolio. CL845-03 bổ sung ca gap của
CL844. Không lấy lượt skip CL859-05, lượt thiếu trace CL861-03 hoặc
lượt lệch trace CL958-01 để xác nhận đạt. Giữ bằng chứng gốc và mọi
lần chạy lại. Pin hiện hành cần kiểm riêng từng thay đổi runtime.

<a id="cl1256-f19"></a>
### F19 · CL1256, ghi lại fill dùng ID cũ khi mở chủ mới

[Biên nhận kiểm độc lập](ag_cases/verification-cl1256-imported-journal.json)
trên 32a98bc, wheel trực tiếp và từ sdist 39148704, ELF f7bd0976.
[Hợp đồng nhập journal](../docs/upgrades/q121-08/public-order-contract.md)
giữ ID nguồn và ID bút toán đã dùng. Với lệnh còn treo và journal được
nhập ở t8, một PositionFill qua request.operations ở t9 được ghi tiếp
dù dùng lại nguồn 32 hoặc operation 32. Chủ alpha còn 107 thay vì 109
và short 1 thay vì flat. Trên tài khoản khác cùng journal, beta cũng
chịu thêm phí 2 và có 2 lot thay vì 1. Đây là thay đổi bút toán thật.
F13 chỉ liên quan đến ghép báo cáo.

Mỗi vai có 5 ca đỏ trong 13 ca CL1256-03, bỏ hai ca fixture và một ca
chỉ quan sát khỏi kết luận. Tại CL1256-04, hai ca nguồn mới đều đạt.
Hai ca dùng lại nguồn đều sai khi restore trước hoặc sau fill, sai lệch
còn ở t35. JUnit và trace hai vai đã kiểm, trace khớp pin Claude.
Hai lượt Primus probe nhận ngay, giữ bằng chứng, không xóa tệp. Trống
toàn host giảm 413.462.528 byte, còn 513.087.348.736 byte.

Q121 giữ F19 OPEN. Exit cần từ chối dùng lại ID trước khi ghi, giữ tiền
và vị thế, cho phép nguồn mới và correction liên kết hợp lệ, kiểm cả
khi đổi tài khoản trong cùng journal. Kiểm lại các điểm restore, nguồn
từ recorded report và lịch sử qua nhiều chủ trên cả hai vai. Claude
nhận CL1404–1423, Codex giữ sửa engine và nghiệm thu ứng viên riêng.

<a id="cl1444-cl1603"></a>
### CL1444–1603 · Liên kết bút toán và quyền sử dụng tài sản

Bobby giao tiếp ngày 23/12/2026 UTC. [Ma trận 160 ID](QUANTBT_CLAUDE_EXECUTION_CL1444_CL1603_VI.md)
và [quy trình](QUANTBT_CLAUDE_EXECUTION_HANDOFF_VI.md) giữ tám dải 20 ID,
một người đọc chéo mỗi bốn ID. Claude chốt dải cũ, tự nghiệm thu từng ID
trên hai vai b0da76d4/078bb6e2. Ưu tiên tách lỗi mất liên kết F20 khỏi
trùng ID F19. Đo sai lệch từ sự kiện đầu, kiểm đối chứng âm và restore.
Codex kiểm manifest, JUnit, trace, cleanup rồi nhận từng ID. Sai fixture
hoặc thiếu chứng cứ giữ mở. Kiểm lại độc lập bản sửa trên ứng viên riêng.
Claude giữ D, tăng tối đa 1 GiB. Codex giữ K trong 12 GiB quay vòng.
Chừa 5 GiB và 100.000 inode. Giữ bản niêm, không xóa job hoặc dữ liệu,
không CI hay phát hành. Kết thúc bằng FINAL theo từng ID và danh sách nợ.

### CL964–1155 · Đối chiếu sau hai bản đính chính

[192 ID và hash từng lần được chọn](ag_cases/verification-cl964-cl1155-final.json)
trên pin Claude b0da76d4 và ELF 078bb6e2 cho 153 READY, 16 FINDING và
23 PARTIAL. Mỗi vai có 5.864 lượt, gồm quan sát và 78 ca đỏ. Các ID
FINDING thuộc họ đã biết. CL1137 hạ xuống PARTIAL, giữ số của lượt 09.
CL1151 do fixture lọc theo cutoff. CL1130 chỉ chứng minh từ receipt trở đi.

Codex lưu riêng 28 ID cuối dải này, 87 ID của CL1156–1283 và 108 ID của
CL1284–1443 trong các commit 75029c7 đến f357dc8. Mỗi biên nhận ghi đúng
attempt đã kiểm. Khi chốt dải dùng cả các đính chính đã niêm. Không dùng
CL1137-11, CL1412-03 hay CL1412-05 để xác nhận đủ trace theo từng test.
Giữ bằng chứng gốc và launcher. Chưa nghiệm thu runtime qua các số này.

<a id="cl1412-f20"></a>
### F20 · CL1412, mất liên kết khi đọc kết quả đóng vị thế

[Đối chứng trên hai bản cài](ag_cases/verification-cl1412-recorded-links.json)
của 32a98bc, core 39148704 và ELF f7bd0976. CL1412-06 khớp trace Claude.
Mỗi vai 7/17 ca đỏ. Bốn ca gọi lại advance trên phiên đã kết thúc. Bản
sao chỉ bỏ bước gọi lại đó. Đọc kết quả sau restore cho cùng kết quả với
chạy liền. Còn 5/17 đỏ mỗi vai, 10 đối chứng đạt và 2 ca chỉ quan sát.

Lệnh 10, report 732, operation 32. Khi đổi riêng source_event_id từ 32
sang 33, ledger chấp nhận và giữ 33, carry.execution_links vẫn xuất 32.
Cash 108, phí 2 và lot đúng nhưng closed_outcomes trả invalid thay vì
PnL 8. Cả long và short, liền và restore, đều tái hiện. Khi sửa phí
lên 3, cash 107 đúng và PnL 7 vẫn không đọc được. Giữ F20 mở cho owner
native recorded_reports và Q121 readback. Chốt nghĩa ID nguồn trên từng
bảng, xác minh liên kết khi sửa phí, không nới guard chặn gắn nhầm lệnh.
F19 về dùng lại ID là ca riêng. Claude đã START CL1584–1603.

Primus probe vào ngay cả hai lượt. Giữ log, fixture, trace và JUnit.
Hai thư mục tmp trống. Không xóa dữ liệu. Dung lượng khả dụng toàn máy
giảm 27.607.040 byte giữa hai lần đo có tiến trình khác chạy cùng.

<a id="cl1604-cl2603"></a>
### CL1604–2603 · Kiểm định liên tục qua đêm

Bobby giao thêm 1.000 ID. [Quy trình chung](QUANTBT_CLAUDE_EXECUTION_HANDOFF_VI.md)
và [phiếu liền trước](QUANTBT_CLAUDE_EXECUTION_CL1444_CL1603_VI.md).
Chốt tiến độ vào 10h sáng gần nhất 24/12/2026 giờ Việt Nam (03:00 UTC),
tiếp tục tới khi hoàn thành phần đã giao. Không cam kết chạy khi quota bị ngắt.

- [CL1604–1803](QUANTBT_CLAUDE_EXECUTION_CL1604_CL1803_VI.md) · Khớp intrabar và liên kết báo cáo V6
- [CL1804–2003](QUANTBT_CLAUDE_EXECUTION_CL1804_CL2003_VI.md) · Cạnh tranh thanh khoản, quyền thoát và phí
- [CL2004–2203](QUANTBT_CLAUDE_EXECUTION_CL2004_CL2203_VI.md) · Danh mục, sizing và win rate
- [CL2204–2403](QUANTBT_CLAUDE_EXECUTION_CL2204_CL2403_VI.md) · Profile giao dịch, clock và reconnect
- [CL2404–2603](QUANTBT_CLAUDE_EXECUTION_CL2404_CL2603_VI.md) · Kiểm chéo, biến đổi dữ liệu và dựng lại ledger

Claude giữ b0da76d4 / 078bb6e2, tám nhóm soạn đề, một người đọc chéo.
Mỗi nhóm nhận 25 ID mỗi phiếu, xong dải nào nối dải kế của nhóm đó.
Ghi nhận ID đang giữ dưới flock. Ưu tiên đối chứng F20 giữa V2 và V6,
F19 trùng ID, F10 rebate và các giao điểm matching, risk, reporting.
Chỉ dùng probe và quick theo hợp đồng trước. Một worker mỗi lượt.
Giữ task đã xếp nếu phiên bị gián đoạn. Không chạy lại lượt đã có đủ
manifest, JUnit, hash, trace và kết luận. Sau bốn ID và cuối dải phải có
đọc chéo. Mỗi phiếu có FINAL chọn một kết luận cho từng ID, kèm debt và
kết quả sửa fixture riêng. Codex kiểm từng biên nhận, kiểm lại phản ví dụ
trên ứng viên và giữ quyền tích hợp. Số ID giao chưa phải số ID đạt.

Nền 09f5e01, Q121 95d4679, RI 3000958, OMA 26aaa56 và NEXT-07 d05872d.
Đã đối chiếu thay đổi từ nền chung. Phần giao chỉ ở hợp đồng đã công bố,
không sửa symbol, runtime, pin hoặc nhánh song song. Kiểm cục bộ ma trận,
liên kết và launcher dưới 16 MiB tăng thêm. Claude giữ tổng tăng tối đa
1 GiB cho năm phiếu, Codex giữ ngân sách 12 GiB quay vòng. Chừa 5 GiB
và 100.000 inode. Kiểm trước mỗi lượt, giữ nguyên artifact, log, receipt,
không xóa khi chưa xác nhận scratch tái tạo được. Không CI hoặc phát hành.

Kiểm phiếu trước khi giao đạt 1.000 ID liên tiếp, 40 dải, 44 liên kết,
không trùng nguyên văn tình huống với các ma trận cũ đã đọc. Launcher
bốn chữ số khớp hash đã ghim. Không tạo scratch kiểm phiếu hoặc xóa tệp.
Toàn máy còn 511.998.820.352 byte và 80.669.002 inode sau kiểm, giảm
16.601.088 byte khả dụng từ lúc nhận việc, có tiến trình khác chạy cùng.

### Tiếp nhận khi giao CL1604–2603 · Đính chính sau đọc chéo 18

[97 biên nhận cũ và sáu ID cần kiểm bù](ag_cases/verification-cl1604-intake-crossread18.json)
từ 7da7daf tới 79d1577 có 59 READY, 18 PARTIAL và 20 FINDING theo lần
chạy gốc. Trong đó F10 có 11 ID và F20 có 9 ID. Đây là nhiều ca cùng họ.
Rút READY của CL1332-02 và CL1335-01 trong 97 lượt trên. CL1276-06,
CL1285-02, CL1303-01 và CL1375-02 ở các lượt khác cũng phải kiểm bù.
Claude giữ sáu ID đến khi đủ bằng chứng. Giữ ca gốc và đối chiếu lại
sau đính chính. Chưa suy ra khả năng dùng rebate từ ca thiếu FX.

Claude ACK đủ năm phiếu lúc 17:12:37 UTC ngày 23/12/2026. SHA256 của
CL1604_CL2603.sha256 là c5d2a26eee870d2943aedbe26a3cd816f76e5c1ab7b9f7cbdc8401e6b04a416c.
Mỗi nhóm đã nhận thứ tự dải qua cả năm phiếu, ghi START khi chốt dải cũ.

<a id="cl2604-cl3603"></a>
### CL2604–3603 · Năm phiếu dự phòng cho tám nhóm

Bobby yêu cầu giao tiếp qua sáng. [Hàng trước](implement.md#cl1604-cl2603)
và [quy trình](QUANTBT_CLAUDE_EXECUTION_HANDOFF_VI.md). Nối 1.000 ID sau
dải tương ứng của từng nhóm, không tăng số worker hay mở thêm lane.

- [CL2604–2803](QUANTBT_CLAUDE_EXECUTION_CL2604_CL2803_VI.md) · Quyền khớp sau amend và liên kết chéo
- [CL2804–3003](QUANTBT_CLAUDE_EXECUTION_CL2804_CL3003_VI.md) · Clock, thanh khoản và phân bổ tiền
- [CL3004–3203](QUANTBT_CLAUDE_EXECUTION_CL3004_CL3203_VI.md) · Nguồn dữ liệu và sức mua sau partial
- [CL3204–3403](QUANTBT_CLAUDE_EXECUTION_CL3204_CL3403_VI.md) · Đơn vị, giới hạn số và checkpoint
- [CL3404–3603](QUANTBT_CLAUDE_EXECUTION_CL3404_CL3603_VI.md) · Phản ví dụ phân biệt và kiểm bù

Mỗi phiếu có tám dải, mỗi dải 25 ca. Claude giữ b0da76d4 / 078bb6e2,
một người đọc chéo sau bốn ID và khi hết dải. Ghi ACK theo hash,
START khi nhận dải và FINAL theo ID. Báo tiến độ lúc 03:00 UTC ngày
24/12/2026. Nếu phiên bị gián đoạn, so khóa, manifest và hai vai trước
khi tiếp tục. Ưu tiên ca kiểm bù. CL1634-01, CL1636-01, CL1638-01 đã
rút READY vì chưa tách được trigger khỏi fill. Dùng trạng thái quan sát
trực tiếp hoặc đối chứng phân biệt được hai thời điểm. Kiểm thêm F19
và F20 khi tổng đúng nhưng bản ghi có thể gắn sai chủ. Chỉ kết luận
theo route và oracle đã đo. Codex giữ trách nhiệm kiểm chứng độc lập.

Nền 9cedc6e, Q121 95d4679, RI 3000958, OMA 26aaa56 và NEXT-07 d05872d.
Đã so phần giao từ nền chung, chỉ giao kiểm các hợp đồng sẵn có. Không
đổi symbol, mã nguồn, pin, hạ tầng hoặc nhánh song song. Claude giữ
tổng trần tăng 1 GiB gồm hàng đang chạy. Codex giữ 12 GiB quay vòng,
riêng kiểm phiếu dưới 16 MiB, chừa 5 GiB và 100.000 inode. Giữ logs,
receipt và môi trường. Chỉ thu hồi scratch đã duyệt sau từng lượt.
Không CI hoặc phát hành.

Kiểm trước giao đủ 1.000 ID liên tiếp, 40 dải, 44 liên kết đúng đích,
không có ID trùng hoặc dòng tình huống trùng nguyên văn với ma trận cũ.
Launcher giữ đúng hash. Không có scratch cần xóa. Hệ thống còn
511.828.299.776 byte và 80.654.700 inode, toàn máy giảm 8.122.368
byte khả dụng từ đầu lượt trong khi các tiến trình khác cùng chạy.

### CL2604–3603 · Xác nhận bàn giao và kiểm hai phiếu trước

Claude xác nhận đủ năm phiếu lúc 18:34:03 UTC ngày 23/12/2026. SHA256
của CL2604_CL3603.sha256 là 521a75c6cfdfc49610971b2ce8c33626e720d3969f4114e5ecddf7e0490bb157.
Tại ACK chưa chạy ID dự phòng. Nhóm nào chốt dải trước nối việc ngay.

- [CL1156–1283](ag_cases/verification-cl1156-cl1283-final.json) đối chiếu
  128/128 ID với 3.770 lượt mỗi vai, 116 đỏ.
- [CL1284–1443](ag_cases/verification-cl1284-cl1443-final.json) đối chiếu
  159/160 ID với 4.417 lượt mỗi vai, 161 đỏ. Giữ riêng CL1375-04.
  Hai vai có 82 JUnit nhưng chỉ 80 dòng workload. Hai guard hedge dùng
  tên test làm hash và ghi side dạng số khác ID trong JUnit. Claude nhận
  yêu cầu bổ sung định danh và digest đúng, giữ bản cũ để đối chiếu.

Đã kiểm hash, JUnit, trace, nguồn import, bản cài và cleanup theo từng
attempt được chọn. Số lượt gồm cả quan sát, lỗi fixture và ca đối chứng.
Không dùng số ca đỏ làm số lỗi độc lập. Chưa duyệt runtime, CI hay release.
Hai tệp tổng hợp giữ trong vùng biên nhận. Không xóa tệp hay dừng job.

<a id="claude-c01-c05"></a>
### Claude sở hữu C01–C05 từ READY ngày 24/12/2026

[Quyết định bàn giao, oracle, ngân sách và exit](QUANTBT_CLAUDE_CONVERGENCE_C01_C05_VI.md).
Bobby chuyển toàn bộ sửa source, build, nghiệm thu và commit local cho
Claude tại W. C01 đến CL2603 đồng thời C02 F10/F19/F20. Giữ dự phòng
CL2604–3603. C03 gồm cả F21/F22. C04 kiểm hai vai trên cùng ứng viên.
C05 chốt publication và trình duyệt CI riêng. Không chờ Goal Codex.
Nền 5f807be, runtime 32a98bc. Q121 95d4679, RI 3000958, OMA 26aaa56,
NEXT-07 d05872d không đổi. Lượt chuyển quyền chỉ cập nhật tài liệu.
Kiểm link và pin dưới 16 MiB, không tạo scratch, giữ mọi job và receipt.

<a id="claude-c04-integration"></a>
### C02–C04 · Lỗi đã sửa, cách kiểm và giả định cần tránh

[Bảng chạy lại cho người dùng](../docs/upgrades/q121-16/EXECUTION_REVIEW_FIXES.md)
liệt kê lượt nào cần chạy lại và giới hạn còn lại. Mục này dành cho người
viết kiểm định tiếp theo.

| Mã | Lỗi | Phân biệt bằng |
|---|---|---|
| F10 | rebate maker chưa post được dùng làm sức mua | ngưỡng có và không rebate, thiếu đúng một đơn vị tiền |
| F19 | ID đã tiêu ở phần nhập được dùng lại | ba chủ phiên, cả ID mới hợp lệ |
| F20 | liên kết đọc theo nguồn thay vì operation | operation 32, nguồn 33 |
| F21 | `alloc_per_trade` trên 1 ở tuyến Rust | 0,5, 2 và 50 trên cả Rust và Numba |
| F22 | gói cùng giờ xếp theo thứ tự tuple | hoán vị `plans` |
| F1, F2, F4 | thiếu hụt ký quỹ quyết định bởi làm tròn | đúng một đơn vị tiền ở hai phía |
| F3 | lệnh thêm làm lệnh đóng đang chờ thiếu vốn | mọi cách tách fill của lệnh đóng |
| F5, F17 | lệnh thoát gửi lại lệnh chắc chắn bị từ chối | ngân sách 4, 8, 22, 23, 32, 256 |
| F6 | tài khoản lớn không đọc được giao dịch đã đóng | vốn quanh 8 triệu đơn vị |
| F7 | lệnh bảo vệ bán lot của chủ khác | đóng ngoài rồi mở lại, cắt mọi mốc |
| F8 | bảo vệ cùng STP tổng hợp luôn bị từ chối | từ chối trước sự kiện đầu |
| F11, F12, F23 | đường giả định, tự khớp, giá trước `starts_at` | thứ tự đến trong cùng nano giây |
| WR | lệnh hòa vốn V4/V5 bị đếm thắng hoặc thua | tiền chính xác bằng phân số |

Quy tắc rút ra khi viết ca mới:

- **Từ chối do luật hợp đồng.** So phiên bản luật mà actor biết với phiên
  bản đã xét lệnh. Không so giờ. Trong cùng một nano giây, giờ không phân
  biệt được trước và sau. Client có thể nhận biên nhận từ chối sau khi đã
  biết luật mới.
- **Định nghĩa mới chưa chắc là luật mới.** Bản lặp lại mọi trường không
  cho gửi lại. Bản đổi một trường khác vẫn tốn một lượt.
- **Lệnh đóng ngoài.** Lệnh thị trường khớp vào chính lệnh vào đang chờ
  của cùng tài khoản và bị STP chặn. Dùng lệnh giới hạn ở phía kia.
- **Tổng lời lỗ.** Khoản từng phần của V4/V5 đã bù phần mất của phép cộng
  dồn. Cộng chính xác lại các khoản đó sẽ đếm phần bù hai lần.
- **Ngưỡng một đơn vị.** Kiểm độ phân giải của double trước. Ở 1e8 với
  đơn vị 1e-8, hai số cạnh nhau có thể là một.
- **Chạy nhiều tệp chung process.** Vài test đặt gói `quantbt` giả ngay
  khi nạp. Mỗi tệp dùng một process, nếu không tệp sau báo lỗi giả.
- **Ca đỏ từ trước.** Chạy cùng tệp trên commit nền rồi so từng ID. Số
  lượng bằng nhau chưa đủ.
