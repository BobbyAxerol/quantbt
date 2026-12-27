# CL540–563 · Phân lập sáu phát hiện trên pin cũ

Bobby yêu cầu tiếp tục ngày 23/12/2026. Từ W causal-portfolio-clock-438,
đọc AGENTS.md, [handoff](QUANTBT_CLAUDE_EXECUTION_HANDOFF_VI.md),
[quy tắc song song](QUANTBT_CLAUDE_EXECUTION_CL60_CL99_VI.md),
[ma trận và cách chọn oracle](QUANTBT_CLAUDE_EXECUTION_CL380_CL539_VI.md),
[guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#cl540-cl563),
[plan](implement.md#cl540-cl563) và [cleanup](../docs/BUILD_TEST_CLEANUP.md).

Áp dụng nguyên tắc của CL380–539, kết thúc ở CL563. Đọc owner và CHANNEL
trước mỗi lượt, nối dưới flock, xác nhận hash phiếu và báo START. Không
sửa Git, source, pin, job, cấu hình hay bằng chứng cũ. Không CI, publish
hay dữ liệu ngoài. Claude chỉ ghi D=.maturin/claude-review-01 và nối kênh.
Ưu tiên đồng thời CL540, 544, 548, 552 rồi nhận ID còn trống. Bốn người
soạn tối đa, một owner mỗi ID. Một probe và tối đa một quick đủ điều kiện
qua Primus như trước. Mỗi lượt một worker, tăng tối đa 1 GiB, dự phòng
5 GiB và 100.000 inode. Dùng plan riêng và
`bash upgrade/ag_cases/claude_queue/claude_next.sh CL540 01 probe`
theo ID và attempt mới. Giữ core b0da76d4, ELF 078bb6e2, D/pins.sha256,
seal4.py, hai role, JUnit, trace và cleanup đã kiểm. Giao từng ID, nhắc
khi còn 6 và 3, tổng kết FINAL_CL540_CL563_VI.md trong D. Không đợi sửa
mới đo đối chứng. Đây chưa phải FIXED_LOCAL.

Mỗi ca phải chỉ rõ delta so với lần trước, profile thực chạy, hợp đồng,
đối chứng một biến, trạng thái giữa phiên và ảnh hưởng tiền hoặc quyền.
Tính tay bằng lot/tick và Decimal. So Nautilus chỉ khi khớp semantics.
Không suy quy tắc OKX cho sổ synthetic không biết queue. Giữ ca sai đỏ
và phân biệt giới hạn tài liệu. Nếu trùng ghi COVERED kèm hash thay vì
tính ca mới. Nếu thiếu capability báo PARTIAL rồi làm ID kế tiếp.

| ID | Nguồn | Phép phân lập |
|---|---|---|
| CL540 | F18 | Lệnh giảm Long dư đúng 1 lot, Short chỉ còn 1 lot. Đảo riêng thứ tự nhận trước và sau giảm. |
| CL541 | F18 | Hai mã cùng ví. Thay duy nhất giá vốn của mã có reduce treo. Đo hold cho mã kia khi đã đủ tiền cả hai. |
| CL542 | F18 | Cancel lệnh quá cỡ ngay trước, đúng và sau arrival của lần đóng side kia. Tách ACK khỏi hiệu lực. |
| CL543 | F18 | Chia reduce quá cỡ thành hai lệnh đều hợp lệ riêng. So thứ tự từng phần, qua checkpoint. |
| CL544 | F14 | Đổi client ID giữ sequence sàn, rồi đổi sequence giữ ID. Kiểm hold post-only khi có hai maker khác nhóm. |
| CL545 | F14 | Maker được nhận sau send rồi hủy ngay sát arrival post-only. Kiểm owner còn trên book tại arrival. |
| CL546 | F14 | Amend chỉ giảm size của post-only so với đổi giá chéo. Đo quyền ưu tiên cũ sau reject. |
| CL547 | F14 | Partial maker còn 1 lot và maker hết sạch trước arrival. Phân biệt giá ngoài không chạm với thiếu depth. |
| CL548 | F16 | Giữ limit SELL và giá khớp, thay duy nhất upper band qua ngưỡng min notional một tick. |
| CL549 | F16 | Giá limit vừa thiếu một quantum, cải thiện giá đủ mức tối thiểu. So BUY, SELL và market có cap. |
| CL550 | F16 | Amend giảm size qua ngưỡng sau partial. Kiểm notional xét total hay leaves đúng hợp đồng. |
| CL551 | F16 | Thay multiplier và lot đối ứng giữ notional. Kiểm admission cùng hold phí, cận giá và restore. |
| CL552 | F17 | Xen hai bracket bị bác cùng ns. So khi riêng lẻ dưới giới hạn microstep nhưng tổng vượt. |
| CL553 | F17 | Cùng số lần bác, dịch riêng receipt 1 ns. Kiểm giới hạn từng clock và giá trị budget còn lại. |
| CL554 | F17 | Khác nguyên nhân reject tĩnh hoặc có khả năng hồi phục. Đo lần thử đầu sau khi điều kiện đổi. |
| CL555 | F17 | Giữ latency 0, chọn budget 22 và 23. Đặt một lệnh độc lập cùng clock để kiểm ảnh hưởng chéo. |
| CL556 | F15 | Tách transfer sang hai người nhận cùng wake report. Đối chiếu lot, phí và attribution từng chủ. |
| CL557 | F15 | Hai report cùng ns nhưng khác sequence. Giữ nguyên Decision slot, đảo thứ tự receipt, không đổi funding. |
| CL558 | F15 | Correction funding tới wake chuyển nội bộ. Kiểm chủ tại fixing ngay cả khi report không đọc được. |
| CL559 | F15 | Chụp trước và sau wake có transfer, so khôi phục với đọc lại archive nếu có hỗ trợ. |
| CL560 | F13 | Đoạn B nhận lại cùng fill dưới ID mới tại đúng mốc biên A. So event trùng với event mới cùng giá. |
| CL561 | F13 | Lặp fill làm đổi hòa thành lỗ hoặc thắng sau phí. Tách win rate, mẫu số và cash khỏi fee. |
| CL562 | F13 | Event trùng chỉ ở đoạn giữa của bốn đoạn. Đổi cách lồng và vị trí phân trang, kiểm từ chối sớm nhất. |
| CL563 | F13 | Đổi payload giữ nguyên source event và operation mới. Đối chiếu duplicate với conflict và trạng thái gốc. |
