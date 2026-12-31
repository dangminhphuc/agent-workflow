# Stage: implement

## Definition
Làm lần lượt từng task theo thứ tự của kế hoạch, mỗi task chỉ xong khi cách chứng minh xong của nó đạt — do máy chạy, hoặc, khi kế hoạch ghi cách đó là kiểm tay, có bản ghi kiểm tay; test và quét bảo mật do máy chạy, kết quả do máy ghi.
Thiếu stage này thì "đã xong" và "test đạt" chỉ là lời agent kể, và thay đổi có thể ra ngoài kế hoạch mà không ai biết.

## Input
| Artifact     | Required | Used for                                                                                     |
|--------------|----------|----------------------------------------------------------------------------------------------|
| work-item    | yes      | điểm xuất phát: thay đổi bắt đầu từ đó và được so với nó; test được chạy trên mã ở điểm xuất phát trước task đầu tiên, và mã đó là mốc để biết phát hiện quét nào là mới |
| requirements | yes      | tiêu chí chấp nhận mà test kiểm; mỗi yêu cầu có test hoặc được kiểm tay (`INV-006`); dấu cần lưu bền thành tri thức bền vững (`CAP-implement-12`) |
| design       | yes      | quyết định và phần mô tả mà các task làm theo; quyết định về phụ thuộc mới; dấu cần lưu bền thành tri thức bền vững |
| task-plan    | yes      | thứ tự task, phần mã mỗi task được đụng, cách chứng minh mỗi task xong                       |

## Output
| Artifact          | Approval | Description                                                                                  |
|-------------------|----------|----------------------------------------------------------------------------------------------|
| change            | no       | thay đổi mã so với điểm xuất phát; test nào kiểm một yêu cầu thì ghi yêu cầu đó; kèm lời khai: file ngoài kế hoạch và lý do, test có sẵn bị sửa hay xoá và lý do, và luật riêng của job type đòi khai (như thư viện đổi phiên bản, `INV-012`); lý do của mỗi chỗ tắt tại chỗ thêm vào; với mỗi phụ thuộc trực tiếp mới, con trỏ tới quyết định hoặc lý do thêm; với mỗi mục được đánh dấu cần lưu bền thành tri thức bền vững, con trỏ tới tài liệu trong thay đổi |
| test-evidence     | no       | kết quả chạy toàn bộ test do máy ghi: một lần trên điểm xuất phát (nếu đã có mã), và trên phiên bản hiện tại của thay đổi |
| task-evidence     | no       | với mỗi task: kết quả cách chứng minh xong do máy chạy, hoặc bản ghi kiểm tay nói ai kiểm, kiểm gì, thấy gì và vì sao không viết test được |
| security-evidence | no       | do máy chạy và ghi trên phiên bản hiện tại của thay đổi: kết quả quét bảo mật (nhóm đã chạy, nhóm tắt kèm lời khai, phát hiện quét mới và có sẵn so với điểm xuất phát, phát hiện bị tắt), kết quả luật máy của repo, kết quả kiểm danh tiếng phụ thuộc, và các ngoại lệ đã đề nghị kèm lý do |

## Capabilities

### CAP-implement-01 — Task chỉ xong khi máy thấy cách chứng minh xong đạt
- Rule: task được làm lần lượt theo thứ tự của kế hoạch — task sau chỉ bắt đầu khi task trước đã xong; một task chỉ được ghi là xong khi máy chạy cách chứng minh xong của nó trên phiên bản của thay đổi lúc đó và đạt, hoặc, nếu kế hoạch ghi cách chứng minh của task là kiểm tay, khi có bản ghi kiểm tay đủ ai kiểm, kiểm gì, thấy gì và vì sao không viết test được; người kiểm tay là người duyệt hoặc một agent khác với agent đang làm task; mọi task của kế hoạch đã xong. Máy chỉ kiểm bản ghi kiểm tay đủ các ý trên; nội dung của nó đúng hay không do `verify` phán.
- Judged by: machine
- Artifact: task-evidence
- Fail example: agent ghi task 2 là xong rồi sang task 3, nhưng test của task 2 chưa từng được máy chạy.

### CAP-implement-02 — Test do máy chạy, và thay đổi không làm hỏng test đang đạt
- Rule: máy chạy toàn bộ test trên điểm xuất phát (nếu đã có mã) trước task đầu tiên, và trên phiên bản hiện tại của thay đổi, rồi ghi kết quả; agent không tự báo kết quả. Mọi test đạt trên thay đổi; riêng test đã không đạt ở điểm xuất phát thì được phép vẫn không đạt.
- Judged by: machine
- Artifact: test-evidence
- Fail example: agent ghi "toàn bộ test đạt", nhưng lần chạy cuối của máy là trước khi agent sửa thêm hai file.

### CAP-implement-03 — Thay đổi nằm trong phần mã của task đang làm
- Rule: mỗi file thay đổi nằm trong phần mã của task đang làm lúc nó đổi, hoặc được khai là ngoài kế hoạch kèm lý do; file đổi khi không có task nào đang làm cũng phải được khai.
- Judged by: machine
- Artifact: change
- Fail example: task "sửa hàm gia hạn phiên" chỉ được đụng mô-đun phiên, nhưng thay đổi sửa cả cấu hình gửi email mà không khai.

### CAP-implement-04 — Test có sẵn bị sửa hay xoá đều được khai
- Rule: mỗi test có ở điểm xuất phát mà thay đổi sửa hay xoá được khai trong thay đổi, kèm lý do.
- Judged by: machine
- Artifact: change
- Fail example: test "phiên hết hạn sau 30 phút" không đạt sau thay đổi, bị xoá, và không có lời khai nào.

### CAP-implement-05 — Quét bảo mật đạt trước khi rời stage
- Rule: máy quét bảo mật thay đổi theo từng nhóm, ghi kết quả, và lần quét phải đạt:
  - Nhóm: secret (mật khẩu, khoá bí mật, mã truy cập ghi trong mã), sast (lỗ hổng trong mã của dự án, tìm bằng cách phân tích mã), sca (lỗ hổng đã công bố trong thư viện bên thứ ba); khi mã ở điểm xuất phát hay trên thay đổi có loại mã tương ứng, thêm IaC (cấu hình sai trong mã khai hạ tầng) và container (lỗ hổng, cấu hình sai của container); và các nhóm lời khai của repo khai thêm. Chỉ lời khai của repo tắt được một nhóm. Nhóm phải chạy là nhóm áp dụng và không bị tắt.
  - So hai lần: máy quét mỗi nhóm phải chạy trên điểm xuất phát (nếu đã có mã) và trên phiên bản hiện tại của thay đổi, bằng cùng phiên bản bộ quét và cùng dữ liệu lỗ hổng (khác thì quét lại điểm xuất phát). Phát hiện quét có ở thay đổi mà không có ở điểm xuất phát là mới, còn lại là có sẵn; điểm xuất phát "chưa có mã", hoặc nhóm không chạy được trên đó, thì mọi phát hiện quét của nhóm là mới.
  - Chặn: mọi secret mới, bất kể độ nghiêm trọng; phát hiện quét mới của nhóm khác có độ nghiêm trọng từ ngưỡng lời khai ghi trở lên (không ghi thì ngưỡng mặc định cố định, agent đang làm việc không đặt hay đổi được, thuộc cách agent làm việc, ngoài interface); secret có sẵn trong file mà thay đổi đụng tới.
  - Chỗ tắt tại chỗ: một phát hiện quét có sẵn mà ở điểm xuất phát đã bị tắt bởi chỗ tắt có ở đó thì không chặn, ở mọi nhóm; riêng phát hiện secret mà nội dung mã ở vị trí của nó khác với điểm xuất phát thì không được coi là đã bị tắt từ trước, và chỉ ngoại lệ gỡ được. Chỗ tắt thay đổi thêm vào và đã khai (`CAP-implement-07`) gỡ chặn cho phát hiện của nhóm khác, không bao giờ cho phát hiện secret: secret đang chặn mà chỉ có chỗ tắt mới thì chỉ ngoại lệ (`CAP-implement-14`) gỡ được. Phát hiện bị tắt vẫn được ghi là bị tắt, kèm chỗ tắt. Chỗ tắt khác không gỡ chặn.
  - Ghi: từng nhóm đã chạy, nhóm tắt kèm lời khai tắt nó, nhóm không áp dụng, và mọi phát hiện quét. Phát hiện secret chỉ ghi vị trí, không bao giờ ghi giá trị (`INV-015`). Phát hiện quét không chặn tới `verify` qua kết quả này.
  - Đạt: mọi nhóm phải chạy đã chạy được trên phiên bản hiện tại và không còn phát hiện quét chặn, trừ các mục có ngoại lệ được xác nhận (`CAP-implement-14`); không đạt thì stage không xong.
  - Cách khớp phát hiện quét giữa hai lần và cách nhận ra loại mã thuộc cách agent làm việc, ngoài interface.
- Judged by: machine
- Artifact: security-evidence
- Fail example: thay đổi ghi thẳng một khoá bí mật vào mã kèm một chú thích tắt đã khai, không ngoại lệ nào được xác nhận, nhưng việc vẫn sang `verify`.
- Pass example: mã ở điểm xuất phát đã có một lỗ hổng sast trong file không bị đụng; nó được ghi là có sẵn và không chặn.

### CAP-implement-06 — Không vi phạm mới luật máy của repo
- Rule: máy chạy mọi luật máy của repo trên điểm xuất phát (nếu đã có mã) và trên phiên bản hiện tại của thay đổi, và ghi kết quả; mốc mới hay có sẵn tính như `CAP-implement-05`, và chỗ tắt tại chỗ tính như ở đó cho phát hiện quét không phải secret. Vi phạm mới không bị tắt, hay luật không chạy được trên phiên bản hiện tại, làm stage không xong, trừ mục có ngoại lệ được xác nhận (`CAP-implement-14`); vi phạm có sẵn chỉ được ghi. Lời khai không có luật máy nào thì kết quả ghi vậy.
- Judged by: machine
- Artifact: security-evidence
- Fail example: lời khai có luật "mọi đường vào phải qua lớp kiểm quyền", thay đổi thêm một đường vào không qua lớp đó, và việc vẫn sang `verify`.

### CAP-implement-07 — Chỗ tắt tại chỗ thêm vào được khai
- Rule: máy tìm, theo mẫu tắt tại chỗ trong lời khai của repo (lời khai không ghi mẫu nào thì theo mẫu mặc định, thuộc cách agent làm việc, ngoài interface), mọi chỗ tắt tại chỗ có trên thay đổi mà không có ở điểm xuất phát; mỗi chỗ được khai trong thay đổi, kèm lý do không rỗng.
- Judged by: machine
- Artifact: change
- Fail example: thay đổi thêm chú thích tắt bộ quét ngay trên dòng ghép chuỗi truy vấn, và không khai gì.

### CAP-implement-08 — Phụ thuộc qua kiểm danh tiếng
- Rule: máy so với điểm xuất phát để tìm phụ thuộc thay đổi đưa vào, kiểm và ghi kết quả:
  - Mỗi phụ thuộc trực tiếp mới (nghĩa ở `CAP-design-02`; tìm trong file khai phụ thuộc, không tính file khoá phiên bản): gói có thật trên kho phân phối gói, đã tồn tại đủ lâu, bản được chọn không vừa phát hành, và file khoá phiên bản ghim nó theo giá trị băm của nội dung.
  - Mỗi phụ thuộc, trực tiếp hay gián tiếp, được thay đổi thêm vào hay đổi phiên bản: bản đó không bị đánh dấu độc hại.
  - Điều nào không đạt hay không kiểm được thì stage không xong, trừ mục có ngoại lệ được xác nhận (`CAP-implement-14`). Các ngưỡng thời gian và nguồn dữ liệu thuộc cách agent làm việc, ngoài interface; agent đang làm việc không đặt hay đổi được. Chỉ lời khai của repo tắt được việc kiểm này, và kết quả ghi là đã tắt.
- Judged by: machine
- Artifact: security-evidence
- Fail example: agent thêm một gói có tên gần giống một thư viện phổ biến, mới xuất hiện trên kho vài ngày, và stage vẫn xong.

### CAP-implement-09 — Phụ thuộc mới trỏ tới quyết định, hoặc ghi lý do
- Rule: mỗi phụ thuộc trực tiếp mới được khai trong thay đổi, kèm con trỏ tới một quyết định trong `design` mà phương án được chọn nêu tên nó; không có quyết định như vậy (kể cả khi việc không có `design`) thì kèm lý do thêm, không rỗng.
- Judged by: machine
- Artifact: change
- Fail example: thay đổi thêm một thư viện xử lý ảnh mà thiết kế không nhắc, không con trỏ, không lý do.

### CAP-implement-10 — Người duyệt xác nhận riêng phụ thuộc mới không có quyết định
- Rule: với mỗi phụ thuộc trực tiếp mới không trỏ tới quyết định nào (`CAP-implement-09`), hay trỏ tới một quyết định do luật duyệt thay, người duyệt đọc phụ thuộc cùng lý do rồi xác nhận riêng, hoặc từ chối; không có phụ thuộc như vậy thì người duyệt không phải làm gì. Người duyệt từ chối thì agent bỏ hay thay phụ thuộc, hoặc viết lại lý do, rồi trình lại (về bước 1 ở mục "Khi nào một stage xong" của trang tổng quan); cách sửa cần đổi task, quyết định hay yêu cầu thì việc quay lại `breakdown`, `design` hay `require` (loại việc không bao giờ chạy `design` thì quay lại `require` thay cho nó).
- Judged by: human
- Artifact: change
- Fail example: việc không có `design` thêm một thư viện mới và sang `verify` mà chưa người duyệt nào xác nhận.

### CAP-implement-11 — Xác nhận phụ thuộc mới có dấu duyệt khớp nội dung
- Rule: mỗi phụ thuộc trực tiếp mới không trỏ tới quyết định nào có dấu duyệt của người duyệt (`CAP-implement-10`), khớp với tên và phiên bản ghi trong file khai phụ thuộc, và với lý do hiện tại.
- Judged by: machine
- Artifact: change
- Fail example: người duyệt xác nhận một thư viện, sau đó agent đổi sang thư viện khác mà dấu duyệt cũ vẫn được tính.

### CAP-implement-12 — Mục cần lưu bền thành tri thức có tài liệu trong thay đổi
- Rule: mỗi yêu cầu (`CAP-require-11`) và quyết định (`CAP-design-06`) được người duyệt đánh dấu cần lưu bền thành tri thức bền vững có tài liệu tri thức bền vững tương ứng do thay đổi thêm hay sửa, và thay đổi ghi con trỏ tới nó. Máy chỉ kiểm là có.
- Judged by: machine
- Artifact: change
- Fail example: quyết định "lưu số lần sai trong bảng người dùng" được đánh dấu cần lưu bền, nhưng thay đổi không thêm hay sửa tài liệu nào cho nó.

### CAP-implement-13 — Người duyệt xác nhận riêng từng ngoại lệ
- Rule: một mục chặn là một phát hiện quét chặn (`CAP-implement-05`), một vi phạm luật máy chặn (`CAP-implement-06`), một điều kiểm danh tiếng không đạt hay không kiểm được của một phụ thuộc (`CAP-implement-08`), hoặc một nhóm quét hay luật máy không chạy được trên phiên bản hiện tại. Với một mục chặn, agent có thể đề nghị ngoại lệ kèm lý do; mục có đề nghị được trình người duyệt, và ba capability trên xét mục đó ở bước 3 mục "Khi nào một stage xong" của trang tổng quan. Người duyệt đọc rồi xác nhận riêng từng mục, hoặc từ chối: mỗi xác nhận phủ đúng một mục, không phủ cả một nhóm phát hiện quét. Ngoại lệ chỉ có hiệu lực cho work item này, và không áp cho lần quét secret của `INV-015`. Không có đề nghị thì người duyệt không phải làm gì. Người duyệt từ chối thì agent sửa để mục không còn chặn rồi cho máy kiểm lại, hoặc viết lại lý do và trình lại (về bước 1 ở mục đó); cách sửa cần đổi task, quyết định hay yêu cầu thì việc quay lại `breakdown`, `design` hay `require` (loại việc không bao giờ chạy `design` thì quay lại `require` thay cho nó), còn cần đổi điểm xuất phát (ví dụ sau khi một việc khác sửa luật hỏng) thì quay lại `plan`.
- Judged by: human
- Artifact: security-evidence
- Fail example: người duyệt trả lời một câu "bỏ qua các lỗi sca" và cả mười hai phát hiện quét được tính là có ngoại lệ.

### CAP-implement-14 — Ngoại lệ có lý do và dấu duyệt khớp nội dung
- Rule: một ngoại lệ chỉ được tính khi `security-evidence` ghi mục, lý do không rỗng, và dấu duyệt của người duyệt (`CAP-implement-13`) đặt cho đúng work item này, khớp với mục, lý do hiện tại và, khi mục chỉ tới một chỗ trong mã, nội dung mã hiện tại ở chỗ đó; một trong các điều đó đổi — kể cả giá trị một secret bị thay ngay tại chỗ cũ — thì dấu duyệt mất hiệu lực. Dấu duyệt gắn với nội dung đó mà không ghi giá trị secret nào.
- Judged by: machine
- Artifact: security-evidence
- Fail example: người duyệt xác nhận ngoại lệ cho một lỗ hổng, sau đó phiên bản thư viện đổi, báo một lỗ hổng khác, mà dấu duyệt cũ vẫn được tính.

## Not in this stage
- Thêm, bỏ hay đổi thứ tự task — quay lại `breakdown`.
- Lựa chọn kỹ thuật mà thiết kế không có — quay lại `design` (loại việc không bao giờ chạy stage đó thì quay lại `require`). Riêng phụ thuộc trực tiếp mới không có quyết định thì không phải quay lại: nó đi đường xác nhận riêng (`CAP-implement-10`).
- Thêm hay bỏ yêu cầu, trả lời câu hỏi mở — thuộc `require` và người duyệt.
- Phán thay đổi đã đạt yêu cầu và thiết kế chưa, lý do tắt tại chỗ có đứng được, tài liệu lưu bền có đúng — thuộc `verify`.
- Merge — chỉ người duyệt merge, sau khi `verify` xong.

## Rationale
- Đã loại: agent tự báo "test đạt" hay "task xong" — chỉ kiểm được điều agent nói, không phải điều đã xảy ra.
- Đã loại: capability `agent`, hay người duyệt cả thay đổi, ở stage này — stage chỉ làm theo kế hoạch đã chia; điều cần phán (thay đổi có đạt yêu cầu không) thuộc `verify`. Người chỉ xác nhận từng điều: phụ thuộc mới chưa ai quyết (`CAP-implement-10`) và ngoại lệ (`CAP-implement-13`).
- Đã loại: dời việc quét mã, hay việc chặn file ngoài kế hoạch, sang `verify` — mã chỉ đổi ở stage này (`verify` không sửa mã), nên chặn lúc stage này kết thúc là sớm nhất và rẻ nhất.
- Đã loại: không có đường ngoại lệ, hay ngoại lệ cho cả nhóm — luật hỏng ở điểm xuất phát, báo nhầm không có chỗ tắt, lỗ hổng chưa có bản sửa sẽ làm việc kẹt mãi; còn ngoại lệ cả nhóm thì mục mới lọt theo.
- Đã loại: không chạy test trên điểm xuất phát, hay chặn cả phát hiện quét có sẵn — không lấy điểm xuất phát làm mốc thì không phân biệt được lỗi do thay đổi với lỗi có sẵn: agent dễ "sửa" test vốn đã không đạt, còn repo cũ thì việc nào cũng kẹt.
