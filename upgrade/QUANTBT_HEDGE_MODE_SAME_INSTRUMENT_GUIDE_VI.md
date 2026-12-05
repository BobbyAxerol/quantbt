# Hedge mode cùng instrument

Nền `cdbdff0`. Mục tiêu là cùng một instrument có Long và Short độc lập trên
một tài khoản vật lý và một sổ cash. Quy tắc giữ one-way, cấu hình mặc định, ABI
hiện hành và artifact đã công bố theo hợp đồng hiện tại. [Unified plan](implement.md) ·
[Yêu cầu OMA §5.2](QUANTBT_NEXT_RELEASE_QUALIFICATION_PLAN_VI.md#52-bốn-increment-bar1m-còn-thiếu)

## Profile cần đạt

Profile đầu chọn hedge rõ ràng qua financial request đã version hóa trên
`QuantBTEndpoint.event_driven` native-currency, một tài khoản, một linear
instrument giá dương, một settlement currency, starting flat và một margin
policy gross mô phỏng đã ghim với fixed rates. Cùng symbol, instrument, book,
trade source, mark, FX, price grid và depth. Account/venue adapters giữ
instrument, account và nguồn quan sát gốc qua cả hai side. Dùng chung order
owner, resource preview, ledger và causal clock.

Mỗi lệnh mở dùng Long-buy hoặc Short-sell. Một lệnh giảm thuộc Long dùng sell
và bid. Một lệnh giảm thuộc Short dùng buy và ask. Side là định danh bất biến
qua amend, cancel, fill và report. Lệnh giảm chỉ dùng dư vị thế và commitment
của side được chỉ định, kể cả khi side khác có lot còn mở. Mở vị thế, giảm,
fee, funding và liquidation được kiểm bằng bút toán cùng settlement account.
Chỉ công bố profile BAR1M khi agenda cùng instrument, eligibility và bàn giao
cutoff đạt trên chính profile này.

## Owner, contract và exit

| Hạng mục | Public route và source | Hợp đồng, clock và exit |
| --- | --- | --- |
| H1 · Q121 account | `FinancialReplayRequest` → native `FinancialAccountV1`, `FinancialStateV1`, `PositionKeyV1` và `PositionFill`. [Account](../rust/crates/quantbt-engine/src/account/native_currency/transaction.rs) · [Posting](../rust/crates/quantbt-engine/src/account/native_currency/operations.rs) | Dùng chung kiểm tra lot chính xác cho opening và fill. Giữ phép đổi dấu one-way, giới hạn chính xác và lỗi hiện có. Cổng độc lập gồm unit test lot, account transaction và Rust workspace hiện hành. H1 chuẩn bị invariant, capability hedge còn chờ H2–H5. |
| H2 · Q121 account và OMA SDK | `PhysicalPositionKeyV1` đã mô tả `net/long/short` ở Python. `FinancialReplayRequest.opening_positions`, financial operation, audit, replay và order transport hiện thiếu side. [Identity](../src/quantbt/contracts/identity.py) · [Financial request](../src/quantbt/core/financial_replay.py) · [Rust position](../rust/crates/quantbt-engine/src/account/native_currency/types.rs) | Thêm mode opt-in và version cho request/result có canonical key `(physical account, instrument, side)`. Một store vị thế dùng key này và cùng balance key `(account, currency)`. Trong hedge, yêu cầu Long hoặc Short. Request và packet one-way đọc sang Net. Giữ cash và key xuyên preview, rollback và history. Core và native cùng kiểm capabilities trước tạo owner. |
| H3 · Q121 matching/risk và OMA | `OrderPlaceV1` giữ trade side, `OrderInstrumentBindingV1.symbol` route market, `reducible_order_lots` cùng `FinancialAccount::preview_batch` giữ inventory và reserves. [Order types](../rust/crates/quantbt-engine/src/orders/execution_v1/types.rs) · [Quantity owner](../rust/crates/quantbt-engine/src/account/carry/orders/quantities.rs) · [Resource preview](../rust/crates/quantbt-engine/src/account/carry/orders/resources.rs) | Side thuộc order identity, theo fill, report, pending close và correction. Dùng chung queue theo symbol, STP theo account, depth theo quote source. Tính IM/MM trên gross hai leg trước cộng vào pool. Reduce-only bounds chịu cạnh tranh cùng side, cash reserve dùng một lần và hoàn phần dư. So one-way parity, long và short hoạt động đồng thời, sai side fail trước mutate, terminal quantities và depth/tick thật. |
| H4 · Q121 carry/maintenance và OMA | Funding dùng `FundingEntitlement` và `FundingPayment`. Maintenance gọi `maintenance_place` qua order scheduler và native risk. [Funding](../rust/crates/quantbt-engine/src/account/carry/income.rs) · [Maintenance](../rust/crates/quantbt-engine/src/account/carry/orders/risk/maintenance.rs) | Entitlement giữ signed lots theo side, fixing, reference, availability và receipt. Một funding cycle có entitlement riêng cho từng leg. Ledger giữ postings đủ provenance ngay cả khi kết quả net bằng 0. Maintenance chọn duy nhất side có authority trước khi match, kiểm cash và position conservation. Kiểm long partial bid, short partial ask, liquidation recovery, cancel trước/sau, fee/debt và deadline có cutoff rõ. |
| H5 · Q121 codec và RI/APF | `QBTFC001` và `QBTFC002` chứa tài khoản, carry, orders và causal clock. Callback view và terminal audit hiện đọc key hai thành phần. [Codec](../rust/crates/quantbt-engine/src/account/carry/stream_checkpoint.rs) · [Received view](../rust/crates/quantbt-engine/src/orders/received_v1.rs) · [Account audit](../rust/native_event/src/financial_audit_account.rs) | Ghim side/mode vào root identity, request, receipts, position snapshots, reporting semantics và packet. Capability và result schema có version. Cold restore khớp one-shot từng side và cash. Old ELF từ chối trước owner. Packet one-way đọc theo Net. Callback khai side rõ ràng hoặc đọc net qua kết quả có tên riêng. RI/APF chỉ cộng posting ghi nhận vào cutoff tương ứng. |

## ABI và khôi phục

- Giữ wire V1/V2 của request, tuple, enum, bincode header và identity one-way.
  Codec V1/V2 hiện chứa `CarrySessionV1`, account/position keys, serialized order
  state, signed lots và clock. Root digest cũng đọc serialized `opening` và
  nguồn. Thay tuple hai thành phần trong các struct đó đòi hỏi giữ reader legacy
  hoặc biểu diễn wire legacy tương đương đã kiểm byte-by-byte.
- Hedge cần codec phiên bản mới hoặc extension versioned có khả năng phân xử
  rõ tại decode trước tạo owner. Chốt wire bằng phép thử packet parity trên
  V1/V2 đã ghim, reader legacy cũ/canonical mới, mixed core/ELF và packet sai
  mode. Ghim hash source core/native, root/mode, pending reports, caller state và
  số lần work inherited. Exact side key phải đi cùng ownership của serialized
  reserve, funding và liquidation marker.
- Quyết định migration one-way → hedge cần một frontier không còn working
  orders, obligations hoặc pending feedback. Profile đầu start-flat. Nếu cần
  mang vị thế cũ, user nêu rõ mapping sang đúng một side, price basis và
  migration receipt. Giữ ledger, equity và cash conservation. Không tự tách
  một vị thế net thành hai leg.

## Oracle và evidence

- Account mô phỏng cash 1.000, fee cố định 1 mỗi actual fill, long 10 @100 và
  short 6 @110. Cash 998, mark 105, UPL từng leg 50 và 30, NAV 1.078. Gross
  exposure 1.680, IM 84 theo 5% và MM 16,8 theo 1%. Ghim hai side trên cùng
  instrument và cùng clock nguồn. Net exposure 4 lot là thông tin dẫn xuất.
- Funding tham chiếu 100 và rate +1% trước các lệnh giảm. Long debit 10, short
  credit 6. Long bán 4 @104 và short mua 2 @106, realized lần lượt +16 và +8,
  fee cộng 2, cash 1.016. Mark 105 cho NAV 1.066, gross 1.050, IM 52,5 và MM
  10,5. Long còn 6 và short còn 4, average entries giữ 100 và 110. Kiểm từng
  side, nguồn, reserve hoàn đúng một lần, phí, realized và financial audit.
- Ca liquidation riêng dùng cash ban đầu 100, cùng hai entry, mark 60. Cash
  trước giảm 98, NAV −2 và MM 9,6. Long IOC bán tối đa 2 @65 từ quote đủ
  depth, realized −70, fee 1, cash 27, còn Long 8 và Short 6. Theo mark 60
  NAV 7, MM 8,4 và shortfall 1,4. Có ca mirror Short mua ask, thiếu/wrong side,
  và trường hợp mức lỗ/fee không đủ cash được xử lý theo policy đã khai.
- Chạy exact cổng native/account, source parity và installed wheel/sdist cùng
  ELF. Kiểm one-shot/warm/detached qua trước entitlement, sau commit trước
  receipt và pending reduce-only. So side-specific cash/fees/funding, report
  IDs, balances, clock và checkpoint/fingerprint. Giữ JUnit, artifact/hash,
  exact budget, inventory và cleanup theo [runbook](../docs/BUILD_TEST_CLEANUP.md).

Venue margin semantics, tier/funding authority và các tổ hợp hedge với
package, cross pool, nhiều settlement currencies, tối ưu WFO và dữ liệu live
giữ owner theo scope riêng. Thêm release claim sau khi H2–H5 đã đạt trên đúng
profile, artifact và CI.

## Chốt readback và funding trước CI

- Receipt trả instrument thực và vị thế đã biết theo side. API vị thế hai
  khóa trả signed net. Typed risk giữ từng leg và dùng cùng gross ledger.
  Risk khai ngoài gross, sai account hoặc có nhiều profile bị từ chối ở
  ingress. Net giữ fingerprint và packet hiện hành.
- Audit chuẩn kiểm side ở position, posting và fixing theo schema đã khai.
  APF nối fill, fee và side theo native report ID và dùng clock của receipt.
  Attribution episode rộng hơn có gate riêng.
- Bill hedge cùng availability cần cùng source và source sequence đã ghim.
  Mỗi khoản đi vào wallet theo thứ tự nguồn. Cash 98 gặp debit −100 trước
  dừng ở debit. Credit +60 đến trước cho phép ghi debit và còn cash 58.
  Hai nguồn riêng thiếu sequence chung bị từ chối. Giữ fixing, commit và
  receipt qua restore.
- Cặp core/native thương lượng thêm `financial_physical_hedge_readback_v1`.
  Native Gate CPython 3.12 chạy roster trên direct wheel và wheel dựng từ
  sdist, với cùng ELF và origin, JUnit và SHA/tree trong receipt.
  [Gate và bằng chứng](implement.md#next-07-hedge-pre-ci)
