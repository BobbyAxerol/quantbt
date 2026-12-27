# Claude · CL380–539 · 160 vòng nối tiếp qua đêm

Ngày 22/12/2026 UTC. Bobby giao Claude thực hiện, Codex kiểm độc lập và commit theo ID.
Đọc AGENTS.md, [handoff](QUANTBT_CLAUDE_EXECUTION_HANDOFF_VI.md),
[phân công](QUANTBT_CLAUDE_EXECUTION_CL60_CL99_VI.md), [gói đang chạy](QUANTBT_CLAUDE_EXECUTION_CL300_CL379_VI.md),
[guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#cl380-cl539), [plan](implement.md#cl380-cl539),
[validation](../docs/execution_validation.md), [cleanup](../docs/BUILD_TEST_CLEANUP.md).

## Vận hành

- Không ngắt CL300–379. Nhóm nào hết việc độc lập nhận ngay nhóm kế tiếp theo thứ tự
  CL380, CL420, CL460, CL500. Trợ lý rảnh có thể nhận ID chưa ai giữ. Tối đa bốn
  người soạn, một chủ mỗi ID. Claude chịu trách nhiệm kiểm, chạy và seal. Không đợi
  Codex trả lời sau từng ca. Trước mỗi việc đọc REVIEW_OWNER.md và CHANNEL.md
  ở ../ag-coordination-79-85, ACK/START và chỉ nối dòng dưới flock. Nếu đụng
  khóa lấy việc độc lập, giữ nguyên job. Bàn giao sau mỗi ID, tổng hợp mỗi 5,
  nhắc còn 40, 20, 10. Nếu bị gián đoạn, ghi cursor, attempt, đầu việc kế,
  lock và blocker. Khi trở lại kiểm seal trước khi nhận tiếp. Khi hết hàng,
  tổng kết FINAL_CL380_CL539_VI.md trong D, chờ giao mới.
- Từ W = causal-portfolio-clock-438. Chỉ ghi D = .maturin/claude-review-01
  và nối CHANNEL. Giữ D/pins.sha256, core b0da76d4, ELF 078bb6e2, runner.
  Mỗi ID dùng D/tests/test_CL380.py và D/tests/CL380-01.plan.md tương ứng,
  attempt mới 01–99. Dùng `bash upgrade/ag_cases/claude_queue/claude_next.sh CL380 01 probe`
  và D/seal4.py theo handoff. Một worker mỗi lượt, tối đa một probe và một
  quick độc lập đã đo RSS dưới 768 MiB qua Primus kể cả lượt chờ. Tối đa
  1 GiB tăng mỗi lượt, chừa 5 GiB và 100.000 inode sau dự toán. Kiểm lại
  trước từng lượt. Chỉ dọn scratch riêng đã kiểm hết dùng. Không sửa source,
  Git, cài đặt, host, dữ liệu, job người khác. Offline synthetic, không CI,
  live, push hay release. Khi pin sai dừng chạy phần bị ảnh hưởng và báo ngay.
- Mỗi hàng là một câu hỏi riêng. Đọc test cũ, ghi delta và route public, symbol,
  owner, cutoff, tick/lot, đơn vị, cấu hình. Trùng toàn bộ thì COVERED với hash cũ.
  Với mỗi hàng khả thi phải có cặp phản chứng chỉ đổi một yếu tố, đối chứng âm
  và kiểm trạng thái trung gian. Tính độc lập depth còn lại, fill/giá, reserve,
  fee, cash, vị thế, NAV và lý do từ chối khi áp dụng. Chèn checkpoint ngay giữa
  hai event nhạy nhất nếu hỗ trợ. Luôn so prefix sau thay dữ liệu tương lai.
  Đi qua direct và rebuilt, JUnit, exit, import, ELF, hash input và trace từng
  request, cleanup. Nêu pytest, request phân biệt, cặp đối chứng và giới hạn.
  Thiếu capability ghi PARTIAL, guard và đường kiểm thay thế. Tách fixture lỗi
  với runtime lỗi. Không thay oracle cho khớp kết quả. Tách các ca ghim hành vi
  khỏi PASS kinh tế. Với sai lệch gửi ID, minimal witness, tác động tài khoản,
  nguyên nhân dự kiến và test cần chạy lại. Không tự đóng finding cũ.

## Cách chọn đối chứng

1. **K** dùng [OKX API v5](https://www.okx.com/docs-v5/en/) mục Place order,
   Amend order, STP hay Algo trading đúng sản phẩm và chế độ. Ghi ngày đối chiếu,
   tên mục, trường và profile. STP theo master và lệnh taker. Mặc định cancel_maker.
   Với cancel_taker có thể khớp bên ngoài ưu tiên trước rồi hủy dư, FOK phải
   nguyên tử. cancel_both với FOK là tổ hợp bị từ chối. Không gán alpha ID thành
   master. Nếu không có sách nội bộ hay không biết thứ tự queue, tách giả định
   QuantBT và trường hợp ngoài khả năng kết luận. Không suy quy tắc sàn từ OHLC.
2. **N** chạy đối chứng NautilusTrader trên tape tổng hợp khi cùng semantics.
   Ghim phiên bản cài thực (kiểm ban đầu 1.230.0), cấu hình, book type, precision,
   latency, aggressor, queue, trigger, bar order và liquidity_consumption nếu có.
   Đọc [matching](https://nautilustrader.io/docs/latest/concepts/backtesting/fill-prices-and-matching/)
   và [bar](https://nautilustrader.io/docs/latest/concepts/backtesting/bar-execution/)
   qua tài liệu đã lưu và đối chiếu source cài đặt. Tài liệu latest có thể khác.
   Ghi rõ ca nào thực chạy. Khi semantics khác, ghi divergence từng event. Kiểm
   riêng depth sau FOK thất bại. Không lấy giá giả lập làm quan sát của sàn.
3. **D** tính tay theo integer lot/tick và Decimal hoặc Fraction, thứ tự sự kiện
   tách economic, arrival, posting, receipt. Đây là chuẩn cho tiền và bảo toàn
   thanh khoản. Mọi hàng K/N cũng cần D. Mẫu bar không chứng minh đường giá.
   Không tự tạo nguồn venue. Khi thiếu nguồn ghi giới hạn, chạy phần độc lập.

## Ma trận

### CL380–419 · Matching, STP và độ sâu

| ID | Chuẩn | Phép kiểm mới |
|---|---|---|
| CL380 | K | Taker gặp maker cùng master sau mức ngoài tốt hơn, đủ toàn bộ trước maker. |
| CL381 | K | Taker gặp maker cùng master sau mức ngoài tốt hơn, thiếu một lot trước maker. |
| CL382 | K | Taker gặp maker cùng master sau mức ngoài tốt hơn, FOK gặp maker. |
| CL383 | K | Taker gặp maker cùng master sau mức ngoài tốt hơn, đổi subaccount giữ master. |
| CL384 | K | Đổi chế độ STP khi còn hai maker nội, cancel_maker chạm nối tiếp. |
| CL385 | K | Đổi chế độ STP khi còn hai maker nội, cancel_taker sau partial. |
| CL386 | K | Đổi chế độ STP khi còn hai maker nội, cancel_both với IOC. |
| CL387 | K | Đổi chế độ STP khi còn hai maker nội, cancel_both với FOK. |
| CL388 | N | FOK quét ba mức rồi đến IOC đối chứng, thiếu một lot ở mức cuối. |
| CL389 | N | FOK quét ba mức rồi đến IOC đối chứng, mức cuối ngoài limit một tick. |
| CL390 | N | FOK quét ba mức rồi đến IOC đối chứng, hai mức trước đã bị dùng. |
| CL391 | N | FOK quét ba mức rồi đến IOC đối chứng, depth được làm mới một phía. |
| CL392 | N | Vòng đời thanh khoản L2 cùng giá, delta không thay size. |
| CL393 | N | Vòng đời thanh khoản L2 cùng giá, xóa và thêm lại cùng size. |
| CL394 | N | Vòng đời thanh khoản L2 cùng giá, giảm size sau partial. |
| CL395 | N | Vòng đời thanh khoản L2 cùng giá, snapshot mới sau rớt sequence. |
| CL396 | K | Post-only khi lệnh đến muộn, spread khép trong lúc truyền. |
| CL397 | K | Post-only khi lệnh đến muộn, giá vừa lùi một tick. |
| CL398 | K | Post-only khi lệnh đến muộn, own maker đứng trước BBO ngoài. |
| CL399 | K | Post-only khi lệnh đến muộn, amend chéo khi chưa có ACK. |
| CL400 | N | Ưu tiên hàng đợi tại một mức, giảm size đầu hàng. |
| CL401 | N | Ưu tiên hàng đợi tại một mức, tăng size cuối hàng. |
| CL402 | N | Ưu tiên hàng đợi tại một mức, đổi giá đi rồi quay lại. |
| CL403 | N | Ưu tiên hàng đợi tại một mức, trade không rõ aggressor. |
| CL404 | K | Amend chồng hủy và fill, newSz bằng lũy kế đã fill. |
| CL405 | K | Amend chồng hủy và fill, newSz nhỏ hơn lũy kế. |
| CL406 | K | Amend chồng hủy và fill, amend lỗi giữ lệnh gốc. |
| CL407 | K | Amend chồng hủy và fill, amend lỗi có cxlOnFail. |
| CL408 | D | Giới hạn giá và phí trên nhiều mức, đảo phía với tick 0.05. |
| CL409 | D | Giới hạn giá và phí trên nhiều mức, notional thiếu một đơn vị. |
| CL410 | D | Giới hạn giá và phí trên nhiều mức, taker thành maker cho phần dư. |
| CL411 | D | Giới hạn giá và phí trên nhiều mức, chia fee trên ba fill lẻ. |
| CL412 | N | Loại bỏ quote trễ ở mốc đóng cửa, bid tới sau ask của thế hệ mới. |
| CL413 | N | Loại bỏ quote trễ ở mốc đóng cửa, mất một phía khi đang quét. |
| CL414 | N | Loại bỏ quote trễ ở mốc đóng cửa, trade đến muộn sau cancel. |
| CL415 | N | Loại bỏ quote trễ ở mốc đóng cửa, halt rồi mở lại với gap. |
| CL416 | K | Lệnh giảm vị thế cạnh tranh nhau, hai IOC tổng vượt vị thế. |
| CL417 | K | Lệnh giảm vị thế cạnh tranh nhau, reduce GTC trước đảo chiều. |
| CL418 | K | Lệnh giảm vị thế cạnh tranh nhau, reduce sau partial liquidation. |
| CL419 | K | Lệnh giảm vị thế cạnh tranh nhau, hedge side sai trong cùng account. |

### CL420–459 · Intrabar, bracket, trailing

| ID | Chuẩn | Phép kiểm mới |
|---|---|---|
| CL420 | N | So V4/V5 và event theo tape có entry limit, quay đầu trước High. |
| CL421 | N | So V4/V5 và event theo tape có entry limit, quay đầu trước Low. |
| CL422 | N | So V4/V5 và event theo tape có entry limit, entry lần chạm thứ hai. |
| CL423 | N | So V4/V5 và event theo tape có entry limit, gap nhảy qua cả entry và SL. |
| CL424 | K | Điều kiện theo Last, Mark, Index, chỉ Mark chạm. |
| CL425 | K | Điều kiện theo Last, Mark, Index, Index tới trễ. |
| CL426 | K | Điều kiện theo Last, Mark, Index, Last chạm khi Mark stale. |
| CL427 | K | Điều kiện theo Last, Mark, Index, ba nguồn ngược chiều cùng giờ. |
| CL428 | N | Stop-limit qua gap hai phía, trigger tại Open ngoài limit. |
| CL429 | N | Stop-limit qua gap hai phía, quay về limit cùng phút. |
| CL430 | N | Stop-limit qua gap hai phía, không quay về đến expiry. |
| CL431 | N | Stop-limit qua gap hai phía, quote chỉ khớp một phần. |
| CL432 | D | Trailing theo bước giá lẻ, kích hoạt và đỉnh trùng tick. |
| CL433 | D | Trailing theo bước giá lẻ, lùi vừa thiếu một tick. |
| CL434 | D | Trailing theo bước giá lẻ, thay callback ngay sau đỉnh. |
| CL435 | D | Trailing theo bước giá lẻ, gap qua stop trước đỉnh mới. |
| CL436 | K | Bảo vệ sau fill từng phần, parent còn dư khi TP chạm. |
| CL437 | K | Bảo vệ sau fill từng phần, parent hủy sau partial. |
| CL438 | K | Bảo vệ sau fill từng phần, ACK con đến sau close. |
| CL439 | K | Bảo vệ sau fill từng phần, reject một child sau fill cuối. |
| CL440 | D | OCO phân bổ nhiều tầng, TP1 partial rồi SL. |
| CL441 | D | OCO phân bổ nhiều tầng, hai TP cùng mức. |
| CL442 | D | OCO phân bổ nhiều tầng, giảm tay giữa TP1 và TP2. |
| CL443 | D | OCO phân bổ nhiều tầng, hủy một thành viên rồi sửa nhóm. |
| CL444 | N | Mất trật tự quan sát trong BAR1M, hai trade cùng ns khác sequence. |
| CL445 | N | Mất trật tự quan sát trong BAR1M, hai cực trị trùng giá entry. |
| CL446 | N | Mất trật tự quan sát trong BAR1M, chạm ngay trước seal. |
| CL447 | N | Mất trật tự quan sát trong BAR1M, receipt trễ qua hai seal. |
| CL448 | D | So bar tổng hợp và phút, mất phút chứa SL. |
| CL449 | D | So bar tổng hợp và phút, phút volume zero tại TP. |
| CL450 | D | So bar tổng hợp và phút, nến phẳng sau gap. |
| CL451 | D | So bar tổng hợp và phút, đổi râu trước lệnh mà giữ suffix. |
| CL452 | K | Lệnh algo sau reconnect, trùng trigger nhưng ACK mới. |
| CL453 | K | Lệnh algo sau reconnect, cancel đang bay qua trigger. |
| CL454 | K | Lệnh algo sau reconnect, amend chưa hiệu lực khi gap. |
| CL455 | K | Lệnh algo sau reconnect, đổi client ID cùng algo ID. |
| CL456 | D | Thanh lý với bảo vệ đang chờ, Open reduce trước Low. |
| CL457 | D | Thanh lý với bảo vệ đang chờ, breach trước TP một event. |
| CL458 | D | Thanh lý với bảo vệ đang chờ, IOC thiếu depth rồi SL. |
| CL459 | D | Thanh lý với bảo vệ đang chờ, hết hạn mandate đúng seal. |

### CL460–499 · Tiền, funding, margin

| ID | Chuẩn | Phép kiểm mới |
|---|---|---|
| CL460 | D | Phí và hoàn phí theo lot, rebate lớn hơn fee còn nợ. |
| CL461 | D | Phí và hoàn phí theo lot, phí bằng tài sản nhận. |
| CL462 | D | Phí và hoàn phí theo lot, đổi tier sau partial. |
| CL463 | D | Phí và hoàn phí theo lot, FX lệch một tick so với lot cuối. |
| CL464 | K | Funding hợp đồng linear, fixing trước reversal cùng ns. |
| CL465 | K | Funding hợp đồng linear, fixing sau reduce partial. |
| CL466 | K | Funding hợp đồng linear, payment tới sau khi đã flat. |
| CL467 | K | Funding hợp đồng linear, sửa rate sau reconnect. |
| CL468 | D | Funding inverse và tiền thế chấp, đổi denominator tại fixing. |
| CL469 | D | Funding inverse và tiền thế chấp, rounding theo coin nhỏ nhất. |
| CL470 | D | Funding inverse và tiền thế chấp, ví coin thiếu một đơn vị. |
| CL471 | D | Funding inverse và tiền thế chấp, hai bill trái chiều qua restore. |
| CL472 | D | Reserve và quyền dùng tiền, hai FOK cùng ví chỉ đủ một. |
| CL473 | D | Reserve và quyền dùng tiền, amend nhả hold trước reject. |
| CL474 | D | Reserve và quyền dùng tiền, post-only bị từ chối sau hold. |
| CL475 | D | Reserve và quyền dùng tiền, cancel trễ sau expiry. |
| CL476 | D | Biên IM và MM sau phí, equity bằng MM. |
| CL477 | D | Biên IM và MM sau phí, vượt MM một đơn vị nhưng thiếu IM. |
| CL478 | D | Biên IM và MM sau phí, rebate đến sau admission. |
| CL479 | D | Biên IM và MM sau phí, NAV âm vẫn cần giảm vị thế. |
| CL480 | K | Hedge cùng instrument, long và short giá vốn khác nhau. |
| CL481 | K | Hedge cùng instrument, đóng short khi long treo reduce. |
| CL482 | K | Hedge cùng instrument, funding net zero nhưng gross dương. |
| CL483 | K | Hedge cùng instrument, liquidate một side sau fee. |
| CL484 | D | Cross pool nhiều settlement, FX chạm TTL lúc breach. |
| CL485 | D | Cross pool nhiều settlement, haircut đổi giữa hai IOC. |
| CL486 | D | Cross pool nhiều settlement, ví collateral thứ ba hết giá. |
| CL487 | D | Cross pool nhiều settlement, hai mandate tranh cùng mức depth. |
| CL488 | D | Thứ tự thanh lý trì hoãn, giá hồi trước arrival. |
| CL489 | D | Thứ tự thanh lý trì hoãn, fee làm breach lần hai. |
| CL490 | D | Thứ tự thanh lý trì hoãn, depth cạn qua hai lần thử. |
| CL491 | D | Thứ tự thanh lý trì hoãn, vẫn nợ sau khi đóng hết. |
| CL492 | K | Vay và lãi trên margin, credit hết hạn đúng fill. |
| CL493 | K | Vay và lãi trên margin, thay giá vốn khi GTC chờ. |
| CL494 | K | Vay và lãi trên margin, forced repayment khi UPL đổi dấu. |
| CL495 | K | Vay và lãi trên margin, vay do phí phát sinh sau settlement. |
| CL496 | D | Stress portfolio theo dữ kiện khai báo, shock FX và mark ngược nhau. |
| CL497 | D | Stress portfolio theo dữ kiện khai báo, option hết hạn giữa hai kịch bản. |
| CL498 | D | Stress portfolio theo dữ kiện khai báo, offset lệnh pending mất sau cancel. |
| CL499 | D | Stress portfolio theo dữ kiện khai báo, thay IV chỉ sau cutoff. |

### CL500–539 · Shared account, endpoint và báo cáo

| ID | Chuẩn | Phép kiểm mới |
|---|---|---|
| CL500 | D | Chia inventory giữa alpha cùng mã, một alpha rút khi partial. |
| CL501 | D | Chia inventory giữa alpha cùng mã, hai owner gửi reduce vượt quyền. |
| CL502 | D | Chia inventory giữa alpha cùng mã, phí lẻ khi chia 1:2:3. |
| CL503 | D | Chia inventory giữa alpha cùng mã, funding sửa sau chuyển quyền. |
| CL504 | N | Basket nhiều chân so execution từng chân, một chân FOK thiếu một lot. |
| CL505 | N | Basket nhiều chân so execution từng chân, đổi multiplier riêng chân B. |
| CL506 | N | Basket nhiều chân so execution từng chân, chân cuối trễ sau cancel. |
| CL507 | N | Basket nhiều chân so execution từng chân, chân đầu có rebate bằng base. |
| CL508 | D | Atomic triangle và rollback, phí làm hụt lot chân hai. |
| CL509 | D | Atomic triangle và rollback, chân ba stale đúng cutoff. |
| CL510 | D | Atomic triangle và rollback, depth dùng chung với lệnh ngoài. |
| CL511 | D | Atomic triangle và rollback, khôi phục sau hai lần thử thất bại. |
| CL512 | D | Portfolio direct và prepared, universe đảo cùng tie. |
| CL513 | D | Portfolio direct và prepared, cache trùng hai đầu khác lịch giữa. |
| CL514 | D | Portfolio direct và prepared, bar thiếu tại rebalance. |
| CL515 | D | Portfolio direct và prepared, đóng mã bị rút khỏi universe. |
| CL516 | D | Stat-arb, basis và lịch kỳ hạn, funding khiến một chân thiếu vốn. |
| CL517 | D | Stat-arb, basis và lịch kỳ hạn, đổi multiplier sau roll. |
| CL518 | D | Stat-arb, basis và lịch kỳ hạn, một chân ngừng giao dịch. |
| CL519 | D | Stat-arb, basis và lịch kỳ hạn, tín hiệu flat sau NAV âm. |
| CL520 | D | Win rate theo giao dịch đã đóng, reversal qua zero có phí. |
| CL521 | D | Win rate theo giao dịch đã đóng, hai lần hòa và một lệnh mở. |
| CL522 | D | Win rate theo giao dịch đã đóng, funding correction đổi thắng thành hòa. |
| CL523 | D | Win rate theo giao dịch đã đóng, rebate làm đổi dấu lỗ một đơn vị. |
| CL524 | D | Ledger, APF và RI theo receipt, NAV mở tới sau exposure. |
| CL525 | D | Ledger, APF và RI theo receipt, mark thiếu rồi backfill. |
| CL526 | D | Ledger, APF và RI theo receipt, phí FX sửa sau close. |
| CL527 | D | Ledger, APF và RI theo receipt, hai mã trùng trade ID khác side. |
| CL528 | D | WFO và snapshot huấn luyện, revision con tới trước cha. |
| CL529 | D | WFO và snapshot huấn luyện, event nằm đúng mép fold. |
| CL530 | D | WFO và snapshot huấn luyện, thay tương lai sau embargo. |
| CL531 | D | WFO và snapshot huấn luyện, cùng seed nhưng thay lịch availability. |
| CL532 | D | Replay và archive sau mất kết nối, mất ACK rồi nhận fill trùng. |
| CL533 | D | Replay và archive sau mất kết nối, funding cùng ID ở hai ví. |
| CL534 | D | Replay và archive sau mất kết nối, checkpoint trước posting cuối. |
| CL535 | D | Replay và archive sau mất kết nối, report trễ sau kết thúc phiên. |
| CL536 | D | Kiểm xuyên endpoint và provenance, scalar một mã so portfolio. |
| CL537 | D | Kiểm xuyên endpoint và provenance, V4 so V5 với amend trước Open. |
| CL538 | D | Kiểm xuyên endpoint và provenance, BAR1M so tick có path biết trước. |
| CL539 | D | Kiểm xuyên endpoint và provenance, event so fill replay cùng fee và funding. |
