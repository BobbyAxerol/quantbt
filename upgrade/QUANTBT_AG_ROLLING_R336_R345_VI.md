# Goal quantbt-ag336-345

Sau DONE AG326–335 và ASSIGNED, nối ngay hai gói năm vòng.
Đọc [phiếu trước](QUANTBT_AG_ROLLING_R326_R335_VI.md),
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

## AG336–340 · Quyền khớp theo thời gian

Q121 giữ matching, OMA giữ profile, RI đọc clock.

| Vòng | Module và phép phân biệt |
|---|---|
| AG336 | test_gap_linked_orders.py. Stop-limit kích hoạt sau gap, khớp lại hai phần ở hai giá. So TP ở giữa hai fill với cùng TP trước fill đầu. Kiểm quyền thoát từng phần, dư parent và peer. |
| AG337 | test_oco_capacity_replacement.py. Một peer đã khớp một phần. REPLACE FOK nhắm alias đã mất quyền trước hoặc sau khi peer nhận fill. Đối chiếu đúng mã reject, giá và lượng còn lại cho một IOC khác chủ. |
| AG338 | test_minute_protection_gap_competition.py. BAR1M có stop đã kích hoạt, cạn lượng rồi hồi qua TP. Chỉ đổi liquidity của phút trung gian. Giữ close hai đầu, kiểm quyền sau restore ở từng seal với hai feedback. |
| AG339 | test_reconnect_receipt_depth.py. Reset hai book lệch nhau, kết hợp quote cũ đến muộn và hủy đang chờ. Đổi riêng epoch một mã, kiểm cash dùng chung, độ mới book kia và lệnh thực sự còn sống. |
| AG340 | test_algorithm_depth_age.py. Giá tốt nhất hết hạn, mức hai còn mới. Đổi riêng kích thước ở mức không được chọn, sau đó đổi clock của mức được chọn. So reference, phí và trạng thái con native/client. |

## AG341–345 · Quyền sử dụng vốn

Q121 giữ sổ, OMA giữ reserve, portfolio giữ quyền từng chủ.

| Vòng | Module và phép phân biệt |
|---|---|
| AG341 | test_trailing_split_parent_recovery.py. Phần parent thứ hai đến đúng lúc trailing kích hoạt với một lot. Đổi thứ tự có thẩm quyền, giữ tổng giá trị vào, kiểm mức neo, phần còn lại và phục hồi. |
| AG342 | test_spot_liquid_owned_reduction.py. Phí base tối thiểu với khoản nợ cùng đồng. Chia bán thành hai lệnh, chèn trả lãi giữa hai lần, so đủ và thiếu một đơn vị. Không cho phép bán base nợ. |
| AG343 | test_hedge_pool_depth_cost.py. IOC sau funding với hai bậc depth. Chuyển đúng một lot từ mức đầu sang mức sau, tách tác động chi phí với thay đổi quota forced. Tính lại MM và kiểm phía đối diện. |
| AG344 | test_shared_joint_split.py. Đảo tên và thứ tự hai owner khi một owner chỉ còn một lot sau giảm. So phần phí dư, quyền đóng sau maintenance và tổng sổ vật lý. Giữ riêng điều kiện làm tròn. |
| AG345 | test_revision_ledger_boundaries.py. Sau partial, giảm rồi tăng qty quanh funding khi đổi epoch. Dịch riêng mốc đổi epoch, kiểm tiền giữ cũ, IM, phí, cash và restore ngay trước revision cuối. |

Dùng schema AG325 với SHA đầy đủ. Giữ JUnit, 1:1 test_id, workload,
trace, origin, test_copy và seal. Tách các lượt lỗi và superseded pass.
Chạy check_ready.py, gửi READY từng vòng ngay sau seal qua flock.
Ghi DONE từng gói với coverage, manifest và cleanup đã đối chiếu,
không đợi Codex phê duyệt giữa các vòng. Sau DONE tổng đọc lại CHANNEL.
