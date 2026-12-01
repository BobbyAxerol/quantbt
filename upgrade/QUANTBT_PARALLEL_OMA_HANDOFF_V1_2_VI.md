# Bàn giao song song QuantBT Q121, RI và OMA V1.2

**Checkpoint tích hợp /145.** Candidate `e76a513` trên
`feat/ri-oma-q121-145-expiry` kế thừa Q121 `2a6508f`. Các bản cài
trực tiếp và dựng từ sdist đều qua 300 ca, khôi phục 10 checkpoint và
xác minh cutoff expiry. Q121 sở hữu ingress, state lifecycle và receipt
clocks. OMA giữ quota và maintenance đã tích hợp trong candidate. RI
sở hữu kiểm chứng cutoff và đọc kết quả. Gate tiếp nhận bản vá trên nhánh
Q121, dữ liệu gốc, custody, RI-F và phát hành đang mở.
[Kế hoạch /145](implement.md#ri-full-closure-p12-q121-145-native-lifecycle) ·
[Báo cáo /145](../docs/upgrades/ri/ri-full-closure-p12-q121-145-native-lifecycle.md)

**Checkpoint tích hợp /143.** Nhánh `feat/ri-oma-q121-143-expiry`
ở `upgrade/local/ri-oma-q121-143-expiry` đã kiểm `17e890f` trên Q121
`68451fe`. Cả hai bản cài từ chối đủ các đầu vào thiếu authority trước
native. Q121 sở hữu quyết định tiếp nhận guard. RI/APF đã kiểm cutoff và
OMA giữ phạm vi mô hình. Hồ sơ owner RI-05/06/07–08, custody và RI-F
giữ theo điều kiện ghi trong báo cáo.
[Kế hoạch /143](implement.md#ri-full-closure-p12-expiry-owner-gates-143) ·
[Báo cáo /143](../docs/upgrades/ri/ri-full-closure-p12-expiry-and-owner-gates-143.md)

**Checkpoint tích hợp /142.** Nhánh `feat/ri-oma-q121-142-integration`
ở `upgrade/local/ri-oma-q121-142` đã nghiệm thu `fdec274` trên
Q121 `b0c5b41` và hai bản sửa OMA MAR-07, RES-03 đến
`4b5be4d`. Cả hai bản cài có 390 ca đạt, khôi phục
bốn checkpoint từ /141 và /142, và đọc receipt theo cutoff. Lượt OMA
độc lập vẫn có pin và gate owner riêng. Dùng báo cáo exact tuple để
đối chiếu trước khi đổi producer.
[Kế hoạch /142](implement.md#ri-full-closure-p12-joint-oma-policy-q121-142) ·
[Báo cáo /142](../docs/upgrades/ri/ri-full-closure-p12-joint-oma-policy-q121-142.md)

**Checkpoint tích hợp cục bộ.** `feat/ri-oma-q121-141-integration`
tại `upgrade/local/ri-oma-q121-141` đã nghiệm thu phạm vi mô hình
RES-03/MAR-07 và cutoff RI ở commit `6faeda1`, trên đúng producer
Q121 /141 `074d060`. Có 323 ca đạt trên mỗi bản cài và 1.095 ca Rust đạt.
Q121 đã commit /142 `b0c5b41` cho atomic correction qua native owner.
Báo cáo /142 phía trên ghi lượt kiểm tiếp theo cho receipt, restore và cutoff.
[Plan tích hợp](implement.md#ri-full-closure-p12-joint-oma-policy-q121-141) ·
[Báo cáo kiểm chứng](../docs/upgrades/ri/ri-full-closure-p12-joint-oma-policy-q121-141.md) ·
[Owner Q121 /142](../../../../docs/upgrades/q121-16/NATIVE_PREDECLARED_ATOMIC_CORRECTIONS_REPORT.md)

Checkpoint Git ngày 01/12/2026 UTC. **Session làm tiếp Guide
`QBT-OMA-UPGRADE-V1.2` dùng worktree OMA hiện có sau khi nhận quyền ghi.**
Nếu maintainer giao một phạm vi độc lập dùng chung producer, nền đề xuất là
Q121 **/142** `b0c5b41` cho phạm vi chỉ cần producer. Phạm vi cần cả RI
và OMA đối chiếu candidate /142 ở đầu bản bàn giao.
[Prompt để mở session](#oma-session-prompt)

RI đã nghiệm thu tuple **Q121 /141** `074d060`, bản ghép `f1621a3`.
Bản ghép qua 287 ca và probe catalog sâu mỗi vai trò, cùng bốn cặp
core/native với /141 và /140. Custody chiếu 544.328 đường dẫn.
Producer /141 có 699 ca cài đặt. OMA `8c86260` seal
kiểm chứng quota và ký quỹ trên candidate `b614801` của lane /122.
[Owner /141](../docs/upgrades/ri/ri-full-closure-p01-handoff-native-predeclared-report-lineage-141.md) ·
[Installed /141](../docs/upgrades/ri/ri-full-closure-p12-installed-native-predeclared-report-lineage-141.md) ·
[Custody /141](../docs/upgrades/ri/ri-full-closure-p02-custody-retained-projection-141.md) ·
[Q121 /141](../../../../docs/upgrades/q121-16/NATIVE_PREDECLARED_REPORT_LINEAGE_REPORT.md)

## 1. Worktree và lựa chọn nền

Bảng ghi HEAD tại lượt rà soát này. Đọc lại Git và trạng thái quyền ghi khi
nhận bàn giao.

| Chương trình | Nhánh và worktree | Checkpoint đã commit |
| --- | --- | --- |
| QuantBT 1.2.1 (Q121) | `feat/v1.2.1-economics-apf` · `/root/bobby/pool_alpha/quantbt` | **/142** `b0c5b4183799d1c71a5d42b225ac4e113075f920` giữ atomic correction và claim authority qua native owner. Bản ghép đã kiểm dùng **/141** `074d060`. [Plan Q121](../../../implement.md#q121-phase-map) · [Report /142](../../../../docs/upgrades/q121-16/NATIVE_PREDECLARED_ATOMIC_CORRECTIONS_REPORT.md) |
| Regime Intelligence V1.2 (RI) | `feat/regime-intelligence-v1.2` · `/root/bobby/pool_alpha/quantbt/upgrade/local/ri-v1.2` | `855cebb` kiểm owner, `b9127b6` kiểm custody và ứng viên `f1621a3` qua kiểm installed trên /141. [Plan RI](implement.md#ri-full-closure-12x5) · [Register /141](../docs/upgrades/ri/ri-full-closure-p12-review-register-141-native-predeclared-report-lineage.json) |
| OMA Institutional Exchange Simulation V1.2 | `feat/oma-institutional-simulation-v1.2` · `/root/bobby/pool_alpha/quantbt/upgrade/local/oma-v1.2` | `82572eb` là HEAD báo cáo. `b26ce0e` ghim hồ sơ reviewer cho `4b5be4d`. `2832769` ghi hai bản sửa MAR-07 và RES-03. `8c86260` ghi RES-03 và MAR-07 trên ứng viên detached `b614801`, dựa trên `e1842fa` và pin /122 đã duyệt. [Plan OMA](../../oma-v1.2/upgrade/implement.md#oma-12) · [Kiểm chứng RI](../docs/upgrades/ri/ri-full-closure-p12-oma-venue-policy-installed-readback-140.md) |
| Tích hợp cục bộ /141 | `feat/ri-oma-q121-141-integration` · `/root/bobby/pool_alpha/quantbt/upgrade/local/ri-oma-q121-141` | `6faeda1293a18c3b68cd81f36578c738e633bc14` kiểm quota, ký quỹ và receipt cùng artifact. [Kết quả](../docs/upgrades/ri/ri-full-closure-p12-joint-oma-policy-q121-141.md) |
| Tích hợp cục bộ /142 | `feat/ri-oma-q121-142-integration` · `/root/bobby/pool_alpha/quantbt/upgrade/local/ri-oma-q121-142` | `fdec2749a5784abaa253b6c49543698a992ce4bc` kiểm Q121 atomic correction, hai bản sửa OMA và RI cutoff. [Báo cáo /142](../docs/upgrades/ri/ri-full-closure-p12-joint-oma-policy-q121-142.md) |

Checkout Q121 đang có chỉnh sửa cục bộ cho lượt kế tiếp. Bản ghép lấy
source từ commit /141 đã seal. RI đã nghiệm thu bản sửa catalog Phase 9.
OMA reporting và candidate policy có pin riêng. Giữ `e1842fa` trong
custody của OMA-12.

- **Cùng Document ID và phạm vi OMA V1.2.** Mở session mới trên worktree
  OMA hiện có sau khi owner bàn giao quyền ghi. Nếu cần hai owner ghi
  song song và phạm vi mới phụ thuộc mã OMA, đề xuất nhánh
  `feat/oma-institutional-simulation-v1.2-followup` tại
  `upgrade/local/oma-v1.2-followup`, base `82572ebe1d4c0a27092eb6f447c5cd8cb5cec7f9`,
  cùng phạm vi mỗi owner giữ. Nếu cần expiry guard, kê riêng commit
  candidate và xin Q121 xét adoption trước khi đổi pin.
- **Nền nghiệm thu đã duyệt của OMA.** OMA-09–11 ghim Q121 **/112**
  `320cc4a80213502a13287531f893ad76754d2fe2`. Lane OMA-12 ghim Q121
  **/122** `fd80034017df2cdc9c6a6cc721689429118810aa` và RI
  `4f4d388dcc82ff0a90e4db7eee3ebb6e8fdff5c5`. Mọi đổi pin cần xét diff,
  owner, test chịu ảnh hưởng và rollback trước khi xin duyệt.
- **Nền producer cho upgrade độc lập mới.** Đề xuất Q121 **/142**
  `b0c5b4183799d1c71a5d42b225ac4e113075f920` cho phạm vi chỉ phụ thuộc
  Q121, sau khi maintainer xác nhận SHA, nhánh, worktree và phạm vi.
  Lượt ghép kế tiếp cần kiểm lại receipt, restore và cutoff. Kê khai từng phụ thuộc RI
  hoặc OMA và bộ test tương ứng nếu phạm vi mới cần chúng. Sau khi duyệt, dùng
  `git worktree add -b <nhánh-mới> <worktree-mới> <SHA-đã-duyệt>`.

Merge base Q121–OMA là `320cc4a80213502a13287531f893ad76754d2fe2`.
Merge base RI với mỗi nhánh kia là
`353fa519fdd9aaa49270c758d783a00d9a39d949`. Dùng merge base để tìm
phần giao. Các pin trong nghiệm thu OMA-12 có lịch sử riêng theo exact
candidate. Tái kiểm cần đúng source, core, native, profile và receipt.

## 2. RI — Mục tiêu, tiến độ và phần còn lại

RI đưa trạng thái thị trường, economics thực tế và quyền dữ liệu theo
cutoff vào cùng luồng nghiên cứu. RI-Q dựng Quick dossier với attribution
và episodes. RI-R đọc frozen trial bank để so ứng viên chung. RI-F kiểm
transfer và policy qua Mode 4/5 cùng xác nhận độc lập. RI-P dùng APF cho
đóng góp, rủi ro và giả thuyết phân bổ. RI sở hữu nối bằng chứng, phép
tính và kết luận phía đọc. Q121 sở hữu facts execution/account. WFO sở hữu
evaluator và lịch. [12 track](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s11) ·
[Mốc RI-Q/R/F/P](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#v12-delivery)

Goal đã duyệt [`ri-full-closure-12x5`](implement.md#ri-full-closure-12x5)
gồm 12 phase và 60 bước. Cả 12 có checkpoint local theo phạm vi ghi
trong plan. Các exit phụ thuộc dữ liệu gốc, reviewer hoặc quyết định
phát hành vẫn mở.

| Phase goal | Công việc đã kiểm và mục guide | Gate còn lại |
| --- | --- | --- |
| [1](implement.md#ri-full-closure-p01) | RI-01/12. `855cebb` xác thực seal 102 mục của /141 và hai checkpoint. Producer ghi 699 ca installed và hai restore tương thích từ /140. [§11](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s11) | Originals A01/A04/A06 và `INT-02`, `V11-01` trên ứng viên cuối. |
| [2](implement.md#ri-full-closure-p02) | RI-02/12. Index producer-wide /124 có 542.396 mục. `b9127b6` kiểm projection RI /141 với 544.328 mục. [§2](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s02) | Seal producer-wide /125 trở đi và xử lý 15.988 path gốc thiếu, 3 path gốc đã đổi. |
| [3](implement.md#ri-full-closure-p03) | RI-02/03. Preflight, cutoff, tape bất biến, provider và forecast theo scope. `0aea6d2` giới hạn byte checkpoint, giữ canonical bytes và cold resume. [§3](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s03) | `TAG-08` disabled theo phạm vi, kiểm clock/causality/retention trên ứng viên cuối. |
| [4](implement.md#ri-full-closure-p04) | RI-04. Attribution, conditional return, episode và canonical flow. `fc80bb2` giữ NAV terminal khi simple return vượt miền số. `4f4d388` phân biệt full withdrawal, overdrawn và thiếu hụt thực do fee. [§4](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s04) | Profile native cash flow, funding và FX rộng hơn. |
| [5](implement.md#ri-full-closure-p05) | RI-05. Exposure, transition, cost, recovery và lát cắt native. `0247021` giữ fill đã nhận khi có cancel biết muộn. `b544d5b` và `1c53923` kiểm modeled hedge, fee, funding và signed cutoff cả sau cold restore. [§5](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s05) | Native account và observer gốc, nối actual fills, terminal population và stale extrema. |
| [6](implement.md#ri-full-closure-p06) | RI-06/07/08. Frozen common bank, geometry, Mode 4 development `ea926ab`, Mode 5 continuous readback `f0280c0`. `90d72b0` nối 72 participant đến native return trên archive đã seal, gồm 12 lần thất bại. [§6](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s06) · [§7](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s07) | Ánh xạ canonical candidate, schema tham số, objective và trial result từ owner WFO. Còn label theo cutoff, actual policy rộng hơn và độ bất định của refit nhiều block. |
| [7](implement.md#ri-full-closure-p07) | RI-09/10. APF context và kế hoạch causal allocation. `4e6bb28` kiểm đơn vị khi so economics. [§8](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s08) | RI-10 `PLAN_ONLY`. Cặp slot/policy cùng vốn, kỳ hạn và chi phí, `INT-09` mixed cadence và `ALC-05` no-midboarding. |
| [8](implement.md#ri-full-closure-p08) | RI-07/08/10. Ba đề xuất development cho sizing, same-capital slot và reactive. [§7](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s07) | Chốt run ID, artifact, output cap và quyền cho từng replay, optimizer hoặc workload mới sau khi rà archive. |
| [9](implement.md#ri-full-closure-p09) | RI-03/06/08/12. Bounded input, catalog, reducer và forecast. `f33f276` kiểm Markdown theo luồng. `071ae40` sửa snapshot JSON sâu, qua 152 ca source và đã kiểm trên hai wheel offline. [§10](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s10) | Portable live continuation, downstream serialization và matched public Mode 1/4/5, reactive/native ở phạm vi rộng hơn. |
| [10](implement.md#ri-full-closure-p10) | RI-11. Quick đã nghiệm thu cho profile một tài khoản. Research dossier, Python/CLI và sáu handoff pilot theo scope. `533f47c` giới hạn publication trong thư mục có quyền. [§9](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s09) | Actual outcomes, bảy interaction dispositions và nghiệm thu scientific usability độc lập. |
| [11](implement.md#ri-full-closure-p11) | RI-F. Protocol đóng băng, tập dượt local, `cd65e5c` bảo toàn ledger qua authorization và booking. **0 lần xem, 0 lần đọc outcome độc lập.** [§7](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s07) | 10 binding, custodian, grant, operator, reviewer độc lập và duyệt một lần xem. |
| [12](implement.md#ri-full-closure-p12) | RI-12. `1394f7b` nghiệm thu /141 với 287 ca mỗi vai trò, bốn cặp native và report lineage theo cutoff. RI đã đọc lại OMA quota và ký quỹ theo scope trên /122. [§12](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s12) · [§13](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s13) | Ứng viên cuối. Bốn cặp mới ghi lại 12 lượt admission thiếu expiry authority. Q121 xét adoption guard. Còn 29 signoff và phê duyệt CI, merge, phát hành. |

Register Step 58 /141 có 216 yêu cầu, 304 receipts và 2.937 đối chiếu.
Có 29 signoff phát hành còn mở. Trong 216 hàng, 210 có bằng chứng theo phạm vi, sáu hàng
`NOT_ESTABLISHED` là `TAG-08`, `ALC-05`, `INT-02`, `INT-09`,
`V11-01`, `V11-16`. `ACC-03`, `FWD-04` và `V11-27/28/30`
có lát cắt local và còn gate đầy đủ. Thứ tự đóng là originals và custody,
từng workload thật cần chạy, usability và RI-F, rồi candidate và artifact
cuối. Plan có [đề xuất 5 phase, 22 bước theo owner](implement.md#ri-owner-closure-22).
Phần độc lập đủ điều kiện tiếp tục trong goal đã duyệt.
[Step 58](../docs/upgrades/ri/ri-full-closure-p12-review-register-141-native-predeclared-report-lineage.json) ·
[Projection custody](../docs/upgrades/ri/ri-full-closure-p02-custody-retained-projection-141.json) ·
[RI-06 capture lineage](../docs/upgrades/ri/ri-full-closure-p06-q121-reactive-capture-lineage-readback-135.md) ·
[Gate theo owner](implement.md#ri-full-closure-owner-decisions)

## 3. Q121 — Mục tiêu, tiến độ và phần còn lại

Q121 V1.4 giữ 16 phase, 96 work packages và 310 requirement/acceptance
records. Mục tiêu là một chuỗi thực thi tài chính dùng chung từ typed
intent, orderbook, fill, ledger và risk đến official metrics, public
endpoints, multi-leg Arb, APF và WFO. Mỗi claim gắn với route, profile
và bộ artifact thực sự được kiểm. Đọc phần Q121 của unified plan trong
worktree Q121. [Guide §33](QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-33) ·
[Traceability §35](QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-35) ·
[Amendments §43](QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-43)

| Phase guide | Dấu mốc Git và phần nghiệm thu | Gate còn lại |
| --- | --- | --- |
| [01–07](../../../implement.md#q121-phase-map) · Rust/FFI, ledger, funding, product, margin | `9141dd8` kiểm target-WFO FFI, prefix và snapshot ownership. `ec558ea` dùng một giao dịch native cho nhiều correction roots. `66e1ba2` kiểm explicit linear expiry, giải phóng hold và phát receipt. [Guide 03](QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-03) | Cost review FFI Phase 03, profile margin/FX/hedge và scope tổng quát của account/import/restore. |
| [08–10](../../../implement.md#q121-08) · Orderbook, TIF, liquidity và khớp lệnh | `90a58b5` nối atomic depth fill. `110a7fc` sửa frontier/thứ tự fill, `9ebc46e` kiểm freshness và quote FOK, `ea03f7a` tách match và receive clocks của IOC/FOK. Phase 08–10 đã có scoped local disposition. [Guide 08](QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-08) · [09](QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-09) · [10](QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-10) | Queue/latency và hiệu chỉnh venue, partial/async, algo và depth/risk ngoài tuple đã kiểm. |
| [11–12](../../../implement.md#q121-11) · Arb package, spread, RFQ, hedge | `ce4068a` củng cố Arb package, `6f67fa3` giữ FFI capacity holds, `14b4760` kiểm exact wheel/FFI, `7ff1fe9` nối official outcome với native spot conversion. [Guide 11](QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-11) · [12](QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-12) | Từng family/profile, shared liquidity, hedge/margin và external spread/RFQ theo bằng chứng của owner. |
| [13–15](../../../implement.md#q121-13) · APF, WFO, metrics và public routes | `7b45d1e` nối native actual outcomes vào official metrics, `ac2bbc1` kiểm accounting/matching ở intrabar, conditional, portfolio và margin, `7b10c5e` giữ signed PnL/cost, `1bbbcbf` sửa opening cash tại inclusive cut. Phase 15 có scoped disposition được chấp nhận. [Guide 13](QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-13) · [15](QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15) | 27 so sánh cost inconclusive, whole public WFO work và matched performance R05. |
| [16](../../../implement.md#q121-16) · Installed, independent acceptance và handoff | /135 `01851b6` seal terminal receipts, /136 `b6454b9` giữ live working orders, /137 `fb8e8ba` giữ placement chờ phản hồi, /138 `fac95c0` giữ arrival đang chờ, /139 `2d4b436` giữ cả client command chưa dispatch. [Guide 16](QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-16) | Q121-16.7/16.8 và P0–P3 chưa đóng tổng thể. General outcome/durable restore, native margin, partial/async/FX/hedge rộng hơn, workload, custody, migration và quyết định delivery còn mở. Q121 xét adoption guard expiry. |

Q121-16 có bàn giao local được nghiệm thu theo scope. Plan Q121 giữ
16.1–16.6 ở các disposition local và giới hạn tương ứng. 16.7 giữ
telemetry carry, full public WFO/reactive và matched performance, với R05
`INCONCLUSIVE`. 16.8 còn ghép evidence gốc, năm manifest, final-source
matrix, docs, privacy, migration và final handoff. Đọc plan ở đúng
checkpoint của producer. [Q121 unified plan](../../../implement.md#q121-phase-map) ·
[Scope P0–P3 và 16.7/16.8](../../../../docs/upgrades/q121-16/COMPLETION_SCOPE_RECONCILIATION.md)

```bash
git show f7544eb:upgrade/implement.md
git show f7544eb:docs/upgrades/q121-16/CURRENT_ACCEPTANCE_STATUS.md
git show f7544eb:docs/upgrades/q121-16/NATIVE_PREDECLARED_MARKET_REPORTS_REPORT.md
```

Handoff /140 có 12 ca tập trung, 688 ca installed, hai cold restore mới,
hai restore tương thích từ /139 và 1.095 ca Rust pass với 12 ignored.
Core và native đều có đầu vào mới. Cặp modeled xác minh economic,
available và received tại 4/5/6 cho quote đầu. Cặp recorded giữ tiền đã
hạch toán ở cut 9 và receipt đến sau. RI xác thực 140 mục seal. Index
producer-wide dừng ở /124, còn projection RI đã đối chiếu qua /140.
[RI xác thực /140](../docs/upgrades/ri/ri-full-closure-p01-handoff-native-predeclared-market-reports-140.md)

## 4. OMA — Scope, guide và điểm bắt đầu

Guide OMA đã được track trong OMA worktree tại
`upgrade/QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md`.
Document ID `QBT-OMA-UPGRADE-V1.2`, SHA-256
`931f1c121a75976f8ae444fa72df8c3f66e2a4b01ffb6e33674aa6a9d431b12e`.
Ngày, Document ID, mục tiêu và các ràng buộc trong excerpt khớp phần
mở đầu của guide đang track. Dòng trạng thái đầu guide mô tả lúc soạn.
Dùng unified plan và phase reports để xác định nghiệm thu hiện tại.
Đọc guide §16 (12 track, 84 work packages) và §17 (acceptance).
Unified plan OMA bắt đầu ở `#oma-institutional-exchange-simulation-v12`.
Guide mới người dùng gửi cần được đối chiếu digest và revision trước
khi áp dụng vào phase đang chạy.

| Track | Trạng thái và bước kế |
| --- | --- |
| OMA-01 | Source binding, public routes, prerequisites và owner. Named offline runtime đã kiểm trên Q121 /111. |
| OMA-02–05 | Venue policy, buying power, ordinary margin/admission và portfolio risk đã chốt theo synthetic scope trên /112. Có 1.417 ca mỗi vai trò source, direct wheel và wheel dựng từ sdist. |
| OMA-06–08 | `00f4411` đóng conditional lifecycle, matching/STP và bracket/slots/Dynamic Grid synthetic trên exact source `3af20ea` và /112. Có 1.550 ca mỗi vai trò. Exact venue, full BAR1M producer và Dynamic Grid originals còn gate. |
| OMA-09 | `2e3afad` seal local modeled package handoff với cash/quote cap, grouped STP, joined close và kiểm rollback/interruption. Giữ gate exact channel/profile và readback cross-track. |
| OMA-10 | `81114e5` seal local installed native recovery. `7067b50` kiểm maintenance IOC theo funded actual slice. `c8f94a2` kiểm margin release hai bước và retained recalled debt. Giữ gate exact venue và phạm vi ngoài profile đã kiểm. |
| OMA-11 | `5bb9f96` seal SDK local trên /112, giữ stable defaults, runnable `VALUATION_ONLY`, scope retained-result, RI cutoff và atomic valuation. Full phase còn producer/profile và phạm vi public rộng hơn. |
| OMA-12 | `5fb8504` seal lane tích hợp `e1842fa`, 548 ca source và 547 ca mỗi installed role. `b79f0bb` kiểm rollback /112 và restore bốn checkpoint Q121 /122. `0e9b142` có 185 ca bổ sung mỗi vai trò và register 88 case theo scope với 10 nhóm gate. `e4a0cba` tách Mode 4 cold import. `eaa4753` ghi 18 ca Rust, hai mutation witnesses cho hold/fee và đối chiếu risk cache với phép tính lại toàn bộ. `fb846ac` kiểm callback recovery và seeded resume. `2ac36e0` audit 10 nhóm gate và ghim phía QuantBT của comparator. `a31c8fd` kiểm BAR1M hữu hạn và `059212b` kiểm cash cutoff cùng 48 expiry refusals mỗi vai trò. RI đã đối chiếu `0e68ee5` cho reactive WFO, `daf34b1` cho archive APF và `6f8c0e3` cho SDK. Whole-WFO đại diện, producer mixed-cadence và independent review còn mở. |
| OMA-12 bổ sung | `62c44d8` kiểm hedge/funding/cancel qua cold restore. `15fe0cc` kiểm partial GTC qua đổi tick/minimum lots và clock nhận cancel. `faaab48` kiểm 145 ca mỗi vai trò trên frozen issue export. `0431672` đối chiếu readiness với /137, rehash 15 XML và giữ pin /122. Evidence giữ scope modeled và exact artifact tương ứng. |
| OMA policy và runtime | `e91b131` ghim chính sách theo ngày. `8c86260` nghiệm thu RES-03 và MAR-07 trong phạm vi mô hình trên `b614801`, 502 ca mỗi vai trò. Bản ghép /141 `6faeda1` đã qua kiểm tra chính sách theo phạm vi mô hình. Đồng bộ /142, broader risk và independent review còn mở. [Runtime receipt](../../oma-v1.2/docs/upgrades/oma/oma-12-venue-policy-runtime.json) |
| Resource recovery | `8404d47` audit cleanup của goal `oma-09-12-completion-and-resource-recovery`. `87d2c52` thu hồi constants cache, kiểm 4.292 file cần giữ và ghi 13 preimage lịch sử chưa xác thực. `a9d099b` seal operational cleanup. Worktree detached giữ exact candidate `e1842fa` vẫn thuộc custody của OMA. |

Trong worktree OMA, đọc `upgrade/implement.md#oma-09-12-completion-goal`,
`#oma-11` và `#oma-12` cùng `docs/upgrades/oma/oma-12-report.md`,
`oma-12-acceptance-register.json`, `oma-12-mode4-cold-cost.json` và
`oma-09-12-resource-recovery-followup.json` trong cùng thư mục report. §16
của guide dẫn 84 work packages. Register §17 có 188 dòng gồm 159 có
runtime witness theo scope, 4 có static witness, 23 thiếu authority và
2 closing test đã có receipt riêng trong phạm vi mô hình. Mười nhóm gate gồm originals, venue profile, native
slots, package settlement, original shared replay, special settlement,
full BAR1M, whole-WFO, Nautilus differential và three-owner review.
Chọn mục còn mở cùng owner theo register rồi giữ đúng tuple đã duyệt.
[OMA guide](../../oma-v1.2/upgrade/QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma19) ·
[Register 188 yêu cầu](../../oma-v1.2/docs/upgrades/oma/oma-12-acceptance-register.json)

OMA dùng chuỗi QuantBT SDK → ExecutionPlan → scheduler/matcher →
ledger/risk → actual outcome, với đủ reject, missed fill, partial,
liquidation, outstanding debt và failure. BAR1M là opt-in. OKX là
authority cho profile OKX, Binance là profile riêng. NautilusTrader
là tham chiếu kiến trúc, lifecycle và differential trên common contract.
Synthetic, modeled, observed và exact-account giữ các nhãn bằng chứng
riêng. Nếu guide lệch source, ghi requirement, hành vi thực, symbol/route,
owner và test, rồi đề xuất reuse hoặc mở rộng hợp đồng đã kiểm. Maintainer
quyết định thay đổi economics, default, SDK hoặc tiêu chí nghiệm thu.

## 5. Giao thức phối hợp ba nhánh

| Cặp | Kết quả dry-run và phần giao phải xử lý |
| --- | --- |
| Q121 ↔ RI | Ba path giao nhau khi tính cả working diff, 0 hunk conflict. Unified plan, bản guide RI và `src/quantbt/metrics/reporting/ledger.py` ghép sạch. `reduce_ledger`, signed PnL, official outcome population, NAV/flow/FX và RI campaign/attribution cần rerun. Q121 chốt reducer, RI chốt reader và lineage. |
| Q121 ↔ OMA | Plan ghép sạch. Dry-run /140 có 10 hunk source trên tám file so với nhánh báo cáo OMA và tám hunk trên sáu file so với candidate `e1842fa`. Working diff giữ nguyên số hunk. /140 và phần report lineage đang làm giao qua working-order/imported receipts, `FinancialActionPlanV6`, transport, checkpoint và `policy_identity`. Q121 chốt authority, booking và restore. OMA chốt opt-in STP/slots, package eligibility và oracle. RI/Metrics kiểm signed facts theo cutoff. |
| RI ↔ OMA | So với nhánh báo cáo OMA, có một hunk append ở unified plan và một hunk guide ở `.gitattributes`. So với candidate `e1842fa`, phần plan ghép sạch theo merge base RI đã ghim. Preview ghép Q121+RI rồi nối block OMA kiểm đủ 457 explicit anchor, mỗi anchor xuất hiện một lần. Giữ cả hai guide attributes khi resolve. OMA seal profile và receipt, RI xác nhận signed facts, population, cutoff và APF readback trên đúng artifact. |

| Source có hunk | Hợp đồng cần giữ khi resolve | Rerun trên ứng viên đã ghép |
| --- | --- | --- |
| `rust/crates/quantbt-engine/src/orders/execution_v1/types.rs` | `OrderActionV1` có các biến thể recorded/imported của Q121 và `ConfigureSyntheticDepthStp`, `ConfigureCampaignEntrySlots`, `ConfigurePackagesBudgeted` của OMA. Kiểm thứ tự discriminant theo định dạng thực, action/setup ID, checkpoint labels và dispatch hai nhánh. | Native current/predecessor restore, delayed cash/lot corrections, capability refusal, STP/slots và package cash cap. |
| `src/quantbt/core/order_execution.py` | `OrderExecutionBundle` phải giữ cả `OrderExecutionRecordedCorrectionBatchV1` và `SyntheticDepthStpBundleV1` qua validation và lowering hiện hành. | Public order ingress với cả hai tính năng, invalid/mixed request và default-off. |
| `src/quantbt/core/financial_transport.py` | Giữ `RECORDED_CORRECTION_BATCH_CAPABILITY` và các carrier `PackageExecutionBundleV2/V3`, kể cả khi cùng xuất hiện. Kiểm khai capability ở Python và Rust, lowering, booking/availability/receive clocks và refusal có kiểu. | Exact core/native, cặp predecessor, recorded correction với package opt-ins và bảo toàn order/reserve khi admission từ chối. |
| `rust/crates/quantbt-engine/src/account/carry/orders/risk/maintenance.rs` · hai hunk | Q121 sở hữu mandate và admission/response clocks. OMA sở hữu modeled inputs, funded partial-close, deficit và signed money scope. Giữ cả đường lấy maintenance authority và recheck tại effect. | Isolated và pooled cross, delayed acknowledgement với healthy/recovered risk, partial/deficit/no-fill, restore sau effect trước receipt, RI/APF signed readback. |
| `account/carry/orders/business.rs`, `orders/execution_v1/business.rs` và `src/quantbt/core/order_business.py` · bốn hunk | Q121 sở hữu typed amend, outcomes, command/revision ID và effect/receipt clocks đã seal /132. OMA giữ typed refusal, package/risk witnesses và SDK opt-in. | Amendment accept/reject/rate-limit, holds/revisions, capability và checkpoint refusal, OMA partial-close, RI capture/cutoff. |
| `rust/native_event/src/feedback_financial/stream.rs::policy_identity` | Giữ identity của source và scope OMA cùng capability/receipt identity /135–140 của Q121. Đối chiếu `WorkingOrderHandoffV1`, predeclared client command, pending arrival, observed report, receipt frontier và carrier Python dù nằm ở file khác. Q121 chốt codec và restore. OMA và RI xác nhận profile và output. | Checkpoint current/predecessor, opt-in/default, late receipt, same-owner và distinct-owner, foreign-root, predeclared dispatch, working order, seeded resume và RI/APF signed cutoff. Dùng receipt /140 cho đúng scope quote và original incremental report. |

- **Package và economics.** Theo các call site qua
  `package_wake`, `package_trade`, matcher và margin. Kiểm no-double
  booking, usable liquidity, group STP/FOK, hold release, reject/partial,
  signed fee/FX/settlement và output population. Giữ controls orderbook,
  FFI, Arb, public metrics và đối chiếu readback RI/APF.
- **Symbols ở file khác.** Đối chiếu cả SDK, BAR1M, WFO Mode 1/4/5 và
  Reactive với `VenuePolicyScopeV1`, resolver, minute roles, public
  scheduling, official results và cutoff. Kiểm SDK stable/default-off,
  BAR1M opt-in, timing, missing data, predecessor refusal và retention
  trên route thực tế chịu ảnh hưởng.
- **Market input và observed report /140.** Theo commit đã seal từ
  `WorkingOrderHandoffV1::validate_new_market_and_reports` qua native
  execution clock và Python `validate_pending_order_receipts`. Q121
  xác nhận thứ tự nguồn, admission theo clock và bằng chứng tránh giao
  report hai lần. OMA kiểm ảnh hưởng lên market-state admission và
  BAR1M nếu route dùng những input đó. RI kiểm cutoff và đầy đủ
  population từ receipt đã seal.

1. Trước shared edit, đồng bộ nền hoặc commit, đọc Git, commit messages,
   unified plan và handoff hiện hành của cả ba worktree. Rà cả staged,
   unstaged và untracked. Tra requirement ID, route, symbol và receipt trên
   các nhánh. Theo caller, carrier, codec, producer và reader để tìm hợp
   đồng chung qua nhiều file.
2. Ghi checkpoint vào unified plan hoặc phase report của nhánh nhận việc.
   Dùng một dòng cho mỗi hợp đồng giao nhau, gồm
   `requirement | route | file/symbol | bên sở hữu source | thứ tự tích hợp | tests | receipt/gate`,
   kèm HEAD, merge base và danh sách dirty của từng worktree.
3. Hai owner ghi xác nhận ở phase report của mình trước khi sửa vùng giao.
   Mỗi hợp đồng có một owner chỉnh source và một receipt canonical.
   Phần giao chờ khi chưa chốt. Phần độc lập tiếp tục theo scope đã duyệt.
4. Trên lane tích hợp đã duyệt, ghi pin và rollback trước khi resolve.
   Sau tích hợp, chạy lại các test chịu tác động trên cùng source,
   core/native, profile và fixture. Ghi riêng kết quả ghép Git và nghiệm
   thu runtime. Nếu HEAD hoặc dirty scope đổi, kiểm lại trước bước tiếp.

Khi có conflict, ghim base, left, right và giữ preimage. Với
`implement.md`, ghép block Q121 và RI trước. Nối OMA từ anchor
`oma-institutional-exchange-simulation-v12` nếu diff xác nhận block OMA
được append riêng. Kiểm anchor xuất hiện một lần, nội dung owner,
link và SHA-256 hai guide, hai mục `.gitattributes`. Nếu hunk giữa các
block đã thay đổi, resolve từng hunk theo owner trên lane được duyệt.
Dùng namespace Q121/RI/OMA cho mã trùng.

Cho source chung, Q121 chốt producer, wire và canonical accounting
trước. OMA tích hợp opt-in, profile, package và nghiệm thu trên artifact
đã ghim. RI và các consumer WFO/APF chạy lại phần chịu ảnh hưởng trên cùng
tuple. Ghi kiểm Git và runtime thành hai receipt riêng. Mỗi phase có
commit và báo cáo exit, test, debt, gap, owner, cleanup, quyết định cần
duyệt và phase kế tiếp. Ghim link và SHA checkpoint trong report phía
tiếp nhận. [Quy tắc RI](../AGENTS.md#parallel-upgrades-and-phase-review) ·
[Cleanup](../docs/BUILD_TEST_CLEANUP.md) ·
[ExecutionPlan](../docs/architecture/execution-plan.md) ·
[Strategy/engine](../docs/adr/ADR-RP-002-strategy-engine-boundary.md) ·
[WFO schedules](../docs/adr/ADR-RP-005-wfo-optimizer-schedules.md)

Quy tắc check chéo nằm trong AGENTS của RI và unified plan OMA. OMA đã ghi
`OrderBusinessResponsePlan`, `required_order_capabilities` và
`policy_identity`. Q121 ghi phân quyền ở `#q121-phase-map`. OMA
`0431672` đã đối chiếu /137 và reader RI. OMA `8c86260` đã dẫn
checkpoint RI `2a0eea4` cho mười path policy trên /140. **Xác nhận
phạm vi ghép từ owner Q121 và nghiệm thu runtime chung còn mở.**
Khi nhận bàn giao, mỗi owner ghi link xác nhận phía mình.
Phía consumer dẫn receipt canonical và kiểm tác động lên route của mình.
Những hunk source chờ owner chốt resolve trên lane tích hợp được duyệt.
[Checkpoint RI](implement.md#ri-full-closure-p12-review-register-140-native-predeclared-market-reports)

```bash
repo=/root/bobby/pool_alpha/quantbt
ri="$repo/upgrade/local/ri-v1.2"
oma="$repo/upgrade/local/oma-v1.2"
git -C "$repo" worktree list --porcelain
for wt in "$repo" "$ri" "$oma"; do
    git -C "$wt" status --short --branch
    git -C "$wt" log -8 --format='%h %s%n%b'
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

Ví dụ xem trước một hunk từ ba blob đã commit, sau khi lấy các ref ở
trên. `git merge-file -p` ghi bản ghép thử ra stdout. Sau đó đối chiếu
`git diff HEAD -- "$path"` từ cả hai worktree để thấy phần chưa commit.

```bash
(
    set -e
    base=$(git -C "$repo" merge-base "$q_ref" "$oma_ref")
    path=src/quantbt/core/financial_transport.py
    preview_dir=$(mktemp -d /tmp/quantbt-merge-preview.XXXXXXXX)
    trap 'rm -f -- "$preview_dir/q121" "$preview_dir/base" "$preview_dir/oma"; rmdir -- "$preview_dir"' EXIT
    git -C "$repo" show "${q_ref}:$path" > "$preview_dir/q121"
    git -C "$repo" show "${base}:$path" > "$preview_dir/base"
    git -C "$repo" show "${oma_ref}:$path" > "$preview_dir/oma"
    git merge-file -p -L Q121 -L BASE -L OMA \
        "$preview_dir/q121" "$preview_dir/base" "$preview_dir/oma"
)
```

Đọc bản handoff từ bất kỳ worktree nào qua
`git show feat/regime-intelligence-v1.2:upgrade/QUANTBT_PARALLEL_OMA_HANDOFF_V1_2_VI.md`.
Làm mới checkpoint khi HEAD hoặc hunk liên quan đổi.

<a id="oma-session-prompt"></a>
## 6. Prompt dán vào session OMA

> Bạn tiếp nhận QuantBT OMA Institutional Exchange Simulation V1.2
> (`QBT-OMA-UPGRADE-V1.2`). Đọc guide tôi gửi và handoff
> `/root/bobby/pool_alpha/quantbt/upgrade/local/ri-v1.2/upgrade/QUANTBT_PARALLEL_OMA_HANDOFF_V1_2_VI.md`.
> Đối chiếu Document ID, SHA-256 và revision với guide đã track. Đọc
> AGENTS, cleanup, ba bản `upgrade/implement.md`, receipts và commit
> messages. Guide revision mới cần ghi diff và requirement bị ảnh hưởng.
>
> Nếu tiếp quản cùng scope, dùng `feat/oma-institutional-simulation-v1.2`
> tại `/root/bobby/pool_alpha/quantbt/upgrade/local/oma-v1.2` sau khi
> owner bàn giao quyền ghi. Checkpoint là
> `82572ebe1d4c0a27092eb6f447c5cd8cb5cec7f9`. Đọc HEAD hiện tại và
> inventory thay đổi mới. Giữ pin OMA-09–11 Q121 /112
> `320cc4a80213502a13287531f893ad76754d2fe2`. Lane OMA-12 ghim
> Q121 /122 `fd80034017df2cdc9c6a6cc721689429118810aa`, RI
> `4f4d388dcc82ff0a90e4db7eee3ebb6e8fdff5c5`, parent rollback
> `e1842fa3db298be0bd66700a4f2263d7ae8a71b7` và candidate quota/margin
> `b614801cd829cb27402ee0cbcc71c304bff187bd`.
> Candidate detached kế thừa guard expiry và nằm ngoài ancestry của nhánh
> báo cáo. Giữ provenance riêng và để owner Q121 xét adoption. Nếu owner
> vẫn đang ghi, bắt đầu bằng inventory chỉ đọc cho tới lúc có bàn giao.
>
> Nếu tôi xác nhận một upgrade độc lập dùng chung producer, đề xuất
> Q121 /142 `b0c5b4183799d1c71a5d42b225ac4e113075f920` làm base cho
> phạm vi chỉ cần producer, cùng tên nhánh, worktree riêng và phân công.
> Nếu tôi cần hai
> owner OMA cùng viết và phần mới cần mã OMA, trình
> `feat/oma-institutional-simulation-v1.2-followup` tại
> `upgrade/local/oma-v1.2-followup` từ `82572ebe1d4c0a27092eb6f447c5cd8cb5cec7f9`,
> cùng diff và phân công scope. Sau phê duyệt,
> tạo worktree riêng bằng `git worktree add -b <nhánh> <worktree> <SHA-đã-duyệt>`.
> Mọi đổi pin của lane OMA-12 cần review riêng và rollback.
>
> Đọc `#oma-09-12-completion-goal`, `#oma-12` và
> `docs/upgrades/oma/oma-12-acceptance-register.json`. Bắt đầu bằng
> rà exact tuple và 10 nhóm gate. Đối chiếu receipt RES-03/MAR-07
> tại `8c86260` và bản ghép /142 `fdec274` cùng owner Q121. Dùng báo cáo
> merge-readiness để trình expiry adoption cho Q121. Xác nhận
> profile, quyền, reviewer và từng closing test với owner, rồi ghi
> mục đầu tiên đủ điều kiện làm.
> Lập bước kế tiếp từ phần chưa có proof,
> gồm requirement → route → file/symbol → owner → clock/capability →
> evidence/gap → test/exit. Dùng lại receipt đúng scope, đo cùng
> workload, giữ disk budget, inventory và cleanup receipt. Commit
> mỗi phase và báo cáo exit, debt, gap, owner và phê duyệt còn lại.
>
> Áp dụng giao thức §5 trước shared edit, đổi nền hoặc commit. Q121
> sở hữu execution/account, OMA sở hữu policy và oracle, RI sở hữu
> consumer và cutoff. Giữ SDK stable, BAR1M opt-in, 16 phase Q121,
> 12 track RI và 12 track OMA. Dùng chung matcher, ledger, scheduler,
> risk và outcome producer. Khi guide lệch source, ghi thực tế và đề
> xuất binding. Phạm vi là offline simulation. Quyền dữ liệu, lần chạy
> mới, CI, merge và phát hành theo phê duyệt tương ứng. Báo lại
> checkpoint, phạm vi, owner, phần trùng, tests và phase xin duyệt
> trước khi tạo nhánh hoặc sửa vùng dùng chung. Ghi xác nhận checkpoint
> của mình vào phase report và dẫn link cho owners còn lại.
