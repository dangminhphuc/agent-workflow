# Requirements
- Proposed risk: normal
- Risk reason: siết thêm một điều kiện vào một checker có sẵn của stage `implement` (so commit trong bản ghi tái hiện với điểm xuất phát của việc) và làm rõ một câu luật đã có; chỉ thêm một lỗi phải sửa ở `implement` của việc `bugfix` sau `aw sync`, không mở API, quyền, lệnh mới; `Sensitive code` của lời khai là `none`.
- Risk: none

## REQ-1 — Sau khi điểm xuất phát đổi, INV-008 đòi chạy lại test tái hiện ở điểm xuất phát hiện thời
- Sources: src:1.6, src:1.7, src:2.3
- Durable: no

Khi điểm xuất phát của việc (`Base` của work item) khác commit ghi ở `base.commit` của `evidence/reproduction.json` — điều xảy ra sau `aw sync` — thì ở stage `implement` INV-008 báo một lỗi phải sửa trước khi rời stage, kể cả khi bản ghi cũ ghi `base.status` là `failure` và `change.status` là `passed`: nội dung nêu commit của bản ghi, điểm xuất phát hiện thời, và lệnh cần chạy lại (`aw repro test:<file>::<tên>` với đúng test của bản ghi). Sau khi chạy lại `aw repro` ở điểm xuất phát hiện thời (test vẫn `failure` ở đó) và lượt cuối trên thay đổi cho test đó `passed`, INV-008 đạt. Trong backlog của `src:1.7`, việc này chỉ nhận mục INV-008; các mục khác mỗi cái một việc riêng.

### Criteria
- Có unit test trong file test mới của thay đổi: việc `bugfix` có `reproduction.json` ghi `base.commit` là điểm xuất phát cũ, `base.status: failure`, và `change` là `passed` cho phiên bản thay đổi hiện tại; điểm xuất phát của việc đã đổi sang commit khác → `inv_008(ctx)` trả đúng một finding `INV-008`, thông điệp chứa cả hai commit và `aw repro test:`; test đỏ khi chạy trên mã chưa sửa (INV-008).
- Có unit test ở vòng lặp: trong tình huống đó `aw next` ở stage `implement` trả bước `fix`, mục `evidence/reproduction.json`, với dòng lỗi nói hai commit.

## REQ-2 — Hành vi cũ giữ nguyên khi điểm xuất phát chưa đổi
- Sources: src:1.7, src:2.3
- Durable: no

Khi `base.commit` của bản ghi trùng điểm xuất phát của việc, INV-008 phán đúng như trước: cần bản ghi; `base.status` là `failure`; `change.change_version` là phiên bản thay đổi hiện tại; `change.status` là `passed`. Mỗi lời từ chối cũ giữ nguyên chữ.

### Criteria
- Mọi test hiện có của INV-008 và `aw repro` (`tests/engine/test_repro.py`, `tests/engine/test_evidence.py`, kịch bản e2e `bugfix_repro`) đạt mà không sửa.
- Có unit test giữ hành vi cũ, đạt cả ở điểm xuất phát: bốn trường từ chối (chưa có bản ghi; `base.status` không phải `failure`; chưa có kết quả trên phiên bản hiện tại; chưa `passed`) và trường đạt khi `base.commit` trùng điểm xuất phát.

## REQ-3 — Luật và spec nói rõ "điểm xuất phát" là điểm xuất phát hiện thời của việc
- Sources: src:1.7, src:2.3
- Durable: no

Câu Rule của INV-008 ở `interface/invariants.md` nói rõ test tái hiện phải được máy chạy ở điểm xuất phát hiện thời của việc (sau `aw sync` thì chạy lại `aw repro`); spec SP4b2 §5.7 (luật `INV-008`) và spec SP4c2 §5.3 (`aw sync`) ghi cùng điều; `interface/generated/overview.md` được dựng lại khớp.

### Criteria
- Có unit test đọc `interface/invariants.md`: câu Rule của INV-008 chứa cùng lúc cụm "điểm xuất phát hiện thời" và chữ `aw repro`.
- `python -m aw_compiler check --root interface` đạt (`tests/compiler/test_real_interface.py` vẫn đạt; máy chạy trong CI).
- Có unit test đọc spec SP4b2 §5.7 và spec SP4c2 §5.3: mục §5.7 có một câu chứa cùng lúc `INV-008` và "điểm xuất phát hiện thời"; mục §5.3 có một câu chứa cùng lúc `aw repro` và "điểm xuất phát hiện thời".

## Out of scope

| Paragraph | Reason |
|---|---|
| src:1.1 | Tiêu đề của mục D-198; không mang yêu cầu. |
| src:1.2 | Mô tả việc bugfix đã xong (D-198); lịch sử. |
| src:1.3 | Thay đổi của việc đã xong; đã merge. |
| src:1.4 | Danh sách cổng người đã gõ của việc đã xong; lịch sử. |
| src:1.5 | Diễn biến vòng engine của việc đã xong; lịch sử, các phát hiện của nó đã xử lý ở D-199, D-200, D-201. |
| src:1.8 | Ghi chú quan hệ của mục quyết định ("Thay thế: không"); không mang yêu cầu. |
| src:2.1 | Tiêu đề của mục D-202; không mang yêu cầu. |
| src:2.2 | Lời người chọn: là nguồn của uỷ quyền, không phải yêu cầu đối với engine. |
| src:2.4 | Những gì không thuộc phạm vi uỷ quyền; không mang yêu cầu. |
| src:2.5 | Ghi chú quan hệ của mục quyết định ("Thay thế: không"); không mang yêu cầu. |

## No abuse cases

none — việc chỉ thêm một phép so commit vào một checker và làm rõ câu luật; không đọc đầu vào mới, không chạy lệnh mới, không mở API, quyền hay lệnh nào.

## Skipped stages

| Stage | Reason |
|---|---|
| design | Lỗi của engine với luật đã ghi (INV-008 nói "ở điểm xuất phát"; INV-014 nói thứ ở điểm xuất phát thì dùng bản ở đó); cách sửa tự nhiên là một — checker so `base.commit` với điểm xuất phát của việc, báo bằng thông điệp kèm lệnh chạy lại — không có lựa chọn kỹ thuật đáng thành quyết định. |

## Escaped defect
- Caused by earlier change: yes
- Change: `aw sync` (D-173, 2026-12-18; D-186 cho việc đã merge) cho phép điểm xuất phát của việc đổi giữa chừng; checker `inv_008` (SP4b2, 2026-12-07) viết lúc điểm xuất phát không đổi sau khi việc mở, nên chỉ đọc `status`, không so commit.
- Missed by: `verify` của các việc có `sync` (D-183, D-186) — đều không phải `bugfix`, nên INV-008 không được chạy trên đường `sync`; không test nào dựng việc `bugfix` rồi `sync`.
- Why: INV-014 ("cái gì có ở điểm xuất phát thì luôn dùng bản ở đó") được hiểu là về lời khai và file hàng rào, không được dẫn sang bằng chứng tái hiện; đến việc D-198 (`bugfix`, ba lần `sync`) mới lộ, và ở đó vô hại vì bản sửa không đụng mã được tái hiện.
- Proposal: luật máy của repo — checker so commit, test mới ở file mới (việc này); không cần sửa lời khai.
