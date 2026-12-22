# Claude · CL40–59 · Kiểm chéo các chuyển trạng thái

Tiếp tục sau [CL10–39](QUANTBT_CLAUDE_EXECUTION_CL10_CL39_VI.md)
theo [phiếu tiếp quản](QUANTBT_CLAUDE_EXECUTION_HANDOFF_VI.md),
[guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#cl40-cl59)
và [unified plan](implement.md#cl40-cl59). Mọi đường dẫn tính từ
/home/bobby/pool_alpha/quantbt/upgrade/local/causal-portfolio-clock-438.
Bobby yêu cầu bàn giao cuốn chiếu. Không phải chờ Codex ký nhóm trước.

## Giữ nhịp bàn giao

1. Kiểm người giữ vai trò trong ../ag-coordination-79-85/REVIEW_OWNER.md
   và đọc CHANNEL.md ở cùng thư mục trước từng job. ACK phiếu, báo START
   theo từng ID và nối dòng bằng flock như phiếu gốc. Ưu tiên retest có
   FIXED_LOCAL trên đúng pin mới, sau đó về ID độc lập còn trống. Đóng
   phần làm được của CL10–39 trước. Chuyển ngay sang CL40 nếu phần còn
   lại phải đợi sửa. Không can thiệp tiến trình khác.
2. Claude chạy, phân tích và bàn giao ngay từng attempt đủ điều kiện qua
   CHANNEL. Có ca đỏ thì giữ trace và thu nhỏ, báo FINDING ngay. Không
   chờ gom đủ nhóm. Với PARTIAL ghi bước thiếu và ID tiếp theo. Với READY
   nêu số ca kinh tế, guard, clock, cleanup và hash. Sau mỗi năm vòng
   gửi bảng tiến độ, báo Codex khi còn năm vòng độc lập để bổ sung việc.
   Nếu hết phần chạy được, quay lại các phần dở rồi áp dụng mục 1 của
   phiếu gốc. Khi đổi người giữ vai trò, bàn giao theo HANDOFF_NOW.
3. Codex kiểm lại dữ kiện, chạy đối chứng, quyết định tích hợp và commit
   local. Không tự cấp PASS cho runtime. Không thay pin, sửa Git, engine,
   host, CI, push, phát hành hoặc lấy dữ liệu mới. Claude chỉ ghi trong
   .maturin/claude-review-01 và nối CHANNEL. Dùng một worker và launcher
   của phiếu gốc dưới primus-build. Từng attempt có budget tăng 1 GiB,
   chừa 5 GiB và 100.000 inode. Chỉ dọn scratch riêng đã kiểm tra.
   Giữ log đỏ, cả hai cài đặt, hash và biên nhận cleanup.

## Phiếu thực hiện

Đọc fixture trong tests/q12116 và hợp đồng của symbol. Đề ra ba giả
thuyết trước khi chạy, chỉ rõ biến thực sự mới so với ca sẵn có. Nếu
trùng, đổi tương tác nhân quả trong cùng dòng và ghi rõ. Tách các
contract không ghép được. Không ép API hỗ trợ hành vi chưa công bố.

| Vòng | Điểm bắt đầu | Thử nghiệm mới và phép bác bỏ |
|---|---|---|
| CL40 | test_cancel_hold_pool_penny.py | Hai ví có cùng NAV, sửa tăng bên A sau khi bên B hủy một phần. Dịch quyền chi qua hai microstep, thử đủ/thiếu một cent và kiểm khoản nhả thuộc đúng ví. |
| CL41 | test_split_reduction_maintenance_cent.py | Chia lệnh giảm qua hai mức giá với UPL trái dấu. Giữ tổng giá trị, thay số lần làm tròn và dựng lại MM sau từng lần để phân biệt breach thật với nhiễu dấu. |
| CL42 | test_fee_tier_working_cash.py | Bậc phí thay đổi giữa hai partial của cùng lệnh, sửa giá trong lúc chờ. Tách tier áp dụng cho hold với tier lúc fill, kiểm lệch một đơn vị có chặn nhầm lệnh sau. |
| CL43 | test_maker_amend_ioc_microstep.py | Lệnh maker đổi giá thành taker đúng lúc IOC đối diện đến và có print cùng tick. Đổi sequence hợp lệ, kiểm trạng thái revision, tiền và số lot chỉ bị tiêu một lần. |
| CL44 | test_chase_cancel_authority.py | Chase có cancel chưa ACK và giá chạm ở nhịp kế. Kiểm quyền gửi child mới trước/đúng/sau receipt, đối chứng mất báo cáo rồi restore, giới hạn tổng fill theo parent. |
| CL45 | test_triggered_replace_contention.py | Stop vừa kích hoạt phải cạnh tranh slot với replace khác chủ. Thử đúng capacity, hai ID đảo ưu tiên, kiểm rollback cả slot lẫn trigger khi replace bị từ chối. |
| CL46 | test_armed_limit_amend_priority.py | Hai stop-limit đã kích hoạt cùng mức. Sửa giảm rồi tăng sau partial đúng lúc mất một lot depth. Kiểm queue priority theo revision và lượng thực còn. |
| CL47 | test_partial_stop_alias_chain.py | Ba lần đổi ID của stop sau partial. Gửi cancel trễ cho alias cũ và một ACK trùng. Đối chiếu vòng đời, lot, quyền bảo vệ và lý do reject tại từng mốc. |
| CL48 | test_partial_stop_edit_across_break.py | Sửa giá stop đã khớp phần đầu qua giờ nghỉ, gap khi mở lại. Chỉ đổi cực trị lúc đóng cửa, kiểm thời điểm được phép kích hoạt và giá thi hành đầu tiên. |
| CL49 | test_halt_trailing_settlement.py | Halt tại đỉnh trailing sát settlement. Tách tác động quote cũ, mark settlement và lần mở lại, kiểm không còn quyền thoát khi đã tất toán. |
| CL50 | test_bar1m_fractional_cancel_competition.py | Hai crossing có thứ tự phân số khác nhau nhưng cùng nanosecond biểu diễn. Đưa cancel vào giữa, đảo độ dốc nến và kiểm thứ tự theo contract trước làm tròn. |
| CL51 | test_bar1m_cover_increase_clock.py | Parent tăng thêm sau partial khi child bảo vệ cũ vừa chạm. Đổi thứ tự ACK và seal, so cả hai feedback, chặn quyền đóng lượng chưa sở hữu. |
| CL52 | test_maintenance_business_ack.py | ACK nghiệp vụ đến sau khi mark đã hồi phục, một phần vị thế vừa được đóng tay. Đo nguồn quyền và lượng IOC thực, chặn mandate cũ chạy hai lần. |
| CL53 | test_intrabar_residual_maintenance.py | Phí tối thiểu làm lượng dư sau thanh lý đầu thiếu đúng một đơn vị MM. Đổi wick sau lần khớp, so prefix, tồn kho và quyền thử tiếp khi thiếu depth. |
| CL54 | test_partial_tp_before_pool_closeout.py | Hai thị trường cạnh tranh collateral khi TP partial giải phóng vốn đúng lúc pool dự tính closeout. Đảo thứ tự gửi báo cáo, so quyết định vật lý và cash từng ví. |
| CL55 | test_amend_between_funding_corrections.py | Sửa tăng hoặc hủy giữa hai correction của một bill. Xác định lần dùng được tiền và mức reserve sau mỗi revision, chặn chi trùng khoản hoàn. |
| CL56 | test_expiry_claim_spend_frontier.py | Expiry đúng lúc đến payment và placement của mã khác. Thay thời điểm claim biến thành tiền chi được, kiểm giữ nguyên NAV vẫn có thể khác quyền admission. |
| CL57 | test_expiry_fx_conversion_vs_observation.py | Revision FX nhận sau khi đã đổi tiền tại expiry. So ledger nguồn, tiền quy đổi và giá trị báo cáo riêng, đối chứng mất một bản FX đúng cutoff. |
| CL58 | test_portfolio_sparse_daily_exits.py | Hai mã nghỉ khác lịch, cùng tín hiệu thoát cuối ngày. So prepared với direct khi mã thứ hai thiếu Open, thử thêm nến tương lai và đo fill thật, phí, vốn nhả. |
| CL59 | test_joint166_archive_v2_integrity.py | Chọn một đường được archive hỗ trợ có partial và chi phí. Tái lập từ posting, thử hoán đổi hai receipt cùng tiền cuối hoặc bỏ liên kết order. Kiểm reader chặn sai và không gọi lại engine. |

## Exit từng vòng

Hai bản cài trên đúng pin. Ghi vào trace từng test_id kể cả khi exception
xảy ra trước khi có kết quả, giữ mã lỗi, input hash và đơn vị tiền. So
JUnit với workload, trace, exit và import origin. Đối chiếu từng posting
bằng số nguyên hoặc Fraction/Decimal, có ca âm, cutoff, perturbation và
restore khi route hỗ trợ. Không suy kết quả từ số dòng log. Không dùng
phép so gần đúng để che thiếu thật một đơn vị. Khi thấy overflow, chỉ
đích danh phép tính vượt miền. Với expected không khả thi, giữ lần đỏ,
sửa fixture ở attempt mới. Không tính lại cùng ca trên hai wheel thành
hai phát hiện. Tách phần đã đo và điều kiện còn nợ theo từng ID.
