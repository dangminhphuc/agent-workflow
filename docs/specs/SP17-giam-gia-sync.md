# SP17 — Giảm giá của `aw sync`

Trạng thái: **người đã chọn B, đã làm nấc 1 và 2** (D-241; §8 ghi chỗ khác nháp). Nấc 3 chưa làm. §2 là số đo trước khi sửa. Nền: SP4c2 §5.4, SP4c1 §5.7, D-184, D-198, `CAP-plan-03`, `CAP-verify-18`, `CAP-deploy-01`.
Phép đo của ngày hôm nay: `tests/engine/test_cost_today.py`.

## 1. Vì sao

Một commit ở nhánh đích, dù không liên quan, cũng bắt việc đang chờ merge đi lại gần hết quy trình. Nhánh đích có commit mới nhanh hơn một vòng rà thì việc có thể không bao giờ merge được
(chỗ kẹt số 1 của lần rà engine ngày 2026-12-29).

**Mục tiêu:** cái gì không bị commit mới đụng tới thì không phải làm lại.

**Không mục tiêu:** bỏ lượt test máy; tự giải xung đột; đổi cách xử lý khi `sync` có xung đột (vẫn như nay).

**Phản mục tiêu:** một thay đổi được merge mà bản đã ghép của nó chưa được máy chạy test.

## 2. Hôm nay tốn gì

Đo bằng test: việc nhỏ đã tới cổng merge, nhánh đích thêm một file văn bản không ai dùng, rồi `aw sync` và đi lại tới cổng.

| Phải làm lại | Số lần | Vì sao |
|---|---|---|
| Agent lưu lại artifact, chữ không đổi | 7 | `Base` nằm trong `work-item`, nên phiên bản của nó đổi, và mọi artifact sau “không dựng từ phiên bản hiện tại” (INV-005) |
| Lượt chấm | 4 | phán chấm gắn với phiên bản của `work-item` |
| Lượt test máy | 2 | một ở điểm xuất phát mới, một ở bản đã ghép |
| Lượt e2e và lượt rà | 1 và 1 | phiên bản thay đổi là dấu vân tay của **cả cây mã**, nên commit nào cũng làm nó đổi |
| Người gõ | 2 | `approve work-item` (chỉ `Base` đổi), `approve review-report` |

Dấu của `requirements`, `design`, đường lui và lời chấp nhận thì đã giữ được. Ở repo này, riêng hai lượt test là 70 phút máy mỗi lần `sync` (D-198).

## 3. Ba nấc, từ chặt tới lỏng

Điều kiện chung cho cả ba, máy kiểm hết, thiếu một điều thì đi đường cũ:

1. merge sạch, không file nào xung đột;
2. commit mới của nhánh đích không đụng `aw/repo.md`, file hàng rào, tài liệu tri thức mà thiết kế dựa vào;
3. chúng không đụng file nào của thay đổi, và không file nào khớp `Code` của một task hay `Existing code` của thiết kế.

| Nấc | Làm gì | Bớt được | Nới luật nào |
|---|---|---|---|
| **1. Giữ phán chấm** | Phán `pass` cũ còn hiệu lực khi artifact chỉ khác ở `Base`, và mọi con trỏ `code:`, `test:`, `doc:` của nó trỏ tới file không đổi. Phán `fail` luôn chấm lại | 4 lượt chấm | trang tổng quan, mục “Khi nào một stage xong”: nội dung agent viết đổi thì quay lại bước chấm; nay trừ dòng `Base` |
| **2. Máy đặt `Base`** | `aw sync` tự ghi `Base` mới, giữ dấu của `work-item`, và máy ghi lại `built_from` cho các artifact sau | 7 lần lưu, 1 lần người gõ | `CAP-plan-03`: người không còn xác nhận điểm xuất phát mới, chỉ xác nhận nhánh đích. `INV-001`, `INV-005`: phiên bản của `work-item` không còn tính `Base` |
| **3. Giữ lượt rà** | Báo cáo đã duyệt còn hiệu lực cho bản đã ghép, khi test, e2e và quét của máy trên bản đó đều đạt | 1 lượt rà, 1 lần người gõ | `CAP-deploy-01` và `CAP-verify-18`: merge một phiên bản mà agent rà và người **chưa đọc** đúng y như vậy |

Hai lượt test máy còn nguyên ở cả ba nấc. Lượt ở điểm xuất phát mới cho biết test nào vốn đã đỏ; lượt ở bản đã ghép là thứ duy nhất bắt được hai thay đổi đúng riêng lẻ mà sai khi đứng cạnh nhau.

## 4. Rủi ro của nấc 3

Hai thay đổi không chung file vẫn có thể phá nhau: bên này đổi tên một hàm, bên kia vừa thêm chỗ gọi tên cũ. Merge sạch, agent rà không thấy, chỉ test thấy, mà test chỉ thấy nếu có test chạy qua
chỗ đó. Vì vậy nấc 3 chỉ nên bật khi test của repo đáng tin; đo bằng đột biến (SP15) cho một con số để dựa vào.

GitHub làm điều gần giống khi dời một chồng PR: giữ lời duyệt nếu nội dung không đổi (đọc qua đoạn trích tìm kiếm, chưa mở trang gốc). Khác ở chỗ họ so phần thay đổi, không so bản đã ghép.

## 5. Phương án khác

| | Được | Mất |
|---|---|---|
| A. Để nguyên | không nới gì | chỗ kẹt số 1 còn nguyên |
| **B. Nấc 1 và 2 (đề xuất)** | mỗi lần `sync` còn 1 lượt rà, 1 lần người gõ, và lượt test máy | việc vẫn có thể đuổi theo nhánh đích mãi nếu nó đổi nhanh hơn một vòng rà |
| C. Cả ba nấc, nấc 3 là lựa chọn khai trong `aw/repo.md`, mặc định tắt | hết hẳn chỗ kẹt số 1 | §4 |
| D. Dùng hàng đợi merge của GitHub, engine cho merge dù `Base` cũ | không thêm mã giữ kết luận | engine không kiểm được bản cuối; phải sửa `CAP-deploy-01`; chỉ có ở GitHub |

**Đề xuất: B trước.** Rẻ, ít rủi ro, và phần còn lại sau B mới cho biết C có đáng không. Làm C khi một việc thật vẫn không merge kịp sau B.

## 6. Câu người cần chọn

1. Chọn nấc nào: B, C, D hay A?
2. Đồng ý sửa `interface/` theo cột “Nới luật nào” không? Với `CAP-plan-03`, câu đề nghị thêm: “điểm xuất phát do máy dời tới đầu nhánh đích đã xác nhận thì không phải xác nhận lại”.
3. Nếu có nấc 3: ai bật, người duyệt lời khai của repo (đề xuất) hay từng việc?

## 7. Khi làm

- Test ở `tests/engine/test_cost_today.py` đổi số theo nấc đã chọn. Kèm test ngược cho từng điều kiện ở §3: vi phạm một điều thì phải đi đường cũ.
- Mỗi kết luận được giữ có ghi giữ từ đâu, để người đọc báo cáo thấy.
- Hướng dẫn (`docs/guide/`) nói rõ `aw sync` đã giữ gì và bỏ gì, ngay trong lời in ra.

## 8. Đã làm (D-241)

Plan: `docs/plans/SP17-giam-gia-sync.md`.

- **Điều kiện** (`moves.why_not`): work item đang có dấu duyệt; không còn lần `sync` nào chờ người xác nhận; đầu nhánh đích mới nối tiếp điểm xuất phát cũ; bản ghép đúng bằng hai phần cộng lại, không chỗ nào giải bằng tay;
  và mỗi điều ở §3. Thêm một điều: tài liệu mà lời khai giao cho stage không đổi. Không đọc được `task-plan.md` hay `design.md` thì đi đường cũ.
- **Phiên bản:** `evidence/base.json` ghi `confirmed` (điểm người đã xác nhận) và `now` (chỗ máy dời tới). Phiên bản của `work-item` tính với `confirmed` khi `Base` đang ghi là `now`. Nhờ vậy dấu duyệt, `built_from` và phán chấm còn khớp mà không
  phải ghi lại từng cái. File này đi qua đường lưu, nên sửa tay thì `INV-015` báo.
- **Phán chấm** được giữ khi mọi capability `pass` và mọi đoạn mà phán đó, hay artifact nó chấm, trỏ tới bằng `code:`, `doc:`, `test:` không đổi. `code:` so đúng các dòng đó, `doc:` so mục đó tới tiêu đề kế cùng cấp, `test:` so cả file.
  Không giải được con trỏ ở một trong hai điểm thì coi là đã đổi. Phán bị bỏ thì không bao giờ có hiệu lực lại.
- **Người thấy:** lời in của `aw sync` và gói duyệt báo cáo rà.

| Phải làm lại | Trước | Sau |
|---|---|---|
| Agent lưu lại artifact | 7 | 1 (`delivery`, vì báo cáo rà mới) |
| Lượt chấm | 4 | 0 |
| Lượt test máy, e2e, lượt rà | 2, 1, 1 | 2, 1, 1 |
| Người gõ | 2 | 1 |

**Nếu sau này làm nấc 3:** cần thêm điều kiện là file mà báo cáo rà trỏ tới không đổi. Ở việc D-198 điều này đã xảy ra hai lần. Nấc 3 cũng không bỏ được lượt test và e2e, nên việc vẫn có thể phải `sync` lại nếu nhánh đích đổi trong lúc chúng chạy.
