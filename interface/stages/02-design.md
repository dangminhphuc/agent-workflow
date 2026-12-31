# Stage: design

## Definition
Chọn cách xây dựng để đạt các yêu cầu, và tách mỗi lựa chọn mà người khác có thể chọn khác và đổi về sau thì tốn thành một quyết định riêng cho người duyệt duyệt.
Thiếu stage này thì lựa chọn kỹ thuật nằm lẫn trong văn xuôi hay trong code, người duyệt không thấy mình đang đồng ý với điều gì, và lựa chọn khó đảo ngược được làm mà không ai quyết.

## Input
| Artifact       | Required | Used for                                                                 |
|----------------|----------|--------------------------------------------------------------------------|
| work-item      | yes      | điểm xuất phát: mã hiện có mà thiết kế phải khớp; mã đó và tri thức bền vững có sẵn về nó phải được đọc trước khi chọn |
| requirements   | yes      | những gì thiết kế phải đạt, mỗi quyết định và mỗi phần mô tả ghi các yêu cầu nó phục vụ; mức rủi ro của việc |
| open-questions | yes      | giả định đang tạm dùng (có thể không có câu hỏi nào), để biết điều nào trong thiết kế còn dựa trên giả định |

## Output
| Artifact | Approval | Description                                                                                   |
|----------|----------|-----------------------------------------------------------------------------------------------|
| design   | yes      | mã hiện có bị đụng tới; tri thức bền vững đã dựa vào hay đi ngược; các quyết định — mỗi cái có vấn đề, các phương án, đánh đổi, phương án được chọn, yêu cầu nó phục vụ, và dấu cần lưu bền nếu người duyệt đặt; các phần mô tả — mỗi phần là một mục nói cách xây dựng một điều, ghi các yêu cầu nó phục vụ; với việc `high`, thêm lý do của người duyệt và lời phản biện của agent ở mỗi quyết định, và phần ranh giới tin cậy |

## Capabilities

### CAP-design-01 — Thiết kế ghi đủ phần bắt buộc, và mọi yêu cầu có chỗ trong đó
- Rule: thiết kế nêu mã hiện có bị đụng tới (hoặc ghi "chưa có mã"), và tri thức bền vững nó dựa vào hay đi ngược (hoặc ghi "không có tri thức liên quan"); mỗi quyết định ghi vấn đề, ít nhất hai phương án kèm đánh đổi, phương án được chọn, và ít nhất một yêu cầu nó phục vụ; mỗi yêu cầu được ít nhất một phần mô tả (không tính quyết định) ghi là yêu cầu nó phục vụ.
- Judged by: machine
- Artifact: design
- Fail example: quyết định "dùng hàng đợi để gửi email" chỉ có một phương án, và không nói phục vụ yêu cầu nào.

### CAP-design-02 — Không có quyết định ngầm, không phần nào lệch quyết định
- Rule: một agent không viết thiết kế đọc nó và không thấy lựa chọn nào đáng thành quyết định mà nằm trong văn xuôi, cũng không thấy phần nào trái với quyết định nó dựa vào. Một lựa chọn đáng thành quyết định khi một người có hiểu biết có thể chọn khác, và đổi nó về sau tốn hơn một lần sửa nhỏ: đụng nhiều chỗ, đụng dữ liệu đã lưu, đụng giao diện mà hệ thống hay người bên ngoài dùng, hoặc không đảo ngược được. Thêm một phụ thuộc trực tiếp mới (thư viện hay gói mà ở điểm xuất phát dự án không khai dùng trực tiếp) luôn là một lựa chọn đáng thành quyết định.
- Judged by: agent
- Artifact: design
- Fail example: phần luồng dữ liệu viết "lưu phiên trong bộ nhớ đệm 30 ngày" — một lựa chọn khó đổi — mà không có quyết định nào cho nó.

### CAP-design-03 — Thiết kế nói rõ cách đạt từng yêu cầu, và không thêm gì ngoài yêu cầu
- Rule: mỗi phần mô tả ghi phục vụ một yêu cầu nói rõ yêu cầu đó được đạt thế nào; thiết kế không thêm hành vi nào mà người dùng hay hệ thống bên ngoài quan sát được nếu yêu cầu không có — cơ chế bên trong để đạt yêu cầu thì không tính.
- Judged by: agent
- Artifact: design
- Fail example: phần mô tả "kiến trúc dịch vụ đăng nhập" ghi phục vụ yêu cầu "đăng nhập trả kết quả trong 2 giây", nhưng không nói gì về thời gian trả kết quả.

### CAP-design-04 — Người duyệt duyệt từng quyết định
- Rule: người duyệt đọc và duyệt từng quyết định (ở việc `normal`, phương án được chọn là do agent chọn), rồi duyệt thiết kế; thiết kế không có quyết định nào vẫn phải được duyệt. Người duyệt không đồng ý điều nào thì agent sửa và trình lại (về bước 1 ở mục "Khi nào một stage xong" của trang tổng quan); yêu cầu hay mức rủi ro sai thì việc quay lại `require`. Một luật uỷ quyền còn hiệu lực cho việc này thay được việc duyệt các quyết định và thiết kế, chỉ khi việc ở mức `normal`.
- Judged by: human
- Artifact: design
- Fail example: thiết kế có ba quyết định, người duyệt mới duyệt hai, nhưng việc đã chuyển sang `breakdown`.

### CAP-design-05 — Tri thức bền vững liên quan được ghi đúng
- Rule: một agent không viết thiết kế đọc tri thức bền vững có sẵn về phần mã bị đụng và không thấy điều nào liên quan mà thiết kế không ghi, hay ghi dựa vào trong khi thiết kế đi ngược nó.
- Judged by: agent
- Artifact: design
- Fail example: tài liệu mô-đun ghi "phiên không lưu ở máy chủ", thiết kế lưu phiên ở máy chủ mà không ghi là đi ngược điều đó.

### CAP-design-06 — Người duyệt đánh dấu quyết định cần lưu bền
- Rule: người duyệt quyết quyết định nào cần lưu bền thành tri thức bền vững (có thể không quyết định nào) và đánh dấu chúng trong `design` trong lúc duyệt (`CAP-design-04`), nên dấu duyệt phủ cả các dấu này; chỉ người duyệt, hay agent theo một luật tự quyết còn hiệu lực, đặt dấu; dấu người duyệt đã đặt hay đã bỏ thì agent không đổi, nên quyết định bị sửa vẫn giữ dấu cho tới khi người duyệt bỏ.
- Judged by: human
- Artifact: design
- Fail example: agent tự bỏ dấu cần lưu bền mà người duyệt đã đặt cho quyết định "lưu số lần sai trong bảng người dùng".

### CAP-design-07 — Việc rủi ro cao: người duyệt chọn phương án
- Rule: khi mức rủi ro của việc là `high`, stage đi theo thứ tự này, và chưa capability nào của stage được kiểm trước khi đi hết: (1) agent trình các quyết định, mỗi cái có vấn đề, các phương án và đánh đổi, không đề xuất, không xếp hạng; (2) chính người duyệt chọn và ghi lý do bằng lời mình, hoặc đòi thêm hay sửa phương án; (3) agent phản biện lựa chọn, người duyệt giữ hay đổi; (4) agent viết phần còn lại của thiết kế, rồi việc kiểm bắt đầu từ bước 1 ở mục "Khi nào một stage xong" của trang tổng quan. Quyết định mới thêm, hay quyết định đổi phương án hoặc đổi lựa chọn (ở bước (3) hay về sau, kể cả khi sửa sau khi bị từ chối), đi lại thứ tự này: lý do cũ bị bỏ, người duyệt chọn lại và ghi lý do mới, agent phản biện lại.
- Judged by: human
- Artifact: design
- Fail example: việc `high`, agent ghi sẵn "nên chọn phương án A" và người duyệt chỉ trả lời "đồng ý".

### CAP-design-08 — Việc rủi ro cao: mỗi quyết định có lý do của người duyệt và lời phản biện
- Rule: khi mức rủi ro của việc là `high`, mỗi quyết định có lý do chọn được ghi là của người duyệt, và lời phản biện của agent.
- Judged by: machine
- Artifact: design
- Fail example: việc `high` có hai quyết định, một cái không có lý do nào của người duyệt.

### CAP-design-09 — Việc rủi ro cao có phần ranh giới tin cậy
- Rule: khi mức rủi ro của việc là `high`, thiết kế có phần ranh giới tin cậy về dữ liệu lúc sản phẩm chạy (thư viện mới không phải điểm vào của dữ liệu), liệt kê: điểm vào của dữ liệu không tin cậy (dữ liệu từ bên ngoài mà sản phẩm không tin được), điểm kiểm quyền (chỗ sản phẩm kiểm ai được làm gì), và đường đi của dữ liệu nhạy cảm (dữ liệu bị lộ hay bị sửa thì gây hại, như mật khẩu) — loại nào không có thì ghi "không có"; mỗi chỗ vượt ranh giới (nơi dữ liệu hay yêu cầu đi từ phía không được tin sang phía được tin) đã được liệt kê có ghi cách xử lý.
- Judged by: machine
- Artifact: design
- Fail example: phần ranh giới tin cậy liệt kê điểm vào "biểu mẫu đăng nhập" là chỗ vượt ranh giới nhưng không ghi cách xử lý.

### CAP-design-10 — Không sót chỗ vượt ranh giới
- Rule: khi mức rủi ro của việc là `high`, một agent không viết thiết kế đọc yêu cầu, mã bị đụng và thiết kế, và không thấy điều nào phần ranh giới tin cậy (`CAP-design-09`) phải liệt kê, hay chỗ vượt ranh giới nào, bị sót. Cách xử lý thành quyết định theo ngưỡng của `CAP-design-02`, như mọi lựa chọn.
- Judged by: agent
- Artifact: design
- Fail example: việc thêm địa chỉ nhận thông báo từ hệ thống ngoài, nhưng phần ranh giới tin cậy không nêu điểm vào đó.

## Not in this stage
- Viết code, kể cả code mẫu, và viết tài liệu lưu bền cho quyết định được đánh dấu — thuộc `implement`.
- Thêm yêu cầu mới hay đổi mức rủi ro — phải quay lại `require`.
- Chia việc thành các task — thuộc `breakdown`.
- Trả lời câu hỏi mở thay người duyệt — chỉ người duyệt trả lời; thiết kế dùng giả định đã ghi.
- Quyết định việc nhỏ có được bỏ stage này hay không — job type cho phép, người duyệt duyệt việc bỏ (`INV-013`).

## Rationale
- Đã loại: thiết kế là văn xuôi dài để người duyệt đọc soát — người lướt văn xuôi và không thấy đâu là lựa chọn thật; tách thành quyết định thì người quyết thay vì đọc soát.
- Đã loại: agent viết thiết kế tự tìm quyết định ngầm của chính mình — nó không thấy điều nó đã coi là hiển nhiên; agent khác không biết lập luận ban đầu nên đọc như người lạ.
- Đã loại: bắt buộc ít nhất một quyết định — việc không có lựa chọn thật sẽ sinh quyết định giả để qua kiểm.
- Đã loại: tách quyết định ra artifact riêng — hai artifact về cùng một thiết kế sẽ lệch nhau mà không ai thấy.
- Đã loại: chỉ duyệt cả khối (người duyệt bỏ qua quyết định khó nhất); ở việc `high`, agent đề xuất sẵn (người duyệt gật theo); bắt người duyệt tự nghĩ phương án (quá nặng — chọn trước khi nghe ý agent là đủ).
