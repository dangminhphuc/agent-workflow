# SP22 — Làm nhiều task cùng lúc

Trạng thái: **đã đo, đề xuất chưa làm; chờ người quyết** (D-236). Có mã đo: `tools/waves.py`. Không đổi engine, không đụng `interface/`.

## 1. Câu hỏi

`aw` làm từng task một. Kế hoạch đã khai `Code` của mỗi task, nên máy biết được hai task có thể đụng cùng file hay không. Vậy có nên cho các task không đụng nhau chạy cùng lúc?

## 2. Đo trên các việc đã xong

`python tools/waves.py` đọc kế hoạch và lịch sử commit của các việc trong repo, xếp task thành đợt, rồi tính phần thời gian **bớt được nhiều nhất**.

- Hai task cùng đợt được khi không đường dẫn nào khớp `Code` của cả hai. Task thêm sau một lượt rà thì chờ mọi task trước lượt đó.
- Thời gian một task: từ `aw task start` tới `aw task done`. Khoảng hơn 1 giờ không có commit nào thì không tính.
- Con số là mức trần. Kế hoạch không ghi task nào cần kết quả của task nào, và phép tính bỏ qua phần gộp mã, chạy lại test và va chạm.

| Việc | Task | Đợt | Lần lượt | Song song | Cả việc | Bớt nhiều nhất |
|---|---|---|---|---|---|---|
| `2026-12-17-…` | 1 | 1 | 5 phút | 5 phút | 198 phút | 0% |
| `2026-12-18-…` | 8 | 2 | 112 phút | 37 phút | 720 phút | 10% |
| `2026-12-19-…` | 7 | 2 | 135 phút | 53 phút | 937 phút | 9% |
| `2026-12-22-…` | 2 | 2 | 82 phút | 82 phút | 834 phút | 0% |
| `2026-12-23-…` | 3 | 3 | 50 phút | 50 phút | 277 phút | 0% |
| **Cộng** | | | 384 phút | 227 phút | 2967 phút | **5%** |

Làm task chỉ chiếm khoảng 13% thời gian. Phần còn lại là các stage khác, chờ người, chấm và rà.

## 3. Cái giá

- **`interface/` đang cấm.** `CAP-implement-01`: “task sau chỉ bắt đầu khi task trước đã xong”. `CAP-implement-03` xét file theo “task đang làm”, tức một task duy nhất. Muốn song song thì phải đổi cả hai câu.
- **Bằng chứng yếu đi.** Cách chứng minh của một task đạt trên bản chỉ có task đó, chưa chắc đạt khi gộp với task kia. Hai task không chung file vẫn hỏng nhau được: một bên đổi tên hàm, bên kia gọi hàm đó.
- Mỗi task cần một worktree riêng, nên tốn thêm chỗ, thêm lượt cài phụ thuộc, và nhiều phiên agent cùng tiêu hạn mức.

## 4. Đề xuất: chưa làm

Bớt tối đa 5% không đáng để nới hai luật về bằng chứng. Đo lại bằng `tools/waves.py --repo <repo>` khi có việc ở repo khác. Nên xét lại khi mức trần từ **20%** trở lên ở ít nhất ba việc.

## 5. Bản nháp, nếu sau này làm

1. Kế hoạch thêm trường `After` cho task cần kết quả của task khác. Không có trường này thì vẫn lần lượt.
2. `aw task start --together` mở cả một đợt; mỗi task một worktree con, tách từ cùng một commit.
3. Task đạt cách chứng minh trong worktree của nó thì chờ. Khi cả đợt xong, engine gộp theo thứ tự kế hoạch và **chạy lại cách chứng minh của mọi task** trên bản đã gộp. Chỉ lượt sau này được ghi là bằng chứng.
4. Gộp xung đột, hay chứng minh lại không đạt: bỏ cả đợt gộp, làm lần lượt như hôm nay.
5. Câu cần người duyệt ở `CAP-implement-01`: “các task mà kế hoạch cho làm cùng đợt được bắt đầu cùng lúc; đợt chỉ xong khi cách chứng minh của mọi task trong đợt đạt trên bản đã gộp.”
