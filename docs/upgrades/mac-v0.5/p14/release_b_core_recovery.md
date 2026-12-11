# MAC V0.5 · Phục hồi Core CI trước hội tụ

**2026-12-10 UTC · `LOCAL_CORE_RECOVERY_PASS_READY_FOR_HOSTED`.**
Core CPython 3.12 và 3.13 của lượt đầu báo cùng **99 selector trên
34 file**. Mọi selector báo đỏ trong hai log đã có JUnit đạt. Lượt
bổ sung giữ nguyên ID và đạt 101 ca. Các lượt đối chứng callback,
chronology, tài liệu và inventory đạt 407 và 41 ca tương ứng.
[Gate A–E](pre_release_audit.md) · [Receipt](release_b_core_receipt.json)
· [Core lượt đầu](https://github.com/BobbyAxerol/quantbt/actions/runs/48620405394).

| Owner | Kết quả |
| --- | --- |
| **Q121 financial transport** | Dò capability hedge chỉ đọc record đã định kiểu. Header chuyển đúng payload, kể cả record loại sai chưa được walk. Kiểm component từ chối sai kiểu; hedge thật, receipt, margin và restore vẫn chạy theo contract đã công bố. |
| **Q121/OMA execution** | Các fixture chronology, OCO, runner lock, observed-close, maintenance và buffer qua cutoff dùng đúng owner. Nautilus đã đối chiếu tám intent duy trì target và bốn lần đổi target. Lịch funding rỗng ghi zero rate và zero mask, còn rate dư bị từ chối. |
| **Q121 WFO/APF và RI** | Phí và slippage mâu thuẫn bị từ chối trước preparation và optimizer. Archive provider giữ trial retention, readback định kiểu theo position side. Oracle live giữ NAV ở ca thanh lý và đánh dấu phần sau ngưỡng không khả dụng. Phép so M5-12 lịch sử chạy trên hai bản nguồn đã ghim. |
| **MAC SDK và tài liệu** | Inventory ghi đúng quyền ghi sổ native của MAC và alias WFO. Kiểm Markdown liên kết công khai, số dòng nguồn và path ra ngoài repo. Unified journal giữ 525 liên kết receipt local nguyên văn. Release notes công bố đúng version và phạm vi. |

Hai bản cài CPython 3.12 đạt **141/141 ca mỗi vai trò**, cùng roster
JUnit và ELF `83362c384d5aa883bcd18fdbf66f7d13a13be66566fa300a3417ced154e0bfe1`.
Wheel trực tiếp và từ sdist cùng SHA-256
`a470f10826e9acebc9041432d808da11d6c9c38869074084b0bee185d7dfcd1e`.
Nguồn đã ghim qua guard trên `b9268273b5ec50994ca1ff502db985e6b74bdde2`,
tree `b015fa944680c5e554a0214fe07fbb2a4ca38b9b`. Manifest runtime của
wheel khớp nguồn đã commit. Rust và ELF local giữ đúng bản Release A.

Cleanup bốn scratch đã xác minh thu hồi **180.486.144 byte** và
**9.424 inode**, giữ JUnit, wheel, sdist, log lỗi, hash và receipts.
Dự phòng 5 GiB và 100.000 inode. Core và Native Gate sẽ chạy lại trên
SHA/tree của commit hồ sơ. Native Gate xanh trên `4902587` là bằng
chứng của ứng viên trước, giữ riêng theo lineage.
[Native Gate ứng viên trước](https://github.com/BobbyAxerol/quantbt/actions/runs/48624666387).
