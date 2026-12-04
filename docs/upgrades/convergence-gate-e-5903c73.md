# Gate E B8 · Nghiệm thu kỹ thuật nhánh hội tụ

`PASS_SCOPED` trên `5903c7391c3be5821f7f347239f4dfd01e128bc0`,
tree `1c9c4090f48b209f22b2f3fce9fa9dd9d5755a76`. Gate E đạt
đủ sáu job hosted, 268 ca archive local và bảy phần kỹ thuật RI
phụ thuộc CI. Quyết định phát hành vẫn theo cổng owner.
[Phạm vi B8](../../upgrade/QUANTBT_THREE_TRACK_CONVERGENCE_GOAL_APPROVAL_V1_VI.md#phần-ri-được-chốt-bằng-gate-e)

| Workflow · attempt 1 | CPython 3.11 job / artifact | CPython 3.12 job / artifact | CPython 3.13 job / artifact |
| --- | --- | --- | --- |
| [Core 47179648931](https://github.com/BobbyAxerol/quantbt/actions/runs/47179648931) | `144515028144` / `15770606238` | `144515028714` / `15771465184` | `144515028593` / `15773205702` |
| [Native 47179656669](https://github.com/BobbyAxerol/quantbt/actions/runs/47179656669) | `144515057487` / `15763420607` | `144515057637` / `15763011990` | `144515056921` / `15763092089` |

Core hoàn thành **209 shard trên mỗi phiên bản Python** và ghi đúng
dấu roster 268 ID trong cả ba log `Test`. Native đạt các bước Rust,
ABI, P0 ledger, numeric, trace và transaction. Đã kiểm checkout,
source-to-package parity, wheel RECORD, smoke cài sạch, sdist và
checksum của sáu artifact. Hash ELF của hai workflow khớp theo
từng phiên bản Python. Sáu artifact và log chính thức được giữ
cùng manifest. [Biên nhận job, artifact và log](ri/convergence-gate-e-5903c73-step58.json)

Verifier local đối chiếu **268/268** theo node ID, source Git,
JUnit và custody. Hai ca đối chiếu hồ sơ U02/U03 gốc chạy
installed với artifact đã ghim. Các ca tổng hợp tương ứng nằm
trong Core. Lỗi và chi phí lịch sử có receipt riêng. Manifest
SHA-256 `534c2f84569a3623d9f618c7e7a5eca14270a315ea5835b56075831425db224f`.
Proof local SHA-256 `53cb407c7289cadef86285cad9f809541a80bd233560ba42d8b7cc35ab718d00`.
[Roster](../../tests/core_archive_roster.json) · [Luật verifier](../../tools/verify_core_archive_receipt.py)

## Step 58 của RI

Tất cả bảy hàng dưới đây đạt `PASS_SCOPED`. Artifact Native
CPython 3.12 `15763011990` đạt **60/60** ca installed riêng
biệt. V11-01 gồm năm ca core-only và bốn ca core + native.
Các nhóm bổ sung gồm 28 ca, 13 ca critical pairs, tám outcomes
và hai CLI có đối chiếu tiến trình con. A207 xác nhận ba yêu
cầu thiếu capability bị chặn trước khi tạo session. Ca đối
chứng dùng ELF A204 và ghi đúng hai fill.
[Biên nhận từng selector và rollback](ri/convergence-gate-e-5903c73-step58.json)

| Step 58 | Phần kỹ thuật đã chốt |
| --- | --- |
| #01 | Pin checkout, source/package parity, ABI và V11-01 trên artifact installed. |
| #11 | Native Rust/ABI và các ca depth, recorded reports, imported cash, durable lifecycle. |
| #12 | Sáu job đúng pin và đủ 268 ID archive local. |
| #19 | Canonical producer, typed readback, Native replay, Quick cash và outcome projection. |
| #27 | Provider vintage và lifecycle budget trên artifact đã kiểm. |
| #28 | Quick, Research, Forward, APF dossier và provenance của CLI. |
| #29 | Sáu artifact, archive, A207 rollback, critical pairs và đối chiếu sổ 64 disposition V12. |

## Phạm vi bàn giao trước release

| Track | Bằng chứng và phần còn mở |
| --- | --- |
| Q121 | Gate E bao phủ cặp source và artifact hội tụ, các route execution, ledger và APF trong roster. R05 giữ `INCONCLUSIVE` và chưa có claim tốc độ/same-work. Các điều kiện còn lại của ACC-12 và 16.7–16.8 theo sổ Q121. [Handoff Q121](q121-16/Q121_CONVERGENCE_HANDOFF.md) · [Sổ trước CI](q121-16/CONVERGENCE_PRE_CI_Q121_REVIEW.md) |
| OMA | V4 là route chronological được công bố, V3 cho yêu cầu chạy mới bị chặn bằng `EVENT_V3_RETIRED`. BAR1M giữ opt-in trên endpoint được hỗ trợ. Các fixture đã kiểm gồm lifecycle, protection, funding theo lịch, maintenance có độ trễ trong phạm vi mô hình và one-way long/short. Full BAR1M mặc định tắt. Cross/hedge rộng hơn và claim venue/paper/live tiếp tục theo scope và 23 ID thẩm quyền. [Hợp đồng V4 và BAR1M](../ohlcv_execution.md) · [Sổ OMA](oma/oma-12-report.md) |
| RI | Bảy phần kỹ thuật Step 58 đã đạt. Cả 29 signoff phát hành vẫn `OPEN`. Original, signed cash/FX, membership và archive thực giữ điều kiện theo claim. RI-10 production là `PLAN_ONLY`. RI-F giữ 0 lượt xem và 0 outcome được đọc. [Sổ signoff](ri/CONVERGENCE_SIGNOFF_GATES.md) |

Gói này chứng nhận lần chạy `workflow_dispatch` theo B8. Workflow
Core hiện chỉ kích hoạt manifest archive ở trigger này. Cổng PR
hoặc push thường cần được đối chiếu theo chính sách tích hợp trước
khi ghép nhánh. Artifact đã nghiệm thu được bàn giao cho quyết
định release của maintainer. [Cấu hình Core CI](../../.github/workflows/ci.yml)
