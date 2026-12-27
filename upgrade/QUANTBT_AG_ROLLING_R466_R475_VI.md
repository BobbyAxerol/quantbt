# Goal quantbt-ag466-475

Phiếu cho AG trên nhánh kiểm định. Đọc từ worktree
`upgrade/local/causal-execution-conformance` các tài liệu [quy tắc](../AGENTS.md),
[cleanup](../docs/BUILD_TEST_CLEANUP.md), [unified plan](implement.md),
[guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#ag466-475),
[S4](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#primus-s4) và
[giao thức](QUANTBT_AG_ROLLING_R236_R255_VI.md#kiểm-soát-bằng-chứng-vòng-này).
Các liên kết tương đối trong bản sao tại kênh chung tính từ phiếu gốc.
Đọc CHANNEL.md và CANDIDATE_AG81B_a535935.md trong ag-coordination-79-85.

## Thứ tự

ACK phiếu mới. Hoàn tất [AG456–465](QUANTBT_AG_ROLLING_R456_R465_VI.md) trước rồi nối ngay AG466–475. Bàn giao từng ID qua CHANNEL ngay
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

## AG466–475 · Tách thời điểm đặt, khớp và ghi nhận trong cùng tài khoản

Chạy lô AG466–470 rồi AG471–475. Niêm phong và báo từng ID ngay.
Sau cleanup của lô đầu tiếp tục lô sau, không chờ duyệt lại. Tên
file dưới đây là điểm bắt đầu tìm fixture, giữ nguyên test cũ.

| ID | Đầu vào, oracle và điều kiện nhận |
|---|---|
| AG466 | test_same_bar_bracket_ownership.py. Phản chiếu long và short khi gap qua entry. Cùng OHLC, phân biệt râu TP trước entry với lần chạm lại sau entry trên path có thứ tự. Kiểm giá entry cải thiện, đúng một exit, sibling bị hủy và bar khả dụng ở V4/V5. |
| AG467 | test_okx_conditional_placement.py. Dịch receipt 1 ns quanh placement với last, index, mark 99/100/101 và đảo phía. So stop vừa đặt với stop đã làm việc từ trước. Kiểm trigger source, lệnh khác owner và phí bằng 0 nếu reject. |
| AG468 | test_literal_fok_chase.py và test_algorithm_feedback_budget.py. Sau partial và reprice, dời report qua quyết định kế tiếp. Đối chiếu FOK thiếu một lot và vừa đủ theo depth còn lại, tách reserve client với venue và phần chưa báo. |
| AG469 | test_event_quantity_amendment.py và test_owned_amend_trigger_boundary.py. So amend chỉ đổi giá với sửa lượng dưới lượng đã khớp trước, đúng và sau trigger một bước. Kiểm tính nguyên tử, revision và lượng còn lại. Chỉ kết luận về tiền nếu có ledger. |
| AG470 | test_oma_bar1m_multi_close.py. Hai GTC close-only qua ba phút, chuyển một lot volume phút cuối về phút đầu và đổi riêng phút cuối. Kiểm carry, thứ tự partial, hạn mức reduce và restore trước receipt muộn. |
| AG471 | test_reconnect_receipt_depth.py. Hai book dùng lại ID cục bộ. Tại reconnect, receipt cũ và reset trùng mốc. Hoán vị trong phần cho phép, kiểm sequence, depth từng mã và không ghi trùng cash. |
| AG472 | test_cross_symbol_bid_reentry.py. Lệnh đặt lại trên mã thứ hai tranh tiền với amend mã đầu tại ngưỡng phí cộng reserve ±1 đơn vị. Đối chiếu thời điểm release, phí từng fill, tiền còn khả dụng và rollback. |
| AG473 | test_shared_mark_fx_admission.py. Cho mark và FX biến thiên ngược chiều, cùng tích cuối kỳ nhưng nhận khác thứ tự. Kiểm stale từng nguồn, admission tại cutoff và IM của lệnh chờ. |
| AG474 | test_cross_margin_residual.py. Giữ close như nhau, so gap Open và wick sau partial tại ngưỡng MM với phí, tiền đang giữ. Dựng lại residual và deficit sau restore ngay trước, sau breach. |
| AG475 | test_cross_owner_cashflows.py và test_financial_funding_attribution.py. Hai owner chung mã, một owner flat sau fixing trước correction. Dịch receipt và tách khoản điều chỉnh, bảo toàn tổng funding, phí, NAV có dấu ở từng cutoff của reader và ledger. |

## Bàn giao

Ghi START, READY, PARTIAL hoặc FINDING theo ID vào CHANNEL.md. Gửi
repro tối thiểu ngay khi có sai khác, chỉ rõ bước đầu lệch và giữ dữ
liệu cả hai vai trò. Chạy check_ready.py với JUnit, workload 1:1,
trace và manifest niêm phong. Đánh dấu PRELIMINARY đến khi Codex tự
xác minh. Sau AG475 tổng hợp từng yêu cầu, giả thuyết chưa
đạt và nguyên nhân. Đọc CHANNEL sau mỗi lần nộp và trước DONE, tiếp
tục phiếu mới đã giao nếu có.
