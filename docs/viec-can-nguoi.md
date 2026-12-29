# Việc cần người

Những việc agent không tự làm được hay không được phép làm, tính tới 2026-12-29, sau nhánh `feat/enhance-1-7`. Xong việc nào thì xoá dòng đó ở đây. Quyết định nào đổi luật thì ghi vào `docs/decisions.md`.

## 1. Quyết trước, vì chặn việc khác

| # | Việc | Cách làm | Vì sao phải là bạn |
|---|---|---|---|
| 1 | Xem và merge nhánh `feat/enhance-1-7` vào `v2` | Mỗi mục một commit, xem lần lượt cũng được. Đọc trước: D-227 tới D-232, dòng **“Agent tự quyết, chờ người xem”** của mỗi mục | D-211: merge không uỷ quyền được |
| 2 | Chọn cách giảm giá `aw sync` | Trả lời ba câu ở `docs/specs/SP17-giam-gia-sync.md` §6. Đề xuất: B (nấc 1 và 2) | nới luật an toàn |
| 3 | Chọn có làm đường nhẹ cho việc nhỏ không | Trả lời năm câu ở `docs/specs/SP18-duong-nhe.md` §6. Đề xuất: có, sau SP10c | bỏ một “không mục tiêu” bạn đã duyệt ở SP10, sửa `interface/` |

## 2. Bật những gì vừa làm

| # | Việc | Cách làm | Ghi chú |
|---|---|---|---|
| 4 | Phát hành bản có các mục này | Sau khi merge: tăng phiên bản, gắn thẻ, ghim dòng `Engine` ở `aw/repo.md`, rồi `aw approve declaration` (checklist ở `docs/specs/SP4d4-release.md` §3) | Chưa phát hành thì repo đích chưa có log, `aw stats`, `aw gate` |
| 5 | Bật cổng PR | Chép `tools/ci/aw-gate.yml` vào `.github/workflows/`, rồi đặt `aw-gate` là mục bắt buộc trong ruleset của nhánh đích (`docs/guide/cong-pr.md`). Làm sau việc 4 | Cần quyền quản trị repo |
| 6 | Quyết: nhánh không phải `aw/…` có được qua cổng không | Nay: cho qua, kèm thông báo. Muốn chặt thì đổi bước cuối của workflow | Chặt thì mọi sửa nhỏ cũng phải đi qua `aw` |
| 7 | Quyết: có cần chữ ký cho dấu duyệt không | Đang hoãn (D-131). Không có nó thì cổng PR không chứng minh **ai** đã gõ dấu | Cần khoá ký của người |
| 8 | Duyệt câu luật về đột biến cho `CAP-verify-13` | Câu soạn sẵn ở `docs/specs/SP15-dot-bien.md` §6. Cùng chỗ đó: việc `high` có nên chặn khi còn đột biến sống không (đề xuất: chưa) | Sửa `interface/` |

## 3. Cần tài khoản, hạn mức, hay máy của bạn

| # | Việc | Cách làm | Ghi chú |
|---|---|---|---|
| 9 | Đo agent chấm bằng bộ đề | `docs/specs/SP16-do-agent-cham.md` §4. Thử một ca trước: thêm `--only plan-sach --runs 1` | Mặc định 54 lượt hỏi, tốn hạn mức Claude |
| 10 | Xem số tiền thật trong `aw stats` | Sau một lượt chấm thật bằng bản mới, chạy `aw stats` | Chưa lượt nào chạy thật, nên trường `usd` mới chỉ thử bằng dữ liệu giả |
| 11 | Thử lại khi `claude` thật mất mạng hay hết hạn mức | Ngắt mạng lúc đang chấm, xem engine có tự thử lại rồi nói lệnh cứu không | Mới thử bằng lệnh giả |
| 12 | Thử đột biến với một công cụ thật | `docs/guide/dot-bien.md`, ở một repo có sẵn công cụ | Mới thử bằng công cụ giả ghi đúng khuôn |
| 13 | `claude setup-token` | Chạy ở máy bạn | Đăng nhập nhập tay có thể hết hạn giữa chừng |
| 14 | Gõ một việc thật từ đầu tới cuối (SP10a Task 8) | Bản phát hành, chỉ dùng lệnh `/aw…`, tốt nhất ở repo **không phải** engine | Đây là bằng chứng còn thiếu lớn nhất: chưa việc nào người gõ trọn vòng |

## 4. Dọn trên GitHub

| # | Việc | Cách làm | Ghi chú |
|---|---|---|---|
| 15 | Đánh dấu `v2.0.0.dev11` (và các `dev` cũ hơn) là prerelease | Trang Releases → Edit → *Set as a pre-release* | `dev11` đang là “Latest”. Bỏ hết các bản `dev` thì “Latest” thành bản của v1 |
| 16 | Quyết nhánh `chore/test-song-song` | Một commit chưa gộp (`7c2c874e`): lời khai chạy test song song. Gộp thì đổi lại số quyết định (nó dùng D-211 đã có chủ) và duyệt lại lời khai; không thì xoá | Theo commit đó: unit từ khoảng 32 xuống 12 phút ở máy bạn |

## 5. Còn hở, chưa ai làm

Không cần bạn quyết ngay, chỉ để khỏi quên:

- Mất mạng khi máy chưa có engine trong đệm thì hook vẫn chặn mọi tool; nay có trang chỉ cách gỡ tay (`docs/guide/khi-engine-hong.md`).
- Engine lỗi giữa một việc: vẫn phải phát hành, ghim, `aw sync`. SP17 làm đường này rẻ hơn, không bỏ được nó.
- Squash-merge khi đồng đội vừa sửa cùng file: engine chưa nhận ra là đã merge.
