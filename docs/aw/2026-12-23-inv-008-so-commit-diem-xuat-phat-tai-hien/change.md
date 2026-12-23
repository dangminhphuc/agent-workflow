# Change

## Outside plan

| File | Task | Reason |
|---|---|---|

## Modified tests

| Test | Action | Reason |
|---|---|---|
| `tests/engine/test_repro_base_commit.py` | added | file mới của thay đổi, test tái hiện nằm ở đây (INV-008): bốn test đỏ ở điểm xuất phát (tái hiện, vòng lặp, luật, spec); test giữ hành vi cũ: bốn lời từ chối cũ, mỗi lời một test (TSK-2: trước là một test bốn ca, con trỏ không khớp tên trong báo cáo — FIND-15), trường đạt khi chạy lại ở điểm xuất phát mới, và bản ghi không có commit (TSK-1, TSK-2); test vòng lặp đi đường `aw sync` thật thay cho test giả điểm xuất phát bằng monkeypatch (TSK-3 — FIND-14) |

## Suppressions

| Location | Reason |
|---|---|
| `code:tests/engine/test_repro_base_commit.py#L17` | fixture `at_implement` chỉ cần nằm trong không gian tên của module test để fixture `bugfix` (nhập cùng dòng 19) chạy được; pytest nhìn fixture qua tên đã nhập, mypy không thấy tên nào dùng nó — như `test_repro.py` dòng 21 vẫn làm |
| `code:tests/engine/test_repro_base_commit.py#L19` | fixture `bugfix` và các hàm trợ giúp nhập từ `test_repro.py`; fixture không được gọi theo tên trong file nên trình kiểm tên chưa dùng báo thừa, trong khi pytest cần thấy nó ở đây |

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
| REQ-1 | `test:tests/engine/test_repro_base_commit.py::test_after_a_real_sync_the_reproduction_is_asked_again` |
| REQ-2 | `test:tests/engine/test_repro_base_commit.py::test_without_a_record_the_test_is_asked_for` |
| REQ-2 | `test:tests/engine/test_repro_base_commit.py::test_when_the_base_did_not_fail_the_record_is_refused` |
| REQ-2 | `test:tests/engine/test_repro_base_commit.py::test_without_a_result_on_the_change_the_record_is_refused` |
| REQ-2 | `test:tests/engine/test_repro_base_commit.py::test_when_the_change_did_not_pass_the_record_is_refused` |
| REQ-2 | `test:tests/engine/test_repro_base_commit.py::test_at_the_new_starting_point_a_fresh_reproduction_is_met` |
| REQ-2 | `test:tests/engine/test_repro_base_commit.py::test_a_record_without_a_commit_is_asked_again` |
| REQ-2 | `test:tests/engine/test_repro.py::test_repro_red_on_base` |
| REQ-2 | `test:tests/engine/test_repro.py::test_inv_008_needs_green_on_change` |
| REQ-3 | `test:tests/engine/test_repro_base_commit.py::test_the_rule_names_the_starting_point_the_work_has_now` |
| REQ-3 | `test:tests/engine/test_repro_base_commit.py::test_the_specs_say_it_too` |
