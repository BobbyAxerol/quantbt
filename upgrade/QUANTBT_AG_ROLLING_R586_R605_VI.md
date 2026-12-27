# Goal quantbt-ag586-605

Phiếu cho AG trên nhánh kiểm định. Đọc từ worktree
`upgrade/local/causal-execution-conformance` các tài liệu [quy tắc](../AGENTS.md),
[cleanup](../docs/BUILD_TEST_CLEANUP.md), [unified plan](implement.md),
[guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#ag586-605),
[S4](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#primus-s4) và
[giao thức](QUANTBT_AG_ROLLING_R236_R255_VI.md#kiểm-soát-bằng-chứng-vòng-này).
Các liên kết tương đối trong bản sao tại kênh chung tính từ phiếu gốc.
Đọc CHANNEL.md và CANDIDATE_AG81B_a535935.md trong ag-coordination-79-85.

## Thứ tự

ACK phiếu mới. Giữ AG544-B và AG546–565 trước AG566. Hoàn tất [AG566–585](QUANTBT_AG_ROLLING_R566_R585_VI.md) trước rồi nối ngay AG586–605. Bàn giao từng ID qua CHANNEL ngay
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

AG566–585 đã giao trước. Khi bắt đầu hoặc khi phục hồi phiên,
đọc CHANNEL.md từ lần ACK gần nhất, kiểm thư mục attempt và các
job còn sống. Tiếp tục ID đầu tiên chưa bàn giao. Nếu đã xong đến AG565 và AG566 chưa
START, khởi động từ [AG566](QUANTBT_AG_ROLLING_R566_R585_VI.md).
Không chạy trùng job hoặc ghi đè manifest. Nếu ACK rồi dừng giữa
chừng, báo lại ID, lượt thử và lý do trước khi nối.

Chạy lần lượt 586–590, 591–595, 596–600 và 601–605. Mỗi vòng
ghi START, sau khi niêm phong ghi READY hoặc PARTIAL rồi đọc lại
CHANNEL ngay. Không đợi Codex chốt kết quả để mở ID độc lập kế.
Khi gặp sai lệch, gửi FINDING kèm ca đỏ tối thiểu, giữ bằng
chứng và tiếp tục các ID không phụ thuộc. Trước khi ghi DONE từng
lô, ghi NEXT kèm ID kế và phiếu đã nhận. Tại AG600, báo trước
còn năm ID để Codex cấp việc kế. Sau AG605 chỉ nối phiếu có ASSIGN.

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

## Phép kiểm

| ID | Fixture và tiêu chí |
|---|---|
| AG586 | test_bar1m_rational_frontier.py. Dời giá đỉnh một tick để hai điểm chạm ở hai phía cùng mốc hủy khi chiếu xuống ns. So phân số chính xác, ưu tiên và lượng còn lại trên hai path. |
| AG587 | test_bar1m_gap_child_carry.py. Entry cải giá, stop thiếu depth đến phút sau. Giữ nguyên Open mới rồi thay riêng wick sau Open. Kiểm giá neo từ fill thật và quyền trigger còn hiệu lực khi restore. |
| AG588 | test_minute_protection_gap_competition.py. TP khớp thiếu một lot trước gap. Dời một lot depth giữa hai phút, giữ tổng. So SL còn quyền trên phần nào, phí từng fill và khoản dư cuối. |
| AG589 | test_oco_capacity_replacement.py. REPLACE đổi giá đúng lúc IOC khác tranh lot cuối. Đổi một tick qua biên marketable và đảo thứ tự nhập hợp lệ, kiểm sibling còn sống khi lệnh thay bị từ chối. |
| AG590 | test_protection_after_parent_change.py. TP khớp một phần, parent được thêm một lot giữa lúc hủy stop và ACK. Dời fill qua ranh giới hủy. Kiểm lượng thật đã bảo vệ tại từng bước và rủi ro đóng quá. |
| AG591 | test_hedge_pool_queue_resync.py. Qua hai lần reset liên tiếp, đưa print cũ đến sau snapshot thứ hai cùng giá và kích thước. Kiểm không tiêu hao vị trí hàng đợi mới, dùng print mới làm đối chứng. |
| AG592 | test_hedge_pool_shared_print.py. Hai owner cùng mức giá, chia print cuối thành hai phần quanh effect giảm total. Ghim lượng đứng trước và đối chiếu từng fill với peer khi đảo thời điểm nhận. |
| AG593 | test_hedge_bar1m_risk_touch.py. Mark và FX hết hạn cách nhau một ns quanh điểm chạm của GTC và bracket. Đổi riêng nguồn được làm mới, kiểm quyền khớp, posting khi seal và receipt từng phía. |
| AG594 | test_hedge_pool_close_rights.py. Đóng cùng phía ở hai ví, một ví bị giảm quyền sau partial trong khi ví kia còn dư. Đảo thứ tự ví, kiểm phần lệnh được gửi, phần bị chặn và phí thực. |
| AG595 | test_hedge_pool_manual_frontier.py. Một lot reduce tay trước mandate vừa đủ đưa pool về MM. Đổi phí một đơn vị quanh biên, sửa tổng sau partial. Kiểm có cần IOC nữa không và lot tối đa còn được đóng. |
| AG596 | test_delayed_hedge_pool_race.py. Lần IOC đầu hết hạn không fill, funding đổi dấu trước retry. Giữ mark cuối rồi thay mốc bill qua arrival, kiểm lock, tính lại sức mua và thứ tự mandate. |
| AG597 | test_owner_receipt_rights.py. Hai receipt tăng quyền đến ngược thứ tự và một amend giảm tổng. So lượng có thể yêu cầu tại mỗi cutoff với lượng có thể thực khớp, thử đổi owner giữ nguyên tổng. |
| AG598 | test_order_funding_collisions.py. Tách partial trước và sau fixing cùng tổng lot, đặt hủy sát receipt bill. So entitlement theo fill thực, revision còn mở và tiền có thể dùng trước khi nhận. |
| AG599 | test_inverted_correction_receipts.py. Giữ nguyên tổng phí nhưng đổi phân bổ giữa hai correction. Đảo thứ tự công bố, cắt phiên khi mới nhận một phần. Kiểm revision nào client được biết và sức mua thật. |
| AG600 | test_gap_owner_liquidation.py. Hai owner khác giá vốn có stop, gap đưa NAV sát MM. Đổi giá mở một tick và đổi wick sau đó độc lập. Kiểm owner chịu thanh lý, thứ tự stop và phần phí không tính trùng. |
| AG601 | test_expiry_boundary_handoff.py. Thiếu fixing chính thức qua hai lần bàn giao. Đổi riêng mark tạm trong khoảng chờ, sau đó nhận fixing thật. Kiểm tiền chỉ được nhận một lần, thời điểm retire và nguồn giá. |
| AG602 | test_physical_action_hedged_expiry.py. Hai phía cùng đáo hạn có net nhỏ nhưng payable lớn. Dời FX và receipt cuối hai phía quanh checkpoint. Đối soát từng khoản phải trả và số dư sau quy đổi. |
| AG603 | test_paid_expiry_correction_composition.py. Sửa giá lần nữa sau khi một claim đã trả và một claim còn chờ. Đảo thứ tự holder, so delta phải thu, bút toán đảo và ID gốc qua restore. |
| AG604 | test_product_claim_correction_fx.py. Hai claim ngoại tệ sửa trái dấu cùng tổng tiền báo cáo. Dời FX quan sát sau cutoff, kiểm từng đồng, thời gian nhận và phân bổ đúng action qua hai import. |
| AG605 | test_reopen_expiry.py. Thời hạn lệnh thay rơi giữa hai lần mở lại. Lần đầu chỉ khớp một phần, lần hai gap qua stop. Kiểm lệnh cũ còn quyền, terminal duy nhất và không dùng lại depth cũ. |

Nếu fixture không hỗ trợ tổ hợp, nêu symbol chặn và ca hợp lệ
gần nhất, không gộp hai lần chạy thành một bằng chứng. Tách guard
và hồi quy khỏi số tình huống kinh tế mới. Chỉ ghi PRELIMINARY.
Không suy parity thực của sàn. Codex kiểm ứng viên, sửa và commit.
