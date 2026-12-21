# Goal quantbt-ag366-375

Bobby giao kiểm liên tục. Bắt đầu sau khi báo trạng thái cả hai gói
[AG356–365](QUANTBT_AG_ROLLING_R356_R365_VI.md). Một vòng vướng
oracle hoặc thiếu route cần báo PARTIAL ngay rồi làm tiếp các ca độc lập.
Gửi FINDING trước khi mở rộng một lỗi. Codex kiểm trên ứng viên hiện hành
và chịu trách nhiệm sửa mã, commit và tích hợp.

## Điều phối

Đọc AGENTS.md, [cleanup](../docs/BUILD_TEST_CLEANUP.md),
[plan](implement.md), [guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#ag366-375)
và [quy tắc kiểm bằng chứng](QUANTBT_AG_ROLLING_R236_R255_VI.md#kiểm-soát-bằng-chứng-vòng-này)
tại causal-execution-conformance. Đọc CHANNEL.md và CANDIDATE_AG81B_a535935.md
tại ag-coordination-79-85. Lấy chỉ thị và roster từ phiếu hiện tại.
Giữ cây AG 04e38c7, Python 3.12 -I -B, tools 43fbdf6, hai core
a535935 và ELF c5c9d637. Kiểm hash, origin và phiên bản helper.
Không đưa runtime trong cây test lên trước bản cài. Chỉ ghi test mới
ở tests/q12116 và hồ sơ riêng trong .maturin/ag-audit/rNNN/attempt-NNN
của cây AG. Giữ các lần lỗi. Không sửa runtime, Git, host, dữ liệu,
plan hay hồ sơ của Codex. Không CI, publish, live hoặc dữ liệu ngoài.

Mỗi vòng dùng fixture tổng hợp, một worker primus-build. Dùng lane probe
khi đủ dưới 1 GiB RAM, check cho suite lớn. Một job hoặc yêu cầu chờ
tại một thời điểm. Kiểm đĩa, inode và lập inventory trước khi chạy,
1 GiB tăng tối đa, giữ 5 GiB và 100.000 inode. Chỉ dọn scratch riêng
đã rà khi ngừng sử dụng. Lưu cleanup và hash sau dọn. Chờ quá 5 phút
thì báo BLOCKED, kiểm yêu cầu cũ còn sống, không xếp trùng, chuẩn bị
vòng kế tiếp. Không thay tệp đầu vào của job đang đợi.

## AG366–370 · Thứ tự trong nến và quyền thoát

| Vòng | Nguồn trong tests/q12116 và điều kiện phân biệt |
|---|---|
| AG366 | test_limit_bracket_tick_walk.py. Hai nến có cùng đỉnh và đáy, dời riêng Open qua limit khiến entry đã marketable hoặc phải đợi quay lại. So giá thực nhận, thời điểm kích hoạt con, OCO và phí của long, short trên cả hai path V4/V5. |
| AG367 | test_oco_capacity_replacement.py. Trước REPLACE có một TP partial. Giữ nguyên lượng còn lại, so FOK đúng phần dư và vượt một lot khi IOC khác cùng tranh vốn. Kiểm ID cũ, quyền SL và phần còn được giảm ở nến sau. |
| AG368 | test_seeded_trailing_retry.py. Sau khi stop khớp một phần, dời một quan sát thuận lợi qua lúc kích hoạt. Kiểm giá neo, lần chạm, phần còn lại sau phục hồi, phí và checkpoint trước lần khớp cuối. |
| AG369 | test_bar1m_rational_frontier.py. Hai mức limit cùng phần nguyên của nanosecond chạm nhưng khác phân số nếu profile biểu diễn được. Dùng Fraction từ đường giá đã khai báo. Đặt cancel trước, đúng và sau mốc nguyên. Tách mốc ghép, seal và receipt trên hai feedback. Không suy thứ tự tick thật. |
| AG370 | test_hedge_bar1m_extension.py. Khi cả hai phía có bracket, chỉ đổi mức thoát của một phía qua gap đầu phút. Kiểm chủ lệnh, phí, vị thế phía còn lại và khôi phục giữa seal và receipt. |

## AG371–375 · Chi phí, margin và portfolio

| Vòng | Nguồn trong tests/q12116 và điều kiện phân biệt |
|---|---|
| AG371 | test_definition_queue_transition.py. Sau maker partial, thay đổi lưới giá và giữ cùng chuỗi print qua reset. So amend khớp lưới mới với mức chỉ hợp lệ ở lưới cũ. Kiểm reserve và hàng đợi sau khi hủy. |
| AG372 | test_reduce_only_depth_reversal.py. Một lệnh độc lập đóng hết vị thế hoặc đảo một lot trước khi reduce-only đến. Đổi riêng thời điểm, so FOK và IOC. Theo dõi depth thực còn cho người thứ ba và realized PnL. |
| AG373 | test_fee_tier_working_cash.py. Lệnh đầu gồm hai mức và chạm bậc phí ngay giữa hai fill. Dời ngưỡng một đơn vị. Đặt vốn sao cho một nhánh không đủ cho lệnh tiếp. Kiểm volume đã commit, quyền dùng tiền, giá và phí từng mức. |
| AG374 | test_hedge_pool_queue_resync.py. Có hai chủ trong hàng sau reset. Print cũ đến trễ sau khi một chủ shrink. Dời thời điểm kinh tế qua reset mà giữ thời điểm nhận. Đối chiếu lot của từng chủ, IM, MM, phần còn giữ và checkpoint. |
| AG375 | test_portfolio_conditional.py. Portfolio target theo weight với multiplier khác 1, lot rời rạc và partial. Giữ quyền sở hữu, đổi riêng NAV sau lần admission rồi giá sau đó trong ca khác. So số lot còn lại với oracle tính ở lần đầu. Ghi CONTROLLER khi chỉ gọi resolve, muốn ghi ENGINE cần chạy route public. |

## Bàn giao

Trước từng vòng đọc lại CHANNEL, đối chiếu test cũ và chốt ba giả
thuyết, delta duy nhất, seed, profile và oracle. Phân biệt biến thực
sự đi vào request với nhãn không ảnh hưởng đầu vào. Kiểm trước, tại
và sau mốc. Tách ACK và effect khi route cho phép. Nếu không, khai
đúng giới hạn. Với checkpoint đúng receipt cuối, kiểm cả suffix rỗng.
Đọc got từ đầu ra, kiểm trường cụ thể sau đột biến trên bản sao.
Cùng cash không đủ chứng minh cùng chủ, giá hay phí. Không tính trùng
ID theo lần cài, nhãn, mutation hoặc lần chạy lại.

Ghi nối bằng flock từng START, READY, PARTIAL hoặc FINDING. Giữ
manifest, trace, workload, JUnit, số lời gọi, origin, coverage và
cleanup theo schema AG325. Chạy check_ready.py. Báo DONE cho năm
vòng đầu rồi nối tiếp AG371. Sau AG375 báo tổng từng gói và đọc
CHANNEL để nhận ASSIGNED tiếp. Không tự nghiệm thu thay Codex.
