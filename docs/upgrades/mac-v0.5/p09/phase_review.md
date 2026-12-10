# MAC V0.5 · P09 · Một financial session và single-alpha parity

**Goal.** Khóa cấu hình, registry, authority và checkpoint cho một tài
khoản linear gross thanh toán bằng đồng quote. Runtime/SDK phối hợp Q121
giữ P09-01–05 và SDK03–25. Seam private dùng
`NativeFinancialStreamSessionV2` và `FinancialOrderContext`. Scope P11 sẽ
tiếp tục tích hợp controller và public facade.
[Guide P09](../../../../upgrade/local/QUANTBT_PORTFOLIO_AND_MULTI_ALPHA_CAPITAL_EVIDENCE_V0_5/QUANTBT_PORTFOLIO_AND_MULTI_ALPHA_CAPITAL_UPGRADE_V0_5_VI.md#15-p09--one-financial-session-per-physical-account-adapter-seam-and-single-alpha-parity)
· [SDK addendum](../../../../upgrade/local/QUANTBT_PORTFOLIO_AND_MULTI_ALPHA_CAPITAL_EVIDENCE_V0_5/V05_SDK_ADDENDUM_VI.md)
· [Route/source matrix](session_capability_matrix.csv).

| WP | Bằng chứng và điều kiện |
| --- | --- |
| P09-01 | Endpoint standalone và seam dùng cùng owner native. `FinancialRequestBindingV1` và stream witness ghim request thật. Route batch giữ lifecycle riêng. |
| P09-02 · SDK03–18 | Hai form hội tụ một spec và digest. Strict schema từ chối duplicate/unknown và phiên bản ngoài v1. Ghim native ELF, descriptor, registry, exact funds, instrument identities, input và retention trước khi gọi factory. Alias trùng owner, thiếu mark, sai currency, tuple hoặc backend thì dừng trước account. |
| P09-03 · SDK19–23 | Tuple P09 chọn order có feedback theo receipt. Untyped targets, mixed V4/V5, package intents và kết quả FillReplay giữ guard ở seam. Lệnh reduce-only dùng lots và đi qua owner theo giá thực tế. Đứng ngoài khi alpha không phát thêm intent. |
| P09-04 · SDK25 | Native checkpoint tại t13 giữ partial đã ghi, cancel/funding chưa giao và cursor đang chờ. Caller payload ghim run và order owner. Token của decision cũ bị từ chối. Tiếp tục với strategy khôi phục từ bytes cho cùng ledger và receipts. |
| P09-05 · SDK20/24 | Single-alpha so từng callback, command, qty, giá, phí, funding, NAV và risk với public standalone. Hai lượt tạo hai strategy instance. Callback lỗi sau khi stage cancel giữ actual fill 3 lot và bỏ cancel chưa gửi. Đổi quote sau t16 chỉ đổi suffix. |

**Oracle.** Mở 4 lot, khớp 3 @100 trước khi hủy phần dư. Hai phí 2,
funding −3 và đóng 3 @110. Tiền trước exit 995, NAV cuối 1.023, vị thế
phẳng. Khi bỏ khả năng khớp của lệnh thoát, NAV cuối 995, giữ đúng
causal prefix. Đối chứng cùng `SEQUENTIAL_FEEDBACK` giữ exact audit IDs.
Lượt đầu dùng policy mặc định của public endpoint, khác ID sinh nội bộ
ở hai posting. Lượt so cùng policy khớp từng audit row.
[Standalone literal](../../../../tests/test_mac_p09_native_reference.py)
· [Seam và hồi quy](../../../../tests/test_mac_p09_session.py).

**Debt theo owner.** P10 cần lấy actual resources, pending completion và
receipt release theo cùng frontier từ native owner. P09 hiện giữ
received-only view. Audited stream hiện yêu cầu audit, các retention khác
giữ refusal ở seam và có điều kiện riêng tại P13. P11 cần cô lập receipt
theo alpha trong joint execution và public result. Target/package adapters
chỉ mở nếu có cùng clock và parity. Full BAR1M giữ opt-in theo profile riêng.

**Exit `LOCAL_PASS_SCOPED`.** Hai vai trò đạt **177/177 ca mỗi wheel**.
Source `16af3e773394b7c02af683b77551974283d8507b`, tree
`cdfcf31a65f796343914dc187663f5f0753c94a5`. Hai core wheel cùng SHA
`b79f6a0e019a77dd871df23db13dcc4ca8ba405eacdcce3b9bce15fb2ea84b4b`
và native ELF đã ghim từ Gate P. Cleanup thu **142.028.800 byte** và
**7.898 inode**, giữ hash **82 tệp**. [Biên nhận](receipt.json)
· [Cleanup](../../../../.maturin/mac-v05/gate-s/p09/cleanup.json)
