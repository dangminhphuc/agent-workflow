# SP4d4 — Wrapper và phát hành engine

Trạng thái: **chờ người duyệt** (brainstorm: D-141). Quyết định nền: D-048, D-116, D-139, D-140. Mã liên quan: `init.engine_line`, `declaration.py` (kiểm `Engine`), `tools/build.py`, `.github/workflows/ci.yml`.

## 1. Mục tiêu và vì sao

Hôm nay mỗi repo đích ghim engine bằng dòng `- Engine: <phiên bản> sha256:<hex>` trong `aw/repo.md`, nhưng không có cách nào lấy đúng bản đó: người dùng tự build `.pyz` từ mã nguồn. Engine cũng chỉ so **phiên bản** với `Engine` (`declaration.py`), không so sha256. Lát này cho người (và agent) chạy `aw` ở bất kỳ repo đích nào mà không có mã nguồn engine, và chỉ chạy đúng bản đã ghim.

**Xong lát này:**
- Gắn thẻ `v<phiên bản>` thì CI dựng `.pyz`, kiểm hai lần dựng cùng sha256, và đính `aw.pyz` cùng `aw.pyz.sha256` vào GitHub Release.
- Repo đích có `aw/aw.py` (do `aw init` ghi): đọc dòng `Engine`, lấy đúng bản đó (bộ nhớ đệm hoặc tải), kiểm sha256, rồi chạy.
- Lệch sha256, thiếu bản, hay không có mạng và chưa có đệm thì dừng với lời nói rõ, không chạy bản khác.

## 2. Mục tiêu / không mục tiêu / phản mục tiêu

Mục tiêu: wrapper chỉ dùng thư viện chuẩn Python ≥ 3.9; quy trình phát hành lặp lại được; mọi lỗi tải thành lời có nguyên nhân.

Không mục tiêu:
- Chữ ký hay chứng thực nguồn gốc (provenance) của bản phát hành. Chữ ký ở SP4d2 là dấu duyệt, việc khác.
- Windows (D-139, D-140): wrapper không chặn Windows nhưng không được kiểm ở đó; quay lại khi người yêu cầu.
- Triển khai và hoàn tác (`Release: yes`): SP6.
- Tự nâng cấp engine: nâng cấp là người sửa dòng `Engine` và duyệt lại lời khai.
- PyPI, trình cài đặt, shell hay PowerShell riêng.

Phản mục tiêu:
- Chạy một bản engine mà sha256 không khớp dòng `Engine`, dù chỉ một lần — trừ ngoại lệ sau merge ở §5 (D-185):
  lời khai ở điểm xuất phát của việc đã merge được đọc mà không so engine, để `deploy` và `operate` chạy tiếp.
- Wrapper in ra hay lưu token, hoặc một dòng giống secret (INV-015).
- Tải xong mà ghi dở vào bộ nhớ đệm, để lần sau chạy nhầm một bản hỏng.

## 3. Phát hành

- Thẻ `v<__version__>` (ví dụ `v2.0.0.dev0`). Workflow `release.yml` chạy khi có thẻ; **dừng** nếu phần sau `v` khác `aw.__version__`.
- Các bước: build hai lần, so sha256, `python -I -S aw.pyz --version`, tạo `aw.pyz.sha256` (một dòng `<hex>  aw.pyz`), đính cả hai vào Release.
- Repo công khai, không cần token (D-141 vấn đề 1). Không gắn nhãn “mới nhất”: wrapper luôn tải theo thẻ chính xác.
- Việc sha256 giống nhau giữa các hệ điều hành đã được CI hiện có kiểm ngầm (ma trận Ubuntu/macOS dựng cùng bytes); `release.yml` chỉ dựng trên Ubuntu.
- **Từ SP27 (D-268), một PR merge vào `main` tự ra bản mới:** `release.yml` tính version, test, commit version và gắn thẻ. Không nhân bản tay. Luồng đó hỏng thì sửa rồi chạy lại. Phải phát hành tay thì: `python tools/bump.py <phiên bản>` (đủ năm file), commit vào `main`, rồi gắn thẻ `v<phiên bản>` ở đúng commit đó. Dòng ghim ở `aw/repo.md` nâng bằng PR riêng (`docs/viec-can-nguoi.md`). Checklist ngay dưới là cách làm tới hết `dev16`, giữ để tra.
- **Nhân một bản (checklist, D-194; lần `dev9` làm đúng):** một commit gồm bốn file — `src/aw/__init__.py` (`__version__`), `aw/repo.md` (dòng `Engine: <phiên bản> sha256:<hex>`, `<hex>` là `sha256sum dist/aw.pyz` của bản dựng tại chỗ bằng `tools/build.py`: dựng tái lập nên trùng sha CI dựng), `tests/engine/test_guide.py` (`VERSION`: test chạy lại trang cài đặt với đúng phiên bản), `docs/guide/cai-dat-va-loi.md` (bốn chỗ nhắc phiên bản); rồi `git tag v<phiên bản>` và đẩy thẻ. Quên một trong hai file cuối thì CI của thẻ đỏ và không có Release. Trước khi gắn thẻ, kiểm trong bản chép ở `/tmp`: dựng, so sha với sha sẽ ghim, chạy `test_guide.py`.

## 4. Wrapper `aw/aw.py`

- `aw init` ghi file này từ bản nhúng trong `.pyz` (một nguồn, ghi byte-giống-nhau); thiếu thì `aw init` tạo, có sẵn khác nội dung thì báo, không ghi đè.
- Chạy: `python3 aw/aw.py <lệnh aw…>`. Luồng:
  1. Đọc `aw/repo.md`, lấy `Engine`. Không có, hay là `TODO`, hay không đúng dạng thì dừng (`Engine` chưa khai).
  2. Tìm `<đệm>/aw-<phiên bản>-<sha256>.pyz`. Có thì **tính lại sha256** và so; lệch thì xoá và coi như chưa có.
  3. Chưa có: tải `<base>/v<phiên bản>/aw.pyz` vào tệp tạm cùng thư mục, tính sha256, chỉ khi khớp mới đổi tên thành tệp đệm (ghi nguyên tử). Lệch thì xoá tệp tạm và dừng.
  4. Chạy `python3 -I -S <tệp đệm> <đối số>` và trả mã thoát của nó.
- `<base>` mặc định là địa chỉ Releases của repo chính thức (hằng trong wrapper); biến môi trường `AW_RELEASE_BASE` ghi đè (gương, hoặc `file://` trong test).
- `<đệm>`: `AW_CACHE` nếu có, không thì thư mục người dùng (`~/.cache/aw`, hay `XDG_CACHE_HOME`).
- Giờ chờ mạng 30 giây mỗi lần đọc; tải tối đa 64 MiB; lỗi mạng báo URL (không có thông tin xác thực) và gợi ý đặt `AW_CACHE` có sẵn bản.

## 5. Engine tự kiểm sha256

Khi chạy từ `.pyz`, `declaration.py` so cả **sha256** của chính `.pyz` đang chạy với `Engine` (hôm nay chỉ so phiên bản). Lệch thì từ chối với cùng lời khuyên (“chạy đúng bản đã khai hoặc sửa mục `Engine`”). Chạy từ mã nguồn (không có `.pyz`) giữ như cũ. Đây là lớp thứ hai khi ai đó chạy `.pyz` mà không qua wrapper.

Ngoại lệ (D-185): khi thay đổi của việc đã nằm trên nhánh đích, mọi phần của lời khai ở điểm xuất phát đã duyệt,
và cổng chỉ đóng vì khác phiên bản hay sha256 của engine, `deploy` và `operate` vẫn chạy bằng bản lời khai đã duyệt
ở điểm xuất phát đó. Không stage nào trước `deploy` chạy lại. Lượt chấm của `operate` (khi có tín hiệu mới) cũng chạy
bằng lệnh `Judge` đã duyệt ở điểm xuất phát đó.

## 6. Kiểm chứng

- Wrapper: test chạy với `file://` làm `AW_RELEASE_BASE` và `AW_CACHE` tạm: khớp thì chạy và trả đúng mã thoát; sha256 lệch (khi tải và khi đệm bị sửa) thì dừng và không để lại tệp; thiếu bản; `Engine` là `TODO`; ghi nguyên tử (cắt ngang không để tệp dở).
- `aw init` ghi wrapper; chạy lần hai không đổi; file có sẵn khác thì báo.
- Engine kiểm sha256: lệch từ chối, khớp qua, chạy từ nguồn không đổi.
- `release.yml`: kiểm cú pháp bằng `actionlint` nếu có; một bước dừng khi thẻ khác phiên bản có test riêng (hàm Python nhỏ trong `tools/`).
- e2e: một kịch bản chạy `aw/aw.py` với `.pyz` cục bộ qua `file://`.

## 7. Điều agent tự đặt (người xem lại)

1. Tên thẻ `v<phiên bản>` và việc `release.yml` dừng khi lệch `aw.__version__`.
2. Wrapper là file trong repo đích do `aw init` ghi (`aw/aw.py`), không phải thứ người tự chép.
3. Engine tự kiểm sha256 của `.pyz` (mục 5), thêm ngoài yêu cầu gốc “wrapper tải kiểm sha256” (D-048).
4. Bộ nhớ đệm đặt tên theo `<phiên bản>-<sha256>` và luôn tính lại sha256 khi dùng.
5. Giới hạn: 64 MiB, 30 giây.
6. Không tải bản “mới nhất” và không tự nâng cấp.
