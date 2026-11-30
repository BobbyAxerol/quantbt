# Bàn giao song song QuantBT Q121, RI và OMA V1.2

Snapshot Git ngày 30/11/2026 UTC. OMA đã có worktree và bản guide V1.2
để session OMA đối chiếu source và đề xuất phase đầu.

## 1. Worktree, nhánh và mốc đối chiếu

| Chương trình | Nhánh | Worktree | SHA kiểm tra |
| --- | --- | --- | --- |
| Regime Intelligence V1.2 | `feat/regime-intelligence-v1.2` | `/root/bobby/pool_alpha/quantbt/upgrade/local/ri-v1.2` | `4d700e651593746face602123fbdd4df4886a9a5` trước cập nhật handoff. Ứng viên ghép tĩnh trên Q121 /103 là `82084e689269c24befe46249b34f9c1387999a99`. |
| QuantBT 1.2.1 V1.4 | `feat/v1.2.1-economics-apf` | `/root/bobby/pool_alpha/quantbt` | `9ebc46e4673b1702073c08ca120d1f286471895d`, terminal Q121 /103. |
| OMA Institutional Exchange Simulation V1.2 | `feat/oma-institutional-simulation-v1.2` | `/root/bobby/pool_alpha/quantbt/upgrade/local/oma-v1.2` | `8bd349107eecd76eb10d35280e7588dba2bc8e79`, một commit baseline/cleanup trên Q121 /102 `f97613b6e73bb62ad6e60395e5575af1aa0d3c54`. |

Worktree detached `upgrade/local/q121-16-7-owner-followup` hỗ trợ 16.7.
Worktree gốc trong bảng là đầu mối producer Q121. Mỗi nhánh giữ bản
`upgrade/implement.md` riêng. Đọc bản đang sửa ở đúng worktree và dùng
`git show <SHA>:upgrade/implement.md` để truy checkpoint đã commit.

## 2. RI — Goal, đối chiếu guide và việc còn lại

Goal `ri-full-closure-12x5` gồm 12 phase và 60 bước. Mục tiêu là đưa
account, trial và quyết định có nguồn gốc và cutoff rõ ràng vào bốn luồng
của guide §11.1. RI-Q làm Quick dossier và attribution. RI-R làm chẩn đoán
trên trial đóng băng. RI-F đánh giá forward và tách xác nhận độc lập.
RI-P dùng APF để đánh giá đóng góp, rủi ro và chính sách phân bổ. Q121
cung cấp facts của account và execution, WFO giữ evaluation/schedule,
RI sở hữu việc nối bằng chứng, attribution và verdict. Phase trong goal
là gói công việc còn lại được ánh xạ vào 12 track của guide §11.

| Phase của goal | Track / đã có theo phạm vi biên nhận | Còn mở |
| --- | --- | --- |
| 1 | RI-01/12. Source binding /102, A01–A16, 40 mục V1.1 và 31 thao tác guide. Xác thực producer /103 trong `73834d5`. | Bằng chứng gốc A01/A04/A06 và nghiệm thu toàn phạm vi `INT-02`, `V11-01` trên tuple cuối. |
| 2 | RI-02/12. `8fb7fac` kiểm chuỗi custody qua /102. Checkpoint producer /103 ghi 539.834 keys. | 15.988 đường dẫn thiếu và 3 đã thay đổi, chưa có đường dẫn thay thế được kiểm theo hash. Quyền và bản gốc do custodian cấp. |
| 3 | RI-02/03. Quick clock, cutoff và tape quy tắc, cùng kiểm thử forecast có phạm vi. | HMM/filter `TAG-08` còn disabled theo guard. Cần giữ kiểm chứng clock và không nhìn trước trên candidate cuối. |
| 4 | RI-04. Quick attribution, returns, episode, và các lát cắt flow/FX/canonical growth. | Flow/FX/funding trên profile rộng hơn và kiểm chứng lại cho các dependency bị ảnh hưởng. |
| 5 | RI-05. Diagnostics về exposure, transition, chi phí và recovery theo scope có bằng chứng. | Account native, observer, margin/grid layer gắn actual fill, terminal populations và stale extrema. |
| 6 | RI-06/07/08. Frozen common bank, geometry, cross-fit và lát cắt Mode 4/5 đã lưu. | Capture ID, nhãn đủ điều kiện theo cutoff, actual activation/policy, multi-block cross-fit và refit uncertainty. |
| 7 | RI-09/10. APF read-side và khảo sát capacity/risk có biên nhận. | Cặp slot/policy cùng vốn, horizon và chi phí, multi-timeframe route và no-midboarding. RI-10 giữ `PLAN_ONLY`. |
| 8 | RI-07/08/10. Có các đề xuất workload có giới hạn và dữ liệu cần xin. | Chạy mới từng replay/optimizer khi archive thiếu và có phê duyệt riêng cho từng cặp. |
| 9 | RI-12. Frozen reducer, catalog, APF index và bộ giới hạn có kiểm thử. `af5b6e3` giảm 33,3% đỉnh allocation ở fixture JSON lồng, kiểm 9 ca trên source và từng wheel /101. | Giới hạn parse/output trên dữ liệu lớn, chính sách duplicate key/pointer, WFO Mode 1/4/5 và reactive/native đối sánh đủ output. |
| 10 | RI-11. Dossier cài đặt và sáu bàn giao pilot có phạm vi. | Bằng chứng thực còn thiếu và xác nhận usability độc lập theo từng family và interaction. |
| 11 | RI-F. Protocol khóa và rehearsal local. | 10 binding holdout, reviewer độc lập và quyền xem. Số lần xem hiện tại là **0**. |
| 12 | RI-12. /99 là mốc RI gần nhất có roster runtime local đầy đủ. /101 `d8d4532` có sdist, hai wheel, Parquet, APF parity và cài lại /99 để kiểm rollback. /103 có ứng viên ghép tĩnh `82084e6`, 826 đầu vào đã đối chiếu. | Đóng gói và kiểm runtime RI /103 trên các nhánh dependency bị ảnh hưởng. Cold restore cần duyệt riêng. 29 signoff và các gate CI, merge, phát hành còn mở. |

Sổ nghiệm thu qua /102 có **216 mục, 106 biên nhận và 573 đối chiếu**.
210 mục có bằng chứng trong phạm vi. Sáu mục chưa xác lập gồm `TAG-08`,
`ALC-05`, `INT-02`, `INT-09`, `V11-01` và `V11-16`. Dùng từng biên nhận
để truy artifact, population, quyền và kết luận tương ứng.
[Unified plan RI](implement.md#ri-full-closure-12x5) ·
[Owner và quyết định](implement.md#ri-full-closure-owner-decisions) ·
[Guide RI V1.2 §11.1](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#v12-delivery) ·
[Sổ nghiệm thu](../docs/upgrades/ri/ri-full-closure-p12-review-register-102.md) ·
[Ghép tĩnh /103](../docs/upgrades/ri/ri-full-closure-p12-static-modeled-opportunity-103.md)

## 3. Q121 — Goal, đối chiếu guide và việc còn lại

Q121 giữ 16 phase của guide V1.4. Các phase 1–7 đặt nền typed units,
scheduler/FFI, account ledger, funding, product và margin. Các phase 8–12
phụ trách lifecycle, book, fill, parent-child và Arb package. Các phase
13–15 nối metrics/APF chính thức, WFO và chi phí runtime. Phase 16 xác
nhận nguồn, wheel/sdist/native và phạm vi handoff. Phase 16 đã nghiệm thu
local theo phạm vi ghi trong unified plan. Follow-up 16.7 và 16.8 đang
mở. Goal của owner là hoàn thành outcome/restore tổng quát và native
margin, partial, async, FX, hedge trên các endpoint được hỗ trợ.

| Khu vực / guide | Commit và minh chứng gần nhất | Còn mở |
| --- | --- | --- |
| Q121-08–10, orderbook, matching và lifecycle | `c66928d` quote-FOK residual ở depth, `1f159c5` depth epoch theo tick/band, `45817ef` signed replenishment, `f97613b` reserve theo tick có thể khớp, `9ebc46e` tuổi opportunity và quote-FOK atomicity. | Queue/latency thực và calibration, partial/async cùng các policy/route ngoài ca đã kiểm. |
| Q121-03/15/16, native & FFI | `9141dd8` target-WFO, snapshot và prefix ownership. `14b4760` package/native FFI và wheel. /103 có handshake `order_modeled_opportunity_eligibility_v1` trên replay và stream, cùng các ca restore và mixed-native bị từ chối. | Ownership/lifetime của snapshot, callback, worker và prepared state theo tải tương ứng. Tổng quát restore và matrix source/native/wheel cuối. |
| Q121-11/12, Arb package, hedge | `ce4068a` package execution, `6f67fa3` package/FFI capacity hold, `7ff1fe9` spot conversion outcomes. | Main Arb/orderbook/FFI tracks hiện giữ theo quyết định của owner. Mở rộng family, hedge nhiều chân, thanh khoản và native liquidation cần đúng grant và acceptance. |
| Q121-04–07/13–15, metrics, endpoint và APF | `7b45d1e` đưa native executed outcomes vào official metrics, `ac2bbc1` cross-endpoint readback. /96–/101 giữ actual receipt, fee/FX và funding qua các owner được kiểm. | General outcome population, ledger tiếp tục theo input, currency/FX/hedge và restore ngoài các profile đã chứng minh. OHLC/OLHC là declared paths và Nautilus có scope opt-in riêng. |
| Q121-16.7–16.8, nghiệm thu | /103 có 158 ca source, 16 ca trên mỗi wheel, 1.035 Rust engine và 47 product qua, 12 engine ignored. Các bằng chứng gắn native và checkpoint /103. | R04 workload đủ population, R05 strict còn inconclusive, R07 ownership/applicability, R08 final artifact/release matrix. CI, merge, release và đổi mặc định có phê duyệt riêng. |

Đọc trực tiếp ở worktree Q121, phần 16.7–16.8 của `upgrade/implement.md`
và thư mục `docs/upgrades/q121-16/` với các file
`CURRENT_ACCEPTANCE_STATUS.md`, `GENERAL_COMPLETION_REQUIREMENTS.md`,
`OHLCV_EXECUTION_MATRIX.md` và `NATIVE_MODELED_OPPORTUNITY_ELIGIBILITY_REPORT.md`.
[Guide Q121 V1.4](QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md) ·
[Biên nhận RI xác thực producer Q121 /103](../docs/upgrades/ri/ri-full-closure-p01-handoff-modeled-opportunity-103.md)

## 4. Nền OMA và trạng thái đăng ký

OMA đã được checkout ở /102. Commit `8bd3491` chỉ thêm phần đăng ký
OMA và inventory/cleanup vào unified plan. Sau checkpoint đó, guide
`QBT-OMA-UPGRADE-V1.2` xuất hiện trong worktree OMA dưới dạng file
chưa track `upgrade/QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md`.
SHA-256 quan sát được là
`931f1c121a75976f8ae444fa72df8c3f66e2a4b01ffb6e33674aa6a9d431b12e`.
§16.3 giữ 12 tracks và 84 work packages. §17 ghi 188 requirements.
§19.1 quy định thứ tự tích hợp và §19.5 khóa SDK/default-off.
Source binding, kiểm thử engine và release là các cổng tiếp theo.

**Nền mục tiêu đề xuất** Q121 /103
`9ebc46e4673b1702073c08ca120d1f286471895d`. Đây là nền producer mới nhất
đã chốt ở snapshot, có đúng boundary về freshness, order reserve và quote
FOK mà OMA cần, cùng các công việc về account, native FFI và package từ
/102. Tổ tiên Git chung giữa RI và Q121 là
`353fa519fdd9aaa49270c758d783a00d9a39d949` để audit. RI cung cấp hợp đồng
consumer thông qua guide, diff và biên nhận từ worktree riêng.

Mở session tại worktree OMA hiện có. Q121 /103 và OMA `8bd3491` đã
phân kỳ một commit mỗi bên từ /102. Sau khi maintainer duyệt đồng bộ,
thử giữ block OMA trên chính /103 trong worktree tích hợp riêng, xác
minh lại diff và guide binding, rồi cập nhật nhánh OMA theo cách owner
chấp nhận. Bản đang có cho phép review guide và đối chiếu cả /102 lẫn
/103 ngay trong lúc chờ quyết định về Git.

## 5. Giao thức phối hợp ba nhánh

### Kiểm tra Git tại checkpoint

| Cặp và SHA | Phần giao Git | Dry-run unified plan |
| --- | --- | --- |
| Q121 `9ebc46e` ↔ RI `4d700e6` | Từ tổ tiên chung có 70/197 commit riêng và 411/515 file thay đổi. Commit giao nhau tại `upgrade/implement.md`. Worktree Q121 còn giao với RI ở `src/quantbt/metrics/reporting/ledger.py` và bản RI guide chưa track. Hai bản guide cùng SHA-256 `8f81745465ed3c954cf06e54a3a0b57ffab8d997424d13818735e86f8a4b2b96`. | Ghép ba chiều chạy được trên các blob đã commit và các bản worktree quan sát được. Giữ block Q121 /103, RI /103 và goal RI. |
| Q121 `9ebc46e` ↔ OMA `8bd3491` | Cùng sửa `upgrade/implement.md`. OMA thêm 68 dòng cuối file. | Ghép ba chiều chạy được, giữ block Q121 và OMA. |
| RI `4d700e6` ↔ OMA `8bd3491` | Cùng thêm section vào cuối kế hoạch so với tổ tiên chung. | Có một hunk conflict. Đã thử ghép bản Q121 + RI trước, rồi đặt nguyên block OMA 68 dòng theo anchor. Cả sáu dấu mốc cần giữ xuất hiện đúng một lần, không có conflict marker hay duplicate anchor mới. |

### Phần giao theo symbol và hợp đồng

| Phần giao | Owner đề xuất, thứ tự và kiểm tra chịu ảnh hưởng |
| --- | --- |
| `reduce_ledger`, `recorded_net`, `collect_actions` và `campaign_economics` | Q121 đang sửa ACC-01 về tổng PnL/fee có dấu và phân loại closed action trong `ledger.py`, `action_population.py`, `amounts.py`. RI `0c1b9bb` dùng `retain_campaign_economics=True` trong `regime_conditional_risk.py`. Ghép văn bản `ledger.py` chạy được. Chốt arithmetic/population/provenance với owner Q121 trước, rồi xác nhận RI vẫn giữ campaign payload và quy tắc cùng population. Chạy lại các ca ACC-01 trên Python/Numba, closed trade/action, RI conditional risk, dossier/APF và parity nếu artifact bị ảnh hưởng. OMA dùng kết quả canonical khi kiểm fill/fee/debt và closed action. |
| `ExecutionPlan`, `run_financial_replay`, `NativeFinancialStreamSessionV2`, native descriptor và checkpoint | Q121 sở hữu ABI và producer. OMA sở hữu profile, policy/feasibility và oracle. RI đọc provenance. Q121 chốt tiếp nhận, book/age, reserve → fill → settle, phiên bản checkpoint và venue capability trước consumer. Kiểm lại typed envelope, component và empty stream, FOK/IOC, depth, account facts, mixed native và các case restore được duyệt. |
| Account resources, margin, fees, FX, hedge và Arb | Q121 giữ ledger/matcher/atomic package. OMA gắn semantics theo profile vào route hiện có và kiểm từng hành vi actual bằng literal account oracle. RI dùng facts theo quyền, clock, scope và attempt population. Đồng bộ producer trước khi chạy kiểm chứng account và canary APF. |
| BAR1M, OKX/Binance và prepared WFO/reactive | OMA sở hữu yêu cầu profile, timing/ambiguity và oracle. Q121 và owner WFO/endpoint giữ route, `ExecutionPlan`, cache identity và fallback/error. Tập test gồm default hiện hành, opt-in, reject/fallback, event clocks, đầy đủ output và chi phí đối sánh khi được duyệt. |
| Unified plan và release | Mỗi nhánh có section/anchor riêng. Giữ source, receipt, trạng thái cổng và owner của cả ba. Tích hợp theo thứ tự Q121 producer → tính năng consumer OMA/RI đã duyệt → kiểm parity trên artifact chung khi cần. |

1. Trước khi sửa vùng dùng chung, đồng bộ nền hoặc commit, đọc status,
   commit logs, unified plan và handoff của cả ba worktree. Ghi đúng SHA,
   dirty paths, terminal receipt và tiến trình liên quan ở checkpoint.
2. So từng cặp với merge base, cộng diff chưa commit. Ghi cả file, symbol,
   version field, clock, population, capability và hợp đồng dùng chung.
   Đưa phần giao và kiểm chứng bị ảnh hưởng vào plan hoặc phase report.
3. Thống nhất một owner cho thay đổi producer và thứ tự tích hợp. Owner
   chốt artifact/biên nhận trước, consumer gắn đúng source/core/native rồi
   chạy lại test bị ảnh hưởng. Các phần độc lập tiếp tục theo phạm vi duyệt.
4. Dùng worktree tích hợp riêng khi có conflict. Lưu preimage và hợp nhất
   theo hunk. Giữ thay đổi hợp đồng ở producer và bảo toàn cả hai nhóm test.
   Với tracker, ghép theo anchor, giữ checkpoint lịch sử, kiểm link và ghi
   cách giải quyết vào commit. Các worktree đang phát triển giữ dirty changes.
5. Mỗi báo cáo phase ghi scope, expected/observed tests, SHA/artifact, trạng
   thái, debt, gap, owner, cleanup và quyết định xin duyệt tiếp. Các session
   dùng checkpoint này mỗi lần thay đổi. RI đã có quy tắc trong `AGENTS.md`,
   OMA đã ghi ở `8bd3491`. Q121 có rule về phân quyền phase trong unified
   plan. Khi mở phase giao nhau, ghi xác nhận của owner Q121 vào báo cáo.

Các lệnh đọc sau xác nhận lại refs và trạng thái trước mỗi lần phối hợp.
Lặp so sánh cho Q121–RI, Q121–OMA và RI–OMA.

```bash
root=/root/bobby/pool_alpha/quantbt
ri="$root/upgrade/local/ri-v1.2"
oma="$root/upgrade/local/oma-v1.2"
git -C "$root" worktree list --porcelain
for wt in "$root" "$ri" "$oma"; do
    git -C "$wt" status --short --branch
    git -C "$wt" log -8 --oneline
    git -C "$wt" diff HEAD --stat
done
q_ref=refs/heads/feat/v1.2.1-economics-apf
ri_ref=refs/heads/feat/regime-intelligence-v1.2
common=$(git -C "$root" merge-base "$q_ref" "$ri_ref")
git -C "$root" log --left-right --oneline "$q_ref...$ri_ref"
git -C "$root" diff --name-status "$common" "$q_ref"
git -C "$root" diff --name-status "$common" "$ri_ref"
```

[Quy tắc RI](../AGENTS.md#parallel-upgrades-and-phase-review) ·
[ExecutionPlan](../docs/architecture/execution-plan.md) ·
[Strategy/engine](../docs/adr/ADR-RP-002-strategy-engine-boundary.md) ·
[WFO schedules](../docs/adr/ADR-RP-005-wfo-optimizer-schedules.md) ·
[Runbook build và cleanup](../docs/BUILD_TEST_CLEANUP.md)

## 6. Prompt dán vào session OMA

> Bạn phụ trách **QuantBT OMA Institutional Exchange Simulation Upgrade
> Guide V1.2**, Document ID `QBT-OMA-UPGRADE-V1.2`. Mở worktree hiện có
> `/root/bobby/pool_alpha/quantbt/upgrade/local/oma-v1.2` trên nhánh
> `feat/oma-institutional-simulation-v1.2`. Đọc và ghim đúng guide đầy
> đủ tôi bàn giao. Đường dẫn và hash quan sát được ở §4 của handoff.
> Đọc handoff này, `AGENTS.md`, ba bản `upgrade/implement.md`,
> Q121 V1.4, RI V1.2, docs ownership và runbook cleanup. Handoff ở
> `/root/bobby/pool_alpha/quantbt/upgrade/local/ri-v1.2/upgrade/QUANTBT_PARALLEL_OMA_HANDOFF_V1_2_VI.md`.
>
> OMA ở `8bd3491` trên Q121 /102 tại snapshot. Đối chiếu cả /102 và
> terminal Q121 /103 `9ebc46e4673b1702073c08ca120d1f286471895d`.
> /103 là nền đề xuất sau khi xác nhận với tôi, kèm cách giữ nguyên
> commit baseline/cleanup. Kiểm status/commit/owner của Q121 và RI trước
> mỗi thay đổi giao nhau. Theo dõi ACC-01, native opportunity/FOK và
> hợp đồng result, ghi phần giao và thứ tự vào unified plan OMA.
>
> Mục tiêu là gắn policy và feasibility vào SDK và `ExecutionPlan`,
> matcher, margin/account ledger và outcome producers hiện có. Intent
> chỉ có thể thành actual execution khi account, resource, order
> lifecycle và market state cho phép. Chứng minh actual fills, phí,
> reject, missed fill, partial, debt và liquidation bằng facts có
> provenance. Tách trigger, admission, match, posting và report theo
> đúng clock. BAR1M opt-in với giới hạn dữ liệu, path và ambiguity đã
> công bố. OKX là profile chính và Binance là profile thứ hai.
> NautilusTrader dùng để tham chiếu kiến trúc, lifecycle và differential
> trên giao của hai hợp đồng. Chính sách margin OKX lấy authority từ
> profile OKX và literal account oracles.
>
> Bước đầu là source binding và kế hoạch. Lập 12 tracks OMA, giữ 16
> phase Q121 và 12 tracks RI. Với từng track, ghi requirement → public
> route → source/symbol → owner → clock/capability → evidence/gap →
> test/exit. Lập checklist theo §16.3, §17, §19.1 và §19.5. Ghim hash
> guide và SHA của dependency. Kiểm xem Q121 đã có implementation nào
> và RI đang dùng facts nào. Ghi lại mismatch, đề
> xuất mapping, budget build/test và cleanup. Trình review kế hoạch,
> base và phase đầu cho tôi. Phạm vi triển khai, đổi version/default,
> account mode/leverage, vay, giao dịch live, dữ liệu mới, replay,
> optimizer, CI, merge và phát hành cần quyết định riêng.
>
> Mỗi phase phải báo trạng thái nghiệm thu, bằng chứng, debt, gap, owner,
> commit và phần cần duyệt tiếp. Ghi rõ những gate đang chờ dữ liệu hay
> owner. Tiếp tục phần độc lập đã được duyệt.
