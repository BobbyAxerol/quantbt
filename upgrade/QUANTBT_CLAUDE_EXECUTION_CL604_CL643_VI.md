# CL604–643 · Quyền khớp, thanh lý và đối soát tài khoản

Bobby duyệt 23/12/2026 UTC. Đọc AGENTS.md, [kế hoạch](implement.md#cl604-cl643),
[guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#cl604-cl643),
[nghiệm thu vòng trước](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#cl603-intake),
[handoff](QUANTBT_CLAUDE_EXECUTION_HANDOFF_VI.md),
[quy trình](QUANTBT_CLAUDE_EXECUTION_CL564_CL603_VI.md) và
[cleanup](../docs/BUILD_TEST_CLEANUP.md).

Claude nhận qua REVIEW_OWNER.md và CHANNEL.md dưới flock như CL564–603.
ACK SHA phiếu và START. Áp dụng quy trình kiểm, oracle, cleanup, launcher
và seal4.py của phiếu trước, thay số ID và tên FINAL_CL604_CL643_VI.md.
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

| ID | Nhóm | Tình huống và đối chứng |
|---|---|---|
| CL604 | F18 | Mandate NET sau khi recorded fill giảm B, TP mua từ đúng thành dư, giữ nguyên mark A. |
| CL605 | F18 | Hai trader chung pool. IOC A giảm một phần khi TP ví B dư cùng instrument. |
| CL606 | F18 | Hedge. Thanh lý Long trong khi Short treo TP mua dư, đổi riêng side. |
| CL607 | F18 | Hai TP dư khác mã rồi một fill mở ở mã thứ ba. Kiểm headroom và phí. |
| CL608 | F18 | Reduce bị cắt về 0 trước lần định giá. Đảo vị trí trong mask của packet khác khóa. |
| CL609 | F18 | Cùng khóa đã về zero rồi mở lại. Cần ngăn chi tiêu vượt sức mua ở nhánh mở trước. |
| CL610 | F18 | Hai lệnh cắt cùng khóa kèm lệnh khác mã. Bác path-dependent, kiểm không giữ tiền thừa. |
| CL611 | F18 | Thay GTD hết hạn ngay trước IOC cưỡng bức bằng hủy có receipt đến muộn. |
| CL612 | F18 | Amend từ dư về đúng cỡ khi mandate tới. So thời điểm hiệu lực và lúc nhận report. |
| CL613 | F18 | Partial hai lần, TP thành dư giữa hai lần khớp mã khác. Restore ngay trước lần cuối. |
| CL614 | F15 | Hai feedback cùng ns trước slot. Xác định event thực đổi quyền và giả mạo ID của report kia. |
| CL615 | F15 | Cùng ordinal cục bộ ở hai ví, thay riêng actor hoặc order id trên bản sao. |
| CL616 | F15 | Chuyển khi nhận phí sau fill, thanh toán funding ở ns kế. So chủ tại fixing. |
| CL617 | F15 | Nhiều alpha nhận lô lẻ từ một người bán, correction đến sau restore. |
| CL618 | F15 | Trả lô trong callback nhận cancel. Kiểm không tạo realized hoặc fee giả. |
| CL619 | F15 | Correction khi chủ đã thoát flat, cùng ns nhận lệnh bị bác. Đối chiếu bill từng người. |
| CL620 | F15 | Hai mã, cùng giờ trả tiền và đảo lệnh, thay tương lai sau cutoff. |
| CL621 | F15 | Wake thanh lý ở mã khác, đọc lại phân bổ khi còn pending target. |
| CL622 | F15 | Cắt checkpoint ngay trước và sau chuyển không có lệnh ngoài, một ns nhiều wake. |
| CL623 | F15 | So chính sách feedback tuần tự và batch ở clock hợp lệ. Giữ riêng trường hợp khác quy tắc. |
| CL624 | F16 | SELL limit đúng minimum theo giá lệnh, band trên rất rộng, partial còn dưới minimum. |
| CL625 | F16 | SELL amend giảm khối lượng đúng ngưỡng, giữ queue và phí trên phần đã khớp. |
| CL626 | F16 | Post-only SELL dưới minimum một quantum kèm cạnh đối ứng. Kiểm thứ tự bác và release. |
| CL627 | F16 | SELL FOK giá tốt hơn limit, minimum thiếu tại limit, kiểm depth lệnh kế. |
| CL628 | F16 | Multiplier lẻ và quantum tiền khác tick, BUY và SELL hai phía ngưỡng. |
| CL629 | F13 | V1 nối ba đoạn, lặp source đoạn đầu trong đoạn cuối với operation mới. |
| CL630 | F13 | Khác account cùng source event, tách namespace của lệnh và nguồn. |
| CL631 | F13 | Source event lặp sau reversal và thay dấu fee, kiểm cả gross và win rate. |
| CL632 | F13 | Hai fill thật cùng ns cùng giá khác identity, đọc paged đảo thứ tự và nối đoạn. |
| CL633 | F13 | Lặp khi có funding giữa hai lần đóng, restore trước nối và kiểm tác động tiền. |
| CL634 | F17 | Target bị bác tĩnh rồi stop hợp lệ cùng ns. Kiểm số retry và lot thật được bảo vệ. |
| CL635 | F17 | Report không liên quan tới sau reject, đảo owner. Không được tự suy có stop từ Running. |
| CL636 | F17 | Tăng thêm một lot qua partial sau khi child thiếu minimum. So trường hợp không tăng. |
| CL637 | F17 | Deadline trùng receipt reject cuối. Kiểm cả hai locus, restore ngay trước deadline. |
| CL638 | F17 | Short cover với band rộng và fee một quantum, mark không đổi. Tách bảo thủ và lỗi. |
| CL639 | F17 | Cặp OCO hai chủ, một child bị từ chối sau amend, đổi thứ tự đầu vào. |
| CL640 | F17 | Trailing đổi đỉnh sau khi partial thoát, gap qua stop ở phút sau và kiểm activation. |
| CL641 | F17 | Đường quay đầu trong nến có cùng O H L C, entry chưa đến ở lần chạm đầu, kiểm Nautilus khi tương đương. |
| CL642 | F17 | Cancel/replace sau partial, stop bị chạm khi chờ ACK. Kiểm hold và phí thực. |
| CL643 | F17 | Sau reconnect, thêm report trùng và đổi thanh khoản sau deadline. Đối chiếu cash và trạng thái bảo vệ. |
