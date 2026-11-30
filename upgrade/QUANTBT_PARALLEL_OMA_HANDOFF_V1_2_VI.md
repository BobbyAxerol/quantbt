# Bàn giao song song QuantBT Q121, RI và OMA V1.2

Ngày đối chiếu 30/11/2026 UTC. Các SHA dưới đây ghim bằng chứng tại thời
điểm kiểm tra. Đọc lại refs và trạng thái worktree khi mở session hoặc
chuẩn bị thay đổi hợp đồng dùng chung.

## 1. Nhánh, worktree và nền tích hợp

| Chương trình | Nhánh và worktree | Mốc đối chiếu |
| --- | --- | --- |
| Regime Intelligence V1.2 (RI) | `feat/regime-intelligence-v1.2` · `/root/bobby/pool_alpha/quantbt/upgrade/local/ri-v1.2` | `fcdc7cd36d43620ebb0ad980dee171803df99e53` trước cập nhật handoff. Ứng viên RI ghép với Q121 /107 là `6ece518d7f7d9bf9df714be6c12039d65cc96edf`, tách khỏi tip phát triển RI. |
| QuantBT 1.2.1 (Q121) | `feat/v1.2.1-economics-apf` · `/root/bobby/pool_alpha/quantbt` | Terminal /107 `bb3b74dfae594f21b8a58f73ca5733f31cbd102a`. Thấy thay đổi của owner cho /108 trong worktree tại lúc kiểm tra. |
| OMA Institutional Exchange Simulation V1.2 | `feat/oma-institutional-simulation-v1.2` · `/root/bobby/pool_alpha/quantbt/upgrade/local/oma-v1.2` | `2afa445e68e68334dd593e313a91aace92cfd76e` ghi nghiệm thu C và đề xuất D1. Merge `8e6d84c79f5224af1aecbcdc96b9d9b7325e9163` đã tích hợp Q121 /106 `ea03f7aa4b909f406fccc6c8e7ed246fbe825d72`. |

Worktree detached `upgrade/local/q121-16-7-owner-followup` là lane
hỗ trợ Q121-16.7. Worktree gốc là đầu mối producer. Mỗi nhánh có
bản `upgrade/implement.md` riêng. Dùng bản tại đúng worktree để xem
tiến độ và `git show <SHA>:upgrade/implement.md` để kiểm chứng mốc đã
commit. Lịch sử handoff bắt đầu ở `5216252`.

**Mở session OMA tại worktree đã có và tiếp tục trên nhánh OMA hiện
tại.** Nền producer đề xuất cho lần đồng bộ kế tiếp là Q121 /107
`bb3b74dfae594f21b8a58f73ca5733f31cbd102a`, qua D1 đã ghi trong plan
OMA. Q121 /106 là tổ tiên chung trực tiếp của OMA và Q121 tại các mốc
trên. Tổ tiên chung của RI và mỗi nhánh kia là
`353fa519fdd9aaa49270c758d783a00d9a39d949`. Dùng SHA này để so
lịch sử phân kỳ. Ưu tiên lịch sử riêng của OMA trên nền Q121 và dùng
RI để kiểm hợp đồng phía đọc. Nếu Q121 xuất bản terminal mới, kiểm
phạm vi và artifact trước khi trình một thay đổi nền khác.

## 2. RI — Mục tiêu, tiến độ và phạm vi còn lại

Goal đã duyệt `ri-full-closure-12x5` gồm 12 phase và 60 bước.
Mục tiêu là đưa facts của tài khoản, trial và quyết định vào bốn luồng
của guide §11.1 theo quyền, nguồn gốc và cutoff. RI-Q tạo Quick
attribution và dossier. RI-R phân tích trial đóng băng và tập ứng viên
chung. RI-F đánh giá forward và xác nhận độc lập. RI-P dùng APF để
đánh giá đóng góp, rủi ro và chính sách phân bổ. Q121 cung cấp
facts của execution/account, owner WFO giữ evaluator và lịch, RI
chịu trách nhiệm về cách nối bằng chứng, tính toán và kết luận phía đọc.

| Phase goal | Track và tiến độ đã có | Phần còn mở |
| --- | --- | --- |
| 1 | RI-01/12. Có map source, 31 thao tác guide, 40 mục V1.1 và A01–A16. Xác thực producer /107 tại `e7fab96`. | Originals A01/A04/A06, `INT-02` và `V11-01` trên tuple cuối. |
| 2 | RI-02/12. Handoff /107 kiểm projection 540.265 đường dẫn. | Custodian khôi phục nội dung gốc hoặc xác nhận disposition cho 15.988 đường dẫn thiếu và 3 đường dẫn đổi. |
| 3 | RI-02/03. Quick clock, cutoff, tape bất biến dựa trên quy tắc, kiểm forecast theo phạm vi. | `TAG-08` giữ disabled; kiểm causality và bảo toàn clock trên candidate cuối. |
| 4 | RI-04. Quick attribution, returns, episode, các profile flow/FX/canonical growth đã kiểm. | Profile native cash flow, funding, FX rộng hơn và kiểm dependency bị ảnh hưởng. |
| 5 | RI-05. Có chẩn đoán exposure, transition, chi phí và recovery theo population đã kiểm. | Bằng chứng native account/observer, layer gắn actual fill, terminal population và stale extrema. |
| 6 | RI-06/07/08. Có frozen common bank, geometry, lát cắt cross-fit và Mode 4/5. | Capture → request → trial → result, nhãn mature theo cutoff, policy/activation thực, cross-fit nhiều block và độ bất định refit. |
| 7 | RI-09/10. Có APF read-side, resource/capacity và dossier theo phạm vi. | Cặp slot/policy cùng vốn, horizon và chi phí, multi-timeframe `INT-09` và no-midboarding `ALC-05`. RI-10 giữ `PLAN_ONLY`. |
| 8 | RI-07/08/10. Đã đăng ký các đề xuất workload có giới hạn và quyền cần xin. | Từng replay/optimizer chỉ thực hiện sau khi xác định archive thiếu và có duyệt riêng. |
| 9 | RI-12. Có frozen reducer, catalog, APF index và các giới hạn đầu vào đã đo. | Chính sách duplicate key/pointer, bộ nhớ parse/output, Mode 1/4/5 và reactive/native workload với tập output tương ứng. |
| 10 | RI-11. Có dossier trên bản cài và sáu bàn giao pilot theo phạm vi. | Originals, kết quả family/interaction và nghiệm thu usability độc lập. |
| 11 | RI-F. Protocol đóng băng, đã rehearse local. | 10 binding holdout, người duyệt độc lập và quyền xem. Hiện **0 lần xem, 0 lần đọc outcome độc lập**. |
| 12 | RI-12. /106 có APF Parquet, response parity và rollback /99. /107 có ứng viên ghép, sdist, hai wheel giống byte, 83 ca trên mỗi trong ba vai trò và 4 phép kiểm descriptor hiện hành/liền trước. | Native/runtime và cold có phạm vi trên tuple cuối, originals, 29 signoff, CI, merge và phát hành. |

Có checkpoint local cho cả 12 phase. Register đã commit qua /106 có
216 yêu cầu, 120 biên nhận và 707 đối chiếu. 210 mục có bằng chứng
trong phạm vi, sáu mục chưa xác lập gồm `TAG-08`, `ALC-05`, `INT-02`,
`INT-09`, `V11-01` và `V11-16`. Handoff, build và kiểm cài đặt /107 có
biên nhận riêng. Roster runtime tài chính/native RI đầy đủ gần nhất
theo register là /99. Trên /107, toàn bộ hash dependency được quan sát
ở phép chạy APF /106 trùng khớp. Biên nhận APF chạy thật vẫn thuộc /106.
[Unified plan RI](implement.md#ri-full-closure-12x5) ·
[Guide RI §11.1](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#v12-delivery) ·
[Owner và quyết định](implement.md#ri-full-closure-owner-decisions) ·
[Register /106](../docs/upgrades/ri/ri-full-closure-p12-review-register-106.md) ·
[Biên nhận cài đặt /107](../docs/upgrades/ri/ri-full-closure-p12-installed-cumulative-confirmation-107.json) ·
[Protocol RI-F](../docs/upgrades/ri/ri-confirmation-protocol.json)

## 3. Q121 — Mục tiêu, tiến độ và phạm vi còn lại

Q121 V1.4 giữ 16 phase và 96 work packages gốc. Mục tiêu là cung cấp
economics nhất quán cho order, account, fill, package nhiều chân,
metrics và APF trên các endpoint được hỗ trợ. Guide §33 và §43 ánh xạ
các phase, yêu cầu và delta V1.4. Phase 01–07 đặt nền typed contracts,
FFI, ledger, funding, product và margin. Phase 08–12 phụ trách order,
liquidity, lifecycle và Arb. Phase 13–15 nối APF, WFO và metrics.
Phase 16 giữ qualification của source, bản cài và release candidate.
Unified plan ghi nghiệm thu local theo phạm vi, với cost review ở
Q121-03, disposition hiệu năng ở Q121-15 và các profile vẫn có giới
hạn theo phase.

| Phạm vi trong guide | Minh chứng trong commit | Phần còn mở |
| --- | --- | --- |
| Q121-08–10 · Orderbook, matching, lifecycle | `1f159c5` depth epoch theo tick/band, `45817ef` signed replenishment, `c66928d` depth quote FOK, `9ebc46e` freshness và atomicity. `ea03f7a` (/106) gắn modeled IOC/FOK vào match event và receipt clock riêng. | Queue/latency và calibration, venue profile, partial/async ngoài các tuple đã kiểm. |
| Q121-03/15/16 · Rust, FFI, WFO | `9141dd8` target-WFO parity, prefix và snapshot ownership, `14b4760` FFI của package trên wheel, `1be353f` recorded-policy native. /107 có capability và mixed-native guard tương ứng. | R04 đối chiếu output/scoring/work của whole public WFO, R05 strict `INCONCLUSIVE`, R07 ownership/applicability, R08 final artifact/handoff. |
| Q121-11/12 · Arb package, spread, RFQ, hedge | `ce4068a` harden package, `6f67fa3` package execution và FFI hold, `7ff1fe9` outcome của spot conversion từ fill sở hữu. | Từng profile cho family, native spread/RFQ, hedge/margin, thanh khoản và toàn bộ joined account. |
| Q121-04–07/13–15 · Metrics và endpoint | `7b45d1e` native executed outcomes vào official metrics, `ac2bbc1` kiểm accounting/matching cross-endpoint, `7b10c5e` giữ signed PnL/cost, `1bbbcbf` chốt cash ngay trước đầu cửa sổ inclusive. | Outcome population và restore tổng quát, FX/funding/hedge ngoài các profile đã chứng minh, performance theo workload và output tương ứng. |
| Q121-16.7/16.8 · Nghiệm thu cuối | Follow-up 16.1–16.6 có disposition local được chấp nhận. /107 `bb3b74d` giữ zero-delta confirmation và correction của fill gốc. Mỗi vai trò source/direct/sdist-built qua 230 ca, gồm 23 test ID từng lỗi trên /106. | 16.7 và 16.8 vẫn mở. Tiếp tục đóng correctness, portfolio margin, partial execution, async, FX, hedge, checkpoint và các yêu cầu final manifests/docs/privacy/migration. CI, merge, phát hành cần duyệt riêng. |

Xem bản `upgrade/implement.md` tại worktree Q121, phần phase map và
Q121-16.7/16.8. Dùng `docs/upgrades/q121-16/CURRENT_ACCEPTANCE_STATUS.md`,
`GENERAL_COMPLETION_REQUIREMENTS.md`, `OHLCV_EXECUTION_MATRIX.md` và
`SESSION_HANDOFF_2026_11_24.md` trên chính nhánh Q121 để đối chiếu
trạng thái, profile và hồ sơ nghiệm thu.
/108 là phần đang được owner kiểm chứng tại snapshot. Lần chọn nền
tiếp theo phải xác định commit, receipt và phạm vi liên quan.
[Guide Q121 V1.4 §33](QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-33) ·
[RI xác thực terminal Q121 /107](../docs/upgrades/ri/ri-full-closure-p01-handoff-cumulative-confirmation-107.md)

## 4. OMA — Đã có gì và bắt đầu ở đâu

Guide `QBT-OMA-UPGRADE-V1.2` đã được track trong worktree OMA tại
`upgrade/QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md`.
SHA-256 `931f1c121a75976f8ae444fa72df8c3f66e2a4b01ffb6e33674aa6a9d431b12e`.
Guide §16.3, §17 và §19 gắn 12 track, 84 work packages và 188 yêu cầu
vào kế hoạch và gates. Đọc guide tại chính worktree OMA, kèm
`upgrade/implement.md` từ mục OMA và
`docs/upgrades/oma/oma-01-report.md`.

- `8bd3491` đăng ký worktree và cleanup. `de82b20` làm source
  binding và census. `ef2424a` hoàn thiện kế hoạch cho 12 track.
  Census ghi 17 method, 35 symbol, 22 tham chiếu test và 12 fixture
  synthetic. BAR1M vẫn cần binding tùy chọn vào public route hiện hữu.
- `8e6d84c` tích hợp nguồn Q121 /106. `8ab79ce` ghi nghiệm thu
  A/B, gồm bốn cấu hình cài kiểm origin, SDK, ABI, stream V2 và
  current/predecessor guard ở phạm vi trước khi tạo phiên native.
- `2afa445` hoàn tất Action C đọc tĩnh trên nền OMA /106. C dùng
  /107 để định phạm vi ảnh hưởng tới confirmation, reject, correction,
  checkpoint và consumer. Biên nhận ghim 26 digest, năm nhóm route
  và năm file test. Journal đề xuất D1 tích hợp source /107.
  OMA-01 toàn phạm vi còn mở.
- Ba cổng còn lại cần đúng owner và bằng chứng. Dynamic Grid cần
  source, params, data grant và trace original D0 hoặc disposition
  được chấp thuận. Venue/comparator cần profile OKX/Binance hiệu lực
  theo ngày và Nautilus source/wheel/license cho giao hợp đồng.
  Active recorded/runtime và restore cần định danh bộ artifact và
  được duyệt theo phạm vi riêng. OMA-02 có quyết định mở phase riêng.

Nếu maintainer duyệt D1, tích hợp terminal /107 lên nhánh OMA hiện
có theo lịch sử đã ghi và kiểm lại source/ABI cùng ba unified plan.
Giữ /106 A/B làm biên nhận và mốc rollback. Duy trì SDK ổn định,
BAR1M opt-in trên route hiện có và ba phạm vi valuation, execution/risk,
diagnostics theo guide. OKX giữ thẩm quyền cho policy OKX, Binance
là profile thứ hai, Nautilus là tham chiếu kiến trúc/lifecycle và
differential trong giao hợp đồng.

## 5. Giao thức phối hợp ba nhánh

| Cặp mốc đã đối chiếu | Phần giao Git và kết quả ghép thử |
| --- | --- |
| Q121 /107 ↔ RI `fcdc7cd` | `upgrade/implement.md` và `src/quantbt/metrics/reporting/ledger.py` ghép ba chiều sạch. Unified plan Q121 có chỉnh sửa đang làm và bản RI guide chưa track bên Q121 cùng hash với RI. |
| Q121 /107 ↔ OMA `2afa445` | Chỉ giao `upgrade/implement.md` trên committed tips từ /106. Ghép plan thử sạch và giữ section OMA, gồm Action C và D1. Chụp lại phần Q121 đang làm ở checkpoint tiếp theo. |
| RI `fcdc7cd` ↔ OMA `2afa445` | Ledger ghép sạch. Có một hunk conflict ở phần thêm cuối `upgrade/implement.md` và một hunk ở `.gitattributes`. Cách ghép đã thử giữ kế hoạch Q121+RI, chèn nguyên section OMA theo anchor, giữ mỗi thuộc tính guide đúng một lần. Các anchor mẫu kiểm được duy nhất cùng mục Q121 /107. |

| Hợp đồng giao nhau | Owner, thứ tự và ca cần kiểm trên đúng artifact |
| --- | --- |
| `reduce_ledger`, `produce_completed_outcomes`, `retain_campaign_economics`, cutoff và opening cash | Q121 sở hữu facts, canonical reducer và cách phân loại action theo ACC-01. RI sở hữu conditional risk, dossier/APF và downstream parity. OMA sở hữu oracle đối chiếu actual fill/fee/debt. Chốt producer trước rồi kiểm signed totals, cùng population, reporting window/carry-in, Python/Numba và parity phía đọc. |
| `ExecutionPlan`, `run_financial_replay`, `NativeFinancialStreamSessionV2`, checkpoint và native capability | Q121 sở hữu ABI, matcher và facts của execution/receipt/correction. OMA sở hữu profile, binding, feasibility và oracle. RI sở hữu reader và provenance. Kiểm current/predecessor, empty stream, IOC/FOK, confirmation, reject, delayed correction, no double counting và restore được duyệt. |
| Account resources, margin, phí/FX, hedge, Arb và slot | Q121 sở hữu ledger, physical reserves, fill và settlement của package. OMA đặc tả venue/risk và kiểm hard constraint qua đường gọi hiện có. RI tiêu thụ facts theo quyền và cutoff. Dùng cùng vốn, horizon, chi phí và attempt set cho kiểm chứng downstream. |
| BAR1M, public SDK, prepared WFO/reactive | OMA sở hữu yêu cầu opt-in, ambiguity và oracle. Q121/endpoint và WFO owners sở hữu route, clock, cache identity và scheduler/evaluator. RI đọc bằng chứng đã có. Kiểm default, opt-in, thiếu dữ liệu/capability, timing, retention/output và chi phí đối sánh theo phạm vi duyệt. |

1. Trước khi sửa vùng dùng chung, đồng bộ nền hoặc commit, đọc ba bản
   `AGENTS.md`, handoff và các section `upgrade/implement.md` liên quan.
   Ghi refs, SHA, working/staged/untracked paths, terminal receipt và
   artifact identities. Đối chiếu với các owner đang làm.
2. So từng cặp qua merge base và đối chiếu cả những thay đổi đang làm.
   Ghi phần giao theo file, symbol, schema/capability, clock,
   population và quyền data. Đưa checkpoint và các test bị ảnh hưởng
   vào plan hoặc phase report. Chốt một owner sửa producer và thứ tự.
3. Khi có conflict, ghi base/left/right và giữ preimage. Thử ghép trong
   lane tích hợp riêng sau khi được duyệt. Với tracker, ghép theo
   anchor và kiểm link/checkpoint. Với guide, giữ nguyên bytes và
   thuộc tính whitespace với đúng đường dẫn. Với source, thống nhất
   hợp đồng trước, giữ test của cả hai phía và kiểm staged diff.
4. Thứ tự thông thường là Q121 chốt producer, OMA/RI đồng bộ riêng
   trên mốc đã duyệt, rồi kiểm test bị ảnh hưởng theo từng owner.
   Hợp đồng joint cần parity trên tuple đã đồng bộ. Tiếp tục phần
   độc lập trong scope đã duyệt. Bản ghép thử trong handoff chỉ kiểm
   văn bản và các marker; nghiệm thu hành vi dùng biên nhận riêng.
5. Mỗi phase ghi commit, scope, expected/observed evidence, nghiệm
   thu, debt, gap, owner, cleanup và quyết định tiếp theo. Quy tắc
   đã có trong AGENTS của RI và unified plan OMA. Khi chuẩn bị phase
   giao nhau, ghi xác nhận của owner Q121 vào phase report và đề
   nghị session Q121 dẫn lại cùng checkpoint trong bản plan của họ.

```bash
repo=/root/bobby/pool_alpha/quantbt
ri="$repo/upgrade/local/ri-v1.2"
oma="$repo/upgrade/local/oma-v1.2"
git -C "$repo" worktree list --porcelain
for wt in "$repo" "$ri" "$oma"; do
    git -C "$wt" status --short --branch
    git -C "$wt" log -8 --oneline
    git -C "$wt" diff HEAD --name-status
done
q_ref=refs/heads/feat/v1.2.1-economics-apf
ri_ref=refs/heads/feat/regime-intelligence-v1.2
oma_ref=refs/heads/feat/oma-institutional-simulation-v1.2
for pair in "$q_ref $ri_ref" "$q_ref $oma_ref" "$ri_ref $oma_ref"; do
    read -r left right <<< "$pair"
    base=$(git -C "$repo" merge-base "$left" "$right")
    git -C "$repo" log --left-right --oneline "$left...$right"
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

> Bạn phụ trách **QuantBT OMA Institutional Exchange Simulation Upgrade
> Guide V1.2**, Document ID `QBT-OMA-UPGRADE-V1.2`. Tiếp tục tại
> `/root/bobby/pool_alpha/quantbt/upgrade/local/oma-v1.2` trên
> `feat/oma-institutional-simulation-v1.2`. Đọc guide tôi bàn giao và
> đối chiếu SHA-256 ở §4. Đọc handoff tại
> `/root/bobby/pool_alpha/quantbt/upgrade/local/ri-v1.2/upgrade/QUANTBT_PARALLEL_OMA_HANDOFF_V1_2_VI.md`
> cùng ba unified plan, AGENTS, docs ownership và runbook cleanup.
>
> Trước tiên, kiểm tra HEAD và working/staged/untracked paths của cả
> ba worktree. Báo kết quả OMA-01 đã có và các gate còn mở. OMA đã
> được gắn nền /106 với nghiệm thu A/B/C theo phạm vi. Đọc Action C và D1 trong
> plan OMA. Nền đề xuất cho D1 là Q121 /107
> `bb3b74dfae594f21b8a58f73ca5733f31cbd102a`. Đối chiếu terminal
> mới hơn nếu đã xuất bản. Trình SHA và phạm vi đồng bộ cụ thể
> trước khi thực hiện. Scope D1 là tích hợp nguồn local, giữ
> history OMA, xử lý plan/guide theo §5, xác thực source/ABI và
> cập nhật ma trận test bị ảnh hưởng.
>
> Mục tiêu là gắn institutional policy và feasibility vào
> `ExecutionPlan`, SDK, matcher, margin/account ledger và
> outcome producers hiện có. Chứng minh chuỗi trigger, admission,
> match, posting và receipt theo từng clock. Giữ actual fill,
> reject, missed fill, partial, liquidation, debt và failure
> trong kết quả đã hạch toán. Giữ BAR1M opt-in cùng quyền dữ liệu,
> path/ambiguity, venue profile và legacy default theo guide.
> Dùng Q121 cho facts/ABI và RI cho hợp đồng consumer.
>
> Giữ 12 track OMA, 16 phase Q121 và 12 track RI. Với mỗi scope
> được mở, lập map requirement → public route → source/symbol →
> owner → clock/capability → evidence/gap → test/exit. Kiểm nội dung
> codebase thực trước khi triển khai. Ghi sai khác giữa guide và
> source, đề xuất phương án tái sử dụng, budget và cleanup inventory.
> Mỗi phase ghi commit, nghiệm thu, debt, gap, owner và phần cần
> duyệt tiếp. Active runtime/restore, dữ liệu mới, replay/optimizer,
> OMA-02, thay default/version, account mode/leverage, vay, live
> trading, CI, merge và phát hành cần quyết định riêng theo phạm vi.
