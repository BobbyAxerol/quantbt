# QuantBT — OMA Institutional Exchange Simulation Upgrade Guide
## V1.2 · Order, Margin & Account Simulation + BAR1M opt-in · Stable SDK & institutional contracts · Companion QuantBT 1.2.1

**Ngày:** 28/11/2026 (Asia/Ho_Chi_Minh).  
**Document ID:** `QBT-OMA-UPGRADE-V1.2` (revision của OMA V1/V1.1; không phải package version).  
**Trạng thái:** `IMPLEMENTATION_GUIDE / SOURCE_BINDING_PENDING / ENGINE_TESTS_NOT_RUN / RELEASE_NOT_APPROVED`.  
**Phạm vi:** companion cho Q121 Guide V1.4 và RI Guide V1.2. Giữ 16 phase Q121 và 12 tracks RI. OMA có 12 work tracks riêng về policy, feasibility và integration; không tự đổi package version.  
**Authority:** OKX first-class; Binance second venue profile; NautilusTrader là reference kiến trúc, lifecycle, test design và differential trong common contract, không là authority về margin OKX.  
**Non-goals:** clone một exchange, thêm simulator/ledger/matcher/optimizer thứ hai, thực hiện giao dịch live, thay chiến lược người dùng, ép mọi WFO dùng L2, hoặc quảng bá venue-exact từ documentation.  
**Authorization:** phê duyệt guide không đồng nghĩa quyền sửa repo đang chạy, publish, merge main, đổi account mode/leverage, vay hoặc giao dịch. Maintainer chỉ định base SHA, worktree, owners và release scope trước implementation.

> Mục tiêu: một strategy intent chỉ có thể sinh actual execution trong model nếu account, resource, order lifecycle và market state cho phép; actual outcome phải được hạch toán đúng, kể cả reject, missed fill, partial, liquidation, outstanding debt và failure. Trigger đạt điều kiện không phải fill; đủ equity không đồng nghĩa đủ buying power; margin offset không đồng nghĩa hedge đã khớp.

## V1.2 — quyết định đã duyệt, đọc trước khi triển khai

**BAR1M là tùy chọn độ phân giải trên các endpoint hiện có, không phải endpoint độc lập, không phải backend, không phải một mode tối ưu mới.** Giữ `QuantBTEndpoint`, các factory/route, cách `backtest()`/`simulate()` nhận dữ liệu và kết quả chuẩn của package; tận dụng config/plan/manifest hiện hữu, bổ sung một cấu hình optional keyword-only nếu thiếu. Không tạo `pct_equity_1m`, `intrabar_bracket_1m`, `portfolio_1m`, `WFO_1m`, `RI_1m` hoặc yêu cầu import native riêng. Có thể có specialized kernel nội bộ, không biến nó thành public sub-endpoint bắt buộc. Tên logical trong guide không phải signature đã phát hành.

**Default không thay:** WFO Mode 1/4/5, regime diagnostics, APF và ordinary backtest giữ resolution đã đăng ký khi caller không chọn BAR1M. Không tự tải/align/precompute 1m, không chạy risk 1m, không tự đổi metrics/sampler/callbacks chỉ vì có file 1m hoặc `profile="audit"`. RI đọc evidence đã có; không replay engine để vẽ report. Khi người dùng chủ động yêu cầu 1m, truyền cùng run contract vào evaluator/consumer hợp lệ, có preflight và ngân sách riêng. Venue correctness fixes vẫn phải làm đúng theo profile được chọn; opt-in về resolution **không** là lý do giữ bug margin/no-leakage trong route đã chứng nhận. Default migration cho correctness bug có behavior change phải có owner decision, semantic version/compatibility plan, changelog và tests.

V1.2 giữ **20 chương, 12 OMA tracks, 16 Q121 phases và 12 RI tracks**. Giữ 156 IDs và W1–W6; bổ sung W7 ở từng track (tổng 84 logical WPs), 16 interaction cases (COR-01…16) và 16 SDK/compatibility cases (SDK-01…16), tổng **188 requirement records**. Requirements không phải số tests đã chạy. Các phụ lục V1.2 đặt ngay trong chương liên quan, và bổ sung các gate §16.3, §17.7–17.8, §18.3, §19.5; wording cũ được làm rõ, không tạo hai contracts song song.

| Delta đã duyệt | Đọc / implement ở đâu | Evidence chính |
|---|---|---|
| Repo rules, public API/SDK ổn định, docs, schema migration | §§2.5, 14.6–14.8, 19.5 | SDK-01…16; source-pinned rules receipt |
| Policy transition OKX, non-PM options, account scopes | §§3.2.1, 4.5, 5.1.1, 7.5 | COR-01…05 |
| STP, FOK, cancellation, price/volume at arrival | §§10.4.1, 10.9 | COR-05/06/09…11 |
| Feedback batch, resolution và checkpoints độc lập | §§10.7.4, 10.9, 12.9 | COR-12…15; SDK-03/04/10 |
| Liquidation/takeover/settlement và fee lifecycle | §12.3.1 | COR-07/08/13/14 |
| DG feasibility ladder, capital efficiency và RI/APF | §§12.9, 13.7, 14.7 | COR-15/16; SDK-11/12 |
| Fast defaults, multi-resolution research và benchmark | §§14.7, 15.7 | SDK-05…09/13/16 |

Nguồn revision: user approval ở cuộc thảo luận OMA V1.1 và lượt này. Giữ OKX first-class, Binance profile riêng, Q121 là financial/matching owner và RI là consumer. Không tự thay version package, sửa repo, chạy trading API hoặc publish. Working branch chưa truy cập được trong lượt soạn; actual API và rules phải được xác minh trước patch, không suy từ README cached. Nguồn chính thức mới và limitations ở §20.7.

## V1.1 — quyết định sau lần rà soát bổ sung

**Bổ sung BAR1M:** alpha có interval lớn hơn 1m có thể dùng nến 1m làm dữ liệu mô phỏng execution, định giá và risk chi tiết hơn, trong các runtime hiện có. Giữ riêng lịch tín hiệu, trailing/grid/rebalance, thời điểm dữ liệu sẵn sàng và lịch báo cáo. Không tạo thêm engine, financial ledger hoặc endpoint bắt buộc mới; BAR1M không phải milestone M1 ở §16.1.

V1.1 giữ 20 chương, 12 work tracks và toàn bộ 108 requirement IDs V1; sửa trực tiếp các expected behaviors còn dễ hiểu sai. Thêm 12 work packages W6 gắn vào 12 tracks, 48 requirement records BAR1M, tổng **156 acceptance requirements**. Đây là kế hoạch nghiệm thu, chưa phải 156 tests đã chạy. Hai bộ reference độc lập ở §18 đã chạy lại: **33 + 19 = 52 probes đạt**, chỉ chứng minh các phép tính/truth tables ghi rõ, không chứng nhận QuantBT runtime hoặc venue.

Các phần mới cần đọc cùng nhau: §2.4 audit dispositions; §8.1 action-aware admission; §§10.5–10.8 resolution/causality contract; §§12.5–12.8 MTM/MDD/liquidation/portfolio; §13.6 ablations; §14.5 endpoint matrix; §15.6 dữ liệu/runtime; §16.2 W6; §17.6 48 requirements và fixtures; §18.2 reference script. Chi tiết thay đổi policy nằm ngay trong §§4.2, 6.1, 6.4, 9.1, 9.3, 11.1 và register tương ứng.

**Giới hạn của kết luận:** đã rà guide và companion documents, đối chiếu public execution-contract documentation và nguồn venue/Nautilus hiện có. Working branch/wheel QuantBT đang nâng cấp chưa có trong workspace, nên các phát hiện dưới đây là vấn đề đặc tả cần sửa/kiểm chứng, không tự kết luận bug còn tồn tại trong code hiện tại. Không chạy lại benchmark alpha, không sửa strategy/capital hoặc repository trong lần cập nhật guide này.

## Đường đọc theo vai trò

- Manager: [1. Định hướng](#oma01), [2. Audit và Nautilus](#oma02), [13. Dynamic Grid](#oma13), [16. Kế hoạch](#oma16), [19. Release gates](#oma19).
- Implementer: [3. Shared architecture](#oma03), [4. Profiles](#oma04), [5. Ledger](#oma05), [6. Margin](#oma06), [7. PM](#oma07), [8. Admission](#oma08), [9. Trigger](#oma09), [10. Matching](#oma10), [11. Contingencies](#oma11), [12. Shared portfolios/risk actions](#oma12).
- Reviewer: [14. Public routes và RI](#oma14), [15. Data/runtime](#oma15), [17. Register](#oma17), [18. Numerical oracles](#oma18), [20. Sources](#oma20).

### Từ vựng normative

`MUST` = requirement trong scope được duyệt; `SHOULD` = mặc định thiết kế có lý do, thay bằng ADR được duyệt; `MAY` = optional. Các tên types/functions/paths đề xuất phải bind vào actual source, không phải API đã tồn tại. `REQUIRED` là scope, `DOMAIN_CERTIFIED` là maturity, `VENUE_PROFILE_VALIDATED` là evidence claim có giới hạn; không dùng thay lẫn nhau. Một guard từ chối capability unsupported không chứng minh capability đó executable.

<a id="oma01"></a>
# 1. Định hướng và các quyết định nền

## 1.1 Ba nhánh, một QuantBT

| Nhánh | Authority và deliverable | Không làm lại |
|---|---|---|
| Q121 (V1.4) | Stable identities, ledger/postings/payoff/carry, risk primitives, scheduler, order lifecycle, liquidity, multi-leg, APF, native performance | Không tạo venue profile tạm riêng cho alpha |
| OMA (guide này) | Effective-dated venue policies, account/resource semantics, order admission, trigger vs executable book, pending risk, complex-order behavior, venue conformance | Không fork financial core hoặc matcher Q121; bổ sung/refine chính shared owner |
| RI (V1.2) | Research evidence qualification, regime/mechanism, parameter geometry, forward policy value, APF context, decision dossier | Không tự tính lại account/margin/fills hoặc đổi selection methodology |

```mermaid
flowchart TD
 A[Alpha or target / package intent] --> P[Resolved run and venue policy]
 P --> S[Canonical scheduler and information frontier]
 S --> T[Conditional / algorithm registry]
 S --> G[Executable admission]
 T --> G
 G --> R[Shared resource preview and risk evaluator]
 R --> M[Existing matcher and market replay]
 M --> L[Canonical ledger and positions]
 L --> R
 R --> X[Risk-action planner]
 X --> G
 L --> E[Canonical events, risk and results]
 T --> E
 G --> E
 M --> E
 E --> W[Existing WFO and evaluators]
 E --> D[RI and APF read models]
```

Quy tắc shared state: mỗi execution session/account chỉ có một physical order registry, một financial ledger, một margin/risk authority, một clock frontier. Các vòng chuyên biệt (target/native intrabar/event/arb) có thể chọn storage và execution path hiệu quả nhưng cùng financial primitives/contract và independent oracles. OMA không yêu cầu một mega event loop cho mọi bar. Profile chọn policy chứ không chọn một bộ PnL khác.

## 1.2 Tại sao đáng làm

Ví dụ do người dùng cung cấp: Dynamic Grid ETH 1h, 15 mức entry, 25k USD mỗi entry, 20k equity, leverage 5, tối đa 2 legs. Report cũ +26,73%; hai thử nghiệm chọn subset gần giá báo −3,52% và −69,27%. Đây là **reported results**, không phải đã reproduce ở lượt soạn. Nếu engine nhận 15 executable buy limits, không tính margin ở admission mà vẫn cấp quyền resting fills và hủy siblings tức thì, đó là hybrid giả định cần được kiểm. Có thể actual contract là synthetic touch/intents chứ không là live-equivalent GTC; phải source-bind để phân loại. Không kết luận mọi alpha đều bị lỗi. Không xóa benchmark cũ, không ép code mới khớp PnL sai.

Cần nhìn rộng hơn grid: simultaneous alpha budgets; spot inventory và quote funding; borrow at admission khác actual loan; net/hedge positions; reduce-only conflicts; OTO/OCO partials; price caps và fees; expiry; risk-unit offsets; latency, rate limits, late events; liquidation; terminal obligations. Đúng margin chỉ là một phần của feasibility.

## 1.3 Scope và cấp độ chứng nhận

| Class | Nội dung |
|---|---|
| `CORE_REQUIRED` | Shared typed resource/risk previews, stable identities, no oversubscription, distinct conditional/executable lifecycles, causal ordering, actual-fill accounting, reservation reconciliation, risk actions, public contract guards, independent tests |
| `RELEASE_TARGET` | OKX linear cross/isolated/net/hedge applicable tuples; Binance USD-M equivalents có policy riêng; basic spot/margin, inverse/expiry, portfolio and complex orders thuộc Q121 scope; generic basket/trigger/grid; explicit current-policy backtests; existing-route migration |
| `PROFILE_GATED` | Historical exact vintages, OKX PM risk-unit/MR components incl options, specific native algo/spread/RFQ profiles, Binance Multi-Assets/PM/PM Pro/SPAN/COIN-M according to actual supported tuples; per-venue exact queue not assumed |
| `EXTENSION_GUARDED` | Auction/market maker exceptions/RPI/hidden book/on-chain/exotic settlement/full insurance/ADL models nếu thiếu inputs or scope; explicit reject or declared approximation |

Priority: first close basic spot cash + OKX/Binance linear margin + order lifecycle, then multi-currency/borrow/inverse/expiry, then joint risk/PM profiles. Đây là thứ tự phụ thuộc, không tự loại Q121 targets. Freeze per tuple in OMA-01; scope reduction requires owner approval, retained failed evidence and migration. PM exactness requires proof of account eligibility/venue policy, not theoretical formula. A source checked in this turn states VIP3 eligibility for a particular OKX PM risk-unit-merge offering [O03]; do not infer every region/account qualifies (including VIP2). Treat authorization as input, never grant automatically.

## 1.4 Evidence hierarchy

`USER_REPORTED` (current grid report), `GUIDE_REQUIREMENT` (Q121/RI), `OBSERVED_SOURCE_SNAPSHOT` (Nautilus cached source), `OFFICIAL_DOCUMENTED_RULE` (venue docs version/applicability), `DESIGN_CONTRACT` (new OMA choices), `REFERENCE_ARITHMETIC` (independent tiny calculation), `ENGINE_CONFORMANCE` (not yet run), `VENUE_FIXTURE_MATCH` (not yet run), `EMPIRICAL_CALIBRATION` (not yet run). A policy statement in public docs may have incomplete account-specific details. Missing private snapshot, historic table, quote access or exact venue ordering becomes a named blocker for that claim. No credentials in artifacts.

<a id="oma02"></a>
# 2. Source audit và tham khảo NautilusTrader

## 2.1 Actual documents / source reviewed and limitations

Read current companion documents from the conversation: Q121 V1.4 §§7.5, 11, 12–15, 29–35, 37–43 (selected relevant sections; anchors and phase WPs inspected); RI V1.2 §§2.1, 5, 8–11 and integration requirements. Exact file hashes in §20. Current QuantBT working checkout, installed wheel, Dynamic Grid source and receipts under `/home/bobby/...` are not mounted here. Do not assert lines/functions currently contain defects. OMA-01 must inspect approved branch and imports, not old cached GitHub or site-packages alone.

Nautilus raw `develop` source fetched for Rust risk, backtest engine/exchange, matching engine `engine.rs`, and Cython account/manager snapshots; GitHub directory and Rust API documentation also inspected. Cache dates vary; `develop` not a pinned commit, newer docs/API may have different file paths (e.g. `matching_engine/mod.rs`), several raw/docs.rs source fetches failed. These are source observations, not full source certification of current Nautilus release. No clone/build/test performed. Do not copy LGPL source verbatim into QuantBT; use independent design and review licensing before any reuse of implementation code. Comparator pin and license/dependency review mandatory at OMA-01/12.

## 2.2 What to learn, what not to copy

| Reference and observed behavior | Adopt / adapt to QuantBT | Explicit limitation / adversarial test |
|---|---|---|
| [N01] Rust `RiskEngine`, `check_orders_risk_for_account`, cached lines ~893–1437: resolves account, validates quantities/prices, pending closing quantity, free margin checks and cumulative proposals | Separate policy resolution and account-specific preview; typed rejection; count pending closes and resource contention | Snapshot contains branches skipping check on missing account/price/balance and treating reducing orders specially. Later docs describe stronger deny behavior [N07]. Do not copy fail-open branches; missing required input blocks risk-increasing admission; do not infer all current releases behave alike. |
| [N02] `BacktestEngine` around 768–828 routes data to venue, data callbacks, command drain, settles venues, handles timer/stream boundaries | Explicit microsteps, deterministic event processing, command queues, no timer past stream watermark | Do not copy ordering without considering QuantBT existing execution contract; positive latency must delay arrival, historical same-timestamp ambiguity remains declared. |
| [N03] `SimulatedExchange::process` around 1325–1346 separates in-flight time queue and commands; funding boundary helper | Arrival events and independent financial clocks; per-venue state | One funding schedule not universal; shared accounts across instruments must not double spend; no claim matching liquidation exact. |
| [N04] `OrderMatchingEngine::process_order`, `process_modify`, `fill_limit_order`, `trigger_stop_order` (cached ~2771, 3076, 4304, 5619): validation, modify resync, cached filled qty, dispatch by child style | Keep executable admission, matching and feedback distinct; no double fill while cache lagging; revisions and terminal guards | Native stop in snapshot can go straight to fill path; not evidence of OKX child admission. QBT must enforce profile-specific check before eligibility. Separate mark/trade/book and do not reuse an earlier trigger trade as child fill. |
| [N05–N06] Legacy Cython margin account + accounts manager snapshots distinguish scopes and event-derived balance state | Use reported vs modeled source classes, stable money/currency types and explicit scope | Do not combine per-instrument and aggregate duplicate values. No automatic proof for cross-product PM. |
| [N07–N08] Execution/OrderEmulator docs: local conditional release to risk/execution; locally emulated limit can release market | Model local trigger separately from venue-native; define child type explicitly | Local emulator isn't OKX trigger registry. Must not turn requested limit into market without explicit consent. |
| [N09] Accounting docs: configurable fixed and leverage-scaled margin models; instrument/account scopes; hedge positions folded for its modeled margin | Profile injection and query contracts; leverage is a typed parameter, not hardcoded | Generic model may differ from OKX/Binance hedge, tiers, order loss, debt, PM. Never equate Nautilus `MarginBalance` fields with OKX `imr` without semantics. |
| [N10–N11] Matching docs: immutable recorded book, optional consumption and repeatable fill models; Rust API includes restore working orders and mark-trigger separate from liquidity | Shared overlay, latency and exact reset; retain outstanding leaves and queue assumption | Historical counterfactual cannot know hidden liquidity or future impact. RNG seed not scheduler proof; restore must have reservations and knowledge state. |
| [N12] Public issue #5460 reports bracket sibling rejection cascade from in-market stop under bar model | Add regression: protective child rejected at activation, other valid protection not lost silently | Issue is reported symptom, not reproduced; must check pinned version and desired contract. Do not reproduce by blindly disabling all stop rejection. |

Reference use only within common supported tuples. Differential compare exact tape + ordered intents + fees/marks/profile/fill assumptions. For differing order semantics, compare first divergence and isolate assumption rather than tune to same final NAV. For OKX policy compare official worked examples, read-only Position Builder/approved precheck/recorded/demo snapshots as applicable; Nautilus not independent venue oracle.

## 2.3 QuantBT source census (OMA-01 MUST execute)

Inventory actual symbol → request normalizer → compile/lowering → resolved backend → scheduler → conditional/working registry → admission/risk → matcher → fill/postings → result and reporting/optimizer. Use source commit, path:line, tests, wheel hash and import locations. Do not infer endpoint from function name. Read tests, feature gates, fallback routing, `AGENTS.md`/`CLAUDE.md`, build configs and actual native exports. Include legacy closed issue #30 lifecycle and #41 portfolio, open export #68 funding #69 spot debt #70 triangle #71 delta/liquidation and #72 APF without changing their live issue status. No duplicate bugfix if Q121 already implements requirement.

Suggested discovery terms (adapt to source; not claims):

```bash
# Read-only inventory in approved checkout, exclude generated/binary/vendor artifacts as repo rules require
 git rev-parse HEAD
 git status --short
 rg -n 'margin|reserve|frozen|buying_power|free_margin|availEq|liquidat|risk_unit' quantbt crates tests
 rg -n 'trigger|stop_limit|reduce_only|post_only|OCO|OTO|FOK|IOC|cancel|amend|partial' quantbt crates tests
 rg -n 'execution_contract|pct_equity|signal_notional|portfolio|native_event|intrabar|arbitrage|options' quantbt crates tests
```

Before run, resolve package paths and permission; do not reset/stash/patch installed modules. Inspect actual Rust/Numba/Python behavior and expose silent fallback in result. Pin source/wheel pairing; preserve user modifications.

| Audit question | Minimal discriminating evidence |
|---|---|
| Is resting GTC funded at acceptance or only at touch? | Flat, 20k, 5×, >4 same-side proposals, no fills; compare state and rejections before any market move |
| Does trigger use separate order book? | Armed then touch then delayed child; observe no premature fill or priority |
| Is total margin double counted? | Partial then cancel; compare native balance, IMR, per-order leaves |
| Can batch, multiple callbacks or legs overcommit? | Two proposals competing final resource; inject stale state and revision conflict |
| Do opposing/reduce-only/hedge orders misclassify risk? | Position long/short, overlapping close qty, reversal, PM hedge removal |
| Are mark/index used as fills? | Divergent mark and BBO; mark trigger can fire without executable depth |
| Do snapshot/delta/trade paths replenish liquidity incorrectly? | Duplicate book; consumed overlay; same print twice |
| Are risk actions actual execution? | Partial liquidation + remaining debt; no fabricated close or erased fills |
| Is cost/funding/borrow event clock independent of bars? | Sparse financial events with no price update; same eligible state daily/intraday |
| Are public fast routes silently ignoring requested profile? | Unsupported combinations fail or explicit consent, no native-to-legacy invisible downgrade |

For each: `PRESENT / ALREADY_FIXED / INCOMPATIBLE_SEMANTICS / DOC_GAP / NEEDS_REPRO / OUT_OF_SCOPE`, first divergent event/field, failing expected trace, source owner, proposed fix and dependencies. `VERIFIED_EXISTING` valid with receipts. Do not fabricate current source facts from this document.

## 2.4 Disposition của lần audit V1.1

| ID | Vấn đề cần chốt | Quyết định và vị trí sửa | Bằng chứng nghiệm thu phải có |
|---|---|---|---|
| AUD-01 | Reserved close quantity dễ bị dùng như vị thế đã đóng | §6.4 phân biệt admission capacity, reachable exposure và actual fill allocation | MAR-08 chạy cả hai thứ tự fill, cả non-RO/RO, kiểm cost basis/realized PnL |
| AUD-02 | Universal after-state solvency có thể khóa cancel hoặc partial recovery | §8.1 predicate theo action class; §12.3 giữ recovery và recorded facts | LIQ-01/05/08: cải thiện nhưng còn thiếu margin, tiếp tục hoặc stall có lý do |
| AUD-03 | Historical hedge rule chưa có transition 2026 | §4.2/6.1 dùng profile trước/sau và account rollout uncertainty [O11] | POL-02/03, MAR-03: IMR/MMR, isolated control, không tạo PnL từ rule change |
| AUD-04 | Binance Conditional service dễ bị gộp Basic Stop | §9.1 thêm service/channel identity, check/hold/admit độc lập [B05] | TRG-03/POL-08: cùng request thiếu vốn, kết quả theo service khác nhau |
| AUD-05 | Child limit/size có thể bị native normalization mà mất provenance | §9.3 giữ requested → normalized → accepted → filled; retry/split theo task budget | TRG-06/07: thay đổi giá có lý do, partial/retry không nhân quantity |
| AUD-06 | Physical reduce-only bị hiểu thành parent/alpha inventory isolation | §11.1 ghi attribution displacement và native/synthetic guarantee khác nhau | ALG-04/08, INT-04/07: hai children đóng thêm vị thế alpha khác trong race |
| AUD-07 | 1m có thể vô tình biến alpha 1h thành strategy mới | §§10.5–10.8 khóa signal, trailing, grid, target và feedback clocks | CLK family, END family; đếm callbacks và actual quantity |
| AUD-08 | Finer NAV dễ bị gọi là corrected execution/liquidation | §§10.5, 12.5–12.8 tách scopes và breach versus actual risk action | R1M family: fixed fills, mark gap, funding, portfolio và flows |
| AUD-09 | Complete-minute synthetic path có thể leak qua fill-dependent callbacks | Kế thừa Q121 §40.3; BAR1M_CONDITIONAL_V1 giới hạn feedback frontier | CLK-02/03/07: tương lai không ảnh hưởng public prefix đủ điều kiện |
| AUD-10 | Next open gộp sai reference clock hoặc actual route | §14.5 phân biệt V2 close, V3 open và reserved next_open_v1 [QBT01] | CLK-04/05, END-02/03: boundary proxy và after-arrival có identity riêng |
| AUD-11 | Một probe liquidation V1 chỉ so hai biểu thức tương đương | §18.1 thay bằng độc lập balance-sheet headroom; §18.2 root/sign checks | 33 probes chạy lại; 19 probes mới chỉ là reference evidence |
| AUD-12 | Fine risk sampling và sparse chart/statistics chưa phân vai | §12.8/15.6/19 giữ canonical extrema, coverage và metric identity | MET family: retention/chunk/WFO/performance không thay economics |

Không dùng bảng này làm pass receipt. OMA-01 phải map mỗi disposition tới actual source, tình trạng đã được Q121 sửa hay chưa, owner và minimal reproduction. Các sửa đổi được ghi trực tiếp vào normative sections và test rows, không để một appendix mâu thuẫn với V1.

## 2.5 V1.2 — Repository rules, source of truth và SDK census trước patch

Đã đọc lại public `docs/endpoint.md`, `docs/execution_contracts.md`, README và docs backend/WFO qua GitHub [QBT02…06]. Public docs cho thấy factory khai báo policy và run method nhận data, façade event-driven hiện hữu phân biệt input mode/profile/backend và delegate xuống runtime; các factory/result helpers không cần đổi theo backend. Snapshot đọc được có version khác nhau (README cũ 1.0.7, snapshot khác 1.1.1), nên không dùng làm authoritative current signatures hay defaults. Không truy cập được actual `AGENTS.md`, `CLAUDE.md` ở root qua public/raw URL; không biết contents hay liệu file có tồn tại ở approved branch. **Không tuyên bố đã đọc rules thực tế.** OMA-01 phải thực hiện tại approved checkout trước mọi mutation.

| Step | Việc phải làm tại actual repository | Artifact / gate |
|---|---|---|
| 1 | Pin base commit, branch, dirty tree, worktree, installed core/native wheel và paths. Kiểm root và ancestor/scoped `AGENTS.md`, `CLAUDE.md`, các repo-specific rules, CONTRIBUTING, README, build/test configs và docs index; đọc cả references do rules yêu cầu, kể cả module-level rules. | Rule manifest: actual path, SHA, scope, status PRESENT/ABSENT/INACCESSIBLE; commands được phép; review workflow; owner. Missing access → BLOCKED_SOURCE, absence verified không tạo file giả. |
| 2 | Inventory public exports, signatures (incl keyword/positional defaults), config precedence, route aliases, data schema, result helpers, support/capability registry, existing errors, docs examples, native ABI/build matrix và WFO/Mode5/RI integration. | SourceBindingMap bổ sung public symbols và actual file:line, import path, docs vs code differences; baseline snapshots + smoke/golden receipts. |
| 3 | Đọc docs được index cho endpoint, execution timing, sizing, portfolio/margin, lifecycle, data roles, backend selection/native promotion, WFO, reporting/shared diagnostics, migration, release packaging và benchmark. Không assume mọi path trong guide có thật. | DocumentationBindingMap: topic → actual path@SHA → contract/owner → impacted examples/tests. |
| 4 | Compare Q121/RI/OMA và existing branches; classify VERIFIED_EXISTING/NEEDS_REPRO/CHANGE_REQUIRED/DOC_GAP; quyết owner duy nhất cho shared files, version conflicts. | Shared Contract Registry + ReleaseCapabilityMatrix; ADR cho đổi behavior/SDK; freeze legacy compatibility before edits. |
| 5 | Tuân actual instructions cho naming, tests, formatting, CI, docs, git/PR, packaging; không reset/stash/clean, patch site-packages, import mirror, force push hay sửa module ngoài scope để test pass. | Reviewer receipt theo rules thực; planned vs actual evidence, không substitute rules bằng guide OMA. |

Ví dụ command read-only (adapt exact path, chạy trong approved checkout, không execute unknown scripts):

```bash
 git rev-parse HEAD
 git status --short
 git ls-files | grep -Ei '(^|/)(AGENTS\.md|CLAUDE\.md|CONTRIBUTING\.md|README\.md|CHANGELOG\.md|pyproject\.toml|Cargo\.toml)$|(^|/)docs/'
 git ls-files | grep -Ei '(^|/)(\.github/|\.claude/|\.agents/|tests/|examples/)'
```

Untracked/scoped/ancestor rules cũng phải được kiểm bằng filesystem read-only; `git ls-files` không chứng minh đã tìm hết. Không đưa secrets, absolute private paths hoặc credentials vào report. Nếu guide trái rules/actual accepted contract, ghi ADR và xin maintainer quyết trước patch; không tự chọn cách dễ hơn. New W7 requirements bổ sung chứ không supersede existing Q121 §35/40/41 hoặc RI AccessPolicy. Code-level compatibility phải được đo từ pinned package, không chỉ đọc markdown.

<a id="oma03"></a>
# 3. Shared architecture và contract coordination

## 3.1 Ownership registry

| Component | Write owner proposal | OMA contribution / RI dependency |
|---|---|---|
| Instrument/payoff, canonical clock, account ledger | designated Q121 owner | OMA adds required policy fields through shared ADR, RI consumes versioned records |
| Resource and risk evaluator | one designated Q121-07/OMA owner | OMA owns policy logic and conformance tuples, shared core holds state |
| Working order arena, matcher and liquidity overlay | Q121-08/09 designated owner | OMA adds venue rules, eligibility and admission integration; no second order registry |
| Conditional/task registry | joint Q121-10/OMA designated single owner | dormant vs working distinction, child graph, profile-aware resource scope |
| Multi-leg and portfolio coordination | Q121-11/12 owner | OMA resource contention/reachable risk, APF reuses replay |
| Reporting/evaluators/APF | actual Q121 owner | OMA telemetry via shared result schema, RI context/decision consumers |

Logical dependency graph; compile-time layout decided after actual source audit. A common policy module can be referenced by several WPs but one code change and one canonical test owner. Review concurrent worktree manifests before edit. For each shared change: `contract_id`, previous/new revision, actual source symbols, producers/consumers, mandatory/optional fields, migration, ABI, test impact, source owner approval. Do not merge independent structs or competing types. Keep legacy reader where needed. One reviewed commit/artifact maps to multiple requirement IDs without duplicate pass counts.

## 3.2 Key identities and invariants

```text
AccountKey = venue + legal account/subaccount + collateral partition + scope
InstrumentId = stable economic identity (definition version separate)
PositionKey = physical account + instrument + position side + eligible isolated partition
AttributionKey = physical scope + portfolio/book/alpha/campaign
PolicyKey = venue + environment + account/product/order tuple + revision + applicability
CommandKey = run + scope + client intent ID + command revision
AlgoKey / ParentTaskKey / ExecutableOrderKey / FillKey / PostingKey
ResourceSnapshotKey = account version + order version + risk/market/profile version + watermark
```

Instrument definition revision never creates another holding by itself. One actual fill updates ledger once even if ack arrives later or execution/WS reports repeat; attribution is projection, never a second position authority. Position mode (physical net/hedge) distinct from virtual strategy accounting. Distinguish client-known vs exchange-true account state. Internal soft budget does not turn into actual exchange reservation until policy commit.

### 3.2.1 V1.2 — Scope registry không đồng nhất custody, margin và STP

`AccountKey` ở §3.2 là physical key; bổ sung mappings versioned (reuse actual identity model): `CustodyScope`, `MarginScope`, `NettingScope`, `SelfTradeScope`, `RateLimitScope`, `AttributionScope`, `RiskUnitScope`, `PermissionScope`. Mỗi mapping có effective/known time, legal venue partition và applicable services. STP có thể dùng master-account group trong khi margin và borrowing mỗi subaccount vẫn riêng; STP group không tự cấp cross-subaccount collateral/netting. Một virtual book có internal capital grant không tạo physical wallet. Rate limits có thể chia sẻ theo key/user/instrument/service; không đồng nhất với matching engine throughput. Khi chuyển mode/mapping, validate prerequisites, open orders/positions/loans, collateral transfers, existing permissions và native acknowledgement/effect; không auto-move assets hoặc net across accounts. Mode-change request không làm thay state nếu rejected. Versioning áp dụng cho historical profile; no retroactive scope merge. COR-03/05/15.

## 3.3 Pure preview and commit

```text
normalize request -> resolve profile and data roles -> validate
-> preview all affected resources and executable changes (no mutation)
-> commit once at authoritative admission boundary (CAS/version or serialized single owner)
-> matching with allowed eligibility -> actual fills and fees -> apply ledger once
-> recompute resources, remaining order state, risk and feedback
```

Logical preview result carries before/after snapshot IDs, resource dimensions and proposed mutation journal, not a guarantee of future execution. Stale version invalidates preview; recompute before commit. Cancel-request ack is not cancellation effective. External recorded facts are applied even if modeled admission would reject them; discrepancy explicitly surfaced (`RECORDED_FACT_POLICY_DIVERGENCE`). Do not retrofit the historical decision. Precommit simulation transaction rollback includes liquidity overlay, fees, state, allocation, event outbox. Events published only after coherent commit. After actual committed fill, compensating action not rollback. Reject/retry bounded by policy; invariant corruption poisons session, not a normal infeasible trial.

## 3.4 Multi-clock information frontier

Maintain `event_at, effective_at, published_at, receive_at, decision_at, submit_at, arrival_at, accepted_at, book_eligible_at, fill_at, feedback_at, settlement_at`, source sequence, causal microstep. Conditional registration, activation, child arrival, matching and feedback have separate IDs/times. Venue-native triggers see venue-selected observations; client strategy sees data when received. Internal simulation truth may be newer than client context. Cause before effect, then profile phase precedence and source sequence; only tie-break truly independent events. No venue alphabetical sorting imposing financial chronology.

No retro-fill: a new order cannot consume a trade before eligibility. Zero-latency mode may legally take still-accessible *current* book after event, not historical consumption before eligibility. Bar synthetic path known only as declared replay assumption; strategy never reads future high/low/close. Causal prefix comparison uses information received before cutoff, not final tape timestamp alone. Positive latency, timer and financial obligations continue when no bars; event processing bounded by watermark; reset and resume exact only on certified state tuple.

<a id="oma04"></a>
# 4. Venue Policy Framework — OKX chuẩn chính, Binance profile riêng

## 4.1 Policy resolution: không đồng nhất tên gọi với semantics

`VenuePolicyProfile` logical contract, lower to typed tables/compiled evaluators; actual identifiers determined by OMA-01. Mandatory keys: venue, region/legal entity, environment (synthetic/demo/production-recorded), account type, collateral mode, account/isolated partition, position mode, instrument definition, settlement currency, product family, leverage/tier source, order/execution channel, native order service/category, supported flags, revision, effective interval, published/known time, source digest, evidence status. A run can have several profiles for different instruments and times; resolution yields exact applicable tuple and reasons. Reject ambiguous and unsupported combinations before expensive evaluation. Profile change triggers revalidation of affected orders/resources, not retroactive rewrite of fills.

| Policy family | OKX baseline | Binance baseline | Certification boundary |
|---|---|---|---|
| Cash spot | SPOT cash; base/quote quantity; currency availability | Spot with filters and quoteOrderQty | Own cash and inventory; margin unavailable unless borrowing contract explicit |
| Margin spot | MARGIN/account settings, auto/non-auto borrow, collateral eligibility | Cross/isolated margin, side effect and borrow/repay rules | Actual borrow capacity and liability, not synthetic leveraged spot |
| Linear cross | SWAP/FUTURES with eligible account mode and net/long-short | USD-M futures single collateral, one-way/hedge | Per-instrument orders, account funding, tier/risk/price basis |
| Isolated derivatives | Isolated position/margin scope by supported product/mode | Isolated margin wallet by applicable symbol/position | No unapproved cross-equity subsidy; add/reduce margin as events |
| Inverse | Coin-settled fixed-face futures/perp | COIN-M profile | Native coin margin and PnL; settlement and contract count |
| Multi-currency | Multi-currency margin | Multi-Assets Mode (not same as unified PM) | Eligibility, conversion, liabilities, collateral discounts, resource dimensions |
| PM | Risk-unit grouping and spot-in-use, derivatives+borrowing margin | Portfolio Margin, PM Pro/SPAN only with correct product/account profile | Scenario tables and official reference receipts, not generic netting |
| Options | Premium/settlement/short margin, quote convention, expiry | Options venue/account-specific | European/lifecycle where supported; no inherited linear margin shortcut |
| Native complex channel | OCO/attached algos, chase, Nitro/RFQ where applicable | Algo, spot order lists, batch/other product-specific | Never infer native atomicity from batch or local OCO |

`acctLv`, `tdMode`, `posMode`, `posSide`, `reduceOnly`, `ordType`, algo fields belong to adapter mapping, not universal core enums. In OKX derivatives net/long-short, validate applicable side/open-close semantics. PM and options cannot inherit isolated/net mode combinations by default. Binance `positionSide` and `reduceOnly` applicability differs between one-way and hedge; `closePosition` is a separate close-all instruction. Freeze native schemas for exact release profile, not approximate enum names. Jurisdiction, account tier and instrument availability can differ even on same venue.

## 4.2 Four time-policy modes

- `historical_as_of`: effective policy plus historically available metadata; no latest-only fills. Rule effective vs when known are independent. If exact rollout/account application unknown, split uncertain interval or reject/declared scenario. 
- `current_policy_counterfactual`: apply a pinned current rule profile to historical market paths intentionally; strategy still sees only historical available observations except explicit policy assumption. No historical exact label.
- `generic_research`: explicit mathematical assumptions and profile, no venue claim.
- `legacy_reproduction`: preserve prior semantics for comparability, including documented limitations; cannot be promoted as feasible live simulation without conformance.

OKX one-way cross margin changed during 2024-10-31 to 2024-11-08 rollout [O04]; Binance announced shared USD-M/COIN-M position-mode transition on 2026-06-15 [B04]. OKX còn công bố đổi cross hedge IMR/MMR từ cộng hai phía sang phía lớn hơn cho Futures/Multi-currency accounts, rollout 22/09–16/10/2026; isolated không thuộc thay đổi này [O11]. Profile phải giữ pre/post và account-effective time; trong rollout chưa biết account activation thì historical-exact là unknown, còn current-policy counterfactual được chọn có nhãn. A date alone does not pin actual account enrollment. Version rules/tier tables and any transition operations. Rule revisions, leverage/account mode changes, collateral eligibility, cancel-on-change, position conversion, borrow/rate/quota changes are events with reason/status. Mode migration must preserve actual liabilities and cost basis except explicit documented operations. No strategy can change mode silently in a trial.

## 4.3 Policy data schema and priority

```yaml
profile_id: okx_linear_cross_net_demo_example
schema_revision: 1
scope: EXAMPLE_NOT_CERTIFIED
policy_mode: current_policy_counterfactual
account_mode: source_bound
position_mode: net
margin_currency: USDT
instrument_definition_ref: fixture_linear_v1
rule_refs: [O01, O04, O05]
effective_from: null
known_at: null
required_inputs: [mark, price_rules, leverage, fee_schedule, position_tiers]
order_admission: source_bound
trigger_reservation: by_order_family
funding: event_schedule_ref
risk_action: profile_ref
missing_required: BLOCKED_PROFILE
```

This YAML illustrates fields, not runnable configuration. Production profiles need actual identity/hash and explicit values; `null` cannot resolve exact historical rule. Precedence: hard product/venue constraints first, account permissions/config, chosen scenario, internal limits (can be stricter), then strategy sizing/intent. Config may not loosen real venue constraints and keep same certified profile. Rejected order retains source reason and normalized reason; `unsupported` is different from `insufficient_resources`. Source conflict (FAQ vs API vs announcement) → record exact scopes and dates, qualify by fixture; no guess based on generic docs. Future policy version changes invalidate affected evidence.

## 4.4 Public API/data mapping — offline receipts, not calls in evaluator

| Need | OKX documentation endpoint/channel candidate | Binance documentation candidate | Required evidence |
|---|---|---|---|
| Products/ticks/lots/multipliers/status | public instruments + instruments updates, tick bands if applicable | exchangeInfo per market; PRICE_FILTER, LOT_SIZE, MARKET_LOT_SIZE, notional/order filters | definition validity interval, quote/base/settlement units, no ticker-based guessing |
| Account state | `GET /api/v5/account/config`, `/account/balance`, `/account/positions` | USD-M `/fapi/v3/account`, `/fapi/v3/positionRisk`, account/position-mode configuration; PM API separately | actual scope, raw strings, native currencies, snapshot times; no cross-mode field alias by name |
| Margin limits / leverage | position tiers, leverage info, max-size/max-avail-size, discount rates | `/fapi/v1/leverageBracket`, symbol configuration, collateral tables | brackets, floor/cap, rate, cumulative deductions if applicable, leverage eligibility and raw account-specific coefficients |
| Borrow/interest | account liabilities, interest rates/limits, bills, borrowing policy | margin account/borrow-repay/rates, portfolio account balances | actual loan vs potential borrow; rate, schedule, capacity, accrual/repayment priority |
| Regular orders | `/api/v5/trade/order`, order history, orders channel, amend/cancel | `/fapi/v1/order`, modify/cancel, order update stream; spot separate | request/accept/actual fills, cumulative vs incremental, idempotency, cancel sources |
| Conditional | `/api/v5/trade/order-algo`, algo amend/cancel/query, algo/order channels | `/fapi/v1/algoOrder` query/cancel/create in current USD-M profile | trigger source/price, `actualSz`, child IDs, activation outcome and failure codes; no implicit execution from algo success |
| Risk compare | `/api/v5/account/position-builder`, builder graph; `/api/v5/trade/order-precheck` | account/position/bracket snapshots; appropriate PM risk APIs | read-only/approved offline fixture capture, same marks/tiers/config; distinguish hypothetical holdings from order preview |
| Market/risk clocks | trades, books, mark/index, funding/settlement/rates | aggTrade/trade, depth, bookTicker, mark price/funding, contract events | immutable sequences/gaps, distinct market roles and clock semantics |

Endpoint paths except those explicitly verified in §20 are candidate source-binding tasks: agent confirms exact current endpoint, auth, account applicability, pagination, response units, field revision and retention. Never call authenticated endpoint in WFO or core. OKX Position Builder documented Read permission and virtual holdings/assets (not arbitrary full order simulator); Order Precheck documented Trade permission and multi-currency/PM scope [O06]. Precheck is not a submitted order, but still requires explicit permission; no auto-auth, no requests in this drafting turn. Record both `inclRealPosAndEq` and simulated assets/positions. No use user credentials for data discovery. For Demo fixtures need owner scope separately, live/canary optional on explicit request.

## 4.5 V1.2 — Policy transition fixtures và long option eligibility

**Effective policy là event, không chỉ metadata lookup tại lúc mở run.** Giữ `published_at`, `known_at`, `scheduled_effective_at`, `actual_effective_at` (null nếu chưa xác minh), applicability, source/account evidence và precedence của revalidation/cancellation/settlement. Nếu chỉ có announcement, scenario use planned effective time phải mang nhãn assumption; không certify đúng historical rollout cho mọi account. Four time-policy modes §4.2 giữ nguyên. `current_policy_counterfactual` áp rules mới như counterfactual, không ngụ ý events công bố năm 2026 có thật tại năm 2020.

**OKX spot-margin Futures mode [O12].** Announcement 28/10/2026 dự kiến restriction 24/11 17:00 UTC+8 (=09:00 UTC), regular opening/increasing-order cleanup 25/11 15:00–16:00 UTC+8 (=07:00–08:00 UTC). Scope là spot margin trong Futures mode (cross/isolated), không phải cash spot hoặc perpetual/expiry/options. Exact rollout/account applicability cần chứng cứ. Preserve existing positions, debt, permitted reduction/add/remove margin; block new opening/increase; regular pending cleanup riêng với conditional orders. Strategy orders không tự xóa tại transition; when triggered/executed phải classify child opening/increase vs permitted close. Không giả định mọi regular order được cancel ngay đúng effective timestamp nếu announcement ghi window riêng; trong gap cần actual applicability/explicit scenario, không fabricate. Tạo trace trước/after transition, affected regular order cancel-effective release, dormant child fail, allowed close, interest due và repayment. No migration cashflow/forced close trừ source event. `POLICY_TRANSITION_UNRESOLVED`/profile blocker nếu thiếu ordering; current counterfactual still possible.

**OKX ordinary hedge IMR/MMR [O11, retained].** Keep pre/post vintages, rollout window và exclusion isolated từ V1.1 §4.2/6.1; revalidate resources, not retroactive fills. At constant valuations, requirement change ≠ income. Binance ordinary hedge remains distinct. Regression COR-04 tests both IM/MM, overlapping orders and isolated control (not just position-only arithmetic).

**OKX cross long options [O13].** SG announcement 27/07/2026, scheduled effective 28/07 18:00 UTC+8 (=10:00 UTC) for specified non-PM single-/multi-currency accounts. The announcement specifies premium+fee cash debit, zero position IM/MM for eligible buyer, separate long/short holdings without PM net offsets, economic value retained but excluded from liquidation calculation; ADL exception is separate. Default trade mode for eligible option buy changed when omitted, explicit isolated remains distinct. PM and simple spot unaffected by this announcement. Do not equate zero position IM with free premium or zero short-side requirement. A later regional comparison page [O14] describes different option eligibility; treat conflict as scope/version evidence to resolve, not overwrite. Explicit account/product/jurisdiction/transport profile and receipt required for exact promotion. Unsupported rows guarded, not approximate ordinary PM with zero long requirement. OMA-02/05/10 bind actual producer and tests COR-02/03; Q121 option payoff/lifecycle remains authority.

<a id="oma05"></a>
# 5. Financial account, resource ledger và sizing contracts

## 5.1 Economic value vs collateral vs liquidity

Use Q121 authoritative balance sheet; for reporting currency B, native-currency values mapped with as-of FX X_c:

\[
E^B=\sum_c X_c(A_c+C_c-D_c-I_c-P_c)+V_{deriv}^B.
\]

A owned balances (including locked subsets), C receivables/claims not already included, D principal debt, I accrued interest, P other payables; derivatives value not already booked. Native derivative settlement and option premium postings Q121. Reserve/release changes spendability, not E. Avoid using venue `totalEq` as a new balance sheet component; reconcile source-derived value, do not add twice. Assets held at separate venues/accounts cannot fund each other before authorized credit/transfer. Stablecoin FX not fixed 1 unless declared counterfactual. Haircut changes collateral, not economic PnL. Negative equity/deficit, notional and risk sensitivity are separate. Nonpositive denominators produce typed undefined metrics, preserve monetary terminal losses.

Collateral generic marginal tier function when *explicitly* applicable:

\[
C^B_{eligible}=\sum_c X_c\sum_j h_{cj}\,\max(0,\min(q_c^+,u_j)-l_j).
\]

If venue uses whole-balance or other tier convention, replace function by correct profile. Positive balance discounts never applied to debt just to improve solvency. Adjusted equity `E_adj = profile(holdings, liabilities, claims, valuations, isolated scopes, collateral rules)`, not a universal equality to collateral. Isolated equity/locked cash cannot be counted again in cross scope. Borrow/repay principal neutral to NAV at same valuation; interest accrual lowers it; actual payment after accrual does not lower twice. Potential borrowing consumes capacity when policy requires but not debt principal until actual creation. Frozen margin not cash sent to venue; `ordFroz` and IMR can overlap. Do not subtract both blindly.

### 5.1.1 V1.2 — Five equity/resource views, one balance sheet

Economic value, eligible collateral valuation, admission numerator/resources, maintenance/liquidation numerator/resources, withdrawable/transferable quantity are distinct projections. Define `E_econ`, `E_collateral`, `E_admit`, `E_liq`, `withdrawable[currency,scope]` as **logical** names; source-bind actual field semantics and units. A projection can be vector, per-position/partition or account-level, not necessarily one scalar. Raw venue `adjEq`/`availEq`/`imr` etc remain reported fields with applicability, not aliases by name. Each output lists included/excluded components, reason and price/time policy. No duplicate financial balances. Denominator of risk ratio includes applicable costs once per profile, distinguish estimated reserve from actual charge. `H_liq=E_liq−R_liq` where R is total maintenance threshold including applicable liquidation charges exactly once. Ratio only when denominator valid and positive; zero requirement, deficit and missing data have explicit statuses. Never use economic NAV in a maintenance predicate unless profile says they coincide.

Synthetic diagnostic: economic equity 1000 includes 600 of option value excluded by selected risk-numerator fixture. E_liq400, R_liq500 → headroom−100 and ratio0.8, not +500/2.0 from economic NAV. This is a toy contract, not assertion of universal OKX formula. In premium fixture cash1000, buy long at premium100, fee2 and mark100 → cash898, option value100, NAV998; do not subtract premium a second time. Eligible non-PM long position IM/MM zero only under qualified profile [O13]; cash resources must still pass. Short option obligations and liquidation/admission risk calculated separately; PM offsets only with actual qualifying profile. Mark/expiry/payment/ADL treatment follows Q121; option ownership never removed solely because excluded from risk numerator. COR-02/08 and SDK-10 report metadata.

## 5.2 Resource vector and accounting semantics

| Resource | Unit/scope | Authority and treatment |
|---|---|---|
| Owned/frozen/free cash | currency, physical account/subaccount | Exact quantities; free is constrained subset, negative/shortfall not clamped to valid state |
| Owned/reserved inventory | asset, position/spot scope | Quantity commitments for sells/closes, exclude already reserved amount |
| Position IMR/order-inclusive IMR/MMR | margin native or reporting currency, venue risk scope | Derived requirements; not owned assets; same calculator in preview and commit |
| Potential/actual borrow | currency, debt/credit scope | Potential quota reservation vs actual principal and accrual |
| Order loss/estimated fee | currency, admission scope | Requirement only until economic event; actual fee/cost booked once |
| Internal budget/slot | book/campaign/risk unit | Internal restriction, not extra physical cash or mandatory exchange lock |
| Pending transfer/settlement | currency, source/destination/time | Nonspendable until eligible; claims and FX explicit |
| Position/quantity caps | instrument, side, physical or internal scope | Exact lot/count; may limit even if margin enough |

Maintain raw venue snapshots (`reported`) separate from calculated model and difference. Source field metadata includes unit, aggregation level and applicability, status `VALID`, `MISSING`, `NOT_APPLICABLE`, `STALE`, `TRUNCATED`, `ESTIMATED`, `CONFLICT`. Empty strings/null not zero. Example OKX account-level `adjEq`, `availEq`, `ordFroz`, `imr`, `mmr`, `borrowFroz`; currency-level `availBal`, `frozenBal`, `ordFrozen`, `liab`, `interest`; position-level `availPos`, `upl`, `markPx`, `margin`/`imr` where applicable [O06]. Preserve scope and raw values. `availEq` is not universal spendable currency, and venue aggregate IMR not sum of independently recomputed per-order max. `free_margin` is named derived output with profile/equation; not universal `E - imr - mmr - ordFroz`. MMR is maintenance threshold, not additional cash lock by default.

### 5.2.1 Spot execution, auto-borrow and currency-specific admission

Spot BUY with base quantity 2 and limit 100 quote/base: if fee reserve is 1 quote, required quote cash in this simplified fully funded case is 201; if actual fee is .002 base deducted from proceeds, quote cost is 200, net received base is 1.998. These are alternative fee profiles, not two fees. A subsequent SELL or triangle leg can spend only actual available net base and must round on its own lot lattice. Spot SELL holds base inventory, not derivative IM. Quote-budget market buy must use the supported venue quantity convention, price protection and fee treatment; never generate infinite base via an assumed last-price fill. Exact fee-token eligibility/rebate, order minimum, maximum price/qty and market lot constraints belong to policy. Partial execution retains only applicable leaves reservation; actual costs and net output reconciled once.

OKX multi-currency cross documentation [O09] distinguishes currency available equity for applicable cross derivatives/option sell and available balance for applicable spot/isolated/option-buy requests. Implement field selection by operation and account tuple. Auto-borrow and non-auto-borrow have different admission behavior; potential borrowing from order requirements can consume credit limits and require margin even before any actual loan. Non-auto-borrow is not proof that passive liabilities from settled losses/fees cannot occur. Model interest-free limits, actual accrual, collateral and forced repayment from the qualified profile. Example synthetic, not venue receipt: a currency requirement of 120k versus eligible same-currency resources 110k has shortfall 10k; if a separately qualified borrowing rule allows that shortfall at 5x borrow leverage, the illustrative incremental borrowing IM is 2k, before other constraints. It does **not** create 10k actual principal while order is pending. Existing liabilities, quota and currency availability must be checked separately. No borrow if explicitly prohibited by the applicable policy. This is a resource-ledger fixture to extend RES-03/06, not an assumption of universal OKX loan leverage. Test the same proposal in auto/non-auto environments, cancellation of potential borrow, actual fill creating debt, settled loss creating eligible passive liability and later repayment. Report exact profile or unavailable rather than guess venue defaults.

## 5.3 Sizing and leverage (avoid multiplier confusion)

Sizing basis and capacity separate. Supported sizing contracts fixed units, fixed quote notional, equity fraction, target position, risk budget. User policy: in equity-fraction sizing `N_requested = E_sizing * f`, not automatically `* L`; E=20k, f=.5 ->10k, f=2.5 ->50k. Leverage controls admission/requirements and maximum eligible size, not hidden multiplier. If a legacy sizing contract explicitly uses another convention preserve with named version and migration; no silent semantic flip. Distinguish allocation already applied vs strategy entry scale; `allocation=.5` and `entry_scale=.5` may intentionally produce .25, but do not multiply duplicate fraction. Profile defines unit conversion and lattice feasibility.

For linear quote notional N at decision price P_d, contract multiplier m_base, lot step s (contract count), `q=floor_lattice(N/(P_d*m_base),s)` with side/constraint rules. Requested fixed quote amount vs fixed contract quantity differ when price moves. Record reference price, quantity type, sizing snapshot and eventual order/actual fill quantity. For inverse contract face F_quote per contract, quote-face notional = |q|F_quote, native margin depends on reciprocal P; do not divide by P twice. Dynamic Grid fixed $25k/leg means fixed requested notional at specified valuation, actual fills vary with price/lot. Recompute sizing only at registered decision/activation, not post-hoc to match fills.

Leverage change preview includes new positions/open orders/isolated collateral constraints, tiers and notional limits; insufficient resource -> reject or explicit policy action. Account leverage per currency/product/side according to venue, never global 5x for every position. Add/withdraw margin as internal transfer of collateral, no PnL except fee/conversion. Auto-topup requires registered consent/capacity; no rescue with unrelated assets. Position mode change may be forbidden with existing positions/orders; account mutation is explicit profile event, not reset.

<a id="oma06"></a>
# 6. Cross/isolated margin, order loss, tiers và buying power

## 6.1 Basic linear and inverse futures

Under a qualified ordinary futures profile (not PM), signed contract count n, base multiplier m, mark P, leverage L:

\[
N_{linear}=|n|mP,\quad IM_{pos}=N_{linear}/L.
\]

Inverse face F (incl multiplier as defined), native coin notional `|n|F/P`, native IM = that / L. Mark-to-market derivative PnL per Q121: linear `n*m*(P-P_entry)`, inverse `n*F*(1/P_entry-1/P)`. Convert native currency to reporting currency only once. Cross IM fluctuates with mark in the ordinary OKX rule; isolated allocation calculated on entry-price basis under the documented ordinary rule [O01]. Do not assume all isolated margin fields equal current notional/L; initial allocation, added margin, booked PnL and fee rule separate.

For net mode, Q is signed position notional, B/S nonnegative included working BUY/SELL notionals in compatible native currency and per-profile price basis. Published OKX cross net rule after 2024 rollout [O01,O04]:

\[
IM_{total}=\max(Q+B,-Q+S)/L.
\]

For Binance ordinary futures one-way documentation [B01]:

\[
IM_{total}=\max(|Q+B|,|Q-S|)/L.
\]

For nonnegative B,S and same basis these expressions equal, since interval endpoints are Q−S and Q+B. Price bases matter: Binance docs give mark for position, limit price for order; for OKX use exact applicable order value definition and fixtures, not blindly Binance basis. Reduce-only/close orders, fee/OL and tier constraints must resolve through policy; not all pending quantities enter B/S in same way.

**Hedge-mode difference is material and time-scoped:** Trong applicable post-update 2026 profile [O11], OKX ordinary futures guide [O01] expresses cross requirement via max of long-side exposure and short-side exposure including open-increasing orders. Binance ordinary futures guide [B01] sums its long-side and short-side requirements (computed within each positionSide using corresponding endpoint max magnitudes). Do not share hedge-mode aggregation, do not treat virtual hedge books as venue physical positions. Example two 50k position sides, no orders, 5x -> simplified documented OKX 10k vs Binance 20k under those exact ordinary rule assumptions and the post-update OKX profile; not PM, not universal historical behavior and not an account quote. Pre/post fixtures must also test MMR and included opening-order sides, using each applicable side rate/leverage rather than forcing identical rates. Explicit fixture required at native tuple.

## 6.2 Order loss / margin admission

For ordinary linear futures with base equivalent q>0 and mark P_m, proposed limit P_o:

\[
OL_{buy}=q\max(P_o-P_m,0),\quad OL_{sell}=q\max(P_m-P_o,0).
\]

Inverse face F_total>0 (coin margin):

\[
OL_{buy}=F_{total}\max(1/P_m-1/P_o,0),\quad
OL_{sell}=F_{total}\max(1/P_o-1/P_m,0).
\]

These are ordinary OKX adverse order price terms [O01]. Market uses estimated execution price according to policy; estimate source, max-price protection and stale/missing behavior recorded. Binance docs separately specify open loss and applicable margin checks [B01]. Order loss not realized loss on admission. It prevents reserving too little for potential mark-to-fill difference; fill posts actual economic effect. Admission uses profile's full before/after resource state, not always `delta IM + sum OL + fee` because some are already included. Generic risk-increasing admission example only: with all other requirements separate, `admissible iff E_adj - IM_total_new - fee_reserve - OL_reserve - buffer >=0` and native currency/quotas/caps all feasible. No clamp to zero then claim pass.

## 6.3 Maintenance and tiers

`MMR = profile(positions, eligible orders, tiers, debt, pricing, charges)`, may be position or account based. Keep both absolute requirement and ratio with units. For tiered piecewise-linear schedule with cumulative deduction, M(N)=N*r_k-d_k where defined by venue; do not apply this to every tier table. Example synthetic thresholds: first 50k @0.5%, higher tier @1%, deduction 250; at N=50k M=250, at 70k M=450. Account-specific leverage bracket `notionalCoef`, cap/floor, `maintMarginRatio`, `cum` as returned by Binance [B03] need version and interpretation; do not extrapolate example values. OKX position tiers and borrowing tiers separate. At boundaries test just below/at/above and rule inclusion convention; on price/quantity change recompute; never divide MMR by leverage unless applicable rule explicitly does. Position IM vs initial rate vs maintenance rate cannot be swapped. Trade fee, close/liquidation fee estimate vs actual postings separate; avoid double counting denominator components already included by venue.

Simplified single linear isolated position, no other resources/flows, positive units q, entry P0, cash margin M0, maintenance rate m and estimated liquidation fee rate f: for long `M0+q(P−P0)=(m+f)qP` -> `P_liq=(qP0−M0)/(q(1−m−f))`; short `M0+q(P0−P)=(m+f)qP` -> `(qP0+M0)/(q(1+m+f))`. Only valid constant tier and rates, no order effects, no interest, no changing account state, positive price and valid denominator. If threshold outside domain, return no valid root. Mark threshold estimate not realized fill price. Cross portfolio needs scenario/path root with explicit shock axis, not scalar per-instrument liquidation price.

## 6.4 Position-side and close capacity

For physical long position q_L, other outstanding executable close commitments c, `uncommitted_close=max(0,q_L−c)` is an **admission/reservation quantity** only for simple same-side non-mutually-exclusive closes. It is not a position already consumed by those pending orders. Mutually exclusive reservations require a proven profile guarantee. Actual close/open split at each fill uses the physical position immediately before that chronological fill; a normal non-RO sell can reverse only its then-current excess under an allowed net policy. `reduce_only` cannot increase/reverse the specified physical position according to its qualified venue rule.

Ví dụ actual long10, old pending sell8, new sell5: admission có 2 units chưa cam kết và phải xét trạng thái reachable có short3. Nhưng nếu new5 fill trước, nó close5 → long5; old8 fill sau mới close5/open short3. Nếu old8 trước, long2; new5 sau mới close2/open short3. Giá fill khác nhau làm realized PnL/cost basis theo order khác nhau. Không pre-apply pending8 để ghi ngay new5 là close2/open3. Với RO, assert clipping/reject/cancel theo profile và không reverse; với native shared net position, RO không tạo quyền sở hữu inventory riêng cho alpha (§11.1). Venue may cancel/resize older reduce-only orders based on priority or reject; model exact tuple. Hedge mode separate long and short IDs; side is not the same as position side. A risk-reducing position action can raise portfolio-level IMR/MMR (removing hedge). No blanket margin exemption for reduce-only. Cash spot disposal must cover inventory and costs; short spot requires actual borrow, not negative balance unlimited credit.

## 6.5 Explicit risk-action semantics at mark changes

Already accepted GTC should not be silently rejected just because a subsequent mark changes. The authoritative policy may restrict, cancel, resize or leave working orders; actual valid fills apply once. If after fill account breaches, execute risk actions, not remove filled record. Pending order margin release timing is cancel-effective not ack, unless venue profile has separate authoritative resource release event. Mark/FX change invalidates reservations even without position changes; newly published profile/rate/tier changes likewise. Preview/commit uses updated snapshot; priority and risk state changes are events.

<a id="oma07"></a>
# 7. Portfolio Margin, risk units và reachable risk

## 7.1 Three distinct risk lanes

1. Generic gross cross/isolated requirement: simple, explicit finance contract; not PM.
2. Joint scenario approximation: stress full eligible portfolio, collateral, costs and liabilities, with declared scenarios and approximations; not OKX exact.
3. Versioned venue PM: implement the applicable official profile including grouping, scenarios, borrowing and min charges; certify via independent fixture.

Risk unit membership comes from economic underlying and venue eligibility, not estimated correlation or ticker prefix. Q121 Delta authority values owned assets, debt, receipt claims and derivatives in common factors/numeraire; haircut is not delta. Option Greeks local approximations not substitute for finite scenario repricing. Same underlying risk unit does not mean all settlement currencies interchangeable; stablecoin-depeg and liquidity still relevant. Separate cross/isolated partitions, subaccounts, account/venue. A virtual hedge across legal scopes cannot reduce venue requirement.

## 7.2 OKX Risk Unit Merge: documented skeleton and qualification

Reference [O03] describes spot/perp/expiry/options aggregation under eligible underlying, spot-in-use and MR1–MR9. Implement using profile functions, not fixed offsets. Spot-in-use quantity (common base unit) conditional on eligible spot equity s and derivatives delta d, user cap T:

\[
z=\begin{cases}\min(s,|d|,T),&s>0,d<0\\-\min(|s|,d,T),&s<0,d>0\\0,&otherwise.\end{cases}
\]

Source wording and exact eligibility/quantity unit must be checked on Position Builder receipts. No treating BETH as ETH by symbol; receipt ratio/debt exposure and spot-in-use eligibility are separate. Spot in use cannot be spent twice or counted as an extra asset; collateral and offsets may coexist under venue policy but no duplication within calculation. Test positive/negative spot, no eligible hedge, user cap, derivative-only mode, quote currency mismatch and change on fill.

For risk snapshot k define joint scenario loss `L_{u,s}(k)=V_u(k)−V_u(shock_s(k))`, reporting currency and payoff conventions pinned. For each portfolio variant calculate risk components; documented risk combination [O03] can be expressed:

\[
D(k)=\max\{\max(MR_1,MR_2,MR_6)+MR_3+MR_4+MR_5+MR_9,MR_7\}.
\]

| Component | Required inputs/logic | Minimal independent evidence |
|---|---|---|
| MR1 spot shock | profile price/IV grid, full joint repricing (documented 7×3 at cited snapshot), options surface/curve/expiry | same-tape opposite linear hedge cancels price exposure in ideal fixture; add basis/IV/FX shocks separately |
| MR2 theta | option revaluation across specified horizon (published 24h in snapshot) | same underlying/IV, time advances; expiry behavior explicit |
| MR3 vega term structure | expiry buckets, vol-shock relation | calendar options with net delta small but tenor risk |
| MR4 basis | eligible expiry/spot/perp groups, delta in correct units, profile basis stress | equal opposing perps vs differing maturities, nonzero basis risk |
| MR5 rates | pricing curve and prescribed curve shocks | deterministic curve repricing fixture; not margin borrow interest |
| MR6 extreme | profile extreme moves and aggregation | nonlinear option payoff stress, futures-only relationship if specified |
| MR7 minimum charge | raw trading/liq/slippage minimum, tiers/scaling and option caps | nonzero floor even offset; no duplicate actual fee posting |
| MR8 borrowing | potential/actual liabilities, relevant currency tier/borrow leverage | debt and fees/isolated usage create requirements; no assumed unlimited loans |
| MR9 depeg | settlement/spot/quote FX and stablecoin shock | cross-settlement hedge leaves FX risk |

The source has current parameters and explanatory examples; do NOT freeze them as universal constants (even within the page, examples may use older shock levels). Store raw tables with effective version and applicability; exact repricing, min charge and scaling/tier formulas require profile evidence. If only linear family and no options risk, qualify that tuple, not whole PM. Unknown private constraints/parameters => `PROFILE_INCOMPLETE` / declared approximation. Never replace MR fields with constant haircut.

Outer aggregation must also be modeled. In the published structure, derivatives-only/offset variants consider actual positions, positive-delta working-order side and negative-delta working-order side, with appropriate Liquid Marketplace orders, then compare with spot-order-inclusive variants under eligible offset conditions. Use max across prescribed cases, min between applicable derivative-margin variants and sum per risk unit in required currency. Source [O03] describes this structure but exact composition/netting and threshold ordering must be qualified via actual fixtures; labels D1/D2 are logical, not new universal formulas. `MMR=ΣD_u+MR8_MM`, `IMR=1.3*ΣD_u+MR8_IM` under this documented profile; **not** `IMR=1.3*total MMR` when MR8 differs. Example synthetic D=200, borrowing MMR=30, borrowing IMR=60 => MMR230, IMR320, not 299. Requirement components are money, not ratios. `mgnRatio` uses applicable numerator and denominator incl charges if separately specified. Don't subtract liquidation fee again when venue field already includes it.

## 7.3 Actual, projected, venue-order-inclusive, reachable

Four outputs have distinct meaning:

- `actual_risk`: positions/claims/debt actually committed now.
- `venue_order_inclusive_requirement`: account profile rule considering orders; not a promise of future fill.
- `target_projected_risk`: if planned orders completely fill under a specified scenario.
- `reachable_risk_envelope`: worst or bounded metric over feasible intermediate states, including cancels in flight, stale/unknown orders, partials, conditional activation and funding.

Let feasible states R(A,O;h) follow execution graph, lot constraints, account availability, event paths and horizon h. `RiskBound=max_{A'∈R}Risk(A')` exact only for fully enumerated small tapes. For larger plans use analytical bounds, branch-and-bound, registered scenarios or conservative caps; report exact/upper/lower/unknown bound, method and assumptions. No claiming sampled worst equals true worst. Conservative bound may reject otherwise feasible order (separate internal constraint). No using worst independent wick as observed liquidation. Venue IM may be smaller than internal bound; do not sum as two physical debits. Pending hedge not actual delta. Profile-native matched ratio restricts reachable states only for committed atomic fills, not parent remainder. Client-side cancellation graph cannot exclude already eligible fills.

## 7.4 Multi-currency and cash stress

Risk snapshots contain FX basis/age, collateral/haircut tier, debt principal/accrual, per-currency spendable, upcoming payable schedule, available borrow and potential loan reservations. Economic NAV positive does not guarantee currency liquidity. Scenario e.g. 100 units eligible asset valued 10, haircut .8→.5 -> collateral 800→500, NAV remains 1000 before price/other change; margin health may breach. Currency shortage can lead to forced conversion/repay independent of mark. No spending in-transit claim or doubling spot collateral across books. Explicit stress shock path and timing. User can compare portfolios via same approved margin profile and same valuations, not default SPAN16 or net-notional risk.

## 7.5 V1.2 — Risk numerator, option-side and mode transitions

Bind risk evaluation to qualified numerator and requirement from §5.1.1. For eligible non-PM long option [O13] the independent premium/fee debit and position-value posting must pass same financial authority as any other order. Verify separation from short positions and no inadvertent PM netting. For PM, use actual scenario revaluation, no inheritance of non-PM IM/MM=0. In account mode transition, block unsupported outstanding state rather than force-liquidate or fabricate transfers; only explicitly allowed conversion/settlement events mutate ledger and reservations. Test accepted and rejected transitions and rule-only recalculation: NAV unchanged at constant prices and without new postings, resource constraints may change immediately when profile effective. Preserve outstanding orders/conditional commitments until actual venue-defined action/effect. Keep admission and risk projections as derivatives of one committed state, not independent balances.

<a id="oma08"></a>
# 8. Order admission — lock, release và transaction semantics

## 8.1 Admission function and resource feasibility

`R_phi(A,O,K)` computes full profile requirements for account state A, working orders O and other actual eligible commitments K. New proposal o -> `R_after=R_phi(A,O∪{o},K')`. Increment per dimension `ΔR=R_after-R_before` for diagnostics; **risk-increasing admission uses full after-state plus scope-specific constraints**, not a scalar delta alone. Predicate còn phụ thuộc action class; không yêu cầu mọi cancel/recovery step phải làm account lập tức hoàn toàn solvent. Requirements may decrease on a valid replace/risk-reducing action only according to profile, cannot mint resources. Use actual physical account for order; no fallback to other account. Internal risk/budget checked separately. Evaluate matching-side price bounds, product status, tick/lot/min/max quote notional, maximum open order counts, throttle window, self-trade policy, side/leverage caps, reduce/close capacity, borrow quotas and availability, positive/finite where product requires. Zero/missing distinct. No clipping to make invalid order valid unless exact policy resize/quantize defined and reported.

### 8.1.1 Action-aware feasibility và degraded risk data

| Action class | Predicate và điều phải giữ |
|---|---|
| New/increasing exposure; amend tăng/đổi commitment | Đủ applicable resources, data, permissions và risk caps trên full after-state; không chỉ delta |
| Cancel/release | Cho phép theo lifecycle/profile ngay cả khi chỉ cải thiện một phần deficit; không phát sinh free cash trước cancel-effective |
| Add collateral/repay | Kiểm nguồn vốn, currency, debt và transfer authority; không biến principal thành PnL |
| Close/reduce/hedge | Theo profile và actual risk effect; không blanket-exempt mọi RO vì đóng hedge có thể tăng PM risk |
| Liquidation/forced repayment | Planner và action-specific constraints; partial recovery vẫn commit nếu hợp lệ, đánh giá tiếp trạng thái còn lại |
| Recorded fill/fee/carry/correction | Áp dụng actual financial fact một lần và báo divergence; không xóa vì modeled precheck fail |

Fixture: FM −100, cancel-effective nhả80 → FM −20. Nếu profile cho hủy, bước này phải commit; cancel tiếp nhả30 → FM10. Điều kiện `after FM>=0` đặt lên cancel đầu sẽ làm deadlock. Tương tự partial liquidation có thể cải thiện mà chưa phục hồi; iteration có bound và trạng thái stall/outstanding, không tự fabricate phần còn lại.

Thiếu/stale mark có thể block new risk và khiến safety claim unavailable. Engine vẫn phải xử lý cancellation, received fills, reconciliation và các nghĩa vụ tài chính đủ dữ liệu theo declared degraded-state contract; không đứng im toàn bộ hoặc invent mark/liquidation. Trường hợp fee/carry cũng thiếu rate/basis phải giữ obligation và trạng thái unknown, không tự ghi zero. `preview.feasible` dưới đây là predicate đã chọn theo action, không một universal solvency boolean.

```python
# Conceptual, not a QuantBT import or implemented API.
def admit(proposal, account_snapshot, policy, market, book_view):
    normalized = normalize_and_validate(proposal, policy)
    action_rule = policy.admission_rule(normalized.action_class)
    preview = preview_resources(normalized, account_snapshot, policy, market, book_view)
    if not action_rule.allows(preview):
        return rejection(preview.reason_codes, preview.before, preview.after)
    # Commit must check the same versions or recompute on authoritative state.
    return commit_if_current(preview)
```

Preview and commit use same evaluator and normalization. If a batch has no atomic guarantee, process each proposal with actual resulting state and explicit deterministic arbitration. No evaluating each against the same original free balance and committing all. Batch may return partial successes. Atomic simulation profile pre-validates all constraints/liquidity within shared journal before commit; do not call this venue atomic order unless specific native evidence. Concurrency under one account serialized or optimistic validation of version plus lock, no read-compute-write race.

## 8.2 Reservation lifecycle (normative generic state table)

| Event | Executable state | Resource mutation | Negative case |
|---|---|---|---|
| Intent created | none | optional internal commitment only | no position or exchange margin |
| Conditional accepted | dormant | profile-specific registration hold or none; internal slot rule separate | no fictitious book priority |
| Send regular/child | in-flight | internal commitment/reserved slot; venue hold only at effective policy boundary | timeout unknown, don't reuse budget prematurely |
| Admission accepted | working or crossing | authoritative after-state requirement; currency/qty reservation | never place order before funding gate except explicit recorded fact |
| Admission rejected | terminal for proposal | release proposal's provisional internal commitment; no booked fee/fill | old order unaffected unless amend policy says otherwise |
| Partial fill | partial working | actual postings; recompute position + working leaves | no full old hold + new position double count |
| Full fill | terminal | actual postings; release unused order commitment; risk remains on position | task can remain incomplete for other legs |
| Cancel request/ack | pending cancel overlay | keep effective requirement and reachable fills | ack != canceled |
| Cancel effective/expiry | terminal | release only unfilled eligible remainder | late reports for earlier fill still reconcile |
| Amend requested | old revision remains | provisional internal resources for potential increase, venue requirements per profile | no free cancel/replace before effective |
| Amend effective | new revision | recompute from actual filled quantity and current market | reject/resize if new total below filled according to rule; no negative leaves |
| Amend failure | original/canceled per profile | restore or recompute real remaining state | don't erase fills during pending amend |
| Correction/bust | append revision | compensation/restatement under Q121, preserve as-known decisions | no duplicate execution ID applied twice |

Do not force one enum to represent order status + pending command + parent/conditional + knowledge state. `UNKNOWN` is client knowledge, not necessarily venue terminal. Status should distinguish requested/accepted/triggered/working/partial/filled/canceled/expired/rejected + pending command/revision. Total accepted size and leaves by revision; for old total size 100 and fills 40, total amend to 80 leaves40; remaining-size amend to80 means total120 only if contract defines. Source cumulative fills 40→55 -> delta15 not 55. Dedupe theo canonical execution identity có native account/order scope; command/revision aliases map về cùng actual execution. Repeated reports của cùng fill vẫn chỉ post một lần kể cả khác request revision. Không dùng clOrdId đơn lẻ xuyên lịch sử; native ID reuse sau terminal phải map về đúng order identity [O05]. After cancel effective no new venue fill under simple model; late delivery of fill that happened earlier valid. Reported facts that contradict local modeled chronology cause discrepancy, never silent deletion.

## 8.3 Golden trace: reservation conservation and fee/order-loss separation

Assume E20,000 USDT, linear same-direction, constant price/notional, L5, zero fees/OL/buffer, independent two $25k GTC orders. This is synthetic arithmetic, not full venue fixture.

| Step | Position notional | Working leaves notional | Position IM | Order increment IM | Total IM | Free |
|---|---:|---:|---:|---:|---:|---:|
| Initial | 0 | 0 | 0 | 0 | 0 | 20,000 |
| Accept A,B | 0 | 50,000 | 0 | 10,000 | 10,000 | 10,000 |
| A fill 40% | 10,000 | 40,000 | 2,000 | 8,000 | 10,000 | 10,000 |
| Cancel A requested | 10,000 | 40,000 | 2,000 | 8,000 | 10,000 | 10,000 |
| Cancel A effective | 10,000 | 25,000 | 2,000 | 5,000 | 7,000 | 13,000 |
| B filled | 35,000 | 0 | 7,000 | 0 | 7,000 | 13,000 |

E remains20k under assumptions. If fee 10 at fill, E19,990; order fee reserve is not fee posting. In nonlinear PM derive incremental requirement from full state, not per-fill linear transfer. Example BUY q12.5 at P_limit2000 vs mark1980 -> order-loss term250; if actual fill then mark loss250 plus actual fee, release estimate, no double charge. Test inverse sign, stale mark and signed spread/zero option price domains separately.

## 8.4 Reason taxonomy and error classes

Use existing reason registry; logical categories: invalid schema/unsupported tuple, unavailable input, stale risk data, quantity/price/tick/lot/min/max, price band, mode/permission/status, insufficient native cash/inventory, collateral IM/borrow/fee/OL, leverage tier/notional, reduce-only capacity/conflict, internal budget/slot, order-count/throttle, STP, liquidity/TIF, deadline/expiry, state revision conflict, unknown/reconciliation. Each event includes stage, source reason, requested/normalized/accepted/filled quantity, resource snapshots, policy version and recoverability. Business reject is normal valid simulation outcome, not exception or deletion from candidate bank. Invalid data/unsupported route preflight not economic reject. Engine corruption/unexpected exception fails trial with evidence; no arbitrary penalty masquerading as successful score. Retry only explicit bounded policy; no implicit resubmit that changes alpha semantics.

<a id="oma09"></a>
# 9. Trigger registry, native conditional orders và emulation

## 9.1 Trigger book không phải matching book

Use one scheduler but distinct indexes: dormant conditions indexed by instrument/reference/threshold; active executable orders indexed by instrument/side/price/time; in-flight commands by arrival time; internal tasks by group/campaign. Dormant conditional cannot consume liquidity or receive queue priority. A trigger event activates an intent, not a fill or necessarily accepted child. A native registered algo is not a client-local plan: its observation clock, availability, survival during client disconnect, reservations, cancellation and reporting can differ. Logical grids may remain entirely client-side; do not label them native algos or count as venue open orders.

| Object/venue rule | Registration | Trigger and admission | Reservation/qualification |
|---|---|---|---|
| Client-local watch/conditional | validate user/internal policy and market source | on received observation, coordinate slots and send child with client/network delay | no venue reserve before send/admission; internal reserve optional, nonphysical |
| OKX standalone trigger, applicable `ordType=trigger` | API documents no asset freeze [O05] | child size may be adjusted to available balance in documented cases; confirm `actualSz`, child IDs, failure code; child subject to rule | no blanket resize or fill guarantee; require exact account/product/size fixture |
| OKX stop/TP-SL | help [O02] distinguishes one-way and hedge close (no freeze) from hedge open (freeze) | source-specific stop conditions, child type, actual restrictions, retry where documented | do not generalize standalone rule to all stop/hedge-open combinations; resolve apparent API/help scope differences |
| Binance Basic Stop / Conditional service | [B05] phân biệt Basic Stop có placement margin check và Conditional service không check lúc placement; không đồng nhất hai category | registration check, dormant physical hold và child admission là ba fields riêng; API transport [B03a] phải bind native service | freeze account/product/channel/version; FAQ UI không tự chứng minh mọi algoOrder có cùng service; regional/vintage conflict [B01/B02] vẫn phải resolve |
| Attached/OTO child | dormant until prescribed parent activation | actual parent fills and relevant completion/cancel policy | no independent claim to full requested entry size; close capacity reservation governed by profile |
| Trailing | active/start condition and watermark initialized at proper time | extrema updated only from selected observations after eligibility; child order after condition | no whole-bar hindsight; respect offset units and activation threshold |

Document all combinations in `conditional_policy_matrix.json`: native service/channel identity, registration validation, optional upfront reserve, trigger source, relation (>=/<=/touch/cross), immediate trigger policy (accept+activate/reject/hold), activation order/resize/retry, child type/price/TIF, cancel rules, failure/rearm, parent group, native count/rate limits, source refs, test IDs. A trigger engine supporting LAST does not imply MARK/INDEX; unsupported reference rejects or explicit model consent. When price crosses multiple thresholds in one observation, register deterministic eligible selection rule using only current knowledge; no choose deepest price after future candle low. Native simultaneous activation ordering may be unknown, use scenarios or evidence, never favorable fixed order advertised as exact.

## 9.2 Lifecycle state table

```mermaid
stateDiagram-v2
 [*] --> Registered: register accepted
 Registered --> Armed: activation eligibility
 Armed --> Triggered: source condition met
 Armed --> Canceled: cancellation effective
 Armed --> Expired: deadline
 Triggered --> ChildPending: spawn request
 ChildPending --> ChildRejected: failed admission
 ChildPending --> ChildLive: admission accepted
 ChildLive --> ChildLive: partial fill / amend
 ChildLive --> ChildTerminal: filled / canceled / expired
 ChildRejected --> ChildPending: explicit bounded child retry
 ChildRejected --> Armed: explicit condition rearm
 ChildRejected --> Failed: no retry
 ChildTerminal --> ChildPending: authorized continuation with remaining budget
 ChildTerminal --> [*]: task terminal criterion met
 Canceled --> [*]
 Expired --> [*]
 Failed --> [*]
```

Actual source state enums may differ; map to separate algo/task/executable IDs. ChildLive state for parent does not imply child filled. Parent algorithm may spawn several child revisions or wait after child terminal; do not conflate task and order completion. Continuation requires the profile-defined predecessor condition, remaining task eligibility/budget and reconciled fills/live/unknown commitments; terminality of one child alone does not terminate its parent task. Record trigger observations with timestamp/source/value, previous observation for crossing semantics, earliest valid trigger time, command send/receive, requested size, actual accepted/working/filled and unfilled remainder. A duplicate observation or retransmission of the same idempotent command does not spawn another child. An explicitly authorized retry/rearm/split may create a new child identity under the same task budget; it must account for actual fills and live/unknown leaves of all previous children. If armed cancellation races trigger, effect order determines outcome; canceling algo after child spawned does not automatically cancel working child absent documented linkage. A retry creates bounded attempt/revision under its task; no repeated unlimited market orders. Exactly-once effect is keyed by activation/attempt/execution, not a universal one-child-per-algo rule. Timeout UNKNOWN is not rejection or zero remaining quantity: reconcile existing children before retry unless the qualified native contract explicitly guarantees deduplication. Minute/chunk boundaries never reset task fills, live leaves or retry budgets. Native API field `effective` on algo not proof of completed trade; follow child/fill reports. Explicit handling of pause/resume, market status, expiry, disconnect, stale reference and missing data.

## 9.3 Three price meanings and latency

`triggerPx` condition vs `orderPx` constraint vs realized `fillPx`. Example tape (synthetic): at t0 best ask2010; t1 mark/last hits2000; t2 market ask1995; child reaches t3 ask2005, BUY LIMIT2000. Trong fixture này requested và accepted limit đều2000, không có native transformation. No execution at t1/t2 by child; if current ask>2000 it rests, never pays more than limit. A pre-existing eligible resting GTC may have filled earlier if trade/queue/liquidity allowed. If child arrives at t2 while ask1995 still available, it can take liquidity <=2000; maker/taker from actual match role, not name `limit`. If last/mark/index diverge, condition source decides release only, executable book determines fill. Market child has price-protection/partial rules, not guaranteed fill. Pre-trigger distance may send early to gain book presence but starts reservation then; treat as different strategy execution policy. Include venue native latency, client event receive/send, queue processing and feedback separately; no assumption native trigger instantaneous, no artificial network delay if explicit zero-latency model.

### 9.3.1 Requested child, native normalization và bounded retries

Giữ bất biến lịch sử request: `requested_trigger`, `requested_child_px/qty`, `normalized_child_px/qty`, `accepted_executable_px/qty/revision`, `actual_fill_px/qty`, normalization reason/profile/source. Giá limit dùng để kiểm actual fill là **accepted executable limit**; deviation khỏi intent ban đầu phải thấy được trong report. Normalization chỉ hợp lệ nếu native tuple được xác nhận hoặc synthetic policy được chọn rõ; regular GTC không tự được clamp/chuyển market.

OKX help mô tả một số activation-time price/size adjustments, retry của market children và split stop-market theo điều kiện [O02]. Exact formula, side, limit, timeout và applicability phải có fixture; lời mô tả chung không đủ để tự chọn mức giá thuận lợi. Đây là rule của từng native family, không là default mọi trigger.

Task accounting phải dùng cumulative fills và live/unknown leaves để tính child budget. Retransmission cùng revision → idempotent; retry thực → new child ID nhưng cùng task/slot; split tuần tự chỉ phát child tiếp theo khi predecessor đạt điều kiện của profile. Partial rồi timeout vẫn giữ fills, residual và debt/resources. Test regular-limit reject đối chiếu native-adjusted child; retry sau partial không lặp quantity đã fill; split child không nhân vốn hoặc protection. Trigger event và từng executable child có causal keys riêng kể cả ở cùng phút.

<a id="oma10"></a>
# 10. Matching environment: orderbook, liquidity, queue, TIF

## 10.1 Reuse Q121 matcher, not a second OMA engine

Maintain immutable external replay tape plus scenario-local simulated order arena and liquidity consumption overlay. Match eligibility requires accepted, book-eligible, market status, side and order revision. Distinguish depth snapshot vs delta vs trade evidence, sequence and reset, trade aggressor and book sides. Duplicated update is idempotent; replenishment declared for absolute size change/delta and new source sequence. Do not consume same trade print twice across orders/alpha; do not count a book decrement and trade as two independent opportunities when correlated. Recorded public liquidity doesn't include our counterfactual market impact; if impact modeled, disclose beyond tape, no second spread/slippage fee already embedded in fill price. Same observed data shared immutable across scenarios, no shared mutable queue depletion across candidate runs.

| Order policy | Matching and resource semantics |
|---|---|
| Market | precheck estimated cost, execute accessible levels within protection, venue-specific partial/cancel/reject; no infinite fill from truncated book |
| Limit GTC | accepted executable order holds resources; crossing fills at eligible levels/price improvement according to profile; rest unfilled leaves with actual priority |
| IOC | immediate eligible matching at arrival, cancel remainder; accepted resources released for canceled remainder only at effective event |
| FOK | prove all requested eligible lots fit price/liquidity/constraints before commit; no fill, fee or depletion on failure under atomic contract |
| GTD | deadline on correct clock; expiration vs matching at same time resolved by profile; no delayed accidental fill |
| Post-only / GTX | crossing outcome reject/cancel or exact supported rule; never silently taker; subsequent valid maker fill subject queue |
| BBO references | same/opposite side k-th level; `QUEUE_5`/`OPPONENT_5`, OKX Q1/Q5 CP1/CP5 concept are price level not queue rank; bind actual supported enums/side |
| Chase/modify | resolve reference at registered event, latency and recheck, queue reset rules, max distance/deadline/attempts; explicit remainder fallback |
| Iceberg/TWAP | parent target, visible children, hidden remaining notional, separate resource policy; no overlapping duplicate parent capacity |
| STP | actual scope/account/venue and mode; cancel/expire affected sides per profile, no self-fill/fee/profit fabrication |
| Special orders | market-to-limit, price protection, auction, RPI/hidden priority only if supported tuple; no default approximation advertised native |

For buy order crossing asks p1..pk with displayed remaining depth a_j and limit p_L, `q_j=min(remaining,a_j)` when p_j<=p_L and eligible; VWAP `sum(q_j*p_j)/sum(q_j)`; each fill has price, size, role, fee, IDs. Partial fill target and cost decomposition distinct. Example asks 100×2, 101×3, 103×4; BUY LIMIT101 qty6 -> fills5, VWAP100.6, leaves1 for GTC or cancel IOC; FOK qty6 fails without consuming5. Exact quantity lattice and fee rounding rules. If book depth ends while more quantity requested, result scoped to observed depth; unknown outside is not proof of no liquidity. For maker limits, trade touch not enough to guarantee fill; queue model uses priority/volume assumptions. Without L3 cannot know exact rank/hidden/cancellations; modeled queue ahead, registered conservative/probabilistic rule with seed, calibration limits. In synthetic bar-touch baseline full fill may be explicit assumption, not venue fidelity. Market/limit estimate vs actual fees by maker/taker/currency; limit crossing with partial and resting remainder can mix roles. Do not charge implementation shortfall again as fee.

## 10.2 Amend, cancel, priority and races

Changes occur at effective venue boundary. Price modification may reset priority; quantity increase/decrease policies separately versioned. Amend total vs leaves, already-filled size, lot/minimum, expiry, and fee/OL repricing. Atomic replace if documented; otherwise old remains working until cancel effective and new admission competes for resources. Prevent old+new overcommit while both can be live. On modify rejection leave old working unless documented cancel-on-fail flag; actual fills in between always applied. Cancel all scope includes order families explicitly, does not assume cancel regular endpoint cancels algos or in-flight orders. Acknowledged transport success not lifecycle terminal. Treat lost/timeout requests `UNKNOWN` until reconcile by client order ID, native order IDs, cumulative fills and authoritative state. No blind resubmit with a new ID. Same event tape but report delivery order altered should preserve physical economics; strategy may differ if changed received knowledge (explain, don't force policy parity).

## 10.3 Price protection, filters, precision, throughput and market state

Venue adapter resolves price bands, market protection, min/max limit/market quantity, min notional basis, lot/tick precision, option tick bands, account/user/order/amend rate limits, order counts, TIF/GTD granularity, STP scope, instrument status and trading/session restrictions. Market order cannot invent liquidity outside price protection. `ordType`, flags and parameter compatibility are validated per profile; unsupported combos fail-fast. Use integer ticks/lots or rational lattice per Q121 numerical policy; sign/domain rules support zero option payoff/signed spread where applicable, not globally positive. API rate limits are separate client gateway constraints, no assumption equal matching latency. Rate-limit delay/reject model explicit, not automatic retry. Status transitions include halt/close-only/reducing, cancel-only, expiry/delist/maintenance; mandatory carry/settlement still occur. Own simulated orders not inserted into historical external tape as fictitious market data; optional observed own quote model documented. Synthetic feed latency/missing marks/trades quality preflight, stale rule conservative only with clear scope.

## 10.4 Bar route vs observed market route

| Clock | Source | Use |
|---|---|---|
| Strategy | completed OHLCV/feature publication | 1h grid generation, multi-TF as-of; no future close |
| Trigger | last/mark/index/quote or known client observation | condition evaluation only |
| Matching | L1/L2/L3/trades or declared synthetic path | execution/queue/price protection |
| Risk | mark/FX/collateral/volatility | IMR/MMR and risk thresholds |
| Financial | funding/interest/yield/expiry/settlement | actual entitlement and due obligations |
| Feedback | delivery clock/sequence | what strategy knows and when |

Bar route: declared OHLC path is an assumed intra-interval path, not historical ticks; do not allow decisions generated from completed bar to fill at an earlier extremum. When ambiguous ordering of entry/SL/TP changes result, test competing admissible paths/bounds and expose uncertainty. L2 route requires coherent starting snapshot, sequences and quote/trade reconciliation. Trade tick alone cannot claim observed full depth. Mark updates do not replenish executable liquidity. No multi-year L2 dependency for pure algebra or lifecycle conformance.

### 10.4.1 V1.2 — STP × FOK × transactions and time-bounded liquidity

OKX documented master/subaccount STP scope and taker-selected modes [O15]. `cancel_maker`: affected own maker canceled, taker can continue to next eligible order; `cancel_taker`: non-FOK may partially execute against external priority before STP cancel, FOK must fail if STP prevents full eligible execution; `cancel_both` incompatible with FOK. Native error/reason codes preserved (documented invalid combo code50016, verify current applicability). Don't auto-net alpha PnL through self-matches or infer scopes from shared margin. An independent risk/custody account can still be in same STP group. Native STP and optional internal attribution transfers are different operations.

Golden book fixture: buy qty5 reaches ask100 external2, own maker2 in same master group, external3 next; all price eligible. No self-fill. In ordinary non-FOK cancel-taker, prior external2 may fill then remainder canceled; in cancel-both own maker + taker remainder cancel per profile; cancel-maker skips canceled own maker and may execute full5 external. FOK+cancel-taker cannot retain external2 partial. FOK+cancel-both rejects before matching. For FOK+cancel-maker with insufficient external depth, exact maker-cancel side effects not inferred from docs: bind native evidence or guard specific combo; synthetic all-or-none profile may define full rollback of planned cancels. Test STP scope against unrelated master and independent margin accounts; release only actual canceled leaves at effective event. Reject/ack/rate-limit/lifecycle records can exist even if no economic fill. Preserve actual authorized STP side effects; no rollback of external committed cancels/fills. FOK pure preview failure must leave book/ledger/fees/consumption/reservations intact except independently permitted lifecycle outcomes. PAK-07 fault injection concerns uncommitted state, not all external order messages.

BAR1M time-bounded liquidity: minute total volume is not arrival depth. A synthetic budget is assigned to declared time/phase/side/price opportunities; sum consumption across competing orders bounded by applicable shared budget; no reset at repeat touch or new order. For market/IOC/FOK, only immediate eligible liquidity at arrival/matching microstep, not all remaining minute volume. Fixture V=100 ETH, arrival model depth3 at limit, qty10 → IOC fills3 cancels7; FOK none; later modeled depth97 cannot fill prior IOC/FOK. A GTC remainder may use later eligible liquidity. The budget is model assumption, not recoverable from total V alone; no side/aggressor/depth claim from OHLCV. A missing volume field cannot be treated as measured zero or infinite observed depth. Profile must declare units (base/quote/contracts) and no double use of volume or observed prints.

| Logical bar model | Meaning / guards |
|---|---|
| BAR_TOUCH | Explicit full-fill-on-touch legacy/research assumption, no measured fill probability/queue. If no instantaneous eligible-quantity model, do not advertise venue-exact FOK/IOC; use declared idealization or guard. |
| BAR_VOLUME_CAPPED | Shared per-phase participation budget within price limits; temporal allocation/side assumptions pinned. No re-credit volume on repeated touch. |
| BAR_SYNTHETIC_QUOTE | Synthetic spread + price levels/depth at eligible phases, crossing vs resting model, explicit queue/arrival assumptions, no observed L1/L2 claim. |

Reuse Q121 existing bar/fill model factory; these are logical recipes, not new APIs or mandatory three classes. Test price band, fees by modeled role, spread embedded in fill vs explicit incremental impact no double charge; compare paired scenarios/seeds on dev, no holdout choice of fill model. Diagnostic model sensitivity not confidence interval. COR-05/06/09…11 extend MTX/EX1.

## 10.5 V1.1 — BAR1M: giữ khung tín hiệu, tăng độ phân giải mô phỏng

**BAR1M** là tùy chọn dùng lower bars 1m trong execution/account runtime hiện có, dành cho alpha có khung tín hiệu lớn hơn hoặc bằng 1m. Nó vẫn thuộc bar-based fidelity F1 (§15.1); một nến1m không cung cấp observed ticks, bid/ask, queue rank hay thời điểm thực của high/low. Đây không là engine, endpoint hoặc phase mới.

Alpha1h có thể tính WMA/EMA/ATR và cập nhật grid mỗi1h, trong khi orders, account valuation, margin và risk được xét trên các phút tương ứng. Tín hiệu có thể giữ nguyên nhưng fills, rejection, funding entitlement hoặc liquidation có thể đổi; các thay đổi đó phải xuất hiện trong state và future decisions khi dùng execution rerun.

### 10.5.1 Ba scope phải chọn rõ trước khi chạy

| Scope logical | Giữ cố định | Runtime thực hiện | Giới hạn kết luận |
|---|---|---|---|
| `VALUATION_ONLY` | Actual/supplied fills, các financial events và policy decisions đã ghi | Định giá account trên extra marks; thêm sampled MTM, drawdown, risk-discrepancy diagnostics | Không chứng nhận những fills sau một breach vẫn khả thi; không tự thêm liquidation rồi giữ nguyên lịch sử trade |
| `EXECUTION_AND_RISK` | Code/thesis, signal-data policy và các parameters đã đăng ký | Chạy lại admission, matching, financial events, risk actions và feedback trên lower-bar plan | Fills/state/decisions có thể khác; reactive alpha không được dùng stale pre-generated command tape |
| `DIAGNOSTIC_SCENARIOS` | Initial state và tập model assumptions đã freeze | So các intraminute/joint-path scenarios hoặc bounds được định nghĩa riêng | Scenario range không tự là confidence interval, exhaustive worst case hoặc observed history |

`VALUATION_ONLY` phù hợp audit nhanh một archive. Nếu breach ảnh hưởng khả năng tiếp tục giao dịch, phải chuyển sang một run `EXECUTION_AND_RISK` riêng để đánh giá economics sau breach. Giữ run identity và first-divergence linkage; không trộn kết quả hai scope thành một equity curve không có provenance.

BAR1M được bật theo requested route/capability. Nếu route chỉ hỗ trợ valuation-only, preflight có thể trả phần đó khi caller yêu cầu partial result; không âm thầm nhận yêu cầu execution+risk rồi chỉ sửa báo cáo MDD.

## 10.6 V1.1 — Resolution contract và reference clocks

Các field sau là logical contract để bind vào request/prepared-data/evaluator hiện hữu. Không bắt agent tạo một class/crate mới khi abstraction đã đủ. Mọi output lưu requested và resolved contract cùng source/profile hashes.

| Field/group | Nội dung bắt buộc |
|---|---|
| `signal_input_ref`, `signal_interval` | Dữ liệu tính tín hiệu, timeframe, calendar và timezone convention |
| `signal_emit_schedule` | Khi feature/indicator sẵn sàng và callback tín hiệu được gọi |
| `signal_data_policy` | Giữ HTF bars người dùng cung cấp hoặc explicitly resample từ1m |
| `simulation_bar_ref`, `simulation_interval` | Source lower bars, interval boundaries; bản đầu dùng1m khi được hỗ trợ |
| `execution_price_kind` | Trade/last, bid/ask nếu có, hoặc synthetic proxy; không đồng nhất với mark |
| `mark_ref`, `index_ref`, `fx_refs`, `pricing_refs` | Nguồn định giá/risk/trigger và tuổi dữ liệu cho từng role |
| `simulation_scope` | Một trong ba scope ở §10.5 |
| `intraminute_model` | Thứ tự và thời gian synthetic events, gap rule, liquidity/volume assumptions |
| `feedback_policy` | Lúc publish fills/account, ACK/reject/amend/cancel/terminal hoặc synchronous response phụ thuộc economic state; tách khỏi internal economic time |
| `next_open_reference_clock` | Parent signal bar, execution bar hoặc next eligible observation theo contract |
| `trailing_reference_clock`, `grid_refresh_clock` | Khi cập nhật trailing extrema/stop và tạo lại grid; không suy từ simulation interval |
| `target_maintenance_clock`, `sizing_clock` | Thời điểm rebalance và snapshot dùng tính quantity |
| `latency_model`, `boundary_policy` | Publication/receive/decision/arrival/cancel delays và same-time precedence |
| `coverage_policy`, `staleness_limits` | Required coverage, missing/unfinished/no-trade bars, stale marks |
| `report_interval`, `risk_sampling_contract` | Cadence báo cáo/statistics độc lập với processing/risk grid |
| `assumption_scope`, `public_route_binding` | BAR1M fidelity, callback scope, actual endpoint/backend và claim eligibility |

Ví dụ logical plan, chưa phải cấu hình API đã phát hành:

```yaml
resolution_profile: BAR1M_CONDITIONAL_V1
signal_interval: 1h
simulation_interval: 1m
simulation_scope: EXECUTION_AND_RISK
signal_data_policy: PRESERVE_SUPPLIED_HTF
signal_emit_schedule: SIGNAL_BAR_CLOSED_AND_AVAILABLE
feedback_policy: EXECUTION_BAR_CLOSED
trailing_reference_clock: ORIGINAL_SIGNAL_BAR
grid_refresh_clock: ORIGINAL_SIGNAL_BAR
target_maintenance_clock: ORIGINAL_STRATEGY_SCHEDULE
next_open_reference_clock: SOURCE_BOUND_EXECUTION_CONTRACT
report_interval: 1h
missing_required_data: BLOCK_AFFECTED_CLAIM
```

### 10.6.1 Không đổi ngầm policy khi thêm1m

Với alpha1h, 60 execution bars không tự sinh60 signal callbacks. Strategy subscriptions quyết định `on_bar`, `on_fill`, timer và account callbacks; native parent algorithms nhận các events đúng execution locus đã khai báo. Adapter không được gọi toàn bộ strategy mỗi phút chỉ để cập nhật mark.

Exogenous target weight0.5 tại một thời điểm được chuyển thành quantity theo sizing contract ở thời điểm có hiệu lực; quantity được giữ tới rebalance/target/risk action tiếp theo. Forward-fill weight0.5 rồi rebalance theo NAV mỗi phút sẽ tạo một policy khác. Nếu original strategy thật sự duy trì target liên tục, giữ đúng contract đó với identity riêng.

Trailing stop, grid refresh, allocation, expiration và sizing có reference clock riêng. Public `intrabar_bracket_v1` mô tả trailing update sau bar close [QBT01]; việc dùng1m để đánh giá stop không tự đổi trailing-update bar từ1h thành1m. Thay cadence phải là explicit policy migration/experimental treatment, không gọi là same-strategy parity.

## 10.7 V1.1 — Finite contract `BAR1M_CONDITIONAL_V1`

Bản triển khai đầu ưu tiên một contract giới hạn, có thể kiểm được, không yêu cầu xây true-tick generator. Nó kế thừa Q121 §40.3 `BAR_CONDITIONAL_EXECUTION`: completed candle dùng cho mô phỏng retrospective bên trong engine, còn client chỉ nhận những observations/feedback đủ điều kiện tại boundary đã khai báo.

### 10.7.1 Lifecycle trong một execution minute

1. Đưa vào minute các orders đã có quyền executable, commands/timers đến hạn và financial obligations; giữ actual accepted revisions, pending cancels và resource state.
2. Private execution model xử lý lower bar theo declared path và source-price roles. Sequence không được dùng future minutes để quyết định path của minute hiện tại.
3. Admission, conditional activation, parent/native protective graph và risk actions xử lý theo cùng causal microsteps; fill tạo child ở microstep sau, child chỉ được xét phần path sau eligibility.
4. Ghi actual modeled economic events một lần vào canonical ledger; cập nhật remaining quantity, reservations, risk và task state. Đây là modeled outcome, không thành observed fill chỉ vì dùng1m.
5. Sau khi execution bar đóng và đến feedback-publication boundary, publish các eligible fills/account updates cho client theo đúng sequence. Frontier áp dụng cả ACK/reject/amend/cancel/terminal và synchronous submit return phụ thuộc private economic state. Pure request validation độc lập với private state có thể trả sớm. Client view chưa nhận feedback không được đọc trực tiếp exchange-truth ledger mới hơn.
6. Signal callback chỉ chạy khi signal bar đã đóng **và available**. Commands mới từ feedback/signal được đưa vào arrival queue; không quay lại tiêu thụ phần path đã xử lý.

Đây là các trách nhiệm lifecycle, không phải một batch ép mọi callback chờ hết phút. Signal từ HTF đã hoàn tất và timer độc lập vẫn theo eligible original schedule; chỉ response/feedback phụ thuộc private current-minute execution bị giữ. Ví dụ signal cũ ready11:00.200 có thể tạo command arrival11:00.300 nếu adapter hỗ trợ clock đó với đúng client view. Adapter chỉ hỗ trợ callbacks tại minute boundaries phải round **up**, expose resolved timing/behavioral difference và không nhận Original timing parity; không silently thêm một phút latency hoặc làm tròn xuống open.

Leakage regression bắt buộc: private fill chưa publish đã dùng vốn, command tiếp theo không được trả ngay margin rejection dựa trên private fill đó rồi để alpha suy ra future-conditioned state. Internal admission vẫn authoritative; delivery của kết quả tuân frontier. Cùng nguyên tắc áp dụng available-qty, order-count, protection-status và synchronous account getters.

Native/declarative protection đã được đăng ký trước có thể phản ứng trong modeled minute theo profile. Client strategy cần phản ứng ngay giữa phút không được âm thầm chuyển sang completed-minute feedback rồi vẫn nhận nhãn Original parity. Preflight phải chỉ ra behavioral difference và yêu cầu explicit migration, hoặc route với observed/causal inputs phù hợp. Nghiệm thu contract finite này không chứng nhận một tick-causal exchange world.

### 10.7.2 Dữ liệu private và timing uncertainty

Bar `[t,t+1m)` có final H/L/C/V sau interval end và publication/receive delay. Client tại open không được đọc high, low, close, total volume hoặc derivative state được tính từ các giá trị chưa available. Guard phải bao phủ getters, cached indicators, account context và feedback, không chỉ dataframe columns.

Model `O→H→L→C` hoặc `O→L→H→C` là giả định. Timestamps của extrema do model gán không phải exchange observations. Fill/trigger traces cần `source_bar_id`, interval, synthetic path/phase, modeled time và time-resolution/evidence class. Không báo trigger latency vài milliseconds như đã được đo từ OHLC1m.

Một lệnh đến giữa minute chỉ được xét suffix của declared path sau arrival/eligibility. Không cấp lại toàn bộ H/L/V cho lệnh sinh muộn. Không lấy cùng một touch hoặc phần liquidity đã tiêu trước parent fill làm cơ hội khớp mới cho child. Với synthetic volume allocation, final minute V là conditional model input; phải khai báo và không gọi đó là observed arrival-time depth.

SL và TP cùng nằm trong range1m vẫn có thể có thứ tự khác nhau. Chạy các paths được đăng ký trước và giữ kết quả riêng; không chọn path tốt nhất sau khi nhìn PnL. Các references về bar simulation [N13,N10] là nguồn đối chiếu thiết kế, không chứng nhận QuantBT hoặc policy venue.

### 10.7.3 Causality và checkpoint scope

Prefix checks so actor-known information cùng cutoff, same registered randomness và boundary contract. Thay future minutes không được đổi decisions đã publish. Thay H/L/C của một minute chưa đóng có thể đổi private hypothetical execution của minute đó, nhưng không được lộ vào client prefix trước publication boundary dưới contract này.

Bản đầu có thể chứng nhận checkpoint tại sealed execution-minute boundaries. Resume giữa modeled minute chỉ hỗ trợ khi đã lưu đủ private path phase, queue/consumption, active tasks, pending feedback và client knowledge; không tự quảng bá vì đã lưu account equity. Không auto-close, flush economic state hoặc reset trailing/high-water state ở file chunk hoặc WFO fold.

### 10.7.4 V1.2 — Feedback contract: sequential vs sealed batch

At publication boundary, several events may become client-known together. Pin one delivery semantics for each route and contract. `SEQUENTIAL_FEEDBACK`: deliver eligible messages in declared causal/receive sequence; client getters use knowledge snapshot at each delivered message (not exchange truth/end-of-batch snapshot). `SEALED_BATCH_FEEDBACK`: publish eligible ordered batch and end-of-batch client-known projection atomically; strategy consumes one batch observation, or explicitly documented callbacks with same sealed view, **not** individual event-time state transitions. Later events outside delivered watermark never visible. Do not add artificial timestamp gaps or claim intraminute reactive parity. Preserve true economic sequence/actual fill accounting independent of client view.

Golden fixture entry +10, TP−4, SL−6 in one sealed minute. For sequential feedback, client known position after message A/B/C =10/6/0; batch contract sees 0 after full batch; early event cannot read position0 via getter if sequential. Command from any delivered callback uses decision/arrival phase no earlier than actual publication and cannot consume already processed private phases. Test synchronous ACK/reject/cancel/amend state-dependent returns as well, same engine truth with different feedback contracts may produce different future decisions. Same feedback contract across native/reference paths must preserve decisions and known snapshots. Legacy immediate feedback only when input/causality supports it; explicit migration if sealed-minute schedule changes strategy behavior. Persist knowledge frontier and undelivered messages on resume. COR-12, SDK-04; Q121 §40.3 and CAU tests remain binding.

## 10.8 V1.1 — `next_open`, availability và lower-bar boundaries

Các public snapshots đọc trong V1.1 mô tả `event_lifecycle_v2_next_bar_close` và `event_lifecycle_v3_next_open`, còn snapshot public truy cập ở V1.2 [QBT02/QBT03] có map cũ hơn (`event_lifecycle_v2`, `next_open_v1` reserved/future-specialized). Đây là khác biệt vintage, không phải hai contracts có thể thay thế nhau; trạng thái thực tế do working checkout xác định. OMA-01 phải source-bind actual registry ở approved working checkout. Thêm BAR1M không biến V2 thành V3 và không mở reserved route bằng string alias.

Ví dụ HTF `[10:00,11:00)`, close data available11:00.200; decision/submit sau đó, child arrival11:00.300. Giá open của minute `[11:00,11:01)` có thể là first print trước eligibility. Timestamp cùng11:00 không chứng minh lệnh đến kịp giá đó.

| Boundary policy logical | Cách hiểu | Claim |
|---|---|---|
| Existing bar-open proxy | Giữ convention được existing execution contract cho phép, ghi rõ assumed boundary execution | Compatibility/model assumption; không chứng minh arrival-time price thực tế |
| After availability and arrival | Order chỉ khớp ở observation/model phase hợp lệ sau arrival | Trên1m-only route phải dùng declared suffix model hoặc next eligible boundary; không tự biết giá11:00.300 |

`next signal bar open` và `next execution bar open` là hai reference clocks khác nhau, dù đôi khi cùng timestamp. Với decision ở cuối một5m bar, không được fill bằng open của một1m bar đã trôi qua; với timer/feedback decision giữa HTF bar, không được tự đẩy về parent open. Nonzero latency phải được giữ, không làm tròn xuống minute start.

Khi signal-close, minute-close, funding và next-open cùng nhãn timestamp, actual source sequence/availability và profile phase precedence quyết định. Dependency luôn giữ: observation available → decision → submit → arrival → admission → eligibility → fill → feedback. Funding/interest/expiry có clock riêng; entitlement tính trên actual state tại đúng phase, không gom theo cuối giờ chỉ vì alpha1h.

## 10.9 V1.2 — Independent resolution axes, not a universal minute loop

Separate signal/data/target policy, execution source/grid, trigger reference, valuation observation grid, periodic risk sampling, mandatory event-driven risk, financial clocks, reporting grid, feedback and auxiliary algorithm clocks. All normalize into existing prepared plan. BAR1M can choose 1m valuation while matching uses unchanged original execution contract. If risk sampling is diagnostic-only, no changes to trade history; if enabled to cause risk actions, actual rerun required and route must support ordering/future decisions. A plan may support original HTF execution + finer risk actions only if interleaving is qualified (e.g. exogenous target unchanged except risk action). Do not treat 1m risk revaluation as retroactively liquidating supplied fills. Independent periodic risk cadence does not turn off mandatory risk/admission checks after fills, funding, margin/FX/collateral or policy changes under selected financial contract. When execution and risk sources differ, causal join only; `last` not automatically `mark`, no fabricated synchronous extrema.

| Example | Signal | Execution | Valuation / periodic risk | Semantics |
|---|---|---|---|---|
| Omitted optional resolution | existing | existing | existing | Current approved default; no 1m load/loop |
| 4h archive review | retained | supplied fills | 1m / diagnostics | Fixed-fact valuation; no changed fills |
| 1h target risk refinement | 1h | original target | 1m / optional actual actions | Needs supported financial interleaving; original target schedule unchanged |
| 1h grid | 1h | modeled 1m | 1m + event checkpoints | Full execution/risk rerun |
| Trigger-sensitive or arb | declared | trades/BBO/L2 | 1m or event marks | Q121 detailed route, not BAR1M substitute |

No default change in WFO/RI. `resolution` is a logical optional config on existing endpoints (§14.6); no separate backend selector or automatic route based on presence of data. Test independent axes and exact event risk even when periodic risk grid is coarse (COR-13, SDK-02/05/07).

<a id="oma11"></a>
# 11. Contingency, grid, OCO, bracket và execution algorithms

## 11.1 Reservation group and actual protection

Distinguish `OTO` (one-triggers-other), `OCO` (one-cancels-other), `OUO` (one-updates-other), bracket, parent order algorithm, package and internal slot admission. Do not equate all to atomic reservation netting. Define activation on first fill/full fill/partial+cancel/explicit trigger or profile rule; mutual-exclusion guarantee scope and cancellation timing; size relation and rounding; parent revision and child revisions; actual protective coverage; sibling failure policy; terminal condition. Native OKX OCO trigger behavior documented for its TP/SL pair [O02]; not 15 arbitrary entry levels. Attached order docs [O05/O07] distinguish parent fill and canceled-no-fill; split TP constraints separate. Actual partial+cancel activation/child sizing must be source-bound and validated for exact current profile, not inferred from announcement or universal policy. Generic synthetic bracket can support a different first-fill policy with explicit name.

For opened qty Q_open, confirmed closed Q_closed, actual eligible position q=Q_open−Q_closed. Protection coverage is quantity eligible to close, not sum of duplicated TP+SL intended to protect same units. For a synthetic/internal controller with four TP children of sizes q_i and independent execution, enforce aggregate remaining qty within its allocated target and position-side close constraints. A native attached profile may have a different task guarantee and must be modeled as documented; a full-position SL is alternate protection, not additional sell capacity. Native/synthetic OCO can use max instead of sum only if guarantee verified; with latency, reachable combined executions may be possible. If both eligible closes race, `reduce_only` clipping/rejection per profile and resource/cancel reconciliation; cannot flip unexpectedly. If SL child rejected, do not automatically cancel TP without explicit profile reason; report `UNPROTECTED`/partially protected exposure and bounded recovery. For protection generated before entry complete, late entry fill after TP/SL close leaves new residual exposure; must remain in state and trigger declared mitigation. No free time travel.

Example generic fixture: parent requested100 lots, filled40, four TP targets initially 25 each *only if actual supported split policy uses proportional allocation*. Proportional allocation for 40 ->10 each; SL40 alternative. Fill TP1 10 -> open30; protective SL target re-evaluate to30 with latency; old SL still possibly live until amend effective. Test rounding unequal lots and stale close capacity. Parent fill40 and working60, cancellation effective later; no fictitious stop that can sell all100 before fills. This is synthetic policy illustration, not native OKX split TP claim. Native profile must bind precise full/partial/attach rules.

### 11.1.1 Physical reduce-only không cô lập inventory của từng alpha

Venue RO ràng buộc physical account/instrument/position-side. Parent target hoặc ownership của alpha là scope khác. OKX help ghi trường hợp attached trailing + SL hủy không kịp, vị thế đã được tăng thêm, tổng đóng vượt parent ban đầu nhưng không reverse physical position [O02]. Không biến native RO thành guarantee “chỉ bán units của alpha A”.

Synthetic oracle, profile cho phép race: A mở10 và B thêm10, physical long20 tại average100, fees0. Hai protective children của A mỗi child10 còn live trước cancel-effective. Fill10 tại90 rồi10 tại89 → actual position0, realized loss210; không short. Parent A chỉ10 nhưng account đã đóng20. Attribution phải ghi displacement theo inventory-allocation method, protection của B thay đổi và state thực; không clip fill thứ hai vì parent A đã hết target rồi vẫn gọi đó là native conformance.

Một controller nội bộ có thể enforce tổng child eligibility≤parent budget; đây là contract riêng cần chứng minh admission/race guarantee. Hai profile khác nhau được phép có kết quả khác nhau. Các câu task-budget trong §11.3 áp dụng khi task owner thực sự có quyền bảo đảm budget; không sửa external facts để ép native task vào synthetic invariant.

## 11.2 Slot and budget controller for grid and sparse strategies

Define `EntrySlotKey` by campaign/leg, not order child count or fill fragments. For max K, number of occupied unique slots = filled-open campaign slots ∪ pending eligible entry slots. Reserve before sending child; release only once actual open qty zero and all relevant entry commitments terminal/reconciled (or policy-defined slot transfer). A slot with 10k filled and 15k working remains one, but exposure+leaves both count toward sizing/risk. Internal commitment should prevent two competing callbacks from reserving same slot. Venue may accept more orders than internal limit; prevent admission rather than assume post-fill cancel will enforce cap. For 15 independent native conditions, any may fire concurrently; dormant no IM does not imply shared two-slot constraint. Client-local coordinator can enforce its own slots if all sends route through it and no other external instructions bypass. Native grouping needs actual exclusivity semantics. Distinguish `hard_max_reachable_position` from target/pyramiding policy that can overshoot during cancel race; report overshoot not hide it.

## 11.3 Parent algorithms, quantity and costs

For a fixed-target task in common quantity units, target Q, committed fills F and all live/unknown eligible remaining L give new child eligible budget `max(0,Q−F−L)` subject to constraints. Cancel requested keeps L until effective; confirmed fills update F and remaining. Revision target decrease cannot undo committed fills; over-target residual recorded. Native close-all/position-relative tasks may resolve a changing target at profile-defined events; keep target revisions and physical scope instead of applying a fixed original-Q budget silently. Actual external fills remain facts even when a native task exceeds the synthetic parent target. Fee tier and role by actual child fills. Iceberg hidden remaining potential requirement per native profile; generic synthetic child strategy reserve internal whole parent or only active child per policy, not both as physical margin. Chase deadlines, stop-triggered retry and TWAP schedules must use causal timers, bounded sends and no forced market escalation absent policy. Completion `filled/requested` retains canceled/failed/unallocated quantity; child terminal != parent full completion; package may remain pending settlement/repayment. Existing Q121 §39 HDA/LEG/ATM tests reused and expanded.

<a id="oma12"></a>
# 12. Portfolio, multi-leg, liquidation và management of account risk

## 12.1 Physical accounts vs virtual allocations

Physical account holds assets/debt/positions and venue resource state; virtual alpha books own attribution/limits, not separate custody. Budget hierarchy (portfolio→book→alpha→task) may enforce stricter risk/capital limits than venue; define scoped initial grant/topup/recall/lock/unlock as internal operations with permission/policy, no fake economic income, no automatic funds from other accounts. Q121/APF financial authority preserved. Read-only simulation of policy; not management API writes. Report allocation capital and actual equity separately; virtual transfer may be external flow for sleeve and internal for consolidated account. Multiple alpha proposals same time use shared state. `sequential priority`, `reduce-first`, `pro-rata`, `atomic simulation`, or registered arbitration; tie-break causal and deterministic, no hindsight PnL ranking. Pro-rata allocates feasible lattice sizes and residue according to explicit fairness. Never grant each alpha the full account buying power. Internal cap breach and venue reject distinguish. No collateral double count across risk units/sleeves.

## 12.2 Multi-leg: pretrade feasible vs matched vs settled

Package graph includes resource dependencies, leg type (trade/borrow/convert/transfer/settle), actual amounts/units, timing, eligible channel, quote/fill/risk conditions and recovery. Sequential legs spend actual net received outputs after fees and availability. Parallel legs require prefunding at each scope. Hedge target based on actual exposures incl debt and receipt ratio and working commitments. Example target hedge -3 units, filled -1, working eligible -1 -> new -1; cancel pending still commitment; actual exposure not yet -3. Three atomicities Q121 §39: matching matched ratio, accounting transaction, settlement/finality. Two separate FOKs do not guarantee package atomic. Native spread partial ratio matched (e.g. 2:1 qty6:3 out of requested10:5) remains 60% parent matched; residual budget and claims preserved. RFQ firm quote account/size/expiry/access vs public print. If one leg succeeds and another rejected, commit actual fill, then risk recovery (hedge/unwind/retry/abandon); no rollback of committed external fill. Preview all shared resources/liquidity before atomic-simulation commit, fault injection at final leg must leave state/overlay unchanged.

## 12.3 Risk action state machine (venue policy, not fixed liquidation loop)

```mermaid
flowchart TD
 A[Mark / liability / collateral / fill / policy change] --> B[Risk & currency liquidity assessment]
 B -->|safe| C[Continue]
 B -->|breach| D[Restrict new commitments]
 D --> E[Cancel eligible orders if profile says]
 E --> F[Revalue and recompute]
 F -->|restored| C
 F -->|still breached| G[Risk-action planner: repay / convert / hedge / partial reduce]
 G --> H[Profile-specific channel: matching / takeover / financial operation / exceptional settlement]
 H --> I[Apply actual committed fills or settlement postings and charges]
 I --> F
 F -->|no feasible action or exhausted budget| J[Residual breach / bankruptcy / outstanding obligations]
```

Triggers: mark/index/FX/haircut/tier changes, funding/interest/payment, order/fill and collateral operations. Venue-specific numerator/denominator, warning thresholds, cancellation priorities, reduction/hedging order, execution price protection, liquidation/close fees, forced repayment and borrowing. Generic cancel-first path is not universal liquidation rule. Apply action-aware gates (§8.1.1): a permitted cancel or partial recovery need not restore full solvency in one step; missing marks do not authorize dropping fills or erasing liabilities. For OKX PM Risk Unit Merge documented DDH stablecoin hedge, dynamic hedge, basis hedge, general reduction sequence depends on dominant risk and policy [O03]; hedge actions may create trades rather than simply close all. Treat exact amounts/eligibility/liquidity as profile-gated; use generic declared planner when insufficient, not claim OKX-exact. Binance smart/PM liquidation details require specific profile evidence, not import OKX sequence. Liquidation/ADL/insurance/forced settlement are distinct events and supported boundaries; no guarantee insurance covers deficits or zeroes debt. Bankruptcy negative balance and residual obligations preserved. Explicit terminal policy mark-only/close/settle; cannot clear risk by truncating dataset or resetting account. Stop loss not liquidation; trigger/fill latency and partials still apply. Do not liquidate based solely on worst independent OHLC extrema across hedged legs; coherent joint path vs stress bound per Q121 #71.

### 12.3.1 V1.2 — Liquidation execution channel is a policy, not always a regular MARKET order

Sources [O16,O17] describe cancellation, staged tier reductions and final liquidation, with separate fees, applicable mode scopes and some final closures at mark price. Do not claim uniform ordering/prices across products; validate exact account/product/region/profile, raw bills and actual quantities. A venue takeover using mark-based settlement by documented rule is **not** a fabricated CLOB fill at theoretical liquidation threshold. The model may dispatch four types of risk actions into Q121 existing operations: (1) order-based reduction through admitted matcher, actual partials; (2) venue takeover/settlement with explicit valuation convention; (3) forced repay/conversion/other financial operations; (4) exceptional bankruptcy/insurance/ADL events. Distinguish planner request, accepted action, actual quantity/value, settlement, state and postcondition. Unsupported channels guard profile claim; generic declared approximation allowed with consent, not `venue_exact`. Do not automatically use all four.

For ordinary eligible OKX fixture, cancellation selection and reduction tiers by profile; cross and isolated can differ, protective closes may remain; cancel-effective matters. Recompute risk after committed action, including fee/price impacts, iterate within bounded recovery plan. Stop on safe, pending, lack liquidity/permission, no progress, exhausted budget or terminal explicit status. Cancel that restores safety must not create a liquidation fill. Takeover closes only eligible position quantity at documented settlement basis, writes explicit `risk_action_id`, `channel`, mark/settlement ref, fee/bill and prior/after snapshots; no invented book volume, maker/taker fill or queue evidence. Actual order-based reductions continue through matcher and carry fills; never backdate fill to root. A prior estimated liquidation fee in R_liq is a requirement, not expense; actual fee (incl distinct clearance charge if applicable) posted once with identity. If takeover or insurance amount unknown, preserve deficit/remaining obligations and claim limitation. Insurance/ADL support separate and gated; no implicit write-off. COR-07/08; Q121 ledger and risk-action tests remain mandatory.

## 12.4 Risk telemetry and diagnostics

Store actual and sampled snapshots with as-of marks, scope and `event_key`, NAV/adjusted equity, IM position/order-inclusive/full, MMR and denominator, margin health ratio, frozen cash/inventory, liabilities, borrow headroom, internal budget, pending risk bound, exposure/Greeks, available-to-close, reason/status. Time integration for constant-on-interval valid values: `capital_time=Σ R_t Δt`; peak total margin is max of total contemporaneous requirement, not sum independent peaks. `free_margin_ratio=FM/denominator` only if valid positive basis; not count missing as zero. For non-linear margin use marginal/conditional attribution declared; per-alpha IM allocations sum only under defined method, risk offsets shared, residual explicit. Risk distance: specify scenario direction vector v, solve first breach along P(α)=shock(P0,v,α) with constraints/tier changes. No single percentage universal for delta-neutral/options. Historical data missing intra-hour risk -> sample approximation; forward-filled 8h snapshot not actual hourly MTM. RI consumes these facts with eligible population and clocks, does not recompute margin by return changes.

## 12.5 V1.1 — BAR1M: MTM, external flows và drawdown trên cùng account

BAR1M giữ Q121 làm owner của account, valuation và reporting. Dữ liệu 1m là input cho cùng authority; không tạo một equity curve độc lập rồi gắn thêm vào kết quả đã chạy trên khung lớn. Mỗi output phải ghi loại run, nguồn valuation, observation grid, flow basis và mức bằng chứng.

**Hai cách dùng có semantics khác nhau:**

| Cách dùng | State được giữ / chạy lại | Kết luận được phép |
|---|---|---|
| Valuation refinement trên economic tape cố định | Giữ actual fills, holdings, cashflows và outcomes; bổ sung eligible marks để định giá | Account path được quan sát dày hơn; risk diagnostics trên path cố định, không chứng minh policy sẽ tiếp tục sống hoặc giao dịch như cũ |
| Full execution/risk refinement | Feed fine events qua admission, matching, positions, carry và risk actions; strategy signal vẫn theo schedule đã đăng ký | Actual simulated fills, exposure, liquidation và kết quả có thể đổi; ghi contract mới và first divergence |

Nếu risk action phát sinh lúc 12:17 trong full replay, account và orders sau 12:17 phải dùng state sau action. Không giữ positions cũ đến 13:00 rồi chỉ thêm một số MDD vào report. Score/compact/audit giữ cùng economics và những fine observations mà objective yêu cầu.

Tại mỗi event định giá, Q121 tính:

\[
E_t^B=\mathcal V_\phi\bigl(A_t,\mathrm{positions}_t,\mathrm{claims}_t,
\mathrm{liabilities}_t,\mathrm{marks}_t,\mathrm{FX}_t\bigr).
\]

\(E^B\) là economic NAV trong numeraire B. Vị thế lấy từ actual fills; accrual/settlement và fees chỉ ghi một lần. Collateral-adjusted equity, spendable currency và maintenance headroom là outputs khác. Marks và FX phải có as-of/availability/status; không tính exposure từ equity changes hoặc tự đổi mark sang trade price khi thiếu data.

**External flows và performance:** dùng canonical unitization/TWR khi đủ dữ liệu. Với pre-flow equity \(E^-\), outstanding units \(U^->0\), unit NAV \(p^-=E^-/U^->0\), flow F có:

\[
U^+=U^-+F/p^-,\qquad E^+=E^-+F,\qquad p^+=p^-.
\]

Identity p⁺=p⁻ cần U⁺>0; full redemption đưa units về0 thì giữ settlement/terminal state và không tính unit NAV bằng0/0. Đây là identity cho flow tại thời điểm valuation hợp lệ, không dùng nếu thiếu pre-flow mark hoặc unit basis. Funding, interest, trading fees và realized/unrealized PnL là economic outcomes, không phải investor flows. Internal transfer được phân loại theo scope: có thể là flow của sleeve nhưng không là flow của consolidated account.

Oracle: NAV100 → withdraw40 ở unit NAV1 → fee6 cho NAV54. Raw monetary decline là46%; unit NAV1→1→0.9 cho performance DD10%. Hai views đều được giữ với tên và denominator đúng. Missing flow-time valuation trả unavailable/declared approximation cho affected performance claim; không bịa exact TWR.

**Sampled drawdown:** với cùng wealth path dương W và initial/global high-watermark hợp lệ:

\[
H_i=\max\{H_{\mathrm{opening}},W_0,\ldots,W_i\},\qquad
D_i=1-W_i/H_i,\qquad MDD_G=\max_{i\in G}D_i.
\]

W là flow-adjusted wealth nếu có external flows; raw NAV view có identity riêng. Nếu \(G_c\subseteq G_f\), cùng fixed path, cùng opening anchor, flow basis và horizon, thì \(MDD_{G_f}\ge MDD_{G_c}\): finer grid chứa thêm các cặp peak–trough theo chronology. Đây là định lý về sampling của **cùng path**, không phải lời hứa finer execution luôn làm MDD cao hơn hoặc chính xác như tick data.

Oracle theo yêu cầu: path10000→10400→8200→9800; coarse chỉ giữ10000→9800 cho MDD2%. Fine path cho:

\[
MDD=1-8200/10400=11/52\approx21.153846\%.
\]

Sau trough, wealth9800 vẫn dưới HWM10400; không reset HWM theo mỗi parent bar, ngày hoặc chunk. Nếu full finer replay thay stop/fill/liquidation và account path, quan hệ monotonic trên không áp dụng. Ví dụ coarse100→60 có40% DD, finer policy thoát100→90→90 có10%; đây là hai realized paths khác nhau.

Đặt tên output đủ nghĩa: `MDD_1m_close_sampled`, `MDD_signal_close_sampled`, `MDD_model_path`, scenario identity và metric basis. Tên là logical fields để bind vào reporting owner, không yêu cầu bộ metrics mới. Khi equity terminal/nonpositive, giữ monetary loss/deficit và canonical terminal metrics; finite-log eligibility và định lý positive-wealth ở trên kết thúc theo contract, không epsilon-clamp để tiếp tục.

**Acceptance:** same fixed fills/cashflows trên nested grids giữ actual monetary totals và cho MDD theo oracle; flow-only change không tạo performance DD; full risk replay cập nhật state từ thời điểm action; missing marks/flows chặn đúng claims; report1h không được thay MDD canonical bằng MDD tính lại từ vài điểm chart.

## 12.6 V1.1 — BAR1M: liquidation headroom, interval breach và gap execution

Dữ liệu 1m giảm khoảng không quan sát được, nhưng không giải quyết mọi intraminute risk. Phải tách ba đối tượng: điều kiện breach, thời điểm risk service nhận biết/xử lý và giá/liquidity thực thi risk action.

Với profile cho phép biểu diễn bằng money headroom:

\[
H_t^{risk}=E_t^{eligible}-R_t^{maintenance,all\text{-}in}.
\]

Các term lấy từ risk authority: included fees, reserves, debt và account scope theo profile. Không mặc định \(E^{eligible}=NAV\), hoặc trừ MMR/fee thêm lần nữa khi source field đã chứa. Nếu venue dùng ratio/threshold khác, evaluate đúng predicate tương đương thay vì áp công thức này như rule toàn sàn.

| Evidence class | Claim |
|---|---|
| Sampled observed/model-resolved mark tại t, H(t) breach | Breach được xác định tại risk event t theo declared account/profile; chưa xác định first crossing trước t |
| Mark OHLC có giá vi phạm threshold, state và threshold giữ nguyên cả interval | Có breach trong interval dưới các assumptions này; timestamp/liquidation fill chưa biết; gap không đòi giá phải chạm đúng root |
| Entry/exit/flow/tier/parameter đổi trong interval | OHLC extrema riêng không đủ để biết account đã breach; cần event ordering hoặc scenario |
| Declared synthetic within-minute path | Modeled trigger/action trên path đó; không gọi observed historical liquidation |
| Varying allowed paths hoặc missing risk data | Ambiguous/scenario sensitivity/unavailable; không khẳng định “không liquidation” từ close-only |

**Oracle kiểm độc lập:** isolated linear long q10, entry100, cash margin200, maintenance rate1%, không phí, flow, tier change hoặc orders khác. Khi position còn nguyên:

\[
E(P)=200+10(P-100),\qquad M(P)=0.01\times10P.
\]

Giải \(E(P)=M(P)\) cho \(P^*=8000/99\approx80.808081\). Nghiệm thu phải dùng balance-sheet residual độc lập:

\[
H(81)=1.9>0,\qquad H(8000/99)=0,\qquad H(80)=-8<0.
\]

Không chỉ so hai cách viết lại cùng công thức root. Nếu mark close vẫn100 nhưng minute low80, close samples không thấy breach; interval low chỉ chứng minh có breach khi exposure/threshold assumptions thực sự giữ nguyên. Không giả định price path liên tục hoặc chắc chắn có giá đúng bằng root. Vị thế mở sau low80 không được thanh lý hồi tố bằng low đó.

**Gap qua threshold:** nếu first eligible mark là75, equity trước phí là−50. Không được khớp liquidation giả tại80.808081 để giữ lại equity8.080808. Root là threshold estimate; fill phải qua declared execution model, price protection, partial/liquidity và actual costs. Mark75 cũng chưa tự là trade execution price. Nếu không đủ dữ liệu execution, kết quả risk action mang scope/model status, giữ residual obligations.

**Mark khác last/trade:** cùng oracle, mark81 cho headroom+1.9, trade79 nếu dùng nhầm cho−17.9. Reverse case mark79/trade81 có thể che mất breach. Trade-only BAR1M chỉ được dùng làm mark proxy khi plan khai báo và người dùng chọn scope đó; không phát hành claim venue risk-price exact.

**Financial events không đợi parent bar:** ở mark81, funding/fee2 giảm headroom từ+1.9 xuống−0.1 dù giá không đổi. Funding/borrow/expiry/settlement chạy ở event time và đúng entitlement phase. 1m refinement không forward-fill funding cashflow vào60 rows, không nhân phí/rate theo bar count, không cho strategy biết final funding rate trước availability.

Với fixed holdings và cùng financial event tape, đổi valuation/reporting grid phải giữ total carry/cashflow. Với full execution replay, exposure tại funding có thể đổi nên carry có thể đổi hợp lệ; report nguyên nhân thay vì ép parity sai. Risk cancellation, liquidation/repayment và subsequent admission dùng actual post-event state.

**Acceptance:** residual tại/dưới/trên root; mark-vs-trade divergence; close-safe/low-breach; position activated after extreme; gap-through-root; funding/collateral event giữa các bars; partial liquidation và outstanding debt; mọi kết quả giữ source/model/interval evidence, không bịa microsecond timestamp từ OHLC.

## 12.7 V1.1 — BAR1M: portfolio coherent marks, inverse FX và stress scenarios

Một portfolio tại mỗi valuation/risk event phải có một coherent state của positions, marks, FX, claims và liabilities. Dùng shared physical account; không cộng các equity curves được rebase độc lập hoặc chọn adverse extrema riêng từng leg rồi gọi đó là lịch sử của account.

**Oracle hedge:** account100, long spot1 và short linear1 cùng một factor P, không phí/basis/carry. Path P100→110→90→100 cho:

\[
E(P)=100+(P-100)-(P-100)=100.
\]

Lấy long ở90 và short ở110 cho E80 là incompatible joint state trong fixture này, tạo false DD20% và có thể false liquidation. OHLC1m hẹp hơn OHLC1h vẫn không sửa lỗi khi ghép extrema như vậy. Với hai sản phẩm có basis thực sự khác, dùng marks riêng và joint scenario có điều kiện; không tự ép perfect hedge chỉ vì chung underlying.

**Snapshot và chronology:** align theo timestamp/interval/source identity, không zip arrays theo row number. Với coherent close-grid batch được khai báo, recompute account sau khi áp dụng đủ eligible updates của batch; không tạo transient mixed mark chỉ do thứ tự duyệt symbols. Với nguồn event thực sự lệch thời gian, giữ source/receive order và as-of values; không ép đồng thời hoặc đưa future close vào snapshot sớm. Missing/stale marks giữ age, coverage và giới hạn claim; giá carry-forward không chứng minh absence of stress.

**Inverse và collateral FX:** wallet0.1BTC, long inverse face1000USD, entry10000, mark8000:

\[
UPL^{BTC}=1000(1/10000-1/8000)=-0.025,\quad
E^{USD}=(0.1-0.025)8000=600.
\]

Phải cập nhật cả unbooked derivative value và FX của native wallet. USD loss400 gồm collateral FX loss200 và derivative loss200; không giữ wallet bằng1000USD rồi chỉ trừ derivative200. Với short inverse cùng face trong fixture này, UPL+0.025BTC, equity0.125BTC×8000=1000. Same risk/FX factor phải được dùng nhất quán, không ghép min wallet FX với UPL ở timestamp khác.

**PM/options/receipts:** underlying OHLC1m không cung cấp IV surface, curve, basis, receipt ratio/rebase, borrowing terms hoặc collateral eligibility mới. Reprice bằng profile và point-in-time inputs đủ điều kiện; stale/model inputs có status riêng. Không tuyên bố exact venue margin khi chỉ tăng tần suất underlying marks. Nonlinear risk/valuation có thể không đạt worst point ở các extrema đơn lẻ; endpoint/corner enumeration chỉ là bound nếu có điều kiện toán học và actual bound direction được chứng minh.

Chỉ dùng `range_over_registered_scenarios` khi thực tế chạy các scenarios đã đăng ký. Hai path O–H–L–C và O–L–H–C không tự bao trùm mọi admissible path của arbitrary reactive strategy: repeated crossings, entry timing, gap, trail, partial và action feedback có thể tạo outcomes khác. `CERTIFIED_BOUND` cần proof/algorithm cho domain; một sampled worst là `SCENARIO_WORST`, không phải global worst. Không dùng hindsight best path để chấm alpha hoặc lựa chọn tham số.

**Acceptance:** same-factor hedge oracle; basis/depeg shock làm residual risk đúng; inverse wallet FX; missing symbol/risk input; coherent batch permutation invariance; true staggered observations giữ đúng knowledge; PM stale-input guard; scenario labels và actual holdings/order feedback nhất quán.

## 12.8 V1.1 — BAR1M: metric frequency, integration time và cross-endpoint guards

Tách bốn thuộc tính trong run/metric manifest: signal decision schedule, execution/risk resolution, valuation observation grid và reporting/return interval. Cùng một signal1h có thể chạy execution/risk1m, xuất chart1h và MDD từ canonical1m path. MDD metric phải chỉ rõ sampled-close hay modeled-intrabar; chart decimation không thay dữ liệu tính metric.

Không forward-fill target weight rồi rebalance mỗi phút nếu strategy chỉ rebalance theo signal schedule. Actual quantities được carry qua các fine steps, trừ actual fill/risk action/corporate or product event. Equity-fraction sizing chỉ tính lại tại những quyết định đã đăng ký, từ available state; không tự reset notionals theo từng minute mark.

Oracle: NAV100, cash50, holding0.5 units ở price100. Price110→100 với holding cố định trở về100. Nếu minute đầu lại cân về50%, holding thành21/44 và cash52.5; cuối cùng NAV2205/22≈100.227273, dù chưa có phí. Đây là đổi trading policy. Tests phải bắt được extra turnover, fees và minute rebalancing ngoài ý muốn trên target/pct_equity/portfolio routes.

**Time integration:** khi metric dùng piecewise-constant sampled state trên valid intervals:

\[
\widehat{ADD}=\frac{\sum_i D_i\,\Delta t_i}{\sum_i\Delta t_i},\qquad
\widehat{CapitalTime}=\sum_i R_i\,\Delta t_i.
\]

Đây là integration convention đã khai báo, không claim continuous truth. Dùng elapsed eligible duration, không số rows khi event spacing không đều; duration hợp lệ bằng0 thì trả undefined có reason. Duplicate snapshot và zero-duration events không tăng duration hoặc cashflow. Gap/missing intervals không tự trở thành zero drawdown/exposure; report coverage và censorship. Nếu chọn interpolation/quadrature cho model path phải version và kiểm riêng.

**Streaming HWM:** carry canonical HWM qua chunk/day/report boundaries và continuous account folds. Với positive fixed wealth, ghép prior summary và new chunk bằng max(prior MDD, chunk-local MDD, 1−chunk minimum/prior peak), rồi cập nhật peak; include opening anchor. Oracle chunks[100,120] và[108,90,110] cho MDD25%; reset peak ở108 làm sai. Yearly/reset-environment run chỉ reset theo explicit account/metric scope, không do file boundary.

Metric return frequency/annualization theo canonical contract; thêm1m observations không tự biến chúng thành independent samples hoặc đổi Sharpe/PF/score definitions. Same time horizon, common return interval, flow basis, sampling/overlap và metric revision phải rõ khi so results. Fine MDD được đưa vào objective thì mọi comparable trials phải tính field đó ở cùng fidelity; không chỉ replay chi tiết winner rồi ghép với score coarse của bank.

Các fast/native routes có thể dùng compiled reducers và prepared fine arrays; không bắt callback Python mỗi phút hoặc replay full book để đo sampled MTM. Retention có thể giảm sau khi online reducers lưu đủ economics/HWM/required witnesses. Khi strategy thực sự phụ thuộc actual fills, full refined replay phải cung cấp actual feedback; replay command tape cố định chỉ là control có tên riêng.

**Acceptance:** compact/audit/report downsample parity cho required fields; global HWM qua chunk; same fixed-path nested-grid property; raw vs unitized flow case; ADD/capital-time invariant trước duplicate events; target holding schedule; same supplied fills/marks across supported endpoints; full reactive replay thay đổi path được giữ thay vì ép numerical parity.

Các numerical probes trong guide chỉ là independent arithmetic/truth-table examples. Chúng giúp khóa semantics và expected values; actual scheduler, native execution, risk-action, public route và venue conformance vẫn phải chạy theo acceptance register trên installed artifact.

## 12.9 V1.2 — Committed economic checkpoints và capital efficiency telemetry

Extend §12.5–12.8 with explicit MDD scopes, same HWM/flow policy: `MDD_signal_grid`, `MDD_valuation_grid`, `MDD_economic_path` (logical field names). Last one sampled at coherent **committed** economic checkpoints in modeled path; not continuous observed intraminute truth. Preserve ordered observations and provenance, not a fabricated peak from independent legs or uncommitted transaction. For same positive wealth path with nested samples only, finer MDD cannot be smaller; for different execution paths no inequality. Fixture path100→110→80→95→98, endpoints100/98 yield 2%; coherent checkpoints peak110/trough80 yield 30/110=27.2727%. Atomic swap of quote100 into base worth100 at same mark has NAV100 pre/post; intermediate cash debit before base credit is implementation state, not 100% drawdown. Record at commit boundary; partial fills that are themselves committed still count individually. Preserve terminal loss and nonpositive-log status per RI, never clamp. Chart/report sampling independent. Risk health and breach events may occur at funding/fee/mark/collateral/order/policy updates between grid samples. Maintain explicit risk numerator/denominator and event coverage, no count of unknown intervals as safe.

| Output logical | Formula/contract | Limitation/decision use |
|---|---|---|
| Margin capital-time | sum R_i Δt on valid intervals, USD-hours or native unit-hours | R is actual chosen requirement/commitment view; no sum independent peaks, no duplicate cost; not necessarily cash locked |
| Incremental order requirement | R(A,O)−R(A,empty) for same snapshot/profile, only if valid counterfactual | May be nonlinear/signed; no per-order additivity unless proven |
| Capital rejection rate | N capital-rejected eligible proposals / N eligible proposals | Common versioned opportunity denominator; child retries separate; no PnL interpretation |
| Actual / working / projected / reachable exposure | actual filled state vs remaining executable commitments vs specified target vs bounded reachable states | Distinct venue and internal risk envelopes; exclude untriggered from working |
| Dormant activation pressure | potential demand under registered joint activation scenarios | Not locked margin or certain future orders; include slot/borrow/latency constraints |
| Safety headroom / time under threshold | E_liq−R_liq and valid interval duration; profile-specific | Unknown/censored gaps explicit; no assumed continuous breach timestamps |
| Recovery / cause | before/after coherent state, first divergence and associated price/funding/debt/haircut/policy event(s) | Multi-factor changes not uniquely causal; use controlled replay for attribution |

Capital opportunity **PnL loss** needs controlled policy replay (same candidate opportunities, actual budget/arbitration and fill assumptions), cannot infer from rejected orders or pretend every opportunity would fill. Link RI opportunity lifecycle and APF size/resource surface; request consumption via ReportingRequest/evidence catalog or qualified existing equivalent, no OMA calculator in RI. Return source/unit/scope, time grid, evidence quality, event ID, profile, support and reason. OMA-11 telemetry in default coarse run limited to actual retained/available fields; no hidden 1m recomputation just because requested report contains these metrics. COR-13/14/15 and SDK-08/10/12.

<a id="oma13"></a>
# 13. Dynamic Grid: practical conformance pilot và quyết định về vốn

## 13.1 Original behavior phải được xác định trước khi sửa

Read exact approved strategy version, adapter/hosting policies, QuantBT route/params, parity receipt and data snapshot. User reported 15 levels, $25k/leg, two legs, 20k equity, 5x; reported +26.73% and subset variants. These are not reproduced. Preserve WMA/EMA, ATR, grid generation/cancel/refresh, exit and pyramiding logic in first isolation experiments; source binding must establish what “15 levels”, “leg”, “same group”, and “fill before cancel” actually mean. A local group that observes 15 levels is not 15 live orders. Freeze original research thesis, sizing units, order generation timestamps, terminal handling and accounting contract. Record strategy code hash, actual input times, instrument/profile definitions, initialization, position state, fee/funding convention, order policy and all event paths. E0 legacy reproduction may be invalid for live feasibility yet useful as diagnostic baseline. Correctness fix may reduce PnL; do not retune to conceal effect.

## 13.2 Capital arithmetic and hard slot distinction

Illustrative linear same-side model with $25k notional per entry at valuation snapshot, 5x, no fees/OL/UPL/haircuts/buffer/tier caps:

| Case | Requirement | Meaning |
|---|---:|---|
| Flat, 15 executable entries | 375k/5 = 75k | theoretical minimum IM only |
| 2 filled from those 15, 13 still resting | (50k+325k)/5 =75k | not 85k; fills transfer commitment |
| 2 filled, 15 new resting | (50k+375k)/5 =85k | replenished full grid consumes additional resources |
| Flat, 20k | max4 ×25k before extras | actual admitted count can be lower with costs/caps |
| 2 filled, 20k | max2 additional before extras | not allowed if two-leg cap is hard |
| 15 dormant non-reserving conditional intents | 0 venue entry IM in that profile | capacity not guaranteed at activation |

At fixed PnL $5,346 (20k×26.73%), return on 75k would be 7.128%, but new execution/capital state can change absolute PnL. Do not infer realized returns. Sweep capital with fixed notional first; later separately test equity-dependent size and capital injection with TWR. A two-leg hard cap requires `max_reachable_filled_slots<=2`, not only actual current count. All 15 full-size working entry orders without native exclusion can violate cap even with large margin. No feasible capital alone fixes that incompatibility. Distinguish soft target after cancel and actual possible overshoot. Compare only same mandate or explicitly label different risk design.

## 13.3 Registered execution variants and ablation order

| ID | Policy | What held fixed / what changes |
|---|---|---|
| DG-E0 | legacy reproduction | exact existing strategy/backend; reveal effective fill-at-touch/zero reservation if present |
| DG-E1 | strict same GTC intents, 20k | reservation/admission and actual cancel; rejects are outcomes, not silently fewer intents |
| DG-E2 | same GTC, capital sweep | e.g. 20/40/60/75/85/100k research grid proposed, no capital grant; record fees/OL/tier/buffer and hard slot feasibility |
| DG-E3 | coordinated conditional 20k | local logical 15 levels, selected child LIMIT, slot and margin preview, actual latency; no native trigger claim |
| DG-E4 | rolling funded subset | registered causal level selection/replacement, no hindsight lowest grid or opportunistic retune |
| DG-E5 | hybrid funded resting + conditionals | preserve near/eligible resting queue, internal controller shares slot/resource cap; no duplicate per-level entry |
| DG-E6 | pre-activation distance | causal proximity rule, send earlier, start reservation at admission; cost/queue tradeoff |
| DG-E7 | native standalone triggers | only supported profile; independent concurrent activation, actual resize/reject, group limitations; no two-leg promise unless proven |

Use same time range and common initial state per comparable arm; record full opportunities, intents, orders, fees, positions and risk. Distinguish E0 from E1/E2 (economic correction) and E3–E7 (policy changes). First isolation freeze strategy params and compare; only after dev hypothesis choose registered execution variant/parameter set, then existing Mode 4/5 appropriate methodology on untouched outer windows and holdout. Do not use current confirmation data to choose policy then re-label holdout. Use fixed horizons and explicit parameter migration while working orders/debt exist. Refit/ready/activation distinct. Compare absolute PnL, return on funded capital, max drawdown/ADD, tail risk, economic validity, duration of capital held, peak total resource, turnover/fees, carry, actual/reachable exposure, rejection/missed opportunity, entry level deviation, slot overshoot, completion. Include lost fill/recovery and all unsuccessful origins. Conditional alternative need not win; no profitability acceptance criterion.

### Controlled policy pseudocode (not an actual API)

```python
# At an eligible market observation; no future candle low/high.
# One coordinator owns internal entry slots. Venue admission remains independent.
def on_observation(observation, ctx, grid):
    touched = grid.eligible_levels(observation, ctx.known_state)
    for level in grid.registered_priority(touched):
        if ctx.slots.can_reserve(level.campaign_id):
            proposal = grid.make_limit_child(level, ctx.known_state)
            # Internal provisional commitment and idempotent command; actual
            # exchange resources reserved at admission, not here by assumption.
            if ctx.reserve_internal_and_submit(proposal):
                break  # this policy permits one new proposal per group at this event
```

Do not use private engine-truth risk snapshot to give the local controller knowledge earlier than feedback. Preflight based on known state can be stale; authoritative venue admission rechecks. Old orders/cancels/unknown states and child fills must be reconciled before freeing slot. Refresh grid levels only from completed feature clock; keep existing orders old revision until cancel effective. Trigger source/limit/entry-side, expiry, group selection policy, crossing behavior, quantity budget, risk guard and missed activation rules pinned. Original “fill at touch” differs from post-trigger limit in both price and queue; tests compare first divergence not just aggregate PnL.

## 13.4 Mini datasets and behavior coverage for DG

Synthetic tape A: multiple same-direction GTC at constant mark, exact before-fill reservations; partial/release. Tape B: price hits several levels then bounces before child arrival, no retrofill. Tape C: 3 orders eligible before cancel effective, demonstrate third fill unless guard prevents it. Tape D: cancel pending/unknown then fill arrives, reconcile slot. Tape E: shared budget/fee reserve, reject next activation. Tape F: parent partial + four TP + stop, actual close quantity and protection. Tape G: overnight funding and mark/collateral change, working order risk. For observed pilot select synchronized trades/BBO/short L2 around bounce, sweep and quiet periods with opening snapshot and no hidden missing segments. 1h features may come from longer history; no need full L2 history. Register minimum depth by size/price protection, contiguous updates/trade roles. Report real-data integration separately from calibration. If actual source/pilot unavailable, generic conformance still possible; do not claim user-alpha parity.

## 13.5 Decision report for manager

Report first `contract valid?`, `hard slots reachable?`, `venue profile qualified?`, then capital efficiency and execution performance by matched cohort. Example decision logic: E2 restores fills but requires extra capital and violates hard slots -> incompatible with original mandate; E3 maintains cap but misses fills in fast reversals -> test hybrid or earlier activation; E4 poor results on one selection rule do not disqualify all funded subset policies. RI adds market context to first divergence and opportunity-to-fill decomposition, APF adds shared account/resource impact. Allocation or deploy requires separate approval. This guide does not recommend executing any strategy with real capital.

## 13.6 BAR1M pilot: tách hiệu ứng đo lường, execution và policy

Không chạy toàn bộ DG-E0…E7 × mọi vốn × mọi path ngay. Dùng một số arms đã đăng ký để trả lời câu hỏi cụ thể trên cùng data/window và alpha parameters. Các arms mới là chiều resolution của registry cũ, không tám chiến lược mới hoặc yêu cầu retune.

| Arm | Dữ liệu và trạng thái được giữ | Câu hỏi được trả lời | Kết luận không được suy ra |
|---|---|---|---|
| DG-R0 | Original route/clock, cùng snapshot và contract | Reproduce baseline đã báo cáo tới mức nào? | PnL reproduce không chứng minh venue feasibility |
| DG-R1 | Fills và ledger events R0 cố định; thêm mark/FX1m | Bao nhiêu sampled MDD/headroom/capital-time bị bỏ sót? | Phát hiện breach không có nghĩa đã mô phỏng liquidation; future fills chưa được sửa |
| DG-R2 | Một policy GTC/conditional đã đăng ký ở E1/E3; full execution+risk1m | Admission, trigger, partial/cancel và risk actions đổi economics ra sao? | Không gọi chênh lệch là tác dụng riêng của MDD sampling nếu fills thay đổi |
| DG-R3 | R2, một số intraminute paths/arrival policies đã đăng ký trước | Edge phụ thuộc assumptions còn chưa quan sát được bao nhiêu? | Hai paths không mặc nhiên là global best/worst bound; không chọn path có PnL đẹp nhất |

Nếu cần cô lập margin correction và resolution, dùng controlled 2×2 trên đúng một policy: old/new margin × parent/1m resolution, trong generic/legacy lanes có nhãn. Không dùng lane known-invalid để qualification. Khi tổng effects không cộng tuyến tính, báo interaction hoặc cả bốn cells; không dùng attribution waterfall giả cộng được. Full rerun trên vốn mới hoặc khác order policy là một treatment riêng.

Signal/grid/trailing clocks, sizing và two-leg mandate phải giữ nguyên trong resolution comparison. Entry intents phụ thuộc feedback có thể khác trong full rerun: đó là downstream effect cần report, không ép tái sử dụng stale command tape. Đối với local grid muốn phản ứng ngay sau fill trong cùng phút, BAR1M_CONDITIONAL_V1 có thể thay hành vi; preflight phải chỉ rõ và giữ arm đó là explicit migration, hoặc đòi nguồn event phù hợp. Một native/predeclared slot controller của simulator không được cấp cho client thông tin private sớm hơn.

Report so sánh: end NAV/PnL/funded return, sampled MDD và grid/basis, first risk breach evidence, actual risk actions, peak contemporaneous IM/MMR, capital-time coverage, actual exposure/slot overshoot, trigger→admit→fill stage counts, entry-level deviation, missed/rejected opportunities, maker/taker assumptions, phí/carry, protection gaps và first divergent event. Không lặp một opportunity mỗi phút để làm denominator đẹp hơn. Giữ tất cả rejected/failed arms và model uncertainty.

Không có tiêu chí “1m phải cải thiện PnL”. Tiêu chí thành công là phân biệt được: alpha còn kinh tế sau correction; edge nhạy với fills/latency/model; vốn hoặc hard cap không phù hợp; hay dữ liệu chưa đủ. Các con số +26,73% và subset tests cũ vẫn là user-reported cho tới khi source/data receipts được cấp và reproduce. Guide V1.1 không chạy thêm real-alpha backtest.

## 13.7 V1.2 — Dynamic Grid feasibility ladder (no automatic retune)

Keep DG-E0…E7 and DG-R0…R3; add controlled contrasts below in the existing pilot registry, not a competing strategy or acceptance target. Same source/parameters, initial state, venue scope, data/fees and sample wherever held constant. Compare first divergent event, actual slot/quantities, reserved resources, MDD basis, capital-time, rejection reason, fill/cancel/partial timing and absolute PnL/return on actually allocated capital. Reported +26.73% is legacy context, not target.

| Step | Treatment / baseline | Claim allowed |
|---|---|---|
| D0 | Reproduce approved Original including old assumptions | Legacy reproduction only |
| D1 | Same supplied fills + 1m mark/FX/valuation (VALUATION_ONLY) | Sampling and risk discrepancy, not corrected feasibility |
| D2 | Strict ordinary admission/reservation on original bar resolution | Effect of admission change within comparable policy; report changed fills |
| D3 | Same corrected profile + opt-in 1m execution/risk | Lower-bar model/feedback effects, not exact observed queue |
| D4 | Conditional/rolling/hybrid/pre-activation variants on fixed plan | Changed policy, latency and missed queue trade-offs |
| D5 | Registered capital/sizing sweep for each relevant policy | Feasible size range and capital efficiency under modeled profiles |

Hold two-leg constraint by filled + in-flight + working/unknown commitments, release only after reconciliation; no hypothetical native 15-way atomic OCO. Multiple touches in minute use declared causal choice/volume; no choose low ex-post. These contrasts interact; sequential differences not universally additive causal contributions. If investigating specific interaction, paired factorial cells on dev, all failed/negative cases retained. No using D5 or refined D3 on holdout to choose winner then call it untouched. BAR1M option is explicit only for these registered tests; not all WFO/DG runs. Short synthetic and observed slices suffice conformance; long-risk claims need coverage of exposure horizon. Family pilots in §17.5 inherit scoped evidence.

<a id="oma14"></a>
# 14. Public endpoints, RI/APF, WFO and result contracts

## 14.1 Capability matrix before execution

| Existing logical route (actual names source-bind) | Required OMA integration | Allowed fallback |
|---|---|---|
| `pct_equity`, target, signal_notional | resolved sizing, fees, position and post-cost buying-power/risk/close semantics, appropriate fill contract | preserve fast path for supported no-working-order contract; unsupported conditional/PM route reject or explicit consent |
| Intrabar bracket | actual parent activation, protection quantities, entry/exit ordering, admission and risk on declared path | synthetic bar path scope; no observed queue label |
| Event/native_event/reactive/orders | full registry, admission and feedback on selected model | actual requested/resolved backend visible; no silent fall to fill-only |
| Portfolio | shared physical account/resource allocation, position scopes, order priorities and fill-based accounting | funded independent sleeve aggregation only under distinct read-model contract |
| Arbitrage/options/package | product/lifecycle, borrow/carry, risk-unit and intermediate states, actual fill/settlement | profile guards; generic approximation named; unsupported family rejected |
| FillReplay | replay supplied actual facts and reconcile economics | not matching/strategy policy proof, no delete recorded fills because simulated admission disagrees |
| WFO/evaluators | same resolved execution/risk policy, full status/trial lineage, retention | score-only path same economics, detailed selected replay separate if fidelity changes |

Preflight: request × product/account × route/backend × order/channel × data roles × evidence/retention. Return `supported`, `unsupported`, `blocked_data`, `blocked_profile`, `declared_approximation_with_consent`, resolved identity and required missing fields. All public consumers route to one authority. If old endpoint lacks full OMA, retain legacy reproduction and explicit migration, not universal defaults flip. Public `engine=auto` eligible only after certified matching contract and measured performance. User-facing examples run on installed wheel, not local helper imports.

## 14.2 Public API design (logical operations, reuse first)

```python
# Proposed operations, NOT runnable imports of the current package.
plan = resolve_simulation_policy(request, instrument_manifest, policy_bundle)
capabilities = qualify_simulation(plan, data_manifest, evidence_request)
preview = preview_order(plan, account_snapshot, order_intent, market_snapshot)
risk = assess_account_risk(plan, account_snapshot, working_orders)
# existing endpoint/evaluator consumes plan via source-bound adapter
result = existing_endpoint.run(request, resolved_plan=plan)
report = existing_reporting.build(result, requested_oma_evidence)
# RI/APF consume result/report and context tape, not recompute account state
```

These are logical methods; OMA-01 maps to existing `EndpointConfig`, execution planning, `ReportingRequest`, `AlphaDiagnostics`/evidence catalog, `QuantBTEndpoint`, APF interfaces where actual source supports them. Do not create duplicate façades just to match names. `preview_order` deterministic, read-only, no exchange requests. Public policy bundle and run evidence can be stored/read from folder or memory; no requirement portal database. Separate declared profile, actual venue observation/validation evidence and research assumption. No account setup/trading control exposed by analytics.

## 14.3 Canonical result additions and RI binding

Extend shared results versionedly, field-level capability and population. Minimum: account/risk snapshots, order/conditional/task events, resource/admission decisions, effective fills, cashflow and ledger refs, opening/terminal state, manifest. Requested→normalized→accepted→working leaves→actual filled/canceled chain for both quantity and executable price constraints; native transformation/retry/split lineage retained. `reason_code`, `source_reason`, `scope`, `event_key`, `as_of`, `profile_id`, `origin_id`, `opportunity_id`, `campaign_id`, `parent/child`, `order_revision`, `market_ref`, `before/after_resource_ref`, `actual_cost_components`, `support_status` for appropriate rows. Keep raw values + normalized data with units. Do not fabricate roster from fills alone. Reporting populations: account-period vs execution vs closed trade/action/campaign; completeness witness and time basis. Admission rejects/unknown/expired/partially failed remain in execution populations; counts reconcile without double-counting children as opportunities. Opportunity definitions and cadence per RI §5.4.2. Provide separate stage counts with denominator and quantity/notional weighted completion. RI cannot reuse output in earlier fold if derived access invalid; same evidence lineage across Quick/Research/Forward/APF.

Useful OMA + RI metrics: accepted/eligible and actual fill ratios, trigger→submit→admit→fill elapsed distributions, missed queue/price-protection, resource rejection by reason/context, occupancy & order capital-time, close capacity, protection coverage time, reachable inventory/hedge residual time, margin/collateral shocks, order loss reserve vs actual mark-to-fill, realized fee/carry, first divergent event across policies. Peak risk per same time, no sum independent peaks. `fill latency` for completed fills conditional on completion alongside censored/nonfilled rates; no completed-only optimism. APF returns-only mixture vs actual shared-account replay distinct. RI compares with state and profile-specific coverage; stress-correlated missingness blocks claim. Execution-model sensitivity ranges distinct from statistical confidence intervals.

## 14.4 Mode 1/4/5 integration and research integrity

Existing modes/samplers retained. Treat execution/margin profile as run contract; registered execution-policy parameters may participate in search only where meaningful and valid. Same risk/fees/fidelity/budget across comparison arms unless experimental treatment declared. Business rejects/partial/terminal losses are real outcomes and retained, not invalid candidate filtering after results; missing mandatory inputs/engine errors typed separately. OOS holdout cannot choose execution profile after outcome. Reset environments vs continuous policy evaluation stay distinct; open orders/positions/debt at fold boundary handled by approved reset or carry contract. Actual parameter fit_ready_at and activation (including migration and orders) preserved. Stage changes/capital flows not stitched silently. Score/compact/audit same economics and safety counters; no per-trial market download. Use same code/contract for selected detailed replay where parity expected; reactive strategy rerun with its own actual feedback, not a stale command tape if outcomes differ. Different fidelity fills require scoped claim, not force PnL equality. Q121 CAU/ECO and RI AccessPolicy/witness/confirmation lineage are inherited, not superseded.

## 14.5 V1.1 — Public endpoint coverage cho BAR1M

Bảng dưới dùng tên contracts/endpoint trong public documentation [QBT01] khi có, cùng những family đã được Q121 duyệt. Đây là **target integration matrix**, không xác nhận working branch1.2.1 đã triển khai BAR1M. Source/wheel binding và installed public tests là điều kiện promotion.

| Surface / contract | BAR1M support cần làm | Invariant và gate |
|---|---|---|
| `signal_notional`, `pct_equity`, native vectorized — `close_target_v2` | Native lower-step holding valuation, carry và requested risk actions; giữ target timing | Không tự thành intrabar strategy hoặc rebalance mỗi phút; semantics-changing risk actions có explicit resolved contract |
| `intrabar_bracket`, `intrabar_bracket_reference` — `intrabar_bracket_v1` | Sequential minute replay cho entry/SL/TP/protection; dùng cùng account/risk primitives | Parent/child timing, fee-paying reversal, actual activation và trailing-reference clock được giữ; ambiguity trong1m còn nguyên |
| Native-event compatibility — `event_lifecycle_v2_next_bar_close` | Valuation-only hoặc explicit separately versioned execution refinement | Không đổi market fill close thành open và giữ tên V2 như cũ |
| `event_driven`, explicit lifecycle, reactive strategy — `event_lifecycle_v3_next_open` | Lower-bar timeline, active orders, admission, cancel/replace, fill feedback và runtime state | Actual open/boundary rule, public contract revision, subscriptions và BAR1M feedback gate; không replay stale commands khi decisions phụ thuộc fills |
| `next_open_v1` | Source-bind trạng thái reserved trước mọi request | Không coi đây là standalone released endpoint chỉ vì có chữ next_open |
| Portfolio/shared-capital family | Đồng bộ account valuation/risk timeline, cùng collateral/reservations và arbitration | Không cộng equity curves độc lập đã mỗi alpha dùng toàn vốn; giữ original rebalance schedule |
| Arbitrage/options/package family | Cho phép lower-bar model ở tuples phù hợp, dùng Q121 payoff/carry/risk/tasks | Không chứng minh atomic matched-leg execution, observed spread hay option valuation chỉ từ underlying1m |
| `fill_replay` — `fill_replay_v1` | Extra minute marks, account/risk-discrepancy diagnostics | Supplied facts bất biến; không loại fills vì simulated admission disagree; scope valuation-only khác policy rerun |
| `nautilus_validation` / `nautilus` reference | Đối chiếu common resolution/clock/model assumptions khi comparator được pin | Không yêu cầu cross-engine PnL bằng nhau khi path/feedback contracts khác |
| WFO/Mode1/4/5/evaluators | Reuse prepared lower arrays, preserve score/compact/audit economics và trial lineage | Giữ phương pháp selection, warmup, data roles và reset/continuous scope; post-selection refined run đổi winner là selection evidence |

Public request phải nêu requested scope/resolution; plan trả actual resolved backend, data coverage, behavioral differences, supported outputs và blockers. Không silent fallback về coarse bars khi thiếu1m rồi giữ nhãn BAR1M. Một kết quả partial có thể giữ report hợp lệ, nhưng affected execution/risk claims phải unavailable hoặc rõ approximation.

### 14.5.1 Result/evidence fields bổ sung

Canonical result cần source và contract refs cho signal/execution/mark/risk/report grids; HTF→lower membership; actual observed versus modeled timestamp; reference clocks của trailing/grid/targets; feedback scope; coverage/stale intervals; requested/resolved paths; per-minute valuation and risk samples hoặc reducer witness; ambiguity/scenario dispositions và first divergence.

MDD, risk breach và liquidation report phải ghi sampling/source/model basis. Return statistics tiếp tục theo declared reporting horizon; tạo thêm NAV1m không tự đổi annualization, population hoặc alpha score. `score`, `compact`, `audit` có thể giữ detail khác nhau nhưng cùng actual execution/risk/carry outcome và cần đủ evidence để xác định model/coverage.

## 14.6 V1.2 — Public SDK contract: optional resolution, stable endpoint

### 14.6.1 Decision, ownership and naming

Public documentation [QBT02] describes two-stage API: factory/constructor selects policy, `backtest()`/`simulate()` receives run inputs; a session-specific tape is already an example of policy/data separation. Preserve that design; `from quantbt import QuantBTEndpoint` stays public entry point. Implementer must first look for actual shared config/prepared execution plan/data bundle and extend it. Only if no equivalent field exists, propose one additive optional keyword-only config (logical `resolution`) and one typed run-data extension (logical `market_inputs`), with names/signatures frozen by ADR. Do not require users to import Rust internals or a new `OMABacktestEngine`. Do not create per-resolution factories or a duplicate `replay_1m()` façade. Internal lowered route/kernel can be distinct when needed for performance; user-facing endpoint identity and original input contract stay stable. Existing `fill_replay` is a fact-replay family, not the generic name for lower-bar execution. Keep `orders`, `native_event_strategy`, `native_event_lifecycle` advanced surfaces and stable `event_driven` façade according to actual docs. No new reserved route promoted by alias.

Keep orthogonal dimensions:

| Dimension | Owner / contract |
|---|---|
| Public endpoint / input mode | Existing factory and strategy/intents/target/fills contract |
| Backend / auto eligibility | Existing backend capability registry and release promotion |
| Execution contract | Existing versioned timing and matching semantics, amended explicitly if needed |
| Venue/account/profile | OMA/Q121 policy resolution, account modes, risk/carry |
| Resolution | Optional execution/valuation/risk clocks, data roles and BAR1M scope |
| Retention / report profile | Existing `research`/`optimize`/`audit` or equivalent; no changes to economics merely because report retention increases |
| Research mode and data role | Existing Mode1/4/5/sampler/RI/APF, never encoded as a new endpoint for resolution |

The logical run plan is immutable after resolution. Same public request + same permitted inputs/contract/profile + same initial state must resolve identically across notebook/CLI/service, including native/prepared paths. Explicit backend request unsupported → typed actionable error per actual registry. `auto` selects only eligible implementation for requested semantic tuple, not automatically "more accurate" resolution, no silent data fallback. Any explicit approximate alternative requires a separate caller choice/consent recorded in actual plan.

### 14.6.2 Suggested API shape (proposal, not current import or runnable SDK)

```python
# Pseudocode; actual field names and adapter determined at OMA-01.
# Existing factory and run method remain unchanged for legacy callers.
bt = QuantBTEndpoint.intrabar_bracket(**existing_account_and_strategy_config)
base = bt.backtest(data=signal_1h_data, **existing_run_args)

# Optional *policy* in factory/config. Optional *data* in concrete run.
# Reuse the actual shared config/data bundle if present; do not add duplicates.
resolution = {
    "scope": "EXECUTION_AND_RISK",
    "signal_interval": "1h",
    "execution_interval": "1m",
    "valuation_interval": "1m",
    "periodic_risk_interval": "1m",
    "report_interval": "1h",
    "feedback_policy": "SEALED_BATCH_FEEDBACK",
    "execution_model": registered_bar_model,
}
refined = QuantBTEndpoint.intrabar_bracket(
    **existing_account_and_strategy_config,
    resolution=resolution,
)
result = refined.backtest(
    data=signal_1h_data,
    market_inputs={"execution_bars": trade_1m, "marks": mark_1m},
    **existing_run_args,
)
```

Example is conceptual, not an assertion that `resolution`/`market_inputs` are real accepted keywords. Preserve constructor/run separation, no second OHLCV parser. In actual SDK choose one normalized typed config (reuse existing dataclass/request) and one manifest/data binding interface; mapping/typed-object forms if both supported normalize to same digest. Defaults are `None`/existing unset sentinel meaning inherit approved existing route behavior. Explicit resolution may be passed at an existing documented run-config override point if supported; don't introduce two competing ways for new fields. Inheritance for explicit WFO plan is versioned (§14.7). User-facing docs must provide verified installed-wheel examples, not this pseudo-signature. Same shape across signal/intrabar/orders/portfolio/arb where capability permits, no mandatory mark input for all products; role-specific requirements preflight.

Minimum logical schema (merge into existing config): `scope`, execution/valuation/periodic-risk source and interval, signal authority/interval, model ref, trigger source, auxiliary clocks, feedback contract, boundary policy, price-role refs, coverage, report contract. Signal/data clock derived from supplied authoritative signal data and registered convention unless caller explicit; no inference from dataframe length. Risk action enabled/diagnostic-only is resolved separately; omit does not disable existing mandatory safety events. All intervals typed positive durations or calendar/session specs; timezone and units validated, 1m is initial supported lower-bar target, don't claim every granularity before qualification. Market inputs may be immutable manifest/dataset refs or arrays through existing Data Layer adapters. No per-trial I/O to exchange. Optional lower arrays not consumed without explicit plan requiring them; if extraneous input provided, explicit error or warning+ignored with receipt, not automatic opt-in. If plan selected and needed input missing/stale/role mismatch, fail preflight or return requested partial diagnostic scope; never downgrade full run silently.

### 14.6.3 Normalization, compatibility and error semantics

One boundary normalizer per existing SDK owner, shared by all consumers. Resolve config layers with documented precedence at approved checkout, never mutate caller dict or reuse mutable strategy state between runs. Record field provenance (default/explicit/inherited/alias), requested and resolved value, units, revision and source. Existing defaults/alias precedence remain exactly as documented/qualified for legacy requests; for new duplicate conflicting values reject typed config error, no last-write-wins. Distinguish omitted, explicit `None`, inherit and disabled using existing sentinels where needed; document semantics per field. New nested fields not silently swallowed via `**kwargs`. `engine=auto`/`backend=auto` existing semantics source-bind; do not add aliases solely for OMA. Case/symbol/contract IDs normalized once with canonical identities; no suffix-based guess. Public output fields additive with version and support status, preserve existing `show_metrics/full_report/quick_plot/tearsheet`, order/fills exports, reporting scope and return shape. New metrics available through existing request/report extensions or metadata with qualified field name; do not replace `max_drawdown` meaning or silently promote fine metric as default objective. `null` with reason for unavailable (not zero); unknown schema versions reject or migrate via explicit compatibility reader.

Existing `docs/endpoint.md` snapshot illustrates fee_rate one-way vs legacy fee round-trip, fractional legacy slippage vs bps, contract multiplier vs qty_step and no extra leverage multiplication of allocation. Those semantics must be bound to actual branch, not invented in OMA. Example canonical conversion 2bps one-way =0.0002; legacy 4bps round-trip =0.0004→0.0002 per side under equal round-trip convention. slippage_bps2.5→0.00025 fraction. If actual legacy precedence explicitly prefers `fee_rate`, preserve legacy behavior and record resolution rather than reject existing valid calls; new conflicting aliases reject unless a compatibility contract authorizes precedence. Existing sizing modes distinguish fixed notional, quantity and equity fraction; for NAV×fraction contract NAV20k ×0.5 =10k, leverage5 determines admission capacity, not an extra sizing multiplier. Same `alloc_per_trade` raw numeric can have different units by declared sizing mode; don't reinterpret by magnitude. Fees/carry/borrow/funding independent of resolution; fine risk off does not mean funding off. Test requested/resolved hashes across aliases and no semantic drift with omission.

Errors at compile/preflight: unsupported tuple, invalid configuration, missing data, schema/version conflict, stale policy, blocked source. Business order rejection (insufficient margin etc.) is actual simulated outcome, not exception that drops trial. Invariant corruption, unavailable backend or unexpected native error typed distinctly, never turn into successful score. Keep actual repo exception hierarchy; names here logical not new exceptions mandated. No crash or fallback disguised as zero performance.

## 14.7 V1.2 — Fast-default research, WFO/RI/APF opt-in and comparable selection

**Mandatory user decision:** BAR1M and periodic minute-risk replay are not defaults for WFO, Mode1/4/5, diagnostics, regime/portfolio analysis or existing endpoint calls. At omitted plan, no lower-bar manifest request, file discovery, resampling, preload, array mapping, per-minute callback/risk loop, extra result retention, or change in optimizer objective. Existing approved coarse/default route and mandatory financial events/checks remain active. `profile="audit"`, `show_metrics`, `full_report`, plotting, `backend="auto"`, selecting `RI quick/research/full` and extra data attached do not implicitly enable BAR1M. Existing explicit fine plan is not disabled just because it runs inside WFO; inherit only when caller deliberately registers same plan as part of that study. If route already uses 1m as its native signal/execution data, keep it; this rule forbids automatic additional refinement, not 1m strategies.

| Workflow | Resolution policy | What it may conclude |
|---|---|---|
| Ordinary backtest / WFO default | Existing source-bound route/contract/metrics; no BAR1M | Baseline research evidence at declared fidelity, not 1m-risk certified |
| RI/APF over results | Read-only existing result fields + eligible context/return panels | Conditional analytics within available valuation/risk coverage; missing 1m fields explicit |
| Selected-candidate valuation audit | Explicit separate request, fixed facts, `VALUATION_ONLY` | Refined sampled MDD/risk discrepancy; no claim corrected trades |
| Selected-candidate execution replay | Explicit separate request, registered plan, full policy rerun | Changed fills/behavior/risk under refinement, sensitivity/confirmation only within role |
| Full-study BAR1M WFO/Mode5 | Explicit opt-in at study plan before trials; capable evaluator, shared prepared data | Comparable candidate bank/folds under same fine contract, budget and information roles |
| Two-stage dev screening/refinement | Freeze coarse screening, shortlist rule, fine plan & budget, then apply same fine objective to every eligible finalist | Selection on declared dev-only stages, not all-bank fine certification |

Do not mix coarse and fine scores in one ranking/covariance cohort or compare them as same metric; `metric_id + estimator/version + sample grid + flow basis + execution/risk scope + cohort` part of comparison identity. If winner selected coarse, fine replay stays separate lineage and cannot rewrite original scores/winner; negative refined result can be a qualification finding. If fine results determine a different candidate, migration or execution policy, that's a new selection stage with dev scope and newly frozen confirmation/holdout. No winner-only fine MDD inserted into coarse optimization, no holdout policy re-selection. If objective explicitly includes fine MDD, all comparable trials need same risk grid and assumptions; data not available → invalid/blocked per policy, no per-candidate fidelity substitution. If coarse model uses incomplete risk coverage, disclose claim rather than certifying it as fine. Budget/pruning based only on eligible data; holdout untouched, fit_ready_at/activation and purge/embargo remain in Q121 §40.5 and RI §7. Do not change approved Mode1/4/5 methodology to make this easier. Reset vs continuous semantics, worker/sampler order, native/legacy path, trial exceptions and parameter schedules preserved.

Operational flow:

```mermaid
flowchart TD
 A[Existing WFO or Mode5 request] --> B[Resolve approved base plan]
 B --> C[Default candidate evaluation]
 C --> D[Freeze selected candidates and lineage]
 D --> E[RI APF reads qualified evidence]
 D --> F{Explicit refinement request?}
 F -->|No| E
 F -->|Yes| G[Separate valuation or policy replay plan]
 G --> H[Preflight data role coverage budget]
 H --> I[Existing route executes requested resolution]
 I --> J[Separate evidence linked to parent run]
 J --> K[Qualified comparison or new dev study]
```

A full-study explicit BAR1M request instead binds fine plan at B; C uses same fine policy for all applicable candidates. No background jobs or hidden reruns from consumer. RI existing AccessPolicy/AccessWitness controls every use, incl warm cache and report export; changing run_id or retention doesn't broaden evidence rights. APF may need actual joint replay for nonlinear shared margin; caller explicitly requests that run and chooses resolution, not report auto-replaying. Both current Q121/RI and OMA consume one plan and canonical output. WFO/RI instructions and tests in other guides remain unchanged except additive source-bound consumers.

## 14.8 V1.2 — SDK change governance, migration and documentation contract

Freeze `PublicContractSnapshot` at approved baseline: exports, factories/method signatures, arg defaults/types/units, aliases and precedence, data shapes, engine registry, public result/metric IDs, report scopes, persisted schema/protocol/wheel compatibility, exceptions, docs and representative golden outcomes. API additive change can still be behavioral change; distinguish surface vs economic vs timing vs evidence changes. Keep existing import paths and documented invocation when possible. New optional fields keyword-only, never reorder positional args or require extra dependency/1m data for legacy runs. No public sub-endpoint unless new non-equivalent domain impossible to express in existing contract and owner ADR approves; BAR1M alone is explicitly not such reason. Existing alias sunset requires approved deprecation window/release policy; no removal by cleanup alone.

| Change classification | Action required |
|---|---|
| Internal optimization | Same public contract and same expected economic/decision results, benchmark + regression |
| Add optional capability | Default/off parity, docs, signature/capability table, installed smoke, explicit opt-in |
| Correctness fix changes output | Repro old defect, explain first divergence, corrected golden, affected consumers and cache/result versions; don't force parity with bug |
| Breaking signature/default/metric/timing/schema | ADR and maintainer approval, version strategy per repo rules, migration example and compatibility window/guard, impacted tests |
| Historical policy update | Versioned profile and applicability; old sealed runs reproducible; never mutate old result or use latest rules silently |

Record `semantic_change_register` with old/new examples, exact source/contract versions, behavior change, why unavoidable, affected routes, migration code, deprecation/error, data requirements, result/cache invalidation, release/version decision, rollback and reviewer. No fake major/minor package version in guide. Legacy reproduction may retain prior documented assumptions with explicit status; not a certified substitute for strict venue profile. Corrected existing route default only after approval and documented change, not controlled by unrelated 1m switch. Migrations of core/native ABI and persisted schema independent from package release labels; readers negotiate version and reject unknown incompatible artifacts, do not load root mirror to make tests pass.

**Documentation deliverables (use actual docs map names, do not create duplicate documentation trees):** endpoint reference for every affected signature/default/units; execution contracts timing and price roles; backend selection/capability matrix and fallback; margin/risk and order/trigger policies; data/1m manifests and example alignment; WFO/Mode5 method and explicit refinement; RI/APF field support and report usage; SDK migration/changelog/release notes; native packaging/installation; benchmarks/reproduce commands and limitations. All public examples run from installed candidate outside checkout, include default call unchanged, explicit valuation-only and full refinement for supported routes, WFO default and opt-in, unsupported tuple failure, result metadata/export and schema read of known old artifact. Examples show requested/resolved plan, actual supported fields and no implied exact fill. Update type hints/docstrings/SDK exports together; test doc examples or equivalent executable fixture and fail CI for stale documented signatures/fields. Public docs should not link private local paths or use unsupported API as runnable sample. OMA-01/11/12 own shared change record with Q121 and RI. SDK-01…16 test requirements below.

<a id="oma15"></a>
# 15. Data, runtime và performance qualification

## 15.1 Independent fidelity and evidence axes

| Execution fidelity | Required minimum | What cannot claim |
|---|---|---|
| F0 recorded/supplied fill replay | exact fills/financial events, marks/FX, account/profile | matching feasibility or causal policy replay |
| F1 synthetic OHLC path, including optional BAR1M | complete bars, resolution/path/timing/volume/cost assumptions, separate signal/risk/carry/feedback clocks | observed queue/actual intra-minute price order; 1m refinement does not become F2 |
| F2 trades/BBO | timestamp/source/side/quote coherence, mark/index, explicit consumption/model | unobserved depth, exact queue |
| F3 depth-aware | opening snapshot, continuous deltas/trades/seq, enough depth and role evidence | hidden orders, exchange private latency, exact market impact |

Separate `finance_conformance`, `venue_policy_conformance`, `observed_data_integration`, `empirical_calibration`, `runtime/public_route` statuses for each tuple. F3 with incorrect IMR is invalid; F1 can certify algebra and lifecycle on declared model. Do not use synthetic-only trace as venue actual observed proof. For a release target with missing data, finish independent parts and mark affected profile blocked; no silent scope downgrade. Use Q121 acceptance data manifest and historical companion; OMA `DataRequirementsDelta` only, data agent owns acquisition/storage. No duplicate downloader/core network. For exact PM inputs may require private account-specific limits/rates/marks, permissions; latest table not historical proof.

## 15.2 Minimum acceptance packs

Tiny synthetic state tapes 10–100 events for each boundary, sparse long-horizon accrual/funding/expiry. Actual short slices as needed: initial proposal 3–5 windows of 15–60 min on BTC/ETH each selected for quiet, fast crossing, thin liquidity/partial, order refresh and activation; length illustrative, expand only to cover behaviors. Opening snapshots, prehistory/warmup and active commitments, actual symbols/expiry and price/qty basis, UTC/availability, checksums and coverage. No requirement months of L2 before core pass. Funding/settlement horizon can be multi-day with sparse events; do not omit intervening risk/trigger-driving events in exact execution claims. No stitching disjoint book slices with working queues unless fully qualified checkpoint state. Reconstruct current and historical policy packs with source effective/known time and retrieval snapshot, including tier/fee/collateral/risk params; version invalidates impacted certificates. Mark depth insufficient explicitly; sizing stress (e.g. 25k grid, larger order as separate registered study) requires depth/impact suitable for size. No credentials/live funds in fixture pack.

## 15.3 Rust-primary and specialized paths

Reuse native session, prepared immutable data and dense instrument/risk unit/account IDs. One financial owner per scenario. State changes sequential within dependent account, independent scenarios parallel. Index active orders by side/price, dormant conditions by source/threshold, timers and arrival heap; avoid scan every order on every bar. Cache pure profile lookup and pricing matrices; incremental risk recompute only dirty dependency graph: mark, FX, collateral, debt, rate/tier, order revision, position, profile, fee schedules. Compare with full recompute oracle. Previews journal deltas; no unnecessary whole-account clone or full audit for every candidate, but commit atomic before publishing events. Reuse Q121 FFI safety: no stale borrowed views, GIL/lock re-entry, staged callback commands, no arbitrary Python callback in hot risk math unless explicitly profiled/declared. Keep Python reference oracle and research/report orchestration. No unconditional full Rust rewrite or fixed-point rewrite just for speed. Numeric quantization and tolerances pinned per unit/scale; no fast-math hiding margin boundary.

## 15.4 Reset, resume and bounded workloads

Snapshot/resume includes balances, debt/accrual cursors, all live/dormant/in-flight commands and revisions, slots, queue state/consumption, RNG streams, clock/knowledge watermark, rate limiter, pending cancels/fill dedupe, profile state, risk cache identity, strategy/algo state and metrics. Resume only if full tuple supported; otherwise explicit guard. One-shot vs segmented run (same complete tape) and fresh vs reused session, after failure/partial liquidation and callback exception. No global session leakage between trials. Order/trigger storage bounded, event budget same-timestamp loop protection, worker cancellation safe points, partial artifact committed watermark. Async output backpressure not silent loss. Report actual visited work and retained bytes.

## 15.5 Benchmark and CI tiers

OMA-01 freezes thresholds and representative workloads against approved B0 installed route, B1 pinned source, B2 candidate. Same economics/fidelity/retention and host budget; correct changed semantics measured separately from legacy reproduction. Reuse Q121 proposed/approved performance policy, no new arbitrary global speedup. Target microbench pure requirements, single-symbol GTC/chase/trigger, multi-symbol shared margin, PM scenario grid, contention, long sparse carry, WFO repeated evaluator cold/warm, audit retention. Record median/p95, RSS (native+Python), CPU, allocations/copies/callbacks, queue operations, event/fill/reject counts, output bytes, and exact workload identity. Independent static/frozen batch vs adaptive ask/tell sampler schedule distinct. Use bounded mini tests every PR; targeted public route regression then observed pilot and soak on need; no re-downloading tapes each trial. Timeouts/OOM/canceled runs are failure/incomplete, not pass by reducing assertions. Research server disk-first, per-worker CPU/RAM budget approved from actual host telemetry; no hardcoded hardware limit in library. Do not block all fast endpoints waiting for PM; quantify regressions and scope.

## 15.6 V1.1 — BAR1M data manifest, preparation và native performance

### 15.6.1 Required data semantics

| Manifest group | Trường/kiểm tra |
|---|---|
| Identity | Instrument definition/revision, venue, price kind, native units, source snapshot/checksum |
| Time | Interval start/end, timestamp convention, timezone/calendar, source availability/receive approximation |
| Completion | Closed/final flag, duplicate/revision handling, expected intervals, coverage and gap classes |
| Price roles | Execution trade bars; separate mark/index/FX/pricing streams khi output yêu cầu; no implicit substitution |
| Signal linkage | Preserve supplied HTF hoặc explicit resampling; HTF→lower mapping, common-source consistency result |
| Runtime start | Warmup, scored start/end, opening positions/orders/tasks/reservations/debt/carry and knowledge frontier |
| Policy | Bar/latency/feedback/next-open/coverage profile, financial events, target/trailing/grid clocks |
| Qualification | Required versus optional inputs, affected claims, unavailable/estimated/stale intervals |

Trade-price candles không tự thay mark-price candles cho venue margin/liquidation. OKX market/mark/index data có role và endpoint semantics riêng [O06]. Thiếu đúng role phải chặn claim tương ứng hoặc dùng explicitly named proxy scenario; không đổi tên cột `close` thành `mark` rồi coi là đủ dữ liệu.

Giữ HTF bars người dùng cấp làm signal source mặc định. Nếu chọn resample từ1m, khai báo đó là source change: open đầu, high max, low min, close cuối, volume tổng chỉ khi cùng definition và đầy đủ membership. Availability của aggregate không trước max availability của required lower bars cộng processing delay. 60 rows với một duplicate và một minute thiếu không phải complete hour.

Missing bar khác genuine zero-volume/no-trade bar của provider. Không forward-fill H/L/V hoặc backfill future mark. Carried mark chỉ là stale valuation theo max-age policy; position/liability vẫn còn và risk uncertainty phải giữ. Gap đang có exposure không được bị drop khỏi equity rồi tiếp tục claim continuous risk coverage.

Non-divisor intervals, phase offsets, session boundaries, holidays và DST dùng calendar/interval mapping hiện có; không hardcode `row_index//60`. Crypto UTC convention phải normalize rõ, không đoán naive timestamp là open hay close. Warmup lấy allowed prehistory và không tự mở vị thế trước scored start. End-of-file unfinished minute/HTF bar có explicit treatment; no invented final close.

### 15.6.2 Portfolio synchronization

Simulation timeline là union của market/risk/financial events và decision schedules. Mỗi physical account dùng cùng as-of snapshot với source age. Với các bar closes cùng timestamp nhưng không biết thứ tự cập nhật vật lý, dùng declared coherent close-batch và không tạo risk breach chỉ do symbol/column iteration order. Với actual asynchronous observations, giữ đúng source times và intermediate states hợp lệ.

Không ghép low của tất cả long legs với high của tất cả short legs thành observed simultaneous portfolio drawdown. Joint intraminute path không biết phải là scenario/bound có tên. Same minute của trade, mark, index và FX không mặc định có extrema đồng thời. Các risk-unit/options routes cần đủ pricing/currency inputs riêng; underlying1m không tái dựng toàn bộ surface hoặc collateral policy.

### 15.6.3 SoA reuse, reducers và benchmark

Chuẩn bị1m arrays, role masks, availability arrays và HTF→lower indexes một lần cho study; share immutable buffers/memory maps giữa candidates. Mutable account/order/task/queue/cursor/RNG state riêng từng scenario. Existing native/compiled loop consume SoA and indexed active events; không tạo Python object hoặc gọi strategy mỗi phút nếu contract chỉ cần HTF decision.

Dùng online reducers cho required MDD/risk/capital-time và sparse transition logs; full minute history lưu khi retention yêu cầu. Không downsample input trước risk/execution để đạt tốc độ. Giảm output rows không được làm mất risk checks, terminal failure hoặc metric witness. Khi pricing nonlinear, only skip/reduce steps nếu có proof-equivalent contract; no generic fast-forward dựa trên position constant.

Cache identity thêm source roles/revisions, interval alignment, resampling policy, availability/feedback/latency/path assumptions, initial state và report/risk contract. Seed/RNG semantic keys không lấy full mutable future data hash để đổi past draws. Change source revision hoặc bar-path policy invalidates affected outputs; score cache không tự đáp ứng audit retention.

Benchmark: coarse reference, BAR1M valuation-only, BAR1M execution+risk và comparable detailed model khi có dữ liệu. Báo elapsed/p95, peak RSS, prepared-copy bytes, native event count, strategy callback count, active-order scans, report bytes, cold/warm and reset/resume. So cùng economics/fidelity khi tuyên bố speedup; khác behavior phải kèm first-divergence. Dùng mini packs cho core acceptance rồi bounded long-horizon workload; không cần tải full historical orderbook để chứng nhận BAR1M.

### 15.6.4 Handoff tối thiểu của từng route

Mỗi route được promote phải có một public invocation thực trên installed package, requested/resolved plan, data manifest, before/after state trace, timing/feedback receipt và evidence về callback cadence. Route target chỉ được qualify cho đúng financial scope; route order-driven phải đi qua admission/lifecycle thật.

Đăng ký model limitations theo output, không gắn một badge chung “1m chính xác”. Core1m cho spot/linear đơn giản có thể giao trước; PM/options/multi-leg chỉ được mở rộng khi đủ dependent pricing và runtime evidence. Các phần đã làm xong vẫn nằm trong12OMAtracks và linked Q121/RI work packages.

## 15.7 V1.2 — Protect default fast path and measure optional cost separately

Do not route default WFO/RI/target through minute scheduler just to share code. Shared primitives/normalizer, specialized native loops. Preflight short-circuits lower-data work for omitted/off resolution: measure data-open count, lower-bar prepared rows/bytes, risk/valuation step counters, callback counts and allocations. RI report from archive uses read-only facts, no engine calls. An already fine native strategy keeps its own resolution; no added lower replay. No per-trial dataset parse/copy/download; explicit BAR1M prepares only needed price roles once, memory-map/stream bounded chunks under allowed Data Layer contract. Risk events at due timestamps must still be processed even for coarse default; optimizing idle blocks requires proof under selected financial semantics, not position-unchanged shortcut.

Benchmark lanes registered at OMA-01: (A) default old installed baseline vs candidate same semantics, no BAR1M; (B) explicit valuation-only on fixed facts; (C) explicit full BAR1M across supported target/intrabar/reactive/portfolio routes; (D) explicit WFO study with comparable bank and retention; (E) RI/APF reading existing archives with engine invocation count zero. For A compare exact default resolution, code path, params, trial schedule and output. Corrected economic contract changes require corrected comparator plus old reproduction, not a speedup comparison against broken behavior. B/C are different workloads; report cost, not assert no slowdown relative to coarse. Use current Q121 performance governance, thresholds frozen before patch, paired cold/warm repetitions, median/p95/RSS, bytes/counters and actual worker isolation. No hidden extra fine retention in `score`. Regression gate includes no fine-prep/step invocation when off; default benchmark and user examples remain runnable without 1m assets. `auto` promotion only qualified and approved per route; no runtime fallback to coarser resolution to hit latency budget. Timeout/OOM report typed incomplete, not drop risk checks. SDK-05/06/08/13/16 and existing VAL/MET tests.

<a id="oma16"></a>
# 16. Kế hoạch triển khai 12 work tracks — làm song song có dependency rõ

Không reset phases đang thực hiện. Each track is a coordination unit, not mandatory PR count, not new package version. OMA may develop independent pure fixtures while shared contracts are in progress; source changes and promotion require relevant Q121 prerequisites. `VERIFIED_EXISTING` permitted with actual receipts. Designated owner signs shared changes; no duplicate structs, schemas or tests. Each track produces `oma-NN-report.md` and strict JSON referencing actual SHA/wheels, test evidence and open blockers. Affected Q121/RI conformance invalidated/rechecked by dependency graph. Status initial for all `PLANNED / NOT_EXECUTED`.

## 16.1 Master map and delivery slices

| Track | Direct OMA dependencies | Q121 anchors (actual relevant WPs) | Delivery |
|---|---|---|---|
| OMA-01 | approved workspace/source | 01/02/15/16 | audit, source binding, scope freeze |
| OMA-02 | 01 | 02/06 | venue and metadata policies |
| OMA-03 | 01/02; shared ledger | 04/05 | resources, sizing, balance truth |
| OMA-04 | 02/03 | 07/08 | ordinary margin/admission |
| OMA-05 | 02/03/04; payoff/risk authority | 06/07/12 | PM/risk units and reachable risk |
| OMA-06 | 02/03/04; clocks | 03/08/10 | conditional lifecycle and child admission |
| OMA-07 | 02/04; shared matcher | 08/09 | matching venue rules; integration with06 |
| OMA-08 | 06/07 | 10/11 | bracket/OCO/algos/slot admission |
| OMA-09 | 03/04/06/07/08; 05 for PM | 04/11/12/14 | shared portfolio and package feasibility |
| OMA-10 | 03/04/07; 05/09 for PM/packages | 05/07/12 | risk actions and terminal outcomes |
| OMA-11 | relevant qualified producers | 13/14/15/16 | public routes, RI/APF, WFO and report |
| OMA-12 | all required targets and affected Q121/RI gates | 15/16 | independent review, wheel, performance |

M0 audit only (01); M1 ordinary account + executable order (02–04 and relevant07/11); M2 conditional and complex-order (06–08); M3 joint account and risk (05/09/10); M4 portfolio/research/full candidate (11/12). Pure risk math can proceed without advanced matching, but risk-action execution certification needs matching. RI quick analysis can consume qualified outputs early; RI-F/P wait for actual relevant runtime, not all optional profiles. Each slice must have installed/public example and explicit limitations. No promotion of all OMA from one slice.

## 16.2 BAR1M và audit corrections — W6 gắn vào 12 tracks hiện hữu

Mỗi track giữ W1–W5 ở dưới và thêm đúng một W6 theo bảng. Tổng72 logical work packages; không thêm phase thứ13, không mở nhánh simulator mới. W6 có thể chia PR theo owner/source sau audit. `BAR1M` là resolution capability; `M1` trong staged delivery M0–M4 ở §16.1 vẫn là ordinary-account milestone cũ.

| Track / W6 | Công việc cụ thể và dependency | Deliverable bổ sung | Exit / tests bắt buộc |
|---|---|---|---|
| OMA-01/W6 | Bind actual close/intrabar/event V2/V3/fill/portfolio route và mọi signal/auxiliary clock; phân loại AUD-01…12 đã fixed hay cần sửa | `bar1m_route_binding_matrix.json`, source/installed baseline receipt | Không suy runtime từ docs; exact route status, compare cohort và scope; END-01…08 |
| OMA-02/W6 | Versioned minute manifest, price roles, availability/calendar, parent signal authority; 2026 hedge và Binance service identity | Extend data/profile registry, `bar1m_resolution_plan_schema.md` | DAT-01…08, POL-02/03/08; missing input/profile không thành zero |
| OMA-03/W6 | Fixed holdings MTM, flows/unitization, sizing cadence, reserve/debt continuity qua minute | Ledger/MTM golden tapes và exact account/metric basis | R1M-01/03/05; CLK-01; giữ NAV-neutral reserve/principal rules |
| OMA-04/W6 | Admission theo action, close commitment khác actual allocation, risk snapshots1m | Extend preview and transition traces; two-order chronological oracle | MAR-08, LIQ-01, EX1-04; không chặn recovery bằng full-solvency gate |
| OMA-05/W6 | Joint mark batches/FX/risk-unit coherence và sampled/interval/scenario risk status | Extend dirty dependency graph và uncertainty/readiness matrix | R1M-04/06, DAT-04/08; không cộng extrema riêng hoặc gọi trade proxy là mark-exact |
| OMA-06/W6 | Trigger/cancel/child eligibility trên minute model; native requested/normalized prices; retries/splits | BAR1M conditional transition/feedback trace | CLK-02…07, EX1-03/07, TRG-03/06/07; no pre-arrival fill |
| OMA-07/W6 | Prepared lower bars vào specialized kernels và existing matcher; model volume/latency bounds | Resolved path model, native/reference comparison, no-consumption-dup traces | EX1-01…06; same-minute ambiguity surfaced; F1 không lên F2 |
| OMA-08/W6 | Bracket/trailing/grid clocks, physical RO vs parent scope, hard slots và controller migration | Extend DG registry, native/synthetic protection examples | CLK-01/07, EX1-08, ALG-04/08, DG-R0…R3; không silently sửa strategy |
| OMA-09/W6 | Shared union timeline và coherent close batches, actual account contention, package intermediate states | BAR1M portfolio replay and attribution receipts | END-07, R1M-04/05; physical resource authority giữ một; no atomic-spread claim từ OHLC |
| OMA-10/W6 | Sample breach/interval deduction khác actual liquidation; financial events ngoài bar grid, partial/stall | Threshold/gap/carry/risk-action golden traces và incomplete-data behavior | R1M-06…08, LIQ-01/05/08; risk action đổi future state trong full rerun |
| OMA-11/W6 | Public opt-in request/preflight, metric lineage, folder/notebook use, RI/APF/WFO/retention | Installed examples cho declared route scopes; extend result/schema registry | END-01…08, MET-01…06; explicit unsupported thay silent fallback |
| OMA-12/W6 | Independent BAR1M audit, reference probes, actual public conformance, segmentation/performance | Extend acceptance/certification/benchmark matrices và candidate report | Toàn bộ48 BAR1M requirements theo release scope; MET-07/08; actual evidence tách arithmetic |

**Increment usable ưu tiên:** (a) fixed-fill minute valuation và close-target holdings/risk reporting; (b) compiled intrabar/native static lifecycle với coherent minute clocks; (c) reactive feedback và shared portfolio/packages theo capability; (d) profile-gated PM/options/complex native channels. Đây là thứ tự dependency/delivery, không biến release targets đã duyệt thành optional. Một route hỗ trợ valuation-only có thể giao sớm với scope đó, nhưng chưa được nhận execution+risk certification.

**Mẫu report W6:** requirement → exact route/profile/data/clock tuple → expected trace → actual trace → first divergence → economic impact → measured runtime/memory → inherited tests affected → blocker/limitation → migration/rollback. Owner ký source/contract scope; reviewer kiểm independent expected values và installed artifact. New behavior opt-in cho tới khi compatibility/default migration được duyệt theo quy trình repo hiện có. Nếu source đã làm đúng thì gắn `VERIFIED_EXISTING` kèm receipts, không rewrite để khớp tên trong guide.

## 16.3 V1.2 — W7 final interaction + stable-SDK amendments (12 tracks, 84 logical WPs)

W1–W6 retained; each track adds one W7 integrated with existing WPs, not parallel source ownership. Assign one code owner per shared component. All IDs below map §17.7–17.8 and affected Q121/RI receipts. W7 can verify already-existing code rather than rewrite it. Exit for each uses actual source/public route and expected/actual traces; preserve rollback/limitations in common report. No new phase, no automatic package version.

| W7 | Concrete task / dependency | Deliverable | Acceptance |
|---|---|---|---|
| OMA-01/W7 | Read actual repo rules and docs; pin SDK baseline and consumer census; scope/owner freeze before edits | RuleManifest + DocumentationBindingMap + PublicContractSnapshot extensions | SDK-01/02/14/15; blocker if source inaccessible |
| OMA-02/W7 | Policy transitions, effective rollout and option eligibility; old/new account combinations | Versioned policy transition manifest + raw evidence/source conflicts | COR-01/02/03/04; actual eligibility, no invented effective time |
| OMA-03/W7 | Equity projections, scope registry and single normalized resource/unit contract | Equity/resource field map and committed snapshot trace | COR-02/03/14/15, SDK-03/10/11 |
| OMA-04/W7 | Action-aware admission/requirements under transition and partial recovery | Pre/post requirement + permitted action trace | COR-01/03/04/13; SDK-03/11; no PnL on rule-only change |
| OMA-05/W7 | Option eligibility and risk numerator/threshold, pending vs actual | Risk projection oracle, mode/profile evidence | COR-02/04/07/13; SDK-10 |
| OMA-06/W7 | Sequential/sealed-batch feedback, child transition revalidation and publication | Feedback contract and paired trace | COR-01/12/13; SDK-04; no intraminute retrofill |
| OMA-07/W7 | STP × FOK, time-bounded liquidity and declared bar-model assumptions | Matching interaction journal + model validation | COR-05/06/09/10/11; SDK-07/09 |
| OMA-08/W7 | DG feasibility ladder, parent/slot and retry race budgets | Existing pilot registry delta, causal controls | COR-09/10/12/15; inherited ALG/INT; not return target |
| OMA-09/W7 | Separate STP/account scopes; shared reservations and concurrent admission | Scope mapping and contention trace | COR-03/05/06/15; SDK-11/12 |
| OMA-10/W7 | Profile-specific liquidation channel dispatch and fee/settlement lifecycle | Risk action channel fixtures, deficit/fee receipt | COR-07/08/13/14; no fictional matching |
| OMA-11/W7 | Existing SDK optional config, independent clocks, default WFO/RI no replay, canonical telemetry & migration | Actual API examples, capability/field registry, consumer/data-role receipts | COR-12/14/16 and SDK-02…12/15; no new endpoint family |
| OMA-12/W7 | All affected tests, docs/examples, clean wheel ABI/SDK and default performance, integrated candidate review | Updated coverage/benchmark/release matrix | COR-01…16 and SDK-01…16 + affected inherited; no implicit promotion |

Priority P0: source/rules/API freeze, equity/policy, STP/FOK, time-bounded liquidity/feedback and risk actions. P1: independent resolution ergonomics, economic checkpoints, capital diagnostics and DG experiments. P2: exact special settlement/advanced venue profile only with evidence. All required targets stay as frozen; optional exact profile blockers do not stop unrelated default/ordinary routes. Default fast-path compatibility gates precede optional route promotion, regardless of staged delivery M0–M4. Keep existing Q121 WPs and RI tracks intact; merge shared changes after owner approval, run impacted tests on integrated SHA. Never edit companion files just to claim new scope passed.

## OMA-01 — Source audit, baseline, reuse and scope lock

**Goal:** exact code/wheel baseline and symptom-to-contract map; identify corrections vs new model. **Tasks:** (W1) pin branch/SHA/toolchain, native and Python imports, inspect worktrees and rules; (W2) enumerate every public route and actual owner, reproduce grid/other minimal cases; (W3) compare Q121 V1.4/RI V1.2 requirements, existing tests and artifacts, mark reuse; (W4) choose exact OKX/Binance tuples, policy versions and Nautilus comparator SHA/wheel/licensing; (W5) freeze mini data, performance budgets and migration/default policy. **Deliverables:** `oma_source_binding_map.json`, `shared_contract_registry.json`, `oma_repro_matrix.json`, `venue_capability_matrix.json`, `acceptance_data_manifest_delta.json`, `benchmark_plan_delta.json`. **Exit:** every mandatory route has actual symbols, owners, repro or justified status, no unsupported source claims; absent checkout BLOCKED_SOURCE, no code handoff inferred. **Tests:** SRC-01…08 + Q121 phase01, ECO/ACC. **Rollback:** read-only inventory, no destructive git actions.

## OMA-02 — Venue rules, profile registry and historical lifecycle

**Goal:** deterministic policy resolution with correct scope. **Tasks:** (W1) resolve account/instrument/position/venue modes, permissions and config; (W2) effective-dated tick/lot/status/fees/tiers/borrow/haircut data and known-at contract; (W3) separate policy vintages and migration events; (W4) native request/response mapping and raw field units; (W5) define unsupported and missing-input errors. **Deliverables:** `venue_profile_specs/`, `rule_provenance_manifest.json`, `account_product_order_matrix.json`, `venue_api_field_map.json`, `migration_matrix.json`. **Exit:** no latest-only historical exact claim; same profile resolution across public routes; no order type inferred by name; missing critical rule blocks affected tuple. **Tests:** POL-01…08 + Q121-02 stable IDs/numeric and CAU. **Rollback:** version profiles, preserve old immutable results.

## OMA-03 — Resource ledger, balance scopes and sizing

**Goal:** authoritative multi-dimensional feasibility, no margin treated as expense. **Tasks:** (W1) bind shared ledger/valuation and snapshot IDs; (W2) exact cash/inventory/debt/claims/isolated and cross scope; (W3) potential borrow/fee/order-loss/commitment semantics, no duplicate deductions; (W4) internal allocation and sizing contracts incl fixed vs equity and leverage; (W5) reserve/release/posting reconciliation and telemetry. **Deliverables:** `resource_schema.md`, `posting_and_reservation_oracles.json`, `balance_scope_map.json`, `sizing_contract_matrix.json`. **Exit:** native currency conservation, no resource duplication, negative/unknown/terminal values retained, existing financial authority used. **Tests:** RES-01…08 + Q121-04/05 HDA/E121. **Rollback:** explicit legacy mode, no rewriting historical fills.

## OMA-04 — Ordinary margin, tiers, order loss and atomic admission

**Goal:** correct regular order admission before matching. **Tasks:** (W1) OKX/Binance one-way/hedge/cross/isolated formulas and price bases; (W2) tier and leverage/fee/OL constraints; (W3) resource preview/commit and revision validation; (W4) reducing capacity/reversal/reject reasons; (W5) amend/cancel/partial conservation and ordinary liquidation boundaries. **Deliverables:** `ordinary_margin_profile_matrix.json`, `admission_transition_table.md`, `risk_preview_trace/`, `source_example_receipts.json`. **Exit:** no double spend; same-side and opposing fixtures correct; actual fills never removed for margin; profile evidence separated. **Tests:** MAR-01…08 + Q121-07/08 and E121. **Rollback:** feature-gated profiles, preserve explicit original semantics, no AUTO before qualify.

## OMA-05 — Portfolio margin, risk-unit policies and pending risk

**Goal:** profile-specific joint risk and conservative/qualified reachable exposure. **Tasks:** (W1) risk unit/eligible spot mapping and debt-adjusted sensitivities; (W2) scenario/payoff/vol/basis/rates/depeg repricing and min charge; (W3) actual vs side-order variants and borrowing IM/MM; (W4) risk envelopes/dirty-cache recompute; (W5) reference snapshot qualification with known assumptions. **Deliverables:** `pm_profile_specs/`, `mr_component_trace.json`, `risk_unit_mapping.json`, `reachable_risk_report.json`, `position_builder_receipt_index.json`. **Exit:** generic approximation not named exact; correct MR8 and order-inclusive scope; documented references and independent fixtures; exact profile blocked if parameters missing. **Tests:** PMR-01…08 + Q121-07/12 and HDA. **Rollback:** immutable profiles; no silent PM→gross fallback.

## OMA-06 — Trigger registry, conditional clocks and child lifecycle

**Goal:** separate registration, activation, executable admission, fill and feedback. **Tasks:** (W1) native vs client conditional matrix; (W2) source-aware crossing/touch/initial/expiry and trigger indexes; (W3) child spawn with size, reference, latency and admission; (W4) retry/cancel/race/dedup/unknown state; (W5) trace and per-product gate. **Deliverables:** `conditional_policy_matrix.json`, `trigger_transition_table.md`, `trigger_child_tapes/`, `algo_status_mapping.json`. **Exit:** no dormant liquidity or accidental priority; no retro-fill; exact rule for upfront reserve vs check-only; registration success not child success. **Tests:** TRG-01…08 + Q121-03/08/10 CAU. **Rollback:** disable new profile, preserve actual legacy contract label.

## OMA-07 — Matching environment, priority, execution constraints

**Goal:** extend Q121 matcher with qualified venue policies, no competing book. **Tasks:** (W1) eligibility, price reference/price protection, TIF/STP/filters; (W2) L1/L2/L3/synthetic data binding and consumption; (W3) queue/latency/amend/cancel rules and actual role fee; (W4) unknown/reconciliation, expiry/halt, rate limits; (W5) differential and observed slices. **Deliverables:** `matcher_policy_matrix.json`, `liquidity_and_priority_traces/`, `book_data_requirements_delta.json`, `fidelity_bridge_report.md`. **Exit:** no fill before eligible; no infinite depth, duplicate consumption, FOK partial or post-only taker outside contract; profile limitations visible. **Tests:** MTX-01…08 + Q121-08/09/10 and LEG/ATM. **Rollback:** separate model revisions, keep raw tapes immutable.

## OMA-08 — OCO/bracket/algorithms/grid and hard constraints

**Goal:** correct reservations and actual position protection across task graph. **Tasks:** (W1) OTO/OCO/OUO parent activation and protection rules; (W2) split TP/SL and failure/late entry cases; (W3) task quantities and resource reuse, slot controller; (W4) iceberg/chase/TWAP/residual policy; (W5) Dynamic Grid and 4TP public regression. **Deliverables:** `contingency_profile_matrix.json`, `slot_and_parent_budget_spec.md`, `dynamic_grid_pilot_registry.json`, `protection_and_race_traces/`. **Exit:** cap enforced or overshoot explicitly modeled, no false OCO atomic guarantee; protection coverage and failed children retained. **Tests:** ALG-01…08 + Q121-10/11 and LEG. **Rollback:** disable unsupported native mapping, keep generic declared contract; no strategy edits without permission.

## OMA-09 — Shared portfolio and multi-leg admission

**Goal:** actual physical resource competition and package feasibility. **Tasks:** (W1) physical vs virtual scope and budget arbitration; (W2) sequential/concurrent package admission and intermediate risk; (W3) shared netting, spot/currency flow, hedge and compensation; (W4) native spread/RFQ eligibility and finality; (W5) APF/shared replay integration. **Deliverables:** `shared_resource_policy_matrix.json`, `package_resource_graphs/`, `contention_and_atomicity_traces/`, `portfolio_scope_reconciliation.json`. **Exit:** all fills/obligations reconcile once; no cross-account free cash or package atomicity fiction; shared replay distinct from mixture. **Tests:** PAK-01…08 + Q121-11/12/14 and ATM/LEG/HDA. **Rollback:** feature flags/profile guard; no postcommit history rollback.

## OMA-10 — Risk actions, forced repayment, liquidation, terminal

**Goal:** handle breaches as actual economic workflow. **Tasks:** (W1) thresholds, risk/liq clock and native scope; (W2) restriction/cancel/restore logic, risk-action planner; (W3) actual partial matching, repayment/borrow/liquidation fees; (W4) stall/bankruptcy/ADL boundaries and terminal obligations; (W5) controlled path stress and sparse horizon. **Deliverables:** `risk_action_profiles.md`, `liquidation_state_table.md`, `breach_and_terminal_traces/`, `risk_action_limitations.json`. **Exit:** cancel-only recovery and actual liquidation when required; no erase deficit; PM exact planner only qualified if reference supports; no independent-wick pseudo-history. **Tests:** LIQ-01…08 + Q121-05/07/12 and CAU. **Rollback:** version policy, preserve failures and no risk-disable shortcut.

## OMA-11 — Public API, result telemetry and research integration

**Goal:** consume correct OMA through installed endpoints, APF and RI. **Tasks:** (W1) route/backend preflight and migration; (W2) canonical account/conditional/order/fill/admission fields and population capability; (W3) RI mechanism/opportunity/resource context and APF risk/size; (W4) Mode 1/4/5 and sampler/retention correctness; (W5) examples/docs/error UX. **Deliverables:** `public_route_matrix.json`, `result_evidence_schema_delta.json`, `ri_apf_binding_receipt.json`, `wfo_regressions/`, `public_examples/`. **Exit:** public paths actually call authority, no missing evidence fabrication, equivalent retention parity, approved WFO methodology and access policies unchanged. **Tests:** ECOA-01…08 + Q121 ECO and RI §2/8–11. **Rollback:** legacy reader/adapters, no portal/score/live mutations.

## OMA-12 — Independent review, performance, qualification and handoff

**Goal:** certify exact candidate artifact by scope, not docs or count. **Tasks:** (W1) independent oracle, property/mutation and common-contract Nautilus comparison; (W2) venue/profile reference fixtures and family pilots; (W3) runtime/reset/checkpoint/FFI, benchmark and resource caps; (W4) clean wheel/core/native/installed public tests; (W5) three-branch integration/rollback and owner handoff. **Deliverables:** `oma_acceptance_coverage_matrix.json`, `profile_certification_matrix.json`, `real_strategy_pilot_registry_delta.json`, `benchmark_results.json`, `candidate_release_report.md/json`. **Exit:** all required tuples pass actual public integration and economics; all affected old tests rerun; owner-approved explicit blockers/exceptions only, no fake venue proof; publish/merge/live separate authority. **Tests:** VAL-01…08 + all applicable register + Q121/RI affected evidence. **Rollback:** preserve signed artifact identities, review and restore approved previous route/version, not delete diagnostics.

<a id="oma17"></a>
# 17. Acceptance catalogue — 188 requirement records, chưa phải test results

96 base rows (8 cho mỗi track) + 12 critical interaction rows giữ nguyên IDs V1, 48 BAR1M rows (§17.6), tổng156 kế thừa. V1.2 thêm16 COR +16 SDK (§17.7–17.8), tổng188 requirement records. Cross-reference Q121 310 records và RI 216 records; reuse existing tests when semantic coverage equivalent. These are additional OMA acceptance *requirements*, not count of unique test functions or pass count. Each executable test must assert full state/events, not only final NAV. Exact lot/count/IDs/status; monetary quantum and pricing/risk tolerances frozen before tests. Synthetic numbers below are fixtures, not current venue thresholds. Each row has primary owning track; cross interactions require both producers. Tests with venue-specific expected values need evidence pinned in profile manifest; if not enough, `BLOCKED_PROFILE`, not guessed expected amount. Where fixture has multiple policy outcomes, assert each declared profile separately.

## 17.1 SRC / POL / RES / MAR (foundation)

| ID | Fixture / mutation | Expected evidence |
|---|---|---|
| SRC-01 | Actual approved checkout and installed wheel differ | Resolve import/native identities; block mismatched source claim |
| SRC-02 | Enumerate every endpoint/backend incl auto fallback | Exact source route and owner; explicit unsupported tuples |
| SRC-03 | Grid 15×25k with no fills, 20k L5 | Observe prefill state; identify legacy vs strict behavior, no fabricated bug result |
| SRC-04 | Existing Q121 reservation/order/PM implementation present | Reuse with test receipt, no second ledger/risk owner |
| SRC-05 | #30/#41 old regressions and issue export 68–72 | Keep existing valid tests; actual source disposition and first divergence |
| SRC-06 | Two branches propose incompatible shared state | One owner/ADR/migration, affected tests listed, no parallel duplicate implementation |
| SRC-07 | Nautilus docs/source from different vintages | Pin reference version and common contract; no universal venue parity claim |
| SRC-08 | Source/data/wheel unavailable | Scoped BLOCKED_SOURCE/PROFILE/DATA, no fake implementation pass |
| POL-01 | Same ticker, two account modes/products | Different explicit policy tuples; reject ambiguity, no suffix guess |
| POL-02 | Effective rule event incl OKX cross-hedge 2026 pre/post | Existing state retained; IMR/MMR/risk update without PnL; isolated control unchanged; exact side inputs/profile |
| POL-03 | 2024 net and 2026 hedge rollout, account-effective time unknown | Historical exact blocked/uncertain; explicit current-policy counterfactual allowed; not latest rule applied silently |
| POL-04 | Tick/lot revision with existing GTC | Same InstrumentId; order revalidated according to rule, historical fill untouched |
| POL-05 | Binance 2026 position-mode transition and live positions | Mode change restrictions/explicit documented conversion; not free reset |
| POL-06 | Raw API empty string vs actual 0, account vs currency scopes | Missing/NA distinct, correct unit and no duplicate aggregate |
| POL-07 | Requested OKX PM but generic tier-only input | Fail preflight or explicit separately named approximation; no silent downgrade |
| POL-08 | Regional FAQ and native API disagree on stop registration | Source/applicability record, exact tuple fixture or blocked; no global inferred rule |
| RES-01 | 20k cash, accept 5k margin hold then cancel | NAV20k before/after, free15k during hold, no income at release |
| RES-02 | Borrow100 base at constant FX then accrue5/pay5 | Asset and debt +100, initial NAV unchanged; accrue reduces5, payment no second expense |
| RES-03 | Potential borrowing quota reserved, then cancel; alternate actual fill/borrow | No actual principal or interest before actual debt; quota restored after cancel; actual debt and accrual once after creation |
| RES-04 | Asset100 units×10, haircut .8→.5 | NAV1000 both; eligible collateral800→500; no PnL from haircut |
| RES-05 | Cross and isolated share account reporting | Scope isolation; 100 collateral cannot be counted as200; explicit transfer before spend |
| RES-06 | Positive USD NAV, unavailable required currency; auto/non-auto and passive liability; spot fee currencies | Currency-specific rejection/borrow policy, no synthetic cash credit; actual eligible liabilities and received net inventory reconciled |
| RES-07 | E20k, fraction .5/2.5, L5 | Requested notional10k/50k, no hidden ×5; cap admission separate |
| RES-08 | Fixed 25k notional, different price/lot/multiplier | Correct rounded contracts, requested vs actual notional retained; no double scaling |
| MAR-01 | Flat, same-side 15×25k at 5x | Requirement75k; 20k permits at most4 before extras; no 15 funded accepts |
| MAR-02 | Flat opposing buy100k/sell100k, L5 | ordinary one-way total IM20k on same basis; not40k |
| MAR-03 | Long50k/short50k hedge, no orders L5, qualified dated profiles | Simplified post-update OKX max10k vs Binance sum20k; pre/post IMR/MMR và isolated control riêng; không dùng chung cho PM hoặc mọi lịch sử |
| MAR-04 | Two GTC25k, A partial10k then cancel15k then B full | Total IM10k→10k→7k→7k, free10k→10k→13k→13k; §8.3 trace |
| MAR-05 | Buy12.5 at2000 vs mark1980 | OL250 before fill; no expense until actual economic outcome; fee separate |
| MAR-06 | Inverse face1000, entry10000, mark8000, L5 | native current IM .025 coin; long UPL −.025 coin, order-loss sign tested |
| MAR-07 | Tier50k@.5%, next@1% with deduction250 | MMR250 at50k,450 at70k; correct boundary and post-cost gate |
| MAR-08 | Long10, pending sell8, new sell5; both fill orderings and RO | New5 first closes5; old8 then closes5/opens3. Old8 first closes8; new5 then closes2/opens3 if non-RO allowed. Assert each actual cost basis/PnL; RO cannot reverse. Admission reserve is not pre-applied position |

## 17.2 PMR / TRG / MTX / ALG (risk, trigger, execution)

| ID | Fixture / mutation | Expected evidence |
|---|---|---|
| PMR-01 | Receipt/debt/derivative positions across risk units | Stable factor IDs and actual net exposure; haircut not delta, no cross-scope offset |
| PMR-02 | Spot equity5, derivative delta−3, cap2; reverse signs | Spot-in-use+2/−2 where eligible; same-sign yields0, no duplicated asset |
| PMR-03 | Equal opposing positions on coherent price path, add basis shock | Ideal price component0; basis loss retained; no independent wick claim |
| PMR-04 | MR1=100, MR2=20, MR6=120, MR3=10, MR4=20, MR5=5, MR9=15, MR7=200 | D=max(120+50,200)=200; MR8 separated; MMR230 and IMR320 with MM30/IM60 |
| PMR-05 | Order-inclusive side variants vs positions-only | Apply max/min and grouping per exact profile; both sides not assumed simultaneously complete; compare reference breakdown |
| PMR-06 | Long100k, working short100k, filled40k | actual directional exposure60k after partial; projected0 only if rest fills; maintain remaining commitment |
| PMR-07 | Close existing hedge, portfolio margin increases | Position reduction distinct from account risk; correct admission/risk action |
| PMR-08 | Small enumerated fill subsets vs large sampled/analytic bound | Exact small max, qualified bound direction/coverage on large, risk-cache full recompute parity |
| TRG-01 | 15 local conditions vs 15 GTC before touches | Separate registry, no venue IM for local conditions, GTC governed by profile |
| TRG-02 | OKX standalone trigger vs hedge-open stop | No universal freeze flag; applicable registration/hold rules verified separately |
| TRG-03 | Binance Conditional service vs Basic Stop; same underfunded request | Registered check/hold/activation fields separately asserted; exact service identity and native mapping, no blanket pending-stop rule |
| TRG-04 | Mark triggers2000, ask2005 at child arrival, requested=accepted limit2000 | No fill above accepted limit or from prior touch; rest/cancel as declared; native transformation disabled in this fixture |
| TRG-05 | Trigger source last/mark/index diverge; stale mark | selected source only; no implicit substitute; stale action as profile |
| TRG-06 | Trigger requested25k; balance/price band changes at activation | Scoped reject/resize/normalize; requested vs accepted price and qty retained; fills obey accepted child constraint; regular GTC not silently normalized |
| TRG-07 | Retransmission, actual retry/split, partial, cancel/late ack | Same command idempotent; new authorized child has distinct ID and shared bounded task budget; existing fills/live/unknown leaves counted; no duplicate slot |
| TRG-08 | Trailing activation and expiry across chunk boundary | causal extrema/timers, no future candle high, one-shot/resume parity on supported state |
| MTX-01 | Asks100×2,101×3,103×4, BUY LIMIT101 qty6 | eligible5, VWAP100.6, GTC leaves1 or IOC cancel1; price limit respected |
| MTX-02 | Same tape FOK qty6 | no fills/fee/depletion, then qty5 can still use liquidity |
| MTX-03 | Crossing post-only vs ordinary LIMIT | correct cancel/reject for post-only profile; ordinary crossing taker if matched |
| MTX-04 | Two orders consume same depth/trade; duplicate update | total≤eligible liquidity, no refill from duplicate sequence, reset rules explicit |
| MTX-05 | L1 only, BBO-k=5 or depth beyond available | reject/declared model, no observed level5 or infinite depth |
| MTX-06 | Amend qty/price after partial, failure while old live | actual cumulative fills kept; priority/revision correct; old resources not released early |
| MTX-07 | STP orders same scope, market protection, status halt | native profile outcome, no fabricated self-fills, financial obligations continue |
| MTX-08 | Latency, rate limit, expiry and feedback | no retroactive cancel; missing/timeout/unknown handled; no executable before acceptance |
| ALG-01 | OTO full/first/partial-cancel activation profiles | protection created only at registered event, actual qty, canceled-no-fill none |
| ALG-02 | Parent100 filled40, synthetic proportional4TP + SL | TP10 each, SL alternate40; after TP10 remaining position30, no excess reverse |
| ALG-03 | SL rejected while TP valid | follow explicit sibling failure policy; no silent loss of all protection, emit unprotected coverage |
| ALG-04 | OCO cancellation latency; shared position grows beyond parent | Native vs synthetic race scoped. A10+B10, two close10 at90/89, average100 → position0, loss210 before fees; physical RO does not enforce parent10 ownership |
| ALG-05 | 15 independent executable entries, cap2, 3 fill before cancel | overshoot3 if allowed; hard-cap controller prevents third eligible send, not erase fill |
| ALG-06 | One campaign filled10k/working15k, two simultaneous level signals | one slot for campaign, remaining budget15k; atomic slot admission prevents duplicate sends |
| ALG-07 | Iceberg/TWAP/chase target100, F40, live30 incl cancel pending | new child budget30, not60; deadline remainder explicitly retained |
| ALG-08 | Late entry after exit, grid refresh/amend, native protection displacement | Residual and old/new resources actual; attribution/protection of other alpha updated; stricter parent controller has distinct guarantee |

## 17.3 PAK / LIQ / ECOA / VAL (portfolio and public qualification)

| ID | Fixture / mutation | Expected evidence |
|---|---|---|
| PAK-01 | Three alphas request10k resource against20k simultaneously | serialized valid two accepted in simple fixture, third reject; no triple spending |
| PAK-02 | Portfolio internal cap50k, venue buying power100k | internal reject above cap even if venue feasible; reason distinct |
| PAK-03 | A funds, B no balance, transfer pending | leg at B not admitted before eligible credit; aggregate NAV conserved less fees |
| PAK-04 | Triangle receives base1.998 after fee vs gross2 | next leg max actual net qty/lot; dust retained, no theoretical output |
| PAK-05 | Two FOKs, first success second fails | first committed fill remains, residual and recovery; not atomic package |
| PAK-06 | Native matched spread partial6:3 of10:5 | matched ratio2:1, parent60%, remainder and settlement explicit |
| PAK-07 | Atomic-simulation failure at final precommit risk step | all preview resources/state/fee/liquidity/outbox rollback; postcommit compensation separate |
| PAK-08 | Firm RFQ expired/wrong account/size, public print only | no executable native quote from print; profile guard, shared scope consistent |
| LIQ-01 | Breached account cancels in multiple recovery steps | FM−100→−20 via release80 must commit when permitted; then release30→10. Cancel-effective governs release; no universal full-solvency gate |
| LIQ-02 | E1000, obligation funding/interest reduces to950, threshold970 | breach despite unchanged mark; correct posting and risk action |
| LIQ-03 | Haircut shock without price change | collateral breach may occur with unchanged economic NAV; no fake PnL |
| LIQ-04 | Isolated long10×100, M200,m=.01,f=0 | estimated mark threshold 800/9.9≈80.8081 under constant assumptions; not execution price |
| LIQ-05 | Liquidation requested close10, accessible depth4, still breached | Actual close4, remaining6, fees and risk recomputed; permitted partial recovery retained; continue or stall, never erase remainder |
| LIQ-06 | Debt recall with missing native currency, pending conversion | forced repayment/shortfall and liabilities retained; no unrelated collateral magic |
| LIQ-07 | PM hedge removal increases MMR; joint-path vs independent extremes | planner uses actual profile; no forced close hedge by simplistic gross rule |
| LIQ-08 | Deficit/debt, missing mark or no executable liquidity | Keep actual fills/cancellations/eligible obligations; safety unavailable if input missing, recovery bounded/stall explicit; no fake zero debt or invented liquidation |
| ECOA-01 | Same supplied fills, marks, profile across supported routes | financial parity all postings/IMR/fees/positions, not just final equity |
| ECOA-02 | Simple target route requests unsupported live GTC/PM | typed preflight or explicit named fallback consent; no silent execution contract change |
| ECOA-03 | Score/compact/audit and installed wheel | identical economic outcomes and required reject/safety counters; population witness |
| ECOA-04 | Mode1/4/5 earlier cutoff, future policy/market mutated | prefix decisions/trials/params unaffected; no derived cache leakage |
| ECOA-05 | Fold boundary working orders/debt | reset vs continuous semantics retained, no fictitious discharge |
| ECOA-06 | RI opportunity emitted 20 times, 3 child orders, 2 fills | stable root opportunity denominator; child counts separate, failure stages retained |
| ECOA-07 | APF independent funded mixture vs shared collateral | distinct claim/result class, actual replay required for resource interaction |
| ECOA-08 | Research vs observed fills with late correction | as-known/restated separation; first divergent decision/admission/fill/carry retained |
| VAL-01 | Independent arithmetic and injected silent hold/duplicate posting defects | mutation caught; no shared helper as oracle |
| VAL-02 | Same supported tape across pinned Nautilus and QuantBT | compare order/status/fills/fees/positions/margin where contract matches; explain differences, no fake OKX proof |
| VAL-03 | OKX/ Binance native fixtures with exact profile and input snapshot | reconcile raw venue fields/units and component differences; tolerance and missing data predeclared |
| VAL-04 | Dynamic Grid, bracket, DCA, portfolio, arb/option pilot | actual public route and required behaviors; PnL sign not acceptance criterion |
| VAL-05 | One-shot/chunk/resume and fresh/reused after failure | same supported state/watermark/RNG/queues; no session contamination |
| VAL-06 | Change marks/FX/debt/orders only | dirty cache equals full recompute; no stale risk based on positions-only key |
| VAL-07 | Same-semantics benchmark and bounded soak | host budgets, retention, cold/warm and first divergence; no skip on timeout |
| VAL-08 | Clean package install outside checkout plus three-branch integration | artifact/ABI/import proof, affected Q121/RI tests rerun, approval separate |

## 17.4 Critical interactions (not replaceable by independent unit tests)

| ID | Interaction | Expected outcome and owners |
|---|---|---|
| INT-01 | GTC reservation × fee × partial × late cancel | §8.3 with actual fee; held/released correct at effective event; OMA-03/04/07 |
| INT-02 | Trigger × gap × child delay × stale client free margin | activation/admission separate, actual rejection/working, no retrofill; 04/06/07 |
| INT-03 | Multiple native conditional activations × hard slot × rate limit | no fictional mutual exclusion; cap proof or explicit overshoot; 06/08/09 |
| INT-04 | OTO partial × split TP × SL failure × late entry × physical shared inventory | Activation scoped; protection/residual/attribution actual; native race and synthetic parent budget tested separately; 06/08/09/10 |
| INT-05 | PM risk unit × open orders × spot-in-use × borrow | no duplicate offset, correct variant/risk trace and MR8; 03/05/09 |
| INT-06 | Hedge pending cancel × partial leg × fee currency × funding | actual delta/entitlement and remaining commitments; 05/07/09 |
| INT-07 | Portfolio contention × amend × STP × close-order sequencing | No double spend/self-fill; both MAR-08 chronological branches, physical RO vs alpha scope, effective priority; 04/07/09 |
| INT-08 | Haircut × liquidation planner × partial recovery × liabilities | NAV/adjusted separation; allowed recovery despite residual breach; actual postings, stall and debt preserved; 03/05/09/10 |
| INT-09 | Isolated/cross scopes × margin add/remove × account mode migration | no leakage of collateral; correct permission and eligibility; 02/03/04 |
| INT-10 | Mark/index/last mismatch × bar replay × trigger × strategy feedback | no future data and no wrong price role; 06/07/11 |
| INT-11 | WFO repeated candidates × profile revisions × score/audit × cache | preserve method and cutoff, invalidation, no skipped economic losses; 02/11/12 |
| INT-12 | Three branches modify shared schema × installed package × RI/APF consumers | one owner, version binding, backward compatibility, re-run affected gates; 01/11/12 |

## 17.5 Family pilot matrix and evidence receipts

At least one hand-computable trace and applicable actual public-route pilot for each required family; reuse Q121 pilot registry. Actual user alpha only with approved code and data; generic policy pilot separately named. Required behavioral coverage, not profitable PnL. Directional target/reversal: post-cost constraints; Grid/DCA: reserves/slots/refresh; bracket/4TP: partial protection; sparse reactive: trigger/latency/missed; portfolio rotation: release-before-add, contention; funding/basis/calendar: carry/roll/hedge; receipt/debt: collateral/rebase/repay; options: premium/Greeks/expiry; triangle/native spread/RFQ: actual legs, residuals/quote/atomicity. A linear pilot does not certify inverse or options; a single OKX account mode does not certify Binance. Test missing source, market data, profile and capability guards, not just successful cases.

Report receipt fields: requirement ID and inherited IDs, test function/command, actual source/native/wheel/data/profile hashes, test type, exact initial state and expected/actual trace, status, first divergence and units, coverage/mutation, runtime/resource data, limitation, reviewer. No unresolved in-scope correctness debt; missing mandatory route cannot be waived by naming it optional after failing. Counts reconcile to manifest and unique actual tests.


## 17.6 BAR1M acceptance register — 48 records mới

48 rows dưới đây là requirement records, 6 families ×8. Mỗi row có thể cần nhiều branches; một actual test có thể cover nhiều rows nhưng không cộng trùng pass count. Tất cả hiện **PLANNED / ENGINE_NOT_RUN**. Các branches mới của108 rows V1 đã được sửa trực tiếp ở §§17.1–17.4, không tính lại thành records mới. Expected trace phải được viết trước implementation; oracle không import cùng margin/matching helper đang được test.

### 17.6.1 CLK — information frontier và clocks

| ID | Fixture / tác động cần phân biệt | Expected behavior và evidence | Owner |
|---|---|---|---|
| CLK-01 | Alpha1h +60 child bars; target/trailing/grid giữ cadence1h | Signal/indicator/sizing callbacks và refresh count theo contract gốc; actual qty không rebalance mỗi phút; native trigger clock riêng | 01/03/08 |
| CLK-02 | Mutation mọi minute sau cutoff của run đang có orders | Trước information frontier đã qualified, public decisions/fills được publish/ledger facts không đổi; không so final terminal-close artifact như prefix | 06/07/12 |
| CLK-03 | Thay final H/L/C/V của minute còn mở; private fill làm thiếu vốn | Client getter/callback/account, ACK/reject/amend/cancel/terminal và submit return không lộ private state trước publication frontier. Pure validation độc lập có thể trả sớm; bar-conditioned path có nhãn | 06/07 |
| CLK-04 | 1h end11:00, ready11:00.200, arrival11:00.300 | Không exact fill tại first print11:00; next-parent/open-proxy và next-eligible-minute contracts có identities và expected tapes khác nhau | 01/06/11 |
| CLK-05 | Cùng timestamp, trigger print trước child admission; child đến giữa phút | Causal phase/eligibility quyết định; không tái dùng consumed print/earlier low; current-book access chỉ theo declared model | 06/07 |
| CLK-06 | Funding/interest/expiry/timer lệch minute và cùng boundary với fill | Event đúng entitlement, as-of price và microstep; không trì tới cuối giờ hoặc dùng minute close chưa sẵn sàng; posting once | 03/06/10 |
| CLK-07 | Reactive alpha cần phản ứng sau fill; HTF-ready/timer nằm giữa phút | Current-minute-derived feedback theo frontier; independent known-data signal/timer giữ eligible schedule. Adapter boundary-only phải round up và expose migration; predeclared native graph khác client callbacks | 06/08/11 |
| CLK-08 | Warmup/carry qua parent boundary, half-open interval, ready time và chunk | Indicator chỉ dùng eligible history; không early partial parent callback, duplicate closing signal hoặc reset schedule ở chunk | 02/11/12 |

### 17.6.2 DAT — dữ liệu và độ bao phủ

| ID | Fixture / dữ liệu | Expected behavior và evidence | Owner |
|---|---|---|---|
| DAT-01 | 59 unique minutes +1 duplicate, out-of-order, unfinished last bar | Count60 không chứng minh completeness; validate exact expected intervals/unique keys/finality; incomplete parent và affected claim không PASS | 02 |
| DAT-02 | Supplied1h khác aggregation1m hoặc nguồn/price kind khác | Default giữ authoritative signal input; mismatch report; resample signal là explicit data treatment, không silently overwrite | 02/11 |
| DAT-03 | Offset15m,4h/session/DST và90s không chia được từ1m | Calendar/interval membership và timezone đúng; không i//60 chung hoặc split minute invent OHLC; unsupported temporal exactness guarded | 02/07 |
| DAT-04 | Trade, mark, index và FX lệch nhau | Mỗi role dùng đúng series; mark does not create executable volume; mark trigger không tự dùng trade extrema; proxy named và claim scoped | 02/05/10 |
| DAT-05 | Missing/stale mark giữa lúc có exposure, unexpected market-data gap | Không backfill future, không drop stress minutes bằng inner join, không ghi zero DD/risk; coverage và degraded-state behavior có lý do | 02/05/10 |
| DAT-06 | Genuine zero-trade bar, volume contracts/base/quote khác; market halted | Zero volume không là missing và không cấp fills mặc định; volume units converted once; carry/eligible risk có thể tiếp tục | 02/07 |
| DAT-07 | Revised bar/profile/data hash; cold/warm cache; overlapping input chunks | Deterministic version precedence, no duplicate market consumption, invalidate affected cache; no stale results reused by run_id alone | 02/07/12 |
| DAT-08 | Multi-leg/inverse/options with missing FX/mark/IV/debt schedule | Dependency readiness theo actual exposure/profile; last-only proxy explicit; underlying1m không chứng nhận option/PM valuation; preserve obligations | 02/05/09 |

### 17.6.3 EX1 — execution/risk semantics trên minute model

| ID | Fixture / phân biệt | Expected behavior và evidence | Owner |
|---|---|---|---|
| EX1-01 | Low minute03, entry minute20, parent low vẫn như cũ | Không retro-stop/limit trước entry; held interval và child eligibility dùng đúng suffix; old parent candle model có thể khác có giải thích | 06/07 |
| EX1-02 | SL/TP chạm ở hai phút khác nhau, rồi case cùng một phút | Hai phút có chronology xác định; cùng phút phải path/model/ambiguity flag; không tự ưu tiên TP và gọi observed exact | 07/08 |
| EX1-03 | Parent partial, attached activation, child split/retry/size adjustment | Actual activation rule theo profile; child sinh sau cause, không hưởng prior extrema/volume; shared task budget incl unknown leaves | 06/08 |
| EX1-04 | GTC/amend/cancel pending đi qua nhiều phút; late fill/report | Reserve/priority/task state không reset mỗi phút; partial/release conservation; both MAR-08 fill orderings; late known facts idempotent | 03/04/07 |
| EX1-05 | Nhiều orders/alphas chia cùng modeled volume, tiny lots, partial + residual | Shared liquidity budget; không V cho mỗi order hoặc min-lot inflation; actual fees/role/leaves reconcile; volume profile declared conditional | 07/09 |
| EX1-06 | Market/IOC/FOK/post-only/BBO request chỉ có OHLCV | Cần explicit synthetic liquidity/spread model hoặc guard affected venue claim; FOK fail không mutate; no exact maker/queue guarantee từ touched bar | 07 |
| EX1-07 | MARK trigger nhưng trade path chưa eligible, rồi native price normalization | Trigger/child admission/fill riêng; accepted child limit respected; no native clamp cho ordinary GTC; timing và price provenance đầy đủ | 06/07 |
| EX1-08 | 15 levels chạm nhiều mức,2slot, cancel race và path variants | Chọn theo registered causal policy; reachable cap/pending commitments đúng; native concurrent triggers không tự biến OCO15; không chọn deepest retrospectively | 08/09 |

### 17.6.4 R1M — MTM, economics và risk action

| ID | Numerical / state fixture | Expected behavior và evidence | Owner |
|---|---|---|---|
| R1M-01 | Fixed-fill wealth10000→10400→8200→9800; coarse endpoints | Coarse MDD2%; fine11/52≈21.153846%; same path/grid/basis conditions explicit, final NAV9800 unchanged | 03/11 |
| R1M-02 | Full rerun stops at90 vs old holdings ending60, initial100 | Fine execution MDD10% vs40% possible; no incorrect monotonic-DD assertion across different realized paths; future state rerun | 07/10/11 |
| R1M-03 | NAV100, withdrawal40, then fee6 | Raw equity decline46%; unitized performance DD10%; external flow not cost, fee is cost, fee payment not double accrual | 03/11 |
| R1M-04 | Spot+1/perp−1 cùng factor100→110→90→100, no fees/basis | Account100 constant; separate leg-extrema synthetic80 rejected as historical equity. Separate multi-asset asynchronous/joint-close scenarios | 05/09 |
| R1M-05 | Inverse face1000, collateral.1 coin, price10000→8000 | Long UPL−.025 coin, coin equity.075, reporting NAV600; short counterpart NAV1000 under same coherent FX/mark assumptions | 03/05/09 |
| R1M-06 | q10,P0=100,M0=200,MM1%; mark root8000/99; low80 close100 | Residual0 at root, H81=1.9,H80=−8; minute closes miss breach; fixed-state deduction conditional, no exact trigger time/fill inferred. Last/mark divergence both directions | 04/05/10 |
| R1M-07 | First mark gaps75; execution source/depth only partial available | Pre-fee equity−50 retained; not fictional close at root preserving800/99; actual liquidation price/depth/profile separated from mark and threshold | 07/10 |
| R1M-08 | At mark81 funding/fee2, cancellation/partial recovery after breach | H1.9→−.1 without price move; correct entitlement once; allowed recovery can remain deficient; actual financial and future order state consistent | 03/04/10 |

### 17.6.5 END — public endpoint conformance

| ID | Public surface / request | Expected behavior và evidence | Owner |
|---|---|---|---|
| END-01 | close_target_v2, pct_equity/signal_notional, fixed/equity size | Minute holdings/MTM available; original close execution/target cadence preserved; full risk action upgrade explicit; inputlev not hidden multiplier | 01/03/11 |
| END-02 | event_lifecycle_v2_next_bar_close compatibility | Freeze effective-bar-close legacy semantics for reproduction; extra valuation allowed, execution migration has separate contract identity | 01/07/11 |
| END-03 | event_lifecycle_v3_next_open and request standalone next_open_v1 | Actual V3 availability bound to wheel; reference/arrival/gap rules explicit; reserved standalone not enabled by enum alias; no silent V2/V3 conversion | 01/06/11 |
| END-04 | intrabar_bracket_v1 native/reference eligible route | Minute sequencing and original trailing-reference cadence; entry/SL/TP/reversal fees and risk use shared authority; per-event trace parity on common model | 07/08/11 |
| END-05 | Static native-event tape keyed by parent bar_index/sequence | Convert by original calendar/time contract, not reuse row index on60×data; GTC/child/revisions persist; duplicate feeds no double processing | 06/07/11 |
| END-06 | event_driven/reactive alpha with actual fill-dependent commands | New outcome generates new commands from eligible feedback; no stale tape replay; unsupported within-minute semantics clearly gated | 06/08/11 |
| END-07 | Shared portfolio, arb/package/options within actual support | Single account timeline/contention/valuation; no sum standalone curves as shared replay, no two-FOK atomic guarantee; profile/data missing scoped guard | 05/09/11 |
| END-08 | fill_replay_v1 and RI/APF downstream | Supplied facts immutable; extra minute valuation only when timestamps/ledger sufficient; diagnostic infeasibility not hidden-fill deletion; evidence scope propagated | 03/11 |

### 17.6.6 MET — metric, research và runtime integrity

| ID | Fixture / workload | Expected behavior và evidence | Owner |
|---|---|---|---|
| MET-01 | score/compact/audit + chart1h trên canonical1m | Same economics/MDD/risk counters; coarse chart không thay canonical extrema; audit knows source/coverage and retained witness | 11/12 |
| MET-02 | Chunk A[100,120], B[108,90,110]; midhour snapshot tại sealed-minute boundary, thêm mid-minute request | Global MDD25%; preserve HWM/flows/orders/carry/frontier, one-shot/segmented parity tại boundary đã qualify. Mid-minute chỉ resume nếu route serializes đủ private phase/queue/feedback; nếu chưa hỗ trợ phải guard, không fake PASS | 03/11/12 |
| MET-03 | WFO Mode1/4/5; reset vs continuous fold; gap while order live | Existing methodology/samplers preserved; complete state boundary; resolution/model selection registered before OOS; no carry reset to improve risk | 11/12 |
| MET-04 | Minute NAV, hourly/daily research returns; log undefined terminal | Separate risk/report/stat grid; correct frequency and missing handling; no automatic iid525600 annualization or finite log for nonpositive wealth | 11 |
| MET-05 | Long flat period vs active exposure; one opportunity spans60 minutes | Coverage by duration/exposure and censored orders explicit; no minutely duplicate opportunity/independent-sample count; capital-time integration uses Δt | 03/11 |
| MET-06 | Same fixture under registered path/arrival models, plus holdout | Scenario sensitivity labeled, not confidence interval/global bound; no favorable path selection or future-derived RNG changes to earlier prefix | 07/11/12 |
| MET-07 | Permute simultaneous mark columns, independent worker order, retries | Joint-close batch invariant to irrelevant order; actual causal async events remain distinct; cache/RNG/state isolation and duplicate event idempotency | 05/09/12 |
| MET-08 | Cold/warm prepared1m, native/FFI calls, increasing horizon/orders | Measured wall/RSS/copies/callbacks/output with same semantic tuple; no per-trial load/aggregate or per-minute Python unless requested; no unsafe skip losing MDD/risk | 07/11/12 |

### 17.6.7 Minimum fixture packs và golden journal

| Pack | Nội dung tối thiểu | Chứng minh được / không chứng minh được |
|---|---|---|
| B1M-SYN-CLOCK | 4m parent/four1m exact rows, 1h60 unique children, source/availability delays, duplicates và unfinished bars | Interval/readiness/no-leakage boundary; không chứng minh exchange latency |
| B1M-SYN-ORDER | 30–120 minutes hoặc đủ parent boundary, GTC/trigger/bracket/partial/cancel, current/in-flight initial state, registered within-minute paths | Lifecycle/margin/volume invariants trên model; không queue calibration |
| B1M-SYN-RISK | Fixed-fill MDD/flow/FX fixtures, mark divergence, funding boundary, gap và partial recovery | Independent economics và state transition; không full venue liquidation fidelity |
| B1M-SYN-PORT | 2–4 instruments/alphas, exact hedges, coherent joint marks, stale FX, shared resources và package failure | Account conservation/contention/attribution; không xác nhận real spread executable |
| B1M-OBS | Một số contiguous1m windows có trades-OHLC, mark/index/FX/carry đúng actual profile; dài đủ signal warmup và behaviors | Data adapter/route integration; short windows không đủ thống kê profitability/rare-tail calibration |

Không bắt buộc L2 để nghiệm thu các BAR1M contracts. Existing Q121/OMA orderbook acceptance vẫn dùng short adequate L1/L2/trade slices khi claim liên quan queue/depth. BTC/ETH là ưu tiên thu thập của người dùng, không hardcode core; BETH/receipt/pair chỉ khi actual strategy/profile cần cùng valid instrument definition. 4 alpha đã archive có thể được reuse làm pilots nếu source/run/data manifests đầy đủ; classify actual routes trước, không tự gán chúng vào bốn archetypes hay bịa kết quả.

**Coverage rule:** mini series đủ nghiệm thu cơ chế khi có đủ các boundaries được test. Muốn report1m MDD/risk cho toàn bộ backtest12tháng thì cần input1m/risk-role coverage cho toàn exposure horizon đó hoặc phải báo phần thiếu/approximate. Không suy kết quả cả12tháng từ vài ngày1m. Prehistory có thể dùng higher-timeframe bars cho indicators nếu đúng signal contract; active holdings/risk window vẫn cần dữ liệu phù hợp. Sparse financial tests dài ngày không cần full L2 nhưng không được skip unknown risk intervals rồi gọi exact.

Golden journal tối thiểu cho actual engine tests: `event_key`, source interval/role/availability, account before/after, mark+FX refs, position/cost basis, working/conditional/in-flight revisions, reservation/IMR/MMR, trigger/normalization/admission reason, accepted constraint, fill/fee/carry posting IDs, feedback frontier, metric HWM and coverage. Assert first divergence; final NAV giống nhau không đủ để pass. Failing mutation phải chỉ đúng field mà mutant vi phạm, không merely compare result với chính helper đang test.

### 17.6.8 Ma trận chạy và tiêu chí dừng

Mỗi row evidence có: requirement IDs, source/native artifact, public route, profile, scope, signal/execution/risk/report clocks, data/path/seed identity, expected golden ref, actual receipt, status/run time/resource costs và limitation. `NOT_RUN`, `BLOCKED_DATA`, `UNSUPPORTED` và `SCENARIO_ONLY` không gom vào passed. Reference §18 là lane riêng.

Chạy theo tầng: pure independent oracles → affected finance/scheduler/matching fixtures → actual installed public endpoints → targeted real-data adapter pilots → performance/integration on approved candidate. Broaden tests chỉ khi phát hiện risk còn mở hoặc cần inherited gate; không lặp toàn benchmark/retune vì mới có data1m. Có thể reuse một trace cho nhiều requirement nếu semantics tương đương và crosslinks rõ. Nghĩa vụ bất biến: nghiệp vụ đúng trong scope công bố, no leakage tại declared information frontier, no ledger duplication, không âm thầm đổi alpha hoặc nâng fidelity claim.

## 17.7 V1.2 — COR final interaction register (16 records)

Approved audit cases expand inherited rows; not 16 confirmed bugs. Each test must assert actual public route where relevant, before/after coherent state, order revisions, expected outcomes and first divergence. Native-specific expected fields/quantities need profile evidence; synthetic counterexample qualifies only its own contract. Same fixture may cross-reference old IDs without counting additional independent tests.

| ID | Input / adversarial mutation | Expected evidence | Owner / inherited refs |
|---|---|---|---|
| COR-01 | Futures-mode spot-margin policy transition: existing debt/position, opening GTC, dormant child, due interest | Distinct scheduled/effective/cleanup boundaries; preserve legal position/debt and closing actions; new/increasing child fails; release only canceled effective; unaffected products continue | 02/04/06, POL-02/03, TRG-03 |
| COR-02 | Eligible non-PM cross long option premium100 fee2 cash1000; value included, risk numerator excludes qualified component; short side and PM control | Cash898, option100, NAV998 at same mark; long IM/MM0 only qualified profile; short/non-PM no fictitious offset; E_econ1000/E_liq400/R500 fixture breach; expiry/ADL boundary | 02/03/05/10, PMR/LIQ |
| COR-03 | Attempt account/position-mode migration with pending orders, positions and debt; then supported clean case | Reject/keep old scope unless prerequisites and effect verified; no teleport funds or forced flatten; unchanged NAV at pure mapping change | 02/03/09, INT-09 |
| COR-04 | OKX cross-hedge before/after 2026 profile, ordinary positions and orders; isolated/Binance control | Correct qualified IM/MM recalculation, no retroactive fills or PnL; scoped rollout unknown blocked | 02/04/05, MAR-03/POL-02 |
| COR-05 | Own master/subaccount orders compete with external orders; independent collateral and unrelated master controls | STP uses actual group, no self-fill, only effective cancellations release own scope; no sharing cash across subaccounts | 07/09, MTX/INT-07 |
| COR-06 | Book external2, own2, external3; incoming qty5 FOK/non-FOK modes; invalid cancel-both FOK; fault injection | No partial FOK; native mode-specific lifecycle/cancel side effects, exact rejected combo; all uncommitted preview state restored, allowed record/rate-counter effects remain | 07/09/12, MTX/PAK-07 |
| COR-07 | Breach solved by cancellation, partial reduction, qualified venue takeover, then no support/deficit case | Separate matching/settlement channels; no fictitious CLOB fill at root; actual partial/remaining debt, only allowed recovery/settlement | 05/10, LIQ-01/05/08 |
| COR-08 | Fee reserve before breach; reduction/clearance fee bills duplicate/revision; insurance unknown | Estimated requirement not expense; actual charge once; retain deficit unless explicit qualified settlement | 03/10, LIQ-08 |
| COR-09 | Minute volume100, accessible at arrival3, qty10 IOC/FOK, later liquidity97 | IOC3/cancel7, FOK0 under specified model, no using later budget; GTC can rest and later fill | 07/08, EX1/MTX |
| COR-10 | Two working orders repeatedly touch same modeled phase budget5 | Total fills <=5 for that opportunity; no refresh from same source; new eligible budget only on explicit event | 07/08, EX1/MET |
| COR-11 | Synthetic bid/ask with crossing and resting remainder, limit and post-only, model fees | Price within limit, correct modeled role, no double spread/impact, synthetic label F1 not F2 | 07/12, MTX/EX1 |
| COR-12 | Entry10/TP4/SL6 same minute, sequential vs sealed batch, synchronous command response and late feedback | Client-known snapshots10/6/0 vs one sealed0; no future state leak, no order generated at delivery consuming past path; preserve physical facts | 06/11, CLK/EX1 |
| COR-13 | Signal/execution HTF, risk valuation finer or coarse; event funding/haircut/mark inside interval | Process mandatory due events in correct phase even when no fine periodic risk; valuation-only discrepancy not liquidation mutation | 04/05/06/10, CLK/R1M |
| COR-14 | Atomic quote debit100/base credit100 vs real committed adverse events | No drawdown from uncommitted internal posting; path100/110/80/95/98 MDD30/110 vs endpoints2%; proper HWM/flows/terminal | 03/10/11, R1M/MET |
| COR-15 | Two alphas request last resource in minute, grid pending cancel and shared quantity budget | Serialized/arbitrated feasible acceptance, no double spend, actual slot/exposure; consistent capital-time and conditional rejection denominator | 03/08/09/11, PAK/INT |
| COR-16 | Coarse vs BAR1M candidate study, fine winner audit with adverse result | Distinct metric/plan identity, no mixed ranking, no silent rescore; explicit fine selection plan and causal role; retained losing/terminal candidates | 11/12, ECOA/MET |

## 17.8 V1.2 — SDK and default-performance register (16 records)

API names/commands finalized at OMA-01 from actual repository rules. If a route cannot provide requested behavior, assert typed preflight and capability row; that does not satisfy required executable route. Run installed wheel outside checkout and supported platform/core-native combinations, plus inherited Q121/RI tests; no fake docs-only pass. No need exhaustive cross product; critical pairs above explicitly required.

| ID | Input / test | Expected evidence | Owner |
|---|---|---|---|
| SDK-01 | Approved source, scoped/ancestor rules, docs index, symbols and wheel inventory | Actual path/hash/status receipts and discrepancies; missing rules access handled; no source claims from cached README | 01/12 |
| SDK-02 | Existing factory/backtest/simulate/import calls, positional + keyword signatures and defaults vs snapshot | Omitted option unchanged except separately approved documented fix; no new required input or import; canonical route identity stable | 01/11/12 |
| SDK-03 | Equivalent typed config/legacy aliases, units fee round-trip/one-way, slippage bps/fraction, lot/multiplier and NAV×fraction | One normalization with explicit precedence; legacy valid callers preserved; conflicts new fields fail; no extra leverage or double fees | 03/04/11 |
| SDK-04 | Config omitted/explicit/inherited/disabled, conflicting overrides, policy vs retention vs backend | Deterministic resolved plan, no hidden change of semantics; feedback contract and field provenance visible | 06/11 |
| SDK-05 | Default WFO Modes1/4/5 / evaluator, no lower data supplied; instrument file exists | Lower-data loads/preparation/extra minute loops=0 attributable to BAR1M, existing required checks remain; unchanged method/metric/trial schedule | 11/12 |
| SDK-06 | Default RI quick/research/full report and APF archive read; fine telemetry absent | Engine replay calls=0, no hidden loader; output unavailable+reason, useful partial report; explicit replay request separate | 11/12 |
| SDK-07 | Existing endpoint with explicit resolution + data; then extraneous minute data without opt-in | Same factory/run method, only declared role inputs consumed; unused input explicit, no auto upgrade; independent clocks | 07/11 |
| SDK-08 | Explicit BAR1M in WFO and dev shortlist; score/compact/audit | Same plan inherited by applicable evaluations; prepared reuse, same metric contract/lineage; no per-trial download; default unaffected | 11/12 |
| SDK-09 | Unsupported backend/route/data/feedback; `auto` and explicit backend; missing mark | Exact capability resolution or actionable failure; no silent coarse fallback/force backend or fake observed claim; consent for named alternate | 07/11 |
| SDK-10 | Same canonical result across reporting/notebook/portal, new fine metrics and risk numerator unavailable | Existing result helpers/imports/schema readable; typed null/reason, named metric scope; no replacement of old MDD/default objective or extra account calculator | 03/05/11 |
| SDK-11 | Legacy input accepted/normalized, invalid order vs invalid config, unknown native protocol | Distinct existing error taxonomy; business rejection retained as outcome; no engine error successful score; public/schema/ABI negotiation | 03/04/09/11 |
| SDK-12 | Cache warm/cold, earlier fold access, fine audit after coarse winner, profile/revision change | Exact plan/field/data/role identity and consumer rechecks; no broader usage rights, no mutable re-label, affected evidence invalidated | 09/11/12 |
| SDK-13 | Default fast-path cold/warm benchmark vs same-semantic baseline plus explicit fine workload | No extra 1m processing when off; budgets pinned, callbacks/bytes/RSS/repeats; separate fine cost, no claim equal speed for different workload | 11/12 |
| SDK-14 | Diff public contracts/docs vs baseline; proposed breaking default/signature or bug correction | Approved semantic change record, migration/compat reader, rollback, affected tests and reviewer; no undocumented behavior change | 01/11/12 |
| SDK-15 | Clean installed package executes all changed docs snippets and existing smoke; known old result/config archive | Docs signature/units/defaults and code agree, correct native pair, no mirror/private import, migration evidence and limitations | 01/11/12 |
| SDK-16 | All three branches integrated; changed shared resolution/ledger contract, re-run dependency graph | Source/wheel hashes, source-bound rules, actual inherited Q121/RI and OMA gates, default resource tests; no silent scope reduction, release permission separate | 12 |

Acceptance counts distinguish records, executable test functions, assertions, reference probes, blocked/unsupported and profile-certified rows. Multiple rows may reference one actual test; retain evidence mapping. Default-off tests include lower data absent, present but unused, requested fine without required data, and explicit qualified request. SDK tests extend actual endpoint test suites, no private helper-only coverage. BAR1M performance optimization never erases original correctness fixes or future-data tests.

<a id="oma18"></a>
# 18. Numerical reference oracles và giới hạn chứng minh

## 18.1 Independent arithmetic, not engine tests

Trong V1.1 đã chạy lại script dưới đây trên independent synthetic fixtures: **33/33 probes pass**. Probe liquidation cũ chỉ so hai dạng của cùng công thức đã được thay bằng balance-sheet headroom tại80 và81; exact root residual bổ sung ở §18.2. Script không import QuantBT hoặc Nautilus; không đọc market/venue/private data; không chứng minh API, native backend, actual queue, margin policy completeness, actual admission, liquidation hoặc real-alpha results. Mỗi probe chỉ kiểm đại số của assumptions ghi ở §§5–13. In particular, hedge max/sum comparison uses the same notional basis in a simple example, and the isolated threshold equation assumes constant allocated margin, no additional charges/flows, flat maintenance rate and linear long exposure. Actual venue application is a separate test. Reviewer should retain independent expected values, not turn this code into shared implementation.

```python
"""Independent arithmetic probes. Not QuantBT engine or venue validation."""
from decimal import Decimal as D
from itertools import product

checks = []

def check(name, actual, expected):
    assert actual == expected, (name, actual, expected)
    checks.append(name)


def im_net(q, b, s, lev):
    return max(q+b, -q+s)/lev


def im_abs(q, b, s, lev):
    return max(abs(q+b), abs(q-s))/lev


def spot_use(s, d, cap):
    if s > 0 and d < 0:
        return min(s, -d, cap)
    if s < 0 and d > 0:
        return -min(-s, d, cap)
    return D(0)


def walk_asks(asks, limit, qty, fok=False):
    # Independent simple price/qty fixture, no venue matching/queue assertion.
    leaves = qty
    fills = []
    for p, a in asks:
        if p <= limit and leaves > 0:
            q = min(leaves, a)
            fills.append((p, q))
            leaves -= q
    if fok and leaves:
        return [], qty
    return fills, leaves


check('NAV unchanged by lock', D(15000)+D(5000), D(20000))
check('haircut collateral before', D(100)*10*D('.8'), D(800))
check('haircut collateral after', D(100)*10*D('.5'), D(500))
check('borrow principal neutral', D(1100)-100, D(1000))
check('accrual and pay', (D(1100)-100-5, D(1095)-100), (D(995), D(995)))
check('equity_fraction .5', D(20000)*D('.5'), D(10000))
check('equity_fraction 2.5', D(20000)*D('2.5'), D(50000))
check('15 order IM', im_net(D(0), D(375000), D(0), D(5)), D(75000))
check('13 leaves plus two filled', im_net(D(50000),D(325000),D(0),D(5)),D(75000))
check('replenished 15 leaves plus two filled', im_net(D(50000),D(375000),D(0),D(5)),D(85000))
check('4 theoretical slots', D(20000)*5//25000,D(4))
check('opposing net order IM',im_net(D(0),D(100000),D(100000),D(5)),D(20000))
check('signed vs absolute interval endpoints', all(im_net(D(q),D(b),D(s),D(5))==im_abs(D(q),D(b),D(s),D(5)) for q,b,s in product(range(-4,5),range(5),range(5))), True)
check('simple hedge max versus sum', (D(max(50000,50000))/5,D(50000+50000)/5),(D(10000),D(20000)))
trace = [(0,0),(0,50000),(10000,40000),(10000,40000),(10000,25000),(35000,0)]
check('partial cancel total IM', [im_net(D(q),D(b),D(0),D(5)) for q,b in trace],list(map(D,[0,10000,10000,10000,7000,7000])))
check('partial cancel free', [D(20000)-im_net(D(q),D(b),D(0),D(5)) for q,b in trace],list(map(D,[20000,10000,10000,10000,13000,13000])))
check('linear buy OL',D('12.5')*max(D(2000)-1980,0),D(250))
check('linear sell OL sign',D('12.5')*max(D(1980)-2000,0),D(0))
check('inverse current IM', D(1000)/8000/5,D('.025'))
check('inverse long UPL', D(1000)*(D(1)/10000-D(1)/8000), D('-.025'))
check('tier boundary', D(50000)*D('.01')-250,D(250))
check('tier after', D(70000)*D('.01')-250,D(450))
check('spot-in-use signs', [spot_use(D(s),D(d),D(2)) for s,d in [(5,-3),(-5,3),(5,3)]],[D(2),D(-2),D(0)])
mr = max(max(100,20,120)+10+20+5+15,200)
check('MR minimum charge', mr,200)
check('MR8 separated IM/MM', (D(mr)+30,D('1.3')*mr+60),(D(230),D(320)))
check('remaining actual delta', D(100000)-40000,D(60000))
asks=[(D(100),D(2)),(D(101),D(3)),(D(103),D(4))]
fills,leaves=walk_asks(asks,D(101),D(6))
q=sum(q for _,q in fills)
check('eligible depth and leaves',(q,leaves),(D(5),D(1)))
check('VWAP',sum(p*q0 for p,q0 in fills)/q,D('100.6'))
check('FOK no partial',walk_asks(asks,D(101),D(6),True),([],D(6)))
check('child budget',D(100)-40-30,D(30))
check('synthetic TP allocation and actual remainder',(D(40)/4,D(40)-10),(D(10),D(30)))
def isolated_headroom(p):
    return D(200)+D(10)*(p-D(100))-D('.01')*D(10)*p
check('isolated balance-sheet signs', (isolated_headroom(D(80)),isolated_headroom(D(81))),(D(-8),D('1.9')))
check('capital-normalized illustrative PnL',D(20000)*D('.2673')/75000,D('.07128'))
print(f'{len(checks)}/{len(checks)} independent arithmetic probes passed')
for name in checks: print('PASS',name)
```

Observed local stdout:

```text
33/33 independent arithmetic probes passed
PASS NAV unchanged by lock
PASS haircut collateral before
PASS haircut collateral after
PASS borrow principal neutral
PASS accrual and pay
PASS equity_fraction .5
PASS equity_fraction 2.5
PASS 15 order IM
PASS 13 leaves plus two filled
PASS replenished 15 leaves plus two filled
PASS 4 theoretical slots
PASS opposing net order IM
PASS signed vs absolute interval endpoints
PASS simple hedge max versus sum
PASS partial cancel total IM
PASS partial cancel free
PASS linear buy OL
PASS linear sell OL sign
PASS inverse current IM
PASS inverse long UPL
PASS tier boundary
PASS tier after
PASS spot-in-use signs
PASS MR minimum charge
PASS MR8 separated IM/MM
PASS remaining actual delta
PASS eligible depth and leaves
PASS VWAP
PASS FOK no partial
PASS child budget
PASS synthetic TP allocation and actual remainder
PASS isolated balance-sheet signs
PASS capital-normalized illustrative PnL
```

The 156 inherited V1.1 requirements and 32 V1.2 additions in §17 are acceptance records (some require multiple tests; some extend existing Q121 IDs). Các reference probes ở §18 không phải acceptance receipts. Do not add them to an engine pass count, and do not count the same actual test repeatedly across Q121/RI/OMA. Next: OMA-01 source reproduce, OMA-03/04 actual resource and margin traces, OMA-06/07 actual trigger and matching trace, OMA-12 independent artifact qualification.

## 18.2 BAR1M: 19 reference probes độc lập, phạm vi chứng minh hữu hạn

Script hoàn chỉnh dưới đây dùng `Fraction` để giữ các expected values chính xác, không cần market data hoặc package QuantBT. 19/19 probes đã chạy thành công trong lần cập nhật V1.1. Chúng gồm MDD/refinement, flows, inverse/FX, coherent hedge, liquidation headroom/gap/carry, accidental rebalancing, chunk HWM, aggregation/completeness và các explicit timing truth tables. Các phép so keys/tập hợp chỉ minh họa invariant; chưa test scheduler hoặc parser thực tế. Bộ52 probes của V1.1 không thay các acceptance requirements; V1.2 bổ sung §18.3.

Probe FOK ở §18.1 chỉ kiểm price/quantity toy function, không chứng minh rollback của mutable book/ledger/outbox; MTX/INT thực phải kiểm đầy đủ. Probe threshold ở đây kiểm độc lập equity-minus-maintenance và dấu hai phía root; không dùng scalar root để thay liquidation execution.

```python
"""Toy independent economic/reference fixtures; not QuantBT tests or venue evidence."""
from fractions import Fraction as F
import json

def dd(path):
    peak=path[0]; worst=F(0)
    for x in path:
        assert peak>0 and x>0
        peak=max(peak,x)
        worst=max(worst,1-x/peak)
    return worst

results=[]
def check(case,actual,expected):
    assert actual==expected,(case,actual,expected)
    def show(x):
        if isinstance(x,F): return {"exact":str(x),"decimal":float(x)}
        if isinstance(x,tuple): return [show(y) for y in x]
        return x
    results.append({"id":case,"expected":show(expected),"actual":show(actual),"status":"PASS"})

# Positive fixed wealth, no flows, exact same path at retained times.
check("BAR1M-REF-01 nested sampled MDD",(dd(list(map(F,[100,105]))),dd(list(map(F,[100,110,90,105]))),dd(list(map(F,[10000,9800]))),dd(list(map(F,[10000,10400,8200,9800])))),(F(0),F(2,11),F(1,50),F(11,52)))
# Same OHLC, distinct temporal paths; two scenarios, not a universal bound theorem.
check("BAR1M-REF-02 same OHLC unknown extrema order",(dd(list(map(F,[100,110,90,105]))),dd(list(map(F,[100,90,110,105])))),(F(2,11),F(1,10)))
# Withdrawal burns 40 units at NAV 1; subsequent fee 6 is economic loss on 60 units.
check("BAR1M-REF-03 raw vs unitized DD",(dd(list(map(F,[100,60,54]))),dd([F(1),F(1),F(54,60)])),(F(23,50),F(1,10)))
# A simple spot + linear short share a synchronized risk factor.
joint=[F(100)+(p-100)-(p-100) for p in map(F,[100,110,90,100])]
independent_extreme=F(100)+(F(90)-100)-(F(110)-100)
check("BAR1M-REF-04 synchronized hedge vs independent extrema",(dd(joint),independent_extreme),(F(0),F(80)))
# Inverse long UPL in BTC and wallet FX must both update.
p0,p1,face,wallet=F(10000),F(8000),F(1000),F(1,10)
upl=face*(1/p0-1/p1)
check("BAR1M-REF-05 inverse account FX",(upl,(wallet+upl)*p1),(F(-1,40),F(600)))
# Equal face short offsets the USD value change of the coin wallet in this fixture.
upl_short=-face*(1/p0-1/p1)
check("BAR1M-REF-06 inverse wallet hedge joint mark",(wallet+upl_short)*p1,F(1000))
# Independent balance sheet, rather than root formula vs rewritten same formula.
root=F(8000,99)
def headroom(p,fee=F(0)):
    equity=F(200)+10*(p-100)-fee
    maintenance=F(1,100)*10*p
    return equity-maintenance
check("BAR1M-REF-07 liquidation root residual and signs",(headroom(root),headroom(F(81))>0,headroom(F(80))<0),(F(0),True,True))
# Mark closes miss low; mark trough proves a breach for constant holdings/threshold,
# but actual breach time and liquidation fill remain unknown from OHLC alone.
check("BAR1M-REF-08 close-safe low-breach",(headroom(F(100))>0,headroom(F(80))<0),(True,True))
# First observed mark gaps below theoretical root: filling at root recovers fictional capital.
check("BAR1M-REF-09 gap loss",(F(200)+10*(F(75)-100),F(200)+10*(root-100)),(F(-50),F(800,99)))
# Cashflow at a boundary can create risk breach without a price move.
check("BAR1M-REF-10 fee/funding boundary breach",(headroom(F(81)),headroom(F(81),F(2))),(F(19,10),F(-1,10)))
# Rebalance is an action: holding 0.5 units vs restoring 50% NAV every minute differs.
# Initial NAV100, buy .5 at100 -> cash50. Price110 ->NAV105. Minute rebalance
# to50% sells1/44 units, cash52.5, quantity21/44. Next price100.
check("BAR1M-REF-11 ffilled weight causes extra trading",(F(50)+F(1,2)*100,F(105,2)+F(21,44)*100),(F(100),F(2205,22)))
# Executing a stop in finer replay can reduce MDD; this is not a refinement theorem.
check("BAR1M-REF-12 changed execution not nested path",(dd(list(map(F,[100,60]))),dd(list(map(F,[100,90,90])))),(F(2,5),F(1,10)))
# Streaming MDD combines cross-boundary peak and trough as well as local MDD.
a=list(map(F,[100,120])); b=list(map(F,[108,90,110]))
combined=max(dd(a),dd(b),1-min(b)/max(a))
check("BAR1M-REF-13 streaming high-watermark",(combined,dd(a+b)),(F(1,4),F(1,4)))
# A four-minute parent is aggregated from four complete one-minute children.
# [open, high, low, close, volume], from the same declared price series.
rows=[list(map(F,r)) for r in [(100,102,99,101,10),(101,105,100,104,20),(104,104,96,97,30),(97,103,95,102,40)]]
aggregate=(rows[0][0],max(r[1] for r in rows),min(r[2] for r in rows),rows[-1][3],sum(r[4] for r in rows))
check("BAR1M-REF-14 parent OHLCV aggregation",aggregate,(F(100),F(105),F(95),F(102),F(100)))
# A missing minute can leave plausible OHLC values; cardinality/completeness remains false.
check("BAR1M-REF-15 incomplete parent stays incomplete",(len(rows[:2]+rows[3:])==4,set([0,1,1,3])==set(range(4))),(False,False))
# Trade price is not an authorized substitute for mark in the risk equation.
check("BAR1M-REF-16 mark versus trade risk",(headroom(F(81)),headroom(F(79))),(F(19,10),F(-179,10)))
# Same wall timestamp: these are explicitly assumed causal phases, not market observations.
# A book event at phase1 precedes child admission at phase5. Phase6 follows it.
arrival_key=(F(60),5)
check("BAR1M-REF-17 event-phase eligibility",((F(60),1)>arrival_key,(F(60),6)>arrival_key),(False,True))
# Parent interval ends at minute4 but final child information arrives at4.2;
# the minute4 open print cannot be used for an order only known at4.2.
parent_ready=max(F(4),F(21,5))
check("BAR1M-REF-18 parent readiness versus next-open",(parent_ready,F(4)>=parent_ready,F(5)>=parent_ready),(F(21,5),False,True))
# Same full-minute low90, but in A it occurred before admission and in B after.
# At admission (second15) both synthetic paths are at100. Remaining path differs.
remaining_a=list(map(F,[100,110,100])); remaining_b=list(map(F,[100,90,100]))
check("BAR1M-REF-19 post-admission low matters",(min(remaining_a)<=95,min(remaining_b)<=95),(False,True))
print(json.dumps({"scope":"STANDALONE_REFERENCE_ONLY","engine_test":False,"market_test":False,"count":len(results),"passed":len(results),"records":results},ensure_ascii=False,indent=2))
```

### Kết quả reference đã quan sát

| Probe | Local result |
|---|---|
| BAR1M-REF-01 nested sampled MDD | PASS |
| BAR1M-REF-02 same OHLC unknown extrema order | PASS |
| BAR1M-REF-03 raw vs unitized DD | PASS |
| BAR1M-REF-04 synchronized hedge vs independent extrema | PASS |
| BAR1M-REF-05 inverse account FX | PASS |
| BAR1M-REF-06 inverse wallet hedge joint mark | PASS |
| BAR1M-REF-07 liquidation root residual and signs | PASS |
| BAR1M-REF-08 close-safe low-breach | PASS |
| BAR1M-REF-09 gap loss | PASS |
| BAR1M-REF-10 fee/funding boundary breach | PASS |
| BAR1M-REF-11 ffilled weight causes extra trading | PASS |
| BAR1M-REF-12 changed execution not nested path | PASS |
| BAR1M-REF-13 streaming high-watermark | PASS |
| BAR1M-REF-14 parent OHLCV aggregation | PASS |
| BAR1M-REF-15 incomplete parent stays incomplete | PASS |
| BAR1M-REF-16 mark versus trade risk | PASS |
| BAR1M-REF-17 event-phase eligibility | PASS |
| BAR1M-REF-18 parent readiness versus next-open | PASS |
| BAR1M-REF-19 post-admission low matters | PASS |

**Evidence count V1.1:** base33/33 + BAR1M19/19 =52/52 reference probes; QuantBT native/public engine tests0; venue fixture tests0; real-alpha reruns0. V1.2 thêm §18.3. `PASS` của reference nghĩa đúng expected fixture, không là chứng nhận profile/native scheduler. Implementation agent phải chuyển assumptions thành independent golden traces qua public installed routes ở §17, giữ expected oracle độc lập với implementation.

## 18.3 V1.2 — Additional independent arithmetic and contract truth tables

Các probes dưới đây là stand-alone examples, không import QuantBT, không gọi venue hoặc chứng nhận SDK. Chúng khóa expected money/quantity values và counterexamples dùng ở §17.7–17.8. Truth tables là synthetic contract illustration, không thay executable tests of scheduler/STP/SDK dispatch. Reviewer giữ independent oracle, không reuse cùng calculator làm expected và actual của engine.

```python
from fractions import Fraction as F
checks = []
def check(name, actual, expected):
    assert actual == expected, (name, actual, expected)
    checks.append(name)
    print('PASS', name)

# Contract fixtures, no current venue parameter inference.
check('COR premium cash and NAV', (1000-100-2,1000-100-2+100), (898,998))
check('COR distinct liquidation numerator', (400-500,F(400,500),1000-500), (-100,F(4,5),500))
# Flat fixed marks, no economic event: illustrative hedge-side sum vs max.
long=short=50000
check('COR rule-only IM and NAV', ((long+short)//5,max(long,short)//5,20000), (20000,10000,20000))
# Hypothetical liquidation fee included as reserve, actual bill posted once.
seen=set(); cash=F(1000)
for bill, amount in [('L1',10),('L1',10),('L2',5)]:
    if bill not in seen:
        cash-=amount; seen.add(bill)
check('COR actual fee dedup', cash, 985)
# A synthetic immediate opportunity, not inference from total bar volume.
request=10; arrival=3; later=97
check('COR IOC FOK arrival', (min(request,arrival),request-min(request,arrival),request if arrival>=request else 0), (3,7,0))
# Shared phase budget across different orders and repeat touches.
remaining=5; fills=[]
for wanted in [4,4,4]:
    take=min(wanted,remaining); fills.append(take); remaining-=take
check('COR shared phase budget', (tuple(fills),remaining), ((4,1,0),0))
# Illustrative external depth vs own maker excluded, not venue atomicity test.
external=[2,3]; own=2
check('COR external eligible quantity', (sum(external),sum(external)+own), (5,7))
# Client feedback view after each delivered message vs sealed batch.
q=0; observed=[]
for delta in [10,-4,-6]:
    q+=delta; observed.append(q)
check('COR feedback truth table', (tuple(observed),q), ((10,6,0),0))
# Drawdown on committed positive wealth observations only.
def mdd(values):
    peak=values[0]; worst=F(0)
    for v in values:
        peak=max(peak,v); worst=max(worst,1-F(v,peak))
    return worst
check('COR coherent economic MDD', (mdd([100,98]),mdd([100,110,80,95,98]),mdd([100,100])), (F(1,50),F(3,11),0))
check('COR margin capital time', sum(r*dt for r,dt in [(5000,F(1,2)),(2000,F(1,2))]), 3500)
# Canonical fee and allocation unit examples, assuming declared legacy convention.
check('SDK fee bps and roundtrip', (F(2,10000),F(4,10000)/2,F(5,2)/10000), (F(1,5000),F(1,5000),F(1,4000)))
check('SDK NAV sizing vs capacity', (20000*F(1,2),20000*5), (10000,100000))
# Explicit policy availability truth table (not actual API/resolver).
check('SDK opt-in truth table', tuple(bool(requested and available) for requested,available in [(False,False),(False,True),(True,True),(True,False)]), (False,False,True,False))
print('TOTAL',len(checks))
```

V1.2 reference evidence: 13 new probes in this script, plus base33 and BAR1M19. Reference run status recorded in §20.8 after executing exact fenced scripts. No claim these assertions exercise actual OMA implementation. Last truth table only shows authorization to consume lower data; true request with missing data must fail preflight/explicit partial scope, not silently fall back. Existing fee conversion and sizing test only apply under bound legacy convention. Full policy transitions, actual scope admission, feedback, matching, atomicity, version checks, installed SDK and performance require independent engine tests and profile fixtures.

<a id="oma19"></a>
# 19. Governance, integration, report và release gates

## 19.1 Three-branch integration protocol

- Maintainer pins approved base SHA and worktree for OMA; Q121 and RI may continue. Record actual tips, contract versions and allowed file owners; do not branch from a guessed moving main/dev or alter existing agent work. No destructive checkout/reset/stash/clean. Identify already implemented work and reuse with receipts.
- Freeze `shared_contract_registry.json`, source binding and `release_capability_matrix.json` at OMA-01. Use Q121 canonical manifests and evidence registry; add OMA rows rather than independent authoritative schemas. Shared interface changes proposed as small versioned changes reviewed by designated owner; coordinate merge order with affected branches. OMA owns profile rule specification and qualification; Q121 designated owners implement/review shared ledger, risk, order and scheduler primitives. RI consumes only versioned evidence. If one agent is designated for two owners, still keep logical boundaries.
- No separate speculative fork of matcher/account/risk structs; use feature branches and existing PR/review rules. Freeze the tuple(s) being tested, rebase/integrate only with authorized workflow, rerun impacted tests on integrated candidate. Separate code implementation from semantic-default changes; explicit compatibility, deprecation and migration. Existing proofs tied to source/artifact/data/profile hashes, never carry PASS forward by label alone.
- Impact map: order identity/schema → scheduler, matching, reservations, feedback, replay and reporting; rule/valuation/FX/debt changes → resource previews, margin/risk, postings, metrics, APF and WFO; timing/availability changes → leakage/trigger/fill/RI tests; result/retention changes → consumers, installed package, population witnesses and audit parity. Change only affects evidence that actually depends on it, but unresolved impact is a blocker. Run inherited Q121/RI gates for the affected capability, not only OMA tests.
- Review precommit vs postcommit explicitly. A code rollback/feature disable is not undo of actual historical fills. Keep immutable old profile/result versions and known-bug reproduction. Legacy reproduction may be a named mode; it must not be promoted as venue-feasible. Unknown or failed scope is reported as such; no changing required rows to optional to reach PASS.

## 19.2 Handoff artifacts (source-bind names and reuse existing registries)

| Artifact / extension | Acceptance purpose | Earliest owner |
|---|---|---|
| Baseline + source binding + source census | Exact imports, actual path/line, native artifact, existing behavior, first divergence | 01 |
| Shared contract registry + release capability matrix | Named owner per change; account × instrument × order × runtime × evidence scope | 01/02 |
| Policy provenance + native field/operation map | Effective vs known time, jurisdiction, price/quantity and raw field roles; conflicts and missing data | 02 |
| Resource/risk/admission golden traces | Money/qty/units, pre/post snapshots, risk components, duplicate-cost checks | 03/04/05 |
| Conditional/matching/contingency transition tables | Registration, admission, child identity, timing, cancel effective, priority, actual fills | 06/07/08 |
| Portfolio/package and risk-action fixtures | Intermediate states, resource contention, cancellation/partial/repay/terminal | 09/10 |
| Public result schema and consumer binding receipts | Existing endpoint/evaluator, score/audit parity, WFO cutoffs, RI/APF witnesses | 11 |
| Mini dataset manifest, pilot registry and test execution plan | Actual source/data/profile hashes, opening state, relevant events, sizing and fidelity; CPU/RAM/time budgets | 01/02 then refined in 07/08/12 |
| Coverage and certification matrix, candidate report | Requirements mapped to actual tests and supported claim; wheel and integration evidence | 12 |

Reuse the five Q121 V1.4 handoff artifacts and extend their rows with OMA provenance instead of a second acceptance system. A test can prove several requirements when explicit mapping exists. Native reference receipts require permission and field applicability. Missing data must identify affected capability and request the smallest adequate slice via Q121 DataRequirementsDelta. No acquisition scope silently added to research engine.

## 19.3 Report schema and state axes

Each track reports `oma-NN-report.md` and corresponding machine-readable record in evidence root, with planned vs actual WPs, source/contract ownership, migration, assumptions, expected and actual per-event amounts/status, first divergence, tests and rejected/missing evidence, runtime/resource costs, scientific findings, next action and rollback. Schema below is a design example, source-bind existing Q121 schema; counts null until collected.

```json
{
  "schema": "quantbt.oma.track_report.v1",
  "track_id": "OMA-01",
  "status": "PLANNED",
  "source": {"approved_base_sha": null, "candidate_sha": null, "native_artifacts": [], "installed_import_receipts": []},
  "shared_contracts": [],
  "profile_rows": [],
  "work_packages": [],
  "coverage_manifest": null,
  "test_counts": {"planned": null, "run": null, "passed": null, "failed": null, "skipped": null, "not_run": null},
  "evidence": {"domain": "NOT_RUN", "public_route": "NOT_RUN", "observed_data": "NOT_RUN", "venue_profile": "NOT_RUN", "empirical_calibration": "NOT_RUN", "runtime": "NOT_RUN"},
  "affected_q121_requirements": [],
  "affected_ri_requirements": [],
  "allowed_claims": [],
  "prohibited_claims": [],
  "defects": [],
  "blockers": [],
  "scope_changes": [],
  "benchmark_refs": [],
  "review": {"reviewer": null, "reviewed_sha": null, "receipt": null, "merge": "NOT_REQUESTED", "publish": "NOT_REQUESTED", "live": "NOT_AUTHORIZED"},
  "artifacts": []
}
```

Separate statuses of implementation, test results, profile maturity, market realism, scientific outcome and release authorization. `NOT_RUN`, `BLOCKED_SOURCE`, `BLOCKED_DATA`, `PROFILE_INCOMPLETE`, `UNSUPPORTED`, `FAILED`, `INCONCLUSIVE` are not PASS. A guard passing confirms rejection behavior only. Domain PASS plus short market pilot does not establish empirical fill probability at institutional size or current venue eligibility. Negative PnL or evidence of an unprofitable corrected alpha is a valid research finding, not necessarily a simulator defect. A report cannot self-approve a new leverage, live policy, account permission, budget or package version.

### 19.3.1 BAR1M report delta

Extend shared result/report with `signal_resolution`, `simulation_resolution`, `simulation_scope`, `signal_authority`, `signal/target/trailing/grid/feedback_clock`, `next_open_reference`, `boundary_execution_assumption`, `price_role_manifest_ref`, `coverage_by_exposure`, `intraminute_path_model`, `risk_sampling_contract`, `metric_sampling_contract`, `requested/resolved_route`, `comparison_cohort` và first-divergence refs. Proposed logical fields, bind actual schema trước implementation.

MDD phải có value, high-watermark/trough observation keys, wealth/flow basis, observation grid, sampled/model-based status và coverage. Breach report tách `OBSERVED_AT_SAMPLE`, `MODEL_RESOLVED_AT_SAMPLE`, `DEDUCED_WITHIN_INTERVAL_UNDER_FIXED_STATE`, `POSSIBLE_UNDER_SCENARIO`, `NOT_OBSERVED_ON_GRID`, `UNKNOWN_DATA`; trạng thái này không tự tạo actual liquidation fill. `OBSERVED_AT_SAMPLE` nghĩa predicate được tính trên eligible observed price sample, không phải quan sát thanh lý của account thật; `account_state_origin` và `price_origin` là fields riêng. `MODEL_RESOLVED_AT_SAMPLE` giữ path/proxy assumptions; breach xác định trên model không bị gộp thành chỉ possible. Actual risk-action lifecycle có events và fill/posting refs riêng. Không báo latency milliseconds hay time-in-breach chính xác từ unknown H/L timestamps.

So sánh archive/RI/APF cần common reporting frequency, numeraire, flow/capital basis, clock và quality witness; 1m evaluation curve không tự làm alpha độc lập hơn hoặc tạo thêm independent observations. Folder/notebook/portal đều gọi cùng contract; UI chỉ trình bày, không tính lại engine risk.

## 19.4 Release candidate checklist

```text
[ ] Approved SHA/wheels/profile versions + actual source binding and issue dispositions.
[ ] All required account/product/order/profile tuples have evidence or explicit unresolved blocker; no silent fallback.
[ ] Economic/accounting and native-unit invariants pass; no fake NAV from locks, haircuts or borrowed principal.
[ ] Admission and resource transitions reconcile; actual orders never execute before eligibility.
[ ] Native/client trigger distinction, effective cancellation, partials, OCO/parent/child and hard caps tested.
[ ] Risk-unit/PM/borrow/isolated scope and liquidation boundaries tested within qualified profiles.
[ ] Matching/market roles, fee role, depth consumption, queue assumptions and timing declared and tested.
[ ] Multi-leg intermediate resources, residual risk and atomicity checked without postcommit rollback.
[ ] Dynamic Grid original reproduction and registered comparisons; failures, missing fills and capital basis retained.
[ ] Q121/RI affected fixtures and installed public routes (including WFO/retention/access) pass.
[ ] Source-pinned Nautilus comparator in common scope, independent oracle, documented venue fixtures; differences explained.
[ ] Performance measured on same semantics and retention, resource budgets and reset/resume tested.
[ ] BAR1M scope, data roles, signal/auxiliary clocks and next-open reference qualified on each requested public route.
[ ] No completed-minute leakage; ambiguous within-minute order/path outcomes labeled and tested.
[ ] MTM/MDD/flows, mark-based risk and coherent portfolio states tested; no hidden liquidation in valuation-only.
[ ] Fine risk metrics survive chart downsampling, retention, resume and WFO; measured performance on same semantics.

[ ] Final integration SHA/native wheel hashes, release matrix, migration/rollback, review receipts recorded.
[ ] Owner explicitly decides release/version/merge/publish; no live authorization inferred.
```

A missing mandatory certification blocks that claim and any release requiring it; unrelated lanes can continue or deliver a clearly limited slice. No need full years L2 for core acceptance. Profile-specific missing evidence cannot be treated as proof all profile logic is supported. This guide is not authorization to edit account settings, fund or trade.

## 19.5 V1.2 — Repo compliance, public contract and default-off release gate

Append to existing §19.4 checklist (all unchecked; not implementation results):

```text
[ ] Actual approved checkout rules (including scoped AGENTS.md/CLAUDE.md if present), docs and CI requirements read, receipts and conflicts recorded.
[ ] Public contract snapshot before/after, legacy imports/factories/methods/defaults/units/results tested on installed wheel.
[ ] No new mandatory endpoint, native import or 1m data for old callers; BAR1M as optional config on existing route.
[ ] WFO Mode1/4/5 and RI/APF default paths do not automatically prepare/replay minute data; measured no extra fine work; mandatory existing economic/risk events preserved.
[ ] Explicit fine plan resolves independently from retention/backend; unsupported combinations/errors/consent, metric/role/lineage and data coverage verified.
[ ] Separate sequential vs sealed feedback; arrival-time liquidity, STP/FOK side effects and committed risk checkpoints pass actual traces.
[ ] Applicable policy transitions and risk numerator/option/settlement channels tested; no false venue-exact claims.
[ ] All 32 COR/SDK rows dispositioned with actual evidence; affected 156 OMA/Q121/RI regressions re-run on final integrated artifact.
[ ] Approved semantic-change/compatibility records, changelog, migration docs, examples, release version decision and rollback are complete; no silent default changes.
```

Extend existing Q121/RI/OMA shared registries, not separate parallel schemas: RuleManifest/DocumentationBindingMap and PublicContractSnapshot may be rows/extensions of existing source and semantic-change registers; source-bind real file names. Track report adds `default_resolution_receipt`, `optional_resolution_receipts`, `api_diff_ref`, `documentation_example_results_ref`, `migration_adr_ref`, `inherited_contracts`, `rule_manifest_ref`, actual lower-prep/risk-step/callback/engine-invocation counters; null until executed. A public default that silently performs fine replay is a regression even if equity identical. No release claims merely from passing synthetic probes. Reviewer verifies old and new SDK calls, exact changed semantics, API docs and error/unsupported behavior on installed candidate. Publish/merge/live authorization separate. If owner changes default later, require separate ADR, measurable benefits, migration release and compatibility test; this revision explicitly forbids default promotion of BAR1M.

<a id="oma20"></a>
# 20. Source register, provenance và ranh giới nghiên cứu

## 20.1 Companion documents actually inspected

| Source | Exact artifact SHA-256 | Role |
|---|---|---|
| `QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md` | `436752f1b60877f24bfe8453b9e99f9abdf34bade345839b4cb7ab3f633955bc` | Q121 main, 16 phases, 310 requirement records; accounting/matching/hedge/atomicity/causal/APF authority |
| `QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md` | `8f81745465ed3c954cf06e54a3a0b57ffab8d997424d13818735e86f8a4b2b96` | RI 12 tracks and 216 requirement records; consumer/access/context/policy evidence |

Both are design/implementation plans, not proof of current runtime support. This OMA companion preserves them, does not overwrite or replace their release scope. User-reported Dynamic Grid experiment results retained as context, not verified receipts. Actual source and installed artifact not available in this drafting workspace; OMA-01 is mandatory, not optional review after implementation.

## 20.2 NautilusTrader — observed source and reference documentation

Web review 28/11/2026: raw `develop` snapshots and docs below were accessed; several returned different cache vintages. These mutable URLs are provenance for design observations, not pinned reproducible source hashes. Agent MUST pin exact comparator commit or released package, licensing and runtime/toolchain before running differential. File paths/line references in §2 are from retrieved snapshots and may change. No clone/build/run of Nautilus in this drafting turn.

| ID | Source URL | Applicable observation |
|---|---|---|
| N01 | https://raw.githubusercontent.com/nautechsystems/nautilus_trader/develop/crates/risk/src/engine/mod.rs | Rust risk checks, account scope, cumulative proposals; differences vs current docs need pin |
| N02 | https://raw.githubusercontent.com/nautechsystems/nautilus_trader/develop/crates/backtest/src/engine.rs | Backtest data→venue→callbacks/command drain, timing |
| N03 | https://raw.githubusercontent.com/nautechsystems/nautilus_trader/develop/crates/backtest/src/exchange.rs | SimulatedExchange, in-flight commands, financial schedule |
| N04 | https://raw.githubusercontent.com/nautechsystems/nautilus_trader/develop/crates/execution/src/matching_engine/engine.rs | Matching validation, modify, trigger dispatch, fill cache in cached source |
| N05 | https://raw.githubusercontent.com/nautechsystems/nautilus_trader/develop/nautilus_trader/accounting/accounts/margin.pyx | Legacy Cython margin account state |
| N06 | https://raw.githubusercontent.com/nautechsystems/nautilus_trader/develop/nautilus_trader/accounting/manager.pyx | Legacy accounting manager |
| N07 | https://nautilustrader.io/docs/latest/concepts/execution/ | Execution/Risk/Emulator responsibilities; do not equate latest docs with older source |
| N08 | https://github.com/nautechsystems/nautilus_trader/blob/develop/docs/concepts/orders/emulated.md | Local order emulator; release semantics not native OKX trigger semantics |
| N09 | https://nautilustrader.io/docs/latest/concepts/accounting/ | Configurable generic margin models and account scopes |
| N10 | https://nautilustrader.io/docs/latest/concepts/backtesting/fill-prices-and-matching/ | Fill models, immutable book and consumption assumptions |
| N11 | https://docs.rs/nautilus-execution/latest/nautilus_execution/matching_engine/struct.OrderMatchingEngine.html | Rust API (retrieved version 0.68.0); restore/price roles, not a full source audit |
| N12 | https://github.com/nautechsystems/nautilus_trader/issues/5460 | Reported bracket rejection cascade; not independently reproduced |

Additional event-flow reference: https://nautilustrader.io/docs/latest/concepts/backtesting/execution-flow/ . Learn organization, runtime and test design; don't use Nautilus as OKX risk-policy truth. Reconcile common-contract differences rather than force numerical parity across dissimilar fill models.

## 20.3 OKX — primary business-policy sources

Official regional documentation accessed in this turn. Applicability and rule effective date may differ from page update date. Pin page content/revision, region, actual account/product/position configuration and documented worked examples. Treat source conflicts as unresolved until qualified; do not fabricate private risk parameters.

| ID | Official source | Role / limitations |
|---|---|---|
| O01 | https://www.okx.com/en-gb/help/futures-margin-calculation-rules | Ordinary linear/inverse, isolated/cross and net/hedge IM; price bases and order loss. Retrieved page updated 08/10/2026; not universal PM. |
| O02 | https://www.okx.com/en-us/help/xi-strategy-order-types | Strategy order distinctions; one-way/close stop versus opening hedge-stop resources, TP/SL/OCO lifecycle. Retrieved update 11/08/2026. |
| O03 | https://www.okx.com/help/portfolio-margin-mode-cross-margin-trading-risk-unit-merge | PM risk-unit-merge, spot-in-use, side-order variants, MR1–MR9, separate borrowing IM/MM, eligibility and parameters. Retrieved update 05/08/2026. |
| O04 | https://www.okx.com/en-gb/help/okx-to-change-initial-margin-requirement-imr-for-futures-under-one-way-mode | IMR rule rollout 31/10–08/11/2024; historical profile change example. |
| O05 | https://app.okx.com/docs-v5/en/ | Algo trigger registration/child semantics, actual quantity and failure fields; confirm exact account applicability. |
| O06 | https://www.okx.com/docs-v5 | Account fields, Position Builder and Order Precheck; permissions and comparison scope; no authenticated requests performed. |
| O07 | https://my.okx.com/docs-v5/en/ | Attached TP/SL and split TP conditions; verify partial/full/cancel activation and native quantity semantics. |
| O08 | https://www.okx.com/docs-v5/log_en/ | Effective policy/API changes; use exact versioned entries instead of assuming current behavior throughout history. |
| O09 | https://www.okx.com/en-us/help/iv-multi-currency-margin-mode-cross-margin-trading | Auto/non-auto borrowing, per-currency available balance/equity, potential borrowing and risk management. |
| O10 | https://www.okx.com/help/how-do-i-trade-with-different-order-types-eea | EEA order type reference; region-specific, do not generalize. |

Native docs specify publicly described behavior, not private matching implementation. No full OKX rule archive or account receipt was available. PM exactness, historical eligibility, exact order loss/netting/fee composition, account-specific borrowing capacity and liquidation details must be source/profile-bound and independently checked. A generic scenario PM can be validated separately without claiming this exact profile.

## 20.4 Binance — secondary distinct profile

| ID | Official source | Role / limitations |
|---|---|---|
| B01 | https://www.binance.com/en/support/faq/detail/4f83b65d83654b5e933f85ef12bf769d | Ordinary futures IM, one-way max vs hedge-side sum, conditional check/hold distinctions, retrieved update 02/01/2026. |
| B02 | https://www.binance.com/en-IN/support/faq/detail/4f83b65d83654b5e933f85ef12bf769d | Regional/vintage wording differs for stop check timing; freeze scope, do not silently choose favorable wording. |
| B03 | https://developers.binance.com/docs/derivatives/usds-margined-futures/account/rest-api/Notional-and-Leverage-Brackets | Notional/leverage brackets, tier metadata, `cum` and account-specific coefficients. |
| B03a | https://developers.binance.com/docs/derivatives/usds-margined-futures/trade/rest-api/New-Algo-Order | USD-M algo request, trigger/working type and order flags. |
| B03b | https://developers.binance.com/docs/derivatives/usds-margined-futures/trade/rest-api/New-Order | USD-M regular order and position/price-reference flags. |
| B04 | https://www.binance.com/en/support/announcement/detail/c5e9263fcf734a148e5d525ed287dedc | COIN-M/USD-M position mode synchronization announcement, June 2026; verify exact account applicability. |

Advanced Binance PM, PM Pro/SPAN, spot margin variants and exact liquidation policies are **profile-gated** in this revision; not enough independently inspected detailed rules/receipts to assert full exact formulas. OMA-02/05/10 must register primary sources, product/mode eligibility, raw response fixtures and formula evidence before promotion. Do not borrow OKX's MR skeleton for Binance or claim full account parity from a standard USD-M margin example.

## 20.5 Nguồn đọc bổ sung cho V1.1 và baseline revision

| ID | Source | Phạm vi dùng trong V1.1 |
|---|---|---|
| QBT01 | https://github.com/BobbyAxerol/quantbt/blob/main/docs/execution_contracts.md | Public docs đọc28/11/2026: named close/intrabar/fill/event V2/V3 contracts và reserved standalone next_open_v1; không thay source/wheel binding của working branch |
| N13 | https://nautilustrader.io/docs/latest/concepts/backtesting/bar-execution/ | Lower bars/synthetic OHLC, availability và next-open caveats; chỉ học kiến trúc, không copy fill semantics |
| O11 | https://www.okx.com/help/okx-to-adjust-initial-and-maintenance-margin-calculations-for-futures-in | Official cross-hedge IMR/MMR 2026 transition; account rollout uncertainty và isolated exclusion |
| B05 | https://www.binance.com/en/support/faq/detail/998e63d2587d4e2fb894b1615de3b288 | Conditional service khác Basic Stop; updated09/11/2026, scope/account/transport mapping cần fixture |

[O02] được đọc lại cho normalization/retry/split và attached trailing+SL race. [O05/O06] được đối chiếu cho trade/mark historical candle roles, open timestamp và finality fields; actual historical coverage vẫn là data-agent task. [N10] đọc lại cho separation mark source và executable liquidity. Các nguồn mutable không chứng minh comparator SHA, account rollout hoặc full historical archive.

Baseline OMA V1: `QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_VI.md`, SHA-256 `fe50a2f692eb51d8da55aa18e2675730b0f9c3ca2c16dca04923e7155541ba40`. V1.1 giữ companion hashes §20.1, sửa normative wording và bổ sung BAR1M theo audit; các observations của source V1 được giữ đúng scope lịch sử, không ngụ ý fetch/reproduce lại tất cả source code trong lượt V1.1.

## 20.6 Revision decision and remaining work

```json
{
  "document_id": "QBT-OMA-UPGRADE-V1.1",
  "date": "2026-11-28",
  "q121_companion_revision": "V1.4",
  "ri_companion_revision": "V1.2",
  "oma_tracks": 12,
  "logical_work_packages": 72,
  "baseline_work_packages": 60,
  "bar1m_work_packages_added": 12,
  "oma_requirement_records_total": 156,
  "baseline_requirement_records": 108,
  "bar1m_requirement_records_added": 48,
  "independent_reference_probes_run": 52,
  "independent_reference_probes_passed": 52,
  "reference_probe_groups": {"base_arithmetic": 33, "bar1m_math_and_truth_tables": 19},
  "quantbt_current_source_pinned": false,
  "nautilus_comparator_commit_pinned": false,
  "quantbt_native_tests_run": false,
  "venue_fixture_tests_run": false,
  "real_alpha_pilots_run": false,
  "repo_modified": false,
  "live_actions": false,
  "release_approved": false
}
```

Design decisions made here: BAR1M is opt-in resolution inside existing routes, with distinct valuation-only/execution-and-risk/diagnostic scopes, explicit multi-clock causality, metric and data-role contracts. OMA retains 12 tracks and shares Q121 authorities; OKX first and Binance separate profile; four policy-time modes; evidence axes independent; staged delivery M0–M4; small conformance packs and Dynamic Grid comparisons without forced change to strategy or capital. Names/schema/priority are proposed and must be mapped to actual source. No package version chosen. Critical remaining work: actual source/wheel bind and reproduce, pin Nautilus comparator, qualify venue-specific profiles and receipts, execute installed public routes and independent evidence on integrated candidate. **Do not report a successful OMA release based on this Markdown or its arithmetic probes.**


## 20.7 V1.2 — Source register bổ sung và mức chứng cứ

Read-only source checks in this turn (public cached snapshots, not approved source SHA). OMA V1.1 file was opened from mounted attachment; Q121/RI companion hashes verified against §20.1 and relevant Q121 §§40.3–41.3, RI evidence/consumer rules consulted. No actual working checkout, package wheel, current branch rules, or private account receipts were accessible in this workspace. Public docs vintages differ, do not assume latest. The full code review and repo-rule compliance are mandatory OMA-01 deliverables. Do not quote source docs as proof engine already implements changes.

| ID | Source | Observation / constraint |
|---|---|---|
| QBT02 | https://github.com/BobbyAxerol/quantbt/blob/main/docs/endpoint.md | Cached endpoint reference: factory vs concrete run, event-driven façade, session policy/tape, fee and sizing conventions, profile/advanced controls. Bind actual checkout before API decisions. |
| QBT03 | https://github.com/BobbyAxerol/quantbt/blob/main/docs/execution_contracts.md | Cached contract map: close-target, intrabar, explicit fills, lifecycle, reserved next_open; older labels differ from V1.1 evidence. |
| QBT04 | https://github.com/BobbyAxerol/quantbt and https://github.com/BobbyAxerol/quantbt/blob/main/README.md | Cached README snapshots (1.1.1 and older 1.0.7), Python public SDK, docs map and contribution stability; not current HEAD. |
| QBT05 | https://github.com/BobbyAxerol/quantbt/blob/main/docs/backend_selection.md | Public documentation surface retrieved; actual backend registry authoritative. |
| QBT06 | https://github.com/BobbyAxerol/quantbt/blob/main/docs/walkforward_methodology_vi.md | Public WFO documentation surface retrieved; preserve source-bound modes and existing approved methodology. |
| QBT07 | https://github.com/BobbyAxerol/quantbt/blob/main/AGENTS.md and https://github.com/BobbyAxerol/quantbt/blob/main/CLAUDE.md (also raw URLs) | Fetch unsuccessful; current rules NOT_READ; existence/content unknown on approved branch. OMA-01 must read actual applicable rules, cannot substitute this guide. `docs/margin_leverage.md` fetch also unsuccessful. |
| O12 | https://www.okx.com/en-eu/help/okx-to-discontinue-spot-margin-trading-in-futures-mode | 28/10/2026 notice, planned policy/cleanup dates, scope and retained existing positions; actual rollout and account evidence required. |
| O13 | https://www.okx.com/en-sg/help/okx-to-support-long-positions-in-cross-margin-mode | 27/07/2026 notice on eligible non-PM long option cash-flow/IM/MM and risk treatment; not universal. |
| O14 | https://www.okx.com/en-gb/help/comparing-futures-mode-and-multi-currency-margin-mode | Updated 02/11/2026 regional comparison contains different long-option eligibility wording. Resolve applicability and vintage rather than combine. |
| O15 | https://app.okx.com/docs-v5/trick_en/ and https://www.okx.com/docs-v5 | STP master-account scope and taker-mode interactions; invalid FOK/cancel-both; exact side effects for unreported combos require evidence. |
| O16 | https://www.okx.com/en-gb/help/forced-liquidation-faq | Updated 05/10/2026; cancellation/partial reduction/takeover, fees and bankruptcy; profile-specific, not regular matching assumption. |
| O17 | https://www.okx.com/help/v-tiered-maintenance-margin-ratio-rules | Updated 11/08/2026; maintenance threshold and mode-specific process, separate repayment/credit/risk unit rules. |
| O18 | https://my.okx.com/docs-v5/trick_en/ | Account and position mode transition prerequisites, leverage scopes; verify account/product and effective mode rather than auto-transfer. |

Policy O11 from V1.1 retained: attempts to re-open original global hedge-transition URL in this turn failed; source-vintage evidence retained, exact current rollout still qualification task. No new Nautilus source/comparator run or Binance rule certification performed; V1/V1.1 provenance remains historic. Any extra venue profile must be qualified, no inferred defaults from these public pages. The approval in this turn concerns guide content only.

## 20.8 V1.2 — Revision manifest and handoff

Baseline source file `QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_1_VI.md`, SHA-256 `ac8a81b9924ab2ba6cfd91849cefb72c24e271c5561e9249abc587ffab7d2b1a`. Original retained. §20.6 is historical V1.1 manifest, not current counts.

```json
{
  "document_id": "QBT-OMA-UPGRADE-V1.2",
  "date": "2026-11-28",
  "q121_companion_revision": "V1.4",
  "ri_companion_revision": "V1.2",
  "oma_tracks": 12,
  "logical_work_packages": 84,
  "oma_requirement_records_total": 188,
  "inherited_requirement_records": 156,
  "correction_requirement_records_added": 16,
  "sdk_requirement_records_added": 16,
  "independent_reference_probes_run": 65,
  "independent_reference_probes_passed": 65,
  "reference_probe_groups": {"base_arithmetic": 33, "bar1m_math_and_truth_tables": 19, "v12_arithmetic_and_truth_tables": 13},
  "bar1m_default": false,
  "wfo_ri_implicit_bar1m": false,
  "new_resolution_endpoint_required": false,
  "quantbt_current_source_pinned": false,
  "current_repository_rules_read": false,
  "nautilus_comparator_commit_pinned": false,
  "quantbt_native_tests_run": false,
  "venue_fixture_tests_run": false,
  "real_alpha_pilots_run": false,
  "repo_modified": false,
  "live_actions": false,
  "release_approved": false
}
```

Reference evidence counts contingent on exact embedded scripts run successfully; document QA records in this revision confirm 65/65 stand-alone arithmetic and truth-table assertions, not engine tests. 188 requirement records not test-function count. Actual public SDK field names and supported combinations remain source-binding pending. Preserve default resolution, methodology, output compatibility and performance; OMA adds opt-in refinement capability without parallel endpoint, simulator, ledger, matcher or research optimizer. No implicit default or release promotion. Proceed OMA-01 on approved checkout with exact repo rules, source/wheel/contract freeze; integrate W7 with W1–W6 and shared Q121/RI authority. Stop expanding guide without source evidence; implement, test and report first divergence. If existing code fulfills requirement, verify/reuse rather than rewrite. All release decisions remain maintainer-owned.
