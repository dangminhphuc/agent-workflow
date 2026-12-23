# Repository declaration
- Format: 1
- Engine: 2.0.0.dev11 sha256:4ad40203ce88248da22084ccfcf77e3393e2db37751ad73c790635ae5be9c302

## Production code
- `src/**`

## Sensitive code
none

## Fence files
- `.github/workflows/**`

## Commands
| Stage | Kind | Command | Report |
|---|---|---|---|
| implement | test | `python3 -m pytest -o pythonpath=src tests/engine/test_loop_deploy.py --junitxml=.aw/junit-1.xml *` | `.aw/junit-1.xml` |
| implement | test | `python3 -m pytest -o pythonpath=src tests/engine/test_loop_verify.py --junitxml=.aw/junit-2.xml *` | `.aw/junit-2.xml` |
| implement | test | `python3 -m pytest -o pythonpath=src tests/engine/test_sync.py tests/engine/test_tasks.py tests/engine/test_exceptions.py --junitxml=.aw/junit-3.xml *` | `.aw/junit-3.xml` |
| implement | test | `python3 -m pytest -o pythonpath=src tests/engine/test_loop_implement.py tests/engine/test_target.py tests/engine/test_loop_design.py tests/engine/test_repro.py --junitxml=.aw/junit-4.xml *` | `.aw/junit-4.xml` |
| implement | test | `python3 -m pytest -o pythonpath=src --ignore=tests/engine/test_e2e.py --deselect=tests/engine/test_console.py --ignore=tests/engine/test_loop_deploy.py --ignore=tests/engine/test_loop_verify.py --ignore=tests/engine/test_sync.py --ignore=tests/engine/test_tasks.py --ignore=tests/engine/test_exceptions.py --ignore=tests/engine/test_loop_implement.py --ignore=tests/engine/test_target.py --ignore=tests/engine/test_loop_design.py --ignore=tests/engine/test_repro.py --junitxml=.aw/junit-5.xml *` | `.aw/junit-5.xml` |
| verify | e2e | `python3 -m pytest -o pythonpath=src tests/engine/test_e2e.py -k "not verify_ and not deploy_ and not scan_and_reputation and not (two_tasks or proof_fails or file_outside or manual_task or new_secret or sast_not or dependency_with or bugfix_repro or reopen_task or chore_touches)" --junitxml=.aw/e2e-1.xml` | `.aw/e2e-1.xml` |
| verify | e2e | `python3 -m pytest -o pythonpath=src tests/engine/test_e2e.py -k "two_tasks or proof_fails or file_outside or manual_task or new_secret or sast_not or dependency_with or bugfix_repro or reopen_task or chore_touches" --junitxml=.aw/e2e-2.xml` | `.aw/e2e-2.xml` |
| verify | e2e | `python3 -m pytest -o pythonpath=src tests/engine/test_e2e.py -k "verify_1 or verify_2 or verify_3 or verify_4_target" --junitxml=.aw/e2e-3.xml` | `.aw/e2e-3.xml` |
| verify | e2e | `python3 -m pytest -o pythonpath=src tests/engine/test_e2e.py -k "verify_4_no_target or verify_4_perf or verify_5 or verify_6 or verify_7" --junitxml=.aw/e2e-4.xml` | `.aw/e2e-4.xml` |
| verify | e2e | `python3 -m pytest -o pythonpath=src tests/engine/test_e2e.py -k "verify_8 or verify_9 or deploy_ or scan_and_reputation" --junitxml=.aw/e2e-5.xml` | `.aw/e2e-5.xml` |
| deploy | release | `python3 tools/release_status.py .aw/release.json` | `.aw/release.json` |
| operate | signals | `python3 tools/release_signals.py .aw/signals.json` | `.aw/signals.json` |

## Agent commands
- Judge: `python3 tools/agent/claude.py judge`
- Judge isolated: `python3 tools/agent/claude.py judge-isolated`
- Review: `python3 tools/agent/claude.py review`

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
