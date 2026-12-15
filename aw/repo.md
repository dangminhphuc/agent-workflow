# Repository declaration
- Format: 1
- Engine: 2.0.0.dev1 sha256:e5090139231e87e194f091b04612a69aed64e404cdb7f56f722582e55fb44e7e

## Production code
- `src/**`

## Sensitive code
none

## Fence files
- `.github/workflows/**`

## Commands
| Stage | Kind | Command | Report |
|---|---|---|---|
| implement | test | `python3 -m pytest -o pythonpath=src tests/engine/test_review.py tests/engine/test_review_fixes.py tests/engine/test_loop_verify.py --junitxml=.aw/junit-1.xml *` | `.aw/junit-1.xml` |
| implement | test | `python3 -m pytest -o pythonpath=src -n auto tests/engine --ignore=tests/engine/test_e2e.py --ignore=tests/engine/test_repro.py --ignore=tests/engine/test_loop_verify.py --ignore=tests/engine/test_loop_deploy.py --ignore=tests/engine/test_loop_implement.py --ignore=tests/engine/test_loop_design.py --ignore=tests/engine/test_sync.py --ignore=tests/engine/test_tasks.py --ignore=tests/engine/test_exceptions.py --ignore=tests/engine/test_target.py --junitxml=.aw/junit-1.xml *` | `.aw/junit-1.xml` |
| verify | e2e | `python3 -m pytest -o pythonpath=src tests/engine/test_e2e.py -k "second_round" --junitxml=.aw/e2e-1.xml` | `.aw/e2e-1.xml` |

## Agent commands
- Judge: none
- Judge isolated: none
- Review: none

## Agent tools
none

## Limits
- Max files per task: default (30)
- Over-declare ratio: default (10)
- Blocking severity: default (high)
- Failure limit: default (3)
- Minimum package age: default (14)
- Minimum version age: default (7)

## Inline suppressions
default

## PII masking
default

## Security scans
- Dependency reputation: off — repo thử của engine; `src/` chỉ dùng thư viện chuẩn

### Disabled groups
| Group | Reason |
|---|---|
| sast | repo thử chưa dựng tool quét nào; không có lệnh để khai |
| sca | repo thử chưa dựng tool quét nào; `src/` chỉ dùng thư viện chuẩn |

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
