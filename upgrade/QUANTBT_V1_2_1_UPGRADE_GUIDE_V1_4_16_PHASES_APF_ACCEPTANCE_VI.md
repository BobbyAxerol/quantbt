# QuantBT 1.2.1 — Upgrade Guide V1.4: economics, multi-leg execution, Rust và APF
## Revision V1.4 — Khóa nghiệm thu hedge/legs/atomic/causal và ecosystem integration; giữ 16 phase

**Ngày tổng hợp/cập nhật:** 04/11/2026.
**Delta V1.4:** giữ đủ16 phases/96 WPs/năm issues, bổ sung Chương37–44 và tích hợp acceptance amendments vào từng phase. Có80 supplemental cases (hedge16, leg12, atomic12, causal16, ecosystem12, handoff12), tổng310 requirement records; không phải310 tests đã chạy. Khóa five handoff manifests, mini datasets, sparse-horizon/resume, actual-vs-projected hedge và cross-endpoint contracts. Không cần nhiều tháng/năm L2 để nghiệm thu core economics; observed/profile claims vẫn cần evidence đúng scope.
**V1.3 gốc được bảo toàn:** `QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_3_16_PHASES_APF_VI.md`, SHA-256 `30645469aa73a213675855c7ec33db7dcb850c844e36749d3b263bd6511c5f05`.
**Bằng chứng của revision này:**32 reference arithmetic fixtures đã chạy; chưa chạy QuantBT/native/market/venue tests. Nội dung nguồn và kết quả các revision cũ bên dưới là historical provenance, không phải source HEAD/venue rules được kiểm mới trong lượt này.
**Lịch sử delta V1.3:** kế thừa đủ 28 chương và năm issue #68–#72; bổ sung economics/identity/causal ordering/Rust safety/APF, 16 phase và 88 test requirements mới. Bản V1.2 gốc giữ riêng, SHA-256 `f0c0ea3e4bf7f16112b641143347713718bb7a9510ac9a6de499016bd6bbbd0b`. Historical acquisition vẫn thuộc companion riêng, không nhập downloader vào simulation core.
**Draft V1.1 gốc SHA-256:** `355bbc485c055d0df33a30ec88dce120729fbaa1502b7da2c335d239f20e0e09`. Không overwrite bản cũ.
**V1 gốc SHA-256:** `0c0a594a3549713b7606f1981a10c16180f63eca33abb40a1a19c208caf90cd5`.  
**Phiên bản mục tiêu:** `quantbt-engine 1.2.1`. Đây là target của bản nghiên cứu, không phải xác nhận package đã được phát hành.  
**Trạng thái:** `IMPLEMENTATION_PLAN_V1_4 / ACCEPTANCE_HANDOFF_SPECIFIED / SOURCE_BINDING_PENDING / ENGINE_NOT_EXECUTED / RELEASE_NOT_APPROVED`.  
**Trọng tâm:** correctness-first; instrument-agnostic; Rust-primary simulation; financial state và execution có thể kiểm toán; tốc độ end-to-end trên workload tương đương.  
**Đối tượng đọc:** Bobby, Claude, OpenCode và implementer/reviewer của QuantBT.  
**Quyền của lượt cập nhật:** bổ sung acceptance contracts/tests và handoff vào16 phase đã duyệt; không thêm phase hoặc mở rộng release tự động. Chưa sửa repository, đổi public defaults, chạy tài khoản thật, đóng issue hoặc publish. Agent chỉ bắt đầu implementation trên approved source/workspace và permissions của maintainer.

> **Kết luận định hướng:** nâng QuantBT bằng các contracts và primitives dùng chung cho sản phẩm, tài khoản, nghĩa vụ tài chính, lệnh, thanh khoản và execution nhiều chân. Không xây một engine riêng cho BETH, một accounting loop riêng cho ArbFunding, hoặc một bộ PnL khác cho options. BETH chỉ là một case kiểm tra của mô hình tổng quát.

### Đường đọc cho implementer/reviewer

- **Đọc trước khi bắt đầu:** [handoff/data packs](#v14-handoff) → [delta hedge](#v14-hedge) → [leg matching/atomicity](#v14-legs-atomic) → [causal/no-leakage](#v14-causality).
- **Đóng integration:** [ecosystem contracts](#v14-integration) → [test ladder/budgets](#v14-testplan) → [mapping giữ16 phase](#v14-phase-binding) → [provenance/math reference](#v14-provenance).

- [Quyết định mới, scope và alias APF](#v13-decision) → [canonical economics](#v13-economics) → [Rust/FFI/performance](#v13-rust).
- [APF bổ sung](#v13-apf) → [master plan 16 phase](#v13-phases) → [230 requirements kế thừa](#v13-tests) và [80 supplemental acceptance cases](#v14-phase-binding).
- [Phase reports và issue traceability](#v13-governance) → [provenance và arithmetic fixtures](#v13-provenance).

Chương1–28 là nền đã thảo luận; Chương29–36 là specification/phase plan V1.3. **Chương37–44 và các mục Q121-NN.I là phần khóa nghiệm thu V1.4**, ưu tiên ở đúng phạm vi bổ sung. Nội dung khác giữ nguyên; raw issues/source quotations không đổi. Không bỏ domain limitations để tăng tốc. **APF không là composite score mới; acceptance cases không phải market-efficacy evidence.**

---

# Mục lục

1. Mục tiêu, phạm vi và mức độ kiểm chứng
2. GitHub issues: năm open items từ export, analysis và resolution mapping
3. Điều giữ, sửa và không tiếp nhận nguyên văn từ proposal
4. Nguyên tắc instrument-agnostic và taxonomy sản phẩm
5. Kiến trúc authority và tương thích các endpoint
6. Units, quantities, giá, tiền và numerical policy
7. Tài khoản đa currency, debt, claim và nguồn vốn
8. Sizing, compounding và capital operations
9. Event clock, information frontier và lifecycle
10. Funding, borrow, yield, conversion và redemption
11. Margin, collateral, liquidation và options risk
12. Order algebra, order state và remainder
13. BBO, TIF, trigger, contingent orders và execution algorithms
14. Liquidity, slippage, queue, impact và fidelity
15. Multi-leg coordinator và từng domain arbitrage
16. Options, expiry, Greeks và hedging integration
17. Reporting, completion, attribution và audit
18. Rust performance và WFO/research integration
19. Tham khảo Nautilus và OKX: học gì, không suy ra gì
20. Scenario catalogue và tiêu chuẩn bằng chứng
21. Research requirements và dependency map — triển khai theo Chương33
22. Governance, compatibility, report mẫu và điều kiện chuyển sang guide
23. Sổ nguồn, hạn chế và phụ lục kiểm tra
24. Alpha–Portfolio Contribution Audit: diagnostics, allocation và replay
25. Export issues nguyên gốc và nguồn bổ sung
26. Contracts và endpoint dùng chung: archives, log returns và research–execution
27. Tích hợp góp ý agent đa chân: capabilities, fidelity và Data Layer boundary
28. Historical provenance V1.2, kiểm tra toán học và handoff cũ
29. Quyết định V1.3, economics/APF gaps và scope
30. Canonical economics, financial operations, identity và causal clocks
31. Rust/FFI ownership, public-path design và performance contracts
32. APF — methodology, additional diagnostics và economics
33. Kế hoạch 16 phase Q121-01…Q121-16
34. Conformance register bổ sung và test ladder
35. Traceability, phase reports, safety và release closure
36. Historical provenance V1.3, nguồn và arithmetic evidence
37. V1.4 handoff, mini acceptance packs và evidence axes
38. Delta hedge: economics, actual/projected exposures và16 cases
39. Leg matching, completion, atomicity và24 cases
40. Causal/no-leakage contracts và16 cases
41. QuantBT ecosystem integration và12 cases
42. Sparse horizon, checkpoint, coverage/budgets và12 cases
43. Mapping bổ sung vào16 phases và report/release gates
44. Provenance V1.4 và32 reference arithmetic fixtures

---

<a id="chapter-01"></a>
# 1. Mục tiêu, phạm vi và mức độ kiểm chứng

## 1.1 Bài toán cần giải

QuantBT cần mô phỏng được một chiến lược từ **intent hợp lệ** đến **economic outcome có thể giải thích**:

```text
Signal / target / order / package / financial-operation intent
    → validation và capacity checks
    → execution và actual fills
    → inventory, position, debt và claims
    → funding / interest / income / settlement
    → margin / liquidation / residual risk
    → account result + research evidence
```

Những loại tác vụ phải được xem cùng nhau: directional signals; event-driven/reactive; portfolio; basket; funding/basis/calendar/stat-arb; chuyển đổi nhiều currency; cross-venue; receipt-asset/debt/hedge loops; option packages và delta hedging. Một family có tên “arbitrage” không được mặc định risk-free.

Mục tiêu không phải hỗ trợ mọi venue bằng một tập heuristics mặc định. Mục tiêu là:

- Có **contract rõ** cho việc được hỗ trợ.
- Có **fail-fast** hoặc degradation có consent cho việc chưa đủ dữ liệu/capability.
- Tái sử dụng numerical/accounting authority thay vì duplicate state.
- Có đường chạy nhanh cho workload hẹp mà không bóp méo financial semantics.
- Trả đủ evidence để biết PnL, completion, residual và risk được tạo ra như thế nào.

## 1.2 Những điểm đã thống nhất để ghi nhớ

| Quyết định định hướng | Ý nghĩa |
|---|---|
| Correctness trước speed | Không promote chỉ vì kernel nhanh hoặc final equity trùng |
| Rust-primary từ simulation intent trở xuống | Python vẫn làm strategy, research, public façade, reports và reference oracle |
| Instrument-agnostic | Không có branch `if symbol == BETH/BTC/...` trong generic core |
| Venue rules là profile có version | Rules có hiệu lực theo thời gian, account mode và jurisdiction; không là constants toàn hệ thống |
| Một account authority | Order/event/target/portfolio/package/options áp dụng cùng financial primitives phù hợp product model |
| Nhiều specialized loops vẫn được giữ | Không ép target hay fast intrabar trả giá của một universal matching engine |
| Latent-depth là option | Không bắt mọi WFO trial chạy queue/Monte Carlo sâu |
| Fees, borrow, funding và settlement không là option bị bỏ âm thầm | Có thể chọn research economics đơn giản, nhưng phải khai báo và giữ giữa arms |
| Oracle/reference và external validation | Duy trì independent tests; không xóa Python oracle để tăng tỷ lệ Rust |
| Phase plan V1.3 | Requirements được map sang16 phases ở Chương33; chưa phase nào được thực hiện trong lượt soạn |
| Reusable diagnostics | Folder/in-memory inputs và cùng public contracts cho notebook/CLI/portal; không phụ thuộc portal DB |
| Dual return representation | Log returns cho dependence mặc định khi basis hợp lệ; simple returns/ledger cho financial aggregation |
| Cross-stage evidence | Backtest/paper/sandbox/live được đối chiếu có metadata, không ghép track record âm thầm |
| Historical acquisition tách owner | Companion riêng cho Data Layer; QuantBT chỉ tiêu thụ immutable contracts/capabilities |

## 1.3 Nguồn đầu vào và ranh giới chứng cứ

**[P01]** `quantbt_arbitrage_engine_upgrade_proposal.md`, 41.593 bytes, SHA-256:

```text
c1efbb9625166d46aaaae1d1dd010c3d974590862b6f47f1eaf24a967b524899
```

Đã đọc nội dung đầy đủ. Proposal tự mô tả baseline `2.0+` và target `3.0`; các tên phiên bản đó được giữ như **nội dung của proposal**, không trở thành version authority của QuantBT. Bản nghiên cứu này dùng target 1.2.1 do Bobby yêu cầu.

**Public repository:** đọc được một số source/docs qua web, nhưng snapshots trả về không đồng nhất: có `pyproject.toml` ghi 1.0.7 và README mới hơn ghi 1.1.1/0.4.2. Chưa pin được current HEAD. Không được dùng các snapshots đó để khẳng định bản 1.2.0 đang cài của Bobby còn mọi limitation cũ. [Q01–Q05]

**GitHub issues:** đã đọc export người dùng với năm open items #68–#72, bốn nonempty bodies, một title-only enhancement và hai closed context items. Mục 2 đã map đầy đủ. Đây là trạng thái trong export, chưa phải live GitHub/HEAD verification; chưa reproduce code bugs.

**Góp ý agent [AG01]:** đã đọc toàn bộ tài liệu Library `QUANTBT_OKX_ENDPOINT_DATA_EXECUTION_DISCUSSION_V1_VI.md`; không yêu cầu user re-upload. Tài liệu nguồn là discussion draft, không phải source-code audit hoặc coverage certificate. Chương27 có disposition table và ranh giới với companion historical.

**External research:** nguồn chính thức OKX và Nautilus đã được đọc trong lượt này. Các trang `latest`/help có thể thay đổi; phải pin phiên bản hoặc lưu evidence trước implementation. Một rule hiện tại không tự là historical truth cho backtest nhiều năm. [O01–O14, N01–N10]

**Không được làm trong lượt soạn này:** không checkout/modify repo người dùng, không chạy market backtest, không build native wheel, không gọi trading/private-account API, không thay settings, không xác nhận test suite hay execution benchmark đã pass.

## 1.4 Nhãn dùng xuyên tài liệu

| Nhãn | Cách hiểu |
|---|---|
| `USER_REQUIREMENT` | Nhu cầu và ranh giới đã được người dùng nêu |
| `PROPOSAL_CLAIM` | Mệnh đề trong tài liệu đính kèm; chưa mặc định đúng |
| `ISSUE_REPORT` | Symptom/assertion từ issue export; không đồng nghĩa current-source bug đã reproduced |
| `OBSERVED_CACHED_SOURCE` | Thấy trong snapshot source truy xuất được; cần đối chiếu HEAD |
| `OFFICIAL_DOC_RULE` | Rule có nguồn venue/framework chính thức; cần effective version |
| `DESIGN_PROPOSAL` | Thiết kế mới đề xuất trong bản này |
| `UNVERIFIED` | Chưa đủ nguồn, fixture hoặc khả năng tái hiện |
| `MODEL_ASSUMPTION` | Giả định simulation/calibration, không phải dữ liệu quan sát |

Trừ khi có ghi khác, các contracts mới, schemas và thuật toán trong các phần sau là **DESIGN_PROPOSAL**, không phải API QuantBT đã có.

---

<a id="chapter-02"></a>
# 2. GitHub issues: đã nhập đủ năm issue mở từ export người dùng

## 2.1 Snapshot và ranh giới kiểm chứng

**Nguồn mới [ISS01]:** `Pasted text(20261104-084740).txt`, nhận ngày 04/11/2026. File là JSON export gồm bảy issue records: năm `open` (#68–#72) và hai `closed` (#30, #41). Đây là snapshot người dùng cung cấp, không phải lời xác nhận trạng thái live của GitHub sau thời điểm export.

```json
{
  "schema": "quantbt.issue_intake.v2",
  "source": "USER_SUPPLIED_EXPORT",
  "received_date": "2026-11-04",
  "snapshot_open_issue_numbers": [68, 69, 70, 71, 72],
  "open_items_reviewed": 5,
  "open_items_with_nonempty_body": 4,
  "title_only_open_items": [72],
  "open_item_comment_counts_in_export": 0,
  "closed_context_items": [30, 41],
  "closed_41_comment_body_included": false,
  "snapshot_intake_complete": true,
  "current_live_state_verified": false,
  "current_head_pinned": false,
  "source_reproduction_performed": false,
  "status": "ALL_FIVE_OPEN_ITEMS_MAPPED_FROM_USER_EXPORT"
}
```

Issue #72 có `body=null`, không có comments trong export. Phần Portfolio Contribution Diagnostics là yêu cầu mở rộng do Bobby nêu trong cuộc thảo luận và đề xuất nghiên cứu ở Chương 24; không giả rằng toàn thiết kế đó đã nằm trong issue body. Các mốc `23 hours ago`, `4 days ago`... giữ như dữ liệu nguồn; không suy thành timestamp UTC chính xác.

SHA-256 export: `f10e878c9db2a66bec945f66686fcaac920bb21a83e13c045fb5057686eccc3b`.

Đã đóng blocker **đọc nội dung issue** của Draft V1. Blocker **reproduce trên đúng HEAD/core/native pair** vẫn còn. Không tự đóng issues hoặc tuyên bố bug đã được sửa. Các đường dẫn `file:///root/...` trong body chỉ là reference do người báo cung cấp, không chứng minh script đó đã được đọc/chạy trong lượt này.

## 2.2 Mapping đầy đủ vào scope 1.2.1

| Issue | Nội dung nguồn | Research requirements | Hướng xử lý và gate chính |
|---|---|---|---|
| #68 — Funding daily bị mất và symbol lookup silent zero | Report nêu mask dựa chuyển giờ và lệch keys giữa leg với funding dictionary | R-CLOCK, R-CARRY, R-PROD, R-OUT | Funding events độc lập bar clock; strict identity binding; missing khác explicit zero; daily/intraday reconciliation trên cùng state |
| #69 — Spot margin/borrow | Report nêu spot được xử lý như linear derivative không funding, thiếu borrow interest | R-PROD, R-ACCT, R-CARRY, R-RISK | Spot cash/inventory khác derivative; debt lifecycle và rate units; không charge borrow khi không có nợ |
| #70 — Triangular executable | Report nêu schema chưa executable, liên hệ việc thiếu three-leg atomic route | R-PKG, R-ARB, R-ACCT, R-LIQ | Currency-flow graph; actual-output-dependent quantities; N-leg capability; không mặc định three legs được venue bảo đảm atomic |
| #71 — Rebase hedge drift và independent-wick liquidation | Hai mechanics riêng, kèm workaround sweep reward vào funding | R-PROD, R-CARRY, R-RISK, R-PKG, R-OUT | Explicit yield/rebase/conversion và hedge policy; joint-path risk; tách stress bound khỏi realized liquidation; không lấy workaround làm canonical domain |
| #72 — Correlation, MI, MPT | Enhancement mới có title | R-ALPHA-PORT, R-OUT, R-PERF, R-ACCT | Read-only alpha/portfolio diagnostics, marginal allocation experiments và authoritative joint replay; Chương 24 |

#41 và #30 đã `closed` trong export. Chúng là **regression baselines** liên quan portfolio fees/slippage, turnover reversal, causal risk-parity, masks, và native order lifecycle. Không tự mở lại hoặc copy toàn backlog cũ sang 1.2.1. Cần tìm linked implementation/tests thực khi pin source. #41 có một comment theo count nhưng export không chứa comment body; không nói đã review comment đó.

## 2.3 Issue #68 — Funding event clock và instrument binding

### Nội dung issue báo cáo

`make_funding_mask` nhận diện crossings 00:00/08:00/16:00 có thể tạo toàn `False` khi tất cả daily bars có timestamp 00:00. Issue cũng báo `leg.symbol` không khớp dictionary key có thể silently trả rate 0.0. Đây là **reported failures**, chưa được rerun trên source hiện tại.

### Contract đề xuất

1. Một funding event có `event_id`, canonical instrument/account scope, entitlement/snapshot phase, reference price, settled rate, currency và posting timestamp.
2. Market observation grid không tạo hoặc xóa quyền nhận/trả funding. Daily candle có thể chứa nhiều funding events; missing candle không tự cancel cashflow.
3. Mapping từ user alias tới `InstrumentId` phải được validate trước run. Alias không rõ, duplicate hay conflicting bindings phải fail-fast.
4. Phân biệt `NO_FUNDING_PRODUCT`, `EXPLICIT_ZERO_RATE`, `MISSING_RATE`, `MISSING_SETTLEMENT_EVENT`, `UNSUPPORTED_SCHEDULE`. Không điền rate=0 im lặng.
5. Aggregation daily chỉ được coi exact nếu position entitlement, reference-price/notional và currency conventions làm phép gộp tương đương. Nếu có intraday fills, rate changes hoặc liquidation, daily prices đơn thuần không xác định được cashflow; cần events/state hoặc ghi approximation rõ.
6. Predicted funding phục vụ strategy và settled funding phục vụ ledger là hai data roles. Không dùng settled rate sớm hơn availability.

### Golden fixtures

- Cùng một fixed-position path và ba settlement events, chạy reporting 1m/1h/1D phải cùng total cashflow.
- Thay quantity giữa settlement 1 và 2: mỗi event dùng actual eligible quantity của nó.
- Funding đúng bar/clock boundary: enforce sequence đã định, không tùy thứ tự dictionary.
- Replay duplicate `event_id`: không debit hai lần; cùng event trên hai instruments khác nhau không bị dedupe nhầm.
- Alias sai hoặc thiếu required stream: fail trước simulation. Một explicit zero được chấp nhận và có provenance.
- Annual rate, per-event rate, percentage và decimal phải reject khi nhầm units; không infer theo độ lớn value.

Không giải quyết bằng cách gán tất cả daily-mask bằng `True` hoặc cộng ba rates nếu notional thay đổi. Không giữ monkey-patch wrapper làm authority vĩnh viễn.

## 2.4 Issue #69 — Spot inventory, margin borrowing và debt

### Nội dung issue báo cáo

Report mô tả spot leg được gắn `ContractType.LINEAR` và chịu derivative accounting, không tự tính borrow. Sự thiếu borrow là một symptom; cần kiểm cả principal/inventory/currency semantics trước khi chỉ thêm interest debit.

### Contract đề xuất

- Fully-funded spot: debit quote, credit base; không tự có margin debt hoặc funding.
- Leveraged long spot: tạo quote debt theo borrowing authorization; dùng proceeds mua base; interest đúng currency.
- Short spot: vay base, bán base; liability vẫn bằng base, chịu biến động giá và interest; close trade không tự chứng minh debt đã được repay.
- Borrow request có capacity, collateral, rate-source và approval; không cấp credit vô hạn khi balance âm.
- Principal, accrued interest, payable interest và capitalized interest tách nhau. Chỉ compound vào principal nếu product rule cho phép.
- Borrow rate/events phải phù hợp venue profile và lịch sử; không gọi một daily APR constant là venue-exact hourly borrowing.
- Loan, stake, redeem, transfer và repay đều là financial operations qua authority chung, không PnL adjustment do strategy tự viết.

### Golden fixtures

Borrow/repay cùng giá không fees/interest tạo NAV delta=0; fully-funded spot không bị charge interest; short base chịu đúng mark liability; rate thay trong giờ/giữa kỳ đúng accrual; thiếu borrow capacity reject; debt còn sau liquidation phải được giữ; cashflow reconcile theo currency.

## 2.5 Issue #70 — Triangular executable không đồng nghĩa ba legs atomic

### Nội dung issue báo cáo và điểm cần hiệu chỉnh

Issue trích schema-only limitation và diễn giải thành thiếu khả năng execute ba chân đồng thời trong một atomic order. Một schema chưa executable là gap có thật theo report; nhưng số chân và atomicity là hai dimensions khác nhau. Không suy từ limitation của `TriangularArbSpec` rằng mọi `BasisArbitrageSpec` chỉ hỗ trợ đúng hai legs nếu chưa đọc actual source.

### Contract đề xuất

Biểu diễn cycle như directed currency-flow graph. Ví dụ A→B→C→A:

```text
Leg 1: spend A; receive B after fee/rounding
Leg 2: spend actual available B; receive C
Leg 3: spend actual available C; receive A
```

- Mỗi edge có instrument, side, account/venue, quantity units, fee currency, execution policy.
- Sequential quantity từ actual net output, không từ requested theoretical quantity.
- Prefunded concurrent legs là contract khác: có thể gửi cùng lúc nhưng vẫn độc lập về fills và failure.
- `AtomicBarSimulation` là assumption của simulator; native atomic execution chỉ được claim khi có product/channel cung cấp contract ấy.
- N legs không tạo N independent cash pools. Reservations/liquidity/fees dùng shared account và shared-consumption semantics.
- Partial leg, dust và unfinished cycle phải hiện trong residual ledger. Unwind là actual execution, không rollback fill đã commit.

### Golden fixtures

Cycle 3 và 4 currency; fee charged in input/output/third currency; partial primary; lot/min-notional mismatch; last leg reject; cancel in flight; insufficient prefunding; balance conservation/dust; positive theoretical cross-rate nhưng net result âm sau actual fees; two FOK successes không cấp atomicity cho leg thứ ba.

## 2.6 Issue #71A — Receipt/rebase exposure và workaround cash sweep

### Nội dung issue báo cáo

Reported use case nhân underlying price với receipt exchange ratio và yield accumulation, sau đó `freeze_on_entry=True` giữ quantities ban đầu. Report nêu khoảng 11,5% unhedged exposure tích lũy và workaround sweep reward vào funding channel để price-delta PnL bằng zero.

### Phân tích domain — không tiếp nhận workaround như lời giải chính thức

`freeze_on_entry` giữ quantity là một policy có thể đúng. Hedge drift phát sinh khi economic exposure thay đổi nhưng hedge policy không cập nhật. Fixed token units, fixed underlying-equivalent delta và fixed notional không tương đương.

Hai conventions cần support riêng:

1. **Rebasing receipt:** token quantity tăng, exchange ratio có thể cố định.
2. **Non-rebasing share:** quantity cố định, exchange ratio tăng.

Nếu exchange ratio đã chứa yield mà lại nhân thêm yield accumulation thì có thể double-count. Nếu dùng total-return-adjusted price cho simulation nhưng đồng thời trả reward cashflow thì cũng có thể double-count. Report chưa đủ để xác định trường hợp nào xảy ra; phải có source/data convention và reproducer.

Với `q` shares và `c_t` underlying/share, exposure xấp xỉ `q*c_t` chỉ khi conversion/basis assumption cho phép. Tổng delta còn phải tính debt, spot, other derivatives và sensitivity của conversion/basis. Không mặc định haircut là delta multiplier.

**Không chuyển staking/yield sang funding channel trong canonical engine.** Sweep là một strategy/treasury policy: credit reward đúng asset, bán/chuyển đổi tại executable price khi cần, trả fees/slippage, credit cash và hedge lại theo policy. Economic cashflow giữ đúng type.

Không đặt tiêu chuẩn mọi ngày `Price_Delta_PnL=0`: basis/depeg, discrete hedge, borrow-unit growth, execution delay và fees tạo residual hợp lệ. Chỉ exact golden fixture với đồng nhất prices và hedge tức thời không chi phí mới có kỳ vọng zero price component.

APR và APY khác nhau: `APY/365.25` cộng lãi ngày không mặc định là daily effective rate của APY. Rate conversion phải có convention và benchmark.

### Golden fixtures

Rebase-unit và share-rate models tương đương economic NAV/exposure dưới equivalent inputs; không double-yield; hedge fixed units tạo drift được đo; delta-neutral rebalance có orders/costs thật; reward sweep không thay funding stats; receipt rename không đổi result; source ratio missing/future phải chặn hoặc explicit degraded; debt-base exposure được trừ đúng.

## 2.7 Issue #71B — Joint intrabar path và liquidation

### Nội dung issue báo cáo

Report nêu engine cộng long-leg low và short-leg high như simultaneous worst equity rồi liquidate, tạo false loss cho hedge đồng biến. Code excerpt và số leverage/MMR là nội dung report, chưa tái hiện trên candidate HEAD.

### Phân biệt cần giữ

- Với **cùng underlying path và exact offsets**, long low cùng short high không phải một realized concurrent state.
- Với hai instruments khác nhau, basis/dislocation có thể xảy ra; không tự tuyên bố mọi low/high kết hợp đều bất khả thi.
- OHLC riêng từng leg không đủ biết joint timing. Historical correlation cao không chứng minh không thể decouple.
- Independent extrema có thể là **conservative stress bound**, nhưng không được tự ghi như actual historical liquidation/fill trace.

### Risk path proposal

```text
Observed joint microbars/ticks, khi có
→ common-factor + basis path assumptions có version, khi phải mô phỏng
→ uncertainty envelope/stress range, khi data không đủ để quyết định chắc chắn
```

Actual simulation/liquidation dùng một coherent event path. Stress engine có thể chạy cả independent-extrema adversarial scenario nhưng tách result: `SCENARIO_STRESS`, không sửa historical NAV như đó là observed event.

Không sửa bằng cách chỉ check close hoặc tắt liquidation. Không cho phép account partitions khác nhau net margin chỉ vì global delta gần zero.

### Golden fixtures

Hai linear legs cùng price tape, quantities đối nhau, không fees/carry: price PnL bằng zero trên mọi common path. Mark/margin contract vẫn có thể yêu cầu positive capital. Shock basis riêng tạo loss thật. Trong isolated/venue partitions, thiếu margin từng account vẫn được xử lý. Price-vs-margin model và collateral shocks tách riêng. Thiếu joint-path evidence phải hiển thị uncertainty, không tự pick path favorable.

## 2.8 Issue #72 — Nâng từ heatmap lên Alpha–Portfolio Contribution Audit

Issue title yêu cầu Correlation, MI và MPT. Bobby bổ sung mục tiêu cụ thể: khi alpha mới backtest xong, phải biết nó trùng lặp hay bổ sung gì cho alpha pool và portfolio hiện tại, bên cạnh standalone metrics.

Hướng thiết kế ở Chương 24 gồm:

```text
Comparable evidence
→ dependency/factor/tail diagnostics
→ fixed-policy marginal insertion/replacement tests
→ chronological constrained allocation research
→ QuantBT shared-account replay
→ evidence dossier, không auto deploy/rebalance
```

Đây là analytics/research capability dùng engine results; không là order type, không là một financial ledger khác. MPT/HRP/CVaR là research allocators xuất target plan, không trở thành rule mặc định trong execution core.

## 2.9 Trạng thái đóng intake và công việc còn lại

| Item | Trạng thái |
|---|---|
| Đọc tất cả năm open items trong export | COMPLETE; #72 title-only được ghi rõ |
| Đọc bốn nonempty bodies | COMPLETE |
| Open comments | Export ghi 0 cho cả năm; không có body cần thêm |
| Closed #30/#41 làm regression context | COMPLETE ở mức body; #41 comment chưa có nội dung |
| Map vào research requirements | COMPLETE trong draft này |
| Xác nhận live HEAD/version | NOT_DONE |
| Reproduce current failures, inspect monkey-patches | NOT_DONE |
| Sửa source, close issues, promote capability | NOT_AUTHORIZED/NOT_DONE |

Mỗi issue khi implementation phải bổ sung `baseline_commit`, public route, reproducer, first divergence, code owner/module, fixtures, status `PRESENT/ALREADY_FIXED/DOC_GAP/NEEDS_REPRO`. Không thay reported facts bằng inference. Phase mapping đầy đủ ở §35.1; current source reproduction vẫn chưa làm.

---

<a id="chapter-03"></a>
# 3. Điều giữ và sửa từ proposal gốc

## 3.1 Giữ nhu cầu, không mặc định chấp nhận mọi assertion

Proposal nêu funding/basis/staking-perp/cross-swap/options-perp, multi-currency liabilities, margin, nhiều clocks và reporting. Đây là một use-case inventory có giá trị. [P01 §§1–3]

Tuy nhiên, một issue thực cần reproducible evidence theo đúng phiên bản. Các số như haircut 0,85, offset 95–98%, margin 3–5%, fee discount 50% hay redemption 5–10 ngày không được chuyển thành constants mặc định.

## 3.2 Bảng hiệu chỉnh luận điểm

| Mệnh đề/ý tưởng cũ | Điều giữ | Điều cần sửa trong V1.2.1 |
|---|---|---|
| Account scalar chưa đủ cho debt/receipt/options | Multi-asset balance sheet là cần thiết | Một negative cash không tự là borrow được chấp thuận |
| Constant notional tự de-leveraging là bug | Sizing phải rõ và có compounding policies | `q=N/P` đúng cho constant-notional; tách fixed units, equity weight, reinvestment |
| `%_equity` chưa support | Cần reproduce đúng endpoint | Cached native portfolio đã có equity-aware branch; không xây lại trước kiểm HEAD [Q04] |
| NAV replay trùng 100% chứng minh strategy đúng | Useful cho external-NAV analytics | Không kiểm chứng loan, fills, funding, margin hay liquidation phía trong NAV |
| PM = SPAN 16 scenarios | Cần scenario portfolio risk | OKX MR1 công khai 21 simulations và các charges khác; không universal SPAN [O03] |
| BETH collateral = ETH hedge offset | Cần model collateral và delta | Eligibility, haircut, economic exposure, risk-unit treatment là bốn thuộc tính khác nhau |
| Mint/redeem luôn 1:1, miễn phí, tức thời | Conversion channel cần engine support | Ratio, capacity, fee, delay, claim state và reward eligibility là dữ liệu/profile |
| Native spread = full fill mọi quantity, zero slippage | Có matched-leg atomic execution | Atomic matched fills khác parent completion; có spread book riêng [O07] |
| Auto roll/auto delta hedge là lifecycle | Settlement/expiry thuộc engine | Contract choice, roll timing, hedge target là policy explicit; không tự thêm alpha logic |
| Theta/basis là cash income riêng | Attribution rất cần | Không cộng lại theta/basis khi đã nằm trong MTM/leg PnL |
| Mở một Numba arbitrage kernel mới | Façade chuyên biệt có thể hữu ích | Reuse Rust/shared primitives; không tạo financial authority thứ hai |
| Sửa xong trở thành số 1 thị trường | Giữ tham vọng về quality | Chỉ claim capability/performance đã đo, không tuyên bố xếp hạng không có benchmark |

## 3.3 Ví dụ constant-notional cần giữ trong docs

Giả sử không phí, không income, giá từ 100 lên 150:

```text
Fixed units 1:         quantity vẫn 1; value 150.
Constant notional 100: target quantity 100/150 = 0,6667.
Equity-relative:      quantity phụ thuộc equity snapshot và weight policy.
Reinvest distributions: hành động riêng sau khi income được available.
```

Sự khác nhau là contract, không tự là engine bug. So sánh các routes chỉ hợp lệ khi target semantics, sampling/rebalance clock và fees giống nhau. Synthetic NAV giữ một unit không phải model của underlying capital structure.

---

<a id="chapter-04"></a>
# 4. Instrument-agnostic: thiết kế theo thuộc tính, không theo ticker

## 4.1 Không tạo `BETHAccount` hoặc `BETHBacktestEngine`

Một engine tổng quát phải biểu diễn được các family sau bằng metadata/policies:

| Family | Thuộc tính cần mô hình |
|---|---|
| Spot cash asset | Base/quote settlement, inventory, fees, availability |
| Margin asset/debt | Principal, interest, rate contract, capacity, repay sequence |
| Linear/inverse/quanto derivative | Quote/settlement units, multiplier, payoff/marking conventions |
| Dated hoặc perpetual instrument | Last trading, maturity, settlement, funding độc lập |
| Receipt/yield-bearing asset | Underlying claim, conversion ratio, reward/rebase/share-price mechanism |
| Lending/vault share | Claim units, redemption value, gates, liquidity/lock |
| Exchange-defined spread | Tradable spread price, leg ratios, allocation of fills/fees |
| Option | Premium, payoff, exercise style, settlement và risk inputs |
| Transfer/redemption receivable | Asset in transit hoặc claim chưa spendable, not necessarily tradable |

**Debt không phải một sell order.** Conversion không mặc định là CLOB trade. Một claim có thể không có order book. Mọi loại state vẫn phải có valuation/accounting contract.

## 4.2 Hai ví dụ cố ý khác nhau để chống overfit kiến trúc

```text
Fixture A: quantity-stable receipt token + rewards paid separately.
Fixture B: share quantity cố định + conversion value/share tăng.
```

Core không được tăng cả quantity và conversion value để phản ánh cùng yield hai lần. Một profile hybrid chỉ được phép nếu hai cashflow sources thật sự khác nhau và có reconciliation.

Tài liệu OKX về BETH là một fixture tham chiếu: có mint ratio, reward entitlement và redemption behavior. Những thông số riêng được đưa vào profile, không vào generic kernel. [O08]

## 4.3 Instrument identity và capabilities là hai lớp khác nhau

```text
InstrumentId  = stable venue/entity/product identity
DefinitionKey = instrument_id + metadata_revision/effective_interval
AccountKey    = venue_id + legal/account/subaccount_id
PhysicalPositionKey = account_id + instrument_id + position_side
AttributionBookKey  = physical scope + book/alpha lineage
AssetKey      = asset/currency ID + network/wrapper identity khi có ý nghĩa
```

Không dùng symbol string duy nhất để net positions giữa venues. Display aliases có thể đổi mà identity không đổi; khác asset dù cùng ticker không được nhập lại thành một currency. **Hiệu chỉnh V1.3:** metadata update không đổi stable identity; physical positions khác attribution books. Chi tiết normative ở §30.1.

Product profile khai báo các thành phần có thể phối hợp:

```text
payoff_model
premium/cash_exchange_model
maturity/lifecycle_model
funding_contract (optional)
borrow_eligibility (optional)
yield_contract (optional)
settlement_convention
collateral_eligibility_ref
risk_factor_mapping
order/venue_rule_profile
```

Không hardcode `FUTURE => không funding` hay `PERPETUAL => không expiry`: tài liệu X-Perps của OKX cho một ví dụ sản phẩm có ngày đáo hạn và cơ chế funding. Bài học kiến trúc là composition theo contracts, không thêm exception theo ticker. [O13]

## 4.4 Profile version phải có phạm vi thời gian

```text
profile_id / schema_version / content_digest
venue / jurisdiction / account_mode
valid_from / valid_to
published_at / known_at
source references / fixture references
historical coverage / approximation status
```

Rule dùng để mô phỏng venue tại thời điểm t khác thông tin mà strategy biết tại t. Nếu chỉ có rule hiện tại và dùng cho lịch sử, report phải ghi `CURRENT_RULES_COUNTERFACTUAL`; không phát `HISTORICAL_VENUE_EXACT`.

## 4.5 Bài kiểm tra chống hardcoding

Đổi tên `BASE_X`, `QUOTE_Y`, `RECEIPT_X`, venues và instrument IDs mà giữ metadata, event tape và economic contracts tương đương → kết quả kinh tế phải giữ nguyên trong tolerance.

Đổi decimals, multiplier, settlement currency hoặc ratio thì kết quả phải đổi theo đúng units. Không “name-invariance” bằng cách bỏ qua metadata.

Một linter cấm special-case ticker trong core chỉ là lớp phụ; các metamorphic fixtures trên mới kiểm tra semantics. Venue adapters/configs được phép chứa mapping tên thật, nhưng không được lấn sang generic economics.

---

<a id="chapter-05"></a>
# 5. Kiến trúc authority và endpoint compatibility

## 5.1 Tách strategy khỏi simulation

```text
Python public façade / strategy / optimizer
                ↓ typed immutable request + dynamic commands
Rust execution plan
    ├── market/instrument/profile validation
    ├── scheduler / exchange state
    ├── target/event/intrabar specialized kernels
    ├── order matcher / execution algorithms
    ├── package coordinator
    ├── account / debt / cashflows / risk
    └── metrics / event journal / native result
                ↓ lazy result adapters
Python pandas / reports / external validator
```

Các tên module/crate là boundary đề xuất. Trước khi extract/create crate phải map vào current workspace thực. Không xây lại OrderArena, prepared requests, worker pool, native result hay compatibility machinery đã được thực hiện trong các nâng cấp trước.

## 5.2 Ownership matrix

| State/logic | Authority đề xuất |
|---|---|
| Feature/signal, alpha thesis, hedge ratio estimation | Strategy/research layer |
| Target hoặc package được muốn | Strategy/policy |
| Tradability, tick/lot, clocks, order acceptance | QuantBT/venue profile |
| Actual fills, fee role và remaining quantities | QuantBT execution |
| Cash, inventory, debt, claims, PnL | QuantBT account ledger |
| Funding/interest/settlement application | QuantBT lifecycle/cashflow engine |
| Hedge target từ policy đã khai báo | Explicit policy; executor không invent target |
| Residual detection, reservations và recovery execution | QuantBT coordinator |
| Margin requirements và liquidation actions | Versioned risk/venue model |
| Standard metrics và attribution | Native reducers trên authoritative events |
| Charts và report presentation | Python/adapters; không tính lại financial truth khác |

## 5.3 Một authority không có nghĩa một loop hoặc một universal AccountState

Nên có product-specific primitives và composed account policies. Fast linear account có thể giữ specialized storage; multi-currency account có currency ledger và claim book. Cùng business operation phải có cùng contract/oracle, nhưng không buộc fast target run phải allocate option chain hay order arena.

Không sử dụng shadow Python cash/position để đẩy tốc độ hoặc cung cấp callback context. Python read views lấy từ state authority, có ownership/lifetime an toàn.

## 5.4 Endpoint coverage research matrix

| Surface | Hướng giữ/nâng |
|---|---|
| `signal_notional`, `pct_equity`, target variants | Giữ fast direct target route; explicit timing/sizing; không giả order-book behavior nếu không support |
| `portfolio` | Shared account, constraints, risk và attribution; target construction vẫn external |
| `event_driven`, `orders` | Order lifecycle đầy đủ trên capability đã certify, actual feedback cho callbacks |
| `intrabar_bracket` | Specialized bracket/trailing contract; không thay bằng generic event loop nặng nếu không cần |
| `fill_replay` | Accounting certificate cho supplied fills/cashflows, không chứng nhận matching realism |
| `basket`, `arbitrage` | Lower về cùng package/account primitives, không tự cộng equity từng leg |
| `ArbFunding`/funding façade nếu tồn tại | Tên public phải inventory; funding package là contract chứ không engine riêng |
| `options` | Option valuation/lifecycle nối shared ledger/risk; giữ premium conventions |
| WFO/optimization/Mode 4/Mode 5 | Reuse evaluators; capability-aware scoring, không mất financial events hay trial audit |
| Nautilus validation | Independent comparison theo common contract; không là default truth của mọi venue |
| External NAV analytics | Cho phép analytics/replay, gắn claim khác native multi-leg simulation |

Public method names hiện có phải được pin bằng source/wheel. Bản này không sáng tác runnable imports cho API chưa tồn tại. Cached endpoint docs và source chỉ là discovery aid. [Q02–Q05]

## 5.5 Capability descriptor theo tổ hợp

```text
endpoint + input_kind + product_contract + account_model
+ instrument_constraints + execution_policy + TIF/flags
+ liquidity_model + package_policy + lifecycle_feeds
+ output_retention + backend + protocol_version
```

Các trạng thái riêng:

```text
SCHEMA_ONLY
EXECUTABLE_EXPERIMENTAL
DOMAIN_CERTIFIED
EXPLICIT_NATIVE
AUTO_ELIGIBLE
UNSUPPORTED
```

Metadata còn phải ghi `observed/model_based`, historical-rule coverage, unsupported fallback reason và source identity. `backend=rust` không tự chứng minh realism hoặc full-native control flow.

---

<a id="chapter-06"></a>
# 6. Units, quantities, giá, tiền và numerical policy

## 6.1 Không dùng một `size` không đơn vị

Mỗi field phải khai báo:

```text
base quantity / quote amount / contract count / share units
price currency per base unit
contract multiplier và payout currency
quantity step / price tick / settlement precision
requested sizing basis / execution sizing basis
```

Một market buy theo quote amount khác order theo base quantity. Phải tính actual base nhận được sau fees và rounding; không giả base quantity biết trước khi fill.

OKX docs phân biệt `fillSz` của fill gần nhất với `accFillSz` tích lũy; đơn vị spot/margin và contracts cũng khác nhau. Adapter không được cộng `accFillSz` như incremental fills. [O01]

## 6.2 Các công thức reference giới hạn

**Linear derivative**, signed contracts q, multiplier m base/contract:

\[
PnL^{quote}=q\,m\,(P_{exit}-P_{entry}).
\]

**Inverse contract** kiểu fixed quote-face-value c/contract, signed contracts q, settlement bằng base:

\[
PnL^{base}=q\,c\left(\frac1{P_{entry}}-\frac1{P_{exit}}\right).
\]

Đây là hai contract examples, không là công thức mặc định cho quanto hoặc mọi option. Unrealized PnL phải dùng mark source/version đúng; reporting-currency valuation còn cần FX tại thời điểm định giá.

**Spot:** buy q base, giá P quote/base, trước fees:

\[
\Delta A_{base}=q,\qquad \Delta A_{quote}=-qP.
\]

Nếu fee bằng base thì quantity spendable nhận được giảm. Nếu fee bằng token khác thì debit token đó, không trừ thêm quote cash theo convenience.

## 6.3 Quantization và common-lot problem

Quantization có policy theo side/action: floor quantity để không vượt capacity; price rounding phải giữ limit/trigger intent theo contract. Không dùng một `round()` chung cho tất cả trường hợp.

Ví dụ common step đã phát hiện trên snapshot helper:

```text
Capacity = 0,50 base
Leg A step = 0,06
Leg B step = 0,10
Round tuần tự có thể ra 0,40: hợp B nhưng không hợp A.
Common feasible quantity trong case này = 0,30.
```

Với decimal/rational steps và unit hedge ratio, có thể quy về integer lattice rồi tìm common multiple. Với leg ratios/multipliers khác nhau, cần constrained integer allocation và residual tolerance. Không giả mọi package bắt buộc exact equal base quantity. Helper source cần re-check tại HEAD trước gắn bug hiện tại. [Q03]

## 6.4 Numeric design

Giữ typed units, centralized quantization, explicit rounding và overflow/finiteness checks. Dùng integer ticks/lots khi phù hợp; money accumulation phải có precision/rounding contract; pricing/risk có thể dùng f64 có tolerance.

Không triển khai một full numeric rewrite đồng thời đổi account semantics, public ABI và order matching. Chọn chính sách số học bằng fixture/performance evidence, không chỉ khẩu hiệu “financial code phải Decimal”.

State IDs, event sequence, integer lots, currencies và statuses phải exact. Floating PnL/risk có absolute+relative tolerance theo scale được khóa; không dùng một epsilon bất kỳ che sai units. Numeric overflow, NaN và thiếu mark không được biến thành zero.

---

<a id="chapter-07"></a>
# 7. Tài khoản đa currency, debt, claims và nguồn vốn

## 7.1 State model tổng quát

Một account aggregate nên có các subledgers, không chỉ `cash[ccy]`:

```text
Owned assets: available / reserved / locked
Debt: principal / accrued interest / capitalized interest / payable fees
Receivables/payables: settlement, income, redemption, transfer
Derivative positions: quantity, cost basis, realized/unrealized PnL
Order/parent/package reservations
Margin and collateral state
External capital flows
Attribution và reconciliation counters
```

Internal transfers giữa funding/trading/subaccounts là operations có scope. Ở parent portfolio aggregate, transfer nội bộ không là external alpha profit; ở subaccount view, nó vẫn là cash transfer cần TWR/capital attribution đúng.

## 7.2 NAV, wallet, collateral và buying power

Một identity biểu diễn, với mọi term được định nghĩa không chồng lặp:

\[
NAV_t=\sum_c FX_{c\to R,t}(A_{c,t}+Rec_{c,t}-Debt_{c,t}-Pay_{c,t})
      +\sum_j V^{deriv}_{j,t}.
\]

Derivative value chỉ là phần chưa được ghi vào wallet/asset balances. Option premium-based position được định giá một lần; futures notional không phải asset cash được cộng vào NAV.

Đối với simple linear cash-settled account:

\[
Wallet=Initial+RealizedPnL+SettledIncome-Fees-PaidInterest+ExternalFlows,
\]
\[
Equity=Wallet+UnrealizedPnL+NetUnsettledClaims.
\]

Realized PnL counters là attribution, không cộng lần hai nếu đã vào wallet. Accrued interest dù chưa thanh toán vẫn là liability theo accrual contract; payment chỉ chuyển liability sang cash debit, không lại ghi expense lần hai.

**Collateral-adjusted equity** là output của margin policy, không là economic NAV. Haircuts có thể phụ thuộc quantity tiers và account eligibility. Chỉ đổi haircut không được tự tạo price PnL.

**Available-to-spend theo currency**, **available margin**, **borrow capacity** và **withdrawable amount** là bốn queries khác nhau. Không trả một số `availEq` rồi mọi operation cùng sử dụng như cash.

## 7.3 Borrow principal không tạo profit

Borrow operation cần preflight:

```text
Currency/asset được phép vay?
Credit/pool capacity còn bao nhiêu?
Collateral eligibility và account mode?
Rate/quota/fee quote còn hiệu lực?
Action có làm vượt concentration/risk limits?
```

Sau approval, asset và liability tăng cùng principal. Không giả balance âm luôn được auto-borrow vô hạn.

Repayment phân biệt principal, accrued interest, fees và thứ tự netoff theo profile. Không cho repay bằng locked asset hoặc receivable chưa settled. Partial repayment và borrow recall phải có event semantics.

Official OKX docs phân biệt auto-borrow, potential borrowing và những liabilities có interest-free treatment; lab phải nạp rule đúng chứ không suy trực tiếp từ dấu balance. [O09–O10]

## 7.4 Nợ phải đi vào economic exposure

Ví dụ không theo instrument thật:

```text
Receipt claim tương đương +500 units BASE_X
Debt BASE_X = 400 units
Net exposure trước derivatives ≈ +100 units dưới assumption ratio/peg đang dùng.
Short thêm 500 units equivalent → net ≈ −400, không delta-neutral.
```

Đây là sanity check của exposure accounting, không khẳng định strategy cụ thể của Bobby có cấu trúc đó. Risk còn gồm peg/basis của receipt, currency conversion, liquidity và redemption time.

Giữ ít nhất các views:

```text
raw position exposure
asset-and-liability economic exposure
risk-factor exposure
collateral-adjusted balance
cash/liquidity ladder by time
```

Không lấy một view thay tất cả các views còn lại.

## 7.5 Reservation và transaction protocol

Một proposal tài chính có thể dùng:

```text
validate → preview → reserve → execute → commit actual outcome → release unused
```

Reservations được scope theo currency, margin, parent và package; không tạo asset hoặc expense. Preview dùng cùng FeeModel/AccountModel/RiskModel với commit.

Preflight không bảo đảm future fill sau khi market/risk thay đổi. Trước acceptance phải kiểm theo rule hiện tại; khi fill hợp lệ đã xảy ra, không được xóa fill vì post-fill margin xấu. Phải ghi nhận rồi xử lý risk/liquidation.

Transactional rollback chỉ được dùng trước commit trong atomic simulation scope. External/venue fills đã commit cần compensating transactions, không sửa history.

## 7.6 Cross-venue và cross-currency

Mỗi venue/account partition có own balances, margin và credit. Reporting aggregate được phép net exposure, nhưng execution không được spend cash ở venue khác nếu chưa có explicit transfer/credit operation.

Transfers có requested/debited/in-transit/credited/rejected states, fees và delays; thất bại không làm asset biến mất khỏi liability/claim ledger. Stablecoins khác nhau không tự FX=1; tỷ giá và cash-conversion routes là inputs. USD reporting là numeraire, không mặc định một currency có thể vay/giao dịch.

---

<a id="chapter-08"></a>
# 8. Sizing, compounding và capital operations

## 8.1 Bốn policies độc lập

```text
Sizing basis: units / quote notional / equity fraction / risk target
Rebalance schedule: signal change / periodic / threshold / explicit event
Income disposition: retain cash / repay debt / reinvest / distribute
Capital policy: budget/reserve/withdrawal/external flows
```

Engine không tự chọn “phương án tốt hơn”. Strategy hoặc config khai báo policy; result ghi đúng policy đã thực thi.

## 8.2 Target weights trên shared account

Target units minh họa cho linear/base inventory:

\[
q_i^*=\frac{w_i E^*}{P_i m_i}.
\]

Phải khóa E* là equity snapshot nào, price nào và thời điểm observation nào. Không recompute E* tùy iteration order của từng symbol nếu contract yêu cầu cùng snapshot.

Có thể hỗ trợ sequential legacy, reduce-first, pro-rata hoặc all-or-none; mỗi policy có deterministic priority/tie-break. Permute symbols không bắt buộc bất biến nếu explicit sequential priority là contract, nhưng storage-order ngẫu nhiên không được thành priority ngầm.

## 8.3 Reinvestment không là multiplication ngoài engine

Income accrued nhưng chưa paid hoặc paid vào account partition khác chưa chắc spendable. Reinvestment phát một conversion/trade/repay operation thực với fee, liquidity và timing; không nhân quantity ngay tại ngày dataset ghi APR.

Một lending/yield loop phải có termination và risk limits. Không cho recursive borrow→mint→collateral chạy vô hạn trong cùng timestamp khi mọi action có zero latency/model fee. Zero-delay theoretical cases cần explicit capacity và convergence/maximum-steps guards.

## 8.4 External NAV replay

Giữ như analytics feature. Metadata tối thiểu:

```text
result_origin = external_nav_replay
underlying_economics_certified = false
validated_scope = valuation/metrics mapping only
```

Không đổi leverage/fee để cho NAV match rồi gắn execution/margin certificate cho strategy gốc. Đây là sửa cách claim, không cấm user nghiên cứu bằng NAV import.

---

<a id="chapter-09"></a>
# 9. Event clock, information frontier và lifecycle

**Issue anchor:** #68 cần event-driven funding độc lập với candle resolution; xem mục 2.3.

## 9.1 Hai góc nhìn về thời gian

Market/exchange simulator có thể biết historical event path để replay. Strategy chỉ được đọc data đã available theo simulated receive/publication clock. Không export future bar high/low, final funding hoặc settlement price sớm cho callback.

Các mốc nên được biểu diễn:

```text
event_time
published/available_at
received_at
decision_at
submitted_at
venue_arrival_at
executed_at
ack_received_at / fill_received_at
settled_at
```

Không áp một bất đẳng thức cứng `ack_received <= fill_received` cho mọi venue: fill report có thể về trước ack. Cần tách economic event ordering với message-receive ordering.

## 9.2 Single deterministic scheduler, nhiều event classes

```text
MarketUpdate / BarCompleted / Quote / Trade / BookDelta
CommandArrived / OrderAccepted / Reject / Amend / CancelEffective
Fill / FillCorrection
FundingRateObserved / FundingEntitlement / FundingSettlement
BorrowRateChange / BorrowAccrual / InterestPosting / Repayment
YieldEntitlement / IncomeAccrual / IncomePayment / Rebase
Conversion / Transfer / Redemption
LastTrading / Expiry / SettlementPricePublished / Settlement
RiskParameterUpdate / MarginCheck / Liquidation
```

Funding/borrow/yield không biến mất chỉ vì interval đó không có nến giao dịch. Một market calendar không được thay event calendar của account.

## 9.3 Same timestamp không đồng nghĩa cùng phase

Đề xuất ordering key có schema/version:

```text
causal/source-order constraints
→ (economic timestamp, contract phase, causal microstep)
→ deterministic tie-break cho events thực sự độc lập
```

Phase priority phải được chọn theo contract/venue fixture. Không dùng list insertion order hoặc thread completion order làm quyết định có nhận funding, child protection active hay được cancel trước fill. **Hiệu chỉnh V1.3:** đây không phải global lexicographic sort theo venue; cause/availability và source sequence phải được tôn trọng trước tie-break (§30.7).

Cascading callbacks/commands ở cùng timestamp phải có microstep giới hạn và latency policy. Không để hedge/order loop vô hạn. Một simulator zero-latency có thể drain commands cùng timestamp; đó là assumption explicit, không claim real venue latency.

## 9.4 Bar-based causality

OHLCV không xác định thứ tự intrabar hoặc depth/queue. Path assumptions phải có ID; open-time candle label không làm complete high/low/close available từ open. Nautilus cũng ghi rõ bar execution là plausible path, không reconstruct lịch sử trade thật. [N05]

Decision trên HTF đã đóng cần map vào earliest eligible execution phase. Chỉ shift signal một bar không chứng minh price contract đã đổi từ same-close thành next-open. Không đổi cột close thành open để lách endpoint.

## 9.5 Terminal run policy

Cuối dataset phải phân biệt:

```text
Mark-only terminal report
Explicit close/unwind with executable prices
Outstanding debt/receivables/open orders
Censored completion tasks
```

Không tự settle options bằng close cuối dataset, repay bằng cash ảo hoặc close mọi partial package miễn phí. Mandatory expiry đã xảy ra nhưng thiếu official/model settlement source phải block hoặc trả incomplete, không thành silent success.

---

<a id="chapter-10"></a>
# 10. Funding, borrow, yield, conversion và redemption

**Issue anchors:** #68 funding binding, #69 debt/borrow và #71A receipt/rebase; xem mục 2.3–2.6. Không dùng funding channel làm general reward channel.

## 10.1 ArbFunding: rate observation khác entitlement và payment

Một linear example, q signed base exposure, positive rate làm long trả:

\[
CF^{fund}_{i,\tau}=-q^{base}_{i,\tau^*} P^{ref}_{i,\tau} f_{i,\tau}.
\]

\(\tau^*\) là position snapshot phase, không mặc định current final target. Rate unit phải ghi rõ per-event/per-hour/annualized. Funding interval có thể thay đổi theo contract profile; không luôn là 8h hoặc hardcode BTC/ETH schedule. OKX công bố cơ chế điều chỉnh frequency và rate theo settlement interval. [O11]

Mỗi cashflow identity nên gồm run/account/position-instrument/funding event/profile version. Replaying duplicate settlement không được debit lại. Dedupe theo timestamp một mình sai khi nhiều symbols cùng settlement.

Inputs riêng:

```text
EstimatedRateForDecision
FinalSettlementRate
ReferencePriceForSettlement
EntitlementBoundary
PaymentCurrency/Amount
```

Prediction có thể sai; simulation settlement dùng final rate đúng event. Không thay final rate ngược vào historical signal.

## 10.2 Attribution funding

Lưu requested exposure, actual eligible position, settled amount và missed carry do completion shortfall. Matched funding event có thể rơi giữa hai legs; package delta-neutral cuối ngày không chứng minh nó hedge tại sự kiện.

Account cash và position attribution phải reconcile; không ghi cash debit rồi lại trừ toàn payment vào NAV lần hai khi kết xuất PnL.

Nautilus tách funding update với settlement event; đây là pattern nên tham khảo, không là tuyên bố OKX parity sẵn có. [N01]

## 10.3 Borrow model

Tách borrower principal, accrued interest, interest capitalization, fees, rate changes và credit availability. Accrual law là profile:

- Nominal APR simple accrual với day count đã chỉ định.
- Per-hour rate theo discrete liability snapshot.
- Effective APY chuyển thành rate theo kỳ.
- Nonlinear/tiered rate và grace/interest-free quota nếu được support.

Ví dụ nominal APR:

\[
I=D\,r_{APR}\frac{\Delta t}{B}.
\]

Ví dụ effective annual yield, Y là độ dài năm theo convention:

\[
r_{\Delta t}=(1+APY)^{\Delta t/Y}-1.
\]

Không dùng hai công thức như synonyms. Rate observation có known time; realised accrued amount có posting time. Missing rate không mặc định zero; last-known carry có max-staleness và disclosure.

Compounding là chính sách đưa interest vào principal tại event; accrued interest không tự compound chỉ vì report refresh. Loan capacity/recall/repayment failure cần tests riêng.

## 10.4 Yield và receipt/share models

Đề xuất ba model primitives:

| Model | State thay đổi | Không được double count |
|---|---|---|
| Distribution yield | Accrued claim rồi cash/token payment | Marked receivable và payment đồng thời |
| Rebase units | Quantity tăng/giảm theo rule | Quantity rebase và thêm same yield vào share price |
| Exchange-rate/share-value yield | Units giữ nguyên, underlying claim/unit đổi | Conversion ratio tăng và thêm duplicate reward |

Eligibility có thể theo snapshot, time-weighted holdings hoặc min-balance; choose theo profile, không cố định hourly/daily. Withdrawal, reserved units, locked redemption và transfers có thể đổi entitlement.

Reward recipient account có thể khác trading account. Tính available margin từ reward chỉ sau đúng credit/transfer steps. Slashing/loss/depeg scenarios không được xóa bởi một APR dương cố định.

## 10.5 Conversion và redemption state machine

```text
Requested → Validated → Reserved/Locked → Submitted
→ Accepted → PartiallyFulfilled / Fulfilled
→ AwaitingSettlement → Settled
hoặc Rejected / Canceled / Failed / PendingClaim
```

Terms gồm input/output assets, ratio function, fee rule, quantity rounding, capacity, minimums, settlement delay, partial redemption, cancellation, reward eligibility trong khi pending, collateral eligibility của claim và source of valuation.

Một conversion rate 1:1 không bảo đảm zero fee hay zero opportunity cost. Redemption pending không đồng nghĩa asset đã spendable. Claim không được cộng cùng underlying bị khóa như hai assets không liên quan.

BETH chỉ minh họa một profile trong family này. Một share-price receipt khác phải hoạt động mà không đổi generic code. [P01; O08]

## 10.6 Roll và lifecycle phải tách nhau

Expiry/settlement là mandatory product events. Roll là trade policy: hợp đồng mới nào, ngày nào, quantity nào và execution channel nào. Engine không tự chọn future có liquidity/return tốt nhất bằng hindsight.

Continuous futures series là research convenience, không mặc định một tradable contract. Backtest roll cần actual contract IDs, multiplier, margin, expiry, costs và transition fills.

---

<a id="chapter-11"></a>
# 11. Margin, collateral và liquidation

**Issue anchor:** #71B yêu cầu tách coherent intrabar path khỏi independent-extrema stress bound. Không sửa bằng close-only hoặc tắt liquidation; xem mục 2.7.

## 11.1 Ba levels nên được phân biệt bằng tên

```text
GrossCrossMarginProfile
PortfolioScenarioApproximationProfile
VenuePortfolioMarginProfile_<effective_version>
```

Approximation được phép và hữu ích. Nhưng không dùng tên OKX-exact khi mới có generic price/vol shocks.

OKX documentation hiện có MR1 với 21 price/vol scenarios cùng các risk components/minimum charges; parameters có thay đổi. Vì vậy assumption “SPAN 16 + fixed offset” của proposal không dùng làm default. [O03–O04]

## 11.2 Scenario sign và phạm vi tính

Với cùng risk snapshot, định nghĩa:

\[
Loss_s=V_{current}-V_s.
\]

Approximation baseline có thể dùng:

\[
IMR=\max(0,\max_s Loss_s)+AddOns,
\]

nhưng IMR/MMR relation, eligible offsets, borrowing margin, open-order exposure và minimum charges phải theo profile. Không gọi công thức minh họa đó là một venue implementation hoàn chỉnh.

Reprice toàn risk unit/portfolio trong mỗi scenario khi offset được cho phép; không cộng worst loss riêng từng leg nếu contract đòi joint scenario. Ngược lại, không net tài khoản/venue không có quyền netting.

## 11.3 Collateral tiers

Nếu policy là marginal tiers, contribution có dạng:

\[
C_c=P_c\sum_b h_{c,b}\,q_{c,b}^{tier}.
\]

Nếu venue dùng whole-balance tier hoặc nonlinear function, model phải khác. Không giả mọi table dùng marginal tiers. Positive asset discounts và treatment của debt phải tách; không áp haircut lên debt để làm giảm nghĩa vụ theo ý muốn.

Risk-factor identity của receipt token, index và settlement currency là metadata. Không coi receipt asset có delta bằng haircut; không giả underlying peg luôn giữ.

## 11.4 Admission và maintenance

Các checkpoints tối thiểu:

```text
Trước accept hoặc amend tăng commitment
Sau actual fill/fee
Sau mark/index/FX update
Sau funding/interest/yield/loss posting
Sau collateral/risk-parameter update
Sau expiry/settlement hoặc transfer
```

Preflight và committed ledger phải dùng cùng fees/risk model. Request có post-fill deficit cần reject/resize đúng policy trước execution; nếu adverse mark/fill đã hợp lệ xảy ra, ghi fill và chạy maintenance logic thay vì rollback.

## 11.5 Liquidation là execution, không chỉ set position=0

Policy research phải khai báo cancel priorities, liquidation candidate selection, partial/full reduction, executable prices, fees, remaining breach và bankruptcy handling.

```text
Breach → cancel/restrict → choose risk action → submit/execute
→ post actual fills/costs → revalue → continue/restore/bankruptcy
```

Đóng một hedge có thể tăng portfolio risk. Vì vậy `reduce_only` ở cấp instrument không là bằng chứng IMR/MMR toàn account luôn giảm. Venue liquidation có thể có nhiều bước; approximation đơn giản phải được đặt tên rõ và không claim venue-exact.

Insurance fund, ADL, socialized losses hoặc forced conversion nếu chưa support phải fail/flag theo contract; không âm thầm bảo đảm không có negative equity.

## 11.6 Bằng chứng để gọi là venue profile

Cần snapshot tham số, thời điểm hiệu lực, account mode, jurisdiction, instrument definitions và các portfolio fixtures từ tài liệu/position builder/account records được phép. So breakdown, không chỉ total margin.

Current fixture giúp kiểm current profile; không chứng nhận lịch sử nhiều năm. Những cấu trúc receipt/debt/option phức tạp phải có known-support matrix; collateral eligible không đủ để xác nhận offset treatment.

---

<a id="chapter-12"></a>
# 12. Order algebra, order state và remainder

## 12.1 Tách các dimensions của lệnh

| Dimension | Các giá trị/khả năng cần nghiên cứu |
|---|---|
| Base execution | Market, limit, market-to-limit nếu venue/profile cho phép |
| Price reference | Fixed, same-side level k, opposite-side level k, explicit offset |
| TIF | GTC, IOC, FOK, GTD/session expiry |
| Constraints | Post-only, reduce-only, price bands, position side, STP |
| Trigger | Stop/TP/trailing; nguồn last/mark/index và observation phase |
| Contingency | Parent–child, OCO, bracket, split exits |
| Execution algorithm | Chase, iceberg, TWAP, remainder escalation |
| Package coordination | Independent, sequential, hedge-after-primary, native spread |

Không tạo enum Cartesian khổng lồ. Nhưng cũng không cho phép mọi combination một cách mù quáng: capability validation phải reject tổ hợp bất hợp lệ, kể cả những combinations individually supported.

## 12.2 Order, command và parent task là ba identities

```text
ExecutionTaskId    # mục tiêu quantity/đầu tư
OrderId            # một order lifecycle
OrderRevisionId    # total qty/price/flags ở revision
CommandId          # submit/amend/cancel request
FillId             # một execution observation
PackageId / LegId  # quan hệ multi-leg
```

Order acknowledgement của gateway không mặc định là order đã resting tại exchange. Command accepted để xử lý có thể kết thúc bằng reject. Event schema phải giữ lý do domain thay vì chỉ success/fail network.

Không reuse OrderId theo cách làm late fill gán nhầm child mới. Callback replay/cancel retries phải idempotent theo command and execution IDs.

## 12.3 State machine tối thiểu

```text
Created → Submitted → Accepted/Working → PartiallyFilled → Filled
                    ↘ Rejected
Working/PartiallyFilled → PendingAmend → Working/PartiallyFilled
Working/PartiallyFilled → PendingCancel → Canceled
Working/PartiallyFilled → Expired
```

Đây là conceptual states; venue messages có thể bỏ/ghép một vài transitions. Canonical state không được invent execution chưa xảy ra. Pending cancel/amend vẫn có thể nhận fills theo actual time ordering.

Terminal order vẫn giữ cumulative fills và terminal unfilled quantity. `Canceled` với filled quantity >0 không phải “không giao dịch”. Late report của execution trước cancel effective vẫn phải được ghi đúng; không được reject chỉ vì receive timestamp đến sau terminal ack.

## 12.4 Quantity accounting

Cho một revision tổng lượng được chấp nhận Q, tại working state:

\[
Leaves=\max(Q-Q_{filled},0),
\]

với bất kỳ fill-correction/overfill state đều phải explicit. Nếu qty bị amend xuống dưới filled quantity, xử lý theo venue rule; không làm cumulative fills giảm.

Ở parent task, cumulative fills tính theo children và approved target revision. Quantity canceled chưa khớp có thể quay lại unallocated parent budget; late fill sau restoration phải reconcile để không spawn over-target.

**Không cộng accepted quantities của mọi child trong lịch sử** rồi coi đó là completed demand: cancel/replacement có thể lặp cùng nhu cầu.

OKX field semantics về cumulative và incremental sizes phải được binding/test riêng. `newSz` total-size convention cần confirm từ exact API section/profile trong implementation; không suy từ tên argument là leaves quantity. [O01]

## 12.5 Partial fills và remaining inventory

Mỗi fill gồm price, qty/unit, liquidity role, commission currency/amount, execution time, receive time, source liquidity và trade ID. Average price là derived aggregate, không thay fill ledger.

Remainder có ít nhất:

```text
working (đang nằm ở venue)
in-flight pending acceptance/cancel
not-yet-released parent quantity
terminal unfilled/abandoned
dust non-tradable theo current constraints
```

Tất cả phải đi vào completion report. Không round dust về zero để phát `COMPLETED`; dust còn ảnh hưởng inventory, liability/repayment và residual risk.

## 12.6 Price/size amendments và priority

Nghiên cứu riêng:

- Price change có mất queue priority không?
- Size reduction có giữ priority không?
- Size increase/replacement tạo order identity mới hay revision?
- Cancel-replace non-atomic có khoảng naked exposure nào?
- Amendment failure giữ order cũ hay cancel theo option?

Không universalize rules của một venue. Candidate caller phải thấy actual result, không tự cập nhật local position/order state như thể command luôn thành công.

## 12.7 STP, risk limits và special liquidity access

Self-trade prevention giữa hai orders cùng owner/account group có thể cancel maker/taker/both hoặc decrement theo venue. Không tạo fake fills/fees/PnL khi hai alpha tự cross trong simulation nếu production STP sẽ ngăn.

Liquidity tiers chỉ eligible cho một số participants không được cấp cho mọi simulated taker. Nếu data có consolidated special-liquidity book thì cần eligibility mask; chưa có thì loại/flag, không fill với depth không thể truy cập. OKX API/changelog có các thay đổi về RPI và price-protection fields; profile phải versioned. [O01, O12]

---

<a id="chapter-13"></a>
# 13. BBO, TIF, triggers và execution algorithms

## 13.1 Price-reference policies thay vì hardcode bốn nhãn

Mapping theo cách dùng trong thảo luận:

| Policy | Buy | Sell |
|---|---|---|
| Same-side/Queue level 1 | Bid 1 | Ask 1 |
| Same-side/Queue level 5 | Bid 5 | Ask 5 |
| Opposite-side/Counterparty level 1 | Ask 1 | Bid 1 |
| Opposite-side/Counterparty level 5 | Ask 5 | Bid 5 |

`k` tổng quát, không chỉ 1 và 5. “Queue 5” là price level thứ năm, không phải order thứ năm trong queue. “BBO level 5” trong UI terminology không biến level 5 thành best bid/offer.

Đây là engine policy đề xuất. Native API mapping, account availability và enum names phải xác minh theo venue; chưa được phép invent `ordType=queue5`. Khi chỉ có L1, observed level-5 reference không hợp lệ; chọn synthetic-depth policy explicit hoặc reject.

## 13.2 Resolve-time và stale quote

Phân biệt:

```text
ClientReferenceAtDecision → fixed price gửi sau latency
VenueReferenceAtArrival  → venue/native algorithm resolve giá
RefreshBeforeSubmit     → client re-evaluates với dữ liệu mới available
```

Mỗi cách có quote timestamp và data availability khác nhau. BBO limit một lần không tự chasing. Khi price đi xa trong latency, lệnh có thể đổi từ passive thành marketable hoặc ngược lại; maker/taker phải theo fill thực, không theo ý định ban đầu.

## 13.3 TIF semantics

| Contract | Matching/remaining behavior |
|---|---|
| GTC | Phần chưa khớp tiếp tục working nếu order/profile cho phép |
| IOC | Khớp eligible quantity ngay; cancel remainder |
| FOK | Chỉ commit nếu toàn requested eligible quantity có thể khớp ngay theo price/liquidity/risk constraints |
| Post-only | Constraint tại admission; không crossing taker im lặng |
| GTD | Expire ở explicit timestamp/phase; race với fills phải deterministic |

Một market order có thể partial/terminal vì price band/liquidity/venue rule; không mặc định full fill vô hạn. `optimal_limit_ioc`, market-to-limit hoặc venue-specific protections phải là contracts riêng. OKX tài liệu xác nhận ordTypes/TIF chính; behavior đặc thù cần actual profile. [O01–O02]

FOK preflight không được tiêu liquidity giả khi cuối cùng reject. Hai FOK orders riêng không tạo atomic multi-leg execution.

## 13.4 Maker/taker là thuộc tính từng fill

Một opposite-side limit có thể taker-fill một phần rồi GTC remainder trở thành resting maker. Post-only order có thể bị hủy và không có fill. Price reference không tự quyết định fee role.

FeeModel nhận fill context, không chỉ OrderType. Rebates có thể âm theo fee profile; đừng dùng validation `all fees >= 0` nếu muốn support maker rebates. Discount/fee token phải có actual availability và currency debit.

## 13.5 Stop, TP và trailing

Trigger price source phải có feed tương ứng. Stop price khác order price; gap có thể trigger mà không fill tại stop. Stop-limit có thể trigger rồi không fill.

Trailing state gồm activation condition, reference extreme, distance convention (absolute/percentage/ticks), update phase và child order type. Không dùng high cả bar để nâng stop rồi cho low đã xảy ra trước đó fill tại stop mới. Bar-based route phải disclose sequence/ambiguity; low-fidelity và L2 không được claim same realism.

## 13.6 OCO và bracket

Contingency graph cần quantity links, activation rules, resize-on-partial behavior và cancellation cause. Test entry partial, rejection, cancel remainder, multiple TP fills, stop fill concurrent với sibling cancel, reduce-only ceiling và parent expiry.

Generic synthetic bracket và OKX attached bracket là profiles khác nhau. Thông báo OKX 01/07/2026 quy định attached TP/SL/trailing được tạo sau full fill hoặc partial fill rồi cancel remainder; Split TP trong thông báo có rule khác. Đó là một effective-dated fixture, không rule mặc định cho mọi thời kỳ/venue. [O06]

Một native OCO trigger có thể hủy sibling trước fill; synthetic software OCO có latency/cancel races. Không normalize hai trường hợp thành một best-case algorithm.

## 13.7 Chasing

Một parent chase policy phải khai báo:

```text
reference side/level/offset
repricing cadence / minimum tick change
max distance from initial/reference price
post-only requirement
max lifetime / deadline
max amendments / failure fallback
remainder escalation policy (nếu có)
```

OKX chase docs mô tả updates mỗi giây, post-only và max-chase distance; bản này chỉ dùng làm reference profile. “Chase rồi market phần dư” là một policy khác, không tự gán cho native chase. [O05]

Repricing có thể làm mất queue position. Không tính mọi chạm giá qua nhiều revisions như đã có priority từ lần đầu. Strategy/algorithm phải nhận cancel/reject/fill actual events, không giả order revision được accept ngay.

## 13.8 Iceberg, slicing và TWAP

Parent quantity phân bổ vào child orders với max visible count, size bounds/randomization, price bounds, refill/cancel policy và deadline. Working children giữ reservations để không oversubscribe capital/quantity.

Native hidden-reserve order và client-side slicing không cùng queue behavior. OKX iceberg FAQ mô tả sliced visible orders; profile phải làm rõ loại nào đang được mô phỏng. [O14]

TWAP parent không chỉ phát một lịch chắc chắn full fills. Failed/partial children tạo remainder; cuối horizon phải có policy: abandon, continue, escalate hoặc return incomplete. Không auto market remainder nếu caller không khai báo.

Nautilus execution algorithms dùng primary/spawned lineage và xử lý restored remainder/late fills; đây là pattern tham khảo quan trọng, không lý do copy nguyên API vào QuantBT. [N02]

## 13.9 Không chạy execution algorithms ngoài accounting authority

Algo chỉ phát commands và quản lý task budget. Nó không trực tiếp sửa positions/cash, không tự cộng fee và không tạo fill history độc lập. Parent/task events có thể chạy Rust-native với policy descriptors để giảm Python calls, nhưng strategy decision logic vẫn được phép Python.

---

<a id="chapter-14"></a>
# 14. Liquidity, slippage, queue, impact và fidelity

## 14.1 Fidelity là explicit axis, không một checkbox “realistic”

| Profile nghiên cứu | Input | Claim được phép |
|---|---|---|
| BarTouch/explicit simple costs | OHLCV + assumptions | Deterministic bar-contract simulation |
| Participation/impact | OHLCV + volume units + calibrated parameters | Model-based size/cost/partial assumptions |
| Latent L1/depth scenarios | OHLCV + bounded generative model/calibration | Synthetic uncertainty study, không observed book |
| Observed L1 + trades | Quotes/trades + clocks | BBO behavior có assumptions về depth/queue |
| Observed L2/L3 replay | Book updates/snapshots/trades | Depth-aware matching trong scope queue/latency model |
| Venue fixture validation | Demo/recorded execution statements | Lifecycle/account behavior trong fixtures |

Không phải thứ bậc “L2 luôn đúng”: malformed/revised data hoặc wrong clock vẫn làm sai. Detail không sửa wrong accounting.

## 14.2 OHLCV không xác định uniquely order book

Từ O,H,L,C,V không suy ra chính xác:

```text
bid/ask tại arrival
level-5 price/quantity
queue-ahead
aggressor sequence
latency outcome
hidden liquidity
```

Có thể xây model phân phối synthetic paths/depth rồi stress scenarios. Nhưng phải ghi estimated/calibrated, seed, uncertainty và out-of-sample calibration. Không hứa “đúng giá thực” chỉ vì dùng một công thức toán.

Simulator có thể tạo latent path phù hợp observed OHLC để replay; strategy chỉ được thấy observations tại đúng availability. Dùng volume cuối bar để quyết sizing ở đầu bar là leakage; dùng nó nội bộ như ex-post bar-fill capacity là một model assumption phải công khai và không lộ vào strategy sớm.

## 14.3 Shared liquidity ledger

Tất cả orders cạnh tranh trong một simulated venue/session phải chia sẻ consumption budget theo matching policy. Một observed trade size hoặc một depth level không được tiêu nhiều lần cho nhiều child orders.

Market tape có thể immutable; local consumed-liquidity state là mutable và riêng từng scenario. Các độc lập candidate runs không chia sẻ depletion với nhau. So cached quote snapshots cần tránh replenish consumed quantity chỉ vì cùng snapshot được lặp lại không có evidence bổ sung.

Nautilus phân biệt immutable history với liquidity-consumption tracking. Đó là pattern cần học, nhưng semantics replenishment/hidden liquidity của QuantBT vẫn phải tự khóa. [N03–N04]

## 14.4 Passive queue

Queue model cần priority, queue-ahead estimate, cancellations allocation, actual aggressor evidence, own-order ranking và partial updates. Một touch không đủ chứng minh passive fill; một trade ở mức giá cần eligible direction và remaining budget.

L2 thiếu individual-order queue có uncertainty khác L3. Không gắn probability constants không calibration rồi gọi venue-exact. Queue behavior sau amend khác theo policy.

## 14.5 Slippage decomposition

Report có thể tách:

```text
Spread crossing
Displayed depth walk
Delay price move
Additional impact beyond replay assumptions
Fees/rebates
Opportunity cost do non-completion
```

Spread/depth đã nằm trong fill price thì không trừ flat bps tương ứng lần nữa. Fees là cashflow, không phải giá fill. Additional market impact phải có model rõ về lịch sử thị trường vẫn exogenous hay phản ứng với simulated order.

Một functional form thử nghiệm, không là chân lý:

\[
Impact_b(q)=\eta_b\,\sigma_b\left(\frac{|q|}{V_b}\right)^\alpha.
\]

Units, horizon, price reference, calibration, volume definition và participation limits phải được version hóa. Không dùng \(V_b=0\) hoặc missing rồi chia bằng epsilon để tạo fill hợp lệ. Không claim square-root hay power-law model luôn đúng cho mọi token/size.

## 14.6 Limit constraints và depletion

Limit buy phải giữ \(P_{fill}\le P_{limit}\), sell ngược lại, trước fees. Nếu slippage/impact would cross limit, không fill phần đó hoặc apply explicit alternate policy; không đẩy giá vượt limit rồi giữ label limit fill.

Walk-book market consumes available eligible depth theo arrival. Price bands, market-size caps, lot rounding và hidden-liquidity assumptions đều có thể làm partial completion. Không dùng “market = guaranteed fill” làm default.

## 14.7 Multi-leg correlation

Latencies, liquidity drought và price paths của các legs thường có joint stress. Scenario engine phải cho phép correlated assumptions; không default independent fills rồi quảng bá completion xác suất cao.

Cùng historical seed/scenario contracts dùng cho paired policy comparisons khi phù hợp. RNG keys phải ổn định theo task/event/scenario, không theo worker scheduling; “common seed” một mình chưa chứng minh paired randomness nếu code path khác.

## 14.8 Calibration và honest uncertainty

Dùng recorded trades/demo/paper evidence đúng scope. Demo giúp xác nhận state transitions và payload semantics, không đủ để fit live queue/market impact. Calibration window/venue/instrument cohort phải tách evaluation; không dùng future book behavior để tune historical model.

Thay calibration parameters có thể đổi fills rồi đổi reactive strategy decisions. Không reuse command tape của một cost model khác rồi gọi là same strategy result.

---

<a id="chapter-15"></a>
# 15. Multi-leg coordinator và arbitrage families

**Issue anchor:** #70 yêu cầu executable triangular flow, không chỉ thêm ba PLACE commands. Native atomicity phải có venue contract riêng; xem mục 2.5.

## 15.1 Package là một mục tiêu kinh tế, không chỉ `orders[]`

Một package proposal gồm:

```text
scope accounts/venues
leg graph và quantity dependencies
exposure/hedge target cùng units
execution channels
admission/reservation policy
partial/timeout/residual limits
compensation/unwind rules
deadline và completion definition
carry/lifecycle requirements
audit lineage
```

Leg không nhất thiết chỉ là trade: có thể là borrow, convert, transfer, redeem hoặc settlement obligation. Nhưng financial-operation legs không được masquerade thành market orders để né lifecycle.

## 15.2 Policies phải có semantics khác nhau

| Policy | Contract nghiên cứu |
|---|---|
| Atomic bar simulation | One simulated transaction; giả định research, không claim exchange-native atomicity |
| Venue-native spread | Atomicity theo matched legs trong một venue product; parent vẫn có thể remaining |
| Sequential | Leg sau dựa outcome/event của leg trước |
| Concurrent/best-effort | Orders độc lập arrival/fills; residual có thật |
| Hedge-after-primary | Hedge target từ actual primary exposure và working hedge commitments |
| Rebalance-only | Điều chỉnh residual từ actual positions, không recreate ideal package mỗi bar |

Hai FOK hoặc một API batch không tạo package atomic. Native spread book có liquidity/price/fee profile riêng; không lấy liquidity của independent legs giả làm spread book quan sát. [O07]

## 15.3 Actual-fill-dependent hedge

Với primary đã fill 63 base units và ratio 0,8, raw hedge target là 50,4 base-equivalent units trước quantization. Nó không dựa trên requested 100.

Nhưng needed hedge không chỉ bằng target trừ filled hedge. Cần tính cả signed working/in-flight hedge orders và release chỉ sau cancel effective. Nếu không, hai fill callbacks có thể gửi trùng hedge.

Với inverse/options/currency liabilities, chuyển về risk-factor exposure trước sizing; notional-neutral, base-qty-neutral, beta-neutral, delta-neutral và vega-neutral không là synonyms.

## 15.4 Residual risk vector

\[
R_t=(\Delta_{factor_1},\ldots,\Delta_{factor_m},\;currency\ balances,\;unfunded\ liabilities,\;liquidity\ obligations).
\]

Mandate chọn những components cần giới hạn. Không gộp base quantities của assets khác nhau thành một scalar residual.

Audit ghi time above tolerance, peak residual, integrated exposure-time, reason, action và realized cost. Một package có tất cả child orders terminal vẫn có thể `COMPLETED_WITH_RESIDUAL` hoặc `FAILED_UNHEDGED`.

## 15.5 Recovery và atomicity

Preflight/preview có thể rollback trước commit. Sau actual fills, các hành động bù trừ tạo fills/fees mới. Không xóa losing leg để package “all-or-none” như ý muốn.

Atomic simulation transaction phải bao phủ account, fees, reservations, order state **và liquidity consumption**. Nếu leg cuối fail mà liquidity của leg đầu vẫn bị tiêu trong một transaction đã rollback thì candidate sau nhận thị trường sai.

## 15.6 Domain coverage matrix

| Family | Khoảng trống phải rà trên HEAD | Nâng cấp hướng đến | Không được claim |
|---|---|---|---|
| Funding arb | Rate/update/settlement mapping, actual position, borrow, asynchronous venues | Explicit carry event stream, partial hedge, funding entitlement và cashflow attribution | Funding chỉ dựa requested exposure hoặc APR bình quân không disclosure |
| Basis/perp-expiry | Units, basis formula, expiry, roll và settlement mark | Dated-product lifecycle và hedge/roll execution | Basis chắc chắn hội tụ trước forced exit |
| Calendar spread | Far/near calendars, leg ratios, net risk, expiry residual | Joint risk profile, roll package và per-leg settlement | Gross margin hoặc fixed offset đúng cho mọi venue |
| Spot-perp carry | Spot inventory, debt, fees, collateral, funding | Spot-cash + derivative account composition; correct borrow/repay | Spot = perp leverage1 |
| Stat-arb pair | Frozen/dynamic hedge policy, rebalancing, currencies | Actual-fill hedge, per-leg carry và residual factors | Beta-neutral = no risk/no losses |
| Index basket | Many-leg capacity/rounding, missing constituent, partial completion | Shared admission, pro-rata policy, tracking-error attribution | Cộng độc lập mọi leg rồi cho dùng cash/liquidity nhiều lần |
| Triangular | Fee currency, directed conversion, dependent quantities | Actual net output of prior leg, dust ledger, unwind | Ba targets độc lập bằng requested notional là vòng conversion hợp lệ |
| Cross-exchange | Prefunding, independent credit, transfer/latency | Venue partitions, joint stress, compensation | Cross-venue atomic fill hoặc instant cash transfer |
| Receipt/yield-debt hedge | Claims, debt exposure, lock/reward, peg/capacity | Generic conversion/yield/debt composition | BETH-specific arithmetic hoặc guaranteed peg |
| Options-vol/perp | Premium/Greek conventions, lifecycle, margin | Shared option/derivative risk và actual hedge orders | Theta là cash income riêng hoặc pricing model là fill authority |

Cached QuantBT source có các family/schema names tương ứng, nhưng enum không tự là executable support. Từng row phải pin public-path capability ở HEAD. [Q02–Q03]

## 15.7 Funding-arb end-to-end anchor scenario

```text
Initial balances/collateral
→ borrow/spot purchase nếu cần
→ primary/hedge order execution
→ partial package và actual residual
→ funding event(s) độc lập từng instrument
→ borrow accrual/rate shock
→ collateral/mark change và margin check
→ rebalance/roll policy
→ exit execution
→ repayment/settlement
→ account reconciliation
```

Cần chạy được cả positive và negative funding, chỉ một leg có funding, hai legs khác currency/schedule, rate update không payment, và partial fill đúng boundary. Net funding bằng zero không có nghĩa strategy PnL bằng zero vì price/cost/borrow còn tồn tại.

## 15.8 Triangular và vòng chuyển đổi

Từng leg nhận một currency budget thực, thực hiện trade/conversion và trả net output sau fees/rounding. Next leg không dùng phần output chưa settled hoặc chưa filled.

Round-trip ở identical arbitrage-free rates, không fee, ratio hợp lệ phải conservation trong tolerance; thêm fees/rounding chỉ giảm hoặc phân bổ residual dust đúng policy. Không ép vòng luôn kết thúc bằng currency ban đầu nếu leg fail — ledger giữ assets còn lại.

## 15.9 Shared account nhiều alpha

Một alpha giữ receipt asset, alpha khác hedge perp có thể share financial account nhưng attribution riêng. Coordinator không tự đóng hedge của strategy khác vì symbol giống nhau. Netting account và virtual book attribution là views khác; tổng books phải reconcile account, không tạo virtual cash thêm.

---

<a id="chapter-16"></a>
# 16. Options, expiry, Greeks và hedging integration

## 16.1 Options phải là part of account, không một equity curve gắn bên ngoài

Option positions có premium cashflows, marks, exercise/settlement, fees, liabilities và risk factors. Perp hedge và spot inventory cùng được account/risk model nhìn thấy. Không cộng equity của option sub-backtest với equity của perp sub-backtest khi cả hai đã sử dụng cùng capital.

Instrument metadata tối thiểu: call/put, strike units, last trading, expiry, settlement event, underlying/reference index, multiplier, quote/premium/settlement currencies, exercise style, payoff và delivery convention.

Market mark, theoretical value, scenario risk value, execution price và settlement value là các roles khác nhau. Thiếu BBO không được dùng model theoretical value làm executable fill mà không bật model-based execution contract.

## 16.2 Greeks phải cùng conventions

\[
\Delta_{net}=\sum_i q_i m_i\Delta_i+\Delta_{assets}-\Delta_{debt},
\]

chỉ hợp lệ sau khi chuyển tất cả terms về cùng underlying factor và unit. Delta theo cash, coin, quote currency hoặc percentage move không tự cộng trực tiếp. Vega per vol-point khác per unit volatility. Theta per day khác per year.

Greeks là sensitivities, không phải money balances. Một long call có gamma dương không tạo hedge quantity miễn phí; option premium/theta và actual exposure path vẫn tồn tại.

## 16.3 Lifecycle support phải có matrix

| Contract | Hướng nghiên cứu |
|---|---|
| European cash-settled linear option | Candidate nền tảng với explicit settlement events |
| Inverse/coin-settled option | Payout/valuation/fee conventions riêng, fixtures đầy đủ |
| American/early exercise | Chỉ support khi exercise/assignment policy hoặc observed events đủ |
| Physical delivery | Cash/inventory/debt/availability transitions; không đổi thành cash payoff ngầm |
| Quanto | Explicit payoff/FX/correlation valuation contract; không dùng linear fallback |
| Exchange-defined option spread | Order-level combo và per-leg financial positions không double-count |

Bảng này là research scope; chưa cấp maturity cho từng row. Unsupported combinations phải reject sớm, không tới expiry mới `NotImplementedError` sau một backtest dài.

## 16.4 Pricing và vol surface

Có thể nhận venue marks/Greeks hoặc external surface. Native pricing dùng để valuation/risk/scenario theo model declared, không lấy toàn future surface để calibrate historical option marks.

Surface interpolation phải có timestamp, tenor/strike domain, extrapolation policy, no-arbitrage diagnostics và stale/missing handling. Một advanced surface model không được dùng để che fill assumptions yếu.

## 16.5 Dynamic delta hedge

Policy tính target, QuantBT mô phỏng orders:

```text
Observed option/underlying state
→ hedge policy emits intent
→ venue arrival/partial fills/cancel
→ actual hedge position
→ account/risk updates
```

Không set actual hedge position bằng target tức thời. Expiry có thể để lại perp hedge residual; lifecycle engine settle option, policy mới quyết định unwind hedge nếu đã khai báo.

## 16.6 Attribution không double count

Theta/vega/gamma decomposition là explanatory attribution, có residual và approximation order. Nếu option MTM/settlement đã ghi PnL thì không cộng thêm theta như income. Basis convergence cũng thường là decomposition của leg PnL, không cashflow thứ hai.

Façade có thể hiển thị cả financial reconciliation và model attribution, nhưng đặt tên/thang đo khác nhau. Nautilus options/instrument-spread docs là reference về separate instrument metadata, chain data và leg accounting, không chứng nhận PM của QuantBT. [N07–N09]

---

<a id="chapter-17"></a>
# 17. Reporting, completion, attribution và audit

**Issue anchor:** #72 mở rộng read-only research diagnostics tại Chương 24, không sửa financial accounting hoặc thay raw alpha/portfolio score.

## 17.1 Bốn cấp completion

| Cấp | Ví dụ |
|---|---|
| Order terminal state | IOC partial rồi canceled |
| Execution-task completion | Target buy quantity còn thiếu dù child orders đều terminal |
| Package hedge completion | Đủ quantity nhưng risk ratio/units sai vẫn không hedge-complete |
| Strategy/lifecycle completion | Positions flat nhưng debt hoặc redemption claim còn tồn tại |

Mỗi result cần denominator và horizon. Completion của order sau amendment không được làm mất original target reference; parent task giữ approved-target history để tránh “shrink target rồi báo full”.

## 17.2 Quantity và risk metrics

\[
C_Q=Q_{filled}/Q_{target},\qquad Q_{remaining}=Q_{target}-Q_{filled},
\]

áp dụng cùng units và cùng approved target revision. Reporting original intent và revised intent riêng.

Package có per-leg completion vector, residual-risk vector và tolerance. Không cộng 2 BTC + 30 ETH rồi chia tổng requested units. Có thể báo min leg-normalized completion nếu leg ratios phù hợp, nhưng không thay risk check.

Các metrics nên có:

```text
full-fill rate, partial-fill rate, zero-fill rate
completion-by-deadline, time-to-first-fill, time-to-completion
terminal/censored/abandoned tasks
VWAP + maker/taker share + fee currencies
reprices/cancels/rejects/queue resets
peak residual, residual exposure-time, unhedged duration
hedge/unwind cost, dust, missed carry
liquidation/bankruptcy, margin-health path
```

Time-to-completion không chỉ tính trên orders đã full fill rồi bỏ tất cả failures. Censoring và outstanding tasks phải được giữ riêng.

## 17.3 Implementation shortfall và opportunity cost

Một reference cho simple single-asset fixed-quantity task, side s=+1 buy/-1 sell, decision benchmark P0 và deadline mark PT:

\[
IS=s\left[\sum_j q_j(P_j-P_0)+Q_{unfilled}(P_T-P_0)\right]+Fees_R.
\]

Đây là cost/benchmark attribution, không một cashflow mới để trừ vào NAV sau khi fills đã được hạch toán. Multi-currency, amended target và hedged package cần contract riêng. Không so policies chỉ bằng filled VWAP khi một policy chỉ fill phần dễ nhất.

## 17.4 Hai bảng attribution không trộn

**Financial table:** balance changes, realized/unrealized PnL, funding, interest, yield, fees, settlement, FX translation, external flows và reconciliation residual.

**Economic-risk table:** delta/gamma/theta/vega, basis, legging, latency, spread/impact/opportunity decomposition; các approximation có residual và source.

Tổng financial PnL phải khớp account change sau external capital flows. Economic explanations không được cộng chồng lên financial table như nguồn lợi nhuận mới.

## 17.5 Funding/yield/debt metrics

Báo income gross/net theo source và currency; accrued vs settled; debt principal/interest; borrow utilization/quota breaches; receipt/underlying peg; yield lock/redemption wait; collateral haircut stress.

Annualized yield theo notional, theo equity, theo collateral và theo deployed-capital là khác nhau. Denominator phải rõ và không lấy future average exposure để giả một live sizing policy. Không gọi một margin-health ratio lớn là “an toàn tuyệt đối”.

## 17.6 Audit schema đề xuất

```text
RunManifest
SourceAndProfileManifest
CapabilityResolution
InstrumentVersionTable
AccountOpeningBalances
CommandLedger
OrderRevisionLedger
ExecutionTaskLedger
FillLedger
CashflowAccrualSettlementLedger
DebtAndClaimLedger
ReservationLedger
PackageLegResidualLedger
MarginRiskSnapshotLedger
ParameterActivationTape
MetricsAndAttribution
LimitationsAndTruncation
```

Mọi financial event link được tới source intent hoặc mandatory product event. External rates/marks/profile versions có `available_at` và digests. No successful report trước durable mandatory artifacts.

## 17.7 Retention không được đổi economics

```text
Score: financial computation đầy đủ; trả scalar/reducers và safety counters.
Compact: thêm paths/cost summaries cần thiết.
Audit: full required ledgers hoặc chunked persisted references.
```

Same seed/contracts phải cho cùng financial result. Score path không tự bỏ funding/borrow/liquidation. WFO research audit có thể giữ mọi trial/distribution/selection record dù không giữ mọi fill path của mọi trial.

Truncation cần `detail_truncated`, retained/dropped counts, sampling policy, reconstruction limitations. Hash không thay data; một digest không khôi phục được ledger đã không lưu.

## 17.8 Provenance trước performance claim

Report ghi requested/resolved backend, strategy/control-flow authority, account/metrics authority, data copies, callback counts, profiles và actual executed work. Thay source/kernel/fee policy làm evidence cũ stale theo dependency; không gắn certificate cũ vào wheel mới chỉ vì version label giống.

---

<a id="chapter-18"></a>
# 18. Rust performance và research/WFO integration

## 18.1 Không làm lại nâng cấp đã có

Trước design freeze, inventory current Rust crates/modules, prepared evaluators, shared tape, lifecycle indexes, co-runtime, samplers, trial audit, Mode 4/5 và package/report contracts. Những phần đã đáp ứng chỉ cần integration/certification, không rewrite để giống sơ đồ trong bản này.

## 18.2 Native workload slices

Đề xuất Rust sở hữu một slice đủ dài:

```text
prepare immutable input một lần
→ execute run/batch/session
→ account + risk + lifecycle + metrics
→ native buffers
```

Giữ Python decision callbacks khi strategy cần. Generic parent execution algorithms có thể chạy native mà không gọi Python cho mọi child reprice. Không hứa arbitrary Python strategy được compile tự động hoặc một raw Rust plugin ABI ổn định.

## 18.3 Tối ưu cấu trúc có ý nghĩa

- Prepared instrument/account/risk plans; dense IDs; tránh string lookup trong hot loop.
- Shared immutable market/rate/profile tapes; scenario-local mutable account/liquidity state.
- Order active indexes, expiry buckets và parent/contingency indexes đã có được hoàn thiện, không tạo duplicate arena.
- Incremental account/risk-unit updates có exact invalidation theo mark/FX/fill/cashflow/profile event.
- Preview delta journals thay cloning toàn account khi có thể; commit atomic theo contract.
- Fused online metrics, lazy pandas và SoA audit buffers.
- Persistent workers/scratch reuse đã được chứng minh reset sạch; không fork sau native pool initialization.
- Deterministic independent scenario parallelism; không parallel những events có shared-account dependency mà đổi semantics.

Risk-grid evaluation có thể SIMD/batch hóa theo scenarios/instruments nếu profile chứng minh đáng làm. Event path không được reorder vì tốc độ. PGO/allocator tuning sau khi profiling representative workloads; không fast-math làm mất financial gates.

## 18.4 Numeric precision và speed không bị nhập làm một project

Có thể dùng typed integer ticks/lots tại boundaries và f64 pricing/risk với controls. Full fixed-point rewrite chỉ khi có rationale/domain need và migration evidence. Không dùng “Rust” làm lý do bỏ numeric tolerances hoặc independent oracle.

## 18.5 Fidelity nhẹ cho WFO

Modes/optimizer hiện tại tiếp tục gọi QuantBT evaluator. Financial contract tối thiểu đúng gồm fees, funding, borrow, settlement, constraints và account continuity phù hợp. Orderbook fidelity có thể thấp hơn, nhưng phải đo proxy-versus-detailed rank/replay differences cho alpha nhạy execution.

Pipeline đề xuất:

```text
Fast certified search
→ selected/top-K exact accounting/execution checks
→ stress fidelity/latency/liquidity scenarios
→ audit result theo declared selection-data scope
```

Nếu post-selection scenarios được dùng để chọn lại winner, data/scenario set đó đã là selection evidence, không còn untouched final test. Không gọi backtest “strict OOS” chỉ vì Optuna chưa trực tiếp nhìn holdout.

## 18.6 Stateful strategies và cache

Thay fees, slippage, fills hoặc margin có thể đổi reactive decisions. Không reuse external signal/order tape trừ khi strategy contract thực sự exogenous/equivalent. Cache identity bao gồm data, instruments, initial account, policy, economic/risk models, seed và output requirements.

Candidate account evaluation và carried deployment account là hai scopes khác. Không stitch reset-flat equity segments thành carried continuous result. Không bỏ outstanding orders/debt/yield state ở fold boundary nếu deployment contract yêu cầu carry.

## 18.7 Benchmark cần đo public paths

So kernel, prepared evaluator và full façade riêng. Các workload đại diện:

```text
simple target
reactive low/high churn
many partial fills
funding + hourly borrow without dense trading
portfolio target rebalance
N-leg package with failures/hedges
receipt/debt/redemption lifecycle
option risk-grid + hedge execution
WFO batch có cùng economic contract
```

Metrics: cold/warm end-to-end, actual event/bar visits, allocations/copies, callback/GIL boundaries, peak/steady RSS, audit bytes, reset cost, cache hit ratios và selected-audit overhead.

Không đặt multiplier speedup chưa đo. Chọn tối ưu có ích cho representative workload, giữ baseline nếu complexity mới không có lợi. Không báo route ít audit nhanh hơn full audit như một speedup tương đương.

## 18.8 Test nhanh trước long replay

Domain fixtures nên gồm vài chục events, hand-computable amounts và deterministic seeds. Chạy focused tests trước real-strategy pilot, rồi mới large matrix/soak. Không bắt mỗi PR chạy nhiều năm OHLCV để phát hiện lỗi sign/quantity.

Resource budgets, cancellation, interrupt safe points, poisoned-session recovery, output limits và deterministic teardown phải là foundation của persistent runtime, không chờ tới release mới thiết kế.

---

<a id="chapter-19"></a>
# 19. Tham khảo Nautilus và OKX

## 19.1 Patterns nên tiếp nhận

| Nguồn | Pattern | Hướng áp dụng | Giới hạn |
|---|---|---|---|
| Nautilus accounting [N06] | Currency-aware balances và margin scopes | Tách wallet/collateral/locked state và per-currency valuation | Không mặc định có đầy đủ loan/receipt/OKX PM giống use cases này |
| Nautilus funding [N01] | Rate update khác settlement | Explicit cashflow events theo funding boundary | Pin framework/version và check venue conventions |
| Nautilus execution algorithms [N02] | Primary/spawned order lineage | Parent remainder restoration, cancel/fill races | Không copy API khi QuantBT đã có abstraction phù hợp |
| Nautilus matching/trades [N03–N04] | Immutable market + local consumption | Chặn double use liquidity, trade-volume budgets | Queue/hidden liquidity vẫn có assumptions |
| Nautilus bars [N05] | Timestamp/init visibility và intrabar assumptions | No future OHLC reveal; reproducible path contract | Bar model không reconstruct actual book |
| Nautilus options/spreads [N07–N09] | Product metadata và spread/leg separation | Combo order không double-count portfolio positions | Pricing/lifecycle coverage cần inspect actual implementation |
| Nautilus execution flow [N10] | Deterministic timers/commands/fills | Explicit same-timestamp phases và replay IDs | Không copy ordering nếu khác contract QuantBT/venue |
| OKX API/help [O01–O14] | Actual venue semantics | Versioned profile + fixtures | Global/help/region/account variants có thể khác; cần pin applicability |

Đây là tham khảo primary documentation, không là benchmark hơn/kém tổng thể giữa engines. Differential validation chỉ chạy khi cả hai implementation hỗ trợ same economic/timing contract; mismatches được phân loại, không chỉ nới tolerance để pass.

## 19.2 Những điều không lấy từ framework khác như chân lý

Không dùng simulated queue/partial fill của một engine làm bằng chứng actual venue fill probability. Không giả một default margin model là OKX PM. Không suy có option instrument schema là mọi exercise/assignment convention đều executable.

Nautilus `latest` và `nightly` không cùng release contract. Bản này ưu tiên `latest`; before tests phải pin package + doc revision, không tự upgrade dependency theo trang hôm nay.

## 19.3 OKX profile là tham chiếu đầu, không vendor lock-in

Core interface phải chạy với `VENUE_A` synthetic profile và `VENUE_B` có rules khác. Một OKX adapter có thể map instrument/order codes và account mode, nhưng generic lifecycle phải làm việc từ typed metadata.

Examples được phép dùng tên sản phẩm thật để hiểu nghiệp vụ. Runtime rules không được nằm trong các `if symbol.startswith(...)` thay cho explicit contract fields.

## 19.4 Data contract là một phần capability

Một profile cần lịch sử chính xác để replay, gồm tick/lot/multiplier, fee tiers, funding schedules, borrow/yield rates, risk parameters, settlement sources, trading halts và product lifecycle. Không đủ data thì report assumptions/unknowns và phạm vi chronology.

Provider được phép nạp data trước run; engine không tự gọi external API trong hot loop hoặc tự dùng latest settings cho bar quá khứ. Inputs frozen và source checksums là bắt buộc cho comparisons.

---

<a id="chapter-20"></a>
# 20. Scenario catalogue và tiêu chuẩn bằng chứng

**Các dòng T01–T80 dưới đây là yêu cầu kiểm chứng được đề xuất, chưa phải tests đã chạy trong QuantBT.** Chúng giúp lượng hóa research scope trước khi assign phases. Không cần mỗi fixture chạy nhiều năm; phần lớn nên là tiny deterministic event tapes.

## 20.1 Product, units và instrument independence

| ID | Tình huống | Expected evidence |
|---|---|---|
| T01 | Đổi tên assets/instruments/venues, giữ mọi metadata tương đương | Same normalized economic trace; không có ticker branch |
| T02 | Cùng price move, linear và inverse settlement | Đúng currency và công thức respective; không chỉ đổi multiplier |
| T03 | Steps 0,06 và 0,10, capacity 0,50, ratio1 | Common feasible0,30; sequential0,40 bị reject |
| T04 | Quote-quantity market buy có base fee | Actual acquired base sau fee; next leg không tiêu gross received |
| T05 | Tick/lot thay đổi tại effective date | Old/new commands áp đúng phiên bản; invalid amendments có reason |
| T06 | Không có mark/FX cho một asset material | Missing valuation status; không giả zero/peg1 |
| T07 | Dated contract có funding | Maturity và funding cùng hoạt động; không bị enum gate loại sai |
| T08 | Synthetic index vs tradable instrument | Index dùng làm reference; không tự fill trên index không có execution contract |

## 20.2 Account, debt và collateral

| ID | Tình huống | Expected evidence |
|---|---|---|
| T09 | Borrow principal tại giá không đổi, no fees | NAV không tăng do principal |
| T10 | Repay principal rồi interest | Liability/cash giảm đúng thứ tự; không expense interest lần hai |
| T11 | Auto-borrow disabled/không đủ quota | Không tạo debt vô hạn; reject/partial admission đúng policy |
| T12 | Haircut đổi, market price giữ nguyên | Economic NAV không đổi; collateral/risk capacity đổi |
| T13 | Receipt + debt + perp hedge | Exposure tính cả liability; không chỉ net trading legs |
| T14 | Capital reserved bởi hai parents | Không double-spend cùng cash/margin |
| T15 | Venue B thiếu cash dù venue A dư | Không dùng cross-venue cash trước transfer settled |
| T16 | Transfer nội bộ aggregate | Không thành alpha PnL; subaccount cashflow vẫn có lineage |

## 20.3 Funding, yield và lifecycle

| ID | Tình huống | Expected evidence |
|---|---|---|
| T17 | Rate update không tại settlement | Không posting funding payment giả |
| T18 | Partial fill cạnh funding snapshot | Funding theo actual eligible quantity/phase |
| T19 | Duplicate event cùng ID; nhiều symbols cùng timestamp | Apply once mỗi identity đúng; không dedupe nhầm symbol |
| T20 | Rate schedule chuyển 8h→1h | Per-event rate/convention đúng; không nhân/chia kỳ hai lần |
| T21 | Không có candle nhưng interest đến hạn | Accrual/posting vẫn chạy |
| T22 | Nominal APR vs effective APY | Kết quả đúng theo conversion/day-count riêng |
| T23 | Quantity rebase vs share-price yield | Yield được phản ánh một lần, không double count |
| T24 | Redemption lock, partial payment, claim còn lại | Locked units không được trade/earn trái profile; receivable reconcile |

## 20.4 Orders và event ordering

| ID | Tình huống | Expected evidence |
|---|---|---|
| T25 | IOC fill30% rồi cancel | Filled qty/fees còn nguyên; task completion30% |
| T26 | FOK thiếu một lot/vi phạm limit | Không partial commit; liquidity/reservations không bị tiêu |
| T27 | Post-only trở nên marketable trong latency | Không taker fill nếu profile cấm; terminal reason đúng |
| T28 | Fill xảy ra trước cancel-effective, message đến sau ack | Ghi fill đúng, idempotent; không mất PnL |
| T29 | Amend total quantity sau partial | Filled và leaves theo total-size contract; không over-order |
| T30 | Cumulative fill reports1,2,3 | Tổng3, không cộng thành6; corrections có identity |
| T31 | Hai own orders cross | STP profile được thực thi, không fake self-trade income |
| T32 | Same-timestamp callbacks/cashflow/events | Stable tie-break, no future information, no recursive infinite loop |

## 20.5 Conditional orders và algorithms

| ID | Tình huống | Expected evidence |
|---|---|---|
| T33 | Parent partial rồi canceled | Protection quantity đúng profile/effective date |
| T34 | Split TP quantity + stop cùng position | Không overclose; remaining protection cập nhật đúng |
| T35 | OCO trigger vs fill race | Native/synthetic semantics riêng; sibling cancel không retroactive |
| T36 | Gap vượt stop-limit | Triggered-but-unfilled outcome được giữ |
| T37 | High/low ambiguity với trailing | Không nâng stop bằng future high rồi fill trước đó |
| T38 | Chase reaches maximum distance/deadline | Dừng đúng; remainder và reason không bị mất |
| T39 | Iceberg child cancel và late fill sau replenishment | Parent quantity không bị reuse hai lần |
| T40 | TWAP horizon hết nhưng chưa đủ | Escalation chỉ nếu declared; incomplete không biến thành success |

## 20.6 Liquidity và fill economics

| ID | Tình huống | Expected evidence |
|---|---|---|
| T41 | Hai orders tranh cùng trade/depth quantity | Shared consumption không vượt available eligible liquidity |
| T42 | Repeated identical snapshot | Không tự replenish consumed depth nếu policy không cho |
| T43 | Limit buy cùng impact model | Fill price không vượt limit; fees riêng |
| T44 | Walked-book VWAP + configured costs | Không tính spread/slippage hai lần |
| T45 | Queue5 chỉ có L1 data | Reject hoặc explicit synthetic mode; không observed-level claim |
| T46 | Changing task seeds/worker counts | Deterministic registered scenario stream, không worker-order effect |
| T47 | Eligibility-limited depth | Không cấp liquidity không được phép cho simulated taker |
| T48 | OHLCV full-bar volume trước bar close | Strategy không nhận future volume; execution assumptions được ghi |

## 20.7 Packages và arbitrage

| ID | Tình huống | Expected evidence |
|---|---|---|
| T49 | Hai FOK orders, một leg reject | Không claim atomicity; residual/unwind thật |
| T50 | Venue-native spread matched partial size | Leg ratios đúng cho matched portion; parent remainder tồn tại |
| T51 | Atomic simulation fail ở leg cuối | Account/fees/liquidity/reservations rollback đồng bộ trước commit |
| T52 | Primary63, ratio0,8 | Hedge raw50,4 rồi quantize; không dùng requested100 |
| T53 | Hedge có fills và live/in-flight remainder | Không submit duplicate hedge |
| T54 | Triangular fee bằng currency nhận | Next leg dùng net actual output, dust retained |
| T55 | Calendar expiry một leg, far leg còn sống | Settlement leg đúng; residual hedge không bị xóa |
| T56 | Market-neutral notional nhưng debt/FX khác | Báo residual risk đúng, không label risk-free |

## 20.8 Options và risk

| ID | Tình huống | Expected evidence |
|---|---|---|
| T57 | Option debit/credit package fee guard | One authoritative fee source; max-debit/min-credit dựa actual convention |
| T58 | Short option insufficient post-fill margin | Admission/rejection đúng; không chỉ tính margin cuối run |
| T59 | Close hedge leg dưới portfolio margin | Risk có thể tăng; không giả reduce-only luôn risk-reducing |
| T60 | Same portfolio shocked theo scenarios | Joint reprice và offsets đúng; loss sign không đảo |
| T61 | Expiry không trùng bar cuối dataset | Explicit settlement event/source, không dùng last close tùy ý |
| T62 | American/quanto/physical chưa support | Fail-fast, không silent European/linear/cash fallback |
| T63 | Theta/basis attribution | Không cộng lại vào cash/NAV |
| T64 | Liquidation partial, fee và remaining deficit | Actual execution trace; bankruptcy/unresolved risk explicit |

## 20.9 Results, performance và research

| ID | Tình huống | Expected evidence |
|---|---|---|
| T65 | Score/compact/audit cùng inputs/seed | Same financial result; retention khác không đổi decisions |
| T66 | Canceled task có partial fills | Completion denominator đúng; incomplete không bị bỏ khỏi thống kê |
| T67 | Boundary PnL và external cashflows | Partition reconciliation và return convention đúng |
| T68 | Reused worker sau exception/liquidation | Same result as fresh session; không carry state rác |
| T69 | Candidate fold reset vs deployment carry | Accounts được phân biệt; không ghép curve reset thành continuous |
| T70 | Change fees/impact trong reactive strategy | Cache invalidation hoặc proof equivalence; không dùng stale commands |
| T71 | Audit writer bị đầy/interrupted | Backpressure/partial status; không success trước required flush |
| T72 | Comparator performance | Same workload/fidelity/retention/costs, actual work counters và uncertainty |

## 20.10 Compatibility, validity và source governance

| ID | Tình huống | Expected evidence |
|---|---|---|
| T73 | Public façade và helper cùng contract | Đúng actual route; helper pass không thay public integration test |
| T74 | Installed wheel ngoài checkout | Correct core/native pair/import origins, không root mirror/path hacks |
| T75 | Unsupported explicit Rust request | Fail-fast; không fallback âm thầm |
| T76 | Known profile change và historical replay | Effective rules đúng; latest-only profile báo limitation |
| T77 | Renamed asset/profile-mapped example | Instrument independence và capacity/liquidity economics giữ đúng |
| T78 | Financial gate fail nhưng metrics đã có | Claim NOT_EVALUABLE, không positive/negative certificate |
| T79 | GitHub issue regression | Reproducer map exact issue/content hash + current HEAD; không test bằng title |
| T80 | Independent oracle + venue/framework differences | Đối chiếu từng first divergence; không nới tolerance để che semantic mismatch |

## 20.11 Layers of evidence

```text
Contract và tiny arithmetic examples
→ unit/state-machine fixtures
→ property/mutation tests với prerequisites rõ
→ fixed-input differential execution
→ real-strategy short pilot
→ external venue/reference fixtures theo supported overlap
→ representative end-to-end performance
→ installed-wheel qualification
```

Metamorphic rules phải có điều kiện. Chia một fill thành hai fills có thể đổi fees nếu venue có minimum/rounding per-fill; symbol permutation không bất biến khi intentional sequential priority; giảm gross exposure không luôn giảm PM risk. Không ép implementation đúng đi theo một invariant sai.

Raw results của invalid run được lưu để debug, không được dùng để support final financial claims. Test synthetic/reference không phải market validation; demo lifecycle pass không phải live liquidity/impact pass.

---

<a id="chapter-21"></a>
# 21. Research requirements và dependencies — đã map vào kế hoạch 16 phase

## 21.1 Các nhóm yêu cầu để tránh quên

| ID | Nhóm nghiên cứu/nâng cấp | Đích đầu ra trước implementation plan |
|---|---|---|
| R-ISS | #68–#72 đã review; current-source inventory tiếp tục | Export issue register đã có; còn HEAD/wheel identities và repro map |
| R-ALPHA-PORT | Issue #72, alpha incremental portfolio value | Comparable artifacts, dependency/tail/factor diagnostics, marginal tests, allocator research và actual engine replay |
| R-EVID-API | Reusable evidence archives/normalization/public endpoints | Run/version/lineage contracts; directory/in-memory resolvers; simple/log outputs; notebook/service parity |
| R-XSTAGE | Research–execution comparisons | Deployment snapshots/watermarks, flow attribution, matched-period diagnostics và replay requests |
| R-DATA-BOUNDARY | Engine × data-agent handshake | Required DataCapabilityManifest, source/profile version và preflight; acquisition ở companion riêng |
| R-PROD | Product/instrument composition | Supported contract matrix, units và non-hardcode fixtures |
| R-ACCT | Multi-currency/debt/claims/account partitions | Ledger spec, identities, operations và valuation conventions |
| R-SIZE | Sizing/reinvestment/capital policy | Disambiguation fixtures và public config semantics |
| R-CLOCK | Multi-source event clock/information frontier | Event ordering, funding/expiry/latency boundaries |
| R-CARRY | Funding/borrow/yield/conversion/redemption | Stateful operations, data requirements, apply-once rules |
| R-ORDER | TIF/partial/amend/cancel/contingency | Order algebra và trace contracts |
| R-LIQ | Liquidity/queue/slippage/impact | Fidelity ladder, constraints và calibration plan |
| R-ALGO | Chase/iceberg/TWAP/BBO policy | Parent/child/remaining semantics, venue mapping |
| R-PKG | Multi-leg dependencies/residual/recovery | Package graph, atomicity levels và actual-fill hedging |
| R-ARB | Family-level arbitrage coverage | End-to-end cases cho từng family, no schema-only false support |
| R-RISK | Portfolio margin/collateral/liquidation | Generic approximation và venue profile boundaries |
| R-OPT | Options/shared account/Greeks lifecycle | Convention matrix, valuation vs execution vs settlement |
| R-OUT | Metrics/completion/attribution/audit | Result schemas, units, retained evidence và claim policy |
| R-PERF | Rust/prepared/WFO performance | Representative baselines, profile-driven work và no-regression gates |
| R-PRODZN | Packaging/docs/capability/promotion | Compatibility và installed-artifact qualification |

Các IDs này là requirements, không đổi tên thành phase numbers. Chương33/35 map chúng sang16 phases và96 work packages; scope/maturity theo §29.3, không có thời hạn hay performance guarantee suy đoán.

## 21.2 Dependency logic để thảo luận

```text
Issue/baseline inventory + contract decisions
        ↓
Product/units + temporal/data rules
        ↓
Account/debt/claims + fee/carry foundations
        ↓
Order/liquidity primitives và risk preview
        ↓
Parent algorithms + package/residual coordination
        ↓
Arbitrage families + integrated options/risk cases
        ↓
Public evaluators/reporting/performance/qualification
```

Một số tracks chạy song song về research. Không nên vừa đổi numeric storage, ledger semantics, public ABI và auto-routing trong một patch khổng lồ. Sự hiện diện của dependency không có nghĩa phải extract nhiều crates trước khi làm đúng domain.

## 21.3 Decision register kế thừa — đóng trong phase liên quan trước semantic implementation

| Decision | Khuyến nghị draft | Điều chưa được khóa |
|---|---|---|
| D01 Baseline exact | Pin user-approved source + wheel pair | Issue snapshot đã nhập; còn HEAD/tag/protocol actual và repro |
| D02 Scope 1.2.1 | Tất cả domains được ghi nhận; promote theo contracts | Những profiles phải hoàn tất trong release này |
| D03 Account models | Composed spot/debt/derivative authority | Numeric storage/ABI migration chi tiết |
| D04 Funding/borrow/yield | Event contracts và generic operations | Venue-specific historical rate/capacity data |
| D05 Order coverage | Algebra + explicit unsupported combinations | Matrix nào mandatory cho gate đầu |
| D06 BBO | Reference policy tổng quát, resolve-time explicit | Exact OKX native fields/availability theo product/account |
| D07 Partial/queue realism | Shared consumption và declared queue model | Calibration sources/parameters và accepted error bounds |
| D08 PM | Generic scenario approximation + explicit OKX profile track | Historical rules, BETH/other receipt risk-unit treatment và fixtures |
| D09 Options | Joint ledger/lifecycle và support matrix | Mức American/quanto/physical support phải ship |
| D10 Staking/receipt | Generic claim/yield/conversion model | Những profiles thực được nghiệm thu trước |
| D11 Cross-venue | Prefunding và account partitions bắt buộc | Transfer/credit/liquidation scope chi tiết |
| D12 WFO | Giữ Mode4/5/samplers/methodology; thêm evaluators tương thích | Exact fast-path promote matrix |
| D13 External trustee | Nautilus + golden fixtures + venue docs | Versions/common contracts/data đủ so sánh |
| D14 Reporting | Full lifecycle/completion/cashflow lineage | Default retention và spill/export budgets |
| D15 Release model | No silent fallback, route-level maturity | Default auto changes, compatibility/deprecation timeline |
| D16 Alpha/portfolio diagnostics | Read-only contribution dossier tách raw alpha quality; common evidence first | Default return/capital contract, baseline portfolio identity, constraints và minimum support |

Q121-01 chỉ định implementer/reviewer và evidence owner cho từng quyết định; các phase không tự suy venue policy hoặc thay scope khi thiếu source. Đã có kế hoạch nhưng chưa có implementation outcomes.

## 21.4 Những điều không nên làm trong V1.2.1 chỉ vì mở scope

Không biến QuantBT thành production trading service, không tự triển khai credentials/live broker routing, không hardcode alpha features hoặc hedge-ratio estimation, không viết lại research samplers đã có, không tích hợp mọi data vendor vào hot loop.

Không promise exact historical L2 từ OHLCV. Không làm full financial fixed-point rewrite chỉ để dễ gọi “institutional”. Không dùng một số scenario demo để tuyên bố PM parity cho mọi account. Không đưa GPU/distributed scheduler vào critical path khi repeated Python/preparation/account work chưa được profile.

Nếu financial contract không thể support bằng data/capabilities hiện có, cho trạng thái unsupported/experimental rõ. Đó là chất lượng domain, không là thất bại cần lách bằng synthetic NAV.

## 21.5 Những điểm research mới cần tiếp tục ngoài cuộc thảo luận cũ

1. **Expiry và funding có thể cùng tồn tại:** cần product composition, không exclusive enum assumptions. [O13]
2. **Liquidity eligibility:** special-liquidity fields/book data không mặc định usable bởi mọi order/profile. [O12]
3. **Same-timestamp races và report arrival:** actual fills có thể được nhận sau cancel; deterministic replay cần hai clocks.
4. **Parent residual reuse:** canceled child và late fill có thể làm task over-target nếu release quá sớm. [N02]
5. **Risk-reducing khác position-reducing:** close hedge có thể tăng portfolio risk; liquidation/admission không dùng một flag thay model.
6. **Accounting attribution vs cashflow:** theta, basis và simulated shortfall không được thêm vào NAV lần hai.
7. **Independent confirmation của source versions:** API/help, docs cached và wheel có thể không cùng revision; profiles phải có evidence hashes.

---

<a id="chapter-22"></a>
# 22. Governance, compatibility và báo cáo

## 22.1 Definition of done chưa được rút gọn thành “tests pass”

Một capability muốn promote cần:

```text
Written semantic contract
+ actual public endpoint binding
+ independent oracle/golden fixtures
+ causality + invariant + negative tests
+ external validation nếu có equivalent contract
+ same-economics score/audit parity
+ performance/resource evidence đúng scope
+ installed-wheel/docs examples
+ declared limitations và rollback
```

Không yêu cầu mọi feature đều nhanh hơn mọi comparator; route được chọn theo workload và capability. Native code nhanh nhưng façade chậm phải được báo. Correctness đổi có chủ đích phải có contract/version mới, không “nới parity” để khỏi fail.

## 22.2 Compatibility rules

Giữ public façade ổn định khi có thể. Normalize legacy fee/size fields tại một boundary; mọi internal fee convention phải canonical một chiều/per-fill hoặc typed explicit alternative.

Không silent fallback khi caller yêu cầu explicit native hoặc venue capability. `auto` chỉ chọn rows đã được certify. Affected defaults cần migration guide, warnings có structured codes và rollback flag/version rõ.

Python production duplicates chỉ remove theo capability readiness; independent Python test oracle giữ. Không khôi phục root mirror để patch nhanh. Single-source package và actual import provenance vẫn là release obligation.

## 22.3 Research note template — bổ trợ phase report bắt buộc tại Chương35

```text
Câu hỏi/use case/issue thật
Baseline và source/profile identities
Quan sát đã kiểm chứng
Giả định/model limitations
Design alternatives và trade-offs
Proposed contract
Required data
Tiny expected trace
Implementation modules hiện có sẽ tái sử dụng
Correctness/microstructure/performance tests cần chạy
Unresolved questions và evidence cần bổ sung
Khuyến nghị: accept/revise/defer/reject, với scope
```

Mọi báo cáo phải nói rõ phần nào là documentation verification, source inspection, toy arithmetic, engine test, market replay hay venue validation. Không dùng một nhãn “verified” cho tất cả.

## 22.4 Issue resolution template

```json
{
  "schema": "quantbt.issue_research_mapping.v1",
  "github_issue_number": null,
  "github_issue_url": null,
  "source_review_status": "USER_EXPORT_REVIEWED_SOURCE_REPRO_PENDING",
  "baseline_commit": null,
  "reported_contract": null,
  "first_divergence": null,
  "root_cause_status": "NOT_EVALUATED",
  "related_research_requirements": [],
  "evidence_refs": [],
  "close_recommendation": "NOT_AUTHORIZED"
}
```

Đây là schema template, không phải record của một issue cụ thể. Records thật phải mang IDs #68–#72 đã nhập ở mục 2; baseline/first-divergence chỉ điền khi có source/reproducer. Không auto-fill root cause từ body report.

## 22.5 Current implementation-planning manifest

```json
{
  "document_version": "GUIDE_V1_3",
  "target_release": "1.2.1",
  "review_date": "2026-11-04",
  "phase_assignment": "Q121_01_TO_16_PLANNED",
  "phase_count": 16,
  "work_package_count": 96,
  "implementation_executed": false,
  "apf_alias": "Alpha-Portfolio Fit",
  "implementation_scope_frozen": false,
  "current_head_pinned": false,
  "open_issues_review_complete": true,
  "user_reported_prior_open_issues": 5,
  "verified_open_issue_count_in_user_export": 5,
  "live_open_issue_count_verified": false,
  "open_issue_nonempty_bodies": 4,
  "title_only_issue": 72,
  "proposal_read": true,
  "public_source_review": "CACHED_PARTIAL_NONUNIFORM_VERSIONS",
  "official_docs_review": true,
  "agent_supplement_review": "FULL_FILE_REVIEW_AG01",
  "archive_endpoint_contracts": "DESIGN_PROPOSAL_NOT_IMPLEMENTED",
  "return_contract_math_fixtures": 14,
  "historical_companion": "QUANTBT_HISTORICAL_DATA_REQUIREMENTS_ARB_EXECUTION_V1_VI.md",
  "market_backtest_performed": false,
  "quantbt_engine_tests_performed": false,
  "repository_mutated": false,
  "private_venue_api_called": false
}
```

## 22.6 Điều kiện bắt đầu code theo guide V1.3

Issue-content intake từ export đã đóng. 16 phase đã phân ở Chương33. Q121-01 phải pin/reproduce baseline, khóa candidate release matrix và SourceBindingMap; Q121-02/03/04 đóng types/clock/financial transitions trước downstream code. Contracts mới Chương29–32 là design requirements; exact source bindings và profile values không được bịa để làm tasks complete.

Bản này vừa giữ research lineage vừa có implementation plan. Nó không cấp quyền tự sửa protected branches/modules hoặc chạy mainnet. Public docs/examples có thể dùng symbols cụ thể để minh họa, nhưng engine support phải đến từ metadata và tests tổng quát.

---

<a id="chapter-23"></a>
# 23. Sổ nguồn và phụ lục

## 23.1 Nguồn local do người dùng cung cấp

**P01 — `quantbt_arbitrage_engine_upgrade_proposal.md`.** SHA-256 đã ghi ở §1.3. Tài liệu nêu nhu cầu, symptoms và prototype; các assertions phiên bản/venue/performance không được coi là đã chứng minh. Những corrections của bản này nằm ở §3 và các contracts tương ứng.

Phạm vi trích dẫn nội bộ: §2.1 debt/collateral; §2.2 PM; §2.3 clocks; §2.4 execution; §2.5 options; §2.6 sizing/NAV workaround; §3 prototype/reporting; §4 roadmap/claims.

## 23.2 QuantBT public sources — không phải pinned HEAD

| ID | Nguồn | Phạm vi sử dụng/hạn chế |
|---|---|---|
| Q01 | `https://github.com/BobbyAxerol/quantbt` và `.../blob/main/README.md` | Public architecture/capability hints; cached pages khác revisions |
| Q02 | `https://github.com/BobbyAxerol/quantbt/blob/main/docs/endpoint.md` | Endpoint/contracts snapshot; không current certification |
| Q03 | `https://raw.githubusercontent.com/BobbyAxerol/quantbt/main/src/quantbt/core/arbitrage.py` | Schema/family/rounding helper snapshot; cần actual HEAD reproducer |
| Q04 | `https://raw.githubusercontent.com/BobbyAxerol/quantbt/main/src/quantbt/backends/native_portfolio.py` | Observed equity-aware branch; không installed-route certificate |
| Q05 | `https://github.com/BobbyAxerol/quantbt/blob/main/docs/execution_contracts.md` | Timing-contract terminology và compatibility distinctions |
| Q06 | `https://raw.githubusercontent.com/BobbyAxerol/quantbt/main/pyproject.toml` | Trả snapshot1.0.7; minh chứng không nên dùng web cache làm release baseline |
| Q07 | `https://github.com/BobbyAxerol/quantbt/issues` | Live web intake chưa có; nội dung thay bằng user export ISS01, mục2 |
| Q08 | `https://github.com/BobbyAxerol/quantbt/blob/main/SUPPORT.md` | Reproducer fields: endpoint, data, sizing, costs, expected/actual divergence |

Không gắn labels “bug hiện tại” chỉ từ Q03/Q04. Không dùng cached “Issues0” thay actual issue listing. Không thu gom forks/repositories khác cùng tên QuantBT để thay nguồn của Bobby.

## 23.3 OKX official sources — profiles cần applicability/effective-date

| ID | Nguồn | Điều được tham khảo |
|---|---|---|
| O01 | `https://www.okx.com/docs-v5/en/` | Order types, fill/cumulative fields, size units, amend semantics; trang quá lớn nên một số đoạn chỉ truy xuất qua indexed excerpts |
| O02 | `https://www.okx.com/help/how-do-i-trade-with-different-order-types-eea` | Market/limit/TIF/post-only/trigger conceptual behavior |
| O03 | `https://www.okx.com/en-us/help/portfolio-margin-mode-cross-margin-trading-risk-unit-merge` | PM risk components, MR1 scenarios, collateral/borrowing distinctions |
| O04 | `https://www.okx.com/en-us/help/okx-will-further-adjust-portfolio-margin-parameters` | Ví dụ parameters/rules thay đổi theo thời gian |
| O05 | `https://www.okx.com/en-eu/help/how-to-use-chase-order` | Chase algorithm, cadence, post-only và max-distance behavior |
| O06 | `https://www.okx.com/help/okx-announcement-on-optimizing-order-placement-for-order-attached-take` | Attached TP/SL change công bố01/07/2026 |
| O07 | `https://www.okx.com/help/what-is-nitro-spreads-and-how-can-i-trade-on-okx-nitro-spreads` | Matching leg quantities, separate liquidity, fee applicability |
| O08 | `https://www.okx.com/help/eth-staking-faq` | Receipt/reward/redemption example; không dùng làm generic engine constant |
| O09 | `https://www.okx.com/help/borrowing-and-repaying-in-multi-currency-and-portfolio-margin-account-modes` | Borrow/liability/quota/account-mode distinctions |
| O10 | `https://www.okx.com/help/vi-interest-calculation` | Interest snapshots/accrual/posting conventions |
| O11 | `https://www.okx.com/en-sg/help/perps-funding-fee-mechanism` | Funding settlement/rate/frequency mechanism |
| O12 | `https://www.okx.com/docs-v5/log_en/` | API/market-data/rule evolution; cache không bảo đảm đã có mọi latest change |
| O13 | `https://www.okx.com/learn/okx-x-perps-mifid-regulated-crypto-futures-derivatives-europe` | Ví dụ dated product có funding, không generalize mọi jurisdiction |
| O14 | `https://www.okx.com/help/iceberg-strategy-faqs` | Sliced execution/child orders và replenishment preferences |

Các trang help có thể chứa product/region qualifiers. Đọc được rule không đồng nghĩa user account được phép dùng feature đó; capability/fixtures phải giữ account context. Không lấy marketing words như “zero leg risk” để xóa price/liquidity/operational risks ngoài matched-execution scope.

## 23.4 Nautilus primary documentation

| ID | Nguồn | Pattern |
|---|---|---|
| N01 | `https://nautilustrader.io/docs/latest/concepts/backtesting/accounts-and-margin/` | Funding/account settlement |
| N02 | `https://nautilustrader.io/docs/latest/concepts/execution/algorithms/` | Primary/spawned execution tasks |
| N03 | `https://nautilustrader.io/docs/latest/concepts/backtesting/fill-prices-and-matching/` | Matching và immutable tape/local consumption |
| N04 | `https://nautilustrader.io/docs/latest/concepts/backtesting/trade-execution/` | Trade volume/queue assumptions |
| N05 | `https://nautilustrader.io/docs/latest/concepts/backtesting/bar-execution/` | Bar availability và path ambiguity |
| N06 | `https://nautilustrader.io/docs/latest/concepts/accounting/` | Currency/account/margin organization |
| N07 | `https://nautilustrader.io/docs/latest/concepts/options/` | Options metadata/chains/Greeks |
| N08 | `https://nautilustrader.io/docs/latest/concepts/instruments/` | Typed product definitions |
| N09 | `https://nautilustrader.io/docs/latest/concepts/portfolio/` | Portfolio/spread/leg accounting separation |
| N10 | `https://nautilustrader.io/docs/latest/concepts/backtesting/execution-flow/` | Sequencing, timers, deterministic fills |

Các references là external design inputs; không có statement rằng QuantBT đã chạy/parity với những versions này trong lượt soạn. Không transplant assumptions default của Nautilus vào QuantBT mà không ADR/capability mapping.

## 23.5 Open-question log cuối bản

```text
[CLOSED INTAKE] Năm open items #68–#72 đã đọc từ ISS01; #72 title-only.
[OPEN] Live HEAD, source reproducer và current bug/fix status; closed #41 comment nếu cần regression context.
[OPEN] Installed core/native pair của baseline1.2.0.
[OPEN] Exact OKX BBO/native algo API mapping cho target account/jurisdiction.
[OPEN] Historical profile data cho haircut, borrowing, PM và settlement.
[OPEN] Common supported scope của QuantBT/Nautilus/venue fixtures.
[OPEN] Data đủ để calibrate queue/depth/impact cho sizes cần nghiên cứu.
[OPEN] Những instrument/product profiles phải nghiệm thu trong1.2.1.
[OPEN] Release compatibility, default routing và deprecation boundaries.
```

Những mục mở là giới hạn đã nhận diện, không được ghi “đã verify” để hoàn thành checklist. Không yêu cầu mở rộng data/venue vô hạn trước khi chạy các domain fixtures nhỏ.

## Kết luận lưu trữ

**QuantBT1.2.1 được định hướng thành một simulation core có khả năng compose sản phẩm, tài khoản, execution và cashflows đúng domain, không một backtester riêng cho chiến lược hoặc instrument cụ thể.**

Thành công được đo bằng: cùng economic contract tạo đúng actual state transitions; những gì chưa khớp/chưa settle/chưa repay vẫn hiển thị; venue assumptions có version; public endpoint chạy đúng authority; và fast paths nhanh trên cùng workload mà không cắt mất economics/audit.

Bản Guide V1.3 giữ research architecture và content intake năm issues. **Đã phân16 phases; chưa pin/reproduce current source hoặc thực hiện implementation.** Chương29–36 bổ sung normative details/phase gates, còn Chương24–27 giữ nền APF/archive/profile. Companion historical giao acquisition cho owner riêng.

---

<a id="chapter-24"></a>
# 24. APF — Alpha–Portfolio Fit: nền Alpha–Portfolio Contribution Audit cho Issue #72

**Trạng thái:** `DESIGN_CONTRACT / ASSIGNED_Q121_13_14 / NOT_IMPLEMENTED`. Chương này không khẳng định QuantBT đã có các APIs đề xuất, không chạy portfolio người dùng và không đưa ra quyết định vốn thực. Mục tiêu: biến kết quả backtest của một alpha thành evidence về vị trí và đóng góp tiềm năng của nó trong một alpha pool/portfolio đã định danh.

## 24.1 Bài toán đúng: giá trị cận biên có điều kiện, không chỉ correlation

Câu hỏi trung tâm:

> Với cùng vốn, risk limits, execution assumptions và quy trình lựa chọn có tính causal, việc thêm/thay alpha mới làm portfolio baseline tốt hơn hay xấu hơn, ở mức allocation nào và trong điều kiện nào?

Ba góc nhìn phải được giữ riêng:

1. **Standalone quality:** alpha tự nó có net edge, risk, decay, parameter robustness và evidence maturity thế nào?
2. **Dependence/positioning:** alpha giống hoặc khác existing alphas ở return, behavior, factors, tail và operational risks ra sao?
3. **Incremental portfolio utility:** thêm alpha theo một allocation/execution policy cụ thể làm thay đổi portfolio outcome thế nào?

Low correlation không phải admission criterion đủ. High MI không phải lệnh loại. Có residual return khác biệt nhưng expected utility âm vẫn có thể là một nguồn noise mới. Ngược lại, một candidate có standalone Sharpe thấp hơn portfolio có thể có ích ở allocation nhỏ do covariance thấp. Một hedge có signed risk contribution âm không được bị phạt như một alpha duplicate chỉ vì dependency lớn.

"Alpha" ở đây nghĩa trading strategy/sleeve của Bobby, không mặc định là regression intercept. Kết luận phải gắn `portfolio_id/version`, `candidate_version`, `allocator_policy`, `data_role`, `evaluation_window` và `allocation_size`.

## 24.2 Kiến trúc thuận tiện nhất: plug-in research analyzer trên artifacts hiện có

Đề xuất một capability read-only, có thể gọi từ diagnostics sau ordinary backtest, Mode 4 hoặc Mode 5. Không tạo một account engine mới.

```text
Existing QuantBT run/result artifacts
            ↓
AlphaPoolSnapshot + PortfolioBaselineSnapshot
            ↓
Evidence qualification + canonical aligned panel
            ↓
Dependency/tail/factor/behavior diagnostics
            ↓
Marginal insertion/replacement screening
            ↓
Optional constrained allocator study
            ↓
QuantBT joint replay cho shortlist/selected scenarios
            ↓
Portfolio Contribution Dossier + machine-readable artifacts
```

**Tên gọi endpoint trong đoạn này là conceptual sketch của V1.1.** Chương26 chuẩn hóa proposal thành một façade/service layer chung, không tạo hai implementation song song.

**Trải nghiệm đề xuất:** researcher cung cấp `candidate_run_id`, `pool_snapshot_id` và `portfolio_baseline_id`; analyzer tự đọc artifacts đã đủ chuẩn, chạy incremental comparisons với pool, xuất dossier. API ví dụ dưới đây là pseudocode, không được gọi như public API đã tồn tại:

```python
report = contribution_audit(
    candidate_run="run_candidate_...",
    pool_snapshot="alpha_pool_asof_...",
    portfolio_baseline="portfolio_policy_...",
    evaluation_plan="research_plan_...",
)
```

- Không yêu cầu notebook hoặc mỗi lần copy CSV thủ công.
- Khi chưa có actual portfolio allocation, chạy với `ResearchReferencePortfolio` có rule được freeze. Report phải ghi reference, không gọi là portfolio live của Bobby.
- Khi artifact thiếu inputs, analyzer có thể tạo **replay request**, không tự chạy production account hoặc modify alpha.
- Registry/query/storage orchestration ở portal/research layer. Numerical reducers có thể dùng NumPy/Rust theo profile. Solver/covariance estimator optional không nằm trong matching hot loop.
- Financial results của combined deployment do QuantBT runtime sinh; external libraries chỉ hỗ trợ analytics/allocator research, không thành PnL authority.

## 24.3 Dữ liệu đầu vào: chuẩn hóa một lần, dùng lại nhiều lần

### 24.3.1 Một `AlphaResearchArtifact` tối thiểu

| Nhóm | Fields/records cần có |
|---|---|
| Identity | alpha_id, immutable alpha_version, parent/lineage/group_id, run_id, study_id, engine/source/native identities |
| Selection lineage | mode, training cutoffs, parameter activation tape, model/selection versions, IS/OOS/holdout/retrospective roles |
| Account path | timestamp, economic equity/NAV, external flows, realized/unrealized PnL, fees/funding/borrow/yield, valuation flags |
| Capital/risk | lagged allocated capital, portfolio weights nếu có, gross/net exposure, position sizes, leverage, margin/liquidation |
| Execution | orders/fills/trades/campaign IDs, instrument/account/venue, maker/taker, execution costs, turnover, completion/residual |
| Data validity | calendar/timezone, reporting frequency, currency/FX, observed/missing/stale/inactive masks, source snapshot |
| Metrics | formula/profile version, annualization, risk-free convention, trade grouping, sample counts, cost assumptions |

Ba mức evidence:

- **Level R — Return panel:** net MTM returns + provenance đủ để dependency screening; chưa claim joint execution.
- **Level E — Exposure/cost panel:** thêm positions, margin, turnover, risk factors để đánh giá concentration/capacity.
- **Level X — Replayable strategies/intent contracts:** đủ khả năng re-execute shared account, partial fills và nonlinear constraints.

Không có Level X thì vẫn làm R/E, nhưng report phải ghi `RETURN_MIXTURE_APPROXIMATION` hoặc `EXPOSURE_DIAGNOSTIC`; không nâng thành `EXECUTION_VERIFIED`.

### 24.3.2 Net period returns: giữ simple và log views, không dùng equity level

**Cập nhật V1.2:** chuẩn hóa economic MTM/cashflows trước; `simple_return` là financial representation và `log_return=log1p(simple_return)` là default dependence view khi gross return dương. Chương26 định nghĩa đầy đủ TWR, flow timing, insolvency và comparability. Công thức simple returns dưới đây được giữ; không thay portfolio aggregation bằng weighted logs.

Nếu không có external flows:

\[
r_{i,t}=E_{i,t}/E_{i,t-1}-1.
\]

Nếu flows xảy ra **tại cuối period theo contract**:

\[
r_{i,t}=(E_{i,t}-F_{i,t})/E_{i,t-1}-1.
\]

Flows ở đầu/giữa period cần event valuations hoặc TWR của engine; không áp công thức cuối kỳ cho mọi tình huống. Borrow, funding, staking rewards và internal transfers không tự là external investor flows. Loan proceeds tạo asset/liability chứ không phải return.

Cumulative equity/cumulative PnL dễ cùng có trend vì tích lũy. Dùng chúng cho chart, drawdown và reconciliation, không làm Pearson primary để quyết định đa dạng hóa. Dollar PnL increments có thể dùng cho attribution, nhưng khác allocation sẽ làm scale/risk contributions khác; cần return/capital contract chung khi so quality.

Nếu equity ≤ 0 hoặc không có capital base hợp lệ, percentage-return metrics phải unavailable hoặc theo một explicit fixed-capital PnL contract; không chia cho near-zero rồi giữ Sharpe vô nghĩa.

### 24.3.3 Calendar và missingness

- Crypto primary reporting có thể daily UTC; bổ sung intraday/weekly theo strategy horizon. Không assume một grid là đủ cho mọi alpha.
- Zero khi flat với data/valuation hợp lệ là observation thật; trước inception, chưa sẵn sàng, thiếu price hoặc thiếu artifact không phải zero.
- Không ffill **return**. Stale price có thể làm MTM tạm đứng nhưng phải có flag và sensitivity; không coi đó là uncorrelated diversification.
- Dùng available-at/mark conventions nhất quán; return closure khi trade đóng không thay MTM path vì có thể giấu simultaneous drawdowns.
- Pairwise heatmap có thể dùng pair-specific overlap nếu mọi cell giữ start/end/N/masks. Optimizer covariance cần joint estimator/sample contract; matrix ghép từ pairwise khác windows có thể không PSD. [PA03]
- Report both common-cohort result và per-alpha longest history. Không cắt history âm để đạt overlap đẹp.
- Actual paper/sandbox/live, historical replay và full-sample optimized evidence là các domains riêng; không ghép thành một track record không có continuity manifest. Canary là promotion/capital stage trong live mode, không là engine mode mới; metadata tách environment, promotion stage và evidence role.

### 24.3.4 Standard capital và actual capital là hai views

Có thể báo:

1. **Actual configured economics:** đúng sizing và costs của run.
2. **Standard-capital / risk-normalized research view:** cùng reference allocation/risk policy, causal calibration và declared bounds.

Không scale equity tuyến tính để giả một strategy đã trade tại capacity lớn hơn khi impact, fee tiers, min-notional, liquidation hay equity-based sizing phi tuyến. Nếu cần kết luận capacity/allocation thực, replay bằng engine.

## 24.4 Dependency diagnostics: lớp cơ bản trước, advanced sau

### 24.4.1 Pearson và Spearman

Return input view được khai báo trong plan: `NET_MTM_TWR_LOG` mặc định nếu eligible, simple-return view vẫn có để đối chiếu. Normalization không xóa leverage/cost/selection differences; Chương26 giải thích các giới hạn.

Tính candidate với từng incumbent alpha **và với portfolio aggregate**; pairwise low correlations không đủ mô tả relation với weighted book.

\[
\rho_{i,j}=\frac{\operatorname{Cov}(x_i,x_j)}{\sigma_{x_i}\sigma_{x_j}},\qquad x=\ell\text{ mặc định; hoặc }x=r\text{ theo plan}.
\]

Report full-window, rolling windows, regime/stress panels; horizons là defaults đề xuất được version hóa, không một ngưỡng corr=0.3 universal. Constant/cash-only series có correlation undefined, không bằng zero.

Spearman hỗ trợ monotonic dependence; không loại bỏ tail/heteroskedasticity issues. Lead/lag diagnostics giúp tìm delayed clones hoặc timestamp mismatch, nhưng không shift series hậu nghiệm cho tới khi corr thấp nhất. Lag dùng cho quyết định phải qua chronological validation.

### 24.4.2 Mutual information và nonlinear dependence

\[
I(X;Y)=\int p(x,y)\log\frac{p(x,y)}{p(x)p(y)}\,dx\,dy.
\]

Population MI đo dependence, không direction; estimator có bias/variance theo sample size, neighbors/bins, repeated observations và distribution assumptions. Scikit-learn MI cho continuous target dùng nearest-neighbor estimation và cần xử lý discrete/continuous types đúng. [PA02]

**Không thay covariance bằng MI trong MPT.** MI matrix không phải covariance matrix, không có đơn vị risk và không tự PSD theo yêu cầu optimizer.

Ví dụ exact rời rạc: X nhận ±1 với xác suất bằng nhau. Y=X và Z=−X đều có MI bằng ln(2). Nhưng equal-weight X/Z là hedge, X/Y là duplicate. MI không đủ để quyết định tốt/xấu.

Sparse alpha có nhiều exact zero returns là mixed active/inactive process. Nên báo thêm activity overlap, MI của activity flags và dependence conditional-on-active theo experiment riêng; không tùy tiện thêm jitter rồi coi kết quả là physical truth. Estimator hyperparameters/seed/null controls phải được lưu. Dependence-preserving block null controls phù hợp hơn IID permutation ngẫu nhiên cho mọi time series.

Distance correlation có thể là comparator; không cần implement tất cả nonlinear estimators ngay. V1 ưu tiên Pearson/Spearman + tail + behavior trước, MI là enrichment có support gate.

### 24.4.3 Clone và lineage

- Exact economic duplicates có thể khác parameter/file names; phải dùng effective behavior và source lineage.
- Không cho researcher tự đặt group độc lập để tăng diversification count.
- Correlation âm lớn có thể là hedge; absolute correlation có thể giúp nhận ra common driver nhưng không được dùng làm duy nhất duplicate-rejection rule.
- Không giả việc short một alpha return series tương đương đảo strategy thực thi: constraints, execution, positive carry và option payoffs có thể không đối xứng.

## 24.5 Downside, drawdown và stress: đa dạng khi cần nhất

### 24.5.1 Hai loại conditional panels

1. **Baseline-stress dates:** ứng viên hoạt động thế nào trong các ngày/drawdown episodes xấu của P0?
2. **Each portfolio's own tail:** tail risk của P0 và P1 thay đổi ra sao sau khi thêm candidate?

Chúng trả lời khác nhau. Không chỉ chọn điều kiện làm candidate đẹp. Nếu stress states dùng để train allocation policy, thresholds phải train-only; nếu chỉ post-hoc report của frozen run, gắn `DESCRIPTIVE`.

### 24.5.2 Metrics tối thiểu

- Conditional return của candidate khi portfolio lỗ hoặc đang drawdown.
- Conditional downside correlation và joint-loss frequency/severity.
- Empirical finite-quantile co-exceedance: `P(r_a <= Q_a(q) | r_P <= Q_P(q))` với q đã định. Không gọi nó asymptotic copula tail dependence chỉ vì dùng q=5%.
- Expected Shortfall theo lower-return tail, MaxDD, Average Drawdown/ADD, time under water và recovery duration.
- Drawdown overlap/lead-lag là descriptive path diagnostics, không thay return dependence.
- Counts của tail observations/episodes và contribution của từng stress episode.

Khi q nhỏ và history ngắn, ES/correlation estimate có thể thiếu support; không báo độ chắc chắn bằng hàng nghìn correlated minute bars. Nghiên cứu published về diversification under stress nhấn mạnh tách full-sample correlation khỏi tail behavior. [PA09]

### 24.5.3 Risks không xuất hiện trong sample covariance

Các alpha khác return có thể cùng:

```text
Dùng một venue/subaccount/collateral pool
Short volatility / short liquidity
Long funding carry / short basis-dislocation insurance
Dựa vào cùng stablecoin/receipt peg
Tranh cùng liquidity lúc unwind
Phụ thuộc cùng feed/provider/recovery path
```

Những chiều này cần exposure inventory và scenarios. Một beta-neutral funding strategy không tự independent với một staking/borrow loop trong một deleveraging event.

## 24.6 Factor, replication và behavioral audits

### 24.6.1 Factor attribution

Model research minh họa:

\[
r_{a,t}=\alpha+\beta^\top f_t+\varepsilon_t.
\]

Factor candidates có thể gồm broad-crypto, BTC/ETH, directional trend/reversal, volatility/liquidity, funding/carry, basis/peg, FX, venue stress. Chỉ dùng factors có dữ liệu và definitions đáng tin; factor construction/selection không được fit trên future evaluation.

Report coefficients stability, residual dependence, OOS explanatory power và uncertainty. Regression intercept không là chứng nhận alpha edge; factors bị bỏ sót, nonlinear exposures hoặc lookahead vẫn có thể làm intercept đẹp.

### 24.6.2 Existing-alpha replication

Dùng historical alpha returns để xem candidate có thể được tái tạo bởi incumbents hay không:

- **Statistical span:** linear/ridge model để đo redundancy; có thể có weights âm.
- **Feasible span:** capital/risk/shorting/turnover constraints thực tế; weights âm không mặc định executable.

Train replication weights trước test. `low R²` chỉ nói khó giải thích, không nói profitable; residual series có thể là noise hoặc phí.

### 24.6.3 Trading footprint

Từ logs/positions, đo same-side exposure overlap, opposite-side netting opportunities, concurrent turnover, holding-horizon overlap, order-type/venue concentration và residual-risk co-occurrence.

Nếu hai alpha mở cùng side trong cùng stress minute, low daily correlation chưa chắc giúp capacity. Nếu orders đối nhau có thể net ở account, fee savings chỉ được ghi khi netting policy và actual engine replay cho phép; không lấy absolute exposures rồi trừ chi phí theo lý thuyết.

## 24.7 Phép kiểm chính: candidate insertion/replacement dưới policy đã định

### 24.7.1 Ba nguồn vốn khác nhau

**Proportional replacement:** lấy fraction λ từ các sleeves hiện có, giữ tổng capital.

**Cash-funded addition:** lấy từ cash/reserve; phải trừ opportunity yield và giữ reserve constraints.

**Replace specific incumbent:** so candidate với một sleeve/cluster định danh; không chọn incumbent thua nhất bằng OOS rồi gọi validation.

Add capital/leverage là experiment khác, không so absolute PnL với baseline nhỏ hơn rồi gọi edge.

### 24.7.2 Fast return-mixture screen

Dưới fixed/rebalanced-weight assumptions và independent sleeve economics:

\[
r_{P_\lambda,t}=(1-\lambda)r_{P,t}+\lambda r_{a,t}.
\]

Bổ sung allocator turnover/fees khi chưa nằm trong sleeve returns, không double-charge trading fees đã có. Formula này là screening approximation; với changing weights phải dùng weights hiệu lực trước return observation và continuous capital path.

Hai benchmark cần có:

```text
P0 = portfolio baseline
Pcash(λ) = (1−λ) P0 + λ cash
Padd(λ)  = (1−λ) P0 + λ candidate
```

Nếu Padd giảm drawdown so P0 nhưng không hơn Pcash trên mandate đã khóa, lợi ích có thể chủ yếu là giảm exposure. Risk-matched comparison có volatility/constraint calibration train-only; full-OOS realized-vol scaling chỉ là hindsight diagnostic.

### 24.7.3 Một phép suy luận toán học hữu ích, không là allocation advice

Với common risk-free convention, fixed moments, costs đã phản ánh và không nonlinear constraints:

\[
\sigma_\lambda^2=(1-\lambda)^2\sigma_P^2+\lambda^2\sigma_a^2+
2\lambda(1-\lambda)\rho_{a,P}\sigma_a\sigma_P.
\]

Khi λ tăng rất nhỏ từ 0, Sharpe cải thiện nếu:

\[
SR_a>\rho_{a,P} SR_P.
\]

Đây là local criterion, không đảm bảo tối ưu global hoặc tail safety. Moment estimates/transaction costs/capacity đều làm nó không đủ để deploy.

**Toy arithmetic đã chạy trong lượt này:** P0 có mean 12%, vol 15%, SR0.80; candidate có mean8%, vol12%, SR0.667; risk-free0; cấp10% theo proportional replacement.

| Correlation candidate–P0 | New mean | New vol | New Sharpe |
|---:|---:|---:|---:|
| 0,00 | 11,60% | 13,5532% | 0,8559 |
| 0,95 | 11,60% | 14,6448% | 0,7921 |

Đây là toy theo moment formulas, không market data/backtest và không đề xuất tỷ trọng10% cho Bobby. Nó minh họa cùng standalone alpha statistics có thể đóng góp trái chiều tùy portfolio.

### 24.7.4 Allocation curve thay vì một điểm weight đẹp

Đánh giá một small registered grid λ, ví dụ 0/2,5/5/10/15% chỉ để discovery. Report cả regions tốt/xấu, uncertainty và feasibility. Nếu chọn λ tốt nhất từ grid, đánh giá nó trên future test scope; không publish max over OOS grid như out-of-sample recommendation.

Các deltas cần có: net return/CAGR theo same path basis, Sharpe/Sortino/Calmar, MaxDD/ADD/ES, costs/turnover, gross/net exposure, margin health, drawdown duration, capacity và actual rejection/liquidation. PF phải cùng trade/campaign definition; portfolio PF không bằng weighted average alpha PF.

## 24.8 Risk contribution: thêm một layer sau correlation

Với risk weights v và PSD covariance Σ:

\[
\sigma_P^2=v^\top\Sigma v,\qquad VC_i=v_i(\Sigma v)_i,\qquad
RC_i^\sigma=\frac{v_i(\Sigma v)_i}{\sigma_P}.
\]

Tổng VC bằng variance, tổng volatility contributions bằng volatility khi denominator hợp lệ. Hedge có contribution âm; không clip âm rồi claim sum reconcile. v là risk-model weights, không mặc định bằng score weighting theo allocated capital.

Phải phân biệt:

- **Marginal/component contribution:** đạo hàm/phân rã tại một allocation.
- **Incremental contribution:** metric(P with candidate) − metric(P without candidate) theo funding/reallocation rule.
- **Realized PnL attribution:** cashflow/position accounting thực tế.

Ba loại không giống nhau. Leave-one-out có thể hữu ích nhưng phải giữ rõ vốn bị rút khỏi alpha được đặt ở đâu. Shapley là option phân bổ theo coalition/value function, không cần đưa vào critical path và không là chân lý kinh tế duy nhất.

Expected-shortfall contribution có thể đo ở cùng tail set/model; empirical ties và tail counts phải được xử lý rõ. MaxDD là path-dependent và không mặc định có một additive Euler decomposition giống volatility.

## 24.9 Diversification và MPT: dùng làm công cụ, không làm máy chứng nhận

### 24.9.1 Covariance estimation

Baseline minh bạch là shrinkage covariance, ví dụ:

\[
\widehat\Sigma_\delta=(1-\delta)S+\delta F.
\]

Ledoit–Wolf là một estimator cụ thể; shrinkage giúp conditioning nhưng không sửa leakage, stale pricing hay tail dependence. [PA01]

Mọi estimator phải fit theo chronological training window, kiểm PSD/conditioning và sample support. Pairwise matrices từ lịch khác nhau không được lặng lẽ fed vào optimizer; nếu cần projection/imputation phải ghi estimator và distortion.

### 24.9.2 Allocator ladder đề xuất

1. Current/frozen baseline và cash-dilution control.
2. Equal-weight hoặc inverse-vol research comparator, constrained đúng scope.
3. Constrained minimum variance hoặc risk-budgeting.
4. Regularized mean–variance với expected-return uncertainty.
5. Tail-aware CVaR hoặc hierarchical allocation như challenger.

Không implement cả thư viện solver trong Rust engine. skfolio/Riskfolio là research references có thể hỗ trợ optional adapters; QuantBT validate target plans và thực thi economic rules. [PA04–PA05]

Một objective đề xuất:

\[
\max_w\quad \widehat\mu^\top w-\frac\gamma2 w^\top\widehat\Sigma w
-\eta\|w-w_{prev}\|_1-\kappa\|w\|_2^2
\]

với budget, long-only sleeve weights nếu đó là mandate, per-alpha/lineage/group caps, turnover, liquidity, venue/collateral concentration và margin constraints.

Penalty không có units mặc định: coefficients phải theo periodicity của returns và economic convention. L1 turnover proxy không tự là actual trading cost; engine fee/slippage vẫn là authority ở replay. Expected returns không được đơn giản lấy full-history optimized backtest mean rồi gọi forecast.

### 24.9.3 In-sample improvement không đủ

Nếu optimizer được thêm một candidate và weight zero vẫn feasible, feasible set mở rộng. Best in-sample objective có thể không tệ đi chỉ vì toán tối ưu, không phải candidate có edge thật.

Do đó phải so **cùng allocator** có/không candidate, cùng training budget/constraints, trên future chronological observations. Giữ incumbent-weight insertion test riêng để biết effect của candidate thay vì effect của việc reoptimize cả book.

### 24.9.4 Diversification metrics phải có limitations

Có thể thêm diversification ratio và effective eigen-dimension sau grouping. Nhưng DR cao, number-of-clusters cao hoặc HHI thấp không bảo đảm utility cao. Signed risk contributions không được đưa vào entropy/HHI vốn một cách máy móc. Splitting một alpha thành hai aliases không được cải thiện economic dossier.

## 24.10 Authoritative combined replay: phần analytics không thay thế được

Sau fast screen, chạy shortlist qua QuantBT với baseline/candidate plans:

```text
Independent sleeves, isolated capital
Shared account và netting policy
Shared liquidity/partial fills
Margin reservation/collateral
Funding/borrow/settlement
Completion và residual-risk
```

Không cộng nhiều equity curves đã mỗi curve dùng toàn bộ capital rồi gọi đó là một fund. Returns mixture chỉ đúng assumptions đã nêu; cùng account có netting/capacity/liquidation làm nonlinear.

Với reactive strategy, capital/position/fills thay đổi có thể làm **commands mới thay đổi**. Phải rerun strategy dưới shared-account state hoặc certify một exogenous-intent contract; replay captured old tape không đủ để chứng minh full policy nếu state phụ thuộc fills/equity.

Target/vectorized paths tiếp tục dùng khi đủ semantics; event/intrabar/package paths dùng cho stateful domain thật. Không bỏ protection/fees để tăng tốc. Financial kernel Rust vẫn là authority; diagnostics read-only không được tự sửa ledger.

## 24.11 Leakage, selection bias và robustness của portfolio decision

Thêm một layer chọn alpha/weights tạo một layer optimization mới trên research hiện tại.

Quy trình cần replay được:

```text
As-of date T
→ alpha versions và metadata đã đủ điều kiện tại T
→ train covariance/factor/allocator bằng history hợp lệ
→ freeze target weights/risk policies
→ chạy tiếp account phía sau
→ record portfolio OOS + candidate decisions
```

Các lỗi cần chặn:

- Full-sample tuned alpha curves được gọi clean OOS contribution.
- Candidate discovered hôm nay bị giả vờ available năm trước.
- Chọn alpha/weights bằng cùng OOS matrix rồi báo đó là holdout mới.
- Tune covariance window/MI estimator/cluster count/regime stress thresholds bằng test result.
- Remove failed/stale/delisted alphas khỏi historical pool mà không giữ lineage.
- Mỗi variant có khác execution assumptions nhưng gọi delta là diversification benefit.
- Full OOS volatility dùng để đặt risk-matched leverage rồi claim tradable.

Historical replay của newly researched alpha vẫn có ích nhưng ghi `RETROSPECTIVE_RESEARCH`; distinguish policy-causal as-of research from never-seen holdout. Mode 4 per-fold causal outputs là input thuận lợi, không tự làm portfolio selection layer causal. Mode 5 full-sample calibration path giữ claim của nó; không copy tên OOS từ dashboard sang.

### Robustness proposal

Dùng paired contiguous blocks của all-alpha return vectors để giữ cross-sectional common shocks. Nếu đánh giá allocator đã fit, bootstrap frozen outcome là uncertainty của outcome; muốn uncertainty của learning procedure cần refit trong resampling/nested process hoặc ghi giới hạn.

Report CI/uncertainty cho deltas, rank/weight stability, sensitivity với transaction costs/latency/risk budgets và behavior dưới holdout regimes. Thua ở một stress có thể hợp mandate hoặc không; quyết định theo predeclared objective/risk constraints, không chọn metric đẹp nhất hậu nghiệm.

Không cần một metric duy nhất chứng minh mọi mặt tốt hơn. Primary hypothesis và risk non-inferiority constraints phải được ghi trước confirmatory use. Multi-candidate comparisons và toàn bộ tried recipes được lưu; không chỉ giữ candidate cuối.

## 24.12 Dossier output và workflow UI/CLI đề xuất

### A. Summary card

```text
Candidate + pool + portfolio versions
Evidence role / comparable window / confidence/support
Standalone quality và raw score (nếu đủ inputs)
Closest existing alpha/lineage clusters
Portfolio dependence thường kỳ và downside
Marginal gain/loss theo allocation/funding scenario
Capacity/margin/execution warnings
Verdict với mandate và next action
```

### B. Tables/artifacts bắt buộc

| Artifact | Nội dung |
|---|---|
| `pool_snapshot.json` | Alpha versions, selection cutoffs, existing allocations, inclusion/exclusion reasons |
| `comparison_manifest.json` | Currency/calendar/returns/cost/data roles, recipe versions và hashes |
| `alignment_report.json` | Coverage/missing/stale/overlap và covariance sample policy |
| `return_panel.parquet` | Net aligned returns và validity masks |
| `dependence_matrices` | Pearson/Spearman/MI nếu đủ support, mỗi cell có sample/window/estimator |
| `tail_factor_diagnostics` | Tail co-loss, stress panels, factor/replication và behavior overlap |
| `marginal_allocation_surface` | P0/Pcash/Padd/replacement + deltas + eligibility |
| `allocation_plan` | Train-only estimates, constraints, weights, solver status và actual budget |
| `combined_replay` | Authoritative account/order/fill/margin/cashflow/equity traces |
| `contribution_report.md/json` | Kết luận, limitations, evidence links, tests và next evidence cần có |

Chart đề xuất: returns-correlation heatmap có N overlay; rolling candidate-vs-book correlation; baseline-stress candidate outcomes; risk-contribution bars; common-cohort P0/Pcash/Padd equity/drawdown; allocation–utility surface; exposure/capacity overlaps; optional clustering có lineage labels. Không làm chart đẹp bằng cách xóa periods thiếu/sai mà không báo.

### C. Verdicts có phạm vi, không auto approval

`INCOMPARABLE_DATA`, `INSUFFICIENT_EVIDENCE`, `REDUNDANT_WITHIN_SCOPE`, `ADDITIVE_WITHIN_SCOPE`, `TAIL_DIVERSIFIER_WITH_COST`, `CONDITIONAL_CONTRIBUTOR`, `DETRIMENTAL_UNDER_TESTED_POLICY`, `EXECUTION_BLOCKED`.

Một alpha có thể là additive ở portfolio A và redundant ở portfolio B. Verdict luôn có baseline identity và size range. Không dùng score để tự cấp Live, tự thêm budget, tự hedge hoặc chặn close/reduce-risk đã được phép.

## 24.13 Tương thích với scoring/portal contracts đã duyệt

Theo `SCORE_REGIME_SPECIFICATION_v1.1_FINAL_VI.md` được truy xuất trong lượt nghiên cứu:

- Raw alpha score, allocation-weighted AlphaScore và PortfolioScore là các views khác nhau.
- PortfolioScore được tính từ portfolio NAV/return path; không là trung bình Sharpe hoặc average raw alpha scores.
- Correlation, MI, HHI, concentration, risk contribution và Regime Fit là diagnostics riêng, không âm thầm trừ/nhân vào PortfolioScore.
- Risk-model weights phải phân biệt allocation score weights; hedges có signed contributions âm.
- Actual và virtual accounts không được cộng nominal capital chung; continuity và source lineage phải rõ.

Issue #72 không thay những công thức score đã duyệt. Một composite `PortfolioFitScore` mới nếu thật sự muốn phải là proposal khác, có formula version và validation riêng; V1 ưu tiên dossier vector/deltas với uncertainty thay vì một điểm 0–100 không giải thích được.

## 24.14 Tận dụng frameworks khác: dùng đúng phần mạnh của mỗi bên

| Framework/reference | Insight dùng được | Không suy ra |
|---|---|---|
| NautilusTrader | Portfolio/account MTM, currency-aware valuation, snapshots/position vs portfolio returns | Có sẵn mọi audit candidate-in-portfolio hoặc OKX PM parity |
| LEAN/QuantConnect | Alpha insight → portfolio targets → execution; có independent construction models | Default construction biết attribution giữa mọi alpha version trên cùng symbol |
| vectorbt | Return arrays, grouped statistics và shared-cash simulation contracts | Cộng standalone curves luôn tương đương shared execution |
| skfolio | Train/test allocation estimators, covariance/risk models, costs/constraints, multiple risk measures | Optimizer output là deployable evidence không cần engine replay |
| Riskfolio-Lib | Risk contributions, risk budgeting, hierarchical/risk-factor constraints | HRP/CVaR mặc định thắng MPT hoặc không thể overfit |

Sources [PA04–PA08]. Đây là capability/documentation comparison, chưa phải apples-to-apples runtime benchmark. Pin versions trước integration; không tự nâng dependency theo docs `latest`.

## 24.15 Kiểm chứng cần có trước khi promote Issue #72

Các tests dưới đây là **proposed requirements**, không phải QuantBT tests đã chạy trong lượt này:

| ID | Fixture / assertion |
|---|---|
| I72-01 | Same return path, khác initial capital: dependence đúng; dollar risk attribution phản ánh scale đúng |
| I72-02 | External deposit không tạo return/alpha correlation giả; timing flow phải đúng |
| I72-03 | Flat valid day khác missing/before-inception; constant series có corr undefined |
| I72-04 | Clone alpha hoặc split vốn giữa aliases không làm economic portfolio tốt hơn |
| I72-05 | Perfect negative hedge: MI cao nhưng signed dependency/risk contribution đúng |
| I72-06 | Low linear correlation nhưng joint-tail loss: downside warning vẫn xuất hiện |
| I72-07 | Pairwise overlap matrix không PSD bị reject/estimate lại có provenance |
| I72-08 | Changing future data không đổi past weights/selection trong causal allocator |
| I72-09 | Candidate được discovery sau T không xuất hiện trong as-of pool tại T |
| I72-10 | Raw full-sample optimized curves không tự thành OOS evidence |
| I72-11 | Pcash dilution control được chạy; giảm risk không tự nhận là alpha contribution |
| I72-12 | Weight-grid winner chọn trong development, không cùng confirmation |
| I72-13 | In-sample expanded optimizer universe không được dùng làm test edge |
| I72-14 | Risk contributions reconcile, hedge âm không bị clip |
| I72-15 | No losing trades/PF denominator zero và no-variance Sharpe có status đúng |
| I72-16 | Shared-account replay khác sleeve sum do margin/liquidity: không che divergence |
| I72-17 | Reactive commands phụ thuộc fills/equity được rerun, không chỉ static replay tape |
| I72-18 | Same signals venue/netting khác nhau có cost/risk differences được attribution |
| I72-19 | Portfolio worst days/time-under-water includes open MTM, không chỉ closed PnL |
| I72-20 | GIỚI HẠN score: diagnostics không thay QBTS/PortfolioScore hoặc auto deploy |
| I72-21 | Cached matrix invalid khi alpha/economic/data/return contracts thay đổi |
| I72-22 | Dossier rebuild từ artifacts, row counts/hashes/validity và plot sources reconcile |

Golden tests bổ sung cho issue68–71 được nêu trong mục2. Chúng là additions vào 80 scenario catalogue của V1, không thay hoặc tự đánh dấu catalogue cũ pass.

## 24.16 Hiệu năng và triển khai theo mức evidence — Q121-13/14/15

- Tận dụng net-return/equity/exposure artifacts đã được engine sinh. Không re-backtest toàn alpha pool để vẽ correlation matrix.
- Cache canonical return panel theo versions; khi thêm một candidate, tính hàng/cột mới và affected aggregates.
- Fast dependence/marginal grid trên arrays; không tạo dict per bar/trial.
- MI/factor estimation/complex solver chạy offline ở research layer; chỉ chạy khi support/budget đủ.
- Joint replay dành cho shortlist/frozen scenarios và nonlinear contracts; batch shared market qua runtime đã có.
- Lưu every candidate/decision nhỏ gọn; heavy order/audit paths giữ theo retention có kiểm soát, không xóa evidence selection.
- Optional multi-portfolio evaluation reuse candidate result nhưng mọi verdict có baseline identity riêng.
- Scope release đầu nên có mandatory core: evidence alignment, Pearson/Spearman, downside panels, marginal insertion+cash control, constraints, actual replay/limitations, dossier. MI/risk budgeting/MPT challengers ở cùng roadmap nhưng không được có label capability chỉ từ tên enum.

---

## 24.17 Toán minh họa đã kiểm trong lượt cập nhật này

Các phép sau đã chạy bằng arithmetic riêng, **không có portfolio data của người dùng, không import/run QuantBT**:

1. Hai-sleeve moment example ở24.7.3: same candidate SR nhưng correlation0 và0,95 làm incremental Sharpe trái dấu.
2. Binary MI: I(X;X)=I(X;−X)=ln2; dependence không cho hedge direction.
3. Common-factor hedge trên path 100→90→110→100: long1/short1 có price PnL0 trên từng common observation; independent low/high bound cho−20, nên không thể gán nó thành realized common-path state.
4. Funding với quantity và reference price cố định: ba event cashflows cộng bằng aggregate tương đương. Phép thử này **không** cho phép aggregate khi entitlement/notional thay đổi.

Kết quả đầy đủ được nhúng ở Chương25. Không gọi đây là market evidence hoặc issue fixes.


---

<a id="chapter-25"></a>
# 25. Nguồn bổ sung, provenance và export issue nguyên gốc

## 25.1 Research inputs của bản cập nhật

- **ISS01:** `Pasted text(20261104-084740).txt`, exact SHA-256 `f10e878c9db2a66bec945f66686fcaac920bb21a83e13c045fb5057686eccc3b`. Năm open items; bốn bodies có nội dung; #72 chỉ có title. Đây là user-export evidence, không current-source verification.
- **SCORE01:** `SCORE_REGIME_SPECIFICATION_v1.1_FINAL_VI.md`, Library file `file_00000000b9488243b2cbbd2ecadbcb28`, sections1.2 và7.2–7.4 được retrieval. Giữ separation raw score, allocation-weighted alpha score, portfolio NAV score và diagnostics; không claim review toàn file scoring trong lượt này.
- **DOC01:** Draft V1 source file được giữ nguyên; SHA-256 `0c0a594a3549713b7606f1981a10c16180f63eca33abb40a1a19c208caf90cd5`.

## 25.2 External primary/research sources đọc cho Issue #72

Ngày retrieval: 04/11/2026. URLs `stable/latest` là documentation tại retrieval, không thay dependency lock/version pin. Phần lớn thiết kế Chương24 là proposal của bản draft, không phải sao chép một framework hoặc bảo đảm market efficacy.

| ID | Nguồn | Sử dụng |
|---|---|---|
| PA01 | `https://scikit-learn.org/stable/modules/generated/sklearn.covariance.LedoitWolf.html` | Shrinkage covariance và conditioning, không guarantee portfolio performance |
| PA02 | `https://scikit-learn.org/stable/modules/generated/sklearn.feature_selection.mutual_info_regression.html` | Nonnegative MI, estimator controls, continuous/discrete caveats |
| PA03 | `https://pandas.pydata.org/docs/user_guide/window` | Pairwise missingness/covariance có thể không PSD |
| PA04 | `https://skfolio.org/user_guide/optimization.html` | Estimator fit/predict, naive comparators, constraints/transaction costs/risk measures |
| PA04b | `https://skfolio.org/user_guide/distance.html` | Dependence/distance estimators gồm MI; không thay covariance |
| PA05 | `https://riskfolio-lib.readthedocs.io/en/latest/index.html` | Risk contributions, risk budgeting, factors/hierarchical và tail-risk research surface |
| PA06 | `https://www.quantconnect.com/docs/v2/writing-algorithms/algorithm-framework/portfolio-construction/key-concepts` | Alpha insight → targets → execution separation |
| PA06b | `https://www.quantconnect.com/docs/v2/writing-algorithms/algorithm-framework/portfolio-construction/supported-models` | MVO/Black–Litterman/risk-parity implementations as references |
| PA07 | `https://vectorbt.dev/api/portfolio/base/` | Grouped portfolios/returns/cash-sharing interfaces |
| PA08 | `https://nautilustrader.io/docs/latest/concepts/portfolio/` | MTM/account snapshots/currency and valuation flags |
| PA08b | `https://nautilustrader.io/docs/latest/concepts/reports/` | Report layer từ cached order/fill/position/account facts |
| PA09 | `https://rpc.cfainstitute.org/research/financial-analysts-journal/2018/faj-v74-n3-3` | When Diversification Fails, tail-correlation motivation; không thay backtest riêng |

Không benchmark runtime hoặc chứng nhận feature parity giữa QuantBT và các libraries này. Không có dữ liệu thật về portfolio/alpha pool hiện tại được cung cấp cho lượt tính toán này.

## 25.3 Toy calculations đã thực hiện

JSON sau ghi đúng phép arithmetic chạy trong lượt cập nhật. Không có strategy run, raw market replay hoặc native engine tests:

```json
{
  "status": "ANALYTIC_TOY_ONLY_NOT_MARKET_BACKTEST",
  "zero_risk_free_rate": true,
  "two_sleeve_fixed_weight_examples": [
    {
      "candidate_correlation": 0.0,
      "baseline_mean": 0.12,
      "baseline_vol": 0.15,
      "baseline_sr": 0.8,
      "candidate_mean": 0.08,
      "candidate_vol": 0.12,
      "candidate_sr": 0.6666666666666667,
      "weight": 0.1,
      "portfolio_mean": 0.11599999999999999,
      "portfolio_vol": 0.13553228397691822,
      "portfolio_sr": 0.855884639410012,
      "delta_sharpe": 0.05588463941001198
    },
    {
      "candidate_correlation": 0.95,
      "baseline_mean": 0.12,
      "baseline_vol": 0.15,
      "baseline_sr": 0.8,
      "candidate_mean": 0.08,
      "candidate_vol": 0.12,
      "candidate_sr": 0.6666666666666667,
      "weight": 0.1,
      "portfolio_mean": 0.11599999999999999,
      "portfolio_vol": 0.14644794296950708,
      "portfolio_sr": 0.7920903335880459,
      "delta_sharpe": -0.00790966641195412
    }
  ],
  "binary_mutual_information": {
    "I_X_X_nats": 0.6931471805599453,
    "I_X_minus_X_nats": 0.6931471805599453,
    "note": "MI does not encode hedge direction; exact discrete example"
  },
  "joint_vs_independent_extrema": {
    "common_price_path": [
      100.0,
      90.0,
      110.0,
      100.0
    ],
    "actual_common_path_price_pnl": [
      0.0,
      0.0,
      0.0,
      0.0
    ],
    "independent_orthant_bound": -20
  },
  "funding_constant_exposure_example": {
    "q": -1.0,
    "reference_price": 100.0,
    "event_rates": [
      0.001,
      0.002,
      -0.001
    ],
    "cashflows": [
      0.1,
      0.2,
      -0.1
    ],
    "total_cashflow": 0.2
  }
}
```

## 25.4 Issue export nguyên gốc

Giữ nguyên nội dung/terminology của nguồn; analysis và proposed corrections ở mục2 không được làm mất reported assertion. Export chứa private local file references của người báo: không truy cập được qua file đó trong lượt này và không dùng như chứng cứ implementation đã đọc.

```json
[
  {
    "number": 72,
    "title": "feat: Thêm Correlation, MI, MPT vào diagnostics or Portfolio Management riêng.",
    "body": null,
    "url": "https://github.com/BobbyAxerol/quantbt/issues/72",
    "state": "open",
    "labels": [
      "enhancement"
    ],
    "comments": 0,
    "createdAt": "23 hours ago",
    "updatedAt": "23 hours ago"
  },
  {
    "number": 71,
    "title": "bug: Unhedge rebase delta leakage and Independent-leg intrabar high low wick Liquidation Trap",
    "body": "When backtesting a leveraged Liquid Staking + Perpetual Swap arbitrage inside `QuantBT`, two subtle engine-level mechanics must be calibrated:\n\n### Pitfall 1: Unhedged Rebase Delta Leakage in `QuantBTEndpoint.arbitrage(freeze_on_entry=True)`\n- If a researcher feeds an adjusted price series $P_{\\text{adj}, t} = P_{\\text{ETH}, t} \\cdot R_{\\text{LST/ETH}, t} \\cdot \\prod_{s=1}^{t} (1 + \\text{APY}_s / 365.25)$ into `QuantBTEndpoint.arbitrage` with `freeze_on_entry=True`, QuantBT locks the initial token counts $Q_{\\text{LST}, 0} = Q_{\\text{Perp}, 0}$ at Day 0.\n- Over 3.28 years, $\\prod (1 + \\text{APY}_s / 365.25)$ grows to $\\approx 1.115$ (`+11.5%` more `stETH` tokens than Short `ETH` contracts). During ETH bull runs, this `+11.5%` unhedged Long ETH delta inflates backtest profits artificially; during ETH crashes (`-12.5%` daily drops), it causes severe directional drawdowns.\n- **Our Fix**: [`PureDeltaNeutralCashSweepEngine`](file:///root/bobby/pool_alpha/Arbops/stakearb_alpha/stakearb_3x_engine.py#L204-L256) sweeps accrued staking rewards daily at `00:00 UTC` into the `funding_rate` channel of `PortfolioBacktestEngine`, keeping `Long_LST_Notional == Short_Perp_Notional` every single day (`Price_Delta_PnL = $0.00`).\n\n### Pitfall 2: Independent-Leg Intrabar High-Low Wick Liquidation Trap (`_engine_portfolio` lines 757–767)\n- Inside `quantbt/core/engine.py` (`_engine_portfolio`), intrabar liquidation is checked at each bar `i` via:\n  ```python\n  worst_p = lows[i, s] if p > 0.0 else highs[i, s]\n  worst_equity += p * (worst_p - closes[i, s]) * contract_sizes[s]\n  ```\n- If fed raw USD prices for `STETH_SPOT` (Long, $p > 0$) and `ETH_USDT_SWAP` (Short, $p < 0$), QuantBT evaluates `worst_equity` under the impossible assumption that **Long `STETH_SPOT` crashes to the daily ETH `Low` AT THE EXACT SAME MILLISECOND that Short `ETH_USDT_SWAP` spikes to the daily ETH `High`**!\n- On a volatile day where ETH has a `10%` daily High-Low range, QuantBT invents a fictitious `-10%` spread decoupling (`5.0x * -10% = -50%` instant equity loss + `25%` MMR $\\implies$ **False Intrabar Liquidation at 5.0x**).",
    "url": "https://github.com/BobbyAxerol/quantbt/issues/71",
    "state": "open",
    "labels": [
      "bug"
    ],
    "comments": 0,
    "createdAt": "4 days ago",
    "updatedAt": "4 days ago"
  },
  {
    "number": 70,
    "title": "feat: Hoàn thiện TriangularArbSpec to executable",
    "body": "\"TriangularArbSpec is schema-validated but intentionally not executable through the generic package route because it requires specialized account, sequence, latency...\"\nNghĩa là BasisArbitrageSpec hiện tại chỉ hỗ trợ gói lệnh 2 chân (Pair Package), chưa cho phép execute đồng thời 3 chân trong cùng 1 atomic order.",
    "url": "https://github.com/BobbyAxerol/quantbt/issues/70",
    "state": "open",
    "labels": [
      "enhancement"
    ],
    "comments": 0,
    "createdAt": "8 days ago",
    "updatedAt": "8 days ago"
  },
  {
    "number": 69,
    "title": "feat: spot margin cho 2 chân Spot trong TriArbPakage, Arb",
    "body": "Trong quantbt 1.2.0, chân spot được khai báo là ContractType.LINEAR. Engine xử lý nó như một hợp đồng phái sinh ký quỹ đòn bẩy không có funding (Zero-funding derivative), hoàn toàn chưa tự động khấu trừ lãi vay Margin hàng ngày (Borrow Interest)!",
    "url": "https://github.com/BobbyAxerol/quantbt/issues/69",
    "state": "open",
    "labels": [
      "enhancement"
    ],
    "comments": 0,
    "createdAt": "8 days ago",
    "updatedAt": "8 days ago"
  },
  {
    "number": 68,
    "title": "bug: Lỗi Triệt  tiêu Funding trên dữ liệu Funding và Nhầm lần chuỗi định danh Symbols",
    "body": "1: Lỗi \"Triệt tiêu Funding\" trên dữ liệu Daily (1D)\nBản chất lỗi trong QuantBT gốc: Trong quantbt.core.preprocessor.make_funding_mask, hàm này mặc định phát hiện thời điểm trả funding bằng cách tìm bước chuyển giờ qua các mốc 00:00, 08:00, 16:00. Trên dữ liệu nến Daily (1D), tất cả các thanh nến đều có timestamp cố định dạng YYYY-MM-DD 00:00:00. Khi đó, hàm gốc trả về toàn bộ False!\nHậu quả: Nếu chạy trực tiếp QuantBTEndpoint.arbitrage trên nến ngày mà không có monkey-patch, toàn bộ lợi nhuận/chi phí Funding sẽ biến mất hoàn toàn ($0.0$), làm sai lệch nghiêm trọng kết quả chiến lược Cash & Carry!\nHiện trạng trong hệ thống chúng ta: Đã được xử lý triệt để trong \n\nbacktest_wrapper.py\n nhờ patch patched_make_funding_mask.\n\n2: Nhầm lẫn chuỗi định danh Symbol (symbol matching)\nTrong \n\nnative_vectorized.py\n(dòng 1103)\n: Engine dùng leg.symbol để lookup rate trong dictionary funding_rate.\nCạm bẫy: Nếu spec.legs đặt tên là \"perpetual\" nhưng dictionary funding rate lại để key là \"perp\" (hoặc ngược lại), QuantBT sẽ gán funding rate của chân đó về 0.0 một cách âm thầm (silent failure) mà không hề raise cảnh báo hay exception nào!",
    "url": "https://github.com/BobbyAxerol/quantbt/issues/68",
    "state": "open",
    "labels": [
      "bug"
    ],
    "comments": 0,
    "createdAt": "9 days ago",
    "updatedAt": "9 days ago"
  },
  {
    "number": 41,
    "title": "bug: Portfolio engine with long short mode and risk parity mode bug",
    "body": "## Summary\nCalculated in fee and slippage in portfolio no more right, esitmate just not enough\n\nWhat happened?\nlong short mode and risk parity mode accounting and execute were not right in domain logic\n\n## Reproduction\n\nSửa canonical delta_qty và turnover reversal.\n\nThêm slippage accounting.\n\nSửa post-cost buying-power gate.\n\nThêm accounting reconciliation tests.\n\nBỏ Risk Parity bfill.\n\nThêm valid/tradable/stale masks.\n\nThống nhất market_neutral.\n\nChuẩn hóa fee convention.\n\nTách prepared portfolio cache.\n\nTối ưu Numba, sparse rebalance và minimal reports.\n\nBenchmark và parity certification.\n\nMinimal code or notebook cell:\n\n```python\n\n```\n\n## Environment\n\n- QuantBT commit:\n- Python version:\n- OS:\n- Optional backend, if any:\n\n## Backtest Configuration\n\n- endpoint/backend:\n- symbol/timeframe/date range:\n- sizing mode:\n- `use_pyramiding`:\n- initial capital:\n- leverage:\n- fee/slippage/funding:\n- margin/liquidation settings:\n\n## Expected Result\n\nWhat should happen?\n\n## Actual Result\n\nWhat happened instead?\n\n## First Divergence\n\nIf comparing engines, provide the first timestamp where equity, position, fill,\ncash, or fee differs.",
    "url": "https://github.com/BobbyAxerol/quantbt/issues/41",
    "state": "closed",
    "labels": [
      "bug"
    ],
    "comments": 1,
    "createdAt": "30 July 2026",
    "updatedAt": "30 July 2026"
  },
  {
    "number": 30,
    "title": "feat: Upgrade Native Event Lifecycle Engine",
    "body": "# Feature Request: Native Event Lifecycle Engine\n\n## 1. Mục tiêu\n\nNâng cấp backend `native_event` từ một **static market/limit order replay engine** thành một **deterministic order-lifecycle engine trên dữ liệu OHLC**, đủ khả năng phục vụ:\n\n* Grid và dynamic grid.\n* DCA/ladder.\n* Bracket entry + TP/SL.\n* Scale-in, scale-out.\n* Parent–child orders.\n* OCO.\n* Cancel, replace và amend.\n* Reduce-only exits.\n* Multi-leg structured strategies.\n* Arbitrage/package execution.\n* Validation song song với Nautilus.\n\nPhạm vi nâng cấp chỉ nằm trong:\n\n```text\nquantbt.core.orders\nquantbt.core.order_compiler\nquantbt.core.event\nquantbt.backends.native_event\nquantbt.adapters.nautilus\n```\n\nKhông đưa fill simulation, PnL hoặc position accounting trở lại strategy.\n\n---\n\n## 2. Baseline hiện tại\n\n`OrderIntent` hiện đã có các field như:\n\n```python\ntrigger_price\nreduce_only\norder_id\ntag\nmetadata\n```\n\nnhưng native compiler mới truyền xuống kernel các trường:\n\n```text\nbar\nsymbol\nside\norder_type\nqty\nprice\ntime_in_force\n```\n\nvà mới compile `MARKET` cùng `LIMIT`.\n\nNative event kernel hiện:\n\n* Nhận danh sách order tĩnh.\n* Kích hoạt order theo timestamp.\n* Giữ limit GTC trong pending array.\n* Fill market tại close kèm slippage.\n* Fill limit khi OHLC chạm giá.\n* Thực hiện margin, fee, funding, liquidation và position accounting.\n* Chưa có active-order registry theo `order_id`.\n* Chưa có cancel/replace, reduce-only enforcement, parent activation hoặc OCO lifecycle.\n\nKiến trúc array compiler và Numba kernel hiện tại nên được giữ lại và mở rộng, không thay bằng Python event loop.\n\n---\n\n## 3. Canonical lifecycle command\n\nBổ sung một contract mới, tách biệt với `OrderIntent`:\n\n```python\n@dataclass(frozen=True)\nclass OrderCommand:\n    timestamp: object\n    action: OrderAction\n    order_id: str\n    symbol: str | None = None\n    side: OrderSide | None = None\n    order_type: OrderType | None = None\n    qty: float | None = None\n    price: float | None = None\n    trigger_price: float | None = None\n    tif: TimeInForce = TimeInForce.GTC\n    expires_at: object | None = None\n    reduce_only: bool = False\n    post_only: bool = False\n    parent_order_id: str | None = None\n    activate_on_parent_fill: bool = False\n    oco_group_id: str | None = None\n    bracket_id: str | None = None\n    tag: str | None = None\n    metadata: dict = field(default_factory=dict)\n```\n\nCác action tối thiểu: `PLACE`, `CANCEL`, `REPLACE`, `AMEND_QTY`, `AMEND_PRICE`, `CANCEL_ALL`. `OrderIntent` cũ tiếp tục được hỗ trợ như shorthand của `OrderCommand(action=PLACE, ...)`.\n\n## 4. Active order registry\n\nNative kernel v2 cần registry bằng contiguous arrays cho order ID, status, symbol, side, order type, quantities, prices, TIF, expiry, reduce-only, parent/OCO IDs, activation state và submission sequence. Các trạng thái chuẩn gồm `CREATED`, `INACTIVE_CHILD`, `ACTIVE`, `PARTIALLY_FILLED`, `FILLED`, `CANCELED`, `EXPIRED`, `REJECTED` và `REPLACED`. Không dùng Python dictionary trong Numba loop; compiler map các ID sang integer code.\n\n## 5. Lifecycle semantics bắt buộc\n\n- **Cancel:** hủy active hoặc inactive order; không ảnh hưởng terminal order; trả reason code nếu không tồn tại hoặc terminal.\n- **Replace:** hủy order cũ, tạo order mới, giữ sequencing ổn định và không làm sống lại quantity đã fill.\n- **Reduce-only:** clip fill theo vị thế hiện tại, không đảo chiều; có reason code nếu bị clip hoặc không còn quantity để giảm.\n- **Parent–child:** child bắt đầu `INACTIVE_CHILD`, kích hoạt khi parent có fill; hỗ trợ `ON_FIRST_FILL`/`ON_FULL_FILL` và nhiều cách tính quantity từ parent.\n- **OCO:** khi một order fill thì hủy sibling trong cùng nhóm; bracket gồm parent entry và TP/SL children.\n- **TIF:** hỗ trợ GTC, IOC, FOK và GTD; mô tả rõ semantics dưới giả định full-fill OHLC.\n\n## 6. Order types\n\nTối thiểu hỗ trợ `MARKET`, `LIMIT`, `STOP_MARKET`, `STOP_LIMIT`; có thể mở rộng `TRAILING_STOP`, `MARKET_IF_TOUCHED`, `LIMIT_IF_TOUCHED`. Tách điều kiện trigger, activation và fill.\n\n## 7. Deterministic intrabar policy\n\nCần có các policy `CONSERVATIVE`, `OPTIMISTIC`, `OPEN_HIGH_LOW_CLOSE`, `OPEN_LOW_HIGH_CLOSE`, `AUTO_BY_CANDLE`. Thứ tự event trong một bar: expire/cancel, replace/amend, activate, evaluate trigger, fill, activate children, apply OCO cancellation, update position/margin/equity, emit records. Ordering ổn định theo bar, command priority và submission sequence.\n\n## 8. Fill model\n\nGiữ mặc định market fill tại close ± slippage; buy limit khi low chạm giá, sell limit khi high chạm giá; full fill tại order price. Tách policy để hỗ trợ gap improvement, volume-capped và custom fill. Data model cần remaining quantity, cumulative fill quantity và average fill price.\n\n## 9. Structured strategy compatibility\n\nGrid, DCA, bracket, basket, arbitrage package và options structures nên compile về cùng `OrderCommand[]`. Dynamic grid cần hỗ trợ place/replace, child exits, OCO TP/SL, cancel pending orders khi regime đổi và market reduce-only close. DCA có thể giữ specialized kernel nhưng cần parity tests.\n\n## 10. Performance architecture\n\n- Tiếp tục dùng contiguous NumPy arrays/Structure of Arrays; không đưa dataclass/dict vào Numba kernel.\n- Tách `prepare_market_arrays(...)`, `compile_order_commands(...)`, `run_compiled(...)`; tái sử dụng market arrays cho Optuna, WFO, Monte Carlo và parameter sweep.\n- Preallocate order slots, free-slot stack, event và fill output arrays.\n- Chỉ emit order events khi có transition; positions/equity vẫn theo bar.\n- Có `FAST` và `STRICT` execution modes.\n- Tránh quét toàn bộ active orders khi không cần; có thể dùng danh sách theo symbol, partition theo side, index theo giá và trigger queues.\n\n## 11. Result contract\n\nBổ sung `order_events`, `fills`, snapshot `active_orders` và metadata gồm intrabar/fill policy, engine version, compiled signature và các counters rejected/canceled/expired/partial-fill.\n\n## 12. Nautilus adapter validation\n\nNative và Nautilus dùng chung canonical `OrderCommand[]` plan, có compiler riêng cho từng backend. Cần kiểm thử market entry/close, GTC limit, cancel, replace, partial parent fill, child activation, TP/SL OCO, reduce-only, grid levels, regime switch, close-and-reverse, GTD expiry, insufficient margin và liquidation khi còn children. So sánh terminal status, fill count/quantity, positions, realized PnL, fees, final equity và drawdown.\n\n## 13. Backward compatibility\n\nGiữ API `QuantBTEndpoint.orders(backend=\"native_event\", orders=list[OrderIntent])`; internally chuyển `OrderIntent` thành `PLACE OrderCommand`. Có thể giữ `engine_version=\"v1\" | \"v2\"`; test v1 phải tiếp tục pass ở compatibility mode.\n\n## 14. Acceptance criteria\n\nHoàn thành khi có cancel/replace, reduce-only, stop-market/stop-limit, parent activation, OCO, GTD, sequencing deterministic, không tích lũy stale orders, grid/DCA/bracket dùng chung lifecycle protocol, FAST đủ hiệu năng, prepared arrays tái sử dụng, parity suite với Nautilus và accounting reconciliation đạt 100% trong deterministic fixtures.\n\n## 15. Non-goals của phase đầu\n\nChưa mô phỏng queue position, tick-by-tick matching, order book depth, network latency, maker queue priority, hidden/iceberg orders hoặc realistic market impact. Đây là deterministic OHLC lifecycle engine hiệu năng cao, không phải full exchange simulator.",
    "url": "https://github.com/BobbyAxerol/quantbt/issues/30",
    "state": "closed",
    "labels": [
      "enhancement"
    ],
    "comments": 0,
    "createdAt": "25 July 2026",
    "updatedAt": "26 July 2026"
  }
]
```

## 25.5 Kết luận lịch sử của bản cập nhật V1.1

- Đã bổ sung đủ năm issue mở **trong export** vào research scope; #68–#71 có issue-specific contracts và fixtures, #72 có proposal đầy đủ về alpha–portfolio contribution.
- #30/#41 giữ vai trò historical regression context, không tự reopen.
- Không xem workaround reward→funding, three-leg atomicity, fixed-units hedge hay independent-extrema liquidation là những lời giải generic chưa qua kiểm chứng.
- Không hardcode BETH, ETH, BTC hoặc symbol nào trong generic engine. Example symbols chỉ minh họa; tests phải đổi identities được.
- Alpha Contribution Audit là research/read-model capability; không thêm một PnL engine và không sửa score/manager approvals.
- Phần này lưu historical intake V1.1; V1.3 đã phân phase tại Chương33. Vẫn chưa sửa repo, reproduce HEAD, đóng issue hay đưa ra allocation recommendation thực.

---

<a id="chapter-26"></a>
# 26. Contracts và endpoint dùng chung: alpha archives, log returns và research–execution comparison

**Trạng thái:** `DESIGN_CONTRACT / ENDPOINT_NAMES_PROVISIONAL / ASSIGNED_Q121_13_14`. Đây là đặc tả nghiên cứu để bổ sung #72, không phải công bố public API đã implement. Tên cuối phải map vào API/registry hiện có; không tạo façade thứ hai nếu QuantBT đã có extension point tương đương.

## 26.1 Quyết định mới và phạm vi

Người dùng yêu cầu một capability có thể gọi trực tiếp từ notebook/script, đọc thư mục alpha archives hoặc nhận data trong bộ nhớ; portal sau này sử dụng cùng contracts từ mounted volumes. Capability phải làm được cả research/backtest và đối chiếu với paper/sandbox/live. Không hardcode database, user roles, URL, portfolio naming hay cây thư mục riêng của portal.

**Đích kiến trúc:** cùng một `AnalysisRequest`, cùng input snapshots và cùng numerical contract phải cho cùng numerical result dù được gọi từ notebook, CLI hoặc portal worker. Portal chỉ làm authentication, orchestration, tenancy, job queue và presentation. QuantBT giữ validation, normalization, diagnostics và replay authority.

Các nghĩa vụ mới:

1. Một run phải định danh đúng alpha family, immutable strategy version, params hoặc parameter schedule, data và economic contract; `run_id` một mình không luôn đủ để resolve giữa nhiều kho.
2. Archive discovery chỉ đọc metadata/artifacts, không import/execute alpha code để xem equity.
3. Return normalization tạo cả simple và log views; không làm mất actual PnL, exposure, cost và allocation evidence.
4. Có comparability report trước correlation hoặc allocation; đủ data để vẽ một chart không có nghĩa đủ data để kết luận capital contribution.
5. Research và execution stages có thể được **đối chiếu**, không được trộn lẫn provenance hoặc tự ghép track record.
6. Replay proposal là output riêng. Read-only analysis không được đặt lệnh, đổi portfolio allocation, cấp budget hoặc tự chạy account production.
7. Lưu mọi inclusion/exclusion/normalization decision để agent và manager kiểm lại được.

Phần collector historical, symbol download jobs và lịch backfill được tách hoàn toàn sang `QUANTBT_HISTORICAL_DATA_REQUIREMENTS_ARB_EXECUTION_V1_VI.md`. Main draft chỉ định nghĩa data contracts mà engine và analyzer tiêu thụ.

## 26.2 Log return: canonical dependence view, không là phép xóa mọi khác biệt

### 26.2.1 Công thức và mục tiêu sử dụng

Với unit NAV hoặc equity đã xử lý external cashflows đúng contract, gọi gross return của interval là `G_t > 0`:

\[
r_t = G_t-1,\qquad \ell_t=\log G_t=\log(1+r_t).
\]

Nếu không có external flows và economic equity dương:

\[
G_t=\frac{E_t}{E_{t-1}},\qquad \ell_t=\log E_t-\log E_{t-1}.
\]

**Mặc định đề xuất cho #72:** Pearson, rolling correlation và dependence diagnostics chính dùng `NET_MTM_TWR_LOG` khi inputs đủ điều kiện. Cùng report vẫn lưu và có thể tính simple-return diagnostics. Không thay definition Sharpe/PF/PortfolioScore hiện tại chỉ vì log return được dùng cho correlation.

Log returns cộng được **theo thời gian**:

\[
\ell_{[a,b]}=\sum_{t=a}^b\ell_t,\qquad
R_{[a,b]}=\exp\left(\sum_t\ell_t\right)-1.
\]

Điều này chỉ hợp lệ khi intervals nối đúng, không overlap, cùng return basis và không có gaps bị che. Không cộng một daily log return với các intraday returns đã nằm trong ngày đó.

### 26.2.2 Thứ log return chuẩn hóa được

Nếu cùng một economic path chỉ đổi đơn vị vốn theo một constant `c > 0`, `E'_t=cE_t`, thì log-return path giống nhau. USD PnL và equity levels có quy mô khác nhau không còn chi phối correlation chỉ vì số vốn ban đầu khác.

Đây là lợi ích chính người dùng muốn: một common dimensionless return representation để so các run có capital sizes khác nhau, **khi return/capital semantics tương đương**.

### 26.2.3 Thứ log return không tự chuẩn hóa được

- Leverage/risk budget khác, đặc biệt khi thay đổi theo thời gian.
- Fixed-notional so với reinvesting equity-based sizing.
- Fee tiers, market impact, lot/min-notional, margin/borrow capacity và liquidations.
- Gross versus net PnL, missing carry, base/reporting currencies khác.
- Valuation stale, closed-PnL-only series, funding/staking được hạch toán sai.
- Full-sample tuned evidence so với causal OOS hoặc observed live.
- Khác timeframe, observation availability hoặc return interval boundaries.

Ngay cả cùng simple returns được nhân với leverage cố định, `log(1+Lr)` không bằng `L log(1+r)` nói chung. Vì thế correlation trên log returns không được quảng bá là leverage-invariant. Spearman trên cùng valid rows được bảo toàn bởi strictly increasing transform `log1p`, nhưng Pearson không có bảo đảm đó. Không coi việc đổi Pearson sau normalization là bug nếu mathematical contract giải thích được.

### 26.2.4 Ba views phải hiện rõ

| View | Input/transform | Claim |
|---|---|---|
| `AS_RUN_ECONOMIC` | Actual net MTM và capital/flow conventions của run | Kết quả của configuration thật đã chạy |
| `COMPARABLE_RETURN` | FX/flow/calendar normalization được định nghĩa, trả simple + log | Dependence trong một comparable basis, còn disclosure khác biệt economics |
| `STANDARDIZED_REPLAY` | Re-run QuantBT với common capital/risk/execution policy | Counterfactual mới, không sửa observed record cũ |

Một `RISK_NORMALIZED_DIAGNOSTIC` có thể có thêm: scale bằng estimator train-only/past-only và cap đã khóa. Nó là một model view riêng, không là actual execution hoặc bằng chứng capacity. Không sử dụng full-OOS realized volatility để đặt leverage rồi gọi là deployable result.

## 26.3 External flows, unitization và equity không dương

### 26.3.1 Flow classification theo reporting scope

`external_flow` nghĩa tiền/tài sản đi qua ranh giới của **scope đang đo**, không phải mọi ledger credit/debit.

- Deposit/withdrawal từ nhà đầu tư vào account: external đối với account.
- Capital allocation/recall giữa PM và một sleeve: external đối với sleeve, có thể internal đối với fund.
- Transfer giữa trading và funding account: internal nếu hai account cùng nằm trong reporting scope; external đối với một scope chỉ gồm một account. Hai đầu phải có transfer linkage.
- Funding, fees, borrow interest, staking reward và realized PnL: investment economics, không external investor flows.
- Borrow principal: asset và liability tăng tương ứng; không tạo performance gain.
- Conversion/rebase/receipt mint: phải theo economic ledger; không tự gọi mọi token credit là deposit.

`scope_id`, `flow_id`, `from_scope`, `to_scope`, `flow_type`, `native_ccy`, `qty`, valuation/FX và timestamps phải đủ để phân loại. Shared account không có alpha attribution thì không tự chia net PnL cho alpha theo một allocation guessed.

### 26.3.2 Exact time-weighted return

Tại external flow `F_j`, biết giá trị ngay trước/sau flow: `V_j^-`, `V_j^+=V_j^-+F_j` theo cùng valuation contract. Return giữa hai cashflow boundaries:

\[
G_j=\frac{V_j^-}{V_{j-1}^+},\qquad
G_{period}=\prod_jG_j.
\]

Bao gồm terminal valuation khi kết thúc period. Hoặc dùng fund unitization: flow mua/bán units ở pre-flow unit NAV, không đổi unit NAV chỉ vì nộp/rút tiền. Exact TWR cần đủ valuations và flow timing; đây là lựa chọn kỹ thuật dựa trên nguyên tắc performance measurement, không một tuyên bố GIPS compliance cho QuantBT. [RET01]

Nếu biết flow cuối kỳ:

\[
r_t=\frac{E_t-F_t}{E_{t-1}}-1.
\]

Nếu flow đầu kỳ:

\[
r_t=\frac{E_t}{E_{t-1}+F_t}-1.
\]

Không dùng cùng một công thức cho flow đầu, giữa và cuối kỳ. Không chọn convention sau khi thấy result đẹp.

### 26.3.3 Modified Dietz chỉ là approximation được gắn nhãn

Khi không có valuations tại flows nhưng có flow amounts/times:

\[
r_{MD}=\frac{E_1-E_0-\sum_jF_j}{E_0+\sum_jw_jF_j},
\]

`w_j` là fraction còn lại của period sau flow theo convention cố định. Ghi `APPROXIMATE_MODIFIED_DIETZ`; không đổi tên thành exact TWR. Denominator phải hợp lệ; large flows/volatile intervals cần warning hoặc reject. Plan có thể cấm approximation cho capital recommendation.

Nếu chỉ có PnL và allocated economic capital:

\[
r^{capital}_t=\frac{\Delta PnL_t}{K_{t^-}},
\]

đây là một **return-on-allocated-capital contract riêng**, không tự là self-financing account TWR. Nếu muốn log-transform cho diagnostics, phải kiểm `r > -1`, lưu capital basis và giới hạn comparability. Margin, gross notional và allocated economic capital không được tráo cho nhau.

### 26.3.4 Bankruptcy, zero capital, insufficient inputs

- `E<=0`, `r<=-1` hoặc missing capital không được clamp về epsilon để lấy logarithm.
- Trả log field `null`, reason code và terminal/bankruptcy evidence; **không âm thầm drop ngày thua nặng để correlation đẹp hơn**.
- Pairwise computation có thể unavailable cho scope gồm terminal failure; pnl/tail/failure diagnostics vẫn phải giữ.
- Recapitalization sau phá sản tạo segment mới, có continuity statement; không nối qua bằng một normalization tùy ý.
- Không có flows nhưng không biết có deposit/withdrawal hay không: `FLOW_HISTORY_UNKNOWN`, không mặc định no-flow.
- QuantBT không được dựng alpha sleeve equity giả từ tài khoản tổng nếu không có ownership/capital attribution contract.

## 26.4 Simple returns vẫn là authority cho capital aggregation và MPT

Với các funded independent sleeves, cùng period/currency, pre-period capital weights và allocator cost chưa nằm trong sleeve returns:

\[
r_{P,t}=\sum_iw_{i,t^-}r_{i,t}+w_{cash,t^-}r_{cash,t}-c_{allocator,t}.
\]

Sau đó mới tính:

\[
\ell_{P,t}=\log(1+r_{P,t}).
\]

Nói chung:

\[
\ell_{P,t}\ne\sum_iw_i\ell_{i,t}.
\]

**Fixture bắt buộc:** hai sleeves trả `+50%` và `−50%`, mỗi sleeve50% trong một period. Simple portfolio return bằng0. Trung bình hai log returns cho khoảng−14,3841%, và exponentiate tương đương−13,3975% — không phải portfolio return đúng.

Vì vậy:

- Dependence mặc định có thể log; covariance cho Markowitz/MPT phải theo arithmetic simple-return contract phù hợp capital aggregation.
- Không thay simple-return covariance bằng log covariance trong existing optimizer mà không định nghĩa lại problem và approximation.
- Sharpe theo existing canonical arithmetic/excess-return definition; geometric growth và log diagnostics có fields riêng.
- PF từ trade/campaign monetary PnL không suy ra bằng cách cộng positive/negative log returns; daily-return PF nếu có phải dùng tên khác.
- Portfolio realized contribution dùng ledger/simple capital math. Log contributions cần attribution rule riêng, không tự cộng weighted logs.
- Đây là algebra của independent sleeve screen; shared cash/margin, order netting và impact vẫn cần authoritative joint replay ở §24.10.

### Currency normalization

Convert full economic valuation và external flows sang reporting currency bằng price/FX source tại timestamp hợp lệ **trước** return calculation. USD, USDT, USDC và USDG không mặc định bằng1.

Với một no-flow NAV ở native currency và FX price `X` đơn giản:

\[
1+r^{report}=(1+r^{native})(1+r^{FX}),\qquad
\ell^{report}=\ell^{native}+\ell^{FX}.
\]

Multi-currency account phải value từng asset/liability trước; không dùng công thức một-currency để thay cả ledger. Fee/staking/funding credits giữ native units trong artifacts dù headline return đã quy đổi.

## 26.5 Versioned evidence contracts

Tên dưới đây là proposed schemas. Agent phải reuse schemas tương đương nếu đã tồn tại và ghi migration map, không tạo một result history thứ hai.

### 26.5.1 `RunEvidenceManifestV1`

| Nhóm | Required fields / semantics |
|---|---|
| Identity | `schema_version`, `source_namespace`, `producer_id`, `run_id`, `revision`, `snapshot_id`, content digest |
| Alpha binding | `alpha_family_id`, `alpha_version_id`, `lineage_id`, `code_digest`, `parameter_set_digest` hoặc parameter-activation artifact |
| Run semantics | Endpoint/backend, execution/account/instrument/fee/funding/risk profiles, engine/native versions |
| Evidence nature | `stage`, `execution_environment`, `promotion_stage`, `evidence_role`, `data_role_intervals` |
| Currency/capital | Reporting/native currencies, capital basis, capital snapshots, flow/valuation contracts |
| Coverage | Observation interval, event interval convention, produced/committed watermark, missing/stale masks |
| Artifacts | Relative or resolver URIs, schema/media type, row counts, checksums, available columns, event scopes |
| Status | `COMMITTED`, `SEALED_PREFIX` hoặc incomplete/failed status; terminated/liquidated flags |
| Continuity | Previous deployment/run segment, reset state, transfers/carry refs; no implicit stitching |
| Reconciliation | Ledger/equity reconciliation status, unresolved attribution và missing cost components |

`RunKey=(source_namespace, producer_id, run_id, revision)` là globally resolvable key. `run_id` không được resolve bằng “file mới nhất” khi cùng ID có ở nhiều roots. WFO run có parameter schedule không được gắn một params digest duy nhất để làm như strategy static.

### 26.5.2 Stage và execution environment là hai axes

| Field | Ví dụ values | Lưu ý |
|---|---|---|
| `stage` | research, paper, sandbox, live | Stage do caller/exporter khai báo có source |
| `execution_environment` | simulated, internal_paper, venue_demo, venue_live | Paper/demo không thành live do cùng venue symbol |
| `promotion_stage` | rehearsal, canary, full… | Canary là promotion stage của execution mode thích hợp, không engine thứ năm |
| `evidence_role` | IS, strict_OOS, holdout, full_sample_calibration, retrospective, observed | Không suy từ tên folder |
| `observation_status` | original, reconciled_revision, reconstructed, modeled | Revised view không overwrite original vintage |

Mixed-stage artifacts phải segmented. Cùng alpha_version nhưng params/capital/risk policy đổi cũng cần segmentation hoặc effective-time records.

### 26.5.3 `EconomicPathV1`

Mỗi row có interval identity, opening/closing equity hoặc unit NAV, external-flow refs, net PnL, realized/unrealized components, costs/carry, currency, validity và capital/exposure snapshots. Open-position MTM phải nằm trong path. Expected row counts và watermark là part of contract.

### 26.5.4 `CanonicalReturnPanelV1`

```text
series_id / run_key / scope_id
period_start / period_end / observed_at / available_at
reporting_currency
return_basis / normalization_policy_version
simple_net_return / log_net_return
unit_nav_start / unit_nav_end (khi có)
external_flow_adjustment / allocated_capital_lagged
source_status / coverage_ratio / stale_age
active_exposure / data_role / stage / source_revision
invalid_reason / supporting_event_refs
```

Raw field vẫn giữ. Đây là derived analytical artifact, không thay authoritative ledger. TWR exact và MD approximate phải có khác basis ID.

### 26.5.5 `PortfolioBaselineSnapshotV1`

Định danh account/scopes, constituents và weights có hiệu lực theo thời gian, allocation source, cash/reserve policy, netting, margin, capacity, benchmark, reporting currency và candidate already included/not included.

Nếu candidate đã nằm trong baseline, endpoint phải chọn explicit `replace_current_version` hoặc `incremental_weight_change`; không thêm một bản sao rồi báo contribution.

### 26.5.6 `AnalysisPlanV1`

Khóa trước: purpose, candidate/pool selection, stage/data-role eligibility, comparison window/as-of, frequency/calendar, return normalization, flows/FX/missing policy, diagnostics recipe, minimum support, allocation scenarios, inference policy và resource budget.

```json
{
  "schema": "quantbt.analysis_plan.v1",
  "plan_id": "research_fit_example",
  "purpose": "alpha_pool_positioning",
  "snapshot_policy": "committed_only",
  "normalization": {
    "return_basis": "net_mtm_twr",
    "dependence_view": "log",
    "allocation_view": "simple",
    "reporting_currency": "USDT",
    "calendar": "UTC_24x7",
    "frequency": "1D",
    "flow_policy": "exact_or_block",
    "nonpositive_equity": "flag_and_block_log",
    "missing_return": "never_fill_zero"
  },
  "comparability": {
    "target_data_roles": ["strict_OOS", "observed"],
    "allow_retrospective_overlay": true,
    "mixed_stage_policy": "separate_panels",
    "min_support_policy_id": "registered_by_study"
  },
  "replay": {"execution": "plan_only"},
  "score_mutation": false
}
```

Đây là JSON example có parseable syntax, không phải config đã được QuantBT accept. `allow_retrospective_overlay` không biến retrospective thành eligible input cho causal allocation; role filter phải áp theo từng output.

### 26.5.7 `AnalysisResultV1`

Gồm machine-readable summary, status theo output, input snapshot hashes, qualified/excluded series, comparability matrix, canonical panel refs, numeric tables/chart-ready arrays, estimator/horizon configs, warnings, replay plan refs, limits và evidence counts. Không trả một `success=true` tổng quát che tất cả sub-analysis failures.

Nên có output-specific statuses:

```text
SUPPORTED_COMPARISON
DESCRIPTIVE_ONLY
INSUFFICIENT_OVERLAP
INSUFFICIENT_TAIL_SUPPORT
FLOW_HISTORY_UNKNOWN
INCOMPATIBLE_CAPITAL_BASIS
NONPOSITIVE_EQUITY
ATTRIBUTION_UNAVAILABLE
EXECUTION_REPLAY_REQUIRED
UNSUPPORTED_CONTRACT
```

## 26.6 Archive layout: filesystem thuận tiện nhưng không bắt mọi caller theo một cây thư mục

### 26.6.1 Một layout được hỗ trợ, không bắt buộc

```text
alpha_archive/
  archive_manifest.json
  index.parquet
  families/<family_id>/
    lineages/<lineage_id>/
      versions/<alpha_version_id>/
        runs/<run_id>/
          revisions/<revision>/
            manifest.json
            economic_path.parquet
            cashflows.parquet
            capital.parquet
            exposure.parquet
            fills.parquet
            orders.parquet
            parameter_activations.parquet
            metrics.json
            COMMITTED
```

Execution exports có thể đặt ở root khác, theo account/deployment/session. Resolver đọc manifests và index thay vì suy meanings từ directory names. Root có thể là mounted volume bất kỳ; không hardcode `/root/bobby`, `/data/portal` hoặc tên alpha.

### 26.6.2 Cách đọc archive cũ

`LegacyEvidenceAdapter` nhận một explicit mapping: file nào là equity, units/currency, time column, cashflow availability, run metadata source và valuation conventions. Adapter xuất canonical sidecar vào **output root riêng**, không overwrite kho cũ.

Không tự suy external flows từ jumps equity; không infer currency từ ticker suffix; không đọc `log curve` mơ hồ. Cần phân biệt `log_return_series` với textual event logs. Text logs không được dùng làm financial authority nếu thiếu structured records/reconciliation.

`equity_only` được hỗ trợ ở mức hạn chế nếu caller xác nhận flow contract và positive equity. Khi thiếu information, trả input-remediation report; không fabricate entries/trades/funding.

### 26.6.3 Snapshot và an toàn archive

- Scan bounded, manifest-first; không import `.py`, execute `.ipynb` hoặc deserialize pickle chỉ để discovery.
- Chặn path traversal, symlink ra ngoài allowed roots, oversized/compressed-bomb artifacts và URI schemes chưa allowlist.
- Relative artifact references resolve dưới root đã cấp quyền. Không dùng absolute source-machine path làm portable identity.
- Read-only input; output ở root được caller cho phép. Không write-back vào source archive tự động.
- Active execution logs chỉ đọc tới committed watermark. `SEALED_PREFIX` có checksum/chunk IDs và expected coverage; không đọc cùng lúc file đang được ghi dở rồi gọi immutable run.
- Duplicate IDs cùng hashes có thể dedupe; cùng IDs khác content phải conflict, không chọn file theo mtime.
- Mọi revision có supersedes link. Cashflow corrections không overwrite historical evidence đã dùng để ra quyết định.
- Export public reports phải redact private account IDs khi cần; source resolver/portal quản quyền, numerical engine không mang credentials.

### 26.6.4 Pool snapshot và lineage selection

Selection modes phải explicit:

```text
latest_eligible_asof
pinned_run_set
one_representative_per_lineage
all_versions_descriptive
actual_portfolio_constituents
```

Không mặc định chọn mỗi alpha's best Sharpe run. Failed, retired và zero-capital-with-exposure records không bị mất khỏi historical universe. Summary có family/version/run counts; correlated aliases không tăng diversity evidence.

Tách `ResearchAttempt` và `WorkerAttempt`: infrastructure retry không tạo thêm alpha hypothesis/trial độc lập. Retry outputs cùng economic execution cần lineage/retry refs và chỉ một committed revision theo policy.

## 26.7 Public endpoint đề xuất

### 26.7.1 Một façade dùng chung, không một API cho portal và một API cho notebook

Proposed namespace: `quantbt.diagnostics.QuantBTDiagnostics` (có thể alias vào `QuantBTEndpoint` nếu architecture hiện tại phù hợp). Implementation phải chọn **một canonical service layer**, không duplicate algorithms.

| Operation đề xuất | Input | Output / side effect |
|---|---|---|
| `catalog` | `EvidenceSource`, query/as-of | Metadata/index snapshot; read-only |
| `qualify` | Run/pool refs + plan | Coverage/comparability/capability report |
| `prepare_returns` | Qualified evidence + normalization plan | Simple/log panels và provenance |
| `compare` | Candidate + pool/portfolio baseline + plan | Dependence/tail/factor/behavior dossier |
| `assess_contribution` | Candidate + portfolio + funding/allocation plan | Return-screen deltas, constraints, replay requirements |
| `compare_execution` | Research run/policy + execution snapshot + plan | Matched-period diagnostics và discrepancy ledger |
| `plan_replay` | Qualified request + replayable evidence | Typed QuantBT replay request; chưa chạy trading/live |

`write_report`/`export` là explicit operation của result để xuất artifacts. Gọi `compare` không tự lưu vào thư mục archive gốc, không push portal DB, không deploy.

### 26.7.2 Ví dụ notebook — pseudocode, chưa phải API đã có

```python
from pathlib import Path

# API DESIGN SKETCH: map vào public package sau khi implementation được duyệt.
source = DirectoryEvidenceSource(
    roots=[Path("/research/alpha_archive"), Path("/execution/evidence")],
    read_only=True,
    adapter="manifest_v1",
)
api = QuantBTDiagnostics(source=source)

report = api.compare(
    candidate=RunRef(namespace="research", run_id="run_candidate", revision="r1"),
    reference=PoolRef(snapshot_id="pool_asof_cutoff"),
    plan=AnalysisPlan.load("analysis_plan.json"),
)
report.export(Path("/research/reports/new_analysis"), formats=("json", "parquet", "markdown"))
```

Direct arrays/frames cũng được nhận qua `InMemoryEvidenceSource`, với manifest supplied; không buộc mọi người dựng registry/DB trước. Directory lookup và in-memory routes phải cho cùng result với cùng normalized inputs.

### 26.7.3 Ví dụ so execution

```python
# API DESIGN SKETCH, read-only. Không kết nối sàn để đặt lệnh.
bridge = api.compare_execution(
    research=RunRef(namespace="research", run_id="run_frozen", revision="r1"),
    execution=ExecutionRef(snapshot_id="deployment_watermark_snapshot"),
    plan=ExecutionComparisonPlan.load("execution_comparison_plan.json"),
)
```

Không đủ date overlap, code/params mapping hoặc flow attribution thì bridge trả evidence gap thay vì suy performance drift.

### 26.7.4 Portal/HTTP wrapper

Library chạy đồng bộ trên typed request. Portal có thể đặt nó vào worker/job queue và expose HTTP endpoint riêng. Core không phụ thuộc FastAPI, Redis, PostgreSQL schema, Cloudflare identity hay user role. Optional CLI chỉ lower vào cùng canonical request.

Serialization phải không có NaN/Inf trong JSON. Heavy panels qua references/pagination/chunks; cùng request hash có deterministic numeric identity nhưng không đồng nhất với orchestration job ID.

## 26.8 Comparability planner trước analytics

### 26.8.1 Kiểm theo từng cặp, từng mục đích

| Dimension | Descriptive dependence | Capital contribution / optimizer |
|---|---|---|
| Different initial capital | Có thể chuẩn hóa nếu basis hợp lệ | Actual allocation/capacity vẫn cần |
| Different leverage | Cho phép có warning và exposure panel | Risk-normalized scenario hoặc replay |
| Different fee profiles | As-run panel được phép | Same-economics comparator/replay nếu claim quality |
| Different quote/report currency | FX normalization có evidence | FX/collateral risk phải giữ |
| Missing flows | Block exact-return claim | Block capital recommendation |
| Partial overlap | Pair-specific window/counts | Joint sample/estimator required |
| Full-sample tuned vs OOS | Separate descriptive panels | Không auto eligible cho causal allocation |
| Backtest vs live | Matched observational comparison | Counterfactual mixture, cần qualification/replay |
| Shared account không attribution | Account-level only | Không giả sleeve contributions |

Một aggregate `comparable=true` không đủ. Output phải chỉ ra compare nào hỗ trợ, compare nào descriptive và compare nào bị chặn.

### 26.8.2 Align đúng thời gian

- Khoảng return canonical là `(period_start, period_end]` hoặc convention versioned tương đương, dùng duy nhất một rule.
- Resample log returns bằng sum khi đầy đủ coverage; simple bằng product gross returns. Không average returns.
- Không forward-fill returns; no-trade + valid mark là zero hợp lệ, market-data outage không phải zero.
- Multi-market calendars xử lý sessions/holidays; crypto UTC-naive convention không được áp cho VN local-naive.
- Raw price fallback/last-known mark là valuation policy, phải giữ stale flags; không sửa bằng backfill tương lai.
- Pairwise plots có N và interval; optimizer dùng complete-joint sample hoặc estimator missing-data được định nghĩa rõ, có PSD check.
- Analysis cutoff khác event end: late/corrected observations phải có knowledge-time để prequential replay không nhìn revision tương lai.

### 26.8.3 Không so dates không overlap bằng cách ghép theo row number

Một backtest năm2021 và một live run tháng2026 không tạo được paired correlation. Có thể so distributions/regime-conditioned summaries với status `NONCONCURRENT_DESCRIPTIVE`, không đo như synchronous dependence hoặc execution shortfall.

Cách phù hợp hơn: replay policy đã freeze trên chính observed live interval, dùng market/account initial state và information frontier tương ứng; phân biệt retrospective replay với hypothetical presence of alpha trong quá khứ.

## 26.9 Research–paper–sandbox–live: ba câu hỏi, ba analysis contracts

### 26.9.1 Candidate mới với danh mục execution đang có

Nếu candidate có historical backtest trùng ngày với actual portfolio path, có thể xem correlation/tail behavior trên overlap. Nhưng candidate chưa được deploy nên `Pactual + candidate` chỉ là counterfactual allocation screen.

Không có overlap: lập replay request cho candidate trên cùng date range, không tự nối hai paths khác thời kỳ. Nếu candidate được tạo/tune sau khoảng đó, report `RETROSPECTIVE_OVERLAY`; không claim as-of investable history.

### 26.9.2 Cùng alpha: expected versus observed implementation

Cần pin deployment revision, code/params schedule, market inputs, starting positions/debt, fees/account mode, risk gates và capital movements.

Hai replay contracts phải tách:

| Contract | Điều kiểm chứng |
|---|---|
| `EXECUTION_REPLAY_FROM_OBSERVED_INTENTS` | Với commands thực tế đã quan sát, simulator xử lý execution/accounting ra sao? |
| `POLICY_REPLAY_FROM_ASOF_INPUTS` | Chạy lại strategy từ inputs/state có sẵn lúc đó; policy có tạo commands phù hợp không? |

Reactive strategy thay fills/risk/capital có thể đổi decisions. Replay observed command tape không tự là full policy parity. Ngược lại, recorded-fill replay chỉ kiểm financial reconciliation; không chứng minh simulator sinh được đúng fills.

### 26.9.3 Expected/observed gap attribution

Trả cumulative và per-period chênh lệch về:

```text
signal/decision divergence
admission/risk gate rejects
latency/cancel/amend behavior
fill quantity/completion
fill price/shortfall
fees/funding/borrow/rewards
valuation/FX/data revisions
capital/position migration
unexplained residual
```

Nếu không có shared identifiers/counterfactual design, gọi là explanatory discrepancy, không causal attribution chính xác. Không gán mọi khác biệt cho slippage. Residual phải được báo, không ép tổng explanation khớp bằng phân bổ ngầm.

### 26.9.4 Stage stitching bị hạn chế

- Paper/demo vốn giả và live vốn thật không được cộng thành một fund NAV.
- Không có continuity manifest thì chỉ overlay, không concatenate thành track record.
- Khi có migration chính thức, vẫn giữ stage boundary và simulated/actual flags; transfers không tạo investment return.
- Sandbox test với lỗi cố ý hoặc demo liquidity khác phải được lọc theo evidence role, không theo performance đẹp/xấu.
- A short live history có uncertainty lớn; không thay covariance missing bằng0 để tuyên bố diversifier tốt.
- Actual observed data không mặc nhiên không có lỗi: reconciliations, late fills, fee adjustments và funding bills cần versioning.

## 26.10 Shared-account attribution và lineage

Một physical venue account có thể chứa nhiều alpha. Cần có mapping từ `strategy_intent_id → order/task/package → fill → virtual book/sleeve → capital source`. Internal netting/crossing và fee sharing phải có deterministic attribution policy, được giữ cùng run.

Mọi account-level delta phải reconcile:

\[
\Delta E_{account}
=\sum_i\Delta PnL_{sleeve_i}
+\Delta PnL_{unallocated}
+ExternalFlows.
\]

Form chính xác còn phụ thuộc units/valuation và phải map vào canonical accounting. Không double-count same fill ở cả parent và child sleeves. Thiếu attribution trả `UNATTRIBUTED_RESIDUAL`; không tự chia PnL bằng allocation weights rồi gọi đó là observed strategy return.

Attribution owner/researcher identity là metadata ngoài arithmetic. Người deploy không mặc định là người sở hữu nghiên cứu. Admission/risk authority không bị bypass bởi contribution report.

**Scoring đã duyệt giữ nguyên:** raw AlphaScore, allocation-weighted view và PortfolioScore không đổi. HHI/correlation/MI/factor/Regime Fit là diagnostics; weights của score dựa allocated economic capital, không tự thay bằng gross exposure, margin hoặc MPT weights.

## 26.11 Workstream chức năng — đã map vào Q121-13/14/15/16

| Workstream | Phải làm | Phụ thuộc / exit evidence |
|---|---|---|
| APX-A — Inventory/export contracts | Map result artifacts hiện có, run/study/deployment IDs, data roles, flows/attribution | Không tạo schemas duplicate; có migration map |
| APX-B — Sources/catalog | Directory/in-memory first, typed resolver plugin, legacy explicit mappings | Manifest scan read-only, identity conflict/security tests |
| APX-C — Return normalization | Exact flows/FX/unit NAV, simple+log panels, invalidity statuses | Mathematical/golden fixtures, same input cross-source parity |
| APX-D — Comparison endpoint | Pair/pool/book, log dependence + simple allocations, incremental cache | Numeric API/result schemas, overlap and estimator tests |
| APX-E — Cross-stage bridge | Deployment snapshots, watermarks, observational vs replay views | No stage blending, matched-window, full discrepancy lineage |
| APX-F — Contribution/replay | P0/Pcash/Pnew, constraints, shared-account request generation | No automatic capital writes, authoritative replay where needed |
| APX-G — Integration/docs | One Python service + notebook examples + external portal adapter guide | Installed-wheel examples từ folder và frames, no portal dependency |
| APX-H — Performance/evidence | Columnar scans, bounded chunks, caches, result export, audit retention | Public path timings/RSS, reproducible dossier |

Thứ tự logic: identity/economics/normalization trước statistics; descriptive endpoint có thể dùng khi replay chưa đủ nhưng output phải hạn chế claim. Không cần solver mới hoặc Rust crate mới chỉ để load manifests. Numeric reducers native hóa sau profiling trên hợp đồng đã đúng.

## 26.12 Hiệu năng và cache có semantics

- Reuse run artifacts; không re-backtest alpha pool để tính correlation.
- Filter catalog theo family/lineage/date/stage trước khi đọc heavy files; push down columns/time predicates.
- Cache theo artifact checksums, normalization/FX/flow policy, stage/data-role filter, row masks, estimator và evaluation window.
- Nếu adding candidate giữ nguyên sample window/rows của incumbents, Pearson sufficient statistics có thể incremental. Nếu common intersection, shrinkage target, factor fit hoặc universe thay đổi thì phải recompute phần bị ảnh hưởng; không giả mọi old matrix cells luôn còn hợp lệ.
- Spearman/MI/windowed statistics cần algorithms đúng với policy; không update rank-based outputs bằng Pearson sums.
- Bounded working memory và streaming/chunked outputs; đề xuất profile 5–8GiB worker configurable phù hợp research server, không hardcode memory constant trong library.
- Cancellation ở safe checkpoints, deterministic partial-output status, atomic commit report manifest. Invalid/incomplete chunk không được đánh successful.
- Portal job polling/notifications thuộc orchestration; analyzer trả progress callback/event stream tùy chọn nhưng cùng numerical semantics.

## 26.13 Output trải nghiệm và next-data checklist

Một request thiếu inputs vẫn có thể hữu ích nếu trả structured remediation:

```text
READY: returns dependence trên N observations.
LIMITED: không có fills, chưa phân tích execution costs.
BLOCKED: thiếu external flows nên exact net TWR chưa hợp lệ.
REQUIRES_REPLAY: shared margin/capacity khác standalone.
NEXT_INPUTS: economic_path, cashflows, deployment revision...
```

Result gồm:

1. `input_inventory`, `comparability_matrix`, `coverage_report`.
2. `canonical_returns_simple`, `canonical_returns_log`, `normalization_ledger`.
3. `dependence`, `tail`, `factor`, `behavior` panels có N/windows/status.
4. `marginal_allocation_surface` với P0/Pcash/Pnew và arithmetic basis.
5. `execution_gap` hoặc `joint_replay_plan` khi applicable.
6. Markdown/JSON summary, chart-ready data, run/pool/portfolio/plan hashes.

Thông tin contribution không mặc định được lưu vào alpha score; output có reference ID riêng và scope/version rõ. Có thể chạy một candidate so với nhiều portfolio baselines mà không đổi candidate's immutable run.

## 26.14 Acceptance catalogue bổ sung

Các case sau là **yêu cầu đề xuất**, chưa phải tests QuantBT đã pass. Chúng bổ sung I72-01…22, không đánh lại số catalogue cũ.

| ID | Fixture / assertion |
|---|---|
| API-01 | Cùng run qua in-memory và directory cho cùng normalized values và numeric analysis |
| API-02 | Cùng input/plan qua notebook và service wrapper cho cùng result digest ngoài presentation metadata |
| API-03 | Hai roots cùng run_id khác hashes bị ambiguous/conflict, không chọn newest mtime |
| API-04 | Absolute path/symlink traversal/pickle trong archive không được execute hoặc đọc ngoài allowlist |
| API-05 | Writer chưa commit và trailing partial row không vào certified snapshot |
| API-06 | Live SEALED_PREFIX có watermark/chunk hashes; rerun snapshot cũ không đổi khi live append |
| API-07 | Event correction tạo revision mới, cache cũ không âm thầm đọc revision mới |
| API-08 | Initial-capital constant scale giữ log returns, dollar attribution thay theo scale |
| API-09 | End-period deposit: naive equity jump bị loại khỏi performance theo flow contract |
| API-10 | Begin/mid/end-period flows dùng đúng valuations; không dùng một formula cho tất cả |
| API-11 | Borrow principal asset+debt không thành positive alpha return |
| API-12 | Internal fund transfer neutral at fund scope, external at sleeve scope theo identities |
| API-13 | Loss100%/negative equity giữ bankruptcy evidence, log null; không clip/drop row để làm đẹp |
| API-14 | Constant cash path có corr undefined; không zero-variance Sharpe giả |
| API-15 | log1p/expm1 roundtrip và contiguous resampling reconcile simple compounding |
| API-16 | Portfolio +50%/−50% equal weights trả0 simple, không average logs |
| API-17 | Return PF khác trade PF; không infer trade PF chỉ từ log panel |
| API-18 | Different leverage/risk sizing không tự comparable chỉ vì log-return input |
| API-19 | FX conversion giữ depeg/cross currency effects; thiếu FX không gán1 |
| API-20 | Partial/no overlap trả đúng status; không align hai thời kỳ bằng row number |
| API-21 | Missing/stale/not-listed không fill return0; flat+valid vẫn là0 |
| API-22 | Pairwise heatmap coverage và optimizer joint-sample covariance tách biệt |
| API-23 | Changing future data không đổi past eligibility/allocator weights/normalization in causal mode |
| API-24 | Causal Mode4, full-sample Mode5 và observed live không được đổi nhãn bởi folder name |
| API-25 | Candidate đang nằm trong baseline: replacement/update explicit, không double allocation |
| API-26 | Cloned lineage không tự tăng diversification score hoặc độc lập statistical count |
| API-27 | Shared account không fill attribution trả account-only result, không chia PnL giả |
| API-28 | Backtest–live comparison pin code/params/capital; mismatch hiện trong result |
| API-29 | Simulated/paper/demo/live được segmented, không tự stitch NAV |
| API-30 | Reactive replay được rerun policy nếu fills/capital đổi; tape-only claim có giới hạn |
| API-31 | Observed-fill reconciliation không sửa/xóa actual fills để ép fit risk model |
| API-32 | Short live sample và ít tail observations trả insufficient support, không chắc chắn giả |
| API-33 | Pcash và equal-capital controls có mặt trong marginal experiment |
| API-34 | score formulas/capital-weight contracts không bị diagnostics mutation |
| API-35 | JSON không NaN/Inf; null luôn có reason cho outputs không xác định |
| API-36 | Changing common sample window/covariance estimator invalidates affected caches |
| API-37 | Worker retries không nhân số research hypotheses hoặc committed economic runs |
| API-38 | Archived alpha còn capital/exposure vẫn được include theo physical portfolio scope |
| API-39 | No-flow flag thiếu bằng chứng không tự chuyển thành exact TWR |
| API-40 | Dossier tái dựng từ manifests/panels, không cần state notebook hay portal DB riêng |

---

<a id="chapter-27"></a>
# 27. Tích hợp góp ý agent đa chân: capability, evidence và ranh giới Data Layer

**Nguồn [AG01]:** `QUANTBT_OKX_ENDPOINT_DATA_EXECUTION_DISCUSSION_V1_VI.md`, Library `libfile_bb11355770c48191870224a6bc7a9100`; đã đọc đầy đủ. Tài liệu nguồn tự ghi là research discussion, chưa audit current HEAD/wheel và chưa kiểm actual archive coverage. Bản cập nhật này giữ nguyên mức bằng chứng đó.

## 27.1 Disposition: nhận điểm nào, hiệu chỉnh điểm nào, chuyển đi đâu?

| Nội dung của supplement | Disposition | Vị trí/contract trong bản cập nhật |
|---|---|---|
| Giữ fast endpoint families; không gom thành một universal slow loop | `ACCEPT` | Chương5/18; thêm resolved capability plan và fast-path invariants |
| Tách endpoint family, product/account model và execution backend | `ACCEPT` | §27.2; public façade chỉ lower về shared primitives |
| Preflight tại giao điểm request × backend × dataset | `ACCEPT_AND_EXTEND` | Thêm venue-policy/evidence-role axes, exact missing-input report |
| Ledger, valuation, lifecycle và risk là bốn trách nhiệm | `ACCEPT` | §27.3; một financial authority không đồng nghĩa một mega-struct |
| Market archive và financial/rule history là hai lớp | `ACCEPT_SPLIT_OWNER` | Consumer contract ở đây; acquisition/backfill ở companion historical |
| OKX archive module numbers, file timezone và release lag | `DOCUMENTED_INPUT_PENDING_SAMPLE` | Historical companion ghi source và first-file qualification; không coi đã tải/kiểm |
| Current instrument snapshot không tạo lịch sử rules | `ACCEPT` | Knowledge-time/effective-time và historical-policy coverage |
| Public RFQ print không chứng minh firm quote executable cho account | `ACCEPT` | §27.4 và capability ledger của RFQ/Spread |
| Borrow rate không phải borrow capacity; reward accrued không phải spendable | `ACCEPT` | Chương7/10/11 và §27.3 |
| Financial fidelity, execution fidelity và evidence coverage độc lập | `ACCEPT` | §27.5; không dùng một boolean `strict` làm certificate |
| Fast screening + detailed replay có thể đều là selection | `ACCEPT` | §27.6; không tune execution policy trên holdout rồi giữ claim cũ |
| Khác execution model có thể cần rerun reactive strategy | `ACCEPT` | §26.9/27.6; captured tape không tự chứng nhận full policy |
| Physical accounts không được net theo portfolio label | `ACCEPT` | §26.10/27.3; attribution khác custody/risk boundary |
| BETH/OKX là ví dụ | `ACCEPT_WITH_AGNOSTIC_CORE` | Case fixtures/profile external; không tạo BETH kernel hoặc crypto-only analyzer |

Không có entry nào trong bảng này là source-code fix đã được thực hiện. Những requirement trùng draft trước được consolidate, không nhân thành module thứ hai.

## 27.2 `RunCapabilityPlan` thay một nhãn hỗ trợ tổng quát

Mỗi public request phải được resolve thành plan trước simulation:

```text
Endpoint/input semantics
× Product/contract capabilities
× Account/financial-operation capabilities
× Execution algorithm/package policy
× Venue rule profile và effective period
× Dataset representation/coverage/availability
× Output/audit requirements
→ QualifiedRunPlan hoặc blockers cụ thể
```

Một `arbitrage` endpoint có thể chạy target-level approximation, event-driven CLOB hoặc venue-native spread theo contract khác nhau. Không xem tên family là chứng nhận supported toàn bộ cartesian product.

### 27.2.1 Preflight output tối thiểu

```text
requested_capabilities
resolved_capabilities
missing_engine_capabilities
missing_datasets_or_fields
policy_history_gaps
unsupported_combinations
allowed_approximations + explicit consent reference
execution/account/metric versions
required_output_retention
resolved backend + why
```

Ví dụ: caller yêu cầu Counterparty5 với observed historical depth nhưng dataset chỉ có hourly depth summaries. Preflight phải ghi thiếu observed level-5 book tại arrival time; có thể đề xuất synthetic-depth scenario riêng, **không tự hạ xuống touch-fill rồi vẫn gọi original request thành công**.

Một `run_preflight` capability nên dùng được độc lập trong notebook hoặc portal trước khi cấp compute. Plan được hash và gắn result. Nếu runtime gặp một gap mới ngoài plan, thực hiện policy đã khóa và ghi affected intervals, không viết lại manifest để che thiếu dữ liệu.

### 27.2.2 Data capability là điều kiện cần, không phải fill guarantee

L2 có đủ levels không đồng nghĩa biết queue position, hidden liquidity hoặc counterfactual market impact. Một static archive không chứa receive time không cấp latency evidence thật. Capability matrix cần tách:

```text
observed_price_depth
observed_trade_flow
observed_order_priority
modeled_queue
modeled_arrival_latency
modeled_impact
```

Depth lớn và cadence nhanh cũng không thay borrowing quota, margin rules hoặc settlement data. Financial capability không được suy từ market-data completeness.

## 27.3 Bốn responsibilities và tính bất biến của accounting

| Responsibility | Sở hữu | Không được tự làm |
|---|---|---|
| Ledger | Cash/inventory/debt/claims, postings, fills và obligations | Sáng tạo price hoặc xem collateral capacity như cash income |
| Valuation | Marks, FX, product payoff value, stale/unpriceable status | Dùng executable-price claim cho model-only mark |
| Lifecycle | Funding, premium, interest, rewards, expiry và settlement events | Xóa liability tại fold/reset hoặc roll strategy ngầm |
| Risk | Eligibility, capacity, reservations, IM/MM, liquidation/repayment actions | Sửa observed fills trong replay để account trông hợp lệ |

**Invariant:** cùng initial state, ordered fills, financial events, marks/FX và policy phải cho cùng financial result trong numerical contract. Hai execution backends tạo khác fills không bị ép cùng NAV; phải trả execution-to-account attribution.

### 27.3.1 Observed execution/account replay

`RecordedFillReplay` nhận facts đã quan sát. Risk checker có thể phát discrepancy về recorded state, assumptions hoặc thiếu rule inputs. Nó không được reject lại fill đã xảy ra rồi xóa record. Mọi repair là evidence revision có provenance; observed ledger và modeled reconstruction giữ tách biệt.

### 27.3.2 Physical accounts, sleeves và funding channels

Account mode, subaccount, collateral pool và settlement currency xác định nơi một nghĩa vụ được net. Portfolio/family/lineage labels chỉ phục vụ ownership/attribution; không sinh quyền netting giữa accounts.

Funding/trading account transfer hoặc PM-to-sleeve allocation có thể internal ở scope fund nhưng external ở sleeve. Cùng event cần `from_scope`, `to_scope`, `asset`, `quantity`, `effective_at`, `availability_state`; return normalization trong Chương26 phân loại theo scope, không theo một string `deposit` toàn hệ thống.

Fee schedules, borrow capacity và private RFQ eligibility có thể account-specific. Private profiles phải explicit input, không đọc credential hoặc tự gọi live account API trong backtest.

### 27.3.3 Explicit operating states

Debt accrual, reward entitlement và conversion claims vẫn tồn tại khi không có active order. Khoản interest/reward đã accrued nhưng chưa settled được valuation/risk xử lý theo contract; không cho strategy spend tài sản đang locked.

Không double-count signed cash deficit và same principal trong debt book. Không coi receipt conversion growth đồng thời là quantity rebase và cash reward cho cùng economic benefit. Candidate scenario test đổi ticker names nhưng giữ metadata tương đương phải giữ kết quả; đổi contract metadata phải thay kết quả đúng units.

## 27.4 CLOB, RFQ và native spread là các execution contracts khác nhau

### 27.4.1 RFQ proposal contract

Một replay RFQ cần tối thiểu:

```text
request_id và account/eligibility scope
package identity, leg ratios, requested quantity
request_time
quote_id + maker/source identity được phép lưu
quote_received_at / available_at
quoted price hoặc net premium + fee convention
firm/indicative flag
valid_until, revoke/replace events
minimum/maximum executable quantity
acceptance time, actual fills và residual
```

Một public print có thể kiểm chứng một execution đã xảy ra nhưng không chứng minh cùng firm quote được offer cho account giả định. Thiếu quote history → `MODELED_RFQ` với assumptions hoặc `UNSUPPORTED_OBSERVED_RFQ`, không fill từ print với arbitrary size.

### 27.4.2 Native spread và independent legs

Native spread book có instrument/rules và liquidity riêng; không dùng mọi liquidity ở leg books như thể đó là spread liquidity. Matched ratio atomicity không đồng nghĩa parent full completion. Independent legs có sequential/concurrent policies, legging/residual và unwind thật.

Roll có thể làm old/new expiries cùng mở; reservations/margin phải xét trạng thái trung gian. Không atomic-switch một near/far position trong account chỉ vì scheduler gọi đó là `roll`.

### 27.4.3 Scenario clock của nhiều legs

Các symbols được replay trên event union với availability đúng. Joint state tại `t` dùng latest eligible observations theo policy và stale flags. Không lấy future nearest neighbor để tạo simultaneous quote.

Với bars không biết intrabar sequence, risk stress bound và realized liquidation là hai outputs khác. L2/trades trên từng instrument giảm ambiguity nhưng vẫn cần cross-stream alignment; cùng timestamp millisecond không chứng minh events đồng thời tuyệt đối.

## 27.5 Result fidelity: ba trục độc lập

Đề xuất `FidelityDescriptorV1`, không một boolean `strict=true`:

```json
{
  "schema": "quantbt.fidelity_descriptor.v1",
  "financial": {
    "ledger": "declared_product_account_contract",
    "carry": "explicit_event_streams",
    "margin": "declared_model_with_coverage"
  },
  "execution": {
    "representation": "declared_bar_l1_l2_rfq_or_recorded",
    "queue": "observed_or_modeled_or_not_applicable",
    "latency": "observed_or_modeled",
    "impact": "declared_scope"
  },
  "evidence": {
    "dataset_manifest_id": "required_at_run_time",
    "historical_rule_coverage": "reported_by_component",
    "approximations": [],
    "missing_intervals": []
  },
  "status": "EXAMPLE_NOT_A_CERTIFIED_RUN"
}
```

Mỗi axis có component-level unsupported/missing/model flags. Result không được tự nâng `financial=exact` chỉ vì cash identity đóng, hoặc `execution=venue_exact` chỉ vì order states giống demo.

Chương26 dùng descriptor này khi so research với execution. Hai runs có return panel hợp lệ vẫn có thể không đủ comparable cho venue-fill attribution. Một correlation result không certify mô phỏng execution.

## 27.6 WFO, diagnostics và multi-fidelity research

Giữ Mode1/4/5 contracts đã nâng cấp. Backend mới chỉ cung cấp capability; không tự đổi selection objective, folds, sampling sequence hoặc data roles.

Một sequence hợp lệ:

```text
Fast evaluation trên training/development
→ shortlist
→ detailed execution checks trong allowed selection scope
→ freeze params + execution policy + sizing/cost/risk contracts
→ OOS/holdout theo protocol đã khóa
```

Nếu detailed replay trên OOS khiến chọn lại params hoặc đổi algo order, khoảng đó đã được sử dụng để lựa chọn. Giữ kết quả cũ; tạo study/version mới và claim tương ứng.

**Reactive:** thay fill/latency/queue/capital có thể thay commands. Rerun decision logic với actual modeled feedback của scenario, hoặc chứng minh strategy thuộc exogenous-intent contract. Captured command tape và recorded fills chỉ là các replay surfaces với claim hẹp.

**Fold boundary:** outstanding positions, debt, accrued interest, claims, option maturity, orders và warmup state không tự biến mất khi reporting window kết thúc. Reset-flat training run và carried deployment account là hai contracts khác nhau.

**Performance:** reuse immutable market/event bundles, prepared arrays, worker-local scratch và numeric outputs; không bắt mọi WFO trial nạp full depth/options universe. Nhưng không bỏ fees/borrow/funding hoặc deadline consequences để tạo benchmark nhanh giả.

## 27.7 Research workstreams bổ sung — implementation map tại Chương33/35

| Track | Việc cần làm trước implementation guide | Evidence/exit |
|---|---|---|
| CAP-A | Inventory public endpoints và actual lowering; map request/engine/data/profile intersections | Capability matrix có unsupported combinations, không chỉ enum names |
| CAP-B | Financial clock và four-responsibility contracts | Golden event/ledger fixtures, pre/post risk checks và data requirements |
| CAP-C | Recorded/private facts vs modeled execution | Replay fidelity, discrepancy contract, no silent deletion of observed fills |
| CAP-D | RFQ/native spread/package residual | Quote lifecycle và partial-completion fixtures |
| CAP-E | Shared data manifest giữa engine và data agent | Schema/version handshake, compatibility errors, immutable snapshot refs |
| CAP-F | Multi-fidelity selection/WFO integration | Data-role tests, score-audit reconciliation, no hidden policy retuning |
| CAP-G | Notebook/archive/portal read-model integration | Chương26 endpoints và examples dùng cùng canonical service layer |

Các tracks này map vào16 phases ở Chương33/35, không thay five-issue mapping hoặc đếm trùng công việc đã implement. Mỗi requirement phải map current source trước khi tạo task; `VERIFIED_EXISTING` là outcome hợp lệ.

## 27.8 Boundary với tài liệu historical riêng

Main upgrade draft yêu cầu `DataCapabilityManifest`, event schemas và preflight; **không giao core agent nhiệm vụ tải hàng năm book ZIP hoặc quản collector credentials**.

Companion:

[Historical Data Requirements — Arbitrage & Execution V1](QUANTBT_HISTORICAL_DATA_REQUIREMENTS_ARB_EXECUTION_V1_VI.md)

Data agent trả observed/derived/rule datasets có provenance, coverage và gaps. QuantBT agent trả required capabilities và validation fixtures. Khi nguồn lịch sử không có, hai agent thống nhất approximation contract có user consent, không tự fabricate instrument, borrow capacity, option quotes hoặc book levels.

---

<a id="chapter-28"></a>
# 28. Historical provenance của V1.2 — giữ nguyên kết quả/bằng chứng trước revision này

> Phần này là bản ghi lịch sử V1.2. Các fields `phases_assigned=false` và lời ghi chưa assign bên dưới mô tả lượt cũ, không phải trạng thái kế hoạch V1.3. Current revision manifest ở Chương36; không biến historical fixtures thành tests engine mới.

## 28.1 Revision manifest

```json
{
  "schema": "quantbt.research_revision.v1",
  "document_revision": "DRAFT_V1_2",
  "target_package": "quantbt-engine 1.2.1",
  "review_date": "2026-11-04",
  "input_draft_file": "QUANTBT_V1_2_1_UPGRADE_RESEARCH_DRAFT_V1_1_ISSUES_PORTFOLIO_VI.md",
  "input_draft_sha256": "355bbc485c055d0df33a30ec88dce120729fbaa1502b7da2c335d239f20e0e09",
  "supplement_library_id": "libfile_bb11355770c48191870224a6bc7a9100",
  "supplement_file": "QUANTBT_OKX_ENDPOINT_DATA_EXECUTION_DISCUSSION_V1_VI.md",
  "supplement_sha256": "27d339b5e2747429c47636949cd542fcbb8c7109a2f01a76fd3bbd8a4292bfd9",
  "historical_companion_file": "QUANTBT_HISTORICAL_DATA_REQUIREMENTS_ARB_EXECUTION_V1_VI.md",
  "historical_companion_sha256": "25dd71769e22a01894c1fe8144bf7b98356994929c06f5d46ed38a97dddf55fa",
  "five_issues_preserved": [
    68,
    69,
    70,
    71,
    72
  ],
  "issue_live_refresh_performed": false,
  "current_quantbt_head_pinned": false,
  "repo_or_library_originals_modified": false,
  "phases_assigned": false,
  "new_endpoint_names_status": "PROPOSED_NOT_IMPLEMENTED",
  "market_data_downloaded": false,
  "quantbt_backtests_or_engine_tests_executed": false,
  "arithmetic_probe_count": 14
}
```

SHA companion xác định đúng bản handoff dữ liệu được tạo cùng revision này. Không ghi self-hash của tài liệu trong chính tài liệu để tránh vòng lặp; agent có thể tính file hash khi ingest.

## 28.2 Nguồn mới và phạm vi sử dụng

Các source dưới đây bổ sung sổ nguồn ở Chương23/25. Trừ rule/source observations được chỉ rõ, contracts và schemas mới là **thiết kế đề xuất**. Không diễn giải documentation như source HEAD hoặc successful API/data replay.

| ID | Source | Điều sử dụng / giới hạn |
|---|---|---|
| AG01 | Library `libfile_bb11355770c48191870224a6bc7a9100`, `QUANTBT_OKX_ENDPOINT_DATA_EXECUTION_DISCUSSION_V1_VI.md` | Đọc đầy đủ 563 lines; composition/preflight/fidelity/account/RFQ/WFO; source cũng ghi coverage chưa certified |
| RET01 | `https://www.gipsstandards.org/standards/gips-standards-for-firms/gips-standards-handbook-for-firms/` | Nguyên tắc flow-adjusted/time-weighted performance và valuation; không claim GIPS compliance |
| EXT-N01 | `https://nautilustrader.io/docs/latest/concepts/portfolio/` | Currency-aware account/equity, valuation availability; tham khảo, không là API QuantBT |
| EXT-N02 | `https://nautilustrader.io/docs/latest/concepts/backtesting/fill-prices-and-matching/` | Immutable historical data và run-specific liquidity/matching assumptions |
| EXT-O01 | `https://www.okx.com/historical-data` | Official categories/advertised start dates; không chứng minh coverage mỗi instrument |
| EXT-O02 | `https://www.okx.com/docs-v5/log_en/` | Schema/query changes và sequence/checksum rules; phải qualify effective schema |
| EXT-O03 | `https://www.okx.com/help/eth-staking-faq` | Current receipt examples; không áp latest rules cho toàn lịch sử |
| EXT-O04 | `https://www.okx.com/docs-v5/en/#public-data-rest-api-get-historical-market-data` | Reference catalog; full page vượt parser limit trong lượt này; query/schema cần sample qualification |
| EXT-O05 | `https://www.okx.com/docs-v5/trick_en/` | Instrument/API integration patterns; không thay actual venue-profile verification |
| EXT-D01 | `https://raw.githubusercontent.com/BobbyAxerol/trading-historical-data/main/data_loader.py` | Cached snapshot phục vụ data-agent inventory hints; không kết luận current server source |

Các facts về archive modules và publication conventions kế thừa AG01 được ghi riêng trong companion với yêu cầu first-file verification. Không gọi public endpoint trade/stake/borrow/repay/transfer trong lượt soạn; private data chỉ là requirement có permissions riêng.

## 28.3 Những kiểm tra đã thực hiện trong lượt cập nhật này

1. Đọc toàn bộ supplement Library, không cần tải lại từ người dùng.
2. Đối chiếu và preserve issue intake #68–#72 cùng closed-context #30/#41 trong draft gốc.
3. Đọc official HTML/docs cho performance measurement, historical categories và API changelog; không lấy được raw historical ZIP đủ để certify parser/coverage.
4. Chạy **14 arithmetic fixtures** dưới đây. Đây không phải QuantBT integration, native parity, market backtest hoặc portfolio recommendation.
5. Kiểm structure, JSON examples và các IDs của hai Markdown sau khi assemble.

Chương20 T01–T80, Chương24 I72-01…22, Chương26 API-01…40 và companion HDT-01…40 là **test requirements**. Không được cộng chúng vào số tests đã pass.

### Kết quả arithmetic

```json
{
  "status": "ARITHMETIC_FIXTURES_ONLY_NOT_QUANTBT_OR_MARKET_TESTS",
  "count": 14,
  "passed": 14,
  "results": [
    {
      "id": "RET-01",
      "status": "PASS_ARITHMETIC_ONLY",
      "rule": "constant capital scale invariance"
    },
    {
      "id": "RET-02",
      "status": "PASS_ARITHMETIC_ONLY",
      "cumulative_simple_return": 0.18800000000000008
    },
    {
      "id": "RET-03",
      "status": "PASS_ARITHMETIC_ONLY",
      "corrected_return": 0.10000000000000009,
      "naive_return": 0.6
    },
    {
      "id": "RET-04",
      "status": "PASS_ARITHMETIC_ONLY",
      "corrected_return": 0.10000000000000009
    },
    {
      "id": "RET-05",
      "status": "PASS_ARITHMETIC_ONLY",
      "exact_twr": 0.2100000000000002,
      "modified_dietz_approximation": 0.208
    },
    {
      "id": "RET-06",
      "status": "PASS_ARITHMETIC_ONLY",
      "correct_simple_portfolio_return": 0.0,
      "incorrect_weighted_log": -0.14384103622589045,
      "incorrect_implied_return": -0.13397459621556135
    },
    {
      "id": "RET-07",
      "status": "PASS_ARITHMETIC_ONLY",
      "reporting_currency_return": 0.15500000000000025
    },
    {
      "id": "RET-08",
      "status": "PASS_ARITHMETIC_ONLY",
      "log_correlation_under_leverage": 0.9813920424974596,
      "simple_correlation": 1.0
    },
    {
      "id": "RET-09",
      "status": "PASS_ARITHMETIC_ONLY",
      "rule": "invalid gross return rejected, not epsilon-clipped"
    },
    {
      "id": "RET-10",
      "status": "PASS_ARITHMETIC_ONLY",
      "rule": "constant series correlation undefined"
    },
    {
      "id": "RET-11",
      "status": "PASS_ARITHMETIC_ONLY",
      "rule": "loan asset and matching liability do not create NAV"
    },
    {
      "id": "RET-12",
      "status": "PASS_ARITHMETIC_ONLY",
      "rule": "internal transfer neutral at consolidated scope"
    },
    {
      "id": "RET-13",
      "status": "PASS_ARITHMETIC_ONLY",
      "rule": "split clone allocation does not improve aggregate economics"
    },
    {
      "id": "RET-14",
      "status": "PASS_ARITHMETIC_ONLY",
      "rule": "log aggregation versus compounded simple return"
    }
  ]
}
```

Bản Modified Dietz toy dùng flow giữa kỳ có weight0.5; nó được ghi approximation và khác exact chain-linked TWR. Leverage toy chỉ minh họa Pearson-log không scale-invariant dưới nonlinear transformation, không dự báo correlation của alpha thật.

### Mã tái hiện độc lập, không import QuantBT

```python
"""Arithmetic fixtures only. Does not import QuantBT or use market data."""
import json
import math
import statistics
from pathlib import Path


def gross_to_log(gross):
    if not math.isfinite(gross) or gross <= 0:
        raise ValueError('NONPOSITIVE_OR_NONFINITE_GROSS_RETURN')
    return math.log(gross)


def close(a, b):
    return math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-12)


def corr(x, y):
    if len(x) != len(y) or len(x) < 2:
        raise ValueError('INVALID_SAMPLE')
    mx, my = statistics.mean(x), statistics.mean(y)
    dx, dy = [v-mx for v in x], [v-my for v in y]
    den = math.sqrt(sum(v*v for v in dx)*sum(v*v for v in dy))
    if den == 0:
        return None
    return sum(a*b for a,b in zip(dx,dy))/den


def run():
    rows=[]
    def record(key, ok, **detail):
        if not ok:
            raise AssertionError(key)
        rows.append({'id':key, 'status':'PASS_ARITHMETIC_ONLY', **detail})

    eq=[100,110,99,118.8]
    ell=[gross_to_log(b/a) for a,b in zip(eq,eq[1:])]
    scaled=[7.0*v for v in eq]
    ell2=[gross_to_log(b/a) for a,b in zip(scaled,scaled[1:])]
    record('RET-01', all(close(a,b) for a,b in zip(ell,ell2)), rule='constant capital scale invariance')
    record('RET-02', close(math.expm1(sum(ell)), eq[-1]/eq[0]-1), cumulative_simple_return=math.expm1(sum(ell)))

    end_flow=(160-50)/100-1
    record('RET-03', close(end_flow,0.10), corrected_return=end_flow, naive_return=0.60)
    begin_flow=165/(100+50)-1
    record('RET-04', close(begin_flow,0.10), corrected_return=begin_flow)
    mid_flow=(110/100)*(176/160)-1
    dietz=(176-100-50)/(100+0.5*50)
    record('RET-05', close(mid_flow,0.21) and close(dietz,0.208) and not close(mid_flow,dietz), exact_twr=mid_flow, modified_dietz_approximation=dietz)

    exact_mix=0.5*0.5+0.5*(-0.5)
    incorrect_logmix=0.5*math.log1p(0.5)+0.5*math.log1p(-0.5)
    record('RET-06', close(exact_mix,0.0) and incorrect_logmix < 0, correct_simple_portfolio_return=exact_mix, incorrect_weighted_log=incorrect_logmix, incorrect_implied_return=math.expm1(incorrect_logmix))

    fx_return=(1+0.10)*(1+0.05)-1
    record('RET-07', close(fx_return,0.155) and close(math.log1p(fx_return),math.log1p(.1)+math.log1p(.05)), reporting_currency_return=fx_return)
    r=[-.6,-.15,-.02,.05,.25,.70]
    lx=[math.log1p(v) for v in r]
    ly=[math.log1p(1.5*v) for v in r]
    rho=corr(lx,ly)
    record('RET-08', rho is not None and rho < .9999, log_correlation_under_leverage=rho, simple_correlation=corr(r,[1.5*v for v in r]))

    failures=0
    for value in (0.0,-.1,float('nan'),float('inf')):
        try:
            gross_to_log(value)
        except ValueError:
            failures+=1
    record('RET-09', failures==4, rule='invalid gross return rejected, not epsilon-clipped')
    record('RET-10', corr([0,0,0],[.1,-.1,.2]) is None, rule='constant series correlation undefined')
    cashless=100+40-40
    record('RET-11', cashless==100, rule='loan asset and matching liability do not create NAV')
    aggregate_before=100+100
    aggregate_after=(100-30)+(100+30)
    record('RET-12', aggregate_before==aggregate_after, rule='internal transfer neutral at consolidated scope')
    r_a,r_b=.10,-.04
    original=.4*r_a+.6*r_b
    split=.2*r_a+.2*r_a+.6*r_b
    record('RET-13', close(original,split), rule='split clone allocation does not improve aggregate economics')
    gross=[1.02,.99,1.03]
    record('RET-14', close(math.prod(gross)-1, math.expm1(sum(map(math.log,gross)))), rule='log aggregation versus compounded simple return')
    return {'status':'ARITHMETIC_FIXTURES_ONLY_NOT_QUANTBT_OR_MARKET_TESTS', 'count':len(rows), 'passed':len(rows), 'results':rows}

if __name__=='__main__':
    output=run()
    print(json.dumps(output,ensure_ascii=False,indent=2,allow_nan=False))
```

Script chỉ in JSON arithmetic. Không đọc credentials, source repository, market data hoặc portfolio files. Nó là fixture reference để implementer viết tests cho public APIs; chạy thành công không certify implementation chưa có.

## 28.4 Handoff giữa người dùng, QuantBT agent, data agent và portal

| Owner | Nhận | Trả |
|---|---|---|
| QuantBT agent | Draft V1.2, existing source, issue export, example run archives | Source/API mapping, validated schema/adapter proposal, capability/tests và implementation plan sau duyệt |
| Historical-data agent | Companion historical, storage access read/download theo quyền | Coverage matrix, immutable raw/normalized bundles, metadata/rules, quality reports, consumer manifests |
| Portal/notebook consumer | Public diagnostics contracts và evidence sources | Typed requests, allowed paths/scopes, presentation; không financial algorithm riêng |
| Reviewer/PM | Dossier với actual/provisional/source roles | Quyết định research/capital riêng, không auto-promotion do score |

Hai agents dùng **một consumer manifest contract**, không chia sẻ mutable account state. Same-server deployment không cho phép raw collector sửa evidence của research run đã sealed. Không phải credentials nào ở server cũng được tự dùng; permission scope phải rõ.

## 28.5 Quyết định lưu lại trong Draft V1.2

- Hỗ trợ archive folder, in-memory frames và registry adapter; `run_id` phải đi với namespace/revision hoặc resolver có uniqueness guarantee.
- Dùng log returns làm default dependence view khi flow/valuation đủ chuẩn; giữ simple returns và ledger cho allocation/MPT/economic reconciliation.
- Không claim mọi config khác nhau đã cùng risk chỉ vì chuyển log. Standardized comparison là một declared analytical view hoặc QuantBT replay mới.
- Research/backtest và execution có comparison contracts riêng; không nối paper/sandbox/live thành một performance history thiếu lineage.
- Actual account/capital/private fills khác market historical; attribution và financial return normalization phải đúng scope.
- Core không phụ thuộc portal UI, DB, server path hoặc trading credentials; notebook và portal gọi cùng service layer.
- Góp ý multi-leg agent được tiếp nhận về composition/preflight, financial responsibilities, RFQ, fidelity và WFO; archive download details nằm ở companion.
- BTC/ETH là ưu tiên **thu thập dữ liệu**; BETH-ETH là use-case receipt-market được xác minh khi cần. Generic QuantBT không hardcode ticker/issuer/profile.
- Chưa assign phases, sửa repo, chạy collectors hay chứng minh một alpha mới có contribution thực. Bản này lưu đủ design để bước tiếp theo có thể map source và chốt scope.

**Hai artifacts bàn giao:** main draft này cho QuantBT; `QUANTBT_HISTORICAL_DATA_REQUIREMENTS_ARB_EXECUTION_V1_VI.md` cho agent historical/data. Nội dung loader/acquisition không được chuyển thành network calls trong simulation hot loop.


---

<a id="v13-decision"></a>
<a id="chapter-29"></a>
# 29. V1.3 — Quyết định triển khai, economics coverage và alias APF

## 29.1 Phạm vi chấp thuận và thứ tự ưu tiên

Revision này chuyển research requirements thành **16 phase Q121-01…Q121-16**, theo yêu cầu mới của Bobby. Đây là kế hoạch thực hiện, không phải chứng nhận code đã có hoặc authorization publish. Các nội dung không xung đột ở Chương1–28 được giữ. Các hiệu chỉnh ở Chương29–36 ưu tiên hơn mô tả conceptual cũ; raw issue export, source quotations và historical evidence không bị sửa nghĩa.

**Alias chính thức trong kế hoạch: `APF — Alpha–Portfolio Fit`.** Đây là tên ngắn của Alpha–Portfolio Contribution Audit, không phải một điểm số mới, không thay AlphaScore/PortfolioScore/QBTS. `APF` là capability/dossier; một façade alias `apf(...)` nếu được dùng phải lower về service layer diagnostics duy nhất, không sinh analytics implementation thứ hai.

Thứ tự ưu tiên bắt buộc:

```text
Economic contract đúng và đủ inputs
→ state transitions/financial conservation
→ causality, oracle và public-route parity
→ execution fidelity có giới hạn rõ
→ hiệu năng trên cùng workload/retention
→ capability promotion + documentation
```

Không lấy “mọi tests hiện tại đều xanh” thay cho specification. Không sửa core một cách đoán mò vì tài liệu có tên crate minh họa. Pin baseline, đọc source và reuse phần đã đạt; thiếu source access thì hoàn thành planning/fixtures độc lập, nhưng không khai báo source mapping hoặc bug reproduction đã pass.

## 29.2 Đầu vào được kế thừa và bằng chứng mới

| Nhóm | Kế thừa | Điều revision này bổ sung |
|---|---|---|
| User-export issues | #68–#72, closed regression context #30/#41 | Gắn từng issue vào phases, cross-phase tests và close criteria |
| Research Draft V1.2 | 28 chương, economics/execution/APF/contracts và 142 test requirements | Bảng bút toán, stable identity, causal microsteps, domain gaps, Rust interfaces, 16 phases |
| Historical companion V1 | Data-agent requirements riêng | Consumer schema handshake, DataRequirementsDelta khi thiếu inputs; không tải data trong core |
| Source review cũ | Cached snapshots không đồng nhất | Không suy thành current HEAD; Q121-01 có SourceBindingMap bắt buộc |
| Public research mới | CME/Nautilus/PyO3/OKX/Uniswap/Ethereum/GIPS/sklearn | Primary references ở §36.2; phần thiết kế mới luôn được gắn DESIGN_DECISION |

Những ký hiệu type/API dưới đây là **normative design contracts cần map vào actual code**. Tên public cuối có thể đổi qua ADR nhưng semantics, field roles và tests không được bỏ. Tài liệu không chứa performance result mới của QuantBT.

## 29.3 Scope discipline: tổng quát nhưng không quảng bá hỗ trợ vô hạn

Mỗi capability row có một trong bốn mức scope, tách khỏi maturity thực tế:

| Scope | Nghĩa vụ trong kế hoạch này |
|---|---|
| `CORE_REQUIRED` | Phải implement/reuse và certify contracts chung; thiếu là blocker cho phần liên quan |
| `RELEASE_TARGET` | Các family/use cases đã thảo luận phải có executable route, scenarios và user-facing limitations; không tự defer để kịp version |
| `PROFILE_GATED` | Core support có thể đầy đủ nhưng claim venue/historical chỉ được promote khi đúng profile/data/fixtures |
| `EXTENSION_GUARDED` | Capability gap ngoài target hiện tại phải có schema boundary và fail-fast; không tự nhận đã executable |

**Candidate release matrix phải freeze tại Q121-01.** Không tự đổi một RELEASE_TARGET thành EXTENSION_GUARDED sau khi gặp implementation khó. Scope change cần record, lý do, tác động, owner approval và retention những tests đã thất bại. Trước baseline mapping, các statuses dưới đây là *targets*, không phải trạng thái QuantBT đã có.

| Nhóm | Mức đề xuất | Nội dung phải đạt |
|---|---|---|
| Spot, explicit debt, linear/inverse contract primitives | CORE_REQUIRED | Cash/inventory/units/fees/claims/carry không trộn semantics |
| Funding, basis, calendar, spot–perp, stat-arb pair, basket | RELEASE_TARGET | Actual-fill execution và continuous account; endpoint/WFO compatibility |
| N-leg/triangular, prefunded cross-venue, receipt–debt–hedge | RELEASE_TARGET | Graph quantities, partitions, financing và residuals; issue70 không đóng bằng schema |
| Market/limit, stop, TIF, post/reduce-only, partials/amend/cancel | CORE_REQUIRED | Matching/state/quantity/risk semantics theo supported matrix |
| BBO-k, bracket/OCO, chase, iceberg, trailing, TWAP | RELEASE_TARGET | Generic policies executable; native venue mappings PROFILE_GATED |
| European option packages + spot/perp hedge | RELEASE_TARGET | Premium, payoff/units, expiry/fixing và shared ledger; quote/settlement conventions explicit |
| PM/risk-unit framework và basic scenario profile | CORE_REQUIRED | Joint valuation/risk, debt/open-orders/reservation; no fixed offset shortcut |
| OKX exact historical PM, native RFQ/Nitro | PROFILE_GATED | Version/applicability/data/fixtures riêng; no public-print fill guarantee |
| American assignment, physical delivery và quanto variants | PROFILE_GATED | Chỉ bật subtype có lifecycle/payoff fixtures; reject unsupported subtype trước run |
| AMM/DEX, chain reorg, bridge/flash-loan, full LP mechanics | EXTENSION_GUARDED | Bảo vệ generic architecture; không giả CLOB hoặc NAV replay là support |
| Corporate actions, coupons, complex deliverables, ETF creation | EXTENSION_GUARDED | Generic entitlement/transform/schedule interfaces; profiles thật cần scope riêng |
| APF standard evidence, dependence, marginal tests, replay bridge | RELEASE_TARGET | Dùng được từ folder/frames/notebook/portal wrapper; no score mutation |

Mọi row executable còn cần `finance_fidelity`, `execution_fidelity`, `coverage` và `maturity` riêng. “Core domain certified trên synthetic fixture” không đồng nghĩa historical venue-exact. Thiếu external data không chặn viết deterministic oracle; nhưng chặn claim sử dụng data thật đó.

## 29.4 Economics gaps mới cần đưa vào thiết kế

| ID | Gap/điểm chưa đủ rõ ở V1.2 | Cách bổ sung | Phase |
|---|---|---|---|
| EG-01 | Instrument identity chứa metadata version | Stable identity + versioned definitions; không nhân đôi holdings khi tick đổi | 02 |
| EG-02 | Same timestamp được mô tả như sort key | Causal microsteps + per-source order + deterministic arbitration | 03 |
| EG-03 | Ledger mới dừng ở formulas tổng | Posting catalogue, accrual/settlement/correction và per-event conservation | 04 |
| EG-04 | Settlement chỉ nhấn expiry | Periodic variation settlement, basis reset, pending settlement claims | 06 |
| EG-05 | Spot borrow có rate nhưng chưa rõ recall/liquidity failure | Borrow authorization, quota reservation, recall, forced conversion, repayment waterfall | 05,07 |
| EG-06 | PnL-positive nhưng không có cash trả nghĩa vụ | Currency liquidity ladder, due obligations, spendability và cash-shortfall status | 04,05,07 |
| EG-07 | Negative price/rate/rebate bị validator chung loại | Sign/domain constraints theo field và product, không positive-everything | 02,06,08 |
| EG-08 | Fill correction có tên nhưng chưa contract | Idempotent append-only correction/void; restated vs as-observed views | 03,04,08 |
| EG-09 | Fee tier/rebate/fee-token động | As-of schedules, actual volume tiering, minimum/rounding và debit availability | 04,08 |
| EG-10 | Termination/delist/halt/auction | Trading-status/lifecycle events; giữ mark/obligations, không zero position | 06,08 |
| EG-11 | Collateral và venue concentration cùng common shock | Joint risk plus withdrawal/borrow/peg/liquidity stress; no invented correlation certainty | 07,11,14 |
| EG-12 | Atomicity, cash settlement và finality bị hiểu chung | Ba levels explicit; matched fill không tự làm asset spendable ở venue khác | 05,11 |
| EG-13 | Implied/synthetic spread và native spread dùng cùng liquidity | Separate books/quote lineage; resource graph chặn double-consumption | 09,11 |
| EG-14 | Cross-currency/inverse hedge lấy ratio đơn giản | Exposure Jacobian/declared factor units, actual quantities và debt sensitivity | 06,07,11 |
| EG-15 | Repo tổng quát nhưng chưa rõ DEX/LP/bridge boundary | Interfaces và safe rejection; không full on-chain engine trong đợt này | 02,11,12 |
| EG-16 | Data-gap/censored run trông như alpha không trade | Health state/coverage, tradability và reporting statuses riêng | 03,09,13 |
| EG-17 | Terminal price/last trade dùng như settlement oracle | Fixing/settlement source + publication/effective time; incomplete nghĩa vụ giữ nguyên | 06,12 |
| EG-18 | Economic correction thay retrospective decisions | Knowledge-time history bất biến; explanatory restatement là revision khác | 03,13,14 |

Đây là đánh giá thiết kế bổ sung, không phải 18 bugs đã xác nhận trên source. Các nguyên tắc đã có được hoàn thiện, không tạo modules trùng.

## 29.5 APF gaps mới cần đóng

| ID | Bổ sung | Tại sao cần | Phase |
|---|---|---|---|
| AF-01 | Mandate/primary endpoint/decision scope | “Tốt hơn portfolio” cần baseline, nguồn vốn, risk limits và horizon | 13,14 |
| AF-02 | As-of eligibility vs retrospective replay | New alpha hiện nay không mặc nhiên đã tồn tại trong lịch sử | 13,14 |
| AF-03 | Return clocks, stale marks và activity masks | Zero/missing/closed-PnL-only làm corr thấp giả | 13 |
| AF-04 | Identifiability và effective independent support | Nhiều bars không thay nhiều episodes; clones/overlap không tăng evidence | 14 |
| AF-05 | Economic materiality + confidence + null controls | Không significant không chứng minh no contribution; high MI không là bad hedge | 14 |
| AF-06 | Multiple candidate/weight/recipe attempts | Portfolio-fit search là một selection layer mới | 13,14 |
| AF-07 | Capital capacity curve và crowding | Small-size backtest không certify marginal benefit ở size lớn | 14,15 |
| AF-08 | Opportunity-cost controls cho vốn/margin/borrow | Diversification benefit có thể chỉ là giữ cash hoặc thêm leverage | 14 |
| AF-09 | Conditional/tail/factor risks và missing common exposure | Pairwise return heatmap chưa cover collateral, venue, funding unwind | 14 |
| AF-10 | Defined metric aggregation and multi-currency views | Log normalization không thay financial arithmetic hoặc FX risk | 13,14 |
| AF-11 | Joint replay cho reactive/shared risk | Tapes từ standalone runs chưa chắc replay đúng policy ở shared capital | 14,15 |
| AF-12 | APF lifecycle theo portfolio snapshots | Verdict không vĩnh viễn; pool/risk policy/data revision đổi thì cần requalify | 13,14,16 |

---

<a id="v13-economics"></a>
<a id="chapter-30"></a>
# 30. Canonical economics và state-transition specification

## 30.1 Identity: stable economic entity khác definition revision

Thay conceptual key ở §4.3 bằng contracts:

```text
InstrumentId = stable venue/entity/product identity, không chứa metadata revision
InstrumentDefinitionId = instrument_id + effective interval + content digest
AssetId = economically distinct asset/issuer/network identity
PhysicalPositionKey = account_id + instrument_id + position_side
AttributionBookKey = physical scope + alpha/book/lineage attribution
EventReference = entity_id + definition_id + profile_id + data_revision
```

Tick, lot, fee schedule hoặc trading status đổi không tự tạo một instrument/position mới. Redenomination, contract replacement hoặc economic migration thật sự phải có explicit transformation event. Historical fills dùng definition lúc execution; pending orders được revalidate theo effective rule/venue policy, không rewrite fills cũ.

Books không tự sở hữu custody/margin khác physical account. Với netting mode, virtual long/short books cùng reconcile một net physical position; attribution policy ghi rõ external versus internal fills, assigned execution costs và financing. Không nhân available collateral khi split một alpha thành hai aliases.

## 30.2 Operation state transitions dùng chung

Mỗi mutation phải có:

```text
operation_id / causation_id / correlation_id
account/scope + source/destination when applicable
instrument/asset definition versions
preconditions + requested amounts/units
preview/reservation effects
accepted actual outcome
postings + valuation effects + risk invalidations
observed_at / economic_at / available_at / settled_at
idempotency/correction references
```

Một command thành công ở gateway không phải một financial posting. Asset transfer, debt principal, reward, option premium và sale proceeds là loại operations khác nhau. Policy có thể compose chúng, không gán tất cả thành `PnLAdjustment`.

### 30.2.1 Posting catalogue tối thiểu

Notation: `A` owned assets, `D` principal debt, `I` accrued interest payable, `Rec/Pay` other receivable/payable; signs dưới đây là signed changes, không giả một accounting standard duy nhất. Monetary valuation chỉ cộng những terms không chồng lặp.

| Operation | Required mutation | NAV/PnL effect tại constant prices, không phí khác | Gate |
|---|---|---|---|
| Borrow principal b | A_ccy += b; D_ccy += b | 0 | Capacity/rate authorization, known currency |
| Accrue interest i | I_ccy += i | −FX*i | Accrual law/idempotency; I là liability |
| Capitalize interest i | D += i; I -= i | 0 tại event capitalization | Chỉ khi profile cho phép; expense đã accrued |
| Pay accrued interest i | A -= i; I -= i | 0 tại payment | Spendable funds; không expense lần hai |
| Repay principal b | A -= b; D -= b | 0 | Priority/minimum/rounding theo debt contract |
| Reserve/unreserve | Available ↔ Reserved | 0 | Total owned asset không đổi |
| Spot buy q at p | A_base += q; A_quote -= q*p; fees riêng | MTM difference theo actual fill và mark, trừ fee | Không ghi derivative UPL cho cùng spot inventory |
| Spot sell q at p | A_base -= q; A_quote += q*p | Giá trị mark và basis attribution nhất quán | Short chỉ nếu liability/borrow contract hợp lệ |
| Linear derivative open | Position += actual contracts; margin reservation đổi; fee posted | Không debit full notional thành asset trừ product có cash exchange | UPL theo mark; risk collateral không phải expense |
| Derivative close/reversal | Realize closing part; update basis; open residual | Price PnL và fee đúng một lần | Zero-crossing và signed lots |
| Periodic variation settlement | UPL component → cash/Rec/Pay; reset eligible basis | NAV invariant tại cùng mark | Không làm qty flat, không kết thúc campaign |
| Option purchase | Cash -= premium*units; option inventory/value tăng | Mark–premium minus fee | Premium không bị expense rồi lại thêm full option value |
| Option sale | Cash += premium*units; short option liability/value tăng | Như above theo signed exposure | Credit không tự là profit |
| Yield accrual | Rec_reward += entitlement | +value theo valuation contract | Không spend trước available |
| Reward payment | Rec -= paid; A_reward += paid | 0 tại cùng mark | Different recipient account và transfer được giữ |
| Rebase | Quantity transforms theo profile | Economic entitlement/loss, không external flow | Không double yield qua adjusted prices |
| Share conversion growth | Units giữ; claim/unit đổi | Valuation effect | Không thêm same reward cashflow |
| Redemption request | Inventory locked hoặc chuyển sang claim representation | 0 nếu cùng value và không fee | Chọn một representation; không cộng cả hai |
| Redemption settle | Claim giảm; underlying available tăng | 0 trừ fees/basis changes | Partial claims còn lại tồn tại |
| Internal transfer | Source available → in-transit claim → destination | Aggregate NAV invariant trừ fee/FX/loss | Same asset counted once; scope external flows riêng |
| Fee/rebate | Debit/credit đúng currency, event và rounding | −/+economic value | Rate sign theo profile; không ước fee là actual |
| Dividend/coupon entitlement | Receivable hoặc short manufactured-payment payable | Income/expense theo economic policy | Ex/record/pay timestamps riêng; guarded profile |
| Write-down/ADL/forced conversion | Explicit loss/position transformation/actual exchange | Theo events; không epsilon-clamp NAV | Không claim venue-exact nếu synthetic stress |
| Fill correction/void | Linked reversal + corrected postings | Net difference, not another independent fill | Late receive không làm strategy biết quá khứ mới |

Quan trọng: bảng là *financial mutation contract*. Double-entry implementation có thể dùng balancing accounts; không yêu cầu tổng quantities của currencies khác nhau bằng0. Conservation phải theo units và valuation/transaction boundaries phù hợp.

## 30.3 Periodic derivative settlement, basis và cash liquidity

Reference fixture cho linear daily-cash-settled derivative:

```text
Initial wallet 1.000; long1; entry/basis100.
Mark110 → UPL10; economic equity1.010.
Cash-settle10 và basis110 → wallet1.010; UPL0; equity1.010.
Mark105 → UPL−5; equity1.005.
Close105 → wallet1.005; UPL0; equity vẫn1.005 (bỏ phí).
```

Một settlement event không phải close trade, không tự tăng fill count hoặc khởi tạo campaign mới. Với delayed cash payment: recognized amount chuyển thành Rec/Pay, cash chỉ đổi ở settlement; equity có thể ổn nhưng cash available chưa đủ trả obligation khác.

CME mô tả settlement variation là cash mark-to-market của futures; reference này giải thích vì sao engine cần capability periodic settlement, không buộc mọi derivative dùng cùng convention [V13-S01]. Inverse settlement phải dùng đúng native payout formula và basis reset; không tái dùng linear difference.

Cost-basis convention, realized-versus-unrealized attribution và settlement-basis convention tách trường. Average-cost/FIFO differences có thể đổi realized attribution; total NAV trên cùng fills/marks vẫn phải reconcile theo contract.

## 30.4 Currency liquidity ladder và capital claims

NAV đủ không bảo đảm currency để thanh toán đủ. Tại horizon h, một projection mô hình có thể dùng:

\[
L_c(h)=A^{spendable}_{c,t}+Inflow^{eligible}_{c,(t,t+h]}
-Outflow^{due}_{c,(t,t+h]}-Reserved_{c,(t,t+h]}.
\]

Không trừ reservation hai lần nếu `A_spendable` đã loại reservation đó; implementation phải chọn một representation canonical. Forecast inflows, approved borrowing và uncertain receivables là scenarios, không actual cash. Market/collateral conversion chỉ khả thi khi có route/price/capacity/arrival.

Dữ liệu cần thêm vào preflight: debt maturity/callable flags, repayment currency, settlement delay, transfer finality, payout availability, collateral eligibility của locked claim. Phân loại:

```text
SOLVENT_AND_LIQUID
SOLVENT_BUT_CURRENCY_SHORTFALL
MARGIN_BREACH
BORROW_RECALL_PENDING
SETTLEMENT_PENDING
BANKRUPT_OR_UNRESOLVED_DEFICIT
```

Đây là model statuses, không legal-solvency opinion. Không tự liquidate theo một ratio chung khi việc đúng cần forced repayment hoặc currency conversion. OKX phân biệt borrowing, interest-free quota và forced repayment; current profile không tự đại diện historical rules [V13-S02].

## 30.5 Nonlinear exposure và notional conventions

Risk-factor exposure tổng quát là đạo hàm của **toàn economic value trong cùng numeraire**, tại fixed actual positions/liabilities:

\[
\Delta_f=\frac{\partial V_R(q,A,D,Rec,Pay; x)}{\partial x_f}.
\]

Chỉ cộng Greeks sau khi chuyển về cùng factor/unit. Debt được trừ; collateral haircut không phải delta. FX cross terms và mark-conversion terms không được bỏ vì một leg quote bằng coin.

Với inverse fixed quote-face-value contract, unrealized PnL native có thể dùng §6.2; reporting delta còn phụ thuộc việc wallet/UPL được quy đổi theo price. Không lấy derivative của native PnL rồi gọi đó là toàn portfolio USD delta. Nếu analytic Greeks chưa support, finite differences có step/error policy và không sử dụng future market information.

Package neutrality cần khai báo axis: base quantity, quote notional, delta, beta, vega, duration hoặc inventory budget. Một contract không có meaningful positive spot price, như quoted spread, không dùng `qty = notional / spread_price`; dùng leg gross notionals, explicit units hoặc risk budget.

## 30.6 Price/rate/fee domains và precision

`PriceDomain` là product metadata:

```text
STRICT_POSITIVE       # khi reciprocal/log payoff thật sự đòi hỏi
NONNEGATIVE          # ví dụ option mark/payoff bằng0 có thể hợp lệ
SIGNED               # quoted spread hoặc product cho phép giá âm
BOUNDED              # payout/index contracts cụ thể
```

Không suy từ tên `option` rằng mọi quote convention có cùng domain. Fee có thể rebate âm; funding có thể âm. Borrow rate âm chỉ được chấp nhận nếu policy định nghĩa, không tự hưởng lợi nhờ parser không validate. Absence, zero và negative value là ba trạng thái khác nhau.

### Numerical policy tối thiểu

| Quantity | Representation quyết định ở Q121-02 | Assertion |
|---|---|---|
| IDs/counts/lot counts | Integer exact | Không tolerance |
| Price/quantity constraints | Integer ticks/lots hoặc rational-grid conversion | Sau quantize phải exact feasible |
| Native-currency posted amounts | Currency quantum + rounding mode; intermediate precision explicit | Same posting sequence phải same booked amount |
| Pricing/Greek/scenario values | f64 hoặc native type hiện có với finite checks | Abs+relative tolerance được khóa theo unit/scale |
| Accumulations | Stable reduction order/compensated sum khi cần | Worker-count invariance trong registered tolerance |
| Exports | Decimal string hoặc scaled integer cho exact amounts, floats typed cho analytics | Không NaN/Inf trong JSON; null có reason |

Rounding không được trì hoãn sai layer. Hai fills có fee minimum có thể tốn phí khác một fill gộp; split-fill invariance chỉ hợp lệ khi fee/rounding assumptions cho phép. Dùng integer-lattice common quantities cho ratios hợp lệ; nếu exact common lot quá lớn, coordinator báo residual/size infeasible, không nới lot step.

## 30.7 Causal clock: xử lý theo partial order, không theo tên venue

Ràng buộc trước tie-break:

1. Source-sequence ordering trong một stream không được đảo.
2. Causation dependency: fill sinh hedge command thì hedge không thể xuất hiện trước fill.
3. Availability: strategy chỉ nhận observations/feedback tại `available_at/received_at`.
4. Boundary contracts: funding, mark, expiry, trigger, cancel-effective có priority được đăng ký cho profile.
5. Action-generated events tại cùng timestamp đi vào microstep sau cause; giới hạn microsteps chặn loop vô hạn.

Đề xuất internal event identity:

```text
economic_ts, availability_ts, source_sequence, event_class,
causation_id, microstep, scope, stable_event_id
```

Dùng topological/phase-compatible ordering rồi mới deterministic tie-break cho events độc lập. Không dùng account/venue string đứng trước phase/cause làm thứ tự kinh tế. Khi chronology vật lý không đủ biết, chọn modeled tie-break contract và disclose uncertainty, không claim actual simultaneous truth.

Ví dụ required: venue B sort lexically trước A; primary fill ở A sinh hedge B cùng timestamp trong zero-latency model. Trace vẫn phải primary-fill → strategy/parent-response → hedge-arrival → hedge-fill. Thêm latency dương thì hedge nằm ở timestamp tương lai.

Nautilus là reference về exchange processing, callbacks và command draining; QuantBT phải giữ semantics của chính nó và version các khác biệt, không copy ordering ngầm [V13-S03].

## 30.8 Corrections, restatement và retained knowledge

`FillCorrected`, `TradeBusted`, `FeeAdjusted`, `CashflowRevised` tham chiếu original event/revision. Hai modes:

- **As-observed replay:** correction chỉ được biết tại receive time; future decisions không thấy corrected past trước đó.
- **Restated analysis:** tạo accounting revision để giải thích lịch sử đã sửa; không sửa immutable decision tape, không gọi đó là original causal run.

Không có blanket “terminal order thì bỏ mọi fill”. Ngược lại, duplicate cumulative reports không tạo fills mới. Phải map source cumulative quantities, incremental quantities và execution IDs trước commit. Corrected price cùng execution ID không bị drop như duplicate content nếu revision hợp lệ.

Nếu correction làm positions/margin khác, recorded-fact replay ghi discrepancy và applied correction theo contract; không rerun strategy quá khứ rồi trộn commands mới vào observed history. Recovery từ checkpoint phải include account, orders, cashflow cursors, RNG, metric states và knowledge watermark.

## 30.9 Package graph là graph của resources và obligations

Mỗi node có preconditions, input resources, actual outputs, due time, failure modes và compensation policy. Các cạnh biểu diễn **quantity, settlement, availability và risk dependencies**, không chỉ thứ tự gửi orders.

```text
Borrow → Spot purchase → Stake/receipt → Collateral eligibility
                    ↘ Hedge execution ↔ Residual control
Funding/borrow clocks chạy song song
Redeem/transfer → Repay → Final account close
```

Một cycle lặp phải có step budget/capacity contract; không vô hạn cùng timestamp. Re-use resources theo actual available state, không requested theoretical outputs.

**Ba atomicities tách biệt:** matching atomicity, accounting transaction commit, settlement/finality. Một database commit atomic không tạo venue atomic fills. Một atomic matched spread vẫn có partial parent remainder. Một on-chain transaction atomic trong một domain không làm CEX leg hoặc cross-chain transfer atomic.

Hedge commitments gồm filled và working/in-flight quantities. Cho sign convention nhất quán:

\[
q_{hedge,new}=q_{target}-q_{filled}-q_{committed,eligible}.
\]

Pending cancel chỉ được giải phóng commitment ở effective event; late fills phải reconcile parent target. Hedge order với requested quantity không được nhận PnL/funding trước fill. Partial protection và risk escalation khác full hedge completion.

## 30.10 Những domain mới có ý nghĩa nhưng phải được giới hạn bằng capability

### A. Borrow recall, withdrawal suspension và counterparty stress

Thêm explicit scenario events để kiểm cash/liability/hedge response khi loan bị recall, venue khóa withdrawal, collateral discount đổi hoặc redemption delay kéo dài. Không suy xác suất default từ một scenario do user nhập. Giữ remaining assets/claims ở đúng legal/venue scope; không tự net giữa các sàn.

### B. Trading halt, delisting và early termination

Khi ngừng nhận orders, funding/interest/valuation và nghĩa vụ có thể tiếp tục theo profile. Không zero returns vì không có trades; không settle bằng last close nếu product đòi fixing khác. Auction/early termination chưa implement phải reject required capability, không dùng continuous CLOB fallback.

### C. Corporate actions/redenomination và short obligations

Generic transformation interface cần bảo toàn value theo synthetic zero-cost fixtures: quantity ×k, per-unit basis/price ÷k; debt/locked/open-order treatment khai báo riêng. Dividend/coupon ex-date, record-date và pay-date là entitlement events. Đây là extension boundary cho non-crypto hoặc token migrations; full equity/corporate-action venue support không được claim trong release nếu chưa có profile/data.

### D. AMM/DEX và LP hedging

AMM là reserve/tick-liquidity mechanism, không phải CLOB có BBO giả. Một constant-product synthetic model có thể dùng:

\[
\Delta y=\frac{y\,\Delta x(1-f)}{x+\Delta x(1-f)},
\]

nhưng đây không đại diện toàn bộ concentrated-liquidity/fee-token/hook models. LP inventory, fee entitlements, range changes và gas là economic states riêng. Uniswap docs phân biệt pools và liquidity ranges theo versions; chỉ dùng làm requirement reference [V13-S06].

Q121-12 phải inventory và ghi `UNSUPPORTED_AMM_PROFILE` nếu request cần những capabilities chưa triển khai. Không bắt full chain simulator vào critical path V1.2.1. Một future adapter muốn promote phải có reserve/tick state, event ordering, fees và oracle độc lập.

### E. On-chain confirmation, gas và bridges

Đối với extension này, submitted/pending/included/finalized/reverted là các trạng thái khác nhau. Failed/reverted trade có thể vẫn phát sinh gas theo chain contract; bridge transfer có in-transit claim và finality delay. Ethereum docs phân biệt submission/inclusion/finality [V13-S07]. Không dùng UTC transfer timestamp duy nhất để cấp cash tức thời ở venue đích. Public chain history không tự cho biết private mempool arrival hoặc MEV outcome.

### F. Options exercise/assignment và deliverables

European cash settlement là mandatory target profile khi declared. Early exercise/assignment và physical delivery chỉ bật theo explicit exercise policy/events. Contract count, deliverable quantity, strike/premium/settlement currency và native quote units được giữ. Option hết hạn không tự đóng perp hedge; exercise có thể tạo spot/debt/fees và margin event mới.

Không dùng “riskless arbitrage” làm test assertion tổng quát. Conversions, carry và option parity chỉ là exact identities trong assumptions được ghi; borrow, funding, basis, settlement/credit/liq risks và transaction costs vẫn tồn tại.

## 30.11 Financial oracle trace tối thiểu và tiêu chí đúng

Mỗi golden fixture có:

```text
initial state + typed profiles
ordered input event tape
expected intermediate account/order/reservation states
native-currency postings và reporting valuations
expected risks/cashflows/terminal residuals
explicit numeric contract
```

Phải có expected amounts, không chỉ `funding != 0`. Kiểm first divergence theo event/operation ID. Gate không được nới tolerance để che sai unit hoặc reorder. Một fixture pure account dùng supplied fills chỉ certify accounting; matching fixture phải phát actual fills từ commands và market tape.

Giữ independent Python/reference arithmetic ngoài production engine code. Rust và Python production cùng import một helper không tạo independence. Không sửa alpha thật để bỏ domain khó chỉ nhằm làm oracle pass.


---

<a id="v13-rust"></a>
<a id="chapter-31"></a>
# 31. Rust, public-path contracts và nghiệm thu hiệu năng

## 31.1 SourceBindingMap trước khi thiết kế thêm crate

Q121-01 phải xuất `source_binding_map.json` với một row cho từng requirement. Fields tối thiểu:

```json
{
  "requirement_id": "R-ACCT",
  "baseline_commit": null,
  "existing_public_entrypoints": [],
  "resolved_runtime_symbols": [],
  "financial_authority_symbols": [],
  "existing_tests": [],
  "disposition": "SOURCE_INSPECTION_REQUIRED",
  "reuse_action": null,
  "new_contract_refs": ["30.2", "30.3"],
  "affected_protocols": [],
  "first_divergence_evidence": null
}
```

Null trong template không được giữ khi phase tuyên bố đã map source. Path names trong tài liệu là conceptual boundaries; implementer ghi actual module/function/crate + line/commit, không tạo filenames cho giống sơ đồ. Các phần đã làm đúng kết thúc `VERIFIED_EXISTING` với tests, không rewrite.

## 31.2 Dependency và mutable ownership

| Boundary | Inputs | Mutable authority | Output |
|---|---|---|---|
| Preflight/compiler | Typed request, manifests, profile versions | Prepared-plan builder, trước run | Validated immutable plan, IDs, capabilities |
| Session scheduler | Market/financial tapes, commands | Một owner cho causal event order trong session | Ordered state transitions |
| Execution | Arrived commands, market state, constraints | Orders/tasks + run-local liquidity | Actual order/fill events |
| Account/lifecycle | Actual fills/events, product ops | Assets/debt/claims/positions/journals | Valuation inputs, balances, attributable PnL |
| Risk | Account snapshot, prices, profiles, proposals | Risk-unit caches theo revisions | Preview/reservations/actions, không sửa facts |
| Package | Target/graph/policy + actual events | Parent resources/leg state/residual | Commands/operations cùng session |
| Metrics | Committed economic events | Online reducers + audit writer | Score/compact/audit views |
| APF | Sealed result snapshots + analysis plan | Analysis-local buffers/cache | Read-only dossier/replay request |

Không có một “arbitrage cash” khác để cộng vào portfolio cash. Không có shadow Python ledger để cung cấp callback context. Không giữ một global mutex quanh mọi independent candidates chỉ để đơn giản hóa ownership.

Conceptual Rust interfaces, **không là API đã có**:

```rust
trait FinancialOperationModel {
    fn preview(&self, ctx: &ReadContext, op: &Operation)
        -> Result<ValidatedProposal, DomainError>;
    fn commit(&self, state: &mut AccountState, outcome: &ActualOutcome)
        -> Result<PostingBatch, DomainError>;
}

trait ExecutionModelFactory {
    fn create(&self, spec: &ExecutionSpec, scenario: ScenarioKey)
        -> Result<Box<dyn SessionExecutionModel>, DomainError>;
}

trait RiskModel {
    fn assess(&self, snapshot: &RiskSnapshot, proposal: Option<&ValidatedProposal>)
        -> Result<RiskAssessment, DomainError>;
}
```

Không bắt dùng virtual dispatch trong hot loop. Generic/enum dispatch có thể resolve một lần ở prepare; interfaces trên mô tả responsibilities. Public API 0.x, command schema, result ABI, core/native handshake và package versions phải version riêng, không nhập thành một số chung.

## 31.3 Session-local state, caching và reset

Immutable share: market/event/profile tapes, instruments, schema, strategy-independent preprocessing. Mutable per scenario: balances, debt, reservations, orders, queue consumption, cashflow cursors, RNG, metrics, callback projections.

Risk/valuation caches có invalidation keys theo:

```text
mark/FX version
position/debt/claim version
wallet/reservation version
product/fee/risk profile version
settlement/entitlement cursors
```

Position không đổi nhưng FX/mark/borrow accrued đổi thì NAV/risk có thể đổi. Mọi incremental path có full-recompute oracle trên tiny fixtures.

Session reset phải tương đương fresh session sau success, reject, liquidation, cancel, callback exception và high-churn run. Capacity reuse không cho phép old Python views nhìn state của candidate sau. Epoch-based reset chỉ dùng khi generation/ownership được chứng minh, không tự bỏ cleanup của resources đang leased.

Cache identity gồm execution/sizing/timing/account/fee/funding/risk/liquidity contracts, initial state, instrument/rule revisions, strategy code/params hoặc intent hash, data snapshot, randomness, request retention và report semantics. Output score cache không tự đáp ứng audit request. Cache hit phải trả lineage và giữ trial IDs độc lập.

## 31.4 Python–Rust co-runtime và staged commands

1. Context tại callback boundary phải consistent với **những feedback đã available**, không future exchange state.
2. Data read view có ownership: immutable snapshot, leased buffer không overwrite hoặc checked proxy. Raw ndarray/memoryview đã escape không được “bảo vệ” chỉ bằng wrapper-generation token.
3. Staged commands reset valid length trước callback; callback raise thì discard toàn staged unsubmitted batch.
4. Callback return bình thường: structural validation theo batch contract; business accept/reject của từng order vẫn giữ venue policy. Không biến mọi commands thành all-or-none package.
5. Không retry dirty Python strategy state nếu không có lifecycle/snapshot contract hợp lệ.
6. Native parent algorithms chỉ gọi strategy khi declared wake/decision contract cần; không callback Python từng child reprice nếu một policy đã đủ mô tả.
7. Không await/spin native worker trong khi giữ GIL/engine locks mà worker cần để callback. PyO3 detach/lock ordering phải map đúng version dùng trong wheel [V13-S04].

GIL counters gồm outer entries, Python callbacks, native getters, writer crossings và attach/detach observations nếu đo được. `native_entry_calls=1` không chứng minh mọi quyết định native. Free-threaded Python không là prerequisite và không tự được bật trong upgrade này.

## 31.5 Transaction, failure và persistence semantics

- **Before commit:** lỗi validation/risk có thể rollback proposed state/reservation/liquidity preview.
- **After committed fill:** dùng compensating operations/corrections; không xóa fill để làm account đẹp.
- **After invariant failure:** session có `POISONED` state; không reuse nếu recovery chưa chứng minh.
- **Cancellation:** check ở safe boundaries; result có committed watermark, outstanding obligations và partial artifact index; không success certificate.
- **Panic/FFI:** không unwind Rust panic qua unsupported boundary; map lỗi typed và retain first-divergence evidence. Không dùng abort chỉ để benchmark nhanh.
- **Crash/audit:** manifest commit atomic; không trả successful audit result trước mandatory chunks durable. File chunks có checksums; digest không thay missing data.

Resume/checkpoint chỉ được promote khi toàn state contract được serialized/validated. Không thêm prefix-cache mechanism mới chỉ vì tên phase; reuse runtime có sẵn và certify actual behavior.

## 31.6 Route-level fast paths

| Workload | Đường nên giữ | Không được làm vì speed |
|---|---|---|
| Exogenous targets | Direct target delta + financial primitives | Ép mọi rebalance qua generic Python order objects |
| Simple brackets | Specialized compiled intrabar | Bỏ trigger/partial/protection semantics để ép pct_equity |
| Funding/basis nhiều trials | Prepared native account/carry evaluation | Aggregate events khi position/currency entitlement không tương đương |
| Reactive orders | Co-runtime + actual feedback, delta projection | Replay stale tape khi fills/risk/capital khác |
| Multi-leg/algo | Rust task/package state, shared liquidity | Parallel legs làm đổi reservations/event order |
| Risk scenarios | Batch/SIMD repricing độc lập | Reorder economics hoặc dùng fast-math ngoài tolerance |
| APF | Read artifacts, incremental numerical panels | Re-backtest mọi alpha chỉ để tính corr |

Một financial operation có thể có specialized storage/methods, nhưng phải cùng equations và oracle. Sự nhất quán không bắt một mega-account struct cho fast single-symbol route.

## 31.7 Hiệu năng: đăng ký budget, không promise multiplier

Ba comparator bắt buộc:

```text
B0: installed package/route user dùng làm baseline, exact artifacts.
B1: current pinned source cùng public contract, Python/reference nếu applicable.
B2: candidate Rust/public route.
```

Performance gates chỉ áp cho **same workload, economic semantics, fidelity, retention và resource budget**. Với fixed defects làm changed economics, dùng legacy reproduction comparison và corrected-contract comparison riêng; không giữ bug để đạt speed.

**Default đề xuất để Q121-01 freeze hoặc thay bằng ADR trước patch:** existing fast-path median E2E ratio ≤1.05 và p95 ratio ≤1.10; working RSS ≤1.10 so baseline trên host ổn định. Đây là policy proposal, không số đã đo và không trần cho new economics khác workload. Short noisy workloads cần paired repetitions/warmup và uncertainty interval; tiêu chí không thể xác nhận thì `INCONCLUSIVE_BENCHMARK`, không PASS.

New multi-currency/PM/package workloads: set absolute resource/latency targets từ pilot trước optimization. Báo scaling theo events/orders/legs/scenarios, không so new full economics với old zero-cost mock như cùng bài toán. RSS gồm native và Python/Arrow buffers; persistent retained artifacts trên disk không lẫn với working memory.

Required timing partition:

```text
load/validate/normalize/prepare
Python decision/context
order/execution algorithms/matching
account/carry/settlement
risk/valuation
metrics
serialization/audit/flush
```

Counters: actual events/bars, fill/command counts, copied bytes, allocations nếu profiler hỗ trợ, reset cost, queue scans, callback crossings, peak/plateau RSS, audit bytes, cache status, fallback reason. No cached-only throughput thay fresh-run benchmark.

## 31.8 WFO Mode 4/5 và diagnostics không được thay methodology

Kế thừa samplers/diagnostics vừa nâng; inventory phiên bản thực. Mode4 per-fold causal và Mode5 full-development calibration có data-role/selection contracts riêng. Không thay optimizer ask/tell/prune ordering, folds, selected parameters hoặc metric definitions do thêm backend.

Fast screening và detailed execution đều có thể dùng để chọn candidates. Nếu detailed OOS replay làm thay winner/policy, phải đổi evidence role và version, không giữ claim untouched.

Funding/borrow/events không biến mất ở score mode. Audit retain khác không được đổi financial decisions. Có thể aggregate carry chỉ khi entitlement/quantity/rate/reference price/rounding/currency law chứng minh tương đương.

Selected-audit replay dùng cùng prepared data/contracts/seed/initial state; recording richer diagnostics không thay fills. For stochastic execution, stable RNG event keys không phụ thuộc worker completion order. Independent scenario parallelism và adaptive optimizer scheduling là hai contracts khác nhau.

---

<a id="v13-apf"></a>
<a id="chapter-32"></a>
# 32. APF — Alpha–Portfolio Fit: phần hoàn thiện methodology, contracts và economics

## 32.1 Alias, purposes và API ergonomics

`APF` là alias duy nhất dùng trong plan/phase reports. Tên đầy đủ: **Alpha–Portfolio Fit**. Nó trả một dossier/vector bằng chứng, không tự cho 0–100, cấp vốn, deploy hoặc sửa QBTS.

Bốn purposes:

```text
POSITIONING: candidate giống/khác alpha pool ở đâu?
CONTRIBUTION: candidate thay đổi portfolio dưới policy vốn/risk nào?
REPLICATION: existing alphas/factors có tái tạo được candidate không?
EXECUTION_BRIDGE: research expectation khác actual paper/sandbox/live ở đâu?
```

Một request tiện cho caller:

```python
# API sketch, map vào canonical service layer ở Q121-13; chưa là runnable API hiện tại.
report = diagnostics.apf(
    candidate=RunRef(...),
    references=DirectorySource(...) ,
    portfolio=PortfolioSnapshot(...),
    plan=APFPlan(...),
)
```

Wrapper `apf` gọi qualify→prepare_returns→compare/assess_contribution/compare_execution tùy purpose. Có thể cung cấp `InMemoryEvidenceSource`; không bắt registry DB. Path resolver/authorization ở caller, no portal-specific columns hoặc hardcoded volume path. Heavy outputs trả references; notebook/CLI/service dùng cùng request hash và numerical semantics.

## 32.2 Mandate trước metrics

`APFPlan` cần thêm vào §26.5:

```text
baseline portfolio identity/revision + knowledge cutoff
candidate role: diversifier / return enhancer / hedge / replacement / capacity sleeve
funding rule: proportional replacement / cash / specific sleeve / new capital
primary utility và risk non-inferiority constraints
allocation sizes và deploy/rebalance horizon
transaction/financing/capacity model
comparison purpose, allowed evidence roles
estimators, support rules, train/evaluation windows
multiple-attempt family, chosen before confirmation
```

Không “đánh mọi metrics rồi chọn metric thắng” để quyết candidate tốt. Một tail hedge có thể được chấp nhận với mean drag trong mandate đã ghi; low Sharpe không tự bad. Một redundant alpha có thể có operational redundancy/capacity value nhưng không gọi đó là return diversification.

Kết luận phải kèm: portfolio/version, candidate params/schedule, data/economic contract, size range, sample period và result class. Pool thay constituents hoặc capital policy thì APF cũ vẫn là immutable past analysis, không automatic current verdict.

## 32.3 Return correctness và metric contract closure

Giữ §26 simple/log dual representation. Bổ sung các requirements:

1. One canonical reporting clock và interval boundaries cho từng panel. Không average daily/intraday returns; compound simple hoặc sum eligible log.
2. No-trade nhưng valid MTM khác no-price/stale/backfill. Flat interval có thật vẫn nằm trong unconditional return distribution.
3. Lagged allocated capital và external flows phải có source. PnL divided by margin/gross notional là metric khác TWR.
4. Mọi analysis có numeraire. Native-asset view và reporting-asset view có thể cho dependence khác nhau; không “loại FX” tự động.
5. Active-only dependence là secondary conditional diagnostic, không thay unconditional portfolio return. Conditioning theo activity/fills có thể chọn một subset outcomes và phải ghi rõ.
6. Execution modes và hindsight/observed roles segmented; no future-vintage corrections trong as-of allocator.
7. Frequency sensitivity theo một ladder nhỏ đã đăng ký; không chọn horizon làm corr thấp nhất sau khi nhìn results.

Metrics có recipe version, min support và `undefined_reason`. Sharpe/Sortino/Calmar/PF/ADD/ES được lấy từ canonical metrics module hoặc cùng formula contract, không mỗi APF endpoint viết lại. Portfolio PF không là weighted alpha PF; cash-only variance0 là undefined correlation, không diversification chứng minh tốt.

## 32.4 Similarity không chỉ trên return correlations

APF trả bốn panels riêng:

| Panel | Nội dung |
|---|---|
| Return dependence | Pearson-log default, Pearson-simple comparator, Spearman, registered lead/lag |
| Downside/paths | Baseline stress dates, own-tail ES, co-loss severity, drawdown overlap và recovery |
| Factor/replication | OOS explanatory power, signed beta/residual, feasible replication vs statistical span |
| Implementation footprint | Same-side positions, order-time overlap, venue/collateral, funding/borrow/receipt risks |

Một high-MI negative hedge không bị auto loại. MI không hướng và không thay covariance [V13-S08]. Sparse/zero-return mixtures có activity diagnostic và estimator contract; không thêm arbitrary jitter rồi lấy value lớn làm chất lượng.

Return correlation có thể bị giảm bởi stale/asynchronous valuation. Trước khi nhận diversification, report alignment/staleness và recompute trên một conservative common-clock comparator. Không shift một series bằng future observations để “sửa” correlation. Nhiều identical/overlapping alpha versions không tạo independent strategy count.

## 32.5 Support, selection và uncertainty

Ba cỡ mẫu cần báo riêng:

```text
valid aligned observations
independent-ish temporal/stress episodes theo registered blocking rule
effective candidate/lineage families đã thử
```

Không áp một hard number 30/200 cho mọi statistic. `min_support` là recipe-level, ví dụ ES cần đủ tail observations/episodes và covariance cần effective rank/conditioning phù hợp. Counts ít thì status insufficient, không auto zero/negative verdict.

Paired block resampling phải dùng cùng time blocks cho toàn alpha vector để giữ common shocks. Resampling frozen outcomes chỉ đo outcome uncertainty; muốn uncertainty của allocator learning cần refit/nested protocol hoặc disclose conditional-on-fit. Không mix candidate return dates khác baseline chỉ vì chúng có cùng số rows.

APF thử nhiều candidates, weights, horizons hoặc estimators tạo thêm researcher degrees of freedom. Lưu full attempt ledger; freeze chosen plan trước confirmation. Holm/FDR hoặc bootstrap/max-statistic có thể là optional diagnostics cho declared comparison family, không ép một correction formula vào mọi dependent hypothesis. Một p-value đơn không làm diagnostic trở thành causal alpha proof.

Verdicts tách `INCONCLUSIVE` khỏi `NO_MATERIAL_GAIN_WITHIN_SCOPE`: cái sau cần một economic materiality bound đăng ký và CI/equivalence design đủ để loại bound đó. Không hạ bound sau khi thấy kết quả. Source file đúng không có nghĩa portfolio contribution tốt.

## 32.6 Economics của marginal contribution

Giữ P0/Pcash/Pnew. Bổ sung baseline resource opportunity costs: cash yield, collateral tie-up, reserve buffer, borrow quota, liquidity footprint. Tài sản dành làm collateral cho candidate có thể không còn cấp risk budget cho incumbents; không giữ nguyên tất cả allocation rồi claim same capital.

Independent-sleeve screen:

\[
r_{P,t}=\sum_i w_{i,t^-}r_{i,t}+w_{cash,t^-}r_{cash,t}-c^{alloc}_t.
\]

Weights hiệu lực trước return. Existing fees trong alpha net returns không trừ thêm. Extra allocator/rebalance costs phải có actual order/turnover basis hoặc explicit approximation.

Mean–variance/risk contribution dùng simple-return covariance theo same units/frequency. Shrinkage là regularization, không bảo đảm economic efficacy; Ledoit–Wolf chỉ là một baseline estimator [V13-S09]. MI/log-correlation output không trực tiếp thành covariance matrix. Pairwise missing-data heatmap và optimizer matrix là hai sample contracts.

For fitted optimizer, adding a weight-zero-allowed candidate mở rộng feasible set; in-sample optimum không giảm không chứng minh incremental edge. Report fixed-weight insertion và same-allocator with/without candidate riêng, đánh giá chronological OOS đúng data role.

## 32.7 Contribution surface theo size, không chỉ một weight

Một grid nhỏ có registered `lambda`, capital/risk/funding constraints và cost model. Trả:

```text
net ΔReturn, ΔSharpe/Sortino
ΔMaxDD/ADD/ES/recovery
Δfees/impact/borrow/funding
Δmargin buffer/liquidity/counterparty concentration
Δcompletion/residual risk
feasible/blocked/model-limited status
```

Small-size return screen không đủ claim ở 500k–5M hoặc bất kỳ size khác. Nonlinear sizing/impact/margin/partial fills cần QuantBT joint replay. Native scenario evaluator reuse market/financial tape nhưng không reuse commands khi reactive policy phụ thuộc changed account.

Bỏ một incumbent hoặc cluster phải ghi vốn đi đâu. So candidate với cost-matched shadow/cash control để không nhầm leverage reduction với signal value. Portfolio concentration giảm về label chưa chắc giảm common liquidation/venue/receipt risk.

## 32.8 Tail/CVaR và risk attribution có định nghĩa chính xác

Với losses \(L=-r\), expected shortfall của worst \(\alpha\) mass là average tail, không chỉ quantile. Có thể dùng optimization representation:

\[
ES_\alpha(L)=\min_z\left[z+\frac{1}{\alpha}\mathbb E(L-z)^+\right].
\]

Trong empirical sample cần fractional boundary weights/tie policy nếu tail mass không integer. Return ES và monetary ES là metrics khác units. Short history không tạo exact tail-risk estimate; CI/model assumptions được trả.

Volatility Euler contributions áp dụng ở risk model đã chọn, có signed components và reconcile tổng. MaxDD/path risk không tự có một additive decomposition duy nhất. Netting/cost sharing giữa books cần attribution policy; không gán toàn fee savings cho candidate để làm contribution đẹp.

## 32.9 APF phải có cả positive, negative và null controls

Tối thiểu:

```text
Exact clone: không tạo diversification mới chỉ vì ID khác.
Perfect hedge: MI cao nhưng sign/risk contribution đúng.
Low Pearson + shared tail loss: downside panel phát hiện rủi ro.
Zero-signal/cash dilution: không gọi giảm risk thuần là new alpha edge.
Stale marks: không nhận low-correlation benefit giả.
Independent noise candidate: optimizer không phát chứng nhận edge từ in-sample fitting.
Useful synthetic candidate: pipeline có khả năng nhận additive effect khi có dữ liệu đủ.
Nonlinear shared account: standalone mixture và joint replay được phân biệt.
```

Không ép null fixture có p-value cụ thể với một seed. Test deterministic algebra ở golden layer; empirical estimator calibration dùng nhiều registered random seeds và aggregate false-positive criteria trên synthetic distributions, không chọn seeds pass.

## 32.10 Data-first UX và execution bridge

APF phải hữu ích khi dữ liệu chỉ đủ một phần: trả dependency diagnostics ở Level R, exposures ở Level E và plan_replay ở Level X. Missing fills không block mọi correlation hợp lệ; missing external-flow history block exact-TWR claims chứ không fabricate capital.

Execution bridge tách policy replay từ observed intents và recorded-fill accounting. Một difference report không có intervention/identification design thì gọi explanatory gap, không causal attribution. Actual observed record không bị overwrite bởi modeled reconstruction.

Result export có `apf_manifest.json`, canonical panels, support/coverage, every exclusion, inference recipe, marginal surface, replay refs, Markdown summary, machine-readable verdict. Portal reuse chart-ready arrays; không tự recompute financial metrics bằng JavaScript để cùng run ra hai số khác nhau.

Tuyệt đối không tự ghi allocation vào execution DB, cấp budget, tạo orders, đổi manager approvals hay update alpha score. APF là research/read-model capability; policy approval là việc khác.


---

<a id="v13-phases"></a>
<a id="chapter-33"></a>
# 33. Kế hoạch triển khai 16 phase Q121-01…Q121-16

**Trạng thái tại thời điểm cập nhật V1.4:** tất cả phases vẫn là `PLANNED / NOT_EXECUTED`. Các mục Q121-NN.I và Chương37–43 bổ sung acceptance obligations vào existing WPs; không thêm phase17 hoặc claim các requirements đã pass. Phase assignment là phân việc trong tài liệu theo yêu cầu Bobby, không phải claim implementation đã bắt đầu. Source HEAD và actual branch còn phải pin ở Q121-01.

Chủ trì implementation: agent được Bobby chỉ định (Claude/OpenCode). Reviewer: agent hoặc người khác với implementer khi có thể. Bobby giữ quyền duyệt scope/defaults/release. Không tự gán một agent đã review khi chưa có review receipt. Data agent chỉ nhận data contracts/deltas từ companion, không sửa financial kernel.

## 33.1 Master phase map

| Phase | Nội dung | Dependencies trực tiếp | Links chủ yếu |
|---|---|---|---|
| [Q121-01](#q121-01) | Baseline, five-issue repro và release-contract freeze | Approved source/workspace access | §1–3, §20–23, §29; issues #68–#72; regression context #30/#41 |
| [Q121-02](#q121-02) | Stable identities, typed units và data/profile contracts | Q121-01 | §4–6, §26–27, §30.1/30.6; R-PROD/R-DATA-BOUNDARY; historical companion §9/11/13 |
| [Q121-03](#q121-03) | Rust session, causal scheduler và FFI safety foundation | Q121-01, Q121-02 | §5/9/18, §30.7/30.8, §31.1–31.5 |
| [Q121-04](#q121-04) | Account ledger, valuation, reservations và FillReplay authority | Q121-02, Q121-03 | §7/8/17/27.3, §30.2–30.4, §31.2; issue #69 và closed regression #41 |
| [Q121-05](#q121-05) | Funding, borrowing, yield, conversion và transfer lifecycle | Q121-03, Q121-04 | §9/10/15.7, §30.2/30.4/30.9; #68/#69/#71A |
| [Q121-06](#q121-06) | Product lifecycle, variation settlement và options conventions | Q121-02, Q121-04, Q121-05 | §6/10.6/16/30.3/30.5/30.10; R-PROD/R-OPT |
| [Q121-07](#q121-07) | Margin, collateral, currency liquidity và liquidation policy | Q121-04, Q121-05, Q121-06 | §11/15.4/27.3, §30.4/30.5; #71B/#69 |
| [Q121-08](#q121-08) | Order lifecycle, acceptance, TIF và actual feedback | Q121-03, Q121-04, Q121-06, Q121-07 | §12–13.6, §30.7/30.8, §31.4; closed #30/#41 regressions |
| [Q121-09](#q121-09) | Liquidity, queue, latency và fill/slippage models | Q121-02, Q121-03, Q121-08 | §14/27.4/27.5, historical companion; R-LIQ |
| [Q121-10](#q121-10) | BBO policies, bracket/OCO, trailing, chase và iceberg | Q121-08, Q121-09 | §13/17, R-ALGO; effective-dated OKX profile references |
| [Q121-11](#q121-11) | Multi-leg graph, package coordination, native spread và RFQ | Q121-04, Q121-05, Q121-06, Q121-07, Q121-08, Q121-09, Q121-10 | §15/27.4, §30.9; #70 và #71 |
| [Q121-12](#q121-12) | Arbitrage-family closure và instrument-agnostic conformance | Q121-05, Q121-06, Q121-07, Q121-08, Q121-09, Q121-10, Q121-11 | §15.6/16/29.3/30.10; issues #68–#71 |
| [Q121-13](#q121-13) | APF evidence, archive sources và canonical return service | Q121-02, Q121-03, Q121-04 | §24/26/27, §32.1–32.3/32.10; #72; data companion handoff |
| [Q121-14](#q121-14) | APF dependence, marginal economics và research–execution audit | Q121-13 | §24/26.8–26.10, §32; #72. Joint replay lanes additionally depend on11/12. |
| [Q121-15](#q121-15) | Native performance, WFO integration và full public result closure | Q121-12, Q121-13, Q121-14 | §18/26.12/27.6, §31.6–31.8; Mode4/Mode5 và existing samplers |
| [Q121-16](#q121-16) | Independent validation, package/docs và release-candidate handoff | Q121-12, Q121-13, Q121-14, Q121-15 | §20/22/28, §33–36; toàn issue #68–#72 và closed regressions |

APF data contracts (13) có thể chạy song song với order/package work sau02/03/04. APF analytics (14) không cần đợi mọi advanced profile; **joint-replay completion của14 phải đợi11/12**. Risk phase07 certifies model/planner trên fixed states; order/liquidation execution integration được đóng trong08/11/12. Không đánh partial integration thành full PASS.

## 33.2 Definition of done chung cho mỗi phase

**V1.4 handoff gate:** Q121-01/02 phải đăng ký `acceptance_data_manifest`, `acceptance_coverage_matrix`, `real_strategy_pilot_registry`, `test_execution_plan` và `certification_scope_matrix` theo §37.6. Mỗi capability ghi riêng contract conformance, observed integration và empirical calibration; requirements/conditional guards không được nhập thành executable support. Cross-phase cases có unit status và integration status riêng, không tự đánh full-chain PASS từ helper.

Một phase có thể gửi `PHASE_REVIEW_READY` chỉ khi: scoped tasks được disposition; mandatory tests thực chạy có receipts; new public route hoặc lower-level contract có consumer evidence; first-divergence issues được xử lý; changed behavior có migration; artifacts/digests/reproduce commands có đủ; và báo cáo Markdown + strict JSON theo Chương35. Unsupported/model assumptions phải đúng scope; không dùng chúng để giấu defect. Nếu core source chưa inspect hoặc required data thiếu thì `BLOCKED_*`, không bỏ test rồi PASS.

Mọi work package dưới đây là một đơn vị tracking, **không bắt buộc một Git PR riêng**. Có thể group coherent changes nhưng không gộp numeric rewrite + domain rewrite + public default promotion cùng một patch khó review. Acceptance IDs ở Chương34 là requirements chưa chạy; IDs T/I72/API kế thừa bản trước.

---

<a id="q121-01"></a>
## Q121-01 — Baseline, five-issue repro và release-contract freeze

**Mục tiêu:** Xác định đúng code/wheel hiện tại, phần đã implement và các lỗi còn tồn tại; biến research scope thành một candidate release matrix có thể kiểm toán.

**Dependencies:** Không có phase trước; cần approved checkout và quyền đọc artifacts.
**Traceability:** §1–3, §20–23, §29; issues #68–#72; regression context #30/#41.
**Trạng thái ban đầu:** `PLANNED / TESTS_NOT_RUN / NO_CAPABILITY_PROMOTED`.

### Q121-01.A — Phạm vi và những việc không làm

Chỉ inventory/reproduce và tiny fixtures. Không rewrite modules, đổi defaults hoặc tự publish. Current-source facts phải có commit/line/symbol; không dùng cached docs làm HEAD.

### Q121-01.B — Work packages

| ID | Công việc/cách làm | Acceptance evidence |
|---|---|---|
| Q121-01-W01 — Pin baseline | Ghi approved base SHA, branch/dirty tree, core/native wheels + hashes, Python/Rust/toolchain/locks, imported paths, runtime capabilities. Preserve hiện trạng; không reset/stash/clean tự động. | BaselineManifest đọc được và rerun trong clean process cho cùng identities. |
| Q121-01-W02 — Issue reproduction | Tạo một minimal failing/passing case cho từng #68–#71, actual #72 surface inventory; xem #30/#41 tests để không lùi capability đã đóng. | Mỗi issue có first-divergence/status PRESENT, ALREADY_FIXED, DOC_GAP hoặc NEEDS_REPRO; không giả mọi issue còn lỗi. |
| Q121-01-W03 — SourceBindingMap | Map public endpoint → lowering → runtime → accounting → output; inventory Rust workspaces/samplers/Mode4/5/APF-compatible artifacts. | Có actual symbols cho mọi target; verified-existing paths giữ lại, no duplicate engine. |
| Q121-01-W04 — Scope và ADR freeze | Duyệt candidate ReleaseCapabilityMatrix, exact product/account/order/profile combinations, semantic changes và rollback modes. | Không cấp blanket supports_arbitrage/options; guarded rows có error code và rationale. |
| Q121-01-W05 — Metric/performance baseline | Đăng ký workloads, sample sizes, retention, CPU/RAM budget, economic contracts, no-regression thresholds và test ladder. | Có baseline public-path timings hoặc trạng thái NOT_MEASURED; không hard-code speedup claim. |
| Q121-01-W06 — Source/evidence safety | Tạo evidence root riêng và phase-state registry; seal raw inputs; map historical companion và future DataRequirementsDelta. | Working inputs read-only, không credentials/live actions; owners và reviewer responsibilities rõ. |

### Q121-01.C — Toán học, contracts và conformance

Áp dụng contracts được trỏ trong Traceability; nếu actual source khác, ghi ADR và migration, không tự đổi economics để khớp code cũ. Hand-calculated oracle dùng tiny event tape trước randomized/property tests. Metamorphic prerequisites ở §20.11 và §34 phải giữ.

**Test register cần bao phủ:** T79/T74; R121-15/R121-16; smoke reproductions cho E121-22/29/39 và I72-01. Tests tương ứng chưa có phải tạo failing fixture hợp lệ trước patch.

Mỗi expected output phải có amounts/units/event order/status, không chỉ count tests. Public-helper equivalence chỉ có ý nghĩa khi cùng contract; claims khác fidelity được report chứ không ép parity.

### Q121-01.D — Hiệu năng và cách tránh tests kéo dài

Baseline cold/prepared/full-façade với đúng retained outputs; xác nhận counters có thể đo. Không cần nhiều năm market data cho repro sign/clock.

Test ladder: deterministic tiny → targeted property/differential → short representative pilot → broader benchmark/soak khi phase thật sự cần. Cache chỉ inputs/outcomes có identity tương đương; không cache để bỏ branches lỗi. Collect compute cost và actual visited work.

### Q121-01.E — Deliverables

- `baseline_manifest.json`
- `source_binding_map.json`
- `issue_repro_matrix.json`
- `release_capability_matrix.json`
- `semantic_change_register.json`
- `benchmark_plan.json`
- `phase-report.md/json`

### Q121-01.F — Exit gate

Không source-binding placeholder cho mandatory route. Nếu thiếu repo/wheel quyền truy cập, phase là BLOCKED_SOURCE, không handoff implementation giả. Issues đã fixed vẫn cần regression evidence.

Ngoài gate riêng: `zero known unresolved in-scope correctness debt`; tests NOT_RUN/SKIPPED không thành PASS; compatibility và data limitations có impact cụ thể. Duyệt source ở phase này không tự promote toàn release.

### Q121-01.G — Rollback/compatibility

Chưa có production changes; bỏ workspace thử nghiệm theo permission mà không chạm repo gốc; giữ artifacts và failure evidence.

### Q121-01.H — Báo cáo bắt buộc

Đã đọc/reproduce gì, đâu chỉ từ issue text, mandatory scope nào được khóa, baseline identity và unresolved decision owners.

Dùng common report schema §35.2–35.3, kèm planned-vs-actual, source/artifact identities, tests, evidence, domain conclusions allowed/not-allowed, performance, missing data và next decision. Trạng thái merge/publish tách trạng thái source/tests; không thay rules CLAUDE.md/AGENTS.md mà bổ sung requirements này.

### Q121-01.I — Bổ sung nghiệm thu V1.4: Khóa manifests và scopes

Khởi tạo/freeze kế hoạch năm manifests §37.6, oracle/pilot eligibility, nguồn cấp data và test budgets. Map actual source cho HDA/LEG/ATM/CAU/ECO/ACC và các issues; không giả tên API trong guide đã tồn tại.

**Artifacts bổ sung/tái sử dụng:** `acceptance_data_manifest.json`, `acceptance_coverage_matrix.json`, `real_strategy_pilot_registry.json`, `test_execution_plan.json`, `certification_scope_matrix.json`.

**Acceptance mapping:** ACC-01/09/12; ECO-01/07. Các records PLAN_ONLY không được dùng làm receipts.

Đọc [Chương37–43](#v14-handoff) cùng phase này. Rows còn thiếu data/implementation giữ BLOCKED/NOT_RUN; no unit-only full-chain certificate. Không tăng phase/WP counts, không thay existing scope/defaults, không đòi long L2 để chặn independent economic tests.


---

<a id="q121-02"></a>
## Q121-02 — Stable identities, typed units và data/profile contracts

**Mục tiêu:** Đóng units, stable identities, numeric domains và schema handshake để mọi path đọc đúng sản phẩm và dữ liệu.

**Dependencies:** Q121-01.
**Traceability:** §4–6, §26–27, §30.1/30.6; R-PROD/R-DATA-BOUNDARY; historical companion §9/11/13.
**Trạng thái ban đầu:** `PLANNED / TESTS_NOT_RUN / NO_CAPABILITY_PROMOTED`.

### Q121-02.A — Phạm vi và những việc không làm

Định nghĩa/migrate types ở boundaries, không full fixed-point rewrite. Chỉ create new schema khi existing schema không đáp ứng.

### Q121-02.B — Work packages

| ID | Công việc/cách làm | Acceptance evidence |
|---|---|---|
| Q121-02-W01 — Stable IDs | Tách InstrumentId khỏi definition version, physical position khỏi alpha attribution; thêm asset/issuer/network và account partitions. | Tick update không nhân đôi holdings; alias collisions và missing bindings fail trước run. |
| Q121-02-W02 — Quantity/payoff types | Khóa base/quote/contracts/share/debt units, multiplier, inverse/quanto prerequisites và price/rate domains. | No suffix inference; signed spread và zero option mark hợp lệ khi profile cho phép. |
| Q121-02-W03 — Numeric/rounding policy | Chọn exact lots/ticks/currency quantum, fee/event rounding, overflow/finiteness; common-lot solver và residual tolerance. | Expected common step0.30 cho steps0.06/0.10, no one-epsilon-all-units. |
| Q121-02-W04 — Product/profile registry | Effective/knowledge time, applicability, fee/risk/carry/settlement policy refs; no ticker branches. | Definition revisions immutable; latest-only data thành explicit counterfactual profile. |
| Q121-02-W05 — Data manifest handshake | Đồng bộ consumer schema với historical agent; required fields, sequence/gaps, FX/marks/fixings, max-staleness và observation roles. | Một mini data bundle đủ parse/preflight; thiếu capacity khác thiếu rate và không fill zero. |
| Q121-02-W06 — Migration và errors | Version request/result schemas độc lập public API/native ABI; canonical errors và legacy normalization boundary. | Existing public inputs hoặc migrate rõ hoặc error có actionable fields, không silent semantic change. |

### Q121-02.C — Toán học, contracts và conformance

Áp dụng contracts được trỏ trong Traceability; nếu actual source khác, ghi ADR và migration, không tự đổi economics để khớp code cũ. Hand-calculated oracle dùng tiny event tape trước randomized/property tests. Metamorphic prerequisites ở §20.11 và §34 phải giữ.

**Test register cần bao phủ:** T01–T08/T76/T77; E121-01/02/03/14/23; R121-01/R121-11; API-03/API-07.

Mỗi expected output phải có amounts/units/event order/status, không chỉ count tests. Public-helper equivalence chỉ có ý nghĩa khi cùng contract; claims khác fidelity được report chứ không ép parity.

### Q121-02.D — Hiệu năng và cách tránh tests kéo dài

Normalize/map strings một lần; prepared dense IDs; profile lookup theo effective segments; measure preparation overhead.

Test ladder: deterministic tiny → targeted property/differential → short representative pilot → broader benchmark/soak khi phase thật sự cần. Cache chỉ inputs/outcomes có identity tương đương; không cache để bỏ branches lỗi. Collect compute cost và actual visited work.

### Q121-02.E — Deliverables

- `identity_and_units_spec.md`
- `numeric_policy.json`
- `schema_compatibility_matrix.json`
- `data_capability_contract.json`
- `profile_fixture_catalog.json`
- `migration_examples.md`

### Q121-02.F — Exit gate

Các public inputs được validate trước simulation. Rename-invariance và metadata-change tests đều pass. Không có real historical profile claim khi chỉ synthetic fixture.

Ngoài gate riêng: `zero known unresolved in-scope correctness debt`; tests NOT_RUN/SKIPPED không thành PASS; compatibility và data limitations có impact cụ thể. Duyệt source ở phase này không tự promote toàn release.

### Q121-02.G — Rollback/compatibility

Đổi schema qua versioned adapters; giữ reader của known legacy artifacts; không rewrite source files/datasets in-place.

### Q121-02.H — Báo cáo bắt buộc

Field/units quyết định, incompatible inputs, source profiles validated, schema downgrades bị từ chối và data gaps.

Dùng common report schema §35.2–35.3, kèm planned-vs-actual, source/artifact identities, tests, evidence, domain conclusions allowed/not-allowed, performance, missing data và next decision. Trạng thái merge/publish tách trạng thái source/tests; không thay rules CLAUDE.md/AGENTS.md mà bổ sung requirements này.

### Q121-02.I — Bổ sung nghiệm thu V1.4: Mini packs, units và initial state

Khóa ADP-CORE và consumer packet; lựa chọn observed slices khi có, book completeness/size regions, max staleness, ratio/fee/FX units và opening state theo §37.3–37.5. No symbol-specific equations.

**Artifacts bổ sung/tái sử dụng:** `fixture_catalog.json`, `opening_state_manifests/`, `data_requirements_delta.json`; qualification status cho từng pack.

**Acceptance mapping:** HDA-04/11; LEG-06; ATM-01/06; CAU-03/05/07; ECO-05/08/12; ACC-02/03/11.

Đọc [Chương37–43](#v14-handoff) cùng phase này. Rows còn thiếu data/implementation giữ BLOCKED/NOT_RUN; no unit-only full-chain certificate. Không tăng phase/WP counts, không thay existing scope/defaults, không đòi long L2 để chặn independent economic tests.


---

<a id="q121-03"></a>
## Q121-03 — Rust session, causal scheduler và FFI safety foundation

**Mục tiêu:** Có một event/knowledge ordering đúng, ownership an toàn và runtime có thể hủy/reset trước khi mở thêm stateful domains.

**Dependencies:** Q121-01, Q121-02.
**Traceability:** §5/9/18, §30.7/30.8, §31.1–31.5.
**Trạng thái ban đầu:** `PLANNED / TESTS_NOT_RUN / NO_CAPABILITY_PROMOTED`.

### Q121-03.A — Phạm vi và những việc không làm

Reuse existing FullSession/session/co-runtime nếu có; không tạo một scheduler/pool cạnh runtime đang dùng.

### Q121-03.B — Work packages

| ID | Công việc/cách làm | Acceptance evidence |
|---|---|---|
| Q121-03-W01 — Causal event clock | Thực hiện microsteps và per-source sequence; availability callback view; funding/expiry/cancel ordering versioned. | Cause trước consequence bất kể tên venue; no future HTF or settlement-price visibility. |
| Q121-03-W02 — Session ownership | Pin mutable owners cho order/account/risk/package/metrics; immutable tape share, scenario-local liquidity/RNG. | No cross-trial state hoặc accidental global balance/queue state. |
| Q121-03-W03 — FFI và context views | Implement lease/snapshot ownership, safe raw views, commands staging và per-command business rejection semantics. | Retained view không đổi sau reset; callback raise không submit partial batch; dirty state không retry ngầm. |
| Q121-03-W04 — Failure/cancellation | Typed errors, panic containment, interrupts, microstep/capacity limits, poisoned-session handling và deterministic teardown. | Cancellation trả committed watermark và residual; không success report khi incomplete. |
| Q121-03-W05 — Lock/GIL topology | Document attach/detach và lock order; Python process/Rust worker coordination, no fork-after-pool; deadlock stress tests. | Không giữ GIL/lock chờ worker cần chúng; không claim CPU Python parallel nhờ Rayon. |
| Q121-03-W06 — Replay/checkpoints | Reuse existing checkpoint protocol nếu có; serialize all state/cursors và correction knowledge; fresh vs restored differential. | Resume chỉ enabled cho certified strategy/state contracts; no new prefix-cache shortcut. |

### Q121-03.C — Toán học, contracts và conformance

Áp dụng contracts được trỏ trong Traceability; nếu actual source khác, ghi ADR và migration, không tự đổi economics để khớp code cũ. Hand-calculated oracle dùng tiny event tape trước randomized/property tests. Metamorphic prerequisites ở §20.11 và §34 phải giữ.

**Test register cần bao phủ:** T28/T32/T46/T68/T71; R121-02/03/04/05/06/07/10/11/16; E121-24/31.

Mỗi expected output phải có amounts/units/event order/status, không chỉ count tests. Public-helper equivalence chỉ có ý nghĩa khi cùng contract; claims khác fidelity được report chứ không ép parity.

### Q121-03.D — Hiệu năng và cách tránh tests kéo dài

Profile callback/projection/command ingest, reset/copy counts; reused session không trả chi phí clear toàn historical capacity nếu có safe better path.

Test ladder: deterministic tiny → targeted property/differential → short representative pilot → broader benchmark/soak khi phase thật sự cần. Cache chỉ inputs/outcomes có identity tương đương; không cache để bỏ branches lỗi. Collect compute cost và actual visited work.

### Q121-03.E — Deliverables

- `scheduler_semantics.md`
- `session_ownership_map.md`
- `ffi_buffer_contract.md`
- `failure_recovery_contract.json`
- `event_order_golden_traces/`
- `runtime_safety_report.json`

### Q121-03.F — Exit gate

Deterministic event trace và error paths pass trước integrating new financial state. Session safety không được defer tới release.

Ngoài gate riêng: `zero known unresolved in-scope correctness debt`; tests NOT_RUN/SKIPPED không thành PASS; compatibility và data limitations có impact cụ thể. Duyệt source ở phase này không tự promote toàn release.

### Q121-03.G — Rollback/compatibility

Explicit runtime feature flag theo workload; fallback chỉ có consent/known compatibility, không retry financial mutations.

### Q121-03.H — Báo cáo bắt buộc

Event-order decisions, deadlock/cancel/view-lifetime evidence, state recovery scope và first divergence unresolved.

Dùng common report schema §35.2–35.3, kèm planned-vs-actual, source/artifact identities, tests, evidence, domain conclusions allowed/not-allowed, performance, missing data và next decision. Trạng thái merge/publish tách trạng thái source/tests; không thay rules CLAUDE.md/AGENTS.md mà bổ sung requirements này.

### Q121-03.I — Bổ sung nghiệm thu V1.4: Actor clocks, prefix tests và resume

Tách exchange truth/client-known views và native algo locus. Prefix mutation theo information availability, không chỉ timestamps; checkpoint giữ feedback/RNG/strategy state. Failure/cancellation không biến incomplete thành successful.

**Artifacts bổ sung/tái sử dụng:** `actor_information_frontier_spec.md`, `causal_prefix_results.json`, `sparse_resume_test_plan.json`.

**Acceptance mapping:** LEG-02; ATM-07/08/09; CAU-01/02/04/09/11/12/13/14; ACC-03/04/05/06/08.

Đọc [Chương37–43](#v14-handoff) cùng phase này. Rows còn thiếu data/implementation giữ BLOCKED/NOT_RUN; no unit-only full-chain certificate. Không tăng phase/WP counts, không thay existing scope/defaults, không đòi long L2 để chặn independent economic tests.


---

<a id="q121-04"></a>
## Q121-04 — Account ledger, valuation, reservations và FillReplay authority

**Mục tiêu:** Implement/reuse canonical financial postings; chứng minh financial truth trước matching complexity.

**Dependencies:** Q121-02, Q121-03.
**Traceability:** §7/8/17/27.3, §30.2–30.4, §31.2; issue #69 và closed regression #41.
**Trạng thái ban đầu:** `PLANNED / TESTS_NOT_RUN / NO_CAPABILITY_PROMOTED`.

### Q121-04.A — Phạm vi và những việc không làm

Multi-currency assets/debt/claims và specialized linear state dùng cùng contracts. Không xây ArbitrageLedger Python riêng.

### Q121-04.B — Work packages

| ID | Công việc/cách làm | Acceptance evidence |
|---|---|---|
| Q121-04-W01 — PostingBatch catalogue | Hiện thực borrow/repay/spot/derivative/fee/receivable/reserve/correction operations với exact fields và IDs. | Mọi committed mutation link operation và source event; reject không sinh postings. |
| Q121-04-W02 — Economic vs risk values | Tách NAV, wallet, UPL, collateral, spendable/withdrawable/quota; valuation provenance và missing status. | Borrow principal không profit; haircut không cash loss; gross derivative notional không asset NAV. |
| Q121-04-W03 — Reservation transactions | Preview/reserve/commit/release có delta journals; per-parent/package/currency scopes; one authoritative fee calculation. | Không double-spend; partial fills giữ only required remainder reservation. |
| Q121-04-W04 — FillReplay anchor | Chạy supplied ordered fills/cashflows qua reference và native; same contracts reconcile per event và currency. | No fabricated fills; risk replay báo discrepancy không xóa observed facts. |
| Q121-04-W05 — Capital/attribution | Scope-aware external/internal flows, physical account vs sleeves, cost-basis/reversal và initial opening positions/debt. | Sleeves + unallocated residual reconcile aggregate; no synthetic equity invented khi thiếu attribution. |
| Q121-04-W06 — Incremental valuation | Cache theo invalidation keys; cross-check full recompute; make actual feedback views từ authority. | Mark/FX/interest/profile đổi đều invalidate đúng, no stale margin snapshot. |

### Q121-04.C — Toán học, contracts và conformance

Áp dụng contracts được trỏ trong Traceability; nếu actual source khác, ghi ADR và migration, không tự đổi economics để khớp code cũ. Hand-calculated oracle dùng tiny event tape trước randomized/property tests. Metamorphic prerequisites ở §20.11 và §34 phải giữ.

**Test register cần bao phủ:** T09–T16/T57/T63/T67; E121-04/05/06/07/10/11/27/30; R121-08/09/12; API-09–API-13/API-27.

Mỗi expected output phải có amounts/units/event order/status, không chỉ count tests. Public-helper equivalence chỉ có ý nghĩa khi cùng contract; claims khác fidelity được report chứ không ép parity.

### Q121-04.D — Hiệu năng và cách tránh tests kéo dài

Reuse specialized account paths; no whole-portfolio clone per order khi delta journal đáp ứng; microbench same fixed-fill tape.

Test ladder: deterministic tiny → targeted property/differential → short representative pilot → broader benchmark/soak khi phase thật sự cần. Cache chỉ inputs/outcomes có identity tương đương; không cache để bỏ branches lỗi. Collect compute cost và actual visited work.

### Q121-04.E — Deliverables

- `financial_operation_spec.md`
- `posting_catalog.json`
- `fill_replay_reference_fixtures/`
- `account_reconciliation_report.json`
- `capital_attribution_contract.md`
- `native_account_trace_schema.json`

### Q121-04.F — Exit gate

Từng operation có expected numerical postings và intermediate states; full ledger reconciliation pass, không chỉ final equity.

Ngoài gate riêng: `zero known unresolved in-scope correctness debt`; tests NOT_RUN/SKIPPED không thành PASS; compatibility và data limitations có impact cụ thể. Duyệt source ở phase này không tự promote toàn release.

### Q121-04.G — Rollback/compatibility

Keep legacy contract version cho reproduction; new financial authority explicit until certified. Không sửa historical actual account records.

### Q121-04.H — Báo cáo bắt buộc

Amounts/units/currency reconciliation, preview-commit consistency, old-vs-corrected semantics và missing valuation scope.

Dùng common report schema §35.2–35.3, kèm planned-vs-actual, source/artifact identities, tests, evidence, domain conclusions allowed/not-allowed, performance, missing data và next decision. Trạng thái merge/publish tách trạng thái source/tests; không thay rules CLAUDE.md/AGENTS.md mà bổ sung requirements này.

### Q121-04.I — Bổ sung nghiệm thu V1.4: Actual economic exposure và transaction boundary

Chỉ actual filled assets/liabilities/positions tạo NAV/delta. Reservations/projections là view khác. Stage/commit rollback theo §39.6; mutation tests funding/debt/fee channel và financial equality.

**Artifacts bổ sung/tái sử dụng:** `actual_projected_exposure_contract.md`, `financial_transaction_fault_matrix.json`; reference postings cho mixed assets/debt.

**Acceptance mapping:** HDA-01/03/04; LEG-04/08; ATM-07/08; ECO-02/04.

Đọc [Chương37–43](#v14-handoff) cùng phase này. Rows còn thiếu data/implementation giữ BLOCKED/NOT_RUN; no unit-only full-chain certificate. Không tăng phase/WP counts, không thay existing scope/defaults, không đòi long L2 để chặn independent economic tests.


---

<a id="q121-05"></a>
## Q121-05 — Funding, borrowing, yield, conversion và transfer lifecycle

**Mục tiêu:** Đóng economic events độc lập market-bar clock, đúng actual entitlement và spendability.

**Dependencies:** Q121-03, Q121-04.
**Traceability:** §9/10/15.7, §30.2/30.4/30.9; #68/#69/#71A.
**Trạng thái ban đầu:** `PLANNED / TESTS_NOT_RUN / NO_CAPABILITY_PROMOTED`.

### Q121-05.A — Phạm vi và những việc không làm

Instrument-agnostic financial operations; data acquisition vẫn thuộc companion; không reward→funding workaround.

### Q121-05.B — Work packages

| ID | Công việc/cách làm | Acceptance evidence |
|---|---|---|
| Q121-05-W01 — Funding clock/binding | Dùng explicit event IDs/schedules; predicted/final rates tách; strict aliases; daily aggregation chỉ khi proof-equivalent. | #68 repro sửa ở public routes; missing khác0, actual eligible partial quantity đúng. |
| Q121-05-W02 — Debt lifecycle | Authorization, quota/reservation, dynamic rate/accrual, grace/minimum, capitalization, repayment priority và recall. | Interest debit đúng currency/time; no infinite credit; no double interest expense. |
| Q121-05-W03 — Yield/receipts | Distribution, rebase và share-rate profiles; entitlement, paid, locked claim, reward eligibility và conversion fees. | Hai equivalent yield fixtures NAV/exposure đúng; asset rename không ảnh hưởng. |
| Q121-05-W04 — Redeem/transfers | State transitions requested/locked/in-transit/partial/settled/fail, fees, delays, available balances; quote/capacity expiry. | Same asset không counted ở cả source/destination/claim; unresolved claims giữ tới cuối run. |
| Q121-05-W05 — Liquidity and policy stress | Rate shock, borrow recall, payout delay, blocked withdrawal/repayment scenarios; forecast/actual ladders riêng. | Solvent nhưng cash-shortfall được báo; không spend projected income. |
| Q121-05-W06 — Public fast integration | Attach carry bundles vào target/portfolio/event/package evaluators; native event cursors và online reducers. | Same fixed exposure có same carry trên1m/1h/1D reporting; sparse bars không mất events. |

### Q121-05.C — Toán học, contracts và conformance

Áp dụng contracts được trỏ trong Traceability; nếu actual source khác, ghi ADR và migration, không tự đổi economics để khớp code cũ. Hand-calculated oracle dùng tiny event tape trước randomized/property tests. Metamorphic prerequisites ở §20.11 và §34 phải giữ.

**Test register cần bao phủ:** T17–T24/T56/T69; E121-15/16/17/18/19/20/22/31/43/44; R121-11/12/13.

Mỗi expected output phải có amounts/units/event order/status, không chỉ count tests. Public-helper equivalence chỉ có ý nghĩa khi cùng contract; claims khác fidelity được report chứ không ép parity.

### Q121-05.D — Hiệu năng và cách tránh tests kéo dài

Jump giữa economic events khi semantics cho phép; no dense bar loop chỉ để accrue constant-rate liability, nhưng không skip mark/risk obligations.

Test ladder: deterministic tiny → targeted property/differential → short representative pilot → broader benchmark/soak khi phase thật sự cần. Cache chỉ inputs/outcomes có identity tương đương; không cache để bỏ branches lỗi. Collect compute cost và actual visited work.

### Q121-05.E — Deliverables

- `carry_contracts.md`
- `rate_unit_binding.json`
- `financing_claim_traces/`
- `issue68_69_71a_repro_results.json`
- `liquidity_ladder_report.json`
- `public_carry_parity.json`

### Q121-05.F — Exit gate

Mandatory streams absent fail/degrade theo explicit consent; sources current-vs-historical disclosed; reward/funding attribution không trộn.

Ngoài gate riêng: `zero known unresolved in-scope correctness debt`; tests NOT_RUN/SKIPPED không thành PASS; compatibility và data limitations có impact cụ thể. Duyệt source ở phase này không tự promote toàn release.

### Q121-05.G — Rollback/compatibility

Feature profile version và economic-request cache invalidation; preserve old studies; no finance API writes/private actions.

### Q121-05.H — Báo cáo bắt buộc

Requested/actual entitlement, debt/claim balances, missed carry, data approximations và tests theo từng event boundary.

Dùng common report schema §35.2–35.3, kèm planned-vs-actual, source/artifact identities, tests, evidence, domain conclusions allowed/not-allowed, performance, missing data và next decision. Trạng thái merge/publish tách trạng thái source/tests; không thay rules CLAUDE.md/AGENTS.md mà bổ sung requirements này.

### Q121-05.I — Bổ sung nghiệm thu V1.4: Carry tests nhiều kỳ nhưng sparse

Thêm120-day/long-clock synthetic traces, rate changes, accrual/payment/capitalization, funding entitlement giữa partial legs, reward and redemption availability. Không aggregate rounding sai.

**Artifacts bổ sung/tái sử dụng:** `sparse_lifecycle_results.json`, `carry_boundary_actual_exposure_traces/`.

**Acceptance mapping:** HDA-02/03/13; LEG-05/07; ATM-12; CAU-06/07; ACC-04/05/06.

Đọc [Chương37–43](#v14-handoff) cùng phase này. Rows còn thiếu data/implementation giữ BLOCKED/NOT_RUN; no unit-only full-chain certificate. Không tăng phase/WP counts, không thay existing scope/defaults, không đòi long L2 để chặn independent economic tests.


---

<a id="q121-06"></a>
## Q121-06 — Product lifecycle, variation settlement và options conventions

**Mục tiêu:** Xử lý đúng dated products, settlement/cost basis và mixed option–spot–perp valuation, không phụ thuộc một ticker.

**Dependencies:** Q121-02, Q121-04, Q121-05.
**Traceability:** §6/10.6/16/30.3/30.5/30.10; R-PROD/R-OPT.
**Trạng thái ban đầu:** `PLANNED / TESTS_NOT_RUN / NO_CAPABILITY_PROMOTED`.

### Q121-06.A — Phạm vi và những việc không làm

European profiles là target; unsupported exercise/quanto/physical conventions bị nhận diện sớm. Generic extension hook không được gọi full support.

### Q121-06.B — Work packages

| ID | Công việc/cách làm | Acceptance evidence |
|---|---|---|
| Q121-06-W01 — Periodic settlement | Cash variation, unsettled claims, basis resets và annualization/mark roles; preserve quantity/campaign identity. | Settlement transfers UPL to cash/claim không tạo PnL lần hai. |
| Q121-06-W02 — Expiry/fixing calendars | Last-trading, fixing window, publication và settlement timestamps; actual dated IDs; terminal policy. | Missing fixing không dùng last close tùy ý; continuous futures chưa được xem tradable. |
| Q121-06-W03 — Option financial models | Premium-paid vs futures-style theo profile, call/put payoff units, linear/inverse/coin settlement, exercise/deliverables. | Cash/premium/value reconcile; unsupported convention fail trước expensive run. |
| Q121-06-W04 — Greeks/exposure | Risk-factor mapping và reporting FX; analytic/finite-difference oracle; debt/currency effects và explicit delta target. | Không cộng Greeks khác units; no theta cash double-count. |
| Q121-06-W05 — Trading/product transforms | Halt/delist/early termination, metadata updates, redenomination/dividend/coupon guarded hooks và retained obligations. | State changes không xóa holdings; unknown corporate action blocks claimed exactness. |
| Q121-06-W06 — Mixed-product fixtures | Synthetic options–perp/spot carry/calendars, quote/premium/settlement differences và outstanding hedge sau expiry. | Position/currency flows đúng across lifecycle; no automatic alpha roll/hedge selection. |

### Q121-06.C — Toán học, contracts và conformance

Áp dụng contracts được trỏ trong Traceability; nếu actual source khác, ghi ADR và migration, không tự đổi economics để khớp code cũ. Hand-calculated oracle dùng tiny event tape trước randomized/property tests. Metamorphic prerequisites ở §20.11 và §34 phải giữ.

**Test register cần bao phủ:** T02/T05/T07/T55/T57/T61–T63; E121-08/09/11/12/13/14/23/45/46/48.

Mỗi expected output phải có amounts/units/event order/status, không chỉ count tests. Public-helper equivalence chỉ có ý nghĩa khi cùng contract; claims khác fidelity được report chứ không ép parity.

### Q121-06.D — Hiệu năng và cách tránh tests kéo dài

Price/Greek valuation batch reuse; calculate only fields required by request/risk while same economics retained; no option surface build cho linear routes.

Test ladder: deterministic tiny → targeted property/differential → short representative pilot → broader benchmark/soak khi phase thật sự cần. Cache chỉ inputs/outcomes có identity tương đương; không cache để bỏ branches lỗi. Collect compute cost và actual visited work.

### Q121-06.E — Deliverables

- `product_lifecycle_contracts.md`
- `settlement_fixture_catalog.json`
- `option_conventions_matrix.json`
- `greek_units_report.json`
- `unsupported_capability_fixtures/`
- `data_requirements_delta.json`

### Q121-06.F — Exit gate

Mỗi enabled subtype có payoff/settlement numerical oracle; generic enums alone không pass. PROFILE_GATED rows vẫn có fail-fast tests.

Ngoài gate riêng: `zero known unresolved in-scope correctness debt`; tests NOT_RUN/SKIPPED không thành PASS; compatibility và data limitations có impact cụ thể. Duyệt source ở phase này không tự promote toàn release.

### Q121-06.G — Rollback/compatibility

Contract IDs versioned; result attribution cũ giữ nguyên identity; no forced migration vào unsupported new option convention.

### Q121-06.H — Báo cáo bắt buộc

Payoff sign/units, basis and cash movement, supported subtype matrix và observation-vs-theoretical source distinctions.

Dùng common report schema §35.2–35.3, kèm planned-vs-actual, source/artifact identities, tests, evidence, domain conclusions allowed/not-allowed, performance, missing data và next decision. Trạng thái merge/publish tách trạng thái source/tests; không thay rules CLAUDE.md/AGENTS.md mà bổ sung requirements này.

### Q121-06.I — Bổ sung nghiệm thu V1.4: Inverse, FX, option delta và settlement

Bind valuation functions vào full-value finite difference, inverse wallet+UPL numeraire, local versus finite-shock nonlinear risk; expiry/settlement không double-count hoặc biến vào fake income.

**Artifacts bổ sung/tái sử dụng:** `hedge_valuation_oracles.json`, `greek_units_fd_report.md/json`, `settlement_delta_traces/`.

**Acceptance mapping:** HDA-01/04/05/06/07; LEG-11; ATM-12; CAU-07/08; ECO-04.

Đọc [Chương37–43](#v14-handoff) cùng phase này. Rows còn thiếu data/implementation giữ BLOCKED/NOT_RUN; no unit-only full-chain certificate. Không tăng phase/WP counts, không thay existing scope/defaults, không đòi long L2 để chặn independent economic tests.


---

<a id="q121-07"></a>
## Q121-07 — Margin, collateral, currency liquidity và liquidation policy

**Mục tiêu:** Risk assessment cùng account authority, joint scenarios đúng và risk actions có thể thực thi, không chỉ một MMR constant.

**Dependencies:** Q121-04, Q121-05, Q121-06.
**Traceability:** §11/15.4/27.3, §30.4/30.5; #71B/#69.
**Trạng thái ban đầu:** `PLANNED / TESTS_NOT_RUN / NO_CAPABILITY_PROMOTED`.

### Q121-07.A — Phạm vi và những việc không làm

Pure risk/reference conformance trên fixed snapshots trước; execution of liquidation tích hợp lại ở08/11/12, tránh cyclic dependency.

### Q121-07.B — Work packages

| ID | Công việc/cách làm | Acceptance evidence |
|---|---|---|
| Q121-07-W01 — Risk snapshot/preview | Typed holdings/debt/claims/open-orders, physical netting boundaries, reserve/quota and adverse pending fills. | Preview và post-fill recheck dùng cùng rules; no collateral duplicate giữa books. |
| Q121-07-W02 — Profiles and tiers | Gross baseline, scenario approximation, exact venue profile lanes; eligibility vs haircut vs delta vs risk-unit mapping. | Historical profile gaps surfaced; no universal85%/95%-offset default. |
| Q121-07-W03 — Scenario revaluation | Joint price/vol/basis/FX/collateral stresses, fees/liquidation charges, IM/MM/floors và same-tape hedge tests. | Independent-leg wick bound không thành realized historical liquidation; downside thật vẫn giữ. |
| Q121-07-W04 — Currency obligations | Payable timing, borrow recall/FRP/forced conversion; cash shortfall khác portfolio NAV insolvency. | Một account dư value nhưng không currency để pay không được auto settled. |
| Q121-07-W05 — Risk-action planner | Cancel/restrict/partial liquidation/hedge/repayment intents, priority và retry/stall/bankruptcy outcomes. | Close hedge có thể tăng risk; reduce-only flag không thay risk proof. |
| Q121-07-W06 — Profile validation | Reference snapshots, official/position-builder evidence được phép và numerical deltas; risk-cache full recompute comparison. | Chỉ claim venue profile cho tuples thật được kiểm; no account calls không quyền. |

### Q121-07.C — Toán học, contracts và conformance

Áp dụng contracts được trỏ trong Traceability; nếu actual source khác, ghi ADR và migration, không tự đổi economics để khớp code cũ. Hand-calculated oracle dùng tiny event tape trước randomized/property tests. Metamorphic prerequisites ở §20.11 và §34 phải giữ.

**Test register cần bao phủ:** T11–T15/T58–T60/T64; E121-19/27/28/29/30/44; R121-09; #71 joint-path fixtures.

Mỗi expected output phải có amounts/units/event order/status, không chỉ count tests. Public-helper equivalence chỉ có ý nghĩa khi cùng contract; claims khác fidelity được report chứ không ép parity.

### Q121-07.D — Hiệu năng và cách tránh tests kéo dài

Incremental risk-unit updates và scenario batches, full-recompute oracle; benchmark stable snapshot and event churn.

Test ladder: deterministic tiny → targeted property/differential → short representative pilot → broader benchmark/soak khi phase thật sự cần. Cache chỉ inputs/outcomes có identity tương đương; không cache để bỏ branches lỗi. Collect compute cost và actual visited work.

### Q121-07.E — Deliverables

- `risk_profile_matrix.json`
- `margin_breakdown_fixtures/`
- `liquidation_policy.md`
- `risk_action_trace_schema.json`
- `issue71b_conformance.json`
- `venue_profile_evidence_gaps.md`

### Q121-07.F — Exit gate

Risk arithmetic/plan certified; actual matching integration chưa xong được ghi INTEGRATION_PENDING tới12, không nhận live liquidation fidelity.

Ngoài gate riêng: `zero known unresolved in-scope correctness debt`; tests NOT_RUN/SKIPPED không thành PASS; compatibility và data limitations có impact cụ thể. Duyệt source ở phase này không tự promote toàn release.

### Q121-07.G — Rollback/compatibility

Risk-profile switches explicit; no silent PM→gross fallback; recorded observed fills không bị risk rejection xóa.

### Q121-07.H — Báo cáo bắt buộc

Risk-unit breakdown, uncertainty vs actual trace, liquidation action feasibility và monetary constraints còn thiếu.

Dùng common report schema §35.2–35.3, kèm planned-vs-actual, source/artifact identities, tests, evidence, domain conclusions allowed/not-allowed, performance, missing data và next decision. Trạng thái merge/publish tách trạng thái source/tests; không thay rules CLAUDE.md/AGENTS.md mà bổ sung requirements này.

### Q121-07.I — Bổ sung nghiệm thu V1.4: Hedge risk không được net bằng pending orders

Risk on actual filled state; projected/envelope views riêng. Base-debt/FX/receipt risk và account currency liquidity; finite-difference dùng frozen state; actual residual bands/valuation quality explicit.

**Artifacts bổ sung/tái sử dụng:** `actual_vs_projected_risk_tests.json`, `residual_tolerance_profile.json`.

**Acceptance mapping:** HDA-05/06/07/14/16; LEG-09; ATM-06; CAU-07.

Đọc [Chương37–43](#v14-handoff) cùng phase này. Rows còn thiếu data/implementation giữ BLOCKED/NOT_RUN; no unit-only full-chain certificate. Không tăng phase/WP counts, không thay existing scope/defaults, không đòi long L2 để chặn independent economic tests.


---

<a id="q121-08"></a>
## Q121-08 — Order lifecycle, acceptance, TIF và actual feedback

**Mục tiêu:** Đóng order state/quantity/reservation transitions và feedback thực cho Python/reactive/native algorithms.

**Dependencies:** Q121-03, Q121-04, Q121-06, Q121-07.
**Traceability:** §12–13.6, §30.7/30.8, §31.4; closed #30/#41 regressions.
**Trạng thái ban đầu:** `PLANNED / TESTS_NOT_RUN / NO_CAPABILITY_PROMOTED`.

### Q121-08.A — Phạm vi và những việc không làm

Reuse actual order arena/indexes; basic deterministic matcher đủ test; advanced depth/queue ở09.

### Q121-08.B — Work packages

| ID | Công việc/cách làm | Acceptance evidence |
|---|---|---|
| Q121-08-W01 — Canonical state tables | Orthogonal order lifecycle/pending commands, revision IDs, accepted vs submitted semantics, late reports. | Every state/event row có next state, effects, emitted events và invalid-event policy. |
| Q121-08-W02 — Quantities/size semantics | Quote vs base vs contracts, cumulative vs incremental fills, total-size amend, target history và dust. | No overfill/overclose/false completion; source accFillSz không cộng nhiều lần. |
| Q121-08-W03 — TIF/constraints | IOC/FOK/GTC/GTD, post/reduce-only, price bands, STP, market-to-limit/capabilities nếu declared. | FOK preflight all-or-none commit; post-only không silently taker. |
| Q121-08-W04 — Amend/cancel races | Latency-effective actions, price/size priority rules, failures giữ/hủy old order theo profile; corrections và retries. | Pending cancel chưa release cash/quantity quá sớm; late actual fill accounted once. |
| Q121-08-W05 — Feedback/callback wiring | Actual engine accept/fill/reject → adapter; staged commands và protective follow-ups đúng boundary. | Không fabricated next-open fills hoặc fixed-point convergence chỉ bằng bar IDs. |
| Q121-08-W06 — Public route parity | Static orders/reactive/intrabar supported overlap; assert actual backend, fees/risk state và public result trace. | Public entrypoint thực đi vào runtime certified; unsupported combos fail-fast. |

### Q121-08.C — Toán học, contracts và conformance

Áp dụng contracts được trỏ trong Traceability; nếu actual source khác, ghi ADR và migration, không tự đổi economics để khớp code cũ. Hand-calculated oracle dùng tiny event tape trước randomized/property tests. Metamorphic prerequisites ở §20.11 và §34 phải giữ.

**Test register cần bao phủ:** T25–T32/T35/T73; E121-21/23/24/25/26/33/34; R121-05/08/12.

Mỗi expected output phải có amounts/units/event order/status, không chỉ count tests. Public-helper equivalence chỉ có ý nghĩa khi cùng contract; claims khác fidelity được report chứ không ép parity.

### Q121-08.D — Hiệu năng và cách tránh tests kéo dài

Numeric buffers, delta projections, active indexes, no repeated strings/dicts; compare every-bar callback route same strategy and retention.

Test ladder: deterministic tiny → targeted property/differential → short representative pilot → broader benchmark/soak khi phase thật sự cần. Cache chỉ inputs/outcomes có identity tương đương; không cache để bỏ branches lỗi. Collect compute cost và actual visited work.

### Q121-08.E — Deliverables

- `order_transition_tables.md`
- `order_combination_matrix.json`
- `actual_feedback_golden_traces/`
- `public_order_binding_report.json`
- `fee_liquidity_role_tests.json`
- `compatibility_notes.md`

### Q121-08.F — Exit gate

Quantity/risk/fill trace đúng theo từng event, partial/reject/cancel paths giữ evidence. Không pass bằng enum inventory hoặc final equity alone.

Ngoài gate riêng: `zero known unresolved in-scope correctness debt`; tests NOT_RUN/SKIPPED không thành PASS; compatibility và data limitations có impact cụ thể. Duyệt source ở phase này không tự promote toàn release.

### Q121-08.G — Rollback/compatibility

Explicit version of legacy timing/order contracts; new capability off nếu gates fail, không chuyển silently sang Python khác semantics.

### Q121-08.H — Báo cáo bắt buộc

Expected/actual state transitions, fill role/fees, first divergence, preserved legacy contracts và pending higher-fidelity limits.

Dùng common report schema §35.2–35.3, kèm planned-vs-actual, source/artifact identities, tests, evidence, domain conclusions allowed/not-allowed, performance, missing data và next decision. Trạng thái merge/publish tách trạng thái source/tests; không thay rules CLAUDE.md/AGENTS.md mà bổ sung requirements này.

### Q121-08.I — Bổ sung nghiệm thu V1.4: Actual fill feedback và partial orders

Thực thi trace §39.2 qua public/reactive path; partial fill/cancel/amend/cumulative revision, actual net received asset, FOK noncommit và contingency semantics. Client không nhìn fill trước receive.

**Artifacts bổ sung/tái sử dụng:** `leg_fill_feedback_traces/`, `order_atomicity_scope_tests.json`.

**Acceptance mapping:** HDA-08/09/10; LEG-01/02/03/04/06/11; ATM-02/03/05/09/10; CAU-02/04/16.

Đọc [Chương37–43](#v14-handoff) cùng phase này. Rows còn thiếu data/implementation giữ BLOCKED/NOT_RUN; no unit-only full-chain certificate. Không tăng phase/WP counts, không thay existing scope/defaults, không đòi long L2 để chặn independent economic tests.


---

<a id="q121-09"></a>
## Q121-09 — Liquidity, queue, latency và fill/slippage models

**Mục tiêu:** Xây/reuse fill-model contracts đủ đo completion và size effects mà không giả book history khi chỉ có OHLCV.

**Dependencies:** Q121-02, Q121-03, Q121-08.
**Traceability:** §14/27.4/27.5, historical companion; R-LIQ.
**Trạng thái ban đầu:** `PLANNED / TESTS_NOT_RUN / NO_CAPABILITY_PROMOTED`.

### Q121-09.A — Phạm vi và những việc không làm

Fast deterministic vẫn first-class; L1/L2/synthetic depth có fidelity riêng, không một model áp mọi dataset.

### Q121-09.B — Work packages

| ID | Công việc/cách làm | Acceptance evidence |
|---|---|---|
| Q121-09-W01 — Model factory/state | Immutable calibrated spec + scenario-local liquidity/queue state; model seed/event keys và exact reset. | Candidate scenarios không depletion lẫn nhau, cùng session orders có shared budget. |
| Q121-09-W02 — Observed book/trades | Snapshot/delta/sequence/reset/gap rules, taker depth walk, aggressive-side evidence, priority approximation. | No fill vượt accessible depth hoặc limit, no truncated-depth infinite fill. |
| Q121-09-W03 — Replenishment contract | Khóa cách reconcile consumed overlay với new absolute/delta book update; duplicate snapshot không refill giả. | Tiny tapes kiểm thêm/rút quantity, trade/update ordering và same-trade double counting. |
| Q121-09-W04 — Bar/synthetic path | Participation cap, latent depth/path, common-factor/basis joint scenarios và non-identifiability flags. | No observed queue5 from L1; high/low/volume unavailable không lộ tới strategy. |
| Q121-09-W05 — Cost calibration/decomposition | Spread/depth/delay/additional-impact và commission tách; fit window vs test window, limits và scenario uncertainty. | No slippage double-charge hoặc limit-price violation; queue probability không quảng bá venue truth. |
| Q121-09-W06 — Scale/size pilots | Registered sizes/liquidity conditions, partials/completion/deadline and resource measurements, compare fast/detailed bridge. | Demo trace xác nhận lifecycle riêng, không validate live impact; report observed/model assumptions. |

### Q121-09.C — Toán học, contracts và conformance

Áp dụng contracts được trỏ trong Traceability; nếu actual source khác, ghi ADR và migration, không tự đổi economics để khớp code cũ. Hand-calculated oracle dùng tiny event tape trước randomized/property tests. Metamorphic prerequisites ở §20.11 và §34 phải giữ.

**Test register cần bao phủ:** T37/T41–T48/T72; E121-29/32/37/38; R121-03/07/12/14/16.

Mỗi expected output phải có amounts/units/event order/status, không chỉ count tests. Public-helper equivalence chỉ có ý nghĩa khi cùng contract; claims khác fidelity được report chứ không ép parity.

### Q121-09.D — Hiệu năng và cách tránh tests kéo dài

Level indexing, bounded streaming, prepared data reuse; replay only targeted depth slices; no per-trial download/deserialize.

Test ladder: deterministic tiny → targeted property/differential → short representative pilot → broader benchmark/soak khi phase thật sự cần. Cache chỉ inputs/outcomes có identity tương đương; không cache để bỏ branches lỗi. Collect compute cost và actual visited work.

### Q121-09.E — Deliverables

- `execution_model_specs.json`
- `liquidity_replenishment_contract.md`
- `queue_latency_limits.md`
- `fill_cost_calibration_plan.json`
- `small_replay_fixtures/`
- `fidelity_bridge_report.json`

### Q121-09.F — Exit gate

Data-capability preflight và all monetary/quantity constraints pass. Model uncertainty/historical gaps không bị che bằng successful result.

Ngoài gate riêng: `zero known unresolved in-scope correctness debt`; tests NOT_RUN/SKIPPED không thành PASS; compatibility và data limitations có impact cụ thể. Duyệt source ở phase này không tự promote toàn release.

### Q121-09.G — Rollback/compatibility

Retention/fidelity explicit version; immutable source tape never modified; old model results kept, no relabel venue-exact.

### Q121-09.H — Báo cáo bắt buộc

Book representation/cadence/units, availability, filled/unfilled, calibration coverage và completion errors theo size.

Dùng common report schema §35.2–35.3, kèm planned-vs-actual, source/artifact identities, tests, evidence, domain conclusions allowed/not-allowed, performance, missing data và next decision. Trạng thái merge/publish tách trạng thái source/tests; không thay rules CLAUDE.md/AGENTS.md mà bổ sung requirements này.

### Q121-09.I — Bổ sung nghiệm thu V1.4: Book slices nhỏ, đúng completeness

ADP-L2 qualify sequence/reset/depth/units; không suy no-liquidity ngoài truncated data. Shared budgets/replenishment, timing và false queue certainty kiểm riêng. Không download per trial.

**Artifacts bổ sung/tái sử dụng:** `observed_mini_slice_qualification.json`, `synthetic_vs_observed_claim_matrix.json`.

**Acceptance mapping:** HDA-12; LEG-08; ATM-02/05; CAU-05/08/13/14/16; ECO-08; ACC-02.

Đọc [Chương37–43](#v14-handoff) cùng phase này. Rows còn thiếu data/implementation giữ BLOCKED/NOT_RUN; no unit-only full-chain certificate. Không tăng phase/WP counts, không thay existing scope/defaults, không đòi long L2 để chặn independent economic tests.


---

<a id="q121-10"></a>
## Q121-10 — BBO policies, bracket/OCO, trailing, chase và iceberg

**Mục tiêu:** Parent algorithms executable trên actual orders/fills, quantity budgets và deadline economics.

**Dependencies:** Q121-08, Q121-09.
**Traceability:** §13/17, R-ALGO; effective-dated OKX profile references.
**Trạng thái ban đầu:** `PLANNED / TESTS_NOT_RUN / NO_CAPABILITY_PROMOTED`.

### Q121-10.A — Phạm vi và những việc không làm

Native/synthetic implementations tách profile; no own accounting; generic level-k không hardcode1/5.

### Q121-10.B — Work packages

| ID | Công việc/cách làm | Acceptance evidence |
|---|---|---|
| Q121-10-W01 — BBO reference resolution | Same/opposite side level-k; client-decision/arrival policy; stale quote và price quantization. | Queue5 nghĩa price level5, không queue rank; unavailable depth reject/model consent. |
| Q121-10-W02 — Parent/contingency graph | Parent partial/full activation, split TP, OCO trigger-vs-fill cancellation, protective quantity resizing. | Children không exceed actual eligible fill; native attached profile khác synthetic generic. |
| Q121-10-W03 — Trailing | Activation/extreme/distance/trigger source và child-order type; microbar path ordering và gap outcomes. | No lookahead high-update rồi low-fill trước đó; trigger khác fill. |
| Q121-10-W04 — Chase | Cadence/offset/max-distance/deadline, post-only, queue reset, max attempts và explicit remainder escalation. | Reached deadline không tự market phần dư nếu policy không yêu cầu. |
| Q121-10-W05 — Iceberg/TWAP | Visible children budgets, replenish, random child seed, cancellation/replacement/late-fill accounting. | Parent completion dựa actual fills; no reserve/target double use. |
| Q121-10-W06 — Public policies/venues | Payload/profile mapping và native vs simulated decision boundaries; describe unsupported combos và benchmark. | Algorithm có end-to-end trace qua public route, not schema-only. |

### Q121-10.C — Toán học, contracts và conformance

Áp dụng contracts được trỏ trong Traceability; nếu actual source khác, ghi ADR và migration, không tự đổi economics để khớp code cũ. Hand-calculated oracle dùng tiny event tape trước randomized/property tests. Metamorphic prerequisites ở §20.11 và §34 phải giữ.

**Test register cần bao phủ:** T33–T40/T66; E121-32/33/34/35/36; R121-03/05/12.

Mỗi expected output phải có amounts/units/event order/status, không chỉ count tests. Public-helper equivalence chỉ có ý nghĩa khi cùng contract; claims khác fidelity được report chứ không ép parity.

### Q121-10.D — Hiệu năng và cách tránh tests kéo dài

Native generic algorithm loop tránh Python callback mỗi reprice; strategy callbacks vẫn đúng obligations; compare same task and market tape.

Test ladder: deterministic tiny → targeted property/differential → short representative pilot → broader benchmark/soak khi phase thật sự cần. Cache chỉ inputs/outcomes có identity tương đương; không cache để bỏ branches lỗi. Collect compute cost và actual visited work.

### Q121-10.E — Deliverables

- `execution_policy_catalog.json`
- `parent_child_quantity_traces/`
- `oco_bracket_profiles.md`
- `algorithm_completion_report.json`
- `native_venue_mapping_matrix.json`
- `policy_examples.md`

### Q121-10.F — Exit gate

Order, parent và package completion không trộn. Fills late/reject/partial tests pass; source rules effective-dated.

Ngoài gate riêng: `zero known unresolved in-scope correctness debt`; tests NOT_RUN/SKIPPED không thành PASS; compatibility và data limitations có impact cụ thể. Duyệt source ở phase này không tự promote toàn release.

### Q121-10.G — Rollback/compatibility

Algorithm policy IDs immutable; disabling one algo không break simple market/limit route. No auto trading on real venue.

### Q121-10.H — Báo cáo bắt buộc

Native/modeled distinctions, residual/deadline/censoring, actual API mappings verified và per-policy costs/runtime.

Dùng common report schema §35.2–35.3, kèm planned-vs-actual, source/artifact identities, tests, evidence, domain conclusions allowed/not-allowed, performance, missing data và next decision. Trạng thái merge/publish tách trạng thái source/tests; không thay rules CLAUDE.md/AGENTS.md mà bổ sung requirements này.

### Q121-10.I — Bổ sung nghiệm thu V1.4: Parent algorithms, locus và remainder

Chase/iceberg/bracket logic qua same financial authority; callback locus client/native explicit; pending cancels và late fills không reuse target. No default market escalation.

**Artifacts bổ sung/tái sử dụng:** `algorithm_actor_views.json`, `parent_budget_race_traces/`.

**Acceptance mapping:** HDA-09; LEG-03/10/11; ATM-10; CAU-04; ECO-03.

Đọc [Chương37–43](#v14-handoff) cùng phase này. Rows còn thiếu data/implementation giữ BLOCKED/NOT_RUN; no unit-only full-chain certificate. Không tăng phase/WP counts, không thay existing scope/defaults, không đòi long L2 để chặn independent economic tests.


---

<a id="q121-11"></a>
## Q121-11 — Multi-leg graph, package coordination, native spread và RFQ

**Mục tiêu:** Một coordinator dùng chung cho trade và financial-operation legs, actual-fill dependent hedge và residual recovery.

**Dependencies:** Q121-04, Q121-05, Q121-06, Q121-07, Q121-08, Q121-09, Q121-10.
**Traceability:** §15/27.4, §30.9; #70 và #71.
**Trạng thái ban đầu:** `PLANNED / TESTS_NOT_RUN / NO_CAPABILITY_PROMOTED`.

### Q121-11.A — Phạm vi và những việc không làm

Đóng N-leg primitives trước family façades; không duplicate financial engine. RFQ/spread profiles gated theo quote evidence.

### Q121-11.B — Work packages

| ID | Công việc/cách làm | Acceptance evidence |
|---|---|---|
| Q121-11-W01 — Resource/dependency graph | Node operations, resources, due/availability, cycles/budgets, private account partitions và admission plan. | N legs không tạo N wallets; no infinite borrow-convert loop. |
| Q121-11-W02 — Execution policies | Sequential, concurrent, best-effort, hedge-after-primary, atomic simulation và native-spread lanes. | Two FOK không thành package atomic; accounting atomicity khác venue matching/finality. |
| Q121-11-W03 — Hedge/residual control | Exposure units/Jacobian, actual fills + in-flight commitments, constrained rounding/dust and overhedge controls. | Primary partial không hedge requested size; pending-cancel commitment giữ tới effective. |
| Q121-11-W04 — Recovery | Timeout/reject/partial risk breach → retry/hedge/unwind/abandon theo approved policy. | Committed fills không rollback; precommit transaction rollback cả liquidity/fees/reservations. |
| Q121-11-W05 — RFQ/native spread | Quote request/firmness/size/expiry/revocation/account eligibility và per-leg fill allocation. | Public print không là executable quote cho arbitrary size; parent partial matched ratio được giữ. |
| Q121-11-W06 — Account/risk integration | Intermediate account states, liabilities, funding crossings, liquidation actions và mixed lifecycle completion. | Package complete chỉ khi declared quantity/risk/lifecycle criteria đúng, không child-terminal shortcut. |

### Q121-11.C — Toán học, contracts và conformance

Áp dụng contracts được trỏ trong Traceability; nếu actual source khác, ghi ADR và migration, không tự đổi economics để khớp code cũ. Hand-calculated oracle dùng tiny event tape trước randomized/property tests. Metamorphic prerequisites ở §20.11 và §34 phải giữ.

**Test register cần bao phủ:** T49–T56/T64/T66; E121-26/30/39/40/41/42/43/44/48; R121-02/08/12.

Mỗi expected output phải có amounts/units/event order/status, không chỉ count tests. Public-helper equivalence chỉ có ý nghĩa khi cùng contract; claims khác fidelity được report chứ không ép parity.

### Q121-11.D — Hiệu năng và cách tránh tests kéo dài

Reuse immutable plans, native event graphs và delta journals; no generic Python dict scheduler per leg; profile failure/high-churn as well as success.

Test ladder: deterministic tiny → targeted property/differential → short representative pilot → broader benchmark/soak khi phase thật sự cần. Cache chỉ inputs/outcomes có identity tương đương; không cache để bỏ branches lỗi. Collect compute cost và actual visited work.

### Q121-11.E — Deliverables

- `package_graph_spec.md`
- `package_policy_matrix.json`
- `hedge_residual_traces/`
- `rfq_spread_capability_report.json`
- `recovery_unwind_fixtures/`
- `joint_risk_integration_report.json`

### Q121-11.F — Exit gate

3+leg executable synthetic cases pass actual public route, no partial-failure hidden. Lifecycle/economic state fully reconciled.

Ngoài gate riêng: `zero known unresolved in-scope correctness debt`; tests NOT_RUN/SKIPPED không thành PASS; compatibility và data limitations có impact cụ thể. Duyệt source ở phase này không tự promote toàn release.

### Q121-11.G — Rollback/compatibility

Guard capabilities by profile; restore old immutable plan for reproduction but do not fabricate undo of actual fills. Original issues remain until full family/public tests.

### Q121-11.H — Báo cáo bắt buộc

Actual dependencies, atomicity class, first divergent leg, peak/time-integrated residual và risk of unfinished obligations.

Dùng common report schema §35.2–35.3, kèm planned-vs-actual, source/artifact identities, tests, evidence, domain conclusions allowed/not-allowed, performance, missing data và next decision. Trạng thái merge/publish tách trạng thái source/tests; không thay rules CLAUDE.md/AGENTS.md mà bổ sung requirements này.

### Q121-11.I — Bổ sung nghiệm thu V1.4: Hedge/legs/atomic core acceptance

Đóng signed commitments, delta/ratio/lots, triangle net output, native spread matched partial, independent FOK và settlement finality. Fault injection trước/sau commit; no external engine workaround.

**Artifacts bổ sung/tái sử dụng:** `hedge_leg_atomic_acceptance.json`, `package_first_divergence_traces/`, `atomic_transaction_boundaries.md`.

**Acceptance mapping:** HDA-01…16 applicable; LEG-01…11; ATM-01…12; CAU-04/05/15/16 applicable; ACC-05.

Đọc [Chương37–43](#v14-handoff) cùng phase này. Rows còn thiếu data/implementation giữ BLOCKED/NOT_RUN; no unit-only full-chain certificate. Không tăng phase/WP counts, không thay existing scope/defaults, không đòi long L2 để chặn independent economic tests.


---

<a id="q121-12"></a>
## Q121-12 — Arbitrage-family closure và instrument-agnostic conformance

**Mục tiêu:** Đưa foundations vào endpoint families thật, chứng minh end-to-end economics thay vì chỉ helper/spec presence.

**Dependencies:** Q121-05, Q121-06, Q121-07, Q121-08, Q121-09, Q121-10, Q121-11.
**Traceability:** §15.6/16/29.3/30.10; issues #68–#71.
**Trạng thái ban đầu:** `PLANNED / TESTS_NOT_RUN / NO_CAPABILITY_PROMOTED`.

### Q121-12.A — Phạm vi và những việc không làm

Family fixtures generic; tên BTC/ETH/receipt chỉ dataset examples. Full external venue exactness chỉ cho proven profiles.

### Q121-12.B — Work packages

| ID | Công việc/cách làm | Acceptance evidence |
|---|---|---|
| Q121-12-W01 — Funding/basis/spot–perp | Full lifecycle cash/borrow/hedge/funding/basis/exit/repay; canonical instrument keys và late entitlement. | #68/#69 public repro pass và fee/funding/interest reconcile, no silent zero. |
| Q121-12-W02 — Calendar/stat-arb/basket | Actual dated contracts, roll overlap, hedge ratio policy, many-leg allocation và stale/missing constituents. | No artificial continuous-contract fills; factor/ratio estimation remains strategy-owned. |
| Q121-12-W03 — Triangular/cross-venue | 3/4-currency cycle, net output quantities, dust/unwind, prefunded partitions và transfers. | Issue70 executable không chỉ three-order schema; fees/capacity có thể làm theoretical arb âm. |
| Q121-12-W04 — Receipt/debt/hedge | Distribution/rebase/share fixtures, hedge drift, collateral/borrow shocks và redemption latency. | #71A supported generic model; no price-delta0 criterion ngoài exact synthetic assumptions. |
| Q121-12-W05 — Options/perp/portfolio margin | European option package + hedge, expiry residual, selected inverse conventions và joint-risk profiles. | Actual premiums/fees/settlement match account; unsupported subtype blocks early. |
| Q121-12-W06 — Extended-domain guards & public docs | Audit AMM/chain/corporate-action/complex settlement boundaries; add explicit unsupported/schema statuses; create practical examples. | Không claim full market coverage; every required family có public executable sample và residual report. |

### Q121-12.C — Toán học, contracts và conformance

Áp dụng contracts được trỏ trong Traceability; nếu actual source khác, ghi ADR và migration, không tự đổi economics để khớp code cũ. Hand-calculated oracle dùng tiny event tape trước randomized/property tests. Metamorphic prerequisites ở §20.11 và §34 phải giữ.

**Test register cần bao phủ:** T01/T02/T49–T64/T73/T77–T80; E121-08–E121-22/E121-27–E121-30/E121-39–E121-48; R121-12.

Mỗi expected output phải có amounts/units/event order/status, không chỉ count tests. Public-helper equivalence chỉ có ý nghĩa khi cùng contract; claims khác fidelity được report chứ không ép parity.

### Q121-12.D — Hiệu năng và cách tránh tests kéo dài

Short representative real-strategy pilots sau tiny fixtures; no multi-year brute-force để tìm basic bug. Compare output retention/cost contract equal.

Test ladder: deterministic tiny → targeted property/differential → short representative pilot → broader benchmark/soak khi phase thật sự cần. Cache chỉ inputs/outcomes có identity tương đương; không cache để bỏ branches lỗi. Collect compute cost và actual visited work.

### Q121-12.E — Deliverables

- `arb_family_capability_matrix.json`
- `economic_family_fixture_results.json`
- `issue68_71_public_regressions.json`
- `actual_route_examples/`
- `unsupported_domain_guards.json`
- `profile_coverage_report.md`

### Q121-12.F — Exit gate

Các RELEASE_TARGET family không được tự hạ thành schema-only. Data gaps được nêu; owner quyết scope nếu historical certification bị block.

Ngoài gate riêng: `zero known unresolved in-scope correctness debt`; tests NOT_RUN/SKIPPED không thành PASS; compatibility và data limitations có impact cụ thể. Duyệt source ở phase này không tự promote toàn release.

### Q121-12.G — Rollback/compatibility

Per-family profile/route flags và explicit compatibility modes; no deleting failing evidence or patching user alpha silently.

### Q121-12.H — Báo cáo bắt buộc

Mỗi family: requested/actual capability, 1 golden trace + 1 applicable pilot, funding/execution/risk limits và exact five-issue disposition.

Dùng common report schema §35.2–35.3, kèm planned-vs-actual, source/artifact identities, tests, evidence, domain conclusions allowed/not-allowed, performance, missing data và next decision. Trạng thái merge/publish tách trạng thái source/tests; không thay rules CLAUDE.md/AGENTS.md mà bổ sung requirements này.

### Q121-12.I — Bổ sung nghiệm thu V1.4: Real-family public pilot closure

Mỗi required family golden+applicable pilot có behaviors thực; chọn short interval với correct opening state. Exogenous/static versus reactive scopes riêng. No synthetic-NAV certificate cho native arb.

**Artifacts bổ sung/tái sử dụng:** Registry có actual code/route/data receipts, `family_pilot_behavior_coverage.json`, residual/cashflow/account reports.

**Acceptance mapping:** Applicable HDA/LEG/ATM, CAU-01/03/06/16, ECO-01/04/11/12, ACC-03/07/09/10.

Đọc [Chương37–43](#v14-handoff) cùng phase này. Rows còn thiếu data/implementation giữ BLOCKED/NOT_RUN; no unit-only full-chain certificate. Không tăng phase/WP counts, không thay existing scope/defaults, không đòi long L2 để chặn independent economic tests.


---

<a id="q121-13"></a>
## Q121-13 — APF evidence, archive sources và canonical return service

**Mục tiêu:** APF dễ gọi từ directory/frames/notebook/portal mà không tạo per-portal financial code.

**Dependencies:** Q121-02, Q121-03, Q121-04.
**Traceability:** §24/26/27, §32.1–32.3/32.10; #72; data companion handoff.
**Trạng thái ban đầu:** `PLANNED / TESTS_NOT_RUN / NO_CAPABILITY_PROMOTED`.

### Q121-13.A — Phạm vi và những việc không làm

Có thể làm song song core family work sau contracts2/4 đã ổn; không chờ options/advanced L2 để đọc return artifacts.

### Q121-13.B — Work packages

| ID | Công việc/cách làm | Acceptance evidence |
|---|---|---|
| Q121-13-W01 — Evidence schemas/adapters | Map existing run/deployment artifacts; stable RunKey, lineage, params schedule, account scopes, data roles and vintage. | No duplicate data model nếu có tương đương; legacy sidecars vào output root mới. |
| Q121-13-W02 — Safe catalog/snapshot | Directory/in-memory/resolver protocol; index/query/as-of, committed watermarks, revision/conflict detection và sandboxed reads. | Không import alpha/pickle; path/symlink safe; incomplete files không vào certified snapshot. |
| Q121-13-W03 — Returns normalization | Flow-aware TWR/unitization, FX, capital basis, simple/log views, invalidity/status ledger. | Không epsilon-clamp bankruptcy, no deposit-as-alpha, no weighted-log portfolio math. |
| Q121-13-W04 — Comparability planner | Per-purpose stage/overlap/economic/capital/fidelity checks, no-trade vs missing, regular/irregular clocks. | Insufficient data trả useful remediations; retrospective overlay không thành as-of evidence. |
| Q121-13-W05 — Public service and alias | Một QuantBTDiagnostics canonical layer, APF alias, typed errors, pagination/export schemas; frames và folders đều dùng được. | Notebook/CLI/portal wrapper numerical result same; no FastAPI/DB requirement trong core. |
| Q121-13-W06 — Cache/performance/contracts | Column pruning, shared panels, incremental updates với exact invalidation, schema migration fixtures. | Sample universe đổi thì recompute affected matrix; no cache reuse stale flow/FX/roles. |

### Q121-13.C — Toán học, contracts và conformance

Áp dụng contracts được trỏ trong Traceability; nếu actual source khác, ghi ADR và migration, không tự đổi economics để khớp code cũ. Hand-calculated oracle dùng tiny event tape trước randomized/property tests. Metamorphic prerequisites ở §20.11 và §34 phải giữ.

**Test register cần bao phủ:** API-01–API-27/API-35–API-40; A121-01–A121-08/A121-11/A121-12/A121-23/A121-24; R121-10/R121-16.

Mỗi expected output phải có amounts/units/event order/status, không chỉ count tests. Public-helper equivalence chỉ có ý nghĩa khi cùng contract; claims khác fidelity được report chứ không ép parity.

### Q121-13.D — Hiệu năng và cách tránh tests kéo dài

Không rerun backtests để normalize curves; stream bounded chunks, pushdown data, no eager all-folder heavy load.

Test ladder: deterministic tiny → targeted property/differential → short representative pilot → broader benchmark/soak khi phase thật sự cần. Cache chỉ inputs/outcomes có identity tương đương; không cache để bỏ branches lỗi. Collect compute cost và actual visited work.

### Q121-13.E — Deliverables

- `apf_contracts.md`
- `apf_public_api_map.json`
- `legacy_archive_migration.md`
- `return_normalization_fixtures/`
- `archive_security_tests.json`
- `folder_and_frames_examples.py`

### Q121-13.F — Exit gate

Read-only analysis usable với valid Level R inputs; thiếu fields không fabricate. API examples phải chạy trên installed candidate, không chỉ snippets.

Ngoài gate riêng: `zero known unresolved in-scope correctness debt`; tests NOT_RUN/SKIPPED không thành PASS; compatibility và data limitations có impact cụ thể. Duyệt source ở phase này không tự promote toàn release.

### Q121-13.G — Rollback/compatibility

New artifacts use output root/new revision; preserve inputs và previous schema readers. No portal deployment permissions.

### Q121-13.H — Báo cáo bắt buộc

Input coverage, flows/FX corrections, exact/approximate return statuses, unresolved attribution, metadata và same-source parity.

Dùng common report schema §35.2–35.3, kèm planned-vs-actual, source/artifact identities, tests, evidence, domain conclusions allowed/not-allowed, performance, missing data và next decision. Trạng thái merge/publish tách trạng thái source/tests; không thay rules CLAUDE.md/AGENTS.md mà bổ sung requirements này.

### Q121-13.I — Bổ sung nghiệm thu V1.4: APF identity, vintage và read-only inputs

Actual artifacts từ standardized core kết nối directory/frames; no unknown-flow TWR, no future best-run selection; corrections giữ observed vintage, snapshot stable khi live append.

**Artifacts bổ sung/tái sử dụng:** `apf_source_contract_receipts.json`, `asof_archive_mutation_tests.json`.

**Acceptance mapping:** CAU-12/15; ECO-09/10; existing API/A121 mandatory rows.

Đọc [Chương37–43](#v14-handoff) cùng phase này. Rows còn thiếu data/implementation giữ BLOCKED/NOT_RUN; no unit-only full-chain certificate. Không tăng phase/WP counts, không thay existing scope/defaults, không đòi long L2 để chặn independent economic tests.


---

<a id="q121-14"></a>
## Q121-14 — APF dependence, marginal economics và research–execution audit

**Mục tiêu:** Đo candidate có contribution thực trong mandate/portfolio cụ thể, không chỉ correlation hoặc in-sample optimizer gain.

**Dependencies:** Q121-13.
**Traceability:** §24/26.8–26.10, §32; #72. Joint replay lanes additionally depend on11/12..
**Trạng thái ban đầu:** `PLANNED / TESTS_NOT_RUN / NO_CAPABILITY_PROMOTED`.

### Q121-14.A — Phạm vi và những việc không làm

Analytics từ qualified artifacts có thể hoàn thành sớm; EXECUTION_VERIFIED status đợi package/shared-account capability và replay thật.

### Q121-14.B — Work packages

| ID | Công việc/cách làm | Acceptance evidence |
|---|---|---|
| Q121-14-W01 — Dependence/positioning | Pearson log/simple, Spearman, MI gated, signed clone/hedge, leadlag/active-time diagnostics, tail/factor/behavior panels. | High MI hedge không auto loại; sample counts/uncertainty/staleness hiện rõ. |
| Q121-14-W02 — Marginal contribution | P0/Pcash/Pnew/replacement, common capital/risk, small registered size grid và opportunity-cost accounting. | Same-period paired deltas, no cash-dilution false edge, no after-the-fact best-weight confirmation. |
| Q121-14-W03 — Allocator/statistical validity | Shrinkage covariance/PSD, constrained allocator research reuse, train/evaluation split, attempt ledger, paired-block and support gates. | Expanded in-sample optimum không chứng minh edge; no future-trained weights. |
| Q121-14-W04 — Risk/capacity and real replay | Stress shared collateral/venue/borrow/liquidity, risk contributions, shortlisted portfolio replay via QuantBT. | Reactive commands rerun khi state khác; return-screen status không nâng venue execution claim. |
| Q121-14-W05 — Execution bridge | Pin same-alpha revision/initial state/capital; policy replay, observed intents, recorded-fill reconciliation và discrepancy ledger. | No stage stitching/no invented causal attribution/no deleting actual fills. |
| Q121-14-W06 — Dossier and decisions | Vector verdicts, primary endpoint + non-inferiority, multiple baseline identities, evidence refs, plots data và remediation checklist. | No score mutation/auto capital writes; unknown effect stays inconclusive, not no-edge. |

### Q121-14.C — Toán học, contracts và conformance

Áp dụng contracts được trỏ trong Traceability; nếu actual source khác, ghi ADR và migration, không tự đổi economics để khớp code cũ. Hand-calculated oracle dùng tiny event tape trước randomized/property tests. Metamorphic prerequisites ở §20.11 và §34 phải giữ.

**Test register cần bao phủ:** I72-01–I72-22; API-28–API-34; A121-09–A121-24; applicable T49/T64/T69/T70.

Mỗi expected output phải có amounts/units/event order/status, không chỉ count tests. Public-helper equivalence chỉ có ý nghĩa khi cùng contract; claims khác fidelity được report chứ không ép parity.

### Q121-14.D — Hiệu năng và cách tránh tests kéo dài

Candidate-add incremental path chỉ khi sample/estimator unchanged; MI/bootstrap resource budget, share prepared data, no repeated report reconstruction.

Test ladder: deterministic tiny → targeted property/differential → short representative pilot → broader benchmark/soak khi phase thật sự cần. Cache chỉ inputs/outcomes có identity tương đương; không cache để bỏ branches lỗi. Collect compute cost và actual visited work.

### Q121-14.E — Deliverables

- `apf_recipe_registry.json`
- `apf_mathematical_oracles.json`
- `apf_controls_results.json`
- `marginal_allocation_surface.parquet`
- `execution_bridge_cases/`
- `apf_report.md/json`

### Q121-14.F — Exit gate

Numerical/statistical/financial claims scoped riêng. Replay lane không COMPLETE khi chỉ có mixture arithmetic; test current actual data only when provided/permission.

Ngoài gate riêng: `zero known unresolved in-scope correctness debt`; tests NOT_RUN/SKIPPED không thành PASS; compatibility và data limitations có impact cụ thể. Duyệt source ở phase này không tự promote toàn release.

### Q121-14.G — Rollback/compatibility

APF output immutable revision; fallback to qualified descriptive view when deeper evidence missing, không âm thầm đổi primary question.

### Q121-14.H — Báo cáo bắt buộc

Có/không contribution under which policy; intervals/materiality/support; changes to portfolio risk/cost/capacity; mọi failed/noisy scenarios giữ.

Dùng common report schema §35.2–35.3, kèm planned-vs-actual, source/artifact identities, tests, evidence, domain conclusions allowed/not-allowed, performance, missing data và next decision. Trạng thái merge/publish tách trạng thái source/tests; không thay rules CLAUDE.md/AGENTS.md mà bổ sung requirements này.

### Q121-14.I — Bổ sung nghiệm thu V1.4: APF causal decisions và execution bridge

So same-period returns/factors với uncertainty/support; allocator as-of; external observed-intent/fill replay khác policy rerun. Shared-account contribution cần actual replay, không giả netting benefit.

**Artifacts bổ sung/tái sử dụng:** `apf_causality_execution_bridge.json`, contribution controls và qualified result schemas.

**Acceptance mapping:** CAU-12/15/16; ECO-09/10; ACC-10. Joint replay integration chờ11/12 như existing DAG.

Đọc [Chương37–43](#v14-handoff) cùng phase này. Rows còn thiếu data/implementation giữ BLOCKED/NOT_RUN; no unit-only full-chain certificate. Không tăng phase/WP counts, không thay existing scope/defaults, không đòi long L2 để chặn independent economic tests.


---

<a id="q121-15"></a>
## Q121-15 — Native performance, WFO integration và full public result closure

**Mục tiêu:** Tối ưu end-to-end đúng economics và nối toàn capabilities vào research/public surfaces đã nâng cấp, không chỉ Rust microbench.

**Dependencies:** Q121-12, Q121-13, Q121-14.
**Traceability:** §18/26.12/27.6, §31.6–31.8; Mode4/Mode5 và existing samplers.
**Trạng thái ban đầu:** `PLANNED / TESTS_NOT_RUN / NO_CAPABILITY_PROMOTED`.

### Q121-15.A — Phạm vi và những việc không làm

Đây không là bắt đầu performance sau14; baseline/instrumentation đã có từ01 và tests mỗi phase. Phase15 là combined closure.

### Q121-15.B — Work packages

| ID | Công việc/cách làm | Acceptance evidence |
|---|---|---|
| Q121-15-W01 — Evaluator integration | Public target/portfolio/event/arb/options factories và specialized evaluators; required lifecycle feeds và capability plan. | Requested/resolved backend/financial authority đúng; helper benchmark không thay public path. |
| Q121-15-W02 — Prepared/native batch | Reuse market/rates/profile plans, worker scratch, numeric score matrices, no O(T) repeated copies per fold/scenario khi avoidable. | Different candidate intents storage thật được budget; no unsafe zero-copy promise. |
| Q121-15-W03 — Reactive/performance | Profile context, native getter/writer boundaries, order scans, risk invalidation, reset/export; optimize measured hotspots. | Same callbacks/wake semantics and actual fills; no compile-arbitrary-Python claim. |
| Q121-15-W04 — WFO correctness | Mode4 causal cutoffs, Mode5 calibration/diagnostics, samplers/pruning/checkpoints, resets vs carried deployment và full trial lineage. | No methods/fold/parameter changes vì backend; score-audit selected replay identical financial contract. |
| Q121-15-W05 — APF and audit costs | Streaming/export/watermarks, incremental panels, mandatory ledgers, slow consumers/backpressure. | No loss of trial/flow/completion evidence to claim speedup; durable result status truthful. |
| Q121-15-W06 — Combined qualification | Paired B0/B1/B2 workloads, cold/warm/end-to-end, memory/CPU budget, ablation và locked thresholds. | Each target workload PASS/REGRESSION/INCONCLUSIVE with data; no one headline speedup. |

### Q121-15.C — Toán học, contracts và conformance

Áp dụng contracts được trỏ trong Traceability; nếu actual source khác, ghi ADR và migration, không tự đổi economics để khớp code cũ. Hand-calculated oracle dùng tiny event tape trước randomized/property tests. Metamorphic prerequisites ở §20.11 và §34 phải giữ.

**Test register cần bao phủ:** T65/T68–T75; R121-01/R121-03/R121-07/R121-09/R121-12/R121-13/R121-14/R121-16; A121-19/A121-24.

Mỗi expected output phải có amounts/units/event order/status, không chỉ count tests. Public-helper equivalence chỉ có ý nghĩa khi cùng contract; claims khác fidelity được report chứ không ép parity.

### Q121-15.D — Hiệu năng và cách tránh tests kéo dài

Actual work counters và artifact hashes; p95/RSS/phase decomposition. PGO/allocator after structure, validate held-out workload; no fast-math shortcut.

Test ladder: deterministic tiny → targeted property/differential → short representative pilot → broader benchmark/soak khi phase thật sự cần. Cache chỉ inputs/outcomes có identity tương đương; không cache để bỏ branches lỗi. Collect compute cost và actual visited work.

### Q121-15.E — Deliverables

- `public_capability_resolution.json`
- `wfo_methodology_regression.json`
- `performance_paired_results.json`
- `memory_soak_report.json`
- `audit_retention_parity.json`
- `optimization_ablation.md`

### Q121-15.F — Exit gate

Không known in-scope financial regression. Existing route speed gate hoặc preapproved exception có evidence; changed-economics workloads riêng. No silent fallbacks.

Ngoài gate riêng: `zero known unresolved in-scope correctness debt`; tests NOT_RUN/SKIPPED không thành PASS; compatibility và data limitations có impact cụ thể. Duyệt source ở phase này không tự promote toàn release.

### Q121-15.G — Rollback/compatibility

Route-specific feature/default controls; keep previous installed artifact for reproduction; changes code invalidate affected certificates.

### Q121-15.H — Báo cáo bắt buộc

What made faster/slower, same-semantic proof, worst-case/resource behavior, regression roots và no missing WFO research rows.

Dùng common report schema §35.2–35.3, kèm planned-vs-actual, source/artifact identities, tests, evidence, domain conclusions allowed/not-allowed, performance, missing data và next decision. Trạng thái merge/publish tách trạng thái source/tests; không thay rules CLAUDE.md/AGENTS.md mà bổ sung requirements này.

### Q121-15.I — Bổ sung nghiệm thu V1.4: Cross-route/WFO/retention/performance closure

Freeze cùng economics khi benchmark; no stale reactive tapes, no future model params; verify modes/samplers/trial ledgers và supported resume. Native false ownership/GIL/unsafe state không được bỏ vì speed.

**Artifacts bổ sung/tái sử dụng:** `ecosystem_route_conformance.json`, `wfo_causal_no_regression.json`, `bounded_test_resource_receipts.json`.

**Acceptance mapping:** CAU-01/02/06/08/09/10/11/13/14; ECO-01/02/03/05/06/07/08; ACC-05/06/07/08/11.

Đọc [Chương37–43](#v14-handoff) cùng phase này. Rows còn thiếu data/implementation giữ BLOCKED/NOT_RUN; no unit-only full-chain certificate. Không tăng phase/WP counts, không thay existing scope/defaults, không đòi long L2 để chặn independent economic tests.


---

<a id="q121-16"></a>
## Q121-16 — Independent validation, package/docs và release-candidate handoff

**Mục tiêu:** Kết thúc bằng package có capability/evidence rõ, không chỉ source đã merge hoặc docs có tên feature.

**Dependencies:** Q121-12, Q121-13, Q121-14, Q121-15.
**Traceability:** §20/22/28, §33–36; toàn issue #68–#72 và closed regressions.
**Trạng thái ban đầu:** `PLANNED / TESTS_NOT_RUN / NO_CAPABILITY_PROMOTED`.

### Q121-16.A — Phạm vi và những việc không làm

Build/test/review handoff; release publish, production activation và real trades phải có quyền riêng.

### Q121-16.B — Work packages

| ID | Công việc/cách làm | Acceptance evidence |
|---|---|---|
| Q121-16-W01 — Independent challenge | Oracle/differential/mutation suites; external fixtures chỉ trong common supported contracts; first-divergence analysis. | Không nới tolerance, không gọi synthetic-only tests là live venue proof. |
| Q121-16-W02 — Installed artifacts | Core/native pair, schema/ABI negotiation, wheel ngoài checkout, sdist→wheel, resources/typed package, supported platforms. | Single canonical source, no reintroduced mirror/path hacks; actual imports/artifacts pinned. |
| Q121-16-W03 — Public docs/examples | API reference, economics/timing defaults, APF notebook and folder examples, limitations, historical companion handoff và migration. | Executable examples tested on candidate wheel; unsupported capabilities rõ trước expensive run. |
| Q121-16-W04 — Issue resolution evidence | Update issue register với source/public fixtures/first divergence/resolution, preserve #30/#41 regressions. | #68–#72 đều có evidence hoặc explicit owner-approved scope/block; không auto-close GitHub. |
| Q121-16-W05 — Release matrix and rollback | Actual maturity per contract, known limitations vs defects, change log, rollback flags/artifacts và evidence index. | No declared exactness beyond evidence; no unresolved in-scope defect hidden as limitation. |
| Q121-16-W06 — Reviewer/owner handoff | Independent reviewer receipt, phase report index, approved/merged hashes khi được phép, final package validation status. | WAITING_OWNER_REVIEW/READY_FOR_RELEASE_REVIEW không tự là published; no mainnet action. |

### Q121-16.C — Toán học, contracts và conformance

Áp dụng contracts được trỏ trong Traceability; nếu actual source khác, ghi ADR và migration, không tự đổi economics để khớp code cũ. Hand-calculated oracle dùng tiny event tape trước randomized/property tests. Metamorphic prerequisites ở §20.11 và §34 phải giữ.

**Test register cần bao phủ:** All applicable T01–T80, I72-01–22, API-01–40, E121-01–48, R121-01–16, A121-01–24; companion HDT referenced not claimed executed here.

Mỗi expected output phải có amounts/units/event order/status, không chỉ count tests. Public-helper equivalence chỉ có ý nghĩa khi cùng contract; claims khác fidelity được report chứ không ép parity.

### Q121-16.D — Hiệu năng và cách tránh tests kéo dài

Final clean-process smoke/bench same candidate artifact; performance certificates gắn hashes cuối, không source trước patch cuối.

Test ladder: deterministic tiny → targeted property/differential → short representative pilot → broader benchmark/soak khi phase thật sự cần. Cache chỉ inputs/outcomes có identity tương đương; không cache để bỏ branches lỗi. Collect compute cost và actual visited work.

### Q121-16.E — Deliverables

- `release_capability_matrix.json`
- `installed_artifact_receipts.json`
- `full_test_and_mutation_index.json`
- `issue_resolution_register.json`
- `documentation_example_results.json`
- `release_candidate_report.md/json`

### Q121-16.F — Exit gate

Mandatory target rows đạt contract/public/wheel/docs gates; optional/profile gaps có status. Full test evidence reproducible; missing approval means wait not publish.

Ngoài gate riêng: `zero known unresolved in-scope correctness debt`; tests NOT_RUN/SKIPPED không thành PASS; compatibility và data limitations có impact cụ thể. Duyệt source ở phase này không tự promote toàn release.

### Q121-16.G — Rollback/compatibility

Rollback chỉ thay candidate route/artifact khi approved; giữ original/revised evidence, không rewrite live facts. Production activation nằm ngoài plan này.

### Q121-16.H — Báo cáo bắt buộc

What is executable/certified/model-based/unsupported, exact five-issue scope, residual risks, all artifacts and explicit decisions needed.

Dùng common report schema §35.2–35.3, kèm planned-vs-actual, source/artifact identities, tests, evidence, domain conclusions allowed/not-allowed, performance, missing data và next decision. Trạng thái merge/publish tách trạng thái source/tests; không thay rules CLAUDE.md/AGENTS.md mà bổ sung requirements này.


### Q121-16.I — Bổ sung nghiệm thu V1.4: Handoff sau đầy đủ capability-scoped evidence

Run candidate installed artifacts trên toàn applicable rows. Preserve original issue export; no blanket PASS/venue-exact. Freeze final three-axis certificates, manifests/repro commands và independent review.

**Artifacts bổ sung/tái sử dụng:** `acceptance_closure_v1_4.json`, final coverage/report index, claims/limitations theo từng capability.

**Acceptance mapping:** All80 supplemental cases applicable +230 inherited requirements; ACC-01/08/09/10/11/12 và ECO-01/05/09/10/11/12 ưu tiên public artifact checks.

Đọc [Chương37–43](#v14-handoff) cùng phase này. Rows còn thiếu data/implementation giữ BLOCKED/NOT_RUN; no unit-only full-chain certificate. Không tăng phase/WP counts, không thay existing scope/defaults, không đòi long L2 để chặn independent economic tests.


---

<a id="v13-tests"></a>
<a id="chapter-34"></a>
# 34. Conformance register bổ sung và chiến lược kiểm chứng

**V1.4 register note:** Chương34 giữ230 requirement records kế thừa. Thêm80 acceptance refinements ở Chương38–42 (HDA/LEG/ATM/CAU/ECO/ACC), tổng310 records được map trong [Chương43](#v14-phase-binding). Đây không phải số tests pass hoặc independent market experiments; một refinement có thể chia sẻ fixture với parent requirement.

**Chỉ là yêu cầu kiểm thử tại thời điểm soạn.** E121-01…48, R121-01…16 và A121-01…24 chưa phải tests QuantBT đã chạy. Cộng với 142 requirements T01–80/I72-01–22/API-01–40 có **230 requirements trong main guide**. Catalogue historical HDT-01…40 vẫn do data agent sở hữu, không tính vào số core tests đã pass. Một requirement có thể cần nhiều test functions; một fixture có thể chứng minh nhiều requirements nhưng report phải map rõ, không nhân pass count tùy ý.

## 34.1 Economics/product/lifecycle — E121

| ID | Chủ đề | Fixture/input | Expected | Phase |
|---|---|---|---|---|
| E121-01 | Stable identity qua tick update | Giữ một holding, đổi tick/lot metadata version theo effective event; rename display alias. | Một physical holding, historical fills giữ definition cũ, commands mới dùng rule mới. | 02,06 |
| E121-02 | Domain của giá/rates | Signed spread −2→1, option zero payoff, inverse underlying0, funding âm. | Signed/zero accepted đúng profile; inverse undefined reject; missing không biến thành0. | 02,06 |
| E121-03 | Common lots và feasible rounding | Capacity0.50, steps0.06/0.10 và ratio1; thêm unequal multipliers. | Unit-ratio common size0.30; every leg feasible; residual và infeasibility explicit. | 02,11 |
| E121-04 | Borrow không income | Borrow40 base vào account có NAV100 theo constant FX. | Asset+40 và liability+40; NAV100; borrow capacity giảm đúng. | 04,05 |
| E121-05 | Accrue/capitalize/pay interest | D100, accrued5; capitalize hoặc pay theo hai policies riêng. | Accrual giảm equity5; cap/pay không expense lần hai; source event apply once. | 04,05 |
| E121-06 | Repay principal và liquidity | Partial repay dùng spendable asset; locked asset cùng số lượng tồn tại. | Locked không được spend; principal/payable waterfall đúng, unresolved debt được giữ. | 04,05 |
| E121-07 | Spot fees nhiều currency | Buy2 at100; fee quote1 hoặc base0.002 hoặc third-token amount. | Debit đúng asset; net acquired qty và NAV đúng; no duplicate quote fee. | 04,08 |
| E121-08 | Periodic variation settlement | Wallet1000, long1 basis100, mark110, settle rồi mark105/close. | Equity1010 trước/sau settle; basis110; final1005 trước fees; không đóng campaign ở settle. | 06,12 |
| E121-09 | Inverse settlement | Fixed quote-face-value hợp đồng, settlement native base và FX đổi. | Native payoff theo reciprocal; wallet/UPL/reset/FX reconcile đúng từng event. | 06,12 |
| E121-10 | Receivable chưa spendable | Positive derivative settlement entitlement nhưng payment trễ. | NAV có claim theo valuation, cash chỉ credit khi paid; request dùng claim như cash bị chặn. | 04,06 |
| E121-11 | Option premium/value | Long/short premium-based option ở same mark; fee riêng. | Premium đi cùng option asset/liability; proceeds không tự profit; no double premium expense. | 04,06 |
| E121-12 | European expiry/fixing | Expiry, fixing publication và payment không cùng timestamp. | Payoff đúng definition; strategy không đọc future fixing; obligations còn đến settle. | 06,12 |
| E121-13 | Physical exercise profile | Call1 K100 underlying120 chuyển thành underlying1 và strike payment. | NAV continuity trong ideal fixture; risk/fees/borrow nếu thiếu cash theo policy; unsupported profile reject sớm. | 06,12 |
| E121-14 | Quanto chưa đủ definition | Request quanto nhưng thiếu conversion/payoff convention. | Preflight unsupported; không dùng linear/inverse fallback. | 02,06 |
| E121-15 | Rebase/share economic equivalence | Qty10→11 at underlying50 và share10 ratio1→1.1. | Economic value550 trong cả hai; không credit cùng yield hai lần. | 05,12 |
| E121-16 | Reward accrual/payout | Reward claim5 đã được mark, payment chuyển thành token/cash. | NAV không tăng lần hai khi trả; recipients/account transfer đủ lineage. | 05,12 |
| E121-17 | Redemption partial/locked | Redeem10, lock, trả4 rồi6; reward eligibility đổi trong lúc chờ. | Spendable/claim/eligibility từng bước đúng; terminal claim không bị xóa. | 05,12 |
| E121-18 | Cross-account transfer | Transfer30 từ A100 sang B0, có in-transit và fee. | Aggregate100 trừ fee tại mọi stage; A/B không đồng thời spend cùng30. | 05,11 |
| E121-19 | Borrow recall/forced repayment | NAV dương nhưng debt due bằng currency thiếu, collateral liquid khác. | Explicit conversion/repay actions hoặc shortfall; không cash giả hoặc liquidation zero-position shortcut. | 05,07 |
| E121-20 | Rate/tier/schedule change | Hourly accrual, rate đổi trong interval, interest-free quota/tier theo profile. | Units/convention/effective time đúng; missing và zero khác; no blanket APR/8760 cho mọi feed. | 05 |
| E121-21 | Fees/rebates/tier causality | Maker/taker mixed fills, fee minimum/rounding, volume tier chuyển sau committed fills. | Per-fill role/currency đúng; không nhìn future tier; aggregate và split fees chỉ bằng khi assumptions cho phép. | 04,08 |
| E121-22 | Issue68 daily funding/binding | Cùng actual position và settlement tape nhưng reporting1m/1D; alias lỗi. | Cashflows reconcile; invalid alias fail; no funding double-count/silent zero. | 05,12 |
| E121-23 | Definition changes with orders | Tick change trong lúc GTC working; symbol rename. | Pending-order action theo profile; historical revisions giữ, no holdings duplication. | 02,06,08 |
| E121-24 | Late/corrected execution | Fill trước cancel-effective nhưng feedback tới sau; corrected fill price same logical ID. | Filled qty không mất; duplicate không nhân; correction có revision và knowledge time. | 03,08 |
| E121-25 | Quote-amount buy và net output | Spend quote budget, walk asks, fee bằng received base; parent gửi leg kế. | Next leg dùng actual available net base; no theoretical gross reuse. | 08,11 |
| E121-26 | FOK/atomic preview failure | Thiếu1lot hoặc final leg/risk check fails trước commit. | Không fill partial ngoài atomic contract; restore account/reserves/liquidity đồng bộ. | 08,11 |
| E121-27 | Economic delta có debt và FX | Receipt exposure500, debt400, short derivative100; thêm FX perturbation. | Base-equivalent delta0 trong exact assumptions; haircut không dùng làm delta. | 04,06,07 |
| E121-28 | Close hedge tăng risk | Joint-risk portfolio có offset, đóng hedge reduce-only. | Assessment có thể tăng requirement; planner không giả reduce-only luôn risk-reducing. | 07,12 |
| E121-29 | Issue71 coherent path | Hai legs exact opposite trên cùng tape, so independent extrema bound; thêm basis shock. | Price component0 cho exact case; joint-basis stress tạo loss thật; stress bound không bị gán historical observed. | 07,09,12 |
| E121-30 | Reservation contention | Hai parents/alpha share cash, pending hedge cancellation. | Không overspend/overhedge; release ở actual effective event. | 04,07,11 |
| E121-31 | Financial clock không bars | Không market bar trong một interval có interest/funding/settlement. | Due events vẫn chạy; data quality không bị dùng để xóa obligations. | 03,05 |
| E121-32 | BBO resolve time và depth | Client quote stale, venue arrival khác; k=1/5/general; chỉ có L1. | Price policy đúng side/time; missing observed level fail hoặc model flag, no invented API enum. | 09,10 |
| E121-33 | Partial parent và bracket | Parent fills30%, tiếp tục working hoặc bị cancel; generic/venue profiles khác. | Protection activation/qty theo effective profile; no full requested quantity children. | 08,10 |
| E121-34 | OCO race/trailing trigger | Sibling cancel latency, stop trigger chưa fill, same-bar high/low ambiguity. | No retroactive cancel; partial/protection updated; no use future extrema. | 08,10 |
| E121-35 | Chase deadline | Post-only chase hit max distance/deadline với phần dư. | Remainder retained, reason explicit; không auto market nếu không policy. | 10 |
| E121-36 | Iceberg child late fill | Child cancel pending rồi replenish; old child late execution. | Parent budget/reservations reconcile, no target reuse twice. | 10 |
| E121-37 | Shared trade/depth budgets | Hai orders/legs dùng cùng trade print/depth level. | Tổng eligible fills không vượt configured consumable budget; candidates khác session độc lập. | 09,11 |
| E121-38 | Book replenishment | Duplicate snapshot, new absolute size, delta add/remove và gap reset. | Declared depletion/replenishment model đúng; không vô hạn refill identical history. | 09 |
| E121-39 | Triangular failure/dust | A→B→C→A với received-asset fee, unequal steps, leg3 reject. | Actual net outputs, currency leftovers/dust và unwind costs giữ; issue70 executable. | 11,12 |
| E121-40 | Cross-venue prefunding | A dư cash, B thiếu; transfer pending. | LegB không dùng cash A trước đúng credit/capacity; own margin failures vẫn xảy ra. | 11,12 |
| E121-41 | Native spread partials | Match ratio một phần ở spread book, remainder còn; independent twoFOK comparison. | Atomic matched ratios khác full completion; separate liquidity và fee attribution. | 11,12 |
| E121-42 | RFQ firm/expiry/access | Quote indicative/expired/wrong account/insufficient size; public print only. | Không fill từ quote không eligible; model-based path explicit. | 11,12 |
| E121-43 | Cycle financing giới hạn | Borrow→convert→collateral loop với zero latency/no fees và capacity limit. | Termination/step/capacity guards; no invented wealth/credit. | 05,11,12 |
| E121-44 | Terminal outstanding state | End dataset còn open orders/debt/claims/unsettled option. | Censored/incomplete status; không free-close/repay hoặc settle theo last price tùy ý. | 05,07,11,12 |
| E121-45 | Halt/delist events | Trading stopped nhưng financing due; missing settlement source. | No new fills contrary status; carry tiếp tục đúng rule; incomplete obligations preserved. | 06,12 |
| E121-46 | Corporate/redenomination guarded | Synthetic split k với inventory/debt/basis, then distribution entitlement. | Value conservation tại exact fixture; unsupported venue action not silently ignored. | 06,12 |
| E121-47 | AMM/chain capability boundary | CLOB request chứa pool swap/bridge/gas/finality requirements. | Preflight unsupported hoặc explicitly modeled adapter; không substitute CLOB no-gas fill. | 11,12 |
| E121-48 | Economic-equivalence/no-free-profit | Zero-cost borrow-repay/conversion cycles, fair-price hedges, simple option terminal payoff identities. | Conservation theo assumptions; fees/rounding/risk breaks reported, không universal riskless claim. | 06,11,12 |

## 34.2 Rust/runtime/integration — R121

| ID | Chủ đề | Fixture/input | Expected | Phase |
|---|---|---|---|---|
| R121-01 | Protocol negotiation | Core/native/result/command versions deliberate mismatch. | Fail-fast actionable, không dùng package version làm mọi ABI. | 02,15,16 |
| R121-02 | Causal microstep ordering | Primary A sinh hedge B nhưng lexicographic venue order ngược. | Cause trước effect; positive latency schedules future, no same-time loop runaway. | 03,11 |
| R121-03 | Deterministic parallel scenarios | Đổi workers/task scheduling, same registered stochastic streams. | Stable outcome/trace theo numeric contract, no cross-scenario shared state. | 03,09,10,15 |
| R121-04 | Exported-view ownership | Python giữ view trong nhiều reset/runs hoặc callback returns. | View vẫn immutable snapshot/leased; no overwritten buffer under old reference. | 03 |
| R121-05 | Callback staging/exception | Callback phát commands rồi raise; callback success có one business reject. | Raise discard staged batch; success preserves per-command semantics, no new all-or-none. | 03,08,10 |
| R121-06 | GIL/lock/cancel stress | Native workers need Python callbacks while caller waits; Ctrl+C at safe boundaries. | No deadlock, resources released, partial status correct. | 03 |
| R121-07 | Fresh versus reused session | Run large/churn/liquidated/exception case rồi tiny run. | Same tiny output as fresh; no stale state, RNG, eligibility/cashflow cursors. | 03,09,15 |
| R121-08 | Transactional delta rollback | Fail at last preview step with mutated reservations/liquidity candidates. | State unchanged precommit; postcommit uses compensation not rollback. | 04,08,11 |
| R121-09 | Risk cache invalidation | Change only mark, FX, debt accrual, reservation or profile. | Incremental equals full-recompute oracle; position-only cache key fails test. | 04,07,15 |
| R121-10 | Knowledge-time correction | Revise old fill/FX at later known time. | Past decision tape unchanged; restated artifact separate, cache revisions invalidated. | 03,13 |
| R121-11 | Union clock/cutoff | Different symbol calendars/no bars at cashflow time; future data mutated. | Events not lost/relabelled; prefix decisions invariant to future changes. | 02,03,05 |
| R121-12 | Retention parity | Score/compact/audit same financial inputs including invalid events. | Financial outcome same; required safety counters never dropped. | 04,05,08,09,10,11,12,15 |
| R121-13 | WFO methodology parity | Fixed candidates/sequential sampler with new economics route. | Mode4 cutoff/pruning and Mode5 calibration roles unchanged; trial audit complete. | 05,15 |
| R121-14 | Prepared path work counters | Many folds/scenarios same data and intents, cache disabled/enabled. | No repeated avoidable market ingestion/report rebuilding; timings same contract. | 09,15 |
| R121-15 | Installed-wheel provenance | Clean env outside checkout and sdist rebuild. | Correct canonical imports/native hash; no root mirror hidden dependency. | 01,16 |
| R121-16 | Resource/artifact failures | Audit queue full, malformed archive, canceled run, output limit and worker crash. | Bounded memory, truthful incomplete status, commit marker only after durable artifacts. | 01,03,09,13,15,16 |

## 34.3 APF economics/statistics/API — A121

| ID | Chủ đề | Fixture/input | Expected | Phase |
|---|---|---|---|---|
| A121-01 | One APF service | Directory, frames, notebook/CLI wrapper route same normalized request. | Same numeric digest; no second portal implementation. | 13,14 |
| A121-02 | Mandate/identity binding | Candidate already constituent, different namespace/revision/params schedule. | Explicit replace/update, no duplicate allocation or ambiguous latest mtime. | 13,14 |
| A121-03 | Scaling/clone invariance | Scale initial equity constant or split sleeve into aliases. | Same comparable returns; aggregate economics unchanged; independent count not inflated. | 13,14 |
| A121-04 | Cashflow unitization | Begin/mid/end period deposit/withdrawal plus internal transfers. | Exact TWR when inputs đủ; approximation named; flows not alpha PnL. | 13 |
| A121-05 | Dual returns/leverage | Two sleeves+50%/−50%, variable leverage and changing capital bases. | Simple-weight portfolio0; log mix not accounting; normalization not false risk equivalence. | 13,14 |
| A121-06 | Bankruptcy/zero variance | Gross return≤0, cash-only and near-zero capital. | Log null+reason, terminal failure retained; no clipping/drop of losing observations. | 13 |
| A121-07 | FX/numeraire view | Same strategy native equity and reporting FX with depeg. | Convert full valuation/flows before returns; native/report dependence distinct. | 13,14 |
| A121-08 | Async/stale marks | Clone with delayed/stale valuations and missing intervals. | Warning/common-clock comparison; no false diversification from data outage. | 13,14 |
| A121-09 | Activity conditional bias | Sparse trades with exact zero-valid days and active-only subset. | Unconditional panel primary; activity diagnostics separate and appropriately labeled. | 14 |
| A121-10 | Tail support and definitions | Small tail sample, tied losses and fractional tail mass. | ES boundary rule đúng; insufficient support not forced confident metric. | 14 |
| A121-11 | As-of eligibility | Modify future run rankings/params/discovery dates. | Past pool/weights untouched; retrospective overlay không thành causal history. | 13,14 |
| A121-12 | Lineage/overlap independence | Many parameter variants and WFO rolling windows overlap. | Counts distinguish observations/windows/independent-ish families; no pseudo-replication. | 13,14 |
| A121-13 | MI/negative hedge | X và−X có high MI, sign opposite. | No auto reject by MI; signed risk and contribution correctly reported. | 14 |
| A121-14 | Covariance/PSD/sample policy | Pair-specific missing calendars and new candidate shrinks common interval. | Optimizer matrix qualified/re-estimated; affected caches invalidated. | 13,14 |
| A121-15 | Paired resampling | Common shocks across all sleeves, bootstrap frozen outcomes. | Resample joint time blocks, not independent columns; inference scope conditional-on-fit clear. | 14 |
| A121-16 | Multiple attempts ledger | Many candidates/weights/models then select winner. | All attempts retained, selection/confirmation roles explicit, no cherry-picked final run. | 14 |
| A121-17 | Materiality/inconclusive | CI crosses zero and meaningful threshold; endpoint weights changed after result. | No automatic no-edge; registered threshold enforced, hindsight revision marked exploratory. | 14 |
| A121-18 | Capital/resource opportunity cost | P0 versus Pcash/Pnew with same capital, margin/borrow/resource limits. | No leverage/cash-dilution false contribution; funding source explicit. | 14 |
| A121-19 | Nonlinear joint replay | Shared margin/impact/reactive response differs standalone mixture. | Return screen labeled approximation; actual replay drives executable conclusion. | 14,15 |
| A121-20 | Positive/null/negative controls | Useful synthetic diversifier, pure noise, redundant clone và harmful tail candidate. | Pipeline capable of distinguishing with registered assumptions/support; no fixed-seed p-value proof. | 14 |
| A121-21 | Attribution/costs | Netting and shared fee/collateral effects among sleeves. | Ledger reconciles +unallocated residual; no double fee or fabricated savings attribution. | 14 |
| A121-22 | Execution bridge separation | Observed fills, observed intents và policy rerun produce different evidence. | Claim scope explicit; no deleting observed data to match simulator. | 14 |
| A121-23 | Partial-data UX | Only equity with flow guarantee; exposure missing; no overlap. | Useful qualified outputs/next-input checklist, not fake complete dossier. | 13,14 |
| A121-24 | Report/score isolation | APF export to folder vs portal chart data, then score comparison. | No source mutation, no QBTS formula change, no capital/live writes; reproducible summaries. | 13,14,15,16 |

## 34.4 Test layers và prerequisites

1. **Pure algebra/domain oracles:** exact quantities, signs, rates, conservation và expected matrices. Không cần market archives lớn.
2. **State-machine tapes:** vài chục/vài trăm ordered events, failures/cancel/partial/settlement boundaries, full expected trace.
3. **Property/mutation tests:** generate hợp lệ theo units/constraints; deliberately inject silent funding0, double fee, missing delta, stale FX, dropped remainder, backward activation. Mỗi mutation trọng yếu phải bị ít nhất một test bắt.
4. **Cross-route differential:** same supplied fills/economic contract; fast/strict khác fills thì so claim/attribution đúng, không ép same NAV bất khả.
5. **Real-strategy pilot:** dùng alpha package đã pin, short interval có đủ behavior, fees/risk thực theo configured profile. Không sửa alpha ngoài adapter contract để test pass.
6. **External/venue fixtures:** reference docs và recorded/demo data phù hợp contracts; current example không chứng nhận historical all-period.
7. **WFO/APF outcome tests:** fixed candidate matrices, causal allocation, null/positive controls; financial correctness gate phải pass trước statistical claim.
8. **Resource/wheel qualification:** cancellation/reset/lifetime/soak và clean installed package. Tests ở source checkout không thay installation evidence.

Không dùng unconditional properties sai: fees per-fill minimum làm split fills khác aggregate; symbol permutation có thể đổi explicit sequential-priority contract; lower gross exposure có thể tăng PM risk; worker changes không giữ adaptive sampling sequence trừ schedule contract yêu cầu.

## 34.5 Tiny expected traces — bắt buộc có numerical values

| Trace | Chuỗi tối thiểu | Kết quả phải kiểm |
|---|---|---|
| Loan | NAV1000, draw100, accrue5, pay5, repay100 | NAV1000→1000→995→995→995; assets/liabilities và expenses không double-count |
| Funding boundary | Short qty3, ref100, rate0.001; requested target10 | Credit0.3 native quote theo actual qty, không1.0 |
| Cash variation | Wallet1000, long1 basis100→mark110→settle→mark105 | Equity1010,1010,1005; wallet1010 ngay sau cash settle |
| Received-asset fee | Buy2 BASE at100 quote/base, fee0.002 BASE | Quote−200; BASE+1.998; next conversion không tiêu2 |
| Transfer | A100, transfer30 pending rồi credit B | Aggregate100 ở tất cả stages nếu no fee, funds không double-spend |
| Partial hedge | Target hedge3, filled1, working1 | Additional1, không2; after cancel effective thì recompute |
| Parent completion | Target10, filled3, IOC canceled leaves | Order terminal, parent completion0.3, abandoned/unallocated7 theo policy |
| Option exercise | Cash1000 + longcall intrinsic20, K100,S120,m1 | After physical exercise: cash900+underlying120=1020, fees riêng |
| APF aggregation | Two funded sleeves +50%/−50%, weights0.5/0.5 | Portfolio simple return0; weighted logs là sai accounting |
| ES tail mass | Losses0,1,3,9 equal mass, worst37.5% | (9+0.5×3)/1.5=7 theo fractional empirical-tail convention |

Đây là hand-computable fixtures đề xuất. Numeric values chỉ áp với units/assumptions đã nêu, không market prediction hoặc fixed fee/margin mặc định.

## 34.6 Counterfactual economics không cần force profitable outcome

Các experiments sau phải có baseline/frozen plan, same cohort, paired scenario streams khi thích hợp và full negative evidence:

| Hypothesis | Controlled experiment | Allowed conclusion |
|---|---|---|
| Fixed-notional khác compounding | Same market/costs, sizing contracts explicit | Difference là semantics, không tự bug hoặc superior strategy |
| Better parent algorithm helps completion | Same target/arrival/deadline/resources; compare filled và unfilled opportunity cost | Chỉ scope liquidity/latency model và sizes đã thử |
| Native spread giảm legging risk | Same intended package; native spread-book vs independent legs, each correct data | Không tự claim same price/full completion |
| PM tăng feasible capital | Same holdings/risk snapshot, gross profile vs qualified joint-risk profile | Capacity/risk differences, không arbitrage profit guarantee |
| APF candidate helps portfolio | P0/Pcash/Pnew, frozen mandate, risk/capital/cost parity | Additive/detrimental/inconclusive theo scope; no auto deploy |
| Low correlation is useful | Contrast low-corr candidate, common-tail candidate, hedge và clone | Dependency chỉ là một input, không complete admission rule |

Đánh giá một simulation model bằng “strategy lời hơn” là sai tiêu chí. Model làm giảm PnL nhưng account/fills sát contract hơn vẫn là improvement về correctness.

## 34.7 Evidence IDs, manifest và claim blockers

Every result có test_id, hypothesis_id nếu applicable, run_id, source/native/data/profile hashes, command, exit code, numeric expected/actual, environment, timings và artifact refs. `SKIPPED`, `NOT_RUN`, `BLOCKED_DATA`, `INVALID_INPUT`, `INCONCLUSIVE_STATISTICS` không được gom PASS. Một unsupported-contract rejection test pass chỉ chứng minh guard hoạt động, không chứng minh feature executable.
When financial validity fails, keep curves/logs for debugging but result claim is `NOT_EVALUABLE`. Không đưa invalid run vào positive/no-edge portfolio conclusions. Failed/canceled trials giữ research lineage, không trả arbitrary−1e9 như successful economic score nếu optimizer contract có FAIL status.


---

<a id="v13-governance"></a>
<a id="chapter-35"></a>
# 35. Traceability, báo cáo mỗi phase, release gates và an toàn thực hiện

## 35.1 Requirement → discussion → phase → evidence

| Requirement/issue | Specification chính | Phases chịu trách nhiệm | Evidence để đóng |
|---|---|---|---|
| #68 funding/daily/symbol | §2.3, §9–10, §30.7 | [01](#q121-01), [02](#q121-02), [05](#q121-05), [12](#q121-12), [15](#q121-15), [16](#q121-16) | Alias binding, actual entitlement, no-bar funding, public evaluator + WFO fixtures |
| #69 spot/debt | §2.4, §7, §30.2/30.4 | [02](#q121-02), [04](#q121-04), [05](#q121-05), [07](#q121-07), [12](#q121-12), [16](#q121-16) | Native-currency postings, borrow capacity/interest, actual spot fills, repayment |
| #70 triangular | §2.5, §15.8, §30.9 | [08](#q121-08), [09](#q121-09), [11](#q121-11), [12](#q121-12), [16](#q121-16) | 3+leg actual net outputs, leftovers/dust/unwind, no invented atomicity |
| #71A receipt drift | §2.6, §10.4, §30.5 | [05](#q121-05), [06](#q121-06), [07](#q121-07), [11](#q121-11), [12](#q121-12) | Rebase/share reward fixtures, debt-adjusted exposure, actual hedge orders |
| #71B joint liquidation | §2.7, §11, §14.7 | [03](#q121-03), [07](#q121-07), [09](#q121-09), [12](#q121-12), [16](#q121-16) | Coherent path vs independent-extrema stress; no close-only workaround |
| #72 APF | §24, §26, §32 | [13](#q121-13), [14](#q121-14), [15](#q121-15), [16](#q121-16) | Folder/frames API, return provenance, economic controls, actual replay bridge |
| R-PROD/R-SIZE | §4/6/8/16/30 | [02](#q121-02), [04](#q121-04), [06](#q121-06), [12](#q121-12) | Identity/units/basis/timing/sizing matrix và counterexamples |
| R-CLOCK/R-CARRY | §9/10/30.7 | [03](#q121-03), [05](#q121-05), [06](#q121-06) | Causal microsteps và all mandatory obligations apply once |
| R-ORDER/R-ALGO | §12/13 | [08](#q121-08), [10](#q121-10), [16](#q121-16) | Complete transition/combination tables, actual events và parent completion |
| R-LIQ/R-PKG | §14/15/27.4 | [09](#q121-09), [11](#q121-11), [12](#q121-12) | Shared consumption, residual, RFQ/spread data qualification |
| R-RISK/R-OPT | §11/16/30.3–30.5 | [06](#q121-06), [07](#q121-07), [12](#q121-12) | Payoff/settlement/margin breakdown and joint risk fixtures |
| R-EVID-API/R-XSTAGE | §26/32 | [13](#q121-13), [14](#q121-14), [16](#q121-16) | Sealed snapshots, as-of/live split, no score or capital mutation |
| R-PERF/R-OUT | §17/18/31 | [03](#q121-03), [04](#q121-04), [09](#q121-09), [13](#q121-13), [15](#q121-15), [16](#q121-16) | Same-economics retention parity, public E2E benchmarks/limits |
| R-DATA-BOUNDARY | Companion + §27/30/32 | [02](#q121-02), [05](#q121-05), [06](#q121-06), [09](#q121-09), [13](#q121-13) | Consumer manifests + tiny dataset bundles + gap status |
| Closed #30/#41 | Source export và existing regressions | [01](#q121-01), [04](#q121-04), [08](#q121-08), [15](#q121-15), [16](#q121-16) | Không reopen mặc định, giữ tests/lifecycle/sizing/fee/casual masks không regression |

Tất cả 96 WPs phải có record tương ứng trong implementation tracker. Một issue có thể đi qua nhiều phase; không đóng nó chỉ vì một phase helper pass. Final close recommendation chờ public-path, docs và artifact evidence liên quan.

## 35.2 Mẫu `phase-report.md` bắt buộc

Áp dụng bổ sung rules CLAUDE.md/AGENTS.md của repo; không thay thế quy tắc agent/maintainer. Các mục phải có nội dung cụ thể, không boilerplate “đã hoàn thành tốt”.

```text
# Q121-NN — Phase Report
1. Status và phạm vi thật đã làm
   PLANNED / IN_PROGRESS / BLOCKED_* / PHASE_REVIEW_READY / APPROVED_COMPLETE
   Source-ready, tests-ready, merge-ready, release-ready là trạng thái riêng.
2. Baseline → candidate
   Approved base SHA, commit/worktree state, core/native identities, locks,
   data/profile snapshots, source protection và quyền sử dụng.
3. Planned vs actual
   Mỗi WP: implemented / verified-existing / changed / not-done,
   yêu cầu nào bị ảnh hưởng, dependency và scope-change approval.
4. Source/API/authority mapping
   Public route, actual implementation symbols, owner của financial state,
   cấu phần tái sử dụng và lý do cho code mới.
5. Methodology/economic decisions
   Equations/units/timing, changed semantics, assumptions, support/coverage.
6. Tests và first divergence
   IDs, command, seed, expected/actual, pass/fail/skipped/not-run,
   mutation/differential/oracle/venue scope; links immutable artifacts.
7. Economics/outcome interpretation
   Điều đã chứng minh, điều chưa chứng minh, alternative explanations,
   kết quả âm/inconclusive; không đo quality engine bằng profitability.
8. Performance/resources
   Same-contract baseline/candidate, cold/warm, median/p95/RSS,
   counters/copies/callbacks/audit bytes và regression budget.
9. Public usability/compatibility
   Notebook/CLI/folder/in-memory examples, errors, migrations, unsupported rows.
10. Open defects, technical debt và limitations
    Distinguish defect / missing data / declared approximation / optional scope.
11. Potential và next evidence
    Hướng có còn hợp lý không, vì sao, thử nghiệm tối thiểu tiếp theo;
    không đổi mục tiêu sau khi nhìn outcome mà không ghi decision.
12. Rollback và review receipts
    Feature/contract rollback, actual reviewed SHA/checks/PR nếu có,
    thiếu approval/merge thì không DONE/published.
13. Artifact index
    Hashes/row counts/coverage/reproduce instructions; không tokens/secrets.
```

**Hướng đã được chứng minh** phải có tiêu chí scope, không chỉ “có potential”. Với APF, nếu pipeline đúng nhưng candidate không có contribution thì phase vẫn có thể đạt implementation gate; scientific verdict ghi âm/inconclusive. Với economic engine, không tồn tại acceptance criterion “alpha phải lời”.

## 35.3 Mẫu strict JSON song song

```json
{
  "schema": "quantbt.phase_report.v1_3",
  "phase_id": "Q121-01",
  "status": "PLANNED",
  "source": {
    "approved_base_sha": null,
    "candidate_sha": null,
    "dirty_tree_recorded": false,
    "core_version": null,
    "native_version": null,
    "artifact_digests": []
  },
  "execution": {
    "repository_modified": false,
    "market_backtest_run": false,
    "private_api_called": false,
    "live_actions_authorized": false
  },
  "work_packages": [],
  "contracts_changed": [],
  "issue_refs": [68, 69, 70, 71, 72],
  "tests": {
    "planned": 0,
    "run": 0,
    "passed": 0,
    "failed": 0,
    "skipped": 0,
    "not_run": 0,
    "result_manifest": null
  },
  "validity": {
    "financial": "NOT_EVALUATED",
    "causality": "NOT_EVALUATED",
    "numeric": "NOT_EVALUATED",
    "data_coverage": "NOT_EVALUATED",
    "public_route": "NOT_EVALUATED"
  },
  "performance": {
    "comparison_scope": null,
    "status": "NOT_MEASURED",
    "baseline_contract_hash": null,
    "candidate_contract_hash": null,
    "artifacts": []
  },
  "claims": {
    "allowed": [],
    "not_allowed": [],
    "evidence_class": "PLAN_ONLY"
  },
  "open_defects": [],
  "declared_limitations": [],
  "scope_changes": [],
  "review": {
    "reviewer": null,
    "reviewed_sha": null,
    "receipt": null,
    "merge_state": "NOT_REQUESTED",
    "release_state": "NOT_REQUESTED"
  },
  "artifacts": []
}
```

Template trên cố ý `PLANNED` và counts0, không fabricated results. Khi tests được chạy, count fields reconcile với manifest; chỉ summary counts không đủ. Artifact references phải resolve được từ allowed evidence root hoặc immutable URI, không dùng sandbox path của tác giả tài liệu như production path.

## 35.4 Maturity, phase state và release state không nhập làm một

**Capability:** `SCHEMA_ONLY → EXECUTABLE_EXPERIMENTAL → DOMAIN_CERTIFIED → EXPLICIT_NATIVE → AUTO_ELIGIBLE`. Có thể có `UNSUPPORTED` với well-tested guard. Venue/profile fidelity là axis độc lập.

**Work package:** `PLANNED / IN_PROGRESS / VERIFIED_EXISTING / IMPLEMENTED_TESTED / BLOCKED / REVIEW_READY / APPROVED`.

**Scientific hypothesis:** `NOT_EVALUABLE / INCONCLUSIVE / SUPPORTS_WITHIN_SCOPE / NO_MATERIAL_GAIN_WITHIN_SCOPE / CONTRADICTS_WITHIN_SCOPE`.

**Release:** `SOURCE_READY / ARTIFACT_BUILT / CANDIDATE_QUALIFIED / WAITING_OWNER_REVIEW / APPROVED_FOR_PUBLISH / PUBLISHED`. Chỉ quyền/receipt thực mới đổi state. Chưa publish không được viết package version đã available.

No regressions gate không yêu cầu mọi route thắng mọi comparator. Nhưng scope reduction, slower public paths hoặc unsupported requirement phải có disposition riêng; không đổi “phase done” để che chúng.

## 35.5 Core/data/consumer handshake và mini vertical slices

**V1.4 normative supplement:** áp dụng [acceptance-data packs và opening-state contract](#v14-handoff), [sparse horizon/budgets](#v14-testplan) và five handoff manifests trước dependent implementation. Bảng dưới giữ use-case inventory; không tự gắn raw data qualification nếu mới có tên slice.

Historical companion V1 giữ nguyên file/hash; các inputs mới của settlement, recalls, signed prices, corporate actions/on-chain được gửi qua `DataRequirementsDelta`, không tự append downloader tasks vào main core.

| Slice | Dữ liệu từ data agent | Chứng minh core cần trả |
|---|---|---|
| VS-A Funding/basis | Một spot/perp pair, explicit funding/ref prices, units/cost profile | Actual eligible funding, spot/debt account, daily/intraday consistency |
| VS-B Receipt/debt | Generic receipt ratio/reward/redemption, underlying hedge/FX, borrow | No duplicate yield/debt, pending claim/liquidity và hedge drift |
| VS-C Triangle | Three actual instruments cùng overlap, fees/lot and quote/trades/book đủ fidelity | Net output graph, dust/partial/failure recovery |
| VS-D Dated/options | Actual expiries/fixing/premium conventions và hedge market | Settlement/basis/hedge residual, PM profile qualified hoặc declared approximation |
| VS-E APF | Hai sealed research runs + optional execution export + capital/flow lineage | Same folder/frames results, contribution controls và stage/replay limits |

BTC/ETH/receipt symbols là data priorities, không code branches. Một synthetic renamed version của mỗi slice phải pass cùng economics. Chưa có raw data thì làm synthetic conformance; real-profile promotion giữ blocked, không fabricate historical quotes/rates.

## 35.6 Safe implementation workspace và repository rules

- Chỉ bắt đầu code trên approved base/branch/workspace do Bobby hoặc maintainer cấp. Trong lượt soạn này chỉ tạo Markdown và arithmetic evidence ở `/mnt/data`, không sửa repo.
- Inventory dirty tree trước thay đổi. Không tự `reset --hard`, `clean -fd`, stash/rebase hoặc delete user files; không force push, không merge vào main/dev trực tiếp.
- Source dependencies và installed native wheel phải pin; không patch `site-packages` hoặc import root mirror để chữa tạm.
- Market/alpha/evidence inputs read-only; output root riêng; no credentials trong artifacts. Private API không mặc định được dùng vì cùng server.
- Không gọi trade/borrow/stake/transfer/withdraw để kiểm data. Demo only khi owner đã cấp scope; live certification không phải yêu cầu tự phát sinh của guide này.
- Không sửa alpha khác, methodology Mode4/Mode5 hoặc approved scoring để làm fixtures pass. Nếu adapter phải sửa, lưu before/after, contract version và effect.
- Không commit raw multi-GB market data/venv/private traces; commit code/small synthetic fixtures/manifests theo repo rules, artifacts lớn ở immutable storage có quyền.
- Mọi cleanup Python duplicate/mirror phải có exact inventory, import/wheel tests và deprecation policy; giữ independent oracle.

## 35.7 Freeze/dependency invalidation

Changing any of the following invalidates affected evidence: product/payoff/fee/carry rules, event priority, numeric quantization, strategy adapter, initial state, data normalization, exposure/margin profile, return contract, allocator or APF plan. Impact graph xác định tests/results phải rerun; không mặc định rerun mọi market study, cũng không chỉ đổi hash rồi giữ old certificate.

Historical claim giữ nguyên version. Regression fix có thể thay PnL: viết semantic migration note, không force parity với bug. Khi mismatch nguyên nhân không rõ, status là open defect/inconclusive và không publish certified capability.

## 35.8 Release closure checklist

```text
[ ] Baseline/source/wheel/protocol đã pin và reproductions traceable.
[ ] Five issues có public-route disposition; #72 body title-only không bị mạo danh.
[ ] All required scope rows executable/certified, no silent deferrals.
[ ] Posting/state/numeric/scheduler contracts có independent fixtures.
[ ] Orders/parent/packages/liquidity/residuals reconcile.
[ ] Historical-profile/data gaps và modeling assumptions hiển thị.
[ ] APF folder/frames/notebook/service examples chạy bằng installed candidate.
[ ] WFO/Mode4/Mode5/sampler/trial evidence không methodology regressions.
[ ] Same-economics score/compact/audit và warm/reused/fresh parity.
[ ] Public E2E benchmark/resource budgets pass hoặc owner-approved exceptions.
[ ] Wheel/sdist/core-native matrix và actual import provenance đạt.
[ ] Documentation không quảng bá unimplemented/uncertified tuples.
[ ] All phase reports/review receipts/rollback artifacts đầy đủ.
[ ] V1.4 HDA/LEG/ATM/CAU/ECO/ACC applicable rows đã có evidence và public-route closure.
[ ] Five handoff manifests và three-axis certification resolve tới source/data/artifacts thật.
[ ] Public pilots, sparse horizon và supported resume giữ đúng opening/account/strategy state.
[ ] Publish/merge/activation có explicit authorization riêng.
```

Các dấu `[ ]` là checklist chưa thực hiện ở lượt này. Tài liệu dài và code examples không tự đóng checklist.

---

<a id="v13-provenance"></a>
<a id="chapter-36"></a>
# 36. Historical provenance V1.3 — giữ nguyên nguồn và kết quả trước revision V1.4

## 36.1 Revision manifest

Bản này cập nhật Markdown theo yêu cầu người dùng. Không có current QuantBT checkout/wheel được kiểm trong lượt này; không có portfolio hoặc market experiment mới. Những actual-source tasks được giao vào Q121-01 và các phase tiếp theo, không điền kết quả trước.

```json
{
  "schema": "quantbt.upgrade_plan_revision.v1_3",
  "target_package": "quantbt-engine 1.2.1",
  "document_revision": "GUIDE_V1_3",
  "prepared_on": "2026-11-04",
  "language": "vi",
  "source_document": "QUANTBT_V1_2_1_UPGRADE_RESEARCH_DRAFT_V1_2_CONTRACTS_ARCHIVES_EXECUTION_VI.md",
  "source_document_sha256": "f0c0ea3e4bf7f16112b641143347713718bb7a9510ac9a6de499016bd6bbbd0b",
  "historical_companion": "QUANTBT_HISTORICAL_DATA_REQUIREMENTS_ARB_EXECUTION_V1_VI.md",
  "historical_companion_sha256": "25dd71769e22a01894c1fe8144bf7b98356994929c06f5d46ed38a97dddf55fa",
  "issue_export_sha256": "f10e878c9db2a66bec945f66686fcaac920bb21a83e13c045fb5057686eccc3b",
  "snapshot_open_issues": [
    68,
    69,
    70,
    71,
    72
  ],
  "closed_regression_context": [
    30,
    41
  ],
  "alias": {
    "short": "APF",
    "full": "Alpha-Portfolio Fit",
    "is_composite_score": false
  },
  "phase_ids": [
    "Q121-01",
    "Q121-02",
    "Q121-03",
    "Q121-04",
    "Q121-05",
    "Q121-06",
    "Q121-07",
    "Q121-08",
    "Q121-09",
    "Q121-10",
    "Q121-11",
    "Q121-12",
    "Q121-13",
    "Q121-14",
    "Q121-15",
    "Q121-16"
  ],
  "phase_count": 16,
  "work_package_count": 96,
  "inherited_main_test_requirements": 142,
  "additional_test_requirements": 88,
  "total_main_test_requirements": 230,
  "new_arithmetic_fixtures_run": 30,
  "new_arithmetic_fixtures_passed": 30,
  "current_repo_head_pinned_in_this_revision": false,
  "actual_core_native_pair_verified_in_this_revision": false,
  "market_backtest_performed": false,
  "quantbt_engine_tests_performed": false,
  "repository_modified": false,
  "source_documents_overwritten": false,
  "historical_data_collected": false,
  "private_trading_api_called": false,
  "phase_execution_status": "ALL_PLANNED_NOT_EXECUTED",
  "release_scope_status": "CANDIDATE_MATRIX_TO_FREEZE_IN_Q121_01",
  "publish_authorization": "NOT_GRANTED_BY_THIS_DOCUMENT"
}
```

Không ghi self-hash vào chính file. Người nhận tính hash của artifact nhận được. V1.2 và companion V1 được giữ nguyên; các citations/hashes ở các historical sections mô tả inputs và lượt cũ. Source code, terms/API và tài liệu latest có thể thay đổi: trước implementation cần snapshot/pin versions theo candidate source.

## 36.2 Nguồn primary bổ sung và giới hạn sử dụng

Ngày đối chiếu: 04/11/2026. Những cấu trúc/phase/APF policies và công thức fixtures không ghi là venue rule là DESIGN_DECISION hoặc mathematical derivation của guide. Không tự thay source-derived requirements bằng assertions ngoài nguồn.

| Mã | Nguồn | Vai trò / giới hạn |
|---|---|---|
| V13-S01 | [CME — Money Calculations for Futures and Options](https://www.cmegroup.com/education/articles-and-reports/money-calculations-for-futures-and-options) | Daily cash settlement variation: motivation cho generic lifecycle capability; không copy CME schedule thành default mọi venue. |
| V13-S02 | [OKX — Borrowing and repaying in multi-currency and portfolio margin account modes](https://www.okx.com/en-us/help/borrowing-and-repaying-in-multi-currency-and-portfolio-margin-account-modes) | Borrow/interest-free/forced repayment distinction; current/jurisdiction applicability cần pin. |
| V13-S03 | [NautilusTrader — Backtest Execution Flow](https://nautilustrader.io/docs/latest/concepts/backtesting/execution-flow/) | Event/callback/settle ordering pattern; documentation không chứng nhận QuantBT parity. |
| V13-S04 | [PyO3 — Parallelism](https://github.com/PyO3/pyo3/blob/main/guide/src/parallelism.md) | GIL/worker deadlock và detach model; phải map đúng installed PyO3 version, không upgrade dependency ngầm. |
| V13-S05 | [NautilusTrader — Fill Prices and Matching](https://nautilustrader.io/docs/latest/concepts/backtesting/fill-prices-and-matching/) | Immutable replay data, local consumption và assumptions; không coi residual-fill defaults của họ là exact market truth. |
| V13-S06 | [Uniswap Developers — How Uniswap Works](https://developers.uniswap.org/docs/get-started/concepts/how-uniswap-works) | AMM pool/reserve/range khác CLOB; used to define future capability boundaries, không claim AMM code đã có. |
| V13-S07 | [Ethereum — Transactions](https://ethereum.org/developers/docs/transactions) | Submission/inclusion/finality là states khác nhau; no chain-client implementation trong lượt này. |
| V13-S08 | [scikit-learn — mutual_info_regression](https://scikit-learn.org/stable/modules/generated/sklearn.feature_selection.mutual_info_regression.html) | MI estimator/discrete-continuous caveats; signed portfolio impact là thiết kế riêng. |
| V13-S09 | [scikit-learn — LedoitWolf](https://scikit-learn.org/stable/modules/generated/sklearn.covariance.LedoitWolf.html) | Shrinkage estimator/conditioning; không guarantee allocation alpha. |
| V13-S10 | [GIPS Standards Handbook for Firms](https://www.gipsstandards.org/standards/gips-standards-for-firms/gips-standards-handbook-for-firms/) | TWR/flow-adjusted performance principles; không claim QuantBT/GIPS certification. |
| V13-S11 | [OKX — Portfolio margin Risk Unit Merge](https://www.okx.com/help/portfolio-margin-mode-cross-margin-trading-risk-unit-merge) | Risk-unit/borrowing distinction, reference for profile evidence; historical parameters chưa downloaded/certified. |

**Nguồn người dùng:** Draft V1.2, historical companion, issue export và proposal gốc được giữ lineage trong Chương1/23/25/28. Những corrections như stable identity, causal ordering hoặc principal không tạo PnL là design/contract clarifications; chưa phải findings của actual engine.

## 36.3 Ba mươi arithmetic fixtures mới đã chạy

Tôi đã chạy script dưới đây trong môi trường soạn tài liệu: **30/30 assertions pass**. Đây chỉ là kiểm tra số học độc lập và counterexamples, không import QuantBT, không dùng market data, không chứng nhận Rust/FFI/source implementation hoặc venue parity. Không cộng30 vào230 test requirements như đã chạy xong. Mười bốn arithmetic fixtures ở Chương28 là historical evidence của revision trước.

| Fixture | Điều đã tính | Kết quả |
|---|---|---|
| MATH13-01 | Borrow principal creates matching asset and liability. | `1000` |
| MATH13-02 | Accrued interest is a liability before payment. | `995` |
| MATH13-03 | Paying accrued interest does not expense it twice. | `995` |
| MATH13-04 | Repayment principal is not another expense. | `995` |
| MATH13-05 | Spot quote-currency fee. | `999` |
| MATH13-06 | Base fee reduces received inventory. | `999.8` |
| MATH13-07 | Third-currency fee valued exactly once. | `0.05` |
| MATH13-08 | Variation settlement moves value, not new profit. | `1010` |
| MATH13-09 | Post-settlement basis is110. | `1005` |
| MATH13-10 | Reward accrual and payment reconcile. | `1005` |
| MATH13-11 | Transfer counted once, including transit claim. | `[100, 100, 100]` |
| MATH13-12 | Haircut changes risk capacity, not assets. | `{"nav": 200, "collateral": [160.0, 120.0]}` |
| MATH13-13 | Rebase/share conversion equivalent under equal assumptions. | `[550, 550.0]` |
| MATH13-14 | Debt participates in economic exposure. | `0` |
| MATH13-15 | Inverse example paid in base, not quote linear difference. | `2.0` |
| MATH13-16 | Signed spread price change: no log-price or positive-price assumption. | `9` |
| MATH13-17 | Common lot lattice, not sequential rounding. | `0.3` |
| MATH13-18 | Three fair-rate conversions with output fee, ideal no rounding. | `997.002999` |
| MATH13-19 | Hedge target uses net actual received base where applicable. | `2.997` |
| MATH13-20 | Filled and still-committed working hedge both counted. | `1` |
| MATH13-21 | Fraction-of-remaining ladder differs original-quantity fractions. | `[0.4, 0.24, 0.36]` |
| MATH13-22 | Terminal partial order does not mean task completion. | `[0.3, 7]` |
| MATH13-23 | Per-fill minimum defeats unconditional split-fill invariance. | `[2, 4]` |
| MATH13-24 | Nominal APR and effective APY are distinct contracts. | `[25.0, 1.1]` |
| MATH13-25 | End-of-period external deposit does not create alpha return. | `0.0` |
| MATH13-26 | Logs aggregate in time, not capital allocation across sleeves. | `{"simple_portfolio": 0.0, "weighted_log": -0.14384103622589045}` |
| MATH13-27 | Reporting-numeraire conversion multiplicative for single-currency no-flow path. | `0.15500000000000025` |
| MATH13-28 | Fractional empirical tail mass: worst37.5% of four equal observations. | `7.0` |
| MATH13-29 | Physical call exercise, ideal no costs, preserves intrinsic value. | `1020` |
| MATH13-30 | Splitting one alpha allocation into aliases creates no economic diversification. | `0.016000000000000007` |

### Mã tái hiện độc lập

```python
"""Independent arithmetic illustrations, NOT QuantBT/integration/market tests."""
import math
import statistics
from fractions import Fraction
from decimal import Decimal


def verify():
    out=[]
    def check(key, condition, expected, observed, explanation):
        if not condition:
            raise AssertionError((key,expected,observed))
        out.append(dict(id=key,status='PASS_ARITHMETIC_ONLY',expected=expected,observed=observed,explanation=explanation))
    def eq(a,b):return math.isclose(a,b,rel_tol=1e-12,abs_tol=1e-12)
    # All examples use the particular unit/economic conventions stated in the guide.
    nav=1000+100-100
    check('MATH13-01',nav==1000,1000,nav,'Borrow principal creates matching asset and liability.')
    nav=1100-100-5
    check('MATH13-02',nav==995,995,nav,'Accrued interest is a liability before payment.')
    before=1100-100-5; after=1095-100
    check('MATH13-03',before==after,995,after,'Paying accrued interest does not expense it twice.')
    after=995 # repay principal100 out of assets1095 leaves995, principal0
    check('MATH13-04',1095-100==after,995,after,'Repayment principal is not another expense.')
    spot_nav=1000-2*100-1+2*100
    check('MATH13-05',spot_nav==999,999,spot_nav,'Spot quote-currency fee.')
    spot_basefee_nav=1000-200+(2-.002)*100
    check('MATH13-06',eq(spot_basefee_nav,999.8),999.8,spot_basefee_nav,'Base fee reduces received inventory.')
    fee_value=.01*5
    check('MATH13-07',eq(fee_value,.05),.05,fee_value,'Third-currency fee valued exactly once.')
    pre=1000+(110-100); settled_wallet=1010; post=settled_wallet+(110-110)
    check('MATH13-08',pre==post==1010,1010,post,'Variation settlement moves value, not new profit.')
    final=settled_wallet+(105-110)
    check('MATH13-09',final==1005,1005,final,'Post-settlement basis is110.')
    claim_before=1000+5; claim_paid=1005+0
    check('MATH13-10',claim_before==claim_paid,1005,claim_paid,'Reward accrual and payment reconcile.')
    states=[100,70+30,70+30]
    check('MATH13-11',all(v==100 for v in states),100,states,'Transfer counted once, including transit claim.')
    economic=100*2; col1=economic*.8;col2=economic*.6
    check('MATH13-12',economic==200 and col1==160 and col2==120,{'nav':200,'collateral':[160,120]}, {'nav':economic,'collateral':[col1,col2]},'Haircut changes risk capacity, not assets.')
    a=11*50;b=10*1.1*50
    check('MATH13-13',eq(a,b) and eq(a,550),550,[a,b],'Rebase/share conversion equivalent under equal assumptions.')
    delta=500-400-100
    check('MATH13-14',delta==0,0,delta,'Debt participates in economic exposure.')
    inverse=10*100*(1/100-1/125)
    check('MATH13-15',eq(inverse,2),2,inverse,'Inverse example paid in base, not quote linear difference.')
    signed_pnl=3*(1-(-2))
    check('MATH13-16',signed_pnl==9,9,signed_pnl,'Signed spread price change: no log-price or positive-price assumption.')
    # Decimal scales converted to exact integer grid at common denominator100.
    common=math.lcm(6,10)/100
    qty=math.floor(.5/common)*common
    check('MATH13-17',eq(qty,.3) and Fraction(str(qty))/Fraction('.06')==5,.3,qty,'Common lot lattice, not sequential rounding.')
    triangle=1000*(1-.001)**3
    check('MATH13-18',eq(triangle,997.002999),997.002999,triangle,'Three fair-rate conversions with output fee, ideal no rounding.')
    actual_net=3-.003
    check('MATH13-19',eq(actual_net,2.997),2.997,actual_net,'Hedge target uses net actual received base where applicable.')
    need=3-1-1
    check('MATH13-20',need==1,1,need,'Filled and still-committed working hedge both counted.')
    tp1=.4; tp2=(1-tp1)*.4; remaining=1-tp1-tp2
    check('MATH13-21',eq(tp2,.24) and eq(remaining,.36),[.4,.24,.36],[tp1,tp2,remaining],'Fraction-of-remaining ladder differs original-quantity fractions.')
    comp=3/10; unfilled=10-3
    check('MATH13-22',eq(comp,.3) and unfilled==7,[.3,7],[comp,unfilled],'Terminal partial order does not mean task completion.')
    single=max(2,100*.01); split=2*max(2,50*.01)
    check('MATH13-23',single==2 and split==4,[2,4],[single,split],'Per-fill minimum defeats unconditional split-fill invariance.')
    quarter_simple=1000*.1*.25; half_eff=(1.1)**.5-1
    check('MATH13-24',eq(quarter_simple,25) and eq((1+half_eff)**2,1.1),[25,1.1],[quarter_simple,(1+half_eff)**2],'Nominal APR and effective APY are distinct contracts.')
    twr=(160-60)/100-1
    check('MATH13-25',eq(twr,0),0,twr,'End-of-period external deposit does not create alpha return.')
    mix=.5*.5+.5*(-.5);bad=.5*math.log1p(.5)+.5*math.log1p(-.5)
    check('MATH13-26',mix==0 and bad<0,0,{'simple_portfolio':mix,'weighted_log':bad},'Logs aggregate in time, not capital allocation across sleeves.')
    r=.1; fx=.05; total=(1+r)*(1+fx)-1
    check('MATH13-27',eq(total,.155) and eq(math.log1p(total),math.log1p(r)+math.log1p(fx)),.155,total,'Reporting-numeraire conversion multiplicative for single-currency no-flow path.')
    es=(9+.5*3)/1.5
    check('MATH13-28',es==7,7,es,'Fractional empirical tail mass: worst37.5% of four equal observations.')
    before=1000+20;exercise=900+120
    check('MATH13-29',before==exercise==1020,1020,exercise,'Physical call exercise, ideal no costs, preserves intrinsic value.')
    p0=.4*.10+.6*(-.04); clone=.2*.10+.2*.10+.6*(-.04)
    check('MATH13-30',eq(p0,clone),p0,clone,'Splitting one alpha allocation into aliases creates no economic diversification.')
    return {'status':'ARITHMETIC_ONLY_NOT_QUANTBT_TESTS','count':len(out),'passed':len(out),'results':out}

if __name__=='__main__':
    import json
    print(json.dumps(verify(),ensure_ascii=False,indent=2,allow_nan=False))
```

Script chỉ in JSON vào stdout. Nó không đọc credentials, không chạy downloader, không import engine hoặc alpha. Expected results chỉ có hiệu lực theo assumptions/unit conventions trong fixtures.

## 36.4 Những kiểm tra artifact thực sự đã thực hiện

- Đọc/reuse source Markdown và giữ lại five-issue export, requirement catalogues và phần source limitations.
- Kiểm16 phase IDs,96 WP IDs, dependency DAG không cycle và references tới88 requirements mới.
- Kiểm JSON examples, code-fence structure, chapter/phase anchors và Python illustrative syntax.
- Đối chiếu original issue-export JSON và source/companion hashes để không làm mất hoặc sửa reported facts.
- Chạy30 arithmetic fixtures trên; chưa chạy230 core requirements hoặc40 historical requirements trong QuantBT.

## 36.5 Cách dùng bản bàn giao

Implementer bắt đầu ở [Q121-01](#q121-01), tạo SourceBindingMap và lock candidate scope; đọc [canonical economics](#v13-economics) trước code account/arb. APF owner dùng [Chương32](#v13-apf) và [Q121-13/14](#q121-13), không tự xây engine khác. Reviewer dùng [Chương34](#v13-tests) và [phase-report rules](#v13-governance) để kiểm claims và scope. Data agent tiếp tục companion riêng, nhận DataRequirementsDelta từ các phase khi cần thêm profiles/events.

**Kết luận:** kế hoạch này ưu tiên một engine đúng về nguồn vốn, nghĩa vụ, thực thi và measurement; giữ Rust-primary nhanh trên contracts thật; đồng thời làm APF thuận tiện cho notebook và portal. Không instrument-specific hardcoding, không financial loop thứ hai, không biến dữ liệu thiếu hoặc chưa kiểm thành zeros/PASS, không dùng profitability thay correctness. Các phases chỉ hoàn thành khi có evidence tương ứng, không theo số dòng code hoặc số tên feature.

---

<a id="v14-handoff"></a>
<a id="chapter-37"></a>
# 37. V1.4 — Khóa bàn giao, dữ liệu nghiệm thu nhỏ và phạm vi chứng minh

## 37.1 Quyết định được bổ sung theo yêu cầu người dùng

Revision V1.4 bổ sung hướng đã duyệt sau V1.3: mini acceptance packs, coverage matrix, real-strategy pilots, sparse long-horizon/checkpoint tests, compute budgets; đặc biệt siết **delta hedge, khớp từng chân, atomicity, no-leakage/causal execution và kết nối các endpoint/hệ sinh thái hiện có**. Giữ nguyên **16 phases Q121-01…16 và 96 work packages**. Không thêm phase17, không xây một financial engine riêng và không mở rộng release bắt buộc sang mọi venue/DEX.

Đây là specification/acceptance refinement dựa trên guide và thảo luận được duyệt, không phải kết luận vừa audit current source. Những công thức, fixture, error names và schemas mới bên dưới là **normative proposals phải map vào actual implementation**. Không suy từ issue report rằng lỗi vẫn còn ở HEAD; Q121-01 tiếp tục phải reproduce. Không refresh trạng thái GitHub hoặc venue rules trong lượt cập nhật này.

Thứ tự hiệu lực: yêu cầu người dùng mới → Chương37–44 ở đúng phạm vi bổ sung → các quyết định Chương29–36 không xung đột → nền Chương1–28. Source quotations, issue export và các kết quả arithmetic lịch sử giữ nguyên như evidence cũ. Không dùng precedence để bỏ một requirement đã đăng ký hoặc thay economics không có ADR.

**Ba nguyên tắc bàn giao:**

1. Thiếu nhiều năm L2 không chặn kiểm chứng ledger, carry, units, causal scheduler, hedge accounting hoặc APF APIs bằng inputs đủ hợp đồng.
2. Một observed-data capability không được promoted bằng synthetic-only evidence. Thiếu dữ liệu nào thì block đúng capability/profile đó; không tự hạ RELEASE_TARGET hoặc tự xóa tests.
3. “Delta-neutral”, “atomic”, “causal” và “native” là các claim có scope và bằng chứng, không labels tự chứng minh nhau.

## 37.2 Ba loại evidence được báo riêng cho từng capability

| Axis | Có thể chứng minh | Không được suy ra |
|---|---|---|
| `CONTRACT_CONFORMANCE` | Financial equations, order/state transitions, invariants và public-route behavior trên fixtures xác định | Fill probability/impact giống live ở mọi size/regime |
| `OBSERVED_DATA_INTEGRATION` | Parser, clocks, reconstruction và engine dùng đúng một market/economic slice có provenance | L2 cho exact hidden queue hoặc actual hypothetical fill |
| `EMPIRICAL_MODEL_CALIBRATION` | Sai số/uncertainty của queue, latency, completion, impact trong cohort/size/time đã kiểm | Historical venue-exact vô hạn, hoặc calibration tự thành out-of-sample proof |

Mỗi axis có status riêng `NOT_RUN / PASS_WITHIN_SCOPE / FAIL / BLOCKED_DATA / NOT_APPLICABLE`. `NOT_APPLICABLE` cần rationale theo capability; không được dùng để né mandatory evidence. Một contract model hợp lệ có thể được release ở scope declared-model mà chưa có venue-exact calibration, nếu đúng release matrix đã duyệt. Những tổ hợp đã cam kết observed/profile-specific phải đạt corresponding gates hoặc chờ owner quyết định scope.

Financial conformance không bắt strategy có profit. APF implementation không bắt candidate cải thiện portfolio. Model tạo nhiều partials hoặc PnL thấp hơn nhưng đúng actual constraints vẫn có thể là correctness improvement.

## 37.3 Acceptance packs: ít nhưng đánh đúng điểm

| Pack | Content tối thiểu | Phạm vi nghiệm thu | Owner/phase |
|---|---|---|---|
| `ADP-CORE` | Synthetic prices/FX, fills, fees, debt/claims, lifecycle/risk profiles; numerical expected trace | Algebra/postings/units/cashflow/no-free-profit | Core; 01–08 |
| `ADP-L2` | Initial snapshot + contiguous updates/trades + metadata/sequence/gap convention; orders/tasks có defined arrival | BBO, walk-book, shared consumption, partials, chase/iceberg integration | Data + core; 02/09/10 |
| `ADP-CARRY` | Spot/perp hoặc two perps, funding entitlement/settlement, borrow rate/capacity profile, opening positions | #68/#69, asynchronous cashflow, daily/intraday reporting equality | 05/12 |
| `ADP-RECEIPT` | Generic distribution/rebase/share contract, underlying hedge, debt, FX, lock/claim records | #71A, economic exposure, redemption/repayment | 05–07/11/12 |
| `ADP-NLEG` | Three/four currency instruments, simultaneous/as-of overlap, fees/lot/settlement availability | #70, actual net outputs, failures/dust/unwind | 08–12 |
| `ADP-DATED` | Actual hoặc synthetic expiry/fixing/settlement tapes; option premium/payoff conventions và hedge | Expiry residual, basis reset, options–perp economics | 06/07/12 |
| `ADP-APF` | Sealed return/equity/flow/capital artifacts; lineage/run IDs, optional execution records | Folder/frame parity, log/simple contracts, contribution/bridge limits | 13/14 |
| `ADP-SPARSE` | Nhiều ngày/tháng simulated time, sparse accrual/funding/expiry/rate changes, optional checkpoints | Accumulation/boundaries/reset/resume, không cần dense market archive | 03–07/12/15 |

BTC/ETH là ưu tiên observed pilot. Receipt pair như BETH–ETH chỉ được dùng nếu đúng issuer/venue/coverage; generic synthetic renamed fixture vẫn bắt buộc. Không thay receipt market bị thiếu bằng ETH bars rồi gọi observed receipt execution.

**Time budget gợi ý, không quality guarantee:** bắt đầu observed execution qualification bằng vài đoạn liên tục (chẳng hạn 3–5 đoạn × 15–60 phút) chọn theo coverage bình thường/biến động/thanh khoản mỏng. Mở rộng nếu thiếu hành vi cần kiểm; không cố chọn đoạn có lợi nhuận đẹp. Sparse carry/expiry fixtures có thể mô phỏng nhiều tháng với ít events. Không biến gợi ý số phút này thành minimum history để kết luận alpha edge hoặc calibrate mọi size.

## 37.4 Depth, cadence và coverage phải gắn sizing

BBO level-k cần ít nhất k **distinct eligible price levels** ở relevant side tại resolve time. Điều đó không bảo đảm đủ depth khớp requested size. Với quantity đã normalize cùng units, trong region giá hợp lệ:

\[
Q_{visible,eligible}=\sum_{l\in\mathcal L_{eligible}} q_l.
\]

Nếu requested size vượt quantity nhìn thấy trong truncated book, trạng thái là `INSUFFICIENT_DEPTH_EVIDENCE` hoặc một explicit conservative/model-based outcome. Không suy “ngoài level cuối không còn liquidity”, không fabricate infinite liquidity. Taker fill feasibility còn phụ thuộc price limits, account/risk admission, size/lot và liquidity eligibility. Passive fill cần queue/trade assumptions; nhiều levels không chứng minh priority.

Snapshot-only, incrementals và sampled aggregate depth là ba representation khác nhau. Manifest khóa units, update semantics, source sequence/reset, timestamp resolution, max-staleness, gap policy và cadence actual. Không forward-fill book qua mất sequence rồi chứng nhận observed matching. L2 stream chỉ có thể certify phần information thực sự có.

Observed public book không là actual execution oracle của lệnh giả định. Expected replay outputs đến từ matcher/queue/latency contract được khai báo. Actual fills từ venue chỉ dùng validation khi matching inputs/eligibility/counterfactual limits được xác định.

## 37.5 Opening state và chunk boundaries

Mỗi short slice phải có một trong các modes:

- `START_FLAT_BY_DESIGN`: contract thật bắt đầu flat, với warmup data chỉ được dùng để tính state đã available.
- `RESTORE_CERTIFIED_SNAPSHOT`: opening cash, inventory, basis, debt/accrual, claims, orders/queue, parent/package, risk reservations, strategy state, timers, data cursors và RNG được restore.
- `REPLAY_PREFIX`: replay prehistory trước scored interval để dựng actual state.

Không reset-flat khi strategy thực đang có campaign. Warmup không chấm performance nhưng không được leak future information hoặc tạo trading trước activation trái policy. Candidate-dependent indicator warmup giữ cùng scored interval hoặc báo comparability gap.

Không nối các L2 slices rời nhau khi còn live orders/queue state mà không có gap handling hợp lệ. Một gap làm mất possibility of fills phải block affected observed claim hoặc explicit degraded scenario. Funding/borrow obligations vẫn tồn tại; không xóa chúng vì market stream thiếu.

## 37.6 Năm manifest bắt buộc trước các phần implementation phụ thuộc

Q121-01 lập skeleton và source bindings; Q121-02 freeze fields và tối thiểu ADP-CORE/consumer bundle. Mỗi phase bổ sung actual receipts; không phải đợi tất cả advanced packs mới bắt đầu independent tasks.

| Deliverable | Nội dung bắt buộc |
|---|---|
| `acceptance_data_manifest.json` | Pack IDs, classification, streams/units/clocks, snapshots/hashes, opening state, scenarios, sizes, gaps, allowed claims |
| `acceptance_coverage_matrix.json` | Requirement → public route → contract tuple → fixture/oracle → expected/actual → phase → status/mutation |
| `real_strategy_pilot_registry.json` | Approved alpha/policy code/hash/params, family, public route, activation, data pack và behaviors phải xuất hiện |
| `test_execution_plan.json` | Suites, commands, CPU/RAM/time budgets, seeds, repetitions, timeouts, affected-tests routing và artifacts |
| `certification_scope_matrix.json` | Ba evidence axes theo từng capability/profile; không một PASS chung che gaps |

### Example schema — template, chưa là dữ liệu đã qualify

```json
{
  "schema": "quantbt.acceptance_data_manifest.v1_4",
  "status": "PLANNED",
  "pack_id": "ADP-L2_EXAMPLE",
  "classification": "OBSERVED_SAMPLE_PENDING_QUALIFICATION",
  "source_snapshot": null,
  "source_digest": null,
  "instrument_ids": [],
  "financial_profile_ids": [],
  "time_range": {"start": null, "end": null},
  "opening_state": {"mode": "REPLAY_PREFIX", "artifact": null},
  "book": {
    "representation": null,
    "sequence_contract": null,
    "depth_completeness": "NOT_QUALIFIED",
    "quantity_unit": null,
    "actual_cadence_report": null
  },
  "size_and_price_scope": [],
  "required_behaviors": ["partial_fill", "shared_consumption", "cancel_fill_race"],
  "coverage": {"observed_events": 0, "missing_intervals": []},
  "allowed_claims": [],
  "not_allowed_claims": ["exact_hidden_queue", "all_size_live_impact"],
  "source_inputs_read_only": true,
  "qualified_by": null
}
```

Manifest không chứa credentials, không hardcode server path; artifacts resolve từ allowed roots. Khi đổi sizes/price protection tới ngoài coverage phải requalify, không reuse certificate từ tiny-size.

---

<a id="v14-hedge"></a>
<a id="chapter-38"></a>
# 38. Delta hedge đúng economics: units, actual fills, liabilities và residual

## 38.1 Không gọi mọi hedge là delta-neutral

Mỗi hedge mandate khai báo axes: base quantity, quote notional, delta với factor cụ thể, beta, vega, currency liquidity hoặc package ratio. `hedge_ratio=1` không tự tương đương tất cả. Base asset và receipt có peg/basis risk; positions trên hai venues vẫn có margin riêng.

`HedgePolicySpec` đề xuất phải có factor/numeraire/conversion definitions, calculation snapshot, allowed inputs, target exposure, lot/capacity constraints, review/activation clocks, residual tolerance, pending-order treatment và emergency policy. Parameter estimation của hedge ratio vẫn thuộc strategy/research; engine không fit beta hay chọn ratio bằng toàn future history.

## 38.2 Delta là sensitivity của toàn economic value

Gọi `s_t` là actual financial state và `x_t` là vector factors được định nghĩa. Đối với reporting currency R:

\[
\Delta_{k,t}^{R}=\left.\frac{\partial V^R(s_t,x)}{\partial x_k}\right|_{x=x_t}.
\]

Giữ actual quantities, liabilities, known cashflows và option/pricing convention cố định khi tính local delta. Không chạy lại strategy/rehedge trong một derivative check rồi gọi kết quả đó là fixed-position delta. **Policy response sensitivity** là experiment khác.

Ví dụ simplified receipt + base inventory + base debt + linear perp, khi ratio `c` được giữ cố định cho spot-price shock và multiplier m là base/contract:

\[
\Delta_S=q_{rec}c+a_{base}+Rec_{base}-D_{base}-Pay_{base}+q_{perp}m.
\]

Chỉ dùng công thức này khi các terms đúng units và không double-count. Claim bị haircut/uncertain recovery có valuation model riêng; không mặc định face value. Sensitivity theo receipt ratio/basis, FX, volatility và liquidity vẫn là các trục khác. Haircut dùng cho risk capacity, không tự là delta coefficient.

**Tiny fixture:** `q_rec=10`, `c=1.02`, base reward đã thuộc tài sản `0.03`, base debt `8.05`, perp exposure `−2.15`: delta bằng `+0.03`. Nếu ratio tăng lên1.03 và không đổi positions, delta thành`+0.13`. Không cấp neutral certificate cho fixed-unit hedge đó. Interest làm base debt tăng thì cũng làm delta thay đổi, ngay cả khi receipt không rebase.

Reward credited và already-marked receivable không đồng thời được cộng. Một total-return adjusted price dùng trong analytics không được thêm reward cùng nguồn lần hai vào simulation.

## 38.3 Inverse contract: bao gồm FX của wallet và UPL

Với một hypothetical fixed quote-face-value inverse contract: signed face `N=q*c` (quote currency), entry/last-settlement basis `P0`, current price `S>0`, coin wallet B, không carry/fees:

\[
UPL_{base}=N\left(\frac1{P_0}-\frac1S\right),
\qquad
V^{quote}=S(B+UPL_{base})=SB+N\left(\frac S{P_0}-1\right).
\]

Do đó:

\[
\frac{\partial V^{quote}}{\partial S}=B+\frac N{P_0}.
\]

Không lấy riêng `∂UPL_base/∂S=N/S²` rồi gọi đó là whole-account quote delta. Product-specific convention phải map tại Q121-02/06; đây là contract example, không universal formula cho mọi inverse/quanto instrument.

**Golden:** `B=1 base`, `N=−100 quote`, `P0=100 quote/base` → economic value bằng100 ở `S=80,100,125`, delta0 trong ideal fixture. Settlement tại110 chuyển `−1/11 base` vào wallet và reset basis110; B mới=`10/11`, delta vẫn0. Mọi fees, funding, collateral restrictions và venue partitions cần thêm riêng; fixture không chứng minh margin-free hay real-world risk-free.

## 38.4 Finite-difference oracle và nonlinear hedge

Ở smooth point, so analytic/model delta với central finite difference của **cùng valuation function và frozen state**:

\[
\Delta^{FD}_k(h)=\frac{V^R(s,x+h e_k)-V^R(s,x-h e_k)}{2h}.
\]

Chạy ít nhất vài h hợp lệ theo scale; kiểm convergence và declared absolute/relative tolerance, không dùng một epsilon chung. Bump không được vi phạm positive-price domain, maturity hoặc volatility bounds. Ở strike kink/expiry, dùng one-sided derivatives hoặc explicit `NONDIFFERENTIABLE`; không ép một central value thành duy nhất “true delta”. Margin gradient có kinks/tiers và không phải price delta.

Local delta-neutral không có nghĩa finite shock PnL0:

\[
\Delta V\approx\Delta\,\Delta S+\tfrac12\Gamma(\Delta S)^2+Vega\,\Delta\sigma+Theta\,\Delta t+\text{cross terms}.
\]

Đây là risk decomposition, không cashflow postings. Options/perp tests phải có both instantaneous delta check và full-revaluation finite shock, actual hedge trades/costs, expiry residual. Không tự cộng gamma/theta attribution vào account PnL.

Với `V=qPX` (asset price P ở native quote, FX X sang reporting), `∂V/∂P=qX`, `∂V/∂X=qP`. Test FX factor riêng; đổi numeraire có thể thay exposure view, không giả mọi “USD-neutral” đều coin-neutral.

## 38.5 Realized risk khác projected hedge commitment

Giữ tối thiểu ba views:

```text
ACTUAL_FILLED_EXPOSURE: chỉ actual financial positions/debt/claims.
PROJECTED_IF_WORKING_FILLED: thêm eligible working/in-flight hedge commitments.
ADVERSE_COMPLETION_ENVELOPE: những tổ hợp hợp lệ của reject/partial/cancel/late fill.
```

Working hedge được dùng để chống gửi trùng, **không làm actual residual biến mất** và không nhận funding/PnL trước fill. Không nhân fill probability với pending order rồi gọi là đã hedge.

Với signed quantities trên cùng hedge instrument:

\[
q_{new}=q^*_{hedge}-q_{filled}-q_{working,eligible}.
\]

`eligible` là state-machine policy: pending cancel chưa effective còn commitment; rejected/expired terminal leaves không còn; partially filled được tách filled và leaves; superseded revisions không đếm hai lần. Exchange-truth và client-known views có clocks riêng (§40).

**Golden:** target `−3`, filled `−1`, live remaining `−1` → mới gửi `−1`. Nếu primary exposure+3 thì actual net exposure vẫn+2; sau assumption all-current-working-filled projected exposure là+1. Chỉ actual hedge fills tiếp theo mới giảm realized risk. Nếu cancel effective trước fill, release reservation rồi recompute; late fill reports phải reconcile actual exposure và decision knowledge, không rewrite lịch sử callback.

## 38.6 Hedge sizing trên lattice và risk bands

Đối với nhiều hedge instruments, dùng declared exposure Jacobian J và actual residual R. Một formulation minh họa cho policy sizing là:

\[
\min_{u\in\mathcal F_{lots,capacity}}\|W(R+Ju)\|^2+\lambda Cost(u),
\]

không bắt buộc xây solver mới; reuse planning/sizing hiện có nếu đạt contract. Strategy chọn mandate và weights W; engine validate units, lots, capacity, reservations và execution. Continuous solution không được gửi thẳng nếu quantity phải nằm trên discrete grid. Cost model phải cùng units với penalty scale.

Không phải lúc nào exact delta0 cũng feasible. Kết quả có residual tolerance đã freeze, infeasibility reason và overhedge/underhedge policy. Không tăng tolerance sau khi thấy test fail, không shrink target sau fill rồi báo original demand completed.

**Golden asymmetric fees:** primary buy2 BASE, fee0.002 BASE → actual owned1.998. Short2 linear base-equivalent tạo residual−0.002, không được báo0. Với lot0.01 và floor-to-not-oversell policy, short1.99 để lại+0.008; closest-lot policy có thể chọn2 nếu mandate cho phép overhedge. Hai policies phải có ID riêng.

## 38.7 Tolerance và diagnostics của hedge

Output mỗi valuation/decision boundary:

```text
factor_id + numeraire + units + valuation_timestamp
actual_delta / desired_delta / projected_delta
unhedged_amount + declared tolerance
exposure Jacobian/contract versions
actual positions, assets, debt and claims used
working/cancel-pending hedge commitments
reason: price / fill / reward / debt-interest / FX / ratio / policy / correction
peak residual, time-above-band, exposure-time integral
```

Với piecewise constant actual risk observation và valid interval, `∫|R(t)|dt` cộng theo true economic timestamps. Reporting client-known residual riêng nếu observation delayed. Stale/unpriceable interval không tự có risk0. Delta0 không xóa basis/vega/gamma/borrow/credit/collateral risk.

Finite-difference snapshots để certify Greeks có thể dùng synthetic tiny valuation points. Real pilot cần input/profile hợp lệ; không bắt tải full options chain để test basic linear debt-adjusted delta.

## 38.8 Hedge acceptance cases — HDA-01…16

| ID | Fixture và assertion | Main phases |
|---|---|---|
| HDA-01 | Spot/linear opposite equal exposures trên cùng price tape: price PnL0 trong ideal assumptions; fees/carry riêng vẫn hiện. | 04,06,11,12 |
| HDA-02 | Receipt units/ratio, base asset/reward, base principal+interest và linear hedge: dùng toàn economic exposure; golden0.03→0.13. | 05,06,11,12 |
| HDA-03 | Claim/reward đã accrued rồi payout: không tăng delta/yield hai lần; locked/spendable khác custody value. | 04,05,11 |
| HDA-04 | Quote-funded spot debt không bị trừ thành base debt; FX/base/quote factor mapping test độc lập. | 02,04,06 |
| HDA-05 | Inverse coin wallet + native UPL: analytic quote delta và full-revaluation FD reconcile trước/sau settlement. | 06,07,12 |
| HDA-06 | Central/one-sided FD tại smooth/kink points; h-sensitivity và finite domains được giữ; không rerun policy trong Greek oracle. | 06,07 |
| HDA-07 | Option delta-neutral tại một point nhưng nonzero finite-shock gamma/vega/basis result được giữ, không ép price PnL0. | 06,07,12 |
| HDA-08 | Partial primary và fee bằng acquired base: target hedge theo actual net inventory/exposure, không requested/gross. | 08,11,12 |
| HDA-09 | Filled/live/pending-cancel hedge: projected request suppression đúng nhưng actual hedge-complete không ghi trước fills. | 08,10,11 |
| HDA-10 | Late fill sau cancel request và duplicate cumulative report: không double hedge/fee, knowledge clocks không bị viết lại. | 03,08,11 |
| HDA-11 | Unequal multipliers, sign, lot grids, constraints: feasible hedge hoặc explicit residual/infeasible; không nới lots. | 02,11 |
| HDA-12 | Liquidity shortfall ở hedge: actual unhedged duration và emergency actions; no rollback primary execution. | 09,11,12 |
| HDA-13 | Funding/borrow/rebase events giữa hai fills làm exposure/carry đổi; clocks không chờ bar. | 05,11,12 |
| HDA-14 | Same global delta0 nhưng account B thiếu margin/currency: không net collateral xuyên venues; risk actions đúng partitions. | 07,11,12 |
| HDA-15 | Future prices/ratios hoặc future-fit beta không đổi earlier hedge decisions; current model hedge policy version frozen. | 03,11,15 |
| HDA-16 | Residual bands/exposure-time metrics và original/revised targets reconcile; stale risk không thành0; rename invariance. | 07,11,12,15 |

Các cases refine E121-15/27–30/39–44 và T52–56; không cộng chúng thành independent market evidence. Hedge fixtures phải có cả tốt/xấu/infeasible cases, không chỉ exact-offset success.

---

<a id="v14-legs-atomic"></a>
<a id="chapter-39"></a>
# 39. Khớp từng chân, completion và ba loại atomicity

## 39.1 Truth table: intention không phải execution

| Đại lượng | Authority | Không được suy từ |
|---|---|---|
| Requested target | Strategy/approved package plan | Current position hoặc intended full fill |
| Accepted order/revision | Venue/matcher admission event | Gateway request success |
| Actual cumulative filled | Canonical executions/corrections đã commit | Requested size, touched candle hoặc optimistic callback |
| Remaining working | Effective order revision trừ actual eligible fills, theo state machine | Last local command chưa ack |
| Net spendable received asset | Ledger + fee currency + settlement availability | Gross traded size |
| Package completion | Declared per-leg ratio/risk/lifecycle rules | Tất cả child orders terminal |
| Economic neutrality | Actual account exposure ở đúng factor/numeraire | Two orders sent hoặc projected full fill |

Strategy adapters không tạo financial fill để tự cập nhật cash/position rồi bắt engine khớp theo. Expected fills trên tiny fixtures là **oracle outputs**, không phải production financial loop thứ hai. RecordedFillReplay có thể nhận actual facts; đó là accounting validation, không matching validation.

## 39.2 Golden trace partial hedge và cancel race

Synthetic fixture, BASE/QUOTE, price100 không đổi, fees/carry0, một spot primary target10; actual primary chỉ fill3. Positive sign là long. Timestamps là seconds của fixture, không timing guarantee của venue:

| Economic ts | Event | Spot qty | Filled hedge qty | Actual base delta | Điều phải giữ |
|---:|---|---:|---:|---:|---|
| 10 | Primary fill3 | +3 | 0 | +3 | Chưa hedge; không dùng requested10 |
| 12 | Client nhận fill primary, gửi hedge−3 | +3 | 0 | +3 | Pending intent không giảm actual risk |
| 16 | Hedge fill−2 | +3 | −2 | +1 | Leaves1 và completed2 |
| 20 | Client gửi cancel leaves1 | +3 | −2 | +1 | Pending cancel chưa release commitment |
| 22 | Hedge fill thêm−0.5 trước cancel effective | +3 | −2.5 | +0.5 | Fill hợp lệ không bị xóa |
| 24 | Cancel effective leaves0.5 | +3 | −2.5 | +0.5 | Chỉ release phần còn lại |
| 28 | Replacement hedge−0.5 khớp theo declared policy | +3 | −3 | 0 | Flat delta không xóa spot/perp positions hoặc costs |

Actual residual-time integral từ10 đến28 bằng `3×6 + 1×6 + 0.5×6 = 27 BASE·second`. Receive timestamps của các fills/cancels cần được đăng ký riêng; decision getters không thấy exchange state trước feedback. Duplicate execution report không thêm quantity. Primary original target10 vẫn chỉ completed30%; “hedged phần đã fill” không biến original task thành filled100%.

Tạo negative variants: hedge reject, stale quote, risk cap, insufficient depth, delay kéo dài, terminal end trước28. Expected report phải giữ residual/open obligations chứ không auto-finalize.

## 39.3 Triangular và N-leg output-dependent sizing

Một ideal fair-rate fixture, no rounding: `A→B=2`, `B→C=3`, `C→A=1/6`. Khởi đầu100A:

- Không phí: quay lại100A.
- Fee1% bằng **currency nhận** trên mỗi leg: nhận198B, sau đó588.06C, cuối cùng97.0299A.
- Nếu leg3 chỉ consume300C: nhận49.5A, còn288.06C. Với reference FX C→A=1/6 để reporting, leftover value48.01A; total economic value97.51A. Đây **chưa là hoàn tất vòng A-only** và không phải executable cash49.5+48.01; C còn phải trade/settle nếu muốn spend A.

Số97.51 lớn hơn97.0299 trong partial variant vì phần C chưa chuyển chưa trả fee leg3, không phải partial fill tạo free profit. Unwind sau đó phát fills/costs thật. Nếu fee dùng input hoặc third asset, công thức và available balance khác; mỗi variant có fixture riêng.

N-leg graph phải xử lý sell-base và buy-base/quote-budget edges đúng orientation. Không lấy reciprocal của một bid/ask mà quên đổi side/spread. Lots/min-notional được validate trên actual edge output; dust giữ trong asset ledger. Package cần 3/4+leg tests, không dừng ở pair.

## 39.4 Native matched spread khác parent full completion

Hypothetical native spread có ratios `+2 A / −3 B`, parent target5 spread units. Match2 units tạo `+4 A / −6 B`; matched-leg ratios atomic nhưng parent còn3 units, completion40%.

Không tự fill các independent leg books để cấp native spread-book certificate. Spread price, net debit/credit limit, per-leg allocation và fee convention phải đi cùng product profile; signed spread price không được ép dương. Net package-price constraint khác sum các absolute leg prices. Parent FOK cần đủ toàn target theo native contract; normal limit partial không phải failure của matched-ratio atomicity.

## 39.5 Ba atomicities độc lập

| Atomicity | Scope | Điểm commit/finality | Không tự cấp |
|---|---|---|---|
| `SIM_ACCOUNT_TRANSACTION` | Một operation/declared batch trong simulator | Journal commit của proposed state | Venue all-or-none execution |
| `VENUE_MATCHED_PACKAGE` | Matched quantity theo spread/combo/RFQ contract | Atomic execution event cho matched portion | Full parent quantity hoặc cross-venue atomicity |
| `SETTLEMENT_FINALITY` | Delivery/cash/transfer obligation | Settled/available theo product/network profile | Quyền spend ngay lúc matching |

Từng leg FOK chỉ all-or-none cho leg đó. Batch API gửi hai/ba orders không thành package atomic. Một callback return thành công với một command bị business reject không làm mọi commands còn lại rollback, trừ khi caller đã yêu cầu một atomic contract được hỗ trợ.

## 39.6 Transaction journal và fault injection

Trước commit của **declared simulated atomic transaction**, stage các mutations liên quan: assets/debt/claims/basis, positions, fees, reservations, parent/task/child state, simulated liquidity consumption, generated child events và metric deltas. Mọi expected structural/risk failure trước commit phải restore logical economic state đúng snapshot; không tiêu ghost liquidity hoặc publish phantom fills.

Fault-injection points tối thiểu:

```text
validate → reserve → risk-preview → match-plan
→ account-postings → child/task-updates → precommit
→ commit → emit feedback → durable-output completion
```

Không rollback independent market events đã processed, không tua lại shared market history. Candidate-specific generated events/RNG allocations phải rollback hoặc được key deterministic đúng transaction contract để failed attempt không làm future random streams tùy scheduling.

**Sau committed fill:** failure ở logging/output không cho phép xóa financial fill hoặc reapply nó để thử lại. Preserve checkpoint/ledger watermark và return `AUDIT_INCOMPLETE`/typed error; reconciliation tiếp theo idempotent. Poisoned session không được silently reused. Recovery transactions sau one-leg fill tạo costs mới; không gọi đó là rollback atomic.

Test cố tình fail từng stage, không chỉ fail trước bước đầu. So state fingerprint gồm account, orders/tasks, reservations, liquidity, event queues/cursors và metrics theo equality contract; capacity/scratch addresses không phải financial equality.

## 39.7 Khớp chân acceptance — LEG-01…12

| ID | Fixture/assertion | Main phases |
|---|---|---|
| LEG-01 | Pair primary10 fill3, hedge theo3 actual; target/filled/leaves/settlement/currency states distinct. | 08,11,12 |
| LEG-02 | Partial hedge + cancel in flight + late fill trace §39.2; residual integral27 và completed primary30%. | 03,08,11 |
| LEG-03 | Primary fills nhiều chunks khi hedge working; no duplicate target/hedge reservations; late report idempotent. | 08,10,11 |
| LEG-04 | Triangle fair-rate/output-fee golden100→97.0299; actual currency budgets, no theoretical fill bypass. | 04,08,11,12 |
| LEG-05 | Triangle leg3 partial300C:49.5A+288.06C, explicit incomplete/unwind; không coi FX-valued leftover là spendableA. | 05,11,12 |
| LEG-06 | Fee input/output/third currency, quote-size buy, min-notional/lots và zero after rounding: actual next-leg funds đúng. | 02,04,08,11 |
| LEG-07 | Four-leg graph có transfer/claim dependency; next leg không consume chưa settled; target currency mismatch explicit. | 05,11,12 |
| LEG-08 | Two parents share same liquidity/cash; deterministic arbitration, no overspend; symbol rename không đổi intentional priority. | 03,04,09,11 |
| LEG-09 | Cross-venue concurrent execution có một leg reject/margin breach; không net cash hoặc rollback other venue fills. | 07,11,12 |
| LEG-10 | Deadline trước full hedge, dust và outstanding order/debt: terminal report censored/incomplete; no free close. | 10,11,12,15 |
| LEG-11 | Reversal/close/reopen hoặc ratio change khi partial: old children/protection reconciled; lots/cost basis correct. | 06,08,10,11 |
| LEG-12 | Same real alpha/policy qua public arb facade và supported generic lowering cho same intents/contracts; no synthetic NAV surrogate. | 12,15,16 |

## 39.8 Atomic acceptance — ATM-01…12

| ID | Fixture/assertion | Main phases |
|---|---|---|
| ATM-01 | Request explicit atomicity scope; unsupported cross-venue/native mapping fails trước run, no silent all-or-none assumption. | 02,11 |
| ATM-02 | Single FOK thiếu một lot trong fully qualified synthetic book: zero fills và không ghost reservation/depletion. | 08,09 |
| ATM-03 | Hai independent FOK: A fills, B fails; positions/costs A còn, recovery có actual orders. | 08,11,12 |
| ATM-04 | Native ratio+2/−3, match2/target5: legs+4/−6 atomic, parent40%, remaining3. | 11,12 |
| ATM-05 | Native parent FOK không đủ spread units/net limit: no leg commit; GTC trên same book có thể partial theo contract. | 08,09,11 |
| ATM-06 | Signed net-debit/credit package constraint, fee inclusion, FX và risk admission cùng snapshot; không dùng abs(spread). | 02,07,11 |
| ATM-07 | Failure injection từng precommit stage rollback đầy đủ relevant state; no phantom child events/fees/liquidity. | 03,04,08,11 |
| ATM-08 | Failure sau committed fill ở output/audit: preserve economic result/watermark, no financial rollback/reapply; explicit incomplete. | 03,04,11,16 |
| ATM-09 | Callback raises: discard staged unsubmitted commands; callback success với individual reject không biến thành atomic package. | 03,08,11 |
| ATM-10 | Parent cancellation/replacement race với atomic matched partials; accepted remaining target/resources không bị reuse hai lần. | 08,10,11 |
| ATM-11 | RFQ indicative/expired/revoked/wrong access/public print: reject observed-executable claim; actual accepted firm contract separate. | 11,12 |
| ATM-12 | Matching completed nhưng cash/asset settlement delayed; outside venue/currency không spend trước finality. | 05,06,11,12 |

RFQ/venue rows chỉ certify profile có fixtures/eligibility; native exchange details kế thừa versioned source requirements trong V1.3, không được khẳng định mới từ các hypothetical ratio fixtures này.

---

<a id="v14-causality"></a>
<a id="chapter-40"></a>
# 40. No leakage và causal execution: kiểm information frontier, không chỉ shift signals

## 40.1 Causal, không phải chỉ chronological timestamp

Thuật ngữ chuẩn là **causal**. Một dòng nằm trước dòng khác trong DataFrame không đủ chứng minh strategy được phép biết nó. Mỗi data/state update có economic/event time, availability/publication/receive time và source revision.

Tách actor views:

| Actor | State có thể dùng | Giới hạn |
|---|---|---|
| Exchange/matcher simulator | Market/order events đã đến causal execution frontier | Không sửa lịch sử bằng future fills hoặc future rules |
| Venue-native algo/risk | Venue-local state tại event phase được khai báo | Không giả cùng latency/view với client strategy |
| Client/Python strategy | Received observations/order/fill/account updates tới decision frontier | Không đọc ledger truth chưa nhận qua context getters |
| Research/optimizer | Allowed development/IS scope, matured labels theo mode | Không dùng OOS/holdout cho selection khi vẫn claim independent |
| Restated analytics | Corrected data vintage được định danh | Không overwrite as-observed decisions |

Actual fill hạch toán tại economic execution event, nhưng hedge command do client chỉ được sinh sau received fill/state theo simulated latency. Native exchange algo có thể phản ứng sớm hơn theo profile, không phải leakage nếu execution locus đã declared. Cần tests cả hai, không ép mọi algo cùng timing.

## 40.2 Prefix invariance theo thông tin available

Cho actor a tại cutoff T, information set `I_a(T)` và registered randomness đồng nhất. Hai datasets/scenarios chỉ khác những observations **chưa available và chưa có causal effect tới actor trước T** phải tạo cùng decision prefix:

\[
I_a^{(1)}(T)=I_a^{(2)}(T),\quad R^{(1)}_{\le T}=R^{(2)}_{\le T}
\ \Rightarrow\ 
Decisions_a^{(1)}[\le T]=Decisions_a^{(2)}[\le T].
\]

Nên mutate/append/truncate suffix theo availability, không chỉ event_time: một rate/announcement đã được công bố trước T có thể có effective date sau T và **được phép** ảnh hưởng quyết định trước T. Ngược lại, correction của observation cũ chỉ được công bố sau T không được ảnh hưởng prefix.

Không so final summary của truncated run có forced-close với full run rồi gọi prefix fail. Compare internal economic/decision journals tại same frontier, disable artificial terminal actions hoặc restore exactly same snapshot. Future events generated từ prior submissions chưa xảy ra vẫn nằm queue; không xóa queue chỉ vì đọc prefix.

Global seed không được derived từ full mutable future dataset hash rồi làm đổi past random sequence. Cache keys vẫn chứa full identity cần thiết, nhưng RNG streams dùng registered seed + semantic event/task IDs. Common seed không đủ nếu branch counts làm random draws lệch; tests phải kiểm actual stream key policy.

## 40.3 OHLCV/bar contracts và early fill feedback

Full-bar OHLCV không cho strategy đọc final high/low/volume lúc bar open. Mapping closed-HTF signal tới next eligible phase phải explicit; không đổi cột close thành open hoặc shift một array để lách execution contract.

Một synthetic intrabar path được fit để khớp complete candle có thể dùng dữ liệu ex-post trong **execution assumption**. Điều đó không tự làm nó một tick-causal world. Nếu intrabar fill feedback được dùng để ra quyết định tiếp trước khi bar đóng, cần:

- Có observed event stream/causal generator với inputs eligible tại từng step; **hoặc**
- Giới hạn callback ở declared completed-bar boundaries và gắn `BAR_CONDITIONAL_EXECUTION`, công bố assumptions; không claim observed intrabar causality.

Ngay cả bar-conditional route vẫn phải tôn trọng commands đã tồn tại trước phase, stop/TP ordering và no future fields trong callback. Không dùng “simulator biết future tape” để cấp strategy một fill context chứa future extrema. Latent scenarios khác nhau có thể cho fills khác; uncertainty đó phải được giữ thay vì chọn path lợi nhất sau khi xem kết quả.

## 40.4 Multi-source as-of và rule vintages

Join quotes/FX/marks/Greeks/rates/asset ratios theo `available_at <= decision_time`, có max-staleness, instrument identity và units. Không `nearest` tới record tương lai; không bfill missing borrow rate hoặc risk parameters.

Event scheduling và strategy-known profile tách biệt: market simulator có thể thực thi actual rule effective tại historical time, nhưng strategy không biết trước announcement nếu chưa available. Nếu chỉ có current rules, ghi counterfactual profile, không tạo historical-known claim. Expected funding vs final settlement funding là hai streams riêng.

Same-server files có thể được collector backfill/correct. Immutable snapshots và knowledge revisions phải có trong cache identity; đọc file mới nhất không được làm earlier decisions thay đổi mà vẫn dùng run_id cũ.

## 40.5 Mode 1/4/5, samplers và deployment carry

Không thay definitions đã duyệt. Cần bind actual mode contracts từ current source; generic requirements:

- Mode4 per-fold causal: fit/preprocess/search/score selection ở allowed IS/frontier; params có `selection_cutoff`, `fit_ready_at`, `activation_at`; OOS không lấn vào asks/tells/pruner hay selection trừ mode contract explicit khác.
- Mode5 diagnostics/full-development calibration giữ `full_sample_calibration` claim; không đổi thành OOS vì backend Rust hoặc vì profile được freeze.
- Mode1 giữ chính sách dùng IS/OOS-selection đã có; data-role labels phải phản ánh việc OOS được dùng, không sửa mode để trông causal hơn.
- Warm-start và candidate banks chỉ dùng decisions/evidence hợp lệ ở cutoff; full-set tuned presets retrospective không tự đi vào first historical fold.
- Label có horizon qua boundary phải matured trước fit, với purge/embargo theo actual information interval. Không coi một số embargo cố định là thuốc chữa mọi leakage.
- Candidate evaluations reset state theo train contract; carried deployment account không reset positions/orders/debt/claims chỉ vì fold đổi. Training state không được import làm live state khi không có migration contract.
- Parallel sampler recipe không được tự đổi thành sequential/parity hoặc ngược lại. Kết quả phải giữ registered ask/tell/prune sequence hoặc ghi schedule contract khác.

Post-selection detailed execution dùng để thay winner/policy là selection evidence; không giữ tên untouched holdout. Financial correctness và profitable outcome là hai gates khác nhau.

## 40.6 No-leakage acceptance — CAU-01…16

| ID | Mutation/fixture và expected | Main phases |
|---|---|---|
| CAU-01 | Append/scramble unseen suffix sau T: same actor-known inputs/RNG phải same decision prefix; không so forced terminal close. | 03,12,15 |
| CAU-02 | Bar open callback không đọc final H/L/C/V; closed-bar signal earliest eligible order phase đúng contract. | 03,08,15 |
| CAU-03 | HTF features và resampling: incomplete HTF candle không leak; đúng timezone, interval closure, warmup và stale flags. | 02,03,12 |
| CAU-04 | Exchange fill ts10, client receives ts12: callback/getters trước12 không biết fill; venue-native algo dùng local view explicit. | 03,08,10,11 |
| CAU-05 | Cross-leg quote join có near-future observation: backward availability join hoặc missing, không nearest future. | 02,09,11 |
| CAU-06 | Estimated funding trước settlement và final funding sau boundary: final rate không vào historical signal sớm. | 05,12,15 |
| CAU-07 | FX/Greeks/borrow/haircut/ratio revisions đổi known_at: use correct actor vintage, no bfill hoặc future eligibility. | 02,05,06,07 |
| CAU-08 | Scaler/feature thresholds/beta/vol surface/impact calibration fit cutoff: mutate later data không đổi earlier fitted artifact. | 06,09,12,15 |
| CAU-09 | Params selected/fit-ready sau account start: initial incumbent phải eligible; pending params không active at bar0. | 03,12,15 |
| CAU-10 | Overlapping future-target labels chưa mature: excluded/purged đúng interval; generic gap không che train/test leakage. | 15 |
| CAU-11 | Dynamic refit schedule không biết trước fold end; model namespace đổi không mặc định market-state event; trigger causal. | 03,15 |
| CAU-12 | Late correction/fee restatement: as-observed prefix unchanged, later state/revised report separated; original decision tape immutable. | 03,04,13,14 |
| CAU-13 | Cache contract thay fees/fills/profile/strategy state: invalidate đúng; không dùng tape được tạo bằng future/other-economics decisions. | 03,09,15 |
| CAU-14 | RNG seed/event keys independent unseen suffix/worker schedule; event-identities preserved trong paired scenarios và resume. | 03,09,15 |
| CAU-15 | APF covariance/weights/pool membership fit as-of; future best run/discovered alpha không thay past allocation hoặc selected registry. | 13,14 |
| CAU-16 | Bar-conditional synthetic execution không tự claim tick-causal; staged commands, actual-fill replay và policy replay được phân scope. | 08,09,11,14,16 |

Các tests này là metamorphic/oracle **requirements chưa chạy**. Future mutation phải được xây trên cùng relevant prefix; thay future dữ liệu có tác động vật lý trước T qua một assumption đang dùng cần phân loại model-information issue, không lờ đi khác biệt.

---

<a id="v14-integration"></a>
<a id="chapter-41"></a>
# 41. Nối hệ sinh thái QuantBT: một contract spine, nhiều endpoint và mức fidelity

## 41.1 Hệ sinh thái ở đây không có nghĩa gom mọi thứ vào một slow loop

Phạm vi bao gồm public endpoint families, strategy callbacks, compiled/vectorized paths, account/risk/lifecycle primitives, WFO/Mode1/4/5, samplers và diagnostics, Data Layer, APF archives, research/execution exports, reference validator và installed package. Không mang provider bridge, portal DB, collector hoặc live broker vào financial hot loop.

Giữ spine dùng chung:

```text
Typed request + data/profile manifests
→ preflight/capability resolution
→ prepared execution/account plan
→ phù hợp fast target / intrabar / reactive / package / recorded-fill route
→ same financial primitives và event identities
→ canonical result/evidence
→ metrics, WFO, APF, notebook/portal consumers
```

Re-use actual existing abstractions ở HEAD. Tên schemas trong guide là contracts phải bind, không yêu cầu tạo thêm class/crate trùng. Specialized storage vẫn hợp lệ; authority dùng chung nghĩa same economic law + evidence, không cùng memory layout cho mọi workload.

## 41.2 Public integration matrix phải có route và result thật

| Surface | Bài kiểm nối bắt buộc | Không được thay thế bằng |
|---|---|---|
| `pct_equity` / target / signal | Same exogenous positions/intents, timing, fees, carry, constraints; score/compact/audit reconciliation | Mock equity outside engine hoặc forced orderbook cho mọi bar |
| Portfolio/shared capital | Same target snapshot, admission/reservations, partial allocation, currency/margin | Cộng independent curves đã mỗi curve dùng toàn vốn |
| Event/intrabar/reactive | Actual feedback, observation clock, order revisions, bracket/campaign state | Pre-generated order tape khi decisions phụ thuộc fills/equity |
| Arbitrage/package | Facade lower vào same account/matcher/carry; family sample có residual/repayment | Class/spec exists hoặc external-NAV replay |
| Options | Premium/value/expiry/Greek conventions, same hedge account, settlement clocks | Separate options equity cộng vào perp equity |
| RecordedFillReplay | Facts preserved, actual units/fees/positions reconcile; risk discrepancies separate | Rerun matcher rồi xóa recorded facts để parity |
| WFO/evaluators | Prepared reuse, lifecycle events, full trial/prune lineage, original data roles | Novel sampler schedule/metrics thay đổi vì backend |
| Mode5 diagnostics | Existing diagnostics recipe nhận canonical metrics/statuses và new economics; cache invalidate đúng | Rewriting optimization methodology trong upgrade execution |
| APF | Same normalization/plan cho directory/in-memory và consumer wrappers; no score mutation | Analytics implementation thứ hai dành portal |
| Historical Data Layer | Single immutable consumer manifest và capability errors; no network trong run | Latest files/REST tự gọi giữa optimizer trials |
| Research–paper–sandbox–live evidence | Mapping alpha/params/capital/stages, watermarks, recorded vs policy replay | Paper+live concatenate hoặc auto deploy |
| Independent reference | Same declared contracts, units, timing, data/fidelity overlap | Universal parity with another engine có defaults khác |

`PublicRouteBinding` phải ghi request example, actual package symbols, resolved backend/control authority, contract/profile hashes, output artifacts và installed wheel receipt. Không đánh internal helper pass thành public route pass.

## 41.3 Ba loại parity không nhập làm một

**Financial parity:** cùng initial state + ordered actual fills/cashflows + valuation/rules → cùng economic results trong numerical contract.

**Execution parity:** cùng matching/latency/queue/timing assumptions và same available observations → so order/fill events, status, units và first divergence. Chỉ đòi same fills khi assumptions thật sự equivalent.

**Policy parity:** cùng actor-known feedback/inputs, code/params/initial state/RNG → cùng decisions theo policy contract. Khi execution fidelity/capital khác làm feedback khác, decisions khác có thể là behavior đúng.

Không ép NAV match giữa simple bar fill và modeled queue bằng cách thêm adjustment cashflow. Phải giải thích layer nào khác, preserved economic identities nào vẫn đúng và fidelity bridge limitations.

## 41.4 Cross-endpoint conformance packet

Một canonical packet nhỏ giữ:

```text
instrument/profile/data manifests
initial physical account + optional attribution books
strategy/config hoặc immutable exogenous intent plan
ordered lifecycle events và actor availability
sizing/execution/fee/risk conventions
expected events/postings/account snapshots
metric/retention contracts
```

Packet chạy qua từng supported endpoint bằng adapter thuần chuyển representation. Adapter không bổ sung fills, funding hoặc manual PnL. Route không express được packet phải report unsupported, không simplify packet rồi gọi parity. A same-contract target/event comparison có thể dùng deterministic exogenous target fixture; không suy nó chứng minh all reactive strategies equivalent.

World-model uncertainty không bị xóa bởi backend parity. Nếu queue model sai assumptions, Python/Rust cùng cho cùng kết quả vẫn chỉ chứng minh implementation parity của model đó.

## 41.5 APF và bridge vẫn chỉ read-only

APF nhận net MTM/simple/log series, flows/capital, factor/exposure và optional executions. Dependence không tự đòi L2. Khi chỉ có equity và unknown external flows, result không tự phát exact TWR hoặc allocation certification. Same run_id khác namespaces/revisions phải resolve hoặc conflict.

Khi một actual execution portfolio làm baseline và candidate là backtest, report `RETROSPECTIVE_OVERLAY` hoặc role phù hợp. No overlap → không tính paired correlation bằng row number. Shared account không có attribution → account-level result với residual, không fabricate alpha sleeve NAV. MPT/allocator output là plan, không mutation vào portfolio/live account.

API standard nên cung cấp capability preflight, normalized panels, structured limitations, replay request và consistent report exports. Notebook và portal worker cùng numerical service; không hardcode volumes, account IDs, exchange credentials hoặc user roles trong QuantBT core.

## 41.6 Hệ sinh thái integration acceptance — ECO-01…12

| ID | Fixture/assertion | Main phases |
|---|---|---|
| ECO-01 | Same packet qua supported public facades và actual native lowering: source mapping/financial ownership rõ; không helper-only certificate. | 01,12,15,16 |
| ECO-02 | Exogenous target/vectorized versus event cùng timing/fees/carry/constraints: financial parity; unsupported detailed orders không bị silently simplified. | 04,08,15 |
| ECO-03 | Python reactive callback receives actual eligible feedback; native parent algorithms giữ decision/wake semantics và FFI view safety. | 03,08,10,15 |
| ECO-04 | Mixed spot/debt/receipt/perp/option account qua package facade: single ledger, no duplicated capital/NAV và no fake sweep-to-funding. | 04–07,11,12 |
| ECO-05 | Core/native/request/result/schema versions mismatch: typed fail-fast; installed wheel ngoài checkout dùng canonical imports. | 02,15,16 |
| ECO-06 | WFO Mode1/4/5 với fixed candidates: original data roles, pruning/cutoffs, selected-audit metrics và full trial lineage preserved. | 05,15 |
| ECO-07 | Diagnostics/sampler mới đang có ở source được reuse; changed economics invalidates relevant caches, không đổi search recipe để pass benchmark. | 01,15 |
| ECO-08 | Data Layer manifest/UTC units/profile availability chạy same input across loader adapters; no live network calls trong engine/evaluator. | 02,09,15 |
| ECO-09 | APF folder/frame/CLI/notebook-service same normalized plan: numeric result parity, JSON finite/null statuses và readonly sources. | 13,14,16 |
| ECO-10 | Research/execution exports pin code/params/capital/observed-vintage; observed-fill vs observed-intent vs policy replay claims tách, no auto order/capital writes. | 13,14,16 |
| ECO-11 | Independent reference/Nautilus common-contract fixture: first-divergence report; mismatch not fixed by bigger epsilon/fee override. | 12,16 |
| ECO-12 | Capability guards cho absent venue/product/AMM/quanto/rule inputs và data quality: actionable preflight; rename entities giữ economics. | 02,11,12,16 |

Danh sách này bổ sung integration checks, không phát hành một plugin/HTTP server/Data Layer mới. External venue/framework profile phải được pin ở phase thực hiện; bản revision này không chứng nhận trạng thái hiện tại của hệ thống bên ngoài.

---

<a id="v14-testplan"></a>
<a id="chapter-42"></a>
# 42. Kiểm thử nhanh nhưng đủ chiều: sparse horizon, coverage và compute budgets

## 42.1 Một suite không cần dense observations cho mọi simulated second

Các fixtures arithmetic/state-machine đặt scheduled events tại đúng future timestamps rồi tiến clock, không sleep theo wall time. Có thể mô phỏng120 ngày interest, một expiry hoặc redemption nhiều kỳ trong ít events. Đây là cách kiểm long-horizon economics, **không phải downsample bỏ market/risk events cần thiết**.

Bốn classes nên đăng ký:

| Class | Input và mục tiêu | Không dùng để claim |
|---|---|---|
| `TINY_DOMAIN` | Hand-computable algebra/events, failure paths, invariants | Venue matching realism |
| `SPARSE_LONG_HORIZON` | Long simulated time, rates/schedules/settlement/corrections, defined marks | Fast-forward mọi arbitrary strategy khi có path dependence |
| `SHORT_OBSERVED_PILOT` | Contiguous real sample, pinned alpha/profile và warmup | Alpha profitable dài hạn hoặc complete market calibration |
| `BOUNDED_RESOURCE_SOAK` | High churn/legs/orders/reuse/cancel, controlled scale | Economics đúng chỉ vì không crash |

Early PR suite không network, không tải lại archives. Slow suite chạy theo affected dependencies, nhưng không bỏ cross-domain regressions mà thay đổi thực sự chạm tới. Nếu all real pilots thiếu input, vẫn làm synthetic/compile/source work và ghi block đúng lane; không fake observations.

## 42.2 Long-horizon fixtures phải bắt tích lũy và boundary errors

Tối thiểu:

1. Principal100, simple periodic rate0.001/day trong120 daily events → accrued12, không compound khi chưa có policy.
2. Cùng rate, daily capitalization → debt`100×(1.001)^120`, khác simple model; từng posting/rule được giữ.
3. Rate đổi giữa thời gian, grace/quota thay đổi, repayment partial rồi maturity/recall; không tính theo future average rate.
4. Carry khi no candles; rate update không payment; nhiều instruments cùng timestamp dedupe theo đúng identity.
5. Round mỗi event theo currency quantum versus accumulate-then-round: chỉ gộp khi chứng minh equivalent. Ví dụ10 amounts0.004 với per-event rounding to0.01 có thể khác round tổng0.04; không “tối ưu” làm đổi postings.
6. Mark/FX đổi dù quantity không đổi phải invalidate NAV/risk; terminal còn claim/debt vẫn là pending.
7. Reused worker sau liquidation/exception/high-churn phải cùng fresh-session result trên fixture tiếp theo.

Một sparse fixture có zero market moves để tính tay không chứng minh liquidation không xảy ra trên market path thật. Test thêm controlled price/FX/basis shocks độc lập với funding/accrual events.

## 42.3 Segmentation/checkpoint equivalence có điều kiện

Với certified serializable strategy/session, cùng ordered inputs, clocks, random streams, initial state và contract:

\[
Run[0,T]\equiv Resume(Checkpoint(Run[0,t]),(t,T]).
\]

So economic/decision journals và final state; reporting chunks có thể khác physical byte layout nhưng normalized records/hashes phải đúng equality contract. Không bắt raw serialization byte-identical giữa formats khác.

Checkpoint gồm ledger, positions/basis/debt/claims, working and cancel-pending orders, reservations, parent/package tasks, liquidity consumption/queue assumptions, timers, entitlement/rate cursors, RNG, metrics, data frontiers, feedback queues và **Python strategy state nếu future decisions cần**. Snapshot/restore không supported cho strategy thì fail explicit; không advertise resume bằng cách chỉ lưu equity.

Cut ở các points khó: trước funding, sau primary fill trước hedge feedback, trong pending cancel, sau accrued interest trước payment, sau option expiry trước settlement, trước report flush. Không auto-close hoặc settle cuối mỗi chunk. Reusing prefix/account caches trong WFO phải phân biệt reset-train scope với carried-deployment scope.

## 42.4 Test-execution budgets phải freeze trước tối ưu

Q121-01 đăng ký command/host/workload/retention và thresholds; Q121-02 gắn datasets. Giữ defaults/no-regression policy §31.7 hoặc ADR thay đổi trước patch. Không thêm arbitrary absolute timing promise cho machine chưa benchmark.

```json
{
  "schema": "quantbt.test_execution_plan.v1_4",
  "status": "PLANNED_NOT_EXECUTED",
  "approved_host_profile": null,
  "source_baseline": null,
  "suite_classes": [
    "TINY_DOMAIN",
    "SPARSE_LONG_HORIZON",
    "SHORT_OBSERVED_PILOT",
    "BOUNDED_RESOURCE_SOAK"
  ],
  "limits": {
    "cpu_threads": null,
    "working_rss_bytes": null,
    "per_case_timeout_seconds": null,
    "suite_timeout_seconds": null,
    "audit_output_bytes": null
  },
  "limits_required_before_execution": true,
  "network_in_test_run": false,
  "download_before_test_only": true,
  "affected_dependency_policy": "EXPLICIT_WITH_CROSS_DOMAIN_REGRESSIONS",
  "timeout_is_pass": false,
  "skip_counts_as_pass": false,
  "benchmark_plan_ref": null
}
```

Timeout/OOM không phải justification xóa asserts, fee/risk checks hoặc required evidence. Test process không import unknown user scripts khi discovery; chỉ chạy approved alpha fixtures trong allowed workspace. Artifact commit cần complete required records hoặc truthful partial status, không truncation ngầm.

## 42.5 Real-strategy pilot registry

Mỗi RELEASE_TARGET family ít nhất một golden trace và một applicable public-route pilot như Q121-12 đã yêu cầu. Pilot registry nêu:

```text
family + alpha/policy ID + approved code/params hash
input/data/profile/economic contracts
initial state / warmup / activation
expected behavioral coverage (không expected profitability)
actual requested/resolved endpoint/backend
score vs audit request(s)
required quantities/postings/cashflow/residual outputs
public-path evidence and uncovered branches
```

Alpha thực không được sửa thesis để dễ pass; chỉ adapter fixes đã được phép, lưu before/after effect. Nếu chưa có real strategy cho family, implement minimal generic policy để certify primitives nhưng ghi `GENERIC_POLICY_PILOT`, không giả là user-alpha validation. Scope/release decision cần owner khi mandatory real-use coverage chưa đạt.

Targeted cases không cần exhaustive Cartesian product toàn domains. Core fixtures cover exact interactions đã đăng ký; critical pairs như fee-currency×triangle, funding-boundary×partial, receipt/debt×margin, cancel×hedge×late-report phải có explicit tests ngoài pairwise statistical coverage.

## 42.6 Coverage matrix và evidence scope

Mỗi row nối requirement, assumptions, test commands, oracle type, public route, source/data/native hashes, expected/actual, measured first divergence, statuses, resource use, reviewer và mutation. Một fixture chứng minh nhiều rows được cross-reference, không nhân artificial count independent experiments.

```json
{
  "schema": "quantbt.acceptance_coverage_row.v1_4",
  "requirement_id": "HDA-09",
  "parent_requirements": ["E121-30", "T53"],
  "phase_ids": ["Q121-08", "Q121-11"],
  "contract_tuple": null,
  "actual_public_route": null,
  "fixture_id": null,
  "oracle_type": "HAND_COMPUTABLE_STATE_TRACE",
  "expected_artifact": null,
  "actual_artifact": null,
  "mutation_ids": [],
  "status": "NOT_RUN",
  "evidence_axes": {
    "contract_conformance": "NOT_RUN",
    "observed_data_integration": "NOT_RUN",
    "empirical_model_calibration": "NOT_RUN"
  },
  "first_divergence": null,
  "claims_allowed": [],
  "scope_limitations": [],
  "source_and_artifact_hashes": {},
  "review_receipt": null
}
```

Không có contradiction kiểu `phase_pass=true` nhưng mandatory rows còn FAIL/NOT_RUN. Một blocked profile không tự làm unrelated synthetic tests fail; tiến độ phải tách theo row, nhưng aggregate completion không được giấu blocker.

## 42.7 Acceptance/handoff cases — ACC-01…12

| ID | Fixture/assertion | Main phases |
|---|---|---|
| ACC-01 | Five handoff manifests pin IDs, scopes, hashes và statuses; template counts0 không thành evidence. | 01,02,16 |
| ACC-02 | Mini L2 đủ levels nhưng thiếu size/depth hoặc sequence: insufficient evidence đúng; không infinite fill/no-liquidity certainty. | 02,09 |
| ACC-03 | Short slice có opening orders/debt/campaign: snapshot/prehistory hoặc block, không reset-flat mặc định. | 02,03,12 |
| ACC-04 | Sparse120-day simple vs capitalization/rate-change accrual, rounding and no-bar events: exact expected postings. | 03,05,06 |
| ACC-05 | One-shot vs checkpoint at difficult boundaries: same full financial/decision state trên supported snapshot contract. | 03,05,08,11,15 |
| ACC-06 | Truncated prefix reporting không tự force close; suffix append no duplicated opening cash/funding/interest. | 03,05,15 |
| ACC-07 | Same short pilot score/compact/audit: same finances and decisions, required counters/status retained. | 12,15 |
| ACC-08 | Deadline/OOM/slow audit/cancellation: partial receipts, bounded memory, no success before required commit. | 03,15,16 |
| ACC-09 | Every mandatory row actual public route và independent oracle; helper-only/mutation not caught blocks its closure. | 01,12,16 |
| ACC-10 | Real-strategy registry behaviors measured, zero events không là branch pass; generic example không gắn user-alpha certificate. | 12,14,16 |
| ACC-11 | Economic/data/profile/adapter change invalidates affected evidence graph, rerun relevant suites và final installed artifacts. | 02,15,16 |
| ACC-12 | Capability report tách conformance/observed integration/calibration; no count inflation, preserved failures, owner scope review. | 01,16 |

---

<a id="v14-phase-binding"></a>
<a id="chapter-43"></a>
# 43. Gắn vào 16 phase, phase-report amendments và điều kiện bắt đầu

## 43.1 Không đổi phase IDs hoặc tạo backlog thứ hai

V1.4 có **80 supplemental acceptance cases**: HDA16 + LEG12 + ATM12 + CAU16 + ECO12 + ACC12. Chúng refine những requirements đã có; total register có310 records (230 kế thừa +80 bổ sung), **không phải310 independent tests hoặc tests đã chạy**. 96 WPs vẫn giữ; agent cập nhật existing tracker với child acceptance mappings, không tạo 80 feature projects.

| Phase | Bổ sung bắt buộc trong các WPs hiện có | Evidence chính |
|---|---|---|
| 01 | Freeze evidence axes, five manifests skeleton, scope/coverage và pilot shortlist; map actual source | Acceptance plan + no fictional route bindings |
| 02 | Freeze data/initial-state schemas, delta units, pack qualification và clock/identity fields | Mini bundle + preflight/insufficient evidence cases |
| 03 | Actor views, prefix invariance, causal microsteps, checkpoint and sparse runtime | CAU/R121 traces + callback information audit |
| 04 | Full-value valuation, actual-vs-projected states, atomic journal financial ownership | Independent postings/exposure oracles |
| 05 | Actual funding/borrow/reward entitlement, delayed availability, sparse multi-cycle tests | Cashflow/claim/debt ledgers + expected amounts |
| 06 | Inverse numeraire delta, options finite differences, settlement continuity | Product-specific Greek/value/lifecycle fixtures |
| 07 | Residual risk bands, account-partition funding, actual vs projected hedge risk | Full-recompute risk comparison + tolerance/shortfall |
| 08 | Partial/late fills, cumulative reports, FOK/post-only, protection and callback publication | Order-state trace; strategy không invent fills |
| 09 | Mini observed book, truncated depth, shared budgets/replenishment, actor-causal fidelity | Conformance + observed integration separated |
| 10 | Task budget/contingency/reprice feedback races, native-vs-client execution locus | Parent children/completion/remaining traces |
| 11 | Signed hedge commitments, triangle net outputs, atomic boundaries/fault injection | HDA/LEG/ATM end-to-end packet |
| 12 | Every required family golden + applicable short pilot qua public endpoint | Real strategy registry + economic family results |
| 13 | Canonical artifact/knowledge revisions, APF readonly sources, data-role identity | Directory/frame qualification parity |
| 14 | APF as-of selection and execution bridge evidence; no return mixture as execution truth | Counterfactual controls + replay qualification |
| 15 | Route/WFO/sampler invariants, continuation/retention parity, no cached-only speed claims | Same-contract performance + untouched trial lineage |
| 16 | Installed artifact run toàn applicable rows, independent review, three-axis certificate | Coverage closure + accurate claims/limitations |

Dependency graph V1.3 giữ nguyên. Một cross-phase test có thể được định nghĩa/unit-tested sớm và integration-closed muộn; phải report hai mức, không cấp early full-chain PASS. Không bắt APF descriptive endpoint chờ observed L2; authoritative shared-account replay cần đúng dependencies của nó.

## 43.2 Phase reports bổ sung những fields nào?

Giữ mẫu Chương35; thêm:

```text
acceptance_data_pack_ids + opening_state modes
acceptance_coverage_matrix_ref
actual public_routes exercised
contract/observed/calibration evidence-axis statuses
hedge axes/numeraire, actual vs projected residuals
atomicity scope và commit/finality boundary
causal actor views + prefix tests + exact limitations
real_strategy_pilot_registry_ref + actual behavior coverage
sparse_horizon/resume evidence khi applicable
test_execution_plan_ref + observed resources/timeouts
unresolved mandatory requirements + affected downstream claims
```

Ví dụ phase-report extension:

```json
{
  "schema": "quantbt.phase_acceptance_extension.v1_4",
  "phase_id": "Q121-11",
  "status": "PLANNED",
  "data_packs": [],
  "coverage_matrix": null,
  "public_routes_exercised": [],
  "hedge_evidence": {
    "factor_units_locked": false,
    "actual_and_projected_separated": false,
    "residual_trace": null
  },
  "atomicity_evidence": {
    "scope": null,
    "commit_boundary": null,
    "precommit_faults_tested": 0,
    "postcommit_recovery_tested": false
  },
  "causality_evidence": {
    "actor_view_spec": null,
    "prefix_mutation_results": null
  },
  "ecosystem_bindings": [],
  "pilot_registry": null,
  "execution_budget_receipt": null,
  "conformance_status": "NOT_RUN",
  "observed_integration_status": "NOT_RUN",
  "empirical_calibration_status": "NOT_RUN",
  "unresolved_requirements": [],
  "review_receipt": null
}
```

Không tự điền false thành true khi chỉ có specification. Field `unresolved_requirements=[]` ở template không chứng minh zero debt; implementation phải populate từ full coverage matrix.

## 43.3 Handoff instruction dùng ngay

> Bắt đầu Q121-01/Q121-02 trên approved baseline/workspace. Đọc Chương37–43 và bind actual source trước patch. Giữ16 phases, reuse QuantBT và current Mode4/Mode5/samplers. Tạo acceptance manifests và small data packs; không đòi nhiều tháng/năm orderbook để làm economic conformance. Bổ sung HDA/LEG/ATM/CAU/ECO/ACC vào tracker/tests theo phase map. Mỗi financial mutation đi qua account authority; strategy không tạo fills/PnL giả. Actual hedge/partial package và pending commitments tách biệt; native atomicity chỉ khi profile hỗ trợ. Prefix causality, synthetic/observed distinctions và same-economics performance là mandatory. Không sửa alpha thesis, score formulas, production settings hoặc publish/close issues nếu chưa có quyền riêng.

## 43.4 Điều kiện nghiệm thu cuối được thêm vào §35.8

```text
[ ] Five handoff manifests resolve tới immutable inputs, actual routes và executable commands.
[ ] Hedge delta tests có liabilities/FX/inverse/options/local-vs-finite-shock semantics đúng.
[ ] Actual filled exposure không bị làm nhỏ bằng pending orders trong risk reports.
[ ] Leg fills/fees/remaining/net-output/claims reconcile trên pair và3+leg cases.
[ ] Matching, transaction commit và settlement/finality không bị nhập chung.
[ ] Fault injection trước commit và failure sau commit có outcomes khác đúng.
[ ] Actor-known causality, suffix mutations, HTF/funding/profile/parameter frontiers được kiểm.
[ ] Same QuantBT ecosystem contract hoạt động qua public façade và installed wheel.
[ ] Sparse long-horizon và supported checkpoint/resume không mất nghĩa vụ/state.
[ ] Synthetic, observed integration và calibration evidence có claims riêng.
[ ] Mandatory family/public pilot coverage có receipts; unavailable không thành PASS.
[ ] Tests/benchmarks bounded, không giảm economics/audit để đạt tốc độ.
```

Đóng các mục này không là authorization chạy mainnet, đổi allocation hoặc publish. Không có tiêu chí “arb phải lời” hoặc “APF phải approve candidate” để đạt implementation gate.


---

<a id="v14-provenance"></a>
<a id="chapter-44"></a>
# 44. Provenance V1.4, arithmetic reference và trạng thái bàn giao

## 44.1 Nguồn và mức evidence

- **[V14-D01]** File V1.3 đã được mount và kiểm SHA ở manifest dưới; giữ toàn bộ source/issue export và các historical references. Các đọc có mục tiêu tập trung §30.5–30.9, §31.3–31.8, phase contracts và §34–36.
- **[V14-D02]** Thảo luận đã duyệt ngay trước revision: acceptance-data manifest, coverage matrix, sparse long-horizon/resume, real-strategy pilot registry, budgets và phân biệt conformance/integration/calibration.
- **[V14-U01]** Yêu cầu mới: bổ sung ngay tests hedge delta, khớp chân, atomic, no-leakage/causal và kết nối các hệ sinh thái trong QuantBT.
- **[V14-ISS]** Issue export #68–#72 và closed-context #30/#41 được giữ byte-for-byte trong JSON block. #72 vẫn là title-only. Không refresh GitHub; không thay reported workaround thành canonical economics.
- Công thức/fixtures mới là derivations theo **explicit hypothetical contracts**, không phải venue/product rule vừa được xác minh. Không có model calibration, actual market fills, raw orderbook download, source engine test hoặc performance claim mới.

Không viện dẫn sample economics trong proposal ban đầu như institutional truth. Các corrections về no-hardcoding, sizing, debt/receipt, atomicity, timestamps và same authority từ V1.3 tiếp tục có hiệu lực.

## 44.2 Revision manifest

```json
{
  "schema": "quantbt.upgrade_plan_revision.v1_4",
  "target_package": "quantbt-engine 1.2.1",
  "prepared_on": "2026-11-04",
  "source_file": "QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_3_16_PHASES_APF_VI.md",
  "source_sha256": "30645469aa73a213675855c7ec33db7dcb850c844e36749d3b263bd6511c5f05",
  "historical_companion": "QUANTBT_HISTORICAL_DATA_REQUIREMENTS_ARB_EXECUTION_V1_VI.md",
  "historical_companion_sha256": "25dd71769e22a01894c1fe8144bf7b98356994929c06f5d46ed38a97dddf55fa",
  "phase_count": 16,
  "work_package_count": 96,
  "inherited_requirement_records": 230,
  "supplemental_acceptance_records": 80,
  "total_requirement_records": 310,
  "supplemental_families": {
    "HDA": 16,
    "LEG": 12,
    "ATM": 12,
    "CAU": 16,
    "ECO": 12,
    "ACC": 12
  },
  "reference_arithmetic_executed": 32,
  "reference_arithmetic_passed": 32,
  "quantbt_engine_tests_executed": false,
  "market_backtests_executed": false,
  "source_head_pinned_in_this_revision": false,
  "venue_rules_refreshed": false,
  "repository_modified": false,
  "trading_private_apis_called": false,
  "original_inputs_overwritten": false,
  "phase_or_release_approval_granted_by_artifact": false,
  "status": "ACCEPTANCE_SPECIFICATION_NOT_IMPLEMENTATION_CERTIFICATION"
}
```

Không ghi self-hash trong chính tài liệu. Input V1.3 và companion không sửa; chỉ tạo bản V1.4 mới. Historical arithmetic ở §28/36 giữ riêng, không được gọi là đã rerun engine tests trong revision này.

## 44.3 Kiểm tra số học/reference thực sự đã chạy

32 cases dưới dùng standard-library Python/Fraction/Decimal trên dữ liệu giả lập tính tay. Chúng chứng minh các expected numerical references của specification, **không certify HDA/LEG/ATM/CAU/ECO/ACC đã được thực thi trong QuantBT**. Prefix/no-leakage, transaction atomicity và checkpoint correctness cần actual runtime tests; một phép cộng cashflows chia đoạn không thay certificate resume.

```json
{
  "status": "REFERENCE_ARITHMETIC_ONLY_NOT_QUANTBT_OR_MARKET_TESTS",
  "count": 32,
  "passed": 32,
  "quantbt_imported": false,
  "market_data_used": false,
  "engine_acceptance_cases_executed": false
}
```

| ID | Phép kiểm | Actual/reference values | Trạng thái |
|---|---|---|---|
| OR14-01 | Receipt, reward, debt and hedge in base units | `{"exact":"3/100","decimal":0.03}` | PASS_REFERENCE_ONLY |
| OR14-02 | Share-ratio update changes actual economic delta | `{"exact":"13/100","decimal":0.13}` | PASS_REFERENCE_ONLY |
| OR14-03 | Base-denominated debt interest changes exposure | `{"exact":"1/100","decimal":0.01}` | PASS_REFERENCE_ONLY |
| OR14-04 | Received-asset fee reduces owned base | `{"exact":"999/500","decimal":1.998}` | PASS_REFERENCE_ONLY |
| OR14-05 | Hedging gross instead of net creates short residual | `{"exact":"-1/500","decimal":-0.002}` | PASS_REFERENCE_ONLY |
| OR14-06 | Declared floor-to-lot policy leaves measurable residual | `[{"exact":"199/100","decimal":1.99},{"exact":"1/125","decimal":0.008}]` | PASS_REFERENCE_ONLY |
| OR14-07 | Signed hedge request subtracts filled and eligible commitments | `{"exact":"-1","decimal":-1.0}` | PASS_REFERENCE_ONLY |
| OR14-08 | Pending order is not actual hedge | `[{"exact":"2","decimal":2.0},{"exact":"1","decimal":1.0}]` | PASS_REFERENCE_ONLY |
| OR14-09 | Only effective cancel releases unfilled commitment | `{"exact":"-2","decimal":-2.0}` | PASS_REFERENCE_ONLY |
| OR14-10 | Partial moves quantity from working to filled without duplicating need | `{"exact":"-1","decimal":-1.0}` | PASS_REFERENCE_ONLY |
| OR14-11 | Inverse coin wallet + short face ideal quote value | `[{"exact":"100","decimal":100.0},{"exact":"100","decimal":100.0},{"exact":"100","decimal":100.0}]` | PASS_REFERENCE_ONLY |
| OR14-12 | Inverse full-value finite difference equals analytic delta | `{"exact":"0","decimal":0.0}` | PASS_REFERENCE_ONLY |
| OR14-13 | Native PnL derivative differs from whole-account reporting delta | `{"quote_delta":{"exact":"6/5","decimal":1.2},"base_pnl_derivative":{"exact":"4/625","decimal":0.0064}}` | PASS_REFERENCE_ONLY |
| OR14-14 | Inverse variation settlement preserves value and correct delta | `[{"exact":"10/11","decimal":0.9090909090909091},{"exact":"100","decimal":100.0},{"exact":"100","decimal":100.0},{"exact":"0","decimal":0.0}]` | PASS_REFERENCE_ONLY |
| OR14-15 | Distinct price and FX sensitivities | `[{"exact":"110","decimal":110.0},{"exact":"11/5","decimal":2.2},{"exact":"100","decimal":100.0}]` | PASS_REFERENCE_ONLY |
| OR14-16 | Local delta neutral can retain finite-shock gamma PnL | `{"exact":"1/100","decimal":0.01}` | PASS_REFERENCE_ONLY |
| OR14-17 | Residual exposure-time from specified actual-fill trace | `{"exact":"27","decimal":27.0}` | PASS_REFERENCE_ONLY |
| OR14-18 | Ideal no-fee conversion cycle conservation | `{"exact":"100","decimal":100.0}` | PASS_REFERENCE_ONLY |
| OR14-19 | Three net-output-dependent conversions | `[{"exact":"198","decimal":198.0},{"exact":"29403/50","decimal":588.06},{"exact":"970299/10000","decimal":97.0299}]` | PASS_REFERENCE_ONLY |
| OR14-20 | Partial final leg retains currency inventory; FX value is not spendable cash | `[{"exact":"99/2","decimal":49.5},{"exact":"14403/50","decimal":288.06},{"exact":"9751/100","decimal":97.51}]` | PASS_REFERENCE_ONLY |
| OR14-21 | Matched ratios can be atomic with incomplete parent | `[{"exact":"4","decimal":4.0},{"exact":"-6","decimal":-6.0},{"exact":"3","decimal":3.0},{"exact":"2/5","decimal":0.4}]` | PASS_REFERENCE_ONLY |
| OR14-22 | Signed spread quote is not sum of absolute legs | `[{"exact":"-10","decimal":-10.0},{"exact":"-20","decimal":-20.0}]` | PASS_REFERENCE_ONLY |
| OR14-23 | Common lot lattice | `{"exact":"3/10","decimal":0.3}` | PASS_REFERENCE_ONLY |
| OR14-24 | Funding uses actual short quantity, not requested10 | `{"exact":"3/10","decimal":0.3}` | PASS_REFERENCE_ONLY |
| OR14-25 | Changing actual exposures defeat naive rate aggregation | `{"exact":"-1/2","decimal":-0.5}` | PASS_REFERENCE_ONLY |
| OR14-26 | Simple daily accrual over sparse120-day horizon | `{"exact":"12","decimal":12.0}` | PASS_REFERENCE_ONLY |
| OR14-27 | Capitalized rate math differs from simple and composes under same no-rounding law | `{"whole":112.74292488610931,"two_blocks":112.74292488610931}` | PASS_REFERENCE_ONLY |
| OR14-28 | Discrete posting rounding cannot be changed by aggregation | `["0.00","0.04"]` | PASS_REFERENCE_ONLY |
| OR14-29 | End-period flow-adjusted return | `{"exact":"1/10","decimal":0.1}` | PASS_REFERENCE_ONLY |
| OR14-30 | Portfolio accounting does not average log returns | `{"simple":{"exact":"0","decimal":0.0},"weighted_log":-0.14384103622589045}` | PASS_REFERENCE_ONLY |
| OR14-31 | Eligibility uses availability frontier, not nearest future event | `{"event_time":80,"available_at":95,"value":1}` | PASS_REFERENCE_ONLY |
| OR14-32 | Partition arithmetic with preserved event entitlements; not a session-resume certificate | `[{"exact":"6/5","decimal":1.2},{"exact":"6/5","decimal":1.2}]` | PASS_REFERENCE_ONLY |

`exact` là rational reference, `decimal` là display. Các percentages/rates và giá trong fixtures là giả định có chủ ý để tính tay, không gắn với pricing/fees/capacity hiện tại của bất kỳ sàn nào.

### Mã tái hiện — không import QuantBT hoặc dữ liệu production

```python
"""Arithmetic/reference fixtures only; no QuantBT, market data or venue calls."""
from __future__ import annotations

import json
import math
from decimal import Decimal, ROUND_HALF_EVEN
from fractions import Fraction as F
from typing import Any


def run() -> dict[str, Any]:
    records: list[dict[str, Any]] = []

    def plain(value: Any) -> Any:
        if isinstance(value, F):
            return {"exact": str(value), "decimal": float(value)}
        if isinstance(value, Decimal):
            return str(value)
        if isinstance(value, dict):
            return {str(k): plain(v) for k, v in value.items()}
        if isinstance(value, (list, tuple)):
            return [plain(v) for v in value]
        return value

    def check(i: int, condition: bool, rule: str, actual: Any, expected: Any) -> None:
        if not condition:
            raise AssertionError(f"OR14-{i:02d}: {rule}: {actual!r} != {expected!r}")
        records.append({"id": f"OR14-{i:02d}", "status": "PASS_REFERENCE_ONLY",
                        "rule": rule, "actual": plain(actual), "expected": plain(expected)})

    def near(a: float, b: float, tol: float = 1e-10) -> bool:
        return math.isclose(a, b, rel_tol=tol, abs_tol=tol)

    receipt, ratio, reward, debt, hedge = F(10), F('1.02'), F('.03'), F('8.05'), F('-2.15')
    delta = receipt * ratio + reward - debt + hedge
    check(1, delta == F('.03'), 'Receipt, reward, debt and hedge in base units', delta, F('.03'))
    changed = receipt * F('1.03') + reward - debt + hedge
    check(2, changed == F('.13'), 'Share-ratio update changes actual economic delta', changed, F('.13'))
    with_interest = delta - F('.02')
    check(3, with_interest == F('.01'), 'Base-denominated debt interest changes exposure', with_interest, F('.01'))
    net = F(2) - F('.002')
    check(4, net == F('1.998'), 'Received-asset fee reduces owned base', net, F('1.998'))
    check(5, net - F(2) == F('-.002'), 'Hedging gross instead of net creates short residual', net-F(2), F('-.002'))
    lot = F('.01')
    hedge_floor = (net // lot) * lot
    check(6, hedge_floor == F('1.99') and net-hedge_floor == F('.008'),
          'Declared floor-to-lot policy leaves measurable residual',
          [hedge_floor, net-hedge_floor], [F('1.99'), F('.008')])
    target, filled, working = F(-3), F(-1), F(-1)
    new = target-filled-working
    check(7, new == -1, 'Signed hedge request subtracts filled and eligible commitments', new, F(-1))
    actual, projected = F(3)+filled, F(3)+filled+working
    check(8, actual == 2 and projected == 1, 'Pending order is not actual hedge', [actual, projected], [F(2), F(1)])
    new_after_cancel = target-filled
    check(9, new_after_cancel == -2, 'Only effective cancel releases unfilled commitment', new_after_cancel, F(-2))
    new_after_partial = target-F('-1.5')-F('-.5')
    check(10, new_after_partial == -1, 'Partial moves quantity from working to filled without duplicating need', new_after_partial, F(-1))

    def inverse_value(s: F, wallet: F, face: F, basis: F) -> F:
        if s <= 0 or basis <= 0:
            raise ValueError('positive inverse-price domain required')
        return s*(wallet+face*(1/basis-1/s))

    values = [inverse_value(F(s), F(1), F(-100), F(100)) for s in (80, 100, 125)]
    check(11, values == [F(100)]*3, 'Inverse coin wallet + short face ideal quote value', values, [F(100)]*3)
    h, s = F('0.01'), F(125)
    fd = (inverse_value(s+h,F(1),F(-100),F(100))-inverse_value(s-h,F(1),F(-100),F(100)))/(2*h)
    check(12, fd == 0, 'Inverse full-value finite difference equals analytic delta', fd, F(0))
    fd_nonflat = (inverse_value(s+h,F('.2'),F(100),F(100))-inverse_value(s-h,F('.2'),F(100),F(100)))/(2*h)
    native_derivative = F(100)/s**2
    check(13, fd_nonflat == F('1.2') and native_derivative != fd_nonflat,
          'Native PnL derivative differs from whole-account reporting delta',
          {'quote_delta':fd_nonflat,'base_pnl_derivative':native_derivative},
          {'quote_delta':F('1.2'),'base_pnl_derivative':F('.0064')})
    settle = F(110)
    wallet_new = F(1)+F(-100)*(1/F(100)-1/settle)
    before = inverse_value(settle,F(1),F(-100),F(100))
    after = inverse_value(settle,wallet_new,F(-100),settle)
    delta_after = wallet_new+F(-100)/settle
    check(14, before == after == 100 and delta_after == 0,
          'Inverse variation settlement preserves value and correct delta',
          [wallet_new,before,after,delta_after], [F(10,11),F(100),F(100),F(0)])
    q,p,fx = F(2),F(50),F('1.1')
    check(15, q*p*fx == 110 and q*fx == F('2.2') and q*p == 100,
          'Distinct price and FX sensitivities', [q*p*fx,q*fx,q*p], [F(110),F('2.2'),F(100)])
    # Polynomial is a smooth synthetic valuation surrogate, not an option market pricer.
    def v_poly(x: F) -> F:
        z=x-100
        return F(10)+F('.5')*z+F('.01')*z*z
    pnl = v_poly(F(101))-v_poly(F(100))-F('.5')*(101-100)
    check(16, pnl == F('.01'), 'Local delta neutral can retain finite-shock gamma PnL', pnl, F('.01'))
    residual_time = F(3)*6+F(1)*6+F('.5')*6
    check(17, residual_time == 27, 'Residual exposure-time from specified actual-fill trace', residual_time, F(27))
    start, f = F(100), F('.01')
    gross_cycle = start*2*3*F(1,6)
    check(18, gross_cycle == 100, 'Ideal no-fee conversion cycle conservation', gross_cycle, F(100))
    b=start*2*(1-f); c=b*3*(1-f); a=c*F(1,6)*(1-f)
    check(19, [b,c,a] == [F(198),F('588.06'),F('97.0299')],
          'Three net-output-dependent conversions', [b,c,a], [F(198),F('588.06'),F('97.0299')])
    a_partial=F(300)*F(1,6)*(1-f); c_left=c-300; marked=a_partial+c_left/6
    check(20, [a_partial,c_left,marked] == [F('49.5'),F('288.06'),F('97.51')],
          'Partial final leg retains currency inventory; FX value is not spendable cash',
          [a_partial,c_left,marked],[F('49.5'),F('288.06'),F('97.51')])
    units,target_units=F(2),F(5)
    spread=[2*units,-3*units,target_units-units,units/target_units]
    check(21, spread == [4,-6,3,F('.4')], 'Matched ratios can be atomic with incomplete parent', spread,[F(4),F(-6),F(3),F('.4')])
    net_price = 2*F(100)-3*F(70)
    check(22, net_price == -10 and 2*net_price == -20,
          'Signed spread quote is not sum of absolute legs', [net_price,2*net_price],[F(-10),F(-20)])
    step=F(math.lcm(6,10),100); capacity=F('.50'); common=(capacity//step)*step
    check(23, common == F('.30') and common/F('.06') == 5 and common/F('.1') == 3,
          'Common lot lattice', common,F('.30'))
    funding=-F(-3)*100*F('.001')
    check(24, funding == F('.3'), 'Funding uses actual short quantity, not requested10', funding,F('.3'))
    fund_sum=sum((-q*100*r for q,r in zip([F(-3),F(-5),F(-2)],[F('.001'),F('-.002'),F('.001')])),F(0))
    check(25, fund_sum == F('-.5'), 'Changing actual exposures defeat naive rate aggregation', fund_sum,F('-.5'))
    accrued=F(100)*F('.001')*120
    check(26, accrued == 12, 'Simple daily accrual over sparse120-day horizon', accrued,F(12))
    cap_full=100.0*(1.001)**120; cap_split=(100.0*(1.001)**60)*(1.001)**60
    check(27, near(cap_full,cap_split) and cap_full>112,
          'Capitalized rate math differs from simple and composes under same no-rounding law',
          {'whole':cap_full,'two_blocks':cap_split}, {'equal_within_tolerance':True,'greater_than_simple_debt112':True})
    quantum=Decimal('.01'); small=Decimal('.004')
    per_event=sum((small.quantize(quantum,rounding=ROUND_HALF_EVEN) for _ in range(10)),Decimal(0))
    at_end=(10*small).quantize(quantum,rounding=ROUND_HALF_EVEN)
    check(28, per_event == 0 and at_end == Decimal('.04'),
          'Discrete posting rounding cannot be changed by aggregation', [per_event,at_end],['0.00','0.04'])
    true_r=(F(160)-F(50))/F(100)-1
    check(29, true_r == F('.1'), 'End-period flow-adjusted return', true_r,F('.1'))
    simple=F(1,2)*F('.5')+F(1,2)*F('-.5')
    bad=.5*math.log1p(.5)+.5*math.log1p(-.5)
    check(30, simple == 0 and bad < 0, 'Portfolio accounting does not average log returns',
          {'simple':simple,'weighted_log':bad},{'simple':F(0),'weighted_log_is_negative':True})
    observations=[{'event_time':80,'available_at':95,'value':1}, {'event_time':90,'available_at':110,'value':2}]
    eligible=[x for x in observations if x['available_at']<=100]
    asof=max(eligible,key=lambda x:(x['available_at'],x['event_time']))
    check(31, asof['event_time']==80, 'Eligibility uses availability frontier, not nearest future event', asof,observations[0])
    cashflows=[F('.3'),F('-.3'),F(1),F('.2')]
    one=sum(cashflows,F(0)); split=sum(cashflows[:2],F(0))+sum(cashflows[2:],F(0))
    check(32, one == split == F('1.2'), 'Partition arithmetic with preserved event entitlements; not a session-resume certificate',
          [one,split],[F('1.2'),F('1.2')])

    assert len(records)==32
    return {'status':'REFERENCE_ARITHMETIC_ONLY_NOT_QUANTBT_OR_MARKET_TESTS',
            'count':len(records),'passed':len(records),'quantbt_imported':False,
            'market_data_used':False,'engine_acceptance_cases_executed':False,'results':records}


if __name__=='__main__':
    print(json.dumps(run(),ensure_ascii=False,indent=2,allow_nan=False))
```

Script chỉ xuất JSON stdout. Agent có thể chuyển assertions thành engine tests qua **actual public routes**, không dùng script như replacement matching/accounting implementation.

## 44.4 Kiểm tra integrity của tài liệu

Bản bàn giao được kiểm: JSON examples parse được; Python examples có cú pháp hợp lệ; code fences/anchors và16 phase IDs còn đầy đủ;96 work-package IDs giữ;80 IDs bổ sung đúng ranges; mỗi phase có amendment .I; original issue JSON block giữ nguyên; original V1.3/companion hashes không đổi. Các internal section links trỏ tới anchors trong file và historical companion remains separate.

Nguồn/actual APIs còn phải bind tại Q121-01. Không có row nào được chuyển sang QuantBT PASS từ các kiểm tra cấu trúc này.

## 44.5 Chốt để triển khai

**Bắt đầu theo16 phases đã đăng ký; không cần thêm vòng brainstorm lớn.** Q121-01/02 khóa source, test inputs, evidence scopes và budgets; các phase phụ thuộc implement theo source map, bắt đầu tiny fixtures trước short real pilots. Không chờ long L2 để làm core economics, cũng không dùng synthetic-only proof để claim market realism. Giữ no-leakage, actual fills, residual/debt, instrument independence và one QuantBT financial authority xuyên toàn pipeline.
