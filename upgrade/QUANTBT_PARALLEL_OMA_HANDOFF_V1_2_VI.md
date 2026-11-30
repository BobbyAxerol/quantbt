# Bàn giao song song QuantBT Q121, RI và OMA V1.2

Snapshot Git ngày 30/11/2026 UTC. Các SHA dưới đây là mốc đã kiểm.
Trước mỗi sửa đổi dùng chung, đồng bộ nền hoặc commit, đọc lại refs,
trạng thái worktree và tài liệu bàn giao của cả ba nhánh theo §5.

## 1. Nhánh, worktree và nền tích hợp

| Chương trình | Nhánh và worktree | Checkpoint đã đối chiếu |
| --- | --- | --- |
| QuantBT 1.2.1 (Q121) | `feat/v1.2.1-economics-apf` · `/root/bobby/pool_alpha/quantbt` | Producer đã chốt `/113` tại `44d21cc1143cae410b1bddd71e90c38fee873440`. Owner đang sửa ingress recorded orders, lifecycle, receipt và transport Python/Rust. Unified plan có một chỉnh sửa local và có một bản RI guide untracked trùng byte với guide đã commit trên RI. |
| Regime Intelligence V1.2 (RI) | `feat/regime-intelligence-v1.2` · `/root/bobby/pool_alpha/quantbt/upgrade/local/ri-v1.2` | Tip trước cập nhật handoff `7dbe9fa3a6fa3a87b21ce720d8c3b5826011e9ca`, sạch. Ứng viên kiểm cài đặt riêng `b73ccfa59df17b17a4060209a8549329e341b85a` ghép RI `533f47c` với Q121 `/112`. |
| OMA Institutional Exchange Simulation V1.2 | `feat/oma-institutional-simulation-v1.2` · `/root/bobby/pool_alpha/quantbt/upgrade/local/oma-v1.2` | Tip `0cf587e7cc9b8622d8100bb14db37da928e8a4fd` ghi baseline PASS trên merge `6fd4dfe` với Q121 `/112`, SHA `320cc4a80213502a13287531f893ad76754d2fe2`. OMA-02 có venue-policy source đang làm. Exit OMA-01 được ghi riêng trên `/111`. |

**Điểm vào session OMA.** Mở worktree OMA hiện có và tiếp tục
`oma-02-05-foundation` từ OMA-02 trên nền `/112` đã đạt.
Đọc admission, receipt và scope đang làm trước khi tiếp quản phase.
Nếu maintainer cần tách một nhánh OMA mới vì phạm vi thực sự khác, đề xuất
producer Q121 đã chốt `/113` tại `44d21cc1143cae410b1bddd71e90c38fee873440`
sau impact review và quyết định chọn base. `/113` là mốc so sánh cho
worktree OMA hiện có. Q121 `/112` là tổ tiên Git chung hiện tại của Q121
và OMA. Tổ tiên RI với mỗi nhánh kia là
`353fa519fdd9aaa49270c758d783a00d9a39d949`. Với RI, đọc receipt của ứng
viên ghép để xác định producer thực sự đã được kiểm. Worktree detached
`upgrade/local/q121-16-7-owner-followup` phục vụ Q121-16.7.

## 2. RI — Mục tiêu, tiến độ và phạm vi còn lại

Goal [`ri-full-closure-12x5`](implement.md#ri-full-closure-12x5) có
12 phase và 60 bước đã duyệt, mỗi phase có checkpoint hoặc exit local.
RI-Q phân rã kinh tế theo regime và tạo Quick dossier. RI-R phân tích
trial đóng băng và tập ứng viên chung. RI-F đánh giá forward và xác
nhận độc lập. RI-P dùng APF để phân tích đóng góp, rủi ro và phương án
phân bổ. RI sở hữu phép nối bằng chứng, cutoff, phép tính và kết luận
phía đọc. Q121 cung cấp facts của execution/account. WFO sở hữu evaluator
và lịch. [Các mốc giao hàng trong RI Guide](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#v12-delivery)

| Phase goal | Lát cắt đã kiểm và mục guide | Việc còn lại |
| --- | --- | --- |
| [1](implement.md#ri-full-closure-p01) | RI-01/12. `762df27` gắn 31 thao tác guide, 40 mục V1.1 và A01–A16 với source `/112`. [Track map](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s11) | Đối chiếu `/113`; cần originals A01/A04/A06 và `INT-02`, `V11-01` trên ứng viên cuối. |
| [2](implement.md#ri-full-closure-p02) | RI-02/12. `2a1ca54` xác minh 540.779 mục custody qua `/112`. [§2](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s02) | Khôi phục hoặc có quyết định của custodian cho 15.988 đường dẫn thiếu và 3 đường dẫn đã đổi. |
| [3](implement.md#ri-full-closure-p03) | RI-02/03. Preflight, cutoff, tape bất biến và provider/forecast theo phạm vi. [§3](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s03) | `TAG-08` giữ disabled. Kiểm lại clock, causality, retention trên ứng viên cuối. |
| [4](implement.md#ri-full-closure-p04) | RI-04. Attribution, conditional returns, episodes và các profile flow/FX đã ghim. [§4](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s04) | Quyền và bằng chứng cho các profile native cash flow, funding, FX rộng hơn. |
| [5](implement.md#ri-full-closure-p05) | RI-05. Exposure, transition, cost, recovery và scoped native transition. [§5](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s05) | Native account/observer gốc, joins với actual fill, terminal population và stale extrema. |
| [6](implement.md#ri-full-closure-p06) | RI-06/07/08. Frozen common bank và geometry, cặp Mode 4 development `ea926ab`, Mode 5 continuous readback `f0280c0`. [§6–7](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s06) | Capture → request → trial → result, label đủ điều kiện theo cutoff, actual policy rộng hơn và độ bất định cross-fit nhiều khối. |
| [7](implement.md#ri-full-closure-p07) | RI-09/10. APF theo context và causal allocation plan có evidence gates. [§8](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s08) | RI-10 `PLAN_ONLY`. Cần cặp slot/policy cùng vốn, kỳ hạn và chi phí, multi-timeframe `INT-09` và no-midboarding `ALC-05`. |
| [8](implement.md#ri-full-closure-p08) | RI-07/08/10. Ba đề xuất development workload đã khoanh phạm vi. [§7–8](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s07) | Chốt archive, run ID, artifact, output cap và quyền cho từng replay hoặc optimizer cần thiết. |
| [9](implement.md#ri-full-closure-p09) | RI-03/06/08/12. Kiểm giới hạn input, frozen reducer, catalog và forecast. `a239f4d` bỏ tính lại cross-fit khi lần xóa nằm ngoài tập train đã mature. [§10](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s10) | Catalog/continuation và matched workload Mode 1/4/5, reactive, native với output đầy đủ. |
| [10](implement.md#ri-full-closure-p10) | RI-11. Quick/Research dossier, Python/CLI, sáu handoff pilot theo phạm vi. `533f47c` ghim ghi publication vào thư mục đã cấp quyền, 27 ca focused PASS. [§9](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s09) | Actual family/interaction outcomes và nghiệm thu usability độc lập. |
| [11](implement.md#ri-full-closure-p11) | RI-F. Protocol đóng băng và đã tập dượt local. `cd65e5c` giữ cùng thư mục ledger qua authorization và booking. **0 lần xem và 0 lần đọc outcome độc lập.** [§7](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s07) | Mười binding holdout, quyền, operator thực và reviewer độc lập trước khi xin duyệt một lần xem. |
| [12](implement.md#ri-full-closure-p12) | RI-12. `7dbe9fa` ghi exact source, direct wheel và sdist-derived wheel: 173 ca mỗi vai trò trên `b73ccfa` và hai wheel trùng SHA-256. [§12–13](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s12) | Cập nhật register với receipt 173 ca. Kiểm phần bị ảnh hưởng trên `/113` và ứng viên cuối. 29 signoff cùng CI, merge và phát hành có quyết định riêng. |

Register đã chốt gần nhất có 216 yêu cầu, 156 receipts và 1.016 đối chiếu
trên tuyến booking `1f68ae7`. Kết quả 173 ca là bằng chứng riêng cho
reader/dossier. Native ingress vẫn gắn với ứng viên `0f603ea` có
receipt riêng trên `/112`. Thứ tự đóng là originals/custody, các
workload cần chạy và đã được duyệt, scientific usability và RI-F theo
quyền, rồi frozen tuple và delivery. [Register](../docs/upgrades/ri/ri-full-closure-p12-review-register-112-booking.md) ·
[Receipt 173 ca](../docs/upgrades/ri/ri-full-closure-p12-publication-generation-112.json) ·
[Guide acceptance](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#v12-acceptance) ·
[Owner gates](implement.md#ri-full-closure-owner-decisions)

## 3. Q121 — Mục tiêu, tiến độ và phạm vi còn lại

Q121 V1.4 giữ 16 phase, 96 work packages và 310 acceptance records.
Mục tiêu là một chuỗi financial execution xuyên suốt từ typed intent,
order/fill và account đến kết quả canonical cho các public routes,
arbitrage nhiều chân, APF và WFO đã khai báo. Guide §33/A–I và §43
định scope và nghiệm thu. Trạng thái ở từng hàng áp dụng cho tuple và
profile đã ghi tại worktree Q121. [Guide §33](QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-33) ·
[Guide §43](QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-43)

| Phạm vi guide | Commit và tiến độ đã kiểm | Việc còn lại |
| --- | --- | --- |
| 01–07 · Typed contracts, Rust/FFI, ledger, funding, product, margin | `9141dd8` kiểm target-WFO FFI, prefix và snapshot ownership. `ec558ea` giảm về một giao dịch native cho nhiều correction roots. | Debt về cost của Q121-03, general account/import/restore và profile margin, FX, hedge. |
| 08–10 · Orderbook, liquidity và matching | `45817ef` kiểm signed depth replenishment, `9ebc46e` kiểm freshness và quote FOK, `ea03f7a` tách clock match/receipt của IOC/FOK. `2627438`, `320cc4a`, `44d21cc` lần lượt chốt grouped actual corrections, tính lại toàn bộ reserve cho grouped working spot và correction đơn lẻ trên working spot reduce-only. | Queue/latency/fidelity theo venue, partial/async rộng hơn và correction có owner package, algorithm, depth hoặc risk. Working changes cần receipt riêng. |
| 11–12 · Arb package, spread, RFQ và hedge | `ce4068a` harden package. `6f67fa3` giữ FFI capacity holds. `14b4760` kiểm exact wheel/FFI. `7ff1fe9` nối outcome package với actual native spot conversion. | Từng family/profile, shared liquidity, atomic admission, hedge/margin và native spread/RFQ theo evidence của owner. |
| 13–15 · APF, WFO, metrics và public routes | `7b45d1e` đưa native actual outcomes vào official metrics. `ac2bbc1` kiểm accounting/matching cross-endpoint gồm intrabar, conditional, portfolio và margin. `7b10c5e` giữ signed PnL/cost. `1bbbcbf` sửa opening cash ở inclusive cut. | Whole public WFO work/metric authority và outcome/restore tổng quát. Phase 15 đã được chấp nhận theo scope, giữ 27 so sánh inconclusive. |
| 16 · Acceptance, packaging và handoff | 16.1–16.6 đã có disposition local theo scope. `/113` ghi 446 ca mỗi vai trò, ba fresh restores được nêu tên và Rust 1.039 engine, 47 product-lifecycle, 8 recorded-order ca đạt. | 16.7/P0–P3 và 16.8 còn mở, gồm whole-work/R05 `INCONCLUSIVE`, applicability các profile, custody, final manifests, migration, privacy, docs và quyết định phát hành. |

Tại worktree Q121, mở `upgrade/implement.md#q121-phase-map`,
`#q121-16-7` và `#q121-16-8`. Đọc `CURRENT_ACCEPTANCE_STATUS.md`,
`SESSION_HANDOFF_2026_11_24.md`, `RECORDED_SINGLE_SPOT_REDUCTION_REPORT.md`
và `CROSS_ENDPOINT_READBACK_REPORT.md` dưới `docs/upgrades/q121-16/`.
Report `/113` giữ bảy lỗi preimage trên `/112`, 14 ca focused đạt trên
successor và lần qualification native đầu thất bại do thứ tự checkpoint labels.
Ba lượt qualification và ba restores ở trên thuộc phạm vi recorded
spot của report đó.

## 4. OMA — Điểm vào session và trạng thái

Guide `QBT-OMA-UPGRADE-V1.2` đã có tại worktree OMA theo
`upgrade/QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md`.
SHA-256 `931f1c121a75976f8ae444fa72df8c3f66e2a4b01ffb6e33674aa6a9d431b12e`.
Mở `upgrade/implement.md#oma-institutional-exchange-simulation-v12`.
Guide §14–15 định SDK và runtime. §16–19 nối 12 OMA track, 84 work
packages và 188 requirement records với các gate. 65 reference probes
giữ provenance riêng.

- `8bd3491` mở worktree từ Q121 `/102`. `ef2424a` hoàn thiện plan.
  `fb61e6a` ghi OMA-01 `COMPLETE_SCOPED_WITH_DEFERRED_EVIDENCE`,
  source merge `c0cafa6` trên Q121 `/111`, 58 ca mỗi vai trò.
  Xem `docs/upgrades/oma/oma-01-report.md#oma-01-111-closeout-result`.
- `62d9261` lập `oma-02-05-foundation` và `6fd4dfe` tích hợp đúng
  producer Q121 `/112`. `0cf587e` ghi gói đã duyệt đang chạy và
  baseline `PASS_SCOPED_112`: 69 ca mỗi vai trò, kiểm predecessor refusal
  và ba cold restores. Xem `docs/upgrades/oma/oma-02-05-foundation-112.json`.
  Gói đi theo thứ tự OMA-02 venue policy theo thời gian, OMA-03
  ledger/resources, OMA-04 ordinary margin/admission và OMA-05
  portfolio margin/reachable risk. OMA-02 đang làm và 03–05 chờ dependency.
  Xem `upgrade/QUANTBT_OMA_02_05_GOAL_APPROVAL_V1_2_VI.md`.
- Ba chuyển giao bằng chứng từ OMA-01 là policy/account-effective
  lịch sử thuộc OMA-02, Dynamic Grid D0 thuộc OMA-08 và differential
  common-contract có source/wheel/license Nautilus thuộc OMA-12.
  OMA-06 trở đi theo gate riêng của plan.

OMA sở hữu đặc tả feasibility và venue profile, fixture và oracle cho
trigger, admission, match, posting và receipt ở clock tương ứng.
Actual fill, reject, missed fill, partial, liquidation, outstanding
debt và failure đi qua engine, matcher, ledger và public SDK hiện có.
BAR1M là opt-in. OKX làm authority cho policy OKX, Binance là profile
thứ hai, NautilusTrader là tham chiếu cho architecture, lifecycle và
differential phần common contract. Gắn tên trong guide với symbol và
route thực tế. Khi khác source, ghi mục tiêu, hành vi quan sát được,
cách reuse hay mở rộng contract, tác động và test. Chuyển quyết định
về economics, defaults hoặc exit criteria cho maintainer khi cần.

## 5. Giao thức phối hợp ba nhánh

| Cặp ở snapshot trên | Kết quả dry-run ba chiều |
| --- | --- |
| Q121 `/113` ↔ RI `7dbe9fa` | `upgrade/implement.md` và `src/quantbt/metrics/reporting/ledger.py` ghép sạch, kể cả hunk local của plan Q121. |
| Q121 `/113` ↔ OMA `0cf587e` | Cùng sửa unified plan. Ghép sạch cả với hunk local của Q121. OMA và Q121 giao hợp đồng live reserve, correction, capability, checkpoint và receipt. |
| RI `7dbe9fa` ↔ OMA `0cf587e` | Ledger ghép sạch. Một hunk append trong unified plan và một hunk trong `.gitattributes`. Ghép thử theo section giữ nguyên phần OMA và xác nhận tám marker chính mỗi marker xuất hiện một lần, cùng hai attribute guide và SHA guide tương ứng. |

| Hợp đồng giao nhau | Owner và test phải đối chiếu |
| --- | --- |
| `reduce_ledger`, outcome population, carry-in, cutoff, opening cash | Q121 chốt reducer và account facts. RI kiểm attribution, tails, APF, dossier và parity theo population. OMA kiểm oracle actual-fill/fee/debt. Verify signed totals, population identity, carry-in và parity Python/Numba. |
| `OrderExecutionRecordedCorrectionGroupV1`, `NativeFinancialStreamSessionV2`, financial transport, matcher/FFI và checkpoint | Q121 chốt ingress, ABI và transaction. OMA kiểm feasibility, predecessor refusal/restore theo tuple được duyệt. RI kiểm descriptor, provenance và reader. Verify capability, chronology, idempotence và reserves khi source thay đổi. |
| Margin, tài nguyên, FX, hedge, Arb package và slot | Q121 sở hữu canonical holds, fills, ledger và settlement. OMA định điều kiện thực thi và oracle cho profile. RI đọc facts với quyền/cutoff. Verify cùng vốn, kỳ hạn, chi phí, cơ hội, số dư sử dụng được và rủi ro trước/sau fill. |
| Venue policy, BAR1M, SDK, WFO/Reactive và publication | OMA chốt applicability bằng `VenuePolicyScopeV1` và resolver đang làm, yêu cầu opt-in và oracle. Q121 cùng endpoint/WFO owners chốt route, data preparation, version, clock và scheduler. RI chốt result consumer. Verify legacy default, opt-in, effective/known dates, missing-data/unknown, chronology, retention và matched cost. |

1. Trước shared edit, base sync hoặc commit, đọc ba unified plan, Git,
   rules và handoff của owner. Chụp HEAD, merge base, staged, working,
   untracked paths và receipt/artifact identities có liên quan.
2. So từng cặp qua merge base và đọc hunk thay đổi cùng call sites.
   Đối chiếu file, symbol, schema/capability, clock, population và quyền
   dữ liệu kể cả khi code ở khác file. Ghi checkpoint, phần giao, một
   owner chịu trách nhiệm, thứ tự tích hợp và test vào plan hoặc phase
   report. Mỗi owner tiếp tục phần độc lập đã duyệt.
3. Khi xung đột, ghim base/left/right, giữ preimage, resolve trong
   integration lane đã được duyệt. Với unified plan, giữ từng block
   Q121, RI, OMA theo anchor, kiểm link và duplicate ID. Giữ hai dòng
   guide attribute và exact bytes từng guide. Với source, chốt contract
   cùng owner, giữ regression của cả hai phía.
4. Q121 chốt producer đầu tiên. OMA và RI đồng bộ riêng trên SHA được
   duyệt, chạy lại test chịu ảnh hưởng trên exact source/artifact.
   Joint parity dùng cùng tuple. RI có quy tắc trong `AGENTS.md`,
   OMA có trong unified plan và gói Foundation. Q121 owner dẫn lại
   checkpoint này trong phase report/plan của Q121 khi điều phối phần
   ghi dùng chung.
5. Mỗi phase báo exit, commit, test/receipt, debt, gap, owner,
   cleanup và phê duyệt kế tiếp. Dùng [runbook cleanup](../docs/BUILD_TEST_CLEANUP.md)
   để ghi disk budget, inventory và receipt. [Quy tắc RI](../AGENTS.md#parallel-upgrades-and-phase-review) ·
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

> Bạn phụ trách QuantBT OMA Institutional Exchange Simulation V1.2,
> Document ID `QBT-OMA-UPGRADE-V1.2`. Mở worktree hiện có
> `/root/bobby/pool_alpha/quantbt/upgrade/local/oma-v1.2` trên nhánh
> `feat/oma-institutional-simulation-v1.2`. Đọc guide tôi bàn giao
> và đối chiếu SHA-256 ở §4. Đọc handoff này tại
> `/root/bobby/pool_alpha/quantbt/upgrade/local/ri-v1.2/upgrade/QUANTBT_PARALLEL_OMA_HANDOFF_V1_2_VI.md`,
> ba bản `upgrade/implement.md`, AGENTS và runbook cleanup.
>
> Chụp lại HEAD, working/staged/untracked paths, merge bases và receipts.
> Ở checkpoint bàn giao, OMA-01 đã đóng theo phạm vi trên Q121 `/111`.
> OMA đã nghiệm thu baseline `/112` tại `0cf587e` và đang làm OMA-02.
> Q121 đã chốt `/113` tại `44d21cc`, RI đã kiểm reader/dossier trên
> `/112` tại `7dbe9fa`. Đọc receipt, kiểm lại thay đổi đang làm và
> tiếp tục tuần tự gói `oma-02-05-foundation` đã duyệt trên `/112`.
> Nếu định nhận `/113` hoặc terminal khác,
> ghi impact, artifact, test cần chạy, owner, rollback và quyết định
> chọn base trước khi đồng bộ.
>
> Giữ 12 OMA track, 16 Q121 phase và 12 RI track. Với mỗi phase,
> ánh xạ requirement → public route → source/symbol → owner →
> clock/capability → evidence/gap → test/exit. Reuse SDK, ExecutionPlan,
> matcher, ledger, risk và outcome producer hiện có, giữ BAR1M opt-in
> và venue authority. Ghi rõ chỗ guide lệch source và cách đáp ứng yêu
> cầu qua hợp đồng thực tế. Chốt owner và thứ tự trước khi chạm
> producer, chạy lại affected tests trên tuple đã duyệt. Ghi từng
> commit, nghiệm thu, debt, gap, owner, cleanup và phần cần duyệt tiếp.
> Dữ liệu mới, workload hoặc restore ngoài scope, đổi defaults/version,
> account mode/leverage, vay, live trading, CI, merge và phát hành
> đi theo các quyết định riêng.
