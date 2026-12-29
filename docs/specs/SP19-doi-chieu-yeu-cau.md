# SP19 — Tìm yêu cầu mâu thuẫn hay thiếu trường hợp

Trạng thái: **đã làm trên nhánh `feat/enhance-1-7`, chờ người xem** (D-233). Luật trong `interface/` **chưa sửa**: câu đề nghị ở §6, người duyệt. Quyết định nền: SP4a §5.5 (gói chấm), SP10 §5.3 (gói duyệt), SP16 (bộ đề).
Mã: `src/aw/judge.py` (`DOUBTS`, `doubts`), `src/aw/packages.py`, `src/aw/pending.py`, `src/aw/loop.py`.

## 1. Vì sao

`CAP-require-02` hỏi từng tiêu chí có quan sát được không. Không capability nào đọc các yêu cầu **cạnh nhau**. Hai yêu cầu đều rõ mà không thể cùng đúng thì qua hết cổng, tới `implement` agent tự chọn một bên.

Bằng chứng ngay trong repo: việc mẫu “sạch” của SP16 không nói hết khoá thì đếm lại từ đầu hay sai thêm một lần là khoá lại. Thiết kế của nó đã âm thầm chọn một bên. Bộ đề đã sửa, và chỗ hở cũ thành một ca đo.

**Mục tiêu:** chỗ hai người hiểu hai cách tới được mắt người **trước** khi duyệt yêu cầu, dạng câu hỏi có tình huống cụ thể.

**Không mục tiêu:** chứng minh bằng logic; đọc chỗ mâu thuẫn giữa việc này và việc cũ (SP23).

**Phản mục tiêu:** thêm một cổng dựa vào lời phán chưa đo; hỏi người những câu nguồn đã trả lời.

## 2. Phương án

| | Được | Mất |
|---|---|---|
| **A. Agent tự đối chiếu trước khi lưu, agent chấm đối chiếu lại và báo cho người (chọn)** | không thêm lượt hỏi nào: dùng đúng lượt chấm đang có; không chặn | là phán đoán, có thể bỏ sót hay báo thừa |
| B. Dịch yêu cầu sang logic rồi cho máy giải tìm mâu thuẫn, như Kiro (`https://kiro.dev/blog/deep-spec-analysis/`) | chắc chắn trong phần đã dịch | bước dịch vẫn do mô hình làm; thêm một bộ giải, trong khi engine chỉ dùng thư viện chuẩn |
| C. Máy tìm từ mơ hồ theo danh sách | rẻ | phụ thuộc ngôn ngữ; `CAP-require-02` đã lo; không thấy mâu thuẫn |

Trang của Kiro bị chặn ở máy này nên chỉ đọc qua trích đoạn tìm kiếm.

## 3. Năm kiểu chỗ hở

Một danh sách dùng chung (`judge.DOUBTS`) cho cả hai agent: mâu thuẫn; chồng nhau; thiếu trường hợp; ranh giới; chữ hai nghĩa.

**Agent viết yêu cầu** nhận mục “Tự đối chiếu trước khi lưu” trong gói `require`. Nguồn đã nói thì sửa cho khớp nguồn. Nguồn không nói thì ghi `Q-n` nêu tên các `REQ-n`, một tình huống cụ thể và giả định; `blocking` khi câu trả lời làm đổi thứ sẽ xây.

**Agent chấm** nhận mục “Đối chiếu yêu cầu” ở lượt `require-stage`. Nó ghi mỗi chỗ vào `findings` (trước đây luôn rỗng ở lượt này), con trỏ là các mã liên quan, lời là tình huống làm lộ chỗ đó. Phần này không đổi phán quyết của capability nào.

## 4. Tới người ra sao

- Gói duyệt có dòng `! agent chấm ngờ REQ-1, REQ-2: …` ngay đầu, tối đa 6 chỗ; mã duyệt tính cả các dòng này, nên chỗ ngờ đổi thì mã đổi.
- `aw show` liệt kê ở phần kết quả chấm; `aw next` ghi vào “Báo sớm (chưa chặn)”, nên khi bước là `fix` vì lý do khác thì agent cũng thấy.
- Người muốn sửa thì từ chối và nói chỗ nào, như mọi lần từ chối. Duyệt luôn cũng được.
- Con trỏ không có trong việc thì không in ra; lời giống secret thì bị ẩn như mọi ghi chú của agent chấm.

## 5. Đo

Bộ đề SP16 thêm hai ca: `require-hai-yeu-cau-mau-thuan`, `require-thieu-truong-hop`; ca sạch `require-sach` đo báo thừa. **Chưa đo với agent thật.**

## 6. Chờ người duyệt

Câu đề nghị thêm vào `Rule` của `CAP-require-02`:

> hai tiêu chí không được đòi hai kết quả khác nhau ở cùng một tình huống.

Duyệt câu này thì mâu thuẫn thành lý do **không đạt**, agent phải sửa trước khi tới người. Đề xuất: **đo trước** (§5), chỉ duyệt khi ca sạch không bị báo thừa.

## 7. Để lại cho SP10b

Phần phỏng vấn trước khi viết yêu cầu (SP10 §7 câu 1, tối đa 3 câu) chưa có mã. Khi làm, dùng lại danh sách ở §3 để chọn câu hỏi: ưu tiên mâu thuẫn, rồi thiếu trường hợp.
