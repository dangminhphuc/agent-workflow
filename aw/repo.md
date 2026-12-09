# Repository declaration
- Format: 1
- Engine: 2.0.0.dev0 sha256:b4a8296e78506bbdb16c4739879ede9ce27db1b2c8bdf8fd256abd92590d4ec6

## Production code
- `src/**`

## Sensitive code
none

## Fence files
- `.github/workflows/**`

## Commands
| Stage | Kind | Command | Report |
|---|---|---|---|
| implement | test | `python3 -m pytest -o pythonpath=src --ignore=tests/engine/test_e2e.py --deselect=tests/engine/test_console.py --junitxml=.aw/junit.xml *` | `.aw/junit.xml` |
| verify | e2e | `python3 -m pytest -o pythonpath=src tests/engine/test_e2e.py --junitxml=.aw/e2e.xml` | `.aw/e2e.xml` |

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
