# SP18 — Đường nhẹ cho việc nhỏ: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Việc nhỏ thật thì người dừng hai lần trước merge (nay là năm), mà không bỏ chốt nào của máy và không bỏ lượt rà.

**Architecture:** Không có đường chạy thứ hai: vẫn từng ấy stage, từng ấy artifact, từng ấy dấu. Việc đi đường nhẹ chỉ **hoãn chỗ dừng**: dấu của `plan`, `require` gõ chung ở `breakdown`; dấu của `verify` gõ chung ở `deploy`. `aw.light` tính lại điều kiện từ file ở mỗi bước; vượt một điều thì các chỗ dừng trở về như cũ, dấu đã có vẫn dùng được.

**Tech Stack:** Python ≥ 3.9, chỉ thư viện chuẩn, git, pytest, mypy `--strict`.

**Spec:** `docs/specs/SP18-duong-nhe.md`. Trạng thái: **đóng 2026-12-31 sau Task 1 (D-259): việc nhỏ đã còn hai lần dừng nhờ luật.** Trước đó: **người duyệt 2026-12-30 (D-248): năm câu ở spec §6 theo đúng cột “Đề xuất” dưới đây, gồm cả câu chữ `interface/`.** Task 1 vẫn có thể đóng lát này. Làm sau SP10c và SP25.

| Câu ở spec §6 | Đề xuất plan này dựa vào | Trả lời khác thì |
|---|---|---|
| 1. Bỏ dòng “Đường ngắn cho việc sửa gấp” khỏi không-mục-tiêu của SP10 | bỏ | đóng SP18 |
| 2. Loại việc và con số | `chore`, `bugfix`, `refactor`; 1 yêu cầu, 2 task, 5 file, 100 dòng ngoài test; đổi được ở `## Limits` | đổi hằng số ở Task 2 |
| 3. Ai chọn | máy tự đi, nói ngay ở gói đầu; người gõ `/aw đường đủ` để bác | Task 2 đổi mặc định |
| 4. Sửa `interface/` | đồng ý, câu chữ ở dưới | đóng SP18 |
| 5. Trước hay sau SP10c | sau | – |

## Global Constraints

- `interface/` chỉ đổi đúng các câu ở mục “Câu chữ `interface/`”, sau khi người duyệt chúng.
- Trước dòng mã đầu tiên: `work-item` và `requirements` có dấu của người. Trước merge: báo cáo rà, lời chấp nhận, phát hành hay không, đường lui có dấu của người. Hoãn không bao giờ vượt qua hai mốc này.
- Test, `INV-008`, quét, đo hiệu năng, đột biến, lượt rà bằng agent phiên trắng: không đổi một dòng.
- Agent không chọn được đường nhẹ, và không giữ được nó khi đã vượt điều kiện.
- Rời đường nhẹ là một chiều trong một việc.
- Việc không đủ điều kiện: mọi bước, gói, màn hình giống hệt trước lát này.
- Chữ in ra tiếng Việt; mã, tên, docstring tiếng Anh. Mỗi task một commit; `pytest --ignore=tests/engine/test_e2e.py -n auto` và `mypy` sạch.

## Review Focus

1. Một dòng sửa ở mã nhạy cảm hay file CI trong việc `chore`: rời đường nhẹ, người đọc riêng phần đó. Task 2.
2. Việc vượt con số **sau** khi đã viết mã: không mất dấu nào, chỉ thêm chỗ dừng. Task 2, 5.
3. Người duyệt gói đầu mà không nhận ra mình đang duyệt cả phạm vi: gói phải ghi đủ ba phần, mỗi phần một dấu. Task 3.
4. Lượt chấm gộp bỏ sót lỗi mà lượt riêng bắt được. Task 1, 4.
5. Người chọn sửa một phát hiện ở gói cuối: quay lại làm, rà lại, rồi vẫn chỉ một gói cuối. Task 5.

## Câu chữ `interface/` (người duyệt từng câu)

| Chỗ | Câu mới |
|---|---|
| Khái niệm, dòng mới **Đường nhẹ** | Cách đi của một việc nhỏ: vẫn đủ stage, artifact và bước kiểm, nhưng người duyệt làm phần của mình trong hai lần. Điều kiện ở `INV-020`; máy xét, agent không chọn được. |
| “Khi nào một stage xong”, thêm đoạn cuối | Với việc đi đường nhẹ, bước 2 và 3 của `plan` và `require` làm chung với `breakdown`, trước khi dòng mã nào được viết; bước 2 và 3 của `verify` làm chung với `deploy`, trước khi merge. Câu hỏi `blocking` vẫn được hỏi ngay khi có. |
| `CAP-plan-03`: thay “và có trước khi yêu cầu nào được viết” | và có trước khi yêu cầu nào được viết; việc đi đường nhẹ thì có cùng lúc với dấu duyệt yêu cầu, trước khi dòng mã nào được viết |
| `INV-001`, thêm cuối Rule | Với việc đi đường nhẹ, dấu của `work-item` và `requirements` được phép chưa có cho tới hết `breakdown`, dấu của `review-report` được phép chưa có khi `delivery` được soạn; không dấu nào được thiếu khi `implement` bắt đầu hay khi merge. |
| `INV-013`, thêm cuối Rule | Việc đi đường nhẹ được bỏ `design` trước khi dấu duyệt của `requirements` có; dấu đó vẫn phủ việc bỏ, và phải có trước `implement`. |
| `INV-020` mới — **Việc đi đường nhẹ là việc nhỏ** | *Rule:* việc đi đường nhẹ thì: loại việc là `chore`, `bugfix` hay `refactor`; mọi nguồn `trusted`; mức rủi ro `normal`; có một yêu cầu, và số task, số file, số dòng đổi ngoài test không quá ngưỡng của lời khai; không đụng mã nhạy cảm, lời khai hay file hàng rào; không thêm phụ thuộc; không có ngoại lệ nào. Thiếu một điều thì việc rời đường nhẹ và không quay lại; máy ghi vì điều gì. *Checked at:* breakdown, implement, verify, deploy. *Fail example:* việc sửa lỗi thêm một thư viện mà báo cáo rà và đường lui vẫn được duyệt trong một gói. *Why:* đường nhẹ bớt chỗ người dừng, nên chỉ được dùng ở việc mà người đọc hết được trong một lần. |

## File Structure

| File | Việc |
|---|---|
| `src/aw/light.py` (mới) | điều kiện, rời đường nhẹ, chỗ dừng nào được hoãn |
| `src/aw/loop.py`, `src/aw/checks/invariants.py`, `src/aw/checks/breakdown.py`, `src/aw/checks/registry.py` | hoãn; `INV-001`, `INV-013`, `INV-020` |
| `src/aw/judge.py`, `tools/bench/judge.py` | lượt chấm gộp, và đo nó |
| `src/aw/pending.py`, `src/aw/person.py`, `src/aw/commands.py`, `src/aw/store.py` | hai gói gộp; `/aw đường đủ` |
| `src/aw/formats/declaration.py` | ba ngưỡng ở `## Limits`, không bắt buộc |

---

### Task 1: Đo trước — dừng cho người

**Files:** Modify `src/aw/judge.py`, `tools/bench/judge.py`, `tests/engine/test_cost_today.py`, `docs/specs/SP18-duong-nhe.md` §2; Test `test_judge_bench.py`.

**Interfaces (Produces):** `judge.together(ctx: Context) -> Pass`: `Pass("breakdown", "light", …)`, gộp capability và artifact của các lượt ở `plan`, `require`, `breakdown`, kể cả phần chỗ ngờ của SP19; chưa nơi nào trong vòng chạy gọi nó. `tools/bench/judge.py --together`: chấm mọi ca của ba stage đó bằng lượt gộp.

- [ ] **Step 1:** `test_the_smallest_work` tách làm ba, ghi số thật sau SP10c và SP25: việc `chore` không luật nào; có luật bỏ qua phát hiện nhỏ; có thêm uỷ quyền. Mỗi việc ghi số dấu, số lần dừng, số lượt chấm.
- [ ] **Step 2: Test đỏ:** `test_the_pass_of_all_judges_every_capability_of_the_three`; `test_the_bench_runs_every_case_through_it` (agent chấm giả). Viết, xanh, commit.
- [ ] **Step 3 — dừng cho người (tốn hạn mức của người):** chạy `python tools/bench/judge.py --run --runs 5` hai lần, có và không có `--together`. Lệnh in trước số lượt sẽ hỏi.
- [ ] **Step 4:** ghi kết quả và hai quyết định vào `docs/decisions.md`:
  - **Làm tiếp không?** Việc nhỏ chỉ còn hai lần dừng nhờ luật thì đóng SP18.
  - **Gộp lượt chấm không?** Chỉ gộp khi lượt gộp bắt được **ít nhất bằng** và báo nhầm **không nhiều hơn** ba lượt riêng. Không thì bỏ Task 4; các task khác không phụ thuộc nó.

### Task 2: `aw.light`

**Files:** Create `src/aw/light.py`, `tests/engine/test_light.py`; Modify `src/aw/formats/declaration.py`, `src/aw/checks/registry.py`, `src/aw/loop.py`, `src/aw/person.py` (`_keyword`), `src/aw/cli.py`, `interface/` (Khái niệm, `INV-020`); Test `test_declaration.py`, `test_person.py`, `tests/compiler/test_real_interface.py`.

**Interfaces (Produces):**
- `why_full(ctx: Context) -> List[str]`: mỗi điều đã vượt một câu có con số (`7 file đổi, tối đa 5`); rỗng là còn nhẹ. Điều chưa biết được (chưa có yêu cầu, chưa có mã) thì chưa tính là vượt.
- `on(ctx: Context) -> bool`: `why_full` rỗng và `state.other["light"]` chưa ghi việc rời.
- `leave(state: State, why: str) -> None`: ghi `{"left": <câu>, "at": …}`; `loop` gọi ở lần `aw next` đầu tiên thấy vượt, và báo một dòng.
- `/aw đường đủ`, `aw light off` (chỉ người): rời với lý do “người chọn”.
- Dòng đổi đếm bằng `git diff --numstat` từ điểm xuất phát, trừ `docs/aw/` và file mà một `Proof: test:` trỏ tới. File nhị phân tính là vượt.
- Ngưỡng: `Light path files` = 5, `Light path lines` = 100, `Light path tasks` = 2; `Light path files: 0` là tắt cho cả repo. Vào `OPTIONAL_LIMITS`.

- [ ] **Step 1: Test đỏ:** `test_each_condition_takes_it_off_the_light_path` (tham số hoá đủ `INV-020`, câu nói đúng điều); `test_at_the_limit_is_still_light`; `test_leaving_is_for_good`; `test_the_person_can_refuse_it`; `test_the_agent_cannot_ask_for_it_nor_stay`; `test_a_repo_can_turn_it_off`; `test_a_feature_never_is`; `test_a_declaration_without_the_limits_is_still_read`.
- [ ] **Step 2–5:** đỏ → sửa → `aw_compiler generate`, `check` sạch, xanh → commit.

### Task 3: Một lần dừng trước mã

**Files:** Modify `src/aw/loop.py` (`_stage`, `order`), `src/aw/checks/breakdown.py` (`optional_skips`, `inv_013`), `src/aw/checks/invariants.py` (`INV-001`), `src/aw/commands.py`, `src/aw/pending.py`, `src/aw/person.py`, `interface/`; Test `test_light.py`, `test_pending.py`, `test_person.py`, `test_checks_breakdown.py`.

**Interfaces:**
- `light.deferred(ctx: Context, stage: str) -> bool`: `plan`, `require` khi `on(ctx)`. `_stage` gặp stage được hoãn thì qua `PRE` và lượt chấm như thường, bỏ phần chờ người và `POST`, đi tiếp. Câu `blocking` chưa trả lời, hay `ALERT`, thì không hoãn.
- Ở `breakdown`: `items` là phần chờ người của `plan`, `require`, rồi `breakdown`. Đủ dấu thì `POST` của `plan` và `require` chạy. `implement` không bao giờ được hoãn cho.
- `optional_skips`: việc nhẹ thì nhận dòng `Skipped stages` khi `requirements` chưa có dấu.
- Gói: ba phần `phạm vi`, `yêu cầu`, `kế hoạch`; hai phần đầu mỗi phần một dấu. Dòng đầu: `đường nhẹ: sửa lỗi, 1 yêu cầu, 2 task. Không muốn thì gõ /aw đường đủ`. Từ chối thì phải nêu tên: `/aw-reject requirements: <lý do>`; gõ thiếu tên thì engine hỏi lại.

- [ ] **Step 1: Test đỏ:** `test_a_small_work_stops_once_before_code`; `test_no_code_is_handed_out_without_both_marks` (tham số hoá: thiếu từng dấu); `test_a_blocking_question_still_stops_at_once`; `test_leaving_before_the_package_brings_the_stops_back_in_order`; `test_leaving_after_it_loses_no_mark`; `test_rejecting_one_part_keeps_the_others`; `test_the_design_is_skipped_only_when_it_is_written_down`; `test_a_work_that_is_not_light_stops_as_before`.
- [ ] **Step 2–5:** đỏ → sửa → `generate`, `check` sạch, xanh → commit.

### Task 4: Một lượt chấm (chỉ khi Task 1 cho phép)

**Files:** Modify `src/aw/judge.py` (`passes`), `src/aw/loop.py` (`not_ready`, `judgements`); Test `test_judge.py`, `test_light.py`.

**Interfaces:** `passes(ctx, "plan")` và `passes(ctx, "require")` rỗng, `passes(ctx, "breakdown")` là `[together(ctx)]` khi `light.on(ctx)`. Rời đường nhẹ thì phán “đạt” của lượt gộp vẫn dùng cho từng capability khi artifact chưa đổi.

- [ ] **Step 1: Test đỏ:** `test_one_judge_before_code`; `test_a_fault_in_the_requirements_is_mended_from_there`; `test_what_it_passed_is_kept_when_the_work_leaves`; `test_its_doubts_are_shown`.
- [ ] **Step 2–5:** đỏ → sửa → xanh → commit.

### Task 5: Một lần dừng sau mã

**Files:** Modify `src/aw/loop.py` (`_stage`, `_deploy_gate`), `src/aw/checks/deploy.py` (`_report_holds`), `src/aw/store.py`, `src/aw/commands.py`, `src/aw/pending.py` (`_common`), `src/aw/person.py`; Test `test_light.py`, `test_loop_deploy.py`, `test_pending.py`.

**Interfaces:**
- `deferred(ctx, "verify")`: đúng khi `on(ctx)`, phán quyết là `merge`, không phát hiện chặn. Phán quyết khác thì dừng ở `verify` như cũ.
- Agent soạn `delivery.md` khi báo cáo chưa có dấu. Gói cuối, luôn cần mã, theo thứ tự ghi: các `FIND` (mặc định bỏ qua), `accept`, `review-report`, `release`, `rollback`. Có `Open` (SP25) thì đẩy và mở PR sau đó; không có `Open` mà có `Merge` (SP10d) thì mục `merge` đứng cuối cùng gói này.
- `store.carry(work: WorkDir, artifact: str, source: str, old: str, new: str) -> bool`: ghi các dấu ở trên làm báo cáo đổi phiên bản, nên `delivery` thành “dựng từ bản cũ”. Hàm này dời `built_from` của `delivery`, chỉ khi hai bản báo cáo khác nhau **đúng ở các trường † vừa ghi trong lệnh đó**.
- Repo khai lệnh phát hành thì người còn phải gõ `/aw phát hành có` hay `không` trước, như hôm nay.

- [ ] **Step 1: Test đỏ:** `test_a_small_work_stops_once_after_code`; `test_the_order_of_the_marks_and_what_is_left_when_one_fails`; `test_the_delivery_is_not_written_twice`; `test_a_report_the_agent_changed_is_not_carried`; `test_choosing_to_fix_comes_back_to_one_package`; `test_a_verdict_against_the_merge_stops_at_verify`; `test_nothing_is_merged_or_pushed_before_the_code`; `test_leaving_between_review_and_delivery`; và `test_the_smallest_work` còn hai lần dừng.
- [ ] **Step 2–5:** đỏ → sửa → xanh → commit.

### Task 6: e2e, tài liệu, người gõ thử

- [ ] **Step 1:** e2e trên `.pyz`: một `bugfix` đi đường nhẹ tới `done` bằng hai mã; một `chore` vượt 100 dòng giữa `implement` rồi về đường đủ. Mỗi điều kiện ở `INV-020` đã có test ở Task 2.
- [ ] **Step 2:** `docs/guide/claude-code.md` (mục “Việc nhỏ”), spec SP18 (trạng thái, §2 số mới), dòng không-mục-tiêu ở spec SP10 §2, spec SP3c (ba ngưỡng), `PROGRESS.md`, `docs/viec-can-nguoi.md`.
- [ ] **Step 3:** hết test, `mypy`, dựng `.pyz` hai lần cùng sha, e2e trên bản đó. Commit.
- [ ] **Step 4 — dừng cho người:** xem hai gói gộp, rồi làm một việc sửa lỗi thật bằng đường nhẹ. So `aw stats` với việc nhỏ gần nhất đi đường đủ.

## Chỗ plan tự đặt, hay đặt khác spec (người xem khi duyệt)

1. **Task 1 có thể đóng luôn SP18.** Luật của SP10c áp cho mọi việc và có thể đã đủ cho việc nhỏ; đo rồi mới viết tiếp.
2. **Gộp lượt chấm là tuỳ kết quả đo**, và tách khỏi phần hoãn chỗ dừng. Không gộp được thì việc nhỏ vẫn chỉ dừng hai lần, nhưng còn ba lượt chấm.
3. **Có câu `blocking` thì dừng thêm một lần.** Spec nói một lần; nhưng viết kế hoạch trên một câu chưa trả lời là làm lại.
4. **Rời đường nhẹ là một chiều.** Không thì việc cứ vượt rồi lại lọt, và màn hình đổi kiểu giữa chừng.
5. **Điều kiện thành một invariant (`INV-020`)**, không chỉ nằm trong mã, để nới nó là phải sửa `interface/`.
6. Ngưỡng nằm ở lời khai, có giá trị mặc định; `0` là tắt.
