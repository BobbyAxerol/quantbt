# Goal quantbt-ag672-679 · Khép các trường hợp còn thiếu của shared execution

Bobby giao AG thiết kế, chạy độc lập, thu nhỏ ca lỗi, đề xuất sửa và
kiểm bản sửa. Codex phụ trách kiểm hợp đồng, sửa runtime, kiểm lại cả
hai bản cài và commit local. Đọc [AGENTS](../AGENTS.md), [runbook](../docs/BUILD_TEST_CLEANUP.md),
[unified plan](implement.md), [guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#ag672-679)
và [giao thức AG652–671](QUANTBT_AG_ROLLING_R652_R671_VI.md).
Các link ở bản sao kênh chung tính từ upgrade của cây phối hợp.

## Trình tự và điều kiện bàn giao

ACK trong CHANNEL bằng flock. Hoàn tất các ID đã nhận, gồm WR-D4,
AG656-B, AG657-C, AG661-B và AG667–671. Đối chiếu bảng thiếu ở AG671
rồi nối ngay các mục độc lập dưới đây. Nếu có FIXED_LOCAL, chốt ID
đang chạy rồi ưu tiên ca đỏ đã niêm phong và ca sát biên. Ghi lần sai
đầu tiên, phân biệt fixture, guard và engine. Sau đó tiếp tục, không
đợi Codex. Nếu ID trùng yêu cầu đã chạy, dẫn biên nhận, thay bằng
đối chứng thiếu hoặc ghi COVERED, không tính mới. Sau từng seal gửi
ngay READY, FINDING hay PARTIAL và đọc lại CHANNEL. Bổ sung B/C cho
gap cụ thể đến khi đã có đối chứng cả hai phía hoặc ghi chặn rõ ràng.
Không tự tạo vòng ngoài phạm vi. Chốt bằng bảng từng route và trạng
thái trên từng pin. Chỉ ghi DONE khi đã đọc lại yêu cầu còn chờ.

Giữ nguyên worktree AG 04e38c7, harness 43fbdf6 và hai vai trò a535935
của phiếu AG652–671. Tách các bản sửa thành batch offline mới trên
đúng pin Codex giao. Không sửa Git, runtime, host, dữ liệu, CI hoặc
public. Không trộn helper giữa các cây. Một worker và một job chờ hoặc
chạy qua primus-build, giữ nguyên S4. Dự toán mỗi vòng 1 GiB, chừa
5 GiB và 100.000 inode, kiểm kê trước, kiểm hash và ghi cleanup sau
từng lô. Sau 5 phút chờ báo nguyên nhân, giữ job và viết oracle kế.
Lưu request thật, clock, origin, SHA, manifest, test_copy, JUnit và trace
từng vai trò. Kiểm trường và kiểu dữ liệu bằng một ca trước khi quét.
Đếm riêng lời gọi engine thật, biến thể kinh tế, ca cũ và ca guard.
Ghim cả helper import qua alias. Với kết quả tiền, lưu số kỳ vọng và
số thực tế từng bước trong trace. Dùng số nguyên, Fraction hoặc Decimal.
Mỗi ID phải có phản ví dụ âm, biến đổi tương lai và đối chứng hợp lệ.

## Kiểm theo tests/q12116 của AG

| ID | Fixture và đối chứng cần thiết |
|---|---|
| AG672 | test_shared_basis_competition.py. Tách lệnh tăng giá vốn thành hai lệnh ở hai phía giá vốn cũ. Chỉ một lệnh có thể làm xấu giá vốn. So cả bốn tập con và thứ tự owner, reserve của từng stop kể cả khi không khớp. |
| AG673 | test_reserve_economic_frontiers.py. Giảm lệnh đang chờ cùng tick một lệnh khác được nhận. Dời hiệu lực qua receipt, giữ phí nguyên và thử thiếu một đơn vị vốn. So tiền có thể chi với tiền được quan sát. |
| AG674 | test_hedge_pool_close_rights.py. Cùng mã, hai phía. Thay giá của lệnh tăng phía Short trước khi đặt lệnh giảm Long. Xác định riêng phần giữ tiền do cùng ví và phần do giá vốn. Không dùng số lot phía kia. |
| AG675 | test_owned_partial_priority.py. OCO cùng tag hai chủ, bán một phần đúng trước amend bị từ chối. Cho peer có giá tốt hơn chạm trước, rồi trả phần depth còn lại. So các lần fill và quyền sibling. |
| AG676 | test_fee_tier_working_cash.py. Một lệnh làm đạt bậc ở lần khớp cuối, một lần amend hỏng ngay sau đó. Đảo thời điểm ACK cũ và mới. Đối chiếu phí từng fill và tiền đang giữ, chỉ áp dụng bậc mới khi đủ điều kiện. |
| AG677 | test_hedge_pool_queue_resync.py. Lệnh sửa giảm được xác nhận sau reset. Một print trước reset đến muộn và một print mới cùng giá, lượng. Kiểm quyền dùng depth theo epoch, thử lại sau restore. |
| AG678 | test_chase_reopen_priority.py. Hai lần chase cùng giá đích, lần đầu đã khớp một phần, lần hai sẽ cross khi có hiệu lực. Kiểm post-only, lệnh gốc và vị trí hàng đợi khi đưa lại cùng print. |
| AG679 | test_late_print_reserve_frontier.py. Dời debit phí tối thiểu qua lần release cuối trước khi nhận print muộn. Giữ tổng lượng và số dư cuối. Kiểm cả lúc chưa có quyền chi và lúc đủ tiền. Đóng bảng AG652–679 kèm bản sửa và gap. |

Không suy ra queue thật của sàn. Đối chứng chỉ có giá trị cho profile
và lịch sự kiện đã ghi. Đề xuất sửa ở đúng tầng sở hữu trong report.
