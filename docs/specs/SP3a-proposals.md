# SP3a (dữ liệu) — đề xuất (đã chốt, D-073)

**Tài liệu lịch sử.** Người đã chốt cả D1–D8 theo mục “Đề xuất” (D-073); thiết kế hiện hành ở `docs/specs/SP3a-data.md`. Nền: D-067 (một người giữ mọi vai), D-068 (artifact trong repo, merge cùng mã), D-069 (làm lại theo mục),
D-070 (gọn lần dừng, tự chạy), D-071 (máy gọi agent chấm).

Tên file, lệnh và trường dưới đây là ví dụ để hình dung; spec chốt chính xác.

## D1 — Định dạng artifact
- A. Markdown theo khuôn cố định. B. YAML hoặc JSON. C. Markdown kèm khối YAML.
- **Đề xuất: A** cho artifact người đọc và duyệt; **JSON** cho bằng chứng máy ghi. Máy phát khung trống, agent điền,
  máy kiểm ngay, lỗi báo theo dòng (như SP2). Heading và tên trường tiếng Anh, nội dung tiếng Việt (như D-011).
- Cái giá: SP4 viết bộ đọc cho từng loại artifact; đổi khuôn phải sửa bộ đọc.

## D2 — Dấu duyệt
Interface đòi dấu duyệt gắn với nội dung (cả artifact hoặc một phần), nội dung đổi thì mất hiệu lực.

- A. Ô đánh dấu ngay trong file artifact, người tự tick (v1). Agent tick được như người.
- B. Người duyệt bằng lệnh `aw` chạy trong terminal tương tác của mình; máy ghi vào file dấu duyệt riêng: mục, dấu
  vân tay nội dung, tên (theo git), lúc nào.
- C. Như B, thêm chữ ký bằng khoá của người duyệt (`ssh-keygen -Y sign`); khoá được khai trong lời khai của repo; máy
  kiểm chữ ký.
- **Đề xuất: B mặc định, C bật được trong lời khai.**
- B chặn agent tự duyệt do nhầm hay do làm theo quán tính; **không** chặn agent cố ý giả (ghi thẳng file, giả
  terminal), chỉ còn lịch sử git để soát. C chặn được nếu agent không dùng được khoá (khoá có mật khẩu và không nạp
  sẵn, hoặc khoá cứng phải chạm); cái giá là cài thêm và mỗi lần duyệt thêm một thao tác.
- Duyệt ngay trong khung chat của agent là phần thêm của adapter (SP5), phải được harness hỏi người.
- Trường chỉ người được ghi (câu trả lời, lựa chọn và lý do ở việc `high`, dấu cần lưu bền, quyết từng mục) nằm trong
  artifact nhưng do lệnh `aw` ghi và có bản ghi dấu vân tay; agent sửa thì máy thấy lệch.

## D3 — Chỗ nháp và quét secret (`INV-015`, `CAP-plan-06`, `CAP-plan-07`)
- A. Agent ghi thẳng vào thư mục artifact, máy quét lúc commit.
- B. Agent ghi vào chỗ nháp bị git bỏ qua; lệnh `aw save` quét secret (với bản chữ nguồn còn che dữ liệu cá nhân), đạt
  mới chép vào thư mục artifact, ghi dấu vân tay, rồi xoá nháp. File trong thư mục artifact mà dấu vân tay không do máy
  ghi thì không hợp lệ.
- **Đề xuất: B.** Định nghĩa “lưu bền” = nằm trong thư mục artifact hoặc trong git. Bằng chứng: máy giữ đầu ra trong bộ
  nhớ, quét, rồi mới ghi. Người sửa tay thì chạy `aw save` lại.
- Cái giá: secret còn nằm tạm trên đĩa ở chỗ nháp; bản ghi phiên của agent nằm ngoài tầm quy trình.

## D4 — Mã mục, dấu vân tay, “dựng từ phiên bản nào” (`INV-005`, D-069)
- Mã theo việc, không dùng lại mã đã xoá: `Q-1`, `REQ-1`, `DEC-1`, `DES-1` (phần mô tả thiết kế), `TSK-1`, `FIND-1`.
- Dấu vân tay: SHA-256 của nội dung mục đã chuẩn hoá (xuống dòng, khoảng trắng cuối dòng, Unicode NFC); máy tính, agent
  không ghi. Phiên bản artifact là dấu vân tay cả file — không đánh số.
- “Dựng từ” và dấu vân tay từng mục: A. ghi ở đầu file artifact (v1); B. file trạng thái riêng của việc, chỉ máy ghi.
- **Đề xuất: B.** Máy ghi phiên bản input lúc giao input cho agent. Nhờ nằm ngoài nội dung được duyệt, ghi lại không
  làm mất dấu duyệt. Dấu duyệt cả khối lưu kèm dấu vân tay từng mục, để duyệt phần đổi vẫn thành duyệt cả khối.
- Cái giá: đọc file artifact không thấy nó dựng từ đâu; xem qua `aw`.

## D5 — Đoạn nguồn, con trỏ, liên kết test ↔ yêu cầu
- Mỗi nguồn một file bản chữ; máy chia đoạn theo khối (đoạn văn, gạch đầu dòng), đoạn bị che vẫn giữ mã.
- Con trỏ: đoạn nguồn `src:1.3`; mục artifact `REQ-2`; mã `code:src/auth.py#L10-L20`; test
  `test:tests/auth_test.py::test_unlock`; tài liệu `doc:docs/auth.md#khoa-tai-khoan`.
- Con trỏ tới mã giải trên đúng phiên bản được phán; máy giữ dấu vân tay các dòng đó để biết khi chúng đổi. Đã loại:
  trỏ theo tên hàm — phải hiểu cú pháp từng ngôn ngữ.
- Test ↔ yêu cầu: A. chú thích trong mã test (`covers:` của v1); B. bảng trong lời khai của thay đổi.
- **Đề xuất: B** — mã `REQ-2` chỉ có nghĩa trong một việc nên chú thích trong mã sẽ đụng nhau và cũ dần; bảng không
  phụ thuộc ngôn ngữ, máy kiểm được test có thật.
- Cái giá: đổi tên test phải sửa bảng; số dòng trong con trỏ mã không đọc được ý nếu không mở file.

## D6 — Thư mục và file
```
docs/aw/2026-11-29-khoa-tai-khoan/
├── work-item.md      sources/1.md …
├── requirements.md   open-questions.md
├── design.md         task-plan.md         change.md
├── review/1.md, 2.md          ← mỗi lượt rà một file
├── delivery.md       operational-feedback.md
├── evidence/*.json
├── approvals.json    ← dấu duyệt
└── state.json        ← dựng từ, dấu vân tay (máy ghi)
```
- Đường dẫn cố định, không cấu hình. Tên việc: ngày và tên ngắn; máy từ chối tên đã có. Loại việc đọc từ work item,
  không suy từ tên nhánh (D-048).
- Mỗi artifact một file, không chia file theo mục. Báo cáo rà mỗi lượt một file, vì task nối thêm trỏ tới phát hiện của
  lượt trước.
- Cái giá: việc nào cũng có hơn chục file.

## D7 — Artifact ghi sau merge
`delivery` có phần trước merge (đường lui, quyết định phát hành) đi cùng nhánh của việc; người merge, phiên bản đã
merge, kết quả phát hành và `operational-feedback` chỉ có sau merge.

- A. Máy commit thẳng vào nhánh đích. Thường bị luật bảo vệ nhánh chặn, và đưa thứ chưa ai merge vào nhánh đích.
- B. Mỗi việc thêm một PR nhỏ chỉ để ghi. Thêm một lần dừng cho mọi việc (trái D-070).
- C. Nhánh ghi chép riêng (ví dụ `aw-records`), cùng cấu trúc thư mục, máy ghi và đẩy; không đụng nhánh đích.
- **Đề xuất: C.** Không thêm lần dừng. Máy đẩy, không phải agent (bảng quyền).
- Cái giá: hồ sơ một việc nằm ở hai nơi; đây là cơ chế nhánh riêng đã không chọn ở D-068, nay chỉ dùng cho phần sau
  merge.

## D8 — Phiên bản của thay đổi mã (`CAP-deploy-01`)
- A. Mã commit đầu nhánh. Ghi báo cáo rà cũng tạo commit nên làm đổi phiên bản; squash làm mất mã commit.
- B. Dấu vân tay của toàn bộ file git theo dõi, **trừ thư mục artifact**.
- **Đề xuất: B**, kèm điểm xuất phát. Test, quét và rà chỉ chạy trên nội dung đã commit. Trước merge máy so dấu vân tay
  của nhánh với bản đã rà; sau merge ghi commit merge.
- **Nhánh đích** là nhánh việc này sẽ merge vào (`main`, `develop`, `release/*`…), không cố định. Work item ghi điểm
  xuất phát và nhánh đích; người chọn ở `plan`, máy gợi ý, agent không tự chọn. Đưa `develop` về `main` để phát hành
  nằm ngoài work item (trang `deploy`: gộp nhiều thay đổi vào một bản phát hành là việc ngoài quy trình).
- Chỗ hở: interface định nghĩa “nhánh chính” là nhánh sản phẩm được xây từ đó, nên repo tách `develop` và `main` cần sửa
  câu đó thành “nhánh đích của việc” (sửa interface, trình riêng).
- Kéo nhánh đích vào nhánh của việc = đổi điểm xuất phát: xác nhận lại ở `plan`, chạy lại test và quét, rà lại; nếu
  không làm vậy, việc của người khác bị tính vào thay đổi này.
- Cái giá: chỉ cập nhật theo nhánh đích cũng phải đi một vòng; repo bật luật “nhánh phải cập nhật trước khi merge” thì
  gặp việc này thường xuyên. Chi tiết vòng đó thuộc 3b. Nhánh đích đi tiếp mà không kéo vào thì máy không kiểm được kết
  quả sau khi ghép với việc khác; phần đó thuộc CI của repo.
