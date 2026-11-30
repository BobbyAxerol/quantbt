# Bàn giao song song QuantBT Q121, RI và OMA V1.2

Snapshot Git ngày 30/11/2026 UTC. Các SHA dưới đây là mốc đã kiểm.
Trước mỗi sửa đổi dùng chung, đồng bộ nền hoặc commit, đọc lại refs,
trạng thái worktree và tài liệu bàn giao của cả ba nhánh theo §5.

## 1. Nhánh, worktree và nền tích hợp

| Chương trình | Nhánh và worktree | Checkpoint đã đối chiếu |
| --- | --- | --- |
| QuantBT 1.2.1 (Q121) | `feat/v1.2.1-economics-apf` · `/root/bobby/pool_alpha/quantbt` | Producer /115 `66e1ba2fd420bf0b89cc5de5d57a9c40f5351b6e`. Worktree có thay đổi product-claim correction batch ở Rust/Python, test mới và một hunk plan đang làm. |
| Regime Intelligence V1.2 (RI) | `feat/regime-intelligence-v1.2` · `/root/bobby/pool_alpha/quantbt/upgrade/local/ri-v1.2` | Tip trước commit handoff `6f18f1aa3656f650e1b3735026f8418baf756161` sạch. Bản ghép /115 `fd155c42abd78b26f9c5183680a3e6c5e74eb0a9` có kết quả reader. Bản ghép /114 vẫn là mốc có đủ receipt cài đặt và ingress đã commit. |
| OMA Institutional Exchange Simulation V1.2 | `feat/oma-institutional-simulation-v1.2` · `/root/bobby/pool_alpha/quantbt/upgrade/local/oma-v1.2` | Tip `81b0037ea9d91f8702fd1e1bae160d1476d3ac6b`. OMA-01 chốt trên /111, OMA-02 chốt scope synthetic trên /112, OMA-03 đã có source resource snapshot và fixed-fact valuation trên /112. Worktree có risk resource view đang làm. |

**Điểm vào session OMA.** Dùng worktree và nhánh OMA hiện có, tiếp tục
`oma-02-05-foundation` từ OMA-03 với producer /112
`320cc4a80213502a13287531f893ad76754d2fe2` qua merge `6fd4dfe`.
Kiểm tra session đang phụ trách và bàn giao quyền ghi trước khi sửa
cùng worktree. Nếu maintainer muốn mở worktree hoặc nhánh mới cho cùng
phạm vi OMA để bàn giao, dùng commit OMA đã bàn giao làm điểm xuất phát
để giữ các kết quả OMA-01–03. Với một phạm vi mới cần producer chung,
ứng viên để review là terminal Q121 /115 ở trên. Đồng bộ Q121 /115 vào
OMA hiện tại là một quyết định riêng cho exact tuple, sau khi đánh giá
thay đổi /113–/115 và chốt test chịu ảnh hưởng.

Q121 /112 là merge base của Q121 và OMA ở checkpoint này. Merge base
của RI với mỗi nhánh kia là `353fa519fdd9aaa49270c758d783a00d9a39d949`.
Đọc receipt của ứng viên ghép để biết producer đã được RI kiểm.
Worktree detached `upgrade/local/q121-16-7-owner-followup` phục vụ Q121-16.7.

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
| [1](implement.md#ri-full-closure-p01) | RI-01/12. `8367c51` gắn 31 thao tác guide, 40 mục V1.1 và A01–A16 với source /114. `677d1ac` xác thực /115. [Track map](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s11) | Rebind guide trên ứng viên /115 đã nghiệm thu. Cần originals A01/A04/A06 và `INT-02`, `V11-01` trên ứng viên cuối. |
| [2](implement.md#ri-full-closure-p02) | RI-02/12. `6f18f1a` xác minh 541.159 mục custody qua /115. [§2](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s02) | Khôi phục hoặc có quyết định của custodian cho 15.988 đường dẫn thiếu và ba đường dẫn đã đổi. |
| [3](implement.md#ri-full-closure-p03) | RI-02/03. Preflight, cutoff, tape bất biến và provider/forecast theo phạm vi. [§3](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s03) | `TAG-08` giữ disabled. Kiểm lại clock, causality, retention trên ứng viên cuối. |
| [4](implement.md#ri-full-closure-p04) | RI-04. Attribution, conditional returns, episodes và các profile flow/FX đã ghim. [§4](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s04) | Quyền và bằng chứng cho các profile native cash flow, funding, FX rộng hơn. |
| [5](implement.md#ri-full-closure-p05) | RI-05. Exposure, transition, cost, recovery và scoped native transition. `0247021` chặn cancel biết muộn mâu thuẫn với fill đã nhận. 33 ca source đạt. [§5](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s05) | Native account/observer gốc, joins với actual fill, terminal population và stale extrema. |
| [6](implement.md#ri-full-closure-p06) | RI-06/07/08. Frozen common bank, geometry, Mode 4 development `ea926ab`, Mode 5 continuous readback `f0280c0` và cross-fit calibration synthetic `3a587e1`. [§6–7](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s06) | Capture → request → trial → result, labels đủ điều kiện theo cutoff, actual policy rộng hơn, refit có nguồn và độ bất định nhiều khối. |
| [7](implement.md#ri-full-closure-p07) | RI-09/10. APF theo context và causal allocation plan có evidence gates. [§8](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s08) | RI-10 `PLAN_ONLY`. Cần cặp slot/policy cùng vốn, kỳ hạn và chi phí, multi-timeframe `INT-09` và no-midboarding `ALC-05`. |
| [8](implement.md#ri-full-closure-p08) | RI-07/08/10. Ba đề xuất development workload đã khoanh phạm vi. [§7–8](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s07) | Chốt archive, run ID, artifact, output cap và quyền cho từng replay hoặc optimizer cần thiết. |
| [9](implement.md#ri-full-closure-p09) | RI-03/06/08/12. Kiểm giới hạn input, frozen reducer, catalog và forecast. `a239f4d` bỏ tính lại cross-fit khi lần xóa nằm ngoài tập train đã mature. [§10](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s10) | Catalog/continuation và matched workload Mode 1/4/5, reactive, native với output đầy đủ. |
| [10](implement.md#ri-full-closure-p10) | RI-11. Quick/Research dossier, Python/CLI, sáu handoff pilot theo phạm vi. `533f47c` ghim ghi publication vào thư mục đã cấp quyền, 27 ca focused đạt. [§9](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s09) | Actual family/interaction outcomes và nghiệm thu usability độc lập. |
| [11](implement.md#ri-full-closure-p11) | RI-F. Protocol đóng băng và đã tập dượt local. `cd65e5c` giữ cùng thư mục ledger qua authorization và booking. **0 lần xem và 0 lần đọc outcome độc lập.** [§7](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s07) | Mười binding holdout, quyền, operator thực và reviewer độc lập trước khi xin duyệt một lần xem. |
| [12](implement.md#ri-full-closure-p12) | RI-12. `2d33315` ghi 173 ca trên từng vai trò source/direct/sdist-derived, 90 ingress accepts và sáu predecessor refusals trên /114. `514b51a` bổ sung calibration. [§12–13](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s12) | /115 có 184 ca reader đạt trên mỗi vai trò, nhưng ingress /115 dừng ở assertion của fixture thiếu authority. Sửa fixture, xác nhận đúng guard, đóng receipt, rebind guide và làm mới Step 58. 29 signoff cùng CI, merge và phát hành cần quyết định riêng. |

Register đã commit tại `deb2691` có 216 yêu cầu, 167 receipts,
1.112 đối chiếu, 210 hàng có phạm vi bằng chứng và sáu hàng
`NOT_ESTABLISHED` gồm `TAG-08`, `ALC-05`, `INT-02`, `INT-09`,
`V11-01` và `V11-16`. Thứ tự đóng là bằng chứng gốc/custody, các
workload còn thiếu đã được duyệt, scientific usability và RI-F theo
quyền, rồi frozen tuple và delivery. [Register](../docs/upgrades/ri/ri-full-closure-p12-review-register-114-crossfit-calibration.json) ·
[Installed /114](../docs/upgrades/ri/ri-full-closure-p12-installed-batch-114.md) ·
[Handoff /115](../docs/upgrades/ri/ri-full-closure-p01-handoff-product-order-expiry-115.md) ·
[Custody /115](../docs/upgrades/ri/ri-full-closure-p02-custody-recovery-inventory-115.json) ·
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
| 01–07 · Typed contracts, Rust/FFI, ledger, funding, product, margin | `9141dd8` kiểm target-WFO FFI, prefix và snapshot ownership. `ec558ea` dùng một giao dịch native cho nhiều correction roots. `66e1ba2` chốt explicit linear expiry, giải phóng hold và phát receipt riêng. | General account/import/restore, product-claim correction đang làm và profile margin, FX, hedge rộng hơn. |
| 08–10 · Orderbook, liquidity và matching | `90a58b5` tích hợp atomic depth fills, `110a7fc` sửa frontier/thứ tự fill, `45817ef` kiểm signed depth replenishment, `9ebc46e` kiểm freshness và quote FOK, `ea03f7a` tách clock match/receipt của IOC/FOK. `44d21cc` và `293c9db` chốt correction working spot đơn lẻ và batch recorded có nhiều order. | Queue/latency/fidelity theo venue, partial/async và correction có owner package, algorithm, depth hoặc risk ngoài scope hiện tại. |
| 11–12 · Arb package, spread, RFQ và hedge | `ce4068a` harden package. `6f67fa3` giữ FFI capacity holds. `14b4760` kiểm exact wheel/FFI. `7ff1fe9` nối outcome package với actual native spot conversion. | Từng family/profile, shared liquidity, atomic admission, hedge/margin và native spread/RFQ theo evidence của owner. |
| 13–15 · APF, WFO, metrics và public routes | `7b45d1e` đưa native actual outcomes vào official metrics. `ac2bbc1` kiểm accounting/matching cross-endpoint gồm intrabar, conditional, portfolio và margin. `7b10c5e` giữ signed PnL/cost. `1bbbcbf` sửa opening cash ở inclusive cut. | Whole public WFO work/metric authority và outcome/restore tổng quát. Phase 15 đã được chấp nhận theo scope, giữ 27 so sánh inconclusive. |
| 16 · Acceptance, packaging và handoff | 16.1–16.6 đã có disposition local theo scope. /115 có 514 ca trên mỗi vai trò source/direct/sdist-derived, năm stored checkpoints được restore và Rust 1.039 engine, 47 product-lifecycle, tám recorded-order ca đạt. | 16.7/P0–P3 và 16.8 còn mở, gồm matched whole-work/R05 `INCONCLUSIVE`, profile applicability, custody, final manifests, migration, privacy, docs và quyết định phát hành. |

Tại worktree Q121, mở `upgrade/implement.md#q121-phase-map`,
`#q121-16-7-execution-p0-p3` và `#q121-16-8`. Đọc
`CURRENT_ACCEPTANCE_STATUS.md`, `SESSION_HANDOFF_2026_11_24.md`,
`PRODUCT_ORDER_EXPIRY_RETIREMENT_REPORT.md` và
`CROSS_ENDPOINT_READBACK_REPORT.md` dưới `docs/upgrades/q121-16/`.
Receipt /115 giới hạn explicit expiry vào recorded ordinary linear
futures theo hai margin law đã kiểm. Clock kinh tế 16, availability
16 hoặc 17, receipt 18 có vai trò riêng. Bản /114 từ chối capability
mới khi preflight/append. Giữ log fixture đầu thất bại, hạn chế Rust
boundary cũ và các profile chưa có bằng chứng.

## 4. OMA — Điểm vào session và trạng thái

Guide `QBT-OMA-UPGRADE-V1.2` đã có tại worktree OMA theo
`upgrade/QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md`.
SHA-256 `931f1c121a75976f8ae444fa72df8c3f66e2a4b01ffb6e33674aa6a9d431b12e`.
Mở `upgrade/implement.md#oma-institutional-exchange-simulation-v12`.
Guide §14–15 định SDK và runtime. §16–19 nối 12 OMA track, 84 work
packages và 188 requirement records với các gate. 65 reference probes
giữ provenance riêng.

- `8bd3491` mở worktree từ Q121 /102, `ef2424a` hoàn thiện plan.
  `fb61e6a` chốt OMA-01 `COMPLETE_SCOPED_WITH_DEFERRED_EVIDENCE`
  trên merge `c0cafa6` của Q121 /111, 58 ca mỗi vai trò.
  Mở `docs/upgrades/oma/oma-01-report.md#oma-01-111-closeout-result`.
- `6fd4dfe` tích hợp Q121 /112. `0cf587e` ghi
  `PASS_SCOPED_112` với 69 ca mỗi vai trò, predecessor refusal và
  ba cold restores. `7e72f14` chốt OMA-02 theo profile synthetic,
  779 ca mỗi vai trò gồm native cash spot, modeled ordinary
  derivatives, static attached policy và minute-input preparation.
  Mở `docs/upgrades/oma/oma-02-closeout.json`. Dated account-effective
  OKX/Binance còn `BLOCKED_PROFILE/DATA`.
- `71e4dd9` thêm `NativeFinancialReplayResult.resource_snapshot`
  đọc observation đã commit, có bốn clock, exact account/currency,
  native wallets và NAV. 163 ca source với native /112 đạt.
  `81b0037` thêm `NativeFinancialReplayResult.fixed_fact_valuation`
  trên cùng execution đã lưu, đối chiếu flow posting rồi dùng
  reducer chung cho unitization và drawdown. 166 ca source với
  native /112 đạt. Gate còn lại của OMA-03 gồm sizing, reserve/borrow,
  phạm vi resource bổ sung và installed evidence.
  Mở `docs/upgrades/oma/oma-03-report.md` và
  `upgrade/QUANTBT_OMA_02_05_GOAL_APPROVAL_V1_2_VI.md#goi-oma-03`.
- OMA-04 ordinary margin/admission và OMA-05 portfolio margin/reachable risk
  đã được duyệt trong Foundation, chờ dependency. OMA-06–12 đi theo gate
  riêng cho lifecycle, matching, bracket/grid, multi-leg, liquidation,
  SDK/telemetry và integrated qualification. Dynamic Grid D0 thuộc OMA-08.
  Differential Nautilus theo common contract và provenance thuộc OMA-12.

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
| Q121 /115 ↔ RI `6f18f1a` | Unified plan và shared ledger ghép sạch. Đã thử cả hunk local của Q121 trong plan. |
| Q121 /115 ↔ OMA `81b0037` | Unified plan ghép sạch, kể cả hunk local Q121. Hai nhánh giao nhau ở hợp đồng account resource, correction, checkpoint và receipt. |
| RI `6f18f1a` ↔ OMA `81b0037` | Ledger ghép sạch. Unified plan có một hunk append và `.gitattributes` có một hunk guide. Ghép thử theo section giữ các block Q121, RI, OMA, tám mốc chính duy nhất và hai attribute cùng SHA gốc. |

| Hợp đồng giao nhau | Owner và test phải đối chiếu |
| --- | --- |
| `reduce_ledger`, `capital_boundaries`, `reduce_unit_path`, outcome population, carry-in, cutoff và fixed-fact NAV/flows | Q121 chốt reducer và account facts. RI kiểm attribution, tails, APF, dossier và parity theo population. OMA kiểm oracle actual-fill/fee/debt và projection fixed-fact. Verify signed totals, population identity, flow/FX lineage, unitization, carry-in và parity Python/Numba. |
| `OrderExecutionRecordedCorrectionGroupV1`, `NativeFinancialStreamSessionV2`, financial transport, matcher/FFI, checkpoint, `expiry_retire_orders_v1` | Q121 chốt ingress, ABI và transaction. OMA kiểm applicability, predecessor refusal/restore theo tuple được duyệt. RI kiểm descriptor, provenance và reader. Verify capability, chronology, reserves và lifecycle receipts. Kiểm product expiry, thời điểm client nhận receipt và opportunity expiry theo từng owner. |
| Margin, tài nguyên, FX, hedge, Arb package và slot | Q121 sở hữu canonical holds, fills, ledger và settlement. OMA định điều kiện thực thi và oracle, đọc resource snapshot đã commit. RI đọc facts với quyền/cutoff. Verify cùng vốn, kỳ hạn, chi phí, cơ hội, số dư sử dụng được và rủi ro trước/sau fill. |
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
   duyệt và chạy lại test chịu ảnh hưởng trên exact source/artifact.
   Khi RI dùng bằng chứng của một OMA profile, OMA niêm phong profile
   và receipt trước khi RI xác nhận readback trên cùng tuple. Các
   thay đổi độc lập vẫn theo phase của mỗi nhánh.
5. RI thực hiện preflight theo `AGENTS.md`. OMA thực hiện theo unified
   plan và gói Foundation. Với producer Q121 hoặc thay đổi ảnh hưởng
   nhiều nhánh, owner ghi xác nhận checkpoint và regression roster vào
   phase report của nhánh mình trước khi tiếp nhận một hợp đồng chung.
6. Mỗi phase báo exit, commit, test/receipt, debt, gap, owner,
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
> Ở checkpoint bàn giao, OMA đang ở `81b0037` trên producer Q121 /112.
> OMA-01 đã đóng scope trên /111, OMA-02 đã đóng scope synthetic trên /112,
> OMA-03 có resource snapshot và fixed-fact valuation với 163 và 166 ca
> source đạt ở từng lát cắt. Tiếp tục tuần tự
> `oma-02-05-foundation` từ OMA-03 và đọc phần còn mở trong phase report.
> Kiểm tra quyền ghi của session đang phụ trách trước khi nhận worktree.
>
> Q121 terminal mới nhất đã kiểm là /115
> `66e1ba2fd420bf0b89cc5de5d57a9c40f5351b6e`. Dùng SHA đó cho
> impact review. Khi maintainer duyệt sync, chọn exact source và artifact,
> áp dụng các bước /113–/115 chịu ảnh hưởng, ghi owner, test và rollback.
> Nếu maintainer yêu cầu nhánh bàn giao OMA khác, giữ commit bàn giao OMA
> làm base để giữ kết quả Phase 01–03.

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
