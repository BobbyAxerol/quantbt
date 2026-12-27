# Antigravity · Goal quantbt-ag316-325

Sau khi ghi DONE tổng AG306–315 và xử lý REVIEW, đọc ASSIGNED trong
../ag-coordination-79-85/CHANNEL.md, nhận GOAL_AG316_325_VI.md. Ghi
START khi bắt đầu từng gói. Đọc bản liên kết trong upgrade của causal,
[giao thức AG306–315](QUANTBT_AG_ROLLING_R306_R315_VI.md),
[quy tắc chung](QUANTBT_AG_ROLLING_R236_R255_VI.md), [unified plan](implement.md),
AGENTS.md và runbook cleanup cả hai worktree. Giữ nguyên mọi quy tắc đó.
Dùng AG 04e38c7, runtime a535935 và tools 43fbdf6 trên 4d060b0,
core direct và rebuilt cài riêng, cùng ELF c5c9d637. Chỉ fixture
offline. Một worker primus-build, probe dưới 1 GiB hoặc check khi cần.
Ghi nhận chờ hơn 5 phút. Không vượt 1 GiB đĩa tăng thêm mỗi vòng.
Giữ 5 GiB và 100.000 inode trống. Không build mới, đổi runtime, ghi
Git, lấy dữ liệu ngoài, CI hoặc phát hành.

Đọc cả hai kho trước khi chọn ca. Mỗi vòng ghi trước ba giả thuyết,
phép phân biệt với ca cũ và oracle từng bước. Thay đúng một đầu vào
cho control. Tạo mutation một trường trên kết quả thật để kiểm oracle.
Nếu contract không cho phép ghép, giữ guard và ghi PARTIAL cho phần
chưa chạy. Không tính thay seed hay chạy lại fixture thành ca mới.
Mỗi ID cần đúng một hàng workload, JUnit, trace, SHA, import origin,
test_copy và bằng chứng giá trị đã đọc hoặc guard. Lưu cả lần lỗi,
kiểm hash sau cleanup. Dùng rounds_ag316_320 và rounds_ag321_325.
Thông báo FINDING ngay, chỉ giữ lại ID phụ thuộc. Ghi DONE từng gói
qua flock, tự nối gói hai trừ khi HOLD. Sau DONE tổng kiểm ASSIGNED
để đi tiếp. Codex nghiệm thu và commit.

## AG316–320 · Giá và thanh khoản sau gián đoạn

Các file nằm trong tests/q12116 của AG. Q121 giữ matching, OMA giữ
clock và quyền khớp. RI đọc theo thời điểm nhận.

| ID | Giả thuyết và đối chứng |
|---|---|
| AG316 | test_depth_replenishment_acceptance.py. Sau partial, chen snapshot trùng và sequence gap trước khi bổ sung đúng một lot. Đặt IOC hai phía gap. Tính lượng thực còn được dùng từng mức, kiểm epoch và phí sau restore. |
| AG317 | test_gap_risk_and_trailing_restart.py. Trailing đã kích hoạt nhưng chưa có bid hoặc ask đối ứng. Chèn giá cực trị mới lúc book chưa hợp lệ, khôi phục rồi cho hai lần partial. Đối chiếu thời điểm trigger ban đầu, giá thực hiện từng phần và lượng chưa thoát. |
| AG318 | test_halt_trailing_settlement.py. Dời payment qua thời điểm mở lại giao dịch 1 ns trong khi phần dư trailing chờ. Giữ fixing cố định. Tính quyền funding, phí thoát và lượng ở lần chạm sau cho cả hai chiều. |
| AG319 | test_intrabar_chronological_tp_rounding.py. Hai TP ở hai tick kề, chạm đúng tick thứ nhất rồi đảo qua stop. Thay cực trị đúng một tick. So phần dư và chi phí từng leg trên hai đường giá có cùng OHLC và cùng điểm vào. |
| AG320 | test_intrabar_residual_maintenance.py. Chốt một phần trước gap. Dịch riêng phí đã ghi một lượng tử qua biên maintenance của phần còn lại. Đổi Close hồi phục sau breach. Đọc cả thời điểm thanh lý, phí và số dư, đối chiếu hai backend trong giao hợp đồng. |

## AG321–325 · Vốn, thanh lý và thanh toán

Q121 giữ posting, portfolio giữ hạn mức, OMA giữ profile và RI đọc receipt.

| ID | Giả thuyết và đối chứng |
|---|---|
| AG321 | test_cross_asset_funding_frontier.py. Funding mã A cấp vừa đủ vốn cho B trong khi mark A khác đã có hiệu lực. Dời riêng payment rồi receipt qua admission, cô lập UPL với số tiền thực ghi, kiểm cả ca debit. |
| AG322 | test_bar1m_joint_margin.py. Hai stress scenario đổi thứ tự xấu nhất giữa hai lần partial. Giữ mark, đảo thứ tự khai báo scenario. So shortfall, lượng IOC và phí từng bước. Nếu chỉ cho một mandate thì dừng tại lần đánh giá lại đầu tiên và ghi giới hạn. |
| AG323 | test_oma_bar1m_funding_episode_custody.py. Bill đến trễ sau khi vị thế đóng rồi mở lại cùng phía và cùng lượng. Hai correction bù nhau. Kiểm quyền episode cũ ở giữa hai receipt và sau cold restore. |
| AG324 | test_hedge_funding_liquidation.py. Hủy lệnh giảm một phía khi phía kia có funding cùng mốc. Dời hiệu lực cancel, giữ ACK trễ. Kiểm side được giải phóng, từng bill, IM/MM và ví chung sau IOC. |
| AG325 | test_expiry_boundary_handoff.py. Phần dư GTC trước expiry, ghi nhận fixing nhưng chưa nhận báo cáo. Thử cancel qua hai checkpoint và gửi lại sự kiện. Xác minh quyền sửa, đúng một lần settlement, phí và thời điểm client thấy vị thế đóng. |
