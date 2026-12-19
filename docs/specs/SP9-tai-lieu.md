# SP9 — Tài liệu người dùng

Trạng thái: **spec chờ duyệt**. Mục 3 đã được người duyệt (cài bằng `aw init` + `python3 aw/aw.py`). Mục 1, 2, 4 là đề xuất của agent, chờ người chọn. Nền: D-186 (tài liệu `docs/guide/` xếp sau việc engine), `docs/guide/claude-code.md`, SP6a–SP6b, D-141 (wrapper, SP4d4).

## 1. Mục tiêu và vì sao

Người dùng cuối cài được `aw` vào repo của họ, chạy trọn một việc, và biết xử lý các lỗi thường gặp mà không phải hỏi người duy trì engine.

Không mục tiêu: mô tả quy trình phát hành, CI, hay các quyết định nội bộ (những thứ đó ở `docs/decisions.md` và `PROGRESS.md`).

## 2. Phạm vi (đề xuất 1a, cắt lát)

Đợt đầu:
- **Cài đặt:** yêu cầu (Python ≥ 3.9 theo `pyproject.toml`; git; hiện chỉ Linux được kiểm trong CI; Windows chưa hỗ trợ), `aw init`, `python3 aw/aw.py --version`. Phần này dẫn tới mục 1 của `claude-code.md` thay vì chép lại.
- **Bảng lỗi thường gặp:** lệch sha256 (wrapper dừng, không chạy), thiếu mạng khi chưa có bản đệm, `Engine` là `TODO`, lời khai chưa duyệt ở nhánh đích. Mỗi lỗi ghi thông báo thật mà người dùng sẽ thấy, và việc cần làm.
- **Dự phòng:** tải `aw.pyz` và `aw.pyz.sha256` tay từ Release, chỉ khi không dùng được `aw/aw.py`.

Đợt sau (không làm trong SP9 đợt đầu): ví dụ trọn luồng đầy đủ — mở rộng `claude-code.md` mục "Vòng làm việc" thay vì tạo file mới; gộp D-172 #6–7 và D-163 #4 khi các điểm đó đã chốt.

## 3. Cách cài — đã duyệt

Cách cài chính là `aw init` ghi `aw/aw.py` vào repo đích; người dùng chạy `python3 aw/aw.py <lệnh>`. Wrapper đọc `Engine: <phiên bản> sha256:<hex>` trong `aw/repo.md`, tải đúng `aw.pyz` của thẻ đó, kiểm sha256, rồi chạy. Không hướng dẫn `pip install` cho người dùng repo; chạy từ mã nguồn chỉ nói ở phần người đóng góp (nếu có).

## 4. Đối tượng (đề xuất 2a)

Dev dùng `aw` trong repo của họ, đọc trực tiếp các lệnh CLI. Trang người dùng không dẫn số quyết định (D-xxx) và không mô tả CI.

## 5. Cách làm việc (đề xuất 4a, spec ngắn)

- Mỗi trang có các lệnh và thông báo lỗi được chạy lại trên `.pyz` đã build (cùng cách với `tests/engine/e2e_driver.py`) trước khi merge, để tài liệu không lệch khỏi hành vi.
- Trang viết bằng tiếng Việt, đặt trong `docs/guide/`.
- Phiên bản đang ghi trong trang: `v2.0.0.dev8`. Khi phát hành bản mới, rà lại các lệnh và thông báo lỗi.

## 6. Chưa quyết

- Có cần thêm trang "Xử lý lỗi" riêng, hay gộp vào `claude-code.md`? Đề xuất: trang riêng `docs/guide/cai-dat-va-loi.md`, vì lỗi cài đặt không gắn với Claude Code.
- Kiểm chứng tự động (một test đọc các lệnh trong guide và chạy chúng) có làm trong SP9 không, hay chỉ kiểm bằng tay? Đề xuất: kiểm bằng tay ở đợt đầu.
