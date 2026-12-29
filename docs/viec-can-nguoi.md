# Việc cần người

Những việc agent không tự làm được hay không được phép làm, tính tới 2026-12-29, sau khi merge các mục cải tiến và chuẩn bị `v2.0.0.dev13`. Xong việc nào thì xoá dòng đó ở đây, các số còn lại giữ nguyên. Quyết định nào đổi luật thì ghi vào `docs/decisions.md`.

## 1. Quyết trước, vì chặn việc khác

| # | Việc | Cách làm | Vì sao phải là bạn |
|---|---|---|---|
| 2 | Merge PR giảm giá `aw sync` (SP17, D-241) | Merge **sau** khi gắn thẻ `v2.0.0.dev13`; có trong bản phát hành kế. Đọc dòng “Agent tự quyết” của D-241 | đổi `src/` và `interface/`; merge trước thẻ thì sha đã ghim không còn đúng |
| 3 | Chọn có làm đường nhẹ cho việc nhỏ không | Trả lời năm câu ở `docs/specs/SP18-duong-nhe.md` §6. Đề xuất: có, sau SP10c | bỏ một “không mục tiêu” bạn đã duyệt ở SP10, sửa `interface/` |
| 4 | Đồng ý chưa làm task song song | Đọc bảng đo ở `docs/specs/SP22-task-song-song.md` §2. Đề xuất: chưa làm, vì bớt nhiều nhất 5% | làm thì phải nới hai luật về bằng chứng trong `interface/` |

## 2. Bật những gì vừa làm

| # | Việc | Cách làm | Ghi chú |
|---|---|---|---|
| 5 | Phát hành `v2.0.0.dev13` | Theo mục “Phát hành `dev13`” ngay dưới bảng này | Chưa phát hành thì repo đích chưa có log, `aw stats`, `aw gate`, `aw lessons`, `aw spec`, `AW_NOTIFY` |
| 6 | Bật cổng PR | Chép `tools/ci/aw-gate.yml` vào `.github/workflows/`, rồi đặt `aw-gate` là mục bắt buộc trong ruleset của nhánh đích (`docs/guide/cong-pr.md`). Làm sau việc 5 | Cần quyền quản trị repo |
| 7 | Quyết: nhánh không phải `aw/…` có được qua cổng không | Nay: cho qua, kèm thông báo. Muốn chặt thì đổi bước cuối của workflow | Chặt thì mọi sửa nhỏ cũng phải đi qua `aw` |
| 8 | Quyết: có cần chữ ký cho dấu duyệt không | Đang hoãn (D-131). Không có nó thì cổng PR không chứng minh **ai** đã gõ dấu | Cần khoá ký của người |
| 9 | Duyệt câu luật về đột biến cho `CAP-verify-13` | Câu soạn sẵn ở `docs/specs/SP15-dot-bien.md` §6. Cùng chỗ đó: việc `high` có nên chặn khi còn đột biến sống không (đề xuất: chưa) | Sửa `interface/` |
| 10 | Quyết câu luật về yêu cầu mâu thuẫn cho `CAP-require-02` | Câu soạn sẵn ở `docs/specs/SP19-doi-chieu-yeu-cau.md` §6. Đề xuất: đo bằng bộ đề trước (việc 13) | Sửa `interface/`; duyệt thì mâu thuẫn thành lỗi chặn |
| 11 | Quyết với phát hiện quét secret không chặn | `aw lessons`: bạn bỏ qua 60/60 lần ở năm việc. Chọn một: sửa cấu hình để nó thôi báo, hay giữ như nay | Bỏ báo thì có thể lọt một secret thật |
| 12 | Phát hành plugin (không gấp) | `python tools/plugin.py --pyz <aw.pyz của Release> --out dist/plugin`, rồi đẩy thư mục đó lên một repo làm marketplace. Thử `/aw:install` ở một repo trống. Làm sau việc 5 | Đưa ra ngoài là việc của bạn; chưa ai thử cài trong phiên thật |

**Phát hành `dev13`.** Phiên bản, sha và trang cài đặt đã sửa sẵn (D-239). Còn bốn bước, ở máy bạn:

1. Merge PR nhân bản vào `v2`.
2. Gắn thẻ ở đầu `v2` rồi đẩy: `git fetch origin && git tag v2.0.0.dev13 origin/v2 && git push origin v2.0.0.dev13`. Thẻ chạy lại cả bộ kiểm rồi mới tạo Release (prerelease).
3. Mở Release, so sha trong `aw.pyz.sha256` với dòng `Engine` của `aw/repo.md`. Khác nhau thì đừng dùng bản đó: có commit đổi `src/` hay `interface/` sau khi ghim.
4. Trên `v2`, trong terminal: `.venv/bin/python -m aw approve declaration` (dòng `Engine` đổi), rồi đẩy `v2`.

Repo đích lên bản mới bằng cách đổi dòng `Engine` ở `aw/repo.md` của nó và duyệt lại lời khai ở đó.

## 3. Cần tài khoản, hạn mức, hay máy của bạn

| # | Việc | Cách làm | Ghi chú |
|---|---|---|---|
| 13 | Đo agent chấm bằng bộ đề | `docs/specs/SP16-do-agent-cham.md` §4. Thử một ca trước: thêm `--only plan-sach --runs 1` | Mặc định 60 lượt hỏi, tốn hạn mức Claude |
| 14 | Xem số tiền thật trong `aw stats` | Sau một lượt chấm thật bằng bản mới, chạy `aw stats` | Chưa lượt nào chạy thật, nên trường `usd` mới chỉ thử bằng dữ liệu giả |
| 15 | Thử lại khi `claude` thật mất mạng hay hết hạn mức | Ngắt mạng lúc đang chấm, xem engine có tự thử lại rồi nói lệnh cứu không | Mới thử bằng lệnh giả |
| 16 | Thử đột biến với một công cụ thật | `docs/guide/dot-bien.md`, ở một repo có sẵn công cụ | Mới thử bằng công cụ giả ghi đúng khuôn |
| 17 | Thử `AW_NOTIFY` với công cụ báo bạn dùng | `docs/guide/claude-code.md`, mục “Báo khi việc chờ bạn” | Mới thử bằng lệnh giả |
| 18 | `claude setup-token` | Chạy ở máy bạn | Đăng nhập nhập tay có thể hết hạn giữa chừng |
| 19 | Gõ một việc thật từ đầu tới cuối (SP10a Task 8) | Bản phát hành, chỉ dùng lệnh `/aw…`, tốt nhất ở repo **không phải** engine | Đây là bằng chứng còn thiếu lớn nhất: chưa việc nào người gõ trọn vòng |

## 4. Dọn trên GitHub

| # | Việc | Cách làm | Ghi chú |
|---|---|---|---|
| 20 | Đánh dấu `v2.0.0.dev11` (và các `dev` cũ hơn) là prerelease | Trang Releases → Edit → *Set as a pre-release* | `dev11` đang là “Latest”. Bỏ hết các bản `dev` thì “Latest” thành bản của v1 |
| 21 | Quyết nhánh `chore/test-song-song` | Một commit chưa gộp (`7c2c874e`): lời khai chạy test song song. Gộp thì đổi lại số quyết định (nó dùng D-211 đã có chủ) và duyệt lại lời khai; không thì xoá | Theo commit đó: unit từ khoảng 32 xuống 12 phút ở máy bạn |

## 5. Còn hở, chưa ai làm

Không cần bạn quyết ngay, chỉ để khỏi quên:

- Lựa chọn agent tự quyết ở D-227 tới D-239 đã vào `v2` nhưng chưa được bạn xem từng cái: dòng **“Agent tự quyết, chờ người xem”** của mỗi mục.
- Mất mạng khi máy chưa có engine trong đệm thì hook vẫn chặn mọi tool; nay có trang chỉ cách gỡ tay (`docs/guide/khi-engine-hong.md`).
- Engine lỗi giữa một việc: vẫn phải phát hành, ghim, `aw sync`. SP17 không giúp ở đây: dòng `Engine` đổi là lời khai đổi, nên việc vẫn chấm lại từ `plan`.
- Squash-merge khi đồng đội vừa sửa cùng file: engine chưa nhận ra là đã merge.
- `aw adapter text` cho agent khác Claude Code chỉ là lời dặn, không có hook canh; chưa agent nào khác đi hết một việc bằng nó.
