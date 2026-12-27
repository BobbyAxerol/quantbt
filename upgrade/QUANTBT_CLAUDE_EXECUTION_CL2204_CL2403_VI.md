# CL2204–2403 · Profile giao dịch, clock và reconnect

Bobby giao tiếp các vòng kiểm định ngày 23/12/2026 UTC. Đọc AGENTS.md,
[kế hoạch](implement.md#cl1604-cl2603), [guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#cl1604-cl2603),
[handoff](QUANTBT_CLAUDE_EXECUTION_HANDOFF_VI.md),
[phiếu trước](QUANTBT_CLAUDE_EXECUTION_CL2004_CL2203_VI.md),
[quy trình niêm](QUANTBT_CLAUDE_EXECUTION_CL564_CL603_VI.md)
và [cleanup](../docs/BUILD_TEST_CLEANUP.md).

## Bàn giao và phạm vi

Giữ tám nhóm soạn cùng một người đọc chéo và tính tay, tính chung với
các vòng đang chạy. Giữ trần chung của phiếu trước.
Mỗi nhóm chốt dải đang giữ rồi nhận một dải bên dưới, không phải đợi
nhóm khác. Một ID một người giữ. Ghi ACK theo SHA256 và START dưới flock
trong CHANNEL theo REVIEW_OWNER. Nếu chuyển ID, ghi trước khi chạy.
Nhắc khi cả hàng còn 100, 30 và 5 ID. Bàn giao từng ID và đối chứng nhỏ nhất ngay
khi có. Chốt FINAL_CL2204_CL2403_VI.md và WAITING khi xong nếu chưa có phiếu mới.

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

## Chạy liên tục qua đêm · Phiếu 4/5

[Điều phối CL1604–2603](implement.md#cl1604-cl2603). Ghi ACK hash một
lần cho từng phiếu hoặc cả bộ. Nhóm giữ dải thứ k đi tiếp dải thứ k ở
phiếu sau khi đã bàn giao dải mình, kể cả khi nhóm khác chưa xong.
Mỗi dải 25 ID, đọc chéo theo 4 ID và cả ID cuối. Không mở thêm nhóm,
slot hay worker cho phiếu mới. Giữ tổng ngân sách như trên cho cả năm
phiếu cùng lúc. Nếu nhóm hết việc, nhận dải chưa có người giữ qua
CHANNEL, hoặc kiểm lại các ca thiếu bằng chứng. Ghi START trước khi làm.
Tiếp theo [CL2404–2603](QUANTBT_CLAUDE_EXECUTION_CL2404_CL2603_VI.md).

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
| CL2204–2228 | F17 | Mệnh lệnh điều kiện khi giá nhảy tick |
| CL2229–2253 | F17 | BAR1M nhiều sự kiện tại seal |
| CL2254–2278 | F15 | Tái kết nối tài khoản chung |
| CL2279–2303 | F10 | Credit OKX theo từng trạng thái |
| CL2304–2328 | F18 | Hợp đồng inverse và funding |
| CL2329–2353 | F16 | So depth với Nautilus khi có cùng ngữ nghĩa |
| CL2354–2378 | F19 | Ranh giới snapshot và ledger native |
| CL2379–2403 | F13 | Clock RI và APF trên dữ liệu dẫn xuất |

| ID | Nhóm | Tình huống và đối chứng |
|---|---|---|
| CL2204 | F17 | Mệnh lệnh điều kiện khi giá nhảy tick. Kiểm buy stop mới đã xuyên với đối chứng “lệnh đến sau snapshot”. Yêu cầu tách guard nhận lệnh khỏi luật kích hoạt đang treo, ghi profile tham chiếu. |
| CL2205 | F17 | Mệnh lệnh điều kiện khi giá nhảy tick. Kiểm buy stop mới đã xuyên với đối chứng “giá vào vùng rồi ra trước ACK”. Yêu cầu tách guard nhận lệnh khỏi luật kích hoạt đang treo, ghi profile tham chiếu. |
| CL2206 | F17 | Mệnh lệnh điều kiện khi giá nhảy tick. Kiểm buy stop mới đã xuyên với đối chứng “amend đưa trigger qua thị trường”. Yêu cầu tách guard nhận lệnh khỏi luật kích hoạt đang treo, ghi profile tham chiếu. |
| CL2207 | F17 | Mệnh lệnh điều kiện khi giá nhảy tick. Kiểm buy stop mới đã xuyên với đối chứng “stale snapshot cuối”. Yêu cầu tách guard nhận lệnh khỏi luật kích hoạt đang treo, ghi profile tham chiếu. |
| CL2208 | F17 | Mệnh lệnh điều kiện khi giá nhảy tick. Kiểm buy stop mới đã xuyên với đối chứng “trigger lại sau reconnect”. Yêu cầu tách guard nhận lệnh khỏi luật kích hoạt đang treo, ghi profile tham chiếu. |
| CL2209 | F17 | Mệnh lệnh điều kiện khi giá nhảy tick. Kiểm sell stop mới đã xuyên với đối chứng “lệnh đến sau snapshot”. Yêu cầu tách guard nhận lệnh khỏi luật kích hoạt đang treo, ghi profile tham chiếu. |
| CL2210 | F17 | Mệnh lệnh điều kiện khi giá nhảy tick. Kiểm sell stop mới đã xuyên với đối chứng “giá vào vùng rồi ra trước ACK”. Yêu cầu tách guard nhận lệnh khỏi luật kích hoạt đang treo, ghi profile tham chiếu. |
| CL2211 | F17 | Mệnh lệnh điều kiện khi giá nhảy tick. Kiểm sell stop mới đã xuyên với đối chứng “amend đưa trigger qua thị trường”. Yêu cầu tách guard nhận lệnh khỏi luật kích hoạt đang treo, ghi profile tham chiếu. |
| CL2212 | F17 | Mệnh lệnh điều kiện khi giá nhảy tick. Kiểm sell stop mới đã xuyên với đối chứng “stale snapshot cuối”. Yêu cầu tách guard nhận lệnh khỏi luật kích hoạt đang treo, ghi profile tham chiếu. |
| CL2213 | F17 | Mệnh lệnh điều kiện khi giá nhảy tick. Kiểm sell stop mới đã xuyên với đối chứng “trigger lại sau reconnect”. Yêu cầu tách guard nhận lệnh khỏi luật kích hoạt đang treo, ghi profile tham chiếu. |
| CL2214 | F17 | Mệnh lệnh điều kiện khi giá nhảy tick. Kiểm trailing chưa armed với đối chứng “lệnh đến sau snapshot”. Yêu cầu tách guard nhận lệnh khỏi luật kích hoạt đang treo, ghi profile tham chiếu. |
| CL2215 | F17 | Mệnh lệnh điều kiện khi giá nhảy tick. Kiểm trailing chưa armed với đối chứng “giá vào vùng rồi ra trước ACK”. Yêu cầu tách guard nhận lệnh khỏi luật kích hoạt đang treo, ghi profile tham chiếu. |
| CL2216 | F17 | Mệnh lệnh điều kiện khi giá nhảy tick. Kiểm trailing chưa armed với đối chứng “amend đưa trigger qua thị trường”. Yêu cầu tách guard nhận lệnh khỏi luật kích hoạt đang treo, ghi profile tham chiếu. |
| CL2217 | F17 | Mệnh lệnh điều kiện khi giá nhảy tick. Kiểm trailing chưa armed với đối chứng “stale snapshot cuối”. Yêu cầu tách guard nhận lệnh khỏi luật kích hoạt đang treo, ghi profile tham chiếu. |
| CL2218 | F17 | Mệnh lệnh điều kiện khi giá nhảy tick. Kiểm trailing chưa armed với đối chứng “trigger lại sau reconnect”. Yêu cầu tách guard nhận lệnh khỏi luật kích hoạt đang treo, ghi profile tham chiếu. |
| CL2219 | F17 | Mệnh lệnh điều kiện khi giá nhảy tick. Kiểm TP trigger khác limit với đối chứng “lệnh đến sau snapshot”. Yêu cầu tách guard nhận lệnh khỏi luật kích hoạt đang treo, ghi profile tham chiếu. |
| CL2220 | F17 | Mệnh lệnh điều kiện khi giá nhảy tick. Kiểm TP trigger khác limit với đối chứng “giá vào vùng rồi ra trước ACK”. Yêu cầu tách guard nhận lệnh khỏi luật kích hoạt đang treo, ghi profile tham chiếu. |
| CL2221 | F17 | Mệnh lệnh điều kiện khi giá nhảy tick. Kiểm TP trigger khác limit với đối chứng “amend đưa trigger qua thị trường”. Yêu cầu tách guard nhận lệnh khỏi luật kích hoạt đang treo, ghi profile tham chiếu. |
| CL2222 | F17 | Mệnh lệnh điều kiện khi giá nhảy tick. Kiểm TP trigger khác limit với đối chứng “stale snapshot cuối”. Yêu cầu tách guard nhận lệnh khỏi luật kích hoạt đang treo, ghi profile tham chiếu. |
| CL2223 | F17 | Mệnh lệnh điều kiện khi giá nhảy tick. Kiểm TP trigger khác limit với đối chứng “trigger lại sau reconnect”. Yêu cầu tách guard nhận lệnh khỏi luật kích hoạt đang treo, ghi profile tham chiếu. |
| CL2224 | F17 | Mệnh lệnh điều kiện khi giá nhảy tick. Kiểm stop theo chỉ số với đối chứng “lệnh đến sau snapshot”. Yêu cầu tách guard nhận lệnh khỏi luật kích hoạt đang treo, ghi profile tham chiếu. |
| CL2225 | F17 | Mệnh lệnh điều kiện khi giá nhảy tick. Kiểm stop theo chỉ số với đối chứng “giá vào vùng rồi ra trước ACK”. Yêu cầu tách guard nhận lệnh khỏi luật kích hoạt đang treo, ghi profile tham chiếu. |
| CL2226 | F17 | Mệnh lệnh điều kiện khi giá nhảy tick. Kiểm stop theo chỉ số với đối chứng “amend đưa trigger qua thị trường”. Yêu cầu tách guard nhận lệnh khỏi luật kích hoạt đang treo, ghi profile tham chiếu. |
| CL2227 | F17 | Mệnh lệnh điều kiện khi giá nhảy tick. Kiểm stop theo chỉ số với đối chứng “stale snapshot cuối”. Yêu cầu tách guard nhận lệnh khỏi luật kích hoạt đang treo, ghi profile tham chiếu. |
| CL2228 | F17 | Mệnh lệnh điều kiện khi giá nhảy tick. Kiểm stop theo chỉ số với đối chứng “trigger lại sau reconnect”. Yêu cầu tách guard nhận lệnh khỏi luật kích hoạt đang treo, ghi profile tham chiếu. |
| CL2229 | F17 | BAR1M nhiều sự kiện tại seal. Kiểm hai mandate chung ví với đối chứng “cùng clock khác ordinal”. Yêu cầu liệt kê thứ tự được công bố và bất biến cash theo từng mode feedback. |
| CL2230 | F17 | BAR1M nhiều sự kiện tại seal. Kiểm hai mandate chung ví với đối chứng “nhận một phía trễ hai phút”. Yêu cầu liệt kê thứ tự được công bố và bất biến cash theo từng mode feedback. |
| CL2231 | F17 | BAR1M nhiều sự kiện tại seal. Kiểm hai mandate chung ví với đối chứng “dừng trước posting cuối”. Yêu cầu liệt kê thứ tự được công bố và bất biến cash theo từng mode feedback. |
| CL2232 | F17 | BAR1M nhiều sự kiện tại seal. Kiểm hai mandate chung ví với đối chứng “khôi phục trước receipt đầu”. Yêu cầu liệt kê thứ tự được công bố và bất biến cash theo từng mode feedback. |
| CL2233 | F17 | BAR1M nhiều sự kiện tại seal. Kiểm hai mandate chung ví với đối chứng “đổi feed sau seal không đổi prefix”. Yêu cầu liệt kê thứ tự được công bố và bất biến cash theo từng mode feedback. |
| CL2234 | F17 | BAR1M nhiều sự kiện tại seal. Kiểm amend và funding với đối chứng “cùng clock khác ordinal”. Yêu cầu liệt kê thứ tự được công bố và bất biến cash theo từng mode feedback. |
| CL2235 | F17 | BAR1M nhiều sự kiện tại seal. Kiểm amend và funding với đối chứng “nhận một phía trễ hai phút”. Yêu cầu liệt kê thứ tự được công bố và bất biến cash theo từng mode feedback. |
| CL2236 | F17 | BAR1M nhiều sự kiện tại seal. Kiểm amend và funding với đối chứng “dừng trước posting cuối”. Yêu cầu liệt kê thứ tự được công bố và bất biến cash theo từng mode feedback. |
| CL2237 | F17 | BAR1M nhiều sự kiện tại seal. Kiểm amend và funding với đối chứng “khôi phục trước receipt đầu”. Yêu cầu liệt kê thứ tự được công bố và bất biến cash theo từng mode feedback. |
| CL2238 | F17 | BAR1M nhiều sự kiện tại seal. Kiểm amend và funding với đối chứng “đổi feed sau seal không đổi prefix”. Yêu cầu liệt kê thứ tự được công bố và bất biến cash theo từng mode feedback. |
| CL2239 | F17 | BAR1M nhiều sự kiện tại seal. Kiểm partial và hạn GTC với đối chứng “cùng clock khác ordinal”. Yêu cầu liệt kê thứ tự được công bố và bất biến cash theo từng mode feedback. |
| CL2240 | F17 | BAR1M nhiều sự kiện tại seal. Kiểm partial và hạn GTC với đối chứng “nhận một phía trễ hai phút”. Yêu cầu liệt kê thứ tự được công bố và bất biến cash theo từng mode feedback. |
| CL2241 | F17 | BAR1M nhiều sự kiện tại seal. Kiểm partial và hạn GTC với đối chứng “dừng trước posting cuối”. Yêu cầu liệt kê thứ tự được công bố và bất biến cash theo từng mode feedback. |
| CL2242 | F17 | BAR1M nhiều sự kiện tại seal. Kiểm partial và hạn GTC với đối chứng “khôi phục trước receipt đầu”. Yêu cầu liệt kê thứ tự được công bố và bất biến cash theo từng mode feedback. |
| CL2243 | F17 | BAR1M nhiều sự kiện tại seal. Kiểm partial và hạn GTC với đối chứng “đổi feed sau seal không đổi prefix”. Yêu cầu liệt kê thứ tự được công bố và bất biến cash theo từng mode feedback. |
| CL2244 | F17 | BAR1M nhiều sự kiện tại seal. Kiểm cancel và TP với đối chứng “cùng clock khác ordinal”. Yêu cầu liệt kê thứ tự được công bố và bất biến cash theo từng mode feedback. |
| CL2245 | F17 | BAR1M nhiều sự kiện tại seal. Kiểm cancel và TP với đối chứng “nhận một phía trễ hai phút”. Yêu cầu liệt kê thứ tự được công bố và bất biến cash theo từng mode feedback. |
| CL2246 | F17 | BAR1M nhiều sự kiện tại seal. Kiểm cancel và TP với đối chứng “dừng trước posting cuối”. Yêu cầu liệt kê thứ tự được công bố và bất biến cash theo từng mode feedback. |
| CL2247 | F17 | BAR1M nhiều sự kiện tại seal. Kiểm cancel và TP với đối chứng “khôi phục trước receipt đầu”. Yêu cầu liệt kê thứ tự được công bố và bất biến cash theo từng mode feedback. |
| CL2248 | F17 | BAR1M nhiều sự kiện tại seal. Kiểm cancel và TP với đối chứng “đổi feed sau seal không đổi prefix”. Yêu cầu liệt kê thứ tự được công bố và bất biến cash theo từng mode feedback. |
| CL2249 | F17 | BAR1M nhiều sự kiện tại seal. Kiểm chuyển pha trailing và breach với đối chứng “cùng clock khác ordinal”. Yêu cầu liệt kê thứ tự được công bố và bất biến cash theo từng mode feedback. |
| CL2250 | F17 | BAR1M nhiều sự kiện tại seal. Kiểm chuyển pha trailing và breach với đối chứng “nhận một phía trễ hai phút”. Yêu cầu liệt kê thứ tự được công bố và bất biến cash theo từng mode feedback. |
| CL2251 | F17 | BAR1M nhiều sự kiện tại seal. Kiểm chuyển pha trailing và breach với đối chứng “dừng trước posting cuối”. Yêu cầu liệt kê thứ tự được công bố và bất biến cash theo từng mode feedback. |
| CL2252 | F17 | BAR1M nhiều sự kiện tại seal. Kiểm chuyển pha trailing và breach với đối chứng “khôi phục trước receipt đầu”. Yêu cầu liệt kê thứ tự được công bố và bất biến cash theo từng mode feedback. |
| CL2253 | F17 | BAR1M nhiều sự kiện tại seal. Kiểm chuyển pha trailing và breach với đối chứng “đổi feed sau seal không đổi prefix”. Yêu cầu liệt kê thứ tự được công bố và bất biến cash theo từng mode feedback. |
| CL2254 | F15 | Tái kết nối tài khoản chung. Kiểm mất ACK entry với đối chứng “ảnh đầu còn lệnh treo”. Yêu cầu so known với actual, khử trùng theo khóa đúng scope. |
| CL2255 | F15 | Tái kết nối tài khoản chung. Kiểm mất ACK entry với đối chứng “ảnh sau đã flat”. Yêu cầu so known với actual, khử trùng theo khóa đúng scope. |
| CL2256 | F15 | Tái kết nối tài khoản chung. Kiểm mất ACK entry với đối chứng “owner khác tái dùng tên lệnh”. Yêu cầu so known với actual, khử trùng theo khóa đúng scope. |
| CL2257 | F15 | Tái kết nối tài khoản chung. Kiểm mất ACK entry với đối chứng “cash bị khóa một phần”. Yêu cầu so known với actual, khử trùng theo khóa đúng scope. |
| CL2258 | F15 | Tái kết nối tài khoản chung. Kiểm mất ACK entry với đối chứng “đổi thứ tự replay hai mã”. Yêu cầu so known với actual, khử trùng theo khóa đúng scope. |
| CL2259 | F15 | Tái kết nối tài khoản chung. Kiểm thiếu ACK hủy với đối chứng “ảnh đầu còn lệnh treo”. Yêu cầu so known với actual, khử trùng theo khóa đúng scope. |
| CL2260 | F15 | Tái kết nối tài khoản chung. Kiểm thiếu ACK hủy với đối chứng “ảnh sau đã flat”. Yêu cầu so known với actual, khử trùng theo khóa đúng scope. |
| CL2261 | F15 | Tái kết nối tài khoản chung. Kiểm thiếu ACK hủy với đối chứng “owner khác tái dùng tên lệnh”. Yêu cầu so known với actual, khử trùng theo khóa đúng scope. |
| CL2262 | F15 | Tái kết nối tài khoản chung. Kiểm thiếu ACK hủy với đối chứng “cash bị khóa một phần”. Yêu cầu so known với actual, khử trùng theo khóa đúng scope. |
| CL2263 | F15 | Tái kết nối tài khoản chung. Kiểm thiếu ACK hủy với đối chứng “đổi thứ tự replay hai mã”. Yêu cầu so known với actual, khử trùng theo khóa đúng scope. |
| CL2264 | F15 | Tái kết nối tài khoản chung. Kiểm thiếu report phí với đối chứng “ảnh đầu còn lệnh treo”. Yêu cầu so known với actual, khử trùng theo khóa đúng scope. |
| CL2265 | F15 | Tái kết nối tài khoản chung. Kiểm thiếu report phí với đối chứng “ảnh sau đã flat”. Yêu cầu so known với actual, khử trùng theo khóa đúng scope. |
| CL2266 | F15 | Tái kết nối tài khoản chung. Kiểm thiếu report phí với đối chứng “owner khác tái dùng tên lệnh”. Yêu cầu so known với actual, khử trùng theo khóa đúng scope. |
| CL2267 | F15 | Tái kết nối tài khoản chung. Kiểm thiếu report phí với đối chứng “cash bị khóa một phần”. Yêu cầu so known với actual, khử trùng theo khóa đúng scope. |
| CL2268 | F15 | Tái kết nối tài khoản chung. Kiểm thiếu report phí với đối chứng “đổi thứ tự replay hai mã”. Yêu cầu so known với actual, khử trùng theo khóa đúng scope. |
| CL2269 | F15 | Tái kết nối tài khoản chung. Kiểm nhận lại fill terminal với đối chứng “ảnh đầu còn lệnh treo”. Yêu cầu so known với actual, khử trùng theo khóa đúng scope. |
| CL2270 | F15 | Tái kết nối tài khoản chung. Kiểm nhận lại fill terminal với đối chứng “ảnh sau đã flat”. Yêu cầu so known với actual, khử trùng theo khóa đúng scope. |
| CL2271 | F15 | Tái kết nối tài khoản chung. Kiểm nhận lại fill terminal với đối chứng “owner khác tái dùng tên lệnh”. Yêu cầu so known với actual, khử trùng theo khóa đúng scope. |
| CL2272 | F15 | Tái kết nối tài khoản chung. Kiểm nhận lại fill terminal với đối chứng “cash bị khóa một phần”. Yêu cầu so known với actual, khử trùng theo khóa đúng scope. |
| CL2273 | F15 | Tái kết nối tài khoản chung. Kiểm nhận lại fill terminal với đối chứng “đổi thứ tự replay hai mã”. Yêu cầu so known với actual, khử trùng theo khóa đúng scope. |
| CL2274 | F15 | Tái kết nối tài khoản chung. Kiểm nhận funding lặp với đối chứng “ảnh đầu còn lệnh treo”. Yêu cầu so known với actual, khử trùng theo khóa đúng scope. |
| CL2275 | F15 | Tái kết nối tài khoản chung. Kiểm nhận funding lặp với đối chứng “ảnh sau đã flat”. Yêu cầu so known với actual, khử trùng theo khóa đúng scope. |
| CL2276 | F15 | Tái kết nối tài khoản chung. Kiểm nhận funding lặp với đối chứng “owner khác tái dùng tên lệnh”. Yêu cầu so known với actual, khử trùng theo khóa đúng scope. |
| CL2277 | F15 | Tái kết nối tài khoản chung. Kiểm nhận funding lặp với đối chứng “cash bị khóa một phần”. Yêu cầu so known với actual, khử trùng theo khóa đúng scope. |
| CL2278 | F15 | Tái kết nối tài khoản chung. Kiểm nhận funding lặp với đối chứng “đổi thứ tự replay hai mã”. Yêu cầu so known với actual, khử trùng theo khóa đúng scope. |
| CL2279 | F10 | Credit OKX theo từng trạng thái. Kiểm một lệnh gần hết hạn tín dụng với đối chứng “lấy hết hạn mức ở mã khác”. Yêu cầu tính lại cần vay của mọi lệnh còn sống trên ledger sau ứng viên. |
| CL2280 | F10 | Credit OKX theo từng trạng thái. Kiểm một lệnh gần hết hạn tín dụng với đối chứng “ngày tính lãi đổi”. Yêu cầu tính lại cần vay của mọi lệnh còn sống trên ledger sau ứng viên. |
| CL2281 | F10 | Credit OKX theo từng trạng thái. Kiểm một lệnh gần hết hạn tín dụng với đối chứng “phí phát sinh ở đồng vay”. Yêu cầu tính lại cần vay của mọi lệnh còn sống trên ledger sau ứng viên. |
| CL2282 | F10 | Credit OKX theo từng trạng thái. Kiểm một lệnh gần hết hạn tín dụng với đối chứng “expiry trước lần khớp một ns”. Yêu cầu tính lại cần vay của mọi lệnh còn sống trên ledger sau ứng viên. |
| CL2283 | F10 | Credit OKX theo từng trạng thái. Kiểm một lệnh gần hết hạn tín dụng với đối chứng “điều chỉnh cap sau khi nhận”. Yêu cầu tính lại cần vay của mọi lệnh còn sống trên ledger sau ứng viên. |
| CL2284 | F10 | Credit OKX theo từng trạng thái. Kiểm GTC làm đổi giá vốn với đối chứng “lấy hết hạn mức ở mã khác”. Yêu cầu tính lại cần vay của mọi lệnh còn sống trên ledger sau ứng viên. |
| CL2285 | F10 | Credit OKX theo từng trạng thái. Kiểm GTC làm đổi giá vốn với đối chứng “ngày tính lãi đổi”. Yêu cầu tính lại cần vay của mọi lệnh còn sống trên ledger sau ứng viên. |
| CL2286 | F10 | Credit OKX theo từng trạng thái. Kiểm GTC làm đổi giá vốn với đối chứng “phí phát sinh ở đồng vay”. Yêu cầu tính lại cần vay của mọi lệnh còn sống trên ledger sau ứng viên. |
| CL2287 | F10 | Credit OKX theo từng trạng thái. Kiểm GTC làm đổi giá vốn với đối chứng “expiry trước lần khớp một ns”. Yêu cầu tính lại cần vay của mọi lệnh còn sống trên ledger sau ứng viên. |
| CL2288 | F10 | Credit OKX theo từng trạng thái. Kiểm GTC làm đổi giá vốn với đối chứng “điều chỉnh cap sau khi nhận”. Yêu cầu tính lại cần vay của mọi lệnh còn sống trên ledger sau ứng viên. |
| CL2289 | F10 | Credit OKX theo từng trạng thái. Kiểm lệnh bán tự tài trợ với đối chứng “lấy hết hạn mức ở mã khác”. Yêu cầu tính lại cần vay của mọi lệnh còn sống trên ledger sau ứng viên. |
| CL2290 | F10 | Credit OKX theo từng trạng thái. Kiểm lệnh bán tự tài trợ với đối chứng “ngày tính lãi đổi”. Yêu cầu tính lại cần vay của mọi lệnh còn sống trên ledger sau ứng viên. |
| CL2291 | F10 | Credit OKX theo từng trạng thái. Kiểm lệnh bán tự tài trợ với đối chứng “phí phát sinh ở đồng vay”. Yêu cầu tính lại cần vay của mọi lệnh còn sống trên ledger sau ứng viên. |
| CL2292 | F10 | Credit OKX theo từng trạng thái. Kiểm lệnh bán tự tài trợ với đối chứng “expiry trước lần khớp một ns”. Yêu cầu tính lại cần vay của mọi lệnh còn sống trên ledger sau ứng viên. |
| CL2293 | F10 | Credit OKX theo từng trạng thái. Kiểm lệnh bán tự tài trợ với đối chứng “điều chỉnh cap sau khi nhận”. Yêu cầu tính lại cần vay của mọi lệnh còn sống trên ledger sau ứng viên. |
| CL2294 | F10 | Credit OKX theo từng trạng thái. Kiểm depth khớp một phần với đối chứng “lấy hết hạn mức ở mã khác”. Yêu cầu tính lại cần vay của mọi lệnh còn sống trên ledger sau ứng viên. |
| CL2295 | F10 | Credit OKX theo từng trạng thái. Kiểm depth khớp một phần với đối chứng “ngày tính lãi đổi”. Yêu cầu tính lại cần vay của mọi lệnh còn sống trên ledger sau ứng viên. |
| CL2296 | F10 | Credit OKX theo từng trạng thái. Kiểm depth khớp một phần với đối chứng “phí phát sinh ở đồng vay”. Yêu cầu tính lại cần vay của mọi lệnh còn sống trên ledger sau ứng viên. |
| CL2297 | F10 | Credit OKX theo từng trạng thái. Kiểm depth khớp một phần với đối chứng “expiry trước lần khớp một ns”. Yêu cầu tính lại cần vay của mọi lệnh còn sống trên ledger sau ứng viên. |
| CL2298 | F10 | Credit OKX theo từng trạng thái. Kiểm depth khớp một phần với đối chứng “điều chỉnh cap sau khi nhận”. Yêu cầu tính lại cần vay của mọi lệnh còn sống trên ledger sau ứng viên. |
| CL2299 | F10 | Credit OKX theo từng trạng thái. Kiểm reprice sát cận vay với đối chứng “lấy hết hạn mức ở mã khác”. Yêu cầu tính lại cần vay của mọi lệnh còn sống trên ledger sau ứng viên. |
| CL2300 | F10 | Credit OKX theo từng trạng thái. Kiểm reprice sát cận vay với đối chứng “ngày tính lãi đổi”. Yêu cầu tính lại cần vay của mọi lệnh còn sống trên ledger sau ứng viên. |
| CL2301 | F10 | Credit OKX theo từng trạng thái. Kiểm reprice sát cận vay với đối chứng “phí phát sinh ở đồng vay”. Yêu cầu tính lại cần vay của mọi lệnh còn sống trên ledger sau ứng viên. |
| CL2302 | F10 | Credit OKX theo từng trạng thái. Kiểm reprice sát cận vay với đối chứng “expiry trước lần khớp một ns”. Yêu cầu tính lại cần vay của mọi lệnh còn sống trên ledger sau ứng viên. |
| CL2303 | F10 | Credit OKX theo từng trạng thái. Kiểm reprice sát cận vay với đối chứng “điều chỉnh cap sau khi nhận”. Yêu cầu tính lại cần vay của mọi lệnh còn sống trên ledger sau ứng viên. |
| CL2304 | F18 | Hợp đồng inverse và funding. Kiểm COIN-M long với đối chứng “rate âm”. Yêu cầu kiểm đơn vị base và quote, lot entitlement, mức hỗ trợ thật của route. |
| CL2305 | F18 | Hợp đồng inverse và funding. Kiểm COIN-M long với đối chứng “rate bằng không”. Yêu cầu kiểm đơn vị base và quote, lot entitlement, mức hỗ trợ thật của route. |
| CL2306 | F18 | Hợp đồng inverse và funding. Kiểm COIN-M long với đối chứng “rate dương”. Yêu cầu kiểm đơn vị base và quote, lot entitlement, mức hỗ trợ thật của route. |
| CL2307 | F18 | Hợp đồng inverse và funding. Kiểm COIN-M long với đối chứng “mark lúc trả khác lúc fixing”. Yêu cầu kiểm đơn vị base và quote, lot entitlement, mức hỗ trợ thật của route. |
| CL2308 | F18 | Hợp đồng inverse và funding. Kiểm COIN-M long với đối chứng “conversion tới trễ”. Yêu cầu kiểm đơn vị base và quote, lot entitlement, mức hỗ trợ thật của route. |
| CL2309 | F18 | Hợp đồng inverse và funding. Kiểm COIN-M short với đối chứng “rate âm”. Yêu cầu kiểm đơn vị base và quote, lot entitlement, mức hỗ trợ thật của route. |
| CL2310 | F18 | Hợp đồng inverse và funding. Kiểm COIN-M short với đối chứng “rate bằng không”. Yêu cầu kiểm đơn vị base và quote, lot entitlement, mức hỗ trợ thật của route. |
| CL2311 | F18 | Hợp đồng inverse và funding. Kiểm COIN-M short với đối chứng “rate dương”. Yêu cầu kiểm đơn vị base và quote, lot entitlement, mức hỗ trợ thật của route. |
| CL2312 | F18 | Hợp đồng inverse và funding. Kiểm COIN-M short với đối chứng “mark lúc trả khác lúc fixing”. Yêu cầu kiểm đơn vị base và quote, lot entitlement, mức hỗ trợ thật của route. |
| CL2313 | F18 | Hợp đồng inverse và funding. Kiểm COIN-M short với đối chứng “conversion tới trễ”. Yêu cầu kiểm đơn vị base và quote, lot entitlement, mức hỗ trợ thật của route. |
| CL2314 | F18 | Hợp đồng inverse và funding. Kiểm hedge gross hai phía với đối chứng “rate âm”. Yêu cầu kiểm đơn vị base và quote, lot entitlement, mức hỗ trợ thật của route. |
| CL2315 | F18 | Hợp đồng inverse và funding. Kiểm hedge gross hai phía với đối chứng “rate bằng không”. Yêu cầu kiểm đơn vị base và quote, lot entitlement, mức hỗ trợ thật của route. |
| CL2316 | F18 | Hợp đồng inverse và funding. Kiểm hedge gross hai phía với đối chứng “rate dương”. Yêu cầu kiểm đơn vị base và quote, lot entitlement, mức hỗ trợ thật của route. |
| CL2317 | F18 | Hợp đồng inverse và funding. Kiểm hedge gross hai phía với đối chứng “mark lúc trả khác lúc fixing”. Yêu cầu kiểm đơn vị base và quote, lot entitlement, mức hỗ trợ thật của route. |
| CL2318 | F18 | Hợp đồng inverse và funding. Kiểm hedge gross hai phía với đối chứng “conversion tới trễ”. Yêu cầu kiểm đơn vị base và quote, lot entitlement, mức hỗ trợ thật của route. |
| CL2319 | F18 | Hợp đồng inverse và funding. Kiểm đóng một nửa trước fixing với đối chứng “rate âm”. Yêu cầu kiểm đơn vị base và quote, lot entitlement, mức hỗ trợ thật của route. |
| CL2320 | F18 | Hợp đồng inverse và funding. Kiểm đóng một nửa trước fixing với đối chứng “rate bằng không”. Yêu cầu kiểm đơn vị base và quote, lot entitlement, mức hỗ trợ thật của route. |
| CL2321 | F18 | Hợp đồng inverse và funding. Kiểm đóng một nửa trước fixing với đối chứng “rate dương”. Yêu cầu kiểm đơn vị base và quote, lot entitlement, mức hỗ trợ thật của route. |
| CL2322 | F18 | Hợp đồng inverse và funding. Kiểm đóng một nửa trước fixing với đối chứng “mark lúc trả khác lúc fixing”. Yêu cầu kiểm đơn vị base và quote, lot entitlement, mức hỗ trợ thật của route. |
| CL2323 | F18 | Hợp đồng inverse và funding. Kiểm đóng một nửa trước fixing với đối chứng “conversion tới trễ”. Yêu cầu kiểm đơn vị base và quote, lot entitlement, mức hỗ trợ thật của route. |
| CL2324 | F18 | Hợp đồng inverse và funding. Kiểm dao động giá qua một bậc với đối chứng “rate âm”. Yêu cầu kiểm đơn vị base và quote, lot entitlement, mức hỗ trợ thật của route. |
| CL2325 | F18 | Hợp đồng inverse và funding. Kiểm dao động giá qua một bậc với đối chứng “rate bằng không”. Yêu cầu kiểm đơn vị base và quote, lot entitlement, mức hỗ trợ thật của route. |
| CL2326 | F18 | Hợp đồng inverse và funding. Kiểm dao động giá qua một bậc với đối chứng “rate dương”. Yêu cầu kiểm đơn vị base và quote, lot entitlement, mức hỗ trợ thật của route. |
| CL2327 | F18 | Hợp đồng inverse và funding. Kiểm dao động giá qua một bậc với đối chứng “mark lúc trả khác lúc fixing”. Yêu cầu kiểm đơn vị base và quote, lot entitlement, mức hỗ trợ thật của route. |
| CL2328 | F18 | Hợp đồng inverse và funding. Kiểm dao động giá qua một bậc với đối chứng “conversion tới trễ”. Yêu cầu kiểm đơn vị base và quote, lot entitlement, mức hỗ trợ thật của route. |
| CL2329 | F16 | So depth với Nautilus khi có cùng ngữ nghĩa. Kiểm queue FIFO một mức với đối chứng “một mức bị xóa trước arrival”. Yêu cầu ghi dữ liệu đầu vào sau tick projection, lượng khả dụng và sai khác mô hình. |
| CL2330 | F16 | So depth với Nautilus khi có cùng ngữ nghĩa. Kiểm queue FIFO một mức với đối chứng “giá thừa chữ số thập phân”. Yêu cầu ghi dữ liệu đầu vào sau tick projection, lượng khả dụng và sai khác mô hình. |
| CL2331 | F16 | So depth với Nautilus khi có cùng ngữ nghĩa. Kiểm queue FIFO một mức với đối chứng “quote và trade cùng clock”. Yêu cầu ghi dữ liệu đầu vào sau tick projection, lượng khả dụng và sai khác mô hình. |
| CL2332 | F16 | So depth với Nautilus khi có cùng ngữ nghĩa. Kiểm queue FIFO một mức với đối chứng “thêm lệnh dò sau terminal”. Yêu cầu ghi dữ liệu đầu vào sau tick projection, lượng khả dụng và sai khác mô hình. |
| CL2333 | F16 | So depth với Nautilus khi có cùng ngữ nghĩa. Kiểm queue FIFO một mức với đối chứng “đổi hướng toàn bộ book”. Yêu cầu ghi dữ liệu đầu vào sau tick projection, lượng khả dụng và sai khác mô hình. |
| CL2334 | F16 | So depth với Nautilus khi có cùng ngữ nghĩa. Kiểm limit qua ba mức với đối chứng “một mức bị xóa trước arrival”. Yêu cầu ghi dữ liệu đầu vào sau tick projection, lượng khả dụng và sai khác mô hình. |
| CL2335 | F16 | So depth với Nautilus khi có cùng ngữ nghĩa. Kiểm limit qua ba mức với đối chứng “giá thừa chữ số thập phân”. Yêu cầu ghi dữ liệu đầu vào sau tick projection, lượng khả dụng và sai khác mô hình. |
| CL2336 | F16 | So depth với Nautilus khi có cùng ngữ nghĩa. Kiểm limit qua ba mức với đối chứng “quote và trade cùng clock”. Yêu cầu ghi dữ liệu đầu vào sau tick projection, lượng khả dụng và sai khác mô hình. |
| CL2337 | F16 | So depth với Nautilus khi có cùng ngữ nghĩa. Kiểm limit qua ba mức với đối chứng “thêm lệnh dò sau terminal”. Yêu cầu ghi dữ liệu đầu vào sau tick projection, lượng khả dụng và sai khác mô hình. |
| CL2338 | F16 | So depth với Nautilus khi có cùng ngữ nghĩa. Kiểm limit qua ba mức với đối chứng “đổi hướng toàn bộ book”. Yêu cầu ghi dữ liệu đầu vào sau tick projection, lượng khả dụng và sai khác mô hình. |
| CL2339 | F16 | So depth với Nautilus khi có cùng ngữ nghĩa. Kiểm GTC chờ rồi khớp với đối chứng “một mức bị xóa trước arrival”. Yêu cầu ghi dữ liệu đầu vào sau tick projection, lượng khả dụng và sai khác mô hình. |
| CL2340 | F16 | So depth với Nautilus khi có cùng ngữ nghĩa. Kiểm GTC chờ rồi khớp với đối chứng “giá thừa chữ số thập phân”. Yêu cầu ghi dữ liệu đầu vào sau tick projection, lượng khả dụng và sai khác mô hình. |
| CL2341 | F16 | So depth với Nautilus khi có cùng ngữ nghĩa. Kiểm GTC chờ rồi khớp với đối chứng “quote và trade cùng clock”. Yêu cầu ghi dữ liệu đầu vào sau tick projection, lượng khả dụng và sai khác mô hình. |
| CL2342 | F16 | So depth với Nautilus khi có cùng ngữ nghĩa. Kiểm GTC chờ rồi khớp với đối chứng “thêm lệnh dò sau terminal”. Yêu cầu ghi dữ liệu đầu vào sau tick projection, lượng khả dụng và sai khác mô hình. |
| CL2343 | F16 | So depth với Nautilus khi có cùng ngữ nghĩa. Kiểm GTC chờ rồi khớp với đối chứng “đổi hướng toàn bộ book”. Yêu cầu ghi dữ liệu đầu vào sau tick projection, lượng khả dụng và sai khác mô hình. |
| CL2344 | F16 | So depth với Nautilus khi có cùng ngữ nghĩa. Kiểm FOK sát đủ với đối chứng “một mức bị xóa trước arrival”. Yêu cầu ghi dữ liệu đầu vào sau tick projection, lượng khả dụng và sai khác mô hình. |
| CL2345 | F16 | So depth với Nautilus khi có cùng ngữ nghĩa. Kiểm FOK sát đủ với đối chứng “giá thừa chữ số thập phân”. Yêu cầu ghi dữ liệu đầu vào sau tick projection, lượng khả dụng và sai khác mô hình. |
| CL2346 | F16 | So depth với Nautilus khi có cùng ngữ nghĩa. Kiểm FOK sát đủ với đối chứng “quote và trade cùng clock”. Yêu cầu ghi dữ liệu đầu vào sau tick projection, lượng khả dụng và sai khác mô hình. |
| CL2347 | F16 | So depth với Nautilus khi có cùng ngữ nghĩa. Kiểm FOK sát đủ với đối chứng “thêm lệnh dò sau terminal”. Yêu cầu ghi dữ liệu đầu vào sau tick projection, lượng khả dụng và sai khác mô hình. |
| CL2348 | F16 | So depth với Nautilus khi có cùng ngữ nghĩa. Kiểm FOK sát đủ với đối chứng “đổi hướng toàn bộ book”. Yêu cầu ghi dữ liệu đầu vào sau tick projection, lượng khả dụng và sai khác mô hình. |
| CL2349 | F16 | So depth với Nautilus khi có cùng ngữ nghĩa. Kiểm post-only đổi phía với đối chứng “một mức bị xóa trước arrival”. Yêu cầu ghi dữ liệu đầu vào sau tick projection, lượng khả dụng và sai khác mô hình. |
| CL2350 | F16 | So depth với Nautilus khi có cùng ngữ nghĩa. Kiểm post-only đổi phía với đối chứng “giá thừa chữ số thập phân”. Yêu cầu ghi dữ liệu đầu vào sau tick projection, lượng khả dụng và sai khác mô hình. |
| CL2351 | F16 | So depth với Nautilus khi có cùng ngữ nghĩa. Kiểm post-only đổi phía với đối chứng “quote và trade cùng clock”. Yêu cầu ghi dữ liệu đầu vào sau tick projection, lượng khả dụng và sai khác mô hình. |
| CL2352 | F16 | So depth với Nautilus khi có cùng ngữ nghĩa. Kiểm post-only đổi phía với đối chứng “thêm lệnh dò sau terminal”. Yêu cầu ghi dữ liệu đầu vào sau tick projection, lượng khả dụng và sai khác mô hình. |
| CL2353 | F16 | So depth với Nautilus khi có cùng ngữ nghĩa. Kiểm post-only đổi phía với đối chứng “đổi hướng toàn bộ book”. Yêu cầu ghi dữ liệu đầu vào sau tick projection, lượng khả dụng và sai khác mô hình. |
| CL2354 | F19 | Ranh giới snapshot và ledger native. Kiểm snapshot thiếu vị thế cũ với đối chứng “lặp restore hai lần”. Yêu cầu so digest tài khoản, giữ nguyên trạng thái trước lỗi và định danh. |
| CL2355 | F19 | Ranh giới snapshot và ledger native. Kiểm snapshot thiếu vị thế cũ với đối chứng “đổi session ID giữ journal”. Yêu cầu so digest tài khoản, giữ nguyên trạng thái trước lỗi và định danh. |
| CL2356 | F19 | Ranh giới snapshot và ledger native. Kiểm snapshot thiếu vị thế cũ với đối chứng “chèn source chưa từng dùng”. Yêu cầu so digest tài khoản, giữ nguyên trạng thái trước lỗi và định danh. |
| CL2357 | F19 | Ranh giới snapshot và ledger native. Kiểm snapshot thiếu vị thế cũ với đối chứng “đưa trang lịch sử sai owner”. Yêu cầu so digest tài khoản, giữ nguyên trạng thái trước lỗi và định danh. |
| CL2358 | F19 | Ranh giới snapshot và ledger native. Kiểm snapshot thiếu vị thế cũ với đối chứng “đọc lại sau một event hợp lệ”. Yêu cầu so digest tài khoản, giữ nguyên trạng thái trước lỗi và định danh. |
| CL2359 | F19 | Ranh giới snapshot và ledger native. Kiểm snapshot thiếu khoản giữ với đối chứng “lặp restore hai lần”. Yêu cầu so digest tài khoản, giữ nguyên trạng thái trước lỗi và định danh. |
| CL2360 | F19 | Ranh giới snapshot và ledger native. Kiểm snapshot thiếu khoản giữ với đối chứng “đổi session ID giữ journal”. Yêu cầu so digest tài khoản, giữ nguyên trạng thái trước lỗi và định danh. |
| CL2361 | F19 | Ranh giới snapshot và ledger native. Kiểm snapshot thiếu khoản giữ với đối chứng “chèn source chưa từng dùng”. Yêu cầu so digest tài khoản, giữ nguyên trạng thái trước lỗi và định danh. |
| CL2362 | F19 | Ranh giới snapshot và ledger native. Kiểm snapshot thiếu khoản giữ với đối chứng “đưa trang lịch sử sai owner”. Yêu cầu so digest tài khoản, giữ nguyên trạng thái trước lỗi và định danh. |
| CL2363 | F19 | Ranh giới snapshot và ledger native. Kiểm snapshot thiếu khoản giữ với đối chứng “đọc lại sau một event hợp lệ”. Yêu cầu so digest tài khoản, giữ nguyên trạng thái trước lỗi và định danh. |
| CL2364 | F19 | Ranh giới snapshot và ledger native. Kiểm transaction chưa đủ posting với đối chứng “lặp restore hai lần”. Yêu cầu so digest tài khoản, giữ nguyên trạng thái trước lỗi và định danh. |
| CL2365 | F19 | Ranh giới snapshot và ledger native. Kiểm transaction chưa đủ posting với đối chứng “đổi session ID giữ journal”. Yêu cầu so digest tài khoản, giữ nguyên trạng thái trước lỗi và định danh. |
| CL2366 | F19 | Ranh giới snapshot và ledger native. Kiểm transaction chưa đủ posting với đối chứng “chèn source chưa từng dùng”. Yêu cầu so digest tài khoản, giữ nguyên trạng thái trước lỗi và định danh. |
| CL2367 | F19 | Ranh giới snapshot và ledger native. Kiểm transaction chưa đủ posting với đối chứng “đưa trang lịch sử sai owner”. Yêu cầu so digest tài khoản, giữ nguyên trạng thái trước lỗi và định danh. |
| CL2368 | F19 | Ranh giới snapshot và ledger native. Kiểm transaction chưa đủ posting với đối chứng “đọc lại sau một event hợp lệ”. Yêu cầu so digest tài khoản, giữ nguyên trạng thái trước lỗi và định danh. |
| CL2369 | F19 | Ranh giới snapshot và ledger native. Kiểm correction đang pending với đối chứng “lặp restore hai lần”. Yêu cầu so digest tài khoản, giữ nguyên trạng thái trước lỗi và định danh. |
| CL2370 | F19 | Ranh giới snapshot và ledger native. Kiểm correction đang pending với đối chứng “đổi session ID giữ journal”. Yêu cầu so digest tài khoản, giữ nguyên trạng thái trước lỗi và định danh. |
| CL2371 | F19 | Ranh giới snapshot và ledger native. Kiểm correction đang pending với đối chứng “chèn source chưa từng dùng”. Yêu cầu so digest tài khoản, giữ nguyên trạng thái trước lỗi và định danh. |
| CL2372 | F19 | Ranh giới snapshot và ledger native. Kiểm correction đang pending với đối chứng “đưa trang lịch sử sai owner”. Yêu cầu so digest tài khoản, giữ nguyên trạng thái trước lỗi và định danh. |
| CL2373 | F19 | Ranh giới snapshot và ledger native. Kiểm correction đang pending với đối chứng “đọc lại sau một event hợp lệ”. Yêu cầu so digest tài khoản, giữ nguyên trạng thái trước lỗi và định danh. |
| CL2374 | F19 | Ranh giới snapshot và ledger native. Kiểm chỉ còn dư lượng tử với đối chứng “lặp restore hai lần”. Yêu cầu so digest tài khoản, giữ nguyên trạng thái trước lỗi và định danh. |
| CL2375 | F19 | Ranh giới snapshot và ledger native. Kiểm chỉ còn dư lượng tử với đối chứng “đổi session ID giữ journal”. Yêu cầu so digest tài khoản, giữ nguyên trạng thái trước lỗi và định danh. |
| CL2376 | F19 | Ranh giới snapshot và ledger native. Kiểm chỉ còn dư lượng tử với đối chứng “chèn source chưa từng dùng”. Yêu cầu so digest tài khoản, giữ nguyên trạng thái trước lỗi và định danh. |
| CL2377 | F19 | Ranh giới snapshot và ledger native. Kiểm chỉ còn dư lượng tử với đối chứng “đưa trang lịch sử sai owner”. Yêu cầu so digest tài khoản, giữ nguyên trạng thái trước lỗi và định danh. |
| CL2378 | F19 | Ranh giới snapshot và ledger native. Kiểm chỉ còn dư lượng tử với đối chứng “đọc lại sau một event hợp lệ”. Yêu cầu so digest tài khoản, giữ nguyên trạng thái trước lỗi và định danh. |
| CL2379 | F13 | Clock RI và APF trên dữ liệu dẫn xuất. Kiểm NAV đầu tới muộn với đối chứng “đọc trước receipt một ns”. Yêu cầu kiểm riêng availability, denominator và validity mỗi metric. |
| CL2380 | F13 | Clock RI và APF trên dữ liệu dẫn xuất. Kiểm NAV đầu tới muộn với đối chứng “đọc đúng receipt”. Yêu cầu kiểm riêng availability, denominator và validity mỗi metric. |
| CL2381 | F13 | Clock RI và APF trên dữ liệu dẫn xuất. Kiểm NAV đầu tới muộn với đối chứng “chèn sửa đổi sau cutoff”. Yêu cầu kiểm riêng availability, denominator và validity mỗi metric. |
| CL2382 | F13 | Clock RI và APF trên dữ liệu dẫn xuất. Kiểm NAV đầu tới muộn với đối chứng “archive rồi đọc ngược”. Yêu cầu kiểm riêng availability, denominator và validity mỗi metric. |
| CL2383 | F13 | Clock RI và APF trên dữ liệu dẫn xuất. Kiểm NAV đầu tới muộn với đối chứng “giữ clock đổi sequence”. Yêu cầu kiểm riêng availability, denominator và validity mỗi metric. |
| CL2384 | F13 | Clock RI và APF trên dữ liệu dẫn xuất. Kiểm NAV giữa bị thiếu với đối chứng “đọc trước receipt một ns”. Yêu cầu kiểm riêng availability, denominator và validity mỗi metric. |
| CL2385 | F13 | Clock RI và APF trên dữ liệu dẫn xuất. Kiểm NAV giữa bị thiếu với đối chứng “đọc đúng receipt”. Yêu cầu kiểm riêng availability, denominator và validity mỗi metric. |
| CL2386 | F13 | Clock RI và APF trên dữ liệu dẫn xuất. Kiểm NAV giữa bị thiếu với đối chứng “chèn sửa đổi sau cutoff”. Yêu cầu kiểm riêng availability, denominator và validity mỗi metric. |
| CL2387 | F13 | Clock RI và APF trên dữ liệu dẫn xuất. Kiểm NAV giữa bị thiếu với đối chứng “archive rồi đọc ngược”. Yêu cầu kiểm riêng availability, denominator và validity mỗi metric. |
| CL2388 | F13 | Clock RI và APF trên dữ liệu dẫn xuất. Kiểm NAV giữa bị thiếu với đối chứng “giữ clock đổi sequence”. Yêu cầu kiểm riêng availability, denominator và validity mỗi metric. |
| CL2389 | F13 | Clock RI và APF trên dữ liệu dẫn xuất. Kiểm exposure có trước mark với đối chứng “đọc trước receipt một ns”. Yêu cầu kiểm riêng availability, denominator và validity mỗi metric. |
| CL2390 | F13 | Clock RI và APF trên dữ liệu dẫn xuất. Kiểm exposure có trước mark với đối chứng “đọc đúng receipt”. Yêu cầu kiểm riêng availability, denominator và validity mỗi metric. |
| CL2391 | F13 | Clock RI và APF trên dữ liệu dẫn xuất. Kiểm exposure có trước mark với đối chứng “chèn sửa đổi sau cutoff”. Yêu cầu kiểm riêng availability, denominator và validity mỗi metric. |
| CL2392 | F13 | Clock RI và APF trên dữ liệu dẫn xuất. Kiểm exposure có trước mark với đối chứng “archive rồi đọc ngược”. Yêu cầu kiểm riêng availability, denominator và validity mỗi metric. |
| CL2393 | F13 | Clock RI và APF trên dữ liệu dẫn xuất. Kiểm exposure có trước mark với đối chứng “giữ clock đổi sequence”. Yêu cầu kiểm riêng availability, denominator và validity mỗi metric. |
| CL2394 | F13 | Clock RI và APF trên dữ liệu dẫn xuất. Kiểm FX phí nhận sau close với đối chứng “đọc trước receipt một ns”. Yêu cầu kiểm riêng availability, denominator và validity mỗi metric. |
| CL2395 | F13 | Clock RI và APF trên dữ liệu dẫn xuất. Kiểm FX phí nhận sau close với đối chứng “đọc đúng receipt”. Yêu cầu kiểm riêng availability, denominator và validity mỗi metric. |
| CL2396 | F13 | Clock RI và APF trên dữ liệu dẫn xuất. Kiểm FX phí nhận sau close với đối chứng “chèn sửa đổi sau cutoff”. Yêu cầu kiểm riêng availability, denominator và validity mỗi metric. |
| CL2397 | F13 | Clock RI và APF trên dữ liệu dẫn xuất. Kiểm FX phí nhận sau close với đối chứng “archive rồi đọc ngược”. Yêu cầu kiểm riêng availability, denominator và validity mỗi metric. |
| CL2398 | F13 | Clock RI và APF trên dữ liệu dẫn xuất. Kiểm FX phí nhận sau close với đối chứng “giữ clock đổi sequence”. Yêu cầu kiểm riêng availability, denominator và validity mỗi metric. |
| CL2399 | F13 | Clock RI và APF trên dữ liệu dẫn xuất. Kiểm membership rời rồi vào lại với đối chứng “đọc trước receipt một ns”. Yêu cầu kiểm riêng availability, denominator và validity mỗi metric. |
| CL2400 | F13 | Clock RI và APF trên dữ liệu dẫn xuất. Kiểm membership rời rồi vào lại với đối chứng “đọc đúng receipt”. Yêu cầu kiểm riêng availability, denominator và validity mỗi metric. |
| CL2401 | F13 | Clock RI và APF trên dữ liệu dẫn xuất. Kiểm membership rời rồi vào lại với đối chứng “chèn sửa đổi sau cutoff”. Yêu cầu kiểm riêng availability, denominator và validity mỗi metric. |
| CL2402 | F13 | Clock RI và APF trên dữ liệu dẫn xuất. Kiểm membership rời rồi vào lại với đối chứng “archive rồi đọc ngược”. Yêu cầu kiểm riêng availability, denominator và validity mỗi metric. |
| CL2403 | F13 | Clock RI và APF trên dữ liệu dẫn xuất. Kiểm membership rời rồi vào lại với đối chứng “giữ clock đổi sequence”. Yêu cầu kiểm riêng availability, denominator và validity mỗi metric. |
