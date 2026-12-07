# Hedge cross pool, hedge BAR1M và portfolio margin

Nền `0e3e8cd`, sau R3 A–D. Mở rộng native financial ledger theo các
track OMA-05, OMA-09 và OMA-10. Hợp đồng position key giữ account,
instrument và Long/Short qua order, journal, risk và restore. Hạch toán
tại account có quyền ghi. Quyền dùng collateral chỉ thay đổi phép xét
margin. [Guide hedge](QUANTBT_HEDGE_MODE_SAME_INSTRUMENT_GUIDE_VI.md) ·
[Guide cross pool](QUANTBT_NEXT07_BAR1M_CROSS_POOL_DELAY_GUIDE_VI.md)

| Phase · owner | Scope | Exit |
| --- | --- | --- |
| HP1 · Q121/OMA | Cross Gross với một account giữ hai side của cùng linear instrument và các member cấp collateral bằng settlement currency chung. Opt-in qua hedge setup và profile pool đã có. Cùng native ledger, order, funding và maintenance IOC owner. | Cả hai side góp gross IM/MM. Pool hỗ trợ admission. Donor không tài trợ fee bằng số dư của mình và giữ cash nguyên. Kiểm maintenance chỉ giảm side được cấp quyền, funding theo fixing và source sequence, receipt có side, warm/cold restore và old ELF từ chối capability mới. |
| HP2 · Q121/OMA | Opt-in BAR1M trên cùng instrument hedge. Gắn side ở ingress của lệnh và ở mỗi order con, quote, protection, funding và maintenance trên agenda hiện hữu. Giữ nguồn OHLCV, mark và FX, tách arrival, seal và client receipt. | Hai modeled path và hai chế độ feedback, thử giới hạn depth dùng chung, sai side, partial, replace/cancel, cover protection, funding và maintenance tại cùng cursor. Đối chiếu native postings và warm/detached qua chưa nhận receipt. |
| HP3 · Q121/OMA/RI | Mở rộng margin mô phỏng theo policy được khai báo cho cả actual, working và reachable risk. Dùng joint scenario, FX/haircut, risk unit, tier, phí và nợ từ cùng ledger. | PMR-01–08 theo profile, gồm basis, thiếu/stale facts, order-inclusion, hedge unwind làm risk tăng, cache/full recompute và admission/liquidation có số liệu. Exact venue PM phụ thuộc policy/component authority và profile riêng. |

Portfolio margin mô phỏng giữ provenance của tham số và bộ scenario
được công bố. PM theo venue cần bảng component, tier, spot-in-use,
sản phẩm và policy as-of tương ứng trước khi có claim exact.
[OMA-05 và PMR](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma17)

Giữ capability riêng cho từng tổ hợp đã qua exit. Roster gắn exact source,
core wheel, sdist-rebuilt và native ELF. Ghi từng gap với owner, ảnh hưởng,
oracle và hành động tiếp theo. User duyệt cả ba hạng mục triển khai.
Hosted CI, release, dữ liệu tài khoản thực và parity theo gate hiện hành.

## Mở rộng sau HP1–HP3

Nền `40b2b0e` đã qua 320 ca trên mỗi vai trò và 411 ca Rust account.
Các hạng mục tiếp theo được duyệt cùng yêu cầu mở rộng hedge và policy
venue. Cổng hosted CI và phát hành tiếp tục theo unified plan.

| Phase · owner | Goal và scope | Exit |
| --- | --- | --- |
| HP4 · Q121/OMA | Khai báo nhiều cặp trader/symbol trên một root CrossGross. Các trader có thể có linear instrument thanh toán bằng currency khác nhau. Hedge order ID, funding và maintenance trỏ về đúng account, symbol và side. | Ca hai trader cùng symbol và hai settlement, xét IM/MM theo FX, đủ tiền phí tại đúng wallet, từ chối trùng identity và donor trade, kiểm funding/liquidation và cold restore. |
| HP5 · OMA/Q121 | Đưa hai bracket theo side và mandate hedge qua nhiều phút vào agenda BAR1M. Dùng cùng thanh khoản phút, mark/FX và quote IOC có quyền. | Kiểm TP/SL cùng nến trên OHLC/OLHC, vị thế side kia, quote đến sau breach, phục hồi ở mốc chờ, thiếu depth, recovery trước arrival, warm/cold và receipt. |
| HP6 · OMA/Q121/RI | Chốt các công thức portfolio margin venue có authority đủ. OKX Risk Unit Merge, Binance Portfolio Margin theo profile riêng. | Bản ghi policy as-of, bản tính từng component và oracle venue. Kiểm bound account, dữ liệu trước cutoff, order inclusion, stale, ledger và round trip. Ghi rõ phần nào tính được từ input chính thức và phần nào cần thành phần do venue xuất. |

**Phụ thuộc.** HP4 dùng prior gross pool và journal side, HP5 tái dùng
setup BAR1M và agenda cùng ledger, HP6 dùng cùng account valuation.
Metadata venue phải chỉ rõ loại account, thời điểm ghi nhận, thẩm quyền
tham số và override. Worktree không dùng account credentials hay gửi
lệnh giao dịch. Script local kiểm resource trước build, log cả lỗi và
chỉ dọn scratch của phase. [Cleanup](../docs/BUILD_TEST_CLEANUP.md#before-a-run)

### Policy venue ghi nhận ngày 2026-12-06

- `okx-portfolio-risk-unit-merge-2026-12-06` áp dụng bản tài liệu Risk
  Unit Merge, với một account native net mode. Từng nhánh giữ vị thế,
  positive-delta và negative-delta được tổng hợp theo risk unit. Công
  thức giữ MR9, floor MR7, lựa chọn giữa hai nhánh có và không kèm spot
  orders, sau đó cộng phần vay. Position Builder là nguồn đối chứng
  cho các thành phần MR, spot-in-use và account. [Công thức OKX](https://www.okx.com/help/portfolio-margin-mode-cross-margin-trading-risk-unit-merge) · [Position Builder](https://www.okx.com/docs-v5/en/#trading-account-rest-api-position-builder-new)
- `binance-portfolio-margin-2026-12-06` áp dụng Portfolio Margin với
  Open Loss. Equity cộng theo net asset đã quy đổi bằng index và tier
  theo từng phần, dùng giá trị đầy đủ khi asset âm. IM/MM theo từng
  futures hoặc loan, với maintenance deduction của bracket. Open Loss
  nhận các giá trị đã chiết khấu của từng order theo policy cùng ngày.
  [Công thức và ví dụ Binance](https://www.binance.com/en/support/faq/detail/4868b2f1aa6c4d08af973328462bb0bd) · [Tier collateral](https://www.binance.com/en/support/faq/detail/937b8e81d03f475c8d7a0d42ec381510)

Mỗi gói component giữ hash nguồn, hash policy/tier, formula revision,
account, clock quan sát/nhận, thời hạn và hash sổ lệnh/ledger. Thay đổi
tham số theo account đi qua policy hash và cùng điều kiện cutoff.
Đợt này tái tính công thức trên component đã khai báo. Tái tạo chính
xác thành phần nội bộ của venue khi giả lập lệnh mới cần nguồn component
ở từng mốc, quyền đọc account phù hợp và biên nhận venue độc lập.

### HP7 · Mô phỏng theo dữ liệu đã có

Goal là kiểm các component theo vòng đời lệnh trên cùng cutoff,
cùng sổ lệnh native và cùng số dư. Q121 sở hữu lệnh, posting và
checkpoint. OMA sở hữu profile và oracle. RI đọc bằng chứng có
định danh state và clock.

- HP7a dùng fixture lệnh native đang có, snapshot policy public đã
  lưu và ví dụ venue công khai. Kiểm giữ vị thế, có lệnh working,
  và replay giả định lệnh khớp. Đối chứng cash, fee, lots, reserve,
  binding sai state, late quote và cold restore. Binance Open Loss
  gắn đúng loại lệnh spot Cross Margin. OKX dùng component từ ví dụ
  Position Builder và stress khai báo cho nhánh giả định.
- HP7b dùng minute, mark, FX, bracket và quote đã có để kiểm khả
  năng ghép hai trader hedge thanh toán cùng currency với một
  mandate side-specific trì hoãn. Kiểm capacity chung, cách ly
  account/side, recovery, receipt và restore. Ghi chính xác phần
  tổ hợp đã chạy và cổng nào vẫn chặn.

Ghi từng debt với owner, phạm vi, phép thử còn thiếu và giới hạn
claim. Công thức portfolio margin dùng cho valuation và đối chiếu
trên component theo state. Quyền admission/liquidation theo venue
cần producer causal của chính profile đó. [Biên giới hiện hành](../docs/architecture/execution-plan.md)

### HP8 · Admission native theo profile venue tuyến tính

Q121 và OMA mở profile opt-in cho một tài khoản net, một linear
perpetual và một settlement. Risk numeraire là USD khai báo riêng.
Cho lệnh đi qua native order owner và tập trạng thái actual, các
tổ hợp working remainder, và projected fill đã có. Sinh component
cho từng snapshot từ số dư, UPL, lot, mark và asset index đã commit.
Fixture và policy public ở HP7 là nguồn đối chứng.

| Profile | Mô hình và exit |
| --- | --- |
| Binance USD-M | Tính tier haircut trên net asset USD gồm UPL. Tính IM theo leverage khai báo và MM theo bậc notional cùng deduction. Áp dụng gate uniMMR 1,2 cho lệnh thường và giữ margin/cash guard cho reduce-only. Oracle gồm tier edge, working order, phí, UPL, mark và asset index. |
| OKX một risk unit linear | Tính MR1, MR4, MR6, MR7 và MR9 từ tham số có provenance và exposure tại cutoff. Giới hạn MR7 ở band được khai báo. Sau mỗi projected fill tính lại MM và IM bằng 1,3 lần MM. Oracle gồm working long/short, MR7 chi phối, cap, phí và margin. |

Mỗi profile khóa policy revision, source hash và giới hạn thời gian.
Điều kiện thiếu dữ liệu, profile hết hạn hoặc vượt band phải có lỗi
hoặc trạng thái unavailable rõ ràng. Exit chạy cold restore trước
fill, late mark/FX, thiếu nguồn và kiểm hai bản cài cùng ELF. Ghi
component thực và tiền tệ của threshold. Sổ tiền, reservation và
settlement vẫn thuộc native owner.

Profile mô phỏng này dùng các công thức công khai trong scope
linear hẹp. Exact parity ở cấp tài khoản venue cần oracle cho cả
spot-in-use, multi-asset, borrow, options và Open Loss ở admission.
BAR1M nhiều settlement và nhiều mandate giữ cổng và fixture riêng.

### HP9 · Composition BAR1M và portfolio margin cấp tài khoản

| Cổng · owner | Scope | Exit |
| --- | --- | --- |
| HP9a · Q121/OMA | Nhiều cặp detection/arrival trong hedge pool hai trader. Agenda sắp theo clock đã khai báo. Mỗi quote có một mandate duy nhất. | Hai latch trước close, IOC thứ nhất phục hồi hoặc còn breach, IOC kế đánh giá trạng thái đã ghi sổ. Kiểm cash, fees, depth, warm/cold và từ chối clock trùng. |
| HP9b · Q121/OMA | Hai linear market dùng hai đồng settlement, FX riêng theo từng nguồn và cutoff. Sổ tiền và fee tách wallet. | Bằng chứng mark/FX của cả hai leg tại detection và arrival, kiểm valuation, thiếu hoặc late FX, cash và cold restore. |
| HP9c · OMA/Q121/RI | Mở venue margin ở cấp tài khoản qua ledger, typed policy và completion envelope hiện có. Phạm vi user giao gồm multi-asset, spot/Open Loss, vay, options và liquidation. | Từng component có oracle độc lập, policy as-of, state trước và sau order hoặc IOC, nợ và phí thực, guard khi thiếu authority. Capability chỉ công bố profile đã qua từng exit. |

Phân biệt số liệu từ sàn với stress đã khai báo và depth mô phỏng.
Kiểm roll-forward theo từng tranche và ghi nợ với owner, scope
và ca cần chạy. [Guide BAR1M](QUANTBT_NEXT07_BAR1M_CROSS_POOL_DELAY_GUIDE_VI.md)

#### HP9c policy và authority

| Route | Công thức và phạm vi |
| --- | --- |
| `BinanceAccountRiskProfileV1` | Tổng hợp vị thế linear USD-M, custody spot và nợ thực trên một account net. Haircut marginal theo net equity USD từng asset, sau UPL và nợ. Open Loss theo phần payment/receipt của working spot và tier tại completion mask. Borrow dùng terms, capacity và account margin trước posting. Ngưỡng 1,2 chặn tăng risk. IOC giảm vị thế được cấp quyền tại 1,05. |
| `OkxOptionsRiskProfileV1` | Một account net, các risk unit được khai báo. Revalue vị thế native với scenario mark/FX tại anchor. MM mỗi unit là max của MR7 và max(MR1, MR2, MR6) cộng MR3/4/5/9. MR6 lấy nửa extreme loss đã khai báo. IM bằng 1,3 lần tổng MM. MR7 là phí/slippage đã khai báo theo side trong band đầu. Dùng IOC reduce-only có authority tại 100% MM. |

Binance policy từ [uniMMR và Open Loss công khai](https://www.binance.com/en/support/faq/detail/4868b2f1aa6c4d08af973328462bb0bd).
OKX policy từ [risk unit merge công khai](https://www.okx.com/help/portfolio-margin-mode-cross-margin-trading-risk-unit-merge).
R3/HP7 snapshot giữ tham số nền. Oracle HP9 dùng index, haircut và
premium shock cố định để kiểm phép tính và cutoff. Nguồn shock và
giá giảm vị thế do caller ghim. Risk và fill chạy lại trên mỗi trạng thái
sổ. Các phạm vi dưới đây cần bằng chứng và exit riêng.

| Debt · owner | Exit |
| --- | --- |
| OKX spot-in-use và MR8 · OMA/Q121 | Tính equity và delta offset cho các nhánh có/không spot theo holds, positive orders và negative orders. Ghim lending tier, potential loan, lãi, settlement debit và forced repay. Đối chiếu với Position Builder hoặc oracle cùng profile. |
| Venue options grid và closeout · OMA/Q121 | Chứng minh producer cập nhật giá option/theta/vol/rate và MR7 scaling cùng cutoff. Kiểm exercise/expiry và ưu tiên hedge, giảm hợp đồng, quote và phí theo từng bước venue. |
| Binance COIN-M và lending tiers rộng · OMA/Q121 | Kiểm notional nghịch đảo, giá index, margin của hợp đồng khác settlement và trình tự xử lý nợ. Đối chiếu tier nhiều bậc và auto-fund/liquidation có authority cùng account. |
| Composition nâng cao BAR1M · OMA/Q121 | Kiểm nhiều mandate trên cùng fixture nhiều settlement, quyền dùng chung một depth feed và thứ tự khi nhiều mandate đến cùng cursor. Hai capability HP9 có oracle riêng theo profile. |

### HP10 · Chạy chung settlement, mandate và mở rộng venue risk

Goal dùng cùng ledger, committed-price frontier và ownership của HP9.
Baseline thuần tài liệu `73d438d`, runtime HP9 `92d86cf`. Tất cả
profile là opt-in và dùng fixture đã ghim hoặc tổng hợp. BAR1M vẫn
opt-in trên public route. Đối chứng theo công thức, sản phẩm, đơn vị
và chính sách tại cutoff của nguồn. Giữ claim parity theo venue
riêng khi thuật toán hoặc dữ liệu production vượt hồ sơ công khai.

| Cổng · owner | Nghiệp vụ và exit |
| --- | --- |
| HP10a · OMA/Q121 | Hai linear market và hai settlement trong cùng gross pool. Nhiều detection và arrival độc lập, quote có một owner, arrival thứ hai nhìn ledger của IOC đầu. Giữ thời hạn tiếp theo của từng detection và một lịch funding khi đủ authority. Kiểm warm/cold, vị thế, fee từng wallet, FX và quote thiếu hoặc đến muộn. |
| HP10b · OMA/Q121 | OKX spot-in-use theo equity, delta đối ứng và giới hạn theo risk unit. Đối chiếu nhánh có và không spot, chưa khớp và sau khớp. MR8 nối nợ thực hoặc potential borrowing theo luật profile, tier, FX và thời điểm. Test tài sản có nhiều nghĩa vụ và việc trả nợ. |
| HP10c · Q121/OMA | Binance COIN-M dùng inverse exposure và notional từ số contract cùng multiplier. Áp tier/deduction, mark coin và asset index tại đúng frontier. Kiểm native settlement, collateral, admission, giảm vị thế, phí và restore cùng USD-M. |
| HP10d · Q121/OMA | Trình tự thanh lý mô phỏng có policy và quote/depth đã khai báo. Hạ rủi ro theo từng bước, post một lần rồi recheck. Dừng khi khỏe hoặc hết authority. Không gán thứ tự proprietary nếu không có oracle. |
| HP10e · OMA/Q121 | Định giá options động từ underlier, thời gian và vol/rate đã cam kết. Dùng pricing kernel hiện có, stress theo model đã khai báo và quan sát hợp lệ. Kiểm cold restore, input đến muộn, giá premium, trạng thái working và actual. |

Tài liệu nguồn xem ngày 2026-12-06. [OKX risk unit merge](https://www.okx.com/help/portfolio-margin-mode-cross-margin-trading-risk-unit-merge) · [Binance uniMMR](https://www.binance.com/en/support/faq/detail/4868b2f1aa6c4d08af973328462bb0bd) · [Binance COIN-M contract size](https://developers.binance.com/docs/derivatives/coin-margined-futures/market-data/rest-api/Exchange-Information).

#### HP10 · Phạm vi mô phỏng và nợ theo owner

| Nghiệp vụ | Phạm vi và điều kiện mở rộng |
| --- | --- |
| BAR1M · OMA/Q121 | Hai instrument, tối đa hai settlement của leg giao dịch và bốn cặp mandate trên cùng gross pool. Có thể cấp collateral thứ ba theo đơn vị tiền tệ riêng với FX được ghim. Priority opt-in cho phép các arrival có cùng timestamp dùng chung quote. Funding theo cặp có thể trải qua bốn phút. Debt giữ chung depth ở các timestamp khác nhau, settlement giao dịch thứ ba và funding trên leg hedge. |
| OKX · Q121/OMA | Held spot dùng min của equity tuyệt đối, delta đối ứng và cap. Chọn nhánh MM thấp hơn ở holdings. Admission vẫn lấy upper bound derivatives-only trên pending completion. MR8 dùng principal và interest thực cùng tiers, và dùng fork để duyệt yêu cầu vay. Exact pending signed-orders, potential borrow tự động, frozen equity, interest-free và forced repay cần producer theo scope và oracle venue. |
| Binance · Q121 | Sổ custody net gộp USD-M, COIN-M và spot. COIN-M chọn tier theo base notional nghịch đảo với index độc lập. Fixed-lot IOC/FOK tại một tick có reciprocal fee và realized cash; GTC và dải execution rộng cần reserve bounds theo price, partial partitions và checkpoint test. [CM bracket receipt schema](https://developers.binance.com/en/docs/catalog/advanced-trading-derivatives-trading-portfolio-margin/api/rest-api/account#cm-notional-and-leverage-brackets) |
| Closeout · Q121/OMA | Native tự quyết định từng bước khi threshold còn breach, quote mất thì bỏ. Trình tự ràng buộc với roster quote đã khai báo. Exact venue cần authority cho lựa chọn hedge, ưu tiên instrument, vòng hủy lệnh và risk ladder thực. |
| Option grid · OMA/Q121 | Pricing Black-76 deterministic ở từng observation cutoff, grid chỉ hoạt động với mark/FX đã committed. Premium quote/base dùng công thức riêng. Delta của premium base cần quantity và conversion chain đủ thẩm quyền để tham gia spot-in-use. Hiệu chỉnh curve và IV surface của venue, expiry/exercise và replay direct cần oracle bổ sung. |

#### HP10 · Priority, collateral và funding schedule

- `Bar1MPooledMaintenancePriorityV1` xếp hạng từ hai đến bốn arrival có
  detection được liên kết. Các arrival cùng timestamp dùng thứ tự khai báo.
  Nếu cùng quote, chỉ fill đã ghi sổ làm giảm depth. Native đánh giá lại
  pool sau mỗi posting. Fill giữ quote ID và priority. Đổi thứ tự với 5
  lots depth kiểm allocation 4+1 hoặc 3+2, còn 4 lots kiểm bucket cạn.
- Pool hai market nhận tối đa bốn account gồm một trader và tối đa ba
  collateral-only donor qua `additional_collateral_accounts`, dùng các
  settlement wallet đã được định danh. Phép kiểm giữ tổng vốn góp cố định
  và đối chiếu từng wallet, fee, NAV, thâm hụt maintenance và warm/cold.
- Với hai settlement giao dịch, `Bar1MCollateralFXInputsV1` gắn thêm
  một ví collateral có số dư và lịch haircut của donor. Nguồn FX ghi
  cặp tài sản theo thứ tự collateral/reporting. Điểm mở đầu phải có trước
  admission của lệnh hedge và còn hiệu lực đến seal đầu.
  các mandate trích điểm được biết tại cursor và còn hiệu lực đến mốc
  đánh giá. So sánh FX 4 và 5 cho cùng 30 đơn vị collateral để đối chiếu
  nhánh IOC và nhánh recovery. Đối soát ví của donor sau cold restore.
- Lịch funding của pool hai market nhận tối đa bốn cặp trong các phút
  khác nhau. Cặp đầu có fixing sau detection đầu và ghi payment trước
  arrival đầu. Native ghi signed cash vào wallet trader tại từng seal,
  giữ capture, availability và receipt theo event gốc. Đối chiếu debit
  và credit độc lập, entitlement, khóa receipt và cold restore.

#### HP10 · BAR1M hai trader và ba settlement giao dịch

- Scope `trading_accounts` gắn hai trader đầu theo thứ tự request.
  Mỗi cặp trader/market có tối đa một GTC fixed-lot đã đến trước Open
  đầu. Lệnh trên market phụ đủ điều kiện tại Open và chia depth của
  chính market đó. Market chính giữ bracket của trader đầu. IOC ở
  market chính có thể giảm vị thế của một trong hai trader theo
  mandate, quote và priority đã khai báo.
- `third_market` gắn instrument thứ ba với settlement giao dịch riêng.
  Tại mỗi cursor, kiểm mark và FX của các market. Ghi fee và funding
  vào đúng ví của trader. Giữ nhánh collateral-only cũ và chạy hồi quy
  profile một và hai market.
- Funding có tối đa bốn cặp theo vị thế thuộc trader được khai báo.
  Mỗi ví nhận tối đa một cặp trong một phút. Các ví khác nhau có thể
  fixing và payment cùng giờ. Tính theo lot thực tại fixing, post tại
  seal và giữ receipt đã khai báo. Kiểm đủ hai feedback policy và cold
  restore giữa fixing và payment.
- Exit gồm đối chiếu literal lot, fee, signed cash, risk, quote rank
  và cutoff trên hai vai trò installed cùng ELF. Từ chối clock tại
  hoặc sau Open, thiếu FX tại cursor, dư depth và nhiều cặp cùng ví.
- Giới hạn của biên nhận HP10 ban đầu gồm market phụ có IOC nội phút,
  maintenance đi cùng GTC thường và funding theo episode. Nhánh NEXT-07
  bổ sung các tổ hợp dưới đây.

#### NEXT-07 · Hedge vật lý, IOC market phụ và episode

- Giữ tối đa hai trading account và ba market đã khai báo. Binding
  native giữ account, instrument và Long/Short. Market phụ lấy đúng thứ
  tự Open và trần khối lượng của mình. IOC sử dụng quote riêng, giữ
  bằng chứng mark/FX và bar đích trong agenda chung. Liquidity của đường
  nến và depth của quote có bằng chứng riêng.
- Khi pool còn breach và có IOC capacity, native check slot trước khi
  hủy standing GTC và protection thuộc vị thế đích. Kiểm receipt hủy,
  release, fill và mark/report clocks. Kiểm đối chứng healthy, depth đã
  cạn, lệnh ở side khác và restore. Lifecycle revision đang chờ còn
  qua guard hiện hành.
- Funding revision post delta của bill gốc một lần ở seal mới và giữ
  source clock tới lúc nhận. Episode custody đọc native fixing theo
  thứ tự dispatch của agenda và đối chiếu từng delta với operation mở,
  cash posting và account report. Kiểm fixing dẫn và theo sau fill
  trong cùng seal, debit/correction được nhìn ở hai cutoff, hai side,
  hai feedback, cold restore và ba ví không trộn đơn vị.
- Exit installed dùng direct và rebuilt core cùng ELF. Quyền chạy
  BAR1M vẫn opt-in. Giữ gate riêng cho hơn hai trader hoạt động,
  liquidity ngoài tape, lệnh market phụ sau opening ngoài IOC đã khai,
  và đối chiếu venue theo từng claim.
  [Hợp đồng public](../docs/ohlcv_execution.md#physical-hedge-and-auxiliary-market-maintenance) ·
  [Biên nhận và budget](implement.md#next-07-oma-wfo-ri-debt-goal).

### HP11 · Pending risk, COIN-M resting orders và dữ liệu venue

Goal đóng các phần nghiệp vụ đã giao trên runtime HP10
`fbed28f` và checkpoint `bd1da9b`. Dùng cùng native order,
risk envelope và ledger. Giữ profile mô phỏng chủ động opt-in.

| Cổng · owner | Exit |
| --- | --- |
| HP11a · OMA/Q121 | OKX tính hai nhánh có và không spot trên cùng họ completion. Chọn theo rủi ro xấu nhất của từng nhánh trước khi dùng cho admission. Cấp potential borrow có scope và quota, actual debt chỉ ghi đúng một lần khi khớp. Kiểm working, partial, cancel, fees, MR8 và restore. |
| HP11b · Q121 | COIN-M GTC và immediate trong band giá dương đã khai báo. Phí reciprocal và realized cash có giá bất lợi riêng, giữ đủ reserve qua partition. Kiểm amend, partial, cancel, cold restore và cùng profile USD-M. |
| HP11c · OMA/Q121 | Thứ tự closeout theo phase được mô hình hóa và có authority từ quote. Kiểm cancel/hedge/reduction theo phase được hỗ trợ, đo lại sau posting và dừng khi recovery. |
| HP11d · OMA | Dùng quan sát IV có bid, ask hoặc mark, cutoff, expiry và instrument scope. Ghim quy tắc hiệu chỉnh, kiểm giá và độ nhạy, từ chối stale, future, ngoài coverage hoặc invalid curve. |

[OKX risk unit và MR8](https://www.okx.com/help/portfolio-margin-mode-cross-margin-trading-risk-unit-merge) · [Binance PM liquidation](https://www.binance.com/en/support/faq/detail/d0c3558829fa41eabeeaf3c32dbe1dad) · [OKX option market-data fields](https://www.okx.com/docs-v5/en/#rest-api-market-data-get-option-market-data).

#### HP11 · Giới hạn profile và điều kiện mở rộng

- **OKX · Q121/OMA.** Spot-in-use chọn một nhánh định giá cho
  toàn bộ tổ hợp completion đã nhận. Potential MR8 lấy phần thiếu
  native theo reserve của lệnh spot sell fixed-lot trong profile
  có quota. Fill ghi Borrow, debit, phí và proceeds cùng packet.
  Nợ mở gồm frozen equity của derivative fee/PnL, vốn vay
  theo tài khoản thực, miễn lãi và forced repayment. Mỗi claim
  cần oracle theo currency, cutoff và posting.
- **Binance · Q121.** COIN-M GTC cần band dương cùng lattice.
  Khớp nhiều giá qua các quote đủ điều kiện, luôn ghi reciprocal
  PnL và phí bằng coin. Theo dõi các tổ hợp có nhiều settlement,
  position side hoặc funding COIN-M trên chính profile đó.
- **Closeout · OMA/Q121.** Binance dùng cancel effective của
  Cross Margin trước IOC và đánh giá lại uniMMR. Các IOC venue
  tiêu thụ đúng quote của bước. OKX general reduction đi theo
  ladder khai báo. DDH1, DDH2 và paired basis hedge cần mandate,
  quote và oracle theo từng phase. Binance insurance fund, ADL
  và margin liquidation sau derivatives cần hồ sơ theo owner.
- **IV · OMA.** Tổng variance nội suy từ dữ liệu option-summary
  công khai và đi vào Black-76 tại cutoff đã ghim. Cần quan sát
  cùng thời điểm để nghiệm thu parity surface nội bộ của venue.
  Trace paper/live tiếp tục theo đúng profile được công bố.

[OKX portfolio margin](https://www.okx.com/help/portfolio-margin-mode-cross-margin-trading-risk-unit-merge) · [Binance liquidation](https://www.binance.com/en-IN/support/faq/detail/d0c3558829fa41eabeeaf3c32dbe1dad).

### HP12 · MR8, forced repayment và các bước venue

Goal hoàn thiện mô phỏng nghiệp vụ còn mở trên HP11 `339436c`.
OLHC, OHLC và BAR1M giữ lựa chọn đã công bố. Chỉ nhận giá, quote
và dữ liệu viện dẫn đủ điều kiện tại cutoff.

| Cổng · owner | Exit |
| --- | --- |
| HP12a · Q121/OMA | Native tính MR8 từ equity settlement, cash đã ghi, giá trị vị thế và phí dự kiến của lệnh phái sinh còn chờ. Không thu phí hay cộng principal khi chỉ đánh giá. Kiểm completed mask, cash và phiếu phí thực, giữ profile cũ và checkpoint. |
| HP12b · Q121/OMA | Forced repayment có hạn mức miễn lãi, đồng settlement, lượng bán và lượng nhận đã khai báo. Native ghi conversion và trả interest/principal cùng packet. Kiểm dưới ngưỡng, đủ/thiếu sức mua, partial và restore. |
| HP12c · OMA/Q121 | Gắn DDH1, DDH2, basis vào thứ tự OKX, đối chiếu thành phần stress và quyền dùng quote. Chỉ báo execution khi owner đã ghi fill. |
| HP12d · OMA/Q121 | Tính insurance fund trước ADL, dùng settlement, giá phá sản, sức chịu lỗ và đối tác đủ điều kiện tại cutoff. Kiểm số lot, nguồn, phí và readback scope. |
| HP12e · OMA | So markVol public của OKX ở strike giữ ngoài fit, cùng family, tenor và cutoff. Lưu source digest, sai số và coverage. |

Giữ scope tự động của venue theo dữ liệu được công khai. Sổ
debt ghi từng đường chưa chạy, ảnh hưởng, owner, phép thử và
đầu vào cần có. [OKX MR8 và liquidation](https://www.okx.com/help/portfolio-margin-mode-cross-margin-trading-risk-unit-merge) · [OKX liability và forced repayment](https://www.okx.com/en-us/help/borrowing-and-repaying-in-multi-currency-and-portfolio-margin-account-modes) · [Binance liquidation](https://www.binance.com/en-IN/support/faq/detail/d0c3558829fa41eabeeaf3c32dbe1dad) · [Binance ADL](https://www.binance.com/en/support/faq/detail/360033525471) · [OKX option-summary](https://www.okx.com/docs-v5/en/#rest-api-market-data-get-option-market-data).

#### HP12 · Giới hạn profile và đầu vào tiếp theo

- **Q121/OMA · MR8.** Candidate risk tính phí và equity theo
  settlement trên từng mask. Mark và phí dự kiến chỉ thay đổi
  margin. Fill dùng cash và reserve native. Tự cấp khoản vay
  mới khi phí hoặc PnL đã đến hạn vượt cash cần authority
  về hạn mức đúng tài khoản, các quy tắc miễn lãi và oracle
  posting cho từng loại debit.
- **Q121/OMA · Forced repayment.** Native dùng phần debt
  đã ghi trên mức miễn lãi trong terms. Một hoặc hai chân
  conversion dùng số lượng được cấp tại cutoff và chỉ lấy
  phần collateral thanh khoản có equity riêng. Mở rộng
  sang UPL chưa kết chuyển và tự chọn collateral cần quyền
  conversion, độ sâu, bảng quota và thứ tự tài khoản có nguồn.
- **OMA/Q121 · Các bước OKX.** Mandate cấp quote, size và
  expiry đã quan sát. DDH1/2 được kiểm theo MR9/MR1. Basis
  dùng hai FOK reduce-only cùng transaction, tính lại margin
  trên các completion đang có. Việc venue tự chọn instrument,
  khối lượng và lịch tái cân bằng cần trace phù hợp.
- **Q121/OMA · Binance.** Scope là one-way từ trạng thái
  sau IOC, fund có named settlement và ADL có đối tác được
  cấp. Pair facts dùng đúng bankruptcy price và audit native.
  Tự tiếp quản trong session, cạn fund qua nhiều mandate,
  queue toàn sàn và Delta Neutral cần input venue có thẩm quyền.
- **OMA · IV.** Đối chiếu strike và kỳ hạn với markVol công
  khai cùng generation. Sai số theo tenor cần tiếp tục định
  lượng qua nhiều snapshot. Parity surface nội bộ cần bộ
  quan sát có thẩm quyền ở đúng cutoff.

[OKX Portfolio Margin](https://www.okx.com/help/portfolio-margin-mode-cross-margin-trading-risk-unit-merge) · [Binance Insurance Fund](https://www.binance.com/en/support/faq/detail/360033525371) · [OKX option-summary](https://www.okx.com/docs-v5/en/#rest-api-public-data-get-option-market-data).

### HP13 · Credit tại fill, UPL và chọn closeout

Goal tiếp tục năm phần còn mở từ HP12 `32722a0`. Dùng
toàn bộ clock, audit và ledger hiện hành. BAR1M giữ opt-in.

| Cổng · owner | Phạm vi và exit |
| --- | --- |
| HP13a · Q121/OMA | Native tuyến IOC linear fixed-lot có authority vay theo settlement tại cutoff. Đo thiếu cash theo chính journal của fee và realized cash. Kiểm không có draw trước fill, đủ/thiếu/stale quota, khoản vay và fill nguyên tử, restore. |
| HP13b · Q121/OMA | Forced repayment tài khoản không auto-borrow xét equity cùng đồng khi có UPL linear chưa kết chuyển. Conversion tăng số dư thật, giảm nợ đã ghi nếu có. Kiểm mark cutoff, quota và nguồn collateral, giữ UPL trên vị thế và kiểm restore. |
| HP13c · OMA/Q121 | Native tìm công cụ và size hedge từ tập quote được phép. Chọn theo giảm stress và headroom, qua toàn bộ kiểm tra giao dịch của HP12. Kiểm thứ tự, depth và công cụ/size đã chọn. |
| HP13d · OMA/Q121 | Takeover Binance trong session dùng trạng thái IOC native, quỹ dùng chung theo settlement và đối tác ADL được cấp tại cutoff. Kiểm hết quỹ qua nhiều mandate, ưu tiên ADL, audit và restore. |
| HP13e · OMA | Đối chiếu IV với tín hiệu giá và Greeks công khai cùng clock theo đơn vị đã khai báo, giữ kết quả từng mẫu. Kiểm giới hạn coverage và ghi phần parity cần nguồn nội bộ. |

Các giao dịch mô hình chỉ dùng source authority được ghim. Thứ tự
nội bộ của sàn, quỹ và queue thật cần hồ sơ của chính venue.
[OKX vay và forced repayment](https://www.okx.com/en-us/help/borrowing-and-repaying-in-multi-currency-and-portfolio-margin-account-modes) · [OKX portfolio margin](https://www.okx.com/help/portfolio-margin-mode-cross-margin-trading-risk-unit-merge) · [Binance Insurance Fund](https://www.binance.com/en/support/faq/detail/360033525371) · [Binance ADL](https://www.binance.com/en/support/faq/detail/360033525471) · [OKX option market data](https://www.okx.com/docs-v5/en/#rest-api-public-data-get-option-market-data).

#### HP13 · Profile được chạy và nợ còn mở

- **Q121/OMA · Credit.** IOC linear fixed-lot dùng settlement fee,
  credit terms còn hạn và free count bằng 0 cho nợ từ debit thực.
  Admission xét completion đủ lệnh và giữ reserve từ cash sở hữu.
  Actual chỉ draw cho số lot khớp. GTC, depth book, funding
  phái sinh đến hạn và khoản vay khác đồng phí cần tính riêng
  working remainder và nguồn thu tại từng clock.
- **Q121/OMA · FRP từ UPL.** Opt-in khi auto-borrow tắt. Ngưỡng
  đọc UPL linear ròng, cash và nợ cùng settlement. Conversion
  mua đồng thiếu bằng quote có thẩm quyền. UPL tiếp tục thuộc
  vị thế. Tự chọn collateral, tài khoản phụ và hạn mức venue
  cần thêm dữ liệu về thanh khoản và custody.
- **OMA/Q121 · Hedge.** Mỗi bước xét tối đa 8 quote và 128 phương
  án. Engine ưu tiên headroom cao, stress thấp và ít lot hơn
  theo thứ tự xác định. Phí và funding packet vẫn do native duyệt.
  Kết quả cần quote, instrument, kỳ hạn và size bound đã khai báo.
  Venue tự chọn thời điểm và công cụ cần trace đối chứng.
- **OMA/Q121 · Binance.** Một trader active và một settlement fund,
  các đối tác ADL passive. Tiếp quản sau terminal IOC receipt
  cùng mark và trạng thái còn breach. Fund giữ coverage bằng
  locked custody, dùng tiếp số còn lại qua checkpoint. Scope
  cần bankruptcy price, fund budget và snapshot đối tác được
  cấp. Actual queue, Delta Neutral priority, tính sức chịu lỗ
  động của quỹ và nhiều trader active vẫn cần riêng.
- **OMA · IV.** Measure công khai dùng đúng contract/forward và
  ghim capture clock. Strict parity cần giá, volatility và Greeks
  cùng generation. Thử độ nhạy với clock tolerance và unit discount
  giữ sai số, coverage và kết quả gate theo từng holdout. Parity
  surface nội bộ cần oracle đồng thời từ venue.

[OKX Borrowing and repayment](https://www.okx.com/en-us/help/borrowing-and-repaying-in-multi-currency-and-portfolio-margin-account-modes) · [Binance ADL](https://www.binance.com/en/support/faq/detail/360033525471) · [OKX mark price API](https://www.okx.com/docs-v5/en/#rest-api-public-data-get-mark-price).

### HP14 · Credit cho GTC và depth book

- **Scope.** Profile OKX opt-in trên audited V2, giữ settlement/fees cùng
  currency, lệnh linear limit theo fixed lots và book synthetic hoặc observed
  L1/L2. Khóa nguồn stress, mark, FX và điều khoản vay theo cutoff đã khai báo.
  BAR1M giữ opt-in.
- **Working.** Native reserve giữ phần tiền có thể chi của chính lệnh.
  Completion envelope kiểm hạn mức chung bằng cận cash và phí qua các
  partition. Acceptance, amend và cancel chỉ đổi reserve và working terms.
  Fill sử dụng journal để tính khoản thực cần vay, rồi xác nhận sức chứa
  cho leaves và các lệnh đang chờ khác. Stale hoặc recalled credit phải
  chặn khoản vay tại cursor.
- **Depth.** Native book xác định thứ tự và giá. Một khoản vay cho deficit
  của packet được đặt trước fill đầu. Debit book, các fill theo mức, phí
  và cash commit nguyên tử. Receipt giữ đúng identity của từng fill.
  Lệnh đang đến dùng taker, lệnh đã rest dùng maker theo hàng đợi.
  Quote rời cho GTC thường cần cùng lịch phí hai vai trò, trừ post-only.
- **Exit.** Oracle cho GTC trước fill, partial, cạnh tranh hạn mức,
  cancel và cold restore, cùng IOC/FOK đủ hoặc thiếu capacity trên nhiều
  mức. Chạy regression cũ trên wheel trực tiếp và wheel từ sdist dùng
  cùng ELF. Ghi cleanup và giới hạn nghiệp vụ theo từng claim.

#### HP14 · Điều kiện đối chiếu venue

| Claim và owner | Nguồn đã đối chiếu | Điều kiện đóng |
| --- | --- | --- |
| OKX chọn hedge nội bộ · OMA/OKX | Tài liệu Risk Unit Merge ngày 5/8/2026 mô tả DDH1, DDH2 và basis. Bản EN ghi MR1 cho DDH2, bản ZH ghi MR1 hoặc MR6 chi phối khi có options. Profile mô phỏng đang theo bản EN. Position Builder tính margin của vị thế đã truyền. | Ghép `category=ddh` với fill theo `ordId`, risk unit trước quyết định, phase, eligible instrument/depth theo cutoff và giới hạn lot. Đối chiếu công cụ, phía, khối lượng và thứ tự chọn. |
| ADL toàn sàn · OMA/Binance | API Portfolio Margin trả quantile 0–4 theo vị thế tài khoản đã xác thực. Dữ liệu công khai COIN-M bỏ trade ADL và insurance. Công thức ưu tiên chỉ có thể áp dụng với snapshot đủ số liệu của từng đối tác. | Cần snapshot queue và equity theo cùng cursor, trạng thái Delta Neutral và fund capacity cùng biên nhận allocation. Đối chiếu thứ tự trên cùng contract khi quỹ hết coverage. |
| Surface IV nội bộ · OMA/OKX | Audit WebSocket trên 12 hợp đồng ghép chính xác 0/132 bản ghi giá theo clock. Đối chiếu độ nhạy causal được 108 ca với summary sớm hơn 522–533 ms, 107 ca đạt ngưỡng nghiên cứu và một ca lệch BS delta 0,0011773. | Cần mark price, mark IV, forward, Greeks và version của cùng generation. Chạy lại từng holdout với clock trùng và giữ các sai số. |

[OKX Risk Unit Merge EN](https://www.okx.com/help/portfolio-margin-mode-cross-margin-trading-risk-unit-merge) · [OKX Risk Unit Merge ZH](https://www.okx.com/zh-hans/help/portfolio-margin-mode-cross-margin-trading-risk-unit-merge) · [Lịch sử lệnh DDH](https://www.okx.com/docs-v5/en/#order-book-trading-trade-get-order-history-last-3-months) · [Position Builder](https://www.okx.com/docs-v5/en/#trading-account-rest-api-position-builder-new).

[Binance PM quantile](https://developers.binance.com/en/docs/catalog/advanced-trading-derivatives-trading-portfolio-margin/api/rest-api/trade) · [Dữ liệu COIN-M](https://developers.binance.com/en/docs/catalog/core-trading-derivatives-trading-coin-m-futures/api/rest-api/market-data) · [Insurance fund](https://www.binance.com/en/support/faq/detail/360033525371) · [OKX Option Summary](https://www.okx.com/docs-v5/en/#rest-api-public-data-websocket-option-summary-channel).

#### HP14 · Sửa ba lỗi tái hiện

- **ADL.** Khi một mandate khai đối tác có cap dương, native đối chiếu
  signed position, PnL và equity theo cùng cutoff trước khi áp dụng
  điều kiện eligibility. Mismatch dừng toàn bộ packet trước cả lock
  của insurance fund.
- **Terms mất hiệu lực.** Completion cần credit mất hiệu lực rời
  envelope admission tại cursor. Reserve hiện hữu giữ đúng owner và
  diagnostic vẫn cho thấy nhánh thiếu credit. Fill của chính lệnh đó
  kiểm cash và khoản vay thực theo agenda. Lệnh được tài trợ tiếp tục
  theo hợp đồng matching và margin.
- **Cận sau ứng viên.** Dùng ledger preview của packet để tính lại
  cận phí và realized cash cho các GTC còn mở. Mỗi lệnh dựa trên
  reserve của mình. Cộng phần thiếu theo wallet cùng principal dự
  kiến. Khước từ ứng viên nếu nó làm mức cần vay vượt capacity.
  Ca chốt phải quan sát cả order state, fee, posting, cash và restore.

#### HP14 · Giảm hạn mức, phần dư và giới hạn packet

- **Hạn mức OKX.** Với `financial_okx_working_credit_v1`, khi terms còn
  hiệu lực nhưng cap giảm, native giữ diagnostic của các pending mask
  đã thiếu hạn mức. So cận trước và sau ứng viên tại cùng cursor.
  Lệnh tự tài trợ có thể khớp nếu nó giữ hoặc giảm thiếu hụt ở các
  mask đó. Các mask đủ vốn vẫn phải đủ vốn sau ứng viên. Khoản vay
  thực kiểm hiệu lực, principal và cap tại lúc match. Event `recall`
  khóa draw mới theo trạng thái native và được giữ qua checkpoint.
- **Phần dư GTC.** Khi reserve phần dư làm credit gate thất bại, native
  kiểm lại đúng fill hiện tại cùng khoản vay thực nếu có. Nếu đạt,
  journal ghi fill, phí và giải phóng reserve của lệnh. Client nhận
  `Filled` rồi `Canceled` với `BORROW_CAPACITY_REMAINDER_CANCELED`
  cho số lot còn lại. Maker queue chỉ dùng khối lượng đã khớp và bỏ
  phần bị hủy. Amend giữ ưu tiên trên book dùng lưới maker trong
  kiểm quantity, fee và completion. Amend vào lượt mới dùng lưới
  taker, trừ post-only.
- **Depth.** Mỗi packet có tối đa 64 bút toán tài chính, bao gồm
  release, lãi phát sinh, draw, fill từng mức và reserve mới.
  `DEPTH_PACKET_OPERATION_LIMIT` kết thúc lệnh vượt cận, giải phóng
  reserve của lệnh và giữ depth, phí cùng nợ của packet. Giới hạn
  report và audit là các điều kiện cấu hình riêng.
- **Binance.** Vốn cấp cho takeover còn chịu khả năng chi sau
  principal, interest và payable. Phần thiếu được chuyển qua ADL
  theo phạm vi đã cấp. Open Loss mô phỏng trong working book lấy
  giá trị lớn hơn giữa tổng lỗ không âm từng lệnh và mức giảm
  collateral khi cộng các delta spot còn chờ rồi áp tier. Completion
  dùng posting và fee thực của từng mask. Quy tắc phân bổ Open Loss
  nội bộ của venue vẫn cần bằng chứng cho claim parity.
- **IV lưu trữ.** So sánh IV dùng clock quan sát của partition fit cho
  tenor và giá hợp đồng. Cutoff nhận quyết định tập điểm đủ điều kiện.
  Digest mới ghim cả hai partition, toàn bộ residual, coverage và
  tham chiếu giá. Dùng SHA đã lưu độc lập với
  `expected_iv_comparison_sha256` khi kiểm archive. Receipt cũ thiếu
  provenance cần phát lại từ nguồn đã ghim để kiểm theo định dạng mới.

#### HP14 · Lãi trước draw, phiên bản queue và bằng chứng IOC

- **Lãi và terms OKX.** Trong packet order do native lập, risk nhận
  bút toán lãi đi ngay trước draw cùng wallet và cùng cutoff. Journal
  giữ thứ tự release, accrual, draw và fill khi các bút toán này cần
  thiết. Gia hạn hoặc recall có thể thay terms hết hạn khi khoản vay
  chưa có principal tính lãi. Nếu có principal tính lãi và thiếu rate
  cho khoảng cũ thì cần bằng chứng rate để tiếp tục hạch toán.
  Recall working-credit mô phỏng bắt đầu tại clock khả dụng. Receipt
  giữ clock kinh tế của nguồn, accrual được ghi tới cutoff hiệu lực.
- **Maker và queue.** Cận reserve của GTC đã rest và giữ ưu tiên dùng
  phí maker. Lệnh mới hoặc revision mất ưu tiên vẫn qua kiểm cho lượt
  thanh khoản mới. Queue cấp vị trí mới khi lifecycle xác nhận mất
  ưu tiên dù số lot theo lưới maker giữ nguyên. Phần dư đang working
  sau partial taker được vào lại queue tại giá còn hợp lệ. Receipt
  giữ cùng order ID và revision đã được nhận.
- **IV.** Sau khi kiểm thời điểm nhận, chọn version theo clock quan
  sát và revision. Xung đột ở version được chọn cần xử lý rõ ràng.
  Receipt v3 ghim span clock kinh tế của toàn bộ fit và holdout.
  Parity dùng span này cùng clock của mark và Greeks. Kiểm expiry
  theo clock quan sát của từng dữ kiện. Receipt v2 cần phát lại từ
  partition đã ghim để chứng nhận theo gate v3.
- **IOC Binance.** Trong financial stream, lấy digest của terminal
  report đã giao bằng `binance_ioc_receipt_sha256(maintenance_event_id)`.
  Truyền digest vào `BinancePostIocPositionV1` và bật
  `verify_native_ioc_receipt=True` khi dựng mandate. Capability
  `order_binance_takeover_native_ioc_v1` yêu cầu native đối chiếu đúng
  receipt trước lock và posting. Digest trong mandate lịch sử là
  bằng chứng do caller khai. Các kiểm tra native về clock IOC và vị
  thế vẫn áp dụng cho mandate lịch sử.

#### HP14 · Sửa agenda qua phút và dự phóng lãi

- Agenda BAR1M xét touch của GTC reduce-only thường đã làm việc từ
  phút trước. Child thuộc bracket giữ agenda protection. Touch đã đủ
  điều kiện tại tick hiệu lực chạy trước cancel cùng tick.
- Completion của GTC OKX có draw áp dụng lãi trên dư nợ cũ trước
  khoản draw. Các packet cùng ví và cùng cutoff dùng một bút toán lãi
  trong mỗi nhánh giả định. Journal của draw thực ghi lãi một lần tại
  cutoff của khoản draw. Margin và cash phải đối chiếu với ca accrual
  tường minh cùng cursor.
- Fixing có causal fill cùng timestamp giữ đúng vị thế đã được
  chứng minh ở thứ tự đó dù receipt đến muộn. APF dùng clock khả dụng
  của đủ thành phần return, cùng clock riêng của valuation.
- Black-76 giữ premium ở đuôi phân phối trước khi dựng stress grid.
  APY giữ phần tăng trưởng nhỏ cho đến bước làm tròn theo quantum.
  Các receipt và bút toán đã lưu giữ kết quả theo runtime đã ghim.
