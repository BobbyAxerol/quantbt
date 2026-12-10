# MAC V0.5 · P04 · Vòng đời lệnh, depth và reserve

**P04-01–06 đạt local.** Q121 matcher và OMA order profile xác nhận
**252/252 ca mỗi vai trò** trên core/ELF P02, test SHA `dfdfdfc`.
Kế thừa ca lifecycle R3-B trên cùng bytes từ P03.
[Guide P04](../../../../upgrade/local/QUANTBT_PORTFOLIO_AND_MULTI_ALPHA_CAPITAL_EVIDENCE_V0_5/QUANTBT_PORTFOLIO_AND_MULTI_ALPHA_CAPITAL_UPGRADE_V0_5_VI.md#10-p04--single-order-matching-and-complete-lifecycle) ·
[Receipt P04](receipt.json) · [Receipt P03](../p03/receipt.json)

| WP | Kết quả và scope |
| --- | --- |
| P04-01 | Route MARKET/LIMIT/STOP, GTC/GTD/IOC/FOK kiểm theo clock và mô hình depth được khai. Ca STOP_LIMIT kiểm trigger độc lập với giá đủ điều kiện khớp. |
| P04-02 | Ask 2@100, 3@101, 4@102. Buy 4 gồm 2@100 và 2@101, phí 0,402, quote 1.597,598. IOC6 limit101 khớp 5, phí 0,503, hủy phần dư 1 và giữ quote 1.496,497. |
| P04-03 | Cancel/amend/replace kiểm remaining quantity, quyền sở hữu OCO và thứ tự touch. GTD kiểm trước, tại và sau expiry theo route. Cold restore giữ đúng revision đang chờ. |
| P04-04 | Actual parent fills quyết định lượng protection. Reduce-only giữ owner và side. Trailing có đường giá và frontier riêng. OCO ordinary và protective có đối chứng riêng. |
| P04-05 | Post-only/STP, BBO, chase và iceberg theo policy đã khai, gồm quote cũ, routing không hỗ trợ và request lỗi. |
| P04-06 | FOK6 limit101 giữ quote 2.000, phí 0, reserve 0 và depth chưa dùng. FOK5 theo sau nhận đủ 5 lot. So reserve/terminal state với receipt đến muộn và cold restore. |

Các kết quả mô phỏng native giữ declared depth, ưu tiên và fee. Claim
queue và calibration venue tiếp tục theo authority của profile.
Cleanup thu hồi **57.593.856 byte** và đối chiếu lại 31 file.
[Ca literal và rollback](../../../../tests/test_mac_p04_depth_gates.py) ·
[Biên nhận cleanup](../../../../.maturin/mac-v05/gate-s/p04/cleanup.json)
