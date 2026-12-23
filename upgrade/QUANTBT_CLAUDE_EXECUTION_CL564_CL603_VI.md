# CL564–603 · 40 vòng độc lập và kiểm lại từng phần

Bobby duyệt ngày 23/12/2026 UTC. Đọc AGENTS.md, [handoff](QUANTBT_CLAUDE_EXECUTION_HANDOFF_VI.md),
[nhóm](QUANTBT_CLAUDE_EXECUTION_CL60_CL99_VI.md), [oracle và cách chạy](QUANTBT_CLAUDE_EXECUTION_CL380_CL539_VI.md),
[kết quả trước](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#cl563-intake),
[plan](implement.md#cl564-cl603), [guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#cl564-cl603)
và [cleanup](../docs/BUILD_TEST_CLEANUP.md). Đối chiếu bảng các vòng
trước khi thiết kế. Mã F trong bảng là nhóm nghiên cứu, chưa khẳng định
mọi hàng đều có cùng lỗi. Phát hiện khác phải có witness riêng.

## Vận hành và nghiệm thu

- Từ W causal-portfolio-clock-438, trước từng lượt đọc ../ag-coordination-79-85/REVIEW_OWNER.md
  và CHANNEL.md. ACK kèm SHA phiếu rồi START. Chỉ nối CHANNEL dưới flock.
  Bốn nhóm soạn tối đa, bắt đầu 564, 574, 584, 594. Mỗi ID một chủ. Tự nhận
  tiếp khi đã seal, bàn giao ngay từng ID và tóm tắt mỗi năm. Nhắc còn 10 và 5.
  Cuối gói ghi D/FINAL_CL564_CL603_VI.md rồi WAITING nếu chưa có phiếu kế.
- D=.maturin/claude-review-01 là nơi duy nhất ghi ngoài kênh. Dùng
  D/tests/test_CL564.py, D/tests/CL564-01.plan.md và
  `bash upgrade/ag_cases/claude_queue/claude_next.sh CL564 01 probe`
  theo ID và attempt mới. Dùng D/seal4.py như CL540–563. Giữ D/pins.sha256,
  core b0da76d4 và ELF 078bb6e2. Đây là pin cũ để tìm phản ví dụ.
  Không đổi pin, source, Git, cấu hình, dữ liệu, job, CI hay phát hành.
  Codex giữ riêng ứng viên 0cf36d2 cho F14. Chỉ chạy lại khi có phiếu
  FIXED_LOCAL riêng. Một probe và tối đa một quick độc lập đã đo dư
  dưới 768 MiB qua Primus, tính cả job chờ. Không dùng main hoặc check.
  Một worker mỗi lượt, tăng tối đa 1 GiB, chừa 5 GiB và 100.000 inode.
  Kiểm free và inode trước, chỉ dọn scratch riêng hết dùng và ghi receipt.
- Ghi delta so với ID gần nhất. Một thay đổi mỗi cặp, đối chứng âm, điểm
  giữa trước và sau clock nhạy, prefix khi thay tương lai và restore nếu
  hỗ trợ. Tính riêng theo lot, tick và Decimal, so fill, depth còn,
  tiền giữ, phí, cash, PnL, NAV, lý do, owner và receipt khi áp dụng.
  Đối chiếu OKX theo đúng profile và mục tài liệu. Nautilus phải có cấu hình,
  phiên bản và cùng semantics. Không dùng hai đường OHLC làm biên PnL.
- Mỗi vai trò có origin, ELF, exit, JUnit, trace theo test ID, request hash,
  input, report và cleanup. Gửi CHANNEL cùng mẫu CL540, manifest=16 ký tự
  và đường dẫn report.md. Giữ ca sai đỏ. Lỗi fixture tạo attempt mới.
  Ghi rõ ô chưa có hợp đồng, PARTIAL nếu thiếu capability, COVERED kèm
  hash nếu trùng. Không tính hai vai trò, lượt lặp hay một test chấp nhận
  cả hai kết quả thành nhiều bằng chứng đúng. Codex kiểm lại hash, JUnit,
  trace và ca âm, chạy lại phản ví dụ, quyết định phạm vi và commit từng ID.

| ID | Nhóm | Tình huống và phép đối chứng |
|---|---|---|
| CL564 | F18 | Hai ví cùng pool và cùng mã. Treo giảm dư một lot ở ví A, đóng ở B. Đối chứng thay duy nhất account, tách collateral chung khỏi quyền lot. |
| CL565 | F18 | Lệnh treo bị cắt về 0 trước lần nhận mã khác. Kiểm giữ nguyên mask của gói kế, đối chứng không có lệnh treo. Nếu không tạo được bằng route public ghi guard. |
| CL566 | F18 | Hai reduce quá cỡ ở hai khóa rời và lệnh thứ ba hợp lệ. Đảo thứ tự hai khóa, so với một khóa có hai lệnh và cùng tổng. |
| CL567 | F18 | Đo completion headroom và reserve khi TP đơn treo đúng cỡ hoặc dư một lot, trước mọi khớp. Kiểm cả lý do khi không có snapshot. |
| CL568 | F18 | Một lệnh tăng ở cùng side với reduce quá cỡ. Khớp tăng trước rồi giảm và đảo thứ tự. Không cho phép suy độc lập khi số lot thực có thể đổi. |
| CL569 | F18 | Sát ngưỡng IM, so lượng reduce bị cắt với lệnh đúng cỡ và phí tối thiểu nhiều mức. Một quantum chênh phải dẫn về đúng nguyên nhân. |
| CL570 | F18 | Đủ tám commitment rồi thêm thứ chín khi có reduce bị cắt. Kiểm slot logic riêng với số packet và thứ tự từ chối. |
| CL571 | F18 | Đến lần xét maintenance khi có TP quá cỡ ở mã khác. Đo trạng thái trước mandate, sau IOC và sau restore, tách guard chặn từ đầu. |
| CL572 | F18 | Cùng mã nhưng khác side, partial trên lệnh thường đang treo trước khi treo reduce dư. Kiểm giữ phần dư và phí đã thu nếu lần khớp sau bị bác. |
| CL573 | F18 | Hai mã spot dùng chung base so với hai linear khác khóa. Ghi rõ guard spot khi không hỗ trợ, không mượn quy tắc hedge cho ví dùng chung. |
| CL574 | F14 | GTD đối ứng hết hạn ở arrival −1, 0, +1 ns khi send đã qua. Tách expire khỏi cancel có ACK muộn, đối chiếu hold. |
| CL575 | F14 | Hai maker cùng giá ở hai nhóm. Một maker hết bằng print ngay trước arrival, đổi thứ tự vào hàng. Kiểm quyền chặn của maker còn lại. |
| CL576 | F14 | Amend tăng cỡ bên cạnh maker mới xuất hiện rồi gửi retry giảm cùng giá. Nếu lần trước bị bác thì kiểm revision, sequence và khả năng nhận retry. |
| CL577 | F14 | GTC khớp một phần qua nhiều mức, post-only tới sau nhìn thấy đúng phần còn lại. Kiểm phí và lượng ngoại còn khả dụng cho lệnh thứ ba. |
| CL578 | F14 | Hủy rồi đặt lại ở cùng giá giữa send và arrival. Ghi ID maker thực và thời điểm release, kiểm biến thể chỉ delay receipt. |
| CL579 | F14 | Hai amend của maker đối ứng, đổi giá ra xa rồi quay lại cạnh post-only. Cắt checkpoint giữa hai revision, kiểm rejection không làm rò giá. |
| CL580 | F14 | Post-only từ callback sau report so với tape có cùng arrival và sổ. So quyền chặn, hold và vị trí hàng khi đồng hồ cho phép. |
| CL581 | F14 | Ba lệnh cùng ns gồm FOK thiếu một lot, maker khác nhóm và post-only. Đối chiếu depth rollback và ai còn treo, tách venue khỏi mô hình nhóm. |
| CL582 | F16 | Lệnh SELL giảm cỡ khi đã partial, notional của phần dư tại giá sửa bằng min ±1 quantum. So phí reserve trước và sau reject. |
| CL583 | F16 | Hai SELL có cùng notional nhưng tick và lot scale nghịch nhau. Đối chiếu với FOK khi chỉ mức giá thứ hai vượt minimum, giữ cận phí. |
| CL584 | F17 | BAR1M, stop chạm sau entry ở đỉnh shared waypoint rồi quay đầu qua stop lần hai. Kiểm retry budget mỗi lần đi qua, không dùng lại một điểm. |
| CL585 | F17 | Trigger vào phút cuối trước nghỉ lịch, ACK sang phút đầu sau gap. Không tạo touch trong khoảng trống, đo first eligible match. |
| CL586 | F17 | Trailing cùng lúc cập nhật đỉnh và thay size phần còn lại sau partial. So đường tick với BAR1M chỉ trên đường đơn điệu tương đương. |
| CL587 | F17 | Hai alpha cùng mã khác bracket, một nhánh tự bác vì grid. Kiểm OCO không hủy sibling thuộc alpha khác và giữ queue của lệnh thường. |
| CL588 | F17 | Ngưỡng reject động do thiếu một lot so với thiếu một quantum phí. Đổi riêng depth ở lần thăm sau, không mượn depth đã qua. |
| CL589 | F17 | Chốt cancel có hiệu lực cùng ns với activation con sau partial. Dịch cancel ±1 ns, kiểm lượng được bảo vệ và release sau terminal. |
| CL590 | F17 | Đường OHLC và OLHC cùng nến nhưng có quay đầu giữa hai cực trị. Dùng tick và Nautilus khi cùng rule, ghi đường nào có bằng chứng, tránh suy biên PnL. |
| CL591 | F17 | V4/V5 hai OCO khác chủ dùng cùng tên nhóm rồi thay lệnh khi giá gap qua cả hai. Đối chiếu Python và Rust trong giao được hỗ trợ. |
| CL592 | F17 | Cùng giá Open quyết định liquidation và stop. Chỉ thay đuôi nến sau clock xử lý, kiểm giá khớp, phí và lần tiếp theo. |
| CL593 | F17 | Mất kết nối giữa seal và receipt terminal, thử đọc hai lần rồi restore. Không phát sinh lệnh con hoặc bút toán mới sau lỗi. |
| CL594 | F13 | Replay bị lặp event ở trước và sau funding khác ID. So phí, cash, mẫu số win rate với đối chứng fill mới thật cùng giá. |
| CL595 | F13 | Cùng số source event ở hai account và hai mã. Kiểm namespace được công bố, tránh bỏ fill hợp lệ do khử trùng toàn cục. |
| CL596 | F13 | Reversal có maker rebate và phí đóng làm phần cũ hòa đúng một quantum. Đảo trang trước và sau reversal, đối chiếu episode và NAV. |
| CL597 | F13 | Lặp event ở đoạn không có fill, kẹp giữa hai lần đóng từng phần. Đọc lazy và materialized, đo vị trí từ chối đầu tiên. |
| CL598 | F13 | Lặp source event khi chuyển V1 sang V2 bằng route hỗ trợ. So duplicate byte-identical với xung đột fee currency, giữ nguyên trạng thái trước lỗi. |
| CL599 | F15 | Transfer ở wake có hai loại report, same timestamp khác ordinal. Tách nguồn Decision thật khỏi event gây wake và kiểm mapping ngược. |
| CL600 | F15 | Transfer từng phần khi bill có hai correction trái dấu. Thay duy nhất thời điểm nhận sau transfer, đối chiếu chủ tại fixing và residual. |
| CL601 | F15 | Một alpha chuyển hết, nhận lại sau receipt kế, rồi đóng. Kiểm cost basis, phí, realized và tổng phân bổ sau từng bước. |
| CL602 | F15 | Restore sau từng lần nhận trên hai instrument có wake chồng nhau. Đảo thứ tự trình bày input nhưng giữ clock, đối chiếu attribution và audit. |
| CL603 | F15 | Readback trước và sau reconnect bằng archive nếu có. Đối chứng sai actor hoặc ordinal trên bản sao dữ kiện, giữ fail-closed mà không thay dữ liệu gốc. |
