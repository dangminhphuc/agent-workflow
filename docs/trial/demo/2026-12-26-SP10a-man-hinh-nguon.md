# Màn hình: `/aw <lời>` ghi lời bạn thành nguồn (2026-12-26)

Theo D-212: người xem trước khi viết mã. Vướng 1 của Task 8: việc mới chưa có nguồn thì agent bảo người ra terminal gõ `aw source add`.
Người chọn A: cho xem màn hình.

Cái gì thật: hai gói duyệt (mục 2 và 3) và cách che ở mục 4, chạy bằng engine `82ab908` trên bản chép của repo thử, kèm bản sửa một dòng ở
mục cuối; nguồn được gõ qua đường terminal hiện có. Cái gì không: **mọi dòng mở đầu `aw ·` ngay dưới lời bạn gõ là dựng tay, chưa có mã**.
Mã 4 chữ và mã commit là của bản chép, việc của bạn sẽ khác. Lời gõ chỉ là ví dụ.

## 1. `/aw` trơn khi việc chưa có nguồn

Hiện nay: agent được gọi, rồi bảo bạn ra terminal.

```text
> /aw
aw · việc chưa có nguồn. Gõ /aw <việc bạn muốn>: engine ghi đúng chữ bạn gõ, rồi agent làm tiếp.
```

Agent không được gọi. Nếu bạn gõ `/aw-next`, agent cũng bảo gõ `/aw <việc bạn muốn>` thay vì lệnh terminal.

## 2. Giao việc

```text
> /aw Hiện tên tỉnh thành khi gõ số cố định
aw · đã ghi lời bạn thành nguồn 1, đúng từng chữ.
```

Agent ghi work item, chạy lượt chấm, rồi dừng và in:

```text
aw · 2026-12-26-them-ma-vung   stage: plan (1/8)

CHỜ BẠN DUYỆT · một mã duyệt cả gói
  phạm vi       loại việc: feature; nhánh đích: main
                nguồn 1: person none (tin cậy)
                  “Hiện tên tỉnh thành khi gõ số cố định”

ĐỌC Ở ĐÂU
  docs/aw/2026-12-26-them-ma-vung/work-item.md

TỰ KIỂM
  ! git show fc2e98f

GÕ TIẾP
  /aw-approve                   duyệt cả gói này
  /aw-reject <lý do>            chưa đúng, làm lại

Mã FA82 là dấu vân của đúng nội dung trên. Nội dung đổi thì mã đổi,
nên bạn không thể duyệt nhầm bản cũ.
```

## 3. Nói thêm trước khi duyệt

```text
> /aw Số 02838251239 phải hiện TP Hồ Chí Minh
aw · đã ghi thêm nguồn 2, đúng từng chữ. Gói cũ hết hiệu lực, agent trình gói mới.
```

```text
aw · 2026-12-26-them-ma-vung   stage: plan (1/8)

CHỜ BẠN DUYỆT · một mã duyệt cả gói
  phạm vi       loại việc: feature; nhánh đích: main
                nguồn 1: person none (tin cậy)
                  “Hiện tên tỉnh thành khi gõ số cố định”
                nguồn 2: person none (tin cậy)
                  “Số 02838251239 phải hiện TP Hồ Chí Minh”

ĐỌC Ở ĐÂU
  docs/aw/2026-12-26-them-ma-vung/work-item.md

TỰ KIỂM
  ! git show c9ff459

GÕ TIẾP
  /aw-approve                   duyệt cả gói này
  /aw-reject <lý do>            chưa đúng, làm lại

Mã BB76 là dấu vân của đúng nội dung trên. Nội dung đổi thì mã đổi,
nên bạn không thể duyệt nhầm bản cũ.
```

## 4. Lời có số điện thoại di động hay email

Engine che dữ liệu cá nhân trước khi lưu. Hiện nay đường terminal che mà không báo. Số cố định 11 chữ số ở mục 3 không bị che, số di
động thì bị. Sau khi sửa, bạn thấy đúng chữ đã lưu:

```text
> /aw Số 0912345679 phải hiện Viettel hay VinaPhone
aw · đã ghi nguồn 3, đã che dữ liệu cá nhân. Chữ đã lưu: “Số [redacted: pii] phải hiện Viettel hay VinaPhone”
```

Với trang số điện thoại, số ví dụ thường là chính yêu cầu. Muốn giữ số thì tắt che ở `## PII masking` của lời khai, người duyệt lại.

## 5. Câu hỏi và lời quá ngắn

```text
> /aw nguồn là gì vậy
aw · chưa ghi gì: đọc như câu hỏi, agent trả lời. Là việc muốn giao thì gõ lại, thêm dấu chấm ở cuối.

> /aw ok
aw · chưa ghi gì: lời ngắn quá để làm nguồn. Đúng là việc bạn muốn thì gõ lại, thêm dấu chấm ở cuối.
```

## 6. Sau khi bạn đã duyệt work item

```text
> /aw thêm cả nút xoá ô nhập
aw · chưa ghi: việc đã nhận, lời này chỉ gửi cho agent.
```

Đổi phạm vi sau khi đã nhận việc là phần của SP10b.

## Người chọn

1. Lời nào thành nguồn? **A (đề xuất):** mọi `/aw <lời>` không mở đầu bằng mã, cho tới khi bạn duyệt work item. **B:** chỉ lời đầu tiên.
2. Lời dưới ba chữ? **A (đề xuất):** không ghi, thêm dấu chấm mới ghi. **B:** ghi mọi thứ.
3. Sau khi duyệt work item? **A (đề xuất):** báo một dòng “chưa ghi” (mục 6). **B:** im lặng như nay.
4. Chữ `person none` trong gói? **A (đề xuất):** đổi thành `nguồn 1: lời bạn (tin cậy)`. **B:** để nguyên.

## Vướng 2, thấy khi dựng màn hình

Lượt chấm tự động ở stage `plan` hỏng: `claude` (2.1.358) trả kết quả theo khuôn bằng tool `StructuredOutput`, và `aw guard` chặn tool này.
Người sẽ bị bảo mở một phiên agent khác để chấm. Sửa một dòng ở `src/aw/adapters/claude.py` (thêm `StructuredOutput` vào nhóm tool vô hại,
vì nó không đọc, ghi hay chạy gì). Trên bản chép, có bản sửa thì lượt chấm đạt sau 23 giây. Đã sửa, có test (D-220).

## Sau khi có mã (2026-12-26)

Người chọn A cho cả bốn điểm. Đầu ra dưới đây là thật: mỗi lệnh đi qua hook `UserPromptExpansion` vào bản engine dựng từ `9a216b7`, ở repo nháp;
lượt chấm chạy bằng `claude` thật. Khớp màn hình đã duyệt.

```text
> /aw
aw · việc chưa có nguồn. Gõ /aw <việc bạn muốn>: engine ghi đúng chữ bạn gõ, rồi agent làm tiếp.

> /aw Hiện tên tỉnh thành khi gõ số cố định
aw · đã ghi lời bạn thành nguồn 1, đúng từng chữ.

> /aw
aw · 2026-12-26-man-hinh   stage: plan (1/8)

CHỜ BẠN DUYỆT · một mã duyệt cả gói
  phạm vi       loại việc: feature; nhánh đích: main
                nguồn 1: lời bạn (tin cậy)
                  “Hiện tên tỉnh thành khi gõ số cố định”

ĐỌC Ở ĐÂU
  docs/aw/2026-12-26-man-hinh/work-item.md

TỰ KIỂM
  ! git show fa87380

GÕ TIẾP
  /aw-approve                   duyệt cả gói này
  /aw-reject <lý do>            chưa đúng, làm lại

Mã 121A là dấu vân của đúng nội dung trên. Nội dung đổi thì mã đổi,
nên bạn không thể duyệt nhầm bản cũ.

> /aw Số 02838251239 phải hiện TP Hồ Chí Minh
aw · đã ghi thêm nguồn 2, đúng từng chữ. Gói cũ hết hiệu lực, agent trình gói mới.

> /aw Số 0912345679 phải hiện Viettel hay VinaPhone
aw · đã ghi nguồn 3, đã che dữ liệu cá nhân. Chữ đã lưu: “Số [redacted: pii] phải hiện Viettel hay VinaPhone”

> /aw nguồn là gì vậy
aw · chưa ghi gì: đọc như câu hỏi, agent trả lời. Là việc muốn giao thì gõ lại, thêm dấu chấm ở cuối.

> /aw ok
aw · chưa ghi gì: lời ngắn quá để làm nguồn. Đúng là việc bạn muốn thì gõ lại, thêm dấu chấm ở cuối.

> /aw
aw · 2026-12-26-man-hinh   stage: plan (1/8)

CHỜ BẠN DUYỆT · một mã duyệt cả gói
  phạm vi       loại việc: feature; nhánh đích: main
                nguồn 1: lời bạn (tin cậy)
                  “Hiện tên tỉnh thành khi gõ số cố định”
                nguồn 2: lời bạn (tin cậy)
                  “Số 02838251239 phải hiện TP Hồ Chí Minh”
                nguồn 3: lời bạn (tin cậy)
                  “Số [redacted: pii] phải hiện Viettel hay VinaPhone”

ĐỌC Ở ĐÂU
  docs/aw/2026-12-26-man-hinh/work-item.md

TỰ KIỂM
  ! git show 8d58c1d

GÕ TIẾP
  /aw-approve                   duyệt cả gói này
  /aw-reject <lý do>            chưa đúng, làm lại

Mã 4E07 là dấu vân của đúng nội dung trên. Nội dung đổi thì mã đổi,
nên bạn không thể duyệt nhầm bản cũ.

> /aw-approve 4E07
aw · đã duyệt gói 4E07

> /aw thêm cả nút xoá ô nhập
aw · chưa ghi: việc đã nhận, lời này chỉ gửi cho agent.
```
