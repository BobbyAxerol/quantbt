# MAC V0.5 · Đối soát trước CI và gói phát hành

**Trạng thái `REMEDIATION_PROPOSED` · 2026-12-10 UTC.** Lượt rà
trên commit `14ca4ac3d5604112982a6a0d45be9d4092da81d3`, tree
`9d51fb891437e388e2a2ffa80044f8762c84a05a`. Hai bản cài offline
dùng core wheel trực tiếp và wheel dựng từ sdist, cùng native ELF P14.
Hai lỗi dưới đây cần đóng trước hosted CI trên ứng viên kế tiếp.
[Unified plan và guide](../../../../upgrade/implement.md#mac-v05-p14)
· [Biên nhận P14](receipt.json) · [Scope P00](../p00/scope.json).

## Phát hiện và tiêu chí đóng

| ID · Owner | Tái hiện trên cả hai bản cài | Exit cần đạt |
| --- | --- | --- |
| **MAC-R01 · P1 · MAC capital, Q121 receipt/risk** | Hai lượt chỉ đổi cơ hội fill từ 2 thành 4 lot tại t7. Alpha A thấy 0 lot đến trước receipt t10 ở cả hai lượt. Capital policy ở t8 đã đọc margin A **40/80**, rồi cấp **100** cho B ở lượt 4 lot. Lệnh B vì vậy được admission và khớp tại t12. | Ra quyết định cấp vốn từ dữ kiện đã giao tại cutoff. Native admission vẫn dùng ledger committed để bảo vệ tài khoản. Hai lượt có cùng policy input và quyết định trước t10, rồi phân kỳ hợp lệ từ t10. Kiểm late receipt, cancel, funding, WFO và cold restore. [Policy view](../../../../src/quantbt/alpha_portfolio/_runner.py#L239) · [Resource bridge](../../../../src/quantbt/alpha_portfolio/_capital_feedback.py#L40) |
| **MAC-R02 · P1 · MAC SDK, Q121 WFO** | Hai factory trả hai instance riêng giữa A và B, rồi tái dùng chúng ở lượt `backtest()` thứ hai. Lượt đầu **3 fill/NAV 1.030**, lượt hai **0 fill/NAV 1.000** nhưng cùng run SHA. Factory tạo instance mới cho cả hai lượt giữ **3 fill/NAV 1.030** mỗi lần. | Chặn strategy hoặc policy instance tái dùng trước khi mở tài khoản. Giữ semantics factory mới, API và chạy song song. Kiểm hai lượt tuần tự, hai session đồng thời, restore, slotted actors và WFO; dùng hợp đồng hiện có nếu bao phủ được. [Lifecycle](../../../../src/quantbt/alpha_portfolio/_runner.py#L188) · [Owner guard WFO](../../../../src/quantbt/backends/_financial_wfo_ownership.py#L10) |
| **MAC-R03 · Phát hành · Release owner** | Core và native candidate còn mang version **1.3.0/0.4.5**. Cặp cùng số đã có trên PyPI. Ghép core ứng viên với ELF PyPI cũ trả `UNSUPPORTED_NATIVE_CAPITAL` trước factory. | Cặp đề xuất **core 1.4.0/native 0.4.6** vì có API MAC mới và phương thức native bổ sung. Xác nhận version/tag khả dụng trước thay version. Kiểm registry, lock, pin exact companion, ABI/capability refusal, artifact và consumer matrix. [Core PyPI](https://pypi.org/project/quantbt-engine/1.3.0/) · [Native PyPI](https://pypi.org/project/quantbt-native/0.4.5/) |

## Bằng chứng đối soát

- **355/355 ca mỗi bản cài**, cùng danh sách JUnit theo thứ tự. Gồm
  88 MAC, 107 same-bar/BAR1M và vòng đời, 66 chronology owner,
  80 funding/risk/thanh lý và 14 contract workflow/package identity.
  Hai lượt harness chronology đầu được giữ lại. Một lượt thiếu
  thư mục capture. Lượt kế tiếp thiếu `NUMBA_DISABLE_JIT=1` của bộ
  owner. Lượt cuối dùng đúng điều kiện của workflow.
- **13 điểm cold restore** khớp quyết định vốn, fills và ledger.
  Funding gốc của A **−4**, correction thành **−8**, NAV **990 → 986**,
  B giữ funding **0**. Funding 0 giữ NAV **994** và correction không
  đổi tiền giữ NAV **990**. Hai cửa sổ WFO cùng nguồn nhưng khác cutoff
  cho NAV **1.030/1.000** và execution digest khác nhau.
- Tape bốn phút BTC/ETH OKX giữ **4 fills**, NAV **1.000,08180** theo
  Decimal oracle với giá khớp mô hình. Lượt này dùng capture đã ghim
  P00. Cổng đối chiếu venue vẫn theo profile.
- So tám refs local, gồm `origin/dev` và `origin/main` ở lần fetch
  trước. Nhánh hội tụ có một commit riêng về Python nhúng trong
  `native-release.yml`. File workflow ở ứng viên trùng bản đó. Bộ test
  ứng viên bao gồm kiểm `PYO3_PYTHON`, `purelib` và Cargo lock, cộng
  các kiểm tra kế tiếp. Unified plan là điểm giao tài liệu. Đọc mới refs
  và issue khi vào gói triển khai.
- Cleanup ba venv thử nghiệm thu **87.732.224 byte**, **3.519 inode**.
  Xác minh lại **499 tệp** cùng manifest nguồn, wheel, sdist và ELF
  P14. Biên nhận và raw logs ở
  `.maturin/mac-v05/pre-release-audit-001/receipt.json`.

## Gói xin duyệt một lần `mac-v05-audit-to-release`

| Mốc | Việc làm, owner và exit |
| --- | --- |
| **A · Đóng lỗi trước CI** | MAC, Q121 và WFO xử lý MAC-R01/R02 và mọi lỗi tái hiện trong scope. Ghim cặp version đã duyệt cho MAC-R03 trước khi dựng artifact cuối. Kiểm literal giá/số lot, clock, margin, fee/cash, restore và identity. Dùng lại bằng chứng 2.919 ca P14 đúng dependency; hai bản cài phải chạy các ca trực tiếp chịu ảnh hưởng và guard cặp native cũ. Ghi source/ELF/roster, xem lại release blockers, cleanup và commit local. |
| **B · Hosted CI** | Release owner chạy Core CI và Native Gate bằng exact SHA/tree của ứng viên sau A. Xử lý lỗi trong scope và ghim lại identity khi có commit mới. Exit là cổng xanh kèm JUnit, import origin và artifact hash. |
| **C · Tích hợp và chứng nhận bản phát hành** | Đọc mới refs, đối chiếu overlap và đưa PR hội tụ vào `dev` sau các checks. Ghi issue theo clause, release notes/migration và rollback. Tái kiểm cây tích hợp nếu source thay đổi. Exit là hồ sơ exact SHA/tree và bằng chứng hai core roles. Native Release Certification dùng tag cuối ở D, với RC trên `dev` khi cần kiểm trước promotion. |
| **D · Promotion và phát hành** | Theo quyền duyệt trong gói, đưa `dev` lên `main` qua PR, kiểm cổng trên ref cuối và tạo tag khớp đúng tip `main`. Native Release Certification trên tag kiểm đủ native CPython 3.11–3.13 trước khi publish. Publish native, xác nhận có đủ wheel trên PyPI, rồi publish core theo workflow từ GitHub Release. Protected environment tiếp tục theo quyền GitHub của repo. |
| **E · Nghiệm thu public và bàn giao** | Cài mới đúng cặp từ PyPI và chạy Public Native Consumer Proof. Kiểm API MAC hai alpha, representative legacy, restore/ledger, origin, ELF, pin, rollback và kết quả issue. Exit gồm gói evidence build, CI, public install, cleanup và sổ nợ sau release. |

A1 clock/ledger và A2 runtime/actor có thể rà và viết test song song,
dùng lại reviewer khi được giao. Tích hợp qua cùng financial owner,
kiểm diff trước commit và chạy reconciliation sau khi ghép. B–E đi theo
cổng phụ thuộc. Mỗi mốc giữ owner, exact SHA/tree, artifacts, fail logs,
test và disposition. Kiểm dung lượng và inode, bọc build/test nặng bằng
`primus-build`, giữ dự phòng 5 GiB và 100.000 inode trước khi chạy.
[Runbook cleanup](../../../BUILD_TEST_CLEANUP.md)
· [Quy trình phát hành](../../../testpypi_release_checklist.md#production-sequence).

## Phạm vi công bố và issue

Phát hành MAC linear net, một tài khoản, một đồng quote, instrument
rời nhau theo alpha. Defer các tuple MAC BAR1M, same-symbol hedge,
nhiều ví, segregated/hybrid, venue margin và parity paper/live.
Giữ Q121 16.7–16.8/R08/ACC-12 rộng, R05 `INCONCLUSIVE`, OMA 23 ID
và RI 29 signoff theo claim. Các evidence gates của sản phẩm standalone
được giữ theo đúng tuple đã nghiệm thu.
[Q121](../../q121-16/CURRENT_ACCEPTANCE_STATUS.md)
· [OMA](../../oma/NEXT07_AUTHORITY_CROSSWALK.md)
· [RI](../../ri/CONVERGENCE_SIGNOFF_GATES.md).

- Trang issue công khai liệt kê hai issue mở. **#70** có route atomic
  modeled theo net output trên native family và migration từ legacy;
  cần gắn đúng ba leg, fees, rollback cash/reserve/depth và cold restore
  trước khi dùng closing keyword. **#71** tách rebase Original khỏi
  migration và lỗi Open/wick V4. Chỉ đóng khi decision migration đáp ứng
  phạm vi issue, hoặc có đối chứng Original được cấp quyền.
  [Danh sách GitHub](https://github.com/BobbyAxerol/quantbt/issues)
  · [Issue #70](https://github.com/BobbyAxerol/quantbt/issues/70)
  · [Issue #71](https://github.com/BobbyAxerol/quantbt/issues/71)
  · [Sổ exit theo clause](../../../../upgrade/QUANTBT_NEXT_RELEASE_QUALIFICATION_PLAN_VI.md#next-release-issues).

**Cổng duyệt.** Duyệt A–E, version mục tiêu và quyền push/hosted CI,
PR/merge/tag/publish theo exit. Mở A trước. Chứng nhận hosted bắt đầu
trên ứng viên sau remediation. Các quyết định production research và
profile mới theo gate đã ghi ở P00 và sổ từng owner.
