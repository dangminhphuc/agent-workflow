# SP4b1 — `design`, `breakdown`: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `aw.pyz` đi tiếp từ `require` đã duyệt → `design` được duyệt → `breakdown` xong → `next` nói `implement` chưa làm, thuộc `SP4b2`, trên Linux (CI chỉ Ubuntu với 3.x; Windows và macOS đã bỏ khỏi CI: D-139, D-144).

**Architecture:** Hai khuôn mới trong `aw.formats`, checker mới trong `aw.checks`, hai lượt chấm trong `aw.judge`. Ba module nhỏ mới giữ phần chưa có ở SP4a: `aw.knowledge` (tri thức liên quan), `aw.decisions` (dấu vân tay và dấu của từng quyết định, bước của việc `high`), `aw.redo` (danh sách làm lại). `aw.loop` mở sang hai stage và biết bỏ stage.

**Tech Stack:** Python ≥ 3.9, chỉ thư viện chuẩn; `git`; pytest, mypy `--strict`.

**Spec:** `docs/specs/SP4b1-design-breakdown.md` (D-098). Dữ liệu: `docs/specs/SP3a-data.md` §5. Vòng chạy: `docs/specs/SP3b-run.md` §5. Repo đích: `docs/specs/SP3c-repo.md` §5. Khung: `docs/plans/SP4a-core.md`. Luật: `interface/stages/02-design.md`, `03-breakdown.md`, `interface/invariants.md`.

## Global Constraints

- Mọi module mở đầu `from __future__ import annotations`; không `match`, không `slots=`/`kw_only=`, không `X | Y` ngoài chú thích kiểu. CI chạy Python 3.x (3.9 đã bỏ khỏi CI: D-146).
- `src/` chỉ import thư viện chuẩn. `mypy --strict` sạch trên `src/`, `tests/`, `tools/`.
- Hành vi `aw_compiler` không đổi: `pytest tests/compiler` đạt ở mọi task.
- File engine ghi: UTF-8 không BOM, LF; đường dẫn trong dữ liệu dùng `/`. Dấu vân tay: `aw.text.digest` của nội dung đã chuẩn hoá.
- Thông báo tiếng Việt; heading, trường, mã, giá trị tiếng Anh. Không thông báo nào chứa giá trị secret.
- Mã thoát: `0` xong; `1` không đạt hay bị từ chối; `2` gọi lệnh sai.
- Lệnh của người đòi terminal thật; không biến môi trường, cờ hay file cấu hình nào bỏ qua được.
- Mọi lần ghi vào thư mục việc đi qua đường lưu của `aw.store`. Checker không ném lỗi với đầu vào sai: trả `Finding`.
- Trong một việc, lời khai, tri thức và con trỏ `code:`/`doc:` đọc ở điểm xuất phát.
- Chạy test: `.venv/bin/pytest`, `.venv/bin/mypy`. Mỗi task xong: cả hai sạch, commit kèm dòng ghi công của phiên, sửa `PROGRESS.md` mục Bước tiếp theo, push `v2`.

## Review Focus

1. File ở điểm xuất phát có dấu cách hay chữ có dấu — mẫu của `Code` và `Existing code` vẫn đếm đúng (Task 5).
2. `require` mở lại đổi rủi ro `normal` → `high` sau khi `design` đã lưu — `Chosen` do agent ghi không được tính là người chọn (Task 7).
3. Tài liệu `aw/knowledge/` sai phần đầu — vẫn được liệt kê, ghi rõ sai khuôn, không lặng lẽ biến mất (Task 2).
4. `aw choose`: Enter luôn (lý do rỗng) hay gõ chữ không có phương án — từ chối, không ghi gì (Task 7).
5. Mở lại `require` để bỏ `design` khi đã có `design.md` chưa duyệt — `next` nói rõ vì sao bị chặn và người làm gì, không lặp vô hạn (Task 8).

## Chỗ plan tự đặt thêm (người xem khi duyệt plan)

1. Dấu của một `DEC` không tính dòng `Durable`; dấu chọn còn bỏ `### Critique`. Nhờ vậy đặt `Durable` không làm mất dấu; dấu duyệt cả `design` vẫn phủ `Durable`. Sửa spec 3a §5.7 ở Task 4.
2. `built_from` của một output không so `open-questions` (đúng như `INV-005`), để câu trả lời đến muộn khớp giả định không bắt dựng lại.
3. Người đã chọn một `DEC` thì agent vẫn xoá được nó; gói duyệt lại hiện “đã bỏ”.
4. Stage không có output cần duyệt (`breakdown`) đóng yêu cầu mở lại khi một output đổi phiên bản.

## File Structure

```
src/aw/formats/design.py        DESIGN
src/aw/formats/task_plan.py     TASK_PLAN
src/aw/knowledge.py             tài liệu tri thức, phạm vi, tài liệu liên quan
src/aw/decisions.py             dấu vân tay DEC, bản ghi chọn/giữ, bước của việc high
src/aw/redo.py                  tính và giữ danh sách làm lại
src/aw/checks/design.py         CAP-design-*
src/aw/checks/breakdown.py      CAP-breakdown-*, INV-003, 004, 005, 013
sửa: formats/schema.py, formats/read.py, formats/scaffold.py, formats/__init__.py, pointers.py,
     store.py, checks/registry.py, checks/invariants.py, judge.py, loop.py, commands.py,
     packages.py, cli.py, declaration.py
tests/engine/: test_knowledge.py, test_checks_design.py, test_checks_breakdown.py,
     test_decisions.py, test_redo.py; mở rộng checks_data.py, flow_data.py, test_e2e.py
```

---

### Task 1: Khuôn `design`, `task-plan`, con trỏ, nhãn lát

**Files:** Create `src/aw/formats/design.py`, `src/aw/formats/task_plan.py`; Modify `formats/schema.py`, `formats/read.py`, `formats/scaffold.py`, `formats/__init__.py`, `pointers.py`, `checks/registry.py`, `cli.py`; Test `tests/engine/test_formats.py`, `test_pointers.py`, `test_registry.py`, `test_loop.py`, `test_cli.py`, `test_e2e.py`, `checks_data.py`.

**Interfaces — Produces:**
- `ItemSpec` thêm `optional: Tuple[str, ...] = ()` (mục con được vắng) và `lettered: Optional[str] = None` (tiền tố của mục con lặp `### <tiền tố> <chữ A–Z>`; số lượng do checker kiểm). `Item.subsections` giữ khoá `"Option A"`.
- `DESIGN = FileSpec(kind="design", title="Design")`: sections `ProseSpec("Existing code")`, `ProseSpec("Knowledge")`, `ProseSpec("Trust boundaries", required=False, subheadings=True)`; items `DEC` (fields `Serves`, `Chosen`, `Durable`(values yes/no, human, default `no`); subsections `("Problem",)`; optional `("Reason", "Critique")`; lettered `"Option"`; title required; body không bắt buộc) và `DES` (fields `Serves`; title required).
- `TASK_PLAN = FileSpec(kind="task-plan", title="Task plan")`: item `TSK` (fields `Serves`?, `Fixes`?, `Based on`?, `Code`, `Proof`, `Over threshold reason`?; title và body bắt buộc). `?` = `required=False`.
- `ARTIFACT_FILES` thêm `"design.md"`, `"task-plan.md"`.
- `pointers.ITEM_FILES`: `DEC`, `DES` → `design.md`; `TSK` → `task-plan.md`.
- `registry.SLICE`: `design`, `breakdown` → `SP4b1`; `implement` → `SP4b2`; mọi `Pending("SP4b")` của invariant theo stage: `003, 004, 005, 013` → `SP4b1`, còn lại → `SP4b2`. `cli.LATER_COMMANDS`: `task`, `run`, `import` → `SP4b2`; `knowledge` → `SP4b1` (Task 2 gỡ). `pointers._LATER`: `EXC` → `SP4b2`.
- `checks_data.DESIGN`, `checks_data.TASK_PLAN`: bản đạt cho `REQUIREMENTS`: một `DEC-1` (`Serves: REQ-1`, `Chosen: A`, `Option A`, `Option B`), một `DES-1` (`Serves: REQ-1`), `Existing code` là `- ` + `` `src/app/*.py` `` + ` — luồng đăng nhập`, `Knowledge` `none`; `TSK-1` (`Serves: REQ-1`, `Based on: DEC-1`, `Code: src/app/**`, `Proof: python -m pytest --junitxml=.aw/junit.xml`). Không đưa vào `VALID`.

- [ ] **Step 1: Test**

```python
def test_design_reads_lettered_options_and_optional_parts() -> None:
    doc, problems = parse(DESIGN, DESIGN_TEXT, "design.md")
    assert problems == []
    assert {"Problem", "Option A", "Option B"} <= set(doc.item("DEC-1").subsections)
    assert render(doc) == normalise_str(DESIGN_TEXT)

def test_design_refuses_an_unknown_subsection() -> None:
    _, problems = parse(DESIGN, DESIGN_TEXT.replace("### Option B", "### Option bb"), "design.md")
    assert any("mục con lạ" in p.message for p in problems)

def test_design_without_des_or_trust_boundaries_is_well_formed() -> None:
    assert parse(DESIGN, ONLY_DECISIONS, "design.md")[1] == []

def test_skeletons_report_only_their_blanks() -> None:
    for spec in (DESIGN, TASK_PLAN):
        _, problems = parse(spec, skeleton(spec), spec.kind)
        assert problems and all("TODO" in p.message for p in problems), problems

def test_dec_and_tsk_pointers_resolve(tmp_path: Path) -> None:
    ctx = context(tmp_path, {"design.md": DESIGN, "task-plan.md": TASK_PLAN})
    assert resolve("DEC-1", ctx) is None and resolve("DES-1", ctx) is None and resolve("TSK-1", ctx) is None
    assert resolve("DEC-9", ctx) is not None
```

Sửa các khẳng định `SP4b` cũ trong `test_loop.py`, `test_cli.py`, `test_e2e.py` thành nhãn mới.

- [ ] **Step 2:** `.venv/bin/pytest tests/engine -k "design or skeleton or pointers or slice"` → FAIL (`ImportError: DESIGN`).
- [ ] **Step 3:** Viết khuôn; `_read_item` nhận `optional`, `lettered`; `skeleton` bỏ mục con tuỳ chọn và phát `Option A`, `Option B`.
- [ ] **Step 4:** `.venv/bin/pytest`, `.venv/bin/mypy` → sạch.
- [ ] **Step 5:** Commit `feat(aw): khuôn design và task-plan (Task 1)`.

### Task 2: Tri thức bền vững và `aw knowledge`

**Files:** Create `src/aw/knowledge.py`, `tests/engine/test_knowledge.py`; Modify `declaration.py`, `cli.py`.

**Interfaces — Produces:**
- `Declaration.knowledge_documents() -> List[str]` (mẫu của `## Knowledge documents`).
- `@dataclass(frozen=True) class Document: path: str; covers: List[str]; problem: Optional[str]`
- `knowledge.documents(git: Git, commit: str, declared: Sequence[str]) -> List[Document]`: `aw/knowledge/*.md` đọc phần đầu theo spec 3c §5.7 (`Kind` ∈ decision, business-rule, module; `Covers`; `From`); file khớp `declared` phủ thư mục chứa nó (file ở gốc phủ `**`). Sai phần đầu hay không phải UTF-8: `problem` có chữ, `covers=["**"]`.
- `knowledge.relevant(found: Sequence[Document], files: Sequence[str]) -> List[Document]`: có mẫu khớp ít nhất một file (`declaration.pattern_regex`).
- `aw knowledge <đường dẫn…>`: đường dẫn là file hay mẫu; trong worktree của một việc đọc ở điểm xuất phát, ngoài việc đọc ở `HEAD`; in mỗi tài liệu một dòng, `sai khuôn: …` khi có `problem`; không có gì in `không có tri thức liên quan`.

- [ ] **Step 1: Test**

```python
def test_covers_selects_only_related_documents(declared_repo: Git) -> None:
    commit = add_files(declared_repo, {"aw/knowledge/2026-01-01-phien.md": doc("src/session/**"),
                                       "aw/knowledge/2026-01-02-auth.md": doc("src/auth/**")})
    found = knowledge.documents(declared_repo, commit, [])
    assert [d.path for d in knowledge.relevant(found, ["src/auth/login.py"])] == ["aw/knowledge/2026-01-02-auth.md"]

def test_declared_document_covers_its_folder(declared_repo: Git) -> None: ...
    # "src/auth/README.md" khai ở Knowledge documents -> liên quan với "src/auth/x.py", không với "src/other.py"

def test_broken_header_is_listed_and_says_so(declared_repo: Git) -> None:
    commit = add_files(declared_repo, {"aw/knowledge/2026-01-01-x.md": "# X\nkhông có trường\n"})
    found = knowledge.relevant(knowledge.documents(declared_repo, commit, []), ["any.py"])
    assert found and found[0].problem

def test_command_prints_relevant_paths(...) -> None:
    assert main(["knowledge", "src/auth/login.py"]) == 0   # in đường dẫn tài liệu
```

- [ ] **Step 2:** `.venv/bin/pytest tests/engine/test_knowledge.py` → FAIL.
- [ ] **Step 3:** Viết module, lệnh (không đòi terminal, không ghi gì).
- [ ] **Step 4:** `pytest`, `mypy` sạch.
- [ ] **Step 5:** Commit `feat(aw): tri thức liên quan (Task 2)`.

### Task 3: Checker máy của `design`

**Files:** Create `src/aw/checks/design.py`, `tests/engine/test_checks_design.py`; Modify `checks/registry.py`.

**Interfaces — Produces:**
- `design.DESIGN_FILE = "design.md"`
- `design.design_01(ctx)`, `design_08(ctx)`, `design_09(ctx) -> List[Finding]`; `08`, `09` trả `[]` khi `require.effective_risk` của `requirements` không phải `high`.
- `design.is_high(ctx: Context) -> bool` (không đọc được `requirements` → `True`).
- `design.code_patterns(doc: Doc) -> Optional[List[str]]`: mẫu trong `## Existing code`; `[]` khi `none`; `None` khi có dòng sai dạng.
- Registry: `CAP-design-01, 08, 09` → `Check(("design",), pre=…)`.

Luật cụ thể:
- `01`: `Existing code` là `none` hoặc mọi dòng là gạch đầu dòng mở bằng mẫu trong backtick; mỗi `DEC`: `Serves` ≥ 1 `REQ` có thật, `### Problem` có chữ, ≥ 2 `### Option`, ở việc `normal` `Chosen` là chữ của một phương án; mỗi `DES.Serves` ≥ 1 `REQ` có thật; mỗi `REQ` được ít nhất một `DES` phục vụ.
- `08`: mỗi `DEC` có `### Reason` và `### Critique`.
- `09`: có `## Trust boundaries` với `### Entry points`, `### Authorization`, `### Sensitive data`, `### Crossings`, không mục nào trống; `Crossings` là `none` hoặc mỗi gạch đầu dòng dạng `<chỗ> — <cách xử lý>` với cả hai vế có chữ.

- [ ] **Step 1: Test** — mỗi luật một test đạt và một test theo Fail example của trang stage:

```python
def test_01_one_option_and_serving_nothing_fails(tmp_path: Path) -> None:
    text = DESIGN.replace(OPTION_B, "").replace("- Serves: REQ-1", "- Serves: none", 1)
    found = design.design_01(context(tmp_path, {"design.md": text}))
    said = " ".join(f.message for f in found)
    assert set(codes(found)) == {"CAP-design-01"} and "hai phương án" in said and "yêu cầu" in said

def test_01_a_requirement_only_a_decision_serves_fails(tmp_path: Path) -> None: ...  # bỏ DES-1
def test_08_high_decision_without_reason_fails(tmp_path: Path) -> None: ...          # requirements HIGH
def test_09_crossing_without_handling_fails(tmp_path: Path) -> None: ...             # "- biểu mẫu đăng nhập"
def test_08_and_09_say_nothing_on_a_normal_job(tmp_path: Path) -> None:
    ctx = context(tmp_path, {"design.md": DESIGN})
    assert design.design_08(ctx) == [] and design.design_09(ctx) == []
```

- [ ] **Step 2:** `.venv/bin/pytest tests/engine/test_checks_design.py` → FAIL.
- [ ] **Step 3:** Viết checker bằng `need`, `resolve`, `split_list`.
- [ ] **Step 4:** `pytest`, `mypy` sạch (test sổ đăng ký vẫn đạt).
- [ ] **Step 5:** Commit `feat(aw): kiểm máy của design (Task 3)`.

### Task 4: Dấu của quyết định, luật lưu cho việc `high`, checker của người

**Files:** Create `src/aw/decisions.py`, `tests/engine/test_decisions.py`; Modify `store.py`, `checks/design.py`, `checks/registry.py`, `docs/specs/SP3a-data.md` (§5.7, hai hàng đích: `DEC-n` và lựa chọn ở việc `high`).

**Interfaces — Consumes:** `design.is_high`, `approvals.valid`, `Doc`. **Produces:**
- `decisions.kept_digest(doc: Doc, dec: str) -> str`: `digest(normalise_str(…))` của mục sau khi bỏ dòng `- Durable:`.
- `decisions.choice_digest(doc, dec) -> str`: như trên, bỏ thêm `### Critique`.
- `decisions.body_digest(doc, dec) -> str`: bỏ `Chosen`, `Durable`, `### Reason`, `### Critique`.
- `decisions.CHOICE = ":choice"`. Bản ghi chọn: kind `set`, target `DEC-n:choice`, digest `choice_digest`, `extra={"artifact": "design", "values": {"DEC-n.Chosen": c, "DEC-n.Reason": text}, "body": body_digest}`. Bản ghi giữ / duyệt từng quyết định: kind `confirm`, target `DEC-n`, digest `kept_digest`.
- `decisions.chosen(ctx, doc, dec) -> bool`, `decisions.kept(ctx, doc, dec) -> bool` (`kept` ở việc `high` đòi cả `chosen`).
- `design.design_04(ctx)` (mọi `DEC` có `kept`), `design_06(ctx)` (`Durable` khớp `approvals.human_values`), `design_07(ctx)` (việc `high`: mọi `DEC` `chosen` và `kept`) — đều là kiểm `post`; registry: `CAP-design-04, 06, 07` trong `HUMAN`.
- Đường lưu: `store.save_files` thêm tham số `high_records: Optional[Sequence[approvals.Record]] = None`; khi khác `None` (việc `high`, file `design.md`), mỗi `DEC`:
  - không có bản ghi chọn → `Chosen` là `none`, không có `### Reason`;
  - có bản ghi và `body_digest` bằng `extra["body"]` → `Chosen` và `Reason` đúng như bản ghi;
  - có bản ghi và `body_digest` khác → `Chosen: none`, không `Reason`, không `Critique`.
- Mọi đường ghi `design.md` của việc `high` truyền `high_records`: `aw save`, `aw set … Durable` và `aw choose` (gồm cả bản ghi mới đang ghi).

- [ ] **Step 1: Test**

```python
def test_durable_does_not_move_the_decision_digests() -> None: ...   # kept, choice, body: giống nhau khi đổi Durable
def test_critique_moves_kept_but_not_choice() -> None: ...

def test_save_high_refuses_a_choice_nobody_made(saved: WorkDir) -> None:
    result = save_files(saved, {"design.md": HIGH_PRESENTED.replace("- Chosen: none", "- Chosen: A")}, "x", high_records=[])
    assert not result.ok and "chỉ người chọn" in result.messages()[0]

def test_save_high_changed_options_must_drop_the_choice(saved: WorkDir) -> None:
    records = [choice_record(HIGH_CHOSEN, "DEC-1", "A", "vì …")]
    changed = HIGH_CHOSEN.replace("đánh đổi A", "đánh đổi khác")
    assert not save_files(saved, {"design.md": changed}, "x", high_records=records).ok
    assert save_files(saved, {"design.md": reset(changed)}, "x", high_records=records).ok

def test_save_high_keeps_choice_and_adds_critique(saved: WorkDir) -> None: ...  # ok
def test_04_two_of_three_confirmed_fails(tmp_path: Path) -> None: ...
def test_07_agent_choice_without_a_record_fails(tmp_path: Path) -> None: ...
```

- [ ] **Step 2:** `.venv/bin/pytest tests/engine/test_decisions.py` → FAIL.
- [ ] **Step 3:** Viết module, luật lưu (`commands.save` truyền `high_records=ctx.records` khi `is_high`), checker.
- [ ] **Step 4:** `pytest`, `mypy` sạch.
- [ ] **Step 5:** Commit `feat(aw): dấu của quyết định và luật lưu việc high (Task 4)`.

### Task 5: Checker của `breakdown` và `INV-003, 004, 005, 013`

**Files:** Create `src/aw/checks/breakdown.py`, `tests/engine/test_checks_breakdown.py`; Modify `checks/registry.py`.

**Interfaces — Produces:**
- `breakdown.TASKS_FILE = "task-plan.md"`
- `breakdown.matched(ctx, task: Item) -> int`: số file của `ctx.git.ls(ctx.base, "")`, trừ `docs/aw/`, khớp một mẫu của `Code` (phẩy ngăn, backtick tuỳ chọn); `base` `None` → 0.
- `breakdown.over(ctx) -> List[str]`: id task có `matched > int(limit("Max files per task"))`.
- `breakdown.reason_digest(task: Item) -> str`: `digest(normalise_str(Code + "\n" + Over threshold reason))`.
- Dấu xác nhận: kind `confirm`, target `TSK-n`, digest `reason_digest`.
- `breakdown_01` (pre), `breakdown_04` (pre), `breakdown_06` (post; dùng cho cả `CAP-breakdown-05` ở `HUMAN`), `inv_003`, `inv_004`, `inv_013` (pre), `inv_005` (staged, cảnh báo); `breakdown.proof_warnings(ctx) -> List[str]`: `Proof` không phải `manual` và không khớp dòng lệnh nào của `implement` (dòng kết thúc ` *` cho thêm tham số).
- `registry.stages_of`: `Warned from` là **từ stage đó trở đi** (như `interface/invariants.md`), tới trước stage `Checked at` đầu tiên; SP4a chỉ tính đúng một stage.
- Registry: `INV-003, 004, 013` → `Check(("breakdown",), …)`; `INV-005` → `Check(("design", "breakdown"), pre=…, pending_stages={"implement": "SP4b2", "verify": "SP4c"})`; `INV-009` → `Check(("require", "design", "breakdown"), pre=require.inv_009, pending_stages={"implement": "SP4b2"})`.

Luật cụ thể:
- `INV-003`: mọi task `Serves` `REQ` có thật hoặc `Fixes`; mọi `REQ` có task; `Fixes` luôn không giải được ở lát này.
- `INV-004`: mọi `Based on` là `DEC` có trong `design` (không có `design` → `Based on` phải vắng hay `none`).
- `INV-005`: mỗi output đã lưu có `built_from` khác phiên bản input hiện tại (bỏ `open-questions`, `review-report`).
- `INV-013`: `Skipped stages` chỉ ghi stage `optional` của loại việc; `bugfix`, `refactor` mức `high` không được ghi `design`; stage `optional` không có output mà không được ghi → không đạt.

- [ ] **Step 1: Test**

```python
def test_warned_from_covers_every_stage_up_to_the_checked_one() -> None:
    assert stages_of(CONTRACT, "INV-009") == ({"implement"}, {"require", "design", "breakdown"})
    assert stages_of(CONTRACT, "INV-005") == ({"verify"}, {"design", "breakdown", "implement"})

def test_04_wide_code_without_reason_fails(tmp_path: Path, wide_base: Tuple[Git, str]) -> None:
    git, base = wide_base            # 31 file dưới src/, một file "src/tên có dấu/tệp mới.py"
    ctx = context(tmp_path, {"task-plan.md": WIDE}, git=git, base=base)
    assert breakdown.over(ctx) == ["TSK-1"] and codes(breakdown.breakdown_04(ctx)) == ["CAP-breakdown-04"]

def test_matched_counts_names_with_spaces_and_accents(...) -> None: ...
def test_06_widening_code_after_the_confirm_fails(...) -> None: ...
def test_01_task_serving_nothing_with_empty_proof_fails(...) -> None: ...
def test_inv003_sixth_requirement_without_task_fails(...) -> None: ...
def test_inv003_fixes_does_not_resolve_in_this_slice(...) -> None: ...
def test_inv004_unknown_decision_fails(...) -> None: ...
def test_inv005_design_built_from_old_requirements_warns_but_answer_does_not(...) -> None: ...
def test_inv013_high_bugfix_cannot_skip_design(...) -> None: ...
def test_proof_outside_declared_commands_only_warns(...) -> None: ...
```

- [ ] **Step 2:** `.venv/bin/pytest tests/engine/test_checks_breakdown.py` → FAIL.
- [ ] **Step 3:** Viết checker; `proof_warnings` được `registry.run` trả ở danh sách cảnh báo qua một mục không chặn: `CAP-breakdown-01` thêm trường `Check.warn: Optional[CheckFn]` mà `run` đưa vào `warnings` ở pha `pre`.
- [ ] **Step 4:** `pytest`, `mypy` sạch.
- [ ] **Step 5:** Commit `feat(aw): kiểm máy của breakdown (Task 5)`.

### Task 6: Lượt chấm `design`, `breakdown`

**Files:** Modify `judge.py`, `loop.py`, `packages.py`, `commands.py`; Test `test_judge.py`.

**Interfaces — Produces:**
- `judge.PASSES["design"] = (Pass("design", STAGE, ("CAP-design-02", "CAP-design-03", "CAP-design-05"), ("work-item", "requirements", "open-questions", "design")),)`
- `judge.PASSES["breakdown"] = (Pass("breakdown", STAGE, ("CAP-breakdown-02", "CAP-breakdown-03"), ("work-item", "requirements", "design", "task-plan")),)`
- `judge.passes(ctx: Context, stage: str) -> List[Pass]` (đổi chữ ký): `design` việc `high` thêm `CAP-design-10`; `artifacts` bỏ `design` khi việc không có nó. `save_result` dùng cùng bộ lọc.
- Gói chấm `design` thêm mục `## Knowledge`: tài liệu `knowledge.relevant` với các file ở điểm xuất phát khớp `design.code_patterns`; `none` mà có điểm xuất phát thì ghi “thiết kế nói không đụng mã nào”.
- Registry không đổi (capability `agent` không nằm trong sổ).

- [ ] **Step 1: Test**

```python
def test_high_design_pass_adds_capability_10(...) -> None: ...
def test_design_package_lists_only_related_knowledge(...) -> None: ...
def test_breakdown_pass_without_design_reads_no_design_artifact(...) -> None: ...
def test_manual_result_for_high_design_must_judge_10(...) -> None: ...  # thiếu mục -> sai hình
```

- [ ] **Step 2:** Chạy → FAIL. - [ ] **Step 3:** Viết; sửa mọi nơi gọi `passes`.
- [ ] **Step 4:** `pytest`, `mypy` sạch. - [ ] **Step 5:** Commit `feat(aw): chấm design và breakdown (Task 6)`.

### Task 7: `design` trong vòng chạy và lệnh của người

**Files:** Modify `decisions.py`, `loop.py`, `commands.py`, `packages.py`, `cli.py`, `checks/registry.py`, `checks/invariants.py`; Test `test_loop.py`, `test_packages.py`, `test_cli.py`, `flow_data.py`.

**Interfaces — Produces:**
- `registry.IMPLEMENTED = ("plan", "require", "design")`; `invariants._NO_COMMANDS` thêm `design`, `breakdown`.
- `decisions.gate(ctx) -> Optional[Tuple[str, List[str], str]]`: `(kind, items, text)` theo bảng spec §5.3; `None` khi việc `normal` hay đã đi hết bốn bước. `DEC` chưa có bản ghi chọn mà `Chosen` khác `none`, hay có `Critique` → `work`.
- `loop._stage`: gọi `gate` cho `design` sau `_work_reasons`, trước `registry.run`; bước `work` của gate đi qua `_work` (ghi `pending`); gate không tính vào bộ đếm lỗi.
- `loop._work_reasons` bỏ `open-questions` khi so `built_from`; `_rejection` xét mọi output của stage.
- `loop.waiting(ctx, "design")`: id `DEC` chưa `kept`, rồi `design`.
- `commands.approve(console, work, "design")`: như spec §5.2 — việc `normal` in từng `DEC` chưa `kept`, hỏi `yes`, ghi một dấu `confirm` mỗi cái; một câu khác `yes` thì dừng; sau đó duyệt cả `design` như SP4a. Việc `high` còn `DEC` chưa `kept` thì từ chối, nêu lệnh.
- `commands.choose(console, work, dec)`: chỉ việc `high`; in vấn đề và phương án (không in `Critique`); hỏi chữ phương án; hỏi lý do từng dòng tới dòng trống (kiểm từng dòng bằng `_typed`, cần ≥ 1 dòng); ghi `Chosen`, `### Reason`, xoá `### Critique`, bản ghi chọn, một commit.
- `commands.confirm(console, work, target)`: `DEC-n` (việc `high`, đã chọn và có `Critique`) ghi dấu `confirm`.
- `commands.set_field`: `HUMAN_FIELDS` tra theo `(tên, loại chủ)`; `Durable` nhận `REQ-n` và `DEC-n`; kiểm `not_ready` của đúng stage.
- `commands.answer`: “require đã xong” = stage hiện tại đứng sau `require` trong `contract.stage_ids()`.
- `commands.APPROVABLE` thêm `design`; `reject` nhận thêm `design`.
- CLI: `approve design`, `choose <DEC-n>`, `confirm`, `knowledge` giữ.
- `packages`: gói `work` của `design` việc `high` nêu bốn bước và “không đề xuất, không xếp hạng”; `human(ctx, "design")` nêu lệnh cho từng `DEC` đang chờ (`aw choose`, `aw confirm`, `aw set DEC-n Durable yes`, `aw approve design`).

- [ ] **Step 1: Test** (`flow_data.Flow` thêm `to_design_saved(design=DESIGN)`)

```python
def test_normal_design_approved_then_breakdown_is_next(flow): 
    flow.to_require_done(); flow.to_design_saved()
    assert flow.next()["items"] == ["DEC-1", "design"]
    flow.ok("approve", "design", answers=["yes", "yes"])
    code, out = flow.run("next"); assert code == 1 and "breakdown chưa làm, thuộc lát SP4b1" in out

def test_approve_design_stops_at_a_refused_decision(flow): ...      # answers ["no"] -> không có dấu design
def test_high_design_walks_the_four_steps(flow): ...                # work -> human(choose) -> work(critique) -> human -> work(rest) -> human
def test_choosing_again_drops_the_critique_and_asks_for_a_new_one(flow): ...
@pytest.mark.parametrize("answers", [["Z"], ["A", ""]])
def test_choose_refuses_and_writes_nothing(flow, answers): ...
def test_risk_raised_to_high_does_not_count_the_agents_choice(flow): ...
def test_set_durable_after_confirm_keeps_the_confirm(flow): ...
def test_late_answer_matching_assumption_does_not_rebuild_design(flow): ...
def test_answer_during_design_that_differs_reopens_require(flow): ...
def test_design_without_decisions_still_needs_approval(flow): ...
def test_reject_design_gives_work_with_the_reason(flow): ...
```

- [ ] **Step 2:** `.venv/bin/pytest tests/engine/test_loop.py` → FAIL.
- [ ] **Step 3:** Viết. - [ ] **Step 4:** `pytest`, `mypy` sạch (sửa test “design chưa làm” cũ).
- [ ] **Step 5:** Commit `feat(aw): design trong vòng chạy (Task 7)`.

### Task 8: `breakdown` trong vòng chạy và bỏ stage

**Files:** Modify `loop.py`, `commands.py`, `packages.py`, `checks/registry.py`; Test `test_loop.py`.

**Interfaces — Produces:**
- `IMPLEMENTED` thêm `breakdown`.
- `loop._order(ctx)` bỏ thêm stage `optional` được ghi ở `Skipped stages` của `requirements` **đã duyệt đúng phiên bản**, trừ khi (`bugfix`/`refactor` và `high`).
- `loop.waiting(ctx, "breakdown")`: `breakdown.over` chưa có dấu khớp.
- `loop.reopen_entry` ghi phiên bản của mọi output; `_closable`: stage không có output cần duyệt đóng khi một output đổi phiên bản.
- `commands.confirm` nhận `TSK-n` vượt ngưỡng: in `Code`, lý do, số file; ghi dấu. `reject task-plan`.
- `packages.human(ctx, "breakdown")`: mỗi task chờ: số file, ngưỡng, `Code`, lý do, lệnh.
- INV-001 ở stage sau gặp `design.md` chưa duyệt của việc đã bỏ `design`: thông báo nêu “việc đã bỏ `design` nhưng còn bản chưa duyệt: người chạy `aw approve design`, hoặc mở lại `require` để không bỏ nữa”; `approve design` chạy được trong tình trạng đó.

- [ ] **Step 1: Test**

```python
def test_small_plan_needs_no_person_and_implement_is_next(flow): ...   # "implement chưa làm, thuộc lát SP4b2"
def test_wide_task_waits_for_confirm_and_widening_asks_again(flow): ...
def test_bugfix_skipping_design_goes_to_breakdown(flow): ...
def test_high_bugfix_cannot_skip_design(flow): ...
def test_chore_never_runs_design(flow): ...
def test_reopened_breakdown_closes_when_the_plan_changes(flow): ...
def test_skip_after_unapproved_design_explains_the_way_out(flow): ...
def test_reject_task_plan_gives_work(flow): ...
```

- [ ] **Step 2:** Chạy → FAIL. - [ ] **Step 3:** Viết. - [ ] **Step 4:** `pytest`, `mypy` sạch.
- [ ] **Step 5:** Commit `feat(aw): breakdown trong vòng chạy, bỏ stage (Task 8)`.

### Task 9: Danh sách làm lại

**Files:** Create `src/aw/redo.py`, `tests/engine/test_redo.py`; Modify `store.py`, `loop.py`, `commands.py`, `packages.py`, `cli.py`.

**Interfaces — Produces:**
- `store._save`: khi có `built_from`, ghi `state.artifacts[a]["built_parts"] = {input: parts}` cho input có phiên bản hiện tại đúng bằng `built_from`.
- `@dataclass(frozen=True) class Redo: marked: List[Tuple[str, str]]; kept: List[str]; added: List[str]; removed: List[str]` — `marked` là (id, lý do).
- `redo.compute(ctx, stage) -> Redo`: so `built_parts` với phần hiện tại của input. `design`: `DEC`, `DES` có `Serves` giao `REQ` đã đổi hay bị xoá. `breakdown`: `TSK` có `Serves` giao `REQ` đã đổi, hoặc `Based on` giao `DEC` đã đổi. `added`/`removed`: mã `REQ`, `DEC` mới hay mất.
- `loop._work` ghi `marked` vào `state.redo` dạng `{"stage", "id", "reason", "by": "machine"}` (không trùng); stage xong thì xoá mục của stage.
- `aw redo add <mã> <lý do>`: mã phải là mục có thật của stage hiện tại; `by: "agent"`; không có lệnh xoá.
- Gói `work`: mục `## Redo` gồm danh sách, mục mới, mục mất. `packages.human` khi duyệt lại `design`: “làm lại” và “giữ nguyên”.

- [ ] **Step 1: Test**

```python
def test_changed_requirement_marks_what_serves_it(tmp_path): ...     # DEC-1, DES-1 marked; DES-2 kept
def test_changed_decision_marks_tasks_based_on_it(tmp_path): ...
def test_agent_adds_but_cannot_remove(flow): ...
def test_reopened_require_shows_the_list_to_agent_and_person_then_clears(flow): ...
```

- [ ] **Step 2:** Chạy → FAIL. - [ ] **Step 3:** Viết. - [ ] **Step 4:** `pytest`, `mypy` sạch.
- [ ] **Step 5:** Commit `feat(aw): danh sách làm lại (Task 9)`.

### Task 10: Kịch bản đầu cuối, repo thật, đóng lát

**Files:** Modify `tests/engine/test_e2e.py`, `tests/engine/fake_judge.py` nếu cần, `PROGRESS.md`, file plan này.

- [ ] **Step 1:** Thêm vào `World` `to_design_done()`, đổi `assert_design_is_next` thành `assert_implement_is_next` (stderr chứa `implement`, `SP4b2`). Viết kịch bản spec §5.8, mỗi cái một test `test_e2e_<tên>`: `feature_through_breakdown`, `high_design_four_steps_and_change`, `edit_a_chosen_decision`, `design_without_decisions`, `bugfix_skips_design`, `high_bugfix_cannot_skip`, `chore_has_no_design`, `wide_task_confirm_then_widen`, `reopen_require_lists_redo`, `design_judge_fails`.
- [ ] **Step 2:** `python tools/build.py --out dist/aw.pyz && AW_PYZ=dist/aw.pyz .venv/bin/pytest tests/engine/test_e2e.py` → mọi test đạt. Chạy hai lần build, so `sha256sum` bằng nhau.
- [ ] **Step 3:** Đối chiếu: không mã nào của `design`, `breakdown` còn `Pending` (thêm khẳng định vào `test_no_pending_in_plan_and_require`, đổi tên `test_no_pending_in_implemented_stages`).
- [ ] **Step 4:** Commit `feat(aw): kịch bản đầu cuối SP4b1 (Task 10)`, push, `gh run watch`; đỏ thì sửa trong task này.
- [ ] **Step 5 (người):** Repo thật: người cài `aw` vào repo engine (đích `v2`), duyệt lời khai (tắt sast, sca, kiểm danh tiếng kèm lý do), đi một thay đổi nhỏ tới hết `breakdown`. Agent chuẩn bị câu lệnh và nháp; **không** tự gõ lệnh của người, không tự đánh dấu đạt. Ghi kết quả vào mục dưới đây.
- [ ] **Step 6:** Chỗ spec sai khi hiện thực ghi vào `docs/decisions.md` và sửa spec; `PROGRESS.md`: SP4b1 xong, bước tiếp theo SP4b2. Commit, push.

## Kết quả thử repo thật

**Ghi chép giữa chừng (2026-12-10, lần thử chung SP4b1/SP4b2, việc `2026-12-10-m5-aw-records`, bugfix M5 của D-115):** đã đi qua `plan`, `require`, `design`, `breakdown` (mỗi stage chấm ở phiên khác bằng subagent) và vào `implement`; lượt test ở điểm xuất phát đạt. Chưa có kết luận đạt cho lát nào. Phát hiện:

1. **Lỗi engine, đã sửa (D-128):** `aw save` kết quả chấm viết tay nhận con trỏ không giải được (`src:1.P1` thay `src:1.1`), dùng hết bản ghi giao; INV-016 rồi chặn `aw next` ở bước `fix` và không còn đường chấm lại. Nay `save_result` từ chối ngay.
2. **Lỗi engine, chưa sửa:** `aw save` một `work-item.md` sửa tay chỉ commit `state.json` (ghi digest mới), không commit chính file; bản trong git lệch `state.json` tới khi commit tay.
3. **Chưa có đường ra khi kẹt kiểu 1:** muốn gỡ phải đổi nội dung `work-item` để phiên bản đổi và kết quả chấm cũ hết hiệu lực; `aw reopen` không làm điều đó.
4. **Môi trường:** lệnh `python3 -m pytest` của lời khai tìm theo `PATH`; thiếu venv của repo trong `PATH` thì lượt test ở điểm xuất phát hỏng (`No module named pytest`) và dừng chờ người. Checklist nên nhắc giữ venv trong `PATH` khi chạy `aw`.
5. Đổi chỉ cột `Ref` của `work-item` kéo `require`, `design`, `breakdown` phải lưu lại và chấm lại dù nội dung không đổi (đúng thiết kế: artifact dựng từ phiên bản cũ), tốn ba lượt chấm.

---

**Chưa chạy (phần còn lại).** Người làm; agent chưa gõ lệnh nào của người và chưa đánh dấu đạt. Nháp lời khai:
`docs/trial/SP4b1-repo.md` (đã qua `aw declaration check` trên một bản clone tạm; `approve` và các bước sau chưa được
chạy thử trên repo thật). `Judge: none` nghĩa là chấm tay bằng phiên agent mới; muốn chấm bằng lệnh thì điền trước khi
duyệt.

Làm trong một bản clone riêng (`aw init` đổi nhánh của bản đang đứng):

```bash
git clone --branch v2 https://github.com/dangminhphuc/agent-workflow aw-trial && cd aw-trial
python3 tools/build.py --out dist/aw.pyz
python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements-dev.txt   # giữ venv này bật khi mở agent
AW="python3 -I -S $PWD/dist/aw.pyz"
$AW init                                   # tạo nhánh aw/setup và aw/repo.md
E=$(grep '^- Engine:' aw/repo.md)          # giữ dòng phiên bản của bản vừa build
cp docs/trial/SP4b1-repo.md aw/repo.md && sed -i "s|^- Engine:.*|$E|" aw/repo.md
$AW declaration check
$AW approve declaration                    # người, trong terminal
git switch v2 && git merge --no-ff aw/setup && git push origin v2   # người quyết việc đẩy
$AW start <YYYY-MM-DD>-<tên> --target v2
cd ../aw-trial.aw/<YYYY-MM-DD>-<tên>
```

Sau đó mở agent trong thư mục worktree đó với lời: “chạy `aw next` (đường dẫn `.pyz` ở trên), làm đúng gói nhận được,
tới khi gói đòi người”. Người chạy các lệnh gói nêu (`approve`, `answer`, `choose`, `confirm`). Dừng khi `next` báo
“implement chưa làm, thuộc lát SP4b2”; giữ nguyên worktree cho SP4b2.

Lệnh test trong nháp lời khai đã chạy thử (2026-12-03) bằng `runner.execute` trong cây tạm: 1966 đạt, 2 bỏ qua, 1070 giây.
Nó bỏ `test_e2e.py` (cả bộ mất 1727 giây, quá sát giới hạn 1800) và `test_console.py` (3 test cần `PYTHONPATH`). Venv phải
bật ở cả terminal của người lẫn của agent: Python của máy không có pytest.

Ghi kết quả: việc đã chọn, mức rủi ro, số lần người phải gõ lệnh, chỗ engine làm sai hay khó hiểu.

### Lần thử 2026-12-13 (repo 1 `aw-trail`, D-148; duyệt do agent gõ theo D-149/D-150)
Việc `2026-12-13-hien-stderr-khi-test-hong` (bugfix, normal) qua `plan`→`require`→`design`→`breakdown` trọn vẹn bằng bản Release `v2.0.0.dev0`. Người trả lời Q-1, Q-2 (khớp giả định, không mở lại require). Máy bắt đúng: INV-004 (`Based on` chỉ nhận mã quyết định `DEC-`, không nhận `DES-`), INV-013 (dòng `none` trong `## Skipped stages` bị từ chối — phải là bảng rỗng), CAP-breakdown-01 (`Proof` phải khớp lệnh `implement` trong lời khai; khớp phần trước `*` được). Chi phí: sửa `requirements` sau khi duyệt làm chấm lại `require-stage`; trả lời câu hỏi cũng kích hoạt chấm lại; duyệt giữ theo phiên bản nội dung nên `design` chỉ cần lưu lại, không duyệt lại. Người gõ (qua PTY): approve DEC-1 + design, approve requirements ×2, answer ×2 — khoảng 8 lượt.
