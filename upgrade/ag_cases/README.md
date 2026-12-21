# Kiểm định độc lập của Antigravity

[Tra 221 commit theo nội dung](COMMITS_VI.md) · [Tra SHA và từng tệp thay đổi](files.tsv)
· [Tệp nguồn và SHA256 theo từng vòng](sources.json)
· [Sổ kỹ thuật và xử lý sai khác](../QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#tiếp-nhận-độc-lập-ag79103)
· [Kế hoạch chung](../implement.md).

## Phạm vi lưu tại đây

Antigravity viết các ca độc lập tại worktree AG. Codex đối chiếu, tái
chạy theo gói và tích hợp trên nhánh causal. Tại e6fabf4, AG79–285 có 207 số vòng,
226 module kể cả các bản bổ sung và 8 module RETEST. Mỗi bản có
`source_sha256` từ hồ sơ bàn giao, `sha256` của tệp trong Git và
hash biên nhận gốc. Tám docstring bỏ đường dẫn Python riêng của máy.
AG86 bỏ một dòng trống cuối tệp. Codex thay kỳ vọng vị thế AG283 bằng oracle độc lập và thêm đối chứng sai một lot. Những tệp còn lại giữ nguyên câu lệnh thực thi.
Giữ log, JUnit, wheel, ELF và các lần thử lỗi trong kho bằng chứng
local theo quy tắc cleanup.

Đây là bộ kiểm theo từng ứng viên, chạy tường minh ngoài roster CI
mặc định. Một vòng có thể gồm lỗi engine, giả thuyết sai, hồi quy hoặc
profile bị từ chối. Đọc ghi chú của vòng trước khi diễn giải kết quả.
Ví dụ, lần nghiệm thu AG79–103 và RETEST trên nền cũ giữ 308/314 ca
đạt. [Sáu sai khác đã phân tích](../QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#ag79103--sửa-và-kiểm-nguồn)
và [quy tắc funding sau sửa](../../docs/upgrades/q121-05/carry_contracts.md)
giải thích vì sao cần giữ cả kỳ vọng cũ. Không dùng việc thu thập đủ ID
làm chứng nhận cho toàn bộ runtime.

## Chạy từ thư mục gốc của worktree

Sử dụng Python 3.12 trong môi trường đã cài cặp wheel của ứng viên
cần kiểm và các phụ thuộc của vòng. Đọc [cleanup](../../docs/BUILD_TEST_CLEANUP.md)
trước khi chạy. Lập ngân sách, kiểm dung lượng và inode, ghi danh sách
scratch cần thu hồi. Lệnh đầu kiểm nguồn và hash, lệnh hai liệt kê ca,
lệnh cuối chạy rõ các vòng đã chọn.

```bash
primus-build --lane check --wait -- python -IB upgrade/ag_cases/replay.py
primus-build --lane check --wait -- python -IB upgrade/ag_cases/replay.py --collect
primus-build --lane check --wait -- python -IB upgrade/ag_cases/replay.py AG276 AG280 --junit .maturin/ag-local-276-280.xml
```

Dùng tên JUnit mới mỗi lần. Lưu stdout kèm đường dẫn import và hash
của core cùng ELF. Muốn kiểm đối chiếu hai vai trò, chạy lại trên bản
cài thứ hai và so cùng ID, dữ kiện kinh tế, phiên bản và hash. Trình
chạy này không dựng wheel hoặc ghi vào workload của AG. Native 0.4.6
và core 1.4.0 có nhiều bản local nên luôn kiểm hash của đúng gói.

## Quy tắc nhận vòng tiếp theo

1. Đối chiếu bản sao từng lượt với nguồn, pin artifact, JUnit, workload,
   mức gọi endpoint thật, oracle và ca âm. Ghi rõ giới hạn nếu thiếu.
2. Tách lỗi runtime khỏi lỗi kỳ vọng hoặc thiếu dữ liệu. Khi có lỗi
   runtime, giữ repro trước sửa, commit bản sửa cùng test bảo vệ,
   rồi kiểm lại các route chịu ảnh hưởng trên đúng artifact.
3. Commit nguồn kiểm đã đối chiếu và cập nhật chỉ mục, guide và
   implement.md. Ghi SHA, đường dẫn và kết quả vào kênh chung.
   Tách commit sửa nghiệp vụ, test và phân công khi khác mục đích.

## Những phát hiện đã dẫn đến thay đổi mã

| Phát hiện | Cách xử lý và nơi kiểm |
|---|---|
| AG81-F01 | `f55364c` và `a535935` kiểm vị thế tại fixing và chặn trade cũ đến sau khi đã ghi funding. [Ca kiểm](../../tests/q12116/test_ag_funding_cutoff.py). |
| AG82-F01b, F02, F03a/b, AG90-F01 | `f55364c` sửa thứ tự giải phóng vốn, haircut, chuyển tiền có phí, quyền rút khi còn vị thế và phí cấp tài khoản. [Ví](../../tests/q12116/test_ag_wallet_priority.py) và [vốn](../../tests/q12116/test_ag_pool_capital.py). |
| AG85-F01, F02, F04 | `f55364c` xử lý NAV không định giá được, cutoff và dữ liệu giá chưa được biết. [Kiểm APF](../../tests/q12116/test_ag_apf_cutoff.py). |
| AG89-F01, AG107-CAND | `f55364c` rồi `374ab03` giữ quyền GTC đủ tiền và giới hạn IOC theo depth, số lot và ví khả dụng. [Đối chứng](../../tests/q12116/test_ag107_pool_depth.py). |
| AG91-F01 | `3cde18f` sửa hai công cụ lưu archive và [kiểm trang audit](../../tests/q12116/test_ag_packed_financial_pages.py). |

[Giới hạn và hợp đồng từng trường hợp](../QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#ag79103--sửa-và-kiểm-nguồn)
vẫn áp dụng. AG81-F02 phụ thuộc thứ tự journal. AG82-F01a phụ thuộc
quy tắc chia phần dư. AG85-F03 có thể thiếu bộ đếm toàn kỳ. Không
suy ra hỗ trợ sửa mọi fill hedge từ AG88 hay thanh lý trì hoãn ba
tài khoản từ AG89-F02. Một lỗi có thể được nhiều vòng tái hiện.

## Kiểm lại AG276–285

- [Kết quả và SHA256](verification.json) gồm 390 ID mỗi vai trò,
  256 của AG276–280 và 134 của AG281–285. Mỗi vai trò dùng bản cài
  riêng. Trường `first` là hash JUnit của gói đầu, `second` của gói sau.
  Trường `stream` ghi số lần gọi adapter trong gói sau.
- Tại e6fabf4, kho có 2.548 ID thu thập được. Còn 2.158 ID lịch sử
  ngoài lượt chạy lại này. Các ca Codex nằm trong tests/q12116.
  Kết quả gộp khử trùng theo tên module và ID có tham số.
- Xem [AG283](test_ag_r283_shared_joint_split_two_basis_swap_owners_1unit_funding_threshold.py)
  để đối chiếu vị thế vật lý với lượng thực của từng chủ. Dữ kiện
  kỳ vọng H1b được tính từ lệnh mở và ngưỡng funding.


## Kiểm lại AG286–290

[Biên nhận theo từng vai trò](verification-286-290.json) nối thêm
140 ID của AG. Tại 2474ac0 kho có 239 module. Các bản gốc AG286, AG288
và AG290 đã chạy trước khi chỉnh nội dung docstring về NAV, mark
và clock. Đối chiếu cây cú pháp của toàn bộ phần thực thi trước và sau.
Dùng `git show e6fabf4:upgrade/ag_cases/sources.json` để kiểm manifest
của lượt AG276–285. Manifest tại 2474ac0 bao gồm AG286–290.

AG290 kiểm lỗ ở hai mức giá sát nhau khi pool còn long ròng.
[Kiểm bổ sung của Codex](../../tests/q12116/test_pool_stress_side_switch.py)
tách riêng việc đổi dấu vị thế ròng và đối chiếu từng ví.

## Kiểm lại AG291–295

[Biên nhận](verification-291-295.json) ghi 134 ID trên mỗi wheel,
gồm 110 ID mới và 24 hồi quy. Kho có 244 module. Dùng
`git show 2474ac0:upgrade/ag_cases/sources.json` để tra manifest
trước gói này. Với AG291, AG292 và AG295, bản lưu chỉnh mô tả
sau lượt chạy và giữ nguyên cây cú pháp thực thi. SHA nguồn AG
và SHA bản lưu nằm trong [danh mục](sources.json).

[Ca tách lệnh](../../tests/q12116/test_split_profit_owner_bill.py)
kiểm số lot tính funding của từng chủ khi cùng đóng vị thế.
[Ca sửa phí](../../tests/q12116/test_offsetting_quote_corrections.py)
kiểm phí từng lệnh dù hai thay đổi bù trừ hết trên cùng ví.

## Nhận từng vòng theo READY

Từ gốc worktree causal, ví dụ đọc AG296 ngay khi AG ghi READY.

```bash
python3 -IB upgrade/ag_cases/check_ready.py ../ag-audit-79-85 296
```

Bộ đọc dành cho attempt-001 trên pin a535935. Nó dùng cặp stem đã
ghi trong origin.json, đọc trực tiếp manifest, nguồn và hai bản sao,
JUnit, workload và trace. Mỗi ID chỉ có một hàng ở mỗi vai trò.
Kết quả PRELIMINARY cho phép kiểm độc lập ngay khi vòng khác đang
chạy. Xác minh lại manifest khi nhận DONE, kiểm cleanup của gói và
chạy lại hai bản cài trước khi chuyển ACCEPTED. Các lần chạy trước
phải đọc theo exit code. Ví dụ AG296 v1 ở cả hai vai trò đã đạt,
v2 bổ sung kiểm lý do từ chối và bar khớp lệnh.

## Đối chiếu AG296–325

[Xem số ca, SHA và giới hạn từng nhóm](verification-296-325.json).
Kho có 274 module sau lần nhập này. Chạy `python3 -IB upgrade/ag_cases/replay.py`
để kiểm toàn vẹn nguồn. Lệnh mặc định chỉ kiểm nguồn. Khi chạy pytest
phải dùng primus-build và đúng bản cài theo biên nhận.

Các witness intake nằm trong `.maturin/codex-depth-ag300/` của worktree
causal. AG310 dùng tên cũ `nodeid`, cột `tag` chứa new/regression và
`kind` chứa ENGINE/GUARD. Bộ đọc riêng ở đó giữ nguyên bản gốc và
kiểm SHA artifact khi đối chiếu ID rút gọn. AG309, AG313 và AG325
đã được sửa mô tả trong module lưu trữ, AST thực thi giữ nguyên.
Đọc lại báo cáo và gửi lại lệnh là hai phép kiểm riêng.

## AG326–335 và lượt thay thế

[Biên nhận](verification-326-335.json) dùng `accepted_per_wheel` cho
số nghiệm thu cuối. AG326 có hai lượt cùng tên file. Đọc lượt 2 bằng
`python3 -IB upgrade/ag_cases/check_ready.py ../ag-audit-79-85 326 --attempt 2`.
Mặc định vẫn kiểm lượt 1. Khi nguồn hiện tại khác bản đã niêm phong, bộ
đọc từ chối ghép nhầm hai lượt. Biên nhận vẫn giữ riêng kết quả 30 ID
đầu đã kiểm trên đúng bản sao. Dùng 70 ID lượt 2 thay cho 30 ID này.

Witness nằm trong `.maturin/codex-path-order-326/`. Kho hiện có 284
module, kể cả AG326 lượt 2. AG328 dịch payment qua thời điểm thực thi
trong khi giữ mốc depth. AG332 dịch giao dịch mua qua mốc bán. AG335
đổi giá quy đổi từng phía, giữ lượng bán trong giới hạn sở hữu.

## AG336–345

[Đối chiếu 299 ID](verification-336-345.json) trên mã nguồn fbc3ea5,
hai bản cài có cùng ELF. 260 ID được gắn nhãn mới, 39 hồi quy. Sáu
cặp trong AG339 dùng cùng đầu vào khi mã phục hồi là 1. Coi mỗi cặp
là một đối chứng, không cộng sáu lượt lặp vào độ phủ mới. AG341 thay
lượng thoát cùng thứ tự vào. AG343 tính ví tương đối theo chi phí
mỗi lần quét. AG345 có hai fixture tách biệt cho revision và epoch.
Xem [đối chứng giữ nguyên đầu vào khác](../../tests/q12116/test_isolated_trailing_and_depth.py).
Archive giữ AST thực thi, sửa mô tả và chú thích theo fixture đã nhận.

## AG346–349 · Phép đối chiếu trước khi chạy lại

[Đối chiếu số học](reconciliation-346-349.json) trên attempt-001.
Từ gốc worktree, dùng các intake đã lưu cùng gói gốc của AG.

```bash
python3 -IB upgrade/ag_cases/reconcile_346_349.py ../ag-audit-79-85 .maturin/codex-intermarket-336
```

Bộ đọc mặc định vẫn yêu cầu đúng mã đang có ở worktree AG. Khi đọc
lịch sử, cung cấp cả SHA-256 manifest lẫn SHA-256 test từ lần nhận
ban đầu. Kết quả chỉ có trạng thái HISTORICAL_ONLY. AG347 và AG348
đã thay đổi kể từ lần chạy này. Xem [giới hạn của từng oracle](../QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#ag346-reconciliation).

## AG346–355

[Biên nhận 418 ID](verification-346-355.json) trên e2d27fc.
AG347 và AG348 dùng attempt-002. Các vòng còn lại dùng attempt-001.
[Đối chiếu độc lập](reconcile_346_355.py) nhận tệp JSON chứa các hàng
workload của một vai trò, bỏ qua trường exp và kiểm 360 hàng quan sát.

```bash
python3 -IB upgrade/ag_cases/reconcile_346_355.py .maturin/codex-ag346-355/receipts/direct.json
```

AG352 trong kho đọc lượng TP2 từ lệnh 102. Hash của bản AG gốc và bản
tích hợp được lưu riêng trong sources.json. Khi đọc biên nhận, dùng
mục stronger cho phép kiểm chủ lệnh. Mục ag giữ lịch sử gốc.

## AG356–360

[Biên nhận](verification-356-360.json) gồm 161 ID trên từng bản cài.
[Kiểm tra độc lập](reconcile_356_360.py) dùng 132 hàng có trường
`got`, kiểm lại một bất biến bị cố ý làm sai trên từng hàng. Các lần
sửa dữ liệu trong bộ nhớ không tính thành ID thử mới.

```bash
python3 -IB upgrade/ag_cases/reconcile_356_360.py .maturin/codex-ag356-360/receipts/direct.json
```

## AG362

[Hai vai trò installed](verification-codex-362-369.json) kiểm 54 ID
của AG362. Bản lưu thêm yêu cầu hai fill SL đúng lượng và giá rồi
về flat. Số vòng trong chỉ mục có thể không liên tục khi một gói
đang được nhận từng phần. Xem từng ID và hash trước khi tính tổng.

## AG361–365

[Đối chiếu hai bản cài trên e2d27fc](verification-361-365.json) gồm
88 ID chạy lại và 54 ID từ kết quả AG362 ở trên. Tổng 142 ID mỗi vai
trò. Xem [oracle theo vòng](../QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#ag361-365-baseline)
để phân biệt 112 hàng đối chiếu số với 30 ID kiểm bằng assertion.

## AG366–375 và AG376, 377, 379

[357 ID](verification-366-375.json) và [106 ID](verification-gap-376.json)
trên từng bản cài e2d27fc. AG368-RETEST-003 có 12 ID của AG và 12 ca
Codex bổ sung phí theo fill. Dùng `normalized_rows` trong
[installed_rows.py](installed_rows.py) để đối chiếu thư mục đã di chuyển.
Chỉ bỏ tên thư mục ở phần trước dấu `::` đầu tiên. Ví dụ AG371, hai
tham số `2-canonical price/quantity encoding` và
`3-canonical price/quantity encoding` phải giữ hai ID khác nhau.
Từ chối khóa trùng, ID lỗi và trường hợp JUnit không khớp workload.
