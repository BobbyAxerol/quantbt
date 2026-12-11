# Q121 · B6 trước CI, đối chiếu các mục còn áp dụng

Ngày 02-12-2026 UTC. Checkpoint bắt đầu B6
`7971248f9b51259b64c7194e426b317d212a4781`, tree
`f5b74c54f426766c2d6a3e75b6947879e4753413`. Runtime và hai core
wheel A151 giữ nguồn `06aa0eb23d85fda9578c0e6fdb418e108851fb10`,
native ELF A090. Các nguồn manifest, test và scope dùng theo chứng cứ
đã ghim. Phần áp dụng bắt buộc của 16.7/16.8 vẫn mở.
[Guide Q121-16](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-16) ·
[B6](../../../upgrade/QUANTBT_THREE_TRACK_CONVERGENCE_NEXT_ACT_V1_VI.md#b6--gói-duyệt-một-lần-cho-toàn-bộ-phần-còn-lại-trước-ci) ·
[Scope đã duyệt A158](../convergence-a158-owner-scope-dispositions.json)

## Năm manifest và ba cổng ACC

Đã xác minh SHA-256 và kích thước của 15 file trong phần binding, gồm năm
bản freeze, chín liên kết lịch sử và data manifest scoped A090. Các trạng
thái payload và điều kiện owner được giữ theo đúng thời điểm. Matrix giữ
310 requirement, 734 field và 96 work package.
[Register gốc](current_acceptance_integration.json) ·
[Index năm manifest](five_manifest_reconciliation.json) ·
[Hash và scope từng manifest](convergence-acc01-manifest-binding-receipt.json)

| Manifest | Binding kế thừa và phần còn áp dụng |
| --- | --- |
| `acceptance_coverage_matrix` | Bản `q121-01/evidence` → `acceptance_closure_v1_4.json` → `final_coverage_overlay.json`. G-ALL-ROWS và G-AFFECTED-APF cần field → route/oracle/negative → artifact A151 hoặc disposition theo claim. |
| `acceptance_data_manifest` | Bản `q121-01/evidence` → `q121-16/acceptance_data_manifest.json` → `convergence-a090-acceptance-data-manifest.json` theo bốn tuple đã ghim. G-DATA-FINAL và G-DATA-AXES giữ quyền dữ liệu, units, ba clock và giới hạn theo mỗi profile. |
| `certification_scope_matrix` | Bản `q121-01/evidence` → `q121-16/certification_scope_matrix.json` → `release_capability_matrix.json`. A158 là quyết định mới nhất cho phạm vi hẹp. G-ALL-ROWS, G-AFFECTED-APF và G-DATA-AXES giữ các điều kiện chưa định danh đủ. |
| `real_strategy_pilot_registry` | Bản `q121-01/evidence` → `q121-16/real_strategy_pilot_registry.json` → `documentation_example_results.json`. G-PILOT/G-PRESETS/G-AFFECTED-APF phân biệt dữ liệu tổng hợp, pilot nguồn, hoạt động yêu cầu và replay/counter thực tế. |
| `test_execution_plan` | Bản `q121-01/evidence` → `q121-16/test_execution_plan.json` → `full_test_and_mutation_index.json`. G-ALL-ROWS và G-MUTATION-ROSTER cần ca thực tới route/oracle/negative cùng dependency, log, PASS/FAIL/skip và cleanup. |

| Cổng | Pointer và trạng thái |
| --- | --- |
| ACC-01 | `/rows/298/fields/0`. Metadata của năm manifest đã xác nhận và giữ nguyên. Artifact A151 và các output delta là successor về phạm vi, theo đúng tuple của từng receipt. |
| ACC-09 | `/rows/306/fields/0`. Gắn named witness của A097/A156, bổ sung A160B restore `/148` đúng hai packet. CAU-05 `/rows/274/fields/0` có A177 đạt ca hai symbol trên mỗi wheel A151, thấy symbol 1 sau receipt 40. Whole-clause vẫn cần đối chiếu theo route, oracle độc lập và đối chứng cho mọi field bắt buộc. [Biên nhận A177](convergence-a177-cau05-received-quotes-a151.json) |
| ACC-12 | `/rows/309/fields/0`. A158 hoàn tất phần review owner theo scope đã duyệt. Conformance hẹp có bằng chứng. Observed và calibration vẫn theo grant, profile và literal oracle khi claim đòi hỏi. Giữ ledger signed/shared-sleeve và các FAIL đã ghi. |

## Exit theo phase

| Gate | Bằng chứng và việc còn phải xử lý |
| --- | --- |
| 16.7 P0 · clock/risk | A151/V4 và A153 giữ các ca niêm phong ở open, maintenance, future suffix và OCO. A156 giữ C03/C04 tại 10→12 cùng BAR client clocks 5/11. Các profile rủi ro/cơ chế ghi nhận khác giữ exit tại đúng ma trận. [A151](convergence-a150-a151-v3-retirement.json) · [A153](../convergence-a153-v3-roster.json) · [A156](../convergence-a156-acc09-sdk15-installed.json) |
| 16.7 P1 · bracket và multi-TP | A163B đạt sáu ID Q121-10 trên từng role A151. Bảo vệ đúng 3/10 lot yêu cầu, xử lý full-or-cancel theo ack, giữ 5 lot sau late fill và chia TP 2@110 + 3@120. Adaptive campaign, partial exposure/fees ngoài fixture và venue-native policy giữ owner riêng. [Oracle bracket](../q121-10/phase-report.md) · [A163B](convergence-a163-p1-quick-installed.json) |
| 16.7 P2 · product/venue | A160B đọc lạnh hai packet paid-expiry /148 trên cả hai role A151. A164 đạt hai ca borrow/reserve và hai ca maintenance 250/450 trên mỗi role A151. [A164](../oma/convergence-a164-modeled-policy-coarse-sdk.json) A144B/A145 có debt/FX, margin và detached restore trên A090. Đối chiếu applicability trên A151 khi claim cùng profile. Dữ liệu effective của venue, FX thực, hedge/account bên ngoài scope tổng hợp cần owner. [A160](convergence-a160-paid-expiry-readback.json) · [A144B/A145](convergence-foreign-debt-independent-review.json) |
| 16.7 P3 · reports, WFO và tài nguyên | A116 giữ 10 case W03/P3 trên A090. R04 giữ `UNKNOWN` cho ledger shadow đầu của 144 slots/RNG. R05 giữ `INCONCLUSIVE_BENCHMARK`, với Mode 1 speedup, same-work và performance certification ngoài phạm vi. R06/A143C giữ giới hạn direct full-result và live render. R07 dùng RC01–12, A132 finite lifetime và A157 reset. Cần đúng plateau/retention/OOM theo profile được claim. [R04](FINAL_WORK_AND_OWNER_RECONCILIATION.md) · [R06/A143C](convergence-a143-mode4-producer.json) · [R07](convergence-r07-resource-dispositions.json) |
| 16.8 W01 · oracle/challenge | A097/A156 public, A160B cold, A163B P1/Quick có literal route/custody. Chốt từng field với evidence + negative phù hợp. Q121 execution/APF và reviewer giữ first divergence và profile chưa có witness. |
| 16.8 W02 · installed | A151 direct/rebuilt, 843 source members, exact ELF và package/build pins. A152, A155, A156, A160B và A163B cho từng danh sách thực chạy. Platform/remote matrix CPython 3.11–3.13 theo E. [A152](../convergence-a152-retirement-delta.json) |
| 16.8 W03 · docs/examples | A116 giữ doc/examples đã chạy trên A090. A151/A153 giữ migration V3/V4 và evidence path, A156 giữ ví dụ Rust/V4/OLHC và archive APF public-synthetic. Q121/APF cần gắn các example/preset áp dụng vào route và artifact cuối. [A116](convergence-w04-w03-p3-a116-receipt.json) |
| 16.8 W04 · issue matrix | A116 giữ 105 ID trên mỗi role cho #68–#72 và regressions #30/#41 cùng các issue đã đăng ký. Mỗi issue giữ trạng thái field, first divergence, evidence/limitation và quyết định owner, theo phiên bản của chính nó. [Roster và scope W04](convergence-w04-w03-p3-final-applicability.json) |
| 16.8 W05 · release matrix/rollback | A160B kiểm forward readback trên A151. A045 là rollback bốn packet trên tuple /147. A161 là inverse A151→A090 của sealed feedback. Q121 maintainer/reviewer chốt khả năng rollback của từng profile đã giữ, cùng code và fixture đúng tuple. [A160B](convergence-a160-paid-expiry-readback.json) · [Sealed feedback](../oma/convergence-a161-sealed-feedback-rollback.json) |
| 16.8 W06 · review/handoff | A158 scope và review độc lập local giữ theo component. Q121/APF ghi đủ residual, authority và candidate manifest cho signed shared ledger, observed/calibration và scope còn lại. E chờ đủ điều kiện trước CI và duyệt riêng. [Guide và Gate E](../../../upgrade/QUANTBT_THREE_TRACK_CONVERGENCE_GOAL_APPROVAL_V1_VI.md#e--ci-thực-trên-ứng-viên-đạt-exit) |

## 19 follow-up

Pointer trong `current_acceptance_integration.json`. Attachments A090
giữ chứng cứ theo runtime gốc. Dùng lại theo đúng dependency và chạy delta
khi public path bị ảnh hưởng. Mỗi hàng giữ chính điều kiện phát sinh từ
profile được claim.
[Dữ liệu gốc 19 mục](convergence-19-behavioral-followups-status.json) ·
[A118–A124](convergence-a118-a124-field-attachments.json) ·
[A127–A135](convergence-a127-a135-field-attachments.json)

| ID | Pointer | Chứng cứ hiện giữ và exit còn áp dụng |
| --- | --- | --- |
| I72-02 | `/rows/81/fields/0` | A112 six flow-timing/dependence cases, phạm vi tổng hợp, giữ difference của actual capital path. |
| API-29 | `/rows/130/fields/0` | A119 ENVIRONMENTS bốn stage qua archive tổng hợp. Discovery thực chỉ khi có claim và quyền nguồn. |
| R121-07 | `/rows/196/fields/2` | A107 installed và A157 source/raw với hai biến thể reset sau liquidation, tiny fresh/reused parity. RNG/eligibility/funding cursor của owner khác theo scope riêng. |
| HDA-03 | `/rows/232/fields/0` | A120 từ prepay tới claim paid, reserve, fee và hai insufficient-spendable. Giữ missing final NAV ở outcome dở. |
| HDA-05 | `/rows/234/fields/0` | A120 hai revaluation inverse-wallet tại fixed state. Các profile account/settlement khác cần oracle riêng. |
| HDA-06 | `/rows/235/fields/0` | A120 CALL/PUT one-sided kink và domain với policy đóng băng. Smooth point và các profile mảng rủi ro khác giữ riêng. |
| LEG-09 | `/rows/254/fields/0` | A118 hai partition và trạng thái reject của một partition giữ fill còn lại. Margin/venue compound rộng hơn theo owner. |
| ACC-04 | `/rows/301/fields/0` | A112 tám sparse 120-day carry và posting đã đăng ký, theo inputs và retention đã ghim. |
| R121-05 | `/rows/194/fields/2` | A114 compound và A123 fault/reset; A153 hiện hành qua raw FFI dùng code 2, không đổi oracles. Public endpoint Q121-08/10 cần từng route proof khi claim. |
| API-21 | `/rows/122/fields/0` | A112 literal inception/absent/missing, trong scope panel đã đăng ký. |
| A121-08 | `/rows/213/fields/2` | A112 delayed/stale/missing clone và common clock, theo đúng cohort nhỏ. |
| A121-12 | `/rows/217/fields/2` | A119 OVERLAP, 32 quan sát, bốn block và một lineage. |
| A121-17 | `/rows/222/fields/2` | A119 revision weights; A127 ngưỡng non-null và A131 public contribution có khoảng ước lượng cắt ngưỡng. Giữ exploratory/inconclusive theo interval gốc; adoption cohort khác cần owner. |
| A121-21 | `/rows/226/fields/2` | A109 attribution tổng hợp có phần không phân bổ, không trừ phí hai lần. Claim signed shared-sleeve, netting, collateral cần actual ledger owner. |
| CAU-11 | `/rows/280/fields/0` | A122B đi qua explicit guard trước I/O với `dynamic_refit` và `namespace_only`. Dynamic live refit chờ public contract, authority và oracle nếu claim. |
| LEG-05 | `/rows/250/fields/0` | A118 spendability và partial next leg. Unwind chỉ đóng qua witness lifecycle tương ứng. |
| LEG-06 | `/rows/251/fields/0` | A120 actual fee currency và lot/minimum/rounding. Mỗi unsupported profile giữ exact bound. |
| API-06 | `/rows/107/fields/0` | A049 exact reused-core prefix/watermark. Claim multi-chunk cần receipt rõ số chunk, cutoff và ownership. |
| API-14 | `/rows/115/fields/0` | A119 CASH và METRIC_FLAT_S1. Signed native cash thực và authority nằm ngoài hai sample này. |

## Kiểm lại delta theo profile

A163B kiểm sáu ID P1 và ba ID RI Quick trên từng wheel A151.
Hai archive Quick cùng hai bản chỉnh adverse khớp từng byte giữa role.
Archive gốc giữ package 91 net 18, fee 2 cùng package 92 có net null.
Mutation đổi riêng 18 thành 19 và bị đối chứng từ chối. Lượt đọc archive
giữ zero financial replay và normalization. A163 lỗi selector trước
collection ở exit 4, có biên nhận riêng và zero test đã chạy.
[Biên nhận A163/A163B và node IDs](convergence-a163-p1-quick-installed.json)

Nếu chứng nhận giữ profile recorded V6 foreign debt của A144B trên A151,
bốn selector dưới đây là delta nhỏ đã có oracle. Dùng exact fixture và
cùng native ELF. A144B gốc đo 56,7 giây trên hai role A090. A145 giữ
tám lượt restore detached theo tuple tiền nhiệm. Ngưỡng cho claim là
kết quả đúng về fixing gốc, stale FX và rounding theo từng owner trên
public route tương ứng.
[Biên nhận A144B](convergence-a144b-foreign-debt-causal-fx.json) ·
[Biên nhận A145](convergence-a145-foreign-debt-detached-compatibility.json)

```text
tests/q12116/test_physical_imported_foreign_debt_restore.py::test_foreign_principal_and_interest_keep_original_fixings_across_restore[isolated]
tests/q12116/test_physical_imported_foreign_debt_restore.py::test_foreign_principal_and_interest_keep_original_fixings_across_restore[cross]
tests/q12116/test_physical_imported_foreign_debt_restore.py::test_stale_foreign_quote_does_not_reprice_accrued_interest_from_the_future
tests/q12116/test_physical_imported_foreign_debt_restore.py::test_scope_rounds_each_owners_net_foreign_cash_without_rounding_the_debt_twice
```

Các mục đang chạy và kết quả phải ghi theo chính scope. ATM-10 là phép
ghép riêng trong A118–A124, với C02/C04/C07, snapshot lifetime C02
và các giới hạn về native causation ID/venue. Các chỉ số từ mẫu tổng hợp
giữ class conformance. Không cộng số role vào số requirement và không
suy một oracle đơn lẻ thành PASS tất cả 19 follow-up.

## NEXT-07 · Đối chiếu trước CI trên runtime 007

Runtime local đã ghim là `9e80592a739797734bcb600ec15adcee05fa9d5d`,
tree `cd2ce5dbcfe330e510e8735bfbc2cd13f949f983`. Core direct và core
dựng từ sdist cùng SHA-256 `0d5452a2…`. Native wheel 007 có hash
`98270771…`, ELF `8aa1faa3…`. Hai role kế thừa 1.286 ID và năm
refusal riêng, rồi chạy lại 57 ID mỗi role trên 007. Phép kiểm bổ sung
dưới đây chạy thêm trên role direct của tuple này. Mỗi ứng viên có
thay đổi source phải đối chiếu delta và ghim lại artifact liên quan.
Biên nhận runtime[^b6-evidence-1] ·
[Unified plan](../../../upgrade/implement.md#next-07-pre-ci-scope-review)

**ACC-01 · W03/W04.** Đọc lại đủ 15 hash của năm manifest cùng các
snapshot và scoped successor. Sổ giữ 310 ID, 734 field, 96 WP và
179 nhóm join lịch sử. Bốn field kỳ vọng của ATM-10 và ACC-01/09/12
mang nhãn lịch sử `MISSING_SPECIFIC_WITNESS`. ATM-10 đã gắn chứng
cứ theo scope riêng, ACC-01 có chứng cứ metadata, ACC-09 có các ca
được nêu dưới đây, ACC-12 có review ba trục. Mỗi scope vẫn giữ
`whole_requirement_pass=false`. W04 dùng sổ #68–#72 và #30/#41
đã ghim để đối chiếu đúng route/issue chịu ảnh hưởng ở ứng viên cuối.
[Frozen manifests](five_manifest_reconciliation.json) ·
[Issue matrix](convergence-w04-w03-p3-final-applicability.json) ·
Register 005[^b6-evidence-2]

| Profile · gate | Public route, oracle và ca đối chứng | Phạm vi rollback hoặc điều kiện còn mở |
| --- | --- | --- |
| Q121 lattice, multiplier, TWAP và callback · P0/W01, ACC-09 | Giữ bốn ca installed C01Q/C01E/C02 và C03/C04 mỗi role. C02 target 5, fill 1 và `DEADLINE_INCOMPLETE`. C03/C04 đổi giá fill sau cutoff và giữ prefix callback, fill ở 10, receipt ở 12. Ba ca bổ sung direct chạy callback BAR, báo giá hai symbol và mutation size nguồn. Ở clock 5 chưa thấy volume close, clock 11 thấy volume đã niêm phong. Callback 39 thấy symbol 0, callback 41 thấy 0 và 1. Đổi depth tương lai giữ prefix trước 40 và giữ size source 5 sau receipt 20. | Rollback 006 chạy lại bốn public ca trên wheel tiền nhiệm đã ghim. Scope hiện hành dùng đúng book/BAR nguồn và callback frontier. Queue priority với trace observed, latency và full coverage của toàn bộ mandatory field vẫn theo từng profile. |
| Recorded V6 foreign debt · P2/W01–W02 | Bốn ca direct từ sổ A144B trên native stream. Detached isolated/cross giữ report net 111 và −99, gốc 20 và lãi 4 đã trả, FX accrued count 8 và paid count 4. Stale fixing từ chối repricing theo tương lai. Ca rounding giữ scope opening 436, debt 24, equity 412. | A145 giữ các tuple detached tiền nhiệm riêng. 006 không bao phủ inverse rollback của toàn bộ recorded V6 foreign-debt profile. Chốt khả năng downgrade trên đúng packet nếu profile được đưa vào claim. FX và tier effective của tài khoản thực vẫn qua quyền nguồn. |
| Pooled BAR1M và linear admission · P0/P2/W05 | 208 execution và 235 risk trên mỗi role 005, gồm IOC theo depth và FX của ví collateral thứ ba theo seal. 007 chạy lại các ca bị ảnh hưởng. | Precollateral native có delayed pooling, thiếu riêng `bar1m_cross_pool_collateral_fx_v1` và từ chối trước khi mở owner. 006 kiểm refusal delayed pooling trên native công khai cũ. Data, schedule và product/profile ngoài scope đã kiểm giữ cổng riêng. |
| HTF V4/OLHC và fixed-fact · W03 | Ví dụ direct có 24 bar UTC, một buy 1 ở open 108,5, phí 0,0434, NAV 20.015,4566 và zero replay. Fixed-fact dùng cùng execution identity, NAV 100/120/108/90/110, coarse DD 0 và fine DD 0,25. | Đây là chứng cứ ví dụ trên direct 007. Đối chiếu role rebuilt và phần ảnh hưởng của artifact kế tiếp trước khi công bố exact current role. Fixed-fact dùng lưới quan sát đã khai, BAR1M vẫn opt-in. |
| APF archive V1 và RI Quick CLI · W03/W05, ACC-12 | Đọc tám file nguồn public-synthetic theo hash gốc. Giữ archive/manifest ID, deposit 50, TWR 0,10 và physical funds growth 0,65. Zero I/O table trước cutoff, zero execution/minute calls. Quick API và CLI cùng dossier ID, JSON và byte của export. | Lượt so report-ID tuyệt đối ban đầu giữ FAIL. Recompute mới thêm 12 field về availability, gồm hai nhãn clock và các timestamp path/valuation. Tất cả field cũ giữ nguyên. Report đã lưu tiếp tục dùng identity riêng của nó. 006 có Quick native cash append/restore và expiry qua hai detached boundaries. |

JUnit bảy ca direct[^b6-evidence-3] ·
Ví dụ và archive[^b6-evidence-4] ·
Diff archive[^b6-evidence-5] ·
Rollback 006[^b6-evidence-6]

**ACC-12 và exit R08.** Conformance còn giới hạn ở route, input và
oracle trong receipt. Observed integration cần trace và quyền theo
từng profile. Calibration cần mẫu đo hợp lệ trước khi claim queue,
latency, impact hoặc fill. A158 giữ review đã ký của tuple A151.
Giữ R04 lần shadow đầu ở `UNKNOWN`, R05 timing ở
`INCONCLUSIVE` khi profile build khác, và phần retention/plateau
R06/R07 theo workload riêng. Còn chốt các profile và field bắt buộc
chưa có witness/authority, các phép rollback tương ứng với claim,
CI trên đúng SHA/tree và quyết định release. [R05](CONVERGENCE_R05_PROSPECTIVE_COMPARATOR.md) ·
[R06/R07](NEXT07_R06_R07_MODE4_EVIDENCE.md)

Một worker offline, không build. Bảy ca direct dùng 28,69 giây và
đỉnh RSS 258.040 KiB. Ví dụ direct đạt trong 7,54 giây, đỉnh RSS
259.600 KiB. Giữ prelaunch exit 126 và lần so report-ID thất bại.
Sau kiểm tra file đang mở, dọn đúng thư mục scratch trống, giữ
consumer đang hoạt động và kiểm lại 10 hash. Dung lượng trống quan
sát giảm 16.384 byte và bốn inode trong lúc ghi receipt. [Runbook](../../BUILD_TEST_CLEANUP.md) ·
Receipt tổng hợp[^b6-evidence-7]

[^b6-evidence-1]: `.maturin/next-07/debt-closure/qualification/final-runtime-007.json` · SHA-256 `e03f56d42d5313634ec6360e1545780c7cc94955496fe19d000a0a959985ceae`
[^b6-evidence-2]: `.maturin/next-07/debt-closure/qualification/candidate-register-005.json` · SHA-256 `fe347a13fbcc5b13140ebfc14709de10d8f2f6031bf4a5373f6c6ce24db36d78`
[^b6-evidence-3]: `.maturin/next-07/pre-ci-work/evidence/q121-public-delta-002.xml` · SHA-256 `bb30a06439bc380ca5bbf3f9d6f364b88d41139b984500e2bcc9c1e1187790a9`
[^b6-evidence-4]: `.maturin/next-07/pre-ci-work/evidence/public-examples-002.json` · SHA-256 `fcbb63eb6b605d9d97b74c183b3dccb5f96947d0ad9c007bde93d0b6cf7e29b1`
[^b6-evidence-5]: `.maturin/next-07/pre-ci-work/evidence/public-examples-002-archive-delta.json` · SHA-256 `f5fe00b64d07e5d217644a5712b780ff2aa04d3ac28a7d968abc5ffae7054ed5`
[^b6-evidence-6]: `.maturin/next-07/debt-closure/qualification/rollback-public-006.xml` · SHA-256 `cc42dc8935225615093bf1438175258bdd232412182542d071c2961cc1e88cfd`
[^b6-evidence-7]: `.maturin/next-07/pre-ci-work/evidence/pre-ci-profile-readback.json` · SHA-256 `072e0118bf2f43a2e5928324f67b30069787234b5423fd84be846220335be320`
