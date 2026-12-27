# CL3004–3203 · Nguồn dữ liệu và sức mua sau partial

Bobby giao tiếp các vòng kiểm định ngày 23/12/2026 UTC. Đọc AGENTS.md,
[kế hoạch](implement.md#cl2604-cl3603), [guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#cl2604-cl3603),
[handoff](QUANTBT_CLAUDE_EXECUTION_HANDOFF_VI.md),
[phiếu trước](QUANTBT_CLAUDE_EXECUTION_CL2804_CL3003_VI.md),
[quy trình niêm](QUANTBT_CLAUDE_EXECUTION_CL564_CL603_VI.md)
và [cleanup](../docs/BUILD_TEST_CLEANUP.md).

## Bàn giao và phạm vi

Giữ tám nhóm soạn cùng một người đọc chéo và tính tay, tính chung với
các vòng đang chạy. Giữ trần chung của phiếu trước.
Mỗi nhóm chốt dải đang giữ rồi nhận một dải bên dưới, không phải đợi
nhóm khác. Một ID một người giữ. Ghi ACK theo SHA256 và START dưới flock
trong CHANNEL theo REVIEW_OWNER. Nếu chuyển ID, ghi trước khi chạy.
Nhắc khi toàn hàng còn 100, 30 và 5 ID. Bàn giao từng ID và đối chứng nhỏ nhất ngay
khi có. Chốt FINAL_CL3004_CL3203_VI.md và WAITING khi xong nếu chưa có phiếu mới.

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

## Hàng dự phòng tiếp nối · Phiếu 3/5

[Điều phối CL2604–3603](implement.md#cl2604-cl3603). Ghi ACK hash một
lần cho từng phiếu hoặc cả bộ. Nhóm giữ dải thứ k đi tiếp dải thứ k ở
phiếu sau khi đã bàn giao dải mình, kể cả khi nhóm khác chưa xong.
Mỗi dải 25 ID, đọc chéo theo 4 ID và cả ID cuối. Không mở thêm nhóm,
slot hay worker cho phiếu mới. Giữ trần chung cả các phiếu đang chạy. Nếu nhóm hết việc, nhận dải chưa có người giữ qua
CHANNEL, hoặc kiểm lại các ca thiếu bằng chứng. Ghi START trước khi làm.
Tiếp theo [CL3204–3403](QUANTBT_CLAUDE_EXECUTION_CL3204_CL3403_VI.md).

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
| CL3004–3028 | F17 | Giá neo của trailing sau đổi vị thế |
| CL3029–3053 | F17 | Mâu thuẫn giữa bar lớn và phút con |
| CL3054–3078 | F15 | Rebalance không được dùng trước tiền bán |
| CL3079–3103 | F10 | Cạnh tranh tiền giữ khi thay đổi giá vốn |
| CL3104–3128 | F18 | Chênh lệch giữa mark và giá thanh lý |
| CL3129–3153 | F16 | Mất mức giá giữa hai phần của lệnh |
| CL3154–3178 | F19 | Checkpoint khi còn correction có hiệu lực muộn |
| CL3179–3203 | F20 | Lần về lệnh cha trong report lồng nhau |

| ID | Nhóm | Tình huống và đối chứng |
|---|---|---|
| CL3004 | F17 | Giá neo của trailing sau đổi vị thế. Kiểm trường hợp “mở thêm cùng giá”. Đối chứng “giữ nguyên đỉnh cũ rồi quay đầu”. Cần tái dựng cực trị được phép từ lúc có quyền và điểm reset đã công bố. |
| CL3005 | F17 | Giá neo của trailing sau đổi vị thế. Kiểm trường hợp “mở thêm cùng giá”. Đối chứng “đổi anchor bằng amend hợp lệ”. Cần tái dựng cực trị được phép từ lúc có quyền và điểm reset đã công bố. |
| CL3006 | F17 | Giá neo của trailing sau đổi vị thế. Kiểm trường hợp “mở thêm cùng giá”. Đối chứng “chạm mức dừng trước khi đổi lượng”. Cần tái dựng cực trị được phép từ lúc có quyền và điểm reset đã công bố. |
| CL3007 | F17 | Giá neo của trailing sau đổi vị thế. Kiểm trường hợp “mở thêm cùng giá”. Đối chứng “chạm mức dừng sau khi đổi lượng”. Cần tái dựng cực trị được phép từ lúc có quyền và điểm reset đã công bố. |
| CL3008 | F17 | Giá neo của trailing sau đổi vị thế. Kiểm trường hợp “mở thêm cùng giá”. Đối chứng “đổi một tick sát mức kích hoạt”. Cần tái dựng cực trị được phép từ lúc có quyền và điểm reset đã công bố. |
| CL3009 | F17 | Giá neo của trailing sau đổi vị thế. Kiểm trường hợp “mở thêm khác giá”. Đối chứng “giữ nguyên đỉnh cũ rồi quay đầu”. Cần tái dựng cực trị được phép từ lúc có quyền và điểm reset đã công bố. |
| CL3010 | F17 | Giá neo của trailing sau đổi vị thế. Kiểm trường hợp “mở thêm khác giá”. Đối chứng “đổi anchor bằng amend hợp lệ”. Cần tái dựng cực trị được phép từ lúc có quyền và điểm reset đã công bố. |
| CL3011 | F17 | Giá neo của trailing sau đổi vị thế. Kiểm trường hợp “mở thêm khác giá”. Đối chứng “chạm mức dừng trước khi đổi lượng”. Cần tái dựng cực trị được phép từ lúc có quyền và điểm reset đã công bố. |
| CL3012 | F17 | Giá neo của trailing sau đổi vị thế. Kiểm trường hợp “mở thêm khác giá”. Đối chứng “chạm mức dừng sau khi đổi lượng”. Cần tái dựng cực trị được phép từ lúc có quyền và điểm reset đã công bố. |
| CL3013 | F17 | Giá neo của trailing sau đổi vị thế. Kiểm trường hợp “mở thêm khác giá”. Đối chứng “đổi một tick sát mức kích hoạt”. Cần tái dựng cực trị được phép từ lúc có quyền và điểm reset đã công bố. |
| CL3014 | F17 | Giá neo của trailing sau đổi vị thế. Kiểm trường hợp “giảm tay chưa flat”. Đối chứng “giữ nguyên đỉnh cũ rồi quay đầu”. Cần tái dựng cực trị được phép từ lúc có quyền và điểm reset đã công bố. |
| CL3015 | F17 | Giá neo của trailing sau đổi vị thế. Kiểm trường hợp “giảm tay chưa flat”. Đối chứng “đổi anchor bằng amend hợp lệ”. Cần tái dựng cực trị được phép từ lúc có quyền và điểm reset đã công bố. |
| CL3016 | F17 | Giá neo của trailing sau đổi vị thế. Kiểm trường hợp “giảm tay chưa flat”. Đối chứng “chạm mức dừng trước khi đổi lượng”. Cần tái dựng cực trị được phép từ lúc có quyền và điểm reset đã công bố. |
| CL3017 | F17 | Giá neo của trailing sau đổi vị thế. Kiểm trường hợp “giảm tay chưa flat”. Đối chứng “chạm mức dừng sau khi đổi lượng”. Cần tái dựng cực trị được phép từ lúc có quyền và điểm reset đã công bố. |
| CL3018 | F17 | Giá neo của trailing sau đổi vị thế. Kiểm trường hợp “giảm tay chưa flat”. Đối chứng “đổi một tick sát mức kích hoạt”. Cần tái dựng cực trị được phép từ lúc có quyền và điểm reset đã công bố. |
| CL3019 | F17 | Giá neo của trailing sau đổi vị thế. Kiểm trường hợp “về flat rồi mở lại”. Đối chứng “giữ nguyên đỉnh cũ rồi quay đầu”. Cần tái dựng cực trị được phép từ lúc có quyền và điểm reset đã công bố. |
| CL3020 | F17 | Giá neo của trailing sau đổi vị thế. Kiểm trường hợp “về flat rồi mở lại”. Đối chứng “đổi anchor bằng amend hợp lệ”. Cần tái dựng cực trị được phép từ lúc có quyền và điểm reset đã công bố. |
| CL3021 | F17 | Giá neo của trailing sau đổi vị thế. Kiểm trường hợp “về flat rồi mở lại”. Đối chứng “chạm mức dừng trước khi đổi lượng”. Cần tái dựng cực trị được phép từ lúc có quyền và điểm reset đã công bố. |
| CL3022 | F17 | Giá neo của trailing sau đổi vị thế. Kiểm trường hợp “về flat rồi mở lại”. Đối chứng “chạm mức dừng sau khi đổi lượng”. Cần tái dựng cực trị được phép từ lúc có quyền và điểm reset đã công bố. |
| CL3023 | F17 | Giá neo của trailing sau đổi vị thế. Kiểm trường hợp “về flat rồi mở lại”. Đối chứng “đổi một tick sát mức kích hoạt”. Cần tái dựng cực trị được phép từ lúc có quyền và điểm reset đã công bố. |
| CL3024 | F17 | Giá neo của trailing sau đổi vị thế. Kiểm trường hợp “đảo chiều trong một lượt”. Đối chứng “giữ nguyên đỉnh cũ rồi quay đầu”. Cần tái dựng cực trị được phép từ lúc có quyền và điểm reset đã công bố. |
| CL3025 | F17 | Giá neo của trailing sau đổi vị thế. Kiểm trường hợp “đảo chiều trong một lượt”. Đối chứng “đổi anchor bằng amend hợp lệ”. Cần tái dựng cực trị được phép từ lúc có quyền và điểm reset đã công bố. |
| CL3026 | F17 | Giá neo của trailing sau đổi vị thế. Kiểm trường hợp “đảo chiều trong một lượt”. Đối chứng “chạm mức dừng trước khi đổi lượng”. Cần tái dựng cực trị được phép từ lúc có quyền và điểm reset đã công bố. |
| CL3027 | F17 | Giá neo của trailing sau đổi vị thế. Kiểm trường hợp “đảo chiều trong một lượt”. Đối chứng “chạm mức dừng sau khi đổi lượng”. Cần tái dựng cực trị được phép từ lúc có quyền và điểm reset đã công bố. |
| CL3028 | F17 | Giá neo của trailing sau đổi vị thế. Kiểm trường hợp “đảo chiều trong một lượt”. Đối chứng “đổi một tick sát mức kích hoạt”. Cần tái dựng cực trị được phép từ lúc có quyền và điểm reset đã công bố. |
| CL3029 | F17 | Mâu thuẫn giữa bar lớn và phút con. Kiểm trường hợp “phút đầu mở sai một tick”. Đối chứng “giữ toàn bộ phút”. Cần kiểm nguồn được chọn, guard, giới hạn coverage và giá thực thi. |
| CL3030 | F17 | Mâu thuẫn giữa bar lớn và phút con. Kiểm trường hợp “phút đầu mở sai một tick”. Đối chứng “thiếu đúng phút của tín hiệu”. Cần kiểm nguồn được chọn, guard, giới hạn coverage và giá thực thi. |
| CL3031 | F17 | Mâu thuẫn giữa bar lớn và phút con. Kiểm trường hợp “phút đầu mở sai một tick”. Đối chứng “nhân đôi phút chạm có sửa đổi”. Cần kiểm nguồn được chọn, guard, giới hạn coverage và giá thực thi. |
| CL3032 | F17 | Mâu thuẫn giữa bar lớn và phút con. Kiểm trường hợp “phút đầu mở sai một tick”. Đối chứng “đọc cùng dữ liệu qua cache”. Cần kiểm nguồn được chọn, guard, giới hạn coverage và giá thực thi. |
| CL3033 | F17 | Mâu thuẫn giữa bar lớn và phút con. Kiểm trường hợp “phút đầu mở sai một tick”. Đối chứng “chuyển timezone lịch trong prepared”. Cần kiểm nguồn được chọn, guard, giới hạn coverage và giá thực thi. |
| CL3034 | F17 | Mâu thuẫn giữa bar lớn và phút con. Kiểm trường hợp “phút cuối đóng sai một tick”. Đối chứng “giữ toàn bộ phút”. Cần kiểm nguồn được chọn, guard, giới hạn coverage và giá thực thi. |
| CL3035 | F17 | Mâu thuẫn giữa bar lớn và phút con. Kiểm trường hợp “phút cuối đóng sai một tick”. Đối chứng “thiếu đúng phút của tín hiệu”. Cần kiểm nguồn được chọn, guard, giới hạn coverage và giá thực thi. |
| CL3036 | F17 | Mâu thuẫn giữa bar lớn và phút con. Kiểm trường hợp “phút cuối đóng sai một tick”. Đối chứng “nhân đôi phút chạm có sửa đổi”. Cần kiểm nguồn được chọn, guard, giới hạn coverage và giá thực thi. |
| CL3037 | F17 | Mâu thuẫn giữa bar lớn và phút con. Kiểm trường hợp “phút cuối đóng sai một tick”. Đối chứng “đọc cùng dữ liệu qua cache”. Cần kiểm nguồn được chọn, guard, giới hạn coverage và giá thực thi. |
| CL3038 | F17 | Mâu thuẫn giữa bar lớn và phút con. Kiểm trường hợp “phút cuối đóng sai một tick”. Đối chứng “chuyển timezone lịch trong prepared”. Cần kiểm nguồn được chọn, guard, giới hạn coverage và giá thực thi. |
| CL3039 | F17 | Mâu thuẫn giữa bar lớn và phút con. Kiểm trường hợp “high chỉ có ở bar lớn”. Đối chứng “giữ toàn bộ phút”. Cần kiểm nguồn được chọn, guard, giới hạn coverage và giá thực thi. |
| CL3040 | F17 | Mâu thuẫn giữa bar lớn và phút con. Kiểm trường hợp “high chỉ có ở bar lớn”. Đối chứng “thiếu đúng phút của tín hiệu”. Cần kiểm nguồn được chọn, guard, giới hạn coverage và giá thực thi. |
| CL3041 | F17 | Mâu thuẫn giữa bar lớn và phút con. Kiểm trường hợp “high chỉ có ở bar lớn”. Đối chứng “nhân đôi phút chạm có sửa đổi”. Cần kiểm nguồn được chọn, guard, giới hạn coverage và giá thực thi. |
| CL3042 | F17 | Mâu thuẫn giữa bar lớn và phút con. Kiểm trường hợp “high chỉ có ở bar lớn”. Đối chứng “đọc cùng dữ liệu qua cache”. Cần kiểm nguồn được chọn, guard, giới hạn coverage và giá thực thi. |
| CL3043 | F17 | Mâu thuẫn giữa bar lớn và phút con. Kiểm trường hợp “high chỉ có ở bar lớn”. Đối chứng “chuyển timezone lịch trong prepared”. Cần kiểm nguồn được chọn, guard, giới hạn coverage và giá thực thi. |
| CL3044 | F17 | Mâu thuẫn giữa bar lớn và phút con. Kiểm trường hợp “low chỉ có ở bar nhỏ”. Đối chứng “giữ toàn bộ phút”. Cần kiểm nguồn được chọn, guard, giới hạn coverage và giá thực thi. |
| CL3045 | F17 | Mâu thuẫn giữa bar lớn và phút con. Kiểm trường hợp “low chỉ có ở bar nhỏ”. Đối chứng “thiếu đúng phút của tín hiệu”. Cần kiểm nguồn được chọn, guard, giới hạn coverage và giá thực thi. |
| CL3046 | F17 | Mâu thuẫn giữa bar lớn và phút con. Kiểm trường hợp “low chỉ có ở bar nhỏ”. Đối chứng “nhân đôi phút chạm có sửa đổi”. Cần kiểm nguồn được chọn, guard, giới hạn coverage và giá thực thi. |
| CL3047 | F17 | Mâu thuẫn giữa bar lớn và phút con. Kiểm trường hợp “low chỉ có ở bar nhỏ”. Đối chứng “đọc cùng dữ liệu qua cache”. Cần kiểm nguồn được chọn, guard, giới hạn coverage và giá thực thi. |
| CL3048 | F17 | Mâu thuẫn giữa bar lớn và phút con. Kiểm trường hợp “low chỉ có ở bar nhỏ”. Đối chứng “chuyển timezone lịch trong prepared”. Cần kiểm nguồn được chọn, guard, giới hạn coverage và giá thực thi. |
| CL3049 | F17 | Mâu thuẫn giữa bar lớn và phút con. Kiểm trường hợp “lệch tổng volume một lot”. Đối chứng “giữ toàn bộ phút”. Cần kiểm nguồn được chọn, guard, giới hạn coverage và giá thực thi. |
| CL3050 | F17 | Mâu thuẫn giữa bar lớn và phút con. Kiểm trường hợp “lệch tổng volume một lot”. Đối chứng “thiếu đúng phút của tín hiệu”. Cần kiểm nguồn được chọn, guard, giới hạn coverage và giá thực thi. |
| CL3051 | F17 | Mâu thuẫn giữa bar lớn và phút con. Kiểm trường hợp “lệch tổng volume một lot”. Đối chứng “nhân đôi phút chạm có sửa đổi”. Cần kiểm nguồn được chọn, guard, giới hạn coverage và giá thực thi. |
| CL3052 | F17 | Mâu thuẫn giữa bar lớn và phút con. Kiểm trường hợp “lệch tổng volume một lot”. Đối chứng “đọc cùng dữ liệu qua cache”. Cần kiểm nguồn được chọn, guard, giới hạn coverage và giá thực thi. |
| CL3053 | F17 | Mâu thuẫn giữa bar lớn và phút con. Kiểm trường hợp “lệch tổng volume một lot”. Đối chứng “chuyển timezone lịch trong prepared”. Cần kiểm nguồn được chọn, guard, giới hạn coverage và giá thực thi. |
| CL3054 | F15 | Rebalance không được dùng trước tiền bán. Kiểm trường hợp “bán một mã mua hai mã”. Đối chứng “chân bán đến muộn”. Cần tính tài trợ thực tại admission và phần rổ khả thi. |
| CL3055 | F15 | Rebalance không được dùng trước tiền bán. Kiểm trường hợp “bán một mã mua hai mã”. Đối chứng “chân bán partial”. Cần tính tài trợ thực tại admission và phần rổ khả thi. |
| CL3056 | F15 | Rebalance không được dùng trước tiền bán. Kiểm trường hợp “bán một mã mua hai mã”. Đối chứng “chân bán bị từ chối”. Cần tính tài trợ thực tại admission và phần rổ khả thi. |
| CL3057 | F15 | Rebalance không được dùng trước tiền bán. Kiểm trường hợp “bán một mã mua hai mã”. Đối chứng “chân bán tiêu hết tiền bằng phí”. Cần tính tài trợ thực tại admission và phần rổ khả thi. |
| CL3058 | F15 | Rebalance không được dùng trước tiền bán. Kiểm trường hợp “bán một mã mua hai mã”. Đối chứng “chân bán và mua cùng tick khác sequence”. Cần tính tài trợ thực tại admission và phần rổ khả thi. |
| CL3059 | F15 | Rebalance không được dùng trước tiền bán. Kiểm trường hợp “bán hai mã mua một mã”. Đối chứng “chân bán đến muộn”. Cần tính tài trợ thực tại admission và phần rổ khả thi. |
| CL3060 | F15 | Rebalance không được dùng trước tiền bán. Kiểm trường hợp “bán hai mã mua một mã”. Đối chứng “chân bán partial”. Cần tính tài trợ thực tại admission và phần rổ khả thi. |
| CL3061 | F15 | Rebalance không được dùng trước tiền bán. Kiểm trường hợp “bán hai mã mua một mã”. Đối chứng “chân bán bị từ chối”. Cần tính tài trợ thực tại admission và phần rổ khả thi. |
| CL3062 | F15 | Rebalance không được dùng trước tiền bán. Kiểm trường hợp “bán hai mã mua một mã”. Đối chứng “chân bán tiêu hết tiền bằng phí”. Cần tính tài trợ thực tại admission và phần rổ khả thi. |
| CL3063 | F15 | Rebalance không được dùng trước tiền bán. Kiểm trường hợp “bán hai mã mua một mã”. Đối chứng “chân bán và mua cùng tick khác sequence”. Cần tính tài trợ thực tại admission và phần rổ khả thi. |
| CL3064 | F15 | Rebalance không được dùng trước tiền bán. Kiểm trường hợp “đổi rổ gần hết hạn mức”. Đối chứng “chân bán đến muộn”. Cần tính tài trợ thực tại admission và phần rổ khả thi. |
| CL3065 | F15 | Rebalance không được dùng trước tiền bán. Kiểm trường hợp “đổi rổ gần hết hạn mức”. Đối chứng “chân bán partial”. Cần tính tài trợ thực tại admission và phần rổ khả thi. |
| CL3066 | F15 | Rebalance không được dùng trước tiền bán. Kiểm trường hợp “đổi rổ gần hết hạn mức”. Đối chứng “chân bán bị từ chối”. Cần tính tài trợ thực tại admission và phần rổ khả thi. |
| CL3067 | F15 | Rebalance không được dùng trước tiền bán. Kiểm trường hợp “đổi rổ gần hết hạn mức”. Đối chứng “chân bán tiêu hết tiền bằng phí”. Cần tính tài trợ thực tại admission và phần rổ khả thi. |
| CL3068 | F15 | Rebalance không được dùng trước tiền bán. Kiểm trường hợp “đổi rổ gần hết hạn mức”. Đối chứng “chân bán và mua cùng tick khác sequence”. Cần tính tài trợ thực tại admission và phần rổ khả thi. |
| CL3069 | F15 | Rebalance không được dùng trước tiền bán. Kiểm trường hợp “hedge chéo thay một chân”. Đối chứng “chân bán đến muộn”. Cần tính tài trợ thực tại admission và phần rổ khả thi. |
| CL3070 | F15 | Rebalance không được dùng trước tiền bán. Kiểm trường hợp “hedge chéo thay một chân”. Đối chứng “chân bán partial”. Cần tính tài trợ thực tại admission và phần rổ khả thi. |
| CL3071 | F15 | Rebalance không được dùng trước tiền bán. Kiểm trường hợp “hedge chéo thay một chân”. Đối chứng “chân bán bị từ chối”. Cần tính tài trợ thực tại admission và phần rổ khả thi. |
| CL3072 | F15 | Rebalance không được dùng trước tiền bán. Kiểm trường hợp “hedge chéo thay một chân”. Đối chứng “chân bán tiêu hết tiền bằng phí”. Cần tính tài trợ thực tại admission và phần rổ khả thi. |
| CL3073 | F15 | Rebalance không được dùng trước tiền bán. Kiểm trường hợp “hedge chéo thay một chân”. Đối chứng “chân bán và mua cùng tick khác sequence”. Cần tính tài trợ thực tại admission và phần rổ khả thi. |
| CL3074 | F15 | Rebalance không được dùng trước tiền bán. Kiểm trường hợp “đóng khoản lỗ để giảm margin”. Đối chứng “chân bán đến muộn”. Cần tính tài trợ thực tại admission và phần rổ khả thi. |
| CL3075 | F15 | Rebalance không được dùng trước tiền bán. Kiểm trường hợp “đóng khoản lỗ để giảm margin”. Đối chứng “chân bán partial”. Cần tính tài trợ thực tại admission và phần rổ khả thi. |
| CL3076 | F15 | Rebalance không được dùng trước tiền bán. Kiểm trường hợp “đóng khoản lỗ để giảm margin”. Đối chứng “chân bán bị từ chối”. Cần tính tài trợ thực tại admission và phần rổ khả thi. |
| CL3077 | F15 | Rebalance không được dùng trước tiền bán. Kiểm trường hợp “đóng khoản lỗ để giảm margin”. Đối chứng “chân bán tiêu hết tiền bằng phí”. Cần tính tài trợ thực tại admission và phần rổ khả thi. |
| CL3078 | F15 | Rebalance không được dùng trước tiền bán. Kiểm trường hợp “đóng khoản lỗ để giảm margin”. Đối chứng “chân bán và mua cùng tick khác sequence”. Cần tính tài trợ thực tại admission và phần rổ khả thi. |
| CL3079 | F10 | Cạnh tranh tiền giữ khi thay đổi giá vốn. Kiểm trường hợp “một GTC cũ có lời”. Đối chứng “fill mới đổi basis đúng một tick”. Cần đo sức chứa sau ứng viên, không dùng giá vốn của trạng thái trước. |
| CL3080 | F10 | Cạnh tranh tiền giữ khi thay đổi giá vốn. Kiểm trường hợp “một GTC cũ có lời”. Đối chứng “fill mới làm tăng nhu cầu vay”. Cần đo sức chứa sau ứng viên, không dùng giá vốn của trạng thái trước. |
| CL3081 | F10 | Cạnh tranh tiền giữ khi thay đổi giá vốn. Kiểm trường hợp “một GTC cũ có lời”. Đối chứng “fill mới làm giảm nhu cầu vay”. Cần đo sức chứa sau ứng viên, không dùng giá vốn của trạng thái trước. |
| CL3082 | F10 | Cạnh tranh tiền giữ khi thay đổi giá vốn. Kiểm trường hợp “một GTC cũ có lời”. Đối chứng “fill mới bị rollback”. Cần đo sức chứa sau ứng viên, không dùng giá vốn của trạng thái trước. |
| CL3083 | F10 | Cạnh tranh tiền giữ khi thay đổi giá vốn. Kiểm trường hợp “một GTC cũ có lời”. Đối chứng “fill mới chỉ thay phí”. Cần đo sức chứa sau ứng viên, không dùng giá vốn của trạng thái trước. |
| CL3084 | F10 | Cạnh tranh tiền giữ khi thay đổi giá vốn. Kiểm trường hợp “hai GTC giảm cùng phía”. Đối chứng “fill mới đổi basis đúng một tick”. Cần đo sức chứa sau ứng viên, không dùng giá vốn của trạng thái trước. |
| CL3085 | F10 | Cạnh tranh tiền giữ khi thay đổi giá vốn. Kiểm trường hợp “hai GTC giảm cùng phía”. Đối chứng “fill mới làm tăng nhu cầu vay”. Cần đo sức chứa sau ứng viên, không dùng giá vốn của trạng thái trước. |
| CL3086 | F10 | Cạnh tranh tiền giữ khi thay đổi giá vốn. Kiểm trường hợp “hai GTC giảm cùng phía”. Đối chứng “fill mới làm giảm nhu cầu vay”. Cần đo sức chứa sau ứng viên, không dùng giá vốn của trạng thái trước. |
| CL3087 | F10 | Cạnh tranh tiền giữ khi thay đổi giá vốn. Kiểm trường hợp “hai GTC giảm cùng phía”. Đối chứng “fill mới bị rollback”. Cần đo sức chứa sau ứng viên, không dùng giá vốn của trạng thái trước. |
| CL3088 | F10 | Cạnh tranh tiền giữ khi thay đổi giá vốn. Kiểm trường hợp “hai GTC giảm cùng phía”. Đối chứng “fill mới chỉ thay phí”. Cần đo sức chứa sau ứng viên, không dùng giá vốn của trạng thái trước. |
| CL3089 | F10 | Cạnh tranh tiền giữ khi thay đổi giá vốn. Kiểm trường hợp “GTC chờ đảo chiều”. Đối chứng “fill mới đổi basis đúng một tick”. Cần đo sức chứa sau ứng viên, không dùng giá vốn của trạng thái trước. |
| CL3090 | F10 | Cạnh tranh tiền giữ khi thay đổi giá vốn. Kiểm trường hợp “GTC chờ đảo chiều”. Đối chứng “fill mới làm tăng nhu cầu vay”. Cần đo sức chứa sau ứng viên, không dùng giá vốn của trạng thái trước. |
| CL3091 | F10 | Cạnh tranh tiền giữ khi thay đổi giá vốn. Kiểm trường hợp “GTC chờ đảo chiều”. Đối chứng “fill mới làm giảm nhu cầu vay”. Cần đo sức chứa sau ứng viên, không dùng giá vốn của trạng thái trước. |
| CL3092 | F10 | Cạnh tranh tiền giữ khi thay đổi giá vốn. Kiểm trường hợp “GTC chờ đảo chiều”. Đối chứng “fill mới bị rollback”. Cần đo sức chứa sau ứng viên, không dùng giá vốn của trạng thái trước. |
| CL3093 | F10 | Cạnh tranh tiền giữ khi thay đổi giá vốn. Kiểm trường hợp “GTC chờ đảo chiều”. Đối chứng “fill mới chỉ thay phí”. Cần đo sức chứa sau ứng viên, không dùng giá vốn của trạng thái trước. |
| CL3094 | F10 | Cạnh tranh tiền giữ khi thay đổi giá vốn. Kiểm trường hợp “lệnh kích hoạt chưa có reserve”. Đối chứng “fill mới đổi basis đúng một tick”. Cần đo sức chứa sau ứng viên, không dùng giá vốn của trạng thái trước. |
| CL3095 | F10 | Cạnh tranh tiền giữ khi thay đổi giá vốn. Kiểm trường hợp “lệnh kích hoạt chưa có reserve”. Đối chứng “fill mới làm tăng nhu cầu vay”. Cần đo sức chứa sau ứng viên, không dùng giá vốn của trạng thái trước. |
| CL3096 | F10 | Cạnh tranh tiền giữ khi thay đổi giá vốn. Kiểm trường hợp “lệnh kích hoạt chưa có reserve”. Đối chứng “fill mới làm giảm nhu cầu vay”. Cần đo sức chứa sau ứng viên, không dùng giá vốn của trạng thái trước. |
| CL3097 | F10 | Cạnh tranh tiền giữ khi thay đổi giá vốn. Kiểm trường hợp “lệnh kích hoạt chưa có reserve”. Đối chứng “fill mới bị rollback”. Cần đo sức chứa sau ứng viên, không dùng giá vốn của trạng thái trước. |
| CL3098 | F10 | Cạnh tranh tiền giữ khi thay đổi giá vốn. Kiểm trường hợp “lệnh kích hoạt chưa có reserve”. Đối chứng “fill mới chỉ thay phí”. Cần đo sức chứa sau ứng viên, không dùng giá vốn của trạng thái trước. |
| CL3099 | F10 | Cạnh tranh tiền giữ khi thay đổi giá vốn. Kiểm trường hợp “đang chờ ACK thay thế”. Đối chứng “fill mới đổi basis đúng một tick”. Cần đo sức chứa sau ứng viên, không dùng giá vốn của trạng thái trước. |
| CL3100 | F10 | Cạnh tranh tiền giữ khi thay đổi giá vốn. Kiểm trường hợp “đang chờ ACK thay thế”. Đối chứng “fill mới làm tăng nhu cầu vay”. Cần đo sức chứa sau ứng viên, không dùng giá vốn của trạng thái trước. |
| CL3101 | F10 | Cạnh tranh tiền giữ khi thay đổi giá vốn. Kiểm trường hợp “đang chờ ACK thay thế”. Đối chứng “fill mới làm giảm nhu cầu vay”. Cần đo sức chứa sau ứng viên, không dùng giá vốn của trạng thái trước. |
| CL3102 | F10 | Cạnh tranh tiền giữ khi thay đổi giá vốn. Kiểm trường hợp “đang chờ ACK thay thế”. Đối chứng “fill mới bị rollback”. Cần đo sức chứa sau ứng viên, không dùng giá vốn của trạng thái trước. |
| CL3103 | F10 | Cạnh tranh tiền giữ khi thay đổi giá vốn. Kiểm trường hợp “đang chờ ACK thay thế”. Đối chứng “fill mới chỉ thay phí”. Cần đo sức chứa sau ứng viên, không dùng giá vốn của trạng thái trước. |
| CL3104 | F18 | Chênh lệch giữa mark và giá thanh lý. Kiểm trường hợp “gap qua giá phá sản”. Đối chứng “không có thanh khoản khả thi”. Cần giải thích trigger, giá bán thực, lỗ và deficit theo từng bút toán. |
| CL3105 | F18 | Chênh lệch giữa mark và giá thanh lý. Kiểm trường hợp “gap qua giá phá sản”. Đối chứng “depth chỉ đủ một phần”. Cần giải thích trigger, giá bán thực, lỗ và deficit theo từng bút toán. |
| CL3106 | F18 | Chênh lệch giữa mark và giá thanh lý. Kiểm trường hợp “gap qua giá phá sản”. Đối chứng “hạ một bậc maintenance sau lần bán”. Cần giải thích trigger, giá bán thực, lỗ và deficit theo từng bút toán. |
| CL3107 | F18 | Chênh lệch giữa mark và giá thanh lý. Kiểm trường hợp “gap qua giá phá sản”. Đối chứng “thêm chi phí closeout”. Cần giải thích trigger, giá bán thực, lỗ và deficit theo từng bút toán. |
| CL3108 | F18 | Chênh lệch giữa mark và giá thanh lý. Kiểm trường hợp “gap qua giá phá sản”. Đối chứng “thêm mark phục hồi khi đang đợi”. Cần giải thích trigger, giá bán thực, lỗ và deficit theo từng bút toán. |
| CL3109 | F18 | Chênh lệch giữa mark và giá thanh lý. Kiểm trường hợp “mark âm bị cấm”. Đối chứng “không có thanh khoản khả thi”. Cần giải thích trigger, giá bán thực, lỗ và deficit theo từng bút toán. |
| CL3110 | F18 | Chênh lệch giữa mark và giá thanh lý. Kiểm trường hợp “mark âm bị cấm”. Đối chứng “depth chỉ đủ một phần”. Cần giải thích trigger, giá bán thực, lỗ và deficit theo từng bút toán. |
| CL3111 | F18 | Chênh lệch giữa mark và giá thanh lý. Kiểm trường hợp “mark âm bị cấm”. Đối chứng “hạ một bậc maintenance sau lần bán”. Cần giải thích trigger, giá bán thực, lỗ và deficit theo từng bút toán. |
| CL3112 | F18 | Chênh lệch giữa mark và giá thanh lý. Kiểm trường hợp “mark âm bị cấm”. Đối chứng “thêm chi phí closeout”. Cần giải thích trigger, giá bán thực, lỗ và deficit theo từng bút toán. |
| CL3113 | F18 | Chênh lệch giữa mark và giá thanh lý. Kiểm trường hợp “mark âm bị cấm”. Đối chứng “thêm mark phục hồi khi đang đợi”. Cần giải thích trigger, giá bán thực, lỗ và deficit theo từng bút toán. |
| CL3114 | F18 | Chênh lệch giữa mark và giá thanh lý. Kiểm trường hợp “mark sát giá khớp một bước”. Đối chứng “không có thanh khoản khả thi”. Cần giải thích trigger, giá bán thực, lỗ và deficit theo từng bút toán. |
| CL3115 | F18 | Chênh lệch giữa mark và giá thanh lý. Kiểm trường hợp “mark sát giá khớp một bước”. Đối chứng “depth chỉ đủ một phần”. Cần giải thích trigger, giá bán thực, lỗ và deficit theo từng bút toán. |
| CL3116 | F18 | Chênh lệch giữa mark và giá thanh lý. Kiểm trường hợp “mark sát giá khớp một bước”. Đối chứng “hạ một bậc maintenance sau lần bán”. Cần giải thích trigger, giá bán thực, lỗ và deficit theo từng bút toán. |
| CL3117 | F18 | Chênh lệch giữa mark và giá thanh lý. Kiểm trường hợp “mark sát giá khớp một bước”. Đối chứng “thêm chi phí closeout”. Cần giải thích trigger, giá bán thực, lỗ và deficit theo từng bút toán. |
| CL3118 | F18 | Chênh lệch giữa mark và giá thanh lý. Kiểm trường hợp “mark sát giá khớp một bước”. Đối chứng “thêm mark phục hồi khi đang đợi”. Cần giải thích trigger, giá bán thực, lỗ và deficit theo từng bút toán. |
| CL3119 | F18 | Chênh lệch giữa mark và giá thanh lý. Kiểm trường hợp “hai nguồn mark lệch clock”. Đối chứng “không có thanh khoản khả thi”. Cần giải thích trigger, giá bán thực, lỗ và deficit theo từng bút toán. |
| CL3120 | F18 | Chênh lệch giữa mark và giá thanh lý. Kiểm trường hợp “hai nguồn mark lệch clock”. Đối chứng “depth chỉ đủ một phần”. Cần giải thích trigger, giá bán thực, lỗ và deficit theo từng bút toán. |
| CL3121 | F18 | Chênh lệch giữa mark và giá thanh lý. Kiểm trường hợp “hai nguồn mark lệch clock”. Đối chứng “hạ một bậc maintenance sau lần bán”. Cần giải thích trigger, giá bán thực, lỗ và deficit theo từng bút toán. |
| CL3122 | F18 | Chênh lệch giữa mark và giá thanh lý. Kiểm trường hợp “hai nguồn mark lệch clock”. Đối chứng “thêm chi phí closeout”. Cần giải thích trigger, giá bán thực, lỗ và deficit theo từng bút toán. |
| CL3123 | F18 | Chênh lệch giữa mark và giá thanh lý. Kiểm trường hợp “hai nguồn mark lệch clock”. Đối chứng “thêm mark phục hồi khi đang đợi”. Cần giải thích trigger, giá bán thực, lỗ và deficit theo từng bút toán. |
| CL3124 | F18 | Chênh lệch giữa mark và giá thanh lý. Kiểm trường hợp “giá khớp nằm ngoài khoảng mark”. Đối chứng “không có thanh khoản khả thi”. Cần giải thích trigger, giá bán thực, lỗ và deficit theo từng bút toán. |
| CL3125 | F18 | Chênh lệch giữa mark và giá thanh lý. Kiểm trường hợp “giá khớp nằm ngoài khoảng mark”. Đối chứng “depth chỉ đủ một phần”. Cần giải thích trigger, giá bán thực, lỗ và deficit theo từng bút toán. |
| CL3126 | F18 | Chênh lệch giữa mark và giá thanh lý. Kiểm trường hợp “giá khớp nằm ngoài khoảng mark”. Đối chứng “hạ một bậc maintenance sau lần bán”. Cần giải thích trigger, giá bán thực, lỗ và deficit theo từng bút toán. |
| CL3127 | F18 | Chênh lệch giữa mark và giá thanh lý. Kiểm trường hợp “giá khớp nằm ngoài khoảng mark”. Đối chứng “thêm chi phí closeout”. Cần giải thích trigger, giá bán thực, lỗ và deficit theo từng bút toán. |
| CL3128 | F18 | Chênh lệch giữa mark và giá thanh lý. Kiểm trường hợp “giá khớp nằm ngoài khoảng mark”. Đối chứng “thêm mark phục hồi khi đang đợi”. Cần giải thích trigger, giá bán thực, lỗ và deficit theo từng bút toán. |
| CL3129 | F16 | Mất mức giá giữa hai phần của lệnh. Kiểm trường hợp “market sweep”. Đối chứng “hủy phần còn ở best”. Cần xác định thời điểm chụp depth theo hợp đồng, lượng bị khóa và hoàn lại. |
| CL3130 | F16 | Mất mức giá giữa hai phần của lệnh. Kiểm trường hợp “market sweep”. Đối chứng “giảm lượng ở mức kế”. Cần xác định thời điểm chụp depth theo hợp đồng, lượng bị khóa và hoàn lại. |
| CL3131 | F16 | Mất mức giá giữa hai phần của lệnh. Kiểm trường hợp “market sweep”. Đối chứng “thêm thanh khoản cùng ordinal khác mã”. Cần xác định thời điểm chụp depth theo hợp đồng, lượng bị khóa và hoàn lại. |
| CL3132 | F16 | Mất mức giá giữa hai phần của lệnh. Kiểm trường hợp “market sweep”. Đối chứng “thay snapshot bằng generation mới”. Cần xác định thời điểm chụp depth theo hợp đồng, lượng bị khóa và hoàn lại. |
| CL3133 | F16 | Mất mức giá giữa hai phần của lệnh. Kiểm trường hợp “market sweep”. Đối chứng “giữ book đổi giới hạn slippage”. Cần xác định thời điểm chụp depth theo hợp đồng, lượng bị khóa và hoàn lại. |
| CL3134 | F16 | Mất mức giá giữa hai phần của lệnh. Kiểm trường hợp “stop market đã kích hoạt”. Đối chứng “hủy phần còn ở best”. Cần xác định thời điểm chụp depth theo hợp đồng, lượng bị khóa và hoàn lại. |
| CL3135 | F16 | Mất mức giá giữa hai phần của lệnh. Kiểm trường hợp “stop market đã kích hoạt”. Đối chứng “giảm lượng ở mức kế”. Cần xác định thời điểm chụp depth theo hợp đồng, lượng bị khóa và hoàn lại. |
| CL3136 | F16 | Mất mức giá giữa hai phần của lệnh. Kiểm trường hợp “stop market đã kích hoạt”. Đối chứng “thêm thanh khoản cùng ordinal khác mã”. Cần xác định thời điểm chụp depth theo hợp đồng, lượng bị khóa và hoàn lại. |
| CL3137 | F16 | Mất mức giá giữa hai phần của lệnh. Kiểm trường hợp “stop market đã kích hoạt”. Đối chứng “thay snapshot bằng generation mới”. Cần xác định thời điểm chụp depth theo hợp đồng, lượng bị khóa và hoàn lại. |
| CL3138 | F16 | Mất mức giá giữa hai phần của lệnh. Kiểm trường hợp “stop market đã kích hoạt”. Đối chứng “giữ book đổi giới hạn slippage”. Cần xác định thời điểm chụp depth theo hợp đồng, lượng bị khóa và hoàn lại. |
| CL3139 | F16 | Mất mức giá giữa hai phần của lệnh. Kiểm trường hợp “limit marketable”. Đối chứng “hủy phần còn ở best”. Cần xác định thời điểm chụp depth theo hợp đồng, lượng bị khóa và hoàn lại. |
| CL3140 | F16 | Mất mức giá giữa hai phần của lệnh. Kiểm trường hợp “limit marketable”. Đối chứng “giảm lượng ở mức kế”. Cần xác định thời điểm chụp depth theo hợp đồng, lượng bị khóa và hoàn lại. |
| CL3141 | F16 | Mất mức giá giữa hai phần của lệnh. Kiểm trường hợp “limit marketable”. Đối chứng “thêm thanh khoản cùng ordinal khác mã”. Cần xác định thời điểm chụp depth theo hợp đồng, lượng bị khóa và hoàn lại. |
| CL3142 | F16 | Mất mức giá giữa hai phần của lệnh. Kiểm trường hợp “limit marketable”. Đối chứng “thay snapshot bằng generation mới”. Cần xác định thời điểm chụp depth theo hợp đồng, lượng bị khóa và hoàn lại. |
| CL3143 | F16 | Mất mức giá giữa hai phần của lệnh. Kiểm trường hợp “limit marketable”. Đối chứng “giữ book đổi giới hạn slippage”. Cần xác định thời điểm chụp depth theo hợp đồng, lượng bị khóa và hoàn lại. |
| CL3144 | F16 | Mất mức giá giữa hai phần của lệnh. Kiểm trường hợp “IOC giới hạn notional”. Đối chứng “hủy phần còn ở best”. Cần xác định thời điểm chụp depth theo hợp đồng, lượng bị khóa và hoàn lại. |
| CL3145 | F16 | Mất mức giá giữa hai phần của lệnh. Kiểm trường hợp “IOC giới hạn notional”. Đối chứng “giảm lượng ở mức kế”. Cần xác định thời điểm chụp depth theo hợp đồng, lượng bị khóa và hoàn lại. |
| CL3146 | F16 | Mất mức giá giữa hai phần của lệnh. Kiểm trường hợp “IOC giới hạn notional”. Đối chứng “thêm thanh khoản cùng ordinal khác mã”. Cần xác định thời điểm chụp depth theo hợp đồng, lượng bị khóa và hoàn lại. |
| CL3147 | F16 | Mất mức giá giữa hai phần của lệnh. Kiểm trường hợp “IOC giới hạn notional”. Đối chứng “thay snapshot bằng generation mới”. Cần xác định thời điểm chụp depth theo hợp đồng, lượng bị khóa và hoàn lại. |
| CL3148 | F16 | Mất mức giá giữa hai phần của lệnh. Kiểm trường hợp “IOC giới hạn notional”. Đối chứng “giữ book đổi giới hạn slippage”. Cần xác định thời điểm chụp depth theo hợp đồng, lượng bị khóa và hoàn lại. |
| CL3149 | F16 | Mất mức giá giữa hai phần của lệnh. Kiểm trường hợp “FOK giới hạn lot”. Đối chứng “hủy phần còn ở best”. Cần xác định thời điểm chụp depth theo hợp đồng, lượng bị khóa và hoàn lại. |
| CL3150 | F16 | Mất mức giá giữa hai phần của lệnh. Kiểm trường hợp “FOK giới hạn lot”. Đối chứng “giảm lượng ở mức kế”. Cần xác định thời điểm chụp depth theo hợp đồng, lượng bị khóa và hoàn lại. |
| CL3151 | F16 | Mất mức giá giữa hai phần của lệnh. Kiểm trường hợp “FOK giới hạn lot”. Đối chứng “thêm thanh khoản cùng ordinal khác mã”. Cần xác định thời điểm chụp depth theo hợp đồng, lượng bị khóa và hoàn lại. |
| CL3152 | F16 | Mất mức giá giữa hai phần của lệnh. Kiểm trường hợp “FOK giới hạn lot”. Đối chứng “thay snapshot bằng generation mới”. Cần xác định thời điểm chụp depth theo hợp đồng, lượng bị khóa và hoàn lại. |
| CL3153 | F16 | Mất mức giá giữa hai phần của lệnh. Kiểm trường hợp “FOK giới hạn lot”. Đối chứng “giữ book đổi giới hạn slippage”. Cần xác định thời điểm chụp depth theo hợp đồng, lượng bị khóa và hoàn lại. |
| CL3154 | F19 | Checkpoint khi còn correction có hiệu lực muộn. Kiểm trường hợp “sửa giá”. Đối chứng “ngắt trước clock kinh tế”. Cần phân biệt phiên bản đã biết với phiên bản cuối, kiểm số lần ghi. |
| CL3155 | F19 | Checkpoint khi còn correction có hiệu lực muộn. Kiểm trường hợp “sửa giá”. Đối chứng “ngắt sau clock kinh tế trước receipt”. Cần phân biệt phiên bản đã biết với phiên bản cuối, kiểm số lần ghi. |
| CL3156 | F19 | Checkpoint khi còn correction có hiệu lực muộn. Kiểm trường hợp “sửa giá”. Đối chứng “ngắt sau khi nhận trước report”. Cần phân biệt phiên bản đã biết với phiên bản cuối, kiểm số lần ghi. |
| CL3157 | F19 | Checkpoint khi còn correction có hiệu lực muộn. Kiểm trường hợp “sửa giá”. Đối chứng “thử áp lại sau restore”. Cần phân biệt phiên bản đã biết với phiên bản cuối, kiểm số lần ghi. |
| CL3158 | F19 | Checkpoint khi còn correction có hiệu lực muộn. Kiểm trường hợp “sửa giá”. Đối chứng “đọc journal từ session kế”. Cần phân biệt phiên bản đã biết với phiên bản cuối, kiểm số lần ghi. |
| CL3159 | F19 | Checkpoint khi còn correction có hiệu lực muộn. Kiểm trường hợp “đính chính phí”. Đối chứng “ngắt trước clock kinh tế”. Cần phân biệt phiên bản đã biết với phiên bản cuối, kiểm số lần ghi. |
| CL3160 | F19 | Checkpoint khi còn correction có hiệu lực muộn. Kiểm trường hợp “đính chính phí”. Đối chứng “ngắt sau clock kinh tế trước receipt”. Cần phân biệt phiên bản đã biết với phiên bản cuối, kiểm số lần ghi. |
| CL3161 | F19 | Checkpoint khi còn correction có hiệu lực muộn. Kiểm trường hợp “đính chính phí”. Đối chứng “ngắt sau khi nhận trước report”. Cần phân biệt phiên bản đã biết với phiên bản cuối, kiểm số lần ghi. |
| CL3162 | F19 | Checkpoint khi còn correction có hiệu lực muộn. Kiểm trường hợp “đính chính phí”. Đối chứng “thử áp lại sau restore”. Cần phân biệt phiên bản đã biết với phiên bản cuối, kiểm số lần ghi. |
| CL3163 | F19 | Checkpoint khi còn correction có hiệu lực muộn. Kiểm trường hợp “đính chính phí”. Đối chứng “đọc journal từ session kế”. Cần phân biệt phiên bản đã biết với phiên bản cuối, kiểm số lần ghi. |
| CL3164 | F19 | Checkpoint khi còn correction có hiệu lực muộn. Kiểm trường hợp “đính chính funding”. Đối chứng “ngắt trước clock kinh tế”. Cần phân biệt phiên bản đã biết với phiên bản cuối, kiểm số lần ghi. |
| CL3165 | F19 | Checkpoint khi còn correction có hiệu lực muộn. Kiểm trường hợp “đính chính funding”. Đối chứng “ngắt sau clock kinh tế trước receipt”. Cần phân biệt phiên bản đã biết với phiên bản cuối, kiểm số lần ghi. |
| CL3166 | F19 | Checkpoint khi còn correction có hiệu lực muộn. Kiểm trường hợp “đính chính funding”. Đối chứng “ngắt sau khi nhận trước report”. Cần phân biệt phiên bản đã biết với phiên bản cuối, kiểm số lần ghi. |
| CL3167 | F19 | Checkpoint khi còn correction có hiệu lực muộn. Kiểm trường hợp “đính chính funding”. Đối chứng “thử áp lại sau restore”. Cần phân biệt phiên bản đã biết với phiên bản cuối, kiểm số lần ghi. |
| CL3168 | F19 | Checkpoint khi còn correction có hiệu lực muộn. Kiểm trường hợp “đính chính funding”. Đối chứng “đọc journal từ session kế”. Cần phân biệt phiên bản đã biết với phiên bản cuối, kiểm số lần ghi. |
| CL3169 | F19 | Checkpoint khi còn correction có hiệu lực muộn. Kiểm trường hợp “đảo hoàn rebate”. Đối chứng “ngắt trước clock kinh tế”. Cần phân biệt phiên bản đã biết với phiên bản cuối, kiểm số lần ghi. |
| CL3170 | F19 | Checkpoint khi còn correction có hiệu lực muộn. Kiểm trường hợp “đảo hoàn rebate”. Đối chứng “ngắt sau clock kinh tế trước receipt”. Cần phân biệt phiên bản đã biết với phiên bản cuối, kiểm số lần ghi. |
| CL3171 | F19 | Checkpoint khi còn correction có hiệu lực muộn. Kiểm trường hợp “đảo hoàn rebate”. Đối chứng “ngắt sau khi nhận trước report”. Cần phân biệt phiên bản đã biết với phiên bản cuối, kiểm số lần ghi. |
| CL3172 | F19 | Checkpoint khi còn correction có hiệu lực muộn. Kiểm trường hợp “đảo hoàn rebate”. Đối chứng “thử áp lại sau restore”. Cần phân biệt phiên bản đã biết với phiên bản cuối, kiểm số lần ghi. |
| CL3173 | F19 | Checkpoint khi còn correction có hiệu lực muộn. Kiểm trường hợp “đảo hoàn rebate”. Đối chứng “đọc journal từ session kế”. Cần phân biệt phiên bản đã biết với phiên bản cuối, kiểm số lần ghi. |
| CL3174 | F19 | Checkpoint khi còn correction có hiệu lực muộn. Kiểm trường hợp “hủy bút toán sai”. Đối chứng “ngắt trước clock kinh tế”. Cần phân biệt phiên bản đã biết với phiên bản cuối, kiểm số lần ghi. |
| CL3175 | F19 | Checkpoint khi còn correction có hiệu lực muộn. Kiểm trường hợp “hủy bút toán sai”. Đối chứng “ngắt sau clock kinh tế trước receipt”. Cần phân biệt phiên bản đã biết với phiên bản cuối, kiểm số lần ghi. |
| CL3176 | F19 | Checkpoint khi còn correction có hiệu lực muộn. Kiểm trường hợp “hủy bút toán sai”. Đối chứng “ngắt sau khi nhận trước report”. Cần phân biệt phiên bản đã biết với phiên bản cuối, kiểm số lần ghi. |
| CL3177 | F19 | Checkpoint khi còn correction có hiệu lực muộn. Kiểm trường hợp “hủy bút toán sai”. Đối chứng “thử áp lại sau restore”. Cần phân biệt phiên bản đã biết với phiên bản cuối, kiểm số lần ghi. |
| CL3178 | F19 | Checkpoint khi còn correction có hiệu lực muộn. Kiểm trường hợp “hủy bút toán sai”. Đối chứng “đọc journal từ session kế”. Cần phân biệt phiên bản đã biết với phiên bản cuối, kiểm số lần ghi. |
| CL3179 | F20 | Lần về lệnh cha trong report lồng nhau. Kiểm trường hợp “một cha hai TP”. Đối chứng “đảo ID hai con giữ nguyên nguồn”. Cần truy cha theo khóa có thẩm quyền và thử liên kết giả giữ tổng tiền. |
| CL3180 | F20 | Lần về lệnh cha trong report lồng nhau. Kiểm trường hợp “một cha hai TP”. Đối chứng “gửi correction cho con đầu”. Cần truy cha theo khóa có thẩm quyền và thử liên kết giả giữ tổng tiền. |
| CL3181 | F20 | Lần về lệnh cha trong report lồng nhau. Kiểm trường hợp “một cha hai TP”. Đối chứng “chỉ gán correlation cho cha”. Cần truy cha theo khóa có thẩm quyền và thử liên kết giả giữ tổng tiền. |
| CL3182 | F20 | Lần về lệnh cha trong report lồng nhau. Kiểm trường hợp “một cha hai TP”. Đối chứng “đổi thứ tự tới của ACK con”. Cần truy cha theo khóa có thẩm quyền và thử liên kết giả giữ tổng tiền. |
| CL3183 | F20 | Lần về lệnh cha trong report lồng nhau. Kiểm trường hợp “một cha hai TP”. Đối chứng “thiếu duy nhất report con cuối”. Cần truy cha theo khóa có thẩm quyền và thử liên kết giả giữ tổng tiền. |
| CL3184 | F20 | Lần về lệnh cha trong report lồng nhau. Kiểm trường hợp “entry và stop chung group”. Đối chứng “đảo ID hai con giữ nguyên nguồn”. Cần truy cha theo khóa có thẩm quyền và thử liên kết giả giữ tổng tiền. |
| CL3185 | F20 | Lần về lệnh cha trong report lồng nhau. Kiểm trường hợp “entry và stop chung group”. Đối chứng “gửi correction cho con đầu”. Cần truy cha theo khóa có thẩm quyền và thử liên kết giả giữ tổng tiền. |
| CL3186 | F20 | Lần về lệnh cha trong report lồng nhau. Kiểm trường hợp “entry và stop chung group”. Đối chứng “chỉ gán correlation cho cha”. Cần truy cha theo khóa có thẩm quyền và thử liên kết giả giữ tổng tiền. |
| CL3187 | F20 | Lần về lệnh cha trong report lồng nhau. Kiểm trường hợp “entry và stop chung group”. Đối chứng “đổi thứ tự tới của ACK con”. Cần truy cha theo khóa có thẩm quyền và thử liên kết giả giữ tổng tiền. |
| CL3188 | F20 | Lần về lệnh cha trong report lồng nhau. Kiểm trường hợp “entry và stop chung group”. Đối chứng “thiếu duy nhất report con cuối”. Cần truy cha theo khóa có thẩm quyền và thử liên kết giả giữ tổng tiền. |
| CL3189 | F20 | Lần về lệnh cha trong report lồng nhau. Kiểm trường hợp “hai con cùng giá khác lượng”. Đối chứng “đảo ID hai con giữ nguyên nguồn”. Cần truy cha theo khóa có thẩm quyền và thử liên kết giả giữ tổng tiền. |
| CL3190 | F20 | Lần về lệnh cha trong report lồng nhau. Kiểm trường hợp “hai con cùng giá khác lượng”. Đối chứng “gửi correction cho con đầu”. Cần truy cha theo khóa có thẩm quyền và thử liên kết giả giữ tổng tiền. |
| CL3191 | F20 | Lần về lệnh cha trong report lồng nhau. Kiểm trường hợp “hai con cùng giá khác lượng”. Đối chứng “chỉ gán correlation cho cha”. Cần truy cha theo khóa có thẩm quyền và thử liên kết giả giữ tổng tiền. |
| CL3192 | F20 | Lần về lệnh cha trong report lồng nhau. Kiểm trường hợp “hai con cùng giá khác lượng”. Đối chứng “đổi thứ tự tới của ACK con”. Cần truy cha theo khóa có thẩm quyền và thử liên kết giả giữ tổng tiền. |
| CL3193 | F20 | Lần về lệnh cha trong report lồng nhau. Kiểm trường hợp “hai con cùng giá khác lượng”. Đối chứng “thiếu duy nhất report con cuối”. Cần truy cha theo khóa có thẩm quyền và thử liên kết giả giữ tổng tiền. |
| CL3194 | F20 | Lần về lệnh cha trong report lồng nhau. Kiểm trường hợp “hai report giá giống khác phí”. Đối chứng “đảo ID hai con giữ nguyên nguồn”. Cần truy cha theo khóa có thẩm quyền và thử liên kết giả giữ tổng tiền. |
| CL3195 | F20 | Lần về lệnh cha trong report lồng nhau. Kiểm trường hợp “hai report giá giống khác phí”. Đối chứng “gửi correction cho con đầu”. Cần truy cha theo khóa có thẩm quyền và thử liên kết giả giữ tổng tiền. |
| CL3196 | F20 | Lần về lệnh cha trong report lồng nhau. Kiểm trường hợp “hai report giá giống khác phí”. Đối chứng “chỉ gán correlation cho cha”. Cần truy cha theo khóa có thẩm quyền và thử liên kết giả giữ tổng tiền. |
| CL3197 | F20 | Lần về lệnh cha trong report lồng nhau. Kiểm trường hợp “hai report giá giống khác phí”. Đối chứng “đổi thứ tự tới của ACK con”. Cần truy cha theo khóa có thẩm quyền và thử liên kết giả giữ tổng tiền. |
| CL3198 | F20 | Lần về lệnh cha trong report lồng nhau. Kiểm trường hợp “hai report giá giống khác phí”. Đối chứng “thiếu duy nhất report con cuối”. Cần truy cha theo khóa có thẩm quyền và thử liên kết giả giữ tổng tiền. |
| CL3199 | F20 | Lần về lệnh cha trong report lồng nhau. Kiểm trường hợp “cha đổi client ID sau replace”. Đối chứng “đảo ID hai con giữ nguyên nguồn”. Cần truy cha theo khóa có thẩm quyền và thử liên kết giả giữ tổng tiền. |
| CL3200 | F20 | Lần về lệnh cha trong report lồng nhau. Kiểm trường hợp “cha đổi client ID sau replace”. Đối chứng “gửi correction cho con đầu”. Cần truy cha theo khóa có thẩm quyền và thử liên kết giả giữ tổng tiền. |
| CL3201 | F20 | Lần về lệnh cha trong report lồng nhau. Kiểm trường hợp “cha đổi client ID sau replace”. Đối chứng “chỉ gán correlation cho cha”. Cần truy cha theo khóa có thẩm quyền và thử liên kết giả giữ tổng tiền. |
| CL3202 | F20 | Lần về lệnh cha trong report lồng nhau. Kiểm trường hợp “cha đổi client ID sau replace”. Đối chứng “đổi thứ tự tới của ACK con”. Cần truy cha theo khóa có thẩm quyền và thử liên kết giả giữ tổng tiền. |
| CL3203 | F20 | Lần về lệnh cha trong report lồng nhau. Kiểm trường hợp “cha đổi client ID sau replace”. Đối chứng “thiếu duy nhất report con cuối”. Cần truy cha theo khóa có thẩm quyền và thử liên kết giả giữ tổng tiền. |
