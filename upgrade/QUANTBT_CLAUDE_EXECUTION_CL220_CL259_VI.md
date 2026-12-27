# Claude · CL220–259 · Quyền thoát lệnh và tính liên tục của lịch sử

Bobby giao tiếp ngày 22/12/2026. Đọc từ worktree
`/home/bobby/pool_alpha/quantbt/upgrade/local/causal-portfolio-clock-438`.
Áp dụng AGENTS.md, [handoff](QUANTBT_CLAUDE_EXECUTION_HANDOFF_VI.md),
[quy tắc song song](QUANTBT_CLAUDE_EXECUTION_CL60_CL99_VI.md),
[phiếu CL180–219](QUANTBT_CLAUDE_EXECUTION_CL180_CL219_VI.md),
[guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#cl220-cl259),
[unified plan](implement.md#cl220-cl259), [cleanup](../docs/BUILD_TEST_CLEANUP.md)
và [execution validation](../docs/execution_validation.md).

## Giao cuốn chiếu

Giữ mọi job hiện có. Hoàn tất và nộp từng phần CL180–219. Nhóm rảnh
làm ID độc lập tiếp theo ngay. Ưu tiên CL220, CL230, CL240 và CL250.
Claude kiểm owner trong ../ag-coordination-79-85/REVIEW_OWNER.md,
đọc CHANNEL.md trước mỗi việc, nối dòng dưới flock. ACK rồi START,
bàn giao từng ID ngay khi seal và báo tiến độ mỗi năm ID, nhắc khi còn mười.
Tối đa bốn trợ lý soạn bài, mỗi ID một người. Claude chạy, kiểm và niêm phong.

Dùng D=.maturin/claude-review-01, giữ core b0da76d4, ELF 078bb6e2
theo D/pins.sha256. Chỉ ghi trong D và nối CHANNEL. Ghi D/tests/test_CL220.py
và D/tests/CL220-01.plan.md theo từng ID. Attempt 01–99 mới. Từ W chạy

```bash
bash upgrade/ag_cases/claude_queue/claude_next.sh CL220 01 probe
```

Dùng seal4.py. Không sửa pin, bộ chạy, job, host, source hoặc Git.
Mỗi ID một worker, một probe và tối đa một quick độc lập đã đo RSS
dưới 768 MiB qua Primus, tính cả lượt chờ. Tối đa 1 GiB tăng mỗi lượt,
dự phòng tổng 5 GiB và 100.000 inode. Chỉ thu hồi scratch riêng đã kiểm
khi không còn sử dụng. Giữ hai bản cài, log và bằng chứng. Không dùng dữ liệu
mới, CI, push, live hoặc phát hành.

## Tiêu chí từng ID

- Đọc route public, symbol và hợp đồng trước khi viết bảng. Giữ bảng mong đợi
  riêng với hành vi đã ghi nhận. Ghi rõ điểm khác ca cũ, oracle độc lập theo
  lot, Fraction hoặc Decimal, đối chứng âm, cutoff và số tiền trước/sau.
  Không biến ảnh chụp hành vi hiện tại thành oracle đúng nghiệp vụ.
- Đối chiếu direct và rebuilt theo test ID, trace, JUnit, mã thoát, import,
  pin ELF, manifest đầu vào, hash helper, cleanup. Ghi cả đơn vị và độ
  chính xác lấy từ request thật. Kiểm restore khi route hỗ trợ.
- Mỗi sai khác cần ca tối giản, tác động, nguồn và đề xuất xử lý. Nếu test
  xanh do ghim hành vi, gắn cờ vấn đề riêng. Thiếu capability thì PARTIAL,
  ghi guard và điều kiện đóng rồi đi tiếp. Nếu trùng đầy đủ thì COVERED
  kèm manifest cũ, không tính thành ca mới. Codex xác minh và quyết định tích hợp.

## Ma trận

Đối chiếu [bracket và OCO](../docs/upgrades/q121-10/oco_bracket_profiles.md)
và [đọc lịch sử](../docs/outcome_accounting.md). Phân biệt trigger,
acceptance, fill, cancel hiệu lực và receipt. Chọn một thay đổi độc lập
mỗi đối chứng. Giữ cùng thứ tự sàn khi chỉ thay thời điểm client nhận.
Với chuỗi lịch sử, ghi cả danh tính nguồn và trạng thái tại điểm nối.

| ID | Đầu mối | Kiểm tra mới |
|---|---|---|
| CL220 | CL194 | TP chưa khớp, chạm SL trong lúc chờ hủy TP. Dịch ACK ±1 ns, đối chiếu hiệu lực hủy và quyền thoát. |
| CL221 | CL194 | Một phần TP khớp giữa yêu cầu hủy và ACK, chỉ một lot còn lại. Kiểm amount SL và không đảo phía. |
| CL222 | CL182 | TP bị từ chối do post-only, giá đi qua SL trước lần thử lại. Đếm budget theo loại child. |
| CL223 | CL194 | Chạm TP, gap xuyên SL và không quay lại. So TP đang treo với TP IOC hết hạn tại cùng mốc. |
| CL224 | CL143 | Partial ở entry tạo thêm lot sau khi TP đã trigger. Kiểm stop cho lượng mới theo incremental và terminal. |
| CL225 | CL194 | Cùng timestamp có expiry TP và tín hiệu SL. Đảo thứ tự hợp lệ, so log microstep, tiền và lệnh còn sống. |
| CL226 | CL149 | Hai đường nội phút cùng cực trị, đổi riêng đoạn sau lần chạm đầu. So quyền sibling và thời điểm được đọc bar. |
| CL227 | CL154 | Lệnh thoát vướng STP và TP đang treo, cùng lúc có lệnh ngoài giảm vị thế. Tách guard tĩnh khỏi va chạm maker thực. |
| CL228 | CL194 | Restore ngay sau khi stop được bật lại do TP partial, trước receipt cancel. Không gửi hai stop khi nối. |
| CL229 | CL198 | Hai bracket khác mã tranh ví phí ở lúc stop hủy TP. Đổi thứ tự ID, kiểm release từng hold. |
| CL230 | CL199 | Đặt đỉnh mới khi flat giữa hai vị thế. So đỉnh trước flat và sau tái mở với cùng mức trigger cuối. |
| CL231 | CL199 | Short đối xứng với đáy mới khi flat. Giữ khoảng cách tick, đổi hướng gap khi tái mở. |
| CL232 | CL146 | Retries quanh hạn mandate khi vị thế mới cùng mã mở đúng hạn ±1 ns. Xác định lệnh nào còn quyền tới book. |
| CL233 | CL140 | Nhiều lần flat trong cùng timestamp, fill khác sequence. So số lần crossing zero và quyền trailing khi restore. |
| CL234 | CL148 | Giảm A bằng đúng lot đã biết, B tăng lot trước receipt của A. Đổi thứ tự nhận và kiểm từng owner. |
| CL235 | CL145 | DCA thoát hết trong lúc safety đã được nhận nhưng chưa khớp. So safety bị hủy với có fill sau lần flat. |
| CL236 | CL190 | Chỉ giảm một phần trước đỉnh mới, một lot gốc còn sống. Tách quy tắc giữ đỉnh cho lot cũ và lot tăng thêm. |
| CL237 | CL151 | Dời đỉnh qua khoảng halt. So cập nhật trigger với quyền khớp khi book mở lại và mất thanh khoản một phía. |
| CL238 | CL177 | Thay riêng dữ liệu sau reconnect khi đã trigger. Kiểm bất biến của giá tham chiếu cũ, order identity và retry. |
| CL239 | CL199 | Đóng sạch bằng maintenance IOC rồi tái mở trước khi trailing hết hạn. Kiểm không tính phí hoặc giảm vị thế hai lần. |
| CL240 | CL204 | Giữ notional và thiếu hụt IM ở hai biểu diễn lot và giá ngay hai phía lũy thừa hai. Ghi số nguyên, mark, tolerance. |
| CL241 | CL200 | Cùng vốn đủ đúng biên, chia entry thành hai phần chỉ phần cuối có phí tối thiểu. So reserve và phí thực ghi. |
| CL242 | CL203 | Phần dư của chính lệnh partial và lệnh thứ hai cùng giá. So số IM được giữ ở cả hai cách phân chia. |
| CL243 | CL205 | Nonworsening close với vị thế hedge đối xứng, thay riêng thứ tự side có cùng tiền và gross. |
| CL244 | CL206 | Hủy một lệnh rồi giảm lệnh còn lại cùng timestamp. Dời riêng release qua reprice và kiểm cấp lại vốn. |
| CL245 | CL202 | Phí vào và rebate đến lệch clock, vốn thiếu một quantum trước rebate. Kiểm không vay phí chưa post. |
| CL246 | CL208 | Dịch FX một bước biểu diễn sát ngưỡng IM khi wallet khác bù trừ. Tính lại tỷ lệ chính xác và trạng thái stale. |
| CL247 | CL209 | Lệnh mở ở biên IM đã được nhận, trước fill có funding một quantum. So thứ tự admission, recheck và posting. |
| CL248 | CL189 | Thay riêng số slot terminal còn giữ, lệnh thêm bị bác khi reserve sát trần. Kiểm hold còn lại của lệnh thoát. |
| CL249 | CL169 | Hai ví cùng pool, một ví thiếu đúng phí tối thiểu. Đảo quyền ưu tiên hai lệnh đóng và đối chiếu ví trả phí. |
| CL250 | CL211 | Nối segment đóng một phần và correction trước hoặc sau ACK cuối. So replay liền và lý do guard. |
| CL251 | CL219 | Hai prefix có cùng trạng thái biên nhưng phân bổ phí khác, chọn PnL sát zero để kiểm win chuyển thành hòa hoặc loss. |
| CL252 | CL219 | Cùng tiền và vị thế ở cut, hai lịch sử khác thời gian mở. So holding time và số episode ghi sai khi ghép nhầm. |
| CL253 | CL219 | Cùng prefix qua archive và kết quả còn ở bộ nhớ. Phân biệt kiểm hash artifact, identity parent và nối kinh tế. |
| CL254 | CL219 | Hai cut, thay riêng segment giữa bằng chuỗi khác có cùng trạng thái hai đầu. Đối chiếu net, phí, số lần đóng. |
| CL255 | CL213 | Đổi đơn vị tiền kế toán khi giữ giá trị quy đổi ở biên. Kiểm từ chối nối sai quantum và readback từng settlement. |
| CL256 | CL215 | Hai owner có PnL trái dấu và tài khoản hòa. Phân biệt episode NET với win rate riêng, không suy diễn khi thiếu provenance. |
| CL257 | CL217 | Close bị từ chối rồi đóng bằng lệnh khác có phí. Kiểm báo cáo chỉ dùng execution thành công kể cả sau nối. |
| CL258 | CL212 | Cùng economic time với correction đến sau, cắt đúng trước receipt, so guard của fill tương lai với revision tương lai. |
| CL259 | CL219 | Đổi ID operation ngoài phần đã đọc rồi nối lại theo hai thứ tự hợp lệ. Kiểm lỗi duplicate và bất biến các kỳ đã chốt. |
