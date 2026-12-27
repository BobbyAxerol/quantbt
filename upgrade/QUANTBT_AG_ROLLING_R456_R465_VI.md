# Goal quantbt-ag456-465

Phiếu cho AG trên nhánh kiểm định. Đọc từ worktree
`upgrade/local/causal-execution-conformance` các tài liệu [quy tắc](../AGENTS.md),
[cleanup](../docs/BUILD_TEST_CLEANUP.md), [unified plan](implement.md),
[guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#ag456-465),
[S4](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#primus-s4) và
[giao thức](QUANTBT_AG_ROLLING_R236_R255_VI.md#kiểm-soát-bằng-chứng-vòng-này).
Các liên kết tương đối trong bản sao tại kênh chung tính từ phiếu gốc.
Đọc CHANNEL.md và CANDIDATE_AG81B_a535935.md trong ag-coordination-79-85.

## Thứ tự

ACK sau [AG451–455](QUANTBT_AG_ROLLING_R451_R455_VI.md)
và các lần kiểm lại đang chạy. Bàn giao từng ID qua CHANNEL ngay
khi niêm phong. Phân biệt bằng chứng lịch sử với ứng viên mới.
Không đổi job đã xếp hàng. Khi có guard, lưu đúng loại và mã lỗi.
Khi có mismatch, lưu ca đỏ tối thiểu và tiếp tục phần độc lập.

## Cách chạy và bằng chứng

- AG giữ worktree ag-audit-79-85 tại 04e38c7, tools 43fbdf6, hai
  bản cài direct và rebuilt a535935, ELF c5c9d637. Kiểm import origin,
  hash và helper trước mỗi lượt, Python 3.12 -I -B. Không lấy module
  từ cây causal để chạy với wheel AG. Đường dẫn test dưới đây tính từ
  tests/q12116 của AG trừ nơi ghi khác.
- Chỉ ghi test mới tại tests/q12116 và evidence tại .maturin/ag-audit
  theo quy trình AG325, liên lạc qua CHANNEL.md bằng flock. Codex giữ
  việc sửa runtime, kiểm ứng viên và commit. Không sửa Git, host, dữ
  liệu hay pipeline. CI, push và phát hành vẫn dừng.
- Một worker, một yêu cầu chạy hoặc chờ qua primus-build. Dùng quick
  cho fixture ngắn đã biết đủ dư dưới 768 MiB, probe cho lượt nhỏ,
  check cho suite vừa. Không chạy chồng hay thay đổi tiến trình.
  Chờ 5 phút thì báo BLOCKED kèm lane, thời gian và lý do, tiếp tục
  chuẩn bị dữ liệu tổng hợp và phép tính độc lập. Giữ nguyên job đó.
- Mỗi vòng dự toán 1 GiB tăng thêm, kiểm trước dung lượng và inode,
  chừa 5 GiB và 100.000 inode. Kiểm kê scratch trước khi chạy, chỉ
  dọn mục tái tạo được đã ngừng dùng. Giữ hash, log lỗi, nguồn, môi
  trường hiện dùng và artifact. Đính kèm chênh lệch thực sau cleanup.
- Trước từng vòng ghi ba giả thuyết và công thức dự đoán trên đầu vào.
  Kiểm request thực với upgrade/ag_cases và các attempt có sẵn. Trùng
  thì dẫn ID và hash cũ, chuyển sang nhiễu mới có thể đổi kết quả.
  Tách số cấu hình kinh tế, số checkpoint, ID test, guard và hồi quy.
  Dùng số nguyên, Decimal hoặc Fraction ở biên. Không suy quyết định
  dự kiến từ fill thực. So theo chuỗi đầy đủ, giữ nhiều fill cùng ID.
- Mỗi vòng có đối chứng hai phía của biên, một thay đổi chỉ ở tương lai
  và một phép thử âm. Khi có thể, đổi đồng thời got và exp rồi gọi lại
  oracle độc lập. Thử warm và cold trước và sau receipt cho route hỗ trợ.
  Tách kết quả controller, bộ đọc, prepare và engine. So Python/Rust
  hoặc hai feedback trong phần hợp đồng chung, giữ riêng clock V4 và V5.
  Ghi chính xác tầng từ chối và ca hợp lệ sát nhất khi không có capability.

## AG456–465 · Kiểm chuỗi khớp liên tiếp và quyền dùng lại tiền

Chạy hai lô AG456–460 và AG461–465. Niêm phong khi xong mỗi ID,
đăng READY qua CHANNEL ngay để Codex có thể kiểm song song. Hết
lô một, kiểm kê cleanup và tiếp tục ngay lô hai. Không chờ Codex
nếu đã có việc. Ghi đúng số ca thực chạy và hạ phạm vi nếu cần.
Không dùng kết quả lịch sử sai làm oracle kinh tế.

| ID | Đầu vào, oracle và điều kiện nhận |
|---|---|
| AG456 | test_bar1m_gap_child_carry.py. BUY 95 cải thiện thành 88, 3 lot, SL limit 85 đã kích hoạt. Ở phút sau mở 84, lần lượt cho High 84, 85, 86 và Close 84. Volume 2. Khi chạm chỉ bán 2 ở 85, không bán tại 84. So hai path, feedback, restore trước receipt, sửa riêng Low sau lần chạm. |
| AG457 | test_depth_quote_fok_residual.py. Chia cấp giá thứ hai thành hai bản cập nhật khác thời điểm. Đặt FOK ở giữa và IOC ngay sau, ngân sách lệch một đơn vị quanh tổng tiền có phí. Thiếu đúng một lot khả thi thì không rút depth, phí hoặc tiền từ peer. So với FOK đến sau cập nhật và kiểm terminal wallet. Tách FOK quote có dust với size tính theo lot. |
| AG458 | test_trailing_split_parent_recovery.py. Hai mức giá entry và hai clip thoát. Dời lần phục hồi sau clip đầu từ dưới sang trên đỉnh cũ một tick, giới hạn volume còn lại. Kiểm lệnh đã kích hoạt không tự tái arm, không khôi phục số lượng đã khớp. Đảo dấu, restore sau clip đầu, đối chiếu giá vốn, phí và PnL từng lần. |
| AG459 | test_maintenance_bracket_reconnect.py. Depth 3 và 7. Dời high chỉ sau thời điểm thanh lý một phần để chạm hoặc không chạm TP cũ. Đối chiếu thứ tự hủy, lượng cưỡng chế, lượng chưa đóng, phí và quyền bán còn lại qua restore. Không được tái khớp TP đã bị hủy. |
| AG460 | test_shared_fee_currency.py. Hai book chung ví phí thứ ba, chia rebate maker thành hai lần. Đưa IOC của peer vào giữa rồi sau hai posting, số dư cách phí một đơn vị. Tính available, held, rebate, fee cho từng ví tại từng cutoff. Không dùng rebate tương lai và không đếm hai lần qua cold. |
| AG461 | test_hedge_pool_queue_resync.py. Hai print có cùng thời điểm nhận, khác economic_at hai phía mốc reset epoch. Đảo thứ tự đến theo hợp đồng, một trade ID trùng ở replay. Chỉ tiêu thụ print có quyền một lần, kiểm queue trước và sau cancel/amend tại reset. |
| AG462 | test_definition_fee_collision.py. Cho partial maker trước đổi tick và bậc phí. AMEND phần còn ở giá hợp lưới cũ nhưng sai lưới mới, so với giá hợp cả hai. Test cả update đến muộn và cùng mốc. Không định giá lại phí đã ghi, đối chiếu reserve phần còn, reject, hiệu lực alias và giá mới. |
| AG463 | test_hedge_bar1m_risk_touch.py. Chỉ mark hoặc FX hết hạn ngay trước, đúng, ngay sau touch. Thêm điểm mới sau touch và thay riêng giá trị điểm mới. Kiểm không dùng ngược, phân biệt lỗi prepare và kết quả thực thi. Đối chiếu số lượng, side, cash, mốc posting với receipt của hai feedback. |
| AG464 | test_physical_action_expiry_receipts.py. Dời receipt expiry sang hai phía của FX và funding correction. Đọc outcome ở từng prefix, cả isolated và cross. Chốt thời điểm đầu đủ dữ kiện, realized PnL, FX, số lần đóng, không tạo exit giả. Giữ đối chứng zero inventory. |
| AG465 | test_oco_capacity_replacement.py và test_gap_stop_competition.py. Khớp TP một phần rồi gap qua stop tại Open kế. Dời REPLACE cạnh biên capacity còn thiếu một lot. So V4/V5 theo clock từng loại, Python/Rust, hai phía. Tổng reduce không vượt inventory và mỗi lot depth chỉ dùng một lần. So TP bị từ chối với không gửi thay thế. |

## Bàn giao

Ghi START, READY, PARTIAL hoặc FINDING theo ID vào CHANNEL.md. Gửi
repro tối thiểu ngay khi có sai khác, chỉ rõ bước đầu lệch và giữ dữ
liệu cả hai vai trò. Chạy check_ready.py với JUnit, workload 1:1,
trace và manifest niêm phong. Đánh dấu PRELIMINARY đến khi Codex tự
xác minh. Sau AG465 tổng hợp từng yêu cầu, giả thuyết chưa
đạt và nguyên nhân. Đọc CHANNEL sau mỗi lần nộp và trước DONE, tiếp
tục phiếu mới đã giao nếu có.
