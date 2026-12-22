# Goal quantbt-ag626-645

Phiếu cho AG trên nhánh kiểm định. Đọc từ worktree
`upgrade/local/causal-execution-conformance` các tài liệu [quy tắc](../AGENTS.md),
[cleanup](../docs/BUILD_TEST_CLEANUP.md), [unified plan](implement.md),
[guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#ag626-645),
[S4](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#primus-s4) và
[giao thức](QUANTBT_AG_ROLLING_R236_R255_VI.md#kiểm-soát-bằng-chứng-vòng-này).
Các liên kết tương đối trong bản sao tại kênh chung tính từ phiếu gốc.
Đọc CHANNEL.md và CANDIDATE_AG81B_a535935.md trong ag-coordination-79-85.

## Thứ tự

ACK phiếu mới. Giữ thứ tự các lô đã giao. Hoàn tất [AG606–625](QUANTBT_AG_ROLLING_R606_R625_VI.md) trước rồi nối ngay AG626–645. Bàn giao từng ID qua CHANNEL ngay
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

AG606–625 đã giao trước. Khi bắt đầu hoặc khi phục hồi phiên,
đọc CHANNEL.md từ lần ACK gần nhất, kiểm thư mục attempt và các
job còn sống. Tiếp tục ID đầu tiên chưa bàn giao. Nếu đã xong đến AG605 và AG606 chưa
START, khởi động từ [AG606](QUANTBT_AG_ROLLING_R606_R625_VI.md).
Không chạy trùng job hoặc ghi đè manifest. Nếu ACK rồi dừng giữa
chừng, báo lại ID, lượt thử và lý do trước khi nối.

Chạy lần lượt 626–630, 631–635, 636–640 và 641–645. Mỗi vòng
ghi START, sau khi niêm phong ghi READY hoặc PARTIAL rồi đọc lại
CHANNEL ngay. Không đợi Codex chốt kết quả để mở ID độc lập kế.
Khi gặp sai lệch, gửi FINDING kèm ca đỏ tối thiểu, giữ bằng
chứng và tiếp tục các ID không phụ thuộc. Trước khi ghi DONE từng
lô, ghi NEXT kèm ID kế và phiếu đã nhận. Tại AG640, báo trước
còn năm ID để Codex cấp việc kế. Sau AG645 chỉ nối phiếu có ASSIGN.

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
| AG626 | test_intrabar_path_reachability.py. Giữ cả OHLC lẫn thứ tự hai cực trị, đổi duy nhất lần quay về sau khi chạm limit. So lệnh chờ sẵn với lệnh vừa khớp tại cực trị. Liệt kê TP và SL có thể tới bằng tick walk hữu hạn. Ghi riêng kịch bản thực sự chạy được trên engine. |
| AG627 | test_intrabar_chronological_tp_rounding.py. Hai TP khác nhau trước làm tròn nhưng cùng tick sau lượng tử hóa. Đổi một TP qua biên tick, đảo long và short, rồi cho giá quay qua stop. Đối soát thứ tự, tổng lot và phí. Kiểm riêng guard nếu profile cấm trùng tick. |
| AG628 | test_intrabar_residual_maintenance.py. Chia phí entry thành hai phần biểu diễn được và phần dư nhỏ hơn ULP của equity. Đưa wick thứ hai tới sát maintenance sau khi chốt một phần. Dựng equity bằng Fraction và kiểm lượng còn có thể thanh lý. |
| AG629 | test_intrabar_ordered_risk.py. Giữ Open và điểm chạm đầu, thay hậu tố sau khi đã flat để tạo cú xuyên ngưỡng rất sâu. Đối chứng vị thế chỉ đóng một phần. So thời điểm và giá thoát, phí cưỡng chế và khả năng ghi trùng trên hai path. |
| AG630 | test_trailing_gap_reversal.py. Sau TP đầu, cho Close siết trail vừa đúng một tick. Đổi duy nhất Open kế tiếp từ chạm đúng mức sang gap bất lợi rồi hồi cùng Close. Kiểm giá thoát và phí của phần dư, đối chứng gap có lợi cho phía ngược. |
| AG631 | test_bar1m_later_placement.py. Hai intent sát ranh giới phút. Intent sau tới trước lúc nhận fill đầu nhưng sau posting. Đổi riêng quantity intent sau qua biên vốn còn lại, kiểm không ghi đè IOC đầu, so hai feedback và restore trước công bố. |
| AG632 | test_oma_bar1m_suffix_protection.py. Sau partial TP, đặt yêu cầu giảm tay cho lượng đã được stop bảo vệ trước khi nhận báo cáo. Dời một tick qua stop ở phút sau. So quyền đóng còn lại và report không vượt inventory. Tách guard theo owner. |
| AG633 | test_oma_bar1m_intraminute_funding.py. Giữ payment tại cursor rủi ro, dời fixing qua một fill đảo vị thế và dời riêng receipt sau thanh lý. Tính lot được hưởng, dấu bill, quyền chi và số lần ghi sổ qua restore. Nếu cấm đảo, dùng đóng một phần. |
| AG634 | test_oma_bar1m_cross_minute_maintenance.py. Dời arrival IOC đúng ranh giới hai phút khi quote cũ vừa hết hạn và mark hồi đúng ngưỡng. Kiểm riêng mark đủ hạn và depth đủ hạn, lượng khớp và phí. Khôi phục giữa breach và arrival. |
| AG635 | test_oma_bar1m_coherent_cross_market.py. Hai mã cùng pool có tổng NAV bằng nhau nhưng phân bố lỗ khác nhau. Đổi thứ tự input của cùng cohort rồi dời một mark qua cutoff. So quyết định risk, mã bị giảm, depth và giá trị từng ví. |
| AG636 | test_literal_fok_chase.py. Chase FOK cần giá thứ hai vừa đúng giới hạn sau sửa. Giữ tổng depth và chuyển một lot ra ngoài limit. IOC kế kiểm không mất thanh khoản hay phí khi FOK thất bại, kể cả khi quote cũ đến muộn. |
| AG637 | test_trailing_split_parent_recovery.py. Trailing parent khớp hai lần cùng VWAP với thứ tự giá khác nhau, xen một lần chạm ngưỡng trước fill cuối. Kiểm neo theo profile, lượng đã bảo vệ và số child sau khôi phục. Không cấp quyền cho lot chưa khớp. |
| AG638 | test_depth_replenishment_acceptance.py. Sau IOC làm cạn mức giữa, phát lại cùng snapshot rồi cập nhật tăng đúng một lot và giảm lại. Đặt probe giữa hai cập nhật, kiểm không tái tạo lot đã dùng. Đối chứng mất sequence và phục hồi có thẩm quyền. |
| AG639 | test_reconnect_receipt_depth.py. Hai lần reconnect trước khi nhận report của lần đầu. Dời receipt cũ qua quyết định mới. Ghi queue, nguồn epoch, quyền khớp ở từng thời điểm và số report còn thiếu trước và sau restore. |
| AG640 | test_venue_revision_grid.py. Sửa giá vào đúng tick cũ nhưng sai tick mới tại mốc đổi định nghĩa. Dùng alias cho lần sửa kế đúng lưới. So hiệu lực lệnh cũ, trạng thái revision, quyền khớp và phí khi đổi thời điểm một ns. |
| AG641 | test_hedge_order_lifecycle.py. Cùng mã có long và short đồng thời. Hai reduce-only cùng chiều giao dịch nhưng nhắm khác position_side. Giữ một lệnh hợp lệ, một lệnh làm tăng rủi ro, hoán đổi thứ tự. Kiểm depth, reject, reserve và vị thế từng phía. |
| AG642 | test_hedge_funding_liquidation.py. Funding hai phía cùng mốc, net bill bằng không nhưng gross chạm maintenance. Đổi một lot trước fixing và đóng một phía sau fixing trước payment. So entitlement, cash, MM và phía được phép thanh lý. |
| AG643 | test_hedge_pool_depth_cost.py. IOC cưỡng chế cạnh tranh phí và GTC của peer tại mức giá thứ hai. Đổi giá mức đó một tick và đưa lần nhả reserve qua cutoff. So số lot có thể chi trả, phí, nợ và hàng đợi tiếp sau. |
| AG644 | test_cross_margin_residual.py. Hai phiên có cùng equity hiển thị nhưng khác phần dư do phí. Dùng gap rồi wick tới cùng mức ở bar kế. Tính lại theo Fraction, đánh dấu chỗ đầu tiên đổi quyết định. So V4/V5 theo từng clock đủ điều kiện. |
| AG645 | test_liquidation_closeout_audit.py. Đóng cưỡng chế ở hai giá, có một receipt đến sau khi đã phân bổ deficit. Giữ nguyên tổng phí rồi đổi phân bổ giữa hai fill. Kiểm cash, realized, deficit và tính nhất quán của witness sau restore. Thử witness sai một đơn vị. |

Nếu fixture không hỗ trợ tổ hợp, nêu symbol chặn và ca hợp lệ
gần nhất, không gộp hai lần chạy thành một bằng chứng. Tách guard
và hồi quy khỏi số tình huống kinh tế mới. Chỉ ghi PRELIMINARY.
Không suy parity thực của sàn. Codex kiểm ứng viên, sửa và commit.
