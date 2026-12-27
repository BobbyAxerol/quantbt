# Goal quantbt-ag536-545

Phiếu cho AG trên nhánh kiểm định. Đọc từ worktree
`upgrade/local/causal-execution-conformance` các tài liệu [quy tắc](../AGENTS.md),
[cleanup](../docs/BUILD_TEST_CLEANUP.md), [unified plan](implement.md),
[guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#ag536-545),
[S4](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#primus-s4) và
[giao thức](QUANTBT_AG_ROLLING_R236_R255_VI.md#kiểm-soát-bằng-chứng-vòng-này).
Các liên kết tương đối trong bản sao tại kênh chung tính từ phiếu gốc.
Đọc CHANNEL.md và CANDIDATE_AG81B_a535935.md trong ag-coordination-79-85.

## Thứ tự

ACK phiếu mới. Hoàn tất [AG526–535](QUANTBT_AG_ROLLING_R526_R535_VI.md) trước rồi nối ngay AG536–545. Bàn giao từng ID qua CHANNEL ngay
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

## AG536–545 · Quyền khớp khi giá và nguồn tiền đổi cùng lúc

Lô AG536–540 rồi AG541–545. Từng ID phải có đối chứng mới so với
kho đã lưu. Ghi input thực, tác nhân thay đổi, các report, trạng thái
tài khoản và công thức. So got với oracle trước, chỉ đổi một trường
của bản sao got rồi kiểm đúng vị trí sai khác. Đo lượng khớp và
từng bút toán kể cả khi order ID lặp. Nếu thiếu tổ hợp, ghi nhánh
gần nhất đã chạy cùng phần chưa kiểm. Không nhận kiểm hai run riêng
làm bằng chứng cho một hành vi kết hợp.

| ID | Fixture và phép kiểm |
|---|---|
| AG536 | test_intrabar_chronological_tp_rounding.py. Hai TP nằm sát cùng một tick thập phân khi chiếu giá. So với trường hợp cách nhau đúng một tick, kiểm lượng còn lại và phí khi wick chỉ tới TP1. Tách giá nguồn và giá limit thực. |
| AG537 | test_trailing_split_parent_recovery.py. Sau clip đầu, sửa hoặc hủy phần còn lại của parent trong lúc trailing đã kích hoạt. Đẩy giá xuyên lại sau ACK. Kiểm quyền đóng đúng lượng và không kích hoạt lần hai. So AG499. |
| AG538 | test_literal_fok_chase.py. Giữ snapshot giá, chỉ thay khối lượng ở mức thứ hai trong lúc chờ chase. Kiểm quyết định dừng theo khoảng cách hoặc deadline và liệu FOK sau đó có còn quyền dùng lượng dư. Tách hai hợp đồng nếu không thể chạy chung. |
| AG539 | test_reduce_only_depth_reversal.py. Hai reduce cùng phía có tổng vừa bằng hoặc hơn inventory một lot. Đổi thứ tự FOK và IOC qua hai mức với cùng tổng depth. Đối soát phí và chứng minh không đảo dấu ngoài ý muốn. |
| AG540 | test_reconnect_receipt_depth.py. Mất kết nối lần hai ngay sau snapshot reset. Hai bản cập nhật trùng sequence ở hai epoch. Kiểm book mới có hiệu lực và mốc hết hạn tại lần đặt lệnh tiếp theo. |
| AG541 | test_oma_bar1m_cross_minute_maintenance.py. Thay đổi một tick ở giá thực thi ngay khi risk phục hồi rồi breach lại. Theo dõi quyền dùng quote cũ và phí từng IOC qua biên phút và checkpoint. |
| AG542 | test_repeated_mandate_fx_frontier.py. Giữ tổng lot có thể khớp, chuyển một lot depth từ lượt giảm thứ nhất sang thứ hai. Tính ngưỡng FX nơi phí cố định làm thay đổi quyền thực thi lượt hai. |
| AG543 | test_shared_mark_fx_admission.py. Tạo hai GTC tranh collateral, FX hết hạn sau admission và trước fill. Chèn một lần giảm total trước hoặc sau khi cập nhật FX. Tính IM, reserve và số lot thực của từng lệnh. |
| AG544 | test_shared_fee_currency.py. Bill sửa giảm và rebate cùng đồng phí trước một IOC. Đảo thứ tự receipt trong khi giữ nguyên economic clock. So chi được ngay với đã biết, đo sai biệt một đơn vị trong ví phí. |
| AG545 | test_imported_action_transfer_fx_fees.py. Hai lần import, dời receipt của phí qua lần chuyển owner sau. Đổi FX sau cutoff, kiểm attribution và đối soát tổng native theo currency trước và sau restore. |

## Bàn giao

Ghi START, READY, PARTIAL hoặc FINDING vào CHANNEL.md, dùng
check_ready.py. Lưu đủ JUnit, trace và workload 1:1, niêm phong
từng attempt và giữ cả lỗi. Sau khi ghi READY, kiểm lại SHA file
hiện hành với test_copy đã chạy. Nếu bị đổi, báo ngay và giữ
nguyên bằng chứng đã niêm phong. Không sửa lịch sử. Ghi chính xác
từng phần đã đạt, giới hạn và lý do. Chuyển ngay sang ID tiếp theo
sau khi bàn giao. Đọc CHANNEL sau mỗi ID và trước DONE.
