# Cài đặt `aw` và xử lý lỗi thường gặp

Trang này dành cho người dùng `aw` trong repo của mình. Bản đang viết: `v2.0.0.dev11`.

## Yêu cầu

- Python 3 (`python3 --version`). CI chỉ kiểm bản Python 3 mới nhất trên Linux; Python 3.9 và các bản cũ hơn chưa được kiểm.
- Repo đích là một git repo.
- Hiện chỉ Linux được kiểm trong CI. macOS chưa được kiểm; Windows chưa được hỗ trợ.

## Cài đặt

Làm một lần cho mỗi repo, ở thư mục gốc của repo đích:

1. Tải `aw.pyz` và `aw.pyz.sha256` của thẻ `v2.0.0.dev11` từ trang Release của repo engine, rồi đặt cả hai vào thư mục gốc của repo đích.
2. Kiểm file vừa tải:

   ```bash
   sha256sum -c aw.pyz.sha256
   ```

   Kết quả: `aw.pyz: OK`.

3. Chạy `python3 aw.pyz init`. Lệnh tạo `aw/repo.md`, với dòng `- Engine:` đã điền sẵn bằng đúng bản `aw.pyz` này. Lệnh cũng commit `aw/aw.py` và `.claude/commands/aw-start.md` lên nhánh `aw/setup`.
4. Điền mọi chỗ `TODO` trong `aw/repo.md`: phần mã sản xuất, lệnh test, lệnh kiểm e2e. Xem còn chỗ nào thiếu bằng `python3 aw/aw.py declaration check` (sau khi có `aw/aw.py`, tức sau khi nhánh `aw/setup` được merge; trước đó dùng `python3 aw.pyz declaration check`).
5. Làm theo đúng các dòng `aw init` in ra: đẩy nhánh `aw/setup`, mở PR; người duyệt chạy `python3 aw/aw.py approve declaration` rồi merge.
6. Kiểm cài đặt:

   ```bash
   python3 aw/aw.py --version
   ```

   Lệnh in số phiên bản và thoát với mã 0. Khi đã có `aw/aw.py`, `aw.pyz` ở thư mục gốc không còn cần; bạn có thể xoá nó. `aw/aw.py` tự tải đúng bản engine đã ghim.

Từ đây, mọi lệnh engine trong repo là `python3 aw/aw.py <lệnh>`.

## Dự phòng: tải tay

Chỉ cần khi `aw/aw.py` không tải được bản engine (máy không tới được trang Release). Đặt file `aw.pyz` đã tải vào thư mục đệm, đổi tên thành `aw-2.0.0.dev11-<hex>.pyz`. Ở đây `<hex>` là sha256 của file. Wrapper chỉ dùng file này sau khi kiểm sha256 khớp dòng `- Engine:`. Thư mục đệm là `$AW_CACHE` nếu có; nếu không thì `$XDG_CACHE_HOME/aw` nếu có; nếu không thì `~/.cache/aw`.

Nếu file đệm không khớp sha256, wrapper xoá nó và tải lại.

## Lỗi thường gặp

Wrapper in các thông báo sau với tiền tố `aw.py: `, và thoát với mã 1 mà không chạy engine.

| Thông báo | Việc cần làm |
|---|---|
| `aw.py: aw/repo.md không có dòng` | Thêm dòng `- Engine: 2.0.0.dev11 sha256:<hex>` vào `aw/repo.md`, `<hex>` là `sha256sum aw.pyz`. |
| `ở aw/repo.md chưa khai hay sai dạng` | Dòng `- Engine:` phải có dạng `<phiên bản> sha256:<64 chữ số hex>`. Không để `TODO`. |
| `khác bản đã ghim` | File tải về không khớp sha256 trong `- Engine:`. Kiểm lại cả hai: đúng phiên bản, và `<hex>` là kết quả `sha256sum aw.pyz` của đúng file trên Release. |
| `không tải được` | Máy không tới được trang Release và chưa có bản đệm. Đặt `AW_CACHE` tới thư mục có sẵn file theo mục dự phòng, hoặc thử lại khi có mạng. |
| `không có lời khai ở điểm xuất phát` | Đây là thông báo của `aw next`, không phải của wrapper: lời khai chưa được duyệt ở nhánh đích. Làm bước 5 của mục Cài đặt: người duyệt chạy `python3 aw/aw.py approve declaration` rồi merge. |
