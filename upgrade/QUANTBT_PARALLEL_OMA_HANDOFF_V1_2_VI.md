# Bàn giao song song QuantBT Q121, RI và OMA V1.2

Snapshot ngày 30/11/2026 UTC. Tài liệu này tổng hợp nhánh đang chạy và
cung cấp prompt cho session OMA. Phần OMA đang ở mức chọn nền và
đối chiếu guide khi nhận bản đầy đủ. Maintainer duyệt nền, worktree
và phạm vi trước khi triển khai.

## 1. Hai worktree đang chạy

| Việc | Nhánh | Worktree | Mốc đối chiếu |
| --- | --- | --- | --- |
| Regime Intelligence V1.2, RI | `feat/regime-intelligence-v1.2` | `/root/bobby/pool_alpha/quantbt/upgrade/local/ri-v1.2` | `ed8b5c7e4bc9f8e433fa90c443bdfce3dd0ff861` trước commit bàn giao. Ứng viên RI đã ghép gần nhất là `d8d4532` trên Q121 /101. |
| QuantBT 1.2.1 V1.4, Q121 | `feat/v1.2.1-economics-apf` | `/root/bobby/pool_alpha/quantbt` | `f97613b6e73bb62ad6e60395e5575af1aa0d3c54`, terminal /102. Nó kế tiếp /101 `f4df279`. |

`upgrade/local/q121-16-7-owner-followup` là worktree detached hỗ trợ
Q121-16.7. Worktree gốc ở hàng Q121 là đầu mối bàn giao hiện tại.
`d8d4532` là ứng viên ghép để tạo và kiểm chứng artifact. Nhánh RI
tiếp tục chứa các commit nguồn, biên nhận và kế hoạch của RI.

Mỗi nhánh có `upgrade/implement.md` của chính nó. Đọc đúng bản bằng
`git show <SHA>:upgrade/implement.md` hoặc trực tiếp tại worktree của
nhánh, rồi đối chiếu các thay đổi chưa commit. Ở snapshot này Q121 có
một hunk local của maintainer trong kế hoạch và một bản RI guide
untracked. Follow-up modeled opportunity eligibility đang sửa
admission, depth/fill/matching, package atomic helpers, checkpoint,
transport và public financial adapter, kèm một test mới cho quote-FOK
và post-only opportunity age. Phép ghép Git dưới đây dùng hai commit
đã pin. Đối chiếu follow-up với Q121 trước khi OMA sửa những hợp đồng
này hoặc đồng bộ bản kế tiếp.

## 2. RI — Goal, tiến độ và phần còn mở

**Goal đang chạy** `ri-full-closure-12x5` gồm 12 phase và 60 bước,
tuần tự từ Phase 1. Mục tiêu là đưa phân tích regime từ dữ liệu đủ
quyền và đủ mốc thời gian tới Quick dossier, nghiên cứu trên trial đã
đóng băng, đánh giá forward và APF. RI dùng kết quả và account facts
của Q121 để xây attribution, chẩn đoán và verdict kiểm chứng được.
[Goal và tracker RI](implement.md#ri-full-closure-12x5) ·
[Guide RI V1.2](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#v12-delivery) ·
[Tiêu chí đóng](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s13)

| Phase trong tracker | Khớp guide / bằng chứng hiện tại | Còn mở để đóng toàn phạm vi |
| --- | --- | --- |
| 1–2 | RI-01/02, khóa source/artifact, map A01–A16, requirement và quyền đọc. Archive đủ điều kiện và custody đã có biên nhận. | `INT-02`, `V11-01`, A01/A04/A06 gốc, account/observer/capture, 15.988 mục gốc thiếu và 3 mục đã thay đổi. |
| 3–4 | RI-02/03/04, clock/cutoff, regime tape/provider, forecast, PnL và returns canonical. Đã kiểm phạm vi Quick, flow/FX và selected-interval growth. | HMM/filter `TAG-08` có guard disabled, profile flow/FX/funding rộng hơn và qualification trên ứng viên cuối. |
| 5–6 | RI-05/06/07/08, exposure/transition; fixed bank, geometry, cross-fit và các lát cắt Mode 4/5 đã lưu. | Native margin và grid layer gắn fill, capture ID, nhãn đủ điều kiện theo cutoff, actual activation/policy và uncertainty refit nhiều khối. |
| 7–8 | RI-09/10 cùng RI-07/08, APF read-side và ba đề xuất workload có giới hạn. | Cặp slot/policy cùng vốn, horizon và chi phí; multi-timeframe route, no-midboarding; `RI-10 PLAN_ONLY`. Từng replay/optimizer mới cần duyệt riêng. |
| 9 | Đã kiểm giới hạn láng giềng, raw catalog, frozen reducer, cache và APF index. Bản copy JSON giảm 33,3% bộ nhớ đỉnh trên fixture lồng và qua 9 kiểm tra trên source và mỗi wheel /101. | Parse/output caps rộng hơn, chính sách duplicate key/pointer, workload WFO Mode 1/4/5 và reactive/native có phép so sánh tương ứng. |
| 10–11 | RI-11 và mốc RI-F. Dossier đã có bằng chứng bản cài, sáu bàn giao pilot có phạm vi, protocol khóa và rehearsal local. | Bằng chứng pilot còn thiếu, reviewer độc lập có xác thực; RI-F còn 10 binding ngoài và **0 lần xem holdout**. |
| 12 | RI-12. /99 là mốc RI có full roster trên source và hai wheel với cold/depth controls. /101 có 826 source hashes, sdist, hai wheel trùng byte, 9 catalog tests trên mỗi wheel, Parquet và APF read-side trên cả ba vai trò, cài lại wheel /99 để kiểm rollback. | Xác thực /102 đã xong. Cần ghép source/native mới cho RI và rerun phần bị ảnh hưởng, gồm depth, account outcome và cold restore được duyệt. Hồ sơ còn 29 signoff; CI, merge, publish tách riêng. |

Sổ nghiệm thu còn **216 mục** gồm 210 mục có bằng chứng trong phạm vi
và sáu mục `TAG-08`, `ALC-05`, `INT-02`, `INT-09`, `V11-01`,
`V11-16` chưa xác lập. Bốn luồng của guide là RI-Q Quick, RI-R
Research, RI-F Forward và RI-P APF. Các con số scoped phải luôn
đi cùng mốc artifact và quyền sử dụng dữ liệu.
[Owner và bước còn mở](implement.md#ri-full-closure-owner-decisions) ·
[Sổ 216 mục](../docs/upgrades/ri/ri-full-closure-p12-review-register-99.md) ·
[Artifact /101 và rollback](../docs/upgrades/ri/ri-full-closure-p01-handoff-imported-funding-101.md)

## 3. Q121 — Goal, tiến độ và phần còn mở

Q121 giữ 16 phase của guide V1.4. Các phase 1–7 thiết lập source,
typed units, scheduler/FFI và account, funding, product, margin. Các
phase 8–12 quản lý order lifecycle, depth, fill/matching, parent-child,
Arb package và từng họ chiến lược. Các phase 13–15 nối canonical
metrics/APF, WFO và chi phí runtime. Phase 16 kiểm chứng độc lập,
source/native/wheel/sdist và nghiệm thu. Mục tiêu đang mở của session
là general outcome/restore và native margin, partial, async, FX,
hedge trên đúng các endpoint được hỗ trợ.
[Guide Q121 V1.4](QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md)

| Khu vực | Mốc Git và phạm vi đã có | Còn lại |
| --- | --- | --- |
| Orderbook, matching và order lifecycle | `c66928d` quote-FOK residual, `1f159c5` depth epoch theo tick/band, `45817ef` signed replenishment, `f97613b` dự trữ theo tick có thể khớp, IOC partial và case thị trường trên isolated/pooled cross. | Sequence, venue queue/latency và calibration cần evidence tương ứng. General partial/async, các endpoint và chính sách chưa được kiểm đủ vẫn mở. |
| Native/FFI và restore | `9141dd8` target-WFO FFI, `14b4760` package/native FFI; /102 công bố native wheel mới, capability `order_modeled_price_grid_reserve_v1` và riêng trạng thái restore pending, working off-grid và từ chối mixed ELF cũ. | Quyền sở hữu snapshot/callback/worker, tải WFO/reactive phù hợp, restore tổng quát và applicability của các artifact cuối ở 16.7–16.8. |
| Arb package và hedge | `ce4068a` package execution, `6f67fa3` package/FFI, `7ff1fe9` spot conversion outcomes. Chứng cứ đã có cho scope thực thi, ownership, cash/receipt và một số composition. | Bộ Arb/orderbook/FFI chính đang giữ theo quyết định session. Mở rộng family, hedge nhiều chân, queue/latency thực và tổng quát native liquidation theo đúng grant và capability. |
| Metrics, khớp lệnh endpoint và APF | `7b45d1e` native executed outcomes vào official metrics, `ac2bbc1` cross-endpoint readback, /96–/101 actual exit receipt, FX, transfer fees và funding clocks. | General outcome population, account currency/FX/hedge và endpoint transfer/restore ngoài scope. OHLC/OLHC giữ declared path. Nautilus hiện có scope opt-in riêng. |
| Nghiệm thu 16.7–16.8 | /102 `f97613b` có 119 source cases, 10 trên mỗi wheel, Rust 1.035 engine và 47 product cases qua, 12 engine cases ignored. Producer đã niêm phong core, native và checkpoint dispositions. | 16.7 và 16.8 vẫn mở. R04/R05/R07 và R08 cần scope, workload và release matrix hoàn chỉnh; strict observed fidelity có giới hạn đã chấp nhận ở R02. CI, merge, phát hành và đổi defaults cần quyết định riêng. |

Nguồn để đọc ngay trong worktree Q121 là `upgrade/implement.md`
tại phần Q121-16.7 và Q121-16.8, cùng
`docs/upgrades/q121-16/CURRENT_ACCEPTANCE_STATUS.md`,
`GENERAL_COMPLETION_REQUIREMENTS.md`, `OHLCV_EXECUTION_MATRIX.md`,
`migration.md`, `CROSS_ENDPOINT_READBACK_REPORT.md` và
`NATIVE_MODELED_PRICE_GRID_RESERVE_REPORT.md` trong cùng thư mục.
Biên nhận RI đối chiếu /102 giữ 539.731 custody keys và các khoảng
trống kế thừa, cả native ELF mới và guard predecessor.
[Biên nhận đối chiếu Q121 /102](../docs/upgrades/ri/ri-full-closure-p01-handoff-native-grid-102.json)

## 4. Nền đề xuất cho OMA

**Base đề xuất** Q121 /102
`f97613b6e73bb62ad6e60395e5575af1aa0d3c54`. Đây là terminal đã
có hiệu lực cho owner execution, account, native ABI và public
capability. Merge base Git của hai nhánh là
`353fa519fdd9aaa49270c758d783a00d9a39d949`. Mốc tổ tiên này hữu
ích để so xung đột. Q121 /102 mới hơn và đã có authority cần thiết
cho OMA. RI tham chiếu qua diff, guide và handoff của RI. Dùng
base khác khi maintainer chỉ định một terminal kế tiếp và review
ảnh hưởng của nó.

**Tên đề xuất** `feat/oma-institutional-simulation-v1.2`.
**Worktree đề xuất** `/root/bobby/pool_alpha/quantbt/upgrade/local/oma-v1.2`.
Sau khi maintainer duyệt và kiểm tra tên/worktree chưa tồn tại, dùng
lệnh sau trong session OMA.

```bash
root=/root/bobby/pool_alpha/quantbt
oma_base=f97613b6e73bb62ad6e60395e5575af1aa0d3c54
git -C "$root" worktree list --porcelain
git -C "$root" cat-file -e "$oma_base^{commit}"
git -C "$root" worktree add -b feat/oma-institutional-simulation-v1.2 \
    "$root/upgrade/local/oma-v1.2" "$oma_base"
git -C "$root/upgrade/local/oma-v1.2" status --short --branch
```

## 5. Giao thức phối hợp ba nhánh

**Kiểm chứng đã làm.** Từ merge base ở trên, Q121 /102 có 69 commit
riêng và 407 file thay đổi. RI `ed8b5c7` có 190 commit riêng và 500
file thay đổi. File duy nhất cùng thay đổi là `upgrade/implement.md`.
`git merge-file -p` đọc các Git blob tại đúng hai SHA và merge base,
thoát mã 0 và giữ cả block /102 lẫn block rollback RI /101. Những
con số này gắn với hai commit đã audit.

| Hợp đồng | Owner và thứ tự |
| --- | --- |
| Scheduler, book/tick, fills, fees, account/reserve, margin/liquidation, Arb atomicity, FFI/capability và checkpoint/version | Q121 sở hữu producer chung. OMA lập profile, policy và acceptance oracle. Mọi thay đổi producer chung có một owner được thống nhất và đi trước consumer. |
| SDK/front door, `ExecutionPlan`, native/wheel handshake và preparation | Q121 cùng owner endpoint/WFO giữ interface. OMA gắn profile opt-in vào route hiện có, xác nhận default, error/fallback, session and artifact identity. |
| Evidence, PIT/cutoff, canonical signed metrics, APF/dossier và verdict | Q121 cấp account/order facts và public result. RI sở hữu đọc, attribution và nghiệm thu downstream. OMA dùng kết quả cùng source identity và giữ quyền, scope, claim classes. |
| BAR1M, OKX/Binance semantics, order/resource feasibility | OMA sở hữu yêu cầu và test theo profile. Q121 tiếp tục sở hữu các mảnh kinh tế, match/transport chung. RI chỉ lấy tác động tới clock, provenance và metrics khi cần. |
| `upgrade/implement.md` và các handoff | Mỗi nhánh ghi section có anchor riêng. Tích hợp theo hunk ở worktree kiểm tra. Giữ hai checkpoint và lịch sử quyết định khi cả hai bên đã có evidence. |

1. Trước khi đụng vùng dùng chung, đồng bộ base hoặc commit, đọc Git
   status, log và handoff của cả ba worktree. Lấy exact SHA và terminal
   receipt mới nhất, ghi cả dirty paths và test/live work đã thấy.
2. So từ merge base đến từng head, cộng cả diff chưa commit. Kiểm ở
   ba lớp **file**, **symbol** và **hợp đồng**: cùng một version field,
   clock, trình tự reserve → fill → settle hoặc endpoint policy vẫn có
   thể giao nhau ở các file khác nhau. Ghi khóa overlap và test chịu
   ảnh hưởng vào unified plan hoặc phase report.
3. Phân một owner cho từng hợp đồng. Owner công bố chỉnh sửa và
   biên nhận trước. Consumer tích hợp terminal đó và chạy lại các
   kiểm tra đã được duyệt trên đúng source/native/core. Công việc độc
   lập tiếp tục theo scope.
4. Xử lý conflict trong worktree tích hợp riêng. So base/Q121/RI/OMA
   theo hunk và giữ preimage. Đối với code chung, chốt một bản theo
   owner, chuyển phần còn lại thành consumer/test và kiểm contract.
   Với tracker, hợp nhất section theo anchor, scope và receipt, rồi
   kiểm link, anchor và test liên quan. Nêu conflict và quy tắc resolution
   trong commit. Mỗi nhánh đang chạy giữ worktree và dirty changes của
   mình trong quá trình phân xử.
5. Ghi lại audit sau đồng bộ gồm base, refs, artifact/ELF SHA, profile,
   source/installed test IDs, dữ liệu và quyền, outcome scoped, debt,
   gap, owner và phê duyệt kế tiếp. Để riêng CI, merge, phát hành và
   quyền thực thi. Bản Git hiện tại cho phép kiểm tra lặp lại ở từng
   checkpoint; audit một lần chỉ chứng minh snapshot đã pin.

Lệnh đọc để chạy ở mỗi checkpoint. Khi OMA đã tạo, lặp cặp so sánh
Q121–OMA và RI–OMA với chính các refs của chúng.

```bash
root=/root/bobby/pool_alpha/quantbt
q=refs/heads/feat/v1.2.1-economics-apf
ri=refs/heads/feat/regime-intelligence-v1.2
git -C "$root" worktree list --porcelain
git -C "$root" log --left-right --oneline "$q...$ri"
base=$(git -C "$root" merge-base "$q" "$ri")
git -C "$root" diff --stat "$base" "$q"
git -C "$root" diff --stat "$base" "$ri"
git -C "$root" diff "$base" "$q" -- upgrade/implement.md
git -C "$root" diff "$base" "$ri" -- upgrade/implement.md
```

[Quy tắc RI](../AGENTS.md#parallel-upgrades-and-phase-review) ·
[ExecutionPlan](../docs/architecture/execution-plan.md) ·
[Strategy/engine boundary](../docs/adr/ADR-RP-002-strategy-engine-boundary.md) ·
[WFO schedules](../docs/adr/ADR-RP-005-wfo-optimizer-schedules.md) ·
[Budget và cleanup](../docs/BUILD_TEST_CLEANUP.md)

## 6. Prompt dán vào session OMA mới

> Bạn phụ trách **QuantBT OMA Institutional Exchange Simulation Upgrade
> Guide V1.2**, Document ID `QBT-OMA-UPGRADE-V1.2`. Đọc bản guide đầy
> đủ tôi gửi tiếp, handoff này, rules ở `AGENTS.md`, hai bản
> `upgrade/implement.md`, Q121 V1.4, RI V1.2, docs ownership và runbook
> cleanup. Tôn trọng đúng scope, owner và receipts của hai nhánh đang
> chạy. OMA giữ 12 tracks riêng. Q121 giữ 16 phase và RI giữ 12 tracks.
>
> Nền đề xuất là Q121 /102
> `f97613b6e73bb62ad6e60395e5575af1aa0d3c54`. Trước khi tạo
> worktree, kiểm tra lại exact terminal, phạm vi và phê duyệt của tôi.
> Khi được duyệt, dùng `feat/oma-institutional-simulation-v1.2` ở
> `/root/bobby/pool_alpha/quantbt/upgrade/local/oma-v1.2`. Đối chiếu
> cả Q121 và RI ở các điểm kiểm, ghi owner cho mọi phần giao và chạy
> lại các test bị ảnh hưởng sau đồng bộ.
>
> Mục tiêu là nối policy và feasibility của OMA vào SDK/ExecutionPlan,
> matcher, margin/account ledger và outcome owner đang có. Intent đi
> qua kiểm tra account, resource, lifecycle và market state; actual
> fill, fees, cash, debt, liquidation, reject, missed, partial và
> failure đều cần provenance. Tách trigger, admission, match, posting
> và nhận report ở đúng clock. Giữ mode/leverage/defaults đang có.
> BAR1M là opt-in với các giới hạn dữ liệu, path và ambiguity đã
> khai báo. OKX là profile chính, Binance là profile thứ hai.
> NautilusTrader là reference kiến trúc/lifecycle, thiết kế test và
> differential trong giao của các semantics. Margin OKX cần authority
> của profile OKX và literal account oracles.
>
> Bước đầu chỉ làm source binding và plan review. Với mỗi work track,
> lập bảng `guide → public route → source/symbol → owner → clock và
> capability → trạng thái/evidence → exit test → gap`. Chỉ ra nơi
> Q121 đã có implementation/test, nơi RI đang đọc kết quả, và các
> chỗ cần mở rộng contract. Ghim commit, guide hash, dữ liệu tổng hợp,
> budget và cleanup. Đưa 12 tracks vào một section OMA của unified
> plan trên worktree mới sau khi được duyệt. Gửi tôi lần lượt phạm
> vi, phase đầu và rủi ro giao nhau trước khi triển khai.
>
> Phê duyệt guide không cấp quyền đổi package version, sửa nhánh
> đang chạy, mở model/backend hoặc ledger thứ hai, đổi tài khoản hay
> leverage, vay, giao dịch live, dùng dữ liệu mới, chạy replay lớn
> hoặc optimizer, CI, merge hay publish. Xin duyệt cụ thể theo đúng
> gate. Báo cáo từng phase có trạng thái, bằng chứng, debt, gap, owner
> và phase hoặc quyết định cần duyệt tiếp.
