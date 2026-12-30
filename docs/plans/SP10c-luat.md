# SP10c — Luật của người duyệt: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Người đặt luật một lần bằng `/aw-rule`; agent tự quyết việc nhỏ theo luật, báo lại trong báo cáo rà, và không luật nào mở được merge, phát hành hay một chặn an toàn.

**Architecture:** `aw.rules` giữ luật ở nhánh `aw-records` và đọc một dòng có khuôn. `aw.ruled` quyết theo luật, ghi thành loại dấu mới `rule`; mọi chỗ đọc dấu của người hiện có không biết loại đó, nên chỗ nào quên sửa thì **vẫn chờ người**, không bao giờ tự mở.
`/aw-rule` đi đường gói và mã sẵn có của SP10a.

**Tech Stack:** Python ≥ 3.9, chỉ thư viện chuẩn, git, pytest, mypy `--strict`.

**Spec:** `docs/specs/SP10-nguoi-quan-ly.md` §5.5, §5.7, §5.8 (D-213). Trạng thái: **người duyệt 2026-12-30 (D-248), gồm cả câu chữ `interface/` ở mục dưới.**

## Global Constraints

- `interface/` chỉ đổi đúng các câu ở mục “Câu chữ `interface/`”, sau khi người duyệt chúng. Cần đổi khác đi thì dừng, hỏi.
- Danh sách đóng nằm ở một chỗ trong mã (`rules.ALLOWED`). Thêm mục cần một `D-NNN` mới.
- Dấu `rule` không bao giờ có `by` là tên người. `Record.from_dict` đọc được nó; `VALUE_KINDS`, `ARTIFACT_KINDS` và mặc định của `approvals.in_force`, `valid` thì không có nó.
- Không đọc được file luật thì không luật nào có hiệu lực, và việc dừng để hỏi người.
- `/aw-rule` chỉ chạy trong phiên ở worktree của một việc. Agent chỉ có `aw rule propose` và `aw rule use`.
- `systemMessage` một dòng; chữ nhiều dòng đi bằng `reason` hoặc do agent in (SP10a).
- Repo không có luật nào: mọi gói, màn hình và báo cáo giống hệt trước lát này.
- Chữ in ra tiếng Việt; mã, tên, docstring tiếng Anh. Mỗi task một commit; `pytest --ignore=tests/engine/test_e2e.py -n auto` và `mypy` sạch.

## Review Focus

1. Uỷ quyền duyệt thiết kế, thiết kế thêm một thư viện mới: người vẫn phải duyệt thư viện đó. Task 4.
2. Người từ chối yêu cầu mà luật đã duyệt, agent sửa rồi trình lại: luật không được tự duyệt bản sửa. Task 4.
3. Hai máy cùng đặt luật: không luật nào mất, không trùng số. Task 1.
4. Nguồn do người lạ viết (`untrusted`) đi qua uỷ quyền thành yêu cầu đã duyệt mà không ai đọc. Task 4.
5. Người thu hồi luật lúc agent đang quyết: quyết định sau lúc thu hồi không được tính. Task 3.

## Câu chữ `interface/` (người duyệt từng câu)

| Chỗ | Câu mới |
|---|---|
| Khái niệm, dòng mới **Luật** | Điều người duyệt đặt trước và tự duyệt từng chữ, thu hồi được bất cứ lúc nào. *Ràng buộc*: điều không thay đổi nào được trái. *Tự quyết*: cho agent hay máy quyết thay một loại việc nhỏ. *Uỷ quyền*: cho duyệt thay phạm vi, yêu cầu hay thiết kế của đúng một việc. Thứ luật được quyết là danh sách đóng ở `INV-019`. Quyết định theo luật không phải dấu duyệt của người. |
| Khái niệm **Dấu duyệt**, thêm cuối | Người duyệt duyệt một gói gồm nhiều mục thì mỗi mục gói liệt kê có dấu duyệt riêng của nó. |
| “Khi nào một stage xong”, bước 2, thêm cuối | Mục mà một luật còn hiệu lực đã quyết thay (`INV-019`) thì người duyệt không phải làm. |
| `CAP-plan-03`, thêm cuối | Một luật uỷ quyền còn hiệu lực cho việc này thay được lần xác nhận đầu, trừ khi có nguồn `untrusted` hay có dữ liệu cá nhân đã che. |
| `CAP-require-04`, thêm cuối | Một luật uỷ quyền còn hiệu lực cho việc này thay được việc duyệt danh sách yêu cầu, chỉ khi: không nguồn nào là `untrusted`; không còn câu hỏi `blocking` nào chờ trả lời và không có lời báo của `CAP-require-09`; agent đề xuất mức `normal`, và người duyệt đã chốt mức đó khi đặt luật. Luật không trả lời câu hỏi, không chốt mức rủi ro, không xử lý lời báo. |
| `CAP-require-11`, `CAP-design-06`: thay “chỉ người duyệt đặt hay bỏ dấu” | chỉ người duyệt, hay agent theo một luật tự quyết còn hiệu lực, đặt dấu; dấu người duyệt đã đặt hay đã bỏ thì agent không đổi |
| `CAP-design-04`, thêm cuối | Một luật uỷ quyền còn hiệu lực cho việc này thay được việc duyệt các quyết định và thiết kế, chỉ khi việc ở mức `normal`. |
| `CAP-implement-10`: thay “không trỏ tới quyết định nào (`CAP-implement-09`)” | không trỏ tới quyết định nào (`CAP-implement-09`), hay trỏ tới một quyết định do luật duyệt thay |
| `CAP-verify-08`: thay “mà người duyệt chọn sửa” | mà người duyệt, hay một luật tự quyết còn hiệu lực, chọn sửa; người duyệt đổi được lựa chọn của luật trước khi duyệt báo cáo |
| `CAP-verify-20` mới — **Thay đổi không trái ràng buộc nào của người duyệt** | *Rule:* agent rà đọc thay đổi với từng ràng buộc còn hiệu lực lúc lượt rà mở, và không thấy chỗ nào trái nó; mỗi chỗ trái là một phát hiện mức chặn. Phán “đạt” trỏ tới chỗ đã đọc cho từng ràng buộc. Không có ràng buộc nào thì không phải phán; ràng buộc đặt sau khi lượt rà đã mở thì áp từ lượt sau. *Judged by:* agent. *Artifact:* review-report. *Fail example:* người duyệt đặt ràng buộc “không thêm thư viện mới”, thay đổi thêm một thư viện, và báo cáo không có phát hiện nào về nó. |
| `INV-019` mới — **Quyết định theo luật nằm trong danh sách đóng và trỏ tới một luật có dấu của người duyệt** | *Rule:* mỗi quyết định theo luật ghi kèm nguyên văn luật và dấu duyệt của người cho luật đó; luật còn hiệu lực lúc quyết; điều được quyết là một trong: chọn sửa hay bỏ qua một phát hiện mức nên sửa (`CAP-verify-08`), đặt dấu cần lưu bền (`CAP-require-11`, `CAP-design-06`), xác nhận phạm vi (`CAP-plan-03`), duyệt yêu cầu (`CAP-require-04`), duyệt thiết kế (`CAP-design-04`); và khi có `review-report`, báo cáo liệt kê đủ các quyết định đó. *Checked at:* all. *Fail example:* một luật “tự bỏ qua phát hiện nhỏ” được dùng để bỏ qua một phát hiện mức chặn. *Why:* luật rộng hơn chỗ người nghĩ tới thì mở một chặn an toàn mà không ai thấy. |

Khái niệm **Chỉ đạo** (spec §5.7) để lại cho SP10b: chưa luật nào ở lát này dùng nó.

## Khuôn của một luật

```text
ràng buộc: <một câu>
tự quyết: phát hiện nên sửa → bỏ qua | sửa | agent chọn
tự quyết: phát hiện nên sửa “<loại>” → bỏ qua | sửa | agent chọn
tự quyết: lưu bền → agent chọn
uỷ quyền: phạm vi, yêu cầu, thiết kế        (một hay nhiều mục)
```

`->` đọc như `→`. `<loại>` là tên loại mà `aw lessons` in ra. Luật có `<loại>` đi trước luật không có. Hai luật cùng chỗ mà khác kết quả: luật mới bị từ chối, bảo thu hồi luật cũ trước.

## File Structure

| File | Việc |
|---|---|
| `src/aw/rules.py` (mới) | `Rule`, khuôn, danh sách đóng, đọc và ghi trên `aw-records` |
| `src/aw/ruled.py` (mới) | quyết theo luật, thử trên việc hiện tại, bảng trong báo cáo, `INV-019` |
| `src/aw/records.py` | ghi một file dùng chung của repo, làm lại trên bản mới khi bị vượt |
| `src/aw/approvals.py`, `src/aw/checks/__init__.py`, `src/aw/checks/{require,design,implement,registry}.py` | loại dấu `rule` và các chỗ trong danh sách đóng nhận nó |
| `src/aw/packages.py`, `src/aw/judge.py`, `src/aw/reviewer.py`, `src/aw/review.py`, `src/aw/formats/review.py` | ràng buộc trong gói giao cho agent; `CAP-verify-20`; bảng `Decided by rules` |
| `src/aw/person.py`, `src/aw/pending.py`, `src/aw/cli.py`, `src/aw/adapters/claude.py`, `src/aw/lessons.py` | `/aw-rule`, `aw rule …`, màn hình |
| `interface/…` | các câu ở bảng trên; `interface/generated/` dựng lại |

---

### Task 1: `aw.rules` và `aw rule`

**Files:** Create `src/aw/rules.py`, `tests/engine/test_rules.py`; Modify `src/aw/records.py`, `src/aw/cli.py`, `src/aw/lessons.py`; Test `test_records.py`, `test_lessons.py`.

**Interfaces (Produces):**

```python
CONSTRAINT, DECIDE, DELEGATE = "constraint", "decide", "delegate"
PATH = "aw/rules.json"          # on the branch `aw-records`: {"format": 1, "rules": [...]}

@dataclass(frozen=True)
class Rule:
    number: int                 # from 1, never used again
    kind: str
    line: str                   # as the engine writes it (the forms above)
    words: str                  # as the person typed it
    work: Optional[str]         # DELEGATE: the one work it holds in; else None
    by: Mapping[str, str]       # approvals.who: name, email, via, code
    at: str
    dropped: Optional[Mapping[str, str]]    # {"name", "email", "at"}

# (kind, what) -> the targets a rule may decide; nothing else may
ALLOWED: Mapping[Tuple[str, str], Tuple[str, ...]]

def parse(line: str) -> Tuple[str, str, Optional[str]]: ...    # kind, normalised line, outcome; Refused says why and shows the forms
def load(git: Git) -> List[Rule]: ...                          # [] with no branch or file; Refused when it cannot be read
def standing(found: Sequence[Rule], work: str, at: Optional[str] = None) -> List[Rule]: ...
def add(git: Git, line: str, words: str, work: Optional[str], by: Mapping[str, str]) -> Tuple[Rule, Optional[str]]: ...   # the rule, why it was not pushed
def drop(git: Git, number: int, by: Mapping[str, str]) -> Tuple[Rule, Optional[str]]: ...
```

- `records.update(git: Git, path: str, change: Callable[[Optional[str]], str], message: str) -> Optional[str]`: đọc bản mới nhất, gọi `change`, commit, đẩy; bị vượt thì fetch rồi **gọi lại `change`** trên bản mới (tối đa 3 lần). `records.write` giữ nguyên.
- Lệnh terminal: `aw rule` (liệt kê, ai cũng chạy được); `aw rule add "<dòng>"`, `aw rule drop <số>` (chỉ người, gõ `yes`).
- `lessons.rule(habit)` in đúng dòng có khuôn; hai dòng cuối của `lessons.text` đổi thành “Đặt luật: gõ `/aw-rule <dòng trên>` trong phiên của một việc.”

- [ ] **Step 1: Test đỏ:** `test_every_form_is_read_back_as_written` (tham số hoá năm khuôn, `->`, không dấu, thừa khoảng trắng); `test_a_line_of_no_form_is_refused_with_the_forms`; `test_what_can_never_be_delegated_is_refused` (tham số hoá đủ mười hai mục của spec §5.5: merge, phát hành, đường lui, báo cáo rà, lời chấp nhận, mức rủi ro, ngoại lệ, lời khai, file hàng rào, mã nhạy cảm, phụ thuộc mới, sự cố ở `operate`; mỗi mục thử cả `tự quyết:` và `uỷ quyền:`);
  `test_two_machines_set_a_rule_at_once` (hai bản clone, một `origin`: cả hai luật còn, số 1 và 2); `test_a_number_is_never_used_again`; `test_a_rule_with_a_secret_is_refused`; `test_a_broken_file_gives_no_rule`; `test_opposite_rules_are_refused`; `test_lessons_suggest_a_line_that_can_be_set` (`parse(rule(habit))` không lỗi).
- [ ] **Step 2:** `pytest tests/engine/test_rules.py -q` → FAIL. **Step 3:** viết mã. **Step 4:** xanh, `mypy` sạch. **Step 5:** commit.

### Task 2: Ràng buộc tới agent; `CAP-verify-20`

**Files:** Modify `src/aw/packages.py` (`work`), `src/aw/judge.py` (`package`), `src/aw/reviewer.py` (`capabilities`, `package`), `src/aw/review.py` (`open_round`), `interface/overview.md` (Luật, Dấu duyệt), `interface/stages/05-verify.md`; Test `test_packages.py`, `test_reviewer.py`, `test_review.py`, `tests/compiler/test_real_interface.py`.

**Interfaces:** Consumes `rules.standing`. Produces: mục `## Constraints of the person` trong gói `work`, `fix`, gói chấm và gói rà: mỗi luật một dòng `- luật <n>: <câu>`, rồi câu “Không làm được mà không trái một luật thì dừng và nói với người; hai luật trái nhau cũng vậy.” `review.rounds(ctx)[n]["constraints"]: List[int]` ghi lúc mở lượt. `reviewer.capabilities` thêm `CAP-verify-20` khi danh sách đó khác rỗng.

- [ ] **Step 1: Test đỏ:** `test_a_constraint_is_in_every_package` (bốn loại gói); `test_no_rule_no_line`; `test_the_review_agent_judges_constraints_only_when_there_are_some`; `test_a_constraint_set_later_does_not_reopen_an_approved_report`; `test_a_dropped_constraint_is_gone_from_the_next_package`.
- [ ] **Step 2–5:** đỏ → sửa → `python -m aw_compiler generate --root interface`, `check` sạch, test xanh → commit.

### Task 3: Tự quyết; `INV-019`

**Files:** Create `src/aw/ruled.py`, `tests/engine/test_ruled.py`; Modify `src/aw/approvals.py`, `src/aw/checks/registry.py`, `src/aw/checks/require.py` (`human_fields`), `src/aw/formats/review.py`, `src/aw/review.py`, `src/aw/lessons.py` (`_choices`), `src/aw/cli.py` (`_next_of`), `src/aw/pending.py` (`_report`), `interface/` (`INV-019`, bước 2, `CAP-require-11`, `CAP-design-06`, `CAP-verify-08`).

**Interfaces (Produces):**
- Dấu mới: `kind="rule"`, `target` và `digest` như dấu của người ở cùng chỗ, `by={"name": "agent, theo luật <n>", "email": "none"}`, `note` là lý do, `extra={"rule": <Rule đầy đủ>, "artifact": …, "values": …}`.
- `approvals.human_values` nhận thêm dấu `rule` **chỉ** cho `Choice` và `Durable`, và chỉ khi trước nó không có dấu của người cho đúng trường đó.
- `ruled.decide(work: WorkDir, step: Step) -> List[str]`: các dòng đã quyết (`luật 1: FIND-1 bỏ qua`), rỗng khi không có gì. Người đã chọn rồi thì không đụng. `ruled.choices_for_agent(ctx: Context) -> List[str]`: phát hiện mà luật để agent chọn.
- `ruled.trial(ctx: Context, line: str) -> List[str]`: dòng này sẽ quyết gì trên việc hiện tại, không ghi.
- `cli._next_of`: bước `human` thì gọi `decide`; có quyết được gì thì tính lại bước, và in các dòng đó ở phần báo sớm của bước mới. Còn phát hiện chờ agent chọn thì bước là `work` với lời dạy gõ `aw rule use`.
- `aw rule use <mục> <giá trị>: <lý do>` (agent): `FIND-2 skip: …`, `FIND-2 fix: …`, `REQ-1 durable: …`; không có luật nào phủ, hay người đã quyết, thì từ chối. Dấu lưu bền chỉ đặt được trước khi artifact được duyệt.
- Bảng `Decided by rules` (`Item`, `Decision`, `Rule`, `Reason`, `At`) trong báo cáo: thuộc `MACHINE_TABLES`, **không bắt buộc** (báo cáo cũ vẫn đọc được), chỉ có khi có quyết định. Gói báo cáo in một dòng cho mỗi quyết định, kèm `/aw FIND-3 sửa`.
- `ruled.inv_019(ctx: Context) -> List[Finding]`: luật trên `aw-records` trùng từng chữ với bản kèm; `rule.at <= record.at < dropped.at`; mục có trong `ALLOWED`; uỷ quyền đúng việc; có dòng trong bảng.

- [ ] **Step 1: Test đỏ:** `test_a_small_finding_is_decided_and_told`; `test_a_blocking_finding_never_is`; `test_the_word_of_the_person_wins` (trước và sau); `test_the_agent_chooses_with_a_reason`; `test_use_without_a_rule_is_refused`; `test_no_rule_record_counts_as_the_person` (tham số hoá mọi nơi gọi `approvals.valid`/`in_force`: thay dấu người bằng dấu `rule` cùng nội dung → vẫn chờ người, trừ danh sách đóng);
  `test_inv_019` (tham số hoá: luật bị sửa trên nhánh, quyết trước lúc luật có, quyết sau lúc thu hồi, mục ngoài danh sách, việc khác, thiếu dòng trong bảng, nhánh `aw-records` không có); `test_dropping_a_rule_keeps_what_it_decided`; `test_lessons_do_not_count_what_a_rule_chose`; `test_a_report_of_an_older_engine_is_still_read`.
- [ ] **Step 2–5:** đỏ → sửa → xanh cùng `test_gate.py`, `test_store*.py`, `test_registry.py` → commit.

### Task 4: Uỷ quyền

**Files:** Modify `src/aw/ruled.py`, `src/aw/checks/__init__.py` (`approval_problem`), `src/aw/checks/plan.py`, `src/aw/decisions.py` (`kept`), `src/aw/checks/implement.py` (`deps_needing_people`), `src/aw/loop.py`, `src/aw/packages.py`, `src/aw/person.py`, `interface/` (bốn câu còn lại); Test `test_ruled.py`, `test_checks_implement.py`.

**Interfaces:** `checks.approval_of(ctx: Context, artifact: str) -> Optional[Record]`: dấu mới nhất về artifact đó: duyệt hay từ chối của người, hay duyệt của luật (chỉ artifact trong danh sách đóng); thay cho `in_force(…, ("approve", "reject"))` ở `loop.py` (hai chỗ), `packages.py` (hai chỗ), `person.py` (hai chỗ). `review.py` thì không: báo cáo rà không uỷ quyền được. `ruled.stops(ctx: Context, artifact: str) -> Optional[str]`: vì sao không duyệt thay được. Trả một câu khi: có nguồn `untrusted`; phạm vi có dữ liệu cá nhân đã che; mức rủi ro agent đề xuất không phải `normal`; còn câu `blocking` hay `ALERT`; người đã từ chối artifact đó trong việc này. `decide` duyệt thay **cả gói hoặc không gì cả**: một mục của gói nằm ngoài danh sách đóng thì cả gói chờ người, kèm câu của `stops`.

- [ ] **Step 1: Test đỏ:** `test_a_delegated_package_is_approved_by_the_rule` (ba artifact); `test_each_condition_stops_it` (tham số hoá năm điều trên, câu nói rõ điều nào); `test_after_a_rejection_the_person_decides`; `test_a_new_dependency_of_a_delegated_design_waits_for_the_person` (`dep:` có trong gói ở `implement`); `test_it_holds_in_one_work_only`; `test_it_ends_with_the_work`; `test_a_high_design_is_never_approved_by_a_rule`.
- [ ] **Step 2–5:** đỏ → sửa → xanh → commit.

### Task 5: `/aw-rule`

**Files:** Modify `src/aw/person.py`, `src/aw/pending.py`, `src/aw/cli.py`, `src/aw/adapters/claude.py` (`_PERSON_NAMES`, `PERSON_COMMANDS`); Test `test_person.py`, `test_adapter_claude.py`, `test_adapter_install.py`, `test_guard_shell.py`.

**Interfaces:**
- `/aw-rule` → danh sách luật còn hiệu lực. `/aw-rule bỏ 1` → thu hồi ngay. `/aw-rule <đúng khuôn>` → engine hiện đề nghị, không gọi agent. `/aw-rule <lời khác>` → giữ nguyên văn ở `.aw/rule/<việc>.json`, agent chạy `aw rule propose "<dòng>"`.
- `aw rule propose` in màn hình của spec §5.5 (`Lời bạn`, `Tôi hiểu`, `Áp cho`, `Không đụng`, `Thử trên việc này`, hai dòng gõ tiếp, mã). Uỷ quyền yêu cầu hay thiết kế có thêm: `Bạn chốt      : việc này rủi ro thường. Agent thấy khác thì uỷ quyền dừng và hỏi bạn.` Không có lời nào của người đang chờ thì từ chối: agent không tự khởi xướng luật.
- `person.waiting` trả đề nghị trước gói của bước. Đề nghị và gói cùng chờ: `/aw-approve` không mã bị từ chối, hiện cả hai mã; có mã thì duyệt đúng cái đó. `/aw-reject` không tên bỏ đề nghị.

- [ ] **Step 1: Test đỏ:** `test_a_rule_from_words_to_force` (lời tự do → agent đề nghị → `Stop` so từng chữ → `/aw-approve` → có trên `aw-records`, `words` là lời gốc); `test_a_line_of_the_form_needs_no_agent`; `test_a_second_rule_replaces_the_one_proposed`; `test_two_things_wait_and_no_code_is_refused`; `test_dropping_is_at_once`; `test_the_agent_proposes_nothing_on_its_own`; `test_the_agent_cannot_add_or_drop`; `test_words_with_a_secret_are_not_kept`; `test_the_trial_names_the_findings`; `test_every_command_of_a_person_has_a_way_through_the_four`.
- [ ] **Step 2–5:** đỏ → sửa → xanh → commit.

### Task 6: e2e, tài liệu, người xem và gõ thử

- [ ] **Step 1:** e2e trên `.pyz` bằng hook: đặt ba luật (một mỗi loại), chạy một việc từ `plan` tới cổng `deploy`; đếm số lần người phải gõ, so với cùng việc không có luật; thu hồi một luật giữa chừng.
- [ ] **Step 2:** `docs/guide/claude-code.md` (bảng lệnh, mục “Đặt luật”), `docs/guide/qua-nhieu-viec.md`, `docs/guide/agent-khac.md` (`aw rule add`), spec SP10 (dòng nào của §5.7 đã đổi khác), `PROGRESS.md`, `docs/viec-can-nguoi.md`.
- [ ] **Step 3:** Chạy hết test, `mypy`, dựng `.pyz` hai lần cùng sha, e2e trên bản đó. Commit.
- [ ] **Step 4 — dừng cho người:** xem ba màn hình (đề nghị luật, gói có quyết định theo luật, danh sách luật), rồi gõ thật một việc có luật ở phiên Claude Code.

## Chỗ plan tự đặt, hay đặt khác spec (người xem khi duyệt)

1. **Mức rủi ro.** Spec để uỷ quyền khi “việc rủi ro thường”, nhưng mức đó do agent đề xuất, nên agent tự mở được uỷ quyền cho mình. Plan: người chốt mức rủi ro ngay khi duyệt luật uỷ quyền; agent thấy cao hơn thì dừng.
2. **Phụ thuộc mới.** Thiết kế không có dấu nào cho máy thấy nó thêm thư viện, và phụ thuộc trỏ tới một quyết định thì `implement` không hỏi người. Duyệt thay thiết kế sẽ lọt thư viện mới. Plan: quyết định do luật duyệt không tính; đổi thêm `CAP-implement-10`, ngoài danh sách ở spec §5.7.
3. **Nguồn `untrusted` thì không uỷ quyền.** Chặt hơn spec. Không có điều này thì chữ của người lạ đi tới mã mà chưa ai đọc.
4. **Người đã từ chối artifact nào thì uỷ quyền cho artifact đó hết hiệu lực** trong việc ấy.
5. Ràng buộc đặt sau khi báo cáo đã duyệt không bắt rà lại; nó áp từ lượt sau.
6. Kết quả “agent chọn” cần một lý do cho mỗi mục; “bỏ qua” và “sửa” thì lý do là chính luật.
