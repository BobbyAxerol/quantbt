# MAC V0.5 · P08 · Conditional portfolio và shared account

**Goal.** Nghiệm thu `PortfolioConditionalV1` qua một tài khoản linear
thanh toán bằng đồng quote và kiểm helper Rust cùng các policy admission đã
khai báo. Owner là Portfolio event, Rust shared account và OMA risk.
[Guide P08](../../../../upgrade/local/QUANTBT_PORTFOLIO_AND_MULTI_ALPHA_CAPITAL_EVIDENCE_V0_5/QUANTBT_PORTFOLIO_AND_MULTI_ALPHA_CAPITAL_UPGRADE_V0_5_VI.md#14-p08--conditional-portfolio-shared-account-and-multi-instrument-risk-gate-p)

| WP | Oracle và phạm vi |
| --- | --- |
| P08-01 | V4 hạ target đã quan sát xuống Open kế tiếp. V5 hạ xuống Close kế tiếp sau funding. 60 vector trên cả Python và Rust giữ fill, clock Open/Close, OCO, phí theo bar và NAV. Boolean, chuỗi và ô cuối sai kiểu bị từ chối trước khi tạo account. |
| P08-02 | Hai vị thế +4/−4 theo đường giá đồng bộ giữ NAV 200. Gap adverse A 70, B 130 cho NAV −40, MM 8 và headroom −48. Hai fill đóng hết đúng Open, phí 0, writeoff 40 có trong ledger. Partial/residual của `LiquidationCloseoutV2` giữ bằng chứng riêng trên `orders` có capacity. |
| P08-03 | Helper Rust nhận target đã hiệu lực tại đúng Close của input. Kiểm units theo sequential, reduce-first, pro-rata và all-or-none, cùng các ca riêng notional, weight và equity fraction. Mask nhận boolean hoặc số 0/1. NaN và chuỗi bị chặn ở quyền khớp, trạng thái stale và lịch funding. |
| P08-04 | A khớp 1 @95, hủy đúng 1 lot còn chờ tại ingress. TP của lot đã khớp đi 1 @104,5, B vẫn khớp 1 @95. Rust và Python đều công bố 0 lot đang chờ sau fill đủ. Sổ native-currency còn kiểm lượng reserve đúng owner và rollback FOK. |
| P08-05 | Một account giữ nguyên cash, phí, funding và attribution theo accepted lots. Priority khai báo sống qua đảo thứ tự dữ liệu. Rebalance AON thất bại giữ account state; rollback depth được kiểm riêng bằng native atomic package và FOK. |
| P08-06 | Đối chiếu với Nautilus 1.230.0 trên MARKET IOC, basket và điểm chạm bracket cùng hợp đồng tương thích. Chạy lại P07 và Gate S trên hai wheel của ứng viên cuối. |

[Ca target/mask và thanh lý](../../../../tests/test_mac_p08_shared_account_authority.py)
· [Ca partial và supersession](../../../../tests/test_mac_p08_conditional_supersession.py)
· [Ca reserve nhiều mã](../../../../tests/families_q12112/test_funding_calendar.py)
· [Roster và bằng chứng installed](receipt.json).

**Debt và điều kiện mở lại.** Kết quả Gate P bao phủ contracts đã ghim.
Full BAR1M tiếp tục opt-in với nguồn dữ liệu, clock và policy riêng. Phần
cash reservation liên mã có bằng chứng native-currency của basket spot
trên một ví. Gross linear có oracle riêng về pending margin và giảm risk.
Conditional portfolio dùng full closeout V1. Capacity V2, venue margin
rộng, đối chiếu paper/live và nhiều alpha cần bằng chứng theo route và
cổng đã ghi trong guide. P09 chờ review Gate P.

Ở basket spot, hủy riêng phần chờ của A chuyển available/reserved từ
2.880/4.040 sang 4.900/2.020, giữ phần chờ B, hai fill và NAV 149,2.
Hủy cả hai giữ NAV 149,2 và trả available/reserved 6.920/0.

Rà độc lập trước Gate P chốt ba ca tương thích. Mask bỏ trống vẫn nhận
mặc định ở helper Rust cũ. Tín hiệu finite nhân 6e307 giữ proportions
gross/net và vị thế +2/−1. Spec cổ phiếu rỗng hoặc chỉ khai một mã giữ
multiplier công khai của các mã còn lại. Lưu log các bản đối chứng có
lỗi và kết quả thay thế tại cùng test.

**Exit local.** `50970b50a123861eda6110c2ff28cc696ecaccb4`, tree `5c2d753dbae0a313a491b62ad7d7b34a17f2b2fd`. Chạy
**19 nhóm, 2.615 ca pytest phân biệt mỗi wheel** và đối chiếu
corpus 195 fixture, 96 vector lệnh và 96 guard. Mỗi vector lệnh chạy
cả Python và Rust. Tám đối chứng BTCUSDT 1m giữ đúng prefix khi đổi dữ
liệu tương lai. Core SHA-256 `6cdf0d5390379f904d27129ce5a862d3392457daea21709d5438fcaf6d14556f`. Native ELF `493d7c5015257ccb2a3d6e18d0ca76484a14b862eeb7c637e874fc3bf7009921`.
Binary hiện dùng ABI `full-command-v1`.
[Receipt P08](receipt.json) · [Bằng chứng corpus](../../../../.maturin/mac-v05/gate-s/p08/qualification-control-corpus.json).

**Cleanup.** Một slot `primus-build`, giới hạn 3 CPU và 6–8 GiB RAM.
Dự phòng 5 GiB và 100.000 inode, dự trù scratch tối đa 2.560 MiB.
RSS đỉnh 677.848 KiB mỗi tiến trình test. Thu thêm
**421.351.424 byte** và **24.595 inode**.
Đối chiếu hash **441** tệp. Giữ artifact, log
đối chứng lỗi, phân loại từng tuple và các biên nhận.
[Cleanup](../../../../.maturin/mac-v05/gate-s/p08/cleanup.json)
