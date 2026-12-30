# Cổng merge trên pull request

`aw gate` trả lời một câu: **việc của nhánh này merge được chưa?** Lệnh chỉ đọc, không chạy test, không ghi gì. Đặt nó làm một mục bắt buộc trên GitHub thì một nhánh `aw/…` chưa đủ dấu duyệt không
merge được, kể cả khi có người bấm nhầm.

## Bật

Bước 1 và 2 làm một lần cho mỗi repo, do người có quyền quản trị repo làm.

1. Chép `tools/ci/aw-gate.yml` của repo engine thành `.github/workflows/aw-gate.yml` ở nhánh đích (thường là `main`), rồi merge nó vào nhánh đích.
2. GitHub → Settings → Rules → Rulesets → ruleset của nhánh đích → **Require status checks to pass** → thêm `aw-gate`.
3. Mở pull request từ một nhánh `aw/<việc>`. Mục `aw-gate` chạy lại sau mỗi lần đẩy.

Engine được lấy từ nhánh đích, không phải từ pull request, nên pull request không đổi được engine đang kiểm nó.

## Đọc kết quả

Chạy tay trong worktree của việc cũng được:

```
python3 aw/aw.py gate
```

| Câu trả lời | Nghĩa | Làm gì |
|---|---|---|
| `cổng mở: …` (mã thoát 0) | mọi bước đã xong, chỉ còn merge | merge |
| `việc đang ở …, chờ người: …` | còn chờ một dấu duyệt | làm đúng dòng nó in, như `aw next` |
| `việc đang ở …, chờ agent: …` | mã đổi sau khi rà, hay còn việc phải làm | cho agent chạy `aw next` |
| `… có lời của người mà agent chưa xếp loại: …` | bạn vừa nói thêm, agent chưa đọc | cho agent chạy `aw next` |
| `… người cho tạm dừng: …` | việc đang nghỉ | `/aw tiếp`, hay `aw say "tiếp"` ở terminal, khi muốn làm tiếp |
| `… người đã huỷ: …` | việc đã huỷ, không được merge | đóng pull request; huỷ nhầm thì gõ `/aw tiếp` hai lần rồi đẩy nhánh |
| `mất … dấu duyệt đã commit` | một dấu của người đã bị bỏ khỏi lịch sử nhánh | xem [`khi-engine-hong.md`](khi-engine-hong.md) |
| `file của việc khác bản aw save đã ghi` | file của việc bị sửa tay | `git checkout` lại file, hoặc `aw save` nó; `directives.md` thì chỉ `git checkout` được |
| `commit đang đứng là …, không phải … của PR` | pull request từ một fork, hay nhánh vừa có commit mới | chạy lại mục đó; từ fork thì phải mở lại từ nhánh trong repo |

`--json` in một object `aw-gate/1` cho script.

Cổng chỉ thấy điều đã đẩy lên `origin`. Bạn nói thêm, cho dừng, hay huỷ việc ở máy mình mà chưa đẩy thì cổng trên pull request vẫn như cũ. Riêng lúc huỷ, và lúc rút lại lệnh huỷ, engine tự đẩy nếu chính nó đã mở PR đó và mã chưa đổi;
không thì nó in dòng `git push` cho bạn chạy.

## Điều cổng này không chứng minh

- **Ai đã gõ dấu duyệt.** Dấu ghi tên trong cấu hình git của máy đã gõ. Người có quyền đẩy vào nhánh có thể tự viết một dấu. Muốn chặn điều đó thì dùng thêm luật duyệt pull request của GitHub, do một tài khoản
  khác với tài khoản mà agent dùng.
- **Nhánh không phải của `aw`.** Workflow mẫu chỉ ghi một thông báo rồi cho qua. Muốn bắt mọi thay đổi đi qua `aw` thì đổi bước cuối của workflow thành thất bại.
- **Workflow bị sửa trong chính pull request.** Để ruleset yêu cầu người duyệt cho `.github/workflows/**` (CODEOWNERS), hoặc khai workflow này ở ruleset cấp tổ chức.
