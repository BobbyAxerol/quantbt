# Claude · CL260–299 · Dự phòng, rebate, lịch sử và khớp lệnh

Bobby giao tiếp ngày 22/12/2026. Đọc từ worktree
`/home/bobby/pool_alpha/quantbt/upgrade/local/causal-portfolio-clock-438`.
Áp dụng AGENTS.md, [handoff](QUANTBT_CLAUDE_EXECUTION_HANDOFF_VI.md),
[quy tắc song song](QUANTBT_CLAUDE_EXECUTION_CL60_CL99_VI.md),
[phiếu CL220–259](QUANTBT_CLAUDE_EXECUTION_CL220_CL259_VI.md),
[guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#cl260-cl299),
[unified plan](implement.md#cl260-cl299), [cleanup](../docs/BUILD_TEST_CLEANUP.md)
và [execution validation](../docs/execution_validation.md).

## Giao cuốn chiếu

Giữ mọi job hiện có. Hoàn tất và nộp từng phần CL220–259. Nhóm rảnh
làm ID độc lập tiếp theo ngay. Ưu tiên CL260, CL270, CL280 và CL290.
Claude kiểm owner trong ../ag-coordination-79-85/REVIEW_OWNER.md,
đọc CHANNEL.md trước mỗi việc, nối dòng dưới flock. ACK rồi START,
bàn giao từng ID ngay khi seal và báo tiến độ mỗi năm ID, nhắc khi còn mười.
Tối đa bốn trợ lý soạn bài, mỗi ID một người. Claude chạy, kiểm và niêm phong.

Dùng D=.maturin/claude-review-01, giữ core b0da76d4, ELF 078bb6e2
theo D/pins.sha256. Chỉ ghi trong D và nối CHANNEL. Ghi D/tests/test_CL260.py
và D/tests/CL260-01.plan.md theo từng ID. Attempt 01–99 mới. Từ W chạy

```bash
bash upgrade/ag_cases/claude_queue/claude_next.sh CL260 01 probe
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

Đọc [quyền đóng và reserve](../docs/alpha_portfolio.md),
[bracket và OCO](../docs/upgrades/q121-10/oco_bracket_profiles.md)
và [đọc lịch sử](../docs/outcome_accounting.md). Phân biệt lệnh thiếu
dự phòng với lệnh bị hủy. Đối chiếu tiền đã post và tiền dự kiến theo
đúng profile. Khi ghép lịch sử, giữ nguyên artefact gốc và chỉ dùng
các kết quả độc lập được tạo hợp lệ. Không suy luận rằng cùng số dư
là đủ xác định nguồn. Ghi riêng số ca pytest, request duy nhất và cặp
đối chứng. Trước seal so khớp ID, trạng thái trong report và coverage.
Khi đính chính, giữ nguyên lượt cũ và ghi lượt thay thế trong bảng chốt.

| ID | Đầu mối | Phép kiểm mới |
|---|---|---|
| CL260 | CL233 | Long 5, ba lệnh −5,+3,−3 cùng ns. Đổi riêng lệnh đóng đầu hoặc cuối sang reduce-only. So hold và ID bị hủy. |
| CL261 | CL233 | Đối xứng Short với cận dưới thay đổi một tick. Giữ phí và giá vốn tương đương, tính trước giá vốn xấu nhất. |
| CL262 | CL233 | Lệnh tăng vị thế chỉ khớp một phần. Hủy phần dư trước và sau khi lệnh đóng tới book. So giá vốn, hold và phí. |
| CL263 | CL233 | Lệnh thứ ba tăng lượng qua amend sau khi lệnh đầu đã được nhận. So trường hợp đặt mới cùng tổng lượng. |
| CL264 | CL233 | Tách lệnh −3 thành −1 và −2, giữ nguyên tổng phí và quyền ưu tiên rồi đảo thứ tự. Tìm lệnh gây thiếu cận. |
| CL265 | CL233 | Tách thời điểm tới book của lệnh tăng bằng 1 ns, giữ receipt giống nhau. Đo thứ tự reprice ở từng microstep. |
| CL266 | CL233 | Cùng ba lệnh ở hai instrument, chuyển riêng lệnh tăng sang mã thứ hai cùng ví. Kiểm cách ly giá vốn. |
| CL267 | CL233 | Thay riêng giá trần bằng limit cách giá vốn một tick với quantum khác 1. Tính điểm đầu tiên cận hold đổi. |
| CL268 | CL233 | GTC tăng đã giữ tiền, đổi sang IOC hoặc FOK thiếu depth một lot. Kiểm hold sau reject và quyền khớp của lệnh đóng đầu. |
| CL269 | CL233 | Restore sau admission cuối, ngay trước và sau lần hủy đầu. Dựng lại cả reserve từng order và tiền khả dụng từ audit. |
| CL270 | CL245 | Đổi rebate maker về 0 trước fill nếu profile hỗ trợ. Đối chiếu lại hold và admission. Nếu bị chặn, lưu guard và profile. |
| CL271 | CL245 | Lệnh post-only tạo rebate dự kiến bị hủy trước khớp. Kiểm vốn cho lệnh kế tiếp tại cancel hiệu lực và ACK. |
| CL272 | CL245 | Một phần maker đã khớp, phần dư chờ. Tách rebate đã post và dự kiến theo lot, thay phần dư qua amend giảm. |
| CL273 | CL245 | Lệnh maker bị từ chối vì cross sau khi book đổi. Kiểm không còn sức mua từ rebate sau từ chối. |
| CL274 | CL245 | Giữ tổng rebate bằng nhau bằng cách chia nhiều lệnh, định lượng chênh do làm tròn mỗi fill tại ±1 quantum. |
| CL275 | CL245 | Tách maker và taker trong một vòng đời GTC. So phần rebate dự kiến với phí khớp thực theo vai trò. |
| CL276 | CL245 | Hai mã cùng settlement. Đo lệnh của mã B được nhận nhờ rebate dự kiến trên mã A hay không. Đối chứng ví khác. |
| CL277 | CL245 | So phí âm ở spot và futures trên các profile cho phép. Chỉ rõ tài liệu áp dụng cho từng route và ngưỡng tiền thực. |
| CL278 | CL245 | Funding debit đến trước hoặc sau fill tạo rebate cùng timestamp. So IM, tiền, hold và quyết định nhận lệnh tiếp. |
| CL279 | CL245 | Restore giữa maker fill và client receipt. Kiểm không cộng hai lần rebate khi còn lệnh chờ cùng mã. |
| CL280 | CL251 | So trường identity hiện có ở hai prefix cùng trạng thái khác phí. Đối chứng chỉ đổi ID khi tiền và fill giữ nguyên. |
| CL281 | CL251 | Giữ nguyên số episode nhưng đổi phân bổ phí vào giữa hai mã tại cut. So win rate theo mã và toàn tài khoản. |
| CL282 | CL252 | Hai prefix cùng phí và giá vốn, khác giờ mở. Đo vòng đời quanh cut ±1 ns với đoạn sau có partial close. |
| CL283 | CL254 | Hai cách chia fill tương đương cùng một nguồn. Kiểm giải pháp ràng buộc nguồn không loại nhầm cách nối hợp lệ. |
| CL284 | CL251 | Thêm một episode hòa độc lập trước và sau điểm nối. Tính tử, mẫu và tác động của quy tắc lọc hòa lên win rate. |
| CL285 | CL254 | Đổi segment giữa khi đảo chiều hai lần. Giữ cả hai trạng thái biên, so PnL từng phía, số episode và phí chuyển tiếp. |
| CL286 | CL253 | So danh tính kết quả trước và sau roundtrip archive có hỗ trợ. Xác định trường nào còn đủ để xác nhận cha, ghi giới hạn. |
| CL287 | CL211 | Correction thay riêng phí có clock riêng làm thay đổi kết quả sát hòa vốn. So một lần chạy đầy đủ và guard khi nối. |
| CL288 | CL257 | Chuỗi có reject và fill khác ID nhưng cùng tổng tiền. Kiểm reject không tạo episode hay che khuất nguồn thật. |
| CL289 | CL219 | Lập bảng phân biệt lỗi trùng operation, sai horizon và sai lineage. So guard khi chỉ một thuộc tính thay đổi, thử hai kiểu nối. |
| CL290 | CL194 | Lệnh IOC hoặc FOK của đối tác dùng depth trước TP. Khi SL chạm, đối chiếu trigger-OCO và fill-OCO cùng số lot. |
| CL291 | CL220 | FOK đối tác thiếu một lot, depth phải còn cho TP. So với đủ một lot và tình huống IOC tiêu một phần. |
| CL292 | CL221 | TP đang partial gặp amend giảm dưới lượng đã khớp rồi chạm SL. Kiểm lệnh gốc còn hiệu lực và lượng stop. |
| CL293 | CL222 | TP bị post-only reject vì maker cùng nhóm. So với maker ngoài nhóm và kiểm quyền gửi SL khi hết budget. |
| CL294 | CL223 | TP GTD hết hạn đúng lúc gap xuyên SL. Dời riêng thời hạn qua mốc đó và so thứ tự expiry với trigger. |
| CL295 | CL225 | Hai sibling cùng tick nhưng book có spread. Dùng hai thứ tự trade và quote hợp lệ, so giá trigger và giá khớp. |
| CL296 | CL226 | Cùng OHLC phút, giữ nguyên High trước Low, thêm nhịp quay đầu sau entry. Đối chiếu đường tick với từng giả định BAR1M. |
| CL297 | CL227 | TP và lệnh ngoài tranh cùng maker có giới hạn STP, đổi riêng group và đo depth còn lại cho SL. |
| CL298 | CL228 | Ngắt sau TP partial, ngay trước release hold và sau ACK. So kết quả khôi phục khi SL gửi lại. |
| CL299 | CL229 | Hai mã đánh stop chung ví, một mã hết depth. Đổi thứ tự tiếp cận, kiểm không ghi phí giả hay chuyển quyền reserve. |
