# MAC V0.5 · Gate P · Gói duyệt

**Đề nghị duyệt Gate P trên đúng SHA/tree được ghim trong biên nhận.**
Gate S đã được Bobby duyệt. P07 và P08 có bằng chứng installed trên
wheel trực tiếp và wheel dựng lại từ sdist với cùng native ELF.
[Biên nhận Gate P](receipt.json) · [Gate S đã duyệt](../gate-s/exit_review.json) · [P07](../p07/phase_review.md) · [P08](../p08/phase_review.md)

| Cổng | Bằng chứng cùng ứng viên |
| --- | --- |
| P00–P06 | Giữ exit, scope và hash gốc. Chạy lại roster standalone, chronology, BAR1M, lifecycle, margin, options và packages trên ứng viên Gate P. |
| P07 | Đủ 195 fixture, 274 lượt route, 66 mode/sizing, 40 lượt multiplier và 800 thuộc tính Fraction/engine trên mỗi wheel. Có sáu lượt BTC-USD/ETH-USD từ giá đóng cửa public 14 ngày trong archive và hai lượt BTCUSDT 1m với chân hedge tổng hợp. |
| P08 | Mỗi wheel chạy 60 vector conditional và 36 vector standalone trên Python/Rust, cùng 96 guard từ chối trước khi tạo account. Có ca supersession sau partial fill, sổ reserve hai mã, bốn policy shared Rust, thanh lý hai mã và đối chiếu Nautilus trong giao của hợp đồng. |
| PF10 | NAV 200 trên đường đồng bộ. Đường adverse cho NAV −40, MM 8, headroom −48. Hai fill đóng hết và một writeoff 40 được đọc từ audit của cùng ledger. |

**Scope.** Một owner trên một tài khoản linear thanh toán bằng đồng quote.
Native-currency basket spot bổ sung oracle về reserve hai mã. Helper Rust có
đường effective close và policy đã khai. Portfolio conditional có
route V4/V5 riêng. Partial liquidation V2 được nghiệm thu theo
`orders` và capacity đã khai. Full BAR1M vẫn opt-in. Multi-alpha,
margin venue rộng và paper/live giữ các điều kiện theo guide.

**Quyết định tiếp theo.** Duyệt Gate P để mở P09 và bind duy nhất một
financial session trước khi làm việc phân vốn nhiều alpha. CI và quyết
định phát hành giữ cổng riêng.
[Unified plan](../../../../upgrade/implement.md#mac-v05-p09)

**Ứng viên.** `50970b50a123861eda6110c2ff28cc696ecaccb4`, tree `5c2d753dbae0a313a491b62ad7d7b34a17f2b2fd`.
**48 WP** P00–P08 có biên nhận theo đúng cổng. Hai vai trò
đạt cùng **2.615 ca pytest phân biệt**. Mỗi vai trò chạy thêm 120 lượt
conditional, 72 lượt event standalone, 96 guard, 274 lượt close-target,
800 đối chứng thuộc tính và tám ca BTCUSDT 1m. 50 chữ ký endpoint khớp
Gate S. [Artifact và SHA](receipt.json).
