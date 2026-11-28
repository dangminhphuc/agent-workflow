# Stage: breakdown

## Definition
Chia thiết kế đã duyệt thành các task nhỏ có thứ tự, mỗi task nói nó phục vụ yêu cầu nào (hoặc sửa phát hiện nào của `verify`), được đụng phần mã nào, và làm sao chứng minh nó xong.
Thiếu stage này thì `implement` tự chọn thứ tự và phạm vi, không ai kiểm được một thay đổi có ra ngoài kế hoạch không, và "xong" không có tiêu chí.

## Input
| Artifact      | Required | Used for                                                                                     |
|---------------|----------|----------------------------------------------------------------------------------------------|
| work-item     | yes      | điểm xuất phát: số file mà phần mã của mỗi task khớp được đếm trên mã ở đó (`CAP-breakdown-04`) |
| requirements  | yes      | mỗi task phục vụ một hay nhiều yêu cầu; mọi yêu cầu phải có task. Yêu cầu hay thiết kế đổi sau khi kế hoạch đã có thì kế hoạch được dựng lại từ bản mới (`INV-005`) |
| design        | yes      | task làm theo các quyết định và phần mô tả của thiết kế đã duyệt; không thêm lựa chọn kỹ thuật mới |
| review-report | no       | phát hiện của lượt `verify` trước mà chưa có task sửa; phát hiện không đụng tới quyết định hay yêu cầu thành task mới, **nối thêm** vào cuối kế hoạch đã có — task cũ giữ nguyên, không sửa, không đổi thứ tự. Phát hiện đã đi qua `require` hay `design` thì kế hoạch dựng lại từ yêu cầu hay thiết kế mới, như dòng trên |

## Output
| Artifact  | Approval | Description                                                                                       |
|-----------|----------|---------------------------------------------------------------------------------------------------|
| task-plan | no       | danh sách task có thứ tự; mỗi task ghi yêu cầu nó phục vụ hoặc phát hiện nó sửa, quyết định nó dựa vào (nếu có), phần mã (file hay nhóm file) nó được đụng, và cách chứng minh nó xong; task vượt ngưỡng số file ghi thêm lý do |

## Capabilities

### CAP-breakdown-01 — Mỗi task đủ thông tin để làm và để kiểm
- Rule: mỗi task ghi ít nhất một yêu cầu nó phục vụ hoặc một phát hiện nó sửa, phần mã nó được đụng, và một cách chứng minh xong; không trường nào rỗng hay để chỗ trống.
- Judged by: machine
- Artifact: task-plan
- Fail example: task "dọn dẹp mã đăng nhập" không ghi yêu cầu nào, và cách chứng minh xong để trống.

### CAP-breakdown-02 — Task đủ nhỏ, thứ tự làm được
- Rule: mỗi task làm trọn và kiểm được trước khi sang task kế, và sau khi xong thì test đang có vẫn đạt; task nào cần kết quả của task khác thì đứng sau task đó.
- Judged by: agent
- Artifact: task-plan
- Fail example: task 1 là "viết test cho hàm gia hạn phiên" trong khi hàm đó chỉ được tạo ở task 3.

### CAP-breakdown-03 — Không lựa chọn kỹ thuật nào ngoài thiết kế
- Rule: một agent không viết kế hoạch đọc nó và không thấy task nào đưa vào một lựa chọn đáng thành quyết định (theo ngưỡng ở trang `design`) mà thiết kế không có.
- Judged by: agent
- Artifact: task-plan
- Fail example: thiết kế không nói gì về cơ sở dữ liệu, nhưng task 2 ghi "chuyển bảng phiên sang cơ sở dữ liệu khác".

### CAP-breakdown-04 — Task có phần mã vượt ngưỡng ghi lý do
- Rule: với mỗi task, máy đếm số file có ở điểm xuất phát mà phần mã của task khớp (điểm xuất phát "chưa có mã" thì số đó là 0); số đó vượt ngưỡng số file mà lời khai của repo ghi thì task ghi lý do, không rỗng. Lời khai không ghi ngưỡng này thì dùng ngưỡng mặc định: một giá trị cố định mà agent đang làm việc không đặt hay đổi được, thuộc cách agent làm việc, ngoài interface. Khi task được nối thêm vào kế hoạch đã có, capability này, `CAP-breakdown-05` và `CAP-breakdown-06` chỉ áp cho các task mới nối.
- Judged by: machine
- Artifact: task-plan
- Fail example: ngưỡng là 20 file, task ghi phần mã là toàn bộ mã nguồn, khớp 400 file, và không ghi lý do nào.

### CAP-breakdown-05 — Người duyệt xác nhận riêng lý do vượt ngưỡng
- Rule: với mỗi task vượt ngưỡng (`CAP-breakdown-04`), người duyệt đọc phần mã cùng lý do của task rồi xác nhận riêng lý do đó, hoặc từ chối. Đây không phải duyệt cả kế hoạch (`task-plan` vẫn Approval `no`), và không task nào vượt ngưỡng thì người duyệt không phải làm gì. Người duyệt từ chối thì agent thu hẹp phần mã, chia task, hoặc viết lại lý do, rồi trình lại (về bước 1 ở mục "Khi nào một stage xong" của trang tổng quan); cách sửa cần đổi một quyết định hay một yêu cầu thì việc quay lại `design` hay `require`.
- Judged by: human
- Artifact: task-plan
- Fail example: task khớp 400 file ghi lý do "đổi tên một hàm dùng khắp nơi", không người duyệt nào xác nhận, nhưng việc đã sang `implement`.

### CAP-breakdown-06 — Lý do vượt ngưỡng có dấu duyệt khớp nội dung
- Rule: mỗi task vượt ngưỡng (`CAP-breakdown-04`) có dấu duyệt của người duyệt cho lý do của nó (`CAP-breakdown-05`), khớp với phần mã và lý do hiện tại của task.
- Judged by: machine
- Artifact: task-plan
- Fail example: người duyệt xác nhận lý do khi task khớp một thư mục, sau đó agent nới phần mã ra toàn bộ mã nguồn mà dấu duyệt cũ vẫn được tính.

## Not in this stage
- Viết code — thuộc `implement`.
- Chọn cách làm mới mà thiết kế chưa có — quay lại `design`.
- Thêm yêu cầu, bỏ hay hoãn một yêu cầu — quay lại `require`, người duyệt duyệt lại.
- Sửa phát hiện của `verify` mà đụng tới quyết định hay yêu cầu — quay lại `design` hay `require` trước; task sửa nó sau đó vẫn ghi phát hiện đó.

## Rationale
- Đã loại: người duyệt duyệt cả kế hoạch — kế hoạch chỉ chia việc đã duyệt; máy kiểm rằng nó chỉ trỏ tới yêu cầu và quyết định có thật, agent kiểm nó không thêm lựa chọn mới, nên một cổng người cho mọi kế hoạch chỉ tốn thời gian. Người chỉ xác nhận lý do của task vượt ngưỡng (`CAP-breakdown-05`).
- Đã loại: cho phép hoãn yêu cầu ngay trong kế hoạch — hoãn là đổi phạm vi mà không ai duyệt; muốn hoãn thì sửa danh sách yêu cầu và người duyệt duyệt lại.
- Đã loại: task không ghi phần mã được đụng — không kiểm được thay đổi có ra ngoài kế hoạch không.
- Đã loại: task kiểu "dọn dẹp toàn bộ mô-đun" — không có tiêu chí xong, nên không bao giờ chứng minh được là xong.
- Đã loại: agent phán phần mã của task có quá rộng không — mơ hồ, dễ cho qua; máy đếm số file theo ngưỡng thì không phải bàn.
