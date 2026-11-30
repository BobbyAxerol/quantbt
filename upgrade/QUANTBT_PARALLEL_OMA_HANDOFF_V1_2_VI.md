# Bàn giao song song QuantBT Q121, RI và OMA V1.2

Snapshot Git ngày 30/11/2026 UTC. Mỗi session đọc lại HEAD, thay đổi
đang làm và báo cáo của cả ba worktree trước khi sửa hợp đồng chung,
đồng bộ nền hoặc commit. Các SHA dưới đây ghim phạm vi đã đối chiếu.

## 1. Worktree và điểm vào session

| Chương trình | Nhánh và worktree | Checkpoint trước commit bàn giao |
| --- | --- | --- |
| QuantBT 1.2.1 (Q121) | `feat/v1.2.1-economics-apf` · `/root/bobby/pool_alpha/quantbt` | Producer đã chốt **/117** `377d983edab31eb91224482aa291f88c70f9166e`. Worktree có /118 đang làm, gồm Rust/Python, fixture, tài liệu và hunk trong unified plan. |
| Regime Intelligence V1.2 (RI) | `feat/regime-intelligence-v1.2` · `/root/bobby/pool_alpha/quantbt/upgrade/local/ri-v1.2` | **`5bb9d85d9eb1e1ff82f24072c83f5b1e6d8936c4`**, sạch lúc lấy snapshot. Candidate ghép với Q121 /117 là `d5c39a60d661f677069634f5eefc748121e1c8d6`, lưu dưới dạng Git pack trong receipt [Installed /117](../docs/upgrades/ri/ri-full-closure-p12-installed-bridge-units-117.json). |
| OMA Institutional Exchange Simulation V1.2 | `feat/oma-institutional-simulation-v1.2` · `/root/bobby/pool_alpha/quantbt/upgrade/local/oma-v1.2` | **`867e8c6a9484adbffcb99d82d4cfc7f2d57a4801`**, sạch lúc lấy snapshot. Foundation OMA-02–05 đã chốt trên producer Q121 **/112** `320cc4a80213502a13287531f893ad76754d2fe2`, qua merge `6fd4dfe`. |

- **Session mới để tiếp tục cùng guide OMA:** nhận bàn giao quyền ghi và
  dùng worktree OMA hiện có. Nếu cần một nhánh hoặc worktree riêng để chuyển
  người phụ trách, tạo từ SHA OMA `867e8c6a9484adbffcb99d82d4cfc7f2d57a4801`
  hoặc terminal OMA mới được maintainer chỉ định, để giữ kết quả OMA-01–05.
- **Nhánh mới cho phạm vi độc lập dùng producer Q121:** đề xuất Q121 **/117**
  `377d983edab31eb91224482aa291f88c70f9166e` làm SHA ứng viên. Để dùng
  producer mới hơn, kiểm commit, báo cáo, exit custody, artifact và các
  consumer chịu ảnh hưởng rồi xin maintainer chốt exact base. Làm việc
  trong worktree riêng từ SHA đã duyệt. Phương án này dành cho phạm vi
  độc lập hoặc chỉ review tác động, còn OMA-06 kế thừa Foundation trên OMA.
- **Đồng bộ OMA hiện tại từ /112:** là quyết định riêng. Tách ảnh hưởng
  /113–/117 (và successor nếu được chỉ định) lên reserve, lifecycle/expiry,
  claim, FX, transport và checkpoint. Giữ baseline /112 để so sánh. Worktree
  detached `upgrade/local/q121-16-7-owner-followup` phục vụ riêng Q121-16.7.

Merge base Git Q121–OMA là `320cc4a80213502a13287531f893ad76754d2fe2`.
RI với mỗi nhánh kia có merge base `353fa519fdd9aaa49270c758d783a00d9a39d949`.
Receipt RI ghép /117 xác định producer được kiểm cùng RI, còn merge base
dùng để xác định phạm vi diff giữa các nhánh.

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
| [1](implement.md#ri-full-closure-p01) | RI-01/12. `8367c51` gắn thao tác guide và acceptance với source. `664b223` xác thực Q121 /117 và sản phẩm bàn giao. [Tracks](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s11) | Gắn binding với ứng viên cuối và producer mới đã chốt. Cần originals A01/A04/A06, `INT-02`, `V11-01`. |
| [2](implement.md#ri-full-closure-p02) | RI-02/12. `539e68f` kiểm 541.354 mục custody qua /117. [§2](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s02) | Custodian cần xử lý 15.988 đường dẫn thiếu và ba đường dẫn đã đổi. |
| [3](implement.md#ri-full-closure-p03) | RI-02/03. Preflight, cutoff, tape bất biến, provider và forecast theo scope. [§3](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s03) | `TAG-08` giữ disabled. Kiểm lại clock, causality và retention trên ứng viên cuối. |
| [4](implement.md#ri-full-closure-p04) | RI-04. Attribution, conditional returns, episode và profile flow/FX đã ghim. `2247cf9` kiểm đúng thứ tự các chặng kinh tế. [§4](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s04) | Quyền và bằng chứng cho profile native cash flow, funding và FX rộng hơn. |
| [5](implement.md#ri-full-closure-p05) | RI-05. Exposure, transition, cost, recovery và lát cắt native. `0247021` giữ fill đã nhận khi có cancel biết muộn. [§5](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s05) | Native account và observer gốc, join với actual fill, terminal population và stale extrema. |
| [6](implement.md#ri-full-closure-p06) | RI-06/07/08. Frozen common bank, geometry, Mode 4 development `ea926ab`, Mode 5 continuous readback `f0280c0` và cross-fit synthetic `3a587e1`. [§6–7](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s06) | Ánh xạ capture → request → trial → result, labels theo cutoff, policy thực tế rộng hơn, refit có nguồn và độ bất định nhiều khối. |
| [7](implement.md#ri-full-closure-p07) | RI-09/10. APF theo context và kế hoạch causal allocation có gate bằng chứng. `4e6bb28` giữ source row và bỏ phép trừ khi đơn vị không tương thích. [§8](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s08) | RI-10 `PLAN_ONLY`. Cần cặp slot/policy cùng vốn, kỳ hạn và chi phí, multi-timeframe `INT-09` và no-midboarding `ALC-05`. |
| [8](implement.md#ri-full-closure-p08) | RI-07/08/10. Ba development workload có đề xuất phạm vi. [§7–8](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s07) | Ghim archive, run ID, artifact, output cap và quyền cho từng replay hoặc optimizer cần chạy. |
| [9](implement.md#ri-full-closure-p09) | RI-03/06/08/12. Kiểm giới hạn input, frozen reducer, catalog và forecast. Có common panel /80 và kiểm runtime theo scope. [§10](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s10) | Portable continuation và matched workload Mode 1/4/5, reactive và native với output đầy đủ. |
| [10](implement.md#ri-full-closure-p10) | RI-11. Quick/Research dossier, Python/CLI và sáu handoff pilot theo scope. `533f47c` giữ publication trong thư mục đã cấp quyền. [§9](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s09) | Actual family/interaction outcomes và nghiệm thu usability độc lập. |
| [11](implement.md#ri-full-closure-p11) | RI-F. Protocol đóng băng, tập dượt local. `cd65e5c` giữ cùng thư mục ledger qua authorization và booking. **0 lần xem, 0 lần đọc outcome độc lập**. [§7](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s07) | Mười binding còn trống. Cần custodian, quyền, operator, reviewer độc lập và duyệt một lần xem. |
| [12](implement.md#ri-full-closure-p12) | RI-12. `59b14e5` có 207 reader cases trên mỗi vai trò source/direct/sdist-derived; 204 admission và 12 predecessor refusal đúng kỳ vọng trên bốn cặp core/native. `5bb9d85` cập nhật Step 58. [§12](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s12) | Q121 xử lý 12 entry component expiry thiếu authority vẫn lọt. RI kiểm lại original gates, ứng viên tích hợp cuối, 29 signoff và các quyết định riêng cho CI, merge, phát hành. |

Register /117 có 216 yêu cầu, 184 receipts và 1.285 đối chiếu literal.
210 hàng có phạm vi bằng chứng; sáu hàng `NOT_ESTABLISHED` gồm `TAG-08`,
`ALC-05`, `INT-02`, `INT-09`, `V11-01`, `V11-16`. Trình tự đóng gồm
bằng chứng gốc và custody, workload còn thiếu được duyệt, usability và RI-F
theo quyền, rồi ứng viên và bộ artifact cuối. Các mục đủ điều kiện ở phase
độc lập tiếp tục theo goal đã duyệt. [Installed /117](../docs/upgrades/ri/ri-full-closure-p12-installed-bridge-units-117.md) ·
[Register](../docs/upgrades/ri/ri-full-closure-p12-review-register-117-units.json) ·
[Custody](../docs/upgrades/ri/ri-full-closure-p02-custody-recovery-inventory-117.json) ·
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
| 16 · Installed artifacts, acceptance và handoff | 16.1–16.6 có disposition local theo scope. /116 `0f3b018` commit grouped record/claim atomic. /117 `377d983` dùng lại exact /116 artifacts, 97 ca mỗi vai trò và bốn fresh restores trong account isolated và pooled cross theo test đã đăng ký. | 16.7/P0–P3 và 16.8 còn mở. /118 đang làm pending claims qua detached V6, settlement và restore. Còn applicability, custody, final manifests, migration, privacy, docs và phê duyệt delivery. |

Đọc unified plan của worktree Q121 ở `#q121-phase-map`,
`#q121-16-7-execution-p0-p3` và `#q121-16-8`. Dùng
`docs/upgrades/q121-16/CURRENT_ACCEPTANCE_STATUS.md`,
`SESSION_HANDOFF_2026_11_24.md` và
`PRODUCT_CLAIM_CORRECTION_FX_REPORT.md` ở commit ghim để kiểm phạm vi /117.
Đọc worktree diff và draft report /118 để review tác động; chỉ nhận bằng
chứng /118 khi có commit và exit custody của owner.

## 4. OMA — Scope, guide và tiến độ

Guide được theo dõi tại worktree OMA trong
`upgrade/QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md`,
Document ID `QBT-OMA-UPGRADE-V1.2`. SHA-256
`931f1c121a75976f8ae444fa72df8c3f66e2a4b01ffb6e33674aa6a9d431b12e`.
Đọc §16 (12 track, W1–W7, 84 logical packages), §17 (acceptance) và mục
`#oma-institutional-exchange-simulation-v12` trong unified plan OMA.
OMA-01 chốt source binding và named offline runtime trên Q121 /111.
Receipt `docs/upgrades/oma/oma-02-05-foundation-closeout.json` chốt bốn
phase Foundation trên /112, với **1.417 ca đạt ở mỗi vai trò** source,
direct wheel và core wheel dựng từ sdist, dùng ELF /112.

| Track | Phạm vi chốt hoặc bước kế |
| --- | --- |
| OMA-01 | Scope freeze, public-route/source binding, logged prerequisites và owner cho các gate ngoài phạm vi. |
| OMA-02–05 | Venue policy và clock, resource và fixed-fact valuation, ordinary margin và admission, projected/reachable portfolio risk. Đã chốt theo scope synthetic; exact venue và account authority vẫn có gate riêng. |
| OMA-06 | **Phase đề xuất kế tiếp**, đang chờ duyệt W1–W7. Trigger → child normalization/admission → match → posting → feedback, mỗi chặng có clock và failure/retry riêng. Unified plan đề xuất /112, fixture synthetic, 5 giờ, một worker, 2 GiB test RSS, 4 GiB offline build RSS, 1 GiB scratch, 128 MiB retained, 5 GiB free reserve. Base khác cần chốt riêng. |
| OMA-07–12 | Đang chờ từng phase. Matching và market constraints; bracket/grid/slot; shared portfolio/multi-leg; liquidation và terminal; SDK/telemetry; nghiệm thu tích hợp. Original Dynamic Grid D0 thuộc OMA-08. Nautilus differential theo common contract thuộc OMA-12. |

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
| Q121 /117 ↔ RI `5bb9d85` | Unified plan ghép sạch, kể cả hunk /118 đang làm ở Q121. `src/quantbt/metrics/reporting/ledger.py` ghép sạch về mặt Git và cần đối chiếu hợp đồng. |
| Q121 /117 ↔ OMA `867e8c6` | Unified plan ghép sạch, kể cả hunk /118. Giao nhau qua hợp đồng account resource, actual corrections, checkpoint, capability và receipt. |
| RI `5bb9d85` ↔ OMA `867e8c6` | Một hunk append trong unified plan và một hunk guide trong `.gitattributes`. Đã thử ghép theo section, kiểm anchors và giữ cả hai attribute cùng SHA guide. Shared ledger ghép sạch về mặt Git. |

| Hợp đồng giao nhau | Chủ sở hữu và kiểm chứng khi tích hợp |
| --- | --- |
| `reduce_ledger`, ký hiệu signed PnL, outcome population, `capital_boundaries`, `reduce_unit_path`, carry-in, NAV, cashflow và FX | Q121 chốt reducer và account facts. RI có thêm `retain_campaign_economics`; RI giữ attribution, APF và dossier. OMA kiểm projection `fixed_fact_valuation` và oracle. Kiểm actual population, signed totals, inclusive clocks, flow/FX lineage và parity Python/Numba. |
| `NativeFinancialStreamSessionV2`, recorded correction, event `expiry_retire_orders_v1`, imported V6, native transport/FFI và restore | Q121 chốt capability và atomic journal. OMA kiểm applicability, predecessor refusal và restore trong scope. RI kiểm descriptor, lineage, clocks và readback. Giữ riêng market match, client receipt, product expiry và opportunity expiry. Cảnh báo component expiry của RI vẫn mở với Q121. |
| Margin, resource, reserve, hedge, Arb package, slot và terminal | Q121 sở hữu canonical holds, actual fills, ledger và settlement. OMA sở hữu điều kiện thực thi và các oracle; đọc `financial_resource_snapshot` và `financial_portfolio_risk_snapshot`. RI đọc bằng chứng theo quyền/cutoff. Kiểm cùng vốn, kỳ hạn, chi phí và origin population, liquidity usable, obligations và risk trước/sau fill. |
| Venue profiles, BAR1M, public SDK, Mode 4/5, Reactive và publication | OMA sở hữu `VenuePolicyScopeV1`, resolver, minute-data roles và oracle. Q121 cùng endpoint/WFO owners sở hữu route, preparation, schema và scheduler. RI sở hữu consumer và evidence publication. Kiểm default, opt-in, effective/known clocks, missing data, typed refusal, retention và matched cost. |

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
   integration lane đã duyệt. Với unified plan, giữ các block Q121, RI, OMA
   theo anchor, kiểm link và ID trùng. Giữ cả hai guide attributes và bytes
   gốc của guide. Với source, giữ regression của cả hai phía và xác nhận
   hợp đồng với producer owner. Ghép Git sạch chỉ xác nhận ở mức văn bản.
4. Thứ tự cho hợp đồng chung là Q121 chốt producer; OMA và RI ghim cùng
   producer khi được duyệt sync và chạy lại test chịu ảnh hưởng. Khi RI cần
   kết quả OMA, OMA seal profile và receipt trước, RI xác nhận readback trên
   cùng tuple. Khi một thay đổi chưa rõ owner, ghi phần giao và chuyển đúng
   owner trong phase report trước khi có hai bản triển khai.
5. Mỗi phase ghi exit, commit, test/receipt, debt, gap, owner, cleanup và
   phê duyệt tiếp theo. Dùng disk budget, inventory và receipt theo runbook.
   RI có mục parallel trong AGENTS. OMA có gate tương đương trong unified
   plan. Q121 owner ghi xác nhận checkpoint và regression roster vào
   phase report khi handoff producer tác động nhánh khác.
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
> `feat/oma-institutional-simulation-v1.2`. OMA đã chốt OMA-01 trên /111
> và Foundation OMA-02–05 trên /112 ở checkpoint `867e8c6`. Nếu tôi chọn
> worktree mới để chuyển người phụ trách, dùng exact OMA terminal được
> bàn giao làm base để giữ năm phase. Dùng Q121 /117 `377d983` để review
> tác động hoặc làm base đề xuất cho một phạm vi độc lập. Recheck xem có
> producer terminal mới hơn. Sync OMA sang producer khác cần tôi chốt.
>
> Bắt đầu bằng impact review và gói duyệt OMA-06 W1–W7. Ghi exact base,
> scope, fixture, seed/artifact, dependency Q121-03/08/10, affected
> regression, budget, cleanup, exit gate và việc còn thiếu. Khi tôi đã
> duyệt OMA-06 và các dependency đủ điều kiện, triển khai hết phase đã
> duyệt và báo cáo commit, nghiệm thu, debt, gap, owner, phê duyệt sau.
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
