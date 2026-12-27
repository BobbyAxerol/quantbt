# Antigravity · 20 goal liên tiếp AG166–185

Bobby duyệt một lần. Giữ **một phiên AG** làm liên tục đến hết AG185.
Sổ chung là `/home/bobby/pool_alpha/quantbt/upgrade/local/ag-coordination-79-85/CHANNEL.md`.
Các phiếu và sổ đều ở cùng thư mục local. Đọc AGENTS.md, runbook cleanup,
unified plan và guide trong worktree Codex, quy tắc an toàn của
`QUANTBT_AG_INDEPENDENT_AUDIT_R79_R85_VI.md` và phiếu `GOAL_AG160_165_VI.md`.
Lịch dưới đây thay mốc dừng cũ và yêu cầu chờ ACCEPTED giữa các gói.

## Vòng lặp và phục hồi

1. Chỉ một AG ghi vào worktree ag-audit-79-85. Thực hiện AG160–165 trước
   theo phiếu cũ. Khi đã DONE, lập tức nhận các gói AG166–170, AG171–175,
   AG176–180, AG181–185 theo thứ tự. Không kết thúc phiên sau từng gói.
2. Trước mỗi vòng, sau khi giao và khi tiếp tục phiên, đọc lại sổ từ lần
   START gần nhất, kiểm cả HOLD và yêu cầu sửa. Ghi nối tiếp dưới khóa
   flock độc quyền ngay trên CHANNEL.md, kiểm lại trong khóa, không tạo
   START thứ hai khi gói đã bắt đầu. Không giữ khóa hoặc slot lúc chờ.
   Nếu chính phiên đó được nối lại, kiểm receipt và ghi RESUME từ vòng
   chưa hoàn tất, dùng attempt mới. Nếu phiên khác đang làm, không chạy trùng.
3. Mỗi goal có một dòng READY, NO_REPRO hoặc FINDING kèm đường dẫn.
   Báo FINDING ngay khi có đối chứng, giữ fixture sai và log gốc. Tiếp tục
   goal độc lập kế tiếp trên cùng pin, không chờ Codex commit. HOLD theo
   đúng phạm vi. Nếu pin sai hoặc có rủi ro ghi đè, báo BLOCKED và dừng phần
   liên quan. Không tự đổi pin. Ghi DONE mỗi gói năm vòng kèm coverage.json,
   mảng rounds_ag166_170 rồi thay theo dải, cùng schema AG154–159. Đọc lại
   CHANNEL ngay và nhận gói kế. Sau AG185 ghi DONE tổng, kiểm yêu cầu
   RETEST còn mở và báo Codex. Không tự thêm vòng 186.
4. Sổ không thể đánh thức phiên đã tắt. Nếu bị gián đoạn, dùng lại đúng
   phiên hoặc kiểm phiên cũ đã dừng trước khi nhận lại. Không dùng daemon.
   Codex xử lý lỗi, tích hợp, nghiệm thu tổng sau tất cả các gói và commit.

## Hợp đồng kiểm thử

Worktree AG ở 04e38c7 chỉ ghi tệp test mới trong tests/q12116 và biên nhận
.maturin/ag-audit/rNNN/attempt-NNN. Giữ nguyên mọi tệp và seal đã bàn giao.
Runtime a535935052fe936a25c5f3919a95e93abe332eeb, tree
27dcb993f907d6bd9f4946db35a3416c1ebba722. Dùng bảng hash và đường dẫn trong
CANDIDATE_AG81B_a535935.md, không chạy lại hướng dẫn lịch sử của phiếu pin.
Hai target offline độc lập direct và rebuilt, Python 3.12 -I -B. Kiểm origin,
ELF c5c9d637, manifest Rust, tools và helper đúng pin trước từng lượt.
Không sửa source, Git, CI, hạ tầng, không publish, live, holdout hay dữ liệu riêng.

Trước mỗi vòng ghi ít nhất ba giả thuyết mới, oracle số độc lập, seed,
timeline và clock quan sát, route public cùng khả năng thực. Chỉ đổi một yếu tố
trong mỗi đối chứng. Kiểm tiền và lượng tại từng event. Biến đổi output thật
qua cùng comparator để chứng minh phép kiểm bắt sai. Nêu rõ lỗi fixture,
runtime, khác profile, thiếu bằng chứng. Nếu route thiếu khả năng, kiểm guard
chính xác và ca hợp lệ sát nhất, giữ tổ hợp thiếu ở trạng thái chưa kiểm.
Không chấp nhận đổi tên ca cũ, nới oracle, bỏ qua exception hay tính hai
vai trò thành hai ca mới. Giữ JUnit, workload từng ID, trace, origin, hash,
lệnh chạy, mọi lần thử và báo cáo giới hạn. Kiểm trùng ID và xuất manifest.

Mỗi vòng tối đa 1 GiB đĩa tăng thêm, dự phòng 5 GiB và 100.000 inode.
Kiểm dung lượng và inventory trước, dọn riêng scratch không hoạt động,
ghi biên nhận cleanup từng vòng. Dùng `primus-build --lane probe --wait --`
cho ca dưới 1 GiB RAM, chuyển check khi cần. Một worker, một luồng BLAS,
OMP và NUMBA. Báo khi chờ quá năm phút.

## Thứ tự goal

| ID | Giả định phải thử phá |
|---|---|
| AG166 | V4/V5 lệnh thoát LIMIT và STOP cùng mở qua gap, OCO với một chân chỉ được khớp một phần. Dịch riêng giới hạn sức khớp từ 0, 1 tới vừa đủ. Kiểm quyền chân còn lại ở lần quay đầu. |
| AG167 | BAR1M trailing trên short qua phút phẳng rồi gap. Tách mốc kích hoạt, watermark và fill thực. Đảo cực trị trước activation, giữ nguyên đoạn sau và thử cold restore trên cả hai feedback. |
| AG168 | Book có iceberg hoặc nhiều mức hiển thị tương đương. Cập nhật giảm kích thước ngoài sau partial, sau đó IOC quét hai mức. Đo lượng mới được dùng lại theo generation, phí maker/taker và tiền dư. |
| AG169 | Lệnh reduce-only của hai chủ trên cùng mã với một lần đảo chiều xen giữa. Đảo từng priority và lượng được bảo vệ, truy rõ fill nào có quyền đóng tồn kho, phí và reject. |
| AG170 | Giá trigger theo mark lệch last khi spread rộng, mark cũ hết hạn sát funding. Dịch riêng receipt trước và sau reconnect. Ghi rõ profile nào không có stream độc lập. |
| AG171 | Đóng một phần khi hệ số hợp đồng khác 1, giá vốn nằm giữa tick. Dời đúng một lot qua biên maintenance rồi so IM, MM, PnL và số dư sau bước liquidation kế tiếp. |
| AG172 | Hedge LONG và SHORT cùng instrument, phí rebate làm một phía vượt ngưỡng thôi thanh lý. Xác định bên nào được giảm, giữ bên đối ứng, kiểm cold ngay sau posting. |
| AG173 | Cross pool nhiều settlement với hai mandate, một tỷ giá hết hạn giữa hai IOC. Thay riêng FX tương lai, kiểm đánh giá lại shortfall, quyền depth và chặn dữ kiện stale. |
| AG174 | Vay spot qua rollover, hoàn một phần đúng mốc accrual rồi nhận credit muộn. Đối chiếu principal, lãi, hạn mức và round từng quantum khi replay cùng ID. |
| AG175 | Futures đáo hạn khi còn GTC và funding cùng ngày. Dời fixing, settlement và report qua nhau theo thứ tự hợp lệ. Không để tồn kho đã đóng nhận thêm lãi hoặc bị đóng hai lần. |
| AG176 | Basket ba mã cạnh tranh cash. Hai mã thật, một mã chỉ có giá carry. Đổi riêng thứ tự cột và chèn hàng trống. Kiểm thời điểm leg đủ giá, multiplier và unwind. |
| AG177 | Arbitrage tam giác, leg giữa nhận rebate bằng tài sản khác và phải làm tròn lot. Kiểm dùng net output thực có, rollback khi leg ba thiếu một quantum và retry trên book còn nguyên. |
| AG178 | Options call/put gần đáo hạn qua ranh giới intrinsic bằng 0. Giữ underlying và chỉ đổi clock nhận vol. So mark, collateral, thanh toán, vị thế hedge và guard giá stale. |
| AG179 | Hai alpha, một mã mỗi bên, recall đúng lúc một order bị replace giảm khối lượng. Kiểm release reserve trước và sau ACK, giới hạn vốn và attribution của bên kia. |
| AG180 | Snapshot tài khoản sau disconnect khi lệnh có hai partial, một bust và một fee revision lệch clock. Phát lại chồng lấn, đếm posting theo identity và kiểm xung đột payload. |
| AG181 | APF với deposit hoặc withdrawal giữa hai fill. Định giá đến muộn ở ranh giới ngày. Tách return khỏi cash flow, kiểm drawdown và khả dụng khi đọc archive. |
| AG182 | RI membership thay đổi đúng cutoff, một mã chưa có mark và một mã có exposure về 0. Dời thứ tự nhận FX và membership. Kiểm mẫu số, UNKNOWN và cold restart. |
| AG183 | WFO hai fold dùng chung calendar, một order sống qua biên. Kiểm reset hoặc carry theo policy, quyền truy cập và biến đổi OOS không đổi kết quả trước cutoff. |
| AG184 | NautilusTrader thật với quote gap rồi hồi spread, lệnh post-only được amend từ passive thành marketable. Đối chiếu thời điểm kiểm giá, trạng thái lệnh cũ khi reject và quyền dùng lại depth. |
| AG185 | Replay synthetic kết hợp hai chủ, funding, một amend và thanh lý sát nhau. Dừng ở mọi cursor được hỗ trợ. Dựng độc lập cash, fee, inventory và NAV từ từng posting, tìm prefix sai ngắn nhất. |
