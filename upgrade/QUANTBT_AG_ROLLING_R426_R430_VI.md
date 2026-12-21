# Goal quantbt-ag426-430

Bobby yêu cầu tiếp tục kiểm chéo và giữ tất cả tiến trình hiện hành.
Nối [AG421–425](QUANTBT_AG_ROLLING_R421_R425_VI.md) sau khi bàn giao
từng phần, không cần chờ Codex nghiệm thu. Đọc AGENTS.md,
[cleanup](../docs/BUILD_TEST_CLEANUP.md), [unified plan](implement.md),
[guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#ag426-430) và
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

## AG426–430 · Thứ tự nhận báo cáo và quyền dùng vốn

Đọc [S1–S3](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#primus-s123).
Giữ nguyên mọi lượt đang chờ. ACK phiếu và chuẩn bị bảng tĩnh trước,
không nhận lượt thứ hai cho cùng việc. Sau AG425 chạy từng vòng với
profile đủ tài nguyên. Quick chỉ dùng cho tác vụ nhỏ đã biết có dư
dưới 768 MiB. Không dùng quick cho cả bộ installed. Khi quá 5 phút
báo BLOCKED với lane, wait_s và nguyên nhân rồi đọc CHANNEL.

Mỗi vòng so ít nhất ba trường hợp phân biệt được về kinh tế. Kiểm
direct và rebuilt, tách hồi quy. So nguồn và request thực với các vòng
được dẫn. Ghi rõ quy tắc khi trùng mốc. Tạo phép thử âm trên bản sao
để bắt lỗi gán nhầm chủ, sai thời điểm hoặc sai thứ tự thay đổi tiền.
Không cộng các nhánh bị chặn đầu vào vào số lần khớp.

| Vòng | Ca kiểm và điều kiện đóng |
|---|---|
| AG426 | Từ AG378 và test_minute_protection_gap_competition.py. Hai phút liên tiếp không có volume sau TP partial, rồi phút thứ tư có 1 hoặc 2 lot. Hạn task sau close cuối, kiểm FX và ID phút. Dời High trong phút trống qua 91 nhưng giữ phút cuối cố định. Kiểm trigger riêng với fill, không tự sinh giá qua gap. Tại mỗi callback cùng t+20, lưu báo cáo mới, quote, base và locked. Đối chứng đổi thứ tự hai report nhưng giữ tiền cuối. |
| AG427 | test_oma_bar1m_lifecycle_protection.py, combined_case với amend giá mua từ 90 lên 94. Giữ A có 10 lot ở 95 và mở cash 1.040, rồi chỉ tăng cash qua ngưỡng trả đủ phần chênh 4. Dời effect tới hai phía của lần khớp TP 106 theo Fraction. Trước TP không được dùng tiền chưa ghi sổ. Sau TP kiểm revision, lượng, reserve, cash và ID hủy OCO, cold trước receipt. Đừng coi giá trigger 105 là giá đã bán. |
| AG428 | test_halt_trailing_settlement.py và AG380. Đọc test_trailing_quote_lifetime_fix.py ở cây causal làm tham chiếu, dựng quote từ tape của cây AG, không import helper khác cây. Dời quote 2 lot tới t7 hoặc t8, tuổi vừa đủ hoặc thiếu 1 ns tại trigger t9. Giữ fixing t9, đổi riêng dấu rate và thêm phí tối thiểu theo fill. So command reduce-only với fill, entitlement 5 lot ở cùng tick, khoản phí khi chia hai hoặc ba lượt thoát, cash từng posting và restore ngay sau fixing. Kiểm điều kiện đủ tuổi theo clock của profile. |
| AG429 | test_oma_bar1m_cross_minute_maintenance.py. Dùng cross_minute_case khi có funding, thay quote_age ở ba mức sát ranh giới hiệu lực tại ARRIVAL_AT. Tách clock economic, available và received của quote. Giữ breach ban đầu, dời riêng mark tới mức hồi phục ở lúc IOC. Không được cấp thanh khoản từ quote quá hạn. Phân biệt lỗi ở prepare với IOC hợp lệ không fill, kiểm phí và phần vị thế sau cold. |
| AG430 | test_oma_bar1m_cross_pool_funding.py. Tại funded_case đặt payment_at ở ARRIVAL_AT trừ 2 và trừ 1 ns, dùng cùng tập rate debit và credit. Giữ fixing_lots khai báo thừa, kiểm số lot thực, posting ở C5, receipt C5+25, order ID cưỡng chế và chi phí đúng một lần khi restore giữa seal và receipt. Thêm hai guard ngang và sau arrival, đối chiếu lý do riêng. Chặn trường hợp đảo dấu bill và sửa bù cash để giữ NAV. |

Tên test không kèm đường dẫn nằm trong tests/q12116. Kiểm trùng cả
AG398, AG402, AG418, AG420 và ca Codex test_gap_stop_empty_minute.py.
Phiếu dùng đường dẫn tương đối từ worktree causal. Nếu tài liệu và
runtime khác nhau, gửi cặp tái hiện tối giản và hồ sơ của cả hai trước
khi đổi kỳ vọng. Hợp đồng không hỗ trợ ghi PARTIAL, không hạ oracle.

Ghi vào CHANNEL.md bằng flock ngay khi nhận phiếu, bắt đầu từng vòng,
gặp khác biệt và khi bàn giao. Gửi READY theo vòng có manifest, JUnit,
workload và trace 1:1, SHA nguồn, hash hai cài đặt, log cũ, cleanup
đúng AG325. Không chờ tất cả mới gửi. Sau AG430 gửi DONE, đọc CHANNEL.
