# CL1804–2003 · Cạnh tranh thanh khoản, quyền thoát và phí

Bobby giao tiếp các vòng kiểm định ngày 23/12/2026 UTC. Đọc AGENTS.md,
[kế hoạch](implement.md#cl1604-cl2603), [guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#cl1604-cl2603),
[handoff](QUANTBT_CLAUDE_EXECUTION_HANDOFF_VI.md),
[phiếu trước](QUANTBT_CLAUDE_EXECUTION_CL1604_CL1803_VI.md),
[quy trình niêm](QUANTBT_CLAUDE_EXECUTION_CL564_CL603_VI.md)
và [cleanup](../docs/BUILD_TEST_CLEANUP.md).

## Bàn giao và phạm vi

Giữ tám nhóm soạn cùng một người đọc chéo và tính tay, tính chung với
các vòng đang chạy. Giữ trần chung của phiếu trước.
Mỗi nhóm chốt dải đang giữ rồi nhận một dải bên dưới, không phải đợi
nhóm khác. Một ID một người giữ. Ghi ACK theo SHA256 và START dưới flock
trong CHANNEL theo REVIEW_OWNER. Nếu chuyển ID, ghi trước khi chạy.
Nhắc khi cả hàng còn 100, 30 và 5 ID. Bàn giao từng ID và đối chứng nhỏ nhất ngay
khi có. Chốt FINAL_CL1804_CL2003_VI.md và WAITING khi xong nếu chưa có phiếu mới.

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

## Chạy liên tục qua đêm · Phiếu 2/5

[Điều phối CL1604–2603](implement.md#cl1604-cl2603). Ghi ACK hash một
lần cho từng phiếu hoặc cả bộ. Nhóm giữ dải thứ k đi tiếp dải thứ k ở
phiếu sau khi đã bàn giao dải mình, kể cả khi nhóm khác chưa xong.
Mỗi dải 25 ID, đọc chéo theo 4 ID và cả ID cuối. Không mở thêm nhóm,
slot hay worker cho phiếu mới. Giữ tổng ngân sách như trên cho cả năm
phiếu cùng lúc. Nếu nhóm hết việc, nhận dải chưa có người giữ qua
CHANNEL, hoặc kiểm lại các ca thiếu bằng chứng. Ghi START trước khi làm.
Tiếp theo [CL2004–2203](QUANTBT_CLAUDE_EXECUTION_CL2004_CL2203_VI.md).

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
| CL1804–1828 | F17 | Đường giá không đơn điệu qua lưới |
| CL1829–1853 | F17 | BAR1M bảo vệ khi hủy sát giờ nhận |
| CL1854–1878 | F15 | Kế toán hedge theo chủ |
| CL1879–1903 | F10 | Phí nhiều lần khi cắt nhỏ lệnh |
| CL1904–1928 | F18 | Thanh lý tiếp sau IOC thiếu depth |
| CL1929–1953 | F16 | IOC và FOK cùng giới hạn tiền |
| CL1954–1978 | F19 | Giao trang audit cùng timestamp |
| CL1979–2003 | F20 | Liên kết revision qua các report |

| ID | Nhóm | Tình huống và đối chứng |
|---|---|---|
| CL1804 | F17 | Đường giá không đơn điệu qua lưới. Kiểm entry ở tick thứ hai với đối chứng “chạm cùng mức ba lần”. Yêu cầu tính chạm đầu sau kích hoạt, giữ cả kịch bản khác PnL. |
| CL1805 | F17 | Đường giá không đơn điệu qua lưới. Kiểm entry ở tick thứ hai với đối chứng “đảo hai chạm trong khoảng trước high”. Yêu cầu tính chạm đầu sau kích hoạt, giữ cả kịch bản khác PnL. |
| CL1806 | F17 | Đường giá không đơn điệu qua lưới. Kiểm entry ở tick thứ hai với đối chứng “đảo hai chạm trong khoảng sau low”. Yêu cầu tính chạm đầu sau kích hoạt, giữ cả kịch bản khác PnL. |
| CL1807 | F17 | Đường giá không đơn điệu qua lưới. Kiểm entry ở tick thứ hai với đối chứng “chèn nhịp hồi không qua ngưỡng”. Yêu cầu tính chạm đầu sau kích hoạt, giữ cả kịch bản khác PnL. |
| CL1808 | F17 | Đường giá không đơn điệu qua lưới. Kiểm entry ở tick thứ hai với đối chứng “đổi nến lớn thành phút có đường giá biết trước”. Yêu cầu tính chạm đầu sau kích hoạt, giữ cả kịch bản khác PnL. |
| CL1809 | F17 | Đường giá không đơn điệu qua lưới. Kiểm nhồi lần hai tại đáy với đối chứng “chạm cùng mức ba lần”. Yêu cầu tính chạm đầu sau kích hoạt, giữ cả kịch bản khác PnL. |
| CL1810 | F17 | Đường giá không đơn điệu qua lưới. Kiểm nhồi lần hai tại đáy với đối chứng “đảo hai chạm trong khoảng trước high”. Yêu cầu tính chạm đầu sau kích hoạt, giữ cả kịch bản khác PnL. |
| CL1811 | F17 | Đường giá không đơn điệu qua lưới. Kiểm nhồi lần hai tại đáy với đối chứng “đảo hai chạm trong khoảng sau low”. Yêu cầu tính chạm đầu sau kích hoạt, giữ cả kịch bản khác PnL. |
| CL1812 | F17 | Đường giá không đơn điệu qua lưới. Kiểm nhồi lần hai tại đáy với đối chứng “chèn nhịp hồi không qua ngưỡng”. Yêu cầu tính chạm đầu sau kích hoạt, giữ cả kịch bản khác PnL. |
| CL1813 | F17 | Đường giá không đơn điệu qua lưới. Kiểm nhồi lần hai tại đáy với đối chứng “đổi nến lớn thành phút có đường giá biết trước”. Yêu cầu tính chạm đầu sau kích hoạt, giữ cả kịch bản khác PnL. |
| CL1814 | F17 | Đường giá không đơn điệu qua lưới. Kiểm dời TP sau nhồi với đối chứng “chạm cùng mức ba lần”. Yêu cầu tính chạm đầu sau kích hoạt, giữ cả kịch bản khác PnL. |
| CL1815 | F17 | Đường giá không đơn điệu qua lưới. Kiểm dời TP sau nhồi với đối chứng “đảo hai chạm trong khoảng trước high”. Yêu cầu tính chạm đầu sau kích hoạt, giữ cả kịch bản khác PnL. |
| CL1816 | F17 | Đường giá không đơn điệu qua lưới. Kiểm dời TP sau nhồi với đối chứng “đảo hai chạm trong khoảng sau low”. Yêu cầu tính chạm đầu sau kích hoạt, giữ cả kịch bản khác PnL. |
| CL1817 | F17 | Đường giá không đơn điệu qua lưới. Kiểm dời TP sau nhồi với đối chứng “chèn nhịp hồi không qua ngưỡng”. Yêu cầu tính chạm đầu sau kích hoạt, giữ cả kịch bản khác PnL. |
| CL1818 | F17 | Đường giá không đơn điệu qua lưới. Kiểm dời TP sau nhồi với đối chứng “đổi nến lớn thành phút có đường giá biết trước”. Yêu cầu tính chạm đầu sau kích hoạt, giữ cả kịch bản khác PnL. |
| CL1819 | F17 | Đường giá không đơn điệu qua lưới. Kiểm chuyển stop về hòa vốn với đối chứng “chạm cùng mức ba lần”. Yêu cầu tính chạm đầu sau kích hoạt, giữ cả kịch bản khác PnL. |
| CL1820 | F17 | Đường giá không đơn điệu qua lưới. Kiểm chuyển stop về hòa vốn với đối chứng “đảo hai chạm trong khoảng trước high”. Yêu cầu tính chạm đầu sau kích hoạt, giữ cả kịch bản khác PnL. |
| CL1821 | F17 | Đường giá không đơn điệu qua lưới. Kiểm chuyển stop về hòa vốn với đối chứng “đảo hai chạm trong khoảng sau low”. Yêu cầu tính chạm đầu sau kích hoạt, giữ cả kịch bản khác PnL. |
| CL1822 | F17 | Đường giá không đơn điệu qua lưới. Kiểm chuyển stop về hòa vốn với đối chứng “chèn nhịp hồi không qua ngưỡng”. Yêu cầu tính chạm đầu sau kích hoạt, giữ cả kịch bản khác PnL. |
| CL1823 | F17 | Đường giá không đơn điệu qua lưới. Kiểm chuyển stop về hòa vốn với đối chứng “đổi nến lớn thành phút có đường giá biết trước”. Yêu cầu tính chạm đầu sau kích hoạt, giữ cả kịch bản khác PnL. |
| CL1824 | F17 | Đường giá không đơn điệu qua lưới. Kiểm giải phóng lot cuối với đối chứng “chạm cùng mức ba lần”. Yêu cầu tính chạm đầu sau kích hoạt, giữ cả kịch bản khác PnL. |
| CL1825 | F17 | Đường giá không đơn điệu qua lưới. Kiểm giải phóng lot cuối với đối chứng “đảo hai chạm trong khoảng trước high”. Yêu cầu tính chạm đầu sau kích hoạt, giữ cả kịch bản khác PnL. |
| CL1826 | F17 | Đường giá không đơn điệu qua lưới. Kiểm giải phóng lot cuối với đối chứng “đảo hai chạm trong khoảng sau low”. Yêu cầu tính chạm đầu sau kích hoạt, giữ cả kịch bản khác PnL. |
| CL1827 | F17 | Đường giá không đơn điệu qua lưới. Kiểm giải phóng lot cuối với đối chứng “chèn nhịp hồi không qua ngưỡng”. Yêu cầu tính chạm đầu sau kích hoạt, giữ cả kịch bản khác PnL. |
| CL1828 | F17 | Đường giá không đơn điệu qua lưới. Kiểm giải phóng lot cuối với đối chứng “đổi nến lớn thành phút có đường giá biết trước”. Yêu cầu tính chạm đầu sau kích hoạt, giữ cả kịch bản khác PnL. |
| CL1829 | F17 | BAR1M bảo vệ khi hủy sát giờ nhận. Kiểm cancel stop limit với đối chứng “gửi trước ACK đúng một ns”. Yêu cầu tách giờ gửi, giờ có hiệu lực và lúc thấy lỗi terminal. |
| CL1830 | F17 | BAR1M bảo vệ khi hủy sát giờ nhận. Kiểm cancel stop limit với đối chứng “gửi trùng ACK khác sequence”. Yêu cầu tách giờ gửi, giờ có hiệu lực và lúc thấy lỗi terminal. |
| CL1831 | F17 | BAR1M bảo vệ khi hủy sát giờ nhận. Kiểm cancel stop limit với đối chứng “chạm trước lúc hủy đến”. Yêu cầu tách giờ gửi, giờ có hiệu lực và lúc thấy lỗi terminal. |
| CL1832 | F17 | BAR1M bảo vệ khi hủy sát giờ nhận. Kiểm cancel stop limit với đối chứng “chạm sau lúc hủy đến”. Yêu cầu tách giờ gửi, giờ có hiệu lực và lúc thấy lỗi terminal. |
| CL1833 | F17 | BAR1M bảo vệ khi hủy sát giờ nhận. Kiểm cancel stop limit với đối chứng “ngắt sau khớp trước hủy”. Yêu cầu tách giờ gửi, giờ có hiệu lực và lúc thấy lỗi terminal. |
| CL1834 | F17 | BAR1M bảo vệ khi hủy sát giờ nhận. Kiểm cancel TP partial với đối chứng “gửi trước ACK đúng một ns”. Yêu cầu tách giờ gửi, giờ có hiệu lực và lúc thấy lỗi terminal. |
| CL1835 | F17 | BAR1M bảo vệ khi hủy sát giờ nhận. Kiểm cancel TP partial với đối chứng “gửi trùng ACK khác sequence”. Yêu cầu tách giờ gửi, giờ có hiệu lực và lúc thấy lỗi terminal. |
| CL1836 | F17 | BAR1M bảo vệ khi hủy sát giờ nhận. Kiểm cancel TP partial với đối chứng “chạm trước lúc hủy đến”. Yêu cầu tách giờ gửi, giờ có hiệu lực và lúc thấy lỗi terminal. |
| CL1837 | F17 | BAR1M bảo vệ khi hủy sát giờ nhận. Kiểm cancel TP partial với đối chứng “chạm sau lúc hủy đến”. Yêu cầu tách giờ gửi, giờ có hiệu lực và lúc thấy lỗi terminal. |
| CL1838 | F17 | BAR1M bảo vệ khi hủy sát giờ nhận. Kiểm cancel TP partial với đối chứng “ngắt sau khớp trước hủy”. Yêu cầu tách giờ gửi, giờ có hiệu lực và lúc thấy lỗi terminal. |
| CL1839 | F17 | BAR1M bảo vệ khi hủy sát giờ nhận. Kiểm thay trailing với đối chứng “gửi trước ACK đúng một ns”. Yêu cầu tách giờ gửi, giờ có hiệu lực và lúc thấy lỗi terminal. |
| CL1840 | F17 | BAR1M bảo vệ khi hủy sát giờ nhận. Kiểm thay trailing với đối chứng “gửi trùng ACK khác sequence”. Yêu cầu tách giờ gửi, giờ có hiệu lực và lúc thấy lỗi terminal. |
| CL1841 | F17 | BAR1M bảo vệ khi hủy sát giờ nhận. Kiểm thay trailing với đối chứng “chạm trước lúc hủy đến”. Yêu cầu tách giờ gửi, giờ có hiệu lực và lúc thấy lỗi terminal. |
| CL1842 | F17 | BAR1M bảo vệ khi hủy sát giờ nhận. Kiểm thay trailing với đối chứng “chạm sau lúc hủy đến”. Yêu cầu tách giờ gửi, giờ có hiệu lực và lúc thấy lỗi terminal. |
| CL1843 | F17 | BAR1M bảo vệ khi hủy sát giờ nhận. Kiểm thay trailing với đối chứng “ngắt sau khớp trước hủy”. Yêu cầu tách giờ gửi, giờ có hiệu lực và lúc thấy lỗi terminal. |
| CL1844 | F17 | BAR1M bảo vệ khi hủy sát giờ nhận. Kiểm hủy cặp bracket với đối chứng “gửi trước ACK đúng một ns”. Yêu cầu tách giờ gửi, giờ có hiệu lực và lúc thấy lỗi terminal. |
| CL1845 | F17 | BAR1M bảo vệ khi hủy sát giờ nhận. Kiểm hủy cặp bracket với đối chứng “gửi trùng ACK khác sequence”. Yêu cầu tách giờ gửi, giờ có hiệu lực và lúc thấy lỗi terminal. |
| CL1846 | F17 | BAR1M bảo vệ khi hủy sát giờ nhận. Kiểm hủy cặp bracket với đối chứng “chạm trước lúc hủy đến”. Yêu cầu tách giờ gửi, giờ có hiệu lực và lúc thấy lỗi terminal. |
| CL1847 | F17 | BAR1M bảo vệ khi hủy sát giờ nhận. Kiểm hủy cặp bracket với đối chứng “chạm sau lúc hủy đến”. Yêu cầu tách giờ gửi, giờ có hiệu lực và lúc thấy lỗi terminal. |
| CL1848 | F17 | BAR1M bảo vệ khi hủy sát giờ nhận. Kiểm hủy cặp bracket với đối chứng “ngắt sau khớp trước hủy”. Yêu cầu tách giờ gửi, giờ có hiệu lực và lúc thấy lỗi terminal. |
| CL1849 | F17 | BAR1M bảo vệ khi hủy sát giờ nhận. Kiểm đóng tay reduce-only với đối chứng “gửi trước ACK đúng một ns”. Yêu cầu tách giờ gửi, giờ có hiệu lực và lúc thấy lỗi terminal. |
| CL1850 | F17 | BAR1M bảo vệ khi hủy sát giờ nhận. Kiểm đóng tay reduce-only với đối chứng “gửi trùng ACK khác sequence”. Yêu cầu tách giờ gửi, giờ có hiệu lực và lúc thấy lỗi terminal. |
| CL1851 | F17 | BAR1M bảo vệ khi hủy sát giờ nhận. Kiểm đóng tay reduce-only với đối chứng “chạm trước lúc hủy đến”. Yêu cầu tách giờ gửi, giờ có hiệu lực và lúc thấy lỗi terminal. |
| CL1852 | F17 | BAR1M bảo vệ khi hủy sát giờ nhận. Kiểm đóng tay reduce-only với đối chứng “chạm sau lúc hủy đến”. Yêu cầu tách giờ gửi, giờ có hiệu lực và lúc thấy lỗi terminal. |
| CL1853 | F17 | BAR1M bảo vệ khi hủy sát giờ nhận. Kiểm đóng tay reduce-only với đối chứng “ngắt sau khớp trước hủy”. Yêu cầu tách giờ gửi, giờ có hiệu lực và lúc thấy lỗi terminal. |
| CL1854 | F15 | Kế toán hedge theo chủ. Kiểm long mới cùng short cũ với đối chứng “một chủ đổi leverage khai báo”. Yêu cầu đối soát gross, net và số lot riêng từng phía. |
| CL1855 | F15 | Kế toán hedge theo chủ. Kiểm long mới cùng short cũ với đối chứng “nhận phí qua ví khác”. Yêu cầu đối soát gross, net và số lot riêng từng phía. |
| CL1856 | F15 | Kế toán hedge theo chủ. Kiểm long mới cùng short cũ với đối chứng “hạn mức một phía bị chặn”. Yêu cầu đối soát gross, net và số lot riêng từng phía. |
| CL1857 | F15 | Kế toán hedge theo chủ. Kiểm long mới cùng short cũ với đối chứng “đảo thứ tự input giữ clock”. Yêu cầu đối soát gross, net và số lot riêng từng phía. |
| CL1858 | F15 | Kế toán hedge theo chủ. Kiểm long mới cùng short cũ với đối chứng “khôi phục trước nhận chân thứ hai”. Yêu cầu đối soát gross, net và số lot riêng từng phía. |
| CL1859 | F15 | Kế toán hedge theo chủ. Kiểm short mới cùng long cũ với đối chứng “một chủ đổi leverage khai báo”. Yêu cầu đối soát gross, net và số lot riêng từng phía. |
| CL1860 | F15 | Kế toán hedge theo chủ. Kiểm short mới cùng long cũ với đối chứng “nhận phí qua ví khác”. Yêu cầu đối soát gross, net và số lot riêng từng phía. |
| CL1861 | F15 | Kế toán hedge theo chủ. Kiểm short mới cùng long cũ với đối chứng “hạn mức một phía bị chặn”. Yêu cầu đối soát gross, net và số lot riêng từng phía. |
| CL1862 | F15 | Kế toán hedge theo chủ. Kiểm short mới cùng long cũ với đối chứng “đảo thứ tự input giữ clock”. Yêu cầu đối soát gross, net và số lot riêng từng phía. |
| CL1863 | F15 | Kế toán hedge theo chủ. Kiểm short mới cùng long cũ với đối chứng “khôi phục trước nhận chân thứ hai”. Yêu cầu đối soát gross, net và số lot riêng từng phía. |
| CL1864 | F15 | Kế toán hedge theo chủ. Kiểm đóng phần long với đối chứng “một chủ đổi leverage khai báo”. Yêu cầu đối soát gross, net và số lot riêng từng phía. |
| CL1865 | F15 | Kế toán hedge theo chủ. Kiểm đóng phần long với đối chứng “nhận phí qua ví khác”. Yêu cầu đối soát gross, net và số lot riêng từng phía. |
| CL1866 | F15 | Kế toán hedge theo chủ. Kiểm đóng phần long với đối chứng “hạn mức một phía bị chặn”. Yêu cầu đối soát gross, net và số lot riêng từng phía. |
| CL1867 | F15 | Kế toán hedge theo chủ. Kiểm đóng phần long với đối chứng “đảo thứ tự input giữ clock”. Yêu cầu đối soát gross, net và số lot riêng từng phía. |
| CL1868 | F15 | Kế toán hedge theo chủ. Kiểm đóng phần long với đối chứng “khôi phục trước nhận chân thứ hai”. Yêu cầu đối soát gross, net và số lot riêng từng phía. |
| CL1869 | F15 | Kế toán hedge theo chủ. Kiểm đóng phần short với đối chứng “một chủ đổi leverage khai báo”. Yêu cầu đối soát gross, net và số lot riêng từng phía. |
| CL1870 | F15 | Kế toán hedge theo chủ. Kiểm đóng phần short với đối chứng “nhận phí qua ví khác”. Yêu cầu đối soát gross, net và số lot riêng từng phía. |
| CL1871 | F15 | Kế toán hedge theo chủ. Kiểm đóng phần short với đối chứng “hạn mức một phía bị chặn”. Yêu cầu đối soát gross, net và số lot riêng từng phía. |
| CL1872 | F15 | Kế toán hedge theo chủ. Kiểm đóng phần short với đối chứng “đảo thứ tự input giữ clock”. Yêu cầu đối soát gross, net và số lot riêng từng phía. |
| CL1873 | F15 | Kế toán hedge theo chủ. Kiểm đóng phần short với đối chứng “khôi phục trước nhận chân thứ hai”. Yêu cầu đối soát gross, net và số lot riêng từng phía. |
| CL1874 | F15 | Kế toán hedge theo chủ. Kiểm hai chân cùng giảm với đối chứng “một chủ đổi leverage khai báo”. Yêu cầu đối soát gross, net và số lot riêng từng phía. |
| CL1875 | F15 | Kế toán hedge theo chủ. Kiểm hai chân cùng giảm với đối chứng “nhận phí qua ví khác”. Yêu cầu đối soát gross, net và số lot riêng từng phía. |
| CL1876 | F15 | Kế toán hedge theo chủ. Kiểm hai chân cùng giảm với đối chứng “hạn mức một phía bị chặn”. Yêu cầu đối soát gross, net và số lot riêng từng phía. |
| CL1877 | F15 | Kế toán hedge theo chủ. Kiểm hai chân cùng giảm với đối chứng “đảo thứ tự input giữ clock”. Yêu cầu đối soát gross, net và số lot riêng từng phía. |
| CL1878 | F15 | Kế toán hedge theo chủ. Kiểm hai chân cùng giảm với đối chứng “khôi phục trước nhận chân thứ hai”. Yêu cầu đối soát gross, net và số lot riêng từng phía. |
| CL1879 | F10 | Phí nhiều lần khi cắt nhỏ lệnh. Kiểm hai fill bằng nhau với đối chứng “phí sát nửa đơn vị”. Yêu cầu tính Decimal theo điểm làm tròn khai báo và so từng dòng. |
| CL1880 | F10 | Phí nhiều lần khi cắt nhỏ lệnh. Kiểm hai fill bằng nhau với đối chứng “phí đúng một đơn vị”. Yêu cầu tính Decimal theo điểm làm tròn khai báo và so từng dòng. |
| CL1881 | F10 | Phí nhiều lần khi cắt nhỏ lệnh. Kiểm hai fill bằng nhau với đối chứng “rebate và phí bù nhau”. Yêu cầu tính Decimal theo điểm làm tròn khai báo và so từng dòng. |
| CL1882 | F10 | Phí nhiều lần khi cắt nhỏ lệnh. Kiểm hai fill bằng nhau với đối chứng “đổi currency phí sau fill đầu”. Yêu cầu tính Decimal theo điểm làm tròn khai báo và so từng dòng. |
| CL1883 | F10 | Phí nhiều lần khi cắt nhỏ lệnh. Kiểm hai fill bằng nhau với đối chứng “sửa phí sau khi hết vị thế”. Yêu cầu tính Decimal theo điểm làm tròn khai báo và so từng dòng. |
| CL1884 | F10 | Phí nhiều lần khi cắt nhỏ lệnh. Kiểm một lot cuối rất nhỏ với đối chứng “phí sát nửa đơn vị”. Yêu cầu tính Decimal theo điểm làm tròn khai báo và so từng dòng. |
| CL1885 | F10 | Phí nhiều lần khi cắt nhỏ lệnh. Kiểm một lot cuối rất nhỏ với đối chứng “phí đúng một đơn vị”. Yêu cầu tính Decimal theo điểm làm tròn khai báo và so từng dòng. |
| CL1886 | F10 | Phí nhiều lần khi cắt nhỏ lệnh. Kiểm một lot cuối rất nhỏ với đối chứng “rebate và phí bù nhau”. Yêu cầu tính Decimal theo điểm làm tròn khai báo và so từng dòng. |
| CL1887 | F10 | Phí nhiều lần khi cắt nhỏ lệnh. Kiểm một lot cuối rất nhỏ với đối chứng “đổi currency phí sau fill đầu”. Yêu cầu tính Decimal theo điểm làm tròn khai báo và so từng dòng. |
| CL1888 | F10 | Phí nhiều lần khi cắt nhỏ lệnh. Kiểm một lot cuối rất nhỏ với đối chứng “sửa phí sau khi hết vị thế”. Yêu cầu tính Decimal theo điểm làm tròn khai báo và so từng dòng. |
| CL1889 | F10 | Phí nhiều lần khi cắt nhỏ lệnh. Kiểm đảo chiều qua flat với đối chứng “phí sát nửa đơn vị”. Yêu cầu tính Decimal theo điểm làm tròn khai báo và so từng dòng. |
| CL1890 | F10 | Phí nhiều lần khi cắt nhỏ lệnh. Kiểm đảo chiều qua flat với đối chứng “phí đúng một đơn vị”. Yêu cầu tính Decimal theo điểm làm tròn khai báo và so từng dòng. |
| CL1891 | F10 | Phí nhiều lần khi cắt nhỏ lệnh. Kiểm đảo chiều qua flat với đối chứng “rebate và phí bù nhau”. Yêu cầu tính Decimal theo điểm làm tròn khai báo và so từng dòng. |
| CL1892 | F10 | Phí nhiều lần khi cắt nhỏ lệnh. Kiểm đảo chiều qua flat với đối chứng “đổi currency phí sau fill đầu”. Yêu cầu tính Decimal theo điểm làm tròn khai báo và so từng dòng. |
| CL1893 | F10 | Phí nhiều lần khi cắt nhỏ lệnh. Kiểm đảo chiều qua flat với đối chứng “sửa phí sau khi hết vị thế”. Yêu cầu tính Decimal theo điểm làm tròn khai báo và so từng dòng. |
| CL1894 | F10 | Phí nhiều lần khi cắt nhỏ lệnh. Kiểm phần đầu maker phần sau taker với đối chứng “phí sát nửa đơn vị”. Yêu cầu tính Decimal theo điểm làm tròn khai báo và so từng dòng. |
| CL1895 | F10 | Phí nhiều lần khi cắt nhỏ lệnh. Kiểm phần đầu maker phần sau taker với đối chứng “phí đúng một đơn vị”. Yêu cầu tính Decimal theo điểm làm tròn khai báo và so từng dòng. |
| CL1896 | F10 | Phí nhiều lần khi cắt nhỏ lệnh. Kiểm phần đầu maker phần sau taker với đối chứng “rebate và phí bù nhau”. Yêu cầu tính Decimal theo điểm làm tròn khai báo và so từng dòng. |
| CL1897 | F10 | Phí nhiều lần khi cắt nhỏ lệnh. Kiểm phần đầu maker phần sau taker với đối chứng “đổi currency phí sau fill đầu”. Yêu cầu tính Decimal theo điểm làm tròn khai báo và so từng dòng. |
| CL1898 | F10 | Phí nhiều lần khi cắt nhỏ lệnh. Kiểm phần đầu maker phần sau taker với đối chứng “sửa phí sau khi hết vị thế”. Yêu cầu tính Decimal theo điểm làm tròn khai báo và so từng dòng. |
| CL1899 | F10 | Phí nhiều lần khi cắt nhỏ lệnh. Kiểm đóng sau thanh lý một phần với đối chứng “phí sát nửa đơn vị”. Yêu cầu tính Decimal theo điểm làm tròn khai báo và so từng dòng. |
| CL1900 | F10 | Phí nhiều lần khi cắt nhỏ lệnh. Kiểm đóng sau thanh lý một phần với đối chứng “phí đúng một đơn vị”. Yêu cầu tính Decimal theo điểm làm tròn khai báo và so từng dòng. |
| CL1901 | F10 | Phí nhiều lần khi cắt nhỏ lệnh. Kiểm đóng sau thanh lý một phần với đối chứng “rebate và phí bù nhau”. Yêu cầu tính Decimal theo điểm làm tròn khai báo và so từng dòng. |
| CL1902 | F10 | Phí nhiều lần khi cắt nhỏ lệnh. Kiểm đóng sau thanh lý một phần với đối chứng “đổi currency phí sau fill đầu”. Yêu cầu tính Decimal theo điểm làm tròn khai báo và so từng dòng. |
| CL1903 | F10 | Phí nhiều lần khi cắt nhỏ lệnh. Kiểm đóng sau thanh lý một phần với đối chứng “sửa phí sau khi hết vị thế”. Yêu cầu tính Decimal theo điểm làm tròn khai báo và so từng dòng. |
| CL1904 | F18 | Thanh lý tiếp sau IOC thiếu depth. Kiểm đóng nửa thiếu hụt với đối chứng “funding đến ngay sau IOC”. Yêu cầu tính lại MM sau mỗi lần và chặn chi tiêu depth cũ. |
| CL1905 | F18 | Thanh lý tiếp sau IOC thiếu depth. Kiểm đóng nửa thiếu hụt với đối chứng “FX đảo chiều trước lần sau”. Yêu cầu tính lại MM sau mỗi lần và chặn chi tiêu depth cũ. |
| CL1906 | F18 | Thanh lý tiếp sau IOC thiếu depth. Kiểm đóng nửa thiếu hụt với đối chứng “mark mới chưa đến”. Yêu cầu tính lại MM sau mỗi lần và chặn chi tiêu depth cũ. |
| CL1907 | F18 | Thanh lý tiếp sau IOC thiếu depth. Kiểm đóng nửa thiếu hụt với đối chứng “đồng owner giảm tay”. Yêu cầu tính lại MM sau mỗi lần và chặn chi tiêu depth cũ. |
| CL1908 | F18 | Thanh lý tiếp sau IOC thiếu depth. Kiểm đóng nửa thiếu hụt với đối chứng “owner khác bổ sung tiền”. Yêu cầu tính lại MM sau mỗi lần và chặn chi tiêu depth cũ. |
| CL1909 | F18 | Thanh lý tiếp sau IOC thiếu depth. Kiểm chỉ đủ một lot với đối chứng “funding đến ngay sau IOC”. Yêu cầu tính lại MM sau mỗi lần và chặn chi tiêu depth cũ. |
| CL1910 | F18 | Thanh lý tiếp sau IOC thiếu depth. Kiểm chỉ đủ một lot với đối chứng “FX đảo chiều trước lần sau”. Yêu cầu tính lại MM sau mỗi lần và chặn chi tiêu depth cũ. |
| CL1911 | F18 | Thanh lý tiếp sau IOC thiếu depth. Kiểm chỉ đủ một lot với đối chứng “mark mới chưa đến”. Yêu cầu tính lại MM sau mỗi lần và chặn chi tiêu depth cũ. |
| CL1912 | F18 | Thanh lý tiếp sau IOC thiếu depth. Kiểm chỉ đủ một lot với đối chứng “đồng owner giảm tay”. Yêu cầu tính lại MM sau mỗi lần và chặn chi tiêu depth cũ. |
| CL1913 | F18 | Thanh lý tiếp sau IOC thiếu depth. Kiểm chỉ đủ một lot với đối chứng “owner khác bổ sung tiền”. Yêu cầu tính lại MM sau mỗi lần và chặn chi tiêu depth cũ. |
| CL1914 | F18 | Thanh lý tiếp sau IOC thiếu depth. Kiểm không có bid với đối chứng “funding đến ngay sau IOC”. Yêu cầu tính lại MM sau mỗi lần và chặn chi tiêu depth cũ. |
| CL1915 | F18 | Thanh lý tiếp sau IOC thiếu depth. Kiểm không có bid với đối chứng “FX đảo chiều trước lần sau”. Yêu cầu tính lại MM sau mỗi lần và chặn chi tiêu depth cũ. |
| CL1916 | F18 | Thanh lý tiếp sau IOC thiếu depth. Kiểm không có bid với đối chứng “mark mới chưa đến”. Yêu cầu tính lại MM sau mỗi lần và chặn chi tiêu depth cũ. |
| CL1917 | F18 | Thanh lý tiếp sau IOC thiếu depth. Kiểm không có bid với đối chứng “đồng owner giảm tay”. Yêu cầu tính lại MM sau mỗi lần và chặn chi tiêu depth cũ. |
| CL1918 | F18 | Thanh lý tiếp sau IOC thiếu depth. Kiểm không có bid với đối chứng “owner khác bổ sung tiền”. Yêu cầu tính lại MM sau mỗi lần và chặn chi tiêu depth cũ. |
| CL1919 | F18 | Thanh lý tiếp sau IOC thiếu depth. Kiểm không có ask với đối chứng “funding đến ngay sau IOC”. Yêu cầu tính lại MM sau mỗi lần và chặn chi tiêu depth cũ. |
| CL1920 | F18 | Thanh lý tiếp sau IOC thiếu depth. Kiểm không có ask với đối chứng “FX đảo chiều trước lần sau”. Yêu cầu tính lại MM sau mỗi lần và chặn chi tiêu depth cũ. |
| CL1921 | F18 | Thanh lý tiếp sau IOC thiếu depth. Kiểm không có ask với đối chứng “mark mới chưa đến”. Yêu cầu tính lại MM sau mỗi lần và chặn chi tiêu depth cũ. |
| CL1922 | F18 | Thanh lý tiếp sau IOC thiếu depth. Kiểm không có ask với đối chứng “đồng owner giảm tay”. Yêu cầu tính lại MM sau mỗi lần và chặn chi tiêu depth cũ. |
| CL1923 | F18 | Thanh lý tiếp sau IOC thiếu depth. Kiểm không có ask với đối chứng “owner khác bổ sung tiền”. Yêu cầu tính lại MM sau mỗi lần và chặn chi tiêu depth cũ. |
| CL1924 | F18 | Thanh lý tiếp sau IOC thiếu depth. Kiểm vừa đủ thoát breach với đối chứng “funding đến ngay sau IOC”. Yêu cầu tính lại MM sau mỗi lần và chặn chi tiêu depth cũ. |
| CL1925 | F18 | Thanh lý tiếp sau IOC thiếu depth. Kiểm vừa đủ thoát breach với đối chứng “FX đảo chiều trước lần sau”. Yêu cầu tính lại MM sau mỗi lần và chặn chi tiêu depth cũ. |
| CL1926 | F18 | Thanh lý tiếp sau IOC thiếu depth. Kiểm vừa đủ thoát breach với đối chứng “mark mới chưa đến”. Yêu cầu tính lại MM sau mỗi lần và chặn chi tiêu depth cũ. |
| CL1927 | F18 | Thanh lý tiếp sau IOC thiếu depth. Kiểm vừa đủ thoát breach với đối chứng “đồng owner giảm tay”. Yêu cầu tính lại MM sau mỗi lần và chặn chi tiêu depth cũ. |
| CL1928 | F18 | Thanh lý tiếp sau IOC thiếu depth. Kiểm vừa đủ thoát breach với đối chứng “owner khác bổ sung tiền”. Yêu cầu tính lại MM sau mỗi lần và chặn chi tiêu depth cũ. |
| CL1929 | F16 | IOC và FOK cùng giới hạn tiền. Kiểm FOK trước IOC với đối chứng “thiếu lot ở tầng cuối”. Yêu cầu đo depth theo giá, phí, reserve và phần bị hủy. |
| CL1930 | F16 | IOC và FOK cùng giới hạn tiền. Kiểm FOK trước IOC với đối chứng “vừa đủ depth nhưng thiếu phí”. Yêu cầu đo depth theo giá, phí, reserve và phần bị hủy. |
| CL1931 | F16 | IOC và FOK cùng giới hạn tiền. Kiểm FOK trước IOC với đối chứng “đủ phí nhưng thiếu reserve”. Yêu cầu đo depth theo giá, phí, reserve và phần bị hủy. |
| CL1932 | F16 | IOC và FOK cùng giới hạn tiền. Kiểm FOK trước IOC với đối chứng “đúng limit chưa có FX”. Yêu cầu đo depth theo giá, phí, reserve và phần bị hủy. |
| CL1933 | F16 | IOC và FOK cùng giới hạn tiền. Kiểm FOK trước IOC với đối chứng “đối chứng đủ mọi điều kiện”. Yêu cầu đo depth theo giá, phí, reserve và phần bị hủy. |
| CL1934 | F16 | IOC và FOK cùng giới hạn tiền. Kiểm IOC trước FOK với đối chứng “thiếu lot ở tầng cuối”. Yêu cầu đo depth theo giá, phí, reserve và phần bị hủy. |
| CL1935 | F16 | IOC và FOK cùng giới hạn tiền. Kiểm IOC trước FOK với đối chứng “vừa đủ depth nhưng thiếu phí”. Yêu cầu đo depth theo giá, phí, reserve và phần bị hủy. |
| CL1936 | F16 | IOC và FOK cùng giới hạn tiền. Kiểm IOC trước FOK với đối chứng “đủ phí nhưng thiếu reserve”. Yêu cầu đo depth theo giá, phí, reserve và phần bị hủy. |
| CL1937 | F16 | IOC và FOK cùng giới hạn tiền. Kiểm IOC trước FOK với đối chứng “đúng limit chưa có FX”. Yêu cầu đo depth theo giá, phí, reserve và phần bị hủy. |
| CL1938 | F16 | IOC và FOK cùng giới hạn tiền. Kiểm IOC trước FOK với đối chứng “đối chứng đủ mọi điều kiện”. Yêu cầu đo depth theo giá, phí, reserve và phần bị hủy. |
| CL1939 | F16 | IOC và FOK cùng giới hạn tiền. Kiểm FOK sau replace tăng size với đối chứng “thiếu lot ở tầng cuối”. Yêu cầu đo depth theo giá, phí, reserve và phần bị hủy. |
| CL1940 | F16 | IOC và FOK cùng giới hạn tiền. Kiểm FOK sau replace tăng size với đối chứng “vừa đủ depth nhưng thiếu phí”. Yêu cầu đo depth theo giá, phí, reserve và phần bị hủy. |
| CL1941 | F16 | IOC và FOK cùng giới hạn tiền. Kiểm FOK sau replace tăng size với đối chứng “đủ phí nhưng thiếu reserve”. Yêu cầu đo depth theo giá, phí, reserve và phần bị hủy. |
| CL1942 | F16 | IOC và FOK cùng giới hạn tiền. Kiểm FOK sau replace tăng size với đối chứng “đúng limit chưa có FX”. Yêu cầu đo depth theo giá, phí, reserve và phần bị hủy. |
| CL1943 | F16 | IOC và FOK cùng giới hạn tiền. Kiểm FOK sau replace tăng size với đối chứng “đối chứng đủ mọi điều kiện”. Yêu cầu đo depth theo giá, phí, reserve và phần bị hủy. |
| CL1944 | F16 | IOC và FOK cùng giới hạn tiền. Kiểm IOC sau FOK tự khớp với đối chứng “thiếu lot ở tầng cuối”. Yêu cầu đo depth theo giá, phí, reserve và phần bị hủy. |
| CL1945 | F16 | IOC và FOK cùng giới hạn tiền. Kiểm IOC sau FOK tự khớp với đối chứng “vừa đủ depth nhưng thiếu phí”. Yêu cầu đo depth theo giá, phí, reserve và phần bị hủy. |
| CL1946 | F16 | IOC và FOK cùng giới hạn tiền. Kiểm IOC sau FOK tự khớp với đối chứng “đủ phí nhưng thiếu reserve”. Yêu cầu đo depth theo giá, phí, reserve và phần bị hủy. |
| CL1947 | F16 | IOC và FOK cùng giới hạn tiền. Kiểm IOC sau FOK tự khớp với đối chứng “đúng limit chưa có FX”. Yêu cầu đo depth theo giá, phí, reserve và phần bị hủy. |
| CL1948 | F16 | IOC và FOK cùng giới hạn tiền. Kiểm IOC sau FOK tự khớp với đối chứng “đối chứng đủ mọi điều kiện”. Yêu cầu đo depth theo giá, phí, reserve và phần bị hủy. |
| CL1949 | F16 | IOC và FOK cùng giới hạn tiền. Kiểm FOK sau fill chia nhiều giá với đối chứng “thiếu lot ở tầng cuối”. Yêu cầu đo depth theo giá, phí, reserve và phần bị hủy. |
| CL1950 | F16 | IOC và FOK cùng giới hạn tiền. Kiểm FOK sau fill chia nhiều giá với đối chứng “vừa đủ depth nhưng thiếu phí”. Yêu cầu đo depth theo giá, phí, reserve và phần bị hủy. |
| CL1951 | F16 | IOC và FOK cùng giới hạn tiền. Kiểm FOK sau fill chia nhiều giá với đối chứng “đủ phí nhưng thiếu reserve”. Yêu cầu đo depth theo giá, phí, reserve và phần bị hủy. |
| CL1952 | F16 | IOC và FOK cùng giới hạn tiền. Kiểm FOK sau fill chia nhiều giá với đối chứng “đúng limit chưa có FX”. Yêu cầu đo depth theo giá, phí, reserve và phần bị hủy. |
| CL1953 | F16 | IOC và FOK cùng giới hạn tiền. Kiểm FOK sau fill chia nhiều giá với đối chứng “đối chứng đủ mọi điều kiện”. Yêu cầu đo depth theo giá, phí, reserve và phần bị hủy. |
| CL1954 | F19 | Giao trang audit cùng timestamp. Kiểm mở rồi giảm với đối chứng “cắt giữa hai sequence”. Yêu cầu so khóa duy nhất với phiên liên tục và trạng thái sau từ chối. |
| CL1955 | F19 | Giao trang audit cùng timestamp. Kiểm mở rồi giảm với đối chứng “đọc trang kế hai lần”. Yêu cầu so khóa duy nhất với phiên liên tục và trạng thái sau từ chối. |
| CL1956 | F19 | Giao trang audit cùng timestamp. Kiểm mở rồi giảm với đối chứng “ghép ngược khi đã có khóa thứ tự”. Yêu cầu so khóa duy nhất với phiên liên tục và trạng thái sau từ chối. |
| CL1957 | F19 | Giao trang audit cùng timestamp. Kiểm mở rồi giảm với đối chứng “thiếu hàng đầu trang sau”. Yêu cầu so khóa duy nhất với phiên liên tục và trạng thái sau từ chối. |
| CL1958 | F19 | Giao trang audit cùng timestamp. Kiểm mở rồi giảm với đối chứng “restore giữa hai trang”. Yêu cầu so khóa duy nhất với phiên liên tục và trạng thái sau từ chối. |
| CL1959 | F19 | Giao trang audit cùng timestamp. Kiểm đảo chiều hai fill với đối chứng “cắt giữa hai sequence”. Yêu cầu so khóa duy nhất với phiên liên tục và trạng thái sau từ chối. |
| CL1960 | F19 | Giao trang audit cùng timestamp. Kiểm đảo chiều hai fill với đối chứng “đọc trang kế hai lần”. Yêu cầu so khóa duy nhất với phiên liên tục và trạng thái sau từ chối. |
| CL1961 | F19 | Giao trang audit cùng timestamp. Kiểm đảo chiều hai fill với đối chứng “ghép ngược khi đã có khóa thứ tự”. Yêu cầu so khóa duy nhất với phiên liên tục và trạng thái sau từ chối. |
| CL1962 | F19 | Giao trang audit cùng timestamp. Kiểm đảo chiều hai fill với đối chứng “thiếu hàng đầu trang sau”. Yêu cầu so khóa duy nhất với phiên liên tục và trạng thái sau từ chối. |
| CL1963 | F19 | Giao trang audit cùng timestamp. Kiểm đảo chiều hai fill với đối chứng “restore giữa hai trang”. Yêu cầu so khóa duy nhất với phiên liên tục và trạng thái sau từ chối. |
| CL1964 | F19 | Giao trang audit cùng timestamp. Kiểm phí rồi hoàn phí với đối chứng “cắt giữa hai sequence”. Yêu cầu so khóa duy nhất với phiên liên tục và trạng thái sau từ chối. |
| CL1965 | F19 | Giao trang audit cùng timestamp. Kiểm phí rồi hoàn phí với đối chứng “đọc trang kế hai lần”. Yêu cầu so khóa duy nhất với phiên liên tục và trạng thái sau từ chối. |
| CL1966 | F19 | Giao trang audit cùng timestamp. Kiểm phí rồi hoàn phí với đối chứng “ghép ngược khi đã có khóa thứ tự”. Yêu cầu so khóa duy nhất với phiên liên tục và trạng thái sau từ chối. |
| CL1967 | F19 | Giao trang audit cùng timestamp. Kiểm phí rồi hoàn phí với đối chứng “thiếu hàng đầu trang sau”. Yêu cầu so khóa duy nhất với phiên liên tục và trạng thái sau từ chối. |
| CL1968 | F19 | Giao trang audit cùng timestamp. Kiểm phí rồi hoàn phí với đối chứng “restore giữa hai trang”. Yêu cầu so khóa duy nhất với phiên liên tục và trạng thái sau từ chối. |
| CL1969 | F19 | Giao trang audit cùng timestamp. Kiểm fixing và thanh toán với đối chứng “cắt giữa hai sequence”. Yêu cầu so khóa duy nhất với phiên liên tục và trạng thái sau từ chối. |
| CL1970 | F19 | Giao trang audit cùng timestamp. Kiểm fixing và thanh toán với đối chứng “đọc trang kế hai lần”. Yêu cầu so khóa duy nhất với phiên liên tục và trạng thái sau từ chối. |
| CL1971 | F19 | Giao trang audit cùng timestamp. Kiểm fixing và thanh toán với đối chứng “ghép ngược khi đã có khóa thứ tự”. Yêu cầu so khóa duy nhất với phiên liên tục và trạng thái sau từ chối. |
| CL1972 | F19 | Giao trang audit cùng timestamp. Kiểm fixing và thanh toán với đối chứng “thiếu hàng đầu trang sau”. Yêu cầu so khóa duy nhất với phiên liên tục và trạng thái sau từ chối. |
| CL1973 | F19 | Giao trang audit cùng timestamp. Kiểm fixing và thanh toán với đối chứng “restore giữa hai trang”. Yêu cầu so khóa duy nhất với phiên liên tục và trạng thái sau từ chối. |
| CL1974 | F19 | Giao trang audit cùng timestamp. Kiểm mandate rồi fill với đối chứng “cắt giữa hai sequence”. Yêu cầu so khóa duy nhất với phiên liên tục và trạng thái sau từ chối. |
| CL1975 | F19 | Giao trang audit cùng timestamp. Kiểm mandate rồi fill với đối chứng “đọc trang kế hai lần”. Yêu cầu so khóa duy nhất với phiên liên tục và trạng thái sau từ chối. |
| CL1976 | F19 | Giao trang audit cùng timestamp. Kiểm mandate rồi fill với đối chứng “ghép ngược khi đã có khóa thứ tự”. Yêu cầu so khóa duy nhất với phiên liên tục và trạng thái sau từ chối. |
| CL1977 | F19 | Giao trang audit cùng timestamp. Kiểm mandate rồi fill với đối chứng “thiếu hàng đầu trang sau”. Yêu cầu so khóa duy nhất với phiên liên tục và trạng thái sau từ chối. |
| CL1978 | F19 | Giao trang audit cùng timestamp. Kiểm mandate rồi fill với đối chứng “restore giữa hai trang”. Yêu cầu so khóa duy nhất với phiên liên tục và trạng thái sau từ chối. |
| CL1979 | F20 | Liên kết revision qua các report. Kiểm thay giá trước khớp với đối chứng “source nhảy qua một số”. Yêu cầu lần về đúng root và kiểm từ chối liên kết giả. |
| CL1980 | F20 | Liên kết revision qua các report. Kiểm thay giá trước khớp với đối chứng “report đến muộn hơn operation”. Yêu cầu lần về đúng root và kiểm từ chối liên kết giả. |
| CL1981 | F20 | Liên kết revision qua các report. Kiểm thay giá trước khớp với đối chứng “ID report nhỏ hơn ID order”. Yêu cầu lần về đúng root và kiểm từ chối liên kết giả. |
| CL1982 | F20 | Liên kết revision qua các report. Kiểm thay giá trước khớp với đối chứng “hai namespace chỉ giao một số”. Yêu cầu lần về đúng root và kiểm từ chối liên kết giả. |
| CL1983 | F20 | Liên kết revision qua các report. Kiểm thay giá trước khớp với đối chứng “thiếu bản gốc có chủ đích”. Yêu cầu lần về đúng root và kiểm từ chối liên kết giả. |
| CL1984 | F20 | Liên kết revision qua các report. Kiểm giảm dư sau fill với đối chứng “source nhảy qua một số”. Yêu cầu lần về đúng root và kiểm từ chối liên kết giả. |
| CL1985 | F20 | Liên kết revision qua các report. Kiểm giảm dư sau fill với đối chứng “report đến muộn hơn operation”. Yêu cầu lần về đúng root và kiểm từ chối liên kết giả. |
| CL1986 | F20 | Liên kết revision qua các report. Kiểm giảm dư sau fill với đối chứng “ID report nhỏ hơn ID order”. Yêu cầu lần về đúng root và kiểm từ chối liên kết giả. |
| CL1987 | F20 | Liên kết revision qua các report. Kiểm giảm dư sau fill với đối chứng “hai namespace chỉ giao một số”. Yêu cầu lần về đúng root và kiểm từ chối liên kết giả. |
| CL1988 | F20 | Liên kết revision qua các report. Kiểm giảm dư sau fill với đối chứng “thiếu bản gốc có chủ đích”. Yêu cầu lần về đúng root và kiểm từ chối liên kết giả. |
| CL1989 | F20 | Liên kết revision qua các report. Kiểm hủy sau sửa với đối chứng “source nhảy qua một số”. Yêu cầu lần về đúng root và kiểm từ chối liên kết giả. |
| CL1990 | F20 | Liên kết revision qua các report. Kiểm hủy sau sửa với đối chứng “report đến muộn hơn operation”. Yêu cầu lần về đúng root và kiểm từ chối liên kết giả. |
| CL1991 | F20 | Liên kết revision qua các report. Kiểm hủy sau sửa với đối chứng “ID report nhỏ hơn ID order”. Yêu cầu lần về đúng root và kiểm từ chối liên kết giả. |
| CL1992 | F20 | Liên kết revision qua các report. Kiểm hủy sau sửa với đối chứng “hai namespace chỉ giao một số”. Yêu cầu lần về đúng root và kiểm từ chối liên kết giả. |
| CL1993 | F20 | Liên kết revision qua các report. Kiểm hủy sau sửa với đối chứng “thiếu bản gốc có chủ đích”. Yêu cầu lần về đúng root và kiểm từ chối liên kết giả. |
| CL1994 | F20 | Liên kết revision qua các report. Kiểm replace đổi ID với đối chứng “source nhảy qua một số”. Yêu cầu lần về đúng root và kiểm từ chối liên kết giả. |
| CL1995 | F20 | Liên kết revision qua các report. Kiểm replace đổi ID với đối chứng “report đến muộn hơn operation”. Yêu cầu lần về đúng root và kiểm từ chối liên kết giả. |
| CL1996 | F20 | Liên kết revision qua các report. Kiểm replace đổi ID với đối chứng “ID report nhỏ hơn ID order”. Yêu cầu lần về đúng root và kiểm từ chối liên kết giả. |
| CL1997 | F20 | Liên kết revision qua các report. Kiểm replace đổi ID với đối chứng “hai namespace chỉ giao một số”. Yêu cầu lần về đúng root và kiểm từ chối liên kết giả. |
| CL1998 | F20 | Liên kết revision qua các report. Kiểm replace đổi ID với đối chứng “thiếu bản gốc có chủ đích”. Yêu cầu lần về đúng root và kiểm từ chối liên kết giả. |
| CL1999 | F20 | Liên kết revision qua các report. Kiểm correction sau terminal với đối chứng “source nhảy qua một số”. Yêu cầu lần về đúng root và kiểm từ chối liên kết giả. |
| CL2000 | F20 | Liên kết revision qua các report. Kiểm correction sau terminal với đối chứng “report đến muộn hơn operation”. Yêu cầu lần về đúng root và kiểm từ chối liên kết giả. |
| CL2001 | F20 | Liên kết revision qua các report. Kiểm correction sau terminal với đối chứng “ID report nhỏ hơn ID order”. Yêu cầu lần về đúng root và kiểm từ chối liên kết giả. |
| CL2002 | F20 | Liên kết revision qua các report. Kiểm correction sau terminal với đối chứng “hai namespace chỉ giao một số”. Yêu cầu lần về đúng root và kiểm từ chối liên kết giả. |
| CL2003 | F20 | Liên kết revision qua các report. Kiểm correction sau terminal với đối chứng “thiếu bản gốc có chủ đích”. Yêu cầu lần về đúng root và kiểm từ chối liên kết giả. |
