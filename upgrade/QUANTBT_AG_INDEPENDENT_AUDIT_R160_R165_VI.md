# Goal quantbt-ag-a535935-r160-r165

**Chuẩn bị trước.** Chỉ bắt đầu khi Codex đã ghi ACCEPTED cho AG154–159 và ASSIGNED cho AG160–165 trên [CHANNEL.md](../../ag-coordination-79-85/CHANNEL.md). Kiểm dòng mới nhất của Codex trước mỗi vòng. Nếu đang REVIEW, RETEST hoặc HOLD thì xử lý đúng chỉ dẫn cho gói trước. Một lần START cho mỗi gói. Ghi dưới flock trên chính CHANNEL.md. Không giữ khóa hoặc slot lúc đọc, soạn ca, hay chờ nghiệm thu. Nếu agent còn đang chạy, đọc lại sổ khi có bàn giao tiếp theo. Không khởi chạy trùng.

Áp dụng [quy tắc AG](QUANTBT_AG_INDEPENDENT_AUDIT_R79_R85_VI.md), AGENTS.md, [unified plan](implement.md), [guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md), runbook cleanup và [phiếu pin](../../ag-coordination-79-85/CANDIDATE_AG81B_a535935.md). Giữ nguyên 89 tệp test và 101 manifest trước, gồm ngoại lệ LF đã ghi tại AG79. Phiếu pin chỉ dùng để xác minh các hash, phạm vi nhiệm vụ theo bảng dưới. Chỉ thêm tests/q12116/test_ag_rNNN_*.py và .maturin/ag-audit/rNNN/attempt-NNN trong worktree ag-audit-79-85 HEAD 04e38c7. Không sửa runtime, Git, CI, publish, truy cập live, holdout, dữ liệu riêng hay thay hạ tầng. Codex chịu trách nhiệm sửa, chạy lại và commit local.
## Bằng chứng mới

Giữ nguyên commit `a535935052fe936a25c5f3919a95e93abe332eeb`, tree `27dcb993f907d6bd9f4946db35a3416c1ebba722`, ELF `c5c9d637` và đủ hash trong phiếu. `0cb5f7f` là mốc kiểm thử của Codex, không thay runtime. Cài offline hai target mới direct và rebuilt từ đúng đường dẫn, Python 3.12 -I -B, kiểm origin core/native, tools và helper từ git archive đúng SHA. Dùng lại target trong batch khi hash còn khớp. Không trộn source 04e38c7 với runtime. Không chạy lại 673 ca chung.

Mỗi vòng ghi trước ít nhất ba giả thuyết phân biệt được bằng số, route thực gọi, fixture và oracle độc lập. Kiểm âm phải thay đổi output thật gửi qua cùng comparator. Kiểm trường kinh tế từng bước ngoài NAV cuối. Tránh coi cùng kết quả giữa hai backend là oracle đầy đủ. Không biến thiếu khả năng thành PASS. Khi guard chặn, kiểm đúng mã lỗi, phần đã commit và đối chứng hợp lệ gần nhất. Không nới kỳ vọng theo output.

## Kiểm từng trường hợp mới

Trước khi viết, đọc signature, enum, profile metadata và một test đang đạt của đúng route trên pin. Ghi trước oracle và sự kiện đầu tiên làm hai đường khác nhau. Đọc trường hợp đồng đúng tên. Nếu venue hoặc engine không hỗ trợ thì ghi giới hạn và kiểm đối chứng hợp lệ. Không đoán tên field, không tự đổi kỳ vọng theo số đo. Một case cũ đổi ID không tính mới.

| Vòng | Nhiệm vụ |
|---|---|
| AG160 | V4/V5 Python và Rust. Sau gap, BUY stop-limit được kích hoạt nhưng chưa khớp. Chọn mức TP đã chạm trước khi giá quay về limit. So với đường có lần chạm TP thứ hai hợp lệ sau entry, rồi phản chiếu SELL. Kiểm segment đầu tiên được phép thoát, vị thế qua close, phí và OCO còn sống. Tách protection gắn parent khỏi hai lệnh rời. |
| AG161 | BAR1M. Sau partial fill, thử giảm lượng parent sát phần đã khớp và hủy phần dư ngay tại ranh giới sang phút có gap. Dịch một event một tick qua biên, giữ child bảo vệ phần đã khớp. So hai feedback, warm và cold ngay giữa posting và receipt. Thay riêng phút kế tiếp để kiểm prefix, tổng lượng child và giải phóng reserve đúng một lần. |
| AG162 | Native event, hai mã cùng tài khoản. Hai FOK tranh số dư đồng trả phí thứ ba. Thử đủ và thiếu đúng một đơn vị phí, đảo thứ tự hai request có priority rõ. IOC tiếp theo kiểm depth còn lại, cả phần reserve đã hoàn, cash từng ví và receipt đến muộn. Tách guard phí khỏi thiếu thanh khoản. Không dùng lại ví dụ atomic triangle. |
| AG163 | Sửa funding muộn sau khi đảo chiều, đóng rồi mở lại cùng side với ID mới trên cùng mã. Correction của bill cũ không được dùng lot của lần mở mới. So hai lịch nhận, gửi lại ID và thử clock sai. Dựng từng bút toán, cash, PnL theo episode và cutoff trước sau correction trên restore và archive. Nêu rõ nếu projector nhận dữ kiện tự dựng. |
| AG164 | Hai alpha tranh một ngân sách. Giá của mã A chỉ có mark trong khi B có cơ hội khớp. Kiểm tác động FX stale rồi mới hợp lệ ở ranh giới refresh, credit hoặc recall. So allocation, phí, cash khả dụng và valuation khi chỉ sửa mark tương lai. Phân biệt lịch opportunity với dữ liệu nến thật. Nếu tách route, ghi riêng oracle và không suy ra đã chạy tổ hợp. |
| AG165 | NautilusTrader thật và QuantBT, chuỗi quote có bid và ask cập nhật lệch pha. Trailing stop với spread nới rồi thu, last giữ nguyên. Thay riêng nguồn trigger được hỗ trợ và thứ tự quote so với trade. Đối chiếu watermark, kích hoạt, giá thực thi, lượng dư và phí. Chỉ so cùng clock, nguồn giá và quyền dùng depth. Giữ sai khác L1/L2 thành đối chứng riêng. |

Mỗi vòng ghi trước oracle và một dòng thời gian literal, đường gọi công khai và ranh giới profile. Chỉ chạy một vòng thử ngắn nếu chưa chắc fixture, rồi sửa fixture trước khi chạy hai wheel. Không sửa tệp đã seal. Với amendment, thêm tệp riêng kèm mapping phiên bản và hash của cả hai, xác minh bản cũ còn đọc lại được. Ghi câu hỏi hoặc lỗi khi có đối chứng thay vì đợi cả gói. Dữ liệu holdout không nằm trong nhiệm vụ này.

Sau mỗi vòng ghi kết quả theo ID, hash và giới hạn. Đến AG165 ghi DONE kèm coverage.json với rounds_ag160_165, chỉ rõ stem đạt cho từng vai trò, trả slot và đọc lại CHANNEL để nhận lượt sau. Lệnh giao tiếp theo cần nghiệm thu của Codex, không cần Bobby duyệt lại từng vòng. Không tự mở rộng scope.
## Tài nguyên và bàn giao

Dùng `primus-build --lane probe --wait --` cho ca nhỏ dưới 1 GiB RAM, chuyển sang check cho ca cần thêm RAM. Một worker, BLAS/OMP/NUMBA một luồng. Không bỏ wrapper. Trước mỗi vòng kiểm dung lượng, inode, slot và inventory. Tối đa tăng 1 GiB đĩa mỗi vòng kể cả phần dùng chung, giữ trống 5 GiB và 100.000 inode. Báo khi chờ quá 5 phút. Chỉ dọn scratch đã kê và không còn hoạt động. Giữ đủ log, JUnit, lệnh, fixture, diff, bản thử sai, origin, oracle, manifest và cleanup. Không giữ slot lúc soạn test.

Ghi FINDING ngay khi có ca rút gọn với seed, sai lệch đầu tiên, expected, actual, source/symbol và SHA. Ghi READY hoặc NO_REPRO kèm giới hạn từng vòng. Đối chiếu hai vai trò theo ID thực, kiểm hash file và trace counts từng stem, phát hiện trùng ID. Phân loại lỗi runtime, lỗi fixture, thiếu khả năng, khác hợp đồng và thiếu bằng chứng. Phân biệt lần chạy với số ca mới và số nguyên nhân. Gửi đường dẫn report, coverage.json, sha256sums.txt và cleanup cho Codex qua CHANNEL.md. Không tự chứng nhận parity sàn.
