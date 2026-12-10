# MAC V0.5 · P05 · Funding, margin và ledger standalone

**P05-01–06 đạt local trên runtime `40294e5`.** Hai vai trò cài đạt
**450/450 ca mỗi vai trò**. Cleanup thu hồi **144.785.408 byte** và
đối chiếu lại 74 file. P06 mở theo gói phê duyệt.
Q121 financial ledger và OMA risk nghiệm thu theo từng chính sách và
clock đã ghim. Bộ kiểm dùng dữ liệu tổng hợp và policy snapshot đã đăng
ký cho từng profile.
[Guide P05](../../../../upgrade/local/QUANTBT_PORTFOLIO_AND_MULTI_ALPHA_CAPITAL_EVIDENCE_V0_5/QUANTBT_PORTFOLIO_AND_MULTI_ALPHA_CAPITAL_UPGRADE_V0_5_VI.md#11-p05--funding-single-account-margin-native-accounting-and-closeout) ·
[Receipt P05](receipt.json)

| WP | Kết quả cần đọc trong biên nhận |
| --- | --- |
| P05-01 | Funding dùng số lot thực giữ ở fixing, rate/FX đúng hiệu lực, correction ghi một lần. Ca pool đã ghim debit 9, cash 165 và thiếu margin 1,4. |
| P05-02 | Guard cross/netting/buffer ở scalar và WFO. Oracle fee 50 và MM 50 tại giá 100 từ chối entry khi vốn 99 hoặc 100. Với vốn 101, entry và reduce-only exit khớp, phí 100 và NAV 1. Kiểm cả long/short và Python/Rust. Các tier OKX/Binance có oracle Decimal theo từng policy. |
| P05-03 | Closeout partial đối chiếu residual, actual fill/fee và raw equity trước debt/write-off. Các dòng stress-only giữ chứng cứ chẩn đoán riêng. |
| P05-04 | FX vintage, haircut, đồng native, borrow/repay, interest và attribution theo ledger. Giá trị collateral và NAV được kiểm riêng. |
| P05-05 | Late funding và correction, duplicate IDs, cutoffs, cash delta, journal tamper, warm/cold checkpoint và receipt đúng thứ tự. |
| P05-06 | Bổ sung binding route public BAR1M `R:24.01` đã có trong ma trận P00. Kiểm opt-in, đúng phút và phân vai clock, cùng scoped risk/funding khi dùng đường giá modeled. |

**Lỗi đã sửa.** Trên wheel trước sửa, legacy `pct_equity` vẫn mở
5 hợp đồng và trả NAV 1.050 dù chọn isolated, hedge hoặc buffer 0,9.
Cổng dùng chung giờ từ chối các cấu hình đó trước khi tạo scalar
account, WFO scorer hoặc gọi strategy. Các ca position-side và risk
trên native profile đi qua quyền tài chính của profile đó.
[Guard scalar/WFO](../../../../tests/test_mac_p05_scalar_account_guard.py) ·
[Ca literal tại maintenance](../../../../tests/test_mac_p05_maintenance_boundary.py)

Lượt đầu dùng fixture public Python có harness yêu cầu JIT tắt, tiến
trình không nạp native và capture riêng. Giữ log setup. Ca thay thế
gọi cùng route công khai với oracle độc lập cho cả hai runtime trên
từng wheel. Đây là biên nhận mô phỏng theo policy đã ghim. Các claim
ngoài profile giữ authority đã đăng ký.
[Fixture trước sửa](../../../../.maturin/mac-v05/gate-s/p05/legacy-before.json) ·
[Log setup ban đầu](../../../../.maturin/mac-v05/gate-s/p05/harness-attempt-001/final-direct-risk.log)
