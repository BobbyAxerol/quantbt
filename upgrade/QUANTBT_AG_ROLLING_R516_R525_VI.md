# Goal quantbt-ag516-525

Phiếu cho AG trên nhánh kiểm định. Đọc từ worktree
`upgrade/local/causal-execution-conformance` các tài liệu [quy tắc](../AGENTS.md),
[cleanup](../docs/BUILD_TEST_CLEANUP.md), [unified plan](implement.md),
[guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#ag516-525),
[S4](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#primus-s4) và
[giao thức](QUANTBT_AG_ROLLING_R236_R255_VI.md#kiểm-soát-bằng-chứng-vòng-này).
Các liên kết tương đối trong bản sao tại kênh chung tính từ phiếu gốc.
Đọc CHANNEL.md và CANDIDATE_AG81B_a535935.md trong ag-coordination-79-85.

## Thứ tự

ACK phiếu mới. Hoàn tất [AG506–515](QUANTBT_AG_ROLLING_R506_R515_VI.md) trước rồi nối ngay AG516–525. Bàn giao từng ID qua CHANNEL ngay
khi niêm phong. Phân biệt bằng chứng lịch sử với ứng viên mới.
Không đổi job đã xếp hàng. Khi có guard, lưu đúng loại và mã lỗi.
Khi có mismatch, lưu ca đỏ tối thiểu và tiếp tục phần độc lập.

Trước khi thử bất biến tương lai, chứng minh hai input khác nhau sau cutoff. Khi thử trigger giữ nguyên limit. So clock ACK thực trong report, không suy từ thời điểm gửi.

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

## AG516–525 · Đối chiếu lý do kết thúc và quyền còn lại

Lô 516–520 rồi 521–525. Giao từng ID ngay khi đủ bằng chứng rồi nối
tiếp. Chạy ca gốc trước, tách mọi ca đổi đầu vào khỏi lần sửa oracle.
Ghi đầy đủ params, got đo từ engine, exp tính từ input, kèm clock và
đơn vị tiền. Đừng điền got bằng hằng kỳ vọng. Mỗi lần nộp ghi rõ phần
đã kiểm, phần còn thiếu và lý do. Nếu không hỗ trợ một tổ hợp, giữ
guard và kiểm đường gần nhất thực sự đi qua engine.

| ID | Fixture và phép kiểm |
|---|---|
| AG516 | test_chronological_input_funding_replacement.py. Sau AG506, so lifecycle và command cho lệnh mở, đóng thành công, cancel tự nguyện và expire GTD không chạm. Nếu gặp lại code 5 đã biết thì tách riêng. Đảo BUY/SELL, đổi Open sau expire, V4/V5 Python và Rust. |
| AG517 | test_venue_order_effects.py. Sửa total đúng tổng đã khớp khi fill cuối đến trước ACK. Đổi leaves xuống dưới 0 và lên 1. Đối chiếu OKX và Binance trong phần adapter thực sự hỗ trợ, ghi rõ đây là kiểm adapter. |
| AG518 | test_oma_bar1m_lifecycle.py. Tách ba partial trên ba revision nếu được. Sửa sau tick chạm rồi hủy giữa hai receipt. Xác minh revision từng fill, hàng đã khớp không hồi sinh khi reconnect. |
| AG519 | test_intrabar_residual_maintenance.py. Đổi duy nhất phí entry còn phân bổ và so sát biên MM sau TP đầu. Long/short, giữ wick trước partial và đổi sau partial, so backend tại từng bước. |
| AG520 | test_hedge_bar1m_pool_roster.py. Hai trader cùng nhắm thanh khoản cuối, một bên hết quyền đóng. Tách ảnh hưởng của mark tương lai ra khỏi depth còn lại. Kiểm từng side, ví và restore quanh arrival. |
| AG521 | test_shared_capital_pressure.py. Giảm total về đúng filled, B tăng ngay ở cùng tick. So release tại effect và receipt. Đảo một đơn vị phí và kiểm cash dùng được, thứ tự hàng đợi, tính duy nhất của cancel. |
| AG522 | test_working_spot_transfers.py. Hoàn một phần base sau chuyển quyền. Giữ print cũ và tạo print mới cùng giá và lượng, khác thời điểm quyền có hiệu lực. Đo tồn và fee từng owner. |
| AG523 | test_physical_action_amend_receipts.py. Sửa bị từ chối rồi lệnh cũ đóng hết, dời ACK lỗi qua receipt cuối. Kiểm completion và revision cũ, không cho reject đổi giá vốn. |
| AG524 | test_imported_terminal_order_receipts.py. Hai lần detach khi cancel đến trước chi tiết fill. Hoán đổi receipt funding với phí và kiểm ID không bị đặt lại qua session. |
| AG525 | test_imported_action_funding_completion.py. Bill làm tròn 0 đi cùng phí khác 0. Mất đúng một FX hoặc clock sau import, đo trạng thái trước và sau completion. Tách thiếu bằng chứng với giá trị thực bằng 0. |

## Bàn giao

Ghi START, READY, PARTIAL hoặc FINDING theo ID vào CHANNEL.md. Gửi
repro tối thiểu ngay khi có sai khác, chỉ rõ bước đầu lệch và giữ dữ
liệu cả hai vai trò. Chạy check_ready.py với JUnit, workload 1:1,
trace và manifest niêm phong. Đánh dấu PRELIMINARY đến khi Codex tự
xác minh. Sau AG525 tổng hợp từng yêu cầu, giả thuyết chưa
đạt và nguyên nhân. Đọc CHANNEL sau mỗi lần nộp và trước DONE, tiếp
tục phiếu mới đã giao nếu có.
