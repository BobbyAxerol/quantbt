# Goal quantbt-ag386-395

Bobby yêu cầu tiếp tục kiểm chéo và giữ tất cả tiến trình hiện hành.
Nối [AG376–385](QUANTBT_AG_ROLLING_R376_R385_VI.md) sau khi bàn giao
từng phần, không cần chờ Codex nghiệm thu. Đọc AGENTS.md,
[cleanup](../docs/BUILD_TEST_CLEANUP.md), [unified plan](implement.md),
[guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#ag386-395) và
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

Đối chiếu thêm AG284, 292–294, 301, 335 và 353. Đổi tên ID hay chỉ
đổi cách đọc không tạo đầu vào mới. Mỗi ca phải chứng minh nhánh đã
chạy bằng số lượng và ID thực trước khi so giá, lượng và số dư.
Chụp riêng từng chủ và từng đồng tiền ngay cả khi tổng NAV không đổi.

## AG386–390 · Đáo hạn, thu tiền, định giá

| Vòng | Nguồn tests/q12116 và bài kiểm |
|---|---|
| AG386 | test_physical_action_expiry_admission.py. Không có order. Cho hai payment đến trước receipt expiry của cả hai chủ. Dời riêng receipt bên thứ nhất từ trước sang sau bên thứ hai một ns. So số claim, số action đã đóng tại từng mốc và tiền thực. Không tạo exit giả. |
| AG387 | test_physical_action_expiry_receipts.py. Cho receipt expiry của alpha trùng terminal bên beta rồi lệch một ns hai phía. Cắt phiên ngay trước và sau mốc chung. So ID terminal, số mẫu APF và PnL riêng khi một bên chưa có quyền đọc. |
| AG388 | test_physical_action_fx_receipts.py. Đặt receipt correction phí sau receipt settlement của chính chủ và trước hoặc sau receipt chủ kia. Giữ nguyên tỷ giá thực thi. Đổi duy nhất báo giá sau tất toán, kiểm basis, phí và cutoff từng action. |
| AG389 | test_physical_action_hedged_expiry.py. Khoản phải thu dương và khoản phải trả âm. Chỉ làm trễ receipt thanh toán bên phải trả qua receipt expiry, giữ nguyên giờ trả thật. Kiểm position đã đóng, claim còn lại và thời điểm từng chủ thấy kết quả, gồm restore khi tiền đã chuyển. |
| AG390 | test_physical_imported_foreign_debt_restore.py. Đưa FX sát giới hạn tuổi khi ghi lãi rồi cho báo giá mới sau một ns. So giá tại khoản gốc và lãi, đối chứng stale, làm tròn từng chủ và restore. Kiểm trace từ chối không dùng tỷ giá tương lai. |

## AG391–395 · Sửa giao dịch và hạn mức khả dụng

| Vòng | Nguồn tests/q12116 và bài kiểm |
|---|---|
| AG391 | test_inverted_correction_receipts.py. Hai revision trả tổng lot về ban đầu nhưng thay phí. Cho lệnh thứ hai cần đúng phần phí chênh lệch khi còn thiếu receipt giữa chuỗi. So tiền thực và view, cùng ca cancel và không cancel. |
| AG392 | test_recorded_cumulative_working_correction.py. Bust lot về 0 nhưng còn phí. Quét vốn tại ngưỡng tài trợ hold cộng phí và hai phía một đơn vị. Sau khi đủ tiền thêm xác nhận cumulative cùng lượng, kiểm không giữ hai lần qua restore. Nhánh từ chối phải giữ nguyên tiền và revision. |
| AG393 | test_shared_spot_correction_batch.py. Đổi chỗ hai thành viên có lượng khác nhau nhưng tổng bằng nhau. Trì hoãn riêng receipt bên bán lớn và cho lệnh kế tiếp tranh lượng vừa nhả trước khi nhận đủ. So từng hold, số dư, phí, quyền bán và retry cùng batch. |
| AG394 | test_shared_spot_quote_wallets.py. Đổi bước lot của book thứ hai trong khi phí bằng base và lãi cùng tiêu phần dư lẻ sau shrink. So quote và depth ở phần chung, đổi thứ tự khai báo. Kiểm từng ví, nợ và lượng thật sự đặt được. |
| AG395 | test_spot_fee_debt_frontier.py. Hai phần fill có cùng tổng gross với một fill. Cho market khác đổi tier giữa hai phần, có mức phí tối thiểu. So số tiền bị trừ trên từng fill và lệnh kế tiếp thiếu hoặc đủ một quantum, gồm restore ngay sau đổi tier. |

## Bàn giao

Báo START, READY, PARTIAL hoặc FINDING từng vòng bằng flock vào CHANNEL.
Chờ quá 5 phút thì ghi BLOCKED, xác minh chỉ một yêu cầu đang chờ và làm
phần độc lập tiếp theo. Không cần slot để chuẩn bị giả thuyết và đối chiếu
nguồn. Theo schema AG325, giữ JUnit, workload 1:1, trace, origin, manifest,
coverage, cleanup và kết quả check_ready.py. Ghi DONE từng gói năm vòng.
Sau AG390 tự nối AG391. Sau AG395 đọc CHANNEL để nhận gói tiếp theo.
Codex chịu trách nhiệm chạy lại, sửa runtime nếu tái hiện và commit local.
