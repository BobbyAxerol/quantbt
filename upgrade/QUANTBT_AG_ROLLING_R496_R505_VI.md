# Goal quantbt-ag496-505

Phiếu cho AG trên nhánh kiểm định. Đọc từ worktree
`upgrade/local/causal-execution-conformance` các tài liệu [quy tắc](../AGENTS.md),
[cleanup](../docs/BUILD_TEST_CLEANUP.md), [unified plan](implement.md),
[guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#ag496-505),
[S4](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#primus-s4) và
[giao thức](QUANTBT_AG_ROLLING_R236_R255_VI.md#kiểm-soát-bằng-chứng-vòng-này).
Các liên kết tương đối trong bản sao tại kênh chung tính từ phiếu gốc.
Đọc CHANNEL.md và CANDIDATE_AG81B_a535935.md trong ag-coordination-79-85.

## Thứ tự

ACK phiếu mới. Hoàn tất [AG486–495](QUANTBT_AG_ROLLING_R486_R495_VI.md) trước rồi nối ngay AG496–505. Bàn giao từng ID qua CHANNEL ngay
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

## AG496–505 · Từ thời điểm chạm giá đến lúc cấp thanh khoản

Lô 496–500 rồi 501–505. Giao từng ID ngay khi đủ bằng chứng rồi nối
tiếp. Chạy ca gốc trước, tách mọi ca đổi đầu vào khỏi lần sửa oracle.
Ghi đầy đủ params, got đo từ engine, exp tính từ input, kèm clock và
đơn vị tiền. Đừng điền got bằng hằng kỳ vọng. Mỗi lần nộp ghi rõ phần
đã kiểm, phần còn thiếu và lý do. Nếu không hỗ trợ một tổ hợp, giữ
guard và kiểm đường gần nhất thực sự đi qua engine.

| ID | Fixture và phép kiểm |
|---|---|
| AG496 | test_bar1m_rational_frontier.py. Canh touch không nguyên nanosecond. So sửa giảm lượng và đổi giá tại sàn/trần của thời điểm chạm, kể cả khi cùng giá được thăm lại trong cùng phút. Ghi cả clock và thứ tự revision. |
| AG497 | test_bar1m_gap_child_carry.py. Gap cải thiện giá mở, làm tròn khoảng cách stop sát một tick. Giữ nguyên Open phút sau và đổi riêng wick sau lúc thoát. Đối chiếu phí, thời điểm arm và số lần đóng hai phía. |
| AG498 | test_seeded_bracket_walks.py. Chèn bar phẳng xen giữa entry và gap qua một chân OCO. Giữ mốc hiệu lực tương đối và thay riêng wick trước entry. Kiểm V4/V5, hai phía, chỉ một exit hợp lệ trên mỗi inventory. |
| AG499 | test_trailing_split_parent_recovery.py. Trigger ở ranh clip đầu, gap phục hồi rồi chạm lại mức cũ. So ba tỷ lệ clip và hai thời điểm reconnect trước và sau ACK, kiểm số lệnh con thực sự còn quyền đóng. |
| AG500 | test_maintenance_bracket_reconnect.py. IM và MM theo profile gốc, chặn tranh chấp giữa sibling và IOC cưỡng chế. Dời riêng receipt hủy qua thời điểm khớp, so giữ lại một lot với đóng hết và kiểm ledger sau restore. |
| AG501 | test_algorithm_depth_age.py. Chase partial khi top không đổi, chỉ tail đổi trong thời gian amend đang bay. Dịch reference qua hạn một ns ở submit và arrival. Đối chiếu quyền định giá, hold và fill tại từng level. |
| AG502 | test_algorithm_quote_commitments.py. Hai con TWAP và peer cạnh tranh phần quote vừa được giải phóng. Đổi một đơn vị phí quanh mức đủ thêm một lot, so hold trước và sau lần nhận fill, không cộng lại cap đã dùng. |
| AG503 | test_depth_quote_fok_residual.py. Cùng tổng volume, đặt thêm một mức ngoài limit. So FOK và IOC ở ngân sách sát ngưỡng thêm một lot, peer theo sau và restore giữa hai request. Dựng lại depth và phí từng mức. |
| AG504 | test_hedge_pool_queue_resync.py. Print trễ từ epoch cũ cùng receipt với refresh sau gap. Thử hoán đổi arrival, amend giữ hoặc mất ưu tiên, kiểm volume từng owner trước và sau reconnect. |
| AG505 | test_definition_fee_collision.py. Đổi lưới giữa hai partial và đổi phí ngay trước hoặc sau ACK. Chèn snapshot cũ cùng mức giá hợp lệ dưới cả hai lưới. Kiểm remainder, quyền sử dụng depth, fee và clock sau restore. |

## Bàn giao

Ghi START, READY, PARTIAL hoặc FINDING theo ID vào CHANNEL.md. Gửi
repro tối thiểu ngay khi có sai khác, chỉ rõ bước đầu lệch và giữ dữ
liệu cả hai vai trò. Chạy check_ready.py với JUnit, workload 1:1,
trace và manifest niêm phong. Đánh dấu PRELIMINARY đến khi Codex tự
xác minh. Sau AG505 tổng hợp từng yêu cầu, giả thuyết chưa
đạt và nguyên nhân. Đọc CHANNEL sau mỗi lần nộp và trước DONE, tiếp
tục phiếu mới đã giao nếu có.
