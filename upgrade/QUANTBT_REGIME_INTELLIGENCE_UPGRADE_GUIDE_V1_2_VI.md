# QuantBT — Regime Intelligence & Research Diagnostics Upgrade
## RI Suite V1.2 — Companion implementation guide cho nền QuantBT 1.2.1 / Upgrade Guide V1.4

**Document ID:** `QBT-RDI-UPGRADE-V1` (stable document identity; revision V1.2)  
**Ngày gốc:** 25/11/2026 (Asia/Ho_Chi_Minh)  
**Cập nhật V1.1:** 27/11/2026 — tích hợp audit workflow, economics/decision intelligence và scientific usability đã được người dùng đồng ý.  
**Cập nhật V1.2:** 27/11/2026 (Asia/Ho_Chi_Minh) — tích hợp audit bổ sung đã được người dùng duyệt: owner/access/path contracts, estimator semantics, arb economics bridge, uncertainty, APF và runtime/acceptance.  
**Trạng thái:** `PROPOSED_IMPLEMENTATION_GUIDE / SOURCE_BINDING_REQUIRED / NOT_EXECUTED`.  
**Đối tượng:** agent đang thực hiện QuantBT 1.2.1, independent reviewer và Quant Manager.  
**Tên gọi:** **Regime Intelligence (RI)** là tên capability trong tài liệu; `regime_dominance_index` (RDI) chỉ là một metric, không là tên score hoặc verdict. `APF` vẫn là Alpha–Portfolio Fit của V1.4. Tên module/API dưới đây là thiết kế đích, phải map vào package thật.  
**Version:** V1.2 của guide này không tự đổi package thành v1.3/v1.4/v2.0 như RFC. Maintainer quyết định release version và merge sequence.  
**Phạm vi:** nối vào 16 phase Q121 hiện hành, không thay V1.4, không reset các phase đang làm, không tạo simulator/optimizer/portfolio ledger thứ hai. Các hạng mục nghiên cứu mới có 12 work tracks RI-01…RI-12, có dependencies và exit gates; có thể thực hiện theo PR/phase phù hợp với tiến độ Q121 sau source mapping. Không bắt buộc làm toàn bộ optional ML models trong release đầu.

> **Mục tiêu:** sau một lần chạy alpha/backtest/study, researcher biết *alpha kiếm tiền từ cơ chế nào, trong điều kiện nào, do market opportunity hay selection/exposure, khi nào edge suy giảm, tham số có vùng bền hay không, adaptive policy có lợi ích forward thực sự hay không, và alpha đóng góp gì cho portfolio*. Không gọi mọi khác biệt theo regime là predictive edge. Không thêm một bộ PnL/risk/scoring khác bên cạnh QuantBT.

<a id="v12-delta"></a>
### Delta V1.2 — hợp đồng tích hợp và suy luận đã được duyệt

V1.2 hoàn thiện thiết kế trên nền V1.1; giữ 12 RI tracks, 16 Q121 phases, các selectors/samplers/objective đã duyệt và diagnostics-first. Những nội dung cùng phạm vi được V1.2 cụ thể hóa tại mục tương ứng; đoạn ngắn cũ được sửa trực tiếp ở các điểm dễ gây hiểu sai. Approval trong hội thoại là cho nội dung guide; source binding và nghiệm thu actual package vẫn do implementer/owner thực hiện theo workflow hiện hành.

| Nội dung duyệt | Đặc tả chính | RI tracks | Kết quả cần có |
|---|---|---|---|
| Owner binding và per-output qualification | §2.1.1–2.1.3, §9.1.2 | 01/02/04/11 | Actual owners, required witnesses, retention và scoped blockers |
| Transitive evidence rights và cache | §2.1.2, §7.8 | 02/06/07/08/11 | Full-development evidence không thành earlier-fold input bằng đổi nhãn |
| Bốn path/decision scopes | §2.4 | 02/06/08 | Reset, continuous, completed decision và deployed policy có identity riêng |
| Terminal outcome và validity theo field | §4.1.1 | 02/04/07/09 | Monetary failure còn nguyên khi log return unavailable |
| Soft attribution và predictive response | §7.3.2 | 03/04/07 | Estimator semantics explicit, economic calibration kiểm riêng |
| Oracle refinement, crossfit và representation | §6.8, §7.3.3 | 03/06/07 | Không dùng độ chia nhỏ taxonomy để nhận nhầm adaptive value |
| Repeated looks / confirmation lineage | §7.8 | 07/08/11 | Analysis family, stopping plan và history không reset theo run_id |
| Opportunity lifecycle và arb bridge | §5.4.2–5.4.4 | 02/04/05/10 | Comparable denominator; decision→arrival→fills→recognition/settlement |
| Model sensitivity và missingness | §7.9 | 02/05/07/09 | Sampling CI, scenario sensitivity và observed-cohort scope tách riêng |
| APF size/resource và research–execution | §8.6–8.7 | 09/10/11 | Contribution có size/profile; as-known và restated không lẫn |
| Provider state và runtime/performance | §3.6–3.7, §10.4 | 03/06/08/12 | One-shot/chunk/resume và scheduler semantics đúng scope |
| Vertical delivery và acceptance | §11.1, §12.4.1–12.7 | 01/11/12 | Quick→Research→Forward/APF; reuse Q121 critical-pair traces |

P0 ở bản này là semantic/authority gate phải khóa trước khi dùng affected output cho selection hoặc economic verdict. P1 là gate của capability tương ứng; output độc lập đã qualify có thể tiếp tục. Thiếu optional profile không chặn mọi Quick report. Các public-source facts được ghi là observed documentation, không thay checkout/source SHA của agent đang làm 1.2.1.

### Delta V1.1 — nội dung kế thừa

Bản này là **revision tích hợp**, không phải guide thứ hai hoặc phase thứ 13. Giữ nguyên 12 RI tracks và 16 Q121 phases; giữ toàn bộ các mục tiêu, giới hạn, oracle và test register V1. V1.1 bổ sung các hợp đồng có hiệu lực tại các chương tương ứng:

| Audit decision | Chương / track nhận việc | Kết quả bắt buộc |
|---|---|---|
| Exposure-adjusted edge + causal activity vs realized exposure-time | §5.1.1–5.1.2, RI-04/05 | Tách market/exposure reference khỏi relative outcome; không suy ra causal edge từ attribution |
| Net concentration vs gross profitable/loss campaigns; composition shift | §4.4.1–4.4.2, RI-04/05/06 | Denominators và occupancy rõ; reweighting không giả simulation |
| Recovery, opportunity funnel, inventory, mechanism-level interventions | §5.3.1, §5.4.1, RI-05/10 | Evidence cụ thể cho từng họ alpha; có next experiment hoặc abstain |
| Adaptive opportunity gap, parameter transfer và intervention probes | §6.7, RI-06/07 | Hindsight utility diagnostic trên bank chung; không đánh đồng với time edge |
| Common activation vs full policy horizon; origin grouping; response target | §7.2.1, §7.3.1, §7.7, RI-07/08 | Paired chronological evidence, chi phí migration, train/confirmation không leakage |
| Within/between covariance và hai tail scopes | §8.1.1, RI-09/10 | Conditional APF bổ sung, không thay scoring/risk authority |
| Quick/Research/Full RI, decision record, failure explorer | §9.1.1, §9.2.1, §9.3.1, RI-11 | Có thể gọi từ notebook, archive hoặc service; không tự trade/tune |
| Scientific usability, controls và real-alpha pilots | §12.2–12.4, RI-12 | Chứng minh insight có thể chuyển thành experiment; không ép kết quả dương |

Hợp đồng V1.1 cụ thể hơn được ưu tiên khi có cách hiểu khác với mô tả ngắn của V1. Không mở rộng engine/market scope đã duyệt. Các tên hàm, schema và ngưỡng ví dụ vẫn phải source-bind và đăng ký ở RI-01; chưa phải API đã phát hành. Việc người dùng duyệt bổ sung guide không phải approval merge/publish hoặc bật policy thật.

## Đường đọc nhanh

- [1. Quyết định và xử lý 10 phát hiện RFC](#s01)
- [2. Architecture, canonical result, cross-endpoint/timeframes](#s02)
- [3. Regime contracts và built-in taggers](#s03)
- [4. Toán học attribution, return, tail, path](#s04)
- [5. Alpha mechanism diagnostics và insight](#s05)
- [6. Parameter × Regime × Time × Context](#s06)
- [7. Forward transfer, decay, quyết định Mode 4/5](#s07)
- [8. APF theo regime, risk và portfolio allocator](#s08)
- [9. Public functions, output, visualization](#s09)
- [10. Rust, tốc độ, storage và acceptance-data packs](#s10)
- [11. 12 work tracks / phase mapping](#s11)
- [12. Test register và numerical oracles](#s12)
- [13. Governance, review, evidence, nguồn](#s13)

---

<a id="s01"></a>
# 1. Quyết định hướng nâng cấp và disposition của RFC

## 1.1 Bối cảnh được đọc và ranh giới chứng cứ

RFC `QUANTBT_REGIME_DIAGNOSTICS_UPGRADE_PROPOSAL.md` báo cáo kinh nghiệm trên 15 alpha TA, 19 strategy branches, các danh mục S/I/P ba tầng 2020–2026, 7/7 causal tests, và chi phí giả lập 4 bps fee + 2,5 bps slippage một chiều, funding 1 bp/8h, leverage 5 và MMR 0,50%. Đây là **reported evidence**, không phải kết quả vừa được audit độc lập. Chưa có raw runs, actual experiment scripts từ đường `file:///root/...`, bảng observed fills hoặc wheel/source SHA của nghiên cứu đó để reproduce các số lợi nhuận. Không đưa những số % của `weight_combine`, `bb_scalping`, I2/I3 vào acceptance target. Một cấu hình synthetic cost/funding có thể dùng làm benchmark có tên; không trở thành fee/funding mặc định của mọi instrument/venue.

Đã đọc RFC đầy đủ, đối chiếu V1.4 (§29–43), các phần liên quan của Mode 5 diagnostics-first guide, Robust Selection/Regime-aware WFO guide và Regime Lab source audit; đọc `configs/lab09_claim_report.json` trong archive Regime Lab đã cung cấp. Archive đó tự ghi accounting half-fee, thiếu cells và retrospective contamination; audit còn phát hiện backdated initial params, weak convergence, fabricated fill feedback, model-namespace transitions và response feature defects. **Snapshot đó không cho phép khẳng định thắng hay thua về time edge.** Không dùng lỗi cũ như proof rằng implementation hôm nay vẫn sai; chuyển thành regressions và kiểm source thực. Không mặc định một regime model mới sẽ cải thiện WFO. Ở lần soạn V1, repo public truy cập được một cached README (crawl cũ), chưa pin được working branch 1.2.1 đang làm. V1.2 bổ sung các public-documentation observations có nguồn trong §13.4; chúng vẫn không thay việc pin actual checkout/wheel của maintainer. Actual APIs/aliases và current diagnostics maturity do RI-01 xác minh bằng checkout/wheel được maintainer cấp.

## 1.2 Bốn quyết định nền

1. **QuantBT 1.2.1/V1.4 là authority:** simulation, orders/fills, account, funding/borrow, payoff, risk, metric definitions có version. RI chỉ consume facts và gọi evaluator hiện có khi cần counterfactual. Model fitting/strategy features không chen vào matching loop.
2. **Regime là context có provenance, không mặc định là signal:** retrospective label có ích cho giải thích; state known-as-of mới eligible làm decision input. Predictive validity và economic value cần test riêng. Tách thị trường, trạng thái strategy, môi trường execution, data-role và model revision.
3. **Diagnostics-first đã có:** giữ AlphaDiagnostics/geometry/environment registry/Mode 5 selector slots/Mode 4 per-fold causal/sampler/selection lineage. Không xây `ParamRegimeCoupler` như optimizer độc lập. Nếu lớp hiện hữu đủ, thêm axis/adapter và reuse.
4. **Read-only first, policy opt-in:** không đổi production defaults, không tự chuyển alpha thành long-only, tăng leverage, tự kích hoạt regime switching, tự deploy, sửa QBTS/AlphaScore/PortfolioScore. Recommendation có scope, support, cost, next experiment và explicit abstention. Portal/CLI/notebook dùng cùng library, không cần portal DB để chạy.

## 1.3 Từng phát hiện RFC → design decision → nghiệm thu

| RFC # | Nhu cầu / báo cáo nguồn | Disposition và correction | Owner / evidence |
|---|---|---|---|
| 1 | Align 4h/8h sang 1h đang lộ close sớm; workaround +3h/+7h | `ACCEPT_WITH_CORRECTION`: explicit interval + availability + as-of join; không cộng offset dựa tên TF; 8h snapshot forward-fill không thành 1h MTM | RI-02 / Q121-02/03, CLK-01…06 |
| 2 | Exposure/IMR bị suy từ equity changes | `ACCEPT`: authoritative positions/risk snapshots; không lấy returns làm exposure. Telemetry có sampling coverage, exact vs carried | RI-02/09, Q121-04/07 và V1.4 §17 reporting; RSK tests |
| 3 | portfolio từ results đa TF | `SPLIT`: aggregate isolated funded sleeves vs replay policies/shared account. Synthetic NAV replay chỉ analytics, không cross-margin proof | RI-09/10, Q121-11/12/14 |
| 4 | Double allocation và mid-trade boarding | `ACCEPT_WITH_CONTRACT`: sizing pipeline typed units, intentional product allowed; admission theo entry intent/new campaign + actual fill/reservation, không infer bằng `pos[t]` đơn thuần | RI-02/10, Q121-08/11 |
| 5 | Fee/slippage/funding syntax phân mảnh | `REUSE_V1_4`: normalize aliases ở một boundary; per-product/venue/currency/clock, no hardcoded 8h universal, no duplicate cost | RI-01/02, Q121-02/05/15 |
| 6 | Timing default khác và invalid bracket price crash | `VERIFY_THEN_FIX`: explicit resolved contract; version legacy behavior, không global default flip; typed infeasible vs unexpected engine error. Không clamp price vô cớ | RI-01/02/08, Q121-01/08/15 |
| 7 | MetaSelection route alias/observer off | `VERIFY_THEN_FIX`: canonical route ID kèm alias map; khi active/shadow requires labels thì validate capability + enabled observer + attempted/matured counts. No silent-off, no forced activation of unrelated meta | RI-08, Q121-15 |
| 8 | Regime dominance, floor/basin, Mode 4/5 | `EXTEND`: support-aware conditional tensor + interaction + forward-transfer tests; boundary probe not auto penalty; advisory only | RI-03…08 |
| 9 | Corr, diversification, causal allocator | `EXTEND_APF`: conditional extension of APF; simple return covariance/DR, log dependence, tail finite-quantile; no synthetic account netting | RI-09/10, Q121-13/14/15 |
| 10 | Headless plots, new themes, layouts | `ACCEPT_WITH_COMPATIBILITY`: figure return/save opt-in, existing defaults preserved until migration; use full [-1,1] correlation range, invalid cells distinct | RI-11, Q121-16 |

Không sử dụng `liquidated=False` như tiêu chí đúng engine (RFC §7): expected liquidation phải xảy ra trong negative fixture; không liquidate ở coherent hedge case nếu không breach. Không lấy reference engine/hàm chung tự so chính nó rồi gọi external parity. Không thay default `event_lifecycle_v2_next_bar_close` thành next-open trên mọi route để có đẹp hơn; compare theo actual behavior, chosen contract và compatibility migration. Không tin cả 7 test cũ là complete acceptance; giữ scripts cũ nếu có, thêm new adversarial coverage.

## 1.4 Scope levels

| Level | Nội dung |
|---|---|
| `RI_REQUIRED` | Versioned state provider/tape; calendar descriptive + transparent causal numeric taggers; attribution/metrics, episode/transition/side/cost/behavior diagnostics; parameter panel + geometry + interactions; forward evidence/advisory; Mode4/5 bridges; APF conditional metrics; public APIs/export/headless; V1.1 decision diagnostics, reference/mix/transfer contracts and scientific usability pilots at supported evidence level; source and no-leakage tests |
| `REUSE_REQUIRED` | Canonical timing/cost/sizing/result/telemetry and capability resolution; current QuantBT engine + WFO/Mode5/geometry/APF; no duplicate accounting |
| `PROFILE_GATED` | Actual shared account slot allocation/strategy rerun, margin/shock distance, RFQ/option/arb telemetry; available only on certified Q121 tuples |
| `OPTIONAL_RESEARCH` | HMM/JM/change-point/continuous models, extra data factors, classifier/conditional response learner, more sophisticated allocators and scenario recipes; prove added value against rules and no-regime baselines; optional deps |
| `NON_GOAL` | Universal market prediction, automatic regime alpha/policy activation, full live venue calibration, gigantic tick dataset requirement, arbitrary feature library in Rust core, full replacement of Mode4/5 methods, a new scalar regime-score used to approve allocation |

---

<a id="s02"></a>
# 2. Architecture, canonical results và clocks

```mermaid
flowchart TD
  A[Data layer: immutable time series and revisions] --> B[As-of / calendar / feature panel]
  B --> C[Regime provider: rules or external model]
  Q[Existing QuantBT 1.2.1 endpoints and evaluators] --> E[Canonical run and trial evidence]
  C --> T[Versioned regime tape and information frontier]
  T --> R[RI: attribution / mechanism / parameter panel]
  E --> R
  R --> F[Forward transfer and decision evidence]
  F --> M[Existing Mode 4 / Mode 5 planners]
  M --> Q
  R --> P[APF: conditional contribution and allocation experiments]
  P --> J[Explicit joint replay request]
  J --> Q
  R --> O[Machine-readable dossier and headless figures]
  P --> O
```

Vòng lặp trên là nhiều calls/studies có freeze points, không là feedback loop tự chọn lại holdout. Q121 runtime owns economic state. Existing registry/module/source names phải source bind; proposal namespaces `quantbt.diagnostics.regimes`, `quantbt.diagnostics.geometry`, `quantbt.mode5`, `quantbt.optimization.meta_selection` là names được RFC nêu, chưa bảo đảm còn đúng.

## 2.1 Evidence contract tối thiểu

Reuse `RunEvidenceManifest`/`EconomicPath`/`CanonicalReturnPanel`/`PortfolioBaselineSnapshot` theo V1.4 Ch26/32/41. Không tạo một dạng BacktestResult song song. Thêm optional `ResearchContextRefs` và `MetricCapabilityMap` (logical names):

| Field set | Nội dung và authority |
|---|---|
| Identity | run_key(namespace, producer, run_id, revision), strategy version + lineage, code/params or activation tape, source/native/wheel/dataset/profile hashes |
| Data roles | train/development/selection/strict OOS/holdout/full-sample retrospective/observed stage; date range, as-of cutoff, fit/activation lineage |
| Clock | event interval, availability/publication/receipt, sequence/phase, timezone/calendar and revision |
| Economics | continuous MTM NAV, external flows, simple/log TWR as applicable, native-currency postings and FX; event cashflows/attribution |
| Behavior | strategy intent/campaign/task/order/fill refs; actual quantities, position and pending commitments, opportunity/reject/no-trade reasons when emitted |
| Risk | authoritative gross/net/delta/Greeks/collateral/IM/MM/free margin/due liabilities/scenario refs, sample status |
| Trials | candidate digest, typed active params, effective constraints, trial/eval status, scope, score/compact/audit outputs, sampler/seed; include unsuccessful attempts |
| Availability | supported fields vs unsupported vs missing vs stale vs truncated; provenance and approximation flags |

Scope `RETURN_ONLY`, `EXPOSURE_AWARE`, `EXECUTION_AWARE`, `REPLAYABLE_POLICY` (reuse APF R/E/X labels if present) summarizes evidence rather than a total capability ordering; qualification is per output/population/witness under §2.1.3. A folder with only equity + explicit no external flows may support return-based metrics; no authority to fabricate trades, positions, margin, MAE, fees, opportunity counts. Missing optional field blocks only affected output. Required financial gate failure blocks research/economic claim. Every output has status, units, denominator, data role and sample support. Source revision immutable; late corrections create new vintage.

### 2.1.1 V1.2 — Binding vào owner thực tế và population đúng nghĩa

RI-01 phải biến yêu cầu reuse thành `integration_binding` trong source map. Public docs đọc ngày 27/11/2026 mô tả `ReportingRequest`/`ReportingContractV1`, bốn populations `account_period`, `execution`, `closed_trade`, `closed_action`; external-flow adjustment chưa được hỗ trợ trên bề mặt Reporting V1 đó [S11]. Đây là quan sát documentation, chưa là certification của checkout 1.2.1 đang triển khai. Agent xác minh actual symbols/version và coverage trước khi dùng.

| Nhu cầu | Owner để bind | RI bổ sung | Blocker cục bộ |
|---|---|---|---|
| Account returns, terminal outcome, drawdown | Canonical account/return/reporting owner đã qualify | State membership, conditional reduction, evidence refs | Flow/mark/capital basis không đủ |
| Execution counts và costs | Execution observations và ledger owner | State/transition/package views | Detail truncate hoặc attribution thiếu |
| Trade/action/campaign outcomes | Recorded population, matching policy, completeness roster | Entry cohort, recovery, mechanism | Thiếu population witness; trade không tự là campaign |
| Geometry và candidate evidence | Shared diagnostics, geometry, existing metric registry | Context axes, interaction, transfer | Schema/design/source mismatch |
| Calibration và replay | Existing Mode4/5, evaluator, endpoint | Typed context/replay plan | Route/account/schedule tuple unsupported |
| Portfolio contribution | APF và Q121 account/risk authority | Conditional contribution/size/profile views | Thiếu comparability hoặc required replay |

Mỗi binding row chứa source commit + actual import/symbol, schema/version, producer/consumer, ownership, supported tuple, data-role requirements, missing behavior và parity fixture. `VERIFIED_EXISTING` là kết quả hợp lệ nếu đã có capability. Field mới mở rộng owner hiện hữu theo review của owner; RI không tạo economic definition khác. Exact flow-adjusted TWR là prerequisite từ canonical producer đã qualify; equity adapter không đủ flows thì trả unavailable cho return claim liên quan, giữ unaffected ledger/equity outputs. Population names khác nhau chỉ được map nếu semantics và completeness tương đương.

**Acceptance:** no-flow result parity với canonical reducer; deposit giữa kỳ được xử lý đúng trên flow-capable route hoặc bị chặn có scope; thiếu action roster không làm mất valid account diagnostics; report không cộng trade và action PnL hai lần. RI-01/02/04/11 chịu trách nhiệm binding và bằng chứng public path.

### 2.1.2 V1.2 — Quyền dùng derived evidence theo consumer và cutoff

Shared diagnostics public docs đã có `AccessPolicy`, `AccessWitness`, `EvidenceCatalog` và current-policy rechecks [S12]. RI dùng các owner này; data-role string hoặc content hash riêng lẻ không cấp quyền đưa dữ liệu vào selection. Hash chứng minh identity/integrity theo contract, không chứng minh producer trung thực hoặc phương pháp đã causal.

Mỗi derived object giữ hai identities: **content/dependency identity** của input bytes/model/metric/plan; **usage authorization identity** của policy, role, readiness và decision cutoff. Dependency graph là provenance được đăng ký, không ACL framework mới. Consumer authorization phải đóng qua toàn bộ dependencies; quyền của output không rộng hơn các dependencies đã dùng. Derived availability không sớm hơn required source/model/fit readiness, cộng processing latency theo contract. Một output đã compute sẵn vẫn có thể không eligible tại một decision trước đó.

Các boundaries `load`, cache read, environment-channel creation, selector input và report-to-plan bridge đều recheck current consumer policy. Numeric cache có thể reuse khi dependencies trùng; authorization result chỉ reuse nếu policy identity/cutoff/role còn khớp. Đổi role, đổi run_id hoặc ghi lại JSON không biến full-development report thành earlier-fold evidence. Allowed retrospective display và decision-input eligibility là hai kết quả riêng; nếu cần prefix panel phải derive lại từ authorized prefix, không đổi nhãn full panel. Missing witness tạo blocker cho đúng claim; unsupported evidence không được silently thay bằng all-sample score.

**Acceptance:** cùng full-development panel đưa vào earlier-fold consumer bị từ chối ở cold/warm cache; later eligible consumer được xử lý đúng; source correction đổi dependency digest; export/import không nâng quyền; artifact với thiếu dependency witness không được dùng để select. Không yêu cầu thay hệ permissions của QuantBT.

### 2.1.3 V1.2 — Preflight theo output và retention trước khi chạy

`RETURN_ONLY`/`EXPOSURE_AWARE`/`EXECUTION_AWARE`/`REPLAYABLE_POLICY` là nhãn tiện đọc, không là thứ bậc chứng nhận toàn bộ metrics. Có fills không đồng nghĩa có marks; có NAV không đồng nghĩa có alpha ownership. Extend existing needs/plan mechanism — public docs có `DiagnosticNeeds`/`compile_plan` [S12] — bằng capability registry theo từng output.

Mỗi output specification ghi population/fields/witnesses bắt buộc, units/capital basis, interval/label policy, allowed evidence role, exact/modeled/approximate status, support/coverage rule, reducer owner/version, retention trước evaluation, compute/memory budget, blocker và permitted fallback. Quantitative support sau khi chạy và schema availability trước khi chạy là hai gates khác nhau. Preflight không tuyên bố đủ statistical power chỉ vì fields tồn tại.

Kế hoạch trả requested outputs cùng disposition `compute_from_existing`, `needs_explicit_evaluation`, `unsupported_tuple`, `missing_evidence` hoặc aliases source-bound tương đương; không tự tăng retention, đổi backend/fidelity hay gọi thêm trials. Ví dụ đủ account path/context nhưng thiếu action roster: state return/episode outputs chạy được, campaign recovery unavailable. Score-only archives thiếu path nhận missing-retention plan; không dựng historical path từ scalar score.

**Acceptance:** quick/full request cho cùng qualified metric có cùng numeric digest; một optional blocker không làm cả report fail; field thực sự required phải fail đúng scope; planned retention được nối tới actual evaluator và báo requested/resolved khác nhau. Thêm retained logs là compute/data requirement rõ ràng, không vô tình làm thay fill/account semantics.

## 2.2 Multi-TF: bitemporal data, not index tricks

Store `interval_start`, `interval_end`, `event_at`, `available_at`, `source_sequence`, `revision_known_at`, `validity`. Bar open-time 00:00 for 4h bar [00,04) has *complete OHLCV* no earlier than 04:00 (plus publication/model latency). If 1h convention prints opening label 03:00 for bar closing 04:00, **that row may carry the observation only at its close phase**, never 03:00 decision. Both display and event clocks explicit. One-day UTC bar, sessions, holidays, irregular bars, VN calendar and DST handled by calendar metadata. Crypto UTC-naive input interpreted only when contract says so, convert instant correctly. Never future nearest neighbor or backfill.

For decision key d=(t,phase,sequence), choose row with maximum eligible availability key ≤d **and correct effective interval/revision**. In Python concept:

```python
# Design pseudocode, not QuantBT imports
obs = source.asof(knowledge_key=decision_key, scope=scope,
                  require_complete_bar=True, max_staleness=stale_limit)
```

`<` vs `<=` determined by source order/decision phase, not a universal `shift(1)`. On bar-close callback a completed bar may be visible if delivery precedes callback; next executable fill is determined by chosen engine timing. A resting order can match inside prior bar before close-based decision exists. Do not attach current close's state to all prior intrabar return as if known at start. Nautilus separates bar interval and availability/init clocks; initialization time is not always observed network latency [S01–S02].

Four independently aligned data types:

| Type | Correct alignment |
|---|---|
| Market features/regime emissions | Backward as-of by availability, stale and unknown explicit |
| Actual positions/obligations | Event state replay; carry last valid state where contract permits, changes at fills/events |
| Valuations/NAV and period returns | Need marks + holdings + flow valuations on requested grid; if unavailable, use common coarser clock, or label carried snapshot; **never interpolate fake hourly MTM** |
| Cashflow/ledger and costs | Aggregate actual event intervals by sum in appropriate units/FX; apply once, no ffill event amounts |

No trade during hour does not mean flat, zero return, idle cash or zero financing. Position may remain constant while MTM changes. A realized close can occur in different regime than opening. Multiple TF data can feed one event-union replay without forcing every strategy decision onto 1h. For APF dependence, resample eligible complete return intervals: simple via product(1+r), log via sum. A coarse snapshot repeated on fine grid creates stale observations, not valid zero-return samples. Show `requested_grid`, `effective_grid`, measured vs carried coverage and unsupported subhour extremes.

## 2.3 Cross-endpoint cost, sizing and trial integrity

Do not invent a second `ExchangeCostFundingContract` that bypasses V1.4. If API wants that shorthand, lower it into same typed product/account/carry/execution/profile contracts. `fee_rate` vs legacy `fee` mapping must be confirmed on source with one-fill round trip oracle. 4 bps one-way on 2,000 notional is 0.8 quote per fill (no other fees); not 0.4. Distinguish fee paid/rebate and slippage already included in price. Funding eligibility uses actual position snapshot at event, no constant 8h as universal. Resolved cost/timing fingerprints go into every run, trial, environment and cache.

Sizing validator declares budget allocation, per-entry fraction, signal multiplier/side multiplier, units, leverage, max gross/slot constraints, target rounding, equity timestamp. Two 0.5 factors may be intentionally distinct or accidental duplicate. Reject ambiguous alias/duplicated concept; **do not forbid legitimate product of two policies**. Example: capital 1000, allocation 0.5 -> budget500; `entry_fraction_of_budget=0.5` ->250 by design; if caller intended 500, specify entry fraction1.0. Linear scaling only in controlled no nonlinear capacity/rounding/cost/impact fixture.

Trial envelope differentiates `EVALUATED_VALID`, `INFEASIBLE_DOMAIN`, `INVALID_CONFIG`, `UNSUPPORTED_CAPABILITY`, `DATA_GAP`, `ENGINE_FAILURE`, `CANCELED`, `PRUNED`. Domain infeasible can be known prior to simulation; dynamic invalid price uses explicit policy (reject order vs invalid run according to mandate). No generic try/except suppresses panics/reconciliation errors; no `NaN` utility serialized or sent to sampler as valid economic score. Sampler bridge respects actual failure/pruning semantics; legitimate losses/zero trade/liquidation remain valid results with flags when simulation correct. All trials and exclusion reason recorded. Do not silently change alpha logic or parameter domain to pass.

## 2.4 V1.2 — Evaluation path và decision scope là một phần của identity

Public Mode5 docs phân biệt `Mode5Calibration` với independently reset-flat environments và `ContinuousMode5Calibration` với một account xuyên scored development suffix; completed report đọc original decision/runtime [S13]. Source-bind các contract này trước khi nối RI. Checklist “continuous account” áp dụng cho estimand cần continuous deployment, không tự thay mọi Mode5 environment.

| Logical path kind | Opening/account semantics | RI interpretation |
|---|---|---|
| `CONTINUOUS_ACCOUNT_ATTRIBUTION` | Một original account, inventory/obligations đi xuyên calendar/state boundaries | Dependent conditional views; không coi states là independent runs |
| `INDEPENDENT_RESET_ENVIRONMENTS` | Mỗi environment có initialization, warmup và scored interval riêng | Independent initialization; vẫn có thể phụ thuộc thống kê do market overlap |
| `COMPLETED_DECISION_REPORT` | Đọc decisions, observations, actually applied params đã ghi | Giải thích lịch sử; không chọn lại winner hay rerun provider |
| `CONTINUOUS_POLICY_EVALUATION` | Common initial account và toàn bộ activation/migration/fill path | Đánh giá actual policy value trên common horizon |

Các tên trên là semantics đích; bind aliases của source. Thêm `evaluation_path_kind`, `initial_state_ref`, `capital_segment_id`, `scored_interval`, `warmup_scope`, `decision_scope` vào comparable panel identity và cache key. Giữ provider identity, anchor/metric/reference và route/economics riêng. Không reuse scalar observations khi initialization/return basis khác, dù cùng params và cùng ngày. Selected full-development replay khác environment observations tạo ra selection; liên kết bằng refs, không ép số liệu bằng nhau ngoài parity contract.

**Acceptance:** reset và continuous routes khớp oracle riêng; cross-scope reuse bị chặn; completed report không thay winner, account, sampler RNG hoặc original observations. Khi yêu cầu continuous policy mà route chỉ support reset evaluation, trả plan/blocker cho policy claim, vẫn giữ supported diagnostics. RI-06/07/08 không sửa semantics các Mode đã duyệt.

---

<a id="s03"></a>
# 3. Regime model: nhiều trục, nhiều scope, rõ nguồn thông tin

## 3.1 Taxonomy: market state ≠ performance segment ≠ strategy state

| Layer | Ví dụ | Usage |
|---|---|---|
| Calendar/structural retrospective | Year/quarter, named historical episodes, predeclared event windows | Attribution, reporting, finite environments for completed development. Not a future predictor. No preset guessed R1…R5 dates; importer requires exact definitions and publication/vintage from agent |
| Observable causal market state | Trend, chop, realized vol, drawdown, liquidity, carry, breadth/dispersion | As-of diagnostics; decision-eligible only with causal generation and fit provenance |
| Statistical latent state | Filtered HMM/JM, external probabilities or state score | Optional; filtered vs smoothed separate; state mapping confidence |
| Strategy state | Flat, exposed, scale-in, pending hedge, recovery, holding age, debt/claim state | Behavior audit; not a market regime and cannot train market tagger using future alpha outcomes |
| Evaluation/data role | IS, OOS, holdout, paper, sandbox, live, revision | Eligibility filters, not market label. **R5 holdout ≠ a market regime** |
| Stress scenario | Peg shock, basis break, margin profile stress, withdrawal halt | Counterfactual result only, not actual observed history |

Regimes need `axis_id` (direction, efficiency, volatility, carry, liquidity, breadth etc.), `scope_id` (market, instrument, pair/spread/risk unit, universe, portfolio reference), and `state_namespace` (stable semantic taxonomy vs model state IDs). Overlapping axes each make a separate attribution; never sum Bull, HighVol and Carry PnLs as though exclusive. Joint cells optional and support-gated; avoid 3^8 state explosion. Risk-factor mapping comes from instrument/account descriptors, not ticker branches. Global crypto context can be optional caller-supplied benchmark, not BTC hardcoded into core. Use appropriate reference for market-neutral alpha: spread, carry or factor, not only underlying direction.

## 3.2 Standard state tape

Proposed `RegimeDefinition` + `RegimeObservation` + `RegimeTape`:

```text
axis_id / scope_id / state_namespace / model_id / model_revision
observed_interval / feature_event_at / feature_available_at
fit_information_cutoff / fit_ready_at / emission_at / available_at
probability_vector OR categorical label OR continuous score
usage_role: DESCRIPTIVE_ONLY | ASOF_ELIGIBLE | FORECAST_ELIGIBLE
eligibility_status: VALID | WARMUP | STALE | MISSING | NOVEL | AMBIGUOUS
feature_schema/dataset_digest, threshold_version, source refs
state_stability / confidence kind / fit support / transition reason
```

For soft exclusive states probabilities finite, nonnegative, sum1 within tolerance; unknown class included if needed. Rule score not calibrated probability by default. Multi-label binary features separate axes; cannot validate sum1 across independent axes. Structural segments may overlap; require explicit separate axes/priority; overlap cannot double count. Continuous state bins trained/frozen on allowed data, store original value. If no valid observation before decision, return unknown (or explicit incumbent fallback), never retrospectively fill. Model namespace replacement alone is not market transition. A label mapping between vintages needs documented matching evidence; otherwise separate series, mark `MODEL_REVISION`, do not count as endogenous switch. Forecast horizon and target definition distinct from current state.

## 3.3 Built-in transparent causal tagger starter recipes (configurable defaults, not trading advice)

Provide simple optional research providers built on closed price observations; keep raw features and intermediate thresholds. They do not decide trades. Prices for log/ratio features must be positive; spreads or negative prices use difference/change normalized by declared positive scale, no epsilon hack. Calendar periods in examples refer to completed observations on chosen clock.

| Axis | Formula / illustrative recipe | Important edge cases |
|---|---|---|
| Direction | `d_t = log(P_t / EMA_L(P)_t)`, `s_t = [log EMA_L(t)-log EMA_L(t-h)]/h`; example L=200 daily, h=20. Bull iff d>band and s>0, Bear iff d<−band and s<0, else Mixed. EMA recursive α=2/(L+1), documented seed | Warmup; EMA includes t only after close; band units log, not dollars; no fixed crypto dates |
| Trend efficiency | `ER_L=abs(P_t-P_{t-L}) / Σ_{j=t-L+1}^t abs(P_j-P_{j-1})`; default L=24 on daily, <=0.3 chop-like, >=0.6 efficient, else mid | Constant path denom0 → FLAT/UNDEFINED, not trend; low ER is path inefficiency, **not proof of mean reversion** |
| Trend strength optional | ADX with registered Wilder smoothing; TR, +DM, −DM, DI, DX, ADX initialization; compare actual library reference. Variance ratio `Var(Σ_h returns)/(h Var(returns))` on regular grid | Overlapping windows/serial dependence; no Hurst/ADX magical universal threshold; choose challenger not every feature |
| Volatility | `rv_t = sqrt(Σ_{j=t-L+1}^t log(P_j/P_{j-1})²)` over L=30 daily observations; ATR% = ATR_L/positive mark. Relative state via past percentile | RV is realized quadratic-return proxy, not sample std; annualized volatility separate; do not compare raw RV across L |
| Drawdown/stress | `dd_t=P_t/max_{j∈[t-L,t]}P_j−1`; optional trailing peak horizon or since inception. Shock `z_t=(r_t−μ_{past})/σ_{past}`; crisis flags using threshold (e.g. −35% DD or registered fast shock criterion) | A trailing DD flag is not synonymous Bear; combine as separate stress axis; threshold not universal, stale peak/gap flags |
| Liquidity | Time-weighted spread bps, eligible book depth in quote at declared band, trade intensity/participation/impact proxy; percentile vs trailing history | OHLCV-only proxy tagged modeled; no exact depth inferred from volume; venue access/cadence and data gap |
| Carry/basis | Predicted funding rate normalized to known interval, cash-vs-forward basis `(F/S−1)` and annualized simple `(F/S−1)Y/τ` only τ>0; term slope and spread vol; borrow rate/capacity separately | Final funding cashflow unavailable for earlier signal; actual contracts/expiry and eligible funding, no continuous series treated tradable; financing denominator and day count |
| Cross-section | PIT eligible universe weights, breadth `Σ w_i 1[r_i>0]`, dispersion `sqrt(Σ w_i(r_i−μ)^2)` | Rebalance universe as-of, no survivors/nearest future data; per-asset stale coverage and denominator |
| Option risk | ATM IV, skew/term structure, realized–implied vol spread using known surfaces, underlying/basis stress | Need quote/mark convention and constant-maturity construction; no future IV and no model value as fill |

Percentile rule (exclude current score from threshold reference; include only previous scores already available and same basis):

\[
 u_t=\frac{\#\{x_j<x_t\}+\frac12\#\{x_j=x_t\}}{N_t},\quad j<t,\;j\in W_t.
\]

Default example W=252 completed daily observations, min valid=126, lower/upper tercile or 20/80 quantiles defined in plan. Expanding optional, not full-sample rank. For irregular availability ensure chronological decision keys, not only event indexes. Ties exact in declared numeric precision. `N=0` or low support returns unknown. If features missing, do not replace with zeros to force category. Train thresholds/feature transforms on dev if optimized, freeze for next test, or use online past-only updates as declared.

## 3.4 State stability, novelty and transition analysis

A causal finite-state filter can use hysteresis `enter_hi > leave_hi`, minimum consecutive confirmations h and optional minimum dwell d. At first new candidate observation start a pending counter; publish new state only at h-th eligible confirmation; never backdate to first bar. Keep raw labels, confirmed labels, effective time and delayed transition flag. Shock guard may override dwell only via predeclared condition and report reason. Measure duration in elapsed time, not count stale carried observations. Optional online CUSUM/change point: standardize innovation using past-only μ/σ, update `g^+_t=max(0,g^+_{t-1}+z_t-k)`, analogous negative; alarm at h, reset according to explicit policy. k,h selected development. A detected change is not a proof of predictive trade edge.

Outputs: occupation time, episode lengths, transition counts and row-normalized transition matrix at declared observation cadence (exclude/retain unknown explicitly), state entropy `−Σ p log p`, turnover/churn, uncertainty, delayed confirmations, current state age, remaining-duration empirical survival estimated from past completed/censored episodes only. First-episode unknown onset/age and last-episode right censoring use distinct statuses; remaining duration conditions on known age under §3.7. Duration statistics do not extrapolate as exact future exit time. Transition matrix does not require model Markov assumption for descriptive counts; Markov forecast only under declared model, evaluate prediction quality.

## 3.5 Optional model providers, causal fitting and prediction evaluation

Prefer rules baseline plus external provider injection. Reuse Regime Lab model logic only after source review and regression tests. Don't import private lab helpers/fixtures as production defaults. Optional HMM/Markov-switching filtered probability for K states:

\[
\pi_{t|t-1}(j)=\sum_i\pi_{t-1|t-1}(i)A_{ij},\quad
\pi_{t|t}(j)=\frac{p(x_t|j)\pi_{t|t-1}(j)}{\sum_k p(x_t|k)\pi_{t|t-1}(k)}.
\]

A, emissions, scaler, features and mapping fit only on available training history. Filtering with parameters fitted on the entire future sample is still leakage. Smoothing `P(S_t|x_{1:T})` or full-path Viterbi retrospective use only; distinguish from online decoding/filter. Markov libraries expose filter vs smoother separately [S03]. Optional jump model uses causal recurrence/minimum-cost path prefix with frozen parameters; offline optimization of whole path only diagnostic. No obligation to ship HMM/JM/HSMM in first release. If forecast target state is a latent cluster without independent labels, report predictive likelihood/utility against baselines; don't fake classification accuracy by comparing state to itself. For observable future label forecasts use matured horizon, Brier score `mean Σ_k(p_k−1[y=k])²`, log loss with explicit finite clipping for reporting only, calibration/reliability, persistence/base-rate controls. Novel states can be flagged by train reference distance/low confidence calibrated threshold. Unknown state fallback to declared incumbent/no new action; never infer that low confidence means zero risk.

Provider interface `fit(train_view, plan) -> FrozenModel` and `emit(asof_view, model) -> RegimeObservation`, `load_tape(...)`, optional `forecast(horizon)`. Model ready time may be simulation schedule not wall-clock runtime; preserve both. Use bitemporal `max(feature availability, model availability, fit_ready_at)` before emission eligible. No network/credentials/training in matcher. Test prefix across *end-to-end model fitting pipeline* and tape consumer, not just `transform` with pre-fit full-sample model.

## 3.6 V1.2 — Provider lifecycle: immutable tape, chunks và checkpoint

Qualify hai khả năng riêng. `IMMUTABLE_TAPE` đọc sealed emissions theo đúng vintage và available key; không cần giả lập internal state của model. `STATEFUL_INCREMENTAL` chỉ được claim chunk/resume nếu provider có snapshot contract. Giữ computation ngoài matcher; dùng existing data/event orchestration để giao qualified observations.

Snapshot tối thiểu gồm provider/schema/model/threshold version, consumed source digest/cursor, knowledge watermark, rolling window hoặc sufficient state, EMA seed/warmup counters, pending candidate label/confirmation count, state-entry key/dwell timer, change-point accumulators và RNG state nếu provider dùng randomness. Chỉ lưu những state algorithm thực sự dùng; numeric buffers có ownership và version rõ. Warmup inputs phải authorized. Financial-engine checkpoint không thay thế provider snapshot.

| Input/lifecycle event | Quy tắc |
|---|---|
| Chunk boundary | Carry toàn bộ required state; boundary không là market transition |
| Duplicate key/replayed batch | Idempotent theo source identity/revision; không tăng confirmation/occupancy hai lần |
| Carried observation | Có thể phục vụ display/as-of với stale status; không là fresh confirmation nếu definition yêu cầu new observation |
| Out-of-order source | Buffer/reject/rebuild theo registered policy; không tự sửa published decision tape |
| Late correction | Tạo source/tape vintage mới; as-known history cũ giữ nguyên, restated view có lineage |
| Model refit | New model readiness, namespace/mapping và initialization policy explicit; không tự là endogenous market switch |
| Resume incompatible version | Reject hoặc explicit migration có parity evidence; không silent reset |

Registry ghi resume support theo provider/evaluator tuple. Archive append được seal theo watermark; output không trộn old snapshot và new unsealed suffix. State-dependent reports giữ cursor và accumulated state để cancel/resume không mất episode anchor hoặc double count. Rebuilding retrospective tape không cho phép backdate information vào selection.

**Acceptance:** one-shot/chunk/checkpoint cho cùng input vintage/plan có cùng emissions/status/transition keys và numeric tolerance đã đăng ký; đặt boundary tại warmup, confirmation h−1/h và refit; duplicate/no-new-data không tạo switch; suffix mutation không đổi published prefix; correction tạo đúng separate vintage. Provider chưa support resume phải từ chối rõ, không chặn immutable-tape workflow hợp lệ.

## 3.7 V1.2 — Remaining duration và episode boundary evidence

`current_state_age` cần onset quan sát được; elapsed time từ đầu file chỉ là observed age lower bound nếu episode đã bắt đầu trước file. Record `episode_start_observed`, `age_known`, `left_boundary_status`, `right_censored`, `known_asof` và maturity. Episode đầu thiếu onset khác episode cuối đang kéo dài; không gộp thành một censor flag rồi suy duration.

Nếu total duration D có survival S trong reference cohort hợp lệ và episode hiện tại đã tồn tại đến tuổi a:

\[
P(D-a>h\mid D>a)=\frac{S(a+h)}{S(a)},\qquad S(a)>0.
\]

Estimator phải dùng past eligible observations, conditioning variables/clock rõ, censoring assumptions đúng và support tại tuổi a. Formula không bảo đảm duration process stationary. Conditional empirical summary đủ dùng khi cohort nhỏ; forecast unavailable nếu tuổi hoặc tail support không biết. Không suy mean residual lifetime từ mean completed duration; không gán episode duration cố định cho state label. Optional survival/model extension chỉ khi recipe và validation được đăng ký.

**Acceptance:** historical complete durations 1 và 9; tại age8 chỉ duration9 thuộc survivor cohort, residual1 theo fixture, không trả mean duration5. First episode unknown onset giữ age-unknown; right-censored current episode không tính như đã kết thúc. Hysteresis confirmation clock và raw onset clock phải được khai báo khi đo age; không tráo hai clocks để có forecast tốt hơn.

---

<a id="s04"></a>
# 4. Regime performance mathematics: năm views, không ghép equity giả

## 4.1 Define evaluation unit and labels

Let base account/sleeve path from QuantBT have reporting-currency E, external investor flows F, economic change `p_t=E_t−E_{t-1}−F_t` on period boundaries with consistent mark/FX, with actual financial attribution. TWR simple returns `r_t` and log `l_t=log1p(r_t)` come from canonical V1.4 return contract (unitization across mid-period flows; not end-flow formula when flow timing differs). Terminal outcomes and return eligibility follow field-level canonical validity in §4.1.1: retain monetary losses, obligations and failure evidence; distinguish a terminal simple loss from an undefined log return or later zero-capital denominator. Missing FX/flow data blocks the affected claims according to the canonical contract. Use regular calendar intervals with actual valuation for statistics; event postings may use separate event-time attribution. External flow is scope-dependent. Borrow principal/reward/funding not investor deposit. Define `g_t` or vector `w_{tr}` for a state axis and label policy:

- `START_ASOF`: state available before start of risk/return interval. Primary for inference/policy evaluation.
- `EVENT_ASOF`: discrete fill/fee/funding event labelled by available state at that event, specified phase; may use engine truth for accounting (not decision visibility).
- `END_DESCRIPTIVE`: state computed at end of realized interval; useful for market characterization, not predictive.
- `ENTRY_COHORT`: label campaign at decision or actual fill as declared; entire campaign retained for trade-outcome statistics.
- `SMOOTHED_OR_STRUCTURAL`: offline/retrospective only, with explicit label semantics; fixed completed calendar windows may be training environments for future decisions when all outcomes matured.

For a coarse interval crossing transitions, use finer actual valuations/postings when available; otherwise state-at-start/end labels only describe chosen sampling, or mark mixed/unallocated. Do not invent MTM change allocation inside coarse bars. Soft weights sum1 for an exclusive axis incl unknown; attribution is fractional model view, not actual state realized. Unknown mass preserved.

### 4.1.1 V1.2 — Terminal outcome và validity theo từng field

RI phải reuse canonical terminal/return contract của Q121 và metric owner thực tế. Một economic failure được mô phỏng đúng vẫn là evidence hợp lệ về loss/risk; việc một ratio không xác định không làm financial event biến mất. Logical fields dưới đây được map vào source tại RI-01, không tạo return engine riêng:

| Field/decision | Quy tắc |
|---|---|
| Economic outcome | Giữ postings, final valuation, deficit, termination reason và obligations; phân biệt simulation/data error với loss đúng economics |
| Simple period return | Kiểm capital/flow/valuation denominator theo canonical basis cho từng interval |
| Log period return | Chỉ hữu hạn khi gross return dương; null + reason khi không đủ điều kiện |
| Period metric eligibility | Kiểm riêng assumptions, sample và terminal convention; không một global mask cho mọi output |
| Selection eligibility | Theo frozen support/risk/utility contract; không dùng numerical invalidity để giấu valid economic loss |
| Capital segment | Recapitalization có identity/continuity statement mới, không nối qua insolvency bằng epsilon |

Ví dụ no-flow, capital trước kỳ 100 và cuối kỳ 0: simple terminal return là −1, monetary PnL là −100; log-return không hữu hạn. Kỳ sau với prior capital 0 không có period percentage return thông thường. Với negative NAV, giữ actual deficit và dùng signed-equity/fixed-capital/termination convention mà Q121 đã công bố; không tự suy rằng account tiếp tục trade hoặc debt đã được xóa. Số 0 trong return path sau terminal chỉ được dùng nếu canonical contract thực sự định nghĩa nó, không được thêm cho đủ common grid.

Validity của terminal outcomes ở §4.1 tuân theo **field-level contract** này. Tách economic completeness, simple validity, log validity, metric availability và policy admissibility. User có thể nhận log dependence unavailable trên scope có terminal event, nhưng vẫn nhận full monetary loss, bankruptcy evidence và hợp lệ phần risk/tail mà owner hỗ trợ. Không drop đúng kỳ −100% rồi gọi covariance/relative advantage trên surviving rows là whole-horizon result. Nếu phải trình bày observed subset, ghi rõ cohort và terminal exclusion, chặn claim tổng quát tương ứng.

Paired policy comparison giữ toàn bộ registered origins, kể cả candidate không còn khả năng activate hoặc bankrupt trong khi anchor sống. Full-horizon value dùng financial/terminal contract đã freeze; utility có denominator không hợp lệ trả reason và declared failure outcome, không tự thay bằng một số âm rất lớn hoặc bịa continuation. Genuine loss, unsupported metric và engine failure là ba dispositions riêng. Recapitalization không xóa prior failure khỏi lineage.

**Acceptance:** fixture 100→0→0 kiểm terminal simple loss, null log, subsequent denominator status và retained obligations; candidate-bankruptcy/anchor-survives kiểm no-survivor-mask; deposits, signed deficit và recapitalization kiểm qua cùng Q121 owner. Reconciliation của unaffected ledger/execution populations vẫn phải hoạt động. Link RI-02/04/07/09, Q121-04/07/13 và MET-11.

## 4.2 Five views and exact identities

### A. Economic attribution from a single continuous account

\[
 P_r=\sum_t w_{tr}p_t,\quad P_{\mathrm{all}}=\sum_r P_r,\quad
 C_{r,k}=\sum_t w_{tr}c_{t,k}.
\]

Here p may be net period monetary increments or exact event/valuation increments; c_{t,k} is nonoverlapping component of financial ledger including price PnL, funding, borrow, rewards, fees, FX, other items. `Σ_k c = p` only under full attribution contract; unallocated residual explicit. No sum of realized close PnL plus all prior MTM for same holding. When strategy stays active across regimes, economics stay on continuous account; no reset/close at transition. Economic PnL across regimes sums; per-regime % of start capital or allocated capital labelled denominator; cannot sum arbitrary returns on different capital bases. `exposure_time = Σ Δt |notional|` or risk factor per unit, measured only with valid state coverage. Carry positions or claims may remain exposed even with no open trades.

### B. Conditional distribution (same path, non-contiguous observations)

With `W_r=Σ_t w_{tr}`, weighted mean `μ_r=Σ w r/W_r`, population moment `v_r=Σ w(r−μ_r)^2/W_r`, conditional standard deviation. For unbiased-style descriptive variance under fixed exogenous independent weights use denominator `W−Σw²/W` where appropriate; label estimator. Kish mass `N_Kish=(Σw)^2/Σw²` measures weight concentration only, **not independent observations under autocorrelation**. Hard labels are 0/1. Report N calendar valid, unknown/missing, distinct episodes, active observations/trades, autocorrelation/serial support. With equal valid grid and exclusive labels:

\[
\mu=\sum_r q_r\mu_r,\quad v=\sum_r q_r v_r + \sum_r q_r(\mu_r-\mu)^2,\quad q_r=W_r/\sum_r W_r.
\]

This within/between decomposition is exact for population moments on common sample. It quantifies whether state differences explain return variation, not an identification of cause or forecast. Use simple returns for economic mean/variance, log returns for APF dependence if eligible. No average regime Sharpes = global Sharpe.

### C. Masked/link contribution (not actual path)

For positive valid TWR gross return and hard exclusive state labels, `L_r=Σ_{t:g_t=r} log(1+r_t)`; with soft weights use `Σ w*l` fractional log-growth attribution. `Σ_r L_r=L_all` and product of `exp(L_r)` equals cumulative gross growth when all rows allocated. `exp(L_r)-1` is **selected-interval compounded growth**, or for soft labels a log-growth contribution; not realized strategy return if traded only that regime. No compounding of arbitrary weighted simple returns across missing periods. Example +10% A, −20% B, +10% A: continuous NAV100→110→88→96.8, total−3.2%; A's masked gross1.21, B0.8, product0.968. A masked curve suggests no drawdown yet the account lost 20% peak-to-trough. It is not a deployable reset path.

### D. Contiguous episode path & historical drawdown attribution

For each episode [a,b], compute on actual continuous unit NAV U including opening anchor `U_a` before first return and all observations to b. Episode return `U_b/U_a−1`, PnL sum, episode-local DD `1−U_t/max_{s∈[a,t]}U_s`. Global DD `D_t=1−U_t/max_{s≤t} U_s` retained. Report peak/trough/recovery/censoring and time-under-water. At regime start account can already be below HWM; compare local and global drawdown values. `max_{t:g_t=r}D_t` = worst *global* underwater observed in r, **not independent regime MDD**. `Σ w Δt D_t / Σ w Δt` average underwater over r; ulcer `sqrt(Σ w Δt D_t²/Σ w Δt)`; global worst can't add over regimes. For drawdown events decompose p_t across peak→trough, labels and costs; do not distribute MDD by arbitrary formula. Episodes interrupted by unknown/data gaps treated censored, not ffilled valid. Continuous calendar-year windows can have anchored period return/DD; YTD label.

### E. Counterfactual regime-only policy

Only actual QuantBT rerun with as-of state rule and explicit entry/exit/hold/hedge/obligation/migration policy, same costs, sizing, inventory, latency, risk and carry can test a policy like “trade only regime A”. Closing positions, repaying debt, cancelling orders, startup warmup, exiting upon confirmation all cost money and create different paths. Masked daily returns are not equivalent. Rerun strategy when callbacks depend on fills/account. Recorded fills replay = accounting evidence, not policy replay. Report comparator full policy vs regime-filtered, cash/idle benchmark, train/test role.

## 4.3 Metric dictionary — canonical formulas, units and availability

All metrics resolve existing QuantBT `MetricContract` version if available; below are definitions for additional conditional fields, not silent changes to `full_report()`. Primary return statistics on flow-adjusted regular simple net MTM returns. Let `x_t=r_t−r_f,t` excess return; `τ_t` MAR per period. Risk-free/MAR conversion currency/day count frozen; use annual geometric conversion where appropriate. Densely sampled path ≠ more independent episodes.

| Field | Definition and guard |
|---|---|
| `net_pnl_by_state` | P_r monetary, original native units + reporting FX. Exact to observed valuation/attribution basis; missing component stays unknown |
| `conditional_mean`, `conditional_vol` | weighted mean, std above, periodic return units; variance estimator version explicit |
| `conditional_sharpe_periodic` | μ_x/σ_x with same mask, defined sd convention; zero variance returns undefined, not infinite score. May report unweighted sample std ddof1 under hard labels; do not mix |
| `conditional_sortino_periodic` | `mean(r−MAR)/sqrt(mean(min(r−MAR,0)^2))` over all eligible observations; not only negative rows. Zero downside undefined/status |
| `conditional_omega` | `Σw max(r−τ,0) / Σw max(τ−r,0)`; same sample, denominator0 status. If τ=0 and r returns, identical to return-based PF, don't double score |
| `daily_pnl_pf` | `Σ max(p_daily,0) / Σ max(−p_daily,0)` same daily scope. Distinct from `campaign_pf` on complete net trade/campaign outcomes by entry cohort, and `period_return_pf` on r. Not weighted average PF across alpha/state |
| `VaR_q, ES_q` | loss `L=−r`, weighted quantile and upper tail mean with fractional boundary mass; report q, tail mass and counts, empirical ties; no parametric tail claim by default |
| `worst_global_dd_in_state`, `avg_underwater`, `ulcer` | global HWM plus mask above; local DD per episode separately |
| `episode_return`, `episode_MDD`, `episode_recovery` | actual contiguous anchored path; report distribution, duration and censoring, no stitching |
| `calendar_year_return`, `CAGR` | only actual contiguous positive valid unit NAV path and elapsed years: `(U_b/U_a)^(1/Y)−1`; label partial years/YTD; irregularity and short horizon caution |
| `Calmar` | contiguous path CAGR/MDD under same window/horizon with denom>0. No generic Calmar on disconnected regime mask |
| `active_fraction`, `active_return_distribution` | active defined from start exposure or event-based intervals, not return !=0. Active conditional mean/risk separate; event/carry-driven idle returns may be nonzero |
| `cost_to_gross_profit` | positive gross profit mass denominator, defined per PnL component; gross loss/near-zero denominator invalid. Also show absolute costs and bps per turnover; no fee drag % for zero denominator |
| `positive_episode_fraction`, `positive_years` | number positive divided by valid completed episodes/windows; censor/coverage separate, not 7 by fiat |

**Annualization:** only standard annualized metrics under same existing metric contract and appropriate sampling assumptions; Lo shows square-root scaling of Sharpe fails generally under serial correlation [S04]. For conditional noncontiguous samples default periodic statistics + episode distribution + support. If caller requests annualized conditional rate, provide explicitly labelled `conditional_iid_scaled_sharpe=√A*SR_periodic` with assumption, never actual yearly realized Sharpe. Calendar-aligned unconditional excess return strategy view remains primary; a separate calendar series `w_t r_t` has its own distribution and is a masked contribution, not a deployable strategy. Optional long-run variance HAC for equally spaced stationary contiguous excess series: `Ω=γ_0+2 Σ_{h=1}^H k(h)γ_h`, report bandwidth/kernel and `√A μ/√Ω` if positive and assumptions hold. Do not apply HAC after dropping gaps and pretending consecutive days. For conditional estimates use paired contiguous time-block/episode resampling with state tape carried, preserving original clock. Do not issue `VALID` solely because 30 days and 24 active bars; defaults in §7.5 are support floors, not confidence certification.

## 4.4 Regime concentration: separate profit dependence and loss dependence

RFC RDI = max(P_r)/Σ|P_r| can be negative if all regimes lose. Preserve `rdi_signed_legacy` only for comparison. New diagnostics:

\[
 A^+=\sum_r[P_r]_+,
\quad s_r^+=[P_r]_+/A^+,\quad C^+=\max_r s_r^+,\quad HHI^+=\sum_r(s_r^+)^2.
\]

Analogous `A^-`, `s^-` from `[-P_r]_+`. Absolute concentration from |P_r|; effective number `1/HHI` only nonnegative shares and positive mass. Return null + `NO_POSITIVE_PNL` or `NO_NEGATIVE_PNL` as applicable; do not report low concentration of all-losing alpha as good. Always show signed monetary contribution, occupation fraction `q_r`, active exposure share and mean per period, so concentration can be separated from common regime prevalence. Optional normalized exposure-time efficiency `P_r / Σ exposure_time` with explicit denom units, not Sharpe or capacity guarantee. Leave-one-episode-out **descriptive** contribution sensitivity (subtract P_episode, recompute fixed path stats without that episode only as masked analysis), true strategy removal requires rerun. No automatic eliminate dominant profitable regime; specialization can be intentional and useful to APF.

### 4.4.1 V1.1 — Concentration phải nói rõ đang đo net, gross, exposure hay loss

Bảo toàn `P_r` từ continuous account. `s_r^+` ở §4.4 được gọi chính xác là **positive net regime contribution share**, không phải share của mọi profitable trade. Định nghĩa hai loại phép đo riêng:

\[
 G_r^+=\sum_{j\in\mathcal C_r}[\Pi_j]_+,\quad
 G_r^-=\sum_{j\in\mathcal C_r}[-\Pi_j]_+.
\]

`C_r` là tập completed campaigns gán đúng một entry-cohort state theo rule cố định (hoặc soft weights sum1 nếu mô hình fractional cohort đã khai báo); `Π_j` là final net economic campaign outcome. Gọi `gross_positive_campaign_mass`, `gross_negative_campaign_mass` là tổng các outcome dương/âm **trước bù trừ giữa campaigns**, không đồng nghĩa gross-before-fees. Nếu cần gross-before-cost, dùng authoritative components khác và tên khác. Các campaign chưa đóng giữ censored counts + MTM path ở view A, không bị loại khỏi NAV.

| View | Denominator | Interpretation |
|---|---|---|
| Net-positive regime share | Σ_r max(P_r,0) | Positive *net* regime contributions |
| Positive campaign share | Σ_r G_r^+ | Profitable completed campaigns theo cohort |
| Negative campaign share | Σ_r G_r^- | Loss campaigns theo cohort |
| Exposure-time share | Σ_r X_r | Capital/risk usage trong state |
| Allocated-capital-time share | Σ_r ∫w_r K(t)dt | Resource occupation, không phải actual exposure |

Ví dụ cùng units, A có gross positive outcomes100k, gross loss90k, net10k; B có gross positive20k, loss0, net20k. Positive net share của B=2/3 nhưng positive-campaign share của B=1/6. Ví dụ giả định campaign boundaries và MTM attribution khớp; trong thực tế không ép cohort sums bằng per-time state PnL khi campaign đi qua nhiều states. HHI/effective count dùng shares có mass hợp lệ; không dùng một RDI để chấm mọi chiều. Unknown state vẫn có bucket; denominators zero/null phải explicit.

### 4.4.2 V1.1 — Regime Mix Stress: kiểm composition, persistence và order

Logical operation `regime_mix_stress(run_or_panel, scenario_plan)`. Trên cùng regular grid và exclusive axis có đủ support, ước lượng conditional arithmetic mean `μ_r` và population variance `v_r`. Cho `q_r≥0`, `Σq_r=1` là **scenario weights đã đăng ký**, không phải predicted probabilities nếu chưa có forecast validation:

\[
 \mu(q)=\sum_r q_r\mu_r,\qquad
 v(q)=\sum_r q_r v_r+\sum_rq_r(\mu_r-\mu(q))^2.
\]

Công thức đúng cho mixture distribution giữ nguyên conditional moments; không tính path-dependent metrics (MDD, liquidation, compounding, carry eligibility, campaign completion) từ hai moments. Report delta so observed/registered reference mix, feasible simplex, break-even slices khi có meaningful denominator; không extrapolate một state không có support. Nếu multi-axis overlap, chọn một exclusive partition hoặc joint-cell axis có support; không trộn marginal occupancies thành một simplex. Soft state weights chỉ là weighted mixture model, không chắc represent future realizations.

Ví dụ mean/day Bull=+0.15%, Bear=−0.18%, Chop=+0.03%. Mix 50/25/25% cho +0.0375%/day. Mix 25/50/25% cho −0.045%/day. Đây là stress assumption, không dự báo lợi nhuận.

Ba levels tách riêng:

- `OCCUPANCY_REWEIGHT`: fixed conditional economics, chỉ mean/variance/distribution có assumptions và support. Mixture tail lấy weighted empirical distribution rồi tính tail, không average ES tùy tiện.
- `PERSISTENCE_SCENARIO`: thay dwell times/transition hazards với scenario generator đã pin; block/episode resampling có dependence; historical repeated blocks là modeled evidence, không ghép giá rời rạc rồi gọi observed replay.
- `ORDER_AND_POLICY_REPLAY`: thay thứ tự transitions hoặc thiết kế synthetic coherent market tape có marks/carry/events đầy đủ; rerun strategy/account bằng QuantBT nếu muốn kết luận drawdown/risk/cost. Path/state/indicator warmup, expiry, debt và hedge obligations không tự reset. Không bịa historical execution.

Stress plan chứa allowed mix ranges/source, horizon, reference, minimum support, assumptions, seed nếu có, data role, cost và risk constraints. Mode5 có thể dùng fixed dev stress mix như một registered environment/utility view nếu selector contract cho phép; không dùng future realized mix để chọn params, không tự đổi objective. Report sensitivity ở nhiều mix thay vì chỉ best case; confidence/uncertainty của μ_r và actual q khác nhau. Không kết luận “robust” chỉ vì một weighted mean dương.

## 4.5 Long/short, campaigns and path excursions

Entry cohort vs exit cohort vs MTM attribution different. Complete campaign PF/MFE/MAE computed using engine's campaign grouping and actual multi-fill positions, signed cashflows/marks and declared campaign base capital. For path excursion use `Π_campaign(t)` net economic PnL path from opening; `MFE=max_t Π`, `MAE=min_t Π` (or positive loss sign with name); include entry/close and costs as contract says, report resolution. Never reconstruct a multi-leg campaign from single OHLC high/low; no exact intrabar excursions from coarse data. Censored open campaigns excluded from complete PF with count and MTM retained; no selective drop losing trades. For reversal split closing and new opening quantities; funding/fees assigned by authority. A hedged package's long/short attribution is economic component, not evidence of independent standalone long-only strategy. Long-only vs long+short comparison requires separate full replay with same capital/risk and adaptation; short might protect downside despite negative standalone mean.

---

<a id="s05"></a>
# 5. Regime × Alpha mechanism: insight phải đi tới một hành động nghiên cứu cụ thể

## 5.1 Edge mechanism decomposition: tách opportunity, participation, exposure và unit economics

Đây là phần mở rộng trọng tâm ngoài RFC. Một alpha lời nhiều trong Bull có thể vì (a) Bull dài, (b) alpha chịu risk nhiều hơn, (c) có nhiều cơ hội phù hợp, (d) cùng exposure nhưng hiệu quả hơn, (e) phí/carry thuận lợi. Chỉ nhìn Sharpe/PnL theo regime không phân biệt được. `explain_alpha_by_regime` phải trả bốn bảng nối bằng IDs:

| Layer | Required fields / inference boundary |
|---|---|
| Market opportunity | Market feature distribution, duration, available opportunities theo strategy-supplied definition, cost/liquidity/rate distribution; không suy signal opportunities từ fills alone |
| Participation/selection | Valid decision count, attempted entry/skip reason, accepted/rejected/filled, fraction exposed, time in state, campaign entry distribution |
| Exposure & capital | Capital allocated, actual gross/net/delta/Greeks, inventory age, debt/collateral, margin utilization and risk constraints. Separate actual vs pending exposure |
| Conditional economics | Net/Gross PnL, actual return, funding/yield/borrow/cost, loss tail, fill completion, excursion/recovery, alpha vs matched baselines |

Let state r have weights w_t, and A_t binary active flag defined *before interval* for causal analysis. A separate realized interval activity flag may be defined from exact event coverage for descriptive analysis, but cannot substitute for a causal start flag. A fractional exposure-time measure is a different field, not a binary flag. On the same valid grid with one declared binary activity basis:

\[
\pi_r=\frac{\sum w_t A_t}{\sum w_t},\quad
\mu_r=\pi_r\mu_{r,A=1}+(1-\pi_r)\mu_{r,A=0}.
\]

Exact mean decomposition if both conditional groups measured; if π=0/1, unused term contributes zero without fabricating mean. Example 10 days with active2, each +1%; 8 inactive with zero -> unconditional 0.2% per day, active1%. If inactive accrues borrowing/fees, retain negative idle return. `active_sharpe` is a conditional descriptive measure, not replacement for investor calendar Sharpe or covariance input. Risk activity may include outstanding debt/claim/option obligation even with zero directional delta. Multiple flags: `has_open_position`, `has_market_risk`, `has_financing_obligation`, `has_working_orders`, `has_any_economic_risk`. `flat` is not `zero_return`.

If opportunity stream supplied (`opportunity_id`, state, entry conditions, expected eligible window, known timestamp), compute `opportunities_per_day`, `attempt_rate`, `acceptance_rate`, `fill_rate`, `filled_notional / requested_notional` (same units), net PnL per completed campaign and exposure-time efficiency. Denominator unknown -> `NOT_INSTRUMENTED`. A hypothetical fill for rejected/ignored opportunity is not an observed missed-profit; require replay or benchmark model. For sparse sniper alpha, low unconditional vol may reflect low activity rather than robust edge. Compare calendar risk, exposure, activity probability and tail losses; don't force active-vol leverage.

Optional exposure-adjusted descriptive model on common aligned observations:

\[
 r_{a,t}=\beta_0+\beta^\top f_t+\eta^\top x_{a,t^-}
 +\sum_r 1[g_t=r](\delta_r+\xi_r^\top f_t)+\varepsilon_t.
\]

f factors (market, trend, funding, volatility, spread, FX) from known snapshot; x prior exposures. For descriptive full-sample fit label accordingly; predictive fit/standardization train-only and forward test. Omit one reference state, regularize if sparse, report support, residual variance, OOS fit. Coefficients are associations, not causal alpha attribution. Matched exposure comparator via full policy replay (fixed risk, same capital and costs) is stronger than regression. No return double normalization by gross leverage, no risk-equivalence claim from log returns alone.

### 5.1.1 V1.1 — Exposure-adjusted Edge: benchmark trước khi kết luận signal có edge

Logical operation `exposure_adjusted_edge(run, reference, plan)`. Không mặc định alpha lời trong Bull nghĩa signal giỏi. Phải báo cả as-run outcome và matched reference. Trên common grid, currency, capital base, flow timing và eligible samples:

\[
 e_t=r^{net}_{a,t}-r^{net}_{b,t},\qquad
 \bar e_r=\frac{\sum_t w_{tr}e_t}{\sum_t w_{tr}}.
\]

`e` là **relative return difference theo benchmark contract**, không tự là pure alpha. Δ compounded wealth/return giữa hai paths tính riêng trên cùng initial capital/flow policy; không compound `e_t` rồi gọi đó là relative wealth. Nếu dùng relative wealth, `(1+r_a)/(1+r_b)-1` chỉ hợp lệ khi benchmark gross dương; tên metric tách biệt. Monetary delta, exposure-time và cost deltas reconcile từ engine. Không “neutralize” realized exposure hậu nghiệm rồi quảng bá policy có thể giao dịch.

Reference ladder (caller chọn theo family và hypothesis, ghi version):

| Reference | Dùng khi | Claim được phép |
|---|---|---|
| Passive/buy-hold/cash benchmark | Directional alpha, baseline currency/asset phù hợp | Relative economic outcome, chưa risk-matched |
| Factor/exposure attribution | Có risk factor và lagged actual exposure | Association/residual trên sample; train-only fit cho prospective use |
| Exposure-matched feasible policy | Muốn kiểm signal/entry/exit beyond exposure | Counterfactual QuantBT replay với sizing rule biết trước, actual fills/cost/risk |
| Constant hedge / carry / incumbent | Arb, receipt, options | Incremental carry/hedge/execution quality dưới cùng mandate |

Baseline dựa vào realized exposures của chính candidate có thể là diagnostic accounting reference, không gọi ex-ante tradable nếu không tái tạo được decisions theo as-of. Factor proxy không thể chứng minh signal causal. Trong test can thiệp, đổi đúng một component hoặc đăng ký factorial plan; giữ data, timing, resource và risk budget phù hợp. Các biến khác nhau là competing explanations, không có counterfactual nhận dạng thì chỉ report association. Tách raw net, gross-before-cost theo ledger, benchmark, relative return, risk/exposure, cost component, uncertainty và sample coverage. Cost đã trong net không trừ lần hai.

Ví dụ synthetic 2 periods: candidate [2%,−1%], benchmark cùng capital/exposure policy [2%,−1%] -> relative mean0; positive gross return của candidate trong state thuận lợi không đủ để kết luận signal edge. Nếu benchmark không đủ data/feasible, trả `REFERENCE_UNAVAILABLE` và vẫn giữ raw diagnostics.

### 5.1.2 V1.1 — Causal activity state và realized exposure-time

Hai views bắt buộc có tên khác:

- `activity_at_start`: biết trước interval, dùng cho prospective conditional returns/decisions. Có thể flat ở đầu nhưng mở và đóng trong interval; PnL vẫn thuộc start-flat cohort, không gọi nhầm idle economics.
- `realized_activity` / `exposure_time`: từ actual events/marks, dùng mô tả behavior, không là input trước khi event diễn ra. Binary realized activity (`any actual exposure` trong interval) và fractional time-in-risk khác nhau.

\[
 X_r=\int_{\mathcal T} w_r(t)|N(t)|\,dt,\qquad
 T^{risk}_r=\int_{\mathcal T} w_r(t)1[\mathrm{risk}(t)]\,dt.
\]

Với notional cùng currency/unit, piecewise constant documented integration trên actual event intervals; dùng marked notional có coverage rõ, nếu giữa marks không biết thì sampled/stale approximation. Native economic factor delta, option Greeks, debt và claims có series riêng; không cộng đại lượng khác units thành một notional. `allocated_capital_time=∫w_r K(t)dt` khác exposure-time, `P_r/X_r` là currency PnL trên notional-time, không annualized return nếu không quy định horizon. Ví dụ flat lúc 00:00, actual 1000 quote notional từ 00:05–00:55, đóng trước 01:00: `activity_at_start=0`, `realized_activity=1`, `risk_fraction=50/60`, `X=833.333… quote·hour`. Không gán PnL theo fraction 50/60. Phân rã PnL theo timestamps và authoritative valuation/posting increments; nếu coarse valuation không phân bổ được, `MIXED_OR_UNALLOCATED`, không tự nội suy economics.

Giữ outstanding financing/receipt/settlement risks dù flat trading; pending hedge không giảm actual filled delta. Phase RI-02/04/05 dùng Q121 telemetry; không suy exposure từ equity changes. Các phép decomposition mean dùng một binary basis duy nhất; nếu dùng continuous exposure model thì định nghĩa estimand riêng, không thay A_t bằng fraction rồi gọi active conditional return.

## 5.2 Regime sensitivity surface beyond discrete labels

Avoid a cliff created by threshold choice. Provide `state_response_curve` over continuous feature values (e.g. efficiency, ATR percentile, funding/basis, spread percentile) with predeclared quantile bins on dev, weighted means/tail/coverage, confidence. Freeze bin boundaries to compare OOS; report out-of-range novelty. Two-axis interaction plot e.g. trend efficiency × vol, carry × liquidity, direction × breadth. Require support for joint cells; otherwise use marginals or shrinkage. Never treat a label as exact reason for PnL.

For each state/feature bin, output paired contrasts vs reference:

\[
 \Delta \mu_{r|b}=\mu_r-\mu_b,
\quad \Delta c_{r|b}=c_r-c_b,
\quad \Delta \pi_{r|b}=\pi_r-\pi_b.
\]

Use same units and matched windows or role labels; state A and B nonconcurrent comparison is conditional association. Bootstrap entire time sequence/state vector; do not independent-shuffle cells. Report sign stability by time block/symbol, not merely one p-value. `significant` requires registered hypothesis and multiplicity control. No hard auto Long-only from plot.

## 5.3 Regime entry/exit transition event study

For confirmed transition A→B at causal time τ, store raw onset (if observed), detection/confirmation delay, earliest allowed order arrival and actual fill/parameter activation. Event-time windows [-h_pre,+h_post] relative to τ, **pre windows only descriptive**. Use net TWR increments on original clock. At horizon h: `G_{e,h}=∏_{τ< t≤τ+h}(1+r_t)−1`, same actual interval conventions; paired candidate-vs-anchor delta or relative growth with explicit definition. Show across episodes median/quantiles, sign consistency, exposure and fee changes; include excluded overlap/censored windows. For overlapping events, choose first non-overlap, cluster/resample blocks or report dependency; don't inflate effective N. Event study does not establish causality (market changes not randomized). Optional compare matched non-transition time/episode with similar pre-state and exposure; matching features available before origin, selection budget frozen. Test random/calendar trigger matched number and duration (causal schedules) to isolate timing effect.

Useful outputs:

- **Entry edge:** performance of campaigns initiated in r vs carrying prior inventory into r.
- **Transition drag:** net cost/shortfall and residual delta near state change; distinguish state classification delay vs fill/settlement delay.
- **Recovery profile:** time until previous HWM or campaign breakeven after shock; survival summary with right-censoring, not only recovered cases.
- **Opportunity decay:** forward outcomes for fixed candidate/anchor by age since state confirmation and since parameter activation; no retrospective switching.
- **Stress asymmetry:** performance during transitions into stress vs exit/recovery; compare worst global DD and cash/margin calls.

### 5.3.1 V1.1 — Recovery profile, event attrition và transition cost audit

`recovery_profile()` xác định cohort, start event (actual fill/peak/shock), target (net campaign breakeven, specified price reversion hoặc prior HWM), event clock, horizon H và denominator trước khi xem outcome. Target giá không mặc nhiên là economic recovery. Giữ `recovered`, `stop_or_liquidated`, `other_terminal`, `right_censored`, `missing` riêng. Closed loss là competing event nếu hỏi recovery trước exit; không censor như thể chắc chắn còn cơ hội hồi phục trong strategy. Giá hồi sau stop chỉ là market reference, không actual campaign recovery.

- Với đầy đủ follow-up H: empirical fraction recovered by H trên toàn cohort, terminal failures giữ denominator. Nếu incomplete follow-up, báo counts + simple lower/upper bounds (known recoveries/N, (known recoveries + still-possible censored)/N), hoặc registered survival/competing-risk estimator có assumptions; không lấy mean thời gian chỉ trên trades hồi phục làm expected recovery time chung.
- Kaplan–Meier chỉ phù hợp cho censoring assumptions đúng và target được định nghĩa; khi stop/liquidation là competing terminal risk, dùng cumulative incidence (optional estimator) hoặc discrete complete-followup/bounds. Không coi censoring informative là independent. `time_to_recovery` distribution và MAE/MFE từ actual continuous path; target/threshold/follow-up cố định; report episode/cluster support.
- `transition_cost_audit()` giữ pre-confirmation descriptive, confirmed/available/decision/arrival/fill/activation times; actual cash/fee/borrow/hedge/unwind components từ ledger. Opportunity cost do waiting, missed fill hoặc policy switch cần registered counterfactual benchmark; không đồng nhất với booked cash cost. So no-switch/incumbent vs switch bằng QuantBT trên common horizon. Không cộng double fees vào net. Causal transition detection không làm market transition thành randomized treatment.

Outputs: episode/campaign IDs, entry-state vs carried-risk, competing events, duration/coverage, MAE/MFE, component shortfall, actual vs planned delays, cost ledger refs, matched policy comparison hoặc `REPLAY_REQUIRED`.

## 5.4 Diagnostic recipes per alpha mechanism, not per filename

Strategy declares optional typed `AlphaMechanismProfile` and evidence producers. Multiple tags allowed. Defaults generic; adapt existing alpha source without altering logic. Example mapping to reported TA families is illustrative, not certification.

| Family / evidence | Regime dimensions worth inspect | Insights / outputs | Next experiment (not automatic action) |
|---|---|---|---|
| Trend following / HMA, PSAR, breakout | Direction, efficiency, volatility, transition, breadth | Whipsaw rate, entry lag, participation of long trend legs, favorable excursion captured (net realized vs MFE with positive denom), stop-gap losses, tail and turnover | Compare fixed params vs delayed/confirmed adaptive; alter trailing/exit only in new causal candidate, risk-matched |
| Mean reversion / VWAP, BB | Efficiency/chop proxy, trend direction, vol, range break, liquidity | Entry cohort recovery probability at horizon, time-to-revert, MAE/MFE, trend runaway and stop costs, reversion speed | Test stop/filter/size by condition; compare no-regime anchor, and leave-one-crash episode sensitivity |
| Sparse sniper / wick | Vol/shock, spread/depth, time-of-day, available-bar status | Opportunity count vs actual fills, no-trade duration, adverse excursion, stale quote/gap, PnL concentration and activation delays | Compare fixed calendar capital vs active-risk analysis; validate fill model; no upweight just because idle vol low |
| Grid / DCA / pyramiding | Range/efficiency, vol, prolonged trend, gaps, liquidity | Inventory build-up, active layers/campaign depth, fill/replacement costs, margin minima, time-to-flatten, rescue/add-on losses by age; distinguish level touches from fills | Re-execute inventory-aware grid width/sizing limits; coherent shock path, no forced reset at regime changes |
| Signal combine / portfolio factor | Breadth, dispersion, direction, vol, correlation | Factor exposure shifts, long/short and signal-component ablations, turnover, ranking stability, concentration, slot pressure | Joint candidate & factor controls, compare ensemble vs component under same capital and actual rebalancing |
| Funding/basis/calendar arb | Predicted/settled carry, funding divergence, basis term, liquidity, borrow/collateral stress | Carry entitlement vs hedge completion, basis MTM vs actual income, net carry after debt/fees, residual delta duration, margin and roll completion, hedge drift | State-specific risk/size/entry threshold sensitivity; independent legs vs native spread under correct data; never use final rate for decision |
| Receipt/debt hedge / cash & carry | Yield/peg ratio, debt availability, liquidity/withdrawal, FX, collateral | PnL drivers price/carry/depeg, obligation due clocks, solvency vs spendability, delta with liabilities, recovery after shock | Generic receipt & debt scenario, hedge after actual fill/reward, no synthetic yield adjusted price double count |
| Options/vol spread | IV/skew/term, realized vol, direction/gap, funding and liquidity | Greeks exposures, premium, hedging error, gamma/vega stress, expiry residual/settlement, risk-unit loss; model vs executable marks | Test delta hedge cadence/cost, expiry/roll policies with actual engine; theta not cashflow twice |
| Multi-venue/multi-leg execution | Basis/price dispersion, latency, book eligibility, gap, funding, collateral | Leg-by-leg completion, quote expiry, actual residual, shared margin vs prefunded partitions, capacity and terminal claims | Compare execution policies on identical intended package/constraints, sample observed book slices, no assumption of atomicity |

`mechanism_profile` never requires alpha to provide proprietary formula to core; typed optional events/labels + declared meanings sufficient for diagnostics. Alpha without opportunity tape still gets generic MTM/exposure analysis. If family not registered, no automatic routing/rejection.

### 5.4.1 V1.1 — Recipe contracts: đo được, test được, dẫn tới một experiment

Không hardcode theo ticker/tên file; một alpha có nhiều mechanism tags. `opportunity_funnel()` yêu cầu eligible opportunity IDs/definitions **biết tại decision** và actual intent→order→fill→campaign graph. Denominator là unique opportunities, mỗi stage có ID-level membership; order/fill counts và notional conversion là series khác, vì một opportunity có nhiều child orders. Tách attempted, accepted, any-fill, requested-volume completion, completed campaign theo deadline; cancellation/rejection/expiry/pending có reason. Không ép stage count giảm nếu đang đếm khác entity; canonical unique-opportunity funnel mới nested. Missing opportunity telemetry: chỉ báo order/fill statistics và `NOT_INSTRUMENTED`, không tính conversion tưởng tượng.

`inventory_risk_surface()` dùng actual layer/campaign definitions, inventory age, exposure-time, margin health/risk snapshots, regime features và conditional quantiles/tails. Layer count không phải count positions của netted account; lấy strategy bookkeeping liên kết actual fills. `MM/adjusted_equity`, `IM/NAV`, cash shortage... riêng và native profile; no formula riêng từ price changes. Không claim exact intrabar maxima từ hourly snapshots. Conditional result có occupied support, quantile counts, observed vs modeled risk. Heatmap màu thể hiện risk/units; 100% là breach chỉ khi profile định nghĩa đúng trigger.

`policy_ablation()` lập typed replay plan, hoặc consume existing study nếu manifest chứng minh cùng comparator. So A0 incumbent với A1 một intervention (entry/exit/sizing/hedge/order policy) hoặc preregistered factorial design. Dùng same opportunities khi exogenous, nhưng rerun actual strategy nếu fills/account thay đổi decisions. Không “giữ fills cố định” rồi claim execution improvement; fixed fill only kiểm accounting. Record changes, other factors held, start state, horizons, cost, risk constraints, all attempts và confirm role. Nếu data không đủ, trả `PLAN_ONLY` / `REPLAY_REQUIRED`. Counterfactual differences không nhất thiết nhận dạng causal market mechanism nếu selection/confounding chưa kiểm.

| Family | Mandatory quick/research outputs khi input có | Intervention/control tối thiểu đề xuất | Quyết định/hypothesis được phép |
|---|---|---|---|
| Trend / breakout | Entry lag theo defined opportunity, exposure-matched relative edge, whipsaw/turnover, MFE capture & transition loss | A0 vs exit-only change; A0 vs entry-only change; same risk policy, static comparator | `SIGNAL_DESIGN_REVIEW`, `COST_SENSITIVE`, `STATIC_ROBUST_CANDIDATE` theo evidence; không retune mọi trục chỉ vì Vol cao |
| Mean reversion | Recovery target/horizon, competing stop/liq, MAE/MFE, run-away tail theo state | Entry threshold vs stop/holding time; include all stopped and censored outcomes | Review stop/entry/risk; không chọn chỉ trades đã recover |
| Grid/DCA | Inventory/layer×state×margin, add-on/recovery, capital occupation và pending obligations | Grid spacing-only vs layer cap/size-only; actual path/margin stress | `RISK_OR_SIZING_REVIEW` hoặc geometry review, không reset inventory ở state switch |
| Sparse/sniper/reactive | Opportunity funnel, fill rate/time, activity vs calendar return, execution costs | Same signal policy vs order/latency model; actual feedback | `COST_SENSITIVE`/execution feasibility hoặc insufficient opportunity data |
| Signal combine / basket | Component/factor exposure, turnover, rank/slot pressure, per-state correlation | Leave-one-component-out policy rerun, matched capacity/capital | Redundancy vs distinct marginal role; APF review |
| Funding/basis/calendar | Economic opportunity (known carry/spread) vs execution feasibility, net carry, residual/time, roll, costs | Constant hedge/carry anchor vs hedge or roll policy; actual eligibility at events | Financing, hedge, execution hoặc parameter review; no final-rate lookahead |
| Receipt/debt hedge | Borrow-capacity/peg/yield states, liquidity/obligations and delta drift | Same debt/receipt lifecycle, risk/sizing or rehedge change | Risk/financing hypothesis; not BETH-specific |
| Options / volatility | IV/skew/term vs RV, Greeks, hedging error, premium/carry, expiry residual | Hedge cadence/roll policy vs incumbent with identical payoff and cost | Vol/hedge/execution hypothesis, not claim theta as extra cash |
| Triangular / cross-venue | Simultaneously executable quotes, fill/legging/residual and custody/settlement feasibility | Sequential vs best-effort/prefund; native atomic only under eligible profile | Capacity/route/leg-risk hypothesis, no theoretical cross-rate as executable profit |

Family output availability follows evidence level. Opportunity, MAE/MFE, fill completion, joint risk not invented from equity-only archive. For every recipe record `observed_pattern`, `competing_explanations`, `required_inputs`, `proposed_intervention`, `control`, `success_metric`, `risk_noninferiority`, `data_role`, `next_status`. Only hypotheses in valid scope; risk or parameter recommendations read-only, no implicit optimization.

### 5.4.2 V1.2 — Opportunity lifecycle, mẫu số và maturity

`OpportunityDefinition` là contract của producer chiến lược hoặc market-opportunity adapter được caller cung cấp. RI consume contract này qua existing evidence interface; không tự suy opportunity từ giao dịch đã thắng hoặc bắt alpha công bố công thức riêng. Producer thiếu telemetry vẫn được generic diagnostics theo §5.4.1. Mỗi definition phải khóa:

| Field group | Semantics bắt buộc |
|---|---|
| Identity | `definition_id/version`, scope/risk unit, economic mandate, source và policy dependency refs |
| Genesis / refresh | Điều kiện bắt đầu; observation nào chỉ cập nhật opportunity đang tồn tại; dedup theo source event key |
| Expiry / reopen | `valid_until` hoặc rule hết hạn biết tại decision; điều kiện kết thúc và tạo root mới; không chọn expiry theo future profitability |
| Quantity / route | Target unit, package ratios, route alternatives, definition của requested-volume completion; authority quy đổi per-leg quantity |
| Cohort / maturity | Origin, available key, deadline/horizon đã đăng ký, outcome-ready key, terminal/censor reason |
| Denominator | `ENVIRONMENT_ELIGIBLE` hoặc `POLICY_ELIGIBLE`; policy/filter version nếu mẫu số phụ thuộc chiến lược |

Một root opportunity có nhiều revisions, intents, orders và fills. Schema logical tối thiểu: `opportunity_root_id`, `revision`, `observed_at`, `available_at`, `valid_until`, `definition_ref`, `intent/package_refs`, `predecessor_ref` khi thật sự mở lại. Thay quote hoặc quantity trong cùng cơ hội không tự sinh thêm independent opportunity. Reopen cần rule cố định; root ID không được lấy từ một close outcome thuận lợi. Thay route sau partial fill giữ liên hệ tới root/package và phần nghĩa vụ đang tồn tại; không reset lịch sử để báo một package mới luôn complete.

`ENVIRONMENT_ELIGIBLE` chỉ hợp lệ khi universe được định nghĩa độc lập với policy đang so. `POLICY_ELIGIBLE` bao gồm signal/filter/risk/admission rules của chính policy; thay threshold có thể thay cả denominator. Với paired execution ablation, dùng cùng frozen external universe nếu có và ghi những opportunity từng arm bỏ qua. Khi entry/signal intervention thay universe, xuất intersection/source-only/target-only và các rates theo đúng mẫu số; không gọi rate tăng là execution improvement chỉ vì lọc bớt cơ hội khó.

Các rates có hai clocks: decision cohort và outcome maturity. Any-fill có thể quan sát sớm; completed-by-deadline chỉ được chấm khi đủ follow-up hoặc đã có terminal event theo contract. Pending chưa mature không được nhét vào completed denominator như failure, cũng không được loại âm thầm để tăng success rate. Report counts cho mature, pending, right-censored, missing và terminal, kèm deadline. Opportunity đã expired nhưng còn inventory/debt có thể terminal ở opportunity layer và vẫn open ở financial layer. Chỉ authority Q121 được xác nhận risk/obligations đã đóng.

**Nghiệm thu:** một root tồn tại qua 20 observations, có ba child orders và hai fills; tăng cadence hoặc replay duplicate observation không tăng root count. Test refresh, expiry/reopen, partial-route replacement, immature outcome và filter ablation đổi universe. Không yêu cầu cadence invariance giữa hai data resolutions nếu resolution thấp thật sự không quan sát được genesis/expiry; trường hợp đó phải hiện coverage/definition limitation. Root count không được quảng bá như independent statistical sample size.

### 5.4.3 V1.2 — Bridge từ opportunity tới actual economics của arb

Mở rộng `explain_alpha_by_regime` và `transition_cost_audit` bằng một joined evidence view, tái dùng Q121 intent/package/ledger IDs [L02, Ch10/15/17/39]. Bridge khóa cùng root/package, origin, target size, deadline, numeraire và comparator:

| Lớp | Evidence và câu hỏi |
|---|---|
| Decision opportunity | Spread/carry forecast biết tại decision, quote/mark basis, borrow/rate assumptions; đây là opportunity estimate, chưa phải income |
| Arrival feasibility | Quotes/books/capacity thực sự eligible khi commands tới, deadline, credit/borrow/collateral; displayed depth không tự là guaranteed fill |
| Execution realization | Actual fills mỗi chân, remaining quantities, amend/cancel/expiry, hedge/unwind, residual risk-time và quote-age |
| Financial outcome | Authoritative price MTM, recognized carry/financing, fees, cash settlements, FX và remaining obligations tại horizon |
| Reference difference | Incumbent/no-trade/constant-hedge hoặc registered policy comparator có cùng scope; phần giải thích được và residual |

Mỗi row giữ `price_basis`, `quantity_basis`, `risk_unit`, `state_key`, `profile_id`, native/reporting currency và source refs. Completion theo ratio/contract của package; không lấy min các số lượng khác đơn vị làm fill ratio. Actual exposure và projected/pending exposure giữ riêng. Exogenous market context có thể dùng chung cho các arms, còn account/strategy state phải lấy từ arm thật.

Có thể lập waterfall của recognized financial components khi chúng mutually exclusive và reconcile về actual PnL. Các chênh lệch decision quote→arrival→fill chỉ additive khi đã có benchmark/decomposition contract thống nhất quantity, valuation horizon và cashflow basis. Một quote edge ước tính trên target size không được trừ trực tiếp khỏi realized PnL trên partial size rồi gán hết residual thành slippage. Nếu thiếu decomposition contract, trả các panels cạnh nhau, `UNALLOCATED_OR_MODELLED_DIFFERENCE` cùng nguyên nhân; không tự phát minh counterfactual.

Question templates dẫn tới experiment: opportunity estimate sai hoặc không đủ support; financing khiến net carry yếu; arrival delay làm mất quote; leg completion kém; residual hedge/unwind đắt; hoặc khác valuation/settlement basis. Template chỉ là hypothesis khi chưa có controlled replay. Recorded-fill replay xác minh financial postings; đổi execution policy cần actual strategy/evaluator replay theo §5.4.1 nếu feedback thay decisions.

**Nghiệm thu:** positive apparent spread nhưng một chân expired, chân còn lại phải unwind; report giữ theoretical opportunity, arrival evidence, actual residual và loss. Một control có cùng terminal PnL nhưng cost/carry drivers khác phải cho attribution khác. Actual fills đã ghi nhận không rollback để làm bridge đẹp.

### 5.4.4 V1.2 — Toàn bộ origin outcomes; recognition và settlement

Completed-only efficiency là một conditional view. Luôn nối nó với roster toàn bộ eligible origins theo definition/deadline: no attempt, rejected, no fill, partial, complete, failed/unwound, pending hoặc missing. No-fill không tự là lost profit; booked economics chỉ từ facts, opportunity cost cần comparator. Khi nhiều opportunities gộp vào một campaign hoặc nhiều campaigns chia một opportunity, allocation/matching policy phải có owner và tránh double count; không ép quan hệ 1–1.

Tổng economic outcome ở common horizon phải giữ open MTM, realized legs, recognized carry/fees và remaining liabilities theo authority. Unwound loss vẫn là outcome của original origin; package incomplete không được rơi khỏi full-policy comparison. Closed-package PF và success rate có population riêng, không thay account outcome. Risk-neutral về delta chưa đồng nghĩa mọi debt/settlement obligations đã terminal.

Recognition và settlement có hai axes attribution. Với một accrued receivable A và cash C, nếu recognized income x không có FX/revaluation/cost khác:

\[
\Delta A_{\text{recognition}}=x,\quad
\Delta \Pi_{\text{recognition}}=x;\qquad
\Delta A_{\text{settlement}}=-x,\quad
\Delta C_{\text{settlement}}=x,\quad
\Delta \Pi_{\text{settlement}}=0.
\]

Đây là conservation fixture cho profile có accrual như đã mô tả; thực tế thời điểm recognition, sign, payable, FX và remeasurement do product/ledger contract quyết định. Ví dụ income được recognized ở state A, cash nhận ở state B: economic-income table gán một lần ở A, cash/liquidity table hiện receipt ở B. Hai tables không cộng thành tổng PnL. Với profile chỉ recognize lúc settlement thì theo chính contract đó; RI không đổi accounting policy.

**Nghiệm thu:** entitlement/recognition ở A và settlement ở B; principal/debt repayment không thành income; FX revaluation nếu có được gán riêng. Fixture completed packages lời nhưng failed/unwound origins lỗ phải cho full-origin result giữ loss, terminal deficit và maturity counts. Hệ thống được phép kết luận completed execution hiệu quả trong cohort đó đồng thời toàn bộ policy bất lợi.

## 5.5 Diagnostics → action catalogue (the main user-facing output)

| Observed evidence | Advice / hypothesis | What must validate next |
|---|---|---|
| Low PnL in a state but little active risk, low opportunities | `LOW_OPPORTUNITY_OR_LOW_ACTIVITY` | Opportunity tape or matched activity/participation; not classify as edge failure |
| Gross edge positive, net weak with higher turnover/impact | `COST_SENSITIVE` | Same signal/policy and alternate execution/cost profiles; no artificial fee rebate |
| Strong positive profit concentration + negative carry/tails elsewhere | `SPECIALIZATION_CANDIDATE` | Other episodes, holdout, APF marginal test with same cash/risk controls |
| High exposure, poor realized efficiency or tail near regime transition | `RISK_OR_SIZING_REVIEW` | Actual risk-matched sizing/hedge controls, stress replay; not automatically reduce exposure |
| Large local parameter sensitivity, boundary/duplicate probes | `SEARCH_GEOMETRY_REVIEW` | Expand feasible domain only within economic constraints; independent local probes |
| Basin separation but no prospective relative advantage | `CONDITIONAL_DIFFERENCE_ONLY` | Forward transfer/selector experiment; don't activate WFO because centroid moved |
| Static robust candidate stable across development and forward tests | `STATIC_ROBUST_CANDIDATE` | Compare Mode5 vs causal Mode4 on common future paths; freeze static params before evaluation |
| Adaptive relative advantage exceeds costs and support | `ADAPTIVE_CANDIDATE_FOR_REVIEW` | Registered causal WFO/conditional policy confirmed separately; no production activation |
| Shared-risk/diversification concerns despite good standalone | `APF_REVIEW` | Candidate insertion and joint replay, capacity/collateral controls |
| Financial invalidity or weak sample | `NOT_EVALUABLE` / `INSUFFICIENT_EVIDENCE` | Concrete missing input/test, not score0 |

Advice record: `hypothesis_id`, alpha/params/run/baseline, state scope/clock/role, observations with sample+CI, primary metric and economic threshold, competing explanations, allowed vs forbidden inference, recommended controlled experiment and data requirement, owner review. Evidence IDs link to tables/plots and immutable rows. No LLM guess necessary for numeric recommendation. Optional narrative generator consumes structured evidence, cannot write trade/allocator decisions, cannot override status. For conflicting evidence show multiple hypotheses, not forced single label. Distinguish **what to try next** from **what has passed**.

---

<a id="s06"></a>
# 6. Parameter–Regime coupling: mở rộng geometry hiện có thành một panel có thể audit

## 6.1 Canonical panel design

RFC U[θ,r] nên là **derived slice** của sparse long-form table, not only dense matrix. Reuse Mode 5 guide Ch4 (candidate × environment × metrics) and existing `AlphaDiagnostics` geometry. Record:

```text
study_id / study_revision / alpha_version / economic_contract / run_key
candidate_id / canonical parameter digest / active schema mask
fold_id / evaluation_origin / data_role / interval / episode_id
axis_id / scope_id / state_id / label_role / vintage_id
metric_id / units / estimator_version / utility_channel
value / support / sample_coverage / valid_status / reasons
actual path artifact refs / selection vs evaluation / probe design id
```

Panel dimensions: candidate θ × state r × fold/episode e × alpha context c (symbol, TF, profile, costs) × metric. Store one authoritative run result per θ/context/path; group statistics over same path, not rerun every regime independently. Slices from continuous candidate evaluation (state persists) vs separate reset environments must be labelled differently. No stitching disjoint market bars into fictitious price path. Same candidate universe, same evaluation time/state tape, same cost/risk/fill semantics for comparable cells. Candidate-specific liquidation may end path; preserve bankruptcy and use defined terminal conventions, not compare winners on shorter surviving sample. Distinguish missing invalid from valid zero/loss. Preserve failed trials and references; no full-panel score from pruned partial path unless contract supports and labels appropriately.

### Parameter design

Use schema-aware typed domains (continuous linear/log, integer feasible steps, ordinal, categorical, conditional activation, joint constraints). Use common feasible bank for each regime on same cohort: independent Sobol/QMC or registered grid/probes. Adaptive Optuna/TPE trial density is search behavior, not measure of basin volume. Reuse existing sampler and geometry, additional independent design points only for coverage. Hash deduplicated canonical active parameters (inactive values don't inflate trials). Record actual tried choices and design weights. If comparing across different alpha symbols/TF, use common parameter schema and meaning; no centroids across unrelated families. Coarse exploratory panel can guide refinement **within dev**; freeze candidate bank, coverage/metric roles before confirmation. Budget not fixed universal 2–3 params; screen coupled directions, preserve important exit/entry interactions.

## 6.2 Utilities and support; no new universal fitness score

Keep existing `MetricContract`/selector registry and channels. Example development research utility per period `u_t=r_t−λ L_t` with loss/risk term in same units (or mean−λ variance where λ has compatible units); full path risk constraints separately. Use primary net simple return or already approved utility, not mix raw Sharpe points, monetary PnL and maxDD percent. Define utility per environment aggregation and conditional support. PSR/DSR optional evidence diagnostics with estimator assumptions and trial dependence; not direct economic PnL. DSR motivation is selection bias and nonnormality [S05], not license to test thousands of correlated candidates then trust adjusted number. Reuse existing Mode 5 PSR/local/floor/Pareto implementation rather than copying formulas into new registry. `environment_lower_tail_v2`, `unified_same_channel_v1`, `pareto_chebyshev_v1` are reported identifiers in RFC: validate actual names, metric channels, capability before binding.

For common U[θ,r], predeclared state weights q_r sum1 (duration/equal-state/mandate explicit) and fixed reference range:

\[
 \bar U_q(\theta)=\sum_rq_rU_{\theta r},\quad
 F(\theta)=\min_r U_{\theta r},\quad
 R(\theta)=\max_r[b_r-U_{\theta r}].
\]

b_r reference best from frozen development panel, with incumbent/cash control when eligible. `min` floor and minimax regret are different objectives. A lower-tail weighted mean `LTM_α` integrates the lowest α mass (fractional last cell); quantile alone not tail mean. Reuse Mode 5 §5.4. Do not drop invalid regime from candidate-specific worst floor; define common required regimes, mark unavailable candidates/coverage and fallback; allow declared nonapplicable strata separate from low sample. A mandate may require floor≥0, but not every specialized alpha must be positive in every state. A static robust candidate may benefit from specialization with good portfolio complement; APF decides relative to portfolio, not universal regime floor.

## 6.3 Interaction strength and rank reversals: is parameter response regime dependent?

Beyond RDI (profit concentration), use a **balanced-panel interaction decomposition**. For common complete θ bank and r cells, weights a_θ (design normalized) and q_r fixed. With U same channel, define grand mean μ, row mean μ_θ=ΣqU, column mean μ_r=ΣaU. Residual:

\[
 I_{\theta r}=U_{\theta r}-\mu_\theta-\mu_r+\mu,
 \quad S_I=\sum_{\theta,r} a_\theta q_r I_{\theta r}^2.
\]

Weighted population total dispersion `S_T=Σ a q (U−μ)^2`; `S_I/S_T` ∈[0,1] under product weights complete matrix, denominator positive. Also `S_param=Σa(μθ−μ)^2`, `S_state=Σq(μr−μ)^2`, `S_T=S_param+S_state+S_I`. This distinguishes state-wide difficulty (column effect) from changes in relative parameter quality (interaction). **Descriptive variance decomposition, not independent ANOVA p-values**; rows share returns and folds. On missing cells do not fill 0; use fixed complete subset with loss-of-coverage report or explicit statistical model separately. Confidence via joint time-block/resampled paired candidate panel (when raw data/support permits), not independent cell bootstrap. Normalize by common dev scale if utilities differ; never combine across metrics without contract.

`rank_transfer`: Spearman/Kendall of U across state or episode pairs on common admissible θ set, tie handling explicit. Pairwise reversal fraction over pairs with meaningful gaps beyond tolerance τ in both regimes: `count[(U_i,a−U_j,a)(U_i,b−U_j,b)<0]/count[eligible pairs]`; ties/low materiality excluded from denominator with counts. High interaction but same ranks can mean amplitude changes not optimizer need; low rank correlation due to noise, sparse cells or many tied parameters. Report bootstrap/sign stability across episodes rather than assert rank reversal proves forecast.

**Toy:** state A utility (0.10,0.05), B (−0.10,−0.15) -> θ1 outranks θ2 both, interaction=0 despite state performance reversal. If B=(−0.15,−0.10), ranks reverse; interaction>0. Both facts descriptive, not time edge.

## 6.4 Robust basin overlap and geometry

Define good-set using both absolute economics/mandate and near-best tolerance on *same reference bank*:

\[
 B_r=\{\theta: valid(\theta,r),\ U_{\theta r}\ge b_r-\epsilon_r,\ \text{risk/support gates pass}\}.
\]

Top20% may be additional relative rank view, not main criterion (all candidates can lose). τ/epsilon are in utility units or normalized common dev scale. Show `basin_mass_r=Σ a_i1[θ_i∈B_r]` on reference design, not estimator of continuous probability from optimizer draws. Weighted Jaccard:

\[
 J_{ab}=\frac{\sum_i a_i1[i\in B_a\cap B_b]}{\sum_i a_i1[i\in B_a\cup B_b]}.
\]

Both sets empty -> undefined `NO_ADMISSIBLE_BASIN`, not 1. State-dependent eligibility and missing support must be disclosed on common domain; report both overlap and coverage. Robust core intersection across valid required states may be empty; this is a diagnostic, not Mode4 proof. `stable_mass`, worst-state overlap, local connected components using schema distances and neighbor graph. Ensure multiple basins not averaged into valley. Median/medoid chosen after local tests; centroid only for meaningful same active continuous subspace and within basin; categorical/conditional use schema distance and medoid/matched cluster centers. Normalize log-scale and mixed types using predeclared schema weights; drift average pairwise center distance only common geometry. Report distribution of pairwise distances, multi-modal split, within-basin diameter, inter-basin vs within ratio. Compare across bootstrap/vintages with label mapping, no false movement from model state permutation.

### Boundary and local sensitivity

Near boundary fraction `min(z_j,1−z_j)≤m` for normalized continuous param (m=0.05 illustrative), categorical no arbitrary edge, integer feasible neighbors. Distinguish economic hard constraint, search truncation, monotonic surface and narrow peak. **No automatic boundary penalty**. Probe along feasible ± directions, categorical switches, joint economically coupled dimensions. For each neighbor with actual evaluation, `drop = U(center)−U(neighbor)`; report max positive drop, lower-tail neighbor utility, feasible radius, directional sensitivity. Independent schema probes required even if covariance cloud singular (Mode 5 §5.5 covariance blind spot). No claim infinite neighborhood bound; actual probes only. Expand search only if allowed by semantics, declare new study revision, same budget comparisons and new confirmation; no automatic search expansion after seeing holdout. If optional local penalty in objective, register same utility units and ablation against no penalty.

## 6.5 Deeper insight: parameter effects / sensitivity conditional on state

Provide `conditional_sensitivity` with model-free matched coordinate perturbations when available; e.g. derivative estimate `(U(θ+h e_j,r)−U(θ−h e_j,r))/(2h)` in normalized coordinate, explicit one-sided near boundary. For categorical use paired contrasts. `cross_diff` for pair of feasible dimensions: `U++−U+−−U−++U−−` divided by `4h_j h_k` for smooth numeric local approximation; don't claim true Hessian on discrete/noisy objective. Compare direction/sign and magnitude across r. For global optional sensitivity use independent registered factorial/Sobol-like design with its assumptions, or holdout surrogate validated against actual evaluations; conditional constrained space makes naive independent Sobol indices invalid. Report main/group/interaction and uncertainty, don't delete parameters solely from one low sensitivity snapshot. Distinguish performance sensitivity from execution mechanism (changes activity, leverage, trade frequency, cost or risk). Parameter-to-activity map helps see a high utility caused by barely trading vs a robust trading rule. 2D plots fix other params or show explicit aggregation/support and conditional masks; no interpolation across untested invalid regions as observed values.

## 6.6 Candidate output objects

`ParameterRegimeReport` contains underlying panel reference, metric schema, occupancy and support, condition means/floors/LTM/regret, within/between/interaction, rank reversal matrix, basin membership/weighted overlap, geometry/directional probes, per-state risk/behavior, episode-level stability and `next_hypotheses`. `RegimeChannelAdapter` exposes only allowed development environments to existing selector registry; it cannot read holdout or call a new standalone optimizer. It handles mixed scopes, overlap, missing support and exact candidate IDs; `select` returns ranked shortlist and reasons, not auto live params. A selector consuming the panel must freeze utility channel, bank/reference, environment weights, support and candidate evaluation roles. Existing selectors may consume only supported fields; no fallback to all-sample utility silently.

---

## 6.7 V1.1 — Adaptive Opportunity Gap & parameter transfer/interventions

On a frozen common feasible candidate bank Θ and exclusive state weights q (registered on dev or explicitly retrospective), all cells U in **the same scalar channel**, same sample/units/constraints, define

\[
 G_{\mathrm{oracle}}=\sum_r q_r\max_{\theta\in\Theta}U_{\theta r}
 -\max_{\theta\in\Theta}\sum_r q_r U_{\theta r}.
\]

`G_oracle≥0` under these prerequisites because max-of-sum ≤ sum-of-max; it is a mathematical gap of the chosen utility panel, not necessarily feasible or even a PnL bound for actual adaptive paths. If U is conditional Sharpe, PF, or another nonlinear metric, weighted U is **only a declared scalar ranking objective**, not portfolio Sharpe/PF/return. Do not subtract bps from Sharpe; for economic switch value use comparable net return/PnL or a registered cost-sensitive utility and actual policy replay. Missing/unfeasible cells cannot default to zero or omit candidate-specific bad regimes. Use common complete admissible domain, report excluded mass/coverage; if no adequate domain, `INSUFFICIENT_SUPPORT`. State-specific feasibility needs a separately labelled extended opportunity calculation; compare fixed candidate domain fairly.

Example equal weights: θ1 (10%,2%), θ2 (8%,4%), θ3 (9%,3%); all static weighted means6%, oracle 7%, gap1pp in return-like utility. Hindsight knows future cells; no deployment claim. On additive panel θ1 dominates each state -> gap0. A small/uncertain gap reduces priority of adaptive experiment, not proof that all adaptive methods useless. A large gap justifies checking forecastable relative advantage, switch costs, migration, risk and timing. Avoid selecting recipe/threshold from confirm outcomes. Bootstrap common joint time blocks when evidence supports it; uncertainty in hindsight max includes selection bias, not conventional CI from treating independent θ rows.

`parameter_transfer_audit()` reports source→target symbol/timeframe/episode/window with same parameter semantics/schema, active mask, comparable objective and normalized units. E.g. ATR multiplier may have same semantic dimension across timeframes, lookback of 24 bars does not mean same elapsed duration. If mapping changes units/horizons, declare explicit transform and new candidate identity. No compare raw numeric parameter distances across incompatible schemas. Use common supported bank and relative anchor deltas, rank stability, top-set overlap, transfer regret (hindsight) and cost/risk validity. Cross-symbol transfer can be descriptive on same historical dates; only held-out contexts with frozen choices support prospective claim. Group same market episode/shared origin, avoid counting correlated assets as independent replicas.

Conditional intervention probe: separate entry axes, exit axes, sizing/hedge or execution axes via typed schema tags; keep other active dimensions fixed at feasible anchor, run local perturbations and relevant pair interactions; boundary probe if domain allows. Pair perturbation Δij=U(θ+δi+δj)−U(θ+δi)−U(θ+δj)+U(θ) on same contract and valid feasible points. Discrete categories use contrast not derivative. Avoid changing inactive parameter or generating invalid combination. Probe new configs on dev only, retain all attempts. Stable entry with exit×vol interaction -> hypothesis for exit-only intervention, not automatic rule; policy_ablation + forward confirmation needed. Existing geometry/Mode5 utilities reused; no independent optimizer.

Outputs: `adaptive_gap`, common-bank coverage and winning-candidate IDs by state, static anchor, gap uncertainty/units and claim role; `parameter_transfer_table`, probe plan/result refs and potential specific axis to study. Screening gap must not block a different predeclared valid research hypothesis solely on one sample.

## 6.8 V1.2 — Oracle gap, partition refinement và kiểm tra ngoài mẫu

Giữ nguyên §6.7, nhưng mọi gap phải kèm partition/bank/sample/reference identities. Khi U là **arithmetic mean của cùng additive outcomes**, cùng complete candidate bank, cùng rows và trọng số occupancy nhất quán, một refinement chia state r thành các substate s thỏa:

\[
q_rU_{\theta r}=\sum_{s\subset r}q_sU_{\theta s},
\qquad
q_r\max_\theta U_{\theta r}
\le\sum_{s\subset r}q_s\max_\theta U_{\theta s}.
\]

Static whole-sample mean không đổi, nên \(G_{\mathrm{fine}}\ge G_{\mathrm{coarse}}\). Đây là hệ quả của hindsight freedom. Nó không áp dụng tự động cho conditional Sharpe/PF, sample bị thay đổi, filters khác hoặc q không nhất quán. Không viết “thêm candidates luôn tăng gap”: candidate mới thống trị mọi state có thể làm gap về 0.

Toy equal-weight states: θ1=(+1%,−1%), θ2=(−1%,+1%). Gộp hai states: cả hai mean 0 và gap 0; tách ra: oracle 1%, static 0, gap 1 pp. Các realized cells này có thể xuất hiện vì noise dù true relative utilities bằng nhau. Gap lớn hơn sau chia bins không tự là taxonomy tốt hơn hay lý do chạy adaptive.

Bổ sung output/plan:

| Thành phần | Nội dung |
|---|---|
| In-sample gap | Giá trị §6.7, complexity của partition, support/mass từng cell và common bank |
| Refinement comparison | Parent/child partition mapping, xác nhận cùng rows/utility/q; ghi trường hợp theorem không áp dụng |
| Registered null | Generator có known no-relative-response, dependence/cross-candidate covariance và search budget đã freeze; alternative null chỉ khi joint resampling có assumptions hợp lệ |
| Cross-fitted comparison | Chọn winners trên train, khóa choices rồi đánh giá trên later outer observations |
| Procedure uncertainty | Phân biệt conditional-on-frozen-choices với full nested refit/selection; giữ paired market blocks |

Ở đây \((-k)\) là permitted chronological training trước origin của block \(k\), không phải mọi folds khác \(k\); mọi target phải matured trước cutoff.

Trong outer block k, dùng training-only choices \(\hat\theta_{r}^{(-k)}\), \(\hat\theta_{\mathrm{static}}^{(-k)}\), và same eligible evaluation cohort để tính:

\[
G_{\mathrm{cf},k}
=\sum_r q_{r,k}^{eval}
\left[
U_{\hat\theta_r^{(-k)},r,k}^{eval}
-U_{\hat\theta_{\mathrm{static}}^{(-k)},r,k}^{eval}
\right].
\]

q trong công thức này mô tả evaluation cohort sau khi choices đã khóa; không được quay lại thành selection weights trước origin. Candidate bank, tie-break, unknown-state fallback, target horizon và aggregation across blocks được freeze. \(G_{\mathrm{cf}}\) có thể âm. Không clip 0 hoặc áp theorem nonnegative của in-sample oracle vào nó.

Nếu r được xác định hồi tố trong evaluation, \(G_{\mathrm{cf}}\) vẫn chỉ là held-out conditional-selection diagnostic: source-state rule chưa chắc biết trước lúc trade. Nếu state quyết định đã causal, kết quả này cũng chưa bao gồm đầy đủ position migration, costs hay account feedback trừ khi actual policy replay cung cấp chúng. Kết luận deployable value tiếp tục dùng §7.2.1/7.4, không cộng các favorable conditional slices thành một account.

**Acceptance:** refined-null taxonomy không tự promote adaptive; all-state dominant candidate cho gap 0; thêm dominant candidate có thể giảm gap; train winners gặp rank reversal ở test có cross-fitted gap âm; ties/unknown/missing cells giữ policy đã freeze. Statistical false-positive/power checks dùng repeated registered seeds và paired full pipeline, không lấy một toy identity làm empirical efficacy. Link RI-06/07/12 và PAR/FWD/V11 controls hiện có.

<a id="s07"></a>
# 7. Nối Mode 4 / Mode 5 bằng forward evidence, không chỉ U[θ,r]

## 7.1 Bốn câu hỏi, bốn claim khác nhau

| Claim | Evidence cần |
|---|---|
| `DESCRIPTIVE` | States/episodes có khác biệt outcomes, behavior hoặc landscape trên completed data |
| `PREDICTIVE_RELATIVE_RESPONSE` | Known state/features ở origin dự báo được relative utility của candidate vs anchor trong future horizon sau latency, vượt no-state/persistence/feature baselines |
| `SELECTION_VALUE` | Cùng schedule/bank/budget, selector có context cải thiện net forward outcome vs same no-context selector |
| `TIMING_VALUE` | Cùng selector/bank/budget, causal transition schedule tốt hơn fixed calendar/matched randomized schedule sau actual migration/cost |

Policy value tổng hợp cần continuous actual replay. State label accuracy, lower floor, interaction, rank drift, historical profitability không tự prove predictive response. Earlier Regime Lab archive has failed validity and no support for some reported subclaims; do not repeat that trial as proof. Separate calibration vs confirmation; if confirmation informs any rule, mark new development and require new forward evidence.

## 7.2 Forward transfer matrix: tương lai mới là cái cần đánh giá

At origin o (decision key/time), available `F_o` includes only data/outcomes mature by o, current model vintage, incumbent, approved candidate bank. For each θ choose using development labels and previous evaluable windows; store selected θ before future data. Define fixed horizon H in elapsed/calendar decision time, actual activation at `a(o)` >= information/model/indicator ready + eligible execution phase. Evaluate hypothetical frozen θ and anchor using same start-state/cost/risk contract for scoring when possible; continuous deployment separately. Do not change H after seeing regime end. Label target maturity `m(o)` includes end of evaluation plus valuation/publication delay. Overlapping targets require purging interval overlap and embargo appropriate to estimator/label horizon; do not assume one bar gap. Train labels eligible only `m(o) <= cutoff` under explicit phase. No backdated parameter first selection; prestart incumbent or wait flat per mandate, keep obligations.

Matrix `Transfer(a,b)` meaning needs explicit axes: train/source state a known when selecting, future realized descriptive state b (or future window type) evaluation, and score of chosen θ vs common anchor. A row picked by future b cannot be tradable policy; oracle comparator is upper-bound on restricted hindsight candidate set **only** under comparable outcomes, not feasible PnL guarantee. Also store rank stability and regret `U_best_frozen_reference − U_chosen` on future matched cohort labelled hindsight regret if benchmark uses future realized outcomes. Separate terminal/failure from censored data. Report forward transfer by age, horizon, source regime, target regime, episodes and costs, no cross-sample confounds.

### 7.2.1 V1.1 — Hai estimands về activation và grouped origins

Không lấy challenger hoạt động từ ngày5–30 so với baseline từ ngày1–30 rồi gọi adaptive advantage. Freeze origin `o`, outer end `o+H`, policy/compute budgets, information set, and execution/migration constraints. Hai kết quả riêng:

| Estimand | Common start / horizon | Evidence |
|---|---|---|
| `CONDITIONAL_PARAMETER_QUALITY` | Cùng admissible activation a*, same opening state, same remaining horizon (hoặc registered fixed horizon sau a*) | Frozen candidate vs anchor; không tính wait benefit/cost ở trước a*; activation choice/censor rules không chọn hậu nghiệm theo outcome |
| `ACTUAL_POLICY_VALUE` | Cùng origin o, common end o+H và opening account | Rerun full policies: incumbent/wait-flat during computation, actual orders/fees/debt, migration, delayed activation, risk & missed opportunity; included failures |

Conditional comparison có thể dùng controlled counterfactual cloned state nếu có valid checkpoint/initialization; không tạo state giả từ later candidate's PnL. Nếu actual policies có different positions at activation, không force equal mid-run states trong full comparison. Label maturity includes actual eval end + availability, training role strict. Candidate/anchor value computed with same economic and metric contract; not compare incompatible sample lengths. If one policy cannot activate, its specified wait/incumbent/failure result counts in full horizon; not remove bad origins. Cash return under declared policy, not automatically zero.

Origin grouping: `origin_group_id` includes all θ/candidates, branches/arms and target windows sharing decision origin; assign groups to train/validation/test, never split by candidate row. Purge entire affected groups whose target/evidence interval overlaps evaluation or matures after fit cutoff; embargo per actual interval dependence and protocol. Same market shock across origins/contexts remains correlated, so use paired block/cluster resampling and nested chronological fitting when needed. Store actual `fit_ready_at`, `activation_at`, delays, omitted/failed groups, model/param vintage. Early data from future corrected vintage invalid. Freeze before confirm; prefix tests across cold/warm caches and refitting.

## 7.3 Response target: relative advantage, not fit residual confused with feature

For each matured origin/candidate θ with predeclared anchor a_o, compute

\[
 Y_{o,\theta}=U_{o,H}^{future}(\theta)-U_{o,H}^{future}(a_o).
\]

Units e.g. net return over H on equal scope, not compare Sharpe difference with bps transaction cost. U can include registered risk utility; if costs already included, don't subtract same costs again. Fit response using x_o available at origin (filtered probs, continuous states, state age, recent *matured* parameter-response observations, candidate descriptors). Use actual x_o in similarity/kernel weights; never squared residual from target substitute for context. Sparse/shrink estimator example for relative return:

\[
 \widehat\Delta_{\theta,r}=\frac{n^{eff}_r}{n^{eff}_r+\kappa}\bar Y_{\theta,r}
 +\frac{\kappa}{n^{eff}_r+\kappa}\bar Y_{\theta,prior}.
\]

`n_eff` declared support weight/regularization heuristic (not effective independence if overlap); κ trained/frozen on dev. Unknown/novel state -> prior/incumbent. Use p(r|F_o) through the response estimator declared in §7.3.2, with consistent target, eligible fit and separate economic validation. Calibrated state probabilities alone do not turn fractional attribution means into latent conditional-response estimates; label model risk. Alternatively regression/ridge/nearest neighbor across feature context with PIT training; nested validation. Required baseline no state (global prior), recent performance/decay, price+vol only; optional richer context ablation. State-only model may add nothing. Don't impose regime learning in every alpha's sampler. Preserve prediction, actual mature outcome, uncertainty, coverage, missed/no-supported decisions, attempts vs switches. Zero-switch outcome may be valid after actual eligibility/attempt checks; not silent-disabled observer. No positive claim if model never executed intended arm.

Optional decision gate (advisory then opt-in policy): choose challenger only if lower confidence/robust bound of incremental economic benefit minus **incremental transition cost not included in U** exceeds registered materiality δ and risk constraints pass. Cost includes close/reopen, fees, slippage, funding/borrow, migration, uncertainty, opportunity cost where applicable. `KEEP_INCUMBENT`, `WAIT`, `INSUFFICIENT_SUPPORT`, `NOVEL_STATE`, `CANDIDATE_READY` explicit. No switch based only on sign of mean estimated edge. Backtest model compute latency and constraints; no future schedule derived from realized next episode length. Causal parameter migration specify apply on next flat/campaign boundary, immediate supported replan or delayed; no free reset or orphan orders/debt. Mode4 continuous deployment path must use real fills/state; selection scoring may use reset windows if defined, not stitched into fund NAV.

### 7.3.1 V1.1 — Response-first, not regime-classification-first

Current continuous context can predict future relative candidate utility without predicting the future market label. Keep `x_o` known at origin and `Y_{o,θ}=U^{future}_{o,H}(θ)−U^{future}_{o,H}(a_o)` on a matched comparison contract; no requirement to predict `g_{o+H}`. If a model forecasts state probabilities, classification/log-loss/calibration is a separate auxiliary claim. Test whether state features improve **relative ranking or actual net policy value** versus no-context/past-performance/price-vol controls on outer origins. Accurate future state classification with invariant parameter ranking can yield zero adaptive value. Conversely origin features may predict relative advantage even if future regime labels are unpredictable. Do not gate response research on HMM/classification accuracy; use transparent features and optional external model adapters. Matured relative target computed by authoritative QuantBT, not future-state conditional means fed to model before time. §7.5 support/uncertainty/materiality still applies.

### 7.3.2 V1.2 — Soft attribution và economic-response estimators có semantics riêng

Weighted mean từ soft memberships ở §4.2 là fractional descriptive construction. Câu “mix expected relative advantage bằng calibrated p(r|F)” trong §7.3 chỉ hợp lệ khi **economic-response estimator cũng có semantics phù hợp**; calibration của state probability tự nó chưa đủ.

Counterexample: \(p\in\{0.2,0.8\}\) với equal mass, \(S\mid p\sim Bernoulli(p)\), \(Y=S\). Khi đó \(E[Y\mid p]=p\), nhưng soft-assigned means là:

\[
\mu_1^{soft}=\frac{E[pY]}{E[p]}
=\frac{E[p^2]}{E[p]}=0.68,\qquad
\mu_0^{soft}=\frac{E[(1-p)Y]}{E[1-p]}=0.32.
\]

Tại p=0.8, naive mix \(0.8(0.68)+0.2(0.32)=0.608\), khác conditional mean đúng 0.8. Đồng thời fractional attribution vẫn bảo toàn mean: \(0.5(0.68)+0.5(0.32)=0.5=E[Y]\). Bởi vậy conservation test pass không certify forecast. Y ở đây là synthetic binary outcome; phép tính không đại diện return của alpha thật.

Đăng ký **estimator_semantics** qua existing registry/plan:

| Semantics logical | Được phép | Điều kiện |
|---|---|---|
| FRACTIONAL_ATTRIBUTION | Weighted moments, conservation, descriptive reports | Normalized memberships, common cohort, provenance |
| DIRECT_CONDITIONAL_RESPONSE | Ước lượng \(E[Y_{o,\theta}\mid X_o,\theta]\), ranking/value prediction | Matured targets, train-only fitting, outer validation, registered model/loss |
| LATENT_MIXTURE_RESPONSE | Forecast qua state-specific conditional components | Explicit generative/conditional model, component estimator, identifiability/assumptions và validation |

Theo law of total expectation, mixture phù hợp có dạng
\[
E[Y\mid\mathcal F_o]
=\sum_r P(S=r\mid\mathcal F_o)\,
E[Y\mid S=r,\mathcal F_o].
\]
Thay conditional component bên phải bằng một constant μ_r cần assumptions bổ sung. Soft historical weighted averages không tự ước lượng component đó. Một estimator vẫn có thể sử dụng phép mix như feature hoặc predictor thực nghiệm; phải được đánh giá như predictor riêng, không nhận semantic qualification từ probability calibration.

Model manifest lưu target/horizon/units, membership meaning, component-estimation method, fit roles, readiness, fallback và forecast-validation refs. Hard labels, fuzzy memberships, filtering posterior và forecast probabilities phải phân biệt. Rule score không được đổi tên probability. Bins/shrinkage đã fitted vẫn cần full-pipeline chronological checks.

**Acceptance:** toy trên phải cho attribution đúng nhưng naive mixture không được cấp claim “calibrated economic response”; direct-response positive/null controls kiểm riêng prediction loss, ranking và actual economic value. State namespace permutation không đổi kết quả nếu mapping đúng, nhưng mismatch phải bị chặn. Không bắt buộc HMM/mixture implementation; direct transparent response baseline hợp lệ. Link RI-03/04/07 và TAG/FWD controls.

### 7.3.3 V1.2 — Context information value và regime representation value

Nếu regime là deterministic transform \(g=f(X)\) của **toàn bộ** available input/history và frozen transform state X, conditioning trên X đã biết g; \(I(Y;g\mid X)=0\) khi các đại lượng được định nghĩa. Regime vẫn có thể giúp finite-sample learner bằng compression, regularization hoặc interaction encoding. Đây là representation value, không tự là information mới.

Vì vậy, baseline “price+vol” ở §7.3 cần được bổ sung bằng full feature-source baseline khi challenger regime còn dùng funding, liquidity, breadth, basis hoặc features khác. Frozen transform và fit data phải được tính vào information-set comparison; không coi một model học thêm history là chỉ đổi tên label.

Registered representation ablation dùng same future relative target, origins, horizon, bank, evaluation scope và economic contract:

| Arm | Inputs | Comparison role |
|---|---|---|
| A | Existing no-context/prior baseline | Reference |
| B | Full continuous/features/history đã dùng để tạo g | Information-set matched baseline |
| C | Hard/soft regime representation g | Compression/representation |
| D | Same B inputs + g | Incremental representation under same information set |

Reuse response evaluator hiện có; không yêu cầu bốn financial engines. Fit/normalization/model selection chỉ dùng permitted training. Giữ comparable compute/model-capacity budgets, đồng thời disclose differences nếu model classes không thể match chính xác. Report latency, warmup, missing-input eligibility và calibration/decision losses, không chỉ label accuracy. Taxonomy/hyperparameters/feature-set choices cùng thuộc research-attempt family.

Output diễn giải B−A như giá trị của context/features trong tested learning procedure; C/B/D contrasts như representation trade-offs. Positive result có thể đến từ regularization hoặc sample efficiency và vẫn hữu ích. Nếu optional source chưa có dữ liệu, qualification giới hạn theo actual arms; không điền missing features bằng future observations hoặc zeros để giữ tên comparator.

**Acceptance:** duplicated/renamed context axis không được claim thêm thông tin; deterministic-binning control kiểm information-set labeling; nonlinear positive control với constrained learner có thể cho representation gain; null case và footprint/latency differences phải xuất hiện. Link RI-03/05/07/12; không đổi selector objective hoặc thêm mandatory ML model.

## 7.4 Controlled study ladder / freeze points

No requirement that a new regime policy wins in release. Must show that framework correctly tests a hypothesis and can return negative. Development: inspect regime labels, common bank, metrics; test small candidate/geometry panels; choose recipes and time horizons in dev only. Freeze model, transforms, hyperparameter recipe, state definition, bank, objective, costs/constraints, timing and migration; run strict outer forward folds/holdout with all attempts logged. Mode1/4/5 current semantics preserved; Mode1 selection-adjusted OOS as defined by actual contract not untreated test. Mode5 static calibration using data through cutoff -> eligible final params for later replay, **not a claim that full calibration window is OOS**. A causal Mode4 selection is not automatically untouched portfolio/alpha-selection evidence if researcher used outer outcomes to choose regime or candidate.

Recommended minimal matched arms (names logical, not existing API):

| Arm | Selection | Timing | Purpose |
|---|---|---|---|
| S0 | Frozen static anchor | None | incumbent/cash if allowed |
| S1 | Existing Mode5 robust static (registered recipe) | None after freeze | static robustness baseline |
| C0 | Existing causal Mode4 selector | Calendar schedule | primary adaptive baseline |
| C1 | Same bank/budget, context-aware selector | Same calendar | WHICH parameters, C1−C0 |
| T0 | Same selector as C0 | Causal transition trigger plus defined fallback | WHEN retune, T0−C0 |
| T1 | Same selector as C1 | Same trigger as T0 | interaction `(T1−T0)−(C1−C0)` |
| N0 | Same selector/bank | Causal random/calendar-matched trigger count/budget (registered design without future realized count) | timing placebo |
| R0 | Same economics, explicit static risk / volatility adjustment control | Calendar or registered equal-budget policy | distinguish exposure-timing gain from param-selection gain |

Primary comparators registered before selection. Match data, candidate objective, capital, warmup, eval horizon, optimization compute and update/campaign costs; report attempts, trials per origin, actual events, holds and total resources. Dynamic trigger count can differ; enforce same budget caps or compare budget-matched frontier and disclose. If different banks or train windows, experiment separate, do not attribute all delta to timing. Causal randomization uses pre-fixed seed/hazard independent future, not shuffle future trigger timestamps. In hindsight frequency-matched controls labelled retrospective only. All execution variants using same market tape/seed contract when appropriate; repeated trials preserve complete attempt ledger. No fake fills to save cost. `S0` is not required profitable; keep incumbent feasible status. Use existing Mode4 meta-selection domain adapter and label observer path if supported, not duplicate scheduling engine. For Mode5, `RegimeChannelAdapter` feeds the same environment/utility registry and diagnostics-first lifecycle. New optimization method name only after full methodology spec and maintainer approval.

## 7.5 Support, uncertainty, materiality and verdict

Support is output-specific. Proposed initial dev plan (configurable, no universal thresholds): descriptive cell: show every valid observation with counts, no confidence if fewer than 30 distinct daily observations for daily conditional moment; conditional comparison gate example ≥30 daily observations AND ≥3 distinct episodes and suitable exposure opportunities; tail ES report effective tail mass + count (e.g. require ≥10 tail observations and multiple episodes for inference, otherwise descriptive only), forward origins support based on nonoverlap/cluster count and interval length. These floors do **not** guarantee independent observations or adequate power. Intraday data cannot mechanically substitute 30 daily points with 30 minutes. For rare crises use case study + deterministic stress, not p-value claims. Empirical policy calibration requires more than short integration slice; actual sufficient evidence determined by power/CI and outcome scope. Pre-register default support and minimum economic effect (net bps per day/horizon or other canonical channel) based on costs, not choose after seeing outcome. A higher utility is not enough if drawdown/ES/margin/capacity non-inferiority gates fail.

Paired difference over identical realized calendar and valid economic comparators: `d_t=r_policy,t−r_anchor,t` (or declared common-scale utility); use contiguous blocks resampling aligned joint returns/labels/costs with block length sensitivity, preserve cross-alpha dependence. For clustered origin/episode outcomes, resample at appropriate independent-ish cluster level; no IID permutation of autocorrelated daily returns or θ rows. State uncertainty and parameter-selection uncertainty separate: frozen outcomes bootstrap conditional on selected policy, refit/nested procedure if claim about learning algorithm; acknowledge rare-regime nonstationarity. Multiple hypotheses/variants/weights/recipes → predeclared primary, Holm or other valid family control for confirmatory tests as appropriate; exploratory ranked hypotheses labelled. Don't use PSR/DSR/CI to repair invalid accounting, data leakage or unknown trial attempts. Don't interpret non-significance as proof of zero edge. Use explicit status:

- `NOT_EVALUABLE`: invalid financial/clock/route/selection evidence; fix before inference.
- `INSUFFICIENT_SUPPORT` or `INCONCLUSIVE`: valid but CI/support/role cannot decide.
- `SUPPORTS_WITHIN_SCOPE`: lower bound clears δ and constraints, confirmatory scope only.
- `NO_MATERIAL_GAIN_WITHIN_SCOPE`: predeclared upper bound below δ (or equivalence interval entirely inside ±δ if claim equivalence), not universal absence of edge.
- `DETRIMENTAL_WITHIN_SCOPE`: supported adverse effect or mandated risk breach under tested policy.

Mode advice is read-only: `STATIC_ROBUST_CANDIDATE`, `ADAPTIVE_CANDIDATE_FOR_REVIEW`, `SPECIALIZATION_CANDIDATE`, `INSUFFICIENT_EVIDENCE`, etc. No automatic cutoff high overlap -> Mode5 or low overlap -> Mode4. Require state predictability/response, cost-adjusted forward policy evidence before adaptive activation. **Important:** profitable static candidate and zero adaptive advantage is useful result; no forced positive regime story.

## 7.6 Decay dashboard (time edge is not just metric spread)

Use three distinct views: (1) IS-vs-OOS selection decay per fold on comparable metrics/horizon and support; (2) relative rank/utility decay vs age since activation using matured outcomes; (3) parameter choice drift/transition friction under continuous deployment. IS–OOS differences are not pure decay (estimation bias/regime shift, sample lengths, costs). For `decay_{o,θ}=U_IS−U_OOS`, also record anchor decay and difference in relative decay, only if units/time basis comparable. Avoid same OOS used as target then reusing it to train selection before maturity. Plot time series of frozen candidate and anchor OOS deltas across origins, regime probabilities/ages, parameter activation tape (actual effective times) and retune costs; show no decision/support rather than draw fake smooth winner line. Forecast/decision based on prior outcomes not full post-hoc state. Compare data drift (feature distribution reference, PSI/JS on fixed bins, support) vs response drift (matured error/relative outcome) separately; PSI/JS not causal economic failure. Change-point thresholds and calibration frozen before confirmatory use.

---

## 7.7 V1.1 — Decision validation: conditional opportunity is not adaptive economic value

Require four negative/contrast controls in the common harness: (i) beta/exposure-only outcome vs its benchmark; (ii) state main effect without rank reversal; (iii) rank reversal in retrospective cells but origin context has no predictive relationship to relative future outcomes; (iv) planted predictable relative advantage whose switching costs exceed gross gain. Synthetic positive control includes known causal origin information and benefits after costs; statistical learning test uses predeclared repeated seeds/support, not a lucky seed. For policy studies use paired full horizon from §7.2.1 and S0/S1/C0/C1/T0/T1 etc. in §7.4; compare with actual policy history and resource/cost constraints. Record `conditional_gap`, `response_prediction_quality`, `actual_policy_delta`, `switch_cost`, risk differences, maturity and evidence role separately. Model can be scientifically inconclusive while software conformance passes. No requirement to force Mode4 or Mode5 choice.

## 7.8 V1.2 — Repeated looks, confirmation usage và research lineage

Một CI hợp lệ cho fixed analysis không tự bảo đảm cùng coverage khi researcher liên tục xem kết quả và dừng tại lần thuận lợi. Confidence sequences là một họ phương pháp có time-uniform guarantees dưới assumptions riêng [S14]; release này không bắt buộc triển khai chúng và không giả rằng arbitrary dependent market returns đáp ứng các assumptions đó.

Reuse existing study/attempt/evidence lineage. Research plan lưu logical fields:

```text
hypothesis_family_id / parent_hypothesis_id
confirmation_dataset_version + intervals + data/economic/context identities
registered_primary_comparison / multiplicity_family
look_index / planned_looks / stopping_rule / materiality
confirmation_usage_refs / selection_history_refs / inference_scope
```

Các fields là metadata của cùng authority/manifest hiện có. Không thêm hệ approval hay ACL mới. Family identity phải bao trùm các variants đã thực sự thử: params, state definitions/bins, horizons, seeds, benchmarks, weights và relevant execution profiles. Một run_id mới, alias alpha hoặc tên report mới không reset lịch sử dùng cùng confirmation evidence.

Default minimal workflow: frozen confirmation endpoint hoặc fixed planned-look schedule với inference rule đăng ký trước. Interim observations được gắn role theo plan; xem report để kiểm operational validity không tự đồng nghĩa đã tune hypothesis, nhưng bất kỳ evidence nào được dùng chọn/sửa recipe, threshold, comparator hoặc stopping phải được khai báo. Nếu confirmation outcome đã định hướng sửa hypothesis, tạo development revision và xác định nguồn confirmation mới hợp lệ; lưu report cũ như historical evidence. Không đếm cùng dates qua nhiều report như independent confirmations.

Phân biệt multiplicity giữa nhiều hypotheses với repeated looks của một hypothesis. Chỉ ghi “Holm-adjusted” không tự giải quyết optional stopping; fixed-time block bootstrap không tự trở thành anytime-valid inference. Khi lịch xem thay đổi hoặc lineage thiếu, numeric descriptive result vẫn có thể tồn tại với đúng scope, còn confirmatory claim cần bị giới hạn/defer. External caller chịu trách nhiệm cung cấp outside-tool research attempts; artifact hash không chứng minh toàn bộ lịch sử con người đã được biết.

Report cần hiện frozen plan, last permitted look, source of each decision/change, attempts included và chưa biết. Recompute do data correction giữ observed/restated identities và interval overlap; correction không tự tạo một dataset độc lập. Appending truly new observations có thể là new evidence theo frozen protocol, nhưng phần overlap phải được nhận diện và sampling dependence giữ nguyên.

**Acceptance:** cùng data đổi run_id không xóa confirmation usage; threshold sửa sau khi đọc outcome tạo development lineage; fixed-look completed study không bị chặn vô cớ; unplanned daily refresh không tự cấp new-confirmation status; source correction và genuine later window có dispositions khác nhau. Tests xác minh metadata/consumer guards qua actual public path; standalone arithmetic không chứng minh con người không làm research ngoài hệ thống. Link RI-07/08/11/12 và existing APF archive/access/attempt contracts.


## 7.9 V1.2 — Model sensitivity và informative missingness

Uncertainty report phải phân biệt sampling uncertainty, selection/fit uncertainty và execution/economics-model uncertainty. CI bootstrap của observed returns chỉ phản ánh assumptions của procedure đó; không xác minh queue, latency, financing hay settlement model. Tái dùng scenario/profile capability của Q121 [L02, §14.7–14.8, §41.4], không tạo fill/risk calculator trong RI.

Một registered plan có tập nhỏ \(\mathcal M\) các model scenarios với scope và lý do lựa chọn. Giữ cùng mandate, origin/horizon, bank/candidate, capital, cost definition và information rights; thay đúng assumptions đã đăng ký. Đánh giá \(\Delta U_{r,m}\) trên cùng metric/conditional scope hoặc \(\Delta U_m^{full}\) trên toàn path. Báo:

\[
\mathcal R_r=
[\min_{m\in\mathcal M}\Delta U_{r,m},
 \max_{m\in\mathcal M}\Delta U_{r,m}].
\]

\(\mathcal R_r\) là **model sensitivity range trên tập đã kiểm**, không confidence interval hoặc bound cho mọi mô hình tương lai. Giữ CI/support riêng từng scenario nếu hợp lệ; không average scenarios thành expected return nếu chưa có weights/probability/calibration contract. Missing/unsupported scenario hiện blocker và tested coverage; không loại silently để claim robust trên \(\mathcal M\).

Nếu chỉ execution assumptions đổi, có thể reuse immutable market tape nhưng phải rerun reactive policy khi fills/account đổi. Nếu scenario thay market path, context phải regenerate bằng frozen causal provider trên path phù hợp; không copy labels mâu thuẫn với synthetic prices. Pure accounting check có thể reuse recorded fills trong đúng scope. Budget nhỏ và targeted replay được ưu tiên; yêu cầu data fidelity tùy claim, không biến mọi RI report thành L2 calibration.

Decision record thêm `supported_profile_ids`, `unresolved_assumptions`, `model_sensitivity`, metric/risk deltas và scenario evidence refs. Effect dương trong base model, âm trong plausible delayed/depleted scenario phải hiện reversal, dù từng CI hẹp. Chỉ statement vượt materiality và risk gates dưới những profiles đã kiểm mới được scoped support tương ứng; không tự đổi approved score hoặc apply universal worst-case objective.

**Missingness:** common valid rows bảo đảm sample nhất quán, chưa chứng minh sample đại diện toàn horizon. Xuất coverage/missingness theo state, exposure, execution stage và termination reason trên universe đã khai báo. Nếu state cũng thiếu, giữ unknown mass; không suy state từ future price để hợp thức inference. Stale/absent quotes tập trung ở stress có thể làm conditional tail và contribution chỉ đúng trên observed cohort. Khi không đủ identification, dùng `OBSERVED_COHORT_ONLY` như claim scope, chặn full-horizon crisis benefit; vẫn giữ numeric descriptive result trên valid subset.

Không normalize observed occupancy thành full-horizon forecast mà bỏ unknowns; không fill missing return bằng 0 hoặc tự dùng inverse-probability weights khi chưa xác định missingness model. Với population-changing validity mask, report eligible/excluded intervals và tác động tới cohort/comparability. Một bankrupt outcome đã quan sát là terminal economic event, không được chuyển thành missing market data để làm sạch sample.

**Nghiệm thu:** base/delayed model tạo sign reversal; neutral control không đổi outcome dưới assumptions thực sự không tác động; scenario thiếu capability giữ blocker. Fixture 10 stress intervals trong 100 intervals mất marks phải giữ missing stress coverage và không chứng nhận crisis diversification từ 90 intervals còn lại. Software conformance có thể pass trong khi scientific verdict vẫn model-sensitive hoặc insufficient.

<a id="s08"></a>
# 8. APF theo regime, causal allocator, slot & risk

## 8.1 Extend APF, do not create another PortfolioStructureAuditor authority

Reuse V1.4 Ch24/26/32 and Q121-13/14. `APF` consumes compatible returns/equity/flows/exposures and pool snapshots; add `context_tape` argument with same point-in-time role and axis/scope. `compare_by_regime` and `contribution_by_regime` are views of APF. Compare candidate with portfolio and incumbents, conditional dependence on same valid overlapping periods. Log net MTM TWR for Pearson/Spearman dependence (positive gross returns, flow-adjusted). Arithmetic simple returns for MPT and economic aggregate. No average log weights. Include unconditional result and each regime, transition, rolling, stress, both exposure-aware and as-run; common cohort vs pairwise N. Portfolio state context chosen before comparisons; own alpha's state may not be identical to common market state. Don't pick whichever context yields lowest correlation. Risk-normalized return diagnostic with past-only scaling not true replay. Different configs and leverage not erased by logs.

Conditional covariance on common sample using simple returns; calculate weighted moments as in §4.2. Matrix must be PSD and consistent sample, estimator, units; pairwise heatmap can be descriptive with N but not blindly optimizer input. Shrinkage `Σ̂=(1−δ)S+δF`; Ledoit–Wolf is a particular estimate [S06], fit only on past data; shrinkage doesn't repair stale valuation or tail miss. For weights w on nonnegative funded sleeves and PSD covariance, `σ_P=√(wᵀΣw)`, volatility RC `w_i(Σw)_i/σ_P` (signed, denominator guard), `DR=Σw_iσ_i/σ_P` with explicit long-only convention, no claim signed weights with cancellation give same interpretation. `VarRed=1−σ_P²/σ_ref²` against explicitly chosen comparator (e.g. weighted mean stand-alone variances Σwσ_i² for fully invested nonnegative w; or same-capital P0 for marginal comparison). Both denominator and risk/cash basis explicit, no absolute “VarRed %” without benchmark. Conditional `co_exceedance_q=Pr(r_i≤Q_i(q)|r_P≤Q_P(q),g=r)` estimated on common sample, tie/mass and sample counts. Not asymptotic tail dependence λ_L; threshold q=5% alone is finite-quantile statistic. Low global corr may be high crisis corr; report signed risk contribution, downside cost/ES, common shock exposures and drawdown overlap. A hedge high MI or corr negative not auto reject.

For marginal tests preserve same total capital/risk policy. `P0`, `Pcash`, `Pnew`, specific replacement as V1.4. Compare entire continuous hypothetical mixture first, then attribute deltas by regime to identical dates, **not reset P1 each regime**. Attributions: `ΔP_r`, `Δconditional μ`, downside co-loss, own-tail ES vs baseline-stress behavior, peak risk/exposure/liquidity. Nonlinear constraints or live shared account -> actual replay as required. Portfolio actual netting/borrow/liquidity never inferred by summing independent results. Avoid count clones/lineage aliases as diversification; regime clusters conditional correlation with support. Use factor overlap and common collateral/venue risk alongside returns. Verdict `ADDITIVE_WITHIN_SCOPE` etc. from APF, attach scope/date/sizing/state evidence, no new composite score. Short observed stage sample can be descriptive and return insufficiency. Paper/sandbox/live distinct from historical; same date overlap or nonconcurrent descriptive, no row-number correlation.

### 8.1.1 V1.1 — Regime risk decomposition and two tail questions

`regime_risk_decomposition()` operates on a single **common cohort** of valid aligned arithmetic net sleeve-return vectors `z_t`, same currency/capital basis, exclusive hard-state or normalized soft-state weights `w_tr` including unknown. Use population moments (same denominator convention, not independently ddof1/shrunk conditional estimates):

\[
 q_r=\frac{\sum_t w_{tr}}{N},\quad
 \Sigma=\underbrace{\sum_r q_r\Sigma_r}_{\Sigma_W}
 +\underbrace{\sum_r q_r(\mu_r-\mu)(\mu_r-\mu)^\top}_{\Sigma_B}.
\]

Here each time row has total weight1, `Σ_r` weighted population covariance centered at `μ_r`, and `μ=Σq μ_r`. Exclude invalid rows jointly with coverage; zero mass states null, not fake variance. Hard or soft labels yield exact decomposition of empirical moments under these conditions, not causal sources of risk. Marginal overlapping axes cannot sum; choose a single partition or qualified joint axis. Shrinkage/regularized risk model for allocation separate; if decomposing a regularized covariance, explicitly define a corresponding decomposition and reconciliation; don't expect separately shrunk matrices to sum exactly to unshrunk sample. PSD check within tolerance and residual matrix norm.

For fixed weight vector b with `σ_P=√(bᵀΣb)>0`, report `V_W=bᵀΣ_Wb`, `V_B=bᵀΣ_Bb`, within/between component variance contributions `b_i(Σ_k b)_i`; sum each to V_k. For contributions to **total** volatility, divide by σ_P; sum across i,k equals σ_P. Do not sum separate within/between volatilities. Signed contributions can be negative; denominators and units explicit. For varying weights, repeat on registered fixed-weight snapshots or separate actual portfolio return analysis, not plug in average weights and claim exact historical attribution. Actual shared-account risk/returns require authoritative replay, not this sleeve covariance approximation.

Synthetic example vectors in two states: state A [(0,0),(2,−2)], B [(2,2),(4,0)]. Equal state weights; within covariance [[1,−1],[-1,1]], between [[1,1],[1,1]], total [[2,0],[0,2]]. Units arbitrary consistent returns for algebra. Equal weights have within variance0, between1 and total1. Within-state diversification can hide common state shifts. This is diagnostic, not capital recommendation.

Tail contracts:

| Field | Threshold / cohort | Question |
|---|---|---|
| `within_state_tail` | Quantiles fit/evaluated within same r as declared, common eligible sample | Are losses coupled in that state's own bad periods? |
| `global_crisis_tail` | Fixed global/reference baseline tail threshold or dates; conditional on state if requested | Does candidate help when overall portfolio is in crisis? |
| `portfolio_own_tail_delta` | Each P0/P1's own tail distribution under common horizon | Did new portfolio's ES/tail risk change? |

Finite quantile co-exceedance (q, thresholds, tie/mass rule, N, tail mass, episode count) not asymptotic λ_L. For prospective allocation, thresholds fitted only past eligible data; post-hoc actual worst days allowed as descriptive. Do not swap own-tail thresholds for baseline stress dates or report no joint losses when tail has zero support. Conditional APF remains same-capital P0/Pcash/Pnew and actual risk profile; report risk/correlation and portfolio contribution, no auto allocation, no change approved score formulas.

## 8.2 Causal allocators: reuse existing portfolio machinery; optional strategy-level comparator suite

RFC names seven schemes. Implement generic allocator interface/plan, do not hardcode those names or weights as universally correct; inventory existing risk parity/target_weight/mode before new code. Baselines: fixed/strategic provided, equal weight, inverse-vol, shrinkage ERC; optional role tilts (core/satellite or trend/reversion) with explicit mapping, training cutoff, constraints and selection budget. `active-vol ERC` is challenger, not default. Estimate `Σ_{calendar}` from net returns with valid zero/inactive semantics; covariance of active-only each sleeve from different samples not coherent portfolio covariance. Let A exposure indicator and r return; `Var(r)=π Var(r|A=1)+(1−π)Var(r|A=0)+π(1−π)(μ_1−μ_0)^2`. Active vol omits occupancy and cross-activity risk. Report conditional severity and calendar risk jointly; allocate on regularized joint covariance and exposure/capacity/idle-risk caps. No weight exploding for dormant/near-zero variance. Cash sleeve with risk/return convention or explicit reserve; don't make risk-free assumption unless declared. No infinite weight for zero sigma; insufficient support -> incumbent or cash per mandate. Negative weights only when strategy shorting semantics executable; cannot multiply entire strategy curve −1 to imply tradable short sleeve.

Allocator solve for nonnegative sleeve weights with total budget/reserve, per-alpha/lineage/group caps, gross factor/venue/collateral, turnover/borrow/liquidity risk caps; covariance ERC equation `w_i(Σw)_i=b_i wᵀΣw` with risk budget b sum1 only under defined feasible problem. Constrained solver may not reach exact ERC; return residuals, infeasibility, objective, weights and actual realized exposures; don't hide negative RC or impose exact positive ERC if hedges/constraints incompatible. Prior/default target weights selected as-of; freeze or past-only update covariance/means/risk forecasts at rebalance. Objective optional mean–variance/cost as V1.4; don't optimize full sample weights then label causal. `allocation_turnover=Σ_i|w_target−w_pretrade|` (including sleeve buys/sells depending cost contract; half-L1 sometimes defined for pure reallocation with no flows). Do not confuse weight turnover with executed instrument notional or automatically charge 6.5 bps twice. Cash-funded transfers may not themselves be trades; costs booked by QuantBT actual fills/ops, any mixture-level proxy separately labeled, not duplicate with existing sleeve economics. No universal 90/365 day warmup; defaults examples with sample support, define monthly boundaries effective time, state-dependent allocator may adjust only after known context and actual admission.

## 8.3 Two distinct portfolio assembly capabilities

| Operation | Inputs | Allowed claim |
|---|---|---|
| `aggregate_sleeve_results` (or existing APF aggregate adapter) | Sealed compatible return/equity/flow series, lagged weights/cash, isolated independent sleeve economics | Hypothetical capital mix, exact only under assumptions; no shared margin/fills certification |
| `replay_portfolio_policies` (existing `portfolio`/event/package paths) | Replayable actual strategies/intents, aligned market event streams, initial account, allocation schedule, capacity, risk, costs | Authoritative joint simulation using Q121 capability matrix |

If façade `portfolio_from_legs` desired, require explicit `mode='return_mixture'|'joint_replay'` and distinguish result types, no auto fallback. Run data doesn't include strategy state/intent and risk required for joint replay => `EXECUTION_REPLAY_REQUIRED`. Synthetic OHLC based on NAV + multiplex scale + no fees/funding can verify curve arithmetic only; not accounting reconciliation against shared account. Multi-timeframe event union, mark source, physical account/virtual book, attribution and risk scope as V1.4. Dynamic sizing/fill feedback rerun actual strategy, not old tape unless exogenous intent proof. Opening/pending obligations preserved at fold/episode boundaries. Actual shared margin netting may reduce or increase feasible exposure/cost; no claim that standalone individual margins simply add or offset.

## 8.4 Slot allocator / dispatch with actual orders

Slot policy explicit (max concurrent campaigns/books/resources vs max symbols vs risk capacity, entry priority FIFO/causal tilt), per-slot reservation budget, no mid-campaign default for signal cohort dispatch when chosen. `pos[t]!=0 and pos[t-1]==0` from historical standalone path is neither actual new entry intent nor sufficient in joint replay (reversal, scale-in, partial fill, exits same bar, netted positions). Use strategy-emitted eligible `EntryIntent`/campaign identity at decision and actual fill/order lifecycle. Candidate not admitted waits only under explicit policy; must still have valid unexpired opportunity. `allow_mid_trade_entry=False` means no entering synthetic historical cohort after missing its eligible entry; if delayed opportunity allowed, **re-evaluate/reprice actual entry**, not copy old PnL. If a strategy owns a multi-leg package, slot semantics must not block hedge/reduce-risk for existing exposure or create deadlock; reserve package resources and separate protective actions. Pending primary accepted reserves slot/capital; partial fill activates actual campaign, cancel pending holds reservation until effective/reconciled; terminal close/flat and obligations policy determine release. Reversal close plus new opening part needs slot handling, not blind position transition. Pending failure/residual/debt may hold risk resources after trade closes. FIFO tie-break source order or explicit priority, independent of dict order; score/Sharpe tilt based on known past data, not realized campaign outcome. Slot allocator dispatches typed commands into existing runtime; never modifies positions/fees itself.

Telemetry: attempted/admitted/rejected/expired/filled, waiting time, active and reserved slots, blocked opportunities, risk gate reasons, rejected hedges/protective actions (test), turnover/cost, marginal outcome vs unrestricted policy. Validate `no_mid_trade_boarding` through actual order and campaign tape, include reversal/partial/cancel/timeout. Time alignment based on events, not flat return intervals. Compare static FIFO vs tilt and no-slot baseline same total resources and cost. No default multiplex leverage increase to make result match RFC.

## 8.5 Shared-margin/risk telemetry — read from authority, not new formula

RFC asks hourly IMR/MMR, free margin and liquidation distance. Use risk snapshots at actual events + optional requested report grid with valid marks. `IMR` can mean initial margin requirement or ratio; use explicit names `initial_margin_amount`, `maintenance_margin_amount`, `im_to_nav`, `mm_to_nav`, `im_to_adjusted_equity`, `mm_health_ratio` with denomination, currency, profile. `adjusted_equity` may differ from economic NAV; `available_margin` not cash; `free_margin_pct` defined exactly denominator and whether includes reservations. Report min/avg/peak with duration weighting on valid intervals and event extrema (if observed), risk model, missing/stale, sampling coverage; no “exact hourly” when only 8h snapshots, no hidden max between samples. Concurrent legs count actual open instruments, alpha books, working tasks separate. Gross exposure ∑abs(notional) for compatible linear exposure in same numeraire; options/debt/factor sensitivities separate; signed net across heterogeneous risk factors not universal. Use `margin_surplus = E_adjusted − MM_required` only when profile trigger is that comparison, otherwise native health metric; include pending and accrued obligations. Positive NAV not guarantee currency spendability. Free cash and reserve/locked/borrow capacity separate. Negative equity and no exposure ratios guarded.

Liquidation shock distance should be **scenario-path metric**: given risk state, allowed factor shock direction d and revaluation function `Risk(s)`, find nearest s≥0 along registered shock path where venue/profile breach holds. Explicit assumption about fixed positions vs subsequent rehedge, FX, collateral haircut and risk changes; use bracket/root search only where monotonic/continuous proven, otherwise discrete scenario grid + bounds/unknown. No breach in grid -> `NO_BREACH_WITHIN_TESTED_RANGE`, not infinite safety. Existing simple linear isolated fixture with long q>0, mark P, equity E at P, MM=m q P, adverse fractional shock s and no fees/changes: E' = E−q P s, MM'=m q P(1−s), root `s=(E−m q P)/(qP(1−m))` when positive and within valid domain; not generic formula `(1−MMR)/active_notional`. Short, inverse, options, PM, cross currency, collateral shocks have different equations. For delta-neutral coherent price tape, same underlying shocks may cancel price PnL but basis/borrow/peg/MM can still breach. Negative/positive fixtures verify liquidation expected when required. This diagnostic invokes Q121 risk authority/read-only previews, not changes account or forecasts actual liquidation price. Never aggregate cross-account margin by virtual books. Regime-conditioned distributions of margin utilization, risk breaches, duration and shortfall; show relationship between state, risk concentration and funding/carry. Not a capital recommendation.

## 8.6 V1.2 — Regime × size × resource contribution

Nối existing APF size grid [L02, §32.6–32.7] với context attribution; không thêm allocator hoặc portfolio score. Plan khóa baseline P0/Pcash/Pnew, funding source, capital/reserve policy, candidate identity, registered sizes \(\lambda\), resource profiles \(m\), horizon và risk non-inferiority. Full-policy delta là:

\[
D(\lambda,m)=
U_{\text{full}}(P_{\text{new}};\lambda,m)
-U_{\text{full}}(P_{\text{reference}};\lambda,m).
\]

Để giải thích theo state, một additive monetary view có:

\[
D_r^{PnL}(\lambda,m)
=\sum_t w_{tr}
\big(p^{new}_t(\lambda,m)-p^{ref}_t(\lambda,m)\big).
\]

Với common dates, units và exclusive normalized memberships đầy đủ, \(\sum_rD_r^{PnL}\) reconcile về full monetary delta. Conditional mean/tail có sample riêng. Không cộng per-regime Sharpe, MDD, ES hoặc risk ratios để tái tạo nonlinear full-path \(D\); các metrics đó phải tính trên path đúng rồi mới giải thích qua episodes/context.

Output mỗi size/profile chứa outcome, support, feasibility và resource consequences: capital/collateral-time, borrow quota, reserve/currency spendability, liquidity footprint, fees/impact/financing, completion và residual risk-time, resources displaced from incumbents. Capital-time, notional-time và Greeks giữ units riêng. Cost hoặc locked margin không được tự chuyển thành PnL penalty nếu chưa có approved utility definition.

Return-only source hỗ trợ hypothetical sleeve screen dưới assumptions của §8.3. Nonlinear sizing, shared margin/borrow, impact và partial fills cần joint replay theo Q121 capability. Cùng total capital chưa đủ nếu experiment để candidate dùng thêm collateral/borrow mà baseline không có; resource/funding change phải ghi rõ. Không giữ nguyên incumbents đồng thời phân cùng tài sản cho candidate hai lần.

Kết luận là “contributes within tested size/profile/context support”, không verdict bất biến của alpha. Một hedge có mean drag vẫn có thể đạt mandate tail protection; một alpha redundant về returns có thể có capacity hoặc operational value nhưng claim phải đúng loại. Pool/weight/funding change tạo assessment revision và baseline mới, không tự kế thừa verdict cũ.

**Nghiệm thu:** candidate giúp ở small size, bất lợi khi size lớn do depletion hoặc borrow constraint; standalone tốt nhưng làm incumbent mất quota; same-capital Pcash control phân biệt diversification khỏi giảm leverage. Test attribution không reset portfolio ở regime switch và underlying callback policy được rerun khi account thay đổi.

## 8.7 V1.2 — Research–execution comparison theo context và vintage

Tái dùng discrepancy/replay contracts của Q121 [L02, §26.9–26.10]. RI nhận sealed backtest/paper/sandbox/live exports; không yêu cầu live connector, credentials hoặc quyền ghi execution. Run/deployment identities, capital/account scope, source/profile versions, timestamps và stage giữ riêng. Các stage không tự nối thành một investable track record.

Hai view có identity khác:

| View | Semantics |
|---|---|
| `AS_KNOWN` | Context/model/data revisions thực sự available tại từng decision; dùng để kiểm decision-time correctness |
| `RESTATED_DIAGNOSTIC` | Revised marks/fees/rates/context sau đó; giải thích hindsight, không sửa original knowledge tape |

Để so paired outcomes cần cùng dates/horizon, matching policy/data assumptions và opening account/strategy state khi claim đòi hỏi. Nếu periods không trùng hoặc initialization không tương đương, report descriptive population comparison và confounds; không gọi delta là execution shortfall của cùng policy.

Discrepancy ledger nối earliest verified divergence theo decision/signal, admission/resource, arrival/cancel/amend, fill/completion, fee/carry/debt, valuation/revision và unexplained residual. Mỗi divergence có evidence refs, known-at key, context vintage và resolution; “earliest” phụ thuộc coverage, không khẳng định root cause nếu telemetry trước đó thiếu. Actual observed intents replay, recorded-fill reconciliation và full policy replay giữ result class riêng; một policy phản ứng với account khác cần chạy lại thay vì dùng tape cũ.

Một optional composition diagnostic trên common metric/grid có:
\[
\mu_E-\mu_B
=\sum_r(q_{E,r}-q_{B,r})\mu_{B,r}
+\sum_rq_{E,r}(\mu_{E,r}-\mu_{B,r}).
\]
Identity này cần comparable population moments, exhaustive states và support cho reference cells. Nó tách occupancy shift và within-state outcome shift theo reference B, không nhận dạng nguyên nhân execution. Không áp cho Sharpe/MDD, không điền unsupported cells; đổi reference cho decomposition khác nên record reference identity. Với same-date common exogenous tape, occupancy có thể bằng nhau và phần mix bằng 0; strategy-state contexts không tự so như external regime chung.

**Nghiệm thu:** late fee/funding correction và model revision sau trade không đổi `AS_KNOWN`; restated view có new vintage và reconciliation. Same-date policy/observed-intent/fill-only replays giữ scope khác; nonoverlap report không tạo correlation theo row index. HighVol discrepancy phải dẫn tới evidence hoặc next test cụ thể, không tự kết luận regime model drift.

---

<a id="s09"></a>
# 9. Public functions và UX: gọi một lần, output đủ để tự nghiên cứu tiếp

## 9.1 Proposed service layer

Tên dưới đây là *logical operations*, chưa phải imports chạy được; RI-01 map existing public APIs và giữ backward compatibility. Không tạo 3 facades chạy thuật toán khác nhau. Read-only service dùng được với in-memory results, folders/manifests và external context tape; portal gọi cùng service qua worker. Một request đủ dữ liệu có thể trả một `RegimeResearchDossier`; request thiếu fields trả partial qualified outputs + blockers. Các operation granular vẫn dùng được riêng, không bắt mọi call chạy optimizer hoặc backtest lại.

| Public logical operation | Required inputs | Output / level |
|---|---|---|
| `qualify_context(run, context, plan)` | run/result or evidence ref, regime spec/tape, clock, role | capability/coverage map, exact alignment plan, required fields |
| `build_regime_tape(market, spec, as_of)` | immutable market features or provider, model/threshold spec | versioned state/emission tape, support, transitions; no alpha run |
| `regime_summary(tape)` | tape + selected axis/scope | occupancy, episode lengths, transitions, state age/novelty, chart arrays |
| `attribute_by_regime(run, tape, plan)` | canonical economic path + label policy | additive PnL/carry/cost, conditional returns, episode/DD/tail and validity |
| `explain_alpha_by_regime(run, tape, mechanism_profile)` | optional exposure/campaign/intent evidence | opportunity/participation/exposure/edge/cost diagnostics and hypotheses |
| `state_response_curve(run, continuous_context, bins)` | aligned valid outcomes + frozen bins | 1D/2D conditional response and support/uncertainty |
| `transition_study(run_or_pair, tape, event_plan)` | observed transition tape, prior/future horizons and comparator | event-time paths, delay, residual/cost and censoring |
| `parameter_regime_panel(study, tape, plan)` | trial/run manifests + geometry/schema | canonical candidate × context × state × episode panel; never implicit full backtest |
| `diagnose_landscape(panel, probe_plan)` | common feasible bank, existing probe evidence | interaction, basin overlap, medoid/drift, rank transfer, fragility, missing probes; plan new probes if needed |
| `forward_transfer(study, origin_plan, anchor)` | dated candidates, matured outcomes, actual roles | source-state → future window transfers, relative utility, support, decay, leakage checks |
| `advise_calibration(dossier, mandate)` | qualified diagnostic evidence, comparison registry | scoped Mode4/5/specialization/abstain recommendation, next experiment |
| `make_environment_channel(panel, calibration_plan)` | only allowed development slices | existing Mode5/AlphaDiagnostics adapter with provenance; no holdout access |
| `plan_regime_wfo(tape_or_provider, plan)` | causal provider, scheduler/activation/migration rules | typed plan to current Mode4 route, not orders or execution yet |
| `apf.compare(..., context_tape=...)` | existing APF sources + state context | conditional dependence/factor/cost/risk diagnostics |
| `apf.assess_contribution(..., context_tape=...)` | existing APF baseline/weights/mandate | marginal contribution by state, same-capital controls, replay needed/status |
| `plan_allocation(...)` / `evaluate_allocation(...)` | historical qualified snapshots, weight plan and actual replay contracts | planned weights / hypothetical or authoritative output explicit |
| `exposure_adjusted_edge(run, reference, plan)` | benchmark contract, aligned economic path and/or qualified replay | Raw/relative/exposure/cost panels, benchmark limitations |
| `regime_mix_stress(run_or_panel, scenario_plan)` | exclusive state moments, fixed mix/reference/roles | Reweighted distribution or separate modeled scenario/replay plan |
| `adaptive_opportunity_gap(panel, plan)` | same utility, common feasible candidate bank, fixed state weights | Hindsight scalar gap + coverage, not tradable PnL |
| `parameter_transfer_audit(panel, transfer_plan)` | source/target contexts, schema and anchor | Rank/utility transfer, comparability, probe refs |
| `recovery_profile(run, cohort_plan)` | actual campaign/episode paths, target/horizon | Recovery, competing events, censoring/bounds |
| `opportunity_funnel(run, mechanism_profile)` | opportunity/intents/orders/fills graph | Unique-opportunity stage counts and quantity conversion |
| `inventory_risk_surface(run, context, plan)` | actual inventory/layer/risk telemetry | State×inventory risk cells, coverage & extrema status |
| `transition_cost_audit(run_or_pair, plan)` | activation/order/cost events and comparator | Actual costs/delays vs counterfactual shortfall |
| `policy_ablation(policies_or_study, plan)` | interventions, control, replay/roles/budget | Typed plan or qualified paired outcomes, no auto strategy edit |
| `regime_risk_decomposition(apf_result, context, plan)` | common simple-return panel, fixed weights & exclusive state | Within/between covariance and signed risk contributions |
| `research_decision_report(dossier, mandate)` | evidence IDs, hypotheses, policy/role/support | Scoped decision records and next-test plans, no writes to deployment |
| `verify_research_integrity(...)` | manifests, public routes, scope | component-specific checks, expected/actual refs; no one flag certifying all regimes |
| `render_report(...)`, `export(...)` | dossier, output path and presentation plan | chart-ready numeric files, reports, optional images; no recalculate financial truth |

Example usage (pseudocode — agent must replace with actual package imports and tests on installed wheel):

```python
# Source-bound public API design example; no live trading or data downloads.
source = DirectoryEvidenceSource(roots=["/research/archive"], read_only=True)
run = source.resolve(RunRef(namespace="research", run_id="candidate", revision="r1"))
market = dataset_store.resolve(snapshot_id="pinned_market")
ri = RegimeDiagnostics(evidence_source=source)
ctx = ri.build_regime_tape(market, spec=regime_spec, as_of=analysis_cutoff)
plan = AnalysisPlan.load("ri_plan.json")  # roles, clock, units, support, output budget
report = ri.analyze(run=run, context=ctx, plan=plan)
report.export("/research/reports/candidate_ri", formats=("json", "parquet", "markdown"))
# No automatic optimize/deploy. Selection use is explicit and separately frozen.
panel = ri.parameter_regime_panel(study=frozen_development_study, tape=ctx, plan=dev_plan)
geometry = ri.diagnose_landscape(panel, probe_plan=registered_probes)
advice = ri.advise_calibration(report, landscape=geometry, mandate=mandate)
# In-memory provider and folder provider with same manifests -> same numeric outputs.
```

User convenience: `analysis_level='quick'|'research'|'full_audit'` may change outputs/cost but not economics or already computed numeric fields; quick does not claim confidence/tail/candidate selection without support. A separate operation runs missing candidate probes after explicit request and budget; never implicit N trials in `plot()`. `decision_context` must be caller-supplied if actual research-to-live policy; no automatic model fit for plotting. JSON strict null+reason instead of NaN/Inf. `schema_version` and normalized digest versioned.

### 9.1.1 V1.1 — Three usage workflows and one service layer

| Workflow | Minimum inputs | Required return | Not implied |
|---|---|---|---|
| `quick` | One sealed result + compatible context; economic path and validity | State/episode attribution, conditional distribution, coverage, generic behavior, limited decision report; optional benchmark/family fields if supplied | No new candidate evaluation, no inferred missing orders/market data |
| `research` | Quick + frozen study/archive, typed parameter schema, common candidate bank, plan | Geometry, interaction, gap, probes and response/transfer hypotheses; missing-probe plan | No automatic sampling/tuning or treating development as confirmation |
| `full_audit` | Research + dated origin plan, baseline/mandate, replayable policies and actual Q121 capabilities | Matched forward/policy comparisons, APF, controls/uncertainty, replay evidence or explicit blockers | No automatic live deployment, parameter/score/capital mutation |

One logical service, granular functions callable without running all reports. `analysis_level` chooses requested artifacts not different accounting or data-role semantics. Existing `RegimeDiagnostics.analyze`/study APIs (names source-bind) may expose these presets. No implicit optimize, refit or rerun in report creation. Caller provides explicit replay plan and permission/compute budget when running a new experiment. `full_audit` can return partial statuses if some claims unsupported, but never claim completed joint replay. Cache context, aligned panels, cohort/benchmark outputs only by exact dependency/manifest identities. Folder/in-memory/notebook/CLI/portal service output numeric digest equal for same plan. No hardcoded portal DB/absolute storage path.

```python
# Pseudocode only; bind to actual existing RI/APF and evaluator APIs in RI-01.
quick = ri.analyze(run=run, context=ctx, plan=quick_plan)
landscape = ri.analyze_study(study=frozen_development_study, context=ctx, plan=research_plan)
# Produces evidence records and an experiment plan; not a new optimizer call.
decision = ri.research_decision_report(dossier=quick, landscape=landscape, mandate=mandate)
# Caller separately registers and executes supported replay/study plan in QuantBT.
```

### 9.1.2 V1.2 — Public surface nhỏ, execution plan theo capability

Danh sách §9.1 là logical operations để phân công, không bắt buộc phát hành từng tên thành một public API ngay. RI-01 chọn extension points thực tế; một request/report facade và granular services có thể dùng chung owners. Dùng completed-result research/report surfaces khi semantics khớp; trước-search diagnostics đi qua shared evidence contracts. Portal, CLI và notebook chỉ đổi transport/presentation, không đổi quyền dùng dữ liệu, estimator hoặc accounting.

Luồng tối thiểu: resolve immutable inputs → qualify roles/dependencies → compile requested outputs/retention → compute phần supported → assemble evidence/hypotheses → export. Nếu cần evaluation mới, trả typed plan liên kết existing evaluator; chỉ caller thực thi plan đã frozen và có budget. Report/render không tự search, fit, rerun hoặc phát hiện strategy bằng cách execute archive.

`quick` phải dùng được ngay khi account/context subset đã qualify; không chờ geometry/APF/ML chưa yêu cầu. `research` thêm trial/context evidence. `full_audit` là tập requested claims, không mặc định mọi profile đều đã certified. Mỗi output giữ status và blocker riêng; overall report có completed/partial state cùng explicit requested/fulfilled coverage. Tính đúng một metric không qualify toàn dossier. Cache và exported refs phải giữ dependency closure của §2.1.2.

**Acceptance:** một-run Quick public example không import optimizer/ML/plot extras khi chưa yêu cầu; số liệu cùng input/plan bằng nhau giữa folder/frames và quick/full; unresolved optional output có lý do cụ thể; existing payload/hash giữ nguyên khi RI opt-in không bật. Integration milestone dùng installed package và actual public call trước khi mở heavy pilots.

## 9.2 Dossier for researchers and manager

One top-level summary per run + comparator, avoid huge radar score without meaning:

```text
Alpha + run/param/economic identities | data role | regime axis & vintage
Financial/causal/data status: ...
What works: positive and negative state/episode contributions with support
Why: duration × participation × exposures × unit economics; costs/carry
What fails: tail, recovery, shared margin, adverse transitions, missing evidence
Parameter response: robust core, rank reversals, probe coverage, drift
Prospective evidence: forward transfer, same-budget static vs WFO, cost & uncertainty
Portfolio positioning (APF): complementary or duplicate, marginal at tested capital
Next hypotheses: ranked by importance of unresolved evidence, not by invented score
Allowed / forbidden claims and replay/data requests
```

Example hypothetical report rows (illustrative only, not user alpha results):

| Evidence | Insight | Recommended test |
|---|---|---|
| State A occupies 20%, has 75% gross positive PnL, but 3 independent-ish episodes | Concentrated return, uncertain generalization | Holdout and leave-one-episode-out diagnostics; APF compare |
| State B has negative net and high fee drag, gross positive | Could be execution/cost not signal | Re-execute same intents/cost model and policy; compare actual fill/turnover |
| Same common candidate ranks in bull/bear despite shifted mean | State-wide effect, not yet param interaction | Static robust selector comparator |
| Rank reversals stable in dev but state-based forward Δ CI crosses materiality | Interaction without established time edge | Keep incumbent; evaluate matched forward origin study |
| Candidate low corr overall but high joint-tail loss and same margin collateral | Portfolio risk not captured by standalone SR | Conditional APF + actual shared-account stress replay |

### 9.2.1 V1.1 — Decision-first contract and abstention

Extend the existing dossier/evidence model. Generated RI hypotheses and researcher-supplied advice/choices retain distinct provenance and authority under §9.2.2; they do not introduce a competing score. One dossier has **multiple** scoped hypotheses; statuses across alpha design, parameter, risk and portfolio independent. Canonical V1 labels preserved as aliases where semantics identical; RI-01 maps source statuses. New wording below is display/decision family, not a breaking enum migration:

| Decision family | Evidence gate | Next step |
|---|---|---|
| STATIC_ROBUST (`STATIC_ROBUST_CANDIDATE`) | Adequate robust core and forward stability on frozen candidate; gaps not material under tested controls | Mode5/static comparator, no claim adaptive universally inferior |
| ADAPTIVE_RESEARCH_WORTHWHILE (`ADAPTIVE_CANDIDATE_FOR_REVIEW` when confirmed benefit) | Conditional interaction/gap adequate and future relative response hypothesis; actual policy benefit needs separate forward cost/risk confirmation | Registered Mode4 matched study, only opt-in after review |
| SPECIALIZED_ALPHA (`SPECIALIZATION_CANDIDATE`) | Occupancy/positive-net/gross/exposure concentration and supported conditional outcomes | Mix stress, independent episodes and APF; not automatic state filter |
| EXECUTION_SENSITIVE (`COST_SENSITIVE`) | Observed shortfall/cost/fill differences with coverage and assumptions | Execution policy ablation, same decision mandate |
| RISK_DESIGN_ISSUE (`RISK_OR_SIZING_REVIEW`) | Exposure/inventory/debt/margin stress linked to actual events | Risk/sizing/hedge replay and constraint checks |
| SIGNAL_DESIGN_REVIEW | Relative edge weak vs appropriate feasible benchmark or specific entry/exit failure pattern | Controlled feature/entry/exit ablation; association != proof |
| PORTFOLIO_COMPLEMENT (`APF_REVIEW` before confirmation; APF verdict after) | Marginal contribution vs same-capital P0/Pcash controls, uncertainty, replay if needed | APF and joint risk/capacity review |
| INSUFFICIENT_EVIDENCE / NOT_EVALUABLE | Missing support/evidence or invalid financial/causal contract | Explicit next inputs or fix; no score0 |

Separate `hypothesis_status` (exploratory/ready_for_test/confirmed_within_scope/inconclusive/rejected), `scientific_verdict` (§7.5), `implementation_status`, and allowed claims. A descriptive hypothesis can recommend a test, never assert validated adaptive edge. A decision may be multi-label; no automatic prioritization by highest Sharpe alone. Suggested priority follows unresolved financial validity first, then materiality and potential impact on mandate, feasibility/data cost, not fabricated composite score. Conflict/alternative hypotheses shown. Record stable hypothesis ID, exact evidence row/plot IDs, baseline and comparability, mechanism and alternatives, effect/CI/support/cost units, known data role, required counterfactual/controls/metric/risk limits, pre-registration status, reviewer and missing-input list. `research_decision_report()` may be deterministic evidence rules; optional text rendering cannot invent claims. No automatic score, alpha edit, capital increase, signal gate or trading action.

### 9.2.2 V1.2 — Hypothesis sinh từ evidence và researcher choice có ownership riêng

Public shared diagnostics mô tả `DiagnosticAdvice` do researcher cung cấp và choice được ghi nhận tường minh [S12]. Vì vậy “extend advice” ở §9.2.1 nghĩa là nối evidence theo contract, không tự ghi generated hypothesis thành researcher approval hoặc executed choice.

Logical `HypothesisRecord` giữ `origin=deterministic_rule|researcher`, generator/version, evidence IDs, admissible scope, pattern, alternatives, proposed intervention, comparator, primary metric/materiality, risk noninferiority, required data, falsification condition và status. Nếu narrative renderer được dùng, nó chỉ trình bày record đã qualify. Nếu hai hypotheses xung đột, giữ cả hai cùng competing explanations; không ép một nhãn kết luận.

Researcher choice tham chiếu hypothesis và sealed experiment recipe riêng; selection/runtime vẫn revalidate actual source/rights/budget. Ghi “worth investigating” không có nghĩa “confirmed” hoặc “deployable”. Inference verdict, implementation pass, researcher decision và deployment authority là các fields khác nhau; không map nhiều statuses này vào một boolean good/bad.

**Acceptance:** evidence thiếu campaign roster không tạo assertion về campaign failure; generator đề xuất ablation không đổi params/selector/winner; choice mới phải trace tới hypothesis/recipe; report có thể trả justified abstention mà không hạ chất lượng software conformance. Reviewer truy được mỗi kết luận đến evidence row và điều kiện có thể bác bỏ nó.

## 9.3 Visualization set — institutional, reproducible and legible

Use same canonical numeric outputs. Existing `quantbt.viz` code and theme compatibility inventory first. Optional `institutional_dark` follows RFC aesthetic direction (black background, high contrast color cycle), but include accessible linestyle/markers and text labels, optional light theme. Heatmap corr full −1…+1 with zero center; no clipping to −0.25…0.75. Return diverging scale centered zero where applicable, consistent within comparator pages; not hide negative extremes. Invalid/low-support cells hatch/gray with status and N; distinguish no trades from missing. Plot positive log unit NAV only; if terminal bankruptcy show linear terminal segment/annotation, not epsilon clamp. Regime bands show actual availability/label role, uncertain/warmup distinct; multiple axes small multiples, no opaque overlaid colors. Avoid 100% claim constrained_layout removes overlap; test long labels and high panel count, paginate. Preserve important extrema in plotting decimation; financial stats always full-resolution source. No final visualization if data invalid except diagnostic/debug with invalid banner.

Required chart bundle:

| Chart | What it answers | Details |
|---|---|---|
| Timeline context + unit NAV + drawdown | When profitable/loss and which actual regimes? | Same x clock, label role, episode transition and global HWM; no future label presented causal |
| Regime contribution bridge | What drives PnL? | Occupancy vs monetary contribution, price/carry/fee/borrow waterfall, total reconciliation |
| State conditional distribution + support | How reliable is it? | Median/quantiles, tail, N and episodes; conditional Sharpe not actual CAGR |
| Activity / exposure / efficiency | Is alpha idle, expensive, or low edge? | Participation, exposure-time, opportunities where instrumented, risk and cost |
| Episode/transition panels | Entry vs carry-in / timing failure | Event-relative traces, censor counts, delay/activation, recovery |
| Continuous state response | Is threshold artifact? | Feature quantile curves, interaction heatmap, confidence, out-of-domain bins |
| Parameter landscape | Where is plateau? | Common candidate bank, per-state small multiples, basin overlays, actual probe locations, conditional schema |
| Rank/interaction/transfer | Does optimum truly move? | Pairwise rank, weighted overlap, decomposition bars, forward train→future matrix with N |
| Decay and activation | Does adaptive selection reduce decay? | Frozen candidate vs anchor forward deltas, actual activation times, fold/data roles, switch costs |
| APF conditional portfolio | Does new alpha help? | P0/Pcash/Pnew paths and state contributions, log dependence matrix, ES/RC and exposure overlap |
| Margin & execution | Can policy operate? | Actual margin/free cash/risk status, fill completion, residual exposure, scope & sample resolution |

For multi-alpha charts include comparable cohort, identity/version/params, data role, time horizon, scale, units, coverage. Exports support `figsize=None/auto`, `dpi`, `theme`, `layout`, `save_path`, `show`, `return_fig` or existing equivalent; preserve legacy defaults/return type unless explicit versioned migration. New functions default noninteractive/headless, no unconditional plt.show. Matplotlib notes save before blocking show or keep Figure handle [S07]. Explicit ownership: return figure -> caller owns close; export-only -> close owned figure in finally; no global rcParams/backend mutation leaking to notebook; optional Agg in CLI/worker bootstrap, not force global import. Check path validation/allowed roots via caller, atomic artifact writes, PNG/SVG/optional PDF if existing backend supports. No hard promise compact image ≤250KB across content; configurable budget with explicit pagination/quality limit status. Visual tests verify axes/labels, data values, save and close, no figure leak/headless import; avoid brittle exact pixel parity across platforms.

### 9.3.1 V1.1 — Failure Episode Explorer và decision panels

Thêm chart-ready data/view (không cần xây portal riêng): chọn drawdown/failure episode bằng registered criteria trên scope report, drill-down timeline market context/availability, actual exposure/position/debt/Greeks, intent/order/fill/fee/carry, parameter activation, risk snapshots và stale flags. Show global HWM and episode local anchor; earlier context available only at correct time. “Largest loss episode” selection is descriptive, cannot become untouched confirmation. Exact refs to ledger/market/decision rows; no inferred strategy signals if absent. For large paths return windowed/chunked event refs and preserve extrema, never recalc metrics from downsample.

Additional panels: exposure-adjusted reference bridge (raw vs reference vs net relative), state occupancy mix stress surface with fixed-assumption banner, adaptive gap/common-bank coverage, recovery incidence/bounds and censor markers, inventory-risk surface, opportunity funnel (unique IDs and denominators), full-horizon policy value vs conditional parameter quality, within/between risk contributions and both tail scopes. Render only qualified numeric fields; gray/annotate missing, no invented data. Charts link directly to decision/hypothesis IDs. Report can be useful without any chart if structured evidence sufficient.

## 9.4 Artifact output contract

```text
ri_manifest.json
qualification.json
regime_tape.parquet + definition/model manifest
state_summary.parquet / episodes.parquet / transitions.parquet
regime_attribution.parquet / conditional_metrics.parquet
mechanism_evidence.parquet / support_report.json
parameter_environment_panel.parquet / landscape_report.json
forward_origin_ledger.parquet / prediction_and_maturity_ledger.parquet
allocation_plan_refs.json / apf_report_refs.json
advice.json / research_integrity.json
reference_edge.parquet / activity_exposure_time.parquet / concentration.parquet
regime_mix_scenarios.parquet / adaptive_gap.json / parameter_transfer.parquet
recovery_cohorts.parquet / opportunity_funnel.parquet / inventory_risk_surface.parquet
policy_comparison.parquet / regime_risk_decomposition.parquet
decision_records.json / next_experiment_plans.json / failure_episode_index.parquet
owner_binding_refs.json / per_output_plan.json / usage_eligibility_refs.json
provider_state_refs.json / estimator_and_path_scope.json / confirmation_look_ledger.parquet
opportunity_roster.parquet / opportunity_revisions.parquet / arb_economics_bridge.parquet
model_sensitivity.parquet / missingness_by_context.parquet
apf_size_resource_refs.json / stage_discrepancy.parquet / restatement_lineage.json
plots/ + chart_data_manifest.json
report.md
```

Artifact references only when requested/applicable; empty output with reason when unavailable. `ri_manifest` includes source/native versions, evidence hashes, context/plan hashes, metric and estimator versions, field capability, compute counters, committed status, limitations and claim classes. Input archives read-only, no pickle/execute strategy discovery, no credentials, no network in inner loops. Atomic output commit with manifest after files durable; live sources sealed watermark; no mutation of execution database or source reports. Use existing archive and APF conventions, not duplicate storage trees.

---

<a id="s10"></a>
# 10. Tốc độ, Rust và data requirements: reuse first, không đưa ML vào hot loop

## 10.1 Workload design

1. Source bind existing result fields, `AlphaDiagnostics`/environment channel, geometry and selection cache. Derive state tape once per (dataset/clock/scope/model vintage/plan). Store compact dense state IDs, masks/probs and interval boundaries. Market data read-only; model inference outside match loop. Reuse PIT alignment index across candidates where valid. State model optional dependency lazy import; Rust base wheel does not require ML stack.
2. Metrics group-reduce on native arrays/NumPy/Arrow; O(T×K) for dense soft membership, O(T) for hard labels per axis, no Python object per bar/candidate. Rolling metrics and group reducers use numerically stable moments/variance; use full original chronology for HWM/episode detection. Cache grouped p/returns/weights where identical. No source clone/reset per regime. Need full ordered path for non-additive DD/PF/campaign/event features; streaming reducers must retain state/anchors. No averaging per-chunk Sharpes.
3. Avoid P×R×T copies. Store long-form sparse candidate×regime×episode metrics; stream trial rows/chunked path, cache panel for common bank; lazy materialization for charts. WFO score path retain all trials and mandatory eligibility, score/audit parity. If selection objective requires regime conditional fields, declare retention requirements and compute required metrics before scoring, not optional later. Otherwise selected/top-k audit only for heavy order logs; cannot infer candidate-specific path metrics from scalar results. If score-only historical archive lacks panel, return replay plan or partial evidence, no hallucinated geometry.
4. Pairwise candidate/rank/basin comparisons can be O(P²) per state; bounded blocks or sampled registered pairs, disclose approximation/coverage; common bank comparators and linear-time group statistics first. MI, factor fit, bootstrap and optimization optional bounded budgets. Refit for whole-procedure uncertainty only when requested; keep conditional-on-fit vs refit scope distinct. Parallel immutable reductions or frozen independent candidate/scenario banks only within the certified route in §10.4; adaptive search keeps its registered ask/tell schedule. Deterministic RNG keyed by study/trial/replicate does not prove sequential sampler equivalence; no shared mutable account. Use stable reductions and exact statuses. Rust reducers only after profiler shows repeated overhead; financial/risk state remains owned by the certified existing backend for each route. No arbitrary Python strategy/model compilation claim.
5. APF cache includes data roles/clock/masks/common universe and estimator version; adding candidate may change common rows and invalidate old covariance; no blind incremental reuse. Geometry cache includes schema, bank/reference, support rule, context/model revision, utility. Future-data mutation test must exercise cold and warm cache. Profile for memory, preparation, provider fit/emit, alignment, candidate eval, reducers, inference, export; same retention/contract for comparators.

## 10.2 Minimal data packs (no multi-year deep L2 prerequisite)

| Pack | Inputs | Usage |
|---|---|---|
| RI-P0 tiny clocks | 4h/8h/1h labelled open/close, delayed features, revisions, irregular time, rates and positions | All availability and alignment tests; no real data |
| RI-P1 regime + path | small numeric returns/equity/flows, hard/soft states including unknown, multiple separated episodes and bankruptcy | Metric oracles, state/cashflow/path conservation |
| RI-P2 parameter panel | common typed bank, additive vs interaction patterns, ties/boundaries/categorical/infeasible/no trades, multiple windows | Geometry/selector controls; null and positive controls |
| RI-P3 forward | synthetic sequential origins with maturity/latency, delayed/noisy/no informative state and planted relative response | Causal learning/activation and false-positive controls, no market claim |
| RI-P4 APF | two or more compatible sealed run artifacts, optional actual paper/sandbox/live exports, flow/FX/weights, shared replay case | Real folder/notebook usability, conditional risk and contribution; not certify live edge from short sample |
| RI-P5 real directional | one authorized trend and one reversion/grid/sparse representative alpha + available historical bars, original code/params/engine profiles | Public route behavior and diagnostic interpretation, short targeted windows + sufficient warmup; add representative branches as needed |
| RI-P6 real carry/multi-leg | one available arb package and relevant spot/perp/borrow/funding/marks, optional selected L1/L2 slices or synthetic book, risk profile | Conditional economics/telemetry with Q121 supported routes; options/receipt only if capability and data qualified |

For function conformance, short tapes enough. For empirical forecasting/Mode4/5 edge and APF tail inference, need enough independent-ish chronological episodes/origins; no fixed 2020–2026 date promise or data download block. Use existing archived data and DataCapabilityManifest from V1.4/historical companion; if no context/marks/flows, return limited support. BTC/ETH priority in data acquisition remains existing policy; never hardcode in RI. Use mini slices with warmup/opening state; long simulated sparse events for lifecycle. Deep orderbook only when empirical execution capability requires it, not regime analytics. Frozen study role, selection/confirm splits; raw file coverage and known-at required; no future availability from archive publication time alone.

## 10.3 Benchmark and acceptance budgets

Reuse Q121 baseline comparators and performance policy (§31.7/V1.4). RI-01 registers public workloads (small return-only, large common panel, multi-axis episode, rolling/APF matrix, headless export, WFO selected probes) with actual host/resource budget, seed, input sizes, retention, expected output. Existing routes with RI disabled must not regress beyond approved Q121 thresholds; no per-trial allocation of regime panel if not requested. Benchmark candidate plus diagnostics vs equivalent same outputs, isolate overhead. For new capability measure absolute throughput/RSS/IO and scaling; set targets before optimization based on pilot, no made-up speed multiplier. Resource constraints 5–8 GiB configurable per worker if relevant research host, actual cap determined at source binding. Bounded parallelism, spill/chunked outputs, cancellation safe checkpoints, no success before durable artifacts. Report counts (runs reused/recomputed, candidate evaluation, valid/invalid cells, copies, scan bytes, callbacks, cache hit/invalidation, wall times p50/p95, peak RSS). Same metrics for cold/warm and no cache stale. Test partial data and output failures as well as success. No long empirical sweep every PR; targeted synthetic/fixture gates, registered representative pilots, bounded statistical experiments after validity.

## 10.4 V1.2 — Concurrency, adaptive trajectory và retention-safe performance

Public Mode5 docs phân biệt `sequential_exact` với `fixed_batch`; callback/worker và exact-resume support có giới hạn riêng [S13]. RI-01 kiểm actual candidate revision thay vì biến một capability của sampler thành support của toàn runtime. Seed giống nhau không bảo đảm candidate sequence giống nhau khi ask/tell order thay đổi.

| Workload | Parallelism được phép sau capability check | Equivalence cần chứng minh |
|---|---|---|
| Read-only reductions trên immutable evidence | Partition/chunk independent theo reducer contract | Numeric/status/coverage parity, deterministic merge hoặc declared tolerance |
| Frozen common candidate bank | Actual evaluator cho phép financial/strategy isolation | Cùng candidates/inputs/contracts; kết quả không phụ thuộc worker order |
| Adaptive search | Existing scheduler recipe quyết định ask/tell/batch | Không claim sequential equivalence nếu feedback timing đổi trajectory |
| Statistical replicates | Registered independent RNG streams, joint data masks giữ paired dependence | Kết quả reproducible theo replicate IDs; không tiêu thụ optimizer/global RNG |
| Stateful provider/policy replay | Chỉ theo tuple có state/resume certification | Checkpoint+resume giữ provider, account, strategy, schedule và origin lineage |

Benchmark phải giữ cùng retention, requested outputs, precision, failure paths và universe; report cache-hit reducer riêng với full public snapshot/hash/serialization. Chạy nhanh hơn bằng bỏ required ledgers, support gates hoặc invalid rows là fail. Resource caps áp dụng cả bytes retained/export buffers, không chỉ cache entry count; spill/chunk hoặc fail budget có typed reason, không truncation ngầm. Cancellation giữ truthful partial artifacts và attempt ledger; cache disposal không xóa evidence cần audit.

Cold orchestration/reporting vẫn có thể dùng Python/NumPy/SciPy và canonical reducers hiện hữu. Rust extension chỉ thêm sau profiling cho thấy hot work lặp lại, có stable typed boundary, independent parity và speed/memory evidence đúng workload. Financial backend, report backend và sampler backend là các identities khác nhau. Một route native không tự làm toàn RI native hoặc certified.

**Acceptance:** frozen bank/read-only results invariant theo allowed worker ordering; unsupported concurrency/resume fail trước evaluation; fixed-batch báo trajectory contract đúng; report không đổi optimizer RNG; RI disabled không tạo per-trial panels; failed work vẫn có compute bill. Giữ 5–8 GiB host guideline configurable và source-bound budget, không yêu cầu chuyển mọi report reducer sang Rust để hoàn thành RI.

---

<a id="s11"></a>
# 11. 12 work tracks tích hợp vào kế hoạch Q121 đang chạy

Không mở lại approved phases vô cớ; new tracks bind to actual source and prerequisite evidence. Q121 remains primary for economic correctness. Can start RI-01 inventory and pure numerical fixtures alongside ongoing Q121; merge changes only after affected contracts stable and owner approves. No simultaneous independent edits to accounting/scheduler/APF schemas. `VERIFIED_EXISTING` valid outcome with actual test evidence; avoid duplicate implementations. Each track deliver `ri-NN-report.md/json` per Q121 §35, mapping test IDs, status, source/wheel, evidence, benchmark, rollback. Scientific outcome separate from implementation pass. Missing optional external profile stays guarded; cannot downgrade required core without owner approval. Names RI phases local to companion, not package version or new Q121 phases.

| Track | Direct dependencies | Main Q121 linkage | Deliverable summary |
|---|---|---|---|
| RI-01 | approved checkout/source | 01/02/15/16 | source map, RFC disposition, scope freeze, integration/bench plan |
| RI-02 | 01; Q121 timing/result contracts | 02/03/04/05/08/15 | alignment + cost/sizing/error/result adapters |
| RI-03 | 02 clocks & data | 02/03/13 | state provider/tape + rule recipes + validity |
| RI-04 | 02/03 canonical path | 04/05/06/13 | state metrics, exact attribution, episode/DD/side |
| RI-05 | 04 + optional behavior evidence | 08/11/12/13 | mechanism/transition/state-response diagnostics |
| RI-06 | 03/04 + existing geometry | 13/15 | common panel, interaction, overlap/probes/channel |
| RI-07 | 03/06 + matured origin evidence | 03/15 | forward transfer/decay/policy hypothesis tests |
| RI-08 | 06/07; existing Mode4/5 | 15/16 | selector/scheduler adapters and frozen methodology |
| RI-09 | 04 + APF service | 13/14 | conditional APF and risk telemetry |
| RI-10 | 02/09; shared replay Q121 when applicable | 07/08/11/12/14/15 | causal allocation/slot policy, two assembly routes |
| RI-11 | Quick: 02/03/04; Research: 05/06; APF/forward: relevant 07/09/10 | 13/14/16 | headless reusable dossier/plots/docs; acceptance by §11.1 delivery slice |
| RI-12 | all mandatory tracks and relevant Q121 gates | 15/16 | independent suite, source/wheel, release candidate handoff |

<a id="v12-delivery"></a>
## 11.1 V1.2 — Mốc nghiệm thu theo luồng sử dụng, giữ 12 tracks

Tổ chức PR/work packages theo owner thực và các mốc dưới đây. Một track có thể đóng phần phục vụ Quick trước rồi tiếp tục phần Research/Forward; đây không là thêm phase hoặc hạ gate của capability chưa đủ evidence.

| Mốc | Luồng bắt buộc chạy được | Dependencies tối thiểu | Exit và giới hạn |
|---|---|---|---|
| RI-Q / Quick | Completed source/archive → per-output preflight/access → sealed context → attribution/episodes → numeric report + Markdown | RI-01, phần cần của 02/03/04/11; Q121 canonical path phù hợp | Public installed-package example; source/in-memory parity; missing population scoped. Không cần geometry, optimizer, APF hoặc ML để xem account report |
| RI-R / Research | Frozen trial ledger → shared diagnostics/catalog → common panel/geometry → hypotheses → missing-probe plan | RI-Q + RI-05/06, phần research của 11 | Same bank/roles/objective, source-backed hypotheses, retention known trước evaluation; không tự tuning hoặc đổi winner |
| RI-F / Forward | Registered origins/arms → existing evaluator/Mode4–5 → activation/outcome ledger → scientific verdict | RI-R + RI-07/08 và route prerequisites | Mature labels, common horizons, full attempts, economic/model uncertainty scope; negative/inconclusive có thể là kết quả đúng |
| RI-P / APF | Sealed portfolio + candidate → same-capital controls → state/size/resource → mixture hoặc qualified replay | RI-Q + RI-09; RI-10 khi có replay/policy request | Archive screening và shared-account evidence giữ result class khác; descriptive APF không chờ toàn RI-F |

Các mốc phát triển cùng public API: mỗi mốc có invocation Python/CLI, artifact dùng lại được từ notebook/portal và reviewer truy được một kết luận tới rows gốc. Physical module layout do owner binding quyết định, không yêu cầu microservice mới. Granular functions chỉ public khi signature/return type/compatibility đã ổn định; logical-operation catalogue là coverage map.

Preflight trả requested/qualified/deferred outputs, blockers, retention requirements và explicit missing-evidence plan. Partial report không mang badge “all RI/arb qualified”. Same metric/contract/cohort không đổi giá trị do chọn Quick hay Full; khi cohort/estimator thực sự khác, identity và nhãn cũng phải khác.

## RI-01 — Baseline, reuse and scope lock

Tasks: pin approved actual commit + core/native identities, toolchain/locks/import origins; inspect RFC module names & paths, actual aliases, existing diagnostic/environment/metric/selector contracts, latest Q121 work state; inventory open changes & protect workspace. Reproduce RFC symptoms #1…10 where accessible, classify `PRESENT/ALREADY_FIXED/CONFIG_MISUSE/DOC_GAP/NEEDS_REPRO`. No patch until clear public path and expected behavior. Identify actual alpha/archive assets allowed for pilots; note 15/19 study evidence not supplied. Register per-capability required/optional matrix, scientific claim rules, accepted defaults via ADR and small data packs + resource/bench plan. Deliver source binding map, RFC disposition, compatibility/metric change register, plan/data/coverage manifests. Exit: no invented API, source pin and owner review for scope; if no checkout mark BLOCKED_SOURCE, can run standalone math fixtures only. Rollback: no changes beyond separate evidence/workspace. Tests INT-01/02/03, ACC-01/02.

**V1.1 acceptance delta — RI-01:** Freeze diagnostic recipe/capability/benchmark mapping; register six pilot categories and source-bound actual assets, allowed scope and per-output coverage; baseline decision/claim vocabulary and control registry.

**Additional deliverables:** `ri_decision_contract.json`, `ri_pilot_registry.json`, updated coverage and benchmark manifests.

**Additional gate / IDs:** V11-01/02; data/role/contract and pilot coverage plan approved; no new Q121 phase.

**V1.2 integration delta — RI-01:** §2.1.1–2.1.3, §11.1, §12.4.1. Khóa actual owner/capability/source-doc snapshot, requested outputs và delivery slices; scope theo family/profile.

**Deliverables bổ sung:** Owner binding map, output dependency registry, delivery matrix và pilot registry. Dùng schema/artifact owner hiện có khi trùng chức năng; exact source binding và profile eligibility lưu rõ.

**Exit / test mapping:** V12-01, V12-60, V12-63, V12-64; [register V1.2](#v12-acceptance). Exit theo capability tuple và [delivery slice](#v12-delivery), giữ Q121 prerequisites và scientific verdict độc lập. Rollback vô hiệu hóa phần RI opt-in tương ứng, giữ original evidence/methodology.

## RI-02 — Canonical cross-endpoint evidence, clocks and hygiene

Tasks: reuse Q121 typed request/contract and result producers; resolve aliases/fees/timing/sizing exactly with one-fill tests; verify actual unsupported/domain failure statuses and no hidden trial loss; implement as-of adapters for interval/availability/role and multi-TF grid qualification; preserve original values/timestamps and actual economic path; export risk/cost fields only where authoritative. Protect actual policy decisions from client seeing exchange truth early. Supply exact 4h/8h boundary fixtures and observed vs stale hourly behavior. Deliver normalized timeline/schema mapping, fixture tests, route compatibility/error receipts, benchmark preparation. Exit: prefix future mutation and one-fill economics, same source/wheel contracts, existing timing defaults preserved/versioned. No data loader network. Rollback: adapter version/compat mode; preserve source archive. Tests CLK-01…08, INT-04/05/06, ACC-03.

**V1.1 acceptance delta — RI-02:** Export distinct start activity and realized event exposure fields with sampling/units and IDs, reference capital/flow basis; verify actual event/available/decision timestamps and coarse missing status.

**Additional deliverables:** timing/exposure schema + evidence capability map.

**Additional gate / IDs:** V11-04/05/06; flat-at-start intrabar test, no arbitrary PnL split.

**V1.2 integration delta — RI-02:** §2.1.1–2.4, §4.1.1, §5.4.2, §8.7. Nối per-output witnesses/current access; field-level terminal/flow validity, path identities và sealed snapshots.

**Deliverables bổ sung:** Qualification/retention plan, dependency refs, path/terminal schema mapping. Dùng schema/artifact owner hiện có khi trùng chức năng; exact source binding và profile eligibility lưu rõ.

**Exit / test mapping:** V12-01, V12-02, V12-03, V12-04, V12-05, V12-06, V12-07, V12-08, V12-10, V12-12, V12-33, V12-37, V12-44, V12-49, V12-51; [register V1.2](#v12-acceptance). Exit theo capability tuple và [delivery slice](#v12-delivery), giữ Q121 prerequisites và scientific verdict độc lập. Rollback vô hiệu hóa phần RI opt-in tương ứng, giữ original evidence/methodology.

## RI-03 — Regime tape and transparent model providers

Tasks: implement/reuse environment registry with axis/scope/namespace/data role; calendar importer and configurable causal OHLCV starter features/percentile; explicit unknown/warmup/stale, hysteresis and state duration; external tape/provider interface and model maturity, no default HMM fit. Separate descriptive/smoothed vs causal inference, verify entire fit and emit pipeline. Include pair/spread/factor/portfolio scope, carry/liquidity features optional when data available. Model revisions and transition reasons explicit. Deliver versioned specs, tape/schema, raw feature and threshold evidence, causal tests and recipe docs. Exit: label/tape prefix invariance, probabilities/unknown/clock validation, no future thresholds, no hardcoded symbols; no predictive claim. Rollback: disable provider adapter, keep prior state tape and original environment registry. Tests TAG-01…10, CLK-05/07.

**V1.1 acceptance delta — RI-03:** Register exclusive axes/joint cell and unknown rules, fixed state-mix scenario plans, optional features; no requirement for HMM or classifier forecast.

**Additional deliverables:** context/mix plan + state identity evidence.

**Additional gate / IDs:** V11-09/10/11; no future occupancy used in selector.

**V1.2 integration delta — RI-03:** §3.6–3.7, §7.3.2–7.3.3. Immutable tape trước; incremental providers có state/dedup/correction/resume gates; age/estimator/feature lineage.

**Deliverables bổ sung:** Provider state/capability manifest, snapshot fixtures, estimator and representation plan. Dùng schema/artifact owner hiện có khi trùng chức năng; exact source binding và profile eligibility lưu rõ.

**Exit / test mapping:** V12-14, V12-15, V12-16, V12-21, V12-22, V12-23, V12-27, V12-28, V12-29, V12-30, V12-31, V12-32, V12-49, V12-58; [register V1.2](#v12-acceptance). Exit theo capability tuple và [delivery slice](#v12-delivery), giữ Q121 prerequisites và scientific verdict độc lập. Rollback vô hiệu hóa phần RI opt-in tương ứng, giữ original evidence/methodology.

## RI-04 — Regime path/economics metrics

Tasks: implement five views and support-aware metric registry, canonical unitized returns, additive attribution and reconciliation including unknown/soft labels; conditional distribution/variance, floor support, episode/global DD, tails/PF/long-short/censored campaign path semantics; calendar annual metrics and no disconnected CAGR; return/FX/flow validity. Reuse metric and account facts; don't compute hidden risk. Deliver metric definitions + expected traces and output tables, public result examples. Exit: numerical golden tests, financial gates before conclusions, invalid/stale and all-loss concentration statuses. Rollback: separate conditional metrics version, no change `full_report` default. Tests MET-01…12, CLK-06/08.

**V1.1 acceptance delta — RI-04:** Add net vs positive/negative campaign vs exposure concentration, mix mean/variance and support-aware reference flow basis, exact same-cohort decomposition.

**Additional deliverables:** concentration and mix tables, denominator dictionary.

**Additional gate / IDs:** V11-03/07–11; distinguish cohort vs path; no path MDD from mix.

**V1.2 integration delta — RI-04:** §4.1.1, §5.4.3–5.4.4. Canonical populations/returns, terminal losses, recognition vs settlement và residual attribution.

**Deliverables bổ sung:** Field-validity matrix, economic/cash views và negative-outcome receipts. Dùng schema/artifact owner hiện có khi trùng chức năng; exact source binding và profile eligibility lưu rõ.

**Exit / test mapping:** V12-01, V12-02, V12-03, V12-04, V12-10, V12-11, V12-12, V12-13, V12-14, V12-38, V12-39, V12-41, V12-44, V12-48, V12-53, V12-60; [register V1.2](#v12-acceptance). Exit theo capability tuple và [delivery slice](#v12-delivery), giữ Q121 prerequisites và scientific verdict độc lập. Rollback vô hiệu hóa phần RI opt-in tương ứng, giữ original evidence/methodology.

## RI-05 — Mechanism diagnostics, transitions and action hypotheses

Tasks: opportunity/participation/exposure/conditional economics decomposition; use optional strategy-emitted opportunity/campaign refs and coverage, not fabricate. Active risk flags and per-family recipes; continuous state response bins, two-axis support, transition event study + age/recovery/censoring, long/short and costs. Create deterministic advice catalogue with competing explanations and next experiment. Include trend, reversion, grid/sparse and supported carry/option cases. No automatic strategy edits or exposure changes. Deliver mechanism panel, transition/response tables, per-family example dossier and limitations. Exit: exact mixture identity, no opportunity invented, overlapping transition support and causal event timestamps, negative control explanation. Rollback: read-only optional outputs. Tests MEC-01…08, MET-09/12.

**V1.1 acceptance delta — RI-05:** Implement exposure-adjusted edge reference contract, causal/realized activity, recovery with competing events, ID-level opportunity funnel, inventory surface, transition cost/ablation plans and family decision recipes.

**Additional deliverables:** mechanism/reference/recovery/funnel/inventory reports and experiment plans.

**Additional gate / IDs:** V11-03–08/12–18/30; evidence→hypothesis→controlled experiment or abstain for every applicable recipe.

**V1.2 integration delta — RI-05:** §5.4.2–5.4.4, §7.9, §9.2.2. Opportunity lifecycle/denominator và toàn-origin economics bridge; model assumptions nối actionable hypothesis.

**Deliverables bổ sung:** Opportunity definition/roster, bridge report, sensitivity refs và falsifiable hypotheses. Dùng schema/artifact owner hiện có khi trùng chức năng; exact source binding và profile eligibility lưu rõ.

**Exit / test mapping:** V12-04, V12-21, V12-31, V12-32, V12-33, V12-34, V12-35, V12-36, V12-37, V12-38, V12-39, V12-40, V12-41, V12-42, V12-52, V12-55, V12-63; [register V1.2](#v12-acceptance). Exit theo capability tuple và [delivery slice](#v12-delivery), giữ Q121 prerequisites và scientific verdict độc lập. Rollback vô hiệu hóa phần RI opt-in tương ứng, giữ original evidence/methodology.

## RI-06 — Param × Regime landscape, geometry and environment bridge

Tasks: map existing AlphaDiagnostics/geometry/Mode5 panel to sparse long table, typed active param identities, common bank/probe coverage; measure interaction/rank reversal/floor/LTM/regret using existing objective channels and support, weighted Jaccard/medoids/drift/conditional sensitivities; independent local schema probes and boundary flags; preserve all tries/invalid/pruned statuses, no hidden reruns. Define plan for missing evidence, freeze references and environment weights; implement read-only adapter to existing registry. Deliver common design manifest, panel/derived outputs, oracle/coverage reports and examples. Exit: additive vs interaction controls, all-losing/empty basin, conditional geometry and boundary cases; no auto winner/Mode decision. Rollback: keep existing selector/geometry outputs, optional new axis. Tests PAR-01…12.

**V1.1 acceptance delta — RI-06:** Extend existing geometry with common-bank adaptive opportunity gap, typed context transfer and entry/exit/sizing interaction probes; no hard threshold or auto tuning.

**Additional deliverables:** gap/transfer/intervention plan and coverage.

**Additional gate / IDs:** V11-19–23; additive/interaction and nonlinear utility controls, no missing fill-zero.

**V1.2 integration delta — RI-06:** §2.4, §6.8, §10.4. Panel giữ path scopes; refinement/null/crossfit controls, registry reuse, retention và frozen-bank capability.

**Deliverables bổ sung:** Partition/bank/gap-control report, qualified panel/channel manifest. Dùng schema/artifact owner hiện có khi trùng chức năng; exact source binding và profile eligibility lưu rõ.

**Exit / test mapping:** V12-05, V12-06, V12-08, V12-17, V12-18, V12-19, V12-20, V12-54, V12-56, V12-59, V12-61; [register V1.2](#v12-acceptance). Exit theo capability tuple và [delivery slice](#v12-delivery), giữ Q121 prerequisites và scientific verdict độc lập. Rollback vô hiệu hóa phần RI opt-in tương ứng, giữ original evidence/methodology.

## RI-07 — Forward transfer and time-edge research

Tasks: matured origin/label/activation records, response target vs anchor, no-state/persistence/feature controls and PIT learning; common fixed-horizon evaluation + selection/confirm roles, purge/embargo; paired block/cluster uncertainty and minimum effect; forward transfer, decay by age, novelty/transition cost/abstention; implement positive/null/delay controls. Do not require adaptive win. Explicitly recheck old regime lab findings A01…A16 applicability, no reusing invalid old result as proof. Deliver frozen origin/eval plan, evidence ledger, benchmark table and claim/advice scope. Exit: no backdated params, mature label selection, actual forward target and cost units, null/positive controls, no unregistered changes using holdout. Rollback: no active policy, keep static/calendar baseline. Tests FWD-01…12.

**V1.1 acceptance delta — RI-07:** Separate conditional parameter quality vs whole-horizon policy value; group origins, purge target intervals, response-first comparator without requiring regime forecast; four controls and positive harness.

**Additional deliverables:** origin grouping + paired policy ledger, registered null/positive/cost controls.

**Additional gate / IDs:** V11-24–30; actual waiting/migration included; no claims from different horizons, maturity or null labels.

**V1.2 integration delta — RI-07:** §7.3.2–7.3.3, §7.8–7.9. Response/full-feature controls, confirmation/look lineage, failure-preserving comparisons và profile sensitivity.

**Deliverables bổ sung:** Response/representation plans, look ledger, scoped comparison result. Dùng schema/artifact owner hiện có khi trùng chức năng; exact source binding và profile eligibility lưu rõ.

**Exit / test mapping:** V12-11, V12-13, V12-14, V12-15, V12-16, V12-17, V12-18, V12-20, V12-21, V12-22, V12-23, V12-24, V12-25, V12-26, V12-29, V12-40, V12-42, V12-43, V12-45, V12-55, V12-62; [register V1.2](#v12-acceptance). Exit theo capability tuple và [delivery slice](#v12-delivery), giữ Q121 prerequisites và scientific verdict độc lập. Rollback vô hiệu hóa phần RI opt-in tương ứng, giữ original evidence/methodology.

## RI-08 — Existing Mode4/Mode5 coupling, no new optimizer

Tasks: verify alias mapping & meta label observer capability for actual route; integrate `RegimeChannelAdapter` into current registry with same channel/reference/support; preserve Mode5 diagnostics-first and fixed static calibration semantics, Mode4 per-fold causal and samplers/pruning. Add optional context-aware selection/trigger plan through current scheduler if certified; explicit fit_ready/migration, incumbent, fallback, all attempts counts and actual activation. Registered S0/S1/C0/C1/T0/T1 controls where appropriate; actual continuous account deployment for CONTINUOUS_POLICY_EVALUATION under §2.4, no fixed-point fabricated fills. Budget fair and audit full; no new default mode or hidden fit. Deliver actual public API examples, selector/cost parity, decisions/trial ledger and scope. Exit: disabled context reproduces existing canonical contract, future data mutation cold/warm, correct observer statuses/attempts, no untested route alias; confirm scientific verdict independent from implementation pass. Rollback: disable opt-in context/trigger, preserve old mode and data roles. Tests WFO-01…08, FWD-03/08/10/12, INT-07/08.

**V1.1 acceptance delta — RI-08:** Bind optional response/selection plan to existing Mode4/5, keep methodology/defaults, actual activation/attempts; preserve baseline and paired policy controls.

**Additional deliverables:** source-bound API and selector/activation receipts.

**Additional gate / IDs:** V11-24–29/31; no automatic mode decision, new optimizer or policy activation.

**V1.2 integration delta — RI-08:** §2.4, §7.8, §10.4. Preserve Mode4/5 reset/continuous handoff; transitive access, completed decisions, scheduler/resume scope.

**Deliverables bổ sung:** Path/decision receipts, scheduler matrix, winner/report invariance. Dùng schema/artifact owner hiện có khi trùng chức năng; exact source binding và profile eligibility lưu rõ.

**Exit / test mapping:** V12-05, V12-06, V12-08, V12-09, V12-24, V12-26, V12-30, V12-52, V12-57, V12-58, V12-62; [register V1.2](#v12-acceptance). Exit theo capability tuple và [delivery slice](#v12-delivery), giữ Q121 prerequisites và scientific verdict độc lập. Rollback vô hiệu hóa phần RI opt-in tương ứng, giữ original evidence/methodology.

## RI-09 — APF contextual analytics and risk telemetry

Tasks: extend APF with context argument and same returns/capital normalization; conditional dependence/log, simple covariance/DR/VarRed/ES/RC/co-exceedance, baseline-stress vs own tail, P0/Pcash/Pnew and regime delta attribution; actual risk snapshots, shock-distance if Q121 risk profile supports; stale and sampled minima statuses; cross-stage comparison via sealed snapshots. Don't create duplicate portfolio analyzer. Deliver APF context dossier and telemetry fields/profile map, actual archive/frames public tests. Exit: aligned cohort PSD guards, signed contributions, finite-tail name, risk formulas via authority, no artificial shared account. Rollback: APF unconditional existing path unchanged. Tests APX-01…08, RSK-01…04, MET-05/08.

**V1.1 acceptance delta — RI-09:** Add within/between covariance & signed RC using common population moments, within-state/global-crisis/own-tail distinction; extend APF with actual profiles and uncertainty.

**Additional deliverables:** risk decomposition/tail tables and APF references.

**Additional gate / IDs:** V11-32–35; reconcile total moments and contributions, guard stale/short evidence.

**V1.2 integration delta — RI-09:** §4.1.1, §7.9, §8.6–8.7. APF state×size×resources, observed-cohort limits, as-known/restated stage comparison và first divergence.

**Deliverables bổ sung:** Contribution/resource refs, stage-discrepancy dossier. Dùng schema/artifact owner hiện có khi trùng chức năng; exact source binding và profile eligibility lưu rõ.

**Exit / test mapping:** V12-12, V12-13, V12-42, V12-44, V12-45, V12-46, V12-47, V12-48, V12-49, V12-50, V12-51, V12-62, V12-63; [register V1.2](#v12-acceptance). Exit theo capability tuple và [delivery slice](#v12-delivery), giữ Q121 prerequisites và scientific verdict độc lập. Rollback vô hiệu hóa phần RI opt-in tương ứng, giữ original evidence/methodology.

## RI-10 — Causal allocation experiments and slot-aware portfolio replay

Tasks: reuse existing risk allocator/target policy path, implement explicit return-mixture vs joint replay API (or adapters), comparator equal/fixed/inv-vol/ERC with past data, active-vol challenger only, risk/cash/cost/turnover semantics, explicit slot resource/campaign/entry/expiry/reservations and hedge/protective orders; actual fill feedback and no boarding from historical positions; tie-break causality. If joint replay tuple not certified yet, implement guard and mixture/plan only; don't claim mandatory joint execution passed until Q121 prereqs and real route. Deliver allocation plan/snapshot, slot traces, controlled same-capital replay or blocked profile evidence, no duplication. Exit: no full-sample vol/cov, causal weights, no artificial funding twice, actual order/risk state and no mid-trade leakage. Rollback: opt-in allocation/slot policies, default prior behavior. Tests ALC-01…08, INT-06/09, APX-04.

**V1.1 acceptance delta — RI-10:** Use reference and ablation replay plans through qualified Q121 routes, actual slot/capital/hedge feedback and same-capital controls; descriptive analytics independent from gated joint replay.

**Additional deliverables:** policy and capacity comparison traces or profile-specific blocker.

**Additional gate / IDs:** V11-18/26/29/35; no mixture-only certificate or artificial risk changes.

**V1.2 integration delta — RI-10:** §5.4.2–5.4.4, §8.6–8.7, §10.4. Qualified package/policy replay, same-capital size scenarios, actual feedback; Q121 resource/slot authority.

**Deliverables bổ sung:** Origin/package outcome ledger, policy/profile replay receipts hoặc blockers. Dùng schema/artifact owner hiện có khi trùng chức năng; exact source binding và profile eligibility lưu rõ.

**Exit / test mapping:** V12-35, V12-36, V12-37, V12-38, V12-40, V12-43, V12-46, V12-47, V12-48, V12-50, V12-56, V12-62; [register V1.2](#v12-acceptance). Exit theo capability tuple và [delivery slice](#v12-delivery), giữ Q121 prerequisites và scientific verdict độc lập. Rollback vô hiệu hóa phần RI opt-in tương ứng, giữ original evidence/methodology.

## RI-11 — Dossier, headless visualization and usability

Tasks: consistent report/schema export, top-level explanation + evidence IDs and support; chart-ready tables; optional new institutional theme, axes labels/color limits/censor warnings and headless save/ownership; quick/research/audit output budget, no implicit optimizer; folder/in-memory/CLI/no portal hard dependency; existing plots compat or explicit migration. Deliver figure examples on synthetic and allowed real artifacts, notebook/CLI examples, output manifests. Exit: same numeric inputs across presentations, no invalid data beautification, no plt.show blocking headless, no leaked figures or global config, artifact atomicity. Rollback: opt-in theme/plot new methods, keep prior API. Tests VIZ-01…06, INT-10, ACC-04.

**V1.1 acceptance delta — RI-11:** Expose three workflows and logical operations in same service; decision records with evidence links, failure episode explorer, all extra panels/export and statuses; no implicit optimize/plot-side economics.

**Additional deliverables:** decision report, API examples and chart manifests.

**Additional gate / IDs:** V11-36–39; consistent numeric results across source adapters, missing data explicit.

**V1.2 integration delta — RI-11:** §9.1.2, §9.2.2, §11.1. Quick với minimal dependencies; hypotheses tách choice; adapter/preset parity, vintages/confirmation history visible.

**Deliverables bổ sung:** Public examples, hypothesis/reviewer views và workflow artifacts. Dùng schema/artifact owner hiện có khi trùng chức năng; exact source binding và profile eligibility lưu rõ.

**Exit / test mapping:** V12-01, V12-02, V12-06, V12-07, V12-09, V12-24, V12-25, V12-26, V12-49, V12-50, V12-51, V12-52, V12-53, V12-54, V12-55, V12-59, V12-60, V12-61, V12-64; [register V1.2](#v12-acceptance). Exit theo capability tuple và [delivery slice](#v12-delivery), giữ Q121 prerequisites và scientific verdict độc lập. Rollback vô hiệu hóa phần RI opt-in tương ứng, giữ original evidence/methodology.

## RI-12 — Independent review, performance, qualification and handoff

Tasks: run requirement coverage matrix over actual public routes + installed wheel, independent oracles/mutation, no-leakage suite on cold/warm, real alpha targeted pilots from available artifacts, conformance for economics/APF/Q121 unchanged; benchmark registered workload/retention and negative paths, dependency/import/optional extras; check every guide decision mapped, no schema-only claim; docs and source review receipts. Final experimental verdicts may be negative/insufficient; no forced performance lift. Deliver `ri_capability_matrix.json`, full test result manifest, phase reports, benchmark, migration/rollback, review-ready release candidate, no publish/merge without authorization. Exit: mandatory valid coverage and no unresolved in-scope correctness defect; optional external profile blocked separately; actual code/version, all evidence on final candidate hash. Rollback: revert RI opt-in paths with approved artifacts, not Q121 core unrelated. Tests all applicable IDs and Q121 regression gates.

**V1.1 acceptance delta — RI-12:** Run old + V1.1 coverage and numerical controls, scientific usability pilots from §12.4, independent reviewer records, actual public wheel/benchmark and no-leakage tests. Not require positive strategy effect.

**Additional deliverables:** `ri_scientific_usability_report.md/json`, reviewed evidence index, updated qualification.

**Additional gate / IDs:** V11-01–40 as applicable; mandatory core examples and documented blockers, no unsupported feature promoted.

**V1.2 integration delta — RI-12:** §11.1, §12.4.1–12.7. Applicable gates trên final source/wheel; provider/scheduler/profile controls, Q121 pilots và claim correctness.

**Deliverables bổ sung:** Coverage/delivery qualification, reference-vs-engine evidence manifest. Dùng schema/artifact owner hiện có khi trùng chức năng; exact source binding và profile eligibility lưu rõ.

**Exit / test mapping:** V12-20, V12-27, V12-30, V12-45, V12-56, V12-57, V12-58, V12-59, V12-60, V12-61, V12-62, V12-63, V12-64; [register V1.2](#v12-acceptance). Exit theo capability tuple và [delivery slice](#v12-delivery), giữ Q121 prerequisites và scientific verdict độc lập. Rollback vô hiệu hóa phần RI opt-in tương ứng, giữ original evidence/methodology.

---

<a id="s12"></a>
# 12. Acceptance tests — requirement register, not executed QuantBT results

Each record below maps to actual implementation test IDs, capability tuple, dataset, source hash, oracle, expected vs actual, status. Tiny deterministic fixtures first; real pilot and statistical inference separate. Reuse existing tests where equivalent and prove route; do not count overlapping requirements as independent coverage. Mutation tests deliberately break one condition (e.g. future as-of, fee factor, observer disabled, stale snapshot). No test passes by calling same tested function for expected. Independent numerical examples at end validated by standalone script, not engine tests.

| ID | Fixture / assertion | Track |
|---|---|---|
| CLK-01 | 4h open 00:00 close04:00; no OHLC availability at03:00; row label03:00 close-phase only | 02 |
| CLK-02 | 8h/1D/irregular session/DST; true interval end and explicit latency, no +7h default | 02 |
| CLK-03 | Same timestamp two phases; later delivered event cannot enter earlier callback; source order | 02 |
| CLK-04 | Position remains open while stale valuation/flat returns; exposure retained, no fabricated 1h MTM | 02 |
| CLK-05 | Mutate future raw bars and revisions; all prior eligible feature/label/decision prefix invariant | 02,03 |
| CLK-06 | Cashflow events exactly once across 1h/1D aggregation for the same event/state tape; no ffill funding amount | 02,04 |
| CLK-07 | Delayed provider model-ready/feature availability; unknown until eligible, no backfill | 03 |
| CLK-08 | Coarse interval crossing transition without fine marks; mixed/unallocated or declared sampling, no invented subinterval PnL | 02,04 |
| TAG-01 | Calendar preset exact dates supplied, role descriptive; future episode end inaccessible to policy | 03 |
| TAG-02 | ER monotonic=1, oscillating return-to-start=0, constant denominator undefined | 03 |
| TAG-03 | EMA/RV/DD seed/warmup/positive domain and missing validity; signed spread handled separately | 03 |
| TAG-04 | Past percentile ties/empty support; changing future extreme doesn't alter threshold | 03 |
| TAG-05 | Confirmation h=3; first two raw signals not backdated; effective transition third eligible | 03 |
| TAG-06 | Multiple axes scopes and soft vectors; exclusive sum1 within axis, not across axes; unknown preserved | 03 |
| TAG-07 | New model namespace permutes states; no false market transition; mapping revision explicit | 03 |
| TAG-08 | HMM/filter fixture with fixed past fit; smoother and full-sample fit rejected as decision inputs (if enabled) | 03 |
| TAG-09 | Predicted funding vs final, PIT universe membership, missing quote/option marks | 03 |
| TAG-10 | Forecast Brier/log loss and persistence control with matured targets, no latent self-label accuracy claim | 03,07 |
| MET-01 | Net PnL by hard state + unknown sums to total; soft weights also conserve | 04 |
| MET-02 | External deposits/withdrawals and FX; exact TWR or explicit approximation/blocked | 04 |
| MET-03 | +10%,−20%,+10%; selected A growth21%, actual −3.2%, global MDD20%; no stitched curve as account | 04 |
| MET-04 | Opening anchor + global HWM; local episode DD distinct from inherited underwater, gaps/censor | 04 |
| MET-05 | Conditional population variance decomposes within/between; weighted vs sample estimator explicit | 04,09 |
| MET-06 | Conditional Sharpe zero variance and short sample; no disconnected CAGR/Calmar, no automatic VALID | 04 |
| MET-07 | Sortino all observations denominator, Omega/PF denominator guard, daily vs campaign vs return PF distinct | 04 |
| MET-08 | Weighted ES ties and fractional boundary mass, support flags | 04,09 |
| MET-09 | All negative PnLs -> no positive concentration, signed loss shares; no profit label | 04,05 |
| MET-10 | Funding/debt/receipt/option carry attribution no double count, unknown cashflow component residual | 04 |
| MET-11 | Bankruptcy/nonpositive NAV; log invalid and terminal preserved, no epsilon clip | 04 |
| MET-12 | Reversal/multi-fill/censored campaign MFE/MAE on actual path, no fake intrabar excursion | 04,05 |
| MEC-01 | Active2/10, inactive cash/borrow return; exact weighted mean, no inference activity from returns | 05 |
| MEC-02 | No opportunity tape -> missing counts; actual attempts/fills/rejects counts reconcile | 05 |
| MEC-03 | Same PnL different exposure/time or state duration; descriptive efficiency and denominators differ | 05 |
| MEC-04 | Gross positive/net negative fixture with fees, separate spread/fees; no automatic retune | 05 |
| MEC-05 | Continuous response bins fitted dev, out-of-range and sparse interaction flagged | 05 |
| MEC-06 | Two overlapping transition windows with censor; effective sample count and prior windows descriptive | 05 |
| MEC-07 | State entry vs carry-in campaign results and delayed confirmation/actual fills; no resetting PnL | 05 |
| MEC-08 | Family-specific fields missing vs supported; advice links evidence and competing explanations, no auto action | 05 |
| PAR-01 | Additive panel S_I=0; rank stable despite state mean shift | 06 |
| PAR-02 | Crossed panel interaction>0 and rank reversal; exact weighted sum of components | 06 |
| PAR-03 | Common bank and masks; invalid/pruned/failed candidates never turned into0 or dropped silently | 06 |
| PAR-04 | Weighted Jaccard and empty-empty undefined; all losing top20% not robust basin | 06 |
| PAR-05 | TPE duplicate density vs reference bank measure; inactive conditional params hash same | 06 |
| PAR-06 | Mixed categorical/log/integer feasibility, no invalid arithmetic centroid deployment | 06 |
| PAR-07 | Two basins with valley center; medoid/actual probes only; missing support | 06 |
| PAR-08 | Boundary optimum vs truncation/fragility; no hard auto penalty, expansion new dev revision | 06 |
| PAR-09 | Finite differences sign and cross interaction, infeasible perturbations flagged | 06 |
| PAR-10 | Singular covariance cloud misses active direction; independent schema probes catch sharp loss | 06 |
| PAR-11 | Lower-tail mean vs quantile and fixed reference regret; no candidate-specific regime dropping | 06 |
| PAR-12 | Same continuous path grouped by regime vs reset study distinct; no compressed candles or rerun hidden | 06 |
| FWD-01 | Same regime response descriptive, null future relative edge; cannot auto adaptive recommendation | 07 |
| FWD-02 | Known state predicts planted relative advantage with latency/cost; correct sign and units (synthetic) | 07 |
| FWD-03 | Target matures after cutoff; exclude overlapping/unmatured labels, embargo | 07,08 |
| FWD-04 | Feature vs response residual injected error; similarity uses origin context | 07 |
| FWD-05 | Future episode duration unknown; fixed horizon, not future end; censored counted | 07 |
| FWD-06 | Unknown/novel state -> prior/incumbent, not fabricated supported switch | 07 |
| FWD-07 | Transition cost > relative advantage -> keep; no double cost if already net | 07 |
| FWD-08 | Initial params selected after start; activation waits until fit/indicator ready | 07,08 |
| FWD-09 | Model revision alone no endogenous trigger; no reordering origin windows | 07 |
| FWD-10 | Same-budget calendar/context/factorial timing arms execute their intended logic, distinct schedule when control triggers differ, no copied schedule; legitimate identical actions allowed | 07,08 |
| FWD-11 | Block/episode resampling preserves common shocks, CI/materiality/insufficient statuses and multiplicity | 07 |
| FWD-12 | Future mutation plus refit/pruning/cache checks, whole procedure roles, holdout never updates rule | 07,08 |
| WFO-01 | Meta active/shadow observer required; disabled guard/error, attempts vs mature vs switches | 08 |
| WFO-02 | Actual `intrabar` alias and public route lowering; unsupported combo explicit, no silent disable | 08 |
| WFO-03 | Mode4 per-fold causal vs context-disabled same eligible candidate sequence/economics | 08 |
| WFO-04 | Mode5 allowed environment channel same frozen metrics, no full-sample holdout claim | 08 |
| WFO-05 | Actual migration wait-flat/replan with pending orders, debt and fill feedback; no resets | 08 |
| WFO-06 | Domain infeasible trial distinct from economic loss, pruned, engine crash; no fake utility | 08 |
| WFO-07 | Selected score/audit same contract and retention parity, every trial/attempt preserved | 08 |
| WFO-08 | Negative/inconclusive empirical result can pass framework; invalid or silent-off cannot | 08 |
| APX-01 | Aligned log dependence/simple allocation returns; weighted logs wrong in mixture | 09 |
| APX-02 | Conditional common sample covariance PSD, pairwise N/missing distinct, cache invalidated | 09 |
| APX-03 | Low global corr/high stress co-loss; finite q metric not asymptotic λ; small tail support | 09 |
| APX-04 | P0/Pcash/Pnew same capital; regime attribution of path delta, no per-state reset | 09,10 |
| APX-05 | Signed risk contribution sums volatility; hedges allowed; DR/VarRed denominator labels | 09 |
| APX-06 | Clone/lineage aliases and stage overlap guards, no row-number correlation | 09 |
| APX-07 | Folder/frames same normalization and context scope; sealed revision/flow unknown | 09 |
| APX-08 | Candidate low corr but shared collateral/venue crowding warning, no auto capital or score mutation | 09 |
| RSK-01 | Positive NAV but insufficient currency, risk fields from Q121; no available margin as cash | 09 |
| RSK-02 | Coarse sampled risk not exact hourly min; missing marks/coverage explicit | 09 |
| RSK-03 | Simple isolated long root and exact coherent hedge price scenario, different basis stress | 09 |
| RSK-04 | Nonmonotone/unsupported shock path returns bounds/status, no infinite safety; expected liquidation negative control | 09 |
| ALC-01 | Causal prior-only vol/cov/mean/threshold, future suffix mutation weights unchanged | 10 |
| ALC-02 | Dormant zero vol no infinite weight; activity variance decomposition; no covariance from mismatched active slices | 10 |
| ALC-03 | ERC constrained residual and infeasible plan status, weights/cash/turnover semantics | 10 |
| ALC-04 | Mixture vs joint replay divergence with shared margin/impact/state; no synthetic NAV shared claim | 10 |
| ALC-05 | Entry rejected slot, signal expires; no mid-trade boarding from standalone positions | 10 |
| ALC-06 | Partial entry/cancel pending/reversal, actual campaign reservation and release; no overbook | 10 |
| ALC-07 | Hedge/reduce-risk while full slots must remain eligible subject risk contract, no deadlock | 10 |
| ALC-08 | Deterministic FIFO/tie-break and as-of tilt, actual turnover/cost no double counting | 10 |
| VIZ-01 | Headless save/return figure/show false and ownership close, no global backend/theme mutation | 11 |
| VIZ-02 | Correlation −1/+1 range, zero center and invalid hatch, no clipped contrast | 11 |
| VIZ-03 | Nonpositive NAV/invalid metric visual shows warning; no epsilon or misleading log | 11 |
| VIZ-04 | Multiple axes/data roles/transition labels align availability, no future label presented causal | 11 |
| VIZ-05 | Auto layout long labels/large matrix pagination, figure budget and retained extrema | 11 |
| VIZ-06 | Chart numeric values reconcile source tables; plot no optimizer call | 11 |
| INT-01 | Approved baseline source/wheel/import mapping and actual symbols, no duplicate authority | 01,12 |
| INT-02 | RFC finding status tied repro/actual behavior; preserve existing Q121 tests | 01,12 |
| INT-03 | Disabled RI legacy public result/schema/metrics defaults unchanged or versioned migration | 01,12 |
| INT-04 | One-way fee/legacy alias, 2000 notional×4bps=0.8; funding actual events no double debit | 02 |
| INT-05 | Sizing 500 vs intentionally 250 from two typed fractions; no ambiguous scaling or false linearity | 02 |
| INT-06 | Cross-endpoint same contract/facts parity, different execution paths explain divergence; no force NAV match | 02,10 |
| INT-07 | Real policy uses actual fills/receipts not raw-price synthetic feedback; first divergence | 08,12 |
| INT-08 | Mode1/4/5 data roles/registry/pruning and trial identities unchanged, not redefined for RI | 08 |
| INT-09 | Multi-TF actual order/portfolio/arb/option supported tuple public route, capability guard | 10,12 |
| INT-10 | Notebook/CLI/portal wrapper same numeric digest, read-only archives, optional deps lazy | 11,12 |
| ACC-01 | Acceptance-data & coverage manifest with opening state, valid scope, independent oracle and known limitations | 01,12 |
| ACC-02 | Test/benchmark budget frozen, no unapproved phase scope/default change | 01,12 |
| ACC-03 | Sparse long-horizon events, cached context invalidation on source/model/roles, no finance or state reset | 02,12 |
| ACC-04 | Chunked export cancel/partial, JSON null reasons, durable commit, no stale watermark mixing | 11,12 |
| ACC-05 | Existing fast paths no RI overhead beyond approved budget; RI reducers scale with actual work/retention | 12 |
| ACC-06 | Independent oracle vs actual public installed package, profile-specific evidence, tests not run not pass | 12 |

This register extends Q121 requirements, not replace the 310 V1.4 records. Some overlap deliberately gives direct RI traceability; don't add counts to public marketing. Before release run relevant Q121 regressions, including HDA/LEG/ATM/CAU/ECO/ACC from V1.4. Source code/final wheel tests are not executed in this document. All required claims need `CONFORMANCE_PASS`; observed-data integration and empirical calibration are separately qualified.

## 12.1 Numerical oracle đã chạy độc lập

35 probes dùng arithmetic và reference code Python standard library, kiểm các ví dụ/identities đã nêu. Không import QuantBT, không chạy market data, không chứng nhận feature integration hoặc regime edge. Các oracle được viết riêng để agent có expected values nhỏ; actual unit/integration tests phải bind vào public paths và policy versions. Kết quả 35/35 pass trong lượt biên soạn. Không cộng chúng vào số actual engine tests.

```python
"""Small independent arithmetic/reference probes; no QuantBT import or market data."""
import json
import math
from statistics import mean

results = []

def eq(a, b):
    return math.isclose(a, b, rel_tol=1e-10, abs_tol=1e-12)

def check(name, actual, expected):
    if isinstance(expected, (int, float)) and not isinstance(expected, bool):
        assert eq(actual, expected), (name, actual, expected)
    else:
        assert actual == expected, (name, actual, expected)
    results.append(dict(id=name, actual=actual, expected=expected,
                        status="PASS_REFERENCE_ONLY"))

def er(p):
    den=sum(abs(b-a) for a,b in zip(p,p[1:]))
    return abs(p[-1]-p[0])/den if den else None

def rank_past(past, current):
    return (sum(x<current for x in past)+.5*sum(x==current for x in past))/len(past)

def meanvar(x):
    m=mean(x); return m,mean([(v-m)**2 for v in x])

def interaction(U):
    # Equal design and state weights, complete balanced panel only.
    m,n=len(U),len(U[0]); rm=[mean(row) for row in U]
    cm=[mean([U[i][j] for i in range(m)]) for j in range(n)]
    mu=mean(rm)
    total=mean([(U[i][j]-mu)**2 for i in range(m) for j in range(n)])
    inter=mean([(U[i][j]-rm[i]-cm[j]+mu)**2 for i in range(m) for j in range(n)])
    return total,mean([(a-mu)**2 for a in rm]),mean([(a-mu)**2 for a in cm]),inter

def weighted_jaccard(A,B,w):
    den=sum(w[i] for i in A|B)
    return sum(w[i] for i in A&B)/den if den else None

def lower_tail(x,w,alpha):
    remain=alpha; acc=0.
    for v,weight in sorted(zip(x,w)):
        take=min(weight,remain); acc+=take*v; remain-=take
        if remain<=1e-12: break
    assert remain<=1e-12
    return acc/alpha

def dd(path):
    return max(1-x/max(path[:i+1]) for i,x in enumerate(path))

# Availability / state arithmetic
check('O01_ER_MONOTONIC',er([1,2,3,4]),1.)
check('O02_ER_ROUNDTRIP',er([1,2,1]),0.)
check('O03_ER_CONSTANT',er([1,1,1]),None)
check('O04_PAST_PERCENTILE_TIES',rank_past([1,2,2,4],2),.5)
# Causal 3 confirmations, no backdate; independent state machine sketch.
s='A'; pending=None; n=0; states=[]
for raw in ['A','B','B','B','A']:
    if raw==s: pending=None; n=0
    elif raw==pending: n+=1
    else: pending=raw; n=1
    if n>=3: s=raw; pending=None; n=0
    states.append(s)
check('O05_CONFIRMATION',states,['A','A','A','B','B'])
# TWR around mid-period deposit.
check('O06_TWR_WITH_FLOW',(110/100)*(176/160)-1,.21)
# Additive PnL and soft exclusive weights.
p=[10.,-22.,8.8]; A=[1.,0.,1.]
check('O07_HARD_PNL_CONSERVATION',sum(x*w for x,w in zip(p,A))+sum(x*(1-w) for x,w in zip(p,A)),sum(p))
A=[.2,.6,.7]
check('O08_SOFT_PNL_CONSERVATION',sum(x*w for x,w in zip(p,A))+sum(x*(1-w) for x,w in zip(p,A)),sum(p))
r=[.1,-.2,.1]
check('O09_MASKED_A_GROWTH',math.prod(1+r[i] for i in [0,2])-1,.21)
check('O10_CONTINUOUS_GROWTH',math.prod(1+x for x in r)-1,-.032)
check('O11_CONTINUOUS_DD',dd([100,110,88,96.8]),.2)
check('O12_EPISODE_LOCAL_DD',dd([88,96.8]),0.)
# Conditional variance exact decomposition and exposure activity.
groups=[[.01,.03],[-.01,-.03]]; whole=sum(groups,[]); m,var=meanvar(whole)
within=mean([meanvar(g)[1] for g in groups]); between=mean([(mean(g)-m)**2 for g in groups])
check('O13_VARIANCE_WITHIN_BETWEEN',within+between,var)
check('O14_ACTIVITY_MEAN',.2*.01+.8*(-.001),mean([.01]*2+[-.001]*8))
check('O15_ACTIVITY_VARIANCE',.2*.8*(.01-(-.001))**2,meanvar([.01]*2+[-.001]*8)[1])
check('O16_ES_FRACTIONAL',-lower_tail([0,-1,-3,-9],[.25]*4,.375),7.)
check('O17_PROFIT_CONCENTRATION',max(6,4)/(6+4),.6)
check('O18_ALL_LOSS_STATUS',None if sum(max(x,0) for x in [-1,-2])==0 else 0,None)
# Landscape and relative ranking.
U=[[.10,-.10],[.05,-.15]]
t,pv,sv,i=interaction(U)
check('O19_ADDITIVE_INTERACTION',i,0.)
check('O20_INTERACTION_DECOMPOSITION',pv+sv+i,t)
U=[[.10,-.15],[.05,-.10]]
t,pv,sv,i=interaction(U)
check('O21_CROSS_INTERACTION',i,.000625)
check('O22_RANK_REVERSAL',(U[0][0]-U[1][0])*(U[0][1]-U[1][1])<0,True)
check('O23_WEIGHTED_JACCARD',weighted_jaccard({0,1},{1,2},[.2,.3,.5]),.3)
check('O24_EMPTY_BASIN',weighted_jaccard(set(),set(),[.2,.3,.5]),None)
check('O25_LOWER_UTILITY_TAIL',lower_tail([.01,.90,.91,.92],[.25]*4,.25),.01)
# As-of matured labels and economic cost gate.
check('O26_MATURITY',[m for m in [2,5,8] if m<=5],[2,5])
check('O27_NO_SWITCH_AFTER_COST',.001-.0015>.0001,False)
# APF and isolated-linear scenario boundary.
check('O28_MIX_SIMPLE',.5*.5+.5*(-.5),0.)
check('O29_LOG_MIX_WRONG',math.expm1(.5*math.log1p(.5)+.5*math.log1p(-.5)),math.sqrt(.75)-1)
# two equal-vol sleeves, zero covariance, w=(.5,.5)
vol=math.sqrt(.5**2*.04+.5**2*.04)
check('O30_DR',(.5*.2+.5*.2)/vol,math.sqrt(2))
check('O31_RISK_CONTRIBUTION_SUM',2*(.5*.04*.5)/vol,vol)
check('O32_VARRED_REFERENCE',1-vol**2/.04,.5)
# long q=2 P=100 E=50 mm fraction=0.05; no fees, isolated fixed units.
q,P,E,m=2,100,50,.05
shock=(E-m*q*P)/(q*P*(1-m))
check('O33_ISOLATED_SHOCK_ROOT',E-q*P*shock,m*q*P*(1-shock))
check('O34_FEE_ONE_WAY',2000*4/10000,.8)
check('O35_INTENTIONAL_SIZING',1000*.5*.5,250.)
print(json.dumps({'status':'ARITHMETIC_REFERENCE_ONLY_NOT_ENGINE_TESTS','count':len(results),'passed':len(results),'results':results},ensure_ascii=False,indent=2,allow_nan=False))

```

Kết quả đầy đủ:

```json
{
  "status": "ARITHMETIC_REFERENCE_ONLY_NOT_ENGINE_TESTS",
  "count": 35,
  "passed": 35,
  "results": [
    {
      "id": "O01_ER_MONOTONIC",
      "actual": 1.0,
      "expected": 1.0,
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "O02_ER_ROUNDTRIP",
      "actual": 0.0,
      "expected": 0.0,
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "O03_ER_CONSTANT",
      "actual": null,
      "expected": null,
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "O04_PAST_PERCENTILE_TIES",
      "actual": 0.5,
      "expected": 0.5,
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "O05_CONFIRMATION",
      "actual": [
        "A",
        "A",
        "A",
        "B",
        "B"
      ],
      "expected": [
        "A",
        "A",
        "A",
        "B",
        "B"
      ],
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "O06_TWR_WITH_FLOW",
      "actual": 0.2100000000000002,
      "expected": 0.21,
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "O07_HARD_PNL_CONSERVATION",
      "actual": -3.1999999999999993,
      "expected": -3.1999999999999993,
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "O08_SOFT_PNL_CONSERVATION",
      "actual": -3.1999999999999993,
      "expected": -3.1999999999999993,
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "O09_MASKED_A_GROWTH",
      "actual": 0.2100000000000002,
      "expected": 0.21,
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "O10_CONTINUOUS_GROWTH",
      "actual": -0.031999999999999806,
      "expected": -0.032,
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "O11_CONTINUOUS_DD",
      "actual": 0.19999999999999996,
      "expected": 0.2,
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "O12_EPISODE_LOCAL_DD",
      "actual": 0.0,
      "expected": 0.0,
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "O13_VARIANCE_WITHIN_BETWEEN",
      "actual": 0.0005,
      "expected": 0.0005,
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "O14_ACTIVITY_MEAN",
      "actual": 0.0012000000000000001,
      "expected": 0.0012000000000000001,
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "O15_ACTIVITY_VARIANCE",
      "actual": 1.936e-05,
      "expected": 1.936e-05,
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "O16_ES_FRACTIONAL",
      "actual": 7.0,
      "expected": 7.0,
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "O17_PROFIT_CONCENTRATION",
      "actual": 0.6,
      "expected": 0.6,
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "O18_ALL_LOSS_STATUS",
      "actual": null,
      "expected": null,
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "O19_ADDITIVE_INTERACTION",
      "actual": 1.2037062152420224e-35,
      "expected": 0.0,
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "O20_INTERACTION_DECOMPOSITION",
      "actual": 0.010625000000000002,
      "expected": 0.010625,
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "O21_CROSS_INTERACTION",
      "actual": 0.0006249999999999997,
      "expected": 0.000625,
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "O22_RANK_REVERSAL",
      "actual": true,
      "expected": true,
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "O23_WEIGHTED_JACCARD",
      "actual": 0.3,
      "expected": 0.3,
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "O24_EMPTY_BASIN",
      "actual": null,
      "expected": null,
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "O25_LOWER_UTILITY_TAIL",
      "actual": 0.01,
      "expected": 0.01,
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "O26_MATURITY",
      "actual": [
        2,
        5
      ],
      "expected": [
        2,
        5
      ],
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "O27_NO_SWITCH_AFTER_COST",
      "actual": false,
      "expected": false,
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "O28_MIX_SIMPLE",
      "actual": 0.0,
      "expected": 0.0,
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "O29_LOG_MIX_WRONG",
      "actual": -0.13397459621556135,
      "expected": -0.1339745962155614,
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "O30_DR",
      "actual": 1.4142135623730951,
      "expected": 1.4142135623730951,
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "O31_RISK_CONTRIBUTION_SUM",
      "actual": 0.1414213562373095,
      "expected": 0.1414213562373095,
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "O32_VARRED_REFERENCE",
      "actual": 0.5,
      "expected": 0.5,
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "O33_ISOLATED_SHOCK_ROOT",
      "actual": 7.894736842105267,
      "expected": 7.894736842105264,
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "O34_FEE_ONE_WAY",
      "actual": 0.8,
      "expected": 0.8,
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "O35_INTENTIONAL_SIZING",
      "actual": 250.0,
      "expected": 250.0,
      "status": "PASS_REFERENCE_ONLY"
    }
  ]
}

```

---

## 12.2 V1.1 supplementary conformance register

40 new requirement records below clarify/extend V1; some overlap with existing requirements deliberately. **Total 152 RI records =112 V1 +40 V1.1; not 152 independent tests or executed engine passes.** Trace to actual source tests and V1.4 coverage matrix. For each case preserve expected/actual, fixture, scope, status, and detect deliberately broken versions of critical logic.

| ID | Required fixture/assertion | Track |
|---|---|---|
| V11-01 | Map every V1.1 operation/decision to reused RI/Q121 source API; no duplicate optimizer or score | 01,12 |
| V11-02 | Freeze pilot registry and roles/coverage/bench budgets before confirm; missing profile separate | 01,12 |
| V11-03 | Candidate same as feasible passive/exposure reference: relative mean0, profitable market not signal proof; reference missing status | 04,05 |
| V11-04 | Mid-bar open/close: start-flat but realized exposure; exact actual exposure-time on known tape | 02,05 |
| V11-05 | Debt/claim with flat positions, pending hedge not actual risk; currency/time units guarded | 02,04,05 |
| V11-06 | Coarse marks or mixed-state return cannot prorate PnL by activity fraction; unallocated residual | 02,04 |
| V11-07 | Net regime positive share B=2/3 vs positive campaign B=1/6; keep cohorts distinct | 04,05 |
| V11-08 | Loss-only/empty/unfinished cohorts and zero denominators, no fabricated concentration or closed outcome | 04,05 |
| V11-09 | Regime mix weights produce registered means and total variance; invalid mass/overlap reject | 03,04 |
| V11-10 | Mix unknown/unseen state support and conditional uncertainty; no dropped bad state or renormalize silently | 03,04 |
| V11-11 | Mix/persistence/order distinct; same mean but reordered path DD differs; no path metric from moments | 03,04,12 |
| V11-12 | Recovery target net of costs vs price recovery; stopped campaign competing failure, not recovered later | 05 |
| V11-13 | Censored recovery bounds vs completed cohort; no survivor-only denominator/time-to-recovery | 05 |
| V11-14 | Multiple child orders per opportunity, unique funnel counts, separate quantity fulfillment; expired/unfilled retained | 05,10 |
| V11-15 | Missing opportunity tape no inferred opportunities from fills, typed remediation | 05 |
| V11-16 | Grid inventory actual layers vs netted positions, native margin thresholds, stale extrema and support | 05,09 |
| V11-17 | Transition delay + actual costs vs modeled shortfall; pre-confirmation cannot be decision | 05,07 |
| V11-18 | Policy ablation changes one declared component, same controls; reactive rerun not stale intents; no dual cost | 05,10 |
| V11-19 | Common bank static mean6% oracle7% gap1pp; dominance gap0; nonnegative algebra only | 06 |
| V11-20 | Missing/invalid cells or common admissible set empty; no candidate-specific state omission | 06 |
| V11-21 | Sharpe/PF utility gap not PnL or bps; materiality/cost consistent and no auto selection | 06,07 |
| V11-22 | Transfer across TF with incompatible bar lookback; typed transform/new identity or incompatible status | 06 |
| V11-23 | Entry/exit probe and pair interaction computed on feasible common schema; boundary invalid guard | 06 |
| V11-24 | Conditional quality common activation/initial state vs full policy same origin/end; no horizon mixing | 07,08 |
| V11-25 | All candidate rows per origin grouped; overlapping/unmatured groups purged and embargoed | 07,08 |
| V11-26 | Delayed or failed activation included in full horizon with incumbent/wait policy and real costs | 07,08,10 |
| V11-27 | Main state effect without rank reversal; predictive classifier can have zero adaptive value | 06,07 |
| V11-28 | Rank reversal in hindsight but origin context uninformative; no validated predictive edge; seeded aggregate control | 07,08 |
| V11-29 | Known relative advantage can lose after switching costs; positive causal control separate, no double costs | 07,08,10 |
| V11-30 | Origin context predicts relative outcome without future regime label; response-first workflow; no forced model | 05,07 |
| V11-31 | Existing Mode4/5 objective/roles/defaults when RI disabled; exact optional bridge, no hidden optimization | 08,12 |
| V11-32 | Common cohort covariance = within + between, population conventions; soft weights and unknown mass | 09 |
| V11-33 | Fixed weights signed variance/vol contributions reconcile across components; zero total vol guarded | 09 |
| V11-34 | Within-state vs global baseline tail vs own-tail delta have separate thresholds/cohorts/counts | 09 |
| V11-35 | Pairwise missing/non-PSD or separately shrunk inputs not exact decomposition; shared replay not implied | 09,10 |
| V11-36 | Quick/research/full audit same qualified fields, no implicit trial/replay; typed partial statuses | 11,12 |
| V11-37 | Multi-label hypothesis/decision with support/roles/competing explanations; invalid data abstain; no score or capital mutation | 11 |
| V11-38 | Failure explorer exact event/ledger refs and availability, stale/missing status; descriptive largest loss not confirmation | 11 |
| V11-39 | New tables/charts/decision refs reproduce from folder and frames; headless no plot-side fitting or distorted extrema | 11,12 |
| V11-40 | Scientific usability pilot per representative family: next controlled hypothesis or justified abstention; negative empirical result allowed, missing data not conformance pass | 12 |


## 12.3 V1.1 scientific interpretation controls and numerical oracles

Controls from §7.7 and §5: deterministic math proves exact identities, not actual estimation accuracy. Before learning tests freeze synthetic generator, dependence, seed set, splits, uncertainty/multiple-test policy, support and expected rejection/coverage thresholds. Positive controls use known causal features and actual modeled economics; negative controls must not be tuned to one random seed or interpreted as universal absence of regime edge. Test the policy actually evaluates intended arms; valid null evidence differs from silent-off. Independently compute expected results rather than calling tested helper. Use mutations: leak future context or target maturity; split origin groups; backdate activation; replace exposure reference with candidate alone; include survivor-only recovery; reset inventory; use weighted logs as allocation; omit between-state covariance; classify truncated unsupported evidence as pass.

### V1.1 arithmetic results — independently reproduced in this revision

Đã chạy lại 35 probes V1 (35/35 pass) và 22 probes mới (22/22 pass). **57 reference arithmetic probes, không có QuantBT engine, native wheel, market data, real-alpha hoặc estimator calibration tests.** Code chỉ là tiny reference fixture, không phải production implementation.

```python
"""V1.1 independent arithmetic-only probes; no QuantBT imports or market data."""
import math, json
from statistics import mean
from collections import defaultdict
res=[]
def close(a,b):
    if isinstance(a,(tuple,list)) and isinstance(b,(tuple,list)):
        return len(a)==len(b) and all(close(x,y) for x,y in zip(a,b))
    if isinstance(a,(int,float)) and isinstance(b,(int,float)):
        return math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-12)
    return a==b
def check(name,a,b):
    assert close(a,b),(name,a,b)
    res.append({'id':name,'actual':a,'expected':b,'status':'PASS_REFERENCE_ONLY'})
# Relative outcomes, not compounded spread.
a=[.02,-.01]; b=[.02,-.01]
check('N01_REFERENCE_NO_EDGE',mean([x-y for x,y in zip(a,b)]),0.)
a=[.10,.10]; b=[.05,.05]
check('N02_WEALTH_DELTA',math.prod(1+x for x in a)-math.prod(1+x for x in b),.1075)
check('N03_EXPOSURE_TIME',1000*(55-5)/60,2500/3)
check('N04_RISK_FRACTION',50/60,5/6)
check('N05_NET_CONCENTRATION',20/(10+20),2/3)
check('N06_POSITIVE_CAMPAIGN_SHARE',20/(100+20),1/6)
mu=[.0015,-.0018,.0003]
def mix(q,mu,v=None):
    assert all(x>=0 for x in q) and close(sum(q),1)
    m=sum(x*y for x,y in zip(q,mu))
    return m if v is None else (m,sum(x*(z+(y-m)**2) for x,y,z in zip(q,mu,v)))
check('N07_MIX_REFERENCE',mix([.5,.25,.25],mu),.000375)
check('N08_MIX_STRESS',mix([.25,.5,.25],mu),-.00045)
check('N09_MIX_VARIANCE',mix([.5,.5],[0,2],[1,1]),(1,2))
def gap(U,q):
    return sum(w*max(row[j] for row in U) for j,w in enumerate(q))-max(sum(w*v for w,v in zip(q,row)) for row in U)
check('N10_ADAPTIVE_GAP',gap([[.1,.02],[.08,.04],[.09,.03]],[.5,.5]),.01)
check('N11_DOMINANCE_ZERO_GAP',gap([[.1,.04],[.08,.02]],[.5,.5]),0.)
# complete followup + unresolved censor bounds: 3 recovered,2 terminal,1 censored
check('N12_RECOVERY_BOUNDS',(3/6,(3+1)/6),(.5,2/3))
# unique opportunity IDs, not children count
children=[('o1','c1'),('o1','c2'),('o2','c3')]
check('N13_UNIQUE_OPPORTUNITIES',len({o for o,c in children}),2)
# two policies from common origin: wait -2%, then challenger +10%, versus baseline +2%,+8%
check('N14_FULL_HORIZON_DELTA',.98*1.10-1.02*1.08,-.0236)
check('N15_CONDITIONAL_QUALITY_DELTA',.10-.08,.02)
# population covariance (independent explicit reducer)
def cov(v):
    m=[mean([x[i] for x in v]) for i in range(2)]
    return [[mean([(x[i]-m[i])*(x[j]-m[j]) for x in v]) for j in range(2)] for i in range(2)]
A=[(0,0),(2,-2)]; B=[(2,2),(4,0)]; C=A+B
ca,cb,ct=cov(A),cov(B),cov(C)
ma,mb=[mean([x[i] for x in A]) for i in range(2)],[mean([x[i] for x in B]) for i in range(2)]
W=[[(ca[i][j]+cb[i][j])/2 for j in range(2)] for i in range(2)]
D=cov([ma,mb]); S=[[W[i][j]+D[i][j] for j in range(2)] for i in range(2)]
check('N16_WITHIN_COV',W,[[1,-1],[-1,1]])
check('N17_BETWEEN_COV',D,[[1,1],[1,1]])
check('N18_TOTAL_COV',S,ct)
b=[.5,.5]
def variance(M): return sum(b[i]*M[i][j]*b[j] for i in range(2) for j in range(2))
check('N19_PORTFOLIO_VARIANCE',(variance(W),variance(D),variance(S)),(0,1,1))
check('N20_SIGNED_RC_SUM',sum(b[i]*sum(S[i][j]*b[j] for j in range(2))/math.sqrt(variance(S)) for i in range(2)),1.)
# Same gross growth but chronology affects drawdown.
def drawdown(rs):
    v=h=1.; dd=0.
    for r in rs:
        v*=1+r; h=max(h,v); dd=max(dd,1-v/h)
    return dd
check('N21_ORDER_AFFECTS_DD',(drawdown([-.2,.25,-.2]),drawdown([-.2,-.2,.25])),(.2,.36))
check('N22_PARAMETER_INTERACTION',.17-.12-.13+.10,.02)
print(json.dumps({'status':'ARITHMETIC_REFERENCE_ONLY_NOT_ENGINE_TESTS','count':len(res),'passed':len(res),'results':res},ensure_ascii=False,indent=2,allow_nan=False))
```

```json
{
  "status": "ARITHMETIC_REFERENCE_ONLY_NOT_ENGINE_TESTS",
  "count": 22,
  "passed": 22,
  "results": [
    {
      "id": "N01_REFERENCE_NO_EDGE",
      "actual": 0.0,
      "expected": 0.0,
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "N02_WEALTH_DELTA",
      "actual": 0.10750000000000015,
      "expected": 0.1075,
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "N03_EXPOSURE_TIME",
      "actual": 833.3333333333334,
      "expected": 833.3333333333334,
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "N04_RISK_FRACTION",
      "actual": 0.8333333333333334,
      "expected": 0.8333333333333334,
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "N05_NET_CONCENTRATION",
      "actual": 0.6666666666666666,
      "expected": 0.6666666666666666,
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "N06_POSITIVE_CAMPAIGN_SHARE",
      "actual": 0.16666666666666666,
      "expected": 0.16666666666666666,
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "N07_MIX_REFERENCE",
      "actual": 0.000375,
      "expected": 0.000375,
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "N08_MIX_STRESS",
      "actual": -0.00045,
      "expected": -0.00045,
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "N09_MIX_VARIANCE",
      "actual": [
        1.0,
        2.0
      ],
      "expected": [
        1,
        2
      ],
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "N10_ADAPTIVE_GAP",
      "actual": 0.010000000000000002,
      "expected": 0.01,
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "N11_DOMINANCE_ZERO_GAP",
      "actual": 0.0,
      "expected": 0.0,
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "N12_RECOVERY_BOUNDS",
      "actual": [
        0.5,
        0.6666666666666666
      ],
      "expected": [
        0.5,
        0.6666666666666666
      ],
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "N13_UNIQUE_OPPORTUNITIES",
      "actual": 2,
      "expected": 2,
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "N14_FULL_HORIZON_DELTA",
      "actual": -0.023600000000000065,
      "expected": -0.0236,
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "N15_CONDITIONAL_QUALITY_DELTA",
      "actual": 0.020000000000000004,
      "expected": 0.02,
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "N16_WITHIN_COV",
      "actual": [
        [
          1.0,
          -1.0
        ],
        [
          -1.0,
          1.0
        ]
      ],
      "expected": [
        [
          1,
          -1
        ],
        [
          -1,
          1
        ]
      ],
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "N17_BETWEEN_COV",
      "actual": [
        [
          1,
          1
        ],
        [
          1,
          1
        ]
      ],
      "expected": [
        [
          1,
          1
        ],
        [
          1,
          1
        ]
      ],
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "N18_TOTAL_COV",
      "actual": [
        [
          2.0,
          0.0
        ],
        [
          0.0,
          2.0
        ]
      ],
      "expected": [
        [
          2,
          0
        ],
        [
          0,
          2
        ]
      ],
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "N19_PORTFOLIO_VARIANCE",
      "actual": [
        0.0,
        1.0,
        1.0
      ],
      "expected": [
        0,
        1,
        1
      ],
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "N20_SIGNED_RC_SUM",
      "actual": 1.0,
      "expected": 1.0,
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "N21_ORDER_AFFECTS_DD",
      "actual": [
        0.19999999999999996,
        0.3599999999999999
      ],
      "expected": [
        0.2,
        0.36
      ],
      "status": "PASS_REFERENCE_ONLY"
    },
    {
      "id": "N22_PARAMETER_INTERACTION",
      "actual": 0.020000000000000018,
      "expected": 0.02,
      "status": "PASS_REFERENCE_ONLY"
    }
  ]
}
```

## 12.4 Real-alpha pilots — scientific usability gate, not a profit target

RI-01 registers actual approved alpha/study/archive identities (reported RFC names are examples only), data windows/roles, Q121 public route, context and diagnostic recipe, expected observable behavior and evidence fields. Select at least one applicable representative per category below; can reuse same alpha across overlapping mechanisms if coverage matrix shows distinct evidence. Use archived compatible results first; targeted fresh QuantBT runs only for necessary missing fields or causal policy checks. Synthetic fixtures are mandatory separately. Actual research decision claim needs appropriate forward sample/episodes; short integration sample may establish usability but not empirical generalization.

| Pilot category | Expected useful investigation | Minimum evidence/output |
|---|---|---|
| Trend-following (e.g. HMA/PSAR/breakout if available) | Exposure vs signal, whipsaw, entry/exit efficiency, stable vs shifting parameters | Raw/relative panel with benchmark, regime timeline and one controlled entry/exit hypothesis or justified abstention |
| Mean reversion (e.g. VWAP/BB) | Recovery vs runaway trend/stop | Campaign cohort including failures/censor, actual path excursion, threshold/exit test plan |
| Dynamic Grid / pyramiding | Inventory/layer risk, sizing and tail | Actual fill-linked inventory & risk surface, grid-spacing vs size/cap intervention or blocker |
| Sparse/reactive | Opportunity activity vs fill conversion | Unique opportunity/fill lineage if instrumented, otherwise partial diagnostics and precise missing inputs; actual feedback replay if requested |
| Funding/basis arb (other receipt/option profiles where certified) | Carry vs execution feasibility, hedge, settlement | Actual funding/borrow where applicable, delta/residual & costs, hedge/carry/roll comparator or profile-specific blocker |
| Multi-alpha portfolio | Regime-conditioned diversification, contribution vs cash dilution | APF same-capital controls, within/between risk & tails; joint replay only if certified |

For each pilot: (1) run canonical quick report from actual public result; (2) researcher/reviewer can trace every conclusion back to rows and reproduce one metric/control; (3) record **at least one specific testable hypothesis or a justified abstention** (insufficient data, no material gap, confounds, invalid inputs); (4) document next experiment, primary metric, risk constraints, comparator, data role, required evidence and compute budget; (5) execute preregistered small pilot/control if eligible, report negative/inconclusive outcomes. A mere “improve parameters” suggestion without component/contrast/evidence fails usability. Independent reviewer verifies proposed action matches actual evidence, not whether alpha becomes profitable. Do not ask agent to tune until profitable. Do not use later confirm results to rewrite initial hypothesis without new study role.

`ri_pilot_registry.json` rows carry `pilot_id`, family/profile, alpha/version/run keys and actual source hash, data/profile manifests, role/cutoff, public route, required outputs, missing-data dispositions, expected diagnostic behavior, control IDs, owner/reviewer and budget. `ri_scientific_usability_report.md/json`: each pilot has conformance status, data availability/route status, scientific verdict, evidence IDs, hypothesis/abstain with justification, registered experiment and reviewer receipt. `BLOCKED_DATA` for a required unavailable pilot is not a pass; core already supported can progress, profile-specific promotion remains blocked; owner approves any scope change, no fabricated result or downgrade. Optional options/RFQ/deep-book profiles remain gated, no years-long L2 prerequisite. Data acquisition stays with historical companion owner. RI-12 assesses actual supported integration and scientific usefulness separately from empirical proof of positive edge.


### 12.4.1 V1.2 — Nối RI pilots với Q121 family và critical interactions

Six-category registry của §12.4 là lớp scientific usability. Capability promotion vẫn theo từng Q121 family/profile/route và requested RI output [L02, §42.5–42.6]. Một funding pilot không tự certify receipt/debt, triangle, options hoặc cross-venue. Registry tham chiếu Q121 pilot/golden-trace ID, contract tuple, artifact hashes, RI context definition, requested outputs và evidence→hypothesis rule; không nhân số experiments khi cùng trace chứng minh nhiều requirements.

Ưu tiên enrich những tapes đã có bằng context emissions đúng availability, rồi kiểm cả numeric tables lẫn decision records. Targeted interaction catalogue:

| Q121 trace | RI enrichment / expected result |
|---|---|
| Funding cutoff × partial fill | State transition gần cutoff; income/eligibility theo actual quantities, pending hedge không giảm actual risk |
| Receipt/debt × margin | Peg/liquidity context và outstanding liability; economics, spendability và collateral health riêng |
| Cancel × hedge × late report | Confirmed regime switch giữa cancel/fill acknowledgments; actual exposure/obligations không bị reset |
| Triangle × fee currency | Same opportunity root, realized legs và currency conversion; theoretical cross-rate không thành actual income |
| Recognition × settlement | Economic state và cash-receipt state khác nhau; income không double count |
| Portfolio insertion × shared resources | Regime/size contribution giữ resource displaced, same-capital reference và failed completion |
| Execution profile × missing stress marks | Model range và observed-cohort limits xuất hiện trong verdict, không chỉ trong raw table |

Các rows chỉ mandatory khi family/output thuộc supported release scope đã đăng ký. Profile chưa qualify giữ blocked/plan-only; không mở rộng release bằng việc thêm tên vào bảng. Case unavailable có thể chặn output tương ứng mà Quick reports đã có evidence vẫn chạy. Dùng common expected facts và độc lập kiểm mapping tables→hypotheses; report số học đúng nhưng narrative vượt scope hoặc xóa pending loss phải fail.

Nghiệm thu usability yêu cầu reviewer trace được evidence, competing explanation, proposed intervention, comparator, primary metric/risk gates và falsification condition. Justified abstention hợp lệ khi blockers cụ thể; “tối ưu thêm tham số” hoặc “cần thêm dữ liệu” không chỉ rõ field/cohort/claim chưa đủ. Phần thực nghiệm có thể negative/inconclusive; không tune đến profitable. Reuse archive/golden trace trước, targeted replay khi thiếu fields hoặc policy feedback thay đổi, và chỉ dùng observed L1/L2 slices khi fidelity claim tương ứng đòi hỏi.

<a id="v12-acceptance"></a>
## 12.5 V1.2 — Supplemental conformance register

64 records sau cần source-bind vào actual tests. Giữ 112 V1 + 40 V1.1 records, tổng 216 RI records; đây không là independent experiments hoặc tests đã chạy. Reuse equivalent tests/golden traces với bằng chứng actual public path, source/native/wheel/profile, expected/actual và status. P0/P1 áp dụng cho affected output/consumer, không chặn mọi Quick use bởi optional domains.

| ID | Gate | Case / yêu cầu | Expected behavior | RI tracks |
|---|---|---|---|---|
| V12-01 | P0 | Owner/source binding | Mỗi output nối actual owner/symbol/version, producer/consumer và parity fixture; public docs không chứng nhận working HEAD. | 01/02/04/11 |
| V12-02 | P0 | Per-output preflight | Có account returns nhưng thiếu action roster: account metrics vẫn tính; campaign recovery có đúng blocker, không suy completeness. | 02/04/11 |
| V12-03 | P0 | Flow-aware producer | Mid-period deposit dùng qualified canonical returns; route unsupported trả scoped unavailable, không có TWR tự viết trong RI. | 02/04 |
| V12-04 | P0 | Population identity | Account/execution/closed trade/action giữ denominator, baseline, currency và outcome ownership; parity với existing owner. | 02/04/05 |
| V12-05 | P0 | Transitive rights | Derived output không có quyền rộng hơn dependencies; full-development panel bị chặn ở earlier-fold selection. | 02/06/08 |
| V12-06 | P0 | Warm-cache eligibility | Đổi cutoff/role không authorize bằng relabel; numeric cache hit vẫn kiểm usage eligibility như cold call. | 02/06/08/11 |
| V12-07 | P0 | Archive verification | Reload/export giữ provenance; source/context/policy mismatch bị chặn ở consumer bị ảnh hưởng, không tin hash caller tự gán. | 02/11 |
| V12-08 | P0 | Four path scopes | Reset, continuous attribution, completed decision và deployed policy có identity riêng; cross-scope score reuse bị chặn. | 02/06/08 |
| V12-09 | P0 | Completed decision read | RI report không rerun provider, chọn lại winner, tiêu thụ optimizer RNG hoặc sửa original decision metadata. | 08/11 |
| V12-10 | P0 | Terminal simple/log | Known no-flow NAV100→0 giữ terminal simple loss−1 và monetary loss; log null có reason, canonical owner nhất quán. | 02/04 |
| V12-11 | P0 | Post-terminal denominator | Kỳ có prior capital0 không tự sinh return0; terminal policy, liabilities và eligible horizon được báo riêng. | 04/07 |
| V12-12 | P0 | Deficit/recapitalization | Negative NAV/debt còn ghi nhận; recap mở segment mới, không epsilon-clamp hoặc nối log tùy ý. | 02/04/09 |
| V12-13 | P0 | Failure-preserving comparison | Candidate terminal còn trong full-origin outcome/risk gate; common-mask không tạo survivor-only advantage khi anchor sống. | 04/07/09 |
| V12-14 | P1 | Soft estimator semantics | Fractional attribution, direct conditional response và latent-mixture response có estimator/usage identity riêng. | 03/04/07 |
| V12-15 | P1 | Calibrated probability counterexample | p=.2/.8,Y=S cho soft means .68/.32 và naive forecast .608 tại p=.8; state calibration không đủ qualify economic response. | 03/07 |
| V12-16 | P1 | Response fit eligibility | Features/transforms/components chỉ fit permitted matured labels; target/estimator/readiness và OOS evaluation lưu rõ. | 03/07 |
| V12-17 | P1 | Partition refinement | Fixed bank/additive sample: finer partition có thể tăng raw oracle gap; không suy adaptive proof. | 06/07 |
| V12-18 | P1 | Cross-fitted selection gap | Train-selected winners đánh giá later; quantity có thể âm và không bị clamp thành nonnegative oracle. | 06/07 |
| V12-19 | P1 | Candidate bank comparison | Thêm all-state dominant candidate có thể giảm gap về0; không khẳng định gap đơn điệu theo bank size. | 06 |
| V12-20 | P1 | Registered null harness | Null/positive generators, seeds, budgets, blocking và rejection criteria đóng băng; không chọn seed để pass. | 06/07/12 |
| V12-21 | P1 | Representation ablation | A no context/B full source features/C labels/D both có matched targets/origins; information vs representation value rõ. | 03/05/07 |
| V12-22 | P1 | Matched information | Toàn bộ funding/liquidity/breadth/vol/history tạo tagger khai báo ở full-feature comparator; readiness/capacity budget rõ. | 03/07 |
| V12-23 | P1 | Duplicate representation control | Duplicate/renamed label không thành nguồn thông tin mới; finite-sample representation benefit có test riêng. | 03/07 |
| V12-24 | P1 | Hypothesis-family lineage | Đổi run_id/report revision không reset confirmation dataset, look history hoặc attempt family. | 07/08/11 |
| V12-25 | P1 | Stopping/looks policy | Fixed endpoint/scheduled looks đã khai báo; interim exploratory và optional sequential estimator giữ semantics riêng. | 07/11 |
| V12-26 | P1 | Feedback research role | Confirmation dùng sửa threshold/recipe được ghi như design feedback, cần new confirmation scope; initial plan không bị rewrite. | 07/08/11 |
| V12-27 | P1 | Provider chunk equivalence | One-shot/chunk/checkpoint cùng spec có cùng emissions tại warmup và h-th confirmation boundary. | 03/12 |
| V12-28 | P1 | Dedup/stale confirmation | Duplicate/replayed/carried observations không tăng counter hoặc dwell như new data; time basis nhất quán. | 03 |
| V12-29 | P1 | Correction/refit vintage | Late correction và model refit giữ immutable prior decision tape; namespace change không là market transition. | 03/07 |
| V12-30 | P1 | Snapshot compatibility | Provider/model/schema/watermark incompatible có typed blocker; không resume partial state rồi gọi exact. | 03/08/12 |
| V12-31 | P1 | Age-conditioned duration | Remaining duration dùng cohort sống tới known age; low support/S(a)=0 có status; không lấy mean total duration làm residual. | 03/05 |
| V12-32 | P1 | Episode boundaries | Unknown onset first episode khác right-censored last episode; age unknown không có qualified residual forecast. | 03/05 |
| V12-33 | P1 | Opportunity lifecycle | Definition version khóa genesis/refresh/expiry/reopen và quantity unit; root/revision/intent/package refs distinct. | 02/05 |
| V12-34 | P1 | Opportunity cadence invariance | Một opportunity qua20 observations và nhiều children vẫn cùng root; cadence không tự tăng denominator. | 05 |
| V12-35 | P1 | Opportunity denominator | Environment-eligible và policy-eligible universes rõ; entry-filter change không giả paired fill-rate improvement. | 05/10 |
| V12-36 | P1 | Opportunity maturity | Immature/pending, expiry và complete follow-up phân biệt; conversion theo cohort/deadline đã đăng ký. | 05/10 |
| V12-37 | P1 | Package quantity graph | Requested/filled/remaining theo leg/risk unit; root/campaign/action source-bound; không cộng volume khác units. | 02/05/10 |
| V12-38 | P1 | Opportunity-to-outcome bridge | Decision/arrival/execution/economics/reference cùng origin/size/horizon, declared price/numeraire/profile basis. | 04/05/10 |
| V12-39 | P0 | Recognition/settlement | Entitlement ở A, payment ở B: income tính một lần; cash/liquidity flow ở B vẫn giữ. | 04/05 |
| V12-40 | P0 | Failed-package economics | Completed-only profitability cạnh toàn origin cohort; failure/unwind/MTM/debt không biến mất do thiếu completion. | 05/07/10 |
| V12-41 | P1 | Bridge residual/cost | Không additive forecast-to-cash waterfall thiếu contract; residual explicit; fee/slippage/financing không double-count. | 04/05 |
| V12-42 | P1 | Model sensitivity vs CI | Delay/depth/profile có thể đảo dấu net delta; model range không là CI hoặc expectation thiếu scenario probabilities. | 05/07/09 |
| V12-43 | P1 | Reactive model replay | Profile thay fills/account feedback dùng đúng policy replay; fixed-intent replay có exogeneity/scope phù hợp. | 07/10 |
| V12-44 | P1 | Informative missingness | Outage tập trung stress giữ missingness×state/exposure; observed correlation không certify crisis/whole-horizon benefit. | 02/04/09 |
| V12-45 | P1 | Scenario scope | Unsupported scenario không bị bỏ để claim robust; observed/modeled/calibrated/assumed profiles có scope riêng. | 07/09/12 |
| V12-46 | P1 | APF state×size | Size grid cùng funding source/P0/Pcash/Pnew; conditional attribution từ continuous path, không reset theo state. | 09/10 |
| V12-47 | P1 | Resource displacement | Candidate làm mất borrow/collateral/liquidity của incumbent hiện trong qualified replay; mixture không certify nonlinear resources. | 09/10 |
| V12-48 | P1 | Conditional path metrics | Size/state utility tách additive contribution và fullpath MDD/ES/constraints; không cộng conditional MDD. | 04/09/10 |
| V12-49 | P1 | As-known/restated | Late fee/mark/context correction tạo restated revision; as-known decision evidence giữ vintage/cutoff. | 02/03/09/11 |
| V12-50 | P1 | First divergence | Decision/admission/arrival/fill/carry/valuation differences có refs; fill reconciliation và policy replay khác scope. | 09/10/11 |
| V12-51 | P1 | Sealed watermark | Append/correction không trộn snapshots; deployment/source/account identity và common dates validate. | 02/09/11 |
| V12-52 | P1 | Hypothesis/advice owner | Generated hypothesis không đổi DiagnosticAdvice/choice/winner; origin/rule/evidence/falsification traceable. | 05/08/11 |
| V12-53 | P1 | Preset numeric parity | Quick/Research/Full cùng metric/contract/cohort có cùng value; cohort/estimator khác có identity khác. | 04/11 |
| V12-54 | P1 | Read-only report | Plot/export/report không chạy missing trials, fit hoặc financial replay; explicit experiment plan/budget riêng. | 06/11 |
| V12-55 | P1 | Action usefulness | Hypothesis nêu component, comparator, success/risk criteria và missing inputs; không unsupported inference/auto routing. | 05/07/11 |
| V12-56 | P1 | Frozen-bank concurrency | Reducer/frozen bank song song chỉ trên route admitted; state isolation và exact/tolerance policy được khai báo. | 06/10/12 |
| V12-57 | P1 | Adaptive schedule | Sequential_exact/fixed_batch giữ ask/tell semantics; seed equality không chứng minh candidate-sequence equivalence. | 08/12 |
| V12-58 | P1 | Runtime resume | Provider/evaluator/sampler tuple qualify continuation; unsupported worker/resume reject trước execution. | 03/08/12 |
| V12-59 | P1 | Retention/performance | Benchmark same outputs/retention; bounded cache/memory, cancel/partial status; không prune evidence để đạt speed. | 06/11/12 |
| V12-60 | P1 | Quick public slice | One run+context đủ cho Quick installed-package example; không đợi optimizer/geometry/APF chưa cần. | 01/04/11/12 |
| V12-61 | P1 | Research public slice | Trial archive/catalog→panel→hypothesis→missing-probe plan dùng actual owners/current rights; không implicit search. | 06/11/12 |
| V12-62 | P1 | Forward/APF slice | Registered request→eligible evaluator→paired outcome/claim; negative/inconclusive không là software failure. | 07/08/09/10/12 |
| V12-63 | P1 | Q121 pilot linkage | Same family/tuple/golden trace; funding×partial×transition, debt×margin, cancel×hedge×late-report explicit. | 01/05/09/12 |
| V12-64 | P1 | Output-to-verdict gate | Tests kiểm tables và claim/hypothesis/abstention; enabled family scoped, blockers rõ và final source/wheel evidence. | 01/11/12 |

### Evidence và test ownership

Một record chỉ CONFORMANCE_PASS khi test chạy trên implementation/capability được claim, có independent expected result hoặc nguồn oracle đã qualify. Arithmetic reference hỗ trợ thiết kế fixture. Numeric fixture, public integration, market calibration và scientific usability là các lớp evidence riêng.

Các critical interactions dùng Q121 trace trước: thêm regime/context emissions tại đúng availability, rồi kiểm attribution và decision record. Golden market tape không thành predictive evidence chỉ vì thêm labels. Với family chưa có authoritative fields, test expected blocker và giữ qualification của các family/output độc lập.

<a id="v12-reference"></a>
## 12.6 V1.2 — Independent arithmetic reference và cách dùng

Đã chạy lại 35 reference probes V1 và 22 probes V1.1, tất cả pass. V1.2 chạy thêm 13 probes arithmetic/reference dưới đây, tất cả pass. Tổng 70 checks trong ba bộ; đây không là QuantBT/native/market tests, không chứng minh statistical power, fill realism hoặc forecasting edge. Actual implementation acceptance nằm ở §12.5 và Q121/public-route gates.

Fixtures dùng exact rational arithmetic khi phù hợp để có expected values độc lập. Chúng kiểm ví dụ/toy identities; actual access/provider/evaluator cần source-bound tests riêng. Lưu block dưới thành file .py và chạy bằng Python standard library; không import QuantBT hoặc tải dữ liệu.

```python
#!/usr/bin/env python3
"""Independent exact-arithmetic examples for RI V1.2 specification.

No QuantBT import, engine execution, empirical forecast validation, or inference
coverage certification is performed. These examples expose mathematical and
interpretation boundaries; implementation tests must bind actual public paths.
"""
from fractions import Fraction as F
import json

records = []

def portable(value):
    if isinstance(value, F):
        return {"exact": str(value), "decimal": float(value)}
    if isinstance(value, tuple) or isinstance(value, list):
        return [portable(x) for x in value]
    if isinstance(value, dict):
        return {str(k): portable(v) for k, v in value.items()}
    return value

def check(identifier, description, actual, expected):
    passed = actual == expected
    records.append({
        "id": identifier,
        "description": description,
        "expected": portable(expected),
        "actual": portable(actual),
        "status": "PASS" if passed else "FAIL",
    })
    if not passed:
        raise AssertionError(identifier)

def mean(values):
    return sum(values, F(0)) / len(values)

def oracle_gap(panel, weights):
    assert panel and weights and sum(weights) == 1
    assert all(w >= 0 for w in weights)
    assert all(len(row) == len(weights) for row in panel)
    best_by_state = sum(
        w * max(row[j] for row in panel)
        for j, w in enumerate(weights)
    )
    best_static = max(
        sum(w * u for w, u in zip(weights, row))
        for row in panel
    )
    return best_by_state - best_static

# Terminal-period arithmetic under the declared no-flow, positive-start basis.
start, terminal, anchor_end = F(100), F(0), F(110)
terminal_simple = terminal / start - 1
check(
    "M12-01",
    "Terminal monetary loss/simple loss retained; zero gross is outside finite-log domain.",
    (terminal - start, terminal_simple, 1 + terminal_simple > 0),
    (F(-100), F(-1), False),
)
check(
    "M12-02",
    "The next zero-prior-capital period has no positive capital denominator.",
    terminal > 0,
    False,
)
check(
    "M12-03",
    "Whole-horizon equal-start candidate-versus-surviving-anchor outcome retains failure.",
    (terminal - anchor_end, terminal / start - anchor_end / start),
    (F(-110), F(-11, 10)),
)

# Exact probability tree: p is calibrated, S|p~Bernoulli(p), Y=S.
ps = (F(1, 5), F(4, 5))
soft1 = sum(p * p for p in ps) / sum(ps)
soft0 = sum((1 - p) * p for p in ps) / sum(1 - p for p in ps)
check(
    "M12-04",
    "Soft-assigned means are not the structural latent-state means.",
    (soft1, soft0),
    (F(17, 25), F(8, 25)),
)
p = F(4, 5)
naive_forecast = p * soft1 + (1 - p) * soft0
check(
    "M12-05",
    "Calibrated state probability alone does not calibrate naive economic-response mixture.",
    (naive_forecast, p, naive_forecast == p),
    (F(76, 125), F(4, 5), False),
)
check(
    "M12-06",
    "Fractional attribution still conserves the unconditional mean.",
    (mean(ps) * soft1 + (1 - mean(ps)) * soft0, mean(ps)),
    (F(1, 2), F(1, 2)),
)

# Fixed bank, same rows, additive mean utility and occupancy-consistent weights.
panel = ((F(1, 100), F(-1, 100)), (F(-1, 100), F(1, 100)))
weights = (F(1, 2), F(1, 2))
coarse = tuple((mean(row),) for row in panel)
check(
    "M12-07",
    "A finer hindsight partition can create a positive gap without changing global means.",
    (oracle_gap(coarse, (F(1),)), oracle_gap(panel, weights)),
    (F(0), F(1, 100)),
)
duplicated = tuple((row[0], row[0], row[1], row[1]) for row in panel)
check(
    "M12-08",
    "Duplicating identical state values and splitting their mass does not create extra gap.",
    oracle_gap(duplicated, (F(1, 4),) * 4),
    F(1, 100),
)
dominant = panel + ((F(2, 100), F(2, 100)),)
check(
    "M12-09",
    "Adding an all-state dominant candidate can reduce the gap to zero.",
    (oracle_gap(panel, weights), oracle_gap(dominant, weights)),
    (F(1, 100), F(0)),
)

# Select only on training; smallest candidate index resolves a static tie.
state_choices = tuple(max(range(len(panel)), key=lambda i: panel[i][r]) for r in range(2))
static_choice = max(range(len(panel)), key=lambda i: mean(panel[i]))
test_panel = tuple(tuple(-value for value in row) for row in panel)
crossfit_gap = sum(
    weights[r] * (test_panel[state_choices[r]][r] - test_panel[static_choice][r])
    for r in range(2)
)
check(
    "M12-10",
    "Frozen train winners can yield a negative held-out conditional-selection gap.",
    (state_choices, static_choice, crossfit_gap),
    ((0, 1), 0, F(-1, 100)),
)
equal_true = (
    (F(1, 100), F(2, 100)),
    (F(1, 100), F(2, 100)),
)
check(
    "M12-11",
    "State mean shifts with identical candidate utilities have no oracle-selection gap.",
    oracle_gap(equal_true, weights),
    F(0),
)
four = (
    (F(3, 100), F(-1, 100), F(1, 100), F(-3, 100)),
    (F(-1, 100), F(3, 100), F(-3, 100), F(1, 100)),
)
two = tuple((mean(row[:2]), mean(row[2:])) for row in four)
check(
    "M12-12",
    "Occupancy-consistent parent-child refinement preserves static mean and increases oracle freedom.",
    (tuple(mean(row) for row in two), tuple(mean(row) for row in four),
     oracle_gap(two, weights), oracle_gap(four, (F(1, 4),) * 4)),
    ((F(0), F(0)), (F(0), F(0)), F(0), F(2, 100)),
)
check(
    "M12-13",
    "A consistent state-name permutation preserves the same mixture, including its bias.",
    (1 - p) * soft0 + p * soft1,
    F(76, 125),
)

payload = {
    "scope": "STANDALONE_REFERENCE_ARITHMETIC",
    "quantbt_imported": False,
    "engine_tests_executed": False,
    "market_backtest_executed": False,
    "statistical_coverage_certified": False,
    "probe_count": len(records),
    "passed": sum(r["status"] == "PASS" for r in records),
    "records": records,
}
print(json.dumps(payload, ensure_ascii=False, indent=2))
```

Kết quả chạy trong lần biên soạn V1.2:

```json
{
  "scope": "STANDALONE_REFERENCE_ARITHMETIC",
  "quantbt_imported": false,
  "engine_tests_executed": false,
  "market_backtest_executed": false,
  "statistical_coverage_certified": false,
  "probe_count": 13,
  "passed": 13,
  "records": [
    {
      "id": "M12-01",
      "description": "Terminal monetary loss/simple loss retained; zero gross is outside finite-log domain.",
      "expected": [
        {
          "exact": "-100",
          "decimal": -100.0
        },
        {
          "exact": "-1",
          "decimal": -1.0
        },
        false
      ],
      "actual": [
        {
          "exact": "-100",
          "decimal": -100.0
        },
        {
          "exact": "-1",
          "decimal": -1.0
        },
        false
      ],
      "status": "PASS"
    },
    {
      "id": "M12-02",
      "description": "The next zero-prior-capital period has no positive capital denominator.",
      "expected": false,
      "actual": false,
      "status": "PASS"
    },
    {
      "id": "M12-03",
      "description": "Whole-horizon equal-start candidate-versus-surviving-anchor outcome retains failure.",
      "expected": [
        {
          "exact": "-110",
          "decimal": -110.0
        },
        {
          "exact": "-11/10",
          "decimal": -1.1
        }
      ],
      "actual": [
        {
          "exact": "-110",
          "decimal": -110.0
        },
        {
          "exact": "-11/10",
          "decimal": -1.1
        }
      ],
      "status": "PASS"
    },
    {
      "id": "M12-04",
      "description": "Soft-assigned means are not the structural latent-state means.",
      "expected": [
        {
          "exact": "17/25",
          "decimal": 0.68
        },
        {
          "exact": "8/25",
          "decimal": 0.32
        }
      ],
      "actual": [
        {
          "exact": "17/25",
          "decimal": 0.68
        },
        {
          "exact": "8/25",
          "decimal": 0.32
        }
      ],
      "status": "PASS"
    },
    {
      "id": "M12-05",
      "description": "Calibrated state probability alone does not calibrate naive economic-response mixture.",
      "expected": [
        {
          "exact": "76/125",
          "decimal": 0.608
        },
        {
          "exact": "4/5",
          "decimal": 0.8
        },
        false
      ],
      "actual": [
        {
          "exact": "76/125",
          "decimal": 0.608
        },
        {
          "exact": "4/5",
          "decimal": 0.8
        },
        false
      ],
      "status": "PASS"
    },
    {
      "id": "M12-06",
      "description": "Fractional attribution still conserves the unconditional mean.",
      "expected": [
        {
          "exact": "1/2",
          "decimal": 0.5
        },
        {
          "exact": "1/2",
          "decimal": 0.5
        }
      ],
      "actual": [
        {
          "exact": "1/2",
          "decimal": 0.5
        },
        {
          "exact": "1/2",
          "decimal": 0.5
        }
      ],
      "status": "PASS"
    },
    {
      "id": "M12-07",
      "description": "A finer hindsight partition can create a positive gap without changing global means.",
      "expected": [
        {
          "exact": "0",
          "decimal": 0.0
        },
        {
          "exact": "1/100",
          "decimal": 0.01
        }
      ],
      "actual": [
        {
          "exact": "0",
          "decimal": 0.0
        },
        {
          "exact": "1/100",
          "decimal": 0.01
        }
      ],
      "status": "PASS"
    },
    {
      "id": "M12-08",
      "description": "Duplicating identical state values and splitting their mass does not create extra gap.",
      "expected": {
        "exact": "1/100",
        "decimal": 0.01
      },
      "actual": {
        "exact": "1/100",
        "decimal": 0.01
      },
      "status": "PASS"
    },
    {
      "id": "M12-09",
      "description": "Adding an all-state dominant candidate can reduce the gap to zero.",
      "expected": [
        {
          "exact": "1/100",
          "decimal": 0.01
        },
        {
          "exact": "0",
          "decimal": 0.0
        }
      ],
      "actual": [
        {
          "exact": "1/100",
          "decimal": 0.01
        },
        {
          "exact": "0",
          "decimal": 0.0
        }
      ],
      "status": "PASS"
    },
    {
      "id": "M12-10",
      "description": "Frozen train winners can yield a negative held-out conditional-selection gap.",
      "expected": [
        [
          0,
          1
        ],
        0,
        {
          "exact": "-1/100",
          "decimal": -0.01
        }
      ],
      "actual": [
        [
          0,
          1
        ],
        0,
        {
          "exact": "-1/100",
          "decimal": -0.01
        }
      ],
      "status": "PASS"
    },
    {
      "id": "M12-11",
      "description": "State mean shifts with identical candidate utilities have no oracle-selection gap.",
      "expected": {
        "exact": "0",
        "decimal": 0.0
      },
      "actual": {
        "exact": "0",
        "decimal": 0.0
      },
      "status": "PASS"
    },
    {
      "id": "M12-12",
      "description": "Occupancy-consistent parent-child refinement preserves static mean and increases oracle freedom.",
      "expected": [
        [
          {
            "exact": "0",
            "decimal": 0.0
          },
          {
            "exact": "0",
            "decimal": 0.0
          }
        ],
        [
          {
            "exact": "0",
            "decimal": 0.0
          },
          {
            "exact": "0",
            "decimal": 0.0
          }
        ],
        {
          "exact": "0",
          "decimal": 0.0
        },
        {
          "exact": "1/50",
          "decimal": 0.02
        }
      ],
      "actual": [
        [
          {
            "exact": "0",
            "decimal": 0.0
          },
          {
            "exact": "0",
            "decimal": 0.0
          }
        ],
        [
          {
            "exact": "0",
            "decimal": 0.0
          },
          {
            "exact": "0",
            "decimal": 0.0
          }
        ],
        {
          "exact": "0",
          "decimal": 0.0
        },
        {
          "exact": "1/50",
          "decimal": 0.02
        }
      ],
      "status": "PASS"
    },
    {
      "id": "M12-13",
      "description": "A consistent state-name permutation preserves the same mixture, including its bias.",
      "expected": {
        "exact": "76/125",
        "decimal": 0.608
      },
      "actual": {
        "exact": "76/125",
        "decimal": 0.608
      },
      "status": "PASS"
    }
  ]
}
```

## 12.7 V1.2 — Ma trận từ fixture đến quyết định sử dụng

| Lớp | Chứng minh điều gì | Giới hạn |
|---|---|---|
| Arithmetic/reference | Identity, denominator, toy counterexample có expected values độc lập | Không certify actual branch/native integration hoặc economic efficacy |
| Public contract tests | Adapters, populations, clocks, rights, scope, callbacks/RNG và outputs | Parity không tự calibrate execution world model |
| Q121 golden + RI context | Finance/order/hedge trace nối đúng attribution và hypotheses | Một funding case không qualify mọi arb family |
| Scientific controls | Registered null/positive/representation/refinement/stopping protocol đúng trong tested generator | Không tự áp assumptions cho mọi model/time series |
| Actual alpha usability | Reviewer truy pattern→hypothesis→comparator→falsification hoặc justified abstention | Không ép alpha profitable hoặc hypothesis confirmed |
| Forward / execution evidence | Outcome đúng role, horizon, capital, profile và size | Claim không rộng hơn support/capability đã kiểm |

Cùng numeric values nhưng khác role/vintage/capability có thể có quyền sử dụng khác nhau. Reviewer kiểm cả tables và allowed claims; covariance đúng trên observed cohort không đủ để gọi portfolio an toàn trong crisis khi crisis data missing.

<a id="s13"></a>
# 13. Governance, handoff và nguồn

## 13.1 Regressions từ Regime Lab không được quên

Các findings dưới đây là **archived findings A01…A16** trong audit ngày 11/09/2026, không phải source findings trên HEAD hôm nay. Agent phải map actual code/reproducer và existing tests; một issue đã fixed vẫn giữ regression. Không lấy absence của old module là proof bug đã gone. Không yêu cầu chạy lại toàn bộ lab để phát hiện lỗi nhỏ.

| Old finding | New requirement | Track |
|---|---|---|
| A01 Half one-way fee | Actual fee per fill and config alias binding, rerun affected selection not posthoc subtract | RI-02/08 INT-04 |
| A02 Initial params backdated | Prestart incumbent and fit/indicator ready/activation gate | RI-07/08 FWD-08 |
| A03 Nonconverged candidate scored | Validity gate first; failed/infeasible vs legitimate loss, actual trace reconciliation | RI-02/08 WFO-06 |
| A04 Fabricated fills, lost corrective exits | Actual engine feedback and commands, same trace/retention | RI-08/12 INT-07 |
| A05 HMA stop modes collapse | Typed active parameter schema, actual behavior difference/alias validation; no fake dimensions | RI-01/06 PAR-05/06 |
| A06 Execution resolution differs protocol | Actual resolved timeframe/fidelity, same clock & compare contract | RI-02 CLK-01/02, INT-06 |
| A07 First episode PnL missing | Opening valuation/return interval anchor and conservation | RI-04 MET-01/03/04 |
| A08 Wrong WFO baseline | Source-bind current public Mode4 per-fold causal and selector; correct roles | RI-08 WFO-03, INT-08 |
| A09 E copied D schedule | Actually execute intended response/timing arms and keep genuine identical decisions only with evidence | RI-07/08 FWD-10 |
| A10 Model revision as regime transition | Namespace mapping, eligibility and causal microsteps | RI-03/07 TAG-07/FWD-09 |
| A11 Response uses squared residual as context | Explicit features x_o and mature target Y; test similarity and anchor | RI-07 FWD-04 |
| A12 Insufficient support/no actual response deployment | Counts attempted/matured/eligible/switch, separate observational and policy outcome | RI-07/08 FWD-06/11, WFO-01/08 |
| A13 Candidate bank specialist admission missing | Frozen typed bank, support gates, optional specialized candidate admission and no hidden full-sample picks | RI-06/07 PAR-03/05/11 |
| A14 Feature ablation not decision value | Descriptive vs predictive vs selection/timing; no-state/price-vol and matched policy controls | RI-07 FWD-01/02/10 |
| A15 Minimum economic effect wrong scale | Materiality in same capital/return units, allocation and transition cost included consistently | RI-07 FWD-07/11 |
| A16 Claim hierarchy not fail-closed | Financial/causal invalidity blocks economic claims and all prior invalid subclaims | RI-12 ACC-06 |

## 13.2 Implementation tracker and reports

Use Q121 V1.4 phase reporting schema and repo `AGENTS.md` / `CLAUDE.md`. Add RI fields, do not supersede existing approvals. `acceptance_coverage_matrix` maps requirement → contract tuple → actual public path → data/oracle → expected/actual → test receipt. `source_binding_map` records source commit/symbol, owner and reused feature, gap, changed semantics. `ri_scope_matrix` separates `RI_REQUIRED`, `REUSE_REQUIRED`, `PROFILE_GATED`, `OPTIONAL_RESEARCH`, and release capability maturity. Every mandatory track reports dependencies and Q121 candidate revision; if Q121 changes affected contract, invalidate corresponding RI evidence and rerun targeted coverage. Preserve all old data and reports, no destructive git operations. No live/order/credential access for analytics; data agent owns acquisition. Do not start a full new branch/rewrite independent of Q121 source owner.

Example proposed research plan (JSON syntax tested, not real QuantBT config; values illustrative, not tuned defaults):

```json
{
  "schema": "quantbt.ri_plan.v1",
  "plan_id": "ri_dev_example",
  "purpose": "descriptive_and_calibration_research",
  "input_role": "development",
  "allow_holdout_selection": false,
  "regime_axes": ["direction", "efficiency", "volatility"],
  "context_scope": "caller_supplied_reference",
  "attribution_label": "START_ASOF",
  "return_basis": "net_mtm_twr",
  "dependence_view": "log",
  "allocation_view": "simple",
  "report_frequency": "1D",
  "missing_policy": "explicit_unknown",
  "conditional_annualization": "disabled_by_default",
  "support": {"min_daily_observations_for_comparison": 30, "min_episodes": 3},
  "parameter_panel": {"bank_id": "frozen_dev_bank", "common_sample": true},
  "forward_policy": {"enabled": false, "require_matured_targets": true},
  "execution_replay": "plan_only",
  "score_mutation": false,
  "allocation_mutation": false
}
```

For each RI track report:

```text
Status: PLANNED / IN_PROGRESS / BLOCKED_* / REVIEW_READY / APPROVED
Actual base/candidate SHA, wheel/core/native protocol, relevant Q121 prereqs
What was reused vs changed, exact public API and resolved contracts
Data/feature/labels/roles/fit/availability and scope, model validity
Math/economics expected vs actual, first divergence, negative controls
Requirements covered + actual tests/oracles, failure/skip reasons
Performance and resource counts (actual, not predicted multiplier)
Scientific conclusions by claim level (descriptive/response/selection/timing)
Potential decision: evidence and competing explanations, missing inputs
Compatibility, rollback, artifact manifest and reviewer receipt
```

## 13.3 Acceptance and completion

- [ ] Current working source and package identity pinned; Q121 in-flight change map and approvals understood.
- [ ] All ten RFC findings dispositioned without treating reported returns as test targets.
- [ ] Core regime tape and time/availability/unknown semantics certified, no future mutation before cutoff.
- [ ] Five regime performance views, monetary conservation, support, event/entry and episode boundaries correct on public results.
- [ ] Mechanism diagnostics can explain opportunity/participation/exposure/cost differences for representative alpha families; missing fields explicit.
- [ ] Parameter panel and selectors reuse existing geometry, typed schema and metrics; common bank, interaction, basin and local probes correct; no auto boundary/Mode4 routing.
- [ ] Forward maturity, cost, state/model revision, comparative budget and activation semantics verified; no claims from retrospective dates or insufficient support.
- [ ] Mode1/4/5 and sampler behavior preserved by default; opt-in integration with actual route, explicit path/decision scope, applicable label observer and complete trial audit. Continuous-account requirements apply to the declared estimand; reset-environment Mode5 remains intact (§2.4).
- [ ] APF conditional analysis, allocation and portfolio assembly use existing canonical authority, no separate accounting, no synthetic-NAV shared margin claim.
- [ ] Headless plots and numeric dossier match; directory/frames/notebook/CLI/portal adapters same outputs; no silent score or capital mutation.
- [ ] Installed candidate package tests, native/reference conformance, required Q121 regressions and performance pass or recorded owner-approved dispositions.
- [ ] All mandatory tracks have reviewed evidence; optional research unavailable explicitly guarded; release/merge/publish separately authorized.

**V1.1 supplemental review gates (in addition to V1):**

- [ ] Both causal start and actual exposure-time, net/gross campaign concentrations, benchmark and mix views are correctly labelled and reconcile to evidence.
- [ ] Family recipes produce appropriate hypothesis/abstention, recovery/competing risks, ID funnel, actual inventory and failure episode explorer with coverage; no hallucinated opportunity or PnL.
- [ ] Adaptive opportunity gap and parameter transfer use common feasible bank/units and known data roles; no automatic routing or hard boundary penalty.
- [ ] Conditional quality and actual policy value have common comparison clocks; all origin groups mature/purge; response-first and null/cost controls pass framework tests.
- [ ] APF within/between covariance and contribution reconcile; tail threshold scopes distinct; no independent margin calculator or changed score.
- [ ] All 40 V11 requirements mapped; six representative pilot categories dispositioned with source/public-route/claim evidence; independent review of scientific usability, negative result permitted.

No requirement for positive economic lift in this software upgrade. The outcome `no material regime value within tested scope` or `inconclusive` can be scientifically useful if implementation correct and evidence valid. Conversely positive backtest doesn't certify clocks/financial correctness. If a real pilot or profile lacks data, no fabricated coverage. No years-long deep L2 dependency for RI core. If user later wants new production switching model, make a separate frozen strategy/policy study and review; not implied by implementing these analytics.

### V1.2 acceptance closure

- [ ] Owner matrix và per-output preflight map actual source; exact TWR/populations không được RI tự tái tạo khi producer thiếu capability.
- [ ] Derived evidence, cache/reload và consumers kiểm current access/cutoff; path scopes không bị relabel.
- [ ] Terminal loss, simple/log eligibility, deficit và post-terminal/recapitalization theo canonical contract.
- [ ] Soft estimators, oracle partition controls và full-feature comparisons có tests đúng assumptions.
- [ ] Hypothesis family, repeated looks, stopping và confirmation feedback giữ xuyên report/run revisions.
- [ ] Opportunity lifecycle/denominator, recognition/settlement và toàn origin/package outcomes có evidence→claim trace.
- [ ] Model sensitivity khác sampling CI; missing stress observations giới hạn verdict đúng scope.
- [ ] APF size/resource và research–execution views dùng authority hiện có, common capital/horizon và pinned vintages.
- [ ] Provider batch/chunk/resume, age/boundary statuses và concurrency được qualify riêng.
- [ ] Quick/Research/Forward/APF slices chạy end-to-end; hypotheses không thay researcher choice hoặc actual winner.
- [ ] Q121 pilot/critical pairs được reuse; 64 V12 records có implementation dispositions và source/wheel evidence trước promotion.

Missing required evidence giữ affected blocker; không chuyển BLOCKED thành PASS. Numerical reference passes không đóng các checkbox implementation trên.

## 13.4 Source inventory and use

Local inputs inspected (exact files and hashes, copied source observations distinguished from design):

| Ref | Local source | SHA-256 | Use |
|---|---|---|---|
| L01 | `QUANTBT_REGIME_DIAGNOSTICS_UPGRADE_PROPOSAL.md` | `27edac6dc8f51e4bd0b7e015de21a7609cf6378a9841b00eac89d4079d78df55` | full RFC, ten reported issues, architecture, formula/API/visual requests; raw empirical evidence not reproduced |
| L02 | `QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md` | `436752f1b60877f24bfe8453b9e99f9abdf34bade345839b4cb7ab3f633955bc` | phase map and §37–43, existing economics/clock/acceptance/APF contracts; guide not actual source |
| L03 | `QUANTBT_MODE5_UPGRADE_V1_DIAGNOSTICS_FIRST_GUIDE_VI.md` | `661a2a3d83eed2b2592bfb98e3b4f8e3aa34bcd9740ec6b50c812f73753b99fe` | inspected sections 4.6–4.8, 5.4–5.7, 6.5; environments, utility/lower tail, geometry, advice, preserve method |
| L04 | `QUANTBT_ROBUST_SELECTION_REGIME_AWARE_WFO_RESEARCH_GUIDE_V1_VI.md` | `169197daf81adeebf428700f843892d886a366102d68869a3aae47277b417899` | §15–16 regime model outside engine, provider/causal decision contract, reuse |
| L05 | `REGIME_LAB_ACTUAL_SOURCE_AUDIT_VI.md` | `6c7695461be6f3f32c7606349325cf74ff934a9ce1548df32d5e18184fc32373` | reviewed summary and selected detailed findings, A01–A16 register; archived source audit, not current implementation |
| L06 | `REGIME_LAB_MODE4_CAUSAL_REBUTTAL_REPAIR_5_PHASES_FINAL_VI.md` | `bf983c2b63dd748d778a3d9c38360bfb6f081cb9b445d7a8044fbae63b2c7434` | section inventory and linkage to prior corrective plan; not a new full audit |
| L07 | `regime-lab-main.zip` | `2765bd069a5caf16921c3df03dfafd8f090f4fdd2de5e1550a5ce390c87a980f` | read `configs/lab09_claim_report.json`; reported invalid accounting and incomplete confirmation; no execution from archive |

Primary external references consulted 25/11/2026; versions/URLs may change. These guide design, not proof of QuantBT parity or latest HEAD:

| Ref | Source | Relevance |
|---|---|---|
| S01 | [NautilusTrader — Bar-Based Execution](https://nautechsystems.github.io/nautilus_docs/latest/concepts/backtesting/bar-execution/) | bar close availability and model-path limits |
| S02 | [NautilusTrader — Data timestamps](https://nautilustrader.io/docs/latest/concepts/data/) | event/init and ordering; initialization timestamp not universally measured receipt latency |
| S03 | [statsmodels — MarkovRegression](https://www.statsmodels.org/stable/generated/statsmodels.tsa.regime_switching.markov_regression.MarkovRegression.html) | filtering vs smoothing distinction; optional model provider, no assumption of existing QuantBT implementation |
| S04 | [Andrew W. Lo, The Statistics of Sharpe Ratios (2002)](https://rpc.cfainstitute.org/research/financial-analysts-journal/2002/the-statistics-of-sharpe-ratios) | serial dependence and annualization caveat; source abstract, not claiming every conditional metric has exact Lo inference |
| S05 | [Bailey & López de Prado, Deflated Sharpe Ratio](https://doi.org/10.2139/ssrn.2460551) | selection bias/non-normality motivation; not a replacement for chronological validation |
| S06 | [scikit-learn LedoitWolf](https://scikit-learn.org/stable/modules/generated/sklearn.covariance.LedoitWolf.html) | specific shrinkage estimator; compare same eligible joint sample |
| S07 | [Matplotlib pyplot.show](https://matplotlib.org/stable/api/_as_gen/matplotlib.pyplot.show.html) | figure save/show order and lifecycle |
| S08 | [scikit-learn TimeSeriesSplit](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TimeSeriesSplit.html) | chronological split and gap concept; label-maturity purging requires own contract, not solved by gap alone |
| S09 | [QuantBT public repository](https://github.com/BobbyAxerol/quantbt) | V1 cached README observation supports broad endpoint philosophy; current public-doc observations are separated below, and neither certifies the actual 1.2.1 working checkout |
| S10 | [NautilusTrader — Portfolio](https://nautilustrader.io/docs/latest/concepts/portfolio/) | authority-derived account/portfolio metrics and snapshot/report layers, not actual shared-margin certification |

### Nguồn public bổ sung của V1.2

Các trang dưới được đọc trong lượt audit 27/11/2026, dùng xác định owner/capability cần kiểm trên working checkout. URL main/latest là moving documentation; agent lưu actual source/wheel commit khi bind. Số performance/release claims trên nguồn không trở thành acceptance result của guide.

| Ref | Nguồn | Cách dùng |
|---|---|---|
| S11 | [QuantBT — Public Reporting V1](https://github.com/BobbyAxerol/quantbt/blob/main/docs/metrics/PUBLIC_REPORTING.md) | Existing report/population/return-capability owners và migration; lookup actual symbols ở RI-01 |
| S12 | [QuantBT — Shared Alpha Diagnostics](https://github.com/BobbyAxerol/quantbt/blob/main/docs/diagnostics/SHARED_ALPHA_DIAGNOSTICS.md) | Existing access/catalog/retention/geometry/advice contracts cần reuse |
| S13 | [QuantBT — Public Diagnostics-First Mode 5](https://github.com/BobbyAxerol/quantbt/blob/main/docs/mode5/PUBLIC_CALIBRATION_V1.md) | Reset/continuous bindings, completed decisions và schedule/continuation scope |
| S14 | [Howard et al. — Time-uniform confidence sequences](https://arxiv.org/abs/1810.08240) | Fixed-horizon vs repeated-monitoring inference; không yêu cầu estimator mới hoặc tự áp assumptions |

Corrections toán học và counterexamples V1.2 là suy luận/thiết kế trong guide, không kết luận implementation QuantBT hiện có đã mắc lỗi. L02 và public docs có thể chứa readiness stages khác nhau; VERIFIED_EXISTING cần source/route test thực.

## 13.5 Provenance / exact status at V1 handoff (historical snapshot, retained)

```json
{
  "document_id": "QBT-RDI-UPGRADE-V1",
  "prepared_on": "2026-11-25",
  "guide_revision": "V1",
  "target_foundation": "QuantBT 1.2.1 upgrade guide V1.4",
  "public_package_version_assigned": false,
  "local_rfc_read": true,
  "prior_contract_sections_reviewed": true,
  "actual_current_source_pinned": false,
  "rfc_market_results_reproduced": false,
  "repo_modified": false,
  "prior_guide_overwritten": false,
  "private_api_called": false,
  "market_backtest_performed": false,
  "quantbt_native_tests_performed": false,
  "work_tracks_planned": 12,
  "new_requirement_records": 112,
  "reference_probes_executed": 35,
  "reference_probes_passed": 35,
  "phase_status": "PLANNED",
  "scope_approval": "MAINTAINER_REVIEW_REQUIRED",
  "release_status": "NOT_IMPLEMENTED_NOT_PUBLISHED"
}
```

## 13.6 V1.1 revision provenance (historical handoff, retained)

Source file V1 được mở và giữ nguyên trên disk. Chỉnh theo các nội dung audit người dùng đã duyệt; không có current working branch hoặc raw real-alpha pilot evidence được cung cấp để verify. Không có external fact mới cần research thêm cho lần chỉnh specification này; sources V1 giữ nguyên, V1.1 additions là thiết kế/identities toán học/fixtures mới.

```json
{
  "document_id": "QBT-RDI-UPGRADE-V1",
  "guide_revision": "V1.1",
  "prepared_on": "2026-11-27",
  "source_file": "QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_VI.md",
  "source_sha256": "2f6390fac60b1271888e905d2cc6d00102150b90cdafb9981cd42577b992352e",
  "target_foundation": "QuantBT 1.2.1 upgrade guide V1.4",
  "work_tracks_planned": 12,
  "q121_phases_unchanged": 16,
  "inherited_requirement_records": 112,
  "supplementary_requirement_records": 40,
  "total_requirement_records": 152,
  "reference_probes_v1_rerun_passed": 35,
  "reference_probes_v1_1_passed": 22,
  "source_binding_required": true,
  "actual_current_source_pinned": false,
  "repo_modified": false,
  "prior_guide_overwritten": false,
  "quantbt_native_tests_performed": false,
  "market_backtest_performed": false,
  "real_alpha_pilots_executed": false,
  "release_status": "NOT_IMPLEMENTED_NOT_PUBLISHED"
}
```

Số requirement records là catalogue, không phải independent coverage hoặc tests đã pass. V1.1 không thay đổi main Q121 guide/historical companion hoặc methodology đã duyệt. Thực thi trên approved checkout sau source-binding, review và permissions phù hợp.

**Chốt:** RI phải giúp researcher hiểu được nguồn edge, điều kiện thất bại, tính bền của tham số và đóng góp portfolio. Mục tiêu không phải làm nhiều label hơn hoặc chứng minh bằng mọi giá regime model có predictive edge. Correctness, causal data, existing QuantBT authority, independent validation và thực dụng notebook/portal là điều kiện bắt buộc.


## 13.7 V1.2 revision provenance — current handoff

Đã tích hợp audit được người dùng duyệt vào các chương và từng RI track. Giữ V1.1 ở phiên bản trước, giữ main Q121/historical companion. Các semantics dễ gây hiểu sai được sửa trực tiếp; registers và scripts/reference results V1/V1.1 vẫn còn. Public documentation giúp xác định source-binding tasks, không xác nhận state của working branch 1.2.1.

```json
{
  "document_id": "QBT-RDI-UPGRADE-V1",
  "guide_revision": "V1.2",
  "prepared_on": "2026-11-27",
  "timezone": "Asia/Ho_Chi_Minh",
  "source_file": "QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_1_VI.md",
  "source_sha256": "9b5d29193f64616b2c3f89fea5ab7da8536a54aed1eda311317e103feec856c3",
  "target_foundation": "QuantBT 1.2.1 upgrade guide V1.4",
  "approved_change": "All follow-up audit recommendations approved in conversation",
  "work_tracks_planned": 12,
  "q121_phases_unchanged": 16,
  "inherited_requirement_records": 152,
  "supplementary_requirement_records_v12": 64,
  "total_requirement_records": 216,
  "reference_probes_v1_rerun_passed": 35,
  "reference_probes_v11_rerun_passed": 22,
  "reference_probes_v12_passed": 13,
  "total_reference_checks_rerun_or_executed": 70,
  "public_documentation_reviewed": true,
  "actual_current_source_pinned": false,
  "repo_modified": false,
  "main_q121_guide_modified": false,
  "historical_companion_modified": false,
  "quantbt_native_tests_performed": false,
  "market_backtest_performed": false,
  "real_alpha_pilots_executed": false,
  "implementation_requirements_status": "PLANNED_SOURCE_BINDING_REQUIRED",
  "release_status": "NOT_IMPLEMENTED_NOT_PUBLISHED"
}
```

Implementer bắt đầu RI-01 và RI-Q theo §11.1, mở rộng theo capability cần dùng. Financial, causal, inference, model/profile và usability evidence giữ phạm vi riêng. Mục tiêu của revision là đưa một nhận xét về alpha tới controlled experiment hoặc justified abstention, giữ QuantBT làm authority xuyên các endpoint và research/execution ecosystems.
