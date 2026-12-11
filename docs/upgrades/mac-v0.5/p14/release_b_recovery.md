# MAC V0.5 · Kiểm lại ứng viên sau lượt Native Gate đầu

**2026-12-10 UTC · `LOCAL_RECOVERY_PASS_READY_FOR_HOSTED_RERUN`.**
[Goal và scope A–E](pre_release_audit.md) · [Biên nhận A](release_a_receipt.json)
· [Biên nhận sửa và cleanup](release_b_recovery_receipt.json).

Lượt đầu ghim `4d6779c6240f5ad4927c116c9e8f1e0761541246`, tree
`5fb921631cdb3b136799cf24e2b82dd876415b59`. Native Gate CPython 3.11
và 3.13 cùng báo 10 ca thất bại trong suite hiện hành. Bản sửa khóa
sidecar ambiguity dưới cùng khóa chạy, xóa sidecar rồi mới từ chối ABI
0.4 trên đường typed. Ca đối chứng ghi sidecar thật, từ chối trước khi mở
account, đọc sidecar đã xóa và chạy lại ra đúng kết quả cũ.

Các fixture còn lại dùng khóa runner thật, đi qua public dispatch cho
tape rỗng và guard parent có calendar, chọn V2 tường minh cho đối chứng
lịch sử OCO, và truyền đúng tham số maintenance cho oracle giảm vị thế.
Ca OCO kiểm entry, giá TP, ID SL bị hủy và NAV sau phí. Hai mục hash
V3 cập nhật theo file kiểm, giữ nguyên 65 node lịch sử trong các file đó.
Harness local lưu lượt preflight bị từ chối trước khi cập nhật hai hash.
[Core CI lần đầu](https://github.com/BobbyAxerol/quantbt/actions/runs/48620405394)
· [Native Gate lần đầu](https://github.com/BobbyAxerol/quantbt/actions/runs/48620411475).

Core wheel trực tiếp và dựng từ sdist cùng SHA-256
`29e40b7cd7498b28c6f2f3d61abdcbced0e36ddbb5cc19481b579a457716ed34`,
với ELF A `83362c384d5aa883bcd18fdbf66f7d13a13be66566fa300a3417ced154e0bfe1`.
Hai bản cài sạch đạt **313/313 ca mỗi vai trò** với cùng thứ tự JUnit,
gồm 244 ca Native Event, một ca cạnh tranh trên cùng runner và 68 ca
MAC/WFO. So hash nguồn Rust trước/sau và xác minh đúng guard trên
`2560cc864dc2db3b8ae736a6c8e2ac936e440950`, tree
`6cb9ed98d60c3ef282dc7e217e89c5170458a261`. Bản dựng local dùng manifest
file từ working tree đã so byte với commit sửa. Hosted chạy lại trên
commit hồ sơ với SHA/tree ghim mới.

Ngân sách một slot `primus-build`, hai tiến trình, 3 CPU, RAM tối đa 8 GiB,
đĩa 1,5 GiB và dự phòng 5 GiB cùng 100.000 inode. Cleanup hai scratch đã xác
minh trống tiến trình, thu hồi **118.132.736 byte** và **6.601 inode**,
giữ 67 file cùng các log GitHub thất bại. Owner native/SDK giữ sidecar
theo từng request. Release owner chốt B khi cả Core và Native Gate trên
ứng viên kế tiếp đều xanh.
