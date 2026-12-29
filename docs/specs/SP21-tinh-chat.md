# SP21 — Từ yêu cầu tới test sinh dữ liệu

Trạng thái: **đã làm trên nhánh `feat/enhance-1-7`, chờ người xem** (D-235). Không đụng `interface/`. Quyết định nền: SP3a §5.4 (khuôn `requirements.md`), SP4c1 (báo cáo rà), SP15 (đột biến). Mã: `src/aw/properties.py`.

## 1. Vì sao

Tiêu chí chấp nhận là các ví dụ. Test viết từ ví dụ chỉ canh đúng các ví dụ đó, và cùng một agent viết cả mã lẫn test nên thường bỏ sót cùng một trường hợp. Có những yêu cầu đúng với **mọi** đầu vào (“ghi rồi đọc lại ra đúng thứ đã ghi”), và máy sinh được đầu vào mà không ai nghĩ tới.

**Mục tiêu:** điều đúng với mọi đầu vào được viết một lần ở yêu cầu, người duyệt nó, rồi nó tới được người viết test và người rà.

**Không mục tiêu:** engine sinh test; engine biết công cụ nào; bắt mỗi yêu cầu phải có tính chất.

**Phản mục tiêu:** test ngẫu nhiên lúc đạt lúc không. Engine chạy lại test nhiều lần và so điểm xuất phát với thay đổi, nên một test trôi hạt giống làm kẹt việc.

## 2. Phương án

| | Được | Mất |
|---|---|---|
| **A. Trường tuỳ chọn ở yêu cầu, engine chuyển câu đó tới từng bước (chọn)** | người duyệt đúng câu sẽ được kiểm; không biết ngôn ngữ hay công cụ | không máy nào kiểm được là test có thật sự thuộc loại đó |
| B. Engine dịch yêu cầu thành mã test, như Kiro (`https://kiro.dev/docs/specs/correctness/`) | ít việc cho agent | phải biết từng ngôn ngữ và thư viện, trái luật “`src/` không nêu công cụ” |
| C. Chỉ dặn agent “nên viết property test” | không đổi khuôn | người không thấy và không duyệt điều được kiểm |

Trang của Kiro bị chặn ở máy này nên chỉ đọc qua trích đoạn tìm kiếm.

## 3. Trường `Property`

`- Property: với mọi …, …` ở mục `REQ-n`, tuỳ chọn. `none` hay không có thì như nhau. Nó nằm trong phần `REQ-n`, nên sửa nó là đổi yêu cầu và phải duyệt lại.

| Ai | Nhận gì |
|---|---|
| agent viết yêu cầu | khi nào nên có, bốn dạng hay gặp, nguồn không nói thì ghi `Q-n` |
| người duyệt | dòng `tính chất: …` ngay dưới yêu cầu, không bị cắt |
| agent chia task | danh sách tính chất; mỗi cái thuộc về task làm phần mã của nó |
| agent làm task | tính chất của các yêu cầu mà task đang mở phục vụ, và cách viết: đầu vào ở biên, hạt giống và số lượt cố định, phản ví dụ thành test thường, không tính lại như mã |
| agent rà | mục `## Properties`: không có test, chỉ thử vài ví dụ, tính lại đúng cách của mã, hay hạt giống trôi thì nêu phát hiện `should-fix` |

Thư viện sinh dữ liệu mới là phụ thuộc mới, đi đúng đường khai và duyệt đang có. Không có thư viện thì một vòng lặp với bộ sinh số có hạt giống là đủ.

## 4. Không chặn

Không checker nào mới. Engine không phân biệt được test sinh dữ liệu với test thường, nên không giả vờ kiểm. Hai thứ bù lại: agent rà được hỏi thẳng, và đột biến (SP15) đo được test có bắt lỗi không.

## 5. Chưa thử

Chưa có việc thật nào dùng trường này.
