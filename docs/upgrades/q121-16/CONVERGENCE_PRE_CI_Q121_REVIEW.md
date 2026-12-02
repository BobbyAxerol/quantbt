# Q121 · Đối chiếu điều kiện trước CI sau A157

Ngày 02-12-2026 UTC. **R05 đã có quyết định phạm vi. Thành phần
review phạm vi của ACC-12 đã đối chiếu. Q121-16.7, 16.8 và điều
kiện trước CI còn mở.** Giữ các phê duyệt đã cấp cho 16.1–16.6.
[Guide và tiêu chí phase](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-16) ·
[Bàn giao Q121](Q121_CONVERGENCE_HANDOFF.md)

## Ứng viên và bằng chứng cập nhật

| Thành phần | Định danh và kết quả |
| --- | --- |
| Test và workflow đã đối chiếu | Commit `754156f2ede9a4ed4d46634d6151320b49069422`, tree `106f1c39176a08ad1bb510a540621092b9be1410`. Các đường dẫn source package, Rust, contracts và pyproject trùng A151. Đã đọc lại SHA-256 của từng JUnit A153 và đối chiếu 807 ID hiện hành riêng biệt đạt trên source cùng ELF A090. [Biên nhận A153](../convergence-a153-v3-roster.json) |
| Artifact A151 | Runtime commit `06aa0eb23d85fda9578c0e6fdb418e108851fb10`, tree `89d2948481e15eda2f84eb3f663e66e11e8a6198`. Cả hai core wheel có SHA-256 `e9d0ac89a3b92bfbfd2b31252ef4bbf44f3ee46d0a7b5675202e996f9951c117`, sdist `fa81a02e9c92c9de82825fa370ffed5132c0df788b41b4f77dfb78053f061af7`, native wheel `007a54d564a8a138201278d1b3c51aeb92634d5fe374c2d264b8e426cba59647` và ELF `911e3f977c806bec8bc223e934325614cb50d6f6a18d0fb4e34725d63c24af9c`. A151 kiểm bốn từ chối V3 và mười ca matching V4 mỗi vai trò. A152 đạt 37 ID mỗi vai trò, gồm 25 Q121. [A151](convergence-a150-a151-v3-retirement.json) · [A152](../convergence-a152-retirement-delta.json) |
| R121-05, `/rows/194/fields/2` | A114 đạt compound callback trên hai vai trò A090. A153 chạy lại đúng node `tests/native_event/test_q12103_ffi.py::test_q12103_business_rejection_then_later_callback_fault_preserves_fill` trong `native-ordinary-final.xml` bằng source A151 và ELF A090. Fixture chỉ đổi clock code 3 sang 2, giữ cùng giá open/close, fill 1 tại 110 và phí 0,11, exception gốc, committed bar 2 và một staged row bị bỏ. Bằng chứng áp dụng direct synthetic FFI. Whole-clause ở các public route Q121-08/10 cần đối chiếu riêng. [A114](convergence-r121-behavioral-field-successor.json) · [A153](../convergence-a153-v3-roster.json) |

## R05 · Quyết định phạm vi đã ghi nhận

Ngày 23-11-2026, owner chọn “Chấp nhận ngoại lệ R05, giữ
INCONCLUSIVE (Khuyến nghị)”. Receipt đã đọc lại là
`.maturin/q121-16-8/attempt-002/typed-owner-replacement-01/owner-authorization.json`,
SHA-256 `563c185f98ce5a9cc24c35c330c98739db249ea59abfb2cd0cb157dfb9e065cf`.
Commit ghi nhận `3d42b63bf72cb356bc1bf90d7aa821d98be0c589` lúc
22:08:24 UTC. Receipt giới hạn ngoại lệ cho local sau các gate đúng đắn
khác, với `CI_release_authorized=false`. [Quyết định và phạm vi local](TYPED_OWNER_REPLACEMENT_REPORT.md#r05-performance-owner-decision) ·
[Biên nhận có hash receipt gốc](typed_owner_replacement_result.json)

Ngày 02-12-2026 UTC, maintainer chỉ đạo thực hiện bảng B2 đã trình,
gồm quyết định giới hạn R05 trên checkout hội tụ
`736da766eca7c7f891bbfaf0725c422c226099a6`, tree
`9e995083704048cc101701397d9586274c4d5518` và cặp artifact A151
ở trên. CODEOWNERS dòng 1–14 ghi một maintainer giữ các vai trò
code và gán runtime, benchmark, docs cho `@BobbyAxerol`.
Quyết định được ghi theo chỉ đạo của maintainer kiêm owner phạm vi
Q121 performance. Reviewer kỹ thuật Q121 được giao kiểm guide,
hiệu lực giới hạn, artifact và biên nhận độc lập. Quyền đối với
dữ liệu gốc vẫn thuộc custodian của từng nguồn.
[CODEOWNERS](../../../.github/CODEOWNERS) ·
[Gói B2](../../../upgrade/QUANTBT_THREE_TRACK_CONVERGENCE_NEXT_ACT_V1_VI.md#b2--gói-xác-nhận-phạm-vi-và-hồ-sơ-mandatory)

**Phạm vi R05 đã duyệt (`ADOPTED_NARROW_SCOPE`).** R05 Mode 1 giữ `INCONCLUSIVE_BENCHMARK`.
Claim speedup, same-work và chứng nhận hiệu năng Mode 1 nằm ngoài
phạm vi chứng nhận đề xuất cho tuple trên. Giữ các claim mô phỏng/hồi quy
có biên nhận theo từng fixture. Guide §31.7 áp B0/B1/B2 và yêu cầu cùng
workload, economics, fidelity, retention và budget khi có claim hiệu năng.
§35.4 yêu cầu ghi riêng quyết định giảm phạm vi. B0 ELF
`4e39d88ada3ba56602ba69fc461cf5a5217b6586c1926a4c7f40d556f4f55393`
và ENTRY/B1 ELF
`b0f31794c6429a271e228acc85beb2cdd852cd4f7b0d212cef07d10192e46c65`
đã có 84 lượt, với tài chính, lineage và ngưỡng warm trong phạm vi đo.
Cả hai thiếu WorkCapture và counter thực thi gốc; p50/p95/RSS hiện
hành chưa được chứng nhận. Quyết định này xử lý cổng phạm vi R05 trên
tuple đã ghim. Ngoại lệ local có điều kiện ngày 23-11 và verdict số
đo lịch sử đều được giữ trong hồ sơ gốc. [Guide §31.7](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-31) ·
[Guide §35.4](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-35) ·
[Intake hai arm](convergence-r05-comparator-admission.json) ·
[Đối chiếu raw](convergence-a126-r05-cold-readback.json)

Khi cần claim hiệu năng, nhận raw từng invocation của hai arm gốc,
gồm account starts, scored steps, command/fill, FFI/evaluation và phần
work lỗi/dở, hoặc chạy comparator WorkCapture đã đăng ký trên pin mới.
Thử một lượt mỗi arm với cùng tape, economics, seeds, retention và
counters trước khi đo timing. Đổi riêng ELF dưới cùng core chỉ cho
so sánh thành phần native trong scope ấy. So cả package cần core
comparator đã ghim và đủ arm theo guide. [Đăng ký prospective](CONVERGENCE_R05_PROSPECTIVE_COMPARATOR.md)

## ACC-12 · Review phạm vi trên 736da76/A151

Hoàn tất thành phần báo cáo và review phạm vi của
`/rows/309/fields/0` theo guide dòng 7390 cho tập claim mô phỏng
được maintainer giới hạn ở B2. Reviewer Q121 đã đối chiếu Git tree,
ba artifact core/sdist, ELF pin, SHA-256 biên nhận và raw JUnit.
Ba trục dưới đây áp cho tuple hội tụ đã ghim.
[ACC-12 trong sổ](current_acceptance_integration.json) ·
[Guide §37.2](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-37)

| Trục | Trạng thái trên tuple và căn cứ |
| --- | --- |
| `CONTRACT_CONFORMANCE` | `PASS_WITHIN_SCOPE`. A151 có từ chối V3 và matching V4. A155 đạt 9 ca mỗi role cho V11-01 trong scope reader. A156 đạt hai ca Q121 public mỗi role, một ví dụ OMA Rust/V4/OLHC và một archive APF V1 mỗi role. A157 có hai phép kiểm reset raw native cùng ELF và source, tách khỏi phép đếm installed. [A151](convergence-a150-a151-v3-retirement.json) · [A155](../ri/convergence-a155-v11-01-installed-readback.json) · [A156/A157](../convergence-a156-acc09-sdk15-installed.json) |
| `OBSERVED_DATA_INTEGRATION` | `BLOCKED_DATA` ở profile đòi nguồn observed mới hoặc quyền theo dữ liệu gốc. Chứng cứ feed/row-order lịch sử R02 giữ phạm vi đã cấp. Các fixture A151/A155/A156 là tổng hợp hoặc archive public-synthetic. [Scope R02](CURRENT_ACCEPTANCE_STATUS.md#decision-register) |
| `EMPIRICAL_MODEL_CALIBRATION` | `BLOCKED_DATA` ở profile đòi hiệu chuẩn queue/latency/impact. Tập claim mô phỏng đã giới hạn chỉ cấp conformance trong mô hình đã khai báo. [Đối chiếu nguồn và calibration](../q121-16-5/COVERAGE_RECONCILIATION_REPORT.md) |

Giữ riêng `FAIL_RETAINED` của A155 khi lần cài rebuilt vượt giới hạn
scratch và lần A153 hết giờ (exit 124). A155B và lượt A153 thành công
có receipt riêng. A154 đã đọc lại danh mục kỹ thuật 310 Q121 và giữ
lượt verifier lỗi ban đầu. Original, signed shared-sleeve/netting,
observed/calibration và scope hoàn chỉnh của ACC-12 vẫn đi theo owner
tương ứng. `whole_requirement_pass=false`.
[A154](../convergence-a154-owner-evidence-readback.json) ·
[A153](../convergence-a153-v3-roster.json) ·
[Ledger attribution](convergence-a12121-supplied-attribution-receipt.json)

Endpoint/Q121 đồng thuận giữ C1.1 và full BAR1M ngoài phạm vi trên
tuple này. Facade native-currency từ chối input bar trộn tape và
chưa có producer công khai cho typed parent BAR-close. C1.1 giữ
`PUBLIC_PRODUCER_OPEN`. Quyền đọc dữ liệu theo custodian của từng
nguồn. [Review OMA](../oma/oma-12-report.md#maintainer-scope-decision-and-oma-technical-review) ·
[Source binding C1.1](../oma/convergence-a125-c11-source-input.json)

## Các hàng 16.7–16.8 còn áp dụng

| Gate | Bằng chứng giữ được | Phần còn mở, owner và exit |
| --- | --- | --- |
| R01–R03 | R01 Packet A báo cáo 1 MiB và 15 ca đúng scope. R03 pilot và visual của 16.6 đã chốt theo phạm vi. R02 có giới hạn fidelity do owner chấp nhận, ghi từ 13-11 ở `8b077f9d`. | Q121 và data custodian giữ strict sequence, queue/ack latency, empirical calibration và venue-native RFQ/spread ngoài scope đã duyệt. Giữ áp dụng artifact của các chứng cứ cũ theo dependency. [Sổ quyết định](CURRENT_ACCEPTANCE_STATUS.md#decision-register) |
| 16.7 P0–P2 | A151/A153 có ingress, opening maintenance và V4 OCO; /148 có expiry recorded V6 và A144B/A145 có debt/FX và detached restore riêng. | Q121 execution/OMA chốt yêu cầu tương ứng về partial/adaptive TP, product/venue margin, FX và hedge theo từng profile. Profile tổng quát còn cần ledger thực, clock, dữ liệu được phép và oracle. [Handoff P0–P3](Q121_CONVERGENCE_HANDOFF.md#cổng-còn-mở-và-phép-thử-chốt) · [Debt và FX](convergence-foreign-debt-independent-review.json) |
| R04 / P3 | Bốn reduction ghi actual work riêng từng arm, kể cả 14 từ chối trước task trên mỗi arm. A105 ghi đúng attribution của một external-metric result, có cold readback. | Q121 WFO owner/custodian cần ledger gốc lần shadow đầu cho public return, RNG và 144 slot, hoặc disposition riêng giữ `UNKNOWN`. Work lỗi/dở và các đường external metric khác cần receipt tương ứng. [Reconciliation](FINAL_WORK_AND_OWNER_RECONCILIATION.md) · [A105](convergence-current-r04-report-provenance-receipt.json) |
| R06 / P3 | Carry giữ nguồn gốc 28 origins, 3.584 attempts và bốn account. A116 đạt 10 ca W03/P3 trên mỗi A090. A143C đọc lại Mode 4 riêng trong dữ liệu tổng hợp. | Q121 APF/WFO giữ các trạng thái FAIL/UNKNOWN ban đầu. Chốt đường hiện hành theo dependency và đúng limit; khi claim full public result Mode 4, direct parity toàn object và render trên object sống còn thiếu. [Sổ R06](CURRENT_ACCEPTANCE_STATUS.md#decision-register) · [A116](convergence-w04-w03-p3-a116-receipt.json) · [A143](convergence-a143-mode4-producer.json) |
| R07 / P3 | RC01–RC12 có disposition theo owner. A094 có 78 audit accounts, A103 có sáu cut của mười ca composition, A132 có finite retention/lifetime. A157 xác minh lại R121-07 (`/rows/196/fields/2`), gồm `step` và `step_typed` trên raw FullReactiveSessionCore V2 với open bằng close, liquidation equity 0, reset flat, tiny fresh/reused equity 999,9 và IM 20. | Q121 performance và execution giữ cổng plateau/RSS của các owner, workload và nhánh OOM chưa đủ receipt. Cần trace lifetime cùng phép đo plateau theo đăng ký hoặc disposition đúng scope, gồm trạng thái constructor/killed-worker và giữ raw khi lỗi. [RC01–12](convergence-r07-resource-dispositions.json) · [A132](convergence-a132-resource-lifetime.json) · [A157](../convergence-a156-acc09-sdk15-installed.json) |
| ACC-01 và W03/W04 | Năm manifest đã ghim ID/scope/hash/status trên A090. A116 đạt 105 issue cases và 10 ca docs/examples/P3 mỗi vai trò. A151/A153 có migration và roster V3/V4. | Q121 docs/maintainer chốt applicability, migration, examples và issue status theo candidate cuối và phần thay đổi. [ACC-01](convergence-acc01-manifest-binding-receipt.json) · [A116](convergence-w04-w03-p3-a116-receipt.json) |
| ACC-09 và W01/W02 | Sổ giữ 310 records, 734 fields, 96 work packages và 19 follow-up. A097 có các witness hẹp; các lần đính A118–A124 và A127–A135 giữ scope của từng field trên A090. | Owner Q121 execution/APF và reviewer gắn từng clause bắt buộc với public route, artifact và độc lập oracle/negative có kết quả. A156 gắn C03/C04 và BAR client clocks vào cả hai core wheel A151. Global clause vẫn mở. [A097](convergence_current_field_join.json) · [A118–A124](convergence-a118-a124-field-attachments.json) · [A127–A135](convergence-a127-a135-field-attachments.json) |
| ACC-12 và W05/W06 | Đã đối chiếu thành phần báo cáo/review phạm vi B2 trên đúng tuple. Các FAIL, scope chặn và fixture tổng hợp có trạng thái riêng. A152 có review kỹ thuật độc lập và cleanup theo đúng qualifier. | Signed shared-sleeve/netting cần ledger owner. Profile observed/calibration cần quyền và oracle khi áp dụng. Reviewer chốt rollback và ma trận artifact/ABI trên phạm vi còn được claim. Phần remote/portable thuộc gate E. [Guide ACC-09/12](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-42) · [Signed attribution](convergence-a12121-supplied-attribution-receipt.json) · [Gate E](../../../upgrade/QUANTBT_THREE_TRACK_CONVERGENCE_GOAL_APPROVAL_V1_VI.md#e--ci-thực-trên-ứng-viên-đạt-exit) |

### Hai ca A151 đạt trên hai vai trò

- `tests/q12116/test_public_clause_native.py::test_fixed_public_callback_frontier_and_future_price_mutation`
  gọi public native currency strategy trên hai root tổng hợp. C03/C04
  biến giá fill 100→101, giữ prefix trước receipt 12, kiểm fill tại 10
  và so ledger/callback với oracle độc lập. A088 PASS hai vai trò,
  witness `fill_read_frontier`.
- `tests/liquidity_q12109/test_public_depth.py::test_client_bar_observation_cannot_read_final_volume_before_close`
  dùng cùng facade trên một root BAR tổng hợp. Callback tại 5 thấy
  danh sách rỗng và tại 11 thấy `[100, 10, 10, 100, 10, 10]`.
  A088 PASS hai vai trò, witness `bar_before_close`.
  [Hai route và biên nhận gốc](convergence_current_field_join.json)

A156 đạt cả hai ID trên direct và rebuilt của A151, mỗi bản dùng cùng
ELF A090 và đúng fixture nguồn. Kiểm origin và 843 core members
trước/sau. Các biên nhận này gắn hai witness ACC-09 ở scope mô phỏng.
Sổ đầu vào và trạng thái global giữ riêng theo gate áp dụng.
[Biên nhận A156](../convergence-a156-acc09-sdk15-installed.json)

Trong phạm vi local, các nhận định có thể chốt từ bằng chứng sẵn có
gồm hai witness ACC-09 A156, raw dict/typed R121-07 A157 và review
phạm vi ACC-12 ở trên. Dùng lại các receipt đã ghim ở đúng dependency.
R04 lần shadow đầu, R07 toàn phạm vi, authority của signed ledger
và các profile observed/calibration còn đòi đúng đầu vào hoặc
quyết định theo từng clause. Gate E và release theo bước riêng.
Lượt review tài liệu dùng zero SDK, benchmark, optimizer, CI hoặc
I/O dữ liệu Original. Không phát sinh scratch.
