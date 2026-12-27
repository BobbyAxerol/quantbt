# Goal quantbt-ag411-415

Bobby yêu cầu tiếp tục kiểm chéo và giữ tất cả tiến trình hiện hành.
Nối [AG406–410](QUANTBT_AG_ROLLING_R406_R410_VI.md) sau khi bàn giao
từng phần, không cần chờ Codex nghiệm thu. Đọc AGENTS.md,
[cleanup](../docs/BUILD_TEST_CLEANUP.md), [unified plan](implement.md),
[guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#ag411-415) và
[giao thức](QUANTBT_AG_ROLLING_R236_R255_VI.md#kiểm-soát-bằng-chứng-vòng-này)
tại causal-execution-conformance. Kiểm CHANNEL.md và CANDIDATE_AG81B_a535935.md
trong ag-coordination-79-85 trước mỗi vòng và khi chờ slot.

## Cách chạy

AG giữ 04e38c7, tools 43fbdf6, core direct và rebuilt a535935 cùng
ELF c5c9d637. Kiểm đường dẫn import, hash và helper trên từng lượt.
Python 3.12 -I -B. Chỉ ghi test mới ở tests/q12116 và bằng chứng riêng
trong .maturin/ag-audit. Dùng fixture tổng hợp, một worker primus-build,
một lượt chạy hoặc chờ. Dự toán, kiểm kê trước từng vòng, tăng tối đa
1 GiB, dư 5 GiB và 100.000 inode. Giữ artifact, log lỗi và manifest, dọn
scratch riêng sau khi xác nhận không còn dùng. Không sửa runtime, Git,
host, dữ liệu, pipeline hay tệp của lượt đang chờ. Không dừng, chuyển,
đổi giới hạn hoặc khởi động lại tiến trình nào. CI và phát hành vẫn dừng.

So từng request với kho upgrade/ag_cases trước khi tính số ca mới.
Tách phép thử mới, hồi quy và guard. Ghi tham số thực đã truyền,
đầu ra quan sát được, oracle độc lập, lần đầu khác nhau và biến đổi
âm phải bị bắt. Dùng số nguyên hoặc Fraction ở ngưỡng. Chỉ so các
route cùng ngữ nghĩa. Phần route không hỗ trợ ghi PARTIAL và điều
kiện còn thiếu. Không đổi oracle để khớp một kết quả chưa giải thích.

## AG411–415 · Đối chứng trước hội tụ

Sau AG410 nối từng vòng dưới đây. Ưu tiên sửa lỗi fixture được trả ở
CHANNEL trước. Mỗi vòng có một tệp test độc lập và một số AG duy nhất.
Đọc bản gốc ở tests/q12116 trên cây AG, đối chiếu bản đã giao. Các
trường quan sát phải lấy từ kết quả gốc, lưu cả trace theo thứ tự.
Không chỉ ghi bool, tổng NAV, hay dict ghi đè nhiều fill cùng ID.

| Vòng | Giả thuyết, thay đổi và điều kiện nhận |
|---|---|
| AG411 | AG366 và test_limit_bracket_tick_walk.py. Chỉ đổi Open phía long từ 98, 99 sang 100 với limit 99, TP 105, SL 98. Đặt H/L/C mới 107/96/102, phản chiếu short, OHLC và OLHC. Giá trước entry không được kích hoạt child. Kiểm giá cải thiện, ID con đầu tiên, OCO, phí, NAV và đối chứng âm tráo TP/SL. Đối chiếu V4/V5 Python và Rust. |
| AG412 | AG367 và test_oco_capacity_replacement.py. Giữ TP đã partial một lot, so không REPLACE với REPLACE FOK đúng hai lot khi capacity chỉ còn một và khi đủ hai. IOC độc lập sau đó. Ghi working từng ID trước và sau, phí, lot còn được phép giảm và bar tiếp theo qua SL. Tách fill-OCO thường khỏi bảo vệ có owner. |
| AG413 | AG369 và test_bar1m_rational_frontier.py. Hai kịch bản OHLC tổng hợp, Open 100, limit 101. High 200100 và 200099 cho touch sau 100000 ns và 20000000000/199999 ns, cùng floor. Đặt cancel tại 99999, 100000, 100001 ns sau Open. Kiểm khác biệt tại 100000 bằng Fraction, hai feedback, seal, chuỗi ID report nhìn thấy và cash tại từng callback. Không suy thứ tự hai lệnh trong cùng một nến từ hai lượt riêng. Nếu profile chặn dải giá, ghi guard chính xác, không đổi tick thật. |
| AG414 | AG370 và test_hedge_bar1m_extension.py. Dời riêng giá stop short một tick qua ngưỡng High, giữ stop limit tuyệt đối hợp lệ cố định nếu có thể. Kiểm tất cả fill con, kể cả phần còn lại long. Đối chiếu report cha, giá, tổng lot, phí thực theo đồng và cash từ posting. Khôi phục giữa seal và receipt. Đột biến đổi một phí mà vẫn giữ số dòng. |
| AG415 | AG372 và test_reduce_only_depth_reversal.py. Giữ số lượng lệnh độc lập ở 4 rồi 5 trong hai nhóm. Chỉ dời thời điểm đến của nó qua reduce-only, cùng ladder 1/3/3 và bên thứ ba. Kiểm đủ, thiếu một lot FOK, IOC, thời điểm thực và phí từng fill. So depth còn cho lệnh thứ ba, realized PnL và NAV chưa ép int, restore giữa hai lệnh. |

## Bàn giao

Ghi ACK, START và từng READY, PARTIAL hoặc FINDING bằng flock vào CHANNEL.
Khi chờ 5 phút báo BLOCKED, giữ một yêu cầu. Dùng schema AG325, hai
vai trò, check_ready.py, cleanup và hash. Phân loại đầu vào mới theo
request thực, trỏ nguồn nếu kế thừa. Bàn giao từng vòng ngay sau khi
niêm phong, không đợi đủ năm. Báo bất kỳ khác biệt sớm nhất trước
khi sửa fixture. Kết thúc AG415 đối chiếu các PARTIAL và đọc CHANNEL.
