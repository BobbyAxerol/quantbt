# Antigravity · Goal quantbt-ag286-295

Bobby giao tiếp theo đợt AG276–285. Đọc trước khi hoàn thành gói
hiện tại. Chỉ bắt đầu AG286 sau ASSIGNED, đã xử lý REVIEW liên quan
và ghi DONE tổng AG276–285. Không mở thêm phiên khi phiên cũ còn chạy.

## Hợp đồng bàn giao

Tuân thủ [toàn bộ quy tắc, pin và tiêu chí của phiếu trước](QUANTBT_AG_ROLLING_R276_R285_VI.md),
[quy tắc chung](QUANTBT_AG_ROLLING_R236_R255_VI.md), [kế hoạch](implement.md),
AGENTS.md và cleanup của hai worktree. Làm trong ../ag-audit-79-85
tại 04e38c7. Dùng runtime a535935, tools 43fbdf6 trên 4d060b0,
hai wheel offline và ELF c5c9d637 theo SHA đầy đủ của phiếu trước.
Đọc CHANNEL.md có khóa và GOAL_AG286_295_VI.md ở ../ag-coordination-79-85.
Ghi kênh bằng flock. Giữ nguyên mọi attempt. Một worker primus-build,
probe khi dưới 1 GiB, check khi cần, chờ quá 5 phút báo lại. Tối đa
1 GiB đĩa mỗi vòng, dự phòng 5 GiB và 100.000 inode. Không build mới,
sửa Git hoặc engine, CI, phát hành hay sử dụng dữ liệu ngoài.

Mỗi vòng ghi ba giả thuyết trước chạy. Chỉ thay một điều kiện khi
lập đối chứng. Tính độc lập từ tape trước khi đọc output. Cố tình
thay đúng một trường trên bản sao kết quả thật, giữ kết quả đỏ và
ID sai đầu tiên. Nếu chỉ chạy lại fixture cũ, ghi REGRESSION.
Không coi kiểm bảo toàn tổng là bằng chứng thứ tự từng fill. Ghi
PARTIAL và guard nếu thiếu khả năng ghép. Kiểm một dòng workload thật
cho mỗi ID trên từng wheel, cả guard. Ghi hash thật cho wheel, test,
test_copy, ELF, bộ công cụ, kèm JUnit, call trace, origin, manifest
và cleanup như gói AG276–280. Giữ nguyên schema và khóa rounds_ag286_290
và rounds_ag291_295. Codex kiểm độc lập, tích hợp test vào Git và
xử lý lỗi runtime. Báo FINDING ngay khi tái hiện.

## AG286–290 · Matching và phục hồi

Đọc các module sau trong tests/q12116 tại pin. Q121 giữ khớp và sổ
tiền, OMA giữ mô hình giá, độ sâu và quyền bảo vệ.

| ID | Phép phân biệt |
|---|---|
| AG286 | test_reopen_stop_checkpoint.py. Sau stop partial và REPLACE bị từ chối, dùng lại alias cũ để hủy trước hoặc đúng lần giá quay lại. Đối chứng hủy bằng ID thay thế chưa từng được nhận. So trigger, phần còn lại, phí, NAV và restore trước/sau reject. |
| AG287 | test_late_print_reserve_frontier.py. Một print kinh tế đến trước khi phong tỏa được giải tỏa nhưng đến máy sau đó. Thử chia thành hai print ngăn bởi lần giải tỏa. Đo lượng tiêu thụ theo ID và maker fee trên từng fill, có và không có cancel. |
| AG288 | test_seeded_bar1m_funding_arrival.py. Dời fixing qua lần chạm thứ hai sau khi TP partial. Giữ nguyên lịch payment rồi đổi riêng clock nhận. So lot tính phí funding, cash, reserve và quyền giảm khi mandate đã xếp lịch, cả hai feedback. |
| AG289 | test_hedge_pool_queue_resync.py. Hai lần mất sequence, xen print hợp lệ rồi retry cùng trade ID trong epoch kế. Dùng cùng giá khác lượng trước hàng. Kiểm retry có được nhận theo phạm vi ID đã khai báo, không tiêu hai lần cùng nguồn. |
| AG290 | test_joint_stress_frontiers.py. Hai kịch bản gần hòa đổi thứ tự sau một IOC. Đổi thứ tự khai báo và giá một tick, giữ mọi yếu tố khác. Đối chiếu từng kịch bản, shortfall từng ví, quyền của IOC kế tiếp và ngắt phiên giữa hai lần xét. |

## AG291–295 · Accounting và lịch sử

Q121 giữ posting, portfolio giữ phân bổ, RI giữ thời điểm đọc báo cáo.

| ID | Phép phân biệt |
|---|---|
| AG291 | test_shared_basis_competition.py. Ba chủ cùng mã, hai giá vốn và một chủ đã flat trước khi phí đến. Đổi riêng receipt. Đối chiếu số lượng từng chủ, phí, realized trên giá vốn vật lý, tổng PnL và NAV khi thứ tự owner đảo. |
| AG292 | test_spot_fee_debt_frontier.py. Rebate bằng base đúng một đơn vị cuối để trả lãi, cùng lúc turnover thị trường khác làm đổi tier. Đảo thứ tự nguồn hợp lệ. Chốt debit nào được tài trợ, số dư, tier và depth còn lại. |
| AG293 | test_shared_spot_correction_batch.py. Hai thành viên dùng cùng ví, correction thứ ba sai phí một đơn vị. Đổi thứ tự, đối chứng bỏ cả batch rồi retry đúng. So từng hold, cash, ID đã dùng và revision sau restore. |
| AG294 | test_inverted_correction_receipts.py. Phí đến trước fill, correction đến giữa hai lần ACK, cancel đã hiệu lực. Hoán đổi riêng clock nhận và thử trùng ID cùng/khác nội dung. Đối chiếu causal prefix, available, report, phí và terminal cả hai feedback. |
| AG295 | test_expiry_correction_composition.py. Sửa một chân đã expiry rồi đổi FX ngay trước/sau lần trả thứ hai. Phân tách economic, payment và receipt, đối chiếu debt, NAV và báo cáo từng ví sau hai lần handoff. Ghi rõ giới hạn nếu route chỉ cho một settlement. |

Ghi START và DONE từng gói. Sau AG290 chuyển ngay AG291 nếu không
có HOLD. Sau AG295 xử lý REVIEW rồi ghi DONE tổng và đọc lại kênh.
Chỉ đi tiếp khi đã có ASSIGNED mới. Không thay đổi các seal cũ.
