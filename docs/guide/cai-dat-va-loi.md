# Cài đặt `aw` và xử lý lỗi thường gặp

Trang này dành cho người dùng `aw` trong repo của mình. Bản đang viết: `v2.0.0.dev8`.

## Yêu cầu

- Python 3.9 trở lên (`python3 --version`).
- Repo đích là một git repo.
- Hiện chỉ Linux được kiểm trong CI. Windows chưa được hỗ trợ.

## Cài đặt

Làm một lần cho mỗi repo, ở thư mục gốc của repo đích:

1. Tải `aw.pyz` và `aw.pyz.sha256` của thẻ `v2.0.0.dev8` từ trang Release của repo engine, rồi đặt cả hai vào thư mục gốc của repo đích.
2. Kiểm file vừa tải:

   ```bash
   sha256sum -c aw.pyz.sha256
   ```

   Kết quả: `aw.pyz: OK`.

3. Chạy `python3 aw.pyz init`. Lệnh ghi `aw/aw.py` và `aw/repo.md` vào nhánh `aw/setup`.
4. Mở `aw/repo.md`, sửa dòng `- Engine:` thành `2.0.0.dev8 sha256:<hex>`. `<hex>` là kết quả của `sha256sum aw.pyz`.
5. Duyệt lời khai ở terminal của bạn: `python3 aw/aw.py approve declaration`. Sau đó merge nhánh `aw/setup`.
6. Kiểm cài đặt:

   ```bash
   python3 aw/aw.py --version
   ```

   Lệnh in số phiên bản và thoát với mã 0. Sau bước này, `aw.pyz` ở thư mục gốc không còn cần; bạn có thể xoá nó. `aw/aw.py` tự tải đúng bản engine đã ghim.

Từ đây, mọi lệnh engine trong repo là `python3 aw/aw.py <lệnh>`.

## Dự phòng: tải tay

Chỉ cần khi `aw/aw.py` không tải được bản engine (máy không tới được trang Release). Đặt file `aw.pyz` đã tải vào thư mục đệm `$AW_CACHE` (hoặc `~/.cache/aw` nếu không đặt `AW_CACHE`), đổi tên thành `aw-2.0.0.dev8-<hex>.pyz`. Ở đây `<hex>` là sha256 của file. Wrapper chỉ dùng file này sau khi kiểm sha256 khớp dòng `- Engine:`.

Nếu file đệm không khớp sha256, wrapper xoá nó và tải lại.

## Lỗi thường gặp

Wrapper in các thông báo sau với tiền tố `aw.py: `, và thoát với mã 1 mà không chạy engine.

| Thông báo | Việc cần làm |
|---|---|
| `aw.py: aw/repo.md không có dòng` | Chạy `python3 aw.pyz init` ở thư mục gốc repo, hoặc thêm dòng `- Engine: 2.0.0.dev8 sha256:<hex>` vào `aw/repo.md`. |
| `ở aw/repo.md chưa khai hay sai dạng` | Dòng `- Engine:` phải có dạng `<phiên bản> sha256:<64 chữ số hex>`. Không để `TODO`. |
| `khác bản đã ghim` | File tải về không khớp sha256 trong `- Engine:`. Kiểm lại cả hai: đúng phiên bản, và `<hex>` là kết quả `sha256sum aw.pyz` của đúng file trên Release. |
| `không tải được` | Máy không tới được trang Release và chưa có bản đệm. Đặt `AW_CACHE` tới thư mục có sẵn file theo mục dự phòng, hoặc thử lại khi có mạng. |
