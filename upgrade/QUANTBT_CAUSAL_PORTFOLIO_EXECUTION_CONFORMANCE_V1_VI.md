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
| **G1 · Clock và causal prefix** | **LOCAL_SCOPED.** S01 chủ thể alpha, E04 V4, F01 ba owner, T01/T04 FillReplay và guard dữ liệu đã binding. `FillReplayV2` nhận Close tường minh cho market gắn nhãn Open, giữ thứ tự/identity, từ chối interval chồng lấn và lịch mâu thuẫn. Cần chứng cứ producer phía trước của tape tĩnh, tín hiệu HTF của alpha và chạy lại trên đường mới. |
| **G2 · Lifecycle** | **LOCAL_SCOPED.** E01–E04, dual touch, trailing, GTC/IOC/FOK, post-only, order ownership và cold resume trên roster public đã khai báo. Native TWAP đã có oracle với lượng thực và quyền khớp đã đưa vào fixture. E05/E06 cho timeout parent được xuất từ alpha còn cần ghép với clock và receipt thực của child. R02–R04 external lifecycle cần schema, ACK, sequence và evidence status trước khi cấp kết quả. |
| **G3 · Capital và ledger** | **LOCAL_SCOPED.** Shared alpha account trên set instrument rời đã có một ledger và receipt sizing/actual fills, shared reserve, phí và funding. Hai alpha trùng instrument được chặn ở route `alpha_portfolio`. V4/V5 `strategy_inventory_v1` có quyền theo owner dưới NETTING. N01/N02 cần allocation cho gross virtual exposure trên cùng net position, internal transfer policy và partial receipts. Exit phải giữ conservation, kiểm margin trước submit và qua checkpoint. |
| **G4 · Rerun alpha** | **OPEN.** Owner alpha chuyển BB sizing/timeout/impact vào intent/session; tách nguồn tín hiệu, execution và mark/funding theo clock. S01/E01/E04 làm oracle chặn trước lượt dữ liệu lớn. H01/H02 cần manifest point-in-time, config đã ghim, matched fee/funding/risk và WFO không đọc holdout. |
| **G5 · Venue** | **OPEN.** Owner TS và venue/data cung cấp receipt cùng instrument/profile và clocks cho A06, A09, A10, A13, A14, A16. So on-wire request, effect, per-order fill, liquidity/fee, funding, ledger và reconnect ở prefix chung cho Standalone và Tier-2; sau đó mới dùng làm bằng chứng parity. Đối chứng Nautilus giữ phạm vi giá/path và thanh khoản mô hình. |

Mỗi hàng OPEN giữ ID guide, route, owner và điều kiện đóng. Khi thay đổi
producer, source, artifact hoặc profile, thêm biên nhận mới cùng diff và
ca âm. Kết quả FAIL, BLOCKED và các claim theo điều kiện được giữ để
kiểm lại. Ghi riêng kết quả technical và kết quả parity theo profile.

## Chạy local và cleanup

Dùng một worker qua `primus-build`, 3 CPU và giới hạn RAM 6–8 GiB.
Ngân sách tăng tối đa 2 GiB với 5 GiB và 100.000 inode dự phòng. Build
core trực tiếp và từ sdist với cùng native đã ghim. Exit installed cần import
origin, exact wheel/ELF, roster, JUnit và hash sau cleanup. Lưu nguồn, gói
audit, exact artifacts, kết quả thành công và lỗi. Chỉ loại scratch tái tạo
được đã kiểm tra không còn process sử dụng. Danh sách file và số byte
thu hồi nằm ở biên nhận unified plan.
