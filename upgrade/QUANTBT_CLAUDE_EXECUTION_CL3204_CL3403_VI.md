# CL3204–3403 · Đơn vị, giới hạn số và checkpoint

Bobby giao tiếp các vòng kiểm định ngày 23/12/2026 UTC. Đọc AGENTS.md,
[kế hoạch](implement.md#cl2604-cl3603), [guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#cl2604-cl3603),
[handoff](QUANTBT_CLAUDE_EXECUTION_HANDOFF_VI.md),
[phiếu trước](QUANTBT_CLAUDE_EXECUTION_CL3004_CL3203_VI.md),
[quy trình niêm](QUANTBT_CLAUDE_EXECUTION_CL564_CL603_VI.md)
và [cleanup](../docs/BUILD_TEST_CLEANUP.md).

## Bàn giao và phạm vi

Giữ tám nhóm soạn cùng một người đọc chéo và tính tay, tính chung với
các vòng đang chạy. Giữ trần chung của phiếu trước.
Mỗi nhóm chốt dải đang giữ rồi nhận một dải bên dưới, không phải đợi
nhóm khác. Một ID một người giữ. Ghi ACK theo SHA256 và START dưới flock
trong CHANNEL theo REVIEW_OWNER. Nếu chuyển ID, ghi trước khi chạy.
Nhắc khi toàn hàng còn 100, 30 và 5 ID. Bàn giao từng ID và đối chứng nhỏ nhất ngay
khi có. Chốt FINAL_CL3204_CL3403_VI.md và WAITING khi xong nếu chưa có phiếu mới.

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

## Hàng dự phòng tiếp nối · Phiếu 4/5

[Điều phối CL2604–3603](implement.md#cl2604-cl3603). Ghi ACK hash một
lần cho từng phiếu hoặc cả bộ. Nhóm giữ dải thứ k đi tiếp dải thứ k ở
phiếu sau khi đã bàn giao dải mình, kể cả khi nhóm khác chưa xong.
Mỗi dải 25 ID, đọc chéo theo 4 ID và cả ID cuối. Không mở thêm nhóm,
slot hay worker cho phiếu mới. Giữ trần chung cả các phiếu đang chạy. Nếu nhóm hết việc, nhận dải chưa có người giữ qua
CHANNEL, hoặc kiểm lại các ca thiếu bằng chứng. Ghi START trước khi làm.
Tiếp theo [CL3404–3603](QUANTBT_CLAUDE_EXECUTION_CL3404_CL3603_VI.md).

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
| CL3204–3228 | F17 | Bảo toàn hướng limit sau đổi tick |
| CL3229–3253 | F17 | Một phút vừa là ranh nhiều interval |
| CL3254–3278 | F15 | Tách danh mục và ví theo currency |
| CL3279–3303 | F10 | Thời gian tính lãi khi vốn thay đổi |
| CL3304–3328 | F18 | Hệ số risk thay đổi theo bậc |
| CL3329–3353 | F16 | Ưu tiên queue sau khi chỉnh lệnh |
| CL3354–3378 | F19 | Lưu trữ giá trị sát miền ID |
| CL3379–3403 | F13 | Metric bị ảnh hưởng bởi bản sửa quá khứ |

| ID | Nhóm | Tình huống và đối chứng |
|---|---|---|
| CL3204 | F17 | Bảo toàn hướng limit sau đổi tick. Kiểm trường hợp “BUY giá nằm dưới midpoint”. Đối chứng “đổi tick khi đang treo”. Cần đối chiếu giá nguồn, quy tắc làm tròn và điểm chạm giả. |
| CL3205 | F17 | Bảo toàn hướng limit sau đổi tick. Kiểm trường hợp “BUY giá nằm dưới midpoint”. Đối chứng “dùng giá liền kề bằng nextafter”. Cần đối chiếu giá nguồn, quy tắc làm tròn và điểm chạm giả. |
| CL3206 | F17 | Bảo toàn hướng limit sau đổi tick. Kiểm trường hợp “BUY giá nằm dưới midpoint”. Đối chứng “nhân đồng thời mọi giá và tick với mười”. Cần đối chiếu giá nguồn, quy tắc làm tròn và điểm chạm giả. |
| CL3207 | F17 | Bảo toàn hướng limit sau đổi tick. Kiểm trường hợp “BUY giá nằm dưới midpoint”. Đối chứng “so input dạng chuỗi và số được hỗ trợ”. Cần đối chiếu giá nguồn, quy tắc làm tròn và điểm chạm giả. |
| CL3208 | F17 | Bảo toàn hướng limit sau đổi tick. Kiểm trường hợp “BUY giá nằm dưới midpoint”. Đối chứng “so bar thô với adapter chiếu tick”. Cần đối chiếu giá nguồn, quy tắc làm tròn và điểm chạm giả. |
| CL3209 | F17 | Bảo toàn hướng limit sau đổi tick. Kiểm trường hợp “SELL giá nằm trên midpoint”. Đối chứng “đổi tick khi đang treo”. Cần đối chiếu giá nguồn, quy tắc làm tròn và điểm chạm giả. |
| CL3210 | F17 | Bảo toàn hướng limit sau đổi tick. Kiểm trường hợp “SELL giá nằm trên midpoint”. Đối chứng “dùng giá liền kề bằng nextafter”. Cần đối chiếu giá nguồn, quy tắc làm tròn và điểm chạm giả. |
| CL3211 | F17 | Bảo toàn hướng limit sau đổi tick. Kiểm trường hợp “SELL giá nằm trên midpoint”. Đối chứng “nhân đồng thời mọi giá và tick với mười”. Cần đối chiếu giá nguồn, quy tắc làm tròn và điểm chạm giả. |
| CL3212 | F17 | Bảo toàn hướng limit sau đổi tick. Kiểm trường hợp “SELL giá nằm trên midpoint”. Đối chứng “so input dạng chuỗi và số được hỗ trợ”. Cần đối chiếu giá nguồn, quy tắc làm tròn và điểm chạm giả. |
| CL3213 | F17 | Bảo toàn hướng limit sau đổi tick. Kiểm trường hợp “SELL giá nằm trên midpoint”. Đối chứng “so bar thô với adapter chiếu tick”. Cần đối chiếu giá nguồn, quy tắc làm tròn và điểm chạm giả. |
| CL3214 | F17 | Bảo toàn hướng limit sau đổi tick. Kiểm trường hợp “stop BUY sát tick trên”. Đối chứng “đổi tick khi đang treo”. Cần đối chiếu giá nguồn, quy tắc làm tròn và điểm chạm giả. |
| CL3215 | F17 | Bảo toàn hướng limit sau đổi tick. Kiểm trường hợp “stop BUY sát tick trên”. Đối chứng “dùng giá liền kề bằng nextafter”. Cần đối chiếu giá nguồn, quy tắc làm tròn và điểm chạm giả. |
| CL3216 | F17 | Bảo toàn hướng limit sau đổi tick. Kiểm trường hợp “stop BUY sát tick trên”. Đối chứng “nhân đồng thời mọi giá và tick với mười”. Cần đối chiếu giá nguồn, quy tắc làm tròn và điểm chạm giả. |
| CL3217 | F17 | Bảo toàn hướng limit sau đổi tick. Kiểm trường hợp “stop BUY sát tick trên”. Đối chứng “so input dạng chuỗi và số được hỗ trợ”. Cần đối chiếu giá nguồn, quy tắc làm tròn và điểm chạm giả. |
| CL3218 | F17 | Bảo toàn hướng limit sau đổi tick. Kiểm trường hợp “stop BUY sát tick trên”. Đối chứng “so bar thô với adapter chiếu tick”. Cần đối chiếu giá nguồn, quy tắc làm tròn và điểm chạm giả. |
| CL3219 | F17 | Bảo toàn hướng limit sau đổi tick. Kiểm trường hợp “stop SELL sát tick dưới”. Đối chứng “đổi tick khi đang treo”. Cần đối chiếu giá nguồn, quy tắc làm tròn và điểm chạm giả. |
| CL3220 | F17 | Bảo toàn hướng limit sau đổi tick. Kiểm trường hợp “stop SELL sát tick dưới”. Đối chứng “dùng giá liền kề bằng nextafter”. Cần đối chiếu giá nguồn, quy tắc làm tròn và điểm chạm giả. |
| CL3221 | F17 | Bảo toàn hướng limit sau đổi tick. Kiểm trường hợp “stop SELL sát tick dưới”. Đối chứng “nhân đồng thời mọi giá và tick với mười”. Cần đối chiếu giá nguồn, quy tắc làm tròn và điểm chạm giả. |
| CL3222 | F17 | Bảo toàn hướng limit sau đổi tick. Kiểm trường hợp “stop SELL sát tick dưới”. Đối chứng “so input dạng chuỗi và số được hỗ trợ”. Cần đối chiếu giá nguồn, quy tắc làm tròn và điểm chạm giả. |
| CL3223 | F17 | Bảo toàn hướng limit sau đổi tick. Kiểm trường hợp “stop SELL sát tick dưới”. Đối chứng “so bar thô với adapter chiếu tick”. Cần đối chiếu giá nguồn, quy tắc làm tròn và điểm chạm giả. |
| CL3224 | F17 | Bảo toàn hướng limit sau đổi tick. Kiểm trường hợp “trailing có offset lẻ”. Đối chứng “đổi tick khi đang treo”. Cần đối chiếu giá nguồn, quy tắc làm tròn và điểm chạm giả. |
| CL3225 | F17 | Bảo toàn hướng limit sau đổi tick. Kiểm trường hợp “trailing có offset lẻ”. Đối chứng “dùng giá liền kề bằng nextafter”. Cần đối chiếu giá nguồn, quy tắc làm tròn và điểm chạm giả. |
| CL3226 | F17 | Bảo toàn hướng limit sau đổi tick. Kiểm trường hợp “trailing có offset lẻ”. Đối chứng “nhân đồng thời mọi giá và tick với mười”. Cần đối chiếu giá nguồn, quy tắc làm tròn và điểm chạm giả. |
| CL3227 | F17 | Bảo toàn hướng limit sau đổi tick. Kiểm trường hợp “trailing có offset lẻ”. Đối chứng “so input dạng chuỗi và số được hỗ trợ”. Cần đối chiếu giá nguồn, quy tắc làm tròn và điểm chạm giả. |
| CL3228 | F17 | Bảo toàn hướng limit sau đổi tick. Kiểm trường hợp “trailing có offset lẻ”. Đối chứng “so bar thô với adapter chiếu tick”. Cần đối chiếu giá nguồn, quy tắc làm tròn và điểm chạm giả. |
| CL3229 | F17 | Một phút vừa là ranh nhiều interval. Kiểm trường hợp “đóng 1h và 2h”. Đối chứng “phút biên chỉ có một tick”. Cần xác định quyền dùng phút biên và thứ tự callback, cấm tiêu cùng volume hai lần. |
| CL3230 | F17 | Một phút vừa là ranh nhiều interval. Kiểm trường hợp “đóng 1h và 2h”. Đối chứng “phút biên công bố muộn”. Cần xác định quyền dùng phút biên và thứ tự callback, cấm tiêu cùng volume hai lần. |
| CL3231 | F17 | Một phút vừa là ranh nhiều interval. Kiểm trường hợp “đóng 1h và 2h”. Đối chứng “hủy ngay sau khi nhận close”. Cần xác định quyền dùng phút biên và thứ tự callback, cấm tiêu cùng volume hai lần. |
| CL3232 | F17 | Một phút vừa là ranh nhiều interval. Kiểm trường hợp “đóng 1h và 2h”. Đối chứng “đặt lệnh ở bar lớn chậm hơn”. Cần xác định quyền dùng phút biên và thứ tự callback, cấm tiêu cùng volume hai lần. |
| CL3233 | F17 | Một phút vừa là ranh nhiều interval. Kiểm trường hợp “đóng 1h và 2h”. Đối chứng “đổi tín hiệu bar lớn còn chưa đóng”. Cần xác định quyền dùng phút biên và thứ tự callback, cấm tiêu cùng volume hai lần. |
| CL3234 | F17 | Một phút vừa là ranh nhiều interval. Kiểm trường hợp “đóng 4h và 6h”. Đối chứng “phút biên chỉ có một tick”. Cần xác định quyền dùng phút biên và thứ tự callback, cấm tiêu cùng volume hai lần. |
| CL3235 | F17 | Một phút vừa là ranh nhiều interval. Kiểm trường hợp “đóng 4h và 6h”. Đối chứng “phút biên công bố muộn”. Cần xác định quyền dùng phút biên và thứ tự callback, cấm tiêu cùng volume hai lần. |
| CL3236 | F17 | Một phút vừa là ranh nhiều interval. Kiểm trường hợp “đóng 4h và 6h”. Đối chứng “hủy ngay sau khi nhận close”. Cần xác định quyền dùng phút biên và thứ tự callback, cấm tiêu cùng volume hai lần. |
| CL3237 | F17 | Một phút vừa là ranh nhiều interval. Kiểm trường hợp “đóng 4h và 6h”. Đối chứng “đặt lệnh ở bar lớn chậm hơn”. Cần xác định quyền dùng phút biên và thứ tự callback, cấm tiêu cùng volume hai lần. |
| CL3238 | F17 | Một phút vừa là ranh nhiều interval. Kiểm trường hợp “đóng 4h và 6h”. Đối chứng “đổi tín hiệu bar lớn còn chưa đóng”. Cần xác định quyền dùng phút biên và thứ tự callback, cấm tiêu cùng volume hai lần. |
| CL3239 | F17 | Một phút vừa là ranh nhiều interval. Kiểm trường hợp “đổi ngày UTC”. Đối chứng “phút biên chỉ có một tick”. Cần xác định quyền dùng phút biên và thứ tự callback, cấm tiêu cùng volume hai lần. |
| CL3240 | F17 | Một phút vừa là ranh nhiều interval. Kiểm trường hợp “đổi ngày UTC”. Đối chứng “phút biên công bố muộn”. Cần xác định quyền dùng phút biên và thứ tự callback, cấm tiêu cùng volume hai lần. |
| CL3241 | F17 | Một phút vừa là ranh nhiều interval. Kiểm trường hợp “đổi ngày UTC”. Đối chứng “hủy ngay sau khi nhận close”. Cần xác định quyền dùng phút biên và thứ tự callback, cấm tiêu cùng volume hai lần. |
| CL3242 | F17 | Một phút vừa là ranh nhiều interval. Kiểm trường hợp “đổi ngày UTC”. Đối chứng “đặt lệnh ở bar lớn chậm hơn”. Cần xác định quyền dùng phút biên và thứ tự callback, cấm tiêu cùng volume hai lần. |
| CL3243 | F17 | Một phút vừa là ranh nhiều interval. Kiểm trường hợp “đổi ngày UTC”. Đối chứng “đổi tín hiệu bar lớn còn chưa đóng”. Cần xác định quyền dùng phút biên và thứ tự callback, cấm tiêu cùng volume hai lần. |
| CL3244 | F17 | Một phút vừa là ranh nhiều interval. Kiểm trường hợp “phiên rút ngắn được khai báo”. Đối chứng “phút biên chỉ có một tick”. Cần xác định quyền dùng phút biên và thứ tự callback, cấm tiêu cùng volume hai lần. |
| CL3245 | F17 | Một phút vừa là ranh nhiều interval. Kiểm trường hợp “phiên rút ngắn được khai báo”. Đối chứng “phút biên công bố muộn”. Cần xác định quyền dùng phút biên và thứ tự callback, cấm tiêu cùng volume hai lần. |
| CL3246 | F17 | Một phút vừa là ranh nhiều interval. Kiểm trường hợp “phiên rút ngắn được khai báo”. Đối chứng “hủy ngay sau khi nhận close”. Cần xác định quyền dùng phút biên và thứ tự callback, cấm tiêu cùng volume hai lần. |
| CL3247 | F17 | Một phút vừa là ranh nhiều interval. Kiểm trường hợp “phiên rút ngắn được khai báo”. Đối chứng “đặt lệnh ở bar lớn chậm hơn”. Cần xác định quyền dùng phút biên và thứ tự callback, cấm tiêu cùng volume hai lần. |
| CL3248 | F17 | Một phút vừa là ranh nhiều interval. Kiểm trường hợp “phiên rút ngắn được khai báo”. Đối chứng “đổi tín hiệu bar lớn còn chưa đóng”. Cần xác định quyền dùng phút biên và thứ tự callback, cấm tiêu cùng volume hai lần. |
| CL3249 | F17 | Một phút vừa là ranh nhiều interval. Kiểm trường hợp “phút đầu sau bảo trì”. Đối chứng “phút biên chỉ có một tick”. Cần xác định quyền dùng phút biên và thứ tự callback, cấm tiêu cùng volume hai lần. |
| CL3250 | F17 | Một phút vừa là ranh nhiều interval. Kiểm trường hợp “phút đầu sau bảo trì”. Đối chứng “phút biên công bố muộn”. Cần xác định quyền dùng phút biên và thứ tự callback, cấm tiêu cùng volume hai lần. |
| CL3251 | F17 | Một phút vừa là ranh nhiều interval. Kiểm trường hợp “phút đầu sau bảo trì”. Đối chứng “hủy ngay sau khi nhận close”. Cần xác định quyền dùng phút biên và thứ tự callback, cấm tiêu cùng volume hai lần. |
| CL3252 | F17 | Một phút vừa là ranh nhiều interval. Kiểm trường hợp “phút đầu sau bảo trì”. Đối chứng “đặt lệnh ở bar lớn chậm hơn”. Cần xác định quyền dùng phút biên và thứ tự callback, cấm tiêu cùng volume hai lần. |
| CL3253 | F17 | Một phút vừa là ranh nhiều interval. Kiểm trường hợp “phút đầu sau bảo trì”. Đối chứng “đổi tín hiệu bar lớn còn chưa đóng”. Cần xác định quyền dùng phút biên và thứ tự callback, cấm tiêu cùng volume hai lần. |
| CL3254 | F15 | Tách danh mục và ví theo currency. Kiểm trường hợp “một alpha nhận phí bằng base”. Đối chứng “FX trực tiếp và nghịch đảo tương đương”. Cần tái dựng tài sản từng ví trước quy đổi, ghi rõ khoản không định giá được. |
| CL3255 | F15 | Tách danh mục và ví theo currency. Kiểm trường hợp “một alpha nhận phí bằng base”. Đối chứng “thiếu một chân của tỷ giá chéo”. Cần tái dựng tài sản từng ví trước quy đổi, ghi rõ khoản không định giá được. |
| CL3256 | F15 | Tách danh mục và ví theo currency. Kiểm trường hợp “một alpha nhận phí bằng base”. Đối chứng “FX có hai revision cùng timestamp”. Cần tái dựng tài sản từng ví trước quy đổi, ghi rõ khoản không định giá được. |
| CL3257 | F15 | Tách danh mục và ví theo currency. Kiểm trường hợp “một alpha nhận phí bằng base”. Đối chứng “khóa tỷ giá riêng ở giờ payment”. Cần tái dựng tài sản từng ví trước quy đổi, ghi rõ khoản không định giá được. |
| CL3258 | F15 | Tách danh mục và ví theo currency. Kiểm trường hợp “một alpha nhận phí bằng base”. Đối chứng “đổi đơn vị hạch toán một ví”. Cần tái dựng tài sản từng ví trước quy đổi, ghi rõ khoản không định giá được. |
| CL3259 | F15 | Tách danh mục và ví theo currency. Kiểm trường hợp “hai alpha dùng quote khác nhau”. Đối chứng “FX trực tiếp và nghịch đảo tương đương”. Cần tái dựng tài sản từng ví trước quy đổi, ghi rõ khoản không định giá được. |
| CL3260 | F15 | Tách danh mục và ví theo currency. Kiểm trường hợp “hai alpha dùng quote khác nhau”. Đối chứng “thiếu một chân của tỷ giá chéo”. Cần tái dựng tài sản từng ví trước quy đổi, ghi rõ khoản không định giá được. |
| CL3261 | F15 | Tách danh mục và ví theo currency. Kiểm trường hợp “hai alpha dùng quote khác nhau”. Đối chứng “FX có hai revision cùng timestamp”. Cần tái dựng tài sản từng ví trước quy đổi, ghi rõ khoản không định giá được. |
| CL3262 | F15 | Tách danh mục và ví theo currency. Kiểm trường hợp “hai alpha dùng quote khác nhau”. Đối chứng “khóa tỷ giá riêng ở giờ payment”. Cần tái dựng tài sản từng ví trước quy đổi, ghi rõ khoản không định giá được. |
| CL3263 | F15 | Tách danh mục và ví theo currency. Kiểm trường hợp “hai alpha dùng quote khác nhau”. Đối chứng “đổi đơn vị hạch toán một ví”. Cần tái dựng tài sản từng ví trước quy đổi, ghi rõ khoản không định giá được. |
| CL3264 | F15 | Tách danh mục và ví theo currency. Kiểm trường hợp “collateral không giao dịch”. Đối chứng “FX trực tiếp và nghịch đảo tương đương”. Cần tái dựng tài sản từng ví trước quy đổi, ghi rõ khoản không định giá được. |
| CL3265 | F15 | Tách danh mục và ví theo currency. Kiểm trường hợp “collateral không giao dịch”. Đối chứng “thiếu một chân của tỷ giá chéo”. Cần tái dựng tài sản từng ví trước quy đổi, ghi rõ khoản không định giá được. |
| CL3266 | F15 | Tách danh mục và ví theo currency. Kiểm trường hợp “collateral không giao dịch”. Đối chứng “FX có hai revision cùng timestamp”. Cần tái dựng tài sản từng ví trước quy đổi, ghi rõ khoản không định giá được. |
| CL3267 | F15 | Tách danh mục và ví theo currency. Kiểm trường hợp “collateral không giao dịch”. Đối chứng “khóa tỷ giá riêng ở giờ payment”. Cần tái dựng tài sản từng ví trước quy đổi, ghi rõ khoản không định giá được. |
| CL3268 | F15 | Tách danh mục và ví theo currency. Kiểm trường hợp “collateral không giao dịch”. Đối chứng “đổi đơn vị hạch toán một ví”. Cần tái dựng tài sản từng ví trước quy đổi, ghi rõ khoản không định giá được. |
| CL3269 | F15 | Tách danh mục và ví theo currency. Kiểm trường hợp “đồng nợ khác đồng phí”. Đối chứng “FX trực tiếp và nghịch đảo tương đương”. Cần tái dựng tài sản từng ví trước quy đổi, ghi rõ khoản không định giá được. |
| CL3270 | F15 | Tách danh mục và ví theo currency. Kiểm trường hợp “đồng nợ khác đồng phí”. Đối chứng “thiếu một chân của tỷ giá chéo”. Cần tái dựng tài sản từng ví trước quy đổi, ghi rõ khoản không định giá được. |
| CL3271 | F15 | Tách danh mục và ví theo currency. Kiểm trường hợp “đồng nợ khác đồng phí”. Đối chứng “FX có hai revision cùng timestamp”. Cần tái dựng tài sản từng ví trước quy đổi, ghi rõ khoản không định giá được. |
| CL3272 | F15 | Tách danh mục và ví theo currency. Kiểm trường hợp “đồng nợ khác đồng phí”. Đối chứng “khóa tỷ giá riêng ở giờ payment”. Cần tái dựng tài sản từng ví trước quy đổi, ghi rõ khoản không định giá được. |
| CL3273 | F15 | Tách danh mục và ví theo currency. Kiểm trường hợp “đồng nợ khác đồng phí”. Đối chứng “đổi đơn vị hạch toán một ví”. Cần tái dựng tài sản từng ví trước quy đổi, ghi rõ khoản không định giá được. |
| CL3274 | F15 | Tách danh mục và ví theo currency. Kiểm trường hợp “đồng quy đổi trùng instrument khác”. Đối chứng “FX trực tiếp và nghịch đảo tương đương”. Cần tái dựng tài sản từng ví trước quy đổi, ghi rõ khoản không định giá được. |
| CL3275 | F15 | Tách danh mục và ví theo currency. Kiểm trường hợp “đồng quy đổi trùng instrument khác”. Đối chứng “thiếu một chân của tỷ giá chéo”. Cần tái dựng tài sản từng ví trước quy đổi, ghi rõ khoản không định giá được. |
| CL3276 | F15 | Tách danh mục và ví theo currency. Kiểm trường hợp “đồng quy đổi trùng instrument khác”. Đối chứng “FX có hai revision cùng timestamp”. Cần tái dựng tài sản từng ví trước quy đổi, ghi rõ khoản không định giá được. |
| CL3277 | F15 | Tách danh mục và ví theo currency. Kiểm trường hợp “đồng quy đổi trùng instrument khác”. Đối chứng “khóa tỷ giá riêng ở giờ payment”. Cần tái dựng tài sản từng ví trước quy đổi, ghi rõ khoản không định giá được. |
| CL3278 | F15 | Tách danh mục và ví theo currency. Kiểm trường hợp “đồng quy đổi trùng instrument khác”. Đối chứng “đổi đơn vị hạch toán một ví”. Cần tái dựng tài sản từng ví trước quy đổi, ghi rõ khoản không định giá được. |
| CL3279 | F10 | Thời gian tính lãi khi vốn thay đổi. Kiểm trường hợp “rút principal giữa kỳ”. Đối chứng “dời mốc một ns qua biên”. Cần so Decimal trên từng khoảng, tách accrual, posting và phần dư. |
| CL3280 | F10 | Thời gian tính lãi khi vốn thay đổi. Kiểm trường hợp “rút principal giữa kỳ”. Đối chứng “chia kỳ tại event không đổi vốn”. Cần so Decimal trên từng khoảng, tách accrual, posting và phần dư. |
| CL3281 | F10 | Thời gian tính lãi khi vốn thay đổi. Kiểm trường hợp “rút principal giữa kỳ”. Đối chứng “đổi giữa ngày ngắn và dài theo lịch”. Cần so Decimal trên từng khoảng, tách accrual, posting và phần dư. |
| CL3282 | F10 | Thời gian tính lãi khi vốn thay đổi. Kiểm trường hợp “rút principal giữa kỳ”. Đối chứng “chèn receipt không tạo nợ”. Cần so Decimal trên từng khoảng, tách accrual, posting và phần dư. |
| CL3283 | F10 | Thời gian tính lãi khi vốn thay đổi. Kiểm trường hợp “rút principal giữa kỳ”. Đối chứng “ngắt đúng lúc dồn lãi”. Cần so Decimal trên từng khoảng, tách accrual, posting và phần dư. |
| CL3284 | F10 | Thời gian tính lãi khi vốn thay đổi. Kiểm trường hợp “trả principal rồi vay lại”. Đối chứng “dời mốc một ns qua biên”. Cần so Decimal trên từng khoảng, tách accrual, posting và phần dư. |
| CL3285 | F10 | Thời gian tính lãi khi vốn thay đổi. Kiểm trường hợp “trả principal rồi vay lại”. Đối chứng “chia kỳ tại event không đổi vốn”. Cần so Decimal trên từng khoảng, tách accrual, posting và phần dư. |
| CL3286 | F10 | Thời gian tính lãi khi vốn thay đổi. Kiểm trường hợp “trả principal rồi vay lại”. Đối chứng “đổi giữa ngày ngắn và dài theo lịch”. Cần so Decimal trên từng khoảng, tách accrual, posting và phần dư. |
| CL3287 | F10 | Thời gian tính lãi khi vốn thay đổi. Kiểm trường hợp “trả principal rồi vay lại”. Đối chứng “chèn receipt không tạo nợ”. Cần so Decimal trên từng khoảng, tách accrual, posting và phần dư. |
| CL3288 | F10 | Thời gian tính lãi khi vốn thay đổi. Kiểm trường hợp “trả principal rồi vay lại”. Đối chứng “ngắt đúng lúc dồn lãi”. Cần so Decimal trên từng khoảng, tách accrual, posting và phần dư. |
| CL3289 | F10 | Thời gian tính lãi khi vốn thay đổi. Kiểm trường hợp “debit phí tạo nợ”. Đối chứng “dời mốc một ns qua biên”. Cần so Decimal trên từng khoảng, tách accrual, posting và phần dư. |
| CL3290 | F10 | Thời gian tính lãi khi vốn thay đổi. Kiểm trường hợp “debit phí tạo nợ”. Đối chứng “chia kỳ tại event không đổi vốn”. Cần so Decimal trên từng khoảng, tách accrual, posting và phần dư. |
| CL3291 | F10 | Thời gian tính lãi khi vốn thay đổi. Kiểm trường hợp “debit phí tạo nợ”. Đối chứng “đổi giữa ngày ngắn và dài theo lịch”. Cần so Decimal trên từng khoảng, tách accrual, posting và phần dư. |
| CL3292 | F10 | Thời gian tính lãi khi vốn thay đổi. Kiểm trường hợp “debit phí tạo nợ”. Đối chứng “chèn receipt không tạo nợ”. Cần so Decimal trên từng khoảng, tách accrual, posting và phần dư. |
| CL3293 | F10 | Thời gian tính lãi khi vốn thay đổi. Kiểm trường hợp “debit phí tạo nợ”. Đối chứng “ngắt đúng lúc dồn lãi”. Cần so Decimal trên từng khoảng, tách accrual, posting và phần dư. |
| CL3294 | F10 | Thời gian tính lãi khi vốn thay đổi. Kiểm trường hợp “credit lẻ chưa đủ trả”. Đối chứng “dời mốc một ns qua biên”. Cần so Decimal trên từng khoảng, tách accrual, posting và phần dư. |
| CL3295 | F10 | Thời gian tính lãi khi vốn thay đổi. Kiểm trường hợp “credit lẻ chưa đủ trả”. Đối chứng “chia kỳ tại event không đổi vốn”. Cần so Decimal trên từng khoảng, tách accrual, posting và phần dư. |
| CL3296 | F10 | Thời gian tính lãi khi vốn thay đổi. Kiểm trường hợp “credit lẻ chưa đủ trả”. Đối chứng “đổi giữa ngày ngắn và dài theo lịch”. Cần so Decimal trên từng khoảng, tách accrual, posting và phần dư. |
| CL3297 | F10 | Thời gian tính lãi khi vốn thay đổi. Kiểm trường hợp “credit lẻ chưa đủ trả”. Đối chứng “chèn receipt không tạo nợ”. Cần so Decimal trên từng khoảng, tách accrual, posting và phần dư. |
| CL3298 | F10 | Thời gian tính lãi khi vốn thay đổi. Kiểm trường hợp “credit lẻ chưa đủ trả”. Đối chứng “ngắt đúng lúc dồn lãi”. Cần so Decimal trên từng khoảng, tách accrual, posting và phần dư. |
| CL3299 | F10 | Thời gian tính lãi khi vốn thay đổi. Kiểm trường hợp “trả nợ đúng kỳ”. Đối chứng “dời mốc một ns qua biên”. Cần so Decimal trên từng khoảng, tách accrual, posting và phần dư. |
| CL3300 | F10 | Thời gian tính lãi khi vốn thay đổi. Kiểm trường hợp “trả nợ đúng kỳ”. Đối chứng “chia kỳ tại event không đổi vốn”. Cần so Decimal trên từng khoảng, tách accrual, posting và phần dư. |
| CL3301 | F10 | Thời gian tính lãi khi vốn thay đổi. Kiểm trường hợp “trả nợ đúng kỳ”. Đối chứng “đổi giữa ngày ngắn và dài theo lịch”. Cần so Decimal trên từng khoảng, tách accrual, posting và phần dư. |
| CL3302 | F10 | Thời gian tính lãi khi vốn thay đổi. Kiểm trường hợp “trả nợ đúng kỳ”. Đối chứng “chèn receipt không tạo nợ”. Cần so Decimal trên từng khoảng, tách accrual, posting và phần dư. |
| CL3303 | F10 | Thời gian tính lãi khi vốn thay đổi. Kiểm trường hợp “trả nợ đúng kỳ”. Đối chứng “ngắt đúng lúc dồn lãi”. Cần so Decimal trên từng khoảng, tách accrual, posting và phần dư. |
| CL3304 | F18 | Hệ số risk thay đổi theo bậc. Kiểm trường hợp “hạ tier bằng đóng một lot”. Đối chứng “điều chỉnh tick của giá tham chiếu”. Cần so IM và MM từng trạng thái với bảng bậc khai báo, nêu fallback. |
| CL3305 | F18 | Hệ số risk thay đổi theo bậc. Kiểm trường hợp “hạ tier bằng đóng một lot”. Đối chứng “đổi multiplier giữ notional”. Cần so IM và MM từng trạng thái với bảng bậc khai báo, nêu fallback. |
| CL3306 | F18 | Hệ số risk thay đổi theo bậc. Kiểm trường hợp “hạ tier bằng đóng một lot”. Đối chứng “dời lúc công bố tier”. Cần so IM và MM từng trạng thái với bảng bậc khai báo, nêu fallback. |
| CL3307 | F18 | Hệ số risk thay đổi theo bậc. Kiểm trường hợp “hạ tier bằng đóng một lot”. Đối chứng “chia vị thế cùng mã thành hai chủ”. Cần so IM và MM từng trạng thái với bảng bậc khai báo, nêu fallback. |
| CL3308 | F18 | Hệ số risk thay đổi theo bậc. Kiểm trường hợp “hạ tier bằng đóng một lot”. Đối chứng “phát lại từ checkpoint trước đổi bậc”. Cần so IM và MM từng trạng thái với bảng bậc khai báo, nêu fallback. |
| CL3309 | F18 | Hệ số risk thay đổi theo bậc. Kiểm trường hợp “tăng tier vì phí quy đổi”. Đối chứng “điều chỉnh tick của giá tham chiếu”. Cần so IM và MM từng trạng thái với bảng bậc khai báo, nêu fallback. |
| CL3310 | F18 | Hệ số risk thay đổi theo bậc. Kiểm trường hợp “tăng tier vì phí quy đổi”. Đối chứng “đổi multiplier giữ notional”. Cần so IM và MM từng trạng thái với bảng bậc khai báo, nêu fallback. |
| CL3311 | F18 | Hệ số risk thay đổi theo bậc. Kiểm trường hợp “tăng tier vì phí quy đổi”. Đối chứng “dời lúc công bố tier”. Cần so IM và MM từng trạng thái với bảng bậc khai báo, nêu fallback. |
| CL3312 | F18 | Hệ số risk thay đổi theo bậc. Kiểm trường hợp “tăng tier vì phí quy đổi”. Đối chứng “chia vị thế cùng mã thành hai chủ”. Cần so IM và MM từng trạng thái với bảng bậc khai báo, nêu fallback. |
| CL3313 | F18 | Hệ số risk thay đổi theo bậc. Kiểm trường hợp “tăng tier vì phí quy đổi”. Đối chứng “phát lại từ checkpoint trước đổi bậc”. Cần so IM và MM từng trạng thái với bảng bậc khai báo, nêu fallback. |
| CL3314 | F18 | Hệ số risk thay đổi theo bậc. Kiểm trường hợp “vượt ngưỡng qua mark”. Đối chứng “điều chỉnh tick của giá tham chiếu”. Cần so IM và MM từng trạng thái với bảng bậc khai báo, nêu fallback. |
| CL3315 | F18 | Hệ số risk thay đổi theo bậc. Kiểm trường hợp “vượt ngưỡng qua mark”. Đối chứng “đổi multiplier giữ notional”. Cần so IM và MM từng trạng thái với bảng bậc khai báo, nêu fallback. |
| CL3316 | F18 | Hệ số risk thay đổi theo bậc. Kiểm trường hợp “vượt ngưỡng qua mark”. Đối chứng “dời lúc công bố tier”. Cần so IM và MM từng trạng thái với bảng bậc khai báo, nêu fallback. |
| CL3317 | F18 | Hệ số risk thay đổi theo bậc. Kiểm trường hợp “vượt ngưỡng qua mark”. Đối chứng “chia vị thế cùng mã thành hai chủ”. Cần so IM và MM từng trạng thái với bảng bậc khai báo, nêu fallback. |
| CL3318 | F18 | Hệ số risk thay đổi theo bậc. Kiểm trường hợp “vượt ngưỡng qua mark”. Đối chứng “phát lại từ checkpoint trước đổi bậc”. Cần so IM và MM từng trạng thái với bảng bậc khai báo, nêu fallback. |
| CL3319 | F18 | Hệ số risk thay đổi theo bậc. Kiểm trường hợp “vượt ngưỡng khi order còn treo”. Đối chứng “điều chỉnh tick của giá tham chiếu”. Cần so IM và MM từng trạng thái với bảng bậc khai báo, nêu fallback. |
| CL3320 | F18 | Hệ số risk thay đổi theo bậc. Kiểm trường hợp “vượt ngưỡng khi order còn treo”. Đối chứng “đổi multiplier giữ notional”. Cần so IM và MM từng trạng thái với bảng bậc khai báo, nêu fallback. |
| CL3321 | F18 | Hệ số risk thay đổi theo bậc. Kiểm trường hợp “vượt ngưỡng khi order còn treo”. Đối chứng “dời lúc công bố tier”. Cần so IM và MM từng trạng thái với bảng bậc khai báo, nêu fallback. |
| CL3322 | F18 | Hệ số risk thay đổi theo bậc. Kiểm trường hợp “vượt ngưỡng khi order còn treo”. Đối chứng “chia vị thế cùng mã thành hai chủ”. Cần so IM và MM từng trạng thái với bảng bậc khai báo, nêu fallback. |
| CL3323 | F18 | Hệ số risk thay đổi theo bậc. Kiểm trường hợp “vượt ngưỡng khi order còn treo”. Đối chứng “phát lại từ checkpoint trước đổi bậc”. Cần so IM và MM từng trạng thái với bảng bậc khai báo, nêu fallback. |
| CL3324 | F18 | Hệ số risk thay đổi theo bậc. Kiểm trường hợp “đổi bậc khi đảo chiều”. Đối chứng “điều chỉnh tick của giá tham chiếu”. Cần so IM và MM từng trạng thái với bảng bậc khai báo, nêu fallback. |
| CL3325 | F18 | Hệ số risk thay đổi theo bậc. Kiểm trường hợp “đổi bậc khi đảo chiều”. Đối chứng “đổi multiplier giữ notional”. Cần so IM và MM từng trạng thái với bảng bậc khai báo, nêu fallback. |
| CL3326 | F18 | Hệ số risk thay đổi theo bậc. Kiểm trường hợp “đổi bậc khi đảo chiều”. Đối chứng “dời lúc công bố tier”. Cần so IM và MM từng trạng thái với bảng bậc khai báo, nêu fallback. |
| CL3327 | F18 | Hệ số risk thay đổi theo bậc. Kiểm trường hợp “đổi bậc khi đảo chiều”. Đối chứng “chia vị thế cùng mã thành hai chủ”. Cần so IM và MM từng trạng thái với bảng bậc khai báo, nêu fallback. |
| CL3328 | F18 | Hệ số risk thay đổi theo bậc. Kiểm trường hợp “đổi bậc khi đảo chiều”. Đối chứng “phát lại từ checkpoint trước đổi bậc”. Cần so IM và MM từng trạng thái với bảng bậc khai báo, nêu fallback. |
| CL3329 | F16 | Ưu tiên queue sau khi chỉnh lệnh. Kiểm trường hợp “sửa giá về cùng mức ban đầu”. Đối chứng “có một maker trước”. Cần tách ưu tiên có thể chứng minh từ book với ước lượng từ quote. |
| CL3330 | F16 | Ưu tiên queue sau khi chỉnh lệnh. Kiểm trường hợp “sửa giá về cùng mức ban đầu”. Đối chứng “thêm maker đến giữa hai amend”. Cần tách ưu tiên có thể chứng minh từ book với ước lượng từ quote. |
| CL3331 | F16 | Ưu tiên queue sau khi chỉnh lệnh. Kiểm trường hợp “sửa giá về cùng mức ban đầu”. Đối chứng “chen trade trong lúc chờ sửa”. Cần tách ưu tiên có thể chứng minh từ book với ước lượng từ quote. |
| CL3332 | F16 | Ưu tiên queue sau khi chỉnh lệnh. Kiểm trường hợp “sửa giá về cùng mức ban đầu”. Đối chứng “đẩy cancel sau thay cuối”. Cần tách ưu tiên có thể chứng minh từ book với ước lượng từ quote. |
| CL3333 | F16 | Ưu tiên queue sau khi chỉnh lệnh. Kiểm trường hợp “sửa giá về cùng mức ban đầu”. Đối chứng “dùng quote không có order ID”. Cần tách ưu tiên có thể chứng minh từ book với ước lượng từ quote. |
| CL3334 | F16 | Ưu tiên queue sau khi chỉnh lệnh. Kiểm trường hợp “tăng rồi giảm size”. Đối chứng “có một maker trước”. Cần tách ưu tiên có thể chứng minh từ book với ước lượng từ quote. |
| CL3335 | F16 | Ưu tiên queue sau khi chỉnh lệnh. Kiểm trường hợp “tăng rồi giảm size”. Đối chứng “thêm maker đến giữa hai amend”. Cần tách ưu tiên có thể chứng minh từ book với ước lượng từ quote. |
| CL3336 | F16 | Ưu tiên queue sau khi chỉnh lệnh. Kiểm trường hợp “tăng rồi giảm size”. Đối chứng “chen trade trong lúc chờ sửa”. Cần tách ưu tiên có thể chứng minh từ book với ước lượng từ quote. |
| CL3337 | F16 | Ưu tiên queue sau khi chỉnh lệnh. Kiểm trường hợp “tăng rồi giảm size”. Đối chứng “đẩy cancel sau thay cuối”. Cần tách ưu tiên có thể chứng minh từ book với ước lượng từ quote. |
| CL3338 | F16 | Ưu tiên queue sau khi chỉnh lệnh. Kiểm trường hợp “tăng rồi giảm size”. Đối chứng “dùng quote không có order ID”. Cần tách ưu tiên có thể chứng minh từ book với ước lượng từ quote. |
| CL3339 | F16 | Ưu tiên queue sau khi chỉnh lệnh. Kiểm trường hợp “giảm rồi tăng size”. Đối chứng “có một maker trước”. Cần tách ưu tiên có thể chứng minh từ book với ước lượng từ quote. |
| CL3340 | F16 | Ưu tiên queue sau khi chỉnh lệnh. Kiểm trường hợp “giảm rồi tăng size”. Đối chứng “thêm maker đến giữa hai amend”. Cần tách ưu tiên có thể chứng minh từ book với ước lượng từ quote. |
| CL3341 | F16 | Ưu tiên queue sau khi chỉnh lệnh. Kiểm trường hợp “giảm rồi tăng size”. Đối chứng “chen trade trong lúc chờ sửa”. Cần tách ưu tiên có thể chứng minh từ book với ước lượng từ quote. |
| CL3342 | F16 | Ưu tiên queue sau khi chỉnh lệnh. Kiểm trường hợp “giảm rồi tăng size”. Đối chứng “đẩy cancel sau thay cuối”. Cần tách ưu tiên có thể chứng minh từ book với ước lượng từ quote. |
| CL3343 | F16 | Ưu tiên queue sau khi chỉnh lệnh. Kiểm trường hợp “giảm rồi tăng size”. Đối chứng “dùng quote không có order ID”. Cần tách ưu tiên có thể chứng minh từ book với ước lượng từ quote. |
| CL3344 | F16 | Ưu tiên queue sau khi chỉnh lệnh. Kiểm trường hợp “chỉ đổi thuộc tính không phải giá”. Đối chứng “có một maker trước”. Cần tách ưu tiên có thể chứng minh từ book với ước lượng từ quote. |
| CL3345 | F16 | Ưu tiên queue sau khi chỉnh lệnh. Kiểm trường hợp “chỉ đổi thuộc tính không phải giá”. Đối chứng “thêm maker đến giữa hai amend”. Cần tách ưu tiên có thể chứng minh từ book với ước lượng từ quote. |
| CL3346 | F16 | Ưu tiên queue sau khi chỉnh lệnh. Kiểm trường hợp “chỉ đổi thuộc tính không phải giá”. Đối chứng “chen trade trong lúc chờ sửa”. Cần tách ưu tiên có thể chứng minh từ book với ước lượng từ quote. |
| CL3347 | F16 | Ưu tiên queue sau khi chỉnh lệnh. Kiểm trường hợp “chỉ đổi thuộc tính không phải giá”. Đối chứng “đẩy cancel sau thay cuối”. Cần tách ưu tiên có thể chứng minh từ book với ước lượng từ quote. |
| CL3348 | F16 | Ưu tiên queue sau khi chỉnh lệnh. Kiểm trường hợp “chỉ đổi thuộc tính không phải giá”. Đối chứng “dùng quote không có order ID”. Cần tách ưu tiên có thể chứng minh từ book với ước lượng từ quote. |
| CL3349 | F16 | Ưu tiên queue sau khi chỉnh lệnh. Kiểm trường hợp “thử sửa chính lệnh đã khớp một phần”. Đối chứng “có một maker trước”. Cần tách ưu tiên có thể chứng minh từ book với ước lượng từ quote. |
| CL3350 | F16 | Ưu tiên queue sau khi chỉnh lệnh. Kiểm trường hợp “thử sửa chính lệnh đã khớp một phần”. Đối chứng “thêm maker đến giữa hai amend”. Cần tách ưu tiên có thể chứng minh từ book với ước lượng từ quote. |
| CL3351 | F16 | Ưu tiên queue sau khi chỉnh lệnh. Kiểm trường hợp “thử sửa chính lệnh đã khớp một phần”. Đối chứng “chen trade trong lúc chờ sửa”. Cần tách ưu tiên có thể chứng minh từ book với ước lượng từ quote. |
| CL3352 | F16 | Ưu tiên queue sau khi chỉnh lệnh. Kiểm trường hợp “thử sửa chính lệnh đã khớp một phần”. Đối chứng “đẩy cancel sau thay cuối”. Cần tách ưu tiên có thể chứng minh từ book với ước lượng từ quote. |
| CL3353 | F16 | Ưu tiên queue sau khi chỉnh lệnh. Kiểm trường hợp “thử sửa chính lệnh đã khớp một phần”. Đối chứng “dùng quote không có order ID”. Cần tách ưu tiên có thể chứng minh từ book với ước lượng từ quote. |
| CL3354 | F19 | Lưu trữ giá trị sát miền ID. Kiểm trường hợp “hai số hai bên mốc chính xác binary64”. Đối chứng “nhập trực tiếp bằng kiểu chuẩn”. Cần không cắt phần nguyên, kiểm lỗi đúng trường và giữ nguyên ledger khi lỗi. |
| CL3355 | F19 | Lưu trữ giá trị sát miền ID. Kiểm trường hợp “hai số hai bên mốc chính xác binary64”. Đối chứng “đọc qua dict hợp lệ”. Cần không cắt phần nguyên, kiểm lỗi đúng trường và giữ nguyên ledger khi lỗi. |
| CL3356 | F19 | Lưu trữ giá trị sát miền ID. Kiểm trường hợp “hai số hai bên mốc chính xác binary64”. Đối chứng “round trip checkpoint”. Cần không cắt phần nguyên, kiểm lỗi đúng trường và giữ nguyên ledger khi lỗi. |
| CL3357 | F19 | Lưu trữ giá trị sát miền ID. Kiểm trường hợp “hai số hai bên mốc chính xác binary64”. Đối chứng “đọc trang audit theo key”. Cần không cắt phần nguyên, kiểm lỗi đúng trường và giữ nguyên ledger khi lỗi. |
| CL3358 | F19 | Lưu trữ giá trị sát miền ID. Kiểm trường hợp “hai số hai bên mốc chính xác binary64”. Đối chứng “lookup khi một số kế tiếp đã dùng”. Cần không cắt phần nguyên, kiểm lỗi đúng trường và giữ nguyên ledger khi lỗi. |
| CL3359 | F19 | Lưu trữ giá trị sát miền ID. Kiểm trường hợp “nguồn gần giới hạn schema”. Đối chứng “nhập trực tiếp bằng kiểu chuẩn”. Cần không cắt phần nguyên, kiểm lỗi đúng trường và giữ nguyên ledger khi lỗi. |
| CL3360 | F19 | Lưu trữ giá trị sát miền ID. Kiểm trường hợp “nguồn gần giới hạn schema”. Đối chứng “đọc qua dict hợp lệ”. Cần không cắt phần nguyên, kiểm lỗi đúng trường và giữ nguyên ledger khi lỗi. |
| CL3361 | F19 | Lưu trữ giá trị sát miền ID. Kiểm trường hợp “nguồn gần giới hạn schema”. Đối chứng “round trip checkpoint”. Cần không cắt phần nguyên, kiểm lỗi đúng trường và giữ nguyên ledger khi lỗi. |
| CL3362 | F19 | Lưu trữ giá trị sát miền ID. Kiểm trường hợp “nguồn gần giới hạn schema”. Đối chứng “đọc trang audit theo key”. Cần không cắt phần nguyên, kiểm lỗi đúng trường và giữ nguyên ledger khi lỗi. |
| CL3363 | F19 | Lưu trữ giá trị sát miền ID. Kiểm trường hợp “nguồn gần giới hạn schema”. Đối chứng “lookup khi một số kế tiếp đã dùng”. Cần không cắt phần nguyên, kiểm lỗi đúng trường và giữ nguyên ledger khi lỗi. |
| CL3364 | F19 | Lưu trữ giá trị sát miền ID. Kiểm trường hợp “ID zero theo từng trường”. Đối chứng “nhập trực tiếp bằng kiểu chuẩn”. Cần không cắt phần nguyên, kiểm lỗi đúng trường và giữ nguyên ledger khi lỗi. |
| CL3365 | F19 | Lưu trữ giá trị sát miền ID. Kiểm trường hợp “ID zero theo từng trường”. Đối chứng “đọc qua dict hợp lệ”. Cần không cắt phần nguyên, kiểm lỗi đúng trường và giữ nguyên ledger khi lỗi. |
| CL3366 | F19 | Lưu trữ giá trị sát miền ID. Kiểm trường hợp “ID zero theo từng trường”. Đối chứng “round trip checkpoint”. Cần không cắt phần nguyên, kiểm lỗi đúng trường và giữ nguyên ledger khi lỗi. |
| CL3367 | F19 | Lưu trữ giá trị sát miền ID. Kiểm trường hợp “ID zero theo từng trường”. Đối chứng “đọc trang audit theo key”. Cần không cắt phần nguyên, kiểm lỗi đúng trường và giữ nguyên ledger khi lỗi. |
| CL3368 | F19 | Lưu trữ giá trị sát miền ID. Kiểm trường hợp “ID zero theo từng trường”. Đối chứng “lookup khi một số kế tiếp đã dùng”. Cần không cắt phần nguyên, kiểm lỗi đúng trường và giữ nguyên ledger khi lỗi. |
| CL3369 | F19 | Lưu trữ giá trị sát miền ID. Kiểm trường hợp “ID âm ở trường unsigned”. Đối chứng “nhập trực tiếp bằng kiểu chuẩn”. Cần không cắt phần nguyên, kiểm lỗi đúng trường và giữ nguyên ledger khi lỗi. |
| CL3370 | F19 | Lưu trữ giá trị sát miền ID. Kiểm trường hợp “ID âm ở trường unsigned”. Đối chứng “đọc qua dict hợp lệ”. Cần không cắt phần nguyên, kiểm lỗi đúng trường và giữ nguyên ledger khi lỗi. |
| CL3371 | F19 | Lưu trữ giá trị sát miền ID. Kiểm trường hợp “ID âm ở trường unsigned”. Đối chứng “round trip checkpoint”. Cần không cắt phần nguyên, kiểm lỗi đúng trường và giữ nguyên ledger khi lỗi. |
| CL3372 | F19 | Lưu trữ giá trị sát miền ID. Kiểm trường hợp “ID âm ở trường unsigned”. Đối chứng “đọc trang audit theo key”. Cần không cắt phần nguyên, kiểm lỗi đúng trường và giữ nguyên ledger khi lỗi. |
| CL3373 | F19 | Lưu trữ giá trị sát miền ID. Kiểm trường hợp “ID âm ở trường unsigned”. Đối chứng “lookup khi một số kế tiếp đã dùng”. Cần không cắt phần nguyên, kiểm lỗi đúng trường và giữ nguyên ledger khi lỗi. |
| CL3374 | F19 | Lưu trữ giá trị sát miền ID. Kiểm trường hợp “ID có giá trị trùng sentinel”. Đối chứng “nhập trực tiếp bằng kiểu chuẩn”. Cần không cắt phần nguyên, kiểm lỗi đúng trường và giữ nguyên ledger khi lỗi. |
| CL3375 | F19 | Lưu trữ giá trị sát miền ID. Kiểm trường hợp “ID có giá trị trùng sentinel”. Đối chứng “đọc qua dict hợp lệ”. Cần không cắt phần nguyên, kiểm lỗi đúng trường và giữ nguyên ledger khi lỗi. |
| CL3376 | F19 | Lưu trữ giá trị sát miền ID. Kiểm trường hợp “ID có giá trị trùng sentinel”. Đối chứng “round trip checkpoint”. Cần không cắt phần nguyên, kiểm lỗi đúng trường và giữ nguyên ledger khi lỗi. |
| CL3377 | F19 | Lưu trữ giá trị sát miền ID. Kiểm trường hợp “ID có giá trị trùng sentinel”. Đối chứng “đọc trang audit theo key”. Cần không cắt phần nguyên, kiểm lỗi đúng trường và giữ nguyên ledger khi lỗi. |
| CL3378 | F19 | Lưu trữ giá trị sát miền ID. Kiểm trường hợp “ID có giá trị trùng sentinel”. Đối chứng “lookup khi một số kế tiếp đã dùng”. Cần không cắt phần nguyên, kiểm lỗi đúng trường và giữ nguyên ledger khi lỗi. |
| CL3379 | F13 | Metric bị ảnh hưởng bởi bản sửa quá khứ. Kiểm trường hợp “win rate sau hoàn phí”. Đối chứng “cùng receipt khác thứ tự”. Cần không tự lọc đầu vào trong fixture, so clock công bố và giá trị từng snapshot. |
| CL3380 | F13 | Metric bị ảnh hưởng bởi bản sửa quá khứ. Kiểm trường hợp “win rate sau hoàn phí”. Đối chứng “clock nguồn nhỏ hơn bản gốc”. Cần không tự lọc đầu vào trong fixture, so clock công bố và giá trị từng snapshot. |
| CL3381 | F13 | Metric bị ảnh hưởng bởi bản sửa quá khứ. Kiểm trường hợp “win rate sau hoàn phí”. Đối chứng “chỉ thay bản sửa chưa đến”. Cần không tự lọc đầu vào trong fixture, so clock công bố và giá trị từng snapshot. |
| CL3382 | F13 | Metric bị ảnh hưởng bởi bản sửa quá khứ. Kiểm trường hợp “win rate sau hoàn phí”. Đối chứng “đọc ngay sau khi sửa”. Cần không tự lọc đầu vào trong fixture, so clock công bố và giá trị từng snapshot. |
| CL3383 | F13 | Metric bị ảnh hưởng bởi bản sửa quá khứ. Kiểm trường hợp “win rate sau hoàn phí”. Đối chứng “đọc lại từ archive trước sửa”. Cần không tự lọc đầu vào trong fixture, so clock công bố và giá trị từng snapshot. |
| CL3384 | F13 | Metric bị ảnh hưởng bởi bản sửa quá khứ. Kiểm trường hợp “drawdown khi thêm mark giữa kỳ”. Đối chứng “cùng receipt khác thứ tự”. Cần không tự lọc đầu vào trong fixture, so clock công bố và giá trị từng snapshot. |
| CL3385 | F13 | Metric bị ảnh hưởng bởi bản sửa quá khứ. Kiểm trường hợp “drawdown khi thêm mark giữa kỳ”. Đối chứng “clock nguồn nhỏ hơn bản gốc”. Cần không tự lọc đầu vào trong fixture, so clock công bố và giá trị từng snapshot. |
| CL3386 | F13 | Metric bị ảnh hưởng bởi bản sửa quá khứ. Kiểm trường hợp “drawdown khi thêm mark giữa kỳ”. Đối chứng “chỉ thay bản sửa chưa đến”. Cần không tự lọc đầu vào trong fixture, so clock công bố và giá trị từng snapshot. |
| CL3387 | F13 | Metric bị ảnh hưởng bởi bản sửa quá khứ. Kiểm trường hợp “drawdown khi thêm mark giữa kỳ”. Đối chứng “đọc ngay sau khi sửa”. Cần không tự lọc đầu vào trong fixture, so clock công bố và giá trị từng snapshot. |
| CL3388 | F13 | Metric bị ảnh hưởng bởi bản sửa quá khứ. Kiểm trường hợp “drawdown khi thêm mark giữa kỳ”. Đối chứng “đọc lại từ archive trước sửa”. Cần không tự lọc đầu vào trong fixture, so clock công bố và giá trị từng snapshot. |
| CL3389 | F13 | Metric bị ảnh hưởng bởi bản sửa quá khứ. Kiểm trường hợp “turnover sau amend không khớp”. Đối chứng “cùng receipt khác thứ tự”. Cần không tự lọc đầu vào trong fixture, so clock công bố và giá trị từng snapshot. |
| CL3390 | F13 | Metric bị ảnh hưởng bởi bản sửa quá khứ. Kiểm trường hợp “turnover sau amend không khớp”. Đối chứng “clock nguồn nhỏ hơn bản gốc”. Cần không tự lọc đầu vào trong fixture, so clock công bố và giá trị từng snapshot. |
| CL3391 | F13 | Metric bị ảnh hưởng bởi bản sửa quá khứ. Kiểm trường hợp “turnover sau amend không khớp”. Đối chứng “chỉ thay bản sửa chưa đến”. Cần không tự lọc đầu vào trong fixture, so clock công bố và giá trị từng snapshot. |
| CL3392 | F13 | Metric bị ảnh hưởng bởi bản sửa quá khứ. Kiểm trường hợp “turnover sau amend không khớp”. Đối chứng “đọc ngay sau khi sửa”. Cần không tự lọc đầu vào trong fixture, so clock công bố và giá trị từng snapshot. |
| CL3393 | F13 | Metric bị ảnh hưởng bởi bản sửa quá khứ. Kiểm trường hợp “turnover sau amend không khớp”. Đối chứng “đọc lại từ archive trước sửa”. Cần không tự lọc đầu vào trong fixture, so clock công bố và giá trị từng snapshot. |
| CL3394 | F13 | Metric bị ảnh hưởng bởi bản sửa quá khứ. Kiểm trường hợp “return sau cash transfer”. Đối chứng “cùng receipt khác thứ tự”. Cần không tự lọc đầu vào trong fixture, so clock công bố và giá trị từng snapshot. |
| CL3395 | F13 | Metric bị ảnh hưởng bởi bản sửa quá khứ. Kiểm trường hợp “return sau cash transfer”. Đối chứng “clock nguồn nhỏ hơn bản gốc”. Cần không tự lọc đầu vào trong fixture, so clock công bố và giá trị từng snapshot. |
| CL3396 | F13 | Metric bị ảnh hưởng bởi bản sửa quá khứ. Kiểm trường hợp “return sau cash transfer”. Đối chứng “chỉ thay bản sửa chưa đến”. Cần không tự lọc đầu vào trong fixture, so clock công bố và giá trị từng snapshot. |
| CL3397 | F13 | Metric bị ảnh hưởng bởi bản sửa quá khứ. Kiểm trường hợp “return sau cash transfer”. Đối chứng “đọc ngay sau khi sửa”. Cần không tự lọc đầu vào trong fixture, so clock công bố và giá trị từng snapshot. |
| CL3398 | F13 | Metric bị ảnh hưởng bởi bản sửa quá khứ. Kiểm trường hợp “return sau cash transfer”. Đối chứng “đọc lại từ archive trước sửa”. Cần không tự lọc đầu vào trong fixture, so clock công bố và giá trị từng snapshot. |
| CL3399 | F13 | Metric bị ảnh hưởng bởi bản sửa quá khứ. Kiểm trường hợp “exposure sau fill đến trễ”. Đối chứng “cùng receipt khác thứ tự”. Cần không tự lọc đầu vào trong fixture, so clock công bố và giá trị từng snapshot. |
| CL3400 | F13 | Metric bị ảnh hưởng bởi bản sửa quá khứ. Kiểm trường hợp “exposure sau fill đến trễ”. Đối chứng “clock nguồn nhỏ hơn bản gốc”. Cần không tự lọc đầu vào trong fixture, so clock công bố và giá trị từng snapshot. |
| CL3401 | F13 | Metric bị ảnh hưởng bởi bản sửa quá khứ. Kiểm trường hợp “exposure sau fill đến trễ”. Đối chứng “chỉ thay bản sửa chưa đến”. Cần không tự lọc đầu vào trong fixture, so clock công bố và giá trị từng snapshot. |
| CL3402 | F13 | Metric bị ảnh hưởng bởi bản sửa quá khứ. Kiểm trường hợp “exposure sau fill đến trễ”. Đối chứng “đọc ngay sau khi sửa”. Cần không tự lọc đầu vào trong fixture, so clock công bố và giá trị từng snapshot. |
| CL3403 | F13 | Metric bị ảnh hưởng bởi bản sửa quá khứ. Kiểm trường hợp “exposure sau fill đến trễ”. Đối chứng “đọc lại từ archive trước sửa”. Cần không tự lọc đầu vào trong fixture, so clock công bố và giá trị từng snapshot. |
