# SP15 — Đo test bằng đột biến

Trạng thái: **đã làm trên nhánh `feat/enhance-1-7`, chờ người xem** (D-230). Luật trong `interface/` **chưa sửa**: câu đề nghị ở §6, người duyệt. Quyết định nền: SP3c §5.3 (bảng `Commands`), SP4c1 (báo cáo rà),
INV-015. Mã: `src/aw/mutation.py`, `src/aw/review.py`, `src/aw/loop.py`. Hướng dẫn: `docs/guide/dot-bien.md`.

## 1. Vì sao

Engine tin một yêu cầu “đạt” khi có test đạt kiểm nó. Test do chính agent viết mã viết ra. Test không kiểm gì vẫn xanh, và độ phủ vẫn cao. Đột biến là phép đo máy làm được cho câu “test này có bắt lỗi không”.

**Mục tiêu:** repo nào có công cụ đột biến thì khai được; đột biến sống ở dòng thay đổi tới được mắt người và agent rà.

**Không mục tiêu:** kèm hay chọn công cụ; đặt ngưỡng điểm; đo cả repo.

**Phản mục tiêu:** một phép đo có nhiễu (đột biến tương đương) thành cổng chặn, hay bắt người chọn từng chỗ một.

## 2. Phương án

| | Được | Mất |
|---|---|---|
| **A. Repo khai lệnh, engine đọc báo cáo theo một khuôn chung (chọn)** | đúng cách engine đang làm với quét (SARIF); không biết ngôn ngữ hay công cụ | công cụ khác khuôn cần một script đổi |
| B. Engine tự tạo đột biến | không cần công cụ | phải biết từng ngôn ngữ |
| C. Để trong lệnh `test` | không thêm gì | mỗi lần chạy test đều đắt; kết quả không tách ra được |

## 3. Lệnh và báo cáo

- `Kind` mới là `mutation`, chỉ ở `implement`, `Report` bắt buộc và là `.json`. Khai nhiều dòng thì dùng dòng đầu.
- Engine thêm các file production mà thay đổi đã thêm hay sửa vào cuối lệnh. Không có file nào thì không chạy.
- Chạy ở `treesetup.checkout(HEAD)`, không ở worktree của việc: công cụ bị ngắt giữa chừng có thể để lại mã đã bị làm hỏng.
- Khuôn đọc: `mutation-testing-elements`, `schemaVersion` 1 hay 2. Đọc `files.<đường dẫn>.mutants[]` với `location.start.line`, `status`, `mutatorName`. Trạng thái lạ, thiếu trường: cả báo cáo hỏng.
- Mã thoát không xét: công cụ dùng nó để nói điểm dưới ngưỡng của mình.
- Chỉ giữ đột biến ở dòng mà `git diff` từ điểm xuất phát thêm vào. `Survived` và `NoCoverage` là sống; `Killed`, `Timeout` là chết; `CompileError`, `RuntimeError`, `Ignored`, `Pending` không tính vào tổng.

## 4. Lúc chạy và chỗ ghi

- Cuối `implement`, sau lượt test cuối, quét và đo hiệu năng; chỉ khi lượt test cuối xanh. Một lần cho mỗi phiên bản thay đổi và mỗi lệnh.
- `evidence/mutation.json`: phiên bản thay đổi, dấu vân tay của lệnh, file đã đo, số đếm theo trạng thái, và chỗ sống (file, dòng, tên phép đổi). Không ghi `replacement` hay `source` của báo cáo: đó là mã (INV-015).
- Chạy hỏng: `state: failed` kèm lý do, và không chặn gì. Không tự chạy lại cho cùng phiên bản.

## 5. Ai thấy

- Báo cáo rà: **một** phát hiện `By: machine`, `Level: should-fix` cho mọi chỗ sống, `Items` kể tối đa 30 chỗ. Một phát hiện là một lần người chọn; mỗi chỗ một phát hiện thì mỗi việc thêm hàng chục lần gõ.
- Gói rà có phần `## Mutation testing`, gồm cả lý do khi chạy hỏng.
- Báo cáo mà người duyệt có một dòng “đột biến: …”.

## 6. Câu luật đề nghị cho `interface/stages/05-verify.md` (người duyệt)

Thêm vào danh sách của `CAP-verify-13`, sau mục “mỗi task có phần mã khai rộng…”:

> - đột biến còn sống ở dòng mà thay đổi thêm hay sửa, khi lời khai của repo có lệnh `mutation`: một phát hiện cho tất cả, kể tối đa 30 chỗ. Lệnh không chạy được thì không có phát hiện, và lý do ghi trong bằng chứng;

Khi chưa có câu này, phát hiện của SP15 là việc engine làm **thêm** so với luật, chỉ ở repo tự khai lệnh. Người không muốn thì bỏ `_mutation_findings` khỏi `review.machine_findings`; phần `## Mutation testing` trong gói
rà vẫn đứng được một mình.

**Câu để người quyết:** việc `high` có nên chặn khi còn đột biến sống không. Đề nghị: chưa, cho tới khi có số liệu của vài việc thật.

## 7. Giới hạn

- Chưa thử với công cụ thật nào; test dùng một công cụ giả ghi đúng khuôn.
- Khối `mutation` chạy tuần tự, làm bước cuối của `implement` lâu thêm tới 60 phút.
