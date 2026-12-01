# Bàn giao song song QuantBT Q121, RI và OMA V1.2

Snapshot Git lúc 00:29–00:31 UTC ngày 01/12/2026, với cập nhật receipt
OMA lúc 00:36. Các SHA bên dưới ghim trạng thái trước lần cập nhật handoff.
Trước khi sửa vùng dùng chung, đồng bộ nền hoặc
commit, mỗi session cập nhật checkpoint từ Git và tài liệu bàn giao của
cả ba worktree.

## 1. Worktree và điểm vào session

| Chương trình | Nhánh và worktree | Checkpoint trước commit bàn giao |
| --- | --- | --- |
| QuantBT 1.2.1 (Q121) | `feat/v1.2.1-economics-apf` · `/root/bobby/pool_alpha/quantbt` | HEAD **/123** `401a5ab590e1ba644bb7f95c12e3463a0c2a362f`. Q121 đã công bố receipt modeled fill correction. RI audit giữ gate custody parent. Worktree có 16 mục tracked đang sửa và hai mục untracked, gồm phần completed correction `/124`. Producer RI đã xác thực là **/122** `fd80034017df2cdc9c6a6cc721689429118810aa`. |
| Regime Intelligence V1.2 (RI) | `feat/regime-intelligence-v1.2` · `/root/bobby/pool_alpha/quantbt/upgrade/local/ri-v1.2` | **`fd822e34e1b3f8d5d310ac6015530f7089015bf0`**, sạch trước handoff. Reader candidate `3ed4cf2c8495b8c853bcd4863b09c592b2a46039` ghép Q121 `/122` đạt 236 ca mỗi vai trò source, direct wheel và wheel dựng từ sdist. [Installed /122](../docs/upgrades/ri/ri-full-closure-p12-installed-redemption-scope-122.md) |
| OMA Institutional Exchange Simulation V1.2 | `feat/oma-institutional-simulation-v1.2` · `/root/bobby/pool_alpha/quantbt/upgrade/local/oma-v1.2` | **`3af20eaa7647192ec7d6b7db90874fcdd8c43937`**, sạch lúc rà. OMA-07 đã có scoped closeout. OMA-08 đã ghi bằng chứng source cho actual-fill bracket, hard slots và Dynamic Grid synthetic. Goal OMA-06–08 dùng Q121 **/112** `320cc4a80213502a13287531f893ad76754d2fe2`, qua merge `6fd4dfe`. |

- **Session mới tiếp tục guide OMA:** bàn giao quyền ghi và dùng worktree
  OMA hiện có. Kiểm HEAD và nhận cả danh sách thay đổi chưa commit từ owner
  hiện tại. Nếu cần worktree mới để chuyển người phụ trách, dùng checkpoint
  OMA đã commit hoặc SHA OMA mới do maintainer chỉ định. Những hunk chưa
  commit chỉ đi cùng khi owner bàn giao rõ. Mỗi worktree có một người ghi.
- **Nền Q121 cho rà tác động hoặc nhánh có phạm vi mới độc lập.** Đề xuất
  **/122** `fd80034017df2cdc9c6a6cc721689429118810aa`. Xác nhận base và
  artifact với maintainer rồi tạo tên nhánh và worktree riêng bằng
  `git worktree add -b <new-branch> <new-worktree> <approved-sha>`.
  Giữ `/112` làm nền qualification OMA hiện hành.
- **Nếu cần nâng nền OMA.** Rà `/113`–`/122` và các successor đủ điều kiện về
  reserve, lifecycle/expiry, claim, FX, transport, receipt và checkpoint. Ghim cả
  `/112` làm đối chứng. Trình SHA, owner, regression và rollback trước khi
  đổi nền. Worktree detached `upgrade/local/q121-16-7-owner-followup`
  phục vụ Q121-16.7.

Merge base Git Q121–OMA là `320cc4a80213502a13287531f893ad76754d2fe2`.
RI với mỗi nhánh kia có merge base `353fa519fdd9aaa49270c758d783a00d9a39d949`.
`/112` là tổ tiên Git của `/122`. Receipt RI ghép `/122` xác định producer
đã kiểm cùng RI. Merge base xác định phạm vi diff giữa các nhánh.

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
| [1](implement.md#ri-full-closure-p01) | RI-01/12. `8367c51` gắn thao tác guide với source. `f379145` xác thực producer `/122`. `fd822e3` audit publication `/123` và ghi lỗi custody parent. [Tracks](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s11) | Q121 cấp đính chính `/123`. Cần originals A01/A04/A06, `INT-02`, `V11-01` và binding ứng viên cuối. |
| [2](implement.md#ri-full-closure-p02) | RI-02/12. `3617690` xác thực 542.125 mục custody qua `/122`. [§2](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s02) | Custodian xử lý 15.988 đường dẫn thiếu và ba đường dẫn đã đổi. Nghiệm thu custody `/123` chờ Phase 1. |
| [3](implement.md#ri-full-closure-p03) | RI-02/03. Preflight, cutoff, tape bất biến, provider và forecast theo scope. [§3](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s03) | `TAG-08` giữ disabled. Kiểm lại clock, causality và retention trên ứng viên cuối. |
| [4](implement.md#ri-full-closure-p04) | RI-04. Attribution, conditional returns, episode và profile flow/FX đã ghim. `fc80bb2` giữ NAV terminal khi simple return vượt miền số. `4f4d388` phân biệt full withdrawal, overdrawn withdrawal và thiếu hụt thực do fee. Bằng chứng installed hai thay đổi đã có trên `/122`. [§4](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s04) · [Phase report](../docs/upgrades/ri/ri-full-closure-p04-redemption-scope-122.md) | Quyền và bằng chứng cho profile native cash flow, funding và FX rộng hơn. |
| [5](implement.md#ri-full-closure-p05) | RI-05. Exposure, transition, cost, recovery và lát cắt native. `0247021` giữ fill đã nhận khi có cancel biết muộn. [§5](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s05) | Native account và observer gốc, join với actual fill, terminal population và stale extrema. |
| [6](implement.md#ri-full-closure-p06) | RI-06/07/08. Frozen common bank, geometry, Mode 4 development `ea926ab`, Mode 5 continuous readback `f0280c0` và cross-fit synthetic `3a587e1`. [§6–7](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s06) | Ánh xạ capture → request → trial → result, labels theo cutoff, policy thực tế rộng hơn, refit có nguồn và độ bất định nhiều khối. |
| [7](implement.md#ri-full-closure-p07) | RI-09/10. APF theo context và kế hoạch causal allocation có gate bằng chứng. `4e6bb28` giữ source row và bỏ phép trừ khi đơn vị không tương thích. [§8](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s08) | RI-10 `PLAN_ONLY`. Cần cặp slot/policy cùng vốn, kỳ hạn và chi phí, multi-timeframe `INT-09` và no-midboarding `ALC-05`. |
| [8](implement.md#ri-full-closure-p08) | RI-07/08/10. Ba development workload có đề xuất phạm vi. [§7–8](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s07) | Ghim archive, run ID, artifact, output cap và quyền cho từng replay hoặc optimizer cần chạy. |
| [9](implement.md#ri-full-closure-p09) | RI-03/06/08/12. Kiểm giới hạn input, frozen reducer, catalog và forecast. `3c6f3fa` đo tám cấu hình parsed-memory trên exact `/120`. `f6725fe` ghi receipt vào Step 58. [§10](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s10) | Portable continuation, matched workload Mode 1/4/5, reactive/native và giới hạn bộ nhớ cho input/output rộng hơn. |
| [10](implement.md#ri-full-closure-p10) | RI-11. Quick/Research dossier, Python/CLI và sáu handoff pilot theo scope. `533f47c` giữ publication trong thư mục đã cấp quyền. [§9](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s09) | Actual family/interaction outcomes và nghiệm thu usability độc lập. |
| [11](implement.md#ri-full-closure-p11) | RI-F. Protocol đóng băng, tập dượt local. `cd65e5c` giữ cùng thư mục ledger qua authorization và booking. **0 lần xem, 0 lần đọc outcome độc lập**. [§7](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s07) | Mười binding còn trống. Cần custodian, quyền, operator, reviewer độc lập và duyệt một lần xem. |
| [12](implement.md#ri-full-closure-p12) | RI-12. `30799d4` kiểm 236 ca reader ở mỗi vai trò source, direct wheel và wheel dựng từ sdist. 14 cặp core/native giữ receipt trên ứng viên `9f66fd4` cùng producer `/122`. `709cfe3` cập nhật Step 58. [§12](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s12) | Q121 sửa guard bare component expiry với 42 ca chấp nhận sai trên 14 cặp. RI còn ingress, originals, ứng viên tích hợp cuối, 29 signoff và các phê duyệt riêng cho CI, merge, phát hành. |

Goal đã có 12 checkpoint local. Register Step 58 có 216 yêu cầu, 214 receipts,
1.679 đối chiếu literal và 234 pins.
210 yêu cầu có bằng chứng theo phạm vi; sáu hàng `NOT_ESTABLISHED` gồm
`TAG-08`, `ALC-05`, `INT-02`, `INT-09`, `V11-01`, `V11-16`. Năm yêu cầu
đã có lát cắt local vẫn chờ bằng chứng cho phạm vi đầy đủ (`ACC-03`,
`FWD-04`, `V11-27/28/30`). RI-F còn mười binding ngoài và 0 lần xem.
Thứ tự đóng là originals và custody do các owner cung cấp, workload còn
thiếu theo phê duyệt từng lần chạy, usability và RI-F, rồi ứng viên và bộ
artifact cuối. Các bước độc lập đủ điều kiện tiếp tục theo goal đã duyệt.
[Installed /122](../docs/upgrades/ri/ri-full-closure-p12-installed-redemption-scope-122.md) ·
[Register](../docs/upgrades/ri/ri-full-closure-p12-review-register-122-redemption-scope.json) ·
[Custody](../docs/upgrades/ri/ri-full-closure-p02-custody-recovery-inventory-122.json) ·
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
| 16 · Installed artifacts, acceptance và handoff | 16.1–16.6 có disposition local theo scope. `/117`–`/120` ghim claim correction, FX và booked product/funding/transfer receipts. `/121` `c9c170f` ghim terminal feedback. `/122` `fd80034` ghim working orders/reserves, cancel, amend và GTD qua detached V6, với 149 ca mỗi vai trò. `/123` `401a5ab` ghi correction của fill đã ghi nhận, gồm settlement, FX và fresh restore. | 16.7/P0–P3 và 16.8 còn mở. Whole-WFO/matched performance, applicability, general outcome/restore, native margin/partial/async/FX/hedge, custody, tài liệu/migration và delivery cuối còn gate. |

Đọc unified plan của worktree Q121 ở `#q121-phase-map`,
`#q121-16-7-execution-p0-p3` và `#q121-16-8`. Trong Q121, tra
`docs/upgrades/q121-16/CURRENT_ACCEPTANCE_STATUS.md`,
`SESSION_HANDOFF_2026_11_24.md`, `IMPORTED_WORKING_ORDER_HANDOFF_REPORT.md`
và `IMPORTED_MODELED_CORRECTION_REPORT.md`
từ SHA ghim. Phase 03 còn review cost/FFI, 09 còn calibration và 11–12
chỉ đóng theo tuple đã khai báo. Phase 16 có local handoff được nghiệm
thu theo scope, 16.7 và 16.8 vẫn mở cho acceptance chung. Audit RI xác thực
155 ca installed và lần cài sdist của `/123`. Git parent thực là `c79d52d`,
còn hai trường sealed parent chứa header diff của plan. Q121 cần đính
chính có ràng buộc Git parent, predecessor custody và digest của ba
receipt gốc. Giữ `/123` và phần chưa commit của `/124` làm đầu vào
rà tác động. Trình các successor đủ custody và exact artifacts trước
khi tiếp nhận. Đọc bản plan committed bằng
`git show 401a5ab:upgrade/implement.md` từ Git chung.
[Xác thực producer /122](../docs/upgrades/ri/ri-full-closure-p01-handoff-imported-working-order-handoff-122.md) ·
[Audit /123](../docs/upgrades/ri/ri-full-closure-p01-detached-modeled-correction-123-publication-audit.md)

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
| OMA-07 | `fe7b37b` đóng phạm vi local trên source candidate `9f09c4a` từ `/112`. Mỗi vai trò source/direct/sdist đạt 492 ca. Hai vai trò installed đạt ba predecessor controls mỗi vai trò. Giữ các gate venue-specific priority, external reconciliation và full BAR1M producer. |
| OMA-08 | `4ef1d20` kiểm actual-fill activation và bốn TP, `802c1fd` kiểm rejection/late fill, `e79b537` bổ sung hard slots và close budgets, `3af20ea` kiểm Dynamic Grid và capital-time synthetic. Lane source đạt 687 ca và hai predecessor controls. Hai receipt closeout xuất hiện trong worktree lúc 00:36, chờ chủ nhánh chốt bản tracked. Original Dynamic Grid D0/DG-E0/DG-R0 giữ `BLOCKED_SOURCE/DATA`. |
| OMA-09–11 | Gói `oma-09-11-portfolio-risk-sdk` còn ở trạng thái đề xuất. Chờ closeout OMA-06–08 và duyệt. Phạm vi là shared portfolio/multi-leg, liquidation/terminal, SDK, telemetry và downstream WFO/RI/APF. |
| OMA-12 | Chờ gate và duyệt riêng. Kiểm chứng tích hợp ba nhánh, đánh giá độc lập, compatibility, performance, rollback và Nautilus differential theo common contract đủ điều kiện. |

Trong OMA worktree, đọc `upgrade/implement.md#oma-06-08-goal`, `#oma-07`,
`#oma-08` và `#oma-09-11-goal`. Đọc
`docs/upgrades/oma/oma-07-closeout.json` cho exact matching tuple và
`docs/upgrades/oma/oma-08-report.md` cho source 4TP, slots và registry.
Phần nhập OMA-09–11 còn ghi checkpoint lịch sử OMA-07/08. Khi bàn giao,
đối chiếu các phần này với receipt mới nhất và cập nhật trong phase
report của owner OMA.

Các receipt chưa commit `oma-08-closeout.json` và
`oma-06-08-goal-closeout.json` báo `COMPLETE_SCOPED_WITH_DEFERRED_EVIDENCE`
trên `3af20ea` ghép `/112`, với 1.550 ca đạt mỗi vai trò source,
direct và sdist-derived. Đây là kết quả được khai trong worktree OMA lúc
00:36. Khi tiếp nhận, xác nhận commit chốt, digest và exact artifacts
trước khi dùng làm exit OMA-08, closeout toàn goal hoặc entry OMA-09.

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
| Q121 `401a5ab` ↔ RI `fd822e3` | Unified plan và `src/quantbt/metrics/reporting/ledger.py` ghép sạch, kể cả phần tracked đang sửa của Q121. Bản RI guide chưa track ở root Q121 trùng SHA-256 với bản RI đã track. Cần đọc tác động của official metric population đến RI. |
| Q121 `401a5ab` + worktree `/124` ↔ OMA `3af20ea` | Unified plan ghép sạch. Có 17 path giao nhau và hai hunk nguồn xung đột tại `rust/crates/quantbt-engine/src/orders/execution_v1/types.rs` và `src/quantbt/core/order_execution.py`. Cần ghép action enum, checkpoint codec và Python lowering. |
| RI `fd822e3` ↔ OMA `3af20ea` | Một hunk append trong unified plan và một hunk guide trong `.gitattributes`. Dry-run ghép Q121+RI rồi nối phần OMA giữ đủ anchors và cả hai guide attributes. Shared ledger ghép sạch về mặt Git. |

| Hợp đồng giao nhau | Chủ sở hữu và kiểm chứng khi tích hợp |
| --- | --- |
| `reduce_ledger`, ký hiệu signed PnL, outcome population, `capital_boundaries`, `reduce_unit_path`, carry-in, NAV, cashflow và FX | Q121 chốt reducer và account facts. RI có thêm `retain_campaign_economics`; RI giữ attribution, APF và dossier. OMA kiểm projection `fixed_fact_valuation` và oracle. Kiểm actual population, signed totals, inclusive clocks, flow/FX lineage và parity Python/Numba. |
| `NativeFinancialStreamSessionV2`, recorded correction, event `expiry_retire_orders_v1`, imported V6, native transport/FFI và restore | Q121 chốt capability và atomic journal. OMA kiểm applicability, predecessor refusal và restore trong scope. RI kiểm descriptor, lineage, clocks và readback. `/120` cần hàng chứng cứ cho hai participant, booked/received cash và outcome-close. `/121` cần phân biệt báo cáo kế thừa, fill mới, economic posting, client receive và callback. Giữ các guard product/opportunity expiry riêng theo clock; bare component expiry thuộc Q121. |
| Margin, resource, reserve, hedge, Arb package, slot và terminal | Q121 sở hữu canonical holds, actual fills, ledger và settlement. OMA sở hữu điều kiện thực thi và các oracle; đọc `financial_resource_snapshot` và `financial_portfolio_risk_snapshot`. RI đọc bằng chứng theo quyền/cutoff. Kiểm cùng vốn, kỳ hạn, chi phí và origin population, liquidity usable, obligations và risk trước/sau fill. |
| Venue profiles, BAR1M, public SDK, Mode 4/5, Reactive và publication | OMA sở hữu `VenuePolicyScopeV1`, resolver, minute-data roles và oracle. Q121 cùng endpoint/WFO owners sở hữu route, preparation, schema và scheduler. RI sở hữu consumer và evidence publication. Kiểm default, opt-in, effective/known clocks, missing data, typed refusal, retention và matched cost. |
| Imported working/correction state × synthetic STP/campaign slots | Q121 chốt `ImportWorkingOrdersV1`, `ImportCorrectionHistoryV1`, `OrderExecutionRecordedCorrectionBatchV1`, reserve và invariants của schema/codec chung. OMA chốt `ConfigureSyntheticDepthStp`, `SyntheticDepthStpBundleV1`, `ConfigureCampaignEntrySlots` và oracle theo chính sách opt-in. Hai owner duyệt action ordering, wire discriminants, setup ID và private checkpoint labels trước khi resolve. |

Hai hunk nguồn cần kiểm cùng dispatch, order request guards, native
feedback/transport và checkpoint labels. Thứ tự đề xuất là chốt Q121
imported action và invariants của wire trước, ghép OMA STP và slots
trên capability opt-in, rồi kiểm RI reader trên artifact kết quả. Giữ cả
hai nhóm import ở Python lowering. Giữ các action index và setup ID đã
công bố, hoặc dùng codec version và migration/refusal được owner duyệt.
Đối chiếu cả `market_halt` và `place_rate_limited` với reserve còn mở,
thứ tự event nhận lại và hồ sơ predecessor refusal.

Roster sau đồng bộ gồm working-handoff và modeled-correction của Q121,
depth/package/FFI và cross-endpoint accounting chịu ảnh hưởng, OMA
STP/FOK/post-only, maker release, bracket/slots và restore, rồi RI
descriptor, lineage, cutoff, APF và official metric population. Giữ
negative admission, previous-bundle defaults, rejected/partial outcomes,
reserve release và absence of double booking. Hai owner xác nhận
invariants trước lúc ghép, RI chạy reader trên core/native đúng receipt.
Checkpoint này kiểm dry-run bằng văn bản. Runtime trên tuple chung cần
phê duyệt và receipt riêng.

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
   xác nhận phần giao. Ghim link và SHA của checkpoint mới nhất trong
   phase report bên tiếp nhận. Nếu một owner chưa xác nhận, giữ phần giao
   ở trạng thái chờ và tiếp tục phần độc lập trong scope đã duyệt.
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

Ở worktree nào cũng có thể đọc bản handoff được track qua
`git show feat/regime-intelligence-v1.2:upgrade/QUANTBT_PARALLEL_OMA_HANDOFF_V1_2_VI.md`.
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
> Ưu tiên tiếp tục cùng guide bằng cách nhận quyền ghi worktree
> `/root/bobby/pool_alpha/quantbt/upgrade/local/oma-v1.2` trên
> `feat/oma-institutional-simulation-v1.2`. Xác nhận HEAD, quyền ghi và
> diff thực tế so với checkpoint `3af20eaa7647192ec7d6b7db90874fcdd8c43937`. Nếu tôi
> chọn worktree mới để chuyển người phụ trách, dùng exact OMA SHA được bàn
> giao cùng danh sách hunk đã duyệt. Giữ nền qualification `/112`
> `320cc4a80213502a13287531f893ad76754d2fe2` của goal hiện hành.
> Dùng Q121 `/122` `fd80034017df2cdc9c6a6cc721689429118810aa` để rà tác động
> hoặc đề xuất nền cho phạm vi độc lập. Đối chiếu cả HEAD Q121 và phần
> đang làm. Mọi successor cần Git commit, owner custody và exact artifacts.
> Trình tôi SHA, affected tests và rollback nếu cần đổi nền. Mỗi worktree
> có một người ghi.
>
> Bắt đầu bằng impact review và xác thực OMA-06/07 closeout. Đọc
> `#oma-06-08-goal`, `#oma-08` và OMA-08 phase report. Xác thực hai
> receipt closeout OMA-08 và toàn goal. Hoàn tất phần installed còn thiếu
> nếu exact artifacts hoặc exit checks chưa đủ. Kiểm 4TP, rejection/late fill, hard slots, Dynamic Grid
> synthetic, predecessor refusal và hồi quy liên phase. Giữ gate Original
> và exact venue theo quyền hiện có. Ghi exact base, scope, fixture, artifact,
> dependency Q121, affected regression, budget, cleanup và exit. Báo cáo và
> commit từng phase với nghiệm thu, debt, gap, owner và phê duyệt tiếp theo.
> Trình OMA-09–11 ở `#oma-09-11-goal` sau khi đủ closeout.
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
