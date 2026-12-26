# SP10a: màn hình sau buổi thử (D-221)

Đầu ra thật: mỗi lệnh đi qua hook `UserPromptExpansion` vào bản engine dựng từ `f47be92`, ở repo nháp; lượt chấm chạy bằng `claude` thật.
Artifact của yêu cầu và thiết kế chép từ buổi thử. Lượt chấm thiết kế đầu tiên bắt sửa hai câu (giám khảo AI không cho cùng kết quả mỗi lần).

## Plan: giao việc, gói có điểm xuất phát, lời sau `/aw-next`

```text
> /aw Hiện tên tỉnh thành khi gõ số cố định
aw · đã ghi lời bạn thành nguồn 1, đúng từng chữ.

> /aw
aw · 2026-12-26-man-hinh2   stage: plan (1/8)

CHỜ BẠN DUYỆT · một mã duyệt cả gói
  phạm vi       loại việc: feature; nhánh đích: main
                điểm xuất phát: fa2107d “aw: duyệt lời khai”
                nguồn 1: lời bạn (tin cậy)
                  “Hiện tên tỉnh thành khi gõ số cố định”

ĐỌC Ở ĐÂU
  docs/aw/2026-12-26-man-hinh2/work-item.md

TỰ KIỂM
  ! git show 7476e65

GÕ TIẾP
  /aw-approve                   duyệt cả gói này
  /aw-reject <lý do>            chưa đúng, làm lại

Mã F41F là dấu vân của đúng nội dung trên. Nội dung đổi thì mã đổi,
nên bạn không thể duyệt nhầm bản cũ.

> /aw-next Them ma vung 83
aw · chưa ghi: /aw-next chỉ chạy tiếp. Giao việc thì gõ /aw <lời>.

> /aw-approve F41F
aw · đã duyệt gói F41F
```

## Require: câu hỏi in trọn

```text
> /aw
aw · 2026-12-26-man-hinh2   stage: require (2/8)

CẦN LỜI CỦA BẠN
  Q-1           Sau sáp nhập tỉnh thành năm 2025, các mã vùng cũ vẫn chạy song song. Khi gõ số cố định, trang hiện
                tên nào: tên cũ (ví dụ 0274 là "Bình Dương"), tên mới sau sáp nhập ("TP. Hồ Chí Minh"), hay cả hai?
                tạm giả định: Hiện tên tỉnh thành cũ (63 tỉnh thành trước sáp nhập 2025), mỗi mã vùng đúng một tên,
                theo bảng mã vùng của Thông tư 22/2014/TT-BTTTT.
                đúng như giả định thì gõ: /aw Q-1 giữ

ĐỌC Ở ĐÂU
  docs/aw/2026-12-26-man-hinh2/open-questions.md

GÕ TIẾP
  /aw Q-1 <trả lời>             trả lời một mục
```

## Require: trả lời không dấu, lời đồng ý không còn thành từ chối

```text
> /aw Q-1 giu
aw · đã ghi câu trả lời `Q-1`; agent gọi `aw next`

> /aw REQ-1 approve
aw · chưa ghi gì. Lời này sẽ TRẢ LẠI requirements: “REQ-1: approve”. Đúng ý thì gõ lại y hệt; muốn duyệt thì gõ /aw-approve.

> /aw-approve
aw · đã duyệt gói 01DD
```

## Design: quyết định in trọn

```text
> /aw
aw · 2026-12-26-man-hinh2   stage: design (3/8)

CHỜ BẠN DUYỆT · một mã duyệt cả gói
  thiết kế      DEC-1 Giữ tên tỉnh thành ở đâu
                  chọn A: Đổi mảng thành một bảng mã → tên trong `kiem_tra.js`; `MA_VUNG` vẫn được xuất ra là danh
                    sách mã, lấy từ khoá của bảng.
                    Được: mỗi mã và tên nằm một chỗ, không thể có mã thiếu tên; luật kiểm số và test cũ dùng
                    `MA_VUNG` như trước.
                    Mất: phải viết lại khối khai báo mã vùng.
                  không chọn B: Giữ nguyên `MA_VUNG`, thêm bảng tên riêng.
                DEC-2 Hiện tên ở chỗ nào trên trang
                  chọn A: Một dòng riêng `#tinh_thanh` nằm giữa biểu mẫu và `#ket_qua`, chỉ chứa tên, được cập nhật
                    theo ô nhập.
                    Được: tên gắn với số đang gõ, tách khỏi kết quả kiểm; việc xoá kết quả cũ không đụng tới nó.
                    Mất: trang thêm một vùng.
                  không chọn B: Một dòng trong `#ket_qua`.
                DES-1 Tra tên từ nội dung ô nhập
                DES-2 Cập nhật dòng tên trên trang

ĐỌC Ở ĐÂU
  docs/aw/2026-12-26-man-hinh2/design.md

TỰ KIỂM
  ! git show ded0173

GÕ TIẾP
  /aw-approve                   duyệt cả gói này
  /aw DEC-1 <điều muốn đổi>     đổi một mục
  /aw-reject <lý do>            chưa đúng, làm lại

Mã 5C3E
```

## Design: trả lại phải gõ hai lần, và lùi lại

```text
> /aw DEC-1 approve
aw · chưa ghi gì. Lời này sẽ TRẢ LẠI design: “DEC-1: approve”. Đúng ý thì gõ lại y hệt; muốn duyệt thì gõ /aw-approve.

> /aw DEC-1 approve
aw · đã từ chối `design`; agent gọi `aw next` để sửa theo lý do

> /aw-approve
aw · bạn đã trả lại design: “DEC-1: approve”. Bản đó chưa đổi; vẫn muốn duyệt thì gõ /aw-approve 5C3E

> /aw-approve 5C3E
aw · đã duyệt gói 5C3E
```
