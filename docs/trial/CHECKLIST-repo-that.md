# Checklist thử repo thật (gộp SP4b1 → SP4d1)

Một việc đi xuyên các lát: `design` → `breakdown` → `implement` → `verify` → `deploy`, kèm `sync`/`comment` (SP4c2) và quét (SP4d1).
Người gõ mọi lệnh "(chỉ người)"; agent không gõ thay và không tự đánh dấu đạt. Ghi kết quả vào mục "Kết quả thử repo thật"
cuối từng plan (chỗ ghi nằm ở cột "Ghi vào").

| Lát | Ghi vào |
|---|---|
| SP4b1 (design, breakdown) | `docs/plans/SP4b1-design-breakdown.md` |
| SP4b2 (implement) | `docs/plans/SP4b2-implement.md` |
| SP4c1 (verify, đo hiệu năng) | `docs/plans/SP4c1-verify.md` |
| SP4c2 (deploy, sync, comment, import) | `docs/plans/SP4c2-deploy-sync-comment-import.md` |
| SP4d1 (quét) | `docs/plans/SP4d1-scan.md` |

Với mỗi lát ghi: việc đã chọn, mức rủi ro, số lần người phải gõ lệnh, chỗ engine làm sai hay khó hiểu.

## 0. Chuẩn bị (một lần)

> **Cập nhật 2026-12-12 (D-143, SP4d4):** từ bản phát hành `v2.0.0.dev0` trở đi, chuẩn bị theo luồng wrapper, không build `.pyz` bằng tay:
> - Khi Release đã có: `aw/aw.py` (wrapper) tải đúng `aw.pyz` đã ghim; `aw init` commit `aw/aw.py` lên `aw/setup`; dòng `Engine` lấy từ `.pyz` đang chạy, nên **phải chạy `aw init` bằng bản đã phát hành** để sha256 khớp Release. Lời khai cũ (ghi bằng bản build cục bộ) phải làm lại từ đầu.
> - Lệnh chạy engine ở repo đích: `python3 aw/aw.py <lệnh>` thay cho đường dẫn `.pyz` ở dưới.
> - Trước khi có Release, chỉ dựng môi trường (venv, `pip install -e .`) và kiểm `aw --version`; không `aw init` ở clone này.
> - Clone thử hiện tại (2026-12-13): `/home/dangminhphuc/github/aw-trail`, dựng lại từ `v2` (commit `82e43dd`). Clone cũ `aw-trial` và bản nháp `aw-trial2` đã xoá.

- [x] Clone riêng (`aw init` đổi nhánh của bản đang đứng), build, bật venv (giữ bật cả ở terminal của agent):
  ```bash
  git clone --branch v2 https://github.com/dangminhphuc/agent-workflow aw-trial && cd aw-trial
  python3 tools/build.py --out dist/aw.pyz
  python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements-dev.txt && pip install -e .
  AW="python3 -I -S $PWD/dist/aw.pyz"   # luôn dùng đường dẫn này, không gõ `aw` trần (có thể là lệnh khác trong PATH)
  $AW --version
  ```
- [x] `$AW init` → có nhánh `aw/setup` và `aw/repo.md`. Kiểm bản nháp có dòng gợi ý (chú thích) cho `container`, `list` nếu repo có `Dockerfile`/`package.json` (SP4d1 Task 6).
- [x] Điền lời khai từ `docs/trial/SP4b1-repo.md`, giữ dòng `- Engine:` của bản vừa build:
  ```bash
  E=$(grep '^- Engine:' aw/repo.md)
  cp docs/trial/SP4b1-repo.md aw/repo.md && sed -i "s|^- Engine:.*|$E|" aw/repo.md
  ```
- [x] **Quét SP4d1, đã kiểm (2026-12-09):** nháp đã đủ cho lần thử đầu, không cần sửa lời khai. `sast`, `sca` tắt có lý do; `iac`, `container` là `not-applicable` (repo không có Dockerfile hay mã IaC); `Dependency reputation: off` vì repo chỉ dùng thư viện chuẩn trong `src/` (spec 4d1 §5.4 cho phép tắt kèm lý do). Vì vậy không cần `Dependency commands` hay `### Group commands`. `docs/samples/security-scans.md` chỉ là mẫu tham khảo, các lệnh `tools/list-deps.py` và `tools/check-deps.py` trong đó không có trong repo. Muốn thử nhóm quét có công cụ thật hay danh tiếng thì phải tự viết hoặc cài công cụ, và khai trước khi duyệt (INV-014): để sau lần thử này.
- [ ] Nếu thử sync/comment/rollback (SP4c2): repo cần `origin` (kể cả repo trần cục bộ). Lời khai không có mục khai lệnh deploy; không cần khai thêm.
- [x] `$AW declaration check` sạch.
- [x] `$AW approve declaration` (người, gõ `yes`). Đã làm lần thử 2026-12-09: commit `f59c2f0` trên `aw/setup`; duyệt lại sau khi sửa lời khai: commit `38d1040` (2026-12-10). Cần `git config user.name` và `user.email` trong clone trước khi duyệt, nếu không duyệt sẽ dừng.
- [ ] **Giới hạn 600 giây mỗi lệnh khi `declaration check --run` (2026-12-09):** `declaration.TIMEOUT = 600` (`src/aw/declaration.py:45`) áp cho **từng lệnh**. Suite unit đo được 2144 giây (2428 đạt, 0 hỏng, sau khi có `pip install -e .`), nên một lệnh không đủ. Còn `runner.RUN_TIMEOUT = 1800` giây cho lệnh của stage, nên một lệnh 2144 giây cũng sẽ dừng ở `implement`: ghi thành phát hiện của lần thử.
  Cách xử lý đã chọn (người chọn "tách lệnh test thành nhiều dòng"): `docs/trial/SP4b1-repo.md` khai 5 dòng `implement`/`test`, mỗi dòng một file báo cáo `.aw/junit-N.xml`; engine chạy từng dòng và gộp kết quả theo tên test (`evidence.run_tests`). Thời gian đo được mỗi nhóm: deploy 521 giây (một mình, sát giới hạn), verify 395, sync+tasks+exceptions 411, implement+target+design+repro 400, phần còn lại khoảng 413 giây. Sau khi sửa lời khai phải `approve declaration` lại.
  Rủi ro còn lại: nhóm `test_loop_deploy` (521 giây) chỉ còn dư 13%; nếu máy chậm hơn lúc đo sẽ dừng, khi đó tách theo `-k`. Dòng `e2e` ở `verify` (`test_e2e.py`, một file) đã vượt 600 giây ở lần `--run` 2026-12-09; đo riêng: 62 test đạt, 2150 giây. Đã chia thành 5 dòng `verify`/`e2e` bằng `-k` (mỗi dòng một `.aw/e2e-N.xml`; 450, 400, 411, 448, 441 giây; kiểm bằng `--collect-only`: 22+11+9+9+11 = 62, không sót, không trùng). Dòng 1 dùng `not …` nên test e2e mới tự vào đó. `verify` chạy từng dòng `e2e` và chặn riêng (`machine_runs._e2e`).
  Lần đầu `--run` (5 dòng unit + 1 dòng e2e): 5 dòng unit đạt (17/19/35/50/2313 test, 0 hỏng; 556/420/416/466/461 giây), dòng e2e quá giờ.
- [x] `$AW declaration check --run` (người, gõ `yes`) chạy được cả mười lệnh (5 `test` + 5 `e2e`) trong 600 giây mỗi lệnh; tổng khoảng 72 phút, nên chạy trong `tmux`. Chỉ làm sau khi lời khai đã được duyệt lại. **Đạt (2026-12-10):** 2434 test unit và 62 e2e, 0 hỏng; chậm nhất `test_loop_deploy` 571 giây.
- [x] Merge `aw/setup` vào `v2`, push (cần xác nhận của người). **Đã làm (2026-12-10):** merge `49d86d5`, đã push.

## 1. SP4b1 — design, breakdown

- [x] `$AW start <YYYY-MM-DD>-<tên> --target v2`, `cd ../aw-trial.aw/<tên>`; chọn một việc thật cỡ nhỏ–vừa. **Việc `2026-12-10-m5-aw-records`** (bugfix M5, D-115), 2026-12-10.
- [x] Mở agent trong worktree: "chạy `aw next` (đường dẫn `.pyz`), làm đúng gói nhận được, tới khi gói đòi người". Đã qua `plan` → `require` → `design` → `breakdown`, vào `implement` (2026-12-10).
- [x] Người chạy các lệnh gói nêu: `approve requirements|design`, `answer`, `choose` (việc `high`), `confirm`, `approve work-item`. Phát hiện ghi ở mục "Kết quả thử repo thật" của plan SP4b1 (gồm D-128, D-129).
- [ ] Quan sát: `aw status`, `aw show` dễ hiểu? Gói của agent đủ để chạy từ phiên trống (D-004)? Judge `none` → chấm tay phiên mới, dùng `aw save <lượt>.result.json`.
- [ ] Thử một lần `reject` hay `reopen design --because <mã> <lý do>` để xem làm lại có sạch không. (chưa thử: `redo`/`reopen` trống trong state.json)
- [x] Dừng đúng chỗ: `next` báo `implement` khi xong `breakdown`. (state.json: TSK-1, TSK-2 `done`, đang ở `implement`)

## 2. SP4b2 — implement

- [ ] Agent chạy tiếp: `aw task start` → viết mã → `aw task done` (chạy cách chứng minh) cho từng task.
- [ ] Task cần kiểm tay: `aw task record TSK-n` (người).
- [ ] `approve touched` nếu đụng vùng nhạy cảm; `aw read-sensitive` (người) khi gói đòi.
- [ ] Cố ý thử một chặn thật (test đỏ, thiếu cách chứng minh) → engine chặn đúng và nói rõ vì sao?
- [ ] Thử `aw exception add` (agent) rồi `aw confirm EXC-n` (người) cho một mục đang chặn.
- [ ] Bugfix (nếu có việc loại này): `aw repro` khai test tái hiện.
- [ ] Lệnh test không vượt giới hạn thời gian (lần trước 1070 giây; bỏ `test_e2e.py`, `test_console.py`).
- [ ] Dừng khi `next` nói `verify`.

## 3. SP4c1 — verify, đo hiệu năng

- [ ] Đi tiếp việc của SP4b2 tới `verify`. Agent làm tới khi `next` chờ người.
- [ ] Báo cáo rà soát (`review-report`): `approve review-report` (người); thử `reject`.
- [ ] Đo hiệu năng (nếu khai lệnh đo): kết quả vào bằng chứng, không lộ secret (INV-015).
- [ ] `aw accept` (người yêu cầu) khi gói đòi.
- [ ] Ghi: stage nào chờ người mà không báo rõ; finding tiếng Việt có dễ đọc.

## 4. SP4c2 — deploy, sync, comment, import (cần `origin`)

- [ ] Cổng deploy: người `aw set head Release "no: <lý do>"` rồi `aw confirm rollback` (spec 4c2 §5.2.1 bước 3); chạy tới khi việc xong.
- [ ] **Merge thật**: một lần (fast-forward hay squash); kiểm việc đóng và `aw-records` có trên `origin`.
- [ ] `aw sync`: cho nhánh đích đi tiếp một commit rồi `sync` → không xung đột. Tạo một xung đột có khai → `aw sync --continue`; xung đột không khai bị từ chối; thử `aw sync --abort`.
- [ ] `aw comment <file>`: góp ý thường; góp ý có secret giả → bị từ chối; góp ý `fix code` mở lại `verify`; góp ý sau `confirm rollback` bị chặn.
- [ ] `aw import requirements` hợp lệ; `aw import review-report` bị từ chối; `aw start <tên> --target v2 --from <nhánh>` nhận việc dở.
- [ ] Windows: CI bỏ qua theo D-139/D-140 (2026-12-10, đã bỏ `windows-latest` khỏi matrix); lỗi nhỏ M5 (D-115) đang sửa ở việc thử `2026-12-10-m5-aw-records`, ghi nếu còn gặp.

## 5. SP4d1 — quét

Lần thử đầu với nháp hiện tại chỉ kiểm được: nhóm tắt ghi "đã tắt" và không chặn; `iac`, `container` ghi `not-applicable` (repo không có Dockerfile hay file IaC; đã kiểm). Các mục dưới cần công cụ thật hay danh tiếng bật, nên để lần thử sau (tuỳ chọn):

- [ ] Ở `implement`: một phát hiện mới mức `high` bị chặn rồi gỡ bằng sửa (cần nhóm `sast` có công cụ thật).
- [ ] Phát hiện cũ có ở nhánh đích không bị tính là mới.
- [ ] Công cụ hỏng (đổi tên lệnh) → chặn `group:<nhóm>`, không rơi thành "sạch".
- [ ] Danh tiếng (chỉ khi bật `Dependency reputation`): chặn đúng điều (`exists`, `age` < 14 ngày, `fresh` < 7 ngày, `pinned`, `malicious`); gỡ bằng `aw exception add` + `aw confirm` (khoá theo mục `dep:...`).
- [ ] `aw deplist <out>` ở repo Python in `aw-deps/1` đúng.
- [ ] Không file quét hay secret nào lọt vào cây mã hay `state.json` (INV-015).

## 6. Sau khi xong

- [ ] Điền năm mục "Kết quả thử repo thật".
- [ ] Sửa `PROGRESS.md` (**Bước tiếp theo**, bảng SP4); lỗi tìm thấy ghi thành `D-NNN` mới (không sửa mục cũ).
- [ ] Commit rồi push `v2`; sau đó mở brainstorm SP4d2.
