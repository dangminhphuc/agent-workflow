# SP4d1 — Quét bảo mật đầy đủ và danh tiếng phụ thuộc: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `aw next` ở `implement` chạy `sast`, `sca`, `iac`, `container`, nhóm khai thêm và kiểm danh tiếng phụ thuộc bằng lệnh do lời khai của repo khai; engine chỉ so, áp ngưỡng và chặn; không mã nào nêu tên công cụ, registry hay ngôn ngữ.

**Architecture:** Ba module mới nhỏ: `aw.groupscan` (chạy một nhóm, đổi SARIF thành `scan.Hit`), `aw.deps` (hợp đồng `aw-deps/1`, phần mới/đổi), `aw.reputation` (hợp đồng `aw-reputation/1`, ngưỡng). `evidence._scan_tree` và `scan.groups` gọi `groupscan`; `checks/implement.py` và `exceptions.py` đọc kết quả. `_tree_deps` đổi nguồn từ `pydeps` sang `deps`. `pydeps.py` thành lệnh `aw deplist`.

**Tech Stack:** Python ≥ 3.9, chỉ thư viện chuẩn; `git`; pytest, mypy `--strict`.

**Spec:** `docs/specs/SP4d1-scan.md` (D-118). Luật: `interface/stages/04-implement.md`. Khung: `src/aw/scan.py`, `evidence.py`, `exceptions.py`, `sarif.py`, `machine_runs.py`.

## Global Constraints

- Như Global Constraints của `docs/plans/SP4b2-implement.md` và `docs/plans/SP4c2-deploy-sync-comment-import.md`.
- Không dòng nào trong `src/aw` (ngoài `pydeps.py`, `init.py`) chứa tên công cụ quét, registry hay ngôn ngữ (Task 6 có test canh).
- Mọi lệnh của lời khai chạy bằng danh sách tham số, không qua shell, qua `machine_runs.run_command` hay `runner.execute` (cây mã không bị sửa, che PII, hết giờ giết cả cây).
- Báo cáo và JSON của công cụ là dữ liệu không tin: giới hạn kích thước, lọc ký tự, thông điệp giống secret thì ẩn (`sarif._kept`); không giá trị secret nào vào bằng chứng hay terminal.
- Hằng số: `GROUP_TIMEOUT = 600.0` (cùng `RULE_TIMEOUT`); `MAX_REPORT = 8_000_000` byte; mã thoát chấp nhận 0 và 1.
- Mỗi task xong: `.venv/bin/pytest tests && .venv/bin/mypy` sạch, commit kèm dòng ghi công của phiên, sửa `PROGRESS.md` mục Bước tiếp theo, push `v2`.
- Test dùng công cụ giả: script Python nhỏ gọi bằng `sys.executable` đặt trong nháy (bài học CI Windows).

## Review Focus

1. Công cụ thoát 1 kèm báo cáo hợp lệ (có phát hiện) — là `run`, không phải `failed` (Task 2).
2. Báo cáo SARIF rỗng, không `runs`, quá lớn, hay có thông điệp là secret — `failed` hoặc ẩn, không lộ (Task 2).
3. Phát hiện cũ dời dòng trong file — không thành “mới” (Task 3).
4. `list` in hai gói trùng tên ở hai hệ — không lẫn; trùng thì ghi “không đọc được” chứ không chọn bừa (Task 4).
5. Ngày trong tương lai, ngày sai khuôn, `null` ở `check`, hay `check` thiếu một gói đã hỏi — mỗi cái chặn, không đạt ngầm (Task 5).

## Chỗ plan tự đặt thêm (người xem khi duyệt plan)

1. Không có lệnh `list` thì `_tree_deps` trả `({}, ["lời khai không có lệnh `list`"])` và chỉ **chặn** khi `Dependency reputation` đang bật; tắt (kèm lý do) thì các kiểm `CAP-implement-09`–`11` coi như repo không có phụ thuộc. Spec §5.4 chỉ nói tới kiểm danh tiếng; đây là hệ quả khi `CAP-implement-09` bỏ `pydeps`.
2. Khoá phụ thuộc trong `_tree_deps` vẫn là `name` (bảng `New dependencies`, `Library versions` dùng tên). Hai hệ sinh thái cùng tên trực tiếp: ghi vào danh sách “không đọc được”, không chọn bừa.
3. Lệnh `aw deplist` (bộ đọc Python): `aw deplist` in JSON `aw-deps/1` của cây hiện tại; lời khai Python khai `list` là lệnh gọi nó. Tên và cách gọi trong `.pyz` do người làm chọn miễn là chạy được qua `find_program`.
4. `Hit` của nhóm quét dùng `group` là tên nhóm (`sast`…), `kind` là mã luật; mục chặn `<nhóm>:<file>#L<n>:<mã luật>`, không vị trí: `<nhóm>:<mã luật>:<8 ký tự cuối băm thông điệp>`.
5. `security.json` thêm khoá `tools` (nhóm → tên, phiên bản, băm câu lệnh) và `dependencies` (kết quả §5.5); `FORMAT` của file tăng một, file cũ bị coi là chưa quét (agent chạy lại `aw next`).

## File Structure

- Create `src/aw/groupscan.py` — chạy một nhóm quét, SARIF → `Hit`.
- Create `src/aw/deps.py` — đọc `aw-deps/1`, chạy `list`, mới/đổi.
- Create `src/aw/reputation.py` — đọc `aw-reputation/1`, luật ngưỡng, mục chặn.
- Modify `src/aw/formats/declaration.py`, `declaration.py` (lời khai), `scan.py`, `evidence.py`, `exceptions.py`, `checks/implement.py`, `checks/verify.py`, `pydeps.py`, `cli.py` (lệnh `aw deplist`), `init.py`.
- Tests: `tests/engine/test_groupscan.py`, `test_deps.py`, `test_reputation.py`, và các file test hiện có của phần bị sửa.

### Task 1: Lời khai — `Group commands`, `Dependency commands`, hai giới hạn

**Files:** Modify `src/aw/formats/declaration.py`, `src/aw/declaration.py`; Test `tests/engine/test_declaration.py`, `test_formats.py`.

**Interfaces — Produces** (trên `Declaration`):
- `group_commands() -> Dict[str, Command]` — nhóm (`sast`, `sca`, `iac`, `container`) → `Command(stage="implement", kind="scan", argv_text, report)`; nhóm khai thêm (`added_groups()`) không đổi.
- `dependency_commands() -> Dict[str, Command]` — `list` / `check` → `Command(kind="deps")`.
- `limit("Minimum package age")` = `"14"`, `limit("Minimum version age")` = `"7"` mặc định; thêm vào `fmt.LIMITS`.
- `fmt.GROUP_COLUMNS = ("Group", "Command", "Report")`, `fmt.DEP_COLUMNS = ("Role", "Command", "Report")`, `fmt.GROUP_COMMAND_NAMES = ("sast", "sca", "iac", "container")`, `fmt.DEP_ROLES = ("list", "check")`.

- [ ] **Step 1: Test.** Lời khai có `### Group commands` (`sast`, lệnh, `out.sarif`) và `### Dependency commands` (`list`, `check`, report `.json`) đọc được và trả đúng hai accessor; `Group` ngoài bốn tên, `Role` ngoài hai, `Report` sai đuôi (`.sarif`/`.json` cho nhóm, `.json` cho phụ thuộc), lệnh không ASCII hay có secret → có `Problem` đúng dòng; `none` được; thiếu `### Group commands` khi `## Security scans` không là `default` → `Problem` “ghi `none` nếu không có”; hai giới hạn: `default (14)` ổn, `0` và `1.5` bị từ chối.
- [ ] **Step 2:** Chạy `pytest tests/engine/test_declaration.py -k "group_commands or dependency_commands or age"` → FAIL.
- [ ] **Step 3:** Sửa `scans()` ở `declaration.py:491` để nhận hai bảng con mới (cùng mẫu `Disabled groups`/`Added groups`, dùng `self.command`, `self.report`); thêm hai giới hạn vào `fmt.LIMITS` và vào nhánh số nguyên dương của `limit_fields`. Lời khai cũ có `## Security scans` ghi `default` vẫn đọc được.
- [ ] **Step 4:** Chạy cả `test_declaration.py` và `test_formats.py` → PASS (sửa các test đếm mục/giới hạn cũ cho khớp).
- [ ] **Step 5: Commit** `feat(aw): lời khai khai lệnh quét và lệnh phụ thuộc (SP4d1 Task 1)`.

### Task 2: Chạy một nhóm quét

**Files:** Create `src/aw/groupscan.py`; Modify `src/aw/sarif.py`; Test `tests/engine/test_groupscan.py`.

**Interfaces — Produces:**
- `sarif.Result` thêm `line: Optional[int]`, `file: Optional[str]` (tách từ `location`; `read` điền).
- `groupscan.GroupRun` (frozen dataclass): `state: str` (`run` hay `failed`), `why: str`, `hits: List[scan.Hit]`, `tool: str` (tên + phiên bản từ SARIF), `command_digest: str`.
- `groupscan.run_group(ctx: Context, git: Git, group: str, command: Command, patterns: Sequence[str]) -> GroupRun` — chạy `command` ở cây của `git`, chấp nhận mã thoát 0 và 1, đọc báo cáo, đổi mỗi `Result` thành `Hit(group, file, line, kind=rule, line_hash)`; `line_hash` là `digest` của dòng nguồn, không có vị trí thì `digest` thông điệp; áp `scan.with_suppression`.

- [ ] **Step 1: Test** (công cụ giả ghi SARIF cố định theo đối số): (a) thoát 0, ba kết quả → `state == "run"`, ba `Hit`; (b) thoát 1 kèm SARIF hợp lệ → `run`; (c) thoát 2 → `failed`, `why` nêu mã; (d) không ghi báo cáo → `failed`; (e) báo cáo sai hình, không `runs`, lớn hơn `MAX_REPORT` → `failed`; (f) thông điệp chứa khoá giả giống secret → `hit.kind` không lộ giá trị (không có trong `repr(run)`); (g) công cụ ghi file vào cây mã → `failed`, `why` nêu file; (h) kết quả không vị trí → `line_hash == digest(message)`, `file == ""`; (i) dòng nguồn có mẫu tắt tại chỗ → `suppressed_by` điền.
- [ ] **Step 2:** `pytest tests/engine/test_groupscan.py -v` → FAIL.
- [ ] **Step 3:** Cài `run_group` bằng `machine_runs.run_command` (đã kiểm cây mã, che PII, hết giờ) nhưng không coi mã thoát 1 là hỏng: tách phần kiểm mã thoát của `run_command` thành tham số `ok_codes: Tuple[int, ...] = (0,)` và truyền `(0, 1)`.
- [ ] **Step 4:** `pytest tests/engine/test_groupscan.py tests/engine/test_machine_runs.py tests/engine/test_sarif.py` → PASS.
- [ ] **Step 5: Commit** `feat(aw): chạy một nhóm quét, SARIF thành phát hiện (SP4d1 Task 2)`.

### Task 3: Nhóm quét vào `implement`

**Files:** Modify `scan.py`, `evidence.py`, `exceptions.py`, `checks/implement.py`; Test `test_scan.py`, `test_evidence.py`, `test_exceptions.py`, `test_checks_implement.py`.

**Interfaces — Consumes:** `groupscan.run_group`, `Declaration.group_commands()`, `added_groups()`. **Produces:**
- `scan.groups(ctx, trees, runs) -> Dict[str, str]` — trạng thái `run`, `disabled`, `not-applicable`, `not-declared`, `failed` (bỏ `pending`; `reputation` ở Task 5).
- `scan.item_of(found)` hiểu nhóm không phải `secret`/`rule:` theo plan mục 4.
- `scan.compare(base, change, touched, threshold)` — nhóm khác `secret` và `rule:` chặn khi mới, không bị tắt, và `sarif.SEVERITIES.index(level) >= threshold`; `Hit` thêm trường `level: str` (mặc định `"high"` để `rule:` không đổi), vào `to_dict`/`of`.
- `evidence._scan_tree` trả thêm `runs: Dict[str, GroupRun]`; `security.json` thêm `tools`; `FORMAT` tăng một.

- [ ] **Step 1: Test.** (a) Repo mẫu, lời khai khai `sast` bằng công cụ giả: phát hiện có ở thay đổi mà không có ở điểm xuất phát, mức `high` → `findings[...]["blocking"]`, `implement_05` trả `Finding` nêu mục `sast:<file>#L<n>:<luật>`; (b) cùng phát hiện dời hai dòng (băm dòng giống) → không mới; (c) mức `medium` dưới `Blocking severity` → không chặn; (d) nhóm bật mà không có lệnh → `groups["sast"] == "not-declared"`, `implement_05` chặn mục `group:sast`; (e) công cụ hỏng → `failed`, mục `group:sast`; (f) `iac` khi có `main.tf` thì chạy, không có thì `not-applicable`; (g) `sca` điểm xuất phát chạy lại mỗi lần `run_final_security` (đếm số lần gọi công cụ giả = 2 qua hai lần gọi), `sast` dùng lại khi khoá không đổi; (h) ngoại lệ `aw exception add sast:... <lý do>` rồi `confirm` gỡ chặn; đổi nội dung dòng thì dấu hết khớp; (i) nhóm khai thêm chạy cùng đường; (j) nhóm tắt kèm lý do không chạy, ghi `disabled`.
- [ ] **Step 2:** `pytest tests/engine/test_scan.py tests/engine/test_evidence.py tests/engine/test_exceptions.py tests/engine/test_checks_implement.py -k "group or sast or sca or iac"` → FAIL.
- [ ] **Step 3:** Cài như Interfaces. `_scan_tree` chạy mỗi nhóm có lệnh trên cây gốc và cây điểm xuất phát qua `groupscan.run_group`; `_base_scan` khoá thêm theo `command_digest` và `tool`, riêng `sca` không bao giờ dùng lại. `implement_05` duyệt mọi `findings` chặn không chỉ `secret`; `exceptions._parts` thêm trạng thái `not-declared`/`failed` thành mục `group:<tên>`. Bỏ `_PENDING` và nhánh `pending` ở hai nơi.
- [ ] **Step 4:** Chạy cả bốn file test và `pytest tests` → PASS; sửa fixture `tests/engine/implement_data.py` đang tắt `sast`/`sca` “vì chưa làm” cho đúng lý do mới.
- [ ] **Step 5: Commit** `feat(aw): nhóm sast, sca, iac, container, nhóm khai thêm chạy ở implement (SP4d1 Task 3)`.

### Task 4: Hợp đồng phụ thuộc, thay `pydeps`

**Files:** Create `src/aw/deps.py`; Modify `pydeps.py`, `cli.py`, `checks/implement.py:318-360,600-620`, `checks/verify.py:308`, `exceptions.py:99`; Test `tests/engine/test_deps.py`, `test_pydeps.py`, `test_checks_implement.py`, `implement_data.py`.

**Interfaces — Produces:**
- `deps.Dep` (frozen): `ecosystem: str`, `name: str`, `version: str`, `direct: bool`, `pinned: bool`.
- `deps.read(raw: bytes) -> List[Dep]` — `aw-deps/1`; `deps.DepsError` khi sai hình; tên và chuỗi qua lọc secret/ký tự.
- `deps.listing(ctx: Context, git: Git) -> Tuple[Optional[List[Dep]], str]` — chạy lệnh `list` ở cây `git`; `(None, why)` khi không có lệnh hay hỏng.
- `deps.changes(base: Optional[List[Dep]], now: List[Dep]) -> Tuple[List[Dep], List[Dep]]` — (mới trực tiếp, đổi bản).
- `implement._tree_deps(ctx, commit) -> Tuple[Dict[str, str], List[str]]` giữ nguyên chữ ký, nay dùng `deps.listing` trên cây của `commit` (qua `basetree.checkout`); quy tắc mục 1, 2 của “Chỗ plan tự đặt”.
- `aw deplist` — in `aw-deps/1` của thư mục hiện tại, dùng bộ đọc của `pydeps`.

- [ ] **Step 1: Test.** `deps.read`: đúng hình; thiếu trường, `direct` không phải bool, `format` lạ, tên có khoá giả → `DepsError` hay ẩn; `changes`: không có điểm xuất phát → mọi trực tiếp là mới; đổi `version` → đổi; hai gói trùng `name` khác `ecosystem` trong `_tree_deps` → tên vào danh sách “không đọc được”; `_tree_deps` với hai lời khai giả “kiểu npm” và “kiểu cargo” (script in JSON cố định) cho kết quả đúng với cùng mã; không có lệnh `list`: chặn khi reputation bật, im khi tắt; `aw deplist` trong repo Python mẫu in đúng danh sách `pydeps.direct` đã có. Mọi test cũ của `CAP-implement-09`–`11` và `INV-012` chạy lại với `list` giả.
- [ ] **Step 2:** `pytest tests/engine/test_deps.py tests/engine/test_checks_implement.py -k "dep or library"` → FAIL.
- [ ] **Step 3:** Cài. `implement_data.py` thêm vào lời khai mẫu `Dependency commands` với `list` là lệnh `aw deplist` qua `sys.executable -m aw`. Thay `pydeps.canonical` ở `_dep_rows`, `_names_in`, `Library versions` bằng chuẩn hoá trung tính: cắt khoảng trắng, không đổi chữ. Bỏ `import pydeps` khỏi `checks/` và `exceptions.py`.
- [ ] **Step 4:** `pytest tests` → PASS.
- [ ] **Step 5: Commit** `feat(aw): phụ thuộc qua hợp đồng aw-deps/1, pydeps thành lệnh liệt kê (SP4d1 Task 4)`.

### Task 5: Kiểm danh tiếng

**Files:** Create `src/aw/reputation.py`; Modify `evidence.py`, `exceptions.py`, `scan.py` (`groups`), `checks/implement.py` (`implement_08`); Test `tests/engine/test_reputation.py`, `test_checks_implement.py`, `test_exceptions.py`.

**Interfaces — Consumes:** `deps.listing`, `deps.changes`, `Declaration.dependency_commands()`, `limit(...)`. **Produces:**
- `reputation.Verdict` (frozen): `item: str` (`dep:<hệ>:<tên>@<bản>:<điều>`), `ok: bool`, `why: str`.
- `reputation.check_all(ctx: Context, today: date, new: List[Dep], changed: List[Dep], answers: Dict[Tuple[str,str,str], Dict[str, Any]], min_package: int, min_version: int) -> List[Verdict]` — thuần, không I/O; điều `exists`, `age`, `fresh`, `pinned` cho mỗi gói mới, `malicious` cho gói mới và đổi; `null`, thiếu, ngày sai khuôn hay ở tương lai → `ok=False`.
- `reputation.ask(ctx: Context, git: Git, packages: List[Dep]) -> Tuple[Optional[Dict[Tuple[str,str,str], Dict[str, Any]]], str]` — chạy lệnh `check`, đưa danh sách bằng stdin hay đối số cuối (người làm chọn; không qua shell, không để file trong cây mã), đọc `aw-reputation/1`.
- `security.json["dependencies"] = {"today": "YYYY-MM-DD", "verdicts": [...]}`; `scan.groups` có `reputation`: `run`, `disabled`, `not-declared`, `failed`.

- [ ] **Step 1: Test.** `check_all` với ngày cố định: gói 13 ngày chặn `age`, 14 ngày đạt; bản 6 ngày chặn `fresh`, 7 đạt; `exists: false`, `exists: null`, `malicious: true`, `malicious: null`, `pinned: false` mỗi cái một `Verdict` chặn đúng mục; gói đổi bản không đòi `age`/`fresh`/`pinned` nhưng đòi `malicious`; ngày `"2999-01-01"`, `"hôm qua"` chặn; `check` thiếu một gói đã hỏi → chặn mục `exists` của gói đó. `implement_08`: tắt kèm lý do → không chặn, ghi “đã tắt”; không có lệnh `check` hay `list` → chặn `group:reputation`; công cụ hỏng → chặn; mọi điều đạt → im; ngoại lệ theo mục `dep:...` gỡ chặn đúng mục đó, không mục khác. Hai bộ lời khai “kiểu npm”/“kiểu cargo”.
- [ ] **Step 2:** `pytest tests/engine/test_reputation.py` → FAIL.
- [ ] **Step 3:** Cài. `run_final_security` lấy `deps.listing` ở cây gốc và cây điểm xuất phát, tính `changes`, gọi `reputation.ask` một lần cho cả danh sách, rồi `check_all` với `date.today()` và hai giới hạn. `exceptions._parts` thêm mục `dep:` (khoá nội dung `digest` của `ecosystem|name|version|điều`); `implement_08` đọc `security.json`, bỏ `_PENDING` và `reputation` khỏi danh sách loại ở `implement_05`.
- [ ] **Step 4:** `pytest tests` và `mypy` → sạch.
- [ ] **Step 5: Commit** `feat(aw): kiểm danh tiếng phụ thuộc qua aw-reputation/1 (SP4d1 Task 5)`.

### Task 6: Gợi ý của `aw init`, test canh, đầu cuối, rà

**Files:** Modify `init.py`, `test_init.py`, `test_e2e.py`, `e2e_driver.py`, `PROGRESS.md`, `docs/decisions.md`; Create `docs/samples/security-scans.md`; Test `tests/engine/test_language_neutral.py`.

- [ ] **Step 1: Test canh.** `test_language_neutral.py` quét mọi file `src/aw/**/*.py` ngoài `pydeps.py` và `init.py` tìm các chuỗi cấm (`semgrep`, `trivy`, `checkov`, `osv`, `pip-audit`, `npm`, `cargo`, `pypi`, `maven`, `nuget`) không phân biệt hoa thường, kể cả chuỗi trong chú thích → rỗng. Test `aw init`: repo có `Dockerfile` và `package.json` → bản nháp lời khai có dòng gợi ý (ở dạng chú thích, không phải dòng khai) cho `container` và `list`; không tự điền vào mục đã duyệt.
- [ ] **Step 2:** `pytest tests/engine/test_language_neutral.py tests/engine/test_init.py` → FAIL.
- [ ] **Step 3:** Thêm gợi ý vào `init.draft`; viết `docs/samples/security-scans.md` với các dòng mẫu cho vài công cụ thường gặp (là văn bản, không phải mã).
- [ ] **Step 4:** Đầu cuối trên `.pyz` (`AW_PYZ=dist/aw.pyz .venv/bin/pytest tests/engine/test_e2e.py`): hai repo mẫu (kiểu npm, kiểu cargo, công cụ giả) đi qua `implement` tới `verify`: một phát hiện mới `high` bị chặn rồi gỡ bằng sửa, một gói mới quá trẻ bị chặn rồi gỡ bằng ngoại lệ người xác nhận. CI (Ubuntu, 3.x) xanh.
- [ ] **Step 5:** Một agent mới (model mạnh nhất có được) rà cả nhánh từ Task 1 tới đầu; sửa theo lượt rà, mỗi lỗi có test đỏ rồi xanh; ghi mục `D-` như D-115.
- [ ] **Step 6:** Người thử tay trên repo engine với công cụ thật (một công cụ cho mỗi nhóm có thể); ghi vào mục dưới. Commit `test(aw): đầu cuối của quét, test canh không phụ thuộc ngôn ngữ (SP4d1 Task 6)`, push.

## Kết quả thử repo thật

(chưa chạy)

### Lần thử 2026-12-13 (repo 1 `aw-trail`, D-148; duyệt do agent gõ theo D-149/D-150)
Nhóm `secret` chạy trên điểm xuất phát và thay đổi; phát hiện có sẵn ghi `new: false` không chặn, phát hiện mới chặn đúng (chuỗi mẫu kind `aws` trong file test mới của thay đổi). `iac`/`container` `not-applicable`; `sast`/`sca` tắt có lý do trong lời khai, không chặn. Không file quét hay secret nào lọt vào cây mã hay `state.json` (INV-015 giữ: thông báo phát hiện chỉ ghi vị trí + digest dòng). Máy tự sinh FIND should-fix cho phát hiện có sẵn — người duyệt đặt `Choice: skip` từng mục qua `aw set` (11 lệnh PTY).
