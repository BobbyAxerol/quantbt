# Historical Data cho QuantBT — yêu cầu dữ liệu arbitrage, multi-leg và execution
## Companion V1 — Handoff riêng cho agent Data Layer; không trộn vào upgrade code của QuantBT

**Ngày:** 04/11/2026.  
**Liên quan:** `QUANTBT_V1_2_1_UPGRADE_RESEARCH_DRAFT_V1_2_CONTRACTS_ARCHIVES_EXECUTION_VI.md`.  
**Trạng thái:** `DATA_REQUIREMENTS_DRAFT / NO_COLLECTION_EXECUTED / COVERAGE_NOT_CERTIFIED`.  
**Ưu tiên:** OKX; BTC và ETH trước, receipt/underlying case BETH–ETH khi product/market tồn tại; Binance làm secondary venue khi strategy cần cross-venue hoặc independent comparison.  
**Owner thực hiện:** agent Data Layer/historical storage trên cùng server. QuantBT agent tiêu thụ manifests/contracts, không quản downloader hoặc credentials.  
**Nguyên tắc:** instrument-agnostic engine; symbols dưới đây chỉ là acquisition priorities/test cases, không financial rules hardcode.

> Mục tiêu không phải tải càng nhiều candles càng tốt. Mục tiêu là có đủ observations, instrument/rule history và financial events để biết một package có thể mở, khớp, được cấp vốn, giữ margin, nhận/trả carry và đóng như thế nào; đồng thời công bố chính xác phần nào còn là mô hình giả định.

## Mục lục

1. Phạm vi và ranh giới giữa hai agent
2. Nguồn đầu vào và những gì đã/chưa kiểm chứng
3. Universe ưu tiên theo dependency graph
4. Dataset × capability matrix
5. OKX historical catalog, backfill và live continuation
6. Orderbook/trades: độ sâu, thời gian và tính liên tục
7. Financial events, rates, capacity và rules
8. Instrument master, marks, FX, futures và options
9. Schemas canonical và timestamp/units
10. BETH–ETH như một receipt case, không default chung
11. Coverage, quality, gaps và capability manifest
12. Storage, versioning, hiệu năng và an toàn
13. Consumer contracts/endpoints cho QuantBT
14. Work packages và checklist bàn giao
15. Conformance tests và mini evidence packs
16. Nguồn tham khảo và hạn chế

---

# 1. Ranh giới và quy tắc thực hiện

## 1.1 Agent Data Layer làm gì?

- Inventory storage hiện tại bằng loaders/index thực; ghi versions và coverage, không đoán từ class reader.
- Discover instruments và historical files; fetch public data trong đúng permissions/terms.
- Preserve raw evidence, normalize có version, kiểm units/calendar/sequence và publish immutable datasets.
- Lưu gap/revision/rule metadata; tạo derived fast views và checkpointed replay bundles.
- Trả data-capability manifest để consumer biết phép mô phỏng nào đủ inputs.
- Tạo collectors liên tục theo watermarks, kiểm backfill và current observations là hai workflows khác nhau.

## 1.2 Agent QuantBT làm gì?

- Validate request × engine × dataset × venue policy.
- Simulation/execution/accounting/margin/carry/settlement và metrics.
- Shared simulated liquidity consumption nằm trong run-local state; **không mutate historical book**.
- Strategy decisions và execution model được version; không giả archive cung cấp những thứ nó không có.

Data agent không tự phát minh fill prices, account equity, funding eligibility hoặc reconstructed queue priority rồi lưu như raw market facts. QuantBT không gọi REST/tải ZIP trong hot loop.

## 1.3 Public, private và modeled data phải tách

| Class | Ví dụ | Claim |
|---|---|---|
| `PUBLIC_OBSERVED` | Exchange trades, book, reported funding settlements | Observation theo provider/schema đã kiểm |
| `PUBLIC_POLICY` | Fee/risk/product announcements có hiệu lực | Rule evidence, không actual account entitlement |
| `PRIVATE_OBSERVED` | User bills/fills, balances, quota, quote history | Chỉ thu từ credential/export có quyền read được cấp |
| `DERIVED_CAUSAL` | Bars/depth features/basis từ observed streams | Có dependency hashes và availability policy |
| `MODEL_ASSUMPTION` | Historical borrow capacity thiếu records, synthetic depth/latency | Không gọi observed hoặc venue-exact |
| `UNAVAILABLE` | Missing expired option chain, không archive BETH book | Không tự fill bằng giá/volume của ETH |

Không gọi trade/borrow/repay/stake/redeem/transfer endpoints để “lấy thử dữ liệu”. Product info và history là read operations; thực hiện giao dịch là quyền khác ngoài tài liệu này.

---

# 2. Baseline dữ liệu và mức kiểm chứng

## 2.1 Tài liệu đã đọc

- `[DATA-AG01]` `QUANTBT_OKX_ENDPOINT_DATA_EXECUTION_DISCUSSION_V1_VI.md`, toàn bộ 563 dòng trong Library; source nêu rõ chưa kiểm actual archive files/current repository.
- `[DATA-UP01]` QuantBT upgrade Draft V1.1 gồm năm GitHub issues #68–#72; issue reports không tự là reproduced bugs.
- `[DATA-OK01]` OKX historical market data page: các nhóm trade/candle/funding/book/borrow và mốc công bố.
- `[DATA-OK02]` OKX API changelog: query-range, checksum/sequence và product-schema changes.
- `[DATA-THD01]` Một cached snapshot `trading-historical-data/main/data_loader.py` đọc qua web; **không phải current server checkout**.

Trong cached loader có Binance futures/spot/quarterly, daily matrix, hourly depth-feature reader và option reader. Một số normalization paths trong snapshot ép volume thành integer trong khi spot override dùng float. Đây là **candidate regression check**, không kết luận current loader còn lỗi. Agent phải kiểm fractional-quantity preservation trên source hiện tại. [DATA-THD01]

## 2.2 Không được claim trong lượt soạn này

Chưa login server, chưa inventory disk, chưa tải một archive ZIP market thật, chưa xác nhận actual cadence hoặc coverage của BETH-ETH, chưa chạy L2 reconstruction, chưa test private account APIs. Direct network requests trong container gặp DNS error; web đọc được official HTML nhưng global API page quá lớn với parser. Các URLs/schema claims kế thừa supplement phải được xác minh bằng request/fixture ở collector trước production.

Một reader tồn tại không chứng minh dataset có data; một API khai báo instrument type không chứng minh mọi contracts/periods đều có archive. Không ghi `PASS` khi chỉ có documentation.

---

# 3. Universe ưu tiên — chọn theo cấu trúc strategy, không theo danh sách ticker rời

## 3.1 P0: lõi BTC/ETH trên OKX

| Nhóm cần ưu tiên | Market identity examples cần resolve | Dataset chính |
|---|---|---|
| BTC spot | `BTC-USDT`, các quote pairs khác khi strategy thực dùng | Trades, bars, book, instruments, fees |
| ETH spot | `ETH-USDT` | Như BTC |
| BTC linear perpetual | `BTC-USDT-SWAP` khi listing/profile phù hợp | Book/trades, mark/index, funding, risk |
| ETH linear perpetual | `ETH-USDT-SWAP` | Như BTC |
| BTC/ETH expiry futures | **Từng actual dated contract**, từ instrument/archive catalog | Trades/book, expiry, settlement/fixing, multiplier |
| BTC/ETH reference prices | Corresponding index/mark/FX series | Valuation và risk clocks |
| Financing currencies | BTC, ETH, USDT; thêm USDC/USDG khi product cần | Borrow rate/history, eligibility, fee/risk profiles |

Không hardcode quarterly suffix hoặc giả mọi delivery contract dùng USDT. Resolve `quoteCcy`, `settleCcy`, `ctVal`, `ctValCcy`, payoff type và effective interval từ registry.

## 3.2 P0-R: receipt/underlying case người dùng yêu cầu

| Market/operation | Mức ưu tiên | Điều kiện |
|---|---|---|
| `BETH-ETH` spot | Cao, song song ETH core nếu case receipt cần | Xác minh đúng venue/legal entity/instrument và historical listing |
| `BETH-USDT` spot | Cao khi có để trực tiếp unwind/triangular | Không giả luôn tồn tại mọi thời kỳ |
| `ETH-USDT` + `ETH-USDT-SWAP` | Bắt buộc đi kèm | FX/hedge/valuation context |
| BETH reward/conversion/redemption history | Cao cho economic lifecycle | Không dùng current APR/policy làm observed history |
| BETH collateral/risk policy | Cao khi strategy dùng collateral | Eligibility khác risk-unit offset, haircut khác delta |

FAQ global OKX đọc ngày04/11/2026 đề cập BETH/ETH và BETH/USDT, nhưng public API probe của lượt này chưa xác nhận instrument live/coverage. Region/account rules có thể khác; discovery phải diễn ra ở đúng entity của account. Không dùng BETH trên Binance như asset identity tương đương BETH của OKX chỉ vì cùng ticker. [DATA-OK03]

## 3.3 N-leg dependency closures

Một package chỉ đủ data khi **toàn dependency graph** đủ, không phải một chân có chart dài.

| Use case | Dependency closure tối thiểu |
|---|---|
| Spot–perp funding | Spot + perp trade/marks + funding + fees + borrow nếu có liability + collateral/risk |
| Perp–perp funding | Hai perp venue/product IDs, hai funding streams, marks, account partitions |
| Calendar spread | Near/far actual contracts, settlement/expiry, both books, roll calendar, margin profile |
| Triangle BTC/ETH/USDT | BTC-USDT + ETH-USDT + ETH-BTC, đồng thời listed/tradable, units/fees của từng edge |
| Triangle receipt/ETH/USDT | BETH-ETH + ETH-USDT + BETH-USDT khi cả ba có coverage; không dựng missing leg |
| Receipt/debt/hedge | Receipt spot + underlying spot/perp + conversion/reward/redemption + debt/rates + risk |
| Options/perp | Option chain as-of + actual selected contracts + underlying forward/index/perp + settlement + IV/Greeks/marks khi cần |
| Cross-venue | Mọi legs + account-local timestamps + latency assumptions + prefunding/transfer rules |
| Index basket | Constituents as-of + calendars/universe + N leg market data + shared capital/risk |

Không chỉ tải những expiry/strike cuối cùng strategy chọn sau backtest. Cần universe/catalog từng thời điểm và coverage chính sách selection để tránh survivor/selection bias.

## 3.4 P1/P2 mở rộng có điều kiện

P1: BTC/ETH inverse perps/futures nếu strategy có sử dụng; BTC/ETH options; Nitro spread instruments; Binance matching legs cho cross-venue. P2: SOL/BNB/DOGE và baskets rộng hơn theo demand cụ thể.

Instrument priority là cấu hình job, không code branch. Có thể đổi BTC/ETH/BETH sang synthetic test identities mà consumer vẫn hoạt động.

---

# 4. Dataset × capability matrix

| Capability mong muốn | Data tối thiểu | Nếu thiếu |
|---|---|---|
| Fast bar research | Closed OHLCV, instrument units, registered fees/carry | Chỉ bar/cost-model claim |
| Funding accounting | Explicit settlement events, reference-price contract, positions từ engine | Missing event/rate không gán0 |
| Borrow cost | Rate unit/convention và accrual schedule | Constant-rate sensitivity, không venue-exact |
| Borrow feasibility | Historical/account quota/availability/risk | Rate history không chứng minh vay được; assumption profile |
| BBO Queue/Counterparty level1 | Valid bid/ask và resolve/arrival timestamps | OHLC close không phải BBO |
| BBO level5 | Ít nhất5 distinct price levels mỗi relevant side tại arrival | No synthetic level5 trừ model declared |
| Market size/walk-book | Depth bao phủ requested size/price protection, timestamps, units | Truncated-depth residual/partial, không full fill giả |
| Maker queue approximation | Ordered L2 events + public trades/aggressor semantics | Snapshot-only probabilistic model, queue not observed |
| FOK/IOC counterfactual | Book state, arrival/latency, full order constraints | Không chứng nhận exact completion bằng bar touch |
| Chase/iceberg | Time-continuous market observations đủ cadence và parent model | Không suy full-fill từ snapshot1h |
| Coherent multi-leg risk | Joint-asof marks/prices và timing/availability | Conservative stress bound tách realized path |
| Receipt yield/redeem | Ratio/reward/entitlement/payout/lock history | Không synthetic adjusted close giả execution asset |
| Options lifecycle | Convention, actual contracts, expiry/fixing/payoff currency | Marked-only result không lifecycle-certified |
| RFQ replay | Firm quote history theo size/ratios/validity/access và fills | Public prints chỉ diagnostics; model-based RFQ |
| Native spread atomicity | Actual spread instrument/book/trades/profile | Không infer atomicity từ hai leg books |
| Live/account reconciliation | Actual fills, bills, balances, transfers, allocation mapping | Account-only/partial evidence |

Một dataset đủ economic/carry research không nhất thiết đủ microstructure audit. Không nâng cấp fidelity claim bằng cách đổi tên endpoint.

---

# 5. OKX historical catalog, backfill và live continuation

## 5.1 Mốc lịch sử được venue công bố — không phải chứng nhận từng symbol

| Dataset | Mốc được historical-data page công bố | Cần xác nhận thêm |
|---|---|---|
| Tick-level trades | 09/2021 | Instrument-specific start/end, trade aggregation/schema |
| Candles | 07/2023 | Archive route khác REST candle history; data trước đó có thể ở nguồn khác |
| Perpetual funding | 03/2022 | Coverage/rate convention per instrument, schedule changes |
| L2 book | 03/2023 | Snapshot/delta representation, actual update cadence và sequence |
| Borrowing rates | 12/2021 | Currency/product/rate basis và historical methodology |

Nguồn [DATA-OK01]. Không đảm bảo BETH có book từ03/2023 hoặc mọi BTC/ETH dated contracts có đủ coverage. Trước các mốc usable thực tế, giữ earlier market data như source riêng hoặc downgrade claim; không fabricate L2.

## 5.2 Catalog route và module map

Official path được supplement chỉ ra: `GET /api/v5/public/market-data-history`. Đây là file-catalog request, không đồng nghĩa trả toàn time series trong JSON.

| Module được supplement nêu | Nội dung | Verification requirement |
|---|---|---|
| `1` | Trades | Check current schema và sample file |
| `2` | 1m candles | Check timezone/aggregation/open-close labels |
| `3` | Funding | Check settled/forecast fields và units |
| `4` | 400-level book | Check representation/cadence/depth semantics |
| `5` | 5.000-level book; supplement nêu từ01/11/2025 | Chưa independently decode file; phải catalog/sample verify |
| `6` | 50-level; supplement ghi phase-out | Không dùng làm future primary nếu provider đã deprecate |
| `11` | Borrow rates | Addition được changelog official xác nhận; verify payload |

Module map chi tiết kế thừa `[DATA-AG01 §4.2]`, **không coi đó là một API response đã thử thành công**. Agent phải snapshot docs/schema hiện hành, xác nhận parameter names, required fields, pagination, allowed `instType` và entitlement trước automated jobs. Không copy example query của venue/product khác mà không validation.

Changelog ngày06/08/2026 ghi query range tối đa10 ngày với daily và10 tháng với monthly. Changelog ngày10/04/2026 thêm borrowing module11. [DATA-OK02]

Supplement nêu file-day UTC+0 cho books, UTC+8 cho modules khác, archive T+3/T+2 tương ứng. Giữ thành **collector assumptions awaiting first-file verification**; boundary test phải đọc actual file headers và timestamps. File bucket timezone không phải offset được cộng vào epoch event time. Archive publication lag không phải live-feed latency. [DATA-AG01 §4.2]

## 5.3 Backfill algorithm đề xuất

```text
Inventory current storage và source identities
→ discover canonical instruments + valid listing intervals
→ enumerate requested module/instrument/date partitions
→ query catalog bằng bounded windows
→ save raw catalog response + requested ranges + URL metadata
→ compare content/version against existing partitions
→ download missing/changed raw files vào staging
→ verify archive integrity, schema và coverage
→ normalize deterministic partitions
→ build derived indexes/checkpoints
→ publish manifest atomically
```

Không overwrite source partition khi downloaded revision khác; thêm version và supersedes relation. URLs signed/temporary không là dataset identity; file hash và canonical metadata mới là identity. Redact tokens/query secrets khỏi logs.

Client phải tuân thủ rate limits/Retry-After, exponential backoff, bounded retries, fail states và resumability. Request HTTP200 nhưng business code lỗi, empty list hoặc placeholder file không phải success. Empty availability giữ reason: no listing/no provider file/pending archive/permission/error unknown.

## 5.4 Live continuation và late backfill

- REST snapshot phù hợp để bootstrap/recover, không thay continuous WebSocket event history.
- Raw live records giữ receive timestamp, connection/session ID, channel và local monotonic sequence.
- Historical archive đến muộn có thể bổ sung/reconcile, nhưng không overwrite original observed-live vintage.
- Archive và live overlap phải có deterministic precedence và reconciliation report; không double-count trades/funding.
- Same exchange timestamp không đủ dedupe; dùng provider IDs/sequence scope và retain conflicting records.
- Policy/rates có updates bất thường thì capture events khi có; collector polling interval là ceiling observation fidelity, không giả mọi thay đổi giữa polls đã được biết.

## 5.5 Read-only endpoint inventory để agent xác minh

| Mục đích | Official route family / discovery point | Lưu ý |
|---|---|---|
| Historical files | `/api/v5/public/market-data-history` | Module/schema phải verify trước download |
| Instruments | `/api/v5/public/instruments` + instruments channel | Current list không chứa toàn expired universe |
| Recent/historical candles | `/api/v5/market/candles`, `/api/v5/market/history-candles` | `confirm`, labels và page boundaries |
| Trades | `/api/v5/market/trades`, `/api/v5/market/history-trades` + trades channels | REST horizon/aggregation khác archive |
| Current orderbook | `/api/v5/market/books` + allowed book channels | Snapshot không chứng minh intervening queue events |
| Mark/index/funding | Public mark/index/funding route families trong docs | Signal rate khác settled cashflow |
| Borrow/reward/product rules | Historical module + read-only finance/public info/authorized exports | Private entitlement/capacity không suy từ public APR |
| Fees/margin/account evidence | Authorized account/bill/order/fill read exports | Không gọi trade/withdraw permissions để collector tiện hơn |
| Spread/RFQ | Official spread/RFQ market catalog và authorized quote history | Không ghép leg books thành spread book giả |

Các route cụ thể chưa được tool gọi thành công trong lượt soạn này không gắn `NETWORK_VERIFIED`. Agent ghi `DOC_VERIFIED`, `REQUEST_VERIFIED`, `FILE_PARSED`, `COVERAGE_VERIFIED`, `REPLAY_QUALIFIED` thành các mức độc lập.

---

# 6. Orderbook và trades: dữ liệu tối thiểu cho mô phỏng sâu

## 6.1 Độ sâu và độ phân giải thời gian là hai axes

`400 levels` không nói update mỗi10ms hay1s; `5.000 levels` không chứng minh có đầy đủ cancels/trades giữa snapshots. Phải đo:

```text
snapshot/delta/mixed representation
observed depth per side
update interval distribution
provider/exchange/receive timestamp resolution
sequence continuity/reset policy
valid-book coverage by requested execution interval
```

Không gắn cadence live channel vào archive file nếu chưa kiểm actual content.

## 6.2 Raw records cần giữ

Book event envelope:

```text
venue_id, legal_entity/profile_id
instrument_id, provider_symbol, instrument_version
channel, connection_id, sequence_scope
message_type: SNAPSHOT | DELTA | RESET | HEARTBEAT
exchange_ts, received_ts (nullable in archive), ingested_ts
seq_id, prev_seq_id, source_offset/row_id
bids/asks: price_native, quantity_native, optional order_count
checksum_value, checksum_policy_id (nếu source có meaningful checksum)
source_revision, raw_payload_hash, quality_flags
```

Giữ nguyên event order của message và native decimal strings/precision. Normalized representation có thể fixed-scale integers, nhưng scale lấy từ historical instrument definition. Không dùng float rounding để merge hai price levels khác nhau.

Sequence scope thường là theo instrument/channel/connection theo vendor contract. Không so seq giữa BTC và ETH như global sequence. Snapshot replacement khác delta update; size0 là delete theo schema, không một order zero-size để fill.

## 6.3 Integrity rules versioned

Official OKX changelog ngày23/06/2026 thông báo checksum của `books`, `books-l2-tbt`, `books50-l2-tbt` cố định0 và dùng `seqId/prevSeqId` cho continuity. `books5`/`bbo-tbt` khác schema. [DATA-OK02]

Vì vậy parser phải chọn rule theo channel/schema/effective period:

- Historical meaningful checksum: kiểm theo đúng algorithm nếu field có.
- Checksum deprecated/fixed0: không dùng0 như certificate integrity, không reject mọi message vì checksum không thay đổi.
- Sequence gaps/out-of-order/reset: invalidate relevant segment và resync theo source rule.
- Không sửa raw sequence im lặng để reconstructed book trông continuous.
- Feed có heartbeats/unchanged seq phải có convention riêng; không suy `seq_next=seq_prev+1` nếu provider không bảo đảm.

RPI/organic book access là một dimension của liquidity. Không cho simulator fill trên liquidity account/order không có quyền tiếp cận. Tách standard/organic và RPI source/eligibility, không làm v1 phụ thuộc RPI nếu chưa cần. [DATA-OK02]

## 6.4 Trade stream đi cùng book

Fields tối thiểu:

```text
instrument_id, trade_id / aggregate_id
exchange_ts, received_ts, source_sequence
price, quantity, quantity_unit
aggressor_side + source confidence
trade_source / venue mechanism
aggregation_count / aggregation_policy
correction_or_cancel_flag nếu có
```

Không trộn public CLOB prints với RFQ/block/spread executions thành một queue-consumption stream. Một aggregate trade có thể đại diện nhiều matches; cần giữ aggregation semantics để tránh double-count khi feed khác dùng raw trades.

Recorded trade cho biết transaction xảy ra; nó không tự cho biết lệnh giả định của mình được đứng ở vị trí nào trong queue. L2 là market-by-price, không market-by-order. Model queue phải được công bố và calibration bằng fills riêng nếu có; không tạo L3 order IDs từ L2. [DATA-N02]

## 6.5 Depth adequacy theo sizing, không chỉ chọn K levels

Với một buy order, kiểm cumulative eligible ask notional trong price-protection boundary. Với contract data, chuyển quantity bằng multiplier/payoff đúng trước khi tính monetary depth.

Một size matrix nghiên cứu có thể chứa USD-equivalent500k,1m,2m,5m cho BTC/ETH theo use case đã thảo luận. Đây là requested scenario sizes, không khẳng định venue luôn hấp thụ được. BETH-ETH dùng base/quote units thật và ETH FX tại time tương ứng; không áp cùng quantity BTC.

Nếu requested amount vượt observed depth:

```text
DEPTH_INSUFFICIENT_FOR_REQUEST
→ model-dependent partial/remainder handling
→ không fill toàn phần ở last observed level một cách im lặng.
```

400 levels có thể đủ hoặc không; 5.000 levels cũng không bảo đảm liquidity tồn tại lúc order đến. Collect maximum useful depth theo budget/profile, derived top1/top5/topN là views có parent lineage, không thay raw.

## 6.6 Queue1/Queue5/Counterparty1/Counterparty5

Tạo executable-price-reference view đúng side và timestamp:

- Buy queueL: bid levelL; sell queueL: ask levelL.
- Buy counterpartyL: ask levelL; sell counterpartyL: bid levelL.
- “Queue5” là price level5, không thứ tự thứ5 trong order queue.
- Fixed limit resolved tại decision khác venue-resolved price tại arrival; consumer lưu cả hai.
- Không có5 distinct valid levels thì reference level5 unavailable, không interpolate một level mới rồi gọi observed.

Dữ liệu book chỉ giải quyết price reference; TIF/post-only/order arrivals và fills do engine/profile quyết định.

## 6.7 Multi-leg synchronization

Keep all legs on event-time history; strategy-visible view uses available/received frontier. At joint decision timeT, mỗi leg phải là latest eligible observation `<=T`, với age bounds. Không join nearest observation theo cả hai phía để lấy future quote.

Store:

```text
leg_observation_ids
leg_exchange_ts / available_ts
max_age / cross_leg_skew
joint_view_status
source clock offsets và uncertainty nếu có
```

Đối với issue#71, independent OHLC lows/highs không tạo coherent simultaneity. Nếu chỉ có bars, joint path là model/stress assumption; L2/trades cũng cần coherent timestamps và clock assumptions, không mặc định synchronized hoàn hảo qua venues.

## 6.8 Checkpoints và replay slices

Để replay `[T0,T1)`, slice cần snapshot hợp lệ trướcT0 và mọi deltas đếnT1. Một partition bắt đầu bằng delta không được cấp cho consumer như independent complete file.

Checkpoint có book snapshot, source seq/cursor, timestamp, schema/instrument revision và validity range. Derived checkpoint hash phụ thuộc exact source events. Gap trong nguồn không được checkpoint “heal” thành continuous evidence.

---

# 7. Rates, carry, capacity và policy history

## 7.1 Funding

Store hai streams:

1. `funding_forecast_observation`: estimate/rate được công bố tại một thời điểm, predicted settlement time, observation/availability.
2. `funding_settlement_event`: final applied rate, assessment/event time, contract reference price source, currency và method version.

Fields bắt buộc: decimal/percent units; per-event versus annual rate; sign convention; realized method/source; event ID canonical theo instrument, không alias `perp/perpetual`; funding interval history. `MISSING`, `NOT_APPLICABLE` và `EXPLICIT_ZERO` khác nhau.

Daily view là aggregate convenience, không thay cashflow event stream. Rate sum chỉ đúng cho cashflow khi actual eligible notional/reference convention cho phép; engine có intraday fills cần từng event.

## 7.2 Borrow rates và capacity

Data requirements:

```text
currency + venue/account mode/product
rate_value + rate_unit
nominal APR / effective APY / per-hour rate
rate_start/effective_end
accrual/charging/rounding convention
interest-free treatment
source publication và revision
```

Ngoài rate: pool supply/utilization, borrower quota, collateral eligibility, available credit, reservation và forced-repayment rules khi có nguồn hợp pháp.

**Rate history không phải loan approval history.** Chưa có quota historical thì consumer chỉ claim modeled borrowing capacity theo profile/sensitivity. Không điền infinite quota hoặc current VIP borrowing limit cho toàn năm2020.

Interest posting bills riêng với economic accrual. Borrowed principal không phải income; return normalization của alpha phải không nhầm nó thành external gain.

## 7.3 Fees và rebates

Lưu fee schedules effective theo venue, product, maker/taker, account tier, quote/settlement currency và fee currency. Tier mà researcher chọn là run configuration, không tự là dữ liệu historically observed của account.

Private realized fees/bills có thể kiểm profile nhưng không suy venue-wide rate từ một account sample. Fee cap/minimum/rebate/discount và spread/product-specific rates phải là explicit rule. Không double-apply “discount” khi historical realized fee đã net discount.

## 7.4 Risk/collateral profiles

Store instrument margin tiers, haircut ladders, collateral caps, allowed offsets/risk units, concentration/basis/option add-ons, price-limit rules và account mode. Mỗi record có `published_at`, `effective_from`, `effective_to`, source/region/profile và confidence.

Haircut/tier changes có thể ảnh hưởng margin mà không đổi asset price. Historical policy không có thì `ASSUMED_PROFILE` có date range, không `VENUE_EXACT`.

Current account max available balance/availEq không là time series historical capacity trừ khi được capture/provided. Private data không được fetch bằng keys không có consent.

## 7.5 Staking/lending/receipt lifecycle

Generic schemas cho:

```text
subscription/conversion quote và capacity
receipt ratio / share exchange rate
reward entitlement observations
accrued reward / payout events
claim creation / lock / transfer
redemption requested/estimated/finalized
service fee convention
collateral eligibility of locked/unlocked asset
```

Rate forecast, realized payout và receipt market price khác nhau. Một share token tăng exchange ratio không được đồng thời thêm quantity rewards cho cùng yield. Instrument-specific rule nằm trong versioned profile, không ở downloader hardcode theo tên asset.

## 7.6 Transfers và availability

Onchain/offchain transfer records cần source/destination account, network, fee, requested/broadcast/confirmed/credited times và final status nếu actual evidence có. Không giả tiền cash của venueA dùng ngay ở venueB. Nếu không observed transfer history, giữ prefunded simulation hoặc latency/fee assumptions rõ.

---

# 8. Instrument master, price roles, futures và options

## 8.1 Historical instrument master

Một canonical `InstrumentId` gắn venue + legal/product scope + provider instrument + validity. Native aliases, ticker renames, relistings và unified-orderbook migrations phải có mapping có thời hạn.

Fields cần có tùy product:

```text
base / quote / settlement / collateral currencies
underlying và risk-factor identifiers
product/payoff type: spot, linear, inverse, quanto, option...
contract multiplier + multiplier currency
price tick / quantity lot / min/max quantity / min notional
listing / preopen / live / suspended / delisting times
expiry / last trading / settlement times
strike / option right / exercise / delivery conventions
fee/risk/profile references
source published_at / captured_at / effective interval
```

Current `instruments` response không dựng ngược đầy đủ expired universe. Collector cần lưu daily/event snapshots và historical archive discovery; không bịa contract IDs từ pattern suffix nếu catalog không chứng minh.

## 8.2 Price roles

Tách `TRADE`, `BID`, `ASK`, `MID`, `MARK`, `INDEX`, `SETTLEMENT_FIXING`, `FX_REFERENCE` và `MODEL_VALUATION`.

Mark không mặc định executable. Last trade của receipt thanh khoản mỏng không tự current fair value. Model IV/Greeks không thay actual quote. Same timestamp index/mark có latency/available metadata riêng.

FX graph tối thiểu cho relevant account/reporting currencies; USD/USDT/USDC/USDG không gán parity1 im lặng. Conversion path, price side, freshness và fallback cần evidence.

## 8.3 Futures calendar/basis

Không dùng continuous adjusted series để execute một dated future. Feature series có thể continuous, nhưng orders/fills/margin/settlement phải về actual contract đang listed.

Cần preserve rolls, last trading, settlement/fixing, contract changes và quoted/settled currency. Calendar-spread packages cần cả near và far data trên overlap, kể cả old contract đã expired.

## 8.4 Options

Phải lưu universe as-of cho BTC/ETH: tất cả strikes/expiries có thể được strategy chọn trong mandate, bao gồm expired contracts. Đừng chỉ tải winners được chọn sau khi nhìn backtest.

Tối thiểu chain snapshot cần bid/ask/sizes, contract metadata, mark/index/forward nếu source có, IV/Greeks units/source, maturity và trading status. Sampling chain cadence phải phù hợp hedge/roll decision; daily chain không đủ claim intraday option execution.

Ưu tiên capacity-aware download:

- Catalog/full chain metadata để tránh survivorship.
- Historical chain quotes ở cadence nguồn cho mandate yêu cầu.
- Trades/depth cho predeclared expiry/moneyness coverage, rồi actual contract set đã được chọn causal.
- Chain/valuation model interpolation là `DERIVED/MODELED`, không executable liquidity observed.

## 8.5 Native spreads và RFQ

Nitro spread data cần `spread_id`, legs/ratios, spread tick/quantity unit, orderbook/trades, matched quantities, fees và listing/expiry relationships. Hai leg CLOB histories không chứng minh spread-book availability.

RFQ cần request/quote timestamps, requested/quoted size, ratios, price convention, validity, revoke/reject, taker eligibility, fees và execution linkage. Public RFQ print không chứng minh user account đã nhận quote đó. Nếu private quote history không có, dùng model-based capability hoặc block exact RFQ replay. Không tự collect secrets hay xác lập giao dịch để tạo fixtures.

---

# 9. Canonical schemas và normalization

## 9.1 Common observation envelope

```text
schema_version
record_id / event_id
venue_id / legal_entity_id / provider_id
instrument_id or currency_id / profile_id
source_dataset_id / source_file_hash / row_offset
source_event_ts / source_published_ts
received_ts / ingested_ts
modeled_available_ts (nullable, policy_id required)
effective_from / effective_to (for rules)
known_from / supersedes_revision
units / raw_timestamp_unit / source_timezone
quality_flags / missing_reason
```

`event_ts`, `received_ts`, `ingested_ts` và `archive_published_at` không đồng nghĩa. Historical data tải hôm nay không được coi unavailable năm2020 chỉ vì ingestion hôm nay; ngược lại không dùng latest-revised wallet/risk data như vintage biết từ2020. Giữ cả market-time và knowledge-time.

## 9.2 Time handling

- Canonical event storage: UTC epoch với unit rõ; int64 hoặc timestamp ns khi thực source precision cho phép, không fake thêm precision.
- Crypto legacy UTC-naive được hiểu UTC ở boundary; aware timestamp convertUTC giữ instant. Không cộng/trừ7 giờ.
- Archive partition timezone được ghi riêng. Query bounds thống nhất half-open `[start,end)` sau normalize; provider inclusive/exclusive mapping có tests.
- Bar giữ `open_time`, `close_time`, `label_convention`, `confirm`, `available_at`. Không dùng incomplete bar làm closed signal.
- Clock synchronization uncertainty phải explicit khi cross-venue. Equal `ts` không bảo đảm simultaneous economic state.

## 9.3 Financial units

Raw decimals giữ exact source strings. Normalize theo instrument/currency scale; preserve fractional crypto quantities. Fee rate decimal0.0004 khác0.04%; funding per-event khácAPR; inverse contract `contracts` khác`base_qty`.

Không “infer units bằng giá trị trông nhỏ/lớn”. Nếu schema ambiguous, quarantine sample và chờ mapping/source verification. Synthetic fixes có provenance và không overwrite raw.

## 9.4 Funding event schema sketch

```json
{
  "schema": "quantbt.data.funding_event.v1",
  "dataset_id": "funding_source_revision",
  "instrument_id": "venue/product/instrument/version",
  "event_id": "provider_event_identity",
  "assessment_ts": "2026-11-01T08:00:00Z",
  "event_phase_contract": "venue_profile_version",
  "rate": "0.0001",
  "rate_basis": "PER_SETTLEMENT_DECIMAL",
  "reference_price_role": "MARK",
  "settlement_currency": "USDT",
  "value_role": "REALIZED_ASSESSMENT",
  "signal_available_at": null,
  "source_record_ref": "raw_object_hash:row",
  "quality_status": "DOC_EXAMPLE_NOT_OBSERVED"
}
```

Không điền `signal_available_at` bằng assessment time nếu final rate chỉ công bố sau đó. Consumer biết financial settlement rule và strategy-information rule là hai chiều.

## 9.5 Book schema không hardcode một provider

Normalized `BookSnapshot/BookDelta` giữ levels, sequence scope và semantics; provider adapter chịu responsibility chuyển incremental quantity versus absolute level quantity. Raw retained để reparse khi parser sửa.

Nếu source chỉ snapshots, không tạo synthetic deletions giữa snapshots rồi gọi observed delta history. Có thể derive snapshot-diff stream với `DERIVED_SNAPSHOT_DIFF`, fidelity giới hạn và interval bounds.

---

# 10. Receipt test case BETH–ETH: bundle cần bàn giao

Không phải dataset duy nhất của dự án, nhưng case này yêu cầu cross-domain data nên dùng làm acceptance bundle tốt.

## 10.1 Market bundle

```text
BETH-ETH spot: trades + orderbook + instrument metadata
ETH-USDT spot: trades/book hoặc appropriate FX/valuation series
ETH-USDT-SWAP: trades/book + mark/index + funding
BETH-USDT: nếu thực có và dùng để unwind/triangular
Borrow: ETH và USDT theo structure thật
```

Phải có overlap report giữa tất cả legs. Không dùng ETH high/low thay BETH high/low, không dùng multiplier1 để bỏ basis. BETH/ETH market ratio và staking/redemption conversion ratio là hai series khác nhau.

## 10.2 Lifecycle/policy bundle

FAQ OKX hiện mô tả hourly holdings snapshots, daily reward payout và redemption lock; đây là ví dụ cần record effective versions. Đọc được documentation hiện tại không chứng minh toàn rule lịch sử giống nhau. [DATA-OK03]

Collector nên lưu product-info changes, historical reward rates/payouts khi source có, redemption limits/delays, fees, collateral tiers, account-mode eligibility và source announcements. APR hiển thị đã trừ service fee thì không trừ fee lần nữa khi tạo net reward assumption.

Với không đủ private holdings history, entitlement giả định là kết quả simulation theo rule, không observed payout. Current tier/VIP2 ví dụ không trở thành profile mặc định cho mọi account hoặc historical date.

## 10.3 Test scenarios data phải cho phép

- Mua receipt trên book khác stake underlying rồi nhận receipt.
- Receipt price depeg trong lúc underlying tăng/giảm.
- Reward entitlement trước payout; payout vào account chưa collateral-spendable.
- Redemption pending, reward eligibility đổi, claim chưa settlement.
- Debt interest accrues khi reward nhỏ hoặc market yên.
- Perp partial hedge tại funding boundary.
- Borrow capacity/haircut thay đổi không làm NAV giả tăng/giảm.

Nếu thiếu dataset, report exact blocked capabilities và model assumptions cho từng scenario. Không gọi toàn bundle “complete” chỉ vì đã có candles.

---

# 11. Coverage và capability manifest

## 11.1 `DataCapabilityManifestV1`

Consumer cần máy đọc được, không chỉ README nói “đã tải xong”.

```json
{
  "schema": "quantbt.data_capability_manifest.v1",
  "dataset_id": "example_bundle_revision",
  "status": "DRAFT_EXAMPLE_NOT_COLLECTED",
  "instrument_scope": ["venue/product/instrument/version"],
  "requested_interval": {"start": "2023-03-01T00:00:00Z", "end": "2026-11-01T00:00:00Z"},
  "actual_intervals": [],
  "layers": [
    {"kind": "book_l2", "representation": "unknown", "depth": null, "cadence_status": "UNVERIFIED", "qualified": false},
    {"kind": "funding_settlement", "qualified": false},
    {"kind": "borrow_rate", "qualified": false}
  ],
  "capabilities": {
    "bar_cost_simulation": "UNASSESSED",
    "l2_replay": "UNASSESSED",
    "queue_priority_observed": "NOT_PROVIDED_BY_L2",
    "borrow_capacity_observed": "UNASSESSED",
    "historical_margin_policy_exact": "UNASSESSED"
  },
  "raw_manifest_ref": "to_be_generated_by_collector",
  "quality_report_ref": "to_be_generated_by_collector"
}
```

Các example refs là placeholders của schema illustration, không fabricated downloaded artifacts. Actual emitted manifest chỉ có references tồn tại hoặc null+reason.

## 11.2 Coverage statistics

Tối thiểu per instrument/day/channel:

```text
requested/listed/tradable intervals
actual start/end
valid book time / qualified requested time
snapshot/delta/trade counts
observed cadence percentiles
sequence gaps/resets/duplicates/conflicts
max missing/stale span
depth availability L1/L5/LN
notional coverage under requested price bound
funding events expected/received/unknown
borrow/risk history coverage
source revision và parsing version
```

Trade count0 có thể hợp lệ khi market không giao dịch; thiếu book heartbeat/data outage không tự là quiet market. Denominator của coverage phải loại đúng thời gian chưa listing/halted theo rule, không xóa các khoảng khó sau khi nhìn kết quả.

## 11.3 Severity và degraded modes

| Severity | Ví dụ | Action |
|---|---|---|
| BLOCKING | Wrong instrument/units, lost seq without recovery, missing required funding | Chặn affected capability/interval |
| DEGRADED | Snapshot-only queue, modeled borrow capacity, missing received_ts | Cho explicit lower-fidelity plan và disclosure |
| WARNING | Small stale spans trong tolerance đã khóa, incomplete nonessential factor | Report; không impute hidden |
| INFO | Backfilled revision available, optional dataset absent | Preserve lineage, caller quyết định |

Producer không tự chọn lower fidelity thay user. Consumer có thể từ chối hoặc cần explicit consent theo run plan.

---

# 12. Storage, performance, reliability và safety

## 12.1 Layout đề xuất

```text
historical_root/
  raw/<provider>/<dataset_kind>/<instrument_key>/<file_bucket>/<revision>/...
  normalized/<schema_version>/<venue>/<product>/<instrument_key>/date=YYYY-MM-DD/...
  checkpoints/<dataset_id>/<instrument_key>/...
  derived/<recipe_hash>/<dataset_revision>/...
  manifests/<dataset_id>.json
  catalogs/instruments/...
  policies/<venue_profile>/<effective_version>/...
  quality/<dataset_id>/...
  quarantine/<source_id>/...
```

Đây là gợi ý layout; reuse convention của trading-historical-data/QDL hiện có khi phù hợp, không bắt rename toàn storage. Legacy readers có adapters/migration tests. Source-of-truth metadata không dựa vào folder name một mình.

## 12.2 Raw và normalized tiers

Raw compressed files giữ provenance/revision. Normalized Parquet/Arrow hoặc format hiện có được version; book messages row-oriented envelope + columnar levels/chunks phù hợp query. Không buộc load5.000 levels nhiều năm vào pandas một lượt.

Derived views gồm closed1m/5m/15m/1h bars, BBO/level5 snapshots, depth/notional ladders, spread/basis, funding calendar. Tất cả có `recipe_hash`, source dependencies, availability semantics và aggregation intervals.

Original RAW depth không bị xóa chỉ vì derived top5 đủ cho current strategy. Retention policy và disk budget phải được duyệt/configure; không tự prune storage production để giải phóng chỗ.

## 12.3 Tối ưu có evidence

- Metadata-first inventory; không parse lại file đã checksum/quality version đúng.
- Download/parse bounded queues, atomic partition commits, resumable job index.
- Column/date/instrument predicate pushdown; memory-map hoặc streaming cho consumer.
- Book checkpoints giảm replay warmup cost; giữ validity và sequence chain.
- Shared market read-only cache; per-run matching state riêng.
- Mục tiêu RAM theo worker budget cấu hình, có thể dùng5–8GiB cho research environment hiện tại nhưng không hardcode trong API.
- Measure raw bytes/sec, compressed bytes/day, parse rows/sec, peak/steady RSS bằng một sample thực trước chọn số ngày backfill/depth.

Không đưa estimate storage từ một market yên cho toàn stress history. Không hứa thời gian download trước khi đo network/provider limits.

## 12.4 Safety

Public collector không có trade/withdraw scopes. Private exporters cần credentials ngoài source/config/report và permission read được xác nhận. TLS verification giữ nguyên. Không scrape undocumented session endpoints hoặc bypass entitlements.

ZIP extraction chặn traversal/symlinks, có max expanded size/member count. Signed URLs không được log nguyên query secrets. Input originals readonly; staging/new output root riêng; commit không overwrite unversioned files. Worker restart không nhân đôi records hoặc mất failed partition states.

---

# 13. Consumer APIs và handoff QuantBT

## 13.1 Một `MarketDataSource` contract chung

Proposed operations; không khẳng định API hiện có:

```text
catalog(query, as_of) -> instrument/dataset metadata
coverage(request) -> coverage + capability report
open_bars(request) -> bounded columnar reader
open_events(request) -> ordered event iterator/batches
open_book_replay(request) -> checkpoint + events + validity windows
open_financial_events(request) -> funding/interest/yield/settlement streams
open_policy_history(request) -> effective/known-time profiles
resolve_snapshot(dataset_id) -> immutable manifest
```

Không trả giant nested Python list nếu dataset lớn. Iterator có cancellation, ordering, row/time limits và explicit errors. Consumer có thể ở notebook, batch research hoặc portal worker — không dependency vào portal.

## 13.2 Request phải nói rõ định dùng data làm gì

`DataCapabilityRequestV1` gồm:

```text
instrument/package graph
simulation interval + warmup
observation time vs knowledge-time policy
required data kinds
execution fidelity + price references + quantity/size range
funding/borrow/yield/settlement requirements
margin/account/venue profile references
missing/stale/degradation policy
memory/chunk budget
```

Preflight result gồm matched datasets, gaps, unsupported claims và immutable snapshot refs. `all_files_downloaded=true` không đồng nghĩa `simulation_request_supported=true`.

## 13.3 Ví dụ logical acquisition job — không phải OKX request payload

```json
{
  "schema": "data_layer.acquisition_job.v1",
  "job_id": "okx_btc_eth_core_pilot",
  "venue": "OKX",
  "priority_instrument_queries": [
    {"product": "SPOT", "base": "BTC", "quote": "USDT"},
    {"product": "SPOT", "base": "ETH", "quote": "USDT"},
    {"product": "SWAP", "underlying": "BTC", "settlement": "USDT"},
    {"product": "SWAP", "underlying": "ETH", "settlement": "USDT"}
  ],
  "required_kinds": ["instrument_history", "trades", "book", "mark", "index", "funding_settlement"],
  "start_policy": "earliest_verified_overlap",
  "end_policy": "last_fully_published_archive",
  "pilot_before_bulk": true,
  "retain_raw": true,
  "overwrite_existing": false,
  "credential_policy": "public_or_explicit_read_only"
}
```

Provider adapter dịch logical job sang actual endpoints theo docs/schema đã pin; không gửi JSON này thẳng đến OKX. Receipt job là separate priority query, có validation asset issuer/entity và dependency ETH core.

## 13.4 Giao với execution-evidence archives

Private order/fill/bill/account histories phục vụ `RunEvidenceManifestV1` và `EconomicPathV1` của main draft. Data agent có thể cung cấp read-only export, nhưng capital allocation/alpha lineage thuộc execution/research systems; không suy researcher owner từ venue account name.

Market history và alpha run history là hai catalogs khác nhau. Main diagnostics nhận archive paths/frames/run refs, không dùng market-data downloader để resolve alpha equity.

---

# 14. Work packages để agent Data Layer thực hiện

Đây là work-order đề xuất độc lập với QuantBT implementation phases. Có thể ghép vào plan Data Layer hiện tại; không tạo một rewrite toàn bộ data infrastructure.

| WP | Công việc | Exit / artifacts |
|---|---|---|
| HD-01 | Inventory current repo/storage, pin source và capability schemas | Inventory, current coverage, reuse/gap matrix; không download trùng |
| HD-02 | Instrument/rule discovery, verify OKX catalog/permissions và first samples | Endpoint/schema evidence, actual parsed samples, entity/units/calendar tests |
| HD-03 | BTC/ETH core backfill và live-continuation design | Trades/book/funding/mark/index bundles, gaps/revisions, qualified windows |
| HD-04 | BETH–ETH receipt/debt bundle và triangular closures | All-leg overlap, borrow/yield/conversion/risk coverage; unresolved sources ghi rõ |
| HD-05 | Dated futures, options và spread/RFQ extensions | Historical universes, expiry/settlement, selection coverage, observed vs modeled channels |
| HD-06 | Canonical normalization, checkpoints và consumer APIs | Typed schemas, bounded readers, snapshot references, replay preflight |
| HD-07 | Quality, conformance và small joint replay fixtures | Tests/coverage reports, no clock/unit/sequence ambiguity unresolved |
| HD-08 | Storage/performance qualification và handoff | Rebuild commands, manifests, docs, resource evidence, collector operating runbook |

Mỗi WP phải báo `REUSED`, `COLLECTED`, `DOC_ONLY`, `REQUEST_BLOCKED`, `COVERAGE_GAP`, `MODELED_NOT_OBSERVED` riêng. Không đóng bằng một screenshot chart.

## 14.1 Thứ tự download thực dụng

1. Catalog/schema samples và một pilot window cùng instrument dependencies.
2. BTC/ETH core long history ở fidelity thực sự có; preserve existing server history.
3. BETH-ETH + ETH hedge/FX + financing/lifecycle overlap.
4. Deep-book slices phục vụ large-size/partial-fill tests; mở rộng coverage theo measured resource budget.
5. Actual dated futures/options/spread histories theo strategies đã đăng ký.
6. Secondary venue cho cross-exchange khi có use case, không tự tải toàn exchange.

Pilot chọn các ngày theo tiêu chí chất lượng/liquidity stress đã đăng ký, không chọn ngày strategy kiếm lời. Kết quả negative/gaps không được xóa để report “100% usable”.

## 14.2 Báo cáo mỗi WP

Bắt buộc có Markdown + JSON:

```text
source/schema/version
requested vs actual instruments/date ranges
records/files/bytes downloaded và reused
first/last known valid times
coverage gaps và severity
normalization/units/time rules
capabilities enabled/blocked/degraded
tests run/pass/fail/not_run
CPU/RAM/disk/network observations
private credentials/permissions used (không ghi secret)
next actions + unresolved source limitations
```

Final handoff gồm artifact index, source hashes, minimal reproduce instructions, quality report và input examples cho QuantBT. Không gọi data “production ready” nếu mới parsed vài records.

---

# 15. Conformance tests và acceptance bundles

Các case dưới đây là **test requirements**, chưa chạy trên actual downloaded archive trong lượt soạn này.

| ID | Tình huống / expected result |
|---|---|
| HDT-01 | Asset ticker giống nhưng venue/issuer khác không bị merge |
| HDT-02 | Instrument tick/lot thay theo effective date; parser/normalizer giữ đúng revision |
| HDT-03 | Native contract quantities chuyển base/notional đúng linear/inverse convention |
| HDT-04 | Crypto fractional volume/size không truncate integer |
| HDT-05 | Unix ms/us/ns và partition UTC+8 không tạo shift7/8h |
| HDT-06 | Closed bar availability không dùng open label như thời điểm đã biết close/high/low |
| HDT-07 | Historical orderbook slice có đủ starting snapshot và delta chain |
| HDT-08 | Gap/reset/out-of-order invalidates interval; không silent reconstruction |
| HDT-09 | Checksum meaningful versus fixed0 theo policy version |
| HDT-10 | Sequence là scoped; không nối seq giữa instruments/connections |
| HDT-11 | Delete size0, snapshot replace và delta semantics đúng |
| HDT-12 | Top5 view có5 actual distinct levels; thin book trả unavailable |
| HDT-13 | Size vượt depth observed không giả full-fill/capacity |
| HDT-14 | Shared trades không double-count qua aggregate/raw feeds |
| HDT-15 | Public RFQ/block prints không tiêu thụ CLOB queue như regular trade |
| HDT-16 | Cross-leg as-of join không chọn future quote; skew/staleness hiện rõ |
| HDT-17 | Funding final assessment không xuất hiện sớm trong strategy input |
| HDT-18 | Daily aggregation vẫn preserve event schedule/references |
| HDT-19 | Missing funding khác explicit zero và not-applicable |
| HDT-20 | Borrow APR/APY/hourly units không infer bằng value magnitude |
| HDT-21 | Borrow rate history không tự tạo unlimited borrowing quota |
| HDT-22 | Staking entitlement, payout và redemption lock là timestamps khác |
| HDT-23 | Receipt market ratio khác conversion ratio; không synthetic-adjust giá fill |
| HDT-24 | USD/USDT/USDC/USDG không mặc định FX1; missing FX giữ blocker |
| HDT-25 | Dated futures không execute từ back-adjusted continuous prices |
| HDT-26 | Expired option contracts vẫn trong as-of selection universe |
| HDT-27 | Option IV interpolated chỉ valuation/model view, không observed executable quote |
| HDT-28 | Native spread book không được tạo bằng ghép hai leg CLOBs |
| HDT-29 | Archive publication/ingestion khác historical live availability |
| HDT-30 | Revised file giữ raw version cũ và supersedes identity |
| HDT-31 | Current haircut/risk profile không retroactively declared observed history |
| HDT-32 | API200 với business error/empty data không thành completed coverage |
| HDT-33 | Retry/resume không duplicate normalized records hoặc mất failed jobs |
| HDT-34 | ZIP traversal/oversized archive và forbidden URI bị chặn |
| HDT-35 | Reader memory bounded trên depth dataset; cancellation không publish partial success |
| HDT-36 | Legacy timezone/loader consumer contract không bị silently đổi |
| HDT-37 | Positive/negative scenario raw data vẫn được giữ, không selection theo alpha PnL |
| HDT-38 | Request × dataset capability report phản ánh thiếu product/risk/queue inputs |
| HDT-39 | Private account export có read-only authorization; redaction không phá linkage |
| HDT-40 | Same snapshot read trong notebook/worker cho cùng events/order và digest |

## 15.1 Mini bundles để kiểm engine, không tải toàn lịch sử trước

- **MDP-BTC:** BTC spot/perp đồng thời, đủ1m/trades/book/funding/risk metadata trong một khoảng có funding và active orders.
- **MDP-ETH:** ETH spot/perp với depth/liquidity changes và settlement boundaries.
- **MDP-RECEIPT:** BETH-ETH cùng ETH hedge/FX, reward/borrow facts hoặc clearly modeled profile; có thin-book/residual cases.
- **MDP-TRI:** Ba spot legs tồn tại cùng lúc, đủ actual units/fees/depth, không chỉ theoretical cross-rates.
- **MDP-EXPIRY:** Một near/far futures roll hoặc option expiry với observed fixing/lifecycle.

Mỗi pack gồm raw minimal files, normalized files, manifest, checksums, gap map, exact timestamp semantics, expected **data** assertions và declared modeling limits. Engine golden expectations phải được derive/review riêng; downloader không tự cấp financial certificate.

---

# 16. Sổ nguồn và ranh giới kết luận

Ngày đọc/review: 04/11/2026. Docs có thể thay đổi; agent capture docs snapshot/effective profile trước chạy collectors. URLs dưới đây là source references, không network calls đã chạy thành công.

| ID | Source | Vai trò |
|---|---|---|
| DATA-AG01 | `QUANTBT_OKX_ENDPOINT_DATA_EXECUTION_DISCUSSION_V1_VI.md`, Library `libfile_bb11355770c48191870224a6bc7a9100` | Source nội bộ đã đọc toàn bộ; chi tiết module/timezone/release lag kế thừa và phải verify sample |
| DATA-UP01 | `QUANTBT_V1_2_1_UPGRADE_RESEARCH_DRAFT_V1_1_ISSUES_PORTFOLIO_VI.md` | Issue/export và engine requirements được giữ |
| DATA-OK01 | `https://www.okx.com/historical-data` | Advertised historical categories/start dates, không per-instrument certification |
| DATA-OK02 | `https://www.okx.com/docs-v5/log_en/` | Changelog historical-range, borrow module, checksum, RPI |
| DATA-OK03 | `https://www.okx.com/help/eth-staking-faq` | Current receipt/reward/redemption examples; không lịch sử universal |
| DATA-OK04 | `https://www.okx.com/docs-v5/en/#public-data-rest-api-get-historical-market-data` | Catalog reference; full page quá lớn với web parser lượt này |
| DATA-OK05 | `https://www.okx.com/docs-v5/trick_en/` | API pagination/instrument patterns; current regional/profile verification required |
| DATA-THD01 | `https://raw.githubusercontent.com/BobbyAxerol/trading-historical-data/main/data_loader.py` | Cached reader/layout snapshot; không server-HEAD audit |
| DATA-N02 | `https://nautilustrader.io/docs/latest/concepts/backtesting/fill-prices-and-matching/` | Recorded data immutable; simulated consumption/queue assumptions phải tách |

## 16.1 Quyết định được lưu trong bản V1

- BTC/ETH là acquisition priority; BETH-ETH được thêm khi receipt/debt strategy cần, với exact asset/entity identity.
- Collect market events cùng financial events/instrument/risk histories; candles và L2 một mình chưa đủ full arb.
- Raw + normalized + manifests + quality + checkpoints là một bộ; artifact availability khác simulation adequacy.
- Độ sâu, cadence, queue observability, latency và access eligibility là các axes riêng.
- Existing storage được tận dụng; no hardcoded symbol logic, no REST inside QuantBT loops.
- Không có dữ liệu thì nói rõ unavailable/model-dependent, không fabricate history.
- Companion này là handoff cho data agent; main QuantBT draft chỉ tham chiếu consumer contracts và preflight.

**Chưa tải/bật collector, chưa kiểm actual historical ZIPs, chưa sửa Data Layer hoặc QuantBT và chưa tạo giao dịch.**
