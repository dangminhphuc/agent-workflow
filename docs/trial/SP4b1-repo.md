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
| implement | test | `python3 -m pytest -o pythonpath=src tests/engine --ignore=tests/engine/test_e2e.py --deselect=tests/engine/test_console.py --ignore=tests/engine/test_loop_deploy.py --ignore=tests/engine/test_loop_verify.py --ignore=tests/engine/test_sync.py --ignore=tests/engine/test_tasks.py --ignore=tests/engine/test_exceptions.py --ignore=tests/engine/test_loop_implement.py --ignore=tests/engine/test_target.py --ignore=tests/engine/test_loop_design.py --ignore=tests/engine/test_repro.py --ignore=tests/engine/test_secrets.py --ignore=tests/engine/test_declaration.py --ignore=tests/engine/test_work.py --ignore=tests/engine/test_formats.py --junitxml=.aw/junit-5.xml *` | `.aw/junit-5.xml` |
| implement | test | `python3 -m pytest -o pythonpath=src tests/engine/test_secrets.py tests/engine/test_declaration.py tests/engine/test_work.py tests/engine/test_formats.py --junitxml=.aw/junit-7.xml *` | `.aw/junit-7.xml` |
| implement | test | `python3 -m pytest -o pythonpath=src tests/compiler --junitxml=.aw/junit-8.xml *` | `.aw/junit-8.xml` |
| verify | e2e | `python3 -m pytest -o pythonpath=src tests/engine/test_e2e.py -k "not verify_ and not deploy_ and not scan_and_reputation and not (two_tasks or proof_fails or file_outside or manual_task or new_secret or sast_not or dependency_with or bugfix_repro or reopen_task or chore_touches)" --junitxml=.aw/e2e-1.xml` | `.aw/e2e-1.xml` |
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
