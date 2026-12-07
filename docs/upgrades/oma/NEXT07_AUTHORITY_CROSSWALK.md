# OMA V1.2 và NEXT-07 · Đối chiếu 23 ID và ba exit nhóm

Rà ngày 2026-12-07 trên worktree NEXT-07 tại `e9a87f2`. Bằng chứng
release local được dựng từ `c579f718e43c49b97fa9bd4604847496a8c392c8`
và gắn cùng một ELF trên hai vai trò cài đặt. Bảng này nối các bằng
chứng đã có với đúng claim. Giữ nguyên 23 ID authority và các owner của
10 nhóm. Ba exit nhóm 7, 8 và 10 được tính riêng. [Sổ gốc](../convergence-owner-evidence-join.json) ·
[Ranh giới OMA](oma-12-report.md#authority-and-release-claim-boundaries) ·
[Exit release local](../../../upgrade/implement.md#next-07-local-release-qualification).

## Các ID và điều kiện còn lại

| Nhóm · ID | Phần chứng cứ xác minh được | Điều kiện để đóng claim theo owner |
| --- | --- | --- |
| 1 · `OMA:SRC-03` | Các đối chứng grid đã mô phỏng slot/prefill. Q121 có phép thử #71 rebase, receipt hedge và depth. | Alpha/data và OMA cần tên và hash strategy/config gốc, tape/calendar và quyền, opening account/holds, costs và trace Original. So lần khác đầu tiên từ intent đến equity. [Sổ OMA](oma-12-report.md#authority-and-release-claim-boundaries). |
| 2 · `OMA:INT-05` | OKX có oracle mô phỏng spot-in-use, nhóm completion và MR8 nguyên tệ. Binance công bố từ 2026-11-23 stream PM chuyển Open Loss theo asset `O` sang Open Loss theo account bằng USD `o`. | Venue/data, OMA và Q121 cần receipt actual/working cho cùng risk unit, nguồn nợ và MM/IM theo cutoff. Khi dùng stream Binance phải giữ đúng phiên bản, cadence và đơn vị. [OKX mô phỏng](../../../tests/risk_q12107/test_venue_account_successor.py) · [Binance changelog](https://developers.binance.com/en/docs/products/derivatives-trading-coin-futures/change-log). |
| 2 · `OMA:INT-09` | Có phép kiểm quyền và cách ly margin mô phỏng. Binance công bố đổi position mode trên một side tác động cả UM/CM, với điều kiện hết order và position ở cả hai. | Cần hồ sơ account-effective về margin add/remove, mode trước/sau, custody và eligibility. Ca bị từ chối cần giữ nguyên các ví và vị thế. [Binance migration](https://developers.binance.com/en/docs/products/derivatives-trading-coin-futures/Important-CM-UM-Integration-Notice). |
| 2 · `OMA:MAR-03` | Snapshot công khai và oracle native có điều kiện tier và boundary. OKX công bố cross-hedge khác isolated. | Cần cùng long/short có quyền, trước/sau rollout, giá trị IMR/MMR trả về theo account và một isolated control. Chốt riêng Binance hedge profile và tier. [Snapshot](venue_profile_specs/okx-binance-public-2026-12-01.json) · [OKX cross-hedge](https://www.okx.com/help/okx-to-adjust-initial-and-maintenance-margin-calculations-for-futures-in). |
| 2 · `OMA:PMR-02` | Mô hình có spot-in-use đã declared, cap, dấu của offset và kiểm tài sản cùng phía. | Cần cùng risk unit đủ cả hai dấu, fixed cap, phân bổ gốc của spot và oracle cho nhánh không offset. [Oracle mô phỏng](../../../tests/risk_q12107/test_venue_account_successor.py) · [OKX Risk Unit Merge](https://www.okx.com/help/portfolio-margin-mode-cross-margin-trading-risk-unit-merge). |
| 2 · `OMA:PMR-04` | Native đã assert oracle độc lập **MMR 230, IMR 320** trên fixture khai derivatives 200, borrowing 30/60. Công thức public tách MR8 khỏi nhân tử IMR của phần derivatives. | Cần component breakdown MR1–MR9 cùng account/profile, cutoff, risk unit, giá và hiệu lực. Position Builder là oracle cho danh mục và cấu hình đã gửi. [Oracle mô phỏng](../../../tests/risk_q12107/test_oma_portfolio_risk.py) · [Position Builder](https://www.okx.com/docs-v5/en/#trading-account-rest-api-position-builder-new). |
| 2 · `OMA:PMR-05` | Completion trong mô hình kiểm tập lệnh hữu hạn và receipt actual/working. Từ 2026-11-23, payload PM Binance tổng hợp account USD. | Cần membership và đầu vào cho riêng positions-only, positive-delta và negative-delta cùng phiên bản sau restore. Một số tổng Open Loss không tự xác định phân bổ từng asset. [Guide HP11](../../../upgrade/QUANTBT_HEDGE_POOL_BAR1M_PORTFOLIO_MARGIN_GUIDE_VI.md#hp11--pending-risk-coin-m-resting-orders-và-dữ-liệu-venue) · [Binance changelog](https://developers.binance.com/en/docs/products/derivatives-trading-coin-futures/change-log). |
| 2 · `OMA:POL-02` | OKX ghi rollout cross-hedge từ 2026-09-22, thời hạn dự kiến đổi từ 2026-10-12 sang 2026-10-16. Có check synthetic giữ future prefix. | Đối chiếu IMR/MMR trước và sau mốc hiệu lực của account, giữ state/PnL và isolated control. Mốc bài công bố chỉ làm cutoff của chứng cứ. [OKX rollout](https://www.okx.com/help/okx-to-adjust-initial-and-maintenance-margin-calculations-for-futures-in). |
| 2 · `OMA:POL-03` | Đã xác minh public vintage one-way 2024 và cross-hedge 2026. OKX ghi có account nhận ở các thời điểm khác nhau. | Ghim account-effective history, nguồn và đồng hồ biết thông tin. Kết quả dùng policy hiện tại trên dữ liệu cũ giữ provenance counterfactual. [OKX 2024](https://www.okx.com/en-gb/help/okx-to-change-initial-margin-requirement-imr-for-futures-under-one-way-mode) · [OKX 2026](https://www.okx.com/help/okx-to-adjust-initial-and-maintenance-margin-calculations-for-futures-in). |
| 2 · `OMA:POL-05` | Nguồn dev Binance công bố rollout UM/CM 2026-06-24 đến 2026-06-30 và điều kiện hai phía phải trống order/position khi đổi mode. URL announcement cũ đã chuyển về trang chỉ mục. | Cần configuration/position/order và receipt trước/sau của account đã cấp quyền. Dùng documented refusal làm đối chứng cho vị thế còn mở. [Binance migration](https://developers.binance.com/en/docs/products/derivatives-trading-coin-futures/Important-CM-UM-Integration-Notice). |
| 2 · `OMA:POL-08` | Public FAQ 2026-11-09 mô tả UI Conditional và Basic Stop khác nhau. Native COIN-M algo transport được ghi hiệu lực 2026-11-27. PM COIN-M `/papi/v1/cm/algo/*` thay `/conditional/*` được công bố cho **2026-12-16**, sau cutoff rà. | Ghim region, service UI hay API, product/account và effective date. Cần native registration/hold/trigger receipt của đúng tuple. [Binance UI](https://www.binance.com/en/support/faq/detail/998e63d2587d4e2fb894b1615de3b288) · [Binance API changelog](https://developers.binance.com/en/docs/products/derivatives-trading-coin-futures/change-log). |
| 2 · `OMA:RES-06` | Snapshot public và native có bound quota, reserve, draw, recall và số dư theo từng currency. | Cần quota/tier/interest/fee thực của account, đối chứng auto/non-auto và passive liability, kèm ledger của đồng phí. [Snapshot](venue_profile_specs/okx-binance-public-2026-12-01.json) · [Native credit](../../../docs/endpoint.md#working-and-depth-book-credit). |
| 2 · `OMA:TRG-02` | OKX phân biệt standalone trigger, stop one-way, hedge-close và hedge-open. Tài liệu ghi hedge-open stop giữ margin. | Cần registration, holds, activation và child/receipt của từng route trên cùng dated profile. [OKX Strategy order types](https://www.okx.com/en-us/help/xi-strategy-order-types). |
| 2 · `OMA:TRG-03` | Public FAQ ghi Conditional và Basic Stop khác ở giai đoạn kiểm margin. COIN-M API riêng có `ALGO_UPDATE` và trigger reject. | Cần cùng ticket underfunded, native service/channel, đăng ký, biến động holds và activation/reject. Áp dụng đúng mốc POL-08. [Binance UI](https://www.binance.com/en/support/faq/detail/998e63d2587d4e2fb894b1615de3b288) · [Binance API changelog](https://developers.binance.com/en/docs/products/derivatives-trading-coin-futures/change-log). |
| 3 · `OMA:ALG-05` | Mô hình slot/cap, checkpoint, late fill và overshoot có đối chứng cục bộ. | Venue producer, Q121 và OMA cần đặt concurrent activations dưới cap được công bố, xác minh pre-send slot, inventory sau late fill và receipt terminal. [Đối chứng OMA](oma-12-report.md#authority-and-release-claim-boundaries). |
| 3 · `OMA:INT-03` | Scoped circuit và rate-limit đã có oracle mô phỏng. | Cùng authorized channel phải giữ group admission/rule vintage, hard slot, rate-limit, cancel effective và late fill. Đối chiếu tổng được gửi, đã khớp và overshoot. [Đối chứng OMA](oma-12-report.md#authority-and-release-claim-boundaries). |
| 4 · `OMA:PAK-06` | Oracle spread 6:3 mô phỏng kiểm đúng tỷ lệ, phần dư và sequence settlement. Venue công bố RFQ state và quyền counterparty. | Q121, venue và OMA cần firm quote/validity, matched legs, signed fee/cash và bằng chứng finality cùng ticket. [Oracle sẵn có](convergence-policy-rfq-settlement-current-scope.json) · [OKX RFQ](https://www.okx.com/docs-v5/en/#liquid-marketplace-block-trading-rest-api-get-rfqs). |
| 4 · `OMA:PAK-08` | Mô hình RFQ phân biệt expired, wrong-size và book/print. OKX giới hạn người đọc RFQ vào các counterparty. | Cần account/size/expiry authority, firm quote và actual matched/finality chain. Dùng public print cho market context. [Scope mô phỏng](convergence-policy-rfq-settlement-current-scope.json) · [OKX RFQ](https://www.okx.com/docs-v5/en/#liquid-marketplace-block-trading-rest-api-get-rfqs). |
| 5 · `OMA:ECOA-07` | Modeled shared capital và riêng vốn có readback ở phạm vi đã khai. | RI, alpha/data, Q121 và APF cần packet SRC-03 cùng capital, fees, cutoff/horizon, quyền replay và membership đủ cả accepted, denied và expired. [Sổ OMA](oma-12-report.md#authority-and-release-claim-boundaries) · [Sổ RI](../ri/CONVERGENCE_SIGNOFF_GATES.md). |
| 6 · `OMA:LIQ-06` | Mô phỏng native giữ dư nợ/shortfall và forced repayment trên scope khai báo. Đã tính lại ví dụ Binance công bố, USDC và ETH đóng góp lần lượt 9.899,01 USD và 18.500 USD, còn 12.429,38125 token XYZ. | Q121, venue/data và OMA cần đăng ký product/profile, custody và chuỗi actual conversion, FX, bills/revisions và dư nợ. Binance có nhánh Risk-Based Liquidation Adjustment tra qua capital flow, tách khỏi margin force-order readback. [Scope native](convergence-policy-rfq-settlement-current-scope.json) · [Binance ví dụ](https://www.binance.com/en-NG/support/faq/detail/662268636eb44b71af55c6c6a597d481) · [Binance API Trade](https://developers.binance.com/en/docs/catalog/advanced-trading-derivatives-trading-portfolio-margin/api/rest-api/trade). |
| 6 · `OMA:LIQ-07` | Mô hình tìm DDH/basis trong tập quote được cấp, account stress/recovery và Binance fund/ADL trong roster hữu hạn. | Cần venue decision cùng risk-unit eligibility và alternatives, hoặc fund debit + roster/priorities cùng cutoff, rồi ghép fills, fees và actual resulting margin. [Hợp đồng mô phỏng](../../../docs/endpoint.md#credit-at-execution-and-closeout-selection) · [OKX Risk Unit Merge](https://www.okx.com/help/portfolio-margin-mode-cross-margin-trading-risk-unit-merge) · [Binance ADL](https://www.binance.com/en-AU/support/faq/detail/360033525471). |
| 9 · `OMA:SRC-07` | **Xác minh identity trong scope.** PyPI 1.230.0 cung cấp SHA `8f4ff2e8…`, source commit `8160730c…`, metadata LGPL-3.0-or-later và provenance của wheel CPython 3.12 x86-64. Bảy wheel lưu trữ đúng digest, có license member và `engine.pyx` đúng hash trong wheel. | Comparator custodian, Q121 và reviewer giữ scope comparator đã báo. Việc dùng hoặc phát hành ngoài scope này cần review tương ứng. [A194](convergence-a194-nautilus-ioc-differential.json) · [PyPI 1.230.0](https://pypi.org/project/nautilus-trader/1.230.0/#files). |
| 9 · `OMA:VAL-02` | **Local PASS_SCOPED trên ứng viên.** Cả hai core wheel chạy lại fixture linear MARKET IOC với Nautilus 1.230.0 đã ghim. Hai fill, phí 0,018 USDT mỗi fill và NAV 999,964 USDT khớp. Native tái lập đủ 10 dòng cash audit A194E, có cash delta khớp mốc kinh tế của Nautilus. Control một phía giữ sai khác ở lifecycle. | Reviewer ký theo scope synthetic IOC. Claim venue và phạm vi khớp lệnh rộng tiếp tục theo hồ sơ tương ứng. [A194](convergence-a194-nautilus-ioc-differential.json) · [Cash A194E](convergence-a194e-native-cash.json) · [Xác minh hai role](../../../upgrade/implement.md#next-07-debt-goal-exact-follow-up). |

## Exit cấp nhóm

| Nhóm | Evidence và điều kiện chốt |
| --- | --- |
| 7 · Full BAR1M | **Local PASS_SCOPED.** Cặp release đạt roster 829 ID trên mỗi role, gồm hedge vật lý nhiều market, quote-backed IOC market phụ, retirement GTC và sửa funding theo episode. Hai feedback có thêm đối chứng IOC từ quote trên market thứ ba, với ví riêng và cold restore. Runtime `cabb6ae` kiểm lại delta 246 ID mỗi role, gồm fixing đến muộn và checkpoint. Q121, OMA, RI và data tiếp tục điều kiện theo profile ngoài oracle. [Release local](../../../upgrade/implement.md#next-07-debt-goal-local-exit) · [Fixing đến muộn và delta](../../../upgrade/implement.md#next-07-bar1m-fixing-receipt) · [Ca IOC market thứ ba](../../../tests/q12116/test_bar1m_pooled_trading.py). |
| 8 · WFO đại diện | **Local PASS_SCOPED.** A188B ghim Mode 1/4/5 trên fixture 180 bar. Có Mode 4/5 live/cold, RC05 V2 process, hai APF cache owner RC11 và 56 lượt matched R05 Mode 1 4.096 D1. R05 giữ `INCONCLUSIVE` theo ngưỡng p50 đã đăng ký. Endpoint/WFO, RI và OMA cần corpus có quyền, modes/schedules, retention, seed, metrics, work và resource cho phạm vi công bố. [WFO custody và RC11](../q121-16/NEXT07_WFO_METRIC_CUSTODY_AND_MODE5_LIFETIME.md#rc11--active-apf-cache-and-exact-candidate-readback) · [R05](../q121-16/CONVERGENCE_R05_PROSPECTIVE_COMPARATOR.md). |
| 10 · Cross-owner | **Local PASS_SCOPED.** Q121 guard đã được nhận. RI/APF đặt modeled cash/cutoff/membership controls và archive/Quick CLI lên hai role mới. Signed authority cho claim nguồn thực cùng review/CI theo SHA/tree còn mở. [RI](../ri/CONVERGENCE_SIGNOFF_GATES.md#next-07--nghiệm-thu-ri-trên-ứng-viên-74713d6). |

## Ranh giới đối chiếu venue

- **OKX DDH và basis.** Đọc lại primary docs. Bản EN mô tả DDH1
  theo MR9 và DDH2 theo MR1, bản ZH cho MR1 hoặc MR6 trong điều kiện có
  options. Order-history có category `ddh` và Position Builder tính
  margin của trạng thái đã cung cấp. Claim decision cần ghép cùng
  `ordId`, pre-state, phase, các công cụ đủ điều kiện, depth/phí
  trước decision, actual fills và post-state. [Risk Unit Merge EN](https://www.okx.com/help/portfolio-margin-mode-cross-margin-trading-risk-unit-merge) ·
  [Risk Unit Merge ZH](https://www.okx.com/zh-hans/help/portfolio-margin-mode-cross-margin-trading-risk-unit-merge) ·
  [OKX order history](https://www.okx.com/docs-v5/en/#order-book-trading-trade-get-order-history-last-3-months).

- **Binance ADL.** Tài liệu công bố sequence IOC, fund, ADL, cùng
  vị trí xếp hạng sau của Delta Neutral trong cùng nhóm lợi/lỗ. COIN-M
  public trades loại insurance/ADL và PM `adlQuantile` là signed
  account data theo contract/side. Cần roster cùng cutoff, eligibility,
  fund capacity và debit, ranking, forced fill và ledger để kiểm
  allocation toàn sàn. [COIN-M market data](https://developers.binance.com/docs/derivatives/coin-margined-futures/market-data/rest-api/Get-Funding-Info) ·
  [PM signed API](https://developers.binance.com/en/docs/catalog/advanced-trading-derivatives-trading-portfolio-margin/api/rest-api/trade) ·
  [Delta Neutral](https://www.binance.com/en-AU/support/faq/detail/4ac2d99429f845e5961acff03556c034).

- **OKX IV.** Tính lại trực tiếp từ raw HP14 đã ghim SHA
  `128599bb2051922f945e79fcbc96452d1ef5459690b8cbb4e8715ee88fcce5d5`.
  Có 132 mark, 8.212 option-summary và năm option-trade. Không có
  mark và summary cùng `instId, ts`. Không option-trade nào chứa đủ
  mark, mark IV, forward và Greeks. 108 ca sensitivity causal có
  107 đạt ngưỡng nghiên cứu trên receipt sẵn có, với BS delta lệch lớn
  nhất 0,0011773. Chênh ít nhất 16.606,54 giây giữa đồng hồ nhận của
  host và clock nguồn trong capture cần được giải thích trước claim
  độ trễ venue. Private fills có thể
  mang `fillMarkVol`, `fillFwdPx` và `fillMarkPx`, còn strict surface
  vẫn cần Greeks cùng generation, convention, units và receive clock.
  [Guide HP14](../../../upgrade/QUANTBT_HEDGE_POOL_BAR1M_PORTFOLIO_MARGIN_GUIDE_VI.md#hp14--điều-kiện-đối-chiếu-venue) ·
  [Public option summary](https://www.okx.com/docs-v5/en/#public-data-websocket-option-summary-channel) ·
  [Fill fields](https://www.okx.com/docs-v5/en/#order-book-trading-trade-get-transaction-details-last-3-days).

  Kiểm thêm bốn contract trong các push `option-trades` còn lại sau
  khi bỏ push đầu có thể đến từ cache. Mỗi push cho `px`, `fillVol`,
  `fwdPx` và `markPx` của lúc trade. Phép tính độc lập ACT/365 và
  Black-76 quy về BTC bằng forward với discount 1 tái lập `px` trong
  một tick ở 4/4 ca, sai số lớn nhất 0,1861 tick. Cả bốn ca đều
  thiếu row `opt-summary` cùng `instId, ts` và chính push cũng
  thiếu `markVol` cùng Greeks. Phép kiểm áp dụng cho `fillVol`
  của trade. Receipt trong `.maturin/next-07/hp14-trade-clock-rebind-001/`
  có SHA-256 `b1aed927047ff3e17deca7e6b76a892d83b7d1aef975c16b3228ca751ad7bb67`.
  [OKX option trades](https://www.okx.com/docs-v5/en/#public-data-websocket-option-trades-channel).

- **Paper và live.** Handoff mô tả packet OKX Demo đã ẩn danh.
  Trong phạm vi hồ sơ NEXT-07, OMA và hội tụ đã rà, chưa thấy runtime
  export venue đã đủ opening/reconnect, rights, order/fill clocks,
  signed fee, cash, FX và applicable funding/bills. Tài liệu public
  nêu rõ môi trường Demo và header riêng. Chốt từng môi trường và
  account/product theo provenance của export. [Handoff TS](OKX_DEMO_TS_CAPTURE_HANDOFF_VI.md) ·
  [OKX Demo](https://www.okx.com/docs-v5/en/#overview-demo-trading-services).

Đã đối chiếu snapshot policy ngày 2026-12-01 và hash source registry,
43 tệp evidence và bảy wheel Nautilus, raw HP14 IV, cùng cả hai cặp
JUnit/origin release local theo digest trong biên nhận. Các phép tính và
đọc public docs là bằng chứng mới của lượt rà. Receipt cũ có scope và
artifact riêng. [Snapshot](venue_profile_specs/okx-binance-public-2026-12-01.json) ·
[Biên nhận đối chứng](convergence-a194-nautilus-ioc-differential.json).

## OKX Demo V0.4.3 · Đối soát fill trên wheel local

Đã chạy đủ 12 ca public `FillReplay(rust_v2)` trên mỗi core wheel
direct và dựng từ sdist, cùng ELF release của `c579f71`.
Nguồn là 30 fill quan sát được ghi lại trong báo cáo Demo, gồm hai
cohort. Sáu biến thể đã đăng ký giữ nguyên giá, lượng và phí.
Các ca dùng lần lượt DataFrame và typed tape, với mark và clock tổng hợp
cùng vốn mô phỏng 1.000. Hai role cùng cho **12/12 đạt** và 324 hàng
đối soát mỗi role. Guide V0.4.3 nằm ở `prior/QUANTBT_V0_4_3_RUNTIME_BRIDGE.md`
trong bundle MAC V0.5 và có SHA-256
`50863b9c3447b99087c8535fb75ab7cb29fce84667cfe35cbbaf30b02015b981`.
Receipt đã ẩn danh ở `.maturin/next-07/oma-demo-fill-v043/qualifying-receipt.json`,
SHA-256 `82c42947da532b4787022d2385370bf044ddfde509bc22fe36ef044d171fe299`.
[Phạm vi MAC và nguồn kế thừa](../../../upgrade/implement.md#mac-v05-p00)

| Cohort | Fill nguồn | Phí ghi nhận | Cash và NAV cuối trên mô hình |
| --- | ---: | ---: | ---: |
| 45 giây | 20 | 0,065497963 | 999,926046037 |
| 15 giây | 10 | 0,032991691 | 999,979960309 |

Kiểm sequence, quyết định chấp nhận và identity exact qua native receipt,
dạng decimal khi tuần tự hóa JSON, vị thế, phí, cash trước/sau từng fill
và realized PnL trong trace. Sai số tuyệt đối lớn nhất
`1,14 × 10⁻¹³` dưới ngưỡng `10⁻⁸`. Tất cả ca kết thúc flat.
Fixture không chứa funding event. ID lệnh dùng ở một biến thể để kiểm
precision. Biên nhận lưu kết quả tổng hợp và hash, giữ các ID gốc
trong archive được bàn giao. Dưới `.maturin/next-07/oma-demo-fill-v043/`,
`direct-002.json` có SHA-256
`0845c73d05bfb948c32cd34245d56a2edb968878030265a60a8374fa02026260`
và `rebuilt-002.json` có SHA-256
`1dc7f68a7cb76f2d5662b71e79771e9c828db660a14e1096e6207702cc89004c`.

Cặp wheel official CPython 3.13 có đủ hai hash gốc đối chiếu.
Lượt baseline vẫn chờ interpreter 3.13 tại máy chạy. Phạm vi đạt là
accounting trên fill trích báo cáo. Xác nhận wallet vật lý, bill
settlement/funding, account-effective policy, matching, PM và
paper/live còn cần export được cấp quyền cùng các clock tương ứng.
Không phát sinh thao tác với venue hoặc quyền đọc account mới.
Giữ log preflight lỗi khởi chạy lượt 001 và biên nhận đạt của 002.
Cleanup xác minh lại bảy pin artifact và ghi nhận tăng
48.087.040 byte trống cùng 1.887 inode. Hồ sơ custody nằm trong
`qualifying-receipt.json` đã ghim ở trên.

### Xác minh lại trên ứng viên NEXT-07

Giữ nguyên fixture A194C/D/E, control A194B/A205 và hồ sơ OKX Demo đã
ghim. Hai core role dùng ELF release `f92fc005…`. Cả hai giữ nguyên
trace IOC hai phía và 10 dòng cash A194E theo từng byte. Cash delta
theo hai mốc kinh tế khớp oracle Nautilus. Control một phía giữ sai
khác lifecycle đã đăng ký. OKX Demo đạt 12/12 ca mỗi role và khớp
kết quả kế toán tiền nhiệm. Receipt `receipt.json` nằm trong
`.maturin/next-07/oma-evidence-rebind-001/`, SHA-256
`1ad11feec16575444c977c32a54a4e3df2758d806af0f588bdd253513f178f80`.
Lượt này dùng một worker offline, cao nhất 203.040 KiB RSS và
48.283.648 byte scratch. Cleanup kiểm lại artifact cùng evidence
hash và thu hồi 48.275.456 byte. [Ghim ứng viên](../../../upgrade/implement.md#next-07-debt-goal-exact-follow-up).
