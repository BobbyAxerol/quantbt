# Bàn giao song song QuantBT Q121, RI và OMA V1.2

Checkpoint Git ngày 01/12/2026 UTC. Bảng ghim source đã đối chiếu khi
lập bàn giao. Khi tiếp nhận, kiểm lại HEAD, phần đang sửa, quyền ghi
và các quyết định đổi pin với owner.

Nghiệm thu RI bổ sung trên Q121 **/136** `b6454b9` gồm bộ ghép
`a7b995c02149`, 285 ca mỗi vai trò và 40 cặp core/native. Q121 chốt
working-order handoff cho ordinary modeled spot/linear. OMA tiếp tục
dùng các pin nghiệm thu riêng ở bảng dưới. [Owner /136](../docs/upgrades/ri/ri-full-closure-p01-handoff-modeled-working-orders-136.md) ·
[Installed /136](../docs/upgrades/ri/ri-full-closure-p12-installed-modeled-working-orders-136.md) ·
[Custody /136](../docs/upgrades/ri/ri-full-closure-p02-custody-retained-projection-136.md)

## 1. Worktree và lựa chọn nền

| Chương trình | Nhánh và worktree | Checkpoint đã commit |
| --- | --- | --- |
| QuantBT 1.2.1 (Q121) | `feat/v1.2.1-economics-apf` · `/root/bobby/pool_alpha/quantbt` | **/135** `01851b61af0ea7aea6cb41f8bc9b9f43fa1bb281`. Producer đã seal việc chuyển receipt modeled terminal sang native owner khác. [RI xác thực /135](../docs/upgrades/ri/ri-full-closure-p01-handoff-modeled-terminal-owner-receipts-135.md) |
| Regime Intelligence V1.2 (RI) | `feat/regime-intelligence-v1.2` · `/root/bobby/pool_alpha/quantbt/upgrade/local/ri-v1.2` | `ddae4d863780dfb1364c72940a62f40f6c3e39f4` nghiệm thu bản ghép /135. Candidate `60efc360fb4132a7f04af8f508e29276cf226df0` ghim RI tại `90d72b00c8d1035d2f65492237ae4d051ccae029`. [Installed /135](../docs/upgrades/ri/ri-full-closure-p12-installed-modeled-terminal-owner-receipts-135.md) · [Custody /135](../docs/upgrades/ri/ri-full-closure-p02-custody-retained-projection-135.md) |
| OMA Institutional Exchange Simulation V1.2 | `feat/oma-institutional-simulation-v1.2` · `/root/bobby/pool_alpha/quantbt/upgrade/local/oma-v1.2` | `a9d099b9eea09e9c56af508adb09077c790d1ac0` seal operational cleanup. OMA-09–11 có bàn giao local. Lane OMA-12 dùng exact candidate `e1842fa3db298be0bd66700a4f2263d7ae8a71b7`. |

Sau /135, owner Q121 đang sửa phần chuyển working order giữa các
native owner, gồm `WorkingOrderHandoffV1`, `FinancialActionPlanV6`,
`_native_imported_owner_boundary_v13` và `policy_identity`. Trong lần
rà này Q121 có 27 mục working tree. OMA đã commit riêng phần cleanup.
Worktree detached `e1842fa` thuộc custody của candidate OMA-12.

- **Cùng Document ID và phạm vi OMA V1.2.** Mở session mới trên worktree
  OMA hiện có sau khi owner bàn giao quyền ghi. Nếu cần hai owner ghi
  song song và phạm vi mới phụ thuộc mã OMA, đề xuất nhánh
  `feat/oma-institutional-simulation-v1.2-followup` tại
  `upgrade/local/oma-v1.2-followup`, base `a9d099b9eea09e9c56af508adb09077c790d1ac0`,
  cùng danh sách phần việc mỗi owner giữ.
- **Nền nghiệm thu đã duyệt của OMA.** OMA-09–11 ghim Q121 **/112**
  `320cc4a80213502a13287531f893ad76754d2fe2`. Lane OMA-12 ghim Q121
  **/122** `fd80034017df2cdc9c6a6cc721689429118810aa` và RI
  `4f4d388dcc82ff0a90e4db7eee3ebb6e8fdff5c5`. Mọi đổi pin cần xét diff,
  owner, test chịu ảnh hưởng và rollback trước khi xin duyệt.
- **Nền producer cho upgrade độc lập mới.** Đề xuất Q121 **/135**
  `01851b61af0ea7aea6cb41f8bc9b9f43fa1bb281`, sau khi maintainer
  xác nhận SHA, nhánh, worktree và phạm vi. /135 có producer
  receipt/restore đã kiểm và chứa lịch sử Q121 /112, /122, /133 và
  /134. Các commit riêng của OMA cần được kê khai nếu scope mới phụ
  thuộc chúng. Sau khi duyệt, dùng
  `git worktree add -b <nhánh-mới> <worktree-mới> <SHA-đã-duyệt>`.

Merge base Q121–OMA là `320cc4a80213502a13287531f893ad76754d2fe2`.
Merge base RI với mỗi nhánh kia là
`353fa519fdd9aaa49270c758d783a00d9a39d949`. Dùng merge base để tìm
phần giao. Tái kiểm cần đúng source, core, native, profile và receipt.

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
| [1](implement.md#ri-full-closure-p01) | RI-01/12. Source binding, requirement map và `ebd551c` xác thực handoff /135, 638 ca installed của producer gồm 20 ca depth kế thừa. [§11](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s11) | Originals A01/A04/A06 và `INT-02`, `V11-01` trên ứng viên cuối. |
| [2](implement.md#ri-full-closure-p02) | RI-02/12. Index producer-wide /124 có 542.396 mục. `8698931` xác thực projection RI /135 có 543.657 mục. [§2](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s02) | Q121 seal index producer-wide /125 trở đi. Custodian đối chiếu 15.988 path thiếu và 3 path đã đổi. |
| [3](implement.md#ri-full-closure-p03) | RI-02/03. Preflight, cutoff, tape bất biến, provider và forecast theo scope. `0aea6d2` giới hạn byte checkpoint, giữ canonical bytes và cold resume. [§3](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s03) | `TAG-08` disabled theo phạm vi, kiểm clock/causality/retention trên ứng viên cuối. |
| [4](implement.md#ri-full-closure-p04) | RI-04. Attribution, conditional return, episode và canonical flow. `fc80bb2` giữ NAV terminal khi simple return vượt miền số. `4f4d388` phân biệt full withdrawal, overdrawn và thiếu hụt thực do fee. [§4](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s04) | Profile native cash flow, funding và FX rộng hơn. |
| [5](implement.md#ri-full-closure-p05) | RI-05. Exposure, transition, cost, recovery và lát cắt native. `0247021` giữ fill đã nhận khi có cancel biết muộn. `b544d5b` và `1c53923` kiểm modeled hedge, fee, funding và signed cutoff cả sau cold restore. [§5](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s05) | Native account và observer gốc, nối actual fills, terminal population và stale extrema. |
| [6](implement.md#ri-full-closure-p06) | RI-06/07/08. Frozen common bank, geometry, Mode 4 development `ea926ab`, Mode 5 continuous readback `f0280c0`. `90d72b0` nối 72 participant đến native return trên archive đã seal, gồm 12 lần thất bại. [§6](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s06) · [§7](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s07) | Ánh xạ canonical candidate, schema tham số, objective và trial result từ owner WFO. Còn label theo cutoff, actual policy rộng hơn và độ bất định của refit nhiều block. |
| [7](implement.md#ri-full-closure-p07) | RI-09/10. APF context và kế hoạch causal allocation. `4e6bb28` kiểm đơn vị khi so economics. [§8](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s08) | RI-10 `PLAN_ONLY`. Cặp slot/policy cùng vốn, kỳ hạn và chi phí, `INT-09` mixed cadence và `ALC-05` no-midboarding. |
| [8](implement.md#ri-full-closure-p08) | RI-07/08/10. Ba đề xuất development cho sizing, same-capital slot và reactive. [§7](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s07) | Chốt run ID, artifact, output cap và quyền cho từng replay, optimizer hoặc workload mới sau khi rà archive. |
| [9](implement.md#ri-full-closure-p09) | RI-03/06/08/12. Bounded input, catalog, reducer và forecast. `3c6f3fa` đo parsed-memory trên /120, `03c82d0` kiểm byte admission trên installed /122. [§10](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s10) | Portable continuation, catalog ambiguity, input/output rộng hơn, matched public Mode 1/4/5 và reactive/native. |
| [10](implement.md#ri-full-closure-p10) | RI-11. Quick đã nghiệm thu cho profile một tài khoản. Research dossier, Python/CLI và sáu handoff pilot theo scope. `533f47c` giới hạn publication trong thư mục có quyền. [§9](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s09) | Actual outcomes, bảy interaction dispositions và nghiệm thu scientific usability độc lập. |
| [11](implement.md#ri-full-closure-p11) | RI-F. Protocol đóng băng, tập dượt local, `cd65e5c` bảo toàn ledger qua authorization và booking. **0 lần xem, 0 lần đọc outcome độc lập.** [§7](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s07) | 10 binding, custodian, grant, operator, reviewer độc lập và duyệt một lần xem. |
| [12](implement.md#ri-full-closure-p12) | RI-12. `ddae4d8` nghiệm thu /135 trên source, direct wheel và wheel dựng từ sdist, 281 ca mỗi vai trò và 38 cặp ingress core/native. `70ceeac` và `6dd6816` xác thực các lát cắt BAR1M, QuantBT comparator, cash cutoff và expiry OMA /122. [§12](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s12) · [§13](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s13) | Q121 còn adoption guard cho thành phần expiry. Ma trận RI /135 ghi 114 bare request được nhận khi thiếu authority. Còn candidate cuối, 29 signoff và phê duyệt CI, merge, phát hành. |

Register Step 58 /136 có 216 yêu cầu, 281 receipts và 2.661 đối chiếu.
Có 29 signoff phát hành còn mở. Trong 216 hàng, 210 có bằng chứng theo phạm vi, sáu hàng
`NOT_ESTABLISHED` là `TAG-08`, `ALC-05`, `INT-02`, `INT-09`,
`V11-01`, `V11-16`. `ACC-03`, `FWD-04` và `V11-27/28/30`
có lát cắt local và còn gate đầy đủ. Thứ tự đóng là originals và custody,
từng workload thật cần chạy, usability và RI-F, rồi candidate và artifact
cuối. Plan có [đề xuất 5 phase, 22 bước theo owner](implement.md#ri-owner-closure-22).
Phần độc lập đủ điều kiện tiếp tục trong goal đã duyệt.
[Step 58](../docs/upgrades/ri/ri-full-closure-p12-review-register-136-modeled-working-orders.json) ·
[Projection custody](../docs/upgrades/ri/ri-full-closure-p02-custody-retained-projection-135.json) ·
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
| [01–07](implement.md#q121-phase-map) · Rust/FFI, ledger, funding, product, margin | `9141dd8` kiểm target-WFO FFI, prefix và snapshot ownership. `ec558ea` dùng một giao dịch native cho nhiều correction roots. `66e1ba2` kiểm explicit linear expiry, giải phóng hold và phát receipt. | Cost review FFI Phase 03, profile margin/FX/hedge và scope tổng quát của account/import/restore. |
| [08–10](implement.md#q121-08) · Orderbook, TIF, liquidity và khớp lệnh | `90a58b5` nối atomic depth fill. `110a7fc` sửa frontier/thứ tự fill, `9ebc46e` kiểm freshness và quote FOK, `ea03f7a` tách match và receive clocks của IOC/FOK. Phase 08–10 đã có scoped local disposition. | Queue/latency và hiệu chỉnh venue, partial/async, algo và depth/risk ngoài tuple đã kiểm. |
| [11–12](implement.md#q121-11) · Arb package, spread, RFQ, hedge | `ce4068a` harden Arb package, `6f67fa3` giữ FFI capacity holds, `14b4760` kiểm exact wheel/FFI, `7ff1fe9` nối official outcome với native spot conversion. | Từng family/profile, shared liquidity, hedge/margin và external spread/RFQ theo bằng chứng của owner. |
| [13–15](implement.md#q121-13) · APF, WFO, metrics và public routes | `7b45d1e` nối native actual outcomes vào official metrics, `ac2bbc1` kiểm accounting/matching ở intrabar, conditional, portfolio và margin, `7b10c5e` giữ signed PnL/cost, `1bbbcbf` sửa opening cash tại inclusive cut. Phase 15 có scoped disposition được chấp nhận. | 27 so sánh cost inconclusive, whole public WFO work và matched performance R05. |
| [16](implement.md#q121-16) · Installed, independent acceptance và handoff | /129 `a85dfe0` giữ expiry claim correction qua detached V6. /130 `a886322` giữ business response frontier qua restore. /131 `cb51755` và /132 `130087e` giữ clocks của maintenance IOC và amend. /133 `17e224f` chốt action từ client receipt gốc. /134 `a081c8a` nối spot FX với receipt. /135 `01851b6` chuyển terminal receipt qua native owner mới. | Q121-16.7/16.8 còn mở cho acceptance chung. Cần working order handoff, general outcome/durable restore, native margin và partial/async/FX/hedge rộng hơn, combined workload, custody, migration và quyết định delivery. Modeled action/FX và việc xét adoption guard expiry thuộc owner Q121. |

Q121-16 có bàn giao local được nghiệm thu theo scope. Plan Q121 giữ
16.1–16.6 ở các disposition local và giới hạn tương ứng. 16.7 giữ
telemetry carry, full public WFO/reactive và matched performance. 16.8
giữ Packet B, final-source matrix và remote gate. Xem bản Q121 trực tiếp.

```bash
git show 01851b6:upgrade/implement.md
git show 01851b6:docs/upgrades/q121-16/CURRENT_ACCEPTANCE_STATUS.md
git show 01851b6:docs/upgrades/q121-16/MODELED_TERMINAL_HANDOFF_REPORT.md
```

Handoff /135 có 18 ca tập trung, 638 ca installed, bốn cold restore
và 1.095 ca Rust pass với 12 ignored. Hai core wheel khớp byte. Cash
spot của Alpha đã settle ở 25, còn hai receipt đến ở 26 và 28. Native
owner kế tiếp giữ lịch sử và báo receipt theo clock gốc, với zero fill
mới. RI xác thực 161 mục trong seal của producer. Index producer-wide
dừng ở /124. [RI xác thực /135](../docs/upgrades/ri/ri-full-closure-p01-handoff-modeled-terminal-owner-receipts-135.md)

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
| OMA-12 bổ sung | `62c44d8` kiểm hedge/funding/cancel qua cold restore. `15fe0cc` kiểm partial GTC qua đổi tick/minimum lots và clock nhận cancel. `faaab48` kiểm 145 ca mỗi vai trò trên frozen issue export. Evidence giữ scope modeled và exact artifact tương ứng. |
| Resource recovery | `8404d47` audit cleanup của goal `oma-09-12-completion-and-resource-recovery`. `87d2c52` thu hồi constants cache, kiểm 4.292 file cần giữ và ghi 13 preimage lịch sử chưa xác thực. `a9d099b` seal operational cleanup. Worktree detached giữ exact candidate `e1842fa` vẫn thuộc custody của OMA. |

Trong worktree OMA, đọc `upgrade/implement.md#oma-09-12-completion-goal`,
`#oma-11` và `#oma-12` cùng `docs/upgrades/oma/oma-12-report.md`,
`oma-12-acceptance-register.json`, `oma-12-mode4-cold-cost.json` và
`oma-09-12-resource-recovery-followup.json` trong cùng thư mục report. §16
của guide dẫn 84 work packages, §17 lập danh mục 188 yêu cầu. Còn
originals và venue profile, exact slots/package/settlement, BAR1M đầy đủ,
whole-WFO đại diện, Nautilus differential, independent review và delivery.
Chọn mục còn mở cùng owner theo register rồi giữ đúng tuple đã duyệt.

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
| Q121 ↔ OMA | Plan ghép sạch. Dry-run từ merge base ghi 10 hunk xung đột ở tám file source, kể cả khi đưa phần working tree đã rà vào phép thử. `/135` và phần working-order của Q121 giao với OMA qua `FinancialActionPlanV6`, receipt scope, transport, checkpoint và `policy_identity`. Q121 chốt authority, booking và restore. OMA chốt opt-in STP/slots, package eligibility và oracle. RI/Metrics kiểm signed facts theo cutoff. |
| RI ↔ OMA | Một hunk append ở unified plan và một hunk guide ở `.gitattributes`. Dry-run ghép Q121+RI rồi nối block OMA giữ cả hai guide attributes và toàn bộ anchor không trùng. Cùng dùng official signed facts và population. OMA seal profile và receipt, RI xác nhận cutoff/APF readback trên đúng artifact. |

| Source có hunk | Hợp đồng cần giữ khi resolve | Rerun trên ứng viên đã ghép |
| --- | --- | --- |
| `rust/crates/quantbt-engine/src/orders/execution_v1/types.rs` | `OrderActionV1` có các biến thể recorded/imported của Q121 và `ConfigureSyntheticDepthStp`, `ConfigureCampaignEntrySlots`, `ConfigurePackagesBudgeted` của OMA. Kiểm thứ tự discriminant theo định dạng thực, action/setup ID, checkpoint labels và dispatch hai nhánh. | Native current/predecessor restore, delayed cash/lot corrections, capability refusal, STP/slots và package cash cap. |
| `src/quantbt/core/order_execution.py` | `OrderExecutionBundle` phải giữ cả `OrderExecutionRecordedCorrectionBatchV1` và `SyntheticDepthStpBundleV1` qua validation và lowering hiện hành. | Public order ingress với cả hai tính năng, invalid/mixed request và default-off. |
| `src/quantbt/core/financial_transport.py` | Giữ `RECORDED_CORRECTION_BATCH_CAPABILITY` và các carrier `PackageExecutionBundleV2/V3`, kể cả khi cùng xuất hiện. Kiểm khai capability ở Python và Rust, lowering, booking/availability/receive clocks và refusal có kiểu. | Exact core/native, cặp predecessor, recorded correction với package opt-ins và bảo toàn order/reserve khi admission từ chối. |
| `rust/crates/quantbt-engine/src/account/carry/orders/risk/maintenance.rs` · hai hunk | Q121 sở hữu mandate và admission/response clocks. OMA sở hữu modeled inputs, funded partial-close, deficit và signed money scope. Giữ cả đường lấy maintenance authority và recheck tại effect. | Isolated và pooled cross, delayed acknowledgement với healthy/recovered risk, partial/deficit/no-fill, restore sau effect trước receipt, RI/APF signed readback. |
| `account/carry/orders/business.rs`, `orders/execution_v1/business.rs` và `src/quantbt/core/order_business.py` · bốn hunk | Q121 sở hữu typed amend, outcomes, command/revision ID và effect/receipt clocks đã seal /132. OMA giữ typed refusal, package/risk witnesses và SDK opt-in. | Amendment accept/reject/rate-limit, holds/revisions, capability và checkpoint refusal, OMA partial-close, RI capture/cutoff. |
| `rust/native_event/src/feedback_financial/stream.rs::policy_identity` | Giữ identity của source và scope OMA cùng capability/receipt identity /135 của Q121. Đối chiếu `WorkingOrderHandoffV1`, receipt frontier và carrier Python dù nằm ở file khác. Q121 chốt codec và restore. OMA và RI xác nhận profile và output. | Checkpoint current/predecessor, opt-in/default, late receipt, same-owner và distinct-owner, foreign-root, working order, seeded resume và RI/APF signed cutoff. |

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

Quy tắc check chéo nằm trong AGENTS của RI và approval plan OMA.
OMA đã ghi `OrderBusinessResponsePlan`, `required_order_capabilities`
và `policy_identity`. Q121 đã ghi ownership ở `#q121-phase-map`.
Owner Q121 cần xác nhận checkpoint handoff này ở lần đối chiếu kế tiếp.
Khi bàn giao, mỗi owner xác nhận checkpoint, phạm vi và thứ tự tích hợp
trong phase report của chính nhánh mình.
Mỗi owner đọc bản handoff mới nhất rồi ghi vào phase report checkpoint
đã rà, contract overlap, bên sở hữu, thứ tự và kết quả rerun sau đồng
bộ. Tra requirement ID, route, symbol và test receipt trên cả ba
plan trước khi nhận việc. Mỗi thay đổi dùng chung có một owner chỉnh
source và một nơi nghiệm thu canonical. Phía consumer dẫn receipt đó và
bổ sung kiểm tra riêng cho tác động lên route của mình. Bản bàn giao ghi preview
đọc từ cả ba worktree. Những hunk source vẫn chờ owner chốt resolve
trên lane tích hợp được duyệt.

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
> `a9d099b9eea09e9c56af508adb09077c790d1ac0`. Đọc HEAD hiện tại và
> inventory thay đổi mới. Giữ pin OMA-09–11 Q121 /112
> `320cc4a80213502a13287531f893ad76754d2fe2`. Lane OMA-12 ghim
> Q121 /122 `fd80034017df2cdc9c6a6cc721689429118810aa`, RI
> `4f4d388dcc82ff0a90e4db7eee3ebb6e8fdff5c5` và exact candidate
> `e1842fa3db298be0bd66700a4f2263d7ae8a71b7`.
>
> Nếu tôi xác nhận một upgrade độc lập dùng chung producer, đề xuất
> Q121 /135 `01851b61af0ea7aea6cb41f8bc9b9f43fa1bb281` làm base,
> cùng tên nhánh, worktree riêng, scope và owners. Nếu tôi cần hai
> owner OMA cùng viết và phần mới cần mã OMA, trình
> `feat/oma-institutional-simulation-v1.2-followup` tại
> `upgrade/local/oma-v1.2-followup` từ checkpoint OMA đã bàn giao,
> cùng diff và phân công scope. Sau phê duyệt,
> tạo worktree riêng bằng `git worktree add -b <nhánh> <worktree> <SHA-đã-duyệt>`.
> Mọi đổi pin của lane OMA-12 cần review riêng và rollback.
>
> Đọc `#oma-09-12-completion-goal`, `#oma-12` và
> `docs/upgrades/oma/oma-12-acceptance-register.json`. Bắt đầu bằng
> rà exact tuple và 10 nhóm gate, xác nhận profile, quyền, reviewer
> và closing test với owner. Lập bước kế tiếp từ phần chưa có proof,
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
> trước khi tạo nhánh hoặc sửa vùng dùng chung.
