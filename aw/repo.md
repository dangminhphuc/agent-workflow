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
| implement | test | `python3 -m pytest -n 3 --dist worksteal -o pythonpath=src --ignore=tests/engine/test_e2e.py --deselect=tests/engine/test_console.py --junitxml=.aw/junit-1.xml *` | `.aw/junit-1.xml` |
| verify | e2e | `python3 -m pytest -n 3 -o pythonpath=src tests/engine/test_e2e.py --junitxml=.aw/e2e-1.xml` | `.aw/e2e-1.xml` |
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
