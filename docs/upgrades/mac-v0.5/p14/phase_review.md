# MAC V0.5 · P14 · Installed qualification và chuẩn bị CI

**Goal.** Nghiệm thu local P14-01–05 và SDK56–60 trên scope P00 đã
duyệt. Kiểm lại ca bắt buộc và oracle áp dụng từ P01–P13, đóng gói và
cài sạch, kiểm rollback rồi trình đúng cây nguồn cho hosted CI.
[Unified plan và guide](../../../../upgrade/implement.md#mac-v05-p14)
· [Scope P00](../p00/scope.json).

| Mục | Kết quả local |
| --- | --- |
| P14-01 · Đóng gói | Cài offline CPython 3.12 trên Linux x86-64 ở ngoài checkout. Hai core wheel có cùng SHA-256 và 880 thành viên runtime trùng byte với sdist. Giữ `py.typed`, public imports, đúng ELF và ABI `full-command-v1`. Cả hai role và cặp rollback qua `pip check`. |
| P14-02 · Hồi quy | **2.919 ca pytest riêng mỗi role** trong 28 nhóm. Mỗi role chạy lại 36 vector standalone, 60 vector conditional trên Python và Rust, 96 guard, 66 ca sizing bổ sung, golden transit, Options/QuantLib và triangle. Pilot OKX trên tape P00 giữ NAV 1.000,08180 với execution modeled. Hai role khớp corpus và workload WFO cùng audit retention. |
| P14-03 · Tài liệu và công cụ | Chạy ví dụ public trực tiếp trên cả hai role, chốt cash 996 và NAV 1.026. Tài liệu ghi config, ownership, cutoff, recall theo receipt, restore, WFO và API outputs. Chín gate từ Git archive sạch xác nhận docs, capability và architecture. Rustfmt và Clippy toàn workspace cũng đạt. [Hướng dẫn](../../../alpha_portfolio.md) · [Ví dụ](../../../../examples/mac_shared_capital.py) |
| P14-04 · Rollback | Cài sạch cặp đã phát hành `quantbt-engine 1.3.0` và `quantbt-native 0.4.5` theo hash P00. Legacy portfolio chạy flat và API khớp release baseline. Giữ checkpoint theo hợp đồng bản tạo ra checkpoint. Tái chạy từ đầu vào đã ghim khi đổi release. |
| P14-05 · Cổng CI | Chạy local đúng worker MAC của Native Gate, **88 ca mỗi role**. Core CI và Native Event API 0.4 Gate trên GitHub cần duyệt riêng cho commit chứa biên nhận này. Merge, tag, publish và nghiệm thu cài từ PyPI sau phát hành có cổng riêng. |

**Nguồn đã dựng và kiểm local.** SHA
`12024bff7b0883fb84f481c9276c7fe42bdaa298`, tree
`e95deb1a96ac6119767a74854def98c581ad5152`. Commit chứa hồ sơ P14
chỉ thêm Markdown, biên nhận và mục trong unified plan. Cổng hosted
dùng SHA/tree của commit hồ sơ. Dùng SHA/tree bên trên để tái tạo artifacts
đã kiểm local.

| Artifact local | SHA-256 |
| --- | --- |
| Core wheel trực tiếp và wheel dựng từ sdist | `3043b0503073ddd471236e9d32afd1dcd4745788b023c22013c1ff6aad6d6821` |
| Core sdist | `5639698d841a5703a887f3a893b427d834c2863bdbd08150cde5b5494050887e` |
| Native release wheel | `aacb91266e88fd3cb0f1845d70692c38921a1260acbf476cce50c434412e27ba` |
| Native ELF | `fbfb37fe3196bd62d648b21b0ee41d5523d5f27020b39f338b12434f51b161fa` |

**Sửa trong P14.** Gate Rustfmt lần đầu phát hiện thứ tự một import từ
P10. Đã giữ log lần đó, đổi thứ tự rồi dựng lại toàn bộ artifact. ELF mới
trùng từng byte với ELF P10–P13. Rà độc lập bổ sung lượt replay nguyên
corpus conditional, guard và sizing bên cạnh các ca pytest. Bộ đối
chiếu sizing đã được sửa để đọc đúng tên exit của probe. Giữ log lần
đối chiếu đầu và xác minh lại cùng output. Soát docs
trên Git archive dùng liên kết từ tài liệu tracked đến unified plan
để giữ chi tiết guide local. Sổ module ownership ghi phạm vi và điểm
rá lại của các module vượt ngưỡng.

**Phạm vi và debt.** MAC dùng chung một tài khoản flat lúc mở, linear
net, một đồng quote và một owner trên mỗi instrument, chạy Rust
sequential với audit. Hosted CI đánh giá cùng phạm vi. Các topology nâng
cao, BAR1M trong MAC, margin venue, observed book, paper/live và parity
theo venue giữ các gate riêng. BAR1M standalone tiếp tục opt-in theo
profile. Cổng MAC WFO kiểm Mode 1 và Mode 4 causal audit; Mode 5
diagnostics-first và score/compact có refusal. R05 rộng giữ
`INCONCLUSIVE`. RI có technical readback giới hạn, với production,
signoff phát hành, dữ liệu có thẩm quyền và first look theo sổ RI.
[P12](../p12/phase_review.md) · [P13](../p13/phase_review.md) ·
[Sổ RI](../../ri/CONVERGENCE_SIGNOFF_GATES.md).

**Liên hệ issue theo đúng claim.** Dùng sổ #69–#72 để tham chiếu phạm
vi kế thừa. #69 giữ bài kiểm borrow/quota và carry theo route native,
#70 giữ triangle modeled và rollback, #71 giữ ca chronology/migration
với evidence Original là điều kiện riêng, #72 có APF readback dùng
facts từ shared account. Trạng thái issue và closing keyword cần đối
chiếu với PR promotion và hồ sơ đúng từng clause khi duyệt CI/release.
[Sổ issue và exit theo clause](../../../../upgrade/QUANTBT_NEXT_RELEASE_QUALIFICATION_PLAN_VI.md#next-release-issues)
· [Phạm vi nghiệm thu Q121](../../q121-16/review_scope.md).

**Exit `READY_FOR_HOSTED_CI_APPROVAL`.** Thu hồi 3.216.240.640 byte
và 65.971 inode, xác minh lại 544 tệp giữ lại và trạng thái
source sau cleanup. Biên nhận ghim ordered roster, JUnit, import origin,
hash artifacts và chứng cứ từng work package.
[Biên nhận P14](receipt.json) ·
Raw logs và cleanup `.maturin/mac-v05/gate-s/p14/`.
