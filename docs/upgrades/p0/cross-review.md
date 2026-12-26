# P0 · Phiếu kiểm chéo cho bản gần nhất

Bobby giao TS, Claude và AG làm song song. Cây đọc tại `/home/bobby/pool_alpha/quantbt/upgrade/local/p0-execution-profiles`. Ghim runtime `b2bbaa55edb9123bf07eca88b82e7501cdf04777`, tree `b73163c85cb28aa18425e7e5f61902f905c50c85`. Đọc AGENTS.md, [unified plan](../../../upgrade/implement.md), [chín hàng P0](README.md) và hướng dẫn chi tiết của từng hàng trước khi chạy.

Kênh local tại `/home/bobby/pool_alpha/quantbt/upgrade/local/ag-coordination-79-85/CHANNEL.md`. Đọc cả AG_R025_R032_CLOSEOUT_VI.md và AG_R033_R036_INHERITANCE_VI.md. Nối dòng với flock như đầu kênh. ACK theo ID, ghi START, FINDING ngay khi đỏ, READY kèm đường dẫn và hash, reviewer khác người ghi REVIEW_OK hoặc REOPEN. Nếu cùng một agent giữ hai vai thì chuyển kiểm chéo cho người thứ ba. Không tự duyệt.

## Ba luồng độc lập, bắt đầu ngay khi nhận

1. **TS-P0** giữ oracle hành vi. Từ export sẵn có trong QuantBT hoặc tape tổng hợp ghi rõ nguồn, viết expected trước khi đọc kết quả. Dùng cùng OHLC với đường quay đầu sau entry, gap xuyên stop, trailing, post-only, partial rồi amend, hủy đúng tick, ACK trễ trước và sau reconnect. Đổi tương lai, tráo owner và chèn bản tin trùng. So từng fill, fee, reserve, số dư và quyền giảm. Phân biệt thứ tự quan sát với hai giả định OHLC/OLHC. Gửi fixture tối giản cho AG chạy trên BAR1M và shared, kiểm độc lập timeline của AG. Không dùng tài khoản, lệnh hoặc thông tin xác thực thật. Thiếu trace giới hạn claim parity riêng.
2. **CLAUDE-P0** giữ oracle tài khoản. Tự tính Decimal từ từng delta cho 2, 3, 4, 6 và 8 chân với seed công bố, hai dấu, hai backend, hoán vị, nhân thang giá và đảo tỷ lệ multiplier. Kiểm lot giao nhau, split, đổi trọng số khi đang giữ, IM/MM sát một quantum, chuyển vốn giữa hai chân, mark thiếu, funding, phí riêng, slippage, từ chối chân cuối và IOC đã chết. Đối chiếu cash, units, PnL và ledger ở từng bar, kể cả liquidation. Kiểm ngược quyền giảm và phân bổ liquidation của AG. Gửi ca tối giản và patch riêng cho Codex. Giữ việc R026/R035.
3. **AG-P0** giữ integration và hồi quy. Tiếp tục R025–036. Song song dựng ca mới cho hai feedback BAR1M, thời điểm hiệu lực, hai owner cùng mã, partial, reserve, bracket, mandate và restore ở từng receipt. Kiểm cả từ chối không đổi ledger. Tách alpha_portfolio khỏi shared replay, ghi rõ có fill thanh lý hay chỉ cảnh báo. Kiểm ngược các gói của Claude và replay của TS. Chạy phần ảnh hưởng options, WFO, RI, APF và Nautilus theo [sổ oracle](other.md). Có thể chia subagent theo nhóm đọc độc lập trong cùng ngân sách.

Giữ W bất động tới runner exit. AG duy nhất ghi W theo bàn giao. Mỗi bên dùng thư mục riêng dưới ag-coordination-79-85/P0/<vai>, gửi test và patch có base hash. Không sửa chồng cùng file. Codex xử lý phát hiện trên P0, reviewer chạy lại. AG ghép sau R017–036 khi được phép, kiểm overlap file, symbol, contract và ghi SHA/tree mới. Giữ author BobbyAxerol theo Gmail đã cấu hình. Chỉ commit local theo ca. Không push, hosted CI, merge nhánh công khai hay release.

## Điều kiện đưa vào bản gần nhất

- Mỗi ca có route, profile, seed, input hash, clock, oracle độc lập, negative, actual, sai lệch đầu tiên, lệnh tái lập và nguồn import. Mỗi thay đổi phải có ca đỏ trước và xanh sau. Đọc cleanup runbook, ghi budget, giữ artifact và log. Dùng primus-build cho tải nặng. Không ngắt bất kỳ job nào.
- Kiểm lại ca mới, lỗi cũ chịu ảnh hưởng và đối chứng trên wheel trực tiếp và wheel dựng từ sdist cùng ELF của ứng viên ghép. Lưu JUnit, identity, hash, rollback và cleanup. Chỉ kế thừa ca có cùng điều kiện theo R033–036. Không cộng các lần chạy trùng.
- Giữ lại hoặc sửa trước phát hành mọi sai lệch fill, cutoff, quyền, tiền, margin, PnL hay restore trên route công bố. Nếu chưa đóng, phải tắt hoặc loại route có kiểm chứng, sửa capability và kiểm lại phụ thuộc. Lỗi ở engine dùng chung chặn mọi route bị ảnh hưởng.
- Để sau phát hành các tổ hợp tách biệt đã khóa ngoài phạm vi, parity nội bộ venue, dữ liệu thật còn thiếu và mở rộng profile. Mỗi mục phải có owner, điều kiện mở lại, ca kiểm và cảnh báo. Codex tổng hợp quyết định theo claim sau khi có kiểm chéo và trình duyệt CI riêng.

## R024 và R026 · đối chiếu độc lập sau khi runner kết thúc

W `54b269ebb46abf5f0238e4297d5ab82a6c1d046e4`, log SHA256 `f55ee277dd73f2c698278f436dc42a58d5c8b6faef70b697015c61e41971cb4f`. Runner trả 1. Đủ 265 nhóm, 31 nhóm lỗi. Tổng theo tiến trình là 80.030 đạt, 497 bỏ qua, 807 loại khỏi lựa chọn, 80 thất bại và 5 lỗi thiết lập. Tách 287 subtest, không cộng thêm.

Codex đọc lại theo nhóm và so từng ID, trạng thái, nhóm và nguyên nhân với AG `f429f3e1`. Khớp 85/85. Có 42 thất bại và 5 lỗi thiết lập do tập đường dẫn, 38 thất bại do nội dung. Claude xác nhận cùng tổng. Cả 70 đường dẫn được nhắc đều có trong Git của W, 11 khác P0 `c8c6fec`. Đây là tập được báo lỗi, chưa bao phủ các kiểm tra có thể dừng ngay lần sai đầu tiên.

R026 đạt phân loại. R024 vẫn đỏ. AG giữ quyền ghi W. Khi ghép, kiểm diff theo owner, giữ các guard lịch sử, chạy lại từng nhóm bị ảnh hưởng và kiểm cả thay đổi mới trên đúng ứng viên. Không dùng riêng việc thay hash để xác nhận hành vi.

## P0-09 · R017 và R025 khi ghép hai nhánh

- **R017.** Tại W `7d7956a`, 19 ca trong module đạt nhưng hai callback tổng hợp mới thất bại. ACK hủy lặp cùng ID và thời gian tạo hai biên nhận. AMEND lồng trong callback hủy gửi lệnh thay thế trước ACK. Probe thứ hai đặt assertion ngay trong callback để bắt chính xác thời điểm gửi. AG sửa ở `209b746`. Thử ghép với P0 `66cd52c` qua 24 ca trong module và ba probe độc lập, gồm từ chối ACK khác timestamp mà vẫn giữ nguyên lịch sử. Không suy ra hai chuỗi callback đó đã xảy ra trong phiên thực.
- **Hợp đồng multiplier.** Ghép thử W `7d7956a` đạt 218/219. R025 cũ chờ cảnh báo khi truyền 0,1, còn P0 chặn trước khi khớp. Giữ chặn cho mã đang chạy. Trên W `209b746` ghép P0, đặt multiplier 10 riêng cho mã ngoài danh mục gây cảnh báo sai ở cả signal và orders. Chỉ xem xét mã được dùng khi xác định cấu hình bị bỏ qua. Giữ kiểm soát dương cho giao dịch 50 đơn vị với multiplier 1, NAV −1.002 và cảnh báo vi phạm MM từ nến thứ ba.
- **Kết quả.** 248 ID đạt trên source ghép thử sau patch, JIT tắt, ELF `1c6702be`. Bao gồm ca callback và multiplier, không cộng các lượt lặp. Patch `P0/Codex/p0-after-209b746.patch` trong kênh phối hợp có SHA256 `34d4c70b3170fa1f492c8da4532c6263e148ff9da254d18b21fb206fb5163f7e`. AG áp dụng sau khi ghép P0, kiểm lại diff, tài liệu và cả hai bản cài. W riêng chưa có bản sửa báo cáo này.

## R029 và R034 · kiểm chéo trước khi ghép P0

Trên W `209b746`, hai wheel core `dda46ac4` giống nhau từng byte. Đã kiểm 901 thành viên package trên mỗi bản cài, ELF `1c6702be`, origin trong tiến trình kiểm và mã thoát. Hai vai trò có cùng ID và trạng thái. Core 150 và probe 6 đều đạt. B2, B3, B4 lần lượt đạt 214, 338, 773 mỗi vai trò. Không cộng các roster có thể trùng nhau.

B1 mỗi vai trò có 567 đạt, 38 thất bại và hai lỗi thiết lập. Đối chiếu với B1 cũ, ba thông báo thay đổi đều có thêm đường dẫn `src/quantbt/adapters/nautilus/margin_observation.py`. Cần duyệt thay đổi này khi kiểm guard. Trong 40 node đỏ có 39 guard và một node lưu trữ wheel cũ. Đã tìm lại wheel native 0.4.3 khớp SHA256 `a52a0a9d55edcb0d6f87c32f4f71a0716134fcc6a20569f19fb99930bccbd024` trong kho cục bộ và giao AG kiểm lại.

R034 phát hiện trường hợp kế thừa sai khi log node thiếu dòng kết thúc, có hai mã thoát hoặc bị ngắt. Khi chỉ có một bản cài, đường dẫn phải thuộc đúng commit. Cùng SHA và run ID vẫn cần khớp wheel để ghi nhận lượt mới. Sau hai patch, bộ kiểm tổng hợp đạt 37 ca và đối chứng của Claude đạt 20 ca. Đây là kiểm thử công cụ. Cần kiểm digest và dữ liệu phụ thuộc thực khi xét từng claim.

### W 209b746 và ghép thử P0 cca6a38

Đối chiếu theo ID và trạng thái JUnit trên hai bản cài W, cùng ELF `1c6702be`. B5 đạt 168, bỏ qua một ca L2 cần provider. B6 đạt 120. B7 không thu thập ca nào và thoát 5 trên cả hai bản, không tính đạt. Cộng theo lượt thực thi core, probe-cs và B1–6 có 2.336 đạt mỗi bản, gồm sáu ca tái hiện thiếu guard trước ghép. Giữ nguyên 38 failure và hai error B1. Đây không phải số ca duy nhất hay kết quả xanh toàn bộ. Đã xác minh 18 hash giữ lại của R031, công cụ R034 đúng `5f9575a0`. R032 còn các điều kiện về pin, QMS08, lock và tổ hợp Python. R035 là đề xuất, quan sát margin tại close chưa cưỡng chế thanh lý Nautilus.

Trên bản sao source ghép thử với patch `34d4c70b`, 650 ID riêng biệt trong 27 module đạt, gồm callback R017, multiplier của mã ngoài danh mục và các bài kiểm P0. Kiểm này tắt JIT. Cần kiểm lại hai bản cài trên commit ghép thật, kể cả khi không thay đổi ABI.

### Kiểm bản cài F7, F8 và tiếp nhận W a4be5a8

- P0 `cca6a38`, tree `e6adb82cf26e2d5b713086842134260314b4309c`, hai wheel SHA256 `109fb7c06655e856167fd3617eaef2ab8d0c8e3a40858c2949212708e2846465`, sdist `f584b01cc03d68b4817543506fb142a230e73e2b2ce250d34ad01fdba8e3fc42`. Bật JIT, mỗi bản đạt đúng 217 ID F7 và 76 ID F8 của lượt source. Dùng chung ELF `1c6702be`, không chứng nhận C5.
- A8 có file mã thoát ghi 1 trong khi JUnit AG ghi 10 đạt. Giữ mâu thuẫn ở biên nhận ban đầu. Chạy độc lập mỗi bản đạt 10/10, mã thoát 0. A9 có 11/14 thất bại trên mỗi bản, cùng ID và thông báo. Ca short một lot tại 94, thêm năm tại 93 rồi mua lại ba tại 89 có lãi chính xác 12,5. Làm tròn về số chẵn cần ghi 12, native cũ ghi 13. Cần kiểm lại trên ELF C5, gồm cả số âm, đảo chiều, hedge và giá sát nửa đơn vị.
- W `209b746` đã phục hồi đúng wheel lịch sử, node lưu trữ đạt 1/1 mỗi bản khi chạy riêng. Giữ nguyên B1 gốc. Kiểm R034 chạy mới 122 + 20 ca trên cả hai bản, đúng 142 ID mỗi bản. Lưu cả các lượt thiếu thư mục, thay đổi checkout và lệch tiền tố JUnit. Lượt chốt dùng archive Git ghim, gồm cả profile JSON và helper BB, đặt rootdir tại gốc archive. Kiểm 15 nhóm theo từng run với digest của tệp kiểm, runner và các cây phụ thuộc. Thay runner hoặc hash endpoint đều buộc kiểm lại. Kết quả chỉ áp dụng cho node ghi trong manifest, gồm cả probe tái hiện lỗi.
- W `a4be5a8`, tree `7ab74e3d96b4b7f57bea72d46d8847ac38fc7ef5` đã ghép P0, nhận patch ở `c0632cb` và cập nhật API inventory. Kiểm 908 hash ghép thử và JUnit `451217b0` có 612 ID riêng đều đạt. Không cộng với 650 ca ghép thử. Chờ bản cài ghép, ELF mới, ABI và rollback.

### W a4be5a8 · Hai bản cài Python

Codex dựng từ Git archive W, cài riêng wheel trực tiếp và wheel dựng từ sdist. Cả hai có SHA256 `c39ecf5ccb19ffdf282629856eebff18637d1d9495fffce2065eda341bc2bd43`. Sdist có SHA256 `523ee1d2cf9226aa5da6fd1f8b8e0f861f3a9405b28ad29325bba44eec24b14f`. Đối chiếu 901 tệp package mỗi bản với wheel và nguồn. Kiểm đường dẫn các module đã nạp, ghim native ELF `1c6702bedf19e7a0dde4f7f6518111e6f7e504c47424e73ca2d6c107dccc0f72`.

Khi tắt JIT, hai bản cài cùng đạt 666/666 ID, gồm đúng 650 ca ghép thử và 16 ca A8 thêm từ `4471e0b`. Guard multiplier R025 đạt trong phạm vi này. Claude báo 1.806 ca đạt trên source. Log tổng hợp xác nhận số lượng và đường dẫn source, thiếu ID để kế thừa riêng từng ca. Không cộng vào kết quả installed. Còn sáu ca cleanup Nautilus và 142 ca kiểm lại R034 trên W sau ghép. Kết quả với ELF cũ không đóng C5.

#### Đối chiếu R034 và quyền cleanup Nautilus

Hai bản cài W cùng đạt 148/148 ca bổ sung. Đã so danh sách ID của 142 ca R034 với kết quả trước ghép và kiểm sáu ca cleanup. Không có ID trùng với 666 ca đầu khi định danh theo tên module và tên ca có tham số. Hợp 814 ID bao phủ đủ 612 ID JUnit AG bàn giao trên source. Kết quả này chỉ áp dụng khi tắt JIT với ELF cũ. Khi ghép C5 phải xác minh lại phần chịu ảnh hưởng.

### R024 · So nguồn sau ghép với MAC

Dùng sáu phạm vi của `tools/q121_runtime/current_source.py` và tính SHA256 từ blob Git bằng `_committed_source_hashes`. Đối chiếu cả tập đường dẫn từ Git, tệp đang có trên W và danh sách thay đổi không gộp rename. Mốc `4e817a94` có 1.507 tệp. W `a4be5a8` có 1.543 tệp, thêm 36, sửa 221, không xóa. Trong 257 đường dẫn thay đổi có 140 dưới rust, 116 dưới src và một danh mục API sinh tự động.

85 node lỗi R024 trên mốc trước ghép chỉ dẫn ra 70 đường dẫn phân biệt, đều thuộc tập 257. Còn 187 đường dẫn ngoài các thông báo đó, gồm 109 trong quantbt-engine và tệp mới margin_observation.py. Lý do gồm guard dừng ngay tại sai lệch đầu và source tiếp tục thay đổi sau R024. Danh sách này dùng để rà phạm vi, không đếm lỗi mới hay cấp quyền thay pin. Khi có C5, AG cần tính lại toàn bộ delta trên commit tích hợp, kiểm guard và đối chứng thay đổi ngoài danh sách. Giữ nguyên xác nhận lịch sử.

### W trước C5 · Kiểm chéo artifact và phiên khôi phục

AG dựng được cùng hai wheel c39ecf5c. Sdist dfd470f8 khác digest bản Codex 523ee1d2, nhưng so 956 mục theo đường dẫn, mode và nội dung tệp hoặc đích liên kết cho kết quả bằng nhau. Đã kiểm origin trong 10 log AG, hai vai trò khớp về ID và trạng thái. Các tập 612 và 142 nằm trong 814 ca đã chạy. Ca wheel lịch sử đạt riêng. Trong 335 ca kiểm pin có 40 thất bại mỗi bản, không cộng vào số node R024. Merge 2b0e235 giữ nguyên sáu phạm vi source của a4be5a8.

Bộ kiểm C5 riêng chạy với core c39ecf5c và ELF 1c6702be. Mỗi bản có 128/189 đạt và 61 ca đỏ, gồm 34 giá vốn, 11 A9, 6 phiên IM và đảo chiều, 6 chuyển đổi và ADL, 4 WFO. Hai vai trò cùng danh sách lỗi. Đối chiếu A9 của AG theo tên ca sau khi xác minh cùng SHA256 tệp vì JUnit ngoài repo thiếu classname. Kiểm bắt tay ABI và đối chứng từ chối descriptor sai đều đạt. Không lấy số ca đỏ làm số lỗi độc lập.

Mỗi bản W tạo và đọc lại 12 checkpoint từ ba mức giá và bốn mốc t2, t12, t22, t32. Checkpoint hai vai trò trùng byte tại từng mốc. Cả 12 checkpoint lưu trước đây ở t22 và t32 đều khác byte khi tạo lại trên W, nhưng đọc lại được trên W với cùng run hash và kết quả hạch toán của ELF cũ. Chưa xác định nguyên nhân khác byte. Điều này không chứng nhận tương thích với ELF mới. Khi kiểm hai chiều, tại t32 phải giữ nguyên số đã chốt và áp dụng quy tắc của runtime nhận phiên cho lần đóng tiếp theo.

### Phân biệt ba lượt kiểm source

So các đường dẫn xuất hiện trong thông báo lỗi với cùng danh sách 257 tệp của W. Mỗi hàng là một tập kiểm riêng. Không so số ca lỗi giữa các hàng như một xu hướng chất lượng.

| Mốc | Phạm vi | Node lỗi pin | Tệp thêm | Tệp đổi nội dung | Tổng đường dẫn | Còn ngoài thông báo |
|---|---|---:|---:|---:|---:|---:|
| 54b269e | R024 toàn lượt | 85 | 35 | 35 | 70 | 187 |
| 209b746 | R029 B1 | 39 | 36 | 35 | 71 | 186 |
| a4be5a8 | 335 ca pin-delta | 40 | 36 | 39 | 75 | 182 |

R029 B1 loại riêng lỗi thiếu wheel lịch sử. So JUnit trực tiếp và dựng lại cho hai hàng cuối. Cả ba hàng đều có `tests/metrics/test_boundaries.py::test_t01_t08_new_schema_has_no_production_consumer_or_heavy_import` nêu `src/quantbt/core/event_outcomes.py`. Từ hàng thứ hai có thêm `adapters/nautilus/margin_observation.py`. Hàng cuối thêm `core/__init__.py`, `core/vectorized.py`, `options/ledger.py` và `options/margin.py`. Phạm vi cần review vẫn là toàn bộ delta, kể cả tệp guard chưa gọi tên.

#### Kiểm lại hợp các ca đỏ trên W 2b0e235

Đã chạy 89 ID riêng biệt gồm 85 ID đỏ của R024 và bốn ID chỉ đỏ sau ghép. Dùng hai bản cài a4be5a8 do AG dựng, cùng source runtime với 2b0e235. Mỗi vai trò ghi 84 failure và 5 lỗi setup. Ca QMS02 ban đầu thiếu metadata cmaes. Chạy riêng với đường dẫn R021 có cmaes 0.12.0 thì gặp guard đường dẫn. Sau đối chiếu bổ sung, hai vai trò trùng ID, loại lỗi và thông báo, cùng nêu 75 đường dẫn. Không cộng 89 với 40 hay 85. Chưa xác minh được các assertion nằm sau guard.

Wheel cmaes 0.12.0 trong kho offline có SHA256 bắt đầu 0e3828ec, khác d0e3e50c trong uv.lock. Lượt bổ sung dùng thư mục cài R021, không chứng nhận môi trường trùng bản khóa. Giữ metadata và log lỗi đầu.

### R019 · Nguồn wheel và phiên bản cài

Codex đọc độc lập W 2b0e235, blob uv.lock b99964458a9e5072678ce8291fe67ff4eaffb7bf như a4be5a8. Trong 32 wheel tại lock-wheels, 18 khớp tên và SHA256, 9 tên không có trong lock, 5 cùng tên nhưng khác SHA256 (cmaes, joblib, patsy, scikit_learn, threadpoolctl). Đây là kho dự phòng. Không suy ra cả 32 được nạp.

Trong 91 bản phân phối đọc qua metadata, loại hai sản phẩm QuantBT, maturin và frozendict ngoài lock, 74/87 khớp phiên bản có mặt trong lock, 13 khác phiên bản trong lock-drift. Đã kiểm 15.857 tệp theo SHA256 của RECORD cục bộ, không lệch, bỏ qua 127 mục ngoài cây hoặc thiếu SHA256. Kiểm này không chứng minh provenance từ PyPI hoặc lựa chọn marker. Giữ R019 ở mức chẩn đoán offline. AG xác định tệp đã dùng. Chỉ nhận claim locked khi kiểm đúng artifact và dependency được chọn theo profile trên môi trường sạch.

### C5 · Tín dụng và thanh lý trước khi ghép native

Claude giao 395 đường dẫn, tổng khai báo 3.226 hàm. Codex đối chiếu đủ đường dẫn với W 2b0e235, không trùng 65 tệp shared/package/BAR1M. Khi tái lập lấy test_r022_partial_route_oracles.py từ W. Chỉ nhóm A dưới đây đã kiểm lại trong lượt này. Năm tệp trùng byte với W. 49 hàm sinh 100 ID khác nhau trên mỗi bản cài core a4be5a8, cùng ELF 1c6702bedf19 trước C5.

| Tệp trong tests/risk_q12107 | ID đạt trên mỗi vai trò | Bằng chứng |
|---|---:|---|
| test_binance_closeout.py | 12 | c5-extra |
| test_binance_live_takeover.py | 21 | c5-pair |
| test_okx_derivative_mr8.py | 6 | c5-extra |
| test_okx_settlement_credit.py | 11 | c5-pair |
| test_okx_working_credit.py | 50 | c5-extra |

Hai tập ID và trạng thái giống nhau, không bỏ qua ca nào. Chỉ 68 ID mới ngoài c5-pair. Phải đối chiếu lại cả 100 ID khi thay ELF, cùng các ca đỏ về làm tròn trước khi ghép. Không dùng kết quả này để xác nhận C5 hoặc parity sàn.

### C5 · Checkpoint trước thay đổi native

Trên ELF `1c6702be`, Codex so 12 cặp checkpoint đã restore qua hai vai trò, ba giá mở 92/93/94 và hai cutoff 22/32. Cả 24 tệp khớp SHA256 lưu kèm và checksum nội bộ. Mỗi cặp có cùng run SHA, khác đúng ba byte trong payload và đổi checksum. Ở ba offset đó, các số u64 little-endian đều đổi cùng giá trị. Chênh lệch lần lượt là 26, 52 và 78 theo thứ tự chạy. Trong từng lượt, hai vai trò cho byte giống nhau ở cùng giá và cutoff.

Vị trí đầu phù hợp với trường owner cuối [FinancialAccountV1](../../../rust/crates/quantbt-engine/src/account/native_currency/transaction.rs). Giải đọc đoạn cuối cho generation 4/5, lần ghi gần nhất t17/t27, posting 10/12 và fill 2/3 ở hai cutoff. Owner được cấp từ bộ đếm trong tiến trình. Hai offset còn lại chỉ xác nhận trùng giá trị. Không sửa byte, bỏ kiểm SHA hay ghép định danh giữa tài khoản. Đây là chẩn đoán trên bản cũ. Để nhận bản mới cần đọc lại checkpoint gốc, kiểm kết quả warm/cold và kiểm chiều quay lui riêng.

### F9 · Đóng bắt buộc tại giá hòa vốn

**OPEN trên ELF 1c6702be.** Codex chạy lại fixture Claude trên core trực tiếp và core dựng từ sdist. Cùng 6/20 ID đỏ, 14/20 đạt mỗi vai trò. Trong pool có tài khoản cấp collateral riêng, số dư của bên đó không được dùng để trả phí thay chủ vị thế. Phạm vi là IOC reduce-only một quote, không có depth book, độ trễ gửi bằng 0 và phí không âm.

Mua 3 lot ở 101,6 và 7 lot ở 99,6 cho giá vốn đúng 100,2. Khi cần bán 4 lot ở 100,2, ví có 105 cent. Phí 0,5% làm tròn half-even một lần trên mỗi fill cho 2 lot là 100 cent, cho 3 lot là 150 cent. Kỳ vọng bán 2 lot, ví còn 5 cent, tồn 8 lot, realized bằng 0. Thực tế từ chối toàn bộ vì số thực 100,19999999999999 làm nhánh chọn cắt khối lượng bỏ qua giao dịch. Lỗi xuất hiện ở cả long và short, khi đủ phí 1, 2 hoặc 3 lot. Các đối chứng đủ phí 0 hoặc 4 lot và các giá vốn biểu diễn đúng đều đạt.

Không dùng khả năng đóng một phần ở ngưỡng này làm bảo đảm trước khi đổi ELF. Cần kiểm trực tiếp chiều lãi, lỗ và hòa vốn trên giá vốn chính xác, giữ nhánh sản phẩm khác và rebate, xác nhận lại 20 ID, wallet, vị thế, restore và các ca chịu ảnh hưởng trên cả hai vai trò.

### W · Kiểm chéo shared và package trên ELF 1c6702be

Trước khi thay native, cùng hai vai trò core c39ecf5c, CPython 3.12 và JIT tắt. Codex đối chiếu ID bằng tên module và tên test có tham số. 814 ID trước đó, 1.991 ID shared từ 19 tệp và 298 ID package từ sáu tệp rời nhau. Trong nhóm package, 297 đạt ngay. Một ca PEP517 lỗi ở cả hai vai trò vì checkout thưa thiếu tools/q121_runtime/package16.py. Chạy lại đúng ID bằng tệp test và tools từ W c8d8c4b đạt trên cả hai. Giữ cả hai XML lỗi. Đây là tổng 3.103 ID đã có kết quả đạt từng vai trò qua nhiều lượt. Ca PEP517 chỉ kiểm tách lệnh build bằng mock.

Codex khóa trước lịch inventory và oracle phân số theo input W-A 220ee5d2bf33. Chạy 28 ID trên từng bản cài, gồm hai backend, hai hoán vị và bảy lịch. So từng bar về NAV, vị thế từng chân, gross, phí, funding và residual. Kết quả cuối của bốn fixture như sau.

| Tình huống | NAV cuối | Đối chứng |
|---|---:|---|
| 3 chân, thiếu giá chân cuối | 1014.271 | Bỏ quyết định không thể khớp |
| 5 chân, delta E dưới minimum | 1500.188 | Giữ book cũ đến khi target tăng hợp lệ |
| 8 chân, thiếu H khi xoay B và E | 996.9 | Chỉ đổi tỷ lệ lúc đủ giá |
| Funding trước khi tăng B | 457.2 | Từ chối ở mức free 7.55 rồi giảm và đóng |

W-S r3 của AG có 11 ID. Codex chạy lại cả hai vai trò và kiểm log riêng cho ca chia tồn đầu kỳ cùng bracket. Bắt buộc nhánh thành công, mỗi owner còn 2 và 3 lot, wallet 20020, fills +2 và −2. Đã yêu cầu AG bỏ nhánh cũng cho phép lỗi bất kỳ thuộc ValueError hoặc OutcomeInvalid. Không cộng 39 ID này vào tổng trên. Chưa suy ra quyền giảm động trên mọi bracket hay parity sàn.

### W-S r4 và W-M r6 · Phân bổ sau funding

AG đã bỏ nhánh chấp nhận lỗi ở ca mixed opening. Codex chạy lại trên cả hai bản cài trước C5, đối chiếu đúng 11 ID W-S r4 và 8 ID W-M r6 với XML của AG. 11 ID W-S thay thế cùng ID ở r3. W-M kiểm hành vi hiện tại, gồm hai điều kiện từ chối trước khi thực thi. Không tính các điều kiện đó là thanh lý thành công. Cùng mã hai owner bị chặn ở alpha_portfolio. Yêu cầu hai lần giảm bắt buộc bị chặn ở điều kiện maintenance IOC trước khi mở tài khoản.

**W-M2 mở.** Với claim A 110, phí 4, funding ghi nhận −80 hoặc −140 tại t16, policy yêu cầu chuyển 50 ở t17. Cả hai lần chuyển 30 claim sang B, còn A 80. Số dư phân bổ residual bằng 0. Trường hợp đầu có INVALID_REDEMPTION_CAPITAL, trường hợp sau có NONPOSITIVE_FLOW_BOUNDARY_REQUIRES_NEW_SEGMENT. Không dùng hai kết quả này làm lợi suất hợp lệ. Đây là chuyển quyền nội bộ, không có bằng chứng tạo tiền hoặc rút tiền khỏi ví. Giới hạn hiện dùng principal trừ margin và hold với headroom toàn tài khoản. MAC cần kiểm biên trước và sau receipt, realized, UPL, phí, funding và correction theo owner, quyền dùng vốn ở B và restore. Giữ đối chứng P11 tại t15 trước funding.

### W-A và C-A · Kiểm chéo ba bên

Codex kiểm lại 76 ID của Claude trên từng bản cài trước C5 với JIT tắt. 28 ID bao phủ các lịch W-A ở trên, 48 ID kiểm 12 ca mới của Claude qua hai backend và hai thứ tự chân. Các ca mới kiểm buffer, gross, IM và MM tại ngưỡng cùng hai phía ±0,01. Ngoài NAV và vị thế, kiểm đúng danh sách timestamp và lý do từ chối, gross và free_after_im khi có oracle, tổng phí, funding và residual. Không cộng lại 28 ID.

Hai JSONL thực thi của AG trùng SHA256 d7610bc27523. Cả 16 hàng trên từng vai trò khớp lịch vị thế, gross và NAV qua bảy bar. Oracle phân số Claude c19bd1078bcb và lịch tồn kho độc lập của Codex khớp cả tổng phí và funding. Từ chối đúng chân C/E/H/B tương ứng. Không suy ra quyền khóa vốn trên lệnh đang chờ hoặc atomic thực tại sàn.

### W trước C5 · Đối chiếu theo ID

Hai vai trò có cùng 4.255 ID phân biệt theo module và tên test gồm cả tham số. Ngoài 814 ca ban đầu có 1.991 shared, 298 package và 1.152 BAR1M. Trong đó 4.254 đạt trên ELF 1c6702be. Lượt package đầu thiếu tools/q121_runtime/package16.py trong sparse checkout. Đã chạy riêng đúng ID PEP517 từ cây đầy đủ trên hai bản cài. Ca BAR1M đòi native trước nâng cấp đã skip trên native hiện hành, chạy riêng cùng ID với ELF 0.4.5 (99a644fb) và xác nhận từ chối trước khi tạo owner. Log lỗi và skip được giữ. Chỉ kế thừa trong phạm vi artifact và JIT tắt, chưa bao gồm sửa STP và C5.

### C5 · Rà lại 61 lỗi môi trường trên ELF trước sửa

Codex lấy chính 61 ID từ tiers-env-old-elf.log của Claude. Hai bản core c39ecf5c dùng ELF 1c6702be và tắt JIT. Mỗi bản đạt 43/43 FX với fixture capture tổng hợp của tests/liquidity_q121165/conftest.py và 4/4 sampler continuation với cmaes 0.12.0 từ R021. So 121 tệp capture theo tên và nội dung, không có sai khác. Không suy ra môi trường trùng uv.lock.

14/14 ca ownership U09 đạt trên source W c8d8c4b, chạy tuần tự và ghim package, extension, SHA256 trước import, gồm kiểm tiến trình con có SIGINT. Test cưỡng chế origin src/quantbt nên không cộng 14 vào số ca installed. Các log lỗi ban đầu vẫn được giữ. Lặp lại với native sau sửa trước khi kết luận hồi quy C5. U02 dùng hồ sơ pilot riêng.

### U02 và rollback theo tài khoản

Ca U02 kiểm payment thực và correction trên fixed lots đã đạt một lần mỗi vai trò trên core c39ecf5c, ELF 1c6702be. Bản test trong cây gốc và W có cùng SHA256 91c1c216cfac15224d4f824e8aeb10d522f679ededd0dc9e55a340cef3c185b2. Đọc tại chỗ hồ sơ pilot lưu sẵn, gồm review v3 d3e23e4f và ba ZIP tháng 01/2022 của spot, perpetual và funding. Test tự đối chiếu archive, checksum, CSV và thông tin review. Đây là ID còn lại sau 61 ID môi trường, không thay thế nghiệm thu nguồn HMD hoặc chạy lại toàn bộ pilot.

C5 có ba thứ tự giá đầu 92, 93, 94. Với 1 lot đầu và 5 lot tiếp theo ở 93, hai lần bán tại 97 mỗi lần đóng 3 lot. Lần bán thứ hai còn mở short 2. Phần lãi chính xác mỗi lần là 12,5 hoặc 12 hoặc 11,5. Làm tròn ties-to-even cho 12 ở cả ba trường hợp. Khi cả hai lần đóng đều do ứng viên mới xử lý, kỳ vọng cash 1.016 sau bốn phí 2, NAV 1.010 tại mark 100, IM 40 và MM 10. Với checkpoint đã ghi lãi lần đầu, giữ nguyên khoản đó và chỉ dùng luật runtime đích cho phần sau.

Trên ELF cũ, kiểm lại 24 packet qua hai vai trò, bốn mốc 2, 12, 22, 32. Cash lần lượt theo giá đầu là 1.018, 1.016, 1.014, NAV là 1.012, 1.010, 1.008. Các tổng này khớp posting cũ và xác nhận độ lệch ở hai biên. Không coi đọc lại đúng sai số cũ là đạt oracle mới.

### W-M2 và kiểm chéo sau ghép 8a3a218

Đã kiểm cùng 65 ID trên hai XML của AG gồm 32 biên giá đóng, 14 biên thu hồi vốn, 11 shared và 8 atomic. Đây là kiểm ghép, không cộng vào số ca trước. Codex chạy lại 13 ca W-M2 và 24 ca đổi debit thành credit hoặc chiều ngược lại và hiệu chỉnh về debit 40, tại receipt 14/16/20 và quyết định chuyển 15/17. Cả 37 đạt trên mỗi bản cài. Principal chuyển 30, hai claim còn 80 và 30. Tổng phí 6, chỉ còn một bill revision 1, residual bằng 0. Return dùng vốn kinh tế đã điều chỉnh và không hợp lệ khi vượt biên vốn. Không suy từ P11 rằng một alpha âm vốn được cô lập khỏi phần còn lại của tài khoản.

Trên ELF 1c6702be, Codex tái hiện 8/32 ca AG-BAR đỏ đúng hai hướng, hai nhánh và hai feedback tại giá ngoài tốt hơn. Đã ghim SHA256 f1245fb78f06 của expected v2 trong bản kiểm local. Giữ 24 ca đối chứng và chưa nghiệm thu sửa.

Trong 28 ca bổ sung Claude báo, đã khôi phục parity dossier CLI khi tiến trình con dùng cùng core, cùng hai ca sampler có cmaes R021, 3/3 mỗi vai trò. Ca weekly score đọc được review và packet gốc tại bản sao độc lập với tools W, nhưng dừng trước khi nạp kết quả vì request 117 lưu 8709cef4, dựng lại 8d0d43fd. Không thay đổi hash để vượt guard. Các mục này độc lập với nhóm 62 đã đối chiếu trước.

### Score 117–118 và AG-BAR-DUST trước join5

Codex dựng lại từng request với cả tools và source 9811096. Cả hai đúng SHA256 8709cef4… của intent. Trên hai core cài đặt, byte duy nhất thêm vào là trường business_response_plan null cùng dấu phẩy (30 byte). Giữ nguyên intent, packet và hash lưu trữ. Chỉ test continuation của weekly score chiếu về định dạng cũ. So toàn bộ trường native và order cũ cùng observation giữa hai bản family lưu và generic chạy thật. Kiểm riêng phần mở rộng, từ chối kế hoạch phản hồi kể cả rỗng, thiếu trường hoặc thêm trường lạ, giữ clock trong digest. Không chứng nhận context tạm, work counters hay audit mới từ score cũ. Lưu lỗi trung gian mismatch surface và hai XML cuối 7/7 mỗi vai trò trên ELF 1c6702be. Cần kiểm lại trên join5.

AG-BAR-DUST r2 trên cùng ELF có đúng 6 xanh và 2 đỏ mỗi vai trò, khớp ID và trạng thái XML độc lập. Hai ca đỏ là bán gặp mua của chính chủ với bước quote 2, cả hai feedback. Chiều ngược có guard định giá lại của SELL, không dùng làm bằng chứng đối xứng.

### BAR1M quote exact và kiểm kê 98 ID trước join5

Codex chạy lại v4c của Claude trên ELF 1c6702be, cả hai bản cài có 782 xanh và đúng 202 đỏ theo từng ID rules_differ trong 984 lượt. V4c đã điều chỉnh sau khi quan sát kết quả. Không tính là oracle mù. Bộ riêng one-touch có đáp án viết tay khóa trước, 54/54 mỗi bản gồm 18 đối chiếu mô hình và 36 lượt thực thi. Một revision chỉ thử ở điểm chạm hợp lệ đầu tiên có thanh khoản trong phút. Lot lẻ không thanh toán được ở điểm đó phải chờ phút kế hoặc revision mới. Không suy ra quy tắc của sàn. Giữ lỗi thu thập touch4 thiếu module oracle, đã chạy lại đủ phụ thuộc ở touch5.

Codex đọc lại SHA và log C5 của Claude. Lô 011 dùng hai phần a/b sau khi tách xung đột import, giữ hai lượt lỗi thu thập riêng. Kết quả 18.575 đạt, 81 thất bại, 17 lỗi, 25 bỏ qua. Khớp đủ 98 ID và lô trong bảng 06cce07e. Trong đó 66 ID nằm trong đối chứng env61, U02, CLI3 và continuation trên nền cũ, gồm cả ca cần source. Chín ca Claude báo xanh khi bổ sung tệp cần kiểm lại độc lập. Còn 22 lệch nguồn niêm và một ca đường dẫn. Hai manifest account và calendar đúng hash nhưng 17 và 3 tham chiếu tuyệt đối có thư mục cha khác vị trí hiện tại. Giữ guard đọc tệp cùng thư mục. Chưa cộng bất kỳ lượt chạy bổ sung nào vào kết quả gốc.

### join5 · So theo ID trên hai bản cài

Native wheel bbf684f1c5e7f88006f5034cdeac88ab56f0a01582d7f8d934d52ba4974f6a80,
ELF 506764110b48aef10c0b3a4b9b3cd0c31104a1a040c0acb9416cddab5271cbf2.
Codex kiểm nguồn import, ID, trạng thái và vai trò core. Mỗi cột là số
ca trên một bản cài. Các bộ bổ sung có giao nhau, không cộng thành số
lỗi độc lập.

| Nhóm | Đỏ trên ELF cũ | Đạt trên join5 |
|---|---:|---:|
| bands2 | 0 | 32 |
| c5-extra | 0 | 68 |
| c5-f9 | 6 | 20 |
| c5-pair | 61 | 189 |
| cbv3 | 424 | 1.240 |
| cbv3b | 90 | 320 |
| dust | 2 | 4 |
| priority | 28 | 48 |
| seed052 | 12 | 24 |
| Tổng chín nhóm | 623 | 1.945 |

Ngoài bảng, v4c đạt 984/984 gồm 202 từng đỏ. One-touch 54, AG-BAR
32, AG dust 8, W-M2 37, CLI và sampler 3, score 7 đều đạt trên mỗi
bản. V4c là hậu kiểm. [Giả định BAR1M](bar1m.md#c-b--quy-tắc-đã-kiểm-trên-native-50676411).

Đợt accept5 ban đầu có 11/15 lệnh thành công và bốn lỗi khi kỳ vọng
đọc chéo ELF. Follow5 cũng dừng ở cùng guard sau khi kiểm U02 và env61.
Không đổi trạng thái các lượt bị chặn. [Nghiệm thu riêng điều kiện
restore](other.md#c5--khôi-phục-tài-khoản-danh-mục-trên-join5) kiểm lại
từng chiều. Với checkpoint BAR1M, log Claude 5ad81362 ghi 192 lượt
mỗi chiều. 168 lượt khớp hành vi thư viện đích, 24 lượt giữ hành vi
nguồn từ C4. Phép so này kiểm chuỗi fill, không chứng nhận toàn ledger.

Trong 98 ID C5, 66 có đối chứng bổ sung gồm 14 ca bắt buộc source.
Thêm chín ca trên cả hai core khi cung cấp bản sao đúng 2.792 tệp
SHA256 b279724e của danh mục. Kiểm tại W 8a3a218 với source và tools
từ Git archive, giữ nguyên bản niêm. Còn 22 source khác bản niêm và
một ca gắn đường dẫn. Đây là phân loại của C5. Chờ so toàn bộ B–D
trên join5 và kiểm lại hợp đồng tích hợp ở W.

### Phân loại 23 ID còn lại của C5

Hai bản cài dùng ELF 50676411. Giữ nguyên các lỗi của lượt gốc và
đối chiếu đúng tên từng node. 22 ca kiểm ràng buộc nguồn chỉ có ý
nghĩa với đúng phiên bản ghi trong hồ sơ. Khi chạy trên nguồn W mới,
phải giữ kết quả từ chối nếu nguồn thay đổi.

| Nhóm | Ca mỗi vai trò | Đầu vào đã xác minh |
|---|---:|---|
| Controller | 20 | 9e53080 khớp 812 tệp native và Python, 11 tệp hỗ trợ, wheel lưu 65163304 và manifest điều khiển |
| Archive | 1 | 5ef9dc4 khớp ba tệp codec, năm identity và hồ sơ 128 node |
| P-EXEC | 1 | d6ed2fb khớp 899 pin từ entry, kèm helpers 9fdc13c |
| Visual | 1 | Chạy lại trực tiếp với ba manifest và 21 thành viên giữ nguyên byte |

Để tái kiểm 22 ca, dùng bản sao tách biệt từ cây ghép, giữ nguyên tệp
test hiện hành và chép đúng từng tệp từ commit nguồn vào vị trí tương
ứng trong bản sao. Kiểm SHA trước và sau. Không thay pin. Không dùng
kết quả kiểm nguồn để chứng nhận replay tài chính. Lần đầu dùng 812
tệp mà thiếu bộ hỗ trợ chỉ đạt 19/20. Lần dùng 899 pin P-EXEC với
codec mới bị chặn ở packets.py. Hai lỗi vẫn có log.

Với visual, cả hai vai trò ban đầu có 58 đạt, một lỗi thư mục cha.
[Reader lưu trữ](../../../tools/q121_runtime/apf166_visual_inputs.py)
chỉ đổi tiền tố workspace khi digest manifest thuộc ba bản ghi sẵn và
đường dẫn vẫn thuộc đúng thư mục packet. Chỉ mở tệp cùng thư mục
hiện tại rồi kiểm SHA của thành viên. Không truy cập vị trí cũ.
[Bộ visual](../../../tests/q12116/test_joint_visual_inputs.py) đạt 62/62
mỗi vai trò gồm ba ca mới với đối chứng sai digest, sai packet và
đường dẫn thoát thư mục. Không suy ra mọi manifest tùy ý đều di chuyển được.

### Ghép thử W 8a3a218 và P0 019fdfc

Cây 3ac368b02c8a922988f218d4daa18a120153e3b9 được tạo bằng index
riêng từ nền c332b52. Không di chuyển nhánh W. Đối chiếu toàn bộ
blob và mode với hai nhánh. Chỉ implement.md cùng thay đổi, kiểm
từng dòng của hai bản theo thứ tự sau ghép. Rust eac37a18 khớp đủ
622 tệp dùng dựng join5. Source Python 5eeb9694 và đầu vào đóng gói
khớp a4be5a8. Dùng lại hai core cùng SHA wheel c39ecf5c từ bản
trực tiếp và sdist 523ee1d2 cùng ELF 50676411.

Codex so SHA của 37 tệp test với cây ghép, đối chiếu 861 ID riêng
biệt giữa hai JUnit. Mỗi bản 861 đạt, 29 cảnh báo, không skip.
Bao gồm test_p0_*, R017, R022 partial, R025, R027, margin observation
và bảy tệp bổ sung. Lượt đầu thiếu reference khi thu thập, lượt kế
thiếu profile Binance ở hai ca maintenance, 859 đạt. Lượt cuối lấy
cả reference và policy từ cùng cây Git. Giữ log của cả ba lượt.
Không dùng kết quả này làm chứng nhận toàn bộ R025–R036 hoặc làm kết
quả chạy trên W sau ghép. Sửa visual 4ca6ce9 có hồ sơ riêng.

### R035 · Đối chiếu 51 route trên cây thử

Codex so AST của `QuantBTEndpoint` tại tree `3ac368b02c8a922988f218d4daa18a120153e3b9`
với danh sách v10 (SHA256 `e71da7b0e6f36cdfd8bf3193470d3ce5167ce021edd455a437bffc0e0c50ff9d`).
Cả 51 tên và thứ tự khớp. Giữ 30 GREEN và 9 SUPPORT_NO_LEDGER làm chỉ mục lịch sử.
Không tự động kế thừa kết quả từ ELF cũ. Với 12 GREEN_PARTIAL, bảng dưới chọn
89 ID phân biệt trong 861 ID đã kiểm của từng bản cài join5. Không cộng thêm lượt.
Hai bản cài khớp tập ID, không bỏ qua ca nào trong nhóm này.

| Route và số ID được chọn | PASS trên cây thử | OPEN hoặc loại khỏi công bố |
|---|---|---|
| prepare_reactive_walk_forward 5, walk_forward 6, train_test_split 8 | Funding, biên vốn và liquidation theo từng lịch R022 | Không suy rộng reserve đang chờ, optimizer hoặc chứng nhận môi trường locked |
| options 7 | Admission theo IM, gồm thay đổi phí ở biên vốn | Công thức riêng của venue |
| arbitrage 49 | R022 và R027 kiểm biên vốn, wick và từng họ package, gồm cả từ chối cấu hình không tương thích | Best effort có thể hở chân. Nautilus có thể âm equity sau admission mà không thanh lý |
| alpha_portfolio 3 | Đo breach và từ chối mandate không hỗ trợ | Không xác nhận cưỡng chế liquidation |
| full_report 7, metrics 3, show_metrics 2 | Tỷ số theo kỳ và ngày, closed outcomes trên full_report. Hai ID daily dùng chung cả ba route | Không suy rộng closed outcomes sang mọi view hoặc khoảng thiếu mark |
| nautilus_validation, nautilus_bracket_orders, nautilus_dca_grid mỗi route 1 | Short 50 tại 100, close 114 và 115 cho equity 298 và 248. Chỉ 115 phát cảnh báo MM | Không cưỡng chế IM hoặc liquidation. Dùng để đối chứng hành vi, loại khỏi claim margin |

Lưu bộ chọn, SHA của XML, route và ID tại `.maturin/p0/r035/review.json`,
SHA256 `30d222e726e0f502362deb67e4d673cf24cd034aa29f30acbe984b9b9d22e495`.
Tái kiểm bằng `python3 -B .maturin/p0/r035/check.py` khi vẫn còn v10 và mergedFull.
Nếu nguồn mất hoặc phụ thuộc thay đổi, RERUN phần chịu ảnh hưởng trên W.

### Đối chiếu oracle shared V2 và guard nguồn

Trên fa6e251 + join5, Codex và Claude chạy riêng cùng oracle
`3ba95d8eb4400c49a0be591215918602a508434ac49b7b2ea178361076bcda8c`,
cùng đạt 57/57. [Bản trong repo](../../../tests/q12116/test_p0_release_v2.py)
chỉ thay import helper. Khi ưu tiên cây thử cũ, hai ca thiếu module.
Sau khi ưu tiên đúng thư mục test, 99/99 đạt gồm 57 ca trên và 42 ca IOC
nhiều mức. Không cộng lượt hoặc suy rộng kết quả sang mọi lịch.

Với 76 tệp guard, Codex đối chiếu log của Claude cho 623d6d9 và fa435ae.
28 tệp đạt ở ứng viên, 2 timeout chờ kết quả riêng, 46 tệp có cùng
131 FAILED và 60 ERROR. Sau khi chuẩn hóa tên clone, 10 tệp cùng thông báo.
36 tệp còn lại cùng thông báo sau khi loại đúng hai tên Rust thêm trong
danh sách lệch nguồn, exact_basis.rs và exact_basis_tests.rs.
Chưa có quyền đổi pin và chưa công nhận 191 ID này. Không chuyển kết quả
sang fa6e251 khi chưa kiểm tác động thay đổi shared account.
Bản ghi `.maturin/p0/ack19/guard.json` có SHA256
`ffa4487b1bf9a20b41fee2b7bebe639c2add935b322b8f9070d7da759d5dc813`.

### W b8c1be6 · Kiểm độc lập bản cài và quay lui

Codex kiểm ghép f4832cf và 30d4d88 theo từng blob và thứ tự hai phần
nhật ký. Tree 045a8cd1b54142c1b218d90fe50e5e6ea01cda70. Rust trùng
019fdfc. Gói kiểm có 45 tệp test, gồm đối chứng streaming từ 5bf35e0.
Lượt đầu thiếu helper upgrade/causal_bb_session.py ngoài package, 12 ca
không nạp được. Giữ XML này. Bổ sung helper từ đúng W, giữ nguyên danh
sách test và chạy lại toàn bộ. Hai bản cài đạt cùng 1.128 ID, không bỏ
qua. Có 29 cảnh báo mỗi bản. Đã kiểm nguồn import, 901 tệp mỗi wheel và
cùng ELF. Phạm vi riêng của 32 ca firm quote ở [ACK23](arbitrage.md#firm-quotes-and-the-cash-needed-before-each-leg).

| Artifact | SHA-256 |
|---|---|
| Wheel trực tiếp và dựng từ sdist | e1159a92ce1a5518af442351f00ccb2e0a0dab605cea955422c8044143929e8b |
| sdist | 4b8b7ad40dd390057b05909c22778f54489109ab654ea4e892888e0e3316e53c |
| ELF join5 | 506764110b48aef10c0b3a4b9b3cd0c31104a1a040c0acb9416cddab5271cbf2 |
| Mô tả ABI | c7e873e3463c3f6ab7833218a02a403eb51f186e051c6e6a7827feecf54b2d5e |

[AccountSession](other.md#c5--khôi-phục-tài-khoản-danh-mục-trên-join5)
khôi phục 24 checkpoint mới. Quay lại core và ELF 1c6702be ban đầu đọc
12 checkpoint cũ và tái tạo cả sai lệch trước sửa. Cùng ABI không cho
phép thay thế runtime giữa phiên. Các tier và guard lịch sử vẫn ghi riêng.

### Claude · Đối chiếu riêng guard và các lô b.000–012

Hai tệp guard chạy lại sau timeout cho cùng hai lỗi setup E04 và một
thất bại E05 trên fa435ae và 623d6d9. Codex so ID và nội dung sai khác
liên quan hai đường dẫn Rust exact_basis. Tổng 194 ID đỏ trong 48/76
tệp, 28 tệp xanh. Đây là đối chiếu lịch sử, chưa tái ghim guard.

Trên join5, 13/27 lô đã có JUnit với 11.535 ID khác nhau, 11.466 đạt,
52 thất bại và 17 lỗi. Đối chiếu từng ID với 98 ca cũ của Claude cho
thấy 43 thiếu cấu hình FX, 14 thiếu chứng cứ nguồn native, 4 thiếu
metadata cmaes, 5 thuộc nhóm lệch nguồn đã niêm và 3 thiếu tệp.
Phân nhóm theo bảng lịch sử, không suy ra mọi nguyên nhân hiện tại giống
trước. Không thay kết quả bằng các lần chạy riêng. Lô b.011 (2.156 ID)
trùng thời gian đổi W qua b8c1be6 và 31b3249 nên cần chạy lại cố định.
Đây là số liệu theo lô, không chứng nhận một commit chung.

### ACK24b · Đối chứng chéo AG và Claude trên hai bản cài W

Codex chạy lại cùng 1.582 ID trên hai bản ACK22. Mỗi bản đạt 1.581,
cùng một ca đỏ của fixture V6. Không cộng hai vai trò hoặc gộp với ACK22.

| Hồ sơ | Kết quả mỗi vai trò | Phạm vi |
|---|---:|---|
| AG V3 | 800/800 | 400 lịch hai phía, mỗi lịch hai policy. Codex kiểm quyền tại tick nhận, tính riêng phí, cash và funding Decimal cho lịch nhận. V1 nhận 162, V2 nhận 196. |
| AG V5 | 7/7 | V2 kết hợp maintenance, bracket, FOK và STP trên từng fixture. |
| Claude amend | 16/16 | Giữ quy tắc từ chối replay V2 nếu gửi amend sau khi biết lệnh kết thúc. Native từ chối amend, không phát sinh fill. |
| Claude BAR1M | 728/728 | 588 ca gap và OCO, 140 ca đổi phần sau điểm rẽ. Long spot hai phút, biết volume theo phút, không phí. |
| AG V6 r4 | 30/31 | Cùng ca minus1-5leg_sells_first. Giữ kết quả gốc và [đối chứng signed](arbitrage.md#signed-opening-balances-in-a-replay) riêng. |

Đã đọc lại 91 hash trong manifest AG bad4e5c1. V3 r1 và r2 có 402
và 157 ca đỏ. R3 đã sửa cả oracle và giá của tranche thứ hai để thực
sự chạm limit. Không xem đó là 402 lỗi runtime đã sửa.

### ACK25–26 · Chạy lại trên đầu vào cố định

Đến b.014, 15/27 lô của Claude có 12.525 ID, gồm 12.456 đạt, 52 thất
bại và 17 lỗi. Codex so từng ID và kiểm lại riêng 69 ca chưa đạt. Lượt
này dùng nguồn W b8c1be6 và cặp ACK22, không sửa kết quả ban đầu.

| Nhóm | ID trong 69 ca | Bằng chứng mới |
|---|---:|---|
| U09 | 14 | Đạt 14 trên source, kiểm trước import và xác nhận đúng đường dẫn extension và SHA. Hợp đồng bắt buộc source. |
| FX, sampler và U02 | 48 | Đạt 48 mỗi wheel. 43 ca capture FX có 121 tệp mỗi vai trò, 4 sampler với cmaes và một U02 với đầu vào lưu trữ đã so hash. |
| Hồ sơ thiếu tệp | 2 | Đạt trong 9/9 mỗi wheel khi cấp bản sao khớp 2.792 SHA. Bảy ca khác thuộc roster rộng hơn. |
| Ràng buộc nguồn controller | 5 | Nằm trong 20 ID từ chối trên nguồn W. Cùng 20 ID đạt trên nguồn lịch sử đã niêm. |

Giữ hai lần thử thiếu đường dẫn fixture FX và thiếu examples cho U02.
Bổ sung đúng fixture và examples từ Git, giữ nguyên mã kiểm. U02 dùng
giá và rate đã lưu với clock mô hình. Không suy ra clock nhận của sàn.

Đối chiếu controller dùng cùng hai bản cài, cùng test W, cùng hồ sơ.
Nguồn dùng cho guard từ 9e53080 khớp 823/823 pin. Nguồn W khác 421
pin. Kiểm riêng lý do từ chối của từng ID, gồm thay đổi hình dạng nguồn
và sai định danh bản dựng. Kết quả chỉ xác nhận guard hoạt động. Không
dùng hồ sơ cũ để chứng nhận controller W, không sửa pin hay bỏ guard.

### ACK29 · Phạm vi rà soát nguồn W sau ghép

W 977234f670c8b9dd67f07fbd4e6e245670e45e13 có tree
da723a549d7ec3bbb6e34d22036ef3abc527dded. Đã so từng blob từ hai
cha 31b3249 và 76afea6 với nền 30d4d88, kiểm thứ tự cả hai nhật ký.
So với b8c1be6, chỉ đổi test, tài liệu và plan. Sáu phạm vi src, rust,
contracts, pyproject.toml, uv.lock và MANIFEST.in trùng nhau.

So SHA256 từng tệp từ 4e817a94 (1.507 tệp) tới a4be5a8 (1.543) và W
(1.545). Đợt đầu 257 đường dẫn, đợt sau 25 Rust và ba Python shared,
15 đường dẫn giao nhau, tổng 270. Danh sách 269 src/rust của Claude
khớp tập tương ứng. Đường dẫn còn lại là
`contracts/generated_public_api_inventory.json`. Danh mục thêm
`LinearPackageArbSpec` như export công khai và cập nhật digest của
`__init__.py`. Trình tạo chạy với `--check` khớp cả JSON và Markdown.
Đã so từng tệp src thay đổi với bản cài trực tiếp ACK22. Kiểm kê byte
không thay thế việc duyệt logic từng thay đổi. Giữ nguyên pin hiện hữu.

### ACK27, ACK28 và ACK34 · Tách lỗi đầu vào khỏi kết quả hành vi

- ACK27 chạy lại b.011 trên nguồn W b8c1be6 + join5, khôi phục tệp
  đầu vào thiếu theo manifest. Hai ca census trở lại xanh. 2151 đạt,
  2 thất bại và 3 lỗi ở controller. Giữ nguyên năm chặn, không cập nhật
  pin để làm xanh. Không suy rộng sang các lô chạy sau.
- ACK28 trên ACK22 + join5 có 1586 ID đạt trên mỗi bản cài. Gồm 980
  ca phí, 2 từ chối coin, 12 ca lệnh chờ, 588 futures long và 4 từ
  chối bracket short. Từ chối đúng không chứng nhận hỗ trợ short.
- ACK34 xác minh 51 hash bàn giao queue1226_next của AG. Chạy lại trên
  ACK22 + join7 cả 100 ID mỗi bản cài, gồm 37 V6 signed, 31 atomic
  thiếu thanh khoản và rollback, 32 reserve V2. Không nhân đôi số ca.
