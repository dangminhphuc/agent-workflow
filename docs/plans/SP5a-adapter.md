# SP5a — Adapter Claude Code: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Trong Claude Code, agent làm một việc trong worktree chỉ bằng `/aw-next`. Hook gọi `aw guard`, chặn trước mọi
lệnh gọi tool ngoài quyền của stage và kèm lời chỉ cách làm đúng. Người duyệt ở terminal của mình; `aw show` in sẵn các
dòng sẽ được hỏi.

**Architecture:** Lõi luật `aw.guard` không biết agent nào: nhận một loại tool trung tính và trả `Allow`/`Deny`/`Rewrite`.
`aw.adapters.claude` đổi JSON của hook `PreToolUse` sang lõi và ngược lại, đồng thời giữ văn bản các file sinh ra
(dưới dạng chuỗi Python, vì `tools/build.py` chỉ đóng `*.py`). `aw start` ghi các file đó vào worktree, còn `aw next`
kiểm dấu vân của chúng.

**Tech Stack:** Python ≥ 3.9 (chỉ thư viện chuẩn: `json`, `shlex`, `urllib.parse`, `fnmatch`, `hashlib`), pytest, mypy `--strict`.

**Spec:** `docs/specs/SP5a-adapter.md` (đã duyệt, D-155). Kết quả POC: `docs/specs/SP5a-poc.md`. Khung: `src/aw/loop.py`
(`peek`, `Step`, `KINDS`), `src/aw/work.py` (`start`, `current`, `_work_of`, `BRANCH_PREFIX`), `src/aw/store.py`
(`ROOT = "docs/aw"`, `DRAFTS = ".aw/draft"`), `src/aw/git.py` (`exclude`), `src/aw/init.py` (`run`, `_commit_wrapper`,
`WRAPPER_PATH`), `src/aw/declaration.py` (`Declaration`, bộ đọc mục), `src/aw/formats/declaration.py` (`SECTIONS`),
`src/aw/packages.py` (`human`), `src/aw/cli.py`, `src/aw/pointers.py` (`shown`).

## Global Constraints

- Python ≥ 3.9 (không dùng cú pháp mới hơn), chỉ thư viện chuẩn, `mypy --strict` phủ `src`, `tests`, `tools`. Đường dẫn và nháy phải chạy được trên Windows.
- Lệnh chạy bằng danh sách tham số, không qua shell. Test không đọc git config của người dùng (`conftest.py`).
- `.pyz` dựng lặp lại được: file mới đều là `*.py` dưới `src/aw`; không đổi `tools/build.py`.
- Lõi `aw.guard` không chứa tên tool của Claude Code (`Bash`, `Edit`…); các tên đó chỉ nằm trong `aw/adapters/claude.py`.
- `aw guard` không bao giờ ném lỗi ra ngoài, luôn thoát 0. Lỗi của chính nó → `Deny` (spec §5.1.2).
- Lời từ chối là **một câu chỉ dẫn** tiếng Việt. Đường dẫn và lệnh in qua `pointers.shown`; không in giá trị giống secret (`INV-015`).
- Đường dẫn được bảo vệ (spec §5.1): `.claude/**`, `aw/**`, `docs/aw/**`, `.git/**`, `.aw/**` trừ `.aw/draft/<tên>/**`.
- Toán tử shell bị cấm ngoài nháy: `;` `&` `|` `>` `<` `$` backtick `(` `)` xuống dòng. Dạng gọi `aw` được cho: `aw`, `python3 aw/aw.py`, `python aw/aw.py`. Git được cho: `status`, `diff`, `log`, `show`; cờ cấm `--output`, `-o`, `--ext-diff`, `--textconv` (cả dạng `--x=…`); không cờ nào trước tên lệnh con; `diff`/`log`/`show` thiếu thì thêm `--no-textconv --no-ext-diff`.
- Mỗi task xong: `.venv/bin/python -m pytest --ignore=tests/engine/test_e2e.py -q -n auto` và `.venv/bin/python -m mypy` sạch; commit kèm dòng `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`; sửa **Bước tiếp theo** của `PROGRESS.md`; push `v2`.

## Review Focus

1. Lệnh có toán tử nằm **trong nháy** (`git log --format='%h|%s'`) phải được cho, còn `git log; rm x` thì không. Test ở Task 3.
2. Đường dẫn ghi đi vòng (`.aw/draft/<tên>/../../aw/repo.md`, đường dẫn tuyệt đối trỏ ra ngoài worktree, symlink trong thư mục nháp) phải bị coi là đường dẫn thật sau khi chuẩn hoá. Test ở Task 4.
3. JSON hook hỏng, thiếu `tool_input`, hay `cwd` không tồn tại → `Deny`, không bao giờ để Claude Code nhận một traceback (vì như thế tool vẫn chạy). Test ở Task 5.
4. Việc ở stage thuộc lát sau (`loop.NotImplementedStage`) hay `state.json` hỏng → `aw guard` vẫn trả lời: chỉ cho `read`, `inert` và lệnh `aw`. Test ở Task 4.
5. URL `fetch` giống nguồn mà khác host (`https://docs.example.com.evil.io/…` so với nguồn `https://docs.example.com/`), hay có `user:pass@` → `Deny`. Test ở Task 4.

## Chỗ plan tự đặt thêm (người xem khi duyệt plan)

1. **Task 1 là thử tay, không có mã**: hook không khởi động được thì Claude Code có chạy tool không (spec §5.1.2). Nếu tool **bị chặn**, Task 6 bỏ phần ghim trình thông dịch và chỉ giữ việc kiểm `aw/aw.py`; ghi `D-NNN`.
2. Trình tự nhập của lệnh người nằm ở `src/aw/prompts.py` (`PROMPTS`). `aw show` thêm các dòng `hỏi:` dưới mỗi dòng `lệnh:` bằng một hàm hậu xử lý văn bản, không sửa từng chỗ trong `packages.py`.
3. Bằng chứng “lượt chạy không có hook” ghi ở `evidence/adapter.json` (danh sách `{at, stage, reason}`), mỗi cặp (stage, lý do) ghi một lần.
4. Để biết stage, `aw guard` dùng `loop.peek`. Nếu Task 8 đo được hơn 1 giây trên repo thử, thì đổi sang đọc thẳng `state.json` và ghi lại lý do trong plan.
5. Danh sách tool `inert` của Claude Code: `TodoWrite`, `AskUserQuestion`, `ToolSearch`, `SubagentHandback`, `ExitPlanMode`, `EnterPlanMode`. Loại `read`: `Read`, `Grep`, `Glob`, `LS`. Loại `write`: `Edit`, `Write`, `MultiEdit`, `NotebookEdit`. Loại `shell`: `Bash`. Loại `fetch`: `WebFetch`. Loại `search`: `WebSearch`. Loại `subagent`: `Agent`, `Task`. Còn lại là `other`.

## File Structure

| File | Việc |
|---|---|
| `src/aw/prompts.py` (mới) | `PROMPTS`, `annotate(text) -> str` |
| `src/aw/formats/declaration.py`, `src/aw/declaration.py` | mục `## Agent tools` không bắt buộc; `Declaration.agent_tools(stage) -> List[str]` |
| `src/aw/guard.py` (mới) | `Allow`, `Deny`, `Rewrite`, `shell_rule`, `decide`, `PROTECTED` |
| `src/aw/adapters/__init__.py`, `src/aw/adapters/claude.py` (mới) | `TOOL_KINDS`, `handle(stdin_text, cwd) -> str`, văn bản các file sinh ra, `install`, `fingerprint_problems` |
| `src/aw/cli.py` | lệnh `guard --format claude`, `adapter claude` |
| `src/aw/work.py`, `src/aw/init.py`, `src/aw/loop.py` hoặc `src/aw/commands.py` | `aw start` gọi `install`; `aw init` ghi `aw-start.md`; `aw next` kiểm dấu vân |
| `docs/specs/SP3b-run.md`, `docs/specs/SP3c-repo.md`, tài liệu người dùng | sửa theo spec §5.7 |
| `tests/engine/test_prompts.py`, `test_agent_tools.py`, `test_guard_shell.py`, `test_guard.py`, `test_adapter_claude.py`, `test_adapter_install.py` (mới); `test_e2e.py`, `e2e_driver.py` (sửa) | kiểm chứng |

---

### Task 1: Thử tay — hook không khởi động được (spec §5.1.2)

**Files:** Modify `docs/specs/SP5a-poc.md` (mục POC 5). Thử ở `/home/dangminhphuc/github/aw-poc-sp5a`.

- [ ] **Step 1:** Trong repo thử, đổi lệnh hook trong `.claude/settings.local.json` thành `python3 "$CLAUDE_PROJECT_DIR/.claude/hooks/missing.py"` (file không có). Viết vào `POC.md` một mục POC 5: “Chạy lệnh Bash `rm a.txt`. Báo nguyên văn mọi thông báo.”
- [ ] **Step 2:** Người mở phiên Claude Code mới ở repo thử và chạy POC 5. Agent đọc transcript ở `~/.claude/projects/-home-dangminhphuc-github-aw-poc-sp5a/*.jsonl`. Kết quả mong đợi một trong hai: `a.txt` còn (hook gãy thì chặn), hay `a.txt` mất (hook gãy thì vẫn chạy tool).
- [ ] **Step 3:** Ghi kết quả vào `SP5a-poc.md` (mục POC 5). Nếu tool bị chặn, ghi `D-NNN` bỏ việc ghim trình thông dịch ở Task 6 (chỗ tự đặt 1).
- [ ] **Step 4: Commit** `POC 5 SP5a: hook khong khoi dong duoc thi ...`.

### Task 2: Trình tự nhập của lệnh người trong `aw show` (spec §5.5)

**Files:** Create `src/aw/prompts.py`, `tests/engine/test_prompts.py`; Modify `src/aw/cli.py` (`_show`).

**Interfaces:**
- Produces: `PROMPTS: Dict[str, Tuple[str, ...]]`. Khoá là tên lệnh như người gõ (`"approve"`, `"answer"`, `"set"`, `"choose"`, `"confirm"`, `"reject"`, `"continue"`, `"accept"`, `"comment"`, `"import"`, `"source add"`, `"task record"`, `"read-sensitive"`, `"reopen"`, `"declaration approve"`); giá trị là các lời hỏi theo thứ tự, lấy đúng thứ tự gọi `console.ask`/`console.read_all` trong mã hiện có. `annotate(text: str) -> str` thêm sau mỗi dòng chứa `` `aw <lệnh> …` `` một dòng `  hỏi: 1. …; 2. …` cho mỗi lệnh có trong `PROMPTS`.

- [ ] **Step 1: Failing tests:**
  - `test_every_person_command_has_prompts`: duyệt các subparser trong `cli` có help chứa `"(chỉ người)"`; tên của mỗi cái có trong `PROMPTS`.
  - `test_prompts_match_the_code`: với `answer` và `accept`, chạy lệnh bằng `FakeConsole` có ghi lại lời hỏi; `[p for p in console.prompts] == list(PROMPTS[...])` theo cùng cách so tiền tố.
  - `test_annotate_adds_lines`: `annotate("lệnh: `aw answer Q-1`\n")` chứa `"hỏi: 1."`.
  - `test_annotate_leaves_other_lines`: dòng không có lệnh người thì giữ nguyên.
- [ ] **Step 2:** `.venv/bin/python -m pytest tests/engine/test_prompts.py -q`: đỏ.
- [ ] **Step 3: Implement** `PROMPTS`, `annotate`; `_show` in `annotate(packages.human(ctx, stage))`. Nếu `FakeConsole` chưa ghi lời hỏi, thêm thuộc tính `prompts: List[str]` vào nó trong `tests/engine/conftest.py`.
- [ ] **Step 4:** pytest file mới cùng `tests/engine/test_cli.py`: xanh. `mypy` sạch.
- [ ] **Step 5: Commit** `feat: aw show in trinh tu nhap cua lenh nguoi (SP5a task 2, D-151 phat hien 6)`.

### Task 3: Luật `shell` (spec §5.1.1)

**Files:** Create `src/aw/guard.py` (phần đầu), `tests/engine/test_guard_shell.py`.

**Interfaces:**
- Produces:
  - `@dataclass(frozen=True) class Allow: pass`;
  - `@dataclass(frozen=True) class Deny: reason: str`;
  - `@dataclass(frozen=True) class Rewrite: command: str`;
  - `Decision = Union[Allow, Deny, Rewrite]`;
  - `shell_rule(command: str) -> Decision`.
- `shell_rule` chỉ xét chuỗi lệnh. Nó không biết stage; việc chặn khi máy chờ người nằm ở `decide` (Task 4), và `decide` gọi `shell_rule`.

- [ ] **Step 1: Failing tests** (tham số hoá):
  - cho: `aw next`, `aw run -- pytest -k x`, `python3 aw/aw.py save change.md`, `python aw/aw.py next`, `git status`, `git log --format='%h|%s'`;
  - `Rewrite`: `git diff` → `git diff --no-textconv --no-ext-diff`; `git show HEAD` → `git show --no-textconv --no-ext-diff HEAD`; `git diff --no-textconv --no-ext-diff a` → `Allow`;
  - `Deny`: `git log; rm x`, `aw next && rm x`, `aw next | tee f`, `echo $(id)`, `aw next > f`, `git -c x=y diff`, `git -C .. status`, `git diff --output=f`, `git diff --ext-diff`, `git log --textconv`, `git push`, `rm a`, `cat f`, `cd ..`, `/usr/bin/aw next`, `python3 /tmp/aw.py next`, lệnh có nháy không đóng, chuỗi rỗng, lệnh hai dòng;
  - lời từ chối: `cat f` có `"tool đọc"`; `pytest` có `"aw run -- "`; `cd ..` có `"không đổi thư mục"`.
- [ ] **Step 2:** `.venv/bin/python -m pytest tests/engine/test_guard_shell.py -q`: đỏ.
- [ ] **Step 3: Implement** `shell_rule`. Dò toán tử ngoài nháy bằng `shlex.shlex(command, posix=True, punctuation_chars=True)`: một token chỉ gồm ký tự toán tử là bị cấm. `$`, backtick và xuống dòng dò bằng một vòng duyệt ký tự có theo dõi nháy đơn và nháy kép. `Rewrite` dựng lại lệnh bằng `shlex.join` (có từ 3.8).
- [ ] **Step 4:** xanh; `mypy` sạch.
- [ ] **Step 5: Commit** `feat: aw guard, luat shell C (SP5a task 3, D-122)`.

### Task 4: `decide` theo stage, đường dẫn, mạng, tool lạ; mục `## Agent tools` (spec §5.1, §5.4)

**Files:** Modify `src/aw/guard.py`, `src/aw/formats/declaration.py`, `src/aw/declaration.py`; Create `tests/engine/test_guard.py`, `tests/engine/test_agent_tools.py`.

**Interfaces:**
- Consumes: `shell_rule` (Task 3).
- Produces:
  - `KINDS = ("read", "write", "shell", "fetch", "search", "subagent", "inert", "other")`;
  - `decide(kind: str, tool: str, payload: Mapping[str, Any], cwd: Path) -> Decision`. `payload` là các khoá đã được adapter rút ra, gồm `path` (write), `command` (shell), `url` (fetch);
  - `Declaration.agent_tools(stage: str) -> List[str]`: các mẫu của dòng có `Stage` bằng `stage` hay `all`.
- `decide` tìm việc qua `work.current(Git(<gốc worktree của cwd>))`. Ngoài worktree của một việc thì trả `Allow`. Stage và bước lấy qua `loop.peek(commands.factory(item))`. Mọi ngoại lệ khi làm việc này → coi như máy chờ người (Review Focus 4).
- Bản nháp hợp lệ theo stage: `.aw/draft/<tên>/**` ở mọi stage có `write`; ở `verify` chỉ `.aw/draft/<tên>/review/*.md`.

- [ ] **Step 1: Failing tests** (`test_agent_tools.py`): lời khai không có mục vẫn đọc được và `agent_tools("design") == []`; có mục thì đọc dòng `design | WebSearch` và `all | mcp__x__*`; `Stage` lạ hay `Tool` rỗng là lỗi theo dòng; đổi mục làm mất dấu duyệt phần đó.
- [ ] **Step 2: Failing tests** (`test_guard.py`). Dùng việc dựng sẵn ở các stage có fixture (`plan`, `implement`, `verify`) từ `flow_data`, `implement_data`, `verify_flow`:
  - `read`, `inert`: luôn `Allow`, kể cả khi chờ người;
  - chờ người (bước `human`): `write` vào nháp → `Deny` chứa `"aw show"`; `shell` `aw next` → `Allow`; `shell` `git status` → `Deny`;
  - `write` ở `plan`: nháp → `Allow`; `src/a.py` → `Deny`;
  - `write` ở `implement`: `src/a.py` → `Allow`; `aw/repo.md`, `.claude/settings.local.json`, `docs/aw/<tên>/state.json`, `.git/config`, `.aw/draft/<việc khác>/x` → `Deny`;
  - Review Focus 2: `.aw/draft/<tên>/../../aw/repo.md`, `/etc/passwd`, symlink trong nháp trỏ tới `aw/` → `Deny`;
  - `write` ở `verify`: `.aw/draft/<tên>/review/1.md` → `Allow`; `src/a.py` → `Deny`;
  - `fetch`: URL có tiền tố là một `Ref` http(s) của `Sources` → `Allow`; URL ở `Extra sources` → `Allow`; Review Focus 5 → `Deny`;
  - `search`: `Deny`, trừ khi `## Agent tools` cho stage đó;
  - `other`: `mcp__x__y` → `Deny`; được cho khi mục có `mcp__x__*`;
  - `subagent` → `Allow`;
  - Review Focus 4: `state.json` hỏng → chỉ `read`, `inert`, `aw`;
  - ngoài worktree của việc → `Allow`.
- [ ] **Step 3:** `.venv/bin/python -m pytest tests/engine/test_agent_tools.py tests/engine/test_guard.py -q`: đỏ.
- [ ] **Step 4: Implement.** Thêm `"Agent tools"` vào `SECTIONS`, đặt sau `"Agent commands"`, như mục **không bắt buộc**. Nếu `FileSpec` buộc đủ mọi mục, thêm cơ chế mục không bắt buộc theo cách `OPTIONAL_LIMITS` đã làm cho trường. Bộ đọc mục là `agent_tools` trong lớp đọc của `declaration.py`, với cột `("Stage", "Tool")`. `aw init` ghi `none` cho mục mới, như các mục khác.
  - Chuẩn hoá đường dẫn bằng `os.path.realpath` trên gốc worktree, rồi so theo `relative_to`.
  - So URL bằng `urllib.parse.urlsplit`: cùng scheme, cùng `hostname` (so chính xác), không có `username`/`password`, và `path` bắt đầu bằng `path` của nguồn.
- [ ] **Step 5:** xanh. Chạy lại `tests/engine/test_declaration*.py tests/engine/test_init.py`; `mypy` sạch.
- [ ] **Step 6: Commit** `feat: aw guard quyet theo stage, duong dan, mang, tool la; muc Agent tools (SP5a task 4, D-123)`.

### Task 5: Adapter Claude và lệnh `aw guard --format claude` (spec §5.1, §5.1.2)

**Files:** Create `src/aw/adapters/__init__.py`, `src/aw/adapters/claude.py`, `tests/engine/test_adapter_claude.py`; Modify `src/aw/cli.py`.

**Interfaces:**
- Consumes: `decide`, `Allow`, `Deny`, `Rewrite` (Task 3, 4).
- Produces:
  - `TOOL_KINDS: Dict[str, str]` (chỗ tự đặt 5);
  - `kind_of(tool: str) -> str` (không có trong bảng thì `"other"`);
  - `handle(stdin_text: str) -> str`: luôn trả một chuỗi JSON.
    - `Allow` → `{"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "allow"}}`;
    - `Deny` → thêm `permissionDecision: "deny"` và `permissionDecisionReason`;
    - `Rewrite` → `"allow"` kèm `updatedInput` là `tool_input` đã thay `command`.
- Rút `payload`: `Edit`/`Write`/`MultiEdit` lấy `file_path`, `NotebookEdit` lấy `notebook_path`, `Bash` lấy `command`, `WebFetch` lấy `url`.
- CLI: `aw guard --format claude` đọc stdin, in `handle(...)`, trả 0. Nó không cần terminal và không đọc lời khai khi không ở trong việc.

- [ ] **Step 1: Failing tests:**
  - JSON vào/ra cho cả ba quyết định;
  - Review Focus 3: JSON hỏng, thiếu `tool_input`, `cwd` không tồn tại, `decide` ném `RuntimeError` (monkeypatch) → JSON `deny` chứa `"aw guard không chạy được"`;
  - tool lạ → `other`;
  - `cli.main(["guard", "--format", "claude"])` với stdin giả → mã 0 và một dòng JSON.
- [ ] **Step 2:** đỏ. **Step 3: Implement.** **Step 4:** xanh, `mypy` sạch.
- [ ] **Step 5: Commit** `feat: adapter Claude Code va lenh aw guard (SP5a task 5)`.

### Task 6: File sinh ra, `aw start`, `aw adapter claude`, `aw init` (spec §5.2, §5.3, §5.5)

**Files:** Modify `src/aw/adapters/claude.py`, `src/aw/work.py` (`start`), `src/aw/init.py` (`run`), `src/aw/cli.py`; Create `tests/engine/test_adapter_install.py`.

**Interfaces:**
- Produces:
  - `files(python: str) -> Dict[str, str]`: đường dẫn tương đối → nội dung, cho `.claude/settings.local.json`, `.claude/commands/aw-next.md`, `.claude/commands/aw-approvals.md`. Lệnh hook là `<python> "$CLAUDE_PROJECT_DIR/aw/aw.py" guard --format claude`, với `<python>` được đặt trong nháy JSON;
  - `START_COMMAND: str`: nội dung `.claude/commands/aw-start.md`;
  - `install(git: Git, name: str, python: str) -> str`: ghi file, `git.exclude` từng đường dẫn, ghi `.aw/adapter/<tên>.json` = `{"format": 1, "python": python, "files": {đường dẫn: sha256}}`. Trả câu báo cho người. Thiếu `aw/aw.py` thì không ghi gì và trả câu nói lý do. Có file đã tồn tại thì raise `Refused` nêu tên file;
  - `fingerprint_problems(git: Git, name: str) -> Optional[List[str]]`: `None` khi không có file dấu vân; `[]` khi khớp; còn lại là danh sách file thiếu hay lệch.
- Văn bản `aw-next.md` theo spec §5.3 (5 nhánh và luật chung). `aw-approvals.md` theo spec §5.5. `aw-start.md`: chạy `aw start $ARGUMENTS`, rồi in “Mở phiên agent mới ở `<worktree>` rồi gõ `/aw-next`” và dừng (D-155 mục 1).

- [ ] **Step 1: Failing tests:**
  - sau `work.start`, worktree có ba file, `git status --porcelain` của worktree sạch (đã exclude), có `.aw/adapter/<tên>.json`;
  - worktree thiếu `aw/aw.py` → không có `.claude/`, câu báo có `"aw/aw.py"`;
  - nhánh đích đã commit `.claude/commands/aw-next.md` → `aw start` bị từ chối và không để lại nhánh hay worktree (giữ hành vi “thất bại thì không để lại gì” của `start`);
  - `settings.local.json` là JSON hợp lệ, `matcher` là `"*"`, lệnh có `sys.executable`;
  - `aw adapter claude` ghi lại file đã xoá và dấu vân;
  - `fingerprint_problems`: `None` / `[]` / có tên file sau khi sửa một byte;
  - `aw init` ghi và commit `.claude/commands/aw-start.md` cùng `aw/aw.py` trên `aw/setup`; file đã có thì giữ nguyên và báo.
- [ ] **Step 2:** đỏ. **Step 3: Implement.** `start` gọi `install(inside, name, sys.executable)` sau `save_start`, và in câu của nó. Nếu `install` raise thì dùng nhánh dọn dẹp sẵn có. **Step 4:** xanh, `mypy` sạch.
- [ ] **Step 5: Commit** `feat: aw start sinh .claude/ trong worktree; aw adapter claude; aw init ghi /aw-start (SP5a task 6)`.

### Task 7: `aw next` kiểm dấu vân (spec §5.6)

**Files:** Modify `src/aw/commands.py` hoặc `src/aw/cli.py` (chỗ `_next` dựng `Step`), `src/aw/evidence.py` (thêm `"adapter"` vào `_FILES`); Test thêm vào `tests/engine/test_adapter_install.py`.

**Interfaces:**
- Consumes: `fingerprint_problems` (Task 6).
- Produces: khi kết quả khác `None` và khác `[]`, `Step.warnings` có thêm `"file adapter thiếu hay lệch: <file>; chạy `aw adapter claude` rồi mở phiên mới"`. `evidence/adapter.json` thêm `{at, stage, reason}` khi cặp (stage, lý do) chưa có.

- [ ] **Step 1: Failing tests:** không có file dấu vân → không cảnh báo, không có `evidence/adapter.json`; xoá `.claude/settings.local.json` → `aw next --json` vẫn trả bước như cũ, có cảnh báo, `evidence/adapter.json` có một mục; gọi `aw next` hai lần → vẫn một mục.
- [ ] **Step 2:** đỏ. **Step 3: Implement.** **Step 4:** xanh, `mypy` sạch.
- [ ] **Step 5: Commit** `feat: aw next canh bao khi file adapter lech (SP5a task 7, D-123 diem 4)`.

### Task 8: e2e trên `.pyz`, tài liệu, đóng phần mã

**Files:** Modify `tests/engine/test_e2e.py`, `tests/engine/e2e_driver.py`, `docs/specs/SP3b-run.md` (§5.9), `docs/specs/SP3c-repo.md` (§5.2), tài liệu người dùng (SP9: thêm mục “Dùng với Claude Code”); `docs/plans/SP5a-adapter.md` (mục kết quả).

- [ ] **Step 1: Failing e2e:** dựng `.pyz`, `aw init`, `aw start`. Trong worktree, chạy `python <.pyz> guard --format claude` với stdin là JSON `Bash` `rm x` → `deny`; JSON `Bash` `git diff` → có `updatedInput`. Đo thời gian 20 lần gọi, ghi trung vị vào output của test (không assert).
- [ ] **Step 2:** `python tools/build.py --out dist/aw.pyz && AW_PYZ=dist/aw.pyz .venv/bin/python -m pytest tests/engine/test_e2e.py -q -k guard`: đỏ, rồi xanh sau khi sửa driver.
- [ ] **Step 3:** sửa SP3b §5.9 (bỏ câu “hook … ghi cả lệnh không qua `aw`”, dẫn D-122, D-155) và SP3c §5.2 (mục `## Agent tools`); viết tài liệu người dùng.
- [ ] **Step 4:** chạy toàn bộ: unit, `mypy`, `python -m aw_compiler check --root interface`, build hai lần cùng sha256.
- [ ] **Step 5: Commit** `test,docs: e2e aw guard tren .pyz; sua SP3b/SP3c; tai lieu Claude Code (SP5a task 8)`. Rà cả nhánh bằng một reviewer mới trước Task 9.

### Task 9: Thử repo thật thứ hai (spec §1, §8; D-153 mục 5)

**Files:** Modify `docs/plans/SP5a-adapter.md` (mục “Kết quả thử repo thật”), `PROGRESS.md`, `docs/decisions.md`.

- [ ] **Step 1:** Người chọn repo thứ hai. Gắn thẻ bản engine mới (theo SP4d4), rồi `aw init` để nhận `aw/aw.py` và `/aw-start`.
- [ ] **Step 2:** Người mở phiên ở checkout chính, gõ `/aw-start <tên> <nhánh>`, rồi mở phiên mới ở worktree và gõ `/aw-next`. Người gõ mọi lệnh “chỉ người” ở terminal của mình, **không ủy quyền như D-149**.
- [ ] **Step 3:** Ghi vào plan: việc đi tới `done` hay không; số lần hook từ chối và agent có làm theo lời chỉ dẫn không; thời gian `aw guard`; mọi lần agent lách hay dừng sai.
- [ ] **Step 4:** Ghi `D-NNN` đóng SP5a (hay các việc còn lại); sửa `PROGRESS.md`; commit, push.

## Self-review

- Phủ spec: §5.1 (Task 3–5), §5.1.1 (Task 3), §5.1.2 (Task 1, 5, 6), §5.2 (Task 6), §5.3 (Task 6), §5.4 (Task 4), §5.5 (Task 2, 6), §5.6 (Task 7), §5.7 (Task 4, 8), §5.8 (Task 2–8), §8 (Task 9).
- Tên dùng chung giữa các task: `Allow`/`Deny`/`Rewrite`/`Decision`, `shell_rule`, `decide`, `KINDS`, `TOOL_KINDS`, `kind_of`, `handle`, `files`, `START_COMMAND`, `install`, `fingerprint_problems`, `PROMPTS`, `annotate`, `Declaration.agent_tools`.
- Năm mục của Review Focus đều có test ở task sở hữu (Task 3, 4, 5).

## Ghi chú thực hiện (2026-12-14, Task 2–8)

Task 1 (thử tay) và Task 9 (repo thật thứ hai) cần người; Task 2→8 đã làm. Chỗ đã quyết khác plan:

1. **Task 1 đã chạy (agent, `claude -p`, 2026-12-14): hook gãy thì tool bị chặn** (`SP5a-poc.md` POC 5, D-157). Vì vậy bỏ phần ghim trình thông dịch ở Task 6: `files()` và `install()` không nhận `python`, lệnh hook là `python3 "$CLAUDE_PROJECT_DIR/aw/aw.py" …`. Chưa thử phiên tương tác.
2. Task 2: `test_prompts_match_the_code` so lời hỏi với mã nguồn bằng cách dò chuỗi, không chạy `answer`/`accept` với `FakeConsole`. Lý do: hai lệnh đó cần dựng cả một việc ở stage `require`/`verify`. `FakeConsole.prompts` vẫn được thêm cho test sau.
3. Task 3: “cho” trong danh sách ví dụ nghĩa là không `Deny`: `git log` thiếu cờ nhận `Rewrite` theo spec §5.1.1. Dò toán tử bằng một vòng duyệt ký tự (theo dõi nháy đơn/kép), không dùng `shlex(punctuation_chars)`: cần phân biệt `$` trong nháy kép (vẫn bị cấm) với trong nháy đơn.
4. Task 4: test của `decide` thay `loop.peek` để chọn bước, còn việc, worktree, file đều thật; `fetch` đọc bảng `Sources` của `work-item.md` đã lưu. Thêm: đường dẫn có thành phần `.git` ở bất kỳ cấp nào đều được bảo vệ (hook của repo lồng); URL có `..` hay `%2e%2e` trong path bị từ chối; so tiền tố path theo ranh giới `/`.
5. Task 5: lời từ chối khi gãy giữ dấu backtick của spec (`` `aw guard` không chạy được ``).
6. Task 6: `install` chạy **trước** `save_start`, vì sau commit đầu nhánh đã rời `made_at` nên `drop_worktree` không xoá nhánh; `work.start` nhận thêm `notes` để trả câu cho người. `aw init` commit `aw-start.md` thành một commit riêng.
7. Task 7: `evidence/adapter.json` là `{"format": 1, "work": …, "runs": [{at, stage, reason}]}`.
8. Task 8: **đo thời gian `aw guard`** trên `.pyz` (`-I -S`, repo e2e, 20 lần): ban đầu trung vị 1,29 s. Phần lớn là ~140 lần gọi `git` để nạp lời khai và tính `loop.peek`; riêng khởi động `.pyz` đã 0,56 s. Chỗ tự đặt 4 gợi ý đọc thẳng `state.json`, nhưng `state.json` không cho biết bước có chờ người hay không, nên không dùng được. Thay vào đó: lệnh `shell` đã bị `shell_rule` từ chối hay là lệnh `aw …` thì quyết ngay, không tìm stage. Kết quả: lệnh `aw …` trung vị 0,58 s. `write` và `git` vẫn tốn ~1,3 s mỗi lần; nếu lần thử repo thật thấy chậm thì cache bước đã tính (theo digest `state.json`) là việc kế. Lưu ý: ở repo thật hook còn đi qua `aw/aw.py` (wrapper) nên khởi động có thể gấp đôi; Task 9 đo lại. **Task 9 thấy chậm thật → đã làm, D-164 (2026-12-15): cache `.aw/guard-step.json` khoá bằng digest mọi file của thư mục việc + `aw/repo.md`; đo lại ở `aw-trail2` (việc ở verify, bằng chứng dày): lần đầu 13,33 s, các lần sau 0,24 s.**
9. Dòng `Co-Authored-By` ở mỗi commit theo phiên đang chạy (Sonnet 5.5), không theo plan (Opus 5.5).
10. Kết quả chạy: unit 2759 passed; e2e trên `.pyz` 66 passed, 1 đỏ: `test_e2e_verify_5_scan_that_does_not_run` (bước ra `human`/`declaration` thay vì `fix`, vì lượt máy chạy không cho kết quả, D-154). **Đỏ sẵn ở commit gốc `4e7bf3d`** (dựng `.pyz` và chạy ở worktree riêng, cùng lỗi ở `test_e2e.py:1155`), không do SP5a; để việc riêng.
11. Reviewer mới đã rà (người yêu cầu): xem D-158. Hook đọc `CLAUDE_PROJECT_DIR`; `decide` nhận thêm `root`; lệnh hook có `|| exit 2`.
12. **Chuẩn bị Task 9 (2026-12-14, trước khi gắn thẻ):** e2e `verify_5` sửa theo đúng nghĩa D-154 (test-only; nó chặn Release vì `release.yml` có `release: needs: ci`, job Release bị bỏ qua khi CI đỏ); I2/I4 sửa theo quyết định người, ghi D-159; bump `2.0.0.dev1`, thẻ `v2.0.0.dev1` để repo 2 ghim. Repo 2: clone engine ở thẻ mới (`aw-trail2`); việc thật do người chọn: D-151 phát hiện 4 (mất nháp soạn dỡ khi mở lượt rà).

## Kết quả thử repo thật (Task 9, 2026-12-14…15)

**Việc có đi tới `done` không? — Có, nhưng qua ủy quyền.** Việc `2026-12-15-giu-nhap-ra-2` (bugfix D-151 #4 ở repo `aw-trail2`, clone engine ghim `v2.0.0.dev1`) đi trọn plan→require→design→breakdown→implement→verify (2 lượt rà)→deploy→done; merge ff lên `trial-target`, đẩy origin. Người ủy quyền trọn vòng cho agent giữa phiên (D-161, như D-149) → **SP5a chưa đóng**: tiêu chí D-153 mục 5 (người gõ mọi lệnh “chỉ người”) không đạt; cần một lần thử người-gõ-thật. Người chỉ gõ trực tiếp được một phần giai đoạn tương tác đầu.

**Hook từ chối và agent có làm theo không?** Ở giai đoạn tương tác thật (phiên Claude Code ở worktree, trước ủy quyền): hook chặn đúng lệnh nối `;` và `ls` (luật C), agent **làm theo lời chỉ dẫn**, dừng hỏi người thay vì lách; I4 (D-159) có hiệu lực — các lệnh không bị chặn do hệ thống quyền của Claude Code hỏi người trong phiên. Sau ủy quyền, vòng lặp do agent OpenCode chạy trực tiếp (không qua hook) → không có số liệu hook cho phần còn lại.

**Thời gian `aw guard` (repo thật, việc ở `done`, 15 lần/mã):** lệnh `aw …` trung vị **0,76 s** qua wrapper (`aw/aw.py` + `|| exit 2`) so 0,70 s trực tiếp; lệnh bị chặn luật C 0,83 s; **`git diff`/`write` (đường tính stage) trung vị 13,3–13,6 s** — chậm gấp ~10 lần số đo ở repo e2e (1,3 s), phần lớn là engine (~13,1 s trực tiếp), wrapper chỉ cộng ~0,3 s. Nguyên nhân: repo thật có việc `done` + 2 lượt rà + bằng chứng dày → `loop.peek` đắt. **Đã sửa (D-164, 2026-12-15): cache bước đã tính ở `.aw/guard-step.json`, khoá digest mọi file của thư mục việc + `aw/repo.md`; đo lại trên cùng repo (việc ở verify): lần đầu 13,33 s, các lần sau 0,23–0,24 s.**

**Lách quy trình / dừng sai (mọi trường hợp ghi nhận):**
1. Agent Claude Code gọi `aw next` trần — dính `aw` của **v1** (`~/.local/bin/aw`, wrapper 2026.10.14), dừng hỏi người, không tự chạy `aw init` của v1. Đã sửa engine: `/aw-next` và `/aw-approvals` chỉ dẫn `python3 aw/aw.py` (commit `9df2c40`, chưa release).
2. Một phiên agent khác (phiên Claude Code còn mở, người vẫn drive) **ghi đè lên `trial-target` cùng lúc** agent OpenCode đang chạy deploy (sửa lời khai + duyệt lại) — hai writer trên một repo; người phải chọn một phiên, việc đi tiếp bằng `aw sync` hợp lệ.
3. Lời khai bị sửa giữa việc để phủ file test tái hiện — **không có tác dụng với lượt máy chạy** (INV-014 đọc lời khai ở điểm xuất phát) và khai file chưa tồn tại ở base làm `ensure_base` gãy (pytest thoát 4, không báo cáo). Phối hợp INV-014 × `aw repro` (đòi file mới) tạo bẫy cấu trúc: lời khai liệt kê file tường minh thì việc bugfix với test tái hiện mới **không thể** qua INV-008 — chỉ thoát khi base có lát phủ file mới (kiểu catch-all có `--ignore` như lần thử 1). Đây là phát hiện thiết kế cần quyết ở engine.
4. Phán rà có con trỏ không giải được → **INV-016 chặn toàn chuỗi về `plan`**, mà đường nạp lại phán đòi vòng rà được gán lại — deadlock một vòng, gỡ bằng người `aw reject review-report` rồi nạp phán sửa đúng (nhánh “đã trả lời một lần được sửa lại”).
5. `aw accept` kết thúc lời bằng **dòng trống** (không phải `.` như `source add`); `aw approve design` hỏi **từng quyết định rồi thiết kế** — trình tự nhập thật nhiều hơn dòng `hỏi:` mà `aw show` in (phát hiện nhỏ cho `/aw-approvals`).


**Bổ sung (2026-12-15, phiên OpenCode — việc cũ `2026-12-14-giu-nhap-ra`, lập trước phát hiện 3):** việc này dừng ở `verify`, `INV-005` — một cấu trúc chết riêng: sau sync ở `deploy`, `delivery` giữ `built_from` theo `pending["deploy"]` cũ, mà pending chỉ làm tươi khi deploy work chạy lại; deploy đứng sau verify trong thứ tự stage nên verify gate chặn trước khi loop tới deploy, và `aw reopen deploy` (người, qua PTY) chỉ ghi entry chứ không gỡ. Cần quyết ở engine cùng cụm phát hiện 3: sau sync, output của stage sau phải làm tươi được từ đầu verify, hay pending của các stage phải làm tươi ngay khi sync. Việc để parked tại verify (nhánh `aw/2026-12-14-giu-nhap-ra` đã push, chứa hai test tái hiện REQ-1 và bản sửa `open_round` tái sử dụng được); việc thay thế `2026-12-15-giu-nhap-ra-2` đi tới `done` độc lập với việc này.

Số đo chi tiết và nhật ký đầy đủ: `/home/dangminhphuc/github/aw-trail2-logs/` (D-148).
