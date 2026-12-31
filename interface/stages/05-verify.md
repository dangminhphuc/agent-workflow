# Stage: verify

## Definition
Một agent không làm ra thay đổi rà độc lập thay đổi so với yêu cầu, thiết kế và kế hoạch, cho phán quyết từng yêu cầu, ghi các phát hiện và đưa ra phán quyết merge; người duyệt đọc và xác nhận phán quyết.
Thiếu stage này thì chính agent làm ra thay đổi tự chấm bài của mình, và lỗi mà test không bắt (yêu cầu bị hiểu lệch, câu trả lời đến muộn bị bỏ sót, mã nhạy cảm không ai đọc) đi thẳng tới merge.

## Input
| Artifact              | Required | Used for                                                                                       |
|-----------------------|----------|------------------------------------------------------------------------------------------------|
| work-item             | yes      | loại việc; điểm xuất phát, mốc của quét động và của số file phần mã; bản chữ nguồn, nơi có ghi chú phát hành của thư viện được nâng (`CAP-verify-11`) |
| requirements          | yes      | mỗi yêu cầu cần một phán quyết; mức rủi ro của việc                                            |
| open-questions        | yes      | câu trả lời của người duyệt (kể cả câu đến sau khi `require` xong) và các câu `review-blocking` còn chờ |
| design                | yes      | thay đổi có làm đúng các quyết định và phần mô tả đã duyệt không; ở việc `high`, phần agent trình mỗi quyết định (`CAP-verify-10`) |
| task-plan             | yes      | thay đổi có nằm trong kế hoạch không, mỗi task có thật sự làm điều nó nói; phần mã mỗi task khai |
| change                | yes      | (do `implement` tạo) thứ được rà, kèm lời khai ngoài kế hoạch, test bị sửa hay xoá, chỗ tắt tại chỗ thêm vào kèm lý do, và tài liệu tri thức bền vững |
| test-evidence         | yes      | (do `implement` tạo) kết quả chạy test do máy ghi, để biết yêu cầu nào đã có test đạt                               |
| task-evidence         | yes      | (do `implement` tạo) kết quả từng task và bản ghi kiểm tay, để phán nội dung bản ghi kiểm tay có đúng không         |
| security-evidence     | yes      | (do `implement` tạo) kết quả quét bảo mật và luật máy của repo do máy ghi, kể cả phát hiện quét và vi phạm không chặn |
| reproduction-evidence | no       | (do `implement` tạo) chỉ có ở việc sửa lỗi: test tái hiện lỗi đỏ trên mã chưa sửa, và xanh sau khi sửa              |
| performance-evidence  | no       | (do `implement` tạo) chỉ có ở việc tối ưu hiệu năng: số đo trước và sau do máy ghi                                  |

## Output
| Artifact      | Approval | Description                                                                                         |
|---------------|----------|-----------------------------------------------------------------------------------------------------|
| review-report | yes      | phiên bản của thay đổi đã rà; phán quyết từng yêu cầu (đạt, đạt một phần, không đạt, hoặc chưa quyết kèm câu hỏi mở đang chờ); các phát hiện, mỗi cái có mức (chặn: phải sửa trước khi merge; nên sửa: không chặn merge, sửa hay không do người duyệt quyết), mô tả, vị trí, yêu cầu liên quan nếu có; các điểm đã xem về bảo mật kèm con trỏ, và với việc `high`, bảng danh mục bảo mật (mỗi hạng mục: đạt kèm con trỏ, không áp dụng kèm lý do, hoặc phát hiện) và kết quả quét động; với việc `bugfix`, các thay đổi hành vi quan sát được kèm con trỏ; đề nghị ngoại lệ kèm lý do, nếu có; phán quyết merge (nên merge hay không); lựa chọn của người duyệt với từng phát hiện mức nên sửa (sửa hay không); các bản ghi người và agent đã rà |

## Capabilities

### CAP-verify-01 — Một agent không làm thay đổi cho phán quyết từng yêu cầu
- Rule: một agent chạy ở phiên làm việc mới, không phải agent đã làm thay đổi, đọc thay đổi và cho phán quyết cho mọi yêu cầu — phán mới, hoặc giữ từ lượt trước theo `CAP-verify-18`; ở lượt có giữ kết luận, agent đọc toàn bộ phần khác giữa phiên bản của lượt được giữ và phiên bản đang rà, cùng những chỗ các phán quyết phải phán lại cần tới —, ghi mỗi phát hiện kèm mức, mô tả và vị trí, rồi cho phán quyết merge. Phán quyết "đạt" chỉ khi agent thấy yêu cầu đạt trong thay đổi — có test đạt kiểm nó, hoặc bản ghi kiểm tay mà agent thấy là đúng — không chỉ vì task của yêu cầu đã xong. Điều người duyệt đã xác nhận riêng — phụ thuộc mới (`CAP-implement-10`), ngoại lệ (`CAP-implement-13`, `CAP-verify-16`), task vượt ngưỡng (`CAP-breakdown-05`) — không phải phát hiện lệch thiết kế hay kế hoạch.
- Judged by: agent
- Artifact: review-report
- Fail example: yêu cầu "khoá tài khoản sau 5 lần sai" được phán "đạt" vì task "đếm lần sai" xong, nhưng thay đổi không khoá tài khoản ở đâu.

### CAP-verify-02 — Báo cáo đủ phán quyết và phán quyết merge khớp với phát hiện
- Rule: báo cáo ghi phiên bản của thay đổi đã rà; mỗi phát hiện đủ mức, mô tả, vị trí; phán quyết merge là "nên merge" chỉ khi không có phát hiện mức chặn, mọi yêu cầu "đạt" (hoặc "chưa quyết" chỉ vì câu hỏi mở mức `non-blocking` còn chờ), lần chạy test và lần quét bảo mật cuối cùng trong bằng chứng đều đạt. Không thoả thì phán quyết merge là "không nên merge". Câu hỏi mở mức `review-blocking` chưa có câu trả lời thì lượt rà cho "nên merge" chưa xong được (`INV-002`). Máy kiểm các điều này; phát hiện hay phán quyết đúng hay sai do agent và người duyệt phán.
- Judged by: machine
- Artifact: review-report
- Fail example: báo cáo ghi một phát hiện mức chặn "mật khẩu ghi vào log" nhưng phán quyết merge là "nên merge".

### CAP-verify-03 — Mọi yêu cầu khớp với câu trả lời của câu hỏi mở nó trỏ tới
- Rule: với mỗi yêu cầu trỏ tới một câu hỏi mở đã có câu trả lời, agent đối chiếu yêu cầu với câu trả lời và ghi mọi chỗ khác nhau thành phát hiện; việc này bắt câu trả lời đến sau khi `require` xong mà yêu cầu chưa được sửa theo (`CAP-require-05`).
- Judged by: agent
- Artifact: review-report
- Fail example: giả định "giữ phiên 30 ngày", người duyệt trả lời "1 ngày" sau khi `require` xong; yêu cầu và thay đổi vẫn là 30 ngày, báo cáo không ghi phát hiện nào.

### CAP-verify-04 — Kiểm thử đầu-cuối chạy trên hệ thống đã ghép
- Rule: kiểm thử đầu-cuối chạy trên hệ thống đã ghép các phần lại, kết quả do máy ghi vào báo cáo; không đạt thì có phát hiện. Capability này bắt buộc với mọi dự án: chưa có công cụ làm được thì lượt rà cho "nên merge" chưa xong. Chỉ bắt buộc ở lượt rà cho phán quyết "nên merge"; lượt cho "không nên merge" không cần.
- Judged by: machine
- Artifact: review-report
- Fail example: báo cáo ghi "kiểm thử đầu-cuối đạt" nhưng không có lần chạy nào do máy ghi.

### CAP-verify-05 — Thay đổi có thể ảnh hưởng tải hay độ trễ được đo với mục tiêu đã nêu
- Rule: mọi thay đổi có thể ảnh hưởng tải hay độ trễ, dù thuộc loại việc nào, được máy đo so với một mục tiêu đã nêu trong yêu cầu, kết quả ghi vào báo cáo. Yêu cầu không nêu mục tiêu nào thì agent rà ghi một phát hiện mức chặn, và việc quay lại `require` để thêm mục tiêu (qua một câu hỏi mở nếu nguồn không nêu). Chỉ bắt buộc ở lượt rà cho phán quyết "nên merge"; lượt cho "không nên merge" không cần.
- Judged by: machine
- Artifact: review-report
- Fail example: thay đổi thêm một truy vấn vào mỗi lần đăng nhập, yêu cầu nêu "trả kết quả trong 2 giây", nhưng không có số đo nào.

### CAP-verify-06 — Mã nhạy cảm được một người đọc
- Rule: nếu người duyệt đã khai một phần mã là nhạy cảm (khai ở đâu thuộc cách agent làm việc, ngoài interface), và thay đổi đụng tới phần đó, thì một người, có tên ghi trong báo cáo và không phải agent, đọc phần đó trước khi merge. Lượt sau được giữ việc đã đọc, hoặc người đó chỉ đọc phần khác, theo `CAP-verify-18`. Máy chỉ kiểm có tên người; người đó đọc kỹ hay không do chính người đó chịu.
- Judged by: human
- Artifact: review-report
- Fail example: thay đổi sửa mô-đun xác thực, được khai là nhạy cảm, nhưng chỗ ghi người đọc bảo mật để trống.

### CAP-verify-07 — Người yêu cầu chấp nhận thay đổi (UAT)
- Rule: những người đã yêu cầu thay đổi chấp nhận nó so với các yêu cầu trước khi merge. Người yêu cầu là người đặt ra việc, có thể trùng với người duyệt; có tên và lời chấp nhận trong báo cáo là đủ. Lời chấp nhận ở lượt trước được giữ khi `CAP-verify-18` và `CAP-verify-19` cho phép. Chỉ bắt buộc ở lượt rà cho phán quyết "nên merge"; lượt cho "không nên merge" không cần.
- Judged by: human
- Artifact: review-report
- Fail example: người đặt yêu cầu chưa xem thay đổi lần nào, nhưng phán quyết merge đã là "nên merge" và được xác nhận.

### CAP-verify-08 — Người duyệt xác nhận phán quyết
- Rule: người duyệt đọc báo cáo — phán quyết từng yêu cầu, các phát hiện, phán quyết merge — rồi duyệt (xác nhận phán quyết) hoặc yêu cầu sửa; báo cáo được duyệt cả khi phán quyết merge là "không nên merge"; nội dung báo cáo đổi sau khi duyệt thì phải duyệt lại. Phát hiện quay lại `breakdown` để sửa gồm mọi phát hiện mức chặn và những phát hiện mức nên sửa mà người duyệt, hay một luật tự quyết còn hiệu lực, chọn sửa; người duyệt đổi được lựa chọn của luật trước khi duyệt báo cáo; phát hiện mà sửa nó phải đổi loại việc thì việc quay lại `plan`.
- Judged by: human
- Artifact: review-report
- Fail example: người duyệt chỉ đọc dòng phán quyết merge "nên merge" rồi xác nhận, bỏ qua hai phát hiện mức nên sửa mà agent đã ghi.

### CAP-verify-09 — Thay đổi khớp tri thức bền vững, quy ước và lý do tắt tại chỗ
- Rule: agent rà đọc thay đổi cùng tri thức bền vững về phần mã bị đụng (kể cả tài liệu thay đổi thêm hay sửa, `CAP-implement-12`), quy ước trong lời khai của repo, và lý do của mỗi chỗ tắt tại chỗ thay đổi thêm vào (`CAP-implement-07`); rồi ghi một phát hiện cho mỗi tài liệu không còn đúng với mã sau thay đổi (mức do agent đặt), mỗi chỗ trái quy ước và mỗi lý do tắt không đứng được (mức nên sửa). Phát hiện nào của lượt rà viết được thành luật máy của repo thì agent ghi thêm một phát hiện mức nên sửa gợi ý luật đó. Phán "đạt" trỏ tới các tài liệu, quy ước và chỗ tắt đã đọc.
- Judged by: agent
- Artifact: review-report
- Fail example: thay đổi bỏ việc lưu phiên ở máy chủ, tài liệu mô-đun vẫn ghi "phiên lưu ở máy chủ", và báo cáo không có phát hiện nào.

### CAP-verify-10 — Việc rủi ro cao: agent không gợi ý phương án
- Rule: khi mức rủi ro của việc là `high`, agent rà đọc `design` hiện tại và ghi một phát hiện, mức do agent đặt, cho mỗi quyết định mà phần vấn đề, phương án hay đánh đổi đề xuất hay xếp hạng một phương án; lời phản biện của agent không tính. Phán "đạt" trỏ tới các quyết định đã đọc.
- Judged by: agent
- Artifact: review-report
- Fail example: việc `high`, phần đánh đổi của một quyết định kết bằng "phương án B rõ ràng tốt hơn", và báo cáo không có phát hiện nào.

### CAP-verify-11 — Thay đổi không vượt giới hạn của loại việc
- Rule: với việc `bugfix`, agent liệt kê mọi thay đổi hành vi mà người dùng hay hệ thống bên ngoài quan sát được trong thay đổi, mỗi cái kèm con trỏ tới chỗ hành vi đúng đã được định nghĩa từ trước (tài liệu, yêu cầu đã duyệt, phiên bản trước); thay đổi hành vi thiếu con trỏ đó là phát hiện mức chặn. Với việc `chore`, với mỗi phụ thuộc trực tiếp đổi phiên bản (`INV-012`), agent đọc ghi chú phát hành của nó từ bản cũ tới bản mới trong bản chữ nguồn của work item: ghi chú nêu thay đổi phá vỡ (mã đang dùng thư viện phải sửa, hay chạy khác đi) là phát hiện mức chặn, không có ngoại lệ — việc không phải `chore`; không có ghi chú phát hành trong bản chữ nguồn là một mục chặn — phát hiện mức chặn, hoặc đề nghị ngoại lệ (`CAP-verify-16`). Lối ra: bỏ việc nâng đó, hoặc quay lại `plan` để đổi loại việc hay thêm ghi chú phát hành vào nguồn.
- Judged by: agent
- Artifact: review-report
- Fail example: việc `bugfix` sửa lỗi đếm sai số lần đăng nhập, thay đổi thêm luôn email báo khoá tài khoản, và báo cáo không ghi thay đổi hành vi đó.

### CAP-verify-12 — Thay đổi được đọc theo góc bảo mật
- Rule: khi thay đổi đụng mã production, agent rà đọc nó tìm lỗi bảo mật theo ý đồ mà quét và luật máy không bắt (như quên kiểm ai sở hữu dữ liệu, ghi mã truy cập vào log), và ghi các điểm đã xem — điểm vào mới, chỗ đọc dữ liệu vào, chỗ ghi log, chỗ kiểm quyền —, mỗi điểm kèm con trỏ tới chỗ trong mã. Khi mức rủi ro của việc là `high`, agent đi thêm qua từng hạng mục của danh mục bảo mật trong lời khai của repo (không ghi thì danh mục mặc định, ngoài interface), mỗi hạng mục ghi đạt kèm con trỏ, không áp dụng kèm lý do, hoặc phát hiện. Mọi phát hiện bảo mật của capability này mức chặn.
- Judged by: agent
- Artifact: review-report
- Fail example: thay đổi thêm đường xem hoá đơn theo mã hoá đơn mà không kiểm hoá đơn thuộc người đang đăng nhập, và báo cáo không có điểm đã xem nào.

### CAP-verify-13 — Máy ghi phát hiện mức nên sửa: phát hiện quét không chặn, phần mã khai rộng
- Rule: máy ghi vào báo cáo phát hiện mức nên sửa cho:
  - mỗi phát hiện quét và vi phạm luật máy của repo mà luật chặn của `CAP-implement-05`, `CAP-implement-06` hay `CAP-verify-14` không coi là chặn (ví dụ có sẵn ở điểm xuất phát, hay mới mà dưới ngưỡng), trừ cái bị tắt tại chỗ; mục mà các luật đó coi là chặn (kể cả mục có ngoại lệ) không bao giờ thành phát hiện mức nên sửa;
  - mỗi task có phần mã khai rộng hơn nhiều so với phần thật sự đổi: số file có ở điểm xuất phát mà phần mã khớp (`CAP-breakdown-04`) chia cho số file trong đó mà thay đổi đã đổi vượt ngưỡng tỉ lệ lời khai của repo ghi (không ghi thì ngưỡng mặc định cố định, agent đang làm việc không đặt hay đổi được, ngoài interface); khớp 0 file thì không tính, khớp ít nhất 1 file mà không đổi file nào thì tính là vượt; trừ task có lý do vượt ngưỡng đã được xác nhận (`CAP-breakdown-05`).
  - Một phát hiện được phủ nhiều mục; mỗi mục thuộc ít nhất một phát hiện.
- Judged by: machine
- Artifact: review-report
- Fail example: task khai phần mã khớp 300 file, thay đổi chỉ đổi 2 file trong đó, và báo cáo không có phát hiện nào.

### CAP-verify-14 — Việc rủi ro cao được quét động trên hệ thống đã ghép
- Rule: khi mức rủi ro của việc là `high`, máy quét bảo mật động (DAST: thử tấn công hệ thống đang chạy) hệ thống đã ghép từ thay đổi và từ điểm xuất phát, cùng phiên bản bộ quét, và ghi kết quả vào báo cáo. Phát hiện quét có trên thay đổi mà không có trên điểm xuất phát là mới (điểm xuất phát chưa có mã hay không ghép chạy được thì mọi phát hiện là mới). Mục chặn: mỗi phát hiện quét mới có độ nghiêm trọng từ ngưỡng của `CAP-implement-05` trở lên, và việc quét trên thay đổi không chạy được (không có công cụ, không có gì chạy được); mỗi mục chặn là phát hiện mức chặn, hoặc có đề nghị ngoại lệ (`CAP-verify-16`). Chỉ bắt buộc ở lượt rà cho phán quyết "nên merge"; lượt cho "không nên merge" không cần.
- Judged by: machine
- Artifact: review-report
- Fail example: việc `high` thêm một trang đăng nhập mới, báo cáo cho "nên merge" mà không có lần quét động nào do máy ghi, cũng không có đề nghị ngoại lệ.

### CAP-verify-15 — Người duyệt duyệt riêng phần lời khai và file hàng rào bị đụng
- Rule: ở lượt rà cho phán quyết "nên merge", người duyệt đọc từng phần của lời khai của repo và của file hàng rào mà thay đổi đụng tới và chưa có dấu duyệt khớp nội dung hiện tại, rồi duyệt riêng phần đó hoặc từ chối (`INV-018`); không còn phần nào như vậy thì người duyệt không phải làm gì. Người duyệt từ chối một phần thì agent rà ghi phần đó thành phát hiện mức chặn, phán quyết merge thành "không nên merge" (`CAP-verify-02`), và lượt rà về bước 1 ở mục "Khi nào một stage xong" của trang tổng quan.
- Judged by: human
- Artifact: review-report
- Fail example: thay đổi sửa cấu hình bộ quét để bỏ qua một thư mục; người duyệt chỉ xác nhận báo cáo "nên merge" mà không đọc riêng chỗ sửa đó.

### CAP-verify-16 — Người duyệt xác nhận riêng từng ngoại lệ
- Rule: chỉ hai loại mục chặn được đề nghị ngoại lệ: phụ thuộc không có ghi chú phát hành trong bản chữ nguồn (`CAP-verify-11`), và mục chặn của quét động (`CAP-verify-14`); mọi phát hiện chặn khác thì không. Với một mục như vậy, agent rà có thể ghi trong báo cáo đề nghị ngoại lệ kèm lý do thay cho phát hiện mức chặn; mục có đề nghị không chặn phán quyết "nên merge" ở bước 1 mà được xét ở bước 3 mục "Khi nào một stage xong" của trang tổng quan (`CAP-verify-17`). Người duyệt đọc rồi xác nhận riêng từng mục, hoặc từ chối, như `CAP-implement-13`; ngoại lệ chỉ có hiệu lực cho work item này. Dấu duyệt của ngoại lệ gắn với mục ("Dấu duyệt" ở trang tổng quan), không phải nội dung của `review-report`: đặt nó không làm mất dấu duyệt của báo cáo (`INV-001`, `CAP-verify-08`); còn đề nghị và lý do là nội dung báo cáo. Không có đề nghị thì người duyệt không phải làm gì. Người duyệt từ chối thì agent rà ghi mục đó thành phát hiện mức chặn (phán quyết merge thành "không nên merge"), hoặc viết lại lý do và trình lại; cả hai về bước 1 ở mục đó.
- Judged by: human
- Artifact: review-report
- Fail example: người duyệt trả lời một câu "bỏ qua kết quả quét động" và mọi phát hiện quét động được tính là có ngoại lệ.

### CAP-verify-17 — Ngoại lệ ở `verify` có lý do và dấu duyệt khớp nội dung
- Rule: một ngoại lệ ở stage này chỉ được tính khi `review-report` ghi mục, lý do không rỗng, và dấu duyệt của người duyệt (`CAP-verify-16`) cho đúng work item này, khớp với mục, lý do hiện tại và nội dung sau mục — chỗ trong mã của phát hiện quét, hay tên và hai phiên bản của phụ thuộc —; một điều đổi thì dấu duyệt mất hiệu lực, như `CAP-implement-14`. Mục có đề nghị mà không có ngoại lệ được tính thì lượt rà cho "nên merge" chưa xong.
- Judged by: machine
- Artifact: review-report
- Fail example: người duyệt xác nhận ngoại lệ cho một phát hiện quét động, sau đó mã ở chỗ đó đổi mà dấu duyệt cũ vẫn được tính.

### CAP-verify-18 — Kết luận chỉ được giữ từ lượt trước khi phần nó dựa vào không đổi
- Rule: một lượt rà được giữ một kết luận của agent rà hay của người từ một lượt trước có báo cáo người duyệt đã xác nhận, thay vì làm lại, chỉ khi phần kết luận đó dựa vào không đổi giữa phiên bản thay đổi của lượt đó và phiên bản đang rà:
  - phán quyết "đạt" của một yêu cầu: yêu cầu không đổi, và không file nào đổi trong số các file mà con trỏ của phán quyết trỏ tới cùng các file thuộc phần mã của task phục vụ yêu cầu đó hay sửa phát hiện nêu yêu cầu đó;
  - việc người đọc mã nhạy cảm (`CAP-verify-06`): mỗi file mã nhạy cảm mà thay đổi đụng tới giữ nội dung như lúc người đó đọc; file đã đổi thì người đó đọc phần khác và được ghi tên cho phiên bản đang rà, còn người khác thì đọc như ở lượt đầu;
  - lời chấp nhận (`CAP-verify-07`): không yêu cầu nào đổi, và `CAP-verify-19` đạt;
  - kết luận khác của agent rà: không file hay artifact nào mà con trỏ của nó trỏ tới đã đổi; hạng mục bảo mật ghi không áp dụng thì được xét lại với phần khác. Phát hiện chưa được sửa vẫn nằm trong báo cáo.
  - Trong các phán quyết yêu cầu, chỉ "đạt" được giữ; phán quyết khác luôn phán lại. Kết quả do máy chạy ở stage này (`CAP-verify-04`, `CAP-verify-05`, `CAP-verify-14`) không bao giờ được giữ.
  - Giữ kết luận cũ không thay cho việc xét phần mới: mọi capability agent của stage này vẫn áp cho phần khác.
  - Máy tính danh sách được giữ; agent rà được bỏ mục khỏi danh sách kèm lý do, không được thêm. Báo cáo ghi mỗi kết luận được giữ kèm lượt nó đến từ, và con trỏ của nó vẫn giải được trên phiên bản đang rà.
- Judged by: machine
- Artifact: review-report
- Fail example: lượt 2 giữ phán quyết "đạt" của yêu cầu khoá tài khoản, dù file khoá tài khoản đã đổi sau lượt 1.

### CAP-verify-19 — Lời chấp nhận được giữ khi không hành vi nào đổi
- Rule: khi lượt rà giữ lời chấp nhận của một lượt trước (`CAP-verify-18`), agent rà đọc phần khác giữa hai phiên bản và không thấy hành vi nào người dùng hay hệ thống bên ngoài quan sát được đã đổi; thấy đổi hay không chắc thì lời chấp nhận cũ không được giữ. Người duyệt vẫn đòi được lời chấp nhận mới khi đọc báo cáo (`CAP-verify-08`).
- Judged by: agent
- Artifact: review-report
- Fail example: lượt 2 giữ lời chấp nhận của lượt 1, dù thay đổi đã đổi câu thông báo người bị khoá nhìn thấy.

### CAP-verify-20 — Thay đổi không trái ràng buộc nào của người duyệt
- Rule: agent rà đọc thay đổi với từng ràng buộc còn hiệu lực lúc lượt rà mở, và không thấy chỗ nào trái nó; mỗi chỗ trái là một phát hiện mức chặn. Phán “đạt” trỏ tới chỗ đã đọc cho từng ràng buộc. Không có ràng buộc nào thì không phải phán; ràng buộc đặt sau khi lượt rà đã mở thì áp từ lượt sau.
- Judged by: agent
- Artifact: review-report
- Fail example: người duyệt đặt ràng buộc “không thêm thư viện mới”, thay đổi thêm một thư viện, và báo cáo không có phát hiện nào về nó.

## Not in this stage
- Sửa mã, hay thêm luật máy được gợi ý vào lời khai của repo — `verify` chỉ rà; phát hiện cần sửa quay lại `breakdown` (trực tiếp, hoặc qua `design` hay `require` nếu đụng quyết định hay yêu cầu, hay qua `plan` nếu phải đổi loại việc).
- Chạy lại test của task hay quét bảo mật để thay bằng chứng của `implement` — bằng chứng đó do máy ghi ở `implement`; stage này chỉ đọc chúng (kiểm thử đầu-cuối, đo tải và quét động ở `CAP-verify-04`, `CAP-verify-05` và `CAP-verify-14` là kiểm thêm, không thay chúng).
- Merge — chỉ người duyệt merge, ở `deploy`, sau khi `verify` xong.
- Trả lời câu hỏi mở thay người duyệt — agent chỉ ghi câu nào còn chờ.
- Viết hay sửa tài liệu tri thức bền vững — thuộc `implement` (`CAP-implement-12`); stage này chỉ phán tài liệu còn đúng không.

## Rationale
- Đã loại: chính agent làm thay đổi tự rà — nó đã coi nhiều điều là hiển nhiên, nên không thấy chúng sai; agent khác phiên trắng đọc như người lạ.
- Đã loại: để `verify` quét lại mã hay chạy lại test — lỗi quét ra là việc sửa mã, mà `verify` không sửa mã; kết quả đã có từ `implement`. Riêng quét động cần hệ thống đã ghép, nên chạy ở đây.
- Đã loại: phán quyết merge không có luật máy, hay mọi phát hiện đều chặn merge — người duyệt dễ chỉ đọc dòng cuối, nên máy chặn "nên merge" khi báo cáo tự nó nêu lý do không merge; nhưng trái quy ước, phần mã khai rộng, phát hiện quét có sẵn thường nhỏ hay không sửa được lúc này, chặn thì người duyệt quen cho qua, nên chúng ở mức nên sửa.
- Đã loại: phán "đạt" cho yêu cầu chỉ vì task của nó xong, hay đẩy mọi phán quyết cho người duyệt — task xong là điều `implement` đã bảo đảm, điều `verify` phải trả lời là yêu cầu có đạt không; người duyệt không đọc nổi từng yêu cầu của thay đổi lớn, nên agent rà trước, người duyệt xác nhận và chỉ đọc kỹ chỗ agent nêu.
- Đã loại: đọc bảo mật đủ danh mục cho mọi thay đổi — bảng "không áp dụng" thành thói quen gõ cho qua; hay chỉ đọc khi rủi ro cao — lọt lỗi ở mã chưa khai nhạy cảm. Cũng đã loại: rà lại toàn bộ sau mỗi lần sửa — đổi một tên biến tốn như một lượt mới, người dễ né việc sửa nhỏ; hay để agent tự chọn kết luận nào còn đúng — máy tính danh sách được giữ, agent chỉ được bớt.
