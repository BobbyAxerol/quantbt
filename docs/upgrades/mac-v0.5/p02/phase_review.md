# MAC V0.5 · P02 · Sizing và kế toán một instrument

**P02-01–05 đạt local trên runtime `020d5da`.** Wheel trực tiếp và
wheel dựng từ sdist đạt **196/196 ca mỗi vai trò**, cùng ELF. Rà soát
độc lập phát hiện provenance mã instrument gây nhầm cho audit và bản
cuối đã sửa. Cleanup thu hồi **262.512.640 byte**, đối chiếu lại 123
file đã giữ. P03 mở theo gói phê duyệt của Bobby.
[Receipt và cleanup](receipt.json)

P02-01–05 thực hiện theo Goal `mac-v05-standalone-gate-s`.
Q121 sizing và account ledger giữ các route standalone. Phép kiểm dùng
fixture tổng hợp có giá, lot, multiplier và clock đã ghim.
[Guide P02](../../../../upgrade/local/QUANTBT_PORTFOLIO_AND_MULTI_ALPHA_CAPITAL_EVIDENCE_V0_5/QUANTBT_PORTFOLIO_AND_MULTI_ALPHA_CAPITAL_UPGRADE_V0_5_VI.md#8-p02--single-instrument-target-sizing-and-accounting) ·
[Exit P01](../p01/exit_review.json)

| WP | Route và oracle | Kết quả |
| --- | --- | --- |
| P02-01 | `pct_equity` Numba và Rust explicit, NAV 1.000, giá 100, allocation 50%, multiplier 0,01/0,1/1/2/10/100 | Nhận 500/50/5/2,5/0,5/0,05 hợp đồng, đúng ở cả hai phía. Leverage 4 chỉ cấp margin. Ca multiplier theo mã 10, lot 0,2 nhận 0,4 hợp đồng, funding 4,40 và NAV 1.115,60. Min qty 0,6 giữ tài khoản phẳng. |
| P02-02 | `unit`, `notional`, `signal`, `signal_notional` qua vectorized Numba/Rust | `unit` neo tại giá đầu 125, `signal_notional` neo tại giá đổi tín hiệu 100, `notional` cân lại theo giá 125. So vị thế và NAV từng mốc, kể cả reversal. |
| P02-03 | FillReplay V2 Rust và bộ đối chứng chi phí scalar | `+3 @100 → −5 @110` còn short 2 với basis 110, phí 0,85, realized 30 và cash/NAV 1.029,15. Tách lệnh bán thành 3 và 2 lot giữ nguyên tổng phí và số dư. Target-only được ghi là modeled position transition. |
| P02-04 | `signal_notional` direct/prepared và score/replay native | Dữ liệu thiếu giá chỉ giữ mark và đợi quote thật đủ điều kiện. Đổi suffix giữ prefix. Tái dùng context reset vị thế. WFO prepared và final dùng cùng multiplier theo mã và giữ quyết định của comparator scalar. |
| P02-05 | Public scalar validation và capability | Infinity bị từ chối trước sign clipping. `NaN` là target flat trong public signal route. Prepared giữ runtime Rust khi yêu cầu, công bố model giới hạn khi có cột intrabar và kiểm calendar theo thời điểm thực. |

## Sai lệch đã sửa

- **NaN và runtime prepared.** Phép kiểm trên wheel P01 giữ long qua
  `NaN` và để NAV tăng tới 1.030, trong khi direct đóng tại NAV 1.010.
  Bản mới cùng đóng tại 1.010. Biên nhận cho thấy Rust explicit được chạy
  với `rust_direct_target_v1`. Guard infinity áp dụng cả khi tắt pyramiding.
- **Thông số theo instrument.** Với multiplier khai theo mã E là 10, hai
  runtime legacy-compatible từng nhận 5 hợp đồng. Bản mới nhận đúng 0,5
  trước làm tròn. `Position_DEFAULT` giữ tên kết quả đã công bố, còn
  provenance Rust ghi mã thực dùng để chọn cấu hình.
- **Định danh và capability.** So calendar theo UTC ns. Các cột TP/SL trong
  close-target giữ cảnh báo và trạng thái capability như direct.

Multiplier của các profile scalar này lấy từ `contract_size`. Typed
instrument spec ở đường vào này cung cấp các giới hạn số lượng hiện có.
Guard legacy account cho `margin_buffer` và phạm vi margin/OMS thuộc
P05. Nghiệm thu nhiều instrument và claim tài khoản thực theo các phase
đã đăng ký.

## Hồ sơ

[Ca literal P02](../../../../tests/test_mac_p02_standalone_sizing.py) ·
[Prepared WFO](../../../../tests/test_phase77_2_pct_equity_native.py) ·
[Biên nhận](receipt.json)
