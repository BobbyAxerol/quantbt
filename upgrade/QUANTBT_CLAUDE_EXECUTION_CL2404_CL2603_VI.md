# CL2404–2603 · Kiểm chéo, biến đổi dữ liệu và dựng lại ledger

Bobby giao tiếp các vòng kiểm định ngày 23/12/2026 UTC. Đọc AGENTS.md,
[kế hoạch](implement.md#cl1604-cl2603), [guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#cl1604-cl2603),
[handoff](QUANTBT_CLAUDE_EXECUTION_HANDOFF_VI.md),
[phiếu trước](QUANTBT_CLAUDE_EXECUTION_CL2204_CL2403_VI.md),
[quy trình niêm](QUANTBT_CLAUDE_EXECUTION_CL564_CL603_VI.md)
và [cleanup](../docs/BUILD_TEST_CLEANUP.md).

## Bàn giao và phạm vi

Giữ tám nhóm soạn cùng một người đọc chéo và tính tay, tính chung với
các vòng đang chạy. Giữ trần chung của phiếu trước.
Mỗi nhóm chốt dải đang giữ rồi nhận một dải bên dưới, không phải đợi
nhóm khác. Một ID một người giữ. Ghi ACK theo SHA256 và START dưới flock
trong CHANNEL theo REVIEW_OWNER. Nếu chuyển ID, ghi trước khi chạy.
Nhắc khi cả hàng còn 100, 30 và 5 ID. Bàn giao từng ID và đối chứng nhỏ nhất ngay
khi có. Chốt FINAL_CL2404_CL2603_VI.md và WAITING khi xong nếu chưa có phiếu mới.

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

## Chạy liên tục qua đêm · Phiếu 5/5

[Điều phối CL1604–2603](implement.md#cl1604-cl2603). Ghi ACK hash một
lần cho từng phiếu hoặc cả bộ. Nhóm giữ dải thứ k đi tiếp dải thứ k ở
phiếu sau khi đã bàn giao dải mình, kể cả khi nhóm khác chưa xong.
Mỗi dải 25 ID, đọc chéo theo 4 ID và cả ID cuối. Không mở thêm nhóm,
slot hay worker cho phiếu mới. Giữ tổng ngân sách như trên cho cả năm
phiếu cùng lúc. Nếu nhóm hết việc, nhận dải chưa có người giữ qua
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

| Dải | Owner kiểm | Phạm vi |
|---|---|---|
| CL2404–2428 | F17 | Đối chứng alpha đuổi giá trên đường cố định |
| CL2429–2453 | F17 | BAR1M bất biến khi thay độ phân giải |
| CL2454–2478 | F15 | Dựng lại ledger qua chuỗi nhiều alpha |
| CL2479–2503 | F10 | Kiểm sai số tích lũy của phí và lãi |
| CL2504–2528 | F18 | Đối chứng sát bankruptcy |
| CL2529–2553 | F16 | Tài sản sau chuỗi lệnh hỗn hợp |
| CL2554–2578 | F19 | Đối chứng sai dữ liệu khi nhập lịch sử |
| CL2579–2603 | F20 | Khả năng truy nguyên qua nhiều lớp đọc |

| ID | Nhóm | Tình huống và đối chứng |
|---|---|---|
| CL2404 | F17 | Đối chứng alpha đuổi giá trên đường cố định. Kiểm lệnh đầu bị bỏ lỡ với đối chứng “chèn tick không xuyên limit”. Yêu cầu lập tape tay với cutoff, cấm dùng giá hoặc NAV tương lai. |
| CL2405 | F17 | Đối chứng alpha đuổi giá trên đường cố định. Kiểm lệnh đầu bị bỏ lỡ với đối chứng “dời tín hiệu qua Open một ns”. Yêu cầu lập tape tay với cutoff, cấm dùng giá hoặc NAV tương lai. |
| CL2406 | F17 | Đối chứng alpha đuổi giá trên đường cố định. Kiểm lệnh đầu bị bỏ lỡ với đối chứng “lặp ACK của revision trước”. Yêu cầu lập tape tay với cutoff, cấm dùng giá hoặc NAV tương lai. |
| CL2407 | F17 | Đối chứng alpha đuổi giá trên đường cố định. Kiểm lệnh đầu bị bỏ lỡ với đối chứng “giảm volume sau quyết định”. Yêu cầu lập tape tay với cutoff, cấm dùng giá hoặc NAV tương lai. |
| CL2408 | F17 | Đối chứng alpha đuổi giá trên đường cố định. Kiểm lệnh đầu bị bỏ lỡ với đối chứng “đổi hướng long thành short”. Yêu cầu lập tape tay với cutoff, cấm dùng giá hoặc NAV tương lai. |
| CL2409 | F17 | Đối chứng alpha đuổi giá trên đường cố định. Kiểm entry rồi sửa giá liên tục với đối chứng “chèn tick không xuyên limit”. Yêu cầu lập tape tay với cutoff, cấm dùng giá hoặc NAV tương lai. |
| CL2410 | F17 | Đối chứng alpha đuổi giá trên đường cố định. Kiểm entry rồi sửa giá liên tục với đối chứng “dời tín hiệu qua Open một ns”. Yêu cầu lập tape tay với cutoff, cấm dùng giá hoặc NAV tương lai. |
| CL2411 | F17 | Đối chứng alpha đuổi giá trên đường cố định. Kiểm entry rồi sửa giá liên tục với đối chứng “lặp ACK của revision trước”. Yêu cầu lập tape tay với cutoff, cấm dùng giá hoặc NAV tương lai. |
| CL2412 | F17 | Đối chứng alpha đuổi giá trên đường cố định. Kiểm entry rồi sửa giá liên tục với đối chứng “giảm volume sau quyết định”. Yêu cầu lập tape tay với cutoff, cấm dùng giá hoặc NAV tương lai. |
| CL2413 | F17 | Đối chứng alpha đuổi giá trên đường cố định. Kiểm entry rồi sửa giá liên tục với đối chứng “đổi hướng long thành short”. Yêu cầu lập tape tay với cutoff, cấm dùng giá hoặc NAV tương lai. |
| CL2414 | F17 | Đối chứng alpha đuổi giá trên đường cố định. Kiểm đuổi đến sát trần với đối chứng “chèn tick không xuyên limit”. Yêu cầu lập tape tay với cutoff, cấm dùng giá hoặc NAV tương lai. |
| CL2415 | F17 | Đối chứng alpha đuổi giá trên đường cố định. Kiểm đuổi đến sát trần với đối chứng “dời tín hiệu qua Open một ns”. Yêu cầu lập tape tay với cutoff, cấm dùng giá hoặc NAV tương lai. |
| CL2416 | F17 | Đối chứng alpha đuổi giá trên đường cố định. Kiểm đuổi đến sát trần với đối chứng “lặp ACK của revision trước”. Yêu cầu lập tape tay với cutoff, cấm dùng giá hoặc NAV tương lai. |
| CL2417 | F17 | Đối chứng alpha đuổi giá trên đường cố định. Kiểm đuổi đến sát trần với đối chứng “giảm volume sau quyết định”. Yêu cầu lập tape tay với cutoff, cấm dùng giá hoặc NAV tương lai. |
| CL2418 | F17 | Đối chứng alpha đuổi giá trên đường cố định. Kiểm đuổi đến sát trần với đối chứng “đổi hướng long thành short”. Yêu cầu lập tape tay với cutoff, cấm dùng giá hoặc NAV tương lai. |
| CL2419 | F17 | Đối chứng alpha đuổi giá trên đường cố định. Kiểm giảm dần bước lưới với đối chứng “chèn tick không xuyên limit”. Yêu cầu lập tape tay với cutoff, cấm dùng giá hoặc NAV tương lai. |
| CL2420 | F17 | Đối chứng alpha đuổi giá trên đường cố định. Kiểm giảm dần bước lưới với đối chứng “dời tín hiệu qua Open một ns”. Yêu cầu lập tape tay với cutoff, cấm dùng giá hoặc NAV tương lai. |
| CL2421 | F17 | Đối chứng alpha đuổi giá trên đường cố định. Kiểm giảm dần bước lưới với đối chứng “lặp ACK của revision trước”. Yêu cầu lập tape tay với cutoff, cấm dùng giá hoặc NAV tương lai. |
| CL2422 | F17 | Đối chứng alpha đuổi giá trên đường cố định. Kiểm giảm dần bước lưới với đối chứng “giảm volume sau quyết định”. Yêu cầu lập tape tay với cutoff, cấm dùng giá hoặc NAV tương lai. |
| CL2423 | F17 | Đối chứng alpha đuổi giá trên đường cố định. Kiểm giảm dần bước lưới với đối chứng “đổi hướng long thành short”. Yêu cầu lập tape tay với cutoff, cấm dùng giá hoặc NAV tương lai. |
| CL2424 | F17 | Đối chứng alpha đuổi giá trên đường cố định. Kiểm dừng đuổi khi giá quay lại với đối chứng “chèn tick không xuyên limit”. Yêu cầu lập tape tay với cutoff, cấm dùng giá hoặc NAV tương lai. |
| CL2425 | F17 | Đối chứng alpha đuổi giá trên đường cố định. Kiểm dừng đuổi khi giá quay lại với đối chứng “dời tín hiệu qua Open một ns”. Yêu cầu lập tape tay với cutoff, cấm dùng giá hoặc NAV tương lai. |
| CL2426 | F17 | Đối chứng alpha đuổi giá trên đường cố định. Kiểm dừng đuổi khi giá quay lại với đối chứng “lặp ACK của revision trước”. Yêu cầu lập tape tay với cutoff, cấm dùng giá hoặc NAV tương lai. |
| CL2427 | F17 | Đối chứng alpha đuổi giá trên đường cố định. Kiểm dừng đuổi khi giá quay lại với đối chứng “giảm volume sau quyết định”. Yêu cầu lập tape tay với cutoff, cấm dùng giá hoặc NAV tương lai. |
| CL2428 | F17 | Đối chứng alpha đuổi giá trên đường cố định. Kiểm dừng đuổi khi giá quay lại với đối chứng “đổi hướng long thành short”. Yêu cầu lập tape tay với cutoff, cấm dùng giá hoặc NAV tương lai. |
| CL2429 | F17 | BAR1M bất biến khi thay độ phân giải. Kiểm OCO cả hai mức chạm với đối chứng “gộp hai bar đơn điệu”. Yêu cầu chỉ yêu cầu tương đương khi đủ cùng thứ tự quan sát và quyền thực thi. |
| CL2430 | F17 | BAR1M bất biến khi thay độ phân giải. Kiểm OCO cả hai mức chạm với đối chứng “tách bar ở trigger”. Yêu cầu chỉ yêu cầu tương đương khi đủ cùng thứ tự quan sát và quyền thực thi. |
| CL2431 | F17 | BAR1M bất biến khi thay độ phân giải. Kiểm OCO cả hai mức chạm với đối chứng “tách đúng tại fill”. Yêu cầu chỉ yêu cầu tương đương khi đủ cùng thứ tự quan sát và quyền thực thi. |
| CL2432 | F17 | BAR1M bất biến khi thay độ phân giải. Kiểm OCO cả hai mức chạm với đối chứng “đường khác cùng OHLC”. Yêu cầu chỉ yêu cầu tương đương khi đủ cùng thứ tự quan sát và quyền thực thi. |
| CL2433 | F17 | BAR1M bất biến khi thay độ phân giải. Kiểm OCO cả hai mức chạm với đối chứng “đường khác nhưng cùng tiền tố khớp”. Yêu cầu chỉ yêu cầu tương đương khi đủ cùng thứ tự quan sát và quyền thực thi. |
| CL2434 | F17 | BAR1M bất biến khi thay độ phân giải. Kiểm trailing dịch hai nấc với đối chứng “gộp hai bar đơn điệu”. Yêu cầu chỉ yêu cầu tương đương khi đủ cùng thứ tự quan sát và quyền thực thi. |
| CL2435 | F17 | BAR1M bất biến khi thay độ phân giải. Kiểm trailing dịch hai nấc với đối chứng “tách bar ở trigger”. Yêu cầu chỉ yêu cầu tương đương khi đủ cùng thứ tự quan sát và quyền thực thi. |
| CL2436 | F17 | BAR1M bất biến khi thay độ phân giải. Kiểm trailing dịch hai nấc với đối chứng “tách đúng tại fill”. Yêu cầu chỉ yêu cầu tương đương khi đủ cùng thứ tự quan sát và quyền thực thi. |
| CL2437 | F17 | BAR1M bất biến khi thay độ phân giải. Kiểm trailing dịch hai nấc với đối chứng “đường khác cùng OHLC”. Yêu cầu chỉ yêu cầu tương đương khi đủ cùng thứ tự quan sát và quyền thực thi. |
| CL2438 | F17 | BAR1M bất biến khi thay độ phân giải. Kiểm trailing dịch hai nấc với đối chứng “đường khác nhưng cùng tiền tố khớp”. Yêu cầu chỉ yêu cầu tương đương khi đủ cùng thứ tự quan sát và quyền thực thi. |
| CL2439 | F17 | BAR1M bất biến khi thay độ phân giải. Kiểm entry và stop cùng phút với đối chứng “gộp hai bar đơn điệu”. Yêu cầu chỉ yêu cầu tương đương khi đủ cùng thứ tự quan sát và quyền thực thi. |
| CL2440 | F17 | BAR1M bất biến khi thay độ phân giải. Kiểm entry và stop cùng phút với đối chứng “tách bar ở trigger”. Yêu cầu chỉ yêu cầu tương đương khi đủ cùng thứ tự quan sát và quyền thực thi. |
| CL2441 | F17 | BAR1M bất biến khi thay độ phân giải. Kiểm entry và stop cùng phút với đối chứng “tách đúng tại fill”. Yêu cầu chỉ yêu cầu tương đương khi đủ cùng thứ tự quan sát và quyền thực thi. |
| CL2442 | F17 | BAR1M bất biến khi thay độ phân giải. Kiểm entry và stop cùng phút với đối chứng “đường khác cùng OHLC”. Yêu cầu chỉ yêu cầu tương đương khi đủ cùng thứ tự quan sát và quyền thực thi. |
| CL2443 | F17 | BAR1M bất biến khi thay độ phân giải. Kiểm entry và stop cùng phút với đối chứng “đường khác nhưng cùng tiền tố khớp”. Yêu cầu chỉ yêu cầu tương đương khi đủ cùng thứ tự quan sát và quyền thực thi. |
| CL2444 | F17 | BAR1M bất biến khi thay độ phân giải. Kiểm TP rồi tái nhập với đối chứng “gộp hai bar đơn điệu”. Yêu cầu chỉ yêu cầu tương đương khi đủ cùng thứ tự quan sát và quyền thực thi. |
| CL2445 | F17 | BAR1M bất biến khi thay độ phân giải. Kiểm TP rồi tái nhập với đối chứng “tách bar ở trigger”. Yêu cầu chỉ yêu cầu tương đương khi đủ cùng thứ tự quan sát và quyền thực thi. |
| CL2446 | F17 | BAR1M bất biến khi thay độ phân giải. Kiểm TP rồi tái nhập với đối chứng “tách đúng tại fill”. Yêu cầu chỉ yêu cầu tương đương khi đủ cùng thứ tự quan sát và quyền thực thi. |
| CL2447 | F17 | BAR1M bất biến khi thay độ phân giải. Kiểm TP rồi tái nhập với đối chứng “đường khác cùng OHLC”. Yêu cầu chỉ yêu cầu tương đương khi đủ cùng thứ tự quan sát và quyền thực thi. |
| CL2448 | F17 | BAR1M bất biến khi thay độ phân giải. Kiểm TP rồi tái nhập với đối chứng “đường khác nhưng cùng tiền tố khớp”. Yêu cầu chỉ yêu cầu tương đương khi đủ cùng thứ tự quan sát và quyền thực thi. |
| CL2449 | F17 | BAR1M bất biến khi thay độ phân giải. Kiểm liquidation sau lệnh thoát với đối chứng “gộp hai bar đơn điệu”. Yêu cầu chỉ yêu cầu tương đương khi đủ cùng thứ tự quan sát và quyền thực thi. |
| CL2450 | F17 | BAR1M bất biến khi thay độ phân giải. Kiểm liquidation sau lệnh thoát với đối chứng “tách bar ở trigger”. Yêu cầu chỉ yêu cầu tương đương khi đủ cùng thứ tự quan sát và quyền thực thi. |
| CL2451 | F17 | BAR1M bất biến khi thay độ phân giải. Kiểm liquidation sau lệnh thoát với đối chứng “tách đúng tại fill”. Yêu cầu chỉ yêu cầu tương đương khi đủ cùng thứ tự quan sát và quyền thực thi. |
| CL2452 | F17 | BAR1M bất biến khi thay độ phân giải. Kiểm liquidation sau lệnh thoát với đối chứng “đường khác cùng OHLC”. Yêu cầu chỉ yêu cầu tương đương khi đủ cùng thứ tự quan sát và quyền thực thi. |
| CL2453 | F17 | BAR1M bất biến khi thay độ phân giải. Kiểm liquidation sau lệnh thoát với đối chứng “đường khác nhưng cùng tiền tố khớp”. Yêu cầu chỉ yêu cầu tương đương khi đủ cùng thứ tự quan sát và quyền thực thi. |
| CL2454 | F15 | Dựng lại ledger qua chuỗi nhiều alpha. Kiểm A bán B mua luân phiên với đối chứng “đảo tên alpha”. Yêu cầu báo event đầu lệch oracle theo quy tắc phí và ưu tiên thật. |
| CL2455 | F15 | Dựng lại ledger qua chuỗi nhiều alpha. Kiểm A bán B mua luân phiên với đối chứng “chia một lệnh thành ba lệnh”. Yêu cầu báo event đầu lệch oracle theo quy tắc phí và ưu tiên thật. |
| CL2456 | F15 | Dựng lại ledger qua chuỗi nhiều alpha. Kiểm A bán B mua luân phiên với đối chứng “đổi chỗ hai event độc lập”. Yêu cầu báo event đầu lệch oracle theo quy tắc phí và ưu tiên thật. |
| CL2457 | F15 | Dựng lại ledger qua chuỗi nhiều alpha. Kiểm A bán B mua luân phiên với đối chứng “ngắt đúng giữa hai posting”. Yêu cầu báo event đầu lệch oracle theo quy tắc phí và ưu tiên thật. |
| CL2458 | F15 | Dựng lại ledger qua chuỗi nhiều alpha. Kiểm A bán B mua luân phiên với đối chứng “thêm lệnh luôn bị từ chối”. Yêu cầu báo event đầu lệch oracle theo quy tắc phí và ưu tiên thật. |
| CL2459 | F15 | Dựng lại ledger qua chuỗi nhiều alpha. Kiểm A giữ dài B thoát ngắn với đối chứng “đảo tên alpha”. Yêu cầu báo event đầu lệch oracle theo quy tắc phí và ưu tiên thật. |
| CL2460 | F15 | Dựng lại ledger qua chuỗi nhiều alpha. Kiểm A giữ dài B thoát ngắn với đối chứng “chia một lệnh thành ba lệnh”. Yêu cầu báo event đầu lệch oracle theo quy tắc phí và ưu tiên thật. |
| CL2461 | F15 | Dựng lại ledger qua chuỗi nhiều alpha. Kiểm A giữ dài B thoát ngắn với đối chứng “đổi chỗ hai event độc lập”. Yêu cầu báo event đầu lệch oracle theo quy tắc phí và ưu tiên thật. |
| CL2462 | F15 | Dựng lại ledger qua chuỗi nhiều alpha. Kiểm A giữ dài B thoát ngắn với đối chứng “ngắt đúng giữa hai posting”. Yêu cầu báo event đầu lệch oracle theo quy tắc phí và ưu tiên thật. |
| CL2463 | F15 | Dựng lại ledger qua chuỗi nhiều alpha. Kiểm A giữ dài B thoát ngắn với đối chứng “thêm lệnh luôn bị từ chối”. Yêu cầu báo event đầu lệch oracle theo quy tắc phí và ưu tiên thật. |
| CL2464 | F15 | Dựng lại ledger qua chuỗi nhiều alpha. Kiểm ba chủ chia partial với đối chứng “đảo tên alpha”. Yêu cầu báo event đầu lệch oracle theo quy tắc phí và ưu tiên thật. |
| CL2465 | F15 | Dựng lại ledger qua chuỗi nhiều alpha. Kiểm ba chủ chia partial với đối chứng “chia một lệnh thành ba lệnh”. Yêu cầu báo event đầu lệch oracle theo quy tắc phí và ưu tiên thật. |
| CL2466 | F15 | Dựng lại ledger qua chuỗi nhiều alpha. Kiểm ba chủ chia partial với đối chứng “đổi chỗ hai event độc lập”. Yêu cầu báo event đầu lệch oracle theo quy tắc phí và ưu tiên thật. |
| CL2467 | F15 | Dựng lại ledger qua chuỗi nhiều alpha. Kiểm ba chủ chia partial với đối chứng “ngắt đúng giữa hai posting”. Yêu cầu báo event đầu lệch oracle theo quy tắc phí và ưu tiên thật. |
| CL2468 | F15 | Dựng lại ledger qua chuỗi nhiều alpha. Kiểm ba chủ chia partial với đối chứng “thêm lệnh luôn bị từ chối”. Yêu cầu báo event đầu lệch oracle theo quy tắc phí và ưu tiên thật. |
| CL2469 | F15 | Dựng lại ledger qua chuỗi nhiều alpha. Kiểm hai mã chung settlement với đối chứng “đảo tên alpha”. Yêu cầu báo event đầu lệch oracle theo quy tắc phí và ưu tiên thật. |
| CL2470 | F15 | Dựng lại ledger qua chuỗi nhiều alpha. Kiểm hai mã chung settlement với đối chứng “chia một lệnh thành ba lệnh”. Yêu cầu báo event đầu lệch oracle theo quy tắc phí và ưu tiên thật. |
| CL2471 | F15 | Dựng lại ledger qua chuỗi nhiều alpha. Kiểm hai mã chung settlement với đối chứng “đổi chỗ hai event độc lập”. Yêu cầu báo event đầu lệch oracle theo quy tắc phí và ưu tiên thật. |
| CL2472 | F15 | Dựng lại ledger qua chuỗi nhiều alpha. Kiểm hai mã chung settlement với đối chứng “ngắt đúng giữa hai posting”. Yêu cầu báo event đầu lệch oracle theo quy tắc phí và ưu tiên thật. |
| CL2473 | F15 | Dựng lại ledger qua chuỗi nhiều alpha. Kiểm hai mã chung settlement với đối chứng “thêm lệnh luôn bị từ chối”. Yêu cầu báo event đầu lệch oracle theo quy tắc phí và ưu tiên thật. |
| CL2474 | F15 | Dựng lại ledger qua chuỗi nhiều alpha. Kiểm đổi chủ sau funding với đối chứng “đảo tên alpha”. Yêu cầu báo event đầu lệch oracle theo quy tắc phí và ưu tiên thật. |
| CL2475 | F15 | Dựng lại ledger qua chuỗi nhiều alpha. Kiểm đổi chủ sau funding với đối chứng “chia một lệnh thành ba lệnh”. Yêu cầu báo event đầu lệch oracle theo quy tắc phí và ưu tiên thật. |
| CL2476 | F15 | Dựng lại ledger qua chuỗi nhiều alpha. Kiểm đổi chủ sau funding với đối chứng “đổi chỗ hai event độc lập”. Yêu cầu báo event đầu lệch oracle theo quy tắc phí và ưu tiên thật. |
| CL2477 | F15 | Dựng lại ledger qua chuỗi nhiều alpha. Kiểm đổi chủ sau funding với đối chứng “ngắt đúng giữa hai posting”. Yêu cầu báo event đầu lệch oracle theo quy tắc phí và ưu tiên thật. |
| CL2478 | F15 | Dựng lại ledger qua chuỗi nhiều alpha. Kiểm đổi chủ sau funding với đối chứng “thêm lệnh luôn bị từ chối”. Yêu cầu báo event đầu lệch oracle theo quy tắc phí và ưu tiên thật. |
| CL2479 | F10 | Kiểm sai số tích lũy của phí và lãi. Kiểm chuỗi phí nhỏ cùng dấu với đối chứng “giữ dư lượng tử qua restore”. Yêu cầu tính Decimal từng bước và nêu quyết định kinh tế đầu tiên bị đổi. |
| CL2480 | F10 | Kiểm sai số tích lũy của phí và lãi. Kiểm chuỗi phí nhỏ cùng dấu với đối chứng “chia đoạn ở thời điểm tính lãi”. Yêu cầu tính Decimal từng bước và nêu quyết định kinh tế đầu tiên bị đổi. |
| CL2481 | F10 | Kiểm sai số tích lũy của phí và lãi. Kiểm chuỗi phí nhỏ cùng dấu với đối chứng “tiền ban đầu gần biên binary64”. Yêu cầu tính Decimal từng bước và nêu quyết định kinh tế đầu tiên bị đổi. |
| CL2482 | F10 | Kiểm sai số tích lũy của phí và lãi. Kiểm chuỗi phí nhỏ cùng dấu với đối chứng “đảo thứ tự đoạn độc lập”. Yêu cầu tính Decimal từng bước và nêu quyết định kinh tế đầu tiên bị đổi. |
| CL2483 | F10 | Kiểm sai số tích lũy của phí và lãi. Kiểm chuỗi phí nhỏ cùng dấu với đối chứng “so một giao dịch tổng theo điểm làm tròn”. Yêu cầu tính Decimal từng bước và nêu quyết định kinh tế đầu tiên bị đổi. |
| CL2484 | F10 | Kiểm sai số tích lũy của phí và lãi. Kiểm rebate xen phí với đối chứng “giữ dư lượng tử qua restore”. Yêu cầu tính Decimal từng bước và nêu quyết định kinh tế đầu tiên bị đổi. |
| CL2485 | F10 | Kiểm sai số tích lũy của phí và lãi. Kiểm rebate xen phí với đối chứng “chia đoạn ở thời điểm tính lãi”. Yêu cầu tính Decimal từng bước và nêu quyết định kinh tế đầu tiên bị đổi. |
| CL2486 | F10 | Kiểm sai số tích lũy của phí và lãi. Kiểm rebate xen phí với đối chứng “tiền ban đầu gần biên binary64”. Yêu cầu tính Decimal từng bước và nêu quyết định kinh tế đầu tiên bị đổi. |
| CL2487 | F10 | Kiểm sai số tích lũy của phí và lãi. Kiểm rebate xen phí với đối chứng “đảo thứ tự đoạn độc lập”. Yêu cầu tính Decimal từng bước và nêu quyết định kinh tế đầu tiên bị đổi. |
| CL2488 | F10 | Kiểm sai số tích lũy của phí và lãi. Kiểm rebate xen phí với đối chứng “so một giao dịch tổng theo điểm làm tròn”. Yêu cầu tính Decimal từng bước và nêu quyết định kinh tế đầu tiên bị đổi. |
| CL2489 | F10 | Kiểm sai số tích lũy của phí và lãi. Kiểm vay trả đổi ngày với đối chứng “giữ dư lượng tử qua restore”. Yêu cầu tính Decimal từng bước và nêu quyết định kinh tế đầu tiên bị đổi. |
| CL2490 | F10 | Kiểm sai số tích lũy của phí và lãi. Kiểm vay trả đổi ngày với đối chứng “chia đoạn ở thời điểm tính lãi”. Yêu cầu tính Decimal từng bước và nêu quyết định kinh tế đầu tiên bị đổi. |
| CL2491 | F10 | Kiểm sai số tích lũy của phí và lãi. Kiểm vay trả đổi ngày với đối chứng “tiền ban đầu gần biên binary64”. Yêu cầu tính Decimal từng bước và nêu quyết định kinh tế đầu tiên bị đổi. |
| CL2492 | F10 | Kiểm sai số tích lũy của phí và lãi. Kiểm vay trả đổi ngày với đối chứng “đảo thứ tự đoạn độc lập”. Yêu cầu tính Decimal từng bước và nêu quyết định kinh tế đầu tiên bị đổi. |
| CL2493 | F10 | Kiểm sai số tích lũy của phí và lãi. Kiểm vay trả đổi ngày với đối chứng “so một giao dịch tổng theo điểm làm tròn”. Yêu cầu tính Decimal từng bước và nêu quyết định kinh tế đầu tiên bị đổi. |
| CL2494 | F10 | Kiểm sai số tích lũy của phí và lãi. Kiểm phí theo bậc volume với đối chứng “giữ dư lượng tử qua restore”. Yêu cầu tính Decimal từng bước và nêu quyết định kinh tế đầu tiên bị đổi. |
| CL2495 | F10 | Kiểm sai số tích lũy của phí và lãi. Kiểm phí theo bậc volume với đối chứng “chia đoạn ở thời điểm tính lãi”. Yêu cầu tính Decimal từng bước và nêu quyết định kinh tế đầu tiên bị đổi. |
| CL2496 | F10 | Kiểm sai số tích lũy của phí và lãi. Kiểm phí theo bậc volume với đối chứng “tiền ban đầu gần biên binary64”. Yêu cầu tính Decimal từng bước và nêu quyết định kinh tế đầu tiên bị đổi. |
| CL2497 | F10 | Kiểm sai số tích lũy của phí và lãi. Kiểm phí theo bậc volume với đối chứng “đảo thứ tự đoạn độc lập”. Yêu cầu tính Decimal từng bước và nêu quyết định kinh tế đầu tiên bị đổi. |
| CL2498 | F10 | Kiểm sai số tích lũy của phí và lãi. Kiểm phí theo bậc volume với đối chứng “so một giao dịch tổng theo điểm làm tròn”. Yêu cầu tính Decimal từng bước và nêu quyết định kinh tế đầu tiên bị đổi. |
| CL2499 | F10 | Kiểm sai số tích lũy của phí và lãi. Kiểm đảo nhiều lần cùng giá với đối chứng “giữ dư lượng tử qua restore”. Yêu cầu tính Decimal từng bước và nêu quyết định kinh tế đầu tiên bị đổi. |
| CL2500 | F10 | Kiểm sai số tích lũy của phí và lãi. Kiểm đảo nhiều lần cùng giá với đối chứng “chia đoạn ở thời điểm tính lãi”. Yêu cầu tính Decimal từng bước và nêu quyết định kinh tế đầu tiên bị đổi. |
| CL2501 | F10 | Kiểm sai số tích lũy của phí và lãi. Kiểm đảo nhiều lần cùng giá với đối chứng “tiền ban đầu gần biên binary64”. Yêu cầu tính Decimal từng bước và nêu quyết định kinh tế đầu tiên bị đổi. |
| CL2502 | F10 | Kiểm sai số tích lũy của phí và lãi. Kiểm đảo nhiều lần cùng giá với đối chứng “đảo thứ tự đoạn độc lập”. Yêu cầu tính Decimal từng bước và nêu quyết định kinh tế đầu tiên bị đổi. |
| CL2503 | F10 | Kiểm sai số tích lũy của phí và lãi. Kiểm đảo nhiều lần cùng giá với đối chứng “so một giao dịch tổng theo điểm làm tròn”. Yêu cầu tính Decimal từng bước và nêu quyết định kinh tế đầu tiên bị đổi. |
| CL2504 | F18 | Đối chứng sát bankruptcy. Kiểm equity đúng MM với đối chứng “giảm vốn một đơn vị”. Yêu cầu đối chiếu cash, NAV báo cáo, deficit và quyền giảm từng route. |
| CL2505 | F18 | Đối chứng sát bankruptcy. Kiểm equity đúng MM với đối chứng “tăng vốn một đơn vị”. Yêu cầu đối chiếu cash, NAV báo cáo, deficit và quyền giảm từng route. |
| CL2506 | F18 | Đối chứng sát bankruptcy. Kiểm equity đúng MM với đối chứng “đóng tay ngay trước breach”. Yêu cầu đối chiếu cash, NAV báo cáo, deficit và quyền giảm từng route. |
| CL2507 | F18 | Đối chứng sát bankruptcy. Kiểm equity đúng MM với đối chứng “thêm fill sau terminal”. Yêu cầu đối chiếu cash, NAV báo cáo, deficit và quyền giảm từng route. |
| CL2508 | F18 | Đối chứng sát bankruptcy. Kiểm equity đúng MM với đối chứng “khôi phục khi còn deficit”. Yêu cầu đối chiếu cash, NAV báo cáo, deficit và quyền giảm từng route. |
| CL2509 | F18 | Đối chứng sát bankruptcy. Kiểm âm khi MMR bằng zero với đối chứng “giảm vốn một đơn vị”. Yêu cầu đối chiếu cash, NAV báo cáo, deficit và quyền giảm từng route. |
| CL2510 | F18 | Đối chứng sát bankruptcy. Kiểm âm khi MMR bằng zero với đối chứng “tăng vốn một đơn vị”. Yêu cầu đối chiếu cash, NAV báo cáo, deficit và quyền giảm từng route. |
| CL2511 | F18 | Đối chứng sát bankruptcy. Kiểm âm khi MMR bằng zero với đối chứng “đóng tay ngay trước breach”. Yêu cầu đối chiếu cash, NAV báo cáo, deficit và quyền giảm từng route. |
| CL2512 | F18 | Đối chứng sát bankruptcy. Kiểm âm khi MMR bằng zero với đối chứng “thêm fill sau terminal”. Yêu cầu đối chiếu cash, NAV báo cáo, deficit và quyền giảm từng route. |
| CL2513 | F18 | Đối chứng sát bankruptcy. Kiểm âm khi MMR bằng zero với đối chứng “khôi phục khi còn deficit”. Yêu cầu đối chiếu cash, NAV báo cáo, deficit và quyền giảm từng route. |
| CL2514 | F18 | Đối chứng sát bankruptcy. Kiểm funding vượt collateral với đối chứng “giảm vốn một đơn vị”. Yêu cầu đối chiếu cash, NAV báo cáo, deficit và quyền giảm từng route. |
| CL2515 | F18 | Đối chứng sát bankruptcy. Kiểm funding vượt collateral với đối chứng “tăng vốn một đơn vị”. Yêu cầu đối chiếu cash, NAV báo cáo, deficit và quyền giảm từng route. |
| CL2516 | F18 | Đối chứng sát bankruptcy. Kiểm funding vượt collateral với đối chứng “đóng tay ngay trước breach”. Yêu cầu đối chiếu cash, NAV báo cáo, deficit và quyền giảm từng route. |
| CL2517 | F18 | Đối chứng sát bankruptcy. Kiểm funding vượt collateral với đối chứng “thêm fill sau terminal”. Yêu cầu đối chiếu cash, NAV báo cáo, deficit và quyền giảm từng route. |
| CL2518 | F18 | Đối chứng sát bankruptcy. Kiểm funding vượt collateral với đối chứng “khôi phục khi còn deficit”. Yêu cầu đối chiếu cash, NAV báo cáo, deficit và quyền giảm từng route. |
| CL2519 | F18 | Đối chứng sát bankruptcy. Kiểm phí thanh lý vượt cash với đối chứng “giảm vốn một đơn vị”. Yêu cầu đối chiếu cash, NAV báo cáo, deficit và quyền giảm từng route. |
| CL2520 | F18 | Đối chứng sát bankruptcy. Kiểm phí thanh lý vượt cash với đối chứng “tăng vốn một đơn vị”. Yêu cầu đối chiếu cash, NAV báo cáo, deficit và quyền giảm từng route. |
| CL2521 | F18 | Đối chứng sát bankruptcy. Kiểm phí thanh lý vượt cash với đối chứng “đóng tay ngay trước breach”. Yêu cầu đối chiếu cash, NAV báo cáo, deficit và quyền giảm từng route. |
| CL2522 | F18 | Đối chứng sát bankruptcy. Kiểm phí thanh lý vượt cash với đối chứng “thêm fill sau terminal”. Yêu cầu đối chiếu cash, NAV báo cáo, deficit và quyền giảm từng route. |
| CL2523 | F18 | Đối chứng sát bankruptcy. Kiểm phí thanh lý vượt cash với đối chứng “khôi phục khi còn deficit”. Yêu cầu đối chiếu cash, NAV báo cáo, deficit và quyền giảm từng route. |
| CL2524 | F18 | Đối chứng sát bankruptcy. Kiểm liquidation lấp đúng nợ với đối chứng “giảm vốn một đơn vị”. Yêu cầu đối chiếu cash, NAV báo cáo, deficit và quyền giảm từng route. |
| CL2525 | F18 | Đối chứng sát bankruptcy. Kiểm liquidation lấp đúng nợ với đối chứng “tăng vốn một đơn vị”. Yêu cầu đối chiếu cash, NAV báo cáo, deficit và quyền giảm từng route. |
| CL2526 | F18 | Đối chứng sát bankruptcy. Kiểm liquidation lấp đúng nợ với đối chứng “đóng tay ngay trước breach”. Yêu cầu đối chiếu cash, NAV báo cáo, deficit và quyền giảm từng route. |
| CL2527 | F18 | Đối chứng sát bankruptcy. Kiểm liquidation lấp đúng nợ với đối chứng “thêm fill sau terminal”. Yêu cầu đối chiếu cash, NAV báo cáo, deficit và quyền giảm từng route. |
| CL2528 | F18 | Đối chứng sát bankruptcy. Kiểm liquidation lấp đúng nợ với đối chứng “khôi phục khi còn deficit”. Yêu cầu đối chiếu cash, NAV báo cáo, deficit và quyền giảm từng route. |
| CL2529 | F16 | Tài sản sau chuỗi lệnh hỗn hợp. Kiểm GTC rồi IOC với đối chứng “từ chối lệnh thứ nhất”. Yêu cầu tái dựng depth và reserve bằng bảng độc lập, kiểm lệnh dò cuối. |
| CL2530 | F16 | Tài sản sau chuỗi lệnh hỗn hợp. Kiểm GTC rồi IOC với đối chứng “đảo arrival giữ client clock”. Yêu cầu tái dựng depth và reserve bằng bảng độc lập, kiểm lệnh dò cuối. |
| CL2531 | F16 | Tài sản sau chuỗi lệnh hỗn hợp. Kiểm GTC rồi IOC với đối chứng “chèn depth ngoại sinh giữa hai”. Yêu cầu tái dựng depth và reserve bằng bảng độc lập, kiểm lệnh dò cuối. |
| CL2532 | F16 | Tài sản sau chuỗi lệnh hỗn hợp. Kiểm GTC rồi IOC với đối chứng “giới hạn ngân sách lệnh hai”. Yêu cầu tái dựng depth và reserve bằng bảng độc lập, kiểm lệnh dò cuối. |
| CL2533 | F16 | Tài sản sau chuỗi lệnh hỗn hợp. Kiểm GTC rồi IOC với đối chứng “ngắt giữa hai lần nhận”. Yêu cầu tái dựng depth và reserve bằng bảng độc lập, kiểm lệnh dò cuối. |
| CL2534 | F16 | Tài sản sau chuỗi lệnh hỗn hợp. Kiểm FOK rồi MARKET với đối chứng “từ chối lệnh thứ nhất”. Yêu cầu tái dựng depth và reserve bằng bảng độc lập, kiểm lệnh dò cuối. |
| CL2535 | F16 | Tài sản sau chuỗi lệnh hỗn hợp. Kiểm FOK rồi MARKET với đối chứng “đảo arrival giữ client clock”. Yêu cầu tái dựng depth và reserve bằng bảng độc lập, kiểm lệnh dò cuối. |
| CL2536 | F16 | Tài sản sau chuỗi lệnh hỗn hợp. Kiểm FOK rồi MARKET với đối chứng “chèn depth ngoại sinh giữa hai”. Yêu cầu tái dựng depth và reserve bằng bảng độc lập, kiểm lệnh dò cuối. |
| CL2537 | F16 | Tài sản sau chuỗi lệnh hỗn hợp. Kiểm FOK rồi MARKET với đối chứng “giới hạn ngân sách lệnh hai”. Yêu cầu tái dựng depth và reserve bằng bảng độc lập, kiểm lệnh dò cuối. |
| CL2538 | F16 | Tài sản sau chuỗi lệnh hỗn hợp. Kiểm FOK rồi MARKET với đối chứng “ngắt giữa hai lần nhận”. Yêu cầu tái dựng depth và reserve bằng bảng độc lập, kiểm lệnh dò cuối. |
| CL2539 | F16 | Tài sản sau chuỗi lệnh hỗn hợp. Kiểm post-only rồi replace với đối chứng “từ chối lệnh thứ nhất”. Yêu cầu tái dựng depth và reserve bằng bảng độc lập, kiểm lệnh dò cuối. |
| CL2540 | F16 | Tài sản sau chuỗi lệnh hỗn hợp. Kiểm post-only rồi replace với đối chứng “đảo arrival giữ client clock”. Yêu cầu tái dựng depth và reserve bằng bảng độc lập, kiểm lệnh dò cuối. |
| CL2541 | F16 | Tài sản sau chuỗi lệnh hỗn hợp. Kiểm post-only rồi replace với đối chứng “chèn depth ngoại sinh giữa hai”. Yêu cầu tái dựng depth và reserve bằng bảng độc lập, kiểm lệnh dò cuối. |
| CL2542 | F16 | Tài sản sau chuỗi lệnh hỗn hợp. Kiểm post-only rồi replace với đối chứng “giới hạn ngân sách lệnh hai”. Yêu cầu tái dựng depth và reserve bằng bảng độc lập, kiểm lệnh dò cuối. |
| CL2543 | F16 | Tài sản sau chuỗi lệnh hỗn hợp. Kiểm post-only rồi replace với đối chứng “ngắt giữa hai lần nhận”. Yêu cầu tái dựng depth và reserve bằng bảng độc lập, kiểm lệnh dò cuối. |
| CL2544 | F16 | Tài sản sau chuỗi lệnh hỗn hợp. Kiểm cancel rồi reduce-only với đối chứng “từ chối lệnh thứ nhất”. Yêu cầu tái dựng depth và reserve bằng bảng độc lập, kiểm lệnh dò cuối. |
| CL2545 | F16 | Tài sản sau chuỗi lệnh hỗn hợp. Kiểm cancel rồi reduce-only với đối chứng “đảo arrival giữ client clock”. Yêu cầu tái dựng depth và reserve bằng bảng độc lập, kiểm lệnh dò cuối. |
| CL2546 | F16 | Tài sản sau chuỗi lệnh hỗn hợp. Kiểm cancel rồi reduce-only với đối chứng “chèn depth ngoại sinh giữa hai”. Yêu cầu tái dựng depth và reserve bằng bảng độc lập, kiểm lệnh dò cuối. |
| CL2547 | F16 | Tài sản sau chuỗi lệnh hỗn hợp. Kiểm cancel rồi reduce-only với đối chứng “giới hạn ngân sách lệnh hai”. Yêu cầu tái dựng depth và reserve bằng bảng độc lập, kiểm lệnh dò cuối. |
| CL2548 | F16 | Tài sản sau chuỗi lệnh hỗn hợp. Kiểm cancel rồi reduce-only với đối chứng “ngắt giữa hai lần nhận”. Yêu cầu tái dựng depth và reserve bằng bảng độc lập, kiểm lệnh dò cuối. |
| CL2549 | F16 | Tài sản sau chuỗi lệnh hỗn hợp. Kiểm stop limit rồi GTC cùng giá với đối chứng “từ chối lệnh thứ nhất”. Yêu cầu tái dựng depth và reserve bằng bảng độc lập, kiểm lệnh dò cuối. |
| CL2550 | F16 | Tài sản sau chuỗi lệnh hỗn hợp. Kiểm stop limit rồi GTC cùng giá với đối chứng “đảo arrival giữ client clock”. Yêu cầu tái dựng depth và reserve bằng bảng độc lập, kiểm lệnh dò cuối. |
| CL2551 | F16 | Tài sản sau chuỗi lệnh hỗn hợp. Kiểm stop limit rồi GTC cùng giá với đối chứng “chèn depth ngoại sinh giữa hai”. Yêu cầu tái dựng depth và reserve bằng bảng độc lập, kiểm lệnh dò cuối. |
| CL2552 | F16 | Tài sản sau chuỗi lệnh hỗn hợp. Kiểm stop limit rồi GTC cùng giá với đối chứng “giới hạn ngân sách lệnh hai”. Yêu cầu tái dựng depth và reserve bằng bảng độc lập, kiểm lệnh dò cuối. |
| CL2553 | F16 | Tài sản sau chuỗi lệnh hỗn hợp. Kiểm stop limit rồi GTC cùng giá với đối chứng “ngắt giữa hai lần nhận”. Yêu cầu tái dựng depth và reserve bằng bảng độc lập, kiểm lệnh dò cuối. |
| CL2554 | F19 | Đối chứng sai dữ liệu khi nhập lịch sử. Kiểm tráo side với đối chứng “một fill duy nhất”. Yêu cầu giữ cash cuối làm đối chứng, phát hiện sai lineage theo guard có thật. |
| CL2555 | F19 | Đối chứng sai dữ liệu khi nhập lịch sử. Kiểm tráo side với đối chứng “partial thứ hai”. Yêu cầu giữ cash cuối làm đối chứng, phát hiện sai lineage theo guard có thật. |
| CL2556 | F19 | Đối chứng sai dữ liệu khi nhập lịch sử. Kiểm tráo side với đối chứng “hai lệnh trùng giá”. Yêu cầu giữ cash cuối làm đối chứng, phát hiện sai lineage theo guard có thật. |
| CL2557 | F19 | Đối chứng sai dữ liệu khi nhập lịch sử. Kiểm tráo side với đối chứng “correction sau đóng”. Yêu cầu giữ cash cuối làm đối chứng, phát hiện sai lineage theo guard có thật. |
| CL2558 | F19 | Đối chứng sai dữ liệu khi nhập lịch sử. Kiểm tráo side với đối chứng “đảo chiều xuyên zero”. Yêu cầu giữ cash cuối làm đối chứng, phát hiện sai lineage theo guard có thật. |
| CL2559 | F19 | Đối chứng sai dữ liệu khi nhập lịch sử. Kiểm tráo instrument với đối chứng “một fill duy nhất”. Yêu cầu giữ cash cuối làm đối chứng, phát hiện sai lineage theo guard có thật. |
| CL2560 | F19 | Đối chứng sai dữ liệu khi nhập lịch sử. Kiểm tráo instrument với đối chứng “partial thứ hai”. Yêu cầu giữ cash cuối làm đối chứng, phát hiện sai lineage theo guard có thật. |
| CL2561 | F19 | Đối chứng sai dữ liệu khi nhập lịch sử. Kiểm tráo instrument với đối chứng “hai lệnh trùng giá”. Yêu cầu giữ cash cuối làm đối chứng, phát hiện sai lineage theo guard có thật. |
| CL2562 | F19 | Đối chứng sai dữ liệu khi nhập lịch sử. Kiểm tráo instrument với đối chứng “correction sau đóng”. Yêu cầu giữ cash cuối làm đối chứng, phát hiện sai lineage theo guard có thật. |
| CL2563 | F19 | Đối chứng sai dữ liệu khi nhập lịch sử. Kiểm tráo instrument với đối chứng “đảo chiều xuyên zero”. Yêu cầu giữ cash cuối làm đối chứng, phát hiện sai lineage theo guard có thật. |
| CL2564 | F19 | Đối chứng sai dữ liệu khi nhập lịch sử. Kiểm tráo số tài khoản với đối chứng “một fill duy nhất”. Yêu cầu giữ cash cuối làm đối chứng, phát hiện sai lineage theo guard có thật. |
| CL2565 | F19 | Đối chứng sai dữ liệu khi nhập lịch sử. Kiểm tráo số tài khoản với đối chứng “partial thứ hai”. Yêu cầu giữ cash cuối làm đối chứng, phát hiện sai lineage theo guard có thật. |
| CL2566 | F19 | Đối chứng sai dữ liệu khi nhập lịch sử. Kiểm tráo số tài khoản với đối chứng “hai lệnh trùng giá”. Yêu cầu giữ cash cuối làm đối chứng, phát hiện sai lineage theo guard có thật. |
| CL2567 | F19 | Đối chứng sai dữ liệu khi nhập lịch sử. Kiểm tráo số tài khoản với đối chứng “correction sau đóng”. Yêu cầu giữ cash cuối làm đối chứng, phát hiện sai lineage theo guard có thật. |
| CL2568 | F19 | Đối chứng sai dữ liệu khi nhập lịch sử. Kiểm tráo số tài khoản với đối chứng “đảo chiều xuyên zero”. Yêu cầu giữ cash cuối làm đối chứng, phát hiện sai lineage theo guard có thật. |
| CL2569 | F19 | Đối chứng sai dữ liệu khi nhập lịch sử. Kiểm tráo quan hệ parent với đối chứng “một fill duy nhất”. Yêu cầu giữ cash cuối làm đối chứng, phát hiện sai lineage theo guard có thật. |
| CL2570 | F19 | Đối chứng sai dữ liệu khi nhập lịch sử. Kiểm tráo quan hệ parent với đối chứng “partial thứ hai”. Yêu cầu giữ cash cuối làm đối chứng, phát hiện sai lineage theo guard có thật. |
| CL2571 | F19 | Đối chứng sai dữ liệu khi nhập lịch sử. Kiểm tráo quan hệ parent với đối chứng “hai lệnh trùng giá”. Yêu cầu giữ cash cuối làm đối chứng, phát hiện sai lineage theo guard có thật. |
| CL2572 | F19 | Đối chứng sai dữ liệu khi nhập lịch sử. Kiểm tráo quan hệ parent với đối chứng “correction sau đóng”. Yêu cầu giữ cash cuối làm đối chứng, phát hiện sai lineage theo guard có thật. |
| CL2573 | F19 | Đối chứng sai dữ liệu khi nhập lịch sử. Kiểm tráo quan hệ parent với đối chứng “đảo chiều xuyên zero”. Yêu cầu giữ cash cuối làm đối chứng, phát hiện sai lineage theo guard có thật. |
| CL2574 | F19 | Đối chứng sai dữ liệu khi nhập lịch sử. Kiểm tráo sequence receipt với đối chứng “một fill duy nhất”. Yêu cầu giữ cash cuối làm đối chứng, phát hiện sai lineage theo guard có thật. |
| CL2575 | F19 | Đối chứng sai dữ liệu khi nhập lịch sử. Kiểm tráo sequence receipt với đối chứng “partial thứ hai”. Yêu cầu giữ cash cuối làm đối chứng, phát hiện sai lineage theo guard có thật. |
| CL2576 | F19 | Đối chứng sai dữ liệu khi nhập lịch sử. Kiểm tráo sequence receipt với đối chứng “hai lệnh trùng giá”. Yêu cầu giữ cash cuối làm đối chứng, phát hiện sai lineage theo guard có thật. |
| CL2577 | F19 | Đối chứng sai dữ liệu khi nhập lịch sử. Kiểm tráo sequence receipt với đối chứng “correction sau đóng”. Yêu cầu giữ cash cuối làm đối chứng, phát hiện sai lineage theo guard có thật. |
| CL2578 | F19 | Đối chứng sai dữ liệu khi nhập lịch sử. Kiểm tráo sequence receipt với đối chứng “đảo chiều xuyên zero”. Yêu cầu giữ cash cuối làm đối chứng, phát hiện sai lineage theo guard có thật. |
| CL2579 | F20 | Khả năng truy nguyên qua nhiều lớp đọc. Kiểm fill có source không liên tiếp với đối chứng “đọc trực tiếp sau final”. Yêu cầu so root, link, kết quả đóng và phí với oracle gốc, nêu contract không hỗ trợ. |
| CL2580 | F20 | Khả năng truy nguyên qua nhiều lớp đọc. Kiểm fill có source không liên tiếp với đối chứng “restore terminal không advance”. Yêu cầu so root, link, kết quả đóng và phí với oracle gốc, nêu contract không hỗ trợ. |
| CL2581 | F20 | Khả năng truy nguyên qua nhiều lớp đọc. Kiểm fill có source không liên tiếp với đối chứng “qua FX basis đồng nhất”. Yêu cầu so root, link, kết quả đóng và phí với oracle gốc, nêu contract không hỗ trợ. |
| CL2582 | F20 | Khả năng truy nguyên qua nhiều lớp đọc. Kiểm fill có source không liên tiếp với đối chứng “qua archive có history”. Yêu cầu so root, link, kết quả đóng và phí với oracle gốc, nêu contract không hỗ trợ. |
| CL2583 | F20 | Khả năng truy nguyên qua nhiều lớp đọc. Kiểm fill có source không liên tiếp với đối chứng “đọc song song plan V2 và V6”. Yêu cầu so root, link, kết quả đóng và phí với oracle gốc, nêu contract không hỗ trợ. |
| CL2584 | F20 | Khả năng truy nguyên qua nhiều lớp đọc. Kiểm correction không cùng operation với đối chứng “đọc trực tiếp sau final”. Yêu cầu so root, link, kết quả đóng và phí với oracle gốc, nêu contract không hỗ trợ. |
| CL2585 | F20 | Khả năng truy nguyên qua nhiều lớp đọc. Kiểm correction không cùng operation với đối chứng “restore terminal không advance”. Yêu cầu so root, link, kết quả đóng và phí với oracle gốc, nêu contract không hỗ trợ. |
| CL2586 | F20 | Khả năng truy nguyên qua nhiều lớp đọc. Kiểm correction không cùng operation với đối chứng “qua FX basis đồng nhất”. Yêu cầu so root, link, kết quả đóng và phí với oracle gốc, nêu contract không hỗ trợ. |
| CL2587 | F20 | Khả năng truy nguyên qua nhiều lớp đọc. Kiểm correction không cùng operation với đối chứng “qua archive có history”. Yêu cầu so root, link, kết quả đóng và phí với oracle gốc, nêu contract không hỗ trợ. |
| CL2588 | F20 | Khả năng truy nguyên qua nhiều lớp đọc. Kiểm correction không cùng operation với đối chứng “đọc song song plan V2 và V6”. Yêu cầu so root, link, kết quả đóng và phí với oracle gốc, nêu contract không hỗ trợ. |
| CL2589 | F20 | Khả năng truy nguyên qua nhiều lớp đọc. Kiểm hai partial cùng order với đối chứng “đọc trực tiếp sau final”. Yêu cầu so root, link, kết quả đóng và phí với oracle gốc, nêu contract không hỗ trợ. |
| CL2590 | F20 | Khả năng truy nguyên qua nhiều lớp đọc. Kiểm hai partial cùng order với đối chứng “restore terminal không advance”. Yêu cầu so root, link, kết quả đóng và phí với oracle gốc, nêu contract không hỗ trợ. |
| CL2591 | F20 | Khả năng truy nguyên qua nhiều lớp đọc. Kiểm hai partial cùng order với đối chứng “qua FX basis đồng nhất”. Yêu cầu so root, link, kết quả đóng và phí với oracle gốc, nêu contract không hỗ trợ. |
| CL2592 | F20 | Khả năng truy nguyên qua nhiều lớp đọc. Kiểm hai partial cùng order với đối chứng “qua archive có history”. Yêu cầu so root, link, kết quả đóng và phí với oracle gốc, nêu contract không hỗ trợ. |
| CL2593 | F20 | Khả năng truy nguyên qua nhiều lớp đọc. Kiểm hai partial cùng order với đối chứng “đọc song song plan V2 và V6”. Yêu cầu so root, link, kết quả đóng và phí với oracle gốc, nêu contract không hỗ trợ. |
| CL2594 | F20 | Khả năng truy nguyên qua nhiều lớp đọc. Kiểm phí riêng sau thoát với đối chứng “đọc trực tiếp sau final”. Yêu cầu so root, link, kết quả đóng và phí với oracle gốc, nêu contract không hỗ trợ. |
| CL2595 | F20 | Khả năng truy nguyên qua nhiều lớp đọc. Kiểm phí riêng sau thoát với đối chứng “restore terminal không advance”. Yêu cầu so root, link, kết quả đóng và phí với oracle gốc, nêu contract không hỗ trợ. |
| CL2596 | F20 | Khả năng truy nguyên qua nhiều lớp đọc. Kiểm phí riêng sau thoát với đối chứng “qua FX basis đồng nhất”. Yêu cầu so root, link, kết quả đóng và phí với oracle gốc, nêu contract không hỗ trợ. |
| CL2597 | F20 | Khả năng truy nguyên qua nhiều lớp đọc. Kiểm phí riêng sau thoát với đối chứng “qua archive có history”. Yêu cầu so root, link, kết quả đóng và phí với oracle gốc, nêu contract không hỗ trợ. |
| CL2598 | F20 | Khả năng truy nguyên qua nhiều lớp đọc. Kiểm phí riêng sau thoát với đối chứng “đọc song song plan V2 và V6”. Yêu cầu so root, link, kết quả đóng và phí với oracle gốc, nêu contract không hỗ trợ. |
| CL2599 | F20 | Khả năng truy nguyên qua nhiều lớp đọc. Kiểm funding sau khi flat với đối chứng “đọc trực tiếp sau final”. Yêu cầu so root, link, kết quả đóng và phí với oracle gốc, nêu contract không hỗ trợ. |
| CL2600 | F20 | Khả năng truy nguyên qua nhiều lớp đọc. Kiểm funding sau khi flat với đối chứng “restore terminal không advance”. Yêu cầu so root, link, kết quả đóng và phí với oracle gốc, nêu contract không hỗ trợ. |
| CL2601 | F20 | Khả năng truy nguyên qua nhiều lớp đọc. Kiểm funding sau khi flat với đối chứng “qua FX basis đồng nhất”. Yêu cầu so root, link, kết quả đóng và phí với oracle gốc, nêu contract không hỗ trợ. |
| CL2602 | F20 | Khả năng truy nguyên qua nhiều lớp đọc. Kiểm funding sau khi flat với đối chứng “qua archive có history”. Yêu cầu so root, link, kết quả đóng và phí với oracle gốc, nêu contract không hỗ trợ. |
| CL2603 | F20 | Khả năng truy nguyên qua nhiều lớp đọc. Kiểm funding sau khi flat với đối chứng “đọc song song plan V2 và V6”. Yêu cầu so root, link, kết quả đóng và phí với oracle gốc, nêu contract không hỗ trợ. |
