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
