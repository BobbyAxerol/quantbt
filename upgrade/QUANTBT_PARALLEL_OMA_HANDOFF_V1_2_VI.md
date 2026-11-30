# Bàn giao song song QuantBT Q121, RI và OMA V1.2

Snapshot Git ngày 30/11/2026 UTC. Các SHA xác định nội dung đã đối chiếu trước
commit cập nhật handoff này. Đọc lại refs và trạng thái worktree trước khi mở
scope, đồng bộ nền hoặc commit thay đổi dùng chung.

## 1. Nhánh, worktree và nền tích hợp

| Chương trình | Nhánh và worktree | Mốc đã kiểm |
| --- | --- | --- |
| QuantBT 1.2.1 (Q121) | `feat/v1.2.1-economics-apf` · `/root/bobby/pool_alpha/quantbt` | Terminal `/110` tại `ec558eaa43bf092ff3f4e4d45c54a99893506428`. Worktree đang có thay đổi của owner cho `/111`, gồm source, test và unified plan. |
| Regime Intelligence V1.2 (RI) | `feat/regime-intelligence-v1.2` · `/root/bobby/pool_alpha/quantbt/upgrade/local/ri-v1.2` | Tip trước cập nhật `fcb536e905048b2f08250b1e227bec87d716693f`. Ứng viên RI ghép riêng trên Q121 `/110` là `0ba2b233e21601e4de978a5763d01e2f56372166` theo receipt. Hai file forecast Phase 9 đang sửa trong worktree. |
| OMA Institutional Exchange Simulation V1.2 | `feat/oma-institutional-simulation-v1.2` · `/root/bobby/pool_alpha/quantbt/upgrade/local/oma-v1.2` | Tip `11e7aa8bdeb445478dd6c7498da34fd9e1814d3e`, worktree sạch. F1 đã tích hợp Q121 `/109` bằng merge `03b49eeecb2be20cb8bbe78f88211b69238bc45e`. |

**Mở session OMA tại worktree OMA hiện có.** Nền thực hiện F2 do OMA đề xuất
là `/109` tại `1bbaffb1bc8f74ee36f225edde0a76606d7050c5`, cũng là tổ tiên
chung của Q121 và OMA tại snapshot này. Nền producer mới nhất đã chốt là
Q121 `/110`, dùng để đánh giá tác động và trình phương án đồng bộ nếu cần.
Giữ lịch sử OMA và dùng RI để kiểm hợp đồng phía đọc. Nếu có lý do cần một
nhánh mới tinh, lấy SHA Q121 đã chốt và được maintainer chỉ định. Tại
snapshot này ứng viên producer cho trường hợp đó là `/110`.

Tổ tiên Git chung của RI với mỗi nhánh kia là
`353fa519fdd9aaa49270c758d783a00d9a39d949`. RI ghép source Q121 trong lane
kiểm chứng riêng nên phải đọc cả receipt để biết producer nào đã được
kiểm trên ứng viên RI. Worktree detached
`upgrade/local/q121-16-7-owner-followup` là lane hỗ trợ Q121-16.7. Đọc
`upgrade/implement.md` tại đúng worktree và dùng
`git show <SHA>:upgrade/implement.md` để kiểm phần đã commit.

## 2. RI — Mục tiêu, tiến độ và phạm vi còn lại

Goal đã duyệt [`ri-full-closure-12x5`](implement.md#ri-full-closure-12x5)
gồm 12 phase và 60 bước. Mục tiêu là đưa facts của account, trial và quyết
định vào bốn luồng của guide theo provenance, quyền và cutoff. RI-Q làm
Quick attribution và dossier. RI-R phân tích trial đóng băng và tập ứng
viên chung. RI-F đánh giá forward và chuẩn bị xác nhận độc lập. RI-P dùng
APF để đánh giá đóng góp, rủi ro và phân bổ. Q121 cung cấp facts từ
execution/account. WFO sở hữu evaluator và lịch. RI sở hữu nối bằng chứng,
phép tính và kết luận phía đọc. [RI Guide §11.1](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#v12-delivery)

| Phase goal | Phần đã có và liên kết guide RI V1.2 | Phần còn mở |
| --- | --- | --- |
| [1](implement.md#ri-full-closure-p01) | RI-01/12. Source binding cho 31 thao tác guide, 40 mục V1.1 và A01–A16. `fcb536e` cập nhật source binding theo `/110`. [§11–12](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s11) | Original A01/A04/A06. `INT-02` và `V11-01` trên ứng viên cuối. |
| [2](implement.md#ri-full-closure-p02) | RI-02/12. `6c71d96` kiểm custody và 540.545 đường dẫn qua `/110`. [§2](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s02) | Custodian khôi phục originals hoặc có disposition cho 15.988 đường dẫn thiếu và 3 đã đổi. |
| [3](implement.md#ri-full-closure-p03) | RI-02/03. `625994e`, `c7b4bc7` đưa vào preflight, clock, cutoff và tape bất biến. Đã kiểm provider/forecast theo phạm vi. [§3](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s03) | `TAG-08` được giữ disabled. Kiểm lại clock, retention và causality trên ứng viên cuối. |
| [4](implement.md#ri-full-closure-p04) | RI-04. `852f9f5` đưa vào attribution, conditional returns và episode. Đã kiểm một số profile flow, FX và canonical growth. [§4](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s04) | Native cash flow, funding và FX ngoài các profile đã kiểm. |
| [5](implement.md#ri-full-closure-p05) | RI-05. `60e75e8` đưa vào exposure, transition, cost và recovery trên population đã kiểm. [§5](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s05) | Native account/observer, liên kết actual fills, terminal population và stale extrema. |
| [6](implement.md#ri-full-closure-p06) | RI-06/07/08. `c2cebd8` có frozen common bank và panel. `ea926ab` có cặp Mode 4 development. `f0280c0` kiểm Mode 5 continuous readback. [§6–7](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s06) | Capture → request → trial → result, nhãn đã mature theo cutoff, activation/actual policy rộng hơn và độ bất định khi cross-fit nhiều block. |
| [7](implement.md#ri-full-closure-p07) | RI-09/10. `86487cc`, `0f51afc` có APF và causal allocation plan, kèm evidence gate. [§8](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s08) | RI-10 giữ `PLAN_ONLY`. Cần cặp slot/policy cùng vốn, thời hạn và chi phí, multi-timeframe `INT-09` và no-midboarding `ALC-05`. |
| [8](implement.md#ri-full-closure-p08) | RI-07/08/10. Có ba đề xuất workload development được khoanh phạm vi. [§7–8](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s07) | Chốt archive, run ID, artifact và output cap trước khi xin duyệt từng replay hoặc optimizer cần thiết. |
| [9](implement.md#ri-full-closure-p09) | RI-03/06/08/12. Có frozen reducer, catalog, APF index và giới hạn đầu vào đã đo. Tối ưu bộ nhớ forecast đang ở worktree. [§10](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s10) | Nghiệm thu patch forecast, chính sách duplicate key/pointer, bộ nhớ parse/output và workload Mode 1/4/5, reactive/native có cùng output. |
| [10](implement.md#ri-full-closure-p10) | RI-11. `c3e9691`, `649c06d` có Quick/Research dossier, Python/CLI và sáu handoff pilot theo phạm vi. [§9](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s09) | Original family/interaction outcomes và nghiệm thu usability độc lập. |
| [11](implement.md#ri-full-closure-p11) | RI-F. Protocol đóng băng, đã tập dượt local. **0 lần xem và 0 lần đọc outcome độc lập.** [§7](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s07) | 10 binding holdout, quyền, operator và reviewer độc lập trước khi trình duyệt một lần xem. |
| [12](implement.md#ri-full-closure-p12) | RI-12. `5f3ce37`, `538c17a`, `c267eef` ghi composition, kiểm cài đặt và reconciliation `/110`. [§12–13](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s12) | Bằng chứng original và 29 signoff, native/workload bị ảnh hưởng trên ứng viên cuối, CI, merge và phát hành. |

Cả 12 phase có checkpoint hoặc exit local. Register `/110` có 216 yêu cầu,
142 receipts và 909 đối chiếu, gồm 210 mục có bằng chứng theo phạm vi và
sáu mục chưa xác lập (`TAG-08`, `ALC-05`, `INT-02`, `INT-09`, `V11-01`,
`V11-16`). RI xác minh lại exact core artifacts từ `/109` vì 830 package
inputs và 35 fixtures giữ nguyên. Bộ 156 case mỗi vai trò giữ mốc chạy
`/109`. Phép kiểm mới trên `/110` là 24 quyết định ingress V1/V2 ở bốn
cặp core/native, trước khi tạo phiên native. Đóng tiếp theo thứ tự
originals/custody, workload thực sự cần thiết, screening/usability và
RI-F theo quyền, rồi frozen tuple và delivery. [Register /110](../docs/upgrades/ri/ri-full-closure-p12-review-register-110.md) ·
[Guide acceptance register](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#v12-acceptance) ·
[Owner gates](implement.md#ri-full-closure-owner-decisions) ·
[Protocol RI-F](../docs/upgrades/ri/ri-confirmation-protocol.json)

## 3. Q121 — Mục tiêu, tiến độ và phạm vi còn lại

Q121 V1.4 giữ 16 phase, 96 work packages và 310 acceptance records. Mục
tiêu là economics nhất quán cho order, fill, account, package nhiều chân,
metrics, APF và WFO trên các public routes được hỗ trợ. Guide §33 là phase
map. §36–42 bổ sung handoff/risk, khớp lệnh, atomicity, causality, public
integration và verification. §43 gắn các yêu cầu bổ sung vào 16 phase.
Đọc guide và plan tại worktree gốc. [Q121 Guide §33](QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-33) ·
[Q121 Guide §43](QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-43)

| Phạm vi Q121 V1.4 | Commit và bằng chứng theo lát cắt | Phần còn mở |
| --- | --- | --- |
| 01–07 · Typed contracts, Rust/FFI, ledger, funding, product, margin | `9141dd8` kiểm native target-WFO/FFI, prefix và snapshot ownership. `ec558ea` (/110) xử lý nguyên tử nhóm correction và điều chỉnh reserve tại native account. | General account/import/restore, margin, FX, hedge và hồ sơ cost/ownership theo profile. |
| 08–10 · Order, orderbook, liquidity và matching | `45817ef` kiểm signed depth replenishment. `9ebc46e` kiểm freshness và quote FOK. `ea03f7a` gắn IOC/FOK vào match/receipt clock. `d0c44df` và `1bbaffb` đối soát correction đang working và restatement lịch sử. | Calibrated queue/latency, venue/fidelity, partial/async rộng hơn. `/111` đang thêm public grouped recorded orders, lifecycle và client receipt. |
| 11–12 · Arb package, spread, RFQ và hedge | `ce4068a` harden package. `6f67fa3` kiểm package execution và giữ FFI capacity holds. `14b4760` kiểm package FFI trên exact wheel. `7ff1fe9` nối cash conversion từ actual fill của package. | Từng family/profile của package, native spread/RFQ, hedge/margin, shared liquidity và joined account. |
| 13–15 · APF, WFO, metrics và public routes | `7b45d1e` nối native executed outcomes vào official metrics. `ac2bbc1` kiểm accounting/matching giữa endpoint. `7b10c5e` giữ signed PnL/cost. `1bbbcbf` sửa opening-cash boundary trong report inclusive. | Whole public WFO matching, outcome/restore tổng quát và R05 numerical `INCONCLUSIVE` theo disposition hiện hành. |
| 16 · Acceptance và artifact | 16.1–16.6 có disposition local được chấp nhận trong phạm vi. `/110` ghi 398 ca installed, Rust 1.039 library + 47 product + 6 recorded-order ca đạt và sáu checkpoint readback sẵn có. | 16.7/P0–P3 và 16.8 còn mở. Chốt correctness và applicability trên các profile đã chọn, final manifests, privacy, migration, docs, handoff và các quyết định release. |

Tra tại worktree Q121 theo `upgrade/implement.md#q121-phase-map`,
`#q121-16-7` và `#q121-16-8`. Các hồ sơ cùng nhánh nằm dưới
`docs/upgrades/q121-16/`, bắt đầu từ `CURRENT_ACCEPTANCE_STATUS.md`,
`GENERAL_COMPLETION_REQUIREMENTS.md`, `OHLCV_EXECUTION_MATRIX.md`,
`SESSION_HANDOFF_2026_11_24.md` và `ATOMIC_FINANCIAL_CORRECTIONS_REPORT.md`.
Đọc bản commit `/110` khi kiểm bằng chứng đã chốt. Các mục `/111` trong
plan và handoff Q121 hiện là nội dung worktree đang làm.

## 4. OMA — Điểm vào session và trạng thái

Guide `QBT-OMA-UPGRADE-V1.2` đã có tại worktree OMA, đường dẫn
`upgrade/QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md`.
SHA-256 `931f1c121a75976f8ae444fa72df8c3f66e2a4b01ffb6e33674aa6a9d431b12e`.
Guide §14–15 giữ SDK và runtime contracts. §16–19 gắn 12 OMA track,
84 work packages và 188 requirement records vào gates. Q121 giữ 16 phase
và RI giữ 12 track riêng. Đầu mối tại worktree OMA là
`upgrade/implement.md#oma-institutional-exchange-simulation-v12` và
`docs/upgrades/oma/oma-01-report.md`.

- `8bd3491` mở worktree trên Q121 `/102`. `ef2424a` hoàn thiện plan 12
  track. `8ab79ce` lưu A/B với installed pre-session proof cho `/106`.
- `352de2b` nghiệm thu D2 runtime và cold restore theo phạm vi `/107`.
  `1bbaffb` là Q121 producer của `/109`. `03b49ee` đưa đúng source này
  vào OMA. F1 tại `11e7aa8` ghi 106 pin được kiểm lại, capability
  `order_recorded_cumulative_restatement_v2` và rollback về nền `/107`.
- F2 hiện là đề xuất trên `/109` cho 50 case mỗi vai trò source/direct/
  sdist-built, ba predecessor V2 refusals và sáu cold restores. Đọc
  `upgrade/implement.md#oma-01-action-f2-109`. Trình duyệt F2 với đúng
  artifacts/packets, hoặc xin chọn lại nền bằng impact review nếu Q121 có
  terminal thích hợp hơn. `/110` hiện là bằng chứng so sánh account-layer.
- OMA-01 còn original Dynamic Grid, nguồn policy lịch sử OKX/Binance,
  Nautilus source/wheel/license cho phần common contract và F2. OMA-02
  có scope và quyết định mở phase riêng.

Mục tiêu OMA là định nghĩa feasibility và venue/risk policy rồi nối
vào public SDK, matcher, ledger và outcome producers hiện hành. Chuỗi
trigger, admission, match, posting và receipt có clock riêng. Actual
fill, reject, missed fill, partial, liquidation, debt và failure cần
đi đúng sổ. BAR1M là tùy chọn độ phân giải trên route hiện có. Legacy
default và lịch chiến lược giữ contract đã đăng ký. OKX là authority
cho policy OKX, Binance là venue profile thứ hai, NautilusTrader dùng
cho kiến trúc, lifecycle và differential ở phần hợp đồng chung.

## 5. Giao thức phối hợp ba nhánh

| Cặp đã đối chiếu | Kết quả ghép ba chiều và tác động đang làm |
| --- | --- |
| Q121 `/110` ↔ RI `fcb536e` | `upgrade/implement.md` và `src/quantbt/metrics/reporting/ledger.py` ghép sạch. Plan thử giữ thêm mục `/111` đang làm. Bản RI guide untracked ở Q121 có bytes trùng bản RI tracked. Hai file forecast RI không giao path Q121. |
| Q121 `/110` ↔ OMA `11e7aa8` | Path hai phía cùng sửa là `upgrade/implement.md`. Ghép sạch trên nền `/109`, kể cả mục `/111` đang làm. Phần recorded ingress và account `/111` vẫn giao với OMA F2 theo contract. |
| RI `fcb536e` ↔ OMA `11e7aa8` | Ledger ghép sạch. Có một hunk append conflict trong plan và một trong `.gitattributes`. Ghép thử theo section giữ Q121, RI và OMA, với RI goal/handoff và OMA F1/F2 xuất hiện một lần. Khi ghép artifact tree, giữ mỗi dòng attribute guide RI và OMA đúng một lần cùng nguyên bytes từng guide. |

| Hợp đồng giao nhau | Owner, thứ tự và kiểm tra sau khi đồng bộ |
| --- | --- |
| `reduce_ledger`, outcome population, cutoff và opening cash | Q121 sở hữu canonical reducer và facts. RI sở hữu conditional risk, attribution và dossier/APF. OMA sở hữu oracle actual-fill/fee/debt. Chốt producer rồi kiểm signed totals, matching population, carry-in, Python/Numba và parity của phía đọc. |
| Public recorded orders, NativeFinancialStreamSessionV2, Rust lifecycle và checkpoint | Q121 sở hữu ingress, ABI, matcher, transaction và receipt. OMA kiểm profile/feasibility và runtime oracle, RI kiểm reader/provenance. Đối chiếu `/111` khi chốt `OrderExecutionRecordedCorrectionGroupV1`, grouped roots, reserve, report clock và checkpoints. Chạy các ca previous/current, retry/no double counting và restore theo scope duyệt. |
| Account resources, margin, phí/FX, hedge, Arb và slot | Q121 sở hữu ledger, reserves, actual fill và settlement. OMA xác minh hard constraints và venue policy qua route hiện có. RI đọc facts theo quyền/cutoff. Kiểm cùng vốn, thời hạn, chi phí và opportunity set trước khi so downstream outcomes. |
| BAR1M, SDK, prepared WFO/reactive | OMA sở hữu yêu cầu opt-in, ambiguity và oracle. Q121/endpoint và WFO owners sở hữu route, clock, cache identity, scheduler và evaluator. RI đọc bằng chứng đã có. Kiểm default, opt-in, dữ liệu thiếu, chronology, retention và matched cost. |

1. Trước khi sửa vùng dùng chung, đồng bộ nền hoặc commit, đọc ba bản
   `AGENTS.md`, phần liên quan trong ba unified plan và handoff của owner.
   Chụp refs, SHA, staged/working/untracked paths, receipt và artifact
   identities. Chốt checkpoint mới nếu một mốc đã thay đổi.
2. So từng cặp qua merge base. So cả file, symbol và hợp đồng dù ở khác
   file, gồm schema/capability, clock, population và quyền data. Ghi phần
   giao, một owner chịu trách nhiệm sửa producer, thứ tự tích hợp và
   danh sách test bị ảnh hưởng vào plan hoặc phase report của từng owner.
3. Nếu có conflict, ghim base/left/right và giữ preimage. Thử giải trong
   lane tích hợp riêng khi được duyệt. Ghép tracker theo anchor, giữ hai
   guide và hai attribute, kiểm links và staged diff. Với source, thống
   nhất contract trước và giữ regression của cả hai phía.
4. Q121 chốt producer trước. OMA và RI đồng bộ riêng trên SHA được duyệt,
   rồi từng owner chạy lại test bị ảnh hưởng trên source/artifact tương ứng.
   Joint parity cần tuple đồng bộ. Các phần độc lập tiếp tục trong scope.
5. Mỗi phase công bố commit, phạm vi đã nghiệm thu, tests, debt, gap, owner,
   cleanup receipt và quyết định tiếp theo. RI đã có rule trong `AGENTS.md`,
   OMA ghi quy tắc trong unified plan. Owner Q121 cần dẫn lại cùng checkpoint
   trong plan/handoff Q121 trước thay đổi giao nhau để cả ba session đọc
   cùng một quyết định.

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
q_ref=refs/heads/feat/v1.2.1-economics-apf
ri_ref=refs/heads/feat/regime-intelligence-v1.2
oma_ref=refs/heads/feat/oma-institutional-simulation-v1.2
for pair in "$q_ref $ri_ref" "$q_ref $oma_ref" "$ri_ref $oma_ref"; do
    read -r left right <<< "$pair"
    base=$(git -C "$repo" merge-base "$left" "$right")
    git -C "$repo" log --left-right --oneline -16 "$left...$right"
    git -C "$repo" diff --name-status "$base" "$left"
    git -C "$repo" diff --name-status "$base" "$right"
done
```

[Quy tắc RI](../AGENTS.md#parallel-upgrades-and-phase-review) ·
[ExecutionPlan](../docs/architecture/execution-plan.md) ·
[Strategy/engine](../docs/adr/ADR-RP-002-strategy-engine-boundary.md) ·
[WFO schedules](../docs/adr/ADR-RP-005-wfo-optimizer-schedules.md) ·
[Runbook build và cleanup](../docs/BUILD_TEST_CLEANUP.md)

## 6. Prompt dán vào session OMA

> Bạn phụ trách **QuantBT OMA Institutional Exchange Simulation V1.2**,
> Document ID `QBT-OMA-UPGRADE-V1.2`. Mở worktree
> `/root/bobby/pool_alpha/quantbt/upgrade/local/oma-v1.2` trên nhánh đã
> có `feat/oma-institutional-simulation-v1.2`. Đọc guide tôi bàn giao và
> đối chiếu SHA-256 ở §4. Đọc handoff tại
> `/root/bobby/pool_alpha/quantbt/upgrade/local/ri-v1.2/upgrade/QUANTBT_PARALLEL_OMA_HANDOFF_V1_2_VI.md`,
> ba unified plan, AGENTS, docs ownership và runbook cleanup.
>
> Trước tiên chụp lại HEAD, staged/working/untracked paths và receipt
> của cả ba worktree theo §5. Báo trạng thái OMA-01 từ mốc mới nhất.
> Tại snapshot bàn giao, OMA ở `11e7aa8`, đã tích hợp Q121 `/109`
> bằng F1 `03b49ee`, và F2 đang chờ duyệt. Q121 `/110` ở
> `ec558eaa43bf092ff3f4e4d45c54a99893506428` là mốc so sánh
> producer, còn `/111` đang làm. Kiểm terminal mới nếu có. Chốt
> quyết định với maintainer về F2 trên nền đã gắn hoặc trình một lần
> đồng bộ riêng có exact SHA, artifact, impact, owners và rollback.
>
> Bám 12 OMA track và giữ 16 Q121 phase cùng 12 RI track. Với mỗi
> phase được mở, ánh xạ requirement → public route → source/symbol →
> owner → clock/capability → evidence/gap → test/exit. Bind vào API,
> `ExecutionPlan`, matcher, ledger và outcome producer thực tế. Ghi
> sai khác của guide với source và cách đáp ứng mục tiêu qua contract
> hiện có. Giữ BAR1M opt-in, causal timing, venue authority và legacy
> defaults theo guide. Khi chạm vùng dùng chung, chốt owner và thứ tự
> trước, rồi rerun affected tests trên nền đã duyệt.
>
> Chạy scope đã được duyệt và ghi commit, nghiệm thu, debt, gap,
> owner, disk budget, cleanup inventory/receipt và phần cần duyệt
> tiếp. Runtime/restore, dữ liệu mới, replay/optimizer, OMA-02,
> đổi defaults/version hay account mode/leverage, vay, live trading, CI,
> merge và phát hành có quyết định riêng theo phạm vi.
