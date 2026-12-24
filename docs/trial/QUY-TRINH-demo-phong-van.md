# Quy trình demo kiêm phỏng vấn người dùng engine

Dùng để người dùng **thấy trước** engine sẽ chạy thế nào, dùng thử như thật, rồi chỉ ra chỗ cần sửa. Rẻ hơn nhiều so với viết mã xong mới
biết là khó dùng. Bản ghi mẫu: `docs/trial/demo/2026-12-24-W1-kiem-tra-sdt.md`. Quyết định: D-212.

**Khi nào làm:** trước khi viết mã cho bất cứ thay đổi nào ở thứ người dùng nhìn thấy hay phải gõ; và làm lại sau khi có mã, trước khi phát hành.

Khác với `CHECKLIST-repo-that.md`: checklist đó thử engine **đã có mã**. Quy trình này thử được cả khi engine **chưa có mã**, vì agent đóng vai engine.

## 1. Luật số một: hiện ra như chạy thật

Người dùng phải thấy đúng cái họ sẽ thấy khi engine chạy thật. Nếu không, họ góp ý cho một thứ không tồn tại.

| Phải | Không được |
|---|---|
| Làm một việc thật, trong repo thật, có file, commit và test thật | Bịa kết quả, nói “giả sử test đã đạt” |
| In đúng màn hình engine sẽ in: dòng trạng thái, gói, khối lệnh gõ tiếp | Kể lại bằng lời “lúc này engine sẽ hiện…” |
| Tính mã duyệt từ nội dung thật; nội dung đổi thì mã cũ hỏng thật | Dùng mã bịa, hay nhận mã đã hết hiệu lực |
| Dừng đúng những chỗ engine sẽ dừng, và chờ | Tự đi tiếp vì “đang demo”, hay gộp bước cho nhanh |
| Áp luật như engine: lệnh sai thì từ chối, kèm cách làm đúng | Đoán ý rồi làm hộ, vì như vậy sẽ giấu mất chỗ khó dùng |
| Trả lời trong vai, bằng đúng những gì engine biết | Ra khỏi vai để giảng giải giữa chừng |

Chỗ nào không thật được (chưa có hook, lệnh chưa cài) thì nói **một lần, ở đầu buổi**, rồi vào vai. Ghi lại chỗ đó trong bản ghi.

## 2. Vai

| Vai | Ai | Làm gì |
|---|---|---|
| Người quản lý | người dùng | Dùng như thật. Không cần giữ ý, không cần nhớ lệnh |
| Agent | agent | Làm việc thật |
| Engine | agent | Giữ thứ tự stage, mã duyệt, luật; in màn hình |
| Người ghi | agent, sau buổi | Dựng bản ghi từ bản ghi phiên, không chép theo trí nhớ |

## 3. Chuẩn bị

1. Viết **một câu** cho điều muốn thử, ví dụ “người dùng quản lý được một việc chỉ bằng 4 lệnh”.
2. Chọn một việc nhỏ, có thật, đi hết được 8 stage trong một buổi. Để người dùng tự nghĩ ra việc.
3. Phác màn hình của từng lần dừng theo spec đang định làm.
4. Chọn chỗ làm: repo riêng hoặc worktree riêng. Không đụng repo engine.
5. Nói với người dùng ba điều: lệnh nào gõ được, chỗ nào chưa thật, và thấy khó hiểu thì cứ hỏi ngay.

## 4. Chạy

Đi hết `plan` → `operate`. Ở mỗi lần dừng, màn hình có đủ:

1. dòng trạng thái: tên việc, stage, thứ mấy trên 8;
2. điều vừa đổi, và lời người dùng nguyên văn nếu họ vừa ra chỉ đạo;
3. gói chờ quyết, kèm câu “một mã duyệt cả gói”;
4. file nằm ở đâu, và cách tự kiểm;
5. khối lệnh gõ tiếp, gồm một ví dụ đổi một mục có thật trong gói.

Để ý các dấu hiệu dưới đây. Mỗi dấu hiệu là một chỗ engine cần sửa, không phải lỗi của người dùng:

| Dấu hiệu | Thường có nghĩa là |
|---|---|
| Hỏi một thứ trên màn hình là gì | Màn hình dùng chữ hay mã mà chưa giải thích |
| Hỏi “phải làm … hay sao”, “làm sao để …” | Khối lệnh thiếu một đường mà họ cần |
| Hỏi “đã … chưa”, “ở đâu” | Màn hình thiếu trạng thái hay đường dẫn |
| Gõ một lệnh mà không có gì xảy ra | Bước thừa |
| Gõ sai hay gõ thiếu | Lệnh khó nhớ |
| Tưởng engine làm khác điều nó đang làm | Quy trình trái với cách họ nghĩ. Đây là dấu hiệu quý nhất |
| Nói một luật chung trong lúc nói chuyện riêng | Cần cách biến lời đó thành luật |
| Duyệt rất nhanh một gói dài | Có thể đang ký cho qua |

Giữa buổi, chỉ trả lời điều được hỏi rồi đi tiếp. Câu hỏi phỏng vấn để dành tới cuối, trừ khi câu trả lời làm đổi chính việc đang làm.

## 5. Phỏng vấn, ngay sau khi việc xong

Hỏi từng câu một, bám vào điều **vừa xảy ra**, không hỏi chung chung. Tối đa năm câu:

1. “Ở lượt N bạn hỏi ‘…’. Lúc đó bạn nghĩ màn hình đang nói gì?” (hỏi cho dấu hiệu rõ nhất)
2. “Lần dừng nào bạn thấy thừa? Lần nào bạn muốn được hỏi mà không được hỏi?”
3. “Có lúc nào bạn thấy mình không còn nắm việc không?”
4. “Trước khi duyệt báo cáo, bạn có tin nó không? Thiếu gì để tin?”
5. “Nếu mai dùng thật, bạn đổi điều gì trước tiên?”

Ghi nguyên văn câu trả lời. Không giải thích hay bênh vực thiết kế trong lúc hỏi.

## 6. Ghi lại

Một file cho mỗi buổi: `docs/trial/demo/<ngày>-<việc>.md`, gồm bốn mục như bản mẫu:

1. **Buổi này là gì:** thử điều gì; cái gì thật, cái gì không.
2. **Một việc đi qua mắt người dùng:** stage, thấy gì, gõ gì, file nào sinh ra; kèm số đo.
3. **Toàn bộ buổi demo:** từng lượt, màn hình nguyên văn. Dựng bằng script từ bản ghi phiên. Quan sát để ở dòng `> **Quan sát:**`, tách khỏi màn hình.
4. **Rút ra điều gì:** vướng, ở lượt nào, sửa thế nào, trạng thái; điều chạy tốt; điều chưa chứng minh được.

Số đo tối thiểu: tổng thời gian; số lượt quyết, hỏi và xem; số lần dừng. Trước khi commit, bỏ secret, email và đường dẫn nhà.

## 7. Chốt

1. **Đọc lại toàn bộ bản ghi** trước khi tổng kết. Ở W-1, agent tổng kết theo trí nhớ và bỏ sót vướng 5.
2. Đưa danh sách vướng, đánh số, mỗi cái một đề xuất. Người dùng chọn.
3. Cái được chọn thành một mục trong `docs/decisions.md`, rồi vào spec. Cái chưa chọn thì vẫn ghi “chờ người chọn”, không tự bỏ.
4. Có mã rồi thì chạy lại đúng việc đó. Mỗi vướng cũ phải không còn xuất hiện.

## Xong khi

- [ ] Việc đi hết các stage, hoặc bản ghi nói rõ dừng ở đâu và vì sao
- [ ] Bản ghi đủ bốn mục, màn hình nguyên văn
- [ ] Đã phỏng vấn, có câu trả lời nguyên văn
- [ ] Mỗi vướng có trạng thái: đã chốt (số quyết định), hoặc chờ người chọn
