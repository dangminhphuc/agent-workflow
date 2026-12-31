# SP18 — Đường nhẹ cho việc nhỏ

Trạng thái: **đã duyệt** (D-248, 2026-12-30; nháp từ D-232): năm câu ở §6 theo đề xuất, tức phương án B, làm sau SP10c. Plan: `docs/plans/SP18-duong-nhe.md`; bước đầu là đo, và kết quả đo có thể đóng spec này. **Đóng 2026-12-31 (D-259):** đo lại thì luật của SP10c đã đưa việc nhỏ về hai lần dừng, đúng điều kiện đóng của plan. Không có mã; mọi việc vẫn đi đủ đường. SP10 §2 ghi “Đường ngắn cho việc sửa gấp” là **không mục tiêu**; người đã đồng ý bỏ dòng đó, và nó được sửa khi lát này vào mã.
Nền: D-211, SP10 (lát 10c), `INV-013`, `CAP-plan-03`, `interface/job-types.md`. Phép đo của ngày hôm nay: `tests/engine/test_cost_today.py`.

## 1. Vì sao

Sửa một dòng chữ cũng đi cùng một đường với một tính năng lớn. Đường quá nặng thì người ta đi vòng qua nó, và việc nhỏ là loại việc nhiều nhất.

**Mục tiêu:** việc nhỏ thật thì người dừng lại hai lần trước merge, mà mọi chốt của máy còn nguyên.

**Không mục tiêu:** bỏ rà; bỏ test hay quét; việc khẩn cấp lúc hệ thống đang hỏng (khác hẳn: việc đó cần **làm trước, ghi sau**).

**Phản mục tiêu:** agent tự chọn đường nhẹ cho đỡ việc; việc lớn chẻ thành nhiều việc nhỏ để lách.

## 2. Hôm nay việc nhỏ nhất tốn gì

Đo bằng test: một `feature`, một yêu cầu, hai task mỗi task một dòng, nguồn tin cậy, agent rà không thấy gì.

| | Số |
|---|---|
| Artifact agent phải viết | 7 |
| Lượt chấm, lượt rà | 4 và 1 |
| Dấu của người trước merge | 10, ở 5 lần dừng (`plan`, `require`, `design`, `verify`, `deploy`) |

Trong 10 dấu có 2 dấu chỉ để nói “bỏ qua” phát hiện do máy ghi. `chore` bỏ `design` nên bớt 1 artifact, 1 lượt chấm và 1 lần dừng. Một mã `/aw-approve` duyệt được cả gói (SP10a), nên số lần **gõ** ít hơn số dấu.

**Đo lại 2026-12-31, sau SP10c và SP25.** Một `chore`, một yêu cầu, hai task mỗi task một dòng ngoài mã production:

| | Không luật | Luật “phát hiện nên sửa → bỏ qua” | Thêm “uỷ quyền: phạm vi, yêu cầu” |
|---|---|---|---|
| Lần dừng trước merge | 4 (`plan`, `require`, `verify`, `deploy`) | 4 | **2** (`verify`, `deploy`) |
| Dấu của người | 8 | 6 | 4 |
| Lượt chấm, lượt rà | 3 và 1 | 3 và 1 | 3 và 1 |

Uỷ quyền chỉ có hiệu lực ở một việc, nên cột cuối còn cần một lần gõ `/aw-rule …` và một mã, chưa tính vào hai lần dừng. Ở cột đó `requirements` do luật duyệt thay; người đọc nó trong gói của `verify`, tức là sau khi có mã.

## 3. Việc nào được đi

Máy kiểm hết, ở hai lúc. **Khi nhận việc:** loại việc `chore`, `bugfix` hay `refactor`; mọi nguồn `trusted`. **Sau khi có mã:** không đụng mã nhạy cảm, lời khai, file hàng rào; không thêm phụ thuộc;
rủi ro không `high`; một yêu cầu; tối đa 2 task; tối đa 5 file và 100 dòng ngoài test (hai số này là đề xuất, chưa đo).

Vượt một điều thì việc **tự về đường đủ**, giữ những gì đã có, và máy nói vì điều gì. Không có đường xin ngoại lệ.

`feature` không được đi: hành vi mới là chỗ yêu cầu dễ sai nhất, và là chỗ người cần đọc trước khi có mã.

## 4. Đường nhẹ khác gì

| | Đường đủ | Đường nhẹ |
|---|---|---|
| Artifact trước mã | `work-item`, `requirements`, `open-questions`, `design`, `task-plan` | như cũ trừ `design`; agent viết một lượt |
| Lượt chấm trước mã | 3 tới 4 | 1, chấm gộp cùng các capability đó |
| Người, trước mã | 2 tới 3 lần dừng | **1 lần:** một gói gồm nguồn, yêu cầu, kế hoạch |
| Test, `INV-008`, quét, đo hiệu năng, đột biến | có | **có, không đổi** |
| Rà bằng agent phiên trắng | có | **có, không đổi** |
| Phát hiện nên sửa | người chọn từng cái | gom vào gói cuối, mặc định “bỏ qua”, người đổi được |
| Người, sau mã | 2 lần dừng | **1 lần:** báo cáo, chấp nhận, phát hành hay không |
| Merge | người | **người, không đổi** (D-211) |

Vẫn đủ artifact theo khuôn cũ, nên về đường đủ không phải viết lại, và mọi bước vẫn chạy được từ một phiên trắng (D-004).

## 5. Phương án

| | Được | Mất |
|---|---|---|
| A. Để nguyên, chờ SP10c (luật của người) | SP10c ước tính giảm từ khoảng 31 còn khoảng 12 lượt quyết cho **mọi** việc | việc nhỏ vẫn 4 lượt chấm, 5 lần dừng |
| **B. Đường nhẹ như §4 (đề xuất, sau SP10c)** | ít lần dừng nhất mà không bỏ chốt máy nào | sửa `interface/` (§6); thêm một nhánh đi trong vòng chạy |
| C. Loại việc mới `trivial`, bỏ luôn `require`, `breakdown` | ít artifact hơn | không còn yêu cầu nào để rà đối chiếu; `INV` về truy vết mất chỗ dựa |
| D. Một công tắc “gấp” bỏ qua chấm và rà | nhanh nhất | trái phản mục tiêu; công tắc nào cũng thành mặc định |

Vài công cụ khác đã đi hướng này: Kiro có chế độ viết liền các tài liệu rồi duyệt một lần, AI-DLC chọn bước theo cỡ việc (đọc qua đoạn trích tìm kiếm, chưa mở trang gốc).

**Đề xuất: làm SP10c trước, rồi B.** Hai lát đụng cùng chỗ (gom phát hiện, gom gói); làm B trước thì SP10c phải viết lại phần đó.

## 6. Câu người cần chọn

**Đã chọn (D-248):** cả năm câu theo đề xuất: 1 bỏ; 2 giữ như §3; 3 máy tự đi và báo, người bác được; 4 đồng ý; 5 sau SP10c.

1. Bỏ dòng không mục tiêu ở SP10 §2 không? Không thì spec này đóng lại.
2. Ba loại việc và các số ở §3 có hợp với việc của bạn không?
3. Ai chọn đường nhẹ: máy tự đi khi đủ điều kiện và báo ngay ở gói đầu, người bác được (đề xuất), hay người phải gõ xin?
4. Sửa `interface/`: `CAP-plan-03` đòi người xác nhận work item **trước khi** yêu cầu nào được viết. Đường nhẹ gộp hai lần xác nhận nên cần câu ngoại lệ. Đồng ý không?
5. Trước hay sau SP10c?

## 7. Khi làm

- Đo trước, đo sau bằng `aw stats` (SP12) và `tests/engine/test_cost_today.py`.
- Mỗi điều kiện ở §3 có một test vượt nó và thấy việc về đường đủ.
- Bộ đề SP16 phải chạy cho **lượt chấm gộp**: gộp bốn lượt làm một mà bắt lỗi kém hơn thì không gộp.

## 8. Thấy thêm khi viết plan (2026-12-30)

- **SP10c có thể đã đủ.** Một luật bỏ qua phát hiện nhỏ cùng một luật uỷ quyền cũng bớt được các lần dừng này, cho mọi loại việc. Khác biệt: uỷ quyền phải gõ cho từng việc, còn đường nhẹ thì không. Nên đo lại sau SP10c rồi mới quyết làm B hay đóng spec.
- **Hai mục tiêu tách được nhau.** Bớt chỗ dừng của người không cần gộp lượt chấm. Đo thấy gộp kém hơn thì vẫn làm được phần đầu.
- **“Một lần trước mã” có ngoại lệ:** còn câu hỏi chặn thì phải hỏi trước khi viết kế hoạch.
- **“Một lần sau mã” có ngoại lệ:** repo khai lệnh phát hành thì người gõ thêm một dòng “phát hành có” hay “không”.
- Ngoài `CAP-plan-03` (§6 câu 4), còn phải sửa `INV-001`, `INV-013`, trang tổng quan, và thêm `INV-020` giữ các điều kiện ở §3. Câu chữ nằm ở plan.
