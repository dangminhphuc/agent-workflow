# SP27: bot tự bump version và phát hành sau khi merge vào `main`

**Mục tiêu:** merge một PR vào `main` thì repo tự ra bản `vYYYY.MM.N`, người không sửa version, không gắn tag.
**Spec:** `docs/specs/SP27-auto-release-main.md` (đã duyệt).
**Cách làm:** ba script Python có test giữ phần quyết định (bump, tính version, đẩy); workflow chỉ gọi chúng.

## Ràng buộc chung
- Python ≥ 3.9, chỉ thư viện chuẩn, mypy strict; lời báo tiếng Việt, mã tiếng Anh. Script nhận `run` để test thay `git`/`gh`.
- Bot không sửa `aw/repo.md`. Chỉ job `release` có `contents: write`.
- Mỗi task: viết test đỏ, viết mã, test xanh, commit. Không đổi `interface/` hay hành vi engine.

## Trước khi viết mã
- [ ] **Bạn:** merge PR #139 và tạo Release `v2.0.0.dev16`. Task 1 tới 4 làm trước được; PR của SP27 chỉ mở sau bước này.
- [ ] Ghi D-269 (spec đã duyệt), chép plan vào `docs/plans/SP27-auto-release-main.md`, sửa `PROGRESS.md`.
- [ ] Bộ unit trên bản clone đã bump đang có test đỏ và lỗi, chưa rõ nguyên nhân. Chạy lại đúng các test đó trên cây chưa bump. Chỉ đỏ khi bump thì dừng, báo bạn và sửa plan.

## Task 1: `tools/bump.py`
- File: tạo `tools/bump.py`, `tests/engine/test_bump.py`; sửa câu “Bản dev … Chưa có bản ổn định” ở `README.md`.
- Hàm: `bump(root: Path, new: str) -> List[str]`, trả tên năm file đã đổi; version cũ đọc từ `src/aw/__init__.py`.
- Test: đủ năm file đổi, không còn version cũ; một file thiếu version cũ thì lỗi nêu tên file và không file nào bị ghi; version mới sai dạng `YYYY.MM.N` thì từ chối; `aw/repo.md` giữ nguyên từng byte.

## Task 2: `tools/release_plan.py`
- File: tạo script và `tests/engine/test_release_plan.py`. In `version=…` (rỗng là không phát hành) và `resume=true|false` cho `$GITHUB_OUTPUT`.
- `next_version(tags: Sequence[str], now: datetime) -> str`: `v2027.01.9` → `2027.01.10`; tháng chưa có tag → `.1`; bỏ qua `v2.0.0.dev16` và `2026.10.36`; 31/12 lúc 17:30 UTC → tháng 01 năm sau.
- `owed(run: Run, sha: str) -> bool`: đi theo cha thứ nhất từ tag `v*` gần nhất tới `sha`; đúng khi có PR đã merge vào `main` với `merge_commit_sha` là commit đó.
- `resume(run: Run, sha: str) -> Optional[str]`: tag mà commit của nó có cha là `sha`.
- Test: merge thì có; đẩy thẳng thì không; đẩy thẳng sau một PR còn nợ thì có; API lỗi thì mã 1, không in version.

## Task 3: `tools/release_publish.py`
- File: tạo script và `tests/engine/test_release_publish.py`, dùng repo git tạm có remote thật trên đĩa.
- `publish(run: Run, version: str, sha: str) -> str`: trả `pushed`, `overtaken` hoặc `resumed`; commit năm file, gắn tag, `git push --atomic` cả `main` và tag.
- Test: đẩy xong thì cha của commit bump là `sha`; `main` đi tiếp → `overtaken`, remote không có tag; bị từ chối khi `main` đứng yên → lỗi; tag đã có ở con của `sha` → `resumed`, không đẩy gì.

## Task 4: script theo dõi và plugin
- `tools/release_status.py`: chưa có tag mà lần chạy `release.yml` của đúng commit hỏng → `failed`; đang chạy hoặc đạt → `pending`.
- `tools/release_signals.py`: mốc là `publishedAt` mới nhất của Release đã publish, không phải lần chạy đạt gần nhất.
- `tools/plugin.py`: `semver("2027.01.1")` → `2027.1.1`; `2.0.0.dev12` vẫn → `2.0.0-dev12`.
- Test: sửa `test_release_scripts.py`, `test_notify.py`; thêm ca lần chạy đạt mà không phát hành không dời mốc.

## Task 5: workflow
- `ci.yml`: bỏ `main` khỏi `push`; `workflow_call` nhận `version`, có thì chạy `tools/bump.py` ngay sau checkout.
- `release.yml`: thêm `push` lên `main`; `plan` → `ci` → `release`. Kết quả `overtaken` thì in lời báo và không tạo Release. Đường tag tay giữ nguyên.
- `aw-gate.yml`: bỏ `PYTHONPATH`, chép wrapper của nhánh đích vào `base/aw/aw.py` rồi chạy như file mẫu; sửa test tương ứng ở `test_gate.py`.
- Test đọc YAML: `main` không chạy CI hai lần, chỉ `release` có quyền ghi, `release` cần `ci`. Chạy `actionlint` nếu có.

## Task 6: tài liệu và kiểm cuối
- Sửa SP4d4 §3, `CLAUDE.md`, `docs/viec-can-nguoi.md` (duyệt lời khai bằng `.pyz` đã ghim, không bằng mã nguồn), `PROGRESS.md`.
- Diễn tập trên bản clone: plan → bump → build hai lần → publish vào remote giả; chạy test trên cây đã bump với dòng ghim cũ.
- mypy, test của các file đã đổi chạy tại chỗ; cả bộ unit và e2e để CI của PR chạy.
- **Bạn:** xem và merge PR SP27. Merge xong bản đầu tiên tự ra (khoảng 30 phút); agent kiểm tag, commit, sha và Release.

## Chỗ dễ hỏng, đã có test giữ
- API của GitHub chưa kịp gắn commit với PR ngay sau merge: hỏi lại 3 lần, cách 10 giây, rồi mới kết luận (Task 2).
- Chạy lại toàn bộ workflow sau khi tag đã đẩy: dùng lại tag, không ra bản thứ hai (Task 2, 3).
- PR merge kiểu squash hoặc rebase vẫn được nhận ra (Task 2).
- Người gắn tag trùng version khi CI đang chạy: job đỏ, không ghi đè tag (Task 3).
- PR lỡ sửa version trong mã: bump vẫn thay đúng nếu năm file khớp nhau, lệch thì dừng (Task 1).

## Cách thực hiện
Khuyên làm lần lượt trong phiên này rồi cho một lượt rà độc lập ở cuối: các task nhỏ và dùng chung vài hàm. Muốn mỗi task có agent riêng thì nói khi duyệt.
