# Goal quantbt-ag526-535

Phiếu cho AG trên nhánh kiểm định. Đọc từ worktree
`upgrade/local/causal-execution-conformance` các tài liệu [quy tắc](../AGENTS.md),
[cleanup](../docs/BUILD_TEST_CLEANUP.md), [unified plan](implement.md),
[guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#ag526-535),
[S4](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#primus-s4) và
[giao thức](QUANTBT_AG_ROLLING_R236_R255_VI.md#kiểm-soát-bằng-chứng-vòng-này).
Các liên kết tương đối trong bản sao tại kênh chung tính từ phiếu gốc.
Đọc CHANNEL.md và CANDIDATE_AG81B_a535935.md trong ag-coordination-79-85.

## Thứ tự

ACK phiếu mới. Hoàn tất [AG516–525](QUANTBT_AG_ROLLING_R516_R525_VI.md) trước rồi nối ngay AG526–535. Bàn giao từng ID qua CHANNEL ngay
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

## AG526–535 · Khớp từng phần và quyền còn lại khi chuyển trạng thái

Lô 526–530 rồi 531–535. Giao từng ID ngay khi đủ bằng chứng rồi nối
tiếp. Chạy ca gốc trước, tách mọi ca đổi đầu vào khỏi lần sửa oracle.
Ghi đầy đủ params, got đo từ engine, exp tính từ input, kèm clock và
đơn vị tiền. Đừng điền got bằng hằng kỳ vọng. Mỗi lần nộp ghi rõ phần
đã kiểm, phần còn thiếu và lý do. Nếu không hỗ trợ một tổ hợp, giữ
guard và kiểm đường gần nhất thực sự đi qua engine.

Phải có bằng chứng từng nhánh đã đi qua. Nếu gọi là partial TP, phải
thấy ít nhất một TP khớp và tồn còn lại trước biến cố tiếp theo.
Giữ mọi dòng báo cáo theo thứ tự và tổng hợp bằng phép cộng. Nếu lọc
theo order ID, kiểm cả số lượng dòng gốc, tổng lots và ID từng fill.
Với lịch sử AG, ghi tách lỗi đã biết ở a535935 khỏi phát hiện mới.

| ID | Fixture và phép kiểm |
|---|---|
| AG526 | test_intrabar_chronological_tp_rounding.py. Rust multi-TP, 3 lot, hai TP mỗi TP 1 lot và một runner. Stop bắt buộc ngoài wick. Sau TP1, TP2 chạm đúng tick hoặc hụt một tick. Phí, giá vốn, MM của runner sau hai lần khớp, đảo long/short. |
| AG527 | test_oco_capacity_replacement.py. Thay một chân khi sibling và IOC khác owner cùng cần lot cuối. Đổi duy nhất capacity 0/1/2, kiểm nguyên tử khi FOK thất bại và tổng từng fill sau restore. |
| AG528 | test_trailing_reversal_reset.py. Hai lần đảo hướng, giá cực trị cũ trùng giá kích hoạt mới. Dời gap sau lần đảo thứ hai, kiểm side, trailing anchor và phí đảo chiều. |
| AG529 | test_seeded_bar1m_funding_arrival.py. Dời receipt funding qua IOC thanh lý một phần nhưng giữ fixing và payment. So entitlement, lần kiểm thứ hai, số dư và report dưới hai feedback. |
| AG530 | test_hedge_pool_shared_print.py. Cắt một print thành hai cùng giá quanh lúc một owner giảm total. So từng fill, quyền hàng đợi và ví theo owner. Tách thay đổi phí tối thiểu do tách giao dịch. |
| AG531 | test_shared_ioc_capacity_clock.py. A hoàn reserve sau IOC thiếu lot, B và C tranh phần dư. Dùng hai mã và thay độ trễ receipt riêng một owner. Chỉ kết luận trong phạm vi tài khoản thực thi. |
| AG532 | test_spot_sell_rights_after_bust.py. Một sell partially filled khi buy bị sửa, sau đó một rebate đến muộn. Đối chiếu base thực, phí, phần còn phong tỏa, quyền bán của peer khi thiếu đúng một đơn vị. |
| AG533 | test_shared_spot_correction_batch.py. Đảo receipt hai market khi correction thứ hai sai ID. Kiểm không ghi nửa batch, retry đúng một lần và số dư từng ví qua cold restore. |
| AG534 | test_late_print_reserve_frontier.py. Print đến muộn có cùng giá và lot như print mới nhưng khác quyền sau cancel. So trước và sau release, kiểm không hồi sinh phần đã terminal. |
| AG535 | test_imported_fx_opening_continuity.py. Sau import, FX hết hạn đúng lúc tính phí. Đổi riêng available_at của tỷ giá mới qua cutoff. Kiểm tình trạng định giá, thu phí native và report sau reconnect. |

## Bàn giao

Ghi START, READY, PARTIAL hoặc FINDING theo ID vào CHANNEL.md. Gửi
repro tối thiểu ngay khi có sai khác, chỉ rõ bước đầu lệch và giữ dữ
liệu cả hai vai trò. Chạy check_ready.py với JUnit, workload 1:1,
trace và manifest niêm phong. Đánh dấu PRELIMINARY đến khi Codex tự
xác minh. Sau AG535 tổng hợp từng yêu cầu, giả thuyết chưa
đạt và nguyên nhân. Đọc CHANNEL sau mỗi lần nộp và trước DONE, tiếp
tục phiếu mới đã giao nếu có.
