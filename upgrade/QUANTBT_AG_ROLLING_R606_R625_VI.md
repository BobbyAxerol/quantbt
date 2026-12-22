# Goal quantbt-ag606-625

Phiếu cho AG trên nhánh kiểm định. Đọc từ worktree
`upgrade/local/causal-execution-conformance` các tài liệu [quy tắc](../AGENTS.md),
[cleanup](../docs/BUILD_TEST_CLEANUP.md), [unified plan](implement.md),
[guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#ag606-625),
[S4](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#primus-s4) và
[giao thức](QUANTBT_AG_ROLLING_R236_R255_VI.md#kiểm-soát-bằng-chứng-vòng-này).
Các liên kết tương đối trong bản sao tại kênh chung tính từ phiếu gốc.
Đọc CHANNEL.md và CANDIDATE_AG81B_a535935.md trong ag-coordination-79-85.

## Thứ tự

ACK phiếu mới. Giữ thứ tự các lô đã giao. Hoàn tất [AG586–605](QUANTBT_AG_ROLLING_R586_R605_VI.md) trước rồi nối ngay AG606–625. Bàn giao từng ID qua CHANNEL ngay
khi niêm phong. Phân biệt bằng chứng lịch sử với ứng viên mới.
Không đổi job đã xếp hàng. Khi có guard, lưu đúng loại và mã lỗi.
Khi có mismatch, lưu ca đỏ tối thiểu và tiếp tục phần độc lập.

Trước khi thử bất biến tương lai, chứng minh hai input khác nhau sau cutoff. Khi thử trigger giữ nguyên limit. So clock ACK thực trong report, không suy từ thời điểm gửi.

## Cách chạy và bằng chứng

- AG giữ worktree ag-audit-79-85 tại 04e38c7, tools 43fbdf6, hai
  bản cài direct và rebuilt a535935, ELF c5c9d637. Kiểm import origin,
  hash và helper trước mỗi lượt, Python 3.12 -I -B. Không lấy module
  từ cây causal để chạy với wheel AG. Đường dẫn test dưới đây tính từ
  tests/q12116 của AG trừ nơi ghi khác.
- Chỉ ghi test mới tại tests/q12116 và evidence tại .maturin/ag-audit
  theo quy trình AG325, liên lạc qua CHANNEL.md bằng flock. Codex giữ
  việc sửa runtime, kiểm ứng viên và commit. Không sửa Git, host, dữ
  liệu hay pipeline. CI, push và phát hành vẫn dừng.
- Một worker, một yêu cầu chạy hoặc chờ qua primus-build. Dùng quick
  cho fixture ngắn đã biết đủ dư dưới 768 MiB, probe cho lượt nhỏ,
  check cho suite vừa. Không chạy chồng hay thay đổi tiến trình.
  Chờ 5 phút thì báo BLOCKED kèm lane, thời gian và lý do, tiếp tục
  chuẩn bị dữ liệu tổng hợp và phép tính độc lập. Giữ nguyên job đó.
- Mỗi vòng dự toán 1 GiB tăng thêm, kiểm trước dung lượng và inode,
  chừa 5 GiB và 100.000 inode. Kiểm kê scratch trước khi chạy, chỉ
  dọn mục tái tạo được đã ngừng dùng. Giữ hash, log lỗi, nguồn, môi
  trường hiện dùng và artifact. Đính kèm chênh lệch thực sau cleanup.
- Trước từng vòng ghi ba giả thuyết và công thức dự đoán trên đầu vào.
  Kiểm request thực với upgrade/ag_cases và các attempt có sẵn. Trùng
  thì dẫn ID và hash cũ, chuyển sang nhiễu mới có thể đổi kết quả.
  Tách số cấu hình kinh tế, số checkpoint, ID test, guard và hồi quy.
  Dùng số nguyên, Decimal hoặc Fraction ở biên. Không suy quyết định
  dự kiến từ fill thực. So theo chuỗi đầy đủ, giữ nhiều fill cùng ID.
- Mỗi vòng có đối chứng hai phía của biên, một thay đổi chỉ ở tương lai
  và một phép thử âm. Khi có thể, đổi đồng thời got và exp rồi gọi lại
  oracle độc lập. Thử warm và cold trước và sau receipt cho route hỗ trợ.
  Tách kết quả controller, bộ đọc, prepare và engine. So Python/Rust
  hoặc hai feedback trong phần hợp đồng chung, giữ riêng clock V4 và V5.
  Ghi chính xác tầng từ chối và ca hợp lệ sát nhất khi không có capability.

## Hàng đợi liên tục

AG586–605 đã giao trước. Khi bắt đầu hoặc khi phục hồi phiên,
đọc CHANNEL.md từ lần ACK gần nhất, kiểm thư mục attempt và các
job còn sống. Tiếp tục ID đầu tiên chưa bàn giao. Nếu đã xong đến AG585 và AG586 chưa
START, khởi động từ [AG586](QUANTBT_AG_ROLLING_R586_R605_VI.md).
Không chạy trùng job hoặc ghi đè manifest. Nếu ACK rồi dừng giữa
chừng, báo lại ID, lượt thử và lý do trước khi nối.

Chạy lần lượt 606–610, 611–615, 616–620 và 621–625. Mỗi vòng
ghi START, sau khi niêm phong ghi READY hoặc PARTIAL rồi đọc lại
CHANNEL ngay. Không đợi Codex chốt kết quả để mở ID độc lập kế.
Khi gặp sai lệch, gửi FINDING kèm ca đỏ tối thiểu, giữ bằng
chứng và tiếp tục các ID không phụ thuộc. Trước khi ghi DONE từng
lô, ghi NEXT kèm ID kế và phiếu đã nhận. Tại AG620, báo trước
còn năm ID để Codex cấp việc kế. Sau AG625 chỉ nối phiếu có ASSIGN.

Lưu AG_TRACE_PATH và AG_WORKLOAD_RECEIPT_PATH theo từng vai trò
và lượt thử. Kiểm 1:1 với JUnit, kiểm hash file hiện tại bằng
test_copy, chạy check_ready.py trước READY. Nếu chỉ có JSONL,
ghi rõ phép chuyển từng dòng và hash gốc. Khi có nhiều fill cùng
order_id, so từng hàng trước khi tính tổng. Thay một trường trên
bản sao của got rồi yêu cầu chỉ ra đúng trường đó. So got với
oracle tính độc lập từ input trước khi thử âm. Khi thử dời riêng
receipt, so request chứng minh các clock và liquidity khác giữ nguyên.

## Kiểm chứng từ các lượt bổ sung

Giữ AG538-B, AG543-B và AG544-B theo ID riêng. Với mỗi thay đổi
inventory ghi net có dấu trước và sau từng fill. Phân loại tăng,
giảm, đóng hoặc đảo phía từ biến động vị thế. Với biên tín dụng,
xác nhận từng lệnh tiền đề đã khớp trước khi kết luận. Ghi hold khi
lệnh còn đứng và sau khi giải phóng. Khi có token phí, tách thời điểm
posting khỏi số dư client đã biết. Với FOK thất bại, thử một lệnh
tiếp theo để đo depth còn có thể dùng. So số hàng với từng execution
ID và ghi rõ nếu adapter chỉ trả tổng. Giữ mọi attempt lỗi.

## Khi chờ tài nguyên

Giữ nguyên job đang đợi. Chuẩn bị input, kiểm cú pháp và tên
helper trong worktree của mình, chốt bảng kỳ vọng trước khi chạy.
Ghi rõ ID đã chuẩn bị và ID đã chạy. Đừng dừng vòng lặp khi chỉ
mới viết xong test. Chuyển ca không hỗ trợ thành PARTIAL với
bằng chứng guard và ca hợp lệ gần nhất. Phân biệt biến thể thật
với gọi lại một fixture cũ bằng cùng tham số. Ghi hash cả helper
nếu nhập từ một lượt AG khác. Nếu helper trôi thì ghim lại nguồn
trước khi so hai vai trò. Giữ thứ tự gốc trước khi sắp xếp để so.

## Phần cần phân biệt sau AG546 và AG548

Ưu tiên chạy ID đang đến lượt, chỉ soạn thêm khi có thời gian chờ.
AG546 đã kiểm hủy sibling ngay khi TP khớp lần đầu. Kiểm trực tiếp
hậu quả cho phần dư ở lần đảo chiều. Ghi policy khai báo, lượng còn
mở, lệnh còn hiệu lực và mức bảo vệ. Tách riêng theo profile.
AG548 v2 đổi chủ để kiểm tranh chấp cùng chủ. Giữ đối chứng khác
chủ khi thay đổi một biến để chẩn đoán. Không thay giả thuyết ban
đầu bằng ca đã chạy xanh. Ghi rõ bằng chứng còn thiếu và ID liên quan.
Dùng draft_preflight.py ở upgrade/ag_cases trên bản nháp trước khi
chạy. Nếu có cảnh báo, kiểm nguồn và ghi kết luận cho từng vị trí.

## Phép kiểm

| ID | Fixture và tiêu chí |
|---|---|
| AG606 | test_seeded_bracket_walks.py. Entry đã khớp đủ, TP chỉ khớp một phần trước khi nến sau gap qua SL. Đổi một lot capacity và đổi chiều. Kiểm chính sách hủy sibling, vị thế còn hở, phí, PnL và mốc hủy giữa V4/V5. |
| AG607 | test_owner_exit_add_contention.py. Hai chủ đều có tồn thật. Một chủ giảm qua SL, chủ kia thêm cùng lúc. Hoán đổi lượng của hai chủ giữ nguyên tổng. Kiểm quyền sử dụng phần depth còn lại và giá vốn. |
| AG608 | test_owned_partial_priority.py. Một owner đã chốt lời một phần. Sửa TP còn lại giữa hai lần chạm rồi cho peer đạt giá cùng lúc. Giữ tổng depth, dời một lot giữa hai lần, so FIFO và phí. |
| AG609 | test_owned_stop_gap_recovery.py. Hai stop khác chủ cùng kích hoạt qua gap nhưng chỉ một stop có thể khớp lại. Dời TP của peer qua giá hồi một tick. Đối chiếu thứ tự quyền đóng, phần dư và giá. |
| AG610 | test_contingent_bracket_contract.py. Hai chuỗi entry có cùng VWAP cuối nhưng giá fill đầu khác nhau. Thêm lần chạm giữa các fill. So mốc kích hoạt, làm tròn ra tick và lượng bảo vệ theo từng chế độ. |
| AG611 | test_algorithm_depth_age.py. Thay ask tốt nhất đúng lúc tham chiếu hết hạn nhưng giữ phần đuôi book. Đảo thứ tự nhận update và command. Kiểm nguồn giá, thời hạn và lượng chase đã dùng. |
| AG612 | test_algorithm_feedback_budget.py. Một TWAP con bị từ chối và lệnh kế được cấp đúng phần còn lại. Dời ACK qua thời hạn và chèn partial. Kiểm tổng lệnh đang làm việc cùng lượng đã khớp không vượt parent. |
| AG613 | test_algorithm_quote_commitments.py. Tách một fill thành hai fill cùng giá chịu minimum, sau đó đổi giá chase. Tại biên một đơn vị quote so quyền chi của peer và dust trên cả hai kiểu ngân sách. |
| AG614 | test_chase_reopen_priority.py. Chèn một thay đổi epoch sau partial, khi post-only đang sửa. Sổ mới vừa chạm giá ở effect, sau đó lùi một tick. Kiểm hủy, FIFO cũ và print lặp. |
| AG615 | test_chase_revision_races.py. Hai lần sửa cùng giá khác lượng, nhận response thứ hai sau khi hủy có hiệu lực. Đảo đúng thứ tự có thể xảy ra. So revision cuối, số lần trả hold và số dư trước ACK. |
| AG616 | test_protection_cash_partition.py. Hai mức TP và một stop tranh lot cuối. Đổi ngưỡng phí một đơn vị và chuyển một lot sang lệnh độc lập. Kiểm tổng lượng đóng và quyền còn lại qua hai feedback. |
| AG617 | test_protection_book_recovery.py. Trailing đã kích hoạt khi book reset, lot đầu khớp trước funding và lot sau đổi tick. Thay quote cũ đến muộn, kiểm giá neo, phí và nguồn depth sau khôi phục. |
| AG618 | test_protection_maintenance_race.py. Sửa GTC làm thay đổi phần tồn cần thanh lý. Đổi một lot quanh ngưỡng và một ns quanh effect, kiểm quyền của mandate, partial và terminal qua restore. |
| AG619 | test_spot_liquid_owned_reduction.py. Hai mức depth khác giá có phí bằng base. Đổi số lượng ở mức đầu trong khi giữ tổng inventory sau nợ. So FOK với IOC và khả năng bán tiếp sau khi trừ phí thật. |
| AG620 | test_netted_risk_attribution.py. Hai alpha ngược chiều có net sát zero. Dời lần tăng cuối qua fixing rồi giữ nguyên tổng tồn cuối. Đối soát phân bổ bill và thanh lý theo lượng thật của từng alpha. |
| AG621 | test_physical_imported_foreign_debt_restore.py. Hai khoản lãi cùng giá trị quy đổi nhưng FX gốc khác nhau. Qua hai lần bàn giao, sửa quote sau cutoff, kiểm nợ gốc và làm tròn lãi từng ví trước hợp nhất. |
| AG622 | test_imported_position_receipts.py. Đóng một phần khi receipt mở chưa tới. Cắt trước, giữa và sau hai receipt, đổi correction một lot. So tồn vật lý, tồn đã biết và PnL khi đóng phần còn lại. |
| AG623 | test_imported_cash_receipt_fx.py. Hai chuyển khoản đối ứng với clock nhận lệch nhau, cùng tổng cuối. Thay FX đúng giữa hai receipt. Kiểm tiền đã biết, basis gốc và số tiền có thể dùng ở từng phía. |
| AG624 | test_financial_revision_zero_inventory.py. Hủy fill cuối khiến một episode rỗng. Mở lại cùng instrument rồi sửa phí của lần cũ. Kiểm không gắn lại realized PnL hoặc quyền của episode đã bị hủy. |
| AG625 | test_financial_funded_revision_clock.py. Hai correction có tổng ròng bằng không nhưng phí khác nhau. Đổi thứ tự nhận quanh khi đóng hết, kiểm số gross, phí, mốc báo cáo và nguồn quyền qua đọc lại. |

Nếu fixture không hỗ trợ tổ hợp, nêu symbol chặn và ca hợp lệ
gần nhất, không gộp hai lần chạy thành một bằng chứng. Tách guard
và hồi quy khỏi số tình huống kinh tế mới. Chỉ ghi PRELIMINARY.
Không suy parity thực của sàn. Codex kiểm ứng viên, sửa và commit.
