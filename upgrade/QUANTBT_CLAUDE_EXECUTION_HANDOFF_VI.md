# QuantBT · Claude tiếp nhận kiểm định execution từ AG

**Cập nhật 24/12/2026** · [Claude sở hữu C01–C05](QUANTBT_CLAUDE_CONVERGENCE_C01_C05_VI.md) từ READY. Các hạn chế quyền ghi và commit bên dưới là lịch sử cho phạm vi này.


**Goal `quantbt-claude-execution-review-01`** · Quyết định của Bobby ngày
22/12/2026. Từ thông báo HANDOFF_NOW lúc 12:00:56 UTC, Claude phụ trách
thiết kế, chạy, điều tra, đề xuất sửa, kiểm lại bản sửa và ghi bằng chứng.
Codex giữ quyền sửa engine, kiểm độc lập, nghiệm thu và commit local với
author BobbyAxerol. AG kết thúc job đang chạy, bàn giao rồi nghỉ. Không
đợi AG xác nhận mới đọc hồ sơ. Khi Bobby đổi người, ngừng nhận việc mới,
giữ nguyên job đang chạy, bàn giao từng phần trước khi nhường quyền.

## 1. Nơi làm việc và cách trao đổi

Dùng đúng máy của Bobby, không gửi dữ liệu ra ngoài. Mọi đường dẫn dưới
đây tính từ cây tích hợp W, kể cả khi đọc bản sao trong kênh chung.

```bash
W=/home/bobby/pool_alpha/quantbt/upgrade/local/causal-portfolio-clock-438
cd "$W"
G=../ag-coordination-79-85
D=.maturin/claude-review-01
Q=.maturin/codex-ag657-protection
tail -n 30 "$G/CHANNEL.md"
cat "$G/REVIEW_OWNER.md"
```

Đọc AGENTS.md của repo và W, docs/BUILD_TEST_CLEANUP.md,
upgrade/implement.md (tìm AG672–679, AG673–679 và Claude),
upgrade/QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md (đặc biệt primus-s4),
upgrade/QUANTBT_AG_ROLLING_R672_R679_VI.md, mục kiểm soát bằng chứng
trong upgrade/QUANTBT_AG_ROLLING_R236_R255_VI.md và docs/alpha_portfolio.md.
Giữ quy tắc quản lý clock và kiến trúc execution plan. Lệnh cho AG trước
thời điểm chuyển giao chỉ là lịch sử. Không sửa file của AG, thư mục
bản cài, runtime, Git, dịch vụ hay cấu hình hệ thống. Không CI, push,
publish, giao dịch hoặc lấy dữ liệu mới. Chỉ ghi trong D và nối CHANNEL.md.
Không gọi agent khác. Dùng giả lập offline.

Kiểm người giữ vai trò trước từng job. Gửi ACK ngay và START trước mỗi
ID, sau đó READY, FINDING, PARTIAL hoặc COVERED kèm đường dẫn, attempt,
số ca và hash manifest. Khóa cùng file với Codex, không sửa dòng cũ.
Ví dụ sau chỉ chạy khi thực sự tiếp nhận.

```bash
(
  flock -x 9
  printf '| %s | Claude | CL01 | ACK | b0da76d4/078bb6e2 | Nhận kiểm định độc lập. | QUANTBT_CLAUDE_EXECUTION_HANDOFF_VI.md |\n' "$(date -u +%FT%TZ)" >&9
) 9>>"$G/CHANNEL.md"
```

Đọc lại sau mỗi bàn giao. Không chờ ký mới làm ID độc lập tiếp theo.
Nếu Codex gửi FIXED_LOCAL, hoàn thành job hiện hành, ưu tiên ca đỏ gốc,
sát biên và hồi quy chịu ảnh hưởng trên pin mới rồi trở về hàng đợi.
Khi không còn việc sẵn sàng, ghi bảng cuối và kiểm kênh trong phiên
đang mở, tối đa 60 phút, mỗi 60 giây. Ghi WAITING nếu hết cửa sổ,
ghi YIELDED khi Bobby chuyển vai trò. Không tự sinh vòng trùng để chờ.

## 2. Nền và bằng chứng đã có

Cây tích hợp fix/causal-portfolio-clock-438. Mốc tài liệu 415d8b9
và 1e43f76, runtime Python 5566351. Căn cứ thực thi là wheel và ELF,
không lấy editable hoặc mặc định HEAD làm ứng viên. Pin đầy đủ ở
`$G/CANDIDATE_AG657B_078B_VI.md` và `$D/pins.sha256`. Hai wheel
core 1.4.0 direct và rebuilt từ sdist có cùng hash b0da76d4, sdist
4ae084b8, native 0.4.6 b21d0e60 và ELF 078bb6e2. Kiểm đủ 899 file
mỗi vai trò. Không dùng a535935 để kết luận bản sửa đã đạt.

- AG667–671 đạt 100 ID mỗi vai trò ở ELF a4da3cbe. AG673–679 đạt
  204 ID mỗi vai trò trên 078bb6e2 cùng 8 ca đối chứng bù UPL riêng.
  Xem upgrade/ag_cases/verification-ag667-671.json và
  upgrade/ag_cases/verification-ag673-679.json. Có ca guard và hồi quy.
- AG657-B/C, AG661-B và AG672 đã nằm trong 116 ca chạy gộp trên
  078bb6e2, ngoài 2.708 hồi quy mỗi vai trò. AG672 sai 8/18 ở bản
  trước và đạt 18/18 ở bản sửa. Không cộng các lượt lặp thành ca mới.
  Codex giữ việc kiểm Rust và đóng biên nhận. Không build lại.
- Đọc bản chụp chỉ đọc ở D/intake và đối chiếu SHA trước khi dùng.
  672b-1398da0cf70b03e3 có v1 lỗi truyền side vào lots và v2 chặn
  quyền giảm ở 4/17 ca trên mỗi vai trò. 674b-3a9bcb1cc462127c
  gộp AG674-B, AG677-B, AG679-B, v1 lệch lịch sử hàng đợi và v2
  đạt 6/6 sơ bộ. Nếu AG gửi muộn, đối chiếu attempt, ID và hash
  trước khi nhận. Không ghi đè seal. Nguồn ngoài chỉ được đọc.

## 3. Hàng đợi ưu tiên

| ID | Việc Claude làm và tiêu chí bàn giao |
|---|---|
| CL01 | Nhận AG672-B. Đọc source và traceback trước khi sửa fixture trong D. Lưu đối chứng từ chối khi opening_only thiếu quyền. Tạo ca hợp lệ theo đúng owner với opening_splits, cả Long và Short, cancel và amend giảm. Khớp 2/4, dựng reserve sau từng posting, kiểm lượng còn lại, phí, tiền chi được, NAV và receipt. Cả giá bán 95 so với vốn 100 và mua 105 so với 100 đều có lỗ, không mặc định chỉ tính phí. |
| CL02 | Dùng chính đường nhận quyền động received_fills_v1 nếu hợp đồng cho phép. Đẩy receipt của fill trước, đúng và sau lần xin giảm. Phân biệt quyết định vật lý với kiểm tra quyền lúc đối soát. Giảm vượt một lot và thay owner là ca âm. Đối chiếu lệnh đã partial, lệnh tăng giá vốn cùng mã và hai phía. Không đổi policy để biến guard thành pass. |
| CL03 | Tách AG674-B. Cô lập tiền trong từng ví với UPL và giá vốn từng phía. Kiểm biên đủ/thiếu 1 đơn vị tại dispatch. Bổ sung trường hợp cùng NAV nhưng quyền chi ở ví khác. Kiểm trước và sau restore, giữ nguyên quỹ vật lý. Dẫn chứng cứ nếu đường đó đã được bao phủ. |
| CL04 | Tách AG677-B. Dựng tay queue trước/sau reset, từng print tới muộn, depth còn lại, số lot đã cấp. Thử đổi đồng thời giá trị kỳ vọng và observed để kiểm oracle độc lập. Giải thích sai khác v1 với v2 dựa trên sự kiện thật. |
| CL05 | Tách AG679-B. Dựng tay số tiền giữ, phí tối thiểu từng fill, thứ tự thanh toán, release và receipt của print muộn. So IOC/FOK/GTC ngay hai phía biên cash, xác minh không trả depth đã tiêu thụ. Không dùng lại helper oracle làm nguồn kỳ vọng duy nhất. |
| CL06 | Kiểm tổ hợp chưa phủ giữa partial, edit, đặt lại hàng đợi và mất kết nối. Chỉ ghép hợp đồng thực sự hỗ trợ. Giữ dữ liệu đến cutoff, thay phần tương lai, so toàn bộ tiền, fill, quyền và nguyên nhân từ chối trong prefix. Lập bảng từng ID đã đóng, còn thiếu, chủ xử lý, hash và retest ưu tiên. |

Tham khảo tests/q12116/test_shared_reduction_authority.py,
src/quantbt/alpha_portfolio/_reduction_rights.py, owned_orders.py cùng
thư mục, tests/q12116/test_protection_pending_basis.py và
test_hedge_pool_compensated_basis.py. Helper AG672 tại
upgrade.ag_cases.test_ag_r672_shared_basis_split_subsets. Không import
mã từ cây AG vào W. Nếu một ID đã có kết quả đúng pin và phạm vi,
dẫn bằng chứng và chỉ kiểm phần còn thiếu. Không tự nhận ký nghiệm thu.

## 4. Chạy và niêm phong

Mỗi lượt một worker, chỉ một job đang chạy hoặc chờ. Tạo test tại
`$D/tests/test_CL01.py` và đổi ID tương ứng. Ghi kế hoạch trước mỗi
attempt gồm ba giả thuyết, input, cutoff, công thức độc lập, giới hạn
1 GiB tăng thêm, tối thiểu 5 GiB và 100.000 inode trống. Ghi duy nhất
`$D/receipts/CL01-01/scratch` vào danh mục tạm cho ví dụ này. Mỗi retry
tăng số attempt. Ghi test_id, loại ca, seed, request hash, expected
và observed theo clock vào AG_TRACE_PATH (JSONL), kèm workload tại
AG_WORKLOAD_RECEIPT_PATH (mảng JSON, mỗi ID một dòng dữ liệu). Không
cộng số hook lồng nhau thành số ca. Kiểm chữ ký và kiểu đầu vào trước
khi quét, dùng Fraction, Decimal hoặc số nguyên cho tiền.

```bash
df -B1 .
df -i .
primus-build --status
sha256sum --quiet -c "$D/pins.sha256"
primus-build --lane probe --wait -- bash "$D/roles.sh" CL01 01
```

Bộ chạy dùng Python 3.12 -IB, hai bản cài có sẵn và kiểm hash trước,
sau mỗi vai trò. CL00 là kiểm tra launcher của Codex, không ghi lại.
Nếu phải chờ 5 phút thì báo lý do và chuẩn bị oracle kế tiếp, không
bỏ hàng hay sửa host. Kiểm cả hai mã thoát, JUnit, origin và SHA,
không suy từ số dòng log. Thu hẹp phản ví dụ và đề xuất patch tại
đúng symbol trong report.md. Phân loại sai fixture, guard, sai kinh tế
và thiếu bằng chứng. Dùng cleanup runbook, chỉ thu hồi scratch đã rà
và không hoạt động của chính attempt đó. Giữ log lỗi và chứng cứ.
Đo byte và inode trước/sau, kiểm hash và Git không đổi do mình,
ghi cleanup.json, tạo sha256sums.txt từ từng tệp giữ lại ngoại trừ
manifest, kiểm lại rồi báo Codex qua kênh. Không sửa seal về sau.

## 5. Chốt chuyển vai trò

AG đã ghi YIELDED lúc 12:03:35 UTC, không còn job hoặc batch AG hoạt
động. Đọc ba dòng bàn giao lúc đó trước khi bắt đầu. Sau CL02 kiểm
chéo riêng AG673 tại t15 với cancel, place, amend cùng lúc. Chỉ ra
thời điểm thực sự được chi tiền và clock quan sát. Đọc lịch từ hợp
đồng và dùng đối chứng lệch một tick, không lấy thứ tự từ log làm
đáp án. Ghi kết quả này là CL02-B trong report CL02 hoặc một attempt
riêng cùng ID. AG672-B và sáu ca tính tay vẫn cần Claude kiểm độc lập.
CL00 là lần chạy thử 8/8 mỗi vai trò của Codex. Giữ nguyên bộ chạy
và thư mục bản cài trong suốt thời gian được giao.
