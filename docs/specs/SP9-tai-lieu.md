# SP9 — Tài liệu người dùng

Trạng thái: **đã duyệt** (D-187, D-188). Mục 1–4 duyệt ở D-187; mục 6 quyết ở D-188. Nền: D-186 (tài liệu `docs/guide/` xếp sau việc engine), `docs/guide/claude-code.md`, SP6a–SP6b, D-141 (wrapper, SP4d4).

## 1. Mục tiêu và vì sao

Người dùng cuối cài được `aw` vào repo của họ, chạy trọn một việc, và biết xử lý các lỗi thường gặp mà không phải hỏi người duy trì engine.

Không mục tiêu: mô tả quy trình phát hành, CI, hay các quyết định nội bộ (những thứ đó ở `docs/decisions.md` và `PROGRESS.md`).

## 2. Phạm vi (đề xuất 1a, cắt lát)

Đợt đầu:
- **Cài đặt:** yêu cầu (Python ≥ 3.9 theo `pyproject.toml`; git; hiện chỉ Linux được kiểm trong CI; Windows chưa hỗ trợ), `aw init`, `python3 aw/aw.py --version`. Phần này dẫn tới mục 1 của `claude-code.md` thay vì chép lại.
- **Bảng lỗi thường gặp:** lệch sha256 (wrapper dừng, không chạy), thiếu mạng khi chưa có bản đệm, `Engine` là `TODO`, lời khai chưa duyệt ở nhánh đích. Mỗi lỗi ghi thông báo thật mà người dùng sẽ thấy, và việc cần làm.
- **Dự phòng:** tải `aw.pyz` và `aw.pyz.sha256` tay từ Release, chỉ khi không dùng được `aw/aw.py`.

Đợt sau (không làm trong SP9 đợt đầu): ví dụ trọn luồng đầy đủ — mở rộng `claude-code.md` mục "Vòng làm việc" thay vì tạo file mới; gộp D-172 #6–7 và D-163 #4 khi các điểm đó đã chốt.

Đợt hai (2026-12-21; người uỷ quyền agent tự chọn theo khuyến nghị và tự gộp vào `v2` khi CI xanh — D-193, kết quả ở D-194):
- **Trang `sau-khi-merge.md`**: từ cổng `verify` tới `done` — `deploy`, quyết phát hành và merge, kết quả phát hành, `operate`, khi nào cần `aw sync` và khi nào không, engine nào đang chạy. Trang riêng (không gộp vào `claude-code.md` như câu "đợt sau" ở trên) vì nội dung áp cho mọi agent, không riêng Claude Code; "ví dụ trọn luồng" của câu đó vẫn để sau.
- FIND-19 (`signals.md` còn nói `prometheus.py` chưa thử trên Prometheus thật), FIND-20 (`claude-code.md` còn bảo mọi việc đã start phải start lại hay `aw sync` khi đổi `Engine`).
- D-172 #6, #7 và D-163 #4 vào `claude-code.md`, mục "Những chỗ dễ dính lần đầu".
- Kiểm trang mới như trang cài đặt (mục 5): `tests/engine/test_guide_after_merge.py` đưa loop tới các điểm e2e không tới (phát hành hỏng, hết khoảng, cổng lời khai); `tests/engine/test_e2e.py::test_e2e_deploy_10_the_after_merge_page_quotes_the_engine` chạy cùng trang trên `.pyz`. Cụm từ engine in nằm ở `tests/engine/after_merge_data.py`.
- Còn mở: ví dụ trọn luồng sau khi duyệt lời khai chưa chạy lại từ đầu đến cuối (cần người `approve declaration` trên repo thử, D-192).

## 3. Cách cài — đã duyệt

Cách cài chính là `aw init` ghi `aw/aw.py` vào repo đích; người dùng chạy `python3 aw/aw.py <lệnh>`. Wrapper đọc `Engine: <phiên bản> sha256:<hex>` trong `aw/repo.md`, tải đúng `aw.pyz` của thẻ đó, kiểm sha256, rồi chạy. Không hướng dẫn `pip install` cho người dùng repo; chạy từ mã nguồn chỉ nói ở phần người đóng góp (nếu có).

## 4. Đối tượng (đề xuất 2a)

Dev dùng `aw` trong repo của họ, đọc trực tiếp các lệnh CLI. Trang người dùng không dẫn số quyết định (D-xxx) và không mô tả CI.

## 5. Cách làm việc (đề xuất 4a, spec ngắn)

- Mỗi trang có các lệnh và thông báo lỗi được chạy lại trên `.pyz` đã build (cùng cách với `tests/engine/e2e_driver.py`) trước khi merge, để tài liệu không lệch khỏi hành vi.
- Trang viết bằng tiếng Việt, đặt trong `docs/guide/`.
- Phiên bản đang ghi trong trang: `v2.0.0.dev9` (bump `574eae1`). Khi phát hành bản mới, rà lại các lệnh và thông báo lỗi. Trang `sau-khi-merge.md` không ghi số phiên bản: nó được so với engine bằng test, nên không phải đổi khi bump.

## 6. Đã quyết (D-188)

- Trang xử lý lỗi riêng: `docs/guide/cai-dat-va-loi.md`.
- Test tự động đọc và chạy các lệnh trong `docs/guide/` trên `.pyz` đã build. Chi tiết để plan quyết.
