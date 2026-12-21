# SP6a Release Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `Release: yes` đi được từ merge tới `operate` xong, kết quả phát hành do máy lấy qua lệnh `release` repo khai.

**Architecture:** `aw.release` đọc hợp đồng `aw-release/1` và chạy lệnh (như `aw.signals` + `aw.operate`); `loop.py` hỏi nó sau merge (`deploy`) và trong khoảng theo dõi (`operate`), ghi `delivery-result.md` trên `aw-records`. Engine không biết CI nào; hai script trong `tools/` nối repo này với GitHub.

**Tech Stack:** Python ≥ 3.9 chỉ thư viện chuẩn, `mypy --strict`, pytest.

**Spec:** `docs/specs/SP6a-release.md` (duyệt: D-177).

## Global Constraints

- Code, tên, docstring tiếng Anh; thông báo CLI và phát hiện tiếng Việt.
- Lệnh chạy bằng danh sách tham số (`runner.py`), không qua shell; lệnh sửa cây mã thì bị từ chối.
- Báo cáo JSON là dữ liệu không tin: kích thước, ký tự in được, `scan_secrets`.
- `aw status` và `peek` không chạy lệnh (`run.act` False).
- Đồng hồ là tham số (`operate.now`); test không ngủ.
- `.pyz` dựng lại cùng sha256; giữ chạy được trên Windows.
- Sau mỗi task: `pytest --ignore=tests/engine/test_e2e.py -n auto` và `mypy` xanh, rồi commit và push `v2`.

## Review Focus

1. Báo cáo có `commit` rút gọn hay không có trong repo → dừng nêu nguyên nhân, không ghi gì (Task 4).
2. `aw next` gọi lại sau khi đạt → không chạy lại lệnh ở `deploy`, không lặp dòng trong `delivery-result.md` (Task 4).
3. `gh` chưa đăng nhập hay mất mạng → script thoát khác 0, không in `pending`/`failed` (Task 7).
4. Tiêu đề issue có xuống dòng, ký tự điều khiển, dài quá 300 → script làm sạch để engine nhận (Task 7).
5. Đổi `Environment` sau khi xác nhận với `Release: yes` → phải xác nhận lại (Task 2).

---

### Task 1: Hợp đồng `aw-release/1` và lời khai

**Files:**
- Create: `src/aw/release.py`, `tests/engine/test_release.py`
- Modify: `src/aw/formats/declaration.py`, `src/aw/declaration.py`, `interface/stages/06-deploy.md`
- Test: `tests/engine/test_release.py`, `tests/engine/test_declaration.py`

**Interfaces — Produces:**
- `release.FORMAT = "aw-release/1"`, `release.STATUSES = ("pending", "success", "failed", "rolled-back")`
- `class release.ReleaseError(Exception)`
- `@dataclass(frozen=True) class release.Report: status: str; commit: Optional[str]; version: Optional[str]; at: Optional[str]; note: Optional[str]`
- `release.read(raw: bytes) -> Report`
- `Declaration.release_command() -> Optional[Command]`

Luật của `read`: `commit` là 40 hay 64 ký tự hex thường; `version` ≤ 80, `note` ≤ 300, in được, không giống secret; `at` dạng `2026-12-16T08:00:00Z`; báo cáo ≤ 64 KiB. Đòi theo `status`: `pending` không đòi gì thêm; `success`/`failed` đòi `commit`, `version`, `at`; `rolled-back` đòi `at`, `note`.

- [ ] **Step 1: Test đỏ**

```python
SHA = "a" * 40
def rep(**kw): return json.dumps({"format": "aw-release/1", **kw}).encode()

def test_reads_each_status():
    assert release.read(rep(status="pending")).status == "pending"
    ok = release.read(rep(status="success", commit=SHA, version="v1", at="2026-12-16T08:00:00Z"))
    assert (ok.commit, ok.version, ok.at) == (SHA, "v1", "2026-12-16T08:00:00Z")
    assert release.read(rep(status="rolled-back", at="2026-12-16T09:00:00Z", note="lỗi")).note == "lỗi"

@pytest.mark.parametrize("raw", [
    b"x", rep(status="done"), rep(status="success", version="v1", at="2026-12-16T08:00:00Z"),
    rep(status="success", commit="abc1234", version="v1", at="2026-12-16T08:00:00Z"),
    rep(status="success", commit=SHA, version="v1", at="hôm qua"),
    rep(status="rolled-back", at="2026-12-16T09:00:00Z"),
    rep(status="rolled-back", at="2026-12-16T09:00:00Z", note="a\nb"),
    rep(status="rolled-back", at="2026-12-16T09:00:00Z", note="ghp_" + "a1B2c3D4e5" * 4),
    rep(status="pending", note="x" * 70000),
])
def test_rejects(raw):
    with pytest.raises(release.ReleaseError): release.read(raw)
```
Trong `test_declaration.py`: dòng `| deploy | release | \`cmd\` | none |` là lỗi (đòi `Report` `.json`); hai dòng `release` là lỗi "tối đa một"; một dòng đúng thì `release_command()` trả nó.

- [ ] **Step 2:** `pytest tests/engine/test_release.py tests/engine/test_declaration.py` → FAIL.
- [ ] **Step 3:** Viết `read` theo khuôn `aw/signals.py`; thêm `"release": (".json",)` vào `REPORT_ENDINGS`, `"release"` vào `REPORT_REQUIRED`; trong `command_table` từ chối dòng `release` thứ hai; thêm `release_command()` cạnh `signals_command()`.
- [ ] **Step 4:** Sửa `CAP-deploy-04`: thay câu "Phiên bản được phát hành trùng phiên bản đã merge." bằng "Bản được phát hành chứa commit đã merge; máy ghi phiên bản và commit được phát hành." Chạy `python -m aw_compiler generate --root interface`, rồi `python -m aw_compiler check --root interface` → đạt.
- [ ] **Step 5:** Test và `mypy` xanh. Commit `feat(aw): hop dong aw-release/1 va lenh release trong loi khai (SP6a)`.

### Task 2: Cổng trước merge cho `Release: yes`

**Files:**
- Modify: `src/aw/checks/deploy.py` (`holds`, `rollback_digest`), `src/aw/commands.py` (`_confirm_rollback`)
- Test: `tests/engine/test_loop_deploy.py`, `tests/engine/deploy_data.py`

**Interfaces:**
- Consumes: `release_command()`, `signals_command()`.
- Produces: `deploy_data.declare_release(monkeypatch, tmp_path) -> Path` — giả hai lệnh `release` và `signals` bằng `monkeypatch.setattr(Declaration, ...)` như `test_loop_operate.Operate.__init__`; script `release` chép file điều khiển (trả về `Path` của file đó) ra `.aw/release.json`, thay chữ `@SHA@` bằng `sys.argv[-1]`.

Với `Release: yes`: `Environment` trống hay `none` → `Hold("work", ["delivery"], …)`; thiếu một trong hai lệnh → `Hold("human", ["declaration"], …)` nêu lệnh thiếu; sau đó như `no`: cần `confirm rollback`. `rollback_digest` thêm `Environment` **chỉ khi `yes`** (dấu `no` đã có vẫn còn hiệu lực). Câu chờ khi chưa đặt: `aw set head Release yes|"no: <lý do>"`.

- [ ] **Step 1: Test đỏ** — thay `test_release_yes_stops_before_merge_says_sp6` bằng:
  - `test_release_yes_needs_environment`: `release("yes")`, `Environment` `none` → `step.kind == "work"`, `"Environment" in step.text`.
  - `test_release_yes_needs_both_commands`: chưa `declare_release` → `step.items == ["declaration"]`, `"release" in step.text and "signals" in step.text`.
  - `test_release_yes_confirm_then_merge`: đủ → `["aw confirm rollback"]`, rồi `["merge"]`.
  - `test_environment_changed_after_confirm_asks_again`: đổi `Environment`, lưu → `["aw confirm rollback"]`.
- [ ] **Step 2:** Chạy → FAIL. **Step 3:** Sửa `holds`, `rollback_digest`; `_confirm_rollback` bỏ lời từ chối "thuộc SP6", với `yes` in thêm `Environment` và hỏi "Xác nhận đường lui của bản phát hành này, trước khi bạn merge". `write_delivery` nhận thêm `environment: str = "none"`.
- [ ] **Step 4:** Test + `mypy` xanh. Commit `feat(aw): mo Release yes truoc merge (SP6a)`.

### Task 3: Ghi kết quả phát hành

**Files:**
- Modify: `src/aw/release.py`, `src/aw/formats/delivery.py`, `src/aw/evidence.py`
- Test: `tests/engine/test_release.py`, `tests/engine/test_formats_deploy.py`

**Interfaces — Produces:**
- `evidence.RELEASE_FILE = "evidence/release.json"`, khoá `"release"` trong `_FILES`; nội dung `{"reports": [{"looked": <giờ lấy>, "status", "commit", "version", "at", "note"}]}` (`at` là của `Report`), chỉ thêm khi `Report` khác lượt cuối.
- `release.look(ctx: Context) -> Tuple[Optional[Report], Optional[str]]` — (báo cáo, None) hay (None, vì sao).
- `release.record(ctx: Context, report: Report) -> Optional[str]` — None là xong.
- `release.reports(ctx) -> List[Dict[str, Any]]`
- `DELIVERY_RESULT` thêm `FieldSpec("Released commit", required=False, default=NONE)`.

`look`: đọc `Merge commit` của `delivery-result.md`; chạy `machine_runs.run_command(ctx, ctx.git, command, extra=[sha])`; `read` báo cáo; nếu có `commit`: `ctx.git.head(commit)` None thì `target.refresh(ctx)` rồi thử lại, vẫn None → lỗi "không có commit … trong repo"; `ctx.git.is_ancestor(sha, commit)` sai → lỗi "bản phát hành không chứa commit đã merge".

`record`: `parse` → sửa `doc.head` → `render` → `records.write`. `success`: `Released version`, `Released commit`, `Released at`. `rolled-back`: `Rolled back: <note>`, cộng `Released *` nếu báo cáo có và file còn `none`. `pending`, `failed`: không ghi.

- [ ] **Step 1: Test đỏ** — trên repo tạm có `delivery-result.md` (dùng `operate_data.put_result`, `implement_context`):
  `test_look_passes_the_merge_commit`, `test_look_rejects_a_commit_that_does_not_hold_the_merge` ("chứa" trong lời), `test_look_rejects_an_unknown_commit`, `test_record_success_writes_three_fields_and_keeps_the_rest` (dòng `- Merged by:` còn nguyên, `- Released at:` xuất hiện đúng một lần sau hai lần `record`), `test_record_pending_changes_nothing`, `test_a_repeated_report_is_kept_once` (`len(release.reports(ctx)) == 1`).
- [ ] **Step 2:** FAIL. **Step 3:** Viết. **Step 4:** xanh; commit `feat(aw): lay va ghi ket qua phat hanh (SP6a)`.

### Task 4: Vòng lặp — `deploy` sau merge

**Files:**
- Modify: `src/aw/loop.py` (`_deploy_gate`, hàm mới `_release_step`), `src/aw/checks/deploy.py` (`deploy_04`)
- Test: `tests/engine/test_loop_deploy.py`

**Interfaces:**
- Consumes: `release.look`, `release.record`.
- Produces: `loop._release_step(run: _Run, ctx: Context) -> Tuple[Optional[Step], Context]`.

Gọi khi `delivery-result.md` đã đẩy, không `Mismatch`, `Release` là `yes`. Nếu đã có `Released at` hay `Rolled back` → `(None, ctx)`, không chạy lệnh. `run.act` False → `Step("deploy","work",[], "chờ máy hỏi kết quả phát hành: agent gọi `aw next`")`. `pending` → `human`, items `["phát hành"]`; `failed` → `human`, items `["hoàn tác hoặc phát hành lại"]`, lời nêu `version`, `note`; lỗi → `human`, items `[why]`; `success`/`rolled-back` → `record` rồi đi tiếp. `deploy_04`: với `yes`, thiếu cả `Released at` lẫn `Rolled back` → `Finding("CAP-deploy-04", "chưa có kết quả phát hành đạt hay đã hoàn tác")`.

- [ ] **Step 1: Test đỏ** (dùng `declare_release`, `to_gate` với `yes`, `merge_ff`): `test_pending_waits`, `test_success_finishes_deploy` (bước kế `step.stage == "operate"`), `test_failed_stops_and_a_later_success_replaces_it`, `test_rolled_back_finishes_deploy`, `test_broken_report_writes_nothing` (`"- Released at" not in` kết quả), `test_second_next_does_not_run_the_command_again` (đổi file điều khiển thành rác sau khi đạt, `step.stage` vẫn là `operate`), `test_peek_runs_nothing` (`release.reports(ctx) == []`).
- [ ] **Step 2:** FAIL. **Step 3:** Viết. **Step 4:** xanh; commit `feat(aw): deploy cho ket qua phat hanh (SP6a)`.

### Task 5: Vòng lặp — `operate` và hoàn tác

**Files:**
- Modify: `src/aw/loop.py` (`_operate_before`, `_operate_after`, lời ở dòng "thuộc SP6"), `src/aw/operate.py` (`content_digest`), `src/aw/formats/operate.py`, `src/aw/checks/operate.py` (`operate_01`)
- Test: `tests/engine/test_loop_operate.py`, `tests/engine/test_checks_operate.py`

**Interfaces — Produces:**
- `OPS` thêm `FieldSpec("Rolled back at", required=False, default=NONE)` (chỉ máy ghi); `content_digest` bỏ trường này như `Rollback`, `Decision`.

Luật:
- `_operate_before`: khi `run.act`, có lệnh `release`, chưa `rolled_back`, và (`_needs_look(ctx)` hay `decided_rollback(ctx)`): `look` **trước** `signals`. `success`: bỏ qua. `pending`: bỏ qua. `rolled-back`: `record`. `failed` hay lỗi: dừng `human` nêu nguyên nhân.
- Khi `rolled_back` và mục có `Rollback: yes` mà `Rolled back at` là `none`: máy ghi giờ của báo cáo `rolled-back` cuối vào mục bằng `store.save_files(..., human, engine=True)` với `human = approvals.human_values(ctx.records, doc_mới)`.
- `_operate_after`: `decided_rollback` và chưa `rolled_back` → `Step("operate","human",["hoàn tác"], …)`; đặt trước nhánh `closed`.
- `operate_01`: mục `Source: delivery-result` chỉ bắt buộc khi `rolled_back` **và** không mục nào `Rollback: yes`. `Rolled back at` khác `none` phải bằng `at` của một báo cáo `rolled-back` trong `release.reports(ctx)`, nếu không là phát hiện (agent không tự ghi được).

- [ ] **Step 1: Test đỏ:**
  - Sửa `test_a_person_decided_rollback_ends_the_window`: sau quyết định → `step.items == ["hoàn tác"]`; đổi file điều khiển thành `rolled-back` → `done`, mục có `- Rolled back at: <at>`, `checks.operate.undecided(ctx) == []` (quyết định không mất).
  - `test_rollback_reported_inside_the_window_needs_an_item_from_the_result`.
  - `test_rollback_seen_on_the_last_look`.
  - `test_failed_after_success_keeps_the_result_and_stops`.
  - `test_checks_operate`: `Rolled back at` bịa → phát hiện `CAP-operate-01`.
- [ ] **Step 2:** FAIL. **Step 3:** Viết. **Step 4:** xanh; commit `feat(aw): operate theo doi hoan tac (SP6a)`.

### Task 6: E2E trên `.pyz`, gợi ý và hướng dẫn

**Files:**
- Modify: `tests/engine/test_e2e.py` (`CONTROL`, `Verifying`, `confirm_delivery`), `tests/engine/e2e_driver.py` nếu cần, `src/aw/init.py`, `docs/guide/claude-code.md`
- Test: `tests/engine/test_e2e.py`, `tests/engine/test_init.py`

`CONTROL["release.py"]`: đọc `ctl/release.status` (mặc định `pending`), ghi `aw-release/1` vào `argv[1]` với `commit = argv[-1]`. `Verifying.rows` thêm `line("deploy", "release", "release.py", ".aw/release.json")`. `confirm_delivery(world, release: str = "no: không cần phát hành")`.

- [ ] **Step 1:** Viết `test_e2e_deploy_7_release_yes_pending_success_operate` (chuyển nội dung `test_e2e_operate_1…` sang luồng thật, không còn tự ghi `delivery-result`, xoá test cũ) và `test_e2e_deploy_8_release_rolled_back` (→ mục `delivery-result`, `new-work`, "mọi stage đã xong").
- [ ] **Step 2:** `python tools/build.py --out dist/aw.pyz && AW_PYZ=dist/aw.pyz pytest -n auto tests/engine/test_e2e.py` → đạt hết.
- [ ] **Step 3:** `aw init` in gợi ý khai `release` và `signals` khi muốn `Release: yes` (test_init: cả hai tên có trong đầu ra); guide thêm mục "Phát hành" với hai hợp đồng JSON và đối số sha.
- [ ] **Step 4:** unit + `mypy` + `aw_compiler check` xanh; dựng hai lần cùng sha256. Commit `test(aw): e2e phat hanh; goi y va huong dan (SP6a)`.

### Task 7: Script của repo engine

**Files:**
- Create: `tools/release_status.py`, `tools/release_signals.py`, `tests/engine/test_release_scripts.py`

**Interfaces — Produces:** cả hai `main(argv: Optional[List[str]] = None, run: Callable[[List[str]], subprocess.CompletedProcess[str]] = ...) -> int` (test giả `git`/`gh` qua `run`); `release_status.py <out.json> <sha>`, `release_signals.py <out.json>` (đường ra đứng trước vì engine nối sha vào cuối).

`release_status`: `git fetch -q --tags origin`; `git tag --contains <sha> --sort=creatordate --list 'v*'`, lấy thẻ đầu. Không thẻ → `pending`. `gh release view <tag> --json isPrerelease,isDraft,publishedAt`: có, không draft → `success` (`commit` = `git rev-list -n1 <tag>`, `version` = thẻ, `at` = `publishedAt`); prerelease → `rolled-back` (`at` = giờ hỏi, `note` = "Release <tag> bị đánh dấu pre-release"); draft → `pending`. "release not found" → `gh run list --workflow release.yml --branch <tag> --json conclusion -L 1`: `failure`/`cancelled`/`timed_out` → `failed`, còn lại `pending`. Mọi lỗi khác của `git`/`gh` → thoát 1, không ghi file.

`release_signals`: mốc là `createdAt` của lượt `release.yml` mới nhất đạt; tín hiệu: các lượt `ci.yml`, `release.yml` từ mốc (tối đa 50; `kind` `metric`, `id` `run-<databaseId>`, `value` 1 nếu `success`, 0 nếu khác; lượt đang chạy bỏ qua) và issue mở tạo từ mốc (`kind` `alert`, `id` `issue-<number>`). Chữ: thay ký tự không in được bằng dấu cách, cắt 300. Đổi ngày 2026-12-21 (D-194, sau D-191 phát hiện 5): lượt chạy kể theo giờ **kết thúc** so với giờ kết thúc của lần `release.yml` đạt gần nhất, `at` của tín hiệu là giờ kết thúc; chính lần chạy phát hành và issue giữ nguyên như trước.

- [ ] **Step 1: Test đỏ:** mỗi nhánh của `release_status` (đọc lại file bằng `release.read`); `gh` trả lỗi xác thực → mã 1 và file không tồn tại; issue có tiêu đề `"a\nb" + "x"*400` → `signals.read` nhận, `len(text) <= 300`.
- [ ] **Step 2:** FAIL. **Step 3:** Viết. **Step 4:** xanh, `mypy` (gồm `tools`). Commit `feat(tools): lenh release va signals cua repo engine (SP6a)`.

### Task 8: Phát hành engine và thử thật (người tham gia)

Engine ghim ở `aw/repo.md` phải có SP6a **trước** khi việc thử bắt đầu, nên cần hai bản.

- [x] **Step 1:** Bump `2.0.0.dev6`, unit + e2e + hai lần dựng cùng sha256. **Hỏi người** trước khi gắn và đẩy thẻ `v2.0.0.dev6` (tạo GitHub Release thật).
- [x] **Step 2:** Sửa `aw/repo.md`: `- Engine:` dev6 + sha256; thêm dòng `| deploy | release | \`python3 tools/release_status.py .aw/release.json *\` | \`.aw/release.json\` |` và `| operate | signals | \`python3 tools/release_signals.py .aw/signals.json\` | \`.aw/signals.json\` |`. Người chạy `aw approve declaration` trên nhánh đích.
- [x] **Step 3:** Một việc nhỏ có thật (backlog D-172 phát hiện 7: gói `implement` nêu trình tự `aw task start`/`done`) đi trọn vòng với `Release: yes`; người merge, nâng `dev7`, đẩy thẻ.
- [x] **Step 4:** Ghi kết quả vào mục "Kết quả thử repo thật" của plan này, `D-NNN`, và `PROGRESS.md`.

## Kết quả thử repo thật

### Lần thử 2026-12-17 (`2026-12-17-goi-implement-task-tu`, engine ghim `dev6`, phát hành `v2.0.0.dev7`; D-181)

Việc D-172 phát hiện 7 (gói `implement` nêu trình tự `aw task start`/`done`) đi trọn 8 stage với `Release: yes`: plan → require → design → breakdown → implement (TDD: test đỏ rồi thêm mục `## Trình tự một task` vào `_implement_lines`, commit `38b77cba`, proof junit-4 đạt) → verify (rà ở phiên khác phán `merge`; máy chạy 5/5 bộ e2e đạt; 12 FIND secret có từ base, người chọn `skip`) → deploy (`Release: yes`; người merge ff `478c701`, bump `57db43e`, thẻ `v2.0.0.dev7` + GitHub Release thật; máy lấy `success` qua `release_status.py`) → operate (`Window 1h`; lượt tín hiệu sau cửa sổ bắt sự cố thật: workflow `release.yml` của dev7 `failure` — nghi job `gh release create` đụng độ Release người tạo tay; ghi OPS-1, người quyết `new-work`) → done. 99 commit từ base.

Máy chặn đúng, lời nguyên văn:

- `aw: không lưu \`requirements.md\`, chưa ghi gì:` / `requirements.md:1: thiếu trường \`Risk\` ở đầu file` — agent tự bỏ dòng `Risk: none` của khung.
- `CAP-require-06`: hai đoạn khuôn của bản chữ nguồn (`src:1.1` "# Source 1", `src:1.2` "## P1") phải có REQ trỏ tới hay `Out of scope` kèm lý do.
- `aw: lệnh ngoài danh sách của stage \`implement\` trong lời khai; chỉ chạy được lệnh đã khai` — `aw run` đòi argv khớp lệnh khai từng đầu; ` *` chỉ nối thêm đối số ở **cuối**, không bỏ được đối số ở giữa.
- Base run đầu hỏng: `lượt chạy test ở điểm xuất phát hỏng: mã thoát 1, không ghi báo cáo nào ở \`Report\`; /usr/bin/python3: No module named pytest` — lệnh khai `python3 -m pytest` phụ thuộc PATH của phiên gọi `aw`; giải bằng chạy engine với bin venv đứng trước PATH (đúng gợi ý "thiếu venv?" của `runner`).
- `CAP-design-01`: `` `Chosen` của `DEC-1` phải là chữ của một phương án của nó `` — ghi `Option A` thì bị chặn, phải ghi `A`.
- `CAP-implement-04` ×12: file test có sẵn bị sửa (nối thêm test) thì mọi test có sẵn của file phải được `Modified tests` phủ — một dòng tên file là đủ (`covers` nhận tên file/classname).
- Máy chấm báo cáo rà: `CAP-verify-02` + `INV-007` (phán `merge` đòi bảng `Verdicts` có dòng REQ-n với `met/partial/not-met/pending` — phiên rà đầu ghi `pass`); `CAP-verify-12` ×4 (mỗi điểm `## Security points` đòi con trỏ `code:` giải được, con trỏ trần không backtick); `CAP-verify-05` (`## Performance impact` phải `none` + lý do + con trỏ `code:` khi không REQ nào có `Target`).
- `aw: không đọc được file kết quả rà: No such file or directory` — đường lưu xoá file kết quả chấm sau khi lưu thành công; lưu lại phải ghi lại file trước.
- Phiên chấm bị từ chối con trỏ: `artifact:signals` không giải được (evidence phải dùng `sig:<lượt>.<id>`); con trỏ `doc:` giải theo **commit xuất phát** nên không trỏ được tới artifact sinh sau base.
- Từ phía người: `aw: lời chấp nhận rỗng; chưa ghi gì` (phải gõ `yes`, Enter trống là từ chối); `aw: còn việc của bạn trước khi duyệt: \`aw accept\`` (thứ tự set FIND → `accept` → `approve review-report`).
- Trước merge, bước merge kèm ghi chú `file chưa khớp bản đã rà: …` — chỉ là so sánh với đầu nhánh đích chưa merge, tự hết sau merge.

Quan sát quy trình: (1) **lượt chấm stage mở lại mỗi khi artifact đổi phiên bản** — `operate-stage` chạy 3 lượt (signals đổi → feedback đổi → quyết của người đổi); đúng thiết kế nhưng mỗi lượt cần một phiên mới; (2) thông điệp commit của `aw confirm rollback` khi `Release: yes` vẫn là khuôn "aw: người xác nhận **không phát hành** và đường lui" — chữ dễ hiểu nhầm, đáng sửa (để sau); (3) mỗi lần máy từ chối ở verify ghi một commit riêng `aw: bộ đếm lỗi verify`; (4) vòng xử lý sự cố chạy trọn end-to-end: tín hiệu bất thường → mục OPS trỏ `sig:` → người quyết → done; `release_status` vẫn `success` đúng luật (Release published, thẻ chứa commit đã merge) dù workflow release hỏng — hai đường tín hiệu này tách bạch đúng ý SP6a/SP6b.
