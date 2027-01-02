# SP27 — Tự bump version và phát hành sau khi merge vào `main`

Trạng thái: **người đã duyệt (2027-01-02, D-269).** Viết lại theo yêu cầu mới của người (D-268). Bản nháp trước (version do PR tự ghi) không còn dùng. Nền: D-266, SP4d4 §3, SP6a §4.7. Làm sau khi PR #139 đã merge và `v2.0.0.dev16` đã phát hành.

## 1. Mục tiêu

Một PR được merge vào `main` thì repo tự tính version kế, chạy CI, commit version mới vào `main`, tạo tag và GitHub Release. Người không sửa version, không gắn tag, không bấm tạo Release.

Hỏng nếu: phát hành code chưa qua CI; một tag không có Release mà chạy lại không gỡ được; việc `aw` ở repo này bị chặn sau mỗi lần merge.

## 2. Cách làm đã chọn

| | Cách | Mất gì | |
|---|---|---|---|
| A | Bot commit version vào `main`, rồi tag và Release | `main` có thêm commit của bot | **người chọn** |
| B | Gắn version lúc dựng, không commit | version trong repo đứng yên; phải đổi cách engine đọc version | không |
| C | Bot mở PR bump | người phải merge thêm một lần | không |

## 3. Version

- Dạng `YYYY.MM.N`, tag và tên Release thêm `v`: `2027.01.1` có tag `v2027.01.1`.
- `YYYY.MM` là năm, tháng lúc lần chạy bắt đầu, theo giờ Việt Nam (UTC+7).
- `N` là số lớn nhất trong các tag `vYYYY.MM.*` của tháng đó cộng một; tháng chưa có tag thì là `1`. Version mà mã đang ghi cũng tính là đã dùng, để bump luôn đổi được file. Tag `v2.0.0.dev*` và tag v1 (không có `v`) không tính.
- PR không sửa version. Bot là nơi duy nhất sửa.

## 4. Luồng

```text
merge PR #150 (M) ──► plan: v2027.01.4 ──► CI trên M + bump ──► release
                                                                 ├ commit bump (cha là M)
                                                                 ├ đẩy main + tag, cùng lúc
                                                                 └ tạo Release, đính aw.pyz
```

1. **`release.yml`** chạy khi đẩy lên `main` và, như cũ, khi đẩy tag `v*`. `ci.yml` bỏ `main` khỏi sự kiện `push`, vì `release.yml` gọi nó; không thì CI chạy hai lần.
2. **Job `plan`** quyết có phát hành không. Có, khi từ tag `v*` gần nhất tới commit này (đi theo cha thứ nhất) có ít nhất một commit là kết quả merge của một PR vào `main`, hỏi qua API của GitHub. Không hỏi được thì job đỏ, không đoán là “không có”.
3. **Job `ci`** gọi `ci.yml` với version vừa tính. `ci.yml` chạy `tools/bump.py <version>` ngay sau checkout rồi mới test, nên thứ được test là đúng thứ sẽ phát hành. Không phát hành thì CI vẫn chạy, không bump.
4. **Job `release`** chỉ chạy khi CI xanh: bump lại y như vậy, dựng hai lần so sha256, chạy `aw.pyz --version`, commit, gắn tag, rồi `git push --atomic` cả `main` và tag. Sau đó mới tạo Release, đính `aw.pyz` và `aw.pyz.sha256`.
5. Commit do `GITHUB_TOKEN` đẩy không kích hoạt workflow nào, nên không có vòng lặp. Tác giả là `github-actions[bot]`. Chỉ job `release` có quyền ghi.

Release dạng ngày là bản thường, không phải pre-release: nó thành “Latest”, thay bản v1 `2026.10.36`. Ở repo này pre-release nghĩa là đã hoàn tác.

## 5. Các ca

| Ca | Kết quả |
|---|---|
| PR chỉ sửa tài liệu | Vẫn ra bản mới, đúng yêu cầu “merge là phát hành” |
| Người đẩy thẳng vào `main` (ví dụ dấu duyệt lời khai) | CI chạy. Không phát hành, trừ khi còn PR đã merge mà chưa phát hành |
| CI đỏ | Không commit, không tag, không Release. Lần đẩy sau mà CI xanh thì phát hành gom cả |
| `main` có commit mới khi CI đang chạy (khoảng 28 phút) | Lần chạy cũ bị từ chối đẩy, kết thúc với lời báo và không để lại gì. Lần chạy của commit mới phát hành gom cả hai |
| Đẩy bị từ chối vì lý do khác | Job đỏ |
| Đẩy đã được nhận nhưng mất phản hồi | Thấy tag trên `origin` đúng là commit vừa tạo thì coi là đã đẩy, tạo Release |
| Có bản nháp Release do lần chạy trước để lại | Đính lại file rồi publish |
| Đã đẩy tag nhưng tạo Release hỏng | Chạy lại: thấy tag ở commit có cha là commit này thì dùng lại tag đó, chỉ tạo Release. Không tạo version mới |
| Người tự gắn tag | Như hiện nay: tag phải khớp version trong mã. Tag không khớp thì không tính là đã phát hành, và số của nó không dùng lại |

**Bot phải đẩy thẳng được vào `main`.** Ruleset đòi check bắt buộc ở `main` (ví dụ `aw-gate`) sẽ chặn commit của bot, vì commit đó chưa có check nào. Muốn bật thì phải cho bot đi qua (bypass), hoặc cho luồng này một token khác; chưa thử.

Merge dồn dập hơn một lượt CI thì bản mới chỉ ra khi `main` yên đủ lâu. Chấp nhận.

## 6. `tools/bump.py`

Thay version cũ bằng version mới ở đúng năm file: `src/aw/__init__.py`, `pyproject.toml`, `tests/engine/test_guide.py`, `README.md`, `docs/guide/cai-dat-va-loi.md`. File nào không có version cũ thì dừng và nêu tên file, không ghi file nào. Cùng đầu vào thì cùng kết quả.

Năm file này chỉ được nhắc version hiện hành; muốn nói về bản cũ thì viết ở trang khác. Câu “Bản dev … Chưa có bản ổn định” ở `README.md` viết lại cho hợp với version dạng ngày.

## 7. Dòng ghim `Engine` ở `aw/repo.md`

- **Bot không sửa dòng này** (người chọn). Đã thử: đổi dòng ghim thì phần `head` của lời khai mất dấu duyệt, và chỉ người duyệt lại được.
- Người nâng ghim khi muốn dùng bản mới, bằng một PR riêng, lấy sha từ `aw.pyz.sha256` của Release, rồi duyệt lời khai. Việc đang dở theo bản ghim của nó.
- Hệ quả: `src/` trên `main` mang version khác dòng ghim, nên chạy `python -m aw` từ mã nguồn trên chính repo này thì engine từ chối lời khai. Ở repo này, người và agent dùng bản đã ghim. Đã thử: `.pyz` của bản ghim đọc lời khai bình thường trên cây đã bump.
- `aw-gate.yml` nay chạy engine từ mã nguồn của nhánh đích, nên phải đổi sang chạy bản đã ghim. Dùng lại wrapper `src/aw/assets/aw_wrapper.py` của nhánh đích: nó đọc dòng ghim, tải và so sha256. Vẫn không chạy mã nào của PR.

## 8. Công cụ bị ảnh hưởng

- `tools/release_status.py`: tag của bot chứa commit merge nên `success` chạy như cũ. Thêm: chưa có tag nào chứa commit mà lần chạy `release.yml` của đúng commit đó hỏng thì báo `failed`; hiện nay luôn báo `pending`.
- `tools/release_signals.py`: lấy mốc từ Release đã publish gần nhất, vì nay có lần chạy `release.yml` đạt mà không phát hành.
- `tools/plugin.py`: semver không cho số `0` ở đầu, nên `2027.01.1` phải thành `2027.1.1`.
- Tài liệu: checklist ở SP4d4 §3, `CLAUDE.md`, `docs/viec-can-nguoi.md`, và chỗ nào hướng dẫn duyệt lời khai bằng mã nguồn.

## 9. Kiểm chứng

- Test đơn vị: tính version (tháng mới, `N` qua 9, tag lạ, giao năm theo UTC+7); quyết có phát hành không (merge, đẩy thẳng, PR cũ còn nợ, API lỗi); `bump.py` (đủ file, thiếu version cũ, chạy lại).
- Test với repo git tạm: đẩy thành công; `main` đi tiếp thì không để lại tag; chạy lại sau khi tạo Release hỏng.
- Cả bộ test trên cây đã bump mà không đổi dòng ghim.
- **Không thử được trước khi merge:** quyền đẩy thật của bot và việc gọi API trong Actions. PR của SP27 merge xong thì tự ra bản đầu tiên; đó là lần thử thật. Hỏng thì `main` còn nguyên và vẫn gắn tag tay được.

## 10. Ngoài phạm vi

PyPI, chữ ký, provenance; changelog tự sinh; đổi tên hay xoá tag cũ; tự nâng dòng ghim.
