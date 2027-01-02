# aw

`aw` là engine chạy quy trình phát triển phần mềm có kiểm soát trong repo của bạn, cho agent và người cùng làm.
Mỗi việc đi qua các stage (`plan`, `require`, `design`, `breakdown`, `implement`, `verify`, `deploy`, `operate`).
Mọi kết quả là file trong repo, mọi quyết định của người được ghi lại và có dấu duyệt.

## Trạng thái

**Bản mới nhất: `2.0.0.dev16`.** Mỗi PR merge vào `main` tự ra một bản, đánh số `YYYY.MM.N` (năm, tháng, thứ tự trong tháng).

- CI kiểm trên Linux với Python 3.x mới nhất. Python cũ hơn và macOS chưa được kiểm.
- Windows chưa được hỗ trợ.

## Bắt đầu

Tải engine và chạy `init` một lần ở terminal; sau đó bạn chỉ gõ lệnh gạch chéo trong phiên Claude Code:

| Gõ | Ở đâu | Để |
|---|---|---|
| `/aw-setup` | checkout chính | agent điền lời khai của repo, bạn đọc và duyệt |
| `/aw <lời>` | checkout chính, hay worktree của việc | giao việc (ở checkout chính: mở một việc mới, làm luôn ở phiên đó), trả lời, đổi ý giữa chừng; `/aw dừng`, `/aw huỷ việc` |
| `/aw` | cả hai | xem đang ở đâu, tới lượt ai, gói nào chờ bạn |
| `/aw-approve [mã]`, `/aw-reject <lý do>` | cả hai | duyệt; trả lại |

- Cài đặt, xử lý lỗi thường gặp: [`docs/guide/cai-dat-va-loi.md`](docs/guide/cai-dat-va-loi.md)
- Khi `aw` kẹt hay hỏng: [`docs/guide/khi-engine-hong.md`](docs/guide/khi-engine-hong.md)
- Một việc đi trọn luồng trong phiên Claude Code: [`docs/guide/claude-code.md`](docs/guide/claude-code.md)
- Dùng với agent khác Claude Code: [`docs/guide/agent-khac.md`](docs/guide/agent-khac.md)
- Đo test bằng đột biến: [`docs/guide/dot-bien.md`](docs/guide/dot-bien.md)
- Nhìn lại nhiều việc: bạn hay quyết thế nào, hệ thống đang phải đúng điều gì: [`docs/guide/qua-nhieu-viec.md`](docs/guide/qua-nhieu-viec.md)
- Cổng merge trên pull request: [`docs/guide/cong-pr.md`](docs/guide/cong-pr.md)
- Sau khi merge, khi nào cần `aw sync`: [`docs/guide/sau-khi-merge.md`](docs/guide/sau-khi-merge.md)
- Tín hiệu giám sát và `operate`: [`docs/guide/signals.md`](docs/guide/signals.md)

## Phát triển

```
pip install -r requirements-dev.txt -e .
pytest --ignore=tests/engine/test_e2e.py     # bộ unit
mypy                                          # strict
python -m aw_compiler check --root interface  # interface/ và bản sinh ra
python tools/build.py --out dist/aw.pyz       # dựng engine
```

Tiến độ nằm ở [`PROGRESS.md`](PROGRESS.md); quyết định ở [`docs/decisions.md`](docs/decisions.md);
spec và plan của từng dự án con ở `docs/specs/` và `docs/plans/`.

## Giấy phép

MIT. Xem [`LICENSE`](LICENSE).
