# Goal quantbt-ag346-355

Sau DONE AG336–345 và ASSIGNED, nối ngay hai gói năm vòng.
Đọc [phiếu trước](QUANTBT_AG_ROLLING_R336_R345_VI.md),
[quy tắc](QUANTBT_AG_ROLLING_R236_R255_VI.md), [unified plan](implement.md),
AGENTS.md và runbook cleanup. Giữ nhánh AG 04e38c7 và fixture tổng hợp.
AG tiếp tục đối chứng trên **a535935**, tools 43fbdf6, ELF c5c9d637,
hai wheel cũ đã ghim. Codex chịu trách nhiệm kiểm lại ứng viên sửa.
Đã biết lỗi distinct levels có cùng fraction trong V4/V5 trên bản này.
Không tính lại phát hiện đó. Dùng mức cách nhau ít nhất một tick rõ ràng.

Một worker primus-build. Probe dưới 1 GiB, check cho suite lớn, báo
BLOCKED sau 5 phút chờ rồi chuẩn bị fixture khác. Dư 5 GiB và 100.000
inode, tối đa 1 GiB tăng mỗi vòng. Ghi inventory trước, cleanup sau.
Không đổi runtime, Git, artifact gốc, tải data, chạy CI hoặc phát hành.

Đọc CHANNEL trước từng vòng. Ghi START cùng ba giả thuyết và oracle.
Kiểm trên đúng tên helper trong tests/q12116 dưới đây, phân biệt trùng
hồi quy. Ghi nhận cả thời điểm thực tế lẫn tham số yêu cầu, kiểm trực
tiếp payload để không nhầm leg với bar. Một thay đổi độc lập mỗi cặp.
Đổi đúng một trường trên **kết quả thực** để thử comparator. Gắn guard
cho điều kiện không hỗ trợ. Nếu thiếu trục bắt buộc, báo PARTIAL kèm
điểm thiếu. Gửi FINDING ngay nếu có ca sai. Phân biệt lỗi harness.

## AG346–350 · Khớp và bảo vệ phần dư

| Vòng | Module và phép phân biệt |
|---|---|
| AG346 | test_owned_amend_trigger_boundary.py. Dời riêng thời điểm yêu cầu dời stop sau partial TP qua lần gap. So lệnh đúng chủ với ID đúng nhưng sai book. Đối chiếu phần đã đóng, mức đang giữ và phí. |
| AG347 | test_protection_after_parent_change.py. Sau partial parent, hoán đổi ACK hủy với report fill đến muộn, giữ thời điểm khớp kinh tế. Đối chiếu lượng con còn được giảm và ledger trước lẫn sau receipt. |
| AG348 | test_trailing_reversal_reset.py. Đảo qua zero với phần mở mới khác phần đóng. Dịch riêng cực trị trước reversal trong khi phần sau giữ nguyên. Kiểm mốc neo, phí hai phía và lần chạm ở bar sau. |
| AG349 | test_owned_stop_gap_recovery.py. Hai chủ có TP giống giá. Một stop đã kích hoạt nhưng chưa khớp hết. Tách hai lần hồi bằng một bar không volume. Đổi duy nhất lượng hồi đầu, kiểm ai còn quyền OCO và giá từng fill. |
| AG350 | test_protection_revision_cutoff.py. Sau partial và AMEND bị từ chối, terminal đến hai lần. Thay riêng leaves trong bản thứ hai rồi thay mốc nhận ACK. Đối chiếu lượng được phép tiếp tục bảo vệ và lỗi chính xác. |

## AG351–355 · Thời điểm tài khoản thay đổi

| Vòng | Module và phép phân biệt |
|---|---|
| AG351 | test_protection_maintenance_race.py. GTC hết hiệu lực hoặc bị hủy sát IOC thanh lý. Thêm một thời điểm không có depth. Chứng minh lần thử sau dùng cơ hội mới, kiểm restore ở hai phía cut. |
| AG352 | test_protection_cash_partition.py. Chia exit làm ba phần. Cho TP cuối bằng lượng dư và lệch một lot. Tính lại tổng fee, realized và reserve sau từng lần khớp và sau khi stop giành phần dư. |
| AG353 | test_physical_action_hedged_expiry.py. Hai phía expiry có payable riêng. Đổi tỷ giá sau khi tất toán rồi đổi đúng tỷ giá lúc trả. Kiểm tài sản, tiền và định danh posting từng phía qua restore. |
| AG354 | test_oma_bar1m_funding_episode_custody.py. Fixing đến sau fill, report funding và fill hoán đổi quan hệ với seal. Giữ bill kinh tế. So ảnh client trước và sau thời điểm nhận cuối, cả hai feedback. |
| AG355 | test_working_venue_funding.py. Sau khớp một phần, thay riêng index sang sát hai bên tier rồi hủy phần chưa khớp. Đối chiếu IM, MM và số lot được tính funding. Tách venue và side. |

Q121 giữ matching, funding và ledger. OMA giữ quyền bảo vệ và margin.
RI kiểm ảnh tại receipt. Chốt từng vòng ngay khi xong. Dùng schema
AG325 và check_ready.py với nguồn, manifest, JUnit, workloads, trace,
origin và cleanup. Giữ lượt lỗi kể cả lỗi harness. Xác định quy tắc
làm tròn theo hợp đồng trước khi tính oracle. Không thay kỳ vọng theo
kết quả đang chạy. Dùng tình huống mới so với archive. Báo READY hoặc
PARTIAL qua flock ngay từng vòng, DONE kèm coverage mỗi năm vòng.
Đọc lại CHANNEL, nối việc đã giao, không tự đổi pin hoặc commit.
