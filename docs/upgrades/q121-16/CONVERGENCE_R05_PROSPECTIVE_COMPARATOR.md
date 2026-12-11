# Q121 R05 · Đối chứng Mode 1 có đo actual work

**Status `INCONCLUSIVE_BENCHMARK`.** Cặp release đã chạy đủ 56 lượt
trên workload Mode 1. B0/ENTRY lịch sử vẫn thiếu bộ đếm thực đo.
[Kết quả local](#nghiệm-thu-local--kết-quả-cặp-release-trên-c579f71) ·
[Guide V1.4 §31.7](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-31) ·
[Admission đã khóa](MODE1_FINAL_MATCHED_ADMISSION.md).

| Input | Pin và phạm vi |
| --- | --- |
| Fixture | `tools/q121_runtime/public15_cases.py::make_case("wfo_mode1")`, SHA-256 `212075a1eca08ad59da4c89c483b7d075238c8e9c97bcc57e414feee40c4b287`. Tape `5b38cf86ee866e726c39ae670ba6bd7d1c449994d53afd1da73e9d520b57600b`. 4.096 daily bars tổng hợp, bốn fold 365 ngày, global Mode 1, 16 TPE attempts, seed 731, full trial ledger, compact finance, tắt prepared/reuse. |
| Đối chứng | Native wheel có WorkCapture `796637c2b25773981833f2a0fdb51d05e03e83397c5eea525b94dc0ab128c393`, ELF `b2e51d79c7f8188837f15a6d07190a1e2b6dc40a92b770529faf9f8e765ae852`. Receipt `current-public-wfo-work-01/candidate.json` SHA `6ccc83e127f724b83ff83e671da9d70db116d9dc38771b8d921996ce2f7fcefe`. |
| Ứng viên | Core A149 `076a486ceb9a392d14d58ed1a37341e285b2fcfd` và ELF ghi trong biên nhận A149. Ghim lại nếu ứng viên cuối đổi. Cùng SDK với hai ELF chỉ cấp claim so sánh thành phần native. Claim cả package cần core comparator đã ghim hoặc quyết định scope của owner. |
| Adapter | Dùng worker đã kiểm `current-public-wfo-work-01/worker.py` SHA `ce02be9455f9b8e41e6a959cf574977cb8b54efd7a3313542e296c3a29521e84` và `bindings.py` SHA `88eb87a69ff98d9dc449f3cfd82f701702f0c5e203f7412cfa9cd0105f291b5f`. Đối chiếu origin và capability của mỗi arm trước khi tạo account. Dùng public factory và `capture_actual_work(..., lineage=True, legacy=True)`. |

**Exit đủ điều kiện so sánh.** Một lượt public mỗi arm, tối đa 16 proposals
và 129 invocation slots mỗi arm. So 15 trường financial, 14 tọa độ
lineage và toàn bộ actual counters theo unit/schema, gồm native
starts/result/error, scored steps, strategy dispatch, command, fill và
FFI. Giữ work dở và lỗi. Xác minh oracle độc lập rồi mới đánh giá
latency. Lượt cũ giữ 14.450.688 byte và đã đo 61 starts, 23.076 steps,
1.543 fills, 61 FFI, callback `NOT_APPLICABLE`. Đây là đối chiếu custody,
chưa phải số đo mới. Envelope tham chiếu mỗi lượt 120 giây, 2 GiB RSS,
64 MiB scratch, 96 MiB retained, chạy một worker và giữ 5 GiB dự phòng.
Kho cũ 528 MiB còn xấp xỉ 1 MiB trước A149, nên cần phong bì mới giữ raw
đúng phạm vi trước khi thực thi. [Work receipt cũ](CURRENT_PUBLIC_WFO_WORK_REPORT.md)

**Exit hiệu năng.** Giữ roster khóa 3 warmup + 20 lần đo warm ghép
cặp + 5 cold mỗi arm, giữ thứ tự xen kẽ và báo cold riêng. Hai arm là
56 lượt và 896 proposals, với cùng retention, work và economics. Giữ
ba arm khi scope gốc yêu cầu. Áp dụng CI thống kê 95% đã khóa, block 4,
16.384 draws PCG64 seed 731, tỷ số p50 ≤1,05, p95 ≤1,10, RSS ≤1,10.
Thử eligibility trước. Q121 performance owner chốt scope arm, envelope
đo và custody trước khi chạy timing. Chưa chạy benchmark cho hồ sơ này.
[Comparator lịch sử](convergence-r05-comparator-admission.json) ·
[Build A149](../oma/convergence-a149-a134-installed-reader.json)

## NEXT-07 · Đối chứng actual work và phạm vi timing

Nguồn đối chứng `2152fae` khớp cả 520 pin của lượt Mode 1 lịch sử.
Native đối chứng dùng wheel/ELF đã ghi ở bảng trên. Ứng viên dùng
core/ELF của [exit HP14](../../../upgrade/implement.md#hp14-exit-elf-moi-3e6dd5a).
Hai lần thử ghép ELF lịch sử với core mới hơn bị guard từ chối ở trial
đầu, một lần do cặp phiên bản, một lần do fingerprint registry. Giữ log
và trạng thái của phần work đã quan sát.

Trên cặp đủ điều kiện về work, 15 trường tài chính, 14 trường lineage
và 16 lần ask/tell mỗi arm khớp. Mỗi arm đo được 64 lượt sinh chiến lược
và 61 account native, gồm 44 IS, 16 counterfactual và một deployment.
Đếm từ native thu được 23.076 bước chấm, 1.543 lệnh, 1.543 fill và
61 lần qua FFI. Callback có trạng thái `NOT_APPLICABLE`. Giữ các
trạng thái failed, canceled và unreturned ở 284 ca kiểm ledger và
population. Ledger lịch sử mất vẫn `UNKNOWN`.

Toàn bộ 56 lượt giữ cùng khối lượng và đầu ra đã đăng ký. Rà profiler
xác minh ELF ứng viên được dựng ở dev profile còn ELF đối chứng ở
release profile. Ghi các mẫu này là `INCONCLUSIVE_BUILD_PROFILE_MISMATCH`
cho claim hiệu năng. Lượt đo speed trên ứng viên ghép cần hai ELF có
cùng cấu hình build và đúng scope phát hành. Phép thử mới cũng giữ
B0/ENTRY lịch sử ở `INCONCLUSIVE` vì thiếu bộ đếm gốc.

Biên nhận `mode1-work-qualification.json` lưu dưới
`.maturin/next-07/debt-closure/wfo/`, SHA-256
`cc6f8d5826eb1e83b1f410d5f7be22b925f992dd53565672a6309974c2f8f821`.

### Pre-CI · Khôi phục đúng đối chứng release

Đã xác minh 520 member core đối chứng, 334 đầu vào Rust và wheel
release đã ghim. Giữ lại worker Mode 1 và protocol 56 lượt. Runner
kiểm source/tree của ứng viên và dùng wheel release mới của ứng viên
cùng core đã ghim. Hai lượt eligibility tiếp tục là điều kiện trước
khi chạy đo. Claim timing cần receipt trên cặp release. Runner local[^r05-evidence-1] ·
Biên nhận đối chứng[^r05-evidence-2].

Lượt `native-build-release-003` dựng ứng viên bằng release profile đã
ghim cho đối chứng. Hệ thống gửi `SIGKILL` khi đang biên dịch
`quantbt-engine`. Lượt dừng sau 127,48 giây, đỉnh RSS 1.617.220 KiB.
Giữ log lỗi và manifest nguồn trong `.maturin/next-07/debt-closure/qualification/`.
Kết quả latency/RSS trên cặp release vẫn `INCONCLUSIVE`. Khi có wheel
release đạt trên ứng viên, giữ đúng hai bộ nguồn đã ghim và chạy lại
eligibility cùng 3 warm-up, 20 cặp warm và 5 cold mỗi arm để xét các
ngưỡng đã khai. [Unified plan](../../../upgrade/implement.md#next-07-debt-closure)

Trên cặp core và ELF local của runtime `d84ee04`, lượt eligibility
`eligibility-candidate-dev-005` khớp lại 15 hash tài chính, sáu bộ đếm,
lineage và đủ 16 lần ask/tell với arm lịch sử. Số byte logic được giữ là
2.845.807 ở ứng viên và 2.843.826 ở đối chứng. Biên nhận giữ hai số đo cùng
định nghĩa về output bytes. Trạng thái latency và RSS của phép so release
vẫn `INCONCLUSIVE`. [Ứng viên](../../../upgrade/implement.md#next-07-debt-runtime)

### Nghiệm thu local · Hai lượt dựng release trên ứng viên 11b4168

Cả hai lượt xác minh SHA/tree, core wheel và wheel đối chứng trước
khi dựng. Release profile đã ghim dừng bằng `SIGKILL` tại
`quantbt-engine`, lần lượt sau 155,20 giây và 56,22 giây. Đỉnh RSS
là 2.169.092 và 2.180.204 KiB. Lượt thứ hai tái dùng dependency cache,
chọn một CPU và giảm số arena của allocator. Hai arm tiếp tục dùng
cùng protocol. R05 giữ `INCONCLUSIVE` với 0 mẫu timing của ứng viên
này. Điều kiện đóng là release wheel đúng nguồn, cặp eligibility đạt
và đủ 56 lượt theo protocol đã đăng ký.
Biên nhận R05[^r05-evidence-3] ·
[Thứ tự nghiệm thu](../../../upgrade/implement.md#next-07-local-first-exit).

### Nghiệm thu local · Kết quả cặp release trên c579f71

Đã dựng wheel release ứng viên. Eligibility khớp workload, kết quả
tài chính, lineage, 16 đề xuất và actual work. Mỗi arm ghi 61 account
starts, 64 strategy evaluations, 23.076 bar chấm, 1.543 lệnh và
1.543 fill. Số byte kết quả giữ lại là 2.845.807 ở ứng viên và
2.843.826 ở đối chứng. Cả hai arm dùng origin đã xác minh.
Biên nhận eligibility[^r05-evidence-4].

Đã chạy 3 warm-up, 20 warm và 5 cold ở mỗi arm theo thứ tự cặp
đã ghim. Driver đợi worker giải phóng mẫu trước khi gửi lượt kế.
Latency và RSS dùng cùng điểm ghi trước cleanup mẫu. Tất cả mẫu
qua kiểm actual work cùng kết quả đã ghim.

| Phép đo | Tỷ số ứng viên/đối chứng | Khoảng tin cậy 95% | Ngưỡng |
| --- | ---: | ---: | ---: |
| p50 | 1,0388 | 1,0168–1,0764 | 1,05 |
| p95 | 0,8584 | 0,8473–1,0529 | 1,10 |
| RSS cực đại | 1,0147 | Mô tả | 1,10 |

Kết luận latency và R05 là `INCONCLUSIVE` do cận trên p50 vượt
ngưỡng đã đăng ký. Đây là kết quả của đủ 56 lượt trên cặp release
đã qua eligibility. B0/ENTRY lịch sử giữ `INCONCLUSIVE`.
Mẫu gốc[^r05-evidence-5] ·
Thống kê[^r05-evidence-6] ·
[Unified plan](../../../upgrade/implement.md#next-07-local-release-qualification).

### Chẩn đoán profiler trên cùng cặp release

Bật `perf_01_profile` cùng full trial retention trên mỗi arm thực thi
đủ 16 đề xuất rồi lỗi khi tạo archive. Builder dùng cờ cấu hình Boolean
như payload metrics. Sửa builder để giữ cờ ở lớp cấu hình và để bước
finalize hiện có ghi snapshot đo vào bảng `performance`. Kiểm lại bằng
public endpoint và đọc lạnh bảng, 11 ca source đạt trên ELF ứng viên đã
ghim. Lỗi đối chứng[^r05-evidence-7]
· Lỗi ứng viên[^r05-evidence-8]
· JUnit[^r05-evidence-9]

Mỗi arm release chạy một lượt chẩn đoán hợp lệ với cùng bản sửa archive
áp dụng trong tiến trình. Hai wheel giữ nguyên hash. Giữ đủ retention,
15 hash finance, lineage, sampler và census đã ghim. Kết quả giữ thêm
269 byte logic ở mỗi arm cho snapshot profiler.

| Phạm vi đo | Đối chứng (ms) | Ứng viên (ms) |
| --- | ---: | ---: |
| Chuẩn bị và bind | 280,9 | 265,6 |
| Chấm các cửa sổ | 1.401,9 | 1.409,2 |
| Sinh output chiến lược | 77,3 | 82,9 |
| Adapt và tạo research audit trong engine | 55,6 | 63,4 |
| Trong engine chưa gắn phase | 53,6 | 54,5 |
| Public call ngoài snapshot profiler | 392,3 | 729,0 |
| Toàn bộ public call | 2.261,7 | 2.604,5 |

Chấm cửa sổ chiếm nhiều thời gian nhất ở cả hai lượt. Phần chênh giữa
hai lượt tập trung chủ yếu ở khoảng ngoài snapshot. Khoảng này đi qua
finalization và account deployment của public endpoint. Một mẫu mỗi arm
chưa xác định được bước nào tạo ra chênh lệch. Trạng thái R05 giữ
`INCONCLUSIVE` theo phép thử 56 lượt đã đăng ký. Đối chứng[^r05-evidence-10]
· Ứng viên[^r05-evidence-11]
· Cleanup[^r05-evidence-12]

[^r05-evidence-1]: `.maturin/next-07/pre-ci-work/wfo/run_r05_after_cleanup.sh` · SHA-256 `03b73c4db4fe759a202989df58e9cad787997169aae7cebb1dc9088171c41e78`
[^r05-evidence-2]: `.maturin/next-07/pre-ci-work/wfo/r05-baseline-verified-003.json` · SHA-256 `d90d4a8fa549a34d410c45182ad3338ff460bc81d9033a07df72169e21ca39a2`
[^r05-evidence-3]: `.maturin/next-07/pre-ci-work/qualification/r05-local-exit-qualification.json` · SHA-256 `7298159f53c58528e5e61df078950875d729e03328b32f8ded7fd1b83441f477`
[^r05-evidence-4]: `.maturin/next-07/pre-ci-work/wfo/local-spill-001-measurement/eligibility-pair.json` · SHA-256 `80c35162b0b918ba7aeb08ba2de7175dd0f2b4b0e709f26dfd9298ff850193dd`
[^r05-evidence-5]: `.maturin/next-07/pre-ci-work/wfo/local-spill-001-measurement/timing-matched-samples.jsonl` · SHA-256 `2a2171aa067ced7c4d90c5dc1ad652ffeff73e6b6ff1c95c6c9b4200bb490e20`
[^r05-evidence-6]: `.maturin/next-07/pre-ci-work/wfo/local-spill-001-measurement/timing-matched-summary.json` · SHA-256 `68b620c8b1fa5af035c9f4c3884bff9d99dcb82057856c73bcdc028271e39e36`
[^r05-evidence-7]: `.maturin/next-07/r05-phase-profile-001/comparator.log` · SHA-256 `4193631a670212d909ab2322c34d52f22e4c585d4e32618eff3e9d3d197d1d6d`
[^r05-evidence-8]: `.maturin/next-07/r05-phase-profile-001/candidate.log` · SHA-256 `3f40c69aadd9be9138d8acd785938eb2ad952f44ac8b10af41529a91dcc5c3f2`
[^r05-evidence-9]: `.maturin/next-07/r05-phase-profile-001/source-test.xml` · SHA-256 `2cbe5b4eb1aaeba380b35c8191767dcb10e8c27324ec74178390c7274118a1c0`
[^r05-evidence-10]: `.maturin/next-07/r05-phase-profile-001/comparator-repaired.profile.json` · SHA-256 `aec76011887fab719bcb03fd1a550b9451fc55bdcb581ded3ee22cffe792d6af`
[^r05-evidence-11]: `.maturin/next-07/r05-phase-profile-001/candidate-repaired.profile.json` · SHA-256 `6e2ca2dccb34a1c609506e14307e51a04e4e99096e14c71b6306f0b00bc705cf`
[^r05-evidence-12]: `.maturin/next-07/r05-phase-profile-001/cleanup.json` · SHA-256 `9abddf351f4adaa238c0d4584f17ebd7583d57306cffa1a0ea72304a5e1ca24d`
