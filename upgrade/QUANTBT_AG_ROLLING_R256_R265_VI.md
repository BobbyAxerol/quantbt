# Antigravity · Goal quantbt-ag256-265

Bobby đã giao kiểm định cuốn chiếu. Đây là 10 vòng kiểm độc lập kế
tiếp trên cùng bản cài. Chỉ nhận sau DONE tổng AG236–255 và ASSIGNED
trong CHANNEL.md. Không đợi Codex ký các ca độc lập đã giao. Không mở
AG266 nếu chưa có phiếu mới. Agent đã tắt cần được bật lại.

## Kỷ luật và pin

Đọc [quy trình trước](QUANTBT_AG_ROLLING_R236_R255_VI.md), đặc biệt
“Điều phối và nguồn chuẩn”, “Kiểm soát bằng chứng vòng này” và
“Điều kiện bàn giao”. Dùng nguyên các yêu cầu về AGENTS.md, cleanup,
Q121, OMA, RI, private data và quyền ghi. Phiếu này thay số vòng,
lịch bàn giao và tên file. Từ thư mục
`/home/bobby/pool_alpha/quantbt/upgrade/local/ag-coordination-79-85`,
đọc CHANNEL.md, CANDIDATE_AG81B_a535935.md, GOAL_AG256_265_VI.md và
mục AG256–265 trong `../causal-execution-conformance/upgrade/implement.md`.
So overlap với cả hai worktree trước mỗi gói. Ghi dấu vết cả ca trùng.

- Runtime a535935052fe936a25c5f3919a95e93abe332eeb, tree
  27dcb993f907d6bd9f4946db35a3416c1ebba722. Dùng helper và tools
  của 43fbdf6, tools_base 4d060b0. Ghim tools_commit bằng SHA đầy đủ
  của 43fbdf6. Không tự đổi pin theo HEAD. Nếu dùng helper từ hậu duệ
  phải đối chiếu từng file với 43fbdf6 trước chạy. Ghi đường dẫn import.
- Worktree `../ag-audit-79-85` ở 04e38c7. Ghi riêng test mới
  `tests/q12116/test_ag_rNNN_*.py` và bằng chứng trong
  `.maturin/ag-audit/rNNN/attempt-NNN`. Không stage, commit, sửa
  runtime, file cũ, manifest đã chốt hay nhánh khác. Chỉ nối CHANNEL.md
  bằng flock sau khi đọc lại trong khóa. Không CI, push, release, build,
  tài khoản, dữ liệu riêng hoặc holdout.
- Mỗi gói 5 vòng có một START. Kiểm dung lượng, inode và inventory trước
  khi chạy. Dùng một worker qua primus-build, lane probe khi dưới 1 GiB,
  check khi cần. Giới hạn đĩa 1 GiB tăng thêm mỗi vòng, dự phòng 5 GiB
  và 100.000 inode. Giữ toàn bộ log lỗi và ghi lý do mọi thay đổi oracle.
  Chỉ dọn scratch riêng đã kiểm kê khi bất hoạt. Giữ nguyên artifact.
- Mỗi vòng ghi ít nhất ba giả thuyết trước chạy, kỳ vọng độc lập, ca âm
  thay đổi một trường qua cùng comparator. Đọc giá trị thật từ engine.
  Phân biệt ENGINE, CONTROLLER, GUARD và PARTIAL. Không so theo tên
  test. Nêu rõ ca nào kế thừa. Chỉ tính liên kết giữa hai cơ chế nếu
  cả hai được quan sát trong cùng lượt chạy. Kiểm số tiền theo ví,
  lifecycle, quan hệ ID và clock. Ghi FINDING ngay khi tái hiện.
- Mỗi gói dùng hai bản cài offline riêng direct và rebuilt từ sdist,
  cùng ELF c5c9d637, Python 3.12 -I -B. Giữ workload, trace, JUnit,
  origin, nguồn đúng từng stem, test_copy, cleanup_receipt.json,
  coverage.json và sha256sums.txt như AG236–255. Khóa coverage
  `rounds_ag256_260` và `rounds_ag261_265`. Kiểm test_copy trước DONE.
  Sau DONE gói một nhận ngay gói hai. Sau gói hai ghi DONE tổng và
  đọc lại kênh. Không có ASSIGNED tiếp thì dừng.

## AG256–260 · Quyền khớp sau khi thứ tự hàng đợi đổi

Đọc test_oco_retired_revision.py, test_owned_stop_gap_recovery.py,
test_chase_reopen_priority.py, test_hedge_pool_queue_resync.py và
test_fee_schedule_maker_clock.py trong tests/q12116. Q121 và OMA giữ
matching và quyền hủy. Mỗi ca cần đối chứng bỏ sự kiện cạnh tranh.

| ID | Phép phân biệt |
|---|---|
| AG256 | V4/V5, Python và Rust. OCO partial một lot, yêu cầu REPLACE sibling đã mất quyền cùng bar lệnh IOC độc lập đến. Đảo thứ tự, giữ một lot thanh khoản. Kiểm lý do, owner và số lot còn lại. |
| AG257 | BAR1M có stop đã trigger khi capacity bằng 0. Tại phút mở gap hồi qua TP cho cả hai owner, cho một lệnh hủy tới trước hoặc sau khi capacity về một lot. So lot được bảo vệ, phí và trạng thái qua restore. |
| AG258 | FOK sau partial maker và trước reset. Cập nhật absolute chỉ một mức, sau đó đưa mức xa về 0 hoặc giữ. Dùng IOC thăm dò từng giá ở cả hai phía. Với Nautilus phải submit lệnh vào BacktestEngine và trích fill thật. Tách rerun AG240 khỏi ca mới có maker. |
| AG259 | Chase đang chờ ACK sửa giá khi độ sâu chuyển epoch. Cho một print cũ tới muộn và một print mới cùng giá. Dời thời điểm BBO để post-only qua biên crossing. Đối chiếu child ID, số dư, hold và receipt. |
| AG260 | Cùng một tape có partial maker trước đổi phí, amend giảm tại mốc schedule khả dụng và peer đặt lệnh cần đúng một đơn vị phí được nhả. Thay đổi clock hiệu lực riêng với receipt. Nếu không hỗ trợ ghi guard chính xác. |

## AG261–265 · Quyền dùng lại tiền và đọc lịch sử

Đọc test_recorded_fee_currency_revisions.py, test_shared_fee_currency.py,
test_expiry_correction_composition.py, test_inflight_shared_capital.py
và test_physical_action_product_funding.py. Q121 giữ ledger, portfolio
giữ phân bổ, RI giữ cách đọc theo receipt.

| ID | Phép phân biệt |
|---|---|
| AG261 | Correction đổi sang ví phí thứ ba đang bị GTC của peer khóa. Một lượt có cả correction và GTC. Đổi thứ tự cancel và refund cùng mốc. Kiểm rollback qua từng posting khi thiếu một đơn vị. |
| AG262 | Giao dịch thật của fixture phát sinh hai khoản phí trái dấu trong một ví. Thêm FX qua CarryEvent, rồi invalidation giữa hai revision. So trạng thái valuation và số dư gốc trước và sau khi phục hồi. Không chọn FX theo as_of trước khi nhập. |
| AG263 | Chủ A bị lock sau partial. Hủy phần dư, retry receipt cũ và thử chuyển phần nhả cho B vừa recall. Kiểm committed, working, treasury, root_residual_count qua cold restore. Không suy quyền từ tổng vốn. |
| AG264 | Sau khi GTC bị retire, dời payment từng phần qua correction làm claim đổi dấu. Thử dùng cùng ví trước và sau mốc trả tiền. So release, receivable, payable và cash. Cần PositionSettlement thật thay vì position_fill giả đáo hạn. |
| AG265 | Chọn một tổ hợp AG261–264 có audit archive thật. Đổi liên kết nhân quả giữa hai bút toán cùng số tiền, giữ NAV. Kiểm comparator phát hiện và trả đúng ID sai đầu tiên. Phân biệt kiểm dữ liệu sau đọc với guard của archive. |
