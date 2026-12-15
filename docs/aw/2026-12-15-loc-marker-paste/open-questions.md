# Open questions

## Q-1
- Level: non-blocking
- Abuse case: no
- Assumption: chỉ bỏ đúng hai chuỗi `ESC[200~` và `ESC[201~` ở mỗi dòng; các ký tự khác, kể cả các chuỗi điều khiển terminal khác, giữ nguyên.
- Answer: none

Khi dán nhiều dòng, marker có thể nằm ở dòng khác dòng đầu và dòng cuối không, hoặc terminal có gửi chuỗi điều khiển nào khác (ví dụ `ESC[?2004h`) lọt vào nguồn không?

## Q-2
- Level: non-blocking
- Abuse case: no
- Assumption: không sửa các nguồn đã lưu có marker (ví dụ nguồn của việc `2026-12-15-thong-bao-kept-rong`); việc đó ngoài phạm vi work item này.
- Answer: none

Có cần làm sạch các nguồn đã lưu có marker bracketed-paste từ trước khi sửa không?
