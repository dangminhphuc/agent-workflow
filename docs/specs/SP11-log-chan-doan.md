# SP11 — Log chẩn đoán khi engine chạy ở repo đích

Trạng thái: **người duyệt thiết kế 2026-12-29** (D-226). Quyết định nền: D-047, D-048 (engine tự ghi nhật ký, gom số liệu; giao cho SP4, chưa ai làm), D-154, INV-015.
Mã: `src/aw/journal.py`, `src/aw/logexport.py`, `tools/log_report.py`.

## 1. Mục tiêu và vì sao

Engine chạy ở repo đích, còn người sửa engine ngồi ở repo engine. Hôm nay chỉ còn lại hồ sơ của việc: không biết bước nào tốn giờ, guard chặn
gì, vì sao lệnh chấm hỏng (stderr của nó bị bỏ), engine nổ ở đâu (traceback chỉ hiện trên màn hình, hoặc bị nuốt thành một lời từ chối).
Lát này để lại một file ở máy đang chạy, và một lệnh ở repo engine đọc file đó.

**Mục tiêu:** từ một file xuất ra, trả lời được: bước nào tốn thời gian nhất; phát hiện nào lặp; việc dừng ở đâu, chờ bao lâu; guard và engine từ chối ở
dòng mã nào; lệnh chấm, rà hỏng vì sao; engine lỗi ở đâu.

**Không mục tiêu:** gửi đi đâu; gom nhiều máy; tự sửa hay tự gợi ý luật; đo wrapper `aw/aw.py` và giờ khởi động Python.

**Phản mục tiêu:** log làm engine dừng, chậm thấy được, hay làm bẩn cây git; log thành bằng chứng cho một checker; file log lên GitHub.

## 2. Phương án

| | Được | Mất |
|---|---|---|
| **A. File ở máy, lệnh xuất (người chọn)** | không gì rời máy nếu người không tự mang đi; không vào lịch sử git | người phải tự lấy file |
| B. Đẩy lên nhánh `aw-records` | gom được nhiều máy | nằm trong lịch sử git, khó rút lại |
| C. Dựng lại từ commit và hồ sơ của việc | không thêm gì | thiếu đúng thứ đang mất: giờ chạy, lần bị chặn, lần nổ |

Người thêm: file log **không được đẩy lên GitHub của repo engine**.

## 3. Ghi ở đâu

- `<checkout chính>/.aw/log/<việc>.jsonl`; ngoài một việc thì `repo.jsonl`. Ở checkout chính để còn lại sau khi dọn worktree. `<việc>` đọc từ `HEAD` của
  worktree, không gọi git.
- Thư mục `.aw/log/` tự có `.gitignore` chứa `*`: git bỏ qua cả thư mục ở **mọi** repo, kể cả repo chưa `aw init`.
- Một file quá 4 MiB thì đổi tên thành `<việc>.1.jsonl` (đè bản cũ): mỗi việc tối đa chừng 8 MiB.
- Mỗi dòng ghi bằng một lần `write` ở chế độ nối, nên nhiều tiến trình ghi cùng lúc không trộn dòng. Quyền file `0600`. Không ghi qua liên kết.
- Lỗi khi ghi thì bỏ qua, không nói gì. `AW_LOG=0` tắt hẳn.

## 4. Ghi gì

Mỗi dòng là một đối tượng JSON `aw-log/1`: `at` (UTC), `engine` (phiên bản; chạy từ mã nguồn thì thêm `+src`, vì dòng mã không phải của thẻ), `run` (mã của tiến trình), `work`, `kind`, `name`, `ms`, và tuỳ loại:

| `kind` | Khi nào | Trường thêm |
|---|---|---|
| `command` | hết một lệnh `aw …` | `exit`, `stage`, `step`, `codes`, `items` (số mục), `sig`, `error`, `where` |
| `guard` | mỗi lần hook trước tool | `decision` (`allow`, `deny`, `rewrite`, `broken`), `tool`, `where` |
| `person` | mỗi lần hook của người | `event`, `asked` (tên lệnh `/aw…`), `decision` |
| `judge` | mỗi lượt chấm, rà | `outcome` (`judged`, `session`), `cause`, `where`, `tries` (khi thử lại, SP13); chi phí `asks`, `usd`, `tokens_in`, `tokens_out`, `tokens_cached` (SP12) |
| `run` | mỗi lệnh của dự án engine chạy | `exit`, `tests`, `failed`, `problem` (có hay không) |
| `crash` | mỗi ngoại lệ engine không chờ đợi, kể cả lần bị nuốt | `error` (tên lớp), `frames` |

- **`where`** là dòng mã engine đã tạo ra lời từ chối (`aw/guard.py:223`). Cùng với `engine` nó chỉ đúng câu engine đã nói mà không mang chữ nào của repo đích.
- **`codes`** chỉ gồm mã `CAP-…`, `INV-…`, mã mục (`REQ-1`, `TSK-2`…), và tên cố định của engine (`work-item`, `declaration`, `plan-stage`…).
- **`sig`** là 8 ký tự băm của danh sách mục: hai bước cùng `sig` là cùng một danh sách lỗi.
- **`cause`** của lệnh chấm: `exit:<mã>`, `timeout`, `too-big`, `cannot-start`.
- **`text`** (lời engine nói) và **`said`** (2.000 ký tự cuối của stderr lệnh chấm) là chữ tự do. `text` chỉ có ở bước `fix`, `stuck`, `session`, ở lời từ chối và ở lỗi.
- Tiến trình bị giết giữa chừng thì không có dòng kết. Dòng của các lệnh con đã xong vẫn còn, cùng `run`: bộ đọc báo là “bị cắt ngang”.

**Không bao giờ ghi:** chữ người gõ (lệnh của người và hook của người không có `text`; lý do từ chối của người trong bước `work` cũng không), mã nguồn, đầu ra của
lệnh dự án, tham số dòng lệnh. Ngoại lệ đã biết: thông báo của engine có thể tự trích một dòng cuối của đầu ra (D-154) hay một giá trị ngắn trong artifact;
chúng nằm trong `text`.

**INV-015:** mỗi dòng của `text` và `said` qua bộ quét secret trước khi ghi, dòng giống secret bị thay; dữ liệu cá nhân bị che theo mẫu mặc định; dài quá 2.000 ký tự thì cắt.

## 5. Mang về: `aw log export [--full]`

- Gom mọi file log của repo thành `.aw/log/export/aw-log-<ngày>-<giờ>[-full].jsonl` ở checkout chính (git bỏ qua), in ra đường dẫn. Dòng đầu là `kind: export` với phiên bản
  và sha256 của engine, Python, hệ điều hành.
- **Mặc định** chỉ giữ các trường của một danh sách cho phép: mã, số đo, chỗ trong mã engine. Bỏ `text`, `said`; tên việc đổi thành `w1`, `w2`…
- **`--full`** giữ nguyên mọi trường (có thể có đường dẫn file, tên yêu cầu); lệnh nói rõ điều đó.
- Dòng không đọc được thì bỏ và đếm. Chưa có log thì từ chối.

## 6. Đọc ở repo engine: `python tools/log_report.py <file>`

In ra: bước và lệnh tốn thời gian nhất; chi phí chấm, rà (SP12); phát hiện lặp từ 3 lần liền; chỗ dừng và thời gian chờ; guard chặn; engine từ chối; lệnh chấm, rà hỏng; engine lỗi; lần bị cắt
ngang. Với mỗi `where`, nếu repo có thẻ `v<phiên bản>` thì in kèm dòng mã đó: bản rút gọn vẫn đọc được câu engine đã nói. Engine đã xuất log có sha256 khác bản
mà thẻ ghim (bản dựng thử mang cùng số) thì không in dòng nào, vì đó là dòng của mã khác.

**Không lên GitHub của repo engine:** `.gitignore` có `.aw/` và `aw-log-*` (kể cả báo cáo người lưu cạnh nó); một test đòi không file log nào được git theo dõi; `log_report.py` **từ chối** đọc một file
nằm trong repo engine mà git không bỏ qua (đã đổi tên chẳng hạn), nên không ai làm việc với một file có thể bị `git add` kéo theo. Báo cáo chỉ in ra màn hình.

## 7. Giới hạn đã biết

- Wrapper hỏng (mất mạng, chưa có đệm) thì engine chưa chạy: không có dòng nào.
- `ms` tính từ lúc CLI nhận tham số: không gồm khởi động Python và nạp mã.
- Chỉ một máy; người mang file đi bằng tay.

## 8. Kiểm chứng

Unit cho từng loại dòng, cho che secret, tắt, đầy, và ghi hỏng. E2E với `.pyz`: chạy một việc, xuất, đọc bằng `log_report.py`; cây git sạch sau đó. Mọi kịch bản e2e kiểm thêm: log của nó không có secret, không có
chữ người gõ, không có dòng `crash`.

**Tốc độ hook, đo 2026-12-29** (`.pyz`, chạy xen kẽ với `dev12`): bật hay tắt log không chênh thấy được; so với `dev12` thì chậm thêm 8–11 ms trên chừng 600 ms (guard) và 670 ms
(`Stop`). Mục tiêu ban đầu là 5 ms, **không đạt**: phần thêm là giá biên dịch mã mới, vì `.pyz` không có bytecode. Chấp nhận vì trần 1 s của `Stop` vẫn giữ.
