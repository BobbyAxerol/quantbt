# Gói Goal nghiệm thu hội tụ Q121, RI và OMA đến CI

- **Goal đề xuất** `q121-ri-oma-convergence-full-acceptance-ci`
- **Trạng thái** `LOCAL_TECHNICAL_PASS_SCOPED_OWNER_GATES_OPEN`
- **Worktree** `upgrade/local/q121-ri-oma-convergence` trên `integration/q121-ri-oma-convergence`

Mục tiêu là chốt từng yêu cầu áp dụng của ba guide, sửa gap thuộc quyền, nghiệm thu một cặp artifact hội tụ và chạy CI chung đến kết quả terminal. Q121 giữ 16 phase, RI giữ 12 track, OMA giữ 12 track và phase thu hồi tài nguyên. Gói kết thúc ở CI và hồ sơ chứng nhận. Quyết định release, tag, xuất bản và merge vào nhánh được bảo vệ giữ gate riêng.

## Nền, guide và quyền

| Nguồn | Pin đã đối chiếu |
| --- | --- |
| Nhánh hội tụ | `2a061f8ed853b20bec60f4690a7429a53c10dfac`, tree `2ac85fc5aad80bd621b68afb357f10575d618a5e`. Commit kế hoạch/báo cáo sau mốc này có thể kế thừa nếu diff chỉ thuộc tài liệu và được kiểm hash. |
| Tuple chạy local | `9550a02fc4fada6be89c16929c16e93c268072bd`, tree `133b0c0b8784c06c0651fc502168839dd338a02b`. [Biên nhận hội tụ](../docs/upgrades/convergence-148-receipt.json) |
| Q121 | Producer `f6b01513d70c09423b1c2ae1e4a4f9fd10edcd9d`, handoff `95d467914721b0887dee7b7c2bc7e8ccb8298007`. [Guide Q121 V1.4](QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md) SHA-256 `436752f1b60877f24bfe8453b9e99f9abdf34bade345839b4cb7ab3f633955bc`. |
| RI | Reader `a4d7722fd30a43cc68e7bd373487e5c7b3a36645`, handoff `30009583637c4f3cf89c252e0e8a3cbc9f5808f4`. [Guide RI V1.2](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md) SHA-256 `8f81745465ed3c954cf06e54a3a0b57ffab8d997424d13818735e86f8a4b2b96`. |
| OMA | Runtime `4b5be4da5fd9b612eb0823a5a7d572475fa09432`, báo cáo `26aaa56b7b255959d66ad6f214b5994dd6e8f61e`. [Guide QBT-OMA-UPGRADE-V1.2](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md) SHA-256 `931f1c121a75976f8ae444fa72df8c3f66e2a4b01ffb6e33674aa6a9d431b12e`. |

Sau khi maintainer duyệt cả gói, agent chốt tiếp các mục theo dependency, tự sửa lỗi trong scope, retry, cập nhật journal, cleanup và commit local. Kết hợp song song rà sổ, đối chiếu chứng cứ, chuẩn bị dữ liệu được cấp quyền và review. Một đầu mối giữ nhánh hội tụ. Các owner giữ quyền với source và hợp đồng tương ứng, và mọi thay đổi cho đợt này được tích hợp vào worktree hội tụ theo thứ tự Q121 → OMA → RI/APF.

Gói dùng fixture và nguồn đã có quyền, hỗ trợ tiếp nhận đầu vào owner cung cấp sau khi đã ghi receipt quyền và phạm vi. Đưa ra quyết định riêng khi cần dữ liệu/quyền mới, full replay hoặc optimizer ngoài envelope, RI-F first look, thay đổi mặc định/semantics/phiên bản, đổi pin upstream/budget, hoặc chạm gate bắt buộc chưa có disposition hợp lệ. Các mục độc lập đủ đầu vào tiếp tục. Đọc [AGENTS.md](../AGENTS.md), [handoff ba nhánh](QUANTBT_PARALLEL_OMA_HANDOFF_V1_2_VI.md), [owner ExecutionPlan](../docs/architecture/execution-plan.md), [ranh giới strategy/engine](../docs/adr/ADR-RP-002-strategy-engine-boundary.md), [lịch WFO](../docs/adr/ADR-RP-005-wfo-optimizer-schedules.md) và [cleanup](../docs/BUILD_TEST_CLEANUP.md) trước thực thi.

## A · Đối soát 714 ID và khóa ma trận thực thi

- [x] Nhập 310 ID Q121, 216 ID RI và 188 ID OMA với namespace riêng vào sổ thực thi. Tập ID trùng khớp nguồn, 734 field và 96 work package Q121, 29 signoff RI, 10 nhóm owner OMA. Giữ riêng tuple bằng chứng lịch sử và phép thử phải chạy lại trên artifact mới. [Biên nhận đối soát](../docs/upgrades/convergence-acceptance-intake.json)
- [ ] Mỗi clause có guide line, route, source/symbol, owner, clock/capability, profile, nguồn/grant, expected/actual, exact artifact, test ID, trạng thái và closing test. So dependency closure để xác định scope nào được kế thừa, scope nào phải rerun và scope nào thiếu đầu vào.
- [ ] Chốt list kỹ thuật, list witness còn thiếu và list quyết định của owner theo cùng ID. Q121 có 179 nhóm join trong sổ hiện hành, gồm 127 historical dependency joins, 50 current named scopes và 2 nhóm thiếu witness cụ thể. Rà cả 19 behavioral follow-up và ba composition có tên `T03/E121-03`, `T40`, `CAU-04`. Các tập có thể giao nhau. Các mốc đếm selected/OPEN trong journal có chênh lệch. Đối soát bằng pointer và ID trước khi xuất tổng mới.
- [ ] Seal source tree hiện tại, delta file/symbol/contract, fixture roster, đầu vào và phiên bản toolchain. Xác nhận `2a061f8` giữ cùng runtime/build inputs với `9550a02`. Giữ các biên nhận đã có với đúng tuple và đóng băng bản copy số liệu. Baseline có 1.105 direct, 540 rebuilt, 179 source, 1.096 Rust đạt và 12 ignored. Nghiệm thu cuối tính bằng các ID và phạm vi thực chạy hoặc được chứng minh tương đương.

Đối chiếu tiếp trên tuple đã nghiệm thu local ghim 734 field
nguồn, 12 scoped witness Q121, 29 hàng RI và 23 ID OMA theo owner.
Các exit kỹ thuật, dữ liệu và chữ ký còn mở giữ trạng thái ở B–D.
[Sổ đối chiếu theo ID và hash](../docs/upgrades/convergence-owner-evidence-join.json)

[Sổ từng clause Q121](../docs/upgrades/q121-16/current_acceptance_integration.json) · [Sổ 310 ID Q121](../docs/upgrades/q121-16/acceptance_closure_v1_4.json) · [216 ID RI](../docs/upgrades/ri/ri_coverage_matrix.json) · [188 ID OMA và các trục evidence](../docs/upgrades/oma/oma-12-current-pilot-portfolio-risk.json)

## B · Checklist từng phase và track theo owner

Mỗi hàng dưới đây cần disposition cho từng ID áp dụng và receipt đúng scope. Những phase đã đạt theo phạm vi giữ exit cũ. Lượt hội tụ kiểm lại dependency, scope và test chịu ảnh hưởng. Cổng CI và quyết định chứng nhận dùng bằng chứng thực chạy trên ứng viên cuối.

### Q121 · 16 phase

| Phase | Việc kiểm hoặc đóng trên tuple cuối |
| --- | --- |
| Q121-01 · Baseline/issues | Khóa baseline, năm issues #68–#72 và hồi quy #30/#41 theo từng nguyên nhân, first divergence và hồ sơ gốc. Đối chiếu contract release và các năm manifest. |
| Q121-02 · ID/units/data | Kiểm ID không alias, units/quantum, grid và revision. Chốt public 0,40 bị từ chối, lattice và composition multiplier khác nhau của `T03/E121-03`. |
| Q121-03 · Rust/clock/FFI | Kiểm causal clock, rollback/cancel, callback fault, reset và giữ tài nguyên. Kiểm pure/native boundary, API/ABI, checkpoint legacy, foreign/truncated/corrupt refusal. |
| Q121-04 · Ledger/valuation | Đối soát reserve/release, phí tài sản, cash, PnL/NAV, thiếu mark và FillReplay authority. |
| Q121-05 · Funding/borrow/FX | Kiểm accrual, revision, FX vintage, cutoff, custody, funding và FX path hiện có. Profiles/rates và các profile mở cần receipt của đúng owner. |
| Q121-06 · Product lifecycle | Kiểm fixing, expiry, dormant paid-claim correction, settlement và 12 ca retirement thiếu authority phải từ chối trước native import; giữ claims và clock. Rà giới hạn từng product. |
| Q121-07 · Risk/liquidation | Kiểm initial/maintenance, margin grid, isolated/cross/net/hedge có profile, atomic reserve và partial/stall. Chốt outcome/restore tổng quát theo scope trong sổ. |
| Q121-08 · Orders/feedback | Kiểm accept, reject, amend, partial, cancel, TIF, clocks, working-order và recorded receipt handoff. `CAU-04` cần public callback/getter cụ thể khi claim áp dụng. |
| Q121-09 · Liquidity | Kiểm BBO/depth, arrival, queue và role/fees theo profile. Giữ scope modeled OHLC/OLHC và giới hạn R02 cho phần cần market authority. |
| Q121-10 · Algorithms | Kiểm actual-fill anchor, bracket/OCO, late fill, trailing, chase, iceberg và `T40` slicing/TWAP horizon trên public route. |
| Q121-11 · Package | Kiểm atomic reject, partial legs, exposure/remainder và settlement; quote/RFQ/spread exact đòi receipt venue theo scope. |
| Q121-12 · Arbitrage | Đối soát từng family, khác đơn vị/thành phần, one-sided kinks, actual attribution và booked economics. |
| Q121-13 · APF evidence | Khôi phục hoặc giải quyết custody các archive nguồn, kiểm canonical returns/units, reader quyền, cutoff và missing/reordered sources. |
| Q121-14 · APF economics | Chốt các composition dependence, allocation, signed flows/FX, metrics và research–execution attribution theo phần witness còn thiếu. |
| Q121-15 · WFO/performance | Mode 1/4/5 và reactive trong envelope đã đăng ký. So workloads, lịch, seeds, ca lỗi, retention, work counters, wall và RSS; giữ trạng thái slow/unknown/inconclusive đúng bằng chứng. |
| Q121-16 · Handoff/certification | Giữ 16.1–16.6 scoped; đóng 16.7 P0–P3 và R01–R07 theo journal, gồm R05 đang `INCONCLUSIVE`. 16.8 gồm literal oracle, per-clause joins, five manifests, clean source và hai role, executable examples, migration, issue matrix, review và rollback. |

- [ ] **Q121 exit.** Đối chiếu cả `acceptance_coverage_matrix`, `acceptance_data_manifest`, `certification_scope_matrix`, `real_strategy_pilot_registry` và `test_execution_plan`. Hai nhóm witness cụ thể chứa `ACC-01/09` và `ACC-12`. Bind lại witness tên cụ thể, khu vực bị sửa và toàn bộ clause bắt buộc đến exact installed SHA. Với R05, giữ paired schedule, workload, seeds, retention, warm/cold, actual work và RSS/CPU; disposition có chữ ký theo guide nếu phạm vi bắt buộc được xử lý theo cách đó.

[Handoff và bảng đóng 16.7–16.8](../docs/upgrades/q121-16/Q121_CONVERGENCE_HANDOFF.md#cổng-còn-mở-và-phép-thử-chốt) · [Năm manifest](../docs/upgrades/q121-16/five_manifest_reconciliation.json) · [Journal WFO/R05](../docs/upgrades/q121-16/FINAL_WORK_AND_OWNER_RECONCILIATION.md) · [General outcome và restore](../docs/upgrades/q121-16/GENERAL_COMPLETION_REQUIREMENTS.md)

### RI · 12 track và 29 signoff

| Track | Việc kiểm hoặc đóng trên tuple cuối |
| --- | --- |
| RI-01 | Source/wheel/coverage và các case gốc A01 fee/fill, A04 corrective exit, A06 funding/sizing/resolution; custody khớp path/hash hoặc disposition ký. |
| RI-02 | Causal data admission, observed/received, late revision và quyền đọc; kiểm `RI:INT-09` mixed cadence theo route đủ producer. |
| RI-03 | Regime tape immutable, observed/carried, UNKNOWN, expiry, provider; TAG-08 giữ gate hiện hành. |
| RI-04 | PnL/returns/episode, signed flows, FX, deficit và recapitalization theo đầy đủ clock và scope. |
| RI-05 | Native account/observer gốc, sizing/fill và actor frontier; fixture development giữ evidence của chính profile đã đo. |
| RI-06 | Crosswalk capture → request → trial/fold → result, uint64, feasible bank, nhãn đúng quyền, multi-block cross-fit trong scope. |
| RI-07 | Development C0/C1 và cặp policy gốc, origins/availability/cutoff và các outcome lỗi, hết hạn, thiếu. |
| RI-08 | Mode 1/4/5, reactive wait-flat, pending orders, nợ, fills, admission và mọi origin; portable continuation theo đúng capability. |
| RI-09 | RI/APF signed native cash/currency, membership, valuation, receipt late/revised, archive; đối chiếu bỏ sót/trùng/đổi owner. |
| RI-10 | `PLAN_ONLY` production. Chốt cohort Original cùng vốn, horizon, chi phí, đủ denied/expired/skipped và tài nguyên như gate ALC-05. |
| RI-11 | Dossier directory/CLI/headless; bốn slice và sáu nhóm pilot, source binding, exports, scientific usability và reviewer. |
| RI-12 | Chốt 216 verdict theo các trục, 29 signoff theo đúng người có thẩm quyền, CI, artifact, restore/rollback, xác nhận custody và phạm vi bàn giao. |

- [ ] **RI exit.** Đối chiếu cả 29 hàng Step 58 và sáu mục conformance chưa thiết lập trong handoff. Handoff ghi 15.988 path gốc thiếu và ba path đổi hash. Gắn bản gốc đúng hash hoặc disposition theo path từ custodian. Tách archive source-only khỏi tiến trình installed. So lại 631 ID của lần hội tụ trước theo partition 501 installed mỗi role và 130 source, cộng delta có ảnh hưởng. Ghi trên từng signoff phần cần trước CI, phần được ký sau khi CI có kết quả và phần thuộc quyết định release.
- [ ] **RI-F.** Ghi zero looks/zero outcomes cho đến khi đủ 10 binding, ledger/operator, quyền và first-look approval riêng theo protocol. Nếu thuộc phạm vi chứng nhận bắt buộc, đóng với exact tuple và signed review sau protocol. Riêng phần kiểm contract giữ các test synthetic đăng ký được chạy theo Goal.

[Handoff RI và từng track](../docs/upgrades/ri/RI_CONVERGENCE_HANDOFF.md#phạm-vi-bàn-giao-của-12-track-ri) · [29 signoff](../docs/upgrades/ri/ri-full-closure-p12-review-register-145-native-lifecycle.json) · [RI-F frozen protocol](../docs/upgrades/ri/ri-confirmation-protocol.json)

### OMA · 12 track, 10 nhóm và 23 ID cần authority

| Track | Việc kiểm hoặc đóng trên tuple cuối |
| --- | --- |
| OMA-01 | Ghim public routes, source/core/ABI, scope freeze, D0/DG-E0/DG-R0 Original và common-contract Nautilus. |
| OMA-02 | Version/effective/known clocks của venue, provenance có ngày, overrides và fixture transitions. OKX chính, Binance riêng. Ghim exact profile theo owner. |
| OMA-03 | Cash/holds/sizing, reserved quota, principal/interest, hoàn hạn mức tại clock đúng, `RES-03` đã có scoped model; `RES-06` theo evidence chính thức của phạm vi. |
| OMA-04 | `MAR-07` tier boundaries và after-fee, admission atomic, ordinary isolated/cross/net/hedge khi có profile. |
| OMA-05 | Portfolio risk, MR components, empty/future inputs, mark/FX/risk-unit và pending risk. Exact PM theo profile đã chứng minh. |
| OMA-06 | Trigger, conditional registration/resize và causal feedback. Kiểm sequential/sealed-batch, lifecycle và deny/late/retry trên route đủ authority. |
| OMA-07 | Market/depth/arrival eligibility, ưu tiên và STP/FOK. Kiểm cả reserved state và side effects theo clock/profile được cấp. |
| OMA-08 | Bracket/grid, partial/late fill, cancel pending và slot cap. Kiểm fresh slot restore và typed predecessor refusal. Nếu claim slot layout cũ cần migration đã kiểm hoặc disposition có chữ ký theo guide. |
| OMA-09 | Shared portfolio/package, partial 6:3, failure/settlement, same-capital Original và readback RI-10; exact RFQ/spread cần firm quote và finality. |
| OMA-10 | Restriction, cancel, depth4/close10, fees/recovery/remaining liabilities và restore. Venue takeover, forced repayment/conversion và async FX theo producer và authority đã đăng ký. |
| OMA-11 | SDK và Mode 1/4/5 default-off, archive, measured workload, BAR1M fixed facts, scenario, execution/risk và full producer/clock/feedback. |
| OMA-12 | W1–W7 theo guide, VAL-01–08, 32 COR/SDK, 48 BAR1M theo row applicability, integrated installed parity, rollback và review mới cho exact SHA/ELF. |

- [ ] **OMA exit.** Đóng từng nhóm owner với closing test và authority trong sổ: (1) Original grid, (2) venue/account profiles, (3) native exclusive slots, (4) firm quote và finality, (5) same-capital Original, (6) special settlement, (7) full BAR1M, (8) representative WFO, (9) Nautilus pinned/licensed, (10) cross-owner feedback/expiry và signed RI/APF cash. Q121 đã đưa pre-import retirement guard vào producer, và bản ghép có chứng cứ local. Phần signed cash/population/cutoff và review của mục 10 vẫn mở.
- [ ] Rà từng ID mở `OMA:ALG-05`, `OMA:ECOA-07`, `OMA:INT-03/05/09`, `OMA:LIQ-06/07`, `OMA:MAR-03`, `OMA:PAK-06/08`, `OMA:PMR-02/04/05`, `OMA:POL-02/03/05/08`, `OMA:RES-06`, `OMA:SRC-03/07`, `OMA:TRG-02/03` và `OMA:VAL-02`. Giữ 161 witness runtime scoped và bốn witness static theo scope thực. Biên nhận review `4b5be4d` giữ hiệu lực cho tuple của nó.
- [ ] **Phase thu hồi tài nguyên.** Xác minh inventory từng lượt, host PID/FD/maps, free bytes và inodes, rehash source, wheel, data, log và FAIL trước/sau. Ghim cleanup mới, giữ cache/offline deps và các staging có custody.

[Sổ OMA và 10 nhóm closing tests](../docs/upgrades/oma/oma-12-current-review-inputs.json) · [Khóa scope OMA-01](../docs/upgrades/oma/oma-01-report.md) · [23 ID và năm exit](../docs/upgrades/oma/oma-12-current-pilot-portfolio-risk.json) · [Review OMA cũ](../docs/upgrades/oma/oma-12-independent-review-receipt.json)

## C · Sửa tiền CI và xử lý drift

- [x] Tái hiện baseline 284 file Rustfmt và 133 lỗi strict Clippy. Sửa cả diagnostics ở các target tiếp theo, thêm kiểm chứng native test và trạng thái snapshot sau overflow.
- [x] Chốt riêng format và generator. Rà độc lập layout, ABI, defaults, allocation, clock và byte checkpoint. Giữ các fixture và phép thử chốt theo đúng scope.
- [x] Canonical source, native/product/public API inventories, Phase78, Native A5, module architecture, benchmark governance và docs links đã đạt. Sharder giữ inventory, 14 source-namespace fixture riêng và tách hai suite capture chronology.
- [x] Seal Rustfmt, Clippy strict và workspace tests trong biên nhận có raw logs và budget. Workspace có 1.853 ca đạt, 0 lỗi và 12 ignored. [Biên nhận kỹ thuật](../docs/upgrades/convergence-75f1-receipt.json)

## D · Nghiệm thu chung trên đúng SHA và artifact cuối

- [x] Build offline core direct, sdist, rebuilt và native trên `75f1fba`. Ghim inputs, ABI/semantic/capability, RECORD/ELF, origin và budgets. Hai consumer độc lập kiểm cùng native. Runtime và đầu vào build của `409cb22` khớp artifact.
- [ ] Rerun roster bị ảnh hưởng trên source và cặp installed theo ma trận A–B. Dùng 54 file của lượt hội tụ, các witness và roster Q121/RI/OMA đã niêm phong làm điểm so. Xác minh test ID và source deps. Ghi đúng trạng thái của ca mới, skipped/ignored, lỗi harness và artifact khác tuple. Giữ đối chứng theo các biên nhận tương đương cho hợp đồng giữ nguyên.
- [ ] Chạy luồng chung intent → admission → actual fill/fees/debt → ledger → receipt → RI/APF readback. Kiểm bao gồm thiếu authority/capability, không mutation trước lỗi, priority guard, isolated/cross, partial, paid-expiry revision, funding, duplicate/delayed/missing event, membership, signed cash, FX vintage và cutoff. Cùng tape đối chiếu uninterrupted, chunked và detached. Giữ scoped synthetic và observed/Original provenance.
- [x] Cold restore và rollback trên checkpoint đã ghim. Cả hai role đạt 16 packet Q121 `/141–148`, OMA seeded và slot khác root. RI archive và cutoff có tiến trình riêng. Rollback `/147` đạt bốn packet trên cặp predecessor. [Phạm vi restore đã thực thi](../docs/upgrades/CONVERGENCE_ACCEPTANCE.md#nghiệm-thu-kỹ-thuật-chung-và-điều-kiện-ci)
- [ ] Hoàn tất hiệu năng/retention theo workload thật sự đã được duyệt. Đo fresh/prepared, wall, RSS, callback/copy/actual work và đồ thị state/retention, có đối chứng đúng lịch và exit gate trong guide. Dùng fixed synthetic cho scoped control và dùng bộ representative đủ quyền cho claim tương ứng.
- [ ] Review độc lập chính xác từng artifact, source và disposition, rồi cleanup. Xuất ứng viên, tests/matrix, residuals, owner confirmations và nhánh/pin rollback. Mọi điều kiện bắt buộc trước CI phải đạt hoặc có disposition có chữ ký mà guide chấp nhận. Các phần của signoff phụ thuộc kết quả CI vẫn mở, với owner và điều kiện chốt ở E. Các điều kiện dành cho merge/release được ghi riêng theo gate của chúng.

[Biên nhận và test hội tụ hiện có](../docs/upgrades/CONVERGENCE_ACCEPTANCE.md#nghiệm-thu-local-trên-9550a02) · [Q121 roster](../docs/upgrades/q121-16/Q121_CONVERGENCE_HANDOFF.md#kiểm-thử-cold-restore-và-cleanup) · [RI roster](../docs/upgrades/ri/RI_CONVERGENCE_HANDOFF.md#hợp-đồng-phải-kiểm-lại-trên-sha-ghép-cuối)

Ứng viên `65e120f` có core rebuilt trùng byte, RI/OMA closed
cash mô phỏng đạt và cặp đã qua restore/rollback. Q121 RC07 audit
hữu hạn ghim cùng artifact. Các cổng scope bắt buộc tiếp tục theo
bảng owner trước E. [Biên nhận fixture, artifact và cleanup](../docs/upgrades/convergence-65e120f-receipt.json) ·
[Quyết định theo owner trước CI](../docs/upgrades/CONVERGENCE_ACCEPTANCE.md#quyết-định-của-owner-trước-ci)

`ab8a40c` giữ native build inputs đã ghim và qua 1.373
ca trên mỗi role, thêm phép so trace V3 10.000 bar source.
Đã có chứng cứ exact scoped ATM-10 và RI ALC-05/V11-16
trên cặp predecessor. Lượt Native Event đầy đủ sau sửa và
các owner exit vẫn theo checklist. [Biên nhận mới](../docs/upgrades/convergence-local-followup-receipt.json)

`7ff1891` có hai wheel trùng byte, 1.634 ca trên mỗi role và
1.173 ID Native Event trên source với native đã cài. P0, closure,
API-04, hai smoke và cổng score/RSS đều đạt ở local CPython 3.12.
Restore/rollback đạt 14 lệnh. Q121 T20 và OMA fixed-fact V2 cùng
workload Modes 1/4/5 có chứng cứ phạm vi chính xác. Các điều kiện
Original, R05, signed owner và đường chạy đầy đủ giữ gate trước E theo sổ.
[Biên nhận ứng viên local](../docs/upgrades/convergence-v2-pre-ci-receipt.json) ·
[Quyết định còn mở theo owner](../docs/upgrades/CONVERGENCE_ACCEPTANCE.md#quyết-định-của-owner-trước-ci)

`9d86f30` mở rộng fixed-fact valuation V2 cho dòng vốn raw đã
admit từ đúng source clock. Cold restore giữ cùng NAV, phí và
unit drawdown. Hai core wheel trùng hash và cả ba vai trò đạt
1.752 ID. Q121 thêm proof T03/E121-03, T40 và CAU-04 cùng năm
manifest. RI thêm 43 ca, rà 29 signoff và bind lại V11-01 trên
artifact mới. R05, Original, signed owner và full BAR1M giữ cổng
theo sổ trước E. [Biên nhận](../docs/upgrades/convergence-stream-capital-receipt.json)

Checkout `7bc94cb` đã chạy lại cả 1.173 Native Event theo 33
shard và cả 14 lệnh restore/rollback trên artifact hiện tại.
Local gate CPython 3.12 có 30 ca P0, 17 ca closure, score/RSS
và hai Rust smoke. Q121 thêm I72-02/API-14. OMA thêm bốn ca
END-06/08 với cùng native account, fill, mark muộn và feedback.
R05, Original và signed authority, full BAR1M giữ gate trước E.
[Biên nhận exact checkout và owner](../docs/upgrades/convergence-current-native-owner-receipt.json)

Checkout `421f9f7` bảo vệ clock native bar close và đọc
Quick V2 theo chuỗi gốc. Hồi quy ba vai trò 2.141 ID mỗi vai
trò. Restore/rollback 14 lệnh trên cặp core mới. Q121 có đối
chứng shared scenario margin. OMA có gross admission với mark
đúng hạn và đến muộn trên hai chế độ feedback. RI có Quick
catalog trên archive V2. R05, Original, signed owner, full BAR1M
và các chứng cứ ngoài fixture vẫn giữ gate theo sổ.
[Biên nhận checkpoint trước CI](../docs/upgrades/convergence-bar-ingress-owner-receipt.json)

Runtime `312f15e` đặt cùng guard bar-clock tại native intake, append
và durable validation. Đối chứng wheel cũ tái hiện fill trễ sai và
bản sửa đọc lại các packet hợp lệ đã ghim. Hai wheel và source
đạt 2.153 ID mỗi vai trò, Native Event 1.173, Rust 1.855, restore
14 lệnh. Q121 bổ sung HDA-09 và ATM-04. RI bổ sung V11-01 và cửa
sổ V11-16 hữu hạn. Cổng owner và phê duyệt E giữ nguyên quyết định.
[Biên nhận trên artifact](../docs/upgrades/convergence-native-bar-clock-receipt.json)

`84dbc13` khóa capture của cả hai workflow vào hash đã kiểm ở stage
và lúc cài native. Hai layout offline đạt, sáu sai khác bị từ chối,
18 test công cụ đạt. API-06 và Quick V2 có thêm readback trên artifact
đã ghim. OMA A047 tái hiện FAIL bắt buộc ở CLK-03/07 và INT-10.
Sửa feedback phụ thuộc state và chạy lại exact fixture trước khi gửi
gói duyệt E.
[Biên nhận CI, archive và feedback](../docs/upgrades/convergence-ci-custody-archive-receipt.json)

## E · CI thực trên ứng viên đạt exit

Phạm vi kỹ thuật theo quyết định mới của Bobby ở B7 dùng các kết quả
local đã xác minh. Original RI và first-shadow R04 giữ điều kiện
nghiên cứu/phát hành tương ứng. Pin SHA/tree dùng giá trị trong lần
trình duyệt E của B7, cùng sổ giới hạn claim và biên nhận A179.
[Gói trình Gate E B7](QUANTBT_THREE_TRACK_CONVERGENCE_NEXT_ACT_V1_VI.md#b7--quyết-định-của-bobby-và-gói-trình-gate-e)

- [ ] Sau khi đạt các điều kiện trước CI của A–D, trình một gói duyệt riêng gồm exact SHA/tree, phạm vi đã nghiệm thu, dispositions owner và hai workflow. Ghi owner và điều kiện chốt sau CI cho phần phụ thuộc kết quả run, gồm RI signoff 1, 11, 12, 19, 27, 28 và 29 khi áp dụng. Giữ gate release riêng. Có phê duyệt riêng cho ứng viên thì mới push, mở draft PR hoặc dispatch.
- [ ] Sau phê duyệt, push exact ứng viên **chỉ** lên ref `integration/q121-ri-oma-convergence` của `origin` (`BobbyAxerol/quantbt`). Ghi expected SHA/tree, upstream, workflow và target trước push. Dùng `workflow_dispatch` trên ref đã duyệt và truyền `expected_commit`, `expected_tree` vào cả hai workflow. Đối chiếu metadata run và `checkout.txt` có hash của từng job với pin. Draft PR sang `dev` phục vụ review và test bổ sung. Với lượt PR, ghi SHA/tree job thực sự checkout và đối chiếu lại phần chịu ảnh hưởng nếu tree khác. Nếu dispatch không nhận input trên ref được duyệt, cần chốt đường giữ artifact và receipt của đúng checkout trước khi dùng kết quả cho E.
- [ ] Chạy [CI](../.github/workflows/ci.yml) và [Native Event API 0.4 Gate](../.github/workflows/native.yml) trên đủ matrix CPython 3.11/3.12/3.13, giữ cổng workspace Rust, manylinux artifact và clean install của workflow. Theo dõi đến terminal; lưu run ID, attempt, SHA/tree, job/matrix, hash artifact và raw gate logs. Kiểm thất bại, sửa trong scope, niêm phong nguyên nhân và rerun workflow bị ảnh hưởng trên pin mới.
- [ ] Đóng CI chỉ khi các job bắt buộc đạt trên cùng ứng viên đã nghiệm thu, và review đối chiếu remote artifact/ABI/clean-consumer. Chốt các signoff cần kết quả CI trên đúng tuple, giữ disposition cho phần merge/release. Commit Markdown báo cáo cuối, strict JSON receipt và liên kết unified plan. Ghi candidate, owner disposition, các scope được chứng nhận, bằng chứng, giới hạn còn có hiệu lực và rollback. Các gate CI thất bại/thiếu input vẫn mở theo đúng trạng thái.

### B8 · Gói duyệt một lần cho Gate E và phần RI chờ CI

- **Goal đề xuất** `q121-ri-oma-gate-e-ci-ri-closeout`
- **Trạng thái** `APPROVAL_PENDING`
- **Worktree và đích push** `upgrade/local/q121-ri-oma-convergence`, chỉ fast-forward lên `BobbyAxerol/quantbt:integration/q121-ri-oma-convergence`.
- **Nền kỹ thuật** `5cbc1d9914cb7e53313115df3508b189240c7a34`, tree `f869cb0ed4445459f9e6ab1960ee56d15c80a357`. Pin khởi chạy được trình kèm gói sau khi commit tài liệu B8. Delta từ nền đến pin khởi chạy gồm tài liệu B8 và các liên kết kế hoạch. Handoff Q121 `95d4679`, RI `3000958`, OMA `26aaa56` là các mốc đối chiếu owner. [Unified plan](implement.md#gate-e--gói-duyệt-một-lần-và-chốt-ri) · [Sổ Step 58](../docs/upgrades/ri/CONVERGENCE_SIGNOFF_GATES.md)

**Mục tiêu.** Đưa ứng viên hội tụ qua hai workflow hosted với đủ
sáu job CPython 3.11–3.13, xác minh gói cài trên cùng commit/tree,
rồi chốt phần phụ thuộc CI của RI #01/11/12/19/27/28/29. Dùng
scope mô phỏng, route công khai và các điều kiện nhận bằng chứng
đã chốt của ba guide trong gói này. [Q121 V1.4](QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md) ·
[RI V1.2 §13.3](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#133-acceptance-and-completion) ·
[OMA V1.2](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md)

**Quyền sau khi Bobby duyệt.** B8 thay yêu cầu xin duyệt lại từng
pin ở B7 cho các commit kế tiếp đáp ứng toàn bộ điều kiện dưới
đây. Mỗi commit/tree vẫn được ghim trong journal, dispatch và
receipt. Quyền bao gồm sửa nguyên nhân, chạy tái hiện và hồi quy,
commit local với tác giả BobbyAxerol, push fast-forward và
dispatch hoặc rerun hai workflow hiện hành. Giữ bằng chứng cho
từng attempt và báo tiến độ sau thay đổi có ý nghĩa. Người thực
hiện có thể dùng grant GitHub hiện hành cho đúng repo và ref.
[B7](QUANTBT_THREE_TRACK_CONVERGENCE_NEXT_ACT_V1_VI.md#b7--quyết-định-của-bobby-và-gói-trình-gate-e)

| Bước | Việc thực hiện và cổng thoát |
| --- | --- |
| **E1 · Ghim và chạy** | Xác minh worktree sạch, nguồn gốc commit, tree, ba handoff, ref remote và hai workflow. Ghi pin trước push. Dispatch [CI](../.github/workflows/ci.yml) và [Native Gate](../.github/workflows/native.yml) với `expected_commit` và `expected_tree`. Chạy song song khi hai luồng độc lập. Khi đang xử lý blocker Rust/fixture của Native, có thể chạy Native trước rồi gửi Core ngay sau bước Rust của cả ba job. Lượt trên SHA cũ giữ vai trò chẩn đoán. |
| **E2 · Theo dõi đến terminal** | Lưu run ID, attempt, job, checkout và bước đang chạy. Dùng sleep 45–60 giây giữa lần kiểm, theo backoff do GitHub yêu cầu và giữ timeout của workflow. Theo dõi cả hai workflow đến terminal. Khôi phục theo ID/attempt đã lưu khi session bị gián đoạn. Đối chiếu danh sách run trước khi gửi lại lệnh dispatch chưa rõ kết quả. |
| **E3 · Sửa và chạy lại trong scope** | Giữ log lỗi gốc. Xác định root cause và owner theo file, symbol và hợp đồng của ba nhánh. Sửa lỗi tương thích compiler/runner, fixture, đóng gói hoặc hồi quy thuộc hành vi đã duyệt. Chạy tái hiện và kiểm chịu ảnh hưởng với oracle độc lập khi lỗi chạm ledger, clock hay execution. Giữ đủ matrix, kiểm checkout, roster và độ chặt của assertions, lint, ABI và clean install. Commit tiếp nối trên nhánh hội tụ, ghi pin mới và tự chạy lại. Nếu pin đổi, cặp workflow dùng để chứng nhận phải chạy trên cùng pin mới. Lỗi hạ tầng tạm thời được đối chiếu với log trước khi rerun. |
| **E4 · Kiểm artifact** | Hai run và sáu job bắt buộc đạt trên cùng pin. Đối chiếu `checkout.txt`, run/attempt, parity nguồn/gói, `SHA256SUMS`, wheel `RECORD`, sdist, native ELF/ABI và clean wheel/sdist smoke. Giữ raw logs, archive hash, artifact ID và manifest. Phân biệt các ca Core chạy từ source checkout với native đã cài và các ca thực sự chạy trên core wheel đã cài. |
| **E5 · Chốt RI và bàn giao** | Đính bằng chứng từng hàng bên dưới vào sổ RI, đối chiếu với roster/log thực chạy. Ghi `PASS_SCOPED` khi đủ phần CI của hàng. Nếu còn gap kỹ thuật trong scope, bổ sung phép kiểm trên artifact/pin tương ứng. Commit báo cáo Markdown, JSON receipt và cập nhật unified plan. Commit tài liệu sau CI trỏ về đúng ứng viên đã kiểm. Kết thúc Goal khi E1–E5 đạt, báo cáo phạm vi chứng nhận và nợ còn lại trước quyết định release. |

#### Phần RI được chốt bằng Gate E

| Step 58 | Bằng chứng phải đính trên ứng viên đạt | Owner và phần còn theo guide |
| --- | --- | --- |
| **01** | Checkout, parity nguồn/gói, clean core/native và ABI. Gắn V11-01 theo biên nhận đúng artifact đã chạy. | RI-01/12 và Q121 xác nhận tuple phát hành. |
| **11** | Native Rust/ABI/clean install, cùng log depth, recorded order reports, imported cash và durable lifecycle theo roster. | RI-12, Q121 và WFO giữ rollback, hiệu năng/WFO theo profile và các biên nhận tương ứng. |
| **12** | Hai run, sáu job, archive review và đối chiếu cổng bắt buộc. | RI-12 và release owner chốt disposition phát hành. |
| **19** | Log canonical producer và typed readback, gồm native replay, Quick cash, outcome projection và imported cash khi thực chạy. | RI-01/02/04/12 và Q121 giữ quyền nguồn, signed cash/FX, TWR và membership theo claim. |
| **27** | Log provider vintage và lifecycle budget, kèm đúng checkout và artifact. | RI-02/03/12 và WFO giữ provider tuple, concurrency và portability theo scope. |
| **28** | Log Quick, Research, Forward và APF dossier, kèm package parity và smoke. | RI-11/12 và strategy owners giữ transport production và pilot theo scope. |
| **29** | Manifest sáu job, artifact review và đối chiếu receipt rollback, dispositions cùng Q121 pilot/critical pairs áp dụng. | RI-12, Q121, WFO và release owner giữ quyết định final delivery. |

Mỗi hàng ghi run/attempt/job, selector hoặc bước workflow thực
sự xuất hiện trong log, hash artifact, kết quả và giới hạn. Bảy
verdict ở đây là phần kỹ thuật của Step 58. Sổ phát hành 29 mục
giữ chữ ký theo owner, cùng các điều kiện về Original, dữ liệu
thực và archive. RI-10 production giữ `PLAN_ONLY`. RI-F giữ
zero looks. Với selector bắt buộc còn thiếu trong log, chạy ca
bổ sung trên artifact đúng pin bằng fixture hoặc nguồn đã có
quyền. Ghi đây là bằng chứng bổ sung và gắn log riêng vào hàng
tương ứng. Chốt bảy phần kỹ thuật theo các phép kiểm thực tế
và chuyển điều kiện release còn mở vào báo cáo bàn giao.
[Sổ RI và yêu cầu theo hàng](../docs/upgrades/ri/CONVERGENCE_SIGNOFF_GATES.md)

#### Quyết định của Bobby về nơi chạy các ca archive

Bobby duyệt nhận bằng chứng legacy qua một cổng local bắt
buộc, sử dụng đúng archive, source và interpreter của từng
hồ sơ. Hai workflow public và sáu job vẫn chạy trên cùng
SHA/tree của ứng viên. B8 yêu cầu cả kết quả hosted và bằng
chứng local trước khi E4/E5 đạt.

Chỉ chuyển những ID công khai đã xác minh có assertion về
định danh hoặc nội dung của artifact lịch sử đích danh và
cần đầu vào hoặc interpreter đã ghim. Ghim từng node ID,
hash file test và roster. Ghi manifest phủ đủ ID đã chuyển
trong log của mỗi Core job. Giữ các ca có thể kiểm hành
vi tương đương bằng fixture công khai trong matrix.

Cổng local ghép từng node với đúng nguồn, môi trường và
artefact lịch sử. Một verdict PASS cần log/JUnit xác nhận
đúng node thực chạy và đối chiếu binding của biên nhận.
Giữ lỗi gốc, điều kiện còn mở và provenance của từng lượt.
ID thiếu, trùng, sai pin hoặc chưa có PASS chặn Gate E.
Giữ raw archive và log nhạy cảm ở nơi có quyền đọc.
[Unified plan](implement.md#gate-e--gói-duyệt-một-lần-và-chốt-ri)

#### Nguồn lực, lưu bằng chứng và điều kiện cần quyết định

- Dùng matrix chuẩn trên GitHub và một build worker/Cargo job local. Tái dùng tối đa ba subagent cho các việc độc lập như phân tích log, review sửa lỗi và đối chiếu RI. Một đầu mối commit, push và cập nhật journal. Dùng ngân sách build/test của kế hoạch chung. Với lượt kiểm Rust hẹp, ưu tiên dùng lại A043 nếu source/dependency và môi trường tương thích.
- Giữ sàn 5 GiB và 10.000 inode. Trước mỗi lượt ghi vùng scratch, đỉnh tăng dự báo và danh sách giữ. Dự trù tối đa 96 MiB cho một archive, 384 MiB cho lượt thu đầy đủ và 512 MiB tổng bằng chứng tăng thêm trong Gate E. Tải theo kích thước công bố, kiểm hash ngay và đọc trong archive khi phù hợp. Giữ raw FAIL, artifact chính xác, nguồn và môi trường offline. Chỉ dọn scratch đã xác minh ignored, inactive và tái tạo được. Mỗi exit ghi cleanup, hash kiểm lại và chênh lệch byte/inode thực đo. [Runbook cleanup](../docs/BUILD_TEST_CLEANUP.md)
- Mỗi lỗi hoặc debt ghi ID, tác động, SHA/tree/attempt, owner, evidence, bước đã thử, trạng thái và điều kiện đóng. Chỉ mở quyết định mới nếu cần đổi hợp đồng/default hoặc phạm vi chứng nhận, thiếu quyền dữ liệu/repo, remote lệch lineage, hoặc phải vượt ngân sách đã duyệt. PR, merge, release, publish, đổi version và đóng issue thực hiện qua cổng riêng.

#### Nội dung Bobby duyệt và bật Goal một lần

> Tôi duyệt Goal `q121-ri-oma-gate-e-ci-ri-closeout` theo B8 và
> pin khởi chạy được trình kèm. Tôi ủy quyền toàn bộ E1–E5, gồm
> sửa lỗi trong scope, kiểm lại, commit với tác giả BobbyAxerol,
> push fast-forward và chạy lại hai workflow trên các commit/tree
> tiếp nối đủ điều kiện. Ghi và báo từng pin để truy vết. Duyệt
> này áp dụng cho các lượt sửa và rerun hợp lệ cho tới khi Gate E
> đạt và phần phụ thuộc CI của RI #01/11/12/19/27/28/29 được chốt.
> Theo dõi đến terminal, dùng sleep trong lúc chờ, thu bằng chứng,
> cleanup và báo cáo trước quyết định release.

## Budget, parallel và journal

- Ưu tiên join evidence sẵn theo ID trước khi rerun. Một runtime/build worker, một Cargo job và tối đa ba subagent làm rà soát/source work độc lập theo owner. Dùng một đầu mối merge. Nếu CI hỗ trợ matrix song song, theo dõi trên runner cấu hình sẵn.
- Đề xuất 30 giờ local cho cả vòng, scratch tăng thêm tối đa 3 GiB mỗi lượt, 5 GiB free và 10.000 inodes dự phòng. Cargo target tối đa 1,5 GiB mỗi target, RSS native tối đa 2,5 GiB. Giữ ≤96 MiB bằng chứng mới mỗi lượt và ≤512 MiB toàn gói. Workload performance, replay hoặc branch artifact lớn chỉ chạy khi ràng buộc được envelope và quyền đã ghi; gate CI dùng timeout hiện hành của workflow. Lưu log và receipt mỗi lượt với cleanup.
- Inventory dưới `.maturin/convergence-acceptance/` cho lượt mới. Trước thực thi ghi exact scratch/retained paths, dự báo disk/RSS, chủ sở hữu, source pin và fixtures. Dọn các path mới, ignored và inactive đã rà `/proc`. Giữ tất cả wheel/sdist, raw input có custody, logs, FAIL, Git và môi trường dùng chung; verify hash và ghi free bytes/inodes quan sát được.
- Sau mỗi chặng append journal với trạng thái, scope, exact evidence, technical debt và owner. Ghi `PASS_SCOPED`, `FAIL`, `INCONCLUSIVE`, `BLOCKED` hoặc disposition đã duyệt theo đúng ý nghĩa. Commit file của chặng sau kiểm chứng. Gói local bao gồm sửa và rerun thuộc scope. CI theo phê duyệt riêng ở mục E. Trình quyết định khi thiếu authority hoặc cần đổi scope/pin/budget.

## Nội dung phê duyệt Goal

> Tôi duyệt tiếp tục Goal `q121-ri-oma-convergence-full-acceptance-ci` trên nhánh hội tụ. Hoàn tất checklist A–D theo unified `upgrade/implement.md`, ba guide và sổ 714 ID. Xử lý gap thuộc quyền và đủ đầu vào, sửa pre-CI, chốt exact artifact, chạy hồi quy, nghiệm thu, cleanup và commit. Dùng ba subagent song song theo owner khi phạm vi độc lập. Sau khi cổng local và owner đạt, gửi một gói xin duyệt riêng cho exact ứng viên và hai workflow ở mục E. Quyền dữ liệu, RI-F first-look và release theo gate riêng.
