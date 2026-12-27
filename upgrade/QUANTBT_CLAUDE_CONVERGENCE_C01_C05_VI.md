# Claude phụ trách toàn bộ hội tụ execution C01–C05

Bobby giao trực tiếp ngày 24/12/2026. Không phụ thuộc Goal Codex.
Đọc từ W tại /home/bobby/pool_alpha/quantbt/upgrade/local/causal-portfolio-clock-438.
[Unified plan](implement.md#claude-c01-c05) · [Guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#claude-c01-c05)
· [Handoff nền](QUANTBT_CLAUDE_EXECUTION_HANDOFF_VI.md) · [Cleanup](../docs/BUILD_TEST_CLEANUP.md).

## Chuyển quyền

Từ READY C01–C05 trong G/CHANNEL.md, Claude điều phối là người duy nhất
tích hợp và commit trong W trên fix/causal-portfolio-clock-438 thuộc dòng dev.
G là ../ag-coordination-79-85. D là .maturin/claude-review-01.
Quyết định này thay các giới hạn cũ chỉ ghi D, cấm sửa source, cấm build,
cấm commit và dành nghiệm thu cho Codex trong phạm vi năm phase.
Không cần chờ Codex ký từng bước. Dùng tối đa 2–3 subagent theo chỉ đạo
mới của Bobby, tách file và giao một người khác tác giả kiểm chéo.
Đọc AGENTS.md, kiểm branch, status, HEAD và overlap trước sửa và commit.
Không sửa nhánh khác, không ghi đè thay đổi của người dùng. Chỉ stage
đúng file của từng thay đổi đã kiểm, commit local ngay theo từng lỗi,
kiểm diff, author và committer trùng 5f807be bằng git show.
Dùng biến môi trường theo từng lệnh, không đổi config toàn máy.

    export GIT_AUTHOR_NAME=BobbyAxerol GIT_COMMITTER_NAME=BobbyAxerol
    export GIT_AUTHOR_EMAIL=148300829+BobbyAxerol@users.noreply.github.com
    export GIT_COMMITTER_EMAIL="$GIT_AUTHOR_EMAIL"

Nối G/CHANNEL.md dưới flock như trước. Gửi ACK kèm SHA bàn giao và hash
phiếu, START C01 và C02, báo thay đổi đầu tiên, rồi báo mỗi phase gồm
SHA/tree, file, lỗi trước và sau, số ca, artifact, cleanup, debt, owner,
bước tiếp. Nếu quyền môi trường chặn, ghi rõ thao tác và tiếp tục phần
độc lập. Không chạy hosted CI, push, PR, merge, tag, publish, đổi version,
lấy dữ liệu mới hoặc giao dịch. Không dừng job hiện hữu.

## C01 · Chốt sổ song song với C02

Chốt tới CL2603, giữ CL2604–3603 dự phòng, không tự mở. Dùng lại bản
niêm đúng pin b0da76d4/078bb6e2. Tiếp tục từ queue và manifest, kiểm
reopened, override, đính chính và FINAL. Không chạy lại chỉ để đếm.
Chốt CL1665 bằng quyền giảm từng chủ và inventory thật, dùng CL1375-05
thay lượt 04 về chứng cứ. Phân biệt trigger và fill bằng ca cho hai kết
quả khác nhau. Mỗi ID có trạng thái, oracle, route, attempt và hash.
Phân loại lỗi thật, fixture, contract, giới hạn và ca chỉ quan sát.
Kết thúc bằng bảng họ lỗi và danh sách phải chạy lại trên ứng viên.

## C02 · Sửa ngay, không đợi C01

Ghim nguồn ban đầu 32a98bc và HEAD bàn giao. Dùng test hồi quy được
commit, chứng minh đỏ trước sửa và xanh sau sửa cùng guard âm.

- [F10](ag_cases/verification-cl889-rebate.json) CL707/889. Rebate 800 cent
  ở t22 không cấp sức mua cho B ở t20. Kiểm B 1 thay vì 9 lot, tiền đã
  post, mốc 7099/7100/7101 cent, đảo thứ tự và FX đủ.
- [F19](ag_cases/verification-cl1256-imported-journal.json) CL1256 và
  CL1754–1758. Giữ tập ID đã tiêu qua ba chủ phiên. Chặn duplicate
  trước posting, kiểm rollback, nguồn mới và correction hợp lệ qua restore.
- [F20](ag_cases/verification-cl1412-recorded-links.json) CL1412, CL1585,
  CL1594–1595. So V2/V6, operation 32 nguồn 33, cash 108 phí 2 PnL 8,
  sửa phí 3 còn 107 và 7. Xác minh nghĩa source trên từng bảng, hoán vị
  hai partial giữ tổng, đọc riêng từng root. Giữ guard liên kết giả.

## C03 · Chốt toàn bộ phát hiện còn hiệu lực

Đối chiếu lại cả sổ cũ và các phát hiện đến khi C01 đóng. Ưu tiên matching,
OCO, trailing, BAR1M, depth, margin, funding, attribution, portfolio và
reporting. Kiểm F21 CL2096/2103 về alloc 50 và 0,5 qua Rust và Numba,
F22 CL2133/2138/2143/2148/2153 về hoán vị plans giữ nguyên ưu tiên
kinh tế. Xác minh hợp đồng trước khi coi thứ tự là sai. Kiểm quantity,
phí, NAV và chân thắng. Sửa mọi lỗi còn tái hiện trong phạm vi, không
suy diễn từ pin cũ hoặc hạ oracle. Ghi rõ mọi giới hạn chưa đo và điều
kiện đóng. Không chuyển lỗi chưa sửa thành PASS.

## C04 · Nghiệm thu chung

Dùng Primus cho mọi build và test nặng theo AGENTS.md. Đo byte, inode
và lập inventory trước chạy. Giữ trần 1 GiB cho hàng cũ, ngân sách
tích hợp 12 GiB quay vòng, chừa 5 GiB và 100.000 inode. Chỉ xóa scratch
tái tạo được đã kiểm không hoạt động, lưu receipt mỗi lượt.
Dựng ngoài D trong .maturin/claude-convergence, không thay pin hoặc
consumer cũ. Dùng .maturin/codex-cl643 làm tham chiếu chỉ đọc.
Kiểm wheel trực tiếp và wheel từ sdist trên hai consumer tách biệt,
cùng ELF ứng viên. Ghim source/tree, hash, import origin, ABI và SDK.
Chạy lại ca đỏ, đối chứng, Rust, hồi quy chịu ảnh hưởng, checkpoint,
archive, rollback và so từng JUnit với trace. Giữ log lỗi. Sửa và chạy
lại phần chịu ảnh hưởng tới khi không còn lỗi runtime xác nhận trong
scope. Báo riêng giới hạn, ca thiếu và trạng thái không đủ chứng nhận.

## C05 · Handoff trước CI

Claude cập nhật implement.md, guide, publication, capability và giới hạn,
kèm ví dụ và cách tránh giả định sai. Kiểm lại nếu có thay đổi đóng gói.
Chốt SHA/tree ứng viên đã kiểm và SHA tài liệu, giải thích mọi delta.
Gửi FINAL cho Bobby gồm bảng kết quả, debt, rollback, trạng thái worktree
và đề nghị duyệt hosted CI riêng. Dừng trước hosted CI và phát hành.
