# Goal quantbt-ag652-671

Phiếu cho AG trên nhánh kiểm định. Đọc từ worktree
`upgrade/local/causal-execution-conformance` các tài liệu [quy tắc](../AGENTS.md),
[cleanup](../docs/BUILD_TEST_CLEANUP.md), [unified plan](implement.md),
[guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#ag652-671),
[S4](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#primus-s4) và
[giao thức](QUANTBT_AG_ROLLING_R236_R255_VI.md#kiểm-soát-bằng-chứng-vòng-này).
Các liên kết tương đối trong bản sao tại kênh chung tính từ phiếu gốc.
Đọc CHANNEL.md và CANDIDATE_AG81B_a535935.md trong ag-coordination-79-85.

## Thứ tự

ACK phiếu mới. Giữ thứ tự các lô đã giao. Hoàn tất [AG626–645](QUANTBT_AG_ROLLING_R626_R645_VI.md) trước rồi nối ngay AG652–671. Bàn giao từng ID qua CHANNEL ngay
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


## Hàng đợi và điều kiện hoàn thành

AG646–651 thuộc WR01–08, không tái sử dụng ID. Sau AG645, chủ
động nối 652–656, 657–661, 662–666 và 667–671. AG phụ trách thiết
kế, chạy, thu nhỏ ca lỗi, đối chứng âm và đề xuất patch. Codex
kiểm hợp đồng, chạy lại độc lập, sửa runtime, nghiệm thu rồi commit.
Báo START, READY, FINDING hoặc PARTIAL từng ID ngay qua CHANNEL,
đọc lại ngay sau mỗi seal. Giữ việc độc lập chạy liên tục. Không
chờ lượt dựng của Codex. Khi phiên nối lại, kiểm ID và job còn sống.
Lỗi fixture phải lưu riêng theo traceback. Tách TypeError, lỗi
collection và thiếu workload khỏi sai lệch kinh tế. Đối chiếu chữ ký
helper trước khi chạy. WR03-C là ví dụ cần tránh lặp lại.

Ở AG666 gửi bảng phần chưa phủ kèm tiến độ. Ở AG671 lập ma trận
AG611–645, WR01–08 cùng các bổ sung và AG652–671. Gắn từng phát
hiện với route, clock, oracle, ID và bằng chứng hai vai trò. Nếu còn
thiếu đối chứng hoặc chỉ kiểm helper khi có route thật, tự bổ sung
theo hậu tố B, C trong cùng phạm vi. Mỗi bổ sung cần lý do riêng.
Giữ seal cũ. Kết thúc khi mọi ID đã có bằng chứng hoặc chỉ rõ chặn
tại source, mọi ca đỏ có tái hiện tối thiểu và không còn bổ sung
độc lập trong phạm vi. Không tự gắn PASS cuối hoặc gán parity venue.
Đọc tiếp ASSIGN mới nếu có. Không tạo vòng chỉ để tăng số lượng.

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


## Kiểm số ca thật sau khi dựng request

- Trước khi chạy, ghi từng tham số đổi vào trường nào của request
  hoặc sự kiện thực. So sánh hai request đã dựng. Nếu chỉ khác tên
  case, giữ một tình huống kinh tế và ghi số bản lặp. AG571 đã
  từng khai hai lượng khác nhau nhưng gửi cùng một lệnh sửa.
- Tách thời điểm kinh tế, có thể dùng, gửi lệnh, hiệu lực và nhận
  report. Quan sát receipt thực khi dời received_at của nguồn.
  Không điền giờ nhận bằng một độ trễ mặc định. Lưu toàn bộ dãy
  trước khi so sánh hai bên để không che khuất đảo thứ tự.
- Đọc test gốc và các vòng trước theo hành vi. Một tập con có sẵn
  là hồi quy dù đổi tên ID. Mỗi vòng phải có can thiệp mới và đối
  chứng mà oracle dự báo khác nhau. Nếu không có đường chạy hợp lệ,
  ghi PARTIAL cùng lỗi và giữ câu hỏi gốc. Chỉ sửa oracle sau khi
  ghi bằng chứng từ hợp đồng độc lập với kết quả đang tranh luận.
- Mỗi lần READY nêu số lần gọi engine thực, số lệnh được chấp nhận,
  điểm khác đầu tiên nếu có và đường dẫn JUnit. Không đếm số lần
  restore hoặc số assertion thành số kịch bản. Không sửa seal cũ.

## Phép kiểm

| ID | Fixture và tiêu chí |
|---|---|
| AG652 | test_limit_bracket_tick_walk.py. Phản chiếu BUY và SELL qua cùng tick, chèn lần quay về giá entry trước khi đạt cực trị lần hai. Tách trường hợp chưa có vị thế lúc xuyên TP. Kiểm tick đầu tiên sau fill, gap và phí hai chân. |
| AG653 | test_same_bar_bracket_ownership.py. Đổi thứ tự hai mã dùng cùng tag, một parent bị từ chối do phí. Tái dùng tag vào phút kế, kiểm quan hệ sibling và quyền hủy trước và sau lần tái dùng. |
| AG654 | test_trailing_split_parent_recovery.py. Parent ba phần, lần thứ hai đúng mốc trailing bắt đầu bám, lần thứ ba tới sau hồi giá. Thay volume chỉ sau stop. Kiểm lượng thực còn được bảo vệ và hàng nào còn sống. |
| AG655 | test_trailing_reversal_reset.py. Đảo phía qua zero và thoát rồi mở lại ở cùng giá vốn. Dời đỉnh cũ một tick trong khi giữ đường giá sau đảo phía. Kiểm thời điểm trail mới được phép bám và stop kế tiếp. |
| AG656 | test_oco_capacity_replacement.py. Lệnh thay đổi mức giá nhưng thiếu đúng phí một lot. Cho IOC khác cạnh tranh trước và sau reject, kiểm quyền OCO cũ, khối lượng còn lại và thứ tự dùng thanh khoản. |
| AG657 | test_shared_basis_competition.py. Ba alpha, hai chủ thể có cùng giá vốn kinh tế qua cách chia fill khác nhau. Một chủ thể đóng qua OCO trong lúc peer giảm. So tổng physical và từng phần phân bổ, funding khi qua flat. |
| AG658 | test_shared_fee_currency.py. Rebate đúng một đơn vị token phí của peer tại biên reserve, chèn lệnh bị từ chối trước release. Dời receipt rebate nhưng giữ posting. So số dư có thể chi và số dư client thấy. |
| AG659 | test_shared_mark_fx_admission.py. Hai wallet dùng cùng cặp FX nhưng mark khác hạn. Đổi dấu tài sản ròng một wallet bằng nợ. Kiểm phía quy đổi, cutoff, sức mua và nguyên nhân từ chối nếu thiếu FX. |
| AG660 | test_shared_spot_quote_wallets.py. Giữ tổng tài sản, thay đúng một đơn vị đang hold bằng nợ đến hạn. Để amend tăng rồi giảm cạnh tranh với lệnh mới. So từng khoản hoàn, phí và quyền chi của chủ còn lại. |
| AG661 | test_shared_wallet_competition.py. Hai ví có NAV quy đổi bằng nhau. Hoán đổi ví nhận tiền khi sửa lệnh đúng lúc credit đến. Kiểm giới hạn theo ví trước và sau funding, chưa có quyền tự chuyển tiền giữa hai ví. |
| AG662 | test_maintenance_bracket_reconnect.py. Restore giữa lúc hủy bảo vệ và IOC chỉ khớp một phần. Chèn ACK cũ sau reconnect. Kiểm phần còn lại, giá đóng, phí và số lần giải tỏa. |
| AG663 | test_reconnect_command_ownership.py. ACK trễ trùng client tag với lệnh peer vừa được nhận. Dời retry qua reconnect. Đối chiếu theo định danh thực, một và hai lần gửi phải không chi tiền hai lần cho cùng execution. |
| AG664 | test_reconnect_receipt_depth.py. Reset cùng giá và lượng nhưng epoch mới. Đổi thứ tự nhận hai bản tin có cùng exchange timestamp. Sau lần khớp thử thêm IOC đo lượng thực khả dụng. |
| AG665 | test_recorded_gross_margin_native.py. Sửa giá vốn khi một phía vừa đóng, receipt hiệu chỉnh sau lần mở lại. Kiểm gross IM/MM và PnL từng phía trước/sau receipt, không gán correction cũ cho vị thế mới. |
| AG666 | test_same_tick_reserve_competition.py. Cùng tổng lượng, đổi hai lệnh nhỏ thành một lệnh lớn có phí tối thiểu. Cho peer cạnh tranh đúng biên reserve, kiểm FIFO của lệnh maker không bị chạm. |
| AG667 | test_oma_bar1m_funding_episode_custody.py. Đóng rồi mở lại cùng mã giữa fixing và nhận bill. Giữ dấu vị thế cuối như cũ, thay lượng tại fixing. So attribution episode và thời điểm đọc được từng khoản. |
| AG668 | test_independent_revisions_fx.py. Tách thay đổi giá nguồn và FX ở hai revision liên tiếp. Thay riêng dữ liệu sau cutoff, đối chiếu báo cáo cũ. Thử một liên kết revision thiếu parent rồi nạp lại hợp lệ. |
| AG669 | test_physical_action_fx_receipts.py. Hai khoản bù trừ có tổng tiền cơ sở bằng không nhưng khác clock FX. Giữ tỷ giá cuối, dời đúng một receipt qua cutoff. Đối chiếu số lượng, tiền theo đồng và số action hoàn tất. |
| AG670 | test_paid_expiry_correction_composition.py. Hai claim cùng thời điểm, chỉ một đã trả. Sửa về zero rồi sửa lại một tick sau khi đã mở inventory mới. Kiểm tiền, liability và chủ thể chịu điều chỉnh qua restore. |
| AG671 | test_simultaneous_funding_report.py. Ba bill có tổng rất nhỏ sau bù trừ. Hoán vị input giữ nguyên khóa ưu tiên, đổi cách chia ở đúng mốc và mở chuỗi kế bằng lệnh sát giới hạn. Đối chiếu Decimal, cash cuối, win rate và first divergence. |
