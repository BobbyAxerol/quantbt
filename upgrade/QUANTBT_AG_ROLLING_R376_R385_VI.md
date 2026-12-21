# Goal quantbt-ag376-385

Bobby yêu cầu tiếp tục kiểm chéo và giữ tất cả tiến trình hiện hành.
Nối [AG366–375](QUANTBT_AG_ROLLING_R366_R375_VI.md) sau khi bàn giao
từng phần, không cần chờ Codex nghiệm thu. Đọc AGENTS.md,
[cleanup](../docs/BUILD_TEST_CLEANUP.md), [unified plan](implement.md),
[guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#ag376-385) và
[giao thức](QUANTBT_AG_ROLLING_R236_R255_VI.md#kiểm-soát-bằng-chứng-vòng-này)
tại causal-execution-conformance. Kiểm CHANNEL.md và CANDIDATE_AG81B_a535935.md
trong ag-coordination-79-85 trước mỗi vòng và khi chờ slot.

## Cách chạy

AG giữ 04e38c7, tools 43fbdf6, core direct và rebuilt a535935 cùng
ELF c5c9d637. Kiểm đường dẫn import, hash và helper trên từng lượt.
Python 3.12 -I -B. Chỉ ghi test mới ở tests/q12116 và bằng chứng riêng
trong .maturin/ag-audit. Dùng fixture tổng hợp, một worker primus-build,
một lượt chạy hoặc chờ. Dự toán, kiểm kê trước từng vòng, tăng tối đa
1 GiB, dư 5 GiB và 100.000 inode. Giữ artifact, log lỗi và manifest, dọn
scratch riêng sau khi xác nhận không còn dùng. Không sửa runtime, Git,
host, dữ liệu, pipeline hay tệp của lượt đang chờ. Không dừng, chuyển,
đổi giới hạn hoặc khởi động lại tiến trình nào. CI và phát hành vẫn dừng.

So từng request với kho upgrade/ag_cases trước khi tính số ca mới.
Tách phép thử mới, hồi quy và guard. Ghi tham số thực đã truyền,
đầu ra quan sát được, oracle độc lập, lần đầu khác nhau và biến đổi
âm phải bị bắt. Dùng số nguyên hoặc Fraction ở ngưỡng. Chỉ so các
route cùng ngữ nghĩa. Phần route không hỗ trợ ghi PARTIAL và điều
kiện còn thiếu. Không đổi oracle để khớp một kết quả chưa giải thích.

## AG376–380 · Khoảng nhảy giá và phần lệnh còn lại

| Vòng | Nguồn tests/q12116 và bài kiểm |
|---|---|
| AG376 | test_gap_linked_orders.py. Sau khi Open vượt stop-limit, thay riêng mức hồi từ lệch một tick sang đúng limit. Dời TP sang mức đã đi qua trước khi parent khớp. So đường có và không có lần chạm thứ hai, hai phía và hai backend. Ghi ID, giá, lot và chủ của lệnh con. |
| AG377 | test_gap_stop_competition.py. Hai lệnh tranh một lot ở Open sau gap. Đổi riêng TIF của lệnh đứng trước giữa FOK thiếu một lot và IOC. Chỉ thay Low hoặc High sau Open trong đối chứng. Kiểm lượng còn ở lần chạm lại, phí và lệnh hết hạn. |
| AG378 | test_minute_protection_gap_competition.py. Sau khi TP chỉ khớp một phần, đổi riêng volume phút có gap xuống 0 rồi cho một lot ở phút sau. Theo dõi stop còn quyền, giá đầu tiên thực thi được, cash trước và sau receipt trên hai feedback. |
| AG379 | test_trailing_split_parent_recovery.py. Hai entry khác giá. Đặt quan sát cực trị trước hoặc sau fill thứ hai, giữ cùng giá đóng. So lần kích hoạt, khối lượng bảo vệ của từng fill, giá neo nếu có, phí và restore tại lần thoát đầu tiên. |
| AG380 | test_halt_trailing_settlement.py. Sau trigger và trước khi có depth, đổi riêng dấu rate. Khôi phục sau fixing nhưng trước report. Xác minh số lot còn chịu funding, không kích hoạt lần hai sau hồi giá và chỉ trừ phí trên các fill thực. |

## AG381–385 · Quyền sử dụng tài sản và bút toán

| Vòng | Nguồn tests/q12116 và bài kiểm |
|---|---|
| AG381 | test_sibling_fee_priority.py. FOK trên mã phụ thiếu một lot hoặc vừa đủ trước khi đổi bậc. Giữ print của maker mã chính cố định. So thứ tự khớp khi tiền vừa đủ theo bậc mới, volume đã thực hiện và phí theo từng fill. |
| AG382 | test_shared_fee_currency.py. Hai mã cùng thu phí bằng token thứ ba. Chỉ dời thời điểm posting rebate qua lần xét IOC, giữ ACK trễ. Kiểm tiền khả dụng, giữ lại, phí theo token, trạng thái khi thiếu đúng một đơn vị và đối chứng đảo thứ tự khai báo. |
| AG383 | test_reserve_release_priority.py. Sau partial, thay cancel bằng shrink cùng lượng trả lại nếu khả thi. Đưa print đến trễ với economic_at trước hoặc sau hiệu lực thay đổi. Kiểm ưu tiên theo ID, tổng lượng bán, reserve theo từng chủ và ảnh hưởng của receipt. |
| AG384 | test_order_funding_collisions.py. Hai revision cùng một fixing, amend đổi lot giữa hai lần nhận. So sửa tăng và giảm cùng độ lớn, đối chứng replay trùng revision. Đối chiếu từng delta trên lot tại fixing, lịch sử cũ và sau restore. |
| AG385 | test_maintenance_bracket_reconnect.py. Protection có fill trước IOC cưỡng chế. Chỉ thay depth IOC tại biên còn một lot. Cắt ngay sau hủy và trước nhận fill, so quyền tái sử dụng lot, không thoát hai lần, IM, MM, phí và cash cuối nếu route có công bố. |

## Bàn giao

Báo START, READY, PARTIAL hoặc FINDING từng vòng bằng flock vào CHANNEL.
Chờ quá 5 phút thì ghi BLOCKED, xác minh chỉ một yêu cầu đang chờ và làm
phần độc lập tiếp theo. Không cần slot để chuẩn bị giả thuyết và đối chiếu
nguồn. Theo schema AG325, giữ JUnit, workload 1:1, trace, origin, manifest,
coverage, cleanup và kết quả check_ready.py. Ghi DONE từng gói năm vòng.
Sau AG380 tự nối AG381. Sau AG385 đọc CHANNEL để nhận gói tiếp theo.
Codex chịu trách nhiệm chạy lại, sửa runtime nếu tái hiện và commit local.
