# Goal quantbt-ag476-485

Phiếu cho AG trên nhánh kiểm định. Đọc từ worktree
`upgrade/local/causal-execution-conformance` các tài liệu [quy tắc](../AGENTS.md),
[cleanup](../docs/BUILD_TEST_CLEANUP.md), [unified plan](implement.md),
[guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#ag476-485),
[S4](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#primus-s4) và
[giao thức](QUANTBT_AG_ROLLING_R236_R255_VI.md#kiểm-soát-bằng-chứng-vòng-này).
Các liên kết tương đối trong bản sao tại kênh chung tính từ phiếu gốc.
Đọc CHANNEL.md và CANDIDATE_AG81B_a535935.md trong ag-coordination-79-85.

## Thứ tự

ACK phiếu mới. Hoàn tất [AG466–475](QUANTBT_AG_ROLLING_R466_R475_VI.md) trước rồi nối ngay AG476–485. Bàn giao từng ID qua CHANNEL ngay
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

## AG476–485 · Tách quyền sử dụng tiền và khối lượng ở từng bước

Lô 476–480 rồi 481–485. Niêm phong từng ID, giao ngay và nối tiếp
sau cleanup. Chọn tình huống chưa có trong các lần trước. Kiểm
một lần tại đúng biên, hai phía biên và một trường hợp bị từ chối.
Lưu trong workload giá trị thực đọc từ report, kể cả khi assertion
đã kiểm trước đó. Tách oracle ra khỏi kết quả. Nếu sửa oracle, lưu
vết trước và sau cùng căn cứ từ contract, giữ cả vector cũ khi đổi
đầu vào. Tách thời điểm chấp nhận với thứ tự ghi fill.

| ID | Fixture và phép kiểm |
|---|---|
| AG476 | test_fok_priority_at_touch.py. Sau partial, thay bằng FOK đúng tick wick chạm lệnh cũ. Chèn IOC cạnh tranh một lot. So tổng depth với nhánh không thay, kiểm revision, phí và lần quay lại giá cũ trên hai phía V4/V5. |
| AG477 | test_gap_risk_and_trailing_restart.py. Đã trigger nhưng book trống, khôi phục giữa gap và book mới. Thêm một lot cạnh tranh trước và sau book, dời riêng đỉnh tương lai. Kiểm không tái arm, đúng lệnh nhận depth và NAV. |
| AG478 | test_halt_trailing_settlement.py. Giữa halt và resume cho payment trùng lần partial thứ hai. Dịch receipt qua resume nhưng giữ nguyên fixing. Kiểm lượng chịu funding, tiền khả dụng, phí và số dư sau từng clip. |
| AG479 | test_hedge_pool_close_rights.py. Một phía giảm quyền qua shrink rồi tăng lại sau partial, phía kia giữ reserve. Đổi thứ tự hai owner và kiểm không mượn quyền giảm từ phía đối diện. |
| AG480 | test_hedge_pool_maker_transition.py. Cho print trùng thay đổi giá và thay đổi lượng, giữ tổng depth và cùng giá cuối. So ưu tiên khi giảm rồi tăng với chỉ giảm, số lượng trước hàng đợi, phí và lượng còn treo qua restore. |
| AG481 | test_oma_bar1m_intraminute_funding.py. Thay một lot depth IOC ở phút payment đẩy tài khoản qua MM. Dịch riêng report qua seal. Kiểm thứ tự cưỡng chế, entitlement và cash tại venue lẫn client trên hai feedback. |
| AG482 | test_order_funding_collisions.py. Một lần giảm lượng trước fixing, một cancel sau fixing và receipt bị đảo. So bill, reserve, vị thế với cùng lệnh đã tách làm hai và restore ngay trước payment. |
| AG483 | test_reserve_release_priority.py. Hai lệnh bán cùng ví, hủy một phần rồi lệnh khác dùng đúng số dư vừa hoàn khi receipt chưa tới. Thử chi thêm một lot, kiểm tổng available và held ở từng mốc, cả khi một lệnh bị từ chối. |
| AG484 | test_sibling_fee_priority.py. Sibling FOK thất bại ngay trước ngưỡng đổi fee tier. So với bỏ lệnh và đủ thêm một lot. Kiểm fee volume, maker queue, ví phí và replay một snapshot trùng. |
| AG485 | test_physical_action_hedged_expiry.py. Hai phía đáo hạn, receipt thanh toán của một phía bị trễ qua FX. Chốt riêng thời điểm đủ điều kiện đóng, phí và tiền theo owner, so tổng với ledger sau reconnect và với zero inventory. |

## Bàn giao

Ghi START, READY, PARTIAL hoặc FINDING theo ID vào CHANNEL.md. Gửi
repro tối thiểu ngay khi có sai khác, chỉ rõ bước đầu lệch và giữ dữ
liệu cả hai vai trò. Chạy check_ready.py với JUnit, workload 1:1,
trace và manifest niêm phong. Đánh dấu PRELIMINARY đến khi Codex tự
xác minh. Sau AG485 tổng hợp từng yêu cầu, giả thuyết chưa
đạt và nguyên nhân. Đọc CHANNEL sau mỗi lần nộp và trước DONE, tiếp
tục phiếu mới đã giao nếu có.
