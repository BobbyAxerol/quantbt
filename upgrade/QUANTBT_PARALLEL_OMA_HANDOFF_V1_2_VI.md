# Bàn giao song song QuantBT Q121, RI và OMA V1.2

Snapshot Git lúc 23:29–23:33 UTC ngày 30/11/2026. Các SHA bên dưới ghim trạng thái trước
lần cập nhật handoff. Trước khi sửa vùng dùng chung, đồng bộ nền hoặc
commit, mỗi session cập nhật checkpoint từ Git và tài liệu bàn giao của
cả ba worktree.

## 1. Worktree và điểm vào session

| Chương trình | Nhánh và worktree | Checkpoint trước commit bàn giao |
| --- | --- | --- |
| QuantBT 1.2.1 (Q121) | `feat/v1.2.1-economics-apf` · `/root/bobby/pool_alpha/quantbt` | Producer đã chốt **/121** `c9c170f70bef623b7d05b4a371a40adc7bcb6dbe`. Worktree có 34 mục tracked đang sửa và ba mục untracked. `/122` đang kiểm handoff lệnh còn mở, reserve và lịch lệnh; source và direct wheel mỗi vai trò đạt 149 ca. Wheel từ sdist và terminal custody còn chờ. |
| Regime Intelligence V1.2 (RI) | `feat/regime-intelligence-v1.2` · `/root/bobby/pool_alpha/quantbt/upgrade/local/ri-v1.2` | **`3ca46bbdefe70b233c8ee90b5fd218003bbcf3af`**. Worktree sạch trước handoff. Ứng viên installed `22fee830292475bbb6714efe1b95c0ff3b655981` ghép Q121 `/121` đạt 225 reader cases mỗi vai trò. Bản sửa Phase 4 mới có bằng chứng source. [Installed /121](../docs/upgrades/ri/ri-full-closure-p12-installed-namespace-identity-121.json) |
| OMA Institutional Exchange Simulation V1.2 | `feat/oma-institutional-simulation-v1.2` · `/root/bobby/pool_alpha/quantbt/upgrade/local/oma-v1.2` | **`29063e857c01bdb878091b2c3fac53111ef354fa`**. OMA-06 đã đóng phạm vi local; OMA-07 vừa commit synthetic STP group và atomic FOK. Trong lần rà, owner bắt đầu sửa 13 file về modeled market halt và rate limit. Goal OMA-06–08 dùng Q121 **/112** `320cc4a80213502a13287531f893ad76754d2fe2`, qua merge `6fd4dfe`. |

- **Session mới tiếp tục guide OMA:** bàn giao quyền ghi và dùng worktree
  OMA hiện có. Kiểm HEAD và nhận cả danh sách thay đổi chưa commit từ owner
  hiện tại. Nếu cần worktree mới để chuyển người phụ trách, dùng checkpoint
  OMA đã commit hoặc SHA OMA mới do maintainer chỉ định. Những hunk chưa
  commit chỉ đi cùng khi owner bàn giao rõ. Mỗi worktree có một người ghi.
- **Nền Q121 cho rà tác động hoặc nhánh có phạm vi mới độc lập:** đề xuất
  **/121** `c9c170f70bef623b7d05b4a371a40adc7bcb6dbe`. Kiểm commit, báo cáo,
  exit custody và exact core/native artifact trước khi chọn successor.
  OMA tiếp tục dùng `/112` cho các exit đang được duyệt.
- **Nếu cần nâng nền OMA:** rà `/113`–`/121` và các successor đã chốt về
  reserve, lifecycle/expiry, claim, FX, transport, receipt và checkpoint. Ghim cả
  `/112` làm đối chứng. Trình SHA, owner, regression và rollback trước khi
  đổi nền. Worktree detached `upgrade/local/q121-16-7-owner-followup`
  phục vụ Q121-16.7.

Merge base Git Q121–OMA là `320cc4a80213502a13287531f893ad76754d2fe2`.
RI với mỗi nhánh kia có merge base `353fa519fdd9aaa49270c758d783a00d9a39d949`.
Receipt RI ghép /120 xác định producer đã kiểm cùng RI. Merge base xác định
phạm vi diff giữa các nhánh.

## 2. RI — Mục tiêu, tiến độ và gate còn mở

Goal [`ri-full-closure-12x5`](implement.md#ri-full-closure-12x5) có 12 phase
và 60 bước được duyệt. RI-Q phân rã kinh tế theo regime và tạo Quick
dossier. RI-R đọc trial đóng băng và so sánh tập ứng viên chung. RI-F
đánh giá forward và đặt gate xác nhận độc lập. RI-P dùng APF để phân tích
đóng góp, rủi ro và giả thuyết phân bổ. RI sở hữu nối bằng chứng, quyền theo
cutoff, phép tính và kết luận phía đọc. Q121 sở hữu facts execution/account.
WFO sở hữu evaluator và lịch. [RI Guide V1.2 và các mốc giao hàng](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#v12-delivery)

| Phase goal | Lát cắt đã kiểm và mục guide | Việc còn lại |
| --- | --- | --- |
| [1](implement.md#ri-full-closure-p01) | RI-01/12. `8367c51` gắn thao tác guide và acceptance với source. `6ed386a` xác thực Q121 `/121` và sản phẩm bàn giao. [Tracks](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s11) | Gắn binding với ứng viên cuối và producer mới đã chốt. Cần originals A01/A04/A06, `INT-02`, `V11-01`. |
| [2](implement.md#ri-full-closure-p02) | RI-02/12. `12325b2` kiểm 541.959 mục custody qua `/121`. [§2](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s02) | Custodian cần xử lý 15.988 đường dẫn thiếu và ba đường dẫn đã đổi. |
| [3](implement.md#ri-full-closure-p03) | RI-02/03. Preflight, cutoff, tape bất biến, provider và forecast theo scope. [§3](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s03) | `TAG-08` giữ disabled. Kiểm lại clock, causality và retention trên ứng viên cuối. |
| [4](implement.md#ri-full-closure-p04) | RI-04. Attribution, conditional returns, episode và profile flow/FX đã ghim. `2dc48b6` thêm ba kiểm chứng về giới hạn số của unit NAV tại mốc funding, trong 144 ca source đạt. [§4](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s04) · [Phase report](../docs/upgrades/ri/ri-full-closure-p04-investment-boundary-domain-121.md) | Kiểm installed cho bản sửa mới. Quyền và bằng chứng cho profile native cash flow, funding và FX rộng hơn. |
| [5](implement.md#ri-full-closure-p05) | RI-05. Exposure, transition, cost, recovery và lát cắt native. `0247021` giữ fill đã nhận khi có cancel biết muộn. [§5](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s05) | Native account và observer gốc, join với actual fill, terminal population và stale extrema. |
| [6](implement.md#ri-full-closure-p06) | RI-06/07/08. Frozen common bank, geometry, Mode 4 development `ea926ab`, Mode 5 continuous readback `f0280c0` và cross-fit synthetic `3a587e1`. [§6–7](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s06) | Ánh xạ capture → request → trial → result, labels theo cutoff, policy thực tế rộng hơn, refit có nguồn và độ bất định nhiều khối. |
| [7](implement.md#ri-full-closure-p07) | RI-09/10. APF theo context và kế hoạch causal allocation có gate bằng chứng. `4e6bb28` giữ source row và bỏ phép trừ khi đơn vị không tương thích. [§8](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s08) | RI-10 `PLAN_ONLY`. Cần cặp slot/policy cùng vốn, kỳ hạn và chi phí, multi-timeframe `INT-09` và no-midboarding `ALC-05`. |
| [8](implement.md#ri-full-closure-p08) | RI-07/08/10. Ba development workload có đề xuất phạm vi. [§7–8](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s07) | Ghim archive, run ID, artifact, output cap và quyền cho từng replay hoặc optimizer cần chạy. |
| [9](implement.md#ri-full-closure-p09) | RI-03/06/08/12. Kiểm giới hạn input, frozen reducer, catalog và forecast. `3c6f3fa` đo tám cấu hình parsed-memory trên exact `/120`. `f6725fe` ghi receipt vào Step 58. [§10](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s10) | Portable continuation, matched workload Mode 1/4/5, reactive/native và giới hạn bộ nhớ cho input/output rộng hơn. |
| [10](implement.md#ri-full-closure-p10) | RI-11. Quick/Research dossier, Python/CLI và sáu handoff pilot theo scope. `533f47c` giữ publication trong thư mục đã cấp quyền. [§9](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s09) | Actual family/interaction outcomes và nghiệm thu usability độc lập. |
| [11](implement.md#ri-full-closure-p11) | RI-F. Protocol đóng băng, tập dượt local. `cd65e5c` giữ cùng thư mục ledger qua authorization và booking. **0 lần xem, 0 lần đọc outcome độc lập**. [§7](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s07) | Mười binding còn trống. Cần custodian, quyền, operator, reviewer độc lập và duyệt một lần xem. |
| [12](implement.md#ri-full-closure-p12) | RI-12. `751a068` kiểm 225 ca reader trên mỗi vai trò source, direct wheel và wheel từ sdist; `14a9cf3` kiểm 12 cặp core/native trên ứng viên trước đó, cùng producer `/121`. `3ca46bb` cập nhật Step 58. [§12](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s12) | Guard bare component expiry vẫn thuộc Q121, với 36 ca chấp nhận sai trên 12 cặp đã kiểm. RI còn ingress, originals, ứng viên tích hợp cuối, 29 signoff và các phê duyệt riêng cho CI, merge, phát hành. |

Goal đã có 12 checkpoint local. Register Step 58 có 216 yêu cầu, 207 receipts
và 1.558 đối chiếu literal.
210 yêu cầu có bằng chứng theo phạm vi; sáu hàng `NOT_ESTABLISHED` gồm
`TAG-08`, `ALC-05`, `INT-02`, `INT-09`, `V11-01`, `V11-16`. Năm yêu cầu
đã có lát cắt local vẫn chờ bằng chứng cho phạm vi đầy đủ (`ACC-03`,
`FWD-04`, `V11-27/28/30`). RI-F còn mười binding ngoài và 0 lần xem.
Thứ tự đóng là originals và custody do các owner cung cấp, workload còn
thiếu theo phê duyệt từng lần chạy, usability và RI-F, rồi ứng viên và bộ
artifact cuối. Các bước độc lập đủ điều kiện tiếp tục theo goal đã duyệt.
[Installed /121](../docs/upgrades/ri/ri-full-closure-p12-installed-namespace-identity-121.md) ·
[Register](../docs/upgrades/ri/ri-full-closure-p12-review-register-121-investment-boundary.json) ·
[Custody](../docs/upgrades/ri/ri-full-closure-p02-custody-recovery-inventory-121.json) ·
[Gate theo owner](implement.md#ri-full-closure-owner-decisions)

## 3. Q121 — Mục tiêu, tiến độ và gate còn mở

Guide Q121 V1.4 giữ 16 phase, 96 work packages và 310 acceptance records.
Mục tiêu là một financial execution spine từ typed intent, order/fill,
ledger và rủi ro tới kết quả canonical, gồm các public routes, Arb package
nhiều chân, APF và WFO đã khai báo. Phạm vi nghiệm thu gắn với support tuple,
profile và artifact cụ thể. [Guide §33](QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-33) ·
[Guide §43](QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-43)

| Phạm vi guide | Commit và tiến độ đã kiểm | Việc còn lại |
| --- | --- | --- |
| 01–07 · Rust/FFI, ledger, funding, product và margin | `9141dd8` kiểm target-WFO FFI, prefix và snapshot ownership. `ec558ea` dùng một giao dịch native cho nhiều correction roots. `66e1ba2` chốt explicit linear expiry, giải phóng hold và phát receipt riêng. | General account/import/restore và profile margin, FX, hedge rộng hơn. |
| 08–10 · Orderbook, liquidity và khớp lệnh | `90a58b5` tích hợp atomic depth fills. `110a7fc` sửa frontier và thứ tự fill. `45817ef` kiểm signed depth replenishment. `9ebc46e` kiểm freshness và quote FOK. `ea03f7a` tách clock match và receipt của IOC/FOK. `44d21cc` và `293c9db` chốt correction working spot đơn lẻ và batch recorded nhiều order. | Queue/latency và calibration theo venue, partial/async và các biến thể package, algo, depth, risk ngoài tuple. |
| 11–12 · Arb package, spread, RFQ và hedge | `ce4068a` harden Arb package. `6f67fa3` giữ FFI capacity holds, `14b4760` kiểm exact wheel/FFI, `7ff1fe9` nối outcome với actual native spot conversion. | Từng family/profile, shared liquidity, atomic admission, hedge/margin và native spread/RFQ theo evidence của owner. |
| 13–15 · APF, WFO, metrics và public routes | `7b45d1e` đưa native actual outcomes vào official metrics. `ac2bbc1` kiểm accounting và matching qua intrabar, conditional, portfolio và margin. `7b10c5e` giữ signed PnL/cost. `1bbbcbf` sửa opening cash ở inclusive cut. Phase 15 chấp nhận phạm vi đã ghi, giữ 27 so sánh cost inconclusive. | Whole public WFO work, metric authority, outcome/restore tổng quát và matched workload R05. |
| 16 · Installed artifacts, acceptance và handoff | 16.1–16.6 có disposition local theo scope. `/117` `377d983` kiểm claim correction và FX. `/118` `f0253b9` và `/119` `9b72c21` giữ claim, product receipts và restore qua detached V6. `/120` `5a850c0` bổ sung booked funding/transfer receipts và authority của hai participant, với 99 ca trên mỗi vai trò core và bảy checkpoint restore. | 16.7/P0–P3 và 16.8 còn mở. `/121` kiểm receipt lệnh terminal và tách bộ đếm activity giữa owner cũ và mới. Còn whole-WFO/matched performance, applicability, general outcome/restore, native margin/partial/async/FX/hedge, custody, tài liệu/migration và bộ delivery cuối. |

Đọc unified plan của worktree Q121 ở `#q121-phase-map`,
`#q121-16-7-execution-p0-p3` và `#q121-16-8`. Trong Q121, tra
`docs/upgrades/q121-16/CURRENT_ACCEPTANCE_STATUS.md`,
`SESSION_HANDOFF_2026_11_24.md` và `IMPORTED_TERMINAL_ORDER_RECEIPTS_REPORT.md`
từ SHA ghim. Phase 03 còn review cost/FFI, 09 còn calibration và 11–12
chỉ đóng theo tuple đã khai báo. Phase 16 có local handoff được nghiệm
thu theo scope, 16.7 và 16.8 vẫn mở cho acceptance chung. Khi đối chiếu
`/122`, đọc worktree diff cùng journal của owner để xác định ảnh hưởng đến
working state, reserves, cancel/modify/deadline, observation và callback.
`/121` đã chứng minh terminal report nhận trễ qua detached V6 và zero
inherited executions bị đếm thêm, với 138 ca mỗi vai trò. Chỉ tiếp nhận
successor khi owner chốt commit, exit custody và artifact của đúng tuple.
Có thể đọc bản plan Q121 đã ghim bằng
`git show c9c170f:upgrade/implement.md` từ Git chung.
[Xác thực producer /121](../docs/upgrades/ri/ri-full-closure-p01-handoff-imported-terminal-order-receipts-121.md)

## 4. OMA — Scope, guide và tiến độ

Guide được theo dõi trong worktree OMA tại
`upgrade/QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md`,
Document ID `QBT-OMA-UPGRADE-V1.2`. SHA-256
`931f1c121a75976f8ae444fa72df8c3f66e2a4b01ffb6e33674aa6a9d431b12e`.
Đọc §16 (12 track, W1–W7, 84 logical packages), §17 (acceptance) và mục
`#oma-institutional-exchange-simulation-v12` trong unified plan OMA.
Guide có 188 requirement records, gồm interaction COR và compatibility SDK.
OMA-01 chốt source binding và named offline runtime trên Q121 /111.
Receipt `docs/upgrades/oma/oma-02-05-foundation-closeout.json` chốt bốn
phase Foundation trên /112, với **1.417 ca đạt ở mỗi vai trò** source,
direct wheel và core wheel dựng từ sdist, dùng ELF /112.

| Track | Phạm vi chốt hoặc bước kế |
| --- | --- |
| OMA-01 | Scope freeze, public-route/source binding, logged prerequisites và owner cho các gate ngoài phạm vi. |
| OMA-02–05 | Venue policy và clock, resource và fixed-fact valuation, ordinary margin và admission, projected/reachable portfolio risk. Đã chốt theo scope synthetic; exact venue và account authority vẫn có gate riêng. |
| OMA-06 | `edd0b50` đóng scoped conditional lifecycle và feedback trên `/112`. Source và hai wheel mỗi vai trò đạt 869 ca duy nhất, gồm sealed/sequential callback và cold continuation. Exact OKX/Binance, venue resize và full minute path còn gate riêng. |
| OMA-07 | **Đang làm** theo goal `oma-06-08-conditional-execution`. `6bcba74` kiểm depth, FOK và post-only; `78844bc` kiểm L1 hữu hạn và thanh khoản minute có thời hạn; `29063e8` thêm synthetic STP theo group, native FOK rollback và cold restore. 393 ca source và ba ca predecessor đạt. Installed roles và kết luận venue-specific còn mở. |
| OMA-08 | Đã duyệt, chờ exit OMA-07 và dependency về lifecycle/package. Phạm vi actual-fill protection, bracket/grid và hard slots. Original Dynamic Grid D0 vẫn `BLOCKED_SOURCE/DATA`. |
| OMA-09–11 | `d8262ac` ghi gói **đề xuất**, chờ duyệt và closeout OMA-06–08. Phạm vi là shared portfolio/multi-leg, liquidation/terminal, SDK, telemetry và downstream WFO/RI/APF. |
| OMA-12 | Chờ gate và duyệt riêng. Kiểm chứng tích hợp ba nhánh, đánh giá độc lập, compatibility, performance, rollback và Nautilus differential theo common contract đủ điều kiện. |

Trong OMA worktree, đọc `upgrade/implement.md#oma-06-08-goal`, `#oma-07`,
`#oma-08` và `#oma-09-11-goal`. Đọc `docs/upgrades/oma/oma-06-closeout.json`
cho exact conditional tuple và `docs/upgrades/oma/oma-07-report.md` cùng
`oma-07-stp-transaction-source.json` cho scope matching đang làm.

Actual reject, missed fill, partial, liquidation, outstanding debt và
failure dùng chuỗi SDK → ExecutionPlan → scheduler/matcher → ledger/risk →
actual outcome của QuantBT. BAR1M opt-in. OKX là authority cho profile OKX;
Binance là profile riêng. NautilusTrader cung cấp tham chiếu kiến trúc,
lifecycle và differential trong common contract. Evidence synthetic, modeled,
observed và exact-account phải giữ nhãn và giới hạn tương ứng. Nếu guide lệch
source, ghi requirement, hành vi thực, symbol/route, owner và test, rồi đề
xuất reuse hoặc mở rộng hợp đồng đã kiểm. Maintainer chốt thay đổi economics,
default, SDK hoặc tiêu chí nghiệm thu.

## 5. Giao thức phối hợp ba nhánh

| Cặp ở snapshot trên | Kết quả dry-run ba chiều |
| --- | --- |
| Q121 `/121` ↔ RI `3ca46bb` | Unified plan và `src/quantbt/metrics/reporting/ledger.py` ghép sạch, kể cả worktree Q121 đang có `/122`. Bản RI guide chưa track ở root Q121 trùng SHA-256 với bản RI đã track. |
| Q121 `/121` + worktree `/122` ↔ OMA `29063e8` | Unified plan ghép sạch. Hai hunk nguồn giao nhau tại `rust/crates/quantbt-engine/src/orders/execution_v1/types.rs` và `src/quantbt/core/order_execution.py`. Hợp đồng liên quan gồm `OrderActionV1`, `OrderExecutionBundle`, checkpoint labels, nhập working state và synthetic STP. |
| RI `3ca46bb` ↔ OMA `29063e8` | Một hunk append trong unified plan và một hunk guide trong `.gitattributes`. Dry-run ghép Q121+RI rồi nối phần OMA giữ đủ anchors và cả hai guide attributes. Shared ledger ghép sạch về mặt Git. |

| Hợp đồng giao nhau | Chủ sở hữu và kiểm chứng khi tích hợp |
| --- | --- |
| `reduce_ledger`, ký hiệu signed PnL, outcome population, `capital_boundaries`, `reduce_unit_path`, carry-in, NAV, cashflow và FX | Q121 chốt reducer và account facts. RI có thêm `retain_campaign_economics`; RI giữ attribution, APF và dossier. OMA kiểm projection `fixed_fact_valuation` và oracle. Kiểm actual population, signed totals, inclusive clocks, flow/FX lineage và parity Python/Numba. |
| `NativeFinancialStreamSessionV2`, recorded correction, event `expiry_retire_orders_v1`, imported V6, native transport/FFI và restore | Q121 chốt capability và atomic journal. OMA kiểm applicability, predecessor refusal và restore trong scope. RI kiểm descriptor, lineage, clocks và readback. `/120` cần hàng chứng cứ cho hai participant, booked/received cash và outcome-close. `/121` cần phân biệt báo cáo kế thừa, fill mới, economic posting, client receive và callback. Giữ các guard product/opportunity expiry riêng theo clock; bare component expiry thuộc Q121. |
| Margin, resource, reserve, hedge, Arb package, slot và terminal | Q121 sở hữu canonical holds, actual fills, ledger và settlement. OMA sở hữu điều kiện thực thi và các oracle; đọc `financial_resource_snapshot` và `financial_portfolio_risk_snapshot`. RI đọc bằng chứng theo quyền/cutoff. Kiểm cùng vốn, kỳ hạn, chi phí và origin population, liquidity usable, obligations và risk trước/sau fill. |
| Venue profiles, BAR1M, public SDK, Mode 4/5, Reactive và publication | OMA sở hữu `VenuePolicyScopeV1`, resolver, minute-data roles và oracle. Q121 cùng endpoint/WFO owners sở hữu route, preparation, schema và scheduler. RI sở hữu consumer và evidence publication. Kiểm default, opt-in, effective/known clocks, missing data, typed refusal, retention và matched cost. |
| Imported working orders V1 × synthetic group STP | Q121 chốt `ImportWorkingOrdersV1`, `WorkingOrderHandoffV1`, reserve và schema/codec chung. OMA chốt `ConfigureSyntheticDepthStp`, `SyntheticDepthStpBundleV1` và oracle, với chính sách opt-in. Hai owner duyệt thứ tự enum/wire compatibility và private checkpoint labels trước khi resolve. |

Hai hunk nguồn cần kiểm chung cả các file ghép sạch, gồm dispatch, order request
guards, native feedback/transport, checkpoint labels và Python lowering.
Trên tuple được duyệt, Q121 kiểm inherited working/cancel/modify/deadline,
reserve IDs, original report clock, local fill count và predecessor refusal.
OMA kiểm mặc định, STP theo group, FOK rollback, maker release, post-only và
restore. RI đọc descriptor, lineage, clocks và cutoff trên artifact đã ghép.
Hợp đồng inbound và ownership của lệnh đang mở đi qua Q121 trước. OMA xác nhận
typed refusal cho tổ hợp chưa được scope. Sau đó RI kiểm reader phụ thuộc.
Dry-run kiểm văn bản. Runtime trên tuple chung cần phê duyệt và receipt riêng.
Hunk OMA đang làm về `order_modeled_market_lifecycle_v1` còn giao qua
capability list, admission và actual clocks. Nếu hunk này đi vào tuple
tích hợp, rà `market_halt` và `place_rate_limited` với reserve còn mở,
thứ tự event nhận lại và hồ sơ predecessor refusal.

Các đường nối cần đọc cùng nhau gồm `collect_action_receipts`,
`capture_terminal_order_feedback` và native feedback/transport của Q121,
`regime_conditional_risk` gọi `reduce_ledger` ở RI, cùng các reader
`financial_resource_snapshot`, `financial_portfolio_risk_snapshot` và
`ClientConditionalOrdersV1` ở OMA. Khi thay đổi producer, kiểm replay result
adapter, recorded stream và consumer có dùng cùng observation, capability,
lineage và giới hạn thời gian hay không. Q121 giữ regression recorded/restore
và lệnh terminal. OMA giữ trigger, BAR1M privacy và cặp feedback. RI giữ
cutoff, descriptor và installed readback trên cùng ứng viên đã duyệt.

1. Trước shared edit, base sync hoặc commit, đọc AGENTS, unified plan
   và handoff của từng nhánh. Chụp HEAD, merge base, staged, working,
   untracked paths và receipt/artifact liên quan. Khi HEAD hoặc pending
   changes có ảnh hưởng dịch chuyển sau checkpoint, kiểm lại phần giao.
2. So từng cặp qua merge base. Đọc hunk, call sites và dependency theo file,
   symbol, schema/capability, clock, population và quyền dữ liệu, kể cả khi
   code nằm ở file khác. Ghi một owner chịu trách nhiệm, checkpoint, thứ tự
   và regression roster trong plan hoặc report. Hai owner xác nhận trước
   khi tiếp nhận hợp đồng chung. Tiếp tục phần độc lập đã duyệt.
3. Khi có conflict, ghim base/left/right và giữ preimage. Resolve trong
   integration lane đã duyệt. Với `implement.md`, lấy phần chung và block
   Q121 từ producer đã ghép với các hunk RI, sau đó nối OMA từ anchor
   `oma-institutional-exchange-simulation-v12` nếu diff xác nhận OMA vẫn
   append một block riêng. Kiểm mỗi anchor còn đúng một lần và các link
   nội bộ còn trỏ đúng. Giữ hai guide attributes và SHA-256 của từng guide.
   Dùng namespace Q121/RI/OMA khi hai guide có cùng mã requirement.
   Với source, giữ regression của cả hai phía và xác nhận hợp đồng với
   producer owner. Ghi kết quả kiểm văn bản và kết quả chạy test riêng.
4. Thứ tự cho hợp đồng chung là Q121 chốt producer; OMA và RI ghim cùng
   producer khi được duyệt sync và chạy lại test chịu ảnh hưởng. Khi RI cần
   kết quả OMA, OMA seal profile và receipt trước, RI xác nhận readback trên
   cùng tuple. Khi một thay đổi chưa rõ owner, ghi phần giao và chuyển đúng
   owner trong phase report trước khi có hai bản triển khai.
5. Mỗi phase ghi exit, commit, test/receipt, debt, gap, owner, cleanup và
   phê duyệt tiếp theo. Dùng disk budget, inventory và receipt theo runbook.
   RI có mục parallel trong AGENTS. OMA có gate tương đương trong unified
   plan. Với Q121, lưu checkpoint và regression roster vào phase report
   của lần bàn giao producer chịu ảnh hưởng, rồi yêu cầu cả hai owner
   xác nhận phần giao. Bản handoff này ghi kết quả rà và owner đề xuất.
   [Quy tắc RI](../AGENTS.md#parallel-upgrades-and-phase-review) ·
   [Cleanup](../docs/BUILD_TEST_CLEANUP.md) ·
   [ExecutionPlan](../docs/architecture/execution-plan.md) ·
   [Strategy/engine](../docs/adr/ADR-RP-002-strategy-engine-boundary.md) ·
   [WFO schedules](../docs/adr/ADR-RP-005-wfo-optimizer-schedules.md)

```bash
repo=/root/bobby/pool_alpha/quantbt
ri="$repo/upgrade/local/ri-v1.2"
oma="$repo/upgrade/local/oma-v1.2"
git -C "$repo" worktree list --porcelain
for wt in "$repo" "$ri" "$oma"; do
    git -C "$wt" status --short --branch
    git -C "$wt" log -8 --format='%h %s'
    git -C "$wt" diff HEAD --name-status
    git -C "$wt" diff --cached --name-status
    git -C "$wt" ls-files --others --exclude-standard
done
q_ref=$(git -C "$repo" rev-parse refs/heads/feat/v1.2.1-economics-apf)
ri_ref=$(git -C "$repo" rev-parse refs/heads/feat/regime-intelligence-v1.2)
oma_ref=$(git -C "$repo" rev-parse refs/heads/feat/oma-institutional-simulation-v1.2)
for pair in "$q_ref $ri_ref" "$q_ref $oma_ref" "$ri_ref $oma_ref"; do
    read -r left right <<< "$pair"
    base=$(git -C "$repo" merge-base "$left" "$right")
    printf '%s %s (base %s)\n' "$left" "$right" "$base"
    git -C "$repo" log --left-right --oneline -16 "$left...$right"
    git -C "$repo" diff --name-status "$base" "$left"
    git -C "$repo" diff --name-status "$base" "$right"
done
```

Khi cần ghi checkpoint, dùng các trường `head / merge base / dirty paths /
file + symbol + contract / owner / integration order / affected tests /
receipts / unresolved`. Nếu HEAD hoặc hunk liên quan đổi, làm mới checkpoint
trước khi dùng lại kết quả. Các kiểm tra artifact dùng exact tuple theo
receipt. Việc quyết định base và chạy regression thuộc phase đã duyệt.

## 6. Prompt dán vào session OMA

> Bạn phụ trách QuantBT OMA Institutional Exchange Simulation V1.2
> (`QBT-OMA-UPGRADE-V1.2`). Đọc guide tôi bàn giao và đối chiếu SHA-256 ở
> §4 của handoff. Đường dẫn handoff
> là `/root/bobby/pool_alpha/quantbt/upgrade/local/ri-v1.2/upgrade/QUANTBT_PARALLEL_OMA_HANDOFF_V1_2_VI.md`.
> Đọc AGENTS, runbook cleanup, ba bản `upgrade/implement.md`, phase receipts
> và recent commit messages. Chụp lại refs, dirty paths, artifact và merge bases.
>
> Để tiếp tục cùng guide, nhận quyền ghi worktree
> `/root/bobby/pool_alpha/quantbt/upgrade/local/oma-v1.2` trên
> `feat/oma-institutional-simulation-v1.2`. Xác nhận HEAD, quyền ghi và
> diff thực tế so với checkpoint `29063e8`. Nếu tôi
> chọn worktree mới để chuyển người phụ trách, dùng exact OMA SHA được bàn
> giao cùng danh sách hunk đã duyệt. Giữ nền qualification `/112`
> `320cc4a80213502a13287531f893ad76754d2fe2` của goal hiện hành.
> Dùng Q121 `/121` `c9c170f70bef623b7d05b4a371a40adc7bcb6dbe` để rà tác động
> hoặc đề xuất nền cho phạm vi độc lập. Kiểm successor dựa vào commit, exit
> custody và exact artifacts. Trình tôi SHA, affected tests và rollback nếu
> cần đổi nền. Mỗi worktree có một người ghi.
>
> Bắt đầu bằng impact review, xác thực OMA-06 closeout, rồi tiếp tục các mục
> còn mở của OMA-07 theo `#oma-06-08-goal` và `#oma-07`. Đọc receipt trước
> khi chạy lại. Ưu tiên installed matching/STP và hai điểm giao `/122` trong
> §5. Ghi exact base, scope, fixture, seed/artifact, dependency Q121-08/09,
> affected regression, budget, cleanup và exit. Khi OMA-07 qua exit,
> mở OMA-08 theo các dependency và phê duyệt đã ghi. Báo cáo và commit từng
> phase với nghiệm thu, debt, gap, owner và phê duyệt tiếp theo. OMA-09–11 có
> đề xuất ở `#oma-09-11-goal`, mở khi có closeout và phê duyệt của tôi.
>
> Giữ 12 OMA track, 16 Q121 phase và 12 RI track. Ánh xạ requirement →
> public route → source/symbol → owner → clock/capability → evidence/gap →
> test/exit. Giữ SDK ổn định, BAR1M opt-in và venue authority, reuse
> ExecutionPlan, scheduler, matcher, ledger, risk và outcome producer.
> Thực hiện §5 trước shared edit, sync và commit. Q121 chốt execution/account,
> OMA chốt profile/feasibility và oracle, RI chốt consumer/cutoff. Ghi lại
> và chuyển owner khi gặp phần giao nhau. Xin phê duyệt riêng cho base mới,
> kết quả cần dữ liệu chưa có quyền, CI, merge hoặc publish. Phạm vi OMA
> giới hạn ở simulation offline.
