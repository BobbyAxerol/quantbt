# Gói phê duyệt goal OMA-09 đến OMA-11

| Mục | Đề nghị |
| --- | --- |
| Goal | `oma-09-11-portfolio-risk-sdk` |
| Trạng thái | `PROPOSED / AWAITING_OWNER_APPROVAL`. Có thể duyệt cả gói trước. Entry thực thi chờ closeout OMA-06–08. |
| Worktree | `upgrade/local/oma-v1.2` trên `feat/oma-institutional-simulation-v1.2` |
| Trình tự | Ghim closeout OMA-06–08 → OMA-09 shared portfolio → OMA-10 risk actions → OMA-11 SDK, telemetry và research → hồi quy liên phase và bàn giao OMA-12 |
| Kết quả | Ba exit có bằng chứng, báo cáo và commit. Hồi quy trên source, direct core wheel và sdist-derived core wheel với native đã ghim. Cleanup từng lane và bàn giao OMA-12. |

Nguồn yêu cầu là `QBT-OMA-UPGRADE-V1.2`, SHA-256 `931f1c121a75976f8ae444fa72df8c3f66e2a4b01ffb6e33674aa6a9d431b12e`. Unified plan giữ dependency, W1–W7, exit, debt và rollback. Các ID trong registry dùng namespace `OMA:` và giữ nguyên ID từ guide. [Unified plan](implement.md#oma-09-11-goal) · [Guide chi tiết](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md) · [Work packages](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma16) · [Catalogue nghiệm thu](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma17)

## Phạm vi duyệt một lần

- Duyệt W1–W7 và toàn bộ công việc đóng gap trong scope của ba phase, gồm binding, fixture synthetic, sửa tận nguyên nhân trên tuyến đang có, chạy lại ca lỗi và hồi quy chịu ảnh hưởng, đóng gói offline, cleanup, báo cáo và commit local. Báo từng phase rồi tự chuyển khi dependency đạt. Nếu gate bắt buộc còn thiếu sau khi đã làm hết phần có quyền, giữ phase mở, tiếp tục phần độc lập trong scope và đưa đúng quyết định cần owner.
- Giữ Q121 `/112` tại `320cc4a80213502a13287531f893ad76754d2fe2`. Native Q121 nền có wheel SHA-256 `afb5564f019a0cf250d7dd4d98983827c9c9fbee2dd41ce689162f372ce01cc8` và ELF `d0752972c0d2d33e2cc466525fdfb3f99a5c385b20a988de74bad1d464c63101`. Sau closeout OMA-06–08, lấy đúng SHA OMA, hai core wheel, sdist và native candidate có tên trong receipt cuối của goal đó. Native kế thừa nếu có phải là delta OMA đã được nghiệm thu trên `/112`. Ghim journal và node roster trước ca chạy mới. Việc mở lane native offline trong gói này chỉ áp dụng cho delta OMA thuộc W1–W7 trên hợp đồng và owner hiện hành, kèm ABI/capability, predecessor refusal và restore. [Biên nhận nền `/112`](../docs/upgrades/oma/oma-06-08-baseline-112.json) · [Goal phụ thuộc](implement.md#oma-06-08-goal)
- Áp dụng OKX trước, Binance sau, theo tuple đủ chứng cứ. Ghim product, account/custody, position mode/side, channel, instrument/price role, profile revision, dữ liệu và clock. Mở rộng policy opt-in trong `ExecutionPlan` và các adapter hiện có, giữ SDK, route, `auto`, mặc định, leverage, version và đơn vị public. Account/order/matcher/result giữ owner đang có. Fixture repo, artifact, cache và checkpoint offline đã cấp quyền được dùng đúng scope và provenance cũ. [ExecutionPlan](../docs/architecture/execution-plan.md) · [Strategy/engine](../docs/adr/ADR-RP-002-strategy-engine-boundary.md) · [WFO schedules](../docs/adr/ADR-RP-005-wfo-optimizer-schedules.md)
- Quyết định riêng áp dụng cho đổi base hay đồng bộ Q121/RI, thay đổi hợp đồng chung vượt phạm vi và owner đã duyệt, exact venue/profile thiếu authority, producer/backend/ledger mới, đổi defaults/version, dữ liệu hoặc quyền mới, network, credentials, tài khoản hoặc lệnh thật, vay thật, replay lớn, optimizer, vượt budget, CI, push, merge, publish và OMA-12. Giữ các gate D0 Original, RI-10 same-capital original và NautilusTrader differential theo scope đã lập. [Bàn giao OMA-01](../docs/upgrades/oma/oma-01-report.md#oma-01-action-e-scope-decisions)

## Entry và thứ tự theo dependency

| Chặng | Bằng chứng mở chặng |
| --- | --- |
| Nền | OMA-06, OMA-07, OMA-08 có ba exit, hồi quy chốt goal, cleanup và exact source/core/native đủ cho profile được chọn. Kiểm lại import origin, descriptor/ABI, một predecessor refusal và cold restore trên cả hai vai trò wheel. Định danh từng lớp nguồn và runtime. |
| OMA-09 | Nền đạt, OMA-03/04/06/07/08, OMA-05 cho PM, receipt Q121-04/11/12/14 áp dụng theo từng package và custody tuple. |
| OMA-10 | OMA-09 exit theo thứ tự gói, cùng OMA-03/04/07, OMA-05 và OMA-09 theo profile, receipt Q121-05/07/12 cho risk/action/settlement đã định danh. |
| OMA-11 | OMA-09/10 exit, từng producer và route đủ khả năng, receipt Q121-13…16 và RI cần thiết cho claim được chọn. Kiểm endpoint thực tế trên mỗi tuple và phân biệt `VALUATION_ONLY`, `SCENARIO` và execution/risk theo phạm vi guide. |
| Chốt goal | Ba exit, suite liên phase chạy trên exact candidate, toàn bộ gate và debt đối chiếu với guide, custody và cleanup đạt. Giao pack bằng chứng cho OMA-12 để xin duyệt riêng. |

## Rà ba nhánh trước khi thực thi

Checkpoint ngày 30/11/2026 UTC. Các SHA dùng để rà phần giao của đề nghị này.

| Snapshot | Phạm vi đối chiếu |
| --- | --- |
| OMA `29063e857c01bdb878091b2c3fac53111ef354fa` | OMA-06 đã chốt phạm vi local tại `edd0b50`. OMA-07 đang làm, đã ghi bằng chứng source STP/FOK và cold restore tại `29063e8`, còn hunk W4 về market halt và rate-limit chưa commit tại checkpoint. OMA-08 chờ exit OMA-07. Candidate mở gói lấy từ closeout toàn goal. [OMA-06 closeout](../docs/upgrades/oma/oma-06-closeout.json) · [OMA-07 journal](../docs/upgrades/oma/oma-07-report.md) · [OMA-08](implement.md#oma-08) |
| Q121 `c9c170f70bef623b7d05b4a371a40adc7bcb6dbe` `/121` | Producer đã chốt detached V6 terminal feedback, tách received reports kế thừa khỏi fill/posting local. 138 ca mỗi vai trò, receipt SHA-256 `de242c8f233ea8b842ceaab2ffe3d5490b531f023e55d2851b6dc7b57db9b6f2`. Working tree `/122` đang bổ sung lệnh còn mở, reserve và clock qua handoff, giữ trạng thái chưa chốt tại checkpoint. [Q121 V1.4](QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md) · [Receipt `/121`](../../../../docs/upgrades/q121-16/imported_terminal_order_receipts_result.json) |
| RI `05aa8b807e5c38c5f672a36149e785b4ddc95f7b` | Installed terminal-order readback trên đúng producer `/121` SHA-256 `8d97b961bc1a05f509d3b3e02f48445a66a0df3bd47bd66a8d076a6ba22a4d2c`. Installed namespace đạt 225 ca mỗi vai trò trên ứng viên ghép `/121`, SHA-256 `983d72b5c1a7221c1bdc208993d4ca048d3c5cb733e83ac582616fec475c0bf8`. Investment-boundary mới nhất ở mức source. Biên nhận RI áp dụng theo producer và compatible tuple tương ứng. [RI V1.2](../../ri-v1.2/upgrade/QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md) · [Installed terminal](../../ri-v1.2/docs/upgrades/ri/ri-full-closure-p12-installed-imported-terminal-order-receipts-121.json) · [Installed namespace](../../ri-v1.2/docs/upgrades/ri/ri-full-closure-p12-installed-namespace-identity-121.json) · [Source investment boundary](../../ri-v1.2/docs/upgrades/ri/ri-full-closure-p04-investment-boundary-domain-121.json) |

Rà ba chiều trong bộ nhớ theo merge base, gồm thay đổi đã commit, staged, dirty và untracked. Kiểm lại HEAD, merge base, worktree diff và receipt trước mỗi phase, thay đổi hợp đồng chung và commit. `/121` và phần đang làm của `/122` dùng để rà tác động. Bằng chứng chạy của gói dùng exact candidate trên `/112`. [Handoff ba nhánh](../../ri-v1.2/upgrade/QUANTBT_PARALLEL_OMA_HANDOFF_V1_2_VI.md#5-giao-thức-phối-hợp-ba-nhánh)

| Cặp | Merge base và kết quả tại checkpoint |
| --- | --- |
| OMA ↔ Q121 | `320cc4a80213502a13287531f893ad76754d2fe2`. Giao 14 path đã commit, 15 path tính cả worktree. Unified plan ghép sạch. Hai xung đột nguồn ở `rust/crates/quantbt-engine/src/orders/execution_v1/types.rs` và `src/quantbt/core/order_execution.py`. |
| OMA ↔ RI | `353fa519fdd9aaa49270c758d783a00d9a39d949`. Giao ba path. `ledger.py` ghép sạch. Unified plan và `.gitattributes` mỗi file có một khối xung đột. Cách ghép đã rà trong handoff giữ hai guide và anchor. |
| Q121 ↔ RI | Cùng merge base `353fa519`. Giao hai path đã commit, ba path gồm worktree. Unified plan, ledger và bản guide RI ở worktree Q121 ghép sạch. |

| Giao theo contract | Owner, thứ tự và hồi quy |
| --- | --- |
| `NativeFinancialStreamSessionV2`, `FinancialExecutionRequestV1`, `FinancialActualClockV2`, imported cash/order receipts và package settlement | Q121 sở hữu producer vật lý, route, journal, schema/ABI và settlement. OMA ghim scope và kiểm package/cancel-effective, booked versus received, fee/debt/claim, duplicate/correction và restore. RI kiểm lineage và readback. Thứ tự khi thay đổi được duyệt là Q121 producer → OMA exact profile/oracle → RI trên cùng candidate có tương thích. |
| `ImportWorkingOrdersV1` / `WorkingOrderHandoffV1` × `ConfigureSyntheticDepthStp` / `SyntheticDepthStpBundleV1` | Q121 sở hữu handoff, reserve, received clock và action/codec. OMA sở hữu profile STP opt-in và oracle. Khi có quyết định tích hợp riêng, kiểm enum/wire và predecessor refusal, working/cancel/modify/deadline, nguyên trạng reserve khi FOK fail, maker release, post-only, restore và số fill local. RI kiểm descriptor, cutoff và nguyên bản receipt trên artifact đã ghép. |
| Package admission/STP, projected/actual, `LiquidationCloseoutV1`, funding/interest/FX và fee posting | Q121 sở hữu matcher, resource, scheduling và postings. OMA kiểm contention, risk channel, liabilities và path. RI đọc approved population và cutoff. Chạy lại atomic/precommit, liquidity/holds, partial/stall, receipt revisions, signed totals và parse/restore khi thay đổi symbol hoặc scope. |
| `QuantBTEndpoint`, `ExecutionPlan`, `MinuteResolutionV1`, ledger/reporting, APF replay và RI archive | Endpoint/Q121 sở hữu chuẩn hóa/evaluator/result. OMA sở hữu tùy chọn profile, scope/minute và conformance. RI sở hữu reader, data roles và dossiers. Khi thay schema/capability hay clocks, chạy lại compatibility/archive, cutoff và cache, false actual/zero checks, Mode 1/4/5, default work counters, installed reader và bounded memory liên quan. |

<a id="goi-oma-09"></a>
## OMA-09 — Shared portfolio và multi-leg feasibility

**Goal.** Chứng minh từng package cạnh tranh trên đúng account, scope và clock rồi đối soát từng fill, phí, cash, commitment và settlement. Reuse package/arb và APF joint replay hiện có. [Unified OMA-09](implement.md#oma-09) · [Guide §7](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma07) · [§11](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma11) · [§12](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma12) · [§14](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma14)

| WP | Tuyến và chứng cứ exit |
| --- | --- |
| W1 | Bind package/basket, physical cash/custody và internal cap. Cap 50k với buying power 100k, yêu cầu vượt cap nhận lý do internal. Credit ở B chỉ dùng được tại clock đủ điều kiện. |
| W2 | Ba yêu cầu 10k trên ngân sách 20k cùng clock có đúng hai admissions trong fixture. Chạy failure cuối precommit và so before/after cash, holds, book, fee, outbox, ID. Giữ hai FOK liên tiếp có outcome thứ nhất đã commit và residual/recovery sau thứ hai thất bại. |
| W3 | Actual net sau phí 1.998 thay cho gross 2 là đầu vào leg sau, giữ dust. Kiểm partial hedge, cancel pending, fee currency, FX/funding và nghĩa vụ chưa thanh toán theo clock. |
| W4 | Spread 6:3 trên 10:5 giữ ratio 2:1, 60% completion, working remainder và settlement finality riêng trên tuple có producer. RFQ hết hạn/sai account/sai size và public print có typed refusal theo capability. |
| W5 | Đọc cùng facts và scope trong APF replay, RI inventory, cutoff và custody. Giữ class independent mixture và shared replay riêng, lưu identity cho actual, projected, unavailable và quyền sử dụng đầu vào. |
| W6 | Union timeline/close batch cho nhiều symbol, tuổi và missing status. Spot +1/perp −1 cùng factor 100→110→90→100 cho account 100 xuyên suốt. Inverse 1000/0.1 coin ở 10000→8000 cho NAV long 600, short 1000 theo guide. |
| W7 | Tách STP group/master/subaccount khỏi margin/custody scope. Rà cùng resource, working/unknown và pending cancel, amend và close sequencing. Chạy MAR-08 hai thứ tự khi phù hợp, FOK/atomic fault, kiểm risk-unit incl open order/borrow theo OMA-05 khi đủ tuple. |

**Exit.** `OMA:PAK-01…08`, `INT-03…08`, `COR-03/05/06/15`, `END-07`, `R1M-04/05` và hồi quy package/joint-risk cùng consumer liên quan. Với `INT-03/04/08`, nối bằng chứng slot/rate-limit, actual-fill protection và liabilities với các producer tương ứng trên đúng tuple. Ghim expected tape độc lập, actual matched/partial/reject, package/resource graph, obligations, settlement và reader parity. Roster tối thiểu dự kiến gồm `tests/packages_q12111/test_public_atomic.py`, `test_public_financial_packages.py`, `test_joint_risk_atomic.py`, `test_public_prefix_and_sharing.py`, `tests/apf_q12114/test_joint_replay.py`, `test_composed_hedge_partial.py`, `tests/q12116/test_joint_fx_binding.py` và `test_joint_funding_inputs.py` theo applicability. Lưu ít nhất một time series scope/cash/reserve/legs và cold restore hoặc refusal tương ứng. Exact RFQ/settlement và RI same-capital Original giữ owner, quyền và closing test riêng. Rollback chọn contract package đủ điều kiện trước đó, giữ nguyên lịch sử đã commit.

<a id="goi-oma-10"></a>
## OMA-10 — Risk actions, liquidation và terminal state

**Goal.** Bind risk predicate, recovery action, eligible execution và posting vào ledger hiện có với lineage riêng cho mark, action, match và settlement. [Unified OMA-10](implement.md#oma-10) · [Guide §6](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma06) · [§7](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma07) · [§12](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma12) · [§15](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma15)

| WP | Tuyến và chứng cứ exit |
| --- | --- |
| W1 | So theoretical mark threshold, observed breach và due-events. Isolated long 10×100, margin 200, MM 1% cho threshold 8000/99. Funding/interest đưa equity 1000 xuống 950 qua threshold 970. Haircut shock kiểm collateral và NAV riêng. |
| W2 | Restrict và cancel-effective theo owner. Free margin −100→−20 khi release 80, rồi lên 10 khi release 30. Kiểm duplicate, effective timing, restore và quyền thực hiện recovery khi tài khoản còn thiếu. |
| W3 | Yêu cầu close10 gặp depth4, actual4 còn6. Tính phí, risk, cash và repayment/conversion đúng channel, currency và một posting mỗi economic event. Kiểm revision và late receipt. |
| W4 | Giữ stall, deficit, bankruptcy, ADL/insurance unknown, debt recall thiếu currency và pending conversion. Lưu unsupported hoặc blocked với remaining liability và evidence. |
| W5 | Stress synthetic sparse horizon với mark/haircut/funding/debt events giữa các clock định kỳ. Kiểm PM bỏ hedge có thể tăng MMR, actual path và scenario có nhãn và đối chứng riêng. |
| W6 | Kiểm minute sampling, conditional interval deduction và actual action. Mark low80 close100 có H80=−8 và H81=1.9. Gap mark75 có pre-fee equity −50. Funding2 tại mark81 làm H thành −0.1. Actual fill chỉ từ opportunity đã khai báo. |
| W7 | Channel matrix cancel-only, matcher-driven partial, venue takeover/clearance nếu có authority, stalled/unsupported. So fee reserve với actual bill, settlement/deficit và unchanged prefix khi mutation phần tương lai. |

**Exit.** `OMA:LIQ-01…08`, `INT-04/08`, `R1M-06…08` và `COR-07/08/13/14` theo các tuple áp dụng. Trace độc lập khớp time, action, fee, debt và terminal state, gồm partial protection và haircut/liability trong các interaction dùng chung. Roster tối thiểu gồm `tests/risk_q12107/test_public_safety.py`, `test_collateral.py`, `test_scenarios_and_paths.py`, `tests/packages_q12111/test_risk_recovery.py`, `tests/q12116/test_liquidation_closeout_audit.py`, `test_event_outcome_liquidation_binding.py` và `test_physical_action_durable_receipts.py`. Lưu channel matrix, bảng state, money/debt trace, và cold restore qua committed/pending frontier cho route đủ khả năng. Exact takeover, special settlement, forced conversion hoặc async FX thiếu authority có owner và test đóng riêng. Rollback giữ các postings, failed actions và deficit đã ghi.

<a id="goi-oma-11"></a>
## OMA-11 — SDK, telemetry và research integration

**Goal.** Expose OMA opt-in từ `QuantBTEndpoint.backtest`, `simulate`, `walk_forward` và các reader hiện tại, giữ nguyên baseline SDK và phương pháp WFO 1/4/5. [Unified OMA-11](implement.md#oma-11) · [Guide §12](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma12) · [§14](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma14) · [§15](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma15) · [§19](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma19)

| WP | Tuyến và chứng cứ exit |
| --- | --- |
| W1 | Snapshot positional/keyword signature, defaults và import. Kiểm omitted/disabled/explicit/inherited config, alias và unit normalization, `auto`/explicit backend, typed invalid-config/missing profile và business rejection ở đúng boundary. |
| W2 | Canonical results giữ source, population và available/reason cho requested/accepted/actual, working/projected, fees, risk, terminal và return. Parity `score`/`compact`/`audit` trên ca matched và archive cũ. MDD25% trên chuỗi 100/120/108/90/110 và qua sealed-minute restore khi capability có. |
| W3 | Readback RI/APF kiểm root opportunity 20 lần với 3 child/2 fills, as-known/restated fields, data roles, identity và cutoff. Giữ independent mixture/shared replay và báo cáo đóng góp theo thời gian có exposure. |
| W4 | WFO Mode 1/4/5 chạy ca hồi quy synthetic với candidates, seed, schedule và evaluator đã ghim. Kiểm trial/order/score/selection, tie-break, cutoff mutation, reset/continuous, missing/nonpositive metrics, lineage và số lần đọc archive. Workload optimizer/research riêng theo gate ở trên. |
| W5 | Chạy docs/examples đã đổi và smoke API cũ từ hai wheel sạch ngoài source import. Cho thấy defaults, units, opt-in, migration, unsupported và rollback với compatibility reader đọc archive cũ. |
| W6 | Tách public `VALUATION_ONLY` fixed-fact, scenario theo model và execution/risk đầy đủ theo producer. Kiểm `END-01…08` trên đúng route, prepared reuse, typed missing và khai báo input dư mà người dùng chưa opt-in. |
| W7 | Chứng minh mặc định có 0 lower-data load/preparation/minute-loop do BAR1M, RI/APF archive có 0 engine replay ngầm. Giữ plan/metric identity của fine-selection hoặc audit riêng, kiểm cache cold/warm và mutation tương lai. Đo matched semantics có cùng tape, retention, output, candidates, worker và cutoff. |

**Exit.** `OMA:ECOA-01…08`, `INT-10…12`, `END-01…08`, `MET-01…06`, `SDK-02…15`, `COR-12/14/16` và hồi quy Q121/RI liên quan. `INT-12` kiểm compatibility theo producer/reader đủ scope cho OMA-11. Nghiệm thu ứng viên đã tích hợp ba nhánh thuộc OMA-12. Lưu API diff, capability/result matrix, example runs và origin, parity, cutoff và counters. Roster tối thiểu gồm `tests/contracts/test_oma_minute_resolution.py`, `tests/accounting_q12104/test_oma_fixed_valuation.py`, `tests/metrics/test_q121168_population_status.py`, `tests/q12115/test_wfo_contracts.py`, `tests/q12116/test_wfo_intrabar_plan.py`, `test_wfo_completed_report_scope.py`, `tests/financial_wfo_q121163/test_request_identity_performance_parity.py`, `tests/apf_q12113/test_archive_format_rejection.py` và `tests/apf_q12114/test_prefix_refit_cache.py`. Ma trận `END` ghi rõ kết quả theo từng route và claim. Full BAR1M trên route thiếu producer hoặc clocks, cùng whole-WFO/RSS ngoài budget, giữ gate phù hợp. Rollback qua tùy chọn/versioned reader đủ điều kiện, giữ nguồn và population của result cũ.

## Các cổng ngoài quyền xử lý hiện tại

| ID theo phase | Owner và bằng chứng cần để đóng |
| --- | --- |
| `OMA-09/exact-package-finality` · `OMA-09/original-shared-replay` | Q121 và venue owner xác thực quote, account, ratio cùng receipt thật cho settlement channel được chọn. RI xác thực quyền, inputs và same-capital Original receipt. Chạy matched/late/denied, cash/leg/settlement reconciliation và signed reader parity trên đúng artifact. |
| `OMA-10/exact-settlement-channel` | Q121 và venue owner cung cấp policy revision, nguồn fact và producer có takeover/forced-conversion/async FX tương ứng. Chạy partial/stall, bill revision, duplicate/restore và residual liabilities theo channel. |
| `OMA-11/full-bar1m-route` · `OMA-11/whole-wfo-cost` | Endpoint/Q121 chốt producer và clock/capability, RI chốt reader/data roles. Chạy `END`, feedback, future mutation, cold restore và SDK default/opt-in đối chiếu. Whole WFO cần workload matched cùng budget riêng nếu vượt scope synthetic. |

Tại source binding, journal ghi applicability, producer snapshot, evidence hiện có, giới hạn claim và gate cho từng tuple. Nếu scope đã duyệt đủ quyền và nguồn để xử lý, gắn ca lỗi và sửa trong phase tương ứng dưới cùng goal. [Giới hạn đã ghi trong unified plan](implement.md#oma-09-11-goal)

## Budget, journal, cleanup và chốt goal

| Chặng | Wall tối đa | Scratch tăng thêm | Evidence/artifact giữ lại tối đa |
| --- | ---: | ---: | ---: |
| Ghép bằng chứng nền và kiểm entry | 30 phút | 512 MiB | 24 MiB |
| OMA-09 | 6 giờ | 2 GiB | 120 MiB |
| OMA-10 | 6 giờ | 2 GiB | 128 MiB |
| OMA-11 | 6 giờ | 2 GiB | 160 MiB |
| Hồi quy và bàn giao | 90 phút | 1 GiB | 40 MiB |

Tổng 20 giờ, một worker tuần tự, RSS tối đa 2 GiB cho test và 4 GiB cho build offline, giữ lại tối đa 472 MiB phát sinh. Trước mỗi lane kiểm bytes, inodes và quota, tính scratch cộng phần evidence còn tăng rồi giữ thêm ít nhất 5 GiB trống. Đo fresh/prepared và vòng benchmark matched để kiểm API và chi phí, ghi workload, lặp, dung sai đã ghim, wall, RSS, I/O, số callback, bytes và output. Roster node-level và input hashes được chốt khi source binding xong, trước khi chạy. [Runbook cleanup](../docs/BUILD_TEST_CLEANUP.md#before-a-run)

Root evidence đề xuất `upgrade/local/oma-09-11-goal/`. Trước khi chạy ghi exact ignored `…/<stage>/attempt-<n>/scratch/` và danh sách pytest/build/consumer staging có thể tái tạo trong root đó. Khi lane kết thúc, kiểm owner và PID/cwd/FD/maps trên host rồi thu hồi scratch đủ điều kiện, gồm staging của lần fail. Giữ một môi trường công cụ, offline cache, source/Git, dữ liệu, wheel/sdist/ELF, log, FAIL và toàn bộ chứng cứ niêm phong. Biên nhận ghi bytes/inodes, paths, protected hashes trước/sau, scratch còn lại và target cần cài mới. [Phase cleanup OMA](implement.md#oma-resource-cleanup)

Mỗi phase thêm Markdown append-only và JSON receipt. Journal ghi `guide → public route → source/symbol → owner → clock/capability → expected/actual evidence → exit test → gap`, exact refs/artifact/profile/fixture, lệnh, kết quả từng role, first divergence, scope, đo lường và rollback. Debt có ID `OMA-<phase>/<id>`, loại, expected/observed, ảnh hưởng, owner, receipt, cách xử lý, closure test và gate tiếp theo. Giữ original FAIL khi ca sửa đạt, rồi link receipt mới. Bất kỳ gate bắt buộc còn thiếu đều giữ trạng thái phase mở. [Quy tắc journal](implement.md#oma-journal-contract)

Chốt goal bằng cả ba exit, một lần audit guide/contract/debt/owner/artifact, hồi quy scope bị ảnh hưởng trên source, direct core wheel và sdist-derived core wheel với exact native, smoke SDK/RI/APF theo scope, đối chứng predecessor và cold restore đủ điều kiện. Đối soát toàn bộ biên nhận cleanup, rà scratch còn sót do goal sở hữu và thu hồi path đủ điều kiện, cập nhật inventory còn giữ rồi commit local. Bàn giao OMA-12 với exact candidate, test graph, authority gaps còn lại và quyết định cần duyệt. [Unified OMA-12](implement.md#oma-12)

<a id="duyet-goal"></a>
## Nội dung duyệt goal

> Tôi duyệt và yêu cầu bắt đầu goal `oma-09-11-portfolio-risk-sdk` theo `upgrade/QUANTBT_OMA_09_11_GOAL_APPROVAL_V1_2_VI.md` và unified `upgrade/implement.md`. Mở thực thi khi goal OMA-06–08 có receipt closeout và candidate đủ gate. Giữ nền Q121 `/112`, làm trọn OMA-09, OMA-10 và OMA-11 theo dependency, scope, exit và budget trong gói, tự sửa mọi gap trong phạm vi và chạy lại hồi quy chịu ảnh hưởng. Cleanup, commit, báo cáo từng phase rồi tự tiếp tục phase đã duyệt khi gate đạt. Chỉ đưa lại quyết định khi cần mở scope, quyền, ngân sách, đổi base hoặc khi gate bắt buộc còn chặn sau các bước xử lý nằm trong phạm vi. Trình OMA-12 riêng sau closeout.
