# Repository declaration
- Format: 1
- Engine: @ENGINE@

## Production code
- `src/**`

## Sensitive code
- `src/pay/**`

## Fence files
- `.github/workflows/**`

## Commands
| Stage | Kind | Command | Report |
|---|---|---|---|
| implement | test | `python3 -m pytest -o pythonpath=src --junitxml=.aw/junit.xml *` | `.aw/junit.xml` |
| verify | e2e | `python3 -m pytest -o pythonpath=src tests/e2e --junitxml=.aw/e2e.xml` | `.aw/e2e.xml` |

## Worktree setup
none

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

## Inline suppressions
default

## PII masking
default

## Security scans
default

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
