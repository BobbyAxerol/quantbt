# Hedge cross pool, hedge BAR1M và portfolio margin

Nền `0e3e8cd`, sau R3 A–D. Mở rộng native financial ledger theo các
track OMA-05, OMA-09 và OMA-10. Hợp đồng position key giữ account,
instrument và Long/Short qua order, journal, risk và restore. Hạch toán
tại account có quyền ghi. Quyền dùng collateral chỉ thay đổi phép xét
margin. [Guide hedge](QUANTBT_HEDGE_MODE_SAME_INSTRUMENT_GUIDE_VI.md) ·
[Guide cross pool](QUANTBT_NEXT07_BAR1M_CROSS_POOL_DELAY_GUIDE_VI.md)

| Phase · owner | Scope | Exit |
| --- | --- | --- |
| HP1 · Q121/OMA | Cross Gross với một account giữ hai side của cùng linear instrument và các member cấp collateral bằng settlement currency chung. Opt-in qua hedge setup và profile pool đã có. Cùng native ledger, order, funding và maintenance IOC owner. | Cả hai side góp gross IM/MM. Pool hỗ trợ admission. Donor không tài trợ fee bằng số dư của mình và giữ cash nguyên. Kiểm maintenance chỉ giảm side được cấp quyền, funding theo fixing và source sequence, receipt có side, warm/cold restore và old ELF từ chối capability mới. |
| HP2 · Q121/OMA | Opt-in BAR1M trên cùng instrument hedge. Gắn side ở ingress của lệnh và ở mỗi order con, quote, protection, funding và maintenance trên agenda hiện hữu. Giữ nguồn OHLCV, mark và FX, tách arrival, seal và client receipt. | Hai modeled path và hai chế độ feedback, thử giới hạn depth dùng chung, sai side, partial, replace/cancel, cover protection, funding và maintenance tại cùng cursor. Đối chiếu native postings và warm/detached qua chưa nhận receipt. |
| HP3 · Q121/OMA/RI | Mở rộng margin mô phỏng theo policy được khai báo cho cả actual, working và reachable risk. Dùng joint scenario, FX/haircut, risk unit, tier, phí và nợ từ cùng ledger. | PMR-01–08 theo profile, gồm basis, thiếu/stale facts, order-inclusion, hedge unwind làm risk tăng, cache/full recompute và admission/liquidation có số liệu. Exact venue PM phụ thuộc policy/component authority và profile riêng. |

Portfolio margin mô phỏng giữ provenance của tham số và bộ scenario
được công bố. PM theo venue cần bảng component, tier, spot-in-use,
sản phẩm và policy as-of tương ứng trước khi có claim exact.
[OMA-05 và PMR](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma17)

Giữ capability riêng cho từng tổ hợp đã qua exit. Roster gắn exact source,
core wheel, sdist-rebuilt và native ELF. Ghi từng gap với owner, ảnh hưởng,
oracle và hành động tiếp theo. User duyệt cả ba hạng mục triển khai.
Hosted CI, release, dữ liệu tài khoản thực và parity theo gate hiện hành.
