# Change

## Outside plan

| File | Task | Reason |
|---|---|---|

## Modified tests

| Test | Action | Reason |
|---|---|---|
| `tests/engine/test_repro_base_commit.py` | added | file mới của thay đổi, test tái hiện nằm ở đây (INV-008): bốn test đỏ ở điểm xuất phát (tái hiện, vòng lặp, luật, spec) và năm test giữ hành vi cũ — bốn lời từ chối cũ (một test theo bốn ca) và trường đạt khi chạy lại ở điểm xuất phát mới (TSK-1) |

## Suppressions

| Location | Reason |
|---|---|

## New dependencies

| Name | Version | Decision or reason |
|---|---|---|

## Library versions

| Name | Old | New |
|---|---|---|

## Knowledge

| Item | Document |
|---|---|

## Tests

| Requirement | Test |
|---|---|
| REQ-1 | `test:tests/engine/test_repro_base_commit.py::test_after_the_starting_point_moved_the_reproduction_is_asked_again` |
| REQ-1 | `test:tests/engine/test_repro_base_commit.py::test_at_the_new_starting_point_a_fresh_reproduction_is_met` |
| REQ-1 | `test:tests/engine/test_repro_base_commit.py::test_the_loop_says_it_as_something_to_fix` |
| REQ-2 | `test:tests/engine/test_repro_base_commit.py::test_at_the_new_starting_point_a_fresh_reproduction_is_met` |
| REQ-2 | `test:tests/engine/test_repro.py::test_repro_red_on_base` |
| REQ-2 | `test:tests/engine/test_repro.py::test_inv_008_needs_green_on_change` |
| REQ-3 | `test:tests/engine/test_repro_base_commit.py::test_the_rule_names_the_starting_point_the_work_has_now` |
| REQ-3 | `test:tests/engine/test_repro_base_commit.py::test_the_specs_say_it_too` |
