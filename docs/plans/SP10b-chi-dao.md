# SP10b — Chỉ đạo giữa chừng, và hỏi trước khi viết: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Sau khi việc đã nhận, người gõ `/aw <lời>` để đổi ý, thêm nguồn, dừng hay huỷ; và trước khi viết yêu cầu, agent hỏi người tối đa 3 câu.

**Architecture:** Mỗi lời thành một mục `DIR-n` trong `directives.md`, do engine ghi nguyên văn ngay trong hook, như `CMT-n` của `comments.md`. Agent chỉ được nói lời đó **là gì** và **đụng mục nào** (`aw directive`); trạng thái của nó engine tính lại từ file mỗi lần, không nhớ riêng. “Sửa theo lời” đi cùng chỗ với lời từ chối của người (`loop.work_reasons`), nên không có đường mở lại nào mới.

**Tech Stack:** Python ≥ 3.9, chỉ thư viện chuẩn, git, pytest, mypy `--strict`.

**Spec:** `docs/specs/SP10-nguoi-quan-ly.md` §5.4, §5.7, §7 câu 1 (D-213); danh sách chỗ ngờ ở `docs/specs/SP19-doi-chieu-yeu-cau.md` §3. Trạng thái: **người duyệt 2026-12-30 (D-248), gồm cả câu chữ `interface/` ở mục dưới.**

## Global Constraints

- `interface/` chỉ đổi đúng các câu ở mục “Câu chữ `interface/`”, sau khi người duyệt chúng.
- Lời của người giữ nguyên văn. Agent không tạo, xoá hay sửa được chữ của một `DIR-n`; `aw save directives.md` bị từ chối.
- Agent không ghi được dấu nào mang tên người. Xếp loại là việc của agent và ghi là của agent; đồng ý làm lại hay huỷ là dấu `confirm` của người trên `DIR-n`.
- Engine không dùng AI để đoán ý. Luật nhận câu hỏi, lời quá ngắn, gõ không dấu (D-218, D-221) giữ nguyên.
- Lời giống secret thì không ghi, không in lại. Dữ liệu cá nhân che như nguồn của người.
- Việc đã merge thì không nhận chỉ đạo: “việc này đã merge. Muốn đổi thì mở việc mới.”
- Log chẩn đoán chỉ có mã `DIR-n` và loại, không có lời.
- Chữ in ra tiếng Việt; mã, tên, docstring tiếng Anh. Mỗi task một commit; `pytest --ignore=tests/engine/test_e2e.py -n auto` và `mypy` sạch.

## Review Focus

1. Agent xếp nhầm lời đổi ý thành câu hỏi: người thấy ngay loại đó khi agent dừng, và sửa được bằng một dòng. Task 4.
2. Người gõ `/aw-approve <mã>` khi lời vừa nói chưa được xử lý: không duyệt bản mà họ vừa đòi đổi. Task 4.
3. Hai lời liền nhau, lời sau ngược lời trước (“bỏ khoá IP”, rồi “thôi giữ lại”): cả hai được giữ, làm theo lời sau. Task 3.
4. Việc đã huỷ mà PR còn mở: cổng PR phải đóng. Task 2.
5. Người tạm dừng rồi tuần sau mới mở phiên khác: phiên mới biết việc đang dừng và vì sao. Task 2.

## Câu chữ `interface/` (người duyệt từng câu)

| Chỗ | Câu mới |
|---|---|
| Khái niệm, dòng mới **Chỉ đạo** | Lời người duyệt nói về một việc sau khi đã xác nhận work item, máy giữ nguyên văn. Agent nói lời đó là gì — câu hỏi, đổi ý, thêm nguồn, tạm dừng, huỷ việc, việc mới — và đụng mục nào; máy báo lại cho người duyệt, và người duyệt sửa được. Còn chỉ đạo chưa xử lý thì việc không đi tiếp. Chỉ đạo không phải dấu duyệt. |
| Khái niệm, dòng mới **Huỷ việc** | Người duyệt xác nhận dừng hẳn một việc trước khi merge. Không stage nào chạy tiếp, thay đổi không được merge; nhánh và hồ sơ được giữ. |
| Khái niệm **Yêu cầu**: thay “hoặc từ giả định của một câu hỏi mở” | từ giả định của một câu hỏi mở, hoặc từ một chỉ đạo |
| `01-require.md`, Input, dòng `work-item`: thay “hoặc từ một câu hỏi mở” | từ một câu hỏi mở, hoặc từ một chỉ đạo |
| `CAP-require-01`: sau “câu trả lời của câu hỏi đó” thêm | , hoặc một chỉ đạo của người duyệt |
| `CAP-require-05`, thêm cuối | Chỉ đạo đòi đổi một yêu cầu thì yêu cầu đó được sửa theo; hai chỉ đạo ngược nhau thì theo cái sau. |

## File Structure

| File | Việc |
|---|---|
| `src/aw/formats/directives.py` (mới) | khuôn `DIRECTIVES` |
| `src/aw/directives.py` (mới) | ghi, xếp loại, tính trạng thái và cái giá của một chỉ đạo; tạm dừng; huỷ |
| `src/aw/loop.py`, `src/aw/gate.py`, `src/aw/guard.py`, `src/aw/home.py`, `src/aw/cli.py` | ba loại bước mới và mọi nơi đọc loại bước |
| `src/aw/pointers.py`, `src/aw/checks/require.py`, `src/aw/judge.py`, `src/aw/store.py` | con trỏ `DIR-n`; `CAP-require-01`, `-05`; chữ của người không bị sửa |
| `src/aw/person.py`, `src/aw/pending.py`, `src/aw/packages.py` | `/aw <lời>`; gói đổi ý, gói huỷ; trước và sau; phỏng vấn |

---

### Task 1: `DIR-n`

**Files:** Create `src/aw/formats/directives.py`, `src/aw/directives.py`, `tests/engine/test_directives.py`; Modify `src/aw/formats/__init__.py`, `src/aw/pointers.py`, `src/aw/checks/require.py`, `src/aw/store.py`, `interface/`; Test `test_pointers.py`, `test_checks_require.py`, `test_store.py`, `tests/compiler/test_real_interface.py`.

**Interfaces (Produces):**
- Trường của `DIR-n`: `At`; `Meaning` (`unknown` | `question` | `change` | `source` | `pause` | `cancel` | `new-work`); `On` (`none`, hay danh sách `REQ-n`, `DEC-n`, `DES-n`, `TSK-n`, `work-item`, `requirements`, `design`, `task-plan`); `Against` (`<artifact>@<phiên bản>`, …); `From` (commit lúc xếp loại); `Objection`. Thân là lời nguyên văn, có trích dẫn.
- `add(work: WorkDir, text: str) -> int`: ghi và commit một mục `unknown`; sha của lời nằm ở `state.other["directives"]`. Che và quét như `save_person_source`.
- `classify(work: WorkDir, ident: str, meaning: str, on: Sequence[str], objection: str) -> str`.
- `status(ctx: Context, item: Item) -> str`: `"new"`, `"ask"`, `"doing"`, `"done"`. `change` là `done` khi mọi artifact ở `Against` đã có phiên bản khác, hay người đã từ chối nó.
- `opened(ctx: Context) -> Optional[Item]`: mục cũ nhất chưa `done`.
- `cost(ctx: Context, on: Sequence[str]) -> Cost`; `Cost(marks: List[str], tasks: List[str])`: dấu duyệt đang có hiệu lực từ stage sớm nhất bị đụng trở đi, và task **đã xong** mà `Serves`, `Based on` hay chính nó bị đụng (qua cả `DEC` phục vụ `REQ` đó).
- `resolve("DIR-1", ctx)`: có mục đó, và lời còn đúng sha.

- [ ] **Step 1: Test đỏ:** `test_the_words_are_kept_letter_for_letter`; `test_words_that_look_like_a_secret_are_not_kept`; `test_the_agent_cannot_save_the_file` và `test_words_changed_by_hand_no_longer_resolve`; `test_a_requirement_may_point_at_a_directive`; `test_the_cost_names_finished_tasks_only` (qua `Serves`, qua `Based on`, qua `DEC`); `test_status_is_worked_out_again` (bốn trạng thái, không ghi gì giữa hai lần đọc); `test_an_item_that_is_not_there_is_refused`.
- [ ] **Step 2:** đỏ. **Step 3:** viết mã; sửa câu chữ, `aw_compiler generate`, `check`. **Step 4:** xanh, `mypy` sạch. **Step 5:** commit.

### Task 2: Vòng chạy: chỉ đạo đi trước, tạm dừng, đã huỷ

**Files:** Modify `src/aw/loop.py`, `src/aw/gate.py`, `src/aw/guard.py`, `src/aw/home.py`, `src/aw/cli.py`, `src/aw/packages.py`; Test `test_loop.py`, `test_gate.py`, `test_guard.py`, `test_home.py`.

**Interfaces:**
- `loop.KINDS` thêm `"directive"`, `"paused"`, `"cancelled"`. Trong `_stepped`, sau `_tampered`: đã huỷ → `cancelled`; đang dừng → `paused`; `opened` là `new` → `directive` với `items=[DIR-n]`, còn `stage` là stage việc đang đứng; là `ask` → `human` với `items=[DIR-n]`.
- `work_reasons(ctx, stage)`: mỗi `change` đang `doing` có artifact của stage này còn đúng phiên bản ở `Against` cho một lý do `người đổi ý (DIR-2): “<lời>”; đụng REQ-2`.
- `directives.pause(work, words)`, `resume(work)`, `paused(ctx) -> Optional[str]` ở `state.other["paused"]`; `cancelled(ctx) -> bool`: có dấu `confirm` còn hiệu lực trên một `DIR-n` loại `cancel`.
- `guard.WAITING` thêm ba loại mới, mỗi loại một câu riêng (`Người vừa nói thêm (DIR-2): chạy \`aw next\` rồi xếp loại trước.`). `gate._passed` không bao giờ đúng với ba loại này. `home._TURNS`: `đang tạm dừng`, `đã huỷ`; việc đã huỷ xếp cùng nhóm với việc đã xong, kèm lệnh gỡ worktree.

- [ ] **Step 1: Test đỏ:** `test_nothing_else_is_handed_out_before_the_words` (đang `fix`, `work`, `human`); `test_changed_words_come_back_as_work_at_the_earliest_stage`; `test_a_change_on_two_artifacts_is_done_in_order`; `test_a_paused_work_says_so_in_a_new_session`; `test_pausing_changes_no_version_and_no_approval`; `test_the_gate_is_closed_for_a_cancelled_work` (cả khi mọi thứ khác đã đạt); `test_no_code_is_written_while_words_wait`; `test_every_kind_of_step_has_words_everywhere` (mỗi `KINDS` có chữ ở `cli`, `home`, `gate`).
- [ ] **Step 2–5:** đỏ → sửa → xanh → commit.

### Task 3: Agent xếp loại và làm theo

**Files:** Modify `src/aw/cli.py`, `src/aw/directives.py`, `src/aw/packages.py`, `src/aw/judge.py`; Test `test_directives.py`, `test_packages.py`, `test_judge.py`.

**Interfaces:**
- `aw directive <DIR-n> <loại> [--on <mục,…>] [--but "<một câu>"]` (agent). `change` cần `--on`; loại khác không nhận. `--but` tối đa 200 ký tự, một lần: đó là lời phản biện.
- Engine làm ngay khi xếp loại: `source` → ghi lời thành nguồn của người (`record_person_source`), phạm vi phải duyệt lại; `pause` → dừng; `change` có `cost().tasks` hay `cancel` → `ask`; `question`, `new-work` → không đổi gì, không mất dấu nào.
- Gói của bước `directive`: lời nguyên văn, sáu loại kèm một ví dụ mỗi loại, danh sách mục hiện có, và câu “Không chắc là hỏi hay đổi thì chọn đổi: người còn thấy trước và sau.”
- Gói `work` có lý do “đổi ý”: chỉ sửa mục bị đụng; yêu cầu mới hay đã đổi trỏ thêm tới `DIR-n`. Gói chấm `require-stage` có các chỉ đạo đụng `requirements` (`CAP-require-05`).

- [ ] **Step 1: Test đỏ:** `test_a_change_without_an_item_is_refused`; `test_a_question_leaves_the_code_of_the_package_as_it_was`; `test_a_source_keeps_the_words_and_asks_for_the_scope_again`; `test_a_change_that_undoes_no_finished_task_goes_on_at_once`; `test_a_change_that_does_waits_for_the_person`; `test_of_two_that_disagree_the_judge_sees_both_in_order`; `test_the_objection_is_kept_once`; `test_words_at_verify_go_back_to_require`.
- [ ] **Step 2–5:** đỏ → sửa → xanh → commit.

### Task 4: Phía người

**Files:** Modify `src/aw/person.py`, `src/aw/pending.py`, `src/aw/cli.py`, `src/aw/adapters/claude.py`, `src/aw/adapters/plain.py`; Test `test_person.py`, `test_pending.py`, `test_guard_shell.py`, `test_printed_commands.py`.

**Interfaces:**
- `person._words`, sau khi phạm vi đã duyệt: câu hỏi thì như nay; dưới ba chữ mà không có dấu chấm thì gửi agent, không ghi; còn lại `directives.add` rồi gọi agent: `aw · đã ghi lời bạn (DIR-2). Agent xem nó đụng gì rồi mới làm tiếp.` Bỏ câu `_TAKEN`.
- Lời engine tự hiểu, không qua agent: `/aw dừng` hay `/aw dừng: <lý do>`; `/aw tiếp` (bỏ tạm dừng trước, rồi mới tới việc nó làm hôm nay); `/aw huỷ việc: <lý do>` (ra gói huỷ ngay). `/aw tiếp` ở việc đã huỷ: gõ hai lần thì huỷ bị rút (dấu `reject`).
- `/aw DIR-2 <lời>`: nói lại. Lời mới nối vào mục, loại về `unknown`, agent không được chọn lại loại cũ. Đã sửa xong theo nó rồi thì báo vậy và bảo gõ `/aw <lời>`.
- Hook `Stop`: mục nào đã xếp loại mà người chưa được báo thì in một dòng, một lần: `aw · hiểu lời bạn (DIR-2) là đổi ý, đụng REQ-2. Không đúng thì gõ: /aw DIR-2 <nói lại>`. Còn mục `new` thì chặn một lần, bảo agent chạy `aw next`.
- `/aw-approve` khi còn mục `new`: `aw · CHƯA duyệt: lời bạn vừa nói (DIR-2) chưa được xử lý.`
- Hai gói mới, và phần “trước, sau” đứng đầu gói của artifact đã sửa theo chỉ đạo (đọc bản cũ từ commit `From`):

```text
CHỜ BẠN DUYỆT · đổi ý này làm lại việc đã xong
  lời bạn      “bỏ khoá theo IP, chỉ khoá theo tài khoản”
  tôi hiểu     đổi REQ-2, DEC-1
  mất dấu      yêu cầu, thiết kế, báo cáo rà lượt 1
  làm lại      TSK-2, TSK-3
  agent nghĩ   IP chặn được dò hàng loạt; bỏ đi thì cần cách khác

CHỜ BẠN DUYỆT · huỷ việc này
  lời bạn      “huỷ việc: làm chung với đợt sau”
  sẽ dừng      mọi stage; thay đổi không được merge
  còn giữ      nhánh aw/2026-11-30-khoa-tai-khoan, hồ sơ, worktree
  bạn tự làm   đóng PR https://github.com/acme/shop/pull/12
```

- Gói huỷ luôn cần mã. Từ chối một trong hai gói: mục đó `done`, không gì đổi.
- `aw say "<lời>"` ở terminal (chỉ người, gõ `yes`): đúng đường của `/aw <lời>`, cho người không dùng Claude Code.

- [ ] **Step 1: Test đỏ:** `test_words_after_the_scope_become_a_directive`; `test_the_person_is_told_what_it_was_taken_for` (một lần, đủ sáu loại); `test_saying_it_again_forces_another_reading`; `test_nothing_is_approved_over_words_not_dealt_with`; `test_before_and_after_are_shown_with_a_new_code`; `test_agreeing_to_redo_and_refusing_to`; `test_stop_and_go_on`; `test_cancelling_needs_the_code_and_can_be_taken_back`; `test_the_agent_cannot_confirm_either` (`aw confirm DIR-1`, `aw say`, `aw person`); `test_a_merged_work_takes_no_directive`; `test_an_agent_that_stops_without_reading_the_words_is_sent_back_once`.
- [ ] **Step 2–5:** đỏ → sửa → xanh → commit.

### Task 5: Hỏi trước khi viết

**Files:** Modify `src/aw/loop.py`, `src/aw/packages.py`, `src/aw/commands.py` (`save`), `src/aw/person.py`; Test `test_loop.py`, `test_packages.py`, `test_person.py`.

**Interfaces:** `loop._interview(run: _Run, ctx: Context) -> Optional[Step]`, gọi ở `require` trước `work_reasons`. Đã có `requirements.md` thì `None`, nên không có trạng thái nào phải nhớ.
- Gói `require` lần đầu: “Chưa viết yêu cầu vội. Có điều chỉ người mới biết (cho ai dùng, vì sao, thế nào là đạt), hay nguồn tự mâu thuẫn, thiếu trường hợp, thì lưu `open-questions.md` trước, tối đa 3 câu `blocking`, mỗi câu có giả định. Không có gì phải hỏi thì viết luôn cả hai file.”
- Có `open-questions.md`, chưa có `requirements.md`, còn câu `blocking` chưa trả lời → bước `human` với các câu đó.
- `aw save open-questions.md` khi chưa có `requirements.md` mà quá 3 câu `blocking` → từ chối lúc lưu. (Phải chặn ở đây: câu `blocking` đã lưu thì không xoá, không hạ mức được, D-094.)
- `/aw cứ viết đi`: mọi câu đang chờ được trả lời “như giả định”, dưới tên người; chưa có câu nào thì ghi `state.other["interview"] = "skipped"`, và bước hỏi không chạy.

- [ ] **Step 1: Test đỏ:** `test_questions_come_before_the_requirements`; `test_with_nothing_to_ask_both_files_are_written_at_once`; `test_a_fourth_question_is_refused_when_it_is_saved`; `test_it_asks_only_once` (câu mới đi cùng `requirements` theo cách cũ); `test_just_write_answers_with_the_assumptions`; `test_just_write_before_anything_was_asked`; `test_a_work_begun_with_an_older_engine_goes_on`.
- [ ] **Step 2–5:** đỏ → sửa → xanh → commit.

### Task 6: e2e, tài liệu, người gõ thử

- [ ] **Step 1:** e2e trên `.pyz` bằng hook: một việc có một câu phỏng vấn; đổi ý khi hai task đã xong → gói làm lại → `done`; một việc khác tạm dừng, làm tiếp, rồi huỷ.
- [ ] **Step 2:** `docs/guide/claude-code.md` (mục “Nói thêm giữa chừng”), `docs/guide/cai-dat-va-loi.md`, `docs/guide/agent-khac.md` (`aw say`), bảng ở spec SP10 §5.4, `PROGRESS.md`, `docs/viec-can-nguoi.md`.
- [ ] **Step 3:** hết test, `mypy`, dựng `.pyz` hai lần cùng sha, e2e trên bản đó. Commit.
- [ ] **Step 4 — dừng cho người:** xem ba màn hình (đổi ý, huỷ, trước và sau), rồi ở một việc thật: đổi ý một lần khi đã có task xong, dừng một lần, hỏi một câu.

## Chỗ plan tự đặt, hay đặt khác spec (người xem khi duyệt)

1. **Yêu cầu trỏ thẳng tới `DIR-n`.** Cách khác là biến mọi lời đổi ý thành nguồn mới; khi đó mỗi lần đổi ý phải duyệt lại phạm vi rồi dựng lại mọi artifact.
2. **“Dừng”, “tiếp”, “huỷ việc” engine tự hiểu**, không qua agent như bảng ở spec: đây là lúc người cần chắc nhất.
3. **Lời chưa xử lý thì không duyệt được gì**, kể cả khi gõ đúng mã. Spec chỉ nói `aw next` không đưa bước khác.
4. **Agent không chắc thì chọn “đổi ý”**, không chọn “hỏi”: nhầm chiều này người còn thấy trước và sau; nhầm chiều kia thì lời bị bỏ qua.
5. **Huỷ rút lại được** (`/aw tiếp`, gõ hai lần), vì nhánh và hồ sơ vẫn còn.
6. **“Việc mới” chỉ được báo ra** kèm dòng để dán ở checkout chính; tự mở việc trong cùng phiên là phần B của SP10d.
7. Câu `blocking` của phần phỏng vấn dùng khuôn `open-questions` sẵn có. Đã thử trên engine hôm nay: lưu và trả lời được khi chưa có `requirements.md`; chỉ thiếu bước dừng.
