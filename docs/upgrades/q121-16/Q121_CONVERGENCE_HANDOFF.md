# Q121 Economics/APF convergence handoff

Đợt này chốt producer cục bộ trên `feat/v1.2.1-economics-apf`. Hai thay đổi đủ điều kiện đưa vào bản ghép là `/148` cho claim expiry đã thanh toán và kiểm tra retirement trước khi nạp native. Toàn bộ bản ghép, 16.7 và 16.8 vẫn **OPEN**. Lịch sử triển khai giữ đủ Q121-01 đến Q121-16, 96 work packages và register 310 requirements trên 734 fields. Guide V1.4 có SHA-256 `436752f1b60877f24bfe8453b9e99f9abdf34bade345839b4cb7ab3f633955bc`. [Unified plan](../../../upgrade/implement.md#q121-16-8) · [Guide V1.4](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md).

## Source và artifact

| Mốc | Git commit | Git tree |
| --- | --- | --- |
| Producer `/147` làm mốc rà soát | `fdefea7579978a7897ad3ea6cdff7e4db211d070` | `fd0e1f7ef82f967afe3e08928aece07b4e8c5898` |
| Producer `/148` giữ quyền correction cho claim đã trả | `208548c813896940d7c18653da0b988b577b874a` | `7e7e41331e11aa4e512882bd4149f5ee2b9753bd` |
| `SOURCE_SHA` của producer hội tụ gồm `/148` và retirement pre-import | `f6b01513d70c09423b1c2ae1e4a4f9fd10edcd9d` | `803ba268f1b45d382f57f86555cf51933b81e397` |
| Đầu nhánh `integration/q121-ri-oma-convergence` quan sát khi chốt | `22545c7086d8a59201a7c5bcb30df0f630e6c2d0` | `a91ea13cc0d43d7cf39a047b94ce9a79091042b7` |

`HANDOFF_SHA` là commit tài liệu ngay sau `SOURCE_SHA`. Soát phần cần ghép bằng `git diff --name-status fdefea7..f6b01513d70c09423b1c2ae1e4a4f9fd10edcd9d`. Phần thay đổi sẵn của người dùng trong kế hoạch và bản guide RI riêng nằm ngoài delta này.

| Artifact CPython 3.12/Linux | SHA-256 | Nguồn |
| --- | --- | --- |
| `quantbt-engine` 1.2.1 direct wheel | `87789cf3d7c3dee49a94468ad52144cd051a224ed569fe5b54e6d6197a18523b` | Core producer `convergence-retirement-guard/producer-qualified` |
| `quantbt-engine` 1.2.1 sdist | `3cecfc2e0a2d10d30fded5aaaed23ee8453e586e039a3aca66913eb66432519c` | Cùng producer và inventory nguồn |
| Wheel dựng độc lập từ sdist | `87789cf3d7c3dee49a94468ad52144cd051a224ed569fe5b54e6d6197a18523b` | Wheel từ sdist và kiểm cài/import tiến trình riêng |
| `quantbt-native` 0.4.4 wheel | `157d321341fa68c3083bf51fbe17f1f9cbbc77909f27b8895a98d3273c7440e6` | `/148` producer `native-paid-expiry-148/native90-wheel.json` |
| `_quantbt_native` ELF | `c73fbddf0659cf46659f59551b9e5e62ed2312ee171de12935e84b8370442f2f` | ELF và RECORD từ wheel `/148` đã seal |

Các đường dẫn producer tương đối với `.maturin/q121-16-8/attempt-002/` của worktree này. Core manifest có SHA-256 `ae32e3eaa61e89c1f3c43a9d59430350decd6004934a0476f49165951bb96a16`, native producer receipt `9782d98739bf9a274c71964f82890314e90cbb9d4161f5f8783987bde40a46e7`, installed join `612f57d3b80f20ffed9ca148c00dc39ea29d413053901a01ba206406b56bf602`, cleanup receipt `05b7bf8a8a297c2feb808e759db23cc601cd40ea06d082d4ae68010e09678250`. Core và sdist được dựng offline từ inventory package của `SOURCE_SHA`. Native ELF giữ đúng bytes và toàn bộ Rust source seal của `/148`; thay đổi guard chỉ nằm ở Python và fixture. Bản ghép có thay đổi runtime phải tạo artifact và receipt riêng. [Kết quả producer `/148`](native_paid_expiry_correction_result.json).

## Quyết định retirement và hiệu chỉnh claim

- Q121 áp dụng `recorded_linear_product_risk_capabilities` trong `native_financial_module` khi đã chuẩn hóa request và trước `import _quantbt_native`. Kiểm tra áp dụng cho bare component, typed `FinancialExecutionRequestV1` và mapping. `expiry_retire_orders_v1` cần order bundle và recorded gross order-risk plan. Lỗi pooled-cross hiện hành giữ ưu tiên khi risk plan thiếu. Trên `/147`, ba bare request không hợp lệ đi đến điểm import. Guard chặn cả 12 tổ hợp thiếu dữ liệu. Positive controls vẫn chạy native expiry thực và đối chiếu release reserve, claim và report.
- Guard dùng capability ID đang có. Nó thay thứ tự kiểm tra đầu vào, không thêm ABI, field wire, thao tác tài chính, receipt clock hay checkpoint variant. Thời điểm kinh tế, khả dụng và giao nhận của retirement/settlement vẫn do native ghi. Guard rollback đã chạy trên core `/148` với đúng một native ELF.
- `/148` **đủ điều kiện vào producer commit và delta hội tụ** cho recorded cumulative V6 linear futures với order profile tương thích. Native giữ claim đã trả ở trạng thái chỉ có quyền correction, ngoài công nợ đang mở. Correction hợp lệ mở đúng claim và bảo toàn khoản đã trả. Chân thay thế 0 lots vẫn phải có quyền. Thiếu quyền hoặc payment đến trước revision bị từ chối trước khi generation/checkpoint thay đổi. Khi đổi profile, đường chỉ chuyển biên nhận giữ đúng origin và clock; quyền correction cần order history tương thích.
- `/148` thêm capability `financial_imported_dormant_product_claims_v1` và nối cuối `CarryActionV1::ImportDormantProductClaimsV1`. `TerminalOrderFeedback` thêm trường/đóng dấu tùy chọn cho receipt-only và đọc lại slot cũ. Packet cũ `/147` đã được cold restore trên `/148`. Khi cần quay cả cặp về `/147`, dùng checkpoint tương ứng trước `/148` và giữ output hiện tại làm bằng chứng. Việc dùng `/147` để đọc packet có quyền dormant của `/148` nằm ngoài chứng nhận. [Báo cáo correction](NATIVE_PAID_EXPIRY_CORRECTION_REPORT.md) · [Checkpoint](../../native_session_checkpoint.md).

## Kiểm thử, cold restore và cleanup

| Bằng chứng | Kết quả và phạm vi |
| --- | --- |
| Mốc `/147` và tái hiện `/148` | `/147` có 783/783 ca đã cài và bốn cold restores. Trên đúng cặp đó, bốn ca trả hết rồi correction tự động thất bại và bốn ca có khai báo quyền từ trước đạt. Candidate `/148` đầu còn lỗi receipt-only và nhận nhóm thiếu quyền khi replacement về 0. Các log lỗi được giữ. |
| Producer `/148` | 27/27 ca source tập trung, 796/796 trên direct wheel, cài/import độc lập từ sdist, 1.096 Rust đạt với 12 ignored. Hai cold restores `/148` trước/sau khi mở lại claim và hai cold restores checkpoint `/147`. Đối chiếu isolated và pooled cross, same-side và hedge, cash, PnL, phí, funding, FX và receipt clocks với owner chạy liền mạch. |
| `SOURCE_SHA` và guard | 175 ca trên exact installed pair ở sáu file trong affected roster, gồm 12 ca chặn pre-import. Cài/import sdist wheel độc lập mất 4.30 giây. Rust được dùng lại bằng exact ELF và source seal. 796 ca ở dòng trên thuộc producer `/148`. |
| Checkpoint và rollback | Hai packet của core guard restore trên `SOURCE_SHA`, hai packet `/148` restore trên core guard, và hai packet mới của guard restore trên core `/148` với cùng native ELF. So sánh caller bytes, claim, số dư, position, PnL, phí, funding, FX, clock và số fill mới. Cold proof `1cc866a512b36a2b49da9c9db0111d1198313e94f12511222d213a3d6284afa8`. |
| Cleanup | `/148` thu hồi 320,421,888 byte từ đúng scratch compiler đã ngừng và wheel trùng. Guard thu hồi 2,404,352 byte từ wheel trùng. PID/FD được kiểm trên host, các scratch đã mất và producer, checkpoint, log, failure receipt vẫn khớp hash. |

## Delta đưa vào bản ghép và quyền sở hữu

Bản ghép hiện lấy `/147` qua `4dc5889`. Đưa hai producer commit mới vào review cục bộ theo scope đã nêu. Bản pre-import tương đương đã có trên integration từ OMA `e1842fa` và RI `e76a513`. Giữ một lần gọi trước `_quantbt_native`, hợp nhất bộ test spy 12 tổ hợp của Q121 với các ca có sẵn và dọn import trùng trong fixture ghép. Chưa có lần chạy trên tree đã ghép với `SOURCE_SHA`.

| Bề mặt giao nhau | Owner và cách giữ hợp đồng khi ghép |
| --- | --- |
| `src/quantbt/core/financial_replay.py::native_financial_module`, `financial_transport.py::FinancialExecutionRequestV1`, `order_risk_observations.py::recorded_linear_product_risk_capabilities`, `tests/q12116/test_product_order_expiry.py` | Q121 giữ validation và precedence của error. OMA giữ quota, tiered maintenance, campaign và depth STP trong negotiation. RI kiểm intake/cutoff. Cổng ghép gồm invalid bare/typed/mapping không import, positive recorded retirement, ordinary legacy hold và thiếu capability trên wheel cũ. |
| `src/quantbt/backends/financial_stream_adapter.py::NativeFinancialStreamSessionV2`, `rust/native_event/src/feedback_financial/stream.rs::{imported_boundary,policy_identity}`, `rust/native_event/src/financial_transport.rs::CAPABILITIES` | Trùng file thực sự. Giữ dormant capability và lowering/boundary của Q121 cùng OMA `feedback_policy`, policy identity mặc định và test custody `test_financial_feedback_partial_custody.py` ở `22545c7`. Kiểm root, append, restore và receipt-only ở cả mặc định lẫn opt-in đã duyệt. |
| `rust/crates/quantbt-engine/src/account/carry/types.rs::{CarryActionV1,RateLawV1}`, `imported_product_boundary.rs::ImportedProductBoundaryV1`, `products/modeled_restatement.rs::reprice_modeled_claims`, `rust/native_event/src/financial_stream.rs::ImportedFinancialBoundaryV1` | `types.rs` trùng file với OMA quota rate law. Giữ index enum cũ, vị trí variant nối cuối, phase clock, seal authority, bảy bucket và paid amount. Chạy cold packet từ `/147`, `/148`, OMA opt-in và packet mới trên tree ghép. |
| `src/quantbt/core/financial_action_history.py::FinancialActionHistoryV1.reconcile`, `financial_imported_order_receipts.py::TerminalOrderFeedback`, `financial_action_receipts.py::collect_action_receipts`, `financial_action_import.py::FinancialActionImportV1` | Q121 giữ producer claim, receipt và clocks. RI/APF đọc qua `closed_outcomes()`, `src/quantbt/diagnostics/apf/execution_capture.py::capture_financial_execution` và reducer consumer. Rerun RI-12 signed cash và cutoff trước/sau giao nhận, scenario expiry/correction/FX, open outcome và absence semantics; consumer chỉ đọc quyền đã được producer ghi. |

Tham chiếu ngang là OMA runtime `4b5be4d`, OMA reporting `26aaa56`, RI source `e76a513` và RI evidence `b29d64d` được đăng ký tại `a4d7722`. Receipt RI 300 ca mỗi installed role và 10 restores mỗi role chứng minh composition `/145` có guard. Bản ghép hiện tại tiếp nhận OMA/RI source và plan qua `9f4e330`, `4d7a0b8`, `7991eb3`, rồi sửa fixture tại `22545c7`. Các mốc này cần review lại khi HEAD của integration đổi.

## Cổng còn mở và phép thử chốt

| Cổng | Evidence có thể dùng lại | Gap, owner và phép thử chốt |
| --- | --- | --- |
| 16.7 P0 — clock/risk | V4/V5 static linear perpetual theo profile đã chứng nhận. Recorded V6 expiry, funding, report order và sửa claim theo `/148`. | Q121 execution giữ replay V2/V3 cũ. Kiểm current-profile future-suffix mutation, open/expiry/maintenance/funding ties, partial liquidation trên các engine được công bố. Ca Rust lịch sử thiếu boundary giữ UNKNOWN. OHLC/OLHC là đường mô phỏng khai báo. |
| 16.7 P1 — bracket/multi-TP | Các ca scoped lấy anchor từ actual fill, DCA V4 cycle và conditional portfolio có chứng nhận theo matrix. | Q121 execution và OMA chốt adaptive/campaign, TP/reserve/race với fills một phần và inventory theo chiến lược; portfolio close-target thông thường giữ contract riêng. Nautilus vẫn opt-in owned stop. |
| 16.7 P2 — product/venue | Recorded linear futures, trước import retirement và một số profile venue có receipts riêng. | Q121/OMA đối chiếu product, margin, hedge và FX/receipt thực trên effective profile. Public profile rows thiếu observed source hoặc oracle giữ OPEN; replay cùng tape và kiểm fee/settlement/funding/causal clocks. |
| 16.7 P3 — public/retention/WFO | Matched-case và APF reports có exact dependencies; R04 giữ bốn mature-pair reductions và owner 78-account trong scope. | Q121 APF/WFO với RI chốt installed score/compact/audit, Mode4/5/holdout policy identity, signed cash/first-look controls có quyền, R07 owner/reset/soak. R05 numerical INCONCLUSIVE; cần matched work, wall time và RSS trên cặp ghép hoặc quyết định scope của owner. |
| 16.8 W01/W02 — oracle và installed | Exact local source/core/sdist/native của hai producer và affected regression ở trên. | Integration owner build exact combined tree; chạy joined affected Q121/OMA/RI routes, per-clause source/installed joins, cold/rollback và applicable platform/ABI. Full installed candidate/release matrix vẫn OPEN. |
| 16.8 W03/W04 — docs/examples và issues | Plan, matrix, migration và hai producer reports đã có lịch sử nguồn. | Q121 docs/APF chạy executable examples trên merged pair và đối chiếu #68–#72 cùng #30/#41 theo clause và evidence. Register lịch sử 181 selected / 3 accepted limits / 126 OPEN là inventory, không đếm lại bằng số ca của `/148`. |
| 16.8 W05/W06 — matrix, rollback, review | Cặp cục bộ có rollback/cold và cleanup; handoff ghim phạm vi đủ proof. | Maintainer và reviewer độc lập ký scope, residuals, manifest và source/artifact của merged candidate. Owner cần cấp quyền riêng cho promotion, push/CI, merge/tag, TestPyPI/release và production. |

Q121-16.1–16.6 giữ trạng thái đã đóng trong phạm vi đã duyệt. Outcome/restore tổng quát, arbitrary native margin/partial/async/FX/hedge và phần triển khai arbitrage, orderbook, FFI tiếp tục theo owner gate hiện hành. Lượt này có quyền đọc, sửa và commit Q121 cục bộ. CI, release và thay đổi worktree hội tụ chưa được thực hiện. [Ma trận execution](OHLCV_EXECUTION_MATRIX.md) · [Trạng thái hiện hành](CURRENT_ACCEPTANCE_STATUS.md) · [Danh mục outcome/restore](GENERAL_COMPLETION_REQUIREMENTS.md) · [R04/R05 và coverage](FINAL_WORK_AND_OWNER_RECONCILIATION.md).
