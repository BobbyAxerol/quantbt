# CL1604–1803 · Khớp intrabar và liên kết báo cáo V6

Bobby giao tiếp các vòng kiểm định ngày 23/12/2026 UTC. Đọc AGENTS.md,
[kế hoạch](implement.md#cl1604-cl2603), [guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#cl1604-cl2603),
[handoff](QUANTBT_CLAUDE_EXECUTION_HANDOFF_VI.md),
[phiếu trước](QUANTBT_CLAUDE_EXECUTION_CL1444_CL1603_VI.md),
[quy trình niêm](QUANTBT_CLAUDE_EXECUTION_CL564_CL603_VI.md)
và [cleanup](../docs/BUILD_TEST_CLEANUP.md).

## Bàn giao và phạm vi

Giữ tám nhóm soạn cùng một người đọc chéo và tính tay, tính chung với
các vòng đang chạy. Giữ trần chung của phiếu trước.
Mỗi nhóm chốt dải đang giữ rồi nhận một dải bên dưới, không phải đợi
nhóm khác. Một ID một người giữ. Ghi ACK theo SHA256 và START dưới flock
trong CHANNEL theo REVIEW_OWNER. Nếu chuyển ID, ghi trước khi chạy.
Nhắc khi cả hàng còn 100, 30 và 5 ID. Bàn giao từng ID và đối chứng nhỏ nhất ngay
khi có. Chốt FINAL_CL1604_CL1803_VI.md và WAITING khi xong nếu chưa có phiếu mới.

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

## Chạy liên tục qua đêm · Phiếu 1/5

[Điều phối CL1604–2603](implement.md#cl1604-cl2603). Ghi ACK hash một
lần cho từng phiếu hoặc cả bộ. Nhóm giữ dải thứ k đi tiếp dải thứ k ở
phiếu sau khi đã bàn giao dải mình, kể cả khi nhóm khác chưa xong.
Mỗi dải 25 ID, đọc chéo theo 4 ID và cả ID cuối. Không mở thêm nhóm,
slot hay worker cho phiếu mới. Giữ tổng ngân sách như trên cho cả năm
phiếu cùng lúc. Nếu nhóm hết việc, nhận dải chưa có người giữ qua
CHANNEL, hoặc kiểm lại các ca thiếu bằng chứng. Ghi START trước khi làm.
Tiếp theo [CL1804–2003](QUANTBT_CLAUDE_EXECUTION_CL1804_CL2003_VI.md).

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

| Dải | Owner kiểm | Phạm vi |
|---|---|---|
| CL1604–1628 | F17 | V4/V5 ưu tiên thoát sau sửa lệnh |
| CL1629–1653 | F17 | BAR1M kích hoạt rồi hồi giá |
| CL1654–1678 | F15 | Hai owner tranh tiền khi lệnh đến muộn |
| CL1679–1703 | F10 | Rebate đến sau quyết định vay |
| CL1704–1728 | F18 | Xử lý mark quá hạn khi còn lệnh |
| CL1729–1753 | F14 | Post-only trên book nạp trước |
| CL1754–1778 | F19 | Nhập lại nguồn qua chuỗi ba chủ phiên |
| CL1779–1803 | F20 | V6 so V2 khi nguồn khác operation |

| ID | Nhóm | Tình huống và đối chứng |
|---|---|---|
| CL1604 | F17 | V4/V5 ưu tiên thoát sau sửa lệnh. Kiểm đưa TP sát một tick với đối chứng “ACK mới trễ hơn Open”. Yêu cầu đối chiếu revision có hiệu lực, giá và phần sống của OCO. |
| CL1605 | F17 | V4/V5 ưu tiên thoát sau sửa lệnh. Kiểm đưa TP sát một tick với đối chứng “chạm lại giá cũ trước ACK”. Yêu cầu đối chiếu revision có hiệu lực, giá và phần sống của OCO. |
| CL1606 | F17 | V4/V5 ưu tiên thoát sau sửa lệnh. Kiểm đưa TP sát một tick với đối chứng “chạm đồng thời giá cũ và mới”. Yêu cầu đối chiếu revision có hiệu lực, giá và phần sống của OCO. |
| CL1607 | F17 | V4/V5 ưu tiên thoát sau sửa lệnh. Kiểm đưa TP sát một tick với đối chứng “restore giữa gửi và nhận”. Yêu cầu đối chiếu revision có hiệu lực, giá và phần sống của OCO. |
| CL1608 | F17 | V4/V5 ưu tiên thoát sau sửa lệnh. Kiểm đưa TP sát một tick với đối chứng “thay đổi râu sau chạm đầu”. Yêu cầu đối chiếu revision có hiệu lực, giá và phần sống của OCO. |
| CL1609 | F17 | V4/V5 ưu tiên thoát sau sửa lệnh. Kiểm dịch SL vào trong spread với đối chứng “ACK mới trễ hơn Open”. Yêu cầu đối chiếu revision có hiệu lực, giá và phần sống của OCO. |
| CL1610 | F17 | V4/V5 ưu tiên thoát sau sửa lệnh. Kiểm dịch SL vào trong spread với đối chứng “chạm lại giá cũ trước ACK”. Yêu cầu đối chiếu revision có hiệu lực, giá và phần sống của OCO. |
| CL1611 | F17 | V4/V5 ưu tiên thoát sau sửa lệnh. Kiểm dịch SL vào trong spread với đối chứng “chạm đồng thời giá cũ và mới”. Yêu cầu đối chiếu revision có hiệu lực, giá và phần sống của OCO. |
| CL1612 | F17 | V4/V5 ưu tiên thoát sau sửa lệnh. Kiểm dịch SL vào trong spread với đối chứng “restore giữa gửi và nhận”. Yêu cầu đối chiếu revision có hiệu lực, giá và phần sống của OCO. |
| CL1613 | F17 | V4/V5 ưu tiên thoát sau sửa lệnh. Kiểm dịch SL vào trong spread với đối chứng “thay đổi râu sau chạm đầu”. Yêu cầu đối chiếu revision có hiệu lực, giá và phần sống của OCO. |
| CL1614 | F17 | V4/V5 ưu tiên thoát sau sửa lệnh. Kiểm thay entry LIMIT bằng MARKET với đối chứng “ACK mới trễ hơn Open”. Yêu cầu đối chiếu revision có hiệu lực, giá và phần sống của OCO. |
| CL1615 | F17 | V4/V5 ưu tiên thoát sau sửa lệnh. Kiểm thay entry LIMIT bằng MARKET với đối chứng “chạm lại giá cũ trước ACK”. Yêu cầu đối chiếu revision có hiệu lực, giá và phần sống của OCO. |
| CL1616 | F17 | V4/V5 ưu tiên thoát sau sửa lệnh. Kiểm thay entry LIMIT bằng MARKET với đối chứng “chạm đồng thời giá cũ và mới”. Yêu cầu đối chiếu revision có hiệu lực, giá và phần sống của OCO. |
| CL1617 | F17 | V4/V5 ưu tiên thoát sau sửa lệnh. Kiểm thay entry LIMIT bằng MARKET với đối chứng “restore giữa gửi và nhận”. Yêu cầu đối chiếu revision có hiệu lực, giá và phần sống của OCO. |
| CL1618 | F17 | V4/V5 ưu tiên thoát sau sửa lệnh. Kiểm thay entry LIMIT bằng MARKET với đối chứng “thay đổi râu sau chạm đầu”. Yêu cầu đối chiếu revision có hiệu lực, giá và phần sống của OCO. |
| CL1619 | F17 | V4/V5 ưu tiên thoát sau sửa lệnh. Kiểm giảm cha còn đúng lượng khớp với đối chứng “ACK mới trễ hơn Open”. Yêu cầu đối chiếu revision có hiệu lực, giá và phần sống của OCO. |
| CL1620 | F17 | V4/V5 ưu tiên thoát sau sửa lệnh. Kiểm giảm cha còn đúng lượng khớp với đối chứng “chạm lại giá cũ trước ACK”. Yêu cầu đối chiếu revision có hiệu lực, giá và phần sống của OCO. |
| CL1621 | F17 | V4/V5 ưu tiên thoát sau sửa lệnh. Kiểm giảm cha còn đúng lượng khớp với đối chứng “chạm đồng thời giá cũ và mới”. Yêu cầu đối chiếu revision có hiệu lực, giá và phần sống của OCO. |
| CL1622 | F17 | V4/V5 ưu tiên thoát sau sửa lệnh. Kiểm giảm cha còn đúng lượng khớp với đối chứng “restore giữa gửi và nhận”. Yêu cầu đối chiếu revision có hiệu lực, giá và phần sống của OCO. |
| CL1623 | F17 | V4/V5 ưu tiên thoát sau sửa lệnh. Kiểm giảm cha còn đúng lượng khớp với đối chứng “thay đổi râu sau chạm đầu”. Yêu cầu đối chiếu revision có hiệu lực, giá và phần sống của OCO. |
| CL1624 | F17 | V4/V5 ưu tiên thoát sau sửa lệnh. Kiểm đổi TIF của phần chưa khớp với đối chứng “ACK mới trễ hơn Open”. Yêu cầu đối chiếu revision có hiệu lực, giá và phần sống của OCO. |
| CL1625 | F17 | V4/V5 ưu tiên thoát sau sửa lệnh. Kiểm đổi TIF của phần chưa khớp với đối chứng “chạm lại giá cũ trước ACK”. Yêu cầu đối chiếu revision có hiệu lực, giá và phần sống của OCO. |
| CL1626 | F17 | V4/V5 ưu tiên thoát sau sửa lệnh. Kiểm đổi TIF của phần chưa khớp với đối chứng “chạm đồng thời giá cũ và mới”. Yêu cầu đối chiếu revision có hiệu lực, giá và phần sống của OCO. |
| CL1627 | F17 | V4/V5 ưu tiên thoát sau sửa lệnh. Kiểm đổi TIF của phần chưa khớp với đối chứng “restore giữa gửi và nhận”. Yêu cầu đối chiếu revision có hiệu lực, giá và phần sống của OCO. |
| CL1628 | F17 | V4/V5 ưu tiên thoát sau sửa lệnh. Kiểm đổi TIF của phần chưa khớp với đối chứng “thay đổi râu sau chạm đầu”. Yêu cầu đối chiếu revision có hiệu lực, giá và phần sống của OCO. |
| CL1629 | F17 | BAR1M kích hoạt rồi hồi giá. Kiểm BUY stop vượt gap với đối chứng “gấp đôi volume sau trigger”. Yêu cầu so trigger và fill riêng, khóa lịch dùng volume. |
| CL1630 | F17 | BAR1M kích hoạt rồi hồi giá. Kiểm BUY stop vượt gap với đối chứng “chèn đỉnh cũ trước entry”. Yêu cầu so trigger và fill riêng, khóa lịch dùng volume. |
| CL1631 | F17 | BAR1M kích hoạt rồi hồi giá. Kiểm BUY stop vượt gap với đối chứng “đổi close giữ tiền tố”. Yêu cầu so trigger và fill riêng, khóa lịch dùng volume. |
| CL1632 | F17 | BAR1M kích hoạt rồi hồi giá. Kiểm BUY stop vượt gap với đối chứng “dời mark sau seal một ns”. Yêu cầu so trigger và fill riêng, khóa lịch dùng volume. |
| CL1633 | F17 | BAR1M kích hoạt rồi hồi giá. Kiểm BUY stop vượt gap với đối chứng “phát lại từ trước ACK”. Yêu cầu so trigger và fill riêng, khóa lịch dùng volume. |
| CL1634 | F17 | BAR1M kích hoạt rồi hồi giá. Kiểm SELL stop mất một mức với đối chứng “gấp đôi volume sau trigger”. Yêu cầu so trigger và fill riêng, khóa lịch dùng volume. |
| CL1635 | F17 | BAR1M kích hoạt rồi hồi giá. Kiểm SELL stop mất một mức với đối chứng “chèn đỉnh cũ trước entry”. Yêu cầu so trigger và fill riêng, khóa lịch dùng volume. |
| CL1636 | F17 | BAR1M kích hoạt rồi hồi giá. Kiểm SELL stop mất một mức với đối chứng “đổi close giữ tiền tố”. Yêu cầu so trigger và fill riêng, khóa lịch dùng volume. |
| CL1637 | F17 | BAR1M kích hoạt rồi hồi giá. Kiểm SELL stop mất một mức với đối chứng “dời mark sau seal một ns”. Yêu cầu so trigger và fill riêng, khóa lịch dùng volume. |
| CL1638 | F17 | BAR1M kích hoạt rồi hồi giá. Kiểm SELL stop mất một mức với đối chứng “phát lại từ trước ACK”. Yêu cầu so trigger và fill riêng, khóa lịch dùng volume. |
| CL1639 | F17 | BAR1M kích hoạt rồi hồi giá. Kiểm trailing long đi qua đỉnh đôi với đối chứng “gấp đôi volume sau trigger”. Yêu cầu so trigger và fill riêng, khóa lịch dùng volume. |
| CL1640 | F17 | BAR1M kích hoạt rồi hồi giá. Kiểm trailing long đi qua đỉnh đôi với đối chứng “chèn đỉnh cũ trước entry”. Yêu cầu so trigger và fill riêng, khóa lịch dùng volume. |
| CL1641 | F17 | BAR1M kích hoạt rồi hồi giá. Kiểm trailing long đi qua đỉnh đôi với đối chứng “đổi close giữ tiền tố”. Yêu cầu so trigger và fill riêng, khóa lịch dùng volume. |
| CL1642 | F17 | BAR1M kích hoạt rồi hồi giá. Kiểm trailing long đi qua đỉnh đôi với đối chứng “dời mark sau seal một ns”. Yêu cầu so trigger và fill riêng, khóa lịch dùng volume. |
| CL1643 | F17 | BAR1M kích hoạt rồi hồi giá. Kiểm trailing long đi qua đỉnh đôi với đối chứng “phát lại từ trước ACK”. Yêu cầu so trigger và fill riêng, khóa lịch dùng volume. |
| CL1644 | F17 | BAR1M kích hoạt rồi hồi giá. Kiểm trailing short tạo đáy đôi với đối chứng “gấp đôi volume sau trigger”. Yêu cầu so trigger và fill riêng, khóa lịch dùng volume. |
| CL1645 | F17 | BAR1M kích hoạt rồi hồi giá. Kiểm trailing short tạo đáy đôi với đối chứng “chèn đỉnh cũ trước entry”. Yêu cầu so trigger và fill riêng, khóa lịch dùng volume. |
| CL1646 | F17 | BAR1M kích hoạt rồi hồi giá. Kiểm trailing short tạo đáy đôi với đối chứng “đổi close giữ tiền tố”. Yêu cầu so trigger và fill riêng, khóa lịch dùng volume. |
| CL1647 | F17 | BAR1M kích hoạt rồi hồi giá. Kiểm trailing short tạo đáy đôi với đối chứng “dời mark sau seal một ns”. Yêu cầu so trigger và fill riêng, khóa lịch dùng volume. |
| CL1648 | F17 | BAR1M kích hoạt rồi hồi giá. Kiểm trailing short tạo đáy đôi với đối chứng “phát lại từ trước ACK”. Yêu cầu so trigger và fill riêng, khóa lịch dùng volume. |
| CL1649 | F17 | BAR1M kích hoạt rồi hồi giá. Kiểm TP limit sau partial entry với đối chứng “gấp đôi volume sau trigger”. Yêu cầu so trigger và fill riêng, khóa lịch dùng volume. |
| CL1650 | F17 | BAR1M kích hoạt rồi hồi giá. Kiểm TP limit sau partial entry với đối chứng “chèn đỉnh cũ trước entry”. Yêu cầu so trigger và fill riêng, khóa lịch dùng volume. |
| CL1651 | F17 | BAR1M kích hoạt rồi hồi giá. Kiểm TP limit sau partial entry với đối chứng “đổi close giữ tiền tố”. Yêu cầu so trigger và fill riêng, khóa lịch dùng volume. |
| CL1652 | F17 | BAR1M kích hoạt rồi hồi giá. Kiểm TP limit sau partial entry với đối chứng “dời mark sau seal một ns”. Yêu cầu so trigger và fill riêng, khóa lịch dùng volume. |
| CL1653 | F17 | BAR1M kích hoạt rồi hồi giá. Kiểm TP limit sau partial entry với đối chứng “phát lại từ trước ACK”. Yêu cầu so trigger và fill riêng, khóa lịch dùng volume. |
| CL1654 | F15 | Hai owner tranh tiền khi lệnh đến muộn. Kiểm A tăng vị thế B thoát với đối chứng “đảo input giữ thứ tự native”. Yêu cầu cộng quyền giảm theo từng owner và đối soát tồn thật. |
| CL1655 | F15 | Hai owner tranh tiền khi lệnh đến muộn. Kiểm A tăng vị thế B thoát với đối chứng “đổi tên owner không đổi ưu tiên”. Yêu cầu cộng quyền giảm theo từng owner và đối soát tồn thật. |
| CL1656 | F15 | Hai owner tranh tiền khi lệnh đến muộn. Kiểm A tăng vị thế B thoát với đối chứng “đổi giờ nhận A qua B”. Yêu cầu cộng quyền giảm theo từng owner và đối soát tồn thật. |
| CL1657 | F15 | Hai owner tranh tiền khi lệnh đến muộn. Kiểm A tăng vị thế B thoát với đối chứng “chặn riêng lệnh thứ hai”. Yêu cầu cộng quyền giảm theo từng owner và đối soát tồn thật. |
| CL1658 | F15 | Hai owner tranh tiền khi lệnh đến muộn. Kiểm A tăng vị thế B thoát với đối chứng “restore sau báo cáo đầu”. Yêu cầu cộng quyền giảm theo từng owner và đối soát tồn thật. |
| CL1659 | F15 | Hai owner tranh tiền khi lệnh đến muộn. Kiểm A và B giảm cùng chiều với đối chứng “đảo input giữ thứ tự native”. Yêu cầu cộng quyền giảm theo từng owner và đối soát tồn thật. |
| CL1660 | F15 | Hai owner tranh tiền khi lệnh đến muộn. Kiểm A và B giảm cùng chiều với đối chứng “đổi tên owner không đổi ưu tiên”. Yêu cầu cộng quyền giảm theo từng owner và đối soát tồn thật. |
| CL1661 | F15 | Hai owner tranh tiền khi lệnh đến muộn. Kiểm A và B giảm cùng chiều với đối chứng “đổi giờ nhận A qua B”. Yêu cầu cộng quyền giảm theo từng owner và đối soát tồn thật. |
| CL1662 | F15 | Hai owner tranh tiền khi lệnh đến muộn. Kiểm A và B giảm cùng chiều với đối chứng “chặn riêng lệnh thứ hai”. Yêu cầu cộng quyền giảm theo từng owner và đối soát tồn thật. |
| CL1663 | F15 | Hai owner tranh tiền khi lệnh đến muộn. Kiểm A và B giảm cùng chiều với đối chứng “restore sau báo cáo đầu”. Yêu cầu cộng quyền giảm theo từng owner và đối soát tồn thật. |
| CL1664 | F15 | Hai owner tranh tiền khi lệnh đến muộn. Kiểm A đảo B giữ TP với đối chứng “đảo input giữ thứ tự native”. Yêu cầu cộng quyền giảm theo từng owner và đối soát tồn thật. |
| CL1665 | F15 | Hai owner tranh tiền khi lệnh đến muộn. Kiểm A đảo B giữ TP với đối chứng “đổi tên owner không đổi ưu tiên”. Yêu cầu cộng quyền giảm theo từng owner và đối soát tồn thật. |
| CL1666 | F15 | Hai owner tranh tiền khi lệnh đến muộn. Kiểm A đảo B giữ TP với đối chứng “đổi giờ nhận A qua B”. Yêu cầu cộng quyền giảm theo từng owner và đối soát tồn thật. |
| CL1667 | F15 | Hai owner tranh tiền khi lệnh đến muộn. Kiểm A đảo B giữ TP với đối chứng “chặn riêng lệnh thứ hai”. Yêu cầu cộng quyền giảm theo từng owner và đối soát tồn thật. |
| CL1668 | F15 | Hai owner tranh tiền khi lệnh đến muộn. Kiểm A đảo B giữ TP với đối chứng “restore sau báo cáo đầu”. Yêu cầu cộng quyền giảm theo từng owner và đối soát tồn thật. |
| CL1669 | F15 | Hai owner tranh tiền khi lệnh đến muộn. Kiểm A hủy hết B vào với đối chứng “đảo input giữ thứ tự native”. Yêu cầu cộng quyền giảm theo từng owner và đối soát tồn thật. |
| CL1670 | F15 | Hai owner tranh tiền khi lệnh đến muộn. Kiểm A hủy hết B vào với đối chứng “đổi tên owner không đổi ưu tiên”. Yêu cầu cộng quyền giảm theo từng owner và đối soát tồn thật. |
| CL1671 | F15 | Hai owner tranh tiền khi lệnh đến muộn. Kiểm A hủy hết B vào với đối chứng “đổi giờ nhận A qua B”. Yêu cầu cộng quyền giảm theo từng owner và đối soát tồn thật. |
| CL1672 | F15 | Hai owner tranh tiền khi lệnh đến muộn. Kiểm A hủy hết B vào với đối chứng “chặn riêng lệnh thứ hai”. Yêu cầu cộng quyền giảm theo từng owner và đối soát tồn thật. |
| CL1673 | F15 | Hai owner tranh tiền khi lệnh đến muộn. Kiểm A hủy hết B vào với đối chứng “restore sau báo cáo đầu”. Yêu cầu cộng quyền giảm theo từng owner và đối soát tồn thật. |
| CL1674 | F15 | Hai owner tranh tiền khi lệnh đến muộn. Kiểm A rút ý định B thay thế với đối chứng “đảo input giữ thứ tự native”. Yêu cầu cộng quyền giảm theo từng owner và đối soát tồn thật. |
| CL1675 | F15 | Hai owner tranh tiền khi lệnh đến muộn. Kiểm A rút ý định B thay thế với đối chứng “đổi tên owner không đổi ưu tiên”. Yêu cầu cộng quyền giảm theo từng owner và đối soát tồn thật. |
| CL1676 | F15 | Hai owner tranh tiền khi lệnh đến muộn. Kiểm A rút ý định B thay thế với đối chứng “đổi giờ nhận A qua B”. Yêu cầu cộng quyền giảm theo từng owner và đối soát tồn thật. |
| CL1677 | F15 | Hai owner tranh tiền khi lệnh đến muộn. Kiểm A rút ý định B thay thế với đối chứng “chặn riêng lệnh thứ hai”. Yêu cầu cộng quyền giảm theo từng owner và đối soát tồn thật. |
| CL1678 | F15 | Hai owner tranh tiền khi lệnh đến muộn. Kiểm A rút ý định B thay thế với đối chứng “restore sau báo cáo đầu”. Yêu cầu cộng quyền giảm theo từng owner và đối soát tồn thật. |
| CL1679 | F10 | Rebate đến sau quyết định vay. Kiểm credit đúng một đơn vị với đối chứng “thiếu tiền trước khi giữ IM”. Yêu cầu so ngân sách trước admission với từng posting đã biết. |
| CL1680 | F10 | Rebate đến sau quyết định vay. Kiểm credit đúng một đơn vị với đối chứng “vừa đủ sau khi ghi phí”. Yêu cầu so ngân sách trước admission với từng posting đã biết. |
| CL1681 | F10 | Rebate đến sau quyết định vay. Kiểm credit đúng một đơn vị với đối chứng “amend làm tăng nợ dự kiến”. Yêu cầu so ngân sách trước admission với từng posting đã biết. |
| CL1682 | F10 | Rebate đến sau quyết định vay. Kiểm credit đúng một đơn vị với đối chứng “hủy lệnh cũ trước payment”. Yêu cầu so ngân sách trước admission với từng posting đã biết. |
| CL1683 | F10 | Rebate đến sau quyết định vay. Kiểm credit đúng một đơn vị với đối chứng “đổi dấu khoản tương lai”. Yêu cầu so ngân sách trước admission với từng posting đã biết. |
| CL1684 | F10 | Rebate đến sau quyết định vay. Kiểm hoàn phí hai phần với đối chứng “thiếu tiền trước khi giữ IM”. Yêu cầu so ngân sách trước admission với từng posting đã biết. |
| CL1685 | F10 | Rebate đến sau quyết định vay. Kiểm hoàn phí hai phần với đối chứng “vừa đủ sau khi ghi phí”. Yêu cầu so ngân sách trước admission với từng posting đã biết. |
| CL1686 | F10 | Rebate đến sau quyết định vay. Kiểm hoàn phí hai phần với đối chứng “amend làm tăng nợ dự kiến”. Yêu cầu so ngân sách trước admission với từng posting đã biết. |
| CL1687 | F10 | Rebate đến sau quyết định vay. Kiểm hoàn phí hai phần với đối chứng “hủy lệnh cũ trước payment”. Yêu cầu so ngân sách trước admission với từng posting đã biết. |
| CL1688 | F10 | Rebate đến sau quyết định vay. Kiểm hoàn phí hai phần với đối chứng “đổi dấu khoản tương lai”. Yêu cầu so ngân sách trước admission với từng posting đã biết. |
| CL1689 | F10 | Rebate đến sau quyết định vay. Kiểm rebate khác đồng với đối chứng “thiếu tiền trước khi giữ IM”. Yêu cầu so ngân sách trước admission với từng posting đã biết. |
| CL1690 | F10 | Rebate đến sau quyết định vay. Kiểm rebate khác đồng với đối chứng “vừa đủ sau khi ghi phí”. Yêu cầu so ngân sách trước admission với từng posting đã biết. |
| CL1691 | F10 | Rebate đến sau quyết định vay. Kiểm rebate khác đồng với đối chứng “amend làm tăng nợ dự kiến”. Yêu cầu so ngân sách trước admission với từng posting đã biết. |
| CL1692 | F10 | Rebate đến sau quyết định vay. Kiểm rebate khác đồng với đối chứng “hủy lệnh cũ trước payment”. Yêu cầu so ngân sách trước admission với từng posting đã biết. |
| CL1693 | F10 | Rebate đến sau quyết định vay. Kiểm rebate khác đồng với đối chứng “đổi dấu khoản tương lai”. Yêu cầu so ngân sách trước admission với từng posting đã biết. |
| CL1694 | F10 | Rebate đến sau quyết định vay. Kiểm maker chuyển taker với đối chứng “thiếu tiền trước khi giữ IM”. Yêu cầu so ngân sách trước admission với từng posting đã biết. |
| CL1695 | F10 | Rebate đến sau quyết định vay. Kiểm maker chuyển taker với đối chứng “vừa đủ sau khi ghi phí”. Yêu cầu so ngân sách trước admission với từng posting đã biết. |
| CL1696 | F10 | Rebate đến sau quyết định vay. Kiểm maker chuyển taker với đối chứng “amend làm tăng nợ dự kiến”. Yêu cầu so ngân sách trước admission với từng posting đã biết. |
| CL1697 | F10 | Rebate đến sau quyết định vay. Kiểm maker chuyển taker với đối chứng “hủy lệnh cũ trước payment”. Yêu cầu so ngân sách trước admission với từng posting đã biết. |
| CL1698 | F10 | Rebate đến sau quyết định vay. Kiểm maker chuyển taker với đối chứng “đổi dấu khoản tương lai”. Yêu cầu so ngân sách trước admission với từng posting đã biết. |
| CL1699 | F10 | Rebate đến sau quyết định vay. Kiểm rebate bị đảo với đối chứng “thiếu tiền trước khi giữ IM”. Yêu cầu so ngân sách trước admission với từng posting đã biết. |
| CL1700 | F10 | Rebate đến sau quyết định vay. Kiểm rebate bị đảo với đối chứng “vừa đủ sau khi ghi phí”. Yêu cầu so ngân sách trước admission với từng posting đã biết. |
| CL1701 | F10 | Rebate đến sau quyết định vay. Kiểm rebate bị đảo với đối chứng “amend làm tăng nợ dự kiến”. Yêu cầu so ngân sách trước admission với từng posting đã biết. |
| CL1702 | F10 | Rebate đến sau quyết định vay. Kiểm rebate bị đảo với đối chứng “hủy lệnh cũ trước payment”. Yêu cầu so ngân sách trước admission với từng posting đã biết. |
| CL1703 | F10 | Rebate đến sau quyết định vay. Kiểm rebate bị đảo với đối chứng “đổi dấu khoản tương lai”. Yêu cầu so ngân sách trước admission với từng posting đã biết. |
| CL1704 | F18 | Xử lý mark quá hạn khi còn lệnh. Kiểm đang flat với đối chứng “mark mới nhận trước hạn một ns”. Yêu cầu ghi thời điểm quyết định, phân biệt stale với thiếu nguồn. |
| CL1705 | F18 | Xử lý mark quá hạn khi còn lệnh. Kiểm đang flat với đối chứng “nhận đúng hạn”. Yêu cầu ghi thời điểm quyết định, phân biệt stale với thiếu nguồn. |
| CL1706 | F18 | Xử lý mark quá hạn khi còn lệnh. Kiểm đang flat với đối chứng “nhận sau hạn một ns”. Yêu cầu ghi thời điểm quyết định, phân biệt stale với thiếu nguồn. |
| CL1707 | F18 | Xử lý mark quá hạn khi còn lệnh. Kiểm đang flat với đối chứng “nguồn cũ sửa sau nhận mới”. Yêu cầu ghi thời điểm quyết định, phân biệt stale với thiếu nguồn. |
| CL1708 | F18 | Xử lý mark quá hạn khi còn lệnh. Kiểm đang flat với đối chứng “không có mark thay thế”. Yêu cầu ghi thời điểm quyết định, phân biệt stale với thiếu nguồn. |
| CL1709 | F18 | Xử lý mark quá hạn khi còn lệnh. Kiểm long sát MM với đối chứng “mark mới nhận trước hạn một ns”. Yêu cầu ghi thời điểm quyết định, phân biệt stale với thiếu nguồn. |
| CL1710 | F18 | Xử lý mark quá hạn khi còn lệnh. Kiểm long sát MM với đối chứng “nhận đúng hạn”. Yêu cầu ghi thời điểm quyết định, phân biệt stale với thiếu nguồn. |
| CL1711 | F18 | Xử lý mark quá hạn khi còn lệnh. Kiểm long sát MM với đối chứng “nhận sau hạn một ns”. Yêu cầu ghi thời điểm quyết định, phân biệt stale với thiếu nguồn. |
| CL1712 | F18 | Xử lý mark quá hạn khi còn lệnh. Kiểm long sát MM với đối chứng “nguồn cũ sửa sau nhận mới”. Yêu cầu ghi thời điểm quyết định, phân biệt stale với thiếu nguồn. |
| CL1713 | F18 | Xử lý mark quá hạn khi còn lệnh. Kiểm long sát MM với đối chứng “không có mark thay thế”. Yêu cầu ghi thời điểm quyết định, phân biệt stale với thiếu nguồn. |
| CL1714 | F18 | Xử lý mark quá hạn khi còn lệnh. Kiểm short sát MM với đối chứng “mark mới nhận trước hạn một ns”. Yêu cầu ghi thời điểm quyết định, phân biệt stale với thiếu nguồn. |
| CL1715 | F18 | Xử lý mark quá hạn khi còn lệnh. Kiểm short sát MM với đối chứng “nhận đúng hạn”. Yêu cầu ghi thời điểm quyết định, phân biệt stale với thiếu nguồn. |
| CL1716 | F18 | Xử lý mark quá hạn khi còn lệnh. Kiểm short sát MM với đối chứng “nhận sau hạn một ns”. Yêu cầu ghi thời điểm quyết định, phân biệt stale với thiếu nguồn. |
| CL1717 | F18 | Xử lý mark quá hạn khi còn lệnh. Kiểm short sát MM với đối chứng “nguồn cũ sửa sau nhận mới”. Yêu cầu ghi thời điểm quyết định, phân biệt stale với thiếu nguồn. |
| CL1718 | F18 | Xử lý mark quá hạn khi còn lệnh. Kiểm short sát MM với đối chứng “không có mark thay thế”. Yêu cầu ghi thời điểm quyết định, phân biệt stale với thiếu nguồn. |
| CL1719 | F18 | Xử lý mark quá hạn khi còn lệnh. Kiểm hai ví chung rủi ro với đối chứng “mark mới nhận trước hạn một ns”. Yêu cầu ghi thời điểm quyết định, phân biệt stale với thiếu nguồn. |
| CL1720 | F18 | Xử lý mark quá hạn khi còn lệnh. Kiểm hai ví chung rủi ro với đối chứng “nhận đúng hạn”. Yêu cầu ghi thời điểm quyết định, phân biệt stale với thiếu nguồn. |
| CL1721 | F18 | Xử lý mark quá hạn khi còn lệnh. Kiểm hai ví chung rủi ro với đối chứng “nhận sau hạn một ns”. Yêu cầu ghi thời điểm quyết định, phân biệt stale với thiếu nguồn. |
| CL1722 | F18 | Xử lý mark quá hạn khi còn lệnh. Kiểm hai ví chung rủi ro với đối chứng “nguồn cũ sửa sau nhận mới”. Yêu cầu ghi thời điểm quyết định, phân biệt stale với thiếu nguồn. |
| CL1723 | F18 | Xử lý mark quá hạn khi còn lệnh. Kiểm hai ví chung rủi ro với đối chứng “không có mark thay thế”. Yêu cầu ghi thời điểm quyết định, phân biệt stale với thiếu nguồn. |
| CL1724 | F18 | Xử lý mark quá hạn khi còn lệnh. Kiểm một vị thế đang thanh lý với đối chứng “mark mới nhận trước hạn một ns”. Yêu cầu ghi thời điểm quyết định, phân biệt stale với thiếu nguồn. |
| CL1725 | F18 | Xử lý mark quá hạn khi còn lệnh. Kiểm một vị thế đang thanh lý với đối chứng “nhận đúng hạn”. Yêu cầu ghi thời điểm quyết định, phân biệt stale với thiếu nguồn. |
| CL1726 | F18 | Xử lý mark quá hạn khi còn lệnh. Kiểm một vị thế đang thanh lý với đối chứng “nhận sau hạn một ns”. Yêu cầu ghi thời điểm quyết định, phân biệt stale với thiếu nguồn. |
| CL1727 | F18 | Xử lý mark quá hạn khi còn lệnh. Kiểm một vị thế đang thanh lý với đối chứng “nguồn cũ sửa sau nhận mới”. Yêu cầu ghi thời điểm quyết định, phân biệt stale với thiếu nguồn. |
| CL1728 | F18 | Xử lý mark quá hạn khi còn lệnh. Kiểm một vị thế đang thanh lý với đối chứng “không có mark thay thế”. Yêu cầu ghi thời điểm quyết định, phân biệt stale với thiếu nguồn. |
| CL1729 | F14 | Post-only trên book nạp trước. Kiểm bid chạm ask với đối chứng “xóa best trước arrival”. Yêu cầu kiểm lượng ăn ngay, từ chối và tồn khả dụng của lệnh kế. |
| CL1730 | F14 | Post-only trên book nạp trước. Kiểm bid chạm ask với đối chứng “chỉ còn lệnh tự khớp”. Yêu cầu kiểm lượng ăn ngay, từ chối và tồn khả dụng của lệnh kế. |
| CL1731 | F14 | Post-only trên book nạp trước. Kiểm bid chạm ask với đối chứng “hai maker cùng giá”. Yêu cầu kiểm lượng ăn ngay, từ chối và tồn khả dụng của lệnh kế. |
| CL1732 | F14 | Post-only trên book nạp trước. Kiểm bid chạm ask với đối chứng “thay tick size ở ranh phiên”. Yêu cầu kiểm lượng ăn ngay, từ chối và tồn khả dụng của lệnh kế. |
| CL1733 | F14 | Post-only trên book nạp trước. Kiểm bid chạm ask với đối chứng “restore ngay sau nạp book”. Yêu cầu kiểm lượng ăn ngay, từ chối và tồn khả dụng của lệnh kế. |
| CL1734 | F14 | Post-only trên book nạp trước. Kiểm ask chạm bid với đối chứng “xóa best trước arrival”. Yêu cầu kiểm lượng ăn ngay, từ chối và tồn khả dụng của lệnh kế. |
| CL1735 | F14 | Post-only trên book nạp trước. Kiểm ask chạm bid với đối chứng “chỉ còn lệnh tự khớp”. Yêu cầu kiểm lượng ăn ngay, từ chối và tồn khả dụng của lệnh kế. |
| CL1736 | F14 | Post-only trên book nạp trước. Kiểm ask chạm bid với đối chứng “hai maker cùng giá”. Yêu cầu kiểm lượng ăn ngay, từ chối và tồn khả dụng của lệnh kế. |
| CL1737 | F14 | Post-only trên book nạp trước. Kiểm ask chạm bid với đối chứng “thay tick size ở ranh phiên”. Yêu cầu kiểm lượng ăn ngay, từ chối và tồn khả dụng của lệnh kế. |
| CL1738 | F14 | Post-only trên book nạp trước. Kiểm ask chạm bid với đối chứng “restore ngay sau nạp book”. Yêu cầu kiểm lượng ăn ngay, từ chối và tồn khả dụng của lệnh kế. |
| CL1739 | F14 | Post-only trên book nạp trước. Kiểm limit vượt hai tầng với đối chứng “xóa best trước arrival”. Yêu cầu kiểm lượng ăn ngay, từ chối và tồn khả dụng của lệnh kế. |
| CL1740 | F14 | Post-only trên book nạp trước. Kiểm limit vượt hai tầng với đối chứng “chỉ còn lệnh tự khớp”. Yêu cầu kiểm lượng ăn ngay, từ chối và tồn khả dụng của lệnh kế. |
| CL1741 | F14 | Post-only trên book nạp trước. Kiểm limit vượt hai tầng với đối chứng “hai maker cùng giá”. Yêu cầu kiểm lượng ăn ngay, từ chối và tồn khả dụng của lệnh kế. |
| CL1742 | F14 | Post-only trên book nạp trước. Kiểm limit vượt hai tầng với đối chứng “thay tick size ở ranh phiên”. Yêu cầu kiểm lượng ăn ngay, từ chối và tồn khả dụng của lệnh kế. |
| CL1743 | F14 | Post-only trên book nạp trước. Kiểm limit vượt hai tầng với đối chứng “restore ngay sau nạp book”. Yêu cầu kiểm lượng ăn ngay, từ chối và tồn khả dụng của lệnh kế. |
| CL1744 | F14 | Post-only trên book nạp trước. Kiểm replace sát best với đối chứng “xóa best trước arrival”. Yêu cầu kiểm lượng ăn ngay, từ chối và tồn khả dụng của lệnh kế. |
| CL1745 | F14 | Post-only trên book nạp trước. Kiểm replace sát best với đối chứng “chỉ còn lệnh tự khớp”. Yêu cầu kiểm lượng ăn ngay, từ chối và tồn khả dụng của lệnh kế. |
| CL1746 | F14 | Post-only trên book nạp trước. Kiểm replace sát best với đối chứng “hai maker cùng giá”. Yêu cầu kiểm lượng ăn ngay, từ chối và tồn khả dụng của lệnh kế. |
| CL1747 | F14 | Post-only trên book nạp trước. Kiểm replace sát best với đối chứng “thay tick size ở ranh phiên”. Yêu cầu kiểm lượng ăn ngay, từ chối và tồn khả dụng của lệnh kế. |
| CL1748 | F14 | Post-only trên book nạp trước. Kiểm replace sát best với đối chứng “restore ngay sau nạp book”. Yêu cầu kiểm lượng ăn ngay, từ chối và tồn khả dụng của lệnh kế. |
| CL1749 | F14 | Post-only trên book nạp trước. Kiểm IOC đứng ngay sau post-only với đối chứng “xóa best trước arrival”. Yêu cầu kiểm lượng ăn ngay, từ chối và tồn khả dụng của lệnh kế. |
| CL1750 | F14 | Post-only trên book nạp trước. Kiểm IOC đứng ngay sau post-only với đối chứng “chỉ còn lệnh tự khớp”. Yêu cầu kiểm lượng ăn ngay, từ chối và tồn khả dụng của lệnh kế. |
| CL1751 | F14 | Post-only trên book nạp trước. Kiểm IOC đứng ngay sau post-only với đối chứng “hai maker cùng giá”. Yêu cầu kiểm lượng ăn ngay, từ chối và tồn khả dụng của lệnh kế. |
| CL1752 | F14 | Post-only trên book nạp trước. Kiểm IOC đứng ngay sau post-only với đối chứng “thay tick size ở ranh phiên”. Yêu cầu kiểm lượng ăn ngay, từ chối và tồn khả dụng của lệnh kế. |
| CL1753 | F14 | Post-only trên book nạp trước. Kiểm IOC đứng ngay sau post-only với đối chứng “restore ngay sau nạp book”. Yêu cầu kiểm lượng ăn ngay, từ chối và tồn khả dụng của lệnh kế. |
| CL1754 | F19 | Nhập lại nguồn qua chuỗi ba chủ phiên. Kiểm fill có phí với đối chứng “lặp nguồn từ chủ thứ nhất”. Yêu cầu so số bút toán và số dư trước sau thử lại. |
| CL1755 | F19 | Nhập lại nguồn qua chuỗi ba chủ phiên. Kiểm fill có phí với đối chứng “lặp operation từ chủ thứ hai”. Yêu cầu so số bút toán và số dư trước sau thử lại. |
| CL1756 | F19 | Nhập lại nguồn qua chuỗi ba chủ phiên. Kiểm fill có phí với đối chứng “lặp chính xác packet”. Yêu cầu so số bút toán và số dư trước sau thử lại. |
| CL1757 | F19 | Nhập lại nguồn qua chuỗi ba chủ phiên. Kiểm fill có phí với đối chứng “chỉ trùng correlation”. Yêu cầu so số bút toán và số dư trước sau thử lại. |
| CL1758 | F19 | Nhập lại nguồn qua chuỗi ba chủ phiên. Kiểm fill có phí với đối chứng “nguồn mới hợp lệ sau lỗi”. Yêu cầu so số bút toán và số dư trước sau thử lại. |
| CL1759 | F19 | Nhập lại nguồn qua chuỗi ba chủ phiên. Kiểm fill không phí với đối chứng “lặp nguồn từ chủ thứ nhất”. Yêu cầu so số bút toán và số dư trước sau thử lại. |
| CL1760 | F19 | Nhập lại nguồn qua chuỗi ba chủ phiên. Kiểm fill không phí với đối chứng “lặp operation từ chủ thứ hai”. Yêu cầu so số bút toán và số dư trước sau thử lại. |
| CL1761 | F19 | Nhập lại nguồn qua chuỗi ba chủ phiên. Kiểm fill không phí với đối chứng “lặp chính xác packet”. Yêu cầu so số bút toán và số dư trước sau thử lại. |
| CL1762 | F19 | Nhập lại nguồn qua chuỗi ba chủ phiên. Kiểm fill không phí với đối chứng “chỉ trùng correlation”. Yêu cầu so số bút toán và số dư trước sau thử lại. |
| CL1763 | F19 | Nhập lại nguồn qua chuỗi ba chủ phiên. Kiểm fill không phí với đối chứng “nguồn mới hợp lệ sau lỗi”. Yêu cầu so số bút toán và số dư trước sau thử lại. |
| CL1764 | F19 | Nhập lại nguồn qua chuỗi ba chủ phiên. Kiểm payment funding với đối chứng “lặp nguồn từ chủ thứ nhất”. Yêu cầu so số bút toán và số dư trước sau thử lại. |
| CL1765 | F19 | Nhập lại nguồn qua chuỗi ba chủ phiên. Kiểm payment funding với đối chứng “lặp operation từ chủ thứ hai”. Yêu cầu so số bút toán và số dư trước sau thử lại. |
| CL1766 | F19 | Nhập lại nguồn qua chuỗi ba chủ phiên. Kiểm payment funding với đối chứng “lặp chính xác packet”. Yêu cầu so số bút toán và số dư trước sau thử lại. |
| CL1767 | F19 | Nhập lại nguồn qua chuỗi ba chủ phiên. Kiểm payment funding với đối chứng “chỉ trùng correlation”. Yêu cầu so số bút toán và số dư trước sau thử lại. |
| CL1768 | F19 | Nhập lại nguồn qua chuỗi ba chủ phiên. Kiểm payment funding với đối chứng “nguồn mới hợp lệ sau lỗi”. Yêu cầu so số bút toán và số dư trước sau thử lại. |
| CL1769 | F19 | Nhập lại nguồn qua chuỗi ba chủ phiên. Kiểm correction gốc với đối chứng “lặp nguồn từ chủ thứ nhất”. Yêu cầu so số bút toán và số dư trước sau thử lại. |
| CL1770 | F19 | Nhập lại nguồn qua chuỗi ba chủ phiên. Kiểm correction gốc với đối chứng “lặp operation từ chủ thứ hai”. Yêu cầu so số bút toán và số dư trước sau thử lại. |
| CL1771 | F19 | Nhập lại nguồn qua chuỗi ba chủ phiên. Kiểm correction gốc với đối chứng “lặp chính xác packet”. Yêu cầu so số bút toán và số dư trước sau thử lại. |
| CL1772 | F19 | Nhập lại nguồn qua chuỗi ba chủ phiên. Kiểm correction gốc với đối chứng “chỉ trùng correlation”. Yêu cầu so số bút toán và số dư trước sau thử lại. |
| CL1773 | F19 | Nhập lại nguồn qua chuỗi ba chủ phiên. Kiểm correction gốc với đối chứng “nguồn mới hợp lệ sau lỗi”. Yêu cầu so số bút toán và số dư trước sau thử lại. |
| CL1774 | F19 | Nhập lại nguồn qua chuỗi ba chủ phiên. Kiểm đóng do liquidation với đối chứng “lặp nguồn từ chủ thứ nhất”. Yêu cầu so số bút toán và số dư trước sau thử lại. |
| CL1775 | F19 | Nhập lại nguồn qua chuỗi ba chủ phiên. Kiểm đóng do liquidation với đối chứng “lặp operation từ chủ thứ hai”. Yêu cầu so số bút toán và số dư trước sau thử lại. |
| CL1776 | F19 | Nhập lại nguồn qua chuỗi ba chủ phiên. Kiểm đóng do liquidation với đối chứng “lặp chính xác packet”. Yêu cầu so số bút toán và số dư trước sau thử lại. |
| CL1777 | F19 | Nhập lại nguồn qua chuỗi ba chủ phiên. Kiểm đóng do liquidation với đối chứng “chỉ trùng correlation”. Yêu cầu so số bút toán và số dư trước sau thử lại. |
| CL1778 | F19 | Nhập lại nguồn qua chuỗi ba chủ phiên. Kiểm đóng do liquidation với đối chứng “nguồn mới hợp lệ sau lỗi”. Yêu cầu so số bút toán và số dư trước sau thử lại. |
| CL1779 | F20 | V6 so V2 khi nguồn khác operation. Kiểm đóng lỗ long với đối chứng “nguồn bằng số order”. Yêu cầu đọc links, ledger, win rate và giá trị invalid từng plan. |
| CL1780 | F20 | V6 so V2 khi nguồn khác operation. Kiểm đóng lỗ long với đối chứng “nguồn bằng số report”. Yêu cầu đọc links, ledger, win rate và giá trị invalid từng plan. |
| CL1781 | F20 | V6 so V2 khi nguồn khác operation. Kiểm đóng lỗ long với đối chứng “nguồn lớn hơn miền operation trong giới hạn nguồn”. Yêu cầu đọc links, ledger, win rate và giá trị invalid từng plan. |
| CL1782 | F20 | V6 so V2 khi nguồn khác operation. Kiểm đóng lỗ long với đối chứng “nguồn lệch hai đơn vị”. Yêu cầu đọc links, ledger, win rate và giá trị invalid từng plan. |
| CL1783 | F20 | V6 so V2 khi nguồn khác operation. Kiểm đóng lỗ long với đối chứng “nguồn không cùng số với bất kỳ ID nào”. Yêu cầu đọc links, ledger, win rate và giá trị invalid từng plan. |
| CL1784 | F20 | V6 so V2 khi nguồn khác operation. Kiểm đóng lời short với đối chứng “nguồn bằng số order”. Yêu cầu đọc links, ledger, win rate và giá trị invalid từng plan. |
| CL1785 | F20 | V6 so V2 khi nguồn khác operation. Kiểm đóng lời short với đối chứng “nguồn bằng số report”. Yêu cầu đọc links, ledger, win rate và giá trị invalid từng plan. |
| CL1786 | F20 | V6 so V2 khi nguồn khác operation. Kiểm đóng lời short với đối chứng “nguồn lớn hơn miền operation trong giới hạn nguồn”. Yêu cầu đọc links, ledger, win rate và giá trị invalid từng plan. |
| CL1787 | F20 | V6 so V2 khi nguồn khác operation. Kiểm đóng lời short với đối chứng “nguồn lệch hai đơn vị”. Yêu cầu đọc links, ledger, win rate và giá trị invalid từng plan. |
| CL1788 | F20 | V6 so V2 khi nguồn khác operation. Kiểm đóng lời short với đối chứng “nguồn không cùng số với bất kỳ ID nào”. Yêu cầu đọc links, ledger, win rate và giá trị invalid từng plan. |
| CL1789 | F20 | V6 so V2 khi nguồn khác operation. Kiểm đóng hòa sau phí với đối chứng “nguồn bằng số order”. Yêu cầu đọc links, ledger, win rate và giá trị invalid từng plan. |
| CL1790 | F20 | V6 so V2 khi nguồn khác operation. Kiểm đóng hòa sau phí với đối chứng “nguồn bằng số report”. Yêu cầu đọc links, ledger, win rate và giá trị invalid từng plan. |
| CL1791 | F20 | V6 so V2 khi nguồn khác operation. Kiểm đóng hòa sau phí với đối chứng “nguồn lớn hơn miền operation trong giới hạn nguồn”. Yêu cầu đọc links, ledger, win rate và giá trị invalid từng plan. |
| CL1792 | F20 | V6 so V2 khi nguồn khác operation. Kiểm đóng hòa sau phí với đối chứng “nguồn lệch hai đơn vị”. Yêu cầu đọc links, ledger, win rate và giá trị invalid từng plan. |
| CL1793 | F20 | V6 so V2 khi nguồn khác operation. Kiểm đóng hòa sau phí với đối chứng “nguồn không cùng số với bất kỳ ID nào”. Yêu cầu đọc links, ledger, win rate và giá trị invalid từng plan. |
| CL1794 | F20 | V6 so V2 khi nguồn khác operation. Kiểm phí sửa tăng với đối chứng “nguồn bằng số order”. Yêu cầu đọc links, ledger, win rate và giá trị invalid từng plan. |
| CL1795 | F20 | V6 so V2 khi nguồn khác operation. Kiểm phí sửa tăng với đối chứng “nguồn bằng số report”. Yêu cầu đọc links, ledger, win rate và giá trị invalid từng plan. |
| CL1796 | F20 | V6 so V2 khi nguồn khác operation. Kiểm phí sửa tăng với đối chứng “nguồn lớn hơn miền operation trong giới hạn nguồn”. Yêu cầu đọc links, ledger, win rate và giá trị invalid từng plan. |
| CL1797 | F20 | V6 so V2 khi nguồn khác operation. Kiểm phí sửa tăng với đối chứng “nguồn lệch hai đơn vị”. Yêu cầu đọc links, ledger, win rate và giá trị invalid từng plan. |
| CL1798 | F20 | V6 so V2 khi nguồn khác operation. Kiểm phí sửa tăng với đối chứng “nguồn không cùng số với bất kỳ ID nào”. Yêu cầu đọc links, ledger, win rate và giá trị invalid từng plan. |
| CL1799 | F20 | V6 so V2 khi nguồn khác operation. Kiểm phí sửa giảm với đối chứng “nguồn bằng số order”. Yêu cầu đọc links, ledger, win rate và giá trị invalid từng plan. |
| CL1800 | F20 | V6 so V2 khi nguồn khác operation. Kiểm phí sửa giảm với đối chứng “nguồn bằng số report”. Yêu cầu đọc links, ledger, win rate và giá trị invalid từng plan. |
| CL1801 | F20 | V6 so V2 khi nguồn khác operation. Kiểm phí sửa giảm với đối chứng “nguồn lớn hơn miền operation trong giới hạn nguồn”. Yêu cầu đọc links, ledger, win rate và giá trị invalid từng plan. |
| CL1802 | F20 | V6 so V2 khi nguồn khác operation. Kiểm phí sửa giảm với đối chứng “nguồn lệch hai đơn vị”. Yêu cầu đọc links, ledger, win rate và giá trị invalid từng plan. |
| CL1803 | F20 | V6 so V2 khi nguồn khác operation. Kiểm phí sửa giảm với đối chứng “nguồn không cùng số với bất kỳ ID nào”. Yêu cầu đọc links, ledger, win rate và giá trị invalid từng plan. |
