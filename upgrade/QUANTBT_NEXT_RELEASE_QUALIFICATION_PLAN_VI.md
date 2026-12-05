# QuantBT · Kế hoạch nghiệm thu phiên bản sau v1.2.1

Ngày 04-12-2026 UTC. Trạng thái `PLAN_REVIEW_READY`. Kế hoạch giữ 16 phase Q121, 12 track RI và 12 track OMA. Các nhóm NEXT-00 đến NEXT-06 là thứ tự thực hiện trên cùng nhánh tích hợp. [Unified plan](implement.md#post-v121-next-release)

<a id="release-envelope"></a>
## 1. Mục tiêu và mốc kế thừa

Mục tiêu là nâng độ đúng của backtest trên các endpoint dùng chung khi có nhiều chân lệnh, reserve hoặc debt, mark/FX đến muộn và các sự kiện thanh lý. Người dùng cần nhận biết từ SDK profile nào hỗ trợ từng tổ hợp, có thể đọc lại chính ledger đã tạo kết quả và có đường migration khi hành vi cũ thay đổi. Paper/demo/live có cột nghiệm thu theo môi trường và tài khoản tương ứng. [Kiến trúc ExecutionPlan](../docs/architecture/execution-plan.md) · [Phạm vi v1.2.1](../docs/upgrades/CONVERGENCE_PR_DRAFT.md)

Đề xuất **`quantbt-engine 1.3.0`** nếu bản kế tiếp đưa vào thêm capability execution/risk opt-in và giữ tương thích SDK. Dành **`1.2.2`** cho bản sửa tương thích hoặc CI cần phát hành riêng nếu maintainer chọn. Chốt core, native version, ABI, dependency pins và migration sau khi có diff và cặp artifact của phạm vi thực tế. Kế hoạch hiện dùng source và metadata, chưa chạy runtime hay đổi version. [Handoff F3/F4](implement.md#gate-f4--bàn-giao-nhánh-nâng-cấp-sau-v121)

| Mốc | Phạm vi có thể kế thừa |
| --- | --- |
| Public `v1.2.1` | Source `4794f92f9f052ef90bd081f0375400c1f752bf73`, tree `4fcc68aa86838de0e9801976cdc498c4c33816b7`. Core `1.2.1` wheel/sdist, native `0.4.4` ba wheel manylinux x86-64 CPython 3.11–3.13. Native Release 4/4 job, Public Consumer 6/6 Ubuntu 22.04/24.04. [GitHub Release](https://github.com/BobbyAxerol/quantbt/releases/tag/v1.2.1) · [Native Release](https://github.com/BobbyAxerol/quantbt/actions/runs/47277313390) · [Consumer](https://github.com/BobbyAxerol/quantbt/actions/runs/47314351901) · [Core](https://pypi.org/project/quantbt-engine/1.2.1/) · [Native](https://pypi.org/project/quantbt-native/0.4.4/) |
| Gate E và bằng chứng trước public | B8 trên `5903c73` là kết quả kỹ thuật riêng cho đúng source/artifact. A151 và A182C–A207 giữ oracle, failure và scope từng route. Đọc successor khi cùng clause đã có kết quả mới hơn. Giữ điều kiện owner và các giới hạn của bằng chứng trước đó. [Gate E](../docs/upgrades/convergence-gate-e-5903c73.md) · [B8 RI](../docs/upgrades/ri/convergence-gate-e-5903c73-step58.json) · [Báo cáo OMA](../docs/upgrades/oma/oma-12-report.md) |
| Nhánh tiếp nối | `feat/quantbt-post-v1.2.1-qualification` có mốc rà soát `90e66161abc868908c04808985c0e068695f43dc`, tree `c8ddc8a6906f4b7d666c14d41cba8afb3984893b`. Bản sửa release workflow `4018dc5` từng được dùng qua workflow dispatch trên source tag. Đưa bản sửa vào tuyến qua `dev`, kiểm lại fresh merge-base và remote refs lúc mở PR. |
| Census yêu cầu | **714 ID gốc** gồm 310 Q121, 216 RI và 188 OMA. Q121 có 734 field và 96 work package. RI có 29 quyết định signoff. OMA có 32 dòng COR/SDK, 23 ID authority và 10 nhóm owner. Các sổ con dùng để xác định phần còn thiếu trong cùng ID. [Census hội tụ](../docs/upgrades/convergence-acceptance-intake.json) · [Join owner](../docs/upgrades/convergence-owner-evidence-join.json) |

Phạm vi kỹ thuật đề xuất đầu tiên là package mô phỏng #69/#70, hai điều kiện riêng của #71, BAR1M delayed isolated và coherent multi-market theo profile, RI readback khi producer có đúng facts, cùng CI tự động trên roster đúng. Hedge vật lý, funding nhiều tiền tệ, APF optimizer và WFO đại diện có exit riêng để chốt mức nào đưa vào cùng phiên bản. Public venue, quyền Original, deployment và hiệu quả nghiên cứu theo từng claim. [Guide Q121](QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md) · [Guide RI](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md) · [Guide OMA](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md)

| Guide đã đọc trên mốc source | SHA-256 |
| --- | --- |
| Q121 V1.4 | `436752f1b60877f24bfe8453b9e99f9abdf34bade345839b4cb7ab3f633955bc` |
| RI V1.2 | `8f81745465ed3c954cf06e54a3a0b57ffab8d997424d13818735e86f8a4b2b96` |
| OMA V1.2 | `931f1c121a75976f8ae444fa72df8c3f66e2a4b01ffb6e33674aa6a9d431b12e` |

<a id="next-release-issues"></a>
## 2. Issue public và phép thử đóng

Ngày rà soát GitHub có bốn issue mở #69–#72. #68 đã đóng qua PR #74. Giữ hai public route, ba kỳ settlement/ngày, equity `1.000 → 1.000 → 1.003 → 1.006` trong fixture D1 và các đối chứng alias, zero, entitlement. Khi exposure đổi trong ngày, dùng luồng funding event thực theo clock của vị thế. #30 và #41 là regression lịch sử. [Issue #68](https://github.com/BobbyAxerol/quantbt/issues/68) · [PR #74](https://github.com/BobbyAxerol/quantbt/pull/74) · [W04 theo từng clause](../docs/upgrades/q121-16/convergence-b6-q121-issue-clause-join.json)

| Việc và owner | Bằng chứng hiện tại và quyết định cần chốt | Exit public |
| --- | --- | --- |
| **#69** · Q121 package/account, OMA policy | Native financed spot–perp và borrow quota ordinary đã có. Guard ordinary từ chối package. Dùng staged borrow/risk của package để mở rộng đúng phần quota cần có. Ghim hạn mức hai tài sản spot trong một Arb/TriArb, account/margin profile và thứ tự trả reserve khi một chân thất bại. [Quota owner](../rust/crates/quantbt-engine/src/account/carry/orders/borrow_quota.rs) · [Package financial owner](../rust/crates/quantbt-engine/src/account/carry/orders/packages/financial.rs) · [Issue #69](https://github.com/BobbyAxerol/quantbt/issues/69) | Public route với hai chân phải vay, finite per-asset credit, hai intent cạnh tranh, pre-reserve, partial/reject, phí theo currency, lãi theo thời gian và principal thực còn nợ kể cả borrow trước fill, repay/release đúng một lần và residual. Literal journal cân từng tài sản qua one-shot/warm/cold. Kiểm variant `ContractType.LINEAR` lịch sử nhận hướng dẫn migration hoặc lỗi có kiểu trước khi phát sinh bút toán. |
| **#70** · Q121 package/SDK, OMA | Native family sequential đã chạy `100 → 198 → 588.06 → 97.0299`. Rust atomic có ba leg ở mức generic. Public atomic đã kiểm hai leg. Maintainer cần chọn adapter legacy hoặc migration có tên cho `TriangularArbSpec`, và chọn atomic prefunded fixed lots hay atomic sizing theo staged net output. Loại sau cần hợp đồng staging được version hóa. [PackagePlan](../src/quantbt/core/package_execution.py) · [Atomic tests](../rust/crates/quantbt-engine/src/account/carry/orders/packages/atomic_tests.rs) · [Issue #70](https://github.com/BobbyAxerol/quantbt/issues/70) | Port public/installed ba leg với fee và balance theo từng coin. Precommit fail ở leg 2/3 phải hoàn cả staged state và depth. Postcommit transport fail giữ journal và report trạng thái thật qua restart. Quote/depth thiếu, base/quote/third-fee, rounding và tail residual có đối chứng. Chỉ ghi claim atomic settlement của venue khi có firm quote/finality riêng. |
| **#71A** · Q121 risk/carry, OMA, owner dữ liệu Original | Native receipt family đã tách exposure, reward/rebase và hedge fills. Reproducer legacy `freeze_on_entry=True` còn cần dữ liệu/config gốc có quyền sử dụng hoặc quyết định migration có scope. Chọn policy rehedge explicit và giữ hành vi cũ nếu cần tương thích. [Issue #71](https://github.com/BobbyAxerol/quantbt/issues/71) · [W04](../docs/upgrades/q121-16/convergence-w04-w03-p3-final-applicability.json) | Literal theo event time cho unit rebase, reward cash, hedge trade và cost. Kiểm hedge drift dưới frozen và policy mới, partial/reject, late rate, exposure thực và carry một lần. Chạy route Original hoặc tuyến migration đã được duyệt trên cùng facts. |
| **#71B** · Q121 risk/execution, OMA | V4 đã giữ +10/−10 lots, equity 1.000, hai fills và zero liquidation trên đường chung. Legacy independent wicks là clause riêng. Bổ sung đối chứng basis/depeg gây breach thật trên public portfolio route đã chọn. [Chronology tests](../tests/q12116/test_event_chronology_owner.py) | Chỉ thay common shock trong cùng exposure thì tài khoản hedge cân còn nguyên. Ca basis breach giữ cùng trạng thái đầu và thay đúng relative path đã đăng ký. Action thật dùng bằng chứng as-of, quote đúng phía, partial/liquidation fees, cash/debt/residual và restore. Tách MARKET reduce sẵn ở Open khỏi Low về sau. Giữ kết quả từng đường khi thứ tự intrabar chưa xác định. |
| **#72** · APF/RI và portfolio research | Issue chỉ có tiêu đề. Diagnostics đã có correlation có dấu, MI, covariance, signed contributions, equal weight và inverse volatility. Chốt Diagnostics có đủ yêu cầu hay thêm constrained portfolio optimization. Nếu cần solver, đề xuất bắt đầu long-only minimum variance trên frozen covariance và caps. [Dependence](../src/quantbt/diagnostics/apf/dependence.py) · [Risk](../src/quantbt/diagnostics/apf/capital_risk.py) · [Issue #72](https://github.com/BobbyAxerol/quantbt/issues/72) | Diagnostics qua ví dụ SDK và archive trên đúng window/census, cash-aware return, PSD và missingness. Nếu thêm solver, oracle hai tài sản tính được bằng tay, tổng weight bằng 1, caps, singular covariance, infeasible input, cùng cutoff và tie-break. Output weights/provenance qua APF hiện có. Gắn đóng issue khi phạm vi đã thống nhất và đủ bằng chứng trên default branch. |

PR theo owner vào tuyến tích hợp ghi `Refs #...` theo clause thực tế. PR promotion dùng closing keyword chỉ cho issue đã đạt đầy đủ exit, gắn CI và trạng thái các clause. Kiểm lại issue và default branch khi chuẩn bị PR. [Quy tắc liên kết PR](https://docs.github.com/en/issues/tracking-your-work-with-issues/using-issues/linking-a-pull-request-to-an-issue)

<a id="next-release-q121"></a>
## 3. Q121 · Economics, execution, APF và WFO

### 3.1 Phạm vi 16 phase

| Phase | Bằng chứng kế thừa và phần cần chốt |
| --- | --- |
| Q121-01 | Baseline và W04 đã ghim. Cập nhật bốn issue mở, five-manifest binding và claim trên successor. |
| Q121-02 | Typed identity/units/data theo scope. Ghim profile, conversion, precision, market/time role, source rights và missingness cho các tuple mới. |
| Q121-03 | Causal scheduler và FFI scoped. Packet có pending intent vòng qua close hoặc side identity mới cần ABI/capability và rollback test. |
| Q121-04 | Account writer, FillReplay, cash/valuation scoped. Dùng cùng ledger cho hai spot legs, reserve, fee currency và signed reader. |
| Q121-05 | Funding #68 và named accrual/repay đủ scope. Tiếp tục carry nhiều currency, #69 và rebase #71A với entitlement trên lots đang thực có. |
| Q121-06 | Paid expiry recorded V6 và predecessor guards đã chạy. Nếu đổi profile, kiểm finality, old packet và opening/closing state. Options/inverse cần oracle theo sản phẩm đã chọn. |
| Q121-07 | Margin fixed state và modeled action đã có. Coherent cross, physical hedge và theo dõi pool dùng executable depth, capital IDs, stale FX và action/recovery thực. |
| Q121-08 | Admission/TIF, resize, late feedback và fail guards đã kiểm theo route. Recheck pending cancel/revision, shared reserve và money clocks khi ghép. |
| Q121-09 | L1/depth và BBO/queue theo mô hình giới hạn. Profile mới phải ghim depth/priority/arrival, lệnh stop stale và partial. Venue cadence có bằng chứng riêng. |
| Q121-10 | Scoped multi-TP/bracket và actual-fill rearm. Campaign adaptive, reduce-only capacity và fee của partial làm theo profile đã khai. |
| Q121-11 | Package DAG, fee, residual và generic atomic journal tái sử dụng. Chốt #69/#70 và contract scope cho quote/finality. |
| Q121-12 | Native family và sequential triangular ready theo route. Chốt SDK migration, legacy refuse/compatibility và exit gia đình chịu ảnh hưởng bởi #69–#71. |
| Q121-13 | APF canonical returns/data sources scoped. Gắn signed cash/FX, membership, roles/cutoff và archive producer khi claim đọc dữ liệu thực. |
| Q121-14 | Descriptive dependence/risk/contribution đã có. #72 và joint research cần chọn objective/constraint và same-capital controls tách bạch. |
| Q121-15 | WFO integration theo mode đã kiểm. R04–R07 bên dưới áp theo workload, preparation, retention và public consumers. |
| Q121-16 | 16.1–16.6 giữ nghiệm thu theo phạm vi. 16.7 P0–P3, 16.8 W01–W06 và R08 whole scope còn mở theo từng điều kiện. |

Q121-04/05/07 ổn định owner tiền và risk trước khi ghép 08–12. Descriptive APF 13/14 có thể tiến song song khi 02/03/04 đã ghim. Joint replay của 14 dùng đầu ra từ 11/12. Chạy 15 rồi đóng 16 trên cặp artifact cuối. [Master phase map §33](QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md) · [Trạng thái Q121-16](../docs/upgrades/q121-16/CURRENT_ACCEPTANCE_STATUS.md)

### 3.2 Cổng 16.7, 16.8 và manifest

| Gate | Cách đóng theo phạm vi successor |
| --- | --- |
| 16.7 P0 · clocks/risk | Regression V4/V5, future suffix, early MARKET reduce, prior eligible maintenance, expiry/funding ties, partial liquidation và V3 typed retirement. Missing historic boundary giữ `UNKNOWN`. |
| 16.7 P1 · actual-fill protection | Giữ A163B 3/10 được bảo vệ, late fill còn 5 lot, chia 2@110 + 3@120. Ghép race cancel/ack, adaptive campaign và actual partial fees khi có profile. |
| 16.7 P2 · sản phẩm/account | Giữ cold paid-expiry /148, named foreign debt/FX, reserve và maintenance. Thêm tier vintage, product/margin, physical hedge và special settlement đúng authority. |
| 16.7 P3 · report/WFO | R04–R07, đủ native counters, Mode 1/4/5 và retained output theo claim. APF/RI đọc canonical snapshot theo quyền. |
| 16.8 W01 · oracle | Mỗi field chịu ảnh hưởng có public witness, literal hoặc independent oracle, ca adverse bắt đúng first divergence. |
| 16.8 W02 · installed | Direct wheel, rebuild từ sdist, ELF/ABI, path import, wheel/sdist hash, old-ELF refusal, platform được hỗ trợ. |
| 16.8 W03 · docs | Chạy ví dụ SDK/CLI/preset theo installed artifact, ghi migration V3/V4, BAR1M opt-in, profile/capability và kết quả archive. |
| 16.8 W04 · issue | Rà từng clause #69–#72 và regression #68/#30/#41 chịu ảnh hưởng. Giữ locator test, artifact, limiting conditions, owner và trạng thái public issue. |
| 16.8 W05 · compatibility | One-shot, warm, cold/detached và compatible predecessor. Bảng đọc được/refuse trước session theo core/native version. Money và clock phải đối chiếu. |
| 16.8 W06 · handoff | Independent review, applicable CI, signed scope/candidate, capability matrix, hồ sơ release và rollback. R08 whole scope cần các exit còn mở tương ứng. |

ACC-01 đã đối chiếu metadata 15 file. Trên bản mới, ghim lại `acceptance_coverage_matrix` cho G-ALL-ROWS/G-AFFECTED-APF, `acceptance_data_manifest` cho G-DATA-FINAL/G-DATA-AXES, `certification_scope_matrix` cho ba trục bằng chứng, `real_strategy_pilot_registry` cho G-PILOT/G-PRESETS, `test_execution_plan` cho G-MUTATION-ROSTER và log từng attempt. [Năm manifest và cổng B6](../docs/upgrades/q121-16/CONVERGENCE_B6_APPLICABILITY.md)

| ACC | Exit còn áp dụng |
| --- | --- |
| ACC-02 | L2 thiếu size, level hoặc sequence phải báo thiếu bằng chứng đúng route. |
| ACC-03 | Slice bắt đầu có order/debt/campaign dùng đúng opening snapshot, hoặc typed refusal. |
| ACC-04 | Sparse 120 ngày và rate-change/rounding/compounding có Decimal oracle. |
| ACC-05 | Khôi phục đúng account/scheduler qua cut khó trong phạm vi packet công bố. |
| ACC-06 | Truncated prefix giữ open state, nối suffix giữ nguyên funding/interest và cash. |
| ACC-07 | Score/compact/audit giữ quyết định, tiền và counters chung đã khai. |
| ACC-08 | Deadline, kill/OOM, slow audit, cancel có last committed prefix và failure custody theo phần thực chạy. |
| ACC-09 | A156/A177 có public literal và đối chứng causal đã chạy. Khép từng field bắt buộc bằng public witness, oracle độc lập và negative bắt được sai lệch tương ứng. |
| ACC-10 | Pilot hoạt động thật theo registry khi claim. Branch chưa xảy ra giữ trạng thái chưa quan sát. |
| ACC-11 | Dependency diff xác định đúng artifact, tests và evidence phải vô hiệu hóa hoặc chạy lại. |
| ACC-12 | A158 scoped review giữ conformance. Observed integration/calibration, signed shared ledger và review scope cuối tiếp tục theo claim. |

### 3.3 Mười chín dòng follow-up trước đây

Giữ pointer của từng ID trong register B6 và các attachment successor. Cột cuối là exit khi mở rộng claim hoặc khi diff ảnh hưởng dependency của dòng đó. Companion LEG-07 theo A124, ATM-10 theo A121B, R121-16, ACC-08 và A121-24 theo packet tương ứng trong A127–A135. [Follow-up gốc](../docs/upgrades/q121-16/convergence-19-behavioral-followups-status.json) · [Scope và successor](../docs/upgrades/q121-16/CONVERGENCE_B6_APPLICABILITY.md)

| ID | Witness và exit còn áp dụng |
| --- | --- |
| Q121:I72-02 | A112 timed flows +100/−100 trên 32 mẫu. Xác minh return dependence giữ đúng khi absolute capital thay đổi. Đối chiếu cash path actual nếu claim. |
| Q121:API-29 | A119 bốn archive mô hình. Segmented sim/paper/demo/live theo provenance, horizon và quyền riêng. Output giữ NAV từng cohort. |
| Q121:R121-07 | A107/A157 liquidation/reset typed và dict. Reuse bằng fresh về equity/margin, RNG, eligibility và funding/cash cursor nếu thay đổi. |
| Q121:HDA-03 | A120 prepay/accrual, locked, partial/payout, reserve và hai ca incomplete spendability. Ghi once-only delta, null NAV khi thiếu facts và settlement đúng currency. Receipt rebase theo #71A. |
| Q121:HDA-05 | A120 inverse pre/post wallet và UPL. Oracle analytic/FD qua settle trên từng account/currency được nhận. |
| Q121:HDA-06 | A120 frozen call/put và one-sided kink. Bổ sung smooth central FD, step/domain và policy cùng fingerprint nếu mở rộng Greeks. |
| Q121:LEG-09 | A118 hai partition prefunded và một reject độc lập. Giữ cash/margin/fill tách account, ghép compound/venue khi claim. |
| Q121:ACC-04 | A112 tám ca carry sparse có full rounding/retention. Kiểm qua public route mới khi đổi policy hay session. |
| Q121:R121-05 | A114/A123/A153 FFI callback fail sau fill 1@110 phí 0,11. Giữ fill đã commit và error, dọn staged state. Kiểm public Q121-08/10 bị ảnh hưởng. |
| Q121:API-21 | A112 typed validity, stale, missing, not-listed và flat zero. Preflight giữ đúng finite support và report thiếu valuation. |
| Q121:A121-08 | A112 stale/delayed clone, common coverage 60 và corr 1. Từ chối lag/frontier thiếu data. |
| Q121:A121-12 | A119 overlap 32 observation, 4 block, 1 lineage. Giữ các mẫu số riêng, time dependence và counts khi mở rộng cohort. |
| Q121:A121-17 | A119/A127/A131 weight revision theo vintage và CI chưa phân giải. Freeze threshold, weight size và cutoffs trước khi xét cohort mới. |
| Q121:A121-21 | A109/A158 theo supplied comparison. Đối chiếu shared sleeve, fee, netting, collateral và retained residual bằng signed ledger nếu claim thực. |
| Q121:CAU-11 | A122B pre-I/O typed refusal của `dynamic_refit`/`namespace_only`. Native trigger chỉ mở qua causal public schedule có test riêng. |
| Q121:LEG-05 | A118 partial leg 3 còn 49,5 A và 288,06 C, cờ incomplete. Unwind thật, phí và FX-marked NAV so với spendable asset theo từng profile. |
| Q121:LEG-06 | A120 input/output/third-asset fee, min lot/notional và zero-round. Chứng minh minted/spendable/allocated theo actual fill. |
| Q121:API-06 | A049 hai sealed member, bốn negative và watermark. Kiểm ownership/cutoff multi-chunk khi route mới dùng live feed. |
| Q121:API-14 | A119 cash phẳng, variance bằng 0 và correlation/Sharpe undefined, cùng tiny-cash control. Signed native path giữ quantum và validity riêng. |

### 3.4 Debt WFO và tài nguyên

| Debt | Quyết định và exit |
| --- | --- |
| R04 · actual work | Có captured work và readback scoped. Ledger shadow đầu của 144 slots/RNG giữ `UNKNOWN`. Capture mới bắt đủ attempted/failed/cancelled/unreturned và disjoint leaf roles, phân biệt null với 0. Giữ same schedule/RNG/timing, cost, final decisions và renderer lineage. [Đối chiếu work owner](../docs/upgrades/q121-16/FINAL_WORK_AND_OWNER_RECONCILIATION.md) |
| R05 · same-work performance | Giữ `INCONCLUSIVE_BENCHMARK` và bỏ claim tốc độ lúc chưa đủ counter B0/ENTRY. Comparator prospective đã đăng ký 4.096 D1, bốn fold, 16 đề xuất TPE seed 731. Kiểm một cặp full work/outputs trước, sau đó nếu mở claim thì ghim 3 warm-up, 20 warm ghép cặp và 5 cold mỗi arm, khoảng tin cậy 95%, tỷ số p50 ≤1,05, p95 ≤1,10, RSS ≤1,10. [Comparator](../docs/upgrades/q121-16/CONVERGENCE_R05_PROSPECTIVE_COMPARATOR.md) |
| R06 · full result | A143 giữ giới hạn tám đề xuất. A174 ghép component A164 và cold renderer. Giữ archive carry 28 origins, 3.584 attempts, bốn accounts và FAIL/UNKNOWN gốc. Còn live full result cùng chuẩn trên hai role installed, gồm finance/trials/features rights, fold state và counters. Save/readback và render ở cùng output contract với zero re-execution. [A143](../docs/upgrades/q121-16/convergence-a143-mode4-producer.json) · [A174](../docs/upgrades/q121-16/convergence-a174-r06-component-join.json) |
| R07 · resource | Giữ scoped lifecycle, timeout và archive. Chọn đúng persistent owner cần đo, so cùng retention và CPU budget, thu RSS/FD/workers/snapshot/close. Lượt constructor lỗi và killed child giữ work chưa quan sát. [Sổ RC01–RC12](../docs/upgrades/q121-16/convergence-r07-resource-dispositions.json) |

| RC | Phạm vi giữ và phép kiểm khi claim tăng |
| --- | --- |
| RC01 | Sáu direct target gồm static-DCA. Đo persistent preparation/cache mới nếu callback/reference ownership khác. |
| RC02 | Segmented 144-cycle và GC uncertainty. Kiểm reset/cancel và reference plateau theo composition mới. |
| RC03 | Hai projection trên 12 request đã kiểm finite. Bổ sung ownership khi API contract thay đổi. |
| RC04 | Public signal/target 144 cycle theo từng owner. Whole-study join của R04 giữ gate riêng. |
| RC05 | Scoped reactive/static/R1/process controls. Chọn owner khác như callback, metric process, sparse wake, block intent, batch khi composition mới làm đổi lifecycle. |
| RC06 | V1 cache, V2 handle và 10 wrappers có witnesses. Chỉ soak owner thực sự khác, ghép failure/output retained. |
| RC07 | A094 direct audit 78 account, 72 persistent iterations. Recheck rebuilt/restore composition nếu route và artifact cần claim mới. |
| RC08 | Numba/portfolio/signal finite và routed lifetime scoped. Đo persistent owner nếu ownership/cancel khác. |
| RC09 | Ba composition tài chính độc lập, 144 cycle mỗi route. Parent-control và public resume có điều kiện riêng. |
| RC10 | Sáu cut trên source và installed packets. Thêm cut của state/ABI mới theo diff. |
| RC11 | APF/report cache và StudySink dùng saved assets. Mở rộng active attribution/capital-risk cache với zero finance replay. |
| RC12 | Aggregate scoped và kế thừa A094. Join cả owner và measurements của candidate trước khi công bố workload rộng. |

<a id="next-release-ri"></a>
## 4. RI · Regime Intelligence

Bản public đọc Quick, Research, APF và forward development trong các phạm vi đã công bố. Census 216 = 112 V1 + 40 V1.1 + 64 V1.2. Sáu mục lịch sử cần disposition hẹp là `RI:TAG-08`, `RI:ALC-05`, `RI:INT-02`, `RI:INT-09`, `RI:V11-01` và `RI:V11-16`. V11-01 hiện có chín ca readback trên mỗi wheel A151 và technical B8, owner review còn mở. V11-31 active migration có exit riêng. Gate E B8 lưu **60 installed case ID phân biệt** cho bảy mục kỹ thuật `PASS_SCOPED`. Cả 64 V1.2 giữ `SCOPED_EVIDENCE_FULL_GATE_OPEN` theo từng dòng, kèm 13 đối chứng giao nhau đã chạy. Cả **29 signoff** còn `OPEN`. [Coverage RI](../docs/upgrades/ri/ri_coverage_matrix.json) · [Sổ signoff](../docs/upgrades/ri/CONVERGENCE_SIGNOFF_GATES.md) · [Step 58 B8](../docs/upgrades/ri/convergence-gate-e-5903c73-step58.json)

| Track | Hiện có và exit kế tiếp |
| --- | --- |
| RI-01 | Source map/catalog đã ghim. Khóa invocation, tuple, quyền, Q121 dependency và scope review trên candidate. |
| RI-02 | Owner clocks/cost/validity đã có. Chốt event, available, received, rights và predecessor contract theo producer. INT-02 theo nguồn Original. INT-09 mixed-timeframe có A115 hourly→minute tổng hợp, cần producer/public route và typed pre-dispatch refusal theo order/portfolio/arb/options khi các profile đó vào claim. |
| RI-03 | Causal tape và provider chunk/age đã có. Recheck stale/correction, sealed watermark, carry/unknown và TAG-08 theo profile. |
| RI-04 | Canonical account paths, A139 signed-penny logic và flow/FX tổng hợp. Xác minh committed native cash, exact scopes/currency và membership thực nếu claim. |
| RI-05 | Mechanism/episode và fixed risk A113. V11-16 actual account/position, audit checkpoints, cash/campaign family nếu claim Original. |
| RI-06 | Geometry/common bank và typed capture. Shared trial IDs, feasible cells, mature labels và no future observations. Freeze full-feature refits. |
| RI-07 | Forward development đã có đôi C0/C1. Ghim full origins, budget, purge, maturity và cost khi mở actual pair. |
| RI-08 | Opt-in Mode4 và guards. Kiểm Mode 1/4/5, reactive, reset/continuous và resume theo scheduler thực dùng, giữ default và RNG. |
| RI-09 | APF descriptive/stress/sizing scoped. Coherent market/capital/cash joins và account membership đúng scope khi claim joint. |
| RI-10 | Slot mô hình và consumer tests A053/A115/A168. Actual matched ALC-05 qua Q121/OMA cần cùng capital, horizon, vintages, quyền và risk. Production giữ `PLAN_ONLY`. |
| RI-11 | Quick/APF API/CLI, dossier và renderer đã đọc lại. Thêm transport nào thì chạy numeric parity và source-backed usability theo slice tương ứng. |
| RI-12 | B8/final source audit scoped. Independent review và 29 disposition trên tuple cuối. Rebind hoặc chạy affected installed, CI, migration và rollback. |

Quick đi qua 01–04 và 11. Research thêm 05/06. Forward development thêm 07/08. APF descriptive có thể tiến từ 04/09. RI-10 cần Q121/OMA signed producer và matched account khi claim actual joint. RI-F giữ **0 lượt xem, 0 outcome**. Confirmation cần đủ mười binding, attestations data owner và reviewer xác thực trước truy cập, operator ledger, một lần first look đã khóa sau khi đủ horizon hoặc terminal failure, rồi ký exact result riêng. Refresh và extension nằm ngoài protocol. [Guide RI §11–13](QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md) · [Protocol RI-F](../docs/upgrades/ri/ri-confirmation-protocol.json)

### 4.1 Danh mục signoff cần disposition

Cột B8 ghi kết quả kỹ thuật `PASS_SCOPED` trên source tương ứng. Khi claim đó áp dụng cho bản mới, nối evidence theo dependency hoặc chạy lại đúng job/selector. Owner lưu phạm vi được xác nhận, caveat, quyền và bằng chứng. Ca kỹ thuật mới có thể dùng fixture độc lập tương đương về mặt hợp đồng và clock. Riêng claim tái lập Original, production grant hay cash đã ký cần đầu vào đúng thẩm quyền hoặc thu hẹp claim với quyết định hợp lệ. [Yêu cầu signoff](../docs/upgrades/ri/CONVERGENCE_SIGNOFF_GATES.md) · [Owner join](../docs/upgrades/convergence-owner-evidence-join.json) · [B8 technical successor](../docs/upgrades/ri/convergence-gate-e-5903c73-step58.json)

| Signoff | Owner | Exit theo claim | B8 |
| --- | --- | --- | --- |
| RI:SIGNOFF-01 | RI-01/12, Q121 | 31 operation, 40 alias, 52 AST, V11-01 exact readback. Khóa tuple, ownership và V11-31 nếu active migration. | Có |
| RI:SIGNOFF-02 | RI-01/02, Q121, custodian | Giữ disposition của mười RFC findings. INT-02 đang 0/4 admitted, cần accepted Original hoặc signed source/path disposition cho A01/A04/A06 và Regime Lab L05. A179 là đối chứng modeled. | — |
| RI:SIGNOFF-03 | RI-02/03, data | Source/provider vintage và stages, observed/carried/unknown, prefix invariant, TAG-08 giữ guard khi thiếu profile. | — |
| RI:SIGNOFF-04 | RI-04, Q121 valuation | Giữ năm public-result views, support và event/entry/episode boundaries. A139 và canonical TWR/NAV/flows, signed producer balances/FX, integer quantum và conservation đúng account. | — |
| RI:SIGNOFF-05 | RI-05, strategy/account | V11-16 same-source risk trace và family actuals, đúng account/campaign/position/cutoff và version. | — |
| RI:SIGNOFF-06 | RI-06, WFO/Mode5 | Capture typed và common bank/geometry, interaction/basin/probes, metric reuse, trial identity/uint64 và accepted maturity rules. Hai reset fold là fixture development đã có. | — |
| RI:SIGNOFF-07 | RI-07/08, QMS/WFO | Paired actual budget, cutoffs, activation/maturity/cost. C0/C1 development 5 origins/19 labels là control. | — |
| RI:SIGNOFF-08 | RI-08/12, WFO/Q121 | Public Mode1/4/5, reactive, giữ all attempts/defaults, continuations đúng estimand và từ chối unsupported. | — |
| RI:SIGNOFF-09 | RI-09/10, portfolio/Q121 | V11-16 và ALC-05 matched, signed cash/native risk/membership và slot/partial/late controls. | — |
| RI:SIGNOFF-10 | RI-11, presentation | Headless plot và numeric dossier parity, API/CLI với frame, notebook, portal hay dossier directory nếu bề mặt đó nằm trong claim. | — |
| RI:SIGNOFF-11 | RI-12, Q121/WFO | Final native/reference, ABI, clean lifecycle, regression/rollback và matched performance theo profile áp dụng hoặc disposition được guide và owner chấp nhận. | Có |
| RI:SIGNOFF-12 | RI-12, release | Mandatory rows, archive guards, candidate identity và release scope đã duyệt. | Có |
| RI:SIGNOFF-13 | RI-04/05, account | Identity exposure-time, causal start, net/gross PnL, economic times và netting/mixture của campaign/portfolio. | — |
| RI:SIGNOFF-14 | RI-05/11, strategy | Pilot từng family, recovery, competing risks và failed campaigns với hypothesis hay abstention có căn cứ. | — |
| RI:SIGNOFF-15 | RI-06/07, WFO | Eligible bank được định danh, units, mature history, roles, adaptive-gap và transfer inference. | — |
| RI:SIGNOFF-16 | RI-07/08, WFO | Common clock/purge/maturity, toàn bộ origins và failures, response/null/cost trên paired route đã chọn. | — |
| RI:SIGNOFF-17 | RI-09/10, portfolio | Same-capital entitlement, within/between covariance, distinct tail thresholds và contribution, causal risk và joins ALC-05. | — |
| RI:SIGNOFF-18 | RI-11, strategy, reviewer | Tất cả 40 ID V1.1 có disposition. Sáu pilot family có source → public route → metric/hypothesis/abstention và signed independent usability review. | — |
| RI:SIGNOFF-19 | RI-01/02/04/12, Q121 | Producer/audit/revision/currency/sign, membership/rights/cutoff và TWR per output. Producer thiếu capability hoặc sai authority thì refuse exact TWR/population. | Có |
| RI:SIGNOFF-20 | RI-02/03/09/12, dossier | Signed inventory, digest, grant/purpose, locator, cutoff/availability và parsed/raw budgets của archive. | — |
| RI:SIGNOFF-21 | RI-04, Q121 account | Actual flow/valuation. Positive opening NAV về 0, no-flow cho terminal simple −1, log null. Giữ liabilities khi deficit và đoạn recap riêng. Prior NAV bằng 0 có return undefined. | — |
| RI:SIGNOFF-22 | RI-06/07, WFO | Soft estimator identity, partition/full-feature/eligible multiblock refit đúng support, uncertainty và future-prefix test. | — |
| RI:SIGNOFF-23 | RI-11, data/access, operator/reviewer | Mười external binding RI-F, quyền dùng, lock của operator, first look riêng và exact review. | — |
| RI:SIGNOFF-24 | RI-05/11, Q121 | Origin census, recognized/settled/late/partial/reject. A133 opportunity và A197C feedback là controls. | — |
| RI:SIGNOFF-25 | RI-07, portfolio risk | Signed paired stress, model sensitivity riêng sampling CI, coverage và missingness. | — |
| RI:SIGNOFF-26 | RI-09/10, portfolio/Q121 | ALC-05 same-capital/horizon/vintage, opportunity, resource displacement, preserved reductions và cấm boarding sai clock. | — |
| RI:SIGNOFF-27 | RI-02/03/12, WFO | Provider chunk/batch/resume, age/boundary, cache concurrency và portability ở tuple thực dùng. | Có |
| RI:SIGNOFF-28 | RI-11/12, strategy | Quick/Research/APF/Forward artifact transport, signed pilot nếu claim, giữ hypothesis/choice/winner và cutoff qua đọc lạnh. | Có |
| RI:SIGNOFF-29 | RI-12, Q121/WFO, release | 64 V1.2 dispositions và interactions bị ảnh hưởng, source→artifact→reader, pilot áp dụng và release/rollback approval. | Có |

### 4.2 Các đầu vào dùng chung và đối chứng

| Gói | Corpus tối thiểu và oracle |
| --- | --- |
| INT-02 Original | A01 phí `2.000 × 4 bps = 0,8` và selection regression. A04 corrective command chung order/fill/cancel/report, event/available/client clock. A06 direct/prepared cùng tape, cadence, funding, sizing và quantity. L05 Regime Lab cần locator/grant đúng digest. L07 giữ riêng khi sử dụng. |
| V11-16 và ALC-05 | A113 có năm cut 5/8/20/21/25 và IM/MM 200/50 → 400/100 → 200/50, stale ở 21/25. Gói Original cần cùng physical account/venue/campaign/layer/order/position/observer, actor frontier đầy đủ tại cutoff 24, signed fill/IM/MM và freshness. Actual 250 USD/0,25 lot theo scope. ALC-05 hai arm cùng capital/tape/horizon/cost, khác đúng slot policy, giữ entitlement/receipt clocks, denial/miss/expiry/partial, reserve/release/displacement và protective reductions, cấm boarding từ vị thế đã có. |
| Cash, FX và membership | A139 native `1.600 → 1.601` minor units và RI incomplete cohort là hai fixture riêng. Gói actual ghép producer digest, account/revision/integer cash, currency quantum, FX vintage, producer và observer clocks, cutoff và signed census độc lập cả pending/reject/failure. So postings, attribution, NAV và TWR trên cùng source, thêm signed allocation khi claim shared sleeve/netting. Ca đổi account/FX/coverage bị từ chối. |
| Archive | Ghép A129/A133/A136/A137 với source digest, pointer immutable, purpose/grant, availability/cutoff, reject missing/extra/reordered census và readback cold/CLI. Dùng public service và giữ raw+parsed budgets. |
| 64 V1.2 | 01–09 canonical roles/results/reload, 10–13 terminal/deficit/failure, 14–23 calibration/crossfit/bank, 24–26 hypotheses/stop/feedback, 27–32 provider/vintage, 33–41 opportunity/lifecycle, 42–45 uncertainty/stress, 46–51 APF and watermark, 52–55 hypothesis vs choice, 56–59 concurrency/resume, 60–64 delivery/producer interactions. Mỗi row chịu ảnh hưởng ghi lại actual route, tape, oracle và claim/status trên candidate. |

Q121 vẫn phát canonical money, clocks, membership và operation status. RI đọc qua `QuantBTDiagnostics`, Quick native cash và dossier access. Thêm readback hiện hành bằng test cash/FX, joint context, forward/crossfit, regime cohort, dossier publication và confirmation tương ứng với field thay đổi. [APF service](../src/quantbt/diagnostics/apf/service.py) · [Native cash reader](../src/quantbt/diagnostics/quick_native_cash.py) · [RI signoff và inputs](../docs/upgrades/ri/CONVERGENCE_SIGNOFF_GATES.md)

<a id="next-release-oma"></a>
## 5. OMA · Institutional Exchange Simulation

**BAR1M là opt-in.** Dùng khi strategy ra quyết định trên interval lớn hơn và cần theo dõi khả năng khớp limit, lệnh có điều kiện hoặc protection trong từng phút. Profile phải chỉ rõ trade/mark/FX roles, coverage, path, depth và feedback. Dùng V4 cho luồng next-open phù hợp. V3 hiện trả `EVENT_V3_RETIRED` trước khi cấp session. Roster chạy thành công V3 thuộc artifact lịch sử. Giữ `VALUATION_ONLY`, `EXECUTION_AND_RISK` và `DIAGNOSTIC_SCENARIOS` theo hợp đồng hiện tại. Các mức giá khả dĩ của nến cần xuất kết quả theo kịch bản và chỉ rõ ambiguity. [V4 và BAR1M](../docs/ohlcv_execution.md) · [Guide OMA §10/§14](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md)

Scope đã qua gồm C1.1 cash-spot close A182C/A183, C1.2 consecutive A185, C1.3 path A189/A190, COR-12 A197C/E `10/6/0`, A198 amend/cancel actual-fill, A200 mark/FX riêng, A201/A203 active/repeated maintenance, A204/A206 funding các phút đủ cặp dữ liệu, A206 delay cùng phút và one-market gross pool, A207 một vị thế short one-way reduce bằng ask. Census OMA 188 = 161 runtime + 4 static + 23 authority ở mốc kiểm kê. C1.1 trên profile đã ghi, RES-03 và MAR-07 modeled scoped vẫn có evidence khi vài báo cáo cũ ghi mở. [Recap và successor OMA](../docs/upgrades/oma/oma-12-report.md) · [Register OMA](../docs/upgrades/oma/oma-12-current-review-inputs.json)

### 5.1 Mười hai track và producer liên quan

| Track | Bằng chứng và phần còn thiếu |
| --- | --- |
| OMA-01 | Source/ABI and SDK audit đã ghim. Rebind V4, fine route và quyền Original/comparator theo claim. |
| OMA-02 | Dated synthetic OKX/Binance và unit roles. Ghim bảng/account/product vintage, cadence và source authority riêng từng sàn, policy override có provenance. |
| OMA-03 | Reserve và RES-03 modeled đã kiểm. Nhiều currency, auto-borrow/withdrawal thực và hai funded spot legs cần Q121 owner notes, signed fact khi claim. |
| OMA-04 | MAR-07 modeled tier inclusive/deduction/after-fee. Physical hedge/truncation, concurrent reduce-only capacity và account policy theo profile. |
| OMA-05 | Fixed scenarios và modeled margin/refusal đã có. Coherent active multi-market, physical sides và chính xác PMR/MR full khi có authority. |
| OMA-06 | COR-12, hai feedback policies và pending funding receipt chặn close phụ thuộc theo A206 đã chạy. Profile rộng hơn, cross-minute arrival, trigger service/resize/retry cần oracle riêng. |
| OMA-07 | Matcher Q121, finite L1/depth, STP/FOK/rollback. Ghim route, time, missing quotes/depth, venue priority/queue nếu claim. |
| OMA-08 | Actual-fill bracket và modeled slot cap đã có. Native exclusivity/G3 và Original grid/G1. RI-10 tiếp nhận đúng modeled handoff, production có exit riêng. |
| OMA-09 | Contention, net proceeds và package partial scoped. #69/#70, firm quote/finality và same-capital Original theo G4/G5. |
| OMA-10 | Immediate/repeated, same-minute delay, funding, một thị trường gross và one-way short đã có. Cross-boundary delayed/pool/funding, physical hedge và G6 còn điều kiện. |
| OMA-11 | Installed SDK/default-off, C1.1–C1.3, fixed-fact/archive và bounded WFO. G7/G8/G10 cho phạm vi mở rộng, tránh đổi default. |
| OMA-12 | Independent review và E/F scoped. Trên successor rebind direct/rebuild/native, required tests, rollback/resource, authority và limitations công bố. |

### 5.2 Bốn increment BAR1M còn thiếu

| Ưu tiên và owner | Hợp đồng đề xuất | Oracle chốt |
| --- | --- | --- |
| 1 · OMA/Q121 chronology, checkpoint | Cross-minute delayed isolated. Pending intent sống qua sealed close, khai delivery economic/available/received/arrival, dùng mark và executable quote hợp lệ tại arrival. Hiện `order_maintenance` và native agenda scope trong một phút. [Contract hiện tại](../src/quantbt/core/order_maintenance.py) · [Native maintenance](../rust/crates/quantbt-engine/src/account/carry/orders/modeled_path_maintenance.rs) | Cặp vẫn breach hoặc đã khỏe lại, stale/missing quote, exact clock ties, intervening reduce/cancel/funding, duplicate/replay và future suffix. Depth 4/10 giữ residual 6, chỉ ghi fee/cash trên fill, one-shot/warm/detached qua cả hai phía của close. |
| 2 · Q121 risk, OMA/model/data | Coherent multi-market cross trên cùng native pool. Chung factor và coherent batch, thử thêm true staggered marks as-of. Trị mỗi market bằng source-clock của chính nó. [BAR1M active](../src/quantbt/planning/bar1m_active_maintenance.py) · [BAR1M gross pool hiện tại](../src/quantbt/planning/bar1m_cross_margin.py) | Spot 1 + short 1, factor 100→110→90→100 giữ NAV 100 và zero action. Basis/depeg gây breach thật, side/quote/depth đúng, proceeds fee/residual cân, pool và collateral giữ conservation. Đảo thứ tự donor đồng thời giữ cùng kết quả. Stale/missing có typed disposition. Ghép delay/funding sau khi hai increment đã có oracle riêng. |
| 3 · Q121 account/SDK, OMA venue | Physical hedge. Position identity theo account/instrument/side, truyền qua order, reserve, funding, risk, outcome và codec. Hiện key native currency V1 là (account, instrument). Mode mới khai explicit. Legacy one-way có migration/old packet guard. [Key hiện tại](../rust/crates/quantbt-engine/src/account/native_currency/types.rs) | Long/short tồn tại đồng thời cùng instrument, close-only đúng phía, long sell bid và short buy ask, side-specific IM/MM/debt/funding/fees, zero double netting, restore và active risk độc lập. OKX/Binance chỉ công bố đúng dated account mode đã kiểm. |
| 4 · Q121 carry, OMA profiles, RI/APF reader | Broader funding và multi-currency attribution. Định nghĩa funding entitlement, exact rate/price fixing, due/revision/restatement và reporting FX, mỗi currency giữ quantum và clock. Mở lịch kỳ/correction, multi-market/cross ngoài cặp `per_period` hiện có khi đủ nguồn. [BAR1M funding contract](../src/quantbt/contracts/bar1m.py) | Historical lots quanh partial close/flat handoff, late entitlement, one posting, reversal khi correction hợp lệ, FX vintage và currency rounding, funded episode/sleeve/membership cân với native cash/NAV/TWR. Compare prefix/warm/cold, score/compact/audit và RI readback, giữ distinct clocks. |

Giữ oracle COR-12 gồm actual entry 10, TP 4, SL 6, sealed 0, cả hai feedback policies và pending receipt. Với A069, cancel acceptance mâu thuẫn với committed fill trên đúng order/revision giữ fill, phí và cash đã commit. Engine dừng ghi mới tại effect `+4 ns`, giữ terminal error qua restore và trả `InvalidInput` kèm partial ledger tại mốc công bố `+20 ns` của fixture. Hai ca đã nhận BAR trước effect trả lỗi tại `+4 ns`. So fill/NAV/liquidation giữa các path hợp lệ và fixed-fact archive đọc lại cùng identity. [Hợp đồng A069/A071](../docs/upgrades/CONVERGENCE_ACCEPTANCE.md) · [Timeline và tests OMA](../docs/upgrades/oma/oma-12-report.md) · [BAR1M register 48 case §17.6](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md)

### 5.3 Ba mươi hai yêu cầu COR và SDK

Rà lại từng dòng theo guide §17.7–17.8 và overlay A182C–A207. B6 freeze giữ 31 runtime witness và một static SDK-01 trong 32 ID này. Các guard đã có cần được lặp theo dependency khi thêm capability. [COR/SDK machine disposition](../docs/upgrades/oma/convergence-b6-final-scope-review.json) · [Báo cáo OMA](../docs/upgrades/oma/oma-12-report.md)

| ID | Delta và điều kiện cần giữ | ID | Delta và điều kiện cần giữ |
| --- | --- | --- | --- |
| OMA:COR-01 | Dated effective/debt/cleanup theo G2 khi claim account thật. | OMA:SDK-01 | Rebind source, rule, artifact, status và capability. |
| OMA:COR-02 | Premium/NAV/headroom, option eligibility và takeover theo G2/G6. | OMA:SDK-02 | Signature/export/import và migration V3/V4, ABI/SDK compatibility. |
| OMA:COR-03 | Scope isolation và old packet có loans/orders nếu migration mới. | OMA:SDK-03 | Typed size/units/currency/fee/slippage qua public route. |
| OMA:COR-04 | Policy snapshot OKX/Binance, account rollout/vintage G2. | OMA:SDK-04 | Named feedback mode, default, independent clocks. |
| OMA:COR-05 | STP, custody/membership thực theo G2. | OMA:SDK-05 | Mode1/4/5 default-off, zero fine preparation, G8 nếu claim workload rộng. |
| OMA:COR-06 | FOK/rollback giữ atomic reserve/depth/posting theo fixture A115. | OMA:SDK-06 | RI/APF archive readback giữ zero replay. Signed facts G10. |
| OMA:COR-07 | Partial/residual và special settlement G6. | OMA:SDK-07 | C1.1–C1.3 installed và G7 cho tuple mở rộng. |
| OMA:COR-08 | Fee reserve/charge/revise đúng một lần, G6 bills/insurance. | OMA:SDK-08 | Fine WFO shortlist/candidate provenance và G7/G8. |
| OMA:COR-09 | Arrival 3/100, IOC3/FOK0/late GTC. Suffix và wider route. | OMA:SDK-09 | Typed refusal backend/missing mark/old ELF trước native state. |
| OMA:COR-10 | Shared budget 5 dùng đúng một lần, G2 observed proof. | OMA:SDK-10 | Retained canonical result/null metrics và cash-unit integrity. |
| OMA:COR-11 | Post-only/L1 maker/taker fees, G2 nếu claim observed. | OMA:SDK-11 | Business/config/ABI error classes và pre-I/O guard. |
| OMA:COR-12 | A197C/E và pending client restoration, terminal feedback clock. | OMA:SDK-12 | Cold cache/plan/archive, fine G7 và signed G10. |
| OMA:COR-13 | Independent mark/FX, due events, broader pooled funding. | OMA:SDK-13 | Bounded time/RSS/preparation, representative G8, R05 riêng. |
| OMA:COR-14 | Committed 30/110 drawdown đúng postings và capital path. | OMA:SDK-14 | Migration, predecessor compatibility/refusal và rollback. |
| OMA:COR-15 | Package/grid contention, G5 matched Original/resources. | OMA:SDK-15 | Public V4/OLHC example và predecessor APF archive identity. |
| OMA:COR-16 | Fixed facts giữ nguyên identity. Fine per-candidate lineage và adverse winner audit G7/G8. | OMA:SDK-16 | Three-track readback, cutoff, exact successor review và G10. |

### 5.4 Hai mươi ba ID authority theo mười nhóm

23 ID nằm ở bảy nhóm có ID. G7/G8/G10 quy định exit liên ngành. G9 đã có comparator NautilusTrader 1.230.0, hai fill MARKET IOC tuyến tính hai phía ở giá 100 USDT, phí 0,018 USDT mỗi fill, NAV cuối 999,964 USDT, 10 dòng native cash audit và first divergence one-sided giữ trong receipt. Đối chiếu Nautilus áp cho semantics chung của fixture. Native literal và dated account profile xác nhận phần kinh tế của QuantBT theo phạm vi. Demo/paper/live công bố theo observation scope tương ứng. [Sổ 23 ID](../docs/upgrades/oma/oma-12-report.md) · [Groups và inputs](../docs/upgrades/convergence-owner-evidence-join.json) · [TS Demo handoff](../docs/upgrades/oma/OKX_DEMO_TS_CAPTURE_HANDOFF_VI.md)

| Nhóm và owner | ID | Hồ sơ và exit nếu nhận claim |
| --- | --- | --- |
| G1 · alpha/data, OMA | OMA:SRC-03 | Strategy/config/source/calendar/data quyền đọc và opening account D0/DG-E0/DG-R0. Đối chiếu first divergent intent/admission/fee/fill và equity trên public route. |
| G2 · venue/data, OMA policy, Q121 | OMA:INT-05, OMA:INT-09, OMA:MAR-03, OMA:PMR-02, OMA:PMR-04, OMA:PMR-05, OMA:POL-02, OMA:POL-03, OMA:POL-05, OMA:POL-08, OMA:RES-06, OMA:TRG-02, OMA:TRG-03 | Dated account/product tier và policy, native count, sizing/borrow/withdrawal, lifecycle/trigger cadence, fee và cash literals. OKX trước, Binance scope riêng. PM ±2 MR1–9, option/spot eligibility, risk/auto-borrow chỉ sau khi tuple đủ dữ liệu. |
| G3 · Q121/OMA, venue producer | OMA:ALG-05, OMA:INT-03 | Native exclusivity theo actual group identity, simultaneous trigger, resize/deny, cancel-pending và late fill. Giữ budget và restore. |
| G4 · Q121/OMA, venue | OMA:PAK-06, OMA:PAK-08 | Firm quote có validity/legs, 6:3 trên mục tiêu 10:5, adverse denial/fee/residual và signed finality theo route. |
| G5 · RI/APF, Q121, alpha/data | OMA:ECOA-07 | Actual same-capital Original shared-vs-mixture, cùng tape/horizon/cost/cutoff và replay grant. Giữ census cả denied/displaced/expired, slot và native ledger đọc lại. |
| G6 · Q121, OMA, venue/data | OMA:LIQ-06, OMA:LIQ-07 | Special settlement/takeover trên channel đúng. Dùng due, arrival, fill, fee/cash, repayment/conversion, partial/stall/revision/residual và duplicate bills qua checkpoint. |
| G7 · endpoint/Q121, OMA, RI/data | — | Fine producer đúng lịch/phút và units, đủ CLK/DAT/EX1/R1M/END/MET theo profile, gồm coherent/cross-boundary, checkpoint và default-off. |
| G8 · WFO/endpoint, RI/OMA | — | A188B 180 bars V2 scoped. Workload đại diện có quyền data/replay, mode/schedule/seed/metrics/retention/CPU ghim. Đo cold/prepared cùng workload, RSS, fine/coarse lineage và mọi attempts. |
| G9 · comparator/license custodian, OMA/Q121, reviewer | OMA:SRC-07, OMA:VAL-02 | `PASS_SCOPED` cho fixture two-sided IOC. Authority/review còn mở theo claim rộng hơn. Ghim version/license/tape, đối chiếu physical fills/positions, money và clocks, giữ first divergence và độc lập review. |
| G10 · Q121, RI, OMA, reviewer | — | Exact source/core/native, signed producer cash/FX/provenance, membership/cutoff và independent review. Scope synthetic dùng literal, live claim dùng authorized facts. |

Policy manifest cho simulation giữ source URL, capture time, effective start/end, venue/product/account mode, slab/units, rounding, precedence của override và hash. Dataset so sánh thực dùng bản read-only ẩn danh đúng môi trường, gồm opening và post-reconnect snapshot, lifecycle order/fill/bill, fees/funding/cash/FX và receive clock. Khi thiếu dữ liệu, giữ claim mô phỏng và typed capability theo scope. Có thể đóng correctness bằng literal hoặc comparator tương đương. DG experiments và capital/sizing giữ đúng registry, quyền và research gate hiện tại. [OMA guide §12–13, §19](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md)

<a id="next-release-ci"></a>
## 6. CI, artifact và khả năng dùng sau release

| Debt hạ tầng | Hiện trạng đã kiểm | Exit |
| --- | --- | --- |
| Native Release workflow | `4018dc5` ghim `PYO3_PYTHON` và Python `purelib` lúc chạy Rust tests nhúng. F3 xanh từ dispatch với workflow fix và checkout đúng tag. | Đưa fix và contract test vào PR qua dev. Trên ref ứng viên kiểm interpreter/import origin, build pins, fresh ELF hash và Rust/Python gates. [Workflow](../.github/workflows/native-release.yml) · [Contract test](../tests/test_ci_native_identity.py) |
| Native Nightly | Lượt green gần nhất ở thời điểm rà soát chạy trên `d0e6bf8`. `pytest tests/native_event` hiện chưa chọn roster current. Trong thư mục nightly có 144 node V3 lịch sử ở 9 file. | Dùng bộ chọn current và lưu JUnit theo ID. Rà phase45B và E0/E3/E4/E5/E6 với mô hình execution/backend chúng thực sự dùng. Selector cần class rõ current hoặc historical. Benchmark lịch sử chạy trên đúng artifact, claim so sánh tiền và công việc dùng baseline tương ứng. Run date, workflow SHA và source SHA/tree phải khớp candidate. [Nightly workflow](../.github/workflows/native-nightly.yml) · [Lượt trước hội tụ](https://github.com/BobbyAxerol/quantbt/actions/runs/47260279723) |
| TestPyPI RC lane | Regression đang gọi pytest trực tiếp. Sau danh sách ignore hiện có, cây test vẫn chứa 560 node V3 lịch sử và 268 node core archive. Lượt green đã xem thuộc `v1.0.7rc2`. | Chọn current V3/core-archive, kiểm giữ phần scope RC cần có và gắn roster manifests. Dry-run package, tag/version/channel và prove resolution đúng cặp RC trước khi có quyết định upload. TestPyPI là kênh có thể chọn theo checklist. [TestPyPI workflow](../.github/workflows/publish-testpypi.yml) · [Lượt lịch sử](https://github.com/BobbyAxerol/quantbt/actions/runs/30823197150) · [Checklist](../docs/testpypi_release_checklist.md) |
| PR/push Core và Native | Core current chạy 209 shard/job trên ba CPython ở lượt F3. Roster gồm 704 lịch sử V3 và 268 core archive, hai tập exact node rời nhau. | Giữ current regressions, V3 retirement guards và archived tests ghim source riêng. Nếu đổi test roster, ghi đúng node/version/hash, JUnit đã chạy, skip và exclude reasons. Dùng Core/Native CI GitHub-hosted theo scope và Native Release khi cắt bản. [Core CI](../.github/workflows/ci.yml) · [Native CI](../.github/workflows/native.yml) · [V3 roster](../tests/v3_history_roster.json) · [Core archive roster](../tests/core_archive_roster.json) |
| Consumer QMS theo cặp version | Workflow và verifier chọn `--require-qms` bằng bảng các cặp đã phát hành, hiện có `1.2.1/0.4.4`. 6/6 consumer F3 cần giữ bao phủ khi đổi pair. | Khai điều kiện QMS của candidate từ một nguồn có kiểm thử để version mới vẫn chạy W3 và active meta, bốn sampler, route/method ownership. TestPyPI/PyPI import ELF và dependency resolution cùng exact pair. Giữ các report của cặp cũ. [Consumer workflow](../.github/workflows/public-native-consumer.yml) · [Verifier](../tools/verify_public_native_consumer.py) |
| SDK, docs và release matrix | Signature ổn định theo public routes. Matrix của `FamilyExecutionSpec` còn ghi `opt_in_local_source_candidate` và giới hạn cũ về installed certificate dù đã có nghiệm thu hẹp. | Cập nhật chỉ các tuple đủ evidence qua capability hiện có. Regenerate version/registries/API inventory khi có diff, link guide và examples đã chạy, declared platforms, ABI refusal và archive/rollback. Kiểm exact dependency pin/digests trước upload và sau public. [SDK support matrix](../src/quantbt/endpoint.py) · [Native compatibility](../docs/adr/0009-native-wheel-compatibility.md) · [Production checklist](../docs/testpypi_release_checklist.md#production-sequence) |

QMS/Mode 4/5, Phase 54B.2/B.3 và Phase 78 nằm trong roster kế thừa nếu execution, WFO hoặc artifact thay đổi. Giữ opt-in, sampler inputs, ask/tell ordering, retention và fee/funding basis. Kết quả owner-bounded research và cross-fold scope giữ disposition riêng. [QMS release handoff](../docs/meta_selection/RELEASE_HANDOFF.md) · [Mode5 bounded closeout](../docs/mode5/M5_11_OWNER_BOUNDED_CLOSEOUT.md) · [ADR WFO](../docs/adr/ADR-RP-005-wfo-optimizer-schedules.md)

<a id="next-release-execution"></a>
## 7. Thứ tự thực hiện, trách nhiệm và ngân sách

### 7.1 Biên giới ghi source

| Owner | Phần sở hữu và hợp đồng giao |
| --- | --- |
| Q121 execution/account | `ExecutionPlan` đến native session, matcher, reserve/borrowing, maintenance, fees, funding và ledger là pipeline dùng chung. Native phát committed facts, lifecycle, time và codec. Ghim units, watermark và financial outcome trước khi OMA/RI thêm consumer. |
| OMA SDK/policy | Chuẩn hóa input mode, policy/capability, lịch quote/mark/FX, lower bars và fixture profile. Mô hình vào cùng agenda và posting owner. Thay đổi order/risk/codec phối hợp trong một lane ghi với Q121. |
| RI/APF | Đọc native outcome, roles và cutoff, giữ membership/archive provenance, validation và result/report. Descriptive APF từ read-only path sẵn có, joint replay gọi chính producer khi có yêu cầu. |
| WFO/QMS | Dùng shared prepared state, frozen schedule và typed work/cost, bộ tính loss/risk của account rõ ràng. Giữ RNG/seed/tie-break và output contract của các mode đã đăng ký. |
| Maintainer/reviewer, data/venue | Maintainer ký issue scope và owner routing, reviewer đối chiếu oracle/negative và successor. Data/venue cấp quyền/facts theo claim, giữ private input ngoài Git. Release maintainer giữ source/artifact/channel receipts và rollback. |

Đi qua SDK công khai, `PreparedMarket`, `ExecutionPlan`, shared decisions/result/audit và một financial writer. Mỗi điểm giao ghi clock, unit, authority, version và status. Khi hai lane chạm cùng symbol/schema, producer đổi và test trước, consumer review và ghép sau. Private strategy callback giữ trong boundary đã có. [ExecutionPlan](../docs/architecture/execution-plan.md) · [ADR strategy](../docs/adr/ADR-RP-002-strategy-engine-boundary.md) · [ADR WFO](../docs/adr/ADR-RP-005-wfo-optimizer-schedules.md)

### 7.2 Gói thực hiện

| Gói | Goal và phụ thuộc | Exit / owner cần review |
| --- | --- | --- |
| NEXT-00 · khóa scope | So exact dev/remote, source/tag/tree, guide hashes và dependency graph. Chốt #69 profile, #70 route/sizing, #71 Original hoặc migration, #72 Diagnostics hay allocator, paired version đề xuất và profile matrix. | Ghi issue → route → source/symbol → owner → clocks/capability → fixture/oracle → gate trong unified plan. Mỗi claim có class, state, test set, budget, và quyết định phụ thuộc có owner. Maintainer và owner ba hướng review. |
| NEXT-01 · sửa route CI | Sau freeze. Áp fix embedded Python, phân loại Nightly/TestPyPI và rebind QMS consumer. Đi độc lập với source finance. | Thử selector inventory và contract workflow. Roster exact, QMS lane chạy đúng cặp và RC giữ provenance. Ordinary PR và CI readback khi duyệt scope CI. Owner release. [CI debt](#next-release-ci) |
| NEXT-02 · financed/atomic package | Sau NEXT-00 và typed ledger baseline. Xác minh package/limits owner hiện hành trước khi ghép #69 và #70 theo credit và transaction policy. | Exact public run trên hai role, two-leg financed và three-leg atomic scoped theo quyết định. Money per asset, rollback/restore, adverse/quota, lifecycle states, regression sequential/carry. Q121 package/account và OMA review. [Exit issue](#next-release-issues) |
| NEXT-03 · order/risk/clock | Sau freeze. Ghép #71 và OMA cross-minute rồi coherent cross. Chỉ nhập physical hedge/multi-currency vào candidate khi exit riêng đạt. Đồng bộ với NEXT-02 trước lần build chung nếu cùng schema. | Oracles open-vs-wick, common shock/basis breach, reserve/margin/liquidation/fee và risk action qua close. Sealed prefix/warm/cold, profile/capability, backward packet và documented limits. Q121 risk/chronology, OMA policy, RI readback. [OMA increments](#next-release-oma) |
| NEXT-04 · APF và RI | Chạy source/fixture/reader và descriptive #72 song song với NEXT-01/02. Dùng next producer sau khi tiền/clock ổn định. | #72 quyết định đúng issue. Next SDK/APF/RI Quick và slice bị ảnh hưởng, signed facts khi claim, scope review theo 29 dòng và cả bảy cổng CI khi áp dụng. Source, membership, availability và holdout guards có adverse cases. RI-01/12, Q121 producer, portfolio/data. [RI signoff](#next-release-ri) |
| NEXT-05 · WFO và tài nguyên | Chọn mode/owner có thay đổi, G8/R05 chỉ chạy benchmark đại diện trong scope và budget đã ghim. Giữ vốn, đúng work, archive và outputs. | Affected workload source/installed, timeline/counters/summary đúng, direct/rebuilt và cold parity, constructor/failure/reset/release và memory slope. R04/05/06/07 theo từng claim, giữ trạng thái thật của từng counter. Q121-15/16, WFO/QMS, RI/OMA. [Work/resource](#next-release-q121) |
| NEXT-06 · hội tụ và release | Sau các exit bắt buộc của phạm vi đã nhận. Ghim signed dispositions, source SHA/tree, build lock, wheel/sdist và ELF. | Independent matrix, issue links, migration/docs, core/native/platform CI cùng candidate, public consumer và rollback theo stage. Tạo tag và publish theo quyết định release riêng, native trước core. Nghiệm thu installed từ index sau publish. Release owner, reviewer và owner ba hướng. |

Tận dụng ba reviewer theo Q121, RI, OMA cho source review, witness/fixture và readback song song. Root giữ integration, xử lý thay đổi giao nhau và dùng một worker build/test native tại máy này. Khi đã có artifact chung, chạy các job CI độc lập theo platform và scope. Checkpoint theo phase hoặc nhóm contract có chung owner, mỗi checkpoint chốt residuals để xin quyết định tiếp theo. [Rules workspace](../AGENTS.md) · [Quy trình build/test và cleanup](../docs/BUILD_TEST_CLEANUP.md)

### 7.3 Budget và cleanup theo phase

Các mức sau là dự trù để admission kiểm free bytes, inode, RAM/worker và cleanup inventory trước mỗi attempt. Hạn mức actual ghi vào unified plan theo artifact fit và workload của gate, kể cả CI. Duy trì tối thiểu 5 GiB byte thực tế và 10.000 inode trống sau allowance trên local volume dùng chung, theo baseline handoff.

| Lane | Dự trù một attempt local | Inventory và exit cleanup |
| --- | --- | --- |
| NEXT-00 và source review NEXT-01 | 90 giây/worker, 512 MiB bộ nhớ, tối đa 32 MiB đĩa tăng thêm. | Log source refs/digests/selector và receipt, dọn riêng scratch của lần review. |
| NEXT-02/03/04 · test chọn lọc | 300 giây/role, một worker, 1 GiB RSS, tối đa 640 MiB tăng thêm với artifact đã có. | Inventory venv consumer, JUnit, fixture outputs, wheel/ELF. Giữ env hiện dùng. Giữ exact install hashes và failure logs. Đăng ký build mới nếu artifact chưa có. |
| NEXT-05 · workload finite | Bắt đầu từ route/counter test như trên. Dự trù benchmark/soak riêng sau khi đo footprint của một cặp eligibility. | Giữ WorkCapture, attempt IDs, final/partial archives, resource samples và before/after. Dọn generated scratch của attempt. |
| NEXT-01/06 · build và CI | Preflight local dùng artifact đã giữ. Candidate builds chạy GitHub-hosted theo matrix được duyệt. Đặt timeout, RAM/đĩa, output và retention per job theo lần gần nhất. | Giữ dependency lock, exact wheel/sdist/native, manifests, JUnit và upload/checksum. Abort rõ status khi budget không đủ. |

Mỗi receipt cleanup ghi checked free bytes/inodes trước và sau, path eligible đã kiểm ignored, inactive và tái tạo được, actual delta, protected hashes/source và consumer nào cần cài lại. Giữ nguồn, Git, dữ liệu riêng, evidence, log, artifact thật và dependency cache cần cho offline. Bằng chứng attempt lỗi giữ nguyên kể cả khi scratch đã được thu hồi. [Runbook cleanup](../docs/BUILD_TEST_CLEANUP.md)

<a id="next-release-debt-reporting"></a>
## 8. Quy tắc đóng debt và báo cáo nghiệm thu

1. Mỗi requirement/debt ghi ID có namespace, trạng thái trước/sau, guide/clause, route/profile, owner, producer/consumer, clocks/units, source/tree và artifact, input/grant, oracle/negative, run status, giới hạn, exit, cleanup và quyết định tiếp theo. Một ID có nhiều branch ghi disposition từng branch rồi mới xác định trạng thái chung.
2. Ghi riêng ba trục **contract conformance**, **observed integration**, **empirical calibration**. Synthetic, pinned historical, actual read-only và signed production facts có provenance riêng. `PASS_SCOPED` cần ca đã chạy trên artifact được ghi. Tái dùng evidence khi kiểm được dependency/semantic scope. Giữ first-divergence, FAIL, SKIP, NOT_RUN, UNKNOWN và reason.
3. Mỗi debt chưa đóng có owner, dữ liệu hoặc decision cụ thể, điều kiện hết debt, checkpoint/issue và tác động release. Đưa scope thu hẹp và việc thiếu vào capability matrix, release note hoặc migration guide. Với yêu cầu kỹ thuật, ưu tiên chứng minh bằng oracle nhỏ, có thể dùng hình thức evidence tương đương đáp ứng hợp đồng. Claim Original, observed venue và signed cash giữ authority phù hợp.
4. Trước đề nghị CI, gửi danh sách scope/issue, exact SHA/tree/core/native, logs và gates cần chạy lại, allowed gaps và affected reviewers. Sau CI, report theo ba hướng và từng phase đã làm gồm kết quả, source evidence, remaining debt và action cần duyệt. Certification/publish chỉ gắn exact merge/tag/artifact và claim đã nghiệm thu. Khi phiên bản public, mở phần còn lại trong lane tiếp nối với cùng ID và provenance.
5. Commit thay đổi coherent sau xác minh, kiểm status và stage riêng phần đã làm. Làm việc qua nhánh tích hợp theo tuyến `dev`. Promotion vào protected `main` qua PR. Giữ evidence và trạng thái riêng của các checkout đang chạy.

NEXT-00 đã được duyệt và chốt phạm vi bên dưới. Bảng §2 giữ các phương án đã rà. Quyết định thực hiện và điều kiện đóng issue nằm ở §9. [Unified plan](implement.md#next-00-scope-freeze)

<a id="next-00-frozen-scope"></a>
## 9. NEXT-00 · Phạm vi đã chốt ngày 04-12-2026 UTC

### 9.1 Source, artifact và điểm giao

Chốt **`1.3.0` làm mục tiêu lập kế hoạch** cho các capability opt-in dưới đây. Phiên bản native successor và ABI chốt sau khi biết thay đổi capability/codec thực tế ở NEXT-02/03. Cặp baseline là `1.2.1/0.4.4`, protocol 1, command ABI `full-command-v1`, result ABI `native-event-result-v1`. Guide nguồn giữ ba hash ở §1. [Registry native](../contracts/native_event_product_registry.json)

| Ref đọc lại | Kết quả và quyết định tích hợp |
| --- | --- |
| Public `main` và `v1.2.1` | Cùng target `4794f92f9f052ef90bd081f0375400c1f752bf73`, tree `4fcc68aa86838de0e9801976cdc498c4c33816b7`. Annotated tag object `c231e4bef3756238915f5998aed83f3bb6bd956a`. #68 đã đóng qua PR #74. #69–#72 còn mở, không bình luận tại lượt đọc. [Release](https://github.com/BobbyAxerol/quantbt/releases/tag/v1.2.1) · [PR #74](https://github.com/BobbyAxerol/quantbt/pull/74) |
| Public `dev` | `a28900af8befa26289064c0be8ee95cbfd47b34c` có cùng tree với tag, merge-base `46b870ef8ac65e19ec2145403788625ebe210e9c`, lịch sử phân nhánh. Local `dev` và `origin/dev` còn ở `a4431380ba149809d16e29bfc78ece0707d5a137`. NEXT-01 dùng tip dev đã fetch và xác minh tree để chuyển các commit liên quan, review diff trên dev rồi mới mở PR. [Dev public](https://github.com/BobbyAxerol/quantbt/commit/a28900af8befa26289064c0be8ee95cbfd47b34c) |
| Checkout audit | `453bfcef6934b1145d36662fb298bd9ff0e37100`, tree `4541ac076d5f2a78864434bf8c55e0092610b412`. Q121 handoff `95d4679`, RI `3000958`, OMA `26aaa56`, convergence `b9909e2` đối chiếu theo worktree. Điểm giao tài liệu là `upgrade/implement.md`. Điểm giao runtime là account/matcher, package/risk/clock/codec và consumer facts. Q121 sở hữu ghi sổ, OMA sở hữu profile và fixture timeline, RI sở hữu readback. Root ghép plan và scope. [Q121](../docs/upgrades/q121-16/Q121_CONVERGENCE_HANDOFF.md) · [RI](../docs/upgrades/ri/RI_CONVERGENCE_HANDOFF.md) · [OMA](../docs/upgrades/oma/oma-12-report.md) · [Giao thức](QUANTBT_PARALLEL_OMA_HANDOFF_V1_2_VI.md#5-giao-thức-phối-hợp-ba-nhánh) |

| Artifact public đã ghim | SHA-256 metadata PyPI |
| --- | --- |
| core 1.2.1 wheel | `b848bea5d593fce7d96b222aec2c8c89dead0d9da07b90610eedcfb4fc904486` |
| core 1.2.1 sdist | `b92720937cb9c1e6001f4602d92def434e9a1e2a61d87947ebc6acc1a8393779` |
| native 0.4.4 manylinux x86-64 CP311 | `e0529c4d0f215b7adf5c7ae734796d13442c7715766cfa5ae346093b1b7d489c` |
| native 0.4.4 manylinux x86-64 CP312 | `e4f474e76a7a14fd9c45cb5dc1747c71463fa017de621c2f61cb9ecb21705bfc` |
| native 0.4.4 manylinux x86-64 CP313 | `1f0f19ed50fd53a05c2e4223786a01379e5fbd35359a219ab90784a8741f395d` |

Năm file còn được công bố trên index. Baseline installed kế thừa F3 với đúng ELF của mỗi role. Candidate phải ghim hash wheel, sdist, installed ELF và capability sau build. [Core PyPI](https://pypi.org/project/quantbt-engine/1.2.1/) · [Native PyPI](https://pypi.org/project/quantbt-native/0.4.4/) · [F3](implement.md#exit-gate-f3--quantbt-v121-public-và-đạt-consumer-proof)

<a id="next-00-issue-exits"></a>
### 9.2 Các quyết định theo từng clause

Mỗi ca mới dùng feed, account và clocks tổng hợp đã đăng ký. Các selector hiện có ở bảng là evidence baseline và ca regression phải chọn theo diff. Oracle mới ghi `NOT_RUN` đến khi thực thi trên candidate.

| Clause → route → owner | Clock/capability và hiện trạng | Oracle bắt buộc và điều kiện kết luận |
| --- | --- | --- |
| #69 · `QuantBTEndpoint.arbitrage` với `FamilyExecutionSpec`, Rust native-currency · Q121 package/carry và OMA policy | Một tài khoản mô phỏng, package sequential, explicit borrow với hạn mức trên từng currency. Chọn pair hai spot và một triangle ba chân trong đó hai tài sản phải vay. Dùng `CarryBundle`, staged borrow/risk và reserve trade hiện có. Gate ordinary quota từ chối package, phần reuse chỉ áp cho lifecycle của reserve. [SDK](../src/quantbt/endpoint.py) · [Borrow quota](../rust/crates/quantbt-engine/src/account/carry/orders/borrow_quota.rs) · [Package finance](../rust/crates/quantbt-engine/src/account/carry/orders/packages/financial.rs) | Tại t2 từ Q1000, draw Q200 và B10, buy A20 @10 và IOC sell B6/10 @20, fee Q 1%. Cash Q1116,8. Tính simple interest theo hai khoảng 5 ns với 1% và 2% mỗi 10 ns, debt t12 là Q203 và B10,15. Xả A20 và mua B6,15 ở cùng giá, phí tương ứng Q2 và Q1,23. Trước repay cash Q1190,57, sau repay còn Q987,57 và debt bằng 0. Kiểm over-cap mỗi currency trước posting, cạnh tranh cùng clock, partial, cancel effective, restore trước repay và triangle hai nguồn nợ. Legacy `ContractType.LINEAR` có migration rõ và guard trước khi spot proxy tạo kết quả. [Đối chứng financed](../tests/packages_q12111/test_public_financial_packages.py) · [Reserve](../tests/carry_q12105/test_venue_order_quota.py) |
| #70 · `arbitrage("triangular", FamilyExecutionSpec, …)` · Q121 SDK/package, OMA | Migration có tên từ legacy `TriangularArbSpec` sang family explicit. Giữ sequential net-output và thêm atomic mô phỏng ba chân fixed-lot, prefunded, một owner, dùng chính native stage/commit. `atomic_contract` hiện chặn khác quote currency bằng `ATOMIC_CROSS_SETTLEMENT_FX_UNSUPPORTED`. Cần capability versioned theo từng currency cho đúng route, giữ policy RFQ/spread single-settlement. [Atomic contract](../rust/crates/quantbt-engine/src/account/carry/orders/packages/atomic_helpers.rs) · [Atomic commit](../rust/crates/quantbt-engine/src/account/carry/orders/packages/atomic.rs) | Opening A100/B300/C600. Ba trade A10→B20, B20→C60, C60→A12, phí lần lượt B1/C2/A1. Commit cùng economic boundary, cuối A101/B299/C598. Thiếu một quantum prefund ở chân sau, thiếu depth hoặc lỗi precommit ở leg 2/3 hoàn state và depth, giữ fill độc lập. Lỗi transport hậu commit giữ facts và terminal/error custody qua đọc lại. Kiểm fee denominations, rounding, residual và early refusal trên native cũ. Giữ oracle sequential `100 → 198 → 588,06 → 97,0299`. [Triangle](../tests/families_q12112/test_triangle_venues.py) · [Public atomic](../tests/packages_q12111/test_public_atomic.py) |
| #71A · `arbitrage` native receipt/perp hedge qua `FamilyExecutionSpec` · Q121 carry/risk, OMA | Chọn đường migration explicit sang raw price, receipt units và rehedge trên exposure thật sau effective/available. Legacy `freeze_on_entry` tiếp tục là fixed units. Reward cash và rebase unit accrual có identity/entitlement riêng, funding thuộc vị thế đã có ở due clock. [Issue](https://github.com/BobbyAxerol/quantbt/issues/71) · [W04](../docs/upgrades/q121-16/convergence-w04-w03-p3-final-applicability.json) | Fixture opening 10 receipt units và −10 hedge, rebase +1. Trước khi có fill bổ sung, residual delta +1 dù đã có intent. Fill hedge −1 thực nhận đưa delta về 0, fee ghi một lần. Với chỉ 0,5 khớp thì delta còn +0,5. Giữ order, recognition, effect và receipt clocks, partial/reject, restore trước retry và no duplicate reward/carry. Đối chiếu raw+posting với adjusted-price control trên cùng facts. Claim tái lập Original giữ quyền và source riêng. |
| #71B · `QuantBTEndpoint.portfolio` conditional Rust V4, OHLC/OLHC · Q121 risk, OMA | Migration công khai từ legacy independent-wick stress sang modeled coherent chronology. Public V4 conditional portfolio dùng closeout V1 full trong profile này. Quote/depth partial thuộc ca BAR1M bên dưới. [SDK](../src/quantbt/endpoint.py) · [Closeout](../src/quantbt/core/liquidation_closeout.py) · [Baseline](../tests/q12116/test_event_chronology_owner.py) | +10/−10 @100, equity 1.000, cùng đường 100→160→40→100 giữ equity và zero liquidation. Cùng inventory, chuyển riêng B Open sang 199, A100 để tạo breach thật, E10 và MM14,95 ở rate 0,005. Closeout toàn phần phí 2,99 ở rate 0,001 và cash 7,01 theo price proxy của profile. Thêm ca MARKET reduce tại Open khỏe rồi Low đến sau, và đối chứng breach thật tại Open. Ghi riêng hai paths, migration và behavior của legacy stress. |
| #72 · `QuantBTDiagnostics.apf` · RI/APF, portfolio research | Chốt **Diagnostics read-only** cho bản này gồm correlation, MI và các thống kê rủi ro MPT trên joint covariance. Baselines equal-weight và inverse-volatility được giữ. Issue chỉ có tiêu đề nên khả năng đóng theo scope này sẽ đưa maintainer xác nhận khi gửi PR. [Issue](https://github.com/BobbyAxerol/quantbt/issues/72) · [APF service](../src/quantbt/diagnostics/apf/service.py) · [Models](../src/quantbt/diagnostics/apf/models.py) | Chạy exact route archived/SDK, corr có dấu, MI nats trên sample xác định, PSD và signed variance contributions. Với Σ = diag(0,01, 0,04), w=(0,5, 0,5), variance 0,0125, đóng góp 0,0025 và 0,01. Constant variance bằng 0 có undefined correlation, incomplete census bị chặn, future suffix giữ fixed cutoff và canonical output. Đọc lạnh giữ provenance và zero financial replay. [Dependence](../tests/apf_q12114/test_dependence.py) · [Covariance](../tests/apf_q12114/test_research.py) |

Ca triangle tài trợ #69 ghim opening C4040, FX A/B/C = 1/0,5/0,25, draw A100/B20 có edges riêng. Sell B trước khi có proceeds từ A, IOC 12/20 @2 C, fee 1% output, thu C23,76 và giữ B8. Sell A100 @2 B nhận B198 sau phí. Dùng C đã có mua A103 @4 C, fee A1,03. Sau kỳ lãi 1% và trả A101/B20,2, ledger còn A0,97/B185,8/C3651,76, NAV 1006,81. Cả hai khoản vay có tác dụng thật trong fixture và dùng chung owner. [Native family](../src/quantbt/backends/financial_family_adapter.py)

Ca #71A vào `receipt_debt_hedge`, rebase economic=available và client receipt riêng. Chọn đúng một convention unit accrual, share ratio hoặc cash distribution cho từng input. Test debt-adjusted exposure, redemption/claim bị khóa, fee trên actual fill và future-prefix. [Receipt baseline](../tests/families_q12112/test_receipt_options.py) · [Partial hedge](../tests/packages_q12111/test_public_hedge.py)

Nếu maintainer xác nhận #72 cần optimizer, giữ issue mở và trình scope versioned minimum variance long-only qua cùng APF. Oracle độc lập cho cùng Σ là w=(0,8, 0,2), variance 0,008. Cap 0,65 cho w=(0,65, 0,35), variance 0,009125. Hai cap 0,49 báo infeasible. Đây là oracle dự phòng cho phạm vi riêng.

### 9.3 Profile nhận vào bản kế tiếp và bàn giao consumer

| Profile, route và owner | Clock/capability → phép thử successor |
| --- | --- |
| Package pair/triangle và receipt/perp mô phỏng tại §9.2 · Q121/OMA | Q121 package/carry/ledger là writer duy nhất. Fixed-lot atomic và financed sequential có capability riêng. Kiểm admission, effective reserve, actual fills, borrow/carry, release/restore theo từng currency. Chạy public direct wheel và sdist-built chung native candidate. |
| BAR1M cross-minute delayed isolated · `event_driven` strategy Rust native-currency và `Bar1MCloseStreamV1` · OMA/Q121 | Hai phút UTC, một account, một linear instrument, start-flat, 300 settlement cash, FX 2, IM 0,20/MM 0,01, fee 2 mỗi fill. Entry 10@100, mark 65 và detection +22s phút đầu. Seal B rồi dùng quote bid 4@66 hợp lệ sau B+26s, arrival B+28s. Vẫn breach thì reduce 4, realized −136, cash 160, long 6, reserve 0. Zero depth/stale hoặc đã phục hồi ở mark 80 giữ cash 298, long 10. Giữ detection intent qua checkpoint, tách economic/available/received/arrival và đọc ledger as-of khi hành động. Kiểm funding debit 2 một lần nếu ghép cặp A206, cash 158 khi vẫn giảm 4. Ca arrival đúng boundary phải có typed disposition trước match. Hai feedback modes, warm/cold trước arrival và sau khi commit còn chờ receipt, suffix không làm lộ quyết định sớm. [Maintenance](../rust/crates/quantbt-engine/src/account/carry/orders/modeled_path_maintenance.rs) · [Stream adapter](../src/quantbt/backends/bar1m_stream_adapter.py) · [Delay tests](../tests/q12116/test_oma_bar1m_delayed_maintenance.py) · [A206](../docs/upgrades/oma/convergence-a206-bar1m-composed-risk.json) |
| BAR1M coherent cross nhiều market · cùng public native-currency route, gross pool · Q121 risk và OMA | Phạm vi mô phỏng hai market cùng settlement currency, one-way theo instrument, có active position và mark nguồn riêng. Đồng bộ batch theo cùng frontier. Ca staggered đọc mark đã available, trường hợp thiếu/stale dừng action đúng kiểu. Dùng common shock và basis breach khác đúng một relative path, quote thực thi đúng side, pool conservation, shared depth, partial/fees/residual. Giữ đồng nhất khi đảo thứ tự donor cùng clock và restore qua seal. Pooled delay và pooled funding cần gate riêng sau các ca cơ sở. [Cross binding](../src/quantbt/planning/bar1m_cross_margin.py) · [Active binding](../src/quantbt/planning/bar1m_active_maintenance.py) · [Cross tests](../tests/q12116/test_oma_bar1m_cross_margin.py) |
| RI/APF readback theo facts dùng được · RI-02/03/04/09/11/12, Q121 producer | Khóa account, signed postings/currency quantum theo claim, source/revision, membership/census, cutoff và clock. RI đọc bằng `QuantBTDiagnostics`, Quick native cash, dossier/CLI. Bắt wrong-account, FX stale, receipt đến muộn, missing/extra và exact producer capability. Chạy #72 độc lập trên sealed synthetic cohort. Ghép cash/membership sau producer ổn định theo #04/#19, archive/parity #10/#20/#28 và review tuple/CI ở các signoff áp dụng. Signoff chính thức giữ 29 `OPEN`. [Quick reader](../src/quantbt/diagnostics/quick_native_cash.py) · [RI signoff](../docs/upgrades/ri/CONVERGENCE_SIGNOFF_GATES.md) · [W04 roster](../docs/upgrades/q121-16/convergence-w04-w03-p3-final-applicability.json) |

Các profile còn debt được giữ có owner và điều kiện đóng ở §3–5. Q121/OMA tiếp tục physical hedge, funding attribution nhiều currency, mixed profiles và output-dependent atomic bằng scope riêng. Venue/data sở hữu đặc tính account thực, finality và observed integration. RI giữ Original và signed production facts theo quyền, RI-10 production `PLAN_ONLY`, RI-F zero looks. WFO owner giữ R05 `INCONCLUSIVE_BENCHMARK` và G8 theo đúng workload. Scope hiện tại dùng V4 và BAR1M opt-in, V3 history ở artifact/roster riêng.

Oracle active cross của §9.3 dùng trading account cash 200 và collateral-only member cash 10. Hai linear A/B cùng settlement, +10/−10 @100, fee 2 mỗi fill, FX2, gross IM 0,05/MM 0,01. Sau entry, trading cash 196, donor 10. Common marks 100→110→90→100 giữ NAV 206 và zero action. Basis cohort hợp lệ A90/B110 cho NAV 6, MM 20. Bid của riêng A cho reduce 4@95, realized −20 và fee 2, trading cash 174, donor 10, position +6/−10, NAV 24, MM 16,4 và headroom 7,6 theo settlement currency. Depth 0 giữ deficit 14. Nếu B vẫn 100 ở lawful as-of frontier, NAV 106 và MM 19. Snapshot đủ bộ mới có basis action. Kiểm mark lỗi/thiếu trước action, donor custody và control portfolio quản lý độc lập. [Fixed-fact path controls](../tests/risk_q12107/test_scenarios_and_paths.py)

### 9.4 Thứ tự ghép và ngân sách đã đăng ký

1. **NEXT-01** qua dev. Áp `4018dc5` sau khi xác minh tree. Chốt selector current/archive trong Nightly/TestPyPI và QMS của cặp ứng viên, đồng thời chuẩn bị regression workflow. Kiểm exact V3 704, core archive 268, Nightly 144 và TestPyPI 560 V3 theo phần collection. Preflight 90 giây, 512 MiB, 32 MiB, một worker. CI/PR ghi run SHA/tree theo quyền của phase sau.
2. **NEXT-02** xử lý #69 rồi #70. Chốt native staged reserve, posting và per-currency atomic trước capability/SDK. **NEXT-03** chạy #71A/71B, cross-minute isolated rồi coherent cross. Hai phase ghi chung owner account, ledger và codec theo thứ tự producer trước. Thử preflight bằng focused source tests, sau đó cùng một native candidate cho hai core role. Chọn trước các test package financial, public atomic/triangle, receipt hedge, chronology, BAR1M delay/cross, packet restore và negative old ELF trên diff thực tế.
3. **NEXT-04** chuẩn bị read-only APF, archive và fixture trong khi ghép producer. Rebind theo exact source/installed cho money, scope và clocks đã đổi. **NEXT-05/06** dùng roster workload/candidate đã duyệt, nối WFO, resource, CI và release receipts theo từng claim.

Ngân sách local mỗi role NEXT-02/03/04 là một worker, tối đa 300 giây, 1 GiB RSS và 640 MiB tăng thêm khi artifact đã có. Giữ sàn 5 GiB và 10.000 inode sau allowance, kiểm trước mỗi lần chạy. Allocation cho build/CI và benchmark lớn chốt theo phase tương ứng. Giữ exact candidate, JUnit và failures, dọn scratch của attempt theo runbook. Tại NEXT-00, proof là readback, source và oracle tính độc lập. Các test trên runtime vẫn chờ phase tương ứng. [Cleanup](../docs/BUILD_TEST_CLEANUP.md)

<a id="next-01-05-goal-approval"></a>
## 10. Gói duyệt một lần · NEXT-01 đến NEXT-05

**Đã duyệt toàn gói.** Goal `quantbt-next-01-05-qualification` đang thực hiện theo §10 đã ghim tại `e21e5a7`. Hoàn tất cả năm phase của ứng viên `1.3.0` theo scope freeze NEXT-00 `f56e310c2885b4630cc9cedfe6bc8e0ccff3ec48`. Exit cuối là báo cáo trên đúng SHA/tree/core/native đủ điều kiện trình NEXT-06. Phê duyệt một lần bao phủ triển khai, xử lý gap, nghiệm thu, cleanup, commit từng phase và CI xác minh trong phạm vi bên dưới. [Scope freeze](#next-00-frozen-scope) · [Unified plan](implement.md#next-01-05-bundle)

| Phase và owner | Phạm vi tự xử lý | Exit bắt buộc |
| --- | --- | --- |
| **NEXT-01** · Release/CI | Fetch dev, kiểm lại ancestry/tree, xử lý xung đột phần plan và chuyển fix embedded Python `4018dc5` qua nhánh ứng viên. Sửa phân luồng current/archive ở Native Nightly và TestPyPI. Rebind QMS consumer theo đúng pair, kiểm test-only đường RC. | Workflow/selector tests đạt với roster V3 current, 704 historical và 268 core archive đúng lineage. Đối chiếu 144 node V3 trong Nightly và 560 node V3 trên tập RC đã ignore. CI kiểm native import origin, ELF/ABI, PYO3, QMS W3 và các sampler áp dụng. Ghi checkout thực, job, artifact và SHA/tree. [Hạ tầng](#next-release-ci) |
| **NEXT-02** · Q121 package/carry, OMA policy | #69 pair hai spot và triangle ba chân có hai nguồn vay. Explicit borrow/carry, quota theo currency và cạnh tranh, reserve, fill/fee, residual, repay. #70 migration sang `FamilyExecutionSpec`, atomic local ba chân fixed lots có vốn sẵn, per-currency settlement qua chính native stage/commit. | Hai core role installed dùng cùng native, đối chiếu giá trị kỳ vọng NEXT-00, over-cap, pre/postcommit, rollback depth, receipt và warm/cold. Kiểm lại sequential net-output và RFQ/spread theo scope. Old ELF từ chối capability mới trước khi cấp state. [Issue exits](#next-00-issue-exits) |
| **NEXT-03** · Q121 chronology/risk, OMA | #71A explicit receipt rehedge, #71B public V4 coherent portfolio. BAR1M delayed isolated qua sealed close rồi coherent cross hai market cùng settlement, one-way theo instrument. Giải quyết schema/ledger/codec dùng chung sau khi khóa owner với NEXT-02. | Actual fills/fees/cash, common shock và basis breach, Open trước wick, stale/missing mark, partial depth, triggered arrival và cả hai feedback modes. Causal prefix, warm/cold detached, typed predecessor, COR-12/A069 và opt-in regressions theo touched profiles. [Profile và oracle](#next-00-frozen-scope) |
| **NEXT-04** · RI/APF, Q121 producer | #72 Diagnostics read-only. APF/cash/FX/membership/archive readback theo các consumer thật sự bị ảnh hưởng. Bind lại từng signoff áp dụng với bằng chứng candidate. | Correlation/MI/MPT risk, cutoff và source guards, canonical returns, signed counts khi claim, zero hidden replay, archive/CLI parity. Đính các kết quả CI kỹ thuật cho RI #01/11/12/19/27/28/29 khi áp dụng. Owner signoff ghi đúng quyết định thực nhận. [Sổ RI](#next-release-ri) |
| **NEXT-05** · Q121 WFO/QMS, RI/OMA | Chạy public WFO/resource có phạm vi hữu hạn cho mode, owner và retention bị ảnh hưởng. Dùng archive có sẵn và WorkCapture, có thể sửa drift hoặc lỗi runtime trong scope NEXT-00. | Cùng semantics, tiền, RNG, proposals, clocks, retained outputs và accounting counters. Kiểm direct/rebuilt, archive/render/readback, reset/cancel/release và failure/partial custody theo route. Giữ R04 unknown khi thiếu dữ liệu và R05 `INCONCLUSIVE_BENCHMARK` nếu chưa có same-work. Chốt R06/R07 theo đúng scope đã đo. [Work/resource](#next-release-q121) |

### 10.1 Quyền tự chạy sau khi duyệt

- Dùng worktree cô lập theo `dev`. Root giữ quyền ghép source/ledger/codec. Tái dùng ba reviewer Q121, OMA và RI cho source, oracle và consumer readback độc lập. CI và chuẩn bị nhận dữ liệu read-only có thể đi song song. Khi file, symbol hoặc hợp đồng trùng nhau, ghép producer trước rồi rerun consumer chịu ảnh hưởng. [Quy tắc ownership](#next-release-execution)
- Sửa, kiểm lại, cleanup và commit local dưới tài khoản tác giả đã dùng. Ghim source/artifact, ghi lỗi ban đầu và sửa gốc. Tự chọn oracle tổng hợp tương đương hợp đồng nếu fixture cũ thiếu. Một approval bao phủ cả việc chuyển phase khi exit trước đã đạt, rerun hồi quy trên SHA mới và recovery trong ngân sách. Ghi kết quả và nợ theo phase vào unified plan.
- Cho phép **CI xác minh ứng viên** trên GitHub-hosted sau preflight. Push fast-forward chỉ lên `origin/integration/quantbt-next-01-05` của `BobbyAxerol/quantbt` và có thể mở/cập nhật một draft PR vào `dev` để kích hoạt CI. Dùng refs issue cho các clause. Ghim SHA/tree trước push/dispatch, thu run ID và checkout thật của job, chờ terminal và tự sửa/rerun gate bị ảnh hưởng. Core/Native theo matrix hiện hành. Nightly và RC chỉ dùng kiểm thử, dry-run build và artifact nội bộ. Chứng minh publish jobs của lượt RC bị loại trước khi chạy.
- Dùng budget §7.3 và §9.4. Một worker build/test local, 5 GiB và 10.000 inode dự phòng sau allowance. Test chọn lọc tối đa 300 giây, 1 GiB RSS, 640 MiB đĩa mới mỗi role với artifact có sẵn. Dùng runner GitHub-hosted cho build vượt khả năng local. Ghim timeout/CPU/RAM/đĩa và retention theo job trước khi chạy. NEXT-05 ghi workload, attempts, output/counter set và envelope trước test đại diện. Giữ giới hạn đối với WFO/benchmark dài theo gate riêng. [Cleanup](../docs/BUILD_TEST_CLEANUP.md)

### 10.2 Ranh giới và bàn giao

NEXT-06 giữ quyết định hội tụ cuối, chứng nhận release, đổi package version để phát hành, merge, tag và publish. Thay đổi ABI ngoài scope đã chốt, triển khai paper/live, truy cập dữ liệu mới, RI-F first look, optimizer #72 hoặc full BAR1M/physical hedge/wider funding cần quyết định riêng. Các claim cần authority thật giữ owner, điều kiện và trạng thái cụ thể. Chủ động hoàn thành lane độc lập khi một claim authority còn chờ. [Debt và báo cáo](#next-release-debt-reporting)

Goal hoàn tất khi NEXT-01–05 đạt exit bắt buộc trên artifact tương ứng và có bản đối chiếu delta trên SHA/tree ứng viên chung. Nộp source/core/native hashes, test roster và kết quả thực, CI run/job, cleanup, issue disposition, 29 signoff theo claim và điểm còn nợ có owner. Scope bắt buộc chưa đạt được ghi blocker và phép thử còn thiếu. Trình gói riêng cho NEXT-06 với candidate và phạm vi chứng nhận.

### 10.3 Nội dung đã duyệt để bật Goal

> Tôi duyệt một lần toàn bộ NEXT-01 đến NEXT-05 theo §10 của guide và unified `upgrade/implement.md`. Goal `quantbt-next-01-05-qualification`. Tự triển khai, xử lý gap trong NEXT-00, nghiệm thu từng phase, gắn bằng chứng CI, cleanup và commit. Được push fast-forward nhánh ứng viên, mở draft PR vào dev và chạy lại CI xác minh đúng scope. Tái dùng ba reviewer khi có việc độc lập. Hoàn tất cả năm phase rồi trình exact SHA/tree, artifact, nợ còn lại và gói duyệt NEXT-06 riêng.

<a id="next-06-review-packet"></a>
## 11. NEXT-06 · Gói trình duyệt chứng nhận và phát hành

§10 đã đạt trên `c79f77639fdf23c8d2dc9e0219f25e64b9724ad2`, tree `644660a09ec48e6de928f4acc19c581ead33832d`. Draft PR #75 vào `dev` có đủ 27 check xanh. Biên nhận CI/artifact cùng tuple và disposition #69–#72 nằm trong unified plan. [Exit NEXT-01–05](implement.md#next-01-05-qualification-exit) · [PR #75](https://github.com/BobbyAxerol/quantbt/pull/75)

| Thứ tự | Phạm vi đề xuất và exit |
| --- | --- |
| 1 · Chốt claim và issue | Release owner và reviewer độc lập đọc exact receipts và chốt #69 spot borrow/repay, #70 sequential và fixed-lot atomic prefunded, #71 receipt rehedge và coherent V4/BAR1M theo profile đã chạy. Xác nhận #72 với MPT risk read-only. Nếu issue yêu cầu portfolio optimizer, giữ issue mở và ghi rõ phần Diagnostics có thể dùng. Đối chiếu các signoff cần áp dụng cho từng claim với sổ RI, OMA và Q121. [Issue exits](#next-00-issue-exits) · [Sổ RI](../docs/upgrades/ri/CONVERGENCE_SIGNOFF_GATES.md) |
| 2 · Chuẩn bị cặp phát hành | Đề xuất core `1.3.0` và native `0.4.5`. Xác minh cặp version còn trống và khớp capability/ABI. Đồng bộ version, registry, lock, generated contracts và release notes theo cặp đã duyệt. Ghim SHA/tree mới cho artifact phát hành. Chạy các cổng chịu ảnh hưởng bởi metadata trên cặp mới, kể cả installed wheel/sdist, Native Release Certification, public-consumer contract, platform và rollback về cặp `1.2.1/0.4.4`. [Runbook đóng gói](../docs/release_packaging.md#release-preparation-checklist) |
| 3 · Merge và xuất bản theo gate | Sau review và các check bắt buộc, hội tụ qua PR được bảo vệ vào `dev` rồi `main`. Xác minh exact tip và staged certificate trước tag final. Theo runbook PyPI, publish native, kiểm wheel theo interpreter trên index, rồi publish core qua GitHub Release và cổng môi trường được bảo vệ. TestPyPI public là lựa chọn riêng có RC metadata và tag ở `dev`. [Trình tự phát hành](../docs/testpypi_release_checklist.md#production-sequence) |
| 4 · Nghiệm thu từ index và bàn giao | Cài mới public pair, kiểm PyPI resolver, import, ELF, capability, QMS và các route đã cam kết. Lưu các report public consumer, release manifest, hash artifact và rollback receipt. Đóng issue theo disposition đã chốt và dẫn PR/biên nhận tương ứng. Cleanup theo runbook. [Public consumer và rollback](../docs/testpypi_release_checklist.md) |

Giữ phạm vi theo bảng §9.2–9.3. Full BAR1M, pooled delay/funding rộng hơn, physical hedge, venue/paper/live và R05 whole-study/same-work giữ trong sổ nợ theo từng claim. RI-10 production giữ `PLAN_ONLY` và RI-F giữ zero looks. Release notes nêu các profile V4 và BAR1M opt-in đã kiểm, cùng typed refusal và hướng dẫn rollback tương ứng.

> Tôi duyệt riêng NEXT-06 theo §11 cho PR #75 từ ứng viên `c79f776`. Chốt disposition #69–#72, chuẩn bị và chứng nhận cặp phát hành đề xuất `1.3.0/0.4.5`, chạy lại các cổng trên pin phát hành và giữ scope §9.2–9.3. Sau khi đủ gate, thực hiện merge được bảo vệ, tag, publish native trước core, nghiệm thu từ PyPI và ghi receipt cùng rollback vào unified plan. Dùng TestPyPI ở chế độ validate-only cho gói này.
