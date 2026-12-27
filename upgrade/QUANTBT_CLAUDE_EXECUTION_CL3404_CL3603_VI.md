# CL3404–3603 · Phản ví dụ phân biệt và kiểm bù

Bobby giao tiếp các vòng kiểm định ngày 23/12/2026 UTC. Đọc AGENTS.md,
[kế hoạch](implement.md#cl2604-cl3603), [guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#cl2604-cl3603),
[handoff](QUANTBT_CLAUDE_EXECUTION_HANDOFF_VI.md),
[phiếu trước](QUANTBT_CLAUDE_EXECUTION_CL3204_CL3403_VI.md),
[quy trình niêm](QUANTBT_CLAUDE_EXECUTION_CL564_CL603_VI.md)
và [cleanup](../docs/BUILD_TEST_CLEANUP.md).

## Bàn giao và phạm vi

Giữ tám nhóm soạn cùng một người đọc chéo và tính tay, tính chung với
các vòng đang chạy. Giữ trần chung của phiếu trước.
Mỗi nhóm chốt dải đang giữ rồi nhận một dải bên dưới, không phải đợi
nhóm khác. Một ID một người giữ. Ghi ACK theo SHA256 và START dưới flock
trong CHANNEL theo REVIEW_OWNER. Nếu chuyển ID, ghi trước khi chạy.
Nhắc khi toàn hàng còn 100, 30 và 5 ID. Bàn giao từng ID và đối chứng nhỏ nhất ngay
khi có. Chốt FINAL_CL3404_CL3603_VI.md và WAITING khi xong nếu chưa có phiếu mới.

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

## Hàng dự phòng tiếp nối · Phiếu 5/5

[Điều phối CL2604–3603](implement.md#cl2604-cl3603). Ghi ACK hash một
lần cho từng phiếu hoặc cả bộ. Nhóm giữ dải thứ k đi tiếp dải thứ k ở
phiếu sau khi đã bàn giao dải mình, kể cả khi nhóm khác chưa xong.
Mỗi dải 25 ID, đọc chéo theo 4 ID và cả ID cuối. Không mở thêm nhóm,
slot hay worker cho phiếu mới. Giữ trần chung cả các phiếu đang chạy. Nếu nhóm hết việc, nhận dải chưa có người giữ qua
CHANNEL, hoặc kiểm lại các ca thiếu bằng chứng. Ghi START trước khi làm.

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
| CL3404–3428 | F17 | Tái hiện tín hiệu lưới khi mất ACK |
| CL3429–3453 | F17 | Tách phút trigger khỏi phút khớp |
| CL3454–3478 | F15 | Phân chia phần dư funding theo lot |
| CL3479–3503 | F10 | Guard phí và FX trên đường từ chối |
| CL3504–3528 | F18 | Thứ tự cưỡng chế khi nhiều rủi ro |
| CL3529–3553 | F16 | Thuật toán chia lệnh trước giới hạn |
| CL3554–3578 | F19 | Khôi phục quyền nhập sau lỗi kiểm tra |
| CL3579–3603 | F20 | Tách lỗi report với dữ liệu không hỗ trợ |

| ID | Nhóm | Tình huống và đối chứng |
|---|---|---|
| CL3404 | F17 | Tái hiện tín hiệu lưới khi mất ACK. Kiểm trường hợp “tạo ô mới tại mức vừa rời”. Đối chứng “ACK PLACE muộn hơn AMEND”. Cần đếm lệnh thật trên từng mức và mức phơi nhiễm không được nhân đôi. |
| CL3405 | F17 | Tái hiện tín hiệu lưới khi mất ACK. Kiểm trường hợp “tạo ô mới tại mức vừa rời”. Đối chứng “ACK CANCEL muộn hơn fill”. Cần đếm lệnh thật trên từng mức và mức phơi nhiễm không được nhân đôi. |
| CL3406 | F17 | Tái hiện tín hiệu lưới khi mất ACK. Kiểm trường hợp “tạo ô mới tại mức vừa rời”. Đối chứng “gửi lại cùng intent sau timeout”. Cần đếm lệnh thật trên từng mức và mức phơi nhiễm không được nhân đôi. |
| CL3407 | F17 | Tái hiện tín hiệu lưới khi mất ACK. Kiểm trường hợp “tạo ô mới tại mức vừa rời”. Đối chứng “đổi client ID khi thử lại”. Cần đếm lệnh thật trên từng mức và mức phơi nhiễm không được nhân đôi. |
| CL3408 | F17 | Tái hiện tín hiệu lưới khi mất ACK. Kiểm trường hợp “tạo ô mới tại mức vừa rời”. Đối chứng “chỉ giao snapshot cuối thay ACK”. Cần đếm lệnh thật trên từng mức và mức phơi nhiễm không được nhân đôi. |
| CL3409 | F17 | Tái hiện tín hiệu lưới khi mất ACK. Kiểm trường hợp “đổi ô gần nhất sau partial”. Đối chứng “ACK PLACE muộn hơn AMEND”. Cần đếm lệnh thật trên từng mức và mức phơi nhiễm không được nhân đôi. |
| CL3410 | F17 | Tái hiện tín hiệu lưới khi mất ACK. Kiểm trường hợp “đổi ô gần nhất sau partial”. Đối chứng “ACK CANCEL muộn hơn fill”. Cần đếm lệnh thật trên từng mức và mức phơi nhiễm không được nhân đôi. |
| CL3411 | F17 | Tái hiện tín hiệu lưới khi mất ACK. Kiểm trường hợp “đổi ô gần nhất sau partial”. Đối chứng “gửi lại cùng intent sau timeout”. Cần đếm lệnh thật trên từng mức và mức phơi nhiễm không được nhân đôi. |
| CL3412 | F17 | Tái hiện tín hiệu lưới khi mất ACK. Kiểm trường hợp “đổi ô gần nhất sau partial”. Đối chứng “đổi client ID khi thử lại”. Cần đếm lệnh thật trên từng mức và mức phơi nhiễm không được nhân đôi. |
| CL3413 | F17 | Tái hiện tín hiệu lưới khi mất ACK. Kiểm trường hợp “đổi ô gần nhất sau partial”. Đối chứng “chỉ giao snapshot cuối thay ACK”. Cần đếm lệnh thật trên từng mức và mức phơi nhiễm không được nhân đôi. |
| CL3414 | F17 | Tái hiện tín hiệu lưới khi mất ACK. Kiểm trường hợp “đuổi giá tối đa hai lần”. Đối chứng “ACK PLACE muộn hơn AMEND”. Cần đếm lệnh thật trên từng mức và mức phơi nhiễm không được nhân đôi. |
| CL3415 | F17 | Tái hiện tín hiệu lưới khi mất ACK. Kiểm trường hợp “đuổi giá tối đa hai lần”. Đối chứng “ACK CANCEL muộn hơn fill”. Cần đếm lệnh thật trên từng mức và mức phơi nhiễm không được nhân đôi. |
| CL3416 | F17 | Tái hiện tín hiệu lưới khi mất ACK. Kiểm trường hợp “đuổi giá tối đa hai lần”. Đối chứng “gửi lại cùng intent sau timeout”. Cần đếm lệnh thật trên từng mức và mức phơi nhiễm không được nhân đôi. |
| CL3417 | F17 | Tái hiện tín hiệu lưới khi mất ACK. Kiểm trường hợp “đuổi giá tối đa hai lần”. Đối chứng “đổi client ID khi thử lại”. Cần đếm lệnh thật trên từng mức và mức phơi nhiễm không được nhân đôi. |
| CL3418 | F17 | Tái hiện tín hiệu lưới khi mất ACK. Kiểm trường hợp “đuổi giá tối đa hai lần”. Đối chứng “chỉ giao snapshot cuối thay ACK”. Cần đếm lệnh thật trên từng mức và mức phơi nhiễm không được nhân đôi. |
| CL3419 | F17 | Tái hiện tín hiệu lưới khi mất ACK. Kiểm trường hợp “ngừng nhồi khi chạm giới hạn”. Đối chứng “ACK PLACE muộn hơn AMEND”. Cần đếm lệnh thật trên từng mức và mức phơi nhiễm không được nhân đôi. |
| CL3420 | F17 | Tái hiện tín hiệu lưới khi mất ACK. Kiểm trường hợp “ngừng nhồi khi chạm giới hạn”. Đối chứng “ACK CANCEL muộn hơn fill”. Cần đếm lệnh thật trên từng mức và mức phơi nhiễm không được nhân đôi. |
| CL3421 | F17 | Tái hiện tín hiệu lưới khi mất ACK. Kiểm trường hợp “ngừng nhồi khi chạm giới hạn”. Đối chứng “gửi lại cùng intent sau timeout”. Cần đếm lệnh thật trên từng mức và mức phơi nhiễm không được nhân đôi. |
| CL3422 | F17 | Tái hiện tín hiệu lưới khi mất ACK. Kiểm trường hợp “ngừng nhồi khi chạm giới hạn”. Đối chứng “đổi client ID khi thử lại”. Cần đếm lệnh thật trên từng mức và mức phơi nhiễm không được nhân đôi. |
| CL3423 | F17 | Tái hiện tín hiệu lưới khi mất ACK. Kiểm trường hợp “ngừng nhồi khi chạm giới hạn”. Đối chứng “chỉ giao snapshot cuối thay ACK”. Cần đếm lệnh thật trên từng mức và mức phơi nhiễm không được nhân đôi. |
| CL3424 | F17 | Tái hiện tín hiệu lưới khi mất ACK. Kiểm trường hợp “đóng rồi đặt lại cùng mức”. Đối chứng “ACK PLACE muộn hơn AMEND”. Cần đếm lệnh thật trên từng mức và mức phơi nhiễm không được nhân đôi. |
| CL3425 | F17 | Tái hiện tín hiệu lưới khi mất ACK. Kiểm trường hợp “đóng rồi đặt lại cùng mức”. Đối chứng “ACK CANCEL muộn hơn fill”. Cần đếm lệnh thật trên từng mức và mức phơi nhiễm không được nhân đôi. |
| CL3426 | F17 | Tái hiện tín hiệu lưới khi mất ACK. Kiểm trường hợp “đóng rồi đặt lại cùng mức”. Đối chứng “gửi lại cùng intent sau timeout”. Cần đếm lệnh thật trên từng mức và mức phơi nhiễm không được nhân đôi. |
| CL3427 | F17 | Tái hiện tín hiệu lưới khi mất ACK. Kiểm trường hợp “đóng rồi đặt lại cùng mức”. Đối chứng “đổi client ID khi thử lại”. Cần đếm lệnh thật trên từng mức và mức phơi nhiễm không được nhân đôi. |
| CL3428 | F17 | Tái hiện tín hiệu lưới khi mất ACK. Kiểm trường hợp “đóng rồi đặt lại cùng mức”. Đối chứng “chỉ giao snapshot cuối thay ACK”. Cần đếm lệnh thật trên từng mức và mức phơi nhiễm không được nhân đôi. |
| CL3429 | F17 | Tách phút trigger khỏi phút khớp. Kiểm trường hợp “stop-limit chỉ chạm ngưỡng”. Đối chứng “chạm giá khớp ở phút kế”. Cần đọc dấu vết trigger trực tiếp, nếu chỉ thấy fill phải ghi chưa chứng minh giờ kích hoạt. |
| CL3430 | F17 | Tách phút trigger khỏi phút khớp. Kiểm trường hợp “stop-limit chỉ chạm ngưỡng”. Đối chứng “đến cuối vẫn không khớp”. Cần đọc dấu vết trigger trực tiếp, nếu chỉ thấy fill phải ghi chưa chứng minh giờ kích hoạt. |
| CL3431 | F17 | Tách phút trigger khỏi phút khớp. Kiểm trường hợp “stop-limit chỉ chạm ngưỡng”. Đối chứng “nhận callback trễ qua hai phút”. Cần đọc dấu vết trigger trực tiếp, nếu chỉ thấy fill phải ghi chưa chứng minh giờ kích hoạt. |
| CL3432 | F17 | Tách phút trigger khỏi phút khớp. Kiểm trường hợp “stop-limit chỉ chạm ngưỡng”. Đối chứng “thay đổi giá khớp sau trigger”. Cần đọc dấu vết trigger trực tiếp, nếu chỉ thấy fill phải ghi chưa chứng minh giờ kích hoạt. |
| CL3433 | F17 | Tách phút trigger khỏi phút khớp. Kiểm trường hợp “stop-limit chỉ chạm ngưỡng”. Đối chứng “restore giữa trigger và fill”. Cần đọc dấu vết trigger trực tiếp, nếu chỉ thấy fill phải ghi chưa chứng minh giờ kích hoạt. |
| CL3434 | F17 | Tách phút trigger khỏi phút khớp. Kiểm trường hợp “stop-limit gap vượt giá giới hạn”. Đối chứng “chạm giá khớp ở phút kế”. Cần đọc dấu vết trigger trực tiếp, nếu chỉ thấy fill phải ghi chưa chứng minh giờ kích hoạt. |
| CL3435 | F17 | Tách phút trigger khỏi phút khớp. Kiểm trường hợp “stop-limit gap vượt giá giới hạn”. Đối chứng “đến cuối vẫn không khớp”. Cần đọc dấu vết trigger trực tiếp, nếu chỉ thấy fill phải ghi chưa chứng minh giờ kích hoạt. |
| CL3436 | F17 | Tách phút trigger khỏi phút khớp. Kiểm trường hợp “stop-limit gap vượt giá giới hạn”. Đối chứng “nhận callback trễ qua hai phút”. Cần đọc dấu vết trigger trực tiếp, nếu chỉ thấy fill phải ghi chưa chứng minh giờ kích hoạt. |
| CL3437 | F17 | Tách phút trigger khỏi phút khớp. Kiểm trường hợp “stop-limit gap vượt giá giới hạn”. Đối chứng “thay đổi giá khớp sau trigger”. Cần đọc dấu vết trigger trực tiếp, nếu chỉ thấy fill phải ghi chưa chứng minh giờ kích hoạt. |
| CL3438 | F17 | Tách phút trigger khỏi phút khớp. Kiểm trường hợp “stop-limit gap vượt giá giới hạn”. Đối chứng “restore giữa trigger và fill”. Cần đọc dấu vết trigger trực tiếp, nếu chỉ thấy fill phải ghi chưa chứng minh giờ kích hoạt. |
| CL3439 | F17 | Tách phút trigger khỏi phút khớp. Kiểm trường hợp “trailing bị xuyên khi chưa đủ size”. Đối chứng “chạm giá khớp ở phút kế”. Cần đọc dấu vết trigger trực tiếp, nếu chỉ thấy fill phải ghi chưa chứng minh giờ kích hoạt. |
| CL3440 | F17 | Tách phút trigger khỏi phút khớp. Kiểm trường hợp “trailing bị xuyên khi chưa đủ size”. Đối chứng “đến cuối vẫn không khớp”. Cần đọc dấu vết trigger trực tiếp, nếu chỉ thấy fill phải ghi chưa chứng minh giờ kích hoạt. |
| CL3441 | F17 | Tách phút trigger khỏi phút khớp. Kiểm trường hợp “trailing bị xuyên khi chưa đủ size”. Đối chứng “nhận callback trễ qua hai phút”. Cần đọc dấu vết trigger trực tiếp, nếu chỉ thấy fill phải ghi chưa chứng minh giờ kích hoạt. |
| CL3442 | F17 | Tách phút trigger khỏi phút khớp. Kiểm trường hợp “trailing bị xuyên khi chưa đủ size”. Đối chứng “thay đổi giá khớp sau trigger”. Cần đọc dấu vết trigger trực tiếp, nếu chỉ thấy fill phải ghi chưa chứng minh giờ kích hoạt. |
| CL3443 | F17 | Tách phút trigger khỏi phút khớp. Kiểm trường hợp “trailing bị xuyên khi chưa đủ size”. Đối chứng “restore giữa trigger và fill”. Cần đọc dấu vết trigger trực tiếp, nếu chỉ thấy fill phải ghi chưa chứng minh giờ kích hoạt. |
| CL3444 | F17 | Tách phút trigger khỏi phút khớp. Kiểm trường hợp “TP-limit kích hoạt trong bar thiếu depth”. Đối chứng “chạm giá khớp ở phút kế”. Cần đọc dấu vết trigger trực tiếp, nếu chỉ thấy fill phải ghi chưa chứng minh giờ kích hoạt. |
| CL3445 | F17 | Tách phút trigger khỏi phút khớp. Kiểm trường hợp “TP-limit kích hoạt trong bar thiếu depth”. Đối chứng “đến cuối vẫn không khớp”. Cần đọc dấu vết trigger trực tiếp, nếu chỉ thấy fill phải ghi chưa chứng minh giờ kích hoạt. |
| CL3446 | F17 | Tách phút trigger khỏi phút khớp. Kiểm trường hợp “TP-limit kích hoạt trong bar thiếu depth”. Đối chứng “nhận callback trễ qua hai phút”. Cần đọc dấu vết trigger trực tiếp, nếu chỉ thấy fill phải ghi chưa chứng minh giờ kích hoạt. |
| CL3447 | F17 | Tách phút trigger khỏi phút khớp. Kiểm trường hợp “TP-limit kích hoạt trong bar thiếu depth”. Đối chứng “thay đổi giá khớp sau trigger”. Cần đọc dấu vết trigger trực tiếp, nếu chỉ thấy fill phải ghi chưa chứng minh giờ kích hoạt. |
| CL3448 | F17 | Tách phút trigger khỏi phút khớp. Kiểm trường hợp “TP-limit kích hoạt trong bar thiếu depth”. Đối chứng “restore giữa trigger và fill”. Cần đọc dấu vết trigger trực tiếp, nếu chỉ thấy fill phải ghi chưa chứng minh giờ kích hoạt. |
| CL3449 | F17 | Tách phút trigger khỏi phút khớp. Kiểm trường hợp “stop bị hủy sau kích hoạt”. Đối chứng “chạm giá khớp ở phút kế”. Cần đọc dấu vết trigger trực tiếp, nếu chỉ thấy fill phải ghi chưa chứng minh giờ kích hoạt. |
| CL3450 | F17 | Tách phút trigger khỏi phút khớp. Kiểm trường hợp “stop bị hủy sau kích hoạt”. Đối chứng “đến cuối vẫn không khớp”. Cần đọc dấu vết trigger trực tiếp, nếu chỉ thấy fill phải ghi chưa chứng minh giờ kích hoạt. |
| CL3451 | F17 | Tách phút trigger khỏi phút khớp. Kiểm trường hợp “stop bị hủy sau kích hoạt”. Đối chứng “nhận callback trễ qua hai phút”. Cần đọc dấu vết trigger trực tiếp, nếu chỉ thấy fill phải ghi chưa chứng minh giờ kích hoạt. |
| CL3452 | F17 | Tách phút trigger khỏi phút khớp. Kiểm trường hợp “stop bị hủy sau kích hoạt”. Đối chứng “thay đổi giá khớp sau trigger”. Cần đọc dấu vết trigger trực tiếp, nếu chỉ thấy fill phải ghi chưa chứng minh giờ kích hoạt. |
| CL3453 | F17 | Tách phút trigger khỏi phút khớp. Kiểm trường hợp “stop bị hủy sau kích hoạt”. Đối chứng “restore giữa trigger và fill”. Cần đọc dấu vết trigger trực tiếp, nếu chỉ thấy fill phải ghi chưa chứng minh giờ kích hoạt. |
| CL3454 | F15 | Phân chia phần dư funding theo lot. Kiểm trường hợp “hai chủ giữ tỷ lệ một trên ba”. Đối chứng “bill dương lẻ một đơn vị”. Cần so tổng bill và số từng chủ, ghi quy tắc phần dư nếu có hoặc giữ quan sát. |
| CL3455 | F15 | Phân chia phần dư funding theo lot. Kiểm trường hợp “hai chủ giữ tỷ lệ một trên ba”. Đối chứng “bill âm lẻ một đơn vị”. Cần so tổng bill và số từng chủ, ghi quy tắc phần dư nếu có hoặc giữ quan sát. |
| CL3456 | F15 | Phân chia phần dư funding theo lot. Kiểm trường hợp “hai chủ giữ tỷ lệ một trên ba”. Đối chứng “đổi thứ tự số alpha”. Cần so tổng bill và số từng chủ, ghi quy tắc phần dư nếu có hoặc giữ quan sát. |
| CL3457 | F15 | Phân chia phần dư funding theo lot. Kiểm trường hợp “hai chủ giữ tỷ lệ một trên ba”. Đối chứng “correction đổi dấu bill”. Cần so tổng bill và số từng chủ, ghi quy tắc phần dư nếu có hoặc giữ quan sát. |
| CL3458 | F15 | Phân chia phần dư funding theo lot. Kiểm trường hợp “hai chủ giữ tỷ lệ một trên ba”. Đối chứng “thử lại đúng bản ghi đã post”. Cần so tổng bill và số từng chủ, ghi quy tắc phần dư nếu có hoặc giữ quan sát. |
| CL3459 | F15 | Phân chia phần dư funding theo lot. Kiểm trường hợp “ba chủ bằng nhau”. Đối chứng “bill dương lẻ một đơn vị”. Cần so tổng bill và số từng chủ, ghi quy tắc phần dư nếu có hoặc giữ quan sát. |
| CL3460 | F15 | Phân chia phần dư funding theo lot. Kiểm trường hợp “ba chủ bằng nhau”. Đối chứng “bill âm lẻ một đơn vị”. Cần so tổng bill và số từng chủ, ghi quy tắc phần dư nếu có hoặc giữ quan sát. |
| CL3461 | F15 | Phân chia phần dư funding theo lot. Kiểm trường hợp “ba chủ bằng nhau”. Đối chứng “đổi thứ tự số alpha”. Cần so tổng bill và số từng chủ, ghi quy tắc phần dư nếu có hoặc giữ quan sát. |
| CL3462 | F15 | Phân chia phần dư funding theo lot. Kiểm trường hợp “ba chủ bằng nhau”. Đối chứng “correction đổi dấu bill”. Cần so tổng bill và số từng chủ, ghi quy tắc phần dư nếu có hoặc giữ quan sát. |
| CL3463 | F15 | Phân chia phần dư funding theo lot. Kiểm trường hợp “ba chủ bằng nhau”. Đối chứng “thử lại đúng bản ghi đã post”. Cần so tổng bill và số từng chủ, ghi quy tắc phần dư nếu có hoặc giữ quan sát. |
| CL3464 | F15 | Phân chia phần dư funding theo lot. Kiểm trường hợp “một chủ vừa giảm nửa”. Đối chứng “bill dương lẻ một đơn vị”. Cần so tổng bill và số từng chủ, ghi quy tắc phần dư nếu có hoặc giữ quan sát. |
| CL3465 | F15 | Phân chia phần dư funding theo lot. Kiểm trường hợp “một chủ vừa giảm nửa”. Đối chứng “bill âm lẻ một đơn vị”. Cần so tổng bill và số từng chủ, ghi quy tắc phần dư nếu có hoặc giữ quan sát. |
| CL3466 | F15 | Phân chia phần dư funding theo lot. Kiểm trường hợp “một chủ vừa giảm nửa”. Đối chứng “đổi thứ tự số alpha”. Cần so tổng bill và số từng chủ, ghi quy tắc phần dư nếu có hoặc giữ quan sát. |
| CL3467 | F15 | Phân chia phần dư funding theo lot. Kiểm trường hợp “một chủ vừa giảm nửa”. Đối chứng “correction đổi dấu bill”. Cần so tổng bill và số từng chủ, ghi quy tắc phần dư nếu có hoặc giữ quan sát. |
| CL3468 | F15 | Phân chia phần dư funding theo lot. Kiểm trường hợp “một chủ vừa giảm nửa”. Đối chứng “thử lại đúng bản ghi đã post”. Cần so tổng bill và số từng chủ, ghi quy tắc phần dư nếu có hoặc giữ quan sát. |
| CL3469 | F15 | Phân chia phần dư funding theo lot. Kiểm trường hợp “chuyển quyền toàn bộ sau fixing”. Đối chứng “bill dương lẻ một đơn vị”. Cần so tổng bill và số từng chủ, ghi quy tắc phần dư nếu có hoặc giữ quan sát. |
| CL3470 | F15 | Phân chia phần dư funding theo lot. Kiểm trường hợp “chuyển quyền toàn bộ sau fixing”. Đối chứng “bill âm lẻ một đơn vị”. Cần so tổng bill và số từng chủ, ghi quy tắc phần dư nếu có hoặc giữ quan sát. |
| CL3471 | F15 | Phân chia phần dư funding theo lot. Kiểm trường hợp “chuyển quyền toàn bộ sau fixing”. Đối chứng “đổi thứ tự số alpha”. Cần so tổng bill và số từng chủ, ghi quy tắc phần dư nếu có hoặc giữ quan sát. |
| CL3472 | F15 | Phân chia phần dư funding theo lot. Kiểm trường hợp “chuyển quyền toàn bộ sau fixing”. Đối chứng “correction đổi dấu bill”. Cần so tổng bill và số từng chủ, ghi quy tắc phần dư nếu có hoặc giữ quan sát. |
| CL3473 | F15 | Phân chia phần dư funding theo lot. Kiểm trường hợp “chuyển quyền toàn bộ sau fixing”. Đối chứng “thử lại đúng bản ghi đã post”. Cần so tổng bill và số từng chủ, ghi quy tắc phần dư nếu có hoặc giữ quan sát. |
| CL3474 | F15 | Phân chia phần dư funding theo lot. Kiểm trường hợp “giữ hai phía cùng instrument”. Đối chứng “bill dương lẻ một đơn vị”. Cần so tổng bill và số từng chủ, ghi quy tắc phần dư nếu có hoặc giữ quan sát. |
| CL3475 | F15 | Phân chia phần dư funding theo lot. Kiểm trường hợp “giữ hai phía cùng instrument”. Đối chứng “bill âm lẻ một đơn vị”. Cần so tổng bill và số từng chủ, ghi quy tắc phần dư nếu có hoặc giữ quan sát. |
| CL3476 | F15 | Phân chia phần dư funding theo lot. Kiểm trường hợp “giữ hai phía cùng instrument”. Đối chứng “đổi thứ tự số alpha”. Cần so tổng bill và số từng chủ, ghi quy tắc phần dư nếu có hoặc giữ quan sát. |
| CL3477 | F15 | Phân chia phần dư funding theo lot. Kiểm trường hợp “giữ hai phía cùng instrument”. Đối chứng “correction đổi dấu bill”. Cần so tổng bill và số từng chủ, ghi quy tắc phần dư nếu có hoặc giữ quan sát. |
| CL3478 | F15 | Phân chia phần dư funding theo lot. Kiểm trường hợp “giữ hai phía cùng instrument”. Đối chứng “thử lại đúng bản ghi đã post”. Cần so tổng bill và số từng chủ, ghi quy tắc phần dư nếu có hoặc giữ quan sát. |
| CL3479 | F10 | Guard phí và FX trên đường từ chối. Kiểm trường hợp “phí chưa xác định đồng”. Đối chứng “ví đủ tiền không rebate”. Cần so lý do reject với FX đầy đủ và thay từng biến, không gán lỗi rebate do thiếu FX. |
| CL3480 | F10 | Guard phí và FX trên đường từ chối. Kiểm trường hợp “phí chưa xác định đồng”. Đối chứng “ví đủ tiền có rebate”. Cần so lý do reject với FX đầy đủ và thay từng biến, không gán lỗi rebate do thiếu FX. |
| CL3481 | F10 | Guard phí và FX trên đường từ chối. Kiểm trường hợp “phí chưa xác định đồng”. Đối chứng “ví thiếu phí đúng một đơn vị”. Cần so lý do reject với FX đầy đủ và thay từng biến, không gán lỗi rebate do thiếu FX. |
| CL3482 | F10 | Guard phí và FX trên đường từ chối. Kiểm trường hợp “phí chưa xác định đồng”. Đối chứng “ví không cần vay khi thoát”. Cần so lý do reject với FX đầy đủ và thay từng biến, không gán lỗi rebate do thiếu FX. |
| CL3483 | F10 | Guard phí và FX trên đường từ chối. Kiểm trường hợp “phí chưa xác định đồng”. Đối chứng “ví đủ sau một credit hợp lệ”. Cần so lý do reject với FX đầy đủ và thay từng biến, không gán lỗi rebate do thiếu FX. |
| CL3484 | F10 | Guard phí và FX trên đường từ chối. Kiểm trường hợp “rate FX bằng zero”. Đối chứng “ví đủ tiền không rebate”. Cần so lý do reject với FX đầy đủ và thay từng biến, không gán lỗi rebate do thiếu FX. |
| CL3485 | F10 | Guard phí và FX trên đường từ chối. Kiểm trường hợp “rate FX bằng zero”. Đối chứng “ví đủ tiền có rebate”. Cần so lý do reject với FX đầy đủ và thay từng biến, không gán lỗi rebate do thiếu FX. |
| CL3486 | F10 | Guard phí và FX trên đường từ chối. Kiểm trường hợp “rate FX bằng zero”. Đối chứng “ví thiếu phí đúng một đơn vị”. Cần so lý do reject với FX đầy đủ và thay từng biến, không gán lỗi rebate do thiếu FX. |
| CL3487 | F10 | Guard phí và FX trên đường từ chối. Kiểm trường hợp “rate FX bằng zero”. Đối chứng “ví không cần vay khi thoát”. Cần so lý do reject với FX đầy đủ và thay từng biến, không gán lỗi rebate do thiếu FX. |
| CL3488 | F10 | Guard phí và FX trên đường từ chối. Kiểm trường hợp “rate FX bằng zero”. Đối chứng “ví đủ sau một credit hợp lệ”. Cần so lý do reject với FX đầy đủ và thay từng biến, không gán lỗi rebate do thiếu FX. |
| CL3489 | F10 | Guard phí và FX trên đường từ chối. Kiểm trường hợp “thiếu rate từ ví không dùng”. Đối chứng “ví đủ tiền không rebate”. Cần so lý do reject với FX đầy đủ và thay từng biến, không gán lỗi rebate do thiếu FX. |
| CL3490 | F10 | Guard phí và FX trên đường từ chối. Kiểm trường hợp “thiếu rate từ ví không dùng”. Đối chứng “ví đủ tiền có rebate”. Cần so lý do reject với FX đầy đủ và thay từng biến, không gán lỗi rebate do thiếu FX. |
| CL3491 | F10 | Guard phí và FX trên đường từ chối. Kiểm trường hợp “thiếu rate từ ví không dùng”. Đối chứng “ví thiếu phí đúng một đơn vị”. Cần so lý do reject với FX đầy đủ và thay từng biến, không gán lỗi rebate do thiếu FX. |
| CL3492 | F10 | Guard phí và FX trên đường từ chối. Kiểm trường hợp “thiếu rate từ ví không dùng”. Đối chứng “ví không cần vay khi thoát”. Cần so lý do reject với FX đầy đủ và thay từng biến, không gán lỗi rebate do thiếu FX. |
| CL3493 | F10 | Guard phí và FX trên đường từ chối. Kiểm trường hợp “thiếu rate từ ví không dùng”. Đối chứng “ví đủ sau một credit hợp lệ”. Cần so lý do reject với FX đầy đủ và thay từng biến, không gán lỗi rebate do thiếu FX. |
| CL3494 | F10 | Guard phí và FX trên đường từ chối. Kiểm trường hợp “rate quá hạn ở thời điểm post”. Đối chứng “ví đủ tiền không rebate”. Cần so lý do reject với FX đầy đủ và thay từng biến, không gán lỗi rebate do thiếu FX. |
| CL3495 | F10 | Guard phí và FX trên đường từ chối. Kiểm trường hợp “rate quá hạn ở thời điểm post”. Đối chứng “ví đủ tiền có rebate”. Cần so lý do reject với FX đầy đủ và thay từng biến, không gán lỗi rebate do thiếu FX. |
| CL3496 | F10 | Guard phí và FX trên đường từ chối. Kiểm trường hợp “rate quá hạn ở thời điểm post”. Đối chứng “ví thiếu phí đúng một đơn vị”. Cần so lý do reject với FX đầy đủ và thay từng biến, không gán lỗi rebate do thiếu FX. |
| CL3497 | F10 | Guard phí và FX trên đường từ chối. Kiểm trường hợp “rate quá hạn ở thời điểm post”. Đối chứng “ví không cần vay khi thoát”. Cần so lý do reject với FX đầy đủ và thay từng biến, không gán lỗi rebate do thiếu FX. |
| CL3498 | F10 | Guard phí và FX trên đường từ chối. Kiểm trường hợp “rate quá hạn ở thời điểm post”. Đối chứng “ví đủ sau một credit hợp lệ”. Cần so lý do reject với FX đầy đủ và thay từng biến, không gán lỗi rebate do thiếu FX. |
| CL3499 | F10 | Guard phí và FX trên đường từ chối. Kiểm trường hợp “rate có đúng hai giá cùng ns”. Đối chứng “ví đủ tiền không rebate”. Cần so lý do reject với FX đầy đủ và thay từng biến, không gán lỗi rebate do thiếu FX. |
| CL3500 | F10 | Guard phí và FX trên đường từ chối. Kiểm trường hợp “rate có đúng hai giá cùng ns”. Đối chứng “ví đủ tiền có rebate”. Cần so lý do reject với FX đầy đủ và thay từng biến, không gán lỗi rebate do thiếu FX. |
| CL3501 | F10 | Guard phí và FX trên đường từ chối. Kiểm trường hợp “rate có đúng hai giá cùng ns”. Đối chứng “ví thiếu phí đúng một đơn vị”. Cần so lý do reject với FX đầy đủ và thay từng biến, không gán lỗi rebate do thiếu FX. |
| CL3502 | F10 | Guard phí và FX trên đường từ chối. Kiểm trường hợp “rate có đúng hai giá cùng ns”. Đối chứng “ví không cần vay khi thoát”. Cần so lý do reject với FX đầy đủ và thay từng biến, không gán lỗi rebate do thiếu FX. |
| CL3503 | F10 | Guard phí và FX trên đường từ chối. Kiểm trường hợp “rate có đúng hai giá cùng ns”. Đối chứng “ví đủ sau một credit hợp lệ”. Cần so lý do reject với FX đầy đủ và thay từng biến, không gán lỗi rebate do thiếu FX. |
| CL3504 | F18 | Thứ tự cưỡng chế khi nhiều rủi ro. Kiểm trường hợp “hai mã đồng thời breach”. Đối chứng “mandate đầu không khớp”. Cần xác định quyền dùng depth sau từng lần đánh giá lại và cấm đóng quá tồn. |
| CL3505 | F18 | Thứ tự cưỡng chế khi nhiều rủi ro. Kiểm trường hợp “hai mã đồng thời breach”. Đối chứng “mandate đầu giải cứu cả pool”. Cần xác định quyền dùng depth sau từng lần đánh giá lại và cấm đóng quá tồn. |
| CL3506 | F18 | Thứ tự cưỡng chế khi nhiều rủi ro. Kiểm trường hợp “hai mã đồng thời breach”. Đối chứng “mandate đầu chỉ giảm mức thiếu”. Cần xác định quyền dùng depth sau từng lần đánh giá lại và cấm đóng quá tồn. |
| CL3507 | F18 | Thứ tự cưỡng chế khi nhiều rủi ro. Kiểm trường hợp “hai mã đồng thời breach”. Đối chứng “phí được ghi giữa hai mandate”. Cần xác định quyền dùng depth sau từng lần đánh giá lại và cấm đóng quá tồn. |
| CL3508 | F18 | Thứ tự cưỡng chế khi nhiều rủi ro. Kiểm trường hợp “hai mã đồng thời breach”. Đối chứng “trùng ACK mandate đầu”. Cần xác định quyền dùng depth sau từng lần đánh giá lại và cấm đóng quá tồn. |
| CL3509 | F18 | Thứ tự cưỡng chế khi nhiều rủi ro. Kiểm trường hợp “một mã đã bị freeze”. Đối chứng “mandate đầu không khớp”. Cần xác định quyền dùng depth sau từng lần đánh giá lại và cấm đóng quá tồn. |
| CL3510 | F18 | Thứ tự cưỡng chế khi nhiều rủi ro. Kiểm trường hợp “một mã đã bị freeze”. Đối chứng “mandate đầu giải cứu cả pool”. Cần xác định quyền dùng depth sau từng lần đánh giá lại và cấm đóng quá tồn. |
| CL3511 | F18 | Thứ tự cưỡng chế khi nhiều rủi ro. Kiểm trường hợp “một mã đã bị freeze”. Đối chứng “mandate đầu chỉ giảm mức thiếu”. Cần xác định quyền dùng depth sau từng lần đánh giá lại và cấm đóng quá tồn. |
| CL3512 | F18 | Thứ tự cưỡng chế khi nhiều rủi ro. Kiểm trường hợp “một mã đã bị freeze”. Đối chứng “phí được ghi giữa hai mandate”. Cần xác định quyền dùng depth sau từng lần đánh giá lại và cấm đóng quá tồn. |
| CL3513 | F18 | Thứ tự cưỡng chế khi nhiều rủi ro. Kiểm trường hợp “một mã đã bị freeze”. Đối chứng “trùng ACK mandate đầu”. Cần xác định quyền dùng depth sau từng lần đánh giá lại và cấm đóng quá tồn. |
| CL3514 | F18 | Thứ tự cưỡng chế khi nhiều rủi ro. Kiểm trường hợp “một phía có bracket”. Đối chứng “mandate đầu không khớp”. Cần xác định quyền dùng depth sau từng lần đánh giá lại và cấm đóng quá tồn. |
| CL3515 | F18 | Thứ tự cưỡng chế khi nhiều rủi ro. Kiểm trường hợp “một phía có bracket”. Đối chứng “mandate đầu giải cứu cả pool”. Cần xác định quyền dùng depth sau từng lần đánh giá lại và cấm đóng quá tồn. |
| CL3516 | F18 | Thứ tự cưỡng chế khi nhiều rủi ro. Kiểm trường hợp “một phía có bracket”. Đối chứng “mandate đầu chỉ giảm mức thiếu”. Cần xác định quyền dùng depth sau từng lần đánh giá lại và cấm đóng quá tồn. |
| CL3517 | F18 | Thứ tự cưỡng chế khi nhiều rủi ro. Kiểm trường hợp “một phía có bracket”. Đối chứng “phí được ghi giữa hai mandate”. Cần xác định quyền dùng depth sau từng lần đánh giá lại và cấm đóng quá tồn. |
| CL3518 | F18 | Thứ tự cưỡng chế khi nhiều rủi ro. Kiểm trường hợp “một phía có bracket”. Đối chứng “trùng ACK mandate đầu”. Cần xác định quyền dùng depth sau từng lần đánh giá lại và cấm đóng quá tồn. |
| CL3519 | F18 | Thứ tự cưỡng chế khi nhiều rủi ro. Kiểm trường hợp “ví phụ đang âm”. Đối chứng “mandate đầu không khớp”. Cần xác định quyền dùng depth sau từng lần đánh giá lại và cấm đóng quá tồn. |
| CL3520 | F18 | Thứ tự cưỡng chế khi nhiều rủi ro. Kiểm trường hợp “ví phụ đang âm”. Đối chứng “mandate đầu giải cứu cả pool”. Cần xác định quyền dùng depth sau từng lần đánh giá lại và cấm đóng quá tồn. |
| CL3521 | F18 | Thứ tự cưỡng chế khi nhiều rủi ro. Kiểm trường hợp “ví phụ đang âm”. Đối chứng “mandate đầu chỉ giảm mức thiếu”. Cần xác định quyền dùng depth sau từng lần đánh giá lại và cấm đóng quá tồn. |
| CL3522 | F18 | Thứ tự cưỡng chế khi nhiều rủi ro. Kiểm trường hợp “ví phụ đang âm”. Đối chứng “phí được ghi giữa hai mandate”. Cần xác định quyền dùng depth sau từng lần đánh giá lại và cấm đóng quá tồn. |
| CL3523 | F18 | Thứ tự cưỡng chế khi nhiều rủi ro. Kiểm trường hợp “ví phụ đang âm”. Đối chứng “trùng ACK mandate đầu”. Cần xác định quyền dùng depth sau từng lần đánh giá lại và cấm đóng quá tồn. |
| CL3524 | F18 | Thứ tự cưỡng chế khi nhiều rủi ro. Kiểm trường hợp “phí có thể tự tạo breach”. Đối chứng “mandate đầu không khớp”. Cần xác định quyền dùng depth sau từng lần đánh giá lại và cấm đóng quá tồn. |
| CL3525 | F18 | Thứ tự cưỡng chế khi nhiều rủi ro. Kiểm trường hợp “phí có thể tự tạo breach”. Đối chứng “mandate đầu giải cứu cả pool”. Cần xác định quyền dùng depth sau từng lần đánh giá lại và cấm đóng quá tồn. |
| CL3526 | F18 | Thứ tự cưỡng chế khi nhiều rủi ro. Kiểm trường hợp “phí có thể tự tạo breach”. Đối chứng “mandate đầu chỉ giảm mức thiếu”. Cần xác định quyền dùng depth sau từng lần đánh giá lại và cấm đóng quá tồn. |
| CL3527 | F18 | Thứ tự cưỡng chế khi nhiều rủi ro. Kiểm trường hợp “phí có thể tự tạo breach”. Đối chứng “phí được ghi giữa hai mandate”. Cần xác định quyền dùng depth sau từng lần đánh giá lại và cấm đóng quá tồn. |
| CL3528 | F18 | Thứ tự cưỡng chế khi nhiều rủi ro. Kiểm trường hợp “phí có thể tự tạo breach”. Đối chứng “trùng ACK mandate đầu”. Cần xác định quyền dùng depth sau từng lần đánh giá lại và cấm đóng quá tồn. |
| CL3529 | F16 | Thuật toán chia lệnh trước giới hạn. Kiểm trường hợp “chia đều theo thời gian”. Đối chứng “khối lượng tương lai bị đảo”. Cần so tổng lượng đã đặt còn sống và đã khớp với cap cha, chỉ dùng profile có thật. |
| CL3530 | F16 | Thuật toán chia lệnh trước giới hạn. Kiểm trường hợp “chia đều theo thời gian”. Đối chứng “hủy cha khi con đang chờ”. Cần so tổng lượng đã đặt còn sống và đã khớp với cap cha, chỉ dùng profile có thật. |
| CL3531 | F16 | Thuật toán chia lệnh trước giới hạn. Kiểm trường hợp “chia đều theo thời gian”. Đối chứng “con đầu bị reject”. Cần so tổng lượng đã đặt còn sống và đã khớp với cap cha, chỉ dùng profile có thật. |
| CL3532 | F16 | Thuật toán chia lệnh trước giới hạn. Kiểm trường hợp “chia đều theo thời gian”. Đối chứng “con đầu khớp vượt tỷ lệ dự tính”. Cần so tổng lượng đã đặt còn sống và đã khớp với cap cha, chỉ dùng profile có thật. |
| CL3533 | F16 | Thuật toán chia lệnh trước giới hạn. Kiểm trường hợp “chia đều theo thời gian”. Đối chứng “gửi lại lịch khi restore”. Cần so tổng lượng đã đặt còn sống và đã khớp với cap cha, chỉ dùng profile có thật. |
| CL3534 | F16 | Thuật toán chia lệnh trước giới hạn. Kiểm trường hợp “chia theo volume đã biết”. Đối chứng “khối lượng tương lai bị đảo”. Cần so tổng lượng đã đặt còn sống và đã khớp với cap cha, chỉ dùng profile có thật. |
| CL3535 | F16 | Thuật toán chia lệnh trước giới hạn. Kiểm trường hợp “chia theo volume đã biết”. Đối chứng “hủy cha khi con đang chờ”. Cần so tổng lượng đã đặt còn sống và đã khớp với cap cha, chỉ dùng profile có thật. |
| CL3536 | F16 | Thuật toán chia lệnh trước giới hạn. Kiểm trường hợp “chia theo volume đã biết”. Đối chứng “con đầu bị reject”. Cần so tổng lượng đã đặt còn sống và đã khớp với cap cha, chỉ dùng profile có thật. |
| CL3537 | F16 | Thuật toán chia lệnh trước giới hạn. Kiểm trường hợp “chia theo volume đã biết”. Đối chứng “con đầu khớp vượt tỷ lệ dự tính”. Cần so tổng lượng đã đặt còn sống và đã khớp với cap cha, chỉ dùng profile có thật. |
| CL3538 | F16 | Thuật toán chia lệnh trước giới hạn. Kiểm trường hợp “chia theo volume đã biết”. Đối chứng “gửi lại lịch khi restore”. Cần so tổng lượng đã đặt còn sống và đã khớp với cap cha, chỉ dùng profile có thật. |
| CL3539 | F16 | Thuật toán chia lệnh trước giới hạn. Kiểm trường hợp “giữ tỷ lệ tham gia”. Đối chứng “khối lượng tương lai bị đảo”. Cần so tổng lượng đã đặt còn sống và đã khớp với cap cha, chỉ dùng profile có thật. |
| CL3540 | F16 | Thuật toán chia lệnh trước giới hạn. Kiểm trường hợp “giữ tỷ lệ tham gia”. Đối chứng “hủy cha khi con đang chờ”. Cần so tổng lượng đã đặt còn sống và đã khớp với cap cha, chỉ dùng profile có thật. |
| CL3541 | F16 | Thuật toán chia lệnh trước giới hạn. Kiểm trường hợp “giữ tỷ lệ tham gia”. Đối chứng “con đầu bị reject”. Cần so tổng lượng đã đặt còn sống và đã khớp với cap cha, chỉ dùng profile có thật. |
| CL3542 | F16 | Thuật toán chia lệnh trước giới hạn. Kiểm trường hợp “giữ tỷ lệ tham gia”. Đối chứng “con đầu khớp vượt tỷ lệ dự tính”. Cần so tổng lượng đã đặt còn sống và đã khớp với cap cha, chỉ dùng profile có thật. |
| CL3543 | F16 | Thuật toán chia lệnh trước giới hạn. Kiểm trường hợp “giữ tỷ lệ tham gia”. Đối chứng “gửi lại lịch khi restore”. Cần so tổng lượng đã đặt còn sống và đã khớp với cap cha, chỉ dùng profile có thật. |
| CL3544 | F16 | Thuật toán chia lệnh trước giới hạn. Kiểm trường hợp “đuổi giá có giá trần”. Đối chứng “khối lượng tương lai bị đảo”. Cần so tổng lượng đã đặt còn sống và đã khớp với cap cha, chỉ dùng profile có thật. |
| CL3545 | F16 | Thuật toán chia lệnh trước giới hạn. Kiểm trường hợp “đuổi giá có giá trần”. Đối chứng “hủy cha khi con đang chờ”. Cần so tổng lượng đã đặt còn sống và đã khớp với cap cha, chỉ dùng profile có thật. |
| CL3546 | F16 | Thuật toán chia lệnh trước giới hạn. Kiểm trường hợp “đuổi giá có giá trần”. Đối chứng “con đầu bị reject”. Cần so tổng lượng đã đặt còn sống và đã khớp với cap cha, chỉ dùng profile có thật. |
| CL3547 | F16 | Thuật toán chia lệnh trước giới hạn. Kiểm trường hợp “đuổi giá có giá trần”. Đối chứng “con đầu khớp vượt tỷ lệ dự tính”. Cần so tổng lượng đã đặt còn sống và đã khớp với cap cha, chỉ dùng profile có thật. |
| CL3548 | F16 | Thuật toán chia lệnh trước giới hạn. Kiểm trường hợp “đuổi giá có giá trần”. Đối chứng “gửi lại lịch khi restore”. Cần so tổng lượng đã đặt còn sống và đã khớp với cap cha, chỉ dùng profile có thật. |
| CL3549 | F16 | Thuật toán chia lệnh trước giới hạn. Kiểm trường hợp “rải lệnh con theo mức giá”. Đối chứng “khối lượng tương lai bị đảo”. Cần so tổng lượng đã đặt còn sống và đã khớp với cap cha, chỉ dùng profile có thật. |
| CL3550 | F16 | Thuật toán chia lệnh trước giới hạn. Kiểm trường hợp “rải lệnh con theo mức giá”. Đối chứng “hủy cha khi con đang chờ”. Cần so tổng lượng đã đặt còn sống và đã khớp với cap cha, chỉ dùng profile có thật. |
| CL3551 | F16 | Thuật toán chia lệnh trước giới hạn. Kiểm trường hợp “rải lệnh con theo mức giá”. Đối chứng “con đầu bị reject”. Cần so tổng lượng đã đặt còn sống và đã khớp với cap cha, chỉ dùng profile có thật. |
| CL3552 | F16 | Thuật toán chia lệnh trước giới hạn. Kiểm trường hợp “rải lệnh con theo mức giá”. Đối chứng “con đầu khớp vượt tỷ lệ dự tính”. Cần so tổng lượng đã đặt còn sống và đã khớp với cap cha, chỉ dùng profile có thật. |
| CL3553 | F16 | Thuật toán chia lệnh trước giới hạn. Kiểm trường hợp “rải lệnh con theo mức giá”. Đối chứng “gửi lại lịch khi restore”. Cần so tổng lượng đã đặt còn sống và đã khớp với cap cha, chỉ dùng profile có thật. |
| CL3554 | F19 | Khôi phục quyền nhập sau lỗi kiểm tra. Kiểm trường hợp “sai timestamp một hàng”. Đối chứng “so hash trạng thái trước và sau lỗi”. Cần phân biệt lỗi terminal với từ chối có thể thử lại, đối soát cả ID đã tiêu. |
| CL3555 | F19 | Khôi phục quyền nhập sau lỗi kiểm tra. Kiểm trường hợp “sai timestamp một hàng”. Đối chứng “đưa lại đúng một hàng đã sửa”. Cần phân biệt lỗi terminal với từ chối có thể thử lại, đối soát cả ID đã tiêu. |
| CL3556 | F19 | Khôi phục quyền nhập sau lỗi kiểm tra. Kiểm trường hợp “sai timestamp một hàng”. Đối chứng “gửi operation mới cùng correlation”. Cần phân biệt lỗi terminal với từ chối có thể thử lại, đối soát cả ID đã tiêu. |
| CL3557 | F19 | Khôi phục quyền nhập sau lỗi kiểm tra. Kiểm trường hợp “sai timestamp một hàng”. Đối chứng “chuyển chủ ngay sau khi bị từ chối”. Cần phân biệt lỗi terminal với từ chối có thể thử lại, đối soát cả ID đã tiêu. |
| CL3558 | F19 | Khôi phục quyền nhập sau lỗi kiểm tra. Kiểm trường hợp “sai timestamp một hàng”. Đối chứng “đọc terminal rồi khởi tạo phiên khác”. Cần phân biệt lỗi terminal với từ chối có thể thử lại, đối soát cả ID đã tiêu. |
| CL3559 | F19 | Khôi phục quyền nhập sau lỗi kiểm tra. Kiểm trường hợp “thiếu cha của correction”. Đối chứng “so hash trạng thái trước và sau lỗi”. Cần phân biệt lỗi terminal với từ chối có thể thử lại, đối soát cả ID đã tiêu. |
| CL3560 | F19 | Khôi phục quyền nhập sau lỗi kiểm tra. Kiểm trường hợp “thiếu cha của correction”. Đối chứng “đưa lại đúng một hàng đã sửa”. Cần phân biệt lỗi terminal với từ chối có thể thử lại, đối soát cả ID đã tiêu. |
| CL3561 | F19 | Khôi phục quyền nhập sau lỗi kiểm tra. Kiểm trường hợp “thiếu cha của correction”. Đối chứng “gửi operation mới cùng correlation”. Cần phân biệt lỗi terminal với từ chối có thể thử lại, đối soát cả ID đã tiêu. |
| CL3562 | F19 | Khôi phục quyền nhập sau lỗi kiểm tra. Kiểm trường hợp “thiếu cha của correction”. Đối chứng “chuyển chủ ngay sau khi bị từ chối”. Cần phân biệt lỗi terminal với từ chối có thể thử lại, đối soát cả ID đã tiêu. |
| CL3563 | F19 | Khôi phục quyền nhập sau lỗi kiểm tra. Kiểm trường hợp “thiếu cha của correction”. Đối chứng “đọc terminal rồi khởi tạo phiên khác”. Cần phân biệt lỗi terminal với từ chối có thể thử lại, đối soát cả ID đã tiêu. |
| CL3564 | F19 | Khôi phục quyền nhập sau lỗi kiểm tra. Kiểm trường hợp “sai đơn vị tiền”. Đối chứng “so hash trạng thái trước và sau lỗi”. Cần phân biệt lỗi terminal với từ chối có thể thử lại, đối soát cả ID đã tiêu. |
| CL3565 | F19 | Khôi phục quyền nhập sau lỗi kiểm tra. Kiểm trường hợp “sai đơn vị tiền”. Đối chứng “đưa lại đúng một hàng đã sửa”. Cần phân biệt lỗi terminal với từ chối có thể thử lại, đối soát cả ID đã tiêu. |
| CL3566 | F19 | Khôi phục quyền nhập sau lỗi kiểm tra. Kiểm trường hợp “sai đơn vị tiền”. Đối chứng “gửi operation mới cùng correlation”. Cần phân biệt lỗi terminal với từ chối có thể thử lại, đối soát cả ID đã tiêu. |
| CL3567 | F19 | Khôi phục quyền nhập sau lỗi kiểm tra. Kiểm trường hợp “sai đơn vị tiền”. Đối chứng “chuyển chủ ngay sau khi bị từ chối”. Cần phân biệt lỗi terminal với từ chối có thể thử lại, đối soát cả ID đã tiêu. |
| CL3568 | F19 | Khôi phục quyền nhập sau lỗi kiểm tra. Kiểm trường hợp “sai đơn vị tiền”. Đối chứng “đọc terminal rồi khởi tạo phiên khác”. Cần phân biệt lỗi terminal với từ chối có thể thử lại, đối soát cả ID đã tiêu. |
| CL3569 | F19 | Khôi phục quyền nhập sau lỗi kiểm tra. Kiểm trường hợp “trùng số trong chính packet”. Đối chứng “so hash trạng thái trước và sau lỗi”. Cần phân biệt lỗi terminal với từ chối có thể thử lại, đối soát cả ID đã tiêu. |
| CL3570 | F19 | Khôi phục quyền nhập sau lỗi kiểm tra. Kiểm trường hợp “trùng số trong chính packet”. Đối chứng “đưa lại đúng một hàng đã sửa”. Cần phân biệt lỗi terminal với từ chối có thể thử lại, đối soát cả ID đã tiêu. |
| CL3571 | F19 | Khôi phục quyền nhập sau lỗi kiểm tra. Kiểm trường hợp “trùng số trong chính packet”. Đối chứng “gửi operation mới cùng correlation”. Cần phân biệt lỗi terminal với từ chối có thể thử lại, đối soát cả ID đã tiêu. |
| CL3572 | F19 | Khôi phục quyền nhập sau lỗi kiểm tra. Kiểm trường hợp “trùng số trong chính packet”. Đối chứng “chuyển chủ ngay sau khi bị từ chối”. Cần phân biệt lỗi terminal với từ chối có thể thử lại, đối soát cả ID đã tiêu. |
| CL3573 | F19 | Khôi phục quyền nhập sau lỗi kiểm tra. Kiểm trường hợp “trùng số trong chính packet”. Đối chứng “đọc terminal rồi khởi tạo phiên khác”. Cần phân biệt lỗi terminal với từ chối có thể thử lại, đối soát cả ID đã tiêu. |
| CL3574 | F19 | Khôi phục quyền nhập sau lỗi kiểm tra. Kiểm trường hợp “trùng số với lịch sử xa”. Đối chứng “so hash trạng thái trước và sau lỗi”. Cần phân biệt lỗi terminal với từ chối có thể thử lại, đối soát cả ID đã tiêu. |
| CL3575 | F19 | Khôi phục quyền nhập sau lỗi kiểm tra. Kiểm trường hợp “trùng số với lịch sử xa”. Đối chứng “đưa lại đúng một hàng đã sửa”. Cần phân biệt lỗi terminal với từ chối có thể thử lại, đối soát cả ID đã tiêu. |
| CL3576 | F19 | Khôi phục quyền nhập sau lỗi kiểm tra. Kiểm trường hợp “trùng số với lịch sử xa”. Đối chứng “gửi operation mới cùng correlation”. Cần phân biệt lỗi terminal với từ chối có thể thử lại, đối soát cả ID đã tiêu. |
| CL3577 | F19 | Khôi phục quyền nhập sau lỗi kiểm tra. Kiểm trường hợp “trùng số với lịch sử xa”. Đối chứng “chuyển chủ ngay sau khi bị từ chối”. Cần phân biệt lỗi terminal với từ chối có thể thử lại, đối soát cả ID đã tiêu. |
| CL3578 | F19 | Khôi phục quyền nhập sau lỗi kiểm tra. Kiểm trường hợp “trùng số với lịch sử xa”. Đối chứng “đọc terminal rồi khởi tạo phiên khác”. Cần phân biệt lỗi terminal với từ chối có thể thử lại, đối soát cả ID đã tiêu. |
| CL3579 | F20 | Tách lỗi report với dữ liệu không hỗ trợ. Kiểm trường hợp “carry mark còn hiệu lực”. Đối chứng “giữ order đổi riêng source”. Cần lưu reason và trạng thái unavailable, invalid hoặc available cùng bút toán gốc. |
| CL3580 | F20 | Tách lỗi report với dữ liệu không hỗ trợ. Kiểm trường hợp “carry mark còn hiệu lực”. Đối chứng “giữ source đổi riêng operation”. Cần lưu reason và trạng thái unavailable, invalid hoặc available cùng bút toán gốc. |
| CL3581 | F20 | Tách lỗi report với dữ liệu không hỗ trợ. Kiểm trường hợp “carry mark còn hiệu lực”. Đối chứng “đơn giản hóa về một ví”. Cần lưu reason và trạng thái unavailable, invalid hoặc available cùng bút toán gốc. |
| CL3582 | F20 | Tách lỗi report với dữ liệu không hỗ trợ. Kiểm trường hợp “carry mark còn hiệu lực”. Đối chứng “đọc trước và sau FX basis”. Cần lưu reason và trạng thái unavailable, invalid hoặc available cùng bút toán gốc. |
| CL3583 | F20 | Tách lỗi report với dữ liệu không hỗ trợ. Kiểm trường hợp “carry mark còn hiệu lực”. Đối chứng “so với plan khác cùng semantics”. Cần lưu reason và trạng thái unavailable, invalid hoặc available cùng bút toán gốc. |
| CL3584 | F20 | Tách lỗi report với dữ liệu không hỗ trợ. Kiểm trường hợp “phí bằng đồng khác”. Đối chứng “giữ order đổi riêng source”. Cần lưu reason và trạng thái unavailable, invalid hoặc available cùng bút toán gốc. |
| CL3585 | F20 | Tách lỗi report với dữ liệu không hỗ trợ. Kiểm trường hợp “phí bằng đồng khác”. Đối chứng “giữ source đổi riêng operation”. Cần lưu reason và trạng thái unavailable, invalid hoặc available cùng bút toán gốc. |
| CL3586 | F20 | Tách lỗi report với dữ liệu không hỗ trợ. Kiểm trường hợp “phí bằng đồng khác”. Đối chứng “đơn giản hóa về một ví”. Cần lưu reason và trạng thái unavailable, invalid hoặc available cùng bút toán gốc. |
| CL3587 | F20 | Tách lỗi report với dữ liệu không hỗ trợ. Kiểm trường hợp “phí bằng đồng khác”. Đối chứng “đọc trước và sau FX basis”. Cần lưu reason và trạng thái unavailable, invalid hoặc available cùng bút toán gốc. |
| CL3588 | F20 | Tách lỗi report với dữ liệu không hỗ trợ. Kiểm trường hợp “phí bằng đồng khác”. Đối chứng “so với plan khác cùng semantics”. Cần lưu reason và trạng thái unavailable, invalid hoặc available cùng bút toán gốc. |
| CL3589 | F20 | Tách lỗi report với dữ liệu không hỗ trợ. Kiểm trường hợp “vị thế có funding correction”. Đối chứng “giữ order đổi riêng source”. Cần lưu reason và trạng thái unavailable, invalid hoặc available cùng bút toán gốc. |
| CL3590 | F20 | Tách lỗi report với dữ liệu không hỗ trợ. Kiểm trường hợp “vị thế có funding correction”. Đối chứng “giữ source đổi riêng operation”. Cần lưu reason và trạng thái unavailable, invalid hoặc available cùng bút toán gốc. |
| CL3591 | F20 | Tách lỗi report với dữ liệu không hỗ trợ. Kiểm trường hợp “vị thế có funding correction”. Đối chứng “đơn giản hóa về một ví”. Cần lưu reason và trạng thái unavailable, invalid hoặc available cùng bút toán gốc. |
| CL3592 | F20 | Tách lỗi report với dữ liệu không hỗ trợ. Kiểm trường hợp “vị thế có funding correction”. Đối chứng “đọc trước và sau FX basis”. Cần lưu reason và trạng thái unavailable, invalid hoặc available cùng bút toán gốc. |
| CL3593 | F20 | Tách lỗi report với dữ liệu không hỗ trợ. Kiểm trường hợp “vị thế có funding correction”. Đối chứng “so với plan khác cùng semantics”. Cần lưu reason và trạng thái unavailable, invalid hoặc available cùng bút toán gốc. |
| CL3594 | F20 | Tách lỗi report với dữ liệu không hỗ trợ. Kiểm trường hợp “đã đóng nhưng còn lệnh treo”. Đối chứng “giữ order đổi riêng source”. Cần lưu reason và trạng thái unavailable, invalid hoặc available cùng bút toán gốc. |
| CL3595 | F20 | Tách lỗi report với dữ liệu không hỗ trợ. Kiểm trường hợp “đã đóng nhưng còn lệnh treo”. Đối chứng “giữ source đổi riêng operation”. Cần lưu reason và trạng thái unavailable, invalid hoặc available cùng bút toán gốc. |
| CL3596 | F20 | Tách lỗi report với dữ liệu không hỗ trợ. Kiểm trường hợp “đã đóng nhưng còn lệnh treo”. Đối chứng “đơn giản hóa về một ví”. Cần lưu reason và trạng thái unavailable, invalid hoặc available cùng bút toán gốc. |
| CL3597 | F20 | Tách lỗi report với dữ liệu không hỗ trợ. Kiểm trường hợp “đã đóng nhưng còn lệnh treo”. Đối chứng “đọc trước và sau FX basis”. Cần lưu reason và trạng thái unavailable, invalid hoặc available cùng bút toán gốc. |
| CL3598 | F20 | Tách lỗi report với dữ liệu không hỗ trợ. Kiểm trường hợp “đã đóng nhưng còn lệnh treo”. Đối chứng “so với plan khác cùng semantics”. Cần lưu reason và trạng thái unavailable, invalid hoặc available cùng bút toán gốc. |
| CL3599 | F20 | Tách lỗi report với dữ liệu không hỗ trợ. Kiểm trường hợp “hai partial cùng một root”. Đối chứng “giữ order đổi riêng source”. Cần lưu reason và trạng thái unavailable, invalid hoặc available cùng bút toán gốc. |
| CL3600 | F20 | Tách lỗi report với dữ liệu không hỗ trợ. Kiểm trường hợp “hai partial cùng một root”. Đối chứng “giữ source đổi riêng operation”. Cần lưu reason và trạng thái unavailable, invalid hoặc available cùng bút toán gốc. |
| CL3601 | F20 | Tách lỗi report với dữ liệu không hỗ trợ. Kiểm trường hợp “hai partial cùng một root”. Đối chứng “đơn giản hóa về một ví”. Cần lưu reason và trạng thái unavailable, invalid hoặc available cùng bút toán gốc. |
| CL3602 | F20 | Tách lỗi report với dữ liệu không hỗ trợ. Kiểm trường hợp “hai partial cùng một root”. Đối chứng “đọc trước và sau FX basis”. Cần lưu reason và trạng thái unavailable, invalid hoặc available cùng bút toán gốc. |
| CL3603 | F20 | Tách lỗi report với dữ liệu không hỗ trợ. Kiểm trường hợp “hai partial cùng một root”. Đối chứng “so với plan khác cùng semantics”. Cần lưu reason và trạng thái unavailable, invalid hoặc available cùng bút toán gốc. |
