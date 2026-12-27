# P0 · Bàn giao trước CI ngày 27/12

Codex đối chiếu ứng viên local 5c7b22ad6564a1f5e9f6efa395866299fadfe6e8,
tree 23b0f92efc9dc10af5fa4a456a85449769f65b50. Mốc W của AG là
55a5f04710658da9ee06e4526f059e526d30940a. Năm commit nối tiếp chỉ
đổi tools, tests và docs. Bản bàn giao chỉ thêm tài liệu và chỉ mục.
AG đã đồng bộ W lên `13f799e` và Codex kiểm lại tree
`20077ff10f3a7f7bec748137f365608060fba2e9`. Trên mốc này B8 đạt
268/268 hồ sơ lịch sử và P3 đạt 8/8. Chưa chạy hosted CI cho bản này.
Các hash wheel bên dưới thuộc bản kiểm local trước khi thay tài liệu
đóng gói. Xem [phạm vi công bố](../../execution_capabilities.md).

## Cách kiểm bằng chứng

[Chỉ mục từng ca và ACK](r094-paired.tsv) có SHA256
2eb1ebd6aa5881bcaf4a5f45249ef4dfaa0f1ac4916551f0c0dbb91ef48e4216.
Cột đầu là ID pytest, cột sau là số ACK trong kho local p0-preci
.maturin/p0. Kiểm cả dist.xml và rebuilt.xml cùng retained.sha của
ACK tương ứng. ACK279 so nội dung test với Git và kiểm cùng kết quả
đạt ở hai vai trò. Lượt lập chỉ mục đầu lỗi trùng tên hàm đọc log.
Lượt sau cô lập namespace của verifier rollback, giữ cả hai log.

- Tổng 1.861 ID thuộc 46 tệp test_p0_*.py. 799 từ ACK186, 730 từ
  ACK253 và 332 từ ACK273. Đây là tổng kế thừa có kiểm tra, không
  phải một lượt chạy mới. TWAP dùng runtime_pexec và sourceprep_pexec
  giữ nguyên. R094 chỉ đổi reader shared164 và kiểm thử liên quan.
- R094 kiểm thêm 139/139 trên mỗi bản (ACK277) và 120/120 với archive
  (ACK278). Trùng 72 ID nguyên văn và 10 ca command cùng nội dung
  khác tiền tố archive. Trong pilot hai mã spot, ACK275–276 xác nhận
  bộ kiểm trước sửa lọt 41 + 82 biến thể receipt IOC thoát, sau sửa
  chặn đủ và giữ hai hồ sơ gốc. Không cộng các số này vào 1.861.
- ACK183 và ACK184 kiểm hai bản cài 901 tệp, API 0.4 và ABI 0.5.
  ACK248 và ACK279 kiểm lại trao đổi checkpoint BAR1M với ACK91,
  24 trạng thái × hai chiều × hai vai trò. Chỉ áp dụng cho lịch cancel
  đã thử. Khi đổi ELF, profile, clock, dữ liệu hoặc dependency,
  đánh giá lại các ca chịu ảnh hưởng theo quy tắc kế thừa của repo.

| Artifact | SHA256 hoặc định danh ABI |
|---|---|
| Wheel core trực tiếp và dựng từ sdist | 11a342bc3dd2321e72586bb9218f1f2fa830b5921bb236bb88f967380bc33070 |
| Sdist core | 8d24088b205813837b8868d1ff5ecca4cb5a23f66dc861382cf39f4695d23ab6 |
| ELF join7 | 84a7e4d0f9fdff5e694d8156ae8b20b38a66ac8f9b9afcb0d12deefb4d009f6f |
| ABI | c7e873e3463c3f6ab7833218a02a403eb51f186e051c6e6a7827feecf54b2d5e |

## Phạm vi có thể dùng

| Hướng | Bằng chứng và giới hạn |
|---|---|
| [Arbitrage](arbitrage.md) | Kiểm package linear, lot chung, atomic và reserve spot theo thứ tự leg. Không suy ra thanh toán tùy ý giữa ví hoặc bảo đảm atomic ngoài sàn. |
| [BAR1M](bar1m.md) | Opt-in. Kiểm gap, clock hủy, kích hoạt và restore. OHLC và OLHC là hai kịch bản, không phải biên PnL. Không dùng trailing chưa hỗ trợ trên modeled path. |
| [Shared account](shared.md) | Kiểm release sau receipt, bracket tranh depth và late ACK. Không dùng lại lot trước receipt. Chưa chứng nhận mọi tổ hợp dynamic reduce và liquidation. |
| [Multi-alpha](shared.md) | Kiểm phân bổ và liquidation theo profile shared. Không suy ra alpha_portfolio tự thanh lý từ tín hiệu breach. |
| [Options](other.md) | Kiểm phí, IM mô phỏng khi bán và trả depth sau reject. Chưa chứng nhận công thức venue. |
| [WFO](other.md) | Kiểm funding cutoff và lịch Mode 4–5 theo ACK258. Không mở rộng sang mọi môi trường hoặc công bố tốc độ. |
| [RI](other.md) | Đọc payment theo clock và receipt. Chưa cấp RI-10 production hay mở holdout. |
| [APF](other.md) | Oracle return và tuổi mark theo lịch đã ghim. Không suy diễn chỉ số khi thiếu valuation. |
| [Nautilus](other.md) | Đối chứng multiplier và admission theo profile. Quan sát breach ở Close không chứng minh thanh lý intrabar. |

## Điều kiện chuyển bước

R024 đã kết thúc với lỗi trên mốc cũ. Giữ kết quả gốc. ACK260 kiểm
91 ca trên nguồn kế tiếp. Với diễn tập lịch sử ACK229, ACK257 tìm
thấy cùng ID đạt ở hai vai trò cho 217 lỗi và 382/529 ca bỏ qua
theo các profile riêng. 147 ca còn lại chưa có bằng chứng tương đương.
Không đổi trạng thái của lượt cũ. Transport lịch sử chỉ đối chiếu
3.353/3.366 pin, tám thay đổi môi trường và năm nguồn ngoài chưa xác minh.
Đối chiếu SHA/tree sau đồng bộ, kiểm các thay đổi mới và giữ cổng
CI riêng. Không dùng báo cáo này để chứng nhận paper/live hoặc phát hành.

## R024–R036 · Đối chiếu cuối trước CI

ACK282 xác nhận R024 chạy trên 54b269ebb46abf5f0238e4297d504f7473918762,
tree 11f7ad72c2c27dcda3cbb57cb38d32e0c3ff537b. Đã sửa lỗi sao chép SHA
trong [sổ R024](cross-review.md). Log gốc không đổi, runner trả 1.

| Vòng | Kết quả có thể kiểm lại |
|---|---|
| R024, R026 | [91 ID kiểm nguồn và API](r024-successors.tsv) gồm 85 ID đỏ ban đầu (42 sai đường dẫn, 5 lỗi setup do đường dẫn, 38 sai nội dung), bốn ca sau ghép và hai API. Mỗi ID có một PASS ở mỗi XML ACK260. Giữ nguyên lỗi gốc. |
| R025, R027 | Nautilus chỉ quan sát breach trên các tuyến đã nêu. Phân biệt lệnh khớp với cơ chế tự thanh lý. |
| R028–R029 | Xác nhận quan hệ tổ tiên qua 209b746, 977234f, 60984cf, 55a5f04 và 3714eff. Dùng cặp ACK183 cho runtime đã ghép. |
| R030, R035 | [51 chữ ký route](ack152-routes.tsv) khớp ACK188. 30 GREEN, 12 GREEN_PARTIAL, 9 SUPPORT_NO_LEDGER theo v10. ACK188 có 89 ID đạt mỗi bên cho 12 route partial, tách khỏi 91 ca ACK260. Số 0 ở cột cuối nghĩa là ngoài lựa chọn này. |
| R031–R032 | Giữ biên nhận cleanup và artifact local, không gộp với hosted. Rollback chỉ theo 24 trạng thái BAR1M trên cùng ELF. |
| R033–R036 | Giữ ma trận gốc 23 hàng của AG tại 60984cf với 11 PASS, 6 INHERITED, 6 OPEN. ACK260 kiểm nguồn kế tiếp. Các ca M1 joint166 và G4 ingress chỉ kế thừa đúng profile archive. QMS08 dùng proof ACK201 của build riêng. |

G1 chỉ xác nhận quan sát margin. G2 giữ phạm vi slippage đã công bố.
G3 tách offline khỏi môi trường khóa phiên bản. G4 không suy từ
guard lịch sử sang mọi nhánh risk hiện tại. G5 giữ đối chứng nội bộ
riêng vì chưa tái hiện lỗi kinh tế qua API công khai. G6 chỉ xác nhận
cleanup. Chưa có quyết định chứng nhận phát hành.

Để kiểm lại archive từ thư mục gốc của worktree ứng viên, dùng
`python3 -B tools/verify_core_archive_receipt.py --commit "$(git rev-parse HEAD)" --tree "$(git rev-parse HEAD^{tree})" --evidence-root "$EVIDENCE_ROOT" --receipt "$RECEIPT"`.
EVIDENCE_ROOT là repo QuantBT chứa các worktree trong upgrade/local.
RECEIPT là hồ sơ local đã đối chiếu cho chính SHA và tree cần kiểm.
Nếu đổi SHA, xác minh lại source của từng node, XML và custody trước
khi nhận kết quả. Không thay hash bằng tay để vượt guard.
