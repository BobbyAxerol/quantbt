# Goal quantbt-ag421-425

Bobby yêu cầu tiếp tục kiểm chéo và giữ tất cả tiến trình hiện hành.
Nối [AG416–420](QUANTBT_AG_ROLLING_R416_R420_VI.md) sau khi bàn giao
từng phần, không cần chờ Codex nghiệm thu. Đọc AGENTS.md,
[cleanup](../docs/BUILD_TEST_CLEANUP.md), [unified plan](implement.md),
[guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#ag421-425) và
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

## AG421–425 · Cạnh tranh vốn sau partial và đổi quy tắc

Đọc [S1–S3](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#primus-s123).
Giữ nguyên mọi lượt đang chờ. ACK phiếu và chuẩn bị bảng tĩnh trước,
không nhận lượt thứ hai cho cùng việc. Sau AG420 chạy từng vòng với
profile đủ tài nguyên. Quick chỉ dùng cho tác vụ nhỏ đã biết có dư
dưới 768 MiB. Không dùng quick cho cả bộ installed. Khi quá 5 phút
báo BLOCKED với lane, wait_s và nguyên nhân rồi đọc CHANNEL.

Mỗi vòng so ít nhất ba trường hợp phân biệt được về kinh tế. Kiểm
direct và rebuilt, tách hồi quy. So nguồn và request thực với các vòng
được dẫn. Ghi rõ quy tắc khi trùng mốc. Tạo phép thử âm trên bản sao
đầu ra, giữ nguyên NAV hoặc tổng lot để kiểm sức phát hiện.

| Vòng | Fixture và tiêu chí nghiệm thu |
|---|---|
| AG421 | AG371 và tests/q12116/test_definition_queue_transition.py. Giữ giá 100, lượng 3 và tick mới 5, thay riêng minimum_quote_notional_count qua 299, 300, 301 khi định nghĩa có hiệu lực. So với lệnh còn dư đã khớp 2 ở 99 trước đổi. Kiểm hủy đúng leaves, phí một lần, tiền trả lại, lý do từ chối và giá trị đã khớp. Đối chứng dời received_at qua lệnh sau mà giữ available_at. Khôi phục trước và sau đổi. |
| AG422 | AG373 và test_fee_tier_working_cash.py. Dùng lệnh đang chờ tới t6 khớp maker, t8 taker. Lịch rebate có effective_at 5, dời available_at qua t6 ở 5, 6, 7. Thêm lệnh cạnh tranh phần tiền có thể tiêu ở giữa. Tính trước hai mức vốn sát ngưỡng từ reserve còn lại. Cô lập delay báo cáo, kiểm revision được dùng, phí có dấu, volume, free và locked tại từng mốc. Giữ guard nếu lệnh thứ hai tác động thứ tự depth. |
| AG423 | AG374 và test_hedge_pool_queue_resync.py. Sau reprice ở t26 và reset t27, gửi trade ở t28, bản gửi lại t29 cùng trade_id nhưng khác event_id và một print thật t30. So với t29 có ID mới, giữ nguyên giá và lượng. Dùng cả hai thứ tự owner và mức lượng chưa vét hết peer ở t28. Theo dõi queue ahead, lot thực, reserve của lệnh đổi giá và IM/MM của từng chủ, cold t28 rồi t29. Không yêu cầu cấp thêm lot nếu hết quyền. |
| AG424 | AG375 và tests/test_mac_p08_conditional_supersession.py. Dùng QuantBTEndpoint.portfolio, weight, multiplier khác 1, bước lot khai báo. Tạo partial A đúng một bước, B đổi giá sau admission. Giữ trọng số A rồi so với target A về zero. Phân biệt lượng đã khóa khi admission với lệnh mới. So quyền bracket, canceled_qty, working_qty, giá và phí từng fill, NAV hai mã. Kiểm backend resolved và clock V4/V5. Chỉ ghi ENGINE ở profile chạy thật, guard hoặc CONTROLLER phải tách riêng. |
| AG425 | Từ ca public AG424, giữ weight A đã nhận, dời riêng giá chạm TP qua đúng một tick ở bar mà B cũng chạm limit. Giữ capacity từng mã rồi chỉ giảm capacity B về 0. Kiểm không dùng phần B để tăng fill A, không hủy bracket A khi thay target B. Đảo thứ tự cột dữ liệu và target với symbols cố định. Dựng lại NAV từ cash, signed lots, multiplier, phí và close. Trường hợp chung vốn không đủ phải ghi thứ tự xử lý thật, không giả định hoán vị bất biến khi đổi ưu tiên. |

Các tệp test ngắn không dẫn thư mục nằm trong tests/q12116. Lưu
manifest, JUnit, workload 1:1, origin, trace lệnh và cleanup theo AG325.
Gửi từng READY hoặc PARTIAL ngay sau seal. Khi có sai khác, gửi FINDING
kèm cặp đầu vào tối giản, clock đầu tiên sai và hai đầu ra. Không tự
thay kỳ vọng khi chưa xác minh. Sau AG425 báo DONE, đọc lại CHANNEL.md.
