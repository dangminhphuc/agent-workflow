# Việc cần người

Những việc agent không tự làm được hay không được phép làm, tính tới 2026-12-31, sau khi phát hành `v2.0.0.dev14` và chuẩn bị `v2.0.0.dev15`. Xong việc nào thì xoá dòng đó ở đây, các số còn lại giữ nguyên. Quyết định nào đổi luật thì ghi vào `docs/decisions.md`.

## 1. Quyết trước, vì chặn việc khác

| # | Việc | Cách làm | Vì sao phải là bạn |
|---|---|---|---|
| 4 | Đồng ý chưa làm task song song | Đọc bảng đo ở `docs/specs/SP22-task-song-song.md` §2. Đề xuất: chưa làm, vì bớt nhiều nhất 5% | làm thì phải nới hai luật về bằng chứng trong `interface/` |

## 2. Bật những gì vừa làm

| # | Việc | Cách làm | Ghi chú |
|---|---|---|---|
| 22 | Phát hành `v2.0.0.dev15`, rồi duyệt lời khai của repo này | Theo mục “Phát hành `dev15`” ngay dưới bảng này | Lần duyệt này gồm luôn dòng `Engine` của `dev14`, nên không cần duyệt riêng `dev14`. Chưa phát hành thì chưa gõ thử được việc 23, 24, 26, 27, 28 |
| 6 | Bật cổng PR | Repo này đã có workflow (PR #130), còn đặt `aw-gate` là mục bắt buộc trong ruleset của `v2`. Repo khác: chép `tools/ci/aw-gate.yml` vào `.github/workflows/` rồi làm như vậy (`docs/guide/cong-pr.md`) | Cần quyền quản trị repo |
| 7 | Quyết: nhánh không phải `aw/…` có được qua cổng không | Nay: cho qua, kèm thông báo. Muốn chặt thì đổi bước cuối của workflow | Chặt thì mọi sửa nhỏ cũng phải đi qua `aw` |
| 8 | Quyết: có cần chữ ký cho dấu duyệt không | Đang hoãn (D-131). Không có nó thì cổng PR không chứng minh **ai** đã gõ dấu | Cần khoá ký của người |
| 9 | Duyệt câu luật về đột biến cho `CAP-verify-13` | Câu soạn sẵn ở `docs/specs/SP15-dot-bien.md` §6. Cùng chỗ đó: việc `high` có nên chặn khi còn đột biến sống không (đề xuất: chưa) | Sửa `interface/` |
| 10 | Quyết câu luật về yêu cầu mâu thuẫn cho `CAP-require-02` | Câu soạn sẵn ở `docs/specs/SP19-doi-chieu-yeu-cau.md` §6. Đề xuất: đo bằng bộ đề trước (việc 13) | Sửa `interface/`; duyệt thì mâu thuẫn thành lỗi chặn |
| 11 | Quyết với phát hiện quét secret không chặn | `aw lessons`: bạn bỏ qua 60/60 lần ở năm việc. Chọn một: sửa cấu hình để nó thôi báo, hay giữ như nay | Bỏ báo thì có thể lọt một secret thật |
| 12 | Phát hành plugin (không gấp) | `python tools/plugin.py --pyz <aw.pyz của Release> --out dist/plugin`, rồi đẩy thư mục đó lên một repo làm marketplace. Thử `/aw:install` ở một repo trống. | Đưa ra ngoài là việc của bạn; chưa ai thử cài trong phiên thật |

**Phát hành `dev15`.** Phiên bản, sha và trang cài đặt đã sửa sẵn (D-261). Bước 1 tới 3 làm được trên điện thoại; bước 4 cần terminal ở máy có checkout của repo này.

1. Merge PR nhân bản vào `v2`.
2. Tạo Release: mở [trang tạo Release điền sẵn](https://github.com/dangminhphuc/agent-workflow/releases/new?tag=v2.0.0.dev15&target=v2&title=v2.0.0.dev15&prerelease=1), xem thẻ là `v2.0.0.dev15`, đích là `v2`, ô pre-release đã chọn, rồi bấm Publish. GitHub tạo thẻ, và workflow `release` chạy lại cả bộ kiểm rồi mới đính `aw.pyz`.
3. Khi workflow xanh, so sha trong `aw.pyz.sha256` với dòng `Engine` của `aw/repo.md` (agent làm thay được). Khác nhau thì đừng dùng bản đó: có commit đổi `src/` hay `interface/` sau khi ghim.
4. Trên `v2`, trong terminal: `git switch v2 && git pull && .venv/bin/python -m aw approve declaration && git push origin v2`. Không gấp: chưa duyệt thì chỉ chưa mở được việc engine ở repo này.

Repo đích lên bản mới bằng cách đổi dòng `Engine` ở `aw/repo.md` của nó và duyệt lại lời khai ở đó. Việc đang dở đã tới `implement` thì chạy `aw sync`: nó về `plan`, bạn duyệt lại `work-item`. Chưa tới `implement` thì đừng sync, cứ làm tiếp bằng bản cũ (D-261).

## 3. Cần tài khoản, hạn mức, hay máy của bạn

| # | Việc | Cách làm | Ghi chú |
|---|---|---|---|
| 13 | Đo agent chấm bằng bộ đề | `docs/specs/SP16-do-agent-cham.md` §4. Thử một ca trước: thêm `--only plan-sach --runs 1` | Mặc định 60 lượt hỏi, tốn hạn mức Claude |
| 15 | Xem engine làm gì khi `claude` thật hết hạn mức | Khi gặp thật: xem nó có nói `/aw tiếp` không, rồi gửi log | Mất mạng đã thử bằng `claude` thật: engine chạy lệnh chấm ba lần rồi dừng và nói lý do (D-240) |
| 16 | Thử đột biến với một công cụ thật | `docs/guide/dot-bien.md`, ở một repo có sẵn công cụ | Mới thử bằng công cụ giả ghi đúng khuôn |
| 17 | Thử `AW_NOTIFY` với công cụ báo bạn dùng | `docs/guide/claude-code.md`, mục “Báo khi việc chờ bạn” | Mới thử bằng lệnh giả |
| 23 | Thử đẩy và mở PR bằng `gh` thật (SP25) | Sau bản phát hành có SP25: thêm mục `## Pull request` vào lời khai của một repo ở GitHub (`docs/guide/sau-khi-merge.md` mục 1), duyệt lời khai, rồi đi một việc thật tới gói `deploy`. Xem: link hiện ngay sau `/aw-approve`, lời PR đọc được, góp ý rồi rà lại thì vẫn là PR đó | Mới thử bằng `origin` giả và `gh` giả; chưa gọi GitHub thật lần nào |
| 24 | Xem ba màn hình của luật rồi gõ thật một việc có luật (SP10c Task 6) | Ba màn hình: luật mới, gói duyệt có điều luật đã quyết, danh sách luật; hai cái đầu ở `docs/guide/claude-code.md` mục “Đặt luật” và ở e2e `test_e2e_rules_of_the_person_spare_them_the_small_decisions`. Sau bản phát hành có SP10c: ở phiên của một việc thật gõ `/aw-rule` đủ ba loại, đi tới `done`, đếm số lần phải quyết | Mới thử bằng JSON của hook. Spec đoán từ 31 còn 12 lượt quyết mỗi việc, chưa đo |
| 26 | Thử merge PR bằng `gh` thật (SP10d phần A) | Cùng buổi với việc 23: khai thêm `Merge` (`docs/guide/sau-khi-merge.md`, mục “Để engine merge khi bạn gõ mã”). Xem: gõ mã khi CI còn chạy thì engine nói lý do của GitHub; CI xanh thì gõ lại là merge | Mới thử bằng một `gh` giả |
| 27 | Xem ba màn hình của SP10b rồi gõ thử ở một việc thật (SP10b Task 6) | Ba màn hình (đổi ý, huỷ, trước và sau) ở `docs/guide/claude-code.md`, mục “Nói thêm giữa chừng”. Sau bản phát hành có SP10b: ở một việc thật, đổi ý một lần khi đã có task xong, dừng một lần, hỏi một câu | Mới thử bằng JSON của hook. Agent thật xếp loại lời của bạn đúng tới đâu thì chưa biết |
| 28 | Một việc thật qua 8 stage trong một phiên (SP10d Task 7, bước cuối của SP10) | Sau bản phát hành có SP10d: mở `claude` ở checkout chính, gõ `/aw <việc bạn muốn>`, đi tới `done`, rồi gõ việc kế ngay ở đó. Cùng buổi với việc 23, 24, 26, 27. Đếm: số lượt quyết, số lượt hỏi; thử `/aw-reject` và `/aw <mã> <lời>` | Agent đã thử phiên thật tới bước chấm của `plan`; từ đó tới `done` mới thử bằng JSON của hook |
| 29 | Xem lại quyết định đóng SP18 (đường nhẹ cho việc nhỏ) | `docs/specs/SP18-duong-nhe.md` §2, bảng “Đo lại”. Muốn mở lại vì hai lần dừng đó cần uỷ quyền riêng cho từng việc thì nói với agent | Mở lại thì phép đo tốn khoảng 120 lượt chấm của hạn mức bạn |
| 18 | `claude setup-token` | Chạy ở máy bạn | Đăng nhập nhập tay có thể hết hạn giữa chừng |

## 4. Dọn trên GitHub

| # | Việc | Cách làm | Ghi chú |
|---|---|---|---|
| 21 | Quyết nhánh `chore/test-song-song` | Một commit chưa gộp (`7c2c874e`): lời khai chạy test song song. Gộp thì đổi lại số quyết định (nó dùng D-211 đã có chủ) và duyệt lại lời khai; không thì xoá | Theo commit đó: unit từ khoảng 32 xuống 12 phút ở máy bạn |

## 5. Còn hở, chưa ai làm

Không cần bạn quyết ngay, chỉ để khỏi quên:

- Lựa chọn agent tự quyết ở D-227 tới D-244, D-249, D-250 (SP25), D-251, D-252 (SP10c), D-253, D-258 (SP10d), D-254, D-255, D-256 (SP10b) và D-261 đã vào `v2` hay đang ở PR nhân bản, nhưng chưa được bạn xem từng cái: dòng **“Agent tự quyết, chờ người xem”** của mỗi mục.
- Mất mạng khi máy chưa có engine trong đệm thì hook vẫn chặn mọi tool; nay có trang chỉ cách gỡ tay (`docs/guide/khi-engine-hong.md`).
- Engine lỗi giữa một việc: vẫn phải phát hành, ghim, `aw sync`. SP17 không giúp ở đây: dòng `Engine` đổi là lời khai đổi, nên việc vẫn chấm lại từ `plan`.
- Góp ý PR quyết `sửa` thì sau khi sửa và rà lại vẫn chặn merge, ở mọi bản tới hết `dev14`. Đã sửa cùng SP25 (D-249). Gặp trước đó thì gõ `/aw CMT-n bỏ qua: đã sửa ở FIND-m`.
- Squash-merge khi đồng đội vừa sửa cùng file: engine chưa nhận ra là đã merge.
- `aw sync` ở một việc chưa tới `implement`: `INV-017` coi commit của nhánh đích là thay đổi của việc, và việc không đi tiếp được (có ở `dev14`, `dev15`; D-261). `aw next` không bảo sync ở các bước đó, nên tránh bằng cách không tự gõ `aw sync` trước `implement`. Sửa thì đụng luật an toàn, nên agent chờ bạn bảo mới viết bản nháp spec.
- `aw adapter text` cho agent khác Claude Code chỉ là lời dặn, không có hook canh; chưa agent nào khác đi hết một việc bằng nó.
