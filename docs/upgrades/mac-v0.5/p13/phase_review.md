# MAC V0.5 · P13 · WFO, APF và RI

**Goal.** P13-01–06, SDK49–55 nối cùng native account của Gate MAC
vào scheduler và scorer WFO hiện có, APF và RI. Giữ audit retention
và lý do từ chối từng profile ngoài scope. [Guide P13](../../../../upgrade/local/QUANTBT_PORTFOLIO_AND_MULTI_ALPHA_CAPITAL_EVIDENCE_V0_5/QUANTBT_PORTFOLIO_AND_MULTI_ALPHA_CAPITAL_UPGRADE_V0_5_VI.md#19-p13--wfo-apf-ri-and-performance-reuse-not-duplicate)
· [SDK](../../../../upgrade/local/QUANTBT_PORTFOLIO_AND_MULTI_ALPHA_CAPITAL_EVIDENCE_V0_5/V05_SDK_ADDENDUM_VI.md).

| Phạm vi | Bằng chứng |
| --- | --- |
| WFO · Q121/MAC | Mode 1 global và Mode 4 `per_fold_causal`. Mỗi study có đúng hai đề xuất. Trial có actor/account mới và deployment dùng một account xuyên hai policy. Fill tại mốc đóng vẫn ghi sổ, callback mới chờ kỳ đủ quyền. Đổi mark hậu tố giữ nguyên chọn và NAV của fold trước. |
| Identity · MAC | Path literal giữ ID chứa dấu chấm. Registry từ chối type hoặc path sai trước factory. Đổi candidate đổi run digest, giữ exact financial input nếu market cũ. Work capture nằm trên lượt native gốc và lần gọi callback thực. |
| APF · Q121/MAC | V03-32 native 1.000 → 1.100 → nạp 500 → 1.600 → 1.760, TWR 21% và vốn vật lý tăng 76%. Phí nạp 1 đóng NAV 1.759 và TWR 20,93125%. Receipt đến sau mark giữ trạng thái chưa khả dụng của NAV, fill và dòng vốn đến đúng cutoff. |
| RI và archive · RI/APF | Đọc hai ứng viên dùng cùng market và vốn mở từ archive. Chỉ đọc đặc trưng regime đã đến lúc quan sát và có quyền nguồn. Ca `UNKNOWN → TREND` giữ clock và source revision. Số financial replay để đọc archive bằng 0. |

**Đo workload.** Hai role dùng cùng workload Mode 4 35 ngày, hai alpha,
hai đề xuất mỗi study, 11 financial windows và 4 native fills cuối.
Đối chiếu daily return, native NAV 990, request digest và số lượt
trước khi đo. Ba mẫu mỗi vai trò, CPython 3.12, cùng CPU và audit retention.

| Vai trò | p50 | p95 mẫu | Peak RSS |
| --- | --- | --- | --- |
| Core wheel trực tiếp | 4,70 s | 8,21 s | 311 MiB |
| Wheel dựng từ sdist | 3,84 s | 7,84 s | 311 MiB |

Giữ thời gian prepare, native execution kèm attribution và đọc report
ở receipt. R05 rộng vẫn `INCONCLUSIVE`. Lượt đầu phát hiện bộ profile
nhận SHA Git thay cho SHA256 và callback bị nối nhầm vào span cấp window.
Lượt sau dùng đúng digest và span callback hiện có.

**Debt.** MAC WFO opt-in với audit và hai mode đã kiểm. Score/compact
là scope riêng, và diagnostics-first Mode 5 có refusal. RI chỉ đạt
technical readback trên fixture được cấp quyền. RI-10 production, holdout,
signed cash/FX, membership và các signoff phát hành giữ gate riêng.
Suite hiện giữ profiler theo scope, legacy/APF/RI behavior và provenance.

**Exit `LOCAL_PASS_SCOPED`.** Hai vai trò đạt **177/177 ca**, thêm
ba lượt profiler mỗi role. Source `4180ddfc6a5d22e73d31372112e8a508cd1a49c3`,
tree `d65a6c6a5d8a14b46a9729644c0eb1db75162933`. Hai core wheel cùng
`6bc9253231cdde486c1c22a4d783accf19d7351e8c8140d113359a8f16e62086`.
Native ELF P10 `fbfb37fe3196bd62d648b21b0ee41d5523d5f27020b39f338b12434f51b161fa`.
Cleanup thu **260.833.280 byte**, **15.411 inode**, xác minh lại **162 tệp**.
Rollback local dùng cặp wheel Gate MAC. [Biên nhận](receipt.json) ·
[Cleanup](../../../../.maturin/mac-v05/gate-s/p13/cleanup.json).
