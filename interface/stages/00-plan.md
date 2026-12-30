# Stage: plan

## Definition
Nhận một việc từ bên ngoài quy trình vào làm, và ghi lại thành work item: loại việc, các nguồn mô tả nó cùng bản chữ của chúng, điểm xuất phát, nhánh đích.
Thiếu stage này thì mọi yêu cầu về sau không có chung một gốc, và việc chạy theo luật của loại việc sai.

## Input
| Artifact             | Required | Used for                                                                                   |
|----------------------|----------|--------------------------------------------------------------------------------------------|
| operational-feedback | no       | sự cố hay phát hiện từ vận hành; thành một nguồn của work item mới. Yêu cầu từ bên ngoài quy trình (ticket, tài liệu, lời người duyệt) không phải artifact: người duyệt hoặc hệ thống bên ngoài đưa thẳng vào stage này |

## Output
| Artifact  | Approval | Description                                                                 |
|-----------|----------|-----------------------------------------------------------------------------|
| work-item | yes      | một việc đã được nhận: loại việc; các nguồn của nó, mỗi nguồn kèm nhãn tin cậy; bản chữ nguồn chia thành đoạn, với dấu che ở chỗ đã bỏ hay che; lời báo cho người duyệt nếu nguồn có secret; điểm xuất phát; nhánh đích |

## Capabilities

### CAP-plan-01 — Work item ghi đủ loại việc, nguồn, điểm xuất phát và nhánh đích
- Rule: mọi work item ghi một loại việc có trong danh sách job type (xem overview), ít nhất một nguồn, một điểm xuất phát — một phiên bản mã nguồn có thật, hoặc "chưa có mã" nếu là dự án mới —, và một nhánh đích.
- Judged by: machine
- Artifact: work-item
- Fail example: work item ghi loại việc là "cải tiến" — không có trong danh sách — và không ghi điểm xuất phát hay nhánh đích.

### CAP-plan-02 — Nguồn chỉ là tham chiếu hoặc lời người duyệt nguyên văn
- Rule: mỗi nguồn là một tham chiếu tới tài liệu có định danh (mã ticket, địa chỉ tài liệu), hoặc lời người duyệt nói với agent, chép nguyên văn; không có nguồn nào là bản tóm tắt hay điều agent tự suy ra. Trong bản chữ của mọi nguồn, kể cả lời người duyệt, chỗ đã thay bằng dấu che (`CAP-plan-06`) không làm mất tính nguyên văn.
- Judged by: agent
- Artifact: work-item
- Fail example: nguồn ghi "khách hàng muốn đăng nhập nhanh hơn" — không trỏ tới tài liệu nào, và không phải câu người duyệt đã nói.
- Pass example: nguồn là ticket PROJ-42, và câu của người duyệt chép nguyên văn: "Đăng nhập chậm quá, sửa đi."

### CAP-plan-03 — Người duyệt xác nhận loại việc, nguồn, điểm xuất phát và nhánh đích
- Rule: người duyệt xác nhận loại việc, danh sách nguồn, nhãn tin cậy của từng nguồn, điểm xuất phát và nhánh đích; cùng lúc đó duyệt các chỗ đã che dữ liệu cá nhân (`CAP-plan-07`) nếu có; sự xác nhận này là việc nhận việc vào quy trình, và có trước khi yêu cầu nào được viết. Sau khi work item đã được xác nhận, máy được dời điểm xuất phát tới đầu nhánh đích đã xác nhận mà người duyệt không phải xác nhận lại, chỉ khi: nhánh đích được ghép vào không có xung đột; và phần nhánh đích mới thêm không đụng lời khai của repo, file hàng rào, tài liệu tri thức mà thiết kế dựa vào, file nào của thay đổi, phần mã của task nào, hay mã hiện có mà thiết kế nêu. Thiếu một điều thì người duyệt xác nhận lại như lần đầu. Máy ghi mỗi lần dời: từ đâu, tới đâu. Một luật uỷ quyền còn hiệu lực cho việc này thay được lần xác nhận đầu, trừ khi có nguồn `untrusted` hay có dữ liệu cá nhân đã che.
- Judged by: human
- Artifact: work-item
- Fail example: agent ghi work item, đặt loại việc là sửa lỗi, rồi chuyển sang `require` khi người duyệt chưa xác nhận.

### CAP-plan-04 — Mỗi nguồn có bản chữ chia đoạn và nhãn tin cậy
- Rule: work item ghi bản chữ của mọi nguồn, chia thành đoạn, và ghi cho mỗi nguồn một nhãn tin cậy: `trusted` hoặc `untrusted`.
- Judged by: machine
- Artifact: work-item
- Fail example: work item ghi mã ticket PROJ-42 nhưng không có chữ của ticket đó và không có nhãn tin cậy.

### CAP-plan-05 — Bản chữ nguồn đã xác nhận không bị sửa
- Rule: từ khi người duyệt xác nhận work item (`CAP-plan-03`), bản chữ nguồn đã ghi không bị sửa hay xoá; nguồn đổi thì bản mới được thêm bên cạnh. Trước lúc đó, bản chữ nguồn được phép ghi lại từ nguồn (ví dụ để che chỗ còn sót hay bỏ chỗ che thừa), và bản ghi cũ bị bỏ hẳn.
- Judged by: machine
- Artifact: work-item
- Fail example: người duyệt đã xác nhận work item, sau đó ticket đổi "khoá 15 phút" thành "khoá 30 phút", và đoạn đã ghi bị chép đè bằng chữ mới.

### CAP-plan-06 — Chỗ bị bỏ hay che có dấu che ghi lý do
- Rule: đoạn mà lần quét secret (`INV-015`) thấy có secret thì máy bỏ trước khi bản chữ nguồn được ghi; mỗi đoạn bị bỏ như vậy, và mỗi chỗ bị che theo `CAP-plan-07`, được thay bằng một dấu che ghi lý do; con trỏ tới đoạn đó vẫn giải được.
- Judged by: machine
- Artifact: work-item
- Fail example: đoạn chứa mật khẩu bị cắt hẳn khỏi bản chữ nguồn, không còn gì để trỏ tới và không ai biết đã có đoạn đó.

### CAP-plan-07 — Chỗ khớp mẫu hay được agent đánh dấu bị che trước khi ghi
- Rule: trừ khi lời khai của repo tắt việc che dữ liệu cá nhân, máy che mọi chỗ trong nguồn khớp mẫu che dữ liệu cá nhân của lời khai và mọi chỗ agent đã đánh dấu là dữ liệu cá nhân, trước khi bản chữ nguồn được ghi; bản chưa che không được lưu.
- Judged by: machine
- Artifact: work-item
- Fail example: lời khai có mẫu che số điện thoại, nhưng bản chữ nguồn được ghi vẫn còn số điện thoại của khách hàng.

### CAP-plan-08 — Secret thấy trong nguồn được báo cho người duyệt
- Rule: mỗi đoạn bị bỏ vì có secret kèm trong work item một lời báo để người duyệt cân nhắc đổi secret đó; lời báo không chặn việc.
- Judged by: machine
- Artifact: work-item
- Fail example: đoạn chứa khoá bí mật dán trong ticket được thay bằng dấu che, nhưng không có lời báo nào, nên khoá đã lộ vẫn được dùng tiếp.

### CAP-plan-09 — Bản chữ nguồn đúng và đủ như nguồn
- Rule: mỗi nguồn được chấm ở bản chép hiện hành — bản mới khai Replaces thay bản cũ, bản cũ chỉ còn là lịch sử; bản hiện hành là chữ của chính nguồn đó lúc ghi, đúng và đủ, không đổi gì ngoài các chỗ thay bằng dấu che (`CAP-plan-06`).
- Judged by: agent
- Artifact: work-item
- Fail example: bản chữ của ticket PROJ-42 thiếu câu cuối "tài khoản quản trị không bị khoá", và không có dấu che nào ở chỗ đó.

## Not in this stage
- Xếp ưu tiên giữa các việc và ước lượng công sức — việc của người, ngoài quy trình.
- Giải thích nguồn nói gì và viết yêu cầu — thuộc `require`.
- Thêm điều nguồn không nói — stage này chỉ trỏ tới nguồn và ghi lại chữ của nguồn; điều nguồn không nói được ghi ở `require` thành câu hỏi mở.
- Đổi secret đã lộ trong nguồn, và xử lý secret hay dữ liệu cá nhân chỉ phát hiện sau khi work item đã được xác nhận — ngoài quy trình.

## Rationale
- Đã loại: để agent tự quyết loại việc — loại việc đổi luật của mọi stage sau, nên chọn sai thì mọi stage sau kiểm sai; người duyệt xác nhận.
- Đã loại: work item chứa bản tóm tắt nguồn — chỗ suy đoán của agent lọt vào mà trông như từ nguồn; chỉ trỏ tới nguồn và ghi chữ của chính nguồn, lời người duyệt chép nguyên văn.
- Đã loại: xếp ưu tiên và ước lượng thành capability — máy không phán được và người làm ngoài quy trình; đưa vào chỉ thành thủ tục không ai kiểm.
- Đã loại: nhận việc không cần người xác nhận — việc sai loại hay sai nguồn đi thẳng vào `require`.
- Đã loại: không lưu bản chữ nguồn, chỉ giữ tham chiếu — nguồn đổi hay mất thì không còn biết yêu cầu dựa vào chữ nào; dữ liệu nhạy cảm được xử lý bằng cách bỏ hay che trước khi ghi.
