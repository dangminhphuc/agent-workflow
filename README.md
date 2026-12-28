# aw

`aw` là engine chạy quy trình phát triển phần mềm có kiểm soát trong repo của bạn, cho agent và người cùng làm.
Mỗi việc đi qua các stage (`plan`, `require`, `design`, `breakdown`, `implement`, `verify`, `deploy`, `operate`).
Mọi kết quả là file trong repo, mọi quyết định của người được ghi lại và có dấu duyệt.

## Trạng thái

**Bản dev `2.0.0.dev11`.** Chưa có bản ổn định `2.0.0`.

- CI kiểm trên Linux với Python 3.x mới nhất. Python cũ hơn và macOS chưa được kiểm.
- Windows chưa được hỗ trợ.

## Bắt đầu

- Cài đặt, xử lý lỗi thường gặp: [`docs/guide/cai-dat-va-loi.md`](docs/guide/cai-dat-va-loi.md)
- Một việc đi trọn luồng trong phiên Claude Code: [`docs/guide/claude-code.md`](docs/guide/claude-code.md)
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
