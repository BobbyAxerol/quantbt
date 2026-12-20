# Antigravity · Goal quantbt-ag326-335

Bắt đầu sau DONE AG316–325 và ASSIGNED trong CHANNEL.md tại
../ag-coordination-79-85. Đọc [phiếu trước](QUANTBT_AG_ROLLING_R316_R325_VI.md),
[quy tắc chung](QUANTBT_AG_ROLLING_R236_R255_VI.md), [kế hoạch](implement.md),
AGENTS.md và cleanup của hai worktree. Giữ AG 04e38c7, runtime a535935,
tools 43fbdf6 trên 4d060b0, ELF c5c9d637 và hai wheel đã ghim. Tổng hợp
offline, một worker primus-build, probe dưới 1 GiB, check cho bộ lớn.
Dự phòng 5 GiB và 100.000 inode, tối đa 1 GiB tăng thêm mỗi vòng.
Báo BLOCKED khi chờ 5 phút, chuẩn bị fixture độc lập tiếp theo.
Không ghi Git, build lại, đổi runtime, lấy dữ liệu mới, chạy CI hay phát hành.

Ghi START, ba giả thuyết và điều kiện phân biệt trước từng vòng. Dùng
đúng tên module dưới tests/q12116 trong AG. Rà kho cả hai nhánh để
tách hồi quy. Một đối chứng đổi đúng một tác nhân và một mutation trên
kết quả thật cho mỗi giả thuyết kinh tế. Chứng minh sai ở đúng trường.
Nếu thiếu capability thì kiểm guard, ghi PARTIAL cho phần chưa làm.
Đừng tính đổi seed, bỏ bớt assert hoặc đổi tên là ca mới.

Ghi READY ngay từng vòng qua flock, không chờ Codex. Theo schema AG325,
dùng test_id, kind new hoặc regression, tag ENGINE hoặc GUARD. Ghi đủ
SHA runtime, tree, tools, origin, JUnit, workload, trace, test_copy và seal.
Đọc lại bằng check_ready.py. Giữ lượt lỗi và tách superseded_pass.
Gửi FINDING ngay khi tái hiện. Giữ lại riêng ID phụ thuộc. Sau cleanup
ghi DONE theo rounds_ag326_330 và rounds_ag331_335. Chỉ rõ nơi chứa
coverage và cleanup. Nối ngay gói sau, đọc ASSIGNED sau DONE tổng.
Codex chịu trách nhiệm chạy lại, sửa nguồn, commit local.

## AG326–330 · Khớp lệnh và quyền giảm

Q121 giữ matching và risk, OMA giữ profile, RI giữ clock.

| ID | Ca phân biệt |
|---|---|
| AG326 | test_owned_stop_gap_recovery.py. Stop A đã kích hoạt lúc không có lượng. B có TP ở lần bật lại. Chia lượng thành hai đợt, dời lần hủy A qua đợt đầu. Đo owner, giá, lượng còn lại của từng leg trên V4/V5. |
| AG327 | test_limit_bracket_tick_walk.py. Limit chạm đúng một tick sau khi đã qua TP. Đường thứ hai quay lại TP trước SL dù cùng OHLC. So long/short và ghi rõ đoạn nào thực sự sau entry, không dùng đường thiếu dữ kiện làm oracle. |
| AG328 | test_shared_ioc_capacity_clock.py. IOC đầu trả phần vốn dư nhưng đã tiêu hết một mức giá. Tách thời điểm cấp vốn và bổ sung depth cho IOC tiếp theo. Đảo riêng hai clock, kiểm cả phí tối thiểu. |
| AG329 | test_same_tick_reserve_competition.py. Maker còn một lot khi GTC khác được giảm rồi tăng lại đúng tick xuất hiện IOC. So quyền ưu tiên sau hai revision với cancel/reissue, theo từng mã và giá. |
| AG330 | test_oma_bar1m_cross_minute_maintenance.py. Trong lúc chờ IOC qua phút, thay riêng mark rồi chỉ thay depth. Chèn thời điểm hết hạn trước hoặc sau arrival 1 ns, kiểm cả hai feedback và cold restore khi đã breach. |

## AG331–335 · Tài sản phong tỏa và bút toán

Q121 giữ ledger, portfolio giữ quyền từng chủ, RI đọc đúng cutoff.

| ID | Ca phân biệt |
|---|---|
| AG331 | test_reserve_release_priority.py. Hai chủ giữ cùng base. Sửa giảm A có hiệu lực, B thử dùng phần dư trong lúc chưa nhận ACK. Hủy lệnh B và gửi lại amendment cũ của A. Kiểm quyền giữ và giải phóng đúng một lần. |
| AG332 | test_spot_protection_clock.py. Phí thu base tăng rồi giảm qua hai correction có thứ tự nhận đảo. Xen lệnh bán đúng mốc giữa hai hiệu lực. Tách quyền tại ledger và lượng client biết, giữ lịch sử sau restore. |
| AG333 | test_spot_sell_rights_after_bust.py. Bán dùng hết phần của A sau một partial của B. Bust B khi có rebate cùng đồng. So thiếu một đơn vị với đủ tiền ở từng ví, kiểm rollback retry và thứ tự bút toán. |
| AG334 | test_opposing_spot_transfers.py. Hai khoản chuyển ngược chiều qua hai wallet với refund lệch một đơn vị. Gửi trùng một leg sau restore và kiểm riêng phần tiền có thể dùng cho lệnh giữa hai receipt. |
| AG335 | test_physical_action_hedged_expiry.py. Hai phía khác lượng, funding cuối đi qua expiry trước khi có settlement FX. Thay FX sau kỳ theo từng phía, so payable, cash và quyền đóng ở từng checkpoint. |
