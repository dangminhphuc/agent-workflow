# SP20 — Đề xuất luật từ những lần người chọn, sửa hay từ chối

Trạng thái: **đã làm trên nhánh `feat/enhance-1-7`, chờ người xem** (D-234). Quyết định nền: SP10 §5.5 (`/aw-rule`, danh sách đóng), D-211 (thứ không giao được), SP12 (đọc hồ sơ mọi việc). Mã: `src/aw/lessons.py`.

## 1. Vì sao

Người lặp lại cùng một quyết định ở mỗi việc mà engine không nhớ gì từ việc này sang việc khác. `/aw-rule` (SP10c) sẽ cho người đặt luật, nhưng người phải tự nhớ ra mình hay làm gì.

Chạy trên năm việc đã xong của chính repo này:

| Loại | Người chọn |
|---|---|
| “Phát hiện quét không chặn của nhóm secret” | bỏ qua **60/60** lần, ở cả 5 việc |
| phát hiện nên sửa do agent rà nêu | bỏ qua 12/23 lần: không có thói quen, phải đọc từng cái |
| “TSK-… khai phần mã rộng” | bỏ qua 8/8 lần, nhưng chỉ ở 1 việc |

Sáu mươi lần gõ cho một câu trả lời không đổi. Bốn trong sáu lần từ chối là để đổi `Base` sau `aw sync` (chỗ SP17 muốn bỏ).

**Mục tiêu:** người thấy thói quen của mình, kèm bằng chứng, và câu luật sẵn để đặt.

**Không mục tiêu:** engine tự đặt hay tự áp luật; hiểu ý của lời từ chối.

**Phản mục tiêu:** thói quen “bỏ qua cho xong” được hợp thức hoá thành luật. Vì vậy mỗi luật “bỏ qua” kèm một lối khác: loại phát hiện đó không đáng nêu thì sửa chỗ sinh ra nó.

## 2. Phương án

| | Được | Mất |
|---|---|---|
| **A. Lệnh chỉ đọc, máy đếm lựa chọn, in nguyên văn lời từ chối (chọn)** | không cần dữ liệu mới; mọi con số kiểm lại được trong git | không gom được hai lời khác chữ mà cùng ý |
| B. Agent đọc hồ sơ rồi viết luật | gom được theo ý | tốn lượt hỏi; agent đề xuất luật nới cho chính nó |
| C. Làm luôn `/aw-rule` | dùng được ngay | là SP10c: đổi `interface/`, cần người duyệt |

## 3. Lệnh

`aw lessons [--json]`, agent và người đều chạy được. Đọc mọi việc: nhánh `aw/<việc>`, không có thì nhánh đang đứng.

**Lựa chọn.** Chỉ đếm `Choice` của phát hiện **nên sửa**, vì trong danh sách “tự quyết” của SP10 §5.5 nó là mục duy nhất mà cả hai câu trả lời đều được ghi lại (dấu lưu bền chỉ được ghi khi người đặt nó). Phát hiện mức chặn không đếm.
Phát hiện của máy gom theo tiêu đề, bỏ chỗ và con số; phát hiện của agent rà là một loại. Mỗi phát hiện tính lần chọn mới nhất. Thành luật đề xuất khi: từ 5 lần, ở từ 3 việc, và giống nhau từ 90%.

**Lời từ chối** in nguyên văn (một dòng, giống secret thì ẩn), hai lời gần giống nhau cho cùng artifact gom làm một.

**Trả lời khác giả định:** câu hỏi, giả định của agent, câu trả lời của người. Đó là điều agent đã đoán sai.

**Nhắc:** khi một việc tới `done` mà có luật đề xuất, `aw next` thêm một dòng chỉ tới lệnh này. Lỗi ở đây không bao giờ chặn bước.

## 4. Dùng ra sao hôm nay

- Ràng buộc (“không thêm thư viện mới”): viết vào một file của repo, nêu file ở `## Stage documents` của `aw/repo.md`, rồi `aw approve declaration`. Gói của stage đó sẽ nêu file cho agent (SP3c §5.6).
- Luật tự quyết (“phát hiện loại X thì bỏ qua”): **chưa áp được**, chờ `/aw-rule` của SP10c. Khi có, câu in ra là câu để gõ.

## 5. Giới hạn

- Dấu do agent gõ theo uỷ quyền (D-196, D-202) được tính như dấu của người: hồ sơ không phân biệt được chắc chắn.
- Đọc `approvals.json` ở commit của nhánh việc. Việc đã xoá nhánh và chưa merge thì không thấy.
- Ba ngưỡng ở §3 là phỏng đoán từ năm việc.
