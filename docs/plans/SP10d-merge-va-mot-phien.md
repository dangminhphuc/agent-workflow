# SP10d — Merge bằng mã, một phiên từ đầu tới cuối: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Người merge bằng `/aw-approve <mã>`, và giao việc mới bằng `/aw <lời>` ngay ở checkout chính mà không phải mở phiên khác.

**Architecture:** Hai phần độc lập. (A) `aw.merging` merge đúng bản đã rà trong lệnh của người: tự tạo commit merge rồi đẩy không ép, hay gọi lệnh đã khai. (B) Phiên mở ở checkout chính được **gắn** với một việc theo `session_id`; từ đó `aw guard` và hook của người xét theo việc đó, agent đứng ở thư mục nào cũng vậy.
Phần B chỉ làm khi phép thử P3 (Task 4) đạt.

**Tech Stack:** Python ≥ 3.9, chỉ thư viện chuẩn, git, pytest, mypy `--strict`.

**Spec:** `docs/specs/SP10-nguoi-quan-ly.md` §5.6, §6, §7 câu 2 và 5, §9 P3, §10 (D-213). Làm sau SP25 (cần `aw.publish`). Trạng thái: **người duyệt 2026-12-30 (D-248), gồm cả câu chữ `interface/` ở mục dưới.**

## Global Constraints

- `interface/` chỉ đổi đúng các câu ở mục “Câu chữ `interface/`”, sau khi người duyệt chúng.
- Merge chỉ xảy ra **bên trong** lệnh người vừa gõ (`/aw-approve <mã>` hay `aw merge` ở terminal, gõ `yes`). Không dấu nào ghi lại để merge sau; `/aw tiếp`, `aw next`, hook `Stop` và luật (SP10c) không bao giờ merge.
- Không `--force`, không `+ref`, không merge vượt bảo vệ nhánh.
- Repo không khai `Merge` thì người tự merge, chữ và hành vi giống hệt sau SP25.
- Hook của checkout chính không được cản phiên nào chưa gắn với việc, kể cả khi engine hỏng. Phiên đã gắn thì engine hỏng là **chặn**.
- Tạo commit merge bằng `git commit-tree`, không bằng `git merge-tree --write-tree` (chỉ có từ git 2.38).
- Chữ in ra tiếng Việt; mã, tên, docstring tiếng Anh. Mỗi task một commit; test và `mypy` sạch.

## Review Focus

1. Nhánh đích có commit mới giữa lúc người xem gói và lúc gõ mã: không merge, hiện lại gói với mã mới. Task 2.
2. Mất mạng sau khi đẩy merge mà chưa nhận lời đáp: gõ lại không merge lần hai, mà nhận ra merge đã có. Task 2.
3. CI của PR còn đang chạy hay đỏ: máy chủ từ chối thì nói đúng lý do; đường `git` không biết CI nên gói phải nói ra. Task 2, 3.
4. Phiên đã gắn với việc, agent `cd` về checkout chính rồi sửa file của việc bằng đường dẫn tuyệt đối: vẫn bị xét như trong việc. Task 5.
5. Người dùng checkout chính cho việc khác khi máy mất mạng, wrapper không tải được engine: phiên đó vẫn làm việc bình thường. Task 5.

## Câu chữ `interface/` (người duyệt từng câu)

| Chỗ | Câu mới |
|---|---|
| Khái niệm **Merge** | Đưa thay đổi đã duyệt vào nhánh đích của việc. Người duyệt tự làm, hoặc duyệt riêng việc merge để máy làm ngay trong lệnh của họ. Agent không bao giờ merge. |
| `CAP-deploy-02`, Rule | người merge là người duyệt của việc này, có tên ghi trong `delivery`; agent không merge. Người duyệt tự merge, hoặc để máy merge ngay trong lệnh duyệt họ vừa gõ: lần duyệt đó chỉ dành cho việc merge, sau khi thấy phiên bản đã rà, đầu nhánh đích, có phát hành không và đường lui; một trong bốn điều đổi thì phải duyệt lại. Máy không merge theo một lần duyệt cũ, một luật, hay lời của agent. Merge là quyết định của người duyệt, và người đó chịu trách nhiệm về nó. |
| `CAP-deploy-02`, Fail example | thêm: “; hay máy tự thử merge lại sau khi CI xanh, dựa vào lần duyệt hôm trước” |
| `06-deploy.md` Rationale, dòng “agent merge khi mọi kiểm tra đạt”, thêm cuối | ; máy chạy hộ lệnh merge thì được, vì người vừa gõ duyệt đúng bản đó |

---

## Phần A — Merge bằng mã

### File Structure

| File | Việc |
|---|---|
| `src/aw/merging.py` (mới) | sẽ merge gì, vào đâu, bằng cách nào; merge; kết quả |
| `src/aw/formats/declaration.py`, `src/aw/declaration.py`, `src/aw/init.py` | dòng `Merge` ở mục `## Pull request` |
| `src/aw/adapters/github.py` | `aw forge github-merge` |
| `src/aw/pending.py`, `src/aw/person.py`, `src/aw/loop.py`, `src/aw/commands.py`, `src/aw/cli.py`, `src/aw/guard.py` | gói merge, chạy khi duyệt, `aw merge`, cấm agent |
| `src/aw/formats/delivery.py` | trường `Merged with` ở `delivery-result.md` |

### Task 1: Lời khai `Merge`; `aw.merging`

**Files:** Create `src/aw/merging.py`, `tests/engine/test_merging.py`; Modify `src/aw/formats/declaration.py`, `src/aw/declaration.py`, `src/aw/git.py`; Test `test_declaration.py`.

**Interfaces (Produces):**

```python
@dataclass(frozen=True)
class Plan:
    way: str                    # "git", or the declared command
    version: str                # change_version the approved report reviewed
    target: str                 # "main"
    head: str                   # its commit on `origin` as fetched now
    url: Optional[str]          # of the pull request, when there is one

def planned(ctx: Context) -> Optional[Plan]: ...   # None: nothing declared, no `origin`, or not the time
def digest_of(plan: Plan) -> str: ...
def run(ctx: Context, plan: Plan) -> Optional[str]: ...   # why it is not merged; None when it is
```

- Lời khai: `- Merge: git` | `` `<lệnh>` `` | `none`, cạnh `Open`. Thiếu dòng = `none`. `Declaration.merge() -> Optional[str]`.
- Không import `loop` (vì `loop` đọc `.aw/merge/` qua nó). `run`: fetch lại; `merged.find` thấy đã merge → `None`; `head` của nhánh đích khác `plan.head`, hay `change_version` khác `plan.version` → từ chối.
- Đường `git`: cây của `HEAD` (cổng `deploy` đã buộc nhánh việc chứa đầu nhánh đích, nên không có xung đột), `Git.merge_commit(tree_of: str, parents: Sequence[str], message: str) -> str` (`git commit-tree`, tên người lấy từ git), rồi `push <commit>:refs/heads/<đích>`. Lời commit: `Merge aw/<việc>: <tiêu đề ở prtext.title>`.
- Đường lệnh, hợp đồng `aw-merge/1`: stdin `{"format", "url", "head", "base", "commit", "title"}` với `commit` là đầu nhánh việc trên `origin` (cùng `change_version`, không thì từ chối); stdout `{"format": "aw-merge/1", "merged": true}` hay `{"merged": false, "reason": "…"}`. Chạy như lệnh mở PR của SP25, hạn 60 giây.
- Xong thì giữ `.aw/merge/<việc>.json`: `commit`, `code`, `words`.

- [ ] **Step 1: Test đỏ:** `test_the_merge_commit_is_the_reviewed_tree` (`merged.find` ra `merge-commit`, không `Mismatch`, tác giả là người); `test_a_target_that_moved_is_not_merged_over`; `test_a_push_that_got_through_is_seen_the_second_time`; `test_a_protected_target_says_why` (hook `pre-receive` của `origin` bare từ chối); `test_a_declared_command_merges_what_is_on_origin`; `test_not_merged_yet_is_said` (`merged: false`); `test_nothing_declared_no_plan`; `test_no_checkout_changes` (`git status` của checkout chính và worktree như cũ).
- [ ] **Step 2:** đỏ. **Step 3:** viết mã. **Step 4:** xanh, `mypy` sạch. **Step 5:** commit.

### Task 2: Gói merge

**Files:** Modify `src/aw/pending.py`, `src/aw/person.py`, `src/aw/loop.py`, `src/aw/commands.py`, `src/aw/cli.py`, `src/aw/guard.py`, `src/aw/adapters/claude.py`, `src/aw/formats/delivery.py`, `interface/`; Test `test_person.py`, `test_pending.py`, `test_loop_deploy.py`, `test_guard_shell.py`.

**Interfaces:**
- `pending.MERGE = "merge"`; luôn `needs_code=True`. Có khai `Open`: gói `deploy` như SP25, rồi gói merge riêng khi PR đã mở. Không khai `Open`: một gói gồm `release`, `rollback`, `merge`.
- Màn hình:

```text
CHỜ BẠN DUYỆT · duyệt là merge ngay, dưới tên bạn
  bản đã rà     báo cáo lượt 2, mã 5bee71d7; 6 file đổi
  merge vào     main ở github.com/acme/shop, đầu nhánh 478652b; chưa có gì mới từ lúc rà
  phát hành     không: chỉ sửa tài liệu
  đường lui     <nguyên văn `## Rollback`>
  PR            https://github.com/acme/shop/pull/12
                engine không đọc CI của PR; xem ở link trước khi gõ
```

- `person._on_approve`: gói có `merge` thì ghi các mục khác trước, dựng lại `Plan`, `digest_of` phải còn như lúc hiện, rồi `merging.run`. Được: `aw · đã merge vào main. Agent ghi kết quả.` Không được: `aw · CHƯA merge: <lý do>` cùng gói mới, hook chặn lại, agent không chạy.
- `aw merge` (terminal, chỉ người, `yes`). Guard từ chối agent gọi `merge`; `_HOME_PERMISSIONS["deny"]` thêm nó.
- `delivery-result.md` có `Merged with: engine, mã 3F2A` khi `.aw/merge/` khớp commit; người tự merge thì không có dòng này.

- [ ] **Step 1: Test đỏ:** `test_typing_the_code_merges`; `test_without_a_code_nothing_is_merged`; `test_the_code_changes_with_each_of_the_four` (bản rà, đầu nhánh đích, phát hành, đường lui); `test_a_merge_that_fails_leaves_nothing_to_run_later` (`aw next`, `/aw tiếp` sau đó: `origin` không đổi); `test_merging_by_hand_still_works`; `test_the_agent_cannot_merge` (`aw merge`, `aw forge github-merge`, `git push`); `test_a_rule_cannot_merge` (chạy khi SP10c đã có); `test_the_result_names_the_person_and_the_code`; `test_one_package_when_no_pull_request_is_declared`.
- [ ] **Step 2–5:** đỏ → sửa → `aw_compiler generate`, `check` sạch, test xanh → commit.

### Task 3: `aw forge github-merge`; tài liệu của phần A

**Files:** Modify `src/aw/adapters/github.py`, `src/aw/init.py`, `docs/guide/sau-khi-merge.md`, `docs/guide/cai-dat-va-loi.md`, `docs/specs/SP3c-repo.md` §5.2; Test `test_forge_github.py`, `test_init.py`, `test_e2e.py`.

**Interfaces:** `PUT repos/<o>/<r>/pulls/<n>/merge` với `sha` = `commit` và `merge_method` (`--method merge|squash|rebase`, mặc định `merge`). 405, 409, 422 → `merged: false` với câu của GitHub. `aw init` ghi `Merge` cùng điều kiện với `Open`; không thì `none`.

- [ ] **Step 1: Test đỏ:** `test_the_merge_names_the_commit_it_was_shown` (`sha` có trong lời gọi); `test_checks_still_running_is_said`; `test_a_pull_request_merged_already_counts`; e2e `test_e2e_deploy_12_the_code_merges` (hook, `origin` bare, `Merge: git`, tới `done`).
- [ ] **Step 2–5:** đỏ → sửa → xanh → commit. Phần A dừng được ở đây và phát hành riêng.

---

## Phần B — Một phiên từ đầu tới cuối

### Task 4: Thử P3 — dừng cho người

**Files:** Create `tests/manual/p3/` (repo mẫu, hook ghi lại sự kiện, `HUONG-DAN.md`); Modify `docs/specs/SP10-poc.md`.

Hook của checkout chính ghi mỗi sự kiện ra file: tên, `cwd`, `session_id`, `CLAUDE_PROJECT_DIR`. Người mở **một** phiên Claude Code ở checkout chính và làm theo hướng dẫn (khoảng 10 phút, một phiên mô hình thường). Agent tạo worktree `<repo>.aw/thu` bằng `git worktree add` rồi vào bằng tool `EnterWorktree` với `path`.

| Phải thấy | Không thấy thì |
|---|---|
| `PreToolUse`, `UserPromptExpansion`, `Stop` của checkout chính vẫn chạy sau khi vào worktree | bỏ Task 5, giữ “mở phiên mới” (§7 câu 5) |
| `session_id` không đổi; `cwd` là worktree | như trên |
| Agent `cd` về checkout chính: hook vẫn chạy, cùng `session_id` | như trên |
| Hook của worktree có chạy thêm không | có: chỉ một bên trả lời (luật sẵn có ở `claude.person`) |
| `ExitWorktree` với `keep`, rồi vào worktree thứ hai | không vào được: mỗi phiên một việc |
| Đóng rồi mở lại phiên bằng `--continue` | `session_id` mới: `/aw` gắn lại |

- [ ] **Step 1:** viết repo mẫu và hướng dẫn. **Step 2 — dừng:** người chạy, dán file ghi. **Step 3:** ghi kết quả vào `SP10-poc.md`, một mục trong `docs/decisions.md` nêu làm tiếp Task 5 hay không.

### Task 5: Phiên gắn với việc

**Files:** Create `src/aw/session.py`, `tests/engine/test_session.py`; Modify `src/aw/home.py`, `src/aw/work.py`, `src/aw/cli.py`, `src/aw/adapters/claude.py`, `src/aw/guard.py`, `src/aw/init.py` (wrapper); Test `test_home.py`, `test_adapter_claude.py`, `test_guard.py`, `test_wrapper.py`.

**Interfaces (Produces):**
- `session.bind(home: Git, session: str, work: str, tree: Path) -> None`; `session.bound(home: Git, session: str) -> Optional[Path]`; `session.release(home: Git, work: str) -> None`. File `.aw/session/<session_id>.json` ở checkout chính; `session_id` lạ hình (không khớp `[A-Za-z0-9_-]{1,64}`) thì từ chối.
- `/aw <lời>` ở checkout chính, lời khai đã duyệt: cùng luật nhận lời của `person._words` (câu hỏi, lời quá ngắn thì không ghi); giữ nguyên văn cùng `session_id`, rồi agent chạy `aw start <tên> --asked`. Lệnh đó tạo việc (nhánh đích mặc định là nhánh checkout chính đang đứng), ghi lời thành **nguồn của người**, gắn phiên, và in lời dạy vào worktree bằng `EnterWorktree`.
- `/aw <tên việc>` ở checkout chính gắn phiên này với việc đã có.
- Hook của checkout chính: thêm `PreToolUse` và `Stop`. Phiên chưa gắn: `guard --home` cho qua mọi thứ, trừ các lệnh vốn đã cấm. Phiên đã gắn: `guard.decide(…, root=<worktree của việc>)`, bất kể `cwd`.
- Wrapper `aw/aw.py`: không chạy được engine mà lệnh là `guard … --home` thì đọc `session_id` ở stdin; có file gắn → thoát 2, không có → thoát 0.
- Việc xong (`done`) thì `session.release`, phiên trở lại checkout chính; `/aw <lời>` mở việc kế.

- [ ] **Step 1: Test đỏ:** `test_words_at_home_become_a_work_with_the_person_as_source`; `test_a_question_at_home_starts_nothing`; `test_a_session_that_is_not_bound_is_left_alone` (sửa mã, chạy lệnh bất kỳ, engine hỏng); `test_a_bound_session_is_guarded_from_any_directory` (`cwd` ở checkout chính, đường dẫn tuyệt đối vào worktree, vào `docs/aw/`, và mã của checkout chính); `test_a_bound_session_stops_when_the_engine_cannot_start`; `test_the_package_and_the_code_work_from_a_bound_session`; `test_two_sessions_two_works`; `test_a_done_work_lets_the_session_go`; `test_two_hooks_answer_once`.
- [ ] **Step 2–5:** đỏ → sửa → xanh → commit.

### Task 6: Bỏ ba lệnh cũ; tài liệu

**Files:** Modify `src/aw/adapters/claude.py`, `src/aw/adapters/plain.py`, `src/aw/init.py`, `src/aw/home.py`, `src/aw/person.py`, `src/aw/pending.py`, `docs/guide/*.md`; Test `test_adapter_install.py`, `test_printed_commands.py`, `test_guide*.py`.

- `/aw-next` → `/aw tiếp` (gõ `/aw` cũng làm tiếp khi tới lượt agent). `/aw-approvals` → `/aw`. `/aw-start` → `/aw <lời>`; **chỉ bỏ khi Task 5 đã làm**. Giữ `/aw-judge`, `/aw-setup`. Lệnh terminal không đổi.
- `aw adapter claude` xoá file lệnh cũ chỉ khi nội dung đúng bản engine từng ghi (so sha); người đã sửa thì giữ và nói ra.

- [ ] **Step 1: Test đỏ:** `test_no_text_names_a_command_that_is_gone` (quét `src/`, `docs/guide/`); `test_an_old_command_file_of_ours_is_removed_and_an_edited_one_kept`; e2e `test_e2e_one_session_from_words_to_done` (hook, từ checkout chính tới `done`).
- [ ] **Step 2–5:** đỏ → sửa → chạy hết test, `mypy`, dựng `.pyz` hai lần cùng sha, e2e trên bản đó → commit.

### Task 7: Demo lại — dừng cho người

- [ ] Người làm một việc thật qua 8 stage, một phiên, chỉ bằng bốn lệnh; bản ghi theo D-212: số lượt quyết (W-1: 31), số lượt hỏi, từng vướng của W-1 có trở lại không, và hai lệnh chưa ai gõ thật (`/aw-reject`, `/aw <mã> <lời>`, D-242).
- [ ] Đủ spec §10 và SP10b đã xong thì đóng SP10.

## Chỗ plan tự đặt, hay đặt khác spec (người xem khi duyệt)

1. **Merge bằng engine phải khai mới có.** Spec §7 câu 2 cho engine merge ở mọi repo. Plan: repo khai `Merge` thì mới có, vì sau khi lên bản mà một mã đã quen gõ bỗng đẩy vào nhánh chính là bất ngờ đắt. `aw init` khai sẵn cho repo GitHub.
2. **Có PR thì hai lần gõ mã** (mở PR, rồi merge): CI của PR cần chạy ở giữa. Không khai PR thì một lần.
3. **Merge hỏng thì không giữ dấu.** Người gõ lại mã sau khi sửa; engine không tự thử lại khi CI xanh.
4. **Phiên đã gắn thì không sửa được mã ở checkout chính** cho tới khi việc xong. Cần làm việc khác thì mở phiên khác.
5. Phần A không chờ phần B; phép thử P3 hỏng cũng không giữ phần A lại.
