# Claude · CL180–219 · Bảo vệ vị thế và biên ký quỹ

Bobby giao tiếp ngày 22/12/2026. Đọc từ worktree
`/home/bobby/pool_alpha/quantbt/upgrade/local/causal-portfolio-clock-438`.
Áp dụng AGENTS.md, [handoff](QUANTBT_CLAUDE_EXECUTION_HANDOFF_VI.md),
[quy tắc song song](QUANTBT_CLAUDE_EXECUTION_CL60_CL99_VI.md),
[phiếu CL140–179](QUANTBT_CLAUDE_EXECUTION_CL140_CL179_VI.md),
[guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#cl180-cl219),
[unified plan](implement.md#cl180-cl219), [cleanup](../docs/BUILD_TEST_CLEANUP.md)
và [execution validation](../docs/execution_validation.md).

## Giao cuốn chiếu

Giữ mọi job hiện có. Hoàn tất và nộp từng phần CL140–179. Nhóm rảnh
làm ID độc lập tiếp theo ngay. Ưu tiên CL180, CL190, CL200 và CL210.
Claude kiểm owner trong ../ag-coordination-79-85/REVIEW_OWNER.md,
đọc CHANNEL.md trước mỗi việc, nối dòng dưới flock. ACK rồi START,
bàn giao từng ID ngay khi seal và báo tiến độ mỗi năm ID, nhắc khi còn năm.
Tối đa bốn trợ lý soạn bài, mỗi ID một người. Claude chạy, kiểm và niêm phong.

Dùng D=.maturin/claude-review-01, giữ core b0da76d4, ELF 078bb6e2
theo D/pins.sha256. Chỉ ghi trong D và nối CHANNEL. Ghi D/tests/test_CL180.py
và D/tests/CL180-01.plan.md theo từng ID. Attempt 01–99 mới. Từ W chạy

```bash
bash upgrade/ag_cases/claude_queue/claude_next.sh CL180 01 probe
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

| ID | Đầu mối | Phép kiểm mới |
|---|---|---|
| CL180 | CL154 F8 | Đổi riêng nhóm STP của đối tác, không có maker cùng nhóm. So khả năng nhận entry và chặn trailing trước khi xét depth. |
| CL181 | CL154 | Partial entry rồi stop trước khi cancel ACK, bật STP. Kiểm residual, khóa vốn và quyền thoát ngay khi ACK đến. |
| CL182 | CL154 | So bracket chỉ TP, chỉ SL và cả hai nếu hỗ trợ. Ghi lý do từ chối từng child và trạng thái sibling sau lần đầu. |
| CL183 | stp.rs | Phân biệt close thuộc package được miễn và close rời cùng account. Thay riêng ID liên kết, kiểm không mượn quyền. |
| CL184 | CL154 | Restore ngay sau khi entry khớp, trước khi child được tạo. Kiểm chính sách STP, retry budget và lý do còn giữ nguyên. |
| CL185 | OMA-07 | Một account bật STP trong nhóm có hai account. Cùng mã khác maker, kiểm chặn close có lan qua account hay không. |
| CL186 | CL154 | Tách STP synthetic và mặc định khi post-only exit không cross. Đo thứ tự guard và reserve. |
| CL187 | CL154 | So FOK reduce-only và IOC khi depth đủ, thiếu một lot. Kiểm ưu tiên từ chối cancel-both và giữ nguyên book. |
| CL188 | CL154 | Hai lần từ chối bảo vệ cách nhau một funding payment. Dựng lại entitlement, phí và vị thế còn mở. |
| CL189 | CL105 | Lặp từ chối tĩnh khi bật STP, gần trần slot. Theo dõi lệnh độc lập còn được nhận và thời điểm hết quyền. |
| CL190 | CL148 | B partial ngay trước trigger A, so cùng mã và khác mã, đo lot đóng từ từng owner theo cả hai chính sách. |
| CL191 | CL140 | Flat do nhiều fill có mức giá khác nhau, vào lại đúng giá vốn cũ. Đổi thứ tự chia fill và kiểm quyền cũ. |
| CL192 | CL146 | Sau flat, B mới gửi lệnh chưa fill khi retry xét. Dịch fill qua đúng một microstep, so admission với match. |
| CL193 | CL142 | A và B vào giá khác nhau, bán ngoài một phần. So ba cách ghi quyền FIFO, theo owner và NET trên cùng chuỗi cash. |
| CL194 | CL149 | Hai bracket cùng mã nếu hỗ trợ, một sibling hủy muộn khi bracket khác vừa khớp. Kiểm lot và reserve từng parent. |
| CL195 | CL147 | Sau restore, dời riêng ACK đóng lệnh qua lần tái mở. Kiểm lệnh trùng và attribution theo thời điểm nhận. |
| CL196 | CL145 | DCA nhiều mức, lot gốc đã hết nhưng safety order còn sống. Kiểm lệnh mới tạo quyền thoát nào. |
| CL197 | CL144 | Vừa đảo short vừa có BUY reduce-only đang chờ. Kiểm chặn sai phía và việc kích hoạt lại khi đảo ngược. |
| CL198 | CL148 | B giảm trước khi lệnh bảo vệ A đến book, depth chỉ đủ một phần. So đối chứng không cạnh tranh. |
| CL199 | CL177 | Gap qua stop khi flat rồi mở lại trước giá hồi. So trigger, high-water và quyền sau khi đổi thế hệ vị thế. |
| CL200 | CL167 | Với cặp K đảo kết quả, giữ mark và dịch riêng cash ±1 và ±2 quantum, ghi tolerance theo hợp đồng và thiếu hụt chính xác. |
| CL201 | CL167 | Biểu diễn cùng một mức thiếu bằng hai precision ví được hỗ trợ, giữ tiền thực và lot tương đương. |
| CL202 | CL167 | Giữ NAV và IM, chuyển một quantum giữa phí cố định và cash ban đầu. Kiểm quyết định và reserve sau làm tròn. |
| CL203 | CL166 | Giữ gross, chia một working order thành hai limit cùng giá. So thiếu hụt khi amend tăng một lot. |
| CL204 | CL167 | Thay đổi riêng multiplier và lot size nghịch đảo có giá trị tương đương, kiểm cả hai phía và phí. |
| CL205 | CL165 | Tìm route cho F1 với collateral bổ sung không có giao dịch. Nêu chính xác điều kiện chặn nếu không tới nonworsening_close. |
| CL206 | CL167 | Sau partial, hủy phần còn lại khi vốn nằm đúng biên. So IM, giá trị hold đã trả, quyền gửi lệnh kế tiếp. |
| CL207 | CL108 | Tạo shortfall bằng funding debit thay vì giảm cash khởi tạo. So snapshot và admission cùng mốc hiệu lực. |
| CL208 | CL167 | Giữ giá trị kinh tế, đảo thứ tự tính FX của hai ví cùng tick. So trường hợp FX là lũy thừa hai với FX thập phân. |
| CL209 | CL167 | Restore sau reprice và trước admission lần hai. Tách lỗi lượng tử, tolerance và kiểm Some(0.0). |
| CL210 | CL179 | Lot cuối đóng bằng hai fill cùng timestamp có phí khác nhau. Đối chiếu execution, episode, PnL và win rate. |
| CL211 | CL179 | Thử nối lịch sử trước restore khi segment sau chỉ chứa correction, kiểm parent và không lặp phí. |
| CL212 | CL164 | Sửa funding qua zero sau khi đóng, đo win, loss, hòa từng receipt và xử lý revision lặp. |
| CL213 | CL170 | Hai mã trùng local ID, khác settlement. Đối chiếu FX và danh tính sau khi đổi thứ tự page. |
| CL214 | CL179 | Ngắt đoạn ở lần đóng rồi đảo vị thế cùng tick. Kiểm số episode và phân bổ phí mở mới khi nối lại. |
| CL215 | CL148 | A bị đóng thay bởi B, cùng dấu tổng PnL nhưng khác dấu từng alpha. Ghi attribution có thực và dòng không thể phân bổ. |
| CL216 | CL169 | Hai ví cùng pool nhận fill, một ví có rebate đến muộn. Giữ clock riêng cho equity, available và readback. |
| CL217 | CL154 | Lệnh thoát bị STP từ chối rồi đánh dấu cuối kỳ. Kiểm không ghi lãi lỗ đã thực hiện, phí hoặc win giả. |
| CL218 | CL176 | Đảo đường trong phút nhưng giữ cùng giá đóng, so báo cáo thời gian nắm giữ và PnL khi vào và thoát cùng bar. |
| CL219 | CL179 | Tách history ở hai cutoff liên tiếp, đọc lại theo các cách ghép hợp lệ. So duplicate, missing và segment sai lineage. |
