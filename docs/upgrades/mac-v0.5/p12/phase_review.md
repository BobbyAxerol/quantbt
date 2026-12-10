# MAC V0.5 · P12 · Phạm vi topology và quyền chuyển vốn

**Goal.** Giữ đúng scope P00 đã duyệt và kiểm P12-01–06, SDK45–48
qua cấu hình public. Dùng cùng hai wheel và ELF từ Gate MAC.
[Guide P12](../../../../upgrade/local/QUANTBT_PORTFOLIO_AND_MULTI_ALPHA_CAPITAL_EVIDENCE_V0_5/QUANTBT_PORTFOLIO_AND_MULTI_ALPHA_CAPITAL_UPGRADE_V0_5_VI.md#18-p12--segregated-hybrid-and-advanced-profiles-controlled-extension)
· [Scope P00](../p00/scope.json).

| Profile | Kết quả và owner |
| --- | --- |
| Hierarchy, segregated, hybrid | MAC schema và binding từ chối config lồng nhau, parent thiếu hoặc cycle, nhiều physical account và partition sai trước factory hoặc native. |
| Transfer, nhiều đồng settlement, FX | MAC từ chối các topology này. Q121 FillReplay standalone ghi source 399, destination 200, transit 100 và NAV 699 sau phí 1. Khi credit, source 399 và destination 300. Refund trả source 499. Cả hai giữ NAV 699. Destination chưa được chi transit trước credit. |
| Same-symbol và hedge | Alias dẫn cùng instrument bị từ chối trước chạy. Q121 standalone tiếp tục kiểm Long/Short, gross funding, clock và cold restore bằng ledger thực. |
| Options, inverse, PM | Profile MAC từ chối theo P00. Roster native standalone đối chiếu options lifecycle, inverse, OKX/Binance margin và joint risk của từng hợp đồng. |

**Exit `LOCAL_PASS_SCOPED`.** **141/141 ca mỗi wheel**. Có 14 ca từ
chối MAC, 8 joint regression, 21 ca transfer/FX, 97 ca advanced
standalone và một oracle V03 chính xác. WPs của MAC ghi
`EXPECTED_REFUSAL_IN_MVP` cho các profile ngoài phạm vi. Source
`747accd75afc5b92f8faab03dfc55ffa6fcc7183`, tree
`d60e3d663b1ec7850d60139123df5ee4106cd86d`. Cleanup thu **58.060.800
byte** và **2.247 inode**, giữ hash **52 tệp**. [Scope guards](../../../../tests/test_mac_p12_scope.py)
· [Oracle transit](../../../../tests/test_mac_p12_transit.py)
· [Biên nhận](receipt.json) · [Cleanup](../../../../.maturin/mac-v05/gate-s/p12/cleanup.json).

**Debt.** Chỉ mở rộng khi một tuple có owner, quyền source, chính sách
định giá, một ledger authority và oracle riêng. MAC cần chứng minh
allocation theo quyền từng book và đúng cash in transit trước khi nhận
topology mới. Q121 và OMA giữ các chứng cứ riêng cho sản phẩm standalone.
Rollback P12 dùng đúng artifact Gate MAC.
