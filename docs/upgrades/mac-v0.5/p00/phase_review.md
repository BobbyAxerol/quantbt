# MAC V0.5 · Review P00 · 2026-12-10

**P00 đã hoàn tất phần kỹ thuật và sẵn sàng để maintainer duyệt ma trận
cuối.** Phạm vi được Bobby duyệt gồm P00-01–05 và SDK01–02. Baseline
`v1.3.0` là `9604f11`. Runtime ứng viên là `d05872d`, tree
`7b3c40a`. Merge local `867bbf1` giữ sáu commit kế hoạch MAC và có
runtime cùng byte với ứng viên. Chênh lệch duy nhất so với runtime
đã duyệt tại merge là `upgrade/implement.md`. [Intake](intake.json) ·
[Guide P00](../../../../upgrade/local/QUANTBT_PORTFOLIO_AND_MULTI_ALPHA_CAPITAL_EVIDENCE_V0_5/QUANTBT_PORTFOLIO_AND_MULTI_ALPHA_CAPITAL_UPGRADE_V0_5_VI.md#6-p00--exact-intake-route-inventory-and-scope-freeze)

| WP | Kết quả đã kiểm | Hồ sơ |
| --- | --- | --- |
| P00-01 | Baseline release và ứng viên local xác minh riêng. Hai bản cài core dùng cùng ELF của ứng viên. CP312 và CP313 release giữ identity riêng. | [Artifact](artifact_manifest.json) · [Data](data_manifest.json) |
| P00-02 · SDK01 | 50 public method đối chiếu đúng chữ ký và source. Giữ 26 họ endpoint và 63 dòng profile với owner, clock, backend, output và điều kiện từ chối. | [Public API](public_api_diff.md) · [Source map](source_map.csv) · [Binding](source_binding.json) |
| P00-03 · SDK02 | 1.467 hàng gốc nối vào requirement register, 82 nhóm ca theo WP và 15 phase. Mỗi hàng có owner và oracle. 17 hàng P00 có liên kết xác định đến WP hoặc cổng có trách nhiệm. | [Scope](scope.json) · [Requirement mapping](requirement_binding.csv) · [Route mapping](route_binding.csv) · [Capabilities](resolved_capabilities.json) |
| P00-04 | Ghi 11 finding cùng trạng thái historical/candidate. Chạy bổ sung 190/190 ca mỗi vai trò direct/sdist, gồm R4/identity, phí scalar và portfolio. Ca public PF01 dùng multiplier 10 cho **0,1 hợp đồng**, NAV **2.001**. | [Findings](baseline_findings.json) · [Ví dụ đã chạy](examples/standalone_portfolio_intake.py) · [JUnit direct](../../../../.maturin/mac-v05/p00/approved/direct-controls.xml) · [JUnit sdist](../../../../.maturin/mac-v05/p00/approved/rebuilt-controls.xml) |
| P00-05 | Phạm vi bản đầu đã ghi là flat shared account linear, thanh toán bằng đồng quote, ít nhất hai alpha có universe tách biệt và một chủ thể ghi bút toán. Chọn exact session cho adapter sau Gate P. Independent technical review kiểm đúng digest của scope cuối. | [Ma trận](scope.json) · [Technical review](../../../../.maturin/mac-v05/p00/approved/artifact-scope-review.json) · [SDK receipts](phase_sdk_receipts.jsonl) |

**Bằng chứng.** Hai vai trò kế thừa riêng 1.906 ca của NEXT-07 đúng
artifact. Phần 190 ca trên mỗi vai trò bổ sung các route identity,
fee và portfolio có liên quan. Ví dụ PF01 đã chạy trên cả hai bản
cài. SDK reference đạt 66/66 trên mô hình tham chiếu. Cổng archive
đạt 15/15 selftest cấu trúc. [Validation](../../../../.maturin/mac-v05/p00/approved/p00-local-validation.json) ·
[SDK reference](../../../../.maturin/mac-v05/p00/approved/sdk-reference-results.json) ·
[Selftest schema](../../../../.maturin/mac-v05/p00/approved/gate-schema-selftest.json)

**Điều kiện còn mở theo owner.** Q121 giữ đối chiếu từng ca lịch sử
R4 và các tuple portfolio bắt buộc trong P01/P07–P08. OMA giữ
authority cho claim venue/paper/live. RI giữ quyền nguồn và signoff
theo claim. MAC giữ 38 fixture triển khai ở phase sở hữu. Các hàng
nối nhiều profile chỉ ra ca ứng viên cần thu hẹp theo tuple khi tới
phase, gồm cả 69 hàng cần tinh chỉnh route. P12 ghi ca từ chối cho
các profile ngoài scope bản đầu. [Sổ findings](baseline_findings.json) ·
[Ma trận hồ sơ](requirement_binding.csv)

**Cleanup.** Một slot `primus-build`, giới hạn 3 CPU, trần 512 MiB
đĩa cho lượt cài, dự phòng 5 GiB và 100.000 inode. Đã xác minh
47 file lưu lại, thu hồi consumer scratch và ghi nhận thêm
**62.939.136 byte**, **2.290 inode** trống. [Inventory](../../../../.maturin/mac-v05/p00/approved/inventory.json) ·
[Cleanup receipt](../../../../.maturin/mac-v05/p00/approved/cleanup.json)

## Gói trình duyệt tiếp

Duyệt ma trận P00 và **toàn phase P01-01–05** trong một lần. Q121 giữ
schema/ledger. Dùng cohort đã ghim để đóng các điểm input và chi phí,
gồm typed/DataFrame IDs quanh `2^53`, duplicate/conflict, currency và
thời gian, fee/slippage, calendar và prepared identity. Bắt đầu từ
biên nhận đúng tuple, chạy thêm oracle R4 còn thiếu. Bất kỳ lỗi tái
hiện trong phạm vi được xử lý tại owner thực tế rồi kiểm lại trên hai
vai trò cài. Exit P01 có case IDs, actual ledger/reject, migration note
nếu cần, budget và cleanup. [P01 trong unified plan](../../../../upgrade/implement.md#mac-v05-p01)
