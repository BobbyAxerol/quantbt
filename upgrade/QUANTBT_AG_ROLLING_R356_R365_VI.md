# Goal quantbt-ag356-365

Nối AG346–355 theo chỉ thị bàn giao từng vòng của Bobby. Dùng một
phiên AG cho hai gói năm vòng. Xem [phiếu trước](QUANTBT_AG_ROLLING_R346_R355_VI.md),
[giao thức](QUANTBT_AG_ROLLING_R236_R255_VI.md), [kế hoạch](implement.md),
[guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#ag356-365),
AGENTS.md và [cleanup](../docs/BUILD_TEST_CLEANUP.md). Đọc bản trong
worktree causal-rolling-audit khi các link chưa có ở cây AG.

## Đầu vào và quyền

Đọc CHANNEL.md và CANDIDATE_AG81B_a535935.md tại ag-coordination-79-85.
Giữ worktree AG 04e38c7, hai vai trò core a535935, tools 43fbdf6,
native ELF c5c9d637. Chỉ dùng dữ kiện tổng hợp offline và module có sẵn
trong tests/q12116 tại cây AG. So với kho upgrade/ag_cases của Codex
trước khi tính ca mới. Không tái báo lỗi đã biết khi hai mức V4/V5 rơi
vào cùng phân số làm tròn. Codex kiểm riêng trên bản mới.

Dùng primus-build, một worker, probe cho phép kiểm nhỏ dưới 1 GiB,
check cho suite lớn. Không chạy nhiều lane đồng thời. Dư 5 GiB và
100.000 inode, tối đa 1 GiB tăng mỗi vòng. Lập inventory, giữ source,
artifact và bằng chứng kể cả lỗi. Chỉ dọn scratch đã xác nhận. Khi
chờ quá 5 phút báo BLOCKED, giữ một yêu cầu rồi soạn ca tiếp. Không
sửa host, runtime, plan, Git hay tác vụ Codex. Không CI, push, live,
dữ liệu ngoài hay phát hành.

## AG356–360 · Tranh quyền khớp và thanh khoản

| Vòng | Nguồn và đối chứng |
|---|---|
| AG356 | test_owned_partial_priority.py. Sau TP một phần, hai chủ cùng tên nhóm. Đổi riêng tỷ lệ lot của chủ còn lại, sửa đúng một nhánh. Thu ID con, quyền giảm và phí từng bên ở trước và sau stop. So V4/V5 Python và Rust, cả long và short. |
| AG357 | test_literal_fok_chase.py. FOK xuyên hai mức trong limit rồi IOC cùng book. Dời đúng một lot qua limit, giữ tổng depth. So trường hợp thiếu 1, vừa đủ và dư 1. FOK thất bại phải trả cả depth, reserve và phí. Xác nhận IOC dùng được phần còn lại. |
| AG358 | test_algorithm_feedback_budget.py. Với slicing TWAP, cắt phiên sau lần khớp cuối của child nhưng trước ACK hủy. Chỉ dời receipt qua cadence. Kiểm lệnh con kế tiếp, phí, lịch deadline và remaining theo incremental hoặc cumulative hợp lệ. |
| AG359 | test_fee_schedule_maker_clock.py. Hai print cùng lệnh resting, fee đổi ở giữa. Giữ điều kiện chạm và thời điểm giao dịch, chỉ dời effective của schedule qua print thứ hai. So một lệnh bị chia và hai lệnh độc lập theo mức phí tối thiểu. |
| AG360 | test_order_depth_cash_path.py. Sau partial maker, amend thành taker tranh mức cuối với IOC của chủ khác. Dời thời điểm hiệu lực qua IOC, cố định ACK nếu hợp đồng cho phép. Dựng lại từng lot, phí hai vai trò và phần còn giữ sau cancel. |

## AG361–365 · Quyền thanh lý và số dư sau khôi phục

| Vòng | Nguồn và đối chứng |
|---|---|
| AG361 | test_hedge_pool_manual_frontier.py. Khi giảm thủ công khớp một phần trước cưỡng chế, thay đúng giá mức thứ hai để một trường hợp hết breach. Kiểm mandate còn quyền sau fill đầu, phần depth còn lại và book đối diện. |
| AG362 | test_funding_without_depth.py. Cho hai fixing cách nhau một khoảng không depth. Chỉ đổi chiều rate kỳ hai từ debit sang credit. Kiểm lot tại từng fixing và lệnh đang chờ khi giá hồi trước quote. Tách trigger, ưu tiên stop và fill thực. |
| AG363 | test_paid_expiry_correction_composition.py. Trộn khoản đã trả và trả một phần rồi sửa claim sau lần tách lịch sử thứ hai. Đổi riêng số tiền đã trả của một chủ, kiểm claim còn lại và đồng tiền của từng posting. Thử gửi lại revision cũ trong đối chứng âm. |
| AG364 | test_oma_bar1m_coherent_cross_market.py. Trên hai mã có mark lệch nhau, đổi riêng thời hạn mark của mã phụ qua cursor xử lý. Hoán vị thứ tự khai báo riêng. So cash, IM, MM, quyết định thanh lý ở từng mốc và sau restore, cả hai feedback. |
| AG365 | test_hedge_position_observers.py. Điều chỉnh một phía sao cho net bằng 0 nhưng hai vị thế vẫn mở. Cắt giữa hai lần nhận và sau reconnect. Kiểm gross, side keys, net, snapshot và đối chứng one-way thực sự flat. |

## Nghiệm thu

Đọc CHANNEL trước mỗi vòng. Dùng flock để gửi START, ba giả thuyết,
phạm vi và oracle tính trước. Mỗi cặp chỉ thay một biến, lưu payload,
clock gửi, hiệu lực và nhận riêng. Không gọi biến đổi đồng thời nhiều
clock là hoán đổi ACK. Đối chiếu độc lập ledger, receipt và trạng thái
trước, sau mỗi điểm cắt. Đổi một trường trên đầu ra thật để thử sức
phát hiện. Nếu route thiếu quyền hay không biểu diễn được biến, ghi
PARTIAL kèm điều kiện thiếu và guard. Không hạ oracle theo kết quả.

Dùng schema AG325, check_ready.py, ghim đúng attempt và từng hash.
Giữ JUnit, trace, workload, origin, coverage và cleanup. Tách ca mới,
hồi quy, guard và ID chỉ lặp tham số. Gửi FINDING ngay kèm repro,
READY hoặc PARTIAL ngay mỗi vòng. Sau AG360 báo DONE gói đầu rồi
nối AG361 ngay. Sau AG365 báo DONE kèm tổng hai gói và đọc CHANNEL
cho ASSIGNED mới. Không nhận thay Codex việc sửa runtime hoặc commit.
