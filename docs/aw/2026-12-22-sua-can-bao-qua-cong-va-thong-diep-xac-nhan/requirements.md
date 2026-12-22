# Requirements
- Proposed risk: normal
- Risk reason: hai sửa đổi nhỏ, mỗi lỗi đổi đúng một hành vi quan sát được (commit merge nêu trong cảnh báo qua cổng, và chủ đề commit của `aw confirm rollback`); không đổi việc máy nhận ra merge hay không, cách nhận ra, phiên bản đã merge, nội dung dấu xác nhận; không mở API, quyền, lệnh mới; `Sensitive code` của lời khai là `none`.
- Risk: none

## REQ-1 — Cảnh báo qua cổng nêu cùng commit merge với `delivery-result.md` khi nhánh việc đã đi tiếp sau merge fast-forward
- Sources: src:1.3, src:2.7
- Durable: no

Khi việc đã merge bằng fast-forward và đầu nhánh việc đi tiếp sau merge (các commit bằng chứng của máy, không đổi phiên bản thay đổi), cảnh báo qua cổng lời khai của mỗi lần `aw next` sau đó nêu commit merge là commit mà `delivery-result.md` ghi ở dòng `- Merge commit` (commit mới nhất trên đường first-parent của nhánh đích mà nhánh việc còn giữ), không phải commit đã rà. Khi đầu nhánh việc chưa đi tiếp, hoặc nhánh việc không còn đọc được, kết quả như cũ. Các phát hiện 1, 4, 5, 6 của cùng đoạn không thuộc việc này: việc chỉ sửa phát hiện 2 và 3.

### Criteria
- Có unit test trong file test mới của thay đổi: sau merge fast-forward, đầu nhánh việc đi tiếp một commit chỉ trong `docs/aw/` → `merged.find` trả `commit` đúng bằng đầu nhánh việc lúc merge, `detected` bằng `fast-forward`, `mismatch` bằng `None`.
- Có unit test: trong tình huống đó, cảnh báo qua cổng lời khai (chuỗi `past_gate` của ngữ cảnh) chứa 12 ký tự đầu của cùng commit đó, và `delivery-result.md` ghi dòng `- Merge commit:` với commit đó.
- Có unit test giữ hành vi cũ, đạt cả ở điểm xuất phát: đầu nhánh việc chưa đi tiếp → `commit` là đầu nhánh việc; không có đầu nhánh việc (`head` là `None`) → `commit` là commit đã rà.
- Hai test đầu đỏ khi chạy trên mã chưa sửa (INV-008).

## REQ-2 — Chủ đề commit của `aw confirm rollback` nói đúng theo `Release`
- Sources: src:1.3, src:2.7
- Durable: no

Commit ghi dấu của `aw confirm rollback` có chủ đề nói đúng trường hợp: với `Release: yes` là `aw: người xác nhận phát hành và đường lui`; với `Release: no` giữ `aw: người xác nhận không phát hành và đường lui`. Nội dung dấu xác nhận (đích, digest, người xác nhận, thời điểm) không đổi theo `Release`.

### Criteria
- Có unit test trong file test mới của thay đổi: `delivery.md` với `Release: yes`, người chạy `aw confirm rollback` → commit mới nhất của nhánh việc có chủ đề đúng `aw: người xác nhận phát hành và đường lui`; test đỏ khi chạy trên mã chưa sửa (INV-008).
- Có unit test giữ hành vi cũ, đạt cả ở điểm xuất phát: `Release: no` → chủ đề đúng `aw: người xác nhận không phát hành và đường lui`.

## Out of scope

| Paragraph | Reason |
|---|---|
| src:1.1 | Tiêu đề của mục D-196; không mang yêu cầu. |
| src:1.2 | Cách làm việc trong phiên (lời người chọn, ước tính số lệnh ở các cổng): không phải thay đổi của engine. |
| src:1.4 | `claude setup-token`: đoạn đó tự nói là ngoài phạm vi, chỉ người làm được. |
| src:1.5 | Ý nghĩa của kết quả do agent gõ theo uỷ quyền: cách ghi hồ sơ đã có ở D-196 và D-149, không có gì để sửa. |
| src:1.6 | Rủi ro của việc uỷ quyền: người đã chấp nhận khi chọn; không dẫn tới thay đổi của engine. |
| src:1.7 | Ghi chú quan hệ của mục quyết định ("Thay thế: không"); không mang yêu cầu. |
| src:2.1 | Tiêu đề của mục D-191; không mang yêu cầu. |
| src:2.2 | Kết quả của việc đã xong (sáu yêu cầu đạt): việc đó đã merge, không có gì để làm. |
| src:2.3 | Thiết kế của việc đã xong: lịch sử, không mang yêu cầu mới. |
| src:2.4 | Diễn biến hai lượt rà của việc đã xong: lịch sử, không mang yêu cầu mới. |
| src:2.5 | Diễn biến lần chạy thật với `Release: yes`: số liệu của lần chạy đó; commit merge nêu sai là phát hiện 2, đã có ở REQ-1. |
| src:2.6 | Diễn biến `operate` của lần chạy thật: không có điều bất thường, không mang yêu cầu. |
| src:2.8 | Backlog FIND-19, FIND-20: tài liệu còn stale, thuộc việc tài liệu (SP9), không phải lỗi của engine. |
| src:2.9 | Việc kế theo D-186 (trang "sau khi merge", adapter Claude Code): đã làm ở D-193 và D-195, mỗi việc một mục riêng. |
| src:2.10 | Giữ nhánh và worktree của việc cũ: ghi chú trạng thái, không mang yêu cầu. |
| src:2.11 | Ghi chú quan hệ của mục quyết định ("Thay thế: không"); không mang yêu cầu. |

## No abuse cases

none — việc chỉ đổi commit merge được nêu trong một câu cảnh báo và chủ đề của một commit ghi dấu; không đọc đầu vào nào mới, không chạy lệnh nào mới, không mở API, quyền hay lệnh nào.

## Skipped stages

| Stage | Reason |
|---|---|
| design | Hai lỗi nhỏ, mỗi lỗi có một cách sửa tự nhiên và không có lựa chọn kỹ thuật đáng thành quyết định (cách chọn commit trong một hàm có sẵn; một xâu thông điệp); hành vi cần đạt và test nêu ở tiêu chí của REQ-1, REQ-2. |

## Escaped defect
- Caused by earlier change: yes
- Change: (a) phát hiện 2 — commit `dbd0ef8` (SP4c2 Task 6, 2026-12-07): `merged.find` lấy đầu nhánh việc khi nó còn nằm trên đường first-parent của đích, không thì lấy commit đã rà; D-185 (cảnh báo qua cổng) đưa kết quả đó ra câu người đọc. (b) phát hiện 3 — commit `fdb2e80` (SP4c2 Task 9, 2026-12-07): thông điệp commit cố định của `aw confirm rollback`; SP6a nối `Release: yes` vào cùng lệnh (plan SP6a: "sau đó như `no`: cần `confirm rollback`") mà không đổi thông điệp.
- Missed by: (a) `verify` của SP4c2 — test đơn vị chỉ có đầu nhánh việc còn nằm trên đích, không có ca đầu nhánh đi tiếp sau merge rồi máy được hỏi lại; (b) `verify` của SP6a — không test nào kiểm chủ đề commit, lượt rà chỉ đọc mã.
- Why: (a) trước D-185/D-186 không câu nào người đọc nêu lại mã commit sau khi máy ghi bằng chứng sau merge; hai lượt rà của việc D-186 nhìn cảnh báo mới mà không nhìn cách `merged.find` chọn commit khi nhánh đi tiếp. (b) thông điệp là chi tiết nhỏ không ảnh hưởng kết quả, không có tiêu chí nào kiểm nó.
- Proposal: luật máy của repo — hai test tái hiện ở file test mới của thay đổi này (INV-008) cùng các test giữ hành vi cũ; không cần sửa lời khai hay interface.
