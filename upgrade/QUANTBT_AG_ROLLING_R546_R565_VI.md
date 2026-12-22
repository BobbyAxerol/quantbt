# Goal quantbt-ag546-565

Phiếu cho AG trên nhánh kiểm định. Đọc từ worktree
`upgrade/local/causal-execution-conformance` các tài liệu [quy tắc](../AGENTS.md),
[cleanup](../docs/BUILD_TEST_CLEANUP.md), [unified plan](implement.md),
[guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#ag546-565),
[S4](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#primus-s4) và
[giao thức](QUANTBT_AG_ROLLING_R236_R255_VI.md#kiểm-soát-bằng-chứng-vòng-này).
Các liên kết tương đối trong bản sao tại kênh chung tính từ phiếu gốc.
Đọc CHANNEL.md và CANDIDATE_AG81B_a535935.md trong ag-coordination-79-85.

## Thứ tự

ACK phiếu mới. Hoàn tất [AG536–545](QUANTBT_AG_ROLLING_R536_R545_VI.md) trước rồi nối ngay AG546–565. Bàn giao từng ID qua CHANNEL ngay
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

AG536–545 đã giao trước. Khi bắt đầu hoặc khi phục hồi phiên,
đọc CHANNEL.md từ lần ACK gần nhất, kiểm thư mục attempt và các
job còn sống. Tiếp tục ID đầu tiên chưa bàn giao. Nếu AG536 chưa
START, khởi động từ [AG536](QUANTBT_AG_ROLLING_R536_R545_VI.md).
Không chạy trùng job hoặc ghi đè manifest. Nếu ACK rồi dừng giữa
chừng, báo lại ID, lượt thử và lý do trước khi nối.

Chạy lần lượt 546–550, 551–555, 556–560 và 561–565. Mỗi vòng
ghi START, sau khi niêm phong ghi READY hoặc PARTIAL rồi đọc lại
CHANNEL ngay. Không đợi Codex chốt kết quả để mở ID độc lập kế.
Khi gặp sai lệch, gửi FINDING kèm ca đỏ tối thiểu, giữ bằng
chứng và tiếp tục các ID không phụ thuộc. Trước khi ghi DONE từng
lô, ghi NEXT kèm ID kế và phiếu đã nhận. Tại AG560, báo trước
còn năm ID để Codex cấp việc kế. Sau AG565 chỉ nối phiếu có ASSIGN.

Lưu AG_TRACE_PATH và AG_WORKLOAD_RECEIPT_PATH theo từng vai trò
và lượt thử. Kiểm 1:1 với JUnit, kiểm hash file hiện tại bằng
test_copy, chạy check_ready.py trước READY. Nếu chỉ có JSONL,
ghi rõ phép chuyển từng dòng và hash gốc. Khi có nhiều fill cùng
order_id, so từng hàng trước khi tính tổng. Thay một trường trên
bản sao của got rồi yêu cầu chỉ ra đúng trường đó. So got với
oracle tính độc lập từ input trước khi thử âm. Khi thử dời riêng
receipt, so request chứng minh các clock và liquidity khác giữ nguyên.

## Phép kiểm

| ID | Fixture và tiêu chí |
|---|---|
| AG546 | test_same_bar_bracket_ownership.py. Hai mã trùng tên nhóm và tag, chỉ một mã partial. Thay thứ tự mã và sửa một chân trước khi chạm. Kiểm parent, OCO, lot còn lại và phí theo mã. |
| AG547 | test_limit_bracket_tick_walk.py. Chạm limit lần đầu, hồi đúng TP rồi đi xuyên SL. Đảo lần hồi sang trước entry mà giữ nguyên OHLC. So hai hướng và đường đi tường minh, không suy biên PnL từ hai path. |
| AG548 | test_gap_stop_competition.py. Gap xuyên stop trong lúc limit khác chủ đang đứng. Dời giá quay lại sau khi TIF hết hạn một tick. Kiểm trigger, giá, quyền khớp lại và lượng dư cho peer. |
| AG549 | test_reopen_stop_checkpoint.py. Stop đã trigger và chỉ khớp một phần. Mở lại cùng mã, cắt phiên giữa reject và lần khớp sau. Đảm bảo vị thế mở mới không bị đóng bằng quyền của vị thế cũ. |
| AG550 | test_owned_amend_trigger_boundary.py. Sửa khoảng cách stop đúng lúc đổi book và chạm giá. So trước, cùng, sau mốc theo thứ tự có thẩm quyền. Kiểm ACK, revision, lệnh thoát đã latched. |
| AG551 | test_depth_quote_fok_residual.py. Ngân sách quote sát một lot sau phí tối thiểu, hai mức giá, thêm IOC sau FOK. Giữ tổng depth nhưng thay một lot từ giá tốt sang giá xấu, so reserve và dust. |
| AG552 | test_depth_definition_epoch.py. Cùng giá số nhưng số tick đổi sau kích hoạt definition. Hai snapshot cũ và mới đến đảo thứ tự, chèn lệnh trong khoảng trống. So quyền khớp từng epoch. |
| AG553 | test_fee_schedule_maker_clock.py. Đổi lịch phí ngay sau partial, print tiếp theo đến muộn. Sửa total không đổi giá. Đối soát từng maker fee theo clock hợp đồng, kiểm không reset lượng đã trả. |
| AG554 | test_hedge_pool_gtc_ladder.py. Chia một lần giảm total thành hai lần cùng mức sau partial. Chèn funding giữa hai effect, giữ tổng fills và đối chiếu entitlement, FIFO, reserve từng side. |
| AG555 | test_hedge_pool_maker_transition.py. Một phần taker rồi phần dư maker trên hai print. Đổi một lot lượng đứng trước đúng lúc owner khác sửa lệnh. So phí thực từng fill và depth còn lại. |
| AG556 | test_maintenance_bracket_reconnect.py. Stop và mandate cùng cần lot cuối khi cancel chưa nhận. Cắt giữa hai posting và ngay trước receipt. So quyền giảm, phí và tồn không âm. |
| AG557 | test_bar1m_joint_margin.py. Giữ tổng NAV quy đổi cuối phút, dời FX qua thời điểm xét stress và partial IOC. Kiểm currency, clock của mark, MM và NAV sau khôi phục. |
| AG558 | test_oma_bar1m_funding_episode_custody.py. Receipt fixing đến sau khi lệnh đóng hết rồi mở lại cùng phía. Đảo độ trễ hai receipt, giữ vị thế tại fixing. Kiểm không chuyển bill sang episode mới. |
| AG559 | test_shared_reduction_authority.py. Hai alpha cùng hướng vẫn đủ tổng inventory nhưng một owner thiếu một lot. Thanh lý một phần trước reduce tay. So phần được phép, phí và cash từng ví. |
| AG560 | test_owned_bar_funding.py. Hai revision liên tiếp của một bill sau đóng một phần. Thay thứ tự nhận trong phạm vi hỗ trợ, so owner tại fixing và tiền chênh từng lần thay đổi. |
| AG561 | test_funding_bankruptcy_disclosure.py. Bill sát mốc cash về 0 sau phí, giảm depth còn một phần. So cash có dấu, deficit, NAV công bố, giữ đúng một lần ghi nhận qua restore. |
| AG562 | test_group_amend_reconciliation.py. Restatement hai thành viên, lỗi nằm ở chân sau khi chân đầu đáng lẽ hoàn reserve. Đảo thứ tự, retry đúng một lần, đối soát posting gốc và hold cuối. |
| AG563 | test_amended_reversal_journal.py. Phí trả lại rồi truy thu sau khi giao dịch đảo chiều qua zero. Tách một fill thành hai tại cùng mức và so phân bổ phí, giá vốn và journal của hai episode. |
| AG564 | test_cross_asset_funding_frontier.py. A trả funding hoặc nhận credit đúng lúc B xin IM. Giữ mark cuối như nhau, chỉ đổi thời điểm mark đủ điều kiện. So IM, lot, phí, NAV và lý do từ chối. |
| AG565 | test_closed_book_invariance.py. Đóng hết với giá lệch một tick, thay giá và FX sau flat. So PnL kinh tế đã chốt, phí, signed cash và mốc xuất báo cáo. Phân biệt định giá ngoại tệ với thay đổi fill. |

Nếu fixture không hỗ trợ tổ hợp, nêu symbol chặn và ca hợp lệ
gần nhất, không gộp hai lần chạy thành một bằng chứng. Tách guard
và hồi quy khỏi số tình huống kinh tế mới. Chỉ ghi PRELIMINARY.
Không suy parity thực của sàn. Codex kiểm ứng viên, sửa và commit.
