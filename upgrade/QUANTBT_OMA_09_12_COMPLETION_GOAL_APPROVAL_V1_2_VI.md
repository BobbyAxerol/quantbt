# Gói duyệt năm phase còn lại của OMA V1.2

| Mục | Phạm vi đã duyệt |
| --- | --- |
| Goal | `oma-09-12-completion-and-resource-recovery` |
| Trạng thái | `APPROVED / ACTIVE`. Maintainer đã cấp quyền theo toàn bộ [nội dung goal](#duyet-goal). Trạng thái từng phase và receipt nằm trong [unified plan](implement.md#oma-09-12-completion-goal). |
| Worktree chính | `upgrade/local/oma-v1.2` trên `feat/oma-institutional-simulation-v1.2` |
| Năm phase | OMA-09, OMA-10, OMA-11, OMA-12 và phase vận hành thu hồi tài nguyên đã có. Guide `QBT-OMA-UPGRADE-V1.2` giữ 12 track kỹ thuật. |
| Đầu ra | Năm exit có journal và commit, register 10 nhóm gap có disposition và bằng chứng kiểm lại, một ứng viên local có kết luận nghiệm thu theo tuple, exact rollback và biên nhận cleanup. |

Một lần duyệt bao trọn OMA-09–11, OMA-12 và phase thu hồi tài nguyên.
W1–W7, scope, tests và exit đã mô tả trong gói OMA-09–11 tiếp tục áp dụng.
Dùng guide SHA-256 `931f1c121a75976f8ae444fa72df8c3f66e2a4b01ffb6e33674aa6a9d431b12e`
và các ID `OMA:` trong registry chung. [Unified plan](implement.md#oma-09-12-completion-goal) ·
[Gói chi tiết OMA-09–11](QUANTBT_OMA_09_11_GOAL_APPROVAL_V1_2_VI.md) ·
[Guide §16](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma16) ·
[Acceptance §17](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma17) ·
[Checklist §19](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma19)

## Phạm vi quyền theo goal

- Duyệt trọn năm phase, gồm source binding, reuse fixtures có quyền, sửa mọi lỗi và gap thuộc scope, ca tái hiện và hồi quy, build/install offline, các đo matched trong budget, cleanup đúng inventory, báo cáo và commit local. Tự chuyển phase khi đạt dependency. Khi gặp nhiều lỗi, giữ FAIL gốc, sửa nguyên nhân và chạy lại toàn bộ người dùng hợp đồng bị ảnh hưởng.
- Dùng fixture tổng hợp, artifact, snapshot và cache offline đã được cấp cho đúng tuple. Với đầu vào do owner cung cấp sau, ghi source/hash, quyền sử dụng, mục đích và budget trước khi đọc/chạy. Các ca exact, Original hoặc differential chỉ chạy khi đủ authority đã ghi trong register. Để claim mandatory mở nếu authority còn thiếu sau khi xử lý hết phần có quyền. Các lane độc lập đủ dependency vẫn tiếp tục.
- Q121 sở hữu thực thi, risk, ledger và schema/ABI của producer. Endpoint/WFO sở hữu SDK, evaluator và lịch. RI sở hữu reader, cutoff và provenance của archive. OMA sở hữu profile opt-in, chính sách mô phỏng và oracle. OKX trước, Binance là profile riêng. Giữ version, defaults, leverage, Mode 1/4/5, nguồn facts và semantics của SDK. [ExecutionPlan](../docs/architecture/execution-plan.md) · [Strategy/engine](../docs/adr/ADR-RP-002-strategy-engine-boundary.md) · [WFO schedules](../docs/adr/ADR-RP-005-wfo-optimizer-schedules.md)
- Phê duyệt bao gồm thử nghiệm tích hợp **local và cô lập** tại OMA-12, trên hai SHA cố định ở mục dưới và exit OMA-11 đã niêm phong. Quyết định riêng vẫn áp dụng cho successor hoặc base khác, tích hợp vào các nhánh song song, đổi hợp đồng vượt owner/scope, thêm producer/backend/ledger, đổi API mặc định hay version, nguồn dữ liệu/quyền mới, network, live/credentials/tài khoản/vay/giao dịch thật, replay lớn, optimizer, vượt ngân sách, CI, push, merge chính thức, publish và release.

## Entry, candidate và điều phối ba nhánh

| Mốc | Pin hoặc điều kiện |
| --- | --- |
| OMA-09–11 | Giữ Q121 `/112` `320cc4a80213502a13287531f893ad76754d2fe2`. OMA-06–08 chốt tại `00f4411c20201850c3d8e492bf66afa8cc4f351a`, source đã chạy `3af20eaa7647192ec7d6b7db90874fcdd8c43937`. Receipt SHA-256 `8c0555e5b161352ddc98b39631880f0c252da55d8e201bf503819b415e6a9ec1` ghim hai core wheel, sdist và native wheel/ELF. Kiểm lại origin/ABI, predecessor refusal và cold restore sau khi cài mới. [Closeout](../docs/upgrades/oma/oma-06-08-goal-closeout.json) · [Pin artifact](QUANTBT_OMA_09_11_GOAL_APPROVAL_V1_2_VI.md#entry-và-thứ-tự-theo-dependency) |
| OMA-12 local | Exit OMA-11 trên `/112` làm đối chứng. Dùng Q121 `/122` `fd80034017df2cdc9c6a6cc721689429118810aa` và RI source `4f4d388dcc82ff0a90e4db7eee3ebb6e8fdff5c5`, hai parent được ghi trong receipt RI 236 ca mỗi vai trò. Ghim Git parent/tree, source diff, artifact và tests mới trên ứng viên hợp nhất. Old RI run chỉ có scope ghi trong receipt. [Q121 /122](../../../../docs/upgrades/q121-16/imported_working_order_handoff_result.json) · [RI installed /122](../../ri-v1.2/docs/upgrades/ri/ri-full-closure-p12-installed-redemption-scope-122.json) |
| Phạm vi ghép local | Staging cô lập dưới evidence root, ưu tiên detached worktree riêng của OMA. Thứ tự Q121 producer → OMA policy/tests → RI reader. Giữ action/codec và capability đã công bố hoặc dừng tại xung đột cần owner. Rà cả tests, docs, hai guide attributes và anchors. Ghi SHA/tree đã ghép và chạy lại chính nó. Worktree chính tiếp tục dùng nền `/112`. [Điều phối §19](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma19) |
| Tip dùng rà tác động | Ngày 01/12/2026 UTC, Q121 `401a5ab590e1ba644bb7f95c12e3463a0c2a362f` là `/123`, `/124` còn trong worktree. RI `75c6117bdd82208991cbdeb0df517777658e3033` đã chốt giới hạn byte đầu ra cross-fit. Nếu OMA thay population/retention liên quan, rà tương thích schema, cap và typed refusal cùng owner RI. `/123` giữ gate `BLOCKED_Q121_CUSTODY_PARENT_METADATA`. [Handoff ba nhánh](../../ri-v1.2/upgrade/QUANTBT_PARALLEL_OMA_HANDOFF_V1_2_VI.md#5-giao-thức-phối-hợp-ba-nhánh) · [Audit /123](../../ri-v1.2/docs/upgrades/ri/ri-full-closure-p01-detached-modeled-correction-123-publication-audit.json) · [RI cross-fit](../../ri-v1.2/docs/upgrades/ri/ri-full-closure-p09-crossfit-egress-122.md) |

Rà ba chiều theo merge base với cả worktree hiện hành và cặp pin đề xuất.
Q121–OMA giao 17 path, xung đột tại `rust/crates/quantbt-engine/src/orders/execution_v1/types.rs`
và `src/quantbt/core/order_execution.py`. RI–OMA giao ba path với xung đột ở
`.gitattributes` và unified plan, ledger ghép sạch về văn bản.
Q121–RI có hai path chung khi dùng pin, ba path khi tính worktree hiện hành,
đều ghép sạch. Merge base Q121–OMA là `320cc4a`; hai cặp có RI là `353fa519`.
Rà lại trước mỗi phase, edit vùng chung và commit. Hồi quy trên ứng viên ghép
phải bao gồm working-order handoff, reserve, cancel/amend/deadline, action enum và
Python lowering, STP/FOK/campaign receipt, durable restore, official population,
RI cutoff và APF reader. Guard bare-component expiry đã có lỗi phía Q121 cần
reproduce trên phạm vi áp dụng; nếu lỗi chặn claim mandatory, gate đó cần sửa
và có receipt trước khi nghiệm thu. [Owner và hồi quy chi tiết](QUANTBT_OMA_09_11_GOAL_APPROVAL_V1_2_VI.md#rà-ba-nhánh-trước-khi-thực-thi) ·
[RI review register](../../ri-v1.2/docs/upgrades/ri/ri-full-closure-p12-review-register-122-redemption-scope.json)

## Thứ tự và tiêu chí chốt năm phase

| Phase | Entry | Exit và báo cáo |
| --- | --- | --- |
| **OMA-09 Shared portfolio** | Entry `/112`, OMA-03/04/06/07/08, OMA-05 nếu PM, Q121-04/11/12/14 theo package/custody. | W1–W7. Ba yêu cầu 10k trên 20k nhận đúng hai, cash/hold/actual leg/fee/debt khớp theo clock. Kiểm atomic failure trước commit, partial/residual và settlement, STP × resources và APF/RI readback. [Scope, roster và exit](QUANTBT_OMA_09_11_GOAL_APPROVAL_V1_2_VI.md#goi-oma-09) |
| **OMA-10 Risk actions** | OMA-09 exit, producer Q121-05/07/12 và profile OMA-03/04/05/07 áp dụng. | W1–W7. Distinct breach, restriction, cancel-effective, eligible actual close/fee/posting và received trace. Kiểm phục hồi qua cancel, close10 gặp depth4 để lại6, stalled/deficit và liabilities qua restore. [Scope, roster và exit](QUANTBT_OMA_09_11_GOAL_APPROVAL_V1_2_VI.md#goi-oma-10) |
| **OMA-11 SDK và nghiên cứu** | OMA-09/10 exit, route đủ producer, Q121-13…16 và RI/APF theo tuple. | W1–W7. Public signature/default ổn định, archive và retention parity, Mode 1/4/5 và cutoff, zero implicit BAR1M và archive replay, typed refusals, phân định valuation, scenario và execution/risk. Ghim ứng viên OMA-11 để cùng chạy source và hai wheel trước khi bàn giao OMA-12. [Scope, roster và exit](QUANTBT_OMA_09_11_GOAL_APPROVAL_V1_2_VI.md#goi-oma-11) |
| **OMA-12 Nghiệm thu độc lập** | OMA-09–11 và các tuple bắt buộc đủ gate, exact recipe ở trên, manifest reviewer/authority và scope được ghi. Các probe độc lập đủ điều kiện có thể chạy khi một lane khác chờ owner. | W1–W7 ở bảng dưới. Chạy đủ `OMA:VAL-01…08`, 32 COR/SDK có disposition, các yêu cầu BAR1M áp dụng trong 48 hàng và hồi quy Q121/RI chịu ảnh hưởng. Ứng viên ghép có independent review, offline source/direct/sdist parity, profile/capability matrix, signed readback, measured cost, rollback và báo cáo candidate. [Unified OMA-12](implement.md#oma-12) · [Guide OMA-12 và các WP](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma-12--independent-review-performance-qualification-and-handoff) |
| **Vận hành thu hồi tài nguyên** | Mở kiểm kê từ entry và theo từng lane. Chốt sau khi các worker của goal kết thúc, gồm lane lỗi và staging tích hợp. | Kiểm kê goal và scratch OMA cũ có owner rõ, xếp theo block có thể thu hồi. Xác minh path/ignore/ownership/inactivity trên host, giữ chứng cứ và môi trường offline, thu hồi các path đủ điều kiện. Receipt có bytes/inodes trước/sau, protected hashes, path giữ/xóa, scratch tồn và cách tái tạo. [Unified cleanup](implement.md#oma-resource-cleanup) · [Runbook](../docs/BUILD_TEST_CLEANUP.md#before-a-run) |

### W1–W7 của OMA-12

| WP | Bằng chứng chốt |
| --- | --- |
| W1 | Oracle độc lập theo native units và event, property/mutation bắt được mất hold hoặc double posting; Nautilus common-contract có pin và reviewer đủ quyền. `OMA:VAL-01/02`. |
| W2 | Registry pilot đúng quyền và cụm nguồn theo account/product/date, ưu tiên OKX, Binance riêng. So literal account/fees; giữ adverse outcomes và exact gaps theo từng profile. `OMA:VAL-03/04`. |
| W3 | One-shot/chunk/resume và fresh/prepared, biên FFI, dirty-cache vs full recompute, negative old ABI và matched wall/RSS/counters/retention. `OMA:VAL-05/06/07`. |
| W4 | Build core trực tiếp, sdist rồi dựng wheel từ sdist, native cùng ứng viên. Hai consumer ngoài source import, smoke SDK/migration/example, exact ELF/origin và predecessor/restore. `OMA:VAL-08`. |
| W5 | Cô lập và ghép source theo pin/owner, xác minh graph tests chịu ảnh hưởng. Lưu shared contract/version map, signed lineage và thử rollback offline về predecessor trên tuple tương thích, giữ lịch sử kinh tế. `OMA:INT-12`, `SDK-16`. |
| W6 | Theo từng route ghi actual readiness của các hàng BAR1M, roles/clock/path, fixed-fact, scenario và execution/risk với feedback. Chạy `MET-07/08` theo scope, giữ missing/ambiguity và cost. |
| W7 | Bám release checklist §19.4–19.5. Kiểm API/ABI/default-off, metrics và archive, clean wheel, tổng hợp COR/SDK, debt, rollback và reviewer receipt. Maintainer duyệt release riêng. |

## Register 10 nhóm gap

Đây là đối chiếu từ các receipt/journal đang có và bảng gate OMA-09–11.
Tên nhóm gom các gate trùng dependency, còn ID gốc và trạng thái từng tuple
được giữ trong journal. Một hàng chốt bằng test và authority đúng phạm vi.

| # | Gap và nguồn hiện tại | Owner và phép thử chốt |
| ---: | --- | --- |
| 1 | `OMA-01/original-grid`. D0/DG-E0/DG-R0 thiếu source, trace hoặc quyền dữ liệu. Capital sweep vẫn cần quyền và envelope riêng. [OMA-08 closeout](../docs/upgrades/oma/oma-08-closeout.json) | Alpha/data owner cấp chiến lược và config đã hash, data/range/calendar/grant, trạng thái mở, phí và trace. OMA tái lập exact Original trên D0 và giữ first divergence. Giữ các arm synthetic đã đo theo đúng provenance. |
| 2 | `OMA-01/venue-reference`, gồm gate dated OKX/Binance, account-effective rules, exact OMA-06 registration/resize, OMA-07 market eligibility và priority calibration. [OMA-01](../docs/upgrades/oma/oma-01-report.md#oma-01-action-e-scope-decisions) · [OMA-06](../docs/upgrades/oma/oma-06-closeout.json) · [OMA-07](../docs/upgrades/oma/oma-07-closeout.json) | Data/venue + Q121 + OMA. Cấp snapshot credential-free, effective/known clock, profile và native channel. Kiểm `OMA:POL-01…08`, `VAL-03`, actual account, registration/resize, STP/FOK và calibration trên tape có causal rights. Ghi định danh từng gate con. |
| 3 | `OMA-08/venue/native-hard-slots`. Cap synthetic đã đạt, exact native exclusivity thiếu nguồn. [OMA-08 closeout](../docs/upgrades/oma/oma-08-closeout.json) | Q121 venue + OMA. Ghim concurrent activation, group-level admission, actual resized/rejected/filled và terminal receipt. Kiểm cap trước send, cancel đang chờ, late fill, restore và arm có overshoot nếu channel độc lập. |
| 4 | `OMA-09/exact-package-finality`. Exact spread/RFQ và settlement theo tuple còn gate. [OMA-09](QUANTBT_OMA_09_11_GOAL_APPROVAL_V1_2_VI.md#goi-oma-09) | Q121 + venue owner cấp firm quote, account/size/expiry và settle receipts. OMA chạy `PAK-06/08`, partial 6:3 của 10:5, quote denial và reconciliation từng chân, phí, cash và finality. |
| 5 | `OMA-09/original-shared-replay`. RI-10 same-capital Original còn chờ source, quyền và replay witness. [Các gate OMA-09–11](QUANTBT_OMA_09_11_GOAL_APPROVAL_V1_2_VI.md#các-cổng-ngoài-quyền-xử-lý-hiện-tại) | RI + alpha/data + Q121. Ghim cohort/cutoff/vốn/kỳ hạn/phí và run authority; kiểm actual shared replay, matched mixture control, no-midboarding và signed reader lineage. Tái lập Original ở nhóm 1 có thể là đầu vào, vẫn cần chứng cứ shared. |
| 6 | `OMA-10/exact-settlement-channel`. Takeover, forced repayment/conversion, special settlement hoặc async FX còn thiếu profile/producer. [OMA-10](QUANTBT_OMA_09_11_GOAL_APPROVAL_V1_2_VI.md#goi-oma-10) | Q121 + venue/data + OMA. Ghim channel và receipt; kiểm eligible action, partial/stall, duplicate/revised bill, remaining liabilities và restore. Duy trì phân biệt modeled và exact settlement. |
| 7 | `OMA-11/full-bar1m-route` và các gate full producer OMA-06/07/08. Finite path và fixed-fact đã có chứng cứ riêng. [OMA-08](../docs/upgrades/oma/oma-08-closeout.json) · [OMA-11](QUANTBT_OMA_09_11_GOAL_APPROVAL_V1_2_VI.md#goi-oma-11) | Endpoint/Q121 + data + OMA, RI xác nhận reader. Bind lower-bar producer, price roles/calendar, clocks, feedback và preparation; chạy `END` + `EX1` áp dụng, suffix, joint batches, missing mark, future mutation, default-off và sealed restore trên exact route. |
| 8 | `OMA-11/whole-wfo-cost`. Fixed-seed synthetic regression và benchmark full public WFO có scope khác nhau. [OMA-11](QUANTBT_OMA_09_11_GOAL_APPROVAL_V1_2_VI.md#goi-oma-11) | WFO/endpoint + RI/OMA. Ghim workload Mode 1/4/5, reactive nếu claim áp dụng, cùng schedule/candidates/seed/retention. Đo fresh/prepared, RSS/callback/copy/load, parity của output và cutoff. Xin riêng khi cần workload vượt ngân sách hoặc quyền đã cấp. |
| 9 | `OMA-01/venue-reference/Nautilus`. Còn `BLOCKED_SOURCE/PROFILE` cho independent differential. [OMA-01](../docs/upgrades/oma/oma-01-report.md#oma-01-action-e-scope-decisions) · [Guide §20](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma20) | Comparator/license owner và reviewer. Ghim source/wheel/ELF/toolchain và license, dùng tape cùng semantics để chạy `SRC-07/VAL-02`, so status/fill/fee/position và first divergence. |
| 10 | `OMA-06/feedback/parallel-owner`, `OMA:INT-12/SDK-16` và integrated restore/rollback. RI vẫn ghi custody gate của `/123`, guard bare expiry cần triage trên `/122`. [OMA-06](../docs/upgrades/oma/oma-06-closeout.json) · [RI custody](../../ri-v1.2/docs/upgrades/ri/ri-full-closure-p01-detached-modeled-correction-123-publication-audit.json) | Q121 producer, OMA, RI reader và reviewer. Dùng recipe local đã đề nghị, kiểm raw and typed action/ABI, producer receipts, scope/signed population, reader cutoff, cold restore và rollback. Nếu lỗi chung cần sửa ngoài quyền, trình owner kèm minimal closure test. Successor chỉ đi cùng exact custody/approval của successor. |

## Budget, journal, cleanup và điều kiện hoàn thành

| Chặng | Wall tối đa | Scratch tăng thêm tối đa | Bằng chứng mới giữ lại tối đa |
| --- | ---: | ---: | ---: |
| Entry và xác minh artifact | 30 phút | 512 MiB | 24 MiB |
| OMA-09 | 6 giờ | 2 GiB | 120 MiB |
| OMA-10 | 6 giờ | 2 GiB | 128 MiB |
| OMA-11 | 6 giờ | 2 GiB | 160 MiB |
| Hồi quy hợp nhất trước OMA-12 | 90 phút | 1 GiB | 40 MiB |
| OMA-12, gồm build và verify tích hợp local | 8 giờ | 3 GiB | 224 MiB |
| Phase cleanup và audit cuối | 2 giờ | 128 MiB | 32 MiB |

Tổng đề nghị **30 giờ, một worker tuần tự, 2 GiB RSS cho test, 4 GiB RSS cho
build offline, tối đa 728 MiB phát sinh giữ lại**. Tính scratch và retained
growth theo từng lane, kiểm bytes, inodes và quota, giữ thêm ít nhất 5 GiB trống.
Thời gian sửa và retry tính vào budget. Ghi ngưỡng performance, workloads,
lặp và retention trước khi chạy. [Budget gốc OMA-09–11](QUANTBT_OMA_09_11_GOAL_APPROVAL_V1_2_VI.md#budget-journal-cleanup-và-chốt-goal)

Evidence root đề xuất `upgrade/local/oma-09-12-goal/` trong worktree OMA.
Trước mỗi lane ghi đường dẫn ignored và expected growth. Chỉ dọn scratch OMA
đã kiểm path, refs/sealed receipts, host PID/cwd/FD/maps và regeneration method.
Shared paths cần owner chính thả quyền bằng exact inventory. Giữ một tooling
environment, offline cache cần thiết, source/Git, private data, native/core/sdist,
logs và scientific/FAIL evidence. Ghi observed free bytes/inodes và estimated
reclaimable blocks riêng; xác nhận reinstall đối với consumer đã thu hồi.
[Runbook](../docs/BUILD_TEST_CLEANUP.md#after-a-run)

Mỗi phase append Markdown và strict JSON. Dùng
`guide → public route → source/symbol → owner → clock/capability → expected/actual → exit test → gap`
và exact refs, fixtures, budget, lệnh, logs, kết quả từng role, effort và first
divergence. Mỗi gap ghi ID gốc, classification, expected/actual, ảnh hưởng
lên exit, owner, closing test, candidate và receipt; giữ record lỗi khi đã sửa.
Báo từng phase, commit coherent work và tiếp tục chặng đã duyệt khi đủ dependency.
[Journal và quy tắc technical debt](implement.md#oma-journal-contract)

Chốt goal khi đủ năm exit trong phạm vi đã duyệt, tất cả gap bắt buộc áp dụng
có evidence đạt và 10 nhóm đã được đối soát. Một blocker ngoài quyền vẫn có
owner, đầu vào, closing test và decision; claim bắt buộc bị chặn giữ phase mở.
Chứng cứ profile, điều kiện test, mức fidelity, nghiệm thu độc lập và quyền
release được ghi riêng. Rollback xác minh exact predecessor và reader trong
lane cô lập, giữ nguyên fills/postings/receipts thực tế. [Guide checklist và handoff](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma19)

<a id="duyet-goal"></a>
## Nội dung phê duyệt goal

> Tôi duyệt và yêu cầu bắt đầu goal `oma-09-12-completion-and-resource-recovery` theo `upgrade/QUANTBT_OMA_09_12_COMPLETION_GOAL_APPROVAL_V1_2_VI.md`, unified `upgrade/implement.md` và guide được ghim. Làm trọn OMA-09, OMA-10, OMA-11, OMA-12 và phase thu hồi tài nguyên, gồm xử lý cả 10 nhóm gap theo owner và closing test. Giữ OMA-09–11 trên Q121 `/112`. Duyệt thử nghiệm OMA-12 local cô lập trên exit OMA-11 cùng Q121 `/122` và RI source đúng SHA ghi trong gói. Tự sửa gap trong quyền, chạy lại hồi quy, cleanup, commit, báo theo phase và tự chuyển khi đủ dependency. Giữ nguyên các gate bắt buộc; chỉ trình quyết định khi thiếu quyền, dữ liệu/nguồn, owner/reviewer, cần đổi exact pin/scope/budget hoặc gate bắt buộc còn chặn. Goal này chốt bằng chứng nghiệm thu local; quyết định phát hành để riêng.
