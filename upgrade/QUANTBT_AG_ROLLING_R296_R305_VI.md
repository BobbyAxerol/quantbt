# Antigravity · Goal quantbt-ag296-305

Tiếp tục sau khi xử lý REVIEW và ghi DONE tổng AG286–295. Chỉ bắt đầu
sau ASSIGNED trên kênh. Đọc [hợp đồng trước](QUANTBT_AG_ROLLING_R286_R295_VI.md),
[các quy tắc gốc](QUANTBT_AG_ROLLING_R236_R255_VI.md), [kế hoạch](implement.md),
AGENTS.md và cleanup của cả hai worktree. Tuân thủ quy tắc của hai phiếu.
Không đổi worktree AG 04e38c7, runtime a535935, tools 43fbdf6 trên
4d060b0, hai wheel và ELF c5c9d637. Một worker primus-build, probe dưới
1 GiB hoặc check khi cần, báo sau 5 phút chờ. Dự phòng 5 GiB và 100.000
inode. Tăng tối đa 1 GiB mỗi vòng. Giữ ca lỗi và seal. Không build mới,
Git write, CI, push, phát hành hay dữ liệu ngoài.

Đọc CHANNEL.md và GOAL_AG296_305_VI.md trong ../ag-coordination-79-85.
Ghi START, FINDING khi tái hiện, DONE, REVIEW qua flock. Giữ schema
rounds_ag296_300 và rounds_ag301_305. Mỗi ID có một hàng workload thật,
kèm JUnit, trace, origin, nguồn và bản sao, SHA256, cleanup. Mỗi vòng
ghi ba giả thuyết trước chạy. Tách mới, hồi quy và guard. Một mutation
mỗi lần trên bản sao kết quả thật, ghi trường sai đầu tiên. Tính từng
ví, từng chủ và thời điểm trước khi đọc kết quả. Dùng PARTIAL khi chưa
tái hiện được điều kiện phân biệt. Tất cả module dưới tests/q12116
trong worktree AG. Nếu giống ca cũ, thêm yếu tố phân biệt và control.

## AG296–300 · Lệnh và giới hạn khớp

| ID | Phép kiểm độc lập |
|---|---|
| AG296 | test_oco_capacity_replacement.py. Hai nhóm trùng tên, một leg khớp partial. FOK thay thế thiếu một lot và bị từ chối. Rút IOC tranh depth sau khi từ chối. Kiểm leg cũ và peer nào còn quyền trên lần chạm sau. |
| AG297 | test_owned_amend_trigger_boundary.py. Thay policy riêng một book khi hai book có cùng giá trigger. Dời ACK qua một tick, chỉ book được chỉ định có thể đổi. Kiểm phần market đã kích hoạt chưa có lượng. |
| AG298 | test_trailing_split_parent_recovery.py. Khớp cha lần hai khi con vừa khớp một phần. Đổi riêng giá fill thứ hai hoặc đảo hai lần quay đầu sau đó. Tính extreme, trigger, phí và lượng con được phép đóng. |
| AG299 | test_depth_quote_fok_residual.py. FOK chi hai mức giá, còn thiếu một đơn vị phí trên mức thứ hai. Chạy IOC lấy đúng mức thứ hai làm đối chứng. Kiểm rollback cả hai mức và ví, đảo thứ tự owner. |
| AG300 | test_reduce_only_depth_reversal.py. Lệnh giảm bị trễ qua hai lần đổi dấu, vị thế cuối cùng phía cũ nhưng thuộc lần mở mới. Phân biệt quyền theo vị thế và theo lệnh, kiểm restore trước từng lần đổi dấu. |

## AG301–305 · Tài khoản và báo cáo

| ID | Phép kiểm độc lập |
|---|---|
| AG301 | test_shared_spot_quote_wallets.py. Hai quote book tranh một base, lãi chạm quantum mới cùng lúc lệnh cũ giải tỏa. Đối chiếu trước và sau clock hiệu lực, khoản được bán và từng ví. |
| AG302 | test_cross_asset_funding_frontier.py. Hai mã có funding trái dấu. Dời một receipt qua lần đặt lệnh phụ thuộc vốn, giữ thời điểm ghi sổ. Tách client view, sức mua và số lot tại fixing. |
| AG303 | test_amended_reversal_journal.py. Thay lượng sau partial để phần dư đúng bằng lượng đóng hoặc vượt một lot. Áp phí tối thiểu nếu hỗ trợ, đối chiếu phí đóng/mở từng episode sau replay. |
| AG304 | test_option_lifecycle_target_audit_closure.py. Cùng snapshot khi giá bằng strike, đổi riêng lượng quote trước và sau correction. Đo lượng đã tiêu, phí, claim và quyền retry sau expiry. |
| AG305 | test_algorithm_quote_commitments.py. Sau hai fill giá khác nhau, hạ cap về đúng mức đã chi hoặc thấp hơn một đơn vị. Cancel rồi thử dùng lại tiền trước và sau receipt. Tách cam kết quote, số lot và chi phí thực. |

Q121 giữ matcher, ledger và replay. OMA giữ profile, clock và quyền khớp.
Portfolio giữ phân bổ, RI giữ readback. Codex nghiệm thu, sửa runtime
nếu có lỗi và commit. Sau AG300 đi thẳng AG301 nếu không HOLD.
Sau AG305 xử lý REVIEW, ghi DONE tổng, đọc lại kênh và chỉ tiếp tục
khi có ASSIGNED mới.
