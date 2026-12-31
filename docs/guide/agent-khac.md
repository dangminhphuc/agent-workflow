# Dùng với agent khác Claude Code

Vòng làm việc của `aw` chỉ cần một agent chạy được lệnh và sửa được file. Với agent không phải Claude Code, engine chỉ có lời dặn, **không có hàng rào**.

## Bắt đầu

1. Cài `aw` theo [trang cài đặt](cai-dat-va-loi.md), phần “Không dùng Claude Code”.
2. Tạo việc trong terminal, rồi mở agent ở worktree mà lệnh in ra:

   ```text
   python3 aw/aw.py start <YYYY-MM-DD-tên-ngắn> --target <nhánh>
   python3 aw/aw.py source add <YYYY-MM-DD-tên-ngắn>
   ```

3. Lấy lời dặn và đưa cho agent, bằng cách dán vào phiên hay đặt vào file chỉ dẫn mà agent đó đọc:

   ```text
   python3 aw/aw.py adapter text
   ```

4. Khi agent dừng và bảo tới lượt bạn, chạy `python3 aw/aw.py show` trong terminal của bạn. Lệnh in ra từng lệnh cần gõ.
5. Lời khai có mục `## Pull request` thì sau khi duyệt đường lui ở `deploy`, chạy `python3 aw/aw.py publish` trong terminal của bạn để engine đẩy nhánh và mở
   pull request ([cách khai](sau-khi-merge.md#để-engine-đẩy-nhánh-và-mở-pull-request)).
6. Muốn đặt luật thì chạy `python3 aw/aw.py rule add "<dòng>"` trong terminal của bạn ([ba loại luật và cách viết](claude-code.md#đặt-luật)); viết sai khuôn thì lệnh in ra
   các khuôn đúng. Uỷ quyền thì chạy trong worktree của việc.
7. Muốn đổi ý, dừng hay bỏ việc khi agent đang làm dở thì chạy `python3 aw/aw.py say "<lời>"` trong terminal của bạn, gõ `yes`. `say "dừng"`, `say "tiếp"`, `say "huỷ việc: <lý do>"`,
   `say "cứ viết đi"` có nghĩa như [các lệnh cùng chữ trong phiên Claude Code](claude-code.md#nói-thêm-giữa-chừng). Lời khác thì agent đọc ở lần `next` kế, trước mọi việc khác; engine không cho nó lưu
   file hay làm task khi chưa đọc.
8. Khi agent bảo cần một phiên chấm riêng, mở phiên mới và đưa cho nó lời dặn của `python3 aw/aw.py adapter text --judge`.

## Bạn mất gì so với Claude Code

| | Claude Code | Agent khác |
|---|---|---|
| Chặn agent sửa `aw/`, `docs/aw/` hay chạy lệnh ngoài danh sách | hook chặn từng lần gọi | chỉ là lời dặn |
| Duyệt trong phiên bằng `/aw-approve` | có | không: duyệt ở terminal |
| Báo cho bạn agent hiểu lời nói thêm là gì | engine in một dòng cuối lượt | tự xem ở `docs/aw/<việc>/directives.md` |
| Gói duyệt in đúng nguyên văn | engine so từng chữ | tự xem bằng `aw show` |
| Kiểm khuôn, quét, chạy test, dấu duyệt gắn với nội dung | có | có, như nhau |

Lệnh chỉ dành cho người đòi một terminal thật và chữ `yes`. Agent nào tự mở được terminal giả thì vẫn gõ được, nên **đừng cho agent quyền chạy mọi lệnh mà không hỏi**. Hãy đặt giới hạn ở chính agent đó: chỉ cho phép `python3 aw/aw.py`, các lệnh git chỉ đọc, và việc sửa file trong worktree.
