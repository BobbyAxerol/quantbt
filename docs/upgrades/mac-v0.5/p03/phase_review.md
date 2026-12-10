# MAC V0.5 · P03 · Chronology và đường giá intrabar

**P03-01–05 đạt local.** Hai vai trò installed đạt **511/511 ca** mỗi
vai trò trên cùng core/ELF của P02 với test SHA `91bf7b3`. Q121 native
event giữ entry và matching, OMA giữ phương pháp đường giá và các clock
độc lập. Cleanup thu hồi **65.499.136 byte** và đối chiếu lại 47 file.
[Guide P03](../../../../upgrade/local/QUANTBT_PORTFOLIO_AND_MULTI_ALPHA_CAPITAL_EVIDENCE_V0_5/QUANTBT_PORTFOLIO_AND_MULTI_ALPHA_CAPITAL_UPGRADE_V0_5_VI.md#9-p03--single-instrument-execution-chronology-and-intrabar) ·
[Biên nhận](receipt.json)

| WP | Nghiệm thu |
| --- | --- |
| P03-01 | V2 giữ contract xác nhận trước đó. V3 công khai refuse theo retirement, kiểm migration giữ đúng lịch. |
| P03-02 | V4 kiểm MARKET và amend/cancel tại Open, V5 kiểm entry tại Close. Wick đã xảy ra trước activation bị loại. Clock lệch 1 ns, late receipt và funding mang số lượng vị thế tại đúng frontier. |
| P03-03 | Ca O100/H112/L88/C100 khớp TP110 theo OHLC và SL90 theo OLHC ở V4, một sibling bị hủy, fee 0,210/0,190. Mark và FX có eligibility clock riêng. |
| P03-04 | Đối chiếu static/reactive, reference/Numba/Rust và Nautilus khi model tương thích. BAR1M profile suffix cho trigger 110/90, child khớp tick đầu sau trigger ở 111/89, NAV 20.011/19.989. Hai chế độ feedback giữ posting tại seal và client receive tại seal +20 ns. |
| P03-05 | Kiểm bất biến trước cutoff, warm/cold restore trước publication, same-clock order, source calendar và scope producer tape. Registered CAU-13 kiểm declared source; tape caller-supplied giữ provenance riêng. |

Draft oracle BAR1M đầu dự đoán fill tại đỉnh/đáy 112/88. Biên nhận sai
được giữ trong lane P03. So code xác lập boundary child sinh ở trigger với
`include_start=false`, do đó oracle độc lập tính từ tick kế tiếp. Cả hai
ứng viên cài đạt fixture sửa. Đây là kết quả mô phỏng theo đường giá
đã khai báo. P04 tiếp tục limit/depth, reserve và terminal receipts.
[Ca kiểm mới](../../../../tests/test_mac_p03_chronology_gates.py) ·
[Quy tắc đường giá](../../../ohlcv_execution.md) ·
[Log lần đầu](../../../../.maturin/mac-v05/gate-s/p03/attempt-001/final-direct-bar1m.log)
