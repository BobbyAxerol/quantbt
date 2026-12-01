# Bàn giao song song QuantBT Q121, RI và OMA V1.2

Checkpoint Git ngày 01/12/2026, khoảng 03:00–03:05 UTC. Các SHA là điểm
đối chiếu trước commit bàn giao. Trạng thái worktree có thể đổi trong
khi các owner làm việc.

## 1. Worktree và lựa chọn nền

| Chương trình | Nhánh và worktree | Checkpoint đã commit |
| --- | --- | --- |
| QuantBT 1.2.1 (Q121) | `feat/v1.2.1-economics-apf` · `/root/bobby/pool_alpha/quantbt` | Q121 **/128** `102d9ca83092a3ccbfe94d9af09297339c5656de`. Owner đã seal lát cắt direct position corrections. |
| Regime Intelligence V1.2 (RI) | `feat/regime-intelligence-v1.2` · `/root/bobby/pool_alpha/quantbt/upgrade/local/ri-v1.2` | `0dfc7f480bfeb052b77362adbc18ee4e0f85e176` trước commit bàn giao. Worktree sạch lúc bắt đầu rà. Ứng viên reader đã kiểm là `d47f32967ff4fa6214bb7a3ddc6e3903d0faf9dc` trên Q121 /127. [Installed /127](../docs/upgrades/ri/ri-full-closure-p12-installed-confirmation-checkpoint-127.md) |
| OMA Institutional Exchange Simulation V1.2 | `feat/oma-institutional-simulation-v1.2` · `/root/bobby/pool_alpha/quantbt/upgrade/local/oma-v1.2` | `7b971c5e8c5e7af53ba9b5b53679367c11a0eb53`. OMA-09/10 đã bàn giao local theo phạm vi. OMA-11 đang hoàn tất SDK và tích hợp consumer. |

Trong lúc rà, hai HEAD producer và OMA giữ nguyên. Q121 bắt đầu
chỉnh direct claim correction ở Rust và Python, ngoài dòng plan lịch sử
đã sửa và bản RI guide chưa track trùng byte với bản RI. OMA có test
population SDK mới chưa track. Ghim commit và receipt, rồi đọc lại
tình trạng worktree cùng owner lúc tiếp quản.

- **Tiếp tục đúng guide OMA.** Dùng nhánh và worktree OMA hiện có. Session
  mới nhận quyền ghi cùng danh sách hunk chưa commit từ owner đang làm.
  Nếu hai session cùng hoạt động, giữ một owner ghi trên worktree đó. Nếu
  maintainer chỉ định worktree mới để chuyển giao, dùng SHA OMA đã bàn
  giao và inventory phần việc đang dở.
- **Nền qualification OMA đang duyệt.** OMA-09–11 thực hiện trên Q121
  **/112** `320cc4a80213502a13287531f893ad76754d2fe2`. Riêng OMA-12 đã ghim
  lane tích hợp cô lập với Q121 **/122**
  `fd80034017df2cdc9c6a6cc721689429118810aa` và RI
  `4f4d388dcc82ff0a90e4db7eee3ebb6e8fdff5c5`. Exact artifact của lane
  tích hợp cần được dựng và kiểm ở OMA-12.
- **Nền producer chung cho phạm vi độc lập mới.** Đề xuất Q121 **/128**
  `102d9ca83092a3ccbfe94d9af09297339c5656de` sau khi maintainer xác nhận
  SHA và phạm vi. Đây là tip producer đã commit và có seal theo scope.
  **/127** `abcb43c313f86bd7d692a79f28e33c0c89573784` là mốc gần nhất
  đã có cả kiểm chứng installed của RI và là mốc đối chứng khi rà delta.
  Muốn đổi pin OMA thì trình riêng chênh lệch từ /112 hoặc lane /122 + RI,
  owner, tests bị ảnh hưởng và rollback. Lệnh sau khi duyệt nhánh mới là
  `git worktree add -b <new-branch> <new-worktree> <approved-sha>`.

Merge base Q121–OMA là `320cc4a80213502a13287531f893ad76754d2fe2`.
Merge base của RI với mỗi nhánh kia là
`353fa519fdd9aaa49270c758d783a00d9a39d949`. /112, /122 và /127 đều là
tổ tiên Git của /128. Merge base dùng để xác định diff. Nền qualification
cần exact source, core, native, profile và receipt. ID ứng viên RI
trong receipt trỏ tới bản ghép cô lập. Khi checkout, dùng SHA nhánh
nguồn hoặc dựng lại từ các pin đã ghi trong receipt.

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
| [1](implement.md#ri-full-closure-p01) | RI-01/12. Source binding, requirement map và xác thực producer /127 tại `0b8e312`, gồm raw opening và receipt clocks. [§11](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s11) | Bàn giao đầy đủ /128 vào RI, originals A01/A04/A06 và `INT-02`, `V11-01` trên ứng viên cuối. |
| [2](implement.md#ri-full-closure-p02) | RI-02/12. Index producer-wide /124 có 542.396 mục. `95348ce` kiểm projection RI /127 có 542.758 mục từ các overlay đã xác thực. [§2](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s02) | Q121 seal index producer-wide /125 trở đi. Custodian đối chiếu 15.988 path thiếu và 3 path đã đổi. |
| [3](implement.md#ri-full-closure-p03) | RI-02/03. Preflight, cutoff, tape bất biến, provider và forecast theo scope. `0aea6d2` giới hạn byte checkpoint, giữ canonical bytes và cold resume. [§3](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s03) | `TAG-08` disabled theo phạm vi, kiểm clock/causality/retention trên ứng viên cuối. |
| [4](implement.md#ri-full-closure-p04) | RI-04. Attribution, conditional return, episode và canonical flow. `fc80bb2` giữ NAV terminal khi simple return vượt miền số. `4f4d388` phân biệt full withdrawal, overdrawn và thiếu hụt thực do fee. [§4](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s04) | Profile native cash flow, funding và FX rộng hơn. |
| [5](implement.md#ri-full-closure-p05) | RI-05. Exposure, transition, cost, recovery và lát cắt native. `0247021` giữ fill đã nhận khi có cancel biết muộn. [§5](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s05) | Native account và observer gốc, nối actual fills, terminal population và stale extrema. |
| [6](implement.md#ri-full-closure-p06) | RI-06/07/08. Frozen common bank, geometry, Mode 4 development `ea926ab`, Mode 5 continuous readback `f0280c0`. `75c6117` giới hạn output cross-fit, `55a5aa8` giữ mean/ranking hữu hạn khi phép tính trung gian tràn số. [§6](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s06) · [§7](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s07) | Capture → request → trial → result, label theo cutoff, actual policy rộng hơn và độ bất định của refit nhiều block. |
| [7](implement.md#ri-full-closure-p07) | RI-09/10. APF context và kế hoạch causal allocation. `4e6bb28` kiểm đơn vị khi so economics. [§8](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s08) | RI-10 `PLAN_ONLY`. Cặp slot/policy cùng vốn, kỳ hạn và chi phí, `INT-09` mixed cadence và `ALC-05` no-midboarding. |
| [8](implement.md#ri-full-closure-p08) | RI-07/08/10. Ba đề xuất development có phạm vi. [§7](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s07) | Run ID, artifact, output cap và quyền cho từng replay, optimizer hoặc workload mới. |
| [9](implement.md#ri-full-closure-p09) | RI-03/06/08/12. Bounded input, catalog, reducer và forecast. `3c6f3fa` đo parsed-memory trên /120, `03c82d0` kiểm byte admission trên installed /122. [§10](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s10) | Portable continuation, catalog ambiguity, input/output rộng hơn, matched public Mode 1/4/5 và reactive/native. |
| [10](implement.md#ri-full-closure-p10) | RI-11. Quick đã nghiệm thu cho profile một tài khoản. Research dossier, Python/CLI và sáu handoff pilot theo scope. `533f47c` giới hạn publication trong thư mục có quyền. [§9](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s09) | Actual outcomes, bảy interaction dispositions và nghiệm thu scientific usability độc lập. |
| [11](implement.md#ri-full-closure-p11) | RI-F. Protocol đóng băng, tập dượt local, `cd65e5c` bảo toàn ledger qua authorization và booking. **0 lần xem, 0 lần đọc outcome độc lập.** [§7](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s07) | 10 binding, custodian, grant, operator, reviewer độc lập và duyệt một lần xem. |
| [12](implement.md#ri-full-closure-p12) | RI-12. `b8c2df6` kiểm /127 trên source, direct wheel và wheel dựng từ sdist, 281 ca mỗi vai trò. Ma trận 24 cặp core/native giữ ứng viên `3871c1afece3`. `0dfc7f4` cập nhật Step 58. [§12](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s12) · [§13](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s13) | Q121 sở hữu bare-expiry authority, với 72 ca admission sai trong ma trận đã kiểm. Còn kiểm lại reader và ingress trên /128, candidate cuối, 29 signoff và phê duyệt CI, merge, phát hành. |

Register Step 58 có 216 yêu cầu, 238 receipts, 1.982 đối chiếu và 233
pins. 210 yêu cầu có bằng chứng theo phạm vi, sáu hàng
`NOT_ESTABLISHED` là `TAG-08`, `ALC-05`, `INT-02`, `INT-09`,
`V11-01`, `V11-16`. `ACC-03`, `FWD-04` và `V11-27/28/30`
có lát cắt local và còn gate đầy đủ. Thứ tự đóng là originals và custody,
từng workload thật cần chạy, usability và RI-F, rồi candidate và artifact
cuối. Phần độc lập đủ điều kiện tiếp tục trong goal đã duyệt.
[Step 58](../docs/upgrades/ri/ri-full-closure-p12-review-register-127-confirmation-checkpoint.json) ·
[Projection custody](../docs/upgrades/ri/ri-full-closure-p02-custody-retained-projection-127.json) ·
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
| [01–07](implement.md#q121-phase-map) · Rust/FFI, ledger, funding, product, margin | `9141dd8` kiểm target-WFO FFI, prefix và snapshot ownership. `ec558ea` dùng một giao dịch native cho nhiều correction roots. `66e1ba2` kiểm explicit linear expiry, giải phóng hold và phát receipt. | Cost review FFI Phase 03, profile margin/FX/hedge và scope tổng quát của account/import/restore. |
| [08–10](implement.md#q121-08) · Orderbook, TIF, liquidity và khớp lệnh | `90a58b5` nối atomic depth fill. `110a7fc` sửa frontier/thứ tự fill, `9ebc46e` kiểm freshness và quote FOK, `ea03f7a` tách match và receive clocks của IOC/FOK. Phase 08–10 đã có scoped local disposition. | Queue/latency và hiệu chỉnh venue, partial/async, algo và depth/risk ngoài tuple đã kiểm. |
| [11–12](implement.md#q121-11) · Arb package, spread, RFQ, hedge | `ce4068a` harden Arb package, `6f67fa3` giữ FFI capacity holds, `14b4760` kiểm exact wheel/FFI, `7ff1fe9` nối official outcome với native spot conversion. | Từng family/profile, shared liquidity, hedge/margin và external spread/RFQ theo bằng chứng của owner. |
| [13–15](implement.md#q121-13) · APF, WFO, metrics và public routes | `7b45d1e` nối native actual outcomes vào official metrics, `ac2bbc1` kiểm accounting/matching ở intrabar, conditional, portfolio và margin, `7b10c5e` giữ signed PnL/cost, `1bbbcbf` sửa opening cash tại inclusive cut. Phase 15 có scoped disposition được chấp nhận. | 27 so sánh cost inconclusive, whole public WFO work và matched performance R05. |
| [16](implement.md#q121-16) · Installed, independent acceptance và handoff | /126 `753bb61` giữ cumulative working orders. /127 `abcb43c` giữ delayed position receipts. /128 `102d9ca` giữ direct position correction, cash/lot/receive clocks và phí ngoại tệ theo FX lúc fill qua detached V6. /128 có 11 ca source tập trung, 215 ca direct wheel và hai kiểm tra FX installed bổ sung, wheel dựng lại khớp byte, 1.095 Rust pass và 12 ignored. | Q121-16.7/16.8 còn mở cho acceptance chung. Cần general outcome/durable restore, native partial/async/FX/hedge rộng hơn, combined workload, custody, migration và quyết định delivery. |

Q121-16 có bàn giao local được nghiệm thu theo scope. Plan Q121 giữ
16.1–16.6 ở các disposition local và giới hạn tương ứng. 16.7 giữ
telemetry carry, full public WFO/reactive và matched performance. 16.8
giữ Packet B, final-source matrix và remote gate. Xem bản Q121 trực tiếp.

```bash
git show 102d9ca:upgrade/implement.md
git show 102d9ca:docs/upgrades/q121-16/CURRENT_ACCEPTANCE_STATUS.md
git show 102d9ca:docs/upgrades/q121-16/IMPORTED_DIRECT_CORRECTIONS_REPORT.md
```

Receipt owner /128 có trạng thái `SCOPED_IMPORTED_DIRECT_CORRECTIONS_PASS`.
Đợt bàn giao đọc lại cả 153 hash retained, đối chiếu result trong Git,
Git parent /127 và hai manifest core/native. Index producer-wide
dừng ở /124. Kiểm installed RI trên /128 là bước Phase 12 riêng.
[RI xác thực /127](../docs/upgrades/ri/ri-full-closure-p01-handoff-position-receipts-127.md)

## 4. OMA — Scope, guide và điểm bắt đầu

Guide OMA đã được track trong OMA worktree tại
`upgrade/QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md`.
Document ID `QBT-OMA-UPGRADE-V1.2`, SHA-256
`931f1c121a75976f8ae444fa72df8c3f66e2a4b01ffb6e33674aa6a9d431b12e`.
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
| OMA-11 | `50cea3b` kiểm SDK default và retained-result scopes. `7b971c5` kiểm runnable `VALUATION_ONLY`, archive và synthetic default WFO Mode 1/4/5. Có 257 ca source và 256 ca mỗi installed role. Tiếp tục capability matrix theo route, population, RI binding và các producer/consumer gates đã ghi. |
| OMA-12, cleanup | Goal `oma-09-12-completion-and-resource-recovery` đã duyệt. OMA-12 chờ exit OMA-11 và entry exact của lane tích hợp. Còn independent oracle, Nautilus common-contract differential, exact venue/originals, full BAR1M và rollback theo approval package. Cleanup chạy theo inventory của từng lane và sau goal. |

Trong worktree OMA, đọc `upgrade/implement.md#oma-09-12-completion-goal`,
`#oma-11` và `#oma-12`, các closeout OMA-09/10 và
`docs/upgrades/oma/oma-11-report.md`. Receipt SDK mới nhất nằm ở
`docs/upgrades/oma/oma-11-installed-sdk-112.json`. §16 của guide dẫn
từng work package. §17 và plan ghi test, exit, dependency và owner.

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
| Q121 ↔ RI | Unified plan và shared `src/quantbt/metrics/reporting/ledger.py` ghép sạch, kể cả plan đang sửa của Q121. `reduce_ledger`, signed PnL, official outcome population, NAV/flow/FX và RI campaign/attribution cần kiểm bằng test dù hunks ghép sạch. Q121 chốt reducer, RI chốt reader và lineage. |
| Q121 ↔ OMA | 23 file cùng thay đổi từ merge base, kể cả unified plan. Plan ghép sạch. Ba hunk ở các source đã commit, liệt kê bên dưới. Q121 chốt recorded/imported actions, native transport, wire, holds và restore. OMA chốt opt-in STP/slots, package eligibility và oracle. |
| RI ↔ OMA | Một hunk append ở unified plan và một hunk guide ở `.gitattributes`. Dry-run ghép Q121+RI rồi nối block OMA giữ cả hai guide attributes và 368 anchor duy nhất tại checkpoint trước bàn giao. Cùng dùng official signed facts và population. OMA seal profile và receipt, RI xác nhận cutoff/APF readback trên đúng artifact. |

| Source có hunk | Hợp đồng cần giữ khi resolve | Rerun trên ứng viên đã ghép |
| --- | --- | --- |
| `rust/crates/quantbt-engine/src/orders/execution_v1/types.rs` | `OrderActionV1` có các biến thể recorded/imported của Q121 và `ConfigureSyntheticDepthStp`, `ConfigureCampaignEntrySlots`, `ConfigurePackagesBudgeted` của OMA. Kiểm thứ tự discriminant theo định dạng thực, action/setup ID, checkpoint labels và dispatch hai nhánh. | Native current/predecessor restore, delayed cash/lot corrections, capability refusal, STP/slots và package cash cap. |
| `src/quantbt/core/order_execution.py` | `OrderExecutionBundle` phải giữ cả `OrderExecutionRecordedCorrectionBatchV1` và `SyntheticDepthStpBundleV1` qua validation và lowering hiện hành. | Public order ingress với cả hai tính năng, invalid/mixed request và default-off. |
| `src/quantbt/core/financial_transport.py` | Giữ `RECORDED_CORRECTION_BATCH_CAPABILITY` và các carrier `PackageExecutionBundleV2/V3`, kể cả khi cùng xuất hiện. Kiểm khai capability ở Python và Rust, lowering, booking/availability/receive clocks và refusal có kiểu. | Exact core/native, cặp predecessor, recorded correction với package opt-ins và bảo toàn order/reserve khi admission từ chối. |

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

Trước shared edit, đồng bộ nền hoặc commit, người thực hiện đọc Git và
handoff hiện hành của cả ba worktree. Ghi `head / merge base / dirty paths /
file + symbol + contract / owner / integration order / affected tests /
receipts / unresolved` trong unified plan hoặc phase report. Đối chiếu
scope giữa hai owner và giữ phần giao chờ khi chưa chốt. Tiếp tục phần
độc lập đã duyệt.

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

Quy tắc check chéo đã có trong AGENTS của RI và approval plan OMA.
Trong phase report kế tiếp của mỗi owner, đối chiếu checkpoint này
với Git hiện hành và ghi xác nhận phần giao. Bản handoff này ghi
kết quả preview đọc từ cả ba worktree và thứ tự đề xuất. Quyết định
resolve runtime cần xác nhận Q121 và OMA trước khi ghi source tích hợp.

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

Đọc bản handoff từ bất kỳ worktree nào qua
`git show feat/regime-intelligence-v1.2:upgrade/QUANTBT_PARALLEL_OMA_HANDOFF_V1_2_VI.md`.
Làm mới checkpoint khi HEAD hoặc hunk liên quan đổi.

## 6. Prompt dán vào session OMA

> Bạn tiếp nhận QuantBT OMA Institutional Exchange Simulation V1.2
> (`QBT-OMA-UPGRADE-V1.2`). Đọc guide tôi gửi và handoff
> `/root/bobby/pool_alpha/quantbt/upgrade/local/ri-v1.2/upgrade/QUANTBT_PARALLEL_OMA_HANDOFF_V1_2_VI.md`.
> So digest và revision với guide đã track. Đọc AGENTS, cleanup,
> cả ba bản `upgrade/implement.md`, receipt và commit messages.
>
> Với guide cùng scope, tiếp tục trên `feat/oma-institutional-simulation-v1.2`
> tại `/root/bobby/pool_alpha/quantbt/upgrade/local/oma-v1.2` sau khi nhận
> quyền ghi và inventory phần đang dở. Checkpoint lúc bàn giao là
> `7b971c5e8c5e7af53ba9b5b53679367c11a0eb53`. Đọc HEAD live và xác nhận
> các commit sau checkpoint với owner. OMA-09–11 dùng Q121 /112
> `320cc4a80213502a13287531f893ad76754d2fe2`. OMA-12 dùng lane
> Q121 /122 `fd80034017df2cdc9c6a6cc721689429118810aa` + RI
> `4f4d388dcc82ff0a90e4db7eee3ebb6e8fdff5c5` theo approval package.
> Nếu tôi xác nhận một upgrade độc lập mới, trình scope, owner, test và
> rollback để ghim Q121 /128 `102d9ca83092a3ccbfe94d9af09297339c5656de`
> rồi tạo worktree riêng. Mọi thay đổi pin OMA đang duyệt cần quyết định riêng.
>
> Đọc `#oma-09-12-completion-goal`, `#oma-11`, `#oma-12`, các closeout
> OMA-09/10 và `docs/upgrades/oma/oma-11-report.md`. Tiếp tục OMA-11 với
> capability matrix theo route, population và RI binding theo quyền/cutoff.
> Dùng receipt installed đã chốt cho phần scope tương ứng. Sau exit OMA-11,
> kiểm entry OMA-12, exact lane, reviewer và quyền dữ liệu trước khi chạy.
> Trước mỗi phase ghi requirement → route →
> file/symbol → owner → clock/capability → evidence/gap → test/exit.
> Dùng disk budget, inventory và cleanup receipt. Commit mỗi phase và
> báo cáo nghiệm thu, debt, gap, owner và phê duyệt còn lại.
>
> Áp dụng giao thức §5 trước shared edit, đổi nền hoặc commit. Q121
> sở hữu execution/account, OMA sở hữu policy và oracle, RI sở hữu
> consumer và cutoff. Giữ SDK stable, BAR1M opt-in, 16 phase Q121, 12 track RI và
> 12 track OMA. Reuse matcher, ledger, scheduler, risk và outcome producer.
> Khi guide lệch source, ghi thực tế và đề xuất binding phù hợp mục tiêu.
> Phạm vi là offline simulation. Nền mới, dữ liệu ngoài grant, CI, merge
> và phát hành có quyết định riêng.
