# SP4a — Nền engine: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `aw.pyz` đi được `init` → duyệt lời khai → `start` → `plan` được duyệt → `require` được duyệt → `next` nói `design` chưa làm, trên Linux, macOS, Windows.

**Architecture:** Package `aw` theo thành phần của spec §5.1. Khuôn mỗi file khai một lần trong `aw.formats`; mọi lần ghi đi qua một đường lưu (kiểm khuôn → quét → ghi → `state.json` → commit); `aw.loop` suy bước kế từ file và dấu duyệt, hỏi sổ đăng ký checker, agent chấm và người theo thứ tự đó.

**Tech Stack:** Python ≥ 3.9, chỉ thư viện chuẩn; `git`; pytest, mypy `--strict`; GitHub Actions.

**Spec:** `docs/specs/SP4a-core.md` (D-088). Khuôn dữ liệu: `docs/specs/SP3a-data.md` §5. Vòng chạy: `docs/specs/SP3b-run.md` §5. Repo đích: `docs/specs/SP3c-repo.md` §5. Người làm đọc cả bốn.

## Global Constraints

- Mọi module mở đầu `from __future__ import annotations`; không `match`, không `slots=`/`kw_only=`, không `X | Y` ngoài chú thích kiểu. CI chạy Python 3.9.
- `src/` chỉ import thư viện chuẩn. `mypy --strict` sạch trên `src/`, `tests/`, `tools/`.
- Hành vi `aw_compiler` không đổi: `pytest tests/compiler` đạt ở mọi task.
- File engine ghi: UTF-8 không BOM, LF, một dòng mới cuối; đường dẫn trong dữ liệu dùng `/`; JSON `sort_keys=True, ensure_ascii=False, indent=2`.
- Dấu vân tay: `sha256:<hex>` của nội dung đã chuẩn hoá (spec 3a §5.2).
- Gọi tiến trình: danh sách tham số, không `shell=True`.
- Thông báo cho người và agent bằng tiếng Việt; heading, trường, mã, giá trị tiếng Anh. Không thông báo nào chứa giá trị secret.
- Mã thoát: `0` xong; `1` không đạt hay bị từ chối; `2` gọi lệnh sai.
- Không biến môi trường, cờ hay file cấu hình nào đổi hành vi của `console` hay bộ quét.
- Lệnh chạy test: `.venv/bin/pytest`, `.venv/bin/mypy`.
- Commit sau mỗi task: `feat(aw): …` kèm dòng ghi công của phiên; sửa `PROGRESS.md` mục Bước tiếp theo; push `v2`.

## Review Focus

1. Checkout có CRLF (Windows `autocrlf`) — dấu duyệt và dấu vân tay vẫn khớp (test ở Task 5).
2. Thư mục repo có dấu cách hay chữ có dấu — `start`, `save`, lệnh chấm chạy được (Task 7).
3. Máy không đặt `git config user.name` — lệnh duyệt từ chối, nói cách đặt, không ghi gì (Task 6).
4. Đứt giữa lúc lưu (commit hỏng, hết đĩa) — không có file ghi dở; chạy lại `save` được (Task 5).
5. Lệnh chấm in chữ ngoài JSON, byte không phải UTF-8 hay treo — bước `session`, không traceback (Task 9).

## File Structure

```
src/aw/__init__.py        __version__ = "2.0.0.dev0"
src/aw/__main__.py        kiểm Python ≥ 3.9 rồi gọi cli.main (console thật)
src/aw/markdown.py        bộ đọc khối dùng chung (chuyển từ aw_compiler)
src/aw/contract.py        Contract
src/aw/git.py             Git
src/aw/console.py         Console, TtyConsole
src/aw/secrets.py         scan_secrets, redact_source, mask_pii
src/aw/formats/           schema.py (khai kiểu), read.py (đọc, kiểm), scaffold.py, work_item.py, requirements.py, declaration.py
src/aw/text.py            normalise, digest, parts
src/aw/state.py           State (state.json)
src/aw/store.py           đường lưu, commit
src/aw/approvals.py       bản ghi dấu, trường †
src/aw/declaration.py     đọc lời khai, duyệt theo phần
src/aw/init.py            aw init
src/aw/work.py            start, source add, status
src/aw/pointers.py        resolve
src/aw/checks/            registry.py, plan.py, require.py, invariants.py
src/aw/judge.py           gói chấm, chạy lệnh, nhận kết quả
src/aw/loop.py            next, reopen, continue
src/aw/packages.py        chữ cho agent và người
src/aw/cli.py             tham số, mã thoát
tools/build.py            dựng dist/aw.pyz
tests/engine/             conftest.py + một file test mỗi module + test_e2e.py
```

---

### Task 1: Bộ đọc Markdown dùng chung, thêm khối trích

**Files:** Create `src/aw/__init__.py`, `src/aw/markdown.py`, `tests/engine/__init__.py` nếu cần cho mypy, `tests/engine/test_markdown.py`; Modify `src/aw_compiler/markdown.py`, `pyproject.toml` (tên dự án `aw`).

**Interfaces — Produces:**
- Các dataclass khối hiện có (`Heading`, `Table`, `ListItem`, `Paragraph`, `CodeBlock`, `Section`), thêm `Quote(text: str, line: int, end_line: int)` — `text` là các dòng đã bỏ `> ` / `>`.
- `LexError(code: str, line: int, detail: str)`
- `lex_blocks(text: str, quotes: bool = False) -> Tuple[List[Block], List[LexError]]`; `split_sections`, `prose_text` giữ nguyên.
- `aw_compiler.markdown.lex(text, path)` giữ chữ ký, gọi `lex_blocks(text, quotes=False)` và đổi `LexError` thành `Diagnostic`.

- [ ] **Step 1: Test**

```python
def test_quote_block_keeps_headings_inside():
    blocks, errs = lex_blocks("## P1\n> # not a heading\n>\n> - item\n", quotes=True)
    assert errs == []
    assert [type(b).__name__ for b in blocks] == ["Heading", "Quote"]
    assert blocks[1].text == "# not a heading\n\n- item"

def test_quotes_off_is_old_behaviour():
    blocks, _ = lex_blocks("> a\n")
    assert type(blocks[0]).__name__ == "Paragraph"
```

- [ ] **Step 2:** `.venv/bin/pytest tests/engine/test_markdown.py` → FAIL (chưa có module).
- [ ] **Step 3:** Chuyển lexer sang `aw.markdown`; khi `quotes=True`, dòng mở bằng `>` gom thành một `Quote` và `_starts_block` coi nó là mở khối.
- [ ] **Step 4:** `.venv/bin/pytest && .venv/bin/mypy` → mọi test đạt, mypy sạch.
- [ ] **Step 5:** Commit `feat(aw): bộ đọc Markdown dùng chung, khối trích`.

### Task 2: Khung CLI, hợp đồng, build tái lập, CI

**Files:** Create `src/aw/__main__.py`, `src/aw/contract.py`, `src/aw/cli.py`, `tools/build.py`, `tests/engine/test_build.py`; Modify `.github/workflows/compiler.yml` (đổi tên `ci.yml`), `.gitattributes` (`src/** text eol=lf`, `tools/** text eol=lf`), `pyproject.toml` (mypy `files` thêm `tools`).

**Interfaces — Produces:**
- `Contract` với `.stage(id) -> Mapping[str, Any]`, `.stage_ids() -> List[str]`, `.capabilities(stage_id) -> List[Mapping]`, `.invariants() -> List[Mapping]`, `.job_types() -> List[str]`, `.data: Dict[str, Any]`.
- `load_contract() -> Contract`: đọc `aw/contract.json` trong gói nếu có (qua `importlib.resources`/`pkgutil.get_data`), không thì biên dịch `interface/` cạnh mã nguồn bằng `aw_compiler`.
- `cli.main(argv: Optional[List[str]] = None, console: Optional[Console] = None) -> int` (kiểu `Console` thêm ở Task 3; task này chưa có tham số đó). Lệnh `--version` in `__version__`. Lệnh của 3b, 3c chưa thuộc 4a (`task`, `run`, `sync`, `comment`, `import`, `knowledge`) thoát 1 với `chưa làm, thuộc lát SP4b|SP4c`.
- `tools/build.py [--out dist/aw.pyz]`: chạy kiểm interface (lỗi thì thoát 1), ghi zip `ZIP_STORED`, mục xếp theo tên, `date_time=(1980,1,1,0,0,0)`, quyền cố định, dòng đầu `#!/usr/bin/env python3\n`; gồm `aw/**/*.py`, `aw_compiler/**/*.py`, `aw/contract.json`, `__main__.py`.

- [ ] **Step 1: Test**

```python
def test_build_is_reproducible(tmp_path):
    a, b = build(tmp_path / "a.pyz"), build(tmp_path / "b.pyz")
    assert a.read_bytes() == b.read_bytes()

def test_pyz_runs_without_source(tmp_path):
    out = run_python([str(build(tmp_path / "aw.pyz")), "--version"], cwd=tmp_path, isolated=True)
    assert out.stdout.strip() == aw.__version__

def test_later_command_is_refused(capsys):
    assert main(["sync"]) == 1
    assert "SP4c" in capsys.readouterr().err

def test_contract_has_eight_stages_from_pyz_and_source():
    assert load_contract().stage_ids()[:2] == ["plan", "require"]
```

- [ ] **Step 2:** Chạy → FAIL.
- [ ] **Step 3:** Viết các module và script. `isolated=True` chạy `python -I` để chắc không lấy mã nguồn.
- [ ] **Step 4:** `pytest`, `mypy` sạch. CI: ma trận `ubuntu-24.04`, `macos-latest`, `windows-latest` × `3.9`, `3.x`; bước: test, mypy, `aw_compiler check`, build hai lần so `sha256`, chạy `aw.pyz --version`. Bản Python 3.9 không có trên một runner thì ghim runner khác và ghi chú tại chỗ như workflow hiện tại.
- [ ] **Step 5:** Commit, push, xem CI xanh bằng `gh run watch`; đỏ thì sửa trong task này.

### Task 3: `git` và `console`

**Files:** Create `src/aw/git.py`, `src/aw/console.py`, `tests/engine/conftest.py`, `tests/engine/test_git.py`, `tests/engine/test_console.py`.

**Interfaces — Produces:**
- `class Git(root: Path)`: `run(*args) -> str` (lỗi ném `GitError`), `head(ref) -> Optional[str]`, `show(ref, path) -> Optional[bytes]`, `ls(ref, prefix) -> List[str]`, `branches(pattern) -> List[str]`, `dirty() -> List[str]` (đường dẫn đổi hay chưa theo dõi, bỏ `.aw/`), `commit(paths: Sequence[str], message: str) -> str` (chỉ đúng các path đó), `user() -> Optional[Tuple[str, str]]`, `add_worktree(path, branch, start)`, `exclude(pattern)` (ghi `.git/info/exclude` chung, không trùng).
- `class Console(Protocol)`: `interactive() -> bool`, `write(text: str)`, `ask(prompt: str) -> str`.
- `TtyConsole`: `interactive()` = `sys.stdin.isatty() and sys.stdout.isatty()`.
- `cli.main` thêm tham số `console` (mặc định `TtyConsole()`).
- `require_human(console) -> None`: ném `Refused("lệnh này chỉ chạy trong terminal tương tác của bạn")` khi không tương tác.
- Fixtures trong `conftest.py`: `repo: Git` (repo tạm đã có một commit, user cấu hình), `FakeConsole(answers: List[str], interactive=True)` ghi lại `output`.

- [ ] **Step 1: Test**

```python
def test_commit_only_named_paths(repo): ...      # tạo a, b; commit(["a"]) → dirty() == ["b"]
def test_require_human_refuses_pipe():
    with pytest.raises(Refused): require_human(FakeConsole([], interactive=False))

@pytest.mark.skipif(os.name == "nt", reason="pty chỉ có trên POSIX")
def test_tty_console_true_under_pty_false_under_pipe(): ...
    # chạy tiến trình con in TtyConsole().interactive() qua pty.openpty() → "True"; qua PIPE → "False"
```

- [ ] **Step 2–4:** FAIL → viết → `pytest`, `mypy` sạch.
- [ ] **Step 5:** Commit.

### Task 4: Quét secret và che dữ liệu cá nhân

**Files:** Create `src/aw/secrets.py`, `tests/engine/test_secrets.py`.

**Interfaces — Produces:**
- `SecretHit(line: int, kind: str)`; `scan_secrets(text: str) -> List[SecretHit]`. `kind`: `private-key`, `aws`, `github`, `slack`, `google`, `stripe`, `jwt`, `url-password`, `assignment`.
- `DEFAULT_PII: Tuple[str, ...]` = `("default",)` mở thành: email, điện thoại VN (`(?:\+84|\b0)(?:[ .-]?\d){9}\b`), `\b\d{12}\b`, thẻ 13–19 chữ số qua Luhn.
- `mask_pii(text: str, patterns: Sequence[str], enabled: bool) -> str`: khớp mẫu và `{{pii: …}}` thành `[redacted: pii]`; `enabled=False` chỉ bỏ cặp `{{pii: }}` giữ chữ.

Quy tắc phép gán (spec §5.4): tên chứa `password|passwd|secret|token|api_?key` (không phân biệt hoa thường), sau `=` hay `:`, giá trị ≥ 8 ký tự không khoảng trắng, entropy Shannon ≥ 3.0 bit/ký tự, trừ giá trị mở bằng `<`, `${`, `[redacted`, hay toàn `*`.

- [ ] **Step 1: Test** — bảng `parametrize` đạt/không đạt cho từng `kind`, chuỗi giả **ghép lúc chạy** (`"ghp_" + "a1B2" * 9`). Thêm:

```python
def test_placeholder_not_flagged(): assert scan_secrets("password = ${DB_PASSWORD}\n") == []
def test_low_entropy_not_flagged(): assert scan_secrets("token: aaaaaaaaaaaa\n") == []
def test_hit_has_no_value(): assert "a1B2" not in repr(scan_secrets(fake_github()))
def test_luhn(): assert mask_pii("4111 1111 1111 1111", ["default"], True) == "[redacted: pii]"
def test_agent_mark_masked(): assert mask_pii("gọi {{pii: anh Nam}} nhé", [], True) == "gọi [redacted: pii] nhé"
```

- [ ] **Step 2–4:** FAIL → viết → đạt.
- [ ] **Step 5:** Commit.

### Task 5: Khuôn artifact, dấu vân tay, đường lưu

**Files:** Create `src/aw/text.py`, `src/aw/formats/{__init__,schema,read,scaffold,work_item,requirements}.py`, `src/aw/state.py`, `src/aw/store.py`; tests `test_text.py`, `test_formats.py`, `test_store.py`.

**Interfaces — Produces:**
- `text.normalise(raw: bytes) -> str` (spec 3a §5.2); `text.digest(s: str) -> str`; `text.set_digest(items: Mapping[str, str]) -> str` (artifact nhiều file).
- `schema.FieldSpec(name, required=True, values: Optional[Tuple[str,...]]=None, human: bool=False, default: Optional[str]=None)`; `TableSpec(name, columns)`; `ItemSpec(prefix, fields, subsections, body_required)`; `FileSpec(kind, title, head, items, sections)`.
- `read.parse(spec, text, path) -> Tuple[Doc, List[Problem]]`; `Problem(path, line, message)`; `Doc.head: Dict[str,str]`, `Doc.items: List[Item(id, title, fields, subsections, body, line)]`, `Doc.tables: Dict[str, List[Dict[str,str]]]`, `Doc.parts: Dict[str, str]` (phần → digest; khoá `head`, mã mục, tên phần).
- `read.render(doc) -> str` (dùng khi máy ghi trường †, nguồn, `NOTICE`).
- `scaffold.skeleton(spec) -> str` — qua được `parse` chỉ sau khi điền; chỗ trống ghi `TODO`, `parse` báo `TODO` là lỗi.
- Các `FileSpec`: `WORK_ITEM`, `SOURCE`, `REQUIREMENTS`, `OPEN_QUESTIONS`. Chốt theo spec 3a §5.4, với các tên sau (3a chưa đặt):

| File | Tiêu đề | Cột, trường |
|---|---|---|
| work-item | `# Work item` | đầu file `Job type`, `Base`, `Target`; bảng `Sources`: `Source, Kind, Ref, Trust, Replaces`; `NOTICE-n`: trường `Paragraph`, thân |
| source | `# Source <n>` | mục `## P<m>` chỉ gồm một khối trích |
| requirements | `# Requirements` | đầu file `Proposed risk`, `Risk reason`, `Risk`†; `REQ-n`: `Sources`, `Kind` (tuỳ chọn), `Durable`† (`yes`,`no`; mặc định `no`), thân, `### Criteria`; bảng `Out of scope`: `Paragraph, Reason`; `No abuse cases` (văn xuôi hoặc `none`); `ALERT-n`: `Paragraph`, `Resolution`† (mặc định `none`); bảng `Skipped stages`: `Stage, Reason`; `Escaped defect`: `Caused by earlier change`, `Change`, `Missed by`, `Why`, `Proposal` (chỉ `bugfix`) |
| open-questions | `# Open questions` | `Q-n`: `Level`, `Abuse case`, `Assumption`, thân, `Answer`† (mặc định `none`) |

- `State.load(dir)`, `.save()`, thuộc tính `ids`, `artifacts`, `files: Dict[path,digest]`, `reopen: List[Reopen(stage, because, reason, by)]`, `redo`, `failures: Dict[code, {"count": int, "seen": digest}]`, `pending: Dict[stage, built_from]`, `proposed_base`.
- `store.save_files(work: WorkDir, drafts: Mapping[str, str], message: str) -> SaveResult(ok, problems, secrets)`: với từng file: parse → mã mục (mã mới > `ids[prefix]`; mã đã xoá không dùng lại) → trường † bằng giá trị bản ghi (Task 6 cấp hàm `human_values`; task này nhận `Mapping[str,str]`, rỗng nghĩa là mọi † phải bằng mặc định) → quét secret → ghi. Mọi file đạt mới ghi; ghi qua file tạm rồi `os.replace`; cập nhật `state.json`; commit; xoá nháp.
- `store.save_sources(work, drafts: Mapping[int, str], masking) -> ...`: chia nháp thành khối, mỗi khối một `## P<m>`; khối có secret → `> [redacted: secret]`; rồi `mask_pii`; thêm `NOTICE-n` vào nháp `work-item.md` đang lưu cùng.
- `store.tampered(work) -> List[str]`: file trong thư mục việc (trừ `state.json`, `approvals.json`) lệch `State.files`.
- `WorkDir(git, name)`: `.path` = `docs/aw/<name>`, `.draft` = `.aw/draft/<name>`, `.read(rel) -> Optional[str]`, `.version(artifact) -> Optional[str]`.

- [ ] **Step 1: Test** (một test parse đạt cho mỗi `FileSpec`, từ chuỗi mẫu trong test; một test lỗi cho mỗi: thiếu phần, trường lạ, giá trị ngoài tập, mã trùng, chú thích HTML, `TODO`, kèm đúng số dòng)

```python
def test_crlf_and_bom_do_not_change_digest():
    assert digest(normalise(b"\xef\xbb\xbfa \r\nb\r\n")) == digest(normalise(b"a\nb\n"))

def test_source_split_redacts_whole_paragraph(work):
    save_sources(work, {1: "dòng một\n\npassword = " + fake_secret() + "\n"}, MASK_ON)
    src = work.read("sources/1.md")
    assert "## P2\n> [redacted: secret]" in src and fake_secret() not in src
    assert "NOTICE-1" in work.read("work-item.md")

def test_nothing_written_when_one_file_fails(work): ...      # một file đạt + một file hỏng → không file nào, không commit
def test_commit_failure_leaves_no_partial_file(work, monkeypatch): ...  # Git.commit ném lỗi → thư mục như cũ, nháp còn; chạy lại đạt
def test_deleted_id_cannot_be_reused(work): ...
def test_agent_cannot_set_human_field(work): ...             # nháp có "Durable: yes" không bản ghi → problem
def test_hand_edit_is_tampered(work): ...
```

- [ ] **Step 2–4:** FAIL → viết → đạt.
- [ ] **Step 5:** Commit.

### Task 6: Dấu duyệt, lời khai, `aw init`

**Files:** Create `src/aw/approvals.py`, `src/aw/declaration.py`, `src/aw/formats/declaration.py`, `src/aw/init.py`; tests `test_approvals.py`, `test_declaration.py`, `test_init.py`; Modify `src/aw/cli.py` (`init`, `declaration check [--run]`, `approve declaration`).

**Interfaces — Produces:**
- `Record(kind, target, digest, parts, by: {name,email}, at, note, signature=None, extra: dict)` — hình spec 3a §5.7; `approvals.json` = `{"format":1,"work":…,"records":[…]}`.
- `approvals.stamp(console, git, kind, target, digest, parts=None, note=None, extra=None) -> Record` — gọi `require_human`, đòi `git.user()`, hỏi `Gõ yes để ghi dấu: `, trả lời khác `yes` ném `Refused`.
- `approvals.valid(records, target, digest) -> Optional[Record]`; `approvals.human_values(records, doc) -> Dict[str,str]` (khoá `<mã hay head>.<trường>`).
- `declaration.Declaration`: `.job: parsed Doc`, `.commands(stage) -> List[Command(stage, kind, argv_text, report)]`, `.judge: Optional[str]`, `.judge_isolated: Optional[str]`, `.limit(name) -> str`, `.masking() -> (bool, patterns)`, `.sensitive() -> List[str]`, `.engine -> str`.
- `declaration.load_at(git, base: Optional[str], refs: Sequence[str]) -> Loaded(declaration, unapproved_parts)` theo spec 3c §5.5 (bản ở điểm xuất phát; thiếu thì bản đã duyệt mới nhất trong lịch sử `refs`; dấu gom từ `docs/aw/repo/approvals/` ở `base`, `refs`, cây làm việc).
- Khuôn `aw/repo.md`: mục, thứ tự, `default (<giá trị>)` theo spec 3c §5.2–§5.4 và `Judge isolated`; hằng `DEFAULTS` chứa mọi giá trị §5.4. `Signature: Required: yes` → `Refused("chữ ký chưa làm, thuộc lát SP4d")`. `Engine` phiên bản khác `__version__` → `Refused`.
- `init.run(git) -> List[str]` (việc người cần làm tiếp): nhánh `aw/setup`, ghi `aw/repo.md` nếu chưa có, `exclude(".aw/")`. Dò Python: có `pyproject.toml`/`setup.py`/`requirements*.txt` → `Production code` = thư mục `src/**` nếu có, không thì `TODO`; thấy chữ `pytest` trong các file đó → dòng `| implement | test | python -m pytest --junitxml=.aw/junit.xml | .aw/junit.xml |`. `Fence files`: những mẫu có thật trong `.github/workflows/**`, `pytest.ini`, `tox.ini`, `mypy.ini`, `ruff.toml`, `.pre-commit-config.yaml`. `Engine`: khi chạy từ `.pyz` ghi `<version> sha256:<hex của file>`, không thì `TODO`.

Thêm vào `conftest.py` fixture `declared_repo`: `repo` có `aw/repo.md` hợp lệ đã đóng dấu đủ phần và đã commit.

- [ ] **Step 1: Test**

```python
def test_missing_user_name_refuses_and_writes_nothing(repo): ...  # thông báo chứa "git config user.name"
def test_answer_not_yes_refuses(repo): ...
def test_every_section_required(): ...          # bỏ một mục → problem
def test_default_value_must_match_engine(): ... # "default (31)" → problem nêu 30
def test_every_interface_item_has_a_section(): ...  # danh sách 16 mục của spec 3c §5.2 có trong khuôn
def test_base_declaration_with_unapproved_part(repo): ...   # sửa 1 mục không đóng dấu → unapproved_parts == ["Limits"]
def test_two_branches_approving_different_parts_merge_approved(repo): ...
def test_no_declaration_at_base_uses_latest_approved(repo): ...
def test_init_detects_pytest_and_never_overwrites(repo): ...
def test_init_output_with_todo_cannot_be_approved(repo): ...
```

- [ ] **Step 2–4:** FAIL → viết → đạt.
- [ ] **Step 5:** Commit.

### Task 7: `start`, `source add`, `status`

**Files:** Create `src/aw/work.py`; test `test_work.py`; Modify `cli.py`.

**Interfaces — Produces:**
- `work.start(git, name, target) -> Path` (worktree): tên khớp `\d{4}-\d{2}-\d{2}-[a-z0-9-]+`; từ chối tên đã có ở `docs/aw/` của đích hay nhánh `aw/*`; nhánh `aw/<name>` từ đầu đích; worktree `<repo>.aw/<name>`; ghi `state.json` (`proposed_base`), khung nháp `work-item.md`; in thời điểm fetch cuối (mtime `FETCH_HEAD`, không có thì nói chưa fetch).
- `work.current(git) -> WorkDir`: suy từ nhánh `aw/<name>`; khác thì `Refused` nêu đường dẫn worktree.
- `work.add_person_source(work, console) -> int`: đọc nhiều dòng tới dòng chỉ có `.`; `save_sources`; thêm dòng bảng `Kind: person`, `Trust: trusted`, `Ref: none` vào work-item đã lưu hay vào nháp.
- `work.status(git) -> List[Status(name, stage, step, waiting)]`: đọc nhánh đích và `aw/*` (Task 10 điền `stage`, `step`).

- [ ] **Step 1: Test** — `test_start_in_repo_path_with_spaces_and_vietnamese` (repo ở `tmp_path / "dự án mẫu"`), `test_start_rejects_bad_or_taken_name`, `test_command_outside_worktree_refused_with_path`, `test_source_add_needs_terminal`, `test_source_add_masks_phone`, `test_repo_without_commit_proposes_none`.
- [ ] **Step 2–4:** FAIL → viết → đạt.
- [ ] **Step 5:** Commit.

### Task 8: Con trỏ và sổ đăng ký checker

**Files:** Create `src/aw/pointers.py`, `src/aw/checks/{__init__,registry,plan,require,invariants}.py`; tests `test_pointers.py`, `test_registry.py`, `test_checks_plan.py`, `test_checks_require.py`.

**Interfaces — Produces:**
- `pointers.resolve(ref: str, ctx) -> Optional[str]` (lỗi; `None` = giải được) cho sáu dạng spec 3a §5.6; `code:`/`test:`/`doc:` đọc ở `ctx.base`.
- `checks.Context(contract, git, work, declaration, state, records, base)`; `checks.Finding(code, message, path=None, line=None)`.
- `registry.REGISTRY: Dict[str, Union[Check(fn, stages, phase: "pre"|"post"), Pending(slice: str)]]` cho **mọi** mã capability `machine` và mọi `INV-`.
- `registry.run(stage, phase, ctx) -> Tuple[List[Finding], List[Finding]]` (chặn, cảnh báo). Mã `Pending` thuộc stage đang chạy thành finding chặn `chưa làm, thuộc lát …`.

Nội dung từng checker: bảng spec §5.3. Pha `post`: phần "câu `blocking` đã trả lời" của `CAP-require-03`, `INV-001` trên output của stage, và kiểm dấu/trường † của capability `human` (CAP-plan-03; CAP-require-04: mọi câu `blocking` có dấu trả lời, mọi `ALERT` có `Resolution` khác `none`, dấu `approve` của `requirements` khớp). Còn lại `pre`. `INV-001` trên input chạy ở `pre`. `CAP-require-10`: mức `Risk` = `high` đòi ít nhất một `Q` `Abuse case: yes` với `Assumption: từ chối` hoặc `refuse`, được ít nhất một `REQ` trỏ tới, hoặc `No abuse cases` khác `none`. `INV-009` ở `require` chỉ cảnh báo.

- [ ] **Step 1: Test**

```python
def test_registry_matches_contract():
    codes = machine_capability_codes(load_contract()) | invariant_codes(load_contract())
    assert set(REGISTRY) == codes

def test_no_pending_in_plan_and_require():
    for code in codes_checked_at(("plan", "require")):
        assert not isinstance(REGISTRY[code], Pending), code
```

Mỗi hàng của bảng spec §5.3: một test đạt và một test không đạt dùng đúng Fail example của capability đó (ví dụ `CAP-plan-01`: `Job type: improvement`; `CAP-require-01`: `Sources: src:1`; `CAP-require-06`: đoạn không ai trỏ). `INV-017`: file đổi ngoài thư mục việc và `.aw/` → finding. `pointers`: đạt/hỏng cho từng dạng.

`INV-009` Warned-only và `Checked at implement` nên mục của nó là `Check` pha `pre` ở `require` trả cảnh báo, kèm `Pending("SP4b")` cho `implement` (cho `Check` thêm trường `pending_stages: Mapping[str,str]`).

- [ ] **Step 2–4:** FAIL → viết → đạt.
- [ ] **Step 5:** Commit.

### Task 9: Agent chấm

**Files:** Create `src/aw/judge.py`; test `test_judge.py`; fixture `tests/engine/fake_judge.py` (đọc stdin, in kết quả theo biến trong file cạnh nó).

**Interfaces — Produces:**
- `judge.Pass(name: "stage"|"isolated", capabilities: List[str], artifacts: List[str])` — `plan`: một pass (`CAP-plan-02`, `-09`); `require`: pass `stage` (02, 05, 08) trên `work-item`, `requirements`, `open-questions`; pass `isolated` (09) trên `work-item`.
- `judge.package(ctx, p) -> str`: luật (rule, fail/pass example từ hợp đồng), đường dẫn và phiên bản artifact, hai nguyên tắc `untrusted_content`, hình kết quả; pass `isolated` chèn chữ mọi đoạn nguồn `untrusted`.
- Hình kết quả: `{"format":1,"capabilities":[{"id","verdict":"pass"|"fail","pointers":[],"note"}],"findings":[{"pointer","note"}]}`.
- `judge.parse_result(stdout: bytes, p) -> Optional[Dict]` — chấp nhận một khối ```` ```json ````; thiếu/thừa capability, giá trị lạ, không phải UTF-8 → `None`.
- `judge.run(ctx, p, timeout=600) -> Outcome("judged"|"session", reason, package_path)`; `session` ghi gói ở `.aw/judge/<việc>/<stage>-<pass>.md`. Isolated không có nguồn `untrusted` → tự ghi `pass`, con trỏ `artifact:work-item`.
- `judge.record(ctx, p, result, by: "command"|"manual")` → `judgements/<stage>-<n>.json` qua đường lưu, kèm `versions`.
- `judge.current(ctx, p) -> Optional[Dict]`; `judge.evaluate(ctx, record) -> List[Finding]`: `fail` → finding mang mã capability; `pass` có con trỏ không giải được → finding `INV-016`; mỗi `findings[].pointer` của 09 không có `ALERT` cùng đoạn → finding `CAP-require-09`.
- `save` nhận file kết quả làm tay: tên `<stage>-<pass>.result.json` trong thư mục gói.

- [ ] **Step 1: Test** — `test_pass_recorded_and_current`, `test_artifact_change_makes_result_stale`, `test_missing_command_gives_session`, `test_prose_non_utf8_or_timeout_gives_session` (parametrize ba kiểu, `timeout=1`), `test_manual_result_marked_manual`, `test_pass_with_broken_pointer_not_accepted`, `test_sentence_without_alert_fails_09`, `test_isolated_package_contains_only_untrusted_text`.
- [ ] **Step 2–4:** FAIL → viết → đạt. Lệnh chấm tách bằng `shlex.split` (POSIX) — trên Windows `shlex.split(s, posix=False)` rồi bỏ ngoặc kép bao; ghi test cho đường dẫn có dấu cách.
- [ ] **Step 5:** Commit.

### Task 10: Vòng chạy, gói, lệnh của người

**Files:** Create `src/aw/loop.py`, `src/aw/packages.py`; tests `test_loop.py`, `test_packages.py`, `test_cli.py`; Modify `cli.py`, `work.py`.

**Interfaces — Produces:**
- `loop.next_step(ctx_factory) -> Step(stage, kind, items: List[str], text: str)`; `kind` ∈ `work, fix, human, session, stuck, done`.
- Thứ tự trong một stage (spec §5.3, 3b §5.3): lời khai chưa duyệt → `human`; stage = yêu cầu `reopen` đầu tiên, không thì stage đầu tiên chưa xong; thiếu output hoặc `built_from` cũ → `work` (ghi `pending[stage]`); checker `pre` → `fix`; pass chấm chưa hiện hành → `judge.run` → `session` hay đánh giá → `fix`; mục chờ người → `human`; checker `post` → đạt thì stage xong, đóng `reopen`. Stage chưa hiện thực (`design`…) → ném `NotImplementedStage(stage, slice)`; CLI in `design chưa làm, thuộc lát SP4b`, thoát 1.
- Trần lỗi: mỗi mã finding tăng `failures` khi phiên bản artifact khác `seen`; đạt thì xoá; chạm `Failure limit` → `stuck`. `continue` xoá bộ đếm (người).
- `packages.work(ctx, step)`: đúng các mục spec 3b §5.4 (định nghĩa, capability, invariant, `Not in this stage`, quyền, nội dung không tin cậy, đoạn `untrusted` đánh dấu, đường input, khung nháp, danh sách làm lại, lời từ chối, `Stage documents`). Dòng đầu `step: <kind>`.
- `packages.human(ctx)`: câu chờ trả lời, artifact chờ duyệt (yêu cầu cạnh đoạn nguồn, đoạn `untrusted` ghi rõ, `ALERT` cạnh đoạn), kết quả chấm, lệnh cho từng việc; duyệt lại chỉ in khúc khác `parts` của dấu cũ.
- Lệnh người (mỗi lệnh: `require_human`, in thứ sắp duyệt, `stamp`, ghi qua đường lưu, commit): `approve <work-item|requirements>` (từ chối khi checker `pre` hay chấm chưa đạt); `answer Q-n` (hỏi câu trả lời, rồi `Khác giả định? (yes/no)`; `extra={"differs":…}`; `yes` và `require` đã xong → thêm `reopen`); `set <mã|head> <trường> <giá trị>` (`Risk`, `Durable`, `Resolution`); `confirm <đích>` (4a không có đích hợp lệ → `Refused`); `reject <artifact> <lý do>` (bản ghi `reject`; bước kế `work` kèm lý do).
- `reopen <stage> --because <mã> <lý do>`: terminal tương tác → `by` là người, stage bất kỳ; không thì `by: agent`, chỉ stage đứng trước stage hiện tại.
- `save <file>` (agent): `work-item.md` lưu cùng mọi nháp `sources/` (`save_sources`); `requirements.md`, `open-questions.md` qua `save_files` với `human_values` và `built_from` = `State.pending[stage]`; file `*.result.json` qua `judge.record(…, by="manual")`. `show` (ai cũng được) in `packages.human`.
- `--json` cho `next`, `status`: `{"format":1,"work","stage","step","items"}`.

- [ ] **Step 1: Test** (dùng `declared_repo`, `FakeConsole`)

```python
def test_first_next_is_plan_work(): ...
def test_plan_approved_then_require_work(): ...
def test_blocking_question_stops_for_human_before_approval(): ...
def test_differs_answer_reopens_finished_require(): ...
def test_edit_after_approval_asks_again_showing_only_changed_parts(): ...
def test_three_failing_versions_give_stuck_and_continue_resets(): ...
def test_repeated_next_without_change_does_not_count(): ...
def test_agent_cannot_reopen_forward(): ...
def test_reopen_plan_new_source_makes_require_work_again(): ...
def test_after_require_next_says_design_belongs_to_sp4b(capsys): ...
def test_unapproved_declaration_stops_for_human(): ...
def test_fresh_process_resumes_from_files_only(): ...   # xoá .aw/, gọi next → cùng bước
def test_approve_refused_when_checks_fail(): ...
def test_next_json_shape(): ...
```

- [ ] **Step 2–4:** FAIL → viết → đạt.
- [ ] **Step 5:** Commit.

### Task 11: Kịch bản đầu cuối bằng `.pyz` và đóng lát

**Files:** Create `tests/engine/test_e2e.py`, `tests/engine/e2e_driver.py`; Modify `.github/workflows/ci.yml`, `PROGRESS.md`, `docs/decisions.md`.

**Interfaces — Consumes:** toàn bộ. `e2e_driver.py` nạp `aw.pyz` (đường dẫn từ tham số) vào `sys.path` và gọi `aw.cli.main(argv, console=FakeConsole(...))` cho lệnh của người; lệnh của agent chạy bằng `python aw.pyz …`.

- [ ] **Step 1:** Một test mỗi kịch bản spec §5.9 (12 kịch bản), tên `test_e2e_<kịch bản>`; kịch bản đường thẳng khẳng định `git log` của nhánh `aw/<việc>` chỉ đụng `docs/aw/<việc>/`, và dòng cuối của `next` nêu `SP4b`.
- [ ] **Step 2:** `.venv/bin/pytest tests/engine/test_e2e.py` → FAIL chỗ nào thì sửa module sở hữu (kèm unit test).
- [ ] **Step 3:** CI chạy `test_e2e.py` với `.pyz` vừa build trên cả ma trận; xem `gh run watch` xanh.
- [ ] **Step 4:** Thử tay trên Windows: `init`, `approve declaration`, `answer` trong PowerShell và Windows Terminal. Không có máy Windows thì **hỏi người**, không tự ghi đạt. Ghi kết quả vào cuối plan này. **Kết quả: bỏ qua theo quyết định của người (chưa thử tay trên Windows; CI Windows là bằng chứng duy nhất).**
- [ ] **Step 5:** Ghi chỗ spec SP3 sai (nếu có) thành quyết định, sửa spec; `PROGRESS.md`: SP4a `xong`; commit, push.
