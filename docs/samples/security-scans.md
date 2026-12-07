# Mẫu khai quét bảo mật

Engine không chứa công cụ quét nào (SP4d1). Mỗi nhóm chạy một **lệnh do repo khai** và đọc báo cáo SARIF. Dưới đây là dòng mẫu cho vài công cụ thường gặp để sao chép vào `## Security scans` của `aw/repo.md`. Đây là văn bản tham khảo, không phải mã của engine: sửa theo công cụ và phiên bản bạn dùng, rồi `aw declaration check`.

Mọi lệnh phải ghi báo cáo ra file đã khai ở `Report` (không in ra màn hình) và thoát với mã 0 hoặc 1 (1 khi có phát hiện).

## Nhóm quét (`### Group commands`)

| Group | Command | Report |
|---|---|---|
| sast | `semgrep scan --config auto --sarif --output out-sast.sarif --quiet` | `out-sast.sarif` |
| sca | `osv-scanner scan source --format sarif --output out-sca.sarif .` | `out-sca.sarif` |
| iac | `checkov -d . --output sarif --output-file-path out-iac` | `out-iac/results_sarif.sarif` |
| container | `trivy config --format sarif --output out-container.sarif .` | `out-container.sarif` |

## Phụ thuộc (`### Dependency commands`)

Hợp đồng ở `docs/specs/SP4d1-scan.md` §5.4 và §5.5.

- `list` ghi JSON `aw-deps/1` của cây hiện tại: `{"format": "aw-deps/1", "dependencies": [{"ecosystem", "name", "version", "direct", "pinned"}]}`. Dự án Python có sẵn `aw deplist <file>` (chỉ đọc file khai, `pinned` luôn false); ngôn ngữ khác viết một đoạn script nhỏ đọc file khai và file khoá của mình.
- `check` nhận đường dẫn một file JSON (`aw-reputation-request/1`, danh sách `packages`) làm đối số **cuối**, nên lệnh kết thúc bằng ` *`; ghi JSON `aw-reputation/1` với mỗi gói: `exists`, `package_first_published`, `version_published` (`YYYY-MM-DD`), `malicious`. Lệnh tự hỏi kho phân phối gói và nguồn dữ liệu độc hại; engine không gọi mạng.

| Role | Command | Report |
|---|---|---|
| list | `python3 tools/list-deps.py list.json` | `list.json` |
| check | `python3 tools/check-deps.py *` | `check-out.json` |
