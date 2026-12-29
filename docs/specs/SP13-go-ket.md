# SP13 — Gỡ ba chỗ kẹt

Trạng thái: **đã làm trên nhánh `feat/enhance-1-7`, chờ người xem** (D-228). Căn cứ: bảy chỗ kẹt tái hiện ngày 2026-12-29 (`PROGRESS.md`), D-205, D-209.
Mã: `src/aw/judge.py`, `src/aw/loop.py`, `src/aw/state.py`, `src/aw/adapters/claude_agent.py`. Trang cho người dùng: `docs/guide/khi-engine-hong.md`.

## 1. Mục tiêu

Agent không đứng im hay chạy vòng tròn vì một lỗi mà người gỡ trong một phút; khi phải dừng thì thông báo nói luôn lệnh cứu.

**Không mục tiêu:** engine tự sửa file hỏng; bỏ bước nào của người; giảm giá `sync` (SP17).

**Phản mục tiêu:** hỏi lại một phán quyết cho tới khi được “đạt”. Chỉ lần chạy **không cho phán nào** mới được thử lại.

## 2. Chỗ kẹt và cách gỡ

| Chỗ kẹt (số ở `PROGRESS.md`) | Trước | Nay |
|---|---|---|
| 2. Lệnh chấm hỏng một lần | đứng ở `session` | tự thử lại (§3); còn hỏng thì `session`, có nói `aw continue` |
| 3. File lạ trong worktree | `fix` mãi | thông báo kèm `git stash push`; gọi mãi thì `stuck` (§4) |
| 4. `state.json` hỏng | thông báo không chỉ cách | thông báo và guard kèm `git checkout HEAD -- …` (§5) |
| 5. Mất mạng, chưa có engine trong đệm | hook chặn hết | chưa đổi mã; trang hướng dẫn chỉ cách đặt file tay |
| 6. Engine lỗi giữa việc | không vá được tại chỗ | chưa đổi mã; trang hướng dẫn chỉ ba đường đi |
| 1, 7. `sync` đắt; squash | – | ngoài lát này |

## 3. Thử lại lệnh chấm, lệnh rà

- **Lệnh nói, engine nghe.** Mã thoát 75 (`EX_TEMPFAIL`) nghĩa là “hỏng nhất thời, chạy lại có thể được”. Chỉ lệnh biết điều đó, engine không đoán. Mã khác, quá giờ, in quá nhiều, kết quả sai hình: không thử lại.
- Chờ 10 giây, rồi 60 giây; tối đa 3 lần. Cả ba lần chung một hạn giờ (600 giây cho chấm, 3.600 giây cho rà); không đủ giờ để chờ thì dừng.
- `aw agent claude` thoát 75 khi lần hỏi cuối hỏng ở phía Claude Code: thoát khác 0, hay `is_error` mà không phải một trần đã đặt (`error_max_…`). Trả lời sai khuôn hai lần thì vẫn thoát 1.
- Log có `tries`; chi phí của các lần thử được cộng lại.

## 4. Lỗi lặp

Bộ đếm cũ chỉ tăng khi file của stage đổi phiên bản, nên agent gọi `aw next` mãi mà không lưu gì thì không bao giờ tới trần. Thêm vào mỗi mục của `failures` hai trường:

- `told`: băm của lời phát hiện; `same`: số lần liền nhau phát hiện đó quay lại, cùng chữ, trên cùng phiên bản file.
- `same` tới **2 × `Failure limit`** thì bước là `stuck`, và nói rõ là không có gì đổi. Từ đó không đếm thêm, nên không sinh thêm commit.
- Lời đổi hay file đổi thì `same` về 1. Nguyên nhân mất thì qua luôn, không cần `aw continue`. `aw status` và hook chỉ xem, không đếm.
- Gấp đôi trần, vì gọi lại một hai lần để đọc lại danh sách là bình thường; mỗi lần gọi thừa rẻ hơn một lần gọi người.

## 5. Lệnh cứu trong thông báo

- `state.json hỏng` kèm `git checkout HEAD -- docs/aw/<việc>/state.json`. An toàn vì mỗi lần lưu là một commit, nên `HEAD` giữ bản tốt cuối cùng. Guard nói lại nguyên câu.
- `mất n dấu duyệt đã commit` kèm lệnh lấy lại từ `HEAD`, cho trường hợp file chỉ hỏng ở worktree.
- `INV-017` với file lạ kèm `git stash push --include-untracked -- <file>`: không xoá gì.

## 6. Kiểm chứng

`tests/engine/test_guide_rescue.py`: làm hỏng, đọc lệnh trong thông báo, chạy đúng lệnh đó, việc đi tiếp. Trang hướng dẫn chỉ được trích chữ engine thật sự in. **Chưa thử** với `claude` thật mất mạng hay hết hạn mức.
