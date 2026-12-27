# CL2604–2803 · Quyền khớp sau amend và liên kết chéo

Bobby giao tiếp các vòng kiểm định ngày 23/12/2026 UTC. Đọc AGENTS.md,
[kế hoạch](implement.md#cl2604-cl3603), [guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#cl2604-cl3603),
[handoff](QUANTBT_CLAUDE_EXECUTION_HANDOFF_VI.md),
[phiếu trước](QUANTBT_CLAUDE_EXECUTION_CL2404_CL2603_VI.md),
[quy trình niêm](QUANTBT_CLAUDE_EXECUTION_CL564_CL603_VI.md)
và [cleanup](../docs/BUILD_TEST_CLEANUP.md).

## Bàn giao và phạm vi

Giữ tám nhóm soạn cùng một người đọc chéo và tính tay, tính chung với
các vòng đang chạy. Giữ trần chung của phiếu trước.
Mỗi nhóm chốt dải đang giữ rồi nhận một dải bên dưới, không phải đợi
nhóm khác. Một ID một người giữ. Ghi ACK theo SHA256 và START dưới flock
trong CHANNEL theo REVIEW_OWNER. Nếu chuyển ID, ghi trước khi chạy.
Nhắc khi toàn hàng còn 100, 30 và 5 ID. Bàn giao từng ID và đối chứng nhỏ nhất ngay
khi có. Chốt FINAL_CL2604_CL2803_VI.md và WAITING khi xong nếu chưa có phiếu mới.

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

## Hàng dự phòng tiếp nối · Phiếu 1/5

[Điều phối CL2604–3603](implement.md#cl2604-cl3603). Ghi ACK hash một
lần cho từng phiếu hoặc cả bộ. Nhóm giữ dải thứ k đi tiếp dải thứ k ở
phiếu sau khi đã bàn giao dải mình, kể cả khi nhóm khác chưa xong.
Mỗi dải 25 ID, đọc chéo theo 4 ID và cả ID cuối. Không mở thêm nhóm,
slot hay worker cho phiếu mới. Giữ trần chung cả các phiếu đang chạy. Nếu nhóm hết việc, nhận dải chưa có người giữ qua
CHANNEL, hoặc kiểm lại các ca thiếu bằng chứng. Ghi START trước khi làm.
Tiếp theo [CL2804–3003](QUANTBT_CLAUDE_EXECUTION_CL2804_CL3003_VI.md).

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
| CL2604–2628 | F17 | OCO còn hiệu lực sau nhiều lần thay thế |
| CL2629–2653 | F17 | BAR1M khớp trong phút mở lại |
| CL2654–2678 | F15 | Lệnh giảm trùng quyền sau nhận muộn |
| CL2679–2703 | F10 | Tách rebate khỏi khoản tiền dùng ngay |
| CL2704–2728 | F18 | Breach cắt ngang lúc sửa hai lệnh |
| CL2729–2753 | F16 | Phân biệt ưu tiên giá với thứ tự nhập |
| CL2754–2778 | F19 | Va chạm định danh giữa hai lần chuyển chủ |
| CL2779–2803 | F20 | Liên kết chéo có cùng tổng PnL |

| ID | Nhóm | Tình huống và đối chứng |
|---|---|---|
| CL2604 | F17 | OCO còn hiệu lực sau nhiều lần thay thế. Kiểm trường hợp “đổi mã nhóm rồi đổi lại”. Đối chứng “giữ lại ACK của đời đầu”. Cần lập bảng từng revision sống, lượng được thoát và lệnh bị hủy. |
| CL2605 | F17 | OCO còn hiệu lực sau nhiều lần thay thế. Kiểm trường hợp “đổi mã nhóm rồi đổi lại”. Đối chứng “để đời giữa bị từ chối”. Cần lập bảng từng revision sống, lượng được thoát và lệnh bị hủy. |
| CL2606 | F17 | OCO còn hiệu lực sau nhiều lần thay thế. Kiểm trường hợp “đổi mã nhóm rồi đổi lại”. Đối chứng “gửi hủy bằng client ID cũ”. Cần lập bảng từng revision sống, lượng được thoát và lệnh bị hủy. |
| CL2607 | F17 | OCO còn hiệu lực sau nhiều lần thay thế. Kiểm trường hợp “đổi mã nhóm rồi đổi lại”. Đối chứng “để giá quay về mức của đời giữa”. Cần lập bảng từng revision sống, lượng được thoát và lệnh bị hủy. |
| CL2608 | F17 | OCO còn hiệu lực sau nhiều lần thay thế. Kiểm trường hợp “đổi mã nhóm rồi đổi lại”. Đối chứng “chèn fill của chủ khác dùng cùng tên”. Cần lập bảng từng revision sống, lượng được thoát và lệnh bị hủy. |
| CL2609 | F17 | OCO còn hiệu lực sau nhiều lần thay thế. Kiểm trường hợp “giảm size hai lần rồi tăng”. Đối chứng “giữ lại ACK của đời đầu”. Cần lập bảng từng revision sống, lượng được thoát và lệnh bị hủy. |
| CL2610 | F17 | OCO còn hiệu lực sau nhiều lần thay thế. Kiểm trường hợp “giảm size hai lần rồi tăng”. Đối chứng “để đời giữa bị từ chối”. Cần lập bảng từng revision sống, lượng được thoát và lệnh bị hủy. |
| CL2611 | F17 | OCO còn hiệu lực sau nhiều lần thay thế. Kiểm trường hợp “giảm size hai lần rồi tăng”. Đối chứng “gửi hủy bằng client ID cũ”. Cần lập bảng từng revision sống, lượng được thoát và lệnh bị hủy. |
| CL2612 | F17 | OCO còn hiệu lực sau nhiều lần thay thế. Kiểm trường hợp “giảm size hai lần rồi tăng”. Đối chứng “để giá quay về mức của đời giữa”. Cần lập bảng từng revision sống, lượng được thoát và lệnh bị hủy. |
| CL2613 | F17 | OCO còn hiệu lực sau nhiều lần thay thế. Kiểm trường hợp “giảm size hai lần rồi tăng”. Đối chứng “chèn fill của chủ khác dùng cùng tên”. Cần lập bảng từng revision sống, lượng được thoát và lệnh bị hủy. |
| CL2614 | F17 | OCO còn hiệu lực sau nhiều lần thay thế. Kiểm trường hợp “thay stop trước TP”. Đối chứng “giữ lại ACK của đời đầu”. Cần lập bảng từng revision sống, lượng được thoát và lệnh bị hủy. |
| CL2615 | F17 | OCO còn hiệu lực sau nhiều lần thay thế. Kiểm trường hợp “thay stop trước TP”. Đối chứng “để đời giữa bị từ chối”. Cần lập bảng từng revision sống, lượng được thoát và lệnh bị hủy. |
| CL2616 | F17 | OCO còn hiệu lực sau nhiều lần thay thế. Kiểm trường hợp “thay stop trước TP”. Đối chứng “gửi hủy bằng client ID cũ”. Cần lập bảng từng revision sống, lượng được thoát và lệnh bị hủy. |
| CL2617 | F17 | OCO còn hiệu lực sau nhiều lần thay thế. Kiểm trường hợp “thay stop trước TP”. Đối chứng “để giá quay về mức của đời giữa”. Cần lập bảng từng revision sống, lượng được thoát và lệnh bị hủy. |
| CL2618 | F17 | OCO còn hiệu lực sau nhiều lần thay thế. Kiểm trường hợp “thay stop trước TP”. Đối chứng “chèn fill của chủ khác dùng cùng tên”. Cần lập bảng từng revision sống, lượng được thoát và lệnh bị hủy. |
| CL2619 | F17 | OCO còn hiệu lực sau nhiều lần thay thế. Kiểm trường hợp “thay TP trước stop”. Đối chứng “giữ lại ACK của đời đầu”. Cần lập bảng từng revision sống, lượng được thoát và lệnh bị hủy. |
| CL2620 | F17 | OCO còn hiệu lực sau nhiều lần thay thế. Kiểm trường hợp “thay TP trước stop”. Đối chứng “để đời giữa bị từ chối”. Cần lập bảng từng revision sống, lượng được thoát và lệnh bị hủy. |
| CL2621 | F17 | OCO còn hiệu lực sau nhiều lần thay thế. Kiểm trường hợp “thay TP trước stop”. Đối chứng “gửi hủy bằng client ID cũ”. Cần lập bảng từng revision sống, lượng được thoát và lệnh bị hủy. |
| CL2622 | F17 | OCO còn hiệu lực sau nhiều lần thay thế. Kiểm trường hợp “thay TP trước stop”. Đối chứng “để giá quay về mức của đời giữa”. Cần lập bảng từng revision sống, lượng được thoát và lệnh bị hủy. |
| CL2623 | F17 | OCO còn hiệu lực sau nhiều lần thay thế. Kiểm trường hợp “thay TP trước stop”. Đối chứng “chèn fill của chủ khác dùng cùng tên”. Cần lập bảng từng revision sống, lượng được thoát và lệnh bị hủy. |
| CL2624 | F17 | OCO còn hiệu lực sau nhiều lần thay thế. Kiểm trường hợp “đổi lệnh cha giữ tên nhóm”. Đối chứng “giữ lại ACK của đời đầu”. Cần lập bảng từng revision sống, lượng được thoát và lệnh bị hủy. |
| CL2625 | F17 | OCO còn hiệu lực sau nhiều lần thay thế. Kiểm trường hợp “đổi lệnh cha giữ tên nhóm”. Đối chứng “để đời giữa bị từ chối”. Cần lập bảng từng revision sống, lượng được thoát và lệnh bị hủy. |
| CL2626 | F17 | OCO còn hiệu lực sau nhiều lần thay thế. Kiểm trường hợp “đổi lệnh cha giữ tên nhóm”. Đối chứng “gửi hủy bằng client ID cũ”. Cần lập bảng từng revision sống, lượng được thoát và lệnh bị hủy. |
| CL2627 | F17 | OCO còn hiệu lực sau nhiều lần thay thế. Kiểm trường hợp “đổi lệnh cha giữ tên nhóm”. Đối chứng “để giá quay về mức của đời giữa”. Cần lập bảng từng revision sống, lượng được thoát và lệnh bị hủy. |
| CL2628 | F17 | OCO còn hiệu lực sau nhiều lần thay thế. Kiểm trường hợp “đổi lệnh cha giữ tên nhóm”. Đối chứng “chèn fill của chủ khác dùng cùng tên”. Cần lập bảng từng revision sống, lượng được thoát và lệnh bị hủy. |
| CL2629 | F17 | BAR1M khớp trong phút mở lại. Kiểm trường hợp “limit giữ qua giờ nghỉ”. Đối chứng “đặt high đúng bằng Open”. Cần so số chạm độc lập, quyền ăn thanh khoản và fill lặp. |
| CL2630 | F17 | BAR1M khớp trong phút mở lại. Kiểm trường hợp “limit giữ qua giờ nghỉ”. Đối chứng “đặt low đúng bằng Open”. Cần so số chạm độc lập, quyền ăn thanh khoản và fill lặp. |
| CL2631 | F17 | BAR1M khớp trong phút mở lại. Kiểm trường hợp “limit giữ qua giờ nghỉ”. Đối chứng “đặt close đúng bằng trigger”. Cần so số chạm độc lập, quyền ăn thanh khoản và fill lặp. |
| CL2632 | F17 | BAR1M khớp trong phút mở lại. Kiểm trường hợp “limit giữ qua giờ nghỉ”. Đối chứng “đổi thứ tự các mức trùng nhau”. Cần so số chạm độc lập, quyền ăn thanh khoản và fill lặp. |
| CL2633 | F17 | BAR1M khớp trong phút mở lại. Kiểm trường hợp “limit giữ qua giờ nghỉ”. Đối chứng “để bar kế là doji không volume”. Cần so số chạm độc lập, quyền ăn thanh khoản và fill lặp. |
| CL2634 | F17 | BAR1M khớp trong phút mở lại. Kiểm trường hợp “trailing đã có đỉnh tham chiếu”. Đối chứng “đặt high đúng bằng Open”. Cần so số chạm độc lập, quyền ăn thanh khoản và fill lặp. |
| CL2635 | F17 | BAR1M khớp trong phút mở lại. Kiểm trường hợp “trailing đã có đỉnh tham chiếu”. Đối chứng “đặt low đúng bằng Open”. Cần so số chạm độc lập, quyền ăn thanh khoản và fill lặp. |
| CL2636 | F17 | BAR1M khớp trong phút mở lại. Kiểm trường hợp “trailing đã có đỉnh tham chiếu”. Đối chứng “đặt close đúng bằng trigger”. Cần so số chạm độc lập, quyền ăn thanh khoản và fill lặp. |
| CL2637 | F17 | BAR1M khớp trong phút mở lại. Kiểm trường hợp “trailing đã có đỉnh tham chiếu”. Đối chứng “đổi thứ tự các mức trùng nhau”. Cần so số chạm độc lập, quyền ăn thanh khoản và fill lặp. |
| CL2638 | F17 | BAR1M khớp trong phút mở lại. Kiểm trường hợp “trailing đã có đỉnh tham chiếu”. Đối chứng “để bar kế là doji không volume”. Cần so số chạm độc lập, quyền ăn thanh khoản và fill lặp. |
| CL2639 | F17 | BAR1M khớp trong phút mở lại. Kiểm trường hợp “stop-limit đã trigger”. Đối chứng “đặt high đúng bằng Open”. Cần so số chạm độc lập, quyền ăn thanh khoản và fill lặp. |
| CL2640 | F17 | BAR1M khớp trong phút mở lại. Kiểm trường hợp “stop-limit đã trigger”. Đối chứng “đặt low đúng bằng Open”. Cần so số chạm độc lập, quyền ăn thanh khoản và fill lặp. |
| CL2641 | F17 | BAR1M khớp trong phút mở lại. Kiểm trường hợp “stop-limit đã trigger”. Đối chứng “đặt close đúng bằng trigger”. Cần so số chạm độc lập, quyền ăn thanh khoản và fill lặp. |
| CL2642 | F17 | BAR1M khớp trong phút mở lại. Kiểm trường hợp “stop-limit đã trigger”. Đối chứng “đổi thứ tự các mức trùng nhau”. Cần so số chạm độc lập, quyền ăn thanh khoản và fill lặp. |
| CL2643 | F17 | BAR1M khớp trong phút mở lại. Kiểm trường hợp “stop-limit đã trigger”. Đối chứng “để bar kế là doji không volume”. Cần so số chạm độc lập, quyền ăn thanh khoản và fill lặp. |
| CL2644 | F17 | BAR1M khớp trong phút mở lại. Kiểm trường hợp “entry vừa partial”. Đối chứng “đặt high đúng bằng Open”. Cần so số chạm độc lập, quyền ăn thanh khoản và fill lặp. |
| CL2645 | F17 | BAR1M khớp trong phút mở lại. Kiểm trường hợp “entry vừa partial”. Đối chứng “đặt low đúng bằng Open”. Cần so số chạm độc lập, quyền ăn thanh khoản và fill lặp. |
| CL2646 | F17 | BAR1M khớp trong phút mở lại. Kiểm trường hợp “entry vừa partial”. Đối chứng “đặt close đúng bằng trigger”. Cần so số chạm độc lập, quyền ăn thanh khoản và fill lặp. |
| CL2647 | F17 | BAR1M khớp trong phút mở lại. Kiểm trường hợp “entry vừa partial”. Đối chứng “đổi thứ tự các mức trùng nhau”. Cần so số chạm độc lập, quyền ăn thanh khoản và fill lặp. |
| CL2648 | F17 | BAR1M khớp trong phút mở lại. Kiểm trường hợp “entry vừa partial”. Đối chứng “để bar kế là doji không volume”. Cần so số chạm độc lập, quyền ăn thanh khoản và fill lặp. |
| CL2649 | F17 | BAR1M khớp trong phút mở lại. Kiểm trường hợp “hủy chưa được ACK”. Đối chứng “đặt high đúng bằng Open”. Cần so số chạm độc lập, quyền ăn thanh khoản và fill lặp. |
| CL2650 | F17 | BAR1M khớp trong phút mở lại. Kiểm trường hợp “hủy chưa được ACK”. Đối chứng “đặt low đúng bằng Open”. Cần so số chạm độc lập, quyền ăn thanh khoản và fill lặp. |
| CL2651 | F17 | BAR1M khớp trong phút mở lại. Kiểm trường hợp “hủy chưa được ACK”. Đối chứng “đặt close đúng bằng trigger”. Cần so số chạm độc lập, quyền ăn thanh khoản và fill lặp. |
| CL2652 | F17 | BAR1M khớp trong phút mở lại. Kiểm trường hợp “hủy chưa được ACK”. Đối chứng “đổi thứ tự các mức trùng nhau”. Cần so số chạm độc lập, quyền ăn thanh khoản và fill lặp. |
| CL2653 | F17 | BAR1M khớp trong phút mở lại. Kiểm trường hợp “hủy chưa được ACK”. Đối chứng “để bar kế là doji không volume”. Cần so số chạm độc lập, quyền ăn thanh khoản và fill lặp. |
| CL2654 | F15 | Lệnh giảm trùng quyền sau nhận muộn. Kiểm trường hợp “alpha còn một lot chưa biết”. Đối chứng “gửi hai reduce cùng client tick”. Cần lập bảng quyền khả dụng của client và quyền thật khi khớp. |
| CL2655 | F15 | Lệnh giảm trùng quyền sau nhận muộn. Kiểm trường hợp “alpha còn một lot chưa biết”. Đối chứng “gửi reduce và cancel cùng batch”. Cần lập bảng quyền khả dụng của client và quyền thật khi khớp. |
| CL2656 | F15 | Lệnh giảm trùng quyền sau nhận muộn. Kiểm trường hợp “alpha còn một lot chưa biết”. Đối chứng “đến muộn qua lần chốt quyền”. Cần lập bảng quyền khả dụng của client và quyền thật khi khớp. |
| CL2657 | F15 | Lệnh giảm trùng quyền sau nhận muộn. Kiểm trường hợp “alpha còn một lot chưa biết”. Đối chứng “đảo thứ tự client nhưng giữ arrival”. Cần lập bảng quyền khả dụng của client và quyền thật khi khớp. |
| CL2658 | F15 | Lệnh giảm trùng quyền sau nhận muộn. Kiểm trường hợp “alpha còn một lot chưa biết”. Đối chứng “thay một reduce bằng lệnh vượt một lot”. Cần lập bảng quyền khả dụng của client và quyền thật khi khớp. |
| CL2659 | F15 | Lệnh giảm trùng quyền sau nhận muộn. Kiểm trường hợp “alpha giữ hai lot khác giá vốn”. Đối chứng “gửi hai reduce cùng client tick”. Cần lập bảng quyền khả dụng của client và quyền thật khi khớp. |
| CL2660 | F15 | Lệnh giảm trùng quyền sau nhận muộn. Kiểm trường hợp “alpha giữ hai lot khác giá vốn”. Đối chứng “gửi reduce và cancel cùng batch”. Cần lập bảng quyền khả dụng của client và quyền thật khi khớp. |
| CL2661 | F15 | Lệnh giảm trùng quyền sau nhận muộn. Kiểm trường hợp “alpha giữ hai lot khác giá vốn”. Đối chứng “đến muộn qua lần chốt quyền”. Cần lập bảng quyền khả dụng của client và quyền thật khi khớp. |
| CL2662 | F15 | Lệnh giảm trùng quyền sau nhận muộn. Kiểm trường hợp “alpha giữ hai lot khác giá vốn”. Đối chứng “đảo thứ tự client nhưng giữ arrival”. Cần lập bảng quyền khả dụng của client và quyền thật khi khớp. |
| CL2663 | F15 | Lệnh giảm trùng quyền sau nhận muộn. Kiểm trường hợp “alpha giữ hai lot khác giá vốn”. Đối chứng “thay một reduce bằng lệnh vượt một lot”. Cần lập bảng quyền khả dụng của client và quyền thật khi khớp. |
| CL2664 | F15 | Lệnh giảm trùng quyền sau nhận muộn. Kiểm trường hợp “alpha đã bán bằng TP”. Đối chứng “gửi hai reduce cùng client tick”. Cần lập bảng quyền khả dụng của client và quyền thật khi khớp. |
| CL2665 | F15 | Lệnh giảm trùng quyền sau nhận muộn. Kiểm trường hợp “alpha đã bán bằng TP”. Đối chứng “gửi reduce và cancel cùng batch”. Cần lập bảng quyền khả dụng của client và quyền thật khi khớp. |
| CL2666 | F15 | Lệnh giảm trùng quyền sau nhận muộn. Kiểm trường hợp “alpha đã bán bằng TP”. Đối chứng “đến muộn qua lần chốt quyền”. Cần lập bảng quyền khả dụng của client và quyền thật khi khớp. |
| CL2667 | F15 | Lệnh giảm trùng quyền sau nhận muộn. Kiểm trường hợp “alpha đã bán bằng TP”. Đối chứng “đảo thứ tự client nhưng giữ arrival”. Cần lập bảng quyền khả dụng của client và quyền thật khi khớp. |
| CL2668 | F15 | Lệnh giảm trùng quyền sau nhận muộn. Kiểm trường hợp “alpha đã bán bằng TP”. Đối chứng “thay một reduce bằng lệnh vượt một lot”. Cần lập bảng quyền khả dụng của client và quyền thật khi khớp. |
| CL2669 | F15 | Lệnh giảm trùng quyền sau nhận muộn. Kiểm trường hợp “alpha vừa trả lot cho pool”. Đối chứng “gửi hai reduce cùng client tick”. Cần lập bảng quyền khả dụng của client và quyền thật khi khớp. |
| CL2670 | F15 | Lệnh giảm trùng quyền sau nhận muộn. Kiểm trường hợp “alpha vừa trả lot cho pool”. Đối chứng “gửi reduce và cancel cùng batch”. Cần lập bảng quyền khả dụng của client và quyền thật khi khớp. |
| CL2671 | F15 | Lệnh giảm trùng quyền sau nhận muộn. Kiểm trường hợp “alpha vừa trả lot cho pool”. Đối chứng “đến muộn qua lần chốt quyền”. Cần lập bảng quyền khả dụng của client và quyền thật khi khớp. |
| CL2672 | F15 | Lệnh giảm trùng quyền sau nhận muộn. Kiểm trường hợp “alpha vừa trả lot cho pool”. Đối chứng “đảo thứ tự client nhưng giữ arrival”. Cần lập bảng quyền khả dụng của client và quyền thật khi khớp. |
| CL2673 | F15 | Lệnh giảm trùng quyền sau nhận muộn. Kiểm trường hợp “alpha vừa trả lot cho pool”. Đối chứng “thay một reduce bằng lệnh vượt một lot”. Cần lập bảng quyền khả dụng của client và quyền thật khi khớp. |
| CL2674 | F15 | Lệnh giảm trùng quyền sau nhận muộn. Kiểm trường hợp “alpha mới biết một nửa fill”. Đối chứng “gửi hai reduce cùng client tick”. Cần lập bảng quyền khả dụng của client và quyền thật khi khớp. |
| CL2675 | F15 | Lệnh giảm trùng quyền sau nhận muộn. Kiểm trường hợp “alpha mới biết một nửa fill”. Đối chứng “gửi reduce và cancel cùng batch”. Cần lập bảng quyền khả dụng của client và quyền thật khi khớp. |
| CL2676 | F15 | Lệnh giảm trùng quyền sau nhận muộn. Kiểm trường hợp “alpha mới biết một nửa fill”. Đối chứng “đến muộn qua lần chốt quyền”. Cần lập bảng quyền khả dụng của client và quyền thật khi khớp. |
| CL2677 | F15 | Lệnh giảm trùng quyền sau nhận muộn. Kiểm trường hợp “alpha mới biết một nửa fill”. Đối chứng “đảo thứ tự client nhưng giữ arrival”. Cần lập bảng quyền khả dụng của client và quyền thật khi khớp. |
| CL2678 | F15 | Lệnh giảm trùng quyền sau nhận muộn. Kiểm trường hợp “alpha mới biết một nửa fill”. Đối chứng “thay một reduce bằng lệnh vượt một lot”. Cần lập bảng quyền khả dụng của client và quyền thật khi khớp. |
| CL2679 | F10 | Tách rebate khỏi khoản tiền dùng ngay. Kiểm trường hợp “maker dự kiến có lãi”. Đối chứng “tắt duy nhất rebate khi lập lệnh”. Cần tính sức mua trước từng fill, so với giá trị cuối giữ nguyên. |
| CL2680 | F10 | Tách rebate khỏi khoản tiền dùng ngay. Kiểm trường hợp “maker dự kiến có lãi”. Đối chứng “giữ commission gộp đổi thời điểm post”. Cần tính sức mua trước từng fill, so với giá trị cuối giữ nguyên. |
| CL2681 | F10 | Tách rebate khỏi khoản tiền dùng ngay. Kiểm trường hợp “maker dự kiến có lãi”. Đối chứng “thêm phí nhỏ hơn rebate một đơn vị”. Cần tính sức mua trước từng fill, so với giá trị cuối giữ nguyên. |
| CL2682 | F10 | Tách rebate khỏi khoản tiền dùng ngay. Kiểm trường hợp “maker dự kiến có lãi”. Đối chứng “thêm phí bằng rebate”. Cần tính sức mua trước từng fill, so với giá trị cuối giữ nguyên. |
| CL2683 | F10 | Tách rebate khỏi khoản tiền dùng ngay. Kiểm trường hợp “maker dự kiến có lãi”. Đối chứng “thêm phí lớn hơn rebate một đơn vị”. Cần tính sức mua trước từng fill, so với giá trị cuối giữ nguyên. |
| CL2684 | F10 | Tách rebate khỏi khoản tiền dùng ngay. Kiểm trường hợp “maker thực nhận chưa đủ bước tiền”. Đối chứng “tắt duy nhất rebate khi lập lệnh”. Cần tính sức mua trước từng fill, so với giá trị cuối giữ nguyên. |
| CL2685 | F10 | Tách rebate khỏi khoản tiền dùng ngay. Kiểm trường hợp “maker thực nhận chưa đủ bước tiền”. Đối chứng “giữ commission gộp đổi thời điểm post”. Cần tính sức mua trước từng fill, so với giá trị cuối giữ nguyên. |
| CL2686 | F10 | Tách rebate khỏi khoản tiền dùng ngay. Kiểm trường hợp “maker thực nhận chưa đủ bước tiền”. Đối chứng “thêm phí nhỏ hơn rebate một đơn vị”. Cần tính sức mua trước từng fill, so với giá trị cuối giữ nguyên. |
| CL2687 | F10 | Tách rebate khỏi khoản tiền dùng ngay. Kiểm trường hợp “maker thực nhận chưa đủ bước tiền”. Đối chứng “thêm phí bằng rebate”. Cần tính sức mua trước từng fill, so với giá trị cuối giữ nguyên. |
| CL2688 | F10 | Tách rebate khỏi khoản tiền dùng ngay. Kiểm trường hợp “maker thực nhận chưa đủ bước tiền”. Đối chứng “thêm phí lớn hơn rebate một đơn vị”. Cần tính sức mua trước từng fill, so với giá trị cuối giữ nguyên. |
| CL2689 | F10 | Tách rebate khỏi khoản tiền dùng ngay. Kiểm trường hợp “maker dự kiến nhưng không khớp”. Đối chứng “tắt duy nhất rebate khi lập lệnh”. Cần tính sức mua trước từng fill, so với giá trị cuối giữ nguyên. |
| CL2690 | F10 | Tách rebate khỏi khoản tiền dùng ngay. Kiểm trường hợp “maker dự kiến nhưng không khớp”. Đối chứng “giữ commission gộp đổi thời điểm post”. Cần tính sức mua trước từng fill, so với giá trị cuối giữ nguyên. |
| CL2691 | F10 | Tách rebate khỏi khoản tiền dùng ngay. Kiểm trường hợp “maker dự kiến nhưng không khớp”. Đối chứng “thêm phí nhỏ hơn rebate một đơn vị”. Cần tính sức mua trước từng fill, so với giá trị cuối giữ nguyên. |
| CL2692 | F10 | Tách rebate khỏi khoản tiền dùng ngay. Kiểm trường hợp “maker dự kiến nhưng không khớp”. Đối chứng “thêm phí bằng rebate”. Cần tính sức mua trước từng fill, so với giá trị cuối giữ nguyên. |
| CL2693 | F10 | Tách rebate khỏi khoản tiền dùng ngay. Kiểm trường hợp “maker dự kiến nhưng không khớp”. Đối chứng “thêm phí lớn hơn rebate một đơn vị”. Cần tính sức mua trước từng fill, so với giá trị cuối giữ nguyên. |
| CL2694 | F10 | Tách rebate khỏi khoản tiền dùng ngay. Kiểm trường hợp “maker chuyển thành taker sau gap”. Đối chứng “tắt duy nhất rebate khi lập lệnh”. Cần tính sức mua trước từng fill, so với giá trị cuối giữ nguyên. |
| CL2695 | F10 | Tách rebate khỏi khoản tiền dùng ngay. Kiểm trường hợp “maker chuyển thành taker sau gap”. Đối chứng “giữ commission gộp đổi thời điểm post”. Cần tính sức mua trước từng fill, so với giá trị cuối giữ nguyên. |
| CL2696 | F10 | Tách rebate khỏi khoản tiền dùng ngay. Kiểm trường hợp “maker chuyển thành taker sau gap”. Đối chứng “thêm phí nhỏ hơn rebate một đơn vị”. Cần tính sức mua trước từng fill, so với giá trị cuối giữ nguyên. |
| CL2697 | F10 | Tách rebate khỏi khoản tiền dùng ngay. Kiểm trường hợp “maker chuyển thành taker sau gap”. Đối chứng “thêm phí bằng rebate”. Cần tính sức mua trước từng fill, so với giá trị cuối giữ nguyên. |
| CL2698 | F10 | Tách rebate khỏi khoản tiền dùng ngay. Kiểm trường hợp “maker chuyển thành taker sau gap”. Đối chứng “thêm phí lớn hơn rebate một đơn vị”. Cần tính sức mua trước từng fill, so với giá trị cuối giữ nguyên. |
| CL2699 | F10 | Tách rebate khỏi khoản tiền dùng ngay. Kiểm trường hợp “maker khớp nửa rồi giảm”. Đối chứng “tắt duy nhất rebate khi lập lệnh”. Cần tính sức mua trước từng fill, so với giá trị cuối giữ nguyên. |
| CL2700 | F10 | Tách rebate khỏi khoản tiền dùng ngay. Kiểm trường hợp “maker khớp nửa rồi giảm”. Đối chứng “giữ commission gộp đổi thời điểm post”. Cần tính sức mua trước từng fill, so với giá trị cuối giữ nguyên. |
| CL2701 | F10 | Tách rebate khỏi khoản tiền dùng ngay. Kiểm trường hợp “maker khớp nửa rồi giảm”. Đối chứng “thêm phí nhỏ hơn rebate một đơn vị”. Cần tính sức mua trước từng fill, so với giá trị cuối giữ nguyên. |
| CL2702 | F10 | Tách rebate khỏi khoản tiền dùng ngay. Kiểm trường hợp “maker khớp nửa rồi giảm”. Đối chứng “thêm phí bằng rebate”. Cần tính sức mua trước từng fill, so với giá trị cuối giữ nguyên. |
| CL2703 | F10 | Tách rebate khỏi khoản tiền dùng ngay. Kiểm trường hợp “maker khớp nửa rồi giảm”. Đối chứng “thêm phí lớn hơn rebate một đơn vị”. Cần tính sức mua trước từng fill, so với giá trị cuối giữ nguyên. |
| CL2704 | F18 | Breach cắt ngang lúc sửa hai lệnh. Kiểm trường hợp “cả hai lệnh tăng rủi ro”. Đối chứng “chạm MM sau ACK đầu”. Cần đối chiếu lần chạm MM, khóa và giải phóng tiền thật. |
| CL2705 | F18 | Breach cắt ngang lúc sửa hai lệnh. Kiểm trường hợp “cả hai lệnh tăng rủi ro”. Đối chứng “phục hồi trước ACK sau”. Cần đối chiếu lần chạm MM, khóa và giải phóng tiền thật. |
| CL2706 | F18 | Breach cắt ngang lúc sửa hai lệnh. Kiểm trường hợp “cả hai lệnh tăng rủi ro”. Đối chứng “mark đổi trước khi release cũ”. Cần đối chiếu lần chạm MM, khóa và giải phóng tiền thật. |
| CL2707 | F18 | Breach cắt ngang lúc sửa hai lệnh. Kiểm trường hợp “cả hai lệnh tăng rủi ro”. Đối chứng “phí phát sinh giữa hai bước”. Cần đối chiếu lần chạm MM, khóa và giải phóng tiền thật. |
| CL2708 | F18 | Breach cắt ngang lúc sửa hai lệnh. Kiểm trường hợp “cả hai lệnh tăng rủi ro”. Đối chứng “ngắt sau khi đóng băng quyền sửa”. Cần đối chiếu lần chạm MM, khóa và giải phóng tiền thật. |
| CL2709 | F18 | Breach cắt ngang lúc sửa hai lệnh. Kiểm trường hợp “cả hai đều reduce-only”. Đối chứng “chạm MM sau ACK đầu”. Cần đối chiếu lần chạm MM, khóa và giải phóng tiền thật. |
| CL2710 | F18 | Breach cắt ngang lúc sửa hai lệnh. Kiểm trường hợp “cả hai đều reduce-only”. Đối chứng “phục hồi trước ACK sau”. Cần đối chiếu lần chạm MM, khóa và giải phóng tiền thật. |
| CL2711 | F18 | Breach cắt ngang lúc sửa hai lệnh. Kiểm trường hợp “cả hai đều reduce-only”. Đối chứng “mark đổi trước khi release cũ”. Cần đối chiếu lần chạm MM, khóa và giải phóng tiền thật. |
| CL2712 | F18 | Breach cắt ngang lúc sửa hai lệnh. Kiểm trường hợp “cả hai đều reduce-only”. Đối chứng “phí phát sinh giữa hai bước”. Cần đối chiếu lần chạm MM, khóa và giải phóng tiền thật. |
| CL2713 | F18 | Breach cắt ngang lúc sửa hai lệnh. Kiểm trường hợp “cả hai đều reduce-only”. Đối chứng “ngắt sau khi đóng băng quyền sửa”. Cần đối chiếu lần chạm MM, khóa và giải phóng tiền thật. |
| CL2714 | F18 | Breach cắt ngang lúc sửa hai lệnh. Kiểm trường hợp “một tăng một giảm”. Đối chứng “chạm MM sau ACK đầu”. Cần đối chiếu lần chạm MM, khóa và giải phóng tiền thật. |
| CL2715 | F18 | Breach cắt ngang lúc sửa hai lệnh. Kiểm trường hợp “một tăng một giảm”. Đối chứng “phục hồi trước ACK sau”. Cần đối chiếu lần chạm MM, khóa và giải phóng tiền thật. |
| CL2716 | F18 | Breach cắt ngang lúc sửa hai lệnh. Kiểm trường hợp “một tăng một giảm”. Đối chứng “mark đổi trước khi release cũ”. Cần đối chiếu lần chạm MM, khóa và giải phóng tiền thật. |
| CL2717 | F18 | Breach cắt ngang lúc sửa hai lệnh. Kiểm trường hợp “một tăng một giảm”. Đối chứng “phí phát sinh giữa hai bước”. Cần đối chiếu lần chạm MM, khóa và giải phóng tiền thật. |
| CL2718 | F18 | Breach cắt ngang lúc sửa hai lệnh. Kiểm trường hợp “một tăng một giảm”. Đối chứng “ngắt sau khi đóng băng quyền sửa”. Cần đối chiếu lần chạm MM, khóa và giải phóng tiền thật. |
| CL2719 | F18 | Breach cắt ngang lúc sửa hai lệnh. Kiểm trường hợp “hai phía hedge”. Đối chứng “chạm MM sau ACK đầu”. Cần đối chiếu lần chạm MM, khóa và giải phóng tiền thật. |
| CL2720 | F18 | Breach cắt ngang lúc sửa hai lệnh. Kiểm trường hợp “hai phía hedge”. Đối chứng “phục hồi trước ACK sau”. Cần đối chiếu lần chạm MM, khóa và giải phóng tiền thật. |
| CL2721 | F18 | Breach cắt ngang lúc sửa hai lệnh. Kiểm trường hợp “hai phía hedge”. Đối chứng “mark đổi trước khi release cũ”. Cần đối chiếu lần chạm MM, khóa và giải phóng tiền thật. |
| CL2722 | F18 | Breach cắt ngang lúc sửa hai lệnh. Kiểm trường hợp “hai phía hedge”. Đối chứng “phí phát sinh giữa hai bước”. Cần đối chiếu lần chạm MM, khóa và giải phóng tiền thật. |
| CL2723 | F18 | Breach cắt ngang lúc sửa hai lệnh. Kiểm trường hợp “hai phía hedge”. Đối chứng “ngắt sau khi đóng băng quyền sửa”. Cần đối chiếu lần chạm MM, khóa và giải phóng tiền thật. |
| CL2724 | F18 | Breach cắt ngang lúc sửa hai lệnh. Kiểm trường hợp “hai hợp đồng dùng chung ví”. Đối chứng “chạm MM sau ACK đầu”. Cần đối chiếu lần chạm MM, khóa và giải phóng tiền thật. |
| CL2725 | F18 | Breach cắt ngang lúc sửa hai lệnh. Kiểm trường hợp “hai hợp đồng dùng chung ví”. Đối chứng “phục hồi trước ACK sau”. Cần đối chiếu lần chạm MM, khóa và giải phóng tiền thật. |
| CL2726 | F18 | Breach cắt ngang lúc sửa hai lệnh. Kiểm trường hợp “hai hợp đồng dùng chung ví”. Đối chứng “mark đổi trước khi release cũ”. Cần đối chiếu lần chạm MM, khóa và giải phóng tiền thật. |
| CL2727 | F18 | Breach cắt ngang lúc sửa hai lệnh. Kiểm trường hợp “hai hợp đồng dùng chung ví”. Đối chứng “phí phát sinh giữa hai bước”. Cần đối chiếu lần chạm MM, khóa và giải phóng tiền thật. |
| CL2728 | F18 | Breach cắt ngang lúc sửa hai lệnh. Kiểm trường hợp “hai hợp đồng dùng chung ví”. Đối chứng “ngắt sau khi đóng băng quyền sửa”. Cần đối chiếu lần chạm MM, khóa và giải phóng tiền thật. |
| CL2729 | F16 | Phân biệt ưu tiên giá với thứ tự nhập. Kiểm trường hợp “hai maker khác giá”. Đối chứng “đảo danh sách vẫn giữ event sequence”. Cần tính hàng đợi từng mức và lượng còn lại theo luật đã khai. |
| CL2730 | F16 | Phân biệt ưu tiên giá với thứ tự nhập. Kiểm trường hợp “hai maker khác giá”. Đối chứng “đổi sequence đúng một cặp”. Cần tính hàng đợi từng mức và lượng còn lại theo luật đã khai. |
| CL2731 | F16 | Phân biệt ưu tiên giá với thứ tự nhập. Kiểm trường hợp “hai maker khác giá”. Đối chứng “đổi giá một tick nhưng giữ tuổi”. Cần tính hàng đợi từng mức và lượng còn lại theo luật đã khai. |
| CL2732 | F16 | Phân biệt ưu tiên giá với thứ tự nhập. Kiểm trường hợp “hai maker khác giá”. Đối chứng “hủy đầu hàng rồi đặt lại”. Cần tính hàng đợi từng mức và lượng còn lại theo luật đã khai. |
| CL2733 | F16 | Phân biệt ưu tiên giá với thứ tự nhập. Kiểm trường hợp “hai maker khác giá”. Đối chứng “thêm IOC dò một lot sau cùng”. Cần tính hàng đợi từng mức và lượng còn lại theo luật đã khai. |
| CL2734 | F16 | Phân biệt ưu tiên giá với thứ tự nhập. Kiểm trường hợp “ba maker cùng giá”. Đối chứng “đảo danh sách vẫn giữ event sequence”. Cần tính hàng đợi từng mức và lượng còn lại theo luật đã khai. |
| CL2735 | F16 | Phân biệt ưu tiên giá với thứ tự nhập. Kiểm trường hợp “ba maker cùng giá”. Đối chứng “đổi sequence đúng một cặp”. Cần tính hàng đợi từng mức và lượng còn lại theo luật đã khai. |
| CL2736 | F16 | Phân biệt ưu tiên giá với thứ tự nhập. Kiểm trường hợp “ba maker cùng giá”. Đối chứng “đổi giá một tick nhưng giữ tuổi”. Cần tính hàng đợi từng mức và lượng còn lại theo luật đã khai. |
| CL2737 | F16 | Phân biệt ưu tiên giá với thứ tự nhập. Kiểm trường hợp “ba maker cùng giá”. Đối chứng “hủy đầu hàng rồi đặt lại”. Cần tính hàng đợi từng mức và lượng còn lại theo luật đã khai. |
| CL2738 | F16 | Phân biệt ưu tiên giá với thứ tự nhập. Kiểm trường hợp “ba maker cùng giá”. Đối chứng “thêm IOC dò một lot sau cùng”. Cần tính hàng đợi từng mức và lượng còn lại theo luật đã khai. |
| CL2739 | F16 | Phân biệt ưu tiên giá với thứ tự nhập. Kiểm trường hợp “maker mới chen sau sửa”. Đối chứng “đảo danh sách vẫn giữ event sequence”. Cần tính hàng đợi từng mức và lượng còn lại theo luật đã khai. |
| CL2740 | F16 | Phân biệt ưu tiên giá với thứ tự nhập. Kiểm trường hợp “maker mới chen sau sửa”. Đối chứng “đổi sequence đúng một cặp”. Cần tính hàng đợi từng mức và lượng còn lại theo luật đã khai. |
| CL2741 | F16 | Phân biệt ưu tiên giá với thứ tự nhập. Kiểm trường hợp “maker mới chen sau sửa”. Đối chứng “đổi giá một tick nhưng giữ tuổi”. Cần tính hàng đợi từng mức và lượng còn lại theo luật đã khai. |
| CL2742 | F16 | Phân biệt ưu tiên giá với thứ tự nhập. Kiểm trường hợp “maker mới chen sau sửa”. Đối chứng “hủy đầu hàng rồi đặt lại”. Cần tính hàng đợi từng mức và lượng còn lại theo luật đã khai. |
| CL2743 | F16 | Phân biệt ưu tiên giá với thứ tự nhập. Kiểm trường hợp “maker mới chen sau sửa”. Đối chứng “thêm IOC dò một lot sau cùng”. Cần tính hàng đợi từng mức và lượng còn lại theo luật đã khai. |
| CL2744 | F16 | Phân biệt ưu tiên giá với thứ tự nhập. Kiểm trường hợp “maker cũ tách hai lệnh”. Đối chứng “đảo danh sách vẫn giữ event sequence”. Cần tính hàng đợi từng mức và lượng còn lại theo luật đã khai. |
| CL2745 | F16 | Phân biệt ưu tiên giá với thứ tự nhập. Kiểm trường hợp “maker cũ tách hai lệnh”. Đối chứng “đổi sequence đúng một cặp”. Cần tính hàng đợi từng mức và lượng còn lại theo luật đã khai. |
| CL2746 | F16 | Phân biệt ưu tiên giá với thứ tự nhập. Kiểm trường hợp “maker cũ tách hai lệnh”. Đối chứng “đổi giá một tick nhưng giữ tuổi”. Cần tính hàng đợi từng mức và lượng còn lại theo luật đã khai. |
| CL2747 | F16 | Phân biệt ưu tiên giá với thứ tự nhập. Kiểm trường hợp “maker cũ tách hai lệnh”. Đối chứng “hủy đầu hàng rồi đặt lại”. Cần tính hàng đợi từng mức và lượng còn lại theo luật đã khai. |
| CL2748 | F16 | Phân biệt ưu tiên giá với thứ tự nhập. Kiểm trường hợp “maker cũ tách hai lệnh”. Đối chứng “thêm IOC dò một lot sau cùng”. Cần tính hàng đợi từng mức và lượng còn lại theo luật đã khai. |
| CL2749 | F16 | Phân biệt ưu tiên giá với thứ tự nhập. Kiểm trường hợp “hai phía cùng có depth”. Đối chứng “đảo danh sách vẫn giữ event sequence”. Cần tính hàng đợi từng mức và lượng còn lại theo luật đã khai. |
| CL2750 | F16 | Phân biệt ưu tiên giá với thứ tự nhập. Kiểm trường hợp “hai phía cùng có depth”. Đối chứng “đổi sequence đúng một cặp”. Cần tính hàng đợi từng mức và lượng còn lại theo luật đã khai. |
| CL2751 | F16 | Phân biệt ưu tiên giá với thứ tự nhập. Kiểm trường hợp “hai phía cùng có depth”. Đối chứng “đổi giá một tick nhưng giữ tuổi”. Cần tính hàng đợi từng mức và lượng còn lại theo luật đã khai. |
| CL2752 | F16 | Phân biệt ưu tiên giá với thứ tự nhập. Kiểm trường hợp “hai phía cùng có depth”. Đối chứng “hủy đầu hàng rồi đặt lại”. Cần tính hàng đợi từng mức và lượng còn lại theo luật đã khai. |
| CL2753 | F16 | Phân biệt ưu tiên giá với thứ tự nhập. Kiểm trường hợp “hai phía cùng có depth”. Đối chứng “thêm IOC dò một lot sau cùng”. Cần tính hàng đợi từng mức và lượng còn lại theo luật đã khai. |
| CL2754 | F19 | Va chạm định danh giữa hai lần chuyển chủ. Kiểm trường hợp “đổi chủ trước receipt phí”. Đối chứng “nguồn cũ đi với operation mới”. Cần kiểm miền duy nhất và bất biến tiền trên lần nhập thứ ba. |
| CL2755 | F19 | Va chạm định danh giữa hai lần chuyển chủ. Kiểm trường hợp “đổi chủ trước receipt phí”. Đối chứng “operation cũ đi với nguồn mới”. Cần kiểm miền duy nhất và bất biến tiền trên lần nhập thứ ba. |
| CL2756 | F19 | Va chạm định danh giữa hai lần chuyển chủ. Kiểm trường hợp “đổi chủ trước receipt phí”. Đối chứng “trùng số nhưng khác loại bản ghi”. Cần kiểm miền duy nhất và bất biến tiền trên lần nhập thứ ba. |
| CL2757 | F19 | Va chạm định danh giữa hai lần chuyển chủ. Kiểm trường hợp “đổi chủ trước receipt phí”. Đối chứng “đảo chéo ID hai posting trước”. Cần kiểm miền duy nhất và bất biến tiền trên lần nhập thứ ba. |
| CL2758 | F19 | Va chạm định danh giữa hai lần chuyển chủ. Kiểm trường hợp “đổi chủ trước receipt phí”. Đối chứng “đối chứng hai số đều mới”. Cần kiểm miền duy nhất và bất biến tiền trên lần nhập thứ ba. |
| CL2759 | F19 | Va chạm định danh giữa hai lần chuyển chủ. Kiểm trường hợp “đổi chủ sau receipt phí”. Đối chứng “nguồn cũ đi với operation mới”. Cần kiểm miền duy nhất và bất biến tiền trên lần nhập thứ ba. |
| CL2760 | F19 | Va chạm định danh giữa hai lần chuyển chủ. Kiểm trường hợp “đổi chủ sau receipt phí”. Đối chứng “operation cũ đi với nguồn mới”. Cần kiểm miền duy nhất và bất biến tiền trên lần nhập thứ ba. |
| CL2761 | F19 | Va chạm định danh giữa hai lần chuyển chủ. Kiểm trường hợp “đổi chủ sau receipt phí”. Đối chứng “trùng số nhưng khác loại bản ghi”. Cần kiểm miền duy nhất và bất biến tiền trên lần nhập thứ ba. |
| CL2762 | F19 | Va chạm định danh giữa hai lần chuyển chủ. Kiểm trường hợp “đổi chủ sau receipt phí”. Đối chứng “đảo chéo ID hai posting trước”. Cần kiểm miền duy nhất và bất biến tiền trên lần nhập thứ ba. |
| CL2763 | F19 | Va chạm định danh giữa hai lần chuyển chủ. Kiểm trường hợp “đổi chủ sau receipt phí”. Đối chứng “đối chứng hai số đều mới”. Cần kiểm miền duy nhất và bất biến tiền trên lần nhập thứ ba. |
| CL2764 | F19 | Va chạm định danh giữa hai lần chuyển chủ. Kiểm trường hợp “đổi chủ lúc còn lệnh”. Đối chứng “nguồn cũ đi với operation mới”. Cần kiểm miền duy nhất và bất biến tiền trên lần nhập thứ ba. |
| CL2765 | F19 | Va chạm định danh giữa hai lần chuyển chủ. Kiểm trường hợp “đổi chủ lúc còn lệnh”. Đối chứng “operation cũ đi với nguồn mới”. Cần kiểm miền duy nhất và bất biến tiền trên lần nhập thứ ba. |
| CL2766 | F19 | Va chạm định danh giữa hai lần chuyển chủ. Kiểm trường hợp “đổi chủ lúc còn lệnh”. Đối chứng “trùng số nhưng khác loại bản ghi”. Cần kiểm miền duy nhất và bất biến tiền trên lần nhập thứ ba. |
| CL2767 | F19 | Va chạm định danh giữa hai lần chuyển chủ. Kiểm trường hợp “đổi chủ lúc còn lệnh”. Đối chứng “đảo chéo ID hai posting trước”. Cần kiểm miền duy nhất và bất biến tiền trên lần nhập thứ ba. |
| CL2768 | F19 | Va chạm định danh giữa hai lần chuyển chủ. Kiểm trường hợp “đổi chủ lúc còn lệnh”. Đối chứng “đối chứng hai số đều mới”. Cần kiểm miền duy nhất và bất biến tiền trên lần nhập thứ ba. |
| CL2769 | F19 | Va chạm định danh giữa hai lần chuyển chủ. Kiểm trường hợp “đổi chủ lúc flat”. Đối chứng “nguồn cũ đi với operation mới”. Cần kiểm miền duy nhất và bất biến tiền trên lần nhập thứ ba. |
| CL2770 | F19 | Va chạm định danh giữa hai lần chuyển chủ. Kiểm trường hợp “đổi chủ lúc flat”. Đối chứng “operation cũ đi với nguồn mới”. Cần kiểm miền duy nhất và bất biến tiền trên lần nhập thứ ba. |
| CL2771 | F19 | Va chạm định danh giữa hai lần chuyển chủ. Kiểm trường hợp “đổi chủ lúc flat”. Đối chứng “trùng số nhưng khác loại bản ghi”. Cần kiểm miền duy nhất và bất biến tiền trên lần nhập thứ ba. |
| CL2772 | F19 | Va chạm định danh giữa hai lần chuyển chủ. Kiểm trường hợp “đổi chủ lúc flat”. Đối chứng “đảo chéo ID hai posting trước”. Cần kiểm miền duy nhất và bất biến tiền trên lần nhập thứ ba. |
| CL2773 | F19 | Va chạm định danh giữa hai lần chuyển chủ. Kiểm trường hợp “đổi chủ lúc flat”. Đối chứng “đối chứng hai số đều mới”. Cần kiểm miền duy nhất và bất biến tiền trên lần nhập thứ ba. |
| CL2774 | F19 | Va chạm định danh giữa hai lần chuyển chủ. Kiểm trường hợp “đổi chủ khi còn nợ”. Đối chứng “nguồn cũ đi với operation mới”. Cần kiểm miền duy nhất và bất biến tiền trên lần nhập thứ ba. |
| CL2775 | F19 | Va chạm định danh giữa hai lần chuyển chủ. Kiểm trường hợp “đổi chủ khi còn nợ”. Đối chứng “operation cũ đi với nguồn mới”. Cần kiểm miền duy nhất và bất biến tiền trên lần nhập thứ ba. |
| CL2776 | F19 | Va chạm định danh giữa hai lần chuyển chủ. Kiểm trường hợp “đổi chủ khi còn nợ”. Đối chứng “trùng số nhưng khác loại bản ghi”. Cần kiểm miền duy nhất và bất biến tiền trên lần nhập thứ ba. |
| CL2777 | F19 | Va chạm định danh giữa hai lần chuyển chủ. Kiểm trường hợp “đổi chủ khi còn nợ”. Đối chứng “đảo chéo ID hai posting trước”. Cần kiểm miền duy nhất và bất biến tiền trên lần nhập thứ ba. |
| CL2778 | F19 | Va chạm định danh giữa hai lần chuyển chủ. Kiểm trường hợp “đổi chủ khi còn nợ”. Đối chứng “đối chứng hai số đều mới”. Cần kiểm miền duy nhất và bất biến tiền trên lần nhập thứ ba. |
| CL2779 | F20 | Liên kết chéo có cùng tổng PnL. Kiểm trường hợp “hai partial lệch phí”. Đối chứng “hoán vị ID nguồn theo cặp”. Cần đọc riêng từng root ở hai cutoff, không dùng tổng để chứng minh đúng liên kết. |
| CL2780 | F20 | Liên kết chéo có cùng tổng PnL. Kiểm trường hợp “hai partial lệch phí”. Đối chứng “giữ nguồn đổi ID report”. Cần đọc riêng từng root ở hai cutoff, không dùng tổng để chứng minh đúng liên kết. |
| CL2781 | F20 | Liên kết chéo có cùng tổng PnL. Kiểm trường hợp “hai partial lệch phí”. Đối chứng “giữ operation đảo thứ tự số order”. Cần đọc riêng từng root ở hai cutoff, không dùng tổng để chứng minh đúng liên kết. |
| CL2782 | F20 | Liên kết chéo có cùng tổng PnL. Kiểm trường hợp “hai partial lệch phí”. Đối chứng “dùng số operation của hàng trước làm nguồn”. Cần đọc riêng từng root ở hai cutoff, không dùng tổng để chứng minh đúng liên kết. |
| CL2783 | F20 | Liên kết chéo có cùng tổng PnL. Kiểm trường hợp “hai partial lệch phí”. Đối chứng “dời một receipt qua snapshot”. Cần đọc riêng từng root ở hai cutoff, không dùng tổng để chứng minh đúng liên kết. |
| CL2784 | F20 | Liên kết chéo có cùng tổng PnL. Kiểm trường hợp “hai lần đóng khác giá”. Đối chứng “hoán vị ID nguồn theo cặp”. Cần đọc riêng từng root ở hai cutoff, không dùng tổng để chứng minh đúng liên kết. |
| CL2785 | F20 | Liên kết chéo có cùng tổng PnL. Kiểm trường hợp “hai lần đóng khác giá”. Đối chứng “giữ nguồn đổi ID report”. Cần đọc riêng từng root ở hai cutoff, không dùng tổng để chứng minh đúng liên kết. |
| CL2786 | F20 | Liên kết chéo có cùng tổng PnL. Kiểm trường hợp “hai lần đóng khác giá”. Đối chứng “giữ operation đảo thứ tự số order”. Cần đọc riêng từng root ở hai cutoff, không dùng tổng để chứng minh đúng liên kết. |
| CL2787 | F20 | Liên kết chéo có cùng tổng PnL. Kiểm trường hợp “hai lần đóng khác giá”. Đối chứng “dùng số operation của hàng trước làm nguồn”. Cần đọc riêng từng root ở hai cutoff, không dùng tổng để chứng minh đúng liên kết. |
| CL2788 | F20 | Liên kết chéo có cùng tổng PnL. Kiểm trường hợp “hai lần đóng khác giá”. Đối chứng “dời một receipt qua snapshot”. Cần đọc riêng từng root ở hai cutoff, không dùng tổng để chứng minh đúng liên kết. |
| CL2789 | F20 | Liên kết chéo có cùng tổng PnL. Kiểm trường hợp “hai mã cùng notional”. Đối chứng “hoán vị ID nguồn theo cặp”. Cần đọc riêng từng root ở hai cutoff, không dùng tổng để chứng minh đúng liên kết. |
| CL2790 | F20 | Liên kết chéo có cùng tổng PnL. Kiểm trường hợp “hai mã cùng notional”. Đối chứng “giữ nguồn đổi ID report”. Cần đọc riêng từng root ở hai cutoff, không dùng tổng để chứng minh đúng liên kết. |
| CL2791 | F20 | Liên kết chéo có cùng tổng PnL. Kiểm trường hợp “hai mã cùng notional”. Đối chứng “giữ operation đảo thứ tự số order”. Cần đọc riêng từng root ở hai cutoff, không dùng tổng để chứng minh đúng liên kết. |
| CL2792 | F20 | Liên kết chéo có cùng tổng PnL. Kiểm trường hợp “hai mã cùng notional”. Đối chứng “dùng số operation của hàng trước làm nguồn”. Cần đọc riêng từng root ở hai cutoff, không dùng tổng để chứng minh đúng liên kết. |
| CL2793 | F20 | Liên kết chéo có cùng tổng PnL. Kiểm trường hợp “hai mã cùng notional”. Đối chứng “dời một receipt qua snapshot”. Cần đọc riêng từng root ở hai cutoff, không dùng tổng để chứng minh đúng liên kết. |
| CL2794 | F20 | Liên kết chéo có cùng tổng PnL. Kiểm trường hợp “hai lệnh chung correlation”. Đối chứng “hoán vị ID nguồn theo cặp”. Cần đọc riêng từng root ở hai cutoff, không dùng tổng để chứng minh đúng liên kết. |
| CL2795 | F20 | Liên kết chéo có cùng tổng PnL. Kiểm trường hợp “hai lệnh chung correlation”. Đối chứng “giữ nguồn đổi ID report”. Cần đọc riêng từng root ở hai cutoff, không dùng tổng để chứng minh đúng liên kết. |
| CL2796 | F20 | Liên kết chéo có cùng tổng PnL. Kiểm trường hợp “hai lệnh chung correlation”. Đối chứng “giữ operation đảo thứ tự số order”. Cần đọc riêng từng root ở hai cutoff, không dùng tổng để chứng minh đúng liên kết. |
| CL2797 | F20 | Liên kết chéo có cùng tổng PnL. Kiểm trường hợp “hai lệnh chung correlation”. Đối chứng “dùng số operation của hàng trước làm nguồn”. Cần đọc riêng từng root ở hai cutoff, không dùng tổng để chứng minh đúng liên kết. |
| CL2798 | F20 | Liên kết chéo có cùng tổng PnL. Kiểm trường hợp “hai lệnh chung correlation”. Đối chứng “dời một receipt qua snapshot”. Cần đọc riêng từng root ở hai cutoff, không dùng tổng để chứng minh đúng liên kết. |
| CL2799 | F20 | Liên kết chéo có cùng tổng PnL. Kiểm trường hợp “hai lần sửa tiền ngược dấu”. Đối chứng “hoán vị ID nguồn theo cặp”. Cần đọc riêng từng root ở hai cutoff, không dùng tổng để chứng minh đúng liên kết. |
| CL2800 | F20 | Liên kết chéo có cùng tổng PnL. Kiểm trường hợp “hai lần sửa tiền ngược dấu”. Đối chứng “giữ nguồn đổi ID report”. Cần đọc riêng từng root ở hai cutoff, không dùng tổng để chứng minh đúng liên kết. |
| CL2801 | F20 | Liên kết chéo có cùng tổng PnL. Kiểm trường hợp “hai lần sửa tiền ngược dấu”. Đối chứng “giữ operation đảo thứ tự số order”. Cần đọc riêng từng root ở hai cutoff, không dùng tổng để chứng minh đúng liên kết. |
| CL2802 | F20 | Liên kết chéo có cùng tổng PnL. Kiểm trường hợp “hai lần sửa tiền ngược dấu”. Đối chứng “dùng số operation của hàng trước làm nguồn”. Cần đọc riêng từng root ở hai cutoff, không dùng tổng để chứng minh đúng liên kết. |
| CL2803 | F20 | Liên kết chéo có cùng tổng PnL. Kiểm trường hợp “hai lần sửa tiền ngược dấu”. Đối chứng “dời một receipt qua snapshot”. Cần đọc riêng từng root ở hai cutoff, không dùng tổng để chứng minh đúng liên kết. |
