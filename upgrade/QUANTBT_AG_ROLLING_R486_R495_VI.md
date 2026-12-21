# Goal quantbt-ag486-495

Phiếu cho AG trên nhánh kiểm định. Đọc từ worktree
`upgrade/local/causal-execution-conformance` các tài liệu [quy tắc](../AGENTS.md),
[cleanup](../docs/BUILD_TEST_CLEANUP.md), [unified plan](implement.md),
[guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#ag486-495),
[S4](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#primus-s4) và
[giao thức](QUANTBT_AG_ROLLING_R236_R255_VI.md#kiểm-soát-bằng-chứng-vòng-này).
Các liên kết tương đối trong bản sao tại kênh chung tính từ phiếu gốc.
Đọc CHANNEL.md và CANDIDATE_AG81B_a535935.md trong ag-coordination-79-85.

## Thứ tự

ACK phiếu mới. Hoàn tất [AG476–485](QUANTBT_AG_ROLLING_R476_R485_VI.md) trước rồi nối ngay AG486–495. Bàn giao từng ID qua CHANNEL ngay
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

## AG486–495 · Quyền sở hữu sau khi trạng thái lệnh thay đổi

Lô 486–490 rồi 491–495. Giao từng ID ngay khi đủ bằng chứng rồi nối
tiếp. Chạy ca gốc trước, tách mọi ca đổi đầu vào khỏi lần sửa oracle.
Ghi đầy đủ params, got đo từ engine, exp tính từ input, kèm clock và
đơn vị tiền. Đừng điền got bằng hằng kỳ vọng. Mỗi lần nộp ghi rõ phần
đã kiểm, phần còn thiếu và lý do. Nếu không hỗ trợ một tổ hợp, giữ
guard và kiểm đường gần nhất thực sự đi qua engine.

| ID | Fixture và phép kiểm |
|---|---|
| AG486 | test_hedge_pool_shared_print.py. Hai owner đặt cùng giá. Giảm một phần lượng ở lệnh đầu và thử tăng lại ngay trước hoặc sau hai print tách rời. Theo dấu FIFO, phần dư, held và phí từng chủ qua cold restore. |
| AG487 | test_hedge_pool_gtc_ladder.py. Đổi giá sau partial khi một phía còn reserve. Làm funding đổi dấu ngay giữa hai mức depth, giữ nguyên receipt cũ. So entitlement, phí mỗi mức và lượng khả dụng của cả hai phía. |
| AG488 | test_seeded_owner_priority.py. Đổi thứ tự ACK nhưng giữ thời điểm hiệu lực. So một amend bị từ chối với giữ nguyên lệnh, rồi đổi 1 lot sang amend hợp lệ. Chứng minh queue và vốn của owner còn lại. |
| AG489 | test_owned_partial_priority.py. Sau chốt lời một phần, revise protection cùng mốc parent thêm lot. So quyền đóng trước và sau receipt của lượng mới, kiểm sibling và phí cả long lẫn short. |
| AG490 | test_trailing_reversal_reset.py. Đảo qua zero tại gap sau extreme cũ, dời extreme cũ trong vùng an toàn. Đặt cực trị mới đúng một tick quanh ngưỡng trail, kiểm giá và thời điểm thoát của vị thế mới ở cả hai hướng. |
| AG491 | test_gap_owner_liquidation.py. Gap chạm đồng thời stop hai owner và MM. Hoán đổi owner, đổi phí một đơn vị nhỏ nhất quanh ngưỡng, so thứ tự fill, tiền sau cưỡng chế và inventory còn được bảo vệ. |
| AG492 | test_oma_bar1m_cross_pool_funding.py. So xác lập quyền trước và sau giảm một phần, funding đảo dấu làm mất điều kiện cưỡng chế trước IOC. Khôi phục giữa payment và arrival, đối chiếu hai feedback và clock client. |
| AG493 | test_predeclared_funding_handoff.py. Đóng rồi mở ngược sau fixing. Revision nhận sau lần detach thứ hai, thử phát lại bill. Dựng lại phân bổ theo vị thế gốc, cash từng kỳ và outcome sau đóng. |
| AG494 | test_paid_expiry_correction_composition.py. Hai claim paid và unpaid, correction đối dấu với tổng bằng zero. Đảo thứ tự receipt, khôi phục giữa các lần sửa, so từng liability, owner và tiền thực chuyển. |
| AG495 | test_funding_bankruptcy_disclosure.py. Dùng hai khoản debit riêng và một khoản gộp cùng tổng nếu hợp đồng cho phép. Dịch một lần qua thời điểm đóng, đối chiếu signed cash, deficit và số lần ghi sổ quanh ngưỡng zero. |

## Bàn giao

Ghi START, READY, PARTIAL hoặc FINDING theo ID vào CHANNEL.md. Gửi
repro tối thiểu ngay khi có sai khác, chỉ rõ bước đầu lệch và giữ dữ
liệu cả hai vai trò. Chạy check_ready.py với JUnit, workload 1:1,
trace và manifest niêm phong. Đánh dấu PRELIMINARY đến khi Codex tự
xác minh. Sau AG495 tổng hợp từng yêu cầu, giả thuyết chưa
đạt và nguyên nhân. Đọc CHANNEL sau mỗi lần nộp và trước DONE, tiếp
tục phiếu mới đã giao nếu có.
