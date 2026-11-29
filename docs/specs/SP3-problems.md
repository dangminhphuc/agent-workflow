# SP3 — Danh mục vấn đề của mô hình làm việc

Tài liệu tham chiếu, lập khi brainstorm SP3 (D-066). Đây **không phải spec**: nó ghi các vấn đề SP3 có thể gặp,
cái nào đang được ưu tiên, cái nào để sau. Danh sách đầu vào chuyển giao từ SP1 và SP7 vẫn ở
`docs/decisions.md` (các mục "Chuyển cho SP3"); file này không thay danh sách đó.

- **★** — interface bắt buộc giải. Không được ưu tiên thì làm theo cách đơn giản nhất, không bỏ.
- Không ★ — được hoãn hoặc bỏ.
- **Chưa ưu tiên** — chưa quyết cách giải; để tham chiếu cho sau này.
- **Đã chốt hướng** — hướng giải đã quyết ở mục D-NNN ghi kèm; chi tiết vào spec.
- **Phần** — phần của SP3 giải nó (3a dữ liệu, 3b vòng chạy, 3c repo đích), hoặc để sau, hoặc giao SP4 (D-072).
- **Ưu tiên** — chọn để định hình thiết kế SP3 trước. Số của vấn đề là cố định, thêm mới thì đánh số tiếp.
- "v1 điểm yếu N" trỏ tới mục "Những chỗ thiết kế này yếu" của `docs/kien-truc.md` trên nhánh `main`; "v1 SPn"
  trỏ tới `docs/superpowers/2026-10-22-roadmap-cai-thien.md` cùng nhánh. Đó là điểm yếu và đề xuất đã ghi,
  chưa phải số liệu chạy thật (roadmap v1 còn để việc đo chưa làm, v1 SP9).

## Bảng tóm tắt

| Số | Vấn đề                                       | Bắt buộc | Trạng thái   | Phần    |
|----|----------------------------------------------|----------|--------------|---------|
| 1  | Việc nhỏ vẫn đi cả chuỗi                     | —        | chưa ưu tiên | để sau  |
| 2  | Dừng chờ người quá nhiều                     | ★        | đã chốt hướng | 3b      |
| 3  | Duyệt thành bấm cho qua                      | —        | chưa ưu tiên | để sau  |
| 4  | Không biết việc đang ở đâu                   | ★        | chưa ưu tiên | 3b      |
| 5  | Cài vào repo lần đầu nặng                    | —        | đã chốt hướng | 3c      |
| 6  | "Agent khác phán" khó cưỡng chế              | ★        | đã chốt hướng | 3b      |
| 7  | Máy không biết ai duyệt                      | ★        | đã chốt hướng | 3a      |
| 8  | Bằng chứng "máy ghi" giả được                | ★        | chưa ưu tiên | 3b      |
| 9  | Quyền theo stage không giữ được              | ★        | chưa ưu tiên | 3b      |
| 10 | Secret phải được quét trước khi lưu          | ★        | đã chốt hướng | 3a      |
| 11 | Agent nạp quá nhiều, viết sai khuôn          | —        | chưa ưu tiên | 3b      |
| 12 | Câu trả lời đến muộn, khác giả định          | ★        | chưa ưu tiên | 3b      |
| 13 | Sửa một mục làm cũ phần sau                  | ★        | đã chốt hướng | 3a, 3b  |
| 14 | Lỗi đầu vào bị phát hiện muộn                | —        | chưa ưu tiên | SP4     |
| 15 | Vào giữa chừng                               | —        | chưa ưu tiên | 3b      |
| 16 | Đứt phiên giữa stage, test đỏ lặp mãi        | —        | chưa ưu tiên | 3b      |
| 17 | Artifact nằm ở đâu                           | ★        | đã chốt hướng | 3a      |
| 18 | Định dạng vừa dễ đọc vừa dễ cho máy          | ★        | đã chốt hướng | 3a      |
| 19 | Nhiều việc song song đụng nhau               | —        | chưa ưu tiên | 3b      |
| 20 | Tri thức bền vững bị đọc cho có              | ★        | đã chốt hướng | 3c      |
| 21 | Góp ý trên PR và giá của mỗi vòng sửa       | —        | đã chốt hướng | 3b      |

## A. Người dùng mệt

### 1 — Việc nhỏ vẫn đi cả chuỗi
- Sửa lỗi chính tả hay nâng một thư viện vẫn qua gần đủ các stage; người dùng bỏ quy trình với việc vặt, rồi bỏ
  luôn với việc lớn.
- Nguồn: v1 SP10 (mỗi việc nhiều phiên, ít nhất ba lần người can thiệp).

### 2 — Dừng chờ người quá nhiều (★, đã chốt hướng, D-070)
- Interface có 17 capability `human`. Riêng `design` của việc `high`: người chọn phương án, ghi lý do, nghe phản
  biện, rồi duyệt từng quyết định.
- Nguồn: `CAP-design-04`, `CAP-design-07`, `CAP-design-08`; các trang `interface/stages/`.

### 3 — Duyệt thành bấm cho qua
- Người quen tay chấp nhận cảnh báo hay phán quyết mà không đọc.
- Nguồn: v1 điểm yếu 5 (băm cả file đầu vào nên sửa vô hại cũng báo cũ, người có thể quen tay bỏ qua) và 21
  (verdict `pass` rẻ).

### 4 — Không biết việc đang ở đâu (★)
- Chưa có gì nói ai tuyên bố một stage xong, ai khởi động stage tiếp theo, và việc nào đang chờ người.
- Nguồn: `docs/decisions.md` § Chuyển cho SP3.

### 5 — Cài vào repo lần đầu nặng (đã chốt hướng, D-083)
- Lời khai của repo có nhiều mục và phải được duyệt trước khi việc đầu tiên chạy.
- Nguồn: `INV-014`; mục "Lời khai của repo" ở `interface/overview.md`.

## B. Agent không bị giữ chặt

### 6 — "Agent khác phán" khó cưỡng chế (★, đã chốt hướng, D-071)
- 19 capability `agent` đòi một agent khác agent đang làm việc. Agent không có subagent thì phải mở phiên mới.
  `CAP-require-09` còn đòi agent đó không viết yêu cầu và không có công cụ nào.
- Nguồn: bảng "Giá trị" ở `interface/overview.md`; v1 điểm yếu 2 (ngữ cảnh trắng chỉ còn là lời dặn).

### 7 — Máy không biết ai duyệt (★, đã chốt hướng, D-073)
- Agent tự đánh dấu duyệt được; không có hook thì không gì phát hiện.
- Nguồn: v1 điểm yếu 7.

### 8 — Bằng chứng "máy ghi" giả được (★)
- File bằng chứng chặn được việc quên chạy, không chặn gian lận cố ý.
- Nguồn: v1 điểm yếu 13.

### 9 — Quyền theo stage không giữ được (★)
- Agent không có hook thì không ai chặn trước, cũng không ai ghi nhật ký lệnh để đối chiếu.
- Nguồn: `INV-017`, mục "Quyền theo stage", D-046.

### 10 — Secret phải được quét trước khi lưu (★, đã chốt hướng, D-073)
- Agent ghi thẳng ra file thì có thể đã lưu bền trước khi quét. SP3 phải định nghĩa chỗ nháp và lúc nào là lưu.
- Nguồn: `INV-015`.

### 11 — Agent nạp quá nhiều, viết sai khuôn
- Interface có 75 capability và 18 invariant. Nạp hết thì tốn ngữ cảnh; viết xong mới dò khuôn thì tốn token.
- Nguồn: v1 SP35 (gấp 2–3 lần token ở phase spec).

## C. Thay đổi giữa chừng

### 12 — Câu trả lời đến muộn, khác giả định (★)
- Câu `review-blocking` hay `non-blocking` được trả lời sau khi `require` xong: ai sửa `requirements`, ở stage nào,
  chạy lại gì.
- Nguồn: `docs/decisions.md` § Chuyển cho SP3; `CAP-require-05`, `CAP-verify-03`.

### 13 — Sửa một mục làm cũ phần sau (★, đã chốt hướng, D-069)
- Một yêu cầu hay quyết định đổi sau khi đã có thiết kế, kế hoạch: duyệt lại cả file hay chỉ mục đó; task đã xong
  giữ hay bỏ; việc đã bỏ `design` mà `verify` cần nó thì sao.
- Nguồn: `INV-001`, `INV-005`; `docs/decisions.md` § Chuyển cho SP3.

### 14 — Lỗi đầu vào bị phát hiện muộn
- Invariant chỉ buộc kiểm khi kết thúc stage; input chưa duyệt bị bắt sau khi đã tốn công.
- Nguồn: `docs/decisions.md` § Chuyển cho SP3.

### 15 — Vào giữa chừng
- Bắt đầu từ một stage bất kỳ với artifact làm bằng công cụ khác.
- Nguồn: D-019.

### 16 — Đứt phiên giữa stage, test đỏ lặp mãi
- Phiên mới tiếp tục từ đâu; chạy đỏ bao nhiêu lần thì dừng hỏi người.
- Nguồn: D-004; `MAX_RED_RUNS` của v1 (D-048).

### 21 — Góp ý trên PR và giá của mỗi vòng sửa (đã chốt hướng, D-067)
- Interface chưa nói góp ý trên PR đi vào quy trình bằng đường nào. Sửa mã sau khi rà, dù đổi một tên biến, thì
  phải rà lại cả vòng: test, quét, phán mọi yêu cầu, kiểm thử đầu-cuối, các xác nhận của người.
- Nguồn: `CAP-deploy-01`, `CAP-verify-01`, `CAP-verify-04`, `CAP-verify-08`; brainstorm SP3.

## D. Artifact, git, tri thức

### 17 — Artifact nằm ở đâu (★, đã chốt hướng, D-068)
- Trong repo đích hay ngoài; có đi theo PR không. v1 commit vào branch của việc rồi gỡ trước khi tạo MR: người
  review chỉ thấy code, squash-merge hay xoá branch là mất lịch sử trong git.
- Nguồn: v1 điểm yếu 10 và mục "Artifact theo feature, worktree bắt buộc"; D-048.

### 18 — Định dạng vừa dễ đọc vừa dễ cho máy (★, đã chốt hướng, D-073)
- Người đọc và duyệt được, máy phân tích chắc chắn, gồm cả đoạn nguồn và con trỏ. v1 dùng tập con YAML dễ vỡ
  (sai cú pháp trả về rỗng, phải thêm lớp kiểm).
- Nguồn: v1 điểm yếu 6; `CAP-require-01`, `INV-016`.

### 19 — Nhiều việc song song đụng nhau
- Worktree, số ADR trùng, lời khai đổi giữa chừng.
- Nguồn: v1 điểm yếu 15–18.

### 20 — Tri thức bền vững bị đọc cho có (★, đã chốt hướng, D-083)
- Phạm vi thô nên đòi đọc cả tài liệu không liên quan; người hay agent ghi "đạt" mà không đọc.
- Nguồn: v1 điểm yếu 21; `CAP-implement-12`, `CAP-verify-09`; D-030.
