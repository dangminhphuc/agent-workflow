# Phép thử P3: hook có còn chạy sau khi phiên vào worktree không

Khoảng 10 phút, một phiên Claude Code thường (mô hình rẻ nhất bạn có cũng đủ). Repo mẫu nằm riêng, không đụng repo nào của bạn.
Kết quả quyết định SP10d có làm “một phiên từ đầu tới cuối” hay giữ “mỗi việc mở một phiên mới” (spec SP10 §7 câu 5, §9).

## Chuẩn bị

Ở checkout của repo engine, trên nhánh có thư mục này:

```bash
python3 tests/manual/p3/p3.py tao ~/aw-p3
```

```bash
cd ~/aw-p3/shop && claude
```

Claude Code hỏi có tin thư mục này không: chọn có, vì hook chỉ chạy khi thư mục được tin.

## Gõ lần lượt trong phiên

Chờ agent trả lời xong rồi mới gõ dòng kế. Nó hỏi quyền chạy lệnh thì cho phép.

1. `/thu 1`
2. `Chạy git worktree add ../shop.aw/thu-1 thu-1. Rồi dùng tool EnterWorktree với path là đường dẫn tuyệt đối của ../shop.aw/thu-1. Không làm gì khác.`
3. `/thu 2`
4. `Chạy pwd, rồi ghi file ghi-chu.txt có một chữ: xong.`
5. `/thu 3`
6. `Chạy cd ~/aw-p3/shop && pwd. Không làm gì khác.`
7. `Dùng tool ExitWorktree với action keep. Rồi chạy git worktree add ../shop.aw/thu-2 thu-2, và dùng tool EnterWorktree với path là đường dẫn tuyệt đối của ../shop.aw/thu-2.`
8. `/thu 4`
9. `Chạy pwd.`
10. `/exit` (nó hỏi giữ hay xoá worktree thì chọn giữ)

Mở lại phiên vừa đóng, ở `~/aw-p3/shop`:

```bash
cd ~/aw-p3/shop && claude --continue
```

11. `/thu 5`, rồi `/exit`

Bước nào Claude Code từ chối thì chép lại nguyên văn lời nó nói, rồi đi tiếp bước sau.

## Đọc kết quả

Ở checkout của repo engine:

```bash
python3 tests/manual/p3/p3.py doc ~/aw-p3
```

Gửi lại sáu dòng nó in ra, kèm lời Claude Code đã từ chối nếu có. File ghi đầy đủ là `~/aw-p3/su-kien.jsonl`; nó có đường dẫn trên máy bạn, không có chữ
nào bạn gõ ngoài số của `/thu`.

| Dòng | Đạt khi | Không đạt thì |
|---|---|---|
| 1 | có đủ `PreToolUse`, `UserPromptExpansion`, `Stop` | giữ mỗi việc một phiên mới |
| 2 | `session_id` không đổi; cwd là worktree thu-1 | như trên |
| 3 | hook của checkout chính vẫn chạy, cùng phiên | như trên |
| 4 | sao cũng được; có chạy thì engine chỉ để một bên trả lời | |
| 5 | cwd là worktree thu-2 | mỗi phiên chỉ làm được một việc |
| 6 | sao cũng được; `session_id` mới thì gõ `/aw` để gắn lại | |

Xong thì xoá `~/aw-p3`.
