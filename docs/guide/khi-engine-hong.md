# Khi `aw` kẹt hay hỏng

Trang này cho người đang có một việc dở mà agent không đi tiếp được. Mọi lệnh dưới đây chạy trong terminal, **ở worktree của việc** (`<repo>.aw/<việc>`), trừ khi nói khác. Agent không
chạy được chúng: guard chặn.

Trước hết, xem engine đang chờ gì: gõ `/aw` trong phiên, hay chạy `python3 aw/aw.py status`.

Không lệnh nào ở trang này xoá mất gì. Mỗi lần lưu của engine là một commit, nên bản tốt gần nhất của mọi file trong `docs/aw/<việc>/` luôn nằm trong git.

## Tra theo thông báo

| Bạn thấy | Vì sao | Làm gì |
|---|---|---|
| `lệnh chấm thoát với mã` hay `lệnh chấm chạy quá`, bước `session` | Claude Code hết hạn mức, mất mạng, hay hết hạn đăng nhập. Hỏng nhất thời thì engine đã tự thử 3 lần | Sửa nguyên nhân (`claude setup-token` nếu hết hạn đăng nhập), rồi gõ `/aw tiếp`, hay chạy `python3 aw/aw.py continue` |
| `state.json hỏng` | File trạng thái bị sửa tay hay bị cắt | [Lấy lại file đã commit](#lấy-lại-file-đã-commit) |
| `dấu duyệt đã commit`, sau chữ “mất” | File dấu duyệt (`approvals.json`) bị sửa tay, bị cắt hay bị xoá | [Lấy lại file đã commit](#lấy-lại-file-đã-commit) |
| `chỉ được ghi thư mục việc; file đổi ngoài nó` | Có file không thuộc việc trong worktree, mà agent không được xoá | [Cất file lạ](#cất-file-lạ) |
| `vẫn y nguyên và không file nào của stage đổi` | Agent gọi `aw next` nhiều lần mà không gỡ được gì | Đọc danh sách ở trên câu đó, gỡ, rồi gõ `/aw tiếp` |
| `mà vẫn không đạt (trần lỗi` | Agent đã sửa nhiều lần mà cùng một kiểm vẫn không đạt | Xem agent đã thử gì. Nói cách làm bằng `/aw <lời>`, rồi gõ `/aw tiếp` |
| `không tải được` ở mọi tool | Máy mất mạng và chưa có engine trong thư mục đệm, nên hook không chạy được và chặn hết | [Dự phòng: tải tay](cai-dat-va-loi.md#dự-phòng-tải-tay), rồi mở lại phiên |

## Lấy lại file đã commit

Thay `<việc>` bằng tên việc:

```text
git checkout HEAD -- docs/aw/<việc>/state.json
git checkout HEAD -- docs/aw/<việc>/approvals.json
```

Chỉ lấy lại file mà thông báo nêu tên. Vẫn báo hỏng sau đó, tức là bản hỏng đã nằm trong một commit, thì tìm bản trước nó:

```text
git log --oneline -- docs/aw/<việc>/state.json
git checkout <mã commit> -- docs/aw/<việc>/
```

Lấy **cả thư mục** của việc ở cùng một commit: `state.json` giữ dấu của các file khác, nên lấy riêng nó từ một commit cũ thì các file kia thành lệch. Rồi commit và nhắn “tiếp”.

## Cất file lạ

```text
git stash push --include-untracked -- <file>
```

File rời khỏi worktree nhưng còn trong `git stash list`; lấy lại ở chỗ khác bằng `git stash pop`. File sinh ra mỗi lần chạy lệnh của dự án thì nên thêm vào `.gitignore` ở nhánh đích.

## Engine có lỗi giữa việc

Dấu hiệu: `aw` in một traceback, hay đòi một điều mà không cách nào làm được.

1. Lấy log: `python3 aw/aw.py log export` (xem [Lấy log về để sửa engine](cai-dat-va-loi.md#lấy-log-về-để-sửa-engine)). Mở một issue ở repo của engine, kèm file đó.
2. Việc gấp thì làm tiếp bằng tay: nhánh `aw/<việc>` là nhánh git bình thường, mở PR và merge như mọi khi. Việc đó coi như bỏ khỏi `aw`; hồ sơ đã có vẫn nằm trong nhánh.
3. Không gấp thì đợi bản sửa. Khi có: đổi dòng `- Engine:` ở nhánh đích, duyệt lại lời khai, rồi `aw sync` ở worktree của việc. Bước này kéo theo chấm và rà lại.

Không sửa file trong thư mục đệm: wrapper kiểm sha256 và tải lại bản đúng.

## Chỗ chưa có cách gỡ

Merge kiểu **squash** trong lúc đồng đội vừa sửa cùng file: engine có thể không nhận ra việc đã merge, đòi `aw sync` rồi xung đột. Tránh bằng cách chạy `aw sync` ngay trước khi squash, hay merge bằng merge commit.
