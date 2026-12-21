# Goal quantbt-ag506-515

Phiếu cho AG trên nhánh kiểm định. Đọc từ worktree
`upgrade/local/causal-execution-conformance` các tài liệu [quy tắc](../AGENTS.md),
[cleanup](../docs/BUILD_TEST_CLEANUP.md), [unified plan](implement.md),
[guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#ag506-515),
[S4](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#primus-s4) và
[giao thức](QUANTBT_AG_ROLLING_R236_R255_VI.md#kiểm-soát-bằng-chứng-vòng-này).
Các liên kết tương đối trong bản sao tại kênh chung tính từ phiếu gốc.
Đọc CHANNEL.md và CANDIDATE_AG81B_a535935.md trong ag-coordination-79-85.

## Thứ tự

ACK phiếu mới. Hoàn tất [AG496–505](QUANTBT_AG_ROLLING_R496_R505_VI.md) trước rồi nối ngay AG506–515. Bàn giao từng ID qua CHANNEL ngay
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

## AG506–515 · Từ lệnh thay thế đến khi hoàn tất nghĩa vụ tài khoản

Lô 506–510 rồi 511–515. Giao từng ID ngay khi đủ bằng chứng rồi nối
tiếp. Chạy ca gốc trước, tách mọi ca đổi đầu vào khỏi lần sửa oracle.
Ghi đầy đủ params, got đo từ engine, exp tính từ input, kèm clock và
đơn vị tiền. Đừng điền got bằng hằng kỳ vọng. Mỗi lần nộp ghi rõ phần
đã kiểm, phần còn thiếu và lý do. Nếu không hỗ trợ một tổ hợp, giữ
guard và kiểm đường gần nhất thực sự đi qua engine.

| ID | Fixture và phép kiểm |
|---|---|
| AG506 | test_chronological_input_funding_replacement.py. FOK thay thế sau fill thật. Dời một lot vào và ra ngoài limit qua biên gap, giữ nguyên tổng volume. So quyền của lệnh cũ và sibling ở bar kế, chạy V4/V5, Python/Rust và checkpoint nơi có hỗ trợ. |
| AG507 | test_oma_bar1m_suffix_protection.py. Stop-limit chạm trigger ở lần thăm cuối. Thêm đúng một lần quay lại sau trigger với giá giới hạn bằng và lệch một tick. Cho lệnh đã nghỉ tranh lot cuối, kiểm deadline và client sau reconnect. |
| AG508 | test_intrabar_ordered_risk.py. Khi Open thiếu vốn, dịch riêng khoản credit qua thời điểm định giá. Dùng thêm ca sát MM hai phía, giữ Open và đổi wick sau thanh lý. Tách profile hỗ trợ risk khỏi profile chặn lúc prepare. |
| AG509 | test_hedge_order_lifecycle.py. Hai lệnh đóng cùng side tranh position trước partial, side kia vẫn cần cùng nguồn thanh khoản. Đổi thứ tự amend và hủy đúng một lệnh, kiểm quyền đóng còn lại sau restore, gross và tiền phí. |
| AG510 | test_reserve_economic_frontiers.py. GTC của A nhận hai partial thay vì một với tổng lot bằng nhau. Tính lại số lần chịu phí tối thiểu, tiền giữ phần dư và biên ±1 cho B. Kiểm chủ tài khoản vật lý riêng với controller ủy quyền. |
| AG511 | test_retry_modeled_settlement.py. Retry sửa trước và sau fixing khi fill còn chờ receipt. Chèn lại yêu cầu trùng rồi đổi một trường dưới cùng ID. Kiểm lần từ chối, revision và từng posting. |
| AG512 | test_historical_funding_handoff.py. Fixing cũ đến sau khi đóng và mở lại cùng size ở giá khác. Đổi sign của vị thế mới rồi so entitlement gốc. Tách trường hợp đã đăng ký và receipt sau hai lần detach. |
| AG513 | test_physical_action_funding_completion.py. Khoản ban đầu làm tròn 0, sau sửa thành ±1. Đảo thời điểm nhận với phí cuối. Xác nhận trạng thái action ngay hai bên mốc nhận, từng dòng tiền và lần sửa tiếp về 0 nếu có capability. |
| AG514 | test_product_order_expiry.py. Hai owner đều còn leaves. Hết hạn riêng A trong khi B tiếp tục khớp, sau đó sửa phí hoặc giá fill lịch sử A. Đối soát giải phóng tài sản đúng một lần và giữ quyền B. |
| AG515 | test_imported_action_transfer_fx_fees.py. Hai owner, cùng phí danh nghĩa với hai conversion clock khác nhau. Dời FX mới qua một receipt, so cash bản địa và giá trị quy đổi sau hai lần nhập. Thử làm thiếu đúng một witness. |

## Bàn giao

Ghi START, READY, PARTIAL hoặc FINDING theo ID vào CHANNEL.md. Gửi
repro tối thiểu ngay khi có sai khác, chỉ rõ bước đầu lệch và giữ dữ
liệu cả hai vai trò. Chạy check_ready.py với JUnit, workload 1:1,
trace và manifest niêm phong. Đánh dấu PRELIMINARY đến khi Codex tự
xác minh. Sau AG515 tổng hợp từng yêu cầu, giả thuyết chưa
đạt và nguyên nhân. Đọc CHANNEL sau mỗi lần nộp và trước DONE, tiếp
tục phiếu mới đã giao nếu có.
