# Goal AG160–195 · phần bổ sung AG186–195

Bobby duyệt thêm 10 vòng cho Antigravity. Đọc CHANNEL.md và hai phiếu
GOAL_AG160_165_VI.md, GOAL_AG166_185_VI.md ở cùng thư mục điều phối
`/home/bobby/pool_alpha/quantbt/upgrade/local/ag-coordination-79-85`.
Kế thừa pin a535935, hai target offline, một worker primus-build, mọi
quy tắc mục Hợp đồng kiểm thử và Vòng lặp của phiếu AG166–185. Chỉ thay
điểm dừng AG185 bằng AG195. Giữ nguyên kết quả trước và tách attempt.
Không chạy trùng, sửa source, commit, push, CI, phát hành hoặc giao dịch.

Giữ **một Goal trong phiên Antigravity**. Kiểm sổ theo từng ID từ AG160.
Đọc mọi yêu cầu REVIEW, HOLD và RETEST, ghi nối dưới flock trên CHANNEL.md.
Chạy theo thứ tự AG160–165, AG166–170, AG171–175, AG176–180, AG181–185,
AG186–190 và AG191–195. Mỗi gói một START. Ngay sau DONE đọc sổ và nhận
gói kế, không đợi ACCEPTED. Gửi FINDING rút gọn ngay khi tái hiện.
Dừng sau DONE AG195 và tổng kết gói, không nhận việc của Codex.

| ID | Đối chứng bổ sung |
|---|---|
| AG186 | V5 close ingress khi một lệnh cũ đã khớp trước Close và cùng Close nhận thêm amend. So với V4 trên lịch có gap. Phân biệt timestamp lệnh và thời điểm thực thi. |
| AG187 | BAR1M có hai bracket cạnh tranh sau khi một parent đạt full. Thay duy nhất phút trước activation, kiểm tồn kho bị giữ và quyền tái dùng lot qua restore. |
| AG188 | Hai IOC đối ứng trong cùng tài khoản. Lệnh thứ nhất nhận ít base hơn dự kiến do phí. Kiểm quyền bán lại ngay và sau receipt, dùng sổ ví từng đồng. |
| AG189 | Lệnh post-only đứng qua snapshot đổi epoch rồi có trade cũ đến trễ. Kiểm reset queue, watermark và không ghi hai lần phí maker. |
| AG190 | Mở short có collateral FX rồi thay haircut giữa hai lần kiểm risk. Thay riêng giá trị chưa khả dụng, tính lại IM, MM và phần được phép rút tại từng cursor. |
| AG191 | Chiến lược dùng danh sách instrument thay đổi giữa phiên, một mã rời universe khi còn GTC. Kiểm cancel hoặc guard, quyền định giá tồn kho và tiền bị giữ trước và sau khi tái nhập. |
| AG192 | Stop-limit đã kích hoạt khi limit chưa chạm, sau đó đổi quantity ở biên tick size. Tách mất priority khỏi reset trigger và kiểm lệnh cũ nếu amend sai lưới. |
| AG193 | Funding đúng biên đổi ngày và lãi vay cùng currency, cash chỉ đủ một posting. Đổi riêng receipt giữa hai khoản, đối chiếu giờ cut và idempotence qua cold restore. |
| AG194 | Quyền chọn gần strike khi funding của leg hedge nhận sau settlement. Dịch riêng clock, giữ payoff, đo từng ví, realized và cutoff của báo cáo. |
| AG195 | Tái lập một ca rủi ro nhất trong AG160–194 bằng đường public thứ hai có cùng semantics. Sinh ca biến thể mới theo side, lot và phí, đột biến từng trường để tìm điểm sai đầu tiên. Không tính lại ca cũ. |

Mỗi vòng ít nhất ba giả thuyết số ghi trước, oracle độc lập, kiểm âm trên
output thực, giới hạn route và bằng chứng đủ hai vai trò. Nêu guard và
ca hợp lệ nếu thiếu profile. Giữ đủ JUnit, trace, workload theo ID, hash,
inventory và cleanup. Bàn giao rounds_ag186_190 và rounds_ag191_195.
