# NEXT-07 · Thanh lý trễ qua ranh giới phút trong BAR1M cross pool

**Trạng thái.** Thiết kế và oracle chờ triển khai. Ứng viên phát hành
`1.3.0/0.4.5` đã nghiệm thu tại `33a6fb571214f4496b8d419c6ede3eeba5cdcf8b`,
tree `56c24e07f642545d8e676ff09ebc73bf90ae54ad`. Ghi exact `main`/tag,
tree và hash public wheel vào entry triển khai khi NEXT-06 đạt public
consumer proof. Các kết quả của isolated và immediate cross là baseline
của thành phần, còn tổ hợp trong guide có trạng thái `NOT_RUN`.
[Unified plan](implement.md#next-07-bar1m-cross-pool-delay) ·
[Exit trước phát hành](implement.md#next-06-pre-release-exit)

## 1. Mục tiêu và đầu vào được nhận

Cho một maintenance check đã ghi nhận breach trong BAR1M cross pool tồn tại
qua lần đóng phút, đánh giá lại khi mandate đến phút kế tiếp và dùng thanh
khoản thực thi đủ điều kiện tại arrival. Giữ chung ledger, cash, margin,
matching và checkpoint đã dùng trên public strategy endpoint.

- Dùng `QuantBTEndpoint.event_driven` với Rust native-currency,
  `Bar1MCloseInputsV1`, `cross_margin_pool_id`,
  `Bar1MCrossMarketInputsV1` và hồ sơ active maintenance hiện hành. Mở
  qua tùy chọn BAR1M hiện có và dự kiến khai capability tổ hợp
  `bar1m_cross_pool_delayed_maintenance_v1` trong SDK, native descriptor
  và root handshake khi triển khai.
- Giữ gross pool có một tài khoản giao dịch, một tài khoản chỉ góp
  collateral, hai linear instruments cùng settlement currency,
  unit multiplier, giá dương và one-way theo instrument. Entry primary
  và hedge đã được ghi tại một seal trước detection. Chỉ primary
  được giảm vị thế bởi mandate.
- Nhận một detection chưa gắn quote và một arrival trong phút liền
  sau. Arrival khớp ID, account, instrument và clock đã định danh.
  Giữ guard cho arrival đúng boundary, link sai, same-minute delay
  của pool, chuỗi detect/retry, và pool một thị trường. Hai profile
  baseline giữ semantics đã nghiệm thu.
- Ghim source ID, sequence, revision, economic, known, available,
  received, age và cutoff của mark từng instrument, reporting FX và
  executable quote. Bar OHLCV quyết định đường giá mô phỏng và giới
  hạn đã khai. Quote chính xác theo side và price grid quyết định
  lượng khả dụng cho IOC.

[BAR1M owner hiện có](../docs/upgrades/oma/NEXT03_MODELED_ACCOUNT_PROFILES.md#bar1m-maintenance-across-a-seal) ·
[Profile cross đã chạy](../docs/ohlcv_execution.md#modeled-bar1m-cross-gross-pool) ·
[Phạm vi NEXT-06](QUANTBT_NEXT_RELEASE_QUALIFICATION_PLAN_VI.md#next-00-issue-exits)

## 2. Ràng buộc với source và ownership

| Owner | Binding đã xác định | Kiểm thay đổi |
| --- | --- | --- |
| OMA · public route và input | `planning/bar1m_cross_margin.validate_bar1m_cross_margin`, `planning/bar1m_active_maintenance.bind_active_maintenance` và `core/order_maintenance.bind_bar1m_delayed_checks` | Các guard hiện giới hạn delayed maintenance ở một isolated account. Chỉ nhận tổ hợp theo điều kiện ở §1. Giữ validation fail-closed cho account role, pool, cùng settlement, source authority và link timing. |
| OMA và Q121 · clock, capability và native ingress | `planning/point_risk.bind_point_observations`, `order_maintenance.required_capabilities`, `core/financial_transport.py`, `rust/native_event/src/financial_transport.rs` và `risk/maintenance_ingress.validate_maintenance_ingress` | Khai capability tổ hợp ngay ở full plan và mọi prefix, kể cả trước detection. Native xác nhận cùng contract với planner trước tạo owner hoặc mutation. Old ELF có hai capability thành phần vẫn phải từ chối tổ hợp. |
| Q121 · risk, matcher và ledger | `modeled_path_maintenance.stage_modeled_maintenance_point` và `match_modeled_maintenance_point` trên agenda hiện tại | Detection hiện đi qua assessment với `source.close_at`. Với tổ hợp mới, kết quả detection phải sử dụng facts tại detection cursor. Lock logic arrival từ ledger tại arrival và giữ phép kiểm coverage qua commit frontier. Book actual fill một lần, dùng native fees, debt, reservation và source identity hiện có. |
| Q121 và OMA · checkpoint, SDK | `Bar1MCloseStreamV1._at`, `append`, `checkpoint`, `restore`, native checkpoint codec | Giữ root identity, pending link và receipt cursor. Kiểm C4 và C5+19 ns. Reuse layout nếu nghiệm thu được. Nếu layout cần thay đổi, trình quyết định ABI, codec và migration trước khi ghép. |
| RI/APF · readback | `diagnostics/quick_native_cash.native_closed_action` và consumer hiện hành khi profile đủ manifest | Kiểm readback theo cutoff, audit identity, source currency, FX và receipt frontier. Q121 sở hữu postings. Phần này dùng fixture mô phỏng và giữ signoff production theo hồ sơ riêng. |

[Planner cross](../src/quantbt/planning/bar1m_cross_margin.py) ·
[Planner maintenance](../src/quantbt/planning/bar1m_active_maintenance.py) ·
[Hợp đồng delayed](../src/quantbt/core/order_maintenance.py) ·
[Native ingest](../rust/crates/quantbt-engine/src/account/carry/orders/risk/maintenance_ingress.rs) ·
[Native agenda](../rust/crates/quantbt-engine/src/account/carry/orders/modeled_path_maintenance.rs) ·
[Stream](../src/quantbt/backends/bar1m_stream_adapter.py) ·
[ExecutionPlan](../docs/architecture/execution-plan.md)

## 3. Lịch nghiệp vụ và phát sinh state

| Mốc trong fixture | Facts và state kỳ vọng |
| --- | --- |
| C2 → C3 | C2 là open đầu tiên của ba phút UTC liên tiếp. Mở A +10 và B −10 ở giá 100 trong fixture. Native ledger ghi entry tại C3, client nhận tại C3+20 ns. Cash trader 196, donor 10, phí entry cộng 4. |
| C3+22 s | Detection trên một coherent cohort đã khả dụng, A90/B110, reporting FX 2. Ghim detection ID và expected arrival ID/time. Giữ nguyên cash, vị thế, depth và pending orders, kể cả bracket. Detection quote-free và chưa phát sinh maintenance fill. |
| C4 | Seal phút detection. Native giữ witness breach, pending link, provenance và state đã commit. Client state phản ánh receipts đã đến, trong khi arrival vẫn chờ. |
| C4+26 s | Quote A bid 4@95 của ca partial có economic tại mốc này, known +1 ns, available +2 ns, received +3 ns. Một quote đủ điều kiện có positive depth, đúng source record và age. |
| C4+28 s | Native xét risk bằng ledger và latest qualified marks/FX đã khả dụng tại arrival. Nếu đã khỏe, đóng pending mandate và giữ bracket. Nếu vẫn breach và đủ authority, retire riêng protection được sở hữu ở primary theo hợp đồng hiện hành rồi thử IOC, giữ hedge và donor. |
| C5 và C5+20 ns | C5 là commit frontier của phút arrival, ghi actual fill, realized PnL, phí và depth debit một lần. C5+20 ns là client receipt. Hai feedback policies giữ cùng economics và đúng quyền thấy facts. |

Giữ ba kiểm riêng cho dữ liệu. Tại detection, dùng latest marks/FX as-of
cursor. Tại arrival, dùng latest qualified cohort và executable quote as-of
cursor. Khi ghi sổ, kiểm freshness qua commit theo hợp đồng hiện có. Thử
case hedge mark hết hạn giữa cursor và seal để phân biệt valuation tại
cursor với điều kiện coverage để book fill. Hoán đổi thứ tự marks cùng
cohort và đổi future suffix mà giữ prefix causal không được đổi ledger
hoặc actor view tại C4. So prefix kinh tế và visibility. Mỗi full plan vẫn
có fingerprint riêng cho dữ liệu future đã khai báo.

## 4. Oracle số độc lập

Ghim fixture của [coherent cross](../tests/q12116/test_oma_bar1m_coherent_cross_market.py)
và trình tự của [cross-minute isolated](../tests/q12116/test_oma_bar1m_cross_minute_maintenance.py).
Settlement currency dùng cho bảng này. Cash mở trader/donor là 200/10.
Entry A +10 và B −10 ở 100, phí mỗi fill 2. Gross IM 0,05 và MM 0,01.
Reporting FX 2. Tính NAV từ cash hai thành viên cộng UPL theo actual lots.
Phí trong bảng là phí tích lũy, gồm 4 của hai entry. Số này là kỳ vọng
cho test sẽ triển khai, dẫn xuất từ dữ kiện fixture và kiểm lại bằng
Decimal ngoài engine. Trong fixture này, eligible collateral của pool
bằng NAV, gross maintenance là tổng notional theo mark nhân 0,01,
headroom là eligible collateral trừ maintenance.

| Ca | Marks tại arrival | Fill phát sinh | Cash trader/donor | Lots A/B | Realized A / phí | NAV / MM / headroom |
| --- | --- | --- | --- | --- | --- | --- |
| Recovery | A90/B100 | 0, giữ bracket, hết pending mandate | 196 / 10 | +10 / −10 | 0 / 4 | 106 / 19 / 87 |
| Partial | A90/B110 | Bán A 4@95, terminal `IMMEDIATE_REMAINDER_CANCELED`, 4 filled, 0 working, 6 terminal unfilled | 174 / 10 | +6 / −10 | −20 / 6 | 24 / 16,4 / 7,6 |
| Zero depth | A90/B110 | Request vắng executable quote. `NO_TRADABLE_REMAINDER`, 0 filled, 0 working, 10 terminal unfilled | 196 / 10 | +10 / −10 | 0 / 4 | 6 / 20 / −14 |
| Wrong side | A90/B110 | Có ask hợp cấu trúc, native cần bid. `NO_TRADABLE_REMAINDER`, 0 filled, 0 working, 10 terminal unfilled | 196 / 10 | +10 / −10 | 0 / 4 | 6 / 20 / −14 |
| Stale quote | A90/B110 | Full request có quote quá tuổi trả `BAR1M_RISK_QUOTE_CLOCK` tại preflight trước tạo owner | — | — | — | — |

Ca partial có reporting NAV/MM/headroom 48/32,8/15,2. Recovery là
212/38/174. Hai ca no match là 12/40/−28. Verify cả cash bucket và lots,
fee journal, realized PnL, depth debit, reserve terminal, owner của
bracket và lifecycle report. Ca no match giữ shortfall và hành vi
retire protection của native trên breach thật. Ca detection khỏe dùng
negative control khi về sau mới breach, giữ contract hai bước hiện có.

## 5. Exit gate, ngân sách và bằng chứng

1. **Admission và ABI.** Public typed plan bind exact allowlist, phiên bản
   đã cài báo capability mới, old ELF từ chối trước create. Các ca
   stale quote, stale/missing mark/FX, wrong account/symbol/side, link
   duplicate/foreign, same-minute pool delay và arrival đúng seal có
   oracle trạng thái riêng.
2. **Modeled execution.** Chạy §4 trên endpoint public với cả hai feedback
   policies. Dùng đủ fixture OHLC và OLHC theo profile đã đăng ký để kiểm
   thứ tự trong phút. Kiểm pending, retirement, 4/10 fill, fee, realized,
   cash, collateral, IM/MM, shortfall và report clocks. Kiểm common
   shock giữ cohort nhất quán, stale thiếu coverage và quote xuất hiện
   sau arrival không tạo fill quá khứ.
3. **Checkpoint và không lặp bút toán.** Đối chiếu one-shot với warm
   restore và detached cold restore qua C4, rồi C5+19 ns. Test
   generation/foreign root, resend duplicate, future-suffix perturbation
   và publish đúng một lần. So audit kết quả kinh tế, native WorkCapture
   counters, report ID, receipt cursor và terminal fingerprint phù hợp
   với cùng plan. Dùng exact wheel cho mỗi bên restore.
4. **Khả dụng downstream.** Kiểm direct core wheel và sdist rebuild trên
   đúng native ELF, import origin/capability, installed endpoint example
   và RI đọc lại đúng cutoff trong fixture. Re-run predecessor cases
   immediate cross, delayed isolated, bracket/COR-12 và A069/A071 bị
   ảnh hưởng. Chạy CI cho dependency thực đổi. Signoff venue và actual
   Original tách theo claim.
5. **Bàn giao.** Ghi trong unified plan exact source SHA/tree, core/native
   hashes, case IDs, actual/expected, first divergence của ca lỗi,
   cleanup receipt và remaining owner. Mỗi build/test run có before/after
   free bytes/inode và inventory theo [runbook](../docs/BUILD_TEST_CLEANUP.md#before-a-run).
   Ưu tiên một worker cho test local. Chỉ admit wheel/native build với
   forecast đã ghi và sàn 5 GiB sau phần tăng thêm. Khi không đủ,
   thực hiện build matrix ở GitHub-hosted runner. Giữ exact artifacts,
   logs, packets, dependencies và môi trường đang dùng.

## 6. Phạm vi tiếp theo và theo dõi debt

| Khoản nợ | Owner | Điều kiện mở tiếp |
| --- | --- | --- |
| Funding trong cùng pool | Q121 carry + OMA | Sau khi delayed pool đạt, đóng oracle entitlement, payment, rate/FX vintage và idempotency trong cùng settlement currency. Ghim riêng thứ tự với arrival và ảnh hưởng đến residual. |
| Hedge mode cùng instrument | Q121 account + OMA | Định danh physical side trong position, order, reserve, reduce-only, funding, margin, IOC và checkpoint. Chốt migration one-way và policy từng venue. |
| Nhiều pool, nhiều mandate, retry chains, nhiều đồng settlement, IOC hedge/donor và portfolio margin | Q121 risk + OMA | Scope và capabilities riêng khi có oracle. |
| Paper/demo/live, legacy Original, provider và signed cash/FX/membership | OMA venue/data + Q121 producer + RI/APF | Thu trace đã được cấp quyền cho profile đã công bố. Giữ source/clock, tài khoản/currency, bản đối chiếu fill/fee/cash, trạng thái sau reconnect và first divergence. |
| Q121 16.7–16.8, R04–R07 và RI-10/RI-F rộng hơn | Owner theo kế hoạch release | Giữ trạng thái và exit theo guide gốc. NEXT-07 không cấp thêm quyền chạy portfolio production, nghiên cứu holdout hay benchmark whole-study. |

**Bước duyệt triển khai.** Review scope, ABI/capability, artifact baseline
và oracle sau NEXT-06. Khi được duyệt, mở nhánh triển khai từ đúng release
lineage. Sửa theo ownership ở §2, hoàn tất exit ở §5 và đưa bằng chứng
vào unified plan trước khi mở pooled funding.

<a id="next07-pooled-funding"></a>
## 7. Funding primary trước arrival trong cross pool

Trên profile delayed two-market đã nghiệm thu, khai một
`Bar1MFundingInputsV1` cho account giao dịch và primary instrument.
Fixing và payment đều nằm trong phút arrival, với fixing economic
trước payment economic và payment available trước arrival. Mandate
arrival phải cite payment cùng quotes, marks và FX đã được nhận theo
contract hiện có. Carry ledger lấy signed lots thật tại fixing và
đối chiếu lot hint. Funding rate và fixing reference là facts của
nguồn funding, tách khỏi reporting FX. Ghi tiền bằng settlement
currency tại seal, và dùng receipt muộn hơn khi nguồn funding chưa
đến phía client. Giữ khả năng đọc riêng phí giao dịch, funding, FX và
cash từ journal chuẩn.

| Ca | Kỳ vọng theo settlement currency |
| --- | --- |
| Debit, rate 1%, fixing 90, actual long 10 | Funding −9. Sau IOC 4@95, cash trader 165/donor 10, vị thế +6/−10, NAV 15, MM 16,4, shortfall 1,4. Phí IOC 2 tách riêng. |
| Credit, rate −2%, fixing 90, actual long 10 | Funding +18. Pool NAV 24 vượt MM 20, giữ protection và hai vị thế, cash trader/donor 214/10. |
| Cutoff, restore và replay | Cut tại fixing khi chưa payment, và C5+20 ns khi chưa tới receipt +25 ns. Đích cùng tiền và fill với one-shot, một payment duy nhất và thông tin client theo receipt. |
| Scope guard | Hedge instrument, donor, payment tại/sau arrival hoặc nhiều pair bị từ chối. Released ELF thiếu capability tổ hợp bị từ chối trước tạo owner. |

Capability `bar1m_cross_pool_funding_v1` thuộc cả full plan và prefix.
Risk, funding, order matching và cash vẫn nằm cùng native account.
Phạm vi này giữ profile two-market one-way, cùng đồng settlement,
one primary fixing/payment, và BAR1M opt-in.
[Unified plan](implement.md#next-07-four-business-debts) ·
[Funding fixture](../tests/q12116/test_oma_bar1m_cross_pool_funding.py)
