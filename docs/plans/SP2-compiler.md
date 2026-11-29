# SP2 — Trình biên dịch interface: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gói Python `aw_compiler` đọc `interface/`, báo lỗi theo `file:dòng`, sinh `interface/generated/overview.md` và `contract.json`, với mỗi mã lỗi có test, và `interface/` thật qua với 0 lỗi chặn.

**Architecture:** Đường ống bốn tầng: bộ đọc Markdown tự viết (khối có số dòng) → dựng mô hình dataclass theo khuôn từng loại file → các hàm kiểm thuần `(Interface) -> list[Diagnostic]` → hai bộ sinh (hợp đồng JSON, trang `generated/`). CLI mỏng `python -m aw_compiler` nối các tầng. Test dựa trên một fixture tối thiểu hợp lệ; mỗi test lỗi sửa một chỗ trên bản sao.

**Tech Stack:** Python ≥ 3.9 (chỉ thư viện chuẩn trong `src/`), pytest, mypy `--strict`, GitHub Actions.

**Spec:** `docs/specs/SP2-compiler.md` (đã duyệt, D-063). Khuôn gốc: `docs/specs/SP1-interface.md` §4–§5. Lý do: `docs/decisions.md` D-061, D-062.

## Global Constraints

- Mọi module `src/` mở đầu `from __future__ import annotations`; không `match`, không `dataclass(slots=…, kw_only=…)`, không `X | Y` ngoài chú thích kiểu (dùng `Optional`/`Union` trong alias). CI chạy Python 3.9.
- `src/aw_compiler/` chỉ import thư viện chuẩn.
- `mypy --strict` sạch trên `src/` và `tests/`: mọi hàm test chú thích `-> None` (mẫu test trong plan bỏ cho gọn).
- Test lỗi kiểm **chứa**: `assert ("X001", "stages/00-start.md", 14) in codes_at(diags)` — một sửa đổi được phép sinh thêm mã khác. Dòng cụ thể do người làm điền theo fixture.
- Đầu ra: UTF-8, LF, kết thúc bằng `\n`; JSON `json.dumps(obj, sort_keys=True, ensure_ascii=False, indent=2) + "\n"`; mảng theo thứ tự nguồn, stage theo `NN`.
- Dòng lỗi: `<path>:<line>: <error|warning> <CODE>: <thông báo tiếng Việt>`; `<path>` = `--root` nối đường dẫn tương đối, dấu `/`. Sắp theo (path, line, code).
- Mã thoát: 0 không lỗi chặn; 1 có lỗi chặn; 2 lỗi dùng lệnh (argparse).
- Không viết cứng số stage ở đâu trong `src/`.
- Agent không bao giờ sửa file trong `interface/` (trừ `generated/` bằng lệnh `generate`) mà chưa có người đồng ý (D-006, spec §9).
- Commit: `feat(compiler): …` / `test(compiler): …` / `docs: …`, kết thúc bằng dòng ghi công của phiên. Push nhánh `v2` sau mỗi task.

## Lỗi nào làm dừng dựng mô hình

`parse_*` trả `None` (và `load_interface` trả `Interface = None`, bỏ qua mọi luật ở `checks/`) **chỉ** khi gặp lỗi cấu trúc:
P001, P003, P010–P015, S001, S010, I001. Các lỗi S011–S013, I002, I003 vẫn dựng mô hình (capability/invariant lỗi trường
vẫn vào mô hình với các trường đọc được), để luật chéo chạy tiếp và người viết thấy nhiều lỗi một lần.

## Bảng mã lỗi (chốt danh sách theo spec §6.2)

Mọi mã ở `src/aw_compiler/codes.py` trong `CODES: dict[str, tuple[Severity, str]]` (mức, mẫu thông báo `str.format`). Thông báo là mẫu gợi ý; người làm được chỉnh câu chữ.

| Mã | Mức | Luật spec | Khi nào |
|---|---|---|---|
| P001 | error | 1 | cấu trúc ngoài tập: heading `####`+, dòng mở bằng `<`+chữ cái, khối code không đóng |
| P002 | error | §6.1 Thư mục | file lạ trong `interface/` |
| P003 | error | 1 | bảng hỏng: thiếu dòng phân cách, số ô khác số cột |
| P010 | error | 1 | thiếu mục bắt buộc; thiếu file bắt buộc (`overview.md`, `invariants.md`, `job-types.md`, thư mục `stages/` rỗng) → dòng 1 của đường dẫn thiếu |
| P011 | error | 1 | mục lạ (heading không có trong khuôn) |
| P012 | error | 1 | sai thứ tự mục |
| P013 | error | 1 | mục bắt buộc rỗng |
| P014 | error | 1 | bảng sai cột (header khác khuôn) |
| P015 | error | 1 | loại khối không được phép trong mục (vd. bảng trong mục văn xuôi, đoạn văn trong mục chỉ-gạch) |
| S001 | error | §6.1 | tên file stage sai mẫu `NN-<id>.md`, hoặc `<id>` khác `# Stage: <id>` |
| S002 | error | §6.1 | `NN` không liên tiếp từ `00` |
| S010 | error | §6.1 | heading capability sai mẫu `CAP-<id>-NN — <tên>` hoặc `<id>` khác stage |
| S011 | error | §6.1 | `NN` capability nhỏ hơn số trước (bằng nhau là trùng → X003) |
| S012 | error | §6.1 | trường capability thiếu / thừa / sai thứ tự / lặp, hoặc gạch không phải trường trong khối |
| S013 | error | §6.1 | gạch `Rationale` không mở bằng "Đã loại:" |
| I001 | error | §6.1 | heading invariant sai mẫu `INV-NNN — <tên>` |
| I002 | error | §6.1 | `NNN` nhỏ hơn số trước (bằng nhau → X003) |
| I003 | error | §6.1 | trường invariant thiếu / thừa / sai thứ tự / lặp, hoặc gạch không phải trường |
| I010 | error | 7 | `Warned from` không đứng trước mọi stage ở `Checked at`, hoặc đi với `all` |
| I011 | error | 11 | `Only for` chứa job type không có |
| J001 | error | 10 | `Optional`/`Skipped` chứa stage không có |
| J002 | error | 10 | stage vừa Optional vừa Skipped |
| J010 | error | 10 | Added artifacts: job type không có |
| J011 | error | 10 | `Produced by` hay một mục `Consumed by` không phải stage có thật, hoặc `Produced by` không đứng trước mọi stage ở `Consumed by` |
| J012 | error | 10 | `Produced by` là stage Skipped của chính job type |
| J013 | error | 10 | `Consumed by` không khớp hai chiều với dòng Input `Required: no` |
| J020 | error | 12 | `## Why` thiếu gạch `` `<job type>`: `` cho một job type |
| O001 | error | 9 | bảng `Stage \| Một câu` không đúng các stage theo thứ tự |
| O002 | error | 9 | bảng Quyền: stage thiếu, lặp, hay không có |
| O003 | error | 9 | bảng Kịch bản không đúng các stage theo thứ tự |
| O004 | error | 1 | mục Luồng thiếu khối code sơ đồ |
| X001 | error | 2 | giá trị trường / ô không có trong bảng Giá trị cho đúng nhãn Dùng ở |
| X002 | error | 2 | ô cột tên sai dạng |
| X003 | error | 3 | mã hay tên trùng (CAP, INV, job type, stage) |
| X004 | error | 3 | một artifact có hơn một nơi tạo |
| X005 | error | 3 | chữ trong backtick không phải tên / mã có thật / giá trị |
| X010 | error | 4 | artifact ở Input không nơi nào tạo |
| X011 | error | 4 | Input `Required: yes` không do stage đứng trước tạo |
| X012 | error | 5 | artifact ở Output không có capability nhận |
| X013 | error | 5 | capability ghi artifact không có trong Output của stage |
| X014 | error | 6 | Approval `yes` không có capability `human` nhận |
| G001 | error | 8 | `generated/overview.md` thiếu hoặc khác kết quả sinh |
| W001 | warning | Cảnh báo | `## Definition` của trang stage quá 2 câu |
| W002 | warning | Cảnh báo | Fail/Pass example quá 1 dòng nguồn |
| W003 | warning | Cảnh báo | `Not in this stage` hay `Rationale` quá 5 gạch |
| W004 | warning | Cảnh báo | `Why` của invariant quá 1 câu |

## Review Focus

1. **Dòng nối thụt 2–3 khoảng trắng của danh sách số** (`interface/overview.md:75-79`) bị đọc thành gạch con hay đoạn mới → test `test_ordered_item_continuation` ở Task 2.
2. **`- X: …` ngoài khối CAP/INV** (gạch "Đã loại: …", gạch "`feature`: …") bị coi là trường → test `test_rationale_colon_is_not_field` ở Task 3 và `test_why_bullets_are_plain` ở Task 4.
3. **Heading liền dòng bảng hay đoạn văn, không dòng trống** (`## Input` rồi `| Artifact`; `## Added artifacts` rồi đoạn văn) → test `test_heading_without_blank_line` ở Task 2.
4. **`design` vừa là stage vừa là artifact** bị báo trùng (X003) hay lẫn khi tra backtick → test `test_stage_and_artifact_same_name_ok` ở Task 6.
5. **Lỗi ở một file làm dừng cả lần chạy**, người viết chỉ thấy một lỗi mỗi lần → test `test_errors_in_two_files_both_reported` ở Task 5.

---

## Cấu trúc file

```
pyproject.toml                       cấu hình gói (src layout), pytest, mypy strict
requirements-dev.txt                 pytest, mypy (ghim phiên bản)
.github/workflows/compiler.yml       CI Linux, Python 3.9 + 3.x
src/aw_compiler/
  __init__.py
  __main__.py                        gọi cli.main
  cli.py                             argparse: check | generate | contract
  codes.py                           Severity, CODES
  diagnostics.py                     Diagnostic, format, sắp xếp
  markdown.py                        bộ đọc: khối có số dòng, tách mục
  model.py                           dataclass của mô hình
  names.py                           tách tên trong ô, trích backtick, đếm câu
  parse_stage.py                     trang stage → Stage
  parse_invariants.py                invariants.md → InvariantsFile
  parse_job_types.py                 job-types.md → JobTypesFile
  parse_overview.py                  overview.md → Overview
  load.py                            thư mục → Interface (+ P002)
  checks/__init__.py                 ALL_CHECKS, run_checks
  checks/values.py                   X001, X002
  checks/refs.py                     X003, X004, X005
  checks/flow.py                     X010–X014, I010, I011, J001–J013, J020, O001–O003
  checks/length.py                   W001–W004
  derive.py                          phần suy ra dùng chung cho contract và generated
  contract.py                        build_contract, dump_json
  generated.py                       render_overview
tests/compiler/
  conftest.py                        fixture `minimal_root`, helper `mutate`, `codes_at`
  fixtures/minimal/…                 interface tối thiểu hợp lệ
  fixtures/minimal.contract.json     hợp đồng vàng
  test_*.py                          theo task
```

---

### Task 1: Khung dự án, mã lỗi, Diagnostic

**Files:**
- Create: `pyproject.toml`, `requirements-dev.txt`, `.gitignore`, `.github/workflows/compiler.yml`, `src/aw_compiler/__init__.py`, `src/aw_compiler/codes.py`, `src/aw_compiler/diagnostics.py`
- Test: `tests/compiler/test_diagnostics.py`

**Interfaces:**
- Produces:
  - `codes.Severity = Literal["error", "warning"]`; `codes.CODES: dict[str, tuple[Severity, str]]` — đủ mọi mã ở Bảng mã lỗi.
  - `diagnostics.Diagnostic` (dataclass frozen): `code: str`, `path: str`, `line: int`, `message: str`; property `severity -> Severity` (tra `CODES`).
  - `diagnostics.diag(code: str, path: str, line: int, **kw: object) -> Diagnostic` — message = `CODES[code][1].format(**kw)`.
  - `diagnostics.format_diag(d: Diagnostic) -> str`; `diagnostics.sort_diags(ds: Iterable[Diagnostic]) -> list[Diagnostic]`; `diagnostics.has_errors(ds) -> bool`.

- [x] **Step 1: Môi trường dev.** `python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt && .venv/bin/pip install -e .` (`.venv/` trong `.gitignore`). `pyproject.toml`: setuptools, `package-dir = {"" = "src"}`, `requires-python = ">=3.9"`; `[tool.pytest.ini_options] testpaths = ["tests"]`; `[tool.mypy] strict = true, python_version = "3.9", files = ["src", "tests"]`. `requirements-dev.txt` ghim `pytest` và `mypy` ở bản mà `requires-python` trên PyPI còn nhận 3.9 (kiểm trên PyPI, không đoán), và `mypy` còn nhận `python_version = "3.9"`. Nếu `python3 -m venv` báo thiếu `ensurepip`: dừng, nhờ người chạy `! sudo apt install python3.12-venv`. Cài cần mạng.

- [x] **Step 2: Test hỏng**

```python
def test_format_error():
    d = diag("S012", "interface/stages/03-breakdown.md", 12, detail="thiếu Rule")
    assert format_diag(d) == "interface/stages/03-breakdown.md:12: error S012: " + d.message

def test_format_warning():
    assert format_diag(diag("W001", "a.md", 3)).startswith("a.md:3: warning W001: ")

def test_sort_by_path_line_code():
    ds = [diag("X001", "b.md", 1), diag("S012", "a.md", 9), diag("P001", "a.md", 9)]
    assert [(d.path, d.line, d.code) for d in sort_diags(ds)] == [("a.md", 9, "P001"), ("a.md", 9, "S012"), ("b.md", 1, "X001")]

def test_has_errors_ignores_warnings():
    assert not has_errors([diag("W001", "a.md", 1)])

def test_codes_table_complete():
    expected = {"P001","P002","P003","P010","P011","P012","P013","P014","P015","S001","S002","S010","S011","S012","S013",
                "I001","I002","I003","I010","I011","J001","J002","J010","J011","J012","J013","J020",
                "O001","O002","O003","O004","X001","X002","X003","X004","X005","X010","X011","X012","X013","X014",
                "G001","W001","W002","W003","W004"}
    assert set(CODES) == expected
    assert all(CODES[c][0] == "warning" for c in expected if c.startswith("W"))
```

Mẫu thông báo nhận `**kw` tuỳ mã; test truyền thừa kw không lỗi (dùng `format_map` với dict mặc định trả `""` cho khoá thiếu).

- [x] **Step 3: Chạy** `.venv/bin/pytest tests/compiler/test_diagnostics.py -v` → FAIL (import).
- [x] **Step 4: Viết** `codes.py`, `diagnostics.py`.
- [x] **Step 5: Chạy** pytest → PASS; `.venv/bin/mypy` → `Success`.
- [x] **Step 6: CI sớm.** Tạo `.github/workflows/compiler.yml`: `on: [push, pull_request]`; `ubuntu-latest`, matrix `python-version: ["3.9", "3.x"]`; bước checkout, setup-python, `pip install -r requirements-dev.txt -e .`, `pytest`, `mypy`. (Task 12 thêm bước `check`.)
- [x] **Step 7: Commit** `feat(compiler): khung gói, bảng mã lỗi, Diagnostic`, push, rồi `gh run watch` (hoặc `gh run list --branch v2 -L 1`) → cả hai job xanh. Job 3.9 đỏ vì phiên bản công cụ → sửa ghim trước khi sang Task 2.

---

### Task 2: Bộ đọc Markdown

**Files:**
- Create: `src/aw_compiler/markdown.py`
- Test: `tests/compiler/test_markdown.py`

**Interfaces:**
- Consumes: `diag` (Task 1).
- Produces (dataclass frozen, mọi `line` đếm từ 1):
  - `Heading(level: int, text: str, line: int)`
  - `Table(header: tuple[str, ...], rows: tuple[tuple[str, ...], ...], line: int, row_lines: tuple[int, ...])` — ô đã `strip()`, giữ backtick.
  - `ListItem(ordered: bool, text: str, line: int, end_line: int)` — `text` không có dấu đầu dòng; dòng nối và gạch con nối vào bằng `\n`, bỏ phần thụt chung.
  - `Paragraph(text: str, line: int, end_line: int)`; `CodeBlock(text: str, line: int, end_line: int)`; `Table` và `Heading` cũng có `end_line`
  - `Block = Union[Heading, Table, ListItem, Paragraph, CodeBlock]`
  - `lex(text: str, path: str) -> tuple[list[Block], list[Diagnostic]]`
  - `Section(heading: Heading, blocks: list[Block])`; `split_sections(blocks: list[Block], level: int) -> tuple[list[Block], list[Section]]` — trả (khối trước heading đầu tiên của mức đó, các mục).
  - `prose_text(lines: list[str], blocks: list[Block]) -> str` — **cắt nguyên văn nguồn**: `"\n".join(lines[blocks[0].line - 1 : blocks[-1].end_line]).strip()`; `[]` → `""`. Không dựng lại Markdown từ khối, để văn xuôi trong hợp đồng đúng từng ký tự như file người (spec §7).

Luật đọc (spec §5): heading là khối một dòng, không cần dòng trống quanh nó. Dòng mở bằng `|` bắt đầu bảng (dòng 2 phải là dòng phân cách `|---|…`, không thì P003). Tách ô theo `|` không nằm trong cặp backtick. Dòng mở bằng `- ` hay `\d+\. ` bắt đầu mục danh sách. Dòng thụt ≥ 2 khoảng trắng ngay sau một mục thuộc mục đó (gạch con nếu mở bằng `- `). Dòng trống kết thúc đoạn và mục. `` ``` `` mở/đóng khối code. P001: heading mức ≥ 4, dòng mở bằng `<` + chữ cái, khối code không đóng.

- [x] **Step 1: Test hỏng** — mỗi test gọi `lex(src, "f.md")`:
  - `test_heading_without_blank_line`: `"## Input\n| A | B |\n|---|---|\n| x | y |\n"` → `[Heading(2,"Input",1), Table(("A","B"),(("x","y"),),2,(4,))]`, không lỗi.
  - `test_table_pipe_inside_backticks`: hàng `` | `a|b` | c | `` → ô `` "`a|b`" ``, `"c"`.
  - `test_table_empty_cell`: `| x |  |` → ô thứ hai `""`.
  - `test_table_missing_separator`: → một lỗi `P003` dòng 1.
  - `test_table_wrong_cell_count`: → `P003` ở đúng dòng hàng.
  - `test_list_item_field_with_sublist`: `"- Rule: a\n  - b\n  - c\n- Judged by: machine\n"` → hai `ListItem`; cái đầu `text == "Rule: a\n- b\n- c"`, `line=1`, `end_line=3`.
  - `test_ordered_item_continuation`: `"1. ab\n   cd\n2. ef\n"` → hai mục `ordered=True`, `text == "ab\ncd"`, `end_line=2`.
  - `test_paragraph_multiline`: hai dòng liền → một `Paragraph`, `text` giữ `\n`.
  - `test_code_block`: nội dung giữ nguyên, `line` = dòng mở; không đóng → `P001`.
  - `test_h4_rejected`, `test_html_block_rejected` (`"<div>\n"` → P001), `test_inline_angle_ok` (`"CAP-<stage>-NN là mẫu\n"` → không lỗi).
  - `test_split_sections` và `test_prose_text_verbatim` (đoạn + danh sách số có dòng nối thụt 3 khoảng trắng → chuỗi đúng từng ký tự như nguồn, gạch liền nhau không chèn dòng trống).
- [x] **Step 2: Chạy** → FAIL.
- [x] **Step 3: Viết** `markdown.py`.
- [x] **Step 4: Chạy** pytest + mypy → PASS.
- [x] **Step 5: Commit** `feat(compiler): bộ đọc Markdown theo khuôn`.

---

### Task 3: Fixture tối thiểu, mô hình, đọc trang stage

**Files:**
- Create: `tests/compiler/fixtures/minimal/{overview.md, invariants.md, job-types.md, stages/00-start.md, stages/01-finish.md}`, `tests/compiler/conftest.py`, `src/aw_compiler/model.py`, `src/aw_compiler/names.py`, `src/aw_compiler/parse_stage.py`
- Test: `tests/compiler/test_parse_stage.py`

**Fixture tối thiểu** (nội dung cụ thể do người làm viết, phải có đủ các thứ sau để mọi luật có chỗ để thử; dùng tiếng Việt như `interface/` thật):
- Stage `start` (00): bảng Input một dòng `result` `Required: no` (vòng lặp, như `operational-feedback` vào `plan`; Input nào khác cũng sẽ là X010 vì không có stage trước); Output `brief` Approval `yes`; capability `CAP-start-01` (`human`, `brief`, có Pass example) và `CAP-start-02` (`machine`, `brief`).
- Stage `finish` (01): Input `brief` yes, `extra-evidence` no; Output `result` Approval `no`; `CAP-finish-01` (`agent`, `result`).
- `invariants.md`: phần mở đầu là danh sách gạch có chữ đậm; `INV-001` `Checked at: finish`, `Warned from: start`, `Only for: quick`.
- `job-types.md`: job type `quick`, Optional `start`, Skipped `—`; Added artifacts `quick | extra-evidence | start | finish | …`; `## Why` có gạch `` `quick`: … `` và một gạch chung.
- `overview.md`: đủ 10 mục spec §6.1 theo thứ tự; Luồng có khối code + bảng 2 stage; Quyền có một ô gộp `start, finish`; Giá trị có mọi giá trị dùng ở fixture (`machine`, `agent`, `human`, `` `yes` / `no` `` hai lần với "Required (Input)" và "Approval (Output)", `all`); một mục danh sách số có dòng nối thụt 3 khoảng trắng; Kịch bản 2 hàng.
- Mọi chữ trong backtick hợp lệ; Definition mỗi stage ≤ 2 câu; Not in this stage / Rationale ≤ 5 gạch, gạch Rationale mở "Đã loại:"; mỗi Fail example một dòng.

**Interfaces:**
- Produces `model.py` (dataclass frozen; chuỗi giữ nguyên như nguồn, chưa kiểm giá trị):
  - `Field(name: str, value: str, line: int, end_line: int)`
  - `InputRow(artifact: str, required: str, used_for: str, line: int)`; `OutputRow(artifact: str, approval: str, description: str, line: int)`
  - `Capability(id: str, name: str, line: int, fields: tuple[Field, ...])` với property `rule`, `judged_by`, `artifacts -> tuple[str, ...]`, `fail_example`, `pass_example -> Optional[str]` (tra `fields`; thiếu → `""`/`None`).
  - `Stage(id: str, order: int, path: str, definition: str, definition_line: int, inputs: tuple[InputRow, ...], outputs: tuple[OutputRow, ...], capabilities: tuple[Capability, ...], not_in_stage: tuple[ListItem, ...], rationale: tuple[ListItem, ...], text: str)` — `text` là nội dung file (cho luật backtick).
  - (Task 4, 5 thêm `Invariant`, `InvariantsFile`, `JobType`, `AddedArtifact`, `JobTypesFile`, `ValueRow`, `PermissionRow`, `Overview`, `Interface` vào cùng file.)
- Produces `names.py`:
  - `split_names(cell: str) -> list[str]` — `"—"` → `[]`; tách dấu phẩy, bỏ backtick, `strip()`.
  - `is_name(s: str) -> bool` — khớp `^[a-z0-9-]+$`.
  - `backtick_spans(text: str) -> list[tuple[str, int]]` — (chữ, dòng tương đối từ 1), bỏ khối code.
  - `count_sentences(text: str) -> int` — luật spec §6.2 Cảnh báo.
- Produces `parse_stage.parse_stage(path: str, text: str) -> tuple[Optional[Stage], list[Diagnostic]]` — `order` lấy từ `NN` tên file; mã S001, S010, S011, S012, S013, P010–P015.
- Produces `conftest.py`: fixture `minimal_root(tmp_path) -> Path` (bản sao fixture); `mutate(root: Path, rel: str, old: str, new: str) -> None` (assert `old` có đúng một lần); `mutate_all(root: Path, old: str, new: str) -> None` (thay mọi lần trong mọi file `.md`, assert có ít nhất một); `codes_at(diags) -> set[tuple[str, str, int]]` — (mã, đường dẫn bỏ tiền tố `"interface/"`, dòng); mọi test gọi `load_interface(root, display_root="interface")`.

Mục trang stage theo thứ tự: `Definition` (chỉ đoạn văn), `Input` (một bảng `Artifact|Required|Used for`), `Output` (một bảng `Artifact|Approval|Description`), `Capabilities` (chỉ các mục `###`), `Not in this stage`, `Rationale` (chỉ gạch). Trường capability: thứ tự `Rule, Judged by, Artifact, Fail example, [Pass example]`; dòng trường = `ListItem` có `text` khớp `^(Rule|Judged by|Artifact|Fail example|Pass example): ` (spec §5); `Field.value` là phần sau `: `.

- [x] **Step 1: Viết fixture** và `test_fixture_stages_parse_clean`: `parse_stage` trên hai file → 0 lỗi; `start.capabilities[0].pass_example` khác `None`; `finish.inputs[1] == InputRow("extra-evidence", "no", …)`.
- [x] **Step 2: Test hỏng** (dùng `mutate` + `parse_stage`, assert đúng `(mã, dòng)`):
  - `test_missing_section` (xoá `## Rationale` và gạch của nó → P010), `test_section_order` (đổi chỗ Input/Output → P012), `test_extra_section` (→ P011), `test_empty_definition` (→ P013), `test_input_wrong_columns` (`Used for` → `Use` → P014), `test_table_in_rationale` (→ P015).
  - `test_filename_id_mismatch` (S001), `test_cap_heading_wrong_stage` (`CAP-finish-01` trong `start` → S010), `test_cap_number_decreasing` (`CAP-start-02` trước `CAP-start-01` → S011), `test_cap_field_missing` / `_order` / `_duplicate` / `_unknown_bullet` (S012 ở dòng trường lỗi), `test_rationale_prefix` (S013).
  - `test_rationale_colon_is_not_field`: gạch Rationale `- Đã loại: Rule: x` → không S012, không lỗi.
  - `test_field_multiline_value`: Rule có gạch con → `rule` chứa `"\n- "`, không lỗi.
  - `test_cap_number_gap_ok`: `CAP-start-01`, `CAP-start-03` → không lỗi.
  - `names`: `test_split_names_dash`, `test_split_names_backticks`, `test_count_sentences_ignores_backtick_dots` (`` "Dùng `a.b` ở đây. Câu hai." `` → 2).
- [x] **Step 3: Chạy** → FAIL. **Step 4: Viết** `model.py`, `names.py`, `parse_stage.py`, `conftest.py`. **Step 5: Chạy** pytest + mypy → PASS.
- [x] **Step 6: Commit** `feat(compiler): mô hình, đọc trang stage, fixture tối thiểu`.

---

### Task 4: Đọc `invariants.md` và `job-types.md`

**Files:**
- Create: `src/aw_compiler/parse_invariants.py`, `src/aw_compiler/parse_job_types.py`
- Modify: `src/aw_compiler/model.py`
- Test: `tests/compiler/test_parse_invariants.py`, `tests/compiler/test_parse_job_types.py`

**Interfaces:**
- Consumes: `lex`, `split_sections`, `prose_text`, `Field`, `split_names`.
- Produces (model):
  - `Invariant(id: str, name: str, line: int, fields: tuple[Field, ...])`, property `rule`, `checked_at -> tuple[str, ...]` (`split_names`), `warned_from -> Optional[str]`, `only_for -> tuple[str, ...]`, `fail_example`, `why`.
  - `InvariantsFile(path: str, intro: str, invariants: tuple[Invariant, ...], text: str)`
  - `JobType(id: str, definition: str, optional: tuple[str, ...], skipped: tuple[str, ...], line: int, raw_cells: tuple[str, ...])`
  - `AddedArtifact(job_type: str, artifact: str, produced_by: str, consumed_by: tuple[str, ...], description: str, line: int, raw_cells: tuple[str, ...])`
  - `JobTypesFile(path: str, intro: str, types: tuple[JobType, ...], added_intro: str, added: tuple[AddedArtifact, ...], why: tuple[ListItem, ...], text: str)`
  - `parse_invariants(path: str, text: str) -> tuple[Optional[InvariantsFile], list[Diagnostic]]` — mã I001, I002, I003, P010–P015. Trường: `Rule, Checked at, [Warned from], [Only for], Fail example, Why`.
  - `parse_job_types(path: str, text: str) -> tuple[Optional[JobTypesFile], list[Diagnostic]]` — H1 `Job types`; mục `## Job types` (bảng `Job type|Definition|Optional|Skipped`), `## Added artifacts` (văn xuôi + bảng `Job type|Artifact|Produced by|Consumed by|Description`), `## Why` (chỉ gạch). `raw_cells` giữ ô gốc cho X002.

- [x] **Step 1: Test hỏng:**
  - `test_fixture_invariants_parse_clean`: intro bắt đầu bằng `"- **"`; `invariants[0].warned_from == "start"`, `only_for == ("quick",)`.
  - `test_inv_heading_bad` (I001), `test_inv_number_not_increasing` (I002), `test_inv_field_order` / `_missing_why` (I003).
  - `test_fixture_job_types_parse_clean`: `types[0].optional == ("start",)`, `skipped == ()`, `added[0].consumed_by == ("finish",)`, `added_intro` khác rỗng.
  - `test_why_bullets_are_plain`: gạch `` - `quick`: … `` không bị coi là trường, không lỗi.
  - `test_added_section_paragraph_right_after_heading`: đoạn văn liền `## Added artifacts` → đọc được.
  - `test_job_types_wrong_columns` (P014).
- [x] **Step 2–4:** chạy FAIL → viết → PASS (pytest + mypy).
- [x] **Step 5: Commit** `feat(compiler): đọc invariants và job-types`.

---

### Task 5: Đọc `overview.md`, nạp thư mục

**Files:**
- Create: `src/aw_compiler/parse_overview.py`, `src/aw_compiler/load.py`
- Modify: `src/aw_compiler/model.py`
- Test: `tests/compiler/test_parse_overview.py`, `tests/compiler/test_load.py`

**Interfaces:**
- Produces (model):
  - `Concept(name: str, meaning: str, line: int)`
  - `ValueRow(values: tuple[str, ...], used_in: str, meaning: str, line: int, raw: str)` — `values` tách ô Giá trị theo ` / ` rồi bỏ backtick.
  - `PermissionRow(stages: tuple[str, ...], write: str, run: str, network: str, production: str, line: int)`
  - `FlowRow(stage: str, summary: str, line: int)`; `ScenarioRow(stage: str, line: int)`
  - `Overview(path: str, concepts: tuple[Concept, ...], flow_diagram: str, flow_diagram_line: int, flow_rows: tuple[FlowRow, ...], completion: str, untrusted_content: str, permissions_intro: str, permission_rows: tuple[PermissionRow, ...], values: tuple[ValueRow, ...], scenario_rows: tuple[ScenarioRow, ...], text: str)`
  - `Interface(root: str, stages: tuple[Stage, ...], invariants: InvariantsFile, job_types: JobTypesFile, overview: Overview)`
  - `parse_overview(path: str, text: str) -> tuple[Optional[Overview], list[Diagnostic]]` — H1 và 9 mục H2 đúng chữ và thứ tự ở bảng spec §6.1; loại khối mỗi mục theo cột Khuôn; Luồng không có khối code → O004.
  - `load_interface(root: Path, display_root: str) -> tuple[Optional[Interface], list[Diagnostic]]` — đọc mọi file, gom mọi lỗi của mọi file (không dừng ở file đầu); `Interface` là `None` khi một file không dựng được. `Stage.path` v.v. = `display_root + "/" + rel`. Mã P002 cho file ngoài danh sách cho phép (spec §6.1 Thư mục; `generated/overview.md` được phép); S002 cho `NN` không liên tiếp.

- [x] **Step 1: Test hỏng:**
  - `test_fixture_overview_parse_clean`: `values` có hai hàng `("yes","no")`; `permission_rows[0].stages == ("start","finish")`; `completion` chứa dòng nối của mục số.
  - `test_overview_heading_renamed` (`## Giá trị` → `## Values` → P011 + P010), `test_overview_missing_diagram` (O004), `test_overview_table_in_prose` (bảng trong `## Nội dung không tin cậy` → P015).
  - `test_load_minimal_clean`: `load_interface` → `Interface` có 2 stage theo thứ tự, 0 lỗi.
  - `test_stray_file` (`notes.md` → P002 dòng 1), `test_generated_allowed` (`generated/overview.md` có mặt → không P002), `test_stage_number_gap` (`01-finish.md` → `02-finish.md` → S002), `test_missing_invariants_file` (xoá `invariants.md` → P010 `invariants.md` dòng 1, `Interface` là `None`), `test_duplicate_cap_still_built` (hai `CAP-start-01` → không S011, `Interface` khác `None`).
  - `test_errors_in_two_files_both_reported`: lỗi P010 ở `overview.md` và S012 ở `stages/00-start.md` → cả hai có trong kết quả.
- [x] **Step 2–4:** FAIL → viết → PASS (pytest + mypy).
- [x] **Step 5: Commit** `feat(compiler): đọc overview, nạp thư mục interface`.

---

### Task 6: Luật giá trị, dạng ô, trùng, backtick (X001–X005)

**Files:**
- Create: `src/aw_compiler/checks/__init__.py`, `src/aw_compiler/checks/values.py`, `src/aw_compiler/checks/refs.py`
- Test: `tests/compiler/test_checks_values_refs.py`

**Interfaces:**
- Produces:
  - `checks.Check = Callable[[Interface], list[Diagnostic]]`; `checks.ALL_CHECKS: list[Check]` (task 7, 8 nối thêm); `checks.run_checks(iface: Interface) -> list[Diagnostic]` (đã sắp).
  - `checks.values.FIELD_LABELS: dict[str, str] = {"Judged by": "Judged by", "Required": "Required (Input)", "Approval": "Approval (Output)", "Checked at": "Checked at (invariant)"}`
  - `checks.values.check_values(iface) -> list[Diagnostic]` (X001): `Judged by`, `Required`, `Approval`, mỗi mục của `Checked at` (cho phép tên stage hoặc giá trị có nhãn "Checked at (invariant)") phải nằm trong `ValueRow.values` có `used_in == FIELD_LABELS[...]`.
  - `checks.values.check_cell_shapes(iface) -> list[Diagnostic]` (X002): cột tên (Artifact, Job type, Stage, Optional, Skipped, Produced by, Consumed by, Required, Approval) → `—` hoặc mọi phần của `split_names` thoả `is_name`; cột Giá trị → các giá trị trong backtick nối bằng ` / `, hoặc một tên.
  - `checks.refs.known_names(iface) -> set[str]` — stage, artifact (Output + Added), job type, CAP, INV, mọi `ValueRow.values`. Dùng lại ở Task 7.
  - `checks.refs.check_duplicates(iface)` (X003 cho CAP, INV, job type, stage; X004 cho artifact tạo ở hơn một nơi — báo ở lần xuất hiện thứ hai); `checks.refs.check_backticks(iface)` (X005 trên `text` của mọi file, trừ khối code, dòng tuyệt đối).

- [x] **Step 1: Test hỏng** (mỗi test: `mutate` → `load_interface` → `run_checks` → `codes_at`):
  - `test_minimal_no_errors`: `run_checks` trên fixture → `[]`.
  - `test_judged_by_unknown` (`Judged by: robot` → X001 đúng dòng), `test_required_maybe` (X001), `test_checked_at_unknown_stage` (X001).
  - `test_name_cell_prose` (ô Artifact `brief và result` → X002), `test_values_cell_slash_ok` (fixture đã có `` `yes` / `no` `` → không X002).
  - `test_duplicate_cap` (X003), `test_duplicate_job_type` (X003), `test_artifact_two_producers` (`result` thêm vào Output của `start` → X004 ở dòng Output `result` của `stages/01-finish.md`, lần xuất hiện thứ hai theo thứ tự stage).
  - `test_stage_and_artifact_same_name_ok`: `mutate_all(root, "brief", "start")` → không X003/X004/X005.
  - `test_backtick_unknown` (`` `foo` `` trong Rationale → X005 đúng dòng), `test_backtick_missing_cap` (`` `CAP-start-09` `` → X005), `test_backtick_in_code_block_ignored`.
- [x] **Step 2–4:** FAIL → viết → PASS (pytest + mypy).
- [x] **Step 5: Commit** `feat(compiler): luật giá trị, dạng ô, trùng, backtick`.

---

### Task 7: Luật luồng, job type, overview (X010–X014, I010–I011, J001–J020, O001–O003)

**Files:**
- Create: `src/aw_compiler/derive.py`, `src/aw_compiler/checks/flow.py`
- Modify: `src/aw_compiler/checks/__init__.py`
- Test: `tests/compiler/test_checks_flow.py`, `tests/compiler/test_derive.py`

**Interfaces:**
- Produces `derive.py` (dùng chung với Task 9, 10):
  - `stage_order(iface) -> dict[str, int]`
  - `producers(iface) -> dict[str, str]` — artifact → stage tạo (Output hoặc `Produced by`); artifact đầu tiên thắng khi trùng (X004 đã báo).
  - `expand_checked_at(inv, iface) -> tuple[str, ...]` — `all` → mọi stage theo thứ tự.
  - `invariants_checked(stage_id, iface) -> list[str]`; `invariants_warned(stage_id, iface) -> list[str]` — từ `Warned from` tới trước stage **sớm nhất** ở Checked at; không lọc Only for.
  - `absent_inputs_allowed(job_type, iface) -> list[tuple[str, str]]` — (stage, artifact): Input `Required: yes` mà nơi tạo thuộc Optional ∪ Skipped của job type (đúng spec §7, không lọc thêm).
- Produces `checks/flow.py`, mỗi hàm thêm vào `ALL_CHECKS`: `check_inputs` (X010, X011: Input `yes` phải có `order(producer) < order(stage)`; Input `no` được mọi nơi tạo), `check_outputs` (X012, X013, X014), `check_invariant_refs` (I010, I011), `check_job_types` (J001, J002, J010–J013), `check_why` (J020), `check_overview_tables` (O001, O002, O003).

- [x] **Step 1: Test hỏng** (`mutate` → `run_checks`):
  - `test_input_never_produced` (X010), `test_required_input_from_later_stage` (`result` ở `start` đổi `no` → `yes` → X011), `test_optional_input_from_later_stage_ok` (fixture → không lỗi).
  - `test_output_without_capability` (X012), `test_cap_artifact_not_in_output` (X013), `test_approval_yes_without_human` (đổi `CAP-start-01` sang `agent` → X014).
  - `test_warned_after_checked` (`Warned from: finish`, `Checked at: start` → I010), `test_warned_with_all` (I010), `test_only_for_unknown` (I011).
  - `test_optional_unknown_stage` (J001), `test_optional_and_skipped` (J002), `test_added_unknown_job_type` (J010), `test_added_produced_after_consumed` (J011), `test_added_consumed_unknown_stage` (J011), `test_added_produced_by_skipped` (J012), `test_added_consumed_without_input` (xoá dòng Input `extra-evidence` → J013), `test_input_without_consumed_by` (thêm `extra-evidence` vào Input của `start` → J013).
  - `test_why_missing_job_type` (J020), `test_why_general_bullet_ok`.
  - `test_flow_table_wrong_order` (O001), `test_permissions_stage_twice` (O002), `test_permissions_stage_missing` (O002), `test_scenario_missing_stage` (O003).
  - `test_derive_*` trên fixture: `invariants_checked("finish") == ["INV-001"]`, `invariants_warned("start") == ["INV-001"]`, `absent_inputs_allowed("quick") == [("finish", "brief")]`; `test_warned_until_earliest_checked`: thêm stage tạm `02-extra.md` (sao từ `finish`, đổi id) vào bản sao; `Warned from: start`, `Checked at: finish, extra` → `invariants_warned` chỉ có ở `start`, không ở `finish`.
- [x] **Step 2–4:** FAIL → viết → PASS (pytest + mypy).
- [x] **Step 5: Commit** `feat(compiler): luật luồng, job type, overview`.

---

### Task 8: Cảnh báo độ dài (W001–W004)

**Files:**
- Create: `src/aw_compiler/checks/length.py`
- Modify: `src/aw_compiler/checks/__init__.py`
- Test: `tests/compiler/test_checks_length.py`

**Interfaces:**
- Produces `check_lengths(iface) -> list[Diagnostic]`: W001 (`count_sentences(stage.definition) > 2`, dòng `definition_line`), W002 (Fail/Pass example `end_line > line`), W003 (`len(not_in_stage) > 5` hay `len(rationale) > 5`, dòng của gạch thứ 6), W004 (`count_sentences(inv.why) > 1`).

- [x] **Step 1: Test hỏng:** `test_definition_three_sentences` (W001), `test_job_type_definition_not_checked` (Definition job type 3 câu → không W001), `test_fail_example_two_lines` (W002), `test_rationale_six_bullets` (W003 ở dòng gạch 6), `test_why_two_sentences` (W004), `test_warnings_only_exit_clean` (`has_errors` = False).
- [x] **Step 2–4:** FAIL → viết → PASS.
- [x] **Step 5: Commit** `feat(compiler): cảnh báo độ dài`.

---

### Task 9: Hợp đồng máy

**Files:**
- Create: `src/aw_compiler/contract.py`, `tests/compiler/fixtures/minimal.contract.json`
- Test: `tests/compiler/test_contract.py`

**Interfaces:**
- Consumes: `derive.*`, `Interface`.
- Produces: `CONTRACT_VERSION = 1`; `build_contract(iface: Interface) -> dict[str, Any]` đúng hình spec §7 (khoá như spec; `pass_example` là `null` khi vắng; `required`/`approval` là bool; `invariants[].checked_at` mở `all`, thêm `checked_at_all: bool` ở **mọi** invariant (quyết định của plan: khoá luôn có mặt, cho người đọc hợp đồng khỏi kiểm vắng); `warned_from` vắng → `null`; `only_for` vắng → `[]`; `permissions` của stage lấy từ hàng Quyền chứa stage đó; `flow.stages[].summary` từ bảng Luồng; `derived.judged_by` sắp chữ cái; `absent_inputs_allowed` là list dict `{"stage","artifact"}`); `dump_json(obj: Any) -> str` theo Global Constraints.

- [x] **Step 1: Test hỏng:**
  - `test_contract_golden`: `dump_json(build_contract(load(minimal)))` == nội dung `minimal.contract.json`. File vàng do người làm viết **tay** từ fixture và spec §7, không sinh bằng mã đang viết rồi chép lại.
  - `test_contract_keys`: khoá cấp cao đúng tập `{"contract_version","concepts","values","flow","completion","untrusted_content","permissions_intro","invariants_intro","stages","invariants","job_types"}`; `job_types` có `intro, added_intro, types, added_artifacts`.
  - `test_contract_drops_rationale`: không chuỗi nào trong JSON chứa chữ Rationale của fixture, cũng không chứa gạch `## Why` của job-types, mục Lý do chung, Kịch bản.
  - `test_values_split`: `values` có hai mục `yes` (một "Required (Input)", một "Approval (Output)").
  - `test_dump_deterministic`: gọi hai lần → cùng chuỗi; kết thúc `"\n"`; có chữ tiếng Việt không bị `\u` hoá.
- [x] **Step 2–4:** FAIL → viết → PASS.
- [x] **Step 5: Commit** `feat(compiler): sinh hợp đồng máy`.

---

### Task 10: Trang `generated/overview.md` và G001

**Files:**
- Create: `src/aw_compiler/generated.py`
- Modify: `src/aw_compiler/checks/__init__.py` (thêm `check_generated(iface, root: Path) -> list[Diagnostic]` — không thuộc `ALL_CHECKS` vì cần đọc đĩa)
- Test: `tests/compiler/test_generated.py`

**Interfaces:**
- Produces: `HEADER = "<!-- Sinh tự động bởi aw_compiler — đừng sửa tay. Sửa file trong interface/ rồi chạy generate. -->"`; `render_overview(iface: Interface) -> str` — dòng 1 là `HEADER`; rồi bốn mục theo thứ tự `## Stage × artifact`, `## Job type × stage`, `## Khi nào mỗi stage xong`, `## Invariant × stage` (nội dung spec §8; ô bảng `tạo`/`đọc`/`đọc?`, `chạy`/`tuỳ chọn`/`bỏ`, `chặn`/`báo`); bảng không căn cột.
- `check_generated`: file `generated/overview.md` thiếu hay khác `render_overview` → G001 dòng 1 (đường dẫn file đó).

- [x] **Step 1: Test hỏng:** `test_header_first_line`; `test_stage_artifact_cells` (`brief`: `tạo` ở `start`, `đọc` ở `finish`; `result`: `đọc?` ở `start`; hàng `extra-evidence` ghi `quick`); `test_job_type_cells` (`quick`: `start` = `tuỳ chọn`); `test_invariant_cells` (`INV-001`: `start` = `báo`, `finish` = `chặn`, Only for `quick`); `test_completion_section` (mục `start` có `CAP-start-01` dưới người, `CAP-start-02` dưới máy, artifact cần duyệt `brief`, báo sớm `INV-001`; mục `finish` có `CAP-finish-01` dưới agent, chặn `INV-001`); `test_generated_missing` (G001); `test_generated_stale` (thêm một ký tự → G001); `test_generated_fresh_ok`; `test_render_deterministic`.
- [x] **Step 2–4:** FAIL → viết → PASS.
- [x] **Step 5: Commit** `feat(compiler): sinh generated/overview.md, kiểm lệch`.

---

### Task 11: CLI và test phủ mã lỗi

**Files:**
- Create: `src/aw_compiler/cli.py`, `src/aw_compiler/__main__.py`
- Test: `tests/compiler/test_cli.py`, `tests/compiler/test_code_coverage.py`

**Interfaces:**
- Produces `cli.main(argv: Optional[list[str]] = None) -> int`:
  - `check [--root interface]`: nạp + `run_checks` + (khi không lỗi chặn) `check_generated`; in mọi dòng `format_diag` ra stderr; trả 1 nếu `has_errors`, không thì 0.
  - `generate [--root interface]`: lỗi chặn → in, trả 1, không ghi; không thì ghi `<root>/generated/overview.md` (tạo thư mục), trả 0.
  - `contract --out PATH [--root interface]`: như trên, ghi `dump_json(build_contract(...))`.
  - `display_root` = chuỗi `--root` như người gõ, bỏ `/` cuối.

- [x] **Step 1: Test hỏng:** `test_check_clean_exit0` (fixture có `generated/` vừa `generate`), `test_check_error_exit1_and_format` (stderr có dòng khớp `^.+/stages/00-start\.md:\d+: error S012: `), `test_warning_exit0`, `test_generate_refuses_on_error` (không tạo file), `test_contract_writes_file`, `test_unknown_command_exit2`, `test_check_reports_stale_generated` (G001, mã 1).
- [x] **Step 2:** `test_every_code_tested`: đọc mọi `tests/compiler/test_*.py` **trừ** `test_diagnostics.py` và chính `test_code_coverage.py` (hai file này liệt kê mọi mã nên sẽ làm test luôn qua), gom chuỗi khớp `"[PSIJOXGW]\d{3}"`, so với `set(CODES)` → mã nào trong `CODES` mà không xuất hiện ở test nào thì test hỏng, in danh sách.
- [x] **Step 3–4:** FAIL → viết → PASS. Thêm test còn thiếu cho mã được `test_every_code_tested` chỉ ra.
- [x] **Step 5: Commit** `feat(compiler): CLI check/generate/contract`.

---

### Task 12: Chạy trên `interface/` thật, CI, ghi nhận

**Files:**
- Create: `interface/generated/overview.md` (bằng `generate`), `tests/compiler/test_real_interface.py`
- Modify: `.github/workflows/compiler.yml`
- Modify (chỉ khi người đồng ý, spec §9): file trong `interface/`; `docs/decisions.md`, `docs/specs/SP2-compiler.md` (trạng thái), `PROGRESS.md`

- [x] **Step 1: Chạy** `.venv/bin/python -m aw_compiler check --root interface`. Ghi lại toàn bộ đầu ra.
- [x] **Step 2: Phân loại từng lỗi theo spec §9:**
  - bộ đọc hiểu sai khuôn đã duyệt → sửa `src/` kèm test tái hiện (dựng từ đoạn file thật, thu nhỏ vào fixture hay test chuỗi), lặp lại Step 1;
  - lỗi thật trong file người, hoặc luật SP2 chặn điều trang cố ý làm → **dừng**, gom mọi đề xuất (file:dòng, lỗi, đề xuất sửa file hay sửa luật) thành **một** tin hỏi người. Không sửa `interface/` trước khi người trả lời. Theo câu trả lời: ghi D-064 (và tiếp), sửa, commit `docs(interface): …`.
  - Cảnh báo: liệt kê trong cùng tin, không bắt buộc sửa.
- [x] **Step 3:** `check` → 0 lỗi chặn (trừ G001). Chạy `python -m aw_compiler generate --root interface`; `check` → mã thoát 0.
- [x] **Step 4: Test** `test_real_interface.py` (chạy trên `Path(__file__).parents[2] / "interface"`): `test_real_check_clean` (không lỗi chặn, kể cả G001); `test_real_counts` (hợp đồng có 8 stage, 18 invariant, 5 job type — số liệu lúc viết spec; người sửa interface thì sửa số này cùng commit); `test_real_deterministic` (hai lần `dump_json(build_contract)` và `render_overview` cùng byte).
- [x] **Step 5: CI** thêm bước `python -m aw_compiler check --root interface` vào `.github/workflows/compiler.yml` (tạo ở Task 1).
- [x] **Step 6: Kiểm xong (spec §13):** `.venv/bin/pytest` toàn bộ PASS; `.venv/bin/mypy` `Success`; `check` mã thoát 0; `contract --out /tmp/…/contract.json` sinh được.
- [x] **Step 7: Ghi nhận:** `docs/decisions.md` thêm D-NNN "SP2 xong" (liệt kê sửa đổi `interface/` nếu có); spec trạng thái `xong`; `PROGRESS.md` SP2 `xong`, Bước tiếp theo: brainstorm SP3. Commit `docs: SP2 xong`, push; xem CI trên GitHub chạy xanh (`gh run list --branch v2 -L 1`).
