# Goal quantbt-ag566-585

Phiếu cho AG trên nhánh kiểm định. Đọc từ worktree
`upgrade/local/causal-execution-conformance` các tài liệu [quy tắc](../AGENTS.md),
[cleanup](../docs/BUILD_TEST_CLEANUP.md), [unified plan](implement.md),
[guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#ag566-585),
[S4](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#primus-s4) và
[giao thức](QUANTBT_AG_ROLLING_R236_R255_VI.md#kiểm-soát-bằng-chứng-vòng-này).
Các liên kết tương đối trong bản sao tại kênh chung tính từ phiếu gốc.
Đọc CHANNEL.md và CANDIDATE_AG81B_a535935.md trong ag-coordination-79-85.

## Thứ tự

ACK phiếu mới. Hoàn tất [AG546–565](QUANTBT_AG_ROLLING_R546_R565_VI.md) trước rồi nối ngay AG566–585. Bàn giao từng ID qua CHANNEL ngay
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

AG546–565 đã giao trước. Khi bắt đầu hoặc khi phục hồi phiên,
đọc CHANNEL.md từ lần ACK gần nhất, kiểm thư mục attempt và các
job còn sống. Tiếp tục ID đầu tiên chưa bàn giao. Nếu AG546 chưa
START, khởi động từ [AG546](QUANTBT_AG_ROLLING_R546_R565_VI.md).
Không chạy trùng job hoặc ghi đè manifest. Nếu ACK rồi dừng giữa
chừng, báo lại ID, lượt thử và lý do trước khi nối.

Chạy lần lượt 566–570, 571–575, 576–580 và 581–585. Mỗi vòng
ghi START, sau khi niêm phong ghi READY hoặc PARTIAL rồi đọc lại
CHANNEL ngay. Không đợi Codex chốt kết quả để mở ID độc lập kế.
Khi gặp sai lệch, gửi FINDING kèm ca đỏ tối thiểu, giữ bằng
chứng và tiếp tục các ID không phụ thuộc. Trước khi ghi DONE từng
lô, ghi NEXT kèm ID kế và phiếu đã nhận. Tại AG580, báo trước
còn năm ID để Codex cấp việc kế. Sau AG585 chỉ nối phiếu có ASSIGN.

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

## Phép kiểm

| ID | Fixture và tiêu chí |
|---|---|
| AG566 | test_trailing_reversal_reset.py. Đảo long sang short ngay tại Open, giữ nguyên phần sau Open nhưng đổi đỉnh của vị thế cũ. So lại phía ngược, mức trail mới và phí hai phần đảo qua zero trên V4/V5. |
| AG567 | test_gap_risk_and_trailing_restart.py. Stop đã kích hoạt qua gap, lần mở lại đầu tiên chỉ đủ một lot. Dời báo giá thứ hai qua hạn, giá hồi vượt trigger. So lượng còn chờ và nguy cơ kích hoạt trùng khi restore. |
| AG568 | test_halt_trailing_settlement.py. Dừng giữa lần cập nhật đỉnh và lần giảm chạm trail. Dời một quote qua lúc mở lại và tách bill trước hoặc sau fill. So giá tham chiếu, entitlement và tập receipt. |
| AG569 | test_modeled_amend_business_ack.py. Lệnh đã khớp hết khi ACK sửa giảm tới. So với còn đúng một lot và sửa bằng lượng đã khớp. Kiểm trạng thái terminal, mã phản hồi và số lần trả reserve. |
| AG570 | test_chase_cancel_authority.py. Gửi hủy từ algo và từ chủ lệnh quanh lần khớp cuối trước khi tái dùng ID. Dời riêng receipt qua lần tái dùng, kiểm generation, terminal và khoản hold của lệnh kế. |
| AG571 | test_event_quantity_amendment.py. Hai lần sửa total quanh partial, lần đầu sai lot, lần sau hợp lệ đúng biên được miễn minimum. So với bỏ lần sai, kiểm FIFO, phí tối thiểu và revision. |
| AG572 | test_reduce_only_depth_reversal.py. Tách lệnh giảm thành hai IOC tranh chấp sweep ngược trên ba mức. Đổi một lot mức giữa, giữ tổng, kiểm chiều tồn sau từng fill, giá và depth dành cho lệnh thăm dò. |
| AG573 | test_same_tick_reserve_competition.py. Một FOK thất bại và IOC đủ vốn cùng tick với maker đứng trước peer. Đảo mã và chèn một hold thật kéo qua tick sau. So thứ tự print, notional và hold. |
| AG574 | test_late_print_reserve_frontier.py. Hai print khớp một phần được nhận đảo thứ tự quanh sửa giảm total. Dời riêng receipt của print đầu. So lượng đã cam kết, số lần giải phóng và quyền của lệnh thứ ba. |
| AG575 | test_definition_fee_collision.py. Đổi grid trùng mốc đổi phí sau partial, quote mới tới trước xác nhận hủy phần dư. Giữ giá trị danh nghĩa khi đổi số tick. So tiền phí và quyền dùng depth cũ. |
| AG576 | test_fee_inventory_rights.py. Cùng lệnh bán chịu minimum bằng base, tách thành hai print trước và sau một lần mua ròng. Kiểm số lot có thể bán và biên minimum theo đơn vị tính phí của profile. |
| AG577 | test_shared_spot_quote_wallets.py. Hai mã khác bước lot cùng chờ mua. Dời một đơn vị trả nợ từ trước sang sau effect của sửa giảm, giữ tổng cuối. Kiểm thứ tự cấp vốn và dust từng ví. |
| AG578 | test_spot_cross_market_revision_rights.py. Hai lần sửa giảm trên hai mã dùng chung base, chỉ một thứ tự đủ bù lãi phát sinh. Đổi thứ tự khi cho phép, kiểm reject riêng và quyền bán sau retry. |
| AG579 | test_sibling_fee_priority.py. Một lệnh trên mã phụ đạt tier nhờ fill cuối, sau đó maker cùng ví cạnh tranh peer tại giá bằng nhau. Thay fill cuối bằng FOK hụt một lot, kiểm phí và thứ tự thực. |
| AG580 | test_spot_fee_debt_frontier.py. Rebate vừa đủ xóa nợ sau khi trừ lãi. Đổi một đơn vị quanh ngưỡng, dời riêng receipt qua lệnh tiếp. Đối soát phần nợ, phần khả dụng và thời điểm quyền mới có hiệu lực. |
| AG581 | test_cross_symbol_bid_reentry.py. Hai bid mất vốn sau transfer, tiền hoàn chỉ đủ một bid. Chèn print trước và sau mốc đủ vốn rồi đổi độ trễ nhận. So thứ tự tái nhập và giới hạn chi dùng một lần. |
| AG582 | test_reserve_release_priority.py. Giảm total, tăng lại cùng total trước receipt rồi hủy phần còn lại. So với giữ nguyên. Xác nhận khi nào thật sự mất FIFO và peer có thể dùng tiền vừa được trả. |
| AG583 | test_fee_tier_working_cash.py. Sau khi qua tier bằng một partial, phần dư maker chịu rebate. Đổi một đơn vị thiếu khi nhận fill đầu rồi retry. Kiểm rollback volume, bậc phí và tiền làm việc. |
| AG584 | test_venue_amend_custody.py. Cùng order ID ở hai instrument, một ACK sửa muộn sau khi instrument kia đã có revision mới. Thử đánh tráo identity trong receipt, đối chiếu quyền lệnh gốc và tầng từ chối. |
| AG585 | test_chronological_input_funding_replacement.py. Đảo thứ tự hai mã, đổi funding đúng mốc đóng một mã và thay riêng giá tương lai mã còn lại. So direct với prepared về mapping, cutoff, tiền funding và NAV theo thời gian. |

Nếu fixture không hỗ trợ tổ hợp, nêu symbol chặn và ca hợp lệ
gần nhất, không gộp hai lần chạy thành một bằng chứng. Tách guard
và hồi quy khỏi số tình huống kinh tế mới. Chỉ ghi PRELIMINARY.
Không suy parity thực của sàn. Codex kiểm ứng viên, sửa và commit.
