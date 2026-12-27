# CL2804–3003 · Clock, thanh khoản và phân bổ tiền

Bobby giao tiếp các vòng kiểm định ngày 23/12/2026 UTC. Đọc AGENTS.md,
[kế hoạch](implement.md#cl2604-cl3603), [guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#cl2604-cl3603),
[handoff](QUANTBT_CLAUDE_EXECUTION_HANDOFF_VI.md),
[phiếu trước](QUANTBT_CLAUDE_EXECUTION_CL2604_CL2803_VI.md),
[quy trình niêm](QUANTBT_CLAUDE_EXECUTION_CL564_CL603_VI.md)
và [cleanup](../docs/BUILD_TEST_CLEANUP.md).

## Bàn giao và phạm vi

Giữ tám nhóm soạn cùng một người đọc chéo và tính tay, tính chung với
các vòng đang chạy. Giữ trần chung của phiếu trước.
Mỗi nhóm chốt dải đang giữ rồi nhận một dải bên dưới, không phải đợi
nhóm khác. Một ID một người giữ. Ghi ACK theo SHA256 và START dưới flock
trong CHANNEL theo REVIEW_OWNER. Nếu chuyển ID, ghi trước khi chạy.
Nhắc khi toàn hàng còn 100, 30 và 5 ID. Bàn giao từng ID và đối chứng nhỏ nhất ngay
khi có. Chốt FINAL_CL2804_CL3003_VI.md và WAITING khi xong nếu chưa có phiếu mới.

Claude giữ D/pins.sha256, core b0da76d4 và ELF 078bb6e2 trên cả hai vai trò.
Chỉ ghi D và nối CHANNEL. Không sửa Git, source, host, job, không CI,
push, dữ liệu mới, giao dịch hay optimizer. Chỉ một probe và một quick
đã đo dưới 768 MiB, qua Primus, mỗi lượt một worker. Quản lý scratch
tăng tối đa 1 GiB, chừa 5 GiB và 100.000 inode. Dừng cấp thêm lượt
nếu thiếu ngân sách, giữ evidence, báo ngay và tiếp tục review tĩnh.
Áp dụng launcher, kiểm tra trước và sau, cleanup và niêm như phiếu trước.
Không sửa tệp sau niêm. Đính chính riêng kèm manifest gốc.

## Tiêu chí

Tối đa 100 ca mỗi ID mỗi vai trò. Mỗi ID có delta so với receipt cũ,
giả định được kiểm, contract, route, profile, owner, clock và oracle độc lập.
Nếu trùng một ca trước, dùng biến thể tương tác mới và dẫn ID cũ.
Ghi từng bước về order, fill, depth, reserve, phí, vị thế và tiền trong phạm vi.
Tách lỗi fixture, guard, giới hạn route, quan sát và sai hợp đồng. Route
không hỗ trợ ghi PARTIAL. Đừng suy diễn điều kiện mới thành bug của pin.
Ghi rõ nguồn policy, ngày và profile nếu dùng OKX hay Binance. Nautilus
chỉ dùng trong giao semantics. Tách giả định đường giá khỏi dữ kiện có
thể quan sát. Với mỗi FINDING, cung cấp đối chứng một biến, sự kiện sai
đầu tiên, số tiền hoặc lot lệch và tác động restore. Người đọc chéo ưu tiên
mọi ca đỏ, ca đối chứng thất bại và ít nhất một mẫu đạt của mỗi nhóm.
Codex tiếp nhận từng biên nhận và tái kiểm bản sửa riêng trên ứng viên.

## Claude nghiệm thu kỹ thuật từng ID

Theo yêu cầu của Bobby, nhóm làm bài phải chấm và kết luận từng ID trên
pin đang giữ. Người đọc chéo tính lại bằng tay mọi phản ví dụ và mỗi nhóm
bốn ID chọn ít nhất một ca xanh nhạy ngưỡng. Mở lại khi sai fixture.
Dùng hai vai installed, kiểm import origin, ELF, JUnit, exit, trace,
request hash, nguồn policy đúng profile, kiểm bất biến giữa các bước và
đối chứng âm. Khi có thể, đổi đúng một biến tương lai, ngắt tại sự kiện
nghi vấn, so replay với restore. Với F10 ưu tiên khoản đã ghi sổ so với
rebate chưa post. Với OCO tách trigger, quyền giữ lot, fill, cancel và ACK.
Chỉ dùng archive nhỏ sẵn có cho WFO, không mở study.

Trước khi chạy, ghi dự đoán và quy tắc số học độc lập trong plan từng
attempt. Đếm riêng ca có oracle, đối chứng, guard, chỉ quan sát và lỗi
fixture, không đếm hai lần. Mỗi ID bàn giao qua CHANNEL theo mẫu đang
dùng, dẫn manifest và report. Ghi rõ verdict của attempt và kết luận
toàn ID nếu khác. Ghi kết luận kỹ thuật theo từng profile trong report
trước khi niêm. Chỉ xác nhận đạt điều đã kiểm. Gặp thiếu route, thiếu
oracle bắt buộc hoặc chưa kiểm restore theo yêu cầu thì giữ PARTIAL.
Nếu có sai hợp đồng ghi FINDING, đưa replay nhỏ nhất, mức lệch, owner,
đề nghị sửa và phép kiểm sau sửa. Không loại ca đỏ để lấy màu xanh.
Giữ nguyên các attempt kể cả FIXTURE, đính chính ngoài receipt. Đối
chiếu lại manifest sau khi gửi, báo ngay sai lệch nếu có.

Mỗi bốn ID gửi REVIEW gồm dải, số đo, phần còn nợ và kết quả người
đọc chéo. Không chờ REVIEW để soạn dải kế. Chốt FINAL cho đủ 200 ID
cùng mức phủ từng route, không cộng lặp giữa các attempt. Khi có
FIXED_LOCAL đúng pin, chạy cả ca đỏ lẫn ca đối chứng và kiểm hồi quy
chịu ảnh hưởng. Codex giữ quyền nghiệm thu tích hợp và commit.

## Trọng tâm sau khi nhận lại phiên

Chốt các lượt dở trước khi nhận dải mới. Dùng D/four_digit theo
[hướng dẫn CL1000+](QUANTBT_CLAUDE_EXECUTION_CL964_CL1155_VI.md#đổi-launcher-đúng-ở-cl1000)
từ W, giữ hash launcher f49727f4, roles d284d88a và seal 9fb3450e.
Kiểm trước và sau khi niêm. Giữ cùng ID khi đổi attempt. Đặt helper
đã được test khác ghim ở đường dẫn ổn định và ghi rõ phụ thuộc.
Nếu hết hạn mức, khi quay lại đọc CHANNEL, so manifest và JUnit hai
vai với plan gốc rồi chỉ chạy phần thiếu. Tách số ID khỏi số attempt.

## Hàng dự phòng tiếp nối · Phiếu 2/5

[Điều phối CL2604–3603](implement.md#cl2604-cl3603). Ghi ACK hash một
lần cho từng phiếu hoặc cả bộ. Nhóm giữ dải thứ k đi tiếp dải thứ k ở
phiếu sau khi đã bàn giao dải mình, kể cả khi nhóm khác chưa xong.
Mỗi dải 25 ID, đọc chéo theo 4 ID và cả ID cuối. Không mở thêm nhóm,
slot hay worker cho phiếu mới. Giữ trần chung cả các phiếu đang chạy. Nếu nhóm hết việc, nhận dải chưa có người giữ qua
CHANNEL, hoặc kiểm lại các ca thiếu bằng chứng. Ghi START trước khi làm.
Tiếp theo [CL3004–3203](QUANTBT_CLAUDE_EXECUTION_CL3004_CL3203_VI.md).

Báo tiến độ mỗi giờ hoạt động và tại 10h sáng 24/12/2026 giờ Việt Nam
(03:00 UTC), hoặc ngay khi phiên trở lại nếu bị ngắt. Đếm ID duy nhất,
ca đỏ thật, fixture, PARTIAL, số đang xếp và ETA riêng. Đây là mốc
kiểm tiến độ. Tiếp tục hoàn thành phần đã giao sau mốc nếu cần.
Khi hết quota, lưu dải đang giữ, attempt, receipt và điểm kế tiếp nếu
phiên cho phép. Khi trở lại, kiểm khóa ID, queue5, manifest hai vai và
CHANNEL trước khi nối tiếp. Tận dụng hàng đã soạn. Không bật tiến trình
mới để thay worker đang chạy, không thay quota, không gửi lại lượt đã niêm.
Nếu xong sớm, kiểm lại phản ví dụ nhỏ nhất, các guard, biến thể sát biên
và khoảng trống thực thuộc các ID đã giao. Hết việc hợp lệ thì chốt FINAL.
Không lặp test chỉ để kéo dài thời gian.

Đặt giả thuyết riêng cho từng giao điểm. Trong mỗi ID giữ một đối chứng
chỉ đổi biến vừa nêu. Nếu hai điều kiện loại trừ nhau, kiểm guard thật
trên route gần nhất, ghi giới hạn và ca khả thi lân cận, không tự nhận PASS.
Không cộng observation vào số ca đã chấm. Nếu dùng OKX, Binance hoặc
Nautilus, ghi rõ policy hoặc phiên bản, sản phẩm, miền chung và sai khác.
Không biến một giả định đường giá hoặc giới hạn adapter thành luật venue.
Ở F20 so từng bảng trước khi quy lỗi cho V6. Khi restore terminal đã
drain, đọc kết quả ngay. Không gọi lại advance trên session đã kết thúc.


## Ca phân biệt bắt buộc

Chỉ tiếp nhận khi dải trước của nhóm đã có bàn giao hoặc đã ghi rõ việc
bị chặn và owner. Ưu tiên đóng phần kiểm bù cũ. Dẫn một ID gần nhất và
nêu sai lệch mà ca cũ chưa bắt được. Nếu đã có chứng cứ tương đương,
dẫn hash và chọn một tương tác khác trong cùng yêu cầu. Không tính lại.
Từng plan ghi hai giả thuyết và phép đo có thể phân biệt chúng trước khi
chạy. Ví dụ sau khi xuyên stop, cho phút kế nằm hẳn ngoài miền kích hoạt
nhưng vẫn có thể khớp lệnh đã kích hoạt. Nếu chỉ có giá khớp và hai giả
thuyết cho cùng kết quả, ghi PARTIAL. Đối chiếu CL1634, CL1636, CL1638
và đính chính trong D/corrections/CL1634_CL1638_TRIGGER.md.
Với F20, giữ cùng tổng cash khi tráo hai liên kết và kiểm từng khoản
theo lệnh ở cutoff giữa hai fill. Với F19, kiểm journal qua ba chủ phiên.
Ở F10, giữ FX hợp lệ khi chỉ thay rebate. Không nhân số lượng lỗi theo
số biến thể. Ghi một phản ví dụ tối thiểu cho mỗi cơ chế lỗi riêng.

| Dải | Owner kiểm | Phạm vi |
|---|---|---|
| CL2804–2828 | F17 | Lệnh điều kiện từ giá chưa quan sát được |
| CL2829–2853 | F17 | Dùng chung ngân sách volume BAR1M |
| CL2854–2878 | F15 | Cấp phát khi có nợ giữa nhiều alpha |
| CL2879–2903 | F10 | Mức phí theo bậc volume |
| CL2904–2928 | F18 | Đáo hạn và tiếp tục định giá |
| CL2929–2953 | F16 | Tự khớp khi còn maker bên ngoài |
| CL2954–2978 | F19 | Tái dựng trang đầu bị cắt giữa giao dịch |
| CL2979–3003 | F13 | Kết quả đóng quanh chiến lược nhiều mã |

| ID | Nhóm | Tình huống và đối chứng |
|---|---|---|
| CL2804 | F17 | Lệnh điều kiện từ giá chưa quan sát được. Kiểm trường hợp “breakout dùng high trước”. Đối chứng “dời lúc công bố qua ranh giới bar”. Cần lưu tiền tố đầu vào strategy và lệnh đầu khác biệt qua direct và prepared. |
| CL2805 | F17 | Lệnh điều kiện từ giá chưa quan sát được. Kiểm trường hợp “breakout dùng high trước”. Đối chứng “thay dữ kiện ra sau quyết định”. Cần lưu tiền tố đầu vào strategy và lệnh đầu khác biệt qua direct và prepared. |
| CL2806 | F17 | Lệnh điều kiện từ giá chưa quan sát được. Kiểm trường hợp “breakout dùng high trước”. Đối chứng “đổi lệch múi giờ vẫn cùng instant”. Cần lưu tiền tố đầu vào strategy và lệnh đầu khác biệt qua direct và prepared. |
| CL2807 | F17 | Lệnh điều kiện từ giá chưa quan sát được. Kiểm trường hợp “breakout dùng high trước”. Đối chứng “thêm bar sửa trước công bố”. Cần lưu tiền tố đầu vào strategy và lệnh đầu khác biệt qua direct và prepared. |
| CL2808 | F17 | Lệnh điều kiện từ giá chưa quan sát được. Kiểm trường hợp “breakout dùng high trước”. Đối chứng “ngừng tape ở đúng lần gửi đầu tiên”. Cần lưu tiền tố đầu vào strategy và lệnh đầu khác biệt qua direct và prepared. |
| CL2809 | F17 | Lệnh điều kiện từ giá chưa quan sát được. Kiểm trường hợp “đảo chiều dùng low trước”. Đối chứng “dời lúc công bố qua ranh giới bar”. Cần lưu tiền tố đầu vào strategy và lệnh đầu khác biệt qua direct và prepared. |
| CL2810 | F17 | Lệnh điều kiện từ giá chưa quan sát được. Kiểm trường hợp “đảo chiều dùng low trước”. Đối chứng “thay dữ kiện ra sau quyết định”. Cần lưu tiền tố đầu vào strategy và lệnh đầu khác biệt qua direct và prepared. |
| CL2811 | F17 | Lệnh điều kiện từ giá chưa quan sát được. Kiểm trường hợp “đảo chiều dùng low trước”. Đối chứng “đổi lệch múi giờ vẫn cùng instant”. Cần lưu tiền tố đầu vào strategy và lệnh đầu khác biệt qua direct và prepared. |
| CL2812 | F17 | Lệnh điều kiện từ giá chưa quan sát được. Kiểm trường hợp “đảo chiều dùng low trước”. Đối chứng “thêm bar sửa trước công bố”. Cần lưu tiền tố đầu vào strategy và lệnh đầu khác biệt qua direct và prepared. |
| CL2813 | F17 | Lệnh điều kiện từ giá chưa quan sát được. Kiểm trường hợp “đảo chiều dùng low trước”. Đối chứng “ngừng tape ở đúng lần gửi đầu tiên”. Cần lưu tiền tố đầu vào strategy và lệnh đầu khác biệt qua direct và prepared. |
| CL2814 | F17 | Lệnh điều kiện từ giá chưa quan sát được. Kiểm trường hợp “trailing từ close đã nhận”. Đối chứng “dời lúc công bố qua ranh giới bar”. Cần lưu tiền tố đầu vào strategy và lệnh đầu khác biệt qua direct và prepared. |
| CL2815 | F17 | Lệnh điều kiện từ giá chưa quan sát được. Kiểm trường hợp “trailing từ close đã nhận”. Đối chứng “thay dữ kiện ra sau quyết định”. Cần lưu tiền tố đầu vào strategy và lệnh đầu khác biệt qua direct và prepared. |
| CL2816 | F17 | Lệnh điều kiện từ giá chưa quan sát được. Kiểm trường hợp “trailing từ close đã nhận”. Đối chứng “đổi lệch múi giờ vẫn cùng instant”. Cần lưu tiền tố đầu vào strategy và lệnh đầu khác biệt qua direct và prepared. |
| CL2817 | F17 | Lệnh điều kiện từ giá chưa quan sát được. Kiểm trường hợp “trailing từ close đã nhận”. Đối chứng “thêm bar sửa trước công bố”. Cần lưu tiền tố đầu vào strategy và lệnh đầu khác biệt qua direct và prepared. |
| CL2818 | F17 | Lệnh điều kiện từ giá chưa quan sát được. Kiểm trường hợp “trailing từ close đã nhận”. Đối chứng “ngừng tape ở đúng lần gửi đầu tiên”. Cần lưu tiền tố đầu vào strategy và lệnh đầu khác biệt qua direct và prepared. |
| CL2819 | F17 | Lệnh điều kiện từ giá chưa quan sát được. Kiểm trường hợp “limit bám mid đã nhận”. Đối chứng “dời lúc công bố qua ranh giới bar”. Cần lưu tiền tố đầu vào strategy và lệnh đầu khác biệt qua direct và prepared. |
| CL2820 | F17 | Lệnh điều kiện từ giá chưa quan sát được. Kiểm trường hợp “limit bám mid đã nhận”. Đối chứng “thay dữ kiện ra sau quyết định”. Cần lưu tiền tố đầu vào strategy và lệnh đầu khác biệt qua direct và prepared. |
| CL2821 | F17 | Lệnh điều kiện từ giá chưa quan sát được. Kiểm trường hợp “limit bám mid đã nhận”. Đối chứng “đổi lệch múi giờ vẫn cùng instant”. Cần lưu tiền tố đầu vào strategy và lệnh đầu khác biệt qua direct và prepared. |
| CL2822 | F17 | Lệnh điều kiện từ giá chưa quan sát được. Kiểm trường hợp “limit bám mid đã nhận”. Đối chứng “thêm bar sửa trước công bố”. Cần lưu tiền tố đầu vào strategy và lệnh đầu khác biệt qua direct và prepared. |
| CL2823 | F17 | Lệnh điều kiện từ giá chưa quan sát được. Kiểm trường hợp “limit bám mid đã nhận”. Đối chứng “ngừng tape ở đúng lần gửi đầu tiên”. Cần lưu tiền tố đầu vào strategy và lệnh đầu khác biệt qua direct và prepared. |
| CL2824 | F17 | Lệnh điều kiện từ giá chưa quan sát được. Kiểm trường hợp “stop theo last khả dụng”. Đối chứng “dời lúc công bố qua ranh giới bar”. Cần lưu tiền tố đầu vào strategy và lệnh đầu khác biệt qua direct và prepared. |
| CL2825 | F17 | Lệnh điều kiện từ giá chưa quan sát được. Kiểm trường hợp “stop theo last khả dụng”. Đối chứng “thay dữ kiện ra sau quyết định”. Cần lưu tiền tố đầu vào strategy và lệnh đầu khác biệt qua direct và prepared. |
| CL2826 | F17 | Lệnh điều kiện từ giá chưa quan sát được. Kiểm trường hợp “stop theo last khả dụng”. Đối chứng “đổi lệch múi giờ vẫn cùng instant”. Cần lưu tiền tố đầu vào strategy và lệnh đầu khác biệt qua direct và prepared. |
| CL2827 | F17 | Lệnh điều kiện từ giá chưa quan sát được. Kiểm trường hợp “stop theo last khả dụng”. Đối chứng “thêm bar sửa trước công bố”. Cần lưu tiền tố đầu vào strategy và lệnh đầu khác biệt qua direct và prepared. |
| CL2828 | F17 | Lệnh điều kiện từ giá chưa quan sát được. Kiểm trường hợp “stop theo last khả dụng”. Đối chứng “ngừng tape ở đúng lần gửi đầu tiên”. Cần lưu tiền tố đầu vào strategy và lệnh đầu khác biệt qua direct và prepared. |
| CL2829 | F17 | Dùng chung ngân sách volume BAR1M. Kiểm trường hợp “hai LIMIT cùng phía”. Đối chứng “volume đủ cho tổng trừ một bước”. Cần ghi đơn vị, tổng lượng đã tiêu và phần được phép còn lại. |
| CL2830 | F17 | Dùng chung ngân sách volume BAR1M. Kiểm trường hợp “hai LIMIT cùng phía”. Đối chứng “volume đúng bằng tổng”. Cần ghi đơn vị, tổng lượng đã tiêu và phần được phép còn lại. |
| CL2831 | F17 | Dùng chung ngân sách volume BAR1M. Kiểm trường hợp “hai LIMIT cùng phía”. Đối chứng “chỉ thêm volume chưa công bố”. Cần ghi đơn vị, tổng lượng đã tiêu và phần được phép còn lại. |
| CL2832 | F17 | Dùng chung ngân sách volume BAR1M. Kiểm trường hợp “hai LIMIT cùng phía”. Đối chứng “chia volume thành hai cửa sổ”. Cần ghi đơn vị, tổng lượng đã tiêu và phần được phép còn lại. |
| CL2833 | F17 | Dùng chung ngân sách volume BAR1M. Kiểm trường hợp “hai LIMIT cùng phía”. Đối chứng “thay hệ số từ base sang contract tương đương”. Cần ghi đơn vị, tổng lượng đã tiêu và phần được phép còn lại. |
| CL2834 | F17 | Dùng chung ngân sách volume BAR1M. Kiểm trường hợp “TP và lệnh thoát tay”. Đối chứng “volume đủ cho tổng trừ một bước”. Cần ghi đơn vị, tổng lượng đã tiêu và phần được phép còn lại. |
| CL2835 | F17 | Dùng chung ngân sách volume BAR1M. Kiểm trường hợp “TP và lệnh thoát tay”. Đối chứng “volume đúng bằng tổng”. Cần ghi đơn vị, tổng lượng đã tiêu và phần được phép còn lại. |
| CL2836 | F17 | Dùng chung ngân sách volume BAR1M. Kiểm trường hợp “TP và lệnh thoát tay”. Đối chứng “chỉ thêm volume chưa công bố”. Cần ghi đơn vị, tổng lượng đã tiêu và phần được phép còn lại. |
| CL2837 | F17 | Dùng chung ngân sách volume BAR1M. Kiểm trường hợp “TP và lệnh thoát tay”. Đối chứng “chia volume thành hai cửa sổ”. Cần ghi đơn vị, tổng lượng đã tiêu và phần được phép còn lại. |
| CL2838 | F17 | Dùng chung ngân sách volume BAR1M. Kiểm trường hợp “TP và lệnh thoát tay”. Đối chứng “thay hệ số từ base sang contract tương đương”. Cần ghi đơn vị, tổng lượng đã tiêu và phần được phép còn lại. |
| CL2839 | F17 | Dùng chung ngân sách volume BAR1M. Kiểm trường hợp “hai stop qua cùng tick”. Đối chứng “volume đủ cho tổng trừ một bước”. Cần ghi đơn vị, tổng lượng đã tiêu và phần được phép còn lại. |
| CL2840 | F17 | Dùng chung ngân sách volume BAR1M. Kiểm trường hợp “hai stop qua cùng tick”. Đối chứng “volume đúng bằng tổng”. Cần ghi đơn vị, tổng lượng đã tiêu và phần được phép còn lại. |
| CL2841 | F17 | Dùng chung ngân sách volume BAR1M. Kiểm trường hợp “hai stop qua cùng tick”. Đối chứng “chỉ thêm volume chưa công bố”. Cần ghi đơn vị, tổng lượng đã tiêu và phần được phép còn lại. |
| CL2842 | F17 | Dùng chung ngân sách volume BAR1M. Kiểm trường hợp “hai stop qua cùng tick”. Đối chứng “chia volume thành hai cửa sổ”. Cần ghi đơn vị, tổng lượng đã tiêu và phần được phép còn lại. |
| CL2843 | F17 | Dùng chung ngân sách volume BAR1M. Kiểm trường hợp “hai stop qua cùng tick”. Đối chứng “thay hệ số từ base sang contract tương đương”. Cần ghi đơn vị, tổng lượng đã tiêu và phần được phép còn lại. |
| CL2844 | F17 | Dùng chung ngân sách volume BAR1M. Kiểm trường hợp “entry và nhồi”. Đối chứng “volume đủ cho tổng trừ một bước”. Cần ghi đơn vị, tổng lượng đã tiêu và phần được phép còn lại. |
| CL2845 | F17 | Dùng chung ngân sách volume BAR1M. Kiểm trường hợp “entry và nhồi”. Đối chứng “volume đúng bằng tổng”. Cần ghi đơn vị, tổng lượng đã tiêu và phần được phép còn lại. |
| CL2846 | F17 | Dùng chung ngân sách volume BAR1M. Kiểm trường hợp “entry và nhồi”. Đối chứng “chỉ thêm volume chưa công bố”. Cần ghi đơn vị, tổng lượng đã tiêu và phần được phép còn lại. |
| CL2847 | F17 | Dùng chung ngân sách volume BAR1M. Kiểm trường hợp “entry và nhồi”. Đối chứng “chia volume thành hai cửa sổ”. Cần ghi đơn vị, tổng lượng đã tiêu và phần được phép còn lại. |
| CL2848 | F17 | Dùng chung ngân sách volume BAR1M. Kiểm trường hợp “entry và nhồi”. Đối chứng “thay hệ số từ base sang contract tương đương”. Cần ghi đơn vị, tổng lượng đã tiêu và phần được phép còn lại. |
| CL2849 | F17 | Dùng chung ngân sách volume BAR1M. Kiểm trường hợp “entry một chủ và exit chủ khác”. Đối chứng “volume đủ cho tổng trừ một bước”. Cần ghi đơn vị, tổng lượng đã tiêu và phần được phép còn lại. |
| CL2850 | F17 | Dùng chung ngân sách volume BAR1M. Kiểm trường hợp “entry một chủ và exit chủ khác”. Đối chứng “volume đúng bằng tổng”. Cần ghi đơn vị, tổng lượng đã tiêu và phần được phép còn lại. |
| CL2851 | F17 | Dùng chung ngân sách volume BAR1M. Kiểm trường hợp “entry một chủ và exit chủ khác”. Đối chứng “chỉ thêm volume chưa công bố”. Cần ghi đơn vị, tổng lượng đã tiêu và phần được phép còn lại. |
| CL2852 | F17 | Dùng chung ngân sách volume BAR1M. Kiểm trường hợp “entry một chủ và exit chủ khác”. Đối chứng “chia volume thành hai cửa sổ”. Cần ghi đơn vị, tổng lượng đã tiêu và phần được phép còn lại. |
| CL2853 | F17 | Dùng chung ngân sách volume BAR1M. Kiểm trường hợp “entry một chủ và exit chủ khác”. Đối chứng “thay hệ số từ base sang contract tương đương”. Cần ghi đơn vị, tổng lượng đã tiêu và phần được phép còn lại. |
| CL2854 | F15 | Cấp phát khi có nợ giữa nhiều alpha. Kiểm trường hợp “một chủ có lãi chưa chốt”. Đối chứng “chuyển tiền nội bộ khi còn lệnh”. Cần so tổng chi phí, phần chưa phân bổ và sức mua cấp tài khoản. |
| CL2855 | F15 | Cấp phát khi có nợ giữa nhiều alpha. Kiểm trường hợp “một chủ có lãi chưa chốt”. Đối chứng “khóa số dư đúng bằng nợ”. Cần so tổng chi phí, phần chưa phân bổ và sức mua cấp tài khoản. |
| CL2856 | F15 | Cấp phát khi có nợ giữa nhiều alpha. Kiểm trường hợp “một chủ có lãi chưa chốt”. Đối chứng “giảm một bước collateral”. Cần so tổng chi phí, phần chưa phân bổ và sức mua cấp tài khoản. |
| CL2857 | F15 | Cấp phát khi có nợ giữa nhiều alpha. Kiểm trường hợp “một chủ có lãi chưa chốt”. Đối chứng “nhận credit muộn”. Cần so tổng chi phí, phần chưa phân bổ và sức mua cấp tài khoản. |
| CL2858 | F15 | Cấp phát khi có nợ giữa nhiều alpha. Kiểm trường hợp “một chủ có lãi chưa chốt”. Đối chứng “đóng riêng chủ khác”. Cần so tổng chi phí, phần chưa phân bổ và sức mua cấp tài khoản. |
| CL2859 | F15 | Cấp phát khi có nợ giữa nhiều alpha. Kiểm trường hợp “một chủ lỗ chưa chốt”. Đối chứng “chuyển tiền nội bộ khi còn lệnh”. Cần so tổng chi phí, phần chưa phân bổ và sức mua cấp tài khoản. |
| CL2860 | F15 | Cấp phát khi có nợ giữa nhiều alpha. Kiểm trường hợp “một chủ lỗ chưa chốt”. Đối chứng “khóa số dư đúng bằng nợ”. Cần so tổng chi phí, phần chưa phân bổ và sức mua cấp tài khoản. |
| CL2861 | F15 | Cấp phát khi có nợ giữa nhiều alpha. Kiểm trường hợp “một chủ lỗ chưa chốt”. Đối chứng “giảm một bước collateral”. Cần so tổng chi phí, phần chưa phân bổ và sức mua cấp tài khoản. |
| CL2862 | F15 | Cấp phát khi có nợ giữa nhiều alpha. Kiểm trường hợp “một chủ lỗ chưa chốt”. Đối chứng “nhận credit muộn”. Cần so tổng chi phí, phần chưa phân bổ và sức mua cấp tài khoản. |
| CL2863 | F15 | Cấp phát khi có nợ giữa nhiều alpha. Kiểm trường hợp “một chủ lỗ chưa chốt”. Đối chứng “đóng riêng chủ khác”. Cần so tổng chi phí, phần chưa phân bổ và sức mua cấp tài khoản. |
| CL2864 | F15 | Cấp phát khi có nợ giữa nhiều alpha. Kiểm trường hợp “một chủ đã trả nợ gốc”. Đối chứng “chuyển tiền nội bộ khi còn lệnh”. Cần so tổng chi phí, phần chưa phân bổ và sức mua cấp tài khoản. |
| CL2865 | F15 | Cấp phát khi có nợ giữa nhiều alpha. Kiểm trường hợp “một chủ đã trả nợ gốc”. Đối chứng “khóa số dư đúng bằng nợ”. Cần so tổng chi phí, phần chưa phân bổ và sức mua cấp tài khoản. |
| CL2866 | F15 | Cấp phát khi có nợ giữa nhiều alpha. Kiểm trường hợp “một chủ đã trả nợ gốc”. Đối chứng “giảm một bước collateral”. Cần so tổng chi phí, phần chưa phân bổ và sức mua cấp tài khoản. |
| CL2867 | F15 | Cấp phát khi có nợ giữa nhiều alpha. Kiểm trường hợp “một chủ đã trả nợ gốc”. Đối chứng “nhận credit muộn”. Cần so tổng chi phí, phần chưa phân bổ và sức mua cấp tài khoản. |
| CL2868 | F15 | Cấp phát khi có nợ giữa nhiều alpha. Kiểm trường hợp “một chủ đã trả nợ gốc”. Đối chứng “đóng riêng chủ khác”. Cần so tổng chi phí, phần chưa phân bổ và sức mua cấp tài khoản. |
| CL2869 | F15 | Cấp phát khi có nợ giữa nhiều alpha. Kiểm trường hợp “một chủ có lãi vay chưa trả”. Đối chứng “chuyển tiền nội bộ khi còn lệnh”. Cần so tổng chi phí, phần chưa phân bổ và sức mua cấp tài khoản. |
| CL2870 | F15 | Cấp phát khi có nợ giữa nhiều alpha. Kiểm trường hợp “một chủ có lãi vay chưa trả”. Đối chứng “khóa số dư đúng bằng nợ”. Cần so tổng chi phí, phần chưa phân bổ và sức mua cấp tài khoản. |
| CL2871 | F15 | Cấp phát khi có nợ giữa nhiều alpha. Kiểm trường hợp “một chủ có lãi vay chưa trả”. Đối chứng “giảm một bước collateral”. Cần so tổng chi phí, phần chưa phân bổ và sức mua cấp tài khoản. |
| CL2872 | F15 | Cấp phát khi có nợ giữa nhiều alpha. Kiểm trường hợp “một chủ có lãi vay chưa trả”. Đối chứng “nhận credit muộn”. Cần so tổng chi phí, phần chưa phân bổ và sức mua cấp tài khoản. |
| CL2873 | F15 | Cấp phát khi có nợ giữa nhiều alpha. Kiểm trường hợp “một chủ có lãi vay chưa trả”. Đối chứng “đóng riêng chủ khác”. Cần so tổng chi phí, phần chưa phân bổ và sức mua cấp tài khoản. |
| CL2874 | F15 | Cấp phát khi có nợ giữa nhiều alpha. Kiểm trường hợp “một chủ bị phạt thanh lý”. Đối chứng “chuyển tiền nội bộ khi còn lệnh”. Cần so tổng chi phí, phần chưa phân bổ và sức mua cấp tài khoản. |
| CL2875 | F15 | Cấp phát khi có nợ giữa nhiều alpha. Kiểm trường hợp “một chủ bị phạt thanh lý”. Đối chứng “khóa số dư đúng bằng nợ”. Cần so tổng chi phí, phần chưa phân bổ và sức mua cấp tài khoản. |
| CL2876 | F15 | Cấp phát khi có nợ giữa nhiều alpha. Kiểm trường hợp “một chủ bị phạt thanh lý”. Đối chứng “giảm một bước collateral”. Cần so tổng chi phí, phần chưa phân bổ và sức mua cấp tài khoản. |
| CL2877 | F15 | Cấp phát khi có nợ giữa nhiều alpha. Kiểm trường hợp “một chủ bị phạt thanh lý”. Đối chứng “nhận credit muộn”. Cần so tổng chi phí, phần chưa phân bổ và sức mua cấp tài khoản. |
| CL2878 | F15 | Cấp phát khi có nợ giữa nhiều alpha. Kiểm trường hợp “một chủ bị phạt thanh lý”. Đối chứng “đóng riêng chủ khác”. Cần so tổng chi phí, phần chưa phân bổ và sức mua cấp tài khoản. |
| CL2879 | F10 | Mức phí theo bậc volume. Kiểm trường hợp “volume dưới ngưỡng một bước”. Đối chứng “phí maker nhỏ”. Cần đối chiếu cơ sở phí thực dùng, tách cấu hình cố định khỏi policy động. |
| CL2880 | F10 | Mức phí theo bậc volume. Kiểm trường hợp “volume dưới ngưỡng một bước”. Đối chứng “rebate maker”. Cần đối chiếu cơ sở phí thực dùng, tách cấu hình cố định khỏi policy động. |
| CL2881 | F10 | Mức phí theo bậc volume. Kiểm trường hợp “volume dưới ngưỡng một bước”. Đối chứng “phí taker”. Cần đối chiếu cơ sở phí thực dùng, tách cấu hình cố định khỏi policy động. |
| CL2882 | F10 | Mức phí theo bậc volume. Kiểm trường hợp “volume dưới ngưỡng một bước”. Đối chứng “maker và taker trong một lệnh”. Cần đối chiếu cơ sở phí thực dùng, tách cấu hình cố định khỏi policy động. |
| CL2883 | F10 | Mức phí theo bậc volume. Kiểm trường hợp “volume dưới ngưỡng một bước”. Đối chứng “đổi ngày giữa hai lần fill”. Cần đối chiếu cơ sở phí thực dùng, tách cấu hình cố định khỏi policy động. |
| CL2884 | F10 | Mức phí theo bậc volume. Kiểm trường hợp “volume đúng ngưỡng”. Đối chứng “phí maker nhỏ”. Cần đối chiếu cơ sở phí thực dùng, tách cấu hình cố định khỏi policy động. |
| CL2885 | F10 | Mức phí theo bậc volume. Kiểm trường hợp “volume đúng ngưỡng”. Đối chứng “rebate maker”. Cần đối chiếu cơ sở phí thực dùng, tách cấu hình cố định khỏi policy động. |
| CL2886 | F10 | Mức phí theo bậc volume. Kiểm trường hợp “volume đúng ngưỡng”. Đối chứng “phí taker”. Cần đối chiếu cơ sở phí thực dùng, tách cấu hình cố định khỏi policy động. |
| CL2887 | F10 | Mức phí theo bậc volume. Kiểm trường hợp “volume đúng ngưỡng”. Đối chứng “maker và taker trong một lệnh”. Cần đối chiếu cơ sở phí thực dùng, tách cấu hình cố định khỏi policy động. |
| CL2888 | F10 | Mức phí theo bậc volume. Kiểm trường hợp “volume đúng ngưỡng”. Đối chứng “đổi ngày giữa hai lần fill”. Cần đối chiếu cơ sở phí thực dùng, tách cấu hình cố định khỏi policy động. |
| CL2889 | F10 | Mức phí theo bậc volume. Kiểm trường hợp “volume vừa trên ngưỡng”. Đối chứng “phí maker nhỏ”. Cần đối chiếu cơ sở phí thực dùng, tách cấu hình cố định khỏi policy động. |
| CL2890 | F10 | Mức phí theo bậc volume. Kiểm trường hợp “volume vừa trên ngưỡng”. Đối chứng “rebate maker”. Cần đối chiếu cơ sở phí thực dùng, tách cấu hình cố định khỏi policy động. |
| CL2891 | F10 | Mức phí theo bậc volume. Kiểm trường hợp “volume vừa trên ngưỡng”. Đối chứng “phí taker”. Cần đối chiếu cơ sở phí thực dùng, tách cấu hình cố định khỏi policy động. |
| CL2892 | F10 | Mức phí theo bậc volume. Kiểm trường hợp “volume vừa trên ngưỡng”. Đối chứng “maker và taker trong một lệnh”. Cần đối chiếu cơ sở phí thực dùng, tách cấu hình cố định khỏi policy động. |
| CL2893 | F10 | Mức phí theo bậc volume. Kiểm trường hợp “volume vừa trên ngưỡng”. Đối chứng “đổi ngày giữa hai lần fill”. Cần đối chiếu cơ sở phí thực dùng, tách cấu hình cố định khỏi policy động. |
| CL2894 | F10 | Mức phí theo bậc volume. Kiểm trường hợp “hủy giao dịch đã tính volume”. Đối chứng “phí maker nhỏ”. Cần đối chiếu cơ sở phí thực dùng, tách cấu hình cố định khỏi policy động. |
| CL2895 | F10 | Mức phí theo bậc volume. Kiểm trường hợp “hủy giao dịch đã tính volume”. Đối chứng “rebate maker”. Cần đối chiếu cơ sở phí thực dùng, tách cấu hình cố định khỏi policy động. |
| CL2896 | F10 | Mức phí theo bậc volume. Kiểm trường hợp “hủy giao dịch đã tính volume”. Đối chứng “phí taker”. Cần đối chiếu cơ sở phí thực dùng, tách cấu hình cố định khỏi policy động. |
| CL2897 | F10 | Mức phí theo bậc volume. Kiểm trường hợp “hủy giao dịch đã tính volume”. Đối chứng “maker và taker trong một lệnh”. Cần đối chiếu cơ sở phí thực dùng, tách cấu hình cố định khỏi policy động. |
| CL2898 | F10 | Mức phí theo bậc volume. Kiểm trường hợp “hủy giao dịch đã tính volume”. Đối chứng “đổi ngày giữa hai lần fill”. Cần đối chiếu cơ sở phí thực dùng, tách cấu hình cố định khỏi policy động. |
| CL2899 | F10 | Mức phí theo bậc volume. Kiểm trường hợp “sửa notional của fill cũ”. Đối chứng “phí maker nhỏ”. Cần đối chiếu cơ sở phí thực dùng, tách cấu hình cố định khỏi policy động. |
| CL2900 | F10 | Mức phí theo bậc volume. Kiểm trường hợp “sửa notional của fill cũ”. Đối chứng “rebate maker”. Cần đối chiếu cơ sở phí thực dùng, tách cấu hình cố định khỏi policy động. |
| CL2901 | F10 | Mức phí theo bậc volume. Kiểm trường hợp “sửa notional của fill cũ”. Đối chứng “phí taker”. Cần đối chiếu cơ sở phí thực dùng, tách cấu hình cố định khỏi policy động. |
| CL2902 | F10 | Mức phí theo bậc volume. Kiểm trường hợp “sửa notional của fill cũ”. Đối chứng “maker và taker trong một lệnh”. Cần đối chiếu cơ sở phí thực dùng, tách cấu hình cố định khỏi policy động. |
| CL2903 | F10 | Mức phí theo bậc volume. Kiểm trường hợp “sửa notional của fill cũ”. Đối chứng “đổi ngày giữa hai lần fill”. Cần đối chiếu cơ sở phí thực dùng, tách cấu hình cố định khỏi policy động. |
| CL2904 | F18 | Đáo hạn và tiếp tục định giá. Kiểm trường hợp “đang long”. Đối chứng “giá settlement đến sau hạn”. Cần tính nghĩa vụ đã thanh toán, quyền fill và lãi chưa ghi sổ. |
| CL2905 | F18 | Đáo hạn và tiếp tục định giá. Kiểm trường hợp “đang long”. Đối chứng “trùng thời điểm roll”. Cần tính nghĩa vụ đã thanh toán, quyền fill và lãi chưa ghi sổ. |
| CL2906 | F18 | Đáo hạn và tiếp tục định giá. Kiểm trường hợp “đang long”. Đối chứng “thay settlement bằng bản sửa”. Cần tính nghĩa vụ đã thanh toán, quyền fill và lãi chưa ghi sổ. |
| CL2907 | F18 | Đáo hạn và tiếp tục định giá. Kiểm trường hợp “đang long”. Đối chứng “không nhận settlement đến cuối session”. Cần tính nghĩa vụ đã thanh toán, quyền fill và lãi chưa ghi sổ. |
| CL2908 | F18 | Đáo hạn và tiếp tục định giá. Kiểm trường hợp “đang long”. Đối chứng “ghi lại sự kiện sau khi restore”. Cần tính nghĩa vụ đã thanh toán, quyền fill và lãi chưa ghi sổ. |
| CL2909 | F18 | Đáo hạn và tiếp tục định giá. Kiểm trường hợp “đang short”. Đối chứng “giá settlement đến sau hạn”. Cần tính nghĩa vụ đã thanh toán, quyền fill và lãi chưa ghi sổ. |
| CL2910 | F18 | Đáo hạn và tiếp tục định giá. Kiểm trường hợp “đang short”. Đối chứng “trùng thời điểm roll”. Cần tính nghĩa vụ đã thanh toán, quyền fill và lãi chưa ghi sổ. |
| CL2911 | F18 | Đáo hạn và tiếp tục định giá. Kiểm trường hợp “đang short”. Đối chứng “thay settlement bằng bản sửa”. Cần tính nghĩa vụ đã thanh toán, quyền fill và lãi chưa ghi sổ. |
| CL2912 | F18 | Đáo hạn và tiếp tục định giá. Kiểm trường hợp “đang short”. Đối chứng “không nhận settlement đến cuối session”. Cần tính nghĩa vụ đã thanh toán, quyền fill và lãi chưa ghi sổ. |
| CL2913 | F18 | Đáo hạn và tiếp tục định giá. Kiểm trường hợp “đang short”. Đối chứng “ghi lại sự kiện sau khi restore”. Cần tính nghĩa vụ đã thanh toán, quyền fill và lãi chưa ghi sổ. |
| CL2914 | F18 | Đáo hạn và tiếp tục định giá. Kiểm trường hợp “còn hai phía”. Đối chứng “giá settlement đến sau hạn”. Cần tính nghĩa vụ đã thanh toán, quyền fill và lãi chưa ghi sổ. |
| CL2915 | F18 | Đáo hạn và tiếp tục định giá. Kiểm trường hợp “còn hai phía”. Đối chứng “trùng thời điểm roll”. Cần tính nghĩa vụ đã thanh toán, quyền fill và lãi chưa ghi sổ. |
| CL2916 | F18 | Đáo hạn và tiếp tục định giá. Kiểm trường hợp “còn hai phía”. Đối chứng “thay settlement bằng bản sửa”. Cần tính nghĩa vụ đã thanh toán, quyền fill và lãi chưa ghi sổ. |
| CL2917 | F18 | Đáo hạn và tiếp tục định giá. Kiểm trường hợp “còn hai phía”. Đối chứng “không nhận settlement đến cuối session”. Cần tính nghĩa vụ đã thanh toán, quyền fill và lãi chưa ghi sổ. |
| CL2918 | F18 | Đáo hạn và tiếp tục định giá. Kiểm trường hợp “còn hai phía”. Đối chứng “ghi lại sự kiện sau khi restore”. Cần tính nghĩa vụ đã thanh toán, quyền fill và lãi chưa ghi sổ. |
| CL2919 | F18 | Đáo hạn và tiếp tục định giá. Kiểm trường hợp “đã flat nhưng có order”. Đối chứng “giá settlement đến sau hạn”. Cần tính nghĩa vụ đã thanh toán, quyền fill và lãi chưa ghi sổ. |
| CL2920 | F18 | Đáo hạn và tiếp tục định giá. Kiểm trường hợp “đã flat nhưng có order”. Đối chứng “trùng thời điểm roll”. Cần tính nghĩa vụ đã thanh toán, quyền fill và lãi chưa ghi sổ. |
| CL2921 | F18 | Đáo hạn và tiếp tục định giá. Kiểm trường hợp “đã flat nhưng có order”. Đối chứng “thay settlement bằng bản sửa”. Cần tính nghĩa vụ đã thanh toán, quyền fill và lãi chưa ghi sổ. |
| CL2922 | F18 | Đáo hạn và tiếp tục định giá. Kiểm trường hợp “đã flat nhưng có order”. Đối chứng “không nhận settlement đến cuối session”. Cần tính nghĩa vụ đã thanh toán, quyền fill và lãi chưa ghi sổ. |
| CL2923 | F18 | Đáo hạn và tiếp tục định giá. Kiểm trường hợp “đã flat nhưng có order”. Đối chứng “ghi lại sự kiện sau khi restore”. Cần tính nghĩa vụ đã thanh toán, quyền fill và lãi chưa ghi sổ. |
| CL2924 | F18 | Đáo hạn và tiếp tục định giá. Kiểm trường hợp “đã flat còn funding”. Đối chứng “giá settlement đến sau hạn”. Cần tính nghĩa vụ đã thanh toán, quyền fill và lãi chưa ghi sổ. |
| CL2925 | F18 | Đáo hạn và tiếp tục định giá. Kiểm trường hợp “đã flat còn funding”. Đối chứng “trùng thời điểm roll”. Cần tính nghĩa vụ đã thanh toán, quyền fill và lãi chưa ghi sổ. |
| CL2926 | F18 | Đáo hạn và tiếp tục định giá. Kiểm trường hợp “đã flat còn funding”. Đối chứng “thay settlement bằng bản sửa”. Cần tính nghĩa vụ đã thanh toán, quyền fill và lãi chưa ghi sổ. |
| CL2927 | F18 | Đáo hạn và tiếp tục định giá. Kiểm trường hợp “đã flat còn funding”. Đối chứng “không nhận settlement đến cuối session”. Cần tính nghĩa vụ đã thanh toán, quyền fill và lãi chưa ghi sổ. |
| CL2928 | F18 | Đáo hạn và tiếp tục định giá. Kiểm trường hợp “đã flat còn funding”. Đối chứng “ghi lại sự kiện sau khi restore”. Cần tính nghĩa vụ đã thanh toán, quyền fill và lãi chưa ghi sổ. |
| CL2929 | F16 | Tự khớp khi còn maker bên ngoài. Kiểm trường hợp “maker ngoài đứng đầu”. Đối chứng “taker có FOK”. Cần tách lượng bị ngăn tự khớp, lượng giao dịch và event hủy. |
| CL2930 | F16 | Tự khớp khi còn maker bên ngoài. Kiểm trường hợp “maker ngoài đứng đầu”. Đối chứng “taker có IOC”. Cần tách lượng bị ngăn tự khớp, lượng giao dịch và event hủy. |
| CL2931 | F16 | Tự khớp khi còn maker bên ngoài. Kiểm trường hợp “maker ngoài đứng đầu”. Đối chứng “taker dùng LIMIT GTC”. Cần tách lượng bị ngăn tự khớp, lượng giao dịch và event hủy. |
| CL2932 | F16 | Tự khớp khi còn maker bên ngoài. Kiểm trường hợp “maker ngoài đứng đầu”. Đối chứng “taker đã khớp một tầng khác”. Cần tách lượng bị ngăn tự khớp, lượng giao dịch và event hủy. |
| CL2933 | F16 | Tự khớp khi còn maker bên ngoài. Kiểm trường hợp “maker ngoài đứng đầu”. Đối chứng “taker gửi lại sau cancel”. Cần tách lượng bị ngăn tự khớp, lượng giao dịch và event hủy. |
| CL2934 | F16 | Tự khớp khi còn maker bên ngoài. Kiểm trường hợp “maker ngoài đứng cuối”. Đối chứng “taker có FOK”. Cần tách lượng bị ngăn tự khớp, lượng giao dịch và event hủy. |
| CL2935 | F16 | Tự khớp khi còn maker bên ngoài. Kiểm trường hợp “maker ngoài đứng cuối”. Đối chứng “taker có IOC”. Cần tách lượng bị ngăn tự khớp, lượng giao dịch và event hủy. |
| CL2936 | F16 | Tự khớp khi còn maker bên ngoài. Kiểm trường hợp “maker ngoài đứng cuối”. Đối chứng “taker dùng LIMIT GTC”. Cần tách lượng bị ngăn tự khớp, lượng giao dịch và event hủy. |
| CL2937 | F16 | Tự khớp khi còn maker bên ngoài. Kiểm trường hợp “maker ngoài đứng cuối”. Đối chứng “taker đã khớp một tầng khác”. Cần tách lượng bị ngăn tự khớp, lượng giao dịch và event hủy. |
| CL2938 | F16 | Tự khớp khi còn maker bên ngoài. Kiểm trường hợp “maker ngoài đứng cuối”. Đối chứng “taker gửi lại sau cancel”. Cần tách lượng bị ngăn tự khớp, lượng giao dịch và event hủy. |
| CL2939 | F16 | Tự khớp khi còn maker bên ngoài. Kiểm trường hợp “hai maker ngoài kẹp giữa lệnh mình”. Đối chứng “taker có FOK”. Cần tách lượng bị ngăn tự khớp, lượng giao dịch và event hủy. |
| CL2940 | F16 | Tự khớp khi còn maker bên ngoài. Kiểm trường hợp “hai maker ngoài kẹp giữa lệnh mình”. Đối chứng “taker có IOC”. Cần tách lượng bị ngăn tự khớp, lượng giao dịch và event hủy. |
| CL2941 | F16 | Tự khớp khi còn maker bên ngoài. Kiểm trường hợp “hai maker ngoài kẹp giữa lệnh mình”. Đối chứng “taker dùng LIMIT GTC”. Cần tách lượng bị ngăn tự khớp, lượng giao dịch và event hủy. |
| CL2942 | F16 | Tự khớp khi còn maker bên ngoài. Kiểm trường hợp “hai maker ngoài kẹp giữa lệnh mình”. Đối chứng “taker đã khớp một tầng khác”. Cần tách lượng bị ngăn tự khớp, lượng giao dịch và event hủy. |
| CL2943 | F16 | Tự khớp khi còn maker bên ngoài. Kiểm trường hợp “hai maker ngoài kẹp giữa lệnh mình”. Đối chứng “taker gửi lại sau cancel”. Cần tách lượng bị ngăn tự khớp, lượng giao dịch và event hủy. |
| CL2944 | F16 | Tự khớp khi còn maker bên ngoài. Kiểm trường hợp “mã khác cùng owner”. Đối chứng “taker có FOK”. Cần tách lượng bị ngăn tự khớp, lượng giao dịch và event hủy. |
| CL2945 | F16 | Tự khớp khi còn maker bên ngoài. Kiểm trường hợp “mã khác cùng owner”. Đối chứng “taker có IOC”. Cần tách lượng bị ngăn tự khớp, lượng giao dịch và event hủy. |
| CL2946 | F16 | Tự khớp khi còn maker bên ngoài. Kiểm trường hợp “mã khác cùng owner”. Đối chứng “taker dùng LIMIT GTC”. Cần tách lượng bị ngăn tự khớp, lượng giao dịch và event hủy. |
| CL2947 | F16 | Tự khớp khi còn maker bên ngoài. Kiểm trường hợp “mã khác cùng owner”. Đối chứng “taker đã khớp một tầng khác”. Cần tách lượng bị ngăn tự khớp, lượng giao dịch và event hủy. |
| CL2948 | F16 | Tự khớp khi còn maker bên ngoài. Kiểm trường hợp “mã khác cùng owner”. Đối chứng “taker gửi lại sau cancel”. Cần tách lượng bị ngăn tự khớp, lượng giao dịch và event hủy. |
| CL2949 | F16 | Tự khớp khi còn maker bên ngoài. Kiểm trường hợp “hai owner chung nhóm STP”. Đối chứng “taker có FOK”. Cần tách lượng bị ngăn tự khớp, lượng giao dịch và event hủy. |
| CL2950 | F16 | Tự khớp khi còn maker bên ngoài. Kiểm trường hợp “hai owner chung nhóm STP”. Đối chứng “taker có IOC”. Cần tách lượng bị ngăn tự khớp, lượng giao dịch và event hủy. |
| CL2951 | F16 | Tự khớp khi còn maker bên ngoài. Kiểm trường hợp “hai owner chung nhóm STP”. Đối chứng “taker dùng LIMIT GTC”. Cần tách lượng bị ngăn tự khớp, lượng giao dịch và event hủy. |
| CL2952 | F16 | Tự khớp khi còn maker bên ngoài. Kiểm trường hợp “hai owner chung nhóm STP”. Đối chứng “taker đã khớp một tầng khác”. Cần tách lượng bị ngăn tự khớp, lượng giao dịch và event hủy. |
| CL2953 | F16 | Tự khớp khi còn maker bên ngoài. Kiểm trường hợp “hai owner chung nhóm STP”. Đối chứng “taker gửi lại sau cancel”. Cần tách lượng bị ngăn tự khớp, lượng giao dịch và event hủy. |
| CL2954 | F19 | Tái dựng trang đầu bị cắt giữa giao dịch. Kiểm trường hợp “hàng fill trước hàng phí”. Đối chứng “nhận thiếu trang cuối”. Cần đo trạng thái khả dụng và kiểm không tiêu ID khi bị từ chối. |
| CL2955 | F19 | Tái dựng trang đầu bị cắt giữa giao dịch. Kiểm trường hợp “hàng fill trước hàng phí”. Đối chứng “nhân đôi dòng biên”. Cần đo trạng thái khả dụng và kiểm không tiêu ID khi bị từ chối. |
| CL2956 | F19 | Tái dựng trang đầu bị cắt giữa giao dịch. Kiểm trường hợp “hàng fill trước hàng phí”. Đối chứng “đổi vai trò producer và reader”. Cần đo trạng thái khả dụng và kiểm không tiêu ID khi bị từ chối. |
| CL2957 | F19 | Tái dựng trang đầu bị cắt giữa giao dịch. Kiểm trường hợp “hàng fill trước hàng phí”. Đối chứng “đưa trang đúng sau lần nhập lỗi”. Cần đo trạng thái khả dụng và kiểm không tiêu ID khi bị từ chối. |
| CL2958 | F19 | Tái dựng trang đầu bị cắt giữa giao dịch. Kiểm trường hợp “hàng fill trước hàng phí”. Đối chứng “đọc lại trước giờ nhận đủ”. Cần đo trạng thái khả dụng và kiểm không tiêu ID khi bị từ chối. |
| CL2959 | F19 | Tái dựng trang đầu bị cắt giữa giao dịch. Kiểm trường hợp “position trước cash”. Đối chứng “nhận thiếu trang cuối”. Cần đo trạng thái khả dụng và kiểm không tiêu ID khi bị từ chối. |
| CL2960 | F19 | Tái dựng trang đầu bị cắt giữa giao dịch. Kiểm trường hợp “position trước cash”. Đối chứng “nhân đôi dòng biên”. Cần đo trạng thái khả dụng và kiểm không tiêu ID khi bị từ chối. |
| CL2961 | F19 | Tái dựng trang đầu bị cắt giữa giao dịch. Kiểm trường hợp “position trước cash”. Đối chứng “đổi vai trò producer và reader”. Cần đo trạng thái khả dụng và kiểm không tiêu ID khi bị từ chối. |
| CL2962 | F19 | Tái dựng trang đầu bị cắt giữa giao dịch. Kiểm trường hợp “position trước cash”. Đối chứng “đưa trang đúng sau lần nhập lỗi”. Cần đo trạng thái khả dụng và kiểm không tiêu ID khi bị từ chối. |
| CL2963 | F19 | Tái dựng trang đầu bị cắt giữa giao dịch. Kiểm trường hợp “position trước cash”. Đối chứng “đọc lại trước giờ nhận đủ”. Cần đo trạng thái khả dụng và kiểm không tiêu ID khi bị từ chối. |
| CL2964 | F19 | Tái dựng trang đầu bị cắt giữa giao dịch. Kiểm trường hợp “posting gốc trước correction”. Đối chứng “nhận thiếu trang cuối”. Cần đo trạng thái khả dụng và kiểm không tiêu ID khi bị từ chối. |
| CL2965 | F19 | Tái dựng trang đầu bị cắt giữa giao dịch. Kiểm trường hợp “posting gốc trước correction”. Đối chứng “nhân đôi dòng biên”. Cần đo trạng thái khả dụng và kiểm không tiêu ID khi bị từ chối. |
| CL2966 | F19 | Tái dựng trang đầu bị cắt giữa giao dịch. Kiểm trường hợp “posting gốc trước correction”. Đối chứng “đổi vai trò producer và reader”. Cần đo trạng thái khả dụng và kiểm không tiêu ID khi bị từ chối. |
| CL2967 | F19 | Tái dựng trang đầu bị cắt giữa giao dịch. Kiểm trường hợp “posting gốc trước correction”. Đối chứng “đưa trang đúng sau lần nhập lỗi”. Cần đo trạng thái khả dụng và kiểm không tiêu ID khi bị từ chối. |
| CL2968 | F19 | Tái dựng trang đầu bị cắt giữa giao dịch. Kiểm trường hợp “posting gốc trước correction”. Đối chứng “đọc lại trước giờ nhận đủ”. Cần đo trạng thái khả dụng và kiểm không tiêu ID khi bị từ chối. |
| CL2969 | F19 | Tái dựng trang đầu bị cắt giữa giao dịch. Kiểm trường hợp “close trước rebate”. Đối chứng “nhận thiếu trang cuối”. Cần đo trạng thái khả dụng và kiểm không tiêu ID khi bị từ chối. |
| CL2970 | F19 | Tái dựng trang đầu bị cắt giữa giao dịch. Kiểm trường hợp “close trước rebate”. Đối chứng “nhân đôi dòng biên”. Cần đo trạng thái khả dụng và kiểm không tiêu ID khi bị từ chối. |
| CL2971 | F19 | Tái dựng trang đầu bị cắt giữa giao dịch. Kiểm trường hợp “close trước rebate”. Đối chứng “đổi vai trò producer và reader”. Cần đo trạng thái khả dụng và kiểm không tiêu ID khi bị từ chối. |
| CL2972 | F19 | Tái dựng trang đầu bị cắt giữa giao dịch. Kiểm trường hợp “close trước rebate”. Đối chứng “đưa trang đúng sau lần nhập lỗi”. Cần đo trạng thái khả dụng và kiểm không tiêu ID khi bị từ chối. |
| CL2973 | F19 | Tái dựng trang đầu bị cắt giữa giao dịch. Kiểm trường hợp “close trước rebate”. Đối chứng “đọc lại trước giờ nhận đủ”. Cần đo trạng thái khả dụng và kiểm không tiêu ID khi bị từ chối. |
| CL2974 | F19 | Tái dựng trang đầu bị cắt giữa giao dịch. Kiểm trường hợp “funding trước đổi FX”. Đối chứng “nhận thiếu trang cuối”. Cần đo trạng thái khả dụng và kiểm không tiêu ID khi bị từ chối. |
| CL2975 | F19 | Tái dựng trang đầu bị cắt giữa giao dịch. Kiểm trường hợp “funding trước đổi FX”. Đối chứng “nhân đôi dòng biên”. Cần đo trạng thái khả dụng và kiểm không tiêu ID khi bị từ chối. |
| CL2976 | F19 | Tái dựng trang đầu bị cắt giữa giao dịch. Kiểm trường hợp “funding trước đổi FX”. Đối chứng “đổi vai trò producer và reader”. Cần đo trạng thái khả dụng và kiểm không tiêu ID khi bị từ chối. |
| CL2977 | F19 | Tái dựng trang đầu bị cắt giữa giao dịch. Kiểm trường hợp “funding trước đổi FX”. Đối chứng “đưa trang đúng sau lần nhập lỗi”. Cần đo trạng thái khả dụng và kiểm không tiêu ID khi bị từ chối. |
| CL2978 | F19 | Tái dựng trang đầu bị cắt giữa giao dịch. Kiểm trường hợp “funding trước đổi FX”. Đối chứng “đọc lại trước giờ nhận đủ”. Cần đo trạng thái khả dụng và kiểm không tiêu ID khi bị từ chối. |
| CL2979 | F13 | Kết quả đóng quanh chiến lược nhiều mã. Kiểm trường hợp “hai lệnh lời gộp dưới một parent”. Đối chứng “tách theo mã”. Cần tính mẫu số win rate cho từng đơn vị và kiểm cộng lại PnL. |
| CL2980 | F13 | Kết quả đóng quanh chiến lược nhiều mã. Kiểm trường hợp “hai lệnh lời gộp dưới một parent”. Đối chứng “gộp theo tài khoản”. Cần tính mẫu số win rate cho từng đơn vị và kiểm cộng lại PnL. |
| CL2981 | F13 | Kết quả đóng quanh chiến lược nhiều mã. Kiểm trường hợp “hai lệnh lời gộp dưới một parent”. Đối chứng “lọc một owner”. Cần tính mẫu số win rate cho từng đơn vị và kiểm cộng lại PnL. |
| CL2982 | F13 | Kết quả đóng quanh chiến lược nhiều mã. Kiểm trường hợp “hai lệnh lời gộp dưới một parent”. Đối chứng “đọc tại cutoff trước khoản cuối”. Cần tính mẫu số win rate cho từng đơn vị và kiểm cộng lại PnL. |
| CL2983 | F13 | Kết quả đóng quanh chiến lược nhiều mã. Kiểm trường hợp “hai lệnh lời gộp dưới một parent”. Đối chứng “đọc archive sau correction”. Cần tính mẫu số win rate cho từng đơn vị và kiểm cộng lại PnL. |
| CL2984 | F13 | Kết quả đóng quanh chiến lược nhiều mã. Kiểm trường hợp “lời và lỗ triệt tiêu”. Đối chứng “tách theo mã”. Cần tính mẫu số win rate cho từng đơn vị và kiểm cộng lại PnL. |
| CL2985 | F13 | Kết quả đóng quanh chiến lược nhiều mã. Kiểm trường hợp “lời và lỗ triệt tiêu”. Đối chứng “gộp theo tài khoản”. Cần tính mẫu số win rate cho từng đơn vị và kiểm cộng lại PnL. |
| CL2986 | F13 | Kết quả đóng quanh chiến lược nhiều mã. Kiểm trường hợp “lời và lỗ triệt tiêu”. Đối chứng “lọc một owner”. Cần tính mẫu số win rate cho từng đơn vị và kiểm cộng lại PnL. |
| CL2987 | F13 | Kết quả đóng quanh chiến lược nhiều mã. Kiểm trường hợp “lời và lỗ triệt tiêu”. Đối chứng “đọc tại cutoff trước khoản cuối”. Cần tính mẫu số win rate cho từng đơn vị và kiểm cộng lại PnL. |
| CL2988 | F13 | Kết quả đóng quanh chiến lược nhiều mã. Kiểm trường hợp “lời và lỗ triệt tiêu”. Đối chứng “đọc archive sau correction”. Cần tính mẫu số win rate cho từng đơn vị và kiểm cộng lại PnL. |
| CL2989 | F13 | Kết quả đóng quanh chiến lược nhiều mã. Kiểm trường hợp “đóng hòa sau FX”. Đối chứng “tách theo mã”. Cần tính mẫu số win rate cho từng đơn vị và kiểm cộng lại PnL. |
| CL2990 | F13 | Kết quả đóng quanh chiến lược nhiều mã. Kiểm trường hợp “đóng hòa sau FX”. Đối chứng “gộp theo tài khoản”. Cần tính mẫu số win rate cho từng đơn vị và kiểm cộng lại PnL. |
| CL2991 | F13 | Kết quả đóng quanh chiến lược nhiều mã. Kiểm trường hợp “đóng hòa sau FX”. Đối chứng “lọc một owner”. Cần tính mẫu số win rate cho từng đơn vị và kiểm cộng lại PnL. |
| CL2992 | F13 | Kết quả đóng quanh chiến lược nhiều mã. Kiểm trường hợp “đóng hòa sau FX”. Đối chứng “đọc tại cutoff trước khoản cuối”. Cần tính mẫu số win rate cho từng đơn vị và kiểm cộng lại PnL. |
| CL2993 | F13 | Kết quả đóng quanh chiến lược nhiều mã. Kiểm trường hợp “đóng hòa sau FX”. Đối chứng “đọc archive sau correction”. Cần tính mẫu số win rate cho từng đơn vị và kiểm cộng lại PnL. |
| CL2994 | F13 | Kết quả đóng quanh chiến lược nhiều mã. Kiểm trường hợp “đóng khác ngày nhận phí”. Đối chứng “tách theo mã”. Cần tính mẫu số win rate cho từng đơn vị và kiểm cộng lại PnL. |
| CL2995 | F13 | Kết quả đóng quanh chiến lược nhiều mã. Kiểm trường hợp “đóng khác ngày nhận phí”. Đối chứng “gộp theo tài khoản”. Cần tính mẫu số win rate cho từng đơn vị và kiểm cộng lại PnL. |
| CL2996 | F13 | Kết quả đóng quanh chiến lược nhiều mã. Kiểm trường hợp “đóng khác ngày nhận phí”. Đối chứng “lọc một owner”. Cần tính mẫu số win rate cho từng đơn vị và kiểm cộng lại PnL. |
| CL2997 | F13 | Kết quả đóng quanh chiến lược nhiều mã. Kiểm trường hợp “đóng khác ngày nhận phí”. Đối chứng “đọc tại cutoff trước khoản cuối”. Cần tính mẫu số win rate cho từng đơn vị và kiểm cộng lại PnL. |
| CL2998 | F13 | Kết quả đóng quanh chiến lược nhiều mã. Kiểm trường hợp “đóng khác ngày nhận phí”. Đối chứng “đọc archive sau correction”. Cần tính mẫu số win rate cho từng đơn vị và kiểm cộng lại PnL. |
| CL2999 | F13 | Kết quả đóng quanh chiến lược nhiều mã. Kiểm trường hợp “đảo một mã giữ mã kia mở”. Đối chứng “tách theo mã”. Cần tính mẫu số win rate cho từng đơn vị và kiểm cộng lại PnL. |
| CL3000 | F13 | Kết quả đóng quanh chiến lược nhiều mã. Kiểm trường hợp “đảo một mã giữ mã kia mở”. Đối chứng “gộp theo tài khoản”. Cần tính mẫu số win rate cho từng đơn vị và kiểm cộng lại PnL. |
| CL3001 | F13 | Kết quả đóng quanh chiến lược nhiều mã. Kiểm trường hợp “đảo một mã giữ mã kia mở”. Đối chứng “lọc một owner”. Cần tính mẫu số win rate cho từng đơn vị và kiểm cộng lại PnL. |
| CL3002 | F13 | Kết quả đóng quanh chiến lược nhiều mã. Kiểm trường hợp “đảo một mã giữ mã kia mở”. Đối chứng “đọc tại cutoff trước khoản cuối”. Cần tính mẫu số win rate cho từng đơn vị và kiểm cộng lại PnL. |
| CL3003 | F13 | Kết quả đóng quanh chiến lược nhiều mã. Kiểm trường hợp “đảo một mã giữ mã kia mở”. Đối chứng “đọc archive sau correction”. Cần tính mẫu số win rate cho từng đơn vị và kiểm cộng lại PnL. |
