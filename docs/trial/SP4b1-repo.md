# Repository declaration
- Format: 1
- Engine: 2.0.0.dev0 sha256:f7169dc10708764464575e2f37e5130e38bfec2452b6a1bd313a92776cee52fe

## Production code
- `src/**`

## Sensitive code
none

## Fence files
- `.github/workflows/**`

## Commands
| Stage | Kind | Command | Report |
|---|---|---|---|
| implement | test | `python3 -m pytest -o pythonpath=src tests/engine/test_loop_deploy.py -k merge --junitxml=.aw/junit-1.xml *` | `.aw/junit-1.xml` |
| implement | test | `python3 -m pytest -o pythonpath=src tests/engine/test_loop_deploy.py -k "not merge" --junitxml=.aw/junit-6.xml *` | `.aw/junit-6.xml` |
| implement | test | `python3 -m pytest -o pythonpath=src tests/engine/test_loop_verify.py --junitxml=.aw/junit-2.xml *` | `.aw/junit-2.xml` |
| implement | test | `python3 -m pytest -o pythonpath=src tests/engine/test_sync.py tests/engine/test_tasks.py tests/engine/test_exceptions.py --junitxml=.aw/junit-3.xml *` | `.aw/junit-3.xml` |
| implement | test | `python3 -m pytest -o pythonpath=src tests/engine/test_loop_implement.py tests/engine/test_target.py tests/engine/test_loop_design.py tests/engine/test_repro.py --junitxml=.aw/junit-4.xml *` | `.aw/junit-4.xml` |
| implement | test | `python3 -m pytest -o pythonpath=src -n auto tests/engine --ignore=tests/engine/test_e2e.py --deselect=tests/engine/test_console.py --ignore=tests/engine/test_loop_deploy.py --ignore=tests/engine/test_loop_verify.py --ignore=tests/engine/test_sync.py --ignore=tests/engine/test_tasks.py --ignore=tests/engine/test_exceptions.py --ignore=tests/engine/test_loop_implement.py --ignore=tests/engine/test_target.py --ignore=tests/engine/test_loop_design.py --ignore=tests/engine/test_repro.py --ignore=tests/engine/test_secrets.py --ignore=tests/engine/test_declaration.py --ignore=tests/engine/test_work.py --ignore=tests/engine/test_formats.py --junitxml=.aw/junit-5.xml *` | `.aw/junit-5.xml` |
| implement | test | `python3 -m pytest -o pythonpath=src tests/engine/test_secrets.py tests/engine/test_declaration.py tests/engine/test_work.py tests/engine/test_formats.py --junitxml=.aw/junit-7.xml *` | `.aw/junit-7.xml` |
| implement | test | `python3 -m pytest -o pythonpath=src tests/compiler --junitxml=.aw/junit-8.xml *` | `.aw/junit-8.xml` |
| verify | e2e | `python3 -m pytest -o pythonpath=src tests/engine/test_e2e.py -k "test_e2e_straight_line_feature_job or test_e2e_secret_in_a_source_is_dropped_and_never_committed or test_e2e_blocking_question_waits_for_the_person or test_e2e_answer_that_differs_from_the_assumption_reopens_require or test_e2e_edit_after_approval_asks_again_for_the_changed_parts or test_e2e_judging_fails_three_times_and_the_work_is_stuck or test_e2e_unapproved_declaration_stops_for_the_person or test_e2e_a_deleted_approval_record_stops_the_work_until_it_is_back or test_e2e_high_risk_work_needs_an_abuse_case_question or test_e2e_bugfix_needs_the_escaped_defect_note or test_e2e_sentence_aimed_at_the_agent_needs_an_alert or test_e2e_reopen_plan_and_add_a_source or test_e2e_fresh_process_resumes_from_the_files_only" --junitxml=.aw/e2e-1.xml` | `.aw/e2e-1.xml` |
| verify | e2e | `python3 -m pytest -o pythonpath=src tests/engine/test_e2e.py -k "test_e2e_feature_through_breakdown or test_e2e_high_design_four_steps_and_change or test_e2e_edit_a_chosen_decision or test_e2e_design_without_decisions or test_e2e_bugfix_skips_design or test_e2e_high_bugfix_cannot_skip or test_e2e_chore_has_no_design or test_e2e_wide_task_confirm_then_widen or test_e2e_reopen_require_lists_redo or test_e2e_design_judge_fails or test_e2e_operate_1_release_yes_window_signals_and_a_new_work or test_e2e_wrapper_runs_the_pinned_pyz" --junitxml=.aw/e2e-6.xml` | `.aw/e2e-6.xml` |
| verify | e2e | `python3 -m pytest -o pythonpath=src tests/engine/test_e2e.py -k "two_tasks or proof_fails or file_outside or manual_task or new_secret or sast_not or dependency_with or bugfix_repro or reopen_task or chore_touches" --junitxml=.aw/e2e-2.xml` | `.aw/e2e-2.xml` |
| verify | e2e | `python3 -m pytest -o pythonpath=src tests/engine/test_e2e.py -k "verify_1 or verify_2 or verify_3 or verify_4_target" --junitxml=.aw/e2e-3.xml` | `.aw/e2e-3.xml` |
| verify | e2e | `python3 -m pytest -o pythonpath=src tests/engine/test_e2e.py -k "verify_4_no_target or verify_4_perf or verify_5 or verify_6 or verify_7" --junitxml=.aw/e2e-4.xml` | `.aw/e2e-4.xml` |
| verify | e2e | `python3 -m pytest -o pythonpath=src tests/engine/test_e2e.py -k "verify_8 or verify_9 or deploy_ or scan_and_reputation" --junitxml=.aw/e2e-5.xml` | `.aw/e2e-5.xml` |

## Agent commands
- Judge: none
- Judge isolated: none
- Review: none

## Limits
- Max files per task: default (30)
- Over-declare ratio: default (10)
- Blocking severity: default (high)
- Failure limit: default (3)

## Inline suppressions
default

## PII masking
default

## Security scans
- Dependency reputation: off — engine chưa kiểm danh tiếng gói tới lát SP4d (D-097); `src/` chỉ dùng thư viện chuẩn

### Disabled groups
| Group | Reason |
|---|---|
| sast | engine chưa chạy nhóm này tới lát SP4d (D-097) |
| sca | engine chưa chạy nhóm này tới lát SP4d (D-097); `src/` chỉ dùng thư viện chuẩn |

### Added groups
none

## Security catalogue
default

## Repository rules
none

## Conventions
none

## Stage documents
none

## Knowledge documents
none

## Extra sources
none

## Runbook
none

## Signature
- Required: no
