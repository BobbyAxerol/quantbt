# CL2004–2203 · Danh mục, sizing và win rate

Bobby giao tiếp các vòng kiểm định ngày 23/12/2026 UTC. Đọc AGENTS.md,
[kế hoạch](implement.md#cl1604-cl2603), [guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#cl1604-cl2603),
[handoff](QUANTBT_CLAUDE_EXECUTION_HANDOFF_VI.md),
[phiếu trước](QUANTBT_CLAUDE_EXECUTION_CL1804_CL2003_VI.md),
[quy trình niêm](QUANTBT_CLAUDE_EXECUTION_CL564_CL603_VI.md)
và [cleanup](../docs/BUILD_TEST_CLEANUP.md).

## Bàn giao và phạm vi

Giữ tám nhóm soạn cùng một người đọc chéo và tính tay, tính chung với
các vòng đang chạy. Giữ trần chung của phiếu trước.
Mỗi nhóm chốt dải đang giữ rồi nhận một dải bên dưới, không phải đợi
nhóm khác. Một ID một người giữ. Ghi ACK theo SHA256 và START dưới flock
trong CHANNEL theo REVIEW_OWNER. Nếu chuyển ID, ghi trước khi chạy.
Nhắc khi cả hàng còn 100, 30 và 5 ID. Bàn giao từng ID và đối chứng nhỏ nhất ngay
khi có. Chốt FINAL_CL2004_CL2203_VI.md và WAITING khi xong nếu chưa có phiếu mới.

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

## Chạy liên tục qua đêm · Phiếu 3/5

[Điều phối CL1604–2603](implement.md#cl1604-cl2603). Ghi ACK hash một
lần cho từng phiếu hoặc cả bộ. Nhóm giữ dải thứ k đi tiếp dải thứ k ở
phiếu sau khi đã bàn giao dải mình, kể cả khi nhóm khác chưa xong.
Mỗi dải 25 ID, đọc chéo theo 4 ID và cả ID cuối. Không mở thêm nhóm,
slot hay worker cho phiếu mới. Giữ tổng ngân sách như trên cho cả năm
phiếu cùng lúc. Nếu nhóm hết việc, nhận dải chưa có người giữ qua
CHANNEL, hoặc kiểm lại các ca thiếu bằng chứng. Ghi START trước khi làm.
Tiếp theo [CL2204–2403](QUANTBT_CLAUDE_EXECUTION_CL2204_CL2403_VI.md).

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
| CL2004–2028 | F17 | V4/V5 so direct và prepared |
| CL2029–2053 | F17 | BAR1M đối soát giá thực thi và nguồn định giá |
| CL2054–2078 | F15 | Phân bổ vốn theo quota danh mục |
| CL2079–2103 | F10 | Sizing từ NAV khả dụng |
| CL2104–2128 | F18 | Phần bù rủi ro trong stress công bố |
| CL2129–2153 | F16 | Phân bổ giới hạn theo gói nhiều chân |
| CL2154–2178 | F19 | Đổi chủ journal sau khi trả nợ |
| CL2179–2203 | F13 | Win rate khi thay đơn vị giao dịch |

| ID | Nhóm | Tình huống và đối chứng |
|---|---|---|
| CL2004 | F17 | V4/V5 so direct và prepared. Kiểm lịch có nến nghỉ giữa phiên với đối chứng “MARKET tại Open kế”. Yêu cầu so hash lịch, index, fill hoặc lỗi đầu vào ở cả hai route. |
| CL2005 | F17 | V4/V5 so direct và prepared. Kiểm lịch có nến nghỉ giữa phiên với đối chứng “AMEND một tick”. Yêu cầu so hash lịch, index, fill hoặc lỗi đầu vào ở cả hai route. |
| CL2006 | F17 | V4/V5 so direct và prepared. Kiểm lịch có nến nghỉ giữa phiên với đối chứng “CANCEL trước giá chạm”. Yêu cầu so hash lịch, index, fill hoặc lỗi đầu vào ở cả hai route. |
| CL2007 | F17 | V4/V5 so direct và prepared. Kiểm lịch có nến nghỉ giữa phiên với đối chứng “REPLACE đổi quantity”. Yêu cầu so hash lịch, index, fill hoặc lỗi đầu vào ở cả hai route. |
| CL2008 | F17 | V4/V5 so direct và prepared. Kiểm lịch có nến nghỉ giữa phiên với đối chứng “OCO kích hoạt cùng bar”. Yêu cầu so hash lịch, index, fill hoặc lỗi đầu vào ở cả hai route. |
| CL2009 | F17 | V4/V5 so direct và prepared. Kiểm đổi múi giờ nhưng giữ instant với đối chứng “MARKET tại Open kế”. Yêu cầu so hash lịch, index, fill hoặc lỗi đầu vào ở cả hai route. |
| CL2010 | F17 | V4/V5 so direct và prepared. Kiểm đổi múi giờ nhưng giữ instant với đối chứng “AMEND một tick”. Yêu cầu so hash lịch, index, fill hoặc lỗi đầu vào ở cả hai route. |
| CL2011 | F17 | V4/V5 so direct và prepared. Kiểm đổi múi giờ nhưng giữ instant với đối chứng “CANCEL trước giá chạm”. Yêu cầu so hash lịch, index, fill hoặc lỗi đầu vào ở cả hai route. |
| CL2012 | F17 | V4/V5 so direct và prepared. Kiểm đổi múi giờ nhưng giữ instant với đối chứng “REPLACE đổi quantity”. Yêu cầu so hash lịch, index, fill hoặc lỗi đầu vào ở cả hai route. |
| CL2013 | F17 | V4/V5 so direct và prepared. Kiểm đổi múi giờ nhưng giữ instant với đối chứng “OCO kích hoạt cùng bar”. Yêu cầu so hash lịch, index, fill hoặc lỗi đầu vào ở cả hai route. |
| CL2014 | F17 | V4/V5 so direct và prepared. Kiểm symbol trùng tiền tố với đối chứng “MARKET tại Open kế”. Yêu cầu so hash lịch, index, fill hoặc lỗi đầu vào ở cả hai route. |
| CL2015 | F17 | V4/V5 so direct và prepared. Kiểm symbol trùng tiền tố với đối chứng “AMEND một tick”. Yêu cầu so hash lịch, index, fill hoặc lỗi đầu vào ở cả hai route. |
| CL2016 | F17 | V4/V5 so direct và prepared. Kiểm symbol trùng tiền tố với đối chứng “CANCEL trước giá chạm”. Yêu cầu so hash lịch, index, fill hoặc lỗi đầu vào ở cả hai route. |
| CL2017 | F17 | V4/V5 so direct và prepared. Kiểm symbol trùng tiền tố với đối chứng “REPLACE đổi quantity”. Yêu cầu so hash lịch, index, fill hoặc lỗi đầu vào ở cả hai route. |
| CL2018 | F17 | V4/V5 so direct và prepared. Kiểm symbol trùng tiền tố với đối chứng “OCO kích hoạt cùng bar”. Yêu cầu so hash lịch, index, fill hoặc lỗi đầu vào ở cả hai route. |
| CL2019 | F17 | V4/V5 so direct và prepared. Kiểm nến lặp close khác wick với đối chứng “MARKET tại Open kế”. Yêu cầu so hash lịch, index, fill hoặc lỗi đầu vào ở cả hai route. |
| CL2020 | F17 | V4/V5 so direct và prepared. Kiểm nến lặp close khác wick với đối chứng “AMEND một tick”. Yêu cầu so hash lịch, index, fill hoặc lỗi đầu vào ở cả hai route. |
| CL2021 | F17 | V4/V5 so direct và prepared. Kiểm nến lặp close khác wick với đối chứng “CANCEL trước giá chạm”. Yêu cầu so hash lịch, index, fill hoặc lỗi đầu vào ở cả hai route. |
| CL2022 | F17 | V4/V5 so direct và prepared. Kiểm nến lặp close khác wick với đối chứng “REPLACE đổi quantity”. Yêu cầu so hash lịch, index, fill hoặc lỗi đầu vào ở cả hai route. |
| CL2023 | F17 | V4/V5 so direct và prepared. Kiểm nến lặp close khác wick với đối chứng “OCO kích hoạt cùng bar”. Yêu cầu so hash lịch, index, fill hoặc lỗi đầu vào ở cả hai route. |
| CL2024 | F17 | V4/V5 so direct và prepared. Kiểm thay đổi ở đúng nến cuối với đối chứng “MARKET tại Open kế”. Yêu cầu so hash lịch, index, fill hoặc lỗi đầu vào ở cả hai route. |
| CL2025 | F17 | V4/V5 so direct và prepared. Kiểm thay đổi ở đúng nến cuối với đối chứng “AMEND một tick”. Yêu cầu so hash lịch, index, fill hoặc lỗi đầu vào ở cả hai route. |
| CL2026 | F17 | V4/V5 so direct và prepared. Kiểm thay đổi ở đúng nến cuối với đối chứng “CANCEL trước giá chạm”. Yêu cầu so hash lịch, index, fill hoặc lỗi đầu vào ở cả hai route. |
| CL2027 | F17 | V4/V5 so direct và prepared. Kiểm thay đổi ở đúng nến cuối với đối chứng “REPLACE đổi quantity”. Yêu cầu so hash lịch, index, fill hoặc lỗi đầu vào ở cả hai route. |
| CL2028 | F17 | V4/V5 so direct và prepared. Kiểm thay đổi ở đúng nến cuối với đối chứng “OCO kích hoạt cùng bar”. Yêu cầu so hash lịch, index, fill hoặc lỗi đầu vào ở cả hai route. |
| CL2029 | F17 | BAR1M đối soát giá thực thi và nguồn định giá. Kiểm râu trade xuyên stop nhưng mark đứng với đối chứng “chèn trigger gần cuối bar”. Yêu cầu tách nguồn trigger khỏi nguồn book và mark theo profile. |
| CL2030 | F17 | BAR1M đối soát giá thực thi và nguồn định giá. Kiểm râu trade xuyên stop nhưng mark đứng với đối chứng “dời Open kế ra ngoài limit”. Yêu cầu tách nguồn trigger khỏi nguồn book và mark theo profile. |
| CL2031 | F17 | BAR1M đối soát giá thực thi và nguồn định giá. Kiểm râu trade xuyên stop nhưng mark đứng với đối chứng “thêm một phút không giao dịch”. Yêu cầu tách nguồn trigger khỏi nguồn book và mark theo profile. |
| CL2032 | F17 | BAR1M đối soát giá thực thi và nguồn định giá. Kiểm râu trade xuyên stop nhưng mark đứng với đối chứng “chỉ thay dữ kiện sau close”. Yêu cầu tách nguồn trigger khỏi nguồn book và mark theo profile. |
| CL2033 | F17 | BAR1M đối soát giá thực thi và nguồn định giá. Kiểm râu trade xuyên stop nhưng mark đứng với đối chứng “đổi clock nhận không đổi clock kinh tế”. Yêu cầu tách nguồn trigger khỏi nguồn book và mark theo profile. |
| CL2034 | F17 | BAR1M đối soát giá thực thi và nguồn định giá. Kiểm mark xuyên MM nhưng last đứng với đối chứng “chèn trigger gần cuối bar”. Yêu cầu tách nguồn trigger khỏi nguồn book và mark theo profile. |
| CL2035 | F17 | BAR1M đối soát giá thực thi và nguồn định giá. Kiểm mark xuyên MM nhưng last đứng với đối chứng “dời Open kế ra ngoài limit”. Yêu cầu tách nguồn trigger khỏi nguồn book và mark theo profile. |
| CL2036 | F17 | BAR1M đối soát giá thực thi và nguồn định giá. Kiểm mark xuyên MM nhưng last đứng với đối chứng “thêm một phút không giao dịch”. Yêu cầu tách nguồn trigger khỏi nguồn book và mark theo profile. |
| CL2037 | F17 | BAR1M đối soát giá thực thi và nguồn định giá. Kiểm mark xuyên MM nhưng last đứng với đối chứng “chỉ thay dữ kiện sau close”. Yêu cầu tách nguồn trigger khỏi nguồn book và mark theo profile. |
| CL2038 | F17 | BAR1M đối soát giá thực thi và nguồn định giá. Kiểm mark xuyên MM nhưng last đứng với đối chứng “đổi clock nhận không đổi clock kinh tế”. Yêu cầu tách nguồn trigger khỏi nguồn book và mark theo profile. |
| CL2039 | F17 | BAR1M đối soát giá thực thi và nguồn định giá. Kiểm spread rộng đầu phút với đối chứng “chèn trigger gần cuối bar”. Yêu cầu tách nguồn trigger khỏi nguồn book và mark theo profile. |
| CL2040 | F17 | BAR1M đối soát giá thực thi và nguồn định giá. Kiểm spread rộng đầu phút với đối chứng “dời Open kế ra ngoài limit”. Yêu cầu tách nguồn trigger khỏi nguồn book và mark theo profile. |
| CL2041 | F17 | BAR1M đối soát giá thực thi và nguồn định giá. Kiểm spread rộng đầu phút với đối chứng “thêm một phút không giao dịch”. Yêu cầu tách nguồn trigger khỏi nguồn book và mark theo profile. |
| CL2042 | F17 | BAR1M đối soát giá thực thi và nguồn định giá. Kiểm spread rộng đầu phút với đối chứng “chỉ thay dữ kiện sau close”. Yêu cầu tách nguồn trigger khỏi nguồn book và mark theo profile. |
| CL2043 | F17 | BAR1M đối soát giá thực thi và nguồn định giá. Kiểm spread rộng đầu phút với đối chứng “đổi clock nhận không đổi clock kinh tế”. Yêu cầu tách nguồn trigger khỏi nguồn book và mark theo profile. |
| CL2044 | F17 | BAR1M đối soát giá thực thi và nguồn định giá. Kiểm gap đảo hướng giữa hai phút với đối chứng “chèn trigger gần cuối bar”. Yêu cầu tách nguồn trigger khỏi nguồn book và mark theo profile. |
| CL2045 | F17 | BAR1M đối soát giá thực thi và nguồn định giá. Kiểm gap đảo hướng giữa hai phút với đối chứng “dời Open kế ra ngoài limit”. Yêu cầu tách nguồn trigger khỏi nguồn book và mark theo profile. |
| CL2046 | F17 | BAR1M đối soát giá thực thi và nguồn định giá. Kiểm gap đảo hướng giữa hai phút với đối chứng “thêm một phút không giao dịch”. Yêu cầu tách nguồn trigger khỏi nguồn book và mark theo profile. |
| CL2047 | F17 | BAR1M đối soát giá thực thi và nguồn định giá. Kiểm gap đảo hướng giữa hai phút với đối chứng “chỉ thay dữ kiện sau close”. Yêu cầu tách nguồn trigger khỏi nguồn book và mark theo profile. |
| CL2048 | F17 | BAR1M đối soát giá thực thi và nguồn định giá. Kiểm gap đảo hướng giữa hai phút với đối chứng “đổi clock nhận không đổi clock kinh tế”. Yêu cầu tách nguồn trigger khỏi nguồn book và mark theo profile. |
| CL2049 | F17 | BAR1M đối soát giá thực thi và nguồn định giá. Kiểm mark bị thay trong phút với đối chứng “chèn trigger gần cuối bar”. Yêu cầu tách nguồn trigger khỏi nguồn book và mark theo profile. |
| CL2050 | F17 | BAR1M đối soát giá thực thi và nguồn định giá. Kiểm mark bị thay trong phút với đối chứng “dời Open kế ra ngoài limit”. Yêu cầu tách nguồn trigger khỏi nguồn book và mark theo profile. |
| CL2051 | F17 | BAR1M đối soát giá thực thi và nguồn định giá. Kiểm mark bị thay trong phút với đối chứng “thêm một phút không giao dịch”. Yêu cầu tách nguồn trigger khỏi nguồn book và mark theo profile. |
| CL2052 | F17 | BAR1M đối soát giá thực thi và nguồn định giá. Kiểm mark bị thay trong phút với đối chứng “chỉ thay dữ kiện sau close”. Yêu cầu tách nguồn trigger khỏi nguồn book và mark theo profile. |
| CL2053 | F17 | BAR1M đối soát giá thực thi và nguồn định giá. Kiểm mark bị thay trong phút với đối chứng “đổi clock nhận không đổi clock kinh tế”. Yêu cầu tách nguồn trigger khỏi nguồn book và mark theo profile. |
| CL2054 | F15 | Phân bổ vốn theo quota danh mục. Kiểm alpha hết hạn mức còn tiền chung với đối chứng “basket hai mã”. Yêu cầu tái dựng giới hạn cấp tài khoản và khoản giữ theo intent. |
| CL2055 | F15 | Phân bổ vốn theo quota danh mục. Kiểm alpha hết hạn mức còn tiền chung với đối chứng “rebalance một mã”. Yêu cầu tái dựng giới hạn cấp tài khoản và khoản giữ theo intent. |
| CL2056 | F15 | Phân bổ vốn theo quota danh mục. Kiểm alpha hết hạn mức còn tiền chung với đối chứng “đảo short thành long”. Yêu cầu tái dựng giới hạn cấp tài khoản và khoản giữ theo intent. |
| CL2057 | F15 | Phân bổ vốn theo quota danh mục. Kiểm alpha hết hạn mức còn tiền chung với đối chứng “thoát sạch về flat”. Yêu cầu tái dựng giới hạn cấp tài khoản và khoản giữ theo intent. |
| CL2058 | F15 | Phân bổ vốn theo quota danh mục. Kiểm alpha hết hạn mức còn tiền chung với đối chứng “amend tăng một bước”. Yêu cầu tái dựng giới hạn cấp tài khoản và khoản giữ theo intent. |
| CL2059 | F15 | Phân bổ vốn theo quota danh mục. Kiểm tiền chung cạn còn quota với đối chứng “basket hai mã”. Yêu cầu tái dựng giới hạn cấp tài khoản và khoản giữ theo intent. |
| CL2060 | F15 | Phân bổ vốn theo quota danh mục. Kiểm tiền chung cạn còn quota với đối chứng “rebalance một mã”. Yêu cầu tái dựng giới hạn cấp tài khoản và khoản giữ theo intent. |
| CL2061 | F15 | Phân bổ vốn theo quota danh mục. Kiểm tiền chung cạn còn quota với đối chứng “đảo short thành long”. Yêu cầu tái dựng giới hạn cấp tài khoản và khoản giữ theo intent. |
| CL2062 | F15 | Phân bổ vốn theo quota danh mục. Kiểm tiền chung cạn còn quota với đối chứng “thoát sạch về flat”. Yêu cầu tái dựng giới hạn cấp tài khoản và khoản giữ theo intent. |
| CL2063 | F15 | Phân bổ vốn theo quota danh mục. Kiểm tiền chung cạn còn quota với đối chứng “amend tăng một bước”. Yêu cầu tái dựng giới hạn cấp tài khoản và khoản giữ theo intent. |
| CL2064 | F15 | Phân bổ vốn theo quota danh mục. Kiểm hai alpha đồng hạng với đối chứng “basket hai mã”. Yêu cầu tái dựng giới hạn cấp tài khoản và khoản giữ theo intent. |
| CL2065 | F15 | Phân bổ vốn theo quota danh mục. Kiểm hai alpha đồng hạng với đối chứng “rebalance một mã”. Yêu cầu tái dựng giới hạn cấp tài khoản và khoản giữ theo intent. |
| CL2066 | F15 | Phân bổ vốn theo quota danh mục. Kiểm hai alpha đồng hạng với đối chứng “đảo short thành long”. Yêu cầu tái dựng giới hạn cấp tài khoản và khoản giữ theo intent. |
| CL2067 | F15 | Phân bổ vốn theo quota danh mục. Kiểm hai alpha đồng hạng với đối chứng “thoát sạch về flat”. Yêu cầu tái dựng giới hạn cấp tài khoản và khoản giữ theo intent. |
| CL2068 | F15 | Phân bổ vốn theo quota danh mục. Kiểm hai alpha đồng hạng với đối chứng “amend tăng một bước”. Yêu cầu tái dựng giới hạn cấp tài khoản và khoản giữ theo intent. |
| CL2069 | F15 | Phân bổ vốn theo quota danh mục. Kiểm một alpha âm PnL chưa kết chuyển với đối chứng “basket hai mã”. Yêu cầu tái dựng giới hạn cấp tài khoản và khoản giữ theo intent. |
| CL2070 | F15 | Phân bổ vốn theo quota danh mục. Kiểm một alpha âm PnL chưa kết chuyển với đối chứng “rebalance một mã”. Yêu cầu tái dựng giới hạn cấp tài khoản và khoản giữ theo intent. |
| CL2071 | F15 | Phân bổ vốn theo quota danh mục. Kiểm một alpha âm PnL chưa kết chuyển với đối chứng “đảo short thành long”. Yêu cầu tái dựng giới hạn cấp tài khoản và khoản giữ theo intent. |
| CL2072 | F15 | Phân bổ vốn theo quota danh mục. Kiểm một alpha âm PnL chưa kết chuyển với đối chứng “thoát sạch về flat”. Yêu cầu tái dựng giới hạn cấp tài khoản và khoản giữ theo intent. |
| CL2073 | F15 | Phân bổ vốn theo quota danh mục. Kiểm một alpha âm PnL chưa kết chuyển với đối chứng “amend tăng một bước”. Yêu cầu tái dựng giới hạn cấp tài khoản và khoản giữ theo intent. |
| CL2074 | F15 | Phân bổ vốn theo quota danh mục. Kiểm tiền chờ thu của alpha khác với đối chứng “basket hai mã”. Yêu cầu tái dựng giới hạn cấp tài khoản và khoản giữ theo intent. |
| CL2075 | F15 | Phân bổ vốn theo quota danh mục. Kiểm tiền chờ thu của alpha khác với đối chứng “rebalance một mã”. Yêu cầu tái dựng giới hạn cấp tài khoản và khoản giữ theo intent. |
| CL2076 | F15 | Phân bổ vốn theo quota danh mục. Kiểm tiền chờ thu của alpha khác với đối chứng “đảo short thành long”. Yêu cầu tái dựng giới hạn cấp tài khoản và khoản giữ theo intent. |
| CL2077 | F15 | Phân bổ vốn theo quota danh mục. Kiểm tiền chờ thu của alpha khác với đối chứng “thoát sạch về flat”. Yêu cầu tái dựng giới hạn cấp tài khoản và khoản giữ theo intent. |
| CL2078 | F15 | Phân bổ vốn theo quota danh mục. Kiểm tiền chờ thu của alpha khác với đối chứng “amend tăng một bước”. Yêu cầu tái dựng giới hạn cấp tài khoản và khoản giữ theo intent. |
| CL2079 | F10 | Sizing từ NAV khả dụng. Kiểm multiplier thập phân với đối chứng “NAV đến trễ một bar”. Yêu cầu so quantity khả thi theo đơn vị hợp đồng và dòng tiền. |
| CL2080 | F10 | Sizing từ NAV khả dụng. Kiểm multiplier thập phân với đối chứng “biến động mark sau quyết định”. Yêu cầu so quantity khả thi theo đơn vị hợp đồng và dòng tiền. |
| CL2081 | F10 | Sizing từ NAV khả dụng. Kiểm multiplier thập phân với đối chứng “sai một bước do floor”. Yêu cầu so quantity khả thi theo đơn vị hợp đồng và dòng tiền. |
| CL2082 | F10 | Sizing từ NAV khả dụng. Kiểm multiplier thập phân với đối chứng “chèn phí sát cutoff”. Yêu cầu so quantity khả thi theo đơn vị hợp đồng và dòng tiền. |
| CL2083 | F10 | Sizing từ NAV khả dụng. Kiểm multiplier thập phân với đối chứng “chia lệnh thành ba phần”. Yêu cầu so quantity khả thi theo đơn vị hợp đồng và dòng tiền. |
| CL2084 | F10 | Sizing từ NAV khả dụng. Kiểm lot gần giới hạn integer với đối chứng “NAV đến trễ một bar”. Yêu cầu so quantity khả thi theo đơn vị hợp đồng và dòng tiền. |
| CL2085 | F10 | Sizing từ NAV khả dụng. Kiểm lot gần giới hạn integer với đối chứng “biến động mark sau quyết định”. Yêu cầu so quantity khả thi theo đơn vị hợp đồng và dòng tiền. |
| CL2086 | F10 | Sizing từ NAV khả dụng. Kiểm lot gần giới hạn integer với đối chứng “sai một bước do floor”. Yêu cầu so quantity khả thi theo đơn vị hợp đồng và dòng tiền. |
| CL2087 | F10 | Sizing từ NAV khả dụng. Kiểm lot gần giới hạn integer với đối chứng “chèn phí sát cutoff”. Yêu cầu so quantity khả thi theo đơn vị hợp đồng và dòng tiền. |
| CL2088 | F10 | Sizing từ NAV khả dụng. Kiểm lot gần giới hạn integer với đối chứng “chia lệnh thành ba phần”. Yêu cầu so quantity khả thi theo đơn vị hợp đồng và dòng tiền. |
| CL2089 | F10 | Sizing từ NAV khả dụng. Kiểm phí cố định lớn với đối chứng “NAV đến trễ một bar”. Yêu cầu so quantity khả thi theo đơn vị hợp đồng và dòng tiền. |
| CL2090 | F10 | Sizing từ NAV khả dụng. Kiểm phí cố định lớn với đối chứng “biến động mark sau quyết định”. Yêu cầu so quantity khả thi theo đơn vị hợp đồng và dòng tiền. |
| CL2091 | F10 | Sizing từ NAV khả dụng. Kiểm phí cố định lớn với đối chứng “sai một bước do floor”. Yêu cầu so quantity khả thi theo đơn vị hợp đồng và dòng tiền. |
| CL2092 | F10 | Sizing từ NAV khả dụng. Kiểm phí cố định lớn với đối chứng “chèn phí sát cutoff”. Yêu cầu so quantity khả thi theo đơn vị hợp đồng và dòng tiền. |
| CL2093 | F10 | Sizing từ NAV khả dụng. Kiểm phí cố định lớn với đối chứng “chia lệnh thành ba phần”. Yêu cầu so quantity khả thi theo đơn vị hợp đồng và dòng tiền. |
| CL2094 | F10 | Sizing từ NAV khả dụng. Kiểm đòn bẩy bằng một với đối chứng “NAV đến trễ một bar”. Yêu cầu so quantity khả thi theo đơn vị hợp đồng và dòng tiền. |
| CL2095 | F10 | Sizing từ NAV khả dụng. Kiểm đòn bẩy bằng một với đối chứng “biến động mark sau quyết định”. Yêu cầu so quantity khả thi theo đơn vị hợp đồng và dòng tiền. |
| CL2096 | F10 | Sizing từ NAV khả dụng. Kiểm đòn bẩy bằng một với đối chứng “sai một bước do floor”. Yêu cầu so quantity khả thi theo đơn vị hợp đồng và dòng tiền. |
| CL2097 | F10 | Sizing từ NAV khả dụng. Kiểm đòn bẩy bằng một với đối chứng “chèn phí sát cutoff”. Yêu cầu so quantity khả thi theo đơn vị hợp đồng và dòng tiền. |
| CL2098 | F10 | Sizing từ NAV khả dụng. Kiểm đòn bẩy bằng một với đối chứng “chia lệnh thành ba phần”. Yêu cầu so quantity khả thi theo đơn vị hợp đồng và dòng tiền. |
| CL2099 | F10 | Sizing từ NAV khả dụng. Kiểm đòn bẩy phân số hợp lệ với đối chứng “NAV đến trễ một bar”. Yêu cầu so quantity khả thi theo đơn vị hợp đồng và dòng tiền. |
| CL2100 | F10 | Sizing từ NAV khả dụng. Kiểm đòn bẩy phân số hợp lệ với đối chứng “biến động mark sau quyết định”. Yêu cầu so quantity khả thi theo đơn vị hợp đồng và dòng tiền. |
| CL2101 | F10 | Sizing từ NAV khả dụng. Kiểm đòn bẩy phân số hợp lệ với đối chứng “sai một bước do floor”. Yêu cầu so quantity khả thi theo đơn vị hợp đồng và dòng tiền. |
| CL2102 | F10 | Sizing từ NAV khả dụng. Kiểm đòn bẩy phân số hợp lệ với đối chứng “chèn phí sát cutoff”. Yêu cầu so quantity khả thi theo đơn vị hợp đồng và dòng tiền. |
| CL2103 | F10 | Sizing từ NAV khả dụng. Kiểm đòn bẩy phân số hợp lệ với đối chứng “chia lệnh thành ba phần”. Yêu cầu so quantity khả thi theo đơn vị hợp đồng và dòng tiền. |
| CL2104 | F18 | Phần bù rủi ro trong stress công bố. Kiểm đổi tương quan hai mã với đối chứng “pending chưa khớp”. Yêu cầu kiểm từng component tại cutoff, không gán parity sàn. |
| CL2105 | F18 | Phần bù rủi ro trong stress công bố. Kiểm đổi tương quan hai mã với đối chứng “partial vừa khớp”. Yêu cầu kiểm từng component tại cutoff, không gán parity sàn. |
| CL2106 | F18 | Phần bù rủi ro trong stress công bố. Kiểm đổi tương quan hai mã với đối chứng “hedge đã đóng một bên”. Yêu cầu kiểm từng component tại cutoff, không gán parity sàn. |
| CL2107 | F18 | Phần bù rủi ro trong stress công bố. Kiểm đổi tương quan hai mã với đối chứng “phí vừa tạo khoản vay”. Yêu cầu kiểm từng component tại cutoff, không gán parity sàn. |
| CL2108 | F18 | Phần bù rủi ro trong stress công bố. Kiểm đổi tương quan hai mã với đối chứng “IOC giảm rủi ro còn treo”. Yêu cầu kiểm từng component tại cutoff, không gán parity sàn. |
| CL2109 | F18 | Phần bù rủi ro trong stress công bố. Kiểm thêm haircut một ví với đối chứng “pending chưa khớp”. Yêu cầu kiểm từng component tại cutoff, không gán parity sàn. |
| CL2110 | F18 | Phần bù rủi ro trong stress công bố. Kiểm thêm haircut một ví với đối chứng “partial vừa khớp”. Yêu cầu kiểm từng component tại cutoff, không gán parity sàn. |
| CL2111 | F18 | Phần bù rủi ro trong stress công bố. Kiểm thêm haircut một ví với đối chứng “hedge đã đóng một bên”. Yêu cầu kiểm từng component tại cutoff, không gán parity sàn. |
| CL2112 | F18 | Phần bù rủi ro trong stress công bố. Kiểm thêm haircut một ví với đối chứng “phí vừa tạo khoản vay”. Yêu cầu kiểm từng component tại cutoff, không gán parity sàn. |
| CL2113 | F18 | Phần bù rủi ro trong stress công bố. Kiểm thêm haircut một ví với đối chứng “IOC giảm rủi ro còn treo”. Yêu cầu kiểm từng component tại cutoff, không gán parity sàn. |
| CL2114 | F18 | Phần bù rủi ro trong stress công bố. Kiểm thiếu tỷ giá collateral với đối chứng “pending chưa khớp”. Yêu cầu kiểm từng component tại cutoff, không gán parity sàn. |
| CL2115 | F18 | Phần bù rủi ro trong stress công bố. Kiểm thiếu tỷ giá collateral với đối chứng “partial vừa khớp”. Yêu cầu kiểm từng component tại cutoff, không gán parity sàn. |
| CL2116 | F18 | Phần bù rủi ro trong stress công bố. Kiểm thiếu tỷ giá collateral với đối chứng “hedge đã đóng một bên”. Yêu cầu kiểm từng component tại cutoff, không gán parity sàn. |
| CL2117 | F18 | Phần bù rủi ro trong stress công bố. Kiểm thiếu tỷ giá collateral với đối chứng “phí vừa tạo khoản vay”. Yêu cầu kiểm từng component tại cutoff, không gán parity sàn. |
| CL2118 | F18 | Phần bù rủi ro trong stress công bố. Kiểm thiếu tỷ giá collateral với đối chứng “IOC giảm rủi ro còn treo”. Yêu cầu kiểm từng component tại cutoff, không gán parity sàn. |
| CL2119 | F18 | Phần bù rủi ro trong stress công bố. Kiểm mark hai chân trái chiều với đối chứng “pending chưa khớp”. Yêu cầu kiểm từng component tại cutoff, không gán parity sàn. |
| CL2120 | F18 | Phần bù rủi ro trong stress công bố. Kiểm mark hai chân trái chiều với đối chứng “partial vừa khớp”. Yêu cầu kiểm từng component tại cutoff, không gán parity sàn. |
| CL2121 | F18 | Phần bù rủi ro trong stress công bố. Kiểm mark hai chân trái chiều với đối chứng “hedge đã đóng một bên”. Yêu cầu kiểm từng component tại cutoff, không gán parity sàn. |
| CL2122 | F18 | Phần bù rủi ro trong stress công bố. Kiểm mark hai chân trái chiều với đối chứng “phí vừa tạo khoản vay”. Yêu cầu kiểm từng component tại cutoff, không gán parity sàn. |
| CL2123 | F18 | Phần bù rủi ro trong stress công bố. Kiểm mark hai chân trái chiều với đối chứng “IOC giảm rủi ro còn treo”. Yêu cầu kiểm từng component tại cutoff, không gán parity sàn. |
| CL2124 | F18 | Phần bù rủi ro trong stress công bố. Kiểm giảm khả năng offset với đối chứng “pending chưa khớp”. Yêu cầu kiểm từng component tại cutoff, không gán parity sàn. |
| CL2125 | F18 | Phần bù rủi ro trong stress công bố. Kiểm giảm khả năng offset với đối chứng “partial vừa khớp”. Yêu cầu kiểm từng component tại cutoff, không gán parity sàn. |
| CL2126 | F18 | Phần bù rủi ro trong stress công bố. Kiểm giảm khả năng offset với đối chứng “hedge đã đóng một bên”. Yêu cầu kiểm từng component tại cutoff, không gán parity sàn. |
| CL2127 | F18 | Phần bù rủi ro trong stress công bố. Kiểm giảm khả năng offset với đối chứng “phí vừa tạo khoản vay”. Yêu cầu kiểm từng component tại cutoff, không gán parity sàn. |
| CL2128 | F18 | Phần bù rủi ro trong stress công bố. Kiểm giảm khả năng offset với đối chứng “IOC giảm rủi ro còn treo”. Yêu cầu kiểm từng component tại cutoff, không gán parity sàn. |
| CL2129 | F16 | Phân bổ giới hạn theo gói nhiều chân. Kiểm basis hai chân với đối chứng “thiếu giá thực thi một chân”. Yêu cầu xác nhận atomic hoặc residual theo hợp đồng, cấm dùng carry để fill. |
| CL2130 | F16 | Phân bổ giới hạn theo gói nhiều chân. Kiểm basis hai chân với đối chứng “min notional chân sau vừa hụt”. Yêu cầu xác nhận atomic hoặc residual theo hợp đồng, cấm dùng carry để fill. |
| CL2131 | F16 | Phân bổ giới hạn theo gói nhiều chân. Kiểm basis hai chân với đối chứng “phí ăn output khả dụng”. Yêu cầu xác nhận atomic hoặc residual theo hợp đồng, cấm dùng carry để fill. |
| CL2132 | F16 | Phân bổ giới hạn theo gói nhiều chân. Kiểm basis hai chân với đối chứng “không còn depth sau tranh chấp”. Yêu cầu xác nhận atomic hoặc residual theo hợp đồng, cấm dùng carry để fill. |
| CL2133 | F16 | Phân bổ giới hạn theo gói nhiều chân. Kiểm basis hai chân với đối chứng “đổi thứ tự input giữ ưu tiên”. Yêu cầu xác nhận atomic hoặc residual theo hợp đồng, cấm dùng carry để fill. |
| CL2134 | F16 | Phân bổ giới hạn theo gói nhiều chân. Kiểm calendar khác đáo hạn với đối chứng “thiếu giá thực thi một chân”. Yêu cầu xác nhận atomic hoặc residual theo hợp đồng, cấm dùng carry để fill. |
| CL2135 | F16 | Phân bổ giới hạn theo gói nhiều chân. Kiểm calendar khác đáo hạn với đối chứng “min notional chân sau vừa hụt”. Yêu cầu xác nhận atomic hoặc residual theo hợp đồng, cấm dùng carry để fill. |
| CL2136 | F16 | Phân bổ giới hạn theo gói nhiều chân. Kiểm calendar khác đáo hạn với đối chứng “phí ăn output khả dụng”. Yêu cầu xác nhận atomic hoặc residual theo hợp đồng, cấm dùng carry để fill. |
| CL2137 | F16 | Phân bổ giới hạn theo gói nhiều chân. Kiểm calendar khác đáo hạn với đối chứng “không còn depth sau tranh chấp”. Yêu cầu xác nhận atomic hoặc residual theo hợp đồng, cấm dùng carry để fill. |
| CL2138 | F16 | Phân bổ giới hạn theo gói nhiều chân. Kiểm calendar khác đáo hạn với đối chứng “đổi thứ tự input giữ ưu tiên”. Yêu cầu xác nhận atomic hoặc residual theo hợp đồng, cấm dùng carry để fill. |
| CL2139 | F16 | Phân bổ giới hạn theo gói nhiều chân. Kiểm triangle ba chân với đối chứng “thiếu giá thực thi một chân”. Yêu cầu xác nhận atomic hoặc residual theo hợp đồng, cấm dùng carry để fill. |
| CL2140 | F16 | Phân bổ giới hạn theo gói nhiều chân. Kiểm triangle ba chân với đối chứng “min notional chân sau vừa hụt”. Yêu cầu xác nhận atomic hoặc residual theo hợp đồng, cấm dùng carry để fill. |
| CL2141 | F16 | Phân bổ giới hạn theo gói nhiều chân. Kiểm triangle ba chân với đối chứng “phí ăn output khả dụng”. Yêu cầu xác nhận atomic hoặc residual theo hợp đồng, cấm dùng carry để fill. |
| CL2142 | F16 | Phân bổ giới hạn theo gói nhiều chân. Kiểm triangle ba chân với đối chứng “không còn depth sau tranh chấp”. Yêu cầu xác nhận atomic hoặc residual theo hợp đồng, cấm dùng carry để fill. |
| CL2143 | F16 | Phân bổ giới hạn theo gói nhiều chân. Kiểm triangle ba chân với đối chứng “đổi thứ tự input giữ ưu tiên”. Yêu cầu xác nhận atomic hoặc residual theo hợp đồng, cấm dùng carry để fill. |
| CL2144 | F16 | Phân bổ giới hạn theo gói nhiều chân. Kiểm index gồm mã ít thanh khoản với đối chứng “thiếu giá thực thi một chân”. Yêu cầu xác nhận atomic hoặc residual theo hợp đồng, cấm dùng carry để fill. |
| CL2145 | F16 | Phân bổ giới hạn theo gói nhiều chân. Kiểm index gồm mã ít thanh khoản với đối chứng “min notional chân sau vừa hụt”. Yêu cầu xác nhận atomic hoặc residual theo hợp đồng, cấm dùng carry để fill. |
| CL2146 | F16 | Phân bổ giới hạn theo gói nhiều chân. Kiểm index gồm mã ít thanh khoản với đối chứng “phí ăn output khả dụng”. Yêu cầu xác nhận atomic hoặc residual theo hợp đồng, cấm dùng carry để fill. |
| CL2147 | F16 | Phân bổ giới hạn theo gói nhiều chân. Kiểm index gồm mã ít thanh khoản với đối chứng “không còn depth sau tranh chấp”. Yêu cầu xác nhận atomic hoặc residual theo hợp đồng, cấm dùng carry để fill. |
| CL2148 | F16 | Phân bổ giới hạn theo gói nhiều chân. Kiểm index gồm mã ít thanh khoản với đối chứng “đổi thứ tự input giữ ưu tiên”. Yêu cầu xác nhận atomic hoặc residual theo hợp đồng, cấm dùng carry để fill. |
| CL2149 | F16 | Phân bổ giới hạn theo gói nhiều chân. Kiểm stat-arb multiplier khác nhau với đối chứng “thiếu giá thực thi một chân”. Yêu cầu xác nhận atomic hoặc residual theo hợp đồng, cấm dùng carry để fill. |
| CL2150 | F16 | Phân bổ giới hạn theo gói nhiều chân. Kiểm stat-arb multiplier khác nhau với đối chứng “min notional chân sau vừa hụt”. Yêu cầu xác nhận atomic hoặc residual theo hợp đồng, cấm dùng carry để fill. |
| CL2151 | F16 | Phân bổ giới hạn theo gói nhiều chân. Kiểm stat-arb multiplier khác nhau với đối chứng “phí ăn output khả dụng”. Yêu cầu xác nhận atomic hoặc residual theo hợp đồng, cấm dùng carry để fill. |
| CL2152 | F16 | Phân bổ giới hạn theo gói nhiều chân. Kiểm stat-arb multiplier khác nhau với đối chứng “không còn depth sau tranh chấp”. Yêu cầu xác nhận atomic hoặc residual theo hợp đồng, cấm dùng carry để fill. |
| CL2153 | F16 | Phân bổ giới hạn theo gói nhiều chân. Kiểm stat-arb multiplier khác nhau với đối chứng “đổi thứ tự input giữ ưu tiên”. Yêu cầu xác nhận atomic hoặc residual theo hợp đồng, cấm dùng carry để fill. |
| CL2154 | F19 | Đổi chủ journal sau khi trả nợ. Kiểm vay để trả phí với đối chứng “event gốc đã ở trang đầu”. Yêu cầu đối chiếu principal, lãi và quyền sửa từng root. |
| CL2155 | F19 | Đổi chủ journal sau khi trả nợ. Kiểm vay để trả phí với đối chứng “nguồn chỉ còn trong history”. Yêu cầu đối chiếu principal, lãi và quyền sửa từng root. |
| CL2156 | F19 | Đổi chủ journal sau khi trả nợ. Kiểm vay để trả phí với đối chứng “checkpoint sau khi xóa nợ”. Yêu cầu đối chiếu principal, lãi và quyền sửa từng root. |
| CL2157 | F19 | Đổi chủ journal sau khi trả nợ. Kiểm vay để trả phí với đối chứng “chuyển ví trước khi nhập”. Yêu cầu đối chiếu principal, lãi và quyền sửa từng root. |
| CL2158 | F19 | Đổi chủ journal sau khi trả nợ. Kiểm vay để trả phí với đối chứng “correction nhận sau đổi chủ”. Yêu cầu đối chiếu principal, lãi và quyền sửa từng root. |
| CL2159 | F19 | Đổi chủ journal sau khi trả nợ. Kiểm vay do lỗ đã chốt với đối chứng “event gốc đã ở trang đầu”. Yêu cầu đối chiếu principal, lãi và quyền sửa từng root. |
| CL2160 | F19 | Đổi chủ journal sau khi trả nợ. Kiểm vay do lỗ đã chốt với đối chứng “nguồn chỉ còn trong history”. Yêu cầu đối chiếu principal, lãi và quyền sửa từng root. |
| CL2161 | F19 | Đổi chủ journal sau khi trả nợ. Kiểm vay do lỗ đã chốt với đối chứng “checkpoint sau khi xóa nợ”. Yêu cầu đối chiếu principal, lãi và quyền sửa từng root. |
| CL2162 | F19 | Đổi chủ journal sau khi trả nợ. Kiểm vay do lỗ đã chốt với đối chứng “chuyển ví trước khi nhập”. Yêu cầu đối chiếu principal, lãi và quyền sửa từng root. |
| CL2163 | F19 | Đổi chủ journal sau khi trả nợ. Kiểm vay do lỗ đã chốt với đối chứng “correction nhận sau đổi chủ”. Yêu cầu đối chiếu principal, lãi và quyền sửa từng root. |
| CL2164 | F19 | Đổi chủ journal sau khi trả nợ. Kiểm trả từng phần với đối chứng “event gốc đã ở trang đầu”. Yêu cầu đối chiếu principal, lãi và quyền sửa từng root. |
| CL2165 | F19 | Đổi chủ journal sau khi trả nợ. Kiểm trả từng phần với đối chứng “nguồn chỉ còn trong history”. Yêu cầu đối chiếu principal, lãi và quyền sửa từng root. |
| CL2166 | F19 | Đổi chủ journal sau khi trả nợ. Kiểm trả từng phần với đối chứng “checkpoint sau khi xóa nợ”. Yêu cầu đối chiếu principal, lãi và quyền sửa từng root. |
| CL2167 | F19 | Đổi chủ journal sau khi trả nợ. Kiểm trả từng phần với đối chứng “chuyển ví trước khi nhập”. Yêu cầu đối chiếu principal, lãi và quyền sửa từng root. |
| CL2168 | F19 | Đổi chủ journal sau khi trả nợ. Kiểm trả từng phần với đối chứng “correction nhận sau đổi chủ”. Yêu cầu đối chiếu principal, lãi và quyền sửa từng root. |
| CL2169 | F19 | Đổi chủ journal sau khi trả nợ. Kiểm forced repayment với đối chứng “event gốc đã ở trang đầu”. Yêu cầu đối chiếu principal, lãi và quyền sửa từng root. |
| CL2170 | F19 | Đổi chủ journal sau khi trả nợ. Kiểm forced repayment với đối chứng “nguồn chỉ còn trong history”. Yêu cầu đối chiếu principal, lãi và quyền sửa từng root. |
| CL2171 | F19 | Đổi chủ journal sau khi trả nợ. Kiểm forced repayment với đối chứng “checkpoint sau khi xóa nợ”. Yêu cầu đối chiếu principal, lãi và quyền sửa từng root. |
| CL2172 | F19 | Đổi chủ journal sau khi trả nợ. Kiểm forced repayment với đối chứng “chuyển ví trước khi nhập”. Yêu cầu đối chiếu principal, lãi và quyền sửa từng root. |
| CL2173 | F19 | Đổi chủ journal sau khi trả nợ. Kiểm forced repayment với đối chứng “correction nhận sau đổi chủ”. Yêu cầu đối chiếu principal, lãi và quyền sửa từng root. |
| CL2174 | F19 | Đổi chủ journal sau khi trả nợ. Kiểm đảo một khoản lãi với đối chứng “event gốc đã ở trang đầu”. Yêu cầu đối chiếu principal, lãi và quyền sửa từng root. |
| CL2175 | F19 | Đổi chủ journal sau khi trả nợ. Kiểm đảo một khoản lãi với đối chứng “nguồn chỉ còn trong history”. Yêu cầu đối chiếu principal, lãi và quyền sửa từng root. |
| CL2176 | F19 | Đổi chủ journal sau khi trả nợ. Kiểm đảo một khoản lãi với đối chứng “checkpoint sau khi xóa nợ”. Yêu cầu đối chiếu principal, lãi và quyền sửa từng root. |
| CL2177 | F19 | Đổi chủ journal sau khi trả nợ. Kiểm đảo một khoản lãi với đối chứng “chuyển ví trước khi nhập”. Yêu cầu đối chiếu principal, lãi và quyền sửa từng root. |
| CL2178 | F19 | Đổi chủ journal sau khi trả nợ. Kiểm đảo một khoản lãi với đối chứng “correction nhận sau đổi chủ”. Yêu cầu đối chiếu principal, lãi và quyền sửa từng root. |
| CL2179 | F13 | Win rate khi thay đơn vị giao dịch. Kiểm nhiều entry một exit với đối chứng “PnL gross dương net âm”. Yêu cầu ghi numerator, denominator, tie và đơn vị đếm, so archive. |
| CL2180 | F13 | Win rate khi thay đơn vị giao dịch. Kiểm nhiều entry một exit với đối chứng “net đúng zero”. Yêu cầu ghi numerator, denominator, tie và đơn vị đếm, so archive. |
| CL2181 | F13 | Win rate khi thay đơn vị giao dịch. Kiểm nhiều entry một exit với đối chứng “net dương một đơn vị”. Yêu cầu ghi numerator, denominator, tie và đơn vị đếm, so archive. |
| CL2182 | F13 | Win rate khi thay đơn vị giao dịch. Kiểm nhiều entry một exit với đối chứng “net âm một đơn vị”. Yêu cầu ghi numerator, denominator, tie và đơn vị đếm, so archive. |
| CL2183 | F13 | Win rate khi thay đơn vị giao dịch. Kiểm nhiều entry một exit với đối chứng “đổi dấu do correction hợp lệ”. Yêu cầu ghi numerator, denominator, tie và đơn vị đếm, so archive. |
| CL2184 | F13 | Win rate khi thay đơn vị giao dịch. Kiểm một entry ba lần thoát với đối chứng “PnL gross dương net âm”. Yêu cầu ghi numerator, denominator, tie và đơn vị đếm, so archive. |
| CL2185 | F13 | Win rate khi thay đơn vị giao dịch. Kiểm một entry ba lần thoát với đối chứng “net đúng zero”. Yêu cầu ghi numerator, denominator, tie và đơn vị đếm, so archive. |
| CL2186 | F13 | Win rate khi thay đơn vị giao dịch. Kiểm một entry ba lần thoát với đối chứng “net dương một đơn vị”. Yêu cầu ghi numerator, denominator, tie và đơn vị đếm, so archive. |
| CL2187 | F13 | Win rate khi thay đơn vị giao dịch. Kiểm một entry ba lần thoát với đối chứng “net âm một đơn vị”. Yêu cầu ghi numerator, denominator, tie và đơn vị đếm, so archive. |
| CL2188 | F13 | Win rate khi thay đơn vị giao dịch. Kiểm một entry ba lần thoát với đối chứng “đổi dấu do correction hợp lệ”. Yêu cầu ghi numerator, denominator, tie và đơn vị đếm, so archive. |
| CL2189 | F13 | Win rate khi thay đơn vị giao dịch. Kiểm đảo chiều bằng hai report với đối chứng “PnL gross dương net âm”. Yêu cầu ghi numerator, denominator, tie và đơn vị đếm, so archive. |
| CL2190 | F13 | Win rate khi thay đơn vị giao dịch. Kiểm đảo chiều bằng hai report với đối chứng “net đúng zero”. Yêu cầu ghi numerator, denominator, tie và đơn vị đếm, so archive. |
| CL2191 | F13 | Win rate khi thay đơn vị giao dịch. Kiểm đảo chiều bằng hai report với đối chứng “net dương một đơn vị”. Yêu cầu ghi numerator, denominator, tie và đơn vị đếm, so archive. |
| CL2192 | F13 | Win rate khi thay đơn vị giao dịch. Kiểm đảo chiều bằng hai report với đối chứng “net âm một đơn vị”. Yêu cầu ghi numerator, denominator, tie và đơn vị đếm, so archive. |
| CL2193 | F13 | Win rate khi thay đơn vị giao dịch. Kiểm đảo chiều bằng hai report với đối chứng “đổi dấu do correction hợp lệ”. Yêu cầu ghi numerator, denominator, tie và đơn vị đếm, so archive. |
| CL2194 | F13 | Win rate khi thay đơn vị giao dịch. Kiểm đóng ngay tại entry với đối chứng “PnL gross dương net âm”. Yêu cầu ghi numerator, denominator, tie và đơn vị đếm, so archive. |
| CL2195 | F13 | Win rate khi thay đơn vị giao dịch. Kiểm đóng ngay tại entry với đối chứng “net đúng zero”. Yêu cầu ghi numerator, denominator, tie và đơn vị đếm, so archive. |
| CL2196 | F13 | Win rate khi thay đơn vị giao dịch. Kiểm đóng ngay tại entry với đối chứng “net dương một đơn vị”. Yêu cầu ghi numerator, denominator, tie và đơn vị đếm, so archive. |
| CL2197 | F13 | Win rate khi thay đơn vị giao dịch. Kiểm đóng ngay tại entry với đối chứng “net âm một đơn vị”. Yêu cầu ghi numerator, denominator, tie và đơn vị đếm, so archive. |
| CL2198 | F13 | Win rate khi thay đơn vị giao dịch. Kiểm đóng ngay tại entry với đối chứng “đổi dấu do correction hợp lệ”. Yêu cầu ghi numerator, denominator, tie và đơn vị đếm, so archive. |
| CL2199 | F13 | Win rate khi thay đơn vị giao dịch. Kiểm liquidation bắt buộc với đối chứng “PnL gross dương net âm”. Yêu cầu ghi numerator, denominator, tie và đơn vị đếm, so archive. |
| CL2200 | F13 | Win rate khi thay đơn vị giao dịch. Kiểm liquidation bắt buộc với đối chứng “net đúng zero”. Yêu cầu ghi numerator, denominator, tie và đơn vị đếm, so archive. |
| CL2201 | F13 | Win rate khi thay đơn vị giao dịch. Kiểm liquidation bắt buộc với đối chứng “net dương một đơn vị”. Yêu cầu ghi numerator, denominator, tie và đơn vị đếm, so archive. |
| CL2202 | F13 | Win rate khi thay đơn vị giao dịch. Kiểm liquidation bắt buộc với đối chứng “net âm một đơn vị”. Yêu cầu ghi numerator, denominator, tie và đơn vị đếm, so archive. |
| CL2203 | F13 | Win rate khi thay đơn vị giao dịch. Kiểm liquidation bắt buộc với đối chứng “đổi dấu do correction hợp lệ”. Yêu cầu ghi numerator, denominator, tie và đơn vị đếm, so archive. |
