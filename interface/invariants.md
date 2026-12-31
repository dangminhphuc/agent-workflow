# Invariants

Luật nối nhiều stage, luôn do máy kiểm. Mỗi luật có các trường:

- **Rule** — điều phải đúng.
- **Checked at** — phải đúng khi kết thúc stage nào.
- **Warned from** — không bắt buộc: từ stage này trở đi, vi phạm được báo nhưng không chặn, để sửa sớm khi còn rẻ; tới stage ở Checked at thì chặn.
- **Only for** — không bắt buộc: chỉ áp cho job type nào. Không có trường này = áp cho mọi loại việc.
- **Fail example** — một ví dụ vi phạm.
- **Why** — vì sao cần.

### INV-001 — Chỉ dùng artifact đã duyệt và chưa bị sửa sau khi duyệt
- Rule: mọi artifact đã có, ghi Approval `yes` ở bảng Output của stage tạo ra nó, phải có dấu duyệt khớp với nội dung hiện tại.
- Checked at: all
- Fail example: người duyệt danh sách 5 yêu cầu; agent thêm yêu cầu thứ 6 rồi chạy stage `design` trên danh sách mới mà không ai duyệt lại.
- Why: người duyệt một nội dung thì stage sau phải dùng đúng nội dung đó, không phải một bản đã đổi mà không ai thấy.

### INV-002 — Câu hỏi chặn review đã được trả lời trước khi merge
- Rule: khi `review-report` cho phán quyết "nên merge", mọi câu hỏi mở mức `review-blocking` đã có câu trả lời của người duyệt. Lượt rà cho "không nên merge" không cần, vì nó không dẫn tới merge.
- Checked at: verify
- Fail example: câu hỏi "có cần ghi log mỗi lần đăng nhập thất bại không?" mức `review-blocking` chưa ai trả lời, nhưng `verify` đã xong và thay đổi chờ merge.
- Why: mức `review-blocking` chỉ có nghĩa nếu có luật buộc câu trả lời trước merge; không có luật thì nó không khác `non-blocking`.

### INV-003 — Mọi task truy về yêu cầu hoặc phát hiện, mọi yêu cầu và phát hiện cần sửa có task
- Rule: mọi task phục vụ ít nhất một yêu cầu có thật hoặc sửa một phát hiện có thật của `verify`; mọi yêu cầu có ít nhất một task phục vụ; mọi phát hiện mà `review-report` hiện tại đòi sửa có ít nhất một task ghi là sửa nó.
- Checked at: breakdown
- Fail example: danh sách có 6 yêu cầu, kế hoạch chỉ có task cho 5; yêu cầu thứ 6 không ai làm mà không ai biết.
- Why: task không truy về đâu là việc thừa không ai duyệt; yêu cầu không có task là việc bị bỏ quên.

### INV-004 — Task chỉ dựa trên quyết định có trong thiết kế
- Rule: mọi quyết định mà một task ghi là dựa vào đều có trong thiết kế.
- Checked at: breakdown
- Fail example: task ghi dựa vào quyết định "dùng bộ nhớ đệm phân tán", nhưng thiết kế không có quyết định nào như vậy.
- Why: task dựa vào quyết định không có trong thiết kế là lựa chọn kỹ thuật lọt vào mà người duyệt chưa thấy.

### INV-005 — Artifact được dựng từ bản hiện hành của input
- Rule: mỗi artifact ghi nó được dựng từ phiên bản nào của từng input, và các phiên bản đó trùng với nội dung hiện tại của input. Không tính hai input: `open-questions` — câu trả lời khác giả định đã buộc sửa `requirements` (`CAP-require-05`, `CAP-verify-03`), còn câu khớp giả định không làm gì cũ; và `review-report` khi kiểm ở `verify` — kế hoạch chỉ cần dựng từ báo cáo của lượt rà trước.
- Checked at: verify
- Warned from: design
- Fail example: người duyệt trả lời một câu hỏi mở làm danh sách yêu cầu đổi và được duyệt lại, nhưng thiết kế và kế hoạch vẫn dựng từ danh sách cũ.
- Why: dấu duyệt chỉ bảo đảm một artifact không đổi sau khi duyệt; nó không bảo đảm artifact đó còn khớp với input đã đổi.

### INV-006 — Mọi yêu cầu có test, hoặc được kiểm tay có lý do
- Rule: mỗi yêu cầu có ít nhất một test ghi là kiểm nó, hoặc có một task phục vụ nó mà kế hoạch ghi cách chứng minh là kiểm tay và `task-evidence` có bản ghi kiểm tay của task đó, kèm lý do vì sao không viết test được.
- Checked at: implement
- Fail example: yêu cầu "khoá tài khoản sau 5 lần đăng nhập sai" không có test nào ghi là kiểm nó; mọi task vẫn xong vì test của từng task chỉ kiểm hàm đếm số lần sai.
- Why: task xong không có nghĩa yêu cầu đạt; liên kết yêu cầu → test là thứ `verify` dựa vào để phán từng yêu cầu.

### INV-007 — Mọi yêu cầu có phán quyết trong báo cáo rà
- Rule: mọi yêu cầu có thật có một phán quyết hợp lệ trong `review-report` hiện tại.
- Checked at: verify
- Fail example: danh sách có 6 yêu cầu, báo cáo rà phán quyết 5; yêu cầu thứ 6 không ai nhìn mà báo cáo vẫn được xác nhận.
- Why: báo cáo chỉ phủ một phần yêu cầu thì "nên merge" chỉ đúng với phần đó; người duyệt xác nhận mà không biết có chỗ chưa ai nhìn.

### INV-008 — Test tái hiện lỗi đỏ trên mã chưa sửa, xanh sau khi sửa
- Rule: `reproduction-evidence` ghi một test mà máy đã chạy trên mã chưa sửa — điểm xuất phát hiện thời của việc, chỉ thêm chính test đó — và không đạt; và cùng test đó máy chạy trên phiên bản hiện tại của thay đổi và đạt. Điểm xuất phát của việc đổi (sau aw sync) thì máy chạy lại aw repro ở điểm xuất phát mới.
- Checked at: implement
- Only for: bugfix
- Fail example: test tái hiện được viết sau khi đã sửa mã, nên chưa từng được máy chạy trên mã chưa sửa.
- Why: một test chưa từng đỏ trên lỗi thì không chứng minh nó bắt được lỗi đó.

### INV-009 — Yêu cầu không thêm hành vi
- Rule: mỗi yêu cầu ghi một loại: giữ hành vi, tái cấu trúc, hoặc — chỉ với `perf` — mục tiêu hiệu năng bằng số; mỗi yêu cầu giữ hành vi có ít nhất một test có ở điểm xuất phát ghi là kiểm nó.
- Checked at: implement
- Warned from: require
- Only for: refactor, perf
- Fail example: việc refactor có yêu cầu "hiện thông báo lỗi mới khi đăng nhập sai", không ghi loại nào.
- Why: loại việc không thêm hành vi được làm nhẹ hơn; yêu cầu thêm hành vi lọt vào thì đi đường nhẹ mà không ai duyệt như một tính năng.

### INV-010 — Không xoá test có sẵn
- Rule: không test nào có ở điểm xuất phát bị thay đổi xoá; đổi tên hay chuyển chỗ một test là sửa, phải khai như mọi test bị sửa.
- Checked at: implement
- Only for: refactor, perf
- Fail example: refactor mô-đun phiên xoá test "phiên hết hạn sau 30 phút" vì nó gọi hàm đã đổi tên, dù đã khai lý do.
- Why: với việc không đổi hành vi, test có sẵn là bằng chứng hành vi cũ còn đúng; xoá nó là bỏ bằng chứng.

### INV-011 — Số đo trước và sau do máy ghi
- Rule: `performance-evidence` có số đo trên điểm xuất phát và trên phiên bản hiện tại của thay đổi, cùng một cách đo, do máy chạy và ghi.
- Checked at: implement
- Only for: perf
- Fail example: agent ghi "nhanh hơn 40%" nhưng chỉ có số đo sau khi thay đổi.
- Why: không có số đo trước do máy ghi thì mục tiêu hiệu năng chỉ là lời agent kể.

### INV-012 — Không đụng mã production, thư viện đổi được khai
- Rule: không file nào của thay đổi là mã production (nghĩa ở job-types.md); mỗi thư viện đổi phiên bản được khai trong lời khai của thay đổi (như file ngoài kế hoạch), kèm phiên bản cũ và mới.
- Checked at: implement
- Only for: chore
- Fail example: việc "cập nhật tài liệu" sửa thêm một dòng trong mô-đun thanh toán.
- Why: `chore` không chạy `design`; không chặn mã production thì nó thành lối tắt cho mọi thay đổi.

### INV-013 — Stage tuỳ chọn bị bỏ có người duyệt việc bỏ
- Rule: với việc `bugfix` hay `refactor` có mức rủi ro `high`, `design` phải chạy dù là stage Optional của loại việc. Với mỗi stage Optional khác mà việc này không chạy, việc bỏ phải được ghi trong `requirements`, kèm lý do; dấu duyệt của `requirements` phủ việc bỏ đó (`INV-001`).
- Checked at: breakdown
- Fail example: việc `bugfix` đi thẳng từ `require` sang `breakdown`, `requirements` không ghi bỏ `design`.
- Why: bỏ một stage là bỏ một lớp bảo đảm; người duyệt phải thấy và đồng ý, không để agent tự chọn đường nhẹ.

### INV-014 — Lời khai và file hàng rào được đọc ở điểm xuất phát, lời khai được đọc đã được duyệt
- Rule: luật dựa vào lời khai của repo đọc bản ở điểm xuất phát, và bước kiểm chạy bằng file hàng rào ở điểm xuất phát: cái gì có ở điểm xuất phát thì luôn dùng bản ở đó, không dùng bản mà thay đổi đã sửa. Cái gì không có ở điểm xuất phát (kể cả khi điểm xuất phát là "chưa có mã") thì thay riêng cho cái đó: không có lời khai của repo thì luật đọc bản lời khai mà người duyệt đã duyệt gần nhất — nội dung sửa sau lần duyệt đó chưa được đọc cho tới khi được duyệt —, và toàn bộ lời khai, kể cả phần sửa đó, tính là phần thay đổi đụng tới; không có một file hàng rào thì bước kiểm dùng bản hiện tại của file đó, dù chưa được duyệt, và toàn bộ file đó tính là phần thay đổi đụng tới (`INV-018`). Bản lời khai được đọc luôn có dấu duyệt khớp với nội dung của nó, kể cả ở work item đầu tiên: lời khai chưa được duyệt thì không bao giờ được đọc.
- Checked at: all
- Fail example: thay đổi sửa cấu hình của bộ quét bảo mật có ở điểm xuất phát để bỏ qua một thư mục, và lần quét chạy bằng cấu hình mới này.
- Why: thay đổi sửa được luật đang kiểm nó, hay lời khai chưa ai duyệt được đem dùng, thì luật tự nới mà không ai thấy.

### INV-015 — Thứ quy trình lưu bền được quét secret trước khi lưu
- Rule: mọi thứ quy trình lưu bền — như bản chữ nguồn, artifact, bằng chứng —, trừ mã của `change` (mã được quét theo `CAP-implement-05`), được máy quét secret (mật khẩu, khoá bí mật, mã truy cập…) trước khi lưu, và chỉ được lưu khi lần quét không thấy secret nào; lời khai của repo không tắt được luật này.
- Checked at: all
- Fail example: bằng chứng chạy test được lưu nguyên đầu ra của một lệnh in biến môi trường, trong đó có mật khẩu cơ sở dữ liệu.
- Why: secret đã lưu bền thì không thu hồi được.

### INV-016 — Mọi phán đạt của agent có con trỏ giải được
- Rule: phán "đạt" của agent (dòng `agent` ở bảng "Giá trị" của trang tổng quan), ở capability có Judged by agent của bất cứ stage nào, chỉ được tính khi nó có con trỏ và máy giải được con trỏ đó.
- Checked at: all
- Fail example: agent rà phán một yêu cầu "đạt" và trỏ tới một test không có trong mã, nhưng phán quyết vẫn được tính.
- Why: "đạt" không trỏ tới đâu thì trông như đã kiểm xong mà không ai thấy agent dựa vào gì.

### INV-017 — Lệnh agent chạy nằm trong quyền của stage
- Rule: mỗi lệnh agent chạy trong một stage nằm trong quyền chạy lệnh của stage đó ở mục "Quyền theo stage" của trang tổng quan; máy chặn lệnh ngoài quyền trước khi chạy hoặc, khi không chặn trước được, đối chiếu nhật ký các lệnh đã chạy với quyền đó. Lượt chạy stage mà một lệnh ngoài quyền đã chạy thì không hợp lệ và stage phải chạy lại; người duyệt không bỏ qua được.
- Checked at: all
- Fail example: ở stage `design`, agent chạy một lệnh cài thư viện để thử một phương án, và stage vẫn được coi là xong.
- Why: lệnh ngoài quyền là đường để nội dung không tin cậy hay một bước sai của agent gây hậu quả mà không artifact đã duyệt nào cho phép.

### INV-018 — Phần lời khai và file hàng rào bị đụng được duyệt riêng trước khi merge
- Rule: khi `review-report` cho phán quyết "nên merge", mỗi phần của lời khai của repo hay của file hàng rào mà thay đổi đụng tới đã được người duyệt duyệt riêng, với dấu duyệt khớp với nội dung hiện tại của phần đó. Một lần người duyệt duyệt toàn bộ lời khai của repo tính là duyệt riêng cho các phần bị đụng của lời khai, không tính cho file hàng rào; xác nhận `review-report` không tính là duyệt riêng. Lượt rà cho "không nên merge" không cần, vì nó không dẫn tới merge.
- Checked at: verify
- Warned from: implement
- Fail example: thay đổi hạ một ngưỡng trong lời khai của repo, người duyệt chỉ xác nhận báo cáo rà cho "nên merge" mà không duyệt riêng chỗ hạ ngưỡng, và `verify` vẫn xong.
- Why: thay đổi nới luật cho các việc sau thì người duyệt phải thấy và đồng ý đúng chỗ nới đó.

### INV-019 — Quyết định theo luật nằm trong danh sách đóng và trỏ tới một luật có dấu của người duyệt
- Rule: mỗi quyết định theo luật ghi kèm nguyên văn luật và dấu duyệt của người cho luật đó; luật còn hiệu lực lúc quyết; điều được quyết là một trong: chọn sửa hay bỏ qua một phát hiện mức nên sửa (`CAP-verify-08`), đặt dấu cần lưu bền (`CAP-require-11`, `CAP-design-06`), xác nhận phạm vi (`CAP-plan-03`), duyệt yêu cầu (`CAP-require-04`), duyệt thiết kế (`CAP-design-04`); và khi có `review-report`, báo cáo liệt kê đủ các quyết định đó.
- Checked at: all
- Fail example: một luật “tự bỏ qua phát hiện nhỏ” được dùng để bỏ qua một phát hiện mức chặn.
- Why: luật rộng hơn chỗ người nghĩ tới thì mở một chặn an toàn mà không ai thấy.
