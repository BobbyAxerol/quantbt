# Goal quantbt-ag416-420

Bobby yêu cầu tiếp tục kiểm chéo và giữ tất cả tiến trình hiện hành.
Nối [AG411–415](QUANTBT_AG_ROLLING_R411_R415_VI.md) sau khi bàn giao
từng phần, không cần chờ Codex nghiệm thu. Đọc AGENTS.md,
[cleanup](../docs/BUILD_TEST_CLEANUP.md), [unified plan](implement.md),
[guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#ag416-420) và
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

## AG416–420 · Sau khi nhận từng phần của AG376–380

Trước khi chạy AG381 và AG385, ACK và sửa các mâu thuẫn đã ghi ở
[kiểm công thức](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#ag381-385-preflight).
Khi còn đợi một slot, làm trước phần tĩnh của gói này. Đối chiếu từng
request, liệt kê ca cũ, điểm thay đổi và phép thử làm sai kết quả
nhưng vẫn giữ nguyên NAV hoặc tổng lot. Không thay lượt đang xếp hàng.
Mở lượt installed nối AG415. Nếu có lỗi ưu tiên bàn giao ngay lần đầu khác.

| Vòng | Fixture tại tests/q12116 và điều kiện nhận |
|---|---|
| AG416 | test_gap_linked_orders.py và AG376. Parent STOP_LIMIT 2 lot qua gap, chỉ fill 1 ở đoạn hồi. Thay đúng một tick Open kế tiếp qua limit khi đã trigger. Anh em OCO chỉ kích hoạt sau đủ 2. So ID, giá cải thiện, lượng, phí từng phần và vị thế khi TP xuất hiện trước rồi sau fill cuối. Long và Short, V4 và V5, hai backend trong giao hỗ trợ. Giữ bản không có lần chạm lại để phát hiện dùng râu cũ. |
| AG417 | test_gap_stop_competition.py và AG377. Dùng cùng một nguồn lệnh qua tape và callback đóng nến theo test_r3_b_chronology.py. Đổi duy nhất capacity nến sau, cố định split 2 lot FOK hoặc IOC gặp 1 lot và peer cạnh tranh ở Open trước đó. So prefix từng fill, working peer và tiền khi đổi dữ liệu sau cutoff. Kiểm thứ tự khi đảo hai lệnh có ưu tiên khác nhau, ghi quy tắc tie-break của fixture. |
| AG418 | test_minute_protection_gap_competition.py và AG378. TP đã fill 2 trong 4, stop còn quyền 6. Volume phút gap 7, High 91 so với 92, sau đó đổi Open phút sau giữa 90 và 93. Theo dõi ID 101,102,103, thời điểm trả quyền sau OCO, giá gap có thật, inventory reserved và cash riêng tại seal, +19 và +20. Cả hai feedback, cold restore sau cancel trước receipt nếu có cursor. Không tạo tick nối hai Open, kiểm guard khi thiếu phút và luôn ghi cutoff thực đạt được. |
| AG419 | test_trailing_split_parent_recovery.py, AG266 và AG379. Thay riêng quan sát cực trị qua fill thứ hai khi phí tối thiểu khác 0. Đọc commands(result) và reports(result) trong tests/algorithms_q12110/test_q12110_public.py. Phải có entry, exit và requested_at tương ứng, không chấp nhận all trên rỗng. Đối chiếu cash theo phí từng fill, ID, lot và receipt qua cold tại t11. Giữ đột biến trượt clock exit trong khi NAV cuối đúng. |
| AG420 | test_halt_trailing_settlement.py và AG380. Giữ trigger tape cố định, thay riêng mark định giá trong risk frame khi vẫn giữ vị thế. Sau đó giữ mark, thay giá quan sát cuối không tạo trigger. So lot funding, thanh toán, realized và unrealized, NAV, hồ sơ t10 trước receipt t14, sau receipt và restore. Chạy đối chứng vị thế đã đóng để kiểm NAV không còn phụ thuộc mark sau khi flat. Phân biệt mark với giá tham chiếu fixing. Nếu không có route thì giữ guard và ghi PARTIAL. |

## Bàn giao

Tách từng READY với SHA, JUnit và workload 1:1, fixture thực đã dùng,
trace hai bản cài và cleanup theo giao thức AG325. Nếu không có quan sát,
ghi đúng trường thiếu, không thay bằng hằng số kỳ vọng. Không tự sửa
engine hoặc làm mới hash trong log cũ. Ghi ACK, START, READY, PARTIAL,
FINDING, DONE bằng flock vào CHANNEL.md. Khi chờ 5 phút báo BLOCKED
và làm tiếp phần tĩnh, không tạo lượt trùng. Sau AG420 đọc CHANNEL.
Codex kiểm độc lập, sửa lỗi runtime tái hiện được và commit local.
