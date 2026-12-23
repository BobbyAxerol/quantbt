# CL644–683 · Quyền thực thi, bảo vệ vị thế và lịch sử giao dịch

Bobby duyệt 23/12/2026 UTC. Đọc AGENTS.md, [kế hoạch](implement.md#cl644-cl683),
[guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#cl644-cl683),
[nghiệm thu vòng trước](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#cl604-cl643),
[handoff](QUANTBT_CLAUDE_EXECUTION_HANDOFF_VI.md),
[quy trình](QUANTBT_CLAUDE_EXECUTION_CL604_CL643_VI.md) và
[cleanup](../docs/BUILD_TEST_CLEANUP.md).

Claude nhận qua REVIEW_OWNER.md và CHANNEL.md dưới flock như CL604–643.
ACK SHA phiếu và START. Áp dụng quy trình kiểm, oracle, cleanup, launcher
và seal4.py của phiếu trước, thay số ID và tên FINAL_CL644_CL683_VI.md.
Bốn nhóm soạn độc lập, một probe và tối đa một quick đã đo dưới 768 MiB
qua Primus, mỗi lượt một worker, tăng tối đa 1 GiB, chừa 5 GiB và 100.000 inode.
Giữ core b0da76d4, ELF 078bb6e2 trên hai vai trò và D/pins.sha256. Chỉ
ghi D và nối CHANNEL. Không sửa source, Git, cấu hình, job, CI hay phát hành.
Codex tiếp nhận từng ID và kiểm bản sửa riêng. Bàn giao từng ID, nhắc
khi còn 10 và 5. Kết thúc ghi FINAL, WAITING. Không giả định có lượt kế.
Giữ nguyên mọi file đã niêm, đính chính bằng tệp ngoài thư mục receipt.
Tối đa 100 ca mỗi ID mỗi vai. Tách ô quan sát, fixture hỏng, guard công bố,
sai hợp đồng và lỗi thực. Chỉ chấm khi có oracle độc lập, đọc clock giữa
các bước. Mỗi ID nêu phần khác vòng trước. Thiếu route ghi PARTIAL.

Mỗi nhóm nhận 10 ID khi đã giao xong nhóm cũ. Tối đa bốn nhóm soạn
tính chung cả hai phiếu. Nếu chia lại, ghi người giữ ID trước START.
Dùng [quy trình niêm](QUANTBT_CLAUDE_EXECUTION_CL564_CL603_VI.md).
Ghi profile, nguồn và ngày nếu viện dẫn OKX hoặc Binance. Nautilus chỉ
đối chiếu hợp đồng tương đồng. Thiếu depth thật thì ghi rõ giả định.
Tại mỗi cutoff, tách số lệnh vào còn treo, lượng bảo vệ ảo, lượng đã cam kết
và lệnh thoát thật. Giữ ID và ordinal cả lúc phát lẫn lúc nhận. Đối chiếu
tổng vị thế, tiền, phí và reserve với sổ tính riêng. Bàn giao sớm ca đỏ nhỏ
nhất và đối chứng thay đúng một biến. Đối chiếu phiếu trước để tránh lặp.

| ID | Nhóm | Tình huống và đối chứng |
|---|---|---|
| CL644 | F17 | BAR1M, entry đã hết, stop chỉ khớp một lot rồi mất depth. Kiểm exit thật, phần ảo và trạng thái ở hai receipt. |
| CL645 | F17 | Target đã commit, stop tới trước receipt target. Tách lot đã khóa, còn rảnh và chống bán hai lần. |
| CL646 | F17 | Hai stop cùng mức, depth đủ một. Dịch riêng thời điểm kích hoạt một tick thời gian, kiểm owner và phí. |
| CL647 | F17 | Phần dư OCO nhỏ hơn minimum sau hai giá khớp. So hủy sibling với resize khi có quyền. |
| CL648 | F17 | Trailing short chạm đáy trước khi kích hoạt. Thay đáy cũ, giữ nguyên đường sau khi kích hoạt. |
| CL649 | F17 | Gap mở xuyên cả stop và limit của stop-limit. Đối chiếu có và không có lần hồi về limit. |
| CL650 | F17 | Chỉ có target bị bác, stop chưa chạm qua hai lần seal. Kiểm virtual lot khi không còn entry treo. |
| CL651 | F17 | Bổ sung depth cùng giá sau phần khớp đầu. So snapshot mới và report cũ gửi lại, không tái dùng depth. |
| CL652 | F17 | Hủy parent khi child IOC đang chờ phản hồi. Cắt checkpoint ở cả hai thứ tự nhận. |
| CL653 | F17 | Stop bị bác rồi mở phiên kế với cùng client tag. Không mang khóa retry của thế hệ cũ sang. |
| CL654 | F15 | Wake theo lịch do report, decision_id là nguồn, event_id là sự kiện điều phối. So cùng ID và khác ID. |
| CL655 | F15 | Hai wake cùng ns. Đổi riêng dispatch ordinal trên bản sao, đối chiếu bằng clock độc lập. |
| CL656 | F15 | Hai report cùng actor, cùng mã. Ghép nhầm ID nguồn vào decision đúng trên bản sao, giữ tiền cuối. |
| CL657 | F15 | Funding fixing nằm giữa hai lần nhượng lot đối ứng, net cuối bằng zero. Đối soát entitlement từng chủ. |
| CL658 | F15 | Chuyển A sang B rồi B sang C ở hai callback, người giữa không giữ cuối kỳ. Cắt trước lần hai. |
| CL659 | F15 | Report tự đánh thức và slot định kỳ cùng ns. Bỏ riêng slot, so số lượt transfer theo callback thật. |
| CL660 | F15 | Hai mã có cùng số lô, đổi instrument của transfer trên bản sao. Kiểm không lấy inventory mã kia. |
| CL661 | F15 | Correction dương, âm khôi phục bill gốc sau chuyển quyền. Kiểm sai số lot tối thiểu từng chủ. |
| CL662 | F15 | Sau nhượng một phần, thanh lý bên nhận. Chỉ phần đã nhận trước dispatch mới chịu phân bổ. |
| CL663 | F15 | Cùng chuỗi report chia hai batch khác ranh giới. Kiểm prefix bất biến khi các decision đã cố định. |
| CL664 | F18 | TP đã thành dư, ví khác cùng tiền thanh toán nhận collateral giữa hai preview. Kiểm release trên từng ví. |
| CL665 | F18 | Hai trader chung mã, cùng side, khác sức mua. Liquidation A không tiêu quyền giảm của B. |
| CL666 | F18 | Partial ở chân hedge, funding debit ngay trước preview còn lại. Đối chiếu IM cả hai phía. |
| CL667 | F18 | Thay GTD hết hạn bằng khớp hết trước cùng mandate. Tách quyền dùng depth và release margin. |
| CL668 | F18 | Dời mark qua hạn đúng một ns trong khi reduce-only bị cắt zero. Giữ guard với lệnh mở khác. |
| CL669 | F16 | Hai lần amend giá ngược nhau quanh minimum với lượng còn lại cố định. Kiểm revision và reserve khi bác. |
| CL670 | F16 | Giá limit đủ notional nhưng phí làm thiếu vốn một quantum. Kiểm lý do bác và lệnh kế dùng lại depth. |
| CL671 | F16 | FOK quét hai mức, tổng đủ nhưng mức cuối vượt limit một tick. So IOC và depth còn lại. |
| CL672 | F16 | Lệnh maker qua amend thành taker, thay riêng post-only. Đối chiếu priority, fee và số tiền giải phóng. |
| CL673 | F16 | Thay đổi riêng FX quy đổi phí khi quote minimum giữ nguyên. Kiểm eligibility tách khỏi khả năng trả phí. |
| CL674 | F13 | Hai đoạn khép sổ xen đoạn trống. Nguồn lặp nằm đúng ranh page có kích thước một. |
| CL675 | F13 | Lặp source chỉ đổi giá một tick, giữ nguyên phí và lot. Không dedup im lặng mâu thuẫn. |
| CL676 | F13 | Cùng số trade ở hai instrument với source khác. Kiểm không mất một chân khi group theo tài khoản. |
| CL677 | F13 | Một fill đảo chiều tách close và open hợp lệ. Phân biệt hai allocation và hai lần post cùng nguồn. |
| CL678 | F13 | Tách lịch sử tại một phần fill maker có rebate. Cộng rebate và đối soát gross/net từng bên. |
| CL679 | F13 | Thiếu page giữa rồi nạp lại đúng thứ tự. Không suy luận flat từ phần đầu và phần cuối. |
| CL680 | F13 | Hai nguồn hợp lệ cùng dấu giờ, PnL hai chiều triệt tiêu. Chấm số vòng thắng theo vòng đóng thật. |
| CL681 | F13 | Lặp ID nguồn của lệnh mở rất xa qua nhiều lần đóng ngắn. Kiểm không quên khi reset summary. |
| CL682 | F13 | Restore đoạn chứa phí quy đổi đến trễ, cùng lot được điều chỉnh. Kiểm một fill và một bút toán phí. |
| CL683 | F13 | Ba đoạn có xung đột nguồn, ghép trái hoặc phải. Kiểm bác nhất quán và bản gốc không đổi. |
