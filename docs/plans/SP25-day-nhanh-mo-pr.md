# SP25 — Đẩy nhánh và mở PR sau khi duyệt gói `deploy`: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Người gõ `/aw-approve <mã>` cho gói `deploy` là nhánh của việc lên `origin`, PR đã mở, màn hình có link.

**Architecture:** `aw.publish` làm bốn việc cơ học (xem ai đẩy được, quét commit cũ, đẩy, gọi lệnh đã khai) và giữ kết quả ở `.aw/publish/`; nó không biết `loop`, nên `loop` gọi nó để in. `commands.send` là chỗ duy nhất nối “việc đang chờ merge” với `publish`, và chỉ lệnh của người gọi tới.
GitHub chỉ có trong `aw/adapters/github.py`.

**Tech Stack:** Python ≥ 3.9, chỉ thư viện chuẩn, git, pytest, mypy `--strict`. `gh` chỉ là chương trình ngoài mà adapter gọi.

**Spec:** `docs/specs/SP25-day-nhanh-mo-pr.md` (người duyệt 2026-12-30, D-246). Trạng thái: **người duyệt 2026-12-30 (D-248).**

## Global Constraints

- Mã **không vào `v2`** trước khi thẻ `v2.0.0.dev14` có trên `origin`. Trước đó chỉ ở nhánh làm việc.
- `interface/` không đổi một chữ nào. Thấy phải đổi thì dừng, hỏi người.
- Repo không có mục `## Pull request`, hay ghi `none`: mọi màn hình, mọi lệnh git giống hệt trước lát này.
- Không bao giờ `--force`, `--force-with-lease`, `+ref`. Không chạy hook nào của repo.
- `aw next`, `aw show`, hook `Stop` không đẩy, không mở gì.
- Đẩy hay mở PR hỏng không bao giờ biến một lần duyệt thành “CHƯA ghi”: `commands.send` không ném ngoại lệ, chỉ trả lời.
- Hạn chờ: fetch 120 giây, đẩy 120 giây, mở PR 60 giây. JSON trả về tối đa 64 KiB. Lời PR tối đa 20.000 ký tự, tiêu đề 200.
- Chữ in ra tiếng Việt; mã, tên, docstring tiếng Anh. Chữ `github`, `gh` chỉ có ở `aw/adapters/github.py`, `aw/init.py`, `aw/cli.py`.
- URL có tên hay mật khẩu (`https://me:tok@host/…`) không bao giờ in ra hay lưu (INV-015).

## Review Focus

1. Người đã merge, GitHub tự xoá nhánh, rồi gõ `/aw tiếp`: không đẩy lại nhánh, không mở PR thứ hai. Task 5.
2. Ai đó bấm “Update branch” trên web: `origin` có commit máy này chưa có, engine nói rõ và dừng. Task 2.
3. Bị ngắt (Esc, hết giờ hook) giữa lúc đã đẩy và chưa mở PR: `/aw tiếp` chỉ mở PR, không báo lỗi lạ. Task 2, 5.
4. Người đã tự mở PR bằng tay trước đó: dùng PR đó, không sửa lời của họ. Task 4.
5. Sau khi mở PR, gói agent in lại phải khớp từng chữ với gói hook `Stop` tính: không có giờ giấc hay thứ đổi giữa hai lần in. Task 5.

## File Structure

| File | Việc |
|---|---|
| `src/aw/formats/declaration.py`, `src/aw/declaration.py` | mục `Pull request` |
| `src/aw/git.py` | URL đẩy, đầu nhánh trên `origin`, có hook `pre-push` không, blob mới theo commit |
| `src/aw/publish.py` (mới) | ai đẩy, secret ở commit cũ, đẩy, gọi lệnh mở PR, kết quả đã giữ, chữ in ra |
| `src/aw/prtext.py` (mới) | tiêu đề và lời PR từ hồ sơ của việc |
| `src/aw/adapters/github.py` (mới) | `aw forge github`: tìm, tạo, cập nhật PR qua `gh api` |
| `src/aw/loop.py`, `src/aw/pending.py`, `src/aw/person.py`, `src/aw/commands.py`, `src/aw/cli.py` | chữ ở bước chờ merge; dòng trong gói; chạy sau khi duyệt, khi `/aw tiếp`; `aw publish` |
| `src/aw/guard.py`, `src/aw/adapters/claude.py`, `src/aw/init.py` | cấm agent gọi; `aw init` tự khai |
| `tests/engine/test_publish.py`, `test_prtext.py`, `test_forge_github.py` (mới); `test_git.py`, `test_declaration.py`, `test_init.py`, `test_guard_shell.py`, `test_person.py`, `test_loop_deploy.py`, `test_e2e.py` | kiểm chứng |

---

### Task 1: Lời khai có `## Pull request`; git trả lời bốn câu

**Files:** Modify `src/aw/formats/declaration.py`, `src/aw/declaration.py`, `src/aw/git.py`; Test `test_declaration.py`, `test_git.py`.

**Interfaces (Produces):**
- `fmt.PULL_REQUEST = ("Open",)`; mục `Pull request` đứng ngay sau `Agent commands` trong `SECTIONS`, thuộc `OPTIONAL_SECTIONS`. `Declaration.pull_request() -> Optional[str]` (thiếu mục, `none`, hay `- Open: none` → `None`).
- `Git.push_url() -> Optional[str]`: `git remote get-url --push origin`, `None` khi không có `origin`.
- `Git.remote_head(branch: str, timeout: int = FETCH_TIMEOUT) -> Tuple[Optional[str], Optional[str]]`: (commit, lỗi) từ `ls-remote origin refs/heads/<branch>`; nhánh chưa có → `(None, None)`.
- `Git.has_pre_push() -> bool`: `core.hooksPath` ở scope khác `command` (`git config --show-scope --get-all`; engine tự đè giá trị này bằng `-c`), không có thì `<thư mục git chung>/hooks`; có file `pre-push` chạy được; hoặc `hook.<tên>.event = pre-push`. Không đọc được cấu hình (kể cả git cũ hơn 2.26, chưa có `--show-scope`) → `True`, phía an toàn.
- `Git.new_blobs(commit: str) -> List[Tuple[str, str, str]]`: (commit, đường dẫn, blob) mà các commit chưa có ở ref nào của `origin` thêm vào hay sửa. Lấy từ `git log -c --raw --no-abbrev --no-renames -z <commit> --not --remotes=origin`: `-c` để thấy cả chỗ người gộp tay, và không thấy thứ kéo nguyên từ nhánh đích.
- `Git.blob_bytes(blob: str) -> bytes`; `Git.lfs_files(base: Optional[str], commit: str) -> List[str]` (`diff --name-only … ':(top,attr:filter=lfs)'`).

- [ ] **Step 1: Test đỏ.**
  - `test_the_pull_request_section_may_be_missing`: ba dạng không khai → `None`; `- Open: \`tool open\`` → `"tool open"`; trường lạ báo đúng dòng.
  - `test_a_declaration_made_before_this_section_still_holds`: file cũ đã duyệt không mất dấu duyệt phần nào.
  - `test_new_blobs_see_what_was_added_then_removed`: `k.py` thêm ở commit 1, xoá ở commit 2 → có `(commit 1, "k.py", …)`; file của nhánh đích gộp vào bằng `sync` → không có; chỗ xung đột sửa tay → có.
  - `test_the_hook_of_the_repo_is_seen_though_the_engine_turns_it_off`: `.git/hooks/pre-push` chạy được; `core.hooksPath` tương đối; file không chạy được → `False`; repo trống → `False`.
  - `test_remote_head`: chưa có nhánh, có nhánh, `origin` hỏng → lỗi.
- [ ] **Step 2:** `pytest tests/engine/test_git.py tests/engine/test_declaration.py -q` → các test mới FAIL.
- [ ] **Step 3:** Viết mã. **Step 4:** hai file xanh, `test_init.py`, `test_treesetup.py` xanh, `mypy` sạch. **Step 5:** commit.

### Task 2: `aw.publish`

**Files:** Create `src/aw/publish.py`, `tests/engine/test_publish.py`.

**Interfaces:** Consumes Task 1. Không import `loop`, `pending`, `commands`. Produces:

```python
FORMAT = "aw-pr/1"
TIMEOUT = 60.0

@dataclass(frozen=True)
class Kept:
    version: str             # Git.change_version of the commit pushed or tried
    pushed: bool
    url: Optional[str]
    problem: str             # "" when nothing went wrong

def command(ctx: Context) -> Optional[str]: ...   # None too while a part of the declaration is not approved
def place(url: str) -> str: ...                   # "github.com/acme/shop": no user, password, port, ".git"
def by_hand(ctx: Context) -> Optional[str]: ...   # why the person has to push; None: the engine does
def leaked(ctx: Context, commit: str) -> List[str]: ...   # "3f2a91c src/a.py", no value
def kept(ctx: Context) -> Optional[Kept]: ...     # None when it is of another version of the change
def run(ctx: Context, title: str, body: str) -> Kept: ...  # steps 3-5 of the spec's §5.2; keeps what it returns
def answer(found: Kept) -> str: ...               # one line, after the person's command
def lines(ctx: Context) -> List[str]: ...         # at the wait for the merge; [] when nothing is declared
```

- Giữ ở `.aw/publish/<việc>.json` (`{"format": 1, …}`, `state.write_atomic`); hỏng hay thiếu → coi như chưa chạy.
- `leaked`: dòng giống secret trong blob mới mà không có ở bất cứ file nào của thay đổi tại `commit` hay ở cùng đường dẫn trên nhánh đích. File không phải UTF-8, có NUL thì bỏ qua (như `scan.secrets_in`).
- `run` đẩy bằng `git.push(<sha đầy đủ>, "refs/heads/aw/<việc>")`. Đầu nhánh trên `origin` bằng commit đó → coi như đã đẩy; là tổ tiên của commit đó hay chưa có → đẩy; còn lại → `problem`, không đẩy.
- Lệnh mở PR: `split_command`, `find_program`, không shell, thư mục gốc của worktree, nhóm tiến trình riêng, hết giờ thì `process.kill`. stdin/stdout theo spec §5.3. `url` phải là `http`/`https`, in được, ≤ 300 ký tự, không có `@` trong phần máy chủ.
- Lý do hỏng: dòng cuối không rỗng của stderr, bỏ dòng giống secret, bỏ `user:pass@`, tối đa 300 ký tự.
- Log: `journal.timed("publish", "push" | "open")` với `outcome` là `done`, `refused`, `failed`, `by-hand`; không `text`, không link.

Chữ cố định (đúng từng chữ, để test và hướng dẫn trích):

| Khi | `answer` | `lines` |
|---|---|---|
| xong | `Đã đẩy nhánh, đã mở PR: <url>` | `PR đã mở: <url> (mã đúng bản đã rà ở <7 ký tự>)` / `Merge PR đó xong thì nhắn “tiếp”.` |
| chưa đẩy được | `CHƯA đẩy được nhánh: <lý do>` | dòng đó / `Sửa xong thì chạy \`aw publish\` để engine thử lại, hay tự đẩy:` / `! git push origin aw/<việc>` |
| đã đẩy, chưa mở | `Đã đẩy nhánh, CHƯA mở được PR: <lý do>` | dòng đó / `Tự mở PR trên web, hay chạy \`aw publish\` để engine thử lại.` |
| người phải đẩy | `Bạn đẩy nhánh rồi gõ \`/aw tiếp\`: <lý do>` | `Bạn tự đẩy nhánh, vì <lý do>:` / `! git push origin aw/<việc>` / `Đẩy xong thì chạy \`aw publish\` để engine mở PR.` |
| chưa chạy lần nào | – | `Chưa đẩy nhánh, chưa mở PR: chạy \`aw publish\`.` |

- [ ] **Step 1: Test đỏ** (repo thật với `origin` bare, lệnh mở PR là script Python ghi lại stdin):
  - `test_the_branch_is_pushed_and_the_pull_request_opened`: `origin` có `aw/<việc>` ở đúng `HEAD`; script nhận đúng năm trường; `kept(ctx).url`.
  - `test_running_again_pushes_nothing_new` và `test_a_push_done_by_hand_is_enough`.
  - `test_someone_elses_commit_is_never_overwritten`: `origin` đi trước → `problem` có “có commit máy này chưa có”, ref trên `origin` không đổi.
  - `test_a_repo_without_origin_is_told_so`: `problem` nói repo chưa có `origin`; không có lời gọi git nào ra mạng.
  - `test_cut_between_the_push_and_the_pull_request`: đã đẩy, chưa có file giữ → `run` chỉ mở PR.
  - `test_a_secret_only_in_an_old_commit_stops_the_push`: có commit và file, không có giá trị; `origin` không có nhánh.
  - `test_a_secret_still_in_the_reviewed_change_does_not` và `test_a_secret_of_the_target_does_not`.
  - `test_a_repo_with_a_pre_push_hook_is_left_to_the_person`, `test_a_change_with_a_large_file_pointer_is_too`; sau khi người tự đẩy → `run` mở PR.
  - `test_an_answer_that_is_not_the_contract` (tham số hoá: không phải JSON, `format` khác, thiếu `url`, `ftp://`, `https://u:p@h/x`, quá 64 KiB, mã thoát 1, quá giờ).
  - `test_no_user_or_password_is_shown_or_kept`: `push_url` là `https://me:tok@…`, đẩy hỏng → `tok` không có trong `answer`, `lines`, file giữ.
  - `test_another_version_of_the_change_starts_over`: thêm commit mã → `kept` là `None`; thêm commit chỉ `docs/aw/` → vẫn còn.
- [ ] **Step 2:** chạy, đỏ. **Step 3:** viết mã. **Step 4:** xanh; `test_imports.py`, `mypy` sạch. **Step 5:** commit.

### Task 3: `aw.prtext`

**Files:** Create `src/aw/prtext.py`, `tests/engine/test_prtext.py`.

**Interfaces (Produces):** `title(ctx: Context) -> str`; `body(ctx: Context) -> str`. Đọc `requirements.md`, `delivery.md`, báo cáo rà đã duyệt (`review.approved`), lệnh test trong lời khai. Từ của phán quyết dùng chung `pending._VERDICT` (đổi tên thành `VERDICT`).

Năm mục, đúng thứ tự: `## Yêu cầu` (mỗi `REQ`: tiêu đề, phán quyết, các dòng `Criteria`), `## Máy đã chạy` (bảng `Machine results`), `## Tự kiểm` (lệnh test), `## Phát hành` (có hay không và lý do; `## Rollback` nguyên văn), `## Đọc thêm` (đường dẫn báo cáo rà). Dài quá thì bỏ dần từ cuối mục `Yêu cầu`, thay bằng `… và <n> dòng nữa ở <file>`.

- [ ] **Step 1: Test đỏ:** `test_the_title_is_the_first_requirement` (một yêu cầu; ba yêu cầu → `… (+2 yêu cầu)`; dài → cắt ở 200); `test_the_body_has_what_the_person_approved` (năm mục, đúng thứ tự, có đường lui nguyên văn); `test_a_long_body_is_cut_at_a_line_and_says_where_the_rest_is` (≤ 20.000);
  `test_without_a_requirement_the_title_is_the_work` (không đọc được `REQ` nào: tiêu đề là tên việc).
- [ ] **Step 2–5:** đỏ → sửa → xanh cùng `test_pending.py` → commit.

### Task 4: `aw forge github`, guard, `aw init`

**Files:** Create `src/aw/adapters/github.py`, `tests/engine/test_forge_github.py`; Modify `src/aw/cli.py`, `src/aw/guard.py`, `src/aw/adapters/claude.py` (`_HOME_PERMISSIONS`), `src/aw/init.py`; Test `test_guard_shell.py`, `test_adapter_install.py`, `test_init.py`.

**Interfaces (Produces):**
- `github.main(argv: Optional[List[str]] = None) -> int`: `aw-pr/1` ở stdin, đáp ở stdout, lý do hỏng ở stderr và mã 1. `github.declared(git: Git) -> Optional[str]`: dòng cho lời khai, khi có `gh` và `origin` ở `github.com`.
- `github.quiet(text: str) -> str`: ngoài đoạn mã (`` ` `` và khối rào), `@` trước chữ → `@<!-- -->`, `#` trước số → `#<!-- -->`, từ khoá đóng issue (`close`, `fix`, `resolve` và các dạng của chúng) trước một link → tách như vậy; `<!--` có sẵn → `&lt;!--`.
- `github.rewritten(old: str, new: str) -> Optional[str]`: thay phần giữa `<!-- aw:begin -->` và `<!-- aw:end -->`; thiếu một trong hai dấu → `None` (để yên).
- Ba lời gọi, mỗi lời 20 giây, biến môi trường `GH_PROMPT_DISABLED=1`: `gh api --hostname <host> --method GET repos/<o>/<r>/pulls -f state=open -f head=<o>:<head> -f base=<base>`; `POST …/pulls --input -`; `PATCH …/pulls/<n> --input -`. Trả `html_url`.
- Guard: từ đầu sau `aw` là `person`, `publish` hay `forge` thì `Deny`. `_HOME_PERMISSIONS["deny"]` thêm hai dòng cho `publish`, `forge`.

- [ ] **Step 1: Test đỏ** (chương trình `gh` giả là script Python đặt trong `PATH`, ghi lại lời gọi):
  - `test_no_pull_request_yet_one_is_made`, `test_an_open_one_is_used_and_its_part_rewritten`, `test_words_the_person_wrote_stay` (PR không có dấu → không có lời gọi `PATCH`).
  - `test_the_repo_is_read_from_every_form_of_origin`: `https://`, `git@host:o/r.git`, `ssh://git@host:22/o/r`, có mật khẩu; đường dẫn trên máy → hỏng, có lý do.
  - `test_nobody_is_called_and_no_issue_closed`: `@ai`, `#12`, `Closes https://…/issues/3` bị tách; `` `@pytest.mark` `` giữ nguyên.
  - `test_not_signed_in_is_said`: `gh` thoát 4 → mã 1, stderr có câu của `gh`.
  - `test_the_agent_cannot_call_it`: `aw forge github`, `python3 aw/aw.py publish` → `Deny`.
  - `test_init_declares_the_pull_request_where_it_can`: có `gh` và `github.com` → đúng dòng; thiếu một → `none`; bản khai sinh ra vẫn qua `declaration check` khi điền hết `TODO`.
- [ ] **Step 2–5:** đỏ → sửa → xanh cùng `test_guard*.py`, `test_adapter_*.py`, `test_language_neutral.py` → commit.

### Task 5: Nối vào lệnh của người

**Files:** Modify `src/aw/loop.py` (`_deploy_gate`), `src/aw/pending.py` (`_common`, `_HERE`), `src/aw/person.py` (`approve`, `_on_approve`, `_keyword`), `src/aw/commands.py`, `src/aw/cli.py`; Test `test_person.py`, `test_loop_deploy.py`, `test_pending.py`, `test_cli.py`.

**Interfaces:**
- `commands.send(work: WorkDir, again: bool) -> str`: không khai → `""`. Fetch nhánh đích (`target.refresh`; hỏng → câu “CHƯA đẩy được nhánh”), rồi `loop.peek`; chỉ đi tiếp khi bước đúng là `("deploy", "human", ["merge"])`, không thì `""`. `again` và `publish.kept(ctx)` đã có link → `PR đang mở: <url>; chưa thấy merge.`, không chạy gì. Còn lại: quét secret `title + body` (có thì không đẩy, trả lời `CHƯA đẩy được nhánh: hồ sơ có chữ giống secret`), `publish.run`, `publish.answer`. Bắt `Refused`, `GitError`, `OSError`, ghi `journal.unexpected`, trả câu.
- `commands.publish(console: Console, work: WorkDir) -> str` (`aw publish`, chỉ người): in nơi sẽ đẩy tới, hỏi `yes`, rồi `send(work, False)`; không khai → `Refused` nêu mục cần thêm; chưa tới lúc merge → `Refused` nêu bước hiện tại. Thêm `publish` vào `cli.PERSONAL`.
- `pending.PUBLISH = "publish"`: mục cuối của gói có `rollback`, nhãn `đẩy, mở PR`, hai dòng của spec §3 (`by_hand` thì: `bạn tự đẩy nhánh rồi engine mở PR vào <đích>, vì <lý do>`). `person.approve` bỏ qua mục này khi ghi dấu.
- `_deploy_gate`: `publish.lines(ctx)` khác rỗng thì `text` là các dòng đó cộng các `notes` như cũ; rỗng thì giữ nguyên câu cũ. `_HERE` thêm: `chạy \`aw publish\`` → `gõ \`/aw tiếp\``.
- `person._on_approve`: gói có mục `rollback` thì gọi `commands.send(work, False)` sau khi mọi dấu đã ghi và nối câu trả lời vào sau `đã duyệt gói <mã>.` trên cùng một dòng. `/aw tiếp`: `commands.continue_` như cũ; ở bước chờ merge và có khai thì trả lời của `send(work, True)` thay cho câu “không có bộ đếm lỗi nào…”.

- [ ] **Step 1: Test đỏ:**
  - `test_approving_the_way_back_sends_the_branch`: một dòng, có link; `approvals.json` có `delivery:rollback`; `/aw` sau đó in `PR đã mở`.
  - `test_the_package_says_so_before`: hai dòng trong gói; đổi URL của `origin` → mã gói đổi.
  - `test_nothing_changes_where_nothing_is_declared`: gói, câu trả lời, màn hình bằng đúng chữ trước lát này; `origin` không có nhánh việc.
  - `test_a_push_that_fails_leaves_the_approval`: `origin` hỏng → `go_on`, dấu đã ghi, câu có “đã duyệt gói” và “CHƯA đẩy được nhánh”; sửa `origin`, gõ `/aw tiếp` → có link.
  - `test_going_on_after_the_merge_sends_nothing`: merge trên `origin`, xoá nhánh việc ở đó, gõ `/aw tiếp` → nhánh không quay lại, script không được gọi.
  - `test_going_on_twice_opens_one`: PR đã mở, gõ `/aw tiếp` → script chỉ được gọi một lần.
  - `test_the_agent_never_sends`: `aw next`, `aw show --package`, hook `Stop` → `origin` không đổi.
  - `test_the_screen_is_the_same_the_second_time`: `person.screen` hai lần cách nhau, sau khi đã mở PR → bằng nhau; `person.stop` nhận đúng khối agent in.
  - `test_publish_needs_a_person_and_a_yes`: không có terminal → từ chối; `no` → `origin` không đổi.
  - `test_a_second_round_pushes_on_and_keeps_the_pull_request`.
- [ ] **Step 2–5:** đỏ → sửa → xanh cùng `test_printed_commands.py`, `test_gate.py`, `test_guide_after_merge.py`, `test_merge_and_release_messages.py` → commit.

### Task 6: e2e, tài liệu

**Files:** Modify `tests/engine/test_e2e.py`, `docs/guide/sau-khi-merge.md`, `docs/guide/claude-code.md`, `docs/guide/cai-dat-va-loi.md`, `docs/guide/agent-khac.md`, `docs/specs/SP3c-repo.md` §5.2, `docs/specs/SP25-day-nhanh-mo-pr.md` (trạng thái), `docs/viec-can-nguoi.md`, `PROGRESS.md`.

- [ ] **Step 1:** `test_e2e_deploy_11_the_approval_pushes_and_opens`: `Typing` trên `.pyz`, `origin` bare, lệnh mở PR là script; duyệt gói bằng mã → nhánh và link; lần đầu lệnh hỏng, `/aw tiếp` đạt; một góp ý được quyết sửa → vòng rà thứ hai, duyệt lại → cùng một PR, nhánh đi tiếp; fast-forward trên `origin` → `aw next` ra `done`.
- [ ] **Step 2:** Hướng dẫn: cách khai, cách tắt, bảng lỗi (SSH, `gh` chưa đăng nhập, `pre-push`, “Update branch”, secret ở commit cũ), ví dụ `aw-pr/1` cho nơi không phải GitHub. Không ghi số quyết định trong `docs/guide/`.
- [ ] **Step 3:** Chạy hết: `pytest -n auto`, `mypy`, `aw_compiler check`, dựng `.pyz` hai lần cùng sha, e2e trên `.pyz` đó.
- [ ] **Step 4:** Ghi vào `docs/viec-can-nguoi.md`: thử một lần với `gh` và tài khoản thật. Commit.

## Kết thúc

1. Một agent mới rà cả nhánh; sửa các phát hiện đúng.
2. Thẻ `dev14` đã có thì mở PR vào `v2` khi người bảo. Merge và phát hành là của người.

## Chỗ plan tự đặt thêm so với spec (người xem khi duyệt)

1. Người tự đẩy xong thì `/aw tiếp` mở PR; `aw publish` ở terminal luôn chạy lại, kể cả khi PR cũ đã đóng, vì người gõ đích danh.
2. Kết quả giữ theo **phiên bản thay đổi**, không theo mã commit: commit chỉ có `docs/aw/` không làm mất link.
3. Từ khoá đóng issue đứng trước một link cũng bị tách, không chỉ `#12`.
