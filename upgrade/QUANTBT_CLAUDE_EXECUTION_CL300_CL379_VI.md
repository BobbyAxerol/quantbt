# Claude · CL300–379 · 80 vòng kiểm định execution và báo cáo

Bobby giao tiếp ngày 22/12/2026. Đọc từ worktree
`/home/bobby/pool_alpha/quantbt/upgrade/local/causal-portfolio-clock-438`.
Áp dụng AGENTS.md, [handoff](QUANTBT_CLAUDE_EXECUTION_HANDOFF_VI.md),
[quy tắc song song](QUANTBT_CLAUDE_EXECUTION_CL60_CL99_VI.md),
[phiếu CL260–299](QUANTBT_CLAUDE_EXECUTION_CL260_CL299_VI.md),
[guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#cl300-cl379),
[unified plan](implement.md#cl300-cl379), [cleanup](../docs/BUILD_TEST_CLEANUP.md)
và [execution validation](../docs/execution_validation.md).

## Giao cuốn chiếu

Giữ mọi job hiện có. Hoàn tất và nộp từng phần CL260–299. Nhóm rảnh
làm ID độc lập tiếp theo ngay. Ưu tiên CL300, CL320, CL340 và CL360.
Claude kiểm owner trong ../ag-coordination-79-85/REVIEW_OWNER.md,
đọc CHANNEL.md trước mỗi việc, nối dòng dưới flock. ACK rồi START,
bàn giao từng ID ngay khi seal và báo tiến độ mỗi năm ID, nhắc khi còn 20 và 10.
Tối đa bốn trợ lý soạn bài, mỗi ID một người. Claude chạy, kiểm và niêm phong.

Dùng D=.maturin/claude-review-01, giữ core b0da76d4, ELF 078bb6e2
theo D/pins.sha256. Chỉ ghi trong D và nối CHANNEL. Ghi D/tests/test_CL300.py
và D/tests/CL300-01.plan.md theo từng ID. Attempt 01–99 mới. Từ W chạy

```bash
bash upgrade/ag_cases/claude_queue/claude_next.sh CL300 01 probe
```

Dùng seal4.py. Không sửa pin, bộ chạy, job, host, source hoặc Git.
Mỗi ID một worker, một probe và tối đa một quick độc lập đã đo RSS
dưới 768 MiB qua Primus, tính cả lượt chờ. Tối đa 1 GiB tăng mỗi lượt,
dự phòng tổng 5 GiB và 100.000 inode. Chỉ thu hồi scratch riêng đã kiểm
khi không còn sử dụng. Giữ hai bản cài, log và bằng chứng. Không dùng dữ liệu
mới, CI, push, live hoặc phát hành.

## Tiêu chí từng ID

- Đọc route public, symbol và hợp đồng trước khi viết bảng. Giữ bảng mong đợi
  riêng với hành vi đã ghi nhận. Ghi rõ điểm khác ca cũ, oracle độc lập theo
  lot, Fraction hoặc Decimal, đối chứng âm, cutoff và số tiền trước/sau.
  Không biến ảnh chụp hành vi hiện tại thành oracle đúng nghiệp vụ.
- Đối chiếu direct và rebuilt theo test ID, trace, JUnit, mã thoát, import,
  pin ELF, manifest đầu vào, hash helper, cleanup. Ghi cả đơn vị và độ
  chính xác lấy từ request thật. Kiểm restore khi route hỗ trợ.
- Mỗi sai khác cần ca tối giản, tác động, nguồn và đề xuất xử lý. Nếu test
  xanh do ghim hành vi, gắn cờ vấn đề riêng. Thiếu capability thì PARTIAL,
  ghi guard và điều kiện đóng rồi đi tiếp. Nếu trùng đầy đủ thì COVERED
  kèm manifest cũ, không tính thành ca mới. Codex xác minh và quyết định tích hợp.

## Ma trận

Theo yêu cầu Bobby, mỗi CL là một đơn vị bàn giao và commit local riêng.
Claude ghi đúng profile đã chạy, ID và attempt, request riêng, kết quả,
đối chứng và giới hạn. Codex kiểm từng bộ và commit với tác giả và người
tạo commit BobbyAxerol. Không gộp kết luận của hai profile khác nhau.
Giữ các attempt lỗi trong kho bằng chứng. Không đếm lại lượt thay thế.
Đọc [vòng đời lệnh](../docs/adr/ADR-Q121-008-order-acceptance-and-feedback.md),
[reserve](../docs/alpha_portfolio.md), [OCO](../docs/upgrades/q121-10/oco_bracket_profiles.md)
và [lịch sử](../docs/outcome_accounting.md). Chỉ dùng profile được hỗ trợ.
Trong hai dòng có cùng tín hiệu, thay duy nhất điều kiện đã chỉ định,
ghi cả trạng thái trung gian và kết quả cuối. Mỗi kết luận cần truy được
đến ID test và bằng chứng của cả hai bản cài.

### Nhóm 1 · STP và bảo vệ

| ID | Đầu mối | Phép kiểm mới |
|---|---|---|
| CL300 | F12 | Maker cùng chủ, so sổ trống, giá ngoài không chạm và vừa chạm ở thời hạn ±1 ns. |
| CL301 | CL293 | Hai GTC cùng chủ đã chéo. Cho quote ngoài đến muộn, xác định bên hủy và thời điểm trả tiền. |
| CL302 | CL301 | Hủy maker cùng tick quote, đổi thứ tự hiệu lực rồi dời riêng ACK. Kiểm không tự khớp. |
| CL303 | F12 | Maker chỉ chéo sau amend giá. So khi sửa bị bác, được nhận, hoặc mất ưu tiên. |
| CL304 | F12 | Maker khớp một phần từ bên ngoài rồi taker cùng chủ tới. Tách lượng còn sống khỏi lượng ban đầu. |
| CL305 | F12 | Giá chéo một tick nhưng depth bằng 0, so xóa mức giá với hết lượng sau IOC ngoài. |
| CL306 | F12 | FOK cùng chủ bị chặn rồi taker khác tới. Đo lượng ngoài còn nguyên và phí từng bên. |
| CL307 | F12 | Chồng post-only và self-cross. Kiểm thứ tự lý do bác khi thay đúng một tick giá ngoài. |
| CL308 | F12 | Hai maker cùng giá, khác chủ và hạng thời gian. Hết lượng ở maker đầu trước khi gặp maker cùng nhóm. |
| CL309 | CL301 | Restore lúc cặp lệnh đã chéo nhưng chưa có quote. So số lần hủy và ID terminal. |
| CL310 | F8 | Entry nhận một phần rồi ngừng. Dời STP reject của child sang hai phía deadline parent. |
| CL311 | F8 | Hai task chung tài khoản, một task chỉ vào, một task có protection. So guard theo task và theo bundle. |
| CL312 | CL183 | Close package và close thường cùng tick khi một leg rollback. Kiểm không thừa hưởng miễn STP. |
| CL313 | CL182 | TP bị bác tĩnh trước SL, so đổi thứ tự hai trigger khi chỉ còn một lượt gửi. |
| CL314 | CL194 | TP treo chưa khớp, quote hợp lệ trở lại khi stop đã qua ngưỡng hai lần. Đo rearm thực. |
| CL315 | CL228 | TP khớp phần cuối tại cancel effective, kiểm dư stop trên hai phía và tiền trả lại. |
| CL316 | CL292 | Chủ task tự sửa nếu được hỗ trợ, so sửa từ ngoài bị chặn. Xác minh revision con cũ còn nguyên. |
| CL317 | CL220 | Dời ACK qua lúc hết hạn GTD trong cửa sổ cancel. Tách expiry khỏi cancel terminal. |
| CL318 | F5 | Halt ngắt sau khi child được nhận nhưng trước khi khớp. Kiểm retry sau reopen, không trùng order. |
| CL319 | CL293 | Phản chiếu long/short khi sổ ngoài chỉ có một phía, giữ spread, fee và band đối xứng. |

### Nhóm 2 · Reserve, rebate và ký quỹ

| ID | Đầu mối | Phép kiểm mới |
|---|---|---|
| CL320 | CL268 | Dời thời điểm phần dư FOK hết quyền qua print lệnh đóng. Nếu FOK không chờ, dùng GTC để hủy đối chứng. |
| CL321 | F11 | Lệnh tăng FOK bị loại trước hoặc sau admission của lệnh đóng. So đường cấp lại tiền. |
| CL322 | CL268 | Short và giá sàn đối xứng. Kiểm FOK không fill có làm hủy buy close ban đầu không. |
| CL323 | CL269 | Hai lệnh chờ, thêm lệnh thứ ba khi print đã xếp lịch. Dịch arrival qua cùng microstep. |
| CL324 | F11 | Amend giảm lệnh tăng về sát mức cần đổi giá vốn, dời hiệu lực qua print đầu. |
| CL325 | CL264 | Chia close thành các lot không đều, thay duy nhất minimum fee per fill. Tách thiếu tiền và thiếu cận lỗ. |
| CL326 | CL267 | Giá vốn phân số do partial, đo hold với limit cách một tick hai phía thay vì giá vốn nguyên. |
| CL327 | F11 | Chạy một symbol phụ có cùng số order cục bộ trên account khác nếu hợp lệ. Kiểm cô lập reserve. |
| CL328 | F11 | Khi lệnh đầu bị hủy, dùng lại đúng phần tiền giải phóng cùng tick. Đối chiếu hold với ledger. |
| CL329 | CL269 | Restore sau khi lệnh làm thay đổi giá vốn hết hạn, trước print còn lại. Kiểm cận được tính lại. |
| CL330 | CL278 | Đổi funding debit sang credit có cùng trị tuyệt đối. Dời qua lúc nhận lệnh mới và maker fill. |
| CL331 | CL278 | Giữ fixing và payment, dời receipt funding qua admission. So quyết định sàn với thông tin client. |
| CL332 | CL278 | Restore trước payment và sau khi maker fill cùng tick. Kiểm không nhân đôi credit. |
| CL333 | CL270 | Maker rebate bị giảm một nửa thay vì về 0. So tác động trên lệnh cũ và lệnh mới. |
| CL334 | CL274 | Phí âm sát nửa quantum, chia lượng 1+2 và 2+1. Đối chiếu từng quy tắc làm tròn hợp lệ. |
| CL335 | CL276 | Rebate của mã A và phí dương của mã B cùng ví, chỉ một bên khớp. Kiểm số dư sau khi bên kia hết hạn. |
| CL336 | CL279 | Partial maker có rebate sau khi khách đã gửi cancel. Kiểm quyền ghi phí theo fill thực tại cancel effective. |
| CL337 | CL277 | Cùng mức phí danh nghĩa, đổi đơn vị khai báo fixed lots và quote budget trên phần giao. Nêu giới hạn nếu không ghép được. |
| CL338 | CL245 | Đối chứng tài khoản không rebate, thêm lượng tiền tương đương đã post, giữ tổng dự kiến. So quyền dùng tiền trước fill. |
| CL339 | F10 | Chuỗi mở, amend tăng, partial, giảm, hết hạn gần ngưỡng IM. Dựng lại bảy bucket sau từng bước. |

### Nhóm 3 · Tính liên tục và attribution

| ID | Đầu mối | Phép kiểm mới |
|---|---|---|
| CL340 | CL289 | Hai operation khác ID trùng source_event_id giữa đoạn. So V1, V2 và đối chứng nguồn duy nhất. |
| CL341 | CL289 | Lặp source event cho mã khác, so cùng mã. Kiểm phạm vi uniqueness thực của từng route. |
| CL342 | CL289 | Hai revision có chung nguồn sự kiện, đổi riêng số revision. Tách sửa hợp lệ và trùng event. |
| CL343 | CL259 | Hai lần chạy cùng request, đảo cách chia page lưu audit. Đối chiếu request, binding và result identity. |
| CL344 | CL286 | Cùng tài khoản và kết quả tiền, đổi riêng retention. Kiểm trường nào còn cho phép xác minh nguồn. |
| CL345 | CL283 | Chia thêm đoạn rỗng ở lúc flat và lúc còn lot. Đo false rejection khi ghim request từng đoạn. |
| CL346 | CL285 | Hai chuỗi ba đoạn cùng boundary, thay đoạn giữa bằng bản fee âm triệt tiêu. Kiểm thay đổi win rate ở hòa. |
| CL347 | CL251 | Đổi phần phí của vòng trước đúng một cent khi episode cuối partial qua cut. So số thắng và tiền toàn kỳ. |
| CL348 | CL252 | Giờ mở giống nhau nhưng lần scale-in ở hai phía cut. Tách tuổi episode khỏi tuổi lot. |
| CL349 | CL254 | Trùng operation chỉ ở đoạn đầu và cuối. So lỗi của nối danh sách và nối lồng trước khi đọc báo cáo. |
| CL350 | CL211 | Đoạn chỉ correction so với thêm một fill hợp lệ khác mã. Phân biệt đủ authority với chỉ có hoạt động. |
| CL351 | CL287 | Correction thứ hai triệt tiêu lần thứ nhất sau đảo chiều. So kết quả ở mỗi cutoff và phí phân bổ hai phía. |
| CL352 | CL258 | Đổi thứ tự nhận hai sửa đổi cùng mốc kinh tế. Kiểm phát hiện sai parent và không dùng dữ kiện đến muộn. |
| CL353 | CL257 | Reject cùng thời điểm với close thật, khác operation. Dời receipt qua cut và kiểm denominator. |
| CL354 | CL256 | Hai alpha cùng đóng một phía với phí khác nhau, số thắng NET khác attribution. Kiểm trường hợp thiếu owner. |
| CL355 | CL213 | Hai settlement khác precision, chỉ một FX còn hạn khi đóng. So realized native với tính khả dụng quy đổi. |
| CL356 | CL217 | Stop bị từ chối rồi vị thế được thanh lý một phần. So realized, phí, episode còn mở. |
| CL357 | CL219 | Ghép prefix cùng tiền khác mức giá vốn dưới một tick. Đối chiếu phản ứng với giá vốn trùng chính xác. |
| CL358 | CL283 | Chia lịch sử tại fill cuối cùng có cùng timestamp với fee, giữ sequence. Kiểm tránh đếm hai lần khi cộng báo cáo. |
| CL359 | CL280 | Bảng phân biệt cùng nguồn khác cách biểu diễn và khác nguồn cùng biên. Kiểm tiêu chí nhận diện trên fixture mới chưa dùng để chọn tiêu chí. |

### Nhóm 4 · Nội bar và tranh vốn

| ID | Đầu mối | Phép kiểm mới |
|---|---|---|
| CL360 | CL299 | Hai stop chung ví, một mã hết depth. Chỉ đổi hạn của lệnh kẹt, đo lúc mã còn lại có quyền dùng tiền. |
| CL361 | CL229 | Đảo thứ tự khai báo symbol, giữ ID giao dịch. Kiểm tie-break và guard nếu khai báo phải có thứ tự. |
| CL362 | CL299 | Depth trở lại ngay trước, đúng và sau một retry. Đối chiếu hold và thứ tự khớp. |
| CL363 | CL299 | Chỉ mã kẹt có partial một lot. Dời fill đầu qua retry của mã kia, kiểm phí tối thiểu. |
| CL364 | CL299 | Một mã bị halt, mã kia vẫn mở. So giữ vốn và priority với thiếu depth thuần. |
| CL365 | CL229 | Dùng hai ví khác nhau làm đối chứng rồi chung ví, thiếu đúng một quantum phí cho stop thứ hai. |
| CL366 | CL229 | Cả hai mã partial tại cùng tick nhưng giá lỗ khác nhau. So NAV và reserve theo từng thứ tự hợp lệ. |
| CL367 | CL299 | Cold restore trong cửa sổ chờ của stop thứ hai. Dời quote mới đến trước và sau receipt cũ. |
| CL368 | CL237 | Khi halt có đỉnh mới, thay nguồn quan sát Last bằng Mark nếu hỗ trợ. So high-water và quyền kích hoạt. |
| CL369 | CL238 | Dữ liệu đến sau reconnect có cùng giá nhưng khác sequence. Kiểm trigger chỉ được phát một lần. |
| CL370 | CL226 | Một đường tick có hai lần quay đầu trong phút. So hai cách nén bar và kết quả TP partial trước SL. |
| CL371 | CL296 | Giữ cùng cực trị, đổi vị trí entry đúng ranh giới hai phút. Kiểm không hồi tố điểm chạm. |
| CL372 | CL176 | Gap qua limit tại Open sau amend cuối phút trước. So giá và clock giữa V4, V5 và BAR1M trên phần giao. |
| CL373 | CL226 | Parent khớp đúng cuối phút, child chỉ được phép hoạt động sau đó. Thay râu trước entry, kiểm không thoát ngược. |
| CL374 | CL228 | Partial TP trước seal, SL chạm tại Open kế, client chưa nhận TP. So hai feedback và restore. |
| CL375 | CL177 | Trailing nâng đỉnh và chạm stop ở hai phía biên phút. Tách đường giá biết thứ tự với bar không biết thứ tự. |
| CL376 | CL239 | Maintenance và trailing không tương thích thì kiểm guard trước entry. Kiểm tách riêng IOC cùng đồng hồ với funding. |
| CL377 | CL175 | FX hết hạn đúng mark dùng cho stop, quote vẫn tươi. Kiểm quyền khớp và kết quả định giá cuối tách riêng. |
| CL378 | CL299 | Hai stop chạm cùng lúc, đảo hướng một mã để tạo lệch long/short. Đối chiếu reserve theo band. |
| CL379 | CL226 | Kết hợp hai phút có TP partial, SL và gap, chia checkpoint tại từng receipt. So fill, fee và account khi chạy liền. |
